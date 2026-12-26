# Values, Types and Expressions

This chapter covers the parts of Python you use in every line: names and objects, numbers, booleans and `None`, truthiness, comparisons, strings and the statements that control flow. Most of it looks like JavaScript with different spelling. The interesting parts are where it is not: integer division that rounds down, rounding to even, empty containers that are false, `and` and `or` that return operands, strings measured in code points, and loops with an `else`.

All results in this chapter were produced by CPython 3.15.2. Short examples are shown as REPL sessions.

## Names, objects and identity

An assignment such as `a = [1, 2]` does two things: it creates (or finds) an object, and it binds the **name** `a` to it. Names are labels, not boxes. Assigning one name to another copies the reference, never the object:

```python
>>> a = [1, 2]
>>> b = a
>>> c = [1, 2]
>>> a is b, a is c, a == c
(True, False, True)
```

Two operators compare objects:

- `==` asks whether two objects have **equal values**. It calls the type's `__eq__` method, so for lists it compares contents, element by element.
- `is` asks whether two names refer to the **same object**. It compares identities, which you can see with `id(obj)` (in CPython, the object's memory address).

Use `is` for exactly one thing in everyday code: comparing with singletons, above all `None`. `x is None` is both the idiom and the correct test, because a class can define `__eq__` so that `x == None` is true when `x` is not `None`. Never use `is` to compare numbers or strings: CPython caches some small integers and some strings, so `is` sometimes happens to work on them, and code that relies on it breaks with other values.

> **Coming from JS/TS.** `is` is like `===` on objects (same reference) and `==` is like a deep-equality helper that every type implements for itself. Python has no `undefined`; a missing variable is a `NameError`, a missing attribute an `AttributeError`, and a missing dictionary key a `KeyError`. `None` plays the role of both `null` and "no value returned".

**Mutability** is a property of the type. Lists, dictionaries and sets are mutable: you can change them in place and every name bound to them sees the change. Numbers, strings, tuples and `frozenset` are immutable: operations on them build new objects. That is why `b = a; b.append(3)` changes `a`, but `s = "x"; t = s; t += "y"` does not change `s`: `+=` on a string creates a new string and rebinds `t` to it.

## Numbers

### Integers

`int` has **arbitrary precision**. There is no overflow and no separate `BigInt` type:

```python
>>> 2 ** 100
1267650600228229401496703205376
```

Integer literals can use underscores as digit separators and other bases: `1_000_000`, `0xff`, `0o17`, `0b101`. `int("42")` parses a string (surrounding whitespace is allowed), `int("ff", 16)` parses in another base, and `int("4.5")` raises `ValueError`, because `int()` parses only whole-number representations (no decimal point or exponent; `int("010")` succeeds, while `int("0xff")` requires `base=0`). `int(-3.9)` *truncates* a float toward zero, giving `-3`.

### Floats

`float` is a 64-bit IEEE 754 double, the same as a JavaScript `number`, with the same surprises:

```python
>>> 0.1 + 0.2
0.30000000000000004
>>> 0.1 + 0.2 == 0.3
False
>>> import math
>>> math.isclose(0.1 + 0.2, 0.3)
True
```

`float("nan")`, `float("inf")` and `math.inf` exist; `nan` is not equal to itself (test it with `math.isnan`), and `-0.0 == 0.0` is `True`.

Mixing `int` and `float` in arithmetic gives a `float`: `1 + 2.0` is `3.0`.

### Division, floor division and modulo

There are two division operators:

```python
>>> 7 / 2
3.5
>>> 10 / 5
2.0
>>> 7 // 2
3
>>> -7 // 2
-4
```

`/` is **true division** and always returns a `float`, even for `10 / 5`. `//` is **floor division**: it rounds *down*, toward negative infinity, not toward zero. `%` is defined to match, so the result has the sign of the divisor and `a == (a // b) * b + a % b` always holds:

```python
>>> -7 % 2
1
>>> 7 % -2
-1
>>> divmod(-7, 2)
(-4, 1)
```

> **Coming from JS/TS.** In JavaScript `-7 % 2` is `-1` and `Math.trunc(-7 / 2)` is `-3`. Python's floor semantics are better for indexing into circular buffers (`i % n` is never negative for positive `n`) but give different answers for negative operands. `**` is exponentiation in both languages; `2 ** -1` is `0.5`.

### Rounding

`round()` rounds half to **even** ("banker's rounding"), and floats that look like halves often are not:

```python
>>> round(2.5), round(3.5)
(2, 4)
>>> round(2.675, 2)
2.67
```

`2.675` is stored as a binary fraction slightly below 2.675, so it rounds down. For money, use `Decimal`.

### Decimal and Fraction

The standard library has exact alternatives for when binary floating point is wrong for the job:

```python
>>> from decimal import Decimal, ROUND_HALF_UP
>>> Decimal("0.1") + Decimal("0.2")
Decimal('0.3')
>>> cents = Decimal("0.01")
>>> Decimal("2.675").quantize(cents, rounding=ROUND_HALF_UP)
Decimal('2.68')
>>> Decimal(0.1)
Decimal('0.100000000000000005551115123125782702118'
        '1583404541015625')
>>> from fractions import Fraction
>>> Fraction(1, 3) + Fraction(1, 6)
Fraction(1, 2)
```

Always build a `Decimal` from a **string**: `Decimal(0.1)` faithfully converts the already-inexact float. Decimal arithmetic is slower than float arithmetic, which rarely matters outside numeric loops.

### Useful built-ins

`abs`, `min`, `max`, `sum`, `round`, `pow` and `divmod` are built in; everything else is in the `math` module (`math.floor`, `math.ceil`, `math.sqrt`, `math.pi`, `math.isclose`, `math.prod`) or `statistics` (`mean`, `median`, `stdev`). `min` and `max` take either several arguments or one iterable: `max(3, 7, 1)` and `max([3, 7, 1])` both give `7`.

## Booleans and None

`bool` has two values, `True` and `False`, and is a **subclass of `int`**: `True == 1`, `True + True == 2`, and `sum(flags)` counts the true values in a list of booleans. `None` is the single instance of `NoneType`. `True`, `False` and `None` are all singletons, which is why `x is None` works.

The boolean operators are words: `and`, `or`, `not`. The bitwise operators `&`, `|`, `^`, `~` exist too, but on booleans they don't short-circuit, and they bind tighter than comparisons, so `a == 1 & b == 2` doesn't mean what it looks like.

## Truthiness

Any object can be used where a condition is expected. These values are **falsy**:

- `None` and `False`
- zero of any numeric type: `0`, `0.0`, `0j`, `Decimal(0)`, `Fraction(0)`
- empty containers and strings: `""`, `[]`, `()`, `{}`, `set()`, `range(0)`, `b""`

Everything else is truthy, including `"0"`, `" "`, `"False"` and `float("nan")`. A class decides its own truthiness with `__bool__`, or with `__len__` (zero length is false) if it has no `__bool__` (Chapter 6).

> **Coming from JS/TS.** Two differences cause real bugs. Empty lists and dicts are **falsy** in Python but truthy in JavaScript, so `if items:` is the idiomatic "is the list non-empty?" test. And `NaN` is **truthy** in Python, where it is falsy in JavaScript.

Use the implicit test when you mean "empty or not": `if items:`, `if not name:`. Use an explicit comparison when `0`, `""` or `[]` are valid values that should not be treated like `None`: `if count is not None:`.

### `and` and `or` return operands

`and` and `or` short-circuit and return one of their **operands**, not necessarily a `bool`, exactly like `&&` and `||` in JavaScript:

```python
>>> 0 or "default"
'default'
>>> "" or None
>>> [] and "x"
[]
>>> "a" and "b"
'b'
>>> not []
True
```

`x or default` is the Python version of `x || default`, with the same trap: it replaces every falsy value, including a legitimate `0` or `""`. Python has no `??` operator. The explicit form is a conditional expression:

```python
port = config_port if config_port is not None else 8080
```

`not` always returns a `bool`.

## Comparisons

The comparison operators are `==`, `!=`, `<`, `<=`, `>`, `>=`, plus `is`, `is not`, `in` and `not in`. Comparisons can be **chained**, and a chain means what it means in mathematics:

```python
>>> x = 5
>>> 0 < x < 10
True
>>> 3 > 2 > 1 == 1
True
```

`a < b < c` is evaluated as `a < b and b < c`, with `b` evaluated only once. Watch out for chains that mix operators by accident: `a == b in items` is `a == b and b in items`.

Ordering comparisons between unrelated types raise an error instead of guessing:

```python
>>> 1 < "a"
TypeError: '<' not supported between instances
    of 'int' and 'str'
>>> None < 1
TypeError: '<' not supported between instances
    of 'NoneType' and 'int'
```

Sequences compare **lexicographically**, element by element: `(1, 2) < (1, 3)` is `True`, and so is `[1, 2] == [1, 2]`. Strings compare by Unicode code point, so `"Zebra" < "apple"` is `True` (uppercase letters come first). For human-friendly sorting, sort with a key such as `str.casefold` (Chapter 3).

## Strings

`str` is an **immutable sequence of Unicode code points**. Literals use single or double quotes interchangeably; triple quotes (`"""..."""` or `'''...'''`) allow line breaks; adjacent literals are joined at compile time, which is the usual way to split a long string over several lines inside parentheses:

```python
message = (
    "This is a long message "
    "split over two lines."
)
```

A backslash starts an escape sequence (`\n`, `\t`, `\\`, `\u00e9`). A **raw string**, `r"..."`, keeps backslashes literally, which is what you want for regular expressions and Windows paths: `r"C:\new\table"` really contains `\n` and `\t`, not a newline and a tab. One sharp edge: a raw string cannot end with an odd number of backslashes (`r"C:\folder\"` is a `SyntaxError`); for filesystem paths, prefer `pathlib.Path` (Chapter 11).

> **Coming from JS/TS.** Python also has no optional chaining (`?.`) operator. For nested dicts, use `.get()` or `match` (Chapter 3); for attributes, check `if obj is not None:` explicitly.

### Length, indexing and slicing

`len()` counts code points, not bytes and not UTF-16 units:

```python
>>> len("héllo")
5
>>> len("👍")
1
>>> len("👍".encode("utf-8"))
4
```

> **Coming from JS/TS.** JavaScript strings are UTF-16, so `"👍".length` is `2` and indexing can split a character in half. Python's `len` and indexing work in code points. A "character" as a user sees it can still be several code points (an emoji with a skin-tone modifier, a letter with a combining accent), so neither language is safe for truncating user-visible text without a grapheme-aware library.

Strings support indexing, negative indexing from the end, and **slicing** with `[start:stop:step]`. The `stop` index is excluded, any part can be omitted, and slicing never raises for out-of-range bounds:

```python
>>> s = "python"
>>> s[0], s[-1]
('p', 'n')
>>> s[1:4]
'yth'
>>> s[::-1]
'nohtyp'
>>> s[10:]
''
>>> s[10]
IndexError: string index out of range
```

Slicing works the same way on lists and tuples (Chapter 3). Strings are immutable, so `s[0] = "P"` raises `TypeError: 'str' object does not support item assignment`; build a new string instead.

### Common methods

All string methods return new strings. The ones you will use daily:

```python
>>> "a,b,,c".split(",")
['a', 'b', '', 'c']
>>> "  two   words ".split()
['two', 'words']
>>> "-".join(["a", "b", "c"])
'a-b-c'
>>> "Hello".replace("l", "L", 1)
'HeLlo'
>>> "key=value=x".partition("=")
('key', '=', 'value=x')
>>> "report.csv".removesuffix(".csv")
'report'
>>> "py" in "python"
True
```

- `split()` with no argument splits on any run of whitespace and drops empty strings; with an argument it splits on exactly that separator and keeps empty fields.
- `join` is a method of the **separator**, and its argument can be any iterable of strings. Joining numbers needs a conversion: `", ".join(str(n) for n in nums)`.
- `strip`, `lstrip` and `rstrip` remove whitespace (or a given *set* of characters) from the ends. To remove an exact prefix or suffix, use `removeprefix` and `removesuffix`; `"report.csv".rstrip(".csv")` would also eat trailing `c`, `s` and `v` characters.
- `startswith` and `endswith` accept a tuple of options: `name.endswith((".jpg", ".png"))`.
- `find` returns `-1` when the substring is missing; `index` raises `ValueError`. Prefer `in` when you only need a yes or no.
- `lower`, `upper`, `title`, and `casefold` for case-insensitive comparison: `"Straße".casefold() == "STRASSE".casefold()` is `True`, where `lower()` would not match.
- `isdigit`, `isalpha`, `isspace` and friends test every character. They accept more than ASCII: `"³".isdigit()` is `True`, so don't use them to validate input for `int()`; just call `int()` and catch `ValueError`.

`"ab" * 3` is `"ababab"`, and `+` concatenates strings. Building a long string with `+=` in a loop works but is quadratic in the worst case; collect pieces in a list and `"".join()` them.

### `str` and `repr`

Every object has two string forms. `str(obj)` is the readable form, used by `print` and f-strings. `repr(obj)` is the unambiguous, developer-facing form, ideally valid Python that recreates the object, and is what the REPL shows:

```python
>>> str("hi"), repr("hi")
('hi', "'hi'")
>>> print(None, repr(None))
None None
```

For debugging, `repr` is what you want: it shows that `'1'` is a string and `1` is a number, and it makes trailing spaces and invisible characters visible.

### f-strings and the format mini-language

An **f-string** evaluates the expressions inside braces and formats them:

```python
>>> name, n = "Ada", 3
>>> f"{name} has {n} items, doubled: {n * 2}"
'Ada has 3 items, doubled: 6'
```

After the expression you can add a conversion (`!r` for `repr`, `!s` for `str`) and, after a colon, a **format specification**:

```python
>>> f"{3.14159:.2f}"
'3.14'
>>> f"{1234567.891:,.2f}"
'1,234,567.89'
>>> f"{0.256:.1%}"
'25.6%'
>>> f"{42:08b}"
'00101010'
>>> f"{255:#x}"
'0xff'
>>> f"{'left':<8}|"
'left    |'
>>> f"{'mid':^9}|"
'   mid   |'
```

The general shape is `[[fill]align][sign][z][#][0][width][grouping][.precision][type]`: `<`, `>` and `^` align, a number sets the width, `,` or `_` groups thousands, `z` coerces negative zero to positive zero, `.2f` means two decimals in fixed-point notation, `%` multiplies by 100 and adds a percent sign, and `b`, `o`, `x` select a base. The same specification works in `format(value, spec)` and in `str.format`. Types can define their own: `f"{when:%Y-%m-%d}"` formats a `datetime` (Chapter 11).

A trailing `=` prints the expression too, which makes f-strings the quickest debugging tool there is:

```python
>>> x = 10
>>> f"{x = }"
'x = 10'
>>> f"{x * 2 = }"
'x * 2 = 20'
```

Since Python 3.12, an f-string can reuse its own quote character inside the braces, and expressions can span lines and contain comments. You will still see the older ways of formatting in existing code: `"{} and {}".format(1, 2)` and the printf-style `"%s is %d" % ("x", 5)`. The `%` style survives mainly in the `logging` module, which formats messages lazily (Chapter 12).

> **Coming from JS/TS.** f-strings are template literals, `` `${name}` ``, with a built-in formatting language added; there is no need for `toFixed` or `Intl.NumberFormat` for simple cases.

### Template strings (new in 3.14)

A string prefixed with `t` instead of `f` is a **template string**. It does not produce a `str`; it produces a `Template` object that keeps the literal parts and the interpolated values separate, so that code can process the values before combining them:

```python
>>> name = "<b>Ada</b>"
>>> t = t"Hello {name}!"
>>> type(t)
<class 'string.templatelib.Template'>
>>> t.strings, t.values
(('Hello ', '!'), ('<b>Ada</b>',))
>>> t.interpolations[0]
Interpolation('<b>Ada</b>', 'name', None, '')
```

Each `Interpolation` records the value, the source text of the expression, the conversion and the format spec. Iterating over a template yields the strings and interpolations in order, which is all you need to write a safe renderer:

```python
from string.templatelib import Interpolation, Template
import html


def render_html(template: Template) -> str:
    parts = []
    for item in template:
        if isinstance(item, Interpolation):
            parts.append(html.escape(str(item.value)))
        else:
            parts.append(item)
    return "".join(parts)
```

`render_html(t)` returns `'Hello &lt;b&gt;Ada&lt;/b&gt;!'`. Production t-string renderers should also honour `item.conversion` (`!r`, `!s`, `!a`) and `item.format_spec` (such as `:.2f`), because Python does not apply them automatically before passing `Interpolation` objects. This is the same idea as tagged template literals in JavaScript: libraries for HTML, SQL and shell commands can accept a `Template` and escape or parameterise the values, which makes injection bugs much harder to write. A `Template` has no special `str()`; converting one to a string gives its `repr`, so you must pass it to something that knows how to render it.

### Bytes and encodings

Text is `str`; binary data is `bytes`, an immutable sequence of integers from 0 to 255, written `b"..."`. You convert between them explicitly:

```python
>>> "héllo".encode()
b'h\xc3\xa9llo'
>>> b"caf\xc3\xa9".decode()
'café'
```

`encode` and `decode` default to UTF-8. Mixing the two types is an error: `"a" + b"b"` raises `TypeError`. Files opened in text mode give you `str`; in binary mode (`"rb"`) they give you `bytes`; network libraries usually give you `bytes` and a way to decode them.

**New in 3.15: UTF-8 mode is on by default.** Until 3.14, opening a text file without an `encoding` argument used the operating system's locale encoding, which on Windows was often `cp1252`, so code that worked on macOS and Linux broke on Windows with `UnicodeDecodeError`. In 3.15, `open`, `Path.read_text` and friends default to UTF-8 everywhere (`sys.flags.utf8_mode` is `1`). Library code that must also run on older versions should still pass `encoding="utf-8"` explicitly.

`chr(65)` is `'A'` and `ord("é")` is `233`: they convert between a single character and its code point.

## Operators and expressions

Most operators are the ones you know. The differences worth listing:

- There is no `++` or `--`. Use `i += 1`. Augmented assignment (`+=`, `-=`, `*=`, `//=`, `**=` and so on) exists for every binary operator.
- `**` is power and binds tighter than unary minus: `-2 ** 2` is `-4`.
- `@` is matrix multiplication, used by NumPy; built-in types don't implement it.
- The **conditional expression** is written in an unusual order: `"even" if n % 2 == 0 else "odd"`. It replaces the ternary `?:`.
- The **assignment expression** `:=` ("walrus") assigns inside an expression. It is most useful when a value is computed, tested and then used:

```python
import re

line = "id=42"
if (m := re.match(r"id=(\d+)", line)) is not None:
    print("id", m.group(1))
```

  Ordinary assignment, `=`, is a statement and cannot appear in an expression, so `if x = 5:` is a syntax error rather than a bug.
- `in` and `not in` test membership in any container: `"a" in "abc"`, `3 in [1, 2, 3]`, `"key" in mapping` (keys only).

## Statements and control flow

### Indentation is syntax

Python marks blocks with indentation instead of braces. A line ending in a colon (`if`, `for`, `while`, `def`, `class`, `with`, `try`, `match`) starts a block, and the block is every following line indented more deeply. Use four spaces (ruff's formatter enforces it); mixing tabs and spaces in one block is a `TabError`. A block cannot be empty, so the no-op statement `pass` fills a block you have nothing to put in yet.

Inside parentheses, brackets and braces, line breaks and indentation are free, which is how long expressions and calls are split over lines. Outside them, a statement ends at the end of the line; there are no semicolons (they are allowed between statements on one line, but nobody uses them).

### `if`, `elif`, `else`

```python
if temperature < 0:
    state = "ice"
elif temperature < 100:
    state = "water"
else:
    state = "steam"
```

There is no `switch`; long `elif` chains are normal, and `match` (below) covers structural cases.

### `for` loops iterate over things

Python's `for` is always a for-each loop over an **iterable**: a list, string, dict, file, range or generator. There is no C-style `for (i = 0; i < n; i++)`. For a sequence of numbers use `range`, which is lazy and takes `start`, `stop` (excluded) and `step`:

```python
>>> list(range(5))
[0, 1, 2, 3, 4]
>>> list(range(2, 10, 3))
[2, 5, 8]
>>> list(range(5, 0, -2))
[5, 3, 1]
```

When you need the index and the item, use `enumerate` instead of indexing:

```python
for i, ch in enumerate("ab", start=1):
    print(i, ch)
```

```text
1 a
2 b
```

`zip(a, b)` walks two iterables in step; Chapter 5 covers it and the rest of the iteration toolkit.

> **Coming from JS/TS.** `for x in items` is JavaScript's `for (const x of items)`. There is no equivalent of `for...in` over property names; to loop over a dict's keys, iterate over the dict itself (Chapter 3).

### `while`, `break`, `continue`

`while condition:` loops as long as the condition is truthy; `break` leaves the innermost loop and `continue` skips to its next iteration. There is no `do...while`; write `while True:` with a `break`.

### `else` on loops

A `for` or `while` loop can have an `else` block. It runs when the loop finishes **without** hitting `break`:

```python
for n in [1, 3, 5]:
    if n % 2 == 0:
        print("found even", n)
        break
else:
    print("no even number")
```

This prints `no even number`. Think of the `else` as "no break". It replaces the flag variable you would otherwise set before a search loop. It is unfamiliar enough that many teams use it sparingly, but you will meet it.

### `match`

The `match` statement (Python 3.10) is structural pattern matching, much more than a `switch`. Here is its simplest use, matching literal values with alternatives, a guard and a wildcard:

```python
def describe(status: int) -> str:
    match status:
        case 200 | 201:
            return "ok"
        case 404:
            return "not found"
        case code if 500 <= code < 600:
            return f"server error {code}"
        case _:
            return "other"
```

`[describe(s) for s in (200, 404, 503, 302)]` gives `['ok', 'not found', 'server error 503', 'other']`. Cases are tried in order and only the first match runs; there is no fall-through and no `break`. A bare name such as `code` is a **capture pattern**: it matches anything and binds the value, which is why the guard `if 500 <= code < 600` is needed. `_` matches anything without binding. Chapter 3 shows the real power of `match`, taking apart lists and dicts by shape (and Chapter 6 covers matching your own classes).

> **Coming from JS/TS.** The capture rule is the classic trap: `case NOT_FOUND:` with a bare name does not compare against a constant called `NOT_FOUND`; it matches everything and binds the value to that name. If other cases follow it, the compiler notices and refuses the code with `SyntaxError: name capture 'NOT_FOUND' makes remaining patterns unreachable`. As the *last* case it compiles and silently matches every value. Compare against constants with a dotted name (`case HTTPStatus.NOT_FOUND:`) or a literal.

## Mental model checklist

- Names are labels bound to objects; assignment never copies an object.
- `==` compares values through `__eq__`; `is` compares identity and is for `None` and other singletons.
- `/` always returns a float; `//` and `%` round toward negative infinity; `round` rounds half to even.
- Empty containers, zero and `None` are falsy; `"0"` and `nan` are truthy.
- `and` and `or` return one of their operands; there is no `??`.
- Strings are immutable sequences of code points; text is `str`, binary data is `bytes`, and 3.15 defaults to UTF-8.
- f-strings produce strings; t-strings produce `Template` objects for libraries to render safely.
- Blocks are defined by indentation; `for` iterates over iterables; loop `else` means "no break".

## Key takeaways

- Assignment binds names to objects; mutability belongs to the type, and shared references to mutable objects are where surprises come from.
- `int` never overflows; `float` is IEEE 754 like JavaScript's `number`; use `Decimal` built from strings for money and `math.isclose` for float comparisons.
- Floor division and modulo follow the sign of the divisor; `round()` uses banker's rounding.
- Truthiness differs from JavaScript for empty lists, empty dicts and `NaN`; `x or default` also replaces `0` and `""`.
- Comparisons chain, sequences compare lexicographically, and ordering unrelated types raises `TypeError`.
- Use slicing, `split`/`join`, `removeprefix`/`removesuffix`, `casefold` and the format mini-language instead of hand-written string code.
- Template strings (3.14) separate literal text from values so that libraries can escape them.
- `match` is structural pattern matching: cases do not fall through, and a bare name in a pattern captures instead of comparing.

## Review Questions

1. After `a = [1]; b = a; b.append(2)`, what is `a`? After `s = "x"; t = s; t += "y"`, what is `s`? Explain the difference.
2. Why is `x is None` preferred to `x == None`?
3. Why is `x is 1000` a bad test even when it seems to work?
4. What do `int("42")`, `int(" 42 ")`, `int("4.5")` and `int(-3.9)` produce?
5. What does `10 / 5` return, and how does that differ from `10 // 5`?
6. What are `-7 // 2` and `-7 % 2` in Python, and what would JavaScript give for the equivalent operations?
7. What are `round(2.5)`, `round(3.5)` and `round(2.675, 2)`, and why?
8. Why does `Decimal(0.1)` not equal `Decimal("0.1")`?
9. What is `True + True`, and why is that legal?
10. List six falsy values from at least three different types.
11. Which two truthiness rules differ between Python and JavaScript in ways likely to cause bugs?
12. What do `0 or "default"`, `"" or None`, `[] and "x"` and `"a" and "b"` evaluate to?
13. A function receives `timeout`, which may be `None` (use the default of 30) or `0` (no waiting). Why is `timeout = timeout or 30` wrong, and what should you write?
14. What does `3 > 2 > 1 == 1` evaluate to, and how does Python read the chain?
15. What happens when you evaluate `sorted([3, "a", 1])`?
16. What are `len("👍")` and `len("👍".encode("utf-8"))`, and what would `"👍".length` be in JavaScript?
17. What do `"python"[1:4]`, `"python"[::-1]` and `"python"[10:]` return? What does `"python"[10]` do?
18. Why is `"report.csv".rstrip(".csv")` a bug, and what should you use?
19. What is the difference between `"a,,b".split(",")` and `"a  b".split()`?
20. Why should you not use `str.isdigit()` to decide whether `int(s)` will succeed?
21. What is the difference between `str(obj)` and `repr(obj)`, and which one does the REPL show?
22. Write f-strings that format `1234567.891` as `1,234,567.89`, `0.256` as `25.6%`, and `42` as an 8-digit binary number.
23. What does `f"{x * 2 = }"` evaluate to when `x` is `10`?
24. What does a t-string evaluate to, and why is that safer than an f-string for building HTML or SQL?
25. What changed about text file encodings in Python 3.15, and why should library code still pass `encoding="utf-8"`?
26. What is `-2 ** 2`, and why?
27. Rewrite this JavaScript in Python: `const label = n > 0 ? "positive" : "non-positive";`
28. When does the `else` block of a `for` loop run? Write a loop that prints `"not found"` when a list contains no negative number.
29. In a `match` statement, what is wrong with `case MAX_SIZE:` where `MAX_SIZE` is a module constant?
30. How do you write the equivalent of `for (let i = 10; i > 0; i -= 3)` in Python?
