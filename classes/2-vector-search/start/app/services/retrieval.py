"""The knowledge index in Postgres: write chunks, and search them by meaning and by words.

Plain SQL with psycopg 3. Class 3 wraps these functions in a LangChain retriever, so
they take a connection and return plain `SearchHit` objects (no FastAPI in here).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np
import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from app.ingest.documents import Chunk, Source
from app.services.embeddings import VectorColumn

VECTOR_COLUMNS: tuple[VectorColumn, ...] = ("embedding", "embedding_local")
RRF_K = 60  # the usual constant in Reciprocal Rank Fusion; larger = flatter ranking
# Semantic search fetches a few extra nearest rows, then re-sorts them with TIE_BREAKER.
CANDIDATE_MARGIN = 10
# Exact ties (the v3.0 and v3.1 copies of a manual section) go to the newest version,
# then to chunk_id, so results never change order. Versions compare as text: fine for
# our "3.0" < "3.1" (it would put "10.0" before "9.0"). Records have no version: last.
TIE_BREAKER = sql.SQL("version DESC NULLS LAST, chunk_id")


class SearchFilters(BaseModel):
    """Optional exact-match filters. None means "any"."""

    model: str | None = None
    source: Source | None = None
    version: str | None = None


@dataclass(frozen=True)
class SearchHit:
    """One search result. `score`: cosine similarity, ts_rank, or an RRF score (hybrid)."""

    chunk_id: str
    doc_id: str
    source: str
    model: str | None
    version: str | None
    section: str
    text: str
    score: float

    def with_score(self, score: float) -> SearchHit:
        """A copy with a different score."""
        return replace(self, score=score)


@dataclass(frozen=True)
class IndexRow:
    """A chunk ready to be written: its hash and its vectors."""

    chunk: Chunk
    content_hash: str
    embedding: np.ndarray | None  # semantic vector, or None if we have none for it
    embedding_local: np.ndarray
    embedding_model: str | None  # which model made `embedding` (provenance)


# ---- Given helpers ----

HIT_COLUMNS = sql.SQL("chunk_id, doc_id, source, model, version, section, text")


def hit_from_row(row: Sequence[Any]) -> SearchHit:
    """(chunk_id, doc_id, source, model, version, section, text, score) -> SearchHit."""
    chunk_id, doc_id, source, model, version, section, text, score = row
    return SearchHit(chunk_id, doc_id, source, model, version, section, text, float(score))


def vector_column(column: VectorColumn) -> sql.Identifier:
    """A safely quoted column name. Only our two vector columns are allowed."""
    if column not in VECTOR_COLUMNS:
        raise ValueError(f"Unknown vector column {column!r}; use one of {VECTOR_COLUMNS}")
    return sql.Identifier(column)


def filter_clause(filters: SearchFilters | None) -> tuple[sql.Composable, dict[str, Any]]:
    """SQL like " AND model = %(model)s AND source = %(source)s", plus its parameters."""
    if filters is None:
        return sql.SQL(""), {}
    parts, params = [], {}
    for name in ("model", "source", "version"):
        value = getattr(filters, name)
        if value is not None:
            parts.append(
                sql.SQL(" AND {} = {}").format(sql.Identifier(name), sql.Placeholder(name))
            )
            params[name] = str(value)
    return sql.Composed(parts), params


def row_params(row: IndexRow) -> dict[str, Any]:
    """The named parameters for one chunk in the upsert statement."""
    chunk = row.chunk
    return {
        "chunk_id": chunk.chunk_id,
        "doc_id": chunk.doc_id,
        "source": chunk.source,
        "model": chunk.model,
        "version": chunk.version,
        "section": chunk.section,
        "text": chunk.text,
        "content_hash": row.content_hash,
        "metadata": Jsonb({**chunk.metadata, "embedding_model": row.embedding_model}),
        "embedding": row.embedding,
        "embedding_local": row.embedding_local,
    }


# ---- Lab 2.3 ----


def upsert_chunks(conn: psycopg.Connection, rows: Sequence[IndexRow]) -> int:
    """Insert chunks, or update them if the chunk_id already exists. Returns the row count."""
    # TODO(lab2.3): Upsert the rows with ON CONFLICT.
    # Write an INSERT ... ON CONFLICT (chunk_id) DO UPDATE and run it for all rows.
    # Columns: chunk_id, doc_id, source, model, version, section, text, content_hash,
    #          metadata, embedding, embedding_local. Values: %(chunk_id)s, %(doc_id)s, ...
    # On conflict, SET every column except chunk_id to EXCLUDED.<column>, and indexed_at = now().
    # Run it with cursor.executemany(statement, [row_params(r) for r in rows]), then conn.commit().
    # (executemany sends all rows in one round trip, like a batched SqlCommand.)
    raise NotImplementedError("TODO(lab2.3): Upsert the rows with ON CONFLICT.")


def semantic_search(
    conn: psycopg.Connection,
    query_vec: np.ndarray,
    *,
    k: int = 5,
    filters: SearchFilters | None = None,
    column: VectorColumn = "embedding",
) -> list[SearchHit]:
    """The k chunks whose vectors are closest to the query (cosine distance, `<=>`)."""
    # TODO(lab2.3): Return the k nearest chunks.
    # Two steps in one SQL statement. The inner query is a plain "nearest n" search, the
    # shape the HNSW index can answer. The outer query re-sorts those few rows with
    # TIE_BREAKER, so exact ties come back in a fixed order, and keeps the top k:
    # filters_sql, params = filter_clause(filters)
    # sql.SQL("SELECT {cols}, 1 - distance AS score FROM ("
    #         "SELECT {cols}, {col} <=> %(query_vec)s AS distance FROM knowledge_chunks "
    #         "WHERE {col} IS NOT NULL{filters} ORDER BY {col} <=> %(query_vec)s "
    #         "LIMIT %(candidates)s) AS nearest "
    #         "ORDER BY distance, {tie_breaker} LIMIT %(k)s")
    #   .format(cols=HIT_COLUMNS, col=vector_column(column), filters=filters_sql,
    #           tie_breaker=TIE_BREAKER)
    # Execute with {**params, "query_vec": query_vec, "candidates": k + CANDIDATE_MARGIN,
    # "k": k}; map rows with hit_from_row. score = 1 - distance = cosine similarity.
    raise NotImplementedError("TODO(lab2.3): Return the k nearest chunks.")


def lexical_search(
    conn: psycopg.Connection, query_text: str, *, k: int = 5, filters: SearchFilters | None = None
) -> list[SearchHit]:
    """Full-text search (Postgres tsvector), best matches first. Given code.

    plainto_tsquery("PA fan alarm") gives 'pa' & 'fan' & 'alarm': every word must appear,
    which is too strict for a whole question. We swap & for | (any word may match) and let
    ts_rank_cd reward chunks that contain more of the words, close together.
    """
    filters_sql, params = filter_clause(filters)
    query = sql.SQL(
        "SELECT {cols}, ts_rank_cd(tsv, q) AS score "
        "FROM knowledge_chunks, "
        "to_tsquery('english', "
        "replace(plainto_tsquery('english', %(text)s)::text, ' & ', ' | ')) AS q "
        "WHERE tsv @@ q{filters} ORDER BY score DESC, {tie_breaker} LIMIT %(k)s"
    ).format(cols=HIT_COLUMNS, filters=filters_sql, tie_breaker=TIE_BREAKER)
    rows = conn.execute(query, {**params, "text": query_text, "k": k}).fetchall()
    return [hit_from_row(row) for row in rows]


def reciprocal_rank_fusion(
    ranked_lists: Sequence[Sequence[SearchHit]], k: int = RRF_K
) -> list[SearchHit]:
    """Merge several ranked lists into one: each hit scores sum(1 / (k + rank))."""
    # TODO(lab2.3): Fuse the ranked lists with RRF.
    # Add up 1 / (k + rank) for each chunk_id over all lists (rank starts at 1).
    # Keep the first SearchHit you saw for each chunk_id. Sort by total score, highest first
    # (ties: by chunk_id, so the order never changes), and return hit.with_score(total).
    # Why ranks, not scores? Cosine similarity and ts_rank are on different scales;
    # ranks are comparable, so RRF needs no tuning.
    raise NotImplementedError("TODO(lab2.3): Fuse the ranked lists with RRF.")


def hybrid_search(
    conn: psycopg.Connection,
    query_text: str,
    query_vec: np.ndarray,
    *,
    k: int = 5,
    filters: SearchFilters | None = None,
    column: VectorColumn = "embedding",
) -> list[SearchHit]:
    """Vector search + full-text search, fused with RRF. Finds exact codes *and* meaning."""
    # TODO(lab2.3): Fuse semantic and full-text results.
    # Get candidates from both searches, fuse them, keep the top k.
    # candidates = max(4 * k, 20)
    # semantic_search(conn, query_vec, k=candidates, filters=filters, column=column)
    # lexical_search(conn, query_text, k=candidates, filters=filters)
    # return reciprocal_rank_fusion([semantic, lexical])[:k]
    raise NotImplementedError("TODO(lab2.3): Fuse semantic and full-text results.")


# ---- Index maintenance (given; used by `make index`) ----


def fetch_existing(conn: psycopg.Connection) -> dict[str, tuple[str, str | None]]:
    """chunk_id -> (content_hash, embedding model) for every chunk in the index."""
    rows = conn.execute(
        "SELECT chunk_id, content_hash, metadata->>'embedding_model' FROM knowledge_chunks"
    ).fetchall()
    return {chunk_id: (content_hash, model) for chunk_id, content_hash, model in rows}


def delete_chunks(conn: psycopg.Connection, chunk_ids: Sequence[str]) -> int:
    """Delete chunks by id. Returns how many were deleted."""
    if not chunk_ids:
        return 0
    cursor = conn.execute(
        "DELETE FROM knowledge_chunks WHERE chunk_id = ANY(%s)", [list(chunk_ids)]
    )
    conn.commit()
    return cursor.rowcount


def record_index_run(conn: psycopg.Connection, embedder: str, counts: dict[str, int]) -> int:
    """Log one `make index` run; returns its run_id."""
    row = conn.execute(
        "INSERT INTO index_runs (embedder, inserted, updated, deleted, unchanged) "
        "VALUES (%(embedder)s, %(inserted)s, %(updated)s, %(deleted)s, %(unchanged)s) "
        "RETURNING run_id",
        {"embedder": embedder, **counts},
    ).fetchone()
    conn.commit()
    return int(row[0]) if row else 0


def current_index_version(conn: psycopg.Connection) -> int:
    """The latest run that changed something (0 = never indexed). Class 4 caches by it."""
    row = conn.execute(
        "SELECT coalesce(max(run_id), 0) FROM index_runs WHERE inserted + updated + deleted > 0"
    ).fetchone()
    return int(row[0]) if row else 0


def count_chunks(conn: psycopg.Connection) -> dict[str, int]:
    """How many chunks per source (for the `make index` report)."""
    rows = conn.execute(
        "SELECT source, count(*) FROM knowledge_chunks GROUP BY source ORDER BY source"
    )
    return {source: int(count) for source, count in rows.fetchall()}


def vacuum_index(conn: psycopg.Connection) -> None:
    """VACUUM (ANALYZE) after a re-index: updated rows leave dead copies behind, and dead
    rows make HNSW miss neighbours. VACUUM can't run inside a transaction, so switch
    to autocommit for this one statement."""
    conn.commit()
    conn.autocommit = True
    try:
        conn.execute("VACUUM (ANALYZE) knowledge_chunks")
    finally:
        conn.autocommit = False
