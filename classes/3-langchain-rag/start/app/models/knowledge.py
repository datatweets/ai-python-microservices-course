"""API models for POST /api/v1/knowledge/search (camelCase on the wire)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.models.common import CamelModel
from app.models.inspection import EquipmentModel

SearchMode = Literal["semantic", "hybrid"]
KnowledgeSource = Literal["manual", "work_order", "log"]
# How the query vector was made: shipped cache, live Gemini, local on purpose, or the
# local fallback for a query that is not in the shipped cache.
EmbeddingMode = Literal["precomputed", "gemini", "local", "local-fallback"]


class KnowledgeFilters(CamelModel):
    """Only return chunks for this equipment model and/or this kind of source."""

    model: EquipmentModel | None = None
    source: KnowledgeSource | None = None


class KnowledgeSearchRequest(CamelModel):
    """A search over manuals, work orders and device logs."""

    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
    k: Annotated[int, Field(ge=1, le=20)] = 5
    mode: SearchMode = "hybrid"
    filters: KnowledgeFilters | None = None


class KnowledgeHit(CamelModel):
    """One result, with everything a client needs to cite it."""

    chunk_id: str
    doc_id: str
    source: KnowledgeSource
    model: str | None = None
    version: str | None = None
    section: str
    score: float
    text: str


class KnowledgeSearchResponse(CamelModel):
    """The results, best first, and how the query was embedded."""

    query: str
    embedding_mode: EmbeddingMode
    results: list[KnowledgeHit]
