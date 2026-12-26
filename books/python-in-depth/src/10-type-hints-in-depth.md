# Type Hints in Depth

Python's type hints do the job TypeScript's types do: they let a checker find the `undefined is not a function` class of bugs before the code runs, and they let an editor complete names and rename safely. The model behind them is different, though. There is no compiler that erases them: annotations are ordinary expressions that the interpreter stores and never checks, and a separate program, the type checker, reads the source and reports problems. This chapter covers what the interpreter does with annotations, how to run pyright, the vocabulary you need every day, structural types with `TypedDict` and `Protocol`, generics in the 3.12 syntax, narrowing, and an honest comparison with what TypeScript can express.

All runtime results in this chapter were produced by CPython 3.15.2, and all type-checker diagnostics by pyright 1.1.414 in strict mode. Short examples are shown as REPL sessions.

## What the interpreter does with annotations

An annotation is an expression after a colon or an arrow. Python evaluates it (when asked, see below) and stores the result, and that is all it does:

```python
>>> def scale(x: float) -> float:
...     return x * 2
>>> scale.__annotations__
{'x': <class 'float'>, 'return': <class 'float'>}
>>> scale("ab")
'abab'
```

Nothing stopped `scale("ab")`: `"ab" * 2` is valid Python, so the call returned a string from a function annotated to return a `float`. Types are checked by a tool you run, never by the interpreter.

A variable can be annotated without a value. That declares the type for the checker but creates no variable:

```python
>>> count: int
>>> count
NameError: name 'count' is not defined
```

In a class body, annotations without values are how `dataclasses`, `TypedDict`, Pydantic and SQLAlchemy learn which fields exist. That is the main reason annotations are kept at run time: libraries read them.

> **Coming from JS/TS.** TypeScript types disappear when `tsc` or a bundler strips them, so no code can look at them at run time. Python keeps annotations as data on the function, class or module. They are still not *enforced*, which is the same as TypeScript; but a library can read them, which is why a Pydantic model or a FastAPI endpoint can validate a request from nothing more than its type hints.

### Deferred evaluation

Since Python 3.14 (PEP 649 and PEP 749), annotations are evaluated **lazily**: the compiler wraps them in a hidden function, and they are evaluated the first time something reads `__annotations__`. A class can therefore refer to itself, and a function can name a type defined further down the file, with no quotes:

```python
>>> class Node:
...     next: Node | None
...     value: int
>>> Node.__annotations__
{'next': __main__.Node | None, 'value': <class 'int'>}
```

Before 3.14 the class body evaluated `Node | None` while `Node` did not exist yet, and the line raised `NameError`.

When a name is still undefined at the moment you ask, plain access fails, but the `annotationlib` module can fetch annotations in other **formats**:

```python
>>> def make() -> Widget: ...
>>> from annotationlib import get_annotations, Format
>>> get_annotations(make, format=Format.STRING)
{'return': 'Widget'}
>>> get_annotations(make)
NameError: name 'Widget' is not defined
>>> class Widget: pass
>>> get_annotations(make)
{'return': <class '__main__.Widget'>}
```

`Format.VALUE` (the default) evaluates the annotations and raises for undefined names. `Format.FORWARDREF` returns real objects where it can and placeholders where it can't (here `{'return': ForwardRef('Widget', ...)}`). `Format.STRING` returns the source text. A fourth member, `VALUE_WITH_FAKE_GLOBALS`, is for the internals of `annotationlib`. Use `get_annotations` rather than reading `__annotations__` directly when you write a library that inspects annotations; application code rarely needs either.

### `from __future__ import annotations` in older code

Code written for 3.7–3.13 often starts with `from __future__ import annotations` (PEP 563). It turns every annotation in the module into a string, which avoided the same forward-reference problem:

```python
from __future__ import annotations


def parse(text: str) -> Config: ...


print(parse.__annotations__)
```

This prints `{'text': 'str', 'return': 'Config'}`: strings, not classes. Tools that need real objects call `typing.get_type_hints` or `annotationlib.get_annotations` with `eval_str=True` to evaluate them. The import still works in 3.15, and type checkers treat both styles the same. In new code that targets 3.14 or later, leave it out: lazy evaluation already solves forward references, and libraries get real objects.

Lazy evaluation also makes the `TYPE_CHECKING` idiom cleaner. `typing.TYPE_CHECKING` is `False` at run time and treated as `True` by checkers, so an import placed under `if TYPE_CHECKING:` exists only for the checker. That is how you annotate with a type whose module would cause a circular import (Chapter 8). Since annotations are no longer evaluated when the `def` runs, such names no longer need quotes.

## Running pyright

pyright is the checker this book uses; Chapter 1 added it to the toolset. Add it as a development dependency so everyone runs the same version, and configure it in `pyproject.toml`:

```bash
uv add --dev pyright
uv run pyright
```

```toml
[tool.pyright]
pythonVersion = "3.15"
typeCheckingMode = "strict"
```

The PyPI package is a wrapper that downloads and runs the real pyright, which is written in TypeScript and needs Node.js; the wrapper uses an installed Node.js, or downloads one on first run if there is none. Without a `[tool.pyright]` table, pyright checks the files under the current directory with the interpreter of the active virtual environment.

`typeCheckingMode` picks a preset of rules: `off`, `basic`, `standard` (the default) and `strict`. Take this file:

```python
def load(path):
    return open(path).read()


def find(names: list[str], key: str) -> str | None:
    for n in names:
        if n == key:
            return n
    return None


found = find(["ada", "bob"], "ada")
print(found.upper())
```

In `standard` mode pyright reports one error, on the last line: `"upper" is not a known attribute of "None" (reportOptionalMemberAccess)`, with the file, line and column in front and the summary `1 error, 0 warnings, 0 informations` at the end. The name in parentheses is the **rule**; every diagnostic has one, and you can change a rule's severity in `[tool.pyright]`, as in `reportOptionalMemberAccess = "warning"`.

In `strict` mode the same file has four errors. The three new ones are about `load`: `Type annotation is missing for parameter "path"`, `Type of parameter "path" is unknown`, and `Argument type is unknown` for the call to `open`. Strict mode refuses **unknown** types, the implicit `Any` that an unannotated parameter has. It does not complain about an explicit `Any`, or about `Any` that comes out of a library such as `json.loads`. Start new projects in strict mode; for an existing codebase, start in `standard` and turn strict on per file with a `# pyright: strict` comment at the top.

Two tools help you see what the checker thinks. `reveal_type(expr)` makes pyright print the inferred type as an information message, for example `Type of "find" is "(names: list[str], key: str) -> (str | None)"`; it is a built-in for the checker, and since 3.11 also exists as `typing.reveal_type`, which at run time prints the runtime type to stderr and returns its argument. Your editor shows the same information on hover, because Pylance runs pyright.

**mypy** is the other major checker, and the original one. It is configured in `[tool.mypy]` (`strict = true` is the equivalent switch) and is slower but has a plugin system that some libraries use. The two agree on nearly everything in this chapter; their messages and rule names differ, and so do some inference details. Pick one per project and run it in CI.

> **Coming from JS/TS.** pyright plays the role of `tsc --noEmit`: it checks and emits nothing, because there is nothing to compile. `typeCheckingMode = "strict"` is roughly `"strict": true` plus `noImplicitAny` in `tsconfig.json`. The big difference is that a type error never stops a Python program from running; only CI can make it fatal.

## The everyday vocabulary

### Built-in generics and unions

The built-in collections are generic: `list[int]`, `dict[str, int]`, `set[str]`, `tuple[int, str]` (exactly two items) and `tuple[int, ...]` (any length). A union is written with `|`, and `X | None` is the optional type. The older spellings `List[int]`, `Union[int, str]` and `Optional[int]` from `typing` mean the same and appear in older code. They are real objects at run time:

```python
>>> int | None
int | None
>>> type(int | None)
<class 'typing.Union'>
>>> from typing import Optional
>>> Optional[int] == (int | None)
True
>>> isinstance(3, int | str)
True
>>> type(list[int])
<class 'types.GenericAlias'>
```

`isinstance` accepts a union of classes, but `isinstance([1], list[int])` raises `TypeError: isinstance() argument 2 cannot be a parameterized generic`: checking that every item is an `int` would mean walking the whole list, so Python refuses. Runtime checks see classes only.

### `Literal` and `Final`

`Literal` restricts a value to specific constants, which is Python's version of a TypeScript string-literal union. With a `type` alias (covered below):

```python
from typing import Literal

type Mode = Literal["r", "w", "a"]


def open_log(path: str, mode: Mode = "r") -> None: ...


open_log("x.log", "rw")
```

pyright rejects the call: `Argument of type "Literal['rw']" cannot be assigned to parameter "mode" of type "Mode"`, followed by one line for each member it tried. Literal types are inferred from the value, so `m = "w"` followed by `open_log("x.log", m)` passes: pyright narrows `m` to `Literal['w']` at the assignment. A value that is only known to be a `str`, such as a function parameter or the result of `input()`, is rejected.

`Final` marks a name that must not be rebound:

```python
from typing import Final

TIMEOUT: Final = 30
TIMEOUT = 60
```

pyright reports `"TIMEOUT" is declared as Final and cannot be reassigned`. In strict mode it also reports `reportConstantRedefinition`, because an all-uppercase name is treated as a constant even without `Final`. At run time both assignments succeed; `Final` is a promise to the checker, not `const`.

### `Any` versus `object`

Both accept any value, and they mean opposite things:

```python
from typing import Any


def f_any(x: Any) -> None:
    x.whatever()


def f_obj(x: object) -> None:
    x.whatever()
```

`Any` switches checking off: every operation on it is allowed and every result is `Any` again. `object` is the top type: everything is an `object`, but an `object` supports only what all objects support, so pyright reports `Cannot access attribute "whatever" for class "object"` in `f_obj`. In `standard` mode `f_any` is clean; strict mode does flag the call, with `Type of "whatever" is unknown`, because it reports every use of a member whose type it cannot know. Use `object` for "I accept anything and only pass it along or narrow it"; use `Any` only at boundaries where you cannot describe the type yet.

> **Coming from JS/TS.** `Any` is TypeScript's `any` and `object` is its `unknown`. The advice is the same: prefer the safe top type and narrow it.

### `Never` and `NoReturn`

`Never` is the bottom type: no value has it. As a return type it means the function never returns normally, because it always raises or exits:

```python
from typing import Never


def fail(msg: str) -> Never:
    raise SystemExit(msg)


def check(n: int) -> int:
    if n < 0:
        fail("negative")
    return n
```

The checker knows that code after `fail(...)` is unreachable. `NoReturn` is the older name and means the same in a return position; `Never` (3.11) also works as a parameter type, which is what `assert_never` below relies on.

### `Self`

`Self` (3.11) is the type of the instance a method was called on, which keeps fluent APIs correct in subclasses:

```python
from typing import Self


class Query:
    def where(self, cond: str) -> Self:
        return self


class UserQuery(Query):
    pass
```

`reveal_type(UserQuery().where("x"))` shows `UserQuery`, not `Query`. TypeScript gets the same effect from the polymorphic `this` type.

### `Callable` and the abstract collection types

Import `Callable`, `Iterable`, `Sequence`, `Mapping` and the other abstract types from `collections.abc`; the aliases in `typing` are deprecated. `Callable[[int, str], bool]` is a function taking an `int` and a `str` and returning `bool`; `Callable[..., bool]` accepts any arguments.

```python
from collections.abc import Callable


def apply(fn: Callable[[int], str], n: int) -> str:
    return fn(n)


apply(str, 1)
apply(lambda n: n * 2, 1)
```

The first call passes, since `str(1)` returns a `str`. The second fails with `Function return type "int" is incompatible with type "str"`, inside a longer message. A `Callable` cannot describe keyword arguments, default values or overloads; for those, write a `Protocol` with a `__call__` method.

For **parameters**, ask for the least you need. A function that only loops over its argument should take `Iterable[float]`, so that it accepts lists, tuples, sets, generators and dictionary views. One that indexes or calls `len` takes `Sequence[str]`; one that only reads keys takes `Mapping[str, int]`. For **return values**, be concrete: return `list[str]`, so callers can use everything a list offers.

This matters more than it looks because the mutable collections are **invariant**:

```python
def add_one(xs: list[float]) -> None:
    xs.append(1.0)


ints: list[int] = [1, 2]
add_one(ints)
```

pyright rejects the call: `Type parameter "_T@list" is invariant, but "int" is not the same as "float"`, and it suggests `Consider switching from "list" to "Sequence" which is covariant`. The error is correct: `add_one` would put a `float` into a list that is supposed to hold only `int`. `Sequence` has no `append`, so a `Sequence[float]` parameter accepts a `list[int]` safely. (`int` is accepted wherever `float` is expected; the typing rules special-case it, although `int` is not a subclass of `float`.)

> **Coming from JS/TS.** TypeScript lets you pass `number[]` where `(number | string)[]` is expected, which is unsound for exactly the reason above. Python's checkers do not; `Sequence[T]` is the read-only view to ask for, like `readonly T[]`.

## `TypedDict`

Python code passes plenty of dictionaries with a fixed shape: parsed JSON, configuration, keyword arguments. `TypedDict` describes them:

```python
from typing import NotRequired, TypedDict


class Movie(TypedDict):
    title: str
    year: int
    rating: NotRequired[float]


ok: Movie = {"title": "Alien", "year": 1979}
bad: Movie = {"title": "Alien"}
typo: Movie = {"title": "Alien", "year": 1979, "raitng": 8}
ok["year"] = "soon"
print(ok["rating"])
```

pyright reports one error on each of the last four lines: `"year" is required in "Movie"`; `"raitng" is an undefined item in type "Movie"`; `"Literal['soon']" is not assignable to "int"`; and, for the last one, `"rating" is not a required key in "Movie", so access may result in runtime exception`. Use `ok.get("rating")`, or test first: inside `if "rating" in ok:`, `ok["rating"]` is a `float`.

Keys are required by default. `NotRequired[...]` marks one key as optional; `class Patch(TypedDict, total=False)` makes every key optional, and `Required[...]` then marks the exceptions. `ReadOnly[...]` (3.13) forbids assigning to a key: with `id: ReadOnly[int]`, the line `fz["id"] = 2` is reported as `"id" is a read-only key`.

At run time a `TypedDict` is a plain `dict`. The class only builds dictionaries and records its keys:

```python
>>> from typing import TypedDict, NotRequired
>>> class Movie(TypedDict):
...     title: str
...     year: int
...     rating: NotRequired[float]
>>> m: Movie = {"title": "Alien", "year": 1979}
>>> type(m)
<class 'dict'>
>>> Movie(title="Alien", year="soon")
{'title': 'Alien', 'year': 'soon'}
>>> Movie.__optional_keys__
frozenset({'rating'})
```

`isinstance(m, Movie)` raises `TypeError: TypedDict does not support instance and class checks`: there is no class to check against, only a dictionary.

Assignability between `TypedDict`s is **structural**: a `Point3` with keys `x`, `y` and `z` can be passed where a `Point` with `x` and `y` is expected, because it has every key `Point` requires. A `dict[str, int]` cannot be, because nothing guarantees which keys it has. And a `TypedDict` is not a `dict[str, int]` either—both because extra keys of a `Point3` passed as a `Point` could have any type and, even when `closed=True`, because `dict` is mutable (allowing `.clear()` or deleting required keys). Ask for `Mapping[str, object]` when a function just reads any typed dictionary.

New in 3.15 (PEP 728), `class Point(TypedDict, closed=True)` says that no other keys may exist, so passing a `Point3` to it becomes an error. `extra_items=str` instead allows any other keys with `str` values, which describes dictionaries like HTTP headers or tags.

> **Coming from JS/TS.** A `TypedDict` is the closest thing to a TypeScript object type, and it is structural in the same way. TypeScript flags excess properties only in object literals; pyright does the same, so `"raitng"` is caught in a literal but a wider `TypedDict` passed as a variable is fine. What Python lacks is the type-level toolbox: there is no `Partial<Movie>`, `Pick`, `Omit` or `keyof`. You write the second `TypedDict` by hand, or inherit from the first.

When you control the data, prefer a dataclass (Chapter 6): it has attribute access, a constructor that checks its arguments and a useful `repr`. `TypedDict` is for data that already is a dictionary and must stay one, such as JSON.

## Protocols

A `Protocol` describes what an object can do, not what it is. Any class with matching members satisfies it, without inheriting from it:

```python
from typing import Protocol


class SupportsClose(Protocol):
    def close(self) -> None: ...


class File:
    def close(self) -> None: ...


class Door:
    def close(self, force: bool) -> None: ...


def shutdown(r: SupportsClose) -> None:
    r.close()


shutdown(File())
shutdown(Door())
```

`File` passes. `Door` fails with `"Door" is incompatible with protocol "SupportsClose"`, followed by the reason, `Extra parameter "force"`. This is static duck typing: the check is by shape, like a TypeScript interface. Chapter 6 compared protocols with abstract base classes; the short version is that an ABC is a base class you inherit (nominal), and a protocol is a shape a class happens to have (structural). The standard library has true `Protocol` classes such as `typing.SupportsInt` and `typing.SupportsAbs`, alongside `collections.abc` ABCs (`Sized`, `Iterable`, `Hashable`, `Container`) that behave structurally via `__subclasshook__` and typeshed.

By default a protocol exists only for the checker. `@runtime_checkable` allows `isinstance` checks, but those check only that the members **exist**:

```python
>>> from typing import Protocol, runtime_checkable
>>> @runtime_checkable
... class Closeable(Protocol):
...     def close(self) -> None: ...
>>> class File:
...     def close(self) -> None:
...         print("closed")
>>> class Door:
...     close = 42
>>> isinstance(File(), Closeable)
True
>>> isinstance(Door(), Closeable)
True
>>> isinstance("x", Closeable)
False
```

`Door.close` is an integer, and the runtime check still passes: it never looks at signatures or types. Use `runtime_checkable` for a quick "does it have this method?" test, and don't treat a `True` as proof of the full protocol.

## `NewType` and type aliases

### `NewType`

Classes are **nominal**: an `Order` is not a `User` even if they have the same attributes. `NewType` brings that to simple values, so that two kinds of integer IDs can't be swapped:

```python
from typing import NewType

UserId = NewType("UserId", int)
OrderId = NewType("OrderId", int)


def get_user(uid: UserId) -> None: ...


get_user(UserId(5))
get_user(OrderId(5))
get_user(5)
```

The first call passes; the other two fail with `"OrderId" is not assignable to "UserId"` and `"Literal[5]" is not assignable to "UserId"`. A `UserId` is still usable as an `int` (`UserId(5) + 1` is an `int`). At run time `UserId` is a function that returns its argument unchanged, so there is no cost and no wrapper:

```python
>>> from typing import NewType
>>> UserId = NewType("UserId", int)
>>> uid = UserId(42)
>>> uid, type(uid)
(42, <class 'int'>)
```

`isinstance(uid, UserId)` raises `TypeError`, because `UserId` is not a class.

> **Coming from JS/TS.** `NewType` is the built-in version of the branded-type trick, `type UserId = number & { __brand: "UserId" }`, with a constructor that does nothing at run time.

### The `type` statement

A type alias gives a long type a name. Since 3.12 the `type` statement declares one, with its own type parameters if needed:

```python
>>> type Pair[T] = tuple[T, T]
>>> type(Pair)
<class 'typing.TypeAliasType'>
>>> Pair[int]
__main__.Pair[int]
>>> Pair.__value__
tuple[T, T]
```

The value is evaluated lazily, so an alias can refer to itself or to names defined later. A JSON value is the classic recursive type:

```python
type Json = (
    dict[str, Json] | list[Json]
    | str | int | float | bool | None
)
```

Laziness also means mistakes surface late at run time:

```python
>>> type Bad = Undefined
>>> Bad
Bad
>>> Bad.__value__
NameError: name 'Undefined' is not defined
```

pyright reports `"Undefined" is not defined` immediately, of course. Older code writes aliases as plain assignments, `Pair = tuple[int, int]`, or marks them with `Pair: TypeAlias = ...`; the `type` statement replaces both. An alias is not a class, so `isinstance(x, Pair)` raises `TypeError`.

## Generics

### Generic functions

Since 3.12 (PEP 695), type parameters go in square brackets after the function name:

```python
from collections.abc import Sequence


def first[T](xs: Sequence[T]) -> T:
    return xs[0]
```

The checker infers `T` from each call: `first([1, 2])` is an `int`, `first("abc")` a `str` and `first([1, "a"])` an `int | str`. At run time `T` is a real `typing.TypeVar` object, scoped to the function and listed in `first.__type_params__`.

Older code declares type variables at module level, `T = TypeVar("T")`, and uses them in signatures. The meaning is the same; the new syntax just scopes the variable to the one function or class.

### Generic classes

```python
from collections.abc import Callable


class Box[T]:
    def __init__(self, item: T) -> None:
        self.item = item

    def map[U](self, fn: Callable[[T], U]) -> Box[U]:
        return Box(fn(self.item))
```

`Box(3)` is a `Box[int]`, and `Box(3).map(str)` a `Box[str]`. `Box` automatically gets `typing.Generic` as a base class, and `Box[int]` works at run time, but nothing checks it: `Box[int]("no")` builds a box holding a string.

With the new syntax the checker **infers variance** from how the class uses `T`. `Box` has a mutable attribute of type `T`, so it is invariant, and `b: Box[float] = Box(1)` (or `Box[object] = Box("x")`) is reported with `Type parameter "T@Box" is invariant`. You rarely need to think about it beyond the `list` versus `Sequence` rule above.

### Bounds, constraints and defaults

A **bound** says the type must be a subtype of something; a **constraint** says it must be exactly one of a list of types:

```python
from collections.abc import Sized


def longest[S: Sized](a: S, b: S) -> S:
    return a if len(a) >= len(b) else b


def add[N: (int, str)](a: N, b: N) -> N:
    return a + b
```

`longest("ab", "c")` is a `str` and `longest(1, 2)` is rejected with `"Literal[1]" is incompatible with protocol "Sized"` and `"__len__" is not present`. A bound alone does not force both arguments to the same type: `longest("ab", [1])` is accepted and typed `list[int] | str`. A constraint does: `add(1, 2)` is an `int`, and `add(1, "x")` fails, because `N` must be `int` for both or `str` for both.

Since 3.13 (PEP 696) a type parameter can have a **default**, used when the caller doesn't specify it:

```python
class Result[T, E = str]:
    def __init__(self, v: T | None, err: E | None) -> None:
        self.v, self.err = v, err
```

A function returning `Result[int]` returns `Result[int, str]`, so its `.err` is `str | None`.

> **Coming from JS/TS.** `def first[T](xs: Sequence[T]) -> T` is `function first<T>(xs: readonly T[]): T`. A bound `[S: Sized]` is `<S extends Sized>`, and a default `[E = str]` is `<E = string>`. Constraints have no direct equivalent; the closest is an overload per type.

### `ParamSpec`: typing decorators

A decorator that wraps any function needs to say "the wrapper takes the same arguments as the original". A `ParamSpec`, written `**P`, captures a whole parameter list:

```python
import time
from collections.abc import Callable


def timed[**P, R](fn: Callable[P, R]) -> Callable[P, R]:
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        start = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            print(time.perf_counter() - start)
    return wrapper


@timed
def greet(name: str, *, loud: bool = False) -> str:
    return name.upper() if loud else name
```

The decorated `greet` keeps its full signature, `(name: str, *, loud: bool = False) -> str`, so `greet("a", loud="yes")` is still reported as an error. Without `ParamSpec`, the honest alternative is `Callable[..., R]`, and every call to a decorated function would go unchecked. Chapter 10 writes decorators in depth; `typing.Concatenate` extends the idea to decorators that add or remove a parameter.

### `TypeVarTuple`

A `TypeVarTuple`, written `*Ts`, stands for any number of types. With `def as_tuple[*Ts](*args: *Ts) -> tuple[*Ts]`, the call `as_tuple(1, "a", 2.0)` is typed `tuple[int, str, float]`. It exists mainly for libraries, such as array packages that track shapes; you will read it more often than you write it.

### `@overload`

When the return type depends on the argument types in a way a single signature cannot express, list the signatures with `@overload` and follow them with one real implementation:

```python
from typing import overload


@overload
def parse(raw: str) -> int: ...
@overload
def parse(raw: bytes) -> str: ...
def parse(raw: str | bytes) -> int | str:
    if isinstance(raw, str):
        return int(raw)
    return raw.decode()
```

`parse("1")` is an `int` and `parse(b"x")` a `str`, not `int | str`. `parse(3)` fails with `No overloads for "parse" match the provided arguments`. The overloads exist only for the checker: at run time the last definition replaces the others, and the implementation must handle every case itself.

## Narrowing

A checker follows control flow and **narrows** a union inside each branch, as TypeScript does. The tests it understands are `isinstance`, `is None` and `is not None`, `==` against literals, truthiness, `in`, `match`, and `callable`:

```python
def describe(x: int | str | list[int] | None) -> str:
    if x is None:
        return "nothing"
    # x: int | str | list[int]
    if isinstance(x, int):
        return f"int {x}"
    # x: str | list[int]
    if isinstance(x, str):
        return x
    # x: list[int]
    return str(sum(x))
```

The comments show what `reveal_type(x)` reports at each point. `in` narrows too: if `d` is a `dict[str, int]` and `k` a `str | None`, then inside `if k in d:` `k` is a `str`. With a `TypedDict`, `if "rating" in movie:` makes a `NotRequired` key safe to read.

`match` narrows by class pattern, which makes it a natural fit for unions of dataclasses:

```python
from dataclasses import dataclass


@dataclass
class Circle:
    r: float


@dataclass
class Square:
    side: float


type Shape = Circle | Square


def area(s: Shape) -> float:
    match s:
        case Circle(r=r):
            return 3.14159 * r * r
        case Square(side=a):
            return a * a
```

> **Coming from JS/TS.** TypeScript narrows a discriminated union by a `kind` field: `if (s.kind === "circle")`. In Python the class itself is the discriminant, so `isinstance` or a class pattern does the job and no tag field is needed. With `TypedDict`s, which have no class at run time, a `Literal` field works exactly as in TypeScript.

### Exhaustiveness with `assert_never`

To make the checker prove that every case is handled, end the chain with `assert_never`, whose parameter type is `Never`:

```python
from typing import Literal, assert_never

type Status = Literal["open", "closed", "merged"]


def label(s: Status) -> str:
    if s == "open":
        return "Open"
    elif s == "closed":
        return "Closed"
    else:
        assert_never(s)
```

`"merged"` was forgotten, so in the `else` branch `s` is still `Literal['merged']`, and pyright reports `Argument of type "Literal['merged']" cannot be assigned to parameter "arg" of type "Never"`. When all cases are covered, `s` has type `Never` there and the call is accepted. If the line ever runs, for example because a caller ignored the types, it raises `AssertionError: Expected code to be unreachable, but got: 'merged'`.

For a `match` statement, pyright's strict mode checks exhaustiveness without help. A `match` over an `Enum` with three members and two `case`s gets `Cases within match statement do not exhaustively handle all values`, `Unhandled type: "Literal[Color.BLUE]"` (rule `reportMatchNotExhaustive`), plus the missing-return error for the function.

### `TypeGuard` and `TypeIs`

A function that returns `bool` does not narrow anything by itself. To write your own narrowing check, annotate its return as `TypeIs[T]` (3.13) or `TypeGuard[T]` (3.10):

```python
from typing import TypeGuard, TypeIs


def is_str(x: object) -> TypeIs[str]:
    return isinstance(x, str)


def is_str_list(xs: list[object]) -> TypeGuard[list[str]]:
    return all(isinstance(x, str) for x in xs)


def use(v: int | str, xs: list[object]) -> None:
    if is_str(v):
        ...  # v: str
    else:
        ...  # v: int
    if is_str_list(xs):
        ...  # xs: list[str]
```

The difference is the `else` branch. `TypeIs` narrows both ways, like `isinstance`: if `v` is not a `str`, it must be an `int`. `TypeGuard` narrows only when it returns `True` and leaves the type unchanged otherwise; with a `TypeGuard[str]` function, `v` stays `int | str` in the `else` branch. `TypeGuard` also allows narrowing to a type that is not a subtype of the input, as `list[object]` to `list[str]` (lists are invariant, so a `TypeIs[list[str]]` on that parameter is rejected with `Return type of TypeIs ("list[str]") is not consistent with value parameter type ("list[object]")`). Use `TypeIs` by default and `TypeGuard` for that case. At run time both are ordinary functions returning `bool`.

> **Coming from JS/TS.** `TypeIs[str]` is TypeScript's `x is string` type predicate, which also narrows both branches. `TypeGuard` has no TypeScript equivalent.

### Escape hatches: `cast` and ignore comments

`typing.cast(T, value)` tells the checker to treat `value` as `T`. It does nothing at run time and checks nothing:

```python
>>> from typing import cast
>>> cast(int, "not an int")
'not an int'
```

Use it when you know more than the checker, for example after validating data by hand, and prefer a real check (`isinstance`, `TypeIs`) when one is cheap. pyright's strict mode reports a cast that changes nothing as `Unnecessary "cast" call`.

To silence one diagnostic, put a comment on its line. `# pyright: ignore[reportAssignmentType]` suppresses only that rule, and pyright reports an error if the rule is wrong, so the comment can't hide a different problem. `# type: ignore[code]` is the standard form that mypy also reads, but pyright ignores the code in brackets and suppresses everything on the line. Enable `reportUnnecessaryTypeIgnoreComment` to be told when an ignore comment is no longer needed.

> **Coming from JS/TS.** `cast(T, x)` is `x as T`, and `# pyright: ignore[...]` is `// @ts-expect-error` with a rule name. Like `as`, `cast` is a statement of trust, not a conversion.

## Comparing with TypeScript

The two type systems share their basic ideas: gradual typing, unions with narrowing, literal types, generics, and types that are not enforced at run time. The differences that matter in practice:

- **Nominal classes, structural protocols.** In TypeScript every object type is structural, classes included. In Python a class is nominal: a function that takes a `User` accepts only `User` and its subclasses, even if another class has the same attributes. `Protocol` and `TypedDict` are the structural tools, and you opt into them.
- **No type-level programming.** There are no mapped types, conditional types, `keyof`, `typeof` on values, template-literal types or `infer`. `Partial<T>`, `Pick` and `ReturnType` have no equivalents; you write the derived types out, or generate code.
- **Literal unions instead of string unions.** `Literal["r", "w"]` is `"r" | "w"`. Pyright infers literal types for variables and narrows them on assignment, so `m = "w"` can be passed where a `Literal["w"]` is expected even though `m` is not a constant; TypeScript widens a `let` to `string`.
- **Classes and enums are real.** `isinstance`, `match` and `Enum` work at run time, so discriminated unions usually need no tag field, and an `Enum` is a better choice than a `Literal` union when the values have behaviour or need iteration.
- **Annotations are kept, not erased.** Both languages ignore types when running the code, but Python stores annotations where libraries can read them; TypeScript needs a separate schema library such as Zod to get runtime information.
- **Invariant mutable collections.** `list[int]` is not a `list[float]`; TypeScript's arrays are (unsoundly) covariant.
- **One checker is not the language.** TypeScript is defined by `tsc`. Python's typing rules are defined by PEPs and the typing specification, and pyright and mypy implement them with small differences.

## Runtime validation is a separate job

Annotations promise types; they do not check data arriving from outside. A `Movie` `TypedDict` annotation on the result of `json.loads` is a claim the checker believes, and nothing stops `"year": "soon"` from flowing through. At the boundaries of a program (HTTP requests, files, environment variables), validate.

Pydantic reads the same annotations and enforces them at run time:

```python
from pydantic import BaseModel, ValidationError


class Movie(BaseModel):
    title: str
    year: int


data = {"title": "Alien", "year": "1979"}
print(Movie.model_validate(data))
try:
    Movie.model_validate({"title": "Alien", "year": "soon"})
except ValidationError as e:
    print(e.error_count(), e.errors()[0]["msg"])
```

This prints `title='Alien' year=1979` (the string `"1979"` was converted, since Pydantic is lenient by default) and then `1 Input should be a valid integer, unable to parse string as an integer`. Inside the program, the checker trusts the model's types, and the validation happened once at the edge. Chapter 16 covers Pydantic properly with FastAPI.

> **Coming from JS/TS.** This is the Zod pattern, with one difference: the model *is* the type. You don't write a schema and derive a type from it with `z.infer`; the annotated class serves both purposes.

## Sharp edges

- An annotation is not a check. `def f(n: int)` happily receives a string at run time, and a wrong annotation is worse than none, because the checker believes it.
- `x: int` with no value creates no variable; reading `x` afterwards raises `NameError`.
- A variable assigned from an unannotated function's result is `Unknown`, and checking silently stops there unless you run in strict mode.
- `isinstance` does not work with parameterized generics (`list[int]`), `TypedDict`, `NewType` or type aliases; it works with classes, unions of classes and `runtime_checkable` protocols.
- `runtime_checkable` checks only that the members exist, not their types or signatures.
- `# type: ignore[anything]` silences every pyright error on its line, whatever the code says.
- `list[int]` is not a `list[float]`. Take `Sequence` or `Iterable` in parameters.
- `@overload` signatures are checker-only; the implementation must handle every case and is the only one that runs.

## Mental model checklist

- Annotations are expressions the interpreter stores, lazily evaluated since 3.14, and never enforces.
- A type checker is a separate tool that reads the source; pyright in strict mode refuses unknown types.
- `Any` turns checking off; `object` accepts everything and allows almost nothing.
- Mutable collections are invariant; `Sequence`, `Iterable` and `Mapping` are the read-only, covariant views to take as parameters.
- Classes are nominal; `Protocol` and `TypedDict` are structural.
- `NewType` makes a distinct type for the checker and costs nothing at run time.
- Type parameters are declared in brackets, `def f[T]` and `class C[T]`, with bounds (`T: X`), constraints (`T: (X, Y)`) and defaults (`T = X`).
- Narrowing follows `isinstance`, `is None`, `==`, `in`, `match` and truthiness; `TypeIs` and `TypeGuard` let your own functions narrow.

## Key takeaways

- Configure pyright with `typeCheckingMode = "strict"` in `[tool.pyright]` and run it in CI; a type error never stops a Python program by itself.
- Write `list[int]`, `dict[str, int]` and `X | None`; import `Callable`, `Iterable`, `Sequence` and `Mapping` from `collections.abc`.
- Accept abstract types, return concrete ones.
- Use `Literal` for small sets of constants, `Final` for names that must not be rebound, `Self` for fluent methods and `Never` for functions that never return.
- Describe JSON-shaped dictionaries with `TypedDict`; prefer dataclasses for your own data.
- Use `Protocol` for "anything with these methods", and `NewType` to stop mixing up IDs.
- Use the `type` statement for aliases and the bracket syntax for generics; `ParamSpec` keeps decorated signatures checked.
- End exhaustive `if` chains with `assert_never`; prefer `TypeIs` to `TypeGuard`.
- Prefer `# pyright: ignore[rule]` to a bare `# type: ignore`, and `isinstance` to `cast`.
- Validate external data at run time, with Pydantic or by hand; annotations only describe it.

## Review Questions

1. What does `def scale(x: float) -> float: return x * 2` return for `scale("ab")`, and why doesn't Python raise an error?
2. After `count: int` at the top of a module, what happens when you read `count`?
3. What changed about annotations in Python 3.14, and what problem did it solve?
4. What are `Format.VALUE`, `Format.FORWARDREF` and `Format.STRING` in `annotationlib`, and which raises for an undefined name?
5. What does `from __future__ import annotations` do, and should new code targeting 3.15 use it?
6. Why are imports under `if TYPE_CHECKING:` useful, and what is `TYPE_CHECKING` at run time?
7. Name pyright's four `typeCheckingMode` values. What does `strict` report that `standard` does not?
8. What is the difference between `Any` and `object` as a parameter type? Give the TypeScript equivalents.
9. What does `isinstance([1], list[int])` do? What about `isinstance(3, int | str)`?
10. Why does pyright reject passing a `list[int]` to a parameter of type `list[float]`, and what parameter type fixes it?
11. Which type would you use for a parameter that is only looped over, one that is indexed, and one whose keys are only read?
12. `m = "w"` and then `open_log("x.log", m)`, where `mode: Literal["r", "w"]`. Does pyright accept it? Would TypeScript accept the equivalent with `let`?
13. What does `TIMEOUT: Final = 30` followed by `TIMEOUT = 60` do at run time, and what does pyright say?
14. When is `Never` the right return type? How does it differ from `None`?
15. Why does a fluent `where` method return `Self` rather than `Query`?
16. Write a `TypedDict` for `{"id": 1, "email": "a@b.c"}` where `nickname` may be missing and `id` must not be modified.
17. Given `class Movie(TypedDict)` with a `NotRequired` key `rating`, which of `m["rating"]`, `m.get("rating")` and `m["rating"]` inside `if "rating" in m:` does pyright accept?
18. What does `isinstance(m, Movie)` do for a `TypedDict` class, and what is `type(m)`?
19. What do `closed=True` and `extra_items=str` add to a `TypedDict`, and in which version were they added?
20. Find the problem: a `@runtime_checkable` protocol `Closeable` with `def close(self) -> None` is used as `if isinstance(obj, Closeable): obj.close()`, and it crashes with `TypeError: 'int' object is not callable`.
21. What does `NewType("UserId", int)` return when called, and what does it cost at run time? Why use it?
22. Rewrite `T = TypeVar("T")` / `def first(xs: Sequence[T]) -> T` in the 3.12 syntax, and write an alias `Pair` for a tuple of two values of the same type.
23. What is the difference between `def f[T: (int, str)]` and `def f[T: int | str]`? Which accepts `f(1, "x")` for `def f(a: T, b: T)`?
24. What does `class Result[T, E = str]` mean, and what is `Result[int]`?
25. Why does a decorator typed `Callable[..., R] -> Callable[..., R]` lose information, and how does `ParamSpec` fix it?
26. What runs when you call a function defined with three `@overload` signatures and one implementation?
27. Find the bug:

    ```python
    from typing import TypeGuard

    def is_str(x: object) -> TypeGuard[str]:
        return isinstance(x, str)

    def f(v: int | str) -> int:
        if is_str(v):
            return len(v)
        return v + 1
    ```

28. How does `assert_never` give you exhaustiveness checking, and what happens if it runs?
29. Why is `# pyright: ignore[reportAssignmentType]` safer than `# type: ignore[assignment]` under pyright?
30. A function annotated `-> Movie` returns `json.loads(text)`. Is the result validated? What would you use to validate it?
