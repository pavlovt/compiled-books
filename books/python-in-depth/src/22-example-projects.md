# Example Projects

Three projects pull the book together, one for each kind of work it covers. Each is built from an empty folder with uv, has a complete test suite, and passes `ruff format --check`, `ruff check` and pyright with no errors. Every listing and output in this chapter comes from the real project and real runs on CPython 3.15.2.

| Project | Builds on | What you practise |
|---|---|---|
| 1. `tidy`, a file organiser and backup CLI | Chapters 1–12, 15 | Typer, `pathlib`, `tomllib`, `zipfile`, logging, `tmp_path` tests |
| 2. An expense tracker | Chapters 1–13, 15 | CSV, `Decimal`, `re`, httpx with retries, an HTML report, Hypothesis |
| 3. The Bookmarks API | Chapters 16–20 | FastAPI, SQLAlchemy, Alembic, JWT auth, background work, deployment |

All three projects set ruff's line length to 60 in `pyproject.toml`, so that `ruff format` keeps every line within the width of this page. In your own projects the default of 88 is the usual choice.

Each project ends with exercises for extending it. They are deliberately open: there is no answer key, and the test suite you write for each one is the check that it works. The chapter ends with the source of the small demo API used by the examples in Chapter 13.

## Project 1: tidy, a File Organiser and Backup CLI

Every download folder ends up the same way: hundreds of files and no structure. `tidy` sorts such a folder into subfolders by rules kept in a TOML file, shows what it would do before it does it, never overwrites anything, and can zip the folder into a timestamped archive first. It is about 240 lines of source in three modules and uses most of Part II:

- **Typer** for commands, options and help (Chapter 12), and **logging** for details shown only with `--verbose` (Chapter 12).
- **`pathlib`, `shutil`, `tomllib` and `zipfile`** for the file work (Chapter 11).
- **Dataclasses** for the rule and the planned move (Chapter 6), a **context manager** that turns errors into exit codes (Chapter 7), **type hints** checked by pyright (Chapter 9), and a `src` layout with an entry point (Chapter 8).
- **pytest** with `tmp_path`, `parametrize`, `caplog` and Typer's `CliRunner` (Chapter 12).

### The specification

| Command | What it does |
|---|---|
| `tidy plan FOLDER` | Dry run: prints `file -> new place` for each file a rule matches, changes nothing. |
| `tidy apply FOLDER` | Does what `plan` printed. Never overwrites: on a name clash it adds a counter (`logo-1.png`, `logo-2.png`). |
| `tidy backup FOLDER` | Writes `FOLDER-YYYYmmdd-HHMMSS.zip` next to the folder, or into `--dest`. Never overwrites an archive. |

Rules live in `FOLDER/tidy.toml`, or in the file named by `--config`. Each `[[rule]]` has `match` patterns and a `target` folder inside the folder being tidied. The decisions that are not obvious:

- Patterns are shell-style globs matched against the file name, case-insensitively, so `*.jpg` matches `Holiday.JPG`.
- **The first matching rule wins**, so specific rules go before general ones.
- Only files directly inside the folder move. Subfolders and files that no rule matches stay.
- A `target` must stay inside the folder: absolute paths and `..` are rejected.
- Errors the user can fix (bad config, an archive that exists) print `error: ...` to standard error and exit with status 2, the same status Typer uses for usage errors.

> **Coming from JS/TS.** The Node version is `fs.readdir` and `fs.rename` plus `commander`. `shutil.move` also works across drives, where `fs.rename` fails with `EXDEV`, and the `[project.scripts]` entry plays the part of `bin` in `package.json`.

### Setting up the project

```bash
uv init --package tidy
cd tidy
uv add typer
uv add --dev pytest pyright ruff
```

`uv init --package` creates the `src/tidy/` layout. Empty `src/tidy/__init__.py` (delete the generated `main`) and replace `pyproject.toml` with the file below. It drops the `authors` entry that uv fills in from your git configuration, points the `tidy` script at the Typer object, and sets the tool configuration shared by every project in this chapter: a 60-column ruff line length and the lint rule sets `E`, `F`, `I`, `B` and `UP`. uv resolved Typer 0.29.4, pytest 9.2.0, pyright 1.1.414 and ruff 0.17.8 on CPython 3.15.2.

`pyproject.toml`:

```toml
[project]
name = "tidy"
version = "0.1.0"
description = "Sort a folder by rules, and back it up"
readme = "README.md"
requires-python = ">=3.15"
dependencies = [
    "typer>=0.29.4",
]

[project.scripts]
tidy = "tidy.cli:app"

[build-system]
requires = ["uv_build>=0.13.17,<0.14.0"]
build-backend = "uv_build"

[dependency-groups]
dev = [
    "pyright>=1.1.414",
    "pytest>=9.2.0",
    "ruff>=0.17.8",
]

[tool.ruff]
line-length = 60

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]
```

### Step 1: the rules

A `Rule` is a frozen dataclass with two fields and one method; `slots=True` and `frozen=True` make it small and safe to share (Chapter 6). `TidyError` is the one exception for "the user gave us something wrong": code that finds a problem raises it, and only the CLI layer decides what that means. `load_rules` is the only place that reads the file. `tomllib.load` needs a binary file and raises `TOMLDecodeError` on bad syntax; both that and a missing file become `TidyError`. The `from None` hides a `FileNotFoundError` that adds nothing to the message, while `from e` keeps the syntax error's cause. Everything `tomllib` returns is untyped `dict` and `list` data, so `parse_rule` takes `Any` and checks each shape with `isinstance` before using it. Patterns are lowered once here, so `matches` only lowers the file name.

`src/tidy/rules.py`:

```python
import tomllib
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any


class TidyError(Exception):
    """A problem the user can fix: bad config, bad paths."""


@dataclass(frozen=True, slots=True)
class Rule:
    patterns: tuple[str, ...]
    target: Path

    def matches(self, name: str) -> bool:
        name = name.lower()
        return any(
            fnmatchcase(name, p) for p in self.patterns
        )


def parse_rule(number: int, item: Any) -> Rule:
    where = f"rule {number}"
    patterns = (
        item.get("match")
        if isinstance(item, dict)
        else None
    )
    target = (
        item.get("target")
        if isinstance(item, dict)
        else None
    )
    if not isinstance(patterns, list) or not patterns:
        raise TidyError(f"{where}: 'match' must be a list")
    if not isinstance(target, str):
        raise TidyError(
            f"{where}: 'target' must be a string"
        )
    path = Path(target)
    if (
        not target.strip()
        or path == Path(".")
        or path.drive
        or path.is_absolute()
        or ".." in path.parts
    ):
        raise TidyError(f"{where}: 'target' must be inside")
    if not all(isinstance(p, str) for p in patterns):
        raise TidyError(
            f"{where}: 'match' items must be strings"
        )
    return Rule(tuple(p.lower() for p in patterns), path)


def load_rules(path: Path) -> list[Rule]:
    try:
        with path.open("rb") as f:
            data = tomllib.load(f)
    except FileNotFoundError:
        raise TidyError(
            f"config not found: {path}"
        ) from None
    except tomllib.TOMLDecodeError as e:
        raise TidyError(f"{path.name}: {e}") from e
    items = data.get("rule")
    if not isinstance(items, list) or not items:
        raise TidyError(f"{path.name}: no [[rule]] tables")
    return [
        parse_rule(n, i) for n, i in enumerate(items, 1)
    ]
```

### Step 2: planning and doing the work

`src/tidy/core.py` knows nothing about the command line; it works on plain `Path` values, which makes it easy to test with `tmp_path`. The key decision is that **`apply` is `plan` followed by execution**: `plan_moves` returns `Move` objects without touching the disk and `apply_moves` carries them out, so `plan` always shows exactly what `apply` will do.

`unique_path` implements "never overwrite". It tries the wanted path, then `name-1.ext`, `name-2.ext`, until one neither exists nor was already claimed by an earlier move in the same plan. The `taken` set exists because nothing has moved yet during planning: without it, two moves could pick the same destination.

`make_backup` takes the clock as a parameter instead of calling `datetime.now()`. A test passes a fixed `datetime`, the CLI passes the real one, and nothing needs patching. The archive is opened with mode `"x"`, which fails if the file exists, and the function refuses to write inside the folder it is zipping, where the archive would try to include itself. Entries are stored under the folder's own name (`relative_to(folder.parent)`), so unzipping gives back one `downloads/` directory.

`src/tidy/core.py`:

```python
import logging
import shutil
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from tidy.rules import Rule, TidyError

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Move:
    source: Path
    destination: Path


def unique_path(path: Path, taken: set[Path]) -> Path:
    """Return path, or add -1, -2, ... before the suffix."""
    candidate, n = path, 0
    suffix = "".join(path.suffixes)
    stem = (
        path.name[: -len(suffix)] if suffix else path.name
    )
    while candidate.exists() or candidate in taken:
        n += 1
        candidate = path.with_name(f"{stem}-{n}{suffix}")
    return candidate


def plan_moves(
    folder: Path, rules: list[Rule]
) -> list[Move]:
    moves: list[Move] = []
    taken: set[Path] = set()
    for source in sorted(folder.iterdir()):
        if not source.is_file():
            continue
        rule = next(
            (r for r in rules if r.matches(source.name)),
            None,
        )
        if rule is None:
            log.debug("no rule for %s", source.name)
            continue
        wanted = folder / rule.target / source.name
        target_dir = (folder / rule.target).resolve()
        if not target_dir.is_relative_to(folder.resolve()):
            raise TidyError(
                f"target escapes folder: {rule.target}"
            )
        destination = unique_path(wanted, taken)
        taken.add(destination)
        moves.append(Move(source, destination))
    return moves


def apply_moves(moves: list[Move]) -> None:
    for move in moves:
        move.destination.parent.mkdir(
            parents=True, exist_ok=True
        )
        shutil.move(move.source, move.destination)
        log.info("moved %s", move.source.name)


def make_backup(
    folder: Path, dest: Path, now: datetime
) -> Path:
    archive = (
        dest / f"{folder.name}-{now:%Y%m%d-%H%M%S}.zip"
    )
    if archive.resolve().is_relative_to(folder.resolve()):
        raise TidyError(
            "the archive must be outside the folder"
        )
    dest.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(
            archive, "x", zipfile.ZIP_DEFLATED
        ) as zf:
            for path in sorted(folder.rglob("*")):
                zf.write(
                    path, path.relative_to(folder.parent)
                )
    except FileExistsError:
        raise TidyError(
            f"{archive.name} already exists"
        ) from None
    log.info("wrote %s", archive.name)
    return archive
```

> **Coming from JS/TS.** `shutil.move` is closer to `mv` than to `fs.rename`: it falls back to copy and delete across filesystems. `mkdir(parents=True, exist_ok=True)` is `fs.mkdirSync(path, { recursive: true })`, and `zipfile` is in the standard library, so there is no `archiver` to install.

### Step 3: the command line

`src/tidy/cli.py` parses arguments, calls the functions above and prints. The `Folder` alias is an `Annotated` type used in all three commands: `exists=True`, `file_okay=False` and `resolve_path=True` make Typer reject a missing folder with a usage error and hand the commands an absolute `Path`. `reporting_errors` is a context manager (Chapter 7): any `TidyError` raised inside becomes an `error:` line on standard error and exit status 2, so the commands do not repeat a `try`/`except`. `plan` and `apply` share `run`, which is the point of the plan-then-execute design.

The `main` callback runs before every command and owns `--verbose`. It configures logging once for the whole program, `WARNING` by default and `DEBUG` with `--verbose`, while the library code only calls `logging.getLogger(__name__)` (Chapter 12). Results go through `typer.echo` to standard output and the log goes to standard error, so `tidy plan` can be piped without log lines in it.

`src/tidy/cli.py`:

```python
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Annotated

import typer

from tidy.core import apply_moves, make_backup, plan_moves
from tidy.rules import TidyError, load_rules

app = typer.Typer(
    add_completion=False, help="Sort a folder."
)
Folder = Annotated[
    Path,
    typer.Argument(
        exists=True, file_okay=False, resolve_path=True
    ),
]
Config = Annotated[
    Path | None,
    typer.Option(
        help="Rules file (default: FOLDER/tidy.toml)."
    ),
]


@contextmanager
def reporting_errors() -> Iterator[None]:
    try:
        yield
    except (TidyError, OSError) as e:
        typer.echo(f"error: {e}", err=True)
        raise typer.Exit(2) from e


@app.callback()
def main(
    verbose: Annotated[
        bool, typer.Option("--verbose", "-v")
    ] = False,
) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )


def run(
    folder: Path, config: Path | None, execute: bool
) -> None:
    with reporting_errors():
        rules = load_rules(config or folder / "tidy.toml")
        moves = plan_moves(folder, rules)
        if execute:
            apply_moves(moves)
    for move in moves:
        before = move.source.relative_to(folder).as_posix()
        after = move.destination.relative_to(
            folder
        ).as_posix()
        typer.echo(f"{before} -> {after}")
    verb = "moved" if execute else "would move"
    typer.echo(f"{verb} {len(moves)} file(s)")


@app.command()
def plan(folder: Folder, config: Config = None) -> None:
    """Show what apply would move, and change nothing."""
    run(folder, config, execute=False)


@app.command()
def apply(folder: Folder, config: Config = None) -> None:
    """Move the files, never overwriting any."""
    run(folder, config, execute=True)


@app.command()
def backup(
    folder: Folder, dest: Path | None = None
) -> None:
    """Zip the folder into FOLDER-YYYYmmdd-HHMMSS.zip."""
    with reporting_errors():
        archive = make_backup(
            folder, dest or folder.parent, datetime.now()
        )
    typer.echo(f"wrote {archive.as_posix()}")
```

### Trying it

The rules for the demo go in `tidy.toml` at the project root, to be copied into the folder. The second rule is more specific than the third, so `report-q3.pdf` goes to `documents/work` and every other PDF to `documents`.

`tidy.toml`:

```toml
[[rule]]
match = ["*.jpg", "*.jpeg", "*.png"]
target = "images"

[[rule]]
match = ["report-*.pdf", "*.docx"]
target = "documents/work"

[[rule]]
match = ["*.pdf", "*.epub"]
target = "documents"

[[rule]]
match = ["*.zip", "*.tar.gz"]
target = "archives"
```

```text
$ mkdir downloads && cd downloads
$ touch holiday.jpg logo.png report-q3.pdf manual.pdf
$ touch notes.txt backup.zip
$ cp ../tidy/tidy.toml .
$ cd ..
$ uv run --project tidy tidy plan downloads
backup.zip -> archives/backup.zip
holiday.jpg -> images/holiday.jpg
logo.png -> images/logo.png
manual.pdf -> documents/manual.pdf
report-q3.pdf -> documents/work/report-q3.pdf
would move 5 file(s)
```

`notes.txt` and `tidy.toml` match no rule and stay where they are. Apply, then create two files whose names are already taken in their target folders, and apply again with `-v`. The log lines go to standard error and appear in the terminal next to the normal output:

```text
$ uv run --project tidy tidy apply downloads
backup.zip -> archives/backup.zip
holiday.jpg -> images/holiday.jpg
logo.png -> images/logo.png
manual.pdf -> documents/manual.pdf
report-q3.pdf -> documents/work/report-q3.pdf
moved 5 file(s)
$ touch downloads/logo.png downloads/manual.pdf
$ uv run --project tidy tidy -v apply downloads
DEBUG tidy.core: no rule for notes.txt
DEBUG tidy.core: no rule for tidy.toml
INFO tidy.core: moved logo.png
INFO tidy.core: moved manual.pdf
logo.png -> images/logo-1.png
manual.pdf -> documents/manual-1.pdf
moved 2 file(s)
$ find downloads | sort
downloads
downloads/archives
downloads/archives/backup.zip
downloads/documents
downloads/documents/manual-1.pdf
downloads/documents/manual.pdf
downloads/documents/work
downloads/documents/work/report-q3.pdf
downloads/images
downloads/images/holiday.jpg
downloads/images/logo-1.png
downloads/images/logo.png
downloads/notes.txt
downloads/tidy.toml
```

Nothing was overwritten: `logo.png` and `logo-1.png` are both there. Now the backup, and two mistakes. The archive name carries the time of the run, so yours differs:

```text
$ uv run --project tidy tidy backup downloads --dest backups
wrote backups/downloads-20261218-015857.zip
$ uv run --project tidy tidy plan nope
Usage: tidy plan [OPTIONS] {folder}
Try 'tidy plan --help' for help.
┌─ Error ─────────────────────────────────────────────────┐
│ Invalid value for 'folder': dir 'nope' does not exist.  │
└─────────────────────────────────────────────────────────┘
$ uv run --project tidy tidy plan downloads \
    --config missing.toml
error: config not found: missing.toml
```

To use the command outside the project's environment, run `uv tool install .` in the project folder (Chapter 12) and call `tidy` directly.

### The tests

The tests mirror the three modules. `tests/test_rules.py` has one parametrized test for the kinds of bad config; the expected text goes through `re.escape` because `match=` is a regular expression and the messages contain `[[rule]]`.

`tests/test_rules.py`:

```python
import re
from pathlib import Path

import pytest

from tidy.rules import TidyError, load_rules


def write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "tidy.toml"
    path.write_text(text)
    return path


def test_load_rules(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        '[[rule]]\nmatch = ["*.PNG"]\ntarget = "img"\n',
    )
    (rule,) = load_rules(path)
    assert rule.target == Path("img")
    assert rule.matches("Photo.png")
    assert not rule.matches("photo.gif")


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("", "no [[rule]]"),
        ("[[rule]]\ntarget = 'x'\n", "'match' must be"),
        ("[[rule]]\nmatch = ['*']\n", "'target' must be"),
        (
            "[[rule]]\nmatch = ['*']\ntarget = '..'\n",
            "inside",
        ),
        ("[[rule]\n", "tidy.toml:"),
    ],
)
def test_bad_config(
    tmp_path: Path, text: str, message: str
) -> None:
    with pytest.raises(TidyError, match=re.escape(message)):
        load_rules(write(tmp_path, text))


def test_missing_config(tmp_path: Path) -> None:
    with pytest.raises(TidyError, match="not found"):
        load_rules(tmp_path / "nope.toml")
```

In `tests/test_core.py`, `tmp_path` gives each test a fresh real directory, so the file work runs against the real file system with no mocks. The `files` helper lists every file under a folder as sorted POSIX-style relative paths, so a test compares one list instead of probing the disk file by file. `test_first_matching_rule_wins` is parametrized, with `book.PDF` proving the case-insensitivity and `notes.txt` the "no rule" case. The fixed `datetime` in the backup test is the payoff of passing `now` in.

`tests/test_core.py`:

```python
import zipfile
from datetime import datetime
from pathlib import Path

import pytest

from tidy.core import apply_moves, make_backup, plan_moves
from tidy.rules import Rule, TidyError

RULES = [
    Rule(("report-*.pdf",), Path("work")),
    Rule(("*.pdf", "*.epub"), Path("docs")),
    Rule(("*.png",), Path("images/png")),
]


def touch(folder: Path, *names: str) -> None:
    for name in names:
        (folder / name).write_text(name)


def files(folder: Path) -> list[str]:
    paths = folder.rglob("*")
    return sorted(
        p.relative_to(folder).as_posix()
        for p in paths
        if p.is_file()
    )


@pytest.mark.parametrize(
    ("name", "target"),
    [
        ("report-2026.pdf", "work"),
        ("book.PDF", "docs"),
        ("logo.png", "images/png"),
        ("notes.txt", None),
    ],
)
def test_first_matching_rule_wins(
    tmp_path: Path, name: str, target: str | None
) -> None:
    touch(tmp_path, name)
    moves = plan_moves(tmp_path, RULES)
    expected = (
        [] if target is None else [tmp_path / target / name]
    )
    assert [m.destination for m in moves] == expected


def test_plan_changes_nothing_and_skips_folders(
    tmp_path: Path,
) -> None:
    touch(tmp_path, "a.pdf")
    (tmp_path / "old.pdf").mkdir()
    assert len(plan_moves(tmp_path, RULES)) == 1
    assert files(tmp_path) == ["a.pdf"]


def test_apply_never_overwrites(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    touch(tmp_path / "docs", "a.pdf", "a-1.pdf")
    touch(tmp_path, "a.pdf", "b.png", "c.txt")
    apply_moves(plan_moves(tmp_path, RULES))
    assert files(tmp_path) == [
        "c.txt",
        "docs/a-1.pdf",
        "docs/a-2.pdf",
        "docs/a.pdf",
        "images/png/b.png",
    ]
    assert (
        tmp_path / "docs" / "a.pdf"
    ).read_text() == "a.pdf"


def test_backup_archive(tmp_path: Path) -> None:
    folder = tmp_path / "data"
    (folder / "sub").mkdir(parents=True)
    touch(folder, "a.txt")
    touch(folder / "sub", "b.txt")
    when = datetime(2026, 3, 9, 14, 5, 7)
    archive = make_backup(folder, tmp_path / "out", when)
    assert archive.name == "data-20260309-140507.zip"
    with zipfile.ZipFile(archive) as zf:
        assert sorted(zf.namelist()) == [
            "data/a.txt",
            "data/sub/",
            "data/sub/b.txt",
        ]
    with pytest.raises(TidyError, match="already exists"):
        make_backup(folder, tmp_path / "out", when)


def test_backup_outside_folder_only(tmp_path: Path) -> None:
    with pytest.raises(TidyError, match="outside"):
        make_backup(
            tmp_path, tmp_path, datetime(2026, 1, 1)
        )
```

`tests/test_cli.py` runs the real Typer app in-process with `CliRunner` (Chapter 12), capturing output and exit code without a subprocess. `test_apply_moves_and_logs` uses `caplog` for the log output. pytest already has a handler on the root logger, so the `basicConfig` call in `main` does nothing under test and `caplog.at_level` is what makes the records visible. A CLI test checks three things: the exit code, the text the user sees and the state of the disk.

`tests/test_cli.py`:

```python
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tidy.cli import app

runner = CliRunner()


@pytest.fixture
def inbox(tmp_path: Path) -> Path:
    folder = tmp_path / "inbox"
    folder.mkdir()
    rule = '[[rule]]\nmatch = ["*.pdf"]\ntarget = "docs"\n'
    (folder / "tidy.toml").write_text(rule)
    (folder / "a.pdf").write_text("a")
    return folder


def test_plan_changes_nothing(inbox: Path) -> None:
    result = runner.invoke(app, ["plan", str(inbox)])
    assert result.exit_code == 0
    assert "a.pdf -> docs/a.pdf" in result.output
    assert "would move 1 file(s)" in result.output
    assert (inbox / "a.pdf").exists()


def test_apply_moves_and_logs(
    inbox: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level("INFO", logger="tidy"):
        result = runner.invoke(app, ["apply", str(inbox)])
    assert result.exit_code == 0
    assert "moved 1 file(s)" in result.output
    assert (inbox / "docs" / "a.pdf").read_text() == "a"
    assert "moved a.pdf" in caplog.text


def test_bad_config_exits_with_2(inbox: Path) -> None:
    (inbox / "tidy.toml").write_text("")
    result = runner.invoke(app, ["plan", str(inbox)])
    assert result.exit_code == 2
    assert "error: tidy.toml: no [[rule]]" in result.output


def test_missing_folder_is_a_usage_error(
    tmp_path: Path,
) -> None:
    result = runner.invoke(
        app, ["plan", str(tmp_path / "nope")]
    )
    assert result.exit_code == 2


def test_backup_writes_a_zip(
    inbox: Path, tmp_path: Path
) -> None:
    out = tmp_path / "out"
    args = ["backup", str(inbox), "--dest", str(out)]
    assert runner.invoke(app, args).exit_code == 0
    assert len(list(out.glob("inbox-*.zip"))) == 1
```

### Checking everything

```text
$ uv run ruff format --check
8 files already formatted
$ uv run ruff check
All checks passed!
$ uv run pyright
0 errors, 0 warnings, 0 informations
$ uv run pytest -q
....................                                 [100%]
20 passed in 0.68s
```

### Extend it

1. **Recursive mode.** Add `--recursive` to consider files in subfolders, skipping the rule targets. Decide where `a/b/c.png` goes, and write the test first.
2. **Undo.** Make `apply` write the moves it made to `tidy-undo.json` (Chapter 11) and add `tidy undo FOLDER`. What should undo do when the original name has been taken since?
3. **Rules by age and size.** Allow `older_than_days = 30` in a rule. Parse it in `parse_rule`, make `Rule.matches` take a `Path`, and check `Path.stat().st_mtime`. Keep the tests parametrized.
4. **Backup rotation.** Add `--keep N` to `backup` that deletes the oldest archives of the same folder beyond the newest `N`. The timestamp sorts alphabetically, so `sorted(dest.glob(f"{folder.name}-*.zip"))` is in time order.
5. **Validation with Pydantic.** Replace `parse_rule` with a Pydantic model (Chapter 16) and compare the error messages and the amount of code. Which checks do you get for free?
6. **A dry run for backup.** Print every path that would be archived and the total size without writing the zip. New command or flag on `backup`? Defend your choice in a sentence.

## Project 2: An Expense Tracker, from Script to Automated Report

Most people who automate anything start with their own money: a bank lets you download a CSV of your transactions, and a spreadsheet stops being fun after the second month. This project turns that CSV into a monthly report. It starts as a twenty-line script and grows in four versions, the way such tools grow in practice:

1. Read a bank export and print totals: the `csv` module (Chapter 11) and `Decimal` (Chapter 2).
2. Put each transaction in a category, using regular expressions from a TOML file (Chapter 11), and total the categories per month with `defaultdict` and `Counter` (Chapter 3).
3. Survive real exports: missing values, rows that appear in two overlapping exports, refunds, and amounts in foreign currencies, converted through an exchange-rate API with retries (Chapter 13).
4. Write an HTML report with t-strings (Chapter 2), behind a command-line interface (Chapter 12) that a scheduler can run on the first of every month.

Along the way it uses frozen dataclasses (Chapter 6), type hints checked by pyright (Chapter 9) and a pytest suite with fixtures, parametrize, Hypothesis and a mocked HTTP transport (Chapter 15).

### The spec

- Input: one or more CSV exports with the columns `date` (ISO format), `description`, `amount` and `currency`. A positive amount is money spent; a negative one is a refund. Exports may overlap: the October export, downloaded on 3 November, also holds the first days of November.
- Output: for one month (by default the previous one), the total per category, largest first, printed and optionally written as an HTML page.
- Bad rows are reported with their file and line and skipped. A row that appears in two exports is counted once. Foreign amounts are converted to the home currency (EUR by default) at the rate of their day.
- Exit code 0 on success, even with skipped rows; 1 if a file, the rules or the rates cannot be read; 2 for a usage error.

### Setup

```bash
uv init --package spend
cd spend
uv add httpx
uv add --dev pytest hypothesis ruff pyright
```

`--package` gives the `src/spend/` layout and a `[project.scripts]` entry (Chapter 8). Delete the `authors` and `readme` lines that uv writes, empty `src/spend/__init__.py`, and point the script at the module that will hold the command line:

```toml
# pyproject.toml
[project]
name = "spend"
version = "0.1.0"
description = "Monthly spending reports from bank CSVs"
requires-python = ">=3.15"
dependencies = ["httpx>=0.29.0"]

[project.scripts]
spend = "spend.cli:main"

[build-system]
requires = ["uv_build>=0.13.17,<0.14.0"]
build-backend = "uv_build"

[dependency-groups]
dev = [
    "hypothesis>=6.177.1",
    "pyright>=1.1.414",
    "pytest>=9.2.0",
    "ruff>=0.17.8",
]

[tool.ruff]
line-length = 60

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]

[tool.pytest]
testpaths = ["tests"]
addopts = ["-ra", "--import-mode=importlib"]
strict = true
```

The two sample exports below are used throughout. The second has a thousands separator the parser will not accept, a row without a date, two rows that also appear in the first export, a payment in dollars and one in pounds, and two identical coffees on the same day, which are two real purchases, not a duplicate.

**`exports/2026-10.csv`**

```text
date,description,amount,currency
2026-10-02,LIDL 1043 SOFIA,38.20,EUR
2026-10-04,SHELL STATION 22,61.00,EUR
2026-10-09,CAFE CENTRAL,7.80,EUR
2026-10-15,NETFLIX.COM,13.99,EUR
2026-10-21,AMAZON MKTPLACE,54.99,EUR
2026-10-28,AMAZON MKTPLACE REFUND,-54.99,EUR
2026-10-30,BILLA 0071,22.45,EUR
2026-11-02,LIDL 1043 SOFIA,41.10,EUR
2026-11-03,UBER *TRIP,12.40,EUR
```

**`exports/2026-11.csv`**

```text
date,description,amount,currency
2026-11-02,LIDL 1043 SOFIA,41.10,EUR
2026-11-03,UBER *TRIP,12.40,EUR
2026-11-06,GITHUB INC,10.00,USD
2026-11-08,PIZZA <NAPOLI>,26.50,EUR
2026-11-12,DECATHLON SOFIA,"1,299.00",EUR
2026-11-14,KAUFLAND 12,64.30,EUR
,METRO CARD TOP-UP,20.00,EUR
2026-11-20,SHELL STATION 22,58.75,EUR
2026-11-25,BOOKSHOP LONDON,18.00,GBP
2026-11-26,CAFE CENTRAL,7.80,EUR
2026-11-26,CAFE CENTRAL,7.80,EUR
```

### Version 1: totals

The first version reads every row into a frozen dataclass and adds up the amounts. Money is `Decimal`, built from the text of the CSV, so `0.1 + 0.2` problems never arise:

```python
# src/spend/ledger.py, version 1
"""Read bank CSV exports into transactions."""

import csv
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Transaction:
    day: date
    description: str
    amount: Decimal  # > 0 spent, < 0 refunded
    currency: str


def read_export(path: Path) -> list[Transaction]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        return [
            Transaction(
                date.fromisoformat(row["date"]),
                row["description"],
                Decimal(row["amount"]),
                row["currency"],
            )
            for row in csv.DictReader(f)
        ]


def totals(
    txs: Iterable[Transaction],
) -> tuple[Decimal, Decimal]:
    """Return (spent, refunded) as positive amounts."""
    spent = refunded = Decimal(0)
    for tx in txs:
        if tx.amount >= 0:
            spent += tx.amount
        else:
            refunded -= tx.amount
    return spent, refunded
```

`csv.DictReader` maps each row to a dict keyed by the header line; `newline=""` lets the `csv` module handle line endings itself, and `utf-8-sig` drops the byte order mark that some banks put at the start of the file. The command line takes the files as positional arguments:

```python
# src/spend/cli.py, version 1
import argparse
from pathlib import Path

from spend.ledger import read_export, totals


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="spend")
    p.add_argument("files", nargs="+", type=Path)
    args = p.parse_args(argv)
    txs = [t for f in args.files for t in read_export(f)]
    spent, refunded = totals(txs)
    print(f"{len(txs)} transactions")
    print(f"spent    {spent:>10,.2f}")
    print(f"refunded {refunded:>10,.2f}")
    print(f"net      {spent - refunded:>10,.2f}")
    return 0
```

```bash
uv run spend exports/2026-10.csv
```

```text
9 transactions
spent        251.93
refunded      54.99
net          196.94
```

It works on a clean file. Given both exports, it stops at the first row it cannot parse with `decimal.InvalidOperation: [<class 'decimal.ConversionSyntax'>]`, and even without that row it would count the overlapping days twice and add dollars to euros. Version 3 deals with all three.

### Version 2: categories and a monthly summary

Categories come from a TOML file, so they can change without touching the code. Each category has a list of regular expressions; single-quoted TOML strings are literal, so `\b` (a word boundary, which keeps `LIDL` from matching inside another word) needs no doubled backslash:

```toml
# rules.toml
# Regular expressions, matched case-insensitively against
# the description. The first category that matches wins.
[categories]
groceries = ['\bLIDL\b', 'BILLA', 'KAUFLAND']
transport = ['\bUBER\b', 'SHELL', 'METRO']
eating-out = ['RESTAURANT', 'CAFE', 'PIZZ']
subscriptions = ['NETFLIX', 'SPOTIFY', 'GITHUB']
shopping = ['AMAZON', 'DECATHLON']
```

The new module compiles the patterns once, finds the first that matches, and groups the transactions. `defaultdict(list)` groups by month without checking whether a key exists, `defaultdict(Decimal)` starts each category sum at `Decimal('0')`, and a `Counter` counts the rows. A refund falls in the same category as the purchase (both match `AMAZON`), so it reduces that category's total instead of appearing as income:

```python
# src/spend/summary.py
"""Categorise transactions and total them by month."""

import re
import tomllib
from collections import Counter, defaultdict
from collections.abc import Iterable
from decimal import Decimal
from pathlib import Path

from spend.ledger import Transaction

type Rules = list[tuple[str, re.Pattern[str]]]
type Row = tuple[str, int, Decimal]  # category, count, sum


def load_rules(path: Path) -> Rules:
    with path.open("rb") as f:
        table = tomllib.load(f).get("categories", {})
    if not isinstance(table, dict):
        raise ValueError("categories must be a table")
    rules: Rules = []
    for name, patterns in table.items():
        if not isinstance(patterns, list) or not all(
            isinstance(p, str) for p in patterns
        ):
            raise ValueError(f"{name}: expected list[str]")
        for pattern in patterns:
            rules.append(
                (name, re.compile(pattern, re.IGNORECASE))
            )
    return rules


def categorize(description: str, rules: Rules) -> str:
    for name, pattern in rules:
        if pattern.search(description):
            return name
    return "other"


def by_month(
    txs: Iterable[Transaction],
) -> dict[str, list[Transaction]]:
    months: defaultdict[str, list[Transaction]]
    months = defaultdict(list)
    for tx in txs:
        months[f"{tx.day:%Y-%m}"].append(tx)
    return dict(sorted(months.items()))


def by_category(
    txs: Iterable[Transaction], rules: Rules
) -> list[Row]:
    sums: defaultdict[str, Decimal] = defaultdict(Decimal)
    counts: Counter[str] = Counter()
    for tx in txs:
        name = categorize(tx.description, rules)
        sums[name] += tx.amount
        counts[name] += 1
    rows = [
        (name, counts[name], sums[name]) for name in sums
    ]
    return sorted(
        rows, key=lambda row: row[2], reverse=True
    )


def format_month(month: str, rows: list[Row]) -> str:
    lines = [month]
    for name, count, amount in rows:
        lines.append(
            f"  {name:<14}{count:>3}{amount:>11,.2f}"
        )
    total = sum((amount for *_, amount in rows), Decimal(0))
    lines.append(f"  {'total':<17}{total:>11,.2f}")
    return "\n".join(lines)
```

`load_rules` lets errors propagate: `tomllib.TOMLDecodeError` for broken TOML and `re.PatternError` for a broken pattern, which the final command line reports. In the second version, `main` gains a `--rules` option and prints one block per month:

```python
# src/spend/cli.py, version 2
import argparse
from pathlib import Path

from spend.ledger import read_export
from spend.summary import (
    by_category,
    by_month,
    format_month,
    load_rules,
)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="spend")
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument(
        "--rules", type=Path, default="rules.toml"
    )
    args = p.parse_args(argv)
    rules = load_rules(args.rules)
    txs = [t for f in args.files for t in read_export(f)]
    for month, in_month in by_month(txs).items():
        rows = by_category(in_month, rules)
        print(format_month(month, rows))
    return 0
```

```bash
uv run spend exports/2026-10.csv
```

```text
2026-10
  transport       1      61.00
  groceries       2      60.65
  subscriptions   1      13.99
  eating-out      1       7.80
  shopping        2       0.00
  total                 143.44
2026-11
  groceries       1      41.10
  transport       1      12.40
  total                  53.50
```

The `shopping` line shows the purchase and its refund cancelling out.

### Version 3: real-world exports and foreign currencies

Now the parser has to cope with whatever the bank produces. `parse_row` turns one row into a `Transaction` or raises `ValueError` with a message for a person; `read_export` catches it, records a `Problem` with the file name and `reader.line_num`, and carries on. Blank descriptions and currencies get defaults; a missing column makes the whole file a problem.

Duplicates need care. Two identical rows in one export are two purchases, but a row that appears in the October and the November export is one purchase downloaded twice. So `merge` counts each transaction per export and keeps a row only while this export has more copies of it than any earlier export had; `Counter`'s `|=` keeps the larger of two counts. For that to work, two transactions must compare equal whatever file they came from: the new `source` field is declared with `compare=False`, which leaves it out of `__eq__` and `__hash__`.

```python
# src/spend/ledger.py
"""Read bank CSV exports into transactions."""

import csv
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

COLUMNS = {"date", "description", "amount", "currency"}


@dataclass(frozen=True, slots=True)
class Transaction:
    day: date
    description: str
    amount: Decimal  # > 0 spent, < 0 refunded
    currency: str
    source: str = field(default="", compare=False)


@dataclass(frozen=True, slots=True)
class Problem:
    where: str
    message: str


def parse_row(
    row: Mapping[str, str | None], home: str, where: str
) -> Transaction:
    def get(name: str) -> str:
        return (row.get(name) or "").strip()

    if not get("date") or not get("amount"):
        raise ValueError("missing date or amount")
    try:
        day = date.fromisoformat(get("date"))
    except ValueError:
        msg = f"bad date {get('date')!r}"
        raise ValueError(msg) from None
    try:
        amount = Decimal(get("amount"))
    except InvalidOperation:
        msg = f"bad amount {get('amount')!r}"
        raise ValueError(msg) from None
    if not amount.is_finite():
        raise ValueError(f"bad amount {get('amount')!r}")
    return Transaction(
        day,
        get("description") or "(no description)",
        amount,
        get("currency").upper() or home,
        where,
    )


def read_export(
    path: Path, home: str
) -> tuple[list[Transaction], list[Problem]]:
    txs: list[Transaction] = []
    problems: list[Problem] = []
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = COLUMNS - set(reader.fieldnames or [])
        if missing:
            cols = ", ".join(sorted(missing))
            problems.append(
                Problem(path.name, f"no {cols}")
            )
            return txs, problems
        for row in reader:
            where = f"{path.name}:{reader.line_num}"
            try:
                txs.append(parse_row(row, home, where))
            except ValueError as e:
                problems.append(Problem(where, str(e)))
    return txs, problems


def merge(
    exports: Iterable[list[Transaction]],
) -> tuple[list[Transaction], list[Problem]]:
    """Combine exports whose date ranges may overlap.

    A row is a duplicate when an earlier export already
    holds as many copies of it as this export has so far.
    """
    kept: list[Transaction] = []
    problems: list[Problem] = []
    seen: Counter[Transaction] = Counter()
    for txs in exports:
        here: Counter[Transaction] = Counter()
        for tx in txs:
            here[tx] += 1
            if here[tx] <= seen[tx]:
                problems.append(
                    Problem(tx.source, "duplicate")
                )
            else:
                kept.append(tx)
        seen |= here  # keep the larger count of each row
    return kept, problems


def load(
    paths: Iterable[Path], home: str
) -> tuple[list[Transaction], list[Problem]]:
    exports: list[list[Transaction]] = []
    problems: list[Problem] = []
    for path in paths:
        txs, bad = read_export(path, home)
        exports.append(txs)
        problems += bad
    kept, duplicates = merge(exports)
    return kept, problems + duplicates


def totals(
    txs: Iterable[Transaction],
) -> tuple[Decimal, Decimal]:
    """Return (spent, refunded) as positive amounts."""
    spent = refunded = Decimal(0)
    for tx in txs:
        if tx.amount >= 0:
            spent += tx.amount
        else:
            refunded -= tx.amount
    return spent, refunded
```

Foreign amounts need a rate for the day of the purchase. `Rates` asks an HTTP API, caches each `(currency, day)` pair, and retries connection errors, `429` and `5xx` answers with exponential backoff (Chapter 13). Other errors, and answers that are not the expected JSON, raise `RatesError` at once. Three details matter:

- `r.json(parse_float=Decimal)` passes the option on to `json.loads`, so the rate `0.8612` is read as `Decimal('0.8612')` and never becomes a float.
- `quantize(CENT)` rounds the converted amount to cents, using `Decimal`'s default `ROUND_HALF_EVEN`.
- `sleep` is a parameter, so the tests run without waiting and can check the delays. There is no jitter, because jitter matters when many clients retry together, and this is one job a month.

```python
# src/spend/rates.py
"""Exchange rates from an HTTP API, with retries."""

import logging
import time
from collections.abc import Callable, Iterable
from dataclasses import replace
from datetime import date
from decimal import Decimal

import httpx

from spend.ledger import Transaction

log = logging.getLogger(__name__)
RETRY = {429, 500, 502, 503, 504}
CENT = Decimal("0.01")


class RatesError(Exception):
    pass


class Rates:
    """GET /2026-11-06?from=USD&to=EUR answers with
    {"rates": {"EUR": 0.8612}}, one unit of USD in EUR."""

    def __init__(
        self,
        client: httpx.Client,
        home: str,
        *,
        attempts: int = 4,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.client = client
        self.home = home
        self.attempts = attempts
        self.sleep = sleep
        self.cache: dict[tuple[str, date], Decimal] = {}

    def rate(self, currency: str, day: date) -> Decimal:
        key = (currency, day)
        if key not in self.cache:
            self.cache[key] = self.fetch(currency, day)
        return self.cache[key]

    def fetch(self, currency: str, day: date) -> Decimal:
        what = f"{currency}->{self.home} on {day}"
        params = {"from": currency, "to": self.home}
        error = ""
        for attempt in range(1, self.attempts + 1):
            if attempt > 1:
                delay = 0.5 * 2 ** (attempt - 1)
                log.warning(
                    "%s: %s, retry in %ss",
                    what,
                    error,
                    delay,
                )
                self.sleep(delay)
            try:
                r = self.client.get(
                    f"/{day}", params=params
                )
            except httpx.TransportError as e:
                error = type(e).__name__
                continue
            if r.status_code in RETRY:
                error = f"HTTP {r.status_code}"
                continue
            if r.is_error:
                raise RatesError(
                    f"{what}: HTTP {r.status_code}"
                )
            try:
                data = r.json(parse_float=Decimal)
                raw = data["rates"][self.home]
                if isinstance(raw, bool):
                    raise TypeError("boolean rate")
                rate = Decimal(raw)
                if not rate.is_finite() or rate <= 0:
                    raise ValueError("non-positive rate")
                return rate
            except (
                ValueError,
                LookupError,
                TypeError,
                ArithmeticError,
            ) as e:
                raise RatesError(
                    f"{what}: bad response"
                ) from e
        raise RatesError(f"{what}: {error}, gave up")


def to_home(
    txs: Iterable[Transaction], rates: Rates
) -> list[Transaction]:
    """Convert foreign rows to the home currency."""
    out: list[Transaction] = []
    for tx in txs:
        if tx.currency != rates.home:
            rate = rates.rate(tx.currency, tx.day)
            amount = (tx.amount * rate).quantize(CENT)
            tx = replace(
                tx, amount=amount, currency=rates.home
            )
        out.append(tx)
    return out
```

Point `--rates-url` (next section) at your provider and adapt the URL and the JSON lookup in `fetch` to its format. To try the project without an account anywhere, this stand-in serves fixed rates, and fails its first request so that you can see a retry:

```python
# dev/rates_server.py
"""A stand-in exchange-rate API on http://127.0.0.1:8765.

The first request fails with 503, to show the retries.
"""

from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

TO_EUR = {"USD": "0.8612", "GBP": "1.1490"}
requests = 0


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        global requests
        requests += 1
        query = parse_qs(urlsplit(self.path).query)
        rate = TO_EUR.get(query.get("from", [""])[0])
        if requests == 1 or rate is None:
            self.send_response(
                503 if requests == 1 else 404
            )
            self.end_headers()
            return
        body = f'{{"rates": {{"EUR": {rate}}}}}'.encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)


HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
```

### Version 4: the monthly report

The report is HTML, and descriptions come from the bank, so every value must be escaped: a shop called `PIZZA <NAPOLI>` must not become a tag. A t-string keeps the literal parts and the values apart, and `render` escapes only the values. Two kinds of value are markup already and must not be escaped twice: a nested `Template` and a list of templates, which is how the table rows are built. A format spec such as `:,.2f` is applied before escaping. Adjacent t-strings concatenate, which keeps each row within the page width, and `{{` in a t-string is a literal brace, as in an f-string.

```python
# src/spend/report.py
"""The monthly report as a self-contained HTML page."""

import html
from decimal import Decimal
from string.templatelib import Template

from spend.ledger import Problem, Transaction
from spend.summary import Row


def render(template: Template) -> str:
    """Escape every value; nested templates stay markup."""
    out: list[str] = []
    for part in template:
        if isinstance(part, str):
            out.append(part)
        elif isinstance(part.value, Template):
            out.append(render(part.value))
        elif isinstance(part.value, list) and all(
            isinstance(item, Template)
            for item in part.value
        ):
            out.extend(render(item) for item in part.value)
        else:
            val = part.value
            if part.conversion == "r":
                val = repr(val)
            elif part.conversion == "s":
                val = str(val)
            elif part.conversion == "a":
                val = ascii(val)
            text = format(val, part.format_spec)
            out.append(html.escape(text))
    return "".join(out)


def html_report(
    month: str,
    rows: list[Row],
    largest: list[Transaction],
    problems: list[Problem],
) -> str:
    total = sum((amount for *_, amount in rows), Decimal(0))
    categories = [
        t"<tr><td>{name}<td class=n>{count}"
        t"<td class=n>{amount:,.2f}\n"
        for name, count, amount in rows
    ]
    biggest = [
        t"<tr><td>{tx.day}<td>{tx.description}"
        t"<td class=n>{tx.amount:,.2f}\n"
        for tx in largest
    ]
    issues = [
        t"<li>{p.where}: {p.message}\n" for p in problems
    ]
    return render(t"""<!doctype html>
<html lang=en><meta charset=utf-8>
<title>Spending {month}</title>
<style>td{{padding:2px 8px}} .n{{text-align:right}}</style>
<h1>Spending in {month}</h1>
<table>
<tr><th>Category<th>Count<th>Amount
{categories}<tr><th>Total<td><th class=n>{total:,.2f}
</table>
<h2>Largest transactions</h2>
<table>
{biggest}</table>
<h2>Problems in the exports</h2>
<ul>
{issues}</ul>
""")
```

The final command line puts everything together. `--month` is checked by an `argparse` type function, and defaults to the previous month, which is what a scheduled run on the first of the month wants. Only that month's rows are converted, so the API sees a handful of requests. Problems are logged as warnings on stderr, the summary goes to stdout, and expected failures become a one-line error and exit code 1 instead of a traceback. `transport` is a parameter for the tests; normal runs leave it as `None`, which means httpx's default transport.

```python
# src/spend/cli.py
"""spend: monthly spending reports from bank CSV exports."""

import argparse
import logging
import os
import re
import tomllib
from datetime import date, timedelta
from pathlib import Path

import httpx

from spend.ledger import load
from spend.rates import Rates, RatesError, to_home
from spend.report import html_report
from spend.summary import (
    by_category,
    format_month,
    load_rules,
)

log = logging.getLogger("spend")
RATES_URL = "http://127.0.0.1:8765"


def month(text: str) -> str:
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text):
        raise argparse.ArgumentTypeError(
            f"not YYYY-MM: {text}"
        )
    return text


def previous_month(today: date) -> str:
    last_day = today.replace(day=1) - timedelta(days=1)
    return f"{last_day:%Y-%m}"


def parse_args(
    argv: list[str] | None,
) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="spend")
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument(
        "--rules", type=Path, default="rules.toml"
    )
    p.add_argument(
        "--month", type=month, help="default: last"
    )
    p.add_argument("--home", default="EUR")
    p.add_argument("--html", type=Path, metavar="PATH")
    p.add_argument(
        "--rates-url",
        default=os.environ.get(
            "SPEND_RATES_URL", RATES_URL
        ),
    )
    return p.parse_args(argv)


def main(
    argv: list[str] | None = None,
    transport: httpx.BaseTransport | None = None,
) -> int:
    args = parse_args(argv)
    logging.basicConfig(format="%(levelname)s %(message)s")
    period = args.month or previous_month(date.today())
    home = args.home.upper()
    try:
        rules = load_rules(args.rules)
        txs, problems = load(args.files, home)
        for p in problems:
            log.warning("%s: %s", p.where, p.message)
        txs = [t for t in txs if f"{t.day:%Y-%m}" == period]
        with httpx.Client(
            base_url=args.rates_url, transport=transport
        ) as client:
            txs = to_home(txs, Rates(client, home))
        rows = by_category(txs, rules)
        print(format_month(period, rows))
        if args.html:
            spent = [t for t in txs if t.amount > 0]
            largest = sorted(
                spent, key=lambda t: t.amount, reverse=True
            )[:5]
            page = html_report(
                period, rows, largest, problems
            )
            args.html.parent.mkdir(
                parents=True, exist_ok=True
            )
            args.html.write_text(page, encoding="utf-8")
            print(f"wrote {args.html}")
    except (
        OSError,
        tomllib.TOMLDecodeError,
        re.PatternError,
        RatesError,
    ) as e:
        log.error("%s", e)
        return 1
    return 0
```

Start the stand-in API in one terminal with `uv run python dev/rates_server.py` and run the report in another. This run was on 18 December 2026, so the default month is November:

```bash
uv run spend exports/*.csv --html report.html
```

```text
WARNING 2026-11.csv:6: bad amount '1,299.00'
WARNING 2026-11.csv:8: missing date or amount
WARNING 2026-11.csv:2: duplicate
WARNING 2026-11.csv:3: duplicate
WARNING USD->EUR on 2026-11-06: HTTP 503, retry in 1.0s
2026-11
  groceries       2     105.40
  transport       2      71.15
  eating-out      3      42.10
  other           1      20.68
  subscriptions   1       8.61
  total                 247.94
wrote report.html
```

The two warnings for `2026-11.csv:2` and `:3` are the overlap with the October export, and the dollar and pound rows were converted (`GITHUB INC` 10.00 USD is 8.61 EUR). The end of `report.html` shows the escaping:

```text
<h2>Largest transactions</h2>
<table>
<tr><td>2026-11-14<td>KAUFLAND 12<td class=n>64.30
<tr><td>2026-11-20<td>SHELL STATION 22<td class=n>58.75
<tr><td>2026-11-02<td>LIDL 1043 SOFIA<td class=n>41.10
<tr><td>2026-11-08<td>PIZZA &lt;NAPOLI&gt;<td class=n>26.50
<tr><td>2026-11-25<td>BOOKSHOP LONDON<td class=n>20.68
</table>
<h2>Problems in the exports</h2>
<ul>
<li>2026-11.csv:6: bad amount &#x27;1,299.00&#x27;
<li>2026-11.csv:8: missing date or amount
<li>2026-11.csv:2: duplicate
<li>2026-11.csv:3: duplicate
</ul>
```

To run it every month, schedule a small script as in Chapter 12. On Linux or macOS, the crontab line runs it at 07:00 on the first day of every month:

```text
# m h dom mon dow  command
0   7 1   *   *    /home/ada/spend/monthly.sh
```

```bash
#!/bin/sh
cd /home/ada/spend || exit 1
exec /home/ada/.local/bin/uv run --frozen spend \
    exports/*.csv --html "reports/$(date +%F).html" \
    >> spend.log 2>&1
```

On Windows, the same with Task Scheduler (PowerShell), where `monthly.cmd` does what the shell script does:

```text
schtasks /Create /TN spend /SC MONTHLY /D 1 /ST 07:00 `
    /TR "C:\tools\spend\monthly.cmd"
```

These two were not run for this book; `schtasks /Run /TN spend` tests a task once. The log keeps the warnings, so a skipped row does not go unnoticed.

### The tests

A fixture in `conftest.py` writes an export with the header row into `tmp_path`. It returns a function, so each test writes the rows it needs:

```python
# tests/conftest.py
from collections.abc import Callable
from pathlib import Path

import pytest

type WriteCsv = Callable[..., Path]


@pytest.fixture
def write_csv(tmp_path: Path) -> WriteCsv:
    """Write a bank export with the usual header row."""

    def write(name: str, *rows: str) -> Path:
        path = tmp_path / name
        lines = ["date,description,amount,currency", *rows]
        path.write_text("\n".join(lines) + "\n")
        return path

    return write
```

The ledger tests cover defaults, every kind of bad row (one parametrized test), a missing column, the overlap rule and refunds. Two properties are better checked by Hypothesis than by examples: the totals do not depend on row order, and merging is order-independent and idempotent, so that adding an export you already loaded changes nothing.

```python
# tests/test_ledger.py
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from spend.ledger import (
    Problem,
    Transaction,
    load,
    merge,
    read_export,
    totals,
)


def tx(amount: str, day: int = 1) -> Transaction:
    return Transaction(
        date(2026, 11, day), "SHOP", Decimal(amount), "EUR"
    )


def test_blank_fields_get_defaults(write_csv):
    path = write_csv("a.csv", "2026-11-03,, -5 ,usd")
    txs, problems = read_export(path, "EUR")
    assert problems == []
    assert txs == [
        Transaction(
            date(2026, 11, 3),
            "(no description)",
            Decimal(-5),
            "USD",
        )
    ]
    assert txs[0].source == "a.csv:2"


@pytest.mark.parametrize(
    "row, message",
    [
        (",X,1.00,EUR", "missing date or amount"),
        ("2026-11-02,X,,EUR", "missing date or amount"),
        ("2026-13-01,X,1,EUR", "bad date '2026-13-01'"),
        (
            '2026-11-02,X,"1,299.00",EUR',
            "bad amount '1,299.00'",
        ),
        ("2026-11-02,X,12 EUR,EUR", "bad amount '12 EUR'"),
    ],
)
def test_bad_rows_are_reported(write_csv, row, message):
    path = write_csv("a.csv", "2026-11-01,OK,1.00,EUR", row)
    txs, problems = read_export(path, "EUR")
    assert len(txs) == 1
    assert problems == [Problem("a.csv:3", message)]


def test_missing_columns(tmp_path: Path):
    path = tmp_path / "x.csv"
    path.write_text("date,amount\n2026-11-01,3\n")
    expected = Problem("x.csv", "no currency, description")
    assert read_export(path, "EUR") == ([], [expected])


def test_overlapping_exports(write_csv):
    oct = write_csv("oct.csv", "2026-11-02,LIDL,41.10,EUR")
    nov = write_csv(
        "nov.csv",
        "2026-11-02,LIDL,41.10,EUR",
        "2026-11-26,CAFE,7.80,EUR",
        "2026-11-26,CAFE,7.80,EUR",
    )
    txs, problems = load([oct, nov], "EUR")
    assert totals(txs) == (Decimal("56.70"), 0)
    assert problems == [Problem("nov.csv:2", "duplicate")]


def test_refunds_are_totalled_apart():
    txs = [tx("54.99"), tx("-54.99"), tx("7.80")]
    assert totals(txs) == (
        Decimal("62.79"),
        Decimal("54.99"),
    )


amounts = st.decimals(-1000, 1000, places=2).map(str)
transactions = st.builds(tx, amounts, st.integers(1, 30))


@given(st.lists(transactions), st.randoms())
def test_totals_ignore_order(txs, random):
    shuffled = txs.copy()
    random.shuffle(shuffled)
    assert totals(shuffled) == totals(txs)


@given(st.lists(transactions), st.lists(transactions))
def test_merge_keeps_the_larger_count(a, b):
    ab, _ = merge([a, b])
    ba, _ = merge([b, a])
    assert (
        Counter(ab)
        == Counter(ba)
        == Counter(a) | Counter(b)
    )


@given(st.lists(transactions), st.lists(transactions))
def test_merging_again_changes_nothing(a, b):
    once, _ = merge([a, b])
    again, _ = merge([once, a, b])
    assert again == once
```

The summary tests use the real `rules.toml`, so a change to a pattern that breaks a known description fails a test:

```python
# tests/test_summary.py
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from spend.ledger import Transaction
from spend.summary import (
    by_category,
    by_month,
    categorize,
    load_rules,
)

RULES = load_rules(Path(__file__).parents[1] / "rules.toml")


@pytest.mark.parametrize(
    "description, category",
    [
        ("LIDL 1043 SOFIA", "groceries"),
        ("Lidl", "groceries"),
        ("CLIDLE SHOP", "other"),  # \b: whole words only
        ("UBER *TRIP", "transport"),
        ("PIZZERIA <NAPOLI>", "eating-out"),
        ("BOOKSHOP LONDON", "other"),
    ],
)
def test_categorize(description, category):
    assert categorize(description, RULES) == category


def test_summaries():
    def tx(
        day: date, text: str, amount: str
    ) -> Transaction:
        return Transaction(
            day, text, Decimal(amount), "EUR"
        )

    txs = [
        tx(date(2026, 11, 2), "LIDL", "41.10"),
        tx(date(2026, 10, 30), "BILLA", "22.45"),
        tx(date(2026, 11, 3), "AMAZON", "54.99"),
        tx(date(2026, 11, 9), "AMAZON REFUND", "-54.99"),
        tx(date(2026, 11, 14), "KAUFLAND", "64.30"),
    ]
    months = by_month(txs)
    assert list(months) == ["2026-10", "2026-11"]
    assert by_category(months["2026-11"], RULES) == [
        ("groceries", 2, Decimal("105.40")),
        ("shopping", 2, Decimal("0.00")),
    ]
```

The rate tests replace the network with `httpx.MockTransport`. `make_rates` takes a list of canned replies, where an exception stands for a connection failure, and records the requests and the delays that `Rates` would have slept:

```python
# tests/test_rates.py
from datetime import date
from decimal import Decimal

import httpx
import pytest

from spend.ledger import Transaction
from spend.rates import Rates, RatesError, to_home

type Reply = httpx.Response | Exception


def make_rates(*replies: Reply):
    """Rates backed by canned replies; records requests
    and the delays it would have slept."""
    queue = list(replies)
    requests: list[httpx.Request] = []
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        reply = queue.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    client = httpx.Client(
        base_url="http://rates.test",
        transport=httpx.MockTransport(handler),
    )
    rates = Rates(client, "EUR", sleep=sleeps.append)
    return rates, requests, sleeps


def ok() -> httpx.Response:
    return httpx.Response(
        200, json={"rates": {"EUR": 0.8612}}
    )


def test_converts_and_caches():
    rates, requests, _ = make_rates(ok())
    day = date(2026, 11, 6)
    txs = [
        Transaction(day, "GITHUB", Decimal("10.00"), "USD"),
        Transaction(day, "AWS", Decimal("3.10"), "USD"),
        Transaction(day, "LIDL", Decimal("9.99"), "EUR"),
    ]
    converted = to_home(txs, rates)
    amounts = [str(t.amount) for t in converted]
    assert amounts == ["8.61", "2.67", "9.99"]
    assert {t.currency for t in converted} == {"EUR"}
    assert len(requests) == 1
    assert requests[0].url == (
        "http://rates.test/2026-11-06?from=USD&to=EUR"
    )


def test_retries_then_succeeds():
    rates, requests, sleeps = make_rates(
        httpx.Response(503),
        httpx.ConnectError("refused"),
        ok(),
    )
    rate = rates.rate("USD", date(2026, 11, 6))
    assert rate == Decimal("0.8612")
    assert len(requests) == 3
    assert sleeps == [1.0, 2.0]


def test_gives_up():
    rates, requests, sleeps = make_rates(
        *[httpx.Response(503) for _ in range(4)]
    )
    with pytest.raises(RatesError, match="503, gave up"):
        rates.rate("USD", date(2026, 11, 6))
    assert len(requests) == 4
    assert sleeps == [1.0, 2.0, 4.0]


@pytest.mark.parametrize(
    "reply, message",
    [
        (httpx.Response(404), "HTTP 404"),
        (
            httpx.Response(200, text="<html>"),
            "bad response",
        ),
        (httpx.Response(200, json={}), "bad response"),
    ],
)
def test_other_failures_are_not_retried(reply, message):
    rates, requests, _ = make_rates(reply)
    with pytest.raises(RatesError, match=message):
        rates.rate("XYZ", date(2026, 11, 6))
    assert len(requests) == 1
```

The command-line tests call `main` with an argument list, as Chapter 12 recommends, and check stdout with `capsys`, log messages with `caplog` and the HTML file directly:

```python
# tests/test_cli.py
from datetime import date

import httpx
import pytest

from spend.cli import main, previous_month


@pytest.mark.parametrize(
    "today, expected",
    [
        (date(2026, 12, 18), "2026-11"),
        (date(2027, 1, 1), "2026-12"),
        (date(2026, 3, 31), "2026-02"),
    ],
)
def test_previous_month(today, expected):
    assert previous_month(today) == expected


def test_rejects_a_bad_month(capsys):
    with pytest.raises(SystemExit):
        main(["--month", "2026-13", "x.csv"])
    assert "not YYYY-MM: 2026-13" in capsys.readouterr().err


def half(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"rates": {"EUR": 0.5}})


def test_monthly_report(write_csv, tmp_path, capsys):
    export = write_csv(
        "nov.csv",
        "2026-10-31,LIDL,9.99,EUR",
        "2026-11-02,LIDL,41.10,EUR",
        "2026-11-06,GITHUB,10.00,USD",
        "2026-11-08,<b>PIZZA</b>,26.50,EUR",
        "x,BAD,1,EUR",
    )
    rules = tmp_path / "rules.toml"
    rules.write_text("[categories]\ngroceries = ['LIDL']\n")
    page = tmp_path / "report.html"
    argv = [str(export), "--rules", str(rules)]
    argv += ["--month", "2026-11", "--html", str(page)]

    assert main(argv, httpx.MockTransport(half)) == 0

    lines = capsys.readouterr().out.splitlines()
    assert lines[:4] == [
        "2026-11",
        "  groceries       1      41.10",
        "  other           2      31.50",
        "  total                  72.60",
    ]
    html = page.read_text(encoding="utf-8")
    assert "&lt;b&gt;PIZZA&lt;/b&gt;" in html
    assert "<b>" not in html
    assert "bad date &#x27;x&#x27;" in html


def test_rate_failure_exits_1(
    write_csv, tmp_path, caplog
):
    rules = tmp_path / "rules.toml"
    rules.write_text("[categories]\n", encoding="utf-8")
    export = write_csv("a.csv", "2026-11-06,GITHUB,10,USD")
    transport = httpx.MockTransport(
        lambda request: httpx.Response(404)
    )
    argv = [
        str(export),
        "--rules",
        str(rules),
        "--month",
        "2026-11",
    ]
    assert main(argv, transport) == 1
    assert "USD->EUR on 2026-11-06: HTTP 404" in caplog.text
```

```bash
uv run pytest
```

```text
collected 31 items

tests\test_cli.py ......                             [ 19%]
tests\test_ledger.py ............                    [ 58%]
tests\test_rates.py ......                           [ 77%]
tests\test_summary.py .......                        [100%]

=================== 31 passed in 0.98s ====================
```

The linters and the type checker are clean as well:

```bash
uv run ruff format --check src tests dev
uv run ruff check src tests dev
uv run pyright src tests dev
```

```text
12 files already formatted
All checks passed!
0 errors, 0 warnings, 0 informations
```

### Extend it

1. Real exports rarely use these column names, nor ISO dates or a dot for decimals. Add a `[columns]` table to `rules.toml` that maps your bank's headers to the four fields, with a date format for `datetime.strptime`, and test it with a parametrized export.
2. Many banks give every transaction an ID. If yours does, use it for duplicate detection instead of comparing whole rows, and keep the current rule as a fallback.
3. Honour the `Retry-After` header of a `429` answer in `Rates.fetch`, and test it with `MockTransport`.
4. Cache the exchange rates on disk (a JSON file keyed by currency and day, Chapter 11), so that re-running a report makes no requests at all.
5. Add a comparison with the previous month to the report: the change per category, as an amount and a percentage.
6. Replace `argparse` with Typer (Chapter 12), and add a `spend check` command that only reports problems, with exit code 1 if there are any, for use before the monthly run.

## Project 3: The Bookmarks API, Production-Ready

Chapters 16 to 20 built the Bookmarks API one piece at a time: routers and Pydantic models (16), the database and Alembic (17), dependencies, authentication and error bodies (18), the lifespan, the dead-link checker, the live feed and the test suite (19), and the Docker image, Compose file and CI workflow (20). Each chapter changed a few files and showed only those. This project puts the pieces into one repository, makes them agree with each other, and proves it: the migrations build the schema the models describe, the whole test suite runs against PostgreSQL, and a script drives a running server through every feature.

The chapters already explained most of the code, so this section does not reprint it. It gives the layout with the chapter that explains each file, prints in full only the files that are new or had to change, and then shows the commands and their real output.

### What you will build

- `POST /auth/register`, `POST /auth/token` (OAuth2 password flow, JWT), `GET /auth/me`, and `GET /auth/users` for admins.
- `POST /bookmarks`, `GET /bookmarks`, `GET /bookmarks/{id}`, `DELETE /bookmarks/{id}`, scoped to the owner (an admin can open any bookmark by id).
- A dead-link checker: every new bookmark is queued, four worker tasks send a `HEAD` request (falling back to `GET` on 405) and store `link_ok` and `checked_at`. `POST /bookmarks/check-links` re-queues all of the user's bookmarks.
- A live feed per user: `created` and `checked` events over a WebSocket (`/bookmarks/feed`) and over server-sent events (`/bookmarks/events`), authenticated with `?token=`.
- Problem-details error bodies (`application/problem+json`), JSON logs with a request id that follows a job into the checker, `/health` and `/ready`.
- Alembic migrations, settings from the environment, `.env` or mounted secrets, a two-stage Docker image, Compose with a migration step, and a CI workflow.

### The layout

Copy `app/` and `tests/` from the end of Chapter 19, and the deployment files from Chapter 20. The comment after each file says where it is explained; "changed" and "new" files are printed below.

```text
bookmarks/
├── pyproject.toml          changed: tool configuration
├── uv.lock                 uv lock (Chapter 20)
├── alembic.ini             changed: post-write hooks
├── .env.example            changed: variable names
├── .gitignore              new
├── .dockerignore           Chapter 20
├── Dockerfile              Chapter 20, CMD changed
├── compose.yaml            Chapter 20
├── .github/workflows/
│   └── ci.yml              Chapter 20, Postgres added
├── smoke.py                new: drives a live server
├── app/
│   ├── config.py           changed: Chapters 18-20 merged
│   ├── database.py         Chapters 17 and 19
│   ├── orm.py              Chapters 17 and 19
│   ├── models.py           Chapters 16-19, dead code gone
│   ├── errors.py           Chapter 18
│   ├── security.py         Chapters 18 and 19
│   ├── logs.py             Chapter 19
│   ├── feed.py             Chapter 19
│   ├── links.py            Chapter 19
│   ├── main.py             Chapters 18 and 19
│   └── routers/
│       ├── auth.py         Chapter 18
│       └── bookmarks.py    Chapters 16-19
├── migrations/
│   ├── env.py              changed
│   ├── script.py.mako      from alembic init (Chapter 17)
│   └── versions/
│       ├── ea4f46488cd2_create_tables.py         Ch. 17
│       ├── c6f2bcbf1723_add_is_read_rename_notes.py
│       ├── 77318e40fd3d_add_password_and_role.py Ch. 18
│       └── 5647212b7c0b_add_link_check_columns.py new
└── tests/
    ├── conftest.py         changed: schema from Alembic
    ├── test_auth.py        Chapter 19, one line rewrapped
    ├── test_bookmarks.py   Chapter 19
    └── test_live.py        Chapter 19
```

The second migration, `c6f2bcbf1723`, is the rename from Chapter 17. Apart from the files marked changed, the only edit to the chapters' code is mechanical: with `line-length = 60`, `ruff format` rewraps the imports and calls that the chapters wrapped by hand, and `ruff check --fix` sorts the imports. Behaviour is unchanged. Both `__init__.py` files are empty, and `app/models.py` loses the `Bookmark` dataclass that Chapter 17 said to delete once the ORM class replaced it.

### Setting up the project

```bash
uv init --bare --python 3.15 bookmarks
cd bookmarks
uv add alembic aiosqlite asyncpg "fastapi[standard]" \
    "pwdlib[argon2]" pydantic-settings pyjwt \
    "sqlalchemy[asyncio]"
uv add --dev pyright pytest pytest-asyncio ruff
```

`--bare` writes only `pyproject.toml`: no sample code, no README, no `authors`. The project is an application, not a library, so it has no build system and `pythonpath = ["."]` lets the tests import `app`. Pyright also checks the migrations and the smoke script. The one ruff exception is `E402` in `conftest.py`, which must set environment variables before it imports the app, since `app.main` reads the settings at import time. The whole file:

```toml
# pyproject.toml
[project]
name = "bookmarks"
version = "0.3.0"
requires-python = ">=3.15"
dependencies = [
    "aiosqlite>=0.22.1",
    "alembic>=1.20.1",
    "asyncpg>=0.32.0",
    "fastapi[standard]>=0.168.3",
    "pwdlib[argon2]>=0.4.2",
    "pydantic-settings>=2.16.4",
    "pyjwt>=2.15.1",
    "sqlalchemy[asyncio]>=2.1.10",
]

[dependency-groups]
dev = [
    "pyright>=1.1.414",
    "pytest>=9.2.0",
    "pytest-asyncio>=1.5.0",
    "ruff>=0.17.8",
]

[tool.ruff]
line-length = 60

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]

[tool.ruff.lint.per-file-ignores]
# conftest sets environment variables before importing app
"tests/conftest.py" = ["E402"]

[tool.pyright]
include = ["app", "migrations", "tests", "smoke.py"]

[tool.pytest]
pythonpath = ["."]
testpaths = ["tests"]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
```

A four-line `.gitignore` keeps out `.venv/`, `.env`, `*.db` and `__pycache__/`.

### Project 3 updates over the chapters

Chapters 19 and 20 already carry the merged `Settings`, the `BOOKMARKS_DATABASE_URL` names in `.env.example`, the `link_ok`/`checked_at` migration, the single-worker `Dockerfile` with `--no-access-log`, and the PostgreSQL service container in `ci.yml`. What Project 3 adds or tightens on top of those chapters is summarized below: `app/config.py` moves `secrets_dir` into `model_config` (so `Settings()` needs only one `# pyright: ignore[reportCallIssue]`), `migrations/env.py` passes `disable_existing_loggers=False`, `alembic.ini` adds ruff post-write hooks, `tests/conftest.py` builds the schema from Alembic and runs `alembic check`, and `smoke.py` exercises a live server end to end.

```python
# app/config.py
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends
from pydantic import SecretStr
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)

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

**One database URL.** `migrations/env.py` reads the URL from the same `get_settings()` object as the app (matching `BOOKMARKS_DATABASE_URL` in Chapter 20's `.env.example`), which also means `alembic` reads `.env` like the server does. The `%` doubling is the `configparser` rule from Chapter 17. Below this top part come the async template's functions with its comments deleted, `connectable` renamed to `engine`, and `run_migrations_online()` folded into the last line, `asyncio.run(run_async_migrations())`:

```python
# migrations/env.py (top)
import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.config import get_settings
from app.orm import Base

config = context.config
if config.config_file_name is not None:
    # Keep the app's loggers working when tests migrate.
    fileConfig(
        config.config_file_name,
        disable_existing_loggers=False,
    )

target_metadata = Base.metadata
url = get_settings().database_url
config.set_main_option(
    "sqlalchemy.url", url.replace("%", "%%")
)
```

`disable_existing_loggers=False` matters as soon as the tests run migrations (below). `logging.config.fileConfig` defaults to `True`, which switches off every logger that already exists, including `app.links` and `app.requests`. With the default, two tests failed: the dead-link warning and the request-log record never reached `caplog`.

In `alembic.ini`, the placeholder `sqlalchemy.url` line is deleted, and the post-write hooks run ruff on every new migration, format first so that `check --fix` sees the final lines. The rest of the file is the template's logging configuration, unchanged:

```text
# alembic.ini (top)
[alembic]
script_location = %(here)s/migrations
prepend_sys_path = .
path_separator = os
# sqlalchemy.url is set by env.py from the app settings

[post_write_hooks]
hooks = ruff_format, ruff_fix
ruff_format.type = module
ruff_format.module = ruff
ruff_format.options = format REVISION_SCRIPT_FILENAME
ruff_fix.type = module
ruff_fix.module = ruff
ruff_fix.options = check --fix REVISION_SCRIPT_FILENAME
```

**The link-check migration.** Chapter 19 created and tested the migration for `link_ok` and `checked_at` (while its unit-test fixture used `create_all`). Autogenerate finds exactly the two columns:

```bash
uv run alembic revision --autogenerate \
    -m "add link check columns"
```

```text
Detected added column 'bookmarks.link_ok'
Detected added column 'bookmarks.checked_at'
```

Those are the relevant log lines, prefix cut. The post-write hooks formatted the file and modernised the generated `Union[...]` annotations. `ruff check` then still reported two `E501` errors, both on the `# ### commands auto generated by Alembic - please adjust! ###` marker comments, which are wider than 60 columns. They mark the parts autogenerate wrote, for you to review; once reviewed they can go. The final file:

```python
# versions/5647212b7c0b_add_link_check_columns.py
"""add link check columns

Revision ID: 5647212b7c0b
Revises: 77318e40fd3d
Create Date: 2026-12-18 01:54:46.168414

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5647212b7c0b"
down_revision: str | Sequence[str] | None = "77318e40fd3d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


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


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("bookmarks", "checked_at")
    op.drop_column("bookmarks", "link_ok")
```

Both columns are nullable, so the migration is safe on a table that already has rows: old bookmarks read as "not checked yet". The first three migration files got the same treatment (ruff, markers deleted) and are otherwise as Chapters 17 and 18 generated them.

**Tests that use the migrations.** The tests built their schema with `Base.metadata.create_all`, which is how the missing migration slipped through. The session fixture in `tests/conftest.py` now builds it with Alembic and then runs `alembic check`, so the test run fails whenever a model changes without a migration. Only the top of the file changed; the fixtures below `schema` are Chapter 19's:

```python
# tests/conftest.py (top)
import os
from collections.abc import AsyncIterator, Callable

import httpx
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.ext.asyncio import (
    AsyncConnection,
    async_sessionmaker,
    create_async_engine,
)

os.environ["BOOKMARKS_ENVIRONMENT"] = "test"
os.environ["BOOKMARKS_JWT_SECRET"] = "test-secret-" * 3
DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://app:secret@localhost/app_test",
)
os.environ["BOOKMARKS_DATABASE_URL"] = DB_URL

from app.database import Sessions
from app.feed import Feed
from app.links import LinkChecker
from app.main import app
from app.orm import Bookmark, User
from app.security import get_current_user, password_hash


@pytest.fixture(scope="session")
def schema() -> None:
    """Build the schema with the migrations, then fail if
    the models have changes that no migration covers."""
    config = Config("alembic.ini")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    command.check(config)
```

`downgrade base` then `upgrade head` also runs every `downgrade()` on each test run, so the way back is tested too. Setting `BOOKMARKS_DATABASE_URL` is how `env.py` finds the test database. `test_live.py` still uses its own SQLite file through `monkeypatch`, as in Chapter 19.

At 60 columns, the f-string in `test_auth.py`'s `login` helper no longer fit on one line, so it now takes two:

```python
# tests/test_auth.py (excerpt)
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
```

**Deployment files.** `.env.example` uses the variable names the settings read. The URL's password must match `POSTGRES_PASSWORD`, and `db` is the Compose service name:

```bash
# .env.example
# Copy to .env and replace every value.
POSTGRES_PASSWORD=secret
BOOKMARKS_DATABASE_URL=postgresql+asyncpg://app:secret@db/app
BOOKMARKS_JWT_SECRET=output-of-secrets.token_hex
BOOKMARKS_ENVIRONMENT=prod
```

As in Chapter 20's `Dockerfile`, the container runs one worker with `--no-access-log` because the live feed and link checker live inside the process (Chapter 19, "Scaling past one process") and Uvicorn's access log would print the `?token=` query string of every WebSocket URL:

```dockerfile
# Dockerfile (end)
# One worker per container: the live feed and the link
# checker live inside the process (Chapter 19). The app
# logs requests itself; Uvicorn's access log would also
# print the ?token= of every WebSocket URL.
CMD ["uvicorn", "app.main:app", "--no-access-log", \
     "--host", "0.0.0.0", "--port", "8000"]
```

As in Chapter 20, CI runs a PostgreSQL service container matching the default `TEST_DATABASE_URL` in `conftest.py` (with `-d app_test` so `pg_isready` checks the right database):

```yaml
# .github/workflows/ci.yml (top)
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
```

### A smoke test for a running server

The test suite runs the app in-process with fakes for the web. `smoke.py` checks the real thing: a server started from the command line, a real database and real HTTP for the link checker. The bookmarks point at the API itself, so the script needs no internet access. `/health` answers `HEAD` with 405, so the checker falls back to `GET` and gets 200; `/missing` is a 404. The `websockets` client comes with `fastapi[standard]`:

```python
# smoke.py
"""Drive a running Bookmarks API end to end."""

import asyncio
import json
import sys
from typing import Any

import httpx
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

API = "http://127.0.0.1:8000"
EMAIL, PASSWORD = "ann@example.com", "correct horse 1"


def summary(body: dict[str, Any]) -> str:
    if "errors" in body:  # 422: one entry per field
        return ", ".join(
            f"{e['loc'][-1]}={e['type']}"
            for e in body["errors"]
        )
    if "detail" in body:  # any other problem body
        return body["detail"]
    if "url" in body:  # a bookmark
        return f"id={body['id']} tags={body['tags']}"
    if "email" in body:  # a user
        return f"id={body['id']} role={body['role']}"
    return json.dumps(body)


def show(r: httpx.Response) -> None:
    method, path = r.request.method, r.url.path
    print(method, path, r.status_code, summary(r.json()))


async def main(api: httpx.AsyncClient) -> None:
    show(await api.get("/ready"))
    user = {"email": EMAIL, "password": PASSWORD}
    show(await api.post("/auth/register", json=user))
    form = {"username": EMAIL, "password": PASSWORD}
    r = await api.post("/auth/token", data=form)
    r.raise_for_status()
    token = r.json()["access_token"]
    api.headers["Authorization"] = f"Bearer {token}"

    ws_base = API.replace("http", "ws", 1)
    feed_url = ws_base + "/bookmarks/feed"
    async with connect(f"{feed_url}?token={token}") as ws:
        expected = 0
        for path in ["/health", "/missing"]:
            body = {
                "url": API + path,
                "title": path[1:],
                "tags": ["Demo", " local "],
            }
            created = await api.post(
                "/bookmarks", json=body
            )
            show(created)
            if created.status_code == 201:
                expected += 2
        q = await api.post("/bookmarks/check-links")
        show(q)
        if q.status_code == 202:
            expected += q.json()["queued"]
        for _ in range(expected):
            raw = await asyncio.wait_for(
                ws.recv(), timeout=10.0
            )
            event = json.loads(raw)
            kind = event["event"]
            bm = event.get("bookmark", event)
            print("feed:", kind, bm["id"], bm["link_ok"])

    try:
        async with connect(f"{feed_url}?token=bad"):
            pass
    except InvalidStatus as exc:
        print("bad token:", exc)
    again = {"url": API + "/health", "title": "Again"}
    show(await api.post("/bookmarks", json=again))
    bad = {"url": "not a url", "title": ""}
    show(await api.post("/bookmarks", json=bad))
    for b in (await api.get("/bookmarks")).json():
        print(b["id"], b["url"], b["link_ok"])


async def run() -> None:
    async with httpx.AsyncClient(base_url=API) as api:
        await main(api)


if __name__ == "__main__":
    API = (
        sys.argv[1] if len(sys.argv) > 1 else API
    ).rstrip("/")
    asyncio.run(run())
```

### Migrate, check, test, run

Create a database and a local `.env` with two lines, `BOOKMARKS_JWT_SECRET=` followed by the output of `python -c "import secrets; print(secrets.token_hex(32))"`, and `BOOKMARKS_DATABASE_URL=postgresql+asyncpg://app:secret@localhost/app`. Then build the schema from an empty database:

```bash
uv run alembic upgrade head
uv run alembic current
```

```text
Running upgrade  -> ea4f46488cd2, create tables
Running upgrade ea4f46488cd2 -> c6f2bcbf1723, add is_read...
Running upgrade c6f2bcbf1723 -> 77318e40fd3d, add password...
Running upgrade 77318e40fd3d -> 5647212b7c0b, add link ch...
5647212b7c0b (head)
```

(The log prefix is cut and long messages are shortened.) `alembic check` against that database reports `No new upgrade operations detected.` The tests need their own database, because the `schema` fixture drops everything in it. Create `app_test`, or point `TEST_DATABASE_URL` at another one:

```bash
uv run ruff format --check .
uv run ruff check .
uv run pyright
uv run pytest -q
```

```text
24 files already formatted
All checks passed!
0 errors, 0 warnings, 0 informations
..........                                           [100%]
10 passed in 1.47s
```

Now start the server, and run the smoke script from a second terminal:

```bash
uv run uvicorn app.main:app
uv run python smoke.py
```

```text
GET /ready 200 {"status": "ready"}
POST /auth/register 201 id=1 role=user
POST /bookmarks 201 id=1 tags=['demo', 'local']
POST /bookmarks 201 id=2 tags=['demo', 'local']
POST /bookmarks/check-links 202 {"queued": 2}
feed: created 1 None
feed: checked 1 True
feed: created 2 None
feed: checked 2 False
feed: checked 1 True
feed: checked 2 False
bad token: server rejected WebSocket connection: HTTP 403
POST /bookmarks 409 You already saved this URL
POST /bookmarks 422 url=url_parsing, title=string_too_short
1 http://127.0.0.1:8000/health True
2 http://127.0.0.1:8000/missing False
```

Every layer shows up. The tags were normalised by the `AfterValidator` (Chapter 16). Each `created` event carries `link_ok: None`, and the `checked` event follows once a worker has finished; with four workers, the order of the last two `checked` lines can differ between runs. The duplicate URL hit the unique constraint and came back as a 409 problem body (Chapters 17 and 18); the invalid body came back as a 422 with one entry per field. The WebSocket with a bad token was refused during the handshake, before `accept()` (Chapter 19).

The server's log shows the other side. Its JSON lines include two `"level": "WARNING", "logger": "app.links"` records, `"msg": "Dead link http://127.0.0.1:8000/missing: HTTP 404"`. The first carries `"request_id": "2f401261b8aa42bf8e8f65dff9028520"`, the same id as the `POST /bookmarks 201` request line that queued the job; the second carries the id of the `check-links` request. When the server was stopped, the lifespan drained the queue and logged `"msg": "stopped"` between `Waiting for application shutdown.` and `Application shutdown complete.` The container path is the same: `cp .env.example .env`, edit the values, and `docker compose up --build` builds the image, starts PostgreSQL, runs `alembic upgrade head` once in the `migrate` service and only then starts the API. `docker compose config` accepts the files; then run `uv run python smoke.py http://127.0.0.1:8000` against the stack.

### Extend it

1. **Bring back `PATCH`.** Chapter 16 had `PATCH /bookmarks/{id}` with `exclude_unset`; the database version never got it, and `BookmarkUpdate` is still in `app/models.py`. Add it with `OwnBookmark`, reuse `get_tags`, re-queue the link check when the URL changes, publish an `updated` event, and test that `{"tags": []}` clears the tags while a body without `tags` keeps them.
2. **Full-text search.** Add `GET /bookmarks?q=...` backed by PostgreSQL: a generated `tsvector` column over title and description with a GIN index, written as a migration (autogenerate will not write the index expression for you), and queried with `websearch_to_tsquery`. Decide what the SQLite test of `test_live.py` should do, since SQLite has no `tsvector`.
3. **Cursor pagination.** Make `GET /bookmarks` return at most `limit` items and a `next` cursor that encodes the last `(created_at, id)`, base64-encoded. Explain in a test why `OFFSET` pagination skips or repeats rows when bookmarks are created or deleted between pages, and why the cursor does not.
4. **Rate-limit logins.** Allow five failed `POST /auth/token` attempts per email and per client IP in 15 minutes, then answer 429 with a `Retry-After` header, as a dependency. Start with an in-process dict, write the tests with a fake clock injected through `dependency_overrides`, then explain why the dict must move to Redis or PostgreSQL before you run more than one container.
5. **An admin CLI with Typer.** Nothing in the API can make a user an admin. Write `bookmarks-admin` (Chapter 12) with `create-admin EMAIL` (asking for the password with `typer.prompt(..., hide_input=True)`), `set-role EMAIL ROLE`, and `rename-tag OLD NEW`, which merges into an existing tag when `NEW` exists, in one transaction. Reuse `Settings`, the ORM and `hash_password`, run each command with `asyncio.run`, and test it with Typer's `CliRunner` against the test database.
6. **Stop server-side request forgery.** The checker fetches any URL a user saves, including `http://127.0.0.1:8000/...` as the smoke test shows, and in a cloud, `http://169.254.169.254/` (Chapter 20's security checklist). Resolve the host with `loop.getaddrinfo`, refuse loopback, private, link-local and reserved addresses with the `ipaddress` module, store `link_ok = False`, and keep the smoke test working through a `BOOKMARKS_ALLOW_PRIVATE_LINKS` setting that is on only in development.

## Companion: the Demo API for Chapter 13

Chapter 13's examples run against this small FastAPI application, so that their output is reproducible without depending on a public API. Save it as `demo_api.py` in a uv project with FastAPI installed (`uv add "fastapi[standard]"`) and start it with:

```bash
uv run uvicorn demo_api:app --port 8000
```

It keeps its state (the retry counters of `/flaky`) in memory, so restart it to repeat the retry examples from the beginning. Chapters 16–18 explain everything it uses.

```python
import asyncio
from collections import Counter

from fastapi import (
    FastAPI,
    Header,
    HTTPException,
    Query,
    Response,
)
from fastapi.responses import (
    HTMLResponse,
    PlainTextResponse,
    StreamingResponse,
)

app = FastAPI()
USERS = [{"id": i, "name": f"user{i}"} for i in range(1, 8)]
attempts = Counter()


@app.get("/users")
def list_users(
    response: Response,
    page: int = Query(1, ge=1),
    per_page: int = Query(3, ge=1),
):
    start = (page - 1) * per_page
    items = USERS[start : start + per_page]
    more = start + per_page < len(USERS)
    if more:
        nxt = f"/users?page={page + 1}&per_page={per_page}"
        response.headers["Link"] = f'<{nxt}>; rel="next"'
    return {"page": page, "items": items, "has_more": more}


@app.get("/users/{user_id}")
def get_user(user_id: int):
    if not 1 <= user_id <= len(USERS):
        raise HTTPException(404, "user not found")
    return USERS[user_id - 1]


@app.get("/events")
def events(cursor: int = 0, limit: int = 4):
    batch = list(range(cursor, min(cursor + limit, 10)))
    nxt = batch[-1] + 1 if batch and batch[-1] < 9 else None
    return {"data": batch, "next_cursor": nxt}


@app.get("/slow")
async def slow(seconds: float = 2):
    await asyncio.sleep(seconds)
    return {"slept": seconds}


@app.get("/flaky/{key}")
def flaky(key: str, response: Response, fails: int = 2):
    attempts[key] += 1
    if attempts[key] <= fails:
        response.status_code = 503
        response.headers["Retry-After"] = "1"
        return {"error": "try again"}
    return {"ok": True, "attempt": attempts[key]}


@app.get("/me")
def me(authorization: str = Header("")):
    if authorization != "Bearer s3cret":
        raise HTTPException(401, "bad token")
    return {"name": "alice"}


@app.get("/download")
def download(mb: int = 5):
    chunk = b"x" * 1024 * 1024
    return StreamingResponse(chunk for _ in range(mb))


@app.get("/books", response_class=HTMLResponse)
def books():
    return """<ul>
<li class="book"><a href="/b/1">Dune</a>
  <span class="price">9.99</span></li>
<li class="book"><a href="/b/2">Emma</a>
  <span class="price">4.50</span></li>
</ul>"""


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    return "User-agent: *\nDisallow: /admin\n"
```

