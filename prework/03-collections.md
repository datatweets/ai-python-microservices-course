# Pre-work 3: Collections

> **In this lesson** you'll use lists, dicts, sets and tuples, and swap LINQ queries for comprehensions.
> **Time:** 10 min read + 5 min try-it · **You need:** Pre-work 2 done

## Why this matters

A technician sends a list of symptoms. You clean it, group inspections by severity, and pick out sites that need a visit. In C# you'd reach for `List<T>`, `Dictionary<K,V>` and LINQ. Python has the same tools with shorter syntax.

## The idea

### The four built-in collections

| Python | Literal | Closest C# | Notes |
| --- | --- | --- | --- |
| `list` | `["Fan alarm", "Tx power low"]` | `List<T>` | Ordered, mutable, allows duplicates |
| `dict` | `{"low": 1, "high": 3}` | `Dictionary<K,V>` | Keeps insertion order (C# doesn't promise that) |
| `set` | `{"FAN_FAIL", "REF_LOSS"}` | `HashSet<T>` | Unique items, fast `in`, no order |
| `tuple` | `(4, 2, 1)` | `ValueTuple` / `(int, int, int)` | Fixed size, **immutable** |

One collection can hold mixed types, but don't do that in course code. Type hints say what's inside: `list[str]`, `dict[str, int]`, `set[str]`, `tuple[int, int, int]`.

> **Coming from C#:** Indexing works the same, and `len(x)` is `.Count` or `.Length`.
> **Where it breaks:** `dict["missing"]` raises `KeyError`, like the C# indexer. But `dict.get("missing", 0)` returns a default, so you rarely need `TryGetValue`. Also, `{}` is an empty *dict*. An empty set is `set()`.

## See it

```python
symptoms = ["Fan alarm", "Tx power low"]                        # list  ~ List<string>
rank = {"low": 1, "medium": 2, "high": 3, "critical": 4}      # dict  ~ Dictionary<string,int>
alarms = {"FAN_FAIL", "REF_LOSS", "VSWR_HIGH"}                 # set   ~ HashSet<string>
version = (4, 2, 1)                                             # tuple ~ (int, int, int)

symptoms.append("VSWR high")
print(len(symptoms), symptoms[0], symptoms[-1])
print(rank["high"], rank.get("unknown", 0))
print("FAN_FAIL" in alarms, "UNKNOWN" in alarms)
print(version[0], version > (4, 1, 9))
```

```text
3 Fan alarm VSWR high
3 0
True False
4 True
```

`symptoms[-1]` is the last item, like C#'s `symptoms[^1]`. Tuples compare item by item, so `(4, 2, 1) > (4, 1, 9)` is `True`. That makes tuples handy for version numbers.

### Slicing

A **slice** `items[start:stop]` copies part of a sequence. `start` is included and `stop` isn't, like C# ranges `items[1..4]`.

```python
history = ["3.9.0", "4.0.0", "4.1.0", "4.2.0", "4.2.1"]
print(history[:2])       # the first two
print(history[-2:])      # the last two
print(history[1:4])      # index 1 up to, not including, 4
print(history[::-1])     # a reversed copy
print("SITE-0042"[5:])   # strings slice too
```

```text
['3.9.0', '4.0.0']
['4.2.0', '4.2.1']
['4.0.0', '4.1.0', '4.2.0']
['4.2.1', '4.2.0', '4.1.0', '4.0.0', '3.9.0']
0042
```

### Comprehensions are LINQ

A **comprehension** builds a new collection from an existing one in one expression: `[expression for item in items if condition]`. Read it as `Where`, then `Select`, written backward.

```python
inspections = [
    {"site": "SITE-0042", "severity": "high", "symptoms": 2},
    {"site": "SITE-0017", "severity": "low", "symptoms": 1},
    {"site": "SITE-0042", "severity": "critical", "symptoms": 4},
]

urgent = [i["site"] for i in inspections if i["severity"] in {"high", "critical"}]
sites = sorted({i["site"] for i in inspections})
per_site = {s: sum(1 for i in inspections if i["site"] == s) for s in sites}
total = sum(i["symptoms"] for i in inspections)

print(urgent)
print(sites)
print(per_site)
print(total, any(i["severity"] == "critical" for i in inspections))
```

```text
['SITE-0042', 'SITE-0042']
['SITE-0017', 'SITE-0042']
{'SITE-0017': 1, 'SITE-0042': 2}
7 True
```

| LINQ | Python |
| --- | --- |
| `xs.Where(x => x.Ok).Select(x => x.Id).ToList()` | `[x.id for x in xs if x.ok]` |
| `xs.Select(x => x.Site).ToHashSet()` | `{x.site for x in xs}` |
| `xs.ToDictionary(x => x.Id, x => x.Site)` | `{x.id: x.site for x in xs}` |
| `xs.Any(x => x.Critical)` / `xs.All(...)` | `any(x.critical for x in xs)` / `all(...)` |
| `xs.Count(x => x.Ok)` | `sum(1 for x in xs if x.ok)` |
| `xs.Sum(x => x.N)` | `sum(x.n for x in xs)` |
| `xs.OrderBy(x => x.N).ThenBy(x => x.Name)` | `sorted(xs, key=lambda x: (x.n, x.name))` |
| `xs.OrderByDescending(x => x.N)` | `sorted(xs, key=lambda x: x.n, reverse=True)` |
| `xs.MaxBy(x => x.N)` | `max(xs, key=lambda x: x.n)` |
| `xs.FirstOrDefault(x => x.Ok)` | `next((x for x in xs if x.ok), None)` |
| `xs.Take(2)` / `xs.Skip(2)` | `xs[:2]` / `xs[2:]` |
| `xs.Distinct()` (keeping order) | `list(dict.fromkeys(xs))` |
| `xs.GroupBy(x => x.Site)` | `defaultdict(list)` loop, or `itertools.groupby` on sorted data |
| `xs.Zip(ys)` / `Select((x, i) => …)` | `zip(xs, ys)` / `enumerate(xs)` |

The form in round brackets, `sum(x.n for x in xs)`, is a **generator expression**. It produces items one at a time, like a lazy `IEnumerable<T>`, and builds no list.

> **Coming from C#:** A list comprehension runs right away, like LINQ plus `.ToList()`. A generator expression is lazy, like a LINQ query you haven't enumerated yet.
> **Where it breaks:** A generator can be consumed only once. A second loop over it sees nothing.

### `sorted`, `key=` and `lambda`

A **lambda** is a small unnamed function: `lambda i: i["symptoms"]` is C#'s `i => i["symptoms"]`. It holds one expression and no statements. `sorted(items, key=…)` returns a new list. `items.sort(key=…)` sorts in place and returns `None`.

```python
# Continues in the same REPL or file: `inspections` comes from the example above.
rank = {"low": 1, "medium": 2, "high": 3, "critical": 4}

by_count = sorted(inspections, key=lambda i: i["symptoms"], reverse=True)
print([i["symptoms"] for i in by_count])

# Worst severity first, then site name: a tuple key acts like ThenBy
by_rank = sorted(inspections, key=lambda i: (-rank[i["severity"]], i["site"]))
print([(i["site"], i["severity"]) for i in by_rank])

worst = max(inspections, key=lambda i: rank[i["severity"]])
print(worst["severity"])
```

```text
[4, 2, 1]
[('SITE-0042', 'critical'), ('SITE-0042', 'high'), ('SITE-0017', 'low')]
critical
```

### Unpacking

**Unpacking** assigns the items of a sequence to several names at once, like C# deconstruction.

```python
major, minor, patch = (4, 2, 1)
first, *rest = ["Fan alarm", "Tx power low", "VSWR high"]
print(first, "|", rest)

for name, value in rank.items():         # .items() gives (key, value) pairs
    print(name, value)

defaults = {"timeout": 2.0, "attempts": 3}
print({**defaults, "attempts": 5})       # merge dicts; later keys win

a, b = "SITE-0042", "SITE-0017"
a, b = b, a                              # swap without a temp variable
```

```text
Fan alarm | ['Tx power low', 'VSWR high']
low 1
medium 2
high 3
critical 4
{'timeout': 2.0, 'attempts': 5}
```

## Try it

Use the `inspections` list from above.

1. Build a list of the sites with more than one symptom, using a comprehension. Expected: `['SITE-0042', 'SITE-0042']`.
2. Build a dict from site to its highest symptom count. Hint: loop, and use `max()` with `dict.get(site, 0)`. Expected: `{'SITE-0042': 4, 'SITE-0017': 1}`.
3. Sort `["4.10.0", "4.9.0", "4.2.1"]` as versions, not as text. Hint: `key=lambda v: tuple(int(p) for p in v.split("."))`. Expected: `['4.2.1', '4.9.0', '4.10.0']`.

## Watch out

- **Assignment doesn't copy.** After `b = a`, both names point at the same list. Use `a.copy()`, `list(a)` or `a[:]` for a copy.
- **`("SLR5500")` is a string, not a tuple.** A one-item tuple needs a comma: `("SLR5500",)`.
- **`items.sort()` returns `None`.** Writing `result = items.sort()` gives you `None`. Use `sorted(items)` when you want the new list.
- **Don't add or remove items while looping over the same list.** Build a new list with a comprehension instead.

## Recap

- `list`, `dict`, `set` and `tuple` map to `List`, `Dictionary`, `HashSet` and `ValueTuple`.
- Slices `[start:stop]` copy part of a list or string; negative numbers count from the end.
- Comprehensions replace most LINQ. Generator expressions are the lazy version.
- `sorted(…, key=lambda …)` replaces `OrderBy`. A tuple key replaces `ThenBy`.
- Unpacking replaces deconstruction. `.items()` gives key and value together.

**Next:** [Pre-work 4: Classes and types](04-classes-and-types.md)
