"""Trainer demo (Lesson 1.3): what a blocking call does to the event loop.

Run: uv run python -m drills.blocking_demo

A "heartbeat" task prints a tick every 0.1 s. While a handler awaits asyncio.sleep, the
ticks keep coming. While a handler calls time.sleep, the ticks STOP: the single event-loop
thread is stuck, so every other request on the server would be stuck too. asyncio.to_thread
moves the blocking call to a worker thread (like Task.Run) and the ticks come back.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

TICK_SECONDS = 0.1
WORK_SECONDS = 0.5


async def heartbeat(stop: asyncio.Event) -> int:
    """Print a dot every TICK_SECONDS until told to stop. Returns how many ticks happened."""
    ticks = 0
    while not stop.is_set():
        print(".", end="", flush=True)
        ticks += 1
        await asyncio.sleep(TICK_SECONDS)
    return ticks


async def good_handler() -> None:
    """Waits without blocking: other tasks keep running."""
    await asyncio.sleep(WORK_SECONDS)


async def bad_handler() -> None:
    """Blocks the event loop: nothing else can run for WORK_SECONDS."""
    time.sleep(WORK_SECONDS)  # noqa: ASYNC251 -- on purpose, this is the bug we demo


async def fixed_handler() -> None:
    """Same blocking call, moved to a worker thread."""
    await asyncio.to_thread(time.sleep, WORK_SECONDS)


async def run_case(name: str, handler: Callable[[], Awaitable[None]]) -> None:
    """Run one handler next to the heartbeat and report how many ticks got through."""
    stop = asyncio.Event()
    beat = asyncio.create_task(heartbeat(stop))
    await asyncio.sleep(0)  # let the heartbeat start
    started = time.perf_counter()
    await handler()
    stop.set()
    ticks = await beat
    elapsed = time.perf_counter() - started
    expected = int(WORK_SECONDS / TICK_SECONDS)
    print(f"\n{name:<34} {elapsed:.2f}s, {ticks} ticks (about {expected} if the loop was free)")


async def main() -> None:
    """Run the three cases one after another."""
    await run_case("await asyncio.sleep (good)", good_handler)
    await run_case("time.sleep inside async (BAD)", bad_handler)
    await run_case("asyncio.to_thread(time.sleep) (fix)", fixed_handler)


if __name__ == "__main__":
    asyncio.run(main())
