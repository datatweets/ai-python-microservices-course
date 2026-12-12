# Pre-work 4: Classes and types

> **In this lesson** you'll write classes, dataclasses and enums, add type hints, and see how modules and packages replace namespaces and assemblies.
> **Time:** 10 min read + 5 min try-it · **You need:** Pre-work 3 done

## Why this matters

The Field Diagnosis Assistant passes typed objects around: an `Equipment` record, a `Severity` enum, an ACL client behind an interface. In Day 1, Pydantic models read your type hints to validate JSON. So the hints you learn here become real checks there.

## The idea

### Classes and `self`

A **class** groups data and the functions that work on it, as in C#. A function inside a class is a **method**. Its first parameter, by convention named **`self`**, is the object the method was called on. It's C#'s `this`, but you write it out.

`__init__` is the constructor. Fields aren't declared up front. They appear when you assign `self.name = …`. Names that start and end with double underscores, like `__init__` and `__repr__`, are **dunder methods**. Python calls them for you. `__repr__` is like overriding `ToString()` for debugging.

> **Coming from C#:** There's no `public` or `private`. A leading underscore (`_cache`) means "internal, please don't touch". It's a convention, not a rule the language enforces.

## See it

```python
class WorkOrder:
    """A work order registered with the ACL."""

    def __init__(self, work_order_id: str, site_id: str) -> None:
        self.work_order_id = work_order_id   # fields appear when you assign them
        self.site_id = site_id
        self.status = "open"

    def close(self) -> None:
        """Mark the work order as closed."""
        self.status = "closed"

    def __repr__(self) -> str:
        return f"WorkOrder({self.work_order_id!r}, status={self.status!r})"


order = WorkOrder("WO-000123", "SITE-0042")   # no `new` keyword
order.close()
print(order)
```

```text
WorkOrder('WO-000123', status='closed')
```

### `@dataclass` is a record

Writing `__init__`, `__repr__` and `__eq__` by hand gets old fast. The **`@dataclass`** decorator writes them for you from the type-hinted fields. A **decorator** is a line starting with `@` that wraps the function or class below it. Think of a C# attribute that can also change behavior.

```python
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Equipment:
    """One piece of equipment in the rack."""

    model: str
    serial_number: str
    firmware_version: str = "1.0.0"


a = Equipment("SLR5500", "524TQK0042", "R02.07.00")
b = Equipment(model="SLR5500", serial_number="524TQK0042", firmware_version="R02.07.00")
print(a)
print(a == b, a is b)
print(replace(a, firmware_version="R02.08.00"))   # like `a with { ... }`
```

```text
Equipment(model='SLR5500', serial_number='524TQK0042', firmware_version='R02.07.00')
True False
Equipment(model='SLR5500', serial_number='524TQK0042', firmware_version='R02.08.00')
```

`frozen=True` makes it immutable. Setting `a.model = "SLR8000"` raises `FrozenInstanceError: cannot assign to field 'model'`.

> **Coming from C#:** `@dataclass(frozen=True)` is close to `public record Equipment(string Model, string SerialNumber, string FirmwareVersion = "1.0.0")`. You get value equality, a readable string form and a copy-with-changes helper.
> **Where it breaks:** "Frozen" is shallow, like `init`-only properties. A `list` field can still be changed in place. Also, a dataclass doesn't validate. `Equipment(model=42, …)` works. Pydantic models (Day 1) do validate.

### `Enum`

An **enum** is a fixed set of named values. `StrEnum` members are also strings, so they compare equal to plain text and turn into JSON easily.

```python
from enum import StrEnum


class Severity(StrEnum):
    """How bad the problem looks to the technician."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


print(Severity("high") is Severity.HIGH)     # look up a member by value
print(Severity.HIGH == "high")              # a StrEnum is also a str
print([s.value for s in Severity])
print(Severity.CRITICAL.name, f"{Severity.LOW}")
```

```text
True
True
['low', 'medium', 'high', 'critical']
CRITICAL low
```

`Severity("urgent")` raises `ValueError: 'urgent' is not a valid Severity`.

> **Coming from C#:** Like a C# `enum`, but each member wraps a value of your choice, here a string.
> **Where it breaks:** Members of a `StrEnum` sort and compare as strings. `max()` over severities gives `"medium"`, because it's last alphabetically. Rank them with a dict instead.

### Type hints you'll see every day

| Hint | Means | C# |
| --- | --- | --- |
| `list[str]` | a list of strings | `List<string>` |
| `dict[str, int]` | a dict from string to int | `Dictionary<string, int>` |
| `tuple[int, int, int]` | exactly three ints | `(int, int, int)` |
| `str \| None` | a string or `None` | `string?` |
| `Literal["fake", "http"]` | only these exact values | (no direct match; a tiny enum) |
| `Callable[[str], bool]` | a function taking `str`, returning `bool` | `Func<string, bool>` |
| `Any` | anything; turns checking off | `dynamic` |

```python
from typing import Literal

AclMode = Literal["fake", "http"]           # a type alias: only these two strings


def describe_acl(mode: AclMode, base_url: str | None = None) -> str:
    """Say where work orders will go."""
    if mode == "fake":
        return "in-memory fake ACL"
    return f"HTTP ACL at {base_url or 'http://localhost:8080'}"


print(describe_acl("fake"), "|", describe_acl("http"))
print(describe_acl("carrier-pigeon"))      # runs anyway; mypy or your editor flags it
```

```text
in-memory fake ACL | HTTP ACL at http://localhost:8080
HTTP ACL at http://localhost:8080
```

The last line shows it again: hints don't stop bad calls at run time. A type checker such as **mypy** reads them before you run, and Pydantic enforces them on incoming data.

### `Protocol` is an interface you don't have to implement

A **`Protocol`** describes the methods a type must have. Any class with matching methods fits, even if it never mentions the protocol. This is **structural typing**, sometimes called duck typing: "if it has `register`, it's a sink".

```python
from typing import Protocol


class WorkOrderSink(Protocol):
    """Anything that can register a work order."""

    def register(self, site_id: str) -> str: ...


class FakeAcl:                       # note: no base class, no "implements"
    def register(self, site_id: str) -> str:
        return f"WO-000001 for {site_id}"


def open_work_order(sink: WorkOrderSink, site_id: str) -> str:
    return sink.register(site_id)


print(open_work_order(FakeAcl(), "SITE-0042"))
```

```text
WO-000001 for SITE-0042
```

The `...` (an **ellipsis**) is a placeholder body, like an interface member with no code.

> **Coming from C#:** Use a `Protocol` where you'd use an `IAclClient` interface. In Day 1, `AclClient` and `FakeAclClient` both fit one, and tests swap them freely.
> **Where it breaks:** Nothing checks the match at run time. Only the type checker does. A class missing a method fails when the call happens.

### Modules, packages and imports

A **module** is one `.py` file. A **package** is a folder of modules, usually with an `__init__.py` file. The import path follows the folder path: `app/models/inspection.py` is `app.models.inspection`.

```text
app/
  __init__.py          marks app/ as a package (can be empty)
  models/
    __init__.py        runs the first time anything in app.models is imported
    inspection.py      module app.models.inspection
  services/
    __init__.py
    triage.py          module app.services.triage
```

```python
# These run inside the course project, where the app/ package exists.
from app.models.inspection import InspectionRequest   # one name from a module
from app.services import triage                       # the module itself: triage.compute_priority(...)
import app.services.triage as t                      # an alias, like `using T = ...;`
```

> **Coming from C#:** A package is like a namespace, and `from … import …` is like `using`.
> **Where it breaks:** Python ties the name to the file path. You can't spread one namespace over several folders the way C# can. There are no assemblies either: Python imports source files directly. And an import *runs* the module's top-level code once, the first time it's imported.

## Try it

1. Make a frozen dataclass `Technician` with `technician_id: str` and `active: bool = True`. Create `Technician("TECH-0007")`, print it, and try to change `active`.
2. Add a method `label(self) -> str` to `Equipment` that returns `"SLR5500 (524TQK0042)"`. Call it on `a`, then on `replace(a, serial_number="731HXM0817")`.
3. Paste this into a terminal to build a tiny package and import from it:

   ```bash
   mkdir -p fieldkit/models && touch fieldkit/__init__.py
   echo 'print("loading fieldkit.models")' > fieldkit/models/__init__.py
   printf 'def site_id(n: int) -> str:\n    return f"SITE-{n:04d}"\n' > fieldkit/models/site.py
   python -c "from fieldkit.models.site import site_id; print(site_id(42))"
   ```

   You'll see `loading fieldkit.models` and then `SITE-0042`. The `__init__.py` code ran once, during the import.

## Watch out

- **You forgot `self`.** Writing `def close():` inside a class gives `TypeError: … takes 0 positional arguments but 1 was given`. The first parameter of a method is always `self`.
- **A mutable default in a dataclass.** `symptoms: list[str] = []` is an error. Use `symptoms: list[str] = field(default_factory=list)`.
- **`ModuleNotFoundError` for your own code.** Run from the project root (`uv run pytest`, `uv run python -m app…`), so the top package folder is on the import path.
- **Circular imports.** If two modules import each other at the top, one sees the other half-loaded. Move the shared piece into a third module.

## Recap

- `self` is `this`, written out. `__init__` is the constructor, and fields appear on assignment.
- `@dataclass(frozen=True)` is a record. It doesn't validate; Pydantic does.
- `StrEnum` gives named string values. Don't rely on their alphabetical order.
- Type hints such as `list[str]`, `X | None` and `Literal[...]` are checked by tools and Pydantic, not by Python itself.
- `Protocol` is a structural interface. Modules are files, packages are folders, and imports run code once.

**Next:** [Pre-work 5: Errors and resources](05-errors-and-resources.md)
