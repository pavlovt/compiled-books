# Functions

Functions in Python look like functions in JavaScript: you define them, pass them around, return them from other functions and close over variables. The differences are in the details, and the details cause bugs: arguments can be passed by name and a function can insist on it, default values are evaluated once rather than on every call, assignment decides which scope a name belongs to, there is no block scope, and closures in loops capture variables rather than values. This chapter covers all of it, plus the `functools` helpers you will use every week.

All results in this chapter were produced by CPython 3.15.2. Short examples are shown as REPL sessions.

## Defining and calling functions

`def` creates a function object and binds it to a name. The body is the indented block below it, and `return` sends a value back:

```python
>>> def greet(name, greeting="Hello"):
...     return f"{greeting}, {name}!"
>>> greet("Ada")
'Hello, Ada!'
>>> greet("Ada", "Hi")
'Hi, Ada!'
>>> greet(greeting="Hey", name="Ada")
'Hey, Ada!'
```

The last call passes both arguments **by keyword**, in a different order from the parameters. Any parameter can be passed by position or by name unless the function says otherwise (see below), and that is the biggest everyday difference from JavaScript.

A function is an ordinary object: `type(greet)` is `<class 'function'>`. As Chapter 1 explained, `def` is a statement that runs, and until it has run the name does not exist: a call to `later()` placed above `def later():` at the top level of a module raises `NameError: name 'later' is not defined`.

Calling a function with the wrong arguments is always an error, never a silent `undefined`. With the `greet` above:

- `greet()` raises `TypeError: greet() missing 1 required positional argument: 'name'`.
- `greet("a", "b", "c")` raises `TypeError: greet() takes from 1 to 2 positional arguments but 3 were given`.
- `greet("Ada", name="Bob")` raises `TypeError: greet() got multiple values for argument 'name'`, because `"Ada"` already filled `name` by position.
- `greet("Ada", greting="Hi")` raises `TypeError: greet() got an unexpected keyword argument 'greting'. Did you mean 'greeting'?`

> **Coming from JS/TS.** JavaScript hoists function declarations, so you can call a function above the line that declares it. Python has no hoisting: a module runs top to bottom, and a function exists only after its `def` has executed. Inside a function body this rarely matters, because the body runs later, when every module-level `def` has already run. JavaScript also lets you call a function with too few or too many arguments; Python checks the call against the signature every time.

### Return values

A function that ends without `return`, or with a bare `return`, returns `None`. There is no `undefined`, and the REPL shows nothing for a `None` result.

To return several values, return a tuple. The parentheses are optional, and the caller unpacks the result:

```python
>>> def min_max(items):
...     return min(items), max(items)
>>> min_max([3, 1, 4])
(1, 4)
>>> lo, hi = min_max([3, 1, 4])
>>> lo, hi
(1, 4)
```

This is the idiom JavaScript expresses with `return [a, b]` and `const [a, b] = f()`. When a function returns more than two or three values, or the caller has to remember which position means what, return a named tuple or a dataclass instead (Chapters 3 and 6).

### Arguments are passed by assignment

Calling a function binds each parameter name to the argument object, exactly like an assignment. Nothing is copied. If the function mutates a mutable argument, the caller sees the change; if it rebinds the parameter, the caller does not:

```python
>>> def add_tag(tags):
...     tags.append("new")
>>> def reset(tags):
...     tags = []
>>> mine = ["a"]
>>> add_tag(mine); reset(mine)
>>> mine
['a', 'new']
```

`reset` bound its local name `tags` to a new list and then threw it away. This is the same model as JavaScript objects passed to functions, sometimes called "call by sharing". Arguments are evaluated left to right, before the function body starts.

## Parameters

### Defaults

A parameter with `=value` is optional. Parameters with defaults must come after those without, otherwise the call `f(5)` would be ambiguous. `def f(a=1, b): ...` fails with `SyntaxError: parameter without a default follows parameter with a default`, reported when the module is compiled, before anything runs.

### `*args` and `**kwargs`

A parameter written `*name` collects any extra positional arguments into a **tuple**. One written `**name` collects any extra keyword arguments into a **dict**. The names `args` and `kwargs` are only a convention:

```python
>>> def total(*numbers):
...     print(type(numbers), numbers)
...     return sum(numbers)
>>> total(1, 2, 3)
<class 'tuple'> (1, 2, 3)
6
>>> total()
<class 'tuple'> ()
0
>>> def tag(name, **attrs):
...     print(attrs)
>>> tag("a", href="/home", title="Home")
{'href': '/home', 'title': 'Home'}
```

Because `*args` is a tuple, `args.append(1)` fails with `AttributeError: 'tuple' object has no attribute 'append'. Did you mean to use a 'list' object?` (the hint is new in 3.15). The `**kwargs` dict keeps the order in which the caller wrote the arguments, and it is a new dict on every call, so changing it inside the function never affects the caller.

These are the tools for wrappers that pass arguments through without knowing them, such as decorators (Chapter 10), and for functions that genuinely take any number of values, such as `print`. Don't reach for them when a function has a fixed set of options: an explicit signature documents itself, and both type checkers and editors can check it.

### Keyword-only parameters

Every parameter after `*args`, or after a bare `*`, is **keyword-only**: the caller must pass it by name.

```python
>>> def connect(host, port=5432, *, timeout=10, ssl=True):
...     return host, port, timeout, ssl
>>> connect("db", timeout=3)
('db', 5432, 3, True)
```

`connect("db", 5433, 3)` raises `TypeError: connect() takes from 1 to 2 positional arguments but 3 were given`. That is the point: a reader of `connect("db", 5433, 3)` would have to look up what `3` means, while `timeout=3` explains itself. Keyword-only parameters can be required too; leave out the default:

```python
>>> def search(query, *, limit):
...     return query, limit
>>> search("x", limit=5)
('x', 5)
```

`search("x")` raises `TypeError: search() missing 1 required keyword-only argument: 'limit'`.

After `*args`, keyword-only parameters are the only way to have options at all, because every positional argument is swallowed by `args`. That is why `print`'s `sep` and `end` must be passed by name:

```python
>>> def log(*parts, sep=" "):
...     return sep.join(parts)
>>> log("a", "b", sep="-")
'a-b'
>>> log("a", "b", "-")
'a b -'
```

Use keyword-only parameters for flags and options, especially booleans: `sort(items, True)` says nothing, while `sort(items, reverse=True)` says everything. The built-in `sorted` makes `key` and `reverse` keyword-only for exactly this reason.

> **Coming from JS/TS.** Keyword-only parameters replace the options-object pattern, `function connect(host, { timeout = 10, ssl = true } = {})`. The Python version needs no destructuring, gives each option its own default, and rejects misspelled option names at the call (`timeoutt=3` is a `TypeError`, where plain JavaScript would silently ignore an unknown property).

### Positional-only parameters

Every parameter before a `/` is **positional-only**: it cannot be passed by name.

```python
>>> def clamp(value, low, high, /):
...     return max(low, min(value, high))
>>> clamp(15, 0, 10)
10
```

`clamp(value=15, low=0, high=10)` raises `TypeError: clamp() got some positional-only arguments passed as keyword arguments: 'value, low, high'`. Many built-ins work this way, and `help` shows the `/`:

```python
>>> len(obj=[1, 2])
TypeError: len() takes no keyword arguments
>>> help(len)
Help on built-in function len in module builtins:

len(obj, /)
    Return the number of items in a container.
```

Positional-only parameters are useful in two situations. First, when the name carries no meaning for the caller, so you want to stay free to rename it without breaking anyone. Second, when the function also takes `**kwargs` and the parameter name must not collide with a key the caller may want to pass:

```python
>>> def f(name, /, **kwargs):
...     return name, kwargs
>>> f("x", name="y")
('x', {'name': 'y'})
```

Without the `/`, that call would fail with "got multiple values for argument 'name'".

### The complete signature

All the kinds can appear together, always in this order: positional-only, then normal, then `*args` (or a bare `*`), then keyword-only, then `**kwargs`. Defaults may appear in each group, subject to the rule that a positional parameter without a default cannot follow one with a default:

```python
>>> def demo(a, b, /, c, d=4, *args, e, f=6, **kwargs):
...     return a, b, c, d, args, e, f, kwargs
>>> demo(1, 2, 3, e=5)
(1, 2, 3, 4, (), 5, 6, {})
>>> demo(1, 2, c=3, d=40, e=5, g=7)
(1, 2, 3, 40, (), 5, 6, {'g': 7})
>>> demo(1, 2, 3, 4, 99, 100, e=5)
(1, 2, 3, 4, (99, 100), 5, 6, {})
>>> import inspect
>>> inspect.signature(demo)
<Signature (a, b, /, c, d=4, *args, e, f=6, **kwargs)>
```

Real functions rarely need more than two of these features at once. A bare `*` must be followed by at least one named parameter: `def g(*): ...` is `SyntaxError: named parameters must follow bare *`.

### Unpacking arguments at the call site

The same `*` and `**` work in the other direction in a call: `*iterable` spreads its items as positional arguments, and `**mapping` spreads its items as keyword arguments.

```python
>>> def point(x, y, z=0):
...     return f"({x}, {y}, {z})"
>>> coords = [1, 2, 3]
>>> point(*coords)
'(1, 2, 3)'
>>> opts = {"y": 20, "z": 30}
>>> point(10, **opts)
'(10, 20, 30)'
>>> point(*[1, 2], *[3])
'(1, 2, 3)'
>>> print(*["a", "b", "c"], sep="-")
a-b-c
```

You can use several of each in one call. The argument-checking rules still apply after unpacking:

```python
>>> point(1, **{"x": 5, "y": 2})
TypeError: point() got multiple values for argument 'x'
>>> point(**{"x": 1, "y": 2, "w": 3})
TypeError: point() got an unexpected keyword argument 'w'
```

Two `**` mappings that share a key raise `TypeError: __main__.point() got multiple values for keyword argument 'x'`, and the keys of a `**` mapping must be strings (`TypeError: keywords must be strings`). They do not have to be valid identifiers, though: `tag("a", **{"data-id": "7"})` works and puts `'data-id'` into `attrs`.

> **Coming from JS/TS.** `f(*items)` is `f(...items)`. JavaScript has no equivalent of `f(**options)`, because it has no keyword arguments. Python also has no `arguments` object: if a function needs all its arguments as a collection, it declares `*args` and `**kwargs`, which correspond to rest parameters.

## Default values are evaluated once

A default value is evaluated **once, when the `def` statement runs**, and stored on the function object. Every call that omits the argument gets that same object. For immutable defaults such as numbers, strings, `None` and tuples this is invisible. For a mutable default it is the most famous trap in Python:

```python
>>> def add_item(item, items=[]):
...     items.append(item)
...     return items
>>> add_item("a")
['a']
>>> add_item("b")
['a', 'b']
>>> add_item.__defaults__
(['a', 'b'],)
>>> add_item("c", [])
['c']
>>> add_item("d")
['a', 'b', 'd']
```

There is one list, created when the function was defined, and every call without an `items` argument appends to it. The bug survives testing easily, because a single call works.

The fix is to use `None` as the default and create the object inside the body, which runs on every call:

```python
>>> def add_item(item, items=None):
...     if items is None:
...         items = []
...     items.append(item)
...     return items
>>> add_item("a")
['a']
>>> add_item("b")
['b']
```

Write `if items is None`, not `if not items`: the second form would also replace an empty list that the caller passed on purpose, and the caller would then not see the appended item. The bugbear rules that Chapter 1 enabled in ruff report a mutable default (rule B006).

The same rule catches defaults that are meant to be computed per call, such as the current time. With `def stamp(when=time.time()): return when`, the test `stamp() == stamp()` is `True`: every call returns the time at which the function was defined. Use `when=None` and compute the value in the body.

> **Coming from JS/TS.** In JavaScript, `function f(items = [])` evaluates `[]` on every call that omits the argument, so this trap does not exist there. Python's defaults behave like a `const DEFAULT = []` declared next to the function and shared by every call.

### A private sentinel when `None` is a valid value

Sometimes `None` is a meaningful argument, so it cannot also mean "not given". `dict.get(key, default)` is an example: `None` is a perfectly good default. The idiom is a private **sentinel** object that no caller can pass by accident:

```python
>>> _MISSING = object()
>>> def get(mapping, key, default=_MISSING):
...     if key in mapping:
...         return mapping[key]
...     if default is _MISSING:
...         raise KeyError(key)
...     return default
>>> get({"a": 1}, "a")
1
>>> get({}, "a", None)
>>> get({}, "a")
KeyError: 'a'
```

`object()` creates a new object that is equal only to itself, and `is` compares identity, so the test is exact. The leading underscore marks `_MISSING` as private to the module (Chapter 8).

## Scope

### LEGB

When a function uses a name, Python looks it up in four scopes, in order:

1. **Local**: names assigned in the current function, including its parameters.
2. **Enclosing**: the local scopes of any functions that contain this one.
3. **Global**: names at the top level of the module.
4. **Built-in**: `len`, `print`, `ValueError` and the rest of the `builtins` module.

```python
>>> x = "global"
>>> def outer():
...     x = "enclosing"
...     def inner():
...         return x
...     return inner()
>>> outer()
'enclosing'
>>> def show():
...     return x, len
>>> show()
('global', <built-in function len>)
```

"Global" in Python means module-level: each module has its own globals, and only the built-ins are shared by all of them. Because built-ins are the last scope searched, a global or local with the same name hides them: after `list = [1, 2]`, the call `list("ab")` raises `TypeError: 'list' object is not callable` until you `del list`. Avoid naming variables `list`, `dict`, `id`, `type`, `input` or `sum`. Ruff can report such names if you enable its `A` rules.

### Assignment makes a name local

Python decides which scope a name belongs to **when it compiles the function**, not when the line runs. The rule is simple: if a function assigns to a name anywhere in its body (with `=`, `+=`, `for`, `import`, `def`, `with ... as` and so on), that name is local in the **whole** function. A read before the assignment then fails, even if a global of the same name exists:

```python
>>> count = 0
>>> def increment():
...     count += 1
>>> def report():
...     print(count)
...     count = 10
```

Both `increment()` and `report()` raise:

```text
UnboundLocalError: cannot access local variable 'count'
where it is not associated with a value
```

(The message is one line; it is split here to fit the page.) In `increment`, `count += 1` is an assignment, so `count` is local, and reading it to add 1 fails. In `report`, the `print` line never reaches the global, because the later assignment made `count` local throughout. The same error appears when a variable is assigned only on some paths: in a function that sets `value = 1` inside `if flag:` and then returns `value`, a call with a false `flag` raises `UnboundLocalError` for `value`. Linters and type checkers report this "possibly unbound" pattern before you run it.

> **Coming from JS/TS.** `UnboundLocalError` is Python's version of the temporal dead zone: `let x = 1; function f() { console.log(x); let x = 2; }` throws a `ReferenceError` for the same reason. The difference is that in Python *any* assignment, not just a declaration, makes the name local, and there are no declarations to look for.

### `global`

To assign to a module-level name from inside a function, declare it `global`:

```python
>>> count = 0
>>> def increment():
...     global count
...     count += 1
>>> increment(); increment()
>>> count
2
```

`global` can even create a module-level name that did not exist before. The declaration must come before any use of the name in the function; otherwise you get `SyntaxError: name 'n' is used prior to global declaration`.

Mutating a global object needs no declaration: `CACHE[key] = value` and `REGISTRY.append(item)` only read the name `CACHE` or `REGISTRY` and change the object it refers to. `global` is only needed to *rebind* the name. Global mutable state makes code hard to test, so in practice `global` appears mostly in small scripts; larger programs pass state as arguments or keep it in an object.

### `nonlocal`

`nonlocal` is the same declaration for a name in an enclosing function:

```python
>>> def make_counter():
...     count = 0
...     def increment():
...         nonlocal count
...         count += 1
...         return count
...     return increment
>>> counter = make_counter()
>>> counter(), counter(), counter()
(1, 2, 3)
>>> other = make_counter()
>>> other()
1
```

Without the `nonlocal` line, `count += 1` would make `count` local to `increment` and every call would raise `UnboundLocalError`. `nonlocal` must name a variable that exists in an enclosing function; it never reaches module globals. A `nonlocal y` with no enclosing `y` fails at compile time with `SyntaxError: no binding for nonlocal 'y' found`.

### No block scope

Only functions (and classes, modules and comprehensions) create scopes. `if`, `for`, `while`, `with` and `try` blocks do not. A variable assigned inside a block is visible after it, and a loop variable keeps its last value after the loop:

```python
>>> for i in range(3):
...     square = i * i
>>> i, square
(2, 4)
```

If the loop body never runs, the loop variable is never assigned, so code that uses it after an empty loop fails with `NameError` (or `UnboundLocalError` inside a function).

Comprehensions are the exception: they have their own scope, so their loop variable does **not** leak. An assignment expression inside a comprehension, on the other hand, deliberately binds in the enclosing scope:

```python
>>> squares = [n * n for n in range(3)]
>>> n
NameError: name 'n' is not defined
>>> [y := n * 2 for n in range(3)]
[0, 2, 4]
>>> y
4
```

The name in `except ... as err` is the other special case. Python deletes it at the end of the `except` block, to avoid keeping the traceback and every frame it references alive, so using `err` after the block raises `NameError: name 'err' is not defined`. If you need the exception later, assign it to another name inside the block (Chapter 7).

> **Coming from JS/TS.** Every Python variable behaves roughly like a `var` in JavaScript: scoped to the function, not the block. There is no `let` or `const`, and no way to declare a variable at all; assignment is declaration. Keep functions short and this rarely matters. It does matter for closures created in loops, covered next.

Class bodies are a scope too, but an odd one: methods inside a class body cannot see the class's own names without `self.` or the class name, and comprehensions inside a class body cannot see them either (except in their **outermost iterable**, which runs in the class scope—neither `self.` nor the class name exists yet while the class body runs). Chapter 6 covers this.

## Closures

A nested function that uses a variable of its enclosing function **closes over** it. The variable lives on after the outer function returns, for as long as the inner function exists. `make_counter` above is a closure, and each call to `make_counter` creates a new variable and a new function. CPython stores each closed-over variable in a **cell** that the outer and inner functions share: after the three calls above, `counter.__closure__[0].cell_contents` is `3`. The closure holds the *variable*, not a snapshot of its value.

A closure only needs `nonlocal` to rebind the variable. Calling a method on the object is not a rebinding:

```python
>>> def make_log():
...     entries = []
...     def log(msg):
...         entries.append(msg)
...         return entries
...     return log
>>> log = make_log()
>>> log("a"); log("b")
['a']
['a', 'b']
```

Every execution of a `def` creates a new function object, so two calls to `make_log` return two different functions. A nested function's `__qualname__` shows where it came from: `log.__qualname__` is `'make_log.<locals>.log'`.

Closures are how Python does what JavaScript does with closures: factories, callbacks with configuration baked in, and small pieces of private state. When the state grows beyond a counter or two, a class with methods is usually clearer (Chapter 6).

### Late binding in loops

Because a closure captures the variable and reads it when it is **called**, functions created in a loop all see the variable's final value:

```python
>>> funcs = [lambda: i for i in range(3)]
>>> [f() for f in funcs]
[2, 2, 2]
```

All three lambdas refer to the one variable `i` of the comprehension, which is `2` by the time any of them runs. A plain `for` loop behaves the same way, and since its variable is an ordinary variable of the enclosing scope, a later assignment changes what the functions return:

```python
>>> funcs = []
>>> for i in range(3):
...     funcs.append(lambda: i)
>>> [f() for f in funcs]
[2, 2, 2]
>>> i = 10
>>> [f() for f in funcs]
[10, 10, 10]
```

The real-world version of this bug is a set of callbacks or handlers registered in a loop:

```python
>>> handlers = {}
>>> for name in ["save", "load"]:
...     handlers[name] = lambda: f"running {name}"
>>> handlers["save"]()
'running load'
```

There are three standard fixes. Each one captures the current *value* instead of the variable.

**Fix 1: a default argument.** Defaults are evaluated when the function is created, which here is exactly what you want:

```python
>>> funcs = [lambda i=i: i for i in range(3)]
>>> [f() for f in funcs]
[0, 1, 2]
>>> funcs[0](99)
99
```

This is the most common fix and the least clean one: the function gains a parameter that a caller can override by accident, as the last line shows.

**Fix 2: `functools.partial`**, which stores the argument values in a new callable (see below):

```python
>>> from functools import partial
>>> def identity(x):
...     return x
>>> funcs = [partial(identity, i) for i in range(3)]
>>> [f() for f in funcs]
[0, 1, 2]
```

**Fix 3: a factory function.** Each call to the factory creates a new scope with its own variable:

```python
>>> def make_getter(value):
...     return lambda: value
>>> funcs = [make_getter(i) for i in range(3)]
>>> [f() for f in funcs]
[0, 1, 2]
```

Ruff's bugbear rules flag a function defined in a loop that uses the loop variable (rule B023).

> **Coming from JS/TS.** This is the old `var` bug: `for (var i = 0; i < 3; i++) fns.push(() => i)` gives `3, 3, 3`. ES2015 fixed it by giving `let` in a `for` loop a fresh binding on every iteration, so with `let` you get `0, 1, 2`. Python never made that change, and has no `let` to opt in with.

## Functions as values

Functions are first-class objects. You can assign them to other names, store them in data structures, pass them to functions and return them from functions:

```python
>>> def shout(text):
...     return text.upper() + "!"
>>> say = shout
>>> say("hi")
'HI!'
>>> say.__name__
'shout'
>>> handlers = {"loud": shout, "quiet": str.lower}
>>> handlers["quiet"]("HeLLo")
'hello'
```

A dict of functions is the usual way to dispatch on a string, such as a command name. Methods work as values too: `str.lower` is the method of the `str` class, and calling it with a string as its argument is the same as calling the method on the string.

The built-ins that take a function are mostly about sorting and selecting. `sorted`, `min`, `max` and `list.sort` accept a `key` function that maps each item to the value to compare:

```python
>>> words = ["banana", "Apple", "cherry"]
>>> sorted(words)
['Apple', 'banana', 'cherry']
>>> sorted(words, key=len, reverse=True)
['banana', 'cherry', 'Apple']
>>> list(map(shout, words))
['BANANA!', 'APPLE!', 'CHERRY!']
```

`map` and `filter` exist, but a comprehension is usually clearer: `[shout(w) for w in words]`.

### Lambdas

`lambda params: expression` creates an anonymous function whose body is a single expression. Its value is returned automatically:

```python
>>> people = [("Ada", 36), ("Linus", 28), ("Grace", 45)]
>>> sorted(people, key=lambda p: p[1])
[('Linus', 28), ('Ada', 36), ('Grace', 45)]
>>> max(people, key=lambda p: p[1])
('Grace', 45)
```

A lambda can take every kind of parameter a `def` can (`lambda x, *, y=2: x + y` is valid), but its body cannot contain statements: no assignments, no `return`, no `if` block, no `try`. `lambda x: return x` is a `SyntaxError`. It also cannot carry type annotations.

Use a lambda only inline, as an argument. If you want a name, write a `def`. `square = lambda x: x * x` works, but `square.__name__` is `'<lambda>'`, which is what tracebacks show, it has no docstring, and ruff reports the assignment (rule E731). For key functions that pick an item or attribute, the `operator` module has ready-made ones: `key=operator.itemgetter(1)` is equivalent to `key=lambda p: p[1]`, and `attrgetter("name")` to `lambda o: o.name`.

> **Coming from JS/TS.** A lambda is a much weaker arrow function: one expression, no block body. Python programmers write a nested `def` where JavaScript programmers write a multi-line arrow function, and that is normal style, not a workaround. There is also nothing like the `this` binding difference between arrow functions and `function` functions: Python functions have no implicit `this` at all. A method receives its object as an explicit first parameter, `self` (Chapter 6).

### `functools.partial`

`partial(func, *args, **kwargs)` returns a new callable that calls `func` with some arguments already filled in:

```python
>>> from functools import partial
>>> def power(base, exponent):
...     return base ** exponent
>>> square = partial(power, exponent=2)
>>> cube = partial(power, exponent=3)
>>> square(5), cube(2)
(25, 8)
>>> two_to = partial(power, 2)
>>> two_to(10)
1024
>>> square.func.__name__, square.keywords
('power', {'exponent': 2})
```

Keyword arguments stored in a partial are defaults that the caller can override; positional ones are fixed and come first. `parse_binary = partial(int, base=2)` gives a function where `parse_binary("1010")` is `10`, and `parse_binary("1010", base=10)` is `1010`.

`partial` is the clean way to adapt a function to an API that calls it with fewer arguments: a callback, a `key` function, or the function you hand to a thread pool (Chapter 14). Unlike a lambda, it evaluates its arguments immediately, which is why it fixes the late-binding problem.

### `functools.cache` and `lru_cache`

`functools.cache` wraps a function so that it remembers its results. A second call with the same arguments returns the stored result without running the body. The classic demonstration is the naive recursive Fibonacci function, which makes about seven million calls to compute `fib(32)` without a cache:

```python
>>> from functools import cache
>>> @cache
... def fib(n):
...     return n if n < 2 else fib(n - 1) + fib(n - 2)
>>> fib(100)
354224848179261915075
>>> fib.cache_info()
CacheInfo(hits=98, misses=101, maxsize=None, currsize=101)
```

The `@cache` line is **decorator** syntax: it means `fib = cache(fib)`, run right after the `def`. Chapter 10 explains how decorators work and how to write them; for now, read `@cache` as "replace this function with a caching version of it". The recursive calls inside `fib` look up the name `fib` at run time, find the cached version, and so benefit from the cache too.

`cache` never forgets anything. `lru_cache(maxsize=n)` keeps only the `n` most recently used results:

```python
>>> from functools import lru_cache
>>> @lru_cache(maxsize=2)
... def slow_square(n):
...     print("computing", n)
...     return n * n
>>> slow_square(3)
computing 3
9
>>> slow_square(3)
9
>>> slow_square(4); slow_square(5)
computing 4
16
computing 5
25
>>> slow_square(3)
computing 3
9
>>> slow_square.cache_info()
CacheInfo(hits=1, misses=4, maxsize=2, currsize=2)
```

The rules to remember:

- The arguments become a dictionary key, so they must be **hashable**: numbers, strings, tuples and frozen dataclasses work, lists and dicts do not (Chapter 3): `slow_square([1])` raises `TypeError: unhashable type: 'list'`.
- The cache key is built from the arguments as written, so `f(1)`, `f(a=1)` and `f(1, b=1)` are three separate entries even when they mean the same thing.
- Only cache **pure** functions, whose result depends only on their arguments. Caching a function that reads a file or the clock freezes the first answer.
- A cached result is returned as the same object every time. If it is mutable and a caller changes it, every later caller sees the change.
- `fib.cache_clear()` empties the cache. An unbounded `cache` on a function called with ever-new arguments is a memory leak.
- By default `typed=False`, so `f(1)`, `f(1.0)` and `f(True)` share one cache entry.
- Never put `@lru_cache` or `@cache` directly on an instance method: `self` becomes part of the cache key, keeping every instance alive forever (a classic memory leak).

> **Coming from JS/TS.** JavaScript has no memoization in its standard library; you would use lodash's `memoize` or write a `Map`-based wrapper. `functools.cache` is that wrapper, built in, thread-safe and implemented in C.

## Docstrings and annotations

A string literal as the first statement of a function body is its **docstring**. Python stores it in `__doc__`, and `help`, editors and documentation tools display it:

```python
>>> def area(width, height):
...     """Return the area of a rectangle.
...
...     Both sides must be in the same unit.
...     """
...     return width * height
>>> help(area)
Help on function area in module __main__:

area(width, height)
    Return the area of a rectangle.

    Both sides must be in the same unit.
```

The convention (PEP 257) is a one-line summary in the imperative mood, then a blank line and more detail if needed. Since 3.13 the compiler strips the common indentation from docstrings, so `area.__doc__` is `'Return the area of a rectangle.\n\nBoth sides must be in the same unit.\n'`, with no leading spaces. Use triple double quotes even for one-line docstrings.

**Annotations** describe parameter and return types. Python stores them but does not check them:

```python
>>> def double(n: int) -> int:
...     return n * 2
>>> double.__annotations__
{'n': <class 'int'>, 'return': <class 'int'>}
>>> double("ab")
'abab'
```

The type checker (pyright, mypy) is what reports `double("ab")` as an error. Since 3.14, annotations are evaluated **lazily**, the first time something asks for them, not when the `def` runs. A function can therefore name a type that is defined later in the file, without the quotes older code needed:

```python
>>> def make() -> Widget:
...     pass
>>> make()
>>> make.__annotations__
NameError: name 'Widget' is not defined
>>> from annotationlib import get_annotations, Format
>>> get_annotations(make, format=Format.STRING)
{'return': 'Widget'}
```

Defining and calling `make` work even though `Widget` does not exist; only evaluating the annotation fails. Chapter 9 covers type hints properly. This book annotates public functions from here on, as most modern code does.

## Recursion

Python supports recursion, but it is not built for deep recursion. There is no tail-call optimisation, every call uses a stack frame, and the interpreter enforces a limit:

```python
>>> import sys
>>> sys.getrecursionlimit()
1000
>>> def countdown(n):
...     return n if n == 0 else countdown(n - 1)
>>> countdown(2000)
RecursionError: maximum recursion depth exceeded
```

`countdown` is tail-recursive, and it still fails. `sys.setrecursionlimit(10_000)` raises the limit, which is fine for a recursive algorithm that goes a few thousand levels deep, such as walking a deeply nested JSON document. For anything that recurses once per item of input, such as processing a list recursively, write a loop instead. Recursion is the natural tool for trees and nested data, where the depth is small; `RecursionError` is an exception like any other and can be caught (Chapter 7).

> **Coming from JS/TS.** JavaScript engines also have a stack limit (`RangeError: Maximum call stack size exceeded`), typically reached after some thousands of frames, and apart from Safari's they don't eliminate tail calls either. Python's default limit is lower, so code ported from JavaScript that recurses over a long list may need to become a loop.

## Mental model checklist

- `def` is a statement that creates a function object at run time; a function exists only after its `def` has run.
- Arguments are bound to parameters by assignment; mutating an argument is visible to the caller, rebinding it is not.
- Parameters can be passed by position or by keyword unless `/` (positional-only) or `*` (keyword-only) says otherwise.
- `*args` is a tuple and `**kwargs` a new dict; `*` and `**` in a call unpack an iterable and a mapping.
- Defaults are evaluated once, when the `def` runs, and shared by every call.
- A name assigned anywhere in a function is local to the whole function; `global` and `nonlocal` change that.
- Only functions, classes, modules and comprehensions create scopes; blocks don't.
- Closures capture variables, not values, and read them when they are called.

## Key takeaways

- Use keyword-only parameters for options and flags, and positional-only parameters when the name should not be part of the API.
- Never use a mutable object as a default; use `None` and create the object in the body, or a private `object()` sentinel when `None` is a valid argument.
- `UnboundLocalError` means a name is assigned somewhere in the function, so the compiler made it local everywhere.
- Loop variables survive the loop; comprehension variables don't; the `except ... as` name is deleted after its block.
- Functions created in a loop see the loop variable's final value; capture the current value with a default argument, `partial` or a factory function.
- Lambdas are for short inline key functions and callbacks; use `def` for anything with a name.
- `functools.partial` pre-fills arguments; `functools.cache` and `lru_cache` memoize pure functions with hashable arguments.
- Docstrings are stored on the function and shown by `help`; annotations are stored, evaluated lazily, and not enforced.
- The recursion limit is 1,000 by default and there is no tail-call optimisation; prefer loops for linear recursion.

## Review Questions

1. Name the five kinds of parameters a Python function can have, in the order they must appear in a signature.
2. What does `def greet(name, greeting="Hello")` allow that `function greet(name, greeting = "Hello")` in JavaScript does not?
3. What happens when you call a function before the `def` statement that defines it has run? How does that differ from a JavaScript function declaration?
4. What does a function return if it has no `return` statement? What does it return after a bare `return`?
5. A function receives a list and does `items = sorted(items)`. Does the caller's list change? What if it does `items.sort()` instead?
6. What is the type of `args` in `def f(*args)`, and what is the type of `kwargs` in `def f(**kwargs)`?
7. Why does `def f(a=1, b): ...` fail, and when is the error reported?
8. Given `def connect(host, port=5432, *, timeout=10)`, which of these calls work: `connect("db")`, `connect("db", 1)`, `connect("db", 1, 5)`, `connect(host="db", timeout=5)`?
9. Why are `sep` and `end` in `print` keyword-only?
10. Give two reasons to make a parameter positional-only.
11. What does this print?

    ```python
    def f(a, b=2, *args, c, **kw):
        print(a, b, args, c, kw)

    f(1, 3, 5, 7, c=9, d=11)
    ```

12. Given `def point(x, y, z=0)`, what do `point(*[1, 2])`, `point(1, **{"z": 5, "y": 2})` and `point(1, **{"x": 2, "y": 3})` do?
13. What does this print, and why?

    ```python
    def append_to(item, target=[]):
        target.append(item)
        return target

    print(append_to(1), append_to(2))
    ```

14. Rewrite the function from the previous question so that each call without `target` gets a new list.
15. Why is `if target is None:` better than `if not target:` in that rewrite?
16. Write a function `first(items, default=...)` that returns the first item of a list, returns `default` if the list is empty and a default was given, and raises `IndexError` if the list is empty and no default was given. `None` must be a valid default.
17. A logging helper is defined as `def log(msg, when=datetime.now())`. What is wrong with it?
18. What does LEGB stand for, and in which order are the scopes searched?
19. Find the bug:

    ```python
    total = 0

    def add(n):
        total += n
    ```

20. What does this print?

    ```python
    x = "global"

    def f():
        print(x)
        if False:
            x = "local"

    f()
    ```

21. When do you need `global`, and when can a function change a module-level dict without it?
22. Write `make_accumulator()`, which returns a function that adds its argument to a running total and returns the new total.
23. After `for i in range(5): pass`, what is `i`? After `squares = [j * j for j in range(5)]`, what is `j`?
24. Why can't you use the `err` name from `except ValueError as err:` after the `except` block?
25. What does this print, and how would you fix it to print `0 1 2`?

    ```python
    funcs = []
    for i in range(3):
        funcs.append(lambda: i)
    print(*[f() for f in funcs])
    ```

26. Why is `square = lambda x: x * x` discouraged, and what should you write instead?
27. Using `functools.partial`, create `parse_hex` so that `parse_hex("ff")` returns `255`.
28. Which of these functions are good candidates for `functools.cache`: (a) `distance(p, q)` for two tuples of floats, (b) `read_config(path)`, (c) `total(prices)` where `prices` is a list? Explain.
29. What does `double("ab")` return for `def double(n: int) -> int: return n * 2`, and what tool would report the problem?
30. What is the default recursion limit, and why does a tail-recursive `countdown(2000)` still fail?
