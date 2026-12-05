# Python vs C# cheat sheet

> **At a glance:** side-by-side tables to keep open during labs. Python 3.12 on the right, C# on the left.
> For more, see the [pre-work lessons](../prework/README.md), [async](async-python-vs-csharp.md), [tooling](tooling-cheatsheet.md) and the [glossary](glossary.md).

## Syntax basics

| C# | Python | Note |
| --- | --- | --- |
| `{ … }` blocks | `:` then an indented block (4 spaces) | Indentation *is* syntax |
| `;` at line end | nothing | |
| `// comment`, `/* … */` | `# comment` | No block comment; use several `#` lines |
| `/// <summary>` | `"""Docstring."""` as the first line in a function or class | |
| `var x = 5;` | `x = 5` | No declaration keyword |
| `int x = 5;` | `x: int = 5` | Hint only, not enforced at run time |
| `const int Max = 3;` | `MAX = 3` (or `MAX: Final = 3`) | Constant by convention only |
| `null` | `None` | Test with `is None` |
| `true` / `false` | `True` / `False` | Capitalized |
| `&&` `\|\|` `!` | `and` `or` `not` | |
| `a == b` (value) | `a == b` | |
| `ReferenceEquals(a, b)` | `a is b` | Use `is` only for `None`, `True`, `False` |
| `x ?? "unknown"` | `x if x is not None else "unknown"` | `x or "unknown"` also replaces `""` and `0` |
| `x?.Name` | `x.name if x is not None else None` | No `?.` operator |
| `cond ? a : b` | `a if cond else b` | |
| `i++` | `i += 1` | No `++` or `--` |
| `7 / 2` → `3` (ints) | `7 // 2` → `3` | `7 / 2` is always `3.5` in Python |
| `-7 / 2` → `-3`, `-7 % 2` → `-1` | `-7 // 2` → `-4`, `-7 % 2` → `1` | Python floors toward minus infinity |
| `Math.Pow(2, 10)` | `2 ** 10` | |
| `Math.Round(2.5)` → `2` | `round(2.5)` → `2` | Both round half to even |
| `static void Main(string[] args)` | `if __name__ == "__main__":` and `sys.argv` | `sys.argv[0]` is the script name |

## Strings

| C# | Python |
| --- | --- |
| `$"{site} has {n} symptoms"` | `f"{site} has {n} symptoms"` |
| `$"{ratio:F2}"`, `$"{n:D4}"`, `$"{n:N0}"`, `$"{p:P0}"` | `f"{ratio:.2f}"`, `f"{n:04d}"`, `f"{n:,}"`, `f"{p:.0%}"` |
| `@"C:\path"` | `r"C:\path"` (raw string) |
| `"""multi-line"""` (C# 11) | `"""multi-line"""` |
| `s.Length` | `len(s)` |
| `s.ToUpper()`, `s.Trim()` | `s.upper()`, `s.strip()` |
| `s.StartsWith("SITE-")` | `s.startswith("SITE-")` |
| `s.Contains("smoke")` | `"smoke" in s` |
| `s.Split(',')` | `s.split(",")`; `s.split()` splits on any whitespace |
| `string.Join(", ", xs)` | `", ".join(xs)` |
| `s.Substring(5)` / `s[5..]` | `s[5:]` |
| `s.Replace("a", "b")` | `s.replace("a", "b")` |
| `int.Parse("42")` | `int("42")` (raises `ValueError` if bad) |
| `x.ToString()` | `str(x)`; debug form: `repr(x)` or `f"{x!r}"` |
| `string.IsNullOrWhiteSpace(s)` | `s is None or not s.strip()` |

Strings are immutable in both languages.

## Types

| C# | Python | Note |
| --- | --- | --- |
| `int`, `long` | `int` | One int type, unlimited size |
| `double` | `float` | |
| `decimal` | `decimal.Decimal` | Import it |
| `bool` | `bool` | |
| `string` | `str` | |
| `byte[]` | `bytes` (immutable), `bytearray` | |
| `DateTimeOffset` | `datetime.datetime` with `tzinfo` | Course rule: always timezone-aware |
| `TimeSpan` | `datetime.timedelta` | |
| `Guid` | `uuid.UUID` | `uuid.uuid4()`, `uuid.uuid5(ns, key)` |
| `object` / `dynamic` | `object` / `Any` | |
| `string?` | `str \| None` | |
| `List<string>` | `list[str]` | |
| `Dictionary<string, int>` | `dict[str, int]` | |
| `(int, int, int)` | `tuple[int, int, int]` | |
| `IEnumerable<T>` | `Iterable[T]` (from `collections.abc`) | |
| `Func<string, bool>` | `Callable[[str], bool]` | |
| `Task<T>` | `Awaitable[T]` / `Coroutine[...]`; usually just `async def f() -> T` | |
| `T` generic method | `def first[T](xs: list[T]) -> T:` | 3.12 syntax |
| `using SiteId = string;` | `type SiteId = str` | 3.12 syntax |
| `x is Foo` / `x is Foo f` | `isinstance(x, Foo)` | |
| `typeof(x).Name` | `type(x).__name__` | |

## Collections

| C# | Python | Note |
| --- | --- | --- |
| `new List<string> { "a" }` | `["a"]` | |
| `new Dictionary<string,int> { ["a"] = 1 }` | `{"a": 1}` | Dicts keep insertion order |
| `new HashSet<string> { "a" }` | `{"a"}` | Empty set is `set()`; `{}` is an empty dict |
| `(4, 2, 1)` | `(4, 2, 1)` | One item: `("a",)` |
| `xs.Count` | `len(xs)` | |
| `xs.Add(x)` / `xs.AddRange(ys)` | `xs.append(x)` / `xs.extend(ys)` | |
| `xs.Insert(0, x)` / `xs.RemoveAt(0)` | `xs.insert(0, x)` / `del xs[0]` or `xs.pop(0)` | |
| `xs.Contains(x)` | `x in xs` | Fast for `set` and `dict` |
| `xs[^1]` | `xs[-1]` | |
| `xs[1..4]` | `xs[1:4]` | Copy, end excluded |
| `d["k"]` (throws) | `d["k"]` (raises `KeyError`) | |
| `d.TryGetValue("k", out v) ? v : 0` | `d.get("k", 0)` | |
| `d.ContainsKey("k")` | `"k" in d` | |
| `d.Remove("k")` | `d.pop("k")` or `del d["k"]` | |
| `foreach (var (k, v) in d)` | `for k, v in d.items():` | |
| `d.Keys` / `d.Values` | `d.keys()` / `d.values()` | |
| `a.Union(b)` / `Intersect` / `Except` | `a \| b` / `a & b` / `a - b` (sets) | |
| `xs.Concat(ys)` | `xs + ys` | |
| `var (a, b) = pair;` | `a, b = pair` | Also `first, *rest = xs` |
| `new List<T>(xs)` (copy) | `list(xs)`, `xs.copy()`, `xs[:]` | `b = a` does **not** copy |
| `Enumerable.Range(0, 5)` | `range(5)` | |
| `ConcurrentDictionary` | Rarely needed: async code runs on one thread | |

## LINQ ↔ comprehensions and built-ins

| LINQ | Python |
| --- | --- |
| `xs.Where(x => x.Ok).Select(x => x.Id).ToList()` | `[x.id for x in xs if x.ok]` |
| `xs.Select(x => x.Site).ToHashSet()` | `{x.site for x in xs}` |
| `xs.ToDictionary(x => x.Id, x => x.Site)` | `{x.id: x.site for x in xs}` |
| `xs.SelectMany(x => x.Symptoms)` | `[s for x in xs for s in x.symptoms]` |
| `xs.Any()` / `xs.Any(p)` / `xs.All(p)` | `bool(xs)` / `any(p(x) for x in xs)` / `all(p(x) for x in xs)` |
| `xs.Count(p)` | `sum(1 for x in xs if p(x))` |
| `xs.Sum(x => x.N)`, `.Min`, `.Max`, `.Average` | `sum(x.n for x in xs)`, `min(…)`, `max(…)`, `statistics.mean(…)` |
| `xs.MaxBy(x => x.N)` / `MinBy` | `max(xs, key=lambda x: x.n)` / `min(…)` |
| `xs.OrderBy(x => x.N).ThenBy(x => x.Name)` | `sorted(xs, key=lambda x: (x.n, x.name))` |
| `xs.OrderByDescending(x => x.N)` | `sorted(xs, key=lambda x: x.n, reverse=True)` |
| `xs.First()` | `xs[0]`, or `next(iter(xs))` for any iterable |
| `xs.FirstOrDefault(p)` | `next((x for x in xs if p(x)), None)` |
| `xs.Take(2)` / `xs.Skip(2)` | `xs[:2]` / `xs[2:]` (lists); `itertools.islice` for iterables |
| `xs.Distinct()` keeping order | `list(dict.fromkeys(xs))` |
| `xs.GroupBy(x => x.Site)` | `groups = defaultdict(list)` then `groups[x.site].append(x)` |
| `xs.GroupBy(k).Select(g => (g.Key, g.Count()))` | `Counter(x.site for x in xs)` |
| `xs.Zip(ys)` | `zip(xs, ys)` |
| `xs.Select((x, i) => …)` | `for i, x in enumerate(xs):` |
| `xs.Reverse()` | `reversed(xs)` or `xs[::-1]` |
| `xs.Chunk(10)` | `itertools.batched(xs, 10)` (3.12) |
| deferred query | generator expression `(x.id for x in xs)`: lazy, single use |

`defaultdict` and `Counter` come from `collections`.

## Functions

| C# | Python |
| --- | --- |
| `string F(string a, int b = 3)` | `def f(a: str, b: int = 3) -> str:` |
| `F(a, b: 5)` (named argument) | `f(a, b=5)` (keyword argument) |
| forcing named arguments | `def f(a, *, b):` (everything after `*` is keyword-only) |
| `params string[] xs` | `def f(*xs: str):` |
| options object / named args bag | `def f(**kwargs):` |
| overloads | one function with defaults; no overloading |
| `x => x * 2` | `lambda x: x * 2` (one expression only) |
| local function | nested `def` |
| `void` | `-> None` |
| `out` / `ref` parameters | return a tuple: `return ok, value` |
| extension method | a plain function: `normalize(symptoms)` |
| `[Attribute]` | `@decorator` (and it can change behavior) |

## Classes, records, enums and interfaces

| C# | Python | Note |
| --- | --- | --- |
| `class WorkOrder { … }` | `class WorkOrder:` | |
| constructor | `def __init__(self, …) -> None:` | |
| `this.status` | `self.status` | `self` is the explicit first parameter |
| `new WorkOrder(…)` | `WorkOrder(…)` | No `new` |
| field declarations | assign in `__init__`, or class-level hints in a dataclass | |
| `public` / `private` | `name` / `_name` | Underscore is a convention only |
| property `get` | `@property` | |
| `static` method | `@staticmethod`; factory: `@classmethod` (gets `cls`) | |
| `ToString()` | `__str__` (for users), `__repr__` (for debugging) | |
| `Equals` / `GetHashCode` | `__eq__` / `__hash__` | A dataclass writes them for you |
| `class B : A` | `class B(A):` | Multiple inheritance exists; avoid it |
| `base.M()` | `super().m()` | |
| `record Equipment(string Model, …)` | `@dataclass(frozen=True) class Equipment: model: str` | Value equality, readable repr |
| `a with { Firmware = "4.3.0" }` | `dataclasses.replace(a, firmware_version="4.3.0")` | |
| `enum Severity { Low, High }` | `class Severity(StrEnum): LOW = "low"` | `Severity("low")` looks up by value |
| `interface IAclClient` | `class AclClient(Protocol):` | Structural: no `implements` needed |
| `abstract class` | `class Base(ABC):` with `@abstractmethod` | Checked when you create an instance |
| `sealed`, `readonly` | no direct match; `frozen=True`, `Final` | |
| namespace | package (a folder) | Follows the file path |
| `using X.Y;` | `from x.y import thing` / `import x.y` | An import runs the module once |
| assembly / project reference | (none) source files are imported directly | |
| attribute validation (`[Required]`) | Pydantic model with `Field(...)` | Class 1 |

## Exceptions

| C# | Python |
| --- | --- |
| `throw new ArgumentException("bad")` | `raise ValueError("bad")` |
| `throw;` | `raise` (inside `except`) |
| `throw new AppException("x", inner)` | `raise AppError("x") from exc` |
| `try { } catch (KeyNotFoundException e) { }` | `try: … except KeyError as e: …` |
| `catch (A or B)` | `except (A, B):` |
| `catch (Exception e) when (cond)` | `except Exception as e:` then `if not cond: raise` |
| `finally { }` | `finally:` |
| (none) | `else:` runs only when `try` raised nothing |
| `class AppException : Exception` | `class AppError(Exception):` |
| `e.Message` | `str(e)` |
| `e.InnerException` | `e.__cause__` |
| `NotImplementedException` | `NotImplementedError` |
| `ArgumentException` / `InvalidOperationException` | `ValueError` / `RuntimeError` |
| `KeyNotFoundException` / `IndexOutOfRangeException` | `KeyError` / `IndexError` |
| `TimeoutException` / `OperationCanceledException` | `TimeoutError` / `asyncio.CancelledError` |
| `using var f = File.OpenText(p);` | `with open(p, encoding="utf-8") as f:` |
| `await using var c = new HttpClient();` | `async with httpx.AsyncClient() as c:` |
| `IDisposable` | context manager: `__enter__`/`__exit__`, or `@contextmanager` |

## Async (summary)

| C# | Python |
| --- | --- |
| `async Task<string> F()` | `async def f() -> str:` |
| `await F()` | `await f()` |
| `Task.WhenAll(a, b)` | `await asyncio.gather(a, b)` |
| `Task.Delay(500)` | `asyncio.sleep(0.5)` (seconds, not ms) |
| `Task.Run(() => Blocking())` | `await asyncio.to_thread(blocking)` |
| `CancellationTokenSource(TimeSpan)` | `async with asyncio.timeout(2):` |
| `SemaphoreSlim(5)` | `asyncio.Semaphore(5)` |
| `static async Task Main()` | `asyncio.run(main())` |

Full details: [async-python-vs-csharp.md](async-python-vs-csharp.md).

## Packaging and tooling (summary)

| .NET | Python |
| --- | --- |
| `.csproj` | `pyproject.toml` |
| `packages.lock.json` | `uv.lock` |
| `global.json` (SDK pin) | `.python-version` |
| NuGet / nuget.org | `uv` / PyPI |
| `bin/`, `obj/` | `.venv/`, `__pycache__/` (never commit) |
| `dotnet restore` / `build` / `run` / `test` | `uv sync` / (no build) / `uv run …` / `uv run pytest` |
| `dotnet format`, analyzers | `ruff format`, `ruff check` |
| nullable warnings, compiler type checks | `mypy` |
| Swashbuckle / `Microsoft.AspNetCore.OpenApi` | built into FastAPI (`/docs`, `/openapi.json`) |
| `appsettings.json` + `IOptions<T>` | `.env` + `pydantic-settings` `Settings` |

Full details: [tooling-cheatsheet.md](tooling-cheatsheet.md).

## Naming conventions

| Thing | C# | Python |
| --- | --- | --- |
| Variables, parameters | `siteId` | `site_id` |
| Methods, functions | `ComputePriority` | `compute_priority` |
| Classes | `InspectionRequest` | `InspectionRequest` |
| Constants | `MaxAttempts` | `MAX_ATTEMPTS` |
| Enum members | `Severity.High` | `Severity.HIGH` |
| Private | `_cache` or `private` | `_cache` |
| Files | `InspectionService.cs` | `inspection_service.py` |
| JSON on the wire (our API) | `siteId` | `siteId`, via Pydantic aliases (Python attributes stay `site_id`) |
