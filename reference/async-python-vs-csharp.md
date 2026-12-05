# Async Python vs C#

> **At a glance:** how `asyncio` maps to `Task`, `WhenAll`, `CancellationToken`, `Task.Run` and `SemaphoreSlim`, and the one rule that matters most: **never block the event loop**.
> Every example runs as-is with `python file.py` (or `uv run --no-project --python 3.12 python file.py`). Timings are from a real run.

## Why this matters

The Field Diagnosis Assistant spends most of its time waiting: on the C# ACL, on PGVector, on Gemini. Async code lets one process serve many technicians while it waits. Python and C# share the keywords, but the machinery underneath is different. Class 1, lesson 1.3 teaches this live; this page is the reference.

## The big difference: one thread, one loop

| | .NET | Python `asyncio` |
| --- | --- | --- |
| Who runs your continuations | the **thread pool** (many threads) | one **event loop** on one thread |
| A blocking call (`Thread.Sleep`, sync I/O) | ties up *one* pool thread; others keep going | freezes *everything* on that loop |
| CPU-heavy work in a handler | runs in parallel on other cores | stops all other requests until it's done |
| Shared state between requests | needs locks | no data races between `await`s (but still between threads) |
| Starting work | `Task` is **hot**: it starts when you call the method | a coroutine is **cold**: it does nothing until awaited or scheduled |

The **event loop** is a scheduler. It runs one coroutine until that coroutine hits an `await` on something not ready yet. Then it switches to another coroutine that *is* ready. Nothing switches in the middle of plain code, so a slow plain line holds everyone up.

## Mapping table

| C# | Python | Note |
| --- | --- | --- |
| `async Task<string> GetAsync()` | `async def get() -> str:` | No `Async` suffix by convention |
| `Task<string>` (returned value) | coroutine object | Cold until awaited |
| `Task` already running | `asyncio.Task` from `asyncio.create_task(coro)` | Scheduled; starts at the next `await` |
| `await t` | `await t` | |
| `Task.WhenAll(a, b)` | `await asyncio.gather(a, b)` | Results in argument order |
| `WhenAll` that cancels the rest on failure | `async with asyncio.TaskGroup() as tg:` | 3.11+; errors arrive as an `ExceptionGroup` |
| `Task.WhenAny(a, b)` | `asyncio.wait({a, b}, return_when=FIRST_COMPLETED)` | Pass tasks, not bare coroutines |
| `Task.Delay(500)` | `await asyncio.sleep(0.5)` | Seconds, not milliseconds |
| `new CancellationTokenSource(TimeSpan.FromSeconds(2))` | `async with asyncio.timeout(2):` | Raises `TimeoutError` at the `async with` |
| `t.WaitAsync(TimeSpan)` | `await asyncio.wait_for(coro, timeout=2)` | |
| `cts.Cancel()` | `task.cancel()` | |
| `OperationCanceledException` | `asyncio.CancelledError` | Re-raise it after cleanup |
| `CancellationToken` parameter | (none) cancellation is delivered *into* the awaiting coroutine | No token to pass around |
| `Task.Run(() => Blocking())` | `await asyncio.to_thread(blocking, arg)` | Runs in a worker thread |
| `SemaphoreSlim(5)` + `WaitAsync`/`Release` | `sem = asyncio.Semaphore(5)` + `async with sem:` | |
| `lock` / `SemaphoreSlim(1)` | `asyncio.Lock()` + `async with lock:` | Rarely needed on one thread |
| `await using` | `async with` | `httpx.AsyncClient`, DB connections |
| `await foreach` / `IAsyncEnumerable<T>` | `async for` / async generator (`async def` with `yield`) | Used for streaming in Class 3 |
| `static async Task Main()` | `asyncio.run(main())` | FastAPI and uvicorn run the loop for you |
| `ConfigureAwait(false)` | (none) not needed | No synchronization context |
| `Task.Result` / `.Wait()` | (avoid) never call `asyncio.run` inside a running loop | |

## `gather` is `Task.WhenAll`

```python
import asyncio
import time


async def fetch_site(site_id: str, delay: float) -> str:
    await asyncio.sleep(delay)            # stands in for an HTTP call to the ACL
    return site_id


async def main() -> None:
    start = time.perf_counter()
    results = await asyncio.gather(fetch_site("SITE-0042", 1.0), fetch_site("SITE-0017", 0.5))
    print(results, f"{time.perf_counter() - start:.1f}s")


asyncio.run(main())
```

```text
['SITE-0042', 'SITE-0017'] 1.0s
```

The total is the slowest call (1.0 s), not the sum (1.5 s). If one call raises, `gather` raises that error. Pass `return_exceptions=True` to get errors back as values in the list instead, like inspecting each `Task` after `WhenAll`.

## Coroutines are cold, tasks are scheduled

```python
import asyncio


async def register(site_id: str) -> str:
    print(f"registering {site_id}")
    await asyncio.sleep(0.1)
    return "WO-000123"


async def main() -> None:
    coro = register("SITE-0042")          # nothing printed yet: the coroutine is paused
    print("created")
    task = asyncio.create_task(register("SITE-0017"))   # scheduled: starts at the next await
    print("task scheduled")
    print(await coro, await task)


asyncio.run(main())
```

```text
created
task scheduled
registering SITE-0042
registering SITE-0017
WO-000123 WO-000123
```

In C#, `RegisterAsync(...)` would have printed straight away. A coroutine you never await never runs, and Python warns: `RuntimeWarning: coroutine 'register' was never awaited`.

## Timeouts and cancellation replace `CancellationToken`

```python
import asyncio


async def slow_acl_call() -> str:
    try:
        await asyncio.sleep(5)            # the ACL is very slow today
        return "WO-000123"
    except asyncio.CancelledError:
        print("cancelled: cleaning up")   # like catching OperationCanceledException
        raise                             # always re-raise CancelledError


async def main() -> None:
    try:
        async with asyncio.timeout(0.5):  # like new CancellationTokenSource(500ms)
            await slow_acl_call()
    except TimeoutError:
        print("gave up after 0.5s")


asyncio.run(main())
```

```text
cancelled: cleaning up
gave up after 0.5s
```

> **Where the analogy breaks:** In .NET you pass a token down, and each method checks it or hands it on. In Python nothing is passed. When the timeout fires, the loop throws `CancelledError` into whatever `await` is running at that moment. Your code only needs `try`/`finally` (or `except CancelledError: … raise`) for cleanup. Swallowing `CancelledError` breaks timeouts, so always re-raise it.

In Class 1, the ACL client uses `httpx` timeouts plus retries. `asyncio.timeout` is the general tool for any group of awaits.

## `to_thread` is `Task.Run`

Some libraries only have blocking functions. Run them in a worker thread so the loop stays free.

```python
import asyncio
import time


def read_legacy_report(site_id: str) -> str:
    """A blocking library call we can't change (think: a sync SDK or a big file)."""
    time.sleep(1.0)
    return f"report for {site_id}"


async def main() -> None:
    start = time.perf_counter()
    report, _ = await asyncio.gather(
        asyncio.to_thread(read_legacy_report, "SITE-0042"),   # like Task.Run(...)
        asyncio.sleep(1.0),                                   # other work keeps running
    )
    print(report, f"{time.perf_counter() - start:.1f}s")


asyncio.run(main())
```

```text
report for SITE-0042 1.0s
```

Each call took 1 second, and the total is still 1 second. Note that you pass the function and its arguments separately: `to_thread(func, arg)`, not `to_thread(func(arg))`.

> **Where the analogy breaks:** For pure-Python CPU work, threads don't truly run in parallel. The interpreter lock (GIL) lets only one thread run Python code at a time. `to_thread` keeps the loop responsive, but it won't make number crunching faster. For heavy CPU work, use a process pool.

## `Semaphore` is `SemaphoreSlim`

Limit how many calls run at once, for example to be kind to the ACL.

```python
import asyncio
import time

limit = asyncio.Semaphore(2)              # like new SemaphoreSlim(2)


async def call_acl(n: int) -> int:
    async with limit:                     # WaitAsync() ... Release(), done for you
        await asyncio.sleep(0.5)
        return n


async def main() -> None:
    start = time.perf_counter()
    results = await asyncio.gather(*(call_acl(n) for n in range(6)))
    print(results, f"{time.perf_counter() - start:.1f}s")   # 6 calls, 2 at a time


asyncio.run(main())
```

```text
[0, 1, 2, 3, 4, 5] 1.5s
```

Six calls, two at a time, half a second each: three rounds, 1.5 seconds. `*(…)` unpacks the generator into separate arguments for `gather`.

## Blocking calls freeze everything

This is the most common async bug for people coming from .NET. `heartbeat()` stands in for every other request the service is handling.

```python
import asyncio
import time

start = time.perf_counter()


def log(msg: str) -> None:
    print(f"{time.perf_counter() - start:4.1f}s  {msg}")


async def heartbeat() -> None:
    """Stands in for every other request the service is handling."""
    for _ in range(4):
        log("heartbeat")
        await asyncio.sleep(0.5)


async def bad_handler() -> None:
    log("bad handler: time.sleep(1.5)")
    time.sleep(1.5)                       # blocks the one and only event-loop thread
    log("bad handler done")


async def good_handler() -> None:
    log("good handler: await asyncio.sleep(1.5)")
    await asyncio.sleep(1.5)              # gives the loop back while waiting
    log("good handler done")


async def main(handler) -> None:
    await asyncio.gather(heartbeat(), handler())


asyncio.run(main(bad_handler))
print("---")
start = time.perf_counter()
asyncio.run(main(good_handler))
```

```text
 0.0s  heartbeat
 0.0s  bad handler: time.sleep(1.5)
 1.5s  bad handler done
 1.5s  heartbeat
 2.0s  heartbeat
 2.5s  heartbeat
---
 0.0s  heartbeat
 0.0s  good handler: await asyncio.sleep(1.5)
 0.5s  heartbeat
 1.0s  heartbeat
 1.5s  good handler done
 1.5s  heartbeat
```

With the bad handler, nothing else ran for 1.5 seconds. In a real service, every technician's request would hang for that long.

**Blocking calls to watch for inside `async def`:**

| Blocking (don't) | Non-blocking (do) |
| --- | --- |
| `time.sleep(1)` | `await asyncio.sleep(1)` |
| `requests.get(url)`, `httpx.get(url)` | `await client.get(url)` with `httpx.AsyncClient` |
| `psycopg.connect(...)` sync driver | the async driver, or `await asyncio.to_thread(...)` |
| a sync SDK call (some AI SDKs) | its async version, or `asyncio.to_thread` |
| big CPU work (hashing a huge file, resizing images) | `asyncio.to_thread`, or a process pool |

> **FastAPI note:** a handler written as plain `def` (not `async def`) runs in a thread pool automatically, so blocking calls there are safe. Inside `async def`, you're on the loop and must not block. Class 1 covers when to pick which.

## Quick rules

1. Every `async def` you call needs an `await` (or `create_task`, or `gather`).
2. Inside `async def`, never call a blocking function directly. Use the async version or `to_thread`.
3. Use `gather` for "all of these", `TaskGroup` for "all of these, and cancel the rest if one fails".
4. Put a timeout on every network wait.
5. Catch `CancelledError` only to clean up, then re-raise it.
