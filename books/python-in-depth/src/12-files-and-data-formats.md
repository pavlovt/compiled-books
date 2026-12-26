# Files and Data Formats

Scripts and backends spend much of their time moving data between files, formats and time zones: reading a folder of exports, parsing CSV and JSON, writing a result without corrupting the old one, working out when something happened, and pulling fields out of messy text. This chapter covers the standard-library tools for that: `pathlib`, `open`, `csv`, `json`, `tomllib`, `shutil`, `tempfile`, `datetime`, `zoneinfo` and `re`. It ends with a script that uses most of them together.

All output comes from CPython 3.15.2 on Windows, so paths print with backslashes and `Path` shows as `WindowsPath`. On macOS and Linux you get `PosixPath` and forward slashes; everything else is identical. Examples that touch files assume an empty working folder. PyYAML 6.0, `tzdata` 2026.6 and `watchfiles` 1.3 were installed with `uv add`.

## Paths with `pathlib`

A `Path` is an immutable object that represents a file-system path. It replaces string handling with `os.path.join` and `os.path.splitext`, and because reading, writing, listing and deleting are methods on the same object, most file code needs no other import.

```python
>>> from pathlib import Path
>>> p = Path("data") / "2026" / "report.final.csv"
>>> p
WindowsPath('data/2026/report.final.csv')
>>> p.name, p.stem, p.suffix
('report.final.csv', 'report.final', '.csv')
>>> p.suffixes, p.parent
(['.final', '.csv'], WindowsPath('data/2026'))
>>> p.with_suffix(".json").as_posix()
'data/2026/report.final.json'
```

The `/` operator joins parts and accepts strings or paths. `print(p)` shows `data\2026\report.final.csv` on Windows. `Path` objects are immutable, so `with_suffix`, `with_name` and `with_stem` return new ones. `suffix` is only the last extension; `suffixes` lists all of them, so `x.tar.gz` has `.tar` and `.gz`. `as_posix()` always uses forward slashes.

> **Coming from JS/TS.** `Path` combines Node's `path` module (`join`, `basename`, `extname`, `dirname`) and the file-system calls of `fs`. Node passes strings around and calls functions on modules; `pathlib` passes objects and calls methods on them. `Path.resolve()` makes a path absolute, removes `..` and follows symbolic links, which is `path.resolve` plus `fs.realpath`.

### Reading, writing and creating

```python
>>> p.parent.mkdir(parents=True, exist_ok=True)
>>> p.write_text("id,name\n1,Ada\n", encoding="utf-8")
14
>>> p.read_text(encoding="utf-8")
'id,name\n1,Ada\n'
>>> p.exists(), p.is_file(), p.is_dir(), p.stat().st_size
(True, True, False, 16)
```

The size is 16, not 14: `write_text` reported 14 characters, but on Windows each `\n` was written as `\r\n`. The section on `open` explains how to control that.

`mkdir(parents=True, exist_ok=True)` is the idiom for "make sure this folder exists": it creates missing parents like `mkdir -p` and does not fail if the folder is there. `read_bytes` and `write_bytes` are the binary counterparts. `unlink()` deletes a file, and `unlink(missing_ok=True)` does not complain if it is already gone. `rmdir()` removes an empty folder; for one with contents use `shutil.rmtree` (below). Reading a missing file raises `FileNotFoundError`, a subclass of `OSError` (Chapter 7).

### Listing and finding

```python
>>> Path("data/notes.txt").touch()
>>> sorted(Path("data").iterdir())
[WindowsPath('data/2026'), WindowsPath('data/notes.txt')]
>>> list(Path("data").glob("*.txt"))
[WindowsPath('data/notes.txt')]
>>> list(Path("data").rglob("*.csv"))
[WindowsPath('data/2026/report.final.csv')]
>>> for folder, dirs, files in Path("data").walk():
...     print(folder, dirs, files)
data ['2026'] ['notes.txt']
data\2026 [] ['report.final.csv']
```

- `iterdir()` yields the direct children in no guaranteed order; sort if the order matters.
- `glob(pattern)` matches names in one folder; `rglob(pattern)` is `glob("**/" + pattern)` and descends into every sub-folder. Patterns are globs, not regular expressions: `*` (anything except a separator), `?` (one character), `[ab]` (a set) and `**` (any number of folders).
- `walk()` is `os.walk` for paths: it yields `(folder, dir_names, file_names)` and lets you prune `dir_names` in place to skip a branch.
- `full_match(pattern)` tests a path against a glob pattern that may contain `**`, without touching the disk. `glob.glob(..., recursive=True)` and `fnmatch.fnmatch(name, "*.txt")` are the string-based equivalents.

`glob` and `rglob` return lazy generators, so wrap them in `list` or `sorted` to iterate twice. On Windows, matching is case-insensitive, as the file system is: `glob("*.TXT")` finds `notes.txt`. On Linux it does not. Pass `case_sensitive=True` to get one behaviour everywhere.

### Copying, moving and deleting

`pathlib` could not copy until 3.14, which added `copy`, `copy_into`, `move` and `move_into` (they also copy whole folders):

```python
>>> Path("data/notes.txt").copy("data/backup.txt").name
'backup.txt'
>>> Path("data").copy("data2").as_posix()
'data2'
>>> Path("data/backup.txt").move_into("data2").as_posix()
'data2/backup.txt'
```

`copy` and `move` take the full destination path; `copy_into` and `move_into` take a destination *folder* and keep the name. `replace` overwrites an existing target on every platform, while `rename` raises `FileExistsError` on Windows if the target exists, so use `replace` when you mean "overwrite".

`Path(...)` makes a `WindowsPath` or a `PosixPath` for the running system. `PureWindowsPath` and `PurePosixPath` do string handling only and work on any system, which is useful in tests (`PureWindowsPath(r"C:\a\b.txt").parts` is `('C:\\', 'a', 'b.txt')` anywhere).

Write paths with `/` in source code, even on Windows, which accepts it. Never build paths by concatenation (`f"{folder}/{name}"`). Use `Path.home()` for the home folder, `Path.cwd()` for the current one, and `Path(__file__).parent` for "the folder this module lives in", which is how a script finds a data file shipped next to it.

> **Sharp edge.** Joining with an absolute path *replaces* everything before it: `Path("/srv") / "/etc"` is `/etc`. `os.path.join` behaves the same. When you join a user-supplied name to a base folder, check that the result stays inside it, for example `(base / name).resolve().is_relative_to(base.resolve())`.

`os.path` still works and fills older code (`os.path.join`, `exists`, `splitext`, `getsize`). New code should use `pathlib`, and most of the standard library accepts a `Path` anywhere it accepts a path string, because `Path` implements `os.PathLike`.

## Opening files

`read_text` and `write_text` are the short forms. For anything else, use `open` inside a `with` block (Chapter 7), which closes the file even when an exception is raised.

| Mode | Meaning |
|---|---|
| `"r"` | read (the default); the file must exist |
| `"w"` | write; creates the file or **truncates** an existing one |
| `"a"` | append; creates the file if needed |
| `"x"` | create, and fail with `FileExistsError` if it exists |
| `"r+"` | read and write, without truncating |
| `"t"` / `"b"` | text (default) or binary: `"rb"`, `"wb"` |

```python
>>> with open("log.txt", "x", encoding="utf-8") as f:
...     f.write("first\n")
6
>>> open("log.txt", "x")
FileExistsError: [Errno 17] File exists: 'log.txt'
>>> with open("log.txt", "a", encoding="utf-8") as f:
...     print("second", file=f)
>>> Path("log.txt").read_text(encoding="utf-8")
'first\nsecond\n'
```

`print(..., file=f)` writes to any open file; mode `"x"` is the safe way to create a file you must not overwrite.

### Text and binary

In text mode you read and write `str`: Python decodes the bytes with an **encoding** and translates line endings. In binary mode you get `bytes`, unchanged. Text is for configuration, logs, CSV and JSON; binary is for images, archives and anything where you need the exact bytes.

```python
>>> Path("b.bin").write_bytes(b"\xff\xfe")
2
>>> Path("b.bin").read_text(encoding="utf-8")
UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff ...
>>> Path("b.bin").read_text(errors="replace") == "\ufffd" * 2
True
```

Chapter 2 explained that 3.15 defaults to UTF-8 on every platform. Still pass `encoding="utf-8"` in libraries and in scripts that might run on an older Python: before 3.15 the default was the system locale (`cp1252` on many Windows machines), and the same file decoded differently on different machines. The `errors` argument chooses what to do with undecodable bytes: `"strict"` (default) raises, `"replace"` substitutes U+FFFD and `"ignore"` drops them. Use `"replace"` for logs you only display, never for data you will process. For files that start with a byte order mark, as Excel writes with "CSV UTF-8", use `encoding="utf-8-sig"`.

### Line endings

On input, text mode accepts `\n`, `\r\n` and `\r` and turns them all into `\n`. On output it turns `\n` into the platform's separator, `\r\n` on Windows, which is why the 14 characters above took 16 bytes. The `newline` argument controls this: `None` (default) translates as described; `""` accepts all endings on input without translating and writes `\n` unchanged on output; `"\n"` or `"\r\n"` writes exactly that.

```python
>>> Path("u.txt").write_text("a\nb\n", encoding="utf-8")
4
>>> Path("u.txt").read_bytes()
b'a\r\nb\r\n'
```

`write_text(..., newline="\n")` writes `b'a\nb\n'` instead; `read_text` takes `newline` too since 3.13. Pass `newline="\n"` for files that must be byte-identical on every platform: generated source, files committed to git, anything compared by hash.

### Reading lazily, and buffering

A text file object is an iterator over lines: `for line in f:` reads one line at a time and never loads the whole file, so it handles a log larger than memory (Chapter 5). Each line keeps its `\n`. `f.read()` returns everything, `f.readline()` the next line, `f.read(4096)` a chunk.

Files are **buffered**: `write` fills a buffer in memory and the operating system sees the data only when the buffer fills, `flush()` is called or the file closes. A program that crashes before the `with` block ends can lose its last writes. `open(..., buffering=1)` selects line buffering in text mode, which suits a log you want to follow; `os.fsync(f.fileno())` after `f.flush()` asks the operating system to write to the disk, which matters only when surviving power loss does.

> **Coming from JS/TS.** `fs.readFile` returns a `Buffer` unless you pass `"utf8"`; `open` returns `str` unless you pass `"b"`. Node's file calls are asynchronous; Python's are blocking calls on the current thread. That is fine in a script. In an `async def` web handler it blocks the whole event loop, which Chapter 14 covers, along with `asyncio.to_thread`.

### Atomic writes

Writing a file in place has a failure mode: if the program dies half-way, the file is truncated and the old content is gone. The safe pattern is to write a complete new file next to the target and swap it in with one rename. `Path.replace` is atomic on the same file system: a reader sees the old file or the new one, never half of either.

```python
import os
import tempfile
from pathlib import Path


def write_atomic(path, text):
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", dir=path.parent, suffix=".tmp",
            delete=False, encoding="utf-8",
        ) as f:
            tmp = Path(f.name)
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    except Exception:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
        raise
```

The temporary file must be in the same folder (`dir=path.parent`): a rename across disks is a copy, which is not atomic. `delete=False` is needed because the file would otherwise be deleted when the `with` block closes it, before `replace` could move it. Cleaning up in `except` covers failures in both `write` and `replace` (such as a `PermissionError` on Windows). Note one POSIX sharp edge: `NamedTemporaryFile` always creates files with mode `0o600` (owner-only, ignoring `umask`), so if another user or daemon must read `path`, call `os.chmod(tmp, 0o644)` (or preserve the target's existing mode) before `replace`. The worked example at the end of the chapter runs this function.

## CSV

`csv` reads and writes comma-separated text, handling what makes `line.split(",")` wrong: quoted fields that contain commas, doubled quotes and embedded newlines.

```python
>>> import csv, io
>>> src = ('id,name,note\n1,Ada,"likes, commas"\n'
...        '2,Linus,"say ""hi"""\n')
>>> list(csv.reader(io.StringIO(src)))[1]
['1', 'Ada', 'likes, commas']
>>> for row in csv.DictReader(io.StringIO(src)):
...     print(row)
{'id': '1', 'name': 'Ada', 'note': 'likes, commas'}
{'id': '2', 'name': 'Linus', 'note': 'say "hi"'}
```

`csv.reader` yields each row as a list of **strings**; `DictReader` uses the first row as keys and yields one dict per row. `csv` never converts types: `'1'` is a string, and turning it into an `int`, `Decimal` or `date` is your job. A row with the wrong number of fields does not raise: a short row gets `None` for the missing values, and extra values are collected in a list under the key `None` (rename it with `restkey=`).

```python
>>> out = io.StringIO()
>>> w = csv.DictWriter(out, fieldnames=["id", "name"])
>>> w.writeheader()
9
>>> w.writerow({"id": 1, "name": "A,b"})
9
>>> out.getvalue()
'id,name\r\n1,"A,b"\r\n'
```

The writer quotes only when it has to, writes `None` as an empty field and ends each row with `\r\n`, as RFC 4180 specifies. A dict key that is not in `fieldnames` raises `ValueError`; `extrasaction="ignore"` drops such keys.

### Why `newline=""`

The writer emits `\r\n` itself and the reader handles embedded newlines itself, so the file object must not translate line endings a second time. Open every CSV file with `newline=""`. The difference on Windows:

```python
import csv
from pathlib import Path

rows = [["id", "text"], [1, "two\nlines"]]
for newline in (None, ""):
    with open("t.csv", "w", newline=newline) as f:
        csv.writer(f).writerows(rows)
    print(repr(newline), Path("t.csv").read_bytes())
```

```text
None b'id,text\r\r\n1,"two\r\nlines"\r\r\n'
'' b'id,text\r\n1,"two\nlines"\r\n'
```

Without `newline=""` every row ends in `\r\r\n` and the newline inside the quotes is changed, so a program reading the file back gets different data. On macOS and Linux the bug is invisible, which is how it survives in code that is only tested there.

### Dialects and quoting

A dialect bundles the delimiter, quote character, line terminator and quoting rules. `csv.excel` is the default; `excel-tab` and `unix` are built in, and keyword arguments override single settings: `csv.reader(f, delimiter=";")` reads the semicolon-separated files that European Excel produces, because `,` is its decimal separator. `quoting=csv.QUOTE_ALL` quotes every field, `QUOTE_NONNUMERIC` quotes strings and converts unquoted fields to `float` when reading, and `QUOTE_NONE` never quotes. `csv.Sniffer().sniff(sample)` guesses a file's delimiter; treat its answer as a hint. For large tables with typed columns, `pandas` or `polars` are faster and convert types; for what a script needs, `csv` is enough and has no dependencies.

## JSON

`json` converts between JSON text and dicts, lists, strings, numbers, booleans and `None`.

```python
>>> import json
>>> data = {"name": "Ada", "tags": ["a"], "n": None}
>>> json.dumps(data)
'{"name": "Ada", "tags": ["a"], "n": null}'
>>> json.dumps({"a": 1, "b": [1, 2]}, separators=(",", ":"))
'{"a":1,"b":[1,2]}'
>>> json.loads('{"a": 1.5, "b": [true, null]}')
{'a': 1.5, 'b': [True, None]}
```

`indent=2` and `sort_keys=True` make the output readable and stable. `dumps` and `loads` work with strings; `dump(obj, f)` and `load(f)` work with open files (text mode, `encoding="utf-8"`, since JSON is UTF-8 text). By default `dumps` escapes non-ASCII characters as `\u00e9`; pass `ensure_ascii=False` to write them as they are.

> **Coming from JS/TS.** `JSON.stringify(x, null, 2)` is `json.dumps(x, indent=2)` and `JSON.parse` is `json.loads`. The differences matter. Python's `dumps` **raises** `TypeError` for anything that is not JSON-compatible, where `JSON.stringify` quietly drops `undefined` and functions and calls `toJSON` on a `Date`. Python's `json` reads and writes `NaN` and `Infinity`, which are not valid JSON, unless you pass `allow_nan=False`. Tuples become arrays, so a round trip turns a tuple into a list. Integers have no size limit in the language: `json.loads("10000000000000000000000")` is an exact `int`, where `JSON.parse` gives a rounded double (CPython does enforce a default 4,300-digit string-to-`int` DoS limit, configurable via `sys.set_int_max_str_digits`).

### Types JSON does not have

```python
>>> import datetime as dt
>>> from decimal import Decimal
>>> json.dumps({"d": dt.date(2026, 1, 2)})
TypeError: Object of type date is not JSON serializable
when serializing dict item 'd'
>>> def encode(o):
...     if isinstance(o, (dt.date, dt.datetime)):
...         return o.isoformat()
...     if isinstance(o, Decimal):
...         return str(o)
...     raise TypeError(type(o).__name__)
>>> obj = {"d": dt.date(2026, 1, 2), "p": Decimal("1.10")}
>>> json.dumps(obj, default=encode)
'{"d": "2026-01-02", "p": "1.10"}'
```

`default=` is called for every object `json` cannot handle and must return something it can, or raise `TypeError`. Decimals are written as strings so no precision is lost. Dictionary keys must be strings, numbers, booleans or `None` and are converted to strings: `{1: "a", None: "b"}` becomes `{"1": "a", "null": "b"}`; a tuple key raises `TypeError`.

The reverse direction has `object_hook`, called with every decoded dict (innermost first), and `parse_float=Decimal`, which reads floats as exact decimals:

```python
>>> def hook(d):
...     if "when" in d:
...         d["when"] = dt.datetime.fromisoformat(d["when"])
...     return d
>>> text = '{"when": "2026-03-01T10:00:00Z"}'
>>> json.loads(text, object_hook=hook)["when"].isoformat()
'2026-03-01T10:00:00+00:00'
```

For a known structure, validate and convert with Pydantic (Chapter 16) instead.

### Errors and the command line

Invalid input raises `json.JSONDecodeError`, a subclass of `ValueError`, with the position of the problem:

```python
>>> try:
...     json.loads('{"a": 1,}')
... except json.JSONDecodeError as e:
...     print(e.msg, e.lineno, e.colno, e.pos)
Illegal trailing comma before end of object 1 8 7
```

JSON allows no comments, trailing commas or single quotes. Catch `JSONDecodeError` wherever you parse input you do not control, such as a request body or a file a user edited. The module is also a command-line validator and pretty-printer. `python -m json` works since 3.14 (`python -m json.tool` is the older spelling and still works):

```bash
echo '{"b":1,"a":[1]}' | python -m json --indent 1
```

Invalid input prints the error and exits with a non-zero status.

## TOML, YAML and pickle

`pyproject.toml` made TOML the standard configuration format in Python. `tomllib` reads it:

```python
>>> import tomllib
>>> doc = tomllib.loads("""
... title = "demo"
... [server]
... port = 8080
... started = 2026-03-01T10:00:00Z
... """)
>>> doc["server"]["port"], doc["server"]["started"].year
(8080, 2026)
```

TOML has real types: integers, floats, booleans, dates and times (returned as `datetime` objects), arrays and tables. `tomllib.load(f)` needs a file opened in **binary** mode (`open("pyproject.toml", "rb")`) so that it can decode UTF-8 itself; `loads` takes a string. Errors raise `tomllib.TOMLDecodeError`. The standard library only *reads* TOML. To write it, install `tomli-w`; to edit a file and keep its comments and layout, `tomlkit`.

YAML is not in the standard library. The package is PyYAML (`import yaml`) and the rule is: **only call `yaml.safe_load`**.

```python
>>> import yaml
>>> yaml.safe_load("a: 1\nb: [x, y]\nd: 2026-01-02")
{'a': 1, 'b': ['x', 'y'], 'd': datetime.date(2026, 1, 2)}
>>> yaml.safe_load("on: yes\nmode: 010\nv: 1.10\ncode: NO")
{True: True, 'mode': 8, 'v': 1.1, 'code': False}
>>> evil = "x: !!python/object/apply:os.system ['ls']"
>>> yaml.safe_load(evil)
yaml.constructor.ConstructorError: could not determine a ...
```

`yaml.load` with an unsafe loader accepts tags such as `!!python/object/apply:os.system`, which run code while parsing; `safe_load` refuses them. The second example shows why YAML is risky for configuration anyway: PyYAML follows YAML 1.1, where `on` and `yes` are booleans (even as keys), `010` is octal, `1.10` is the float `1.1` and the country code `NO` is `False`. Quote ambiguous strings, or prefer TOML or JSON for files that people edit and programs read.

`pickle` serialises almost any Python object to bytes. **Never unpickle data you do not fully trust**, because unpickling can run any code; an object's `__reduce__` method tells `pickle.loads` to call any function with any arguments. A class whose `__reduce__` returns `(os.system, ("rm -rf ~",))` runs that command during `pickle.loads`, and no check on the resulting object can undo it. Pickle is acceptable for a cache that only your own process can write, and nothing else: not uploads, not network messages, not a folder other users can write to. Between systems use JSON or a schema-based format.

## `shutil` and `tempfile`

`shutil` ("shell utilities") has the high-level file operations:

```python
>>> import shutil
>>> Path("src/sub").mkdir(parents=True)
>>> Path("src/a.txt").write_text("A", encoding="utf-8")
1
>>> shutil.copy2("src/a.txt", "a2.txt")
'a2.txt'
>>> shutil.copytree("src", "dst")
'dst'
>>> shutil.copytree("src", "dst", dirs_exist_ok=True)
'dst'
>>> shutil.rmtree("dst")
>>> Path(shutil.make_archive("bundle", "zip", "src")).name
'bundle.zip'
>>> shutil.which("definitely-not-here") is None
True
```

- `copy` copies content and permissions; `copy2` also copies timestamps, which is usually right for a backup; `copyfile` copies content only.
- `copytree(src, dst)` copies a folder and fails if `dst` exists unless `dirs_exist_ok=True`. `ignore=shutil.ignore_patterns("*.pyc")` skips names.
- `rmtree(path)` deletes a folder and everything in it, with no confirmation and no recycle bin. Check the argument. `ignore_errors=True` hides failures, including read-only files that Windows refuses to delete.
- `make_archive(base, format, root_dir)` builds a `zip` or `tar`/`gztar` archive and returns its path; `unpack_archive(file, folder)` reverses it. Do not unpack archives from untrusted sources without checking where the members land (for tar files, `tarfile` provides `filter="data"`, which became the default in Python 3.14 under PEP 706).
- `which("git")` finds an executable on `PATH` or returns `None`; it is the check to run before starting a subprocess (Chapter 12).

### Temporary files and folders

`tempfile` creates uniquely named files and folders in the system's temporary location and cleans them up. Use it instead of inventing names such as `/tmp/out.txt`, which can collide and which another user can pre-create.

`with tempfile.TemporaryDirectory() as d:` gives you the folder's name in `d` and deletes the folder and its contents when the block exits, even after an exception. `mkdtemp()` and `mkstemp()` are the low-level calls that do not clean up. `TemporaryFile()` makes an anonymous file, and `SpooledTemporaryFile(max_size=...)` keeps small data in memory and moves it to disk when it grows. In tests, pytest's `tmp_path` fixture (Chapter 15) gives each test its own folder.

`NamedTemporaryFile` gives you a file with a name that other programs can open, and that is where Windows differs: a file that is still open and set to delete on close cannot be opened a second time (on Linux and macOS the first block below prints `x`). The portable fix is `delete_on_close=False`, which defers the deletion to the end of the `with` block, so you can close the file, hand `f.name` to another program, and still get the cleanup:

```python
import tempfile
from pathlib import Path

with tempfile.NamedTemporaryFile("w", suffix=".txt") as f:
    f.write("x")
    f.flush()
    try:
        print(Path(f.name).read_text(encoding="utf-8"))
    except PermissionError as e:
        print("PermissionError", e.errno)

with tempfile.NamedTemporaryFile(
    "w", suffix=".txt", delete_on_close=False
) as f:
    f.write("x")
    f.close()
    print(Path(f.name).read_text(encoding="utf-8"))
```

```text
PermissionError 13
x
```

## Watching a folder

To react to new or changed files, the simplest approach is to poll: snapshot the folder's modification times, wait, snapshot again and compare.

```python
import tempfile
import time
from pathlib import Path


def snapshot(folder):
    files = folder.glob("*.csv")
    return {p.name: p.stat().st_mtime_ns for p in files}


with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / "a.csv").write_text("1\n")
    old = snapshot(folder)
    time.sleep(0.05)
    (folder / "a.csv").write_text("2\n")
    (folder / "b.csv").write_text("1\n")
    new = snapshot(folder)
    print("added", sorted(new.keys() - old.keys()))
    both = new.keys() & old.keys()
    print("edited", [k for k in both if new[k] != old[k]])
```

```text
added ['b.csv']
edited ['a.csv']
```

A real watcher wraps this in a `while True:` loop that compares each snapshot with the previous one, acts on the differences and calls `time.sleep(1)`; removed files are `old.keys() - new.keys()`. Use `st_mtime_ns` (an integer) rather than the float `st_mtime`, and remember that timestamps have limited resolution, so two writes within a few milliseconds can look identical. Polling is portable and a one- or two-second interval costs nothing on a small folder. For large trees or instant reaction, the `watchfiles` package (which Uvicorn's `--reload` uses when it is installed, Chapter 16) subscribes to the operating system's change notifications:

```python
from watchfiles import watch

for changes in watch("exports"):
    for change, path in changes:
        print(change.name, path)
```

Each iteration yields a set of `(Change, path)` pairs once events have settled briefly. Creating, modifying and deleting one file produced three batches containing `added`, `modified` and `deleted`. A file reported as `added` may still be half-written: producers should use the atomic write above, or the consumer should wait until the size stops changing.

## Dates and times

`datetime` has four main types: `date` (a calendar day), `time` (a time of day), `datetime` (both) and `timedelta` (a duration). The first rule is the distinction between **naive** and **aware** values. A naive `datetime` has no time zone (`tzinfo` is `None`): it says "12:00" without saying where. An aware one carries a `tzinfo` and names an exact instant. Mixing them is an error rather than a guess:

```python
>>> from datetime import datetime, timedelta, UTC
>>> naive = datetime(2026, 3, 29, 12, 0)
>>> aware = datetime(2026, 3, 29, 12, 0, tzinfo=UTC)
>>> naive < aware
TypeError: can't compare offset-naive and offset-aware ...
>>> naive - aware
TypeError: can't subtract offset-naive and offset-aware ...
>>> naive == aware
False
```

Ordering and subtraction raise; `==` silently returns `False`, so a naive value never equals an aware one. The convention that avoids these problems: **keep every `datetime` in your program aware and in UTC**, convert to a local zone only to display, and convert user input to UTC as soon as you read it.

`datetime.now(UTC)` returns the current aware UTC time. `datetime.now()` without an argument returns a **naive local** time, and `datetime.utcnow()` and `utcfromtimestamp()` return naive values that claim to be UTC; the last two are deprecated since 3.12 and warn. Use `datetime.now(UTC)` and `datetime.fromtimestamp(ts, UTC)`.

> **Coming from JS/TS.** `Date` is always an instant (milliseconds since the epoch), so JavaScript has no naive/aware split, but it also cannot hold "1 March, 10:00, zone unknown" or a date without a time, and it prints in the machine's zone. Python's `datetime` can hold both, which is why you must choose. Months are 1 to 12, not 0 to 11. The nearest JavaScript equivalent is the `Temporal` API (`PlainDateTime`, `ZonedDateTime`, `Duration`), not `Date`.

### Time zones with `zoneinfo`

`zoneinfo.ZoneInfo` looks up an IANA time zone by name and knows its daylight-saving rules:

```python
>>> from zoneinfo import ZoneInfo
>>> berlin = ZoneInfo("Europe/Berlin")
>>> t = datetime(2026, 3, 28, 12, 0, tzinfo=berlin)
>>> t.isoformat(), t.tzname()
('2026-03-28T12:00:00+01:00', 'CET')
>>> t.astimezone(UTC).isoformat()
'2026-03-28T11:00:00+00:00'
>>> ny = ZoneInfo("America/New_York")
>>> aware.astimezone(ny).hour
8
```

Two operations look alike and differ. `dt.replace(tzinfo=zone)` **attaches** a zone to the same wall-clock numbers, claiming "this was 12:00 in Berlin". `dt.astimezone(zone)` **converts** an aware value to the same instant in another zone. Calling `astimezone` on a naive value assumes the machine's local zone, which is rarely what you want.

> **Windows needs `tzdata`.** Linux and macOS ship the IANA time zone database. Windows does not, and Python does not bundle one, so on a Windows machine without the `tzdata` package `ZoneInfo("Europe/Berlin")` fails with `ZoneInfoNotFoundError: 'No time zone found with key Europe/Berlin'`. The machine used for this book did exactly that until `tzdata` was installed. Add `tzdata` as a dependency of any project that names a zone (`uv add tzdata`, or `tzdata; sys_platform == 'win32'` to install it only on Windows), and in slim Docker images.

### Daylight saving time

Adding a `timedelta` to an aware `datetime` is **wall-clock** arithmetic: it changes the local fields and keeps the zone, so "a day later" means the same local time tomorrow, which is not always 24 hours:

```python
>>> t = datetime(2026, 3, 28, 12, 0, tzinfo=berlin)
>>> nxt = t + timedelta(days=1)
>>> nxt.isoformat()
'2026-03-29T12:00:00+02:00'
>>> gap = nxt.astimezone(UTC) - t.astimezone(UTC)
>>> gap.total_seconds() / 3600
23.0
>>> later = t.astimezone(UTC) + timedelta(hours=24)
>>> later.astimezone(berlin).isoformat()
'2026-03-29T13:00:00+02:00'
```

Berlin moved its clocks forward on 29 March 2026, so that day had 23 hours. Subtracting two datetimes **in the same zone** also ignores the offset change and reports `1 day` (`nxt - t`); convert both to UTC to get the real 23 hours. The rule: for elapsed time (timeouts, expiry, rate limits) convert to UTC, add, and convert back; for "same time tomorrow" (a meeting, a daily report) add to the zoned value.

Local times can also be wrong in two ways. When clocks go forward, an hour does not exist (02:30 on 29 March in Berlin); when they go back, an hour happens twice (02:30 on 25 October). `datetime` raises for neither: a nonexistent time is read with the offset from before the change, and the `fold` attribute (0 or 1) picks the first or second occurrence of an ambiguous one. Store UTC and these cases cannot occur in your data; they appear only when you turn a user-typed local time into an instant.

### ISO 8601, `strftime` and `strptime`

For storing and exchanging timestamps use ISO 8601: `2026-03-01T10:00:00+00:00`. It sorts correctly as text, every language parses it and it carries the offset.

```python
>>> aware.isoformat(timespec="minutes")
'2026-03-29T12:00+00:00'
>>> datetime.fromisoformat("2026-03-01T10:00:00Z").tzinfo
datetime.timezone.utc
>>> datetime.fromisoformat("01/03/2026")
ValueError: Invalid isoformat string: '01/03/2026'
```

Since 3.11, `fromisoformat` accepts most ISO 8601 forms, including the `Z` suffix; earlier versions accepted only what `isoformat` writes, which is why older code uses `dateutil`. A string without an offset gives a naive result, so check `tzinfo` or attach the zone you know it is in. For other formats, `strftime` formats and `strptime` parses with codes such as `%Y`, `%m`, `%d`, `%H`, `%M`, `%S`, `%z`, `%A` and `%b`:

```python
>>> aware.strftime("%d %b %Y, %A %H:%M")
'29 Mar 2026, Sunday 12:00'
>>> datetime.strptime("03/04/2026 14:05", "%d/%m/%Y %H:%M")
datetime.datetime(2026, 4, 3, 14, 5)
>>> datetime.strptime("2026-13-01", "%Y-%m-%d")
ValueError: time data '2026-13-01' does not match format ...
```

`strptime` returns a naive value unless the format has `%z`. Names such as `%A` and `%b` follow the process locale, so use ISO 8601, not `strftime`, for data that machines exchange.

### `timedelta`

```python
>>> d = timedelta(days=1, hours=2, minutes=3)
>>> d, d.total_seconds(), d.days, d.seconds
(datetime.timedelta(days=1, seconds=7380), 93780.0, 1, 7380)
>>> datetime(2026, 3, 1) - datetime(2026, 1, 1)
datetime.timedelta(days=59)
```

A `timedelta` stores days, seconds and microseconds. `.seconds` is the leftover part of the day, not the total, so use `total_seconds()` for the whole duration. There are no months or years because they have no fixed length: "one month later" needs your own rule or `dateutil.relativedelta`. Subtracting two aware datetimes in UTC (or in different zones) gives the true elapsed time; when both share the same `ZoneInfo` zone, convert both to UTC first (as shown above) so DST transitions are not ignored. To measure how long code took, use `time.perf_counter()` or `time.monotonic()`, which do not jump when the system clock changes.

## Regular expressions

`re` is Python's regular-expression engine. The pattern syntax is close to JavaScript's; the differences are in the API. Write patterns as **raw strings**, `r"..."`: in a normal string `"\d"` is an invalid escape that Python warns about, and `"\b"` is a backspace. A raw string passes backslashes to the regex engine unchanged.

### `match`, `search` and `fullmatch`

```python
>>> import re
>>> s = "order 12 shipped, order 345 pending"
>>> re.match(r"order", s)
<re.Match object; span=(0, 5), match='order'>
>>> re.match(r"shipped", s) is None
True
>>> re.search(r"shipped", s)
<re.Match object; span=(9, 16), match='shipped'>
>>> re.fullmatch(r"\d+", "123"), re.fullmatch(r"\d+", "123x")
(<re.Match object; span=(0, 3), match='123'>, None)
```

- `re.search` finds the first match anywhere. This is what JavaScript's `regex.exec` and `str.match(/x/)` do.
- `re.match` matches only at the **start** of the string, without needing `^`.
- `re.fullmatch` requires the whole string to match, the safe choice for validation (JavaScript uses `^...$`).

Each returns a `Match` (truthy) or `None`, so `if m := re.search(...)` is the usual pattern. Python 3.15 adds `re.prefixmatch` and `Pattern.prefixmatch` as a clearer name for `match`, and soft-deprecates the old name: it will not be removed and does not warn, and code that must run on older versions should keep using `match`.

### Finding everything

```python
>>> re.findall(r"\d+", s)
['12', '345']
>>> re.findall(r"(order) (\d+)", s)
[('order', '12'), ('order', '345')]
>>> for m in re.finditer(r"order (\d+)", s):
...     print(m.start(), m.end(), m.span(1), m[1])
0 8 (6, 8) 12
18 27 (24, 27) 345
```

`findall` returns a list of strings, or, if the pattern has groups, the text of the group (one group) or a tuple of groups (several). Adding a group for grouping alone therefore changes the result's shape; use `(?:...)` for a group that should not capture. `finditer` yields `Match` objects with positions.

> **Coming from JS/TS.** There is no `/g` flag: the function decides. `search` is "first match"; `findall` and `finditer` are "all matches" (`str.matchAll`). `re.sub` replaces **every** occurrence by default, where `replace` with a string pattern replaces one; pass `count=1` for the first only. There is no `lastIndex` or sticky `/y`; compiled patterns take `pos` and `endpos` arguments instead. Named groups are `(?P<name>...)`; the JavaScript spelling `(?<name>...)` is an error in Python 3.15 (`unknown extension ?<n`). Replacement templates use `\1` and `\g<name>`, not `$1`. `\d` and `\w` match Unicode digits and letters unless you pass `re.ASCII`.

### Groups and substitution

```python
>>> pat = r"(?P<year>\d{4})-(?P<month>\d{2})"
>>> m = re.search(pat, "on 2026-03-01")
>>> m.group("year"), m["month"], m.groups()
('2026', '03', ('2026', '03'))
>>> m.groupdict()
{'year': '2026', 'month': '03'}
>>> re.sub(r"\d+", lambda m: str(int(m[0]) * 2), s)
'order 24 shipped, order 690 pending'
>>> pat = r"(?P<y>\d{4})-(?P<m>\d\d)"
>>> re.sub(pat, r"\g<m>/\g<y>", "2026-03")
'03/2026'
```

`m[0]` is the whole match, `m.groups()` a tuple of all groups and `m.groupdict()` the named ones. A group that took no part in the match is `None`, not an empty string. `re.sub(pattern, replacement, string)` takes a template or a **function** that receives each `Match` and returns the replacement text, the tool for any replacement that needs calculation. `subn` also returns the count, and `re.split` splits on a pattern.

### Flags, greedy and lazy, `re.escape`

```python
>>> re.findall("a", "AaA", re.IGNORECASE)
['A', 'a', 'A']
>>> re.findall(r"<.+>", "<a><b>")
['<a><b>']
>>> re.findall(r"<.+?>", "<a><b>")
['<a>', '<b>']
>>> re.escape("a.b*c(1)")
'a\\.b\\*c\\(1\\)'
```

The flags are `re.IGNORECASE` (`re.I`), `re.MULTILINE` (`re.M`, so `^` and `$` match at each line), `re.DOTALL` (`re.S`, so `.` matches a newline), `re.ASCII` and `re.VERBOSE`; combine them with `|`, or write `(?i)` inside the pattern. Quantifiers are **greedy** (`.+` takes as much as it can) unless followed by `?`. `re.escape` makes arbitrary text safe to embed in a pattern: use it whenever user input becomes part of a regex. `$` matches at the end of the string *and* before a final newline, so `re.search(r"a$", "a\n")` matches; use `\Z` or `fullmatch` for "the very end".

`re.compile(pattern, flags)` parses a pattern once and returns a `Pattern` with the same functions as methods. Since `re` caches recent patterns, compiling is mostly a way to name a pattern and define it once at module level. **Lookaheads** match without consuming characters: `(?=...)` requires a following match (so `re.findall(r"\d(?=px)", "1px 2")` returns `['1']`), and `(?!...)` requires that it does *not* follow. With `re.VERBOSE`, whitespace and `#` comments inside the pattern are ignored, which keeps a long pattern readable (write a literal space as `[ ]`):

```python
>>> TIME = re.compile(r"""
...     (?P<h>\d{1,2}) :   # hours
...     (?P<m>\d{2})       # minutes
... """, re.VERBOSE)
>>> TIME.search("at 9:05 pm").groupdict()
{'h': '9', 'm': '05'}
```

### Sharp edges

- Regex is the wrong tool for HTML, nested data and anything with a real parser: `json`, `csv`, `tomllib`, `html.parser`, `urllib.parse`.
- Nested quantifiers such as `(a+)+$` can take exponential time on input that almost matches (catastrophic backtracking), and `re` has no timeout. Applied to user input in a server, such a pattern can stall it. Keep patterns simple and bound the input length.

## A worked example

The script scans a folder of CSV exports named like `sales-north-2026.csv` (checked with a regex), reads each with `csv.DictReader`, parses amounts with `Decimal`, converts Berlin local timestamps to UTC ISO strings with `zoneinfo`, collects bad rows instead of stopping, and writes `summary.json` atomically. It builds its own sample folder, so you can run it as it is:

```python
import csv
import json
import os
import re
import tempfile
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

LOCAL = ZoneInfo("Europe/Berlin")
NAME = re.compile(
    r"sales-(?P<region>[a-z]+)-(?P<year>\d{4})\.csv"
)


def to_utc(text):
    naive = datetime.fromisoformat(text)
    utc = naive.replace(tzinfo=LOCAL).astimezone(UTC)
    return utc.isoformat(timespec="minutes")


def summarise(path):
    total, stamps, errors = Decimal(0), [], []
    with path.open(newline="", encoding="utf-8") as f:
        for n, row in enumerate(csv.DictReader(f), start=2):
            try:
                amount = Decimal(row["amount"])
                stamp = to_utc(row["placed_at"])
            except (
                InvalidOperation, ValueError, TypeError
            ) as e:
                name = type(e).__name__
                errors.append(f"line {n}: {name}")
            else:
                total += amount
                stamps.append(stamp)
    return {
        "rows": len(stamps),
        "total": total,
        "first": min(stamps, default=None),
        "last": max(stamps, default=None),
        "errors": errors,
    }


def write_json_atomic(path, data):
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", dir=path.parent, suffix=".tmp",
            delete=False, encoding="utf-8",
        ) as f:
            tmp = Path(f.name)
            json.dump(data, f, indent=2, default=str)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    except Exception:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
        raise


with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    (folder / "sales-north-2026.csv").write_text(
        "order,amount,placed_at\n"
        "1,19.99,2026-03-28 23:30\n"
        "2,5.01,2026-03-29 01:45\n"
        "3,oops,2026-03-29 08:00\n"
        "4,7.50,29.03.2026\n",
        encoding="utf-8",
    )
    (folder / "notes.csv").write_text("ignored\n")
    summary = {}
    for path in sorted(folder.glob("*.csv")):
        m = NAME.fullmatch(path.name)
        if m is not None:
            region, year = m.groups()
            summary[f"{region}-{year}"] = summarise(path)
    out = folder / "summary.json"
    write_json_atomic(out, summary)
    print(out.read_text(encoding="utf-8"))
    print(sorted(p.name for p in folder.iterdir()))
```

```text
{
  "north-2026": {
    "rows": 2,
    "total": "25.00",
    "first": "2026-03-28T22:30+00:00",
    "last": "2026-03-29T00:45+00:00",
    "errors": [
      "line 4: InvalidOperation",
      "line 5: ValueError"
    ]
  }
}
['notes.csv', 'sales-north-2026.csv', 'summary.json']
```

Points to notice:

- `notes.csv` is skipped because `fullmatch` on its name fails. Line numbers start at 2 because line 1 is the header, as in an editor.
- The amount and the timestamp are both parsed inside `try` and added only in `else`. An earlier draft added the amount first and counted the bad row in the total, a bug the `try`/`else` split (Chapter 7) prevents.
- `2026-03-29 01:45` in Berlin is 00:45 UTC because the clocks moved forward at 02:00, after it. `default=str` writes the `Decimal` as `"25.00"`, and no `.tmp` file is left after `replace`.

## Mental model checklist

- A `Path` is an object: `/` joins, `.name`, `.stem` and `.suffix` split, and the same object reads, writes, lists, copies and deletes.
- Text mode decodes and translates line endings; binary mode gives exact bytes. Pass `encoding="utf-8"` in libraries and `newline=""` for CSV.
- `csv` gives strings, `json` lacks dates and decimals (`default=`, `object_hook`), `tomllib` only reads, YAML is `safe_load` only, and `pickle.loads` runs code from the data.
- Keep datetimes aware and in UTC. Naive and aware values cannot be ordered or subtracted; `replace(tzinfo=)` attaches and `astimezone` converts.
- Adding a day to a zoned value is wall-clock arithmetic; use UTC for elapsed time. Windows needs `tzdata`.
- `search` finds, `match` anchors at the start, `fullmatch` validates; `findall` changes shape with groups; always raw strings.

## Key takeaways

- Use `pathlib` for all path handling.
- Open files in `with` blocks, state the encoding, and use `newline=""` with `csv`.
- Write results atomically: a temporary file in the same folder, then `Path.replace`.
- Convert types yourself after `csv`, and handle `json.JSONDecodeError` at the boundary where you parse outside data.
- Use `tomllib` for configuration you read, `yaml.safe_load` if you must read YAML, and never `pickle` untrusted data.
- Store timestamps as aware UTC ISO 8601 strings, convert to local zones only for display, and install `tzdata` on Windows.
- Use `re.fullmatch` to validate, named groups to read results and `re.sub` with a function to transform; keep patterns simple.

## Review Questions

1. What do `.name`, `.stem`, `.suffix`, `.suffixes` and `.parent` return for `Path("data/archive.tar.gz")`?
2. What does `Path("/srv") / "/etc" / "app"` evaluate to, and why does it matter when you join user-supplied names to a base folder?
3. Which calls create a folder with all missing parents without failing if it exists, and delete a file without failing if it is missing?
4. What is the difference between `Path.rename` and `Path.replace`? Which do you use to overwrite a target?
5. Which `Path` methods copy and move files, and since which version? How do `copy` and `copy_into` differ?
6. Why does `write_text("a\nb\n")` produce `\r\n` on Windows, and how do you stop it?
7. What do the modes `"r"`, `"w"`, `"a"` and `"x"` do to an existing file?
8. What happens when you read a file that is not valid UTF-8 with the default `errors` setting? Name two alternatives.
9. Why should library code pass `encoding="utf-8"` even on Python 3.15?
10. What does this print, and why?

    ```python
    with open("d.txt", "w", encoding="utf-8") as f:
        f.write("x")
        print(Path("d.txt").read_text("utf-8") == "x")
    ```

11. Why does `csv` need files opened with `newline=""`? What goes wrong on Windows without it?
12. `DictReader` yields `{"id": "7"}` for a row `7`. What type is the value, and where should it be converted?
13. What does `json.dumps({"d": date(2026, 1, 2)})` do? Write a `default=` function that handles dates and `Decimal`.
14. Which exception does `json.loads("{'a': 1}")` raise, and which attributes locate the error?
15. How do you read a TOML file with `tomllib`, and why in binary mode? How do you write TOML?
16. What does `yaml.safe_load("country: NO")` return, and what is the lesson?
17. Why is `pickle.loads(data)` dangerous, and when is `pickle` acceptable?
18. On Windows, calling `open(f.name)` inside `with tempfile.NamedTemporaryFile("w") as f:` raises `PermissionError`. Why, and what is the fix?
19. Describe a polling loop that detects new and changed files. Why prefer `st_mtime_ns`, and when use `watchfiles` instead?
20. What is the difference between a naive and an aware `datetime`? What do `<`, `-` and `==` do when you mix them?
21. What is the difference between `dt.replace(tzinfo=zone)` and `dt.astimezone(zone)`?
22. `ZoneInfo("Europe/Berlin")` raises `ZoneInfoNotFoundError` on a fresh Windows machine. Why, and what is the fix?
23. A job runs daily at 12:00 Berlin time. On the day the clocks go forward, how many real hours separate yesterday's run from today's? Which arithmetic gives "same local time" and which "exactly 24 hours later"?
24. What does `datetime.fromisoformat("2026-03-01T10:00:00Z")` return, and what changed in 3.11? Why avoid `datetime.utcnow()`?
25. What does this print, and why? Change the first pattern so it returns `['1', '2']`.

    ```python
    import re
    print(re.findall(r"(\d)(px)", "1px 2px"))
    print(re.findall(r"\d(?=px)", "1px 2"))
    ```

26. Explain `re.match`, `re.search` and `re.fullmatch`. Which do you use to validate an input field, and what does 3.15 add?
