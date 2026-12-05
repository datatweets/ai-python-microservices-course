# Pre-work 6: A taste of testing

> **In this lesson** you'll write and run pytest tests, and map them to the xUnit habits you already have.
> **Time:** 10 min read + 5 min try-it · **You need:** Pre-work 5 done, `uv` (pytest is downloaded for you)

## Why this matters

Every lab in this course checks your work with tests. `make lab N=3` runs the Lab 1.3 tests in Class 1, and `make check` runs them all. When one fails, you'll read pytest's output to see what to fix. Class 5 goes deep on testing; today you only need the basics.

## The idea

**pytest** is Python's most used test runner. A test is a plain function whose name starts with `test_`, in a file whose name starts with `test_`. You check results with Python's own `assert` statement. When an `assert` fails, pytest shows the values on both sides.

| xUnit (C#) | pytest |
| --- | --- |
| `public class WorkOrderTests` | a file `test_work_orders.py` (a class is optional) |
| `[Fact] public void PadsToSixDigits()` | `def test_pads_to_six_digits():` |
| `Assert.Equal(expected, actual)` | `assert actual == expected` |
| `Assert.True(x)` / `Assert.Null(x)` | `assert x` / `assert x is None` |
| `Assert.Throws<ArgumentException>(() => …)` | `with pytest.raises(ValueError):` |
| `[Theory]` + `[InlineData(1, "WO-000001")]` | `@pytest.mark.parametrize(("number", "expected"), [(1, "WO-000001")])` |
| constructor / `IClassFixture<T>` | a **fixture**: a function marked `@pytest.fixture` |
| `[Trait("Category", "Lab1_3")]` | a **marker**: `pytestmark = pytest.mark.lab1_3` |
| `dotnet test` | `pytest` (or `uv run pytest`) |
| `dotnet test --filter Name~Pads` | `pytest -k pads` |

> **Coming from C#:** A test function is like a `[Fact]`, with no class and no attribute needed. pytest finds it by its name.
> **Where it breaks:** pytest doesn't build a new class instance per test the way xUnit does. Shared setup goes into fixtures. A test asks for a fixture by naming it as a parameter, like constructor injection.

## See it

Make an empty folder with two files. First, the code under test, `work_orders.py`:

```python
"""Helpers for work-order IDs."""


def format_work_order_id(number: int) -> str:
    """Format 123 as 'WO-000123'."""
    if number <= 0:
        raise ValueError(f"number must be positive, got {number}")
    return f"WO-{number:06d}"
```

Then the tests, `test_work_orders.py`:

```python
import pytest

from work_orders import format_work_order_id


def test_pads_to_six_digits():
    assert format_work_order_id(123) == "WO-000123"


@pytest.mark.parametrize(
    ("number", "expected"),
    [(1, "WO-000001"), (999_999, "WO-999999")],
)
def test_edges(number, expected):
    assert format_work_order_id(number) == expected


def test_rejects_zero():
    with pytest.raises(ValueError, match="must be positive"):
        format_work_order_id(0)
```

Run them from that folder. (In the course projects, `uv run pytest` or `make check` does this for you.)

```bash
uv run --no-project --python 3.12 --with pytest pytest -q
```

```text
....                                                                     [100%]
4 passed in 0.01s
```

Four dots, because the parametrized test counts as two. Add `-v` to see each name, such as `test_edges[1-WO-000001] PASSED`.

### Running one test

```bash
pytest -q test_work_orders.py::test_pads_to_six_digits    # one test by its node ID
pytest -q -k edges                                        # names that contain "edges"
pytest -q -x                                              # stop at the first failure
```

The `file::function` form is a **node ID**: the address pytest gives each test. The `-k edges` run prints `2 passed, 2 deselected`. (Put `uv run --no-project --python 3.12 --with pytest` in front of each command when you're not in a course project.)

### Reading a failure

Change `06d` to `05d` in `work_orders.py` and run the single test again:

```text
    def test_pads_to_six_digits():
>       assert format_work_order_id(123) == "WO-000123"
E       AssertionError: assert 'WO-00123' == 'WO-000123'
E
E         - WO-000123
E         ?      -
E         + WO-00123

test_work_orders.py:7: AssertionError
```

The `>` marks the failing line. The `E` lines show the actual value on the left and the expected value on the right, plus a diff. You get that from a plain `assert`, with no special assert methods. Change `05d` back afterward.

### A fixture, briefly

```python
@pytest.fixture
def sample_symptoms() -> list[str]:
    """A fresh list for each test that asks for it."""
    return ["PA fan alarm", "Tx power low"]


def test_has_two_symptoms(sample_symptoms):     # pytest passes the fixture in by name
    assert len(sample_symptoms) == 2
```

In Class 1, fixtures in `tests/conftest.py` give each test a FastAPI test client and a fake ACL. **`conftest.py`** is a special file whose fixtures every test in its folder can use.

## Try it

1. Add a test `test_rejects_negative` that checks `format_work_order_id(-5)` raises `ValueError`. Run only that test with its node ID.
2. Add the fixture example above to `test_work_orders.py` and run `pytest -v`. You should see 6 tests pass.
3. Make a test fail on purpose and read the `E` lines. Then make it pass again.

## Watch out

- **pytest finds no tests (`no tests ran`).** Name the file `test_*.py` and the function `test_*`.
- **`ModuleNotFoundError: No module named 'work_orders'`.** Run pytest from the folder that holds the code. Course projects set this up in `pyproject.toml`.
- **`assert (x, "message")` always passes.** A tuple is truthy. Write `assert x, "message"` with no brackets.
- **You compared floats with `==`.** Use `assert value == pytest.approx(40.8)`.

## Recap

- A pytest test is a `test_*` function in a `test_*.py` file; `assert` replaces `Assert.Equal`.
- `pytest.raises` replaces `Assert.Throws`, and `parametrize` replaces `[Theory]`.
- Run one test with `pytest path::name` or `-k`. Read failures from the `>` and `E` lines.
- Fixtures replace constructor setup. Tests ask for them by parameter name.

**Next:** [Exercises](exercises.py), then the [self-check](self-check.md)
