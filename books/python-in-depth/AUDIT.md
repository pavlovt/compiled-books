# Audit Report: *Python 3.15 in Depth*

Audit date: December 2026  
Target runtime: CPython 3.15.3 (standard GIL build)  
Output EPUB: `dist/Python-3.15-in-Depth.epub` (2,169,201 bytes)

---

## Summary & Scope

- **Size:** 25 source files under `src/`, 24,290 lines, ~178,020 words, 895 code blocks (719 Python blocks including indented blocks).
- **Structural checks:** All 25 files start with a single `# ` heading, all code fences are balanced and tagged, and all pipe tables have consistent column counts.
- **Line width:** Only 2 code blocks exceed the 62-character hard-wrap threshold in `build.py` (`src/03-values-types-and-expressions.md`, lines 106–114 at 68 chars and lines 186–190 at 65–70 chars).
- **Q&A alignment:** All 20 chapters' Review Questions match `src/23-answers-to-chapter-review-questions.md` 1-to-1 (**585/585**). All 6 Final Tests match `src/25-final-tests-answer-key.md` 1-to-1 (**170/170**).
- **Runtime verification on CPython 3.15.3:** 34 of 35 runnable pure-Python Final Test code-reading snippets matched the answer key verbatim; the single mismatch was Test 4 Q14 (`ZoneInfoNotFoundError: 'Europe/Berlin'` because `tzdata` is not installed on Windows without the package). All 20 chapters were also audited line by line for factual, code, security, cross-reference, and pedagogical issues.
- **Overall assessment:** High technical accuracy on CPython 3.14/3.15 features (t-strings, `frozendict`, UTF-8 mode default, PEP 649/749 deferred annotations & `annotationlib`, PEP 810 explicit lazy imports, PEP 728 `TypedDict(closed=True)`, PEP 758 unparenthesized `except`, PEP 765 `finally` warnings). One EPUB XML defect and several concrete code, security, cross-reference, and backmatter issues need fixing.

---

## Critical / Blocking Issues

1. **Invalid EPUB3 XML in Chapter 14** — `src/15-concurrency.md` (line 303), `EPUB/text/ch015.xhtml` (line 319, column 566)
   - `<lambda>` appears outside backticks in prose (`"Can't pickle <function <lambda> ...>: it's not found as __main__.<lambda>"`). Pandoc emits an unclosed raw `<lambda>` HTML tag inside XHTML, causing `xml.etree.ElementTree.ParseError: mismatched tag`. Strict EPUB3 readers (Apple Books, Kobo, Thorium, EPUBCheck) reject this file.
   - **Fix:** Wrap the full error string in backticks (or escape `<` / `>`).

2. **Wrong answer letter in Final Test 5, Q17** — `src/25-final-tests-answer-key.md` (lines 423–434) vs `src/24-final-tests.md` (lines 1540–1542)
   - Answer key states `17. **b.**`, but its own code block and explanation show `timing out` before `auth out`, which matches option **`c.`** (option `b.` has `auth out` before `timing out`).
   - **Fix:** Change line 423 from `17. **b.**` to `17. **c.**`.

3. **XSS & conversion-handling bug in Project 2 (`spend`) t-string `render()`** — `src/22-example-projects.md` (lines 1340–1354)
   - `elif isinstance(part.value, list): out.extend(render(item) for item in part.value)` assumes every interpolated `list` contains `Template` objects. Passing a `list[str]` (e.g., `["<script>alert(1)</script>"]`) iterates character-by-character over the string, matches `isinstance(part, str)`, and emits **unescaped raw HTML**.
   - It also ignores `part.conversion` (`!r`, `!s`, `!a`) on `Interpolation` objects.
   - **Fix:** Check `isinstance(item, Template)` (escaping non-`Template` values) and handle `part.conversion`.

4. **Stale contradictory narrative in Project 3 ("Making the pieces agree")** — `src/22-example-projects.md` (lines 2005–2034, 2104–2342)
   - Project 3's layout annotations and narrative claim 5 disagreements between Chapters 19 and 20 that were **already fixed** in `src/20-background-work-websockets-and-testing-the-api.md` and `src/21-production-packaging-deployment-and-performance.md`:
     1. Lines 2014, 2108 claim Ch. 20 omitted `database_url`/`link_timeout` from `Settings` and passed `_secrets_dir` to `Settings(...)` — Ch. 20 (lines 351–383) already has the merged `Settings` with `secrets_dir` in `model_config`.
     2. Lines 2005, 2028, 2150 claim Ch. 20's `.env.example` still used `DATABASE_URL` — Ch. 20 (lines 181–186) already uses `BOOKMARKS_DATABASE_URL`, and Ch. 19 (line 225) updates `migrations/env.py`.
     3. Lines 2034, 2202 claim nothing in Ch. 19 added the migration for `link_ok`/`checked_at` — Ch. 19 (lines 1062–1081) already creates and prints that migration.
     4. Lines 2008, 2325 claim Ch. 20's `Dockerfile` ran Uvicorn with `--workers 2` — Ch. 20 (lines 98–99, 113) already runs one worker with `--no-access-log`.
     5. Lines 2011, 2337 claim Ch. 20's `ci.yml` ran `pytest` with no database — Ch. 20 (lines 1123–1156) already includes the `postgres:17` service container.
   - **Fix:** Rewrite the layout notes and narrative to reflect only what genuinely changed in Project 3 (`conftest.py` switching to Alembic `downgrade`/`upgrade`/`check`, `alembic.ini` post-write hooks, `pyproject.toml`, `smoke.py`, and 60-col wrapping).

5. **Language metadata mismatch & mixed spelling** — `meta.yaml` (line 6)
   - `meta.yaml` declares `lang: en-US`, while prose uses predominantly British English (95 GB matches vs 78 US matches across prose: `behaviour`, `serialises`, `serialisation`, `cancelled`, `authorisation`, `specialised`, `colour`, `optimisation`, alongside US `color`, `parametrize`, `authorization`, `authorize`).
   - **Fix:** Align `meta.yaml` (`en-GB` or `en-US`) and normalize prose spellings consistently (keeping exact API/header spellings like `Authorization` and `pytest.mark.parametrize` unchanged).

---

## Factual & Technical Errors

- **`src/02-the-python-mental-model-and-a-modern-setup.md` (line 291):** Credits live REPL syntax highlighting to Python 3.13. PyREPL landed in 3.13; live syntax highlighting landed in **3.14**.
- **`src/02-the-python-mental-model-and-a-modern-setup.md` (line 336):** Says `multiprocessing` re-imports the main module in child processes "on Windows and macOS". Since Python **3.14**, `forkserver` replaced `fork` as the default on Linux as well, so the `if __name__ == "__main__":` guard is required on all major platforms by default.
- **`src/02-the-python-mental-model-and-a-modern-setup.md` (line 340):** Implies ES modules don't share mutable module state. Both ESM and Python modules are singletons; the actual difference is **encapsulation** (unexported ESM bindings are private and exports are read-only live bindings, whereas every top-level Python name is a public mutable attribute on the module object).
- **`src/02-the-python-mental-model-and-a-modern-setup.md` (lines 344–348, 516 [Q28]):** States *"Three tools cover what ESLint, Prettier and `tsc` do"*, then runs `uv add --dev ruff pytest` (omitting `pyright`, and `pytest` replaces Vitest/Jest rather than ESLint/Prettier/`tsc`). Only two tools (`ruff` and `pyright`) cover those three.
- **`src/02-the-python-mental-model-and-a-modern-setup.md` (line 301):** Says REPL `_` holds "the last value printed"; it actually holds the last **non-`None` expression result** (`print(5)` leaves `_` unchanged).
- **`src/03-values-types-and-expressions.md` (line 41):** Says `int()` "parses only integer literals". Actually `int("010")` succeeds while `int("0xff")` fails without `base=0`; better phrased as whole-number representations with no decimal point or exponent.
- **`src/04-collections.md` (line 145):** Says dict item views behave like sets without qualifying that `d.items()` only supports set operations when all **values** are hashable (`{"a": [1]}.items() & {("a", 1)}` raises `TypeError`).
- **`src/04-collections.md` (line 378):** Overstates that `copy.deepcopy` "copies any Python object"; open files, locks, sockets, generators, and tracebacks raise `TypeError`, and modules/functions/classes are returned unchanged.
- **`src/04-collections.md` (line 494):** Says only `-` drops zero/negative counts in `Counter`; both `+` and `-` drop zero and negative results.
- **`src/05-functions.md` (line 407):** Claims methods and comprehensions inside a class body "cannot see the class's own names without `self.` or the class name". For class-body comprehensions, neither `self.` nor the class name exists yet during class creation, and the comprehension's **outermost iterable** *can* see the class's own names directly.
- **`src/06-iterators-and-generators.md` (line 13):** Says `iter(obj)` calls `obj.__iter__()` without noting the legacy `__getitem__` fallback from index 0.
- **`src/07-classes-and-the-data-model.md` (line 53):** Notes `__new__` then `__init__`, omitting that `__init__` is skipped if `__new__` does not return an instance of the class.
- **`src/07-classes-and-the-data-model.md` (lines 97–99):** Claims `obj.name = value` *"always goes to the instance's `__dict__`"*; data descriptors intercept writes and `__slots__` removes `__dict__`.
- **`src/07-classes-and-the-data-model.md` (line 107):** Writes `type(x).__len__(x)` alongside `a.__add__(b)` and `x.__getitem__(k)`, which obscures the very rule stated on line 109 (special methods are looked up on the type, not the instance).
- **`src/07-classes-and-the-data-model.md` (line 156):** Misleading phrasing *"the `None` rule applies only to the class that defines `__eq__`"*. A subclass inheriting `__eq__` without defining `__hash__` still has `__hash__ is None`; `HPoint` is hashable only because it explicitly defines `__hash__`.
- **`src/07-classes-and-the-data-model.md` (line 557):** Implies `@staticmethod` is needed to stop binding in general; accessing an undecorated function on the **class** doesn't bind it in Python 3—`@staticmethod` stops binding when accessed through an **instance**.
- **`src/09-modules-packages-and-project-layout.md` (line 113):** Says `sys.meta_path` finders return a loader; since PEP 451 (and strictly since 3.12 removed `find_module`/`find_loader`), finders implement `find_spec()` and return a `ModuleSpec` containing a loader.
- **`src/09-modules-packages-and-project-layout.md` (line 476):** Lists `import.meta.main` in the ESM comparison table without noting `(Node 24+/Deno/Bun)` (not part of the ECMAScript spec itself).
- **`src/10-type-hints-in-depth.md` (line 316):** Explains why `TypedDict` isn't a `dict[str, int]` solely via extra keys; even a `closed=True` `TypedDict` isn't assignable to `dict` because `dict` is mutable (allowing `.clear()` or deleting required keys).
- **`src/10-type-hints-in-depth.md` (line 352):** Calls `collections.abc.Sized`, `Iterable`, `Hashable`, and `Container` "protocols" without qualifying that at runtime they are `ABCMeta` ABCs with `__subclasshook__` (`issubclass(collections.abc.Sized, typing.Protocol)` is `False`), whereas `typing.SupportsInt`, `SupportsAbs`, etc. are true `Protocol` classes.
- **`src/10-type-hints-in-depth.md` (line 480):** Flawed invariance example: `b: Box[int] = Box("x")` uses unrelated types (`str` vs `int`), which would fail even under covariance. Use a subtype pair such as `b: Box[float] = Box(1)` or `b: Box[object] = Box("x")`.
- **`src/11-decorators-descriptors-and-metaprogramming.md` (line 227):** Invalid `ParamSpec` decorator-factory recipe: declaring `[**P, R]` on the inner `decorator` while annotating outer `retry(times: int) -> Callable[[Callable[P, R]], Callable[P, R]]` puts `P` and `R` out of scope (fails pyright and runtime `annotationlib.get_annotations(..., Format.VALUE)`). Move `[**P, R]` to the outer factory or return a `Protocol` with generic `def __call__[**P, R](...)`.
- **`src/12-files-and-data-formats.md` (line 544 vs line 504):** Self-contradiction: line 544 says *"Subtracting two aware datetimes gives the true elapsed time, whatever their zones"*, which is false under PEP 495 when both share the same `tzinfo` object (as line 504 itself explains).
- **`src/12-files-and-data-formats.md` (line 251):** States JSON integers have "no size limit" without mentioning CPython's default 4,300-digit DoS limit (`sys.set_int_max_str_digits`).
- **`src/13-command-line-tools.md` (line 96):** Incomplete `BrokenPipeError` recipe: catching `BrokenPipeError` in `main` without redirecting stdout's fd to `os.devnull` still emits `Exception ignored on flushing sys.stdout` at shutdown.
- **`src/13-command-line-tools.md` (line 98):** Says redirected Windows output in 3.14 is `cp1252`; it uses the active Windows ANSI code page (`cp1252` on Western locales, `cp1251`/`cp932`/etc. elsewhere).
- **`src/15-concurrency.md` (line 69):** Says daemon threads are killed "when the main thread ends"; they are terminated when **no non-daemon threads remain**.
- **`src/17-fastapi-foundations.md` (lines 520, 543):** Says Pydantic `frozen=True` makes instances hashable without qualifying "when all field values are hashable" (a `list[str]` field still raises `TypeError`).
- **`src/18-databases.md` (line 194):** SQLAlchemy's `__init_subclass__` inspects annotations immediately at class definition time (using PEP 649 forward-ref support) and defers resolving relationship target names to `configure_mappers()`, rather than waiting until after the module executes to read annotations.
- **`src/19-dependencies-auth-and-errors.md` (line 790):** `CORSMiddleware` does **not** add CORS headers to unhandled 500 responses because Starlette's `ServerErrorMiddleware` sits outside all user middleware—only handled errors (4xx) receive them.
- **`src/21-production-packaging-deployment-and-performance.md` (line 105):** Says official `python:3.15-slim` ships without `.pyc` files. It already ships stdlib `.pyc` files; it is **`uv`** that skips compiling `.pyc` for installed packages unless `UV_COMPILE_BYTECODE=1` is set—and because `/app` is root-owned while running as `USER app`, Python cannot write `.pyc` at runtime and would recompile on *every* start, not just the first.

---

## Code, Runtime & Security Bugs

### Chapters 1–20

- **`src/02-the-python-mental-model-and-a-modern-setup.md` (lines 24–43):** `dis.dis(add_tax)` output prints line numbers `2` and `3`, while the source snippet puts `def add_tax` on line `3` and `return` on line `4`.
- **`src/02-the-python-mental-model-and-a-modern-setup.md` (line 460):** `ruff format --check` prints `3 files already formatted`, though only 2 Python files were created in the walkthrough (`src/wordfreq/__init__.py` and `tests/test_wordfreq.py`).
- **`src/04-collections.md` (lines 670–676, Review Q4):** Uncaught `TypeError` on `t[1] += [3]` makes `print(t)` unreachable; wrap in `try/except TypeError` or adjust the question wording.
- **`src/05-functions.md` (line 176):** Parameter name `f=6` shadows the enclosing function name `f`.
- **`src/06-iterators-and-generators.md` (line 79):** Uses `abc.Iterable` / `abc.Iterator` without showing `from collections import abc`.
- **`src/06-iterators-and-generators.md` (line 376):** Unused local variable `ts` in `parse()` fails the book's own `ruff` config (`F841`). Rename to `_ts` or `_`. Also `int(status)` / `int(ms)` can crash with `ValueError` on malformed 5-word lines.
- **`src/11-decorators-descriptors-and-metaprogramming.md` (line 365):** Unredacted memory address `<function K.util at 0x000001F1117485C0>` (replace with `0x...`).
- **`src/12-files-and-data-formats.md` (lines 162–169, 685–692):** Atomic writes use `NamedTemporaryFile`, which forces mode `0o600` (ignoring `umask` and breaking shared/daemon-readable files on Linux/macOS), omit `f.flush(); os.fsync(f.fileno())`, and can leak `.tmp` if `replace()` raises.
- **`src/12-files-and-data-formats.md` (lines 382, 391, 774):** Unclosed `open(...).read()` expressions contradicting the chapter's own rule; prefer `Path(...).read_text(encoding="utf-8")`.
- **`src/12-files-and-data-formats.md` (lines 668–675):** Short CSV rows fill missing columns with `None`, raising unhandled `TypeError` in `Decimal(...)` / `to_utc(...)` outside `except (InvalidOperation, ValueError):`.
- **`src/13-command-line-tools.md` (line 115):** `textstat.py` joins files with `"".join(...)`, merging boundary words and lines when a file lacks a trailing newline; use `"\n".join(...)` or accumulate per file.
- **`src/13-command-line-tools.md` (lines 709, 864):** `err['loc'][0]` drops nested `pydantic-settings` field names (e.g., `smtp.port` prints only `smtp`) and raises `IndexError` on empty `loc == ()`. Use `".".join(map(str, err["loc"])) or "config"`.
- **`src/13-command-line-tools.md` (line 793):** Windows `run-logsweep.cmd` calls bare `uv`, contradicting line 751's absolute-path rule for scheduled jobs.
- **`src/13-command-line-tools.md` (lines 944–953 vs line 908):** `test_clean_deletes_only_old_files` never clears `LOGSWEEP_ROOT`, exported by the shell step at line 908—running `uv run pytest -q` in the same shell fails.
- **`src/14-http-clients-and-apis.md` (lines 290–296):** `TaskGroup` HTTP demo omits `raise_for_status()`, so 404/500 responses do not cancel siblings or raise `ExceptionGroup`—they crash later with `KeyError`.
- **`src/14-http-clients-and-apis.md` (lines 348, 581):** Manual retry loop sleeps `float(after)` uncapped on `Retry-After` (hostile server can stall for hours); `str.isdigit()` also matches non-ASCII digits like `"²"` where `float("²")` raises `ValueError`.
- **`src/14-http-clients-and-apis.md` (lines 430–460):** Synchronous `TokenBucket` has no `threading.Lock` (unsafe across threads with a shared `httpx.Client`) and loops forever if `capacity < 1`.
- **`src/16-testing-in-depth.md` (lines 366–374):** `no_network` autouse fixture patches only `httpx.HTTPTransport.handle_request`; `httpx.AsyncClient` (`AsyncHTTPTransport.handle_async_request`) silently bypasses it.
- **`src/17-fastapi-foundations.md` (lines 65 vs 118):** `fastapi[standard]` installs `httpx2`, not `httpx`, yet line 118 runs `import httpx` without showing `uv add httpx`.
- **`src/17-fastapi-foundations.md` (line 212):** Mutable default `tag: Annotated[list[str], Query()] = []` in endpoint signature fails ruff `B006` and contradicts line 334.
- **`src/17-fastapi-foundations.md` (lines 746–750, 832–839, 868):** `PATCH` with `{"title": null}` permanently sets `bookmark.title = None` in `_db` and crashes with HTTP 500 `ResponseValidationError`. Line 868 misleadingly says a DB `NOT NULL` constraint closes this (it would turn into a 500 `IntegrityError`, and Ch. 17 doesn't implement `PATCH`).
- **`src/18-databases.md` (line 852):** Uses `server_default=false()` without noting that `false` must be imported from `sqlalchemy`.
- **`src/18-databases.md` (lines 958–979):** `get_tags` + `create_bookmark` has a race condition on concurrent new tags (`IntegrityError` misreported as `409 "Bookmark exists"`), runs an unnecessary query on empty `names`, and omits `await session.rollback()`.
- **`src/19-dependencies-auth-and-errors.md` (line 399):** `int(claims["sub"])` is outside `try ... except jwt.InvalidTokenError:`, so a non-numeric `sub` returns HTTP 500 instead of 401.
- **`src/19-dependencies-auth-and-errors.md` (lines 441–466, 482):** Case-sensitive email comparison (`EmailStr` only lowercases the domain, allowing `Ada@example.com` and `ada@example.com` duplicates); `register` returns `409 "Email taken"`, enabling email enumeration despite `login` protecting against it.
- **`src/19-dependencies-auth-and-errors.md` (lines 803–805):** Pure ASGI middleware mutates `message["headers"].append(...)` directly, violating the ASGI spec (`headers` is optional and may be any iterable of pairs); use Starlette's `MutableHeaders`.
- **`src/19-dependencies-auth-and-errors.md` (lines 626, 631, 636) & `src/21-production-packaging-deployment-and-performance.md` (line 269):** `assert` used for type narrowing triggers ruff `S101` when enabling the `S` rules recommended in Ch. 20.
- **`src/19-dependencies-auth-and-errors.md` (minor continuity):** `Conflict` defined on line 609 is unused in `register` (line 449); `allow_methods` (line 753) drops Ch. 16's `PATCH`; demo script (lines 919–926) omits `await engine.dispose()` after `asyncio.run(reset())`.
- **`src/20-background-work-websockets-and-testing-the-api.md` (lines 248–257):** `lifespan` lacks `try ... finally` around `checker.stop()` / `engine.dispose()`, and enables `follow_redirects=True` on user URLs without warning about Ch. 20's SSRF fix.
- **`src/20-background-work-websockets-and-testing-the-api.md` (lines 350–351):** `self.http.get(url)` on HTTP 405 fallback buffers the entire response body into RAM (OOM/DoS risk); use `self.http.stream("GET", url)`.
- **`src/20-background-work-websockets-and-testing-the-api.md` (lines 512, 516):** `live_feed` cancels `sender` without awaiting it, and `receive_text()` crashes with `KeyError: 'text'` on binary WebSocket frames.
- **`src/20-background-work-websockets-and-testing-the-api.md` (lines 999–1013, 326):** `log_requests` never logs HTTP 500s or adds `X-Request-ID` to them (exceptions escape to `ServerErrorMiddleware`), and neither `log_requests` nor `LinkChecker.work` resets the `request_id` `ContextVar` via `reset(token)`.
- **`src/20-background-work-websockets-and-testing-the-api.md` (lines 533–544):** `stream_user_id` omits `headers={"WWW-Authenticate": "Bearer"}` on 401 and references `user_id_from_token` without showing its definition.
- **`src/21-production-packaging-deployment-and-performance.md` (line 1064):** `check_public_url` calls blocking `socket.getaddrinfo()`, which freezes the event loop if called directly from the async `LinkChecker`; use `await asyncio.get_running_loop().getaddrinfo(...)` (or `to_thread`). Also `parts.port or 80` (line 1065) should default to `443` for `https`.
- **`src/21-production-packaging-deployment-and-performance.md` (line 1132):** `ci.yml` runs `pg_isready -U app` against `POSTGRES_DB: app_test` without `-d app_test`, logging `FATAL: database "app" does not exist` on every health check poll.
- **`src/21-production-packaging-deployment-and-performance.md` (lines 274–292):** Second Uvicorn demo omits `--root-path /api`, making output change from `/api/whoami` to `/whoami` without explanation—looks as if `--forwarded-allow-ips` stripped `/api`.

---

## Example Projects & Backmatter Bugs

### Project 1: `tidy` (`src/22-example-projects.md`)
- **Lines 135–137, 215–217:** `parse_rule` allows `target = ""` or `"."` (causing `plan_moves` to self-rename `logo.png -> logo-1.png` on every `apply`), Windows drive-relative paths (`C:foo`), and symlinks escaping `folder`. Reject empty/`.`/`path.drive` targets and verify `(folder / rule.target).resolve().is_relative_to(folder.resolve())`.
- **Lines 138–140:** `tuple(str(p).lower() for p in patterns)` silently coerces non-string TOML items (e.g. `123` → `"123"`) instead of raising `TidyError`.
- **Lines 190–198:** `unique_path` turns `archive.tar.gz` into `archive.tar-1.gz` instead of `archive-1.tar.gz`.
- **Lines 221–228, 232–254, 296–303:** `reporting_errors()` catches only `TidyError`; `OSError` from permissions, missing files, or broken symlinks leaks a raw traceback.
- **Lines 320–322:** Internal helper `run()` annotates `folder: Folder` (Typer `Annotated[...]`) while annotating `config: Path | None`.

### Project 2: `spend` (`src/22-example-projects.md`)
- **Lines 1340–1354:** t-string `render()` XSS bug on `list[str]` and ignored `part.conversion` (see Critical #3).
- **Lines 1465–1490:** `args.html.write_text(...)` sits outside `try ... except OSError:`; running the project's own crontab example (`--html "reports/$(date +%F).html"`) when `reports/` doesn't exist crashes with an unhandled `FileNotFoundError`.
- **Lines 1085–1089:** `Decimal(get("amount"))` accepts `"NaN"`, `"sNaN"`, `"Infinity"`, crashing `totals()` / `by_category()` with `InvalidOperation`; enforce `amount.is_finite()`.
- **Lines 1256–1257:** `Rates.fetch()` accepts JSON booleans (`True` → `Decimal(1)`), `NaN`, `Infinity`, `0`, or negative rates.
- **Lines 1094, 1467, 1474:** `args.home` is not uppercased; `--home eur` triggers unnecessary `EUR->eur` API lookups.
- **Lines 930–937:** `summary.load_rules()` doesn't validate TOML shape (a string instead of a list compiles single-character regexes).
- **Lines 1933–1940:** `test_rate_failure_exits_1` omits `--rules` and relies on `rules.toml` in CWD.
- **Line 8 & lines 1486–1487:** Summary table lists `Chapters 1–15` though Ch. 14 (Concurrency) isn't used; `[::-1][:5]` reverses tie order (use `reverse=True`) and can include negative refunds under "Largest transactions".

### Project 3: Bookmarks API & Companion `demo_api.py` (`src/22-example-projects.md`)
- **Lines 2005–2034, 2104–2342:** Stale "Making the pieces agree" narrative (see Critical #4).
- **Lines 2412–2431 (`smoke.py`):** Hardcodes `for _ in range(6): json.loads(await ws.recv())` with no timeout (hangs forever on a second run against the same DB), omits `r.raise_for_status()` on `/auth/token`, and doesn't `.rstrip("/")` `API`.
- **Lines 2279–2301 (`tests/conftest.py`):** Doesn't set `BOOKMARKS_ENVIRONMENT="test"`, and `Config("alembic.ini")` relies on CWD.
- **Lines 2575–2579 (`demo_api.py` `/events`):** `batch[-1]` raises `IndexError` (HTTP 500) whenever `cursor >= 10` or `limit <= 0`. Fix: `if batch and batch[-1] < 9 else None`.
- **Lines 2556–2564 (`demo_api.py` `/users`):** Missing `Query(ge=1)` bounds; `page=0` returns `[]` with `has_more: True` (infinite pagination loop), and negative `page` slices from the end.

### Review Question Answers & Final Tests Key
- **Wrong answer letter:** Final Test 5 Q17 (`src/25-final-tests-answer-key.md:423`, see Critical #2).
- **Descriptor `__get__` fixes raise `KeyError` instead of `AttributeError`:** `src/23-answers-to-chapter-review-questions.md` (line 681, Ch. 10 Q15), `src/25-final-tests-answer-key.md` (line 261, Test 3 Q21; line 559, Test 6 Q21). Wrap `obj.__dict__[self.name]` in `try ... except KeyError: raise AttributeError(self.name) from None`.
- **Overly broad guard in `Lazy.__getattr__` fix:** `src/25-final-tests-answer-key.md` (line 262, Test 3 Q22) blocks all single-underscore names (`startswith("_")`); check dunders instead.
- **Untaught material tested in Review Questions:**
  - Ch. 1 Q27 (`src/02-...md:515`): Asks for two reasons for `python -m pytest`; text gives only one (add note that `-m` adds CWD to `sys.path`).
  - Ch. 7 Q14 (`src/08-...md:764-770`): Tests `v.__suppress_context__ == True` after `raise ... from e`; text only mentions `__suppress_context__` for `from None`.
  - Ch. 11 Q25 (`src/12-...md:796`): Tests regex lookahead `(?=px)`, never taught in Ch. 11.
  - Ch. 19 Q20 (`src/20-...md:1192`): Tests that `ServerSentEvent(data="hi")` JSON-encodes plain strings with quotes; not explained in Ch. 19 (line 563 only mentions dicts/models).
- **Minor answer-key issues:** `src/23-...md:907-912` (Ch. 13 Q23 `retry_after_seconds` needs `.strip()`), `:1331` (Ch. 19 Q14 clarify HTTP 403 on wire vs WS 1008 before `accept()`), `:803` (Ch. 12 Q1 `sys.argv[1:]`); `src/08-...md:726` (Ch. 7 Q7 wording implies both `except` clauses run); `src/03-...md:538` (Ch. 2 Q23 "print" vs "evaluate to").
- **Mixed line endings:** `src/25-final-tests-answer-key.md` mixes CRLF (Tests 1–3, 5) and LF (Tests 4, 6).
- **MCQ answer-letter skew:** Across the 72 standalone MCQs (Q1–Q12): `a`: 10 (13.9%), **`b`: 38 (52.8%)**, `c`: 20 (27.8%), **`d`: 4 (5.6%)**. Test 3 has 10/12 `b`.

---

## Cross-Reference Errors

| File & Line | Written Reference | Actual Location |
|---|---|---|
| `src/03-values-types-and-expressions.md:488` | Ch. 3 covers `match` on lists, dicts, and *objects* | Ch. 3 covers lists/dicts; custom class patterns are in **Ch. 6** (`04-collections.md:636`) |
| `src/08-errors-and-context-managers.md:72` | `BaseExceptionGroup, covered below` | Dangling reference—never mentioned again in Ch. 7 |
| `src/12-files-and-data-formats.md:432` | `watchfiles` / Uvicorn `--reload` (Chapter 20) | **Chapter 16** (`17-fastapi-foundations.md:94, 103`) |
| `src/13-command-line-tools.md:3` | "Part II starts with..." | Part II starts with **Chapter 11** (Ch. 12 is second) |
| `src/13-command-line-tools.md:648` | Ch. 14 uses `asyncio.create_subprocess_exec` | Ch. 14 (`15-concurrency.md`) never mentions it |
| `src/14-http-clients-and-apis.md:67` | Shared client via FastAPI dependency (Chapter 18) | `lifespan` + `scope="lifespan"` is in **Chapter 19** (cite Chapters 18 and 19) |
| `src/19-dependencies-auth-and-errors.md:758` | Ch. 20 adds `X-Request-ID` to structured logging | **Chapter 19** (`20-background-work-websockets-and-testing-the-api.md:960-1025`) |
| `src/21-production-packaging-deployment-and-performance.md:255, 925` | Free-threaded parallelism (Chapter 1) | Introduced in Ch. 1, covered in depth in **Chapter 14** |
| `src/22-example-projects.md:22, 618` | `CliRunner (Chapter 15)` | **Chapter 12** (`13-command-line-tools.md`) |
| `src/25-final-tests-answer-key.md:369` | Test 4 Q29 cites `(Ch. 13, Ch. 15)` | Also uses Typer `CliRunner` from **Ch. 12** |

---

## Suggestions for Improvement

1. **Add automated post-build checks to `build.py`:** Parse every `.xhtml`, `.opf`, and `.xml` inside the built EPUB with `xml.etree.ElementTree.fromstring` (catches raw tags like `<lambda>` immediately), warn on code/output lines over `CODE_WIDTH` (62 chars), and check Q&A count parity.
2. **Standardize REPL code fences:** `src/02` and `src/06` tag exception-raising REPL sessions as ```` ```text ````, while `src/03`–`src/05` tag identical sessions as ```` ```python ```` (contradicting `01-preface.md:32`).
3. **Add high-value JS/TS traps & missing caveats:**
   - Python having no optional chaining (`?.`) operator (`src/03`).
   - Raw strings cannot end with an odd number of backslashes right where Windows paths are recommended (`src/03:206`).
   - Format mini-language grammar omitting `grouping` (`_` / `,`) and `[z]` (`src/03:314`); `render_html` ignoring `conversion`/`format_spec` (`src/03:352`).
   - `functools.lru_cache` caveats: `typed=False` merging `1`/`1.0`/`True`, and caching `self` on instance methods leaking memory (`src/05:620`).
   - `zip(*pairs)` failing on empty input (`src/06:155`); `parse_ints` eager-validation example rejecting non-`list` iterables (`src/06:628`).
   - `object.__setattr__` for derived fields inside frozen dataclass `__post_init__` (`src/07:482`); `auto()` generating powers of two in `Flag` (`src/07:594`).
   - `except ... as err` unconditionally deleting an existing local `err` (`src/08:196`); `lazy import` disallowed in `class` bodies (`src/09:347`).
   - PEP 706: `tarfile` `filter="data"` is now default in 3.14+ (`src/12:364`); regex error text mismatch `?<y` vs `(?<name>...)` (`src/12:586`).
   - `httpx` `base_url` joining vs JS `new URL` leading-slash drop (`src/14:73`); `AsyncClient` requiring `async def` event hooks and `async_auth_flow` (`src/14:210, 259`).
   - Two-thread lock-ordering deadlocks and `asyncio.shield` caller cancellation caveat (`src/15:114, 500`).
   - `openapi_url=None` vs `docs_url=None` (`src/17:960`); DB `ON DELETE CASCADE` vs ORM cascades (`src/18:138`); `conftest.py` single-connection concurrency caveat (`src/20:652`); `FORWARDED_ALLOW_IPS: "*"` Docker bridge IP explanation and `alembic check` in CI (`src/21:294, 1110`).
4. **Rebalance MCQ option letters** (especially Test 3) so `a`–`d` are evenly distributed (~25% each).
5. **Consider an interactive quiz page** reusing the pattern in `books/sveltekit-interview-prep/quiz/`.
