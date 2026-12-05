"""POST /api/v1/knowledge/search: semantic or hybrid search over the knowledge index."""

from __future__ import annotations

from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends

from app.db.connection import get_db
from app.errors import problem_responses
from app.models.knowledge import (  # noqa: F401 (some names are used in a TODO)
    KnowledgeHit,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
)
from app.services import retrieval  # noqa: F401 (used in a TODO)
from app.services.embeddings import QueryEmbedder, get_query_embedder
from app.services.retrieval import SearchFilters  # noqa: F401 (used in a TODO)

router = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge"])


# A plain `def` (not `async def`): psycopg calls block, so FastAPI runs this endpoint in
# its thread pool and the event loop stays free (like Task.Run for sync I/O in C#).
@router.post(
    "/search",
    responses=problem_responses(422, 503),
    summary="Search manuals, work orders and device logs by meaning",
)
def search_knowledge(
    body: KnowledgeSearchRequest,
    conn: Annotated[psycopg.Connection, Depends(get_db)],
    embedder: Annotated[QueryEmbedder, Depends(get_query_embedder)],
) -> KnowledgeSearchResponse:
    """Embed the query, search the index (semantic or hybrid) and return cited chunks."""
    qv = embedder.embed_query(body.query)
    filters = SearchFilters(
        model=body.filters.model if body.filters else None,
        source=body.filters.source if body.filters else None,
    )
    if body.mode == "semantic":
        hits = retrieval.semantic_search(
            conn, qv.vector, k=body.k, filters=filters, column=qv.column
        )
    else:
        hits = retrieval.hybrid_search(
            conn, body.query, qv.vector, k=body.k, filters=filters, column=qv.column
        )
    results = [
        KnowledgeHit(
            chunk_id=hit.chunk_id,
            doc_id=hit.doc_id,
            source=hit.source,  # type: ignore[arg-type]
            model=hit.model,
            version=hit.version,
            section=hit.section,
            score=round(hit.score, 6),
            text=hit.text,
        )
        for hit in hits
    ]
    return KnowledgeSearchResponse(query=body.query, embedding_mode=qv.mode, results=results)
