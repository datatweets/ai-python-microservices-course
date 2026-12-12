"""Lab 2.4: your first Testcontainers test, against a real pgvector database.

The `db_conn` fixture (tests/conftest.py) starts `pgvector/pgvector:pg17` in Docker once
per test run (like an xUnit collection fixture), creates the schema and empties the table
before each test. Without Docker the test is skipped, not failed.
Run only this file: uv run pytest tests/test_lab2_4_container.py -v
"""

from __future__ import annotations

import psycopg
import pytest

# The names below are used in the TODO (so the starter shows them as unused).
from app.services.retrieval import SearchFilters, semantic_search, upsert_chunks  # noqa: F401
from tests.fakes import TopicEmbedder, index_rows, sample_chunks  # noqa: F401

pytestmark = [pytest.mark.lab2_4, pytest.mark.db]


def test_top_hit_comes_from_the_real_database(db_conn: psycopg.Connection) -> None:
    """Index 5 chunks into a real pgvector, search, and check the top hit."""
    # TODO(lab2.4): Index 5 chunks, search, check the top.
    # Index the five sample chunks, run a semantic search, check the top hit.
    # 1. rows = index_rows(sample_chunks()) and upsert_chunks(db_conn, rows) (assert it returns 5).
    # 2. query = TopicEmbedder().embed_query("temperature too high")
    # 3. hits = semantic_search(db_conn, query, k=3)
    # 4. assert hits[0].doc_id == "slr5500-datasheet-2023" and len(hits) == 3
    # 5. Bonus: with filters=SearchFilters(source="work_order") the top hit is "wo-sr-001037".
    raise NotImplementedError("TODO(lab2.4): Index 5 chunks, search, check the top.")
