"""Lab 4.0, part 3: a tiny answer cache, kept in memory.

It finds a question it has seen before, even with other capitals or spaces (`get`), and a
question that means the same in other words (`similar`). Every answer expires after a time
to live (TTL). This afternoon's Redis cache works the same way.
"""

from __future__ import annotations

import hashlib  # noqa: F401 (used in a TODO)
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache

import numpy as np

from app.paths import find_data_dir


def key(question: str) -> str:
    """The same key for the same question, whatever its capitals and spaces."""
    text = " ".join(question.lower().split())
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@cache
def _vectors() -> dict[str, np.ndarray]:
    path = find_data_dir() / "embeddings" / "query-cache.jsonl"
    rows = map(json.loads, path.read_text(encoding="utf-8").splitlines())
    return {row["query"]: np.asarray(row["embedding"], dtype=np.float32) for row in rows}


def vector_for(question: str) -> np.ndarray:
    """The question's Gemini embedding, from the shipped list. Given code."""
    vectors = _vectors()
    if question not in vectors:
        raise KeyError(f"No shipped vector for {question!r}. Use a question from the workbook.")
    return vectors[question]


def distance(a: str, b: str) -> float:
    """Cosine distance between two questions: 0 is the same meaning. Given code (Day 2).

    The vectors have length 1, so the cosine is just their dot product.
    """
    return 1.0 - float(vector_for(a) @ vector_for(b))


@dataclass(frozen=True)
class Entry:
    """One remembered answer, and the moment it expires (in the clock's seconds)."""

    question: str
    answer: str
    expires: float


class Memo:
    """A small answer cache. `clock` is any function that returns seconds: tests pass their own."""

    def __init__(self, ttl_seconds: float = 3600, clock: Callable[[], float] = time.monotonic):
        self.ttl_seconds = ttl_seconds
        self.clock = clock
        self.entries: dict[str, Entry] = {}

    def put(self, question: str, answer: str) -> None:
        """Remember the answer under the question's key, until now + the TTL."""
        self.entries[key(question)] = Entry(question, answer, self.clock() + self.ttl_seconds)

    def get(self, question: str) -> str | None:
        """The answer to this exact question, or None if it was never stored or has expired."""
        entry = self.entries.get(key(question))
        if entry is None or self.clock() >= entry.expires:
            return None
        return entry.answer

    def similar(self, question: str, threshold: float = 0.12) -> str | None:
        """The answer to the closest stored question, if it's within the threshold."""
        alive = [entry for entry in self.entries.values() if self.clock() < entry.expires]
        if not alive:
            return None
        best = min(alive, key=lambda entry: distance(entry.question, question))
        if distance(best.question, question) > threshold:
            return None
        return best.answer
