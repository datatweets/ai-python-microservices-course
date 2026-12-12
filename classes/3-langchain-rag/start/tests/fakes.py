"""Test doubles and small builders shared by the tests."""

from __future__ import annotations

import copy
import hashlib
import io
import sqlite3
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from app.errors import UpstreamUnavailableError
from app.ingest.documents import Chunk, Source
from app.models.inspection import WorkOrder, WorkOrderCreate
from app.services.embeddings import QueryVector
from app.services.fake_acl import FakeAclClient
from app.services.retrieval import IndexRow

__all__ = [
    "FakeAclClient",
    "FakeQueryEmbedder",
    "TopicEmbedder",
    "UnavailableAclClient",
    "index_rows",
    "make_jpeg",
    "make_legacy_db",
    "make_png",
    "sample_chunks",
    "valid_inspection",
]

VALID_INSPECTION: dict[str, Any] = {
    "siteId": "SITE-0042",
    "technicianId": "TECH-0007",
    "equipment": {"model": "SLR5500", "serialNumber": "524TQK0042", "firmwareVersion": "R02.07.00"},
    "symptoms": ["Fan alarm", "Tx power low"],
    "severity": "high",
    "observedAt": "2026-11-20T08:15:00Z",
    "notes": "Alarm started after storm.",
}


def valid_inspection(**overrides: Any) -> dict[str, Any]:
    """A valid InspectionRequest body (camelCase JSON). Pass overrides to change fields."""
    body = copy.deepcopy(VALID_INSPECTION)
    body.update(overrides)
    return body


class UnavailableAclClient(FakeAclClient):
    """An ACL that is always down, as if every retry timed out."""

    async def create_work_order(
        self, req: WorkOrderCreate, *, correlation_id: str, idempotency_key: str
    ) -> WorkOrder:
        """Always fail with a 503-style error."""
        raise UpstreamUnavailableError("The work-order system did not answer after 3 attempts.")

    async def health(self) -> bool:
        """Always unhealthy."""
        return False


def make_jpeg(width: int = 24, height: int = 16) -> bytes:
    """A small, real JPEG image made in memory."""
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), color=(200, 120, 40)).save(buffer, format="JPEG")
    return buffer.getvalue()


def make_png(width: int = 40, height: int = 30) -> bytes:
    """A small, real PNG image made in memory."""
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), color=(30, 90, 160)).save(buffer, format="PNG")
    return buffer.getvalue()


# ---- Day 2 ----

LEGACY_SCHEMA = Path(__file__).with_name("legacy_schema.sql")
TOPICS = ("fan", "power", "vswr", "temperature", "reference")


class TopicEmbedder:
    """A tiny test embedder: one axis per topic word, so test results are easy to predict.

    "fan alarm" -> [1, 0, 0, 0, 0, ...]. It does not depend on your Lab 2.2 code.
    """

    name = "topic-test"
    dim = 768

    def embed_query(self, text: str) -> np.ndarray:
        """Count topic words; a small constant keeps the vector from being all zeros."""
        vector = np.zeros(self.dim, dtype=np.float32)
        words = text.lower().split()
        for axis, topic in enumerate(TOPICS):
            vector[axis] = sum(1.0 for word in words if word.startswith(topic))
        vector[-1] = 0.05
        return vector / np.linalg.norm(vector)

    def embed_documents(self, texts: Sequence[str]) -> np.ndarray:
        """Embed many texts."""
        return np.vstack([self.embed_query(text) for text in texts])


class FakeQueryEmbedder:
    """Stands in for QueryEmbedder in endpoint tests: records queries, returns a fixed mode."""

    def __init__(self, mode: str = "precomputed", column: str = "embedding") -> None:
        self.mode, self.column = mode, column
        self.queries: list[str] = []

    def embed_query(self, text: str) -> QueryVector:
        """A topic vector for the text."""
        self.queries.append(text)
        return QueryVector(TopicEmbedder().embed_query(text), self.column, self.mode)  # type: ignore[arg-type]


def sample_chunks() -> list[Chunk]:
    """Five small chunks on five different topics (two documents' versions, two sources)."""
    rows: list[tuple[str, Source, str, str | None, str, str]] = [
        (
            "slr5500-bsim-aa",
            "manual",
            "SLR5500",
            "MN001437A01-AA",
            "11.6.1.6 Fan installation",
            "Fan alarm: refit the fan module until both tabs snap.",
        ),
        (
            "slr5500-bsim-aa",
            "manual",
            "SLR5500",
            "MN001437A01-AA",
            "1.7 Basic troubleshooting",
            "Low power after a storm: check the Tx coax.",
        ),
        (
            "slr5500-bsim-aa",
            "manual",
            "SLR5500",
            "MN001437A01-AA",
            "1.9 Model chart",
            "VSWR rollback that stays after the coax is fixed: order PA kit PMTE4023.",
        ),
        (
            "slr5500-datasheet-2023",
            "manual",
            "SLR5500",
            "06-23",
            "2. General specifications",
            "Temperature range -30 to +60 C: above it the PA rolls back.",
        ),
        (
            "wo-sr-001037",
            "work_order",
            "SLR5500",
            None,
            "Work order SR-001037",
            "Reference lost: replaced the GPS surge arrestor.",
        ),
    ]
    return [
        Chunk(
            chunk_id=f"{doc}#{i}",
            doc_id=doc,
            source=source,
            model=model,
            version=version,
            section=section,
            text=text,
            metadata={"source_id": doc},
        )  # type: ignore[arg-type]
        for i, (doc, source, model, version, section, text) in enumerate(rows)
    ]


def index_rows(chunks: Sequence[Chunk]) -> list[IndexRow]:
    """IndexRows with TopicEmbedder vectors in both columns (no Lab 2.2 code needed)."""
    embedder = TopicEmbedder()
    rows = []
    for chunk in chunks:
        vector = embedder.embed_query(f"{chunk.section} {chunk.text}")
        digest = hashlib.sha256(f"{chunk.section}\n{chunk.text}".encode()).hexdigest()
        rows.append(IndexRow(chunk, digest, vector, vector, "topic-test"))
    return rows


def make_legacy_db(work_orders: int = 7) -> sqlite3.Connection:
    """An in-memory copy of the legacy schema with a few work orders, notes and parts."""
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(LEGACY_SCHEMA.read_text(encoding="utf-8"))
    conn.execute(
        "INSERT INTO sites VALUES ('SITE-0042', 'Harbor Point Hill', 'East', '1450 Quarry Road', "
        "'Harbor Point', '12345', 40.1, -80.2, 'Ada Landlord, (212) 555-0100', 'Escort', 'L-1', "
        "'2020-01-01')"
    )
    conn.execute(
        "INSERT INTO equipment VALUES (1, '524TQK0042', 'SLR5500', 'MDR10QCGANQ1AN', 'UHF', "
        "'R02.07.00', 'SITE-0042', 'R1-U10', '2021-05-01', 'AT-1', 'PO-1', 'W3')"
    )
    conn.execute(
        "INSERT INTO technicians VALUES ('TECH-0007', 'Dana Whitfield', '(212) 555-0142', "
        "'dana.whitfield@northwind-fs.example', 'Northwind Field Services', 'Millbrook', "
        "'2019-01-01')"
    )
    for n in range(work_orders):
        wo_id = 1001 + n
        conn.execute(
            "INSERT INTO work_orders (work_order_id, ticket_ref, equipment_id, site_id, "
            "technician_id, opened_at, closed_at, status, priority, symptom_code, symptom_text, "
            "root_cause, resolution_code, resolution_text, customer_contact, dispatch_notes, "
            "billing_code) VALUES "
            "(?, ?, 1, 'SITE-0042', 'TECH-0007', ?, ?, 'closed', 'P3', 'FAN_FAIL', "
            "'Fan 2 not spinning', 'Worn bearings', 'REPLACED_PART', 'Replaced fan module 2', "
            "'Ada Landlord, (212) 555-0100', 'Site at 1450 Quarry Road', 'BC-100')",
            (
                wo_id,
                f"SR-{wo_id:06d}",
                f"2026-03-{10 + n:02d}T08:00:00Z",
                f"2026-03-{11 + n:02d}T09:30:00Z",
            ),
        )
        conn.execute(
            "INSERT INTO work_order_notes (work_order_id, author_technician_id, created_at, body) "
            "VALUES (?, 'TECH-0007', ?, "
            "'Arrived on site. Called Dana Whitfield on (212) 555-0142.')",
            (wo_id, f"2026-03-{10 + n:02d}T08:40:00Z"),
        )
        conn.execute(
            "INSERT INTO work_order_notes (work_order_id, author_technician_id, created_at, body) "
            "VALUES (?, 'TECH-0007', ?, "
            "'RDAC alarm log clear after the fix; Status LED solid green.')",
            (wo_id, f"2026-03-{10 + n:02d}T09:20:00Z"),
        )
        conn.execute(
            "INSERT INTO parts_used (work_order_id, part_number, description, quantity, unit_cost) "
            "VALUES (?, 'NW-FAN-5K', 'SLR 5000 front fan module (stock)', 1, 48.0)",
            (wo_id,),
        )
    conn.commit()
    return conn


# ---- Day 3 ----


def shipped_index_rows(data_dir: Path) -> list[IndexRow]:
    """Every shipped chunk with its shipped Gemini and local vectors (what `make index` loads).

    Reads data/embeddings/ directly, so it needs none of the Lab 2 code.
    """
    import json

    folder = data_dir / "embeddings"
    gemini = np.load(folder / "gemini-embedding.npy")
    local = np.load(folder / "local-embedding.npy")
    rows = []
    lines = (folder / "chunks.jsonl").read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        record = json.loads(line)
        digest = record.pop("content_hash")
        rows.append(IndexRow(Chunk(**record), digest, gemini[i], local[i], "gemini-embedding-001"))
    return rows


def make_doc(
    chunk_id: str,
    text: str,
    *,
    score: float = 0.75,
    section: str = "11. SLR 5000 Series Maintenance > 11.6.1.6 Fan installation",
    version: str | None = "MN001437A01-AA",
    published: str | None = "2015-03-01",
    doc_id: str | None = None,
    mode: str = "precomputed",
) -> Any:
    """A retrieved chunk as a LangChain Document, with the metadata our retriever sets."""
    from langchain_core.documents import Document

    return Document(
        id=chunk_id,
        page_content=text,
        metadata={
            "chunk_id": chunk_id,
            "doc_id": doc_id or chunk_id.split("#")[0],
            "source": "manual",
            "model": "SLR5500",
            "version": version,
            "section": section,
            "score": score,
            "rrf_score": 0.03,
            "embedding_mode": mode,
            "published": published,
        },
    )


FAN_TEXT = (
    "Fan alarm after service. The usual cause is a fan cable left off its jumper cable.\n\n"
    "1. Push the fan module in until both tabs snap.\n2. Connect the fan cable to its jumper.\n"
    "3. Check that the alarm clears within 30 s."
)
POWER_TEXT = "Low transmit power after a storm: check the surge arrestor and the Tx coax."


def fan_docs() -> list[Any]:
    """Two retrieved chunks: the fan installation section and a low-power section."""
    return [
        make_doc("slr5500-bsim-aa#11-6-1-6-fan#0", FAN_TEXT, score=0.71),
        make_doc(
            "slr5500-bsim-aa#1-7-troubleshooting#0",
            POWER_TEXT,
            score=0.66,
            section="1. SLR 5000 Series Repeater > 1.7 Basic repeater level troubleshooting",
        ),
    ]


class StaticRetriever:
    """Builds a LangChain retriever that always returns the same docs and records queries."""

    @staticmethod
    def build(docs: Sequence[Any]) -> Any:
        """A BaseRetriever subclass instance; `.queries` lists what it was asked."""
        from langchain_core.retrievers import BaseRetriever

        class _Static(BaseRetriever):
            documents: list[Any]
            queries: list[Any] = []

            def _get_relevant_documents(self, query: Any, *, run_manager: Any) -> list[Any]:
                self.queries.append(query)
                return list(self.documents)

        return _Static(documents=list(docs), queries=[])


def sources_block(docs: Sequence[Any]) -> str:
    """The Sources block exactly as Lab 3.2's format_context writes it (for given-code tests)."""
    blocks = []
    for number, doc in enumerate(docs, start=1):
        m = doc.metadata
        blocks.append(
            f'<source n="{number}" id="{m["chunk_id"]}" doc="{m["doc_id"]}" '
            f'version="{m.get("version") or "-"}" published="{m.get("published") or "-"}" '
            f'section="{m["section"]}" '
            f'score="{m["score"]:.2f}">\n{doc.page_content.strip()}\n</source>'
        )
    return "\n\n".join(blocks)
