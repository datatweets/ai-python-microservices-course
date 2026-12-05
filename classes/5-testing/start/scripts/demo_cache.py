"""Show the semantic cache: ask a question, then a paraphrase, and compare.

Usage (with the API, Postgres and Redis running):
    uv run python -m scripts.demo_cache

It uses a fresh tenant id each run, so the first request is always a miss.
"""

from __future__ import annotations

import argparse
import time
import uuid

import httpx

QUESTION = (
    "The cooling fan on the amplifier stopped and the front panel shows a blinking red fan "
    "light. What should I check first?"
)
PARAPHRASE = (
    "My amplifier's cooling fan has stopped and the front panel fan light is blinking red. "
    "What do I check first?"
)


def ask(client: httpx.Client, url: str, tenant: str, question: str) -> str | None:
    """One POST /diagnose; print the cache header, latency and tokens. Returns X-Cache."""
    started = time.perf_counter()
    response = client.post(
        url, json={"model": "RX-200", "question": question}, headers={"X-Tenant-ID": tenant}
    )
    ms = (time.perf_counter() - started) * 1000
    body = response.json()
    if response.status_code != 200:
        print(f"✘ {response.status_code}: {body}")
        return None
    usage, headers = body["usage"], response.headers
    print(f"  Q: {question}")
    print(
        f"     X-Cache: {headers.get('X-Cache'):<13} {ms:7.1f} ms   "
        f"tokens {usage['inputTokens']}+{usage['outputTokens']}   cached={usage['cached']}   "
        f"provider={body['provider']}"
    )
    if headers.get("X-Cache-Distance"):
        print(
            f"     X-Cache-Distance: {headers['X-Cache-Distance']}   "
            f"X-Cache-Saved-Tokens: {headers.get('X-Cache-Saved-Tokens')}"
        )
    print(f"     {body['summary'][:110]}")
    return headers.get("X-Cache")


def explain_bypass(client: httpx.Client, server: str) -> None:
    """Print why the cache was skipped: the "cache" line of /health/ready."""
    cache = client.get(f"{server}/health/ready").json().get("checks", {}).get("cache")
    if cache is None:
        print("  ! bypass: the cache is switched off (FIELDASSIST_CACHE_ENABLED=false)")
    elif cache == "ok":
        print("  ! bypass, but Redis is fine: look for cache-skipped (an open TODO) in the API log")
    else:
        print(f'  ! bypass: /health/ready says "cache": "{cache}"')


def main() -> int:
    """Ask twice with a new tenant id: a miss, then a semantic hit."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--server", default="http://localhost:8000")
    parser.add_argument("--tenant", default=f"demo-{uuid.uuid4().hex[:8]}")
    args = parser.parse_args()
    url = f"{args.server}/api/v1/diagnose"
    print(f"Tenant {args.tenant}")
    with httpx.Client(timeout=60) as client:
        if ask(client, url, args.tenant, QUESTION) == "bypass":
            explain_bypass(client, args.server)
        ask(client, url, args.tenant, PARAPHRASE)
        ask(client, url, args.tenant, QUESTION)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
