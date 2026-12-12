# Lab 1.1: Python warm-up drills

**Goal:** write six small functions that clean and check field data, the Python way · **Time:** 35 min · **Files you'll edit:** `drills/python_drills.py`

> **Optional practice.** This lab isn't in the timed day. Do it at home, or when you finish a part early. The [workbook](../../WORKBOOK.md#optional-practice-python-drills-lab-11) has the same steps with hints, and `make check` marks this lab as optional.

## What you'll build

Six helpers the Field Diagnosis Assistant could use: parse a firmware version, tidy a symptom list, count inspections by severity, flag legacy equipment, load a site config file, and rank the most common problems. Each one practices one idea from [Lesson 1.2](../../lessons/02-python-essentials-for-csharp.md).

```python
>>> parse_firmware("R02.07.00")
(2, 7, 0)
>>> normalize_symptoms(["  Fan alarm ", "fan alarm", "", "Tx power LOW"])
['fan alarm', 'tx power low']
```

## Before you start

- [ ] You're in the project folder: `cd classes/1-fastapi-pydantic/start`
- [ ] `make setup` has run, and `uv run pytest tests/test_smoke.py` shows `4 passed`
- [ ] `drills/python_drills.py` is open. Search it for `TODO(lab1.1)`: there are six.

Run every check from the `start/` folder. You can try ideas in the REPL with `uv run python`, then `from drills.python_drills import *`.

## Steps

### Step 1: `parse_firmware` (strings, tuples, exceptions)

SLR 5500 firmware versions look like `R02.07.00`. Turn `"R02.07.00"` into the tuple `(2, 7, 0)`. Anything that doesn't start with `R` and have exactly three dot-separated numbers must raise `ValueError`.

Find `# TODO(lab1.1): Drop the leading "R", split on "." and return three ints.` and replace the `raise NotImplementedError(...)` line below its comments.

<details><summary>Hint</summary>

`version.removeprefix("R")` drops the `R` (it changes nothing if there isn't one, so check `version.startswith("R")` too). `.split(".")` then gives a list of strings. Check `len(parts) != 3` and raise `ValueError` yourself. For the parts, `int("07")` is `7`, and `int("two")` already raises `ValueError`, so `"Rtwo.seven.zero"` needs no extra code. Return `major, minor, patch`; a comma-separated return is a tuple.
</details>

Check:

```bash
uv run pytest -k parse_firmware
```

```text
5 passed, 65 deselected
```

### Step 2: `normalize_symptoms` (comprehensions)

Trim and lowercase each symptom, drop blank entries, and drop repeats. Keep the first of each repeat, in the original order.

Find `# TODO(lab1.1): Trim, lowercase and dedupe the symptoms.`

<details><summary>Hint</summary>

Build the cleaned list with a comprehension that has an `if` to skip blanks: `[s.strip().lower() for s in raw if s.strip()]`. Then `list(dict.fromkeys(cleaned))` removes repeats and keeps the order, like an ordered `Distinct()`.
</details>

Check: `uv run pytest -k normalize` → `1 passed, 69 deselected`

### Step 3: `count_by_severity` (dictionaries and `Counter`)

Return how many inspections have each `"severity"` value, as a plain `dict`: `{"high": 2, "low": 1}`.

Find `# TODO(lab1.1): Count each "severity" value; return a plain dict.`

<details><summary>Hint</summary>

`Counter(item["severity"] for item in inspections)` counts in one line. The test checks `type(result) is dict`, so wrap it: `dict(Counter(...))`. An empty list gives `{}` for free.
</details>

Check: `uv run pytest -k count_by_severity` → `2 passed, 68 deselected`

### Step 4: `Equipment.is_legacy` (dataclasses and properties)

`Equipment` is a frozen dataclass, like a C# record. Its `is_legacy` property must return `True` when the firmware's major version is below 2 (`R01...`). That's a course rule: treat R01 units as old.

Find `# TODO(lab1.1): Return True if the firmware major is below 2.` It's inside the class, so the code is indented one more level.

<details><summary>Hint</summary>

Reuse Step 1: `parse_firmware(self.firmware_version)` gives a tuple. Its first item is the major version. Compare it with `< 2` and return the result. Because it's a `@property`, callers write `unit.is_legacy` with no brackets.
</details>

Check: `uv run pytest -k equipment` → `2 passed, 68 deselected`

### Step 5: `load_site_config` (files and exception chaining)

Read a JSON file and return the dict. If the file is missing or isn't valid JSON, raise `SiteConfigError` with a helpful message, and keep the original error as its cause.

Find `# TODO(lab1.1): Read the JSON file; wrap failures in SiteConfigError.`

<details><summary>Hint</summary>

`path.read_text(encoding="utf-8")` reads the file, and `json.loads(text)` parses it. Catch `FileNotFoundError` and `json.JSONDecodeError`. In each `except … as exc:` block, write `raise SiteConfigError("…") from exc`. The `from exc` part is what the test checks.
</details>

Check: `uv run pytest -k load_site_config` → `2 passed, 68 deselected`

### Step 6: `top_n` (sorting with a key)

Return the `n` biggest `(name, count)` pairs: highest count first, and equal counts sorted by name A–Z.

Find `# TODO(lab1.1): Sort by count (high to low), then name; keep n.`

<details><summary>Hint</summary>

Sort `counts.items()`. Each item is a `(name, count)` tuple. A tuple key sorts by its first item, then its second: `key=lambda pair: (-pair[1], pair[0])`. The minus sign puts high counts first. Then slice `[:n]`, which is `Take(n)`.
</details>

Check: `uv run pytest -k top_n` → `1 passed, 69 deselected`

## Check your work

```bash
make lab N=1
```

```text
tests/test_lab1_1_python_drills.py .............                         [100%]

====================== 13 passed, 57 deselected in 0.02s =======================
================================= Lab progress =================================
  ✔ Lab 1.1   13/13 passing
```

Try a function by hand too:

```bash
uv run python -c "from drills.python_drills import top_n; print(top_n({'fan': 3, 'psu': 5, 'antenna': 3}, 2))"
```

```text
[('psu', 5), ('antenna', 3)]
```

## Stretch goals (if you finish early)

- Make `parse_firmware` accept a lower-case `r`, as in `"r02.07.00"`. Add a test for it in `tests/test_lab1_1_python_drills.py`.
- Give `SiteConfigError` a `path` attribute, so callers can log which file failed.
- Run `make lint`, and fix anything ruff reports in your code.

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `NOT DONE YET → TODO(lab1.1): …` | That function still raises `NotImplementedError` | Replace the `raise NotImplementedError(...)` line under that TODO |
| `AssertionError: parse_firmware('R02.07.00') is (2, 7, 0)` and `At index 0 diff: '02' != 2` | You returned the strings from `split` | Convert each part with `int(...)` |
| `AssertionError: Expected trimmed, lowercased symptoms without blanks or repeats, in the original order` | A missing `.lower()`, or repeats compared before cleaning | Clean each item first (`strip().lower()`), then remove repeats |
| `AssertionError: Return a plain dict (wrap a Counter with dict(...))` | You returned the `Counter` itself | `return dict(Counter(...))` |
| `AssertionError: Use `raise SiteConfigError(...) from exc` so the original error is kept` | `raise SiteConfigError(...)` without `from exc` | Add `from exc` to the `raise` |
| `IndentationError: expected an indented block` | The code under a `def` or inside the class isn't indented | Indent it 4 spaces more than the `def` line |
