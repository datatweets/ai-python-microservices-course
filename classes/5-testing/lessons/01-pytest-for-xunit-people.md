# Lesson 5.1: pytest for xUnit people: fixtures, scopes, parametrize, markers

> **In this lesson** you'll map what you know from xUnit and NUnit onto pytest: fixtures and their scopes, `parametrize`, markers, `conftest.py`, and the built-in `tmp_path` and `monkeypatch`.
> **Time:** 10 min read + 5 min try-it · **You need:** the Day 5 starter set up (`make setup`), and the [pytest cheat sheet](../../../reference/pytest-vs-xunit.md) open in a tab

## Why this matters

The Field Diagnosis Assistant already has about 250 tests from Days 1–4. Some need nothing, some need Docker, and some replay recorded Gemini answers. Before the C# team builds on our API, those tests must be easy to read, quick to select, and honest about what they need. pytest does all of that with a few ideas you already know from xUnit under different names.

## The idea

### A test is a function, and `assert` is the assertion library

A **test** is any function whose name starts with `test_`, in a file whose name starts with `test_`. There is no `[Fact]` and no test class. You check things with plain `assert`. pytest rewrites the statement, so a failure shows both sides:

```text
E   AssertionError: SYNC_LOSS is not a Northwind alarm code
E   assert 'SYNC_LOSS' in ['FAN_FAIL', 'REF_LOSS', 'VSWR_HIGH']
```

The text after the comma (`assert x, "message"`) is the message. Our tests always write one that says what went wrong.

### Fixtures: dependencies a test asks for by name

A **fixture** is a function marked `@pytest.fixture` that prepares something a test needs. The test asks for it by naming it as a parameter, and pytest calls the fixture and passes the result. It's like constructor injection, but per test function.

A fixture that `yield`s gets cleanup for free. The code after `yield` runs when the fixture goes out of scope, even if the test failed. That's `IDisposable.Dispose()`.

```python
@pytest.fixture
def fake_acl() -> FakeAclClient:
    return FakeAclClient()          # a fresh fake for every test

@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client           # the test runs here; then the with-block closes
```

Fixtures can ask for other fixtures. `client` needs `app`, `app` needs `settings` and `fake_acl`, and pytest builds the chain for you.

### Scope: how long a fixture lives

The **scope** of a fixture says how often pytest creates it:

| `scope=` | Created | xUnit / NUnit equivalent | Our example |
| --- | --- | --- | --- |
| `"function"` (default) | once per test | the test class constructor (a new instance per test) | `fake_acl`, `knowledge_db` |
| `"module"` | once per test file | `IClassFixture<T>` (in pytest, a file plays the role of the test class) | `golden` in Lab 5.3 |
| `"session"` | once per whole test run | `ICollectionFixture<T>`, or an assembly fixture | `pgvector_container`, `redis_container` |

pytest also has `"class"` scope, for tests grouped in a class. We don't group tests in classes, so we don't use it.

The rule: **expensive and read-only things get a wide scope; anything a test changes gets function scope.** A Postgres container takes seconds to start, so we start one per session. Each test then gets a clean table from a function-scoped fixture. Lab 5.2 builds exactly that pair.

A **factory fixture** returns a function instead of an object, so each test can build what it needs. Lab 5.1's `api_client(acl=..., **setting_changes)` is one: like a `WebApplicationFactory` you can configure per test.

### `conftest.py`: fixtures without imports

Fixtures in `tests/conftest.py` are available to every test in `tests/`, with no import. It plays the role of a shared base class or a collection definition. Ours holds the shared fixtures (`settings`, `fake_acl`, `app`, `client`, `api_client`), the container fixtures, the `--update-snapshot` option and the TODO reporter. It also imports your Lab 5.2 fixtures from `tests/containers.py`, which makes them visible everywhere too.

### `parametrize`: one test, many rows

`@pytest.mark.parametrize` runs one test once per row of data. It's `[Theory]` with `[InlineData]` rows (NUnit: `[TestCase]`):

```python
@pytest.mark.parametrize(("severity", "symptoms", "expected"), [
    pytest.param("high", ["Fan alarm"], "P2", id="high-is-p2"),
    pytest.param("medium", ["Smoke from the PA module"], "P2", id="smoke-moves-up"),
])
def test_compute_priority_table(severity: str, symptoms: list[str], expected: str) -> None:
```

Each row becomes its own test, named with its `id`: `test_compute_priority_table[smoke-moves-up]`. One red row doesn't hide the others, and `-k smoke` runs just that row.

### Markers: labels you select with `-m`

A **marker** is a label on a test or a whole file. `pytestmark = pytest.mark.lab5_1` at the top of a file labels every test in it. `@pytest.mark.db` labels one test. `-m` picks tests by a Boolean expression over markers:

| Marker | Means | Run it with |
| --- | --- | --- |
| `lab5_1` … `lab5_4` | belongs to that lab | `make lab N=1` = `uv run pytest -m lab5_1` |
| `db` | needs Docker (a Testcontainers pgvector) | `uv run pytest -m db` |
| `redis` | needs Docker (a Testcontainers Redis 8) | `uv run pytest -m redis` |
| `eval` | the golden-set eval gate (Docker too) | `uv run pytest -m eval` |
| `integration` | needs the mock C# ACL (`make acl-up`) | `uv run pytest -m integration` |
| `webrtc` | the optional Lab 4.4 packages | `make webrtc-check` |

So `-m "not db and not redis and not eval"` means "everything that needs no Docker". That's exactly the CI unit job in Lab 5.4. Markers are registered in `pyproject.toml`, so a typo in a marker name gets a warning instead of being silently ignored. `-k` is the other selector: it matches parts of test names and ids (`-k "seeded or filters"`).

### Two built-in fixtures you'll want

- **`tmp_path`**: a fresh, empty folder (a `pathlib.Path`) for each test, deleted later by pytest. There's no need for `Path.GetTempPath()` plus cleanup code.
- **`monkeypatch`**: changes something for one test and puts it back afterwards: `monkeypatch.setenv("FIELDASSIST_ACL_MODE", "http")`, `monkeypatch.setattr(module, "name", fake)`. It's like setting an environment variable in a test, with the reset done for you.

> **Coming from C#:** `[Fact]` becomes a `test_` function. `[Theory]` + `[InlineData]` becomes `@pytest.mark.parametrize`. Constructor setup becomes a function-scoped fixture, `IClassFixture<T>` a module fixture, and `ICollectionFixture<T>` a session fixture. `[Trait("Category", "Db")]` with `--filter` becomes a marker with `-m`.
> **Where it breaks:** There is no test class to hold state. Fixtures are injected per test function, by parameter **name**: rename the parameter and you get a different fixture, or an error. Scope is decided by the fixture, not by the test that uses it. And pytest's order is the file order, so a test that only passes after another test is a hidden bug (Lesson 5.5).

## See it

Save this as `tests/test_scratch.py` in `start/` (delete it afterwards):

```python
import pytest


@pytest.fixture(scope="module")
def codes():
    print("\nopen the code list")  # runs once for the whole file
    yield ["FAN_FAIL", "REF_LOSS", "VSWR_HIGH"]
    print("\nclose the code list")  # teardown: after the last test


@pytest.mark.parametrize("code", ["FAN_FAIL", "VSWR_HIGH", "SYNC_LOSS"])
def test_alarm_code_is_known(codes: list[str], code: str) -> None:
    assert code in codes, f"{code} is not a Northwind alarm code"
```

```bash
uv run pytest tests/test_scratch.py -v -s
```

```text
tests/test_scratch.py::test_alarm_code_is_known[FAN_FAIL]
open the code list
PASSED
tests/test_scratch.py::test_alarm_code_is_known[VSWR_HIGH] PASSED
tests/test_scratch.py::test_alarm_code_is_known[SYNC_LOSS] FAILED
close the code list
...
E   AssertionError: SYNC_LOSS is not a Northwind alarm code
E   assert 'SYNC_LOSS' in ['FAN_FAIL', 'REF_LOSS', 'VSWR_HIGH']
========================= 1 failed, 2 passed in 0.10s ==========================
```

Three rows, three tests. The module-scoped fixture opened once and closed after the last test. `-s` shows `print()` output, which pytest normally captures.

## Try it

1. Change `scope="module"` to the default (delete the argument) and run again. How many times does "open the code list" print now? (Three: once per test.)
2. Run `uv run pytest tests/test_scratch.py -k "VSWR"`. Which rows run? (Only `VSWR_HIGH`: `-k` matches the id in brackets.)
3. In `start/`, run `uv run pytest -m "lab5_1" --collect-only -q` to list the Lab 5.1 tests without running them. The starter's priority table has one placeholder row; you'll add the real ones in Lab 5.1.

## Watch out

- **A fixture parameter with a typo.** `def test_x(fake_acI)` fails with `fixture 'fake_acI' not found` and a list of the available ones. Copy the name from `conftest.py`.
- **A wide scope on something tests change.** A session-scoped list that one test appends to leaks into every later test. Keep the scope wide and the state per test (Lab 5.2's `knowledge_db` pattern).
- **A `parametrize` row with the wrong number of values.** It's a collection error, and it stops the **whole** run (`Interrupted: 1 error during collection`), not just that test. Fix the row first.
- **`return` instead of `yield` in a fixture that needs cleanup.** Nothing after a `return` runs. Use `yield`, and put the cleanup after it.

## Recap

- A test is a `test_` function with plain `assert`; the message after the comma explains a failure.
- Fixtures are injected by parameter name; `yield` gives teardown; `scope` sets the lifetime (function → session).
- `parametrize` is `[Theory]`: one test per row, each with its own id.
- Markers label tests; `-m` selects by expression, `-k` by name.
- `conftest.py` shares fixtures without imports; `tmp_path` and `monkeypatch` clean up after themselves.

**Next:** [Lesson 5.2: Testing FastAPI](02-testing-fastapi.md)
