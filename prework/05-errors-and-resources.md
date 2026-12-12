# Pre-work 5: Errors and resources

> **In this lesson** you'll raise and catch exceptions, define your own, clean up with `with`, and get a first look at `async`/`await`.
> **Time:** 10 min read + 5 min try-it · **You need:** Pre-work 4 done

## Why this matters

The Field Diagnosis Assistant calls the C# ACL over the network. Sites can be unknown, and the ACL can time out. In Day 1, each failure becomes a custom exception, and a handler turns it into a ProblemDetails response. Files and HTTP clients must be closed even when something fails. That's the job of `with`.

## The idea

### Exceptions: nearly the same as C#, with one extra block

You `raise` an exception (C#'s `throw`) and catch it with `except` (C#'s `catch`). Python's `try` has one extra part:

- `try:` the code that might fail
- `except SomeError as exc:` runs if that error happens (C#'s `catch (SomeError exc)`)
- `else:` runs only if **no** exception happened
- `finally:` always runs, as in C#

The `else` block keeps the `try` block small. Only the risky line sits in `try`, so you don't catch errors from the follow-up code by accident.

Common built-in exceptions: `ValueError` (right type, bad value, like `ArgumentException`), `TypeError` (wrong type), `KeyError` (missing dict key, like `KeyNotFoundException`), `TimeoutError`, `NotImplementedError`.

## See it

```python
def parse_rack_position(text: str) -> tuple[int, int, int]:
    """Turn '2.4.1' (rack.shelf.slot) into (2, 4, 1)."""
    parts = text.split(".")
    if len(parts) != 3:
        raise ValueError(f"expected rack.shelf.slot, got {text!r}")
    rack, shelf, slot = (int(p) for p in parts)
    return rack, shelf, slot


for raw in ["2.4.1", "2.4", "2.x.1"]:
    try:
        position = parse_rack_position(raw)
    except ValueError as exc:
        print(f"bad {raw!r}: {exc}")
    else:                       # runs only when no exception happened
        print("ok", position)
    finally:                    # always runs, like C#
        print("checked", raw)
```

```text
ok (2, 4, 1)
checked 2.4.1
bad '2.4': expected rack.shelf.slot, got '2.4'
checked 2.4
bad '2.x.1': invalid literal for int() with base 10: 'x'
checked 2.x.1
```

`int("x")` raised its own `ValueError`, and the same `except` caught it.

### Custom exceptions and `raise … from`

A custom exception is a class that inherits from `Exception`. Class attributes can carry extra data, such as the HTTP status. **`raise NewError(...) from exc`** wraps a low-level error in a meaningful one and keeps the original as the **cause**. It's like passing `innerException` to a C# constructor.

```python
class AppError(Exception):
    """Base class for errors we turn into ProblemDetails."""

    status = 500


class UnknownSiteError(AppError):
    status = 422

    def __init__(self, site_id: str) -> None:
        super().__init__(f"site {site_id} is not known to the ACL")
        self.site_id = site_id


SITES = {"SITE-0042": "Hilltop North"}


def lookup_site(site_id: str) -> str:
    try:
        return SITES[site_id]
    except KeyError as exc:
        raise UnknownSiteError(site_id) from exc   # keep the original as the cause


try:
    lookup_site("SITE-9999")
except AppError as exc:
    print(type(exc).__name__, exc.status, exc)
    print("cause:", repr(exc.__cause__))
```

```text
UnknownSiteError 422 site SITE-9999 is not known to the ACL
cause: KeyError('SITE-9999')
```

If nobody catches it, the traceback shows both errors joined by *"The above exception was the direct cause of the following exception"*. Day 1's `AppError` hierarchy in `app/errors.py` works exactly this way.

> **Coming from C#:** `raise` on its own inside `except` re-throws the current exception and keeps its traceback, like `throw;`. `except Exception:` is `catch (Exception)`.
> **Where it breaks:** Python has no exception filters (`catch … when`). Put an `if` inside the `except` and `raise` again if it doesn't match.

### `with` is `using`

A **context manager** is an object that sets something up and always tears it down. The **`with`** statement uses one, just as `using` uses an `IDisposable`.

```python
from pathlib import Path

path = Path("site-notes.txt")
with path.open("w", encoding="utf-8") as f:     # like `using var f = File.CreateText(...)`
    f.write("SITE-0042: fan module replaced\n")
print("closed after with:", f.closed)

print(path.read_text(encoding="utf-8").strip())
path.unlink()                                    # delete the scratch file
```

```text
closed after with: True
SITE-0042: fan module replaced
```

You can write your own with `@contextmanager`. Code before `yield` is the setup. Code in `finally` is the cleanup, which is your `Dispose()`.

```python
from contextlib import contextmanager


@contextmanager
def acl_session(name: str):
    """Open a pretend connection and always close it."""
    print(f"open {name}")
    try:
        yield name.upper()           # the value after `as`
    finally:
        print(f"close {name}")       # runs even if the block raises


try:
    with acl_session("acl") as session:
        print("using", session)
        raise TimeoutError("ACL took too long")
except TimeoutError as exc:
    print("caught:", exc)
```

```text
open acl
using ACL
close acl
caught: ACL took too long
```

> **Coming from C#:** In async code you'll write `async with httpx.AsyncClient() as client:`, which is `await using`.
> **Where it breaks:** The variable after `as` still exists after the block (`f` above). It's just closed. In C#, the `using` variable goes out of scope.

### `async` and `await` at a glance

An **`async def`** function is a **coroutine function**. Calling it gives you a **coroutine**, a paused piece of work. `await` runs it and waits for the result without blocking other work. The **event loop** is the scheduler that switches between waiting coroutines on a single thread.

```python
import asyncio


async def check_site(site_id: str) -> str:
    """Pretend to call the ACL for one site."""
    await asyncio.sleep(0.5)          # stands in for a network call
    return f"{site_id}: ok"


async def main() -> None:
    results = await asyncio.gather(   # like Task.WhenAll
        check_site("SITE-0042"),
        check_site("SITE-0017"),
    )
    print(results)


asyncio.run(main())                   # starts the event loop; like an async Main
```

```text
['SITE-0042: ok', 'SITE-0017: ok']
```

Both calls wait at the same time, so the program takes about 0.5 seconds, not 1.

> **Coming from C#:** The keywords match. `asyncio.gather` is `Task.WhenAll`, and `asyncio.run(main())` is an `async Task Main`.
> **Where it breaks:** A C# `Task` starts running as soon as you call the method. A Python coroutine does nothing until it's awaited or scheduled. Also, everything runs on one thread, so a blocking call like `time.sleep(2)` freezes *every* request. Day 1 (lesson 1.3) goes deeper. See [the async cheat sheet](../reference/async-python-vs-csharp.md).

## Try it

1. Call `parse_rack_position("")` in the REPL. Which line raised, and what's the message?
2. Write `class AclTimeoutError(AppError)` with `status = 503`. Raise it inside `acl_session`'s `with` block and catch it as `AppError`. Check that `close acl` still prints.
3. Save the async example as `sites.py` and run `time python sites.py`. It takes about 0.5 seconds. Now change `await asyncio.sleep(0.5)` to `time.sleep(0.5)` and add `import time` at the top. Run it again. It takes about 1 second, because each blocking sleep stopped the event loop.

## Watch out

- **A bare `except:` catches everything,** including Ctrl+C. Catch the specific errors you expect, or `except Exception` at a top-level boundary.
- **A big `try` block hides bugs.** Keep only the risky line in `try` and move the rest to `else`.
- **You lost the original error.** Inside `except`, write `raise NewError(...) from exc`, so the traceback keeps the cause.
- **You forgot `await`.** `result = check_site("SITE-0042")` gives a coroutine object, not a string, plus a `RuntimeWarning: coroutine 'check_site' was never awaited`. Add `await`.

## Recap

- `raise` is `throw`, `except` is `catch`, `finally` is `finally`, and `else` runs only on success.
- Custom exceptions subclass `Exception`. `raise … from exc` keeps the cause, like an inner exception.
- `with` is `using`. `@contextmanager` lets you write setup and cleanup around a `yield`.
- `async def` and `await` look like C#, but coroutines start lazily and share one thread. Never block it.

**Next:** [Pre-work 6: A taste of testing](06-testing-taste.md)
