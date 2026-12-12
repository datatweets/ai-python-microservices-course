"""Lab 2.0: search by meaning, from scratch (basics/search.py, basics/pg.py).

The notes and their vectors are real (data/embeddings/), so these tests need no model.
"""

from __future__ import annotations

import numpy as np
import psycopg
import pytest

from basics.notes import load_notes, question_vector
from basics.pg import nearest, save_notes
from basics.search import chunk_text, cosine, keyword_search, semantic_search

pytestmark = pytest.mark.lab2_0

CABINET = "12.1.4.3 Ground connection"  # the note about cabinets and temperature
MODEL_CHART = "1.9 Model chart"


def titles(results: list) -> list[str]:
    return [note.title for _, note in results]


# ---- Step 2.0.1: keyword search ----


def test_keyword_search_counts_shared_words() -> None:
    results = keyword_search("what is PMTE4023", load_notes())
    assert titles(results) == [MODEL_CHART], "Only the model chart has the word PMTE4023"
    assert results[0][0] == 1, "The score is the number of shared words"


def test_keyword_search_keeps_the_best_k_in_order() -> None:
    results = keyword_search("Reference LED off", load_notes(), k=2)
    assert [score for score, _ in results] == [3, 1], "Best first, at most k, no zero scores"
    assert titles(results)[0] == "Work order SR-001007"


# ---- Step 2.0.2: cosine similarity ----


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ([0.6, 0.8], [0.8, 0.6], 0.96),
        ([1, 0], [0, 2], 0.0),
        ([1, 1], [3, 3], 1.0),
        ([1, 0], [-2, 0], -1.0),
    ],
)
def test_cosine(a: list[float], b: list[float], expected: float) -> None:
    result = cosine(np.array(a, dtype=float), np.array(b, dtype=float))
    assert result == pytest.approx(expected), f"cosine({a}, {b}) should be {expected}"
    assert isinstance(result, float), "Return a plain float: float(...)"


# ---- Step 2.0.3: semantic search ----


def test_semantic_search_finds_meaning_without_shared_words() -> None:
    results = semantic_search(question_vector("repeater overheating"), load_notes())
    assert titles(results)[0] == CABINET, "The cabinet note talks about temperature"
    assert len(results) == 3, "k defaults to 3"
    scores = [score for score, _ in results]
    assert scores == sorted(scores, reverse=True), "Best first"
    assert scores[0] == pytest.approx(0.71, abs=0.01)


# ---- Step 2.0.4: chunking ----


def test_chunk_text_overlaps_and_stops_at_the_end() -> None:
    assert chunk_text("abcdefghij", size=4, overlap=1) == ["abcd", "defg", "ghij"]
    assert chunk_text("abcdefghij", size=5, overlap=0) == ["abcde", "fghij"]


def test_chunk_text_short_and_empty_texts() -> None:
    assert chunk_text("abc", size=10, overlap=2) == ["abc"], "A short text is one chunk"
    assert chunk_text("", size=10, overlap=2) == [], "No text, no chunks"


def test_chunk_text_refuses_overlap_as_big_as_size() -> None:
    with pytest.raises(ValueError):
        chunk_text("abcdefghij", size=4, overlap=4)


# ---- Step 2.0.6: the same search in Postgres ----


@pytest.mark.db
def test_nearest_in_postgres_matches_numpy(db_conn: psycopg.Connection) -> None:
    notes = load_notes()
    save_notes(db_conn, notes)
    question = question_vector("repeater overheating")
    in_db = nearest(db_conn, question)
    in_memory = semantic_search(question, notes)
    assert [title for title, _ in in_db] == titles(in_memory), "Same order as numpy"
    assert [score for _, score in in_db] == pytest.approx([s for s, _ in in_memory], abs=1e-4)


@pytest.mark.db
def test_nearest_filters_by_source(db_conn: psycopg.Connection) -> None:
    save_notes(db_conn, load_notes())
    results = nearest(db_conn, question_vector("repeater overheating"), k=5, source="work_order")
    assert len(results) == 3, "Three of the ten notes are work orders"
    assert all(title.startswith("Work order") for title, _ in results)
