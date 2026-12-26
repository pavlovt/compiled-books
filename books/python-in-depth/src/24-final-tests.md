# Final Tests

Six tests, each covering several chapters and growing harder: Test 1 checks the foundations of the language, and Test 6 goes into descriptors, asyncio cancellation, free-threading, async database access and deployment decisions. The answers are in the next chapter, "Final Tests: Answer Key"; try each test with the chapters closed before you look.

Each test has five sections: multiple choice, code reading, find the bug, short answer, and scenario or design questions, where there is more than one good answer and the key explains the trade-offs.

Conventions used in the code-reading questions:

- Unless a question says otherwise, snippets are complete programs run with CPython 3.15.2 (standard build, with the GIL) as `python snippet.py`, with the library versions listed in the preface.
- "Prints" means the exact lines written to standard output, in order.
- In Tests 1 to 3, write down the output yourself. In Tests 4 to 6, the code-reading questions also offer four candidate outputs, `a` to `d`; work out the output before reading the options.

## Test 1: Foundations: Setup, Values, Collections and Functions

Covers Chapters 1 to 4: the Python mental model and uv, values and strings, collections, and functions.

### Multiple choice

**1.** Which statement about CPython releases is accurate?

a.  A new feature version ships every October and is supported for five years.
b.  A new feature version ships every April and is supported for two years.
c.  There is no fixed schedule; each version is supported until the next one ships.
d.  Feature versions ship every October, but only the newest one receives security fixes.

**2.** You clone a project that has `pyproject.toml` and `uv.lock` but no `.venv`. Which command creates the environment and installs exactly the locked versions, without adding or upgrading anything?

a.  `uv add`
b.  `uv lock --upgrade`
c.  `uv sync`
d.  `uv pip install -r pyproject.toml`

**3.** On the standard (GIL) build of CPython 3.15, which job gains the most from running it on eight threads instead of one?

a.  A pure-Python loop that tests a million numbers for primality.
b.  None of them: threads never run at the same time in CPython.
c.  Sorting a list of ten million integers.
d.  Downloading 200 web pages over HTTP.

**4.** `report.py` ends with `if __name__ == "__main__": main()`. Another module runs `import report`. What happens?

a.  The top-level code of `report.py` runs with `__name__` set to `"report"`, so `main()` is not called.
b.  `main()` runs, because importing a module executes it.
c.  Nothing in `report.py` runs until one of its functions is called.
d.  The import fails, because a module with a main guard can only be run as a script.

**5.** What are `-7 // 2` and `-7 % 2`?

a.  `-3` and `-1`
b.  `-4` and `1`
c.  `-3` and `1`
d.  `-4` and `-1`

**6.** Which of these values is truthy?

a.  `[]`
b.  `0.0`
c.  `float("nan")`
d.  `""`

**7.** Which expression evaluates to `True`?

a.  `1 == "1"`
b.  `[1, 2] < [1]`
c.  `None == 0`
d.  `"10" < "9"`

**8.** What does `"docs.csv".rstrip(".csv")` return?

a.  `'do'`
b.  `'docs'`
c.  `'docs.'`
d.  `''`

**9.** Which of these can be used as a dictionary key?

a.  `[1, 2]`
b.  `{1, 2}`
c.  `(1, [2])`
d.  `(1, (2, 3))`

**10.** A function starts with `if not isinstance(cfg, dict): raise TypeError(...)`. What happens when it receives `frozendict(debug=True)` on Python 3.15?

a.  It is accepted, because `frozendict` is a subclass of `dict`.
b.  The `frozendict` is converted to a `dict` automatically on the call.
c.  `TypeError` is raised, because `frozendict` is not a `dict` subclass; checking `collections.abc.Mapping` would accept both.
d.  `isinstance` itself raises, because `frozendict` is hashable.

**11.** Given `def send(to, /, body, *, retries=3)`, which call is valid?

a.  `send(to="a", body="b")`
b.  `send("a", body="b", retries=0)`
c.  `send("a", "b", 5)`
d.  `send("a", retries=0)`

**12.** What does the expression `t"Hello {name}"` evaluate to on Python 3.15?

a.  A `str` with the value of `name` substituted, like an f-string.
b.  A `string.templatelib.Template` that keeps the literal text and the interpolated values apart.
c.  A function that waits for `name` to be passed in.
d.  A `SyntaxError`; the `t` prefix is reserved for future use.

### Code reading: what does this print?

**13.**

```python
t = ([1], 2)
try:
    t[0] += [3]
except TypeError as e:
    print("error:", e)
print(t)
```

**14.**

```python
def pick(timeout=None):
    return timeout or 30

print(pick(), pick(0), pick(5))
print([] or {} or "x", 0 and 1 / 0)
print(repr("" and 1 / 0), None or [])
```

**15.**

```python
people = [("bo", 30), ("al", 25), ("cy", 30), ("di", 25)]
by_age = sorted(people, key=lambda p: p[1])
print([name for name, _ in by_age])
print(sorted(["b", "A", "c", "B"]))
print(f"{'ab':>5}|{3.14159:.2f}|{255:#x}")
```

**16.**

```python
def add(item, bag=[]):
    bag.append(item)
    return bag

x = add(1)
y = add(2)
z = add(3, [])
print(x, y, z, x is y)
```

**17.**

```python
fns = [lambda: i for i in range(3)]
gs = [lambda i=i: i for i in range(3)]
print([f() for f in fns], [g() for g in gs])
```

**18.**

```python
first, *mid, last = "python"
print(first, mid, last)
d = {"a": 1, "b": 2} | {"b": 3}
print({**d, "a": 0}, d)
```

**19.**

```python
count = 0

def bump():
    try:
        count += 1
    except UnboundLocalError as e:
        print(type(e).__name__)

def make():
    n = 0
    def inc():
        nonlocal n
        n += 1
        return n
    return inc

bump()
inc = make()
inc()
inc()
print(count, inc())
```

### Find the bug

**20.** `describe(500)` returns `"missing"`. Why, and how do you fix it?

```python
NOT_FOUND = 404

def describe(status):
    match status:
        case 200:
            return "ok"
        case NOT_FOUND:
            return "missing"
    return "other"
```

**21.** The author wants a 3×3 grid of zeros. After the last line, every row starts with `1`. Explain and fix.

```python
grid = [[0] * 3] * 3
grid[0][0] = 1
```

**22.** The check below never prints `ok`. Explain and give two fixes.

```python
prices = {"tea": 0.1, "cake": 0.2}
if sum(prices.values()) == 0.3:
    print("ok")
```

**23.** This loop should drop the items that are out of stock. It raises instead. Which error, and what is the fix?

```python
stock = {"a": 0, "b": 3, "c": 0}
for name in stock:
    if stock[name] == 0:
        del stock[name]
```

### Short answer

**24.** What does `pyproject.toml` hold, what does `uv.lock` hold, and which of them do you commit? Name the npm files they correspond to.

**25.** Explain the difference between `is` and `==`. Why is `x is None` the right test, while `x is 1000` or `name is "admin"` is a bug?

**26.** Give one reason to make a parameter keyword-only and one reason to make a parameter positional-only, with an example signature for each.

### Scenario / design

**27.** You write a single-file script `stats.py` that uses `httpx` and is shared with colleagues who don't have a project for it. How do you declare its dependency and Python version so that each colleague can run it with one command, and what should the file contain so that its functions can also be imported by tests without running the script?

**28.** An inventory service keeps: products looked up by SKU, the set of tags on each product (no duplicates, fast membership tests), the last 100 stock events in arrival order, a count of how many times each SKU was ordered, and a default configuration that must never be changed at run time. Choose a collection type for each and justify the choice in a sentence.

## Test 2: Iteration, Classes, Errors and Modules

Covers Chapters 5 to 8: iterators and generators, classes and the data model, errors and context managers, and modules and packaging, with reach-backs to Chapters 3 and 4.

### Multiple choice

**1.** What happens when you call a generator function `gen()`?

a.  The body runs to the first `yield`, and the yielded value is returned.
b.  The body runs to completion, and the yielded values are collected in a list.
c.  A generator object is returned, and none of the body runs until the first `next()`.
d.  An iterator class is created, which you instantiate to start iterating.

**2.** What does `list(zip("abc", [1, 2]))` return, and what changes with `strict=True`?

a.  `[('a', 1), ('b', 2), ('c', None)]`; with `strict=True` it returns the same.
b.  `[('a', 1), ('b', 2)]`; `strict=True` checks that the items have the same type.
c.  It raises `ValueError`; with `strict=True` it pads with `None`.
d.  `[('a', 1), ('b', 2)]`; with `strict=True` it raises `ValueError` when the shorter input runs out.

**3.** `itertools.groupby(data, key=f)` returns two groups with the same key. Why?

a.  `groupby` groups only consecutive items with equal keys; the data was not sorted by `f`.
b.  The key function is not hashable.
c.  `groupby` always returns each key twice, once for the key and once for the group.
d.  The groups were consumed before the next key was read.

**4.** Which object can be looped over twice with the same results?

a.  `map(str, [1, 2])`
b.  `(n for n in range(3))`
c.  `range(3)`
d.  `iter([1, 2])`

**5.** A class body contains `messages = []`, and each instance calls `self.messages.append(msg)`. What happens?

a.  Each instance gets its own list when `__init__` runs.
b.  The first append copies the list into the instance.
c.  `AttributeError`, because the class attribute is read-only from instances.
d.  All instances share one list stored on the class.

**6.** A class defines `__eq__` but not `__hash__`. What happens when you add an instance to a set?

a.  The default identity-based hash is used.
b.  `TypeError`, because defining `__eq__` sets `__hash__` to `None`, so instances are unhashable.
c.  Python generates `__hash__` from the instance attributes.
d.  The instance is added, but lookups always fail.

**7.** When does a dataclass with the field `tags: list[str] = []` fail?

a.  Never; each instance gets a fresh copy of the list.
b.  When two instances share the list and one of them appends to it.
c.  When the class statement runs: `ValueError` asks for `default_factory`.
d.  Only when pyright checks the file.

**8.** An order status is stored as text in a database and sent as JSON. Which enum base fits best?

a.  `StrEnum`
b.  `Enum` with integer values
c.  `Flag`
d.  `IntEnum`

**9.** Why does `except Exception:` at the top of a long-running loop still let Ctrl+C stop the program?

a.  It doesn't; Ctrl+C is swallowed and the loop continues.
b.  The interpreter disables all handlers while a signal is pending.
c.  `except Exception` catches only exceptions raised by your own code.
d.  `KeyboardInterrupt` derives from `BaseException`, not `Exception`.

**10.** What does `raise ConfigError("bad port") from None` do inside an `except ValueError:` block?

a.  It re-raises the original `ValueError`.
b.  It raises `ConfigError` and hides the `ValueError` from the traceback by suppressing the context.
c.  It raises `ConfigError` with the `ValueError` attached as `__cause__`.
d.  It is a `SyntaxError`; `from` needs an exception object.

**11.** When does a `with` block suppress the exception raised in its body?

a.  When `__exit__` returns a true value.
b.  Always; that is the purpose of a context manager.
c.  When `__enter__` returns `None`.
d.  Never; only `try`/`except` can suppress exceptions.

**12.** What does `lazy import json` at the top level of a module do on Python 3.15?

a.  It imports `json` in a background thread.
b.  It binds the name `json` now and loads the module the first time the name is used.
c.  It imports `json` only if the module is run as a script.
d.  It is allowed only inside functions, where it replaces a local import.

### Code reading: what does this print?

**13.**

```python
def gen():
    print("start")
    yield 1
    print("middle")
    yield 2
    print("end")

g = gen()
print("created")
for x in g:
    print("got", x)
print(list(g))
```

**14.**

```python
it = iter([1, 2, 3, 4, 5])
print(3 in it, list(it))
sq = (n * n for n in range(4))
print(sum(sq), sum(sq))
```

**15.**

```python
from itertools import batched, count, groupby
from itertools import islice, pairwise

print([(k, len(list(g))) for k, g in groupby("aabccca")])
print(list(batched("abcde", 2)))
print([b - a for a, b in pairwise([1, 4, 9, 16])])
threes = (n for n in count() if n % 3 == 0)
print(list(islice(threes, 4)))
```

**16.**

```python
class Counter:
    total = 0

    def __init__(self):
        self.total += 1

a, b = Counter(), Counter()
Counter.total = 10
c = Counter()
print(a.total, b.total, c.total, Counter.total)
```

**17.**

```python
from dataclasses import dataclass, field, replace

@dataclass(frozen=True, order=True)
class Version:
    major: int
    minor: int = 0
    tags: tuple[str, ...] = field(
        default=(), compare=False)

v = Version(1, 2, ("beta",))
w = replace(v, tags=())
print(v == w, v < Version(1, 10), len({v, w}))
try:
    v.major = 2
except Exception as e:
    print(type(e).__name__)
```

**18.**

```python
def f(x):
    try:
        print("try")
        r = 10 / x
    except ZeroDivisionError:
        print("except")
        return "zero"
    else:
        print("else")
        return r
    finally:
        print("finally")

print(f(2))
print(f(0))
```

**19.**

```python
from contextlib import ExitStack, contextmanager

@contextmanager
def tag(name):
    print("open", name)
    try:
        yield name
    finally:
        print("close", name)

with ExitStack() as stack:
    for n in "ab":
        stack.enter_context(tag(n))
    print("body")

try:
    with tag("x"):
        raise ValueError("boom")
except ValueError as e:
    print("caught", e)
```

### Find the bug

**20.** `print(list(lines), list(lines))` prints `['a', 'b'] []`. Explain and fix the class so that it can be looped over any number of times.

```python
class Lines:
    def __init__(self, items):
        self.items = items
        self.i = 0

    def __iter__(self):
        return self

    def __next__(self):
        if self.i >= len(self.items):
            raise StopIteration
        self.i += 1
        return self.items[self.i - 1]

lines = Lines(["a", "b"])
```

**21.** Code that runs inside this timer never reports errors, even when it clearly fails. Why?

```python
import time

class Timer:
    def __enter__(self):
        self.start = time.perf_counter()
        return self

    def __exit__(self, *exc):
        took = time.perf_counter() - self.start
        print(f"took {took:.3f}s")
        return True
```

**22.** `load("missing.json")` should return `{}`, but it raises. Which exception, why, and what is the idiomatic fix?

```python
import json

def load(path):
    try:
        f = open(path, encoding="utf-8")
        return json.load(f)
    except FileNotFoundError:
        return {}
    finally:
        f.close()
```

**23.** `app.py` never prints `debug on`. Explain and fix.

```python
# settings.py
DEBUG = False

def enable_debug():
    global DEBUG
    DEBUG = True
```

```python
# app.py
from settings import DEBUG, enable_debug

enable_debug()
if DEBUG:
    print("debug on")
```

### Short answer

**24.** When do you choose a generator expression over a list comprehension, and name two things you can do with a list that you cannot do with a generator.

**25.** Compare `if os.path.exists(path): data = open(path).read()` with the EAFP version. Which one has a race condition, and why?

**26.** Explain the difference between `raise NewError(...) from err`, a bare `raise` inside `except`, and `err.add_note(...)`. When do you use each?

### Scenario / design

**27.** You publish a library `shop` that talks to a payment API through `httpx`. Design its exceptions: what the hierarchy looks like, which built-in a "not found" error should also inherit from, what happens to `httpx` errors, and what callers are expected to catch.

**28.** A nightly job must read a 10 GB log file, keep the lines with status 500, count them per endpoint, and insert them into a database 1,000 rows at a time. Sketch the processing pipeline (which language features and standard-library tools you use, and why memory stays flat), and say how the job is packaged so that operators run it as `logjob` rather than `python path/to/file.py`.

## Test 3: Types and Metaprogramming

Covers Chapters 9 and 10: type hints, pyright, decorators, descriptors and metaprogramming, with reach-backs to Chapters 4, 6 and 7. Questions about pyright assume pyright 1.1.414 in strict mode.

### Multiple choice

**1.** What does CPython 3.15 do with the annotations in `def f(n: int) -> str:` when `f("x")` is called?

a.  It raises `TypeError`, because `"x"` is not an `int`.
b.  It converts `"x"` to an `int` first.
c.  Nothing: annotations are stored for tools and introspection and never checked by the interpreter.
d.  It emits a `RuntimeWarning` and continues.

**2.** Since Python 3.14, what happens when a function's annotation names a class that is defined only later in the module?

a.  `NameError` when the `def` statement runs.
b.  The annotation is replaced by `Any`.
c.  The annotation is stored as a string, exactly as with `from __future__ import annotations`.
d.  Nothing at definition time; the annotation is evaluated only when something asks for it, such as reading `__annotations__`.

**3.** What does `isinstance([1], list[int])` do?

a.  Raises `TypeError`, because a parameterized generic cannot be used with `isinstance`.
b.  Returns `True` only if every element is an `int`.
c.  Returns `True`.
d.  Returns `False`, because `list[int]` is an alias, not a class.

**4.** Why does pyright reject passing a `list[int]` to a parameter of type `list[float]`?

a.  `int` is not compatible with `float` in Python's type system.
b.  It doesn't reject it; the call is accepted.
c.  pyright requires the exact element type for every container.
d.  `list` is invariant: the function could append a `float` to the caller's `list[int]`. A `Sequence[float]` parameter accepts it.

**5.** What is the difference between `Any` and `object` as a parameter type?

a.  `Any` turns checking off for that value; `object` accepts everything but allows only operations every object supports, like TypeScript's `unknown`.
b.  None; they are aliases.
c.  `object` turns checking off; `Any` accepts only class instances.
d.  `Any` is checked at run time; `object` is not.

**6.** What is `type(m)` after `m = Movie(title="Up", year=2009)`, where `Movie` is a `TypedDict`?

a.  `Movie`
b.  `TypedDict`
c.  `dict`
d.  `types.MappingProxyType`

**7.** `UserId = NewType("UserId", int)`. What does `UserId(5)` return at run time?

a.  An instance of a new `UserId` subclass of `int`.
b.  It raises `TypeError`; a `NewType` cannot be called.
c.  A wrapper object with a `.value` attribute.
d.  The `int` `5` itself; `NewType` costs almost nothing at run time and exists for the checker.

**8.** Which is the Python 3.12+ way to write a generic type alias for a pair of values of the same type?

a.  `Pair = TypeVar("Pair", tuple)`
b.  `type Pair[T] = tuple[T, T]`
c.  `Pair: TypeAlias[T] = tuple[T, T]`
d.  `def Pair[T](): return tuple[T, T]`

**9.** A function `def is_str(x: object) -> TypeIs[str]` is used as `if is_str(v): ... else: ...` with `v: str | int`. What is the type of `v` in the `else` branch?

a.  `int`
b.  `str | int`
c.  `object`
d.  `Never`

**10.** For `@a` above `@b` above `def f(): ...`, which statement is true?

a.  `f = b(a(f))`, and `b`'s wrapper runs first when `f()` is called.
b.  `f = a(b(f))`, and `a`'s wrapper runs first when `f()` is called.
c.  `f = a(b(f))`, and `b`'s wrapper runs first when `f()` is called.
d.  The order of decorators does not matter.

**11.** Why can an instance attribute shadow a method, but not a `property`?

a.  Methods are stored on the instance; properties on the class.
b.  Properties are implemented in C and cannot be overridden.
c.  A function is a non-data descriptor (only `__get__`), so the instance `__dict__` wins; a property defines `__set__` too, so it is a data descriptor and takes priority over the instance `__dict__`.
d.  It can shadow both; `property` just raises on assignment.

**12.** When does Python call a class's `__getattr__` method?

a.  On every attribute access.
b.  Only when normal lookup fails with `AttributeError`.
c.  Only for names that start with an underscore.
d.  Only when the attribute is set.

### Code reading: what does this print?

**13.**

```python
import functools

def trace(fn):
    print("decorating", fn.__name__)
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        print("call", fn.__name__, args)
        return fn(*args, **kwargs)
    return wrapper

@trace
def add(a, b):
    return a + b

print("defined")
print(add(2, 3), add.__name__, add.__wrapped__(1, 1))
```

**14.**

```python
def tag(name):
    def deco(fn):
        print("apply", name)
        def wrapper():
            return f"<{name}>{fn()}</{name}>"
        return wrapper
    return deco

@tag("b")
@tag("i")
def hi():
    return "hi"

print(hi())
```

**15.**

```python
class Positive:
    def __set_name__(self, owner, name):
        self.name = "_" + name

    def __get__(self, obj, objtype=None):
        if obj is None:
            return self
        return getattr(obj, self.name)

    def __set__(self, obj, value):
        if value <= 0:
            field = self.name[1:]
            raise ValueError(f"{field} must be > 0")
        setattr(obj, self.name, value)

class Item:
    price = Positive()
    qty = Positive()

    def __init__(self, price, qty):
        self.price = price
        self.qty = qty

it = Item(3, 2)
print(it.price * it.qty, sorted(vars(it)))
try:
    it.qty = 0
except ValueError as e:
    print(e)
print(type(Item.price).__name__)
```

**16.**

```python
from functools import cached_property

class C:
    calls = 0

    @cached_property
    def data(self):
        C.calls += 1
        return [1, 2]

    @property
    def size(self):
        return len(self.data)

c = C()
print(c.size, c.size, C.calls, "data" in vars(c))
c.__dict__["size"] = 99
del c.data
print(c.size, C.calls)
```

**17.**

```python
class Plugin:
    registry = {}

    def __init_subclass__(cls, /, name, **kw):
        super().__init_subclass__(**kw)
        Plugin.registry[name] = cls

class Csv(Plugin, name="csv"): pass
class Json(Plugin, name="json"): pass

print({k: v.__name__ for k, v in Plugin.registry.items()})

class Config:
    def __init__(self, data):
        self._data = data

    def __getattr__(self, name):
        try:
            return self._data[name]
        except KeyError:
            raise AttributeError(name) from None

cfg = Config({"port": 8080})
print(cfg.port, getattr(cfg, "host", "localhost"))
print(hasattr(cfg, "debug"))
```

**18.**

```python
import annotationlib

def f(x: Missing, y: int = 1) -> str:
    return str(x)

print(f(5))
try:
    f.__annotations__
except NameError as e:
    print("NameError:", e)
fmt = annotationlib.Format.STRING
print(annotationlib.get_annotations(f, format=fmt))
```

**19.**

```python
from typing import NewType, Protocol, TypedDict
from typing import runtime_checkable

UserId = NewType("UserId", int)

class Movie(TypedDict):
    title: str
    year: int

@runtime_checkable
class Closeable(Protocol):
    def close(self) -> None: ...

class Door:
    close = 42

m = Movie(title="Up", year="2009")
print(type(UserId(5)).__name__, type(m).__name__)
print(repr(m["year"]), isinstance(3, int | str))
print(isinstance(Door(), Closeable))
```

### Find the bug

**20.** After decorating, `total = add(2, 3)` sets `total` to `None`, and `help(add)` describes a function called `wrapper`. Fix both problems.

```python
import time

def timed(fn):
    def wrapper(*args, **kwargs):
        start = time.perf_counter()
        fn(*args, **kwargs)
        took = time.perf_counter() - start
        print(f"{fn.__name__}: {took:.3f}s")
    return wrapper
```

**21.** With two `Account` instances, setting `a.owner = "ann"` and then `b.owner = "bob"` makes `a.owner` return `"bob"`. Explain and fix the descriptor.

```python
class Typed:
    def __init__(self, kind):
        self.kind = kind

    def __get__(self, obj, objtype=None):
        return self.value

    def __set__(self, obj, value):
        if not isinstance(value, self.kind):
            raise TypeError(f"expected {self.kind}")
        self.value = value

class Account:
    owner = Typed(str)
```

**22.** A lazy proxy works in simple tests, but `hasattr(p, "missing")` raises `KeyError`, and `copy.copy(p)` dies with `RecursionError`. Explain both failures and fix the method.

```python
class Lazy:
    def __init__(self, loader):
        self.loader = loader
        self.cache = None

    def __getattr__(self, name):
        if self.cache is None:
            self.cache = self.loader()
        return self.cache[name]
```

**23.** pyright (strict) reports an error on the last line, although the code works at run time. Quote the gist of the error and change the signature so that both calls type-check without a cast.

```python
def mean(values: list[float]) -> float:
    return sum(values) / len(values)

ids: list[int] = [1, 2, 3]
print(mean([0.5, 1.5]), mean(ids))
```

### Short answer

**24.** A worker receives JSON from a queue and annotates the parsed value as `-> Order`, where `Order` is a `TypedDict`. A colleague says the type checker guarantees the data is valid. What is wrong with that claim, and what do you do instead?

**25.** Explain how `functools.cached_property` can compute a value once and then be bypassed on later accesses, and why the same trick cannot work for `property`.

**26.** Why does a decorator typed as `Callable[..., R] -> Callable[..., R]` lose information, and how do the 3.12 syntax and `ParamSpec` fix it? Write the signature.

### Scenario / design

**27.** You are building a tiny web framework. Users write `@app.get("/users/{user_id}")` above `def show(user_id: int, verbose: bool = False)`. Describe how the decorator should register the function, how the framework finds the parameters and their types without calling the function, and how it converts the path and query strings to `int` and `bool` before the call.

**28.** A team wants model classes such as `class User(Model): name = Str(max_len=50); age = Int(min=0)`, with validation on assignment and a list of fields per model for serialisation. Design it with descriptors and `__init_subclass__` (no metaclass), and say when you would drop the hand-written machinery and use dataclasses or Pydantic instead.

## Test 4: Files, Command-Line Tools, HTTP and Testing

Covers Chapters 11 to 13 and 15: files and data formats, dates and regular expressions, command-line tools, logging and `subprocess`, HTTP clients, and testing with pytest, mocks and Hypothesis, with reach-backs to Chapters 7 and 14.

### Multiple choice

**1.** A download handler builds a target path with `PurePosixPath("/srv/uploads") / name`, where `name` comes from the client. What is the result when the client sends `name = "/etc/passwd"`?

a.  `/srv/uploads/etc/passwd`
b.  `/etc/passwd`
c.  A `ValueError`, because the second part is absolute.
d.  `/srv/uploads//etc/passwd`

**2.** Which sequence writes a results file so that a crash never leaves a half-written file behind, on Windows as well as on Linux?

a.  Open the target with mode `"w"`, write, then call `f.flush()` and `os.fsync(f.fileno())`.
b.  Write to a temporary file in the system temp folder, then `Path.rename` it onto the target.
c.  Write to a temporary file in the target's own folder, then `Path.replace` it onto the target.
d.  Copy the old file to `target.with_suffix(".bak")`, then write the target with mode `"a"`.

**3.** What does `open("report.txt", "x", encoding="utf-8")` do?

a.  Opens the file for appending and creates it if it is missing.
b.  Opens the file with an exclusive operating-system lock.
c.  Truncates the file if it exists, like `"w"`, but refuses binary data.
d.  Creates the file, and raises `FileExistsError` if it already exists.

**4.** Which statement about `tomllib` is true?

a.  It reads and writes TOML, like `json`.
b.  It is a third-party package that uv installs with every project.
c.  `tomllib.load(open("app.toml"))` is the recommended way to read a file.
d.  `tomllib.load` needs a file opened in binary mode, and the module cannot write TOML.

**5.** `aware` is `datetime(2026, 1, 1, tzinfo=UTC)` and `naive` is `datetime(2026, 1, 1)`. What do `aware < naive` and `aware == naive` do?

a.  `<` raises `TypeError`; `==` returns `False`.
b.  Both raise `TypeError`.
c.  Both treat the naive value as UTC, so `<` is `False` and `==` is `True`.
d.  Both treat the naive value as local time and compare correctly.

**6.** A script ends with `sys.exit("config file missing")`. What does the shell see?

a.  Exit code 0, and the message on stdout.
b.  Exit code 1, and the message on stderr.
c.  Exit code 2, as with an `argparse` usage error.
d.  An uncaught `SystemExit` traceback on stderr, and exit code 1.

**7.** A deploy script runs `subprocess.run(["make", "build"])` and then uploads the build. `make` fails with exit code 2. What happens?

a.  `subprocess.run` raises `CalledProcessError`, so the upload never runs.
b.  `subprocess.run` raises `OSError`, because the child failed.
c.  `subprocess.run` returns a `CompletedProcess` with `returncode == 2`, and the script goes on to upload the broken build.
d.  The script exits with code 2 automatically, because the child's exit code propagates.

**8.** What should a reusable library do about logging?

a.  Call `logging.basicConfig(level=logging.INFO)` at import, so that its messages are visible.
b.  Create a module logger with `logging.getLogger(__name__)` and leave handlers, levels and formats to the application.
c.  Use `print(..., file=sys.stderr)`, because logging is only for applications.
d.  Add a `StreamHandler` to the root logger, so that every application gets the same format.

**9.** Which statement describes httpx's defaults?

a.  It follows redirects and has no timeout, like `requests`.
b.  It follows redirects and raises `HTTPStatusError` for every 4xx and 5xx response.
c.  It does not follow redirects, and it applies a 5-second timeout to each of the connect, read, write and pool phases.
d.  It retries connection failures three times and has a 30-second total deadline.

**10.** Which exceptions does `except httpx.RequestError:` catch?

a.  `ConnectError` and `ReadTimeout`, but not the `HTTPStatusError` raised by `raise_for_status()`.
b.  All three of `ConnectError`, `ReadTimeout` and `HTTPStatusError`.
c.  Only `HTTPStatusError`, since that is the error for a bad request.
d.  None of them; httpx raises the built-in `ConnectionError` and `TimeoutError`.

**11.** A function-scoped fixture opens a database in the code before `yield` and closes it after. The test that uses it fails with an `AssertionError`. What happens to the code after `yield`?

a.  It is skipped, so the database stays open until the session ends.
b.  It runs only if the test is marked `xfail`.
c.  It runs after the test, even though the test failed.
d.  It runs before the assertion is reported, and its own errors replace the test's failure.

**12.** Which built-in pytest fixtures capture text a function writes with `print()` and records it logs with `logging`, respectively?

a.  `capsys` and `caplog`
b.  `caplog` and `capsys`
c.  `monkeypatch` and `capsys`
d.  `capfd` and `recwarn`

### Code reading: what does this print?

**13.**

```python
import json

data = {"b": 1, "a": (1, 2), 3: None, "ok": True}
text = json.dumps(data)
print(text)
back = json.loads(text)
print(back == data, back["3"], type(back["a"]).__name__)
print(json.dumps({"x": float("nan")}))
```

a.  `{"a": [1, 2], "b": 1, "3": null, "ok": true}`, `True None list`, then a `ValueError`
b.  `{"b": 1, "a": [1, 2], "3": null, "ok": true}`, `False None list`, `{"x": NaN}`
c.  `{"b": 1, "a": (1, 2), 3: None, "ok": True}`, `True None tuple`, `{"x": null}`
d.  A `TypeError`, because the integer key `3` is not a string.

**14.** (`tzdata` is installed.)

```python
from datetime import datetime, timedelta, UTC
from zoneinfo import ZoneInfo

berlin = ZoneInfo("Europe/Berlin")
sat = datetime(2026, 3, 28, 12, 0, tzinfo=berlin)
sun = sat + timedelta(days=1)
print(sun.isoformat())
print(sun.astimezone(UTC) - sat.astimezone(UTC))
print(sun - sat)
```

Clocks in Berlin go forward one hour in the night from 28 to 29 March 2026.

a.  `2026-03-29T13:00:00+02:00`, `1 day, 0:00:00`, `1 day, 0:00:00`
b.  `2026-03-29T12:00:00+01:00`, `1 day, 0:00:00`, `1 day, 0:00:00`
c.  `2026-03-29T12:00:00+02:00`, `23:00:00`, `1 day, 0:00:00`
d.  `2026-03-29T12:00:00+02:00`, `23:00:00`, `23:00:00`

**15.**

```python
import re

html = "<b>bold</b> and <i>it</i>"
print(re.findall(r"<(.+)>", html))
print(re.findall(r"<(.+?)>", html))
print(re.findall(r"(\w)(\d)", "a1 b2 c"))
print(re.sub(r"\d+", lambda m: str(int(m[0]) * 2),
             "x1 y22"))
print(re.match(r"\d+", "abc 123"), re.search(r"\d+",
      "abc 123").group())
```

a.  `['b>bold</b> and <i>it</i']`, `['b', '/b', 'i', '/i']`, `[('a', '1'), ('b', '2')]`, `x2 y44`, `None 123`
b.  `['b', '/b', 'i', '/i']`, `['b', '/b', 'i', '/i']`, `['a1', 'b2']`, `x2 y44`, `None 123`
c.  `['b>bold</b> and <i>it</i']`, `['b', '/b', 'i', '/i']`, `['a', '1', 'b', '2']`, `x11 y2222`, `123 123`
d.  `['b>bold</b> and <i>it</i']`, `['b']`, `[('a', '1'), ('b', '2')]`, `x2 y44`, `None 123`

**16.**

```python
import logging
import sys

logging.basicConfig(
    level=logging.WARNING,
    stream=sys.stdout,
    format="%(levelname)s %(name)s %(message)s",
)
db = logging.getLogger("app.db")
db.setLevel(logging.DEBUG)
web = logging.getLogger("app.web")

db.debug("query took %d ms", 12)
web.info("request served")
web.warning("slow request")
logging.getLogger("app").setLevel(logging.ERROR)
web.warning("slower request")
db.info("pool size %s", 5)
```

a.  `WARNING app.web slow request`, `WARNING app.web slower request`
b.  `DEBUG app.db query took 12 ms`, `WARNING app.web slow request`, `INFO app.db pool size 5`
c.  `WARNING app.web slow request` only, because the root logger's level is `WARNING`.
d.  `DEBUG app.db query took 12 ms`, `WARNING app.web slow request`, `WARNING app.web slower request`, `INFO app.db pool size 5`

**17.**

```python
import sys


def main():
    try:
        sys.exit(3)
    except Exception:
        print("caught")
    finally:
        print("finally")
    print("end of main")


try:
    main()
except SystemExit as e:
    print("exit code", e.code)
try:
    sys.exit("disk full")
except SystemExit as e:
    print(repr(e.code))
```

a.  `caught`, `finally`, `end of main`, `'disk full'`
b.  `finally`, `exit code 3`, `1`
c.  `caught`, `finally`, `exit code 3`, `'disk full'`
d.  `finally`, `exit code 3`, `'disk full'`

**18.**

```python
import httpx


def handler(request):
    if request.url.path == "/old":
        return httpx.Response(
            301, headers={"Location": "/new"})
    if request.url.path == "/new":
        return httpx.Response(200, json={"ok": True})
    return httpx.Response(404)


client = httpx.Client(
    transport=httpx.MockTransport(handler),
    base_url="https://api.test",
)
r = client.get("/old")
print(r.status_code, r.is_redirect)
r = client.get("/old", follow_redirects=True)
print(r.status_code, r.json(), len(r.history))
r = client.get("/missing")
print(r.status_code, r.is_success)
try:
    r.raise_for_status()
except httpx.HTTPError as e:
    print(type(e).__name__)
```

a.  `200 False`, `200 {'ok': True} 1`, `404 False`, `HTTPStatusError`
b.  `301 True`, `200 {'ok': True} 1`, `404 False`, `HTTPStatusError`
c.  `301 True`, `200 {'ok': True} 0`, then a `httpx.HTTPStatusError` traceback from `client.get("/missing")`
d.  `301 True`, `200 {'ok': True} 1`, `404 False`, `RequestError`

**19.**

```python
from unittest.mock import Mock

repo = Mock()
repo.load.side_effect = [{"id": 1}, KeyError("gone")]
repo.save(1, key="a")
print(repo.save.call_args)
print(repo.load(1))
try:
    repo.load(2)
except KeyError as e:
    print("KeyError", e)
print(repo.method_calls)
print(bool(repo.anything()), repo.anything is repo.anything)
```

a.  `call(1, key='a')`, `{'id': 1}`, `KeyError 'gone'`, `[call.save(1, key='a'), call.load(1), call.load(2)]`, `True True`
b.  `call(1, key='a')`, `{'id': 1}`, `KeyError 'gone'`, `[call.save(1, key='a'), call.load(1)]`, `True False`
c.  `(1, {'key': 'a'})`, `[{'id': 1}, KeyError('gone')]`, then an `AttributeError` for `anything`
d.  `call(1, key='a')`, `{'id': 1}`, `{'id': 1}`, `[call.save(1, key='a'), call.load(1), call.load(2)]`, `False True`

**20.**

```python
import argparse

parser = argparse.ArgumentParser(prog="sweep")
parser.add_argument("paths", nargs="*")
parser.add_argument("-n", "--keep", type=int, default=7)
parser.add_argument("--dry-run", action="store_true")
args = parser.parse_args(["--keep", "3", "a", "b"])
print(args)
print(args.dry_run, args.keep + 1)
args = parser.parse_args([])
print(args.paths, args.keep)
```

a.  `Namespace(paths=['a', 'b'], keep='3', dry_run=False)`, then a `TypeError`
b.  `Namespace(dry_run=False, keep=3, paths=['a', 'b'])`, `False 4`, `[] 7`
c.  `Namespace(paths=['a', 'b'], keep=3, dry_run=False)`, `False 4`, `[] 7`
d.  `Namespace(paths=['a', 'b'], keep=3, dry_run=False)`, `False 4`, then exit code 2 because `paths` is missing

### Find the bug

**21.** On Windows, a spreadsheet program shows an empty row between every two rows of this file. Why, and what else is wrong with the `open` call?

```python
import csv


def export(rows, path):
    with open(path, "w") as f:
        writer = csv.writer(f)
        writer.writerow(["sku", "qty"])
        writer.writerows(rows)
```

**22.** This check raises an exception the first time it runs in production. Which one, and how do you fix it?

```python
from datetime import datetime


def is_expired(expires_at: str) -> bool:
    # expires_at comes from the API, e.g.
    # "2026-03-01T10:00:00Z"
    expires = datetime.fromisoformat(expires_at)
    return expires < datetime.now()
```

**23.** For an unknown user, the API answers `404` with `{"error": "not found"}`. What does this function do then, and how do you fix it?

```python
import httpx
from pydantic import BaseModel


class User(BaseModel):
    id: int
    name: str


def fetch_user(client: httpx.Client, uid: int):
    try:
        r = client.get(f"/users/{uid}")
    except httpx.HTTPError:
        return None
    return User.model_validate(r.json())
```

**24.** The test calls the real database although `load_orders` is patched. Why, and what is the fix?

```python
# shop/report.py
from shop.db import load_orders


def total():
    return sum(o.amount for o in load_orders())


# tests/test_report.py
from unittest.mock import patch

from shop import report


def test_total_of_no_orders():
    with patch("shop.db.load_orders", return_value=[]):
        assert report.total() == 0
```

### Short answer

**25.** A command-line tool prints progress messages and a final JSON result. Explain which stream each should go to, what exit codes it should use for "success", "nothing to do" and "invalid input", and how `sys.stdout.isatty()` can change its behaviour. Why should `main()` return the exit code rather than call `sys.exit` itself?

**26.** A server streams its response one byte every three seconds for two minutes. Explain why `httpx.get(url)` with the default timeout neither fails nor finishes early, and describe two ways to enforce a total deadline of 30 seconds.

**27.** Explain what Hypothesis does when a property fails (from the first failing input to the report you see), and how you keep a particular failing input as a permanent regression test. Give one property you would test for a `slugify(title: str) -> str` function.

### Scenario / design

**28.** Design a command-line tool, `pricesync`, that runs every night from cron or the Windows Task Scheduler. It downloads all products from a paginated JSON API that needs a bearer token and sometimes answers `429` or `503`, and writes `prices.csv` for another system to pick up. Cover the argument parser or Typer interface, where the token and API URL come from, logging, retries and rate limits, how the CSV is written, exit codes, and how you install and schedule it.

**29.** Design the test suite for the API client of Question 28, with no network access in CI. Name the pytest features, fixtures and libraries you would use for: the HTTP layer, pagination and retries, the CSV writer, configuration from the environment, the command-line interface, and one property-based test. Say what you would measure with coverage and why branch coverage matters here.

## Test 5: Web Backends with FastAPI

Covers Chapters 16 to 19: FastAPI and Pydantic, databases with SQLAlchemy and Alembic, dependencies, authentication and errors, background work, WebSockets and testing the API, with reach-backs to Chapters 9, 12 and 14.

Unless a question says otherwise, the code-reading snippets use FastAPI 0.168, Pydantic 2.14, SQLAlchemy 2.1 and PyJWT 2.15, and requests are sent with `fastapi.testclient.TestClient`.

### Multiple choice

**1.** What is an ASGI application, at the lowest level?

a.  A class with `get`, `post` and `put` methods that the server calls for each request.
b.  A WSGI callable `app(environ, start_response)` that runs in a thread.
c.  An async callable `app(scope, receive, send)`: `scope` describes the connection, `receive` awaits incoming messages and `send` sends outgoing ones.
d.  A function that takes a `Request` and returns a `Response`.

**2.** An `async def` endpoint calls `requests.get(url)`, which takes two seconds. What happens to other requests served by the same Uvicorn worker during those two seconds?

a.  They wait, because the blocking call holds the event loop's only thread.
b.  They run normally, because FastAPI runs every endpoint in a thread pool.
c.  They run normally, because `requests` releases the GIL while waiting.
d.  They fail with `503 Service Unavailable`.

**3.** In `@app.put("/items/{item_id}")` with `def update(item_id: int, item: Item, dry_run: bool = False)`, where `Item` is a Pydantic model, where does each parameter come from?

a.  All three from the JSON body.
b.  `item_id` and `dry_run` from the query string, `item` from the body.
c.  `item_id` from the path, `item` and `dry_run` from the body.
d.  `item_id` from the path, `item` from the body, `dry_run` from the query string.

**4.** Which statement about `fastapi dev`, `fastapi run` and `uvicorn` is correct?

a.  `fastapi run` reloads on file changes; `fastapi dev` does not.
b.  All three listen on `0.0.0.0` by default.
c.  `fastapi dev` listens on `127.0.0.1` with reload; `fastapi run` listens on `0.0.0.0` without reload; plain `uvicorn` listens on `127.0.0.1`.
d.  `fastapi run` replaces Uvicorn with its own HTTP server.

**5.** An endpoint has `response_model=UserOut` and the return annotation `-> User`, and returns a `User` that has a `password_hash` field. What does the client receive?

a.  The fields of `UserOut` only; `response_model` takes precedence over the annotation.
b.  All fields of `User`, because the return annotation wins.
c.  A 500 error, because the two types disagree.
d.  The union of the fields of both models.

**6.** What does a client receive when an endpoint executes `raise HTTPException(status_code=404, detail="Gone")`?

a.  Status 404 with the body `{"error": "Gone"}`.
b.  Status 404 with an empty body and a `Reason: Gone` header.
c.  Status 500, because the exception escaped the endpoint.
d.  Status 404 with the body `{"detail": "Gone"}`.

**7.** Why does an `async def` login endpoint run the Argon2 password check through a thread (for example with `run_in_threadpool` or `asyncio.to_thread`)?

a.  Because Argon2 is not thread-safe and must run on its own thread.
b.  Because the check is deliberately slow CPU work, which would block the event loop for every other request in the worker.
c.  Because `pwdlib` only works in synchronous code.
d.  Because threads make the hash comparison constant-time.

**8.** Which pair of status codes is right?

a.  A missing or expired token: 403. A valid user who may not delete the resource: 401.
b.  Both cases: 401, so that attackers learn nothing.
c.  A missing or expired token: 401 with a `WWW-Authenticate: Bearer` header. A valid user who may not perform the action: 403.
d.  A missing or expired token: 400. A valid user who may not perform the action: 404.

**9.** A list endpoint returns 50 bookmarks, each with its tags (many-to-many) and its owner (many-to-one). Which loading strategy is the usual choice?

a.  Lazy loading for both, because it runs only the queries needed.
b.  `joinedload` for both; it always runs a single query and needs nothing else.
c.  `raiseload("*")` alone, which loads every relationship in one query.
d.  `selectinload(Bookmark.tags)` and `joinedload(Bookmark.owner)`: an `IN` query for the collection, a join for the single owner.

**10.** With the default session settings, what does `session.commit()` do to the ORM objects in the session?

a.  It expires them, so the next attribute access reloads from the database; `expire_on_commit=False` turns this off.
b.  Nothing; they keep their loaded values until the session closes.
c.  It detaches them, so any attribute access raises `DetachedInstanceError`.
d.  It deletes them from the identity map, so `session.get` always runs a query afterwards.

**11.** Which statement about FastAPI's `BackgroundTasks` is true?

a.  Tasks run in a separate process managed by Uvicorn, and survive a restart.
b.  Tasks run after the response has been sent, in the same worker process, and are lost if that process dies.
c.  Tasks run before the response is sent, so the client waits for them.
d.  Tasks are retried automatically if they raise.

**12.** How does a test replace `get_current_user` with a fake user?

a.  `monkeypatch.setattr("app.auth.get_current_user", fake)`.
b.  `app.dependency_overrides[get_current_user] = fake`, cleared again after the test.
c.  `TestClient(app, user=fake)`.
d.  `app.state.current_user = fake`.

### Code reading: what does this print?

**13.**

```python
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

app = FastAPI()


class Item(BaseModel):
    title: str
    qty: int = 1


@app.post("/lists/{list_id}/items", status_code=201)
def add(list_id: int, item: Item, notify: bool = False):
    return {"list": list_id, "notify": notify,
            "item": item}


c = TestClient(app)
r = c.post("/lists/7/items?notify=yes",
           json={"title": "milk", "qty": "2"})
body = r.json()
print(r.status_code, body["notify"], body["item"])
r = c.post("/lists/x/items", json={"qty": 2})
print(r.status_code,
      [e["loc"] for e in r.json()["detail"]])
```

a.  `201 True {'title': 'milk', 'qty': 2}`, `422 [['path', 'list_id'], ['body', 'title']]`
b.  `201 yes {'title': 'milk', 'qty': '2'}`, `422 [['path', 'list_id']]`
c.  A `KeyError`, because the first request fails with `422` (`"yes"` is not a boolean).
d.  `201 True {'title': 'milk', 'qty': 2}`, `422 [['body', 'title']]`

**14.**

```python
from pydantic import BaseModel


class BookmarkPatch(BaseModel):
    title: str | None = None
    notes: str | None = None
    tags: list[str] = []


p = BookmarkPatch.model_validate(
    {"title": None, "tags": ["py"]})
print(p.model_dump())
print(p.model_dump(exclude_unset=True))
print(p.model_dump(exclude_none=True))
print(sorted(p.model_fields_set))
```

a.  `{'title': None, 'notes': None, 'tags': ['py']}`, `{'tags': ['py']}`, `{'tags': ['py']}`, `['tags']`
b.  `{'title': None, 'notes': None, 'tags': ['py']}`, `{'title': None, 'tags': ['py']}`, `{'tags': ['py']}`, `['tags', 'title']`
c.  `{'title': None, 'notes': None, 'tags': ['py']}`, `{'title': None, 'tags': ['py']}`, `{'title': None, 'tags': ['py']}`, `['tags', 'title']`
d.  `{'tags': ['py']}` for all three, then `['notes', 'tags', 'title']`

**15.**

```python
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

app = FastAPI()
calls = []


def get_settings():
    calls.append("settings")
    return {"env": "test"}


def get_db(s: Annotated[dict, Depends(get_settings)]):
    calls.append("db")
    return "db"


def get_user(
    db: Annotated[str, Depends(get_db)],
    s: Annotated[dict, Depends(get_settings,
                               use_cache=False)],
):
    calls.append("user")
    return "ann"


@app.get("/")
def home(
    user: Annotated[str, Depends(get_user)],
    db: Annotated[str, Depends(get_db)],
):
    return {"user": user}


TestClient(app).get("/")
print(calls)
```

a.  `['settings', 'db', 'user']`
b.  `['settings', 'db', 'settings', 'user', 'settings', 'db']`
c.  `['settings', 'db', 'settings', 'user', 'db']`
d.  `['settings', 'db', 'settings', 'user']`

**16.**

```python
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI
from fastapi.testclient import TestClient

app = FastAPI()


def get_session():
    print("session open")
    yield "session"
    print("session closed")


def get_tx():
    print("tx begin")
    yield "tx"
    print("tx end")


@app.post("/orders")
def create(
    tasks: BackgroundTasks,
    s: Annotated[str, Depends(get_session)],
    tx: Annotated[str, Depends(get_tx,
                               scope="function")],
):
    tasks.add_task(print, "send email")
    print("endpoint")
    return {"ok": True}


with TestClient(app) as client:
    r = client.post("/orders")
    print("client got", r.status_code)
```

a.  `session open`, `tx begin`, `endpoint`, `tx end`, `session closed`, `send email`, `client got 200`
b.  `session open`, `tx begin`, `endpoint`, `send email`, `tx end`, `session closed`, `client got 200`
c.  `session open`, `tx begin`, `endpoint`, `client got 200`, `tx end`, `session closed`, `send email`
d.  `session open`, `tx begin`, `endpoint`, `tx end`, `send email`, `session closed`, `client got 200`

**17.**

```python
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

app = FastAPI()


@app.middleware("http")
async def timing(request: Request, call_next):
    print("timing in")
    response = await call_next(request)
    print("timing out")
    return response


@app.middleware("http")
async def auth(request: Request, call_next):
    print("auth in")
    response = await call_next(request)
    response.headers["x-auth"] = "checked"
    print("auth out")
    return response


@app.get("/")
def home():
    print("endpoint")
    return {}


r = TestClient(app).get("/")
print(r.headers["x-auth"])
```

a.  `timing in`, `auth in`, `endpoint`, `auth out`, `timing out`, `checked`
b.  `auth in`, `timing in`, `endpoint`, `auth out`, `timing out`, `checked`
c.  `auth in`, `timing in`, `endpoint`, `timing out`, `auth out`, `checked`
d.  `timing in`, `auth in`, `endpoint`, `timing out`, `auth out`, then a `KeyError`

**18.** (The two classes refer to each other without quotes; this runs on 3.15.)

```python
from sqlalchemy import ForeignKey, create_engine, select
from sqlalchemy.orm import (DeclarativeBase, Mapped, Session,
                            mapped_column, relationship)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    posts: Mapped[list[Post]] = relationship(
        back_populates="author")


class Post(Base):
    __tablename__ = "posts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"))
    author: Mapped[User] = relationship(
        back_populates="posts")


engine = create_engine("sqlite://")
Base.metadata.create_all(engine)
with Session(engine) as s:
    ann = User(name="ann", posts=[Post(), Post()])
    s.add(ann)
    print(ann.id, ann.posts[0].author is ann)
    s.commit()
    print("name" in ann.__dict__, ann.id)
    same = s.scalars(
        select(User).where(User.name == "ann")).one()
    print(same is ann, len(same.posts))
    print(s.scalars(select(User).where(
        User.name == "bob")).one_or_none())
```

a.  `1 True`, `True 1`, `True 2`, `None`
b.  `None False`, `False 1`, `False 2`, then `NoResultFound`
c.  `None True`, `False 1`, `True 2`, `None`
d.  `None True`, `True 1`, `False 2`, `None`

**19.**

```python
from datetime import UTC, datetime, timedelta

import jwt

KEY = "a-test-key-that-is-at-least-32-bytes!"
now = datetime.now(UTC)
token = jwt.encode(
    {"sub": "42", "exp": now - timedelta(minutes=1)},
    KEY, algorithm="HS256")
for kwargs in ({"algorithms": ["HS256"]},
               {"algorithms": ["HS256"], "leeway": 120},
               {"algorithms": ["HS384"]}):
    try:
        claims = jwt.decode(token, KEY, **kwargs)
        print("ok", claims["sub"])
    except jwt.InvalidTokenError as e:
        print(type(e).__name__)
try:
    jwt.decode(token, KEY)
except jwt.DecodeError as e:
    print("DecodeError")
```

a.  `ExpiredSignatureError`, `ExpiredSignatureError`, `InvalidAlgorithmError`, `DecodeError`
b.  `ExpiredSignatureError`, `ok 42`, `ok 42`, `ok 42`
c.  `ExpiredSignatureError`, `ok 42`, `InvalidSignatureError`, `DecodeError`
d.  `ExpiredSignatureError`, `ok 42`, `InvalidAlgorithmError`, `DecodeError`

### Find the bug

**20.** Every test of this endpoint passes. A security review still rejects it. Why, and what should the endpoint return instead?

```python
@router.get("/bookmarks/{bookmark_id}")
async def get_bookmark(
    bookmark_id: int,
    session: SessionDep,
    user: CurrentUser,
) -> BookmarkOut:
    bookmark = await session.get(Bookmark, bookmark_id)
    if bookmark is None:
        raise HTTPException(404, "Bookmark not found")
    return bookmark
```

**21.** With an `AsyncSession`, this endpoint answers `500` for every user that exists. Which exception is behind it, and what are two fixes? What else is missing?

```python
@router.get("/users/{user_id}/post-titles")
async def post_titles(
    user_id: int, session: SessionDep,
) -> list[str]:
    user = await session.get(User, user_id)
    return [p.title for p in user.posts]
```

**22.** The two tests pass when run alone. In the full suite, `test_anonymous_gets_401` fails with `204`, but only when it runs after the other test. Why, and what is the fix?

```python
def test_admin_can_delete(client):
    app.dependency_overrides[get_current_user] = (
        lambda: ADMIN)
    r = client.delete("/bookmarks/1")
    assert r.status_code == 204


def test_anonymous_gets_401(client):
    r = client.delete("/bookmarks/1")
    assert r.status_code == 401
```

**23.** This Alembic migration passes in the developer's empty database and fails in staging. Why, and how do you fix it?

```python
def upgrade() -> None:
    op.add_column(
        "bookmarks",
        sa.Column("visits", sa.Integer(), nullable=False),
    )
```

### Short answer

**24.** Explain why a password store needs a slow, salted hash such as Argon2id rather than `sha256(salt + password)`, what the parameters in `$argon2id$v=19$m=65536,t=3,p=4$...` control, and why a login endpoint verifies a dummy hash when the email is unknown.

**25.** Explain the difference between `session.flush()` and `session.commit()`, when the session flushes on its own, and how `join_transaction_mode="create_savepoint"` lets an API under test call `commit()` while the test still rolls back everything at the end.

**26.** Explain what a lifespan function is for, what runs before and after its `yield`, and why a shared `httpx.AsyncClient` or connection pool belongs there while a database session belongs in a `yield` dependency. Which features of an app that keeps an in-process job queue and a WebSocket broadcast list break when Uvicorn runs four workers?

### Scenario / design

**27.** Design authentication and authorisation for a multi-user bookmarks API used by a browser app and by scripts. Cover the login endpoint and password storage, the access-token format and lifetime, how a request is authenticated (with the FastAPI pieces you would use), the 401/403/404 rules for other users' bookmarks, API keys for scripts, what happens when a user is deleted or changes their password, CORS for the browser app, and the error format.

**28.** Users can upload a 50 MB browser bookmarks export, which the API must parse, deduplicate, store and check for dead links, showing progress in the browser. The API runs as four Uvicorn workers behind a proxy and uses PostgreSQL. Design the endpoints, the background processing (state your choice between `BackgroundTasks`, an in-process queue and a job queue, and why), how progress reaches the browser (SSE or WebSocket), and how you test the whole flow, including the database setup for the tests.

## Test 6: Expert Level: Metaprogramming, Concurrency, Async Databases and Production

Covers Chapters 10, 14 and 17 to 20: descriptors and metaprogramming, threads, processes, the GIL and free-threading, `asyncio` cancellation and structured concurrency, async SQLAlchemy, deployment and profiling, with reach-backs to Chapters 6, 7, 16 and 19.

The async database snippet uses asyncpg against PostgreSQL; the connection URL is the book's placeholder.

### Multiple choice

**1.** In what order does `obj.x` look for `x` (ignoring `__getattribute__` overrides)?

a.  `obj.__dict__`, then any attribute on the class, then `__getattr__`.
b.  `__getattr__` first, then `obj.__dict__`, then the class.
c.  Any descriptor on the type, then `obj.__dict__`, then `__getattr__`.
d.  A data descriptor on the type, then `obj.__dict__`, then a non-data descriptor or plain class attribute, then `__getattr__`.

**2.** Why does `functools.cached_property` cost nothing after the first access?

a.  It is a data descriptor that caches the value in a dictionary on the class.
b.  It wraps the method in `functools.lru_cache`.
c.  It is a non-data descriptor that stores the value in the instance `__dict__` under the same name, which then shadows the descriptor.
d.  It rewrites the class's bytecode after the first call.

**3.** Which hook runs once for every subclass when its `class` statement finishes, receives keyword arguments written in the class statement, and needs no metaclass?

a.  `__set_name__`
b.  `__class_getitem__`
c.  `__new__` on the base class
d.  `__init_subclass__`

**4.** On the standard (GIL) build of CPython 3.15, which statement is true?

a.  `count += 1` on a shared global is atomic, so threads never lose updates.
b.  Only one thread executes Python bytecode at a time, but blocking I/O and many C extensions release the GIL, so threads still speed up I/O-bound work.
c.  Threads cannot run concurrently at all; use `asyncio` instead.
d.  The GIL is released only when a thread calls `time.sleep`.

**5.** Which statement about the free-threaded build is true?

a.  It is the default `python.exe` on Windows since 3.14.
b.  It makes compound operations such as `count += 1` atomic, so locks are no longer needed.
c.  `sys._is_gil_enabled()` returns `False` in it, and importing a C extension that has not declared free-threading support turns the GIL back on with a `RuntimeWarning`.
d.  It runs single-threaded code faster than the standard build, because there is no GIL to acquire.

**6.** What is the default multiprocessing start method in 3.15 on Windows, macOS and Linux?

a.  `spawn`, `spawn` and `forkserver`
b.  `spawn`, `fork` and `fork`
c.  `fork` on all three
d.  `spawn`, `spawn` and `fork`

**7.** One of five tasks in an `asyncio.TaskGroup` raises `ValueError`. What happens?

a.  The other tasks keep running; the `async with` block raises `ValueError` when they finish.
b.  The group cancels the other tasks, waits for them to finish, and raises an `ExceptionGroup` that contains the `ValueError`, which you handle with `except*`.
c.  The group cancels the other tasks and re-raises the plain `ValueError` immediately.
d.  The error is logged and the group returns normally.

**8.** What does `async with asyncio.timeout(5):` do when the deadline passes?

a.  It cancels the current task; inside the block a `CancelledError` is raised at the current `await`, and at the block's exit it becomes a `TimeoutError`.
b.  It raises `asyncio.TimeoutError` directly at the current `await`, which is a different class from the built-in `TimeoutError`.
c.  It kills the thread that runs the event loop.
d.  It lets the current `await` finish, then raises `TimeoutError`.

**9.** In async SQLAlchemy, which option turns an accidental lazy load into an immediate, clearly named error during development, instead of a `MissingGreenlet` buried in a request?

a.  `expire_on_commit=False` on the session factory.
b.  `echo=True` on the engine.
c.  `lazy="raise"` on the relationship, or `raiseload("*")` as a query option.
d.  `pool_pre_ping=True` on the engine.

**10.** Each Uvicorn worker has a SQLAlchemy pool with `pool_size=5, max_overflow=10`. PostgreSQL allows 100 connections, and migrations and admin tools need up to 10. What is the largest number of workers (across all servers) that cannot exhaust the database's connections?

a.  6
b.  8
c.  20
d.  100, because the pool opens connections only when needed.

**11.** Where should `alembic upgrade head` run when you deploy an API that runs four Uvicorn workers on each of three servers?

a.  In the lifespan startup, so that the database is always up to date.
b.  In a module-level statement of `app/main.py`.
c.  In a background task triggered by the first request.
d.  Once, as a separate release step before the new code starts (a Compose service, a Kubernetes `Job`, a CI job or a release command).

**12.** An async API is slow under load. `python -m profiling.sampling attach --mode cpu` shows the workers mostly idle. What is the best next step?

a.  Add more workers; the CPU has room.
b.  Profile with `--mode wall` and `--async-aware` to see where the tasks are waiting, and count the queries per request.
c.  Switch to `cProfile`, which shows waiting time more precisely.
d.  Switch to the free-threaded build.

### Code reading: what does this print?

**13.**

```python
class Data:
    def __get__(self, obj, owner):
        return "data"

    def __set__(self, obj, value):
        print("set", value)


class NonData:
    def __get__(self, obj, owner):
        return "nondata"


class C:
    a = Data()
    b = NonData()

    def __getattr__(self, name):
        return f"getattr {name}"


c = C()
c.__dict__.update(a="inst a", b="inst b")
c.a = 1
c.b = 2
print(c.a, c.b, c.z)
del c.b
print(c.b, C.a, vars(c))
```

a.  `set 1`, `inst a 2 getattr z`, `nondata data {'a': 'inst a'}`
b.  `set 1`, `data nondata getattr z`, `nondata data {'a': 'inst a', 'b': 2}`
c.  `set 1`, `data 2 getattr z`, `nondata data {'a': 'inst a'}`
d.  `set 1`, `data 2 getattr z`, then an `AttributeError` from `del c.b`

**14.**

```python
class Field:
    def __set_name__(self, owner, name):
        print("set_name", owner.__name__, name)


class Base:
    def __init_subclass__(cls, **kwargs):
        print("init_subclass", cls.__name__, kwargs)
        super().__init_subclass__()


def register(cls):
    print("decorator", cls.__name__)
    return cls


print("start")


@register
class Model(Base, table="models"):
    print("body")
    x = Field()
    y = Field()


m = Model()
print("instance")
```

a.  `start`, `body`, `init_subclass Model {'table': 'models'}`, `set_name Model x`, `set_name Model y`, `decorator Model`, `instance`
b.  `start`, `body`, `set_name Model x`, `set_name Model y`, `init_subclass Model {'table': 'models'}`, `decorator Model`, `instance`
c.  `start`, `decorator Model`, `body`, `set_name Model x`, `set_name Model y`, `init_subclass Model {'table': 'models'}`, `instance`
d.  `start`, `body`, `set_name Model x`, `set_name Model y`, `decorator Model`, `instance`, `init_subclass Model {'table': 'models'}`

**15.**

```python
import asyncio


async def worker(name, delay, fail=False):
    try:
        await asyncio.sleep(delay)
        if fail:
            raise ValueError(name)
        print("done", name)
    except asyncio.CancelledError:
        print("cancelled", name)
        raise


async def main():
    try:
        async with asyncio.TaskGroup() as tg:
            tg.create_task(worker("a", 0.1))
            tg.create_task(worker("b", 0.2, fail=True))
            tg.create_task(worker("c", 0.3))
    except* ValueError as eg:
        print("caught", [str(e) for e in eg.exceptions])
    print("after")


asyncio.run(main())
```

a.  `done a`, `cancelled c`, `caught ['b']`, `after`
b.  `done a`, `done c`, `caught ['b']`, `after`
c.  `cancelled a`, `cancelled c`, `caught ['b']`, `after`
d.  `done a`, `cancelled c`, then an uncaught `ExceptionGroup` traceback

**16.**

```python
import asyncio


async def job(name, delay, fail=False):
    await asyncio.sleep(delay)
    if fail:
        raise ValueError(name)
    print("finished", name)
    return name


async def main():
    try:
        await asyncio.gather(job("x", 0.1, fail=True),
                             job("y", 0.2))
    except ValueError as e:
        print("caught", e)
    await asyncio.sleep(0.3)
    res = await asyncio.gather(
        job("p", 0.1, fail=True), job("q", 0.1),
        return_exceptions=True)
    print([type(r).__name__ for r in res])


asyncio.run(main())
```

a.  `caught x`, `finished q`, `['ValueError', 'str']`
b.  `caught x`, `finished y`, `finished q`, `['ValueError', 'str']`
c.  `finished y`, `caught x`, `finished q`, `['str']`
d.  `caught x`, `finished y`, then an uncaught `ValueError: p`

**17.**

```python
import asyncio


async def stubborn():
    try:
        await asyncio.sleep(1)
    except asyncio.CancelledError:
        print("swallowed")
    return "finished"


async def polite():
    try:
        await asyncio.sleep(1)
    except asyncio.CancelledError:
        print("cleaning up")
        raise
    return "finished"


async def main():
    for fn in (stubborn, polite):
        try:
            async with asyncio.timeout(0.1):
                print("result", await fn())
        except TimeoutError:
            print("timeout")


asyncio.run(main())
```

a.  `swallowed`, `timeout`, `cleaning up`, `timeout`
b.  `swallowed`, `result finished`, `timeout`, `cleaning up`, `timeout`
c.  `swallowed`, `result finished`, `cleaning up`, `result finished`
d.  `swallowed`, `result finished`, `cleaning up`, `timeout`

**18.**

```python
import asyncio
from contextvars import ContextVar

request_id = ContextVar("request_id", default="-")


async def show(label):
    await asyncio.sleep(0)
    print(label, request_id.get())


async def handler():
    request_id.set("r2")
    await show("in handler")


async def main():
    request_id.set("r1")
    task = asyncio.create_task(show("task"))
    request_id.set("r3")
    await task
    await asyncio.create_task(handler())
    await show("main")


asyncio.run(main())
```

a.  `task r3`, `in handler r2`, `main r2`
b.  `task r1`, `in handler r2`, `main r2`
c.  `task -`, `in handler r2`, `main r3`
d.  `task r1`, `in handler r2`, `main r3`

**19.** (Runs against PostgreSQL with asyncpg.)

```python
import asyncio

from sqlalchemy import ForeignKey, select
from sqlalchemy.ext.asyncio import (async_sessionmaker,
                                    create_async_engine)
from sqlalchemy.orm import (DeclarativeBase, Mapped,
                            mapped_column, relationship,
                            selectinload)

URL = "postgresql+asyncpg://user:password@localhost:5432/app"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    posts: Mapped[list[Post]] = relationship()


class Post(Base):
    __tablename__ = "posts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"))


async def main():
    engine = create_async_engine(URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    Session = async_sessionmaker(engine)
    async with Session() as s:
        s.add(User(name="ann", posts=[Post(), Post()]))
        await s.commit()
        u = await s.scalar(select(User))
        try:
            print(len(u.posts))
        except Exception as e:
            print(type(e).__name__)
        u = await s.scalar(select(User).options(
            selectinload(User.posts)))
        print(len(u.posts))
        await s.commit()
        try:
            print(u.name)
        except Exception as e:
            print(type(e).__name__)
    await engine.dispose()


asyncio.run(main())
```

a.  `MissingGreenlet`, `2`, `MissingGreenlet`
b.  `2`, `2`, `ann`
c.  `MissingGreenlet`, `2`, `ann`
d.  `0`, `2`, `ann`

**20.**

```python
class Bag:
    def __len__(self):
        return 3

    def __getattr__(self, name):
        return lambda: 99


b = Bag()
b.__len__ = lambda: 42
print(len(b), b.__len__())
print(b.__iter__())
try:
    iter(b)
except TypeError:
    print("TypeError")
print(hasattr(b, "__iter__"), "__len__" in vars(b))
```

a.  `42 42`, `99`, `TypeError`, `True True`
b.  `3 42`, `99`, `TypeError`, `True True`
c.  `3 42`, `99`, then an infinite loop, because `iter(b)` calls `__getattr__`
d.  `3 3`, `99`, `TypeError`, `False True`

### Find the bug

**21.** Creating `Order(3)` fails. With which error, and how do you fix the descriptor?

```python
class Positive:
    def __set_name__(self, owner, name):
        self.name = name

    def __get__(self, obj, owner):
        if obj is None:
            return self
        return getattr(obj, self.name)

    def __set__(self, obj, value):
        if value <= 0:
            raise ValueError(f"{self.name} must be > 0")
        setattr(obj, self.name, value)


class Order:
    qty = Positive()

    def __init__(self, qty):
        self.qty = qty
```

**22.** A service's shutdown hangs until the orchestrator kills it, although the lifespan cancels and awaits the worker tasks. Why?

```python
async def worker(queue: asyncio.Queue) -> None:
    while True:
        try:
            job = await queue.get()
            await process(job)
        except BaseException:
            log.exception("job failed")
```

**23.** To speed up a report, a developer loads five counts concurrently. It fails at once. With which error, and what are two correct versions?

```python
async def dashboard(session: AsyncSession) -> list[int]:
    stmts = [select(func.count()).select_from(t)
             for t in (User, Bookmark, Tag, Visit, Report)]
    return await asyncio.gather(
        *(session.scalar(s) for s in stmts))
```

**24.** This endpoint "works" in development, but in production some reports are never sent and failures leave no trace. Name three problems and a fix for each.

```python
@app.post("/reports", status_code=202)
async def create_report(data: ReportIn) -> dict:
    asyncio.create_task(build_and_email(data))
    return {"status": "queued"}
```

### Short answer

**25.** Explain why a coroutine that catches `asyncio.CancelledError` must normally re-raise it. Use what you know about how `asyncio.timeout` and `TaskGroup` track cancellation (the task's cancellation count and `uncancel()`) to explain what goes wrong if it does not, and name the one place where catching it without re-raising is normal.

**26.** A loop of plain `count += 1` in four threads never lost an update on the standard build of 3.15, but lost most of them on the free-threaded build. Explain why, what that says about the code, how you check at runtime whether the GIL is active, and the kind of workload for which the free-threaded build is worth its costs.

**27.** Compare `cProfile` (`profiling.tracing`) and the 3.15 sampling profiler (`profiling.sampling`): how each collects data, the overhead, what `tottime` and `cumtime` mean, why the two can report different line numbers for the same function, and which one you would attach to a slow production worker, with which `--mode`.

### Scenario / design

**28.** You deploy the Bookmarks API (async FastAPI, SQLAlchemy with asyncpg, Alembic) on two 4-core, 4 GB virtual machines behind nginx, with one managed PostgreSQL that allows 100 connections. Each worker uses about 150 MB. Decide and justify: the process model (`uvicorn --workers` or Gunicorn, and how many workers per machine), pool sizes, where migrations run, how a release that renames the column `notes` to `description` reaches production without downtime, the proxy settings that make `request.client.host` and redirects correct, and the graceful-shutdown timeouts.

**29.** After a release, p99 latency of the API rises from 80 ms to 4 s under load, while CPU use stays low. The release added an endpoint that (a) calls a synchronous payment SDK inside `async def`, (b) builds its response by reading `await order.awaitable_attrs.items` for each of 200 orders, and (c) stores an `AsyncSession` in a module-level variable "to save connections". Explain how each change contributes to the symptom, which tools from the book would show each one (be specific about modes and options), and the fix for each. Finally, say which measurement you would rerun to prove the fix.

