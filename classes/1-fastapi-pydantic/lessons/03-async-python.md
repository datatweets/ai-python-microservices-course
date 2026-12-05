# Lesson 1.3: asyncio vs the .NET thread pool

> **In this lesson** you'll see how Python runs async code on one thread, and use `gather`, timeouts, `to_thread` and a semaphore.
> **Time:** 15 min read + 5 min try-it · **You need:** Lesson 1.2, and [Pre-work 05](../../../prework/05-errors-and-resources.md)'s async section

## Why this matters

The Field Diagnosis Assistant spends most of its time waiting: for the C# ACL, for uploads from slow phones, later for Gemini. Async code lets one process serve many technicians while it waits. But Python runs all of that on **one thread**, so a single blocking call can freeze every request at once. Knowing this one rule saves hours of debugging.

## The idea

The **event loop** is asyncio's scheduler. It runs one **coroutine** (the paused work you get from calling an `async def`) until that coroutine `await`s something that isn't ready. Then it switches to another coroutine that is ready. Everything happens on one thread, one step at a time.

| You want to… | .NET | Python |
| --- | --- | --- |
| Run several calls at once, wait for all | `await Task.WhenAll(a, b)` | `await asyncio.gather(a, b)` |
| Give up after a time limit | `CancellationTokenSource` + `CancelAfter` | `async with asyncio.timeout(2):` |
| Run blocking code without freezing | `await Task.Run(() => Work())` | `await asyncio.to_thread(work, arg)` |
| Limit how many run at once | `SemaphoreSlim(5)` + `WaitAsync` / `Release` | `sem = asyncio.Semaphore(5)` + `async with sem:` |
| Wait without blocking | `await Task.Delay(500)` | `await asyncio.sleep(0.5)` (seconds) |

> **Coming from C#:** The keywords are the same, and `gather` is `Task.WhenAll`.
> **Where it breaks:** .NET runs continuations on a **thread pool**, so a blocking `Thread.Sleep` ties up one thread while others carry on. asyncio has one thread. A blocking `time.sleep` stops *everything*. Also, a C# `Task` starts when you call the method. A Python coroutine does nothing until something awaits it.

When the timeout fires, asyncio cancels the waiting coroutine by raising `CancelledError` inside it. The `async with asyncio.timeout(...)` block turns that into a `TimeoutError` for you to catch. There's no token to pass down.

## See it

```python
import asyncio
import time


async def ping_site(site_id: str, delay: float) -> str:
    await asyncio.sleep(delay)          # stands in for a network call
    return f"{site_id} ok"


async def main() -> None:
    start = time.perf_counter()
    print(await asyncio.gather(ping_site("SITE-0042", 0.3), ping_site("SITE-0017", 0.3)))
    try:
        async with asyncio.timeout(0.1):
            await ping_site("SITE-0099", 1.0)
    except TimeoutError:
        print("SITE-0099 timed out")
    print(f"{time.perf_counter() - start:.1f}s")


asyncio.run(main())
```

```text
['SITE-0042 ok', 'SITE-0017 ok']
SITE-0099 timed out
0.4s
```

The two pings overlap (0.3 s, not 0.6 s), and the slow one is cut off after 0.1 s.

### The blocking-call demo

`drills/blocking_demo.py` runs a "heartbeat" that prints a dot every 0.1 s, next to a handler that works for 0.5 s. Run it yourself:

```bash
uv run python -m drills.blocking_demo
```

```text
.....
await asyncio.sleep (good)         0.50s, 5 ticks (about 5 if the loop was free)
.
time.sleep inside async (BAD)      0.50s, 1 ticks (about 5 if the loop was free)
......
asyncio.to_thread(time.sleep) (fix) 0.61s, 6 ticks (about 5 if the loop was free)
```

With `time.sleep`, the heartbeat got one tick in half a second. In a real server, every other technician's request would hang that long. `asyncio.to_thread` moves the blocking call to a worker thread, and the ticks come back.

## Try it

1. Copy the "See it" code into `scratch.py` and run it with `uv run python scratch.py`. Change the timeout to `2` and run it again. `SITE-0099 timed out` no longer prints, and the total grows to about 1.3 s.
2. Put the timeout back to `0.1`. Replace `await asyncio.sleep(delay)` with `time.sleep(delay)`. The total is now about 1.6 s, and `timed out` never prints. Why didn't the pings overlap, and why didn't the timeout fire?
3. Read `fetch_site_status` and `slow_checksum` at the top of `drills/async_drills.py`. Which one would freeze the loop?

Then go to Lab 1.2.

## Watch out

- **You forgot `await`.** `result = fetch_site_status("SITE-0042")` is a coroutine object, not a `SiteStatus`. Python also warns `coroutine ... was never awaited`. Add `await`.
- **`asyncio.gather(list_of_coroutines)` fails.** `gather` takes separate arguments. Unpack the list: `asyncio.gather(*coroutines)`.
- **`to_thread(func(arg))` runs `func` right away, on the loop.** Pass the function and its arguments separately: `to_thread(func, arg)`.
- **Swallowing `CancelledError`** breaks timeouts. If you catch it to clean up, `raise` it again.

## Recap

- asyncio runs every coroutine on one thread. `await` is where it can switch to other work.
- `gather` ≈ `Task.WhenAll`, `asyncio.timeout` ≈ a timed `CancellationToken`, `to_thread` ≈ `Task.Run`, `Semaphore` ≈ `SemaphoreSlim`.
- A blocking call inside `async def` freezes every request. Use the async version, or `to_thread`.
- More detail: [Async Python vs C#](../../../reference/async-python-vs-csharp.md).

**Next:** [Lab 1.2: Async drills](../labs/lab-1-2-async-drills/README.md), then [Lesson 1.4: FastAPI and Pydantic](04-fastapi-and-pydantic.md)
