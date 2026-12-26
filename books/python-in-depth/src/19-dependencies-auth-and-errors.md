# Dependencies, Auth and Errors

Chapter 17 put the Bookmarks API on a database but left a placeholder where the logged-in user should be: every bookmark belonged to user 1. This chapter fills the gap. It starts with dependency injection, the mechanism the rest is built on, then adds settings, password hashing, JWT access tokens through the OAuth2 password flow, roles and ownership checks, a consistent error format and middleware. By the end, users register, log in, and can only see and delete their own bookmarks.

The example keeps Chapter 17's SQLAlchemy setup (`engine`, `SessionLocal`, `get_session` and `SessionDep` in `app/database.py`) and runs it on SQLite through `aiosqlite`, so it needs no server. All output comes from CPython 3.15.2 with FastAPI 0.168, Starlette 1.10, PyJWT 2.15, pwdlib 0.4 and pydantic-settings 2.16.

## Dependency injection with `Depends`

A **dependency** is a callable whose result FastAPI passes to your endpoint. You declare it with `Depends`, and FastAPI calls it for every request, resolving *its* parameters exactly as it resolves an endpoint's: from the path, query, headers, body or other dependencies. Chapter 16's pagination parameters make a natural first one:

```python
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.testclient import TestClient


def pagination(
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, int]:
    return {"limit": limit, "offset": offset}


Page = Annotated[dict[str, int], Depends(pagination)]
app = FastAPI()


@app.get("/items")
def items(page: Page) -> dict[str, int]:
    return page


client = TestClient(app)
```

```python
>>> client.get("/items?limit=5").json()
{'limit': 5, 'offset': 0}
>>> r = client.get("/items?limit=500")
>>> r.status_code, r.json()["detail"][0]["loc"]
(422, ['query', 'limit'])
```

The dependency's query parameters became the endpoint's: validated, reported with the usual 422, and listed in the OpenAPI document. `Page` is an **`Annotated` alias**, the idiomatic way to use dependencies: the type says what the endpoint receives, the `Depends` says where it comes from, and every endpoint that pages writes `page: Page`. Chapter 17's `SessionDep = Annotated[AsyncSession, Depends(get_session)]` is the same pattern. Pass the function itself, never a call: `Depends(pagination())` would run it once, at import time.

### Sub-dependencies and per-request caching

Dependencies can depend on others, forming a graph that FastAPI resolves per request. When two branches need the same dependency, it runs **once per request** and the result is shared:

```python
calls = []


def get_db() -> str:
    calls.append("get_db")
    return "db"


Db = Annotated[str, Depends(get_db)]


def get_repo(db: Db) -> str:
    return f"repo({db})"


def get_user(db: Db) -> str:
    return f"user({db})"


def endpoint(
    repo: Annotated[str, Depends(get_repo)],
    user: Annotated[str, Depends(get_user)],
    fresh: Annotated[str, Depends(get_db, use_cache=False)],
) -> list[str]:
    return [repo, user, fresh]


app = FastAPI()
app.add_api_route("/", endpoint)
client = TestClient(app)
```

```python
>>> client.get("/").json()
['repo(db)', 'user(db)', 'db']
>>> calls
['get_db', 'get_db']
```

`get_repo` and `get_user` shared one call; `use_cache=False` forced a second. This matters more than it looks: in the worked example, `get_current_user` and the endpoint both ask for `SessionDep` and get the *same* session, so the user loaded during authentication belongs to the session the endpoint writes with. Nothing is cached between requests.

### Overriding dependencies in tests

`app.dependency_overrides` maps a dependency to a replacement, and FastAPI consults it on every call, so a test can swap the database, the clock or the current user without patching modules:

```python
>>> app.dependency_overrides[get_db] = lambda: "test-db"
>>> client.get("/").json()
['repo(test-db)', 'user(test-db)', 'test-db']
>>> app.dependency_overrides.clear()
```

The override applied everywhere in the graph, inside `get_repo` and `get_user` too. The key must be the exact function object used in `Depends`, and tests must clear the overrides afterwards, usually in a pytest fixture; Chapter 19 builds a test suite this way.

### `yield` dependencies: setup and teardown

A dependency written as a generator wraps the request like a context manager (Chapter 7): the code before `yield` runs first, the yielded value is injected, and the code after `yield` runs when the request is done. An exception from the endpoint, `HTTPException` included, is thrown into the generator at the `yield`:

```python
def get_session():
    print("open")
    try:
        yield "session"
        print("commit")
    except Exception:
        print("rollback")
        raise
    finally:
        print("close")


Session = Annotated[str, Depends(get_session)]
app = FastAPI()


@app.post("/ok")
def ok(session: Session) -> str:
    return "done"


@app.post("/conflict")
def conflict(session: Session) -> str:
    raise HTTPException(409, "Already exists")


client = TestClient(app)
```

```python
>>> client.post("/ok").json()
open
commit
close
'done'
>>> client.post("/conflict").json()
open
rollback
close
{'detail': 'Already exists'}
```

The `raise` in the `except` block is required. A yield dependency that catches an exception without re-raising leaves FastAPI with no response, and the request fails with a `FastAPIError` whose message describes exactly this mistake.

There is a timing subtlety. By default the code after `yield` runs **after the response has been sent**, which keeps resources open while a `StreamingResponse` streams. The catch: if a commit in the teardown fails, the client has already received a 200 and the error only reaches the server log. `Depends(get_session, scope="function")` runs the teardown when the endpoint function returns, before the response is sent, so a failing commit becomes a 500. Chapter 17 sidesteps the question by committing inside the endpoint, where an `IntegrityError` can become a 409 on the spot; the session dependency only guarantees cleanup, because closing an `AsyncSession` rolls back whatever was not committed:

```python
async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session  # rolled back and closed on exit
```

### Classes, routers and the whole app

`Depends` accepts any callable, and a class is a callable that returns an instance. With a dataclass, the fields become the parameters, and `Depends()` with no argument means "call the annotated type":

```python
from dataclasses import dataclass


@dataclass
class Paging:
    limit: Annotated[int, Query(ge=1, le=100)] = 20
    offset: Annotated[int, Query(ge=0)] = 0


PagingDep = Annotated[Paging, Depends()]
```

A class with `__call__` is the way to write parameterised dependencies (`RateLimit(per_minute=10)`), though a closure works as well, as `require_role` shows later.

Some dependencies exist only for their side effect, a check that raises. They need no endpoint parameter: list them in `dependencies=[...]` on a path operation, an `APIRouter`, `include_router` or `FastAPI()` itself, and they run for every route in that scope with their return values discarded. The API key example below guards a whole router this way. This is FastAPI's replacement for most per-route Express middleware, and it shows up in the OpenAPI document: a security dependency adds a `security` requirement, the padlock in `/docs`, to each route it guards.

> **Coming from JS/TS.** NestJS is the closest model: providers injected by type, replaced in tests with `overrideProvider()`. FastAPI has no container and no module registration: a dependency is a function, the graph is read from signatures, and the scope is one request. Compared with Express, a dependency replaces per-route middleware such as `router.use(requireAuth)`, but its result arrives as a typed parameter instead of a property bolted onto `req`.

## Settings and secrets

Chapter 12 introduced `pydantic-settings`. In an API, the settings object becomes a dependency, created once and cached. The file `app/config.py`:

```python
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from pydantic import SecretStr
from pydantic_settings import (BaseSettings,
                               SettingsConfigDict)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="BOOKMARKS_", env_file=".env")

    jwt_secret: SecretStr
    jwt_algorithm: str = "HS256"
    token_minutes: int = 30
    cors_origins: list[str] = []


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]


SettingsDep = Annotated[Settings, Depends(get_settings)]
```

The comment on `return Settings()` is needed because a type checker sees a required field, `jwt_secret`, and no argument for it; it cannot know that pydantic-settings fills it from the environment, so the call is the one place where the error is silenced, by rule name. `Settings()` reads `BOOKMARKS_JWT_SECRET` and the rest from the environment or a `.env` file, validates them, and fails if the secret is missing, which surfaces a misconfigured deployment at startup. `SecretStr` keeps the value out of reprs, logs and tracebacks:

```python
>>> import os
>>> from pydantic import ValidationError
>>> from app.config import Settings, get_settings
>>> try:
...     Settings()
... except ValidationError as e:
...     print(e.errors()[0]["loc"], e.errors()[0]["type"])
...
('jwt_secret',) missing
>>> os.environ["BOOKMARKS_JWT_SECRET"] = "k" * 32
>>> os.environ["BOOKMARKS_CORS_ORIGINS"] = (
...     '["https://app.example"]')
>>> s = Settings()
>>> s.jwt_secret
SecretStr('**********')
>>> s.jwt_secret.get_secret_value()[:5]
'kkkkk'
>>> s.cors_origins, s.token_minutes
(['https://app.example'], 30)
>>> get_settings() is get_settings()
True
```

Complex types such as `list[str]` are read from the environment as JSON. `@lru_cache` makes `get_settings` return one instance, so the environment is parsed once rather than per request; tests either override the dependency or call `get_settings.cache_clear()`. Generate the secret with `python -c "import secrets; print(secrets.token_hex(32))"`, keep it out of the repository, and give each environment its own.

## Passwords: hash with Argon2

A stored password must be **hashed** with a function designed for passwords: never stored as is, never encrypted. FastAPI's documentation recommends `pwdlib` with Argon2, `uv add "pwdlib[argon2]"`, which pulls in `argon2-cffi`; its compiled part ships `abi3` wheels, so it installs on 3.15 without a compiler:

```python
>>> from pwdlib import PasswordHash
>>> password_hash = PasswordHash.recommended()
>>> h = password_hash.hash("correct horse")
>>> h.split("$")[1:4]
['argon2id', 'v=19', 'm=65536,t=3,p=4']
>>> password_hash.verify("correct horse", h)
True
>>> password_hash.verify("correct h0rse", h)
False
>>> password_hash.hash("correct horse") == h
False
```

The string is self-describing: the algorithm (Argon2id), its parameters (64 MiB of memory, 3 passes, 4 lanes), a random salt and the hash. Hashing the same password twice gives different strings because each gets a new salt, which is why you call `verify` rather than compare hashes. `verify_and_update` also returns a fresh hash when the stored one uses outdated parameters, so hashes can be upgraded at login.

Why not `hashlib.sha256(password)`? Because SHA-256 is designed to be fast. On the machine used for this book, one core computes about two million SHA-256 digests per second, so a leaked table of SHA-256 password hashes falls to a dictionary attack quickly, salted or not. One Argon2 verification took about 30 ms and 64 MiB: invisible at login, ruinous for an attacker trying billions of guesses on GPUs, whose memory per core Argon2 deliberately exhausts.

That cost matters in an async API: 30 ms of CPU inside an `async def` endpoint blocks the event loop for every other request. The worked example hashes in a thread with `asyncio.to_thread` (Chapter 14); argon2-cffi releases the GIL while it works.

> **Coming from JS/TS.** This is the `argon2` package from npm, with the same encoded-string format, so hashes move between a Node and a Python service unchanged.

## JWT access tokens

After a successful login the API issues an **access token**, which the client sends on each request as `Authorization: Bearer <token>`. A **JWT** (JSON Web Token) is the common format: three base64url parts joined by dots, a header, a payload of **claims**, and a signature over both. With PyJWT (`uv add pyjwt`):

```python
>>> import jwt
>>> SECRET = "k" * 32
>>> token = jwt.encode({"sub": "42", "exp": 2000000000},
...                    SECRET, algorithm="HS256")
>>> for part in token.split("."):
...     print(part)
...
eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9
eyJzdWIiOiI0MiIsImV4cCI6MjAwMDAwMDAwMH0
7X8KoNeZpLhrEy7OXlevmUH78Y8IP0IHXRiJ-xX32lo
>>> import base64
>>> base64.urlsafe_b64decode(token.split(".")[1] + "==")
b'{"sub":"42","exp":2000000000}'
>>> jwt.decode(token, SECRET, algorithms=["HS256"])
{'sub': '42', 'exp': 2000000000}
```

The payload is encoded, not encrypted: anyone holding the token can read it, so claims must not contain secrets. The signature provides integrity only. `sub` (the subject, here a user ID, which must be a string), `exp` (expiry in seconds since the epoch; an aware `datetime` also works) and `iat` (issued at) are registered claims that PyJWT checks. A helper shows each failure:

```python
>>> from datetime import UTC, datetime, timedelta
>>> def check(token, key=SECRET, algorithms=["HS256"]):
...     try:
...         return jwt.decode(token, key,
...                           algorithms=algorithms)
...     except jwt.InvalidTokenError as e:
...         return f"{type(e).__name__}: {e}"
...
>>> check(token, key="x" * 32)
'InvalidSignatureError: Signature verification failed'
>>> past = datetime.now(UTC) - timedelta(minutes=1)
>>> check(jwt.encode({"exp": past}, SECRET))
'ExpiredSignatureError: Signature has expired'
>>> check("not.a.token")
'DecodeError: Invalid header padding'
>>> check(token, algorithms=None)[:40]
'DecodeError: It is required that you pas'
```

All of them derive from `jwt.InvalidTokenError`, the one exception an API needs to catch. The last message continues "...pass in a value for the "algorithms" argument when calling decode()", and it is a deliberate safety rail. A token's header names its own algorithm, and a verifier that trusts it can be fooled: a token with `"alg": "none"` carries no signature at all, and the classic confusion attack signs with HMAC using a server's *public* RSA key as the secret. PyJWT refuses to guess, and an explicit list rejects anything else:

```python
>>> forged = jwt.encode({"sub": "1"}, None, algorithm="none")
>>> forged
'eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJzdWIiOiIxIn0.'
>>> print(check(forged))
InvalidAlgorithmError: The specified alg value is not allowed
```

PyJWT also emits `InsecureKeyLengthWarning` for an HMAC key shorter than the 32 bytes that RFC 7518 requires for HS256. It checks `exp` only when the claim is present, so pass `options={"require": ["exp", "sub"]}` to reject tokens without them.

A JWT cannot be revoked before it expires: the server checks a signature, not a list. Keep access tokens short-lived (minutes, not days); for logout or "sign out everywhere", keep a deny list or use opaque session tokens stored in the database. For a first-party browser app, an `HttpOnly` session cookie is often simpler and safer than a token in JavaScript's reach; bearer tokens suit scripts, mobile apps and other services.

> **Coming from JS/TS.** PyJWT is `jsonwebtoken`: `jwt.sign(payload, secret, { algorithm, expiresIn })` becomes `jwt.encode`, and `jwt.verify(token, secret, { algorithms })` becomes `jwt.decode(..., algorithms=[...])`. There is no `expiresIn`; you compute `exp` yourself.

## The OAuth2 password flow

OAuth2 defines several ways to obtain a token. The **password flow** is the simple one for first-party clients: the client posts `username` and `password` as a form to a token endpoint and receives `{"access_token": ..., "token_type": "bearer"}`. FastAPI provides both halves as dependencies:

- `OAuth2PasswordRequestForm` reads `username`, `password` and the optional `scope` from the form body (it needs `python-multipart`, which `fastapi[standard]` includes).
- `OAuth2PasswordBearer(tokenUrl=...)` extracts the token from the `Authorization` header and answers a missing or non-Bearer header with `401 {"detail": "Not authenticated"}` and `WWW-Authenticate: Bearer`, before your code runs. `tokenUrl` only tells Swagger UI where to log in, which makes the **Authorize** button on `/docs` work.

The scheme only extracts the string; checking it is the application's job. The file `app/security.py`:

```python
import asyncio
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash

from app.config import Settings, SettingsDep
from app.database import SessionDep
from app.orm import User

password_hash = PasswordHash.recommended()
DUMMY_HASH = password_hash.hash("not a real password")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


async def hash_password(password: str) -> str:
    return await asyncio.to_thread(password_hash.hash,
                                   password)


async def verify_password(password: str,
                          hashed: str) -> bool:
    return await asyncio.to_thread(password_hash.verify,
                                   password, hashed)


def create_access_token(user: User,
                        settings: Settings) -> str:
    now = datetime.now(UTC)
    minutes = timedelta(minutes=settings.token_minutes)
    claims = {"sub": str(user.id), "role": user.role,
              "iat": now, "exp": now + minutes}
    return jwt.encode(
        claims, settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm)


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    session: SessionDep,
    settings: SettingsDep,
) -> User:
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        claims = jwt.decode(
            token, settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["exp", "sub"]})
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized from None
    user = await session.get(User, user_id)
    if user is None:
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(role: str):
    def check(user: CurrentUser) -> User:
        if user.role != role:
            raise HTTPException(status.HTTP_403_FORBIDDEN,
                                f"Requires role {role!r}")
        return user
    return Depends(check)
```

Every failure gives the same vague 401, so the client learns nothing about *why* a token was rejected. The user is loaded on each request, so a deleted account loses access at once even while its token is valid. The router with the token endpoint, `app/routers/auth.py`:

```python
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import SettingsDep
from app.database import SessionDep
from app.models import Token, UserCreate, UserOut
from app.orm import User
from app.security import (DUMMY_HASH, CurrentUser,
                          create_access_token, hash_password,
                          require_role, verify_password)

router = APIRouter(prefix="/auth", tags=["auth"])
LoginForm = Annotated[OAuth2PasswordRequestForm, Depends()]


@router.post("/register", response_model=UserOut,
             status_code=status.HTTP_201_CREATED)
async def register(data: UserCreate,
                   session: SessionDep) -> User:
    email = data.email.lower()
    hashed = await hash_password(data.password)
    user = User(email=email, password_hash=hashed)
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise Conflict("Email taken") from None
    return user


@router.post("/token")
async def login(form: LoginForm, session: SessionDep,
                settings: SettingsDep) -> Token:
    email = form.username.lower()
    user = await session.scalar(
        select(User).where(User.email == email))
    # Verify even for unknown emails: same work, same time.
    hashed = user.password_hash if user else DUMMY_HASH
    ok = await verify_password(form.password, hashed)
    if user is None or not ok:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"})
    token = create_access_token(user, settings)
    return Token(access_token=token)


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser) -> User:
    return user


@router.get("/users", response_model=list[UserOut],
            dependencies=[require_role("admin")])
async def list_users(session: SessionDep) -> list[User]:
    return list(await session.scalars(select(User)))
```

The new models in `app/models.py` are `UserCreate` (`email: EmailStr` and a `password` with `min_length=12`), `UserOut` (`id`, `email` and `role`, read with `from_attributes`, so the hash never leaves) and `Token` (`access_token`, and `token_type` defaulting to `"bearer"`). Emails are lower-cased on both registration and login because `EmailStr` normalises only the domain part. Note what `login` does for an unknown email: it still runs a full Argon2 verification, against `DUMMY_HASH`. Otherwise "no such user" would answer in a millisecond and "wrong password" in 30, and the difference would tell an attacker which emails have accounts. The message is the same for both for the same reason. (Returning `409 Email taken` from `/register` still leaks whether an email is registered; apps that must prevent enumeration send a verification email instead and return a generic `202`.)

### API keys

Machine clients often authenticate with a static key in a header. `APIKeyHeader` extracts it, and `secrets.compare_digest` compares it in constant time; `==` returns as soon as a character differs, so response times could leak the key one character at a time:

```python
import secrets

from fastapi import APIRouter
from fastapi.security import APIKeyHeader

API_KEY = "test-key-0123456789abcdef"
api_key = APIKeyHeader(name="X-API-Key")


def require_api_key(
    key: Annotated[str, Depends(api_key)],
) -> None:
    if not secrets.compare_digest(key.encode(),
                                  API_KEY.encode()):
        raise HTTPException(403, "Invalid API key")


router = APIRouter(prefix="/admin",
                   dependencies=[Depends(require_api_key)])
router.add_api_route("/stats", lambda: {"users": 2})
app = FastAPI()
app.include_router(router)
client = TestClient(app)
```

```python
>>> r = client.get("/admin/stats")
>>> r.status_code, r.json(), r.headers["www-authenticate"]
(401, {'detail': 'Not authenticated'}, 'APIKey')
>>> r = client.get("/admin/stats",
...                headers={"X-API-Key": "guess"})
>>> r.status_code, r.json()
(403, {'detail': 'Invalid API key'})
>>> client.get("/admin/stats",
...            headers={"X-API-Key": API_KEY}).json()
{'users': 2}
```

In a real service the key comes from settings, or better, each client's key is stored hashed in the database like a password, so a database leak does not leak working keys.

### 401 or 403

- **401 Unauthorized** means "I don't know who you are": credentials missing, invalid or expired. The response must carry `WWW-Authenticate` naming the scheme, and the client should log in again.
- **403 Forbidden** means "I know who you are, and you may not do this". Logging in again will not help.

Swagger UI and many clients use the 401 and its header to decide that a login is needed, which is why `get_current_user` and the token endpoint both set it.

## Authorisation: roles and ownership

Authentication establishes who the user is; **authorisation** decides what they may do. Two kinds of check cover most APIs.

**Roles** gate whole endpoints. `require_role("admin")` above is a dependency factory: it builds a closure that depends on `CurrentUser` and returns it wrapped in `Depends`, ready for a `dependencies=[...]` list, as `GET /auth/users` uses it. OAuth2 **scopes**, fine-grained permissions such as `bookmarks:write` carried in the token, follow the same idea; FastAPI supports them with `Security(dep, scopes=[...])` and the `SecurityScopes` parameter.

**Ownership** gates individual records: a user may read and delete only their own bookmarks. The check needs the record, so it belongs in a dependency that loads it. In `app/routers/bookmarks.py`:

```python
async def get_own_bookmark(bookmark_id: int,
                           user: CurrentUser,
                           session: SessionDep) -> Bookmark:
    bookmark = await session.get(
        Bookmark, bookmark_id,
        options=[selectinload(Bookmark.tags)])
    if bookmark is None or (bookmark.owner_id != user.id
                            and user.role != "admin"):
        raise NotFound(f"No bookmark with id {bookmark_id}")
    return bookmark


OwnBookmark = Annotated[Bookmark, Depends(get_own_bookmark)]


@router.get("/{bookmark_id}", response_model=BookmarkOut)
async def get_bookmark(bookmark: OwnBookmark) -> Bookmark:
    return bookmark


@router.delete("/{bookmark_id}",
               status_code=status.HTTP_204_NO_CONTENT)
async def delete_bookmark(bookmark: OwnBookmark,
                          session: SessionDep) -> None:
    await session.delete(bookmark)
    await session.commit()
```

`create_bookmark` takes `user: CurrentUser` and sets `owner_id=user.id` in place of Chapter 17's constant, and `list_bookmarks` adds `.where(Bookmark.owner_id == user.id)`. Endpoints that take an `OwnBookmark` cannot forget the check, because they never see an unchecked record. Someone else's bookmark gets a **404**, not a 403: "forbidden" would confirm that the ID exists. A 403 is right when the caller already knows the resource exists, such as a shared document they can view but not edit.

The bug this prevents, an endpoint that loads a record by ID and checks only that *someone* is logged in, heads OWASP's API Security Top 10 as *broken object level authorization*. Keeping the lookup and the check in one dependency is the defence.

## Exception handlers and a consistent error body

So far errors come in three shapes: `{"detail": "..."}` from `HTTPException`, `{"detail": [...]}` from validation, and plain-text `Internal Server Error` for crashes. **RFC 9457**, "Problem Details for HTTP APIs", defines one standard shape, served as `application/problem+json`: `type` (a URI naming the problem type, `about:blank` when the status says it all), `title`, `status`, `detail`, plus any extra members.

An exception handler is an async function `(request, exc) -> Response`, registered for an exception class with `app.add_exception_handler` or the `@app.exception_handler(cls)` decorator; FastAPI picks the handler for the nearest class in the exception's MRO. The file `app/errors.py`:

```python
import logging
from collections.abc import Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

log = logging.getLogger("app.errors")


class AppError(Exception):
    status = 500

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class NotFound(AppError):
    status = 404


class Conflict(AppError):
    status = 409


def problem(status: int, detail: str | None = None,
            headers: Mapping[str, str] | None = None,
            **extra: object) -> JSONResponse:
    body = {"type": "about:blank",
            "title": HTTPStatus(status).phrase,
            "status": status, "detail": detail, **extra}
    return JSONResponse(
        jsonable_encoder(body), status_code=status,
        headers=headers,
        media_type="application/problem+json")


async def app_error(request: Request, exc: Exception):
    if not isinstance(exc, AppError):
        raise exc
    return problem(exc.status, exc.detail)


async def http_error(request: Request, exc: Exception):
    if not isinstance(exc, HTTPException):
        raise exc
    return problem(exc.status_code, exc.detail, exc.headers)


async def validation_error(request: Request, exc: Exception):
    if not isinstance(exc, RequestValidationError):
        raise exc
    errors = [{"loc": e["loc"], "type": e["type"],
               "msg": e["msg"]} for e in exc.errors()]
    return problem(422, "Invalid request", errors=errors)


async def unhandled_error(request: Request, exc: Exception):
    log.exception("Unhandled error on %s %s",
                  request.method, request.url.path)
    return problem(500, "Something went wrong")


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, app_error)
    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(RequestValidationError,
                              validation_error)
    app.add_exception_handler(Exception, unhandled_error)
```

Four decisions in it:

- **Domain exceptions** (`NotFound`, `Conflict`) let service code signal errors without importing FastAPI; the handler maps them to HTTP.
- The HTTP handler is registered for **Starlette's** `HTTPException`, the base class of FastAPI's, so it also catches the 404 and 405 that the router raises for unknown paths and methods. It passes `exc.headers` on, so `WWW-Authenticate` survives.
- The **422 handler** keeps `loc`, `type` and `msg` but drops `input`, which echoes the request back and may contain a password.
- The **catch-all** logs the traceback on the server and tells the client nothing. Never put `str(exc)` in a 500: exception messages contain SQL, file paths and sometimes user data.

A small app shows the shapes:

```python
import json

from app.errors import NotFound, install_error_handlers

app = FastAPI()
install_error_handlers(app)


@app.get("/things/{thing_id}")
def thing(thing_id: int) -> None:
    raise NotFound(f"No thing with id {thing_id}")


@app.get("/boom")
def boom() -> float:
    return 1 / 0


client = TestClient(app, raise_server_exceptions=False)
```

```python
>>> r = client.get("/things/7")
>>> r.headers["content-type"]
'application/problem+json'
>>> print(json.dumps(r.json(), indent=2))
{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "No thing with id 7"
}
>>> client.get("/nowhere").json()["detail"]
'Not Found'
>>> body = client.get("/things/seven").json()
>>> body["title"], body["errors"][0]["type"]
('Unprocessable Content', 'int_parsing')
>>> client.get("/boom").json()["detail"]
Unhandled error on GET /boom
Traceback (most recent call last):
  ...
ZeroDivisionError: division by zero
'Something went wrong'
```

`Unprocessable Content` is the name RFC 9110 gave 422. `raise_server_exceptions=False` matters for the last call: Starlette's outermost middleware runs the `Exception` handler, sends its response and then **re-raises** the exception so the server logs it too, and the test client normally re-raises it in your test. On the server, `log.exception` writes the message and the full traceback, here with the format `%(levelname)s %(name)s: %(message)s`: the line `ERROR app.errors: Unhandled error on GET /boom`, then the traceback ending in `ZeroDivisionError: division by zero`.

> **Coming from JS/TS.** Express uses four-argument error middleware `(err, req, res, next)` registered last, NestJS uses exception filters. FastAPI picks handlers by exception class rather than position, and async code needs no `next(err)`: an exception raised in any endpoint or dependency reaches the handler.

## Middleware

**Middleware** wraps the whole application: it sees every request before routing and every response after, including 404s for unknown paths. Use it for concerns that do not depend on the route, such as request IDs, timing, CORS, compression and security headers; use dependencies for anything that needs the user or the route.

`@app.middleware("http")` takes the request and `call_next`, which runs the rest of the stack. The worked example's application module adds a request ID and timing, and CORS. The file `app/main.py`:

```python
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.errors import install_error_handlers
from app.routers import auth, bookmarks

app = FastAPI(title="Bookmarks API", version="0.2.0")
app.include_router(auth.router)
app.include_router(bookmarks.router)
install_error_handlers(app)


@app.middleware("http")
async def request_id(request: Request, call_next):
    rid = request.headers.get("x-request-id")
    rid = rid or uuid.uuid4().hex
    start = time.perf_counter()
    response = await call_next(request)
    took = (time.perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = rid
    response.headers["Server-Timing"] = f"app;dur={took:.1f}"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
```

Reusing an `X-Request-ID` sent by a proxy, or generating one, lets you follow one request through several services' logs; Chapter 19 adds it to structured logging. `Server-Timing` shows up in the browser's network panel.

### Order

Each `add_middleware` call or `@app.middleware` wraps the stack built so far, so **the last one added is the outermost** and sees the request first:

```python
def tracer(name: str):
    async def mw(request, call_next):
        print("enter", name)
        response = await call_next(request)
        print("exit", name)
        return response
    return mw


app = FastAPI()
app.middleware("http")(tracer("A"))
app.middleware("http")(tracer("B"))
app.add_api_route("/", lambda: "hi")
client = TestClient(app)
```

```python
>>> client.get("/").json()
enter B
enter A
exit A
exit B
'hi'
```

That is why `app/main.py` adds `CORSMiddleware` last: outermost, it adds CORS headers even to responses produced by the middleware inside it, and browsers need those headers to read handled errors (4xx) too. Inside all user middleware sits FastAPI's exception middleware, so `HTTPException` and your handlers have already produced a normal response when `call_next` returns; only the catch-all `Exception` handler (`ServerErrorMiddleware`) sits at the very top, outside everything—which means unhandled 500 responses do not receive CORS headers from `CORSMiddleware`.

### Pure ASGI middleware

`@app.middleware("http")` is convenient, but it runs on Starlette's `BaseHTTPMiddleware`, which re-wraps every response body in a new stream: extra work on each request, with limitations that Starlette's documentation lists. For anything performance-sensitive, write plain ASGI middleware: a class that wraps the next app and is itself an ASGI app `(scope, receive, send)`, like the hand-written one in Chapter 16:

```python
from starlette.datastructures import MutableHeaders


class SecurityHeaders:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["x-content-type-options"] = "nosniff"
            await send(message)

        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        await self.app(scope, receive, send_wrapper)


app = FastAPI()
app.add_middleware(SecurityHeaders)
app.add_api_route("/", lambda: "hi")
```

```python
>>> r = TestClient(app).get("/")
>>> r.headers["x-content-type-options"]
'nosniff'
```

It edits the response's start message on its way out instead of building a response, so it works with streaming responses unchanged.

### CORS

Browsers block a page on one origin (`https://app.example`) from reading responses from another (`https://api.example`) unless the server opts in with `Access-Control-Allow-*` headers. For anything beyond simple GETs and form posts, the browser first asks with an `OPTIONS` **preflight**. `CORSMiddleware` answers both:

```python
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
app.add_middleware(CORSMiddleware,
                   allow_origins=["https://app.example"],
                   allow_methods=["GET", "DELETE"])
app.add_api_route("/x", lambda: "deleted",
                  methods=["DELETE"])
client = TestClient(app)
EVIL = {"Origin": "https://evil.example"}


def preflight(origin: str):
    return client.options("/x", headers={
        "Origin": origin,
        "Access-Control-Request-Method": "DELETE"})
```

```python
>>> r = preflight("https://app.example")
>>> r.status_code, r.headers["access-control-allow-origin"]
(200, 'https://app.example')
>>> r = preflight("https://evil.example")
>>> r.status_code, r.text
(400, 'Disallowed CORS origin')
>>> r = client.delete("/x", headers=EVIL)
>>> r.status_code, r.json()
(200, 'deleted')
```

The last call is the point to remember: **CORS does not protect the server**. The request from a disallowed origin still ran; CORS only tells *browsers* whether a page may read the response and, through the preflight, whether to send certain requests at all. `curl`, scripts and other servers ignore it. Authentication and authorisation protect the API; CORS protects users' browsers from other sites.

The dangerous setting is `allow_origins=["*"]` with `allow_credentials=True`. Browsers reject a literal `*` together with credentials, so Starlette echoes back whatever `Origin` the request sent, with `Access-Control-Allow-Credentials: true`:

```python
>>> app = FastAPI()
>>> app.add_middleware(CORSMiddleware, allow_origins=["*"],
...                    allow_credentials=True)
>>> app.add_api_route("/me", lambda: "ann")
>>> r = TestClient(app).get("/me", headers=EVIL)
>>> r.headers["access-control-allow-origin"]
'https://evil.example'
>>> r.headers["access-control-allow-credentials"]
'true'
```

With cookie-based sessions, any website can now make requests as your logged-in users and read the answers. With credentials, list exact origins.

### Trusted hosts and compression

`TrustedHostMiddleware(allowed_hosts=["api.example.com"])` rejects requests whose `Host` header is not listed with `400 Invalid host header`, which stops host-header injection into generated links such as password-reset URLs. `GZipMiddleware(minimum_size=1000)` compresses responses above that size for clients that send `Accept-Encoding: gzip`. In production the reverse proxy often does both (Chapter 20).

> **Coming from JS/TS.** `cors()`, `helmet()` and `compression()` from Express map onto `CORSMiddleware`, a security-headers middleware and `GZipMiddleware`. The order feels reversed: Express runs `app.use` calls in the order written, while Starlette wraps, so the last one added runs first.

## Putting it together

Chapter 17's `User` gains two columns (the listing leaves out its unchanged `bookmarks` relationship), which need an Alembic migration (`alembic revision --autogenerate -m "add password and role"`):

```python
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254),
                                       unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(
        String(20), server_default="user")
```

`role` has a server default, but the generated migration adds `password_hash` as `NOT NULL` with none, which works only on an empty table. With one user already in PostgreSQL, `alembic upgrade head` failed with `NotNullViolationError: column "password_hash" of relation "users" contains null values`. On a table with rows, add the column as nullable, fill it in (here, an unusable hash that forces a password reset), then make it `NOT NULL` in a second `op.alter_column`.

With `app/config.py`, `app/security.py`, `app/routers/auth.py`, `app/errors.py`, the ownership dependency and `app/main.py` in place, this script runs the whole flow against a fresh SQLite file, as two users:

```python
import asyncio
import os

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///demo.db"
os.environ["BOOKMARKS_JWT_SECRET"] = "k" * 32

from fastapi.testclient import TestClient

from app.database import engine
from app.main import app
from app.orm import Base


async def reset() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()

asyncio.run(reset())
client = TestClient(app)
PASSWORD = "correct horse 1"


def login(email: str) -> dict[str, str]:
    client.post("/auth/register", json={
        "email": email, "password": PASSWORD})
    r = client.post("/auth/token", data={
        "username": email, "password": PASSWORD})
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


ann, bob = login("ann@example.com"), login("bob@example.com")
r = client.post("/bookmarks", headers=ann, json={
    "url": "https://docs.python.org/3.15/", "title": "Docs"})
print(r.status_code, r.json()["id"], r.json()["title"])
r = client.get("/bookmarks/1", headers=bob)
print(r.status_code, r.json()["detail"])
r = client.delete("/bookmarks/1", headers=bob)
print(r.status_code, r.json()["title"])
r = client.get("/bookmarks", headers=ann)
print(r.status_code, [b["title"] for b in r.json()])
r = client.get("/auth/me", headers=bob)
print(r.status_code, r.json())
r = client.get("/auth/users", headers=ann)
print(r.status_code, r.json()["detail"])
r = client.get("/bookmarks")
print(r.status_code, r.json()["detail"],
      r.headers["www-authenticate"])
r = client.post("/auth/token", data={
    "username": "ann@example.com", "password": "wrong"})
print(r.status_code, r.json()["detail"])
r = client.post("/auth/register", json={
    "email": "eve@example", "password": "short"})
print(r.status_code, [e["loc"] for e in r.json()["errors"]])
print(len(r.headers["x-request-id"]))
```

```text
201 1 Docs
404 No bookmark with id 1
404 Not Found
200 ['Docs']
200 {'id': 2, 'email': 'bob@example.com', 'role': 'user'}
403 Requires role 'admin'
401 Not authenticated Bearer
401 Incorrect email or password
422 [['body', 'email'], ['body', 'password']]
32
```

Bob can neither see nor delete Ann's bookmark and is told it does not exist; Ann is not an admin, so the user list is forbidden; a request without a token gets a 401 with `WWW-Authenticate`; and every error arrives as problem details, the 422 without echoing the password. To try it in a browser, set `BOOKMARKS_JWT_SECRET` and `DATABASE_URL`, run `uv run fastapi dev`, register through `/docs`, then use the **Authorize** button, which posts to `tokenUrl` and attaches the token to every later call.

## Security notes

- **HTTPS everywhere.** Passwords and bearer tokens travel in plain text inside the request; without TLS anyone on the path can read and replay them. Terminate TLS at the proxy (Chapter 20).
- **Rate-limit the login endpoint.** Argon2 slows offline cracking, but online guessing is limited only by how many requests you accept. Limit attempts per account and per IP at the proxy or with a library such as `slowapi`, and be careful with lockouts, which let attackers lock real users out.
- **Compare secrets in constant time** with `secrets.compare_digest`.
- **Keep secrets out of code and logs**: `SecretStr` in settings, no tokens or passwords in log lines or error bodies.
- **Use the libraries**: pwdlib for passwords, PyJWT for tokens, `secrets` for random values, never `random`.

## Sharp edges

- **`Depends(f())`** calls the dependency once at import time; pass `f`.
- **A yield dependency that swallows exceptions** breaks the request with `FastAPIError`; re-raise.
- **Teardown runs after the response** unless the dependency has `scope="function"`; commit inside the endpoint.
- **Hashing inside `async def`** blocks the event loop; use `asyncio.to_thread`.
- **`jwt.decode` without `algorithms`** raises; never fill it from the token's own header.
- **JWT payloads are readable**, and tokens live until `exp`.
- **`sub` must be a string**: `{"sub": 42}` fails to decode with `InvalidSubjectError`.
- **403 for someone else's record** reveals that it exists; answer 404.
- **`allow_origins=["*"]` with `allow_credentials=True`** reflects any origin.
- **The last middleware added runs first.**

## Mental model checklist

- A dependency is a callable whose parameters FastAPI resolves like an endpoint's; `Annotated[T, Depends(f)]` aliases make it reusable.
- Dependencies form a graph resolved per request; each runs once per request unless `use_cache=False`.
- A `yield` dependency is a context manager around the request; endpoint exceptions are thrown into it.
- `dependency_overrides` swaps any node of the graph, which is how tests replace the database or the user.
- Passwords are hashed with a slow, salted function and verified, never compared.
- A JWT is signed, not encrypted; the server checks the signature with an explicit algorithm list, and `exp`.
- `get_current_user` turns a token into a user or a 401; role and ownership checks turn a user into a 403 or a 404.
- Exception handlers map exception classes to responses, giving the API one error shape.
- Middleware wraps everything, last added outermost; CORS instructs browsers and does not guard the server.

## Key takeaways

- Put cross-cutting request logic in dependencies: sessions, settings, the current user, permission checks.
- Write `XDep = Annotated[X, Depends(get_x)]` aliases and use them everywhere.
- Cache settings with `@lru_cache`, keep secrets in `SecretStr`, and override `get_settings` in tests.
- Hash passwords with pwdlib and Argon2 in a thread, and verify a dummy hash for unknown users.
- Issue short-lived JWTs with PyJWT, decode with `algorithms=[...]` and required claims, and answer every failure with the same 401.
- Check ownership in a dependency that loads the record, and answer 404 for records the user may not see.
- Return RFC 9457 problem details for every error, log unhandled exceptions, and never expose their messages.
- Configure CORS with explicit origins, and remember that middleware order is reversed.

## Review Questions

1. What is the difference between `Depends(get_db)` and `Depends(get_db())`?
2. Two dependencies of an endpoint both depend on `get_settings`. How many times does it run per request? How do you force a separate call?
3. In the worked example, `get_current_user` and the endpoint both use `SessionDep`. Do they get the same session? Why does it matter?
4. What does this print when `GET /` is requested?

    ```python
    def dep():
        print("a")
        yield 1
        print("b")

    @app.get("/")
    def root(x: Annotated[int, Depends(dep)]):
        print("c")
    ```

5. Find the bug:

    ```python
    def get_session():
        session = SessionLocal()
        try:
            yield session
        except Exception:
            session.rollback()
        finally:
            session.close()
    ```

6. When does the code after `yield` run by default, and what does `scope="function"` change? Why does it matter for a commit?
7. What does `Depends()` with no argument mean in `page: Annotated[Paging, Depends()]`?
8. How do you run a dependency for every route of a router without adding a parameter to each endpoint? What happens to its return value?
9. How does a test replace `get_current_user` with a fake user, and what must it do afterwards?
10. Why does `get_settings` have `@lru_cache`, and what must a test do after changing an environment variable?
11. What does `SecretStr` protect against, and how do you read the value?
12. Why is `sha256(password)` an unsuitable password hash, even with a salt?
13. What do the parts of `$argon2id$v=19$m=65536,t=3,p=4$...$...` mean, and why do two hashes of the same password differ?
14. Why should an `async def` login endpoint not call `password_hash.verify` directly?
15. What does a JWT's signature protect, and what does it not?
16. What does `jwt.decode(token, key)` without `algorithms` do in PyJWT, and which attacks does that rule out?
17. Name three exceptions `jwt.decode` can raise and the base class an API should catch.
18. A user is deleted while their 30-minute token is valid. What happens on their next request in the worked example?
19. What does `OAuth2PasswordBearer` do, and what does `tokenUrl` affect?
20. Why does the login endpoint verify `DUMMY_HASH` when the email is unknown, and why is the error message the same for both failures?
21. When should an API answer 401 and when 403? Which header must a 401 carry?
22. Why compare API keys with `secrets.compare_digest` rather than `==`?
23. Bob requests `GET /bookmarks/1`, which belongs to Ann. What should the API return, and why not 403?
24. Why is the HTTP error handler registered for `starlette.exceptions.HTTPException` rather than FastAPI's?
25. Name the members of an RFC 9457 problem details body and its media type.
26. Why should a 500 response not contain `str(exc)`, and where should the details go?
27. Why does the test need `TestClient(app, raise_server_exceptions=False)` to check a 500 body?
28. Middleware `A` is added, then `B`. In what order do they see the request and the response? Where should `CORSMiddleware` go?
29. A team says their CORS allow-list protects the API from other origins. What is wrong with that?
30. What does `allow_origins=["*"]` with `allow_credentials=True` do in Starlette, and why is it dangerous?
