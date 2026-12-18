"""Lab 1.2: async drills (drills/async_drills.py). Timing checks use generous margins."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from functools import partial

import pytest

from drills.async_drills import (
    SiteStatus,
    bounded_gather,
    fetch_all,
    fetch_with_timeout,
    run_blocking,
    slow_checksum,
)

pytestmark = pytest.mark.lab1_2


async def test_fetch_all_returns_results_in_order() -> None:
    result = await fetch_all(["SITE-0001", "SITE-0002", "SITE-0009"], delay=0.01)
    assert [status.site_id for status in result] == ["SITE-0001", "SITE-0002", "SITE-0009"]
    assert result[2] == SiteStatus("SITE-0009", online=False)


async def test_fetch_all_runs_concurrently() -> None:
    started = time.perf_counter()
    await fetch_all([f"SITE-000{i}" for i in range(10)], delay=0.1)
    elapsed = time.perf_counter() - started
    assert elapsed < 0.5, (
        f"10 fetches of 0.1 s took {elapsed:.2f} s. They ran one by one; use asyncio.gather"
    )


async def test_fetch_with_timeout_returns_status_when_fast() -> None:
    result = await fetch_with_timeout("SITE-0001", timeout=1.0, delay=0.01)
    assert result == SiteStatus("SITE-0001", online=True)


async def test_fetch_with_timeout_returns_none_when_slow() -> None:
    started = time.perf_counter()
    result = await fetch_with_timeout("SITE-0001", timeout=0.05, delay=1.0)
    assert result is None, "A call slower than the timeout should give None"
    assert time.perf_counter() - started < 0.5, "Don't wait for the slow call to finish"


async def test_run_blocking_returns_the_result() -> None:
    assert await run_blocking(slow_checksum, b"\x01\x02\x03", 0.01) == 6


async def test_run_blocking_keeps_the_event_loop_free() -> None:
    started = time.perf_counter()
    await asyncio.gather(*(run_blocking(slow_checksum, b"x", 0.2) for _ in range(3)))
    elapsed = time.perf_counter() - started
    assert elapsed < 0.5, (
        f"3 blocking calls of 0.2 s took {elapsed:.2f} s. Use asyncio.to_thread so they overlap"
    )


async def test_bounded_gather_never_exceeds_the_limit() -> None:
    running = 0
    peak = 0

    async def job(n: int) -> int:
        nonlocal running, peak
        running += 1
        peak = max(peak, running)
        await asyncio.sleep(0.02)
        running -= 1
        return n * 10

    jobs: list[Callable[[], Awaitable[int]]] = [partial(job, n) for n in range(8)]
    results = await bounded_gather(jobs, limit=3)
    assert results == [0, 10, 20, 30, 40, 50, 60, 70], "Results must keep the jobs' order"
    assert peak <= 3, f"{peak} jobs ran at once, but the limit was 3. Use asyncio.Semaphore"
    assert peak == 3, f"Only {peak} job(s) ran at once. Let up to `limit` run together"
