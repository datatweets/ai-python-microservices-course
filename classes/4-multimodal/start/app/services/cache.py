"""A Redis semantic cache in front of POST /api/v1/diagnose.

Why: the same question comes back again and again (every technician at every SLR 5500
with a fan alarm). Each repeat costs about 2 000 tokens and a second or two. A cache
answers it in milliseconds for free, but only when that is SAFE.

    request -> exact key?      same tenant, index version, model, symptoms and question
                               (after lower-casing and squeezing spaces)        hit-exact
            -> semantic KNN?   the nearest cached question by meaning, within the same
                               tenant, version, model, symptoms and vector space,
                               at cosine distance <= cache_semantic_threshold   hit-semantic
            -> miss:           run the RAG chain, store the answer with a TTL   miss

Safety rules, and where they live:
- Tenant isolation: the tenant is part of every key and a TAG filter on every search.
- Source-version isolation: re-indexing (`make index`) bumps the index version; entries
  of older versions are never searched again, and `make cache-invalidate` deletes them.
- Only good answers are stored (`is_cacheable`): no declines, no fake fallbacks.
- Everything expires (TTL), so a stale answer can't live forever.

Storage in Redis (one entry = two keys, same prefix):
    fielddx:cache:v{version}:{tenant}:{sha256}        string: the response JSON (exact)
    fielddx:cache:v{version}:{tenant}:{sha256}:vec    hash: tags, embedding, response (KNN)
The hash keys are indexed by the Redis 8 Query Engine (FT.CREATE ... HNSW, COSINE, 768).

Threshold: 0.12 cosine distance (similarity >= 0.88) with the shipped Gemini query
vectors, measured on the course data (data/embeddings/query-cache.jsonl):
    typed paraphrases of a golden question          0.016 - 0.018
    clean voice transcripts vs the typed question    0.001 - 0.012
    a spoken rewording of g12 (same intent)          0.108 (a hit is right)
    the misheard noisy clip vs g13                   0.140 (a miss: it gets its own answer)
    the closest two DIFFERENT golden questions        0.283
Local (bag-of-words) vectors live in their own "space" and only match near-identical
wording at this threshold, which is the safe direction.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import time
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Annotated, Any, Literal

import numpy as np
import redis
from fastapi import Depends
from redis.commands.search.field import Field, TagField, VectorField
from redis.commands.search.index_definition import IndexDefinition, IndexType
from redis.commands.search.query import Query
from starlette.requests import HTTPConnection

from app.config import Settings, get_settings
from app.errors import AppError, ValidationFailedError
from app.logging import get_logger
from app.models.diagnosis import DiagnosisRequest, DiagnosisResponse, Usage
from app.models.multimodal import CacheStatus
from app.services.embeddings import QueryEmbedder, QueryVector
from app.services.rag import DiagnosisPipeline, build_pipeline, get_diagnosis_pipeline

logger = get_logger(__name__)

KEY_PREFIX = "fielddx:cache"
INDEX_NAME = "fielddx-cache-idx"
DEFAULT_TENANT = "default"
TENANT_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
REDIS_TIMEOUT_SECONDS = 0.5  # a cache must never make a request slow
RETRY_REDIS_AFTER_SECONDS = 15.0
NOT_CACHEABLE_WARNINGS = ("recording-miss", "model-output-invalid", "guardrail-skipped")


# ---- Given: small helpers ----


def normalize_question(text: str) -> str:
    """Lower case, single spaces, trimmed: "  Fan  STOPPED " -> "fan stopped"."""
    return " ".join(text.lower().split())


def symptoms_key(symptoms: Sequence[str]) -> str:
    """The symptoms as one short, order-independent tag ("none" when there are none)."""
    cleaned = sorted(normalize_question(symptom) for symptom in symptoms)
    if not cleaned:
        return "none"
    return hashlib.sha256("\n".join(cleaned).encode()).hexdigest()[:16]


def escape_tag(value: str) -> str:
    """Escape a TAG value for a search query: site-42 -> site\\-42 ('-' is an operator)."""
    return re.sub(r"([^A-Za-z0-9_])", r"\\\1", value)


def vector_bytes(vector: Any) -> bytes:
    """A vector as the raw float32 bytes Redis stores and searches with."""
    return np.asarray(vector, dtype=np.float32).tobytes()


def space_of(embedding: QueryVector) -> str:
    """Which vector space an embedding lives in. Never compare Gemini with local vectors."""
    return "gemini" if embedding.column == "embedding" else "local"


def ensure_index(client: redis.Redis, dim: int = 768) -> None:
    """Create the search index once (FT.CREATE). Redis indexes matching hashes by itself."""
    try:
        client.ft(INDEX_NAME).info()
        return
    except redis.ResponseError:
        pass  # "Unknown index name": create it
    schema: list[Field] = [
        TagField("tenant"),
        TagField("version"),
        TagField("model"),
        TagField("symptoms"),
        TagField("space"),
        VectorField(
            "embedding", "HNSW", {"TYPE": "FLOAT32", "DIM": dim, "DISTANCE_METRIC": "COSINE"}
        ),
    ]
    definition = IndexDefinition(prefix=[f"{KEY_PREFIX}:"], index_type=IndexType.HASH)
    try:
        client.ft(INDEX_NAME).create_index(schema, definition=definition)
    except redis.ResponseError as exc:
        if "already exists" not in str(exc):  # another worker won the race: fine
            raise


@dataclass
class CacheHit:
    """A cached answer we found, and how."""

    kind: Literal["hit-exact", "hit-semantic"]
    response: DiagnosisResponse  # the response as it was stored (original usage)
    distance: float | None = None  # cosine distance, for semantic hits

    @property
    def saved_tokens(self) -> int:
        """Tokens the original answer cost, and this hit did not."""
        return self.response.usage.input_tokens + self.response.usage.output_tokens


@dataclass
class CacheOutcome:
    """What /diagnose returns, plus the X-Cache status for the header."""

    response: DiagnosisResponse
    status: CacheStatus
    distance: float | None = None
    saved_tokens: int = 0


def is_cacheable(response: DiagnosisResponse) -> bool:
    """Store only real, answered, checked responses (no declines, misses or skipped checks)."""
    if response.status != "answered" or response.usage.cached:
        return False
    return not any(w.startswith(NOT_CACHEABLE_WARNINGS) for w in response.warnings)


def cached_response(hit: CacheHit) -> DiagnosisResponse:
    """The stored answer as a fresh response: new id, zero tokens, usage.cached = true."""
    warnings = list(hit.response.warnings)
    if hit.kind == "hit-semantic" and hit.distance is not None:
        warnings.append(
            f"cache: reused the answer to a similar question (distance {hit.distance:.3f})"
        )
    return hit.response.model_copy(
        update={"answer_id": str(uuid.uuid4()), "usage": Usage(cached=True), "warnings": warnings}
    )


# ---- Lab 4.3 ----


def exact_key(req: DiagnosisRequest, tenant: str, source_version: int) -> str:
    """The Redis key for exactly this question: same tenant, index version, model, symptoms."""
    # TODO(lab4.3): Build the exact-match key.
    # Fingerprint the question: the model's value, normalize_question(...) of the question
    # and symptoms_key(...) of the symptoms, joined by "\n". Hash it with sha256 (hex).
    # Return f"{KEY_PREFIX}:v{source_version}:{tenant}:{digest}". The version and tenant
    # come first, so one SCAN pattern finds every key of a version (see invalidate).
    raise NotImplementedError("TODO(lab4.3): Build the exact-match key.")


class SemanticCache:
    """Exact and semantic lookups for ONE tenant and ONE index version."""

    def __init__(
        self,
        client: redis.Redis,
        *,
        tenant: str,
        source_version: int,
        ttl_seconds: int = 3600,
        threshold: float = 0.12,
    ) -> None:
        self.client = client
        self.tenant = tenant
        self.source_version = source_version
        self.ttl_seconds = ttl_seconds
        self.threshold = threshold

    def prefilter(self, req: DiagnosisRequest, embedding: QueryVector) -> str:
        """Given: the TAG filter that keeps a KNN search inside this tenant, version, etc."""
        tags = {
            "tenant": self.tenant,
            "version": str(self.source_version),
            "model": req.model.value,
            "symptoms": symptoms_key(req.symptoms),
            "space": space_of(embedding),
        }
        return "(" + " ".join(f"@{name}:{{{escape_tag(v)}}}" for name, v in tags.items()) + ")"

    def nearest(self, req: DiagnosisRequest, embedding: QueryVector) -> tuple[str, float] | None:
        """Given: the stored answer whose question is nearest to this one, and its distance.

        A Redis Query Engine KNN 1 search, inside this tenant's prefilter. None if the cache
        holds no question in the same filter.
        """
        query = (
            Query(f"{self.prefilter(req, embedding)}=>[KNN 1 @embedding $vec AS distance]")
            .return_fields("response", "distance")
            .dialect(2)  # dialect 2 is needed for the $vec parameter
        )
        result = self.client.ft(INDEX_NAME).search(
            query, query_params={"vec": vector_bytes(embedding.vector)}
        )
        if not result.docs:
            return None
        doc = result.docs[0]
        return doc.response, float(doc.distance)

    def index_fields(
        self, req: DiagnosisRequest, embedding: QueryVector, payload: str
    ) -> dict[str, Any]:
        """Given: the fields of the searchable hash (the index reads these names)."""
        return {
            "tenant": self.tenant,
            "version": str(self.source_version),
            "model": req.model.value,
            "symptoms": symptoms_key(req.symptoms),
            "space": space_of(embedding),
            "embedding": vector_bytes(embedding.vector),
            "question": req.question,
            "response": payload,
        }

    def lookup(self, req: DiagnosisRequest, embedding: QueryVector) -> CacheHit | None:
        """An exact hit, else the nearest cached question within the threshold, else None."""
        # TODO(lab4.3): Look up the exact key first, then the nearest question.
        # 1. A response JSON under the exact key (with self.tenant and self.source_version)?
        #    Return CacheHit("hit-exact", <that JSON parsed as a DiagnosisResponse>).
        # 2. Else ask self.nearest(req, embedding) for the nearest stored question.
        # 3. Nothing, or its distance is above self.threshold: return None.
        #    Else return CacheHit("hit-semantic", <the parsed response>, distance).
        raise NotImplementedError(
            "TODO(lab4.3): Look up the exact key first, then the nearest question."
        )

    def store(
        self, req: DiagnosisRequest, embedding: QueryVector, response: DiagnosisResponse
    ) -> None:
        """Save the answer twice (exact string + searchable hash), both with the TTL."""
        # TODO(lab4.3): Write both keys in one pipeline, each with the TTL.
        # In ONE Redis pipeline (one round trip):
        #   - the response JSON under the exact key, expiring after self.ttl_seconds;
        #   - a hash under f"{key}:vec" with self.index_fields(req, embedding, the same JSON);
        #   - the same TTL on the hash (hset can't set one).
        raise NotImplementedError(
            "TODO(lab4.3): Write both keys in one pipeline, each with the TTL."
        )


def invalidate(client: redis.Redis, source_version: int) -> int:
    """Delete every cache entry of one index version (all tenants). Returns keys deleted."""
    # TODO(lab4.3): Delete all keys of this version and count them.
    # Walk the keys that match f"{KEY_PREFIX}:v{source_version}:*" with scan_iter (it never
    # blocks Redis the way KEYS does), delete each with unlink (it returns 1), and return the
    # total.
    raise NotImplementedError("TODO(lab4.3): Delete all keys of this version and count them.")


def answer_with_cache(
    request: DiagnosisRequest, cache: DiagnosisCache, compute: Callable[[], DiagnosisResponse]
) -> CacheOutcome:
    """The cache in front of the RAG chain: a hit skips the model, a miss stores the answer."""
    # TODO(lab4.3): Wire the cache around compute() (which runs the RAG chain).
    # 1. A hit from cache.lookup? Return its CacheOutcome: cached_response(hit) (zero tokens,
    #    usage.cached = true), with the hit's kind, distance and saved tokens.
    # 2. A miss: compute() the answer, and store it only if is_cacheable (never a decline).
    # 3. Return the response with cache.miss_status ("miss", or "bypass" when the cache is off).
    raise NotImplementedError(
        "TODO(lab4.3): Wire the cache around compute() (which runs the RAG chain)."
    )


# ---- Given: the per-request cache object, Redis connection and FastAPI wiring ----


@dataclass
class DiagnosisCache:
    """The cache as one request sees it. It never breaks a request: problems mean bypass.

    `semantic` is None when the cache is off or Redis is down. `strict=True` (tests) lets
    a TODO's NotImplementedError through instead of quietly bypassing the cache.
    """

    semantic: SemanticCache | None = None
    embedder: QueryEmbedder | None = None
    reason: str = ""
    strict: bool = False
    index_dim: int = 768
    _embedding: QueryVector | None = None

    @property
    def miss_status(self) -> CacheStatus:
        """ "miss" when the cache is working, "bypass" when it is off or broken."""
        return "miss" if self.semantic is not None else "bypass"

    def embedding_for(self, request: DiagnosisRequest) -> QueryVector:
        """Embed the question once per request (lookup and store share it)."""
        if self._embedding is None:
            assert self.embedder is not None
            self._embedding = self.embedder.embed_query(" ".join(request.question.split()))
        return self._embedding

    def lookup(self, request: DiagnosisRequest) -> CacheHit | None:
        """SemanticCache.lookup, made safe: any problem turns the cache off for this request."""
        if self.semantic is None or self.embedder is None:
            return None
        return self._safely(lambda: self.semantic.lookup(request, self.embedding_for(request)))  # type: ignore[union-attr]

    def store(self, request: DiagnosisRequest, response: DiagnosisResponse) -> None:
        """SemanticCache.store, made safe."""
        if self.semantic is None or self.embedder is None:
            return
        self._safely(lambda: self.semantic.store(request, self.embedding_for(request), response))  # type: ignore[union-attr]

    def _safely(self, action: Callable[[], Any], retried: bool = False) -> Any:
        try:
            return action()
        except NotImplementedError as exc:
            if self.strict:
                raise
            self.bypass(f"cache-skipped: {exc}")
        except redis.ResponseError as exc:
            if "no such index" in str(exc).lower() and self.semantic and not retried:
                # Our Redis keeps nothing on disk: after a restart it is empty, index too.
                logger.info("Redis lost the cache index (restarted?); creating it again")
                ensure_index(self.semantic.client, self.index_dim)
                return self._safely(action, retried=True)
            mark_redis_down(self.semantic.client if self.semantic else None, exc)
            self.bypass(f"cache-unavailable: Redis failed ({type(exc).__name__})")
        except redis.RedisError as exc:
            mark_redis_down(self.semantic.client if self.semantic else None, exc)
            self.bypass(f"cache-unavailable: Redis failed ({type(exc).__name__})")
        except AppError as exc:  # e.g. the embedding service in gemini mode
            self.bypass(f"cache-unavailable: {exc.detail}")
        return None

    def bypass(self, reason: str) -> None:
        """Turn the cache off for the rest of this request, and say why in the log."""
        logger.warning(reason)
        self.semantic, self.reason = None, reason


def run_with_cache(
    request: DiagnosisRequest, cache: DiagnosisCache, compute: Callable[[], DiagnosisResponse]
) -> CacheOutcome:
    """answer_with_cache, or (while Lab 4.3 is not done) the plain chain with X-Cache: bypass."""
    try:
        return answer_with_cache(request, cache, compute)
    except NotImplementedError as exc:
        if cache.strict or "TODO(lab4.3)" not in str(exc):
            raise
        logger.warning(f"cache-skipped: {exc}")
        return CacheOutcome(compute(), "bypass")


_clients: dict[str, redis.Redis] = {}
_down_until: dict[str, float] = {}
_problems: dict[str, str] = {}  # url -> why the cache is off, e.g. "Redis 7.2.5 lacks ..."
REDIS_FIX = "use make redis-up"


def query_engine_problem(client: redis.Redis) -> str | None:
    """None if this Redis can do vector search; else e.g. "Redis 7.2.5 lacks vector search".

    The cache needs the Query Engine (FT.CREATE, FT.SEARCH), built into Redis 8. An older
    Redis (for example one installed on a laptop) answers PING but not FT.* commands.
    """
    try:
        client.execute_command("FT._LIST")
        return None
    except redis.ResponseError:  # "unknown command 'FT._LIST'"
        version = client.info("server").get("redis_version", "unknown")
        return f"Redis {version} lacks vector search"


def connect_problem(client: redis.Redis, dim: int) -> str | None:
    """None when this Redis can hold the cache (and its index exists); else a short reason."""
    try:
        problem = query_engine_problem(client)
        if problem is None:
            ensure_index(client, dim)
        return problem
    except redis.RedisError as exc:
        return f"Redis not reachable ({type(exc).__name__})"


def set_problem(url: str, problem: str) -> None:
    """Remember why the cache is off for this URL, and log it once (not on every request)."""
    _down_until[url] = time.monotonic() + RETRY_REDIS_AFTER_SECONDS
    if _problems.get(url) != problem:
        hint = old_redis_hint(problem)
        logger.warning(f"Cache off (X-Cache: bypass): {problem} at {url}; {REDIS_FIX}.{hint}")
    _problems[url] = problem


def old_redis_hint(problem: str) -> str:
    """The extra advice for "Redis 7.x lacks vector search" (empty for other problems)."""
    if "lacks vector search" not in problem:
        return ""
    return (
        " Point FIELDASSIST_REDIS_URL at the course's Redis 8, redis://redis:6379/0"
        " (the Dev Container sets it), and restart it: make redis-down && make redis-up."
    )


def redis_client(settings: Settings) -> redis.Redis | None:
    """One Redis client per URL, checked and with the index created. None while unusable."""
    url = settings.redis_url
    if time.monotonic() < _down_until.get(url, 0.0):
        return None
    client = _clients.get(url)
    if client is None:
        client = redis.Redis.from_url(
            url, socket_timeout=REDIS_TIMEOUT_SECONDS, socket_connect_timeout=REDIS_TIMEOUT_SECONDS
        )
        problem = connect_problem(client, settings.embedding_dim)
        if problem is not None:
            client.close()
            set_problem(url, problem)
            return None
        if _problems.pop(url, None):
            logger.info(f"Redis at {url} works again; cache on")
        _clients[url] = client
    return client


def mark_redis_down(client: redis.Redis | None, exc: Exception) -> None:
    """Stop using a Redis that just failed, and try again in a few seconds."""
    for url, known in list(_clients.items()):
        if known is client:
            _clients.pop(url)
            set_problem(url, f"Redis not reachable ({type(exc).__name__})")


def cache_check(settings: Settings) -> str | None:
    """The cache's /health/ready entry: "ok", "fail: <why>, use make redis-up", or None (off)."""
    if not settings.cache_enabled:
        return None
    client = redis_client(settings)
    if client is not None:
        try:
            client.ping()
            return "ok"
        except redis.RedisError as exc:
            mark_redis_down(client, exc)
    problem = _problems.get(settings.redis_url, "Redis not reachable")
    return f"fail: {problem}, {REDIS_FIX}"


def get_tenant(
    connection: HTTPConnection, settings: Annotated[Settings, Depends(get_settings)]
) -> str:
    """FastAPI dependency: the X-Tenant-ID header ("default" if missing; 422 if invalid)."""
    value = (connection.headers.get(settings.tenant_header) or "").strip()
    if not value:
        return DEFAULT_TENANT
    if not TENANT_RE.match(value):
        raise ValidationFailedError(
            f"{settings.tenant_header} must be 1 to 64 letters, digits, '-' or '_'."
        )
    return value


def open_cache(
    settings: Settings, pipeline: DiagnosisPipeline, tenant: str, *, strict: bool = False
) -> DiagnosisCache:
    """The cache for one request: this tenant, the index's current version."""
    if not settings.cache_enabled:
        return DiagnosisCache(reason="cache disabled (FIELDASSIST_CACHE_ENABLED=false)")
    client = redis_client(settings)
    if client is None:
        return DiagnosisCache(reason=_problems.get(settings.redis_url, "Redis is not reachable"))
    version = pipeline.source_version() if pipeline.source_version else 0
    semantic = SemanticCache(
        client,
        tenant=tenant,
        source_version=version,
        ttl_seconds=settings.cache_ttl_seconds,
        threshold=settings.cache_semantic_threshold,
    )
    return DiagnosisCache(
        semantic=semantic,
        embedder=pipeline.embedder,
        strict=strict,
        index_dim=settings.embedding_dim,
    )


def get_diagnosis_cache(
    settings: Annotated[Settings, Depends(get_settings)],
    pipeline: Annotated[DiagnosisPipeline, Depends(get_diagnosis_pipeline)],
    tenant: Annotated[str, Depends(get_tenant)],
) -> DiagnosisCache:
    """FastAPI dependency: the cache for this request (shares the request's pipeline)."""
    return open_cache(settings, pipeline, tenant)


def cached_diagnose(
    conn: Any, settings: Settings, request: DiagnosisRequest, tenant: str = DEFAULT_TENANT
) -> CacheOutcome:
    """/diagnose with its cache, outside HTTP (the voice pipeline uses this)."""
    from app.api.diagnose import answer_question

    pipeline = build_pipeline(conn, settings)
    cache = open_cache(settings, pipeline, tenant)
    return run_with_cache(request, cache, lambda: answer_question(request, pipeline))


# ---- `make cache-invalidate`: delete entries of older index versions ----


def cached_versions(client: redis.Redis) -> dict[int, int]:
    """index version -> number of keys in the cache."""
    counts: dict[int, int] = {}
    for key in client.scan_iter(match=f"{KEY_PREFIX}:v*", count=500):
        match = re.match(rf"{KEY_PREFIX}:v(\d+):", key.decode())
        if match:
            counts[int(match[1])] = counts.get(int(match[1]), 0) + 1
    return counts


def main(argv: list[str] | None = None) -> int:
    """Delete cache entries of every index version except the current one."""
    from app.db.connection import connect, postgres_fix
    from app.services.retrieval import current_index_version

    parser = argparse.ArgumentParser(description="Delete cache entries of old index versions.")
    parser.add_argument("--all", action="store_true", help="also delete the current version")
    args = parser.parse_args(argv)
    settings = get_settings()
    try:
        with connect(settings.database_url) as conn:
            current = current_index_version(conn)
    except Exception:
        print(f"✘ Can't reach the knowledge database. {postgres_fix()}")
        return 2
    client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=2)
    try:
        problem = query_engine_problem(client)
        versions = cached_versions(client)
    except redis.RedisError:
        print("✘ Can't reach the configured Redis server. Start it with `make redis-up`.")
        return 2
    if problem is not None:  # an old Redis: the app never cached anything there
        print(f"✘ {problem}; {REDIS_FIX}.{old_redis_hint(problem)}")
        return 2
    shown = dict(sorted(versions.items())) or "none"
    print(f"Index version now: {current}. Cached keys per version: {shown}")
    for version in sorted(versions):
        if version != current or args.all:
            print(f"  version {version}: deleted {invalidate(client, version)} keys")
    return 0


if __name__ == "__main__":
    sys.exit(main())
