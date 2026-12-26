# Remediation Plan: Both Python Books Audit

Status: **Done, December 2026.** Phases 1 to 6 are applied, and a review of phases 1 to 5 repaired the defects those edits had added.

Left out on purpose:

- Phase 6: answer padding, the overview table, and changes to the projects that fix no fault (vectors reused between starts in `pgstore.py`, `AsyncAnthropic` in `app.py`, the price note in `Price`).
- The rule that every chapter of Book 2 needs a *Coming from JS/TS* note. It has one only where a JavaScript habit misleads.

Date: December 2026

## Context & References

This plan addresses the verified findings documented in the two committed audit reports (commit `fec670c`):

- `books/python-in-depth/AUDIT.md` (*Python 3.15 in Depth*, 25 source files, ~178,020 words)
- `books/python-ai-ml-in-depth/AUDIT.md` (*Python for AI and ML in Depth*, 25 source files, ~69,951 words)

Related build and configuration files:

- `build.py` (Pandoc-based EPUB3 builder, `CODE_WIDTH = 62`)
- `books/python-in-depth/meta.yaml`
- `books/python-ai-ml-in-depth/meta.yaml`
- `books/python-ai-ml-in-depth/PLAN.md`

---

## Global Guardrails & Decisions

- **Git on Windows:** Prefix git commands with `git -c safe.directory=D:/my/books/compiled-books`.
- **Pre-existing dirty file:** Never stage, edit, or revert `books/python-in-depth/PLAN.md` (it has an unrelated unstaged modification from before this session).
- **No live paid API calls or GPU retraining:** Preserve existing measured RTX 3060 timings/metrics and real quoted Claude outputs; do not call the Claude API.
- **No binary figure PNGs:** Follow repository convention (none of the 7 books embed inline figures; `cover.png` only). Do not commit binary PNGs.
- **Line width discipline:** Keep all code and output lines `<= 61` characters (`build.py` hard-wraps at 62).
- **Stable question numbering:** Do not insert or delete Review Questions mid-list; keep Q&A counts aligned 1-to-1.
- **Local milestone commits only:** One logical commit per phase (6 commits total). Do **not** push automatically (`<= 10` unpushed commits and no push requested).

---

## Phase 1: Build Quality Gates (`build.py`) & EPUB Language Metadata

1. **Update `build.py`:**
   - Import `xml.etree.ElementTree as ET`.
   - Add `validate_epub(epub)` called at the end of `build(book)` after `wrap_code(out)`:
     - Open `epub` with `zipfile.ZipFile` and parse every member ending with `.xhtml`, `.opf`, `.ncx`, or `.xml` using `ET.fromstring(z.read(name))`.
     - If any file raises `ET.ParseError`, print a clear error naming the book, zip member, and parse error, and return `False` from `build(book)` so invalid EPUB3 XML fails the build.
   - Add `check_sources(book, files)` called in `build(book)` (prints non-fatal warnings so unrelated books don't break unexpectedly, while surfacing every issue):
     - Track opening fence character and length (`^(\s*)(`{3,}|~{3,})`) so 4-backtick fences containing 3-backtick blocks parse cleanly.
     - Warn if any line inside a fenced code block exceeds `CODE_WIDTH` (62 chars) after stripping the fence's leading indent.
     - Warn if any HTML comment `<!-- file: <name> -->` appears without `<name>` visibly mentioned within 5 lines before or 3 lines after.
     - Warn if any chapter's `## Review Questions` numbered item count differs from the corresponding `## Chapter N` section in `23-answers-to-chapter-review-questions.md` (when both exist).
2. **Update `meta.yaml` for both Python books:**
   - `books/python-in-depth/meta.yaml`: change `lang: en-US` to `lang: en-GB`.
   - `books/python-ai-ml-in-depth/meta.yaml`: change `lang: en-US` to `lang: en-GB`.
3. **Verify & Commit 1:**
   - Run `python -m py_compile build.py`.
   - Stage only `build.py`, `books/python-in-depth/meta.yaml`, `books/python-ai-ml-in-depth/meta.yaml`.
   - Commit message: `Add EPUB XML validation and lint checks to build.py; set Python books to en-GB`.

---

## Phase 2: Book 1 (*Python 3.15 in Depth*) — Chapters 1–15 (`src/02`–`src/16`)

Read each file's relevant lines before editing and apply all verified fixes from `books/python-in-depth/AUDIT.md`:

1. **`books/python-in-depth/src/02-the-python-mental-model-and-a-modern-setup.md` (Ch. 1):**
   - Lines 24–43: Fix `dis.dis(add_tax)` bytecode line numbers (`2`/`3` -> `3`/`4`, or remove the blank line so source matches `2`/`3`; verify with `python -c`).
   - Line 291: Distinguish PyREPL (3.13) from live syntax highlighting (**3.14**).
   - Line 301: Clarify REPL `_` holds the last **non-`None` expression result** (not output of `print()`).
   - Line 336: Update `multiprocessing` note—since 3.14, Linux defaults to `forkserver`, so `if __name__ == "__main__":` is required on all major platforms by default.
   - Line 338: Add the second reason for `python -m pytest` (`-m` puts the current working directory on `sys.path`), making Review Q27 self-contained.
   - Line 340: Fix ESM comparison—both ESM and Python modules are singletons sharing module state; the real difference is encapsulation (private unexported bindings / read-only live exports in ESM vs public mutable attributes on Python module objects).
   - Lines 344–348 & 516 (Q28): Fix tooling mapping—two tools (`ruff` and `pyright`) replace ESLint, Prettier, and `tsc`, while `pytest` replaces Vitest/Jest; align Q28 wording and `src/23-answers-to-chapter-review-questions.md` Ch. 1 Q28 answer if needed.
   - Line 460: Fix `ruff format --check` output from `3 files` to `2 files`.
   - Normalize exception-raising REPL fences in Ch. 1 from `text` to `python`.

2. **`books/python-in-depth/src/03-values-types-and-expressions.md` (Ch. 2):**
   - Line 41: Clarify `int()` parses whole-number representations (no decimal point or exponent), not strictly "integer literals".
   - Lines 106–114 & 186–190: Wrap/shorten the 65–70 char lines to `<= 61` chars without altering meaning.
   - Line 128: Rephrase "Both are singletons" -> "`True`, `False` and `None` are all singletons".
   - Line 206: Add a 1-sentence warning that raw strings cannot end with an odd number of backslashes (pointing to `pathlib.Path`), and note Python has no optional chaining (`?.`) operator in the JS/TS comparison.
   - Line 314: Update format mini-language grammar to show `[grouping]` (`_` or `,`) and `[z]`.
   - Lines 352–360: Add a 1-sentence note that production t-string renderers also honour `item.conversion` and `item.format_spec`.
   - Line 488: Fix `match` forward ref—Chapter 3 covers lists and dicts; Chapter 6 covers class patterns for your own classes.
   - Line 538 (Q23): Change "What does `f"{x * 2 = }"` print" -> "evaluate to".

3. **`books/python-in-depth/src/04-collections.md` (Ch. 3):**
   - Line 34: Rename `letters = [0, 1, 2, 3, 4]` to `nums`.
   - Line 133: Note `dict.update` also accepts keyword arguments unlike `|=`.
   - Line 145: Qualify that `d.items()` set operations require hashable values.
   - Line 378: Qualify `deepcopy` limits (open files, locks, sockets, generators raise `TypeError`; modules/functions/classes are returned unchanged).
   - Line 494: Clarify that both `+` and `-` on `Counter` drop zero and negative counts.
   - Line 575: Add `case _:` fallback (or brief pyright exhaustiveness note) in `run(command: str) -> str`.
   - Lines 670–676 (Q4): Wrap `t[1] += [3]` in `try: ... except TypeError as e: print(type(e).__name__)` (or reword clearly so `print(t)` is reachable and update `src/23-...md` Ch. 3 Q4 to match).

4. **`books/python-in-depth/src/05-functions.md` (Ch. 4):**
   - Line 176: Rename parameter `f=6` (or function `f`) so the parameter doesn't shadow the function name.
   - Line 407: Fix class-body comprehension scope explanation—neither `self.` nor the class name is usable inside a class-body comprehension, while the outermost iterable *can* see class-body names directly.
   - Lines 620–631: Add brief `functools.cache`/`lru_cache` caveats (`typed=False` conflating `1`/`1.0`/`True`, and decorating instance methods caching `self` and leaking memory).

5. **`books/python-in-depth/src/06-iterators-and-generators.md` (Ch. 5):**
   - Line 13: Add parenthetical noting the legacy `__getitem__` fallback of `iter(obj)`.
   - Line 79: Show `from collections import abc` before `abc.Iterable`/`abc.Iterator`.
   - Line 155: Add 1-line warning that `zip(*pairs)` raises `ValueError` on empty input.
   - Line 376: Rename unused `ts` to `_ts` (passes ruff `F841`) and guard or note non-numeric fields.
   - Lines 628–636: Replace the `isinstance(lines, list)` eager-validation example with a parameter-validation example (e.g., `if size <= 0: raise ValueError(...)` in a chunking generator) that doesn't break duck typing.
   - Normalize exception-raising REPL fences in Ch. 5 from `text` to `python`.

6. **`books/python-in-depth/src/07-classes-and-the-data-model.md` (Ch. 6):**
   - Line 53: Add parenthetical that `__init__` is skipped if `__new__` doesn't return an instance of the class.
   - Lines 97–99: Change "always goes to the instance's `__dict__`" to "normally goes..." and note data descriptors intercept writes and `__slots__` removes `__dict__`.
   - Line 107: Use `type(a).__add__(a, b)` and `type(x).__getitem__(x, k)` (consistent with line 109).
   - Line 156: Reword `__hash__ = None` subclass sentence to clarify `HPoint` is hashable because it explicitly defines `__hash__` (overriding inherited `None`).
   - Lines 456–494: Add 1 sentence noting `object.__setattr__(self, ...)` is required for derived fields in `__post_init__` of a `frozen=True` dataclass.
   - Line 557: Clarify `@staticmethod` prevents binding on **instance** access (class access doesn't bind plain functions in Python 3).
   - Line 594: Add "and powers of two in `Flag`" to the `auto()` description.

7. **`books/python-in-depth/src/08-errors-and-context-managers.md` (Ch. 7):**
   - Line 72 & lines 353–410: Fulfill `(and BaseExceptionGroup, covered below)` with a concise 2-sentence explanation of `BaseExceptionGroup` vs `ExceptionGroup` in `## Exception groups and except*`.
   - Line 196: Add 1-sentence warning that `except ... as err` unconditionally deletes `err` afterward even if a local `err` existed before `try`.
   - Lines 318–335: Explicitly state that `raise ... from err` sets `__suppress_context__ = True` (just like `from None`), so Review Q14 (lines 764–770) is properly taught.
   - Line 406: Clarify `break`/`continue` are disallowed only when jumping *out* of an `except*` block.
   - Line 726 (Q7): Reword "in which order do the clauses run?" to "which clause runs, and why does the other not run?".

8. **`books/python-in-depth/src/09-modules-packages-and-project-layout.md` (Ch. 8):**
   - Line 113: Clarify `sys.meta_path` finders implement `find_spec()` and return a `ModuleSpec` containing a loader.
   - Line 347: Add that `class` bodies also reject `lazy import` (`SyntaxError`), while top-level `if` blocks allow it.
   - Line 476: Add `(Node 24+/Deno/Bun)` note next to `import.meta.main`.

9. **`books/python-in-depth/src/10-type-hints-in-depth.md` (Ch. 9):**
   - Line 316: Add mutability (`.clear()`, deleting required keys) alongside extra keys as why `TypedDict` is not a `dict[str, int]` (even with `closed=True`).
   - Line 352: Clarify `collections.abc` classes are runtime `ABCMeta` ABCs treated structurally via `__subclasshook__`/typeshed, alongside true `typing.Protocol` classes like `SupportsInt`/`SupportsAbs`.
   - Line 480: Fix invariance example from `b: Box[int] = Box("x")` to `b: Box[float] = Box(1)` (or `Box[object] = Box("x")`).

10. **`books/python-in-depth/src/11-decorators-descriptors-and-metaprogramming.md` (Ch. 10):**
    - Line 227: Fix the invalid `ParamSpec` decorator-factory typing recipe—put `[**P, R]` on the outer factory or explain the polymorphic `Protocol` with generic `def __call__[**P, R](...)` so `P` and `R` stay in scope.
    - Line 365: Redact raw memory address `<function K.util at 0x000001F1117485C0>` to `0x...`.
    - Lines 529, 543: Optional idiomatic note for keyword-only `fmt` in `__init_subclass__`.

11. **`books/python-in-depth/src/12-files-and-data-formats.md` (Ch. 11):**
    - Lines 162–169, 685–692: Add `f.flush(); os.fsync(f.fileno())`, warn about `NamedTemporaryFile`'s `0o600` mode (and `os.chmod` when sharing files), and clean up `.tmp` if `replace()` fails too.
    - Line 251: Add parenthetical noting CPython's 4,300-digit `sys.set_int_max_str_digits` DoS limit.
    - Line 364: Update `tarfile` note—since Python 3.14 (PEP 706), `filter="data"` is the default.
    - Lines 382, 391, 774: Replace unclosed `open(...).read()` with `Path(...).read_text(encoding="utf-8")`.
    - Line 432: Fix cross-ref `Chapter 20` -> `Chapter 16` for Uvicorn `--reload` / `watchfiles`.
    - Line 544: Fix direct contradiction with line 504—specify subtracting aware datetimes in UTC (or different zones) gives true elapsed time; in the same `ZoneInfo` zone, convert both to UTC first.
    - Line 586: Fix regex error mismatch (`(?<name>...)` vs `unknown extension ?<y` -> `?<n`).
    - Lines 668–675: Guard against `None` values from short CSV rows in `summarise()` (or catch `TypeError` alongside `(InvalidOperation, ValueError)`).
    - Add a 2-sentence explanation of regex lookahead `(?=...)` in the regex section so Review Q25 (line 796) is taught in the chapter.

12. **`books/python-in-depth/src/13-command-line-tools.md` (Ch. 12):**
    - Line 3: Fix "Part II starts with..." -> "Part II continues with..." (Part II starts with Chapter 11).
    - Line 96: Fix `BrokenPipeError` recipe to redirect stdout's fd to `os.devnull` (`devnull = os.open(os.devnull, os.O_WRONLY); os.dup2(devnull, sys.stdout.fileno())`) so shutdown flushing stays silent.
    - Line 98: Change "is `cp1252`" -> "uses the active Windows ANSI code page (such as `cp1252`)".
    - Line 115: Fix `textstat.py` `read_text` to join files with `"\n".join(...)` so boundary words don't merge.
    - Line 282: Inline the 4-line `read_text` helper in `textstat_typer.py` (or note it explicitly) so the PEP 723 single-file script is standalone.
    - Line 648: Keep aligned with Ch. 14 by adding a short `asyncio.create_subprocess_exec` note in Ch. 14.
    - Lines 709, 864: Fix `pydantic-settings` error formatting from `err['loc'][0]` to `".".join(map(str, err["loc"])) or "config"`.
    - Line 793: Use an explicit path (e.g., `%USERPROFILE%\.local\bin\uv.exe`) in `run-logsweep.cmd`, matching line 751.
    - Lines 944–953: Clear `LOGSWEEP_ROOT` (and `LOGSWEEP_*`) with `monkeypatch.delenv(..., raising=False)` in `test_clean_deletes_only_old_files`.

13. **`books/python-in-depth/src/14-http-clients-and-apis.md` (Ch. 13):**
    - Line 67: Cite `Chapters 18 and 19` for shared client lifespan + dependency injection.
    - Lines 73–80: Add short JS/TS note contrasting `httpx` `base_url` joining with JS `new URL` leading-slash drop.
    - Lines 210–226, 259: Note `AsyncClient` requires `async def` event hooks (`await response.aread()`) and `async_auth_flow` with a lock for concurrent 401 refreshes.
    - Lines 290–296: Add a helper calling `r = await c.get(...); r.raise_for_status(); return r` inside `TaskGroup` so 404/500 actually cancels siblings and raises `ExceptionGroup`.
    - Lines 348, 581: Cap `Retry-After` sleep (`min(float(after), cap)`) and check `after.isascii() and after.isdigit()`.
    - Lines 430–460: Note sync `TokenBucket` needs a `threading.Lock` if shared across threads and requires `capacity >= 1`.

14. **`books/python-in-depth/src/15-concurrency.md` (Ch. 14):**
    - **CRITICAL — Line 303:** Wrap `"Can't pickle <function <lambda> ...>: it's not found as __main__.<lambda>"` in backticks so `EPUB/text/ch015.xhtml` is valid XML.
    - Line 69: Change "when the main thread ends" -> "when no non-daemon threads remain".
    - Lines 114–134: Add a short note on two-thread lock-ordering deadlocks.
    - Line 500: Add 1-line `asyncio.shield` caveat (caller still receives `CancelledError` while the shielded task continues).
    - Add a concise 5-line `asyncio.create_subprocess_exec` subsection/note (fulfilling `13-command-line-tools.md:648`).
    - Line 648: Remove unused `import sys;` from `interp.exec(...)`.

15. **`books/python-in-depth/src/16-testing-in-depth.md` (Ch. 15):**
    - Lines 366–374: Also patch `httpx.AsyncHTTPTransport.handle_async_request` in `no_network` (with an `async def` refuser) and clarify it blocks `httpx`.
    - Line 825: Add brief note guarding `not value.is_finite() or value < 0` for `Infinity`/`NaN`.
    - Line 1066: Rename strategy `items` (line 1057) to `item_strategy` so it isn't shadowed by the test parameter `items`.

16. **Verify & Commit 2:**
    - Run `python build.py python-in-depth` — must exit 0 with **zero XML parse errors**.
    - Stage only modified files under `books/python-in-depth/src/02*`–`16*` (and `23*` if Q4/Q28 updated).
    - Commit message: `Book 1 (Ch. 1-15): fix EPUB XML error, technical/code bugs, and cross-refs`.

---

## Phase 3: Book 1 (*Python 3.15 in Depth*) — Chapters 16–20 & Backmatter (`src/17`–`src/25`)

1. **`books/python-in-depth/src/17-fastapi-foundations.md` (Ch. 16):**
   - Lines 65/118: Add `uv add httpx` note before `import httpx`.
   - Line 212: Fix mutable default `tag: Annotated[list[str], Query()] = []` -> `default_factory=list` (or `list[str] | None = None`).
   - Lines 520, 543: Qualify `frozen=True` hashability ("when all field values are hashable").
   - Lines 746–750, 832–868: Fix `PATCH` `{"title": null}` 500 corruption (reject explicit `None` on non-nullable fields via validator or `exclude_none`, removing the misleading Ch. 17 claim on line 868).
   - Line 960: Clarify `docs_url=None, redoc_url=None` still leaves `/openapi.json` exposed whereas `openapi_url=None` disables all three.

2. **`books/python-in-depth/src/18-databases.md` (Ch. 17):**
   - Lines 138–144: Contrast ORM cascades with database `ondelete="CASCADE"`.
   - Line 194: Clarify SQLAlchemy's `__init_subclass__` inspects PEP 649 annotations at class creation and defers target resolution to `configure_mappers()`.
   - Line 852: Note `from sqlalchemy import false`.
   - Lines 958–979: Short-circuit `if not names: return []` in `get_tags`, call `await session.rollback()` in `except IntegrityError:`, and note concurrent tag-creation collisions.

3. **`books/python-in-depth/src/19-dependencies-auth-and-errors.md` (Ch. 18):**
   - Line 399: Move `int(claims["sub"])` inside `try ... except (jwt.InvalidTokenError, ValueError):` so non-numeric `sub` returns 401 instead of 500.
   - Lines 441–466, 482: Normalize emails with `.lower()` on register and login; add 1-sentence note on `register`'s `409` email-enumeration tradeoff.
   - Lines 626, 631, 636: Replace `assert isinstance(...)` with explicit checks (or note ruff `S101`), and align `register` (`Conflict`) / `allow_methods` (`PATCH`) / demo `engine.dispose()`.
   - Line 758: Fix cross-ref `Chapter 20` -> `Chapter 19` for `X-Request-ID` structured logging.
   - Line 790: Clarify `CORSMiddleware` adds headers to **handled** errors (4xx), not unhandled 500s from `ServerErrorMiddleware`.
   - Lines 803–805: Use Starlette's `MutableHeaders(scope=message)` in `SecurityHeaders` instead of mutating `message["headers"].append(...)`.

4. **`books/python-in-depth/src/20-background-work-websockets-and-testing-the-api.md` (Ch. 19):**
   - Lines 248–257: Wrap `yield` in `try ... finally` so `await engine.dispose()` always runs; add forward pointer to Ch. 20's SSRF protection.
   - Lines 350–351: Change `await self.http.get(url)` to `async with self.http.stream("GET", url) as response:` on 405 fallback.
   - Lines 512, 516: Use `msg = await websocket.receive()` (handle binary frames) and await cancelled `sender` task (`with contextlib.suppress(asyncio.CancelledError): await sender`).
   - Lines 533–544: Add `headers={"WWW-Authenticate": "Bearer"}` to `stream_user_id` 401 and note `user_id_from_token`.
   - Lines 563–595: Explicitly explain that `ServerSentEvent(data="hi")` JSON-encodes plain strings with quotes (unlike `raw_data="hi"`), matching Review Q20 (line 1192); mention graceful shutdown `asyncio.Event`.
   - Lines 652–704: Explain single-connection `asyncpg` concurrency restriction in `conftest.py` (`workers=1`).
   - Lines 999–1013 & 326: Reset `request_id` via `token = request_id.set(...)` / `request_id.reset(token)` in `finally`, and wrap `call_next` in `try ... except` so unhandled 500s are still logged with status 500.

5. **`books/python-in-depth/src/21-production-packaging-deployment-and-performance.md` (Ch. 20):**
   - Line 105: Fix `.pyc` explanation (`python:3.15-slim` ships stdlib `.pyc` files; `uv` skips compiling installed packages by default, and `/app` is root-owned under `USER app`).
   - Lines 255, 925: Cite `(Chapters 1 and 14)` for free-threaded parallelism.
   - Line 269: Replace `assert request.client` (or note ruff `S101`).
   - Lines 274–294: Clarify the second Uvicorn run omits `--root-path /api`, and explain why `FORWARDED_ALLOW_IPS: "*"` is needed for Docker's bridge IP.
   - Lines 1056–1077: Note/use `await asyncio.get_running_loop().getaddrinfo(...)` for async callers like `LinkChecker` and default port to `443 if parts.scheme == "https" else 80`.
   - Line 1132: Change `pg_isready -U app` to `pg_isready -U app -d app_test` in `ci.yml`, and mention adding an `alembic check` step.

6. **`books/python-in-depth/src/22-example-projects.md`:**
   - **Project 1 (`tidy`):** Fix `CliRunner (Chapter 15)` -> `Chapter 12` (lines 22, 618); harden `parse_rule` (reject empty/`.`/`path.drive` targets, validate `isinstance(p, str)`, verify resolved containment in `plan_moves`); fix `unique_path` multi-suffix handling (`archive.tar.gz` -> `archive-1.tar.gz`); catch `OSError` in `reporting_errors`; clean `run()` annotation (`folder: Path`).
   - **Project 2 (`spend`):** Fix line 8 summary table (`Chapters 1–13, 15`); fix `render()` XSS bug (`isinstance(item, Template)` and handle `part.conversion`); move `args.html.write_text(...)` inside `try ... except OSError:`; enforce `amount.is_finite()` in `parse_row`; validate non-bool positive finite rates in `Rates.fetch()`; uppercase `args.home`; validate list-of-strings shape in `summary.load_rules()`; pass `--rules` in `test_rate_failure_exits_1`; use `reverse=True` and filter positive transactions (or note) for largest transactions.
   - **Project 3 (Bookmarks API) & `demo_api.py`:** Rewrite lines 2005–2034 and 2104–2342 so they accurately describe only what changed in Project 3 rather than contradicting Chapters 19–20; harden `smoke.py` (`asyncio.wait_for`, dynamic expected event count, `raise_for_status()`, `.rstrip("/")`); set `BOOKMARKS_ENVIRONMENT="test"` in `tests/conftest.py`; fix `demo_api.py` `/events` (`if batch and batch[-1] < 9 else None`) and `/users` (`Query(ge=1)`).

7. **`books/python-in-depth/src/23-answers-to-chapter-review-questions.md`, `src/24-final-tests.md`, `src/25-final-tests-answer-key.md`:**
   - **CRITICAL:** Fix Test 5 Q17 in `src/25-final-tests-answer-key.md:423`: `17. **b.**` -> `17. **c.**`.
   - Fix descriptor `__get__` `KeyError` -> `AttributeError` in `23:681` (Ch. 10 Q15), `25:261` (Test 3 Q21), and `25:559` (Test 6 Q21).
   - Fix `Lazy.__getattr__` guard in `25:262` (Test 3 Q22) to check dunders instead of `startswith("_")`.
   - Add `Ch. 12` to Test 4 Q29 (`25:369`).
   - Fix minor notes in `23`: Ch. 12 Q1 (`sys.argv[1:]`), Ch. 13 Q23 (`value = value.strip()`), Ch. 19 Q14 (clarify HTTP 403 on wire vs WS 1008 before `accept()`).
   - Normalize `src/25-final-tests-answer-key.md` line endings to LF.
   - **Rebalance MCQ answer letters** across Tests 1–6 (currently `a:10, b:38, c:20, d:4`, Test 3 has 10/12 `b`) by swapping options in `24` and updating letters in `25` so each of `a`/`b`/`c`/`d` is ~16–20 (~22–28%) and no test has more than 5 of the same letter.

8. **Verify & Commit 3:**
   - Run `python build.py python-in-depth` — exit 0, zero XML errors, zero warnings.
   - Verify all 34 runnable pure-Python Final Test code-reading snippets match `25`, Q&A counts match 1-to-1, MCQ distribution is balanced, and prose British spelling is normalized (no stray prose `authorization` outside HTTP headers/code).
   - Stage only modified files under `books/python-in-depth/src/`.
   - Commit message: `Book 1 (Ch. 16-20 & backmatter): fix bugs, Test 5 Q17 key, Project 3 narrative, and rebalance MCQs`.

---

## Phase 4: Book 2 (*Python for AI and ML in Depth*) — Chapters 1–10 (`src/01`–`src/11`)

1. **Reveal all 14 hidden `<!-- file: ... -->` module filenames visibly in prose** before each code block:
   - `02:467` (`first_model.py`), `04:93` (`sales.py`), `05:20` (`penguins.py`), `05:318` (`messy.py`), `05:470` (`cleaning.py`), `07:236` (`titanic.py`), `08:9` (`moons.py`), `09:9` (`fraud.py`), `10:277` (`news.py`), `10:351` (`sales_series.py`), `10:400` (`features.py`), `11:13` (`blobs.py`), `11:231` (`train_model.py`), `11:254` (`service.py`).
2. **`books/python-ai-ml-in-depth/src/01-preface.md`:** Add `scipy`, `skops`, `fastapi`, and `pydantic` to the library versions table.
3. **`books/python-ai-ml-in-depth/src/02-the-ml-mental-model-and-an-ai-workstation.md` (Ch. 1):**
   - Lines 155–174: Add `skops`, `pydantic`, `fastapi[standard]`, and `httpx` to `uv add`; place `default-groups` *after* the `dl` group definition and include `"dev"`.
   - Note that `seed_everything` doesn't affect explicit `np.random.default_rng(...)` instances.
   - Add deterministic output block for `hashlib.sha256` (lines 453–458, verify with `python -c`), and note `first_model` import prints its script output (or guard with `if __name__ == "__main__":`).
4. **`books/python-ai-ml-in-depth/src/03-numpy-in-depth.md` (Ch. 2):**
   - Line 636: Fix broken forward ref—Ch. 14 uses `Q @ K.transpose(-2, -1)`, and `einsum("bqd,bkd->bqk", Q, K)` expresses the same operation in one line.
   - Line 754: Note zero-vector `nan` division in `unit(v)`, plus a brief `ravel()` vs `flatten()` note.
5. **`books/python-ai-ml-in-depth/src/04-pandas-in-depth.md` (Ch. 3):**
   - Lines 421–428: Note omitting a catch-all in `case_when` mixes strings and floats (`dtype: object`); wrap line 428 output to `<= 61` chars.
6. **`books/python-ai-ml-in-depth/src/05-exploring-and-cleaning-data.md` (Ch. 4):**
   - Lines 69–73 & 575: Narrow/wrap the 79-char `describe()` output and line 575 to `<= 61` chars.
   - Lines 129–149 vs 233–255: Align Simpson's paradox variable pair between correlation text and seaborn plot.
   - Lines 477, 559: Normalize `id` before `drop_duplicates(subset="id")`; note `df["price"].le(0)` ignores `NaN` (check `isna() | le(0)`).
7. **`books/python-ai-ml-in-depth/src/06-just-enough-math.md` (Ch. 5):**
   - Add a short worked **chain rule** example (bridging to Ch. 11 backprop), the vector binary cross-entropy formula, and a concise note on the normal distribution (68–95–99.7 rule) and convexity vs local minima.
8. **`books/python-ai-ml-in-depth/src/07-the-scikit-learn-workflow.md` (Ch. 6):**
   - Line 450: Fix `skops` `sio.load("titanic.skops", trusted=["numpy.dtype"])`.
   - Add brief notes on `set_output(transform="pandas")` and `make_column_selector`.
9. **`books/python-ai-ml-in-depth/src/08-supervised-learning-models.md` (Ch. 7):**
   - Add a `> **Coming from JS/TS.**` callout.
   - Note `StandardScaler` on k-NN, note `X.head(4)` is an API shape demo (not evaluation), note XGBoost `enable_categorical=True`, and add concise notes on **multiclass classification** and the **bias–variance trade-off**.
10. **`books/python-ai-ml-in-depth/src/09-evaluating-and-tuning-models.md` (Ch. 8):**
    - Lines 125–146 & 440: Use validation/train splits (not `X_test` or full `X`) for threshold sweeping and `RandomizedSearchCV`.
    - Line 449: Note `enable_halving_search_cv` if needed.
    - Add concise notes/snippets for `CalibratedClassifierCV` + `brier_score_loss` and `GroupKFold`.
11. **`books/python-ai-ml-in-depth/src/10-features-text-and-time.md` (Ch. 9):**
    - Add a `> **Coming from JS/TS.**` callout.
    - Lines 103, 189–215, 407–475: Remove/explain `quantile_method` with `strategy="uniform"`, inherit `OneToOneFeatureMixin` in `Clipper`, note putting `TargetEncoder` inside a `ColumnTransformer`/`Pipeline`, and note why raw integer `weekday`/`month` is suboptimal for linear models.
12. **`books/python-ai-ml-in-depth/src/11-unsupervised-learning-and-serving-models.md` (Ch. 10):**
    - Lines 284–294: Fix empty-list HTTP 500 crash in `service.py` with `Annotated[list[Flower], Body(min_length=1, max_length=1000)]` and explicit field ordering for `X`.
    - Line 324: Wrap the 76-char output line to `<= 61` chars.
    - Lines 187–190: Use explicit `fig, ax = plt.subplots()` for the t-SNE plot.
    - Add concise notes on categorical drift checks and OpenMP/joblib `n_jobs` thread oversubscription under multi-worker FastAPI.
13. **Verify & Commit 4:**
    - Run `python build.py python-ai-ml-in-depth` — zero >62-char warnings and zero hidden `<!-- file: -->` warnings in Ch. 1–10.
    - Stage only modified files under `books/python-ai-ml-in-depth/src/01*`–`11*`.
    - Commit message: `Book 2 (Ch. 1-10): reveal hidden filenames, fix setup/serving/leakage bugs, and add missing JS/TS callouts`.

---

## Phase 5: Book 2 (*Python for AI and ML in Depth*) — Chapters 11–20 (`src/12`–`src/21`)

1. **Reveal all 24 remaining hidden `<!-- file: ... -->` module filenames visibly in prose:**
   - `13:9` (`toy.py`), `13:312` (`train_digits.py`), `14:96` (`fashion.py`), `14:132` (`train_fashion.py`), `14:249` (`transfer.py`), `14:303` (`run_transfer.py`), `14:342` (`mistakes.py`), `15:174` (`tiny_gpt.py`), `15:248` (`train_gpt.py`), `16:130` (`reviews.py`), `16:195` (`finetune.py`), `16:290` (`lora.py`), `19:45` (`chunking.py`), `19:104` (`kb.py`), `19:126` (`dense.py`), `19:174` (`bm25.py`), `19:229` (`hybrid.py`), `19:257` (`rerank.py`), `19:300` (`recall.py`), `20:209` (`orders_server.py`), `21:15` (`cases.py`), `21:44` (`graders.py`), `21:152` (`run_eval.py`), `21:283` (`app.py`).
2. **`books/python-ai-ml-in-depth/src/12-pytorch-fundamentals.md` (Ch. 11):**
   - Line 113: Fix `.to(device)` inaccuracy (returns `self` when already on `device` with same dtype).
   - Line 102: Note `a @ c` mismatch triggers on GPU.
   - Line 305: Explain *why* to call `model(x)` instead of `model.forward(x)` (`__call__` runs hooks and `torch.compile` instrumentation—answering Review Q15).
   - Add brief notes on `torch.cuda.synchronize()`, `tensor.to()` vs `model.to()`, and `.detach().cpu().numpy()`.
3. **`books/python-ai-ml-in-depth/src/13-training-neural-networks-well.md` (Ch. 12):**
   - Add a `> **Coming from JS/TS.**` callout.
   - Line 85: `pin_memory=torch.cuda.is_available()`.
   - Lines 282–300: Include `scheduler` in checkpoint snippet (matching prose).
   - Line 382: Clone best weights to CPU and guard `if best_state is not None:`.
   - Lines 448–454: Show `model._orig_mod.state_dict()` for saving compiled models.
   - Add concise notes on BatchNorm vs LayerNorm and gradient accumulation.
4. **`books/python-ai-ml-in-depth/src/14-computer-vision.md` (Ch. 13):**
   - Add a `> **Coming from JS/TS.**` callout.
   - Line 95: Remove unused `DataLoader` import in `fashion.py`.
   - Line 357: Pass `map_location=device` to `torch.load(...)`.
   - Line 381: Show both predicted and true labels in `ax.set_title(...)`.
   - Add brief notes on ResNet skip connections and `nn.AdaptiveAvgPool2d(1)`.
5. **`books/python-ai-ml-in-depth/src/15-sequences-embeddings-and-transformers.md` (Ch. 14):**
   - Add a `> **Coming from JS/TS.**` callout.
   - Lines 106–108: Pass `device=Q.device` to `torch.ones(...)` in `attention()`.
   - Lines 231–244: Add final `self.ln_f = nn.LayerNorm(DIM)` before `self.head` in `tiny_gpt.py`.
   - Lines 268–279: Add `model.eval()` and use `idx[0].tolist()` in `generate()`.
   - Add brief notes on Encoder vs Decoder architectures, RoPE, and KV caching.
6. **`books/python-ai-ml-in-depth/src/16-hugging-face.md` (Ch. 15):**
   - Add a `> **Coming from JS/TS.**` callout.
   - Line 27: `device=0 if torch.cuda.is_available() else -1`.
   - Lines 226, 247: `bf16=torch.cuda.is_bf16_supported()`.
   - Line 229: Use `seed=0`; lines 338–341: change `text` fence to `<!-- norun -->` + `python`.
   - Add concise notes on `id2label`/`label2id` and loading saved LoRA adapters (`PeftModel.from_pretrained`).
7. **`books/python-ai-ml-in-depth/src/17-the-claude-api.md` (Ch. 16):**
   - Lines 67–79: Build `candidate = [*history, ...]` so a failed API call doesn't corrupt `history`.
   - Line 307: Cite `Book 1, Chapter 14`.
   - Lines 516–520, 559–562: Add `plt.close(fig)`.
   - Lines 545, 592: Print extracted text blocks instead of raw `response.content[-1]`.
   - Lines 564–595: Clean up uploaded PDF via `client.files.delete(...)` in `finally` (or note explicitly).
8. **`books/python-ai-ml-in-depth/src/18-structured-output-and-tool-use.md` (Ch. 17):**
   - Line 7: Fix cross-ref `Book 1, Chapter 14` -> `Book 1, Chapter 16`.
   - Line 172: Explain *why* forced `tool_choice` is rejected on Opus 5.6 / Sonnet 5.6 (always-on adaptive thinking), answering Review Q8.
   - Lines 242–243: Note why `pause_turn` allows a trailing `assistant` message despite the no-prefill rule, and note `tool_result["content"]` must be a `str` or list of content blocks.
9. **`books/python-ai-ml-in-depth/src/19-retrieval-augmented-generation.md` (Ch. 18):**
   - Add a `> **Coming from JS/TS.**` callout.
   - Lines 52–65: Fix `chunking.py` leading `": "` bug when `heading == ""` and note single-newline heading edge case.
   - Line 229: Change `key=scores.get` to `key=scores.__getitem__` in `hybrid.py`.
   - Lines 267–273: Scale shortlist in `rerank.py` (`pool = max(6, k * 2)`).
   - Line 313: Fix `recall.py` silent Recall@3 bug (`method(q, k)` instead of `method(q)[:k]`).
   - Line 340: Fix cross-ref `Book 1, Chapter 19` -> `Book 1, Chapter 17`.
   - Line 402: Note `pgvector` HNSW post-filter under-retrieval (`hnsw.iterative_scan`) and minimum cacheable token length under Contextual Retrieval.
   - Lines 472–490: Check `response.stop_reason` in `answer()`.
   - Line 499: Fix self-ref `Chapter 18's agents` -> `Chapter 19's agents`.
10. **`books/python-ai-ml-in-depth/src/20-agents.md` (Ch. 19):**
    - Lines 3, 55: Fix cross-refs `Chapter 16` -> `Chapter 17`.
    - Lines 64–86: Fix `refund` check to `0 < amount <= LIMIT` and note cumulative limits/idempotency against split-refund smurfing.
    - **CRITICAL — Lines 397–424:** Fix `gate()` inverted security logic: define an explicit allowlist (`ALLOWED_WRITES = {"add_note"}`), deny unknown tools *first* (`if tool not in READ_ONLY | ALLOWED_WRITES | NEEDS_HUMAN: return "deny"`), then route `READ_ONLY` -> `"run"`, `NEEDS_HUMAN or saw_untrusted` -> `"ask"`, else `"run"`. Update expected output below.
    - Under MCP server: Add the critical stdio MCP sharp edge (never `print()` to `stdout`; log to `stderr` so JSON-RPC stays intact).
    - Under Context management: Note that context editing (`clear_tool_uses`) invalidates the prompt cache prefix from the edited point onward.
11. **`books/python-ai-ml-in-depth/src/21-evals-and-production.md` (Ch. 20):**
    - Add a `> **Coming from JS/TS.**` callout.
    - Lines 99–115, 193–198: Check `stop_reason` in `judge()` and `run_eval.py`.
    - Lines 123–146: Align 80%/90% prose with code and report both false passes and false failures.
    - Line 230: Note Wald CI breaks down near 0%/100% (prefer Wilson or paired comparisons).
    - Add a concise subsection on **evaluating tool use and agents** (tool selection/arguments with mocked tools, turn/cost budgets, gate adherence).
    - Line 281: Fix cross-ref `Book 1, Chapter 14` -> `Book 1, Chapters 16 and 19`.
    - Lines 294–297: Manage `AsyncAnthropic` in FastAPI `lifespan` and add SSE headers `{"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}`.
    - Lines 363–376: Initialize `Bucket.last: float | None = None`.
    - Line 399: Fix `EMAIL` regex (`[\w.+-]+@[\w-]+(?:\.[\w-]+)+`) so trailing sentence periods aren't consumed.
12. **Verify & Commit 5:**
    - Run `python build.py python-ai-ml-in-depth` — zero hidden `<!-- file: -->` warnings across the entire book and zero XML errors.
    - Stage only modified files under `books/python-ai-ml-in-depth/src/12*`–`21*`.
    - Commit message: `Book 2 (Ch. 11-20): fix gate security bug, cross-refs, CPU/GPU crashes, RAG bugs, and hidden filenames`.

---

## Phase 6: Book 2 — Example Projects, Backmatter, `PLAN.md` & End-to-End Verification

1. **`books/python-ai-ml-in-depth/src/22-example-projects.md`:**
   - Add an overview table at the top matching Book 1's style; fix line 8 (`uv init --bare house-prices` on separate lines, avoiding POSIX `&&` and wrong name `churn`).
   - **Project 1:** `threading.Lock` around `state.recent` in `api.py`; `ConfigDict(extra="forbid", allow_inf_nan=False)` on `House`; disclose 1990/$500,000 cap in `Price`; `folder.mkdir(parents=True, exist_ok=True)`; empty/NaN guards in `psi()`; test covering `/drift` `ready: True`.
   - **Project 2:** Cap `Image.MAX_IMAGE_PIXELS` and catch `Image.DecompressionBombError` in `api.py`; fix `GradScaler` + `OneCycleLR` step ordering in `train.py`; type `load_checkpoint(path: str | Path, ...)` and clean `model` type hint; drop `persistent_workers=True` on test loader; add a `413` test.
   - **Project 3:** Fix line 1108 (`Chapter 17` -> `Chapter 18`) and line 1448 (`Chapter 16's` -> `Chapter 17's`); fix `docs.py` fence parser (track fence char & length for 4-backtick/indented/tilde fences); fix `store.py` (`key=fused.__getitem__`, zero-division guard, pool size `max(20, k * 2)`); fix `pgstore.py` to reuse existing rows instead of dropping/re-embedding on startup and close/pool cleanly; fix `tools.py` `run_python` nonzero exit visibility; check `sys.argv` before building index in `assistant.py`; add `--directory` and `-e BOOK_DIR=...` to `claude mcp add`; port `app.py` to `AsyncAnthropic` + `async def ask` (or lock `check_rate`) and add `/ask` test; fix `evals.py` (no short-circuit contradicting line 1672, pass retrieved context to `judge`, check `stop_reason` / `parsed_output is not None`, include judge spend in `cost`, fix t-strings eval case `"03-"` vs `"18-"`).
2. **`books/python-ai-ml-in-depth/src/23-answers-to-chapter-review-questions.md`:**
   - Add chapter titles to all 20 `## Chapter N` headings.
   - Reconcile **Ch. 8 Q9** (line 223) with **Ch. 5 Q15** (line 145).
   - Fix **Ch. 17 Q8** (line 452) to explain *why* (always-on adaptive thinking precludes forced `tool_choice`).
   - Fix Ch. 2 Q5 (`[ 1 -1]`), Ch. 6 Q13 (distance-based models & NNs), Ch. 9 Q18 (general seasonal cycle), Ch. 12 Q2 (`drop_last=False`), Ch. 15 Q15 (directory, not file), Ch. 16 Q17 (HTTP 408/409).
   - Expand terse 1-word/bare-number answers into clear 1–3 sentence explanations.
3. **`books/python-ai-ml-in-depth/src/24-final-tests.md` & `src/25-final-tests-answer-key.md`:**
   - Fix Test 4 Q17 (`25:287`): `(Ch. 11)` -> `(Ch. 12)`.
   - Resolve out-of-scope chapter refs on Test 2 Q21 (`Ch. 6, 8`) and Test 5 Q22 (`Ch. 17, 19`); refine Test 1 Q14 `(Ch. 3, 4)` and Test 3 Q12 `(Ch. 8, 9)`.
   - Fix **Test 6 Q13** (`24:1196-1208` & `25:417`): replace inverted `gate()` logic with allowlist-first logic and verify printed output on CPython 3.15.3.
   - Add missing explanation to **Test 6 Q6** (`25:384`).
   - Polish Test 1 Q16 (`ChainedAssignmentError`), Test 3 Q16 (`today's demand`), Test 4 Q16 (divide by `total`), Test 6 Q15 (also breaks prompt caching), Test 6 Q16 (`new == old`).
   - Expand terse 1-line explanations in `25` (especially scenario/design trade-offs).
   - **Rebalance MCQ answer letters** across all 6 tests (currently `a:9, b:47 (78.3%), c:4, d:0`, Test 6 is 10/10 `b`) so each of `a`/`b`/`c`/`d` sits near 14–16 (~23–27%) and no test has more than 4 of the same letter.
4. **`books/python-ai-ml-in-depth/PLAN.md`:**
   - Update stale `claude-opus-5-5` references to `claude-opus-5-6` and resolve/close the obsolete "Open questions" section.
5. **Verify & Commit 6:**
   - Run `python build.py python-in-depth python-ai-ml-in-depth`.
   - Run full end-to-end verification checklist below.
   - Stage only modified files under `books/python-ai-ml-in-depth/`.
   - Commit message: `Book 2 (projects, backmatter & PLAN): fix bugs, rebalance MCQs, and expand answers`.

---

## End-to-End Verification Checklist

1. Both EPUBs build cleanly (`python build.py python-in-depth python-ai-ml-in-depth` exits `0`).
2. 100% of `.xhtml`, `.opf`, `.ncx`, and `.xml` files in both EPUBs pass `xml.etree.ElementTree.fromstring`.
3. Zero `> 62`-character code/output warnings from `check_sources`.
4. Zero hidden `<!-- file: ... -->` filename warnings across both books.
5. Zero Q&A count mismatch warnings across all 40 chapters and 12 final tests.
6. All runnable pure-Python Final Test code-reading snippets match their answer keys verbatim on CPython 3.15.3.
7. MCQ letter distribution is balanced across both books (all four letters `a`/`b`/`c`/`d` present, no letter `> 35%`).
8. 20/20 chapters in both books contain at least one `Coming from JS/TS` callout.
9. Book 1 Test 5 Q17 is `c.`, Book 2 Test 4 Q17 is `(Ch. 12)`, and `git status -s` shows only the untouched pre-existing `M books/python-in-depth/PLAN.md`.

---

## Open Questions for Reviewing Agents

1. **Spelling locale (`en-GB` vs `en-US`):** Both Python books are predominantly British English (`en-GB`), while the other technical books in this repo use `en-US`. This plan switches both Python books' `meta.yaml` to `en-GB` to match the prose—confirm whether aligning all books on `en-US` instead is preferred.
2. **Book 2 depth expansion scope:** Chapters 5–15 in Book 2 are 396–559 lines (well below `PLAN.md`'s 700–1,100 line target). This plan adds targeted high-leverage concepts without inflating page count arbitrarily; confirm if a larger chapter-by-chapter rewrite is desired.
3. **Book 2 Review Question counts:** Keeping existing numbering stable preserves Q&A stability, though Chapters 7–15 have 19–24 questions rather than 25–30. Confirm whether to keep counts fixed or append new questions at the end of those chapters.
4. **Inline figures / diagrams:** Repository convention is `cover.png` only (0 inline images in any book). Confirm whether to keep that convention or add `--resource-path` support to `build.py` and generate PNG figures for Book 2.
5. **Interactive quiz pages:** Worth deciding later whether to add HTML quiz generators (matching `books/sveltekit-interview-prep/quiz/`) for both Python books as a follow-up PR.
