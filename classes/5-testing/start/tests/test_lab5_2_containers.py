"""Lab 5.2 (part 2): retrieval and the cache against REAL pgvector and Redis.

These tests use your session fixtures from tests/containers.py through the given
per-test fixtures `knowledge_db` (an empty knowledge index) and `cache_redis` (an empty
Redis). Without Docker they are skipped, not failed (`make test-all` fails them instead).

Why real containers: a mocked database would happily "find" rows your SQL never matches.
Here the `<=>` operator, the filters and the Redis TTLs run for real.
Run only this file: uv run pytest tests/test_lab5_2_containers.py -v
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

pytestmark = pytest.mark.lab5_2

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
    # TODO(lab5.2): Seed 5 chunks and check the top hit.
    # 1. Seed: upsert_chunks(knowledge_db, index_rows(sample_chunks())) returns 5.
    # 2. Search: semantic_search(knowledge_db, TopicEmbedder().embed_query("fan stopped"), k=3).
    # 3. Assert 3 hits, the top one is "slr5500-bsim-aa" with the "11.6.1.6 Fan installation"
    #    section, and the scores go down (hits sorted by similarity).
    raise NotImplementedError("TODO(lab5.2): Seed 5 chunks and check the top hit.")


@pytest.mark.db
def test_filters_run_in_sql_and_hybrid_finds_exact_codes(
    knowledge_db: psycopg.Connection,
) -> None:
    # TODO(lab5.2): Check the filters and a hybrid search.
    # The version and source filters, then a hybrid search for an exact part number.
    # Seed the 5 chunks again (this test starts from an empty table: that is isolation).
    # - filters=SearchFilters(version="06-23"): only the data sheet chunk.
    # - filters=SearchFilters(source="work_order"): only "wo-sr-001037".
    # - hybrid_search(knowledge_db, "PMTE4023", vector, k=1): the model chart chunk is first,
    #   because the full-text half matches the exact part number.
    raise NotImplementedError("TODO(lab5.2): Check the filters and a hybrid search.")


# ---- Redis ----


@pytest.mark.redis
def test_a_cached_answer_expires_after_its_ttl(cache_redis: Any) -> None:
    # TODO(lab5.2): Store with a 1 s TTL and watch it expire.
    # 1. cache = cache_for(cache_redis, ttl_seconds=1); cache.store(FAN_QUESTION, fan_vector(),
    #    diagnosis_response()); a lookup now is a "hit-exact".
    # 2. Both keys (the answer and its :vec hash) have a TTL: cache_redis.ttl(key) is 0 or 1.
    # 3. Store the same answer for tenant "globex" with the default TTL (an hour).
    # 4. time.sleep(1.5): the 1 s lookup is None, and only globex's 2 keys are left. They
    #    stay in Redis after this test on purpose: Step 10 proves the next test can't see them.
    raise NotImplementedError("TODO(lab5.2): Store with a 1 s TTL and watch it expire.")


@pytest.mark.redis
def test_each_test_starts_with_an_empty_cache_and_tenants_stay_apart(cache_redis: Any) -> None:
    # TODO(lab5.2): Prove isolation per test and per tenant.
    # 1. cache_redis.dbsize() is 0: the `cache_redis` fixture flushed what other tests wrote
    #    (Step 9 left 2 keys that live for an hour).
    # 2. Store the answer for tenant "acme"; tenant "globex" gets None for the same question
    #    and vector, while "acme" gets a hit.
    raise NotImplementedError("TODO(lab5.2): Prove isolation per test and per tenant.")
