# Final Tests: Answer Key

Each answer ends with the chapter that covers it. Code-reading answers show the exact output of a real run on CPython 3.15.2.

## Test 1

1.  **a.** CPython ships one feature release each October and supports it for five years: about two years of bug-fix releases, then security fixes only. (Ch. 1)
2.  **c.** `uv sync` creates `.venv` if needed and makes it match `uv.lock` exactly, removing packages that are not locked. `uv add` changes the dependencies, and `uv lock --upgrade` changes the lock file. (Ch. 1)
3.  **d.** The GIL lets one thread run Python bytecode at a time, but it is released while a thread waits for the network, so I/O-bound work overlaps. Pure-Python CPU work does not speed up on the standard build. (Ch. 1)
4.  **a.** Importing runs the module's top-level code once, with `__name__` set to the module name. The guard is true only for the module run as the main program (`python report.py` or `python -m report`). (Ch. 1)
5.  **b.** `//` rounds towards negative infinity and `%` takes the sign of the divisor, so `-7 // 2` is `-4` and `-7 % 2` is `1`. JavaScript gives `-3` (with `Math.trunc`) and `-1`. (Ch. 2)
6.  **c.** `NaN` is a non-zero float, so it is truthy in Python, unlike in JavaScript. Empty containers, `0.0` and `""` are falsy. (Ch. 2)
7.  **d.** Strings compare character by character, and `"1"` sorts before `"9"`. `1 == "1"` is `False` because `==` never coerces between numbers and strings; `[1, 2] < [1]` is `False` because the longer list with an equal prefix is the greater one. (Ch. 2, Ch. 3)
8.  **a.** `rstrip` removes any trailing characters that appear in the argument, treated as a set: `v`, `s`, `c`, `.`, `s` and `c` are stripped until `o` stops it. Use `removesuffix(".csv")`. (Ch. 2)
9.  **d.** Keys must be hashable. A tuple is hashable only when all its items are, so `(1, [2])` fails with `TypeError: unhashable type: 'list'`, while `(1, (2, 3))` works. Lists and sets are mutable and unhashable. (Ch. 3)
10. **c.** `frozendict` (new in 3.15) is not a subclass of `dict`, so `isinstance(x, dict)` rejects it. A function that only reads should check `collections.abc.Mapping`. (Ch. 3)
11. **b.** `to` is positional-only, `body` can be passed either way, and `retries` is keyword-only. (a) passes `to` by keyword, (b) passes `retries` positionally, and (d) omits the required `body`. (Ch. 4)
12. **b.** A t-string (3.14+) produces a `Template` whose strings and `Interpolation` objects stay separate, so a library can escape the values before joining them. (Ch. 2)
13. The program prints:

    ```text
    error: 'tuple' object does not support item assignment
    ([1, 3], 2)
    ```

    `t[0] += [3]` first calls the list's in-place `+=`, which extends the list, and only then tries to store the result back into the tuple, which fails. The list was already changed. (Ch. 3)
14. The program prints:

    ```text
    30 30 5
    x 0
    '' []
    ```

    `or` returns the first truthy operand (or the last one), so `0` is replaced by `30`, a common bug when `0` is a valid value. `and` returns the first falsy operand without evaluating the rest, so `1 / 0` never runs. (Ch. 2)
15. The program prints:

    ```text
    ['al', 'di', 'bo', 'cy']
    ['A', 'B', 'b', 'c']
       ab|3.14|0xff
    ```

    The last line starts with three spaces (`>5` right-aligns `ab` in five columns). Sorting is stable, so people with equal ages keep their original order. Strings sort by code point, so all capitals come before lowercase letters. (Ch. 2, Ch. 3)
16. The program prints:

    ```text
    [1, 2] [1, 2] [3] True
    ```

    The default list is created once, when `def` runs, and shared by every call that omits `bag`; `x` and `y` are the same object. The call that passes its own list is unaffected. (Ch. 4)
17. The program prints:

    ```text
    [2, 2, 2] [0, 1, 2]
    ```

    Closures look up `i` when they are called, after the comprehension has finished, so each sees the last value. A default argument is evaluated when each lambda is created, which captures the current value. (Ch. 4)
18. The program prints:

    ```text
    p ['y', 't', 'h', 'o'] n
    {'a': 0, 'b': 3} {'a': 1, 'b': 3}
    ```

    The starred name always receives a list. In `|` and `{**...}` merges, later keys win, and both build new dicts, so `d` is unchanged by the second line. (Ch. 3)
19. The program prints:

    ```text
    UnboundLocalError
    0 3
    ```

    `count += 1` assigns to `count`, so the compiler makes it local in the whole function, and reading it before assignment fails. `nonlocal n` lets `inc` rebind the variable of the enclosing call, and the two earlier calls left it at 2. (Ch. 4)
20. A bare name in a `case` is a capture pattern: it matches any value and binds it to a local `NOT_FOUND`, so every status other than 200 returns `"missing"`. (Python refuses to compile it only when another case follows.) Use a literal (`case 404:`) or a dotted name such as `case HTTPStatus.NOT_FOUND:` or `case Status.NOT_FOUND:`, which is compared by value. (Ch. 2, Ch. 3)
21. `[[0] * 3] * 3` repeats a reference to the same inner list three times, so all rows are one object. Build each row separately: `grid = [[0] * 3 for _ in range(3)]`. (`[0] * 3` is safe because integers are immutable.) (Ch. 3)
22. Floats are binary IEEE 754 values: the sum is `0.30000000000000004`, not `0.3`. For money, store `Decimal("0.1")` and `Decimal("0.2")` built from strings, or integer cents; for measurements, compare with `math.isclose(total, 0.3)`. (Ch. 2)
23. `RuntimeError: dictionary changed size during iteration`. Iterate over a copy of the keys, `for name in list(stock):`, or build a new dict: `stock = {k: v for k, v in stock.items() if v}`. (Ch. 3)
24. `pyproject.toml` holds the project metadata, the Python requirement, the direct dependencies with their ranges (and dependency groups such as `dev`), and the tool configuration, like `package.json`. `uv.lock` pins every package, direct and transitive, to exact versions and hashes for all platforms, like `package-lock.json`. Commit both; never commit `.venv`, the equivalent of `node_modules`. (Ch. 1)
25. `==` compares values by calling `__eq__`; `is` compares identity (same object). `None` is a singleton, so `x is None` is exact and cannot be fooled by a custom `__eq__`. Whether two equal integers or strings are the same object is an implementation detail (small-int cache, interning, constant folding), so `x is 1000` or `name is "admin"` may work in one place and fail in another; Python also emits a `SyntaxWarning` for `is` with a literal. (Ch. 2)
26. Keyword-only parameters (after `*`) force callers to name options and flags, so calls read clearly and the options can be reordered or added later: `def connect(host, *, timeout=10, ssl=True)`. Positional-only parameters (before `/`) keep the parameter name out of the API, so it can be renamed without breaking callers, and leave `**kwargs` free to accept any name: `def update(obj, /, **fields)`. (Ch. 4)
27. Put a PEP 723 block at the top of the file: `# /// script`, `# requires-python = ">=3.15"`, `# dependencies = ["httpx"]`, `# ///`. Colleagues run `uv run stats.py`; uv reads the block, fetches the interpreter if needed and builds a cached environment, with no project or manual virtual environment. Put the logic in functions and call `main()` under `if __name__ == "__main__":`, so tests can import the module without running the script. (Ch. 1)
28. Products by SKU: a `dict` (average O(1) lookup by key). Tags: a `set` per product (no duplicates, O(1) `in`), or a `frozenset` if the tags must be hashable. Last 100 events: `collections.deque(maxlen=100)` (O(1) appends, old events drop off the left). Order counts: `collections.Counter` (missing keys count as 0, and `most_common` gives the top SKUs). Default configuration: a `frozendict` (3.15), which has no mutating methods and can be shared safely; copy it with `|` to make a changed version. (Ch. 3)

## Test 2

1.  **c.** The presence of `yield` makes `def` a generator function; calling it returns a generator object, and the body starts running at the first `next()`. (Ch. 5)
2.  **d.** `zip` stops at the shortest input. With `strict=True` it raises `ValueError` when the inputs have different lengths, which turns a silent truncation into an error. (Ch. 5)
3.  **a.** `groupby` is like the Unix `uniq`: it starts a new group whenever the key changes. Sort by the same key first: `groupby(sorted(data, key=f), key=f)`. (Ch. 5)
4.  **c.** A `range` is an iterable that creates a fresh iterator on each `iter()`. `map` objects, generators and list iterators are one-shot iterators. (Ch. 5)
5.  **d.** `self.messages` finds the class attribute, and `append` mutates it, so all instances share one list. Create the list in `__init__` (or use a dataclass field with `default_factory=list`). (Ch. 6)
6.  **b.** Defining `__eq__` without `__hash__` sets `__hash__` to `None`, so `hash()` fails and the instance cannot go into a set or be a dict key. Define `__hash__` from the same fields as `__eq__`, or use `@dataclass(frozen=True)`. (Ch. 6)
7.  **c.** The `@dataclass` decorator runs when the class statement runs and raises `ValueError: mutable default <class 'list'> for field tags is not allowed: use default_factory`. Write `field(default_factory=list)`. (Ch. 6)
8.  **a.** `StrEnum` members are `str` instances, so they compare equal to their text, format as their value and serialise to JSON as strings. (Ch. 6)
9.  **d.** `KeyboardInterrupt`, `SystemExit` and `GeneratorExit` derive from `BaseException` directly, so `except Exception` does not catch them. A bare `except:` would. (Ch. 7)
10. **b.** `from None` sets `__suppress_context__`, so the traceback shows only the new exception; the original is still available as `__context__`. `from err` would set `__cause__` and show both. (Ch. 7)
11. **a.** `__exit__` receives the exception type, value and traceback; returning a truthy value tells Python the exception is handled. Returning `None` (the usual case) lets it propagate. (Ch. 7)
12. **b.** A lazy import (PEP 810, 3.15) binds the name immediately and loads the module on first use; errors such as `ModuleNotFoundError` move to that first use. It is allowed only at module top level and not inside `try`. (Ch. 8)
13. The program prints:

    ```text
    created
    start
    got 1
    middle
    got 2
    end
    []
    ```

    Creating the generator runs none of the body. Each `next()` from the `for` loop runs to the next `yield`; the last one runs the rest and ends the loop. The generator is then exhausted, so `list(g)` is empty. (Ch. 5)
14. The program prints:

    ```text
    True [4, 5]
    14 0
    ```

    `in` on an iterator consumes items until it finds a match, so only `4` and `5` are left. A generator expression can be consumed once; the second `sum` sees an empty iterator and returns `0`. (Ch. 5)
15. The program prints:

    ```text
    [('a', 2), ('b', 1), ('c', 3), ('a', 1)]
    [('a', 'b'), ('c', 'd'), ('e',)]
    [3, 5, 7]
    [0, 3, 6, 9]
    ```

    `groupby` groups consecutive equal items, so `a` appears twice. `batched` yields tuples and the last one may be short. `pairwise` gives overlapping pairs. `islice` takes four items from the infinite generator lazily. (Ch. 5)
16. The program prints:

    ```text
    1 1 11 10
    ```

    `self.total += 1` reads the class attribute and stores the result as an instance attribute, which shadows the class one from then on. `a` and `b` read `0` at creation; `c` was created after `Counter.total` became `10`. (Ch. 6)
17. The program prints:

    ```text
    True True 1
    FrozenInstanceError
    ```

    `compare=False` leaves `tags` out of `__eq__`, ordering and `__hash__`, so `v` and `w` are equal and the set keeps one of them. Ordering compares `(major, minor)` as tuples, so `2 < 10`. A frozen dataclass raises `dataclasses.FrozenInstanceError` on assignment. (Ch. 6)
18. The program prints:

    ```text
    try
    else
    finally
    5.0
    try
    except
    finally
    zero
    ```

    `else` runs only when the `try` body raised nothing; `finally` runs on the way out of the function in both cases, before the caller prints the returned value. `/` always returns a float. (Ch. 7)
19. The program prints:

    ```text
    open a
    open b
    body
    close b
    close a
    open x
    close x
    caught boom
    ```

    `ExitStack` unwinds in reverse order, like nested `with` blocks. With `@contextmanager`, an exception in the body is raised at the `yield`, so the `finally` runs before the exception reaches the outer `except`. (Ch. 7)
20. `__iter__` returns `self`, so the object is its own iterator and its position `self.i` is never reset; after one pass it is exhausted. Make the class an iterable rather than an iterator by writing `__iter__` as a generator: `def __iter__(self): yield from self.items` (and drop `__next__` and `self.i`). Each loop then gets a fresh generator. (Ch. 5)
21. `__exit__` returns `True` unconditionally, which tells Python to suppress any exception raised in the body. Return `None` (just leave out the `return`), or `False`, so exceptions propagate after the timing is printed. (Ch. 7)
22. `UnboundLocalError: cannot access local variable 'f' where it is not associated with a value`. When `open` fails, `f` is never assigned, and the `finally` block's `f.close()` raises, replacing the `return {}`. Use `with`: `try: with open(path, encoding="utf-8") as f: return json.load(f)` and `except FileNotFoundError: return {}`. (Ch. 7)
23. `from settings import DEBUG` copies the current binding (`False`) into `app`'s namespace. `enable_debug` rebinds `settings.DEBUG`, which `app.DEBUG` never sees. Import the module and read the attribute at use time: `import settings` and `if settings.DEBUG:`. (Ch. 8)
24. Use a generator expression when the values are consumed once, in order, especially by a function such as `sum`, `any`, `max` or `"".join`, or when the data is large or infinite: it holds one item at a time. Use a list when you need `len()`, indexing or slicing, several passes, printing for debugging, or sorting in place. (Ch. 5)
25. The `exists` check (LBYL) has a race: the file can be deleted or replaced between the check and the `open`, so the `open` can still fail (and the file is not closed). EAFP opens it directly in a `try` and handles `FileNotFoundError`, with a `with` block to close it: the operation and the check are the same step. (Ch. 7)
26. `raise NewError(...) from err` translates a low-level error into your own type and records the original as `__cause__` (the traceback shows "The above exception was the direct cause..."); use it at API boundaries. A bare `raise` re-raises the current exception unchanged; use it when you only log or clean up. `err.add_note(...)` attaches an extra line of context to the same exception without changing its type; use it when you know something useful (which file, which row) but cannot handle the error. (Ch. 7)
27. One base class, `class ShopError(Exception)`, exported from the package, with specific subclasses such as `PaymentDeclined(ShopError)`, `ApiUnavailable(ShopError)` and `NotFoundError(ShopError, LookupError)` (or `KeyError` if it is used like a missing key), so callers can catch either the specific case or the familiar built-in. Inside the library, catch `httpx.HTTPStatusError` and `httpx.TransportError` at the boundary and `raise ... from err`, so `httpx` stays an implementation detail but the original is kept in the traceback. Callers catch specific subclasses where they can recover and `ShopError` at the edge of their program; nobody should need `except Exception`. (Ch. 7)
28. Open the file with `with open(path, encoding="utf-8") as f`, which yields lines lazily; chain generator functions or generator expressions (parse each line, keep status 500) so only one line is in memory at a time. Count per endpoint with a `Counter` as the filtered records stream past, and feed the stream to `itertools.batched(records, 1000)` to insert 1,000 rows per transaction. Nothing calls `list()` on the stream, so memory stays flat whatever the file size. Package it in a `src/` layout project (`src/logjob/`), with a `main()` function and `[project.scripts] logjob = "logjob.cli:main"` in `pyproject.toml`; installing the project (or `uv tool install`) creates the `logjob` command, and `python -m logjob` works if the package has a `__main__.py`. (Ch. 5, Ch. 7, Ch. 8)

## Test 3

1.  **c.** Annotations are metadata: they are stored (lazily, since 3.14) and used by pyright, IDEs and libraries such as Pydantic, but the interpreter never checks them. `f("x")` runs normally. (Ch. 9)
2.  **d.** Since 3.14 (PEP 649 and 749), annotations are evaluated lazily, when they are first requested, so forward references work without quotes. Reading `__annotations__` before the name exists raises `NameError`; `annotationlib` can return forward references or strings instead. (Ch. 9)
3.  **a.** `isinstance` raises `TypeError: isinstance() argument 2 cannot be a parameterized generic`. Element types are not stored at run time; check `isinstance(x, list)` and then the items, or validate with a library. (Ch. 9)
4.  **d.** Mutable containers are invariant: a function that takes `list[float]` may append `0.5`, which would corrupt a `list[int]`. pyright's message even suggests switching to `Sequence`, which is read-only and covariant. (Ch. 9)
5.  **a.** `Any` is TypeScript's `any`: anything goes, in both directions. `object` is like `unknown`: every value is accepted, but you must narrow it (for example with `isinstance`) before using type-specific operations. (Ch. 9)
6.  **c.** A `TypedDict` class is for the type checker; calling it builds a plain `dict`, and `isinstance(m, Movie)` raises `TypeError`. (Ch. 9)
7.  **d.** At run time `UserId` is a callable that returns its argument unchanged; pyright treats the result as a distinct type, which stops IDs from being mixed up. (Ch. 9)
8.  **b.** The `type` statement (3.12+) creates a lazily evaluated `TypeAliasType`, and the bracket list declares its type parameters without a separate `TypeVar`. (Ch. 9)
9.  **a.** `TypeIs` narrows in both branches: to `str` when the function returns `True` and to the rest of the union, `int`, when it returns `False`. A `TypeGuard` narrows only the positive branch and leaves `str | int` in the `else`. (Ch. 9)
10. **b.** Decorators apply bottom-up, so `b` wraps `f` first and `a` wraps the result; at call time the outermost wrapper (`a`'s) runs first. (Ch. 10)
11. **c.** In attribute lookup, data descriptors on the class come first, then the instance `__dict__`, then non-data descriptors and plain class attributes. Functions have only `__get__`; `property` has `__get__`, `__set__` and `__delete__`. (Ch. 10)
12. **b.** `__getattribute__` runs on every access; `__getattr__` is the fallback called only when that normal lookup raises `AttributeError`. That is why it is the one to override in most cases. (Ch. 10)
13. The program prints:

    ```text
    decorating add
    defined
    call add (2, 3)
    5 add 2
    ```

    The decorator runs once, when the `def` statement runs. `functools.wraps` copies `__name__` and sets `__wrapped__` to the original function, so calling `__wrapped__` bypasses the trace. All three arguments of the last `print` are evaluated before anything is printed. (Ch. 10)
14. The program prints:

    ```text
    apply i
    apply b
    <b><i>hi</i></b>
    ```

    The decorator closest to the `def` is applied first, and the outermost wrapper runs first at call time, so the `b` tag ends up outside. (Ch. 10)
15. The program prints:

    ```text
    6 ['_price', '_qty']
    qty must be > 0
    Positive
    ```

    `__set_name__` gives each descriptor its attribute name when the class is created. `Positive` is a data descriptor, so `self.price = price` in `__init__` goes through `__set__`, which stores the value under `_price` in the instance. On the class, `__get__` receives `obj=None` and returns the descriptor itself. (Ch. 10)
16. The program prints:

    ```text
    2 2 1 True
    2 2
    ```

    `cached_property` is a non-data descriptor: the first access stores the result in the instance `__dict__` under `data`, which then wins over the descriptor, so the method runs once. `property` is a data descriptor, so the `size` entry in `__dict__` is ignored. Deleting `c.data` removes the cached value, and the next access recomputes it. (Ch. 10)
17. The program prints:

    ```text
    {'csv': 'Csv', 'json': 'Json'}
    8080 localhost
    False
    ```

    Keyword arguments in the class statement are passed to `__init_subclass__`, which runs when each subclass is created. `__getattr__` runs only for missing attributes and raises `AttributeError`, so `getattr` with a default and `hasattr` behave correctly. (Ch. 10)
18. The program prints:

    ```text
    5
    NameError: name 'Missing' is not defined
    {'x': 'Missing', 'y': 'int', 'return': 'str'}
    ```

    Since 3.14 annotations are evaluated only when requested, so the `def` and the call succeed although `Missing` does not exist. `__annotations__` evaluates them and fails; `Format.STRING` returns the source text of each annotation without evaluating anything. (Ch. 9)
19. The program prints:

    ```text
    int dict
    '2009' True
    True
    ```

    `NewType` returns its argument and `TypedDict` builds a plain `dict`; neither validates, so the string year is stored as given. `isinstance` accepts a union of classes. A `runtime_checkable` protocol checks only that the members exist, so a `close` that is an integer passes. (Ch. 9)
20. The wrapper calls `fn` but discards its result, so it returns `None`; and without `functools.wraps` it has the wrapper's name, docstring and signature. Fix: add `@functools.wraps(fn)` above `def wrapper`, store `result = fn(*args, **kwargs)`, print the timing (in a `finally` if it should also be printed on errors), and `return result`. (Ch. 10)
21. The descriptor is one object stored on the class and shared by every instance, and it keeps the value in `self.value`, so all `Account` objects share one owner. (Reading before any assignment also raises `AttributeError` on the descriptor.) Store per-instance data on the instance: add `def __set_name__(self, owner, name): self.name = name`, then in `__set__` write `obj.__dict__[self.name] = value`, and in `__get__` return `self` when `obj is None`, otherwise look up `obj.__dict__[self.name]` inside `try ... except KeyError: raise AttributeError(self.name) from None`. (Ch. 10)
22. `__getattr__` raises `KeyError` for unknown names, but `hasattr`, `getattr` with a default and the `copy` and `pickle` protocols only expect `AttributeError`, so the `KeyError` escapes. `copy.copy` creates the new object without calling `__init__` and then checks it for `__setstate__`, which `__getattr__` handles; the `self.cache` read then finds no `cache` attribute, which calls `__getattr__("cache")` again, which reads `self.cache`, and so on until `RecursionError`. Fix: guard the internal state and translate the error: `if (name.startswith("__") and name.endswith("__")) or name in ("loader", "cache"): raise AttributeError(name)`, read the state through `self.__dict__.get("cache")`, and use `try: return cache[name]` with `except KeyError: raise AttributeError(name) from None`. (Ch. 10)
23. pyright reports that an argument of type `list[int]` cannot be assigned to the parameter `values` of type `list[float]`, because the type parameter of `list` is invariant, and suggests `Sequence`. Change the signature to `def mean(values: Sequence[float]) -> float:` with `from collections.abc import Sequence`; the function only reads its argument, and a read-only `Sequence` is covariant, so `list[int]` is accepted (an `int` is acceptable where a `float` is expected). (Ch. 9)
24. Annotations are not checked at run time, and `json.loads` returns `Any`, so pyright simply believes the `-> Order` annotation: a missing key or a string where an `int` was expected passes through silently and fails later, far from the cause. Validate at the boundary: parse into a Pydantic model (or a dataclass built by a hand-written validator that checks keys and types and raises a clear error), and let the rest of the code work with the validated type. (Ch. 9)
25. `cached_property` defines only `__get__`, so it is a non-data descriptor. Its first `__get__` computes the value and stores it in the instance `__dict__` under the same name; because the instance `__dict__` takes priority over non-data descriptors, later accesses find the stored value without calling the descriptor. `property` defines `__set__` as well (even a read-only one raises from it), so it is a data descriptor and always wins over the instance `__dict__`; its getter runs on every access. (Ch. 10)
26. `Callable[..., R]` forgets the parameter list, so pyright accepts any arguments for the decorated function and cannot check calls. A `ParamSpec` captures the whole parameter list and reuses it: `def timed[**P, R](fn: Callable[P, R]) -> Callable[P, R]:`, with the wrapper written as `def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:`. The 3.12 bracket syntax declares `P` and `R` in place, without `ParamSpec("P")` and `TypeVar("R")` at module level. (Ch. 9, Ch. 10)
27. `app.get(path)` is a decorator factory: it returns a decorator that stores `(method, path, fn)` in the app's route table and returns `fn` unchanged, so the function stays callable and testable. At registration (or first request), the framework calls `inspect.signature(fn)` to list the parameters, their kinds and defaults, and `annotationlib.get_annotations(fn)` (or `typing.get_type_hints`) to get the evaluated types, without calling the function. For a request it matches `user_id` against the path pattern, reads `verbose` from the query string, converts each string with a converter chosen from the annotation (`int(...)`, and an explicit truth table for `bool`, because `bool("false")` is `True`), uses the default when a value is missing, answers 422 on a conversion error, and finally calls `fn` with `sig.bind(**values)` to check that every required argument is present. (Ch. 10, Ch. 9, Ch. 4)
28. Write a `Field` base descriptor with `__set_name__` (to learn its name) and `__set__` that calls a `validate` method before storing the value in `obj.__dict__[self.name]`; `Str` and `Int` subclass it and check `max_len` or `min`. In `Model.__init_subclass__`, collect the subclass's `Field` attributes in definition order (walk `cls.__mro__` to include inherited ones) into `cls._fields`, which serialisation, `__repr__` and a generated `__init__(**values)` can use. This needs no metaclass because `__set_name__` and `__init_subclass__` run during class creation anyway. Use a dataclass instead when you only need records with defaults and equality, and Pydantic when data comes from outside (JSON, forms, environment) and needs parsing, coercion, nested models, error reports and JSON Schema; hand-written machinery is worth it only for a small, specific need. (Ch. 10, Ch. 6)

## Test 4

1.  **b.** Joining an absolute path replaces everything before it, so the result is `/etc/passwd`. Check user-supplied names (reject absolute paths and `..`, or resolve and test `is_relative_to(base)`) before joining. (Ch. 11)
2.  **c.** `Path.replace` overwrites the target atomically on both systems, but only within one file system, so the temporary file must live in the target's folder. `Path.rename` fails on Windows when the target exists, and `fsync` alone cannot stop a half-written file. (Ch. 11)
3.  **d.** Mode `"x"` is exclusive creation: it creates the file and raises `FileExistsError` if it exists. `"a"` appends, `"w"` truncates. (Ch. 11)
4.  **d.** `tomllib` is in the standard library, reads only, and `load` takes a binary file (`open(p, "rb")`); `loads` takes a string. Writing TOML needs a third-party package such as `tomli-w`. (Ch. 11)
5.  **a.** Ordering comparisons between naive and aware datetimes raise `TypeError` (`can't compare offset-naive and offset-aware datetimes`); equality returns `False` instead of raising. (Ch. 11)
6.  **b.** A string argument to `sys.exit` is printed to stderr and the exit code is 1. `sys.exit()` gives 0 and `sys.exit(4)` gives 4. (Ch. 12)
7.  **c.** `subprocess.run` does not check the exit code unless you pass `check=True` (or test `returncode` yourself), so the broken build is uploaded. (Ch. 12)
8.  **b.** A library logs to `logging.getLogger(__name__)` and leaves configuration to the application; calling `basicConfig` or adding root handlers in a library takes that choice away from the application. (Ch. 12)
9.  **c.** httpx does not follow redirects unless `follow_redirects=True`, and its default `Timeout(5.0)` applies to each of the connect, read, write and pool phases. It never raises for a status code unless you call `raise_for_status()`. (Ch. 13)
10. **a.** `ConnectError` and `ReadTimeout` are transport errors under `RequestError`. `HTTPStatusError` is a sibling; both share the base `httpx.HTTPError`. (Ch. 13)
11. **c.** The teardown after `yield` runs after the test whatever its outcome. It does not run only when the fixture itself fails before reaching `yield`. (Ch. 15)
12. **a.** `capsys` captures `sys.stdout` and `sys.stderr` (`capsys.readouterr()`); `caplog` captures log records (`caplog.records`, `caplog.text`). (Ch. 15)
13. **b.**

    ```text
    {"b": 1, "a": [1, 2], "3": null, "ok": true}
    False None list
    {"x": NaN}
    ```

    JSON keys are always strings and tuples become arrays, so the round trip is not equal to the original. `json.dumps` writes `NaN` by default, which is not valid JSON; pass `allow_nan=False` to get a `ValueError` instead. (Ch. 11)
14. **c.**

    ```text
    2026-03-29T12:00:00+02:00
    23:00:00
    1 day, 0:00:00
    ```

    Adding a `timedelta` to an aware datetime is wall-clock arithmetic: same local time, new offset. Subtracting two datetimes in the same zone is wall-clock too; convert to UTC to get the 23 real hours. (Ch. 11)
15. **a.**

    ```text
    ['b>bold</b> and <i>it</i']
    ['b', '/b', 'i', '/i']
    [('a', '1'), ('b', '2')]
    x2 y44
    None 123
    ```

    `.+` is greedy and runs to the last `>`; `.+?` stops at the first. With two groups `findall` returns tuples. `re.match` anchors at the start of the string, so it finds nothing; `re.search` scans. (Ch. 11)
16. **b.**

    ```text
    DEBUG app.db query took 12 ms
    WARNING app.web slow request
    INFO app.db pool size 5
    ```

    A logger's effective level is its own level or the nearest ancestor's. `app.db` has `DEBUG`, so both its messages pass, and propagation to the root handler does not check the root's level. `app.web` inherits `WARNING` from the root and later `ERROR` from `app`, so the second warning is dropped. (Ch. 12)
17. **d.**

    ```text
    finally
    exit code 3
    'disk full'
    ```

    `SystemExit` derives from `BaseException`, so `except Exception` does not catch it; `finally` still runs, and "end of main" is skipped. `e.code` holds the argument as given, here the string. (Ch. 12)
18. **b.**

    ```text
    301 True
    200 {'ok': True} 1
    404 False
    HTTPStatusError
    ```

    Without `follow_redirects=True` httpx returns the 301 itself. With it, the redirect response is kept in `history`. A 404 is a normal response until `raise_for_status()` turns it into `HTTPStatusError`, a subclass of `HTTPError`. (Ch. 13)
19. **a.**

    ```text
    call(1, key='a')
    {'id': 1}
    KeyError 'gone'
    [call.save(1, key='a'), call.load(1), call.load(2)]
    True True
    ```

    An iterable `side_effect` supplies one result per call and raises exception instances. `method_calls` records calls on child mocks, including the one that raised. Child attributes are created on first access and then reused, and a `Mock` is truthy. (Ch. 15)
20. **c.**

    ```text
    Namespace(paths=['a', 'b'], keep=3, dry_run=False)
    False 4
    [] 7
    ```

    `type=int` converts the option, `--dry-run` becomes `dry_run`, and `nargs="*"` accepts zero values, giving `[]`. The `Namespace` repr lists attributes in the order they were added. (Ch. 12)
21. Without `newline=""`, the text layer translates the `\r\n` that `csv` writes into `\r\r\n` on Windows, which spreadsheets show as an extra empty row. The `open` call also has no `encoding`, so the file uses the locale's encoding instead of UTF-8. Fix: `open(path, "w", newline="", encoding="utf-8")`. For a file other programs read, also write it atomically. (Ch. 11)
22. `TypeError: can't compare offset-naive and offset-aware datetimes`. Since 3.11 `fromisoformat` parses `Z` and returns an aware datetime, while `datetime.now()` is naive. Fix: compare with `datetime.now(UTC)`, and reject naive inputs (or attach UTC to them deliberately). (Ch. 11)
23. httpx does not raise for a 404, so `except httpx.HTTPError` never triggers for it. The function validates the error body as a `User` and raises a Pydantic `ValidationError` (`id` and `name` missing). Fix: call `r.raise_for_status()` inside the `try`, or check `if r.status_code == 404: return None` before validating, and let other errors propagate rather than turning every network failure into `None`. (Ch. 13)
24. `report.py` copied the name `load_orders` into its own namespace when it was imported, so patching `shop.db.load_orders` replaces a name `report` no longer looks up. Patch where the name is used: `patch("shop.report.load_orders", return_value=[])`. If `report` did `import shop.db` and called `shop.db.load_orders()`, patching `shop.db.load_orders` would work. Better still, inject the loader. (Ch. 15)
25. Results (the JSON) go to stdout, so that `tool > out.json` and pipes receive only data. Progress, warnings and errors go to stderr, preferably through `logging`. Exit codes: 0 for success; "nothing to do" is usually also 0 (or a documented distinct code if callers must tell the difference); invalid input 2 (as `argparse` does) or another non-zero code, with the message on stderr. When `sys.stdout.isatty()` is true a person is watching, so the tool can print a table, colours or a progress bar; when output is piped it should write plain, machine-readable output. When `sys.stdin.isatty()` is false the tool can read input from a pipe. `main()` returning a code keeps it testable: a test calls `main([...])` and checks the number, and only the `if __name__ == "__main__": sys.exit(main())` line ends the process. (Ch. 12)
26. The default timeout is 5 seconds per phase, not per request. The read timeout covers each wait for the next chunk and restarts whenever data arrives, so a byte every three seconds never exceeds it, and the request runs for the full two minutes. For a total deadline: use `httpx.AsyncClient` and wrap the request in `async with asyncio.timeout(30):` (or `asyncio.wait_for`), or stream the response with `client.stream` and check `time.monotonic()` against a deadline while iterating, closing the response when it passes. (Ch. 13, Ch. 14)
27. Hypothesis generates inputs from the strategy and runs the test. When an input fails, it shrinks it: it tries simpler inputs (shorter strings, smaller numbers) that still fail, and reports the minimal failing example. It also saves failing examples in its database (`.hypothesis/`) and replays them first on the next run. To keep an example for good, add `@example(...)` to the test (or write a normal parametrized test for it). Properties for `slugify`: the output contains only `[a-z0-9-]`, never starts or ends with `-`, and is idempotent (`slugify(slugify(t)) == slugify(t)`). (Ch. 15)
28. A good answer covers: a Typer app (or `argparse`) with options such as `--output`, `--since`, `--dry-run`, `--verbose`, and `main` returning an exit code; settings from the environment with pydantic-settings (`PRICESYNC_API_URL`, `PRICESYNC_TOKEN` as `SecretStr`, optional `.env`), never the token on the command line; `logging` configured once in `main` (to stderr or a log file, `--verbose` for `DEBUG`), with no `print` for diagnostics; one `httpx.Client` with `base_url`, an auth header or `httpx.Auth`, explicit timeouts and a `User-Agent`; a pagination generator that follows `next` links or cursors; retries with exponential backoff and jitter for connection errors, `429` and `503`, honouring `Retry-After`, with a cap on attempts (stamina or a small loop), and a token bucket if the API documents a rate; Pydantic models to validate each page; the CSV written with `newline=""` and `encoding="utf-8"` to a temporary file in the target folder, then `Path.replace`, so the consumer never sees a partial file; exit codes 0 for success and non-zero for configuration, network or validation failures, so cron or the Task Scheduler can alert; installation with `uv tool install .` (or an inline-metadata script run with `uv run`), and a scheduler entry that uses absolute paths, sets the working directory and environment, and redirects output to a log. (Ch. 11, Ch. 12, Ch. 13)
29. A good answer covers: the client takes an `httpx.Client` as a parameter, so tests pass one built on `httpx.MockTransport` with a handler that serves fixed pages, `429` then `200`, and `Retry-After` values; a pytest fixture returns that client (factory fixture for different scenarios) and `parametrize` covers status codes; the backoff's sleep is injected or patched so tests do not wait; the CSV writer is tested with `tmp_path`, reading the file back with `csv.DictReader`, and a test simulates a failure mid-write to show the old file survives; configuration tests use `monkeypatch.setenv`/`delenv` and build `Settings()` directly, clearing any cached settings; the CLI is tested with Typer's `CliRunner` (or by calling `main([...])`), checking `exit_code` and output, with `capsys`/`caplog` for streams and logs; one Hypothesis property, such as "a CSV row parsed back equals the product written" or "pagination over any list of pages yields every item once"; markers keep slow or live-API tests out of CI; coverage with `--cov-branch` checks that both sides of each retry and error branch run, because line coverage misses the untaken `else` paths that are exactly the error handling. (Ch. 12, Ch. 13, Ch. 15)

## Test 5

1.  **c.** ASGI is an async callable taking `scope` (connection type, path, headers and so on), `receive` and `send`. Starlette and FastAPI build `Request` and `Response` on top of it. (Ch. 16)
2.  **a.** An `async def` endpoint runs on the event loop thread; a blocking call stops every other request in that worker. Use an async client such as `httpx.AsyncClient`, declare the endpoint as plain `def` (FastAPI then runs it in the thread pool), or wrap the call in `run_in_threadpool`/`asyncio.to_thread`. (Ch. 16)
3.  **d.** Names in the path template are path parameters, Pydantic models are the body, and remaining simple types are query parameters. (Ch. 16)
4.  **c.** `fastapi dev` is for development (reload, `127.0.0.1`); `fastapi run` is Uvicorn with production defaults (no reload, `0.0.0.0`); plain `uvicorn` listens on `127.0.0.1`. (Ch. 16, Ch. 20)
5.  **a.** `response_model` takes precedence over the return annotation and filters the output, so `password_hash` is dropped. This lets you return an ORM object or an internal model while documenting and sending the public shape. (Ch. 16)
6.  **d.** `HTTPException` is raised, not returned, and FastAPI's handler turns it into `{"detail": "Gone"}` with status 404. (Ch. 16)
7.  **b.** Password hashing is slow on purpose (tens of milliseconds of CPU and memory-hard work). On the event loop that time blocks every other request of the worker, so it runs in a thread. (Ch. 18)
8.  **c.** 401 means "not authenticated" and must carry `WWW-Authenticate` (for bearer tokens, `Bearer`); 403 means "authenticated but not allowed". For resources the user must not even know about, answer 404 instead (Question 20). (Ch. 18)
9.  **d.** `selectinload` runs one extra `SELECT ... WHERE id IN (...)` for the collection, without multiplying rows; `joinedload` suits many-to-one relationships like the owner. A `joinedload` of a collection duplicates the parent rows and needs `.unique()`. That makes two queries, not 101. (Ch. 17)
10. **a.** Commit expires all instances so that the next access sees what the database now holds (other transactions may have changed it). In async code that reload raises `MissingGreenlet`, so async session factories use `expire_on_commit=False`. (Ch. 17)
11. **b.** Background tasks run in the same process after the response is sent. There is no persistence, retry or visibility; for work that must not be lost, use a job queue. (Ch. 19)
12. **b.** `app.dependency_overrides` maps the original dependency to the replacement. Clear it after the test (`app.dependency_overrides.clear()` in a fixture's teardown), or it leaks into later tests. (Ch. 18, Ch. 19)
13. **a.**

    ```text
    201 True {'title': 'milk', 'qty': 2}
    422 [['path', 'list_id'], ['body', 'title']]
    ```

    Lax mode converts `"yes"` to `True` and `"2"` to `2`. Validation collects every error before answering, so the second request reports both the bad path parameter and the missing body field; `loc` starts with where the value came from. (Ch. 16)
14. **b.**

    ```text
    {'title': None, 'notes': None, 'tags': ['py']}
    {'title': None, 'tags': ['py']}
    {'tags': ['py']}
    ['tags', 'title']
    ```

    `exclude_unset` keeps fields the client sent, even an explicit `None`, which is how a `PATCH` endpoint tells "clear this field" from "leave it alone". `exclude_none` drops every `None`, losing that difference. (Ch. 16)
15. **d.**

    ```text
    ['settings', 'db', 'settings', 'user']
    ```

    Within one request each dependency runs once and its value is reused, so `get_db` runs once although two places ask for it. `use_cache=False` forces a separate call of `get_settings` for that one parameter. (Ch. 18)
16. **d.**

    ```text
    session open
    tx begin
    endpoint
    tx end
    send email
    session closed
    client got 200
    ```

    `scope="function"` runs `get_tx`'s teardown as soon as the endpoint returns, before the response is sent. The default teardown of `get_session` runs after the response is sent, here after the background task. Because `TestClient` waits for the whole ASGI call, the print in the test comes last. (Ch. 18, Ch. 19)
17. **c.**

    ```text
    auth in
    timing in
    endpoint
    timing out
    auth out
    checked
    ```

    Each middleware added later wraps the ones before it, so the last one added (`auth`) is outermost: it sees the request first and the response last. (Ch. 18)
18. **c.**

    ```text
    None True
    False 1
    True 2
    None
    ```

    Before a flush the new object has no primary key, but `back_populates` already set `author` in Python. The commit expires attributes, so `name` is not in `__dict__` until the next access reloads the row. The query returns the same object from the identity map. `one_or_none()` returns `None` for no rows. (Ch. 17)
19. **d.**

    ```text
    ExpiredSignatureError
    ok 42
    InvalidAlgorithmError
    DecodeError
    ```

    An `exp` in the past fails unless `leeway` covers it. An algorithm list that does not contain the token's `alg` raises `InvalidAlgorithmError`. Without `algorithms`, PyJWT refuses to decode, which rules out algorithm-confusion attacks. All are subclasses of `InvalidTokenError`. (Ch. 18)
20. The endpoint never checks that the bookmark belongs to `user`, so any logged-in user can read any bookmark by guessing ids (an insecure direct object reference, OWASP's broken access control). Load with `select(Bookmark).where(Bookmark.id == bookmark_id, Bookmark.owner_id == user.id)`, or compare `bookmark.owner_id` with `user.id`, and answer 404 in both the "missing" and "not yours" cases, so the API does not reveal that the id exists. Add a test where Bob requests Ann's bookmark. (Ch. 18)
21. `MissingGreenlet`: `user.posts` is a lazy relationship, and an implicit load outside an `await` has nowhere to suspend. Fixes: load eagerly, `await session.get(User, user_id, options=[selectinload(User.posts)])`; or query the titles directly with `select(Post.title).where(Post.user_id == user_id)`; or, with the `AsyncAttrs` mixin, `await user.awaitable_attrs.posts`. Also missing: a check for `user is None`, which should be a 404 instead of an `AttributeError`. (Ch. 17)
22. `dependency_overrides` is a dictionary on the shared `app`, and the first test never removes its entry, so the second test still runs as `ADMIN`. Set overrides in a fixture that clears them after `yield` (`app.dependency_overrides.clear()`), or use `try`/`finally`. (Ch. 18, Ch. 19)
23. PostgreSQL cannot add a `NOT NULL` column to a table with rows, because the existing rows would hold `NULL` (`column "visits" of relation "bookmarks" contains null values`). The developer's table was empty. Add `server_default=sa.text("0")` (and drop the default in a later migration if you do not want it), or add the column as nullable, fill it with a data migration, then set `nullable=False`. Test migrations against a copy of real data. (Ch. 17)
24. A fast hash such as SHA-256 can be computed billions of times per second on GPUs, so a leaked database is brute-forced quickly; a salt only stops precomputed tables. Argon2id is deliberately slow and memory-hard: `m=65536` is the memory in KiB (64 MiB), `t=3` the number of passes, `p=4` the parallelism, followed by the random salt and the hash, so two hashes of one password differ and the verifier reads its parameters from the string. When the email is unknown, verifying `DUMMY_HASH` makes the response take as long as for a wrong password, so timing does not reveal which emails exist; the same error message serves the same purpose. (Ch. 18)
25. `flush()` sends the pending `INSERT`/`UPDATE`/`DELETE` statements inside the current transaction, which fills in generated keys, but nothing is permanent; `commit()` flushes and then commits the transaction. The session autoflushes before a query and before `session.get` needs the database, so queries see pending changes. With `join_transaction_mode="create_savepoint"`, the test opens a connection and an outer transaction, binds the app's session to that connection, and the session's `commit()` only releases a savepoint; at the end the test rolls back the outer transaction, so nothing the app "committed" survives. (Ch. 17, Ch. 19)
26. The lifespan is an async context manager that runs once per worker process: code before `yield` runs at startup (create the engine, an `httpx.AsyncClient`, start worker tasks), code after it at shutdown (stop workers, close clients, dispose the engine). One `async with` around the `yield` guarantees cleanup even if startup partly fails. Long-lived, shareable objects such as pools live there, while a session is per request, must not be shared between concurrent requests, and needs its own commit or rollback, so it is a `yield` dependency. With four workers there are four separate processes: an in-process job queue exists four times (a job lands in whichever worker served the request, and is lost if it dies), and a WebSocket broadcast list only reaches clients connected to the same worker. Fix: a shared job queue and a pub/sub channel such as PostgreSQL `LISTEN/NOTIFY` or Redis. (Ch. 19, Ch. 20)
27. A good answer covers: `POST /auth/token` accepting `OAuth2PasswordRequestForm` (or JSON), passwords hashed with Argon2id via pwdlib, verification in a thread, dummy-hash timing protection and one generic error; short-lived JWT access tokens (say 15–30 minutes) signed with HS256 from a `SecretStr` setting (or asymmetric keys), with `sub`, `exp`, `iat` and perhaps `jti`, decoded with an explicit `algorithms=[...]`, catching `InvalidTokenError`; `OAuth2PasswordBearer` plus a `get_current_user` dependency that loads the user from the database on each request (so deleted or disabled users are rejected) and a `CurrentUser` alias; for revocation after a password change, a per-user token version or `password_changed_at` compared with `iat`; ownership enforced in queries, with 404 for other users' bookmarks, 401 with `WWW-Authenticate` for missing or invalid tokens and 403 for role failures (`require_admin` dependency); API keys stored hashed, sent in a header, compared with `secrets.compare_digest`, scoped and revocable; `CORSMiddleware` with an explicit list of origins (never `*` with credentials), noting that CORS does not protect the API from non-browser clients; RFC 9457 problem details (`application/problem+json`) for all errors, with no internal details in 500s; rate limiting on login. (Ch. 18)
28. A good answer covers: `POST /imports` receives the file as `UploadFile` (streamed to disk or object storage, with a size limit), validates the format quickly and answers `202` with an import id and a `Location` such as `/imports/{id}`; `GET /imports/{id}` returns status, and `GET /imports/{id}/events` streams progress with SSE (one-way progress suits SSE; it reconnects and passes proxies easily), or a WebSocket if the browser must send commands. `BackgroundTasks` and an in-process queue are wrong here, because with four workers and restarts the job must survive and be visible: use a job queue (on PostgreSQL alone, a Postgres-backed queue; otherwise arq, Celery or similar), with jobs that carry the import id, not ORM objects, and open their own sessions. The worker parses in batches, deduplicates by normalised URL with a unique constraint and `INSERT ... ON CONFLICT DO NOTHING`, records progress in an `imports` table, checks links with a shared `httpx.AsyncClient` under a `Semaphore`, and publishes progress through `LISTEN/NOTIFY` (or Redis pub/sub) so the SSE endpoint in any worker can relay it. Tests use `httpx.AsyncClient` with `ASGITransport`, a PostgreSQL test database created once per session with migrations, per-test transactions rolled back with `join_transaction_mode="create_savepoint"`, dependency overrides for the current user and the link checker (an `httpx.MockTransport`), the job function called directly in tests rather than through the queue, and a small end-to-end test for the SSE stream. (Ch. 17, Ch. 19)

## Test 6

1.  **d.** `object.__getattribute__` first looks for a data descriptor (one with `__set__` or `__delete__`) in the type's MRO, then the instance `__dict__`, then a non-data descriptor or plain class attribute; only if all fail is `__getattr__` called. (Ch. 10)
2.  **c.** `cached_property` defines only `__get__`. The first access computes the value and stores it in the instance `__dict__` under the attribute's name; from then on the instance dictionary wins the lookup and the descriptor is never called. `del obj.attr` removes the cached value. (Ch. 10)
3.  **d.** `__init_subclass__` runs on the parent for each new subclass, after the class object exists, and receives the class-statement keywords. `__set_name__` runs per descriptor, and `__new__` on the base class creates instances, not classes. (Ch. 10)
4.  **b.** The GIL lets one thread run bytecode at a time, but it is released during blocking I/O and by many C extensions, so I/O-bound threads overlap. `count += 1` is a read, an add and a write, and is not atomic even with the GIL. (Ch. 14)
5.  **c.** The free-threaded build is a separate binary (`python3.15t`), officially supported since 3.14 but not the default. It makes no compound operation atomic, and single-threaded code runs somewhat slower. A non-declaring C extension re-enables the GIL with a `RuntimeWarning`. (Ch. 14)
6.  **a.** `spawn` on Windows and macOS; on Linux the default changed from `fork` to `forkserver` in 3.14. All three need the `if __name__ == "__main__":` guard. (Ch. 14)
7.  **b.** A `TaskGroup` cancels the remaining tasks, waits for them, and raises an `ExceptionGroup` (a `BaseExceptionGroup` if a base exception is involved) with every error that occurred. Handle it with `except*`; a plain `except ValueError` does not match the group. (Ch. 14)
8.  **a.** `asyncio.timeout` schedules a cancellation of the current task. The `await` in progress raises `CancelledError`, and the context manager's exit converts it into `TimeoutError` (`asyncio.TimeoutError` is the same class since 3.11). (Ch. 14)
9.  **c.** `lazy="raise"` (per relationship) or `raiseload("*")` (per query) makes any unplanned load raise an `InvalidRequestError` that names the attribute, so N+1 queries and async lazy loads show up in tests. (Ch. 17)
10. **a.** Each worker can open up to `pool_size + max_overflow` = 15 connections. With 90 connections available, 6 workers use at most 90; 8 workers could open 120. (Ch. 20)
11. **d.** Twelve processes running migrations at startup would race each other (and could each try to apply the same revision), and a failed migration would crash the app. Migrations run once, as a release step, before the new code starts. (Ch. 20)
12. **b.** Idle CPU with high latency means the time goes to waiting. `--mode wall` counts waiting time, and `--async-aware` shows which task awaits what, usually the database or another service; counting queries per request catches N+1 patterns. More workers would add load to whatever is slow. (Ch. 20)
13. **c.**

    ```text
    set 1
    data 2 getattr z
    nondata data {'a': 'inst a'}
    ```

    `a` is a data descriptor, so it beats the instance dictionary for both reading and writing (`c.a = 1` calls `__set__`). `b` is a non-data descriptor, so the instance value wins; after `del c.b` the descriptor is visible again. `__getattr__` runs only for `z`, which nothing else provides. (Ch. 10)
14. **b.**

    ```text
    start
    body
    set_name Model x
    set_name Model y
    init_subclass Model {'table': 'models'}
    decorator Model
    instance
    ```

    The body runs first, then `type.__new__` creates the class, calls `__set_name__` on each descriptor and then `__init_subclass__` with the keywords. The decorator receives the finished class. Creating an instance calls none of these hooks. (Ch. 10)
15. **a.**

    ```text
    done a
    cancelled c
    caught ['b']
    after
    ```

    `a` finishes before `b` fails. The group then cancels `c`, waits for it, and raises an `ExceptionGroup` that holds only the `ValueError`; cancellations are not reported as errors. (Ch. 14)
16. **b.**

    ```text
    caught x
    finished y
    finished q
    ['ValueError', 'str']
    ```

    Without `return_exceptions`, `gather` raises the first exception but does not cancel the other awaitables, so `y` still finishes during the later sleep. With `return_exceptions=True`, exceptions are returned in the result list, in argument order. (Ch. 14)
17. **d.**

    ```text
    swallowed
    result finished
    cleaning up
    timeout
    ```

    `stubborn` swallows the cancellation and returns normally, so the timeout never fires: it only converts a `CancelledError` that leaves the block. `polite` re-raises after cleanup, and the timeout turns that into `TimeoutError`. (Ch. 14)
18. **d.**

    ```text
    task r1
    in handler r2
    main r3
    ```

    A task runs in a copy of the context taken when it is created, so it sees `r1` although `main` changed the variable before the task ran. A `set` inside a task changes only the task's copy, so `main` still sees `r3`. (Ch. 14, Ch. 19)
19. **a.**

    ```text
    MissingGreenlet
    2
    MissingGreenlet
    ```

    `u.posts` is a lazy relationship, and plain attribute access cannot `await` the load. `selectinload` fills it during the awaited query. The default `expire_on_commit=True` expires `u` after the second commit, so even `u.name` needs a reload. (Ch. 17)
20. **b.**

    ```text
    3 42
    99
    TypeError
    True True
    ```

    Implicit special-method calls such as `len()` and `iter()` look the method up on the type, skipping both the instance dictionary and `__getattr__`. Explicit attribute access goes through the normal lookup, so `b.__len__()` finds the instance attribute and `b.__iter__` comes from `__getattr__`. (Ch. 10)
21. `RecursionError`. The descriptor is a data descriptor named `qty`, so `setattr(obj, "qty", value)` inside `__set__` calls `__set__` again, endlessly; `getattr` in `__get__` would recurse the same way. Store the value under a different key: `obj.__dict__[self.name] = value` and in `__get__` look up `obj.__dict__[self.name]` (raising `AttributeError(self.name)` on `KeyError`; the data descriptor still wins the lookup), or use a private name such as `"_" + name`. (Ch. 10)
22. `except BaseException` also catches `asyncio.CancelledError`, which has derived from `BaseException` since 3.8. When the lifespan cancels the worker, the cancellation is logged as a failed job and the loop goes back to `queue.get()`, so the task never ends and awaiting it hangs (as does `asyncio.run`'s own cleanup). Catch `Exception` instead, or re-raise `CancelledError`. For a clean stop, use `queue.shutdown()` and handle `QueueShutDown`. (Ch. 14, Ch. 19)
23. An `AsyncSession` is not safe for concurrent use: the first concurrent operation fails with `InvalidRequestError: This session is provisioning a new connection; concurrent operations are not permitted` (and an `IllegalStateChangeError` follows when the session closes). A session holds one connection and one transaction, so its statements must run one after another. Fixes: await the five queries in sequence on one session (often fast enough, and one consistent snapshot); or give each concurrent query its own session from the `async_sessionmaker` (`async with Session() as s:` inside each coroutine), accepting five connections and five separate snapshots; or compute all counts in one statement with scalar subqueries. (Ch. 14, Ch. 17)
24. Problems: (1) The loop keeps only a weak reference to the task, so it can be garbage-collected before finishing. (2) Nobody awaits the task, so an exception is reported at most as "Task exception was never retrieved" when it is collected, often never. (3) The work lives in one worker's memory: a restart, deploy or crash loses it, and shutdown does not wait for it. Fixes: keep a reference (a set that tasks remove themselves from with `add_done_callback`) and log exceptions in a done-callback; use `BackgroundTasks`, which runs after the response and logs failures; for work that must not be lost, enqueue a job in a persistent job queue with retries, and return a job id the client can poll. (Ch. 14, Ch. 19)
25. Cancellation is a request delivered as an exception at the next `await`. `task.cancel()` increments the task's cancellation count; `asyncio.timeout` and `TaskGroup` remember the count when they cancel, and on exit call `uncancel()` and check whether the `CancelledError` was theirs, converting it into `TimeoutError` or collecting errors. If the coroutine swallows the `CancelledError` and returns normally, there is no exception for them to convert: the timeout silently does not apply, a group's sibling keeps running, and `asyncio.run` or the lifespan waits forever for a task that refuses to stop. Code may catch it to clean up, but must re-raise (or use `finally`). The normal place to catch it without re-raising is the code that requested the cancellation: `task.cancel()` followed by `try: await task except CancelledError: pass`. (Ch. 14)
26. `count += 1` is several bytecodes: load, add, store. On the standard build a thread switch can only happen at certain points, and on 3.15 that interleaving happened rarely enough that the loop never lost an update; on the free-threaded build the threads really run in parallel, so two threads read the same value and one write is lost. The code was never correct; the GIL only hid the race. Protect shared state with a `Lock`, or avoid sharing (per-thread results combined at the end, queues). `sys._is_gil_enabled()` reports whether the GIL is active; a free-threaded interpreter can still have it on through `PYTHON_GIL=1`, `-X gil=1` or a C extension that has not declared support. The build pays off for CPU-bound pure-Python work that parallelises naturally and shares large data, which processes would have to copy; for I/O-bound services and most web backends the standard build remains the default. (Ch. 14)
27. `cProfile` (also `profiling.tracing` in 3.15) is deterministic: it hooks every call and return, so it gives exact call counts but slows Python-heavy code considerably and distorts the timing of small functions; you start the program under it. `tottime` is the time spent in the function itself, `cumtime` includes the functions it called. `profiling.sampling` reads the target's stacks from another process many times per second, so the target runs at nearly full speed, it can `attach` to a running process, and it reports statistical shares instead of call counts. cProfile attributes time to the line where the function is defined; the sampler reports the line that was executing in the samples, so the numbers differ. For a slow production worker, attach the sampling profiler (`python -m profiling.sampling attach PID`), with `--mode wall` (the default) to see waiting, `--mode cpu` to see only computation, and `--async-aware` for an asyncio server. (Ch. 20)
28. A good answer covers: workers per machine bounded by cores (async app: about one per core, so 4), memory (4 × 150 MB is fine in 4 GB) and connections: 2 machines × 4 workers = 8 workers; keeping 10 connections for migrations and admin leaves 90, so `pool_size + max_overflow` ≤ 11 per worker (for example `pool_size=5, max_overflow=5`), or a PgBouncer in front; `uvicorn --workers 4` (or `fastapi run --workers 4`) under systemd, or Gunicorn with `-k uvicorn_worker.UvicornWorker` if you want its process-management settings; migrations in a single release step before the new code starts, which fails the deploy if the migration fails; the rename as expand/contract over several releases: add `description` (nullable), deploy code that writes both and reads `description` with a fallback, backfill in batches, switch reads, stop writing `notes`, then drop `notes` in a later release, so old and new code both work at every step; nginx sending `X-Forwarded-For` and `X-Forwarded-Proto`, with Uvicorn's `--proxy-headers` and `--forwarded-allow-ips` set to nginx's address (not `*`), and the app bound to `127.0.0.1` or a private interface; graceful shutdown with Uvicorn's `--timeout-graceful-shutdown` below the supervisor's kill timeout, nginx draining one machine at a time, and `/health` and `/ready` checks for the load balancer. (Ch. 20)
29. (a) The synchronous SDK blocks the event loop for the whole call, so every request on that worker waits behind it; CPU stays low because the thread is waiting in I/O. `asyncio` debug mode (`PYTHONASYNCIODEBUG=1` or `asyncio.run(..., debug=True)`) logs slow callbacks, and `profiling.sampling` in `--mode wall` shows the time in the SDK's socket calls; fix with the SDK's async client or `asyncio.to_thread` (with a limit). (b) `awaitable_attrs` in a loop is an N+1: 200 sequential round trips per request, each holding a pool connection longer; SQL logging (`echo=True`) or counting queries per request with an event listener shows 201 queries, and `--async-aware` shows tasks waiting in the driver; fix with `selectinload(Order.items)` in the original query. (c) A module-level `AsyncSession` is shared by concurrent requests: it raises `InvalidRequestError` about concurrent operations, mixes transactions between users, and keeps one connection; fix with one session per request from an `async_sessionmaker` through a `yield` dependency. Proof: rerun the same load test and compare p50/p99 and throughput, the queries per request, pool checkout times, and a wall-mode sampling profile before and after. (Ch. 14, Ch. 17, Ch. 20)

