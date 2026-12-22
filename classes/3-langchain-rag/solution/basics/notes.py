"""Yesterday's ten notes, and yesterday's search by meaning. Given code.

The notes are real chunks of the knowledge index: seven pieces of the SLR 5500 manuals and
three old work orders. `nearest` is the `semantic_search` you wrote in Lab 2.0.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache

import numpy as np

from app.paths import find_data_dir

NOTE_IDS = [
    "slr5500-bsim-aa#1-slr-5000-series-repeater-1-9-model-chart#0",
    "slr5000-qsg-2015#3-electrical-connections-3-2-grounding#0",
    "slr5500-bsim-aa#7-slr-5000-series-back-panel-7-2-9-frequency-reference#0",
    "slr5500-bsim-aa#11-slr-5000-series-maintenance-and-disassembly-reassembly"
    "-11-2-routine-maintenance#0",
    "slr5500-bsim-aa#11-slr-5000-series-maintenance-and-disassembly-reassembly"
    "-11-5-2-4-fan-disassembly#0",
    "slr5500-datasheet-2023#3-receiver-specifications#0",
    "slr5500-bsim-aa#12-slr-5000-series-installation-12-1-4-3-ground-connection#0",
    "wo-sr-001007#work-order-sr-001007#0",
    "wo-sr-001108#work-order-sr-001108#0",
    "wo-sr-001143#work-order-sr-001143#0",
]


@dataclass(frozen=True)
class Note:
    """One note: a short title, its text, and its embedding."""

    title: str
    text: str
    vector: np.ndarray


@cache
def load_notes() -> tuple[Note, ...]:
    """The ten notes with their Gemini vectors, from data/embeddings/."""
    folder = find_data_dir() / "embeddings"
    lines = (folder / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
    rows = {row["chunk_id"]: (i, row) for i, row in enumerate(map(json.loads, lines))}
    vectors = np.load(folder / "gemini-embedding.npy")
    picked = [rows[chunk_id] for chunk_id in NOTE_IDS]
    return tuple(
        Note(row["section"].split(" > ")[-1], row["text"], vectors[i]) for i, row in picked
    )


@cache
def _question_vectors() -> dict[str, np.ndarray]:
    path = find_data_dir() / "embeddings" / "query-cache.jsonl"
    rows = map(json.loads, path.read_text(encoding="utf-8").splitlines())
    return {row["query"]: np.asarray(row["embedding"], dtype=np.float32) for row in rows}


def nearest(question: str, k: int = 3) -> list[Note]:
    """The k notes closest in meaning to the question, best first."""
    vectors = _question_vectors()
    if question not in vectors:
        raise KeyError(f"No shipped vector for {question!r}. Use a question from the workbook.")
    return sorted(load_notes(), key=lambda note: -float(note.vector @ vectors[question]))[:k]
