# Background Work, WebSockets and Testing the API

Chapter 18 left the Bookmarks API with users, tokens, ownership checks and one error format, but everything it does happens inside a request. Real services also do work nobody is waiting for, push updates to clients, hold resources that outlive a request, and need a test suite that runs against the real database. This chapter adds all four. It starts with FastAPI's `BackgroundTasks` and where they stop being enough, sets up shared resources in a lifespan function, and builds a small in-process job queue that checks bookmarked links for dead pages. Then it streams new bookmarks and link results to clients over WebSockets and server-sent events, writes a test suite that rolls back a PostgreSQL transaction after every test, and finishes with request logs, health checks and readiness checks.

All output comes from CPython 3.15.2 with FastAPI 0.168, Starlette 1.10, httpx 0.29, SQLAlchemy 2.1, asyncpg 0.32, pytest 9.2 and pytest-asyncio 1.5.

## Work after the response: `BackgroundTasks`

Some work should not delay the response: sending a welcome email, writing an audit record, warming a cache. Declare a parameter of type `BackgroundTasks` and add functions to it; FastAPI runs them after the response has been sent, in the same process:

```python
import threading

from fastapi import BackgroundTasks, FastAPI
from fastapi.testclient import TestClient

app = FastAPI()


def write_log(msg: str) -> None:
    name = threading.current_thread().name
    print("sync task:", msg, "in", name.split("-")[0])


async def notify(msg: str) -> None:
    name = threading.current_thread().name
    print("async task:", msg, "in", name.split("-")[0])


def boom() -> None:
    raise RuntimeError("SMTP server down")


@app.post("/signup")
async def signup(email: str,
                 tasks: BackgroundTasks) -> dict[str, str]:
    tasks.add_task(write_log, f"signed up {email}")
    tasks.add_task(notify, email)
    print("endpoint returns")
    return {"status": "ok"}


@app.post("/fail")
async def fail(tasks: BackgroundTasks) -> str:
    tasks.add_task(boom)
    tasks.add_task(notify, "never runs")
    return "accepted"


client = TestClient(app)
r = client.post("/signup", params={"email": "ann@x.test"})
print(r.status_code, r.json())
try:
    client.post("/fail")
except RuntimeError as exc:
    print("test client re-raised:", exc)
```

```text
endpoint returns
sync task: signed up ann@x.test in AnyIO worker thread
async task: ann@x.test in asyncio
200 {'status': 'ok'}
test client re-raised: SMTP server down
```

`add_task(func, *args, **kwargs)` stores the call; nothing runs until the endpoint has returned and the response has gone out. Tasks run one after another, in the order you added them. A plain `def` task runs in the thread pool, like a `def` endpoint (Chapter 16), and an `async def` task runs on the event loop, so the same blocking rule applies: no `time.sleep` or blocking I/O in an `async def` task.

The test client waits for the background tasks before it returns the response, so a test can assert on their effects straight away. That is convenient but hides the real timing: under Uvicorn the client already has its response while the tasks run.

Failures are where `BackgroundTasks` shows its limits. The client of `/fail` received `200 "accepted"` before `boom` ran, so the error cannot reach it. Under Uvicorn, the exception appears only in the server log, and the second task, queued behind the failing one, never runs:

```text
INFO:     127.0.0.1:57774 - "POST /fail HTTP/1.1" 200 OK
ERROR:    Exception in ASGI application
Traceback (most recent call last):
  ...
RuntimeError: SMTP server down
```

`yield` dependencies stay open while the tasks run: in FastAPI 0.168 a request-scoped dependency's teardown runs after them. So a task *can* use the request's database session, but it holds a pooled connection for as long as the task takes, and with `Depends(get_session, scope="function")` the session is already closed when the task starts. Give a background task its own session from the session factory instead, as the link checker below does.

> **Coming from JS/TS.** `BackgroundTasks` is the FastAPI version of calling an async function without awaiting it after `res.send()` in Express, or of `event.waitUntil()` in a Cloudflare Worker. Like those, it is fire-and-forget inside the process that served the request, not a job system.

### When you need a real job queue

A background task lives in the memory of one worker process. That gives it four weaknesses:

- **It is lost** if the process stops: a deploy, a crash, an out-of-memory kill, or Uvicorn's `--reload`.
- **Nothing retries it.** An exception is logged and the work is gone.
- **Nothing limits it.** A hundred requests start a hundred tasks at once; there is no back-pressure.
- **It shares the process** with your requests. A CPU-heavy task slows every request in that worker.

Use `BackgroundTasks` for short, cheap work whose loss you can tolerate: an email you could resend, a cache you will rebuild anyway. For anything that must happen, that takes long, or that needs a retry or a schedule, put a message in a **job queue**: a durable store (Redis, RabbitMQ, PostgreSQL) that separate **worker** processes read from. The API only records "this job should run"; the worker runs it, retries it, and survives deploys of the API. The Python options differ mainly in their broker and in whether workers are `async`:

| Library | Broker | Workers | Good fit |
|---|---|---|---|
| Celery | RabbitMQ, Redis, others | sync (processes, threads) | large systems, scheduling (`celery beat`), canvas workflows |
| Dramatiq | RabbitMQ, Redis | sync (threads) | a smaller, simpler Celery with sensible retry defaults |
| ARQ | Redis | `asyncio` | async code that already uses Redis |
| taskiq | pluggable (Redis, RabbitMQ, NATS, ...) | `asyncio` | async code, FastAPI-style dependency injection in tasks |
| procrastinate | PostgreSQL | `asyncio` or sync | no extra infrastructure when you already run Postgres |

All of them follow the same shape: a decorated function becomes a task, the API calls something like `task.delay(...)` or `await task.kiq(...)` to enqueue it, and a separate command starts the workers. All need a broker running, so this chapter uses none of them; Chapter 20's Docker Compose setup is the place to add one. What the chapter builds instead is the step between: an in-process queue with a fixed number of workers. It fixes the back-pressure problem and gives a clean shutdown, but it still loses queued jobs when the process dies, and it is labelled that way in the code.

> **Coming from JS/TS.** Celery and Dramatiq are what BullMQ (Redis) or a RabbitMQ consumer are in Node; ARQ and taskiq are closer to BullMQ in spirit, async workers on a Redis queue. procrastinate is the Python counterpart of pg-boss.

## Lifespan: startup and shutdown

An `httpx.AsyncClient` keeps a connection pool, and an SQLAlchemy engine keeps another. Both should be created once when the application starts and closed when it stops, not per request. FastAPI takes a **lifespan** function for this: an async context manager (Chapter 7) whose code before `yield` runs at startup and whose code after `yield` runs at shutdown.

```python
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TypedDict

import httpx
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient


class State(TypedDict):
    http: httpx.AsyncClient


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[State]:
    print("startup")
    async with httpx.AsyncClient() as http:
        app.state.started = True
        yield {"http": http}
    print("shutdown")


app = FastAPI(lifespan=lifespan)


@app.get("/")
async def index(request: Request) -> dict[str, bool]:
    http = request.state.http
    return {"started": request.app.state.started,
            "open": not http.is_closed}
```

```python
>>> with TestClient(app) as client:
...     print(client.get("/").json())
...
startup
{'started': True, 'open': True}
shutdown
>>> try:
...     TestClient(app).get("/")
... except AttributeError as exc:
...     print(exc)
...
'State' object has no attribute 'http'
```

There are two places to keep what the lifespan creates. **`app.state`** is a plain attribute bag on the application, read from an endpoint as `request.app.state`. The **lifespan state** is the dictionary you `yield`; the server copies it into every request's `request.state`. Both work under Uvicorn. Only `with TestClient(app)` runs the lifespan in tests; a bare `TestClient(app)` and `httpx.ASGITransport` skip it, which is why the second call fails. Because `httpx.ASGITransport` never runs the lifespan, a test can only provide those resources itself if they live on `app.state`, which is what the Bookmarks API does.

The `async with` around `yield` is the point of the design: if startup fails halfway, everything opened so far is closed, and at shutdown the client is closed even if the server stops because of an error. Uvicorn runs startup before it accepts the first connection; if startup raises, it logs the traceback and "Application startup failed. Exiting.", and exits with status 3.

The older `@app.on_event("startup")` and `@app.on_event("shutdown")` hooks are deprecated. Registering one emits a `DeprecationWarning` that points to the lifespan documentation. Separate hooks cannot share local variables or use `async with`, so startup and shutdown had to communicate through globals, and a failed startup left no clean way to undo what had already started.

### Lifespan dependencies

FastAPI 0.168 also accepts a lifespan **scope** on a dependency. `Depends(f, scope="lifespan")` calls `f` once at startup, gives every request the same value, and runs the code after `yield` at shutdown:

```python
from collections.abc import AsyncIterator
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient


async def get_http() -> AsyncIterator[httpx.AsyncClient]:
    print("open client")
    async with httpx.AsyncClient(timeout=5) as client:
        yield client
    print("closed client")


Http = Annotated[httpx.AsyncClient,
                 Depends(get_http, scope="lifespan")]
app = FastAPI()


@app.get("/")
async def index(http: Http) -> int:
    return id(http)
```

```python
>>> with TestClient(app) as client:
...     first = client.get("/").json()
...     print(first == client.get("/").json())
...
open client
True
closed client
>>> try:
...     TestClient(app).get("/")
... except Exception as exc:
...     print(type(exc).__name__)
...
DependencyScopeError
```

Without the lifespan the dependency has no value, and FastAPI says so: "Lifespan dependency ... was not initialized. Register it before startup and run the application's lifespan. In tests, use TestClient as a context manager."

A lifespan dependency is the neatest way to share a client between endpoints, and `app.dependency_overrides[get_http]` replaces it in tests like any other dependency. It reaches only code that FastAPI calls through dependency injection, though. The link checker below runs in its own tasks, outside any request, so the Bookmarks API keeps its shared objects in a `lifespan` function and on `app.state`.

## The Bookmarks API gets a lifespan

Chapter 17 created the engine when `app/database.py` was imported, from a `DATABASE_URL` variable. Now the lifespan creates it from the settings, so `Settings` gains two fields:

```python
    database_url: str = "sqlite+aiosqlite:///bookmarks.db"
    link_timeout: float = 10.0
```

With the `BOOKMARKS_` prefix the variables are `BOOKMARKS_DATABASE_URL` (for example `postgresql+asyncpg://user:password@localhost:5432/app`) and `BOOKMARKS_LINK_TIMEOUT`. Alembic must read the same setting, or the app and its migrations can end up on different databases: in Chapter 17's `migrations/env.py`, replace `os.environ["DATABASE_URL"]` with `get_settings().database_url` (imported from `app.config`), which also makes `alembic` read `.env`. If tests run the migrations through `alembic.command`, also pass `disable_existing_loggers=False` to the `fileConfig` call in `env.py`: its default switches off every logger that already exists, such as `app.links`, and `caplog` then sees nothing. `get_session` reads the session factory from `app.state`, so `SessionDep` and every endpoint that uses it stay as they were. In `app/database.py`, with `Sessions = async_sessionmaker[AsyncSession]`:

```python
async def get_session(
        request: Request) -> AsyncIterator[AsyncSession]:
    sessions: Sessions = request.app.state.sessions
    async with sessions() as session:
        yield session
```

The lifespan in `app/main.py` creates the engine, an HTTP client for the link checker, a feed for live updates and the checker itself, and stores them on `app.state`:

```python
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    setup_logging()
    engine = create_async_engine(settings.database_url)
    sessions = async_sessionmaker(engine,
                                  expire_on_commit=False)
    feed = Feed()
    async with httpx.AsyncClient(
            timeout=settings.link_timeout,
            follow_redirects=False) as http:
        checker = LinkChecker(sessions, http, feed)
        checker.start(workers=4)
        app.state.sessions = sessions
        app.state.feed = feed
        app.state.checker = checker
        log.info("started")
        try:
            yield
        finally:
            await checker.stop()
            await engine.dispose()
    log.info("stopped")


app = FastAPI(title="Bookmarks API", version="0.3.0",
              lifespan=lifespan)
```

The order of shutdown matters: the workers stop first, while the HTTP client and the engine they use are still open; then the client closes; then `engine.dispose()` closes the pooled database connections. Wrapping `yield` in `try ... finally` guarantees cleanup runs even if a task or shutdown step raises. `follow_redirects=False` avoids silently chasing redirects into private networks; Chapter 20 adds full SSRF validation of resolved IP addresses before requesting user-supplied URLs. The rest of this chapter fills in `Feed`, `LinkChecker` and `setup_logging`.

## An in-process job queue: the dead-link checker

A bookmark is only useful while its page exists. After each new bookmark, and on request for all of a user's bookmarks, the API sends a `HEAD` request to the URL and records whether it answered. A check can take seconds, so it must not run inside the request. Two columns record the result (and need an Alembic migration, `alembic revision --autogenerate -m "link check"`):

```python
    link_ok: Mapped[bool | None]
    checked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True))
```

`BookmarkOut` gains `link_ok: bool | None = None` and `checked_at: datetime | None = None`. `None` means "not checked yet". The checker is an `asyncio.Queue` with a fixed number of worker tasks (Chapter 14), `app/links.py`:

```python
import asyncio
import logging
from datetime import UTC, datetime
from typing import Annotated

import httpx
from fastapi import Depends, Request

from app.database import Sessions
from app.feed import Feed
from app.logs import request_id
from app.orm import Bookmark

log = logging.getLogger("app.links")


class LinkChecker:
    """In-process job queue: jobs die with the process."""

    def __init__(self, sessions: Sessions,
                 http: httpx.AsyncClient,
                 feed: Feed) -> None:
        self.sessions = sessions
        self.http = http
        self.feed = feed
        self.queue = asyncio.Queue[tuple[int, str]]()
        self.workers: list[asyncio.Task[None]] = []

    def enqueue(self, bookmark_id: int) -> None:
        job = (bookmark_id, request_id.get())
        self.queue.put_nowait(job)

    def start(self, workers: int) -> None:
        self.workers = [asyncio.create_task(self.work())
                        for _ in range(workers)]

    async def stop(self) -> None:
        self.queue.shutdown()  # workers drain the queue
        await asyncio.gather(*self.workers)

    async def work(self) -> None:
        while True:
            try:
                bookmark_id, rid = await self.queue.get()
            except asyncio.QueueShutDown:
                return
            token = request_id.set(rid)
            try:
                await self.check(bookmark_id)
            except Exception:
                log.exception("Checking %d failed",
                              bookmark_id)
            finally:
                request_id.reset(token)
                self.queue.task_done()

    async def check(self, bookmark_id: int) -> None:
        async with self.sessions() as session:
            bm = await session.get(Bookmark, bookmark_id)
            if bm is None:  # deleted in the meantime
                return
            bm.link_ok = await self.is_alive(bm.url)
            bm.checked_at = datetime.now(UTC)
            await session.commit()
        self.feed.publish(bm.owner_id, {
            "event": "checked", "id": bm.id,
            "link_ok": bm.link_ok})

    async def is_alive(self, url: str) -> bool:
        try:
            response = await self.http.head(url)
            if response.status_code == 405:
                async with self.http.stream("GET", url) as r:
                    response = r
        except httpx.HTTPError as exc:
            log.warning("Dead link %s: %r", url, exc)
            return False
        if response.status_code >= 400:
            log.warning("Dead link %s: HTTP %d", url,
                        response.status_code)
        return response.status_code < 400
```

The module ends with a `get_checker` dependency that returns `request.app.state.checker`, and its alias `CheckerDep`.

The design choices, one by one:

- **The job is an id, not an object.** The worker loads the bookmark in its own session, so it sees the committed row, and a bookmark deleted before its check is simply skipped. Passing ORM objects between sessions, or to another process, does not work.
- **Four workers** cap the number of concurrent outgoing requests, however many bookmarks arrive. `enqueue` never blocks the request: the queue is unbounded, and `put_nowait` only appends.
- **`Queue.shutdown()`** (new in Python 3.13) stops the queue from accepting jobs. Once the queue is empty, waiting `get()` calls raise `QueueShutDown`, so each worker finishes the jobs already queued and then returns. `shutdown(immediate=True)` would drop them instead. A real deployment should bound this wait: Docker sends `SIGKILL` 10 seconds after `SIGTERM` by default, and Kubernetes after 30.
- **One failing check doesn't kill the worker.** `except Exception` logs it with the traceback and moves on; `task_done()` in `finally` keeps `queue.join()` accurate.
- **The request id travels with the job.** The worker task was created at startup, so it does not inherit the request's context variables (Chapter 14). The id is captured in `enqueue` and set again in the worker, so the log line of a check carries the id of the request that caused it.

The bookmarks router enqueues after a successful commit, when the row and its id exist, and publishes a `created` event that the next section streams to clients. The end of `create_bookmark` now reads:

```python
    checker.enqueue(bookmark.id)
    out = BookmarkOut.model_validate(bookmark)
    feed.publish(user.id, {
        "event": "created",
        "bookmark": out.model_dump(mode="json")})
    return bookmark
```

Its signature gains `checker: CheckerDep` and `feed: FeedDep`. A second endpoint queues a check of everything the user owns and answers `202 Accepted`, the status for "received, not done yet":

```python
@router.post("/check-links",
             status_code=status.HTTP_202_ACCEPTED)
async def check_links(user: CurrentUser, session: SessionDep,
                      checker: CheckerDep) -> dict[str, int]:
    stmt = select(Bookmark.id).where(
        Bookmark.owner_id == user.id)
    ids = list(await session.scalars(stmt))
    for bookmark_id in ids:
        checker.enqueue(bookmark_id)
    return {"queued": len(ids)}
```

Moving this to a durable queue later changes only `LinkChecker`: `enqueue` would write a job to Redis or a Postgres table, and `work` would run in a separate worker process. The endpoints stay the same.

> **Coming from JS/TS.** The pattern is the same as a hand-written promise pool in Node: a queue array and *N* async loops that take from it. Python's `asyncio.Queue` gives you the waiting, the shutdown and `join()` for free.

## WebSockets

A **WebSocket** starts as an HTTP request with an `Upgrade` header and becomes a long-lived, two-way channel of messages. FastAPI declares one with `@app.websocket` (or `@router.websocket`); the endpoint receives a `WebSocket` object, must `accept()` it, and then sends and receives until either side closes:

```python
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.testclient import TestClient

app = FastAPI()


@app.websocket("/echo")
async def echo(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        while True:
            text = await websocket.receive_text()
            await websocket.send_text(text.upper())
    except WebSocketDisconnect as exc:
        print("client left with code", exc.code)


client = TestClient(app)
```

```python
>>> with client.websocket_connect("/echo") as ws:
...     ws.send_text("hello")
...     print(ws.receive_text())
...
HELLO
client left with code 1000
```

`receive_text`, `receive_bytes` and `receive_json` wait for the next message; `send_text`, `send_bytes` and `send_json` send one. When the client goes away, the next `receive_*` raises `WebSocketDisconnect` with the close code (1000 is a normal close, 1001 "going away" when a browser tab closes). The test client's `websocket_connect` opens the connection in a `with` block and closes it with code 1000 at the end. Path and query parameters and dependencies work as in HTTP endpoints; the endpoint has no response model and no status code, because there is no HTTP response.

> **Coming from JS/TS.** This is the `ws` package's `wss.on("connection", ...)` or Socket.IO without the extras: no rooms, no automatic reconnects, no fallback transports, no acknowledgements. The browser side is the standard `WebSocket` API, unchanged. Unlike the event callbacks of `ws`, the Python endpoint is one coroutine that loops over messages, so state for the connection is just local variables.

### A live feed of bookmarks

The API streams two kinds of events to a user's open connections: `created` when they save a bookmark (from any device), and `checked` when the link checker has a result. Both the WebSocket endpoint and the server-sent events endpoint below read from the same small publish/subscribe hub. Each connection gets its own **inbox**, a bounded `asyncio.Queue`, and `publish` drops an event into every inbox of that user, `app/feed.py`:

```python
import asyncio
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated, Any

from fastapi import Depends
from fastapi.requests import HTTPConnection

log = logging.getLogger("app.feed")
type Event = dict[str, Any]
Inbox = asyncio.Queue[Event]


class Feed:
    """Per-user publish/subscribe inside one process."""

    def __init__(self, maxsize: int = 100) -> None:
        self.maxsize = maxsize
        self.inboxes: dict[int, set[Inbox]] = {}

    @contextmanager
    def subscribe(self, user_id: int) -> Iterator[Inbox]:
        inbox = Inbox(self.maxsize)
        inboxes = self.inboxes.setdefault(user_id, set())
        inboxes.add(inbox)
        try:
            yield inbox
        finally:
            inboxes.discard(inbox)
            if not inboxes:
                del self.inboxes[user_id]

    def publish(self, user_id: int, event: Event) -> None:
        for inbox in self.inboxes.get(user_id, ()):
            try:
                inbox.put_nowait(event)
            except asyncio.QueueFull:
                log.warning("Slow subscriber, event lost")


def get_feed(conn: HTTPConnection) -> Feed:
    return conn.app.state.feed


FeedDep = Annotated[Feed, Depends(get_feed)]
```

`publish` never waits. A client that reads slowly, or a mobile connection that stalls, fills only its own inbox and then loses events; it cannot block the request that published them or the other subscribers. The context manager removes the inbox when the connection ends, whatever the reason. `get_feed` takes an `HTTPConnection`, the common base class of `Request` and `WebSocket`, so the same dependency works in both kinds of endpoint; a dependency that asks for `Request` cannot be used by a WebSocket endpoint.

The endpoint has two jobs at once: forward events from the inbox, and notice when the client disconnects, which only a `receive_*` call reports. It runs the sender as a separate task and keeps receiving in the endpoint itself:

```python
async def send_events(ws: WebSocket, inbox: Inbox) -> None:
    while True:
        await ws.send_json(await inbox.get())


@router.websocket("/feed")
async def live_feed(websocket: WebSocket,
                    user_id: StreamUserId,
                    feed: FeedDep) -> None:
    await websocket.accept()
    with feed.subscribe(user_id) as inbox:
        sender = asyncio.create_task(
            send_events(websocket, inbox))
        try:
            while True:  # ignore what the client sends
                msg = await websocket.receive()
                if msg["type"] == "websocket.disconnect":
                    break
        except WebSocketDisconnect:
            pass
        finally:
            sender.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await sender
```

When the client leaves, `receive_text` raises, the `finally` block cancels the sender, and leaving the `with` block unsubscribes. An `asyncio.TaskGroup` with one task for each direction (Chapter 14) looks like the textbook answer, but under the test client it is not: the test client cancels the endpoint through AnyIO when the connection closes, and a `TaskGroup` caught by that cancellation lets a `CancelledError` escape from `websocket_connect`. The plain task and `finally` behave the same under Uvicorn and in tests.

### Authenticating a WebSocket

The browser's `WebSocket` constructor cannot set an `Authorization` header, so the `OAuth2PasswordBearer` dependency of Chapter 18 cannot work here. The usual choices are:

- **The token in the query string**, `ws://host/bookmarks/feed?token=...`. Simple, and what the Bookmarks API does; but URLs end up in logs. Uvicorn writes the full WebSocket path, token included, to its log on every connection (`"WebSocket /bookmarks/feed?token=eyJhbGciOi..." [accepted]`). Mitigate with short-lived, single-purpose tokens: an endpoint that issues a 30-second "ticket" for the socket, rather than the 30-minute access token.
- **The token in the first message.** Accept the connection, wait for an `{"token": ...}` message with a timeout, and close if it is invalid. Nothing leaks into URLs, at the cost of a little protocol of your own.
- **A subprotocol.** The second argument of `new WebSocket(url, protocols)` travels in the `Sec-WebSocket-Protocol` header, which the server reads from `websocket.headers` and must echo back with `accept(subprotocol=...)`. It is a header that was not meant for this, but some APIs use it.
- **A cookie.** Browsers send cookies with the handshake. But they also send them when a *different* site opens a socket to your API, a cross-site WebSocket hijack, so check the `Origin` header against an allow-list; CORS does not apply to WebSockets.

The API's dependency verifies the token with the same `user_id_from_token` helper that `get_current_user` now uses, and checks that the user still exists. It opens a short session of its own rather than using `SessionDep`, whose session would stay open, and keep a pooled connection, for as long as the socket lives. It goes in `app/security.py`:

```python
async def stream_user_id(conn: HTTPConnection, token: str,
                         settings: SettingsDep) -> int:
    """Authenticate a WebSocket or an event stream."""
    user_id = user_id_from_token(token, settings)
    if user_id is not None:
        async with conn.app.state.sessions() as session:
            if await session.get(User, user_id):
                return user_id
    if conn.scope["type"] == "websocket":
        raise WebSocketException(
            status.WS_1008_POLICY_VIOLATION, "Invalid token")
    raise HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


StreamUserId = Annotated[int, Depends(stream_user_id)]
```

`WebSocketException` closes the connection with code 1008, "policy violation", the code for refusing a client. It is raised before `accept()`, so the handshake itself fails: the test client raises `WebSocketDisconnect` with `code == 1008`, while Uvicorn answers the upgrade request with `HTTP 403`, which the `websockets` client library reports as "server rejected WebSocket connection: HTTP 403". An `HTTPException` raised before `accept()` also works: Starlette sends it as an ordinary HTTP response, which the test client raises as `WebSocketDenialResponse` with the status code and body.

> **Coming from JS/TS.** Socket.IO's `auth` option sends the token in the first packet of its own protocol, the second option above. Plain browser WebSockets leave the choice to you.

### Scaling past one process

`Feed` lives in the memory of one process. Run Uvicorn with four workers, or two containers, and a bookmark created through worker A reaches only the sockets connected to worker A. The fix is to publish through something every process subscribes to: Redis pub/sub, NATS, or PostgreSQL's own `LISTEN`/`NOTIFY`, which asyncpg exposes as `connection.add_listener(channel, callback)`. `Feed.publish` would then send a notification, and a listener task started in the lifespan would call the local inboxes. The endpoint code stays the same. The in-process link checker has the same limit, and the same answer: a shared queue.

## Server-sent events

Many "real-time" features only push from server to client: notifications, progress bars, a live feed. **Server-sent events** (SSE) do that over a plain HTTP response that never ends. The response has the type `text/event-stream`, and each event is a few `field: value` lines followed by an empty line. Browsers read it with the built-in `EventSource`, which also reconnects by itself and sends the last event id it saw in a `Last-Event-ID` header.

FastAPI 0.168 supports SSE directly in `fastapi.sse`: declare `response_class=EventSourceResponse` and write the endpoint as an async generator. Each yielded `ServerSentEvent` is encoded for you; `data=` is **always JSON-encoded** (a dict or Pydantic model becomes JSON, and even a plain string like `data="hi"` arrives quoted as `data: "hi"`—use `raw_data="hi"` for unquoted text):

```python
import asyncio
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.sse import EventSourceResponse, ServerSentEvent
from fastapi.testclient import TestClient

app = FastAPI()


@app.get("/count", response_class=EventSourceResponse)
async def count() -> AsyncIterator[ServerSentEvent]:
    for n in range(2):
        yield ServerSentEvent(data={"n": n}, event="tick",
                              id=str(n))
        await asyncio.sleep(0.1)


r = TestClient(app).get("/count")
print(r.headers["content-type"])
print(r.text)
```

```text
text/event-stream; charset=utf-8
event: tick
data: {"n": 0}
id: 0

event: tick
data: {"n": 1}
id: 1

```

`event:` names the event (`EventSource.addEventListener("tick", ...)` in the browser), `id:` sets the id for reconnects, and `retry:` (the `retry` field) tells the browser how many milliseconds to wait before reconnecting. When the generator is idle, FastAPI sends a comment line, `: ping`, every 15 seconds, so proxies that close quiet connections leave the stream alone. Before FastAPI had this built in, the same thing was written by hand as a `StreamingResponse` with `media_type="text/event-stream"` and a generator that formats the lines itself, or with the `sse-starlette` package; you will meet both in older code.

The Bookmarks API offers the feed both ways, reading from the same inbox. The route must come before `/{bookmark_id}` in the router, or `GET /bookmarks/events` would match the path parameter and fail with a 422 because `events` is not an integer:

```python
@router.get("/events", response_class=EventSourceResponse)
async def event_stream(
        user_id: StreamUserId,
        feed: FeedDep) -> AsyncIterator[ServerSentEvent]:
    with feed.subscribe(user_id) as inbox:
        while True:
            event = await inbox.get()
            yield ServerSentEvent(data=event,
                                  event=event["event"])
```

The token is a query parameter here too, because `EventSource` cannot set headers either. When the client disconnects, FastAPI stops iterating and closes the generator, which leaves the `with` block and unsubscribes. (In production, also check a shutdown `asyncio.Event` in the loop so idle streams exit promptly instead of waiting for `--timeout-graceful-shutdown`.) Against Uvicorn, with a WebSocket and an event stream open for the same user, saving a bookmark whose page answers 404 delivered a `created` event and then a `checked` event with `"link_ok": false` on both.

| | WebSocket | Server-sent events |
|---|---|---|
| Direction | both ways | server to client |
| Protocol | own framing after an HTTP upgrade | plain HTTP response |
| Browser API | `WebSocket` | `EventSource` |
| Reconnects | write it yourself | built in, with `Last-Event-ID` |
| Data | text or binary | UTF-8 text |
| Proxies, HTTP/2 | need upgrade support | work like any response |
| Auth from a browser | query, first message, cookie | query or cookie |

Choose SSE when the client only listens: it is simpler on both sides, reconnects for free and passes through every proxy that handles long responses. Choose WebSockets when the client also sends a steady stream of messages, as in chat, collaborative editing or games, or needs binary frames. For occasional client actions, SSE plus ordinary `POST` requests is usually enough.

> **Coming from JS/TS.** The browser side is identical to what you know: `new EventSource(url)` and `onmessage`. On the server, FastAPI's async generator replaces writing `res.write("data: ...\n\n")` in Express, or returning a `ReadableStream` from a SvelteKit endpoint.

## Testing the API

Chapter 15 covered pytest, fixtures and async tests; Chapter 18 showed `dependency_overrides`. This section puts them together into a suite for the Bookmarks API that runs against PostgreSQL.

### `TestClient` or `httpx.AsyncClient`

There are two ways to call the app in-process, without a server:

- **`TestClient(app)`** is synchronous. It runs the app on an event loop in a separate thread (through AnyIO), so tests are plain `def` functions. It supports WebSockets (`websocket_connect`) and, inside `with TestClient(app)`, runs the lifespan.
- **`httpx.AsyncClient(transport=httpx.ASGITransport(app=app))`** is asynchronous. It calls the app on the test's own event loop, so tests are `async def` and can `await` your own async code, such as an SQLAlchemy session, between requests. It has no WebSocket support, and it never runs the lifespan: the first lifespan example of this chapter fails under `ASGITransport` with the same `AttributeError` as under a bare `TestClient`. A test can enter `app.router.lifespan_context(app)` itself, or, as the Bookmarks tests do, put on `app.state` what the lifespan would have put there.

The thread matters most for the database. An asyncpg connection belongs to the event loop that opened it, so a test that opens a connection on its own loop and hands it to `TestClient`'s loop fails. Tests that share a database connection with the app use `ASGITransport`; tests that need the lifespan or WebSockets use `TestClient`. The Bookmarks suite has both.

> **Coming from JS/TS.** `ASGITransport` is the equivalent of Supertest's `request(app)` or of calling a Hono app's `app.request()` in Vitest: no port, no network, the app object called directly.

### A test database: SQLite or the real one

Chapter 17 ran ORM tests against in-memory SQLite: fast and nothing to install, but not PostgreSQL. It does not enforce foreign keys by default, handles time zones and types differently and locks differently, and anything Postgres-specific (`JSONB`, `ILIKE`, full-text search, `ON CONFLICT`) does not run on it at all. For an API that ships on Postgres, test on Postgres, and make each test fast and independent with one trick: **run every test inside a transaction and roll it back at the end.**

The fixture opens a connection, begins a transaction, and binds the session factory to that connection with `join_transaction_mode="create_savepoint"`. Every session the app opens joins the outer transaction, and every `session.commit()` in the app releases a **savepoint** instead of committing for real. At the end of the test the outer transaction rolls back and the tables are empty again. Nothing is ever committed, so tests cannot see each other's rows and there is nothing to clean up. `tests/conftest.py`:

```python
import asyncio
import os
from collections.abc import AsyncIterator, Callable

import httpx
import pytest
from sqlalchemy.ext.asyncio import (AsyncConnection,
                                    async_sessionmaker,
                                    create_async_engine)

os.environ["BOOKMARKS_JWT_SECRET"] = "test-secret-" * 3
DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://app:secret@localhost/app_test")

from app.database import Sessions
from app.feed import Feed
from app.links import LinkChecker
from app.main import app
from app.orm import Base, Bookmark, User
from app.security import get_current_user, password_hash


@pytest.fixture(scope="session")
def schema() -> None:
    async def create() -> None:
        engine = create_async_engine(DB_URL)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        await engine.dispose()
    asyncio.run(create())


@pytest.fixture
async def connection(
        schema: None) -> AsyncIterator[AsyncConnection]:
    engine = create_async_engine(DB_URL)
    async with engine.connect() as conn:
        transaction = await conn.begin()
        yield conn
        await transaction.rollback()
    await engine.dispose()


@pytest.fixture
def sessions(connection: AsyncConnection) -> Sessions:
    return async_sessionmaker(
        bind=connection, expire_on_commit=False,
        join_transaction_mode="create_savepoint")


# Note: because every session shares one AsyncConnection,
# asyncpg forbids concurrent queries on it—so tests run
# LinkChecker with workers=1 sequentially after POST.


def fake_web(request: httpx.Request) -> httpx.Response:
    if request.url.host == "down.test":
        raise httpx.ConnectError("refused", request=request)
    if request.url.path == "/gone":
        return httpx.Response(404)
    return httpx.Response(200)


@pytest.fixture
async def checker(
        sessions: Sessions) -> AsyncIterator[LinkChecker]:
    fake = httpx.MockTransport(fake_web)
    async with httpx.AsyncClient(transport=fake) as http:
        yield LinkChecker(sessions, http, Feed())


@pytest.fixture
async def client(
    sessions: Sessions, checker: LinkChecker,
) -> AsyncIterator[httpx.AsyncClient]:
    app.state.sessions = sessions
    app.state.feed = checker.feed
    app.state.checker = checker
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
            transport=transport,
            base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


PASSWORD = "correct horse 1"
PASSWORD_HASH = password_hash.hash(PASSWORD)  # hash once


@pytest.fixture
def make_user(sessions: Sessions):
    count = 0

    async def make(role: str = "user") -> User:
        nonlocal count
        count += 1
        user = User(email=f"user{count}@example.com",
                    password_hash=PASSWORD_HASH, role=role)
        async with sessions() as session:
            session.add(user)
            await session.commit()
        return user
    return make


@pytest.fixture
def make_bookmark(sessions: Sessions):
    async def make(owner: User, path: str = "/") -> Bookmark:
        bookmark = Bookmark(
            url=f"https://example.test{path}",
            title=f"Page {path}", owner_id=owner.id)
        async with sessions() as session:
            session.add(bookmark)
            await session.commit()
        return bookmark
    return make


@pytest.fixture
def login_as() -> Callable[[User], None]:
    def login(user: User) -> None:
        app.dependency_overrides[get_current_user] = (
            lambda: user)
    return login
```

The pieces:

- **`schema`** creates the tables once per run. It is session-scoped and synchronous, with its own `asyncio.run`, because pytest-asyncio's default fixture loop scope (`"function"`, as set up in Chapter 15) would otherwise give a session-scoped async fixture a loop that the tests do not share. Real projects often run `alembic upgrade head` here instead, which also tests the migrations.
- **`connection`** is the transaction per test. It creates an engine per test too, because pooled asyncpg connections are tied to the loop of the test that opened them; for a suite of hundreds of tests that is still only milliseconds each.
- **`checker`** is a real `LinkChecker` whose HTTP client uses `httpx.MockTransport` (Chapter 13): `down.test` refuses connections, `/gone` answers 404, everything else 200. No test touches the network. The checker's workers are *not* started; tests start them when they want jobs to run.
- **`client`** sets `app.state` the way the lifespan would and returns an `AsyncClient` on `ASGITransport`. After the test it clears `dependency_overrides`, so an override never leaks into the next test.
- **Factories** (`make_user`, `make_bookmark`) create rows with sensible defaults, so each test states only what matters to it. They are fixtures that return functions, the usual pytest pattern for factories; libraries such as factory_boy or polyfactory do the same with less code for large models. The password is hashed once at import: Argon2 is deliberately slow, and hashing in every factory call would dominate the run time.
- **`login_as`** overrides `get_current_user` to return a given user, which skips tokens entirely for tests that are not about authentication.

The environment variable is set before `app.main` is imported, because importing it reads the settings to configure CORS.

### Testing auth flows

Authentication tests should go through the real flow at least once: register, log in, use the token. `tests/test_auth.py` has a `login(client)` helper that does exactly that and returns the `Authorization` header, a test that it leads to `/auth/me`, and this one: overriding `get_settings` with a negative token lifetime produces a token that is already expired.

```python
async def test_expired_token(client: AsyncClient) -> None:
    settings = get_settings().model_copy(
        update={"token_minutes": -1})
    app.dependency_overrides[get_settings] = lambda: settings
    headers = await login(client)
    r = await client.get("/auth/me", headers=headers)
    assert r.status_code == 401
```

`model_copy(update=...)` returns a changed copy of the cached settings without touching the environment.

### Testing endpoints and background work

With the factories and `login_as`, most endpoint tests are a few lines. The link-check test creates a bookmark through the API, asserts that exactly one job was queued, then runs the real worker code: `start(workers=1)` followed by `stop()` processes everything in the queue and returns. The same pattern makes the job deterministic in any test, `tests/test_bookmarks.py`:

```python
import logging

import pytest
from httpx import AsyncClient

from app.links import LinkChecker


async def test_lists_only_own(
        client: AsyncClient, make_user, make_bookmark,
        login_as) -> None:
    ann, bob = await make_user(), await make_user()
    await make_bookmark(ann, "/a")
    await make_bookmark(bob, "/b")
    login_as(ann)
    r = await client.get("/bookmarks")
    assert [b["title"] for b in r.json()] == ["Page /a"]


@pytest.mark.parametrize(("url", "ok"), [
    ("https://example.test/", True),
    ("https://example.test/gone", False),
    ("https://down.test/", False),
])
async def test_link_check(client: AsyncClient, make_user,
                          login_as, checker: LinkChecker,
                          url: str, ok: bool) -> None:
    login_as(await make_user())
    r = await client.post("/bookmarks", json={
        "url": url, "title": "Page"})
    assert checker.queue.qsize() == 1
    checker.start(workers=1)
    await checker.stop()  # processes the queued job
    r = await client.get(f"/bookmarks/{r.json()['id']}")
    assert r.json()["link_ok"] is ok


async def test_dead_link_is_logged(
        client: AsyncClient, make_user, make_bookmark,
        login_as, checker: LinkChecker,
        caplog: pytest.LogCaptureFixture) -> None:
    ann = await make_user()
    login_as(ann)
    await make_bookmark(ann, "/gone")
    r = await client.post("/bookmarks/check-links")
    assert (r.status_code, r.json()) == (202, {"queued": 1})
    with caplog.at_level(logging.WARNING, logger="app"):
        checker.start(workers=1)
        await checker.stop()
    assert caplog.messages == [
        "Dead link https://example.test/gone: HTTP 404"]
```

`caplog` (Chapter 15) captures log records; `caplog.at_level(logging.WARNING, logger="app")` sets the level of the `app` logger for the block, and `caplog.messages` holds the formatted messages. Asserting on a log line is right here, because the log line *is* the feature: operations looks for dead links there.

Both users in `test_lists_only_own` get the addresses `user1@example.com` and `user2@example.com`, and so do the users of every other test, although `email` is unique. The tests pass because each one's rows are rolled back.

### Testing the lifespan and WebSockets

The last file starts the whole application with `with TestClient(app)`, so the lifespan runs: settings from the environment, a real engine, the HTTP client and four checker workers. It uses a SQLite file in `tmp_path`, because the app's own engine runs on `TestClient`'s loop, and `monkeypatch` replaces `is_alive` so the workers do not reach the network. `get_settings.cache_clear()` makes the `lru_cache`d settings read the patched environment. The start of `tests/test_live.py`:

```python
import asyncio
import logging
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import get_settings
from app.links import LinkChecker
from app.main import app
from app.orm import Base


async def create_schema(url: str) -> None:
    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()


async def always_alive(self: LinkChecker, url: str) -> bool:
    return True


@pytest.fixture
def live(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> Iterator[TestClient]:
    url = f"sqlite+aiosqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv("BOOKMARKS_DATABASE_URL", url)
    monkeypatch.setattr(LinkChecker, "is_alive",
                        always_alive)
    asyncio.run(create_schema(url))
    get_settings.cache_clear()
    with TestClient(app) as client:  # runs the lifespan
        yield client
    get_settings.cache_clear()


def get_token(client: TestClient) -> str:
    user = {"email": "ann@example.com",
            "password": "correct horse 1"}
    client.post("/auth/register", json=user)
    r = client.post("/auth/token", data={
        "username": user["email"],
        "password": user["password"]})
    return r.json()["access_token"]


def test_feed(live: TestClient) -> None:
    token = get_token(live)
    headers = {"Authorization": f"Bearer {token}"}
    with live.websocket_connect(
            f"/bookmarks/feed?token={token}") as ws:
        live.post("/bookmarks", headers=headers, json={
            "url": "https://example.test/", "title": "Ex"})
        created = ws.receive_json()
        checked = ws.receive_json()
    assert created["event"] == "created"
    assert created["bookmark"]["title"] == "Ex"
    assert checked == {"event": "checked", "id": 1,
                       "link_ok": True}
```

`test_feed` checks the whole chain at once: the `POST` publishes `created`, the queued job runs on a real worker started by the lifespan, and its `checked` event arrives on the same socket. `receive_json` blocks until a message arrives, so no sleeps are needed. Two more tests in the file connect with `token=x` and expect `WebSocketDisconnect` with code 1008, and send `X-Request-ID: req-42` to `/ready` and assert, with `caplog`, that the last record says `GET /ready 200` and carries that id in `vars(record)["request_id"]` (`vars`, because type checkers do not know the attribute that the logging filter adds to `LogRecord`).

The suite runs against a scratch database named by `TEST_DATABASE_URL`:

```text
$ uv run pytest -q
..........                                          [100%]
10 passed in 1.22s
```

Afterwards `SELECT count(*) FROM users` on the test database returns 0: every test's rows were rolled back.

> **Coming from JS/TS.** The transaction-per-test pattern is what Prisma users build with `$transaction` wrappers or tools such as `@quramy/jest-prisma`, and what Rails and Django do by default. In Python it takes one fixture, because SQLAlchemy can turn the app's own commits into savepoints.

## Observability: logs, health and tracing

A service you cannot see into is a service you debug by guessing. Three things make the Bookmarks API observable: one structured log line per request, a request id that ties together every line a request causes, and endpoints that tell the platform whether the process is alive and ready.

### Request logs with a request id

Chapter 12's `JsonFormatter` writes one JSON object per record. The request id lives in a `ContextVar` (Chapter 14), which is per asyncio task: each request sees its own value, and tasks created during a request inherit it. A logging **filter** copies it onto every record, `app/logs.py`:

```python
import json
import logging
import logging.config
from contextvars import ContextVar

request_id: ContextVar[str] = ContextVar("request_id",
                                         default="-")


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id.get()
        return True
```

`JsonFormatter` is Chapter 12's, with one more key, `"request_id": getattr(record, "request_id", "-")`, after `"logger"`. The configuration attaches the filter to the console handler:

```python
def setup_logging(level: str = "INFO") -> None:
    logging.config.dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {"rid": {"()": RequestIdFilter}},
        "formatters": {"json": {"()": JsonFormatter}},
        "handlers": {"console": {
            "class": "logging.StreamHandler",
            "formatter": "json", "filters": ["rid"]}},
        "loggers": {"app": {"level": level,
                            "handlers": ["console"]}},
    })
```

Only the `app` loggers are configured; Uvicorn's own loggers keep their format. The middleware from Chapter 18 grows into a request logger. It takes the id from an incoming `X-Request-ID` header, so an id set by a proxy or a calling service carries through, or makes a new one:

```python
@app.middleware("http")
async def log_requests(request: Request, call_next):
    rid = request.headers.get("x-request-id")
    rid = rid or uuid.uuid4().hex
    token = request_id.set(rid)
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = rid
        return response
    finally:
        took = round((time.perf_counter() - start) * 1000, 1)
        access_log.info("%s %s %d", request.method,
                        request.url.path, status,
                        extra={"fields": {"status": status,
                                          "ms": took}})
        request_id.reset(token)
```

`access_log` is `logging.getLogger("app.requests")`; the lifespan's "started" and "stopped" lines use `app.main`. This line replaces Uvicorn's access log, so run Uvicorn with `--no-access-log`. Here are the two lines from the Uvicorn run of the previous section for the `POST` that saved the dead link, reformatted across lines. The second comes from a checker worker, after the response, and carries the same id because `enqueue` passed it along:

```text
{"time": "2026-12-17 22:03:22,035", "level": "INFO",
 "logger": "app.requests",
 "request_id": "bffcaf320d1e4d7c8619719b64f7d9a5",
 "msg": "POST /bookmarks 201", "status": 201, "ms": 43.6}
{"time": "2026-12-17 22:03:22,054", "level": "WARNING",
 "logger": "app.links",
 "request_id": "bffcaf320d1e4d7c8619719b64f7d9a5",
 "msg": "Dead link http://127.0.0.1:8765/gone: HTTP 404"}
```

Search the log store for one id and you get the whole story of a request, including work done after it. For a streaming response the line is written when the headers go out, so its `ms` is the time to the first byte, not the life of the stream; the event stream of the previous section logged `GET /bookmarks/events 200` after 4.7 ms. Libraries such as structlog and asgi-correlation-id package the same ideas; the standard library is enough to start.

### Health and readiness

Orchestrators ask two different questions. **Liveness**: is the process working at all, or should it be restarted? **Readiness**: should it get traffic right now? A liveness check must not depend on the database, or a database outage makes the platform restart every healthy API process in a loop. A readiness check should, so traffic goes elsewhere while this instance cannot serve it:

```python
@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
async def ready(session: SessionDep):
    try:
        await session.execute(text("SELECT 1"))
    except (SQLAlchemyError, OSError):
        log.exception("Database not reachable")
        return problem(503, "Database not reachable")
    return {"status": "ready"}
```

With `BOOKMARKS_DATABASE_URL` pointing at a port where nothing listens, `/health` still answers `{'status': 'ok'}` and `/ready` answers 503 with the problem-details body of Chapter 18, `'detail': 'Database not reachable'`. Kubernetes calls these from its liveness and readiness probes; Docker's `HEALTHCHECK` and most load balancers take a single URL, usually the readiness one. Keep both cheap and unauthenticated, and keep them out of the public routes at the proxy if their output reveals anything.

### Tracing and metrics

Logs answer "what happened to this request". **Traces** answer "where did the time go" across services: each request becomes a tree of timed spans (the endpoint, each SQL query, each outgoing HTTP call), and the trace id travels to other services in the `traceparent` header. The standard is **OpenTelemetry**; its Python packages include instrumentations for FastAPI, SQLAlchemy, httpx and logging, which add the spans without code changes, and an exporter sends them to Jaeger, Grafana Tempo, Honeycomb or a vendor of your choice. **Metrics** (request rates, latency histograms, queue length) usually go to Prometheus, through OpenTelemetry or `prometheus-client`. Both need a collector to send to, so this book stops at the mention; once tracing is on, put the trace id into the log records the same way as the request id, and the two connect.

> **Coming from JS/TS.** The `ContextVar` request id is Node's `AsyncLocalStorage`, and the filter is what pino's `mixin` option does. OpenTelemetry's Python SDK mirrors `@opentelemetry/sdk-node` and its auto-instrumentations.

## Putting it together

Compared with Chapter 18, the Bookmarks API has three new modules, `app/links.py` (the checker), `app/feed.py` (the publish/subscribe hub) and `app/logs.py` (JSON logs with a request id); two new columns and one migration; settings for the database URL and the link timeout; `get_session` reading from `app.state`; a lifespan, `/health` and `/ready` in `app/main.py`; three new routes under `/bookmarks` (`POST /check-links`, the `/feed` WebSocket and the `/events` stream) plus the enqueue-and-publish step in `POST /bookmarks`; and ten tests, on a rolled-back PostgreSQL transaction and on a live app.

The two columns need that migration before the code runs on a real database: without it, the first `POST /bookmarks` fails with `column "link_ok" of relation "bookmarks" does not exist`. `uv run alembic revision --autogenerate -m "add link check columns"` detects both, and its `upgrade()` after the ruff post-write hook is:

```python
def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "bookmarks",
        sa.Column("link_ok", sa.Boolean(), nullable=True),
    )
    op.add_column(
        "bookmarks",
        sa.Column(
            "checked_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
```

Both columns are nullable, so the migration is safe on a table with rows, and old bookmarks read as "not checked yet". The test suite did not notice the missing migration because `conftest.py` builds the schema with `create_all`. A `schema` fixture that runs `command.upgrade(Config("alembic.ini"), "head")` and then `command.check(...)` from `alembic` would have caught it.

To run it against PostgreSQL, set `BOOKMARKS_JWT_SECRET` and `BOOKMARKS_DATABASE_URL`, apply the migrations with `uv run alembic upgrade head`, and start `uv run uvicorn app.main:app --no-access-log`. The Uvicorn run above did exactly that (with SQLite) and drove it with httpx and the `websockets` client library: register, log in, open the socket and the stream, save a dead link, and watch `created`, then `checked` with `"link_ok": false`, arrive on both. Its log showed the other side: `Waiting for application startup.`, the lifespan's `started` line, `Application startup complete.`, the request lines, and the rejected socket with a bad token as `"WebSocket /bookmarks/feed?token=bad" 403`.

Chapter 20 packages this service in a Docker image, runs it with several workers behind a proxy, and is where a real broker would replace `LinkChecker`'s in-memory queue and `Feed`'s in-memory subscribers.

## Sharp edges

- **Bare `TestClient(app)` and `ASGITransport` skip the lifespan**; use `with TestClient(app)`, or set `app.state` in a fixture.
- **A failing background task is invisible to the client** and stops the tasks queued after it.
- **Background tasks and in-process queues die with the process**; use a broker-backed queue for work that must happen.
- **A request's `SessionDep` in a long stream or socket** holds a pooled connection for its whole life; open short sessions instead.
- **Worker tasks don't inherit request context**; pass the request id (or anything else in a `ContextVar`) with the job.
- **`asyncio.TaskGroup` inside a WebSocket endpoint** can leak `CancelledError` when the test client closes the socket.
- **Tokens in query strings appear in server logs**; keep them short-lived.
- **CORS does not protect WebSockets**; check `Origin` when you authenticate by cookie.
- **In-memory pub/sub reaches only one process.**
- **A static route declared after `/{id}`** is shadowed by it.
- **A liveness check that touches the database** turns a database outage into a restart loop.
- **`dependency_overrides` outlive the test** unless a fixture clears them.

## Mental model checklist

- `BackgroundTasks` runs functions after the response, in the same process, one after another; nobody sees their errors but the log.
- A job queue separates "record the job" from "run the job" and survives restarts only if its store is outside the process.
- The lifespan is one async context manager around the application's life; what it opens before `yield` it closes after.
- `app.state` is reachable from requests, tasks and tests alike; lifespan dependencies only through `Depends`.
- A WebSocket endpoint is one coroutine per connection; disconnects surface as `WebSocketDisconnect` from `receive_*`.
- Server-sent events are a never-ending HTTP response of text events, with reconnects built into the browser.
- `ASGITransport` calls the app on the test's loop and skips the lifespan; `TestClient` uses its own thread and loop, and runs the lifespan in a `with` block.
- A test transaction plus `join_transaction_mode="create_savepoint"` turns the app's commits into savepoints that roll back after each test.
- A request id in a `ContextVar`, copied onto log records by a filter, ties every log line to its request.

## Key takeaways

- Use `BackgroundTasks` only for short work you can afford to lose; use a job queue (Celery, Dramatiq, ARQ, taskiq, procrastinate) for the rest.
- Create pools and clients once in a `lifespan` function, store them on `app.state` or in lifespan dependencies, and close them after `yield`.
- An in-process `asyncio.Queue` with a few workers gives back-pressure and clean shutdown (`Queue.shutdown()`), but not durability.
- Pass ids to jobs, open a new session in the worker, and log failures with the request id.
- Authenticate WebSockets and event streams explicitly, without `Authorization` headers, and close bad sockets with code 1008.
- Prefer SSE (`EventSourceResponse`) for one-way updates and WebSockets for two-way traffic; scale either with a shared pub/sub.
- Test on the real database with a rolled-back transaction per test, factories for data, and overrides for the current user and settings.
- Log one JSON line per request with a request id, and expose cheap `/health` and `/ready` endpoints.

## Review Questions

1. When does a function added with `tasks.add_task(...)` run, and where do a `def` task and an `async def` task run?
2. What does this print?

    ```python
    @app.get("/")
    async def index(tasks: BackgroundTasks) -> str:
        tasks.add_task(print, "task 1")
        print("endpoint")
        tasks.add_task(print, "task 2")
        return "ok"

    print(TestClient(app).get("/").json())
    ```

3. The first of two background tasks raises an exception under Uvicorn. What does the client receive, what happens to the second task, and where does the error appear?
4. Name four weaknesses of `BackgroundTasks` that a job queue addresses.
5. Your service uses `asyncio` throughout and runs on PostgreSQL; you would rather not operate Redis. Which job queue from the table fits, and why?
6. In a lifespan function, what runs before `yield`, what runs after it, and why is `async with` around the `yield` better than separate startup and shutdown hooks?
7. What does this print?

    ```python
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        print("start")
        yield
        print("stop")

    app = FastAPI(lifespan=lifespan)

    @app.get("/")
    def hi() -> str:
        return "hi"

    print(TestClient(app).get("/").json())
    with TestClient(app) as c:
        print(c.get("/").json())
    ```

8. What are `app.state`, the lifespan state and a lifespan dependency, and which of them can a test that uses `httpx.ASGITransport` provide without running the lifespan?
9. A test calls `TestClient(app).get("/")` on an endpoint that depends on `Depends(get_http, scope="lifespan")` and fails with `DependencyScopeError`. Why, and what is the fix?
10. Why does `LinkChecker` queue bookmark ids instead of `Bookmark` objects, and why does `check` open its own session?
11. What does `asyncio.Queue.shutdown()` change for `put_nowait` and for a worker waiting in `get()`? How does `shutdown(immediate=True)` differ?
12. Find the bug:

    ```python
    async def work(self) -> None:
        while True:
            bookmark_id = await self.queue.get()
            await self.check(bookmark_id)
            self.queue.task_done()
    ```

13. The worker tasks are created at startup. Why would `request_id.get()` inside a worker return `"-"` if `enqueue` did not pass the id along?
14. A WebSocket client closes the browser tab. What does the endpoint see, and with which close code? Which code does the Bookmarks API use to reject a bad token?
15. The live feed endpoint runs `send_events` as a task and loops over `receive_text()` itself. Why can't it simply loop over `inbox.get()` and `send_json()`?
16. Why does `get_feed` take an `HTTPConnection` rather than a `Request`?
17. Why can't the browser send the access token in an `Authorization` header to a WebSocket, and what are the four alternatives? What is the risk of the query-string option?
18. You authenticate WebSockets with a session cookie. What attack does that open, and what check prevents it?
19. The API runs as four Uvicorn workers. Which features of this chapter break, how, and what is the fix?
20. What does this endpoint send on the wire?

    ```python
    @app.get("/s", response_class=EventSourceResponse)
    async def s() -> AsyncIterator[ServerSentEvent]:
        yield ServerSentEvent(data={"a": 1}, event="x")
        yield ServerSentEvent(data="hi")
    ```

21. `GET /bookmarks/events` answers 422 with an error about `bookmark_id`. What is wrong in the router?
22. For a progress bar of a long export, and for a multiplayer whiteboard, would you choose SSE or WebSockets? Why?
23. When do you test with `TestClient`, and when with `httpx.AsyncClient` and `ASGITransport`? Why can't a test hand its asyncpg connection to an app running under `TestClient`?
24. Explain how `join_transaction_mode="create_savepoint"` lets the app call `commit()` while the test still rolls everything back.
25. Find the bug in this fixture, which a later test reveals:

    ```python
    @pytest.fixture
    def as_admin(admin: User) -> None:
        app.dependency_overrides[get_current_user] = (
            lambda: admin)
    ```

26. Why do the test factories use a password hash computed once at import?
27. What is the difference between `/health` and `/ready`, and why must the liveness check not query the database?
28. With the request logger of this chapter in place, why should Uvicorn run with `--no-access-log`, and what does the `ms` field mean for an event stream?
