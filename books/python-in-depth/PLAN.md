# Plan: *Python 3.15 in Depth*

Subtitle: *Scripting, automation and web backends for JavaScript and TypeScript developers*

Status: Book 1 written (December 2026): all 20 chapters, the example projects, the answers, the final tests and their answer key.

## Decisions

| Topic | Decision |
|---|---|
| Python version | CPython 3.15 (October 2026), the standard GIL build unless a section says otherwise |
| Format | Same as the *in Depth* books: preface, 20 chapters, answers to review questions, six final tests, answer key |
| Extras | One example-projects chapter, placed after Chapter 20 |
| Tests | Review questions at the end of each chapter, plus six final tests, written like the Svelte, SvelteKit and Astro books |
| Reader | An experienced JavaScript/TypeScript developer; every chapter compares Python to JS/TS |
| Web framework | FastAPI only |
| Tooling | `uv`, `pyproject.toml`, `ruff`, `pytest`, pyright (mypy mentioned) |
| Companion | *Python for AI and ML in Depth* (Book 2) comes later and reuses Chapters 15–19 of this book |

## File layout

```
books/python-in-depth/
  meta.yaml                      title: Python 3.15 in Depth, output: Python-3.15-in-Depth.epub
  cover.png                      optional
  src/01-preface.md
  src/02-...md to 21-...md       Chapters 1–20
  src/22-example-projects.md
  src/23-answers-to-chapter-review-questions.md
  src/24-final-tests.md
  src/25-final-tests-answer-key.md
```

## Chapter conventions

Every chapter has the same structure as in *Svelte 5 in Depth*:

- `## ` sections for the main topics, each with working code examples.
- **Coming from JS/TS** callouts, short side-by-side comparisons where Python differs from what a JS developer expects (for example `==` vs `is`, block scope, truthiness, `this` vs `self`, `Promise` vs `asyncio`).
- **Sharp edges**: the known pitfalls for the topic.
- `## Key takeaways`: 6–10 bullets.
- `## Review Questions`: 20–30 questions mixing recall, "what does this print?", find-the-bug and short design questions. The answers go in file 23.
- Code fences tagged `python`, `bash`, `toml`, `json`, `text`. Long lines are avoided because the build hard-wraps code at 62 characters.
- Each chapter runs to roughly 600–800 Markdown lines, as the Svelte book does.

**How the book is checked.** Every code example and every "what does this print?" question is run on CPython 3.15 before it goes into the book, in a scratch folder that isn't committed. The 3.15 facts are checked against the official *What's New in Python 3.15* and the library docs. Library versions (FastAPI, Pydantic, SQLAlchemy, Alembic, httpx, Typer, pytest) are pinned to their latest releases at the time of writing, and the preface lists them.

## Contents

### Preface (01)
Who the book is for, the versions it covers, how it was checked, how to use it (Part I in order, the rest in any order) and the tooling it assumes.

### Part I: The language

**1. The Python mental model and a modern setup (02)**
- What CPython is: an interpreter running bytecode, the GIL and the free-threaded build, PyPI
- Installing Python and creating projects with `uv` (`uv init`, `uv add`, `uv run`, the lock file); `pyproject.toml` compared to `package.json`
- Virtual environments, and why Python has no `node_modules` per project by default
- The REPL, running scripts, `if __name__ == "__main__"`
- Setting up `ruff`, pyright and `pytest`, and editor setup
- A complete first script

**2. Values, types and expressions (03)**
- Everything is an object: identity, type and value; `is` vs `==`
- Numbers: arbitrary-precision `int`, `float`, `Decimal`, `Fraction`; `/` vs `//`
- Strings: immutability, slicing, f-strings, the format mini-language, template strings (t-strings), bytes vs str, UTF-8 by default in 3.15
- `None`, `bool` and truthiness rules compared to JS
- Operators, chained comparisons, the walrus operator
- Indentation and the statement rules: `if`, `match`, `for`, `while`, `else` on loops

**3. Collections (04)**
- list, tuple, dict and set: performance characteristics and when to use each
- Comprehensions and generator expressions
- Unpacking, starred assignment, `*` and `**` in literals
- Copying: shallow vs deep, aliasing pitfalls
- Sorting with `key`, `sorted` vs `.sort()`
- `collections`: `Counter`, `defaultdict`, `deque`, `namedtuple`, `ChainMap`
- Structural pattern matching on collections

**4. Functions (05)**
- Positional, keyword, keyword-only and positional-only parameters; `*args`, `**kwargs`
- The mutable-default-argument trap
- Scope: LEGB, `global`, `nonlocal`, no block scope
- Closures and late binding in loops
- Functions as values: lambdas, `functools.partial`, `functools.cache`
- Docstrings and annotations

**5. Iterators and generators (06)**
- The iteration protocol (`__iter__`, `__next__`) compared to JS iterators
- Generators, `yield from`, generator pipelines
- `itertools` and `functools.reduce`
- Lazy evaluation and when it matters
- Sending values into generators (advanced)

**6. Classes and the data model (07)**
- Classes, `self`, instance vs class attributes, compared to JS classes and prototypes
- Dunder methods: `__repr__`, `__eq__`, `__hash__`, `__lt__`, `__len__`, `__getitem__`, operator overloading
- Properties
- Inheritance, `super()`, the MRO, mixins
- `dataclasses` in depth: `frozen`, `slots`, `field`, ordering
- `enum`
- Abstract base classes vs protocols

**7. Errors and context managers (08)**
- Exceptions compared to JS `throw`: the hierarchy, `try`/`except`/`else`/`finally`
- Custom exceptions, chaining (`raise ... from`), exception groups and `except*`
- Context managers: `with`, writing them with classes and with `contextlib.contextmanager`
- `ExitStack`, `suppress`
- Choosing between EAFP and LBYL

**8. Modules, packages and project layout (09)**
- How `import` works: `sys.path`, module caching, circular imports
- Packages, `__init__.py`, relative imports, the `src/` layout
- Explicit lazy imports, new in 3.15
- Dependency management with `uv`: groups, lock files, tools
- Packaging: building a wheel, entry points, publishing to PyPI
- Comparing the module systems: ESM vs Python imports

**9. Type hints in depth (10)**
- Annotations, deferred evaluation (PEP 649), and running pyright
- Built-in generics, `Optional` and unions, `Literal`, `Final`
- `TypedDict`, `Protocol`, `NewType`, `TypeAlias` and the `type` statement
- Generics with the new syntax (`def f[T](...)`), `ParamSpec`, `TypeVarTuple`
- Narrowing, `TypeGuard`/`TypeIs`, `assert_never`
- Comparing with TypeScript: structural vs nominal typing, what has no Python equivalent
- Runtime validation is a separate job (a preview of Pydantic in Chapter 16)

**10. Decorators, descriptors and metaprogramming (11)**
- Decorators: functions that wrap functions, `functools.wraps`, decorators with arguments, class decorators
- Descriptors: how `property`, methods and `__slots__` work underneath
- `__getattr__`, `__init_subclass__`, `__set_name__`
- A short look at metaclasses and when not to use them
- Introspection: `inspect`, `dir`, `vars`

### Part II: Scripting and automation

**11. Files and data formats (12)**
- `pathlib` for everything path-related; `open`, encodings, `newline`
- CSV, JSON, TOML (`tomllib`), and reading YAML through a library
- `shutil`, temporary files, globbing, watching a folder
- Date and time: `datetime`, `zoneinfo`, common timezone bugs
- Regular expressions with `re`, compared to JS regex

**12. Command-line tools (13)**
- `argparse` from the standard library, then Typer
- Logging done right: loggers, handlers, levels, structured logs
- `subprocess`: `run`, capturing output, exit codes, avoiding the shell
- Environment variables and configuration with `pydantic-settings`
- Scheduling: cron, Windows Task Scheduler, and running a script from them
- Installing a CLI with `uv tool install`

**13. HTTP clients and APIs (14)**
- `httpx`: sync and async clients, timeouts, headers, authentication
- Retries with backoff, pagination, rate limits
- Parsing and validating responses with Pydantic
- Scraping basics: HTML parsing, being polite to servers
- Testing HTTP code with mock transports (`respx`)

**14. Concurrency (15)**
- The GIL, I/O-bound vs CPU-bound work, the free-threaded build
- `threading` and `concurrent.futures`
- `multiprocessing` and process pools
- `asyncio` compared to JS's event loop: coroutines, tasks, `TaskGroup`, timeouts, cancellation
- Mixing sync and async code: `to_thread`, running blocking code
- Subinterpreters (`concurrent.interpreters`), briefly
- Choosing a concurrency model

**15. Testing in depth (16)**
- pytest basics: assertions, discovery, compared to Vitest
- Fixtures, scopes, `conftest.py`, `tmp_path`, `monkeypatch`
- `parametrize`, markers, skipping
- Mocking with `unittest.mock`: `patch`, `autospec`, and when not to mock
- Property-based testing with Hypothesis
- Coverage, test organisation, and testing async code

### Part III: Web backends with FastAPI

**16. FastAPI foundations (17)**
- ASGI, Starlette, Uvicorn; how a request reaches your function
- Path operations, path and query parameters, request bodies
- Pydantic v2 models in depth: validation, serialisation, custom validators, `model_config`
- Response models, status codes, the generated OpenAPI docs
- Project structure with `APIRouter`
- Comparing with Express and SvelteKit server routes

**17. Databases (18)**
- SQLAlchemy 2.0: engine, sessions, declarative models, typed `Mapped[...]` columns
- Queries with `select()`, relationships, loading strategies, N+1 queries
- Async SQLAlchemy with Postgres (`asyncpg`), SQLite for tests
- Transactions and the unit-of-work pattern
- Migrations with Alembic

**18. Dependencies, auth and errors (19)**
- Dependency injection with `Depends`: per-request sessions, sub-dependencies, `yield` dependencies
- Authentication: password hashing, OAuth2 password flow, JWTs, API keys
- Authorisation: roles and per-resource checks
- Middleware, CORS, exception handlers, consistent error responses
- Settings and secrets

**19. Background work, WebSockets and testing the API (20)**
- `BackgroundTasks`, and when to use a real job queue instead
- WebSockets and server-sent events
- Lifespan events and startup resources
- Testing with `TestClient` and `httpx.AsyncClient`, overriding dependencies, test databases
- Logging, tracing and health checks

**20. Production: packaging, deployment and performance (21)**
- Docker images for `uv` projects, multi-stage builds
- Running Uvicorn or Gunicorn workers behind a reverse proxy
- Configuration across environments, migrations on deploy
- Profiling: `cProfile`, the new sampling profiler in 3.15, memory profiling
- Performance tips: data structures, caching, async pitfalls, when to reach for C extensions or Rust
- Security checklist

### Example projects (22)

Three projects, each built step by step with complete code and its own pytest suite. Each ends with exercises for the reader to extend it.

1. **`tidy`: a file organiser and backup CLI** (Chapters 1–12, 15). It sorts a folder by rules from a TOML file and runs dry-run, move and backup-to-zip modes. Built with Typer, `pathlib`, logging, and tests using `tmp_path`.
2. **Expense tracker: from script to automated report** (Chapters 1–15). Version 1 reads a bank CSV and prints totals. Version 2 adds categories and a summary. Version 3 handles missing values, duplicates and refunds, and fetches exchange rates through an API with retries. Version 4 runs monthly and writes an HTML report. Tested with Hypothesis and mocked HTTP.
3. **Bookmarks API: a FastAPI and Postgres service** (Part III). It has users, auth, bookmarks with tags, search and pagination, uses Alembic migrations, a background job that checks for dead links, Docker Compose, and a full async test suite with dependency overrides.

### Back matter
- **23. Answers to chapter review questions:** one `## Chapter N` section per chapter.
- **24. Final tests:** six tests of increasing difficulty. Each has multiple choice, "code reading: what does this print?", find the bug, short answer and scenario/design sections. The conventions note says that snippets run under CPython 3.15 (GIL build) and that "prints" means exact stdout lines in order.
  1. Test 1: the mental model, values, collections, functions (Ch. 1–4)
  2. Test 2: iterators, classes, errors, modules (Ch. 5–8)
  3. Test 3: types and metaprogramming (Ch. 9–10)
  4. Test 4: scripting, HTTP and testing (Ch. 11–13, 15)
  5. Test 5: FastAPI, databases and auth (Ch. 16–19)
  6. Test 6: advanced and mixed: concurrency, descriptors, async FastAPI, production (Ch. 10, 14, 17–20)
- **25. Final tests: answer key**

## Writing order

1. `meta.yaml` and the preface
2. Chapters 1–10, then their answers
3. Chapters 11–15, then their answers
4. Chapters 16–20, then their answers
5. Example projects, with all three projects run and their tests passing on 3.15
6. Final tests and the answer key
7. A README table row, then a build check with `python build.py python-in-depth`

## Book 2 (later): *Python for AI and ML in Depth*

The outline agreed so far: data foundations (NumPy, pandas, visualisation, just enough math, data cleaning), classical ML with scikit-learn, deep learning with PyTorch and Hugging Face, then LLM apps and agents with the Claude API (structured output, tool use, RAG, agents, evals, serving with FastAPI from this book). Its full plan is in `books/python-ai-ml-in-depth/PLAN.md`.
