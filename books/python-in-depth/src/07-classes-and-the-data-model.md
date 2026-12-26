# Classes and the Data Model

Python classes look like JavaScript classes with different punctuation, and for simple cases they behave like them too. The model underneath is different, though. There is no `new` and no `this`: a method receives its instance as an explicit first parameter, and it stays bound when you pass the method around. Attributes are not declared; they are entries in dictionaries, found at run time by searching the instance, then its class, then the base classes. And operators and built-in functions work on your objects because they call methods with special names, such as `__eq__`, `__len__` and `__add__`. That protocol is the **data model**, and it is what makes a class of yours feel like a built-in type.

This chapter covers classes from the ground up, the special methods you will actually write, properties, inheritance and the method resolution order, and then the standard library tools that write most classes for you: `dataclasses` and `enum`. It ends with abstract base classes, protocols and `__slots__`. The machinery behind it all (descriptors, `__getattr__`, metaclasses) is the subject of Chapter 10.

All results in this chapter were produced by CPython 3.15.2. Short examples are shown as REPL sessions.

## Defining a class

A `class` statement creates a class object. Calling the class creates an instance:

```python
>>> class Point:
...     def __init__(self, x, y):
...         self.x = x
...         self.y = y
...     def norm(self):
...         return (self.x ** 2 + self.y ** 2) ** 0.5
>>> p = Point(3, 4)
>>> p.x, p.norm()
(3, 5.0)
>>> type(p), isinstance(p, Point)
(<class '__main__.Point'>, True)
>>> vars(p)
{'x': 3, 'y': 4}
```

There is no `new`: a class is callable, and calling it is how you construct. `__init__` receives the freshly created object as its first parameter and initialises it; it must return `None`. Arguments are checked as for any function, so `Point(1)` raises `TypeError: Point.__init__() missing 1 required positional argument: 'y'`.

The first parameter of every method is the instance. It is called `self` by universal convention, but nothing in the language requires the name. Inside a method there is no implicit scope for attributes: `x` is a local or global variable, and only `self.x` is the attribute.

Attributes are created by assigning to them, usually in `__init__`, and stored in the instance's `__dict__`, which `vars(p)` returns. Nothing stops code from adding an attribute later (`p.label = "origin"`), which is flexible and also how typos in attribute names go unnoticed. Type checkers catch most of those, and `__slots__` (at the end of this chapter) forbids them.

### Methods and bound methods

A method is an ordinary function stored on the class. Reading it through an instance produces a **bound method**, which remembers the instance:

```python
>>> f = p.norm
>>> type(f), f.__self__ is p, type(Point.norm)
(<class 'method'>, True, <class 'function'>)
>>> f(), Point.norm(p)
(5.0, 5.0)
```

`p.norm()` is `Point.norm(p)`: Python finds the function on the class and passes `p` as `self`. The REPL shows the bound method as `<bound method Point.norm of <__main__.Point object at 0x...>>`. A bound method keeps its instance wherever it goes, so you can hand `p.norm` to a callback, a thread or `map` and it still works. Calling a method through the class without an instance fails with `TypeError: Point.norm() missing 1 required positional argument: 'self'`. Chapter 10 shows the mechanism: functions are descriptors, and binding happens on attribute access.

> **Coming from JS/TS.** In JavaScript, `this` is decided at the call site, so `const f = obj.method; f()` loses it and you reach for `.bind(this)` or arrow functions in class fields. Python has none of that problem: `obj.method` is already bound. The price is the explicit `self` parameter, and the classic beginner bug is forgetting `self.` in front of an attribute, which reads a global or creates a local instead.

### `__init__` and `__new__`

Calling `Point(3, 4)` runs two steps: `Point.__new__(Point, 3, 4)` creates the object, then `__init__` initialises it (unless `__new__` returns an object that is not an instance of `Point`, in which case `__init__` is skipped). `__new__` receives the class rather than an instance and must return the new object. You almost never write it. The one common reason is subclassing an immutable type such as `float` or `tuple`, whose value is already fixed by the time `__init__` runs, so validating or transforming the value has to happen in `__new__`, which ends with `return super().__new__(cls, value)`. Singletons and instance caches are the other uses; a module-level instance or a factory function is usually simpler.

## Class attributes and instance attributes

An assignment in the class body creates a **class attribute**, shared by all instances. An assignment to `self.name` creates an **instance attribute**:

```python
>>> class Dog:
...     species = "Canis familiaris"
...     count = 0
...     def __init__(self, name):
...         self.name = name
...         Dog.count += 1
>>> a, b = Dog("Rex"), Dog("Fido")
>>> a.species, Dog.count
('Canis familiaris', 2)
>>> a.species = "wolf"
>>> a.species, b.species, Dog.species
('wolf', 'Canis familiaris', 'Canis familiaris')
>>> vars(a)
{'name': 'Rex', 'species': 'wolf'}
```

Reading `a.species` finds the class attribute, but assigning `a.species` creates an instance attribute that **shadows** it for `a` alone. That is why the counter is updated as `Dog.count += 1`: `self.count += 1` would read the class value, add one and store the result on the instance, leaving `Dog.count` at zero.

The trap is a mutable class attribute. Mutating it through any instance changes the one object that every instance shares:

```python
>>> class Basket:
...     items = []
...     def add(self, item):
...         self.items.append(item)
>>> b1, b2 = Basket(), Basket()
>>> b1.add("apple")
>>> b2.items
['apple']
```

`self.items.append` reads `items` (found on the class) and mutates it; no assignment happens, so no instance attribute is created. It is the mutable default argument from Chapter 4 in another form, and the fix is the same: create the list per instance, in `__init__` (`self.items = []`).

> **Coming from JS/TS.** A class field in JavaScript, `items = [];`, is an initialiser that runs for each new instance. The same line in a Python class body runs once, when the class is created, and puts one list on the class, like a property on the prototype. Per-instance state goes in `__init__`. Dataclasses (later in this chapter) let you write per-instance fields in the class body, and they refuse a bare `[]` default for exactly this reason.

### How attribute lookup works

Reading `obj.name` searches the instance's `__dict__`, then the class, then the base classes in the order given by the class's `__mro__` (covered below). The first hit wins; if there is none, Python raises `AttributeError`. Writing `obj.name = value` normally goes to the instance's `__dict__`. This is the JavaScript prototype chain with classes as the links; `a.species` above was found on the class until the assignment put an instance attribute in front of it.

Two refinements come in later sections and in Chapter 10: properties and other "data descriptors" on the class take priority over the instance `__dict__` on both reads and writes (and `__slots__` removes `__dict__` altogether), and a class can define `__getattr__` to handle names that lookup did not find. Classes are also open: assigning a function to `Point.label` later adds a method to every existing instance. That is called monkey-patching, and outside tests it is best avoided.

### The class body is a scope, but not an enclosing one

Chapter 4 promised this detail. The class body runs like a function body, and its names become the class attributes. But methods defined in it do not see those names as variables. If `class Grid` sets `size = 3` in its body and has a method `cells` that returns `size * size`, then `Grid().cells()` raises `NameError: name 'size' is not defined. Did you mean: 'self.size'?`. LEGB lookup skips class scopes, so inside a method you write `self.size` (or `Grid.size`). The same applies to the body of a comprehension written directly in the class body: `rows = [size * i for i in range(3)]` raises a `NameError` for `size` while the class is being created. Only the outermost iterable, `range(3)` here, is evaluated in the class scope.

## The data model: special methods

Every operator and many built-in functions are defined by **special methods**, also called dunder methods for their double underscores. `len(x)` calls `type(x).__len__(x)`, `a + b` calls `type(a).__add__(a, b)`, `x[k]` calls `type(x).__getitem__(x, k)`, `for` calls `__iter__`, and `with` calls `__enter__` and `__exit__` (Chapter 7). Define the method and your class supports the syntax.

Python looks special methods up on the **type**, not on the instance, so assigning one to an instance does nothing for the operator. You never call them directly in normal code either: write `len(x)`, not `x.__len__()`.

### `__repr__` and `__str__`

Without them, an object prints as `<__main__.Point object at 0x...>`. `__repr__` is the developer's view, shown by the REPL, debuggers, logs and containers; `__str__` is the user's view, used by `print` and `str()` and f-strings:

```python
>>> class Money:
...     def __init__(self, amount, code):
...         self.amount, self.code = amount, code
...     def __repr__(self):
...         return f"Money({self.amount!r}, {self.code!r})"
...     def __str__(self):
...         return f"{self.amount:.2f} {self.code}"
>>> m = Money(9.5, "EUR")
>>> m
Money(9.5, 'EUR')
>>> f"{m}", f"{m!r}", [m]
('9.50 EUR', "Money(9.5, 'EUR')", [Money(9.5, 'EUR')])
```

Always write `__repr__`, ideally returning text that looks like the expression that would recreate the object; the `!r` conversion makes nested values show their own repr, quotes included. Write `__str__` only when users need a different presentation: if it is missing, `str()` falls back to `__repr__`. Note that a list shows the repr of its items even when you print the list. A third method, `__format__`, handles format specs such as `f"{m:>12}"`; without it, any non-empty spec raises `TypeError: unsupported format string passed to Money.__format__`. Most classes don't need one.

### Equality and hashing

By default `==` compares identity, like `is`. Define `__eq__` to compare values:

```python
>>> class Point:
...     def __init__(self, x, y):
...         self.x, self.y = x, y
...     def __repr__(self):
...         return f"Point({self.x}, {self.y})"
...     def __eq__(self, other):
...         if not isinstance(other, Point):
...             return NotImplemented
...         return (self.x, self.y) == (other.x, other.y)
>>> Point(1, 2) == Point(1, 2), Point(1, 2) == (1, 2)
(True, False)
>>> hash(Point(1, 2))
TypeError: unhashable type: 'Point'
>>> print(Point.__hash__)
None
```

**Return `NotImplemented` for types you don't handle.** It is a special singleton (not the `NotImplementedError` exception) that tells Python to try the other operand's method, and if that also declines, to fall back to identity comparison, which gives `False`. Returning `False` yourself would stop the other type from ever handling the comparison, and raising an exception would break `x in some_list` for mixed lists. You don't need `__ne__` either: `!=` inverts the result of `__eq__`.

**Defining `__eq__` makes instances unhashable.** Sets and dict keys rely on the rule that equal objects have equal hashes. The inherited hash is based on identity, which would break that rule as soon as two distinct objects compare equal, so Python sets `__hash__` to `None` in any class that defines `__eq__` without `__hash__`. Putting an instance in a set then fails with `TypeError: cannot use 'Point' as a set element (unhashable type: 'Point')`. If the object is immutable in practice, hash the same fields that `__eq__` compares. Here a subclass inherits `__eq__` and defines `__hash__`, overriding the inherited `None`:

```python
>>> class HPoint(Point):
...     def __hash__(self):
...         return hash((self.x, self.y))
>>> p = HPoint(1, 2)
>>> ps = {p}
>>> HPoint(1, 2) in ps
True
>>> p.x = 5
>>> HPoint(1, 2) in ps, HPoint(5, 2) in ps, p in ps
(False, False, False)
```

Mutating an object while it sits in a set or as a dict key strands it: it is stored under its old hash, so no lookup finds it, not even with the object itself. Only hash state that never changes. A frozen dataclass, shown later, gets `__eq__` and `__hash__` right without any code.

### Ordering and `functools.total_ordering`

The comparison operators map to `__lt__`, `__le__`, `__gt__` and `__ge__`. Python reflects them: if `a > b` is not handled by `a`, it tries `b < a`. Writing all four is tedious, so `functools.total_ordering` derives the rest from `__eq__` and one of them:

```python
>>> from functools import total_ordering
>>> @total_ordering
... class Version:
...     def __init__(self, text):
...         self.text = text
...         self.key = tuple(map(int, text.split(".")))
...     def __repr__(self):
...         return f"Version({self.text!r})"
...     def __eq__(self, other):
...         return self.key == other.key
...     def __lt__(self, other):
...         return self.key < other.key
>>> vs = [Version("1.10"), Version("1.2.3"), Version("1.9")]
>>> sorted(vs)
[Version('1.2.3'), Version('1.9'), Version('1.10')]
>>> Version("2.0") >= Version("1.99"), max(vs)
(True, Version('1.10'))
```

The `isinstance` checks are left out to keep the example short; real code should have them, as in `Point`. Comparing tuples of numbers gives the right answer where comparing the strings would put `"1.10"` before `"1.2.3"`. `sorted`, `min` and `max` only need `__lt__`. Without any ordering method, `sorted` fails with `TypeError: '<' not supported between instances of 'Version' and 'Version'`. When objects have no single natural order, don't define one: pass `key=` to `sorted` instead.

### Containers: `__len__`, `__getitem__`, `__contains__`, `__iter__`, `__bool__`

A class with `__len__` and `__getitem__` already behaves like a sequence:

```python
>>> class Playlist:
...     def __init__(self, *songs):
...         self.songs = list(songs)
...     def __len__(self):
...         return len(self.songs)
...     def __getitem__(self, index):
...         return self.songs[index]
>>> pl = Playlist("Intro", "Verse", "Outro")
>>> len(pl), pl[0], pl[-1], pl[1:]
(3, 'Intro', 'Outro', ['Verse', 'Outro'])
>>> "Verse" in pl, list(pl), bool(Playlist())
(True, ['Intro', 'Verse', 'Outro'], False)
```

Several things happened without code. `pl[1:]` passed a `slice` object to `__getitem__`, which handed it to the list. `in` and `list()` worked because, when a class has no `__iter__`, Python falls back to calling `__getitem__` with 0, 1, 2 and so on until it raises `IndexError`. And `bool(Playlist())` is `False` because truthiness uses `__bool__` if it exists, otherwise `__len__` (zero is false), otherwise every object is true.

For anything beyond a demo, define the protocol methods explicitly. `__iter__` returns an iterator, most easily written as a generator (Chapter 5): `yield from self.songs`. `__contains__(self, item)` implements `in`; without it, `in` iterates and compares every item, which is slow for large or set-like containers. `__setitem__` and `__delitem__` support `x[k] = v` and `del x[k]`, and `__reversed__` supports `reversed(x)`. The easier route is to inherit from an abstract base class in `collections.abc`: subclass `Sequence`, define `__len__` and `__getitem__`, and it supplies `__iter__`, `__contains__`, `__reversed__`, `index` and `count`.

Remember that special methods are looked up on the type: after `pl.__len__ = lambda: 99`, `pl.__len__()` returns `99` but `len(pl)` is still `3`.

### Operator overloading and `NotImplemented`

Arithmetic operators map to methods too: `+` to `__add__`, `-` to `__sub__`, `*` to `__mul__`, `/` to `__truediv__`, `//` to `__floordiv__`, `%` to `__mod__`, `**` to `__pow__`, `@` to `__matmul__`, `&`, `|` and `^` to `__and__`, `__or__` and `__xor__`. Unary minus is `__neg__` and `abs()` is `__abs__`.

```python
>>> class Vector:
...     def __init__(self, x, y):
...         self.x, self.y = x, y
...     def __repr__(self):
...         return f"Vector({self.x}, {self.y})"
...     def __add__(self, other):
...         if not isinstance(other, Vector):
...             return NotImplemented
...         return Vector(self.x + other.x, self.y + other.y)
...     def __mul__(self, k):
...         if not isinstance(k, (int, float)):
...             return NotImplemented
...         return Vector(self.x * k, self.y * k)
...     __rmul__ = __mul__
>>> v = Vector(3, 4)
>>> v + Vector(1, 1), v * 2, 2 * v
(Vector(4, 5), Vector(6, 8), Vector(6, 8))
```

`v + 1` raises `TypeError: unsupported operand type(s) for +: 'Vector' and 'int'`. For `2 * v`, Python first calls `int.__mul__(2, v)`, which returns `NotImplemented` because `int` knows nothing about vectors. It then tries the **reflected** method on the right operand, `v.__rmul__(2)`. Every binary operator has a reflected form (`__radd__`, `__rsub__` and so on); `__rmul__ = __mul__` reuses the same function because scaling is commutative. When both sides decline, Python raises a `TypeError` like the one for `v + 1`.

Augmented assignment, `v += w`, calls `__iadd__` if the class defines it (mutable types use it to update in place) and otherwise falls back to `v = v + w`, which binds `v` to a new object. One consequence: `sum(vectors)` fails, because `sum` starts from `0` and `0 + Vector(...)` is unsupported. Pass a start value instead, as in `sum(vectors, Vector(0, 0))`.

> **Coming from JS/TS.** JavaScript has no operator overloading; `valueOf` and `Symbol.toPrimitive` only convert an object to a primitive. In Python it is everywhere in the standard library: `Decimal` and `Fraction` arithmetic, `datetime - timedelta`, set operators, and `pathlib`'s `/` that joins paths. Use it when the operator's meaning is obvious to a reader, and prefer named methods when it is not.

### `__call__`

An instance with a `__call__` method can be called like a function. It is a function that carries state in attributes:

```python
>>> class RateLimiter:
...     def __init__(self, limit):
...         self.limit = limit
...         self.calls = 0
...     def __call__(self):
...         self.calls += 1
...         return self.calls <= self.limit
>>> allow = RateLimiter(2)
>>> allow(), allow(), allow()
(True, True, False)
```

`callable(allow)` is `True`, and the count is available as `allow.calls`. This is the class-based alternative to a closure (Chapter 4). Prefer the closure for one piece of state; use the class when the state needs to be inspected or reset, or when the object needs other methods too.

## Properties and "private" names

### Properties

A **property** looks like an attribute to the caller but runs a method. It is how a class computes a value on demand, or validates an assignment:

```python
>>> class Temperature:
...     def __init__(self, celsius):
...         self.celsius = celsius
...     @property
...     def celsius(self):
...         return self._celsius
...     @celsius.setter
...     def celsius(self, value):
...         if value < -273.15:
...             raise ValueError("below absolute zero")
...         self._celsius = value
...     @property
...     def fahrenheit(self):
...         return self._celsius * 9 / 5 + 32
>>> t = Temperature(25)
>>> t.celsius, t.fahrenheit
(25, 77.0)
>>> t.celsius = -300
ValueError: below absolute zero
```

`@property` turns the first `celsius` method into a getter, and `@celsius.setter` adds a setter to the same property. `__init__` assigns `self.celsius`, not `self._celsius`, so the validation runs on construction too. The value itself lives in `_celsius`; storing it under the property's own name inside the setter would call the setter again, endlessly, until `RecursionError`. A property without a setter is read-only: `t.fahrenheit = 100` raises `AttributeError: property 'fahrenheit' of 'Temperature' object has no setter`.

Because a property is used exactly like an attribute, the Python habit is to start with plain public attributes and turn one into a property only when it needs logic. No caller changes, so there is no reason to write Java-style `get_x` and `set_x` methods up front. For a value that is expensive to compute and never changes, `functools.cached_property` computes it on first access and stores it in the instance `__dict__`. Properties are built on descriptors, which Chapter 10 takes apart.

### `_name` and `__name`

Python has no access modifiers. A single leading underscore marks a name as internal by **convention**: linters and editors respect it, `from module import *` skips it, and nothing else enforces it. A double leading underscore (without trailing underscores) triggers **name mangling**:

```python
>>> class Account:
...     def __init__(self, owner):
...         self._owner = owner
...         self.__audit = []
>>> acc = Account("ada")
>>> acc.__audit
AttributeError: 'Account' object has no attribute '__audit'
>>> vars(acc)
{'_owner': 'ada', '_Account__audit': []}
```

Inside the class body, the compiler rewrites `__audit` to `_Account__audit`. The purpose is to stop a subclass from accidentally overwriting a base class's internals by using the same name, not to hide anything: `acc._Account__audit` works fine. Use `_name` for internals; use `__name` rarely, in classes designed to be subclassed by code you don't control.

> **Coming from JS/TS.** TypeScript's `private` is erased at compile time, and JavaScript's `#field` is truly private. Python is closer to TypeScript without the compiler check: privacy is a convention that tools report and the runtime ignores.

## Inheritance

A class lists its base classes in parentheses. It inherits everything and can override any method; `super()` reaches the overridden version:

```python
>>> class Animal:
...     def __init__(self, name):
...         self.name = name
...     def speak(self):
...         return f"{self.name} makes a sound"
...     def describe(self):
...         return f"{type(self).__name__}: {self.speak()}"
>>> class Dog(Animal):
...     def __init__(self, name, breed):
...         super().__init__(name)
...         self.breed = breed
...     def speak(self):
...         return f"{self.name} barks"
>>> d = Dog("Rex", "collie")
>>> d.describe()
'Dog: Rex barks'
>>> isinstance(d, Animal), type(d) is Animal
(True, False)
```

`describe` is defined in `Animal`, but `self.speak()` finds `Dog.speak`, because lookup starts at the instance's class. Every class ultimately inherits from `object`, which supplies the defaults for `__repr__`, `__eq__`, `__hash__` and the rest.

A subclass `__init__` replaces the base one completely. Python does not call the base `__init__` for you, so if you forget `super().__init__(name)`, the instance has no `name` and the error appears later, as an `AttributeError` somewhere else. `isinstance(x, Base)` is the right test in almost all code, because it accepts subclasses; `type(x) is Base` does not.

> **Coming from JS/TS.** `super().__init__(...)` is `super(...)` in a JavaScript constructor, but Python neither requires it nor checks that you called it, and you may call it anywhere in `__init__`. `super()` without arguments works in any method because the compiler records which class the method was defined in.

### Multiple inheritance and the MRO

A class can have several bases. Python then needs a single order in which to search them, the **method resolution order** (MRO), computed by the C3 linearisation algorithm and stored in `__mro__`:

```python
>>> class Base:
...     def save(self):
...         print("Base.save")
>>> class Timestamped(Base):
...     def save(self):
...         print("Timestamped.save")
...         super().save()
>>> class Validated(Base):
...     def save(self):
...         print("Validated.save")
...         super().save()
>>> class Model(Timestamped, Validated):
...     pass
>>> Model().save()
Timestamped.save
Validated.save
Base.save
>>> [c.__name__ for c in Model.__mro__]
['Model', 'Timestamped', 'Validated', 'Base', 'object']
```

C3 guarantees three things: a class comes before its bases, the bases keep the left-to-right order in which the class lists them, and every class appears exactly once. So the shared `Base` runs once, at the end, rather than once per path through the diamond.

The surprise is in `Timestamped.save`: its `super().save()` called `Validated.save`, a class that `Timestamped` knows nothing about. `super()` does not mean "my parent". It means "the next class after mine in the MRO **of the instance's class**". That is what lets independent classes cooperate, as long as every method in the chain calls `super()` and they all accept compatible arguments. For `__init__`, the usual pattern is for each class to take its own keyword arguments and pass the rest on with `**kwargs`.

When no order satisfies the rules, the class statement itself fails. With `class Y(X)`, writing `class Z(X, Y)` asks for `X` before its own subclass `Y`, and raises `TypeError: Cannot create a consistent method resolution order (MRO) for bases X, Y`.

### Mixins

A **mixin** is a small class that adds one capability and is meant to be combined with others, not instantiated on its own:

```python
>>> import json
>>> class JsonMixin:
...     def to_json(self):
...         return json.dumps(vars(self))
>>> class ReprMixin:
...     def __repr__(self):
...         args = ", ".join(
...             f"{k}={v!r}" for k, v in vars(self).items())
...         return f"{type(self).__name__}({args})"
>>> class User(ReprMixin, JsonMixin):
...     def __init__(self, name, email):
...         self.name, self.email = name, email
>>> u = User("ada", "ada@example.com")
>>> u
User(name='ada', email='ada@example.com')
>>> u.to_json()
'{"name": "ada", "email": "ada@example.com"}'
```

Multiple inheritance stays manageable with a few rules. Mixins hold no state and have no `__init__` (or a cooperative one that calls `super().__init__(**kwargs)`). They do one thing and are named for it. They come before the main base class in the list of bases, so their methods take priority. And the hierarchy stays shallow: when a class needs another object's behaviour rather than its identity, store that object in an attribute (composition) instead of inheriting from it.

> **Coming from JS/TS.** JavaScript classes have single inheritance, and mixins are built with `Object.assign` on the prototype or class factories such as `const Json = (B) => class extends B {...}`. Python's multiple inheritance gives the same result directly, with the MRO deciding the order the factories would have decided.

## Dataclasses

Most classes in application code are records: a few fields, a constructor that stores them, a repr, and equality. The `dataclasses` module writes all of that from type annotations:

```python
>>> from dataclasses import dataclass, field
>>> @dataclass
... class Item:
...     name: str
...     price: float
...     quantity: int = 0
>>> a = Item("pen", 1.5)
>>> a
Item(name='pen', price=1.5, quantity=0)
>>> a == Item("pen", 1.5, 0)
True
```

The `@dataclass` decorator reads the annotated class attributes in order and generates `__init__`, `__repr__` and `__eq__` (which compares the fields as a tuple). The result is an ordinary class with ordinary, mutable instances and ordinary methods; nothing slows down attribute access. A few rules:

- Only **annotated** names become fields. `discount = 0.1` without an annotation is a plain class attribute, and `typing.ClassVar[float]` marks an annotated one as a class attribute too.
- Annotations are not checked at run time: `Item(42, "free")` works. Type checkers check them, and Pydantic models (Chapter 16) validate them.
- Because `__eq__` is generated, `__hash__` is set to `None` and instances are unhashable, unless the dataclass is frozen.
- Fields without defaults must come before fields with defaults, just like function parameters; otherwise the decorator raises `TypeError: non-default argument 'b' follows default argument 'a'`.

### `field()`: defaults and options

A mutable default must be created per instance, so dataclasses refuse `tags: list = []` with `ValueError: mutable default <class 'list'> for field tags is not allowed: use default_factory`. `field(default_factory=...)` calls a function for each new instance. `field` also controls how a field takes part in the generated methods:

```python
>>> @dataclass
... class Order:
...     id: int
...     tags: list[str] = field(default_factory=list)
...     note: str = field(default="", repr=False)
>>> o1, o2 = Order(1), Order(2)
>>> o1.tags.append("rush")
>>> o1, o2
(Order(id=1, tags=['rush']), Order(id=2, tags=[]))
```

`repr=False` leaves a field out of the repr (useful for secrets and long text), `compare=False` leaves it out of `__eq__` and ordering, and `init=False` leaves it out of the constructor, so it must have a default or be set in `__post_init__`. A private cache, for example, would be `_cache: dict = field(default_factory=dict, init=False, repr=False, compare=False)`.

The generated `__init__` calls `__post_init__`, if you define one, after storing the fields. It is the place for validation and derived fields:

```python
>>> @dataclass
... class Span:
...     start: int
...     stop: int
...     length: int = field(init=False)
...     def __post_init__(self):
...         if self.stop < self.start:
...             raise ValueError("stop before start")
...         self.length = self.stop - self.start
>>> Span(2, 7)
Span(start=2, stop=7, length=5)
>>> Span(7, 2)
ValueError: stop before start
```

### `frozen`, `order`, `slots` and `kw_only`

The decorator takes options. The four you will use most:

```python
>>> @dataclass(frozen=True, order=True)
... class Version:
...     major: int
...     minor: int = 0
...     patch: int = 0
>>> v = Version(1, 4)
>>> v < Version(1, 10), max(Version(2), v)
(True, Version(major=2, minor=0, patch=0))
```

- `frozen=True` makes assignment to fields raise an exception (`v.minor = 5` raises `dataclasses.FrozenInstanceError: cannot assign to field 'minor'`) and generates `__hash__` from the fields, so instances can be dict keys, set members and `functools.cache` arguments. The freeze is shallow: a list stored in a frozen instance can still be mutated. To assign a derived field inside `__post_init__` on a frozen dataclass, call `object.__setattr__(self, "length", ...)` (Chapter 10).
- `order=True` generates `<`, `<=`, `>` and `>=`, comparing the fields as tuples in definition order. Order the fields so that this is meaningful, or write `__lt__` yourself.
- `slots=True` generates `__slots__` (see the end of the chapter), so instances use less memory and reject unknown attributes.
- `kw_only=True` makes every field keyword-only in `__init__`. That also lifts the rule about defaults coming last.

```python
>>> @dataclass(slots=True, kw_only=True)
... class Config:
...     host: str
...     port: int = 8080
...     debug: bool = False
>>> Config(host="localhost", debug=True)
Config(host='localhost', port=8080, debug=True)
```

`Config("localhost")` raises `TypeError: Config.__init__() takes 1 positional argument but 2 were given`. With `slots=True`, a misspelled assignment such as `cfg.prot = 9090` raises `AttributeError: 'Config' object has no attribute 'prot' and no __dict__ for setting new attributes` instead of silently creating a new attribute. For a mix of positional and keyword-only fields, use `field(kw_only=True)` on individual fields, or put a `_: KW_ONLY` pseudo-field (from `dataclasses`) before the keyword-only ones.

### Copies with changes, and conversion to dicts

Frozen objects are changed by making modified copies. `dataclasses.replace` does that, and since 3.13 the generic `copy.replace` does the same for dataclasses, named tuples, `datetime` objects and any class that defines `__replace__`:

```python
>>> import copy
>>> from dataclasses import replace, asdict, astuple
>>> replace(v, patch=1)
Version(major=1, minor=4, patch=1)
>>> copy.replace(v, minor=5)
Version(major=1, minor=5, patch=0)
>>> asdict(v), astuple(v)
({'major': 1, 'minor': 4, 'patch': 0}, (1, 4, 0))
```

Both functions build the copy by calling `__init__`, so `__post_init__` validation runs again, and an unknown field name is a `TypeError`. `asdict` converts recursively, including dataclasses nested in lists and dicts, and copies the values, which makes `json.dumps(asdict(obj))` the quick way to serialise one. `astuple` does the same into a tuple.

> **Coming from JS/TS.** A dataclass is what a TypeScript class with constructor parameter properties (`constructor(public name: string, public price: number)`) would be if it also generated `equals` and `toString`. `replace(v, patch=1)` is `{ ...v, patch: 1 }`, except that the result is still a `Version` and goes through its constructor. Where TypeScript code uses a plain object type for a record, Python code uses a dataclass; a `dict` is for data with keys that vary.

When to use what: a **dataclass** for your own records, frozen when they are values; a **named tuple** (Chapter 3) when the record must also be a tuple; a **dict** or `TypedDict` (Chapter 9) for JSON-shaped data passed through unchanged; a **Pydantic** model at the boundary where untrusted input must be validated.

## `classmethod` and `staticmethod`

A method decorated with `@classmethod` receives the class, conventionally named `cls`, instead of an instance. Its main use is the **alternative constructor**, because a class has only one `__init__`:

```python
>>> from datetime import date
>>> @dataclass(frozen=True)
... class Person:
...     name: str
...     born: date
...     @classmethod
...     def from_csv(cls, row):
...         name, born = row.split(",")
...         return cls(name, date.fromisoformat(born))
...     @staticmethod
...     def is_valid_name(name):
...         return name.isalpha()
>>> Person.from_csv("Ada,1815-12-10")
Person(name='Ada', born=datetime.date(1815, 12, 10))
>>> Person.is_valid_name("Ada")
True
```

Calling `cls(...)` rather than `Person(...)` matters for subclasses: `Employee.from_csv(...)` returns an `Employee`. The standard library is full of these: `dict.fromkeys`, `int.from_bytes`, `datetime.fromisoformat`, `Path.home`.

A `@staticmethod` receives neither the instance nor the class; it is a plain function that lives in the class namespace. It is rarely needed: a module-level function does the same job and is easier to import and test. Use one when the function only makes sense alongside the class, or when subclasses should be able to override it.

> **Coming from JS/TS.** A JavaScript `static` method gets the class as `this`, so it is the equivalent of a `classmethod`. JavaScript has no counterpart to `staticmethod` because its `static` methods are not exposed on instances; in Python 3, accessing a plain function on the *class* does not bind it, and `@staticmethod` is needed only to stop binding when accessed through an *instance*.

## Enums

The `enum` module defines sets of named constants. Each member is a singleton instance of the enum class, with a `name` and a `value`:

```python
>>> from enum import Enum, auto
>>> class Color(Enum):
...     RED = 1
...     GREEN = 2
...     BLUE = 3
>>> Color.RED, Color.RED.name, Color.RED.value
(<Color.RED: 1>, 'RED', 1)
>>> Color(2), Color["BLUE"]
(<Color.GREEN: 2>, <Color.BLUE: 3>)
>>> Color.RED == 1, Color.RED is Color(1)
(False, True)
```

`Color(2)` looks a member up by value, which is how you turn stored data back into a member; an unknown value raises `ValueError: 5 is not a valid Color`. `Color["BLUE"]` looks up by name and raises `KeyError` for unknown names. Iterating the class gives the members in definition order, so `list(Color)` is `[<Color.RED: 1>, <Color.GREEN: 2>, <Color.BLUE: 3>]`, and `len(Color)` is `3`. Members are hashable and compare by identity, so `is` and `==` both work, and a plain `Enum` member is never equal to its value. Members cannot be reassigned: `Color.RED = 4` raises `AttributeError: cannot reassign member 'RED'`. Like any class, an enum can have methods and properties, which is a tidy home for logic such as a colour's hex code.

### `StrEnum`, `IntEnum` and `auto`

`StrEnum` and `IntEnum` members are also real strings and integers. That makes them easy to store in JSON and databases and to compare with raw values, at the cost of some type safety:

```python
>>> from enum import StrEnum
>>> class Status(StrEnum):
...     ACTIVE = auto()
...     SUSPENDED = auto()
>>> Status.ACTIVE, Status.ACTIVE == "active"
(<Status.ACTIVE: 'active'>, True)
>>> f"user is {Status.SUSPENDED}", Status("active")
('user is suspended', <Status.ACTIVE: 'active'>)
```

An `IntEnum` named `Priority` with members `LOW = auto()` and `HIGH = auto()` orders and computes like integers: `Priority.HIGH > Priority.LOW` is `True` and `Priority.HIGH + 1` is `3`. `auto()` picks the value: the lowercase member name in a `StrEnum`, 1, 2, 3 and so on in `Enum` and `IntEnum`, and powers of two (`1, 2, 4, ...`) in `Flag` and `IntFlag`. Use `StrEnum` for values that cross a boundary as text (API fields, database columns, CLI options); use a plain `Enum` when the values are internal and should never be mixed up with raw strings or numbers.

### `Flag`

A `Flag` enum's members combine with `|`, `&` and `^`, like bit flags:

```python
>>> from enum import Flag
>>> class Perm(Flag):
...     READ = auto()
...     WRITE = auto()
...     EXEC = auto()
>>> rw = Perm.READ | Perm.WRITE
>>> rw
<Perm.READ|WRITE: 3>
>>> Perm.WRITE in rw, Perm.EXEC in rw
(True, False)
```

Iterating a combined flag yields its members, so `list(rw)` is `[<Perm.READ: 1>, <Perm.WRITE: 2>]`. Use `Flag` for options that combine, such as permissions or feature switches; `IntFlag` does the same with members that are also integers, for bit masks that come from the operating system or a C library.

### Enums in `match`

A dotted name in a `case` is a **value pattern**: it compares with `==`, rather than capturing into a new variable as a bare name would (Chapter 2):

```python
>>> def css(color):
...     match color:
...         case Color.RED:
...             return "#f00"
...         case Color.GREEN | Color.BLUE:
...             return "cool"
>>> css(Color.RED), css(Color.BLUE)
('#f00', 'cool')
```

> **Coming from JS/TS.** A TypeScript `enum` or, more often, a union of string literals (`"active" | "suspended"`) does this job. `StrEnum` is the closest match to the string union: the values are plain strings at the boundary, and the members are real objects you can iterate over and attach methods to. Type checkers can check that a `match` covers every member (Chapter 9).

## Abstract base classes and protocols

An **abstract base class** declares methods that subclasses must implement. Instantiating a class that still has abstract methods fails:

```python
>>> from abc import ABC, abstractmethod
>>> class Storage(ABC):
...     @abstractmethod
...     def read(self, key): ...
...     @abstractmethod
...     def write(self, key, data): ...
...     def copy(self, src, dst):
...         self.write(dst, self.read(src))
>>> class MemoryStorage(Storage):
...     def __init__(self):
...         self.data = {}
...     def read(self, key):
...         return self.data[key]
...     def write(self, key, data):
...         self.data[key] = data
>>> s = MemoryStorage()
>>> s.write("a", b"hi"); s.copy("a", "b")
>>> s.data
{'a': b'hi', 'b': b'hi'}
```

`Storage()` raises `TypeError: Can't instantiate abstract class Storage without an implementation for abstract methods 'read', 'write'`, and so would a subclass that forgot one of them. The check happens when an instance is created, not when the subclass is defined. The `...` bodies are the conventional placeholder; an abstract method can also contain a default implementation that subclasses reach with `super()`. The ABC can provide concrete methods such as `copy` that are written in terms of the abstract ones; this is the "template method" pattern, and it is how the `collections.abc` classes add `index`, `count` and the rest.

ABCs are **nominal**: a class satisfies `Storage` only by inheriting from it (or being registered with `Storage.register`). `typing.Protocol` is the **structural** alternative: any class with the right methods satisfies it, without inheriting or even knowing about it:

```python
>>> from typing import Protocol, runtime_checkable
>>> @runtime_checkable
... class Readable(Protocol):
...     def read(self, key): ...
>>> class Cache:
...     def read(self, key):
...         return None
>>> c = Cache()
>>> isinstance(c, Readable), isinstance(c, Storage)
(True, False)
```

Protocols are mainly for type checkers, which verify the method signatures; `runtime_checkable` adds an `isinstance` check that only tests whether the methods exist. Use an ABC when you own the hierarchy and want shared implementation and an early error for an incomplete subclass. Use a protocol to describe what a function needs from its argument, especially when the argument's classes belong to someone else. Chapter 9 covers protocols in depth.

> **Coming from JS/TS.** A TypeScript `interface` is structural, so `Protocol` is its counterpart; the TypeScript `abstract class` corresponds to an ABC. The difference from TypeScript is that both exist at run time, and Python code commonly uses `isinstance` against the ABCs in `collections.abc`, such as `Mapping` and `Iterable`.

## `__slots__`

By default every instance carries a `__dict__`, which is what lets you add attributes freely. Declaring `__slots__` replaces it with a fixed set of attribute slots:

```python
>>> class Pixel:
...     __slots__ = ("x", "y")
...     def __init__(self, x, y):
...         self.x, self.y = x, y
>>> px = Pixel(1, 2)
>>> px.x, hasattr(px, "__dict__")
(1, False)
```

Assigning an undeclared attribute, `px.z = 3`, raises `AttributeError: 'Pixel' object has no attribute 'z' and no __dict__ for setting new attributes`. Slots save memory (about 40 bytes per two-attribute instance in a quick measurement on 3.15), which matters when you create millions of small objects. The costs: no attributes beyond those declared, a class attribute cannot share a slot's name (`ValueError: 'x' in __slots__ conflicts with class variable`), and a subclass that does not declare its own `__slots__` gets a `__dict__` back. In practice, write `@dataclass(slots=True)` rather than maintaining `__slots__` by hand. Each slot is implemented as a descriptor on the class, which Chapter 10 explains.

## Mental model checklist

- A class is an object; calling it runs `__new__` then `__init__` and returns the instance. There is no `new` keyword.
- Methods are functions stored on the class; reading one through an instance binds it, so `self` never gets lost.
- Attribute reads search the instance `__dict__`, then the class, then the bases in MRO order; plain attribute writes go to the instance.
- Operators and built-ins call special methods looked up on the type; `NotImplemented` hands the operation to the other operand.
- Equal objects must have equal hashes, which is why `__eq__` alone disables hashing.
- `super()` means "next in the MRO of the instance's class", not "my parent".
- Privacy is convention: `_x` means internal, `__x` is mangled to `_Class__x` to avoid clashes, and neither is enforced.

## Key takeaways

- Write `__repr__` for every class you define by hand, and `__eq__` (with `NotImplemented` for foreign types) when instances are values.
- Use `@dataclass` for records; add `frozen=True` for values that should be hashable, `slots=True` to catch misspelled attributes, and `kw_only=True` for configuration-style classes.
- Use `field(default_factory=...)` for mutable defaults, `__post_init__` for validation, `replace` for modified copies and `asdict` for conversion.
- Start with public attributes and switch to a property when logic is needed; callers don't change.
- Use `classmethod` for alternative constructors; prefer module-level functions to `staticmethod`.
- Use `StrEnum` for named values that cross a text boundary, `Enum` for internal ones, and `Flag` for combinable options.
- Keep inheritance shallow; use mixins without state, cooperative `super()` calls, and composition when in doubt.
- Use ABCs for hierarchies you own and `Protocol` for describing what a function needs.

## Review Questions

1. What two methods does `Point(3, 4)` call, in which order, and what does each one receive as its first argument?
2. Why does `f = p.norm; f()` work in Python, while the JavaScript equivalent loses `this`?
3. What does this print?

    ```python
    class Counter:
        count = 0
        def hit(self):
            self.count += 1

    a, b = Counter(), Counter()
    a.hit(); a.hit(); b.hit()
    print(a.count, b.count, Counter.count)
    ```

4. A class body contains `messages = []`, and its `receive` method calls `self.messages.append(msg)`. What goes wrong, and how do you fix it?
5. In what order does Python search for `obj.name`, and where does `obj.name = value` store the value?
6. Inside a method, why does a bare `size` fail when `size` is a class attribute? What do you write instead?
7. When do you need `__new__` rather than `__init__`?
8. What is the difference between `__repr__` and `__str__`, and which one does `print([obj])` use for `obj`?
9. A class defines `__eq__` but not `__hash__`. What happens when you put an instance in a set, and why does Python behave that way?
10. Why should `__eq__` return `NotImplemented` rather than `False` when the other operand has an unrelated type?
11. What does `functools.total_ordering` need you to define, and what does it supply?
12. A class defines only `__len__` and `__getitem__`, both delegating to a list. Which of these work: `len(x)`, `x[0]`, `for i in x`, `3 in x`, `bool(x)`?
13. How does `2 * v` work when the class of `v` defines `__mul__` and `__rmul__`? Which methods are tried, in what order?
14. Why does `sum([Vector(1, 2), Vector(3, 4)])` fail, and how do you fix the call?
15. What does `obj.__len__ = lambda: 0` do to `len(obj)`, and why?
16. Find the bug:

    ```python
    class User:
        @property
        def email(self):
            return self.email

        @email.setter
        def email(self, value):
            self.email = value.lower()
    ```

17. What does `self.__token = t` inside `class Client` store, and under what attribute name? Does it make the value private?
18. What does this print?

    ```python
    class A:
        def hi(self):
            return "A"
    class B(A):
        def hi(self):
            return "B" + super().hi()
    class C(A):
        def hi(self):
            return "C" + super().hi()
    class D(B, C):
        pass

    print(D().hi(), [k.__name__ for k in D.__mro__])
    ```

19. Why does `class Z(X, Y)` fail when `Y` is a subclass of `X`?
20. Name three rules that keep multiple inheritance with mixins manageable.
21. Which methods does `@dataclass` generate with no options, and why are its instances unhashable by default?
22. What happens when Python runs a dataclass definition containing the field `items: list[str] = []`, and how do you fix it?
23. What do `frozen=True`, `order=True`, `slots=True` and `kw_only=True` each change in a dataclass?
24. What does this print?

    ```python
    from dataclasses import dataclass, replace

    @dataclass(frozen=True)
    class P:
        x: int
        y: int = 0

    p = P(1)
    q = replace(p, y=5)
    print(p, q, p == P(1, 0), len({p, P(1)}))
    ```

25. Write a dataclass `Interval` with `start` and `end` floats that raises `ValueError` when `end < start`, and a `classmethod` `parse` so that `Interval.parse("1.5-3")` builds one from a string.
26. Would you use `Enum`, `StrEnum` or `Flag` for: (a) an order status stored as text in a database, (b) file permissions that combine, (c) the states of an internal state machine?
27. For `class Color(Enum)` with members `RED = 1` and `GREEN = 2`, what do `Color(2)`, `Color["RED"]` and `Color.RED == 1` give?
28. When would you choose an abstract base class, and when a `Protocol`, to describe the objects a function accepts?
