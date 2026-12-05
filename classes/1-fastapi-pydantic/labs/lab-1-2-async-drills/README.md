# Lab 1.2: Async drills

**Goal:** use `gather`, timeouts, `to_thread` and a semaphore, the asyncio versions of `Task.WhenAll`, a timed `CancellationToken`, `Task.Run` and `SemaphoreSlim` · **Time:** 25 min · **Files you'll edit:** `drills/async_drills.py`

## What you'll build

Four small async helpers around a pretend site-status API. `fetch_site_status(site_id, delay)` waits `delay` seconds without blocking, then answers. `slow_checksum(data, seconds)` is a *blocking* function, standing in for a sync library. The tests time your code, so they can tell whether things really ran at the same time.

```python
>>> asyncio.run(fetch_all(["SITE-0001", "SITE-0009"]))
[SiteStatus(site_id='SITE-0001', online=True), SiteStatus(site_id='SITE-0009', online=False)]
```

## Before you start

- [ ] You've read [Lesson 1.3](../../lessons/03-async-python.md) and seen the blocking demo (`uv run python -m drills.blocking_demo`).
- [ ] You're in `classes/1-fastapi-pydantic/start`, with `drills/async_drills.py` open. There are four `TODO(lab1.2)` markers.
- [ ] Lab 1.1 doesn't need to be finished. This lab's tests don't depend on it.

## Steps

### Step 1: `fetch_all` with `asyncio.gather`

Fetch every site's status at the same time, and return the results in the same order as `site_ids`.

Find `# TODO(lab1.2): Run every fetch at once with asyncio.gather.`

<details><summary>Hint</summary>

Build one coroutine per site: `fetch_site_status(site, delay) for site in site_ids`. Pass them to `asyncio.gather` as separate arguments with `*`. `gather` returns them in order, as a list. Awaiting each one in a loop works too, but runs them one by one, and the timing test catches that.
</details>

Check:

```bash
uv run pytest -k fetch_all
```

```text
2 passed, 68 deselected
```

### Step 2: `fetch_with_timeout` with `asyncio.timeout`

Return the site's status, or `None` if it takes longer than `timeout` seconds. Don't wait for the slow call to finish.

Find `# TODO(lab1.2): Return the status, or None after `timeout` seconds.`

<details><summary>Hint</summary>

```python
try:
    async with asyncio.timeout(timeout):
        ...  # await the fetch and return it
except TimeoutError:
    ...
```

Catch `TimeoutError`, not `asyncio.CancelledError`. The `async with` block turns the cancellation into a `TimeoutError` for you.
</details>

Check: `uv run pytest -k fetch_with_timeout` → `2 passed, 68 deselected`

### Step 3: `run_blocking` with `asyncio.to_thread`

Run a blocking function on a worker thread, so the event loop stays free. Three 0.2 s calls run with `gather` must finish in well under 0.6 s.

Find `# TODO(lab1.2): Run func on a worker thread with asyncio.to_thread.`

<details><summary>Hint</summary>

`await asyncio.to_thread(func, *args)`. Pass the function and its arguments separately. `to_thread(func(*args))` would call `func` right away, on the event loop.
</details>

Check: `uv run pytest -k run_blocking` → `2 passed, 68 deselected`

### Step 4: `bounded_gather` with `asyncio.Semaphore`

Run all the jobs, but never more than `limit` at once. Each job is a function that *starts* work when you call it. Results must keep the jobs' order.

Find `# TODO(lab1.2): Limit concurrency with asyncio.Semaphore(limit).`

<details><summary>Hint</summary>

Create **one** `asyncio.Semaphore(limit)` before the jobs start. Write a small inner `async def run_one(job)` that does `async with semaphore:` and then `return await job()`. Gather `run_one(job)` for every job.
</details>

<details><summary>Show the answer</summary>

```python
    semaphore = asyncio.Semaphore(limit)

    async def run_one(job: Callable[[], Awaitable[T]]) -> T:
        async with semaphore:
            return await job()

    return list(await asyncio.gather(*(run_one(job) for job in jobs)))
```
</details>

Check: `uv run pytest -k bounded_gather` → `1 passed, 69 deselected`

## Check your work

```bash
make lab N=2
```

```text
tests/test_lab1_2_async_drills.py .......                                [100%]

======================= 7 passed, 63 deselected in 0.48s =======================
================================= Lab progress =================================
  ✔ Lab 1.2   7/7 passing
```

Now run the blocking demo again and connect each line to a drill:

```bash
uv run python -m drills.blocking_demo
```

## Stretch goals (if you finish early)

- Write `fetch_all_or_none(site_ids, timeout)` that combines Steps 1 and 2: every site at once, and `None` for any site slower than `timeout`.
- Change `bounded_gather` to use `asyncio.TaskGroup`. What changes when one job raises an exception?
- In `fetch_all`, add `return_exceptions=True` to `gather` and make one site raise. What does the result list hold?

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `AssertionError: 10 fetches of 0.1 s took 1.02 s. They ran one by one; use asyncio.gather` | You awaited each fetch in a loop | Build all the coroutines first, then `await asyncio.gather(*coroutines)` |
| `TypeError: unhashable type: 'list'` from `gather` | You passed a list: `gather([...])` | Unpack it: `gather(*[...])` |
| `asyncio.exceptions.CancelledError` in the timeout test | You caught `CancelledError` instead of `TimeoutError`, or caught nothing | `except TimeoutError: return None`, outside the `async with` |
| `AssertionError: 3 blocking calls of 0.2 s took 0.62 s. Use asyncio.to_thread so they overlap` | You called `func(*args)` directly | `return await asyncio.to_thread(func, *args)` |
| `TypeError: 'int' object is not callable` | `to_thread(func(*args))` called `func` too early | `to_thread(func, *args)` |
| `AssertionError: 8 jobs ran at once, but the limit was 3. Use asyncio.Semaphore` | A new semaphore per job, so nothing is shared | Create the semaphore once, before you start the jobs |
| `RuntimeWarning: coroutine '...' was never awaited` | A missing `await` | Add `await` before the call |
