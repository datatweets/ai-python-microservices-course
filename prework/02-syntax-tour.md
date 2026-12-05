# Pre-work 2: Syntax tour for C# developers

> **In this lesson** you'll read and write everyday Python: variables, strings, branches, loops, `match` and functions.
> **Time:** 10 min read + 5 min try-it · **You need:** Pre-work 1 done, a REPL or a scratch `.py` file

## Why this matters

In Class 1 you'll write functions like `compute_priority(severity, symptoms)` for the Field Diagnosis Assistant. They are mostly `if`, `for` and f-strings. This lesson gives you those pieces. It also flags the few places where C# habits produce wrong Python.

## The idea

### Blocks are indentation

Python has no `{ }` around blocks. A line ending in `:` starts a block. The indented lines below it are the block. Use 4 spaces. There are no semicolons at line ends.

> **Coming from C#:** Indentation is the braces. If two lines aren't lined up, Python raises `IndentationError` before running anything.

### Variables, dynamic typing and type hints

You create a variable by assigning to it. There's no `var` and no declared type. Python is **dynamically typed**: the *value* has a type, and the variable is only a name pointing at it.

A **type hint** like `count: int = 2` documents what a variable should hold. Python ignores hints when it runs. Your editor, `mypy` and Pydantic (Class 1) read them.

> **Coming from C#:** Write hints as if they were C# types; we do so in all course code.
> **Where it breaks:** A hint is not a compile-time check. `count = "two"` still runs.

### `None` is `null`

**`None`** is Python's "no value". Test for it with `is None` or `is not None`, not `== None`. It's a single object, so identity (`is`) is the right test.

### f-strings are interpolated strings

An **f-string** starts with `f` and puts expressions in `{ }`, like C#'s `$"…"`. Format specs come after a colon: `{ratio:.2f}` is C#'s `{ratio:F2}`. Adding `!r` shows the value the way code would write it, with quotes on strings. That helps in error messages.

## See it

```python
site_id = "SITE-0042"          # no 'var', no type needed
symptom_count: int = 2         # an optional type hint
notes = None                   # Python's null

print(f"{site_id} has {symptom_count} symptoms")
print(f"{2 / 3:.2f} is two thirds")   # format spec, like {x:F2} in C#
print(type(site_id).__name__, type(notes).__name__)

symptom_count = "two"          # allowed: hints are not enforced at run time
print(symptom_count)
```

```text
SITE-0042 has 2 symptoms
0.67 is two thirds
str NoneType
two
```

### `if`, `for` and `while`

```python
severity = "high"

if severity == "critical":
    priority = "P1"
elif severity in ("high", "medium"):
    priority = "P2"
else:
    priority = "P4"
print(priority)

for i, symptom in enumerate(["PA fan alarm", "Tx power low"], start=1):
    print(i, symptom)

attempts = 0
while attempts < 3:
    attempts += 1              # there is no ++ in Python
print("attempts:", attempts)
```

```text
P2
1 PA fan alarm
2 Tx power low
attempts: 3
```

Python's `for` is always C#'s `foreach`. For a counter, use `enumerate()` or `range(5)`. The operators are words: `and`, `or`, `not` instead of `&&`, `||`, `!`. `in` tests membership. Also, `x if cond else y` is C#'s `cond ? x : y`.

### `match` is a `switch` expression

```python
def priority_for(severity: str) -> str:
    """Map a severity word to a work-order priority."""
    match severity.lower():
        case "critical":
            return "P1"
        case "high":
            return "P2"
        case "medium" | "med":     # | means "either pattern"
            return "P3"
        case "low":
            return "P4"
        case _:                    # _ is the default case
            raise ValueError(f"unknown severity: {severity!r}")


print(priority_for("HIGH"), priority_for("med"), priority_for("low"))
```

```text
P2 P3 P4
```

There is no fall-through and no `break`. `match` can also take apart tuples and objects, like C# pattern matching. A plain `if`/`elif` chain is fine too.

### Functions, defaults and keyword arguments

```python
def make_summary(site_id: str, severity: str = "medium", *, notes: str | None = None) -> str:
    """Build a short work-order summary."""
    text = f"{site_id} [{severity}]"
    if notes is not None:
        text += f" - {notes}"
    return text


print(make_summary("SITE-0042"))
print(make_summary("SITE-0042", "high"))
print(make_summary("SITE-0042", severity="critical", notes="Smoke seen"))
```

```text
SITE-0042 [medium]
SITE-0042 [high]
SITE-0042 [critical] - Smoke seen
```

- `def` starts a function. `-> str` is the return type hint.
- `severity: str = "medium"` is an optional parameter with a default, as in C#.
- `severity="critical"` is a **keyword argument**, like a C# named argument.
- A bare `*` in the parameter list makes everything after it **keyword-only**. Callers must write `notes=…`. Calling `make_summary("SITE-0042", "high", "Smoke seen")` raises `TypeError: make_summary() takes from 1 to 2 positional arguments but 3 were given`.
- The string on the first line inside the function is a **docstring**, like an XML `<summary>` comment.

> **Coming from C#:** Keyword-only parameters are common in FastAPI and in our `AclClient`. `create_work_order(req, *, correlation_id, idempotency_key)` forces callers to name the two easy-to-swap strings.
> **Where it breaks:** Python has no method overloading. One function with defaults and keyword arguments covers what several C# overloads would.

### Truthiness

In an `if`, every value counts as true or false. These are **falsy** (count as false): `None`, `False`, `0`, `0.0`, `""`, and empty collections. Almost everything else is **truthy**.

```python
for value in [0, 0.0, "", [], {}, None, "0", " ", [0]]:
    print(f"{value!r:>6} -> {bool(value)}")
```

```text
     0 -> False
   0.0 -> False
    '' -> False
    [] -> False
    {} -> False
  None -> False
   '0' -> True
   ' ' -> True
   [0] -> True
```

`if symptoms:` is the normal way to say "if the list isn't empty". But it hides a trap when `0` is a real value:

```python
def describe(timeout: float | None) -> str:
    if not timeout:            # bug: 0.0 is treated the same as None
        return "no timeout"
    return f"{timeout}s"


print(describe(None), "|", describe(0.0), "|", describe(2.5))
```

```text
no timeout | no timeout | 2.5s
```

The fix is to say what you mean: `if timeout is None:`.

## Try it

1. Write `def priority_label(priority: str, *, urgent: bool = False) -> str` that returns `"P2"` or `"P2 (urgent)"`. Call it with `urgent=True`.
2. Loop over `["SITE-0042", "SITE-0017"]` with `enumerate` and print `1: SITE-0042` and `2: SITE-0017` using an f-string.
3. In the REPL, check `7 / 2`, `7 // 2` and `0.1 + 0.2 == 0.3`. You'll get `3.5`, `3` and `False`. `/` always gives a float, and `//` is whole-number division.

## Watch out

- **A mutable default value is shared between calls.** `def add(symptom, symptoms=[])` keeps *one* list across every call, so it grows. Use `symptoms: list[str] | None = None` and create the list inside the function.
- **`if not value:` treats `0`, `""` and `[]` like `None`.** When zero or empty is valid, write `if value is None:`.
- **`==` vs `is`.** Use `==` for values and `is` only for `None` (and `True`/`False`). `is` checks identity, like `ReferenceEquals`.
- **`true`, `null`, `&&` don't exist.** Write `True`, `None` and `and`.

## Recap

- Indentation forms blocks. A line ending in `:` opens one.
- Variables need no declaration. Type hints document intent but aren't enforced at run time.
- `None` is null; test it with `is None`. f-strings are interpolation with the same format specs.
- `match` replaces `switch`. Keyword arguments and `*` replace overloads and make calls clearer.
- Empty and zero values are falsy. Write `is None` when zero is valid.

**Next:** [Pre-work 3: Collections](03-collections.md)
