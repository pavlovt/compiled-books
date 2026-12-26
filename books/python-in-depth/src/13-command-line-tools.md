# Command-Line Tools

Part II continues with the kind of program Python is most often used for outside web servers: a command you run in a terminal, from another script or from a scheduler. This chapter builds the same small tool twice, with the standard library's `argparse` and with Typer, and then covers what turns a script into a tool you can rely on: exit codes and standard streams, logging, running other programs, configuration from the environment, scheduling and installation. It ends with a complete example with subcommands, logging, configuration and tests.

All output in this chapter comes from CPython 3.15.2, Typer 0.29, pydantic-settings 2.16 and uv 0.13 on Windows, with commands typed in a POSIX shell (Git Bash). Help screens are shown as they appear in a 60-column terminal.

## The process interface

A command-line program talks to the world through its arguments, its exit code and three standard streams. Everything else in this chapter is built on them.

### Arguments: `sys.argv`

`sys.argv` is a list of strings: the script name, then each argument as the shell split it. `args.py`:

```python
import sys

print(sys.argv)
```

```text
$ python args.py report.txt --limit 5 "two words"
['args.py', 'report.txt', '--limit', '5', 'two words']
```

The shell removed the quotes and split the line. Every element is a string: `"5"` has to be converted, validated, and reported when it is wrong. That is the work `argparse` and Typer do for you; don't write it by hand beyond a one-off script with a single argument.

> **Coming from JS/TS.** `sys.argv` is `process.argv` without its first element: Node puts the path of `node` in `process.argv[0]` and the script in `[1]`, hence `process.argv.slice(2)`. In Python the arguments start at `sys.argv[1]`. The full command line, interpreter options included, is in `sys.orig_argv`.

### Exit codes

A process ends with an integer exit code: 0 for success, anything else for failure. Shells, CI systems and schedulers look only at this number, so a tool that prints an error and exits with 0 tells them all went well. By convention 1 is a general error and 2 is wrong usage (what `argparse` uses).

`sys.exit(code)` does not stop the interpreter on the spot. It raises **`SystemExit`**, which `except Exception` does not catch (it derives from `BaseException`, Chapter 7), so `finally` blocks and `with` statements still clean up. When it reaches the top, the interpreter exits with its code:

```text
$ python -c "import sys; sys.exit('config file missing')"
config file missing
$ echo $?
1
$ python -c "raise SystemExit(3)"
$ echo $?
3
```

A string is printed to stderr and gives exit code 1; an integer is the code; `None` or no argument means 0. An uncaught exception prints a traceback and also exits with 1. Ctrl+C raises `KeyboardInterrupt`; long-running tools catch it in `main` and return the conventional 130 (128 plus the number of `SIGINT`) instead of printing a traceback.

The idiom used in this chapter keeps the logic in a `main()` that **returns** a code, so tests can call it without exiting:

```python
def main(argv: list[str] | None = None) -> int:
    ...
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

> **Coming from JS/TS.** `sys.exit()` is closer to `throw` than to `process.exit()`: it unwinds the stack and runs cleanup. The hard exit that skips cleanup and buffered output is `os._exit(code)`, and it belongs only in child processes after a fork.

### stdin, stdout and stderr

`sys.stdin`, `sys.stdout` and `sys.stderr` are text file objects (Chapter 11). The rule for a well-behaved tool: **results go to stdout, everything else to stderr**, meaning progress, warnings, errors and logs. Then `tool > out.txt` and `tool | next-tool` capture only the data, and the user still sees the messages. `print(msg, file=sys.stderr)` writes to stderr.

Reading piped input is iterating over `sys.stdin`, which yields lines like a file. `isatty()` tells you whether a stream is an interactive terminal; a filter started with nothing piped in would otherwise wait silently for typing. `upper.py`:

```python
import sys


def main() -> int:
    if sys.stdin.isatty():
        print("usage: upper.py < FILE", file=sys.stderr)
        return 2
    for line in sys.stdin:
        sys.stdout.write(line.upper())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

```text
$ printf 'one\ntwo\n' | python upper.py
ONE
TWO
```

`sys.stdout.isatty()` is how tools decide between colours and tables (terminal) and plain, parseable output (pipe or file). The standard module `fileinput` implements the Unix filter convention: `for line in fileinput.input():` reads the files named in `sys.argv[1:]`, or stdin when there are none.

Two sharp edges:

- **Buffering.** When stdout is a pipe or a file it is block-buffered, so output appears in chunks, out of order with stderr, which is line-buffered. Use `print(..., flush=True)` for progress lines, or `python -u` (`PYTHONUNBUFFERED=1`) when a supervisor reads the output live.
- **Closed pipes.** In `python big.py | head -2`, `head` exits after two lines, the next write fails and Python prints a `BrokenPipeError` traceback. Filters meant for pipelines catch `BrokenPipeError` in `main`, redirect stdout's file descriptor to `os.devnull` (`devnull = os.open(os.devnull, os.O_WRONLY); os.dup2(devnull, sys.stdout.fileno())`), and exit quietly—without redirecting stdout, Python prints `Exception ignored on flushing sys.stdout` when shutting down.

In 3.15 the standard streams use UTF-8 on every platform, because UTF-8 mode is on by default (Chapter 2); with 3.14 on Windows, redirected output uses the active Windows ANSI code page (such as `cp1252`).

## `argparse`

`argparse` is the standard library's argument parser. You describe the arguments; it parses `sys.argv`, converts types, checks choices, generates `--help` and reports mistakes with exit code 2. Here is a small text-statistics tool with two subcommands. `textstat.py`:

```python
import argparse
import json
import sys
from collections import Counter
from pathlib import Path


def read_text(paths: list[Path]) -> str:
    if not paths:
        return sys.stdin.read()
    return "\n".join(p.read_text(encoding="utf-8")
                     for p in paths)


def cmd_count(args: argparse.Namespace) -> int:
    text = read_text(args.files)
    items = text.splitlines() if args.lines else text.split()
    print(len(items))
    return 0


def cmd_top(args: argparse.Namespace) -> int:
    text = read_text(args.files)
    if args.ignore_case:
        text = text.lower()
    top = Counter(text.split()).most_common(args.number)
    if args.format == "json":
        print(json.dumps(dict(top)))
    else:
        for word, n in top:
            print(f"{n:5} {word}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="textstat",
        description="Simple statistics about text.")
    sub = parser.add_subparsers(dest="command",
                                required=True)

    count = sub.add_parser("count", help="count words")
    count.add_argument("files", nargs="*", type=Path)
    unit = count.add_mutually_exclusive_group()
    unit.add_argument("-w", "--words", action="store_true")
    unit.add_argument("-l", "--lines", action="store_true")
    count.set_defaults(func=cmd_count)

    top = sub.add_parser("top", help="most common words")
    top.add_argument("files", nargs="*", type=Path)
    top.add_argument("-n", "--number", type=int, default=3,
                     metavar="N", help="how many")
    top.add_argument("-i", "--ignore-case",
                     action="store_true")
    top.add_argument("--format", choices=["text", "json"],
                     default="text")
    top.set_defaults(func=cmd_top)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
```

The pieces:

- A name without dashes (`"files"`) is a **positional** argument; names with dashes are **options**. The attribute name is the long option with dashes turned into underscores: `--ignore-case` becomes `args.ignore_case`.
- **`type=`** is any callable that takes a string: `int`, `float`, `Path` or your own function. If it raises `ValueError` or `TypeError`, `argparse` reports the value as invalid. **`choices=`** restricts the values; **`default=`** applies when the option is absent (otherwise the value is `None`).
- **`action=`** says what to do when the option appears: `"store_true"` for flags, `"count"` for `-vvv`-style verbosity, `"append"` to collect repeated options into a list, and `argparse.BooleanOptionalAction` for a `--color`/`--no-color` pair.
- **`nargs=`** says how many values an argument takes: `"?"` zero or one, `"*"` any number, `"+"` at least one, or an integer.
- **Subcommands** come from `add_subparsers()`, each with its own parser. `set_defaults(func=...)` stores the handler in the namespace, so `main` dispatches with `args.func(args)`; `required=True` makes a missing command an error.
- A **mutually exclusive group** allows at most one of its options.

Given `poem.txt`:

```text
the cat and the dog
The end
```

the tool works like this:

```text
$ python textstat.py count -l poem.txt
2
$ cat poem.txt | python textstat.py top -i
    3 the
    1 cat
    1 and
$ python textstat.py top -n 2 --format json poem.txt
{"the": 2, "cat": 1}
```

### Help and errors

`-h` and `--help` are added at every level:

```text
$ python textstat.py top --help
usage: textstat top [-h] [-n N] [-i]
                    [--format {text,json}]
                    [files ...]

positional arguments:
  files

options:
  -h, --help            show this help message and exit
  -n, --number N        how many
  -i, --ignore-case
  --format {text,json}
```

Invalid input produces the usage line and an error on stderr, and exit code 2:

```text
$ python textstat.py count -w -l poem.txt
usage: textstat count [-h] [-w | -l] [files ...]
textstat count: error: argument -l/--lines: not allowed with
argument -w/--words
$ echo $?
2
```

(The error is one line; it is wrapped here to fit the page.) `-n two` reports *argument -n/--number: invalid int value: 'two'*, and no command at all reports *the following arguments are required: command*.

Python 3.14 added two `ArgumentParser` parameters. `color=True`, the default, colours help and errors when they go to a terminal; `NO_COLOR` or `PYTHON_COLORS=0` in the environment turns it off, and redirected output is never coloured. `suggest_on_error` suggests the closest valid choice or subcommand for a typo. It was off by default in 3.14 and is **on by default in 3.15**:

```text
$ python textstat.py top --format jsn poem.txt
usage: textstat top [-h] [-n N] [-i]
                    [--format {text,json}]
                    [files ...]
textstat top: error: argument --format: invalid choice:
'jsn', maybe you meant 'json'? (choose from 'text', 'json')
```

`argparse.FileType`, an old way to open files named on the command line, is deprecated since 3.14 (a `PendingDeprecationWarning` for now); use `type=Path` and open the file after parsing, in a `with` block.

Because `main` takes `argv` and returns a code, testing is a function call. `parse_args(None)` reads `sys.argv[1:]`; a list is parsed instead:

```python
>>> from textstat import build_parser, main
>>> args = build_parser().parse_args(
...     ["top", "-n", "2", "poem.txt"])
>>> args.command, args.number, args.format
('top', 2, 'text')
>>> main(["count", "poem.txt"])
7
0
```

A parse error raises `SystemExit(2)`, which a test catches with `pytest.raises(SystemExit)`; `ArgumentParser(exit_on_error=False)` raises `argparse.ArgumentError` instead.

## Typer

Typer builds the parser from the **type hints** of ordinary functions. It is a third-party package (`uv add typer`); version 0.29 depends on Rich for help screens, Pydantic for validation and Shellingham for shell detection, and carries its own copy of Click, the library it was built on. Here is the same tool, reusing `read_text`. `textstat_typer.py`:

```python
# /// script
# requires-python = ">=3.15"
# dependencies = ["typer>=0.29.4"]
# ///
import json
import sys
from collections import Counter
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

def read_text(paths: list[Path]) -> str:
    if not paths:
        return sys.stdin.read()
    return "\n".join(p.read_text(encoding="utf-8")
                     for p in paths)

app = typer.Typer(help="Simple statistics about text.",
                  add_completion=False)
Files = Annotated[
    list[Path] | None,
    typer.Argument(help="Files (default: stdin)."),
]


class Format(StrEnum):
    TEXT = "text"
    JSON = "json"


@app.command()
def count(
    files: Files = None,
    lines: Annotated[
        bool, typer.Option("--lines", "-l")] = False,
) -> None:
    """Count words (or lines)."""
    text = read_text(files or [])
    print(len(text.splitlines() if lines else text.split()))


@app.command()
def top(
    files: Files = None,
    number: Annotated[int, typer.Option(
        "--number", "-n", min=1, help="How many.")] = 3,
    ignore_case: Annotated[bool, typer.Option(
        "--ignore-case", "-i")] = False,
    format: Format = Format.TEXT,
) -> None:
    """Show the most common words."""
    text = read_text(files or [])
    if ignore_case:
        text = text.lower()
    pairs = Counter(text.split()).most_common(number)
    if not pairs:
        print("no words", file=sys.stderr)
        raise typer.Exit(code=1)
    if format is Format.JSON:
        print(json.dumps(dict(pairs)))
    else:
        for word, n in pairs:
            print(f"{n:5} {word}")


if __name__ == "__main__":
    app()
```

The mapping from Python to command line:

- Each function decorated with `@app.command()` is a subcommand named after the function (underscores become dashes), and its docstring is the help text. For a program with a single command, `typer.run(func)` skips the app object.
- A parameter **without a default** is a required positional argument; one **with a default** is an option, `--name`. `Annotated[T, typer.Argument(...)]` or `typer.Option(...)` adds help, short names and constraints such as `min=1` (`Annotated` was covered in Chapter 9).
- The annotation is the type: `int`, `float`, `Path`, `list[...]` for several values, an `Enum` for choices, and `bool` for a flag. A plain `bool` parameter becomes a `--flag/--no-flag` pair; naming only `"--lines"` makes a single flag.
- `raise typer.Exit(code=1)` ends the program with that code; a normal return is 0.

The generated help:

```text
$ python textstat_typer.py top --help

 Usage: textstat_typer.py top [OPTIONS] [files]...

 Show the most common words.

┌─ Arguments ─────────────────────────────────────────────┐
│   files...      <list[Path]>  Files (default: stdin).   │
└─────────────────────────────────────────────────────────┘
┌─ Options ───────────────────────────────────────────────┐
│ --number       -n      <int range>     How many.        │
│                        [x>=1]          [default: 3]     │
│ --ignore-case  -i      <bool>                           │
│ --format               <text|json>     [default: text]  │
│ --help                 <bool>          Show this        │
│                                        message and      │
│                                        exit.            │
└─────────────────────────────────────────────────────────┘
```

This is the plain version Rich prints when output is redirected; in a terminal it adds colour. Without `add_completion=False`, the top-level help also offers `--install-completion` for shell completion. Errors use the same style and exit code 2:

```text
$ python textstat_typer.py top --format xml poem.txt
Usage: textstat_typer.py top [OPTIONS] [files]...
Try 'textstat_typer.py top --help' for help.
┌─ Error ─────────────────────────────────────────────────┐
│ Invalid value for '--format': Value error, 'xml' is not │
│ one of 'text', 'json'.                                  │
└─────────────────────────────────────────────────────────┘
$ printf '' | python textstat_typer.py top
no words
$ echo $?
1
```

> **Coming from JS/TS.** `argparse` plays the role of `node:util`'s `parseArgs` or commander. Typer is closer to libraries that derive a CLI from TypeScript types, except that Python's annotations exist at run time, so there is no code generation or schema: Typer reads the signature with `inspect`.

**Testing.** `typer.testing.CliRunner` invokes the app in the same process with fake streams, takes stdin as `input=` and records the output and exit code. `test_textstat.py`:

```python
from typer.testing import CliRunner

from textstat_typer import app

runner = CliRunner()


def test_top():
    result = runner.invoke(
        app, ["top", "-n", "1"], input="b a b\n")
    assert result.exit_code == 0
    assert result.output == "    2 b\n"
    result = runner.invoke(app, ["top"], input="")
    assert result.exit_code == 1
    assert "no words" in result.output
```

```text
$ python -m pytest -q test_textstat.py
.                                                    [100%]
1 passed in 0.26s
```

`result.output` holds stdout and stderr interleaved; `result.stdout` and `result.stderr` hold them separately. If the command raises an unexpected exception, the exit code is 1 and `result.exception` holds the exception.

### Single-file scripts

The comment block at the top of `textstat_typer.py` is **inline script metadata** (PEP 723). It declares the script's dependencies, and `uv add --script textstat_typer.py typer` writes it for you. Plain `python` ignores it; `uv run` reads it, builds a cached environment with Typer and runs the script there, with no project and no manual install:

```text
$ uv run textstat_typer.py top -n 1 poem.txt
    2 the
```

### `argparse` or Typer?

Choose **`argparse`** when the tool must run with nothing but the standard library: a script copied to servers, a CLI inside a library that should not add dependencies, a CI helper run by the system Python. It is verbose but stable, and 3.14 and 3.15 made its output friendlier. Choose **Typer** for applications and projects that already have dependencies: less code, parameters your type checker understands, better help and a test runner. Its cost is about a dozen installed packages and some start-up time; with uv and inline metadata the dependency is rarely a practical problem.

## Logging

`print` is for a program's output; **`logging`** is for messages about what the program is doing. Every message gets a level and a source, the user chooses how much to see, and the same code can write to the console, a file or a log collector without changes.

### Loggers, levels and `basicConfig`

Each module creates a logger and logs through it. `logdemo.py`:

```python
import logging

log = logging.getLogger("sync.worker")

log.info("not shown: no configuration yet")
log.warning("last resort: %d files skipped", 2)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s "
           "%(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
log.debug("below INFO, dropped")
log.info("copied %s files", 12)
try:
    {}["path"]
except KeyError:
    log.exception("lookup failed")
```

```text
$ python logdemo.py
last resort: 2 files skipped
21:06:42 INFO    sync.worker: copied 12 files
21:06:42 ERROR   sync.worker: lookup failed
Traceback (most recent call last):
  File "...\logdemo.py", line 17, in <module>
    {}["path"]
    ~~^^^^^^^^
KeyError: 'path'
$ python logdemo.py 2> /dev/null
```

What happened:

- In a real module the name is always `logging.getLogger(__name__)`. Names form a hierarchy by dots (`sync.worker` is a child of `sync`), and records propagate up to the **root logger**, so your package structure becomes the logging hierarchy for free.
- The levels are `DEBUG` (10), `INFO` (20), `WARNING` (30), `ERROR` (40) and `CRITICAL` (50). The root logger starts at `WARNING`, which is why the first `info` call printed nothing. Before any configuration, a "last resort" handler prints `WARNING` and above, unformatted.
- **`basicConfig`** configures the root logger: a level, a format and a handler that writes to **stderr**, as the second run shows. It does nothing if the root logger already has handlers, unless you pass `force=True`.
- **`log.exception(msg)`** logs at `ERROR` and appends the current traceback; use it in `except` blocks. For other levels, pass `exc_info=True`.

**Format lazily.** Pass values as arguments to `%`-style placeholders instead of formatting the message yourself:

```python
log.debug("loaded %d rows from %s", len(rows), path)  # good
log.debug(f"loaded {len(rows)} rows from {path}")      # not
```

With arguments, the string is built only if a handler emits the record, so disabled debug logging costs almost nothing, and log collectors can group records by the unchanged template. Ruff's rule `G004` (*logging-f-string*) flags the second form. The arguments are still evaluated, so guard expensive ones with `if log.isEnabledFor(logging.DEBUG):`.

**Libraries must not configure logging.** Configuration belongs to the application: the CLI entry point or the `__main__` block. A library that called `basicConfig` would choose the format and destination for every program importing it. A library only creates loggers and, conventionally, adds this line to its `__init__.py`, which suppresses the "last resort" output for its records while still letting them propagate to the application's handlers:

```python
logging.getLogger(__name__).addHandler(logging.NullHandler())
```

> **Coming from JS/TS.** Node has no standard logging hierarchy: `console.log` is `print`, and pino or winston add levels and transports per library. In Python every library logs through `logging`, so one configuration in your application controls the output of all of them, including `httpx`, SQLAlchemy and Uvicorn later in the book.

### Handlers, formatters and `dictConfig`

A **handler** sends records somewhere (`StreamHandler`, `FileHandler`, `RotatingFileHandler`, `TimedRotatingFileHandler`, `SysLogHandler`, ...) and has its own level; a **formatter** turns a record into text. For more than one handler, describe the setup as a dictionary for `logging.config.dictConfig`. This one writes warnings to the console as plain text and everything from `INFO` up to a file as JSON lines, one object per record, which log collectors parse directly. `jsonlog.py`:

```python
import json
import logging
import logging.config


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        data = {
            "time": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        data |= getattr(record, "fields", {})
        if record.exc_info:
            data["exc"] = self.formatException(
                record.exc_info)
        return json.dumps(data)


LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {"()": JsonFormatter},
        "plain": {"format": "%(levelname)s %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler",
                    "formatter": "plain",
                    "level": "WARNING"},
        "file": {"class": "logging.FileHandler",
                 "filename": "app.log",
                 "formatter": "json"},
    },
    "root": {"level": "INFO",
             "handlers": ["console", "file"]},
}

logging.config.dictConfig(LOGGING)
log = logging.getLogger("backup")
log.info("started", extra={"fields": {"files": 3}})
log.warning("disk %d%% full", 91)
```

```text
$ python jsonlog.py
WARNING disk 91% full
$ python -m json --json-lines app.log
{
    "time": "2026-12-17 21:06:50,099",
    "level": "INFO",
    "logger": "backup",
    "msg": "started",
    "files": 3
}
{
    "time": "2026-12-17 21:06:50,099",
    "level": "WARNING",
    "logger": "backup",
    "msg": "disk 91% full"
}
```

`record.getMessage()` merges the message with its arguments. `extra=` sets attributes on the record, which is how structured fields reach the formatter; here they travel in one attribute, `fields`. The `"()"` key makes `dictConfig` call your own factory. Set `"disable_existing_loggers": False`: the default, `True`, silences every logger that existed before the configuration ran, including those of modules imported earlier. (`python -m json`, the pretty-printer used above, is new in 3.14; older versions have `python -m json.tool`.)

## Running other programs: `subprocess`

`subprocess.run` starts a program, waits for it and returns a `CompletedProcess`:

```python
>>> import subprocess, sys
>>> r = subprocess.run(
...     [sys.executable, "-c", "print('hi')"],
...     capture_output=True, text=True,
... )
>>> r.returncode, r.stdout, r.stderr
(0, 'hi\n', '')
```

The examples run `sys.executable`, the current Python, so they work everywhere; real code would have `["git", "status", "--short"]` or similar. The arguments that matter:

- The command is a **list**: the program and each argument as a separate string, passed without any shell interpretation. Spaces, quotes and `;` inside an argument are just characters.
- `capture_output=True` collects stdout and stderr; `text=True` decodes them to `str` (as UTF-8 on every platform in 3.15). Without it you get `bytes`.
- `check=True` raises `CalledProcessError` for a non-zero exit code. Without it a failure is a number in `returncode` that is easy to ignore; Ruff's `PLW1510` flags such calls.
- `timeout=` kills the child after that many seconds and raises `TimeoutExpired`.
- `cwd=` sets the working directory; `env=` replaces the environment, so to add a variable pass `env={**os.environ, "LANG": "C"}`.

```python
>>> fail = "import sys; sys.exit('bad input')"
>>> try:
...     subprocess.run([sys.executable, "-c", fail],
...                    check=True, capture_output=True,
...                    text=True)
... except subprocess.CalledProcessError as e:
...     print(e.returncode, repr(e.stderr))
...
1 'bad input\n'
>>> slow = "import time; time.sleep(5)"
>>> try:
...     subprocess.run([sys.executable, "-c", slow],
...                    timeout=0.5)
... except subprocess.TimeoutExpired as e:
...     print("gave up after", e.timeout, "s")
...
gave up after 0.5 s
```

The exception's own message is *Command [...] returned non-zero exit status 1.* (3.15 shows the list with `repr`; earlier versions wrapped it in an extra pair of quotes). Log `e.stderr` with it: the child's own error is usually the useful part. To read output while the child is still running, use `subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True)` in a `with` block and iterate over `p.stdout`.

### Why `shell=True` is dangerous

`shell=True` hands one string to the shell (`/bin/sh`, or `cmd.exe` on Windows), which parses it:

```python
name = input("file to show: ")
subprocess.run(f"cat {name}", shell=True)    # injectable
subprocess.run(["cat", name], check=True)    # safe
```

If `name` is `x; rm -rf ~`, the first line runs two commands. Any value from a user, a file, a URL or an environment variable can carry shell syntax. Use a list, and do in Python what you used the shell for: pipes with `input=`, globbing with `pathlib`, redirection with `stdout=`. If you must build a shell string (a command for `ssh`, say), quote each value with `shlex`, which follows POSIX shell rules (not `cmd.exe`'s):

```python
>>> import shlex
>>> shlex.quote("x; rm -rf ~")
"'x; rm -rf ~'"
>>> shlex.split("git commit -m 'first try'")
['git', 'commit', '-m', 'first try']
>>> shlex.join(["echo", "a b", "c"])
"echo 'a b' c"
```

### Windows differences

On Windows, `subprocess` finds `.exe` files on `PATH` but not batch files, and npm, npx and many other Node tools are `.cmd` scripts. So this fails, although `npm --version` works in a terminal:

```python
>>> subprocess.run(["npm", "--version"])
FileNotFoundError: [WinError 2] The system cannot find the
file specified
>>> import shutil
>>> npm = shutil.which("npm")
>>> npm
'C:\\Program Files\\nodejs\\npm.CMD'
>>> subprocess.run([npm, "--version"],
...                capture_output=True, text=True).stdout
'11.21.3\n'
```

**`shutil.which`** searches `PATH` like the shell, including the Windows `PATHEXT` extensions, and returns `None` when the program is missing. Use it to resolve programs portably and to check for required tools at start-up, so that you can report "git is not installed" instead of a `FileNotFoundError`.

> **Coming from JS/TS.** `subprocess.run` with a list is `child_process.execFileSync`/`spawnSync`; `shell=True` is `exec`, with the same injection risk, and Node's `spawn` has the same `.cmd` problem on Windows. For many child processes at once, Chapter 14 uses `asyncio.create_subprocess_exec`.

## Configuration from the environment

Command-line options suit values that change per run. Values that change per **environment** (a directory, a URL, a token) usually come from environment variables, the standard way to configure a process from a scheduler, a container or CI.

`os.environ` is a mapping of strings to strings:

```python
>>> import os
>>> os.environ["APP_PORT"]
KeyError: 'APP_PORT'
>>> os.environ.get("APP_PORT", "8000")
'8000'
>>> os.environ["APP_PORT"] = 8080
TypeError: str expected, not int
>>> os.environ["APP_PORT"] = "8080"
>>> "app_port" in os.environ
True
```

Assigning to `os.environ` changes the environment of this process and of the children it starts later. Every value is a string that needs converting and validating, and the obvious conversion is wrong for booleans: `bool("false")` is `True`. The last line is a platform difference: environment variable names are case-insensitive on Windows and case-sensitive on Linux and macOS.

### pydantic-settings

**pydantic-settings** (`uv add pydantic-settings`, version 2.16) does for environment variables what Pydantic does for JSON: you declare a class with types and defaults, and it reads, converts and validates the variables. `settings.py`:

```python
import sys

from pydantic import BaseModel, SecretStr, ValidationError
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)


class Smtp(BaseModel):
    host: str = "localhost"
    port: int = 25


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="BACKUP_",
        env_file=".env",
        env_nested_delimiter="__",
    )

    target: str
    keep_days: int = 30
    dry_run: bool = False
    api_token: SecretStr | None = None
    smtp: Smtp = Smtp()


def load() -> Settings:
    try:
        return Settings()  # pyright: ignore[reportCallIssue]
    except ValidationError as e:
        for err in e.errors():
            loc = ".".join(map(str, err["loc"])) or "config"
            print(f"config: {loc}: {err['msg']}",
                  file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    s = load()
    print(s.target, s.keep_days, s.dry_run)
    print(s.smtp, s.api_token)
```

- Each field is read from the variable with the prefix: `target` from `BACKUP_TARGET`, matched case-insensitively. A field without a default is required.
- Values are converted by type. `BACKUP_DRY_RUN` accepts `1`, `true`, `yes`, `on` and their opposites; `BACKUP_KEEP_DAYS=week` fails with *Input should be a valid integer, unable to parse string as an integer*.
- **`env_nested_delimiter="__"`** fills nested models: `BACKUP_SMTP__PORT` sets `smtp.port`.
- **`SecretStr`** hides the value when printed; `get_secret_value()` returns it.
- **`env_file=".env"`** also reads a `.env` file in the current directory, if there is one. Real environment variables win over the file.

Pyright reports *Argument missing for parameter "target"* on `Settings()`, since it sees the fields as constructor parameters; the comment silences exactly that rule on that line.

```text
$ python settings.py
config: target: Field required
```

With this `.env`:

```text
BACKUP_TARGET=/mnt/nas
BACKUP_KEEP_DAYS=7
```

the same command succeeds, and real variables override the file:

```text
$ python settings.py
/mnt/nas 7 False
host='localhost' port=25 None
$ export BACKUP_SMTP__PORT=2525 BACKUP_API_TOKEN=s3cret
$ BACKUP_TARGET=/srv BACKUP_DRY_RUN=1 python settings.py
/srv 7 True
host='localhost' port=2525 **********
```

Keep `.env` out of version control and commit a `.env.example` with the names and harmless values. Load settings **once**, in `main`, and pass the object to the code that needs it instead of reading `os.environ` all over the program: then a misconfigured program fails at start-up with every error listed, not halfway through a job.

> **Coming from JS/TS.** This is `dotenv` plus a zod schema over `process.env`. Node 20.6+ loads `.env` itself with `--env-file`; Python has no such option, and `python-dotenv`, which pydantic-settings uses internally, is the library to use when you only need the loading.

## Running on a schedule

A scheduled job runs with no terminal, a minimal environment and nobody watching. So: use **absolute paths** for the program and its files, since the working directory and `PATH` are not your shell's; send the **logs to a file**, by redirecting stderr or adding a `FileHandler` (`TimedRotatingFileHandler` rotates it daily); and **exit with meaningful codes**, which the scheduler records and monitoring can alert on.

On Linux and macOS, `crontab -e` edits your table of jobs. Each line has five time fields (minute, hour, day of month, month, day of week) and a command:

```text
# m  h  dom mon dow  command
30   2  *   *   *    /home/ada/bin/run-logsweep.sh
*/15 *  *   *   1-5  /home/ada/.local/bin/logsweep list
```

The first job runs daily at 02:30, the second every 15 minutes on weekdays. A small script keeps the details out of the crontab:

```bash
#!/bin/sh
export LOGSWEEP_ROOT=/var/log/myapp
cd /home/ada/logsweep || exit 1
exec /home/ada/.local/bin/uv run --frozen logsweep clean \
    >> /home/ada/logsweep/sweep.log 2>&1
```

`uv run --frozen` uses the project's lock file without trying to update it. `uv run --project /home/ada/logsweep ...` selects the project without `cd`, but the tool's `.env` file is still looked up in the working directory. A tool installed with `uv tool install` (next section) needs no project, only its absolute path.

On Windows, `schtasks` creates a task in Task Scheduler (PowerShell shown, with its backtick line continuation):

```text
schtasks /Create /TN logsweep /SC DAILY /ST 02:30 `
    /TR "C:\tools\logsweep\run-logsweep.cmd"
```

`run-logsweep.cmd` sets the environment and redirects the output:

```text
@echo off
set LOGSWEEP_ROOT=D:\logs\myapp
cd /d C:\tools\logsweep
"%USERPROFILE%\.local\bin\uv.exe" run --frozen ^
    logsweep clean >> sweep.log 2>&1
```

`schtasks /Run /TN logsweep` starts the task once for testing, `/Query` shows its status and last result, and `/Delete` removes it. By default a task runs only while you are logged on; `/RU` (or the Task Scheduler window) sets an account that runs it regardless.

## Installing your tool

Chapter 8 showed how `[project.scripts]` becomes an executable in the project's environment. To make a command available everywhere, install it as a **tool**: `uv tool install .` in the project directory (or `uv tool install name` from PyPI) creates a dedicated environment for it and puts the executable in uv's tool directory, `~/.local/bin` by default (`uv tool dir --bin` prints it; `uv tool update-shell` adds it to `PATH`). `--editable` keeps it pointing at your working copy, `uv tool upgrade` and `uv tool uninstall` do what they say, and `uvx name` runs a tool from PyPI once without installing it, like `npx`.

## A complete example: `logsweep`

`logsweep` finds log files older than a configurable age and deletes them, a typical nightly job. It has two subcommands, reads its configuration from `LOGSWEEP_*` variables or `.env`, logs to stderr and has tests. It was created with `uv init --package logsweep`, `uv add typer pydantic-settings` and `uv add --dev pytest`; the entry point in `pyproject.toml` names the Typer object, which is callable:

```toml
[project.scripts]
logsweep = "logsweep.cli:app"
```

`src/logsweep/cli.py`:

```python
import logging
import time
from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError
from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)

log = logging.getLogger(__name__)
app = typer.Typer(add_completion=False,
                  help="Find and delete old log files.")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="LOGSWEEP_", env_file=".env")

    root: Path = Path(".")
    pattern: str = "*.log"
    max_age_days: int = 14


def old_files(cfg: Settings, now: float) -> list[Path]:
    cutoff = now - cfg.max_age_days * 86_400
    return sorted(
        p for p in cfg.root.rglob(cfg.pattern)
        if p.is_file() and p.stat().st_mtime < cutoff
    )


@app.callback()
def main(
    ctx: typer.Context,
    verbose: Annotated[
        bool, typer.Option("--verbose", "-v")] = False,
) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
        force=True,
    )
    try:
        ctx.obj = Settings()
    except ValidationError as e:
        for err in e.errors():
            loc = ".".join(map(str, err["loc"])) or "config"
            log.error("config %s: %s", loc, err["msg"])
        raise typer.Exit(code=2)
    log.debug("root=%s days=%d", ctx.obj.root,
              ctx.obj.max_age_days)


@app.command("list")
def list_(ctx: typer.Context) -> None:
    """List files older than the limit."""
    for path in old_files(ctx.obj, time.time()):
        print(path)


@app.command()
def clean(
    ctx: typer.Context,
    dry_run: Annotated[
        bool, typer.Option("--dry-run")] = False,
) -> None:
    """Delete files older than the limit."""
    files = old_files(ctx.obj, time.time())
    for path in files:
        if not dry_run:
            path.unlink()
        log.info("%s %s",
                 "would delete" if dry_run else "deleted",
                 path)
    log.info("%d file(s) matched", len(files))
```

The design decisions:

- `@app.callback()` runs before every subcommand. It handles the global `--verbose` option, configures logging (this is the application, so it may) and loads the settings once into `ctx.obj`, Typer's slot for passing an object to subcommands. A configuration error becomes a log line and exit code 2, not a traceback.
- `list` is a built-in, so the function is `list_` and the command name is given explicitly.
- The file list goes to stdout, so `logsweep list | xargs ...` works; what `clean` does is logged to stderr.
- `old_files` takes `now` as a parameter, which keeps it a pure function that is trivial to test.
- `basicConfig(force=True)` replaces existing root handlers. Without `force`, the tests below fail: pytest installs its own handler on the root logger, so `basicConfig` would do nothing and the log lines would never reach `CliRunner`'s output.

Running it:

```text
$ mkdir -p logs/app
$ touch -d "40 days ago" logs/app/a.log logs/b.log
$ touch logs/c.log
$ export LOGSWEEP_ROOT=logs
$ uv run logsweep list
logs\app\a.log
logs\b.log
$ uv run logsweep clean --dry-run
INFO logsweep.cli: would delete logs\app\a.log
INFO logsweep.cli: would delete logs\b.log
INFO logsweep.cli: 2 file(s) matched
$ LOGSWEEP_MAX_AGE_DAYS=60 uv run logsweep -v list
DEBUG logsweep.cli: root=logs days=60
$ LOGSWEEP_MAX_AGE_DAYS=soon uv run logsweep list
ERROR logsweep.cli: config max_age_days: Input should be a
valid integer, unable to parse string as an integer
$ echo $?
2
```

(The error is one line, wrapped here; the paths have backslashes because this ran on Windows.) `tests/test_cli.py`:

```python
import os
import time

from typer.testing import CliRunner

from logsweep.cli import app

runner = CliRunner()


def touch(path, age_days):
    path.write_text("x")
    t = time.time() - age_days * 86_400
    os.utime(path, (t, t))


def test_clean_deletes_only_old_files(tmp_path, monkeypatch):
    for var in (
        "LOGSWEEP_ROOT",
        "LOGSWEEP_PATTERN",
        "LOGSWEEP_MAX_AGE_DAYS",
    ):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.chdir(tmp_path)
    touch(tmp_path / "old.log", 30)
    touch(tmp_path / "new.log", 1)
    result = runner.invoke(app, ["clean"])
    assert result.exit_code == 0
    assert not (tmp_path / "old.log").exists()
    assert (tmp_path / "new.log").exists()
    assert "1 file(s) matched" in result.output


def test_bad_config_exits_with_2(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LOGSWEEP_MAX_AGE_DAYS", "soon")
    result = runner.invoke(app, ["list"])
    assert result.exit_code == 2
    assert "config max_age_days" in result.output
```

```text
$ uv run pytest -q
..                                                   [100%]
2 passed in 0.35s
```

`monkeypatch.chdir(tmp_path)` runs each test in an empty temporary directory, so the default root is that directory and no developer's `.env` leaks in; `monkeypatch.setenv` sets a variable for one test only (Chapter 15 covers these fixtures). After `uv tool install .`, `logsweep` is a command like any other, ready for the crontab or the batch file above.

## Mental model checklist

- A CLI's interface is its arguments, its exit code and three streams; data goes to stdout, everything else to stderr.
- `sys.exit` raises `SystemExit`; `main()` returns a code and `raise SystemExit(main())` turns it into the exit status.
- `argparse` turns a declared parser into a `Namespace`, help and exit-code-2 errors; Typer derives the same from type hints.
- Loggers are named by module and propagate to the root; the application configures handlers once, libraries never do.
- `subprocess.run` takes a list; `check=True`, `capture_output=True, text=True` and `timeout=` make it safe in scripts.
- Environment variables are strings; a settings class converts and validates them once, at start-up.
- A scheduled job has no terminal and a minimal environment: absolute paths, logs to a file, meaningful exit codes.

## Key takeaways

- Return exit codes from `main()`: 0 for success, 1 for failure, 2 for usage errors.
- Write results to stdout and messages to stderr; check `isatty()` before prompting or colouring.
- `argparse` covers positionals, options, types, choices, flags, `nargs`, subcommands and exclusive groups with no dependencies; 3.14 added colour, and 3.15 turned on suggestions for typos.
- Typer turns annotated functions into commands, and `CliRunner` tests them in-process; inline script metadata lets `uv run` supply the dependency to a single file.
- Use `logging.getLogger(__name__)`, pass arguments instead of f-strings, use `log.exception` in `except` blocks, and configure logging only in the application.
- Run programs with a list of arguments and `check=True`; avoid `shell=True`, quote with `shlex` when you cannot, and resolve programs with `shutil.which`, especially `.cmd` tools on Windows.
- Read configuration with pydantic-settings: prefixes, nested delimiters, `.env` files, secrets and validation errors in one class.
- Install finished tools with `uv tool install`, and schedule them with cron or Task Scheduler using absolute paths and log files.

## Review Questions

1. What does `sys.argv` contain for `python tool.py -n 3 "a b"`, and how does it differ from Node's `process.argv`?
2. What exit code does each of these produce: `sys.exit()`, `sys.exit(4)`, `sys.exit("failed")`, an uncaught `ValueError`?
3. Why do `finally` blocks run after `sys.exit()`, and why does `except Exception:` not catch it?
4. Why should `main()` return an exit code instead of calling `sys.exit` itself?
5. A tool prints its progress messages with `print()`. What goes wrong when a user runs `tool > result.txt`, and what is the fix?
6. What does `sys.stdin.isatty()` tell you? Give two uses for it.
7. A script's progress lines reach a supervisor that reads its stdout through a pipe in bursts instead of one by one. Why, and what are two fixes?
8. In `argparse`, how do you declare an option `--dry-run` that is `False` unless given, and which attribute holds its value?
9. What do `nargs="?"`, `nargs="*"` and `nargs="+"` mean?
10. What happens when an option with `type=int` receives `"ten"`, and with what exit code does the program end?
11. How does `set_defaults(func=...)` help dispatch subcommands, and why pass `required=True` to `add_subparsers`?
12. What does a mutually exclusive group do, and what does the user see when they break the rule?
13. What did Python 3.14 add to `argparse`, and what changed about it in 3.15?
14. How do you test an `argparse` tool without starting a new process?
15. In Typer, what makes a function parameter a positional argument, and what makes it an option?
16. How do you give a Typer option a short name and a minimum value?
17. How do you end a Typer command with exit code 3?
18. What does `CliRunner.invoke` return, and which attributes do tests check?
19. What is inline script metadata, and what runs a script that has it?
20. Name two situations where `argparse` is a better choice than Typer.
21. What does this program print, and to which stream?
    ```python
    import logging
    log = logging.getLogger("app")
    log.info("a")
    log.warning("b")
    logging.basicConfig(level=logging.DEBUG)
    log.debug("c")
    logging.basicConfig(level=logging.ERROR)
    log.info("d")
    ```
22. Find the problems: `log.debug(f"payload: {json.dumps(big)}")`.
23. Why must a library not call `logging.basicConfig`, and what should it do instead?
24. What does `"disable_existing_loggers": False` prevent in a `dictConfig` configuration?
25. Find the bug and rewrite safely: `subprocess.run(f"git log {branch}", shell=True)`, where `branch` comes from a command-line argument.
26. `subprocess.run(["make", "build"])` is followed by code that deploys the build. What is missing, and what happens when `make` fails?
27. On Windows, `subprocess.run(["npx", "eslint", "."])` raises `FileNotFoundError` although `npx eslint .` works in the terminal. Why, and what is the fix?
28. Why is `bool(os.environ.get("DEBUG", "false"))` wrong, and how does pydantic-settings treat `DEBUG=false`?
29. With `env_prefix="APP_"` and `env_nested_delimiter="__"`, which variable sets the field `db.port`, and which wins if both the environment and `.env` set it?
30. A tool works in your terminal but fails when cron runs it. Name three likely causes and the fix for each.
