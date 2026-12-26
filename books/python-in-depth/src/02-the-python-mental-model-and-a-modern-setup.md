# The Python Mental Model and a Modern Setup

This chapter gives you two things before any syntax: an accurate picture of what happens when Python runs your code, and a working project setup with the same tools used through the rest of the book. If you come from Node.js, most of the picture will feel familiar, a dynamic language with a runtime, a package registry and a package manager, but the details differ in ways that explain a lot of later surprises: where packages are installed, why there is a lock on threads, and why a file can be both a script and a module.

## What Python is today

"Python" is a language specification plus a reference implementation, **CPython**, written in C. When people say "Python 3.15" they mean CPython 3.15 almost every time, and so does this book. Other implementations exist (PyPy with a JIT compiler, MicroPython for microcontrollers, GraalPy on the JVM), but libraries are tested against CPython first, and C extensions such as NumPy and the Pydantic core are built for it.

A new feature release ships every year in early October. Each release gets about two years of bug-fix releases and then security fixes only, for five years in total. Python 3.15 came out in October 2026 and is supported until October 2031. The second number is the one that matters: there is no Python 4 on the roadmap, and "Python 3" today just means "Python".

> **Coming from JS/TS.** The split between language and runtime is similar to ECMAScript and V8/Node, except that Python has a single dominant runtime and the standard library ships with the interpreter. There is no separate "Node version" and "ECMAScript version" to track: the Python version is both.

### From source code to running program

CPython is an interpreter, but it does not walk your source text line by line. Running a file goes through three steps:

1. The source is **parsed** into an abstract syntax tree.
2. The tree is **compiled to bytecode**, instructions for CPython's virtual machine, one code object per module, function and class body.
3. The **evaluation loop** executes the bytecode.

You can see the bytecode with the `dis` module:

```python
import dis
def add_tax(price, rate=0.2):
    return price * (1 + rate)
dis.dis(add_tax)
```

On CPython 3.15 this prints:

```text
  2           RESUME                   0

  3           LOAD_FAST_BORROW         0 (price)
              LOAD_SMALL_INT           1
              LOAD_FAST_BORROW         1 (rate)
              BINARY_OP                0 (+)
              BINARY_OP                5 (*)
              RETURN_VALUE
```

You don't need to read bytecode to write Python, and the exact instructions change between versions (that is why they are not part of the language). Three things are worth taking away from it, though:

- **Compilation happens before the code runs.** A syntax error anywhere in a file stops the whole file before its first line executes. A *name* error, on the other hand, only appears when the line that uses the name runs, because names are looked up at run time.
- **Defaults are values stored on the function.** `rate=0.2` was evaluated once, when the `def` statement ran, and stored in `add_tax.__defaults__`. Chapter 4 shows why this matters when the default is a list.
- **`def` is a statement that runs.** It creates a function object and binds it to a name, like an assignment. The same is true of `class` and `import`.

When you import a module, CPython caches its bytecode in a `__pycache__` folder next to the source, in files such as `greet.cpython-315.pyc`. The next import skips parsing and compiling if the source has not changed. The script you run directly is not cached, only the modules it imports. Add `__pycache__/` to `.gitignore`; `uv` does this for you. If you never see the folder, check whether the `PYTHONDONTWRITEBYTECODE` environment variable is set: it turns the cache off.

Since 3.11 the evaluation loop is a **specializing adaptive interpreter**: after an instruction has run a few times with the same kinds of values, CPython replaces it with a faster version specialised for those types (for example an addition specialised for two `int`s). This is why modern Python is noticeably faster than Python 3.10 without any change to your code. There is also an experimental JIT compiler, available in the standard 3.15 builds but switched off by default (`sys._jit.is_enabled()` returns `False`). Nothing in this book depends on it.

### Everything is an object

In Python every value is an object with an identity, a type and a value, including numbers, functions, classes and modules:

```python
>>> type(42)
<class 'int'>
>>> type(len)
<class 'builtin_function_or_method'>
>>> (1).__add__(2)
3
>>> isinstance(3, object)
True
```

`1 + 2` is, roughly, a call to `int.__add__`. The double-underscore ("dunder") methods are how every operator, `len()`, iteration, `with` and attribute access are defined, and Chapter 6 is about them. JavaScript's split between primitives and objects does not exist: `int` is a class, and you can subclass it.

Python is **dynamically** and **strongly** typed. Variables have no type; values do, and a name can be rebound to a value of a different type:

```python
x = 5
print(type(x))   # <class 'int'>
x = "five"
print(type(x))   # <class 'str'>
```

But values are not converted behind your back:

```text
>>> "1" + 1
TypeError: can only concatenate str (not "int") to str
>>> 1 + "1"
TypeError: unsupported operand type(s) for +: 'int' and 'str'
```

> **Coming from JS/TS.** No implicit coercion between strings and numbers, and no `==` vs `===` split: Python's `==` never coerces across these types (`1 == "1"` is `False`). The one implicit conversion you will meet everywhere is *truthiness*, the rules for treating any value as true or false in an `if`; they differ from JavaScript's and are covered in Chapter 2.

Type hints (`def count_words(text: str) -> Counter[str]`) are annotations that the interpreter stores but does not enforce. They are checked by a separate tool, a type checker, exactly as `tsc` checks TypeScript, except that Python needs no compile step: the annotated file is valid, runnable Python. Chapter 9 covers typing in depth; this book uses hints from the start because they are the norm in modern code.

### The GIL and the free-threaded build

The standard CPython build has a **global interpreter lock** (GIL): only one thread at a time executes Python bytecode in a process. Threads still help with I/O, because a thread releases the GIL while it waits on a socket or a file, and many C extensions release it during long computations. But pure-Python CPU-bound code does not get faster with more threads.

Since 3.13 there is a second build of CPython, the **free-threaded** build, without the GIL; from 3.14 it is officially supported rather than experimental. It is a separate interpreter (`python3.15t`), not a switch on the normal one, and C extensions must be built for it. Chapter 14 covers when it is worth using. For everything else in this book, assume the standard build:

```python
import sys
print(sys._is_gil_enabled())   # True on the standard build
```

> **Coming from JS/TS.** Node runs your JavaScript on one thread and gives you an event loop for concurrency, plus worker threads with separate heaps. Python gives you real OS threads sharing one heap, an event loop (`asyncio`), and processes. Which one to use depends on whether the work is I/O-bound or CPU-bound; Chapter 14 is the decision guide.

### PyPI and packages

Third-party packages come from the **Python Package Index**, PyPI (pypi.org), the equivalent of the npm registry. A package is published as a **wheel** (a ready-to-install zip, possibly containing compiled code for a specific platform and Python version) and usually also as a **source distribution**. Installers prefer wheels; building from source needs a compiler and is the classic cause of installation failures on Windows.

Two names are easy to confuse: the **distribution name** you install (`pip install python-dateutil`) and the **import name** you use in code (`import dateutil`). They are often the same, but not always, and nothing enforces a link between them.

## Installing Python

You need a Python 3.15 interpreter on your machine, and you have three good options:

- **The official installers** from python.org. On Windows the recommended route is the **Python install manager**, available from the Microsoft Store or python.org, which provides the `py` command: `py install 3.15` installs a version, `py list` shows what you have, and `py -3.15` runs a specific one.
- **Your system package manager** on Linux (`apt`, `dnf`) or Homebrew on macOS. Be careful not to install packages into the system Python on Linux: the operating system's own tools depend on it, and modern distributions refuse `pip install` there for that reason.
- **uv**, which can download and manage Python versions itself: `uv python install 3.15`. If you already use uv for projects (next section), this is the simplest route, and uv will even fetch the right version automatically when a project asks for it.

Check what you have:

```bash
python --version          # macOS/Linux may need python3
uv python list --only-installed
```

```text
Python 3.15.2
```

## Projects with uv

**uv** is a fast package and project manager written in Rust. It replaces a pile of older tools (`pip`, `venv`, `pip-tools`, `pipx`, `pyenv` and most uses of Poetry) with one command, and it is the tool this book uses throughout. The older tools still work and you will see them in existing projects; the section on virtual environments explains what uv does underneath, so you can work with either.

Install uv with the official installer (see the uv documentation for the one-line command for your platform), with your package manager, or with `pip install uv`. Then create a project:

```bash
uv init hello
cd hello
```

In uv 0.13, `uv init` creates a **packaged project** with a `src/` layout:

```text
hello/
  .git/
  .gitignore
  .python-version
  README.md
  pyproject.toml
  src/
    hello/
      __init__.py
```

The `src/hello/__init__.py` file contains a `main` function:

```python
def main() -> None:
    print("Hello from hello!")
```

and `pyproject.toml` describes the project:

```toml
[project]
name = "hello"
version = "0.1.0"
description = "Add your description here"
readme = "README.md"
requires-python = ">=3.15"
dependencies = []

[project.scripts]
hello = "hello:main"

[build-system]
requires = ["uv_build>=0.13.17,<0.14.0"]
build-backend = "uv_build"
```

(uv also adds an `authors` entry taken from your Git configuration.) Run it:

```bash
uv run hello
```

```text
Hello from hello!
```

The first `uv run` did several things: it found a Python matching `.python-version` (downloading one if needed), created a virtual environment in `.venv`, installed the project into it, and ran the `hello` command defined under `[project.scripts]`. The value `hello:main` means "the `main` function in the `hello` module".

For a quick script that will never be installed as a package, `uv init --app --no-package` gives the older, flatter layout: a `main.py` and a `pyproject.toml` without `[build-system]` or `[project.scripts]`, run with `uv run main.py`. This book uses the packaged layout for anything with tests, because it guarantees that your tests import the code the same way users of the package would (Chapter 8 explains why the `src/` folder matters).

### Adding dependencies

```bash
uv add httpx                 # a runtime dependency
uv add --dev pytest ruff     # development-only tools
```

The first command adds `"httpx>=0.29.0"` to `dependencies`; the second creates a **dependency group**:

```toml
[dependency-groups]
dev = [
    "pytest>=9.2.0",
    "ruff>=0.17.8",
]
```

Both commands also update **`uv.lock`**, a lock file with the exact version and hashes of every package, direct and indirect, for every platform. Commit it for applications. `uv tree` shows the resolved graph, `uv sync` makes `.venv` match the lock file exactly (removing anything not in it), and `uv lock --upgrade-package httpx` moves one package to its newest allowed version.

The `dev` group is installed by default by `uv sync` and `uv run`, which is what you want on a development machine. A production install uses `uv sync --no-dev`.

### `pyproject.toml` compared to `package.json`

| npm / Node | uv / Python |
|---|---|
| `package.json` | `pyproject.toml` |
| `dependencies` | `[project] dependencies` |
| `devDependencies` | `[dependency-groups] dev` |
| `package-lock.json` | `uv.lock` |
| `node_modules/` | `.venv/` |
| `npm install` | `uv sync` |
| `npm install pkg` | `uv add pkg` |
| `npm run script` / `npx tool` | `uv run tool` |
| `npx pkg` (one-off, not installed) | `uvx pkg` |
| `npm install -g pkg` | `uv tool install pkg` |
| `"bin"` | `[project.scripts]` |
| `"engines"` | `requires-python` |
| `.nvmrc` | `.python-version` |

There is no `"scripts"` table for arbitrary shell commands: `[project.scripts]` defines installable *commands* that call Python functions. Teams use a `Makefile`, a task runner, or simply document `uv run pytest` and friends in the README.

The `[tool.*]` tables are where tools keep their configuration: `[tool.ruff]`, `[tool.pytest]`, `[tool.pyright]`. One file replaces `.eslintrc`, `.prettierrc`, `vitest.config.ts` and `tsconfig.json`.

### Single-file scripts with inline metadata

For a one-file script that needs a package, you don't need a project at all. Python has a standard for declaring dependencies in a comment block at the top of a script (PEP 723), and uv can write it for you:

```bash
uv add --script fetch.py httpx
```

```python
# /// script
# requires-python = ">=3.15"
# dependencies = [
#     "httpx>=0.29.0",
# ]
# ///
import httpx

print(httpx.__version__)
```

`uv run fetch.py` reads the block, builds a cached environment with `httpx` and runs the script. This is the best way to share small automation scripts, and Part II uses it often.

## Virtual environments

A **virtual environment** is a folder containing a link to a base interpreter plus its own `site-packages` directory where packages are installed. uv puts one in `.venv` inside each project. Its `pyvenv.cfg` records where it came from:

```text
home = C:\Python315
implementation = CPython
version_info = 3.15.2
include-system-site-packages = false
```

The `Scripts/` (Windows) or `bin/` (macOS/Linux) subfolder holds a `python` executable and one executable per installed command, `pytest`, `ruff` and your own `hello`. Running *that* `python` uses the environment's packages; nothing else is needed.

This is the biggest difference from Node. Node resolves `require` and `import` by walking up the directory tree looking for `node_modules`, so the location of the *file* decides what is found. Python resolves imports through `sys.path`, a list of directories decided by *which interpreter is running*. Run a file with the system Python and the packages in `.venv` are invisible, however close they are on disk.

There are three ways to use the right interpreter:

1. **`uv run ...`** picks the project's environment automatically, syncing it first. This is the default in this book.
2. **Activate** the environment: `source .venv/bin/activate` (macOS/Linux) or `.venv\Scripts\Activate.ps1` (PowerShell). Activation just puts the environment's `bin`/`Scripts` folder first on `PATH`, so `python` and `pytest` mean the environment's copies until you run `deactivate`.
3. **Call the executable directly**: `.venv/bin/python script.py`. This is what editors and scheduled jobs do.

If you work without uv, the standard-library equivalent is `python -m venv .venv`, then `pip install ...` with the environment activated. Never `pip install` into the interpreter you installed globally: different projects need different versions, and you will break one of them.

> **Coming from JS/TS.** `.venv` is the closest thing to `node_modules`, but it is tied to one interpreter version. If you upgrade Python or move the project between Windows and Linux, delete `.venv` and let `uv sync` rebuild it. Never commit it.

## Running Python code

### The REPL

Running `python` (or `uv run python` inside a project) with no arguments starts the interactive **REPL**. Since 3.13 it has colour, multi-line editing of whole blocks and simple commands: type `exit` or `quit` without parentheses to leave, `help` for help, F2 to browse history without the prompts and F3 for a paste mode that accepts whole blocks of code. Live **syntax highlighting** was added in 3.14.

```python
>>> words = "the cat and the hat".split()
>>> words
['the', 'cat', 'and', 'the', 'hat']
>>> len(words)
5
```

The REPL prints the `repr` of every expression's value, except `None`. The special name `_` holds the last non-`None` expression result (a call such as `print(5)` prints `5` and returns `None`, leaving `_` unchanged). Two built-in functions are worth using constantly: `help(obj)` shows documentation, and `dir(obj)` lists an object's attributes.

### Scripts, modules and `__name__`

A file of Python code is a **module**. You can run it as a script, `python greet.py`, or import it from another module, `import greet`. In both cases every top-level statement runs, top to bottom, once. The difference is the module's `__name__` variable: it is `"__main__"` for the file you ran and the module's name when it was imported. That gives the most recognisable idiom in Python:

```python
# greet.py
print(f"greet.py: __name__ is {__name__!r}")

def greet(name: str) -> str:
    return f"Hello, {name}!"

if __name__ == "__main__":
    print(greet("world"))
```

```python
# app.py
import greet

print(greet.greet("Ada"))
```

Running each file:

```text
$ python greet.py
greet.py: __name__ is '__main__'
Hello, world!
$ python app.py
greet.py: __name__ is 'greet'
Hello, Ada!
```

The guard keeps the "run me" code from running on import, so the same file can be a reusable module and a script. It also matters for `multiprocessing`: since Python 3.14, Linux defaults to `forkserver` (alongside `spawn` on Windows and macOS), so child processes re-import your main module on **all** major platforms by default (Chapter 14).

`python -m name` runs a module found on `sys.path` as `__main__`. That is how you run tools that live inside an environment without knowing where their executable is: `python -m pytest`, `python -m http.server 8000`, `python -m json.tool data.json`. It also puts the current working directory on `sys.path`, unlike a standalone script wrapper on `PATH`—useful when tests import a local package or module directly. It also runs a package that has a `__main__.py` file.

> **Coming from JS/TS.** ES modules are also singletons evaluated once and cached (so module-level mutable state is shared in both languages), and `import.meta.main` (Deno, Bun, recent Node) plays the role of `__name__ == "__main__"`. The difference is **encapsulation**: in ESM, unexported top-level bindings stay private and exports are read-only live bindings to importers; in Python, every top-level name becomes a public, mutable attribute on the module object (`import greet` lets callers read or even rebind `greet.x`). Chapter 8 covers the import system.

## Tooling

Two tools cover what ESLint, Prettier and `tsc` do for you in TypeScript (`ruff` replaces both ESLint and Prettier; `pyright` replaces `tsc`), and a third, `pytest`, replaces Vitest or Jest. Add `ruff` and `pytest` as development dependencies so everyone uses the same versions (and run `pyright` via `uvx pyright` or add it to dev too):

```bash
uv add --dev ruff pytest
```

**ruff** is a linter and formatter in one (also written in Rust, by the makers of uv). `ruff check` lints, `ruff check --fix` applies safe fixes, and `ruff format` formats code the way the older Black formatter does. Its default rule set is small; a sensible starting configuration in `pyproject.toml` is:

```toml
[tool.ruff]
line-length = 88

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP"]
```

These select pycodestyle errors (`E`), Pyflakes (`F`: undefined names, unused imports), import sorting (`I`), the bugbear rules for likely bugs (`B`) and pyupgrade (`UP`: rewrite old syntax for your target Python version).

**pyright** is a type checker (Microsoft's, also the engine of the Pylance VS Code extension). **mypy** is the original Python type checker and is still widely used; the two agree on almost everything in this book. Run pyright without installing it in the project with `uvx pyright`, or add it as a dev dependency. Chapter 9 configures it properly; until then the defaults are fine.

**pytest** is the test runner. Since pytest 9 it reads its configuration from a native `[tool.pytest]` table:

```toml
[tool.pytest]
testpaths = ["tests"]
```

It discovers files named `test_*.py`, runs every function whose name starts with `test`, and uses plain `assert` statements, rewriting them so that a failure shows the values involved. Chapter 15 covers it in depth.

For an editor, VS Code with the Python, Pylance and Ruff extensions is the most common setup; PyCharm is the other popular choice. Whatever you use, point it at the project's `.venv` interpreter. Most editors find it automatically; if imports are underlined as missing, that is the first thing to check.

## A complete first example

Here is a small but complete project: a command-line tool that prints the most common words in a text file. It uses only the standard library, has tests, and passes the linter and formatter.

```bash
uv init wordfreq
cd wordfreq
uv add --dev pytest ruff
```

Replace `src/wordfreq/__init__.py` with:

```python
"""Count the most common words in a text file."""

import argparse
import re
from collections import Counter
from pathlib import Path

WORD = re.compile(r"[a-z']+")


def count_words(text: str) -> Counter[str]:
    """Return how often each word appears, ignoring case."""
    return Counter(WORD.findall(text.lower()))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("-n", type=int, default=10)
    args = parser.parse_args()

    counts = count_words(args.path.read_text())
    for word, count in counts.most_common(args.n):
        print(f"{count:>6}  {word}")
```

A few things to notice, all covered properly in later chapters:

- The string on the first line is the module's **docstring**. It becomes `__doc__`, and the parser uses it as its description, so `wordfreq --help` shows it.
- `Counter` is a `dict` subclass that counts things; `most_common(n)` returns the `n` largest counts as `(word, count)` pairs, which the `for` loop **unpacks** into two variables.
- `f"{count:>6}"` right-aligns the number in six characters, using the format mini-language (Chapter 2).
- `Path.read_text()` reads the whole file. In 3.15 it decodes UTF-8 by default on every platform; in older versions the default encoding depended on the operating system's locale, a classic source of Windows-only bugs.
- `argparse` turns `type=Path` and `type=int` into conversions: `args.path` is a `Path` and `args.n` is an `int`.

Add `tests/test_wordfreq.py`:

```python
from wordfreq import count_words


def test_counts_words_case_insensitively():
    counts = count_words("The cat and the hat. THE END")
    assert counts["the"] == 3
    assert counts["cat"] == 1


def test_keeps_apostrophes_inside_words():
    assert count_words("don't stop")["don't"] == 1


def test_empty_text_has_no_words():
    assert count_words("") == {}
```

Add the ruff and pytest configuration from the previous section to `pyproject.toml`, create a `sample.txt` with a couple of sentences, and run everything:

```bash
uv run wordfreq sample.txt -n 3
uv run pytest
uv run ruff check
uv run ruff format --check
```

```text
     4  the
     2  fox
     2  dog

tests\test_wordfreq.py ...                     [100%]
============== 3 passed in 0.03s ==============

All checks passed!
2 files already formatted
```

(The sample file was "The quick brown fox jumps over the lazy dog. The dog doesn't care. The fox does.") The last test compares a `Counter` with an empty `dict` literal and passes, because equality between mappings compares their contents, not their types.

The tests import `wordfreq` as an installed package. That works because `uv run` installed the project into `.venv` in editable mode: the environment points at your `src/` folder, so edits take effect without reinstalling.

## Mental model checklist

- A file is a module; every top-level statement, including `def`, `class` and `import`, runs once, top to bottom, when the module is first loaded.
- Source is compiled to bytecode before it runs; syntax errors stop the whole file, name errors only stop the line that runs.
- Every value is an object with a type; names are untyped labels that can be rebound.
- Python never coerces between strings and numbers; type hints are not enforced at run time.
- Which packages are importable depends on which interpreter runs, not on where the file is.
- One project, one `.venv`, one `uv.lock`; `uv run` keeps them in sync.

## Key takeaways

- CPython is the reference implementation; a feature release ships every October and is supported for five years.
- Code is compiled to bytecode, cached in `__pycache__` for imported modules, and run by a specializing interpreter; a JIT exists but is off by default.
- The standard build has a GIL, so threads help with I/O but not with pure-Python CPU work; a free-threaded build (`python3.15t`) is officially supported since 3.14.
- uv manages Python versions, virtual environments, dependencies, lock files and tools. `uv init`, `uv add`, `uv run` and `uv sync` cover daily work.
- `pyproject.toml` is the single configuration file for the project and its tools; `uv.lock` pins everything.
- A virtual environment is an interpreter link plus a `site-packages` folder; imports resolve through the running interpreter's `sys.path`.
- `if __name__ == "__main__":` separates "run as a script" from "imported as a module"; `python -m` runs a module as the main program.
- ruff (lint and format), pyright (types) and pytest (tests) are the standard tool trio.

## Review Questions

1. What is the difference between "Python" and "CPython", and which one does a version number such as 3.15 refer to in practice?
2. How long is a Python feature release supported, and in which month are new feature releases published?
3. Name the three steps CPython takes to run a source file.
4. A file has a syntax error on its last line and a `print("start")` on its first. What happens when you run it, and why?
5. A function body refers to a name that is not defined anywhere. When is the error reported: when the `def` runs, or when the function is called? Why?
6. Where does `rate=0.2` in `def add_tax(price, rate=0.2)` get stored, and when is `0.2` evaluated?
7. What is in a `__pycache__` folder, which files get an entry there, and what environment variable stops it from being written?
8. What does the specializing adaptive interpreter do, and does your code need to change to benefit from it?
9. What does `type(len)` return, and what does that tell you about functions in Python?
10. Explain the statement "Python is dynamically but strongly typed" with one example of each half.
11. What does `1 == "1"` evaluate to in Python, and why is there no `===` operator?
12. What does the GIL prevent, and what kinds of work still benefit from threads in the standard build?
13. How do you get a CPython without the GIL, and what must C extensions do to work with it?
14. What is a wheel, and why do installers prefer wheels to source distributions?
15. Give an example of why the name you install a package under may differ from the name you import it with.
16. After `uv init demo`, which files does uv 0.13 create, and what does the `[project.scripts]` entry `demo = "demo:main"` mean?
17. List four things the first `uv run` in a fresh project does before running your command.
18. What is the difference between `uv add pytest` and `uv add --dev pytest` in `pyproject.toml`?
19. What does `uv sync` do that `uv add` does not, and what does `uv sync --no-dev` leave out?
20. Map these npm commands to their uv equivalents: `npm install`, `npm install -g cowsay`, `npx cowsay hi`.
21. What problem does the `# /// script` block solve, and how do you run a script that has one?
22. What does activating a virtual environment change, exactly?
23. Your colleague runs `python script.py` with the system interpreter inside a project folder that has a populated `.venv`, and gets `ModuleNotFoundError: No module named 'httpx'`. Explain why, and give two ways to fix the command.
24. Why should `.venv` never be committed, and what should you do after upgrading Python from 3.14 to 3.15?
25. A module `tools.py` contains `print("loading tools")` at the top level and is imported by three other modules in the same program. How many times is the line printed?
26. What is the value of `__name__` in `greet.py` when you run `python greet.py`, and when `app.py` does `import greet`?
27. Give two reasons to use `python -m pytest` instead of `pytest`.
28. Which two tools replace ESLint, Prettier and `tsc` in this book's setup, which third tool replaces Vitest/Jest, and where is each one configured?
29. In the `wordfreq` example, why does `assert count_words("") == {}` pass even though `count_words` returns a `Counter`?
30. Why can the tests in `tests/` do `from wordfreq import count_words` without any path manipulation?
