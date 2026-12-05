"""Fire many photo uploads at a running API and measure throughput and latency.

The experiment: async helps when you WAIT, not when you COMPUTE.
Start the API first (`make run`), then try both pairs of runs:

1. Fast localhost (the server only computes, almost no waiting):
    uv run python -m scripts.upload_burst --concurrency 1 --total 100
    uv run python -m scripts.upload_burst --concurrency 20 --total 100
   Expect no gain from 20: the uploads just queue up for the same CPU.

2. Slow uplink (a technician on a weak cellular link; the server mostly waits for bytes):
    uv run python -m scripts.upload_burst --slow-uplink-ms 20 --concurrency 1 --total 40
    uv run python -m scripts.upload_burst --slow-uplink-ms 20 --concurrency 20 --total 200
   Expect roughly 20x more requests/s: one event loop overlaps 20 waits at once.
"""

from __future__ import annotations

import argparse
import asyncio
import statistics
import time
import uuid
from collections import Counter
from collections.abc import AsyncIterator
from pathlib import Path

import httpx

DEFAULT_IMAGE = Path("../../../data/samples/rack-photo.png")
UPLINK_CHUNK_BYTES = 4 * 1024  # how much a "slow uplink" sends before pausing
BOUNDARY = "fielddx-upload-burst-boundary"  # separates the parts of a multipart body


def parse_args() -> argparse.Namespace:
    """Read the command-line options."""
    parser = argparse.ArgumentParser(description="Concurrent image upload benchmark")
    parser.add_argument("image", type=Path, nargs="?", default=DEFAULT_IMAGE, help="PNG or JPEG")
    parser.add_argument("--url", default="http://localhost:8000", help="base URL of the API")
    parser.add_argument("--concurrency", type=int, default=10, help="uploads in flight at once")
    parser.add_argument("--total", type=int, default=100, help="uploads to send in total")
    parser.add_argument(
        "--slow-uplink-ms",
        type=int,
        default=0,
        help="pause this long after every 4 KB of upload, like a slow cellular link",
    )
    return parser.parse_args()


async def slow_multipart_body(
    image: bytes, name: str, pause_seconds: float
) -> AsyncIterator[bytes]:
    """Yield a multipart/form-data body a few KB at a time, pausing in between.

    This is the same body httpx builds for `files={"file": ...}`, written out by hand
    so we can control how fast it is sent. The server's UploadFile can't tell the difference.
    """
    yield (
        f"--{BOUNDARY}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{name}"\r\n'
        "Content-Type: image/png\r\n\r\n"
    ).encode()
    for start in range(0, len(image), UPLINK_CHUNK_BYTES):
        yield image[start : start + UPLINK_CHUNK_BYTES]
        await asyncio.sleep(pause_seconds)  # the "radio" is busy; the server just waits
    yield f"\r\n--{BOUNDARY}--\r\n".encode()


async def upload_once(
    client: httpx.AsyncClient, image: bytes, name: str, slow_uplink_ms: int
) -> tuple[int, float]:
    """Send one multipart upload. Returns (status code, seconds it took)."""
    url = f"/api/v1/inspections/{uuid.uuid4()}/images"
    started = time.perf_counter()
    try:
        if slow_uplink_ms > 0:
            body = slow_multipart_body(image, name, slow_uplink_ms / 1000)
            headers = {"Content-Type": f"multipart/form-data; boundary={BOUNDARY}"}
            response = await client.post(url, content=body, headers=headers)
        else:
            response = await client.post(url, files={"file": (name, image, "image/png")})
        status = response.status_code
    except httpx.HTTPError:
        status = 0  # 0 = no answer (connection refused, timeout ...)
    return status, time.perf_counter() - started


async def run_burst(
    args: argparse.Namespace, image: bytes
) -> tuple[list[tuple[int, float]], float]:
    """Send `total` uploads with at most `concurrency` in flight. Returns results and wall time."""
    # A semaphore caps how many uploads run at once (like SemaphoreSlim in .NET).
    semaphore = asyncio.Semaphore(args.concurrency)
    limits = httpx.Limits(max_connections=args.concurrency)

    async with httpx.AsyncClient(base_url=args.url, limits=limits, timeout=30) as client:

        async def one() -> tuple[int, float]:
            async with semaphore:
                return await upload_once(client, image, args.image.name, args.slow_uplink_ms)

        started = time.perf_counter()
        results = await asyncio.gather(*(one() for _ in range(args.total)))
        return list(results), time.perf_counter() - started


def report(
    results: list[tuple[int, float]], wall_seconds: float, concurrency: int, slow_uplink_ms: int
) -> None:
    """Print requests/s, p50 and p95 latency, and how many of each status code."""
    latencies_ms = sorted(seconds * 1000 for _, seconds in results)
    percentiles = statistics.quantiles(latencies_ms, n=100)  # 99 cut points: p1 .. p99
    statuses = Counter(status for status, _ in results)
    uplink = f" slow-uplink={slow_uplink_ms}ms/4KB" if slow_uplink_ms else ""
    print(f"concurrency={concurrency} total={len(results)} wall={wall_seconds:.2f}s{uplink}")
    print(f"  throughput : {len(results) / wall_seconds:.1f} requests/s")
    print(f"  latency    : p50 {percentiles[49]:.1f} ms, p95 {percentiles[94]:.1f} ms")
    print(f"  statuses   : {dict(sorted(statuses.items()))}")


def main() -> int:
    """CLI entry point."""
    args = parse_args()
    if not args.image.exists():
        print(f"No image at {args.image}. Pass a path, e.g. data/samples/rack-photo.png")
        return 1
    image = args.image.read_bytes()
    results, wall_seconds = asyncio.run(run_burst(args, image))
    report(results, wall_seconds, args.concurrency, args.slow_uplink_ms)
    return 0 if all(status == 201 for status, _ in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
