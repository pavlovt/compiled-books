# FastAPI Foundations

Part III is about web backends, and it uses one framework: **FastAPI**. This chapter covers the foundations. It starts with what happens between a socket and your function (ASGI, Starlette and Uvicorn), then shows how FastAPI turns a function signature into path, query and body parsing, covers Pydantic v2 in depth, because almost everything FastAPI does goes through it, and then response models, status codes, error responses and the generated OpenAPI documentation. It ends with a small in-memory Bookmarks API split into routers. Chapter 17 puts it on a database, Chapter 18 adds dependencies, authentication and consistent errors, and Chapter 19 adds background work and a test suite.

All output in this chapter comes from CPython 3.15.2 with FastAPI 0.168, Starlette 1.10, Pydantic 2.14 and Uvicorn 0.58.

## How a request reaches your function

Four packages sit between the network and your code:

| Layer | Package | Job |
|---|---|---|
| Server | Uvicorn | sockets, HTTP parsing, the event loop |
| Toolkit | Starlette | routing, requests and responses, middleware |
| Framework | FastAPI | reads signatures, validates, documents |
| Validation | Pydantic | parses and serialises data with types |

The contract between the server and everything above it is **ASGI**, the Asynchronous Server Gateway Interface. An ASGI application is any async callable that takes three arguments: `scope`, a dict describing the connection (type, method, path, headers, query string), and two async functions, `receive` to read events such as body chunks and `send` to emit the response. Here is a complete application with no framework at all, called through FastAPI's test client:

```python
from fastapi.testclient import TestClient


async def app(scope, receive, send):
    print(scope["type"], scope["method"], scope["path"])
    await send({
        "type": "http.response.start", "status": 200,
        "headers": [(b"content-type", b"text/plain")],
    })
    await send({"type": "http.response.body", "body": b"hi"})


client = TestClient(app)
r = client.get("/hello")
print(r.status_code, r.text, r.headers["content-type"])
```

```text
http GET /hello
200 hi text/plain
```

The test client calls the application directly, with no socket or server, which is why the rest of this chapter can show real responses without starting anything. A real server such as Uvicorn does the same thing for every request that arrives over the network: parse the HTTP bytes, build `scope`, and `await app(scope, receive, send)` on its event loop.

Starlette is a small toolkit that implements ASGI with routing, `Request` and `Response` classes, middleware and that test client. FastAPI is a subclass of Starlette's application class that adds signature-driven parsing, Pydantic validation and OpenAPI generation:

```python
>>> from fastapi import FastAPI
>>> [cls.__name__ for cls in FastAPI.__mro__]
['FastAPI', 'Starlette', 'object']
```

So anything Starlette offers (middleware, `StaticFiles`, `StreamingResponse`, WebSockets) works in FastAPI unchanged. ASGI replaced **WSGI**, the older synchronous interface of Flask and classic Django, in which an app is a plain function called once per request and cannot hold a WebSocket open or await I/O.

> **Coming from JS/TS.** In Node the framework usually owns the server: `app.listen(3000)` in Express, or the adapter in SvelteKit. In Python the server is a separate program that imports your application object by name, like a function handed to `http.createServer`. You can swap Uvicorn for another ASGI server (Hypercorn, Granian) without touching the app.

### Installing and running

`uv add fastapi` installs only the framework. The usual choice is the `standard` extra:

```bash
uv add "fastapi[standard]"
```

It adds Uvicorn (with its faster event loop and file watcher), the `fastapi` command (package `fastapi-cli`), `httpx2` for the test client, `python-multipart` for forms, `email-validator` for `EmailStr`, Jinja2 and pydantic-settings. (Add `httpx` separately with `uv add httpx` when you import `httpx` directly, as in the next snippet.) A first application, in `main.py`:

```python
from fastapi import FastAPI

app = FastAPI(title="Hello API")


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "Hello, world"}
```

`fastapi dev` finds it on its own: with no argument it tries `main.py`, `app.py`, `api.py` and the same names inside an `app/` folder, then looks for an object called `app` or `api`:

```bash
uv run fastapi dev
```

```text
 ⚡️ Starting FastAPI in development mode
 🐍 Using import string: main:app (auto-discovered, use
    --verbose to learn more)
 🌐 Server started at http://127.0.0.1:8000
    Documentation at http://127.0.0.1:8000/docs

INFO:     Will watch for changes in these directories: [...]
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press
          CTRL+C to quit)
INFO:     Started reloader process [8268] using WatchFiles
INFO:     Started server process [23944]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     127.0.0.1:52954 - "GET / HTTP/1.1" 200 OK
```

(Blank lines are removed and long lines wrapped here.) The last line is a request from `curl http://127.0.0.1:8000/`, which received `{"message":"Hello, world"}`. The output also suggests recording the entry point in `pyproject.toml` as `[tool.fastapi]` with `entrypoint = "main:app"`, which saves the discovery step.

`fastapi dev` listens on `127.0.0.1` and restarts the process whenever a file changes. `fastapi run` is the production variant: no reloader, and it listens on `0.0.0.0`, all interfaces. Both are thin wrappers around Uvicorn, which you can also call directly: `uv run uvicorn main:app --reload`. The argument `main:app` is an **import string**: module `main`, attribute `app`. The server imports the module and looks the attribute up, which is why the application has to be a module-level object. Chapter 20 covers workers, proxies and the production settings.

### `def` or `async def`: the blocking trap

FastAPI accepts both kinds of endpoint function and runs them differently:

- An `async def` endpoint runs **on the event loop**, as a coroutine.
- A plain `def` endpoint runs **in a thread pool** (AnyIO's, 40 threads by default), so the event loop stays free while it blocks.

The difference matters when an endpoint blocks. This script sends four concurrent requests to each of three endpoints that wait half a second, using `httpx.ASGITransport`, which, like the test client, calls the app directly, but on the script's own event loop:

```python
import asyncio
import time

import httpx
from fastapi import FastAPI

app = FastAPI()


@app.get("/sync")
def sync_sleep():
    time.sleep(0.5)  # runs in a worker thread


@app.get("/async")
async def async_sleep():
    await asyncio.sleep(0.5)  # yields to the loop


@app.get("/blocking")
async def blocking_sleep():
    time.sleep(0.5)  # blocks the event loop


async def main():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://t"
    ) as client:
        for path in ("/sync", "/async", "/blocking"):
            start = time.perf_counter()
            await asyncio.gather(
                *(client.get(path) for _ in range(4))
            )
            took = time.perf_counter() - start
            print(f"{path:10} 4 requests in {took:.1f} s")


asyncio.run(main())
```

```text
/sync      4 requests in 0.5 s
/async     4 requests in 0.5 s
/blocking  4 requests in 2.0 s
```

The sync endpoint's four sleeps ran in four threads; the async endpoint's four coroutines waited together. The third endpoint is the trap: it is declared `async`, so FastAPI runs it on the loop, and `time.sleep` blocks the loop, so the requests run one after another. On a real server, every other request, to any endpoint, waits too. The same happens with any blocking call inside `async def`: `requests.get`, a synchronous database driver, `open(...).read()` on a slow disk, or a long CPU-bound loop.

The rules that follow:

- Use `async def` when everything the endpoint waits on is awaitable (`httpx.AsyncClient`, an async database driver, `asyncio.sleep`).
- Use plain `def` when the endpoint calls blocking libraries. It is not slower in any way that matters for I/O-bound work.
- Inside `async def`, push an unavoidable blocking call to a thread with `await asyncio.to_thread(fn, ...)` (Chapter 14), and CPU-heavy work to a process pool.

> **Coming from JS/TS.** Node has the same trap: `fs.readFileSync` or a tight loop in a handler freezes the whole server. Python's difference is the escape hatch: a plain `def` endpoint gets a thread, so blocking code that would be a bug in Node is fine in Python, as long as it is not marked `async`.

## Path operations

FastAPI calls an endpoint a **path operation**: a path plus an HTTP method. The application has one decorator per method, `@app.get`, `@app.post`, `@app.put`, `@app.patch` and `@app.delete` (plus `head`, `options` and `trace`), each taking the path. As Chapter 10 showed, `app.get("/")` is a call that returns a decorator, which registers the function and returns it unchanged, so you can still call it directly in a test.

### Path and query parameters

FastAPI reads each parameter of the function and decides where its value comes from:

1. A name that appears in the path template, as in `/items/{item_id}`, is a **path parameter**.
2. A parameter whose type is a Pydantic model is the **request body**.
3. Any other parameter of a simple type (`int`, `str`, `bool`, `list[str]` and so on) is a **query parameter**.

The type annotation drives conversion and validation; `Annotated` adds constraints and metadata with `Query(...)` and `Path(...)`:

```python
from typing import Annotated

from fastapi import FastAPI, Path, Query
from fastapi.testclient import TestClient

app = FastAPI()


@app.get("/items/latest")
def latest_item():
    return {"item_id": "latest"}


@app.get("/items/{item_id}")
def read_item(
    item_id: Annotated[int, Path(ge=1)],
    q: str | None = None,
):
    return {"item_id": item_id, "q": q}


@app.get("/search")
def search(
    term: Annotated[str, Query(min_length=2)],
    page: Annotated[int, Query(ge=1)] = 1,
    tag: Annotated[
        list[str], Query(default_factory=list)
    ],
):
    return {"term": term, "page": page, "tag": tag}


client = TestClient(app)
```

```python
>>> client.get("/items/42").json()
{'item_id': 42, 'q': None}
>>> client.get("/items/42?q=red").json()
{'item_id': 42, 'q': 'red'}
>>> client.get("/items/latest").json()
{'item_id': 'latest'}
>>> r = client.get("/items/forty-two")
>>> r.status_code, r.json()["detail"][0]["type"]
(422, 'int_parsing')
>>> client.get("/items/0").json()["detail"][0]["msg"]
'Input should be greater than or equal to 1'
>>> client.get("/search?term=py&tag=a&tag=b").json()
{'term': 'py', 'page': 1, 'tag': ['a', 'b']}
>>> r = client.get("/search", params={"page": 2})
>>> r.status_code, r.json()["detail"][0]["loc"]
(422, ['query', 'term'])
```

The path segment `"42"` arrived as text and the function received the integer `42`. Invalid input never reaches your function: FastAPI answers `422 Unprocessable Content` with a list of errors, each with a `loc` saying where the bad value was. Some details:

- A query parameter with a default is optional; without one it is required (`term` above). `str | None = None` is the usual "optional, may be absent" form.
- A list parameter needs an explicit `Query()`. A bare `tag: list[str] = []` is read from the body instead, so on a `GET` the query string `?tag=a&tag=b` is silently ignored and the function gets `[]`. With `Query()`, repeated keys fill the list.
- Routes are matched **in the order they were declared**. `/items/latest` is declared before `/items/{item_id}`; in the other order, `latest` would be parsed as an item ID and fail with a 422.
- `Query` and `Path` accept the same constraints as Pydantic's `Field`: `ge`, `gt`, `le`, `lt`, `min_length`, `max_length`, `pattern`, plus `alias`, `description` and `deprecated` for the docs. A `{file_path:path}` placeholder matches the rest of the path, slashes included.

The older style puts the marker in the default value, `page: int = Query(1, ge=1)`. You will see it in existing code; `Annotated` is preferred because the default stays a normal default and the function is still callable without FastAPI.

### Request bodies

A parameter typed with a Pydantic model is read from the JSON body, and it combines freely with path and query parameters:

```python
from pydantic import BaseModel


class ItemIn(BaseModel):
    name: str
    price: float


@app.put("/items/{item_id}")
def replace_item(item_id: int, item: ItemIn,
                 notify: bool = False):
    return {"id": item_id, "notify": notify,
            **item.model_dump()}
```

```python
>>> r = client.put("/items/5?notify=yes",
...                json={"name": "Pen", "price": "1.5"})
>>> r.json()
{'id': 5, 'notify': True, 'name': 'Pen', 'price': 1.5}
>>> r = client.put("/items/5", json={"name": "Pen"})
>>> r.json()["detail"][0]["loc"]
['body', 'price']
```

The query string `notify=yes` became `True` and the JSON string `"1.5"` became a float: Pydantic's lax mode, covered below. A missing field is reported with a `loc` that starts with `body`. With two model parameters, FastAPI expects a JSON object with one key per parameter name; `Body(embed=True)` asks for that shape even for a single model, and `Annotated[int, Body()]` reads a single scalar from the body.

### Headers, cookies and the raw request

`Header()` and `Cookie()` work like `Query()`. For headers, FastAPI converts underscores in the parameter name to hyphens, so `user_agent` reads `User-Agent`:

```python
from fastapi import Cookie, Header


@app.get("/whoami")
def whoami(
    user_agent: Annotated[str | None, Header()] = None,
    session: Annotated[str | None, Cookie()] = None,
):
    return {"ua": user_agent, "session": session}
```

```python
>>> client.get("/whoami",
...            headers={"Cookie": "session=abc"}).json()
{'ua': 'testclient', 'session': 'abc'}
```

A parameter annotated with `Request` (from `fastapi`) receives Starlette's request object instead: the escape hatch for anything the declarative parameters do not cover, such as the raw body, all headers or the client address. Authentication headers are better handled with dependencies, in Chapter 18.

> **Coming from JS/TS.** In Express, `req.params`, `req.query` and `req.body` are untyped, every query value is a string (or an array, or a nested object, depending on the parser), and the body is only there if you added `express.json()`. You then validate with Zod by hand. FastAPI folds all of that into the signature: the declared types are the parser, the validator and, below, the documentation.

## Pydantic models in depth

Chapter 13 used Pydantic to validate API responses. On the server it does more: it validates every request, shapes every response and produces the JSON Schema that the documentation is built from. This section uses one evolving model, a bookmark.

### Fields, defaults and required values

A model is a class that inherits from `BaseModel`, with annotated class attributes as fields:

```python
>>> import itertools
>>> from pydantic import BaseModel, Field, HttpUrl
>>> ids = itertools.count(1)
>>> class Bookmark(BaseModel):
...     id: int = Field(default_factory=lambda: next(ids))
...     url: HttpUrl
...     title: str
...     tags: list[str] = []
...     notes: str | None = None
...
>>> a = Bookmark(url="https://python.org", title="Python")
>>> a.id, a.url, a.notes
(1, HttpUrl('https://python.org/'), None)
>>> b = Bookmark(url="https://pypi.org", title="PyPI")
>>> a.tags.append("lang")
>>> b.id, b.tags
(2, [])
```

`HttpUrl` validated the URL and normalised it with a trailing slash. `default_factory` is called for each instance. And unlike a function default or a plain dataclass field, the mutable default `[]` is safe: Pydantic copies it, so `b.tags` did not receive `a`'s tag. The `__init__` accepts keyword arguments only.

Whether a field is required depends only on whether it has a default, not on whether its type allows `None`:

| Declaration | Required? | May be `None`? |
|---|---|---|
| `title: str` | yes | no |
| `title: str = "x"` | no | no |
| `notes: str \| None` | **yes** | yes |
| `notes: str \| None = None` | no | yes |

The third row surprises TypeScript developers, for whom `notes?: string` and `notes: string | undefined` are close cousins: a model with `notes: str | None` and no default rejects input without `notes` with a `missing` error, and accepts an explicit `None`.

### Constraints with `Field` and `Annotated`

`Field` adds constraints and metadata to a field. Putting it inside `Annotated` creates a reusable constrained type:

```python
>>> from typing import Annotated
>>> Title = Annotated[str, Field(min_length=1,
...                               max_length=200)]
>>> Tag = Annotated[str, Field(pattern=r"^[a-z0-9-]+$")]
>>> class BookmarkIn(BaseModel):
...     url: HttpUrl
...     title: Title
...     tags: Annotated[list[Tag], Field(max_length=10)] = []
...     rating: Annotated[int, Field(ge=1, le=5)] = 3
...
>>> m = BookmarkIn(url="https://x.org", title="X")
>>> m.tags, m.rating
([], 3)
```

Numeric constraints are `gt`, `ge`, `lt`, `le` and `multiple_of`; strings and collections take `min_length` and `max_length`; strings take `pattern`. `description`, `examples` and `title` end up in the JSON Schema and so in the API documentation. `alias` names the key used in the input when it differs from the attribute name, as for a JSON key `"class"` that is a Python keyword.

### Nested models and `ValidationError`

A field can be another model, or a list or dict of them, and validation recurses. When it fails, the `ValidationError` collects **every** error, not just the first, each with a location path:

```python
>>> from pydantic import ValidationError
>>> class Folder(BaseModel):
...     name: str
...     bookmarks: list[BookmarkIn]
...
>>> data = {"name": "Reading", "bookmarks": [
...     {"url": "https://a.org", "title": "A"},
...     {"url": "not a url", "title": "", "rating": 9},
... ]}
>>> try:
...     Folder.model_validate(data)
... except ValidationError as e:
...     err = e
...
>>> err.error_count()
3
>>> for e in err.errors():
...     print(e["loc"], e["type"])
...
('bookmarks', 1, 'url') url_parsing
('bookmarks', 1, 'title') string_too_short
('bookmarks', 1, 'rating') less_than_equal
>>> sorted(err.errors()[2])
['ctx', 'input', 'loc', 'msg', 'type', 'url']
>>> err.errors()[2]["input"], err.errors()[2]["ctx"]
(9, {'le': 5})
```

Each error is a dict. `type` is a stable machine-readable code (`missing`, `int_parsing`, `url_parsing`), the thing to test against; `loc` is the path to the value, field names and list indexes; `msg` is a human-readable message that may change between versions; `input` is the offending value; `ctx` holds the constraint's parameters, when there are any; and `url` links to the documentation for that error type. `str(err)` gives the multi-line report you see in tracebacks, starting with "3 validation errors for Folder", and `err.json()` gives the list as JSON. FastAPI's 422 responses, later in this chapter, are this same list with `body`, `query` or `path` prepended to each `loc`.

### Validators

Constraints cover the common cases. For anything else, write a **validator**. `field_validator` runs a class method for one or more fields; by default it runs **after** Pydantic's own parsing, so it receives a value of the declared type:

```python
>>> from pydantic import field_validator, model_validator
>>> class Tagged(BaseModel):
...     tags: list[str] = []
...     @field_validator("tags", mode="before")
...     @classmethod
...     def split_string(cls, v):
...         return v.split(",") if isinstance(v, str) else v
...     @field_validator("tags")
...     @classmethod
...     def normalise(cls, tags: list[str]) -> list[str]:
...         return sorted({t.strip().lower() for t in tags
...                        if t.strip()})
...
>>> Tagged(tags=["Python", "web ", "python"]).tags
['python', 'web']
>>> Tagged(tags="API, Docs,,").tags
['api', 'docs']
```

The `mode="before"` validator sees the raw input before any parsing, here so that a comma-separated string is accepted where a list is declared. The after validator normalises the result. A validator returns the value to keep; to reject a value, raise `ValueError`, and Pydantic turns it into an error of type `value_error`. Do not use `assert` for this: assertions disappear under `python -O`.

The same functions can be attached to a type instead of a model, with `AfterValidator(fn)` or `BeforeValidator(fn)` inside `Annotated`, as in `Tags = Annotated[list[str], AfterValidator(normalise)]`. The worked example uses that to share its tag normalisation between two models.

A check that involves several fields is a `model_validator`. In `mode="after"` it is an instance method that receives the validated model and returns it:

```python
>>> from datetime import date
>>> class Period(BaseModel):
...     start: date
...     end: date
...
...     @model_validator(mode="after")
...     def check_order(self):
...         if self.end < self.start:
...             raise ValueError("end is before start")
...         return self
...
>>> try:
...     Period(start="2026-03-01", end="2026-02-01")
... except ValidationError as e:
...     print(e.errors()[0]["msg"])
...
Value error, end is before start
```

### Computed fields

`@computed_field` on a property includes a derived value in serialisation and in the output schema:

```python
>>> from pydantic import computed_field
>>> class BookmarkOut(BaseModel):
...     url: HttpUrl
...     @computed_field
...     @property
...     def domain(self) -> str:
...         return self.url.host or ""
...
>>> out = BookmarkOut(url="https://python.org")
>>> out.model_dump(mode="json")
{'url': 'https://python.org/', 'domain': 'python.org'}
```

A computed field is output only: it is ignored when validating input.

### Serialisation

`model_dump` turns a model into a dict, recursively. By default it keeps Python objects (`HttpUrl`, `datetime`); `mode="json"` converts them to JSON-compatible types, and `model_dump_json` goes straight to a JSON string, in Rust, without building the dict first:

```python
>>> b = Bookmark(url="https://python.org", title="Python")
>>> b.model_dump()["url"], b.model_dump(mode="json")["url"]
(HttpUrl('https://python.org/'), 'https://python.org/')
>>> b.model_dump_json(include={"id", "title", "notes"})
'{"id":3,"title":"Python","notes":null}'
>>> b.model_dump(exclude_none=True, exclude={"url"})
{'id': 3, 'title': 'Python', 'tags': []}
>>> b.model_dump(exclude_unset=True)
{'url': HttpUrl('https://python.org/'), 'title': 'Python'}
```

`exclude_none` drops fields whose value is `None`; `exclude_unset` drops fields that were not given in the input, even if they have a value from a default; `include` and `exclude` take sets of field names. `exclude_unset` is what makes `PATCH` endpoints work: the dump contains only what the client sent. (The `id` there was set by its factory, which does not count as "set".)

For a JSON API with camelCase keys, an **alias generator** maps every field name, and `by_alias=True` uses the aliases on output:

```python
>>> from pydantic import ConfigDict
>>> from pydantic.alias_generators import to_camel
>>> class Event(BaseModel):
...     model_config = ConfigDict(alias_generator=to_camel,
...                               validate_by_name=True)
...     created_at: int
...     is_public: bool = False
...
>>> e = Event.model_validate({"createdAt": 1,
...                           "isPublic": True})
>>> e.model_dump(by_alias=True)
{'createdAt': 1, 'isPublic': True}
```

Input accepts the alias by default; `validate_by_name=True` also accepts the Python name. FastAPI serialises responses by alias by default.

### `model_config`

Model-wide behaviour is set with a `ConfigDict` assigned to `model_config`. The settings you will use most:

| Setting | Effect |
|---|---|
| `extra="forbid"` | unknown keys are an error (default `"ignore"`) |
| `extra="allow"` | unknown keys are kept as extra attributes |
| `str_strip_whitespace=True` | strip strings before validating |
| `frozen=True` | immutable; hashable if all fields are hashable |
| `from_attributes=True` | validate from any object's attributes |
| `validate_assignment=True` | re-validate on attribute assignment |
| `strict=True` | no type coercion (next section) |

```python
>>> class Strict(BaseModel):
...     model_config = ConfigDict(extra="forbid",
...                               str_strip_whitespace=True)
...     title: str
...
>>> Strict(title="  padded  ").title
'padded'
>>> try:
...     Strict(title="x", url="https://x.org")
... except ValidationError as e:
...     print(e.errors()[0]["type"], e.errors()[0]["loc"])
...
extra_forbidden ('url',)
```

`extra="forbid"` is a good default for request bodies: a client that misspells `title` as `tilte` gets an error instead of a silently ignored field. Leave it off for models that read other people's APIs, where new fields appear without notice.

`from_attributes=True` lets `model_validate` read the attributes of an arbitrary object, such as a dataclass or, in Chapter 17, an SQLAlchemy row, instead of the keys of a dict; the worked example uses it. `frozen=True` makes assigning to a field raise a `ValidationError` of type `frozen_instance`, and makes instances hashable when all field values are hashable (a `list` field still raises `TypeError` on `hash()`).

### Strict and lax mode

By default Pydantic is **lax**: it converts input when the conversion is unambiguous. That suits HTTP, where query strings are always text:

| Field type | Input | Lax result |
|---|---|---|
| `int` | `"1"` | `1` |
| `int` | `1.0` | `1` |
| `int` | `1.5` | error `int_from_float` |
| `bool` | `"yes"`, `"on"`, `"1"` | `True` |
| `bool` | `2` | error `bool_parsing` |
| `str` | `1` | error `string_type` |
| `date` | `"2026-01-01"` | `date(2026, 1, 1)` |

Note the last-but-one row: numbers are not turned into strings. **Strict** mode turns the conversions off. It can be set for a whole model (`ConfigDict(strict=True)`), for one field (`Field(strict=True)`), or for one call:

```python
>>> class Count(BaseModel):
...     n: int
...
>>> Count.model_validate({"n": "1"})
Count(n=1)
>>> try:
...     Count.model_validate({"n": "1"}, strict=True)
... except ValidationError as e:
...     print(e.errors()[0]["type"])
...
int_type
>>> Count.model_validate_json('{"n": 1}', strict=True)
Count(n=1)
```

Strict JSON validation still accepts what JSON cannot express natively: a `datetime` field accepts an ISO 8601 string from `model_validate_json` even in strict mode, while `model_validate` in strict mode wants a real `datetime` object. FastAPI validates request data in lax mode, which is what you want for query parameters; mark individual body fields strict where a coercion would hide a client bug.

### `TypeAdapter`

`TypeAdapter`, previewed in Chapter 13, gives the same validation, serialisation and schema to any type, not just models:

```python
>>> from pydantic import TypeAdapter
>>> PageSize = TypeAdapter(Annotated[int, Field(ge=1)])
>>> PageSize.validate_python("25")
25
>>> PageSize.json_schema()
{'minimum': 1, 'type': 'integer'}
>>> many = TypeAdapter(list[BookmarkIn])
>>> items = many.validate_json(
...     b'[{"url": "https://a.org", "title": "A"}]')
>>> many.dump_json(items, include={0: {"title"}})
b'[{"title":"A"}]'
```

Build a `TypeAdapter` once, at module level: constructing it compiles a validator, which is the expensive part. That is also the reason Pydantic is fast. Pydantic 2 is a rewrite of Pydantic 1 around **pydantic-core**, a validation engine written in Rust. When a class is created, Pydantic compiles its annotations into a validator tree inside the Rust extension; validating then runs mostly outside the interpreter, and `model_validate_json` parses JSON and validates it in one pass without building intermediate dicts. In practice validation is rarely the bottleneck of a FastAPI service, and the database almost always is. The cost moved to class creation and `TypeAdapter` construction, which is one more reason to define models at module level.

> **Coming from JS/TS.** Pydantic plays Zod's role: `z.object({...})` becomes a class, `schema.parse(data)` becomes `Model.model_validate(data)`, `z.infer<typeof schema>` is unnecessary because the class is the type, and `.transform()` and `.refine()` become validators. The big difference is the default: Zod is strict (`z.number()` rejects `"1"`), Pydantic is lax unless you ask for strict.

## Response models, status codes and errors

### Separate input and output models

The model a client sends is rarely the model you store or the one you return. The classic example is a user: the client sends a password, the server stores a hash, and the response must contain neither. Use one model per role:

```python
from fastapi import FastAPI, status
from fastapi.testclient import TestClient
from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)


class UserInDB(BaseModel):
    id: int
    email: EmailStr
    password_hash: str


class UserOut(BaseModel):
    id: int
    email: EmailStr


users: dict[int, UserInDB] = {}
app = FastAPI()


@app.post("/users", response_model=UserOut,
          status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate) -> UserInDB:
    user = UserInDB(id=len(users) + 1, email=data.email,
                    password_hash="not-a-real-hash")
    users[user.id] = user
    return user


client = TestClient(app)
```

(The "hash" is a placeholder; Chapter 18 hashes passwords properly.)

```python
>>> r = client.post("/users", json={
...     "email": "ada@example.com",
...     "password": "correct horse"})
>>> r.status_code, r.json()
(201, {'id': 1, 'email': 'ada@example.com'})
```

`create_user` returned a `UserInDB` with a `password_hash`, and the response contains only the fields of `UserOut`. FastAPI validates and serialises every return value through the **response model**, which both filters the output and documents it. You can declare it in two ways:

- **The return annotation**, `def get(...) -> UserOut`, when the function returns exactly that type.
- **`response_model=`**, which wins over the annotation, when the function returns something else, as here: the annotation `-> UserInDB` stays truthful for the type checker, and `response_model=UserOut` shapes the output.

Never return the stored model directly without a response model: whatever fields it has, including the hash, go to the client. Related options are `response_model_exclude_none=True` and `response_model_exclude_unset=True`, which apply the `model_dump` options of the same names to the response.

### Status codes and `HTTPException`

`status_code=` sets the success status, and the `status` module (from Starlette) names every code: `status.HTTP_201_CREATED`, `status.HTTP_204_NO_CONTENT`, `status.HTTP_404_NOT_FOUND`. Use `201` for a creating `POST` and `204` for a `DELETE` that returns nothing; FastAPI then sends no body.

For errors, **raise** `HTTPException(status_code, detail=..., headers=...)`. It is an exception, not a return value, so it works from helper functions several calls deep, as the worked example shows. FastAPI turns it into a JSON response `{"detail": ...}` with that status; `detail` can be any JSON-serialisable value, not just a string. Chapter 18 adds custom exception handlers and a consistent error format for the whole API.

### The 422 validation error body

When the request does not match the declared parameters, FastAPI does not call your function. It answers `422` with the Pydantic errors under `detail`:

```python
>>> r = client.post("/users?debug=1",
...                 json={"email": "ada", "pw": "x"})
>>> r.status_code
422
>>> body = r.json()
>>> for e in body["detail"]:
...     print(e["loc"], e["type"])
...
['body', 'email'] value_error
['body', 'password'] missing
>>> import json
>>> print(json.dumps(body["detail"][1], indent=2))
{
  "type": "missing",
  "loc": [
    "body",
    "password"
  ],
  "msg": "Field required",
  "input": {
    "email": "ada",
    "pw": "x"
  }
}
```

The shape is the one from the `ValidationError` section, serialised: `type`, `loc` (now starting with `body`, `query`, `path`, `header` or `cookie`), `msg` and `input`, plus `ctx` where the error has one; the `url` is left out. The unknown query parameter `debug` and the unknown key `pw` were ignored, because `UserCreate` does not forbid extras. The email error's message explains that the address must contain an `@`. Clients can rely on `type` and `loc`; treat `msg` as text for humans.

## Structuring a project with `APIRouter`

A real API does not fit in one file. `APIRouter` collects path operations like a small application, with a shared `prefix` and `tags`, and `app.include_router` mounts it. Here is the Bookmarks API that the rest of Part III builds on, as a package:

```text
bookmarks-api/
├── pyproject.toml
└── app/
    ├── __init__.py
    ├── main.py
    ├── models.py
    └── routers/
        ├── __init__.py
        └── bookmarks.py
```

The models separate input from output, as the users example did. `Bookmark` is the stored record, a dataclass standing in for the database row of Chapter 17; `BookmarkOut` reads it with `from_attributes`. The file `app/models.py`:

```python
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from pydantic import (AfterValidator, BaseModel, ConfigDict,
                      Field, HttpUrl, computed_field)


def normalise_tags(tags: list[str]) -> list[str]:
    return sorted({t.strip().lower() for t in tags
                   if t.strip()})


Title = Annotated[str, Field(min_length=1, max_length=200)]
Tags = Annotated[list[str], AfterValidator(normalise_tags)]
STRICT_INPUT = ConfigDict(extra="forbid",
                          str_strip_whitespace=True)


class BookmarkCreate(BaseModel):
    model_config = STRICT_INPUT
    url: HttpUrl
    title: Title
    tags: Tags = []


class BookmarkUpdate(BaseModel):
    model_config = STRICT_INPUT
    url: HttpUrl | None = None
    title: Title | None = None
    tags: Tags | None = None


@dataclass
class Bookmark:
    id: int
    url: str
    title: str
    tags: list[str]
    created_at: datetime


class BookmarkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    url: HttpUrl
    title: str
    tags: list[str]
    created_at: datetime

    @computed_field
    @property
    def domain(self) -> str:
        return self.url.host or ""
```

The router holds the path operations and, for now, the storage: a dict and an ID counter. The file `app/routers/bookmarks.py`:

```python
import itertools
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.models import (Bookmark, BookmarkCreate,
                        BookmarkOut, BookmarkUpdate)

router = APIRouter(prefix="/bookmarks", tags=["bookmarks"])

_db: dict[int, Bookmark] = {}
_ids = itertools.count(1)


def _get(bookmark_id: int) -> Bookmark:
    if bookmark_id not in _db:
        raise HTTPException(status.HTTP_404_NOT_FOUND,
                            "Bookmark not found")
    return _db[bookmark_id]


@router.post("", response_model=BookmarkOut,
             status_code=status.HTTP_201_CREATED)
def create_bookmark(data: BookmarkCreate) -> Bookmark:
    bookmark = Bookmark(
        id=next(_ids),
        url=str(data.url),
        title=data.title,
        tags=data.tags,
        created_at=datetime.now(UTC),
    )
    _db[bookmark.id] = bookmark
    return bookmark


@router.get("", response_model=list[BookmarkOut])
def list_bookmarks(
    tag: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Bookmark]:
    found = [b for b in _db.values()
             if tag is None or tag in b.tags]
    return found[offset:offset + limit]


@router.get("/{bookmark_id}", response_model=BookmarkOut)
def get_bookmark(bookmark_id: int) -> Bookmark:
    return _get(bookmark_id)


@router.patch("/{bookmark_id}", response_model=BookmarkOut)
def update_bookmark(bookmark_id: int,
                    data: BookmarkUpdate) -> Bookmark:
    bookmark = _get(bookmark_id)
    changes = data.model_dump(
        mode="json", exclude_unset=True, exclude_none=True
    )
    for field, value in changes.items():
        setattr(bookmark, field, value)
    return bookmark


@router.delete("/{bookmark_id}",
               status_code=status.HTTP_204_NO_CONTENT)
def delete_bookmark(bookmark_id: int) -> None:
    del _db[_get(bookmark_id).id]
```

The application module creates the app and includes the router. The file `app/main.py`:

```python
from fastapi import FastAPI

from app.routers import bookmarks

app = FastAPI(title="Bookmarks API", version="0.1.0")
app.include_router(bookmarks.router)


@app.get("/health", tags=["meta"])
def health() -> dict[str, str]:
    return {"status": "ok"}
```

Some choices worth noting:

- The router's paths are `""` and `"/{bookmark_id}"`, so with the prefix the routes are `/bookmarks` and `/bookmarks/{bookmark_id}`. `include_router` can also add a prefix, tags or dependencies at mount time, so the same router can be mounted under `/v1` and `/v2`.
- `_get` raises `HTTPException` from a helper, so every endpoint that needs a bookmark gets the same 404 for free. Chapter 18 turns this kind of helper into a dependency.
- `PATCH` uses `exclude_unset` and `exclude_none`, so `{"tags": []}` clears the tags, a body without `tags` leaves them alone, and an explicit `null` cannot overwrite a required field like `title` with `None`. (To reject explicit `null` with HTTP 422 instead of ignoring it, add a `@model_validator` that checks `"title" in self.model_fields_set and self.title is None`.)
- Plain `def` endpoints are right here: the storage is a dict, and nothing is awaited. Chapter 17 switches to `async def` together with an async database driver.

A script that exercises the whole API through the test client:

```python
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

r = client.post("/bookmarks", json={
    "url": "https://docs.python.org/3.15/",
    "title": "  Python docs ",
    "tags": ["Python", "docs", "python"],
})
b = r.json()
print(r.status_code, b["id"], b["title"], b["tags"])
print(b["domain"], "created_at" in b)
client.post("/bookmarks", json={
    "url": "https://fastapi.tiangolo.com",
    "title": "FastAPI", "tags": ["python", "web"],
})
r = client.get("/bookmarks", params={"tag": "web"})
print(r.status_code, [b["title"] for b in r.json()])
r = client.patch("/bookmarks/1", json={"tags": ["Ref"]})
print(r.status_code, r.json()["title"], r.json()["tags"])
r = client.delete("/bookmarks/2")
print(r.status_code, repr(r.text))
r = client.get("/bookmarks/2")
print(r.status_code, r.json())
r = client.post("/bookmarks", json={"url": "nope", "x": 1})
print(r.status_code, [e["type"] for e in r.json()["detail"]])
```

```text
201 1 Python docs ['docs', 'python']
docs.python.org True
200 ['FastAPI']
200 Python docs ['ref']
204 ''
404 {'detail': 'Bookmark not found'}
422 ['url_parsing', 'missing', 'extra_forbidden']
```

The title was stripped, the tags lower-cased and de-duplicated, the response gained the computed `domain`, and the bad request reported all three problems at once. Run it for real with `uv run fastapi dev`, which finds `app/main.py` on its own, or with `uv run uvicorn app.main:app --reload`.

## The generated OpenAPI documentation

FastAPI builds an **OpenAPI 3.1** description of the API from the same signatures and models, and serves three things by default:

| URL | What |
|---|---|
| `/openapi.json` | the OpenAPI document |
| `/docs` | Swagger UI: an interactive explorer |
| `/redoc` | ReDoc: a read-only reference page |

Swagger UI lets you send requests from the browser, with forms generated from the schemas. Part of the Bookmarks API's document:

```python
>>> from app.main import app as bookmarks_app
>>> spec = bookmarks_app.openapi()
>>> spec["openapi"], spec["info"]
('3.1.0', {'title': 'Bookmarks API', 'version': '0.1.0'})
>>> for path, ops in spec["paths"].items():
...     print(path, sorted(ops))
...
/bookmarks ['get', 'post']
/bookmarks/{bookmark_id} ['delete', 'get', 'patch']
/health ['get']
>>> post = spec["paths"]["/bookmarks"]["post"]
>>> post["operationId"], sorted(post["responses"])
('create_bookmark_bookmarks_post', ['201', '422'])
>>> schemas = spec["components"]["schemas"]
>>> create = schemas["BookmarkCreate"]
>>> create["required"], create["additionalProperties"]
(['url', 'title'], False)
>>> print(json.dumps(create["properties"]["url"], indent=2))
{
  "type": "string",
  "maxLength": 2083,
  "minLength": 1,
  "format": "uri",
  "title": "Url"
}
>>> schemas["BookmarkOut"]["properties"]["domain"]
{'type': 'string', 'title': 'Domain', 'readOnly': True}
```

Every constraint made it into the schema: the URL format and length, the title's limits, and `extra="forbid"` as `"additionalProperties": false`. The computed `domain` appears in the output model as read-only. The 422 response and its `HTTPValidationError` schema are documented automatically; the 404 is not, because FastAPI cannot see a `raise` inside a helper. Declare it with `responses={404: {"description": "Not found"}}` on the decorator when clients need to know.

Because the document is generated from code, it cannot drift from the implementation. Clients can generate typed SDKs from it: in the TypeScript world, `openapi-typescript` turns `/openapi.json` into types for `fetch`. Set `docs_url=None` and `redoc_url=None` on `FastAPI(...)` to hide the UI pages while keeping `/openapi.json` available for code generation, or set `openapi_url=None` to disable all three.

## Compared with Express and SvelteKit

Here is `POST /bookmarks` in Express with Zod:

```ts
const router = express.Router();

router.post("/", express.json(), (req, res) => {
  const parsed = BookmarkCreate.safeParse(req.body);
  if (!parsed.success) {
    return res.status(422).json(parsed.error.issues);
  }
  const bookmark = store.create(parsed.data);
  res.status(201).json(toBookmarkOut(bookmark));
});

app.use("/bookmarks", router);
```

and as a SvelteKit server route, `src/routes/bookmarks/+server.ts`:

```ts
export const POST: RequestHandler = async ({ request }) => {
  const parsed = BookmarkCreate.safeParse(
    await request.json(),
  );
  if (!parsed.success) error(422, parsed.error.message);
  const bookmark = store.create(parsed.data);
  return json(toBookmarkOut(bookmark), { status: 201 });
};
```

In FastAPI, parsing the body, validating it, returning the errors, filtering the output and setting the status are all declarations; the function body is only the business logic. The concepts map closely:

| Express / SvelteKit | FastAPI |
|---|---|
| `express.Router()` | `APIRouter()` |
| `app.use("/bookmarks", router)` | `app.include_router(router)` |
| file-based routes (`+server.ts`) | decorators on functions |
| `req.params`, `params` | path parameters |
| `req.query`, `url.searchParams` | query parameters |
| `express.json()` + Zod | a Pydantic model parameter |
| `res.status(201).json(x)` | `status_code=201` + return |
| `error(404, ...)` (SvelteKit) | `raise HTTPException(404)` |
| `swagger-jsdoc`, `zod-to-openapi` | built in |
| middleware, `hooks.server.ts` | dependencies, middleware (Ch. 18) |

The one thing Express does that FastAPI deliberately does not is let a handler write to the response object piece by piece. A FastAPI endpoint returns a value (or a `Response` object, or a `StreamingResponse` for streaming), which is what makes the response model and the documentation possible.

## Sharp edges

- **Blocking calls in `async def`** freeze the whole server. If in doubt, write `def`.
- **A bare `list[str]` parameter** is a body, not a query parameter; mark it with `Query()`.
- **Route order**: a parameterised route declared first swallows the fixed routes after it (`/items/{id}` before `/items/latest`).
- **Returning the stored model** without a response model leaks every field, password hashes included.
- **`x: str | None` is required**: only a default makes a field optional.
- **`extra` defaults to `"ignore"`**: misspelled keys in request bodies vanish silently unless you set `extra="forbid"`.
- **Lax coercion**: `"yes"` is `True` and `"1"` is `1`. Use strict fields where a wrong type means a client bug.
- **`exclude_unset` vs `exclude_none`**: `PATCH` needs the first; the second also drops values the client explicitly set to `null`.
- **`HttpUrl` is not a `str`**: convert with `str(url)` before storing it or passing it to code that expects text, and expect a trailing slash on bare domains.

## Mental model checklist

- An ASGI app is an async callable `(scope, receive, send)`; Uvicorn calls it per request, Starlette implements it, FastAPI subclasses Starlette.
- The server imports the app by an import string such as `app.main:app`; `fastapi dev` adds reload and discovery.
- `async def` endpoints run on the event loop, `def` endpoints in a thread pool. Blocking inside `async def` blocks everyone.
- A parameter's source is decided by the path template (path), its type (a model is the body) and markers (`Query`, `Header`, `Cookie`).
- Pydantic validates in lax mode by default, collects all errors, and reports each with `type`, `loc`, `msg` and `input`.
- Validators run before or after parsing; a model validator checks several fields at once.
- Input, stored and output models are separate classes; the response model filters what leaves the server.
- Errors are raised as `HTTPException`; validation failures become `422` without calling your code.
- The OpenAPI document is generated from the same declarations, so the docs match the code.

## Key takeaways

- Install `fastapi[standard]` and develop with `fastapi dev`; it is Uvicorn with reload underneath.
- Choose `def` for endpoints that call blocking code and `async def` only when every wait is awaited.
- Declare parameters with types and `Annotated[..., Query(...)]` constraints; let FastAPI reject bad input with a 422.
- Use separate `Create`, `Update` and `Out` models, `extra="forbid"` on input, and `response_model` to control output.
- Know the Pydantic tools: `Field` constraints, `field_validator`, `model_validator`, `computed_field`, `model_dump(exclude_unset=True)`, `from_attributes`.
- Raise `HTTPException` with `status` constants; return `201` for creation and `204` for deletion.
- Split the API into `APIRouter`s with a prefix and tags, included from `main.py`.
- Treat `/openapi.json` as a product: it documents the API and can generate clients.

## Review Questions

1. What are the three arguments of an ASGI application, and what does each one hold?
2. Which package parses HTTP from the socket, which one provides routing and the test client, and which one validates parameters?
3. What does the `standard` extra in `fastapi[standard]` add over plain `fastapi`?
4. What is the difference between `fastapi dev` and `fastapi run`? What do they run underneath?
5. In `uvicorn app.main:app`, what do `app.main` and `app` refer to?
6. An endpoint is declared `async def` and calls `requests.get(url)`. What happens to other requests while it waits? Give two ways to fix it.
7. Four concurrent requests hit a plain `def` endpoint that sleeps for one second. Roughly how long does the batch take, and why?
8. How does FastAPI decide whether a parameter comes from the path, the query string or the body?
9. What does `GET /items/abc` return for `def read(item_id: int)`? What does the body contain?
10. Find the bug:

    ```python
    @app.get("/users/{user_id}")
    def get_user(user_id: int): ...

    @app.get("/users/me")
    def get_me(): ...
    ```

11. Why does a `list[str]` query parameter need `Annotated[list[str], Query()]`? What URL fills it with `["a", "b"]`?
12. What does `Header()` do with the parameter name `x_request_id`?
13. Which of these fields are required: `a: int`, `b: int = 0`, `c: int | None`, `d: int | None = None`?
14. What does this print?

    ```python
    class M(BaseModel):
        tags: list[str] = []

    x, y = M(), M()
    x.tags.append("a")
    print(y.tags)
    ```

15. Name the keys of one error in `ValidationError.errors()`. Which should client code rely on?
16. What is the difference between a `field_validator` with `mode="before"` and one with the default mode?
17. Write a model `Range` with `low: int` and `high: int` that rejects `high < low`.
18. What does `@computed_field` add that a plain `@property` does not?
19. What is the difference between `exclude_none=True` and `exclude_unset=True`? Which one does a `PATCH` endpoint need, and why?
20. What do `extra="forbid"` and `extra="allow"` do, and what is the default?
21. What does `from_attributes=True` allow, and where will you need it in Part III?
22. In lax mode, what do `int` fields do with `"7"`, `7.0` and `7.5`? What does a `str` field do with `7`?
23. How do you make one field strict while leaving the rest of the model lax?
24. Why should a `TypeAdapter` be created once at module level rather than inside a function?
25. A `POST /users` endpoint returns the stored user, including `password_hash`. Show two ways to keep the hash out of the response.
26. If both `response_model=A` and a return annotation `-> B` are given, which shapes the response? Why might you want that?
27. Why is `HTTPException` raised rather than returned? What JSON body does `HTTPException(404, "Gone")` produce?
28. What status code and body does FastAPI return when the request body is missing a required field? What does `loc` start with?
29. What does `app.include_router(router, prefix="/v1")` do to a router that already has `prefix="/bookmarks"`?
30. Which errors does the generated OpenAPI document list for a path operation automatically, and how do you document a 404?
