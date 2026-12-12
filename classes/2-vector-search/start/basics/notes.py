"""Ten notes and their embeddings, for Lab 2.0. Given code: you don't need to change it.

The notes are ten real chunks of today's knowledge index: seven pieces of the SLR 5500
manuals and three old work orders. Their vectors are the real Gemini embeddings that ship
with the course (data/embeddings/), so nothing here calls a model or costs money.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cache

import numpy as np

from app.paths import find_data_dir

# The ten notes, by chunk id, in the order they're listed.
NOTE_IDS = [
    "slr5500-bsim-aa#1-slr-5000-series-repeater-1-9-model-chart#0",
    "slr5000-qsg-2015#3-electrical-connections-3-2-grounding#0",
    "slr5500-bsim-aa#7-slr-5000-series-back-panel-7-2-9-frequency-reference#0",
    "slr5500-bsim-aa#11-slr-5000-series-maintenance-and-disassembly-reassembly-11-2-routine-maintenance#0",
    "slr5500-bsim-aa#11-slr-5000-series-maintenance-and-disassembly-reassembly-11-5-2-4-fan-disassembly#0",
    "slr5500-datasheet-2023#3-receiver-specifications#0",
    "slr5500-bsim-aa#12-slr-5000-series-installation-12-1-4-3-ground-connection#0",
    "wo-sr-001007#work-order-sr-001007#0",
    "wo-sr-001108#work-order-sr-001108#0",
    "wo-sr-001143#work-order-sr-001143#0",
]

# Little words that match almost everything, so keyword search ignores them.
STOPWORDS = frozenset(
    "a an and are at be can do does for from how i in is it my of on or the this to what "  # noqa: SIM905
    "which with".split()
)


@dataclass(frozen=True)
class Note:
    """One note: where it came from, its text, and its embedding (768 numbers)."""

    chunk_id: str
    title: str  # the last part of its section, e.g. "1.9 Model chart"
    source: str  # "manual" or "work_order"
    text: str
    vector: np.ndarray


@cache
def load_notes() -> tuple[Note, ...]:
    """Read the ten notes and their Gemini vectors from data/embeddings/."""
    folder = find_data_dir() / "embeddings"
    lines = (folder / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
    rows = {row["chunk_id"]: (i, row) for i, row in enumerate(map(json.loads, lines))}
    vectors = np.load(folder / "gemini-embedding.npy")
    notes = []
    for chunk_id in NOTE_IDS:
        i, row = rows[chunk_id]
        title = row["section"].split(" > ")[-1]
        notes.append(Note(chunk_id, title, row["source"], row["text"], vectors[i]))
    return tuple(notes)


@cache
def _question_vectors() -> dict[str, np.ndarray]:
    folder = find_data_dir() / "embeddings"
    lines = (folder / "query-cache.jsonl").read_text(encoding="utf-8").splitlines()
    return {
        row["query"]: np.asarray(row["embedding"], dtype=np.float32)
        for row in map(json.loads, lines)
    }


def question_vector(question: str) -> np.ndarray:
    """The Gemini vector of a question. Only the 60 questions shipped with the course work."""
    vectors = _question_vectors()
    if question not in vectors:
        short = sorted(q for q in vectors if len(q) < 40)
        raise KeyError(f"No shipped vector for {question!r}. Try one of: {', '.join(short)}")
    return vectors[question]


def words(text: str) -> set[str]:
    """The lowercase words of a text, without the STOPWORDS. "REF_LOSS" gives {"ref", "loss"}."""
    return {word for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in STOPWORDS}
