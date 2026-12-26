# Decorators, Descriptors and Metaprogramming

Earlier chapters used a lot of machinery without opening it up: `@cache` and `@dataclass`, `@property`, methods that bind `self`, `__slots__`, and enum classes that you can iterate over. This chapter opens it up. **Decorators** are functions that take a function or class and return a replacement. **Descriptors** are objects that customise what happens when an attribute is read or set, and they are how properties, methods and slots work. Python also lets you hook attribute access (`__getattr__`), run code whenever a class is subclassed (`__init_subclass__`), and, as a last resort, change how classes themselves are built (metaclasses). The chapter ends with introspection: looking at functions and objects from inside the program, which is how frameworks such as FastAPI read your function signatures.

You will write decorators regularly and descriptors occasionally. The rest you mostly need to recognise, so that framework code stops looking like magic.

All results in this chapter were produced by CPython 3.15.2. Short examples are shown as REPL sessions.

## Decorators

### A decorator is a function that returns a function

Functions are objects (Chapter 4), so a function can take another function and return a new one that wraps it:

```python
>>> def shout(fn):
...     def wrapper(*args, **kwargs):
...         return fn(*args, **kwargs).upper()
...     return wrapper
>>> def greet(name):
...     """Return a greeting."""
...     return f"hello, {name}"
>>> loud_greet = shout(greet)
>>> loud_greet("ada")
'HELLO, ADA'
```

`wrapper` accepts any arguments and passes them through with `*args` and `**kwargs`, so `shout` works for any function that returns a string. The `@` syntax applies a decorator at the point of definition:

```python
>>> @shout
... def welcome(name):
...     return f"welcome, {name}"
>>> welcome("ada")
'WELCOME, ADA'
```

`@shout` above `def welcome` means exactly `welcome = shout(welcome)`, run right after the `def` statement. The name `welcome` now refers to `wrapper`, which closes over the original function. Any expression can follow the `@`, such as `@registry.handlers["click"]` or `@app.get("/")`, as long as it evaluates to something callable.

The decorator runs **once, at definition time**, not on each call. A decorator that only records the function and returns it unchanged shows this:

```python
>>> def announce(fn):
...     print("decorating", fn.__name__)
...     return fn
>>> @announce
... def task():
...     pass
decorating task
```

For a module, definition time is import time, so a decorator's side effects (registering a route, a command or a test) happen as soon as the module is imported.

### `functools.wraps`

The wrapper replaces the original function, and with it the original's name and docstring:

```python
>>> welcome.__name__, welcome.__doc__
('wrapper', None)
>>> import functools, inspect
>>> def shout(fn):
...     @functools.wraps(fn)
...     def wrapper(*args, **kwargs):
...         return fn(*args, **kwargs).upper()
...     return wrapper
>>> loud = shout(greet)
>>> loud.__name__, loud.__doc__
('greet', 'Return a greeting.')
>>> loud.__wrapped__ is greet, inspect.signature(loud)
(True, <Signature (name)>)
```

`functools.wraps(fn)` is itself a decorator, applied to `wrapper`. It copies the attributes listed in `functools.WRAPPER_ASSIGNMENTS` from `fn` to the wrapper, which in 3.15 are `__module__`, `__name__`, `__qualname__`, `__doc__`, `__annotate__` and `__type_params__`, then merges `fn.__dict__` into the wrapper's `__dict__`, and finally sets `wrapper.__wrapped__ = fn`. `inspect.signature` follows `__wrapped__`, so help, editors and frameworks see the original parameters, and `inspect.unwrap(loud)` gets back to `greet`. Without `wraps`, every decorated function in a traceback, a log line or the FastAPI docs would be called `wrapper`. Use it in every decorator that returns a wrapper.

### Decorators with arguments

A decorator that takes arguments, such as `@retry(times=3)`, is a function that *returns* a decorator. That makes three levels: the factory receives the arguments, the decorator receives the function, and the wrapper receives the call's arguments:

```python
>>> def retry(times, exceptions=(Exception,)):
...     def decorator(fn):
...         @functools.wraps(fn)
...         def wrapper(*args, **kwargs):
...             for attempt in range(1, times + 1):
...                 try:
...                     return fn(*args, **kwargs)
...                 except exceptions as err:
...                     print(f"attempt {attempt}: {err}")
...                     if attempt == times:
...                         raise
...         return wrapper
...     return decorator
>>> calls = []
>>> @retry(times=3, exceptions=(ConnectionError,))
... def fetch():
...     calls.append(1)
...     if len(calls) < 3:
...         raise ConnectionError("timeout")
...     return "data"
>>> fetch()
attempt 1: timeout
attempt 2: timeout
'data'
```

`@retry(times=3, ...)` first calls `retry(...)`, which returns `decorator`; then `fetch = decorator(fetch)`. The arguments live in the closure, so each decorated function has its own settings. A real retry would also wait between attempts, usually with exponential backoff (Chapter 13).

The classic mistake is to forget the parentheses. `@retry` on its own calls `retry(fetch)`, so `times` is the function, and `fetch` becomes `decorator`. Nothing fails until the first call, `fetch()`, which raises `TypeError: retry.<locals>.decorator() missing 1 required positional argument: 'fn'`.

### Stacking decorators

Several decorators on one function apply from the bottom up: the one nearest the `def` wraps the function first, and the top one ends up outermost.

```python
>>> def tag(name):
...     def decorator(fn):
...         @functools.wraps(fn)
...         def wrapper(*args, **kwargs):
...             inner = fn(*args, **kwargs)
...             return f"<{name}>{inner}</{name}>"
...         return wrapper
...     return decorator
>>> @tag("b")
... @tag("i")
... def hello():
...     return "hi"
>>> hello()
'<b><i>hi</i></b>'
```

This is `hello = tag("b")(tag("i")(hello))`. At call time the outer wrapper runs first. Order matters whenever decorators interact: `@app.get("/")` above `@require_login` registers the protected function, while the reverse order registers the unprotected one and then wraps a function that the router never calls.

### Decorators that register

Not every decorator wraps. Many record the function somewhere and return it unchanged, which is the pattern behind web routes, CLI commands, event handlers and pytest fixtures:

```python
>>> class Router:
...     def __init__(self):
...         self.routes = {}
...     def get(self, path):
...         def register(fn):
...             self.routes[("GET", path)] = fn
...             return fn
...         return register
...     def dispatch(self, method, path):
...         return self.routes[(method, path)]()
>>> app = Router()
>>> @app.get("/health")
... def health():
...     return {"status": "ok"}
>>> list(app.routes), app.dispatch("GET", "/health")
([('GET', '/health')], {'status': 'ok'})
>>> health()
{'status': 'ok'}
```

`app.get("/health")` is a method call that returns a decorator, exactly like `retry(times=3)`. Because `register` returns `fn` itself, `health` stays an ordinary function that tests can call directly. FastAPI's `@app.get` (Chapter 16) works this way, plus a lot of introspection of the function's signature, shown at the end of this chapter.

### Decorators with state, and decorating methods

A wrapper is a function object, so it can carry attributes. Here the call count lives on the wrapper:

```python
>>> def count_calls(fn):
...     @functools.wraps(fn)
...     def wrapper(*args, **kwargs):
...         wrapper.calls += 1
...         return fn(*args, **kwargs)
...     wrapper.calls = 0
...     return wrapper
>>> class Greeter:
...     @count_calls
...     def hi(self, name):
...         return f"hi {name}"
>>> g = Greeter()
>>> g.hi("a"), g.hi("b"), Greeter.hi.calls
('hi a', 'hi b', 2)
```

A function decorator works on methods unchanged: `self` arrives as the first item of `args` and is passed through. The state belongs to the function on the class, so it is shared by all instances.

The same decorator written as a class, with the state in attributes and the call in `__call__`, is a common alternative. It works on plain functions, but on a method it breaks:

```python
>>> class CountCalls:
...     def __init__(self, fn):
...         functools.update_wrapper(self, fn)
...         self.fn = fn
...         self.calls = 0
...     def __call__(self, *args, **kwargs):
...         self.calls += 1
...         return self.fn(*args, **kwargs)
>>> class Greeter:
...     @CountCalls
...     def hi(self, name):
...         return f"hi {name}"
```

Calling `Greeter().hi("a")` raises `TypeError: Greeter.hi() missing 1 required positional argument: 'name'`. `Greeter().hi` returned the `CountCalls` instance itself, not a bound method, so `"a"` was passed as `self` and `name` was missing. Functions bind to instances because they are descriptors; `CountCalls` instances are not. The descriptor section below fixes it in five lines. (`functools.update_wrapper(self, fn)` is what `@wraps(fn)` calls; the decorator form doesn't fit inside `__init__`.)

### Class decorators

A decorator can be applied to a class just as well: it receives the class and returns a class, usually the same one, modified:

```python
>>> def auto_repr(cls):
...     def __repr__(self):
...         fields = ", ".join(
...             f"{k}={v!r}" for k, v in vars(self).items())
...         return f"{cls.__name__}({fields})"
...     cls.__repr__ = __repr__
...     return cls
>>> @auto_repr
... class User:
...     def __init__(self, name, admin=False):
...         self.name, self.admin = name, admin
>>> User("ada")
User(name='ada', admin=False)
```

`@dataclass` and `@functools.total_ordering` (Chapter 6) are class decorators of this kind: they read the class and add generated methods. Return the class you received rather than a wrapper object, so that `isinstance`, subclassing and pickling keep working.

### Typing decorators

Chapter 9 showed how `ParamSpec` types a decorator so that the decorated function keeps its checked signature: `def timed[**P, R](fn: Callable[P, R]) -> Callable[P, R]`, with the wrapper's parameters annotated as `*args: P.args, **kwargs: P.kwargs`. For a decorator factory such as `retry(times: int)`, either put `[**P, R]` on the outer factory when binding per call site, or—when one factory result must decorate multiple functions with different signatures—return a `Protocol` with a generic `def __call__[**P, R](self, fn: Callable[P, R]) -> Callable[P, R]: ...` (declaring `[**P, R]` only on the inner `decorator` leaves `P` and `R` out of scope in `retry`'s return annotation). Registering decorators that return `fn` unchanged are the easiest to type: `def register[F: Callable[..., object]](fn: F) -> F`.

> **Coming from JS/TS.** JavaScript decorators (the TC39 proposal at stage 3, implemented by TypeScript 5) apply only to classes and class members, never to standalone functions. They receive the decorated value plus a `context` object (`kind`, `name`, `addInitializer` and so on), and their return value replaces the member. Python's model is simpler and more general: `@expr` calls `expr` with the function or class and binds the result to the name. Any function, method or class can be decorated, and a decorator is ordinary code you can call by hand.

## Descriptors

### The descriptor protocol

A **descriptor** is an object stored as a class attribute whose class defines `__get__`, and optionally `__set__` or `__delete__`. When attribute lookup finds such an object on the class, Python calls its `__get__` instead of returning the object:

```python
>>> class Loud:
...     def __get__(self, obj, objtype=None):
...         print("get", obj, objtype.__name__)
...         return 42
>>> class Demo:
...     answer = Loud()
...     def __repr__(self):
...         return "Demo()"
>>> Demo().answer
get Demo() Demo
42
>>> Demo.answer
get None Demo
42
```

`__get__` receives the instance (or `None` when the attribute is read through the class) and the class. `__set__(self, obj, value)` handles `obj.attr = value`, and `__delete__(self, obj)` handles `del obj.attr`. Descriptors only work as **class** attributes; a descriptor stored in an instance's `__dict__` is just an object.

### `__set_name__` and a reusable validated field

A descriptor often needs to know the attribute name it was assigned to. When a class is created, Python calls `__set_name__(self, owner, name)` on every class attribute that defines it. With that, a validated field can be written once and reused:

```python
>>> class Positive:
...     def __set_name__(self, owner, name):
...         self.name = name
...     def __get__(self, obj, objtype=None):
...         if obj is None:
...             return self
...         return obj.__dict__[self.name]
...     def __set__(self, obj, value):
...         if value <= 0:
...             raise ValueError(f"{self.name} must be > 0")
...         obj.__dict__[self.name] = value
>>> class Product:
...     price = Positive()
...     quantity = Positive()
...     def __init__(self, price, quantity):
...         self.price = price
...         self.quantity = quantity
>>> p = Product(9.5, 3)
>>> p.price, vars(p)
(9.5, {'price': 9.5, 'quantity': 3})
>>> p.quantity = 0
ValueError: quantity must be > 0
>>> type(Product.price)
<class '__main__.Positive'>
```

The details carry the design:

- One `Positive` object serves every `Product` instance, so per-instance values must be stored on the instance (`obj.__dict__`), never on the descriptor (`self.value` would be shared by all products).
- The value is stored under the descriptor's own name. That works because a descriptor with `__set__` takes priority over the instance `__dict__` (next section), so `p.price` still goes through `__get__`.
- `__get__` returns the descriptor itself when `obj` is `None`, the convention that lets tools and docs inspect `Product.price`.
- A production version would turn the `KeyError` for a never-set attribute into an `AttributeError`, so `hasattr` and `getattr` with a default work.

With `property` you would write a getter and a setter for each field; a descriptor is a property you can reuse. ORM columns, Pydantic and Django model fields, and the `field()` machinery of many libraries are descriptors of this kind.

### Data and non-data descriptors

A descriptor that defines `__set__` or `__delete__` is a **data descriptor**; one with only `__get__` is a **non-data descriptor**. The difference decides who wins against the instance `__dict__`. Reading `obj.name` with the default `object.__getattribute__` goes like this:

1. Look `name` up on `type(obj)` and its bases, in MRO order.
2. If that found a data descriptor, return the result of its `__get__`.
3. Otherwise, if `name` is in `obj.__dict__`, return that value.
4. Otherwise, if step 1 found a non-data descriptor, return its `__get__` result; if it found a plain class attribute, return it.
5. Otherwise, call `__getattr__` if the class defines it, or raise `AttributeError`.

Writing `obj.name = value` calls the `__set__` of a data descriptor if the class has one, and otherwise stores the value in `obj.__dict__`. The precedence in action:

```python
>>> class NonData:
...     def __get__(self, obj, objtype=None):
...         return "from descriptor"
>>> class Data(NonData):
...     def __set__(self, obj, value):
...         raise AttributeError("read-only")
>>> class Thing:
...     a = NonData()
...     b = Data()
>>> t = Thing()
>>> t.__dict__.update(a="from instance", b="from instance")
>>> t.a, t.b
('from instance', 'from descriptor')
```

### What is built on descriptors

Most of Chapter 6 is descriptors underneath.

**Methods.** Functions define `__get__` but not `__set__`, so they are non-data descriptors. Reading a function through an instance calls `function.__get__(instance, cls)`, which returns a bound method:

```python
>>> class Point:
...     def __init__(self, x):
...         self.x = x
...     def show(self):
...         return f"Point({self.x})"
>>> p = Point(1)
>>> f = Point.__dict__["show"]
>>> bound = f.__get__(p, Point)
>>> bound(), bound.__self__ is p, bound.__func__ is f
('Point(1)', True, True)
>>> f.__get__(None, Point) is f
True
>>> p.show = lambda: "shadowed"
>>> p.show()
'shadowed'
```

Through the class, `__get__` returns the plain function, which is why `Point.show(p)` works. And because a method is a non-data descriptor, an instance attribute with the same name shadows it, as the last lines show.

**Properties.** `property` is a data descriptor whose `__get__` and `__set__` call the functions you gave it. It defines `__set__` even when you give it no setter, and that `__set__` raises; that is why assigning to a read-only property fails instead of quietly creating an instance attribute.

**`classmethod` and `staticmethod`.** Their `__get__` returns a method bound to the class, or the bare function:

```python
>>> class K:
...     @classmethod
...     def make(cls):
...         return cls
...     @staticmethod
...     def util():
...         return "util"
>>> K.__dict__["make"].__get__(None, K)
<bound method K.make of <class '__main__.K'>>
>>> K.__dict__["util"].__get__(K(), K)
<function K.util at 0x...>
```

**`__slots__`.** Each name in `__slots__` becomes a data descriptor on the class, a `member_descriptor` that reads and writes a fixed position inside the object instead of a `__dict__` entry:

```python
>>> class Pixel:
...     __slots__ = ("x", "y")
>>> Pixel.__dict__["x"]
<member 'x' of 'Pixel' objects>
>>> px = Pixel()
>>> Pixel.x.__set__(px, 5)
>>> px.x
5
```

Reading a slot that was never set, `px.y`, raises `AttributeError: 'Pixel' object has no attribute 'y'`.

**`functools.cached_property`** is a non-data descriptor. The first read calls the function and stores the result in the instance `__dict__` under the same name; every later read finds the instance value first (step 3 above) and never reaches the descriptor again:

```python
>>> from functools import cached_property
>>> class Report:
...     @cached_property
...     def total(self):
...         print("computing")
...         return 42
>>> r = Report()
>>> r.total
computing
42
>>> r.total, vars(r)
(42, {'total': 42})
>>> del r.total
>>> r.total
computing
42
```

Deleting the instance attribute clears the cache. For the same reason, `cached_property` needs an instance `__dict__` and does not work on a class with `__slots__` alone.

Now the broken `CountCalls` decorator can be fixed: give it a `__get__` that binds the instance, the way functions do.

```python
>>> import types
>>> class MethodCountCalls(CountCalls):
...     def __get__(self, obj, objtype=None):
...         if obj is None:
...             return self
...         return types.MethodType(self, obj)
>>> class Greeter:
...     @MethodCountCalls
...     def hi(self, name):
...         return f"hi {name}"
>>> Greeter().hi("a"), Greeter.hi.calls
('hi a', 1)
```

`types.MethodType(self, obj)` creates a bound method whose function is the `CountCalls` instance, so calling it passes `obj` first. Function-based decorators never need this, which is one more reason to prefer them.

> **Coming from JS/TS.** `Object.defineProperty(proto, "price", { get, set })` installs accessors for one property on one object or prototype. A Python descriptor is a reusable object: write the class once, assign instances of it to as many class attributes as you like, and `__set_name__` tells each instance its name. A TypeScript accessor decorator is the closest JavaScript equivalent.

## Hooking attribute access

### `__getattr__` and `__getattribute__`

`__getattr__(self, name)` is called only when normal lookup fails, at step 5 above. It is the hook for computed or forwarded attributes:

```python
>>> class Settings:
...     def __init__(self, data):
...         self._data = data
...     def __getattr__(self, name):
...         try:
...             return self._data[name]
...         except KeyError:
...             raise AttributeError(
...                 f"no setting {name!r}") from None
>>> s = Settings({"debug": True, "port": 8080})
>>> s.port, s.debug
(8080, True)
>>> getattr(s, "host", "localhost"), hasattr(s, "host")
('localhost', False)
>>> s.prot
AttributeError: no setting 'prot'
```

Two rules keep `__getattr__` well behaved. It must raise `AttributeError` for names it does not handle, because `hasattr`, `getattr` with a default and `copy` rely on that exception; raising `KeyError` instead breaks them. And it must not depend on attributes that might not exist yet: if `_data` were missing (as it is while `copy` or `pickle` rebuilds an object without calling `__init__`), `self._data` would call `__getattr__` again, recursively. The same hook implements delegation: `return getattr(self._wrapped, name)` forwards every unknown attribute to a wrapped object.

`__getattribute__` is the other hook. It runs for **every** attribute read, existing or not; it is the method whose default implementation performs the five steps above:

```python
>>> class Traced:
...     def __init__(self):
...         self.x = 1
...     def __getattribute__(self, name):
...         print("get", name)
...         return super().__getattribute__(name)
>>> Traced().x
get x
1
```

Inside it, any `self.something` calls it again, so delegate to `super().__getattribute__` (or `object.__getattribute__(self, name)`). Implicit special-method lookups such as `len(obj)` bypass it. You will rarely need it; `__getattr__`, properties and descriptors cover almost every case.

### `__setattr__` and `__delattr__`

`__setattr__(self, name, value)` runs for every assignment to an attribute of the instance, including those in `__init__`; `__delattr__` does the same for `del`. To actually store a value, call `object.__setattr__`:

```python
>>> class ReadOnly:
...     def __init__(self, x):
...         object.__setattr__(self, "x", x)
...     def __setattr__(self, name, value):
...         raise AttributeError(f"{name} is read-only")
>>> r = ReadOnly(1)
>>> r.x
1
>>> r.x = 2
AttributeError: x is read-only
```

Frozen dataclasses work this way: the generated `__setattr__` raises `FrozenInstanceError`, and the generated `__init__` sets the fields with `object.__setattr__`.

> **Coming from JS/TS.** A `Proxy` with `get` and `set` traps corresponds to `__getattribute__` and `__setattr__`; a `get` trap that falls back to the target unless the property is missing corresponds to `__getattr__`. The difference is where they live: a Proxy wraps an existing object from outside, while the Python hooks are methods of the class, so every instance has them.

### Module `__getattr__`

A module can define a module-level `__getattr__(name)`, called when an attribute is not found in the module, and a `__dir__()` for `dir(module)`. The classic use is deprecating a name without breaking its users:

```python
# legacy_config.py
import warnings

TIMEOUT = 30


def __getattr__(name):
    if name == "OLD_TIMEOUT":
        warnings.warn("OLD_TIMEOUT: use TIMEOUT",
                      DeprecationWarning, stacklevel=2)
        return TIMEOUT
    raise AttributeError(
        f"module {__name__!r} has no attribute {name!r}")
```

```python
>>> import legacy_config
>>> legacy_config.TIMEOUT
30
```

Any other missing name, such as `legacy_config.NEW_NAME`, still raises `AttributeError: module 'legacy_config' has no attribute 'NEW_NAME'`, thanks to the final `raise`; a module `__getattr__` that forgets it silently returns `None` for every typo.
A script that does `print(legacy_config.OLD_TIMEOUT)` prints `30`, preceded on stderr by `DeprecationWarning: OLD_TIMEOUT: use TIMEOUT`, which Python attributes to the script's own line because of `stacklevel=2`. `from legacy_config import OLD_TIMEOUT` goes through the same hook. The other common use is loading expensive submodules or objects lazily, the first time they are asked for.

## Hooks for class creation

### `__init_subclass__`

When a class is created, Python calls `__init_subclass__` on its parent, passing the new class. It is an implicit classmethod, and keyword arguments in the class statement are passed on to it. That makes plugin registries and subclass validation a few lines long:

```python
>>> class Exporter:
...     registry = {}
...     def __init_subclass__(cls, /, fmt, **kwargs):
...         super().__init_subclass__(**kwargs)
...         Exporter.registry[fmt] = cls
>>> class CsvExporter(Exporter, fmt="csv"):
...     def export(self, rows):
...         return "\n".join(",".join(r) for r in rows)
>>> class JsonExporter(Exporter, fmt="json"):
...     pass
>>> sorted(Exporter.registry)
['csv', 'json']
>>> Exporter.registry["csv"]().export([["a", "b"]])
'a,b'
```

Defining the subclass is enough to register it; nothing else has to know about it. A subclass without the keyword fails at definition time: `class XmlExporter(Exporter): pass` raises `TypeError: Exporter.__init_subclass__() missing 1 required positional argument: 'fmt'`. The `super().__init_subclass__(**kwargs)` call keeps the hook cooperative under multiple inheritance (Chapter 6). The same hook is the place to check that a subclass defines a required attribute, and to raise `TypeError` early if it does not.

### `__class_getitem__`

`list[int]` calls `list.__class_getitem__(int)`, which returns a `types.GenericAlias`. Generic classes declared with the bracket syntax from Chapter 9 get the method automatically:

```python
>>> type(list[int])
<class 'types.GenericAlias'>
>>> class Box[T]:
...     pass
>>> Box[int], Box[int]().__class__
(__main__.Box[int], <class '__main__.Box'>)
```

Subscripting a class is for type hints; at run time `Box[int]()` creates a plain `Box`. Defining `__class_getitem__` by hand is rarely needed.

## Metaclasses

### `type` is the class of classes

Every object has a class, and classes are objects, so classes have a class too. For ordinary classes it is `type`:

```python
>>> type(42), type(int), type(type)
(<class 'int'>, <class 'type'>, <class 'type'>)
>>> def area(self):
...     return self.w * self.h
>>> Rect = type("Rect", (), {"w": 2, "h": 3, "area": area})
>>> Rect().area(), Rect.__name__
(6, 'Rect')
```

Called with three arguments, `type(name, bases, namespace)` creates a class. That is what a `class` statement does, in these steps:

1. Evaluate the bases and determine the **metaclass**: `type` unless a `metaclass=` keyword or a base class says otherwise.
2. Call the metaclass's `__prepare__` to create the namespace, normally an empty dict.
3. Execute the class body in that namespace.
4. Call `metaclass(name, bases, namespace)`. For `type`, this creates the class, calls `__set_name__` on the attributes, and then calls the parent's `__init_subclass__`.
5. Apply class decorators, bottom up, and bind the result to the name.

A **metaclass** is a subclass of `type` that customises these steps, or adds behaviour to the class objects themselves.

### A short metaclass

Special methods are looked up on the type, so methods defined on a metaclass apply to the class object. This metaclass makes a class of constants iterable and sized:

```python
>>> class ConstantsMeta(type):
...     def __iter__(cls):
...         for name, value in vars(cls).items():
...             if name.isupper():
...                 yield name, value
...     def __len__(cls):
...         return sum(1 for _ in cls)
>>> class HttpStatus(metaclass=ConstantsMeta):
...     OK = 200
...     NOT_FOUND = 404
>>> list(HttpStatus), len(HttpStatus)
([('OK', 200), ('NOT_FOUND', 404)], 2)
>>> type(HttpStatus).__name__
'ConstantsMeta'
```

This is how `list(Color)` and `len(Color)` work for enums: the class of an enum class is `enum.EnumType`, whose `__iter__`, `__len__`, `__getitem__` and `__call__` implement `Color["RED"]` and `Color(1)`. A metaclass can also override `__new__` to rewrite the namespace before the class exists, or `__call__` to control how instances are created.

### When not to use them

Metaclasses are inherited, and a class can have only one, so they compose badly: a class whose bases have unrelated metaclasses fails with `TypeError: metaclass conflict: the metaclass of a derived class must be a (non-strict) subclass of the metaclasses of all its bases`. That alone is a reason to avoid them in library code that others subclass. Almost every job has a simpler tool:

- Running code for each subclass, registering or validating it: `__init_subclass__`.
- Telling attributes their names: `__set_name__` on a descriptor.
- Adding methods to one class: a class decorator.
- Customising attribute access on instances: properties, descriptors and `__getattr__`.

You will meet metaclasses in libraries rather than write them: `abc.ABCMeta` (the metaclass of `ABC`, which tracks abstract methods), `enum.EnumType`, and ORMs such as SQLAlchemy, whose declarative base classes (Chapter 17) use class-creation hooks to turn annotated attributes into table columns.

## Introspection

Python programs can examine themselves at run time: list an object's attributes, read and set them by name, and inspect a function's parameters. This is how frameworks discover your code.

### `dir`, `vars`, `getattr`, `setattr` and `hasattr`

`vars(obj)` returns the instance `__dict__`; `dir(obj)` returns a sorted list of every name reachable through the object, including methods from the class and its bases. `getattr(obj, name, default)`, `setattr(obj, name, value)`, `hasattr(obj, name)` and `delattr(obj, name)` are the attribute operations with the name as a string. Together they give dispatch by name, the pattern of the standard `cmd` module:

```python
>>> class Shell:
...     def do_greet(self, arg):
...         return f"hello {arg}"
...     def do_quit(self, arg):
...         return "bye"
...     def run(self, line):
...         cmd, _, arg = line.partition(" ")
...         handler = getattr(self, f"do_{cmd}", None)
...         if handler is None:
...             return f"unknown command: {cmd}"
...         return handler(arg)
>>> sh = Shell()
>>> sh.run("greet ada"), sh.run("dance")
('hello ada', 'unknown command: dance')
>>> [n for n in dir(sh) if n.startswith("do_")]
['do_greet', 'do_quit']
```

Never pass unchecked user input straight to `getattr`: the `do_` prefix here is what stops a user from calling `run` or `__init__` by name.

### The `inspect` module

`inspect` answers questions about functions, classes and modules. The most useful function is `signature`:

```python
import inspect


def connect(host: str, port: int = 5432, *, ssl=True):
    """Open a connection."""
    return host, port, ssl


sig = inspect.signature(connect)
print(sig)
for param in sig.parameters.values():
    print(param.name, param.kind.name, param.annotation)
bound = sig.bind("db", ssl=False)
bound.apply_defaults()
print(bound.arguments)
print(inspect.getsource(connect).splitlines()[0])
print(inspect.isfunction(connect), inspect.isclass(connect))
```

```text
(host: str, port: int = 5432, *, ssl=True)
host POSITIONAL_OR_KEYWORD <class 'str'>
port POSITIONAL_OR_KEYWORD <class 'int'>
ssl KEYWORD_ONLY <class 'inspect._empty'>
{'host': 'db', 'port': 5432, 'ssl': False}
def connect(host: str, port: int = 5432, *, ssl=True):
True False
```

Each `Parameter` has a `name`, a `kind`, a `default` and an `annotation`, with `Parameter.empty` standing for "none". `sig.bind(...)` matches arguments to parameters exactly as a call would, without calling the function, and raises `TypeError` on a mismatch: `sig.bind()` raises `TypeError: missing a required argument: 'host'`. This is how FastAPI works out, from your handler's signature, which parameters come from the path, the query string or the body (Chapter 16). `getsource` reads the source file, so it fails for functions defined where no file exists, such as some interactive sessions.

Other functions you will use: `inspect.getmembers(obj, predicate)` for a filtered `dir`, the predicates `isfunction`, `ismethod`, `isclass` and `iscoroutinefunction`, `inspect.unwrap` to get past decorators, and `annotationlib.get_annotations` (Chapter 9) to read annotations safely.

> **Coming from JS/TS.** `vars` and `dir` play the role of `Object.keys` and `Reflect.ownKeys` plus a walk up the prototype chain, and `getattr`/`setattr` are `obj[name]` and `obj[name] = v`, which Python keeps separate from item access. JavaScript has nothing like `inspect.signature`: `fn.length` counts parameters and `fn.toString()` returns the source, and TypeScript types are gone at run time. Python keeps names, defaults and annotations on the function object, which is why a framework can build validation and documentation from a plain function definition.

## Mental model checklist

- `@deco` above a definition means `name = deco(name)`, run once when the definition executes; stacked decorators apply bottom up.
- A decorator with arguments is a factory: `@deco(args)` calls `deco(args)` and applies the decorator it returns.
- `functools.wraps` copies the name, docstring and other metadata to the wrapper and sets `__wrapped__`.
- A descriptor is a class attribute with `__get__`; with `__set__` or `__delete__` it is a data descriptor and beats the instance `__dict__`.
- Functions are non-data descriptors, which is how methods bind; `property`, `classmethod`, `staticmethod`, slots and `cached_property` are descriptors too.
- `__getattr__` runs only for missing attributes; `__getattribute__` and `__setattr__` run for every access.
- Classes are created by their metaclass, `type` by default; `__set_name__`, `__init_subclass__` and class decorators run during or right after creation.

## Key takeaways

- Write decorators as functions with `*args, **kwargs` wrappers and always apply `functools.wraps`.
- For decorators with arguments, remember the three levels and the parentheses at the use site.
- A decorator that registers and returns the function unchanged is the simplest and most testable kind.
- Use a descriptor with `__set_name__` when the same property logic repeats across fields; store per-instance values on the instance.
- Class-based decorators need `__get__` to work on methods; function-based ones work everywhere.
- `__getattr__` must raise `AttributeError` for unknown names and must not recurse on missing state.
- Use module `__getattr__` to deprecate names and `__init_subclass__` for registries and subclass checks.
- Reach for a metaclass last, after `__init_subclass__`, class decorators and descriptors.
- `inspect.signature` and `sig.bind` let your code read and check other functions' parameters, the basis of framework dependency injection.

## Review Questions

1. What does `@log` above `def f(): ...` mean, written without the `@`? When does `log` run?
2. What does this print?

    ```python
    def deco(fn):
        print("deco", fn.__name__)
        return fn

    @deco
    def a(): pass

    print("defined")
    a(); a()
    ```

3. Without `functools.wraps`, what do `wrapped.__name__` and `wrapped.__doc__` return for a decorated function, and why does it matter?
4. Name four things `functools.wraps(fn)` does to the wrapper.
5. Write a decorator `log_calls` that prints the function name and arguments before each call and returns the result unchanged.
6. Explain the three nested functions in a decorator factory such as `retry(times=3)`.
7. A developer writes `@retry` instead of `@retry(times=3)`. When does the error appear, and what is it?
8. In what order are the decorators applied, and in what order do their wrappers run when `f()` is called?

    ```python
    @a
    @b
    def f(): ...
    ```

9. Why should a registering decorator such as `@app.get("/")` return the original function?
10. A decorator stores a call count in `wrapper.calls`. Applied to a method, is the count per instance or shared? Why?
11. Why does a class-based decorator with `__call__` break when applied to a method, and how do you fix it?
12. What should a class decorator return, and why not a wrapper object?
13. What three methods make up the descriptor protocol, and what arguments does `__get__` receive when the attribute is read through an instance and through the class?
14. When is `__set_name__` called, and with which arguments?
15. Find the bug:

    ```python
    class NonNegative:
        def __set_name__(self, owner, name):
            self.name = name
        def __get__(self, obj, objtype=None):
            return self.value
        def __set__(self, obj, value):
            if value < 0:
                raise ValueError(self.name)
            self.value = value
    ```

16. What is the difference between a data and a non-data descriptor? List the steps of `obj.name` lookup.
17. Why can an instance attribute shadow a method but not a property?
18. What does `Point.__dict__["show"].__get__(p, Point)` return, and what does `Point.__dict__["show"].__get__(None, Point)` return?
19. How does `functools.cached_property` avoid calling `__get__` after the first access? What does `del obj.attr` do to it?
20. What does `Pixel.__dict__["x"]` show for a class with `__slots__ = ("x",)`, and what kind of descriptor is it?
21. When is `__getattr__` called, and when is `__getattribute__` called? Which one should you usually implement?
22. A `__getattr__` raises `KeyError` for unknown names. What breaks?
23. Write a module-level `__getattr__` that keeps `OLD_NAME` working with a `DeprecationWarning` and maps it to `NEW_NAME`.
24. Write a base class `Command` whose subclasses register themselves in `Command.registry` under a `name=` keyword given in the class statement.
25. What does `type("Point", (), {"x": 0})` create? Which metaclass creates ordinary classes?
26. How do `len(Color)` and `list(Color)` work for an `Enum` class, given that special methods are looked up on the type?
27. Name three alternatives to a metaclass and the job each one does.
28. How can a framework find out, without calling a function, which parameters it takes and whether a given set of arguments matches them?
