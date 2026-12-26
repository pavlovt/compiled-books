# Answers to Chapter Review Questions

## Chapter 1: The Python Mental Model and a Modern Setup

1.  Python is the language; CPython is its reference implementation, written in C. Version numbers such as 3.15 name CPython releases, and in practice the language version and the CPython version are the same thing.

2.  About five years: roughly two years of bug-fix releases, then security fixes only. Feature releases come out every year in early October.

3.  It parses the source into an abstract syntax tree, compiles the tree to bytecode (code objects), and runs the bytecode in the evaluation loop.

4.  Nothing is printed: the whole file is compiled before any of it runs, so the `SyntaxError` is raised during compilation and the first line never executes.

5.  When the function is called and the line runs. Names are looked up at run time; the compiler only records that the name must be found in the global or built-in scope, so `def` succeeds.

6.  In the function object's `__defaults__` tuple. `0.2` is evaluated once, when the `def` statement runs, not on each call.

7.  Cached bytecode (`.pyc` files named like `greet.cpython-315.pyc`) for modules that were *imported*; the script run directly is not cached. Setting `PYTHONDONTWRITEBYTECODE` stops the cache from being written.

8.  After an instruction has run several times with the same types of values, CPython replaces it with a version specialised for those types, such as integer addition. No code change is needed; it is automatic.

9.  `<class 'builtin_function_or_method'>`. Functions are objects with a type, like any other value: they can be stored in variables, passed around and inspected.

10. Dynamic: names have no type and can be rebound, so `x = 5` then `x = "five"` is fine. Strong: values are not coerced implicitly, so `"1" + 1` raises `TypeError`.

11. `False`. Python's `==` never coerces strings to numbers (or the reverse), so a separate strict operator is unnecessary. Identity is a different operator, `is`.

12. It prevents more than one thread from executing Python bytecode at the same time in a process. I/O-bound work (network, files, waiting) still benefits, because the GIL is released while a thread waits, and so does work done in C extensions that release the GIL.

13. Install and run the free-threaded build, a separate interpreter (`python3.15t`). C extensions must be compiled specifically for the free-threaded ABI and declare that they are safe without the GIL.

14. A wheel is a pre-built distribution, a zip file ready to unpack into `site-packages`, possibly containing compiled code for a specific platform and Python version. Installing one needs no build step and no compiler, so it is faster and far less likely to fail.

15. The distribution name on PyPI and the import name are independent: you `pip install python-dateutil` but `import dateutil`; `pip install pillow` gives `import PIL`.

16. `.git/`, `.gitignore`, `.python-version`, `README.md`, `pyproject.toml` and `src/demo/__init__.py` containing a `main` function. The entry creates an installable `demo` command that calls the `main` function of the `demo` module.

17. Any four of: finds or downloads a Python that matches `.python-version` and `requires-python`; creates `.venv`; resolves dependencies and writes or checks `uv.lock`; installs the dependencies and the project (editable) into `.venv`; then runs the command with that environment.

18. `uv add pytest` adds it to `[project] dependencies`, so it is required by anyone who installs the project. `uv add --dev pytest` adds it to the `dev` list under `[dependency-groups]`, used only for development.

19. `uv sync` makes `.venv` match the lock file exactly, installing what is missing and removing anything that is not in it; `uv add` changes `pyproject.toml` and the lock file first. `uv sync --no-dev` skips the `dev` dependency group.

20. `npm install` → `uv sync`; `npm install -g cowsay` → `uv tool install cowsay`; `npx cowsay hi` → `uvx cowsay hi`.

21. It lets a single-file script declare its Python version and dependencies without a project (PEP 723 inline metadata). Run it with `uv run script.py`, which builds a cached environment from the block.

22. It puts the environment's `bin` (or `Scripts`) folder at the front of `PATH`, so `python`, `pip`, `pytest` and other commands resolve to the environment's copies, and sets `VIRTUAL_ENV`. It changes nothing else, and `deactivate` undoes it.

23. Imports resolve through the running interpreter's `sys.path`; the system interpreter's path does not include the project's `.venv`, however close it is on disk. Use `uv run script.py`, or run the environment's interpreter directly (`.venv/bin/python script.py`, or `.venv\Scripts\python.exe` on Windows), or activate the environment first.

24. It is large, machine-specific and tied to one interpreter version and platform, and it can be rebuilt from `uv.lock` at any time. After upgrading Python, delete `.venv` (and update `.python-version` and `requires-python` if needed) and run `uv sync`.

25. Once. A module's top level runs only on its first import; later imports get the cached module object from `sys.modules`.

26. `"__main__"` when it is run directly; `"greet"` when it is imported.

27. It guarantees that pytest runs under the interpreter you name (and therefore that environment's packages), and it adds the current directory to `sys.path`. It also works when the `pytest` command is not on `PATH`.

28. ruff (linting and formatting) replaces ESLint and Prettier, configured in `[tool.ruff]`; pyright (or mypy) replaces `tsc` as the type checker, configured in `[tool.pyright]` (or `[tool.mypy]`); all in `pyproject.toml`. pytest, the test runner, is configured in `[tool.pytest]`.

29. Mapping equality compares keys and values, not types. `Counter` is a `dict` subclass, and an empty `Counter` has the same (empty) contents as `{}`.

30. `uv run` installs the project into `.venv` in editable mode, so the `wordfreq` package in `src/` is importable from the environment like any installed package.

## Chapter 2: Values, Types and Expressions

1.  `a` is `[1, 2]`: `b = a` binds a second name to the same list, and `append` changes that list in place. `s` is still `"x"`: strings are immutable, so `t += "y"` builds a new string and rebinds only `t`.

2.  `is` compares identity with the single `None` object and cannot be fooled. `==` calls the left operand's `__eq__`, which a class can define so that it returns true (or something other than a bool) when compared with `None`.

3.  It tests identity, not value. CPython happens to cache some small integers and some constants, so the test may pass in one place and fail in another (for example with values computed at run time). Use `==` for numbers.

4.  `42`; `42` (surrounding whitespace is allowed); `ValueError: invalid literal for int() with base 10: '4.5'`; and `-3` (conversion of a float truncates toward zero).

5.  `10 / 5` is true division and returns the float `2.0`. `10 // 5` is floor division and returns the int `2`.

6.  `-7 // 2` is `-4` and `-7 % 2` is `1`: Python rounds toward negative infinity and the remainder takes the sign of the divisor. JavaScript's `Math.trunc(-7 / 2)` is `-3` and `-7 % 2` is `-1`, because it truncates toward zero.

7.  `2`, `4` and `2.67`. `round` rounds exact halves to the even neighbour (banker's rounding), and `2.675` is stored as a binary fraction slightly below 2.675, so it rounds down.

8.  `Decimal(0.1)` converts the float exactly, and the float is already an approximation, `0.1000000000000000055511151231257827021181583404541015625`. `Decimal("0.1")` is exactly one tenth.

9.  `2`. `bool` is a subclass of `int`, with `True == 1` and `False == 0`, so arithmetic on booleans works.

10. For example `None`, `False`, `0`, `0.0`, `""`, `[]`, `{}`, `()`, `set()`, `range(0)`, `b""`.

11. Empty lists and dicts are falsy in Python but truthy in JavaScript, and `NaN` is truthy in Python but falsy in JavaScript.

12. `'default'`, `None`, `[]` and `'b'`. `and` and `or` return the operand that decided the result.

13. `0` is falsy, so `timeout or 30` turns a deliberate `0` into `30`. Write `timeout = 30 if timeout is None else timeout`.

14. `True`. The chain means `3 > 2 and 2 > 1 and 1 == 1`, with each middle operand evaluated once.

15. It raises `TypeError: '<' not supported between instances of 'str' and 'int'`, because ordering comparisons between unrelated types are not defined.

16. `1` and `4`. Python's `len` counts code points; the UTF-8 encoding takes four bytes. JavaScript's `"👍".length` is `2`, because it counts UTF-16 code units and the emoji needs a surrogate pair.

17. `'yth'`, `'nohtyp'` and `''`. Slicing clamps out-of-range bounds; indexing does not, so `"python"[10]` raises `IndexError: string index out of range`.

18. `rstrip` removes any trailing characters from the *set* `{".", "c", "s", "v"}`, not the exact suffix, so `"music.csv".rstrip(".csv")` gives `'musi'`. Use `removesuffix(".csv")`.

19. `"a,,b".split(",")` splits on each comma exactly and keeps the empty field: `['a', '', 'b']`. `"a  b".split()` splits on runs of whitespace, ignores leading and trailing whitespace and never returns empty strings: `['a', 'b']`.

20. `isdigit` accepts characters that `int()` rejects, such as superscript digits (`"³".isdigit()` is `True`), and rejects valid input such as `"-5"` or `" 42"`. Call `int(s)` and handle `ValueError` instead.

21. `str` is the readable form for end users, used by `print` and f-strings; `repr` is the unambiguous form for developers, ideally valid Python that recreates the object. The REPL shows the `repr`.

22. `f"{1234567.891:,.2f}"`, `f"{0.256:.1%}"` and `f"{42:08b}"`.

23. `x * 2 = 20`.

24. A `Template` object holding the literal strings and the interpolated values separately. A renderer can escape or parameterise each value before combining them, while an f-string has already merged untrusted values into the final string.

25. UTF-8 mode is on by default, so `open`, `Path.read_text` and similar functions use UTF-8 instead of the locale encoding when no `encoding` is given. Library code may still run on 3.14 or earlier, where the default is the locale encoding (often `cp1252` on Windows).

26. `-4`. `**` binds more tightly than unary minus, so it is `-(2 ** 2)`.

27. `label = "positive" if n > 0 else "non-positive"`.

28. When the loop finishes without executing `break`. For example:

    ```python
    for n in numbers:
        if n < 0:
            break
    else:
        print("not found")
    ```

29. A bare name in a `case` is a capture pattern: it matches any value and binds it to the name `MAX_SIZE` instead of comparing with the constant. If more cases follow, the code does not compile (`SyntaxError: name capture 'MAX_SIZE' makes remaining patterns unreachable`); as the last case it silently matches everything (and inside a function it binds a local variable, leaving the module constant alone). Use a dotted name (such as an enum member or `config.MAX_SIZE`), a literal, or a guard.

30. `for i in range(10, 0, -3):` gives `10, 7, 4, 1`.

## Chapter 3: Collections

1.  `None`. `list.sort()` sorts in place and returns `None`, so the assignment replaces the sorted list with `None`. Write `nums.sort()` on its own line, or `nums = sorted(nums)`.

2.  O(1): `append` (amortised), `pop()` from the end and `lst[i]`. O(n): `pop(0)` and `insert(0, x)`, which shift every later item, and `x in lst`, which scans the list.

3.  `()` is an empty tuple; `(1)` is the integer `1` in parentheses; `(1,)` is a one-element tuple. The comma makes the tuple.

4.  It prints `TypeError` and then `(1, [2, 3])`. `+=` first calls the list's in-place extend (which succeeds), then tries to store the result back into the tuple (which raises `TypeError: 'tuple' object does not support item assignment`). Because the error is caught, `print(t)` runs and shows the mutated list.

5.  Dict keys must be hashable, and a hash must not change while the object is in the dict. A tuple is immutable and hashable when all its items are; a list can change, so it is unhashable. `(1, [2])` is not usable: hashing it hashes the list inside and raises `TypeError: unhashable type: 'list'`.

6.  `{1: 'c'}`. `1`, `1.0` and `True` are equal and have equal hashes, so they are the same key: the first spelling of the key is kept and the last value wins.

7.  `d.get("k")` returns `None` without changing `d`; `d["k"]` raises `KeyError: 'k'`; `d.setdefault("k", 0)` inserts `"k": 0` and returns `0`.

8.  `{'a': 1, 'b': 3, 'c': 4}`. The right-hand side wins for the shared key `"b"`, the left-hand side's keys keep their order, and new keys from the right are appended.

9.  Yes. `keys()` returns a view, a live object backed by the dict that reflects later insertions and deletions instead of being a copy. Key and item views also support set operations such as `&` and `-`.

10. Deleting keys while iterating over the dict raises `RuntimeError: dictionary changed size during iteration`. Iterate over a snapshot, `for key in list(config):`, or rebuild it: `config = {k: v for k, v in config.items() if v is not None}`.

11. `{}` is an empty dict; `set()` is an empty set. There is no literal for an empty set.

12. Convert `stopwords` to a set once, before the loop: `stopwords = set(stopwords)`. Membership in a list is a linear scan (up to 500 comparisons per test); in a set it is a hash lookup, O(1) on average.

13. `list(dict.fromkeys(items))`. Dict keys are unique and keep insertion order, so the first occurrence of each item survives in its original position. `list(set(items))` loses the order.

14. A `frozendict` cannot be changed (no item assignment, `del`, `pop`, `update` or `setdefault`), and it is hashable, so it can be a dict key or set member; it is also not a subclass of `dict`. `hash(frozendict(a=[1]))` raises `TypeError: unhashable type: 'list'`, which shows that the hash is computed from the values, so all of them must be hashable.

15. The check is `False`, because `frozendict` is not a `dict` subclass, so the function rejects a valid read-only mapping. Check `isinstance(arg, collections.abc.Mapping)` instead (or `MutableMapping` if the function needs to change it).

16. `result = [n * n for n in nums if n > 0]`.

17. `[(0, 'a'), (0, 'b'), (1, 'a'), (1, 'b')]`. The `for` clauses nest left to right, outermost first.

18. `14 0`. The generator expression yields `0, 1, 4, 9` once; the first `sum` exhausts it, so the second `sum` gets no items and returns `0`.

19. `first` is `'h'` and `rest` is `['i']` (a starred name always gets a list). `a, b = [1, 2, 3]` raises `ValueError: too many values to unpack (expected 2, got 3)`.

20. `{'a': 3, 'b': 2}`. Later entries override earlier ones; `"a"` keeps its first position but takes the last value.

21. `[[0, 5], [0, 5]]`. The outer `* 2` repeats a reference to one inner list, so both rows are the same object. Build each row separately: `[[0] * 2 for _ in range(2)]`.

22. `a` is `[1, 2, 3]` and `b` is `[1, 2]`. `a += [2]` extends the shared list in place, so `b` sees it; `a = a + [3]` builds a new list and rebinds only `a`.

23. Any three of `lst.copy()`, `lst[:]`, `list(lst)`, `copy.copy(lst)` and `[*lst]`. You need `copy.deepcopy` when the list contains mutable objects (lists, dicts, instances) that must not be shared with the original.

24. `sorted(people, key=lambda p: (-p[1], p[0]))`. Negating the age reverses its order while the name stays ascending; tuples compare element by element.

25. `['C', 'a', 'b']` (code-point order puts uppercase first) and `['a', 'b', 'C']`.

26. JavaScript's default sort converts items to strings, giving `[1, 10, 9]`. Python compares the numbers themselves, so `sorted([10, 9, 1])` is `[1, 9, 10]`.

27. `[('a', 3)]`, and `0`: a `Counter` returns zero for a missing key instead of raising `KeyError` (and does not insert it).

28. It inserts the key `"missing"` with a new empty list. Use `"missing" in groups` or `groups.get("missing")` to look without creating.

29. Taking from the front of a list (`pop(0)`) is O(n) because every remaining item shifts; `deque.popleft()` and `append` are both O(1).

30. Yes: mapping patterns require only the listed keys and ignore extra ones. No: sequence patterns never match `str`, `bytes` or `bytearray`, so the string `"ab"` does not match `[a, b]`.

## Chapter 4: Functions

1.  Positional-only parameters (before `/`), normal positional-or-keyword parameters, `*args` (or a bare `*`), keyword-only parameters, and `**kwargs`, in that order: `def f(a, /, b, *args, c, **kwargs)`.

2.  The caller can pass either argument by name and in any order, for example `greet(greeting="Hi", name="Ada")`, and Python checks the call: a missing `name`, a third argument or a misspelled keyword is a `TypeError` instead of a silent `undefined` or an ignored value.

3.  It raises `NameError`, because `def` is a statement that creates the function only when it runs and a module runs top to bottom. JavaScript hoists function declarations, so a declared function can be called before the line that declares it.

4.  `None` in both cases.

5.  No: `sorted` builds a new list and the assignment only rebinds the function's local name `items`. With `items.sort()` the function mutates the object the caller passed, so the caller's list is sorted.

6.  `args` is a `tuple`; `kwargs` is a `dict`, a new one on every call.

7.  A parameter without a default cannot follow one with a default, because a call such as `f(5)` would be ambiguous. It is a `SyntaxError` (`parameter without a default follows parameter with a default`), reported when the module is compiled, before any of it runs.

8.  `connect("db")` returns `('db', 5432, 10)`, `connect("db", 1)` returns `('db', 1, 10)`, and `connect(host="db", timeout=5)` returns `('db', 5432, 5)`. `connect("db", 1, 5)` fails with `TypeError: connect() takes from 1 to 2 positional arguments but 3 were given`, because `timeout` is keyword-only.

9.  `print` takes any number of values through `*args`, which swallows every positional argument, so any option that follows can only be passed by keyword.

10. To keep the freedom to rename a parameter whose name means nothing to callers without breaking them, and to let `**kwargs` accept a key with the same name as the parameter (`def f(name, /, **kwargs)` accepts `f("x", name="y")`). It also matches the behaviour of many built-ins such as `len(obj, /)`.

11. `1 3 (5, 7) 9 {'d': 11}`. `1` and `3` fill `a` and `b`, the extra positional arguments go into `args`, `c` is keyword-only, and the unknown keyword `d` goes into `kw`.

12. `point(*[1, 2])` returns `'(1, 2, 0)'`; `point(1, **{"z": 5, "y": 2})` returns `'(1, 2, 5)'`; `point(1, **{"x": 2, "y": 3})` raises `TypeError: point() got multiple values for argument 'x'`, because `1` already filled `x` by position.

13. `[1, 2] [1, 2]`. The default list is created once, when the `def` runs, and both calls append to that same list and return it. Both arguments to `print` are the same object, which holds both items by the time it is printed.

14. Default to `None` and create the list in the body:

    ```python
    def append_to(item, target=None):
        if target is None:
            target = []
        target.append(item)
        return target
    ```

15. `if not target:` would also replace an empty list that the caller passed on purpose, so the caller's list would not receive the item. `is None` tests exactly for "no argument given".

16. Use a private sentinel, because `None` must be a valid default:

    ```python
    _MISSING = object()

    def first(items, default=_MISSING):
        if items:
            return items[0]
        if default is _MISSING:
            raise IndexError("first() of empty list")
        return default
    ```

    `first([5, 6])`, `first([], None)` and `first([], 0)` give `5`, `None` and `0`; `first([])` raises `IndexError`.

17. `datetime.now()` is evaluated once, when the `def` runs, so every call that omits `when` logs the time the module was loaded, not the time of the call. Use `when=None` and write `if when is None: when = datetime.now()` in the body.

18. Local, Enclosing, Global, Built-in. Python searches them in that order: the current function, any enclosing functions, the module's top level, then the `builtins` module.

19. `total += n` assigns to `total`, so `total` is local to `add` throughout, and reading it for the addition raises `UnboundLocalError: cannot access local variable 'total' where it is not associated with a value`. Add `global total` at the top of the function, or better, avoid the global and return the new value or keep the total in an object.

20. Nothing is printed: the call raises `UnboundLocalError: cannot access local variable 'x' where it is not associated with a value`. The assignment `x = "local"` never runs, but its presence makes `x` local to the whole function at compile time, so `print(x)` does not reach the global.

21. You need `global` only to rebind a module-level name (`=`, `+=` and other assignments). Mutating the object the name refers to, as in `CONFIG["debug"] = True` or `ITEMS.append(x)`, only reads the name, so it needs no declaration.

22. Close over a variable and rebind it with `nonlocal`:

    ```python
    def make_accumulator():
        total = 0

        def add(n):
            nonlocal total
            total += n
            return total

        return add
    ```

    With `acc = make_accumulator()`, `acc(5)` returns `5` and then `acc(10)` returns `15`.

23. `i` is `4`: loop variables keep their last value after the loop, because blocks don't create scopes. `j` is not defined (`NameError`), because a comprehension has its own scope.

24. Python deletes the name at the end of the `except` block, so that the exception's traceback, and the frames it references, are not kept alive. Using `err` afterwards raises `NameError`. Assign the exception to another name inside the block if you need it later.

25. It prints `2 2 2`. Each lambda reads the variable `i` when it is called, and by then the loop has left it at `2`. Capture the current value, for example with a default argument, `funcs.append(lambda i=i: i)`, or with `functools.partial` or a factory function. The fixed version prints `0 1 2`.

26. The function's `__name__` is `'<lambda>'`, which is what tracebacks and debuggers show, it has no docstring and cannot carry annotations, and naming it defeats the only advantage of a lambda, being anonymous and inline. Ruff reports it (E731). Write a `def square(x):` whose body is `return x * x`.

27. `parse_hex = partial(int, base=16)`, after `from functools import partial`.

28. (a) is a good candidate: the result depends only on the arguments, and tuples of floats are hashable. (b) is not, unless the file never changes during the program's run: the cache would freeze the first contents it read. (c) cannot be cached as written, because a list is unhashable and the call raises `TypeError: unhashable type: 'list'`; it would have to take a tuple, and summing is too cheap to be worth caching anyway.

29. It returns `'abab'`: annotations are stored but never enforced at run time, and `"ab" * 2` is valid. A type checker such as pyright or mypy reports the call as an error.

30. The default limit is 1,000 frames (`sys.getrecursionlimit()`). CPython does not optimise tail calls, so every recursive call adds a frame even when it is the last thing the function does, and 2,000 levels exceed the limit with `RecursionError: maximum recursion depth exceeded`. Rewrite it as a loop, or raise the limit with `sys.setrecursionlimit` if the depth is bounded and only a little over.

## Chapter 5: Iterators and Generators

1.  `iter(obj)` calls `obj.__iter__()` and returns an iterator; `next(it)` calls `it.__next__()` and returns the next value. An iterator signals that it is finished by raising `StopIteration` from `__next__`.

2.  `iterator = iter(items)`, then `while True:` with `try: x = next(iterator)`, `except StopIteration: break`, and `print(x)` after the `try` statement.

3.  An iterable can produce iterators (`__iter__` returns one); an iterator produces values with `__next__` and returns itself from `__iter__`. A list is iterable but not an iterator (`next(nums)` raises `TypeError: 'list' object is not an iterator`). A generator is both an iterator and an iterable.

4.  `iter(it) is it` is `True`, because an iterator returns itself from `__iter__`. `iter(nums) is nums` is `False`, because each call creates a new `list_iterator`.

5.  A JavaScript iterator's `next()` returns `{ value, done: true }`. A Python iterator's `__next__` returns the bare value and raises `StopIteration` at the end.

6.  `[1, 4, 9] []`. `map` returns a one-shot iterator; the first `list()` exhausts it and the second gets nothing, without an error.

7.  `3 in it` is `True`, and it consumes `1`, `2` and `3` while searching, so `list(it)` is `[4]`.

8.  `range` is a re-iterable sequence: every `iter(range(3))` creates a fresh iterator. A `zip` object is itself an iterator, so it is exhausted after one pass.

9.  `[('a', 1), ('b', 2)]`: `zip` stops at the shortest input and drops `'c'`. With `strict=True` it raises `ValueError: zip() argument 2 is shorter than argument 1` when it reaches the mismatch.

10. `letters, numbers = zip(*pairs)`, which gives `('a', 'b')` and `(1, 2)`.

11. `reversed` needs a sequence with a length and indexing (or a `__reversed__` method); a generator has neither, so it raises `TypeError: 'generator' object is not reversible`. Store the values first: `reversed(list(it))`.

12. `any([])` is `False` (there is no truthy item) and `all([])` is `True` (there is no falsy item, so the condition holds for every item of nothing).

13. `'banana'` and `0`. `max([])` raises `ValueError: max() iterable argument is empty`.

14. `1.0`. Since 3.12 `sum` uses compensated summation for floats; adding the same values with `total += x` in a loop gives `0.9999999999999999`.

15. `C`, then `A`, then `1`. Calling `gen()` runs nothing; the first `next(g)` runs the body up to `yield 1`, printing `A`. `B` is never printed, because nothing asks for a second value.

16. The argument is a generator. `max(values)` consumes it, so `min(values)` receives an empty iterator and raises `ValueError: min() iterable argument is empty`. Fix it with `values = list(values)` at the top of the function, or require a sequence in the type hint.

17. `def chunks_of(text, n):` with `for i in range(0, len(text), n): yield text[i:i + n]`. `list(chunks_of("abcdefg", 3))` is `['abc', 'def', 'g']`. `itertools.batched(text, 3)` does nearly the same for any iterable but yields tuples of characters, so you would join them: `["".join(b) for b in batched("abcdefg", 3)]`.

18. It yields every value of another iterable in turn, and when the iterable is a generator it also forwards `send`, `throw` and `close` and evaluates to the sub-generator's `return` value. The JavaScript equivalent is `yield*`.

19. The list comprehension builds a list of a million values in memory (`sys.getsizeof` reports about 8.4 MB for the pointer array alone); the generator expression holds only its state (216 bytes) and produces values on demand, once. Use the generator to feed a single consumer such as `sum` or a loop; use the list when you need `len`, indexing, printing or several passes.

20. The iterable of the first `for` clause is evaluated immediately; everything else runs lazily. The line `gen = (1 / d for d in [1, 0])` succeeds; the first `next(gen)` returns `1.0` and the second raises `ZeroDivisionError`.

21. When `Counter` starts pulling values, on the `counts = Counter(...)` line. Building `records` only connects the generators; no generator body runs until a value is requested.

22. `a 2`, `b 1`, `a 2` on three lines. `groupby` groups only consecutive equal items, so `a` appears twice.

23. `list(groupby(...))` advances `groupby` to the end before any group is read, and each group shares the underlying iterator, so every group is empty: `[(1, []), (3, [])]` for `data = [3, 1, 3]`. Consume each group inside the loop: `[(k, list(g)) for k, g in groupby(sorted(data))]` gives `[(1, [1]), (3, [3, 3])]`.

24. `list(islice((n * n for n in count(1) if n * n % 2 == 0), 5))` gives `[4, 16, 36, 64, 100]`. `count` is infinite; `islice` stops after five values.

25. `[(1, 4), (4, 9), (9, 16)]` and `[(0, 1), (2, 3), (4,)]`. With `strict=True`, reaching the short final batch raises `ValueError: batched(): incomplete batch`.

26. `math.prod(nums)`, which is also `1` for an empty list. `reduce` on an empty list without an initial value raises `TypeError: reduce() of empty iterable with no initial value`.

27. `log_all` contains `yield`, so calling it only creates a generator object; nothing iterates over it, so the body never runs. Either iterate over the result (`for _ in log_all(...): pass`) or, better, remove the `yield` and make it an ordinary function, since it exists for its side effect.

28. The body of a generator function, including the validation, does not run until the first `next()`, which happens wherever the generator is first consumed. Split the function: an ordinary function validates its arguments eagerly and then returns a generator created by a helper generator function.

29. It primes the generator: runs the body up to the first `yield` so that there is a paused `yield` to receive the sent value. Skipping it and calling `send(10)` on a new generator raises `TypeError: can't send non-None value to a just-started generator`.

30. It raises `GeneratorExit` at the paused `yield`, so the `finally` block runs, and the generator is finished: a later `next()` raises `StopIteration`, and calling `close()` again does nothing.

## Chapter 6: Classes and the Data Model

1.  `Point.__new__(Point, 3, 4)`, which receives the class and creates the object, then `__init__(self, 3, 4)`, which receives that new instance and initialises it. `__init__` must return `None`; `__new__` returns the instance.

2.  Reading `p.norm` through an instance creates a bound method that stores the instance (`f.__self__ is p`), so calling `f()` later still passes `p` as `self`. In JavaScript, `this` is decided by how a function is called, so a detached method loses it.

3.  `2 1 0`. `self.count += 1` reads the class attribute the first time, then stores the result as an instance attribute, so each instance gets its own counter and `Counter.count` stays `0`.

4.  `messages` is a class attribute, so every instance shares one list and a message received by one instance appears in all of them. `append` mutates the shared list without creating an instance attribute. Create the list per instance in `__init__`: `self.messages = []`.

5.  The instance's `__dict__`, then the class, then the base classes in `__mro__` order; the first match wins, and otherwise `AttributeError` is raised (properties and other data descriptors on the class take priority over the instance, as Chapter 10 explains). A plain assignment always stores the value in the instance's `__dict__`.

6.  Methods don't see the class body's names: LEGB lookup skips class scopes, so `size` is looked up as a local, then a global, then a built-in, and fails with `NameError` (which suggests `'self.size'`). Write `self.size`, or the class name, `Grid.size`.

7.  When the object's value must be decided before it exists, typically when subclassing an immutable type such as `float`, `str` or `tuple`, whose value is fixed by the time `__init__` runs. Singletons and instance caches are the other, rarer uses.

8.  `__repr__` is the unambiguous developer view, used by the REPL, debuggers and containers; `__str__` is the readable user view, used by `print`, `str()` and f-strings, and falls back to `__repr__`. `print([obj])` prints the list, and a list formats its items with `repr`, so it uses `__repr__`.

9.  Adding it fails with `TypeError: cannot use 'X' as a set element (unhashable type: 'X')`. Defining `__eq__` sets `__hash__` to `None`, because the inherited identity-based hash would give equal objects different hashes and break sets and dicts.

10. `NotImplemented` lets Python try the other operand's reflected method and, if that also declines, fall back to the default (identity for `==`). Returning `False` decides the answer without giving the other type a chance, and raising an exception breaks things like `x in mixed_list`.

11. `__eq__` and one of `__lt__`, `__le__`, `__gt__` or `__ge__`. It supplies the remaining three ordering methods.

12. All five work. `len(x)` and `x[0]` call the methods directly; `for` and `in` fall back to calling `__getitem__` with 0, 1, 2 and so on until `IndexError`; `bool(x)` uses `__len__` because there is no `__bool__`.

13. Python first calls `int.__mul__(2, v)`, which returns `NotImplemented` because `int` doesn't know `Vector`. It then calls the reflected method of the right operand, `v.__rmul__(2)`. If that also returned `NotImplemented`, the result would be `TypeError`.

14. `sum` starts from `0`, so its first step is `0 + Vector(1, 2)`; `int` declines, and `Vector` has no `__radd__`, so it raises `TypeError: unsupported operand type(s) for +: 'int' and 'Vector'`. Pass a start value: `sum(vectors, Vector(0, 0))`.

15. Nothing: `len(obj)` still uses the class's `__len__`, because special methods are looked up on the type, not on the instance. Only an explicit `obj.__len__()` call sees the instance attribute.

16. The getter returns `self.email`, which calls the getter again, and the setter assigns `self.email`, which calls the setter again; both recurse until `RecursionError`. Store the value under another name:

    ```python
    class User:
        @property
        def email(self):
            return self._email

        @email.setter
        def email(self, value):
            self._email = value.lower()
    ```

17. Name mangling stores it in the instance `__dict__` as `_Client__token`. It is not private: `client._Client__token` reads it. Mangling only prevents accidental clashes with attributes of the same name in subclasses.

18. It prints `BCA ['D', 'B', 'C', 'A', 'object']`. The MRO is `D, B, C, A, object`, so `B.hi`'s `super()` call goes to `C`, not to `A`, and `A.hi` runs once, at the end.

19. The MRO must put every class before its bases and keep the order in which a class lists its bases. `Z(X, Y)` asks for `X` before `Y`, but `Y` is a subclass of `X` and must come before it. No order satisfies both, so the class statement raises `TypeError: Cannot create a consistent method resolution order (MRO) for bases X, Y`.

20. Any three of: mixins hold no state and have no `__init__` (or a cooperative one that passes `**kwargs` on); each adds one narrow capability and is named for it; mixins are listed before the main base class; every overriding method calls `super()` so the chain is cooperative; the hierarchy stays shallow, with composition used instead of inheritance when a class needs another object's behaviour.

21. `__init__`, `__repr__` and `__eq__`. Because it generates `__eq__` without `__hash__`, `__hash__` is set to `None`, as for any class; with `frozen=True`, the dataclass generates a `__hash__` from the fields.

22. The decorator refuses the shared mutable default when the class is created: `ValueError: mutable default <class 'list'> for field items is not allowed: use default_factory`. Write `items: list[str] = field(default_factory=list)`, so each instance gets a new list.

23. `frozen=True` makes field assignment raise `FrozenInstanceError` and generates `__hash__`. `order=True` generates `<`, `<=`, `>` and `>=`, comparing fields as tuples in definition order. `slots=True` generates `__slots__`, so instances have no `__dict__`, use less memory and reject unknown attributes. `kw_only=True` makes every `__init__` parameter keyword-only, which also allows fields without defaults after fields with defaults.

24. `P(x=1, y=0) P(x=1, y=5) True 1`. `replace` returns a new instance and leaves `p` unchanged; `P(1)` equals `p` and, being frozen, has the same hash, so the set holds one element.

25. For example:

    ```python
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class Interval:
        start: float
        end: float

        def __post_init__(self):
            if self.end < self.start:
                raise ValueError("end before start")

        @classmethod
        def parse(cls, text):
            start, end = text.split("-")
            return cls(float(start), float(end))
    ```

    `Interval.parse("1.5-3")` gives `Interval(start=1.5, end=3.0)`, and `Interval.parse("3-1")` raises `ValueError`. Because `parse` calls `cls(...)`, the validation in `__post_init__` also runs for parsed values, and a subclass's `parse` returns the subclass.

26. (a) `StrEnum`: the members are strings, so they are stored and compared as text without conversion. (b) `Flag` (or `IntFlag` if the values must also be integers): members combine with `|` and are tested with `in`. (c) A plain `Enum`: the values are internal, and members should never compare equal to raw strings or numbers by accident.

27. `Color(2)` looks up by value and gives `<Color.GREEN: 2>`; `Color["RED"]` looks up by name and gives `<Color.RED: 1>`; `Color.RED == 1` is `False`, because a plain `Enum` member is not equal to its value (an `IntEnum` member would be).

28. An ABC when you own the class hierarchy, want to share implementation through concrete methods, and want an incomplete subclass to fail when it is instantiated. A `Protocol` when you only need to describe the methods a function uses, especially for classes you don't control or that shouldn't have to inherit from anything; type checkers verify it structurally, and `runtime_checkable` adds a basic `isinstance` check.

## Chapter 7: Errors and Context Managers

1.  Only `BaseException` subclasses, or instances of them (`raise ValueError` creates the instance for you). `raise "oops"` fails with `TypeError: exceptions must derive from BaseException`.

2.  `BaseException` is the root of all exceptions; `Exception` is its subclass that covers the errors a program is expected to handle. `SystemExit`, `KeyboardInterrupt` and `GeneratorExit` derive directly from `BaseException`, so `except Exception` does not catch them.

3.  `except FileNotFoundError` handles only a missing file. `except OSError` handles every operating-system failure, including `PermissionError`, because all of them are subclasses of `OSError`.

4.  The bottom: the outermost call is at the top, the frame that raised is last, and the exception line follows it. The `~` and `^` markers show which part of the line was executing, such as the operator and the operands of a failing `+`.

5.  It prints `finally` and then `try`. The return value is computed first, `finally` runs before the function actually returns, and `print(f())` then prints the returned value.

6.  It runs only when the `try` body finished without an exception. Code placed there is not covered by the `except` clauses, so an error in it is not mistaken for the error you were guarding against, and the `try` body stays limited to the risky operation.

7.  It prints `lookup` only. Clauses are tried in order and the first match wins; `KeyError` is a `LookupError`, so the second clause is unreachable.

8.  `except (ValueError, TypeError):` and, since 3.14, `except ValueError, TypeError:`. The second is a `SyntaxError` on 3.13. The comma form cannot be combined with `as`: `except ValueError, TypeError as e:` is a `SyntaxError` on 3.15 as well, so the tuple needs parentheses.

9.  It raises `NameError: name 'err' is not defined`. Python deletes the `as` name when the `except` block ends, to avoid a reference cycle through the traceback and frame. To keep the exception, assign it to another name inside the block.

10. Because it catches `KeyboardInterrupt` and `SystemExit` too, so Ctrl+C and `sys.exit()` are swallowed. `except Exception` is the broadest handler that is usually right, because it lets those through.

11. It returns `"done"` and the `ZeroDivisionError` is discarded. Python 3.14 and 3.15 emit `SyntaxWarning: 'return' in a 'finally' block` at compile time; 3.13 says nothing.

12. For example:

    ```python
    class AppError(Exception):
        pass

    class InvalidAge(AppError, ValueError):
        def __init__(self, value):
            super().__init__(f"invalid age: {value!r}")
            self.value = value
    ```

13. `raise A from B` sets `A.__cause__ = B` and the traceback says B was the direct cause. If A is raised while B is being handled and there is no `from`, Python sets `A.__context__ = B` and the traceback says "during handling of the above exception". `raise A from None` still sets `__context__`, but sets `__suppress_context__` to `True`, so the traceback hides it.

14. It prints `KeyError True`. `from e` sets `__cause__`, and setting a cause also sets `__suppress_context__` to `True`.

15. Every `except*` clause that matches runs, and each receives a new group with only the members of its types; an `except` runs once, for the first matching clause. The members that no clause handles are raised again as a group when the `try` statement ends.

16. `asyncio.TaskGroup` (Chapter 14), which raises an `ExceptionGroup` when tasks fail. The nearest JavaScript equivalent is `AggregateError`, as used by `Promise.any`.

17. The exception type, value and traceback, or three `None`s when the block finished normally. If `__exit__` returns a true value, the exception is suppressed and execution continues after the `with` statement; `None` or `False` lets it propagate.

18. It prints `in`, `in`, `42`, `out`, `out`. Both managers are entered left to right, `x` is the value returned by the first `__enter__`, and they are exited in reverse order. The second `__exit__` returns `None`, so nothing is suppressed.

19. If the body raises, the exception is thrown into the generator at the `yield`, and `lock.release()` never runs. The fix is `try:` / `yield` / `finally: lock.release()`.

20. `from contextlib import suppress`, then `with suppress(FileNotFoundError): os.remove(path)`.

21. When the number of managers or cleanups is not known in advance (opening every file in a list), when managers are conditional, or when you want to register cleanup callbacks as you go. On exit it unwinds in reverse order of registration: last in, first out.

22. Another process can delete the file between the `exists` check and the `open`, so the check proves nothing and `open` can still raise. The EAFP version is `try: f = open(p)` with `except FileNotFoundError:` handling the missing file.

23. `isdigit` and `int` accept different strings. `"-5".isdigit()` is `False` although `int("-5")` works, and `"²".isdigit()` is `True` although `int("²")` raises `ValueError`. Use `try: int(s)` and handle `ValueError`.

24. Call `warnings.warn("...", DeprecationWarning, stacklevel=2)` so the warning points at the caller's line. A test suite or CI run can turn warnings into exceptions with `python -W error` or `warnings.simplefilter("error")`.

25. `assert` statements are removed when Python runs with `-O` (or `PYTHONOPTIMIZE`), so the authorisation check would silently disappear. Use an `if` that raises, such as `if not user.is_admin: raise PermissionError(...)`.

## Chapter 8: Modules, Packages and Project Layout

1.  It finds the module's file, creates a module object and stores it in `sys.modules` under the module's name, then executes the module's code with the module's `__dict__` as its global namespace.

2.  Once. Every import first checks `sys.modules`; when the name is there, it returns the cached module object without running its code again.

3.  `a.LEVEL` is still `"info"`, because `from config import LEVEL` copied the reference that existed at import time into `a`'s namespace. `config.LEVEL` is `"debug"`, because the function rebound the module's global.

4.  An ES named import is a live binding, so the importer would see `"debug"`. Python's `from ... import` is a one-time copy of the reference.

5.  `shop`, the top-level package. Call it as `shop.billing.tax.with_tax(...)`, or use `from shop.billing.tax import with_tax` or `import shop.billing.tax as tax` to get a shorter name.

6.  It lists the names that `from module import *` binds. Even without `import *`, type checkers, linters and documentation tools read it as the module's declared public API.

7.  It imports a module whose name is only known at run time as a string, as plugin systems and frameworks do. `reload` re-executes the module's code into the same module object, but objects created from the old code (instances, names bound with `from ... import`, functions held by other modules) keep referring to the old definitions, so the program ends up with a mix of old and new code.

8.  The directory containing the script, `tools/`, for `python tools/report.py`; the current working directory for `python -m tools.report`.

9.  `smtplib` imports the standard library's `email` package, but the project directory comes first on `sys.path`, so it finds the local `email.py` instead, which lacks what `smtplib` needs. Python 3.13+ adds a hint suggesting that you rename the local file because it shadows the standard-library module of the same name.

10. It writes a `.pth` file into the environment's `site-packages` whose line adds the project's `src` directory to `sys.path`, so `import shop` finds the working copy.

11. A `__path__` attribute, the list of directories searched for its submodules. Importing a package executes its `__init__.py` (if there is one), and the resulting module object is the package.

12. Everything it imports and does runs for every user of the package, even one that imports only a single submodule, so heavy imports in `__init__.py` slow down every program that touches the package.

13. A submodule is only set as an attribute of its package once it has been imported, and nothing imported `shop.reports`. Import it explicitly: `import shop.reports` (or `from shop import reports`).

14. A directory without `__init__.py`, whose `__path__` can combine same-named directories from several `sys.path` entries and whose `__file__` is `None`. It lets separately installed distributions share one package name. Your own packages should have `__init__.py` because an accidental namespace package hides mistakes and some tools don't discover them.

15. Import `with_tax` from the `tax` module of the `billing` package that is a sibling of the current package (one level up from it). It is resolved against the importing module's `__package__`, not against its file location.

16. Run by path, the file is the module `__main__` with no parent package, so a relative import has nothing to be relative to. Run it as a module, `python -m shop.billing.invoice`, or better, through an entry point or `__main__.py`.

17. A `__main__.py` module, which `python -m shop` runs as `__main__`.

18. Module A starts running, is registered in `sys.modules`, and at its first line imports B. B starts running and asks for `Name` from A. A is found in `sys.modules`, but it has only run up to its import of B, so `Name` is not defined yet, and the `from` import raises `ImportError`.

19. Move the shared code into a third module so the cycle disappears; import the module instead of a name (`import other`, then `other.Name` inside functions); import inside the function that needs the name. For annotations only, use `if TYPE_CHECKING:`.

20. `import customers` only needs the module object, which already exists in `sys.modules` (partially initialised). The `Customer` attribute is looked up later, when a function runs and the module has finished loading. `from customers import Customer` needs the attribute immediately.

21. Put the import under `if TYPE_CHECKING:` (with `TYPE_CHECKING` from `typing`). Type checkers treat the condition as true, so they see the import, but at run time it is `False` and the import never runs. Annotations are evaluated lazily, so using the name in one does not trigger a `NameError`.

22. One line per imported module with its own import time and the cumulative time including its imports, in microseconds. It shows which imports make a program slow to start.

23. It binds the name `json` to a lazy placeholder without loading the module. The module is loaded (and the name replaced with the real module) the first time the name is used.

24. Inside functions, inside `try` blocks, and in the `from ... import *` form; it is only allowed at module top level. Inside `try`/`except ImportError` it would be pointless, because the import error is raised at first use, outside the `try`, so the handler could never catch it.

25. List the module names in `__lazy_modules__` and use plain `import` statements. Python 3.15 treats those imports as lazy; 3.14 ignores the variable and imports eagerly.

26. With the `src/` layout, the package directory is not on `sys.path` by itself, so tests can only import the package through the installed (editable) copy and test what users will get. With a flat layout, tests run from the project root import the working directory directly and can pass even when the packaging is broken.

27. `dependencies` are required to use the package; optional dependencies (extras) are features users opt into with `pkg[extra]`; dependency groups are development-only tools such as test runners and linters. Dependencies and extras are published in the package metadata; dependency groups are not.

28. `>=0.29.0` and `==0.29.*`: any 0.29.x release from 0.29.0. An environment can hold only one version of each distribution, so a library's upper bounds can make it impossible to satisfy the requirements of every package in an application.

29. Distribution `shop`, version `0.1.0`, Python tag `py3` (any Python 3), ABI tag `none` (no compiled ABI requirement), platform tag `any`. `[project.scripts]` becomes the `[console_scripts]` section of `entry_points.txt` in the `.dist-info` folder.

30. `importlib.metadata.version("shop")` reads the version from the installed distribution's metadata.

## Chapter 9: Type Hints in Depth

1.  `'abab'`. Annotations are stored on the function but never checked by the interpreter, and `"ab" * 2` is valid Python. Only a type checker such as pyright reports the bad argument.

2.  `NameError: name 'count' is not defined`. An annotation without a value declares the type for the checker (and records it in the module's annotations) but creates no variable.

3.  Annotations became lazily evaluated (PEP 649 and PEP 749): they are compiled into a hidden function and evaluated the first time something reads them, not when the `def` or `class` runs. Forward references, such as a class naming itself or a type defined later in the file, no longer need quotes.

4.  They are the formats `annotationlib.get_annotations` can return. `VALUE` evaluates the annotations to real objects, `FORWARDREF` returns real objects where possible and `ForwardRef` placeholders for undefined names, and `STRING` returns the source text. Only `VALUE`, the default, raises `NameError` for an undefined name.

5.  It makes every annotation in the module a string (PEP 563), so forward references work and nothing is evaluated. It still works in 3.15, but new code targeting 3.14 or later doesn't need it: lazy evaluation solves forward references and libraries get real objects.

6.  They let you import names used only in annotations without importing the module at run time, which avoids circular imports and import cost. `TYPE_CHECKING` is `False` at run time; checkers treat it as `True`. With lazy annotations, such names need no quotes.

7.  `off`, `basic`, `standard` (the default) and `strict`. Strict mode adds, among others, errors for missing parameter annotations and for unknown types (the implicit `Any` of unannotated code), unnecessary casts, uppercase constants that are reassigned and non-exhaustive `match` statements.

8.  `Any` turns checking off: every operation is allowed and gives `Any`. `object` accepts every value but allows only what all objects support, so you must narrow it before using it. In TypeScript they are `any` and `unknown`.

9.  `isinstance([1], list[int])` raises `TypeError: isinstance() argument 2 cannot be a parameterized generic`. `isinstance(3, int | str)` returns `True`; a union of plain classes is accepted.

10. `list` is invariant: the function could append a `float` to a list the caller expects to contain only `int`. Declare the parameter as `Sequence[float]` (or `Iterable[float]`), which is read-only and covariant.

11. `Iterable[...]` for a parameter that is only looped over, `Sequence[...]` for one that is indexed or measured with `len`, and `Mapping[...]` for one whose keys are only read. All come from `collections.abc`.

12. Yes. pyright infers the declared type of `m` as `str` but narrows it to `Literal['w']` at the assignment, and that narrowed type is accepted. In TypeScript, `let m = "w"` widens to `string`, and the call fails; it works with `const`.

13. At run time it rebinds `TIMEOUT` to 60 without complaint. pyright reports `"TIMEOUT" is declared as Final and cannot be reassigned`, and in strict mode also that the uppercase name is a constant that cannot be redefined.

14. For a function that never returns normally because it always raises or exits, such as a `fail()` helper. `None` means the function returns, with the value `None`; `Never` means no value is ever returned, so the checker treats code after the call as unreachable.

15. `Self` is the type of the object the method is called on, so `UserQuery().where(...)` is typed `UserQuery`. With `-> Query`, a subclass would lose its own type after the first chained call.

16. For example:

    ```python
    from typing import NotRequired, ReadOnly, TypedDict

    class User(TypedDict):
        id: ReadOnly[int]
        email: str
        nickname: NotRequired[str]
    ```

17. `m["rating"]` is rejected (`"rating" is not a required key in "Movie"`). `m.get("rating")` is accepted and typed `float | None`. Inside `if "rating" in m:`, `m["rating"]` is accepted and typed `float`.

18. It raises `TypeError: TypedDict does not support instance and class checks`. `type(m)` is `dict`: a `TypedDict` exists only for the checker, and its instances are plain dictionaries.

19. `closed=True` says the dictionary has no keys beyond those declared, so a wider `TypedDict` can no longer be passed for it. `extra_items=str` allows any other keys, provided their values are `str`. Both are new in 3.15 (PEP 728).

20. `isinstance` with a `runtime_checkable` protocol only checks that an attribute named `close` exists; it never checks that it is a method with the right signature. An object whose `close` is the integer `42` passes the check and then fails when called. Don't treat the check as proof of the protocol; check `callable(obj.close)` too, or rely on the static checker.

21. It returns its argument unchanged: `UserId(42)` is the `int` 42. There is no run-time cost and no wrapper object. The checker treats `UserId` as a distinct subtype of `int`, so a plain `int` or an `OrderId` can't be passed where a `UserId` is expected.

22. `def first[T](xs: Sequence[T]) -> T: return xs[0]`, and `type Pair[T] = tuple[T, T]`.

23. `[T: (int, str)]` is a constraint: `T` must be exactly `int` or exactly `str`, the same for every argument, so `f(1, "x")` is rejected. `[T: int | str]` is a bound: `T` can be any subtype of `int | str`, including the union itself, so `f(1, "x")` is accepted with `T` solved as `int | str`.

24. `Result` has two type parameters, and the second defaults to `str` (a TypeVar default, new in 3.13). `Result[int]` means `Result[int, str]`.

25. `Callable[..., R]` accepts any arguments, so the decorated function's parameter names and types are forgotten and every call to it goes unchecked. A `ParamSpec` (`[**P, R]` with `Callable[P, R]` and `*args: P.args, **kwargs: P.kwargs`) carries the whole parameter list through, so the wrapper has the original signature.

26. Only the final, undecorated implementation. The `@overload` signatures exist for the checker; at run time each definition replaces the previous one, and the implementation must handle every case itself.

27. `TypeGuard` narrows only in the `True` branch. After the `if`, `v` is still `int | str`, so pyright reports `Operator "+" not supported for types "int | str" and "Literal[1]"`. Annotate `is_str` with `TypeIs[str]` instead, which narrows `v` to `int` in the other branch.

28. Its parameter has type `Never`. If every case was handled, the variable has been narrowed to `Never` by the time it reaches the call, and the call type-checks; if a case was missed, the leftover type (such as `Literal['merged']`) can't be assigned to `Never`, and the checker reports it. If it runs, it raises `AssertionError: Expected code to be unreachable, but got: ...`.

29. pyright ignores the code in brackets of `# type: ignore[...]` and suppresses every error on the line. `# pyright: ignore[reportAssignmentType]` suppresses only that rule, so a different error on the same line is still reported (and with `reportUnnecessaryTypeIgnoreComment` enabled, a stale rule name is reported too).

30. No. `json.loads` returns `Any`, which the checker accepts as a `Movie` without any check, so wrong data flows through unnoticed. Validate at the boundary, for example with a Pydantic model (`Movie.model_validate(data)`), or with hand-written checks.

## Chapter 10: Decorators, Descriptors and Metaprogramming

1.  `def f(): ...` followed by `f = log(f)`. `log` runs once, when the `def` statement executes (at import time for a module), not on each call to `f`.

2.  It prints `deco a`, then `defined`, and nothing else. The decorator runs once at definition time and returns `a` unchanged, so the two calls print nothing.

3.  `'wrapper'` (or whatever the inner function is called) and `None`. Tracebacks, logs, `help()`, debuggers and frameworks that generate documentation or routes from function names then all see the wrapper instead of the real function.

4.  It copies `__module__`, `__name__`, `__qualname__`, `__doc__`, `__annotate__` and `__type_params__` from the wrapped function; merges the wrapped function's `__dict__` into the wrapper's; and sets `wrapper.__wrapped__` to the original, which `inspect.signature` and `inspect.unwrap` follow.

5.  For example:

    ```python
    import functools

    def log_calls(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            print(f"{fn.__name__} {args} {kwargs}")
            return fn(*args, **kwargs)
        return wrapper
    ```

6.  The outer function (`retry`) receives the decorator's arguments and returns the decorator. The middle function (`decorator`) receives the function being decorated and returns the wrapper. The inner function (`wrapper`) receives each call's arguments and does the work, using the outer arguments from the closure.

7.  Not at definition time: `@retry` calls `retry(fetch)`, which returns `decorator` with `times` bound to the function. The error appears at the first call, `fetch()`, which calls `decorator()` without its argument: `TypeError: retry.<locals>.decorator() missing 1 required positional argument: 'fn'`.

8.  It is `f = a(b(f))`: `b` is applied first, then `a`. When `f()` is called, `a`'s wrapper runs first (outermost) and calls `b`'s wrapper, which calls the original `f`.

9.  So that the name still refers to the real function: it can be called directly in tests, decorated further, and inspected, and the registry and the module hold the same object. The decorator's job is the side effect of registering, not changing behaviour.

10. Shared. The decorator runs once, on the function in the class body, so there is one wrapper with one `calls` attribute for the whole class; every instance calls the same wrapper.

11. Reading the attribute through an instance returns the decorator object itself, because only objects with `__get__` (descriptors) are bound, and functions are descriptors while the decorator instance is not. The instance is therefore never passed as `self`. Fix it by giving the decorator class a `__get__` that returns `types.MethodType(self, obj)` when `obj` is not `None`, or write the decorator as a function.

12. The class it received, usually modified in place. A wrapper object or a new class would break `isinstance` checks, subclassing, pickling, class attributes and the class's identity in other code.

13. `__get__(self, obj, objtype)`, `__set__(self, obj, value)` and `__delete__(self, obj)`. Read through an instance, `__get__` receives the instance and its class; read through the class, it receives `None` and the class.

14. While the class is being created, after its body has run: `type` calls `__set_name__(owner, name)` on each class attribute that defines it, passing the new class and the attribute name it was assigned to.

15. The value is stored on the descriptor (`self.value`), and one descriptor object is shared by every instance of the owning class, so all instances share one value. Store it on the instance instead, with `obj.__dict__[self.name] = value` in `__set__` and, in `__get__`, return `self` when `obj is None` and look up `obj.__dict__[self.name]` (converting `KeyError` to `AttributeError(self.name)` so unset reads follow the normal attribute protocol).

16. A data descriptor defines `__set__` or `__delete__`; a non-data descriptor defines only `__get__`. Lookup of `obj.name`: find `name` on the type's MRO; if it is a data descriptor, call its `__get__`; else if `name` is in `obj.__dict__`, return that; else if the class attribute is a non-data descriptor, call its `__get__`, or return a plain class attribute as it is; else call `__getattr__` if defined, or raise `AttributeError`.

17. Functions are non-data descriptors, so a value in the instance `__dict__` wins over them. `property` is a data descriptor (it always defines `__set__`), so it wins over the instance `__dict__`, and an assignment goes to its setter or raises instead of creating an instance attribute.

18. The first returns a bound method of `p` (with `__self__` being `p` and `__func__` the function); the second returns the plain function itself.

19. On first access its `__get__` computes the value and stores it in the instance `__dict__` under the attribute's name. Because `cached_property` is a non-data descriptor, the instance value takes priority on every later read. `del obj.attr` removes the stored value, so the next read computes it again.

20. `<member 'x' of 'Pixel' objects>`: a `member_descriptor`, a data descriptor that reads and writes a fixed slot inside the instance instead of a `__dict__` entry.

21. `__getattr__` is called only when normal lookup fails; `__getattribute__` is called for every attribute read and performs the normal lookup. Implement `__getattr__`; `__getattribute__` is rarely needed and easily causes infinite recursion.

22. Everything that expects `AttributeError` for a missing attribute: `hasattr` raises instead of returning `False`, `getattr(obj, name, default)` raises instead of returning the default, and protocols such as `copy` and `pickle`, which probe for optional methods, fail.

23. For example:

    ```python
    import warnings

    NEW_NAME = 42

    def __getattr__(name):
        if name == "OLD_NAME":
            warnings.warn("OLD_NAME: use NEW_NAME",
                          DeprecationWarning, stacklevel=2)
            return NEW_NAME
        raise AttributeError(
            f"module {__name__!r} has no attribute {name!r}")
    ```

24. For example:

    ```python
    class Command:
        registry = {}

        def __init_subclass__(cls, /, name, **kwargs):
            super().__init_subclass__(**kwargs)
            Command.registry[name] = cls

    class Deploy(Command, name="deploy"):
        pass
    ```

    `Command.registry` is then `{'deploy': Deploy}`.

25. A new class named `Point` with no explicit bases (so it inherits from `object`) and a class attribute `x = 0`, the same as `class Point: x = 0`. Ordinary classes are created by the metaclass `type`.

26. `len(Color)` and `list(Color)` look up `__len__` and `__iter__` on the type of `Color`, which is its metaclass `enum.EnumType`. `EnumType` defines those methods (and `__getitem__` and `__call__`), so they apply to the enum class object itself.

27. `__init_subclass__`, to register or validate every subclass; `__set_name__` on a descriptor, to let an attribute know its name and owner; a class decorator, to add or change methods on one class. Properties, descriptors and `__getattr__` customise attribute access without one.

28. With `inspect.signature(fn)`, which lists each parameter's name, kind, default and annotation (following `__wrapped__` through decorators), and `signature.bind(*args, **kwargs)`, which matches the arguments to the parameters as a call would and raises `TypeError` if they don't fit.

## Chapter 11: Files and Data Formats

1.  `.name` is `'archive.tar.gz'`, `.stem` is `'archive.tar'`, `.suffix` is `'.gz'`, `.suffixes` is `['.tar', '.gz']` and `.parent` is `Path('data')`.

2.  It is `/etc/app` (`\etc\app` on Windows). Joining with an absolute path discards everything before it. If the second operand is a user-supplied name, the user can escape the base folder with an absolute path (or with `..`), so resolve the result and check that it is inside the base, for example with `is_relative_to`.

3.  `Path.mkdir(parents=True, exist_ok=True)` and `Path.unlink(missing_ok=True)`.

4.  Both rename a file on the same file system. `replace` overwrites an existing target on every platform; `rename` raises `FileExistsError` on Windows if the target exists. Use `replace` to overwrite.

5.  `copy`, `copy_into`, `move` and `move_into`, added in 3.14 (they also handle whole folders). `copy` takes the full destination path; `copy_into` takes a destination folder and keeps the source name.

6.  Text mode translates `\n` to the platform's line separator, which is `\r\n` on Windows. Pass `newline="\n"` (to `write_text` or `open`) to write `\n` unchanged, or open in binary mode.

7.  `"r"` reads and requires the file to exist; `"w"` truncates it (and creates it if missing); `"a"` appends to the end (and creates it if missing); `"x"` fails with `FileExistsError`.

8.  It raises `UnicodeDecodeError` (`errors="strict"`). Alternatives: `errors="replace"` (substitutes U+FFFD) and `errors="ignore"` (drops the bytes), or open in binary mode and decode yourself.

9.  Before 3.15 the default was the system locale encoding (often `cp1252` on Windows), so the same code read files differently on different machines. A library may run on older Python versions, and being explicit makes it independent of the default.

10. `False`. `f.write("x")` only put the data into the file's buffer; it was not flushed to the file yet, so the second `open` reads an empty file. Closing the file (leaving the `with` block) or calling `f.flush()` writes it.

11. The csv writer emits `\r\n` itself and the reader handles newlines inside quoted fields itself, so the file object must not translate them again. Without `newline=""`, Windows turns each `\r\n` into `\r\r\n` on write and changes the newlines inside quoted fields, so the data read back differs from what was written.

12. A `str`, `"7"`. `csv` never converts types; convert after reading (for example `int(row["id"])` or `Decimal(row["amount"])`), ideally in one function that also reports bad rows.

13. It raises `TypeError: Object of type date is not JSON serializable`. For example:

    ```python
    def encode(o):
        if isinstance(o, (date, datetime)):
            return o.isoformat()
        if isinstance(o, Decimal):
            return str(o)
        raise TypeError(type(o).__name__)

    json.dumps(obj, default=encode)
    ```

14. `json.JSONDecodeError` (a subclass of `ValueError`), because JSON requires double quotes. Its attributes `msg`, `lineno`, `colno` and `pos` locate the problem.

15. `with open("pyproject.toml", "rb") as f: cfg = tomllib.load(f)`. Binary mode lets `tomllib` decode UTF-8 itself, as the TOML specification requires, instead of trusting a text-mode encoding. `tomllib` only reads; to write, use a third-party package such as `tomli-w` (or `tomlkit` to keep comments and layout).

16. `{'country': False}`. PyYAML follows YAML 1.1, where `NO`, `no`, `off`, `yes` and `on` are booleans. Quote strings that could be misread, or use TOML or JSON for configuration. (And call only `safe_load`.)

17. Unpickling can call any function with any arguments (through `__reduce__`), so loading untrusted data runs the attacker's code. `pickle` is acceptable only for data your own trusted process wrote and that nobody else can modify, such as a local cache. Use JSON or a schema-based format between systems.

18. On Windows a file that is open and set to delete on close cannot be opened a second time. Use `NamedTemporaryFile(..., delete_on_close=False)`, close the file object, open `f.name`, and let the end of the `with` block delete it.

19. Take a snapshot `{path: st_mtime_ns}` of the folder, sleep, take another, and compare: new keys are added files, keys with a different value are changed files, missing keys are deleted files. `st_mtime_ns` is an integer, so comparisons are exact; the float `st_mtime` can lose precision. Use `watchfiles` for large trees or when you need instant reactions, because it uses the operating system's notifications instead of scanning.

20. A naive `datetime` has no `tzinfo`; an aware one has a time zone or offset and names an exact instant. `<` and `-` raise `TypeError` when you mix them; `==` returns `False` (never equal).

21. `replace(tzinfo=zone)` attaches the zone to the same clock values (it relabels the time). `astimezone(zone)` converts an aware time to the same instant displayed in another zone.

22. Windows has no system IANA time zone database, and Python does not bundle one. Install the `tzdata` package (`uv add tzdata`, or `tzdata; sys_platform == 'win32'`).

23. 23 hours: the clocks move forward, so 12:00 to 12:00 is 23 real hours. Adding `timedelta(days=1)` to the zoned value gives "same local time tomorrow" (wall-clock arithmetic). Converting to UTC, adding `timedelta(hours=24)` and converting back gives "exactly 24 hours later", which is 13:00 local time.

24. An aware `datetime` for 10:00 UTC (`tzinfo=datetime.timezone.utc`). Since 3.11 `fromisoformat` accepts most ISO 8601 forms, including the `Z` suffix; before that it accepted only the format `isoformat` writes. `utcnow()` returns a naive datetime that claims to be UTC; it has been deprecated since 3.12. Use `datetime.now(UTC)`.

25. It prints `[('1', 'px'), ('2', 'px')]` and then `['1']`. With two groups, `findall` returns tuples of the groups. The second pattern has no groups, so it returns the whole match, and the lookahead `(?=px)` matches `1` (followed by `px`) but not the `2`. To get `['1', '2']` make the second group non-capturing: `r"(\d)(?:px)"`.

26. `re.match` matches only at the start of the string; `re.search` finds the first match anywhere; `re.fullmatch` requires the whole string to match. Use `fullmatch` for validation. Python 3.15 adds `re.prefixmatch` (and `Pattern.prefixmatch`) as a clearer name for `match`, which is now soft-deprecated but will not be removed.

## Chapter 12: Command-Line Tools

1.  `['tool.py', '-n', '3', 'a b']`: the script name, then each argument as the shell split it, all strings, with the quotes removed. Node's `process.argv` starts with the path of `node` and then the script, so the arguments start at index 2 (`process.argv.slice(2)`); in Python they start at `sys.argv[1:]`.

2.  0, 4, 1 (after printing `failed` to stderr) and 1 (after printing the traceback).

3.  `sys.exit()` does not stop the interpreter; it raises `SystemExit`, and like any exception it unwinds the stack, running `finally` blocks and `__exit__` methods on the way. `SystemExit` derives from `BaseException`, not `Exception`, so `except Exception:` lets it pass.

4.  So that the logic can be called from tests (and other code) without ending the process: a test calls `main([...])` and checks the returned code. The script's `if __name__ == "__main__":` block turns the code into the exit status with `raise SystemExit(main())`.

5.  The progress messages end up in `result.txt` mixed with the results, and the user sees nothing on the screen. Write messages to stderr (`print(msg, file=sys.stderr)` or, better, through `logging`), and only results to stdout.

6.  Whether the stream is connected to an interactive terminal rather than a pipe or a file. Uses: a filter that reads stdin can print a usage message instead of waiting for typing when nothing is piped in; a tool can use colours, tables and progress bars only when `sys.stdout.isatty()` is true, and plain parseable output otherwise; a tool can refuse to prompt when stdin is not a terminal.

7.  When stdout is a pipe it is block-buffered, so lines are written only when the buffer fills or the program ends. Fixes: `print(..., flush=True)`, running with `python -u` or `PYTHONUNBUFFERED=1`, or `sys.stdout.reconfigure(line_buffering=True)`.

8.  `parser.add_argument("--dry-run", action="store_true")`; the value is `args.dry_run` (dashes become underscores).

9.  `"?"`: zero or one value (the argument is optional); `"*"`: any number of values, collected in a list (possibly empty); `"+"`: one or more values, an error if there are none.

10. `int("ten")` raises `ValueError`, so `argparse` prints the usage line and *argument ...: invalid int value: 'ten'* to stderr and exits with code 2.

11. Each subparser stores its own handler function in the namespace, so after parsing, `main` calls `args.func(args)` instead of comparing `args.command` against every name. Without `required=True`, running the program with no command produces a namespace without `func` (an `AttributeError` later) instead of a clear usage error.

12. It allows at most one of its options in one invocation. Using two of them is a usage error: the usage line and *argument -l/--lines: not allowed with argument -w/--words* on stderr, exit code 2.

13. 3.14 added `color` (default `True`), which colours help and error messages on a terminal, and `suggest_on_error`, which suggests the closest valid choice or subcommand for a typo. In 3.15 `suggest_on_error` is on by default, so a mistyped choice gets *maybe you meant 'json'?*.

14. Write `main(argv=None)` so that it calls `parser.parse_args(argv)` and returns an exit code, then call `main(["count", "file.txt"])` or `build_parser().parse_args([...])` from the test. Parse errors raise `SystemExit(2)`, which `pytest.raises(SystemExit)` catches (or construct the parser with `exit_on_error=False` to get `argparse.ArgumentError`).

15. A parameter without a default value is a required positional argument; a parameter with a default is an option `--name`. `Annotated[..., typer.Argument()]` or `typer.Option()` makes the choice explicit and adds settings.

16. `number: Annotated[int, typer.Option("--number", "-n", min=1)] = 3`.

17. `raise typer.Exit(code=3)`.

18. A `Result` object. Tests check `result.exit_code`, `result.output` (stdout and stderr interleaved), or `result.stdout` and `result.stderr` separately, and `result.exception` when the command raised an unexpected exception.

19. A comment block (`# /// script` ... `# ///`, PEP 723) at the top of a single-file script that declares `requires-python` and `dependencies`. `uv run script.py` reads it, creates a cached environment with those dependencies and runs the script in it; `uv add --script script.py pkg` maintains the block.

20. Any two of: a script that must run with only the standard library (copied to servers, run by the system Python, CI helpers); a command-line interface inside a library that should not add dependencies; very small or start-up-time-sensitive tools.

21. It prints, all on stderr: `b` (the last-resort handler, before configuration), `DEBUG:app:c` (the first `basicConfig` set the root level to `DEBUG`) and `INFO:app:d` (the second `basicConfig` does nothing because the root logger already has a handler, so the level stays `DEBUG`). `a` is dropped because the default level is `WARNING`. Nothing goes to stdout.

22. The f-string, and with it `json.dumps(big)`, runs on every call even when `DEBUG` is disabled, which can be expensive. Use `%`-style arguments, `log.debug("payload: %s", big)`, and guard truly expensive work with `if log.isEnabledFor(logging.DEBUG):`. Ruff's `G004` flags the f-string.

23. Logging configuration is global; a library that configures it would impose its format, level and destination on every application that imports it, and duplicate or swallow the application's own output. A library only creates loggers with `logging.getLogger(__name__)` and adds a `NullHandler` to its top-level logger; the application configures handlers.

24. With the default `True`, `dictConfig` disables every logger that already exists when it runs, such as the module-level loggers of modules imported before the configuration call, so their messages silently disappear. `False` leaves them working.

25. With `shell=True`, a `branch` such as `main; rm -rf ~` runs a second command (shell injection). Pass a list so no shell is involved: `subprocess.run(["git", "log", branch], check=True)`. (Adding `"--"` before user-supplied paths also stops values that start with `-` from being read as options.)

26. `check=True` (or a check of `returncode`). Without it `run` returns normally when `make` fails, and the code deploys a broken or missing build. With `check=True`, a failure raises `CalledProcessError` and the deploy never runs.

27. `npx` is a batch file, `npx.cmd`, and `subprocess` on Windows does not find batch files from a bare name the way the shell does. Resolve it first: `subprocess.run([shutil.which("npx"), "eslint", "."], check=True)` (and report a clear error if `shutil.which` returns `None`).

28. Every non-empty string is true, so `bool("false")` is `True`, and the program runs with debugging on. A pydantic-settings field `debug: bool` parses the string: `false`, `0`, `no` and `off` become `False`, `true`, `1`, `yes` and `on` become `True`, and anything else is a validation error.

29. `APP_DB__PORT`. The real environment variable wins over the value in `.env`.

30. For example: the program or `uv` is not found because cron's `PATH` is minimal (use absolute paths); relative file paths or `.env` lookups fail because the working directory is the home directory (`cd` to the project in a wrapper script, or use absolute paths); environment variables set in your shell profile are missing (set them in the crontab or the wrapper script). Also, output disappears because nobody reads stdout (redirect to a log file), and the job runs as a different user or without a terminal (no prompts).

## Chapter 13: HTTP Clients and APIs

1.  `urllib.request` (standard library, sync only), `requests` (sync only), `httpx` (sync and async) and `aiohttp` (async only). Only `urllib.request` comes with Python.

2.  A normal `Response` with `status_code == 500`; httpx does not raise for error statuses. Call `r.raise_for_status()`, which raises `httpx.HTTPStatusError` for any 4xx or 5xx status.

3.  `r.content` is the raw body as `bytes`; `r.text` is the body decoded to `str` with the charset from `Content-Type`; `r.json()` parses the body as JSON and returns Python dicts, lists and so on.

4.  A client keeps a connection pool, so later requests to the same host reuse open TCP and TLS connections instead of opening new ones; `httpx.get` builds a client, connects, and throws everything away on every call. On the chapter's local server, 100 requests took about 1.3 s with `httpx.get` and 0.1 s with one client. The client also holds shared settings such as `base_url`, headers, timeout and auth in one place.

5.  `https://api.test/v2/items?tag=a&tag=b`. The relative path is joined to `base_url`, and a list value repeats the query key.

6.  `json=` sends JSON with `Content-Type: application/json`; `data=` sends an HTML form with `application/x-www-form-urlencoded`; `files=` sends an upload with `multipart/form-data` (plus a boundary parameter), and can be combined with `data=` for the other fields.

7.  It returns the response itself, so calls chain: `client.get(url).raise_for_status().json()`.

8.  `httpx.ConnectError`, `httpx.ReadTimeout`, `httpx.HTTPStatusError` and `httpx.TooManyRedirects`. They all derive from `httpx.HTTPError`; all but `HTTPStatusError` are also `httpx.RequestError` subclasses.

9.  `client.get` never raises `HTTPStatusError`, because nothing calls `raise_for_status()`, so the `except` clause is dead code and `r.json()` parses whatever error body the server sent. Network failures (`RequestError`) are not caught at all. And if the `except` clause did run, `r` would be unbound on the last line. Fix: call `r.raise_for_status()` inside the `try`, and move `data = r.json()` into an `else:` block or return from the handler.

10. No; pass `follow_redirects=True` to the call or the client. `requests` and `fetch` both follow redirects by default.

11. `client.get` reads the whole body into memory; `client.stream` returns an unread response that you iterate with `iter_bytes()` and write chunk by chunk, so memory use stays at one chunk. Calling `r.json()` (or `.text`, `.content`) before `r.read()` inside the block raises `httpx.ResponseNotRead`.

12. 5 seconds. The phases are connect (establishing the connection), read (waiting for each chunk of the response), write (sending each chunk of the request) and pool (waiting for a free connection from the pool), each with its own timeout exception.

13. A connect timeout of 2 seconds and 10 seconds for each of read, write and pool. Its repr is `Timeout(connect=2.0, read=10.0, write=10.0, pool=10.0)`.

14. No. The read timeout applies to each wait for data and restarts with every chunk, so a byte every three seconds never trips the 5-second limit. For a total deadline, run the request with `AsyncClient` inside `async with asyncio.timeout(30):` (or `asyncio.wait_for`), or enforce it in the calling code.

15. For example:

    ```python
    import os

    import httpx

    token = os.environ["API_TOKEN"]
    client = httpx.Client(
        base_url="https://api.example.com",
        headers={"Authorization": f"Bearer {token}"},
    )
    ```

16. `auth_flow` is a generator: `yield request` hands the request to the client, which sends it and resumes the generator with the response as the value of the `yield` expression. To resend after a 401, the flow updates the request (for example with a fresh token in the `Authorization` header) and yields it again; the response to the last yielded request is what the caller gets.

17. Right after the response headers arrive, before the body has been read. To use the body the hook must call `response.read()` (`await response.aread()` with `AsyncClient`).

18. About 1.5 seconds: three waves of two requests, each wave half a second.

19. `gather` returns all results in order, and by default propagates the first exception to the awaiting code while the other awaitables keep running; with `return_exceptions=True` it returns exceptions as results. `TaskGroup` cancels the remaining tasks as soon as one fails and raises an `ExceptionGroup` with the failures when the `async with` block ends.

20. `GET`, `HEAD`, `PUT`, `DELETE` and `OPTIONS`. A timed-out `POST` may already have been processed, so resending it can create a second order. With an `Idempotency-Key` header the client sends the same unique key with the original request and every retry, and the server recognizes the key and returns the first result instead of creating another order.

21. Only connection failures: `ConnectError` and `ConnectTimeout`, with waits of 0, 0.5, 1, 2 seconds and so on. It does not retry read or write timeouts, other network errors after connecting, or any status code such as 503 or 429.

22. Jitter is a random component in the retry delay (for example a uniformly random delay up to the exponential limit). It prevents many clients that failed at the same moment from retrying at the same moment again, which would hit the recovering server with synchronized bursts (the "thundering herd").

23. A number of seconds (`Retry-After: 120`) or an HTTP date (`Retry-After: Wed, 21 Oct 2015 07:28:00 GMT`):

    ```python
    from datetime import UTC, datetime
    from email.utils import parsedate_to_datetime

    def retry_after_seconds(value):
        value = value.strip()
        if value.isascii() and value.isdigit():
            return float(value)
        when = parsedate_to_datetime(value)
        wait = when - datetime.now(UTC)
        return max(0.0, wait.total_seconds())
    ```

24. For example:

    ```python
    def iter_items(client, url="/items"):
        while url:
            r = client.get(url).raise_for_status()
            body = r.json()
            yield from body["results"]
            url = body["next"]
    ```

25. A cursor marks a position in the data, so items inserted or deleted while you page do not cause skipped or duplicated items, as they can with page numbers (offsets). Cursors also let the server use an index to find the next page instead of counting past an offset, which stays fast for deep pages.

26. At about 1.6 seconds: the first two go out at once from the burst capacity, and the other eight at intervals of 0.2 seconds.

27. It converts `"7"` to the integer 7 and ignores the undeclared `extra` field, giving `User(id=7, name='x')`.

28. `TypeAdapter(list[User]).validate_python(data)` validates a list (`validate_json` does the same from raw JSON). `User.model_validate_json(response.content)` parses and validates the raw bytes of a single object in one step.

29. `False`: do not retry this exception (it propagates at once); `True`: retry with stamina's exponential backoff with jitter; a number (or `timedelta`): retry after exactly that many seconds, which the example uses to honour `Retry-After`.

30. Inject the client into the code under test and give it an `httpx.MockTransport` whose handler returns 503, 503 and then 200 (for example from an iterator), or use respx with `side_effect=[...]`. Make the waits disappear by injecting the sleep function, or with stamina's `stamina.set_testing(True, ...)`. Then assert that the result is correct and that the handler received three requests.

## Chapter 14: Concurrency

1.  In the standard build it prevents two threads from executing Python bytecode at the same time in one process. A thread releases the GIL while it blocks on I/O, so while one thread waits for a server, the others run; the waits overlap even though the Python code does not run in parallel.

2.  It is killed abruptly when the interpreter exits, wherever it is, without running `finally` blocks. A periodic heartbeat or a cache refresher is fine as a daemon; writing a file, committing to a database or anything that must finish is not.

3.  It does not reach the thread that started it. `threading.excepthook` prints `Exception in thread ...` and the traceback to stderr, the thread ends, and the rest of the program carries on. Use an executor and call `f.result()` if you need to see the error.

4.  The check and the update are a check-then-act race: both threads can see `balance >= 80` before either subtracts, and the balance ends at `-60`. Hold a `threading.Lock` around both the check and the subtraction.

5.  `True False`. The first `acquire` takes the lock; `Lock` is not re-entrant, so the second call from the same thread waits and gives up after 0.1 seconds, returning `False`.

6.  When code that holds the lock may call other code that acquires the same lock in the same thread, for example one method of a thread-safe class calling another. An `RLock` counts acquisitions by its owner; a `Lock` would deadlock.

7.  Share a `threading.Event` and have the thread check it: `while not stop.wait(5.0): do_work()`. Another thread calls `stop.set()`; `wait` returns `True` immediately and the loop ends, instead of sleeping out the full interval.

8.  It closes the queue: further `put` calls raise `queue.ShutDown`, consumers can still `get` the items that are left, and once it is empty `get` raises `queue.ShutDown`, so consumers can end their loops. Before 3.13, producers put one sentinel (usually `None`) per consumer, and `task_done`/`join` were used to wait for processing.

9.  `threading.local` gives each thread its own attribute values. A `ContextVar` is per execution context: per thread, but also per asyncio task, so it keeps separate values for concurrent tasks running on one thread. Use `ContextVar` for anything that may run under asyncio.

10. `map` returns results in input order and raises a worker's exception when iteration reaches that item, losing the results after it. `submit` returns one future per call; `as_completed` yields them as they finish, and each future's exception is raised only by its own `result()`, so you can handle failures one by one.

11. `f.result()` raises the stored exception in the calling thread; `f.exception()` returns it (or `None` if the call succeeded) without raising. Both wait for the future to finish, optionally with a timeout.

12. A process pool pickles the function to send it to the worker, and a lambda can't be pickled because it has no importable name (`PicklingError`, "it's not found as `__main__.<lambda>`"). Threads share memory, so the thread pool passes the function object directly.

13. Windows uses `spawn`: each worker imports the main module, which would create another pool. Python detects this and each worker fails with `RuntimeError` ("An attempt has been made to start a new process before the current process has finished its bootstrapping phase"); the parent gets `BrokenProcessPool`. Put the pool behind `if __name__ == "__main__":`.

14. `spawn` on Windows and macOS; `forkserver` on Linux (the default changed from `fork` in 3.14).

15. The time included starting four interpreter processes and pickling the work and results through pipes, which is a fixed cost of the order of 100 ms; the computation itself was short. With more work per job, the speed-up approaches the number of cores.

16. `sys._is_gil_enabled()`. A free-threaded interpreter enables the GIL when started with `PYTHON_GIL=1` or `-X gil=1`, or automatically when it imports a C extension that has not declared it can run without the GIL (with a `RuntimeWarning` naming the module).

17. `count += 1` is a separate load, add and store. In the standard build the GIL is switched only at certain points, so in practice the threads were not interrupted between the load and the store; on the free-threaded build the threads really run at the same time and overwrite each other's updates. The code was always racy; it needs a lock (or no shared counter).

18. `coroutine`. Calling an `async def` function creates a coroutine object without running it. When `x` is collected, Python prints `RuntimeWarning: coroutine 'f' was never awaited`.

19. It creates a new event loop, runs the coroutine until it completes, cancels any tasks still pending, shuts down async generators and the default executor, and closes the loop. It is the program's entry point; calling it from code that is already running on a loop raises `RuntimeError`, and calling it repeatedly creates and destroys a loop each time, losing anything tied to the old loop (clients, connections).

20. The loop keeps only a weak reference to tasks, so the unreferenced task can be garbage-collected before the email is sent, and any exception it raises is never seen. Keep a reference (for example in a set, with `add_done_callback(tasks.discard)`), use a `TaskGroup` with the right lifetime, or hand the job to a proper background-job mechanism (Chapter 19).

21. It cancels the other tasks still running in the group, waits for them, and when the `async with` block ends raises an `ExceptionGroup` (or `BaseExceptionGroup`) containing the errors. Handle it with `except*` clauses for the exception types you expect.

22. `except BaseException` catches `CancelledError`, so the worker logs it and loops again; cancellation (from a `TaskGroup`, a timeout or shutdown) never stops it. Catch `Exception` instead, or re-raise `CancelledError`.

23. Tasks switch only at `await`, so code between two `await`s can't be interleaved with other tasks; a read-modify-write without an `await` in the middle is safe. It still needs an `asyncio.Lock` when a critical section contains an `await`, for example check a cache, `await` a fetch, then write the cache.

24. `cleanup` then `timeout`. The timeout cancels `job` at the `await`, so `done` is never printed, the `finally` block runs, and `asyncio.timeout` turns the cancellation into `TimeoutError` at the `async with`.

25. The call blocks the event loop for 2 seconds, so every other request served by that loop waits. Run it in a thread with `await asyncio.to_thread(fn, ...)` (or in a process pool via `run_in_executor` if it is CPU-bound), switch to an async library, or (in FastAPI) declare the endpoint with plain `def` so the framework runs it in a thread pool.

26. Any two of: callbacks or task steps that hold the loop for longer than 100 ms (`Executing <Task ...> took 0.300 seconds`); coroutines that were never awaited, with where they were created; non-thread-safe loop methods called from another thread.

27. Threads share all objects and, in the standard build, one GIL. Processes share nothing, each with its own interpreter and GIL, and communicate by pickling. Subinterpreters are in one process like threads, but each has its own modules and GIL like processes; they share nothing implicitly, run CPU work in parallel and start faster than processes, with data passed through queues or pickling.

28. (a) A `ProcessPoolExecutor` (or the free-threaded build if the library supports it): the work is CPU-bound pure Python, so threads would not help in the standard build. (b) `asyncio` with an async HTTP client and `asyncio.Semaphore(20)` (or a thread pool with `max_workers=20` if the client is synchronous): the work is waiting on the network. (c) Threads, or `asyncio.create_subprocess_exec`: the CLI just waits for the subprocesses, and a `ThreadPoolExecutor(3)` running `subprocess.run` is the least code.

## Chapter 15: Testing in Depth

1.  Files named `test_*.py` or `*_test.py` under `testpaths` (or the paths given on the command line); in them, functions whose names start with `test`, and methods whose names start with `test` in classes whose names start with `Test` and that have no `__init__` method.

2.  pytest rewrites the `assert` statements of test modules when it imports them, turning each into code that records the intermediate values and builds a detailed message on failure. Rewriting applies only to test modules, `conftest.py` files and modules registered with `pytest.register_assert_rewrite`; an `assert` in your application code fails with a bare `AssertionError`.

3.  `assert` statements are removed when Python runs with `-O`, so the validation silently disappears in an optimised run. It also raises `AssertionError`, which callers do not expect for bad input. Raise `ValueError` (or a specific exception) explicitly.

4.  It is a regular expression searched for (with `re.search`) in `str(exception)`. Characters such as `(`, `.`, `[` and `?` have special meanings, so a literal message containing them may fail to match or match too much; pass it through `re.escape`.

5.  `int("one")` raises `ValueError` on the first line of the block, so the test passes without ever calling `remove`. Keep only the call under test inside the block:

    ```python
    inventory.add("A1", 1)
    with pytest.raises(ValueError):
        inventory.remove("A1", 2)
    ```

6.  `-x` stops at the first failure; `-k "cart and not slow"` runs only tests whose names (including module and class names) contain `cart` and not `slow`; `--lf` reruns only the tests that failed in the previous run; `--tb=short` prints a shorter traceback with one line of source per frame.

7.  `[tool.pytest]` (pytest 9) uses native TOML types: lists, booleans and integers. `[tool.pytest.ini_options]` is the older form in which values are strings, as in an `.ini` file. pytest refuses to start if a `pyproject.toml` has both.

8.  `strict_config`: unknown configuration keys are errors (a misspelt `testpath`); `strict_markers`: unregistered markers are errors (a misspelt `@pytest.mark.slwo`); `strict_xfail`: an `xfail` test that passes fails the run (a stale marker); `strict_parametrization_ids`: duplicate parametrize IDs are errors.

9.  By naming the fixture as a parameter of the test function; pytest matches parameters to fixtures by name and passes in the fixture's value. Renaming the parameter makes pytest look for a fixture with the new name: you get a different fixture, or an error that the fixture is not found.

10. With `scope="function"`, after each test that used the fixture; with `scope="module"`, once, after the last test in the module. It runs even if the test failed.

11. pytest raises a `ScopeMismatch` error, because a session-scoped fixture cannot depend on a function-scoped one. Use the session-scoped `tmp_path_factory`, for example `tmp_path_factory.mktemp("data")`.

12. A wide-scoped fixture returns the same object to many tests. If one test changes it (adds a row, mutates a list, sets an attribute), later tests see the change, so the result depends on which tests ran before, and a test may pass alone and fail in the full run.

13. A file of fixtures (and hooks) that pytest loads automatically. Its fixtures are available to every test in its directory and below, without an import; pytest loads all `conftest.py` files from the root of the run down to the test's directory.

14. One possible answer:

    ```python
    @pytest.fixture
    def make_user():
        def make(name="ann", **extra):
            return {"name": name, **extra}
        return make


    def test_admin(make_user):
        assert make_user("bob", admin=True)["name"] == "bob"
    ```

15. Every change made through it: environment variables set or deleted, attributes and dictionary items replaced or deleted, the working directory, and `sys.path` changes. Use `monkeypatch.delenv("NAME", raising=False)`, which does not fail when the variable is not set.

16. `capsys` captures text written to `sys.stdout` and `sys.stderr` (read it with `capsys.readouterr()`); `caplog` captures records sent through the `logging` module (`caplog.messages`, `caplog.records`, `caplog.at_level`).

17. 12, the cartesian product. Pass `ids=[...]` to `parametrize`, or wrap cases in `pytest.param(..., id="name")`.

18. `skip` never runs the test; `skipif` skips it when a condition is true; `xfail` runs it and expects it to fail, reporting a failure as `xfailed`. With strict xfail, a test marked `xfail` that passes is reported as a failure (`[XPASS(strict)]`), which fails the run.

19. With `strict_markers` on, collecting the file fails with `'slwo' not found in markers configuration option`. With it off, pytest only warns about an unknown mark, so selections such as `-m "not slow"` silently include the test.

20. The third call raises `KeyError('x')` (an exception in the list is raised instead of returned); a fourth call raises `StopIteration` because the list is used up. `Mock(side_effect=lambda x: x + 1)(1)` calls the function and returns `2`.

21. `patch("shop.report.load_orders")`. The `from` import bound a second name, `load_orders`, in `shop.report`'s namespace, and that is the name `shop.report` looks up; patching `shop.db.load_orders` does not change it. If `shop.report` does `import shop.db` and calls `shop.db.load_orders(...)`, the lookup happens in `shop.db` at call time, so patch `shop.db.load_orders`.

22. `2 call(2, x=5)`: two calls were made, and `call_args` holds the last one.

23. Calls with the wrong number or names of arguments (`TypeError`), and access to attributes or methods that the real object does not have, such as a misspelt method name. It also matches calls by signature, so `f("EUR")` and `f(currency="EUR")` count as the same call.

24. Any two of: the real client code (URL building, headers, query parameters, error handling, `raise_for_status`) still runs; the test does not depend on how the code imports or calls httpx, so refactoring does not break it; it cannot miss a call made through another function such as `httpx.post` or a `Client`; the fake answers like a server, so the test asserts on outcomes rather than on calls.

25. pytest calls test functions and treats a returned value as a result; calling an `async def` function only creates a coroutine, which nobody runs, so a plugin must run it on an event loop. `asyncio_mode = "auto"` makes pytest-asyncio handle every `async def` test and fixture without the `@pytest.mark.asyncio` marker and `@pytest_asyncio.fixture` decorator.

26. A `TaskGroup` wraps the failures of its tasks in an `ExceptionGroup` (here an `ExceptionGroup` containing a `ValueError`), which is not a `ValueError`. Use `with pytest.RaisesGroup(ValueError):`.

27. It shrinks the example to the simplest one it can find, reports it, and saves it in the `.hypothesis/` example database, which replays it first on the next run. To keep it permanently in the source, add `@example(...)` with those arguments to the test.

28. One possible answer:

    ```python
    @given(st.dictionaries(st.text(), st.integers()))
    def test_json_round_trip(d):
        assert json.loads(json.dumps(d)) == d
    ```

29. Whether both outcomes of every decision happened: each `if` both true and false, each loop both entered and skipped or exited. Line coverage counts a line as covered once it runs, even if one of its branches never did.

30. pytest imports each test file under a unique module name without inserting its directory into `sys.path`, so test files with the same name in different directories do not collide and tests cannot accidentally import modules from the tests directory; test modules cannot import each other. `uv run --locked pytest` fails if `uv.lock` does not match `pyproject.toml`, so CI runs the tests with exactly the locked dependency versions instead of re-resolving.

## Chapter 16: FastAPI Foundations

1.  `scope`, a dict describing the connection (type, method, path, query string, headers, client); `receive`, an async function that returns incoming events such as body chunks; and `send`, an async function that emits outgoing events such as `http.response.start` and `http.response.body`.

2.  Uvicorn (the ASGI server) parses HTTP from the socket; Starlette provides routing, `Request`/`Response`, middleware and the test client; FastAPI reads the function signatures and validates parameters with Pydantic.

3.  Uvicorn with its standard extras, the `fastapi` command (`fastapi-cli`), `httpx2` for the test client, `python-multipart` for form data, `email-validator` for `EmailStr`, Jinja2 and pydantic-settings, among others. Plain `fastapi` installs only the framework.

4.  `fastapi dev` enables auto-reload and listens on `127.0.0.1`; `fastapi run` has no reloader and listens on `0.0.0.0`. Both find the app and run it with Uvicorn.

5.  `app.main` is the module to import (the file `app/main.py`), and `app` is the attribute of that module that holds the ASGI application object.

6.  `requests.get` blocks the event loop, so every other request to the server, on any endpoint, waits until it returns. Fixes: declare the endpoint with plain `def` so FastAPI runs it in the thread pool, or keep `async def` and use an async client (`httpx.AsyncClient`), or wrap the call in `await asyncio.to_thread(requests.get, url)`.

7.  About one second. Plain `def` endpoints run in AnyIO's thread pool (40 threads by default), so the four sleeps run in parallel threads.

8.  A name that appears in the path template is a path parameter; a parameter whose type is a Pydantic model is the body; any other parameter of a simple type is a query parameter. Markers such as `Query()`, `Path()`, `Body()`, `Header()` and `Cookie()` in `Annotated` override or refine that choice.

9.  `422 Unprocessable Content`, without calling the function. The body is `{"detail": [{"type": "int_parsing", "loc": ["path", "item_id"], "msg": "Input should be a valid integer, unable to parse string as an integer", "input": "abc"}]}`.

10. Routes are matched in declaration order, so `/users/me` is matched by `/users/{user_id}` first, and `"me"` fails integer parsing with a 422. Declare `/users/me` before `/users/{user_id}`.

11. Because FastAPI treats a bare `list[str]` parameter as part of the request body; on a `GET` the query values are silently ignored and the default is used. `Query()` makes it a query parameter, filled from repeated keys: `?tag=a&tag=b`.

12. It converts underscores to hyphens and reads the `x-request-id` header; header names are case-insensitive, so `X-Request-ID` matches.

13. `a` and `c` are required. A field is optional only if it has a default; `c: int | None` must be given, although `None` is an allowed value.

14. `[]`. Pydantic copies a mutable default for each instance, so `y.tags` is not affected by appending to `x.tags`.

15. `type`, `loc`, `msg`, `input`, plus `ctx` when the constraint has parameters and `url` (a documentation link). Client code should rely on `type` and `loc`; `msg` is human-readable text that can change.

16. A `mode="before"` validator receives the raw input before Pydantic parses it, so it can accept or reshape other input types (such as splitting a string into a list). The default `mode="after"` validator receives the already parsed value of the declared type and can check or transform it.

17. One solution:

    ```python
    class Range(BaseModel):
        low: int
        high: int

        @model_validator(mode="after")
        def check(self):
            if self.high < self.low:
                raise ValueError("high must be >= low")
            return self
    ```

    `Range(low=3, high=2)` raises a `ValidationError` of type `value_error` with the message "Value error, high must be >= low".

18. A computed field is included in `model_dump`, `model_dump_json` and FastAPI responses, and it appears in the JSON Schema (as `readOnly`) of the output model. A plain property is only an attribute and is left out of serialisation.

19. `exclude_none` drops every field whose value is `None`, including values a client explicitly set to `null`. `exclude_unset` drops fields that were not present in the input, whatever their value. A `PATCH` needs `exclude_unset`: it must apply only the fields the client sent, including explicit `null`s or empty lists, and leave the others alone.

20. `extra="forbid"` makes unknown keys a validation error (`extra_forbidden`); `extra="allow"` keeps them as extra attributes on the instance. The default is `"ignore"`, which silently drops them.

21. It lets `model_validate` (and FastAPI's response handling) read attributes from an arbitrary object, such as a dataclass or an ORM instance, instead of keys from a dict. Part III needs it to turn SQLAlchemy rows into output models in Chapter 17; the worked example already uses it with a dataclass.

22. `"7"` becomes `7`, `7.0` becomes `7`, and `7.5` is an error (`int_from_float`). A `str` field rejects `7` with a `string_type` error: lax mode does not turn numbers into strings.

23. Use `Field(strict=True)` on that field, for example `n: int = Field(strict=True)` or `Annotated[int, Field(strict=True)]`, or the `Strict...` types such as `StrictInt`.

24. Creating a `TypeAdapter` builds and compiles the validator and serialiser, which is the expensive part. Creating it once and reusing it pays that cost once instead of on every call.

25. Declare `response_model=UserOut` on the decorator (keeping `-> UserInDB` for the type checker), so FastAPI filters the output to `UserOut`'s fields. Or build and return the output model yourself with the return annotation `-> UserOut`, for example `return UserOut.model_validate(user, from_attributes=True)` or `UserOut(id=user.id, email=user.email)`.

26. `response_model=A` wins. That lets the function's return annotation describe what it really returns (for the type checker) while the response model controls what is sent and documented, for example returning a stored object filtered through a public model.

27. Because raising works from any depth: a helper several calls below the endpoint can stop the request without every caller checking a return value. `HTTPException(404, "Gone")` produces a 404 response with the body `{"detail": "Gone"}`.

28. `422 Unprocessable Content` with `{"detail": [...]}`, one error per problem, such as `{"type": "missing", "loc": ["body", "password"], "msg": "Field required", "input": {...}}`. The `loc` starts with `"body"`.

29. The prefixes are combined: the routes become `/v1/bookmarks` and `/v1/bookmarks/{bookmark_id}`.

30. The declared success response (for example `201`) and, for any operation with parameters or a body, the `422` validation error with the `HTTPValidationError` schema. A 404 raised inside the code is not visible to FastAPI; document it with `responses={404: {"description": "Not found"}}` on the decorator (optionally with a `model`).

## Chapter 17: Databases

1.  The Python Database API 2.0: a common interface for database drivers. A program calls the module's `connect()` to get a **connection**, gets **cursors** from it to execute statements and fetch rows, and commits or rolls back through the connection.

2.  `'qmark'`: `sqlite3` uses `?` placeholders (it also accepts `:name`). psycopg uses `%s` and `%(name)s`; asyncpg, which is not a DB-API driver, uses `$1`, `$2`.

3.  The email is formatted into the SQL, so an input such as `x' or '1'='1` changes the query: SQL injection. Pass it as a parameter: `con.execute("select * from users where email = ?", (email,))`.

4.  On success it commits the transaction; on an exception it rolls back and lets the exception propagate. In neither case is the connection closed; use `contextlib.closing` or call `close()`.

5.  Core is the SQL toolkit: engines and connection pools, dialects, `Table` objects and expressions such as `select()` and `insert()` that compile to SQL. The ORM builds on it: it maps classes to tables, and a `Session` loads objects, tracks their changes and writes them back as SQL.

6.  A nullable `VARCHAR` column called `notes`: `str` gives the type and `| None` allows `NULL`.

7.  `__init_subclass__`: when a subclass of the declarative base is created, the hook reads its annotations and `mapped_column()` calls, builds the `Table` in `Base.metadata` and installs the instrumented attributes. The metaclass, `DeclarativeAttributeIntercept`, only intercepts attributes assigned to the class after it was created, so that they are mapped too.

8.  Since Python 3.14, annotations are evaluated lazily, and SQLAlchemy reads them after the module has defined every class, so the name `Bookmark` exists by then. Python 3.13 evaluates the annotation while the `User` class body runs, before `Bookmark` exists, and raises `NameError`; there you need quotes or `from __future__ import annotations`.

9.  `back_populates` names the relationship on the other class that describes the same link, so that changing one side (appending to `user.bookmarks`) updates the other (`bookmark.owner`) in memory. `secondary=` names the association table through which a many-to-many relationship goes.

10. So that every constraint and index gets a predictable name. Without one, the database invents names for unnamed constraints, and a migration that later has to drop or alter one cannot refer to it reliably; Alembic's autogenerate also needs names to compare constraints.

11. `None []`. The `id` is assigned by the database at flush time, and a collection relationship starts as an empty list.

12. For `select(Bookmark)`, `scalars()` gives `Bookmark` objects and `execute()` gives one-element `Row` tuples containing them. For `select(Bookmark.id, Bookmark.title)`, `execute()` gives rows with two fields (`row.id`, `row.title`), and `scalars()` gives only the first column, the IDs.

13. With no rows: `one()` raises `NoResultFound`, and `one_or_none()`, `first()` and `scalar()` return `None`. With two rows: `one()` and `one_or_none()` raise `MultipleResultsFound`, while `first()` and `scalar()` return the first row's value and ignore the rest.

14. `session.scalars(select(Bookmark.title).join(Bookmark.tags).where(Tag.name == "python").order_by(Bookmark.title)).all()`, or with `.where(Bookmark.tags.any(Tag.name == "python"))` instead of the join.

15. The session's identity map already holds an object with that primary key, so `get` returns it without a query (unless it has been expired).

16. `session.add()` cascades along relationships (the default `save-update` cascade), so objects reachable from the users, their bookmarks, are added too, and the flush inserts them in dependency order.

17. It expires them: all loaded attributes are discarded and are reloaded on next access, in a new transaction, because other connections may have changed the rows after the commit ended this transaction. `expire_on_commit=False` on the `Session` or `sessionmaker` turns it off.

18. One `SELECT` for the bookmarks, then a lazy load of `b.owner` inside the loop, up to one `SELECT ... FROM users WHERE users.id = ?` per bookmark: up to 101 queries. For a many-to-one link, SQLAlchemy first looks in the identity map, so in practice it runs one query per distinct owner (with two owners, three queries in all), but the pattern still grows with the data. `options(joinedload(Bookmark.owner))` makes it one query.

19. `selectinload` for collections (one-to-many, many-to-many): one extra `SELECT ... WHERE id IN (...)`, no duplicated rows. `joinedload` for many-to-one links (the "one" side), which add columns to the main query but no rows. A joined collection returns each bookmark once per tag, so the result must be de-duplicated with `.unique()`, and SQLAlchemy raises if you forget.

20. `flush()` sends the pending inserts, updates and deletes to the database inside the current transaction; other connections don't see them, and a rollback undoes them. `commit()` flushes and then commits the transaction. The session flushes on its own before `commit()` and before executing a query (autoflush).

21. A race: another request can insert the same tag between the `SELECT` and the `commit`, and then the commit raises `IntegrityError` anyway. Let the unique constraint decide: add the tag, commit, catch `IntegrityError`, roll back and report the duplicate.

22. `PendingRollbackError` ("This Session's transaction has been rolled back due to a previous exception during flush"). Call `session.rollback()` before using the session again.

23. Something tried to do database IO outside an awaited call in async SQLAlchemy, so there was no greenlet to suspend. Causes: a lazy-loaded relationship (fix: `selectinload`/`joinedload` in the query, or `await obj.awaitable_attrs.name` with the `AsyncAttrs` mixin) and an attribute expired by a commit (fix: `expire_on_commit=False`, or `await session.refresh(obj)`).

24. `create_all` is synchronous code that issues SQL through a sync connection. `run_sync` runs it inside the greenlet bridge with a sync-style facade over the async connection, so its IO can be awaited underneath.

25. Any two: SQLite ignores foreign keys unless `PRAGMA foreign_keys=ON`; it is loose about types and lengths (a `VARCHAR(50)` accepts longer strings); it has no real time zone support for `DateTime(timezone=True)`; SQL functions and behaviours differ (`now()`, `ILIKE`, JSON operators), and locking and concurrency behave differently.

26. `revision --autogenerate` compares the models' metadata with the database and writes a new migration file with the differences. `upgrade head` applies all migrations the database has not had yet. `downgrade -1` runs the `downgrade()` of the current revision, one step back. The current revision is stored in the `alembic_version` table.

27. An `add_column` for the new name and a `drop_column` for the old one, which would lose the data. Replace both with `op.alter_column("table", "old", new_column_name="new")`, and the reverse in `downgrade()`.

28. `ALTER TABLE ... ADD COLUMN ... NOT NULL` must give the existing rows a value, and without a default they would be `NULL`, so the database rejects it. A `server_default` fills them in; otherwise add the column as nullable, fill it with a data migration, then make it `NOT NULL`.

29. A generator dependency lets FastAPI run code after the endpoint: the `async with` around the `yield` closes the session (and rolls back anything uncommitted) when the request is done, even if the endpoint raised. A `return` would hand out a session that nothing ever closes.

30. `select(Bookmark).options(selectinload(Bookmark.tags), joinedload(Bookmark.owner)).limit(50)` (with an `order_by`): the bookmarks and owners in one joined query, the tags in one `IN` query, so two queries whatever the page size. Optionally add `raiseload("*")` so that any relationship you forgot fails loudly instead of causing N+1 queries.

## Chapter 18: Dependencies, Auth and Errors

1.  `Depends(get_db)` passes the function, and FastAPI calls it for every request. `Depends(get_db())` calls it once, when the module is imported, and passes its *result* to `Depends`, which then tries to use that value as the dependency. If the value is not callable, declaring the route fails at once with `TypeError: 'db' is not a callable object`; if it happens to be callable, FastAPI calls the wrong thing.

2.  Once. Within one request, FastAPI caches each dependency's result and hands the same value to everything that asks for it. `Depends(get_settings, use_cache=False)` forces a separate call for that parameter.

3.  Yes: `SessionDep` is cached for the request, so both receive the same `AsyncSession`. The `User` loaded in `get_current_user` therefore belongs to the session the endpoint uses, so it can be related to new objects and committed with them; with two sessions, the same row would be two different objects in two transactions.

4.  `a`, then `c`, then `b`: the code before `yield` runs before the endpoint, and the code after it runs once the request is done.

5.  The `except` block does not re-raise. The exception from the endpoint is swallowed inside the dependency, FastAPI is left with no response and the request fails with a `FastAPIError` ("Response not awaited ...") instead of the intended error response. Add `raise` after `session.rollback()`.

6.  By default it runs after the response has been sent to the client. With `scope="function"` it runs when the endpoint function returns, before the response is sent. A commit placed after `yield` with the default scope can fail after the client has already received a 200, so the failure is only logged; with `scope="function"` it becomes a 500, and committing inside the endpoint lets you turn it into a meaningful error such as 409.

7.  "Call the annotated type": FastAPI uses `Paging` itself as the dependency, so its constructor parameters (the dataclass fields) become query parameters and the endpoint receives a `Paging` instance.

8.  List it in `dependencies=[Depends(check)]` on the `APIRouter` (or on `include_router`, or on `FastAPI()` for the whole app). It runs for every route in that scope; its return value is discarded, so it is useful only for side effects such as raising an exception.

9.  `app.dependency_overrides[get_current_user] = lambda: fake_user`, using the same function object that the endpoints pass to `Depends`. Afterwards it must remove the override, usually with `app.dependency_overrides.clear()` in the teardown part of a pytest fixture, so other tests see the real dependency.

10. So the environment is read and validated once and every request gets the same `Settings` instance instead of parsing the environment again. After changing an environment variable, a test must call `get_settings.cache_clear()` (or override the dependency) or it keeps seeing the cached object.

11. It keeps the value out of `repr()`, `str()`, logs, tracebacks and serialised output, which all show `'**********'`. Read the real value with `.get_secret_value()`.

12. SHA-256 is designed to be fast: one CPU core computes millions of digests per second and GPUs far more, so an attacker with a leaked table can try huge dictionaries per hash. A salt only stops precomputed tables and shared hashes; it does not make each guess expensive. Password hashes such as Argon2 are deliberately slow and memory-hard.

13. `argon2id` is the algorithm, `v=19` its version, `m=65536,t=3,p=4` the cost parameters (64 MiB of memory, 3 passes, 4 lanes of parallelism), then the base64 salt and the base64 hash. Two hashes of the same password differ because each gets a fresh random salt, which is why passwords are checked with `verify` instead of comparing hashes.

14. A verification takes tens of milliseconds of CPU. Called directly in `async def`, it blocks the event loop, so every other request waits. Run it in a thread with `await asyncio.to_thread(...)` (argon2-cffi releases the GIL), or make the endpoint a plain `def`.

15. It protects integrity: nobody without the key can change the header or claims without the signature failing. It does not provide confidentiality (the payload is base64url, readable by anyone holding the token), and it does not make a token revocable: a valid token stays valid until `exp`.

16. It raises `DecodeError` saying that a value for the `algorithms` argument is required. Requiring an explicit list stops the verifier from trusting the algorithm named in the token's own header, which rules out `alg: none` tokens without a signature and algorithm-confusion attacks such as signing with HMAC using the server's public RSA key.

17. For example `InvalidSignatureError`, `ExpiredSignatureError`, `DecodeError`, `InvalidAlgorithmError` and `InvalidSubjectError`. All derive from `jwt.InvalidTokenError`, the class an API should catch.

18. `get_current_user` decodes the still-valid token, but `session.get(User, ...)` returns `None`, so it raises the same 401 "Could not validate credentials" (as problem details, with `WWW-Authenticate: Bearer`). Because the user is loaded on every request, deletion takes effect immediately.

19. It is a dependency that reads the `Authorization` header and returns the token string after `Bearer `; a missing or non-Bearer header produces `401 {"detail": "Not authenticated"}` with `WWW-Authenticate: Bearer`. It does not validate the token. `tokenUrl` only appears in the OpenAPI document, where Swagger UI's Authorize button uses it to log in.

20. Without it, an unknown email would be rejected in about a millisecond while a known email with a wrong password takes a full Argon2 verification; the timing difference would reveal which emails have accounts. The identical message closes the same leak in the response body.

21. 401 when the server does not know who the caller is: no credentials, or invalid or expired ones; it must carry a `WWW-Authenticate` header naming the scheme, such as `Bearer`. 403 when the caller is authenticated but not allowed to do this; logging in again would not help.

22. `==` on strings stops at the first differing character, so its running time depends on how much of the guess is right, and an attacker measuring response times can recover a key character by character. `secrets.compare_digest` takes the same time regardless of where the inputs differ.

23. 404, the same as for a bookmark that does not exist. A 403 would confirm that bookmark 1 exists and belongs to someone else, which leaks information; 403 is appropriate when the caller already knows the resource exists.

24. FastAPI's `HTTPException` is a subclass of Starlette's. Registering for the base class also catches the 404 and 405 errors that Starlette's router raises for unknown paths and methods, which never use FastAPI's class, so they get the same error format.

25. `type` (a URI, `about:blank` by default), `title`, `status`, `detail`, and optionally `instance` plus any extension members such as `errors`. The media type is `application/problem+json`.

26. Exception messages often contain internals such as SQL statements, file paths, configuration and user data, which help attackers and leak private information. The details belong in the server log, written with `log.exception(...)` so the traceback is kept; the client gets a generic message, ideally with a request ID to quote.

27. Starlette's outermost middleware calls the `Exception` handler, sends its response and then re-raises the exception so the server can log it. By default the test client re-raises server exceptions in the test, so the call would raise `ZeroDivisionError` instead of returning the 500 response; `raise_server_exceptions=False` returns the response instead.

28. `B` sees the request first and the response last, because the last middleware added is the outermost: `enter B`, `enter A`, endpoint, `exit A`, `exit B`. `CORSMiddleware` should be added last, so it is outermost and adds CORS headers to every response, including errors produced by middleware inside it.

29. CORS does not protect the server at all. Requests from other origins still reach it and run (the chapter's `DELETE` from a disallowed origin returned 200); CORS only tells browsers whether a page may read the response or send certain requests. `curl`, scripts and other servers ignore it. Authentication and authorisation protect the API.

30. Starlette cannot send `Access-Control-Allow-Origin: *` with credentials, so it echoes back the request's `Origin`, whatever it is, together with `Access-Control-Allow-Credentials: true`. Any website can then make credentialed requests, with the user's cookies, and read the responses, which defeats the purpose of the same-origin policy for cookie-authenticated APIs.

## Chapter 19: Background Work, WebSockets and Testing the API

1.  After the endpoint has returned and the response has been sent, in the same process, one task after another in the order they were added. A `def` task runs in the thread pool (an AnyIO worker thread), like a `def` endpoint; an `async def` task runs on the event loop, so it must not block.

2.  `endpoint`, `task 1`, `task 2`, then `ok`. Adding a task only records it; both run after the endpoint returns, in the order added, and the test client waits for them before it returns the response.

3.  The client has already received its response (for example `200`), so it never learns of the error. The second task does not run: the exception stops the remaining tasks. The error appears only in the server log, as `Exception in ASGI application` with the traceback.

4.  The task is lost when the process stops (deploy, crash, OOM kill, reload); nothing retries a failed task; nothing limits how many run at once, so there is no back-pressure; and it shares the process, and its CPU, with the requests. A job queue stores jobs outside the process and runs them in separate workers with retries and limits.

5.  procrastinate: it stores jobs in PostgreSQL, which the service already runs, and supports `asyncio` workers. ARQ and taskiq are async too but need Redis (or another broker); Celery and Dramatiq need a broker and use synchronous workers.

6.  The code before `yield` runs once at startup, before the server accepts connections; the code after `yield` runs once at shutdown. With `async with` around the `yield`, a failure halfway through startup closes whatever was already opened, and shutdown cleanup runs even when the server stops because of an error. Separate hooks could not share local variables or context managers, so they communicated through globals and had no clean way to undo a partial startup; `on_event` is deprecated for these reasons.

7.  `hi`, `start`, `hi`, `stop`. A bare `TestClient(app)` does not run the lifespan, so the first request prints nothing else; `with TestClient(app)` runs startup on entry and shutdown on exit.

8.  `app.state` is an attribute bag on the application, read as `request.app.state`. The lifespan state is the dict the lifespan yields, which the server copies into each request's `request.state`. A lifespan dependency is `Depends(f, scope="lifespan")`: called once at startup and shared by all requests. Only `app.state` can be filled by a test fixture directly; lifespan state and lifespan dependencies need the lifespan to run (although a lifespan dependency can be replaced through `dependency_overrides`).

9.  A lifespan dependency gets its value when the lifespan runs, and a bare `TestClient(app)` never runs it, so the value was never initialized. Use `with TestClient(app) as client:` (or override the dependency).

10. An ORM object belongs to the session that loaded it, which is closed when the request ends; it cannot be used in another session, and an id is also what a durable queue in another process could carry. Opening its own session lets the worker load the committed row, skip a bookmark deleted in the meantime, and commit its own result without holding the request's connection.

11. After `shutdown()`, `put_nowait` raises `QueueShutDown`. Waiting `get()` calls keep returning the remaining items and raise `QueueShutDown` once the queue is empty, so workers drain the queue and then exit. With `immediate=True` the remaining items are discarded and `get()` raises at once.

12. An exception from `check` ends the loop, so one bad URL kills the worker for good (and the error is reported only when the task is collected); `task_done()` is skipped for that job, so `queue.join()` would wait forever; and nothing catches `QueueShutDown`, so `stop()` would get an exception from `gather`. Wrap `check` in `try`/`except Exception` with logging, call `task_done()` in `finally`, and return on `QueueShutDown`.

13. A task copies the context when it is created. The workers were created in the lifespan, before any request, so their context holds the default `"-"`, and setting the variable in a request does not affect tasks that already exist. `enqueue` captures the id in the request and the worker sets it again for each job.

14. The next `receive_*` call raises `WebSocketDisconnect`; a closed tab sends code 1001 ("going away"), a normal close is 1000. The API rejects a bad token with `WebSocketException` code 1008 ("policy violation"); because it is raised before `accept()`, Uvicorn returns HTTP 403 on the wire (while `TestClient` reports `code == 1008`).

15. Only a `receive_*` call reports that the client has gone. A loop that only waits on `inbox.get()` and sends would not notice a disconnect until it tried to send, which may be never if no events arrive, so the subscription and the task would stay alive. The receive loop notices at once, cancels the sender and unsubscribes.

16. `HTTPConnection` is the base class of both `Request` and `WebSocket`, so the same dependency works in HTTP and WebSocket endpoints. A dependency that asks for `Request` cannot be used by a WebSocket endpoint.

17. The browser's `WebSocket` constructor has no way to set request headers. The alternatives: the token in the query string, the token in the first message after `accept()`, the token as a subprotocol in `Sec-WebSocket-Protocol`, or a cookie. Query strings end up in logs (Uvicorn logs the full WebSocket path, token included), so use short-lived single-purpose tokens.

18. Cross-site WebSocket hijacking: another site's page opens a socket to your API and the browser sends your user's cookies with the handshake. CORS does not apply to WebSockets, so check the `Origin` header against an allow-list before accepting.

19. `Feed` and `LinkChecker` live in one process's memory. A bookmark created through one worker publishes only to sockets and streams connected to that worker, and each worker has its own in-memory queue (and loses it on restart). Publish through a shared channel every process listens to (Redis pub/sub, NATS, PostgreSQL `LISTEN`/`NOTIFY`), and move jobs to a shared, durable queue.

20. `event: x`, `data: {"a": 1}`, an empty line, then `data: "hi"` and an empty line. The data is always JSON-encoded, so the string arrives with quotes, and the second event has no `event:` line.

21. The `/events` route is declared after `/{bookmark_id}`, so `GET /bookmarks/events` matches the path parameter, and `events` fails integer validation. Declare the static route first.

22. SSE for the progress bar: the client only listens, and SSE is plain HTTP with reconnects built in. WebSockets for the whiteboard: clients send a continuous stream of edits as well as receive them, and may need binary frames.

23. `TestClient` for synchronous tests, for WebSockets and for tests that need the lifespan (`with TestClient(app)`). `AsyncClient` with `ASGITransport` for `async def` tests that share async resources, such as the test's database connection, with the app; it runs the app on the test's loop and skips the lifespan. `TestClient` runs the app on another event loop in another thread, and an asyncpg connection can only be used on the loop that opened it.

24. The test opens a connection and begins an outer transaction. Sessions bound to that connection with `join_transaction_mode="create_savepoint"` start a savepoint instead of a transaction, so the app's `commit()` only releases the savepoint (and `rollback()` rolls back to it). Nothing is committed for real; rolling back the outer transaction at the end of the test removes everything the test and the app wrote.

25. It never clears the override, so every later test, including ones that expect a 401 or a different user, runs as the admin. Make it a `yield` fixture that removes or clears the override afterwards (`app.dependency_overrides.pop(get_current_user)`), or rely on a client fixture that calls `dependency_overrides.clear()` in its teardown.

26. Argon2 is deliberately slow, tens of milliseconds per hash. Hashing in every factory call would dominate the run time of the suite; one hash at import serves every test user, and tests that log in still verify against a real hash.

27. `/health` answers whether the process is alive at all; a failing liveness probe makes the platform restart it. `/ready` answers whether this instance should get traffic now, so it checks the database and returns 503 when it is unreachable. If liveness queried the database, a database outage would make the platform restart every healthy API process in a loop.

28. The middleware already writes one structured line per request, with the request id; Uvicorn's access log would duplicate it in a different, unstructured format. For an event stream, the line is written when the response headers are sent, so `ms` is the time to the first byte, not the duration of the stream.

## Chapter 20: Production: Packaging, Deployment and Performance

1.  Plain `uv sync` re-resolves and rewrites `uv.lock` if it no longer matches `pyproject.toml`, so the image can contain versions nobody tested. `--locked` refuses: the build fails with "The lockfile at `uv.lock` needs to be updated, but `--locked` was provided", so the image always matches the lock that CI tested.

2.  The first `uv sync --no-install-project` installs only the dependencies, which change rarely, so Docker caches that layer until the lock changes; the second, after `COPY . /app`, only has to deal with the code. Bind-mounting the two files makes them visible to that one `RUN` without adding a layer, and the layer's cache key depends on their contents. Copying them first would also work, but adds a layer.

3.  `.pyc` files are written once at build time, so containers do not compile every imported module on each start (the official `python` image ships none). Startup is faster, and a read-only filesystem is no problem. The cost is a longer build and a larger image.

4.  The venv's scripts and `pyvenv.cfg` point at the builder's interpreter at `/usr/local/bin/python`, built against glibc. Alpine uses musl, so compiled extension wheels from the builder will not load, and the interpreter path and build may differ. Use the same base image (`python:3.15-slim`) in both stages.

5.  The shell form runs `/bin/sh -c "uvicorn ..."`, so the shell is PID 1 and does not forward `SIGTERM` to Uvicorn. Docker waits its 10-second timeout and sends `SIGKILL`, cutting off requests. Use the exec form, `CMD ["uvicorn", "app.main:app", ...]`.

6.  `PYTHONUNBUFFERED=1`. When stdout is not a terminal (a pipe under Docker), Python buffers output in blocks, so lines appear late and whatever is still in the buffer is lost when the process is killed.

7.  `.venv` is built for your OS and Python: copied into a Linux image by `COPY . /app` it is broken (Windows or macOS binaries and paths) and bloats the build context. `.env` holds secrets that would end up in an image layer, readable by anyone who can pull the image.

8.  `service_healthy` waits until the `db` container's healthcheck (`pg_isready`) passes, not just until it has started. `service_completed_successfully` waits until `migrate` has exited with status 0, so the API never starts against an unmigrated database, and does not start at all if the migration fails.

9.  `fastapi run` listens on `0.0.0.0`, `uvicorn` on `127.0.0.1` by default. Inside a container, `127.0.0.1` is the container's own loopback, so a published port would reach nothing; you need `0.0.0.0` (as the Dockerfile's `CMD` passes).

10. Each worker can open up to 20 connections, so 100 connections allow at most 5 workers (fewer, if migrations, admin tools or other services also connect). Memory allows about 13 and four cores suggest about 4. Start with 4, and lower `pool_size`/`max_overflow` if you need more workers.

11. It notices the child has died ("Child process [...] died") and starts a replacement worker, which runs the application startup again.

12. `uvicorn_worker.UvicornWorker`, from the separate `uvicorn-worker` package: `gunicorn app.main:app -k uvicorn_worker.UvicornWorker`. The old `uvicorn.workers.UvicornWorker` is deprecated.

13. `--proxy-headers` (on by default) and `--forwarded-allow-ips`, which must include the address nginx connects from (the default is only `127.0.0.1,::1`). nginx must send `X-Forwarded-For` (`$proxy_add_x_forwarded_for`) and `X-Forwarded-Proto` (`$scheme`).

14. Uvicorn then believes `X-Forwarded-For` and `X-Forwarded-Proto` from any client. Anyone can claim any IP address, which defeats IP-based rate limits, allow-lists and audit logs, and can claim `https`.

15. It sets the ASGI `root_path`, so the app generates URLs and the OpenAPI `servers` entry with `/api` in front, and `/docs` calls the right URLs. It does not change routing: the app still matches `/whoami`, and a request that arrives with the prefix still on (`/api/whoami`) gets a 404; the proxy must strip it.

16. It stops accepting new connections, waits for in-flight requests to finish (up to `--timeout-graceful-shutdown`), then runs the lifespan shutdown (closing pools and clients) and exits. If the orchestrator's kill timeout is shorter, `SIGKILL` arrives in the middle of that and requests and cleanup are cut off; a lower graceful timeout guarantees Uvicorn finishes first.

17. The environment variable wins: pydantic-settings' order is init arguments, environment, `.env`, secrets directory, defaults. If only the file exists, its contents are used, with the trailing newline stripped.

18. All four workers run it at the same time against the same database. They race: in the chapter's test one process failed with a unique violation creating `alembic_version`; with non-transactional DDL the database can be left half-migrated, and a failing migration becomes a crash loop. Run it once as a release step before the new code starts: a Compose one-off service, a Kubernetes Job or init container, a PaaS release command or a CI job.

19. Expand and contract. Release 1: add a nullable `description` column and write to both columns. Then backfill `description` from `notes`. Release 2: read from `description` only (and stop writing `notes`). Release 3: drop `notes`. At every step the running and the previous version both work with the schema.

20. `tottime` is time spent in the function's own code, excluding the functions it called; `cumtime` includes everything called from it.

21. It has very low overhead because the target runs normally and is only sampled, so timings are not distorted by many small calls; and it can attach to (and `dump`) an already running process, such as a production worker, without restarting it. It also reports the executing line. cProfile gives exact call counts (`ncalls`), which sampling cannot.

22. cProfile records functions, so it reports the line of the `def` (21). The sampler reads the frame's current line in each sample, which was the `if b["url"] not in seen:` line (24), where the time is actually spent.

23. The workers spend their time waiting, not computing: on the database, another HTTP service, a lock or a full connection pool. `--mode wall` (the default) counts waiting time and shows where they wait; `--async-aware` shows it per task.

24. `0.5`. `time.sleep` blocks the event loop, so the five jobs run one after another (5 × 0.1 s) even though they were gathered.

25. The cache is per worker process, so workers disagree, and it never expires or evicts: after a user adds a bookmark the count stays stale forever, and memory grows with every user id. (It also caches across requests something that came from a database session.) Use a short-TTL shared cache such as Redis, or just query.

26. CPython resizes the string in place when the left-hand string has no other references, so the loop is roughly linear. If any other reference exists (an alias, a list holding it, a debugger), it must copy the whole string each time, which is quadratic: 9 ms against 2.5 s in the chapter. Other interpreters do not have the optimisation. `"".join` is always linear.

27. When an endpoint has a return type or `response_model`, FastAPI now serialises directly to JSON bytes through Pydantic's Rust core, which is fast and needs no custom response class. orjson is still worth it in scripts or services that dump or load a lot of JSON outside Pydantic, once profiling shows JSON is the bottleneck (it dumped about six times faster than `json` in the chapter), after checking its audit status.

28. Set the environment variable `PYTHON_JIT=1` (on a build that includes the JIT). `sys._jit.is_available()` says whether the build has it, `sys._jit.is_enabled()` whether it is on, and `sys._jit.is_active()` whether the current code is running as JIT-compiled code; `sys._jit` is internal and may change.

29. Unpickling calls whatever callable the data names (through `__reduce__`), so a client can make `pickle.loads` run `os.system`. `json.loads` only builds dicts, lists, strings, numbers, booleans and `None`. Use `yaml.safe_load` for YAML and `ast.literal_eval` for Python literals.

30. For example: a host name that resolves to an internal address (an attacker's DNS name pointing at `127.0.0.1` or `169.254.169.254`), another spelling of the address (`[::1]`, `[::ffff:127.0.0.1]`, `10.0.0.7`), a public URL that redirects to an internal one, or DNS rebinding between the check and the fetch. Fixes: resolve the name and reject any non-global address, disable automatic redirects and check each `Location` the same way, and block private ranges at the network level for the checker.
