"""Test doubles and small builders shared by the tests."""

from __future__ import annotations

import copy
import hashlib
import io
import json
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
    "equipment": {"model": "RX-200", "serialNumber": "NW-7Q2K9P4M", "firmwareVersion": "4.2.1"},
    "symptoms": ["PA fan alarm", "Tx power low"],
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


# ---- Class 2 ----

LEGACY_SCHEMA = Path(__file__).with_name("legacy_schema.sql")
TOPICS = ("fan", "power", "vswr", "temperature", "sync")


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
    """Five small chunks on five different topics (two models, two sources)."""
    rows: list[tuple[str, Source, str, str | None, str, str]] = [
        (
            "rx-200-manual-v3.1",
            "manual",
            "RX-200",
            "3.1",
            "5.1 PA fan alarm",
            "Fan stopped: reseat the fan connector J7.",
        ),
        (
            "rx-200-manual-v3.1",
            "manual",
            "RX-200",
            "3.1",
            "5.2 Low power",
            "Low power after a storm: check the jumper.",
        ),
        (
            "rx-300-manual-v2.0",
            "manual",
            "RX-300",
            "2.0",
            "5.3 VSWR",
            "VSWR warning E-35 at 2.0:1: check the connector.",
        ),
        (
            "px-50-manual-v1.4",
            "manual",
            "PX-50",
            "1.4",
            "6.2 Temperature",
            "Temperature too high: clean the heatsink fins.",
        ),
        (
            "wo-sr-001037",
            "work_order",
            "RX-300",
            None,
            "Work order SR-001037",
            "Sync lost: replaced the GNSS surge arrestor.",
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
        "INSERT INTO equipment VALUES (1, 'NW-7Q2K9P4M', 'RX-200', '4.2.1', 'SITE-0042', 'R1-U10', "
        "'2021-05-01', 'AT-1', 'PO-1', 'W3')"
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
            "(?, ?, 1, 'SITE-0042', 'TECH-0007', ?, ?, 'closed', 'P3', 'PA_FAN_FAIL', "
            "'Fan 2 not spinning', 'Worn bearings', 'REPLACED_PART', 'Replaced PA fan assembly', "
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
            "VALUES (?, 'TECH-0007', ?, 'Fan tach readings 3100 rpm and 3200 rpm after the fix.')",
            (wo_id, f"2026-03-{10 + n:02d}T09:20:00Z"),
        )
        conn.execute(
            "INSERT INTO parts_used (work_order_id, part_number, description, quantity, unit_cost) "
            "VALUES (?, 'NW-FAN-200', 'PA fan assembly (2 fans + harness)', 1, 86.0)",
            (wo_id,),
        )
    conn.commit()
    return conn


# ---- Class 3 ----


def shipped_index_rows(data_dir: Path) -> list[IndexRow]:
    """Every shipped chunk with its shipped Gemini and local vectors (what `make index` loads).

    Reads data/embeddings/ directly, so it needs none of the Lab 2 code.
    """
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
    section: str = "5. Troubleshooting > 5.1 PA fan alarm (PA_FAN_FAIL)",
    version: str | None = "3.1",
    doc_id: str | None = None,
    supersedes: str | None = None,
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
            "model": "RX-200",
            "version": version,
            "section": section,
            "score": score,
            "rrf_score": 0.03,
            "embedding_mode": mode,
            "supersedes": supersedes,
        },
    )


FAN_TEXT = (
    "Fan stopped or below 2400 rpm. The usual cause is a loose fan connector J7 or J8.\n\n"
    "1. Put the transmitter in standby.\n2. Reseat J7 and J8.\n"
    "3. Check that the alarm clears within 30 s."
)
POWER_TEXT = "Low transmit power after a storm: check the surge arrestor and the RF jumper."


def fan_docs() -> list[Any]:
    """Two retrieved chunks: the RX-200 fan alarm section and the low-power section."""
    return [
        make_doc("rx-200-manual-v3.1#5-1-pa-fan#0", FAN_TEXT, score=0.71),
        make_doc(
            "rx-200-manual-v3.1#5-2-low-power#0",
            POWER_TEXT,
            score=0.66,
            section="5. Troubleshooting > 5.2 Low transmit power (TX_POWER_LOW)",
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
            f'version="{m.get("version") or "-"}" section="{m["section"]}" '
            f'score="{m["score"]:.2f}">\n{doc.page_content.strip()}\n</source>'
        )
    return "\n\n".join(blocks)


# ---- Class 4 ----


class ScriptedVisionModel:
    """A vision model that always gives the same reply and records what it was sent."""

    def __init__(self, reply: dict[str, Any] | str, provider: str = "fake") -> None:
        self.reply = reply if isinstance(reply, str) else json.dumps(reply)
        self.provider = provider
        self.model = "scripted-vision"
        self.calls: list[dict[str, Any]] = []

    def generate(self, contents: Any, *, schema: Any, image_sha256: str) -> Any:
        """Record the call; return the scripted text."""
        from app.services.multimodal import ModelReply

        self.calls.append({"contents": list(contents), "schema": schema, "sha256": image_sha256})
        return ModelReply(self.reply, self.provider, self.model, 800, 40)  # type: ignore[arg-type]


class ScriptedSpeechToText:
    """Speech-to-text that 'hears' a fixed text and counts its calls."""

    def __init__(self, transcript: str, provider: str = "fake") -> None:
        self.transcript, self.provider = transcript, provider
        self.model = "scripted-stt"
        self.calls = 0

    def transcribe(self, wav: bytes) -> Any:
        """The fixed text."""
        from app.services.multimodal import ModelReply

        self.calls += 1
        return ModelReply(self.transcript, self.provider, self.model)  # type: ignore[arg-type]


class RecordingTextToSpeech:
    """Text-to-speech that remembers every text it was asked to say (and makes a tone)."""

    def __init__(self) -> None:
        self.model, self.voice = "recording-tts", "tone"
        self.texts: list[str] = []

    def synthesize(self, text: str) -> Any:
        """A short tone; the text is kept in self.texts."""
        from app.services.audio import tone_wav
        from app.services.multimodal import SpeechAudio

        self.texts.append(text)
        return SpeechAudio(tone_wav(0.2), "fake")


def make_photo(
    width: int, height: int, *, orientation: int | None = None, gps: bool = False
) -> bytes:
    """A JPEG 'phone photo', optionally with an EXIF orientation and a GPS position."""
    image = Image.new("RGB", (width, height), color=(120, 130, 140))
    for x in range(0, width, max(1, width // 8)):  # some detail, so it isn't one flat colour
        image.paste((200, 40, 40), (x, 0, min(width, x + 3), height))
    exif = Image.Exif()
    exif[0x010F] = "Northwind PhoneCam"  # Make
    if orientation is not None:
        exif[0x0112] = orientation
    if gps:
        exif[0x8825] = {1: "N", 2: (40.0, 26.0, 46.0), 3: "W", 4: (79.0, 58.0, 56.0)}
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    return buffer.getvalue()


def pcm_tone(seconds: float, rate: int = 16_000) -> bytes:
    """Raw PCM16 mono samples of a quiet tone (no header), like a microphone stream."""
    from app.services.audio import tone_wav, wav_pcm

    return wav_pcm(tone_wav(seconds, rate=rate))


def diagnosis_response(
    *, status: str = "answered", summary: str = "Reseat the fan connector J7.", tokens: int = 1500
) -> Any:
    """A DiagnosisResponse as /diagnose would return it."""
    from app.models.diagnosis import DiagnosisResponse

    return DiagnosisResponse.model_validate(
        {
            "answerId": "a-1",
            "status": status,
            "summary": summary,
            "steps": [{"order": 1, "action": "Reseat J7.", "citations": ["rx-200#1"]}]
            if status == "answered"
            else [],
            "citations": [],
            "warnings": [],
            "usage": {"inputTokens": tokens, "outputTokens": 100, "estCostUsd": 0.0002},
            "provider": "recorded",
        }
    )


def unit_vector(angle_degrees: float, dim: int = 768) -> np.ndarray:
    """A unit vector at this angle from the first axis (cosine distance = 1 - cos(angle))."""
    import math

    vector = np.zeros(dim, dtype=np.float32)
    vector[0] = math.cos(math.radians(angle_degrees))
    vector[1] = math.sin(math.radians(angle_degrees))
    return vector
