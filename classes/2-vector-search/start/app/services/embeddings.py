"""Embeddings: turn text into 768 numbers so that similar meaning gives nearby vectors.

Three embedders share one small interface (the same method names as LangChain's
`Embeddings`, so Class 3 can wrap them):

- LocalEmbedder:       hashed bag-of-words. Free, offline, deterministic, but only
                       "lexical": it matches words, not meaning. (Lab 2.2)
- PrecomputedEmbedder: Gemini vectors shipped in data/embeddings/ (no API calls).
- GeminiEmbedder:      live `gemini-embedding-001` calls (costs money; "Go live" only).

The QueryEmbedder at the bottom picks the right one for a search query and says which
vector column to search (the offline rule, Lesson 2.4).
"""

from __future__ import annotations

import hashlib  # noqa: F401 (used in a TODO)
import json
import re
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal, Protocol

import numpy as np
import psycopg
from fastapi import Depends

from app.config import Settings, get_settings
from app.db.connection import get_db
from app.errors import EmbeddingServiceUnavailableError
from app.ingest.documents import Chunk
from app.logging import get_logger
from app.paths import DataDirNotFoundError, find_data_dir

logger = get_logger(__name__)

EMBEDDING_DIM = 768
GEMINI_BATCH_SIZE = 100  # the most texts Gemini embeds in one request
RATE_LIMIT_WAITS = (2.0, 5.0, 10.0)  # seconds to wait after each 429 before giving up

_STOP_WORD_TEXT = """
a an and are as at be by can do does for from how i if in into is it my of on or should
so that the then there this to was what when where which while why will with you your
"""
STOP_WORDS = frozenset(_STOP_WORD_TEXT.split())
TOKEN_RE = re.compile(r"[a-z0-9]+")

VectorColumn = Literal["embedding", "embedding_local"]
EmbeddingMode = Literal["precomputed", "gemini", "local", "local-fallback"]


class Embedder(Protocol):
    """Anything that can embed documents and queries into `dim`-sized vectors."""

    name: str
    dim: int

    def embed_documents(self, texts: Sequence[str]) -> np.ndarray:
        """Embed many texts: returns an array of shape (len(texts), dim)."""
        ...

    def embed_query(self, text: str) -> np.ndarray:
        """Embed one search query: returns an array of shape (dim,)."""
        ...


def tokenize(text: str) -> list[str]:
    """Lower-case words and numbers, without common stop words. "PA_FAN_FAIL" -> pa, fan, fail."""
    return [token for token in TOKEN_RE.findall(text.lower()) if token not in STOP_WORDS]


def normalize(vector: np.ndarray) -> np.ndarray:
    """Scale to length 1 (L2 norm), so cosine similarity is a plain dot product.

    An all-zero vector (an empty text) has no direction; cosine distance would be NaN.
    We give it a fixed unit vector instead, so it is far from everything but still valid.
    """
    vector = np.asarray(vector, dtype=np.float32)
    norm = float(np.linalg.norm(vector))
    if norm == 0.0:
        unit = np.zeros_like(vector)
        unit[-1] = 1.0
        return unit
    return vector / norm


def embedding_input(chunk: Chunk) -> str:
    """The exact text we embed for a chunk: its heading path (with the manual title) + text."""
    title = chunk.metadata.get("title")
    header = f"{title} > {chunk.section}" if title else chunk.section
    return f"{header}\n\n{chunk.text}"


class LocalEmbedder:
    """A deterministic "hashing trick" bag-of-words embedder. No model, no network."""

    name = "local-hash-768"

    def __init__(self, dim: int = EMBEDDING_DIM) -> None:
        self.dim = dim

    def embed(self, text: str) -> np.ndarray:
        """Embed one text: hash each token to a position and a sign, count, then normalize."""
        # TODO(lab2.2): Build a hashed bag-of-words vector.
        # vector = np.zeros(self.dim, dtype=np.float32), then for each token in tokenize(text):
        #   digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        #   index = int.from_bytes(digest[1:], "big") % self.dim     # which of the 768 slots
        #   sign = 1.0 if digest[0] % 2 == 0 else -1.0                # spreads collisions out
        #   vector[index] += sign
        # Return normalize(vector). Don't use Python's hash(): it changes on every run.
        raise NotImplementedError("TODO(lab2.2): Build a hashed bag-of-words vector.")

    def embed_documents(self, texts: Sequence[str]) -> np.ndarray:
        """Embed many texts."""
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        return np.vstack([self.embed(text) for text in texts])

    def embed_query(self, text: str) -> np.ndarray:
        """Embed a query exactly like a document (bag-of-words has no task types)."""
        return self.embed(text)


def query_key(text: str) -> str:
    """How the query cache matches a query: lower case, single spaces, trimmed."""
    return " ".join(text.lower().split())


class PrecomputedEmbedder:
    """Gemini vectors that ship with the course, so indexing and the golden set cost nothing.

    data/embeddings/
      chunks.jsonl           one line per chunk (row i matches row i of the .npy files)
      gemini-embedding.npy   float32 (n_chunks, 768), task_type RETRIEVAL_DOCUMENT
      query-cache.jsonl      {"query": ..., "embedding": [768 floats]} (RETRIEVAL_QUERY)
      manifest.json          model, dimension, task types, chunker settings, date
    """

    def __init__(self, embeddings_dir: Path, dim: int = EMBEDDING_DIM) -> None:
        self.dir = embeddings_dir
        self.dim = dim
        manifest = json.loads((embeddings_dir / "manifest.json").read_text(encoding="utf-8"))
        self.name: str = manifest["model"]
        if manifest["dimension"] != dim:
            raise ValueError(
                f"Shipped vectors have {manifest['dimension']} dims, settings say {dim}."
            )
        self._by_hash: dict[str, np.ndarray] | None = None
        self._queries: dict[str, np.ndarray] | None = None

    def _load_documents(self) -> dict[str, np.ndarray]:
        """content_hash -> vector, loaded on first use (memory-mapped, so it is fast)."""
        if self._by_hash is None:
            vectors = np.load(self.dir / "gemini-embedding.npy", mmap_mode="r")
            lines = (self.dir / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
            hashes = [json.loads(line)["content_hash"] for line in lines]
            self._by_hash = {h: np.asarray(vectors[i]) for i, h in enumerate(hashes)}
        return self._by_hash

    def _load_queries(self) -> dict[str, np.ndarray]:
        """normalized query text -> vector."""
        if self._queries is None:
            self._queries = {}
            for line in (self.dir / "query-cache.jsonl").read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                self._queries[query_key(row["query"])] = np.asarray(row["embedding"], np.float32)
        return self._queries

    def vector_for_hash(self, content_hash: str) -> np.ndarray | None:
        """The shipped vector for a chunk with this content hash, or None if it changed."""
        return self._load_documents().get(content_hash)

    def cached_query(self, text: str) -> np.ndarray | None:
        """The shipped vector for this query, or None if it is not in the cache."""
        return self._load_queries().get(query_key(text))

    @property
    def cached_queries(self) -> list[str]:
        """Every query in the cache (handy for finding something to curl)."""
        return sorted(self._load_queries())


class GeminiEmbedder:
    """Live Gemini embeddings: batched, with a timeout, and a short visible 429 backoff."""

    def __init__(self, client: object, model: str, dim: int = EMBEDDING_DIM) -> None:
        self.client = client  # a google.genai.Client (or a fake in tests)
        self.name = model
        self.dim = dim
        self.calls = 0  # how many API requests we made (cost awareness)

    def _embed_batch(self, texts: Sequence[str], task_type: str) -> np.ndarray:
        """One API request, retried only on 429 (rate limit), a few seconds apart."""
        from google.genai import errors, types

        config = types.EmbedContentConfig(task_type=task_type, output_dimensionality=self.dim)
        for attempt, wait in enumerate((*RATE_LIMIT_WAITS, None), start=1):
            try:
                self.calls += 1
                response = self.client.models.embed_content(  # type: ignore[attr-defined]
                    model=self.name, contents=list(texts), config=config
                )
                return np.vstack([normalize(np.array(e.values)) for e in response.embeddings])
            except errors.ClientError as exc:
                if exc.code != 429 or wait is None:
                    raise EmbeddingServiceUnavailableError(
                        f"Gemini said {exc.code}: {exc.message}"
                    ) from exc
                logger.warning(f"Gemini rate limit (429), attempt {attempt}; waiting {wait:.0f} s")
                time.sleep(wait)
            except Exception as exc:  # timeouts and network errors from the SDK's HTTP client
                raise EmbeddingServiceUnavailableError(
                    f"Gemini embedding call failed: {exc}"
                ) from exc
        raise EmbeddingServiceUnavailableError("Gemini kept answering 429 (rate limited).")

    def embed_documents(self, texts: Sequence[str]) -> np.ndarray:
        """Embed chunks for indexing (task type RETRIEVAL_DOCUMENT), 100 per request."""
        batches = [
            self._embed_batch(texts[i : i + GEMINI_BATCH_SIZE], "RETRIEVAL_DOCUMENT")
            for i in range(0, len(texts), GEMINI_BATCH_SIZE)
        ]
        return np.vstack(batches) if batches else np.zeros((0, self.dim), dtype=np.float32)

    def embed_query(self, text: str) -> np.ndarray:
        """Embed a search query (task type RETRIEVAL_QUERY): questions and passages differ."""
        return self._embed_batch([text], "RETRIEVAL_QUERY")[0]


# ---- Choosing the query vector (the offline rule) ----


@dataclass(frozen=True)
class QueryVector:
    """A query's vector, the column to compare it with, and how we got it."""

    vector: np.ndarray
    column: VectorColumn
    mode: EmbeddingMode


class QueryEmbedder:
    """Embed a search query according to `embedding_provider`.

    - local:        LocalEmbedder, searched against `embedding_local`.
    - precomputed:  the shipped query cache, against `embedding`; a query that is not in
                    the cache falls back to LocalEmbedder ("local-fallback").
    - gemini:       a live RETRIEVAL_QUERY call, against `embedding`.
    """

    def __init__(
        self,
        provider: Literal["local", "precomputed", "gemini"],
        *,
        local: LocalEmbedder | None = None,
        precomputed: PrecomputedEmbedder | None = None,
        gemini: GeminiEmbedder | None = None,
    ) -> None:
        self.provider = provider
        self.local = local or LocalEmbedder()
        self.precomputed = precomputed
        self.gemini = gemini

    def embed_query(self, text: str) -> QueryVector:
        """Pick the vector and the column for this query."""
        if self.provider == "gemini" and self.gemini is not None:
            return QueryVector(self.gemini.embed_query(text), "embedding", "gemini")
        if self.provider == "precomputed" and self.precomputed is not None:
            cached = self.precomputed.cached_query(text)
            if cached is not None:
                return QueryVector(cached, "embedding", "precomputed")
        mode: EmbeddingMode = "local" if self.provider == "local" else "local-fallback"
        return QueryVector(self.local.embed_query(text), "embedding_local", mode)


def embeddings_dir(settings: Settings) -> Path:
    """data/embeddings/ (raises DataDirNotFoundError if the data folder can't be found)."""
    return find_data_dir(settings) / "embeddings"


def build_query_embedder(settings: Settings) -> QueryEmbedder:
    """Build the QueryEmbedder for these settings (reads the query cache from disk)."""
    if settings.embedding_provider == "gemini":
        from app.services.genai_client import build_genai_client

        client = build_genai_client(settings)
        gemini = GeminiEmbedder(client, settings.embedding_model, settings.embedding_dim)
        return QueryEmbedder("gemini", gemini=gemini)
    precomputed = None
    if settings.embedding_provider == "precomputed":
        try:
            precomputed = PrecomputedEmbedder(embeddings_dir(settings), settings.embedding_dim)
        except (DataDirNotFoundError, FileNotFoundError) as exc:
            logger.warning(f"No shipped embeddings ({exc}); every query uses local-fallback.")
    return QueryEmbedder(settings.embedding_provider, precomputed=precomputed)


_query_embedders: dict[tuple[str, str | None, str, int], QueryEmbedder] = {}


def has_semantic_vectors(conn: psycopg.Connection) -> bool:
    """True if any chunk has a semantic (Gemini) vector. False after `make index EMBEDDER=local`."""
    row = conn.execute("SELECT EXISTS (SELECT 1 FROM knowledge_chunks WHERE embedding IS NOT NULL)")
    result = row.fetchone()
    return bool(result and result[0])


LOCAL_ONLY = QueryEmbedder("local")


def get_query_embedder(
    settings: Annotated[Settings, Depends(get_settings)],
    conn: Annotated[psycopg.Connection, Depends(get_db)],
) -> QueryEmbedder:
    """FastAPI dependency: the QueryEmbedder for these settings and this index.

    An index built with `make index EMBEDDER=local` has no Gemini vectors, so searching
    the `embedding` column would find nothing: then we search the local column instead,
    and the response says `"embeddingMode": "local"`.
    """
    embedder = query_embedder_for(settings)
    if embedder.provider != "local" and not has_semantic_vectors(conn):
        return LOCAL_ONLY
    return embedder


def query_embedder_for(settings: Settings) -> QueryEmbedder:
    """One QueryEmbedder per configuration, built on first use."""
    key = (
        settings.embedding_provider,
        settings.data_dir,
        settings.embedding_model,
        settings.embedding_dim,
    )
    if key not in _query_embedders:
        _query_embedders[key] = build_query_embedder(settings)
    return _query_embedders[key]
