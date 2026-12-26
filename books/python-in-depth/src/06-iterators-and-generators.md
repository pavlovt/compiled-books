# Iterators and Generators

Every `for` loop in Python runs on one small protocol: ask an object for an iterator, then ask the iterator for the next value until it says there are no more. Lists, dicts, strings, files, `range`, `zip`, `map` and generators all speak it, and so can your own classes. This chapter covers the protocol, the built-ins and `itertools` functions that consume and produce iterators, generators (the easy way to write your own), and lazy evaluation: when it saves memory, when it lets you work with infinite sequences, and when it bites.

JavaScript has the same idea under different names, `Symbol.iterator`, `next()` and `function*`, so most of this will be familiar. The differences are in the details: how the end of iteration is signalled, which built-ins are lazy, and how often you are expected to use the protocol. In Python the answer to the last one is "all the time".

All results in this chapter were produced by CPython 3.15.2. Short examples are shown as REPL sessions; object addresses such as `0x00000211034C6A40` differ on every run.

## The iteration protocol

Two built-in functions make up the protocol:

- `iter(obj)` returns an **iterator** for `obj`. It calls `obj.__iter__()` (falling back to the legacy sequence protocol, `__getitem__` from index 0 until `IndexError`, if `__iter__` is absent).
- `next(it)` returns the next value from the iterator. It calls `it.__next__()`, which raises `StopIteration` when there are no values left.

You can drive the protocol by hand:

```python
>>> it = iter([10, 20])
>>> it
<list_iterator object at 0x00000211034C6A40>
>>> next(it)
10
>>> next(it)
20
>>> next(it)
StopIteration
>>> next(it, "done")
'done'
```

The second argument of `next` is a default returned instead of raising `StopIteration`. It is the idiomatic way to take "the first item, or a fallback" from any iterator.

A `for` loop is this protocol plus exception handling. This loop:

```python
for item in items:
    print(item)
```

does the same thing as:

```python
iterator = iter(items)
while True:
    try:
        item = next(iterator)
    except StopIteration:
        break
    print(item)
```

The same protocol is used by everything else that consumes a sequence of values: `list()`, `tuple()`, `set()`, `dict()`, `sum`, `max`, `sorted`, `str.join`, unpacking (`a, b = pair`), `*args` in calls, comprehensions and the `in` operator (for types without a faster `__contains__`).

> **Coming from JS/TS.** `obj.__iter__()` is `obj[Symbol.iterator]()`, and `__next__` is the iterator's `next()`. The difference is the end signal: a JavaScript iterator returns `{ value, done: true }`, while a Python iterator *raises* `StopIteration`. `__next__` returns the value itself, with no wrapper object. You rarely see the exception, because `for` and every built-in catch it for you.

### Iterables and iterators

Two words that are easy to mix up:

- An **iterable** is anything you can pass to `iter()`: it has an `__iter__` method that returns an iterator. Lists, tuples, strings, dicts, sets, files and `range` are iterables.
- An **iterator** is an object with a `__next__` method that produces values, *and* an `__iter__` method that returns the iterator itself. So every iterator is also an iterable, which is why you can loop over an iterator directly.

A list is iterable but is not an iterator. Each call to `iter(list)` creates a fresh, independent iterator with its own position:

```python
>>> nums = [1, 2, 3]
>>> it = iter(nums)
>>> iter(it) is it
True
>>> iter(nums) is nums
False
>>> iter(42)
TypeError: 'int' object is not iterable
>>> next(nums)
TypeError: 'list' object is not an iterator
```

The `collections.abc` module names these roles as `Iterable` and `Iterator`, and you use them in type hints (Chapter 9) and `isinstance` checks: after `from collections import abc`, `isinstance([], abc.Iterable)` is `True`, and `isinstance([], abc.Iterator)` is `False`.

Iterating over a dict gives its keys, in insertion order; use `.items()` for key-value pairs and `.values()` for values (Chapter 3). `range` is an iterable *sequence*, not an iterator: it computes its values on demand but can be iterated as many times as you like, indexed and measured with `len`.

### Iterators are one-shot

An iterator remembers its position and never rewinds. Once it is exhausted it stays exhausted, and it does not complain when you iterate over it again; it simply produces nothing:

```python
>>> squares = map(lambda n: n * n, [1, 2, 3])
>>> squares
<map object at 0x0000021103A4FA40>
>>> list(squares)
[1, 4, 9]
>>> list(squares)
[]
```

The `in` operator consumes an iterator too, up to and including the match: after `it = iter([1, 2, 3, 4])`, `3 in it` is `True` and then `list(it)` is `[4]`.

This is the single most common iterator bug: a function receives an iterator, walks it once to compute one thing, and then finds nothing left for the second thing. If you need several passes, materialise the values with `list()` first, or make the caller pass a re-iterable collection.

### Writing an iterator class

Any class with `__iter__` and `__next__` is an iterator. Classes are the subject of Chapter 6; this one only needs a constructor and the two methods:

```python
class Countdown:
    def __init__(self, start: int) -> None:
        self.current = start

    def __iter__(self):
        return self

    def __next__(self) -> int:
        if self.current <= 0:
            raise StopIteration
        value = self.current
        self.current -= 1
        return value


for n in Countdown(3):
    print(n, end=" ")
print()

c = Countdown(2)
print(list(c), list(c))
```

```text
3 2 1
[2, 1] []
```

Because `Countdown` is its own iterator, it is one-shot, like `map`. To make a class re-iterable like a list, let `__iter__` return a *new* iterator each time. The easiest way to write that new iterator is a generator, which is the next section. Most Python code never writes `__next__` by hand.

`iter` also has a second form: `iter(callable, sentinel)` calls `callable()` until it returns `sentinel`. With `f` an in-memory file `io.StringIO("abcdefgh")`, `list(iter(lambda: f.read(3), ""))` is `['abc', 'def', 'gh']`: the "read fixed-size chunks until the file is empty" loop as an iterator (Chapter 11 covers files).

## Built-ins that work with iterables

The built-in functions in this section accept any iterable. Those that produce many values (`zip`, `enumerate`, `reversed`, `map`, `filter`) return **lazy iterators**, not lists: they compute each value only when asked, and they are one-shot.

### `zip`

`zip` walks several iterables in step and yields tuples. By default it stops at the **shortest** input, silently dropping the rest. When the inputs must have the same length, pass `strict=True` and a mismatch raises an error instead of losing data:

```python
>>> names = ["ada", "alan", "grace"]
>>> years = [1815, 1912]
>>> list(zip(names, years))
[('ada', 1815), ('alan', 1912)]
>>> list(zip(names, years, strict=True))
ValueError: zip() argument 2 is shorter than argument 1
```

`zip(*pairs)` is the inverse operation: with `pairs = [("a", 1), ("b", 2)]`, `letters, numbers = zip(*pairs)` gives `('a', 'b')` and `(1, 2)` (watch out for empty input: `zip(*[])` yields nothing and unpacking raises `ValueError`). `dict(zip(keys, values))` is the usual way to build a dict from two parallel lists, and `itertools.zip_longest` pads the shorter inputs instead of stopping.

### `enumerate` and `reversed`

`enumerate(iterable, start=0)` yields `(index, item)` pairs; Chapter 2 showed it in a `for` loop. `reversed(seq)` iterates backwards, but only over objects that know their length and support indexing (or define `__reversed__`). A generator has neither:

```python
>>> list(enumerate("abc", start=1))
[(1, 'a'), (2, 'b'), (3, 'c')]
>>> list(reversed(range(3)))
[2, 1, 0]
>>> reversed(n for n in range(3))
TypeError: 'generator' object is not reversible
```

To reverse an iterator you have to store it first: `reversed(list(it))`.

### `map` and `filter`

`map(func, iterable)` applies a function to each item; `filter(pred, iterable)` keeps the items for which the predicate is truthy. `filter(None, ...)` keeps the truthy items themselves:

```python
>>> words = ["Ada", "", "Grace"]
>>> list(map(str.upper, words))
['ADA', '', 'GRACE']
>>> list(filter(None, words))
['Ada', 'Grace']
>>> list(filter(lambda w: len(w) > 3, words))
['Grace']
```

In everyday code a comprehension or generator expression is usually clearer than `map` or `filter` with a `lambda`: `[w.upper() for w in words]` and `[w for w in words if len(w) > 3]`. `map` reads well when the function already has a name, as `str.upper` does. Like `zip`, `map` accepts several iterables, stops at the shortest (`list(map(pow, [2, 3], [5, 2, 9]))` is `[32, 9]`) and, since 3.14, takes `strict=True`, which turns the mismatch into `ValueError: map() argument 2 is longer than argument 1`.

> **Coming from JS/TS.** `array.map` and `array.filter` are eager and return arrays. Python's `map` and `filter` return lazy, one-shot iterators, closer to the ES2025 iterator helpers (`iterator.map(...)`, `.filter(...)`, `.take(n)`). Printing a `map` object shows `<map object at ...>`, not the values; wrap it in `list()` when you need a list.

### `any`, `all`, `sum`, `min` and `max`

These **consume** an iterable and return a single value.

`any` returns `True` if at least one item is truthy, `all` if every item is. Both short-circuit, stopping at the first item that decides the answer, so pairing them with a generator expression does no extra work. On an empty iterable, `any` is `False` and `all` is `True` (every item of nothing satisfies any condition):

```python
>>> any([]), all([])
(False, True)
>>> nums = [3, 8, 11]
>>> any(n > 10 for n in nums)
True
>>> all(n % 2 for n in nums)
False
```

`sum(iterable, start=0)` adds numbers. It refuses strings and tells you what to use instead, and on floats it uses compensated summation (since 3.12), so it is more accurate than a hand-written loop:

```python
>>> sum([0.1] * 10)
1.0
>>> sum(["a", "b"], "")
TypeError: sum() can't sum strings [use ''.join(seq) instead]
```

Adding the same ten values with `total += x` in a loop gives `0.9999999999999999`.

`min` and `max` take either several arguments or one iterable. With an iterable they accept a `key` function, the same idea as the `key` of `sorted` (Chapter 3), and a `default` for the empty case; without `default`, an empty iterable is an error:

```python
>>> words = ["kiwi", "fig", "banana"]
>>> max(words, key=len)
'banana'
>>> max([], default=None)
>>> max([])
ValueError: max() iterable argument is empty
```

`key` is how you find "the user with the highest age" without sorting: `max(users, key=lambda u: u["age"])`. `sorted(iterable)` also accepts any iterable and always returns a new list.

## Generators

A **generator function** is a function whose body contains `yield`. Calling it does not run the body; it returns a **generator object**, an iterator. Each `next()` runs the body until the next `yield`, hands out the yielded value, and freezes the function, local variables and position included, until the next call. When the body finishes, the generator raises `StopIteration`:

```python
>>> def countdown(n):
...     print("starting")
...     while n > 0:
...         yield n
...         n -= 1
...     print("done")
...
>>> gen = countdown(2)
>>> gen
<generator object countdown at 0x00000247AFAB0E10>
>>> next(gen)
starting
2
>>> next(gen)
1
>>> next(gen)
done
StopIteration
```

Note that `starting` was not printed by `countdown(2)`; it was printed by the first `next`. Nothing in a generator's body runs until something asks for a value.

Generators are the normal way to write iterators. Remove the two `print` calls and this four-line function does the job of the whole `Countdown` class from earlier: `list(countdown(3))` is `[3, 2, 1]`. To make a class re-iterable, write `__iter__` as a generator method; each call to `iter()` then returns a new generator with its own position:

```python
class Countdown:
    def __init__(self, start: int) -> None:
        self.start = start

    def __iter__(self):
        n = self.start
        while n > 0:
            yield n
            n -= 1


c = Countdown(2)
print(list(c), list(c))   # [2, 1] [2, 1]
```

A `return` statement in a generator ends it. It may carry a value, but that value is not yielded; it travels on the `StopIteration` exception, and `for` loops ignore it. The last section of the chapter shows where it is used.

> **Coming from JS/TS.** `def` with `yield` is `function*`, and calling it returns a generator object that is both an iterator and an iterable, exactly as in JavaScript. Python has no special syntax on the `def` line: the presence of `yield` anywhere in the body makes the function a generator function. Delete the last `yield` while refactoring and the function silently becomes an ordinary one.

### `yield from`

`yield from iterable` yields every value of another iterable, one by one. It is JavaScript's `yield*`. Its typical use is delegating to another generator, including recursively:

```python
>>> def flatten(items):
...     for item in items:
...         if isinstance(item, list):
...             yield from flatten(item)
...         else:
...             yield item
...
>>> list(flatten([1, [2, [3, 4]], 5]))
[1, 2, 3, 4, 5]
```

For plain values, `yield from xs` is shorthand for `for x in xs: yield x`. With generators it does more: it passes `send()`, `throw()` and `close()` through to the inner generator and returns its `return` value (see the last section).

### Generator expressions

A **generator expression** is a comprehension in parentheses (Chapter 3). It builds a generator without a `def`:

```python
>>> squares = (n * n for n in range(5))
>>> squares
<generator object <genexpr> at 0x00000247AFB70E40>
>>> sum(squares)
30
>>> sum(squares)
0
>>> sum(n * n for n in range(5))
30
```

When a generator expression is the only argument of a call, its own parentheses can be dropped, which is why `sum(n * n for n in range(5))` reads so naturally. With a second argument they are required: `sorted((n for n in nums), reverse=True)`.

The difference from a list comprehension is memory. A list holds every element at once; a generator holds only its current state:

```python
>>> import sys
>>> sys.getsizeof([n for n in range(1_000_000)])
8448728
>>> sys.getsizeof(n for n in range(1_000_000))
216
```

(`getsizeof` measures the list's array of pointers, not the integer objects it points to, so the real difference is even larger.) If you only loop once over the result, or feed it straight to `sum`, `any`, `max`, `"".join` or a `Counter`, use a generator expression. If you need `len`, indexing, several passes or a printable result, use a list.

One part of a generator expression runs immediately: the iterable of the *first* `for` clause is evaluated when the expression is created. Everything else, including the conditions and the expression itself, runs lazily:

```python
>>> gen = (x for x in 42)
TypeError: 'int' object is not iterable
>>> gen = (1 / d for d in [1, 0])
>>> next(gen)
1.0
>>> next(gen)
ZeroDivisionError: division by zero
```

The division by zero is reported only when that value is requested, which can be far away from the line that built the generator.

## Generator pipelines

Generators compose. Each stage takes an iterable, yields transformed items, and pulls from the stage before it only when the stage after it asks for a value. A chain of stages is a **pipeline** that processes one item at a time from end to end, so its memory use does not depend on the size of the input.

Here is a pipeline that reports server errors in an access log. The log has one request per line, plus the occasional malformed line:

```text
2026-11-02T09:14:03 GET /api/users 200 12
2026-11-02T09:14:04 GET /api/orders 500 230
2026-11-02T09:14:04 POST /api/orders 201 45
not a log line
2026-11-02T09:14:05 GET /api/orders 500 198
2026-11-02T09:14:07 GET /health 200 1
2026-11-02T09:14:09 GET /api/users 503 1200
```

Each stage is a small generator with one job:

```python
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path


def read_lines(path: Path) -> Iterator[str]:
    with path.open(encoding="utf-8") as f:
        for line in f:
            yield line.rstrip("\n")


def parse(lines: Iterable[str]) -> Iterator[dict]:
    for line in lines:
        parts = line.split()
        if len(parts) != 5:
            continue  # skip malformed lines
        _ts, method, path, status, ms = parts
        yield {
            "method": method,
            "path": path,
            "status": int(status),
            "ms": int(ms),
        }


def server_errors(records: Iterable[dict]) -> Iterator[dict]:
    return (r for r in records if r["status"] >= 500)


records = parse(read_lines(Path("access.log")))
counts = Counter(r["path"] for r in server_errors(records))
for path, n in counts.most_common():
    print(f"{n:>3}  {path}")
```

```text
  2  /api/orders
  1  /api/users
```

Nothing happens on the `records = ...` line: it only connects two generators. The work starts when `Counter` pulls from the generator expression, which pulls from `server_errors`, which pulls from `parse`, which pulls one line from the file. The file object is itself a lazy iterator over lines, so the same code handles a 7-line file and a 70 GB file in the same few kilobytes of memory. `server_errors` shows that a stage does not have to be a generator function: any function that returns an iterator fits.

You can watch the interleaving: if a generator prints `produce 0` and `produce 1` before yielding `0` and `1`, and a loop over `(n * 2 for n in ...)` prints `consume` and each value, the output alternates `produce 0`, `consume 0`, `produce 1`, `consume 2`. Each value travels through the whole pipeline before the next one is produced. Compare that with a chain of JavaScript array methods, where `.map` builds a complete intermediate array before `.filter` starts.

Two details of `read_lines` are worth noticing. The `with` block keeps the file open while the generator is suspended, and closes it when the generator finishes or is closed (Chapter 7 covers `with`). And the type hints use `Iterator[str]` for "a generator I return" and `Iterable[str]` for "anything you can loop over", the most permissive type each parameter can accept (Chapter 9).

## The `itertools` module

`itertools` is the standard library's toolbox of iterator building blocks, all lazy and implemented in C. Import what you need by name.

### Infinite iterators: `count`, `cycle`, `repeat`

`count(start=0, step=1)` counts forever, `cycle(iterable)` repeats a sequence forever, and `repeat(value, times=None)` yields the same value, forever unless `times` is given. Infinite iterators are only useful with something that stops them: `zip` with a finite input, `islice`, `takewhile` or a `break`:

```python
>>> from itertools import count, cycle, repeat, islice
>>> list(islice(count(10, 5), 3))
[10, 15, 20]
>>> list(zip("abc", count(1)))
[('a', 1), ('b', 2), ('c', 3)]
>>> list(islice(cycle("RGB"), 7))
['R', 'G', 'B', 'R', 'G', 'B', 'R']
>>> list(map(pow, range(4), repeat(2)))
[0, 1, 4, 9]
```

Never call `list()` on an infinite iterator. It does not raise an error; it allocates memory until the process is killed.

### Slicing iterators: `islice`

Iterators cannot be indexed or sliced (`gen[:3]` raises `TypeError: 'generator' object is not subscriptable`). `islice(iterable, stop)` and `islice(iterable, start, stop, step)` do the job lazily. Negative values are not allowed, because an iterator does not know where its end is:

```python
>>> from itertools import islice
>>> list(islice(range(100), 5))
[0, 1, 2, 3, 4]
>>> list(islice(range(100), 10, 20, 3))
[10, 13, 16, 19]
```

`islice(it, n)` is the Python spelling of JavaScript's `iterator.take(n)`. To skip the first `n` items, `islice(it, n, None)`.

### Joining and splitting: `chain`, `batched`, `pairwise`

`chain(*iterables)` iterates over several iterables one after another without building a combined list; `chain.from_iterable(iterable_of_iterables)` does the same when the iterables come from one iterable, which makes it the standard way to flatten one level:

```python
>>> from itertools import chain
>>> list(chain([1, 2], (3,), "ab"))
[1, 2, 3, 'a', 'b']
>>> list(chain.from_iterable([[1, 2], [3]]))
[1, 2, 3]
```

`batched(iterable, n)` (3.12) yields tuples of `n` items, with a shorter final batch. It is the tool for sending rows to a database or an API in chunks. Since 3.13, `strict=True` turns a short final batch into an error:

```python
>>> from itertools import batched
>>> list(batched(range(7), 3))
[(0, 1, 2), (3, 4, 5), (6,)]
>>> list(batched(range(7), 3, strict=True))
ValueError: batched(): incomplete batch
```

`pairwise(iterable)` (3.10) yields overlapping pairs of neighbours: `list(pairwise([1, 4, 9, 16]))` is `[(1, 4), (4, 9), (9, 16)]`, and `[b - a for a, b in pairwise(xs)]` gives the differences between consecutive values. `zip_longest(*iterables, fillvalue=None)` is `zip` that runs to the *longest* input and fills the gaps: `list(zip_longest("abc", [1], fillvalue=0))` is `[('a', 1), ('b', 0), ('c', 0)]`.

### Grouping: `groupby`

`groupby(iterable, key=None)` yields `(key, group)` pairs for **consecutive** runs of items with the same key. It does not collect equal keys from the whole input the way SQL's `GROUP BY` does, so unsorted input produces repeated keys:

```python
>>> from itertools import groupby
>>> words = ["apple", "avocado", "banana", "apricot"]
>>> for k, g in groupby(words, key=lambda w: w[0]):
...     print(k, list(g))
...
a ['apple', 'avocado']
b ['banana']
a ['apricot']
>>> for k, g in groupby(sorted(words), key=lambda w: w[0]):
...     print(k, list(g))
...
a ['apple', 'apricot', 'avocado']
b ['banana']
```

Sort by the same key you group by. The second trap is that each group `g` is an iterator that shares the underlying input with `groupby` itself. As soon as `groupby` moves to the next key, the previous group is gone, so consume each group inside the loop:

```python
>>> groups = list(groupby("aabbb"))
>>> [(k, list(g)) for k, g in groups]
[('a', []), ('b', [])]
>>> [(k, len(list(g))) for k, g in groupby("aabbb")]
[('a', 2), ('b', 3)]
```

When the input is not sorted and you don't want to sort it, a `defaultdict(list)` (Chapter 3) groups in one pass instead.

### Running totals: `accumulate`

`accumulate(iterable, func=operator.add, *, initial=None)` yields running results: running sums by default, or running anything with another two-argument function:

```python
>>> from itertools import accumulate
>>> import operator
>>> list(accumulate([1, 2, 3, 4]))
[1, 3, 6, 10]
>>> list(accumulate([3, 1, 4, 1, 5], max))
[3, 3, 4, 4, 5]
>>> list(accumulate([1, 2, 3, 4], operator.mul))
[1, 2, 6, 24]
```

With `initial=100`, the running sums of `[1, 2, 3]` become `[100, 101, 103, 106]`.

The `operator` module provides the operators as functions (`operator.add`, `operator.mul`, `operator.itemgetter`), which saves writing `lambda a, b: a * b`.

### Combinatorics: `product`, `permutations`, `combinations`

These replace nested loops over the same or several collections:

```python
>>> from itertools import product, permutations, combinations
>>> list(product("ab", [1, 2]))
[('a', 1), ('a', 2), ('b', 1), ('b', 2)]
>>> list(permutations([1, 2, 3], 2))
[(1, 2), (1, 3), (2, 1), (2, 3), (3, 1), (3, 2)]
>>> list(combinations([1, 2, 3, 4], 2))
[(1, 2), (1, 3), (1, 4), (2, 3), (2, 4), (3, 4)]
```

`product(a, b)` is the nested loop `for x in a: for y in b:`, and `product(xs, repeat=3)` is three nested loops over `xs`; `list(product([0, 1], repeat=2))` is `[(0, 0), (0, 1), (1, 0), (1, 1)]`. `permutations` cares about order, `combinations` does not; `combinations_with_replacement` allows an item to be picked more than once. They grow fast: `permutations(range(10))` yields 3,628,800 tuples, which is a reason to iterate over them lazily rather than call `list()`.

### Conditional slicing: `takewhile`, `dropwhile`

`takewhile(pred, it)` yields items while the predicate holds and stops at the first failure; `dropwhile(pred, it)` skips items while it holds and yields everything after. Unlike `filter`, both look at the predicate only until it first fails:

```python
>>> from itertools import takewhile, dropwhile
>>> nums = [1, 3, 5, 6, 7]
>>> list(takewhile(lambda n: n % 2, nums))
[1, 3, 5]
>>> list(dropwhile(lambda n: n % 2, nums))
[6, 7]
```

`filter` with the same predicate would give `[1, 3, 5, 7]`.

`takewhile` is how you stop an infinite iterator on a condition, and `dropwhile` how you skip a header block in a file.

### Splitting one iterator: `tee`

`tee(iterable, n=2)` returns `n` independent iterators over the same input, buffering values that one copy has seen and another has not. After calling `tee`, use only the copies; advancing the original behind their back makes them skip values:

`a, b = tee(iter([1, 2, 3]))` followed by `list(a), list(b)` gives `([1, 2, 3], [1, 2, 3])`; but if you call `next()` on the original iterator between `tee` and `list`, both lists come out as `[2, 3]`. If one copy is consumed completely before the other starts, as here, `tee` ends up buffering everything, and `list()` would have been simpler and faster. `tee` pays off when the copies advance roughly together. The remaining functions (`compress`, `filterfalse`, `starmap`, `combinations_with_replacement`) are less common; the module documentation also has a page of "recipes" built from these pieces.

### `functools.reduce`

`reduce(function, iterable, initial)` folds an iterable into one value, like JavaScript's `array.reduce`. Note the argument order: function first, then the iterable, then the optional initial value. Without an initial value, an empty input is an error:

```python
>>> from functools import reduce
>>> reduce(lambda acc, n: acc * n, [1, 2, 3, 4])
24
>>> reduce(lambda acc, n: acc * n, [], 1)
1
>>> reduce(lambda acc, n: acc * n, [])
TypeError: reduce() of empty iterable with no initial value
```

`reduce` lives in `functools`, not among the built-ins, because Python prefers named functions for the common folds: `sum`, `math.prod`, `min`, `max`, `any`, `all`, `"".join`, `Counter`. `math.prod([1, 2, 3, 4])` is `24` and says what it does. Reach for `reduce` only when none of them fits, and consider whether a plain loop with a named accumulator is clearer.

## Lazy evaluation and when it matters

Lazy iteration means values are computed when they are consumed, not when the iterator is created. It matters in three situations:

- **Memory.** A pipeline over a large file or a database cursor holds one item at a time. Building a list of every line first holds them all.
- **Infinite or unbounded sources.** `count()`, a stream of events, or "keep polling until the job finishes" can only be expressed lazily. `next(n for n in count(1) if n * n > 50)` is `8`: the first match of an infinite search.
- **Early exit.** `any`, `next`, `takewhile` and `break` stop pulling as soon as they have the answer, so work that would have been done for later items is never done.

For a list of a few thousand items, none of this matters, and a list is easier to debug, print and reuse. Laziness is a tool for large or unbounded data, not a style rule.

### Pitfall: the iterator was already exhausted

A function that walks its argument twice works with a list and quietly breaks with a generator:

```python
>>> def stats(values):
...     return min(values), max(values)
...
>>> stats([3, 1, 2])
(1, 3)
>>> stats(n for n in [3, 1, 2])
ValueError: max() iterable argument is empty
```

`min` consumed the generator, so `max` received nothing. The bug can be quieter than this: `sum` of an exhausted iterator is `0`, and a second loop simply does not run. Either call `values = list(values)` at the top of the function, or annotate the parameter as a collection type (`Sequence[int]`, Chapter 9) so the type checker rejects generators.

Related traps: a generator object is always truthy, even when it will produce nothing, so `if gen:` does not test for emptiness; and `len(gen)` raises `TypeError: object of type 'generator' has no len()`.

### Pitfall: the generator never runs

Because calling a generator function only creates a generator, a generator used for its side effects does nothing unless someone iterates over it:

```python
>>> def save_all(items):
...     for item in items:
...         print("saving", item)
...         yield item
...
>>> save_all([1, 2])
<generator object save_all at 0x0000026CC1AA0130>
>>> for _ in save_all([1, 2]): pass
...
saving 1
saving 2
```

The first call saved nothing and raised no error. This is how a stray `yield` (often added for debugging, or left over from a refactor) turns a working function into a no-op. If a function exists for its side effects, it should not be a generator.

### Pitfall: errors arrive late

Code at the top of a generator function, such as argument validation, runs on the first `next()`, not when the function is called. The error then appears wherever the generator is first consumed. The fix is to split the function: an ordinary function validates eagerly and returns a generator built by a helper:

```python
from collections.abc import Iterable, Iterator
from itertools import islice


def chunks[T](
    items: Iterable[T], size: int
) -> Iterator[tuple[T, ...]]:
    if size <= 0:
        raise ValueError("size must be positive")
    return _chunks(items, size)


def _chunks[T](
    items: Iterable[T], size: int
) -> Iterator[tuple[T, ...]]:
    it = iter(items)
    while batch := tuple(islice(it, size)):
        yield batch
```

Now `chunks(range(5), 0)` raises `ValueError` at the call, while still accepting any iterable (lists, generators, files). Because `chunks` contains no `yield`, it is an ordinary function.

### Pitfall: the source changes underneath

A lazy iterator reads from its source as it goes. After `data = [1, 2, 3]` and `gen = (n * 10 for n in data)`, a `data.append(4)` before consumption makes `list(gen)` return `[10, 20, 30, 40]`. Rebinding the name (`data = [7, 8, 9]`) would change nothing, because the generator already holds the original list. Changing the size of a dict or set while iterating over it directly is caught at run time: adding keys inside `for k in d:` raises `RuntimeError: dictionary changed size during iteration`. Iterate over a copy, `for k in list(d):`, when you need to modify the dict in the loop.

## Sending values into generators

This section is advanced and you can skip it on a first reading. Modern code uses these features mostly through libraries: `contextlib.contextmanager` (Chapter 7) is built on them, and async generators (Chapter 14) extend the same model to `async for`.

### `send`

`yield` is an expression as well as a statement. `gen.send(value)` resumes the generator and makes the paused `yield` evaluate to `value`; `next(gen)` is the same as `gen.send(None)`. That makes a generator a small stateful object that receives inputs and produces outputs:

```python
>>> def running_average():
...     total = count = 0
...     average = None
...     while True:
...         value = yield average
...         total += value
...         count += 1
...         average = total / count
...
>>> avg = running_average()
>>> next(avg)
>>> avg.send(10)
10.0
>>> avg.send(20)
15.0
>>> avg.send(60)
30.0
```

The first `next(avg)` **primes** the generator: it runs the body up to the first `yield`, which yields `None`, so the REPL shows nothing. Only a paused generator has a `yield` to receive a value; sending a value to a new one fails with `TypeError: can't send non-None value to a just-started generator`. In new code, a class with a method (Chapter 6) or a closure (Chapter 4) is usually a clearer way to keep this kind of state.

### `throw` and `close`

`gen.throw(exc)` raises an exception inside the generator at the paused `yield`; the generator may catch it and continue. `gen.close()` throws `GeneratorExit` at the paused `yield` so that `finally` blocks and `with` blocks inside the generator run. A closed generator is finished:

```python
>>> def worker():
...     try:
...         while True:
...             yield "working"
...     finally:
...         print("cleaning up")
...
>>> w = worker()
>>> next(w)
'working'
>>> w.close()
cleaning up
```

A further `next(w)` raises `StopIteration`. CPython also closes a generator when it is garbage-collected, which is why the file in `read_lines` gets closed even if the consumer stops early. "Eventually" is not a guarantee you want for scarce resources, though: if a consumer may abandon a generator that holds one, close the generator explicitly, or let `contextlib.closing` (Chapter 7) do it.

### Return values and `yield from`

`return value` in a generator attaches `value` to the `StopIteration` that ends it. A `for` loop discards it, but `yield from` hands it back as the value of the `yield from` expression, which lets a generator delegate part of its work to a sub-generator and get a result back:

```python
>>> def read_header():
...     yield "header"
...     return 42
...
>>> def read_file():
...     size = yield from read_header()
...     yield f"body ({size} bytes)"
...
>>> list(read_file())
['header', 'body (42 bytes)']
```

This mechanism is how `asyncio` coroutines were built before `async` and `await` existed, and conceptually it is still how they work (Chapter 14).

Finally, don't raise `StopIteration` yourself inside a generator to end it; use `return`. Since Python 3.7 a `StopIteration` that escapes a generator body is converted to `RuntimeError: generator raised StopIteration`, so that a stray `next()` on an exhausted inner iterator cannot silently end the outer generator.

## Mental model checklist

- `iter(x)` gets an iterator; `next(it)` gets a value; `StopIteration` means "no more". Every `for` loop is this.
- An iterable can produce iterators; an iterator produces values and is its own iterable.
- Iterators are one-shot: they never rewind, and an exhausted one silently yields nothing.
- `zip`, `enumerate`, `reversed`, `map`, `filter`, generator expressions and everything in `itertools` are lazy.
- Calling a generator function runs nothing; the body runs one `yield` at a time as values are requested.
- A pipeline of generators handles one item at a time, so memory does not grow with the input.
- `groupby` groups consecutive items only; sort by the same key first.
- Laziness moves errors and side effects to the moment of consumption.

## Key takeaways

- The iteration protocol is `__iter__` plus `__next__` raising `StopIteration`; JavaScript's `Symbol.iterator` and `{ value, done }` are the same idea with a different end signal.
- Write iterators as generator functions; write a class's `__iter__` as a generator to make it re-iterable.
- Use `zip(..., strict=True)` whenever the inputs must have the same length, and `next(it, default)` to take the first item safely.
- Prefer comprehensions and generator expressions over `map` and `filter` with `lambda`; prefer `sum`, `max`, `any`, `all` and `math.prod` over `functools.reduce`.
- Use a generator expression when the result is consumed once; use a list when you need `len`, indexing, printing or several passes.
- Know the `itertools` toolbox: `islice`, `chain`, `batched`, `pairwise`, `groupby`, `accumulate`, `product`, `permutations`, `combinations`, `takewhile`, `dropwhile`, `tee`.
- The common laziness bugs are exhausted iterators, generators that never run, late errors and changes to the source; materialise with `list()` when in doubt.
- `send`, `throw`, `close` and `return` values exist mainly to support context managers and coroutines; ordinary code rarely calls them directly.

## Review Questions

1. Which two built-in functions make up the iteration protocol, which dunder methods do they call, and how does an iterator signal that it is finished?
2. Rewrite `for x in items: print(x)` using `iter`, `next`, `while` and `try`.
3. What is the difference between an iterable and an iterator? Is a list an iterator? Is a generator an iterable?
4. What do `iter(it) is it` and `iter(nums) is nums` evaluate to when `nums` is a list and `it = iter(nums)`?
5. How does a JavaScript iterator signal the end of iteration, and how does that differ from Python?
6. After `squares = map(lambda n: n * n, [1, 2, 3])`, what does `print(list(squares), list(squares))` print?
7. After `it = iter([1, 2, 3, 4])`, what are `3 in it` and then `list(it)`?
8. Why can you loop over the same `range(3)` object twice but not over the same `zip` object?
9. What does `list(zip("abc", [1, 2]))` return, and what changes with `strict=True`?
10. How do you turn `[("a", 1), ("b", 2)]` into `("a", "b")` and `(1, 2)` in one line?
11. Why does `reversed(n for n in range(3))` fail, and how do you reverse the values of an iterator?
12. What are `any([])` and `all([])`, and why?
13. What do `max(["kiwi", "fig", "banana"], key=len)` and `max([], default=0)` return? What does `max([])` do?
14. What is `sum([0.1] * 10)` on Python 3.15, and how does it differ from adding the values in a `for` loop?
15. What does this print, and in what order?

    ```python
    def gen():
        print("A")
        yield 1
        print("B")

    g = gen()
    print("C")
    print(next(g))
    ```

16. Find the bug. The function should return the difference between the largest and the smallest value, but the call fails:

    ```python
    def spread(values):
        return max(values) - min(values)

    spread(x for x in [4, 9, 1])
    ```

17. Write a generator function `chunks_of(text, n)` that yields consecutive slices of `text` of length `n` (the last one may be shorter). Which `itertools` function does nearly the same for any iterable?
18. What does `yield from` do, and what is its JavaScript equivalent?
19. What is the difference between `[n * n for n in range(10**6)]` and `(n * n for n in range(10**6))`, and when would you choose each?
20. Which part of a generator expression is evaluated immediately? What happens on the line `gen = (1 / d for d in [1, 0])`?
21. In the log pipeline in this chapter, when is the first line of the file read?
22. What does `for k, g in groupby("aabaa"): print(k, len(list(g)))` print?
23. Find the bug: `[(k, list(g)) for k, g in list(groupby(sorted(data)))]` produces empty groups.
24. Use `itertools` to get the first five even squares from `count(1)` lazily.
25. What do `list(pairwise([1, 4, 9, 16]))` and `list(batched(range(5), 2))` return? What does `batched(range(5), 2, strict=True)` do when consumed?
26. Rewrite `reduce(lambda acc, n: acc * n, nums, 1)` with a standard library function that names the operation. What does `reduce` do on an empty list without an initial value?
27. Find the bug. Nothing is ever written to the log:

    ```python
    def log_all(events):
        for e in events:
            print("event", e)
            yield e

    log_all(["start", "stop"])
    ```

28. A generator function validates its argument in the first line of its body, but the `TypeError` appears in a different module, much later. Why, and how do you fix it?
29. What does `next(gen)` before the first `gen.send(10)` do in a generator that uses `value = yield result`, and what happens if you skip it?
30. What does `gen.close()` do to a generator paused inside a `try` block with a `finally` clause?
