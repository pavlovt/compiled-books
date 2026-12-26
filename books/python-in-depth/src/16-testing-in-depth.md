# Testing in Depth

Python's testing story is simpler than JavaScript's: one test runner, **pytest**, dominates, and the standard library supplies the mocking toolkit. This chapter covers pytest's model (plain functions, plain `assert`, fixtures injected by name), parametrized tests and markers, `unittest.mock` and when to avoid it, async tests, property-based testing with Hypothesis, coverage and the layout of a test suite. It ends with a worked example that uses all of them on one module.

The examples use pytest 9.2, Hypothesis 6.177, pytest-cov 7.1 and pytest-asyncio 1.5 on CPython 3.15.2. The output was produced on Windows with the `COLUMNS` environment variable set to 61, so pytest wrapped its own lines to fit the page. Paths are shown with forward slashes, where Windows prints backslashes.

## A project to test

Every example lives in one project with the `src/` layout from Chapter 8:

```bash
uv init --lib shop
cd shop
uv add httpx
uv add --dev pytest hypothesis pytest-cov pytest-asyncio
```

The sections below explain each line of the test configuration, which goes in `pyproject.toml`:

```toml
[tool.pytest]
testpaths = ["tests"]
addopts = ["-ra", "--import-mode=importlib"]
strict = true
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
markers = [
    "slow: takes more than a second",
    "integration: needs real services",
]
```

The first module under test parses and formats prices. `src/shop/prices.py`:

```python
from decimal import Decimal, InvalidOperation

CENT = Decimal("0.01")


def parse_price(text: str) -> Decimal:
    """Parse "12.5", "$12.50" or "1,299" into a Decimal."""
    cleaned = text.strip().removeprefix("$").replace(",", "")
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        raise ValueError(f"not a price: {text!r}") from None
    if value < 0:
        raise ValueError(f"negative price: {text!r}")
    return value.quantize(CENT)


def format_price(value: Decimal) -> str:
    """Format a price for display.

    >>> format_price(Decimal("1299.5"))
    '$1,299.50'
    """
    return f"${value:,.2f}"
```

## pytest basics

A test is a function whose name starts with `test`, in a file whose name starts with `test_` or ends with `_test.py`. It passes if it returns and fails if it raises. `tests/test_prices.py`:

```python
from decimal import Decimal

import pytest

from shop.prices import format_price, parse_price


def test_parses_plain_number():
    assert parse_price("12.5") == Decimal("12.50")


def test_strips_symbol_and_commas():
    assert parse_price(" $1,299 ") == Decimal("1299.00")


def test_formats_with_separators():
    assert format_price(Decimal("1234.5")) == "$1,234.50"


def test_rejects_garbage():
    with pytest.raises(ValueError, match="not a price"):
        parse_price("twelve")
```

```bash
uv run pytest
```

```text
=================== test session starts ====================
platform win32 -- Python 3.15.2, pytest-9.2.0, pluggy-1.7.0
rootdir: /shop
configfile: pyproject.toml
testpaths: tests
collected 4 items

tests/test_prices.py ....                             [100%]

==================== 4 passed in 0.43s =====================
```

The header (shortened here) names the Python and pytest versions, the root directory, the configuration file and the plugins. Each `.` is a passing test.

**Discovery.** Starting from `testpaths`, or from the arguments you pass, pytest collects files named `test_*.py` or `*_test.py`, and in them functions named `test*` and methods named `test*` of classes named `Test*` (without an `__init__`). There is no registration and no `describe` block; a class is only a way to group tests, and pytest creates a new instance of it for every test, so its tests share nothing unless a fixture shares it.

> **Coming from JS/TS.** Vitest's `describe`/`it`/`expect` become modules, functions and the `assert` statement, and nothing is imported to make them work. `expect(x).toEqual(y)` is `assert x == y`, `toBe` is `is`, `toThrow` is `pytest.raises`, `toBeCloseTo` is `pytest.approx`, `beforeEach`/`afterEach` are fixtures and `test.each` is `parametrize`. There is no built-in watch mode; the pytest-watcher plugin adds one.

### Plain `assert` and assertion rewriting

pytest rewrites the `assert` statements in test modules when it imports them, so that a failure reports the values involved instead of a bare `AssertionError`. This file fails on purpose, `tests/test_failures.py`:

```python
def test_order():
    expected = {"sku": "A1", "qty": 2, "price": "9.99"}
    actual = {"sku": "A1", "qty": 3, "price": "9.99"}
    assert actual == expected


def test_total():
    prices = [3, 4, 5]
    assert sum(prices) < 10, "order too large"
```

```bash
uv run pytest -q --tb=short tests/test_failures.py
```

```text
FF                                                    [100%]
========================= FAILURES =========================
________________________ test_order ________________________
tests/test_failures.py:4: in test_order
    assert actual == expected
E
E     Omitting 2 identical items, use -vv to show
E     Differing items:
E     {'qty': 3} != {'qty': 2}
E     Use -v to get more diff
________________________ test_total ________________________
tests/test_failures.py:9: in test_total
    assert sum(prices) < 10, "order too large"
E   AssertionError: order too large
E   assert 12 < 10
E    +  where 12 = sum([3, 4, 5])
================= short test summary info ==================
FAILED tests/test_failures.py::test_order - AssertionError...
FAILED tests/test_failures.py::test_total - AssertionError...
2 failed in 0.50s
```

The output is shortened by one line, the `E` line that repeats the two dictionaries. For the dictionaries, pytest reports which items match and which differ; for the sum, the computed value, the call that produced it and the message after the comma. `-vv` shows full diffs of long strings and collections. Rewriting applies only to test modules, `conftest.py` files and modules registered with `pytest.register_assert_rewrite`. An `assert` in application code is not rewritten, and `python -O` removes it altogether, so never use it to validate input.

### Exceptions and floats

`pytest.raises` fails the test unless the block raises the given exception or a subclass. `match=` is a regular expression searched for in `str(exception)`, and the `as` target is an `ExceptionInfo`:

```python
>>> import pytest
>>> from shop.prices import parse_price
>>> with pytest.raises(ValueError) as excinfo:
...     parse_price("-1")
...
>>> excinfo.value.args
("negative price: '-1'",)
>>> with pytest.raises(ValueError, match="negative"):
...     parse_price("abc")
...
AssertionError: Regex pattern did not match.
>>> 0.1 + 0.2 == pytest.approx(0.3)
True
>>> {"a": 1 / 3} == pytest.approx({"a": 0.333}, abs=1e-3)
True
```

The full `AssertionError` message also shows the expected pattern and the actual message. Because `match` is a regular expression, pass a literal message containing `(`, `[` or `.` through `re.escape`. Keep the `with` block small: if an earlier line raises the same exception type, the test passes for the wrong reason. `pytest.approx` compares with a relative tolerance of `1e-6` by default, and works on numbers, sequences and dictionary values.

### Running a subset

The options you use every day:

- `-q` quieter, `-v` one line per test, `-vv` full diffs; `-s` shows `print` output instead of capturing it.
- `-x` stops at the first failure, `--maxfail=3` after three.
- `-k EXPR` selects tests whose names, including module and class names, match an expression.
- `tests/test_prices.py::test_rejects_garbage` runs one test by its **node ID**.
- `--lf` reruns only the tests that failed last time; `--ff` runs them first, then the rest.
- `--tb=short`, `--tb=line` and `--tb=no` shorten tracebacks; `--durations=5` lists the five slowest tests.

```bash
uv run pytest -q -k "prices and not garbage"
```

```text
...                                                   [100%]
3 passed, 3 deselected in 0.43s
```

## Configuring pytest

Since pytest 9, configuration lives in a native `[tool.pytest]` table (Chapter 1) whose values are real TOML types: lists for `addopts` and `testpaths`, `true` and `false` for booleans. Older projects use `[tool.pytest.ini_options]`, where every value is a string as in an `.ini` file. pytest 9 reads either, and refuses to start if a `pyproject.toml` has both.

The table at the start of the chapter sets:

- `testpaths`: where a bare `pytest` looks for tests, instead of searching the whole project directory.
- `addopts`: options added to every run. `-ra` prints a summary line for every test that did not pass. `--import-mode=importlib` is explained under "Organising a test suite".
- `strict = true`: every strictness option. In pytest 9.2 those are `strict_config` (unknown configuration keys are errors), `strict_markers` (unregistered markers are errors), `strict_xfail` (an `xfail` test that passes fails the run) and `strict_parametrization_ids` (duplicate parametrize IDs are errors). Later versions may add options to the group; that is the point of opting in.
- `markers`: the custom markers, described below.
- `asyncio_mode` and `asyncio_default_fixture_loop_scope`: settings for pytest-asyncio, described under "Async tests".

Strictness turns silent typos into errors. With `testpath` (no `s`) in the table, pytest stops with `ERROR: Unknown config option: testpath`; without `strict`, it prints a warning and searches the whole project.

## Fixtures

A **fixture** provides something a test needs. The test asks for it by naming it as a parameter; pytest calls the fixture function and passes in the result. The next module keeps stock levels in a JSON file. `src/shop/inventory.py`:

```python
import json
import logging
from pathlib import Path

log = logging.getLogger(__name__)


class Inventory:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.stock: dict[str, int] = {}
        if path.exists():
            self.stock = json.loads(path.read_text("utf-8"))

    def add(self, sku: str, qty: int) -> None:
        self.stock[sku] = self.stock.get(sku, 0) + qty

    def remove(self, sku: str, qty: int) -> None:
        n = self.stock.get(sku, 0)
        if qty > n:
            raise ValueError(f"only {n} of {sku} in stock")
        self.stock[sku] = n - qty
        if self.stock[sku] == 0:
            log.warning("%s is out of stock", sku)

    def save(self) -> None:
        self.path.write_text(json.dumps(self.stock), "utf-8")

    def report(self) -> None:
        for sku, qty in sorted(self.stock.items()):
            print(f"{sku:<6}{qty:>4}")
```

Fixtures that several test files use go in a `conftest.py`. pytest loads every `conftest.py` from the root of the run down to a test's directory, and their fixtures are available to the tests below them without an import. `tests/conftest.py`:

```python
import pytest

from shop.inventory import Inventory


@pytest.fixture
def inventory(tmp_path):
    return Inventory(tmp_path / "stock.json")
```

`inventory` itself asks for `tmp_path`, a built-in fixture that gives each test a new empty directory as a `Path`. Fixtures compose like this into a graph that pytest resolves. `tests/test_inventory.py`:

```python
import logging

from shop.inventory import Inventory


def test_save_and_reload(inventory):
    inventory.add("A1", 5)
    inventory.save()
    assert Inventory(inventory.path).stock == {"A1": 5}


def test_report(inventory, capsys):
    inventory.add("B2", 12)
    inventory.add("A1", 3)
    inventory.report()
    out = capsys.readouterr().out
    assert out == "A1       3\nB2      12\n"


def test_warns_when_sold_out(inventory, caplog):
    inventory.add("A1", 1)
    with caplog.at_level(logging.WARNING):
        inventory.remove("A1", 1)
    assert caplog.messages == ["A1 is out of stock"]
```

```bash
uv run pytest -q tests/test_inventory.py
```

```text
...                                                   [100%]
3 passed in 0.47s
```

`capsys` captures what the code writes to `sys.stdout` and `sys.stderr`; `readouterr()` returns both and empties the buffers. (`capfd` works at the file-descriptor level, for subprocesses and C extensions.) `caplog` captures log records: `caplog.messages` holds the formatted messages, `caplog.records` the `LogRecord` objects, and `caplog.at_level` sets the level for a block.

> **Coming from JS/TS.** Fixtures replace `beforeEach`/`afterEach` and the `let` variables they assign. Each test declares what it needs: a test that does not name `inventory` never creates one, and any combination of fixtures works without nesting `describe` blocks. pytest matches fixtures by **parameter name**, so renaming a parameter changes which fixture the test gets.

### Teardown with `yield`, and scopes

A fixture that needs cleanup `yield`s its value instead of returning it. The code after `yield` runs when the fixture goes out of scope, even if the test failed. By default that is after each test (`scope="function"`); `"class"`, `"module"`, `"package"` and `"session"` share one instance across a wider group. `tests/test_scopes.py`:

```python
import pytest


@pytest.fixture(scope="module")
def server():
    print("\nstart server")
    yield "http://localhost:8000"
    print("stop server")


@pytest.fixture
def client(server):
    print(f"connect to {server}")
    yield {"base_url": server}
    print("disconnect")


def test_one(client):
    assert client["base_url"].startswith("http://")


def test_two(client):
    assert client["base_url"].endswith(":8000")
```

```bash
uv run pytest -q -s tests/test_scopes.py
```

```text
start server
connect to http://localhost:8000
.disconnect
connect to http://localhost:8000
.disconnect
stop server

2 passed in 0.41s
```

`-s` lets the prints through; each `.` appears where its test finished. The module-scoped `server` starts once and stops after the module's last test, while `client` is set up and torn down around every test. A fixture may only request fixtures of the same or a wider scope: a session-scoped fixture that asks for the function-scoped `tmp_path` is an error, which is why `tmp_path_factory` exists.

Use wide scopes for expensive resources that tests do not change, such as a database engine or a started server, and function scope for anything a test can modify. A shared mutable object is the usual cause of tests that pass alone and fail together.

### Factories, autouse and `monkeypatch`

When tests need several differently configured objects, a fixture can return a **factory** function instead of an object; `make_cart` in the worked example is one.

`monkeypatch` changes the environment for one test and undoes every change afterwards: `setenv` and `delenv` for environment variables (`delenv(name, raising=False)` when it may be unset), `setattr` and `delattr` for attributes of modules, classes and objects, `setitem` for dictionaries, `chdir` for the working directory and `syspath_prepend` for `sys.path`. A fixture with `autouse=True` applies to every test in its scope without being named. Together they make a useful guard: this fixture makes any real `httpx` request (sync or async) from a test fail (it does not intercept `urllib` or raw sockets). Add this to `tests/conftest.py`:

```python
@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(self, request):
        raise RuntimeError(f"network call: {request.url}")

    async def arefuse(self, request):
        raise RuntimeError(f"network call: {request.url}")

    monkeypatch.setattr(
        "httpx.HTTPTransport.handle_request", refuse)
    monkeypatch.setattr(
        "httpx.AsyncHTTPTransport.handle_async_request",
        arefuse,
    )
```

Other built-in fixtures include `request` (the requesting test's context, used by parametrized fixtures), `recwarn` (captured warnings; `pytest.warns` is the context-manager form), `tmp_path_factory`, `pytestconfig` and `cache`. `uv run pytest --fixtures` lists every fixture available to the project, with its docstring.

## Parametrize and markers

`@pytest.mark.parametrize` runs one test function with several sets of arguments. Each set becomes a separate test with its own ID and its own result. `tests/test_cases.py`:

```python
from decimal import Decimal

import pytest

from shop.prices import parse_price


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("12", "12.00"),
        ("$1,299.99", "1299.99"),
        ("0.125", "0.12"),
        pytest.param("1.299,99", "1299.99", id="european",
                     marks=pytest.mark.xfail(
                         reason="no decimal comma")),
    ],
)
def test_parse(text, expected):
    assert parse_price(text) == Decimal(expected)


@pytest.mark.parametrize(
    "text", ["", "abc", "1.2.3"],
    ids=["empty", "word", "dots"])
def test_rejects(text):
    with pytest.raises(ValueError):
        parse_price(text)
```

`--collect-only` lists the tests without running them:

```bash
uv run pytest -q --collect-only tests/test_cases.py
```

```text
tests/test_cases.py::test_parse[12-12.00]
tests/test_cases.py::test_parse[$1,299.99-1299.99]
tests/test_cases.py::test_parse[0.125-0.12]
tests/test_cases.py::test_parse[european]
tests/test_cases.py::test_rejects[empty]
tests/test_cases.py::test_rejects[word]
tests/test_cases.py::test_rejects[dots]

7 tests collected in 0.43s
```

pytest builds IDs from the argument values (`12-12.00`); `ids=` or `pytest.param(..., id=...)` gives readable names, which matter when the values are long or are objects. `pytest.param` also attaches marks to one case, here an expected failure. The third case pins down that `quantize` rounds half to even, as `round` does (Chapter 2): a table of cases is a good place for behaviour like that.

Stacking two `parametrize` decorators runs the cartesian product, so 3 and 4 cases give 12 tests. Fixtures can be parametrized too, with `@pytest.fixture(params=[...])` and `request.param`; every test that uses such a fixture runs once per value, which is how one suite runs against two database backends.

> **Coming from JS/TS.** `parametrize` is `test.each` with better reporting: every case has a node ID that you can run alone, select with `-k` and see in the `--lf` list.

### Skip, skipif and xfail

Markers are labels attached with `@pytest.mark.NAME`. The built-in ones change how a test runs:

- `@pytest.mark.skip(reason=...)` never runs the test; `pytest.skip("...")` skips from inside a test or fixture at run time.
- `@pytest.mark.skipif(condition, reason=...)` skips when the condition is true, for platform and version differences. `pytest.importorskip("module")` skips when an optional dependency is missing.
- `@pytest.mark.xfail(reason=...)` runs the test and expects it to fail: a failure is reported as `xfailed`, an unexpected pass as `XPASS`, which fails the run under `strict_xfail`.

`tests/test_markers.py`:

```python
import sys

import pytest


@pytest.mark.skipif(sys.platform == "win32",
                    reason="needs POSIX file modes")
def test_file_mode():
    assert True


@pytest.mark.xfail(reason="bug #12")
def test_known_bug():
    assert round(2.675, 2) == 2.68


@pytest.mark.xfail(reason="bug #13, fixed since")
def test_fixed_bug():
    assert 1 + 1 == 2
```

```bash
uv run pytest -q tests/test_markers.py
```

```text
sxF                                                   [100%]
========================= FAILURES =========================
______________________ test_fixed_bug ______________________
[XPASS(strict)] bug #13, fixed since
================= short test summary info ==================
SKIPPED [1] tests/test_markers.py:6: needs POSIX file modes
XFAIL tests/test_markers.py::test_known_bug - bug #12
FAILED tests/test_markers.py::test_fixed_bug - [XPASS(stri...
1 failed, 1 skipped, 1 xfailed in 0.58s
```

This ran on Windows, so the first test was skipped (`s`). The second failed as expected (`x`). The third passed although it is marked `xfail`; strict mode turns that into a failure that tells you to remove the stale marker, where non-strict mode would only print `XPASS`.

### Custom markers

Your own markers label tests for selection with `-m`. With `strict_markers`, every marker must be registered in the `markers` list, as in the configuration at the start of the chapter; a test file that uses `@pytest.mark.slwo` then fails to collect with ``'slwo' not found in `markers` configuration option``. Without strict markers, the misspelt marker is accepted with a warning, and `-m "not slow"` runs a test you meant to exclude. `-m slow` selects the slow tests, `-m "not slow and not integration"` gives a fast local run, and `uv run pytest --markers` lists the registered markers.

## Mocking with `unittest.mock`

`unittest.mock` is in the standard library and works with pytest unchanged. A `Mock` accepts any call and any attribute access, and records what happened:

```python
>>> from unittest.mock import Mock
>>> gw = Mock()
>>> gw.charge(100, currency="USD")
<Mock name='mock.charge()' id='2297764570192'>
>>> gw.charge.call_args
call(100, currency='USD')
>>> gw.charge.assert_called_once_with(100, currency="USD")
>>> gw.charge.return_value = {"id": "ch_1"}
>>> gw.charge(5)
{'id': 'ch_1'}
>>> gw.charge.call_count
2
>>> gw.refund.assert_called()
AssertionError: Expected 'refund' to have been called.
```

`return_value` sets what a call returns. `side_effect` makes calls raise, return successive values from a list, or delegate to a function:

```python
>>> fetch = Mock(side_effect=[1, 2, ConnectionError("down")])
>>> fetch(), fetch()
(1, 2)
>>> fetch()
ConnectionError: down
>>> Mock(side_effect=lambda x: x * 2)(21)
42
```

`MagicMock` also supports the magic methods (`len`, iteration, `with`, comparisons) with sensible defaults, and is what `patch` creates by default. The assertion helpers are `assert_called`, `assert_called_once`, `assert_called_with` (checks the last call), `assert_called_once_with`, `assert_any_call`, `assert_has_calls` and `assert_not_called`; `call_args_list` and `mock_calls` record every call.

> **Coming from JS/TS.** `Mock()` is `vi.fn()`, `return_value` is `mockReturnValue`, a list `side_effect` is a chain of `mockReturnValueOnce`, and `patch` is `vi.spyOn` or `vi.mock` for a single name. There is no automatic module mocking: you replace individual names, for the duration of a `with` block, a decorated test or a fixture.

### Patch where the name is looked up

`patch("a.b.name", ...)` replaces the attribute `name` of module `a.b` and restores it afterwards. The rule that trips everyone up: patch the name **where the code under test looks it up**, not where it is defined. A module that fetches exchange rates, `src/shop/rates.py`:

```python
import os
from decimal import Decimal

import httpx


def fetch_rate(currency: str) -> Decimal:
    key = os.environ.get("RATES_API_KEY")
    if not key:
        raise RuntimeError("RATES_API_KEY is not set")
    r = httpx.get(
        f"https://rates.example.com/v1/{currency}",
        headers={"Authorization": f"Bearer {key}"},
    )
    r.raise_for_status()
    return Decimal(r.json()["rate"])
```

And a module that uses it, `src/shop/convert.py`:

```python
from decimal import Decimal

from shop.prices import CENT
from shop.rates import fetch_rate


def convert(amount: Decimal, currency: str) -> Decimal:
    return (amount * fetch_rate(currency)).quantize(CENT)
```

The natural first attempt patches the function where it is defined. `tests/test_convert.py`:

```python
from decimal import Decimal
from unittest.mock import patch

from shop.convert import convert


def test_convert():
    with patch("shop.rates.fetch_rate",
               return_value=Decimal("0.5")):
        assert convert(Decimal(10), "EUR") == Decimal("5.00")
```

```bash
uv run pytest -q --tb=short tests/test_convert.py
```

```text
F                                                     [100%]
========================= FAILURES =========================
_______________________ test_convert _______________________
tests/test_convert.py:10: in test_convert
    assert convert(Decimal(10), "EUR") == Decimal("5.00")
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^
src/shop/convert.py:8: in convert
    return (amount * fetch_rate(currency)).quantize(CENT)
                     ^^^^^^^^^^^^^^^^^^^^
src/shop/rates.py:10: in fetch_rate
    raise RuntimeError("RATES_API_KEY is not set")
E   RuntimeError: RATES_API_KEY is not set
================= short test summary info ==================
FAILED tests/test_convert.py::test_convert - RuntimeError:...
1 failed in 0.56s
```

The real `fetch_rate` ran. When `shop.convert` was imported, `from shop.rates import fetch_rate` bound the name `fetch_rate` in `shop.convert`'s own namespace to the original function. `patch` replaced the attribute of `shop.rates`, which `convert` never reads. The target must be `shop.convert.fetch_rate`. `tests/test_convert.py`:

```python
from decimal import Decimal
from unittest.mock import patch

from shop.convert import convert


def test_convert():
    with patch("shop.convert.fetch_rate",
               return_value=Decimal("0.5")):
        assert convert(Decimal(10), "EUR") == Decimal("5.00")
```

```bash
uv run pytest -q tests/test_convert.py
```

```text
.                                                     [100%]
1 passed in 0.53s
```

Had `convert.py` written `import shop.rates` and called `shop.rates.fetch_rate(...)`, the first patch would have worked, because the attribute lookup would happen in `shop.rates` at call time. `patch` also works as a decorator, `@patch("shop.convert.fetch_rate", autospec=True)`, and then passes the mock to the test as an extra argument; with several decorators, the bottom one's mock comes first. `monkeypatch.setattr("shop.convert.fetch_rate", fake)` follows the same rule and is simpler when a plain function will do. The pytest-mock plugin wraps `patch` in a `mocker` fixture, which some teams prefer to decorators.

### `autospec`: mocks with the real signature

A plain `Mock` accepts any arguments and any attribute, so a test keeps passing after the real function's signature changes, and a misspelt method name silently returns another `Mock`. `autospec=True` in `patch`, or `create_autospec`, builds a mock with the real object's signature and attributes:

```python
>>> from decimal import Decimal
>>> from unittest.mock import create_autospec
>>> from shop.rates import fetch_rate
>>> fake = create_autospec(fetch_rate)
>>> fake.return_value = Decimal(2)
>>> fake("EUR", "USD")
TypeError: too many positional arguments
>>> fake(currency="EUR")
Decimal('2')
>>> fake.assert_called_once_with("EUR")
>>> Mock().chrage(100)
<Mock name='mock.chrage()' id='2297764571536'>
```

The autospecced mock rejects the extra argument, and it knows that `currency="EUR"` and `"EUR"` are the same call. The plain `Mock` accepts the misspelt `chrage`. (Mock does reject misspelt *assertion* names such as `assert_called_once_wiht` and `called_once_with` with an `AttributeError`.) For a class, `create_autospec(cls, instance=True)` gives an instance whose methods all check their arguments. Make autospec your default.

### Async mocks

`AsyncMock` returns an awaitable from each call and has `await`-aware assertions; `patch` uses it automatically when the target is an `async def` function:

```python
>>> import asyncio
>>> from unittest.mock import AsyncMock
>>> get_rate = AsyncMock(return_value=Decimal("0.92"))
>>> asyncio.run(get_rate("EUR"))
Decimal('0.92')
>>> get_rate.assert_awaited_once_with("EUR")
```

### When not to mock

Mocks couple tests to the implementation. A test that asserts `fetch_rate` was called once with `"EUR"` breaks when the code starts caching rates, although the behaviour is still right. Prefer, in this order:

1. **Real objects** when they are fast and local: a `tmp_path` directory, an in-memory SQLite database.
2. **Injected fakes**: let the code receive its collaborator (a client, a gateway, a clock) as an argument, and pass a small fake in tests. The worked example does this with a payment gateway.
3. **A fake at the transport boundary**: for HTTP code, `httpx.MockTransport` (Chapter 13) answers requests in-process, so URL building, headers and error handling all run for real. The next section uses it.
4. **`patch`** for what you cannot inject: module-level functions, the clock, calls into `os` in code you do not want to restructure.

Assert on outcomes, such as return values and saved state, rather than on calls where you can.

## Async tests

pytest does not run coroutines by itself; an `async def` test needs a plugin. This book uses **pytest-asyncio**, the most widely used one, and Chapter 19 reuses it to test FastAPI. With `asyncio_mode = "auto"`, every `async def` test and fixture runs on an event loop without a marker. In the default `"strict"` mode you mark tests with `@pytest.mark.asyncio` and fixtures with `@pytest_asyncio.fixture`, which lets several async plugins coexist. Until `asyncio_default_fixture_loop_scope` is set, pytest-asyncio 1.5 prints a deprecation warning on every run, which is why the configuration sets it.

The alternative is AnyIO's plugin, which comes with `anyio` (a dependency of httpx and FastAPI): mark tests with `@pytest.mark.anyio` and it runs them on asyncio, or on Trio through its `anyio_backend` fixture. Use one plugin per project.

An async client for the rates API that receives its `httpx.AsyncClient`, `src/shop/rates_async.py`:

```python
import asyncio
from decimal import Decimal

import httpx


class RatesClient:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client

    async def rate(self, currency: str) -> Decimal:
        r = await self.client.get(f"/v1/{currency}")
        r.raise_for_status()
        return Decimal(r.json()["rate"])

    async def rates(self, *codes: str) -> dict[str, Decimal]:
        async with asyncio.TaskGroup() as tg:
            tasks = {c: tg.create_task(self.rate(c))
                     for c in codes}
        return {c: t.result() for c, t in tasks.items()}
```

`tests/test_rates_async.py`:

```python
from decimal import Decimal

import httpx
import pytest

from shop.rates_async import RatesClient

RATES = {"EUR": "0.92", "GBP": "0.79"}


def answer(request):
    code = request.url.path.rsplit("/", 1)[-1]
    if code not in RATES:
        return httpx.Response(404)
    return httpx.Response(200, json={"rate": RATES[code]})


@pytest.fixture
async def rates():
    async with httpx.AsyncClient(
        base_url="https://rates.test",
        transport=httpx.MockTransport(answer),
    ) as client:
        yield RatesClient(client)


async def test_many_rates(rates):
    got = await rates.rates("EUR", "GBP")
    assert got == {"EUR": Decimal("0.92"),
                   "GBP": Decimal("0.79")}


async def test_one_failure_in_group(rates):
    with pytest.RaisesGroup(httpx.HTTPStatusError):
        await rates.rates("EUR", "XYZ")
```

```bash
uv run pytest -q tests/test_rates_async.py
```

```text
..                                                    [100%]
2 passed in 0.55s
```

The async fixture opens the client and closes it after each test, and the real httpx code runs without a network. A `TaskGroup` wraps failures in an `ExceptionGroup` (Chapter 14), which `pytest.raises(httpx.HTTPStatusError)` would not match; `pytest.RaisesGroup` checks the group's contents. Each test gets a new event loop by default. A session-scoped async fixture needs `@pytest_asyncio.fixture(scope="session", loop_scope="session")`, and the tests that use it need `@pytest.mark.asyncio(loop_scope="session")`; otherwise they run on a different loop from the one the fixture's objects belong to.

## Property-based testing with Hypothesis

An example-based test checks the cases you thought of. A **property-based** test states something that must hold for every input; Hypothesis generates inputs, searches for one that breaks the property, and **shrinks** it to the simplest failing example it can find. A function that splits a bill into equal shares, `src/shop/split.py`:

```python
from decimal import Decimal

from shop.prices import CENT


def split(total: Decimal, parts: int) -> list[Decimal]:
    share = (total / parts).quantize(CENT)
    return [share] * parts
```

The property: there is one share per part and the shares add up to the total. `tests/test_split.py`:

```python
from decimal import Decimal

from hypothesis import given
from hypothesis import strategies as st

from shop.split import split

money = st.decimals(min_value=0, max_value=10_000, places=2)
counts = st.integers(min_value=1, max_value=20)


@given(total=money, parts=counts)
def test_shares_add_up(total, parts):
    shares = split(total, parts)
    assert len(shares) == parts
    assert sum(shares) == total
    assert max(shares) - min(shares) <= Decimal("0.01")
```

```bash
uv run pytest -q --tb=short tests/test_split.py
```

```text
F                                                     [100%]
========================= FAILURES =========================
____________________ test_shares_add_up ____________________
tests/test_split.py:16: in test_shares_add_up
    assert sum(shares) == total
E   AssertionError: assert Decimal('0.00') == Decimal('0.01')
E   Failing test case: test_shares_add_up(
E       total=Decimal('0.01'),
E       parts=2,
E   )
================= short test summary info ==================
FAILED tests/test_split.py::test_shares_add_up - Assertion...
1 failed in 0.65s
```

The output is shortened. Hypothesis tried random totals and part counts, found a failure and shrank it to one cent split two ways. The fix hands out the leftover cents one at a time. `src/shop/split.py`:

```python
from decimal import Decimal

from shop.prices import CENT


def split(total: Decimal, parts: int) -> list[Decimal]:
    share, extra = divmod(int(total / CENT), parts)
    return [(share + (i < extra)) * CENT
            for i in range(parts)]
```

A round-trip property for the price functions; add this to `tests/test_split.py`:

```python
from hypothesis import settings

from shop.prices import format_price, parse_price


@settings(max_examples=500)
@given(money)
def test_format_then_parse_round_trips(price):
    assert parse_price(format_price(price)) == price
```

```bash
uv run pytest -q tests/test_split.py
```

```text
..                                                    [100%]
2 passed in 0.76s
```

`@example(total=Decimal("0.01"), parts=2)` under `@given` would keep the shrunk failure as a permanent test case: explicit examples always run first.

Hypothesis is a search, not a proof. A third property for `parse_price`, `@given(st.text())` with a body that accepts only `ValueError`, found `parse_price("NAN")` raising `decimal.InvalidOperation` (`Decimal` accepts the word, then refuses to compare it with `0`; `"Infinity"` and huge exponents like `"1e30"` fail similarly in `quantize()`), but only on one of two runs, because random text rarely spells `nan` or `inf`. Guard with `if not value.is_finite() or value < 0: raise ValueError(...)`, and add known dangerous inputs with `@example`.

Three kinds of property cover most needs:

- **Invariants** of the output: the shares add up and differ by at most a cent; a sorted list is ordered and has the same elements.
- **Round trips**: `parse(format(x)) == x`, `loads(dumps(x)) == x`. They are cheap to write and catch asymmetries that example tests miss.
- **No unexpected crash**: arbitrary input gives a result or the documented exception.

**Strategies** describe the inputs: `st.integers`, `st.floats`, `st.decimals`, `st.text`, `st.booleans`, `st.none`, `st.sampled_from(seq)`, `st.lists(elements, min_size=, max_size=, unique=)`, `st.dictionaries`, `st.tuples`, `st.one_of(a, b)`, and `st.builds(cls, **strategies)`, which calls a class or function with generated arguments. `st.from_type(cls)` infers a strategy from type hints. Every strategy has `.map(f)` and `.filter(pred)`; prefer bounds and `map` to `filter`, which wastes the examples it rejects.

**Settings.** Hypothesis runs 100 examples per test by default and fails a test whose examples are too slow (over 200 ms each). `@settings` changes this per test; a **profile** changes it for a run. Register profiles in `tests/conftest.py` and select one with `--hypothesis-profile=ci`; add this to `tests/conftest.py`:

```python
from hypothesis import settings

settings.register_profile("ci", max_examples=1000)
settings.register_profile("dev", max_examples=20)
```

Failing examples are saved in a `.hypothesis/` directory and replayed first on the next run, so a failure does not vanish by chance. Keep that directory out of version control.

> **Coming from JS/TS.** Hypothesis is the Python counterpart of fast-check: `fc.assert(fc.property(...))` is `@given(...)`, arbitraries are strategies, and both shrink. Hypothesis shrinks the underlying random choices, so values built with `map` and `builds` shrink too.

## Coverage

coverage.py measures which lines and branches the tests execute, and pytest-cov runs it around a pytest session. Configure it in `pyproject.toml`:

```toml
[tool.coverage.run]
branch = true
source = ["shop"]

[tool.coverage.report]
skip_covered = true
fail_under = 90
```

```bash
uv run pytest -q --cov=shop \
    tests/test_prices.py tests/test_split.py
```

```text
====================== tests coverage ======================
_____ coverage: platform win32, python 3.15.2-final-0 ______

Name                      Stmts   Miss Branch BrPart  Cover
-----------------------------------------------------------
src/shop/convert.py           5      5      0      0     0%
src/shop/inventory.py        24     14      8      0    31%
src/shop/prices.py           13      1      2      1    87%
src/shop/rates.py            10     10      2      0     0%
src/shop/rates_async.py      14     14      0      0     0%
-----------------------------------------------------------
TOTAL                        71     44     12      1    34%

2 files skipped due to complete coverage.
6 passed in 0.32s
```

The output is shortened: above the table, pytest-cov also printed `ERROR: Coverage failure: total of 34 is less than fail-under=90`, and the run failed although every test passed. Two of the test files cannot cover the whole package, which is the point of the example: `fail_under` (or `--cov-fail-under=N`) is how CI keeps a floor. Write `--cov=shop`, not `--cov shop`: `--cov` takes an optional value, so `--cov tests/test_prices.py` measures a "source" called `tests/test_prices.py` and reports no data.

`branch = true` turns on **branch coverage**: for every `if` and loop, whether both outcomes happened. A line can run while one of its branches never does, as with an `if` whose condition is always true in the tests; `BrPart` counts those partial branches. `--cov-report=term-missing` adds a `Missing` column with the missed lines and branches (`14->16` means the jump from line 14 to 16 never happened). Without pytest-cov, `uv run coverage run -m pytest` followed by `uv run coverage report` does the same job, and `coverage html` writes a browsable report.

Treat coverage as a map of what is untested, not as a score. Code that runs is not code that is checked: a test without assertions covers lines too.

## Organising a test suite

A typical layout:

```text
shop/
  pyproject.toml
  src/shop/
    prices.py
  tests/
    conftest.py
    unit/
      test_prices.py
    integration/
      conftest.py
      test_rates_api.py
```

- **No `__init__.py` in `tests/`.** With `--import-mode=importlib`, the mode pytest recommends for new projects, pytest imports each test file under a unique name without touching `sys.path`, so `unit/` and `integration/` can both contain a `test_api.py`. The default `prepend` mode inserts each test file's directory into `sys.path`, which makes same-named files collide and lets tests import modules by accident. In `importlib` mode, test modules cannot import each other: put shared helpers in `conftest.py` fixtures or in a small helper package.
- **The `src/` layout** (Chapter 8) makes the tests import the installed package (uv installs the project in editable mode), so a packaging mistake fails the tests instead of being hidden by the working directory.
- **Unit and integration tests**: separate them by directory, by marker or both. Integration tests that need a database or a network service get the `integration` marker, and a quick local run uses `-m "not integration"`.
- **Doctests**: `--doctest-modules` also runs the `>>>` examples in docstrings, like the one in `format_price`. It keeps documentation honest; it does not replace tests.

```bash
uv run pytest -q --doctest-modules src
```

```text
.                                                     [100%]
1 passed in 0.54s
```

**In CI**, run `uv run --locked pytest`. `--locked` fails when `uv.lock` does not match `pyproject.toml` instead of quietly re-resolving, so CI tests exactly the versions you committed. Add `--cov-fail-under` if you enforce coverage and the `ci` Hypothesis profile if you have one. pytest exits with 0 when all tests pass, 1 when some failed, 2 when interrupted, 4 on a usage error and 5 when no tests were collected, which CI treats as a failure too.

## Worked example: testing a cart

The cart module computes totals with coupons and charges through a payment gateway that the caller passes in. `src/shop/cart.py`:

```python
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Protocol

from shop.prices import CENT

COUPONS = {"TENOFF": ("fixed", Decimal(10)),
           "SAVE20": ("percent", Decimal(20))}


class Gateway(Protocol):
    def charge(self, amount: Decimal, token: str) -> str: ...


@dataclass(frozen=True)
class Item:
    sku: str
    price: Decimal
    qty: int = 1


@dataclass
class Cart:
    items: list[Item] = field(default_factory=list)
    coupon: str | None = None

    def subtotal(self) -> Decimal:
        return sum((i.price * i.qty for i in self.items),
                   Decimal(0))

    def total(self) -> Decimal:
        sub = self.subtotal()
        if self.coupon is None:
            return sub
        kind, amount = COUPONS[self.coupon]
        if kind == "fixed":
            return sub - amount
        return (sub * (100 - amount) / 100).quantize(CENT)


def checkout(cart: Cart, gateway: Gateway,
             token: str) -> str:
    total = cart.total()
    if total == 0:
        return "free"
    return gateway.charge(total, token)
```

The tests use a factory fixture for carts, a parametrized table for the totals, an autospecced gateway and a Hypothesis property over generated carts. `tests/test_cart.py`:

```python
from decimal import Decimal
from unittest.mock import create_autospec

import pytest
from hypothesis import given
from hypothesis import strategies as st

from shop.cart import COUPONS, Cart, Gateway, Item, checkout


@pytest.fixture
def make_cart():
    def make(*prices, coupon=None):
        items = [Item("A1", Decimal(p)) for p in prices]
        return Cart(items, coupon)
    return make


@pytest.fixture
def gateway():
    gw = create_autospec(Gateway, instance=True)
    gw.charge.return_value = "ch_1"
    return gw


@pytest.mark.parametrize(
    ("prices", "coupon", "total"),
    [
        (["5.00", "7.50"], None, "12.50"),
        (["50.00"], "TENOFF", "40.00"),
        (["19.99"], "SAVE20", "15.99"),
    ],
    ids=["none", "fixed", "percent"],
)
def test_total(make_cart, prices, coupon, total):
    cart = make_cart(*prices, coupon=coupon)
    assert cart.total() == Decimal(total)


def test_checkout_charges_total(make_cart, gateway):
    cart = make_cart("20.00", coupon="SAVE20")
    assert checkout(cart, gateway, "tok") == "ch_1"
    gateway.charge.assert_called_once_with(
        Decimal("16.00"), "tok")


def test_free_cart_is_not_charged(make_cart, gateway):
    assert checkout(make_cart("0"), gateway, "tok") == "free"
    gateway.charge.assert_not_called()


item_strategy = st.builds(
    Item,
    sku=st.sampled_from(["A1", "B2"]),
    price=st.decimals(min_value=0, max_value=500, places=2),
    qty=st.integers(min_value=1, max_value=5),
)


@given(st.lists(item_strategy, max_size=5),
       st.sampled_from([None, *COUPONS]))
def test_total_in_range(items, coupon):
    cart = Cart(items, coupon)
    assert 0 <= cart.total() <= cart.subtotal()
```

```bash
uv run pytest -q --tb=short tests/test_cart.py
```

```text
.....F                                                [100%]
========================= FAILURES =========================
___________________ test_total_in_range ____________________
tests/test_cart.py:64: in test_total_in_range
    assert 0 <= cart.total() <= cart.subtotal()
E   AssertionError: assert 0 <= Decimal('-10')
E    +  where Decimal('-10') = total()
E    +    where total = Cart(items=[], coupon='TENOFF').total
E   Failing test case: test_total_in_range(
E       items=[],
E       coupon='TENOFF',
E   )
================= short test summary info ==================
FAILED tests/test_cart.py::test_total_in_range - Assertion...
1 failed, 5 passed in 0.26s
```

The output is shortened. Every example-based test passed, and the property found what they missed: a fixed coupon on a cart worth less than the coupon gives a negative total, which `checkout` would send to the gateway as a negative charge. Hypothesis shrank the cart to the simplest case, an empty one. The fix is one line in `total`:

```python
        if kind == "fixed":
            return max(sub - amount, Decimal(0))
```

```bash
uv run pytest -q tests/test_cart.py
```

```text
......                                                [100%]
6 passed in 0.22s
```

Each tool has a job here. The parametrized table documents the coupon rules in a form a reviewer can check. The autospecced gateway checks what crosses the boundary, the amount and the token, and fails if `Gateway.charge` changes its signature. The property explores the combinations nobody writes by hand. And nothing is patched: the gateway is an argument, so the test passes its own.

## Sharp edges

- **Patching the wrong name**: `from x import f` creates a second binding that patching `x.f` does not touch. Patch where the code under test looks the name up.
- **Mocks without a spec** accept any arguments and any misspelt method, so tests keep passing after the mocked code changes.
- **Wide-scoped mutable fixtures** leak state between tests: a test passes alone and fails in the full run, or the reverse.
- **A large `pytest.raises` block** passes when the wrong line raises.
- **Unregistered markers and stale `xfail`s** do nothing, silently, unless `strict = true` is set.
- **`assert` in application code** disappears under `python -O`.
- **Tests that use the network or the real clock** are slow and flaky: inject the client or the clock, or block the network with an autouse fixture.
- **A Hypothesis `filter` that rejects most values** fails the test with a health-check error; generate valid values directly.

## Mental model checklist

- A test is a function named `test*` in a file named `test_*.py`; it fails by raising.
- pytest rewrites `assert` in test modules and `conftest.py` to report the values involved.
- Fixtures are injected by parameter name, form a graph, and run their teardown after `yield` at the end of their scope.
- `conftest.py` provides fixtures to every test below it, without imports.
- `parametrize` turns one function into many tests with their own IDs; markers label tests for selection and change how they run.
- `patch` replaces a name in one module's namespace for a limited time, so it must target the namespace the code reads.
- Hypothesis generates inputs from strategies, checks a property and shrinks failures to a minimal example.
- Coverage shows what ran, not what was checked.

## Key takeaways

- Configure pytest in `[tool.pytest]` with `strict = true` and `--import-mode=importlib`, and use the `src/` layout.
- Write plain `assert`s; use `pytest.raises(..., match=...)` for exceptions and `pytest.approx` for floats.
- Build test setup from small fixtures, and use `tmp_path`, `monkeypatch`, `capsys` and `caplog` instead of hand-written setup and cleanup.
- Use `parametrize` for tables of cases, with readable IDs and `pytest.param` marks for exceptions.
- Prefer real objects, injected fakes and `httpx.MockTransport` to mocks; when you mock, use autospec and patch where the name is looked up.
- Add Hypothesis properties, especially invariants and round trips, to code with a large input space, and keep important cases as `@example`s.
- Measure branch coverage, set a floor in CI, and run CI with `uv run --locked pytest`.
- Test async code with pytest-asyncio or AnyIO's plugin, one per project.

## Review Questions

1. Which files, functions, classes and methods does pytest collect by default?
2. How can pytest show the values in a failing `assert x == y` when Python's `assert` alone cannot? Where does this not apply?
3. Why must application code not validate input with `assert`?
4. What does `match=` in `pytest.raises` match against, and what is the trap when the message contains `(` or `.`?
5. Find the bug:

    ```python
    def test_remove_rejects_too_many(inventory):
        with pytest.raises(ValueError):
            inventory.add("A1", int("one"))
            inventory.remove("A1", 2)
    ```

6. What do `-x`, `-k "cart and not slow"`, `--lf` and `--tb=short` do?
7. How do `[tool.pytest]` and `[tool.pytest.ini_options]` differ, and what happens if a `pyproject.toml` has both?
8. Which four options does `strict = true` enable in pytest 9.2, and what does each catch?
9. How does a test receive a fixture's value, and what happens if you rename the test's parameter?
10. When does the code after `yield` in a fixture run for `scope="function"` and for `scope="module"`? Does it run if the test fails?
11. A session-scoped fixture asks for `tmp_path`. What happens, and what should it use instead?
12. Why can wide-scoped fixtures make tests depend on their order?
13. What is `conftest.py`, and how do tests get its fixtures?
14. Write a factory fixture `make_user` that returns users (dicts) with the default name `"ann"` that a test can override.
15. What does `monkeypatch` undo after a test? How do you remove an environment variable that may not be set?
16. What is the difference between `capsys` and `caplog`?
17. How many tests do two stacked `parametrize` decorators with 3 and 4 cases produce, and how do you give the cases readable IDs?
18. What is the difference between `skip`, `skipif` and `xfail`? What does strict xfail do with a test that passes?
19. What happens to `@pytest.mark.slwo` with `strict_markers` on, and with it off?
20. What does `Mock(side_effect=[1, 2, KeyError("x")])` do on its third call? And `Mock(side_effect=lambda x: x + 1)(1)`?
21. `shop/report.py` does `from shop.db import load_orders`. Which target should `patch` use in a test of `shop.report`, and why? What changes if it does `import shop.db` instead?
22. What does this print?

    ```python
    m = Mock(return_value=3)
    m(1)
    m(2, x=5)
    print(m.call_count, m.call_args)
    ```

23. What does `autospec=True` catch that a plain `Mock` does not?
24. Give two reasons to prefer `httpx.MockTransport` or an injected fake to patching `httpx.get`.
25. Why does an `async def` test need a plugin, and what does `asyncio_mode = "auto"` change?
26. The code under test uses a `TaskGroup` and one task raises `ValueError`. Why does `pytest.raises(ValueError)` not catch it, and what do you use instead?
27. What does Hypothesis do after it finds a failing example, and how do you keep that example as a permanent test case?
28. Write a round-trip property for `json.dumps` and `json.loads` over dictionaries with string keys and integer values.
29. What does branch coverage measure that line coverage does not?
30. What does `--import-mode=importlib` change, and what does `uv run --locked pytest` guarantee in CI?
