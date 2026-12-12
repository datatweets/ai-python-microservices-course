"""Lab 4.3: the Redis semantic cache (app/services/cache.py).

The first tests need no Redis. The ones marked `redis` start a real Redis 8 with
Testcontainers (skipped when Docker is not running).
"""

from __future__ import annotations

import re
from typing import Annotated, Any

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.models.diagnosis import DiagnosisRequest, DiagnosisResponse
from app.rag.pipeline import build_rag_chain
from app.services import cache as cache_module
from app.services.cache import (
    CacheHit,
    SemanticCache,
    answer_with_cache,
    exact_key,
    get_diagnosis_cache,
    get_tenant,
    invalidate,
    open_cache,
)
from app.services.embeddings import QueryVector
from app.services.fake_llm import FakeDiagnosisLLM
from app.services.rag import DiagnosisPipeline, get_diagnosis_pipeline
from tests.fakes import (
    FakeQueryEmbedder,
    StaticRetriever,
    diagnosis_response,
    fan_docs,
    unit_vector,
)

pytestmark = pytest.mark.lab4_3

QUESTION = "The fan module stopped. What should I check first?"
PARAPHRASE = "My fan module has stopped: what do I check first?"


def request(question: str = QUESTION, **changes: Any) -> DiagnosisRequest:
    """A /diagnose request for an SLR 5500 fan problem."""
    return DiagnosisRequest.model_validate({"model": "SLR5500", "question": question, **changes})


def vector(angle: float = 0.0) -> QueryVector:
    """A query vector `angle` degrees from the first axis, in the Gemini space."""
    return QueryVector(unit_vector(angle), "embedding", "precomputed")


# ---- exact_key (no Redis) ----


def test_exact_key_has_version_and_tenant_up_front() -> None:
    key = exact_key(request(), "acme", 7)
    assert re.fullmatch(r"fielddx:cache:v7:acme:[0-9a-f]{64}", key), (
        f"Got {key!r}. Expected f'{{KEY_PREFIX}}:v{{version}}:{{tenant}}:{{sha256 hex}}'"
    )


def test_exact_key_ignores_case_spacing_and_symptom_order() -> None:
    a = exact_key(request("  The fan module STOPPED.  What should I check first?"), "t", 1)
    b = exact_key(request(QUESTION.lower()), "t", 1)
    assert a == b, "Use normalize_question(...): case and extra spaces are not a new question"
    c = exact_key(request(symptoms=["FAN_FAIL", "Status LED amber"]), "t", 1)
    d = exact_key(request(symptoms=["Status LED amber", "FAN_FAIL"]), "t", 1)
    assert c == d, "Use symptoms_key(...): the order of the symptoms does not matter"


def test_exact_key_changes_with_anything_that_changes_the_answer() -> None:
    base = exact_key(request(), "t", 1)
    others = {
        "tenant": exact_key(request(), "other", 1),
        "index version": exact_key(request(), "t", 2),
        "question": exact_key(request("How do I replace a fan module?"), "t", 1),
        "symptoms": exact_key(request(symptoms=["FAN_FAIL"]), "t", 1),
    }
    # The equipment model is part of the key too; with one model in the course (SLR5500)
    # there is no second one to build a request with.
    same = [name for name, key in others.items() if key == base]
    assert not same, f"The key must change when these change: {same}"


# ---- answer_with_cache (a stand-in cache, no Redis) ----


class StubCache:
    """Duck-types DiagnosisCache: a fixed lookup result; remembers what was stored."""

    def __init__(self, hit: CacheHit | None = None) -> None:
        self.hit = hit
        self.stored: list[DiagnosisResponse] = []
        self.miss_status = "miss"

    def lookup(self, req: DiagnosisRequest) -> CacheHit | None:
        return self.hit

    def store(self, req: DiagnosisRequest, response: Any) -> None:
        self.stored.append(response)


def test_answer_with_cache_returns_a_hit_without_running_the_chain() -> None:
    hit = CacheHit("hit-semantic", diagnosis_response(tokens=1800), distance=0.04)

    def compute() -> Any:
        raise AssertionError("A cache hit must not run the RAG chain (that is the point)")

    outcome = answer_with_cache(request(), StubCache(hit), compute)  # type: ignore[arg-type]
    assert outcome.status == "hit-semantic" and outcome.distance == 0.04
    assert outcome.response.usage.cached is True, "Return cached_response(hit): usage.cached"
    assert outcome.response.usage.input_tokens == 0, "A hit spends no tokens"
    assert outcome.saved_tokens == 1900, "saved_tokens = the original input + output tokens"


def test_answer_with_cache_stores_answers_but_not_declines() -> None:
    cache = StubCache()
    outcome = answer_with_cache(request(), cache, diagnosis_response)  # type: ignore[arg-type]
    assert outcome.status == "miss" and len(cache.stored) == 1, "Store a good answer on a miss"
    declined = diagnosis_response(status="insufficient_evidence")
    answer_with_cache(request(), cache, lambda: declined)  # type: ignore[arg-type]
    assert len(cache.stored) == 1, "Check is_cacheable(response): never cache a decline"
    off = StubCache()
    off.miss_status = "bypass"  # what DiagnosisCache says when the cache is off or Redis is down
    outcome = answer_with_cache(request(), off, diagnosis_response)  # type: ignore[arg-type]
    assert outcome.status == "bypass", "Return cache.miss_status, not a hard-coded 'miss'"


# ---- SemanticCache against a real Redis ----


def make_cache(client: Any, tenant: str = "acme", version: int = 1, **kw: Any) -> SemanticCache:
    """A SemanticCache with the course defaults."""
    return SemanticCache(client, tenant=tenant, source_version=version, **kw)


@pytest.mark.redis
def test_store_then_lookup_the_same_question_is_an_exact_hit(redis_client: Any) -> None:
    cache = make_cache(redis_client)
    assert cache.lookup(request(), vector()) is None, "An empty cache has no hit"
    cache.store(request(), vector(), diagnosis_response())
    hit = cache.lookup(request(), vector())
    assert hit is not None and hit.kind == "hit-exact", f"Got {hit}"
    assert hit.response.summary == "Refit the fan module until both tabs snap."


@pytest.mark.redis
def test_a_close_question_is_a_semantic_hit_and_a_far_one_is_not(
    redis_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    dialects: list[int] = []

    class SpyQuery(cache_module.Query):  # records .dialect(...) calls, otherwise a real Query
        def dialect(self, dialect: int) -> Any:
            dialects.append(dialect)
            return super().dialect(dialect)

    monkeypatch.setattr(cache_module, "Query", SpyQuery)
    cache = make_cache(redis_client, threshold=0.12)
    cache.store(request(), vector(0), diagnosis_response())
    near = cache.lookup(request(PARAPHRASE), vector(15))  # cosine distance 0.034
    assert near is not None and near.kind == "hit-semantic", (
        "Search with KNN 1 inside self.prefilter(...) and return the doc within the threshold"
    )
    assert near.distance == pytest.approx(0.034, abs=0.002)
    far = cache.lookup(request("How do I replace a fan module?"), vector(40))  # distance 0.234
    assert far is None, "Distance 0.234 > threshold 0.12: that is a different question"
    assert dialects and set(dialects) == {2}, "KNN queries with $params need .dialect(2)"


@pytest.mark.redis
def test_lookups_never_cross_tenants_or_versions(redis_client: Any) -> None:
    make_cache(redis_client, "acme", 1).store(request(), vector(), diagnosis_response())
    assert make_cache(redis_client, "globex", 1).lookup(request(), vector()) is None, "tenant"
    assert make_cache(redis_client, "acme", 2).lookup(request(), vector()) is None, "version"


@pytest.mark.redis
def test_both_keys_expire(redis_client: Any) -> None:
    make_cache(redis_client, ttl_seconds=120).store(request(), vector(), diagnosis_response())
    keys = sorted(redis_client.scan_iter(match="fielddx:cache:*"))
    assert len(keys) == 2, f"Store the exact string and the :vec hash; found {keys}"
    ttls = [redis_client.ttl(key) for key in keys]
    assert all(0 < ttl <= 120 for ttl in ttls), f"Both keys need the TTL (got {ttls})"


@pytest.mark.redis
def test_invalidate_deletes_one_version_and_keeps_the_others(
    redis_client: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_keys(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("KEYS blocks a big Redis: walk the keys with scan_iter(match=...)")

    monkeypatch.setattr(redis_client, "keys", no_keys)
    for version in (1, 2):
        for tenant in ("acme", "globex"):
            make_cache(redis_client, tenant, version).store(
                request(), vector(), diagnosis_response()
            )
    assert invalidate(redis_client, 1) == 4, "2 tenants x 2 keys of version 1"
    assert make_cache(redis_client, "acme", 1).lookup(request(), vector()) is None
    assert make_cache(redis_client, "acme", 2).lookup(request(), vector()) is not None


# ---- /diagnose with the cache (real Redis, FakeDiagnosisLLM counts model calls) ----


class Index:
    """The pretend knowledge index: just a version number that `make index` would bump."""

    version = 1


@pytest.fixture
def cached_app(app: FastAPI, settings: Settings, redis_client: Any, redis_url: str) -> Any:
    """/diagnose over a fixed retriever, the counting fake LLM and the real Redis cache."""
    llm = FakeDiagnosisLLM(abstain_score_threshold=0.5)
    on = settings.model_copy(update={"cache_enabled": True, "redis_url": redis_url})
    pipeline = DiagnosisPipeline(
        chain=build_rag_chain(StaticRetriever.build(fan_docs()), llm),
        llm=llm,
        settings=on,
        embedder=FakeQueryEmbedder(),  # type: ignore[arg-type]  # a duck-typed fake; "fan ... check" questions get the same vector
        source_version=lambda: Index.version,
    )

    def cache(tenant: Annotated[str, Depends(get_tenant)]) -> Any:
        return open_cache(on, pipeline, tenant, strict=True)  # strict: TODOs are not skipped

    app.dependency_overrides[get_diagnosis_pipeline] = lambda: pipeline
    app.dependency_overrides[get_diagnosis_cache] = cache
    Index.version = 1
    return app, llm


@pytest.mark.redis
def test_a_paraphrased_repeat_question_skips_the_llm(cached_app: Any) -> None:
    app, llm = cached_app
    with TestClient(app) as client:
        first = client.post("/api/v1/diagnose", json={"model": "SLR5500", "question": QUESTION})
        second = client.post("/api/v1/diagnose", json={"model": "SLR5500", "question": PARAPHRASE})
    assert first.status_code == second.status_code == 200, second.text
    assert first.headers["X-Cache"] == "miss" and second.headers["X-Cache"] == "hit-semantic", (
        f"Got {first.headers['X-Cache']} then {second.headers['X-Cache']}"
    )
    assert llm.calls == 1, f"The model ran {llm.calls} times; a paraphrase should be a cache hit"
    body = second.json()
    assert body["usage"]["cached"] is True and body["usage"]["inputTokens"] == 0
    assert int(second.headers["X-Cache-Saved-Tokens"]) > 0
    assert body["steps"] == first.json()["steps"], "Same answer, served from the cache"


@pytest.mark.redis
def test_tenants_do_not_share_cached_answers(cached_app: Any) -> None:
    app, llm = cached_app
    body = {"model": "SLR5500", "question": QUESTION}
    with TestClient(app) as client:
        a = client.post("/api/v1/diagnose", json=body, headers={"X-Tenant-ID": "acme"})
        b = client.post("/api/v1/diagnose", json=body, headers={"X-Tenant-ID": "globex"})
        again = client.post("/api/v1/diagnose", json=body, headers={"X-Tenant-ID": "acme"})
        bad = client.post("/api/v1/diagnose", json=body, headers={"X-Tenant-ID": "acme:*"})
    assert (a.headers["X-Cache"], b.headers["X-Cache"]) == ("miss", "miss"), "No cross-tenant hits"
    assert again.headers["X-Cache"] == "hit-exact" and llm.calls == 2
    assert bad.status_code == 422, "A tenant id with ':' or '*' could reach other keys: reject it"


@pytest.mark.redis
def test_reindexing_makes_old_answers_unreachable(cached_app: Any) -> None:
    app, llm = cached_app
    body = {"model": "SLR5500", "question": QUESTION}
    with TestClient(app) as client:
        assert client.post("/api/v1/diagnose", json=body).headers["X-Cache"] == "miss"
        assert client.post("/api/v1/diagnose", json=body).headers["X-Cache"] == "hit-exact"
        Index.version = 2  # `make index` changed rows: the source version moved on
        after = client.post("/api/v1/diagnose", json=body)
    assert after.headers["X-Cache"] == "miss", "Key and search filter must include the version"
    assert llm.calls == 2
