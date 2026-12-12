# Lesson 1.2: Python essentials for C# developers

> **In this lesson** you'll review the six Python tools that Lab 1.1 uses: `split` and tuples, comprehensions, `Counter`, frozen dataclasses with `@property`, files with `raise … from`, and sorting with a key.
> **Time:** 15 min read + 10 min try-it · **You need:** the [pre-work](../../../prework/README.md), and Lesson 1.1

## Why this matters

Technicians type on phones in the rain. Firmware versions arrive as text, symptom lists have stray spaces and repeats, and site config files go missing. Every part of the Field Diagnosis Assistant cleans or checks data like this. These six tools do most of that work, and each one has a C# twin you already know.

## The idea

| Task | C# | Python |
| --- | --- | --- |
| Split text, take the parts | `var parts = s.Split('.');` | `parts = s.split(".")`, then `a, b, c = parts` |
| Transform and filter a list | `xs.Where(…).Select(…).ToList()` | `[f(x) for x in xs if ok(x)]` |
| Unique items, first-seen order | `xs.Distinct()` | `list(dict.fromkeys(xs))` |
| Count values | `GroupBy(x => x).ToDictionary(g => g.Key, g => g.Count())` | `Counter(xs)`, then `dict(...)` |
| Immutable record with a computed property | `record` with a `get`-only property | `@dataclass(frozen=True)` with `@property` |
| Wrap a low-level error | `throw new X("…", inner)` | `raise X("…") from exc` |
| Read a JSON file | `JsonSerializer.Deserialize(File.ReadAllText(p))` | `json.loads(path.read_text(encoding="utf-8"))` |
| Sort by count, then name | `OrderByDescending(c).ThenBy(n)` | `sorted(items, key=lambda p: (-p[1], p[0]))` |
| Take the first n | `Take(n)` | `[:n]` |

**`@property`** turns a method into something you read like a field: `reading.is_low`, with no brackets. **`Counter`** (from `collections`) is a dict that counts things for you. **`pathlib.Path`** is Python's file-path type, like `FileInfo` with the `File` helpers built in.

> **Coming from C#:** `@property` is a get-only property, and `Counter` is a `Dictionary<T, int>` that fills itself.
> **Where it breaks:** `Counter` is a subclass of `dict`, but it isn't a plain `dict`. A test that checks `type(result) is dict` fails until you wrap it: `dict(Counter(...))`.

## See it

A frozen dataclass with a computed property:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Reading:
    """One transmit-power reading from a radio."""

    site_id: str
    tx_power_dbm: float

    @property
    def is_low(self) -> bool:        # read like a field: reading.is_low
        return self.tx_power_dbm < 40.0


r = Reading("SITE-0042", 38.5)
print(r, r.is_low)
```

```text
Reading(site_id='SITE-0042', tx_power_dbm=38.5) True
```

Counting and de-duplicating:

```python
from collections import Counter

alarms = ["FAN_FAIL", "VSWR_HIGH", "FAN_FAIL", "REF_LOSS", "FAN_FAIL"]
counts = Counter(alarms)                 # like GroupBy + Count, in one call
print(counts)
print(counts.most_common(1), dict(counts))
print(list(dict.fromkeys(alarms)))       # unique, in first-seen order
```

```text
Counter({'FAN_FAIL': 3, 'VSWR_HIGH': 1, 'REF_LOSS': 1})
[('FAN_FAIL', 3)] {'FAN_FAIL': 3, 'VSWR_HIGH': 1, 'REF_LOSS': 1}
['FAN_FAIL', 'VSWR_HIGH', 'REF_LOSS']
```

Reading a file and wrapping the error, so the caller gets a meaningful exception with the original kept as its cause:

```python
import json
from pathlib import Path


class TechnicianFileError(Exception):
    """The technician roster can't be read."""


def load_roster(path: Path) -> list[str]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise TechnicianFileError(f"No roster at {path}") from exc


try:
    load_roster(Path("missing.json"))
except TechnicianFileError as exc:
    print(exc, "| cause:", type(exc.__cause__).__name__)
```

```text
No roster at missing.json | cause: FileNotFoundError
```

A broken JSON file raises `json.JSONDecodeError` instead. Catch both with `except (FileNotFoundError, json.JSONDecodeError) as exc:`.

Unpacking a split fails loudly when the shape is wrong, which is often what you want:

```python
site = "SITE-0042"
prefix, code = site.split("-")              # unpack a two-part split
print(prefix, code, len(code))
try:
    prefix, code = "SITE0042".split("-")    # only one part
except ValueError as exc:
    print("ValueError:", exc)
```

```text
SITE 0042 4
ValueError: not enough values to unpack (expected 2, got 1)
```

## Try it

In the REPL (`uv run python` in `start/`):

1. Build `Counter(["high", "low", "high"])` and turn it into a plain dict. Check `type(...) is dict`.
2. Sort `{"fan": 3, "psu": 5, "antenna": 3}.items()` so the highest count comes first and ties go A–Z. Expect `[('psu', 5), ('antenna', 3), ('fan', 3)]`.
3. Make the `Reading` dataclass above, then try `r.tx_power_dbm = 41`. Read the `FrozenInstanceError`.

Then go to Lab 1.1.

## Watch out

- **`" a ".strip().lower()` versus `" a ".lower`.** Without brackets you get the method itself, not its result. Always call it: `.lower()`.
- **`Counter` is not a plain `dict`.** Return `dict(Counter(...))` when a plain dict is expected.
- **`raise SiteConfigError(...)` without `from exc`.** The error still works, but `__cause__` is `None` and the original error is harder to find. Add `from exc`.
- **`int("4.x")` raises `ValueError` by itself.** You don't need to check digits first; let it raise.

## Recap

- `split` plus unpacking checks the shape of text and gives you named parts.
- Comprehensions, `dict.fromkeys` and `Counter` cover most LINQ you'd write for cleanup and counting.
- `@dataclass(frozen=True)` with `@property` is a record with a computed, read-only member.
- `raise NewError(...) from exc` wraps an error and keeps the original as its cause.

**Next:** [Lab 1.1: Python warm-up drills](../labs/lab-1-1-python-warmup/README.md), then [Lesson 1.3: Async Python](03-async-python.md)
