"""The two shapes every ingest step passes along: a source document and its chunks."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

Source = Literal["manual", "work_order", "log"]
# Lean metadata: small, flat, safe values only (no nested objects, no personal data).
MetadataValue = str | int | float | bool | None


class SourceDocument(BaseModel):
    """One document before chunking: a manual, one flattened work order, or one week of logs."""

    model_config = ConfigDict(frozen=True)

    doc_id: str  # stable id, e.g. "rx-200-manual-v3.1" or "wo-sr-001042"
    source: Source
    model: str | None  # equipment model: "RX-200", "RX-300" or "PX-50"
    version: str | None  # manual version ("3.1"); None for work orders and logs
    title: str
    text: str  # Markdown
    metadata: dict[str, MetadataValue] = {}


class Chunk(BaseModel):
    """One searchable piece of a document, with everything needed to cite it."""

    model_config = ConfigDict(frozen=True)

    chunk_id: str  # "<doc_id>#<section-slug>#<part>"
    doc_id: str
    source: Source
    model: str | None
    version: str | None
    section: str  # heading path, e.g. "5. Troubleshooting > 5.1 PA fan alarm (PA_FAN_FAIL)"
    text: str
    metadata: dict[str, MetadataValue] = {}
