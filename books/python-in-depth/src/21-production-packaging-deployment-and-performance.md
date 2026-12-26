# Production: Packaging, Deployment and Performance

The Bookmarks API from Chapters 16–19 runs on a laptop with `fastapi dev`. This chapter takes it the rest of the way: a locked environment built into a small Docker image, a Compose file with PostgreSQL, Uvicorn workers behind a reverse proxy, configuration and secrets per environment, and migrations as a release step. The second half is about speed and safety: measuring before optimising with the tracing profiler and the new sampling profiler in 3.15, a set of performance fixes with numbers measured on one machine, a security checklist and a CI workflow.

All output comes from CPython 3.15.2 on Windows with uv 0.13.17, FastAPI 0.168, Uvicorn 0.58, Alembic 1.20 and orjson 3.13. Timings are from one desktop machine; your numbers will differ, but the ratios are what matter. The Docker engine was not used while writing this chapter: the Dockerfile follows uv's published Docker guide and was linted, and the Compose file was validated with `docker compose config`, but the image was not built.

## The locked environment

Everything in production starts from `uv.lock` (Chapter 1). Two flags matter on a server or in CI:

- `--locked` fails if `pyproject.toml` and `uv.lock` disagree, instead of quietly re-resolving. A build should install exactly what was tested.
- `--no-dev` leaves out the `dev` dependency group (pytest, ruff, pyright).

```bash
$ uv sync --locked --no-dev
Resolved 82 packages in 1ms
Uninstalled 7 packages in 611ms
 - iniconfig==2.3.1
 - nodeenv==1.12.0
 - packaging==26.4
 - pluggy==1.7.0
 - pyright==1.1.414
 - pytest==9.2.0
 - ruff==0.17.8
```

If someone adds a dependency to `pyproject.toml` by hand and forgets to lock, the build stops:

```bash
$ uv sync --locked --no-dev
error: The lockfile at `uv.lock` needs to be updated, but
`--locked` was provided.
  cause: Requirements for `bookmarks==0.1.0` differ;
added: httpx>=0.29

hint: To update the lockfile, run `uv lock`.
```

(The long lines are wrapped here.) `uv lock --check` runs the same test without installing anything, which makes it a cheap first CI step.

Some tools do not read `uv.lock`: a platform that wants `requirements.txt`, a security scanner, a colleague with plain `pip`. `uv export` writes the locked set in that format, with hashes by default so `pip install --require-hashes` can verify every download:

```bash
$ uv export --no-dev --no-emit-project -o requirements.txt
$ sed -n 3,5p requirements.txt
agent-detector==2.0.0 \
    --hash=sha256:19c8ae185dbdca23c24abdcd8ac2cf58b8e8...
    --hash=sha256:22c6a1c9c23894a12f55aea625f060b8d333...
```

The `--no-dev` environment still holds 72 packages, because `fastapi[standard]` brings the CLI, the FastAPI Cloud client, Jinja, email validation, OpenTelemetry and more. For a server image, `fastapi[standard-no-fastapi-cloud-cli]` drops the cloud client, and listing only what you use (`fastapi`, `uvicorn[standard]`, `pydantic-settings`, ...) drops the rest.

## A Docker image for a uv project

The image has two stages. The **builder** has uv and creates `/app/.venv`; the **runtime** stage copies only the finished application and its virtual environment onto a clean `python:3.15-slim`. uv, its cache and anything needed only for building never reach production. The project's `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

# ---- build stage: uv, compilers, caches ----
FROM python:3.15-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_DEV=1 \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app

# 1. dependencies only: cached until the lock changes
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,src=uv.lock,dst=uv.lock \
    --mount=type=bind,src=pyproject.toml,dst=pyproject.toml \
    uv sync --locked --no-install-project

# 2. the application code
COPY . /app
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked

# ---- runtime stage: no uv, no build tools ----
FROM python:3.15-slim

RUN groupadd --system --gid 999 app \
 && useradd --system --gid 999 --uid 999 \
    --no-create-home app

COPY --from=builder /app /app

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

USER app
WORKDIR /app
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--no-access-log", \
     "--host", "0.0.0.0", "--port", "8000"]
```

Line by line, following uv's Docker guide:

- **`COPY --from=ghcr.io/astral-sh/uv:0.13`** copies the two static binaries out of uv's distroless image. Pin at least the minor version; for reproducible builds, pin the image digest (`uv@sha256:...`).
- **`UV_COMPILE_BYTECODE=1`** writes `.pyc` files at build time. The official `python:3.15-slim` image already ships `.pyc` files for the standard library, but `uv` skips compiling `.pyc` for installed packages by default—and because `/app` stays root-owned while running as `USER app`, the container cannot write `.pyc` at runtime, so without this flag imports would recompile on every start (2,681 files for this project).
- **`UV_LINK_MODE=copy`**: uv normally hard-links files from its cache, but a cache mount is a different filesystem, so it copies and stops warning about it.
- **`UV_NO_DEV=1`** is `--no-dev` for every command; **`UV_PYTHON_DOWNLOADS=0`** makes uv use the image's `/usr/local/bin/python` rather than downloading its own. That matters because the venv records the interpreter's path, and the runtime stage must have Python at the same place: use the same base image in both stages.
- **The two `uv sync` steps** are the Python version of copying `package.json` before the source. The first sees only the lock file and `pyproject.toml` (bind-mounted, not copied, so they do not create a layer), installs every dependency and is cached by Docker until the lock changes. The second runs after `COPY . /app` and has almost nothing left to do. A code change rebuilds in seconds.
- **`--mount=type=cache`** keeps uv's download cache between builds on the same machine without putting it in the image.
- **The runtime user** has no shell login, no home and no write access to `/app`: the files stay owned by root, so a compromised process cannot rewrite the code it runs. (uv's own example `--chown`s them to the user; do that only if the app must write to its directory.)
- **`PYTHONUNBUFFERED=1`**: when stdout is a pipe, as it is under Docker, Python buffers `print` output in blocks. Logs appear late or are lost if the process is killed.
- **`CMD` in exec form** (a JSON array) makes Uvicorn PID 1, so it receives the `SIGTERM` that `docker stop` sends. The shell form, `CMD uvicorn ...`, runs it under `/bin/sh -c`, which does not forward signals; the container is killed after the timeout instead of shutting down cleanly.
- **One worker, `--no-access-log`.** The live feed and the link checker live inside the process, so with two workers a socket connected to one worker misses the other's events (Chapter 19, "Scaling past one process"). Scale with containers only once the feed goes through Redis or `LISTEN`/`NOTIFY`. The app writes its own JSON request log, and Uvicorn's access log would add the full URL of every WebSocket, `?token=` and its JWT included.

The project here has no `[build-system]` table, so it is not installed as a package: `uv sync` installs only the dependencies and the code runs from `/app`. A packaged project (Chapter 8) can use `uv sync --locked --no-editable` and copy only `.venv` into the runtime stage, leaving the source behind.

The build context needs a `.dockerignore`, otherwise `COPY . /app` sends your local virtual environment (built for your OS) and your secrets into the image:

```text
.venv
.git
__pycache__
.pytest_cache
.ruff_cache
.env
*.db
tests
```

`docker build -t bookmarks .` builds it and `docker run --env-file .env -p 8000:8000 bookmarks` runs it. With the engine off, the Dockerfile could only be checked with `docker buildx build --check .`, which parses it and runs the linter ("Check complete, no warnings found").

> **Coming from JS/TS.** The Node equivalent copies `package.json` and `package-lock.json`, runs `npm ci --omit=dev` in one stage, and copies `node_modules` into a `node:22-slim` runtime; `uv sync --locked` is `npm ci`. Two differences matter. Node images often use Alpine, but Python wheels for Alpine's musl libc are rarer than for glibc, so pip or uv may compile C extensions from source and the image ends up bigger and slower to build: prefer `-slim`. And Python has no bundler: the image carries the source and the venv, not one compiled file.

## Docker Compose with PostgreSQL

For a single server, or for running the production setup locally, Compose wires the API to a database. `compose.yaml`:

```yaml
services:
  db:
    image: postgres:17
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: app
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?set it in .env}
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 2s
      retries: 15

  migrate:
    build: .
    command: ["alembic", "upgrade", "head"]
    env_file: .env
    depends_on:
      db:
        condition: service_healthy

  api:
    build: .
    env_file: .env
    environment:
      FORWARDED_ALLOW_IPS: "*"
    ports:
      - "127.0.0.1:8000:8000"
    depends_on:
      migrate:
        condition: service_completed_successfully
    restart: unless-stopped

volumes:
  pgdata:
```

The `.env` file next to it (not committed; commit an `.env.example` with fake values) holds the secrets:

```text
POSTGRES_PASSWORD=secret
BOOKMARKS_DATABASE_URL=postgresql+asyncpg://app:secret@db/app
BOOKMARKS_JWT_SECRET=output-of-secrets.token_hex
BOOKMARKS_ENVIRONMENT=prod
```

The password in the URL must match `POSTGRES_PASSWORD`. The variable is the `BOOKMARKS_DATABASE_URL` that the settings read since Chapter 19, which the `migrate` service's `env.py` reads too.

The start order is the point of the file. `db` must pass `pg_isready` before `migrate` starts; `migrate` runs `alembic upgrade head` with the same image and exits; only when it exits with 0 does `api` start. Inside the Compose network the database's host name is the service name, `db`. The API's port is published on `127.0.0.1` only, because a reverse proxy on the host is the public entry point; `FORWARDED_ALLOW_IPS` is explained below. `${POSTGRES_PASSWORD:?...}` refuses to start without the value. `docker compose config` checks all of this without the engine:

```bash
$ docker compose config
error while interpolating
services.db.environment.POSTGRES_PASSWORD: required
variable POSTGRES_PASSWORD is missing a value: set it in .env
```

(wrapped here)

With `.env` present it prints the resolved file, `.env` values included, which is a good reason not to paste its output into a ticket. `docker compose up --build -d` starts everything.

## Running the server

`fastapi run` is Uvicorn with production defaults: no reload, and listening on `0.0.0.0` (plain `uvicorn` listens on `127.0.0.1`). Both take `--workers`:

```bash
$ uvicorn app.main:app --workers 2 --port 8020
INFO:     Uvicorn running on http://127.0.0.1:8020 (...
INFO:     Started parent process [17256]
INFO:     Started server process [16556]
INFO:     Waiting for application startup.
INFO:     Started server process [25652]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Application startup complete.
INFO:     127.0.0.1:57125 - "GET /openapi.json ..." 200 OK
INFO:     127.0.0.1:57127 - "GET /openapi.json ..." 200 OK
```

Each worker is a separate process with its own interpreter, event loop, imports and database pool, all accepting connections on the same socket. The parent supervises them. Killing worker 16556 from Task Manager shows the restart:

```text
INFO:     Waiting for child process [16556]
INFO:     Child process [16556] died
INFO:     Started server process [20124]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

That output is from Windows: Uvicorn starts workers with `spawn` rather than `fork`, so its process manager works there too. On Linux the parent also accepts signals: `SIGHUP` restarts the workers one at a time (new code, no dropped requests), and `SIGTTIN`/`SIGTTOU` add or remove a worker.

### How many workers

Workers are the way to use more than one CPU core with the GIL build (Chapter 14). Some rules of thumb:

- An async app with mostly I/O-bound endpoints needs few workers: one per core is a good start, and two per core rarely helps.
- Every worker costs memory. Each worker of the Bookmarks API used about 90 MB on this machine, so eight workers are most of a gigabyte before any request arrives.
- Each worker opens its own connection pool. Eight workers with SQLAlchemy's default `pool_size=5, max_overflow=10` can open 120 connections, and PostgreSQL's default limit is 100.
- On Kubernetes or another orchestrator that runs many replicas, run **one worker per container** and let the platform scale containers; it already restarts dead processes.

`--workers` also reads the `WEB_CONCURRENCY` environment variable, so the image can keep one `CMD` and each environment set the number.

### Gunicorn

Before Uvicorn grew a process manager, the standard setup was Gunicorn supervising Uvicorn workers, and it is still a mature choice with more process-management settings (timeouts, `max_requests`, hooks). The worker class has moved out of Uvicorn: `uvicorn.workers` is deprecated in favour of the separate `uvicorn-worker` package.

```bash
$ uv add gunicorn uvicorn-worker
$ gunicorn app.main:app -w 4 \
    -k uvicorn_worker.UvicornWorker \
    --bind 0.0.0.0:8000 --graceful-timeout 20
```

Gunicorn does not run on Windows at all: importing it fails with `ModuleNotFoundError: Standard library module 'fcntl' was not found` (3.15's new wording for a missing standard library module; 3.14 says `No module named 'fcntl'`). That command was therefore not run for this chapter. In a Linux container, use either; for new projects `uvicorn --workers` is simpler.

> **Coming from JS/TS.** `uvicorn --workers 4` plays the role of Node's `cluster` module or `pm2 start app.js -i 4`: one process per core sharing a port, restarted when they die. Gunicorn is the closer match to PM2 as a separate supervisor. The reason is the same in both languages: one event loop uses one core. With the free-threaded build (Chapters 1 and 14), threads can use several cores in one process, but servers and libraries are only starting to rely on it.

### Behind a reverse proxy

In production, a reverse proxy (nginx, Caddy, Traefik, a cloud load balancer) terminates TLS and forwards plain HTTP to Uvicorn. Two things then go wrong: the app sees the proxy's IP as the client, and sees `http` instead of `https`, so redirects and absolute URLs point to the wrong place. Proxies report the original values in `X-Forwarded-For` and `X-Forwarded-Proto`, and Uvicorn applies them (`--proxy-headers`, on by default) **only for connections from addresses in `--forwarded-allow-ips`**, which defaults to `127.0.0.1,::1`. A small app that echoes what it sees:

```python
from fastapi import FastAPI, Request

app = FastAPI()


@app.get("/whoami")
def whoami(request: Request):
    host = request.client.host if request.client else ""
    return {"client": host, "url": str(request.url)}
```

With the server started as `uvicorn proxy:app --port 8022 --root-path /api`, a direct request and one carrying a proxy's headers:

```bash
$ curl localhost:8022/whoami
{"client":"127.0.0.1",
 "url":"http://localhost:8022/api/whoami"}
$ curl -H "X-Forwarded-For: 203.0.113.9" \
    -H "X-Forwarded-Proto: https" \
    -H "Host: bookmarks.example" localhost:8022/whoami
{"client":"203.0.113.9",
 "url":"https://bookmarks.example/api/whoami"}
```

The second request came from `127.0.0.1`, which is trusted, so the headers were applied. The same request to a server started with `--forwarded-allow-ips 10.0.0.1` (and without `--root-path /api`) keeps the real peer and the plain scheme:

```text
{"client":"127.0.0.1",
 "url":"http://bookmarks.example/whoami"}
```

That is the protection: without it, any client could claim any IP address and defeat IP-based rate limits and audit logs. Trust exactly your proxy's address. `"*"`, as in the Compose file (needed because Docker forwards host proxy traffic from the bridge gateway IP rather than `127.0.0.1`), is acceptable only when nothing but the proxy can reach the port.

`--root-path /api` handles the other common proxy setup, where the proxy serves the app under a prefix and strips it before forwarding: `https://example.com/api/whoami` arrives as `/whoami`. The app still routes `/whoami` (a request for `/api/whoami` got a 404), but it generates URLs with the prefix, and the OpenAPI schema gets `"servers": [{"url": "/api"}]`, so `/docs` sends its requests to the right place. `FastAPI(root_path="/api")` does the same from code.

### Graceful shutdown

When a deployment replaces a container, the orchestrator sends `SIGTERM`, waits (10 seconds for Docker, 30 for Kubernetes), then sends `SIGKILL`. Uvicorn's response to `SIGTERM` or Ctrl+C is to stop accepting connections, let in-flight requests finish, then run the lifespan shutdown. A test app with a slow endpoint and a lifespan:

```python
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("startup: open pools")
    yield
    print("shutdown: close pools")


app = FastAPI(lifespan=lifespan)


@app.get("/slow")
async def slow():
    await asyncio.sleep(3)
    return {"done": True}
```

Started with `uvicorn slow:app --timeout-graceful-shutdown 10`, sent a request to `/slow`, and stopped one second later (with Ctrl+Break on Windows; `SIGTERM` on Linux):

```text
INFO:     Started server process [2248]
INFO:     Waiting for application startup.
startup: open pools
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8021 (...
INFO:     Shutting down
INFO:     Waiting for connections to close. (CTRL+C ...
INFO:     127.0.0.1:57194 - "GET /slow HTTP/1.1" 200 OK
INFO:     Waiting for application shutdown.
shutdown: close pools
INFO:     Application shutdown complete.
INFO:     Finished server process [2248]
```

The request that was running when the signal arrived completed with a 200, and only then did the lifespan close its resources. `--timeout-graceful-shutdown` caps the wait so that a stuck request cannot block the shutdown forever; keep it below the orchestrator's kill timeout. The first run of this test printed `startup: open pools` *after* the shutdown lines, because stdout was a pipe and buffered: the reason for `PYTHONUNBUFFERED=1` in the Dockerfile.

## Configuration across environments

The rule from the twelve-factor app is that configuration which differs between deployments (database URL, secrets, origins, worker counts) lives in the environment, not in code, and the same image runs in staging and production. `pydantic-settings` (Chapters 12 and 18) turns that environment into a validated object. Two additions make the Bookmarks settings production-ready, in `app/config.py`:

```python
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends
from pydantic import SecretStr
from pydantic_settings import (BaseSettings,
                               SettingsConfigDict)

SECRETS = Path("/run/secrets")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="BOOKMARKS_",
        env_file=".env",
        secrets_dir=SECRETS if SECRETS.is_dir() else None,
    )

    environment: Literal["dev", "test", "prod"] = "dev"
    jwt_secret: SecretStr
    jwt_algorithm: str = "HS256"
    token_minutes: int = 30
    cors_origins: list[str] = []
    database_url: str = "sqlite+aiosqlite:///bookmarks.db"
    link_timeout: float = 10.0


@lru_cache
def get_settings() -> Settings:
    return Settings()  # pyright: ignore[reportCallIssue]


SettingsDep = Annotated[Settings, Depends(get_settings)]
```

`environment` is a `Literal`, so a typo fails at startup rather than silently running production with development behaviour. `secrets_dir` makes pydantic-settings also read each field from a file named after its variable, which is how Docker and Kubernetes secrets are mounted: the secret never appears in `docker inspect` or the process environment. The directory is set only if it exists, because pydantic-settings warns about a missing one. `database_url` and `link_timeout` are Chapter 19's. Passing `_secrets_dir=` to `Settings(...)` also works, as below, but pyright flags that call twice, so the configuration holds it and `get_settings` keeps Chapter 18's single `ignore` comment.

```python
>>> import os
>>> from pathlib import Path
>>> from app.config import Settings
>>> d = Path("run-secrets")
>>> d.mkdir(exist_ok=True)
>>> name = "bookmarks_jwt_secret"
>>> (d / name).write_text("from-a-file\n")
12
>>> s = Settings(_secrets_dir=d)
>>> s.jwt_secret.get_secret_value(), s.environment
('from-a-file', 'dev')
>>> os.environ["BOOKMARKS_JWT_SECRET"] = "from-env"
>>> Settings(_secrets_dir=d).jwt_secret.get_secret_value()
'from-env'
>>> os.environ["BOOKMARKS_ENVIRONMENT"] = "production"
>>> from pydantic import ValidationError
>>> try:
...     Settings(_secrets_dir=d)
... except ValidationError as e:
...     print(e.errors()[0]["msg"])
...
Input should be 'dev', 'test' or 'prod'
```

The trailing newline in the file is stripped. The order of precedence is: arguments to `Settings(...)`, then environment variables, then the `.env` file, then the secrets directory, then defaults. The environment beating the file can surprise you: a stale `BOOKMARKS_JWT_SECRET` left in a CI variable wins over the mounted secret.

Some practical rules for secrets:

- Generate them with `secrets.token_hex(32)`, one per environment, and store them in the platform's secret store (GitHub Actions secrets, AWS Secrets Manager, Vault, Kubernetes secrets), never in the repository or the image.
- Keep `.env` in `.gitignore` *and* `.dockerignore`, and commit an `.env.example` with fake values.
- Plan for rotation: a JWT secret that changes logs everyone out, so for a smooth rotation accept the old key for one token lifetime.

### Migrations as a release step

The tempting shortcut is to run `alembic upgrade head` when the app starts. With several workers or replicas, that means several processes migrating the same database at the same moment. Two `alembic upgrade head` processes started together against an empty PostgreSQL database show what happens: one applied all three revisions,

```text
Running upgrade  -> ea4f46488cd2, create tables
Running upgrade ea4f46488cd2 -> c6f2bcbf1723, add is_read...
Running upgrade c6f2bcbf1723 -> 77318e40fd3d, add password...
```

and the other died creating Alembic's own bookkeeping table, with `sqlalchemy.exc.IntegrityError: (...UniqueViolationError) duplicate key value violates unique constraint "pg_type_typname_nsp_index"`. Here PostgreSQL's transactional DDL saved the database. With a non-transactional step (`CREATE INDEX CONCURRENTLY`, MySQL DDL, a data migration), two runners can leave it half-migrated. A worker that crashes at startup also turns a bad migration into a crash loop that takes the whole service down.

So migrations are a separate, single **release step** that runs once, before the new code starts: the `migrate` service in the Compose file, a Kubernetes `Job` or init container (with one replica), a "release command" on a PaaS, or a CI job. If it fails, the deployment stops and the old version keeps running. Because the old code is still serving while the migration runs, and the new code may be rolled back, write migrations that both versions can live with (*expand, then contract*): add a nullable column in one release, start writing it, backfill, and only drop or rename the old column in a later release.

## Measuring before optimising

Performance work starts with a number. `time.perf_counter()` is the clock for measuring durations: monotonic and high-resolution (`time.time()` can jump when the system clock is adjusted). For small snippets, `timeit` repeats the code enough times to measure it and reports the best run, which is the least disturbed by other processes:

```bash
$ python -m timeit \
    -s "urls = [str(i) for i in range(10_000)]" \
    "'9999' in urls"
5000 loops, best of 5: 61.5 usec per loop
$ python -m timeit \
    -s "urls = {str(i) for i in range(10_000)}" \
    "'9999' in urls"
20000000 loops, best of 5: 13.1 nsec per loop
```

`-s` is setup code that is not timed. Inside a program, `timeit.repeat(fn, number=..., repeat=...)` does the same and returns the list of times; take the `min`.

For a whole program, guessing where the time goes is unreliable; a profiler tells you. The test subject is `report.py`, a cut-down version of a report the Bookmarks API might compute:

```python
import random
import re
from collections import Counter

TAG_RE = re.compile(r"[a-z0-9]+")
WORDS = ["Python", "FastAPI", "SQL", "Rust", "async",
         "Docker", "CSS", "Type Hints"]


def make_bookmarks(n):
    rnd = random.Random(0)
    return [{"url": f"https://example.com/{i % (n // 2)}",
             "tags": rnd.sample(WORDS, 3)}
            for i in range(n)]


def normalise(tag):
    return "-".join(TAG_RE.findall(tag.lower()))


def unique_urls(bookmarks):
    seen = []
    for b in bookmarks:
        if b["url"] not in seen:
            seen.append(b["url"])
    return seen


def tag_counts(bookmarks):
    counts = Counter()
    for b in bookmarks:
        for tag in b["tags"]:
            counts[normalise(tag)] += 1
    return counts


def main():
    bookmarks = make_bookmarks(20_000)
    print(len(unique_urls(bookmarks)))
    print(tag_counts(bookmarks).most_common(2))


if __name__ == "__main__":
    main()
```

It prints `10000` and `[('fastapi', 7609), ('async', 7606)]` and takes 0.8 seconds.

### The tracing profiler: `cProfile`

`cProfile` records every function call and return. In 3.15 it also lives at `profiling.tracing` (PEP 799 groups the profilers under a new `profiling` package; `cProfile` remains as the old name). `-s tottime` sorts by time spent in the function itself; here with the two `percall` columns and the smaller rows removed:

```bash
$ python -m cProfile -s tottime report.py
10000
[('fastapi', 7609), ('async', 7606)]
561292 function calls (561248 primitive calls) in 0.844 s...

 ncalls  tottime  cumtime filename:lineno(function)
      1    0.709    0.710 report.py:21(unique_urls)
  60000    0.021    0.045 report.py:17(normalise)
  20000    0.021    0.061 random.py:365(sample)
      1    0.014    0.059 report.py:29(tag_counts)
```

`tottime` excludes the functions it called; `cumtime` includes them. `ncalls` is the other useful column: 60,000 calls to `normalise` for eight distinct tags is a hint. The verdict is clear: one call to `unique_urls` is 84% of the run. To save a profile and explore it later, write it with `-o out.prof` and load it with `pstats.Stats("out.prof").sort_stats("cumtime").print_stats(10)`, or profile only part of a program with `with cProfile.Profile() as profiler:` and pass `profiler` to `pstats.Stats`.

Tracing has a cost: every call pays for the bookkeeping, so code with many small calls looks slower than it is, and you would not leave it on in production.

### The sampling profiler (new in 3.15)

3.15 adds a statistical profiler to the standard library, `profiling.sampling` (it is the "Tachyon" profiler, in the spirit of py-spy). Instead of hooking every call, a separate process reads the target's stack many times a second; the functions that appear in the most samples are where the time goes. The target runs at full speed, and the profiler can attach to a process that is already running, which is what makes it usable in production. It has four subcommands: `run`, `attach`, `dump` and `replay`.

```bash
$ python -m profiling.sampling run -l 5 report.py
10000
[('fastapi', 7609), ('async', 7606)]
Captured 808 samples in 0.81 seconds
Sample rate: 999.55 samples/sec
Error rate: 2.60
Profile Stats:
 nsamples  sample%  cumul%  filename:lineno(function)
  752/752     95.8    95.8  report.py:24(unique_urls)
      7/7      0.9     0.9  report.py:18(normalise)
     5/17      0.6     2.2  report.py:13(make_bookmarks)
     5/12      0.6     1.5  report.py:33(tag_counts)
      4/5      0.5     0.6  random.py:446(Random.sample)
```

The time columns, a legend and a "summary of interesting functions" are trimmed here. `nsamples` is direct/cumulative: 752 samples were taken while `unique_urls` itself was running. Note the line numbers: cProfile reports the `def` line (21), the sampler reports the line that was executing (24, `if b["url"] not in seen:`), so it points at the statement as well as the function. The default rate is about 1 kHz (`-r 5khz` to change it), and the error rate is the percentage of samples that could not be read.

Attaching to a live process takes its PID. A loop that runs the slow function forever, attached for two seconds:

```bash
$ python -m profiling.sampling attach -d 2 -l 3 \
    --no-summary 16468
Captured 2,000 samples in 2.00 seconds
...
 nsamples  sample%  cumul%  filename:lineno(function)
1883/1883     96.0    96.0  report.py:24(unique_urls)
    23/64      1.2     3.3  report.py:13(make_bookmarks)
    13/17      0.7     0.9  random.py:446(Random.sample)
```

That worked on Windows as an ordinary user, against a process owned by the same user. On Linux, attaching needs the same user and ptrace permission (or root), and in a container the `SYS_PTRACE` capability. For a worker that seems stuck, `dump` prints the current stack of every thread, like a traceback taken from outside:

```bash
$ python -m profiling.sampling dump 25464
Stack dump for PID 25464, thread 38576 (main thread, has GIL,
on CPU; most recent call last):
  File "loop.py", line 5, in <module>
    unique_urls(make_bookmarks(10_000))
  File "report.py", line 24, in unique_urls
    if b["url"] not in seen:
```

Other output formats are a flag away: `--flamegraph -o flame.html` writes an interactive HTML flame graph, `--gecko` a file for the Firefox Profiler, `--heatmap` per-line source colouring, and `--collapsed` the text format that Brendan Gregg's `flamegraph.pl` and speedscope read: one line per distinct stack, frames separated by `;`, then the sample count.

```bash
$ python -m profiling.sampling run --collapsed \
    -o stacks.txt report.py
$ grep unique_urls stacks.txt | cut -d';' -f5-
report.py:main:39;report.py:unique_urls:24 704
report.py:main:39;report.py:unique_urls:23 2
```

Two flags matter for servers. `--mode` chooses what counts: `wall` (the default) samples whatever the thread is doing, waiting included; `cpu` only time on the CPU; `gil` only time holding the GIL. An async server that is slow but idle in `cpu` mode is waiting on something, usually the database. `--async-aware` reconstructs stacks per asyncio task instead of showing the event loop's internals, and `-a` samples all threads.

> **Coming from JS/TS.** `node --cpu-prof` (or `--prof` with `--prof-process`) is a sampling profiler too, and the Chrome DevTools flame chart is the same picture as `--flamegraph`. Clinic.js's Doctor and Flame map roughly to `--mode cpu` versus `wall` and to the flame graph. The difference is attaching: Node needs `--inspect` at startup, while `profiling.sampling attach` works on any CPython 3.15 process. For older Pythons, py-spy does the same job.

### Memory: `tracemalloc`

`tracemalloc` records where each block of memory was allocated. Start it, run the code, then ask for the total and the top lines:

```python
import tracemalloc
from pathlib import Path

from report import make_bookmarks

tracemalloc.start()
bookmarks = make_bookmarks(20_000)
current, peak = tracemalloc.get_traced_memory()
print(f"current {current / 2**20:.1f} MiB, "
      f"peak {peak / 2**20:.1f} MiB")

snapshot = tracemalloc.take_snapshot()
for stat in snapshot.statistics("lineno")[:2]:
    frame = stat.traceback[0]
    print(f"{Path(frame.filename).name}:{frame.lineno}"
          f" {stat.size / 2**20:.1f} MiB in"
          f" {stat.count} blocks")
```

```text
current 6.4 MiB, peak 6.4 MiB
report.py:12 4.9 MiB in 59972 blocks
random.py:437 1.5 MiB in 39999 blocks
```

Twenty thousand small dicts with their URL strings cost 4.9 MB: line 12 is the dict-building line of `make_bookmarks`, and the lists of tags come from `random.sample`. To find a leak in a long-running server, take a snapshot, run traffic, take another and print `snapshot2.compare_to(snapshot1, "lineno")`: the lines whose memory only grows are the suspects. Tracing slows the program down noticeably, so use it in a test or a staging copy, not on every production request.

## Performance tips, measured

The numbers below come from small scripts run on the same machine; each changes one thing.

### Pick the right data structure

`unique_urls` checks membership in a list, which scans it: each check is O(n), and the loop makes it O(n²). A set or dict check is a hash lookup. Keeping the order with `dict.fromkeys`:

```python
import timeit

from report import make_bookmarks, unique_urls


def unique_urls_fast(bookmarks):
    return list(dict.fromkeys(b["url"] for b in bookmarks))


bookmarks = make_bookmarks(20_000)
assert unique_urls(bookmarks) == unique_urls_fast(bookmarks)
for fn in (unique_urls, unique_urls_fast):
    t = min(timeit.repeat(lambda: fn(bookmarks), number=1,
                          repeat=3))
    print(f"{fn.__name__:16}: {t * 1000:7.1f} ms")
```

```text
unique_urls     :   715.7 ms
unique_urls_fast:     0.9 ms
```

Eight hundred times faster, from changing a container. This is the most common big win in real Python code: `in` on a list inside a loop, `list.pop(0)` instead of `collections.deque.popleft()`, or searching a list of records instead of building a dict by key once. Chapter 3 has the complexity table.

### Build strings with `join`

Strings are immutable, so `s += piece` in a loop can copy the whole string each time, which is quadratic. CPython has an optimisation for the common case: when nothing else refers to the string, `+=` resizes it in place. Any other reference disables it:

```python
import timeit

lines = [f"line {i}\n" for i in range(100_000)]


def plus_equals():
    out = ""
    for line in lines:
        out += line
    return out


def plus_equals_shared():
    out = ""
    for line in lines:
        _alias = out  # a second reference
        out += line
    return out


def join():
    return "".join(lines)


for f in (plus_equals, plus_equals_shared, join):
    t = min(timeit.repeat(f, number=1, repeat=3))
    print(f"{f.__name__:18}: {t * 1000:9.1f} ms")
```

```text
plus_equals       :       9.4 ms
plus_equals_shared:    2460.3 ms
join              :       0.5 ms
```

The fast `+=` is an implementation detail that one innocent line breaks, and other interpreters (PyPy) do not have it. Collect the pieces in a list and `"".join` them, or write to an `io.StringIO`.

### Cache repeated work

`normalise` ran 60,000 times for eight distinct tags. `functools.cache` (Chapter 4) remembers results by argument:

```python
import functools
import timeit

from report import make_bookmarks, normalise

bookmarks = make_bookmarks(20_000)
fast_normalise = functools.cache(normalise)


def count(fn):
    counts = {}
    for b in bookmarks:
        for tag in b["tags"]:
            key = fn(tag)
            counts[key] = counts.get(key, 0) + 1
    return counts


for label, fn in [("plain", normalise),
                  ("cached", fast_normalise)]:
    t = min(timeit.repeat(lambda: count(fn), number=1,
                          repeat=5))
    print(f"{label}: {t * 1000:.1f} ms")
print(fast_normalise.cache_info())
```

```text
plain: 16.8 ms
cached: 4.0 ms
CacheInfo(hits=299992, misses=8, maxsize=None, currsize=8)
```

`cache` never evicts, so use it only when the set of arguments is small and fixed; `lru_cache(maxsize=1024)` bounds it. Both are per process, so each Uvicorn worker has its own copy, and they are wrong for anything that changes in the database. For shared or expiring data, use Redis or the database itself.

The cheapest request is the one the server never receives. HTTP caching headers let browsers and CDNs reuse responses: `Cache-Control` says for how long, and an `ETag` lets a client ask "has it changed?" and get an empty `304 Not Modified` instead of the body:

```python
import hashlib
import json

from fastapi import FastAPI, Request, Response
from fastapi.testclient import TestClient

app = FastAPI()
TAGS = ["python", "rust", "sql"]


@app.get("/tags")
def tags(request: Request) -> Response:
    body = json.dumps(TAGS).encode()
    etag = '"' + hashlib.sha256(body).hexdigest()[:16] + '"'
    headers = {"ETag": etag,
               "Cache-Control": "public, max-age=60"}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(body, media_type="application/json",
                    headers=headers)


client = TestClient(app)
first = client.get("/tags")
print(first.status_code, first.headers["etag"])
again = client.get("/tags", headers={
    "If-None-Match": first.headers["etag"]})
print(again.status_code, len(again.content))
```

```text
200 "b3678a52d5b6dbd8"
304 0
```

Use `public` only for data that is the same for every user; responses that depend on the `Authorization` header need `private` or `no-store`.

### Never block the event loop

Chapter 16 showed the trap; here it is measured. Ten concurrent tasks each wait 0.2 seconds, once with a blocking call inside `async def`, once awaiting, once with the blocking call moved to a thread:

```python
import asyncio
import time


async def blocking():
    time.sleep(0.2)  # a sync driver, requests, hashing...


async def non_blocking():
    await asyncio.sleep(0.2)


async def offloaded():
    await asyncio.to_thread(time.sleep, 0.2)


async def main():
    for fn in (blocking, non_blocking, offloaded):
        start = time.perf_counter()
        await asyncio.gather(*(fn() for _ in range(10)))
        took = time.perf_counter() - start
        print(f"{fn.__name__:12}: {took:.2f} s")


asyncio.run(main())
```

```text
blocking    : 2.01 s
non_blocking: 0.21 s
offloaded   : 0.21 s
```

In a server, the blocking version means every other request on that worker waits too. The usual culprits are a synchronous HTTP client or database driver, password hashing, big JSON or image processing, and `open()` on slow network storage. Running with `PYTHONASYNCIODEBUG=1` makes asyncio log every step that holds the loop for more than 100 ms (`Executing <Task finished ... coro=<blocking() ...>> took 0.201 seconds`), which finds them in a test run. In FastAPI, a plain `def` endpoint runs in a thread pool and is the simple fix for blocking code.

### Count the queries

Database round trips dominate most API latency, and the N+1 pattern from Chapter 17 hides them. An event listener counts the statements a block of code sends, which also makes a good test assertion:

```python
from sqlalchemy import (ForeignKey, create_engine, event,
                        select)
from sqlalchemy.orm import (DeclarativeBase, Mapped, Session,
                            mapped_column, relationship,
                            selectinload)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    marks: Mapped[list[Mark]] = relationship()


class Mark(Base):
    __tablename__ = "marks"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"))


engine = create_engine("sqlite://")
Base.metadata.create_all(engine)
queries = []
event.listen(engine, "before_cursor_execute",
             lambda *args: queries.append(args[2]))

with Session(engine) as s:
    s.add_all([User(marks=[Mark(), Mark()])
               for _ in range(50)])
    s.commit()

for options in ([], [selectinload(User.marks)]):
    queries.clear()
    with Session(engine) as s:
        users = s.scalars(select(User).options(*options))
        total = sum(len(u.marks) for u in users)
    print(f"{total} marks in {len(queries)} queries")
```

```text
100 marks in 51 queries
100 marks in 2 queries
```

Against SQLite in memory 51 queries are still fast; against PostgreSQL on another machine, each one is a network round trip of a millisecond or more. Also check the database side: `EXPLAIN ANALYZE` for the slow queries, an index for every column you filter or join on, and pagination for every list endpoint.

### JSON speed

orjson is a JSON library written in Rust. Measured on 10,000 bookmark records, against the standard library and Pydantic, which FastAPI uses:

```python
import json
import timeit

import orjson
from pydantic import BaseModel, TypeAdapter


class Bookmark(BaseModel):
    id: int
    url: str
    title: str
    is_read: bool
    tags: list[str]


rows = [{"id": i, "url": f"https://example.com/{i}",
         "title": f"Bookmark {i}", "is_read": i % 2 == 0,
         "tags": ["python", "web"]}
        for i in range(10_000)]
text = json.dumps(rows)
models = [Bookmark(**r) for r in rows]
adapter = TypeAdapter(list[Bookmark])
assert orjson.loads(text) == json.loads(text)

cases = {
    "json.dumps": lambda: json.dumps(rows),
    "orjson.dumps": lambda: orjson.dumps(rows),
    "pydantic dump": lambda: adapter.dump_json(models),
    "json.loads": lambda: json.loads(text),
    "orjson.loads": lambda: orjson.loads(text),
    "pydantic parse": lambda: adapter.validate_json(text),
}
for name, fn in cases.items():
    t = min(timeit.repeat(fn, number=20, repeat=5)) / 20
    print(f"{name:14}: {t * 1000:5.2f} ms")
```

```text
json.dumps    :  4.68 ms
orjson.dumps  :  0.79 ms
pydantic dump :  2.92 ms
json.loads    :  4.96 ms
orjson.loads  :  3.59 ms
pydantic parse: 13.65 ms
```

orjson serialises about six times faster than `json`, but parses only a little faster, and `orjson.dumps` returns `bytes`, not `str`. Pydantic parsing is slower because it also validates every field, which is the work you want at an API boundary. For FastAPI the conclusion is that orjson is no longer needed: when an endpoint has a return type or `response_model`, FastAPI serialises straight to JSON bytes through Pydantic's Rust core, and `ORJSONResponse` is deprecated in 0.168 for that reason. Use orjson in scripts that move a lot of JSON, after measuring that JSON is the bottleneck. (And check what the dependency audit below says about it first.)

### When Python is too slow: native code and the JIT

When profiling shows one hot loop of pure-Python arithmetic and better algorithms are exhausted, move that loop out of the interpreter. In rough order of effort:

- **Use a library that already does it in C or Rust**: NumPy and Polars for numeric and columnar work, `re` and `str` methods instead of character loops, `hashlib`, orjson, Pydantic.
- **Cython** compiles a Python-like language with type declarations to a C extension; good for speeding up an existing module step by step.
- **Rust with PyO3 and maturin**: write the function in Rust, annotate it with `#[pyfunction]`, and `maturin develop` builds a wheel you import like any module. This is how Pydantic's core, orjson and Polars are built, and it gives memory safety and easy threading. `maturin` also publishes wheels for every platform from CI.
- **The free-threaded build** (Chapters 1 and 14) lets CPU-bound threads run in parallel in one process, if your dependencies support it.

All of them add a build step and a second language, so they are for measured bottlenecks, not for code that waits on the database.

CPython has also had an experimental JIT compiler since 3.13. It is compiled into the official Windows build of 3.15.2 used here (`is_available()` is `True`) but off by default; the `PYTHON_JIT=1` environment variable turns it on, and `sys._jit` (an underscore name: internal and subject to change) reports its state:

```python
import sys


def work(n):
    hits = 0
    for i in range(n):
        hits += sys._jit.is_active()
    return hits


print(sys._jit.is_available(), sys._jit.is_enabled())
print(work(100_000))
```

```bash
$ python jit.py
True False
0
$ PYTHON_JIT=1 python jit.py
True True
95998
```

With the JIT enabled, the hot loop ran as machine code for almost all of its 100,000 iterations (the first few thousand warm it up). On a loop of integer arithmetic, 20 million iterations took 0.93 seconds without it and 0.88 to 0.91 seconds with it on this machine, about 3–5%. *What's New in Python 3.15* reports a 7–8% geometric mean gain on the pyperformance suite on x86-64 Linux, with individual benchmarks ranging from about 15% slower to more than twice as fast. It is still experimental: measure your own workload before turning it on in production.

## A security checklist for Python backends

Chapter 18 covered authentication, CORS and error bodies. These are the rest of the things to check before going live.

**Audit dependencies.** Most of the code you deploy is other people's. uv 0.13 has an experimental `uv audit` that checks the locked versions against the OSV vulnerability database; `pip-audit` (from PyPA) does the same for a requirements file. Run on the Bookmarks project at the time of writing, both flagged the package added for the JSON benchmark:

```bash
$ uv audit --locked --no-dev
warning: `uv audit` is experimental and may change without
warning. Pass `--preview-features audit-command` to disable
this warning.
Resolved 82 packages in 0.96ms
Found 4 known vulnerabilities and no adverse project statuses
in 74 packages

Vulnerabilities:

orjson 3.13.0 has 4 known vulnerabilities:

- PYSEC-2026-4405: Use-after-free in orjson.loads() when
  decoding a released memoryview

  No fix versions available
...
$ uv export --no-dev --no-emit-project -o requirements.txt
$ uvx pip-audit -r requirements.txt --disable-pip
Found 4 known vulnerabilities in 1 package
Name   Version ID              Fix Versions
------ ------- --------------- ------------
orjson 3.13.0  PYSEC-2026-4404
orjson 3.13.0  PYSEC-2026-4405
orjson 3.13.0  PYSEC-2026-4403
orjson 3.13.0  PYSEC-2026-4406
```

Both exit with status 1, so they fail a CI job. When no fix exists yet, you decide: remove the package (FastAPI does not need it), or record an exception with `--ignore-until-fixed ID`, which keeps failing once a fixed version appears. Also enable Dependabot or Renovate to raise lock file updates, and update regularly so security fixes are small upgrades.

**Secrets and debug output.** Secrets come from the environment or mounted files, never from the repository, the image or logs. `FastAPI(debug=True)` returns the full traceback to the client on an unhandled error, local values included:

```python
>>> from fastapi import FastAPI
>>> from fastapi.testclient import TestClient
>>> def make(debug):
...     app = FastAPI(debug=debug)
...     @app.get("/boom")
...     def boom():
...         dsn = "postgresql://app:hunter2@db/app"
...         raise RuntimeError("cannot connect to " + dsn)
...     return TestClient(app, raise_server_exceptions=False)
...
>>> for debug in (False, True):
...     r = make(debug).get("/boom")
...     print(r.status_code, "hunter2" in r.text,
...           r.text.splitlines()[0])
...
500 False Internal Server Error
500 True Traceback (most recent call last):
```

Leave `debug` at its default, `False`, outside development; the same goes for `/docs` if the API is not public (`FastAPI(docs_url=None, redoc_url=None, openapi_url=None)`).

**Never deserialise untrusted data with code-executing formats.** `pickle` runs code chosen by whoever wrote the bytes, during `loads`:

```python
>>> import pickle
>>> class Evil:
...     def __reduce__(self):
...         return (print, ("ran during loads",))
...
>>> data = pickle.dumps(Evil())
>>> obj = pickle.loads(data)
ran during loads
```

A real payload calls `os.system` instead of `print`. The same is true of `yaml.load` with an unsafe loader, `eval` and `exec`, `shelve`, and `torch.load` on older settings. Use JSON for anything that crosses a trust boundary, `yaml.safe_load` for YAML, and `ast.literal_eval` to read Python literals:

```python
>>> import ast
>>> import yaml
>>> try:
...     yaml.safe_load("!!python/object/apply:os.getcwd []")
... except yaml.YAMLError as e:
...     print(type(e).__name__)
...
ConstructorError
>>> ast.literal_eval("[1, {'a': (2, 3)}]")
[1, {'a': (2, 3)}]
```

**SQL injection.** SQLAlchemy's `select()` and bound parameters (`text("... WHERE id = :id")` with `{"id": value}`) are safe. An f-string or `%` formatting inside `text()` or `cursor.execute` is not; ruff's `S608` rule flags it. Identifiers such as a user-chosen sort column cannot be bound: map them through a dict of allowed values.

**Server-side request forgery (SSRF).** Any feature that fetches a URL a user supplied, such as the Bookmarks dead-link checker, can be pointed at addresses only the server can reach: `http://localhost:8000/admin`, a database port, or the cloud metadata service at `169.254.169.254`, which hands out credentials. Allow only `http` and `https`, resolve the host, and refuse non-public addresses:

```python
import ipaddress
import socket
from urllib.parse import urlsplit


def check_public_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise ValueError(
            f"scheme {parts.scheme!r} not allowed")
    if not parts.hostname:
        raise ValueError("no host")
    default_port = 443 if parts.scheme == "https" else 80
    try:
        infos = socket.getaddrinfo(
            parts.hostname, parts.port or default_port,
            type=socket.SOCK_STREAM)
    except socket.gaierror as e:
        host = parts.hostname
        raise ValueError(f"cannot resolve {host}") from e
    for *_, sockaddr in infos:
        ip = ipaddress.ip_address(sockaddr[0])
        if not ip.is_global:
            raise ValueError(f"{parts.hostname} is {ip}")
    return url
```

```python
>>> for url in ["file:///etc/passwd",
...             "http://localhost:8000/admin",
...             "http://169.254.169.254/latest/",
...             "http://[::ffff:127.0.0.1]/",
...             "http://10.0.0.7/"]:
...     try:
...         check_public_url(url)
...     except ValueError as e:
...         print(e)
...
scheme 'file' not allowed
localhost is ::1
169.254.169.254 is 169.254.169.254
::ffff:127.0.0.1 is ::ffff:127.0.0.1
10.0.0.7 is 10.0.0.7
```

Checking the resolved address rather than the URL text catches IPv6-mapped and other spellings of the same address. Note that `socket.getaddrinfo` blocks the calling thread: in an `async def` worker like `LinkChecker`, call `await asyncio.get_running_loop().getaddrinfo(...)` (or run `check_public_url` via `asyncio.to_thread`) so slow DNS lookups do not freeze the event loop. Two gaps remain: the HTTP client resolves the name again (a DNS server can answer differently the second time), and it follows redirects to internal addresses. So also turn off redirects (`follow_redirects=False` in httpx, then check each `Location` yourself) and, for the strongest protection, run the checker where the network itself blocks private ranges.

**The rest of the list:**

- **HTTPS only**, terminated at the proxy, with `Strict-Transport-Security`; add `X-Content-Type-Options: nosniff` and, for any HTML, a `Content-Security-Policy`, in the proxy or a small middleware.
- **CORS** with an explicit list of origins (Chapter 18).
- **Rate limits** on login, registration and anything expensive, at the proxy or with `slowapi`; limits on request body size at the proxy.
- **Timeouts** on every outgoing HTTP call and database query, so a slow dependency cannot hold every worker.
- **Containers** run as a non-root user, from a slim, regularly rebuilt base image, with a read-only root filesystem where the platform allows it.
- **Logs** record who did what, but not passwords, tokens or full request bodies.
- **ruff's `S` rules** (flake8-bandit) catch `pickle`, `eval`, `yaml.load`, `subprocess` with `shell=True`, hard-coded passwords and `assert` used for checks in CI.

## Continuous integration

A CI pipeline runs the same commands on every push, from the lock file, so "works on my machine" becomes "works from `uv.lock`". `.github/workflows/ci.yml`:

```yaml
name: ci

on:
  push:
    branches: [main]
  pull_request:

jobs:
  check:
    runs-on: ubuntu-latest
    services:
      postgres:  # matches the default TEST_DATABASE_URL
        image: postgres:17
        env:
          POSTGRES_USER: app
          POSTGRES_PASSWORD: secret
          POSTGRES_DB: app_test
        ports:
          - 5432:5432
        options: >-
          --health-cmd "pg_isready -U app -d app_test"
          --health-interval 2s
          --health-retries 15
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v10.4.2
        with:
          enable-cache: true
      - name: Install the locked environment
        run: uv sync --locked
      - name: Lint and format
        run: |
          uv run ruff check .
          uv run ruff format --check .
      - name: Type check
        run: uv run pyright
      - name: Tests
        run: uv run pytest -q
      # Tip: also run `uv run alembic upgrade head` and
      # `uv run alembic check` to catch missing migrations.
      - name: Audit dependencies
        run: uv audit --locked --no-dev
        env:
          UV_PREVIEW_FEATURES: audit-command
```

The tests need PostgreSQL (Chapter 19), so the job starts a `postgres:17` service container, and GitHub waits for its health check before the steps run. Its user, password and database match the default `TEST_DATABASE_URL` in `conftest.py`, `postgresql+asyncpg://app:secret@localhost/app_test`. `setup-uv` installs uv and caches its downloads between runs; `uv sync --locked` reads `requires-python` and downloads Python 3.15 itself. Each step fails the job on a non-zero exit, so the order is cheapest first. setup-uv publishes only exact version tags, so the reference is pinned to `v10.4.2`; security-conscious projects pin every action to a commit SHA instead, and let Dependabot update it. The workflow was checked by parsing it, not run on GitHub. Parsing it with PyYAML shows a famous YAML 1.1 quirk:

```python
>>> import yaml
>>> doc = yaml.safe_load(open(".github/workflows/ci.yml"))
>>> list(doc)
['name', True, 'jobs']
```

`on` is a boolean in YAML 1.1, so the key became `True`. GitHub's parser treats it as the string, so the workflow is fine, but a Python script that reads workflows must look up `doc[True]`, or quote the key (`"on":`).

A deployment workflow adds a second job that runs after `check` passes on `main`: build and push the image (`docker/build-push-action`), run the migration step, then roll out the new image.

## Sharp edges

- **Different base images in the two stages** break the venv: its scripts point at the builder's Python path.
- **Shell-form `CMD`** puts `/bin/sh` at PID 1, which does not forward `SIGTERM`; requests are cut off at the kill timeout.
- **A missing `.dockerignore`** copies your Windows or macOS `.venv`, `.env` and `.git` into the image.
- **`uv sync` without `--locked`** in a build can re-resolve and install versions nobody tested.
- **Migrating at application startup** with several workers races; run migrations once as a release step.
- **`--forwarded-allow-ips "*"`** on a port the internet can reach lets any client fake its IP address.
- **`fastapi run` listens on `0.0.0.0`**, plain `uvicorn` on `127.0.0.1`; inside a container you need `0.0.0.0`.
- **Every worker has its own memory, caches and connection pool**: multiply by the worker count.
- **`functools.cache` in a server** is per process and never expires.
- **`s += piece` is fast until it is not**: one extra reference makes it quadratic.
- **Blocking calls in `async def`** stall every request on that worker.
- **Environment variables beat the secrets directory** in pydantic-settings.
- **`FastAPI(debug=True)`** sends tracebacks, with local values, to clients.
- **`on:` parses as `True`** in YAML 1.1 tools.

## Mental model checklist

- `uv.lock` is the deployable artefact; `uv sync --locked --no-dev` installs it exactly, and `uv export` translates it for other tools.
- A multi-stage image builds the venv where uv lives and ships it where uv does not; layer order makes dependency installs cached and code changes cheap.
- Uvicorn's parent process supervises workers; each worker is a full copy of the app with its own pool, and the number is bounded by memory and database connections.
- The proxy terminates TLS and reports the client in forwarded headers, which Uvicorn trusts only from listed addresses.
- `SIGTERM` starts a graceful shutdown: stop accepting, finish in-flight requests, run the lifespan exit, within a timeout shorter than the orchestrator's.
- Configuration is environment plus mounted secrets, validated at startup into one cached settings object.
- Migrations are a single release step before the new code starts, written so the old and new code can both run against them.
- Measure first: `timeit` for snippets, cProfile for exact call counts, `profiling.sampling` for low-overhead and live processes, `tracemalloc` for memory.
- The big wins are algorithmic: right containers, fewer queries, no blocking in the event loop, caching; native code comes after.
- Security is a checklist: dependencies audited, secrets out of code, no debug output, no unsafe deserialisation, bound SQL parameters, and URL fetching that refuses internal addresses.

## Key takeaways

- Build images in two stages from `python:3.15-slim`, with uv copied in, `uv sync --locked` in two cached steps, bytecode compiled, a non-root user and an exec-form `CMD`.
- Use Compose (or your platform) to order the start: database healthy, migrations done, then the API.
- Run `uvicorn --workers` or one worker per container; Gunicorn now takes `-k uvicorn_worker.UvicornWorker`.
- Behind a proxy, set `--forwarded-allow-ips` to the proxy's address and `--root-path` when it serves the app under a prefix.
- Keep configuration in the environment, secrets in mounted files or a secret store, and fail at startup on bad values.
- Never migrate from every worker at startup.
- Profile before optimising; 3.15's `python -m profiling.sampling` can run, attach to and dump live processes.
- Prefer algorithmic fixes (sets over lists, `join`, caching, `selectinload`) to micro-optimisations or native code; the JIT is off by default and not yet a big win.
- Audit dependencies in CI with `uv audit` or `pip-audit`, and lint security issues with ruff's `S` rules.

## Review Questions

1. What is the difference between `uv sync` and `uv sync --locked` in a Docker build, and why does it matter?
2. Why does the Dockerfile run `uv sync` twice, and why are `uv.lock` and `pyproject.toml` bind-mounted for the first run instead of copied?
3. What does `UV_COMPILE_BYTECODE=1` buy you in a container, and what does it cost?
4. Find the bug: the builder stage is `FROM python:3.15` and the runtime stage is `FROM python:3.15-alpine`. What breaks, and why?
5. The container takes 10 seconds to stop and in-flight requests fail. The Dockerfile ends with `CMD uvicorn app.main:app --host 0.0.0.0`. What is wrong?
6. Your logs from a container arrive late or not at all after a crash. Which environment variable fixes it, and what is the underlying cause?
7. Why should the build context have a `.dockerignore` with `.venv` and `.env` in it? Give one problem for each.
8. In the Compose file, what do `condition: service_healthy` and `condition: service_completed_successfully` each guarantee?
9. What is the difference in default listening address between `fastapi run` and `uvicorn`, and why does it matter in a container?
10. A server has 4 cores and 2 GB of RAM, each worker uses 150 MB, and PostgreSQL allows 100 connections. The pool is `pool_size=10, max_overflow=10`. How many Uvicorn workers would you start, and what limits it?
11. You kill one Uvicorn worker process. What does the parent process do?
12. What is the current recommended worker class for running Uvicorn under Gunicorn, and which package provides it?
13. Behind nginx, `request.client.host` is always `127.0.0.1` and redirects go to `http://`. Which Uvicorn settings are involved, and which headers must nginx send?
14. Why is `--forwarded-allow-ips "*"` dangerous on a port reachable from the internet?
15. A proxy serves the app at `https://example.com/api/` and strips `/api`. What does `--root-path /api` change, and what does it not change?
16. Describe what Uvicorn does between receiving `SIGTERM` and exiting. Why should `--timeout-graceful-shutdown` be lower than the orchestrator's kill timeout?
17. With the chapter's `Settings`, `BOOKMARKS_JWT_SECRET` is set in the environment and `/run/secrets/bookmarks_jwt_secret` also exists. Which value is used? What if only the file exists?
18. Why is running `alembic upgrade head` in the app's startup code a problem with four workers? Where should it run instead?
19. You want to rename the column `notes` to `description` without downtime. Outline the releases.
20. What is the difference between `tottime` and `cumtime` in cProfile output?
21. Name two advantages of `python -m profiling.sampling` over cProfile, and one thing cProfile tells you that a sampling profiler cannot.
22. cProfile reported `report.py:21(unique_urls)` and the sampling profiler `report.py:24(unique_urls)`. Why the different line numbers?
23. An async API is slow, but the sampling profiler in `--mode cpu` shows the workers almost idle. What does that suggest, and which mode shows the waiting?
24. What does this print, roughly, and why?

    ```python
    import asyncio, time

    async def job():
        time.sleep(0.1)

    async def main():
        t = time.perf_counter()
        await asyncio.gather(*(job() for _ in range(5)))
        print(round(time.perf_counter() - t, 1))

    asyncio.run(main())
    ```

25. Find the bug: a FastAPI app caches each user's bookmark count with `@functools.cache def count_for(user_id): ...` that queries the database. Name two problems.
26. Why is building a large string with `+=` in a loop sometimes fast and sometimes quadratic in CPython?
27. FastAPI 0.168 deprecates `ORJSONResponse`. Why is it no longer needed, and when is orjson still worth using?
28. How do you turn on the JIT in CPython 3.15, and how can a program tell whether it is enabled?
29. Why is `pickle.loads` on data from a client dangerous, while `json.loads` is not? What should you use to read YAML and Python literals?
30. The dead-link checker refuses URLs whose text contains `localhost` or `127.0.0.1`. Give two ways an attacker can still make it fetch an internal address, and the fixes.
