"""A LangChain retriever over Class 2's `knowledge_chunks` table. Given code.

Why a small custom `BaseRetriever` and not langchain-postgres' `PGVectorStore`?
- Our offline rule needs two vector columns: a question in the shipped query cache is
  searched against `embedding` (Gemini vectors), any other question against
  `embedding_local` (the local fallback). A vector store maps one column.
- We want Class 2's hybrid search (full-text + vector, fused with RRF), not plain kNN.
- langchain-postgres 0.0.19 needs pgvector<0.4, and this project pins pgvector 0.5.1.
So the retriever wraps `app/services/retrieval.py`. To LangChain it is a normal
retriever: `retriever.invoke(query)` returns `Document`s, and it fits in an LCEL chain.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from psycopg import sql
from pydantic import BaseModel, ConfigDict

from app.models.inspection import EquipmentModel
from app.services import retrieval
from app.services.embeddings import QueryVector, VectorColumn

# Our index is tiny (about 500 rows). Asking HNSW to keep 200 candidates makes its answer
# effectively exact, so every machine retrieves the same chunks for the same question.
# The recordings depend on that: same chunks -> same prompt -> same recording key.
HNSW_EF_SEARCH = 200


class RetrievalQuery(BaseModel):
    """What the retriever searches with (built by `shape_query` in Lab 3.2)."""

    question: str  # embedded as-is: the shipped query cache matches exact questions
    keywords: str  # full-text search words: the question plus the symptoms
    model: EquipmentModel | None = None  # only chunks for this equipment model


def chunk_details(
    conn: Any, chunk_ids: Sequence[str], query_vec: np.ndarray, column: VectorColumn
) -> dict[str, tuple[dict[str, Any], float]]:
    """chunk_id -> (metadata jsonb, cosine similarity to the query) for these chunks."""
    if not chunk_ids:
        return {}
    query = sql.SQL(
        "SELECT chunk_id, metadata, coalesce(1 - ({col} <=> %(q)s), 0) FROM knowledge_chunks "
        "WHERE chunk_id = ANY(%(ids)s)"
    ).format(col=retrieval.vector_column(column))
    rows = conn.execute(query, {"q": query_vec, "ids": list(chunk_ids)}).fetchall()
    return {chunk_id: (metadata or {}, float(score)) for chunk_id, metadata, score in rows}


def to_document(
    hit: retrieval.SearchHit, metadata: dict[str, Any], score: float, mode: str
) -> Document:
    """A SearchHit as a LangChain Document. `score` is the cosine similarity (0..1)."""
    return Document(
        id=hit.chunk_id,
        page_content=hit.text,
        metadata={
            "chunk_id": hit.chunk_id,
            "doc_id": hit.doc_id,
            "source": hit.source,
            "model": hit.model,
            "version": hit.version,
            "section": hit.section,
            "score": round(score, 4),
            "rrf_score": round(hit.score, 6),
            "embedding_mode": mode,
            "supersedes": metadata.get("supersedes"),
        },
    )


class KnowledgeRetriever(BaseRetriever):
    """Hybrid search over knowledge_chunks, returning the top k chunks as Documents."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    conn: Any  # a psycopg.Connection (one per request)
    embedder: Any  # Class 2's QueryEmbedder (applies the offline rule)
    k: int = 5

    def _get_relevant_documents(
        self, query: RetrievalQuery | str, *, run_manager: CallbackManagerForRetrieverRun
    ) -> list[Document]:
        """Embed the question, run hybrid search, attach cosine scores and metadata."""
        if isinstance(query, str):
            query = RetrievalQuery(question=query, keywords=query)
        qv: QueryVector = self.embedder.embed_query(query.question)
        filters = retrieval.SearchFilters(model=query.model.value) if query.model else None
        self.conn.execute(sql.SQL("SET hnsw.ef_search = {}").format(sql.Literal(HNSW_EF_SEARCH)))
        hits = retrieval.hybrid_search(
            self.conn, query.keywords, qv.vector, k=self.k, filters=filters, column=qv.column
        )
        details = chunk_details(self.conn, [hit.chunk_id for hit in hits], qv.vector, qv.column)
        return [to_document(hit, *details.get(hit.chunk_id, ({}, 0.0)), qv.mode) for hit in hits]
