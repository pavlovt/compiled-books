# Collections

Python ships four general-purpose collections as built-in types: `list`, `tuple`, `dict` and `set`, plus the immutable `frozenset` and, new in 3.15, `frozendict`. They cover nearly everything you would use arrays, objects, `Map` and `Set` for in JavaScript. This chapter shows how each one behaves and what its operations cost, the syntax that builds and takes them apart (comprehensions, unpacking, pattern matching), the aliasing and copying rules that cause most collection bugs, sorting, and the specialised containers in the `collections` module.

All results in this chapter were produced by CPython 3.15.2. Short examples are shown as REPL sessions.

## Lists

A `list` is an ordered, mutable sequence of references to objects of any type. Underneath it is a dynamic array, like a JavaScript array: a block of pointers that grows by over-allocating, so appending is cheap on average.

```python
>>> nums = [3, 1, 4]
>>> nums.append(1)
>>> nums.extend([5, 9])
>>> nums.insert(0, 2)
>>> nums
[2, 3, 1, 4, 1, 5, 9]
>>> len(nums), nums[0], nums[-1]
(7, 2, 9)
>>> nums.pop(), nums.pop(0)
(9, 2)
>>> nums.remove(1)
>>> nums
[3, 4, 1, 5]
>>> nums.index(5), nums.count(1), 4 in nums
(3, 1, True)
```

`remove` deletes the first matching value; `pop()` removes and returns the last item and `pop(i)` the item at index `i`. `index` raises `ValueError` when the value is missing, and an index out of range raises `IndexError`; nothing ever quietly returns `undefined`.

Slicing works as it does on strings (Chapter 2), always returns a new list, and on the left of an assignment replaces a range in place. `del` removes an item or a slice:

```python
>>> nums = [0, 1, 2, 3, 4]
>>> nums[::2], nums[-2:]
([0, 2, 4], [3, 4])
>>> nums[1:3] = ["a"]
>>> nums
[0, 'a', 3, 4]
>>> del nums[0]
>>> nums
['a', 3, 4]
```

The cost of list operations follows from the array layout. Indexing, `len`, `append` and `pop()` from the end are O(1) (`append` amortised). `insert(0, x)`, `pop(0)` and `del` near the front are O(n), because every later pointer moves. `x in lst`, `index`, `count` and `remove` are O(n) linear scans. Slicing and copying are O(k) in the number of items copied.

> **Coming from JS/TS.** `push` is `append`, `concat` is `+` or `extend`, `a.length` is `len(a)`, and `a.at(-1)` is `a[-1]`. The biggest habit to unlearn: methods that mutate a list return `None`, not the list or its new length. `nums = nums.append(4)` leaves you with `nums` set to `None`. List methods also never take callbacks; `map`, `filter` and `reduce` are replaced by comprehensions (below).

`[0] * 3` is `[0, 0, 0]` and `[1, 2] * 2` is `[1, 2, 1, 2]`. Repetition copies references, not objects, which matters as soon as the item is mutable (see "Copying and aliasing").

## Tuples

A `tuple` is an ordered, **immutable** sequence. It supports indexing, slicing, `len`, `in`, `count` and `index`, and nothing that changes it. The comma makes a tuple, not the parentheses; the parentheses are only needed where the comma would mean something else, such as inside a call:

```python
>>> point = 3, 4
>>> point
(3, 4)
>>> type(()), (1), (1,)
(<class 'tuple'>, 1, (1,))
```

`(1)` is just the integer `1` in parentheses; a one-element tuple needs a trailing comma, `(1,)`. A stray trailing comma also creates tuples by accident: `x = 1,` makes `x` the tuple `(1,)`.

Use a tuple for a fixed-size record whose positions have meanings, such as a coordinate, a `(key, value)` pair or several values returned from a function. Use a list for a variable number of items of the same kind. Tuples are **hashable** when everything inside them is hashable, so they can be dictionary keys and set members, which lists cannot be:

```python
>>> distances = {("SOF", "LHR"): 2020}
>>> distances[("SOF", "LHR")]
2020
>>> hash([1, 2])
TypeError: unhashable type: 'list'
```

Using a list as a key fails for the same reason, with a more specific message: `{[1, 2]: "x"}` raises `TypeError: cannot use 'list' as a dict key (unhashable type: 'list')`.

Immutability is shallow. A tuple holds references; if one of them points at a list, the list can still change. That produces one of Python's strangest error messages:

```python
>>> t = (1, [2])
>>> t[1] += [3]
TypeError: 'tuple' object does not support item assignment
>>> t
(1, [2, 3])
```

`t[1] += [3]` first extends the list in place (that succeeds) and then tries to store the result back into `t[1]` (that fails). Write `t[1].append(3)` or, better, don't put mutable objects in tuples you treat as values.

> **Coming from JS/TS.** TypeScript's tuple types (`[number, number]`) are ordinary arrays with a compile-time length. A Python tuple is a different runtime type that really cannot be changed, and it compares and hashes by value: `(1, 2) == (1, 2)` is `True` and both are the same dictionary key.

## Dictionaries

A `dict` maps hashable keys to values. It is a hash table: getting, setting, deleting and `in` on keys are O(1) on average. Since Python 3.7 the language **guarantees insertion order**: iteration returns keys in the order they were first inserted, and updating an existing key does not move it.

```python
>>> user = {"name": "Ada", "langs": ["en"]}
>>> user["age"] = 36
>>> user["name"], len(user), "age" in user
('Ada', 3, True)
>>> list(user)
['name', 'langs', 'age']
>>> user["email"]
KeyError: 'email'
```

Reading a missing key with `[]` raises `KeyError`. When a missing key is normal, use one of the methods that take a default:

```python
>>> d = {"a": 1}
>>> d.get("z"), d.get("z", 0)
(None, 0)
>>> d.setdefault("tags", [])
[]
>>> d
{'a': 1, 'tags': []}
>>> d.pop("a"), d.pop("missing", None)
(1, None)
```

- `get(key, default=None)` reads without raising and without changing the dict.
- `setdefault(key, default)` returns the value if the key exists; otherwise it inserts `default` and returns it. `d.setdefault(k, []).append(x)` is the classic one-liner for grouping, though `defaultdict` (below) reads better.
- `pop(key[, default])` removes and returns; `popitem()` removes and returns the last inserted pair; `del d[key]` removes without returning.

Keys can be any hashable object: strings, numbers, tuples, `frozenset`s, `None`, enum members, your own immutable classes. Keys that are equal and have equal hashes are the same key, so `1`, `1.0` and `True` collide:

```python
>>> {1: "a", 1.0: "b", True: "c"}
{1: 'c'}
```

### Merging

`|` merges two dicts into a new one and `|=` updates in place (both since 3.9). On duplicate keys the right-hand side wins, and the left-hand side's key order is kept. `update` is the method form of `|=` (and also accepts keyword arguments such as `d.update(port=8080)`, which `|=` does not), and `**` unpacking in a dict literal does the same job as JavaScript's object spread:

```python
>>> defaults = {"host": "localhost", "port": 80}
>>> defaults | {"port": 8080}
{'host': 'localhost', 'port': 8080}
>>> {**defaults, "debug": True}
{'host': 'localhost', 'port': 80, 'debug': True}
```

### Iteration and views

Iterating over a dict yields its keys. `keys()`, `values()` and `items()` return **views**: lightweight, live objects that reflect later changes to the dict, not copies. Key views behave like sets, and item views do too when all values in the dict are hashable (`{"a": [1]}.items() & {("a", 1)}` raises `TypeError`):

```python
>>> prices = {"tea": 3, "coffee": 4}
>>> for name, price in prices.items():
...     print(name, price)
...
tea 3
coffee 4
>>> keys = prices.keys()
>>> prices["cake"] = 5
>>> keys
dict_keys(['tea', 'coffee', 'cake'])
>>> keys & {"cake", "pie"}
{'cake'}
```

You cannot add or remove keys while iterating over a dict or one of its views; Python detects it and raises `RuntimeError: dictionary changed size during iteration`. Iterate over a snapshot instead, `for k in list(d):`, or build a new dict with a comprehension.

Two dicts are equal when they have the same key-value pairs, regardless of order: `{"a": 1, "b": 2} == {"b": 2, "a": 1}` is `True`.

> **Coming from JS/TS.** A dict is closer to `Map` than to a plain object: keys keep their types (`1` and `"1"` are different keys), any hashable value can be a key, and there is no prototype, so no inherited keys like `toString`. Unlike either, there is no dot access: `user.name` is an `AttributeError`; write `user["name"]`. JSON objects decode to dicts, and the insertion-order guarantee means a round trip keeps the key order.

## Sets and frozensets

A `set` is an unordered collection of unique hashable objects. Membership tests, adding and removing are O(1) on average, which makes `x in some_set` the right tool when you test membership in a loop; `x in some_list` scans the list every time.

```python
>>> a = {1, 2, 3}
>>> b = {3, 4}
>>> a | b, a & b, a - b, a ^ b
({1, 2, 3, 4}, {3}, {1, 2}, {1, 2, 4})
>>> {1, 2} <= a
True
>>> a.add(5)
>>> a.discard(10)
>>> a.remove(10)
KeyError: 10
```

The operators are union, intersection, difference and symmetric difference; `<=` and `<` test subset and proper subset. The method forms (`a.union(xs)`, `a.issubset(xs)`) accept any iterable, where the operators require sets. `discard` ignores a missing item; `remove` raises.

`{}` is an empty **dict**; the empty set is `set()`. Iteration order is not defined: small integers often come out sorted because an integer hashes to itself, while strings come out in a different order on each run because string hashing is randomised per process. Never rely on the order of a set; sort it when you display it.

`frozenset` is the immutable, hashable version. Use it when a set must be a dict key or a member of another set:

```python
>>> hash({1, 2})
TypeError: unhashable type: 'set'
>>> {frozenset({1, 2}): "pair"}
{frozenset({1, 2}): 'pair'}
>>> frozenset({1, 2}) == {1, 2}
True
```

The idiomatic way to remove duplicates from a list while keeping the first occurrence of each, in order, uses a dict, because dicts keep order and sets don't: `list(dict.fromkeys(items))`.

## frozendict (new in 3.15)

Python 3.15 adds `frozendict` as a built-in type (PEP 814): an immutable mapping that is hashable when its values are. It is built like a dict and reads like a dict, but has no mutating methods at all:

```python
>>> cfg = frozendict(host="localhost", port=8080)
>>> cfg
frozendict({'host': 'localhost', 'port': 8080})
>>> cfg["port"], cfg.get("debug", False)
(8080, False)
>>> cfg.pop("port")
AttributeError: 'frozendict' object has no attribute 'pop'
>>> {cfg: "primary"}[cfg]
'primary'
```

Assigning to a key, `cfg["port"] = 9000`, raises `TypeError: 'frozendict' object does not support item assignment`, and `del cfg["port"]` raises a matching `TypeError` about item deletion. Its public methods are `copy`, `fromkeys`, `get`, `items`, `keys` and `values`. Equality with a dict compares contents, and like a dict it keeps insertion order but compares equal regardless of order. `|` returns a new `frozendict`, so `|=` on a name holding a `frozendict` rebinds the name to a new object rather than changing the old one:

```python
>>> cfg == {"port": 8080, "host": "localhost"}
True
>>> cfg | {"port": 9000}
frozendict({'host': 'localhost', 'port': 9000})
>>> isinstance(cfg, dict)
False
```

Two details to know. `frozendict` is **not a subclass of `dict`**, so `isinstance(x, dict)` checks reject it; check for `collections.abc.Mapping` when a function should accept any read-only mapping. And, as with a tuple, the hash needs hashable contents: `hash(frozendict(a=[1]))` raises `TypeError: unhashable type: 'list'`. Use `frozendict` for constants, default configuration, cache keys and anything shared between threads that must not change.

## Choosing a collection

The costs below are average cases from the CPython documentation's time-complexity notes:

```text
operation          list     tuple   dict      set
index / key get    O(1)     O(1)    O(1)      -
x in c             O(n)     O(n)    O(1) key  O(1)
append / add       O(1)*    -       O(1)      O(1)
insert/pop at 0    O(n)     -       -         -
delete             O(n)     -       O(1)      O(1)
* amortised
```

A rule of thumb:

- **list**: an ordered, growing sequence of similar items. The default.
- **tuple**: a fixed record, a function's multiple return values, or a sequence that must be hashable.
- **dict**: lookup by key, counting, grouping, JSON-shaped data.
- **set**: uniqueness and fast membership tests; set algebra.
- **frozenset** and **frozendict**: the same as set and dict when the value must not change or must be hashable.
- **deque** (below): a queue, where you add or remove at both ends.

## Comprehensions and generator expressions

A **comprehension** builds a collection from an iterable in one expression. It replaces most uses of `map` and `filter`, and most loops whose only job is to fill a container:

```python
>>> words = ["apple", "kiwi", "banana", "fig"]
>>> [w.upper() for w in words if len(w) > 3]
['APPLE', 'KIWI', 'BANANA']
>>> {w: len(w) for w in words}
{'apple': 5, 'kiwi': 4, 'banana': 6, 'fig': 3}
>>> {len(w) for w in words}
{3, 4, 5, 6}
```

Brackets give a list, braces with `key: value` a dict, braces with a single expression a set. The `if` at the end filters. To choose between two outputs instead, put a conditional expression at the front: `["even" if n % 2 == 0 else "odd" for n in range(3)]` gives `['even', 'odd', 'even']`.

Several `for` clauses nest in the order you would write the loops, outermost first:

```python
>>> [(x, y) for x in range(2) for y in "ab"]
[(0, 'a'), (0, 'b'), (1, 'a'), (1, 'b')]
>>> [[r * c for c in range(3)] for r in range(3)]
[[0, 0, 0], [0, 1, 2], [0, 2, 4]]
```

The first is a flat list of pairs; the second, a comprehension inside a comprehension, builds a list of rows. Once a comprehension needs two `for` clauses *and* conditions, or does not fit on a couple of lines, a plain loop is usually clearer.

The loop variable of a comprehension is local to it and does not leak, unlike a `for` loop's variable. The exception is an assignment expression, which deliberately binds in the enclosing scope:

```python
>>> [n for n in range(3)]
[0, 1, 2]
>>> n
NameError: name 'n' is not defined
>>> [(sq := n * n) for n in range(3)]
[0, 1, 4]
>>> sq
4
```

With parentheses instead of brackets you get a **generator expression**. It builds nothing up front: it produces items one at a time as something consumes it, so it uses constant memory however long the input is. When it is the only argument to a function, the extra parentheses can be dropped:

```python
>>> squares = (n * n for n in range(4))
>>> type(squares)
<class 'generator'>
>>> sum(squares)
14
>>> sum(squares)
0
>>> max(len(w) for w in words)
6
```

A generator can be consumed only once; the second `sum` sees an exhausted generator and adds nothing. Use a generator expression when the result goes straight into `sum`, `min`, `max`, `any`, `all`, `"".join` or a `for` loop; use a list comprehension when you need to index the result, take its length or iterate over it twice. There is no tuple comprehension: `(x for x in ...)` is a generator, and `tuple(x for x in ...)` builds a tuple. Chapter 5 covers generators in depth.

> **Coming from JS/TS.** `words.filter(w => w.length > 3).map(w => w.toUpperCase())` becomes one comprehension with the transform first and the filter last. `Object.fromEntries(words.map(w => [w, w.length]))` becomes a dict comprehension. JavaScript arrays have no lazy equivalent of a generator expression; iterator helpers are the closest thing.

## Unpacking

Any iterable can be **unpacked** into several names in one assignment. The number of names must match the number of items, unless one name is starred:

```python
>>> x, y = 3, 4
>>> x, y = y, x
>>> x, y
(4, 3)
>>> first, *rest = "hello"
>>> first, rest
('h', ['e', 'l', 'l', 'o'])
>>> head, *middle, tail = [1, 2, 3, 4, 5]
>>> middle, tail
([2, 3, 4], 5)
>>> a, b = [1, 2, 3]
ValueError: too many values to unpack (expected 2, got 3)
```

`x, y = y, x` swaps without a temporary: the right side builds a tuple first, then the tuple is unpacked. The starred name always receives a **list**, possibly empty; only one star is allowed per level. Unpacking also nests, and it works anywhere a name is bound, which is why loops over pairs read so well:

```python
>>> name, (lat, lon) = "Sofia", (42.7, 23.3)
>>> lon
23.3
>>> for i, (k, v) in enumerate({"a": 1}.items()):
...     print(i, k, v)
...
0 a 1
```

Use `_` for a value you don't need: `_, ext = "photo.jpg".rsplit(".", 1)`.

In literals, `*` spreads any iterable into a list, tuple or set, and `**` spreads a mapping into a dict:

```python
>>> [*range(3), *"ab"]
[0, 1, 2, 'a', 'b']
>>> {*[1, 2], *(2, 3)}
{1, 2, 3}
>>> {**{"a": 1}, "b": 2, **{"a": 3}}
{'a': 3, 'b': 2}
```

In a dict literal later entries win, exactly as in a JavaScript object literal. The same `*` and `**` in function calls and parameter lists are covered in Chapter 4.

> **Coming from JS/TS.** `const [first, ...rest] = s` is `first, *rest = s`, and `{...a, ...b}` is `{**a, **b}`. Python has no object destructuring with names (`const {name} = user`); for dicts, use pattern matching (below) or plain indexing. Unpacking a wrong number of items is an error, never a silent `undefined`.

## Copying and aliasing

Assignment never copies (Chapter 2). Two names bound to the same list see each other's changes, and so do two containers holding the same inner object. A **shallow copy** makes a new outer container that holds the *same* inner objects; a **deep copy** recursively copies the inner objects too:

```python
>>> import copy
>>> grid = [[1, 2], [3]]
>>> shallow = grid.copy()
>>> deep = copy.deepcopy(grid)
>>> grid[0].append(9)
>>> shallow, deep
([[1, 2, 9], [3]], [[1, 2], [3]])
>>> shallow is grid, shallow[0] is grid[0]
(False, True)
```

All the everyday copying idioms are shallow: `lst.copy()`, `lst[:]`, `list(lst)`, `d.copy()`, `dict(d)`, `{**d}`, `set(s)` and `copy.copy(x)`. Use `copy.deepcopy` when nested mutable data must be independent. It handles shared references and cycles correctly, and it is slow on large structures; often the better design is to build new data instead of copying and then changing old data.

> **Coming from JS/TS.** `[...arr]` and `{...obj}` are shallow copies, like `list(arr)` and `{**obj}`. `copy.deepcopy` plays the role of `structuredClone` and handles class instances too (unless a class overrides copying), though open files, locks, sockets, generators and tracebacks raise `TypeError`, and modules, functions and classes are returned unchanged.

### Sharp edges

The best known aliasing trap is building a grid by repetition:

```python
>>> board = [[0] * 3] * 3
>>> board[0][0] = 1
>>> board
[[1, 0, 0], [1, 0, 0], [1, 0, 0]]
>>> board[0] is board[1]
True
```

`[0] * 3` is fine, because the zeros are immutable. The outer `* 3` repeats a reference to that *one* inner list three times, so every row is the same object. Build each row separately with a comprehension: `[[0] * 3 for _ in range(3)]`.

The second trap is that `+=` on a list mutates it in place, while `a = a + b` builds a new list. They differ as soon as there is a second name:

```python
>>> a = [1]
>>> b = a
>>> a += [2]
>>> b
[1, 2]
>>> a = a + [3]
>>> a, b
([1, 2, 3], [1, 2])
```

`+=` on a list calls `extend` and keeps the identity; on a tuple or string, which cannot change, it creates a new object. The third trap, a mutable default argument shared between calls, is the same mechanism in a function signature, and Chapter 4 covers it.

## Sorting

There are two ways to sort. The built-in `sorted(iterable)` accepts any iterable and returns a **new list**. The method `list.sort()` sorts a list **in place** and returns `None`:

```python
>>> nums = [3, 1, 2]
>>> sorted(nums), nums
([1, 2, 3], [3, 1, 2])
>>> print(nums.sort())
None
>>> nums
[1, 2, 3]
>>> sorted("cab"), sorted({"b": 1, "a": 2})
(['a', 'b', 'c'], ['a', 'b'])
```

Both take two keyword arguments. `reverse=True` sorts in descending order. `key` is a function called **once per item**; the items are ordered by the values it returns:

```python
>>> fruit = ["banana", "apple", "Cherry"]
>>> sorted(fruit)
['Cherry', 'apple', 'banana']
>>> sorted(fruit, key=str.casefold)
['apple', 'banana', 'Cherry']
>>> sorted(["bb", "a", "ccc", "dd"], key=len)
['a', 'bb', 'dd', 'ccc']
```

The sort is **stable**: items with equal keys keep their original order, which is why `"bb"` stays before `"dd"`. To sort by several fields, return a tuple from the key, since tuples compare element by element. To reverse one numeric field and not another, negate it:

```python
>>> rows = [("ann", 31), ("bob", 25), ("cy", 31)]
>>> sorted(rows, key=lambda r: (-r[1], r[0]))
[('ann', 31), ('cy', 31), ('bob', 25)]
>>> from operator import itemgetter
>>> sorted(rows, key=itemgetter(1))
[('bob', 25), ('ann', 31), ('cy', 31)]
```

`operator.itemgetter(1)` is a ready-made `lambda r: r[1]`; `operator.attrgetter("name")` does the same for attributes. When a field cannot be negated, such as a string you want in descending order, use stability: sort by the secondary key first, then by the primary key.

`min` and `max` take the same `key`, plus a `default` for an empty input, without which they raise `ValueError`:

```python
>>> max(rows, key=itemgetter(1))
('ann', 31)
>>> min([], default=None)
>>> max([])
ValueError: max() iterable argument is empty
```

Sorting a list that mixes types that cannot be ordered, such as `[3, "a"]`, raises `TypeError` (Chapter 2). The sort algorithm is O(n log n), and close to O(n) on data that is already mostly sorted.

> **Coming from JS/TS.** `Array.prototype.sort` with no comparator converts items to strings, so `[10, 9, 1].sort()` gives `[1, 10, 9]`. Python compares the values themselves, so numbers sort numerically. Python uses a key function instead of a two-argument comparator; if you have a comparator, wrap it with `functools.cmp_to_key`. JavaScript's `toSorted` is Python's `sorted`.

## The collections module

The `collections` module has specialised containers for jobs that come up constantly. All of them are imported from `collections`:

```python
from collections import (
    ChainMap, Counter, defaultdict, deque, namedtuple,
)
```

### Counter

`Counter` is a dict subclass that counts hashable items. A missing key counts as zero instead of raising:

```python
>>> c = Counter("mississippi")
>>> c
Counter({'i': 4, 's': 4, 'p': 2, 'm': 1})
>>> c.most_common(2)
[('i', 4), ('s', 4)]
>>> c["z"]
0
>>> c.update(["m", "m"])
>>> c["m"], c.total()
(3, 13)
>>> Counter(a=3, b=1) - Counter(a=1, b=2)
Counter({'a': 2})
```

`update` adds counts (it does not replace them as `dict.update` would), `total()` sums them, and both `+` and `-` combine counters while dropping results that are zero or negative. Counting words in a file is `Counter(text.split())`.

### defaultdict

A `defaultdict` calls a factory to create the value for a missing key on first access. It is the clean way to group items:

```python
>>> by_len = defaultdict(list)
>>> for w in ["fig", "kiwi", "pea", "plum"]:
...     by_len[len(w)].append(w)
...
>>> dict(by_len)
{3: ['fig', 'pea'], 4: ['kiwi', 'plum']}
```

The factory is any zero-argument callable: `list`, `set`, `int` (for counting, starting at `0`) or a `lambda`. Note what triggers it: `by_len[7]` *inserts* the key `7` with an empty list even when you only meant to read it. `in` and `get` don't trigger the factory, so use them when checking. Convert to a plain dict with `dict(by_len)` before handing the result to code that should get `KeyError` for missing keys.

### deque

A `deque` ("deck") is a double-ended queue: appending and popping at **either** end are O(1), where `list.pop(0)` and `list.insert(0, x)` are O(n). Indexing into the middle is O(n), so it is not a list replacement, but it is the right type for queues, breadth-first search and sliding windows. With `maxlen`, it drops items from the opposite end when full, which gives a "last N items" buffer for free:

```python
>>> recent = deque([1, 2, 3], maxlen=3)
>>> recent.append(4)
>>> recent
deque([2, 3, 4], maxlen=3)
>>> recent.appendleft(0)
>>> recent
deque([0, 2, 3], maxlen=3)
>>> recent.popleft(), recent.pop()
(0, 3)
```

`rotate(n)` moves items from one end to the other. A deque is not a thread-safe work queue with blocking; for that, use `queue.Queue` or `asyncio.Queue` (Chapter 14).

### namedtuple

`namedtuple` creates a tuple subclass whose positions also have names:

```python
>>> Point = namedtuple("Point", "x y")
>>> p = Point(1, 2)
>>> p, p.x, p[1]
(Point(x=1, y=2), 1, 2)
>>> p._replace(x=5)
Point(x=5, y=2)
>>> p._asdict()
{'x': 1, 'y': 2}
>>> p == (1, 2)
True
```

It is still a tuple: immutable, hashable, unpackable (`x, y = p`), and equal to a plain tuple with the same items. That makes it a good upgrade for code that already returns tuples. The leading underscore in `_replace` and `_asdict` avoids clashes with field names; they are public API. For new record types, `typing.NamedTuple` (the same thing with type annotations) and `dataclasses` (Chapter 6) are usually the better choice.

### ChainMap

A `ChainMap` groups several mappings into one view. Lookups search them in order and return the first hit; writes and deletes go only to the first mapping. That is exactly the shape of layered configuration, such as command-line flags over environment variables over defaults:

```python
>>> defaults = {"debug": False, "port": 8080}
>>> env = {"port": 9000}
>>> cli = {"debug": True}
>>> settings = ChainMap(cli, env, defaults)
>>> settings["debug"], settings["port"]
(True, 9000)
>>> settings["port"] = 1
>>> cli
{'debug': True, 'port': 1}
```

The underlying dicts are not copied, so later changes to `env` show through. `settings.maps` is the list of mappings, and `settings.new_child(d)` returns a new `ChainMap` with `d` in front, which suits nested scopes. If you only need a one-off merged dict, `defaults | env | cli` is simpler.

## Pattern matching on collections

Chapter 2 introduced `match` with literals, alternatives, guards, capture names and `_`. Its real strength is matching the **shape** of data: how long a sequence is, which keys a mapping has, and what is nested inside them.

### Sequence patterns

A pattern in square brackets (or parentheses) matches a sequence of that length and matches each element against a sub-pattern. A starred name captures the rest:

```python
def run(command: str) -> str:
    match command.split():
        case []:
            return "empty"
        case ["quit" | "exit"]:
            return "bye"
        case ["go", direction]:
            return f"going {direction}"
        case ["drop", *items] if items:
            return f"dropping {', '.join(items)}"
        case [verb, *_]:
            return f"unknown command {verb!r}"
        case _:
            return "empty"
```

(The final `case _:` is unreachable at run time for a `list[str]`, since `[]` and `[verb, *_]` cover every length, but keeps type checkers such as pyright from reporting a missing return path.)

```python
>>> run("go north")
'going north'
>>> run("drop sword shield")
'dropping sword, shield'
>>> run("drop")
"unknown command 'drop'"
>>> run("dance now")
"unknown command 'dance'"
>>> run("  ")
'empty'
```

`["go", direction]` matches only a two-item sequence whose first item equals `"go"`, and binds the second to `direction`. `["drop", *items]` matches any length of at least one, and the guard rejects an empty `items`, so `"drop"` falls through to the last case. Sequence patterns match lists, tuples and other sequences, but deliberately **not** `str`, `bytes` or `bytearray`: a string is never taken apart character by character by a pattern.

### Mapping patterns

A pattern in braces matches a mapping that has **at least** the listed keys, with values matching the sub-patterns. Extra keys are ignored, which is what you want for JSON-shaped data; `**rest` captures them if you need them:

```python
def handle(event: object) -> str:
    match event:
        case {"type": "click", "pos": [x, y]}:
            return f"click at {x},{y}"
        case {"type": "key", "key": str(k)} if len(k) == 1:
            return f"key {k}"
        case {"type": "resize", **size}:
            return f"resize {size}"
        case {"type": other}:
            return f"unhandled {other}"
        case _:
            return "not an event"
```

```python
>>> handle({"type": "click", "pos": [3, 4], "btn": 1})
'click at 3,4'
>>> handle({"type": "key", "key": "q"})
'key q'
>>> handle({"type": "resize", "w": 80, "h": 24})
"resize {'w': 80, 'h': 24}"
>>> handle({"type": "scroll"})
'unhandled scroll'
>>> handle(["click"])
'not an event'
```

`"pos": [x, y]` nests a sequence pattern inside the mapping pattern, so the first case also checks that the position has exactly two items. `str(k)` is a **class pattern**: it matches only if the value is a `str` and binds it to `k`. The built-in types `int`, `float`, `str`, `bytes`, `bool`, `list`, `tuple`, `dict`, `set` and `frozenset` work this way; Chapter 6 shows class patterns with attributes for your own classes. Mapping patterns match any mapping, including `frozendict`.

A mapping pattern never matches because of missing keys alone: `{"type": "scroll"}` lacks `pos` and `key`, fails the first three cases and reaches the fourth. Order cases from most to least specific, because the first match wins.

> **Coming from JS/TS.** This is the destructuring-plus-switch you would write with discriminated unions in TypeScript, checked at run time. There is no exhaustiveness checking by default; a final `case _:` that raises is the usual guard, and type checkers can do more with `assert_never` (Chapter 9).

## Mental model checklist

- A list is a dynamic array: fast at the end, slow at the front, linear for `in`.
- A tuple is an immutable record; its immutability is shallow, and it is hashable only if its contents are.
- A dict is a hash table that remembers insertion order; views are live; keys must be hashable.
- A set is a hash table without values; its iteration order is not something to rely on.
- `frozenset` and `frozendict` are the hashable, immutable versions; `frozendict` is not a `dict` subclass.
- Methods that mutate in place return `None`; functions such as `sorted` return new objects.
- Assignment and shallow copies share inner objects; `[[0] * 3] * 3` is three references to one list.
- `match` destructures sequences and mappings by shape; mapping patterns ignore extra keys and sequence patterns ignore strings.

## Key takeaways

- Choose by access pattern: list for order, dict for lookup by key, set for membership, deque for both ends, tuple for fixed records.
- `in` on a list is O(n); on a set or dict it is O(1) on average, which decides the speed of many loops.
- Use `get`, `setdefault`, `pop` with a default, `|` and `**` instead of hand-written key checks and merges.
- Comprehensions replace `map` and `filter`; generator expressions do the same lazily and can be consumed only once.
- Unpacking with `*` and `**` covers swapping, head/tail splitting and spreading into literals; a wrong count raises `ValueError`.
- Copies are shallow unless you call `copy.deepcopy`; most aliasing bugs are a shared inner list.
- `sorted` returns a new list and `list.sort` returns `None`; both take `key` and `reverse` and are stable.
- `Counter`, `defaultdict`, `deque`, `namedtuple` and `ChainMap` solve counting, grouping, queues, light records and layered lookups.
- `frozendict` (3.15) gives an immutable, hashable mapping for constants, configuration and cache keys.

## Review Questions

1. What does `nums = [3, 1, 2]; nums = nums.sort(); print(nums)` print, and why?
2. Which list operations are O(1) and which are O(n): `append`, `pop()`, `pop(0)`, `insert(0, x)`, `x in lst`, `lst[i]`?
3. What are the types of `()`, `(1)` and `(1,)`?
4. What does this print, and why is `t` modified even though an exception is raised?

   ```python
   t = (1, [2])
   try:
       t[1] += [3]
   except TypeError as e:
       print(type(e).__name__)
   print(t)
   ```

5. Why can a tuple be a dict key while a list cannot? Is `(1, [2])` usable as a key?
6. What does `{1: "a", 1.0: "b", True: "c"}` evaluate to, and why?
7. What do `d.get("k")`, `d["k"]` and `d.setdefault("k", 0)` do when `"k"` is missing from `d`?
8. What is the result of `{"a": 1, "b": 2} | {"b": 3, "c": 4}`, and in which order are the keys?
9. After `k = d.keys()` and then `d["new"] = 1`, does `k` contain `"new"`? What is a dict view?
10. Find the bug:

    ```python
    for key in config:
        if config[key] is None:
            del config[key]
    ```

11. What is the difference between `{}` and `set()`?
12. A loop checks `if word in stopwords:` a million times, and `stopwords` is a list of 500 words. What change makes it faster, and why?
13. How do you remove duplicates from a list while keeping the original order?
14. Name two ways `frozendict` differs from `dict`, and one thing that `hash(frozendict(a=[1]))` shows.
15. A function checks `isinstance(arg, dict)`. What happens when it receives a `frozendict`, and what should it check instead?
16. Rewrite with a comprehension: `result = []; for n in nums: if n > 0: result.append(n * n)`.
17. What does `[(x, y) for x in range(2) for y in "ab"]` produce?
18. What does this print?

    ```python
    g = (n * n for n in range(4))
    print(sum(g), sum(g))
    ```

19. After `first, *rest = "hi"`, what are `first` and `rest`? What happens with `a, b = [1, 2, 3]`?
20. What does `{**{"a": 1}, "b": 2, **{"a": 3}}` evaluate to?
21. What does this print?

    ```python
    grid = [[0] * 2] * 2
    grid[0][1] = 5
    print(grid)
    ```

    How do you build the grid correctly?
22. After `a = [1]; b = a; a += [2]; a = a + [3]`, what are `a` and `b`?
23. Name three ways to make a shallow copy of a list. When do you need `copy.deepcopy`?
24. Sort a list of `(name, age)` tuples by age descending, then by name ascending.
25. What do `sorted(["b", "a", "C"])` and `sorted(["b", "a", "C"], key=str.casefold)` return?
26. Why does sorting `[10, 9, 1]` give a different result in Python than `[10, 9, 1].sort()` in JavaScript?
27. What does `Counter("banana").most_common(1)` return, and what is `Counter("banana")["z"]`?
28. What is the hidden side effect of reading `groups["missing"]` on a `defaultdict(list)`?
29. Why is a `deque` better than a list for a first-in, first-out queue?
30. In `match`, does the pattern `{"type": "click"}` match `{"type": "click", "x": 1}`? Does the pattern `[a, b]` match the string `"ab"`?
