"""Given: retrieval and the cache against REAL pgvector and Redis (Testcontainers).

These tests use your session fixtures from tests/containers.py through the given
per-test fixtures `knowledge_db` (an empty knowledge index) and `cache_redis` (an empty
Redis). Without Docker they are skipped, not failed (`make test-all` fails them instead).

Why real containers: a mocked database would happily "find" rows your SQL never matches.
Here the `<=>` operator, the filters and the Redis TTLs run for real.
Run only this file: uv run pytest tests/test_containers.py -v
"""

from __future__ import annotations

import time  # noqa: F401 (used in a TODO)
from typing import Any

import psycopg
import pytest

from app.models.diagnosis import DiagnosisRequest
from app.services.cache import SemanticCache
from app.services.embeddings import QueryVector
from app.services.retrieval import (  # noqa: F401 (used in a TODO)
    SearchFilters,
    hybrid_search,
    semantic_search,
    upsert_chunks,
)
from tests.fakes import (  # noqa: F401 (used in a TODO)
    TopicEmbedder,
    diagnosis_response,
    index_rows,
    sample_chunks,
    unit_vector,
)

FAN_QUESTION = DiagnosisRequest.model_validate(
    {"model": "SLR5500", "question": "The fan module stopped. What should I check first?"}
)


def cache_for(client: Any, tenant: str = "acme", ttl_seconds: int = 3600) -> SemanticCache:
    """A SemanticCache for one tenant on index version 1."""
    return SemanticCache(client, tenant=tenant, source_version=1, ttl_seconds=ttl_seconds)


def fan_vector() -> QueryVector:
    """A fixed query vector (the cache only needs the same one twice)."""
    return QueryVector(unit_vector(0), "embedding", "precomputed")


# ---- pgvector ----


@pytest.mark.db
def test_seeded_chunks_are_searchable_and_the_top_hit_is_right(
    knowledge_db: psycopg.Connection,
) -> None:
    assert upsert_chunks(knowledge_db, index_rows(sample_chunks())) == 5
    hits = semantic_search(knowledge_db, TopicEmbedder().embed_query("fan stopped"), k=3)
    assert len(hits) == 3
    assert (hits[0].doc_id, hits[0].section) == ("slr5500-bsim-aa", "11.6.1.6 Fan installation")
    scores = [hit.score for hit in hits]
    assert scores == sorted(scores, reverse=True), f"Hits must be best-first, got {scores}"


@pytest.mark.db
def test_filters_run_in_sql_and_hybrid_finds_exact_codes(
    knowledge_db: psycopg.Connection,
) -> None:
    upsert_chunks(knowledge_db, index_rows(sample_chunks()))
    vector = TopicEmbedder().embed_query("reference lost after a storm")
    sheet = semantic_search(knowledge_db, vector, k=5, filters=SearchFilters(version="06-23"))
    assert [hit.doc_id for hit in sheet] == ["slr5500-datasheet-2023"]
    orders = semantic_search(knowledge_db, vector, k=5, filters=SearchFilters(source="work_order"))
    assert [hit.doc_id for hit in orders] == ["wo-sr-001037"]
    code = hybrid_search(knowledge_db, "PMTE4023", TopicEmbedder().embed_query("PMTE4023"), k=1)
    assert code[0].section == "1.9 Model chart", f"Expected the model chart, got {code[0]}"


# ---- Redis ----


@pytest.mark.redis
def test_a_cached_answer_expires_after_its_ttl(cache_redis: Any) -> None:
    cache = cache_for(cache_redis, ttl_seconds=1)
    cache.store(FAN_QUESTION, fan_vector(), diagnosis_response())
    hit = cache.lookup(FAN_QUESTION, fan_vector())
    assert hit is not None and hit.kind == "hit-exact"
    keys = list(cache_redis.scan_iter(match="fielddx:cache:*"))
    assert len(keys) == 2 and all(cache_redis.ttl(key) in (0, 1) for key in keys)
    cache_for(cache_redis, "globex").store(FAN_QUESTION, fan_vector(), diagnosis_response())
    time.sleep(1.5)
    assert cache.lookup(FAN_QUESTION, fan_vector()) is None, "The answer outlived its TTL"
    left = list(cache_redis.scan_iter(match="fielddx:cache:*"))
    assert len(left) == 2 and all(b":globex:" in key for key in left), "Only the 1 s keys expire"


@pytest.mark.redis
def test_each_test_starts_with_an_empty_cache_and_tenants_stay_apart(cache_redis: Any) -> None:
    assert cache_redis.dbsize() == 0, "cache_redis should hand every test an empty Redis"
    cache_for(cache_redis, "acme").store(FAN_QUESTION, fan_vector(), diagnosis_response())
    assert cache_for(cache_redis, "globex").lookup(FAN_QUESTION, fan_vector()) is None
    assert cache_for(cache_redis, "acme").lookup(FAN_QUESTION, fan_vector()) is not None
