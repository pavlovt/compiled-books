# HTTP Clients and APIs

Most automation scripts and most backends talk to other services over HTTP. This chapter covers the client side with httpx: sending requests, managing connections, errors and timeouts, authentication, concurrent requests with the async client, safe retries, pagination, rate limits, validating responses, scraping HTML when there is no API, and testing all of it without a network. It ends with a small, tested client for a paginated JSON API.

All output in this chapter comes from CPython 3.15.2 with httpx 0.29, Pydantic 2.14, stamina 26.2, respx 0.23 and Beautiful Soup 4.15.

## The landscape

Python has several HTTP clients, and you will meet all of them in existing code:

| Library | Where | Sync | Async | Notes |
|---|---|---|---|---|
| `urllib.request` | standard library | yes | no | low-level, awkward API |
| `requests` | PyPI | yes | no | the classic; huge ecosystem |
| `httpx` | PyPI | yes | yes | `requests`-like API, HTTP/2 |
| `aiohttp` | PyPI | no | yes | async client and server |

`urllib.request` needs no installation, which makes it handy in a one-file script, but you encode bodies and decode JSON yourself, and it raises on a 404:

```python
>>> import json, urllib.request
>>> API = "http://127.0.0.1:8000"
>>> with urllib.request.urlopen(f"{API}/users/1") as f:
...     print(f.status, json.load(f))
...
200 {'id': 1, 'name': 'user1'}
>>> urllib.request.urlopen(f"{API}/users/99")
urllib.error.HTTPError: HTTP Error 404: Not Found
```

`requests` has been the default third-party client for over a decade, and its API shaped the others. It is synchronous only and, by default, waits forever for a server that never answers. This book uses **httpx** (`uv add httpx`): it keeps the `requests` style, adds an async client with the same API, has timeouts on by default, supports HTTP/2 (install `httpx[http2]` and pass `http2=True`), and FastAPI's test client in Part III uses the same API (current Starlette versions prefer a separately packaged successor, `httpx2`, and fall back to `httpx`). `aiohttp` is an async-only client and server that you will find in older asyncio code.

> **Coming from JS/TS.** Node and browsers have `fetch` built in. In Python the built-in option is `urllib.request`, and almost everyone installs httpx or `requests` instead, as Node projects used to install `axios`. Like `fetch`, httpx does **not** raise on a 404 or 500 unless you ask; unlike `fetch`, it has a default timeout, and a normal response arrives with its body already read, so `.json()` is a plain method, not a promise.

The examples run against a small FastAPI app on `127.0.0.1:8000` (Chapter 16 shows how to write one), started with `uv run uvicorn demo_api:app --port 8000`, so that the output is reproducible. Its full source is listed in the Example Projects chapter, after Chapter 20. Its endpoints:

| Endpoint | Behaviour |
|---|---|
| `GET /users/{id}` | users 1 to 7; 404 otherwise |
| `GET /users?page=&per_page=` | the users, paged, with a `Link` header |
| `GET /events?cursor=` | the numbers 0–9, 4 at a time |
| `GET /flaky/{key}` | 503 with `Retry-After: 1` twice per key, then 200 |
| `GET /slow?seconds=` | sleeps, then answers |
| `GET /me` | needs `Authorization: Bearer s3cret` |
| `GET /download?mb=` | streams that many megabytes |
| `GET /books`, `/robots.txt` | a small HTML page and a robots file |

## First requests

`httpx.get`, `post`, `put`, `patch`, `delete`, `head`, `options` and `request` send one request and return a `Response`:

```python
>>> import httpx
>>> r = httpx.get(f"{API}/users/1")
>>> r.status_code, r.reason_phrase, r.http_version
(200, 'OK', 'HTTP/1.1')
>>> r.json()
{'id': 1, 'name': 'user1'}
>>> r.content
b'{"id":1,"name":"user1"}'
```

`.content` is the raw `bytes`, `.text` decodes them with the charset from `Content-Type`, and `.json()` parses them. `r.headers` is a case-insensitive mapping, so `r.headers["content-type"]` and `r.headers["Content-Type"]` are the same. `r.is_success` (2xx) and `r.is_error` (4xx or 5xx) classify the status, and `httpx.codes.NOT_FOUND` and friends name the numbers. httpx does **not** follow redirects unless you pass `follow_redirects=True`, unlike `requests` and `fetch`.

## The Client: connection pooling and shared settings

Each `httpx.get` call creates a client, opens a connection, sends one request and closes everything. For anything more, create an **`httpx.Client`** and reuse it. A client keeps a **connection pool**: later requests to the same host reuse the open TCP (and TLS) connection. On the local server, 100 requests took about 1.3 seconds with `httpx.get` and about 0.1 seconds through one client; with real latency and TLS handshakes the gap grows. A client also holds the shared configuration, given as `base_url=`, `headers=`, `timeout=`, `auth=` and so on, and as a context manager (`with httpx.Client(...) as client:`) it closes its connections at the end. In an application, create **one client** at startup, share it (a module-level object, or a FastAPI dependency with `lifespan`, Chapters 18 and 19) and close it at shutdown. A client per request throws the pool away and is the most common httpx performance mistake.

> **Coming from JS/TS.** Node's `fetch` keeps a global connection pool behind the scenes. In httpx the pool belongs to a `Client` that you create and close, like an undici `Agent` or an `axios.create({ baseURL })` instance created once and passed around. Note a pleasant difference from `new URL`: `Client(base_url="https://api.example.com/v1")` joined with `"/users"` keeps `/v1` (`.../v1/users`), whereas `new URL("/users", "https://api.example.com/v1")` drops `/v1`.

`client.build_request` builds a `Request` without sending it, which shows what httpx will put on the wire. Relative URLs are joined to `base_url`, `params` become the query string (a list repeats the key), and the body comes from one of four arguments:

```python
>>> c = httpx.Client(base_url="https://api.example.com/v1")
>>> params = {"q": "a b", "tag": ["x", "y"]}
>>> c.build_request("GET", "/users", params=params).url
URL('https://api.example.com/v1/users?q=a+b&tag=x&tag=y')
>>> req = c.build_request("POST", "/u", json={"a": [1]})
>>> req.headers["content-type"], req.content
('application/json', b'{"a":[1]}')
>>> req = c.build_request("POST", "/u", data={"a": "1 2"})
>>> req.headers["content-type"], req.content
('application/x-www-form-urlencoded', b'a=1+2')
>>> csv = ("report.csv", b"a,b\n1,2\n", "text/csv")
>>> req = c.build_request("POST", "/u", files={"file": csv})
>>> req.headers["content-type"].split(";")[0]
'multipart/form-data'
```

`json=` writes compact JSON; `data=` sends a URL-encoded form; `files=` sends `multipart/form-data`, each value a binary file object or a `(filename, content, content_type)` tuple, combined with `data=` for the other fields; `content=` sends `bytes` or `str` as they are. Headers passed to one call are merged with the client's.

## Status codes and errors

A 404 or 500 is a valid HTTP response, and httpx returns it like any other. **`raise_for_status()`** turns 4xx and 5xx into an exception, and returns the response otherwise, so it chains:

```python
>>> httpx.get(f"{API}/users/2").raise_for_status().json()
{'id': 2, 'name': 'user2'}
>>> r = httpx.get(f"{API}/users/99")
>>> r.status_code, r.json()
(404, {'detail': 'user not found'})
>>> try:
...     r.raise_for_status()
... except httpx.HTTPStatusError as e:
...     print(e.response.status_code, e.request.url.path)
...
404 /users/99
```

The message reads "Client error '404 Not Found' for url ..." plus a link to the MDN page for the status. Failures that produce no response, such as a refused connection, a DNS failure or a timeout, raise a subclass of **`httpx.RequestError`**:

```text
HTTPError
├── HTTPStatusError      raised by raise_for_status()
└── RequestError         no usable response
    ├── TransportError
    │   ├── TimeoutException: ConnectTimeout,
    │   │   ReadTimeout, WriteTimeout, PoolTimeout
    │   ├── NetworkError: ConnectError, ReadError,
    │   │   WriteError, CloseError
    │   └── ProtocolError, ProxyError, ...
    ├── DecodingError
    └── TooManyRedirects
```

```python
>>> try:
...     httpx.get("http://127.0.0.1:9/")
... except httpx.RequestError as e:
...     print(type(e).__name__, e.request.url)
...
ConnectError http://127.0.0.1:9/
```

Catch the narrowest class you can handle: `HTTPStatusError` to react to a status, `TransportError` to retry, `httpx.HTTPError` at the edge of a program. `InvalidURL` is not an `HTTPError`: a malformed URL is a bug, not a network failure.

> **Coming from JS/TS.** `fetch` rejects only on network failures, so you write `if (!res.ok) throw ...`; `raise_for_status()` is that check built in. Where a failed `fetch` gives a vague `TypeError`, httpx raises a specific class such as `ConnectError` or `ReadTimeout`.

## Streaming large downloads

`client.get` reads the whole body into memory. **`client.stream`** returns a context manager whose body has not been read yet, so you can write it to disk chunk by chunk:

```python
from pathlib import Path

import httpx

target = Path("download.bin")
with httpx.Client(base_url="http://127.0.0.1:8000") as c:
    with c.stream("GET", "/download", params={"mb": 5}) as r:
        r.raise_for_status()
        with target.open("wb") as f:
            for chunk in r.iter_bytes(chunk_size=64 * 1024):
                f.write(chunk)
print(r.num_bytes_downloaded, target.stat().st_size)
```

```text
5242880 5242880
```

Memory use stays at one chunk. `iter_text()` and `iter_lines()` decode as they go; `iter_raw()` skips `gzip` decoding. Inside a `stream` block, `.json()` and `.text` raise `ResponseNotRead` until you call `r.read()`. The `with` returns the connection to the pool even if you stop reading early.

## Timeouts

httpx applies a **5-second timeout by default**:

```python
>>> httpx.Client().timeout
Timeout(timeout=5.0)
>>> try:
...     httpx.get(f"{API}/slow", params={"seconds": 1},
...               timeout=0.2)
... except httpx.TimeoutException as e:
...     print(repr(e))
...
ReadTimeout('timed out')
>>> httpx.Timeout(10.0, connect=2.0)
Timeout(connect=2.0, read=10.0, write=10.0, pool=10.0)
```

The timeout is not a deadline for the whole request. It applies separately to four phases: **connect** (`ConnectTimeout`), **read**, for each chunk of the response (`ReadTimeout`), **write**, for each chunk of the request (`WriteTimeout`), and **pool**, waiting for a free connection (`PoolTimeout`). A number sets all four, `httpx.Timeout` sets them separately, and `None` disables a limit. Use a short connect timeout and a read timeout that fits the slowest legitimate response; override it per call with `timeout=`. Because the read timeout restarts with every chunk, a server that trickles a byte every few seconds can keep a request alive indefinitely; for a hard deadline, use `asyncio.timeout()` with the async client (Chapter 14).

> **Coming from JS/TS.** `fetch` has no timeout unless you pass `signal: AbortSignal.timeout(ms)`, which is a total deadline. `requests` has no default timeout either. ruff's rule `S113` flags `requests` calls without `timeout=` and httpx calls with `timeout=None`.

## Authentication

Most APIs take a token in the `Authorization` header. When it does not change, put it in the client's headers, loaded from the environment (Chapter 12), never from source code:

```python
>>> bearer = {"Authorization": "Bearer s3cret"}
>>> httpx.get(f"{API}/me", headers=bearer).json()
{'name': 'alice'}
```

For HTTP Basic authentication pass `auth=("user", "password")`, shorthand for `httpx.BasicAuth`. When authentication needs logic, such as refreshing a token after a 401 and retrying, write an **`httpx.Auth`** subclass. Its `auth_flow` is a generator (Chapter 5): it yields a request, receives the response, and may yield again:

```python
import httpx

tokens = iter(["expired", "s3cret"])


def fetch_token():
    token = next(tokens)
    print("fetched", token)
    return token


class RefreshingAuth(httpx.Auth):
    def __init__(self, get_token):
        self.get_token = get_token
        self.token = None

    def auth_flow(self, request):
        for attempt in range(2):
            if self.token is None or attempt:
                self.token = self.get_token()
            request.headers["Authorization"] = (
                f"Bearer {self.token}")
            response = yield request
            if response.status_code != 401:
                return


auth = RefreshingAuth(fetch_token)
api = "http://127.0.0.1:8000"
with httpx.Client(base_url=api, auth=auth) as client:
    print(client.get("/me").json())
    print(client.get("/me").json())
```

```text
fetched expired
fetched s3cret
{'name': 'alice'}
{'name': 'alice'}
```

The first request went out with the expired token, got a 401 and was resent with a fresh one; the second reused the cached token. The code calling `client.get` never sees the 401. For `AsyncClient`, override `async_auth_flow` when refreshing over the network, and guard the refresh with an `asyncio.Lock` so concurrent 401s do not trigger duplicate refreshes.

## Event hooks

**Event hooks** are functions the client calls with every request just before it is sent and every response as soon as its headers arrive. They are the place for logging, metrics and request IDs:

```python
>>> hooks = {
...     "request": [lambda q: print(">", q.url.path)],
...     "response": [lambda r: print("<", r.status_code)],
... }
>>> with httpx.Client(base_url=API, event_hooks=hooks) as c:
...     c.get("/users/42")
...
> /users/42
< 404
<Response [404 Not Found]>
```

A response hook runs before the body is read; call `response.read()` in it if you need the body. With `AsyncClient`, event hooks must be `async def` functions (and call `await response.aread()`); passing a plain sync function raises `TypeError`. Some code bases put `raise_for_status` in the response hooks so that no call can forget it. Real programs log with `logging` (Chapter 12); httpx itself logs every request at `INFO` on the `httpx` logger.

## The async client

`httpx.AsyncClient` has the same API as `Client`, with `await` before the calls and `async with` for the context manager. While one request waits for the network, the event loop runs the others. Chapter 14 covers asyncio; here is the pattern you need for HTTP. `asyncio.gather` runs coroutines concurrently and returns their results in order, and an `asyncio.Semaphore` caps how many run at once. Six requests that each take a second, three at a time:

```python
>>> import asyncio, time
>>> async def fetch(client, limit):
...     async with limit:
...         r = await client.get("/slow?seconds=1")
...         return r.raise_for_status().json()["slept"]
...
>>> async def main():
...     limit = asyncio.Semaphore(3)
...     async with httpx.AsyncClient(base_url=API) as client:
...         return await asyncio.gather(
...             *(fetch(client, limit) for _ in range(6)))
...
>>> start = time.perf_counter()
>>> asyncio.run(main())
[1.0, 1.0, 1.0, 1.0, 1.0, 1.0]
>>> round(time.perf_counter() - start)
2
```

Sequentially, this takes six seconds; without the semaphore, about one. With a thousand URLs and no semaphore you would open as many connections as the pool allows (`httpx.Limits`, 100 by default; later requests wait for a free one, which is where `PoolTimeout` comes from), which is how scripts get banned.

`asyncio.TaskGroup` is the structured alternative: if one task fails, it cancels the others and raises an `ExceptionGroup` (Chapter 7) when the block ends:

```python
>>> async def get_ok(c, url):
...     r = await c.get(url)
...     return r.raise_for_status()
...
>>> async def names(ids):
...     async with httpx.AsyncClient(base_url=API) as c:
...         async with asyncio.TaskGroup() as tg:
...             ts = [tg.create_task(get_ok(c, f"/users/{i}"))
...                   for i in ids]
...     return [t.result().json()["name"] for t in ts]
...
>>> asyncio.run(names([1, 2, 3]))
['user1', 'user2', 'user3']
```

> **Coming from JS/TS.** `asyncio.gather` is `Promise.all`, `gather(..., return_exceptions=True)` is `Promise.allSettled`, and the semaphore does the job of `p-limit`. One difference: a coroutine does nothing until it is awaited or wrapped in a task, whereas a promise starts running as soon as it is created.

## Retries

A request that fails with a connection error, a timeout, `429 Too Many Requests`, `502`, `503` or `504` often succeeds a moment later. A `400` or `404` will not, and retrying it only adds load.

Retrying is only safe when the request is **idempotent**, meaning that sending it twice has the same effect as sending it once. `GET`, `HEAD`, `PUT`, `DELETE` and `OPTIONS` are idempotent by definition; `POST` and `PATCH` are not. If a `POST` that creates an order times out, the server may have created the order before the connection dropped, and a retry creates a second one. APIs such as Stripe's accept an **`Idempotency-Key`** header: the client sends the same unique key with every retry, and the server returns the first result instead of acting again. A `ConnectError` is safe to retry for any method, because nothing was sent.

httpx has one built-in retry setting, `retries=` on the transport. It retries **only** `ConnectError` and `ConnectTimeout`, with waits of 0, 0.5, 1, 2 seconds and so on; a 503 comes back as is:

```python
>>> t = httpx.HTTPTransport(retries=3)
>>> with httpx.Client(base_url=API, transport=t) as c:
...     print(c.get("/flaky/transport").status_code)
...
503
```

Anything more needs your own loop or a library. Wait longer after each failure (**exponential backoff**), add randomness (**jitter**) so that clients that failed together do not retry together, cap the delay and the number of attempts, and honour **`Retry-After`** when the server sends it:

```python
import random
import time

import httpx

RETRY_STATUS = {429, 502, 503, 504}


def backoff(attempt, base=0.5, cap=30.0):
    # "full jitter": anything up to the exponential limit
    return random.uniform(0, min(cap, base * 2**attempt))


def get(client, url, *, attempts=4, **kwargs):
    for attempt in range(1, attempts + 1):
        last = attempt == attempts
        try:
            r = client.get(url, **kwargs)
        except httpx.TransportError:
            if last:
                raise
            delay = backoff(attempt)
        else:
            if r.status_code not in RETRY_STATUS or last:
                return r
            after = r.headers.get("Retry-After", "").strip()
            if after.isascii() and after.isdigit():
                delay = min(float(after), 30.0)
            else:
                delay = backoff(attempt)
        print(f"attempt {attempt} failed, sleep {delay}")
        time.sleep(delay)


with httpx.Client(base_url="http://127.0.0.1:8000") as c:
    r = get(c, "/flaky/demo")
    print(r.status_code, r.json())
```

```text
attempt 1 failed, sleep 1.0
attempt 2 failed, sleep 1.0
200 {'ok': True, 'attempt': 3}
```

The function only sends `GET`, so retrying is safe, and it returns the last response, leaving `raise_for_status()` to the caller. `Retry-After` may also hold an HTTP date; `email.utils.parsedate_to_datetime` parses it.

In production code, use a library instead of this loop. **tenacity** is the long-standing general-purpose retry decorator. **stamina** wraps it with good defaults (exponential backoff with jitter, at most 10 attempts and 45 seconds), an `on=` argument that decides what to retry, and a testing mode without waits; the worked example at the end of the chapter uses it.

## Pagination

APIs return large collections a page at a time. A **generator** (Chapter 5) hides the scheme behind a plain iterator, so callers write `for user in iter_users(client)` and never see a page. With **page numbers**, the client asks for page 1, 2, 3, ... until the server says there is no more:

```python
def iter_users(client, per_page=3):
    page = 1
    while True:
        params = {"page": page, "per_page": per_page}
        body = client.get("/users", params=params).json()
        yield from body["items"]
        if not body["has_more"]:
            return
        page += 1
```

With **cursors**, the server returns an opaque `next_cursor` to send back. Cursors stay correct when items are inserted while you page, which page numbers do not, so most large APIs use them. With **`Link` headers**, as GitHub does, the server sends the next page's URL in a header such as `Link: </users?page=2>; rel="next"`, which httpx parses into `response.links`:

```python
def iter_events(client):
    params = {}
    while True:
        body = client.get("/events", params=params).json()
        yield from body["data"]
        if body["next_cursor"] is None:
            return
        params = {"cursor": body["next_cursor"]}


def iter_links(client, url):
    while url:
        r = client.get(url).raise_for_status()
        yield from r.json()["items"]
        url = r.links.get("next", {}).get("url")
```

Real code also calls `raise_for_status()` in the first two. All three are lazy: a page is fetched only when its items are needed. With a hook that records requests, taking four users costs two requests:

```python
>>> from itertools import islice
>>> sent = []
>>> c = httpx.Client(base_url=API, event_hooks={
...     "request": [lambda req: sent.append(req.url.path)]})
>>> [u["name"] for u in islice(iter_users(c), 4)]
['user1', 'user2', 'user3', 'user4']
>>> len(sent)
2
>>> list(iter_events(c))
[0, 1, 2, 3, 4, 5, 6, 7, 8, 9]
>>> [u["id"] for u in iter_links(c, "/users")]
[1, 2, 3, 4, 5, 6, 7]
```

## Rate limits

Exceeding an API's rate limit gets you `429 Too Many Requests`, usually with `Retry-After`, which the retry loop above already honours. Better than recovering from 429s is not causing them. A **token bucket** allows short bursts but holds the average rate: it holds up to `capacity` tokens, refills at `rate` tokens per second, and every request takes a token or waits for one:

```python
import time


class TokenBucket:
    def __init__(self, rate, capacity):
        self.rate, self.capacity = rate, capacity
        self.tokens = capacity
        self.updated = time.monotonic()

    def acquire(self):
        while True:
            now = time.monotonic()
            gained = (now - self.updated) * self.rate
            self.tokens = min(self.capacity,
                              self.tokens + gained)
            self.updated = now
            if self.tokens >= 1:
                self.tokens -= 1
                return
            time.sleep((1 - self.tokens) / self.rate)


bucket = TokenBucket(rate=5, capacity=2)
start = time.monotonic()
for _ in range(6):
    bucket.acquire()
    print(f"{time.monotonic() - start:.1f}", end=" ")
```

```text
0.0 0.0 0.2 0.4 0.6 0.8
```

The first two calls use the burst capacity; after that, one passes every 0.2 seconds. Call `acquire()` before each request or from a request hook. This minimal class assumes `capacity >= 1` and single-threaded use; add a `threading.Lock` when sharing a `Client` across threads, and for `AsyncClient` await `asyncio.sleep` under an `asyncio.Lock`.

## Validating responses with Pydantic

`response.json()` returns dicts and lists typed as `Any`; nothing checks that `id` is an integer until some distant line fails. **Pydantic** validates data against a class with type hints and returns typed objects. Chapter 16 covers it in depth; a client needs three calls:

```python
>>> from pydantic import BaseModel, TypeAdapter
>>> from pydantic import ValidationError
>>> class User(BaseModel):
...     id: int
...     name: str
...
>>> User.model_validate(httpx.get(f"{API}/users/3").json())
User(id=3, name='user3')
>>> r = httpx.get(f"{API}/users", params={"per_page": 2})
>>> user_list = TypeAdapter(list[User])
>>> user_list.validate_python(r.json()["items"])
[User(id=1, name='user1'), User(id=2, name='user2')]
>>> User.model_validate_json(b'{"id": "7", "name": "x"}')
User(id=7, name='x')
>>> try:
...     User.model_validate({"id": "seven"})
... except ValidationError as e:
...     print([err["type"] for err in e.errors()])
...
['int_parsing', 'missing']
```

`model_validate` checks a Python object, `model_validate_json` parses and checks `bytes` or `str` in one step (pass `response.content`), and `TypeAdapter` validates types that are not models, such as a list of them. Compatible values are converted, so `"7"` became `7`. Printed, the `ValidationError` starts with "2 validation errors for User" and lists each field with a message such as "Field required". Undeclared fields are ignored by default, so a model can describe just the part of a response you use.

> **Coming from JS/TS.** This is the Zod pattern: `User.parse(await res.json())` becomes `User.model_validate(r.json())`, and the class is both the runtime validator and the static type.

## Scraping basics

When a site has no API, you can parse its HTML. **Beautiful Soup** (`uv add beautifulsoup4`) is the best-known parser, and with the standard library's `"html.parser"` backend it needs nothing else; **selectolax** is much faster, with a similar API, when you parse thousands of pages. Both select elements with CSS selectors:

```python
>>> from urllib.parse import urljoin
>>> from bs4 import BeautifulSoup
>>> url = f"{API}/books"
>>> soup = BeautifulSoup(httpx.get(url).text, "html.parser")
>>> for li in soup.select("li.book"):
...     link = li.select_one("a")
...     price = li.select_one(".price").get_text()
...     href = urljoin(url, link["href"])
...     print(link.get_text(), price, href)
...
Dune 9.99 http://127.0.0.1:8000/b/1
Emma 4.50 http://127.0.0.1:8000/b/2
```

`select` returns all matches and `select_one` the first or `None`; `urljoin` resolves relative links against the page URL. Scrape politely: check `robots.txt`, which the standard library parses; send a `User-Agent` that names your tool and a contact address instead of `python-httpx/0.29.0` or a fake browser; go slowly, with a token bucket and backoff on 429 and 503; cache what you fetched; and read the site's terms, because robots.txt is a convention, not a licence.

```python
>>> from urllib.robotparser import RobotFileParser
>>> robots = RobotFileParser()
>>> text = httpx.get(f"{API}/robots.txt").text
>>> robots.parse(text.splitlines())
>>> robots.can_fetch("book-bot", f"{API}/admin/users")
False
```

Pages that build their content with JavaScript contain little HTML to parse; look in the browser's network tab for the JSON API the page calls, or use a browser automation tool such as Playwright.

## Testing HTTP code

Tests should not need a network. httpx separates the client from the **transport** that sends requests, and **`httpx.MockTransport`** is a transport that calls your function with each `Request` and returns the `Response` it builds. Everything above the transport runs for real: base URLs, params, auth flows, hooks and `raise_for_status`. The handler can record requests, raise `httpx.ConnectError` to simulate a dead server, or fail twice and then succeed; the worked example below does all three. With `AsyncClient` the handler may be a plain or an `async` function.

`MockTransport` needs code that accepts a client from outside, which is good design anyway. When code creates its own client deep inside, **respx** patches httpx and matches requests by method and URL:

```python
>>> import respx
>>> with respx.mock(base_url="https://api.test") as router:
...     route = router.get("/users/1").mock(side_effect=[
...         httpx.Response(503),
...         httpx.Response(200, json={"id": 1}),
...     ])
...     print(httpx.get("https://api.test/users/1"))
...     print(httpx.get("https://api.test/users/1").json())
...     print(route.call_count)
...
<Response [503 Service Unavailable]>
{'id': 1}
2
```

A list `side_effect` returns one response per call. An unmatched request fails with `AllMockedAssertionError`, so a test cannot reach the real network by accident, and `route.calls` holds the requests for assertions. respx also works as a decorator and as a pytest fixture, `respx_mock`.

> **Coming from JS/TS.** `MockTransport` is like injecting a fake `fetch`; respx is the counterpart of `msw` or `nock`, which intercept below the code under test.

## Worked example: a paginated API client

The pieces combine into a client for the users API. It takes an `httpx.Client` from the caller, retries transient failures with stamina, follows the pagination and returns validated models. `users_api.py`:

```python
from collections.abc import Iterator

import httpx
import stamina
from pydantic import BaseModel

RETRY_STATUS = {429, 502, 503, 504}


class User(BaseModel):
    id: int
    name: str


class Page(BaseModel):
    items: list[User]
    has_more: bool


def should_retry(exc: Exception) -> bool | float:
    if isinstance(exc, httpx.HTTPStatusError):
        r = exc.response
        if r.status_code not in RETRY_STATUS:
            return False
        after = r.headers.get("Retry-After", "").strip()
        if after.isascii() and after.isdigit():
            return min(float(after), 30.0)
        return True
    return isinstance(exc, httpx.TransportError)


class UsersAPI:
    def __init__(self, client: httpx.Client):
        self.client = client

    @stamina.retry(on=should_retry, attempts=4)
    def get(self, url: str, **params) -> httpx.Response:
        r = self.client.get(url, params=params)
        return r.raise_for_status()

    def user(self, user_id: int) -> User:
        r = self.get(f"/users/{user_id}")
        return User.model_validate_json(r.content)

    def users(self, per_page: int = 50) -> Iterator[User]:
        page = 1
        while True:
            r = self.get("/users", page=page,
                         per_page=per_page)
            body = Page.model_validate_json(r.content)
            yield from body.items
            if not body.has_more:
                return
            page += 1
```

The `on=` hook returns `False` for errors not worth retrying, `True` to retry with stamina's backoff, and a number to wait exactly that many seconds, which is how `Retry-After` is honoured. Against the live server, with a timeout and a `User-Agent` set on the client:

```python
import httpx

from users_api import UsersAPI

client = httpx.Client(
    base_url="http://127.0.0.1:8000",
    timeout=httpx.Timeout(10.0, connect=3.0),
    headers={"User-Agent": "users-api/1.0"},
)
with client:
    api = UsersAPI(client)
    print(api.user(2))
    print([u.id for u in api.users(per_page=3)])
    print(api.get("/flaky/example").json())
```

```text
id=2 name='user2'
[1, 2, 3, 4, 5, 6, 7]
{'ok': True, 'attempt': 3}
```

The tests (pytest, Chapter 15) use `MockTransport`. `stamina.set_testing` turns the waits off, and `cap=True` keeps the decorator's own limit of four attempts. `test_users_api.py`:

```python
import httpx
import pytest
import stamina

from users_api import UsersAPI

USERS = [{"id": i, "name": f"u{i}"} for i in range(1, 6)]


@pytest.fixture(autouse=True)
def no_backoff():
    with stamina.set_testing(True, attempts=10, cap=True):
        yield


def api_for(handler):
    calls = []

    def record(request):
        calls.append(request.url.path)
        return handler(request)

    transport = httpx.MockTransport(record)
    client = httpx.Client(base_url="https://api.test",
                          transport=transport)
    return UsersAPI(client), calls


def fake_pages(request):
    page = int(request.url.params["page"])
    items = USERS[(page - 1) * 2 : page * 2]
    more = page * 2 < len(USERS)
    return httpx.Response(
        200, json={"items": items, "has_more": more})


def test_users_follows_pages():
    api, calls = api_for(fake_pages)
    users = api.users(per_page=2)
    assert [u.id for u in users] == [1, 2, 3, 4, 5]
    assert len(calls) == 3


def test_retries_503_then_succeeds():
    responses = iter([
        httpx.Response(503),
        httpx.Response(503, headers={"Retry-After": "9"}),
        httpx.Response(200, json={"id": 1, "name": "a"}),
    ])
    api, calls = api_for(lambda request: next(responses))
    assert api.user(1).name == "a"
    assert len(calls) == 3


def test_gives_up_after_four_attempts():
    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    api, calls = api_for(refuse)
    with pytest.raises(httpx.ConnectError):
        api.user(1)
    assert len(calls) == 4


def test_404_is_not_retried():
    api, calls = api_for(lambda r: httpx.Response(404))
    with pytest.raises(httpx.HTTPStatusError):
        api.user(9)
    assert calls == ["/users/9"]
```

```bash
uv run pytest -q test_users_api.py
```

```text
....                                                  [100%]
4 passed in 0.21s
```

The tests run without a server and without sleeping, and they cover the paths that are hardest to trigger against a real API: a flaky server, a dead one and a client error.

## Sharp edges

- **Forgetting `raise_for_status()`**: a 404 or 500 is returned, and `r.json()` parses the error body as if it were data.
- **A client per request**, or `httpx.get` in a loop, throws away the connection pool every time.
- **`timeout=None`**: one hung server hangs your script or exhausts your workers. The default is per phase, not a total deadline.
- **Retrying non-idempotent requests** without an idempotency key can repeat a payment; retrying without caps or jitter hammers a recovering server.
- **Unbounded `asyncio.gather`** over thousands of URLs gets you rate-limited or banned; use a semaphore.

## Mental model checklist

- A `Client` owns a connection pool and the shared settings: base URL, headers, timeout, auth, hooks. Create one per application and close it.
- 4xx and 5xx are responses until `raise_for_status()`; network failures and timeouts raise `RequestError` subclasses.
- `client.stream` gives an unread body to iterate in chunks; a normal request reads it all into memory.
- Timeouts apply per phase: connect, read, write and pool, 5 seconds each by default.
- An `httpx.Auth` flow is a generator that yields requests and receives responses.
- `AsyncClient` has the same API; `gather` or `TaskGroup` runs requests concurrently, and a semaphore limits them.
- Retry transient failures of idempotent requests with capped exponential backoff, jitter and `Retry-After`.
- A generator hides any pagination scheme and fetches pages lazily.
- `MockTransport` replaces the network below the client; respx intercepts httpx globally.

## Key takeaways

- Use httpx for new code: one API for sync and async, timeouts on by default, and a transport layer that makes testing easy.
- Create one `Client` or `AsyncClient` per application with `base_url`, default headers and an explicit `httpx.Timeout`, and inject it where it is needed.
- Call `raise_for_status()` on every response whose status you do not check yourself.
- Stream large downloads with `client.stream` and `iter_bytes`.
- Keep tokens out of source code; use a custom `httpx.Auth` for refresh logic and event hooks for logging.
- Limit concurrency with a semaphore and request rate with a token bucket; honour 429 and `Retry-After`.
- Use stamina or tenacity for retries, and retry only what is safe to repeat.
- Validate responses with Pydantic models that declare only the fields you use.
- Test clients with `MockTransport`, including the retry and error paths.

## Review Questions

1. Name four HTTP client libraries you may meet in Python code. Which support async, and which is in the standard library?
2. What does `httpx.get(url)` return when the server answers `500`? How do you make it raise instead?
3. What is the difference between `r.content`, `r.text` and `r.json()`?
4. Why should an application create one `httpx.Client` and reuse it, rather than call `httpx.get` for every request?
5. What does this print?

    ```python
    c = httpx.Client(base_url="https://api.test/v2")
    r = c.build_request("GET", "/items",
                        params={"tag": ["a", "b"]})
    print(r.url)
    ```

6. Which argument sends a JSON body, which an HTML form, and which a file upload? What `Content-Type` does each set?
7. What does `raise_for_status()` return when the status is 200, and why is that useful?
8. Name the exception classes for a refused connection, a server that accepts the connection but never answers, a `404` after `raise_for_status()`, and too many redirects. Which base class do they share?
9. Find the bug:

    ```python
    try:
        r = client.get("/report")
    except httpx.HTTPStatusError:
        print("server error")
    data = r.json()
    ```

10. Does httpx follow redirects by default? Do `requests` and `fetch`?
11. Why does a large download use `client.stream` instead of `client.get`? What happens if you call `r.json()` inside the `stream` block before reading?
12. What is httpx's default timeout, and what are its four phases?
13. What does `httpx.Timeout(10.0, connect=2.0)` configure?
14. A server sends one byte every three seconds for a minute. Does the default timeout stop the request? How would you enforce a total deadline?
15. Write a client that sends `Authorization: Bearer <token>` on every request, with the token read from the `API_TOKEN` environment variable.
16. In a custom `httpx.Auth`, what does `response = yield request` do? How does a flow resend a request after a 401?
17. When does a response event hook run, and what must it do to read the body?
18. Six requests of 0.5 seconds each run through `gather` with `Semaphore(2)`. About how long does the batch take?
19. What is the difference between `asyncio.gather` and `asyncio.TaskGroup` when one request fails?
20. Which HTTP methods are idempotent? Why is retrying a timed-out `POST /orders` dangerous, and how does an `Idempotency-Key` header help?
21. What does `httpx.HTTPTransport(retries=3)` retry, and what does it not retry?
22. What is jitter in retry backoff, and what problem does it prevent?
23. What two formats can a `Retry-After` header have? Write a function that returns the delay in seconds for either.
24. Write a generator `iter_items(client)` for an API that returns `{"results": [...], "next": "<url or null>"}`.
25. What is the advantage of cursor pagination over page numbers?
26. A token bucket has `rate=5` and `capacity=2`. Ten requests arrive at once. Roughly when does the last one go out?
27. What does Pydantic do with `{"id": "7", "name": "x", "extra": 1}` for a `User` model with `id: int` and `name: str`?
28. Which Pydantic call validates a list of `User` objects, and which validates the raw bytes of a response directly?
29. In the worked example, what do the three kinds of return value of the stamina `on=` hook mean?
30. How would you test that a client retries twice on `503` and then succeeds, without a server and without waiting for the backoff delays?
