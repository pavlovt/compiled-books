# Errors and Context Managers

JavaScript has `throw`, `try`/`catch`/`finally` and, more recently, `using`. Python has the same four ideas with more structure: exceptions form a class hierarchy that you are expected to catch selectively, `try` has an `else` clause, errors can be chained so that the original cause is never lost, several errors can travel together in an exception group, and the `with` statement guarantees cleanup through objects that implement a two-method protocol. Python code also uses exceptions for ordinary control flow far more freely than JavaScript does, which changes how you structure a lot of code. This chapter covers all of it.

All results in this chapter were produced by CPython 3.15.2. Short examples are shown as REPL sessions; when an example ends in an unhandled error, only the last line of the traceback is shown. Where the whole traceback matters, the script is shown with its output, and the long file paths are shortened to the file name.

## Exceptions

### Raising and catching

`raise` throws an exception and `try`/`except` catches it. Unlike JavaScript, where you can `throw "oops"` or `throw 42`, Python only lets you raise an instance of a class that derives from `BaseException`, or the class itself:

```python
>>> raise "oops"
TypeError: exceptions must derive from BaseException
>>> try:
...     raise ValueError("bad value")
... except ValueError as e:
...     print(type(e).__name__, e.args, str(e))
ValueError ('bad value',) bad value
```

`raise ValueError` without calling the class works too: Python creates the instance for you. Every exception stores the arguments it was created with in `args`, and `str(e)` is the message. There is no `e.message` and no `e.stack`; the traceback is `e.__traceback__`.

> **Coming from JS/TS.** `catch (e)` in JavaScript catches everything, and `e` is `unknown` in strict TypeScript, so every handler starts with `instanceof` checks. In Python each `except` clause names the classes it handles, and the first clause that matches wins. Selecting by type is the normal way to write error handling, which is why Python programs define many exception classes.

### The hierarchy

Exceptions are classes, and `except ValueError` catches `ValueError` and every subclass of it. The part of the tree you meet every day looks like this:

```text
BaseException
 +-- SystemExit
 +-- KeyboardInterrupt
 +-- GeneratorExit
 +-- Exception
      +-- ArithmeticError
      |    +-- ZeroDivisionError
      +-- AssertionError
      +-- AttributeError
      +-- ImportError
      |    +-- ModuleNotFoundError
      +-- LookupError
      |    +-- IndexError
      |    +-- KeyError
      +-- NameError
      |    +-- UnboundLocalError
      +-- OSError
      |    +-- FileNotFoundError
      |    +-- PermissionError
      |    +-- TimeoutError
      +-- RuntimeError
      |    +-- RecursionError
      |    +-- NotImplementedError
      +-- StopIteration
      +-- SyntaxError
      +-- TypeError
      +-- ValueError
```

You can check the tree from the REPL, because the class knows its ancestors:

```python
>>> [c.__name__ for c in KeyError.__mro__[:3]]
['KeyError', 'LookupError', 'Exception']
>>> issubclass(FileNotFoundError, OSError)
True
>>> issubclass(KeyboardInterrupt, Exception)
False
```

`BaseException` is the root. Almost everything your code should handle is under `Exception`. Besides `Exception` itself (and `BaseExceptionGroup`, covered below), three classes are direct children of `BaseException`, and they are not errors in the usual sense: `SystemExit` is raised by `sys.exit()`, `KeyboardInterrupt` by Ctrl+C, and `GeneratorExit` when a generator is closed (Chapter 5). They are meant to unwind the stack and end the program, so `except Exception` deliberately lets them through.

The built-ins you will meet most often are `ValueError` (right type, wrong value: `int("x")`), `TypeError` (the operation does not apply to this type), `KeyError` and `IndexError` (both `LookupError`), `AttributeError`, `NameError`, `ZeroDivisionError` (floats too: `1 / 0.0` raises, where JavaScript returns `Infinity`), `StopIteration` (Chapter 5) and the `OSError` family for everything the operating system reports.

The `OSError` family carries the details as attributes, and `IOError` is an old name for the same class:

```python
>>> try:
...     open("no-such-file.txt")
... except FileNotFoundError as e:
...     print(e.errno, e.filename)
...     print(e.strerror)
2 no-such-file.txt
No such file or directory
>>> IOError is OSError
True
```

Catching `OSError` handles all the subclasses at once; catching `FileNotFoundError` handles only a missing file and lets a permission problem through. Use the narrowest class that expresses what you can actually handle.

### Reading a traceback

An unhandled exception prints a traceback and ends the program with a non-zero exit status. The traceback lists the calls from the outermost frame at the top to the one that raised at the bottom, and the exception line comes last. On a terminal, 3.13 and later colour it (`NO_COLOR=1` turns that off), and the carets point at the exact part of the line that failed:

```python
def parse_port(text):
    return int(text)

def load(config):
    return parse_port(config["port"])

load({"port": "80a"})
```

```text
Traceback (most recent call last):
  File "app.py", line 7, in <module>
    load({"port": "80a"})
    ~~~~^^^^^^^^^^^^^^^^^
  File "app.py", line 5, in load
    return parse_port(config["port"])
  File "app.py", line 2, in parse_port
    return int(text)
ValueError: invalid literal for int() with base 10: '80a'
```

Read it from the bottom: the last line says what happened, the frame just above says where, and the frames above that say how the program got there. The `~~~~^^^^` markers show which part of the line was running. When a line holds several operations, they narrow the failure down: for `config["host"] + config["suffix"]` with `None` in the second place, the `^` marks the `+` and the `~` marks both operands. In a framework traceback with fifty frames, the useful ones are usually your own files, near the bottom.

## try, except, else and finally

A `try` statement has one or more `except` clauses, and optionally an `else` and a `finally`:

```python
>>> def parse(text):
...     try:
...         n = int(text)
...     except ValueError:
...         print("not a number")
...         return None
...     else:
...         print("parsed")
...         return n
...     finally:
...         print("done")
>>> parse("42")
parsed
done
42
>>> parse("x")
not a number
done
```

The rules:

- The `try` body runs until the first exception. If one is raised, Python looks through the `except` clauses in order and runs the first whose class matches (the class or a subclass). If none matches, the exception continues up the call stack.
- `else` runs only if the `try` body finished without an exception. Put there the code that should run on success but whose own errors must **not** be caught by the `except` clauses above it. Keeping the `try` body to the single risky operation is what makes an `except ValueError` trustworthy.
- `finally` always runs, whether the body finished, raised, or left through `return`, `break` or `continue`. It is for cleanup.

`finally` runs even when the function returns from inside the `try`: the return value is computed first, then the cleanup runs, then the function returns.

> **Coming from JS/TS.** `try`/`catch`/`finally` map directly, with two differences. Python's `else` has no JavaScript equivalent: it separates "the code I am guarding" from "what to do when it worked". And `catch` has no type filter in JavaScript, so you write `if (e instanceof RangeError) {...} else { throw e }`; Python's `except RangeError` does that for you, and unmatched exceptions pass through untouched.

### Several types in one clause

Pass a tuple of classes to handle several types the same way:

```python
>>> def to_int(value):
...     try:
...         return int(value)
...     except (ValueError, TypeError):
...         return 0
>>> to_int("x"), to_int(None), to_int("7")
(0, 0, 7)
```

Python 3.14 added a form without parentheses, and it works on 3.15:

```python
>>> try:
...     int("x")
... except ValueError, TypeError:
...     print("caught")
caught
```

The same line is a `SyntaxError` on 3.13 (`multiple exception types must be parenthesized`), so library code that must run on older versions keeps the parentheses. With `as`, the parentheses are still required on 3.15: `except ValueError, TypeError as e:` fails with `SyntaxError: multiple exception types must be parenthesized when using 'as'`. Because of that restriction, and because the comma form looks like two separate things, this book writes the parentheses everywhere.

### `as` and the deleted name

`except ... as name` binds the exception to `name`, but only for the length of the block. Python deletes the name when the block ends:

```python
>>> try:
...     int("x")
... except ValueError as err:
...     saved = err
>>> err
NameError: name 'err' is not defined
>>> saved
ValueError("invalid literal for int() with base 10: 'x'")
```

This is the behaviour Chapter 4 listed alongside comprehension variables. Python deletes `err` unconditionally when the block ends, even if a local variable with that name already existed before `try`. The reason is that an exception holds its traceback, the traceback holds the frames, and the frames hold their local variables, which would include the exception itself: a reference cycle that would delay freeing memory. If you need the exception afterwards, assign it to another name inside the block, as `saved` does above.

### Bare `except` and catching too much

A bare `except:` catches everything, including `KeyboardInterrupt` and `SystemExit`:

```python
>>> try:
...     raise KeyboardInterrupt
... except:
...     print("swallowed Ctrl+C")
swallowed Ctrl+C
```

A program with a bare `except:` around its main loop cannot be stopped from the keyboard. `except Exception` is the broadest handler that is almost always right, and it lets the three `BaseException` children through:

```python
>>> try:
...     raise KeyboardInterrupt
... except Exception:
...     print("never printed")
KeyboardInterrupt
```

Even `except Exception` is too wide when the body is long. Catching `Exception` and doing nothing hides bugs: a `TypeError` from a typo looks the same as the `ValueError` you expected. The habits that avoid this are to catch the most specific class you can, keep the `try` body small, and handle `Exception` only at the top of a program or a request handler, where the right response really is "log it and carry on" (Chapter 12).

### Re-raising

A bare `raise` inside an `except` block re-raises the exception being handled, with its original traceback. Use it to log or clean up without handling the error:

```python
>>> def fetch(key):
...     try:
...         return {"a": 1}[key]
...     except KeyError:
...         print("log: missing", key)
...         raise
>>> fetch("b")
log: missing b
KeyError: 'b'
```

Outside an `except` block, a bare `raise` fails with `RuntimeError: No active exception to reraise`.

### `finally` with `return`

A `return`, `break` or `continue` inside `finally` discards any exception that is in flight. The error disappears without a trace:

```python
def risky():
    try:
        raise ValueError("lost")
    finally:
        return "finished"

print(risky())
```

```text
app.py:5: SyntaxWarning: 'return' in a 'finally' block
  return "finished"
finished
```

The function returns normally, and the `ValueError` is gone. Python 3.14 and 3.15 emit a `SyntaxWarning` at compile time for `return`, `break` and `continue` that leave a `finally` block, and the same code on 3.13 runs silently. Treat the warning as an error: keep `finally` for cleanup and put returns elsewhere. A loop that is entirely inside the `finally` block is fine; only the statements that jump out of the block are flagged.

## Custom exceptions

### One base class per library

Define your own exception classes by subclassing `Exception`, or a more specific built-in. A common layout is one base class for the package and subclasses for each failure, so callers can choose their precision:

```python
>>> class ConfigError(Exception):
...     """Base class for all errors in this package."""
>>> class MissingKey(ConfigError):
...     def __init__(self, key):
...         super().__init__(f"missing key: {key}")
...         self.key = key
>>> try:
...     raise MissingKey("port")
... except ConfigError as e:
...     print(e, "|", e.key, "|", e.args)
...     print(repr(e))
missing key: port | port | ('missing key: port',)
MissingKey('missing key: port')
```

Calling `super().__init__` with the message keeps `str(e)`, `repr(e)` and `args` working, and the extra attribute `key` carries the data a handler might want without parsing the message. A class body that is only a docstring or `pass` is a complete exception class; do not add `__init__` unless you have fields to store.

A class can inherit from both your base and a built-in, as `class BadValue(ConfigError, ValueError)` would, so a caller that only knows `ValueError` still catches it. Python's own `json.JSONDecodeError` is a subclass of `ValueError` for the same reason.

The conventions are to end the class name with `Error` (`ConfigError`, not `ConfigException`), to give a package a single base class that users can catch, and to create a new class only when a caller might plausibly want to handle that case differently.

### Notes

`add_note()` attaches an extra line of text to an existing exception without changing its type or message. The notes are stored in `__notes__` and printed under the error:

```python
>>> try:
...     int("x")
... except ValueError as e:
...     e.add_note("while reading the port")
...     print(e.__notes__)
['while reading the port']
```

Notes are for adding context as an exception passes up the stack: add a note and re-raise with a bare `raise`, and the type stays the same, so existing handlers still match. When the exception is printed, each note appears on its own line under the message.

## Chaining exceptions

### `raise ... from`

When a low-level error should become a higher-level one, raise the new exception `from` the old one. The old one is stored as `__cause__`, and the traceback shows both:

```python
>>> def parse_port(text):
...     try:
...         return int(text)
...     except ValueError as err:
...         raise RuntimeError(f"bad port {text!r}") from err
>>> try:
...     parse_port("80a")
... except RuntimeError as e:
...     print(e)
...     print(repr(e.__cause__))
bad port '80a'
ValueError("invalid literal for int() with base 10: '80a'")
```

If the exception is not caught, the traceback prints the cause first, then the line "The above exception was the direct cause of the following exception:", then the traceback of the new exception. Nothing is lost, and the last line of the output is still the exception that reached the top. Setting `__cause__` via `raise ... from err` also sets `__suppress_context__ = True`, so Python prints the explicit cause rather than the implicit `__context__`.

> **Coming from JS/TS.** `raise ... from err` is `new Error(message, { cause: err })`. In JavaScript the `cause` option is optional and easy to forget; in Python the `from` form is idiomatic enough that linters (ruff's `B904`) flag a `raise` inside an `except` block that doesn't have it.

### Implicit context

If a new exception is raised while another is being handled, Python links them automatically through `__context__`, even without `from`. The traceback then reads "During handling of the above exception, another exception occurred", which is a hint that the second error might be a bug in the handler rather than a deliberate translation. The attributes record which kind of link exists:

```python
>>> try:
...     try:
...         {}["a"]
...     except KeyError:
...         raise RuntimeError("lookup failed")
... except RuntimeError as e:
...     print(repr(e.__context__), e.__cause__)
...     print(e.__suppress_context__)
KeyError('a') None
False
```

### `from None`

To hide the original error, for instance because it is an implementation detail that would only confuse the user, write `raise RuntimeError("no such setting") from None`. The context is still stored in `__context__`, but `__suppress_context__` becomes `True` and the traceback does not print it.

Use `from None` sparingly. Hiding the cause makes debugging harder, and it is only worth it when the cause is noise. Conversely, always write `from err` when translating an exception, so the chain says it was deliberate.

## Exception groups and `except*`

Sometimes several independent errors happen together: a batch of tasks of which three failed, or several validators that each found a problem. An `ExceptionGroup` wraps a list of exceptions into one exception, and `except*` handles members of the group by type:

```python
>>> eg = ExceptionGroup("batch", [
...     ValueError(1), TypeError("t"), KeyError("k")])
>>> try:
...     raise eg
... except* ValueError as g:
...     print("values:", g.exceptions)
... except* (TypeError, KeyError) as g:
...     print("others:", g.exceptions)
values: (ValueError(1),)
others: (TypeError('t'), KeyError('k'))
```

Unlike `except`, **every** `except*` clause that matches runs, and each receives a new group containing only the members of its type. Whatever no clause handled is raised again, as a group, when the `try` statement ends:

```python
>>> g2 = ExceptionGroup("g", [ValueError(1), KeyError("k")])
>>> try:
...     try:
...         raise g2
...     except* ValueError:
...         print("handled the ValueError")
... except ExceptionGroup as rest:
...     print(repr(rest))
handled the ValueError
ExceptionGroup('g', [KeyError('k')])
```

If a plain exception reaches an `except*`, Python wraps it in a group with an empty message, so the clause body works the same way for both. `eg.split(ValueError)` and `eg.subgroup(ValueError)` do the same selection without a `try`.

An uncaught group prints each member in its own indented block:

```python
errors = [ValueError(1), TypeError("t")]
raise ExceptionGroup("batch", errors)
```

```text
  + Exception Group Traceback (most recent call last):
  |   File "app.py", line 2, in <module>
  |     raise ExceptionGroup("batch", errors)
  | ExceptionGroup: batch (2 sub-exceptions)
  +-+---------------- 1 ----------------
    | ValueError: 1
    +---------------- 2 ----------------
    | TypeError: t
    +------------------------------------
```

A few rules apply. A `try` statement cannot mix `except` and `except*`. `return` is not allowed inside an `except*` block, and `break` and `continue` are disallowed when they would jump *out* of the `except*` block (a loop wholly inside `except*` may use them). `ExceptionGroup` itself inherits from both `Exception` and `BaseExceptionGroup`: `ExceptionGroup` can wrap only `Exception` instances, while `BaseExceptionGroup` is used when a group contains `BaseException` subclasses such as `KeyboardInterrupt` or `SystemExit` (so `except Exception` does not catch it). And `except* ExceptionGroup` is a `TypeError` when it is reached. In practice you rarely build groups by hand: the place you meet them is `asyncio.TaskGroup` (Chapter 14), which collects the failures of concurrent tasks into one group, and you handle them with `except*`.

> **Coming from JS/TS.** `ExceptionGroup` is `AggregateError`, which `Promise.any` rejects with and which has an `.errors` array. The difference is the syntax: in JavaScript you loop over `.errors` and test each with `instanceof`, while Python's `except*` does the sorting by type and re-raises what is left.

## Context managers

### The `with` statement

A context manager is an object that sets something up when a block starts and tears it down when the block ends, however it ends. The `with` statement runs that protocol. The standard example is a file:

```python
>>> from pathlib import Path
>>> import tempfile
>>> d = Path(tempfile.mkdtemp())
>>> with open(d / "a.txt", "w") as f:
...     print("hello", file=f)
>>> f.closed
True
>>> (d / "a.txt").read_text()
'hello\n'
```

`as f` binds whatever the context manager's setup returns (for files, the file itself). The file is closed when the block ends, including when it is left by an exception, `return` or `break`. After the block, `f` is still bound: unlike `except ... as`, `with ... as` does not delete the name.

Several managers can share one `with`. Wrap them in parentheses to spread them over lines:

```python
>>> with (
...     open(d / "a.txt") as src,
...     open(d / "b.txt", "w") as dst,
... ):
...     dst.write(src.read())
6
>>> (d / "b.txt").read_text()
'hello\n'
```

The 6 is the return value of `write`, which the REPL echoes. The managers are entered left to right and exited in the opposite order.

> **Coming from JS/TS.** Without `using`, JavaScript has `try { ... } finally { handle.close() }`. The `using` declaration (explicit resource management, supported by TypeScript 5.2 and arriving in runtimes) is the same idea as `with`: `using f = open()` calls `f[Symbol.dispose]()` when the scope ends. Python's version is a block statement rather than a declaration, and it has been the standard way to manage files, locks, database connections and temporary state for a very long time.

### The protocol: `__enter__` and `__exit__`

A context manager is any object with `__enter__` and `__exit__` methods (Chapter 6 covered dunder methods). `__enter__` runs when the block starts, and its return value is what `as` binds. `__exit__` runs when it ends, and receives the exception type, value and traceback, or three `None`s if there was no exception:

```python
>>> class Section:
...     def __init__(self, name):
...         self.name = name
...     def __enter__(self):
...         print("enter", self.name)
...         return self
...     def __exit__(self, exc_type, exc, tb):
...         print("exit", self.name, exc_type)
...         return False
>>> with Section("a") as s:
...     print("inside", s.name)
enter a
inside a
exit a None
>>> with Section("b"):
...     1 / 0
enter b
exit b <class 'ZeroDivisionError'>
ZeroDivisionError: division by zero
```

If `__exit__` returns a true value, the exception is **suppressed**: the `with` statement ends normally and execution continues after it. Returning `False` or `None` lets the exception continue, which is what almost every context manager should do:

```python
>>> class Ignore:
...     def __init__(self, *types):
...         self.types = types
...     def __enter__(self):
...         return self
...     def __exit__(self, exc_type, exc, tb):
...         return exc_type is not None and issubclass(
...             exc_type, self.types)
>>> with Ignore(KeyError):
...     {}["x"]
...     print("not reached")
>>> print("continues")
continues
```

The statement after the failing line inside the block does not run: suppression ends the block, it does not resume it. Never re-raise the exception you were given from `__exit__`; return a false value and let Python continue the propagation.

### Writing them with `@contextmanager`

A class is a lot of ceremony for a few lines of setup and teardown. `contextlib.contextmanager` turns a generator (Chapter 5) with one `yield` into a context manager. Everything before the `yield` is the setup, the yielded value is bound by `as`, and everything after it is the teardown:

```python
>>> from contextlib import contextmanager
>>> @contextmanager
... def section(name):
...     print("enter", name)
...     try:
...         yield name.upper()
...     finally:
...         print("exit", name)
>>> with section("a") as label:
...     print("inside", label)
enter a
inside A
exit a
```

When the block raises, Python throws the exception into the generator at the `yield`. The `try`/`finally` is therefore essential. Without it, the teardown is skipped on errors, which defeats the purpose:

```python
>>> @contextmanager
... def broken():
...     print("enter")
...     yield
...     print("cleanup")
>>> with broken():
...     raise ValueError
enter
ValueError
```

To suppress an exception in a generator-based manager, catch it around the `yield` and do not re-raise it. Typical uses are temporary state that must be restored (an environment variable, a working directory, a database transaction), timing a block, and holding a lock.

### The `contextlib` toolbox

`contextlib` ships the managers you would otherwise write yourself. `suppress` ignores the listed exceptions, which is the clean spelling of `try`/`except`/`pass`:

```python
>>> from contextlib import suppress
>>> with suppress(FileNotFoundError):
...     (d / "missing.txt").unlink()
>>> (d / "missing.txt").exists()
False
```

`closing` turns any object that has a `close()` method into a context manager: `closing(obj)` calls `obj.close()` at the end of the block.

`chdir` changes the working directory for the length of the block and restores it afterwards. That is process-wide state, so it is for scripts and tests, not for code that runs concurrently.

`nullcontext` does nothing, and is a stand-in when a `with` is required but the manager is optional. Whatever you pass is what `as` receives, so `nullcontext(sys.stdin)` and `open(name)` can feed the same `with` statement, and only the file is closed.

`ExitStack` handles a number of managers that is not known in advance. Each `enter_context` call registers a manager, `callback` registers a plain function, and everything is unwound in reverse order when the `with` block ends:

```python
>>> from contextlib import ExitStack
>>> with ExitStack() as stack:
...     a = stack.enter_context(Section("a"))
...     b = stack.enter_context(Section("b"))
...     cb = stack.callback(print, "last callback")
...     print("body")
enter a
enter b
body
last callback
exit b None
exit a None
```

`ExitStack` is the right tool for "open all of these files", for conditional managers, and for tests that register cleanups as they go.

`async with`, `__aenter__` and `__aexit__`, and `contextlib.asynccontextmanager` are the same ideas for coroutines. They are covered with `asyncio` in Chapter 14.

## EAFP and LBYL

Python programmers often describe two styles. **LBYL** ("look before you leap") checks that an operation will work and then performs it. **EAFP** ("easier to ask forgiveness than permission") performs the operation and handles the exception if it fails. Python's culture leans towards EAFP, because exceptions are cheap enough and because the checks are often wrong.

A dictionary lookup shows the two styles, and also the third and best answer, which is to use the method that already encodes the default:

```python
>>> settings = {"theme": "dark"}
>>> if "font" in settings:
...     font = settings["font"]
... else:
...     font = "mono"
>>> try:
...     font = settings["font"]
... except KeyError:
...     font = "mono"
>>> settings.get("font", "mono")
'mono'
```

Use `.get` when a default is all you need. Use `try`/`except KeyError` when the missing key needs more than a default, such as raising a better error. Use `in` when you only want to know whether the key is there.

LBYL has a real problem with anything shared: the world can change between the check and the action. That window is a **race condition**, and the classic case is a file:

```python
>>> p = d / "config.txt"
>>> if p.exists():
...     text = p.read_text()   # may have vanished
>>> try:
...     text = p.read_text()
... except FileNotFoundError:
...     text = ""
>>> text
''
```

In the first form, another process can delete the file after `exists()` returns true, and the `read_text()` raises anyway, so you need the `try` regardless. The second form is shorter and correct.

Checks can also be simply wrong. `str.isdigit()` is a tempting guard before `int()`, but it disagrees with `int()` in both directions:

```python
>>> "-5".isdigit(), "²".isdigit()
(False, True)
>>> int("-5")
-5
>>> int("²")
ValueError: invalid literal for int() with base 10: '²'
```

LBYL remains the right choice when the check is cheap and the failure is expensive or is not an exception, for example validating user input before starting a long job.

> **Coming from JS/TS.** JavaScript style prefers checks (`if (x?.y)`, `key in obj`) because throwing is costly in culture and tooling. In Python, `StopIteration` ends every `for` loop and `KeyError` is routine, so exceptions are normal control flow. They are still not free, so don't use them in a hot loop where the failure is the common case.

## Warnings and assertions

### The `warnings` module

An exception stops the program. A **warning** reports a problem and lets the program continue. Libraries use `warnings.warn` to announce deprecations; `stacklevel=2` attributes the warning to the caller's line rather than the library's:

```python
import warnings

def old():
    warnings.warn("old() is deprecated", DeprecationWarning,
                  stacklevel=2)

old()
```

```text
app.py:7: DeprecationWarning: old() is deprecated
  old()
```

By default Python shows a `DeprecationWarning` only when the code that triggers it is in `__main__`, so end users of a library are not flooded, but a developer running a script sees it. Warnings can be turned into exceptions, which is how test suites and CI make deprecations fail the build: run with `python -W error`, or call `warnings.simplefilter("error")`. `warnings.catch_warnings` is itself a context manager, and with `record=True` it collects the warnings instead of printing them:

```python
>>> import warnings
>>> def old():
...     warnings.warn("old() is old", DeprecationWarning)
>>> with warnings.catch_warnings(record=True) as caught:
...     warnings.simplefilter("always")
...     old()
>>> caught[0].category.__name__, str(caught[0].message)
('DeprecationWarning', 'old() is old')
```

Chapter 15 shows `pytest.raises` and `pytest.warns`, which wrap these ideas for tests.

### `assert`

`assert condition, message` raises `AssertionError` when the condition is false:

```python
>>> assert 1 + 1 == 3, "math is broken"
AssertionError: math is broken
```

Assertions state what the programmer believes to be true at that point: an internal invariant, a postcondition after a tricky algorithm. They are **removed** when Python runs with the `-O` flag, along with the `if __debug__:` blocks. The condition is not evaluated at all:

```python
>>> import subprocess, sys
>>> code = "assert False, 'x'; print('after assert')"
>>> def run(*flags):
...     return subprocess.run(
...         [sys.executable, *flags, "-c", code],
...         capture_output=True, text=True).stdout
>>> run()
''
>>> run("-O")
'after assert\n'
```

Never use `assert` to validate input or enforce security rules, such as `assert user.is_admin`. A deployment that runs with `-O` or `PYTHONOPTIMIZE` silently skips the check. Validation that must always happen is a plain `if` and a `raise ValueError(...)` (or your own exception). Another trap is the parenthesised form `assert (cond, "message")`: it asserts a non-empty tuple, which is always true, and Python warns about it at compile time (`SyntaxWarning: assertion is always true, perhaps remove parentheses?`).

## Mental model checklist

- Only `BaseException` subclasses can be raised; handle `Exception` subclasses, and let `KeyboardInterrupt` and `SystemExit` through.
- `except` matches by class, top to bottom, and the first match wins; subclasses are matched by their parents.
- `else` runs when the body had no exception; `finally` always runs, and a `return` inside it hides errors.
- The `as` name of an `except` clause is deleted when the clause ends.
- A bare `raise` re-raises the current exception unchanged; `raise X from err` records the cause; `from None` hides the context.
- An `ExceptionGroup` carries several exceptions, and `except*` splits it by type and runs every clause that matches.
- `with` calls `__enter__`, binds its result, and calls `__exit__` however the block ends; a true return value from `__exit__` suppresses the exception.
- A `@contextmanager` generator needs `try`/`finally` around its `yield` to clean up after errors.
- `assert` is for invariants and disappears under `-O`.

## Key takeaways

- Catch the narrowest class that you can actually handle, keep `try` bodies small, and put success-only code in `else`.
- Never write a bare `except:`; handle `Exception` only at the outer edge of a program.
- Define one base exception per package, subclass it for specific failures, and end names with `Error`. Inherit from a built-in as well when callers may expect it (`ValueError`).
- Use `raise NewError(...) from err` when translating errors, a bare `raise` when only observing them, and `add_note()` to attach context.
- Python 3.14 allows `except A, B:` without parentheses, but only without `as`, and 3.13 rejects it; the parenthesised tuple works everywhere.
- Don't `return`, `break` or `continue` out of a `finally` block: 3.14 and 3.15 warn, and the exception in flight is lost.
- Use `with` for anything that needs cleanup, and `contextlib` (`contextmanager`, `suppress`, `closing`, `chdir`, `nullcontext`, `ExitStack`) before writing a class.
- Prefer EAFP for operations on shared resources such as files, to avoid check-then-act races, and use `.get` for plain dictionary defaults.
- Use `warnings` for problems that should not stop the program, and `assert` only for internal invariants, never for validation.

## Review Questions

1. Which classes can you pass to `raise`? What happens with `raise "oops"`?
2. What is the difference between `BaseException` and `Exception`, and which three non-error exceptions derive directly from `BaseException`?
3. A function calls `open("data.txt")`. Which `except` clause handles only a missing file, and which handles every operating-system failure?
4. In a traceback, which end holds the line that raised the exception? What do the `~` and `^` markers under a source line show?
5. What does this print?

    ```python
    def f():
        try:
            return "try"
        finally:
            print("finally")

    print(f())
    ```

6. When does the `else` clause of a `try` statement run, and why put code there rather than at the end of the `try` body?
7. What does this print, which clause runs, and why does the other not run?

    ```python
    try:
        {}["k"]
    except LookupError:
        print("lookup")
    except KeyError:
        print("key")
    ```

8. Write the two forms of a clause that handles both `ValueError` and `TypeError`. Which one is a `SyntaxError` on Python 3.13, and which form is not allowed together with `as` even on 3.15?
9. After this code runs, what happens at the last line, and why?

    ```python
    try:
        int("x")
    except ValueError as err:
        pass
    print(err)
    ```

10. Why does a bare `except:` make a program hard to stop, and what is the broadest handler that does not have this problem?
11. What does this return, and what does Python 3.15 say when the file is compiled?

    ```python
    def f():
        try:
            1 / 0
        finally:
            return "done"
    ```

12. Write a custom exception `InvalidAge` that is both a `ValueError` and your package's `AppError`, and stores the offending value in an attribute.
13. What is the difference between `raise A from B`, an implicit `__context__` and `raise A from None`? Which attributes record each?
14. What does this print?

    ```python
    try:
        try:
            raise KeyError("a")
        except KeyError as e:
            raise ValueError("b") from e
    except ValueError as v:
        print(type(v.__cause__).__name__, v.__suppress_context__)
    ```

15. What does `except*` do differently from `except` when several clauses match an exception group? What happens to the members that no clause handles?
16. Which standard-library feature produces exception groups that you will handle with `except*`, and which JavaScript class is the closest equivalent?
17. In a `with` statement, what does `__exit__` receive, and what makes it suppress the exception?
18. What does this print?

    ```python
    class M:
        def __enter__(self):
            print("in")
            return 42
        def __exit__(self, *args):
            print("out")

    with M() as x, M():
        print(x)
    ```

19. Find the bug: this context manager does not release the lock when the body raises.

    ```python
    from contextlib import contextmanager

    @contextmanager
    def locked(lock):
        lock.acquire()
        yield
        lock.release()
    ```

20. Rewrite `try: os.remove(path) except FileNotFoundError: pass` with a `contextlib` helper.
21. When would you reach for `ExitStack`, and in what order does it unwind?
22. Explain the race condition in `if os.path.exists(p): open(p)`, and show the EAFP version.
23. Why is `if s.isdigit(): n = int(s)` an unreliable guard? Give a string for which it is wrong in each direction.
24. A library function is deprecated. How do you tell callers, and how can a test suite turn that into a failure?
25. A colleague writes `assert user.is_admin` at the top of an admin-only function. What is wrong, and what should it be?
