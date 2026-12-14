"""Three small tools from Day 4's Lab 4.0, finished. Given code: you write their tests.

Your tests go in tests/test_lab5_0_first_tests.py. Check them with: make lab N=0
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass

SAMPLE_RATE = 16_000  # samples per second
BYTES_PER_SAMPLE = 2  # PCM16: each sample is 2 bytes


def seconds(pcm: bytes, rate: int = SAMPLE_RATE) -> float:
    """How long mono PCM16 audio lasts. An odd number of bytes can't be PCM16."""
    if len(pcm) % BYTES_PER_SAMPLE:
        raise ValueError(
            f"PCM16 has 2 bytes per sample, so the length must be even: got {len(pcm)}"
        )
    return len(pcm) / BYTES_PER_SAMPLE / rate


def key(question: str) -> str:
    """The same key for the same question, whatever its capitals and spaces."""
    text = " ".join(question.lower().split())
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Entry:
    """One remembered answer, and the moment it expires (in the clock's seconds)."""

    answer: str
    expires: float


class Memo:
    """A small answer cache with a time to live. `clock` returns the time now, in seconds."""

    def __init__(self, ttl_seconds: float = 3600, clock: Callable[[], float] = time.monotonic):
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        self.entries: dict[str, Entry] = {}

    def put(self, question: str, answer: str) -> None:
        """Remember the answer until now + the TTL."""
        self.entries[key(question)] = Entry(answer, self.clock() + self.ttl_seconds)

    def get(self, question: str) -> str | None:
        """The answer, or None if it was never stored or has expired."""
        entry = self.entries.get(key(question))
        if entry is None or self.clock() >= entry.expires:
            return None
        return entry.answer
