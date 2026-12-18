"""Lab 1.2: async drills. asyncio is Python's version of async/await on the .NET thread pool.

Big difference: asyncio runs on ONE thread (the event loop). `await` lets other work run
while you wait for I/O, but a blocking call (time.sleep, heavy CPU, a sync driver) freezes
everything. See drills/blocking_demo.py. Run only these tests with: make lab N=2
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SiteStatus:
    """The (pretend) status of one radio site."""

    site_id: str
    online: bool


async def fetch_site_status(site_id: str, delay: float = 0.05) -> SiteStatus:
    """Pretend to call a remote API: wait `delay` seconds without blocking, then answer."""
    await asyncio.sleep(delay)  # like `await Task.Delay(...)`
    return SiteStatus(site_id=site_id, online=not site_id.endswith("9"))


def slow_checksum(data: bytes, seconds: float = 0.1) -> int:
    """A BLOCKING function (think: a sync library or heavy CPU). Never call it directly in async."""
    time.sleep(seconds)
    return sum(data) % 65_536


# ---- Drill 1: run things at the same time ----


async def fetch_all(site_ids: list[str], delay: float = 0.05) -> list[SiteStatus]:
    """Fetch every site's status concurrently and return the results in the same order."""
    results = await asyncio.gather(*(fetch_site_status(site, delay) for site in site_ids))
    return list(results)


# ---- Drill 2: timeouts ----


async def fetch_with_timeout(
    site_id: str, timeout: float, delay: float = 0.05
) -> SiteStatus | None:
    """Fetch one site's status, or return None if it takes longer than `timeout` seconds."""
    try:
        async with asyncio.timeout(timeout):
            return await fetch_site_status(site_id, delay)
    except TimeoutError:
        return None


# ---- Drill 3: blocking code ----


# [T] is a type parameter, like <T> in C#.
async def run_blocking[T](func: Callable[..., T], *args: Any) -> T:
    """Run a blocking function on a worker thread so the event loop stays free."""
    return await asyncio.to_thread(func, *args)


# ---- Drill 4: limit concurrency ----


async def bounded_gather[T](jobs: list[Callable[[], Awaitable[T]]], limit: int) -> list[T]:
    """Run all jobs, but never more than `limit` at once. Results keep the jobs' order.

    `jobs` are functions that *start* work when called (so nothing runs before we allow it).
    """
    semaphore = asyncio.Semaphore(limit)

    async def run_one(job: Callable[[], Awaitable[T]]) -> T:
        async with semaphore:
            return await job()

    return list(await asyncio.gather(*(run_one(job) for job in jobs)))
