# Modules, Packages and Project Layout

Chapter 1 showed that a file is a module and that `uv` installs your project into a virtual environment. This chapter explains what actually happens when you write `import`: where Python looks, what it caches, what names an import binds, and why the answers produce some well-known errors: circular imports, "attempted relative import with no known parent package", and a file called `random.py` that breaks the standard library. It then covers the 3.15 feature that changes how imports cost time at startup, explicit lazy imports, and finishes with the practical side: project layout, dependency declarations and building and publishing a package.

All output in this chapter comes from CPython 3.15.2 and uv 0.13. Long Windows paths in error messages are shortened to `...`.

## A module is an object

When Python imports a module for the first time it does three things:

1. **Finds** the source (or compiled) file.
2. **Creates a module object** and stores it in the `sys.modules` dictionary under the module's name.
3. **Executes** the module's code from top to bottom, with the module object's `__dict__` as the global namespace.

Every later import of the same name finds the object in `sys.modules` and stops there: the code does not run again. Given a module `settings.py`:

```python
print("loading settings")
DEBUG = False


def enable():
    global DEBUG
    DEBUG = True
```

and a program that imports it in three different ways:

```python
import sys

import settings
import settings as s2
from settings import DEBUG

print(settings is s2, "settings" in sys.modules)
settings.enable()
print(settings.DEBUG, DEBUG)
print(type(settings), settings.__name__)
```

the output is:

```text
loading settings
True True
True False
<class 'module'> settings
```

`loading settings` appears once. `settings` and `s2` are the same object. And the second line shows the most important rule of this chapter.

### What an import binds

Each form of `import` binds names in the **importing** module's namespace:

| Statement | Binds |
|---|---|
| `import settings` | `settings` → the module object |
| `import settings as cfg` | `cfg` → the module object |
| `import shop.billing.tax` | `shop` → the top-level package |
| `from settings import DEBUG` | `DEBUG` → the object `settings.DEBUG` referred to *at import time* |
| `from shop.billing import tax` | `tax` → the submodule |

`from settings import DEBUG` copies a reference, like an assignment `DEBUG = settings.DEBUG`. When `enable()` later rebinds `settings.DEBUG` to `True`, the importer's own `DEBUG` still refers to `False`. To see changes made after import, keep the module and look the attribute up when you need it: `settings.DEBUG`.

> **Coming from JS/TS.** ES module imports are **live bindings**: `import { DEBUG } from "./settings.js"` always sees the exporter's current value. Python's `from ... import` is a one-time copy of a reference. If the value is a mutable object (a list, a dict, an instance), both sides share the object, so mutations are visible; *rebinding* the name in the other module is not.

`import shop.billing.tax` is the one surprising row: it binds `shop`, not `tax`, and you then write `shop.billing.tax.with_tax(...)`. The import loads `shop`, then `shop.billing`, then `shop.billing.tax`, and sets each submodule as an attribute of its parent package.

### `__all__` and `import *`

`from module import *` binds every public name in the module, meaning every name that does not start with an underscore, unless the module defines `__all__`, a list of the names that `*` should export. Avoid `import *` in code: it hides where names come from and can silently replace names you already had. Its legitimate uses are the REPL and a package's `__init__.py` that re-exports a submodule's API. `__all__` is still worth defining in library modules, because type checkers and documentation tools treat it as the declaration of the public API.

### Importing by name at run time

`importlib.import_module("shop.billing.tax")` imports a module whose name is a string, which is how plugin systems and frameworks load code named in configuration. It returns the module object and goes through `sys.modules` like any other import.

`importlib.reload(module)` re-executes a module's code into the *same* module object. Objects created from the old code (instances, functions bound with `from ... import`) are not updated, so reload is a REPL convenience, not a hot-reload mechanism for applications. Development servers that reload, such as Uvicorn's `--reload` in Part III, restart the whole process instead.

## How Python finds a module

Imports are resolved by searching the directories in **`sys.path`**, a plain list of strings, in order. In a uv project it looks like this (abbreviated):

```text
''                   the current directory (python -c)
...\python315.zip
...\DLLs
...\Lib              the standard library
...\Python315
...\.venv
...\site-packages    the environment's packages
...\src              added by the editable install
```

The first entry depends on how Python was started:

- `python script.py`: the directory **containing the script**.
- `python -m package.module` or `python -c ...`: the **current working directory**.
- The interactive REPL: the current working directory.

After that come any directories in the `PYTHONPATH` environment variable, the standard library, and the environment's `site-packages`. The last entry, `src`, comes from a `.pth` file in `site-packages`: that is how an **editable install** works. `uv run` installs your project in editable mode, which means a one-line `.pth` file that adds your `src` folder to `sys.path`, so edits take effect without reinstalling.

The first match wins. That rule is behind one of the most common beginner bugs: a file in your project with the same name as a standard-library module **shadows** it. A script `dice.py` that does `import random`, sitting next to a file called `random.py`, imports the local file. Python 3.13 and later explain this in the error message when the local file lacks what you asked for:

```text
my random
AttributeError: module 'random' has no attribute 'randint'
```

followed by the hint: *consider renaming '...\random.py' since it has the same name as the standard library module named 'random' and prevents importing that standard library module*. Avoid naming your files after standard-library modules (`random`, `logging`, `email`, `test`, `types`, `queue`) or after packages you install.

Underneath, the import system is pluggable: `sys.meta_path` holds **finders**, objects whose `find_spec()` returns a `ModuleSpec` containing a **loader** that creates and executes the module. This is how Python imports from zip files, how editable installs can be implemented, and how tools such as pytest rewrite `assert` statements in test modules as they are imported. You rarely need to touch it, but it explains why "a module" can come from places other than a `.py` file.

## Packages

A **package** is a module that can contain other modules. On disk it is a directory, normally with an `__init__.py` file. Here is the package used for the rest of this chapter, in a uv project called `shop`:

```text
shop/
  pyproject.toml
  src/
    shop/
      __init__.py
      __main__.py
      billing/
        __init__.py
        invoice.py
        tax.py
```

`src/shop/billing/tax.py`:

```python
RATE = 0.2


def with_tax(amount: float) -> float:
    return round(amount * (1 + RATE), 2)
```

`src/shop/billing/invoice.py`:

```python
from dataclasses import dataclass

from .tax import with_tax


@dataclass
class Invoice:
    customer: str
    net: float

    def total(self) -> float:
        return with_tax(self.net)
```

`src/shop/__init__.py`:

```python
"""A tiny shop package."""

from shop.billing.invoice import Invoice

__all__ = ["Invoice"]
__version__ = "0.1.0"
```

`billing/__init__.py` is empty. Importing a package executes its `__init__.py`, and the resulting module object becomes the package. Its `__path__` attribute lists the directories to search for submodules; that attribute is what makes a module a package. `__init__.py` is the place to define a package's public API: here, users can write `from shop import Invoice` without knowing that it lives in `shop.billing.invoice`.

```python
>>> import shop
>>> import shop.billing.tax as t
>>> t.__name__, t.__package__
('shop.billing.tax', 'shop.billing')
>>> hasattr(t, "__path__"), hasattr(shop, "__path__")
(False, True)
```

Keep `__init__.py` light. Everything it imports is loaded by every user of the package, even one that only wants `shop.billing.tax`, and expensive imports there slow down every program that touches the package. That is exactly the problem lazy imports solve, later in this chapter.

A submodule becomes an attribute of its parent package only once it has been imported. `import shop` followed by `shop.billing.tax.RATE` works here only because `shop/__init__.py` imports `shop.billing.invoice`, which imports `tax`. Without that chain, it would raise `AttributeError`, and the correct code is to import the submodule you use: `import shop.billing.tax`.

### Namespace packages

A directory **without** `__init__.py` can still be imported: it becomes a **namespace package**, whose `__file__` is `None` and whose `__path__` can combine directories of the same name from several places on `sys.path`. They exist so that separately installed distributions can contribute modules to one package name (for example `google.cloud.storage` and `google.cloud.pubsub`). For your own code, always add `__init__.py`: a namespace package created by accident hides mistakes such as a missing file, and some tools don't discover them.

### Absolute and relative imports

Inside a package you can import siblings in two ways:

```python
from shop.billing.tax import with_tax   # absolute
from .tax import with_tax               # relative
from ..billing.tax import with_tax      # one level up
```

A leading dot means "the package this module belongs to"; each extra dot goes one level up. Relative imports are resolved from the module's `__package__`, not from its location on disk, so they only work in a module that was imported **as part of a package**. Running a file inside a package directly breaks them:

```text
$ uv run python src/shop/billing/invoice.py
ImportError: attempted relative import with no known
parent package
```

(The message is one line; it is wrapped here to fit the page.)

Run with the file path, `invoice.py` is the module `__main__`, with no parent package. Either run it as a module, `python -m shop.billing.invoice`, which sets up the package correctly, or (better) don't run library modules directly at all: put entry points in `__main__.py` or a CLI module.

Both styles are fine. PEP 8 recommends absolute imports; relative imports keep a package movable and short. Ruff's `I` rules sort either style; the `TID` rules can ban relative imports if your team prefers. Pick one per project.

> **Coming from JS/TS.** In ESM, `./tax.js` is relative to the **file**; in Python, `.tax` is relative to the **package**, and a module has a package only when it was imported through one. There are no file extensions in import statements and no `index.js`: `__init__.py` plays that role.

### `__main__.py` and `python -m`

A package can be run with `python -m package` if it has a `__main__.py`. `src/shop/__main__.py`:

```python
import sys

from shop import Invoice


def main() -> None:
    net = float(sys.argv[1]) if len(sys.argv) > 1 else 100
    print(Invoice("Ada", net).total())


if __name__ == "__main__":
    main()
```

Point the project's command at it in `pyproject.toml`:

```toml
[project.scripts]
shop = "shop.__main__:main"
```

Both ways of running it now work:

```text
$ uv run python -m shop 50
60.0
$ uv run shop 10
12.0
```

## Circular imports

Because a module is registered in `sys.modules` *before* its code runs, an import that loops back finds a **partially initialised** module: whatever top-level code has run so far, and nothing else. Two modules that import names from each other:

```python
# orders.py
from customers import Customer


class Order:
    pass
```

```python
# customers.py
from orders import Order


class Customer:
    pass
```

A program that does `import orders` fails:

```text
ImportError: cannot import name 'Order' from 'orders'
```

Here is the sequence. `orders` starts running and immediately imports `customers`. `customers` starts running and asks for `Order` from `orders`, which is in `sys.modules` but has not reached its `class Order` line yet. On 3.14 and 3.15 the message continues with a misleading hint, *consider renaming '...\orders.py' if it has the same name as a library you intended to import*. The real cause is the cycle, not the name.

The fixes, in order of preference:

1. **Break the cycle in the design.** Usually both modules depend on something that belongs in a third module that neither of them imports back.
2. **Import the module, not the name.** `import customers` succeeds on a partially initialised module, because it only binds the module object. The attribute is looked up later, when a function runs:

```python
# orders.py
import customers


class Order:
    def owner(self):
        return customers.Customer()
```

   With `customers.py` changed the same way (`import orders`), `type(orders.Order().owner()).__name__` is `'Customer'`.
3. **Import inside the function** that needs the name. This defers the import to call time; it costs a dictionary lookup in `sys.modules` on each call after the first.
4. **For type annotations only**, import under `if TYPE_CHECKING:` (from `typing`). Type checkers see the import; at run time the block never executes, and since annotations are evaluated lazily (Chapter 9), using the name in an annotation does not fail.

> **Coming from JS/TS.** ES modules tolerate many cycles, because live bindings are filled in later and hoisted function declarations exist before the module body runs. Python executes the module body in order, and `from x import name` needs `name` to exist *now*. Code that worked as a cycle in TypeScript often needs restructuring when ported.

## Explicit lazy imports (new in 3.15)

Imports run code, and code takes time. A command-line tool that imports a large library at the top of its main module pays for it on every run, including `--help`. You can measure it with `-X importtime`, which prints one line per imported module with its own time and cumulative time in microseconds:

```text
$ python -X importtime -c "import json"
...
import time:       629 |        629 |   json.encoder
import time:       853 |      13413 | json
```

The traditional fix was to move imports into the functions that need them. Python 3.15 adds a keyword for this (PEP 810). A **lazy import** binds the name immediately but does not load the module until the name is first used:

```python
import sys
lazy import json

print("json loaded?", "json" in sys.modules)
print(json.dumps([1]))
print("json loaded?", "json" in sys.modules)
```

```text
json loaded? False
[1]
json loaded? True
```

The `from` form works too, and the module is loaded the first time the name is used:

```python
import sys
lazy from decimal import Decimal

print("decimal" in sys.modules)
x = Decimal("1.5")
print(x, "decimal" in sys.modules)
```

```text
False
1.5 True
```

The rules are deliberately strict:

- `lazy` is allowed only at **module top level** (top-level `if` blocks are permitted too). Inside a function the compiler stops with `SyntaxError: lazy import not allowed inside functions`; inside a class body with `SyntaxError: lazy import not allowed inside classes`; inside `try` it says `lazy import not allowed inside try/except blocks`, and `lazy from os import *` is rejected too.
- **Errors move to first use.** `lazy import nonexistent_module` succeeds; the `ModuleNotFoundError` is raised by the line that first touches the name. That is why `try`/`except ImportError` around a lazy import is forbidden: it could never catch anything.
- `lazy` is a **soft keyword**: it only has this meaning in front of `import` or `from`, so existing code that uses `lazy` as a variable name still works.
- Side effects of the imported module (registering plugins, configuring logging) happen at first use, not at the import line. Don't make imports lazy if you rely on those effects.

There are also global controls, mostly for applications and tools rather than libraries:

- `python -X lazy_imports=all` (or the `PYTHON_LAZY_IMPORTS` environment variable) makes every eligible top-level import lazy; `normal`, the default, makes only the ones marked `lazy` lazy. `sys.get_lazy_imports()` reports the mode, and `sys.set_lazy_imports()` changes it.
- A module can list names in `__lazy_modules__ = ["json"]`; a plain `import json` in that module is then treated as lazy on 3.15, and as an ordinary import on older versions, which ignore the variable. This is how a library can adopt lazy imports while still supporting 3.14.
- `sys.set_lazy_imports_filter()` installs a function that can veto laziness for particular modules.

Use lazy imports for heavy, optional dependencies in CLI entry points and package `__init__.py` files. Leave ordinary imports alone: most modules are cheap, and an eager import fails early, where you expect it.

## Project layout

Here is the layout this book uses for every project, the one `uv init` creates:

```text
project/
  pyproject.toml
  uv.lock
  README.md
  src/
    package_name/
      __init__.py
      ...
  tests/
    test_something.py
```

The **`src/` layout** puts the importable package one level down, in a directory that is *not* on `sys.path` by default. The alternative, the **flat layout**, puts `package_name/` next to `pyproject.toml`. The difference shows up in testing. With a flat layout, running tests from the project root (which is on `sys.path`) imports the package straight from the working copy, whether or not it is installed correctly, so a file missing from the built package, or a packaging mistake, never shows up in your tests. With a `src/` layout, the tests can only import the package through the installed (editable) copy, so they test what users will get. It also prevents a stray module in the root from shadowing an installed one.

Tests live in a top-level `tests/` directory that is not part of the package. pytest's default import mode finds test modules without `tests/__init__.py`; Chapter 15 covers its options.

Applications that will never be distributed can use the flat `uv init --app --no-package` layout from Chapter 1; once a project has more than a couple of modules or a test suite, the packaged `src/` layout costs nothing extra.

## Declaring dependencies

`pyproject.toml` has three places for dependencies, and they mean different things:

```toml
[project]
dependencies = [
    "httpx>=0.29.0",
]

[project.optional-dependencies]
excel = [
    "openpyxl>=3.1.5",
]

[dependency-groups]
dev = ["pytest>=9.2.0"]
lint = ["ruff>=0.17.8"]
```

- **`dependencies`** are required to use the package and are published in its metadata. `uv add httpx` adds here.
- **Optional dependencies**, or **extras**, are published too, and users opt in: `pip install shop[excel]`. Use them for features with heavy dependencies. `uv add --optional excel openpyxl` adds here.
- **Dependency groups** are local to the project and never published: test runners, linters, documentation tools. `uv add --dev pytest` adds to the `dev` group; `uv add --group lint ruff` creates another.

`uv sync` installs the dependencies and the `dev` group by default. `--extra excel` or `--all-extras` adds extras, `--group lint` or `--all-groups` adds groups, `--no-dev` leaves the dev group out, and `--locked` fails instead of updating a stale `uv.lock` (use it in CI).

### Version specifiers

| Specifier | Meaning |
|---|---|
| `httpx>=0.29` | 0.29 or later |
| `httpx>=0.29,<1` | at least 0.29, below 1.0 |
| `httpx~=0.29.0` | compatible release: `>=0.29.0`, `==0.29.*` |
| `httpx==0.29.0` | exactly this version |
| `httpx!=0.28.1` | anything but this version |

For **libraries**, declare the widest range you have tested, usually just a lower bound. Upper bounds on a library's dependencies cause unsolvable conflicts for its users. For **applications**, the lock file pins exact versions, so the ranges in `pyproject.toml` only say what upgrades you allow.

Python has no `^` operator, and there is no equivalent of npm's nested `node_modules`: an environment holds **one** version of each distribution, so every package in it must agree on a version that satisfies all their ranges. When `uv add` reports a resolution conflict, it lists the chain of requirements that disagree.

## Building and publishing

A **build backend** turns your project into distributions. uv's own backend, `uv_build`, is declared in `[build-system]` by `uv init`; others you will meet are `hatchling`, `setuptools`, `flit-core` and `maturin` (for Rust extensions). `uv build` produces both kinds of distribution:

```text
$ uv build
Building wheel from source distribution...
Successfully built dist\shop-0.1.0.tar.gz
Successfully built dist\shop-0.1.0-py3-none-any.whl
```

The wheel's name encodes its compatibility: `py3-none-any` means any Python 3, no ABI requirement, any platform, as you get for pure-Python code. A wheel with C extensions has a name like `cp315-cp315-win_amd64`. Inside, a wheel is a zip file with the package and a `.dist-info` folder of metadata:

```text
shop/__init__.py
shop/__main__.py
shop/billing/__init__.py
shop/billing/invoice.py
shop/billing/tax.py
shop-0.1.0.dist-info/WHEEL
shop-0.1.0.dist-info/entry_points.txt
shop-0.1.0.dist-info/METADATA
shop-0.1.0.dist-info/RECORD
```

`entry_points.txt` is where `[project.scripts]` ends up:

```text
[console_scripts]
shop = shop.__main__:main
```

When an installer sees this, it creates a small `shop` executable in the environment's `bin`/`Scripts` folder that imports `shop.__main__` and calls `main()`. Installed metadata is readable at run time with `importlib.metadata`: `importlib.metadata.version("shop")` returns `'0.1.0'`, which is better than keeping a separate `__version__` string in sync by hand.

`uv version --bump minor` updates the version in `pyproject.toml` (0.1.0 to 0.2.0); `uv version` prints it.

To publish to PyPI, create an account, then run `uv publish`, which uploads everything in `dist/`. Try it against TestPyPI first (`--index testpypi` once the index is configured). From GitHub Actions, prefer **trusted publishing**, where PyPI trusts the CI job's identity and no long-lived token exists. Never publish a name you haven't checked is free and appropriate: names on PyPI are global and first come, first served.

To install a command-line tool from a project or from PyPI into its own isolated environment, use `uv tool install .` or `uv tool install shop`.

## ES modules compared with Python imports

| Concept | ES modules | Python |
|---|---|---|
| Unit | file | file (module) or directory (package) |
| Resolution | relative to the importing file, then `node_modules` up the tree | `sys.path` of the running interpreter |
| Default export | `export default` | none; import the module or a name |
| Named import | live binding | copy of the reference at import time |
| Namespace import | `import * as m` | `import m` |
| Re-exports | `export { x } from` | import the name in `__init__.py`, list in `__all__` |
| Evaluation | once, cached | once, cached in `sys.modules` |
| Cycles | often tolerated | fail on `from x import name` |
| Lazy loading | `await import()` | `lazy import` (3.15), or import inside a function |
| Entry point detection | `import.meta.main` (Node 24+/Deno/Bun) | `__name__ == "__main__"` |
| Package manifest | `package.json` `exports` | `pyproject.toml`, `__init__.py` |

## Mental model checklist

- An import finds a module, creates it in `sys.modules`, then runs it once; every later import returns the cached object.
- `import m` binds a module; `from m import x` binds whatever `m.x` was at that moment.
- `sys.path` decides what can be imported, and its first entry depends on how Python was started.
- A package is a module with a `__path__`, normally a directory with `__init__.py`; relative imports need a parent package.
- Cycles fail when a module asks for a name that its partner has not defined yet.
- `lazy import` defers loading, and loading errors, to first use, and only at module top level.
- `src/` layout makes tests import the installed package; dependencies, extras and dependency groups have different audiences.

## Key takeaways

- Modules are objects cached in `sys.modules`; their top-level code runs once per process.
- `from module import name` does not see later rebindings; use `module.name` for values that change.
- Name your files so they don't shadow standard-library modules; 3.13+ points this out in error messages.
- Run code inside a package with `python -m package.module` or through an entry point, never as a file path.
- Fix circular imports by moving shared code, importing modules instead of names, importing inside functions, or `TYPE_CHECKING` for annotations.
- Python 3.15's `lazy import` cuts startup time for heavy imports; `__lazy_modules__` adopts it while staying compatible with older versions.
- Use the `src/` layout, `[project] dependencies` for requirements, extras for optional features and dependency groups for tooling.
- `uv build` makes an sdist and a wheel; `[project.scripts]` becomes `console_scripts` entry points; `uv publish` uploads, preferably with trusted publishing.

## Review Questions

1. List the three things Python does the first time a module is imported.
2. A module prints `"loading"` at its top level and is imported by five modules in one program. How many times is `"loading"` printed, and where does Python look before loading a module again?
3. `config.py` contains `LEVEL = "info"` and a function that sets the global `LEVEL = "debug"`. Module `a` does `from config import LEVEL`, then calls the function. What is `a.LEVEL`, and what is `config.LEVEL`?
4. How does the answer to question 3 differ from the behaviour of an ES module named import?
5. After `import shop.billing.tax`, which name is bound in the importing module, and how do you call `with_tax`?
6. What does `__all__` control, and why is it still useful if nobody uses `import *`?
7. What is `importlib.import_module` for, and why is `importlib.reload` a poor way to update a running application?
8. What is the first entry of `sys.path` when you run `python tools/report.py`, and when you run `python -m tools.report`?
9. A project contains `email.py` and a script that does `import smtplib`. Why might that break, and what does Python 3.13+ suggest in the error?
10. How does an editable install make `src/shop` importable without copying it into `site-packages`?
11. What makes a module a package, and what happens when a package is imported?
12. Why should `__init__.py` be kept light?
13. `import shop` followed by `shop.reports.monthly()` raises `AttributeError`, although `shop/reports.py` exists and defines `monthly`. Why, and what is the fix?
14. What is a namespace package, when is it useful, and why should your own packages have `__init__.py` anyway?
15. What does `from ..billing.tax import with_tax` mean, and what is it resolved against?
16. Why does `python src/shop/billing/invoice.py` fail with "attempted relative import with no known parent package", and how should you run it instead?
17. What must a package contain for `python -m shop` to work?
18. Explain step by step why two modules that each do `from other import Name` at the top fail to import.
19. Give three ways to fix a circular import, in order of preference.
20. Why does `import customers` succeed in a cycle where `from customers import Customer` fails?
21. How do you import a name only for type annotations, and why does that not fail at run time?
22. What does `-X importtime` print, and what problem does it help you find?
23. What does `lazy import json` do at the import line, and when is the module actually loaded?
24. Where is `lazy import` not allowed, and why is it forbidden inside `try`/`except ImportError`?
25. How can a library use lazy imports on 3.15 while still running on 3.14?
26. Explain the advantage of the `src/` layout over the flat layout for testing.
27. What is the difference between `[project] dependencies`, `[project.optional-dependencies]` and `[dependency-groups]`? Which ones end up in the published package metadata?
28. What does `~=0.29.0` allow, and why should libraries avoid upper bounds on their dependencies?
29. What do the parts of the wheel name `shop-0.1.0-py3-none-any.whl` mean, and what does `[project.scripts]` turn into inside the wheel?
30. How can a running program find its own installed version without a hard-coded `__version__`?
