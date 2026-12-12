"""Lab 2.0: search ten notes by words, then by meaning. Plain Python and numpy, no database."""

from __future__ import annotations

import numpy as np  # noqa: F401 (used in a TODO)

from basics.notes import Note, words  # noqa: F401 (used in a TODO)


def keyword_search(question: str, notes: tuple[Note, ...], k: int = 3) -> list[tuple[int, Note]]:
    """Rank notes by how many words they share with the question. Best first, at most k.

    A note that shares no word is left out. Notes with the same score keep their order.
    """
    # TODO(lab2.0): Step 2.0.1: score each note by its shared words; keep the best k.
    raise NotImplementedError(
        "TODO(lab2.0): Step 2.0.1: score each note by its shared words; keep the best k."
    )


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine similarity: 1 for the same direction, 0 for unrelated, -1 for opposite."""
    # TODO(lab2.0): Step 2.0.2: the dot product divided by the two lengths.
    raise NotImplementedError(
        "TODO(lab2.0): Step 2.0.2: the dot product divided by the two lengths."
    )


def semantic_search(
    question_vec: np.ndarray, notes: tuple[Note, ...], k: int = 3
) -> list[tuple[float, Note]]:
    """Rank notes by the cosine similarity of their vector with the question's. Best first."""
    # TODO(lab2.0): Step 2.0.3: score every note with cosine; keep the best k.
    raise NotImplementedError(
        "TODO(lab2.0): Step 2.0.3: score every note with cosine; keep the best k."
    )


def chunk_text(text: str, size: int, overlap: int) -> list[str]:
    """Cut text into pieces of at most `size` characters. Each piece after the first starts
    with the last `overlap` characters of the one before. Stop once a piece reaches the end.
    """
    if overlap >= size:
        raise ValueError(f"overlap ({overlap}) must be smaller than size ({size})")
    # TODO(lab2.0): Step 2.0.4: slide a window of `size`, moving `size - overlap` each time.
    raise NotImplementedError(
        "TODO(lab2.0): Step 2.0.4: slide a window of `size`, moving `size - overlap` each time."
    )
