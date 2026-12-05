# Pre-work self-check

> **Time:** 10–15 min · Answer each question in your head or on paper first, then open the answer.
> You can run any snippet to check yourself: `python snippet.py`.

## 1. Restoring packages

You cloned a Python project that has `pyproject.toml` and `uv.lock`. Which `uv` command is the equivalent of `dotnet restore`? And why isn't `.venv/` in Git?

<details><summary>Answer</summary>

`uv sync`. It creates `.venv/` and installs exactly the versions in `uv.lock`. `.venv/` is machine-specific and can always be rebuilt, like `bin/` and `obj/`, so you don't commit it. (Lesson 01)
</details>

## 2. Truthiness

What does this print?

```python
def retries_label(retries: int | None = None) -> str:
    if not retries:
        return "default"
    return f"{retries} retries"

print(retries_label(0), retries_label(3))
```

<details><summary>Answer</summary>

`default 3 retries`. `0` is falsy, so `not 0` is `True`, and zero retries is treated like "no value". If zero is a real setting, write `if retries is None:`. (Lesson 02)
</details>

## 3. Default arguments

Why is `def add_symptom(symptom, symptoms=[]):` a bug? How do you fix it?

<details><summary>Answer</summary>

The default list is created once, when the function is defined. Every call that uses the default shares that one list, so it keeps growing. Fix: `symptoms: list[str] | None = None`, then `if symptoms is None: symptoms = []` inside the function. (Lesson 02)
</details>

## 4. LINQ to Python

Rewrite this C# as one line of Python, where `inspections` is a list of dicts with `"site"` and `"severity"` keys:

```csharp
var sites = inspections.Where(i => i.Severity == "high").Select(i => i.Site).Distinct().OrderBy(s => s).ToList();
```

<details><summary>Answer</summary>

```python
sites = sorted({i["site"] for i in inspections if i["severity"] == "high"})
```

The set comprehension `{…}` removes duplicates (`Distinct`). `sorted()` orders the items and returns a list (`OrderBy` plus `ToList`). (Lesson 03)
</details>

## 5. Sorting versions

What do these two lines print, and why is it a problem for firmware versions?

```python
versions = ["4.2.1", "4.10.0", "4.9.3"]
print(sorted(versions), max(versions))
```

<details><summary>Answer</summary>

`['4.10.0', '4.2.1', '4.9.3'] 4.9.3`. Strings compare character by character, so `"4.1…"` sorts before `"4.2…"`. Sort by a tuple of ints instead: `sorted(versions, key=lambda v: tuple(int(p) for p in v.split(".")))`. Also, `versions.sort()` sorts in place and returns `None`. (Lesson 03)
</details>

## 6. Dataclass or validation?

Given `@dataclass class Equipment: model: str`, what happens when you run `Equipment(model=42)`?

<details><summary>Answer</summary>

It works, and `model` holds the int `42`. Type hints aren't enforced at run time, and a dataclass doesn't validate. Tools like mypy flag it before you run. In Class 1, Pydantic models check types when data arrives. (Lesson 04)
</details>

## 7. Protocols

`AclClientLike` is a `Protocol` with an `async def create_work_order(...)` method. Does `FakeAclClient` have to inherit from it, as a C# class implements an interface?

<details><summary>Answer</summary>

No. A `Protocol` uses structural typing. Any class with a matching method fits, with no base class needed. Only the type checker verifies the match, not Python at run time. (Lesson 04)
</details>

## 8. `try` / `else`

What does this print?

```python
for raw in ["7", "seven"]:
    try:
        n = int(raw)
    except ValueError:
        print("bad", raw)
    else:
        print("ok", n)
    finally:
        print("done")
```

<details><summary>Answer</summary>

```text
ok 7
done
bad seven
done
```

`else` runs only when the `try` block raised nothing. `finally` runs every time. (Lesson 05)
</details>

## 9. Async

In a FastAPI handler, a teammate writes `time.sleep(2)` inside an `async def`. Why is that worse than `Thread.Sleep(2000)` in an ASP.NET Core action? What should they write?

<details><summary>Answer</summary>

Python runs all coroutines on one event-loop thread. A blocking call stops that thread, so *every* request waits 2 seconds. ASP.NET Core would only tie up one thread-pool thread. Write `await asyncio.sleep(2)`. For blocking code you can't change, use `await asyncio.to_thread(func, ...)`. (Lesson 05, and Class 1 goes deeper)
</details>

## 10. pytest

Translate this xUnit test to pytest. Then give the command to run only that test from `tests/test_ids.py`.

```csharp
[Theory]
[InlineData(1, "WO-000001")]
[InlineData(123, "WO-000123")]
public void FormatsIds(int n, string expected) =>
    Assert.Equal(expected, WorkOrders.FormatId(n));
```

<details><summary>Answer</summary>

```python
import pytest

from work_orders import format_work_order_id


@pytest.mark.parametrize(("n", "expected"), [(1, "WO-000001"), (123, "WO-000123")])
def test_formats_ids(n, expected):
    assert format_work_order_id(n) == expected
```

Run it with `pytest tests/test_ids.py::test_formats_ids` (or `uv run pytest …`). `pytest -k formats_ids` also works. (Lesson 06)
</details>

## How did you do?

- **7 or more right:** you're ready. Skim the [reference sheets](../reference/) once more before class.
- **Fewer than 7:** re-read the lessons behind the questions you missed:
  - Question 1: [01 Running Python](01-running-python.md)
  - Questions 2–3: [02 Syntax tour](02-syntax-tour.md)
  - Questions 4–5: [03 Collections](03-collections.md)
  - Questions 6–7: [04 Classes and types](04-classes-and-types.md)
  - Questions 8–9: [05 Errors and resources](05-errors-and-resources.md)
  - Question 10: [06 A taste of testing](06-testing-taste.md)

  If you missed several, start with **02 and 03**, because the other lessons build on them. Then redo exercises 5–9 in [`exercises.py`](exercises.py).
