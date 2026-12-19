"""Lab 2.3: the knowledge index in pgvector and POST /api/v1/knowledge/search.

Tests marked `db` start a real pgvector database in Docker (Testcontainers, once per run)
and skip themselves when Docker isn't running. The others need no database: they swap
the search functions for fakes, like a mocked repository in C#.
"""

from __future__ import annotations

from collections.abc import Iterator

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.db.connection import get_db
from app.services import retrieval
from app.services.embeddings import get_query_embedder
from app.services.retrieval import (
    IndexRow,
    SearchFilters,
    SearchHit,
    hybrid_search,
    reciprocal_rank_fusion,
    semantic_search,
    upsert_chunks,
)
from tests.fakes import FakeQueryEmbedder, TopicEmbedder, index_rows, sample_chunks

pytestmark = pytest.mark.lab2_3

SEARCH = "/api/v1/knowledge/search"


def hit(chunk_id: str, score: float = 0.0) -> SearchHit:
    """A minimal search hit."""
    return SearchHit(
        chunk_id, "doc", "manual", "SLR5500", "MN001437A01-AA", "section", "text", score
    )


@pytest.fixture
def indexed(db_conn: psycopg.Connection) -> psycopg.Connection:
    """The database with the five sample chunks in it."""
    upsert_chunks(db_conn, index_rows(sample_chunks()))
    return db_conn


@pytest.fixture
def search_client(app: FastAPI) -> Iterator[tuple[TestClient, FakeQueryEmbedder]]:
    """The app with no database and a fake query embedder."""
    embedder = FakeQueryEmbedder()
    app.dependency_overrides[get_db] = lambda: object()  # the fakes below never touch it
    app.dependency_overrides[get_query_embedder] = lambda: embedder
    with TestClient(app) as client:
        yield client, embedder


# ---- No database needed ----


def test_rrf_rewards_chunks_found_by_both_searches() -> None:
    semantic = [hit("a"), hit("b"), hit("c")]
    lexical = [hit("c"), hit("d")]
    fused = reciprocal_rank_fusion([semantic, lexical], k=60)
    assert fused[0].chunk_id == "c", "c is in both lists, so it should win"
    assert fused[0].score == pytest.approx(1 / 63 + 1 / 61), (
        "score = sum of 1 / (k + rank), rank from 1"
    )
    assert {h.chunk_id for h in fused} == {"a", "b", "c", "d"}, "Keep every chunk from every list"
    assert reciprocal_rank_fusion([[hit("b")], [hit("a")]])[0].chunk_id == "a", (
        "Ties: sort by chunk_id"
    )


def test_search_endpoint_hybrid_is_the_default(
    search_client: tuple[TestClient, FakeQueryEmbedder], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, embedder = search_client
    calls: list[dict] = []

    def fake_hybrid(conn, query_text, query_vec, *, k, filters, column):  # noqa: ANN001, ANN202
        calls.append({"query": query_text, "k": k, "filters": filters, "column": column})
        return [hit("slr5500-bsim-aa#11-6#0", 0.0328)]

    monkeypatch.setattr(retrieval, "hybrid_search", fake_hybrid)
    response = client.post(SEARCH, json={"query": "  Fan alarm  "})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["query"] == "Fan alarm" and body["embeddingMode"] == "precomputed"
    assert body["results"][0] == {
        "chunkId": "slr5500-bsim-aa#11-6#0",
        "docId": "doc",
        "source": "manual",
        "model": "SLR5500",
        "version": "MN001437A01-AA",
        "section": "section",
        "score": 0.0328,
        "text": "text",
    }, "Return camelCase KnowledgeHit objects"
    assert calls == [
        {"query": "Fan alarm", "k": 5, "filters": SearchFilters(), "column": "embedding"}
    ]
    assert embedder.queries == ["Fan alarm"]


def test_search_endpoint_semantic_mode_passes_filters_and_column(
    app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    embedder = FakeQueryEmbedder(mode="local-fallback", column="embedding_local")
    app.dependency_overrides[get_db] = lambda: object()
    app.dependency_overrides[get_query_embedder] = lambda: embedder
    seen: dict = {}

    def fake_semantic(conn, query_vec, *, k, filters, column):  # noqa: ANN001, ANN202
        seen.update(k=k, filters=filters, column=column)
        return []

    monkeypatch.setattr(retrieval, "semantic_search", fake_semantic)
    body = {
        "query": "fan noise",
        "k": 3,
        "mode": "semantic",
        "filters": {"model": "SLR5500", "source": "manual"},
    }
    with TestClient(app) as client:
        response = client.post(SEARCH, json=body)
    assert response.status_code == 200, response.text
    assert response.json() == {
        "query": "fan noise",
        "embeddingMode": "local-fallback",
        "results": [],
    }
    assert seen == {
        "k": 3,
        "filters": SearchFilters(model="SLR5500", source="manual"),
        "column": "embedding_local",
    }


def test_search_endpoint_validates_the_request(
    search_client: tuple[TestClient, FakeQueryEmbedder],
) -> None:
    client, _ = search_client
    for bad in [
        {"query": "ab"},
        {"query": "fan", "k": 0},
        {"query": "fan", "k": 21},
        {"query": "fan", "mode": "fuzzy"},
        {"query": "fan", "filters": {"source": "email"}},
    ]:
        response = client.post(SEARCH, json=bad)
        assert response.status_code == 422, f"{bad} should be rejected with 422 ProblemDetails"
        assert response.headers["content-type"] == "application/problem+json"


def test_search_without_a_database_is_a_503_problem(app: FastAPI) -> None:
    from app.config import Settings, get_settings

    broken = Settings(
        _env_file=None, environment="test", database_url="postgresql://x:y@127.0.0.1:1/none"
    )  # type: ignore[call-arg]
    app.dependency_overrides[get_settings] = lambda: broken
    app.dependency_overrides[get_query_embedder] = lambda: FakeQueryEmbedder()
    with TestClient(app) as client:
        response = client.post(SEARCH, json={"query": "PA fan alarm"})
    assert response.status_code == 503
    assert response.json()["type"].endswith("/upstream-unavailable")


# ---- Real pgvector database ----


@pytest.mark.db
def test_upsert_inserts_then_updates_in_place(db_conn: psycopg.Connection) -> None:
    rows = index_rows(sample_chunks())
    assert upsert_chunks(db_conn, rows) == 5
    changed = rows[0].chunk.model_copy(update={"text": "Fan stopped: replace the fan."})
    upsert_chunks(
        db_conn, [IndexRow(changed, "new-hash", rows[0].embedding, rows[0].embedding_local, "x")]
    )
    row = db_conn.execute(
        "SELECT count(*) OVER (), text, content_hash FROM knowledge_chunks WHERE chunk_id = %s",
        [rows[0].chunk.chunk_id],
    ).fetchone()
    assert row is not None, "The updated chunk is missing"
    count, text, digest = row
    assert (count, text, digest) == (1, "Fan stopped: replace the fan.", "new-hash"), (
        "Same chunk_id again must UPDATE the row (ON CONFLICT ... DO UPDATE), not add one"
    )
    total = db_conn.execute("SELECT count(*) FROM knowledge_chunks").fetchone()
    assert total is not None and total[0] == 5
    assert upsert_chunks(db_conn, []) == 0, "Nothing to write -> return 0"


@pytest.mark.db
def test_semantic_search_ranks_by_cosine_similarity(indexed: psycopg.Connection) -> None:
    query = TopicEmbedder().embed_query("fan fan")
    hits = semantic_search(indexed, query, k=3)
    assert len(hits) == 3, "LIMIT k"
    assert hits[0].doc_id == "slr5500-bsim-aa" and hits[0].section == "11.6.1.6 Fan installation"
    assert hits[0].score == pytest.approx(1.0, abs=0.01), "score = 1 - (embedding <=> query)"
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True), "Best first"


@pytest.mark.db
def test_semantic_search_applies_filters_and_column(indexed: psycopg.Connection) -> None:
    query = TopicEmbedder().embed_query("reference")
    datasheet = semantic_search(indexed, query, k=5, filters=SearchFilters(version="06-23"))
    assert [h.doc_id for h in datasheet] == ["slr5500-datasheet-2023"], "version= filters too"
    assert semantic_search(indexed, query, k=5, filters=SearchFilters(model="SLR8000")) == []
    orders = semantic_search(indexed, query, k=5, filters=SearchFilters(source="work_order"))
    assert [h.doc_id for h in orders] == ["wo-sr-001037"]
    local = semantic_search(indexed, query, k=1, column="embedding_local")
    assert local[0].doc_id == "wo-sr-001037", "column= picks which vector column to search"


@pytest.mark.db
def test_hybrid_search_finds_exact_codes_and_meaning(indexed: psycopg.Connection) -> None:
    query_text = "Which kit is PMTE4023?"
    hits = hybrid_search(indexed, query_text, TopicEmbedder().embed_query(query_text), k=3)
    assert hits[0].section == "1.9 Model chart", "Full-text search finds the exact part PMTE4023"
    assert hits[0].score == pytest.approx(1 / 61 + 1 / 61, rel=0.3), "Hybrid scores are RRF scores"
    assert len(hits) == 3


@pytest.mark.db
def test_search_endpoint_against_a_real_database(
    app: FastAPI, pgvector_url: str, indexed: psycopg.Connection
) -> None:
    from app.config import Settings, get_settings

    settings = Settings(_env_file=None, environment="test", database_url=pgvector_url)  # type: ignore[call-arg]
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_query_embedder] = lambda: FakeQueryEmbedder()
    with TestClient(app) as client:
        response = client.post(
            SEARCH,
            json={
                "query": "power low after storm",
                "mode": "semantic",
                "filters": {"source": "manual"},
            },
        )
    assert response.status_code == 200, response.text
    results = response.json()["results"]
    assert results[0]["section"] == "1.7 Basic troubleshooting"
    assert {r["source"] for r in results} == {"manual"}


@pytest.mark.db
def test_local_only_index_searches_the_local_column(
    db_conn: psycopg.Connection, settings: Settings
) -> None:
    from dataclasses import replace

    from app.services.embeddings import get_query_embedder as real_get_query_embedder

    local_only = [replace(row, embedding=None) for row in index_rows(sample_chunks())]
    upsert_chunks(db_conn, local_only)
    embedder = real_get_query_embedder(settings, db_conn)
    qv = embedder.embed_query("PA fan alarm")
    assert (qv.column, qv.mode) == ("embedding_local", "local"), (
        "No Gemini vectors in the index (make index EMBEDDER=local): search the local column"
    )


# ---- /health/ready checks the database too (given code) ----


def test_ready_reports_the_database(app: FastAPI) -> None:
    from app.api.health import get_db_ping

    app.dependency_overrides[get_db_ping] = lambda: lambda url: True
    with TestClient(app) as client:
        response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"acl": "skipped", "db": "ok"}}


def test_ready_is_degraded_without_a_database(app: FastAPI) -> None:
    from app.api.health import get_db_ping

    app.dependency_overrides[get_db_ping] = lambda: lambda url: False
    with TestClient(app) as client:
        response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json()["checks"]["db"] == "fail"
