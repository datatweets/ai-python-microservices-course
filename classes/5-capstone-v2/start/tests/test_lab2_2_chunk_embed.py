"""Lab 2.2: chunk by structure, hash for provenance, embed locally, plan a re-index."""

from __future__ import annotations

import json

import numpy as np
import pytest

from app.config import Settings
from app.ingest.build import build_corpus
from app.ingest.chunking import (
    chunk_markdown,
    content_hash,
    overlap_tail,
    plan_reindex,
    split_sections,
)
from app.ingest.documents import SourceDocument
from app.paths import DataDirNotFoundError, find_data_dir
from app.services.embeddings import LocalEmbedder

pytestmark = pytest.mark.lab2_2

MANUAL = """\
Intro text before any heading.

# 11. Maintenance

Follow the steps in order.

## 11.5.2.4 Fan disassembly

Press the tab below the fan module.

## 11.6.1.6 Fan installation

Push until both tabs snap.

# 12. Installation

## 12.1.4.3 Ground connection

1. Use 8 AWG wire.
2. Connect it to the site ground.
"""


def doc(text: str = MANUAL, doc_id: str = "slr5500-bsim-aa") -> SourceDocument:
    """A small manual document."""
    return SourceDocument(
        doc_id=doc_id,
        source="manual",
        model="SLR5500",
        version="MN001437A01-AA",
        title="SLR 5500 Manual",
        text=text,
        metadata={"title": "SLR 5500 Manual"},
    )


def test_split_sections_keeps_the_heading_path() -> None:
    sections = split_sections(MANUAL)
    paths = [section.path for section in sections]
    assert paths == [
        (),
        ("11. Maintenance",),
        ("11. Maintenance", "11.5.2.4 Fan disassembly"),
        ("11. Maintenance", "11.6.1.6 Fan installation"),
        ("12. Installation", "12.1.4.3 Ground connection"),
    ], "A ## heading sits under the last # heading; empty sections (12. Installation) are skipped"
    assert sections[2].body == "Press the tab below the fan module.", (
        "Bodies are stripped, without the heading"
    )


def test_chunk_markdown_names_sections_and_copies_ids() -> None:
    chunks = chunk_markdown(doc())
    assert [c.section for c in chunks] == [
        "SLR 5500 Manual",
        "11. Maintenance",
        "11. Maintenance > 11.5.2.4 Fan disassembly",
        "11. Maintenance > 11.6.1.6 Fan installation",
        "12. Installation > 12.1.4.3 Ground connection",
    ], "Join the path with ' > '; text before the first heading uses the document title"
    first = chunks[2]
    assert first.chunk_id == "slr5500-bsim-aa#11-maintenance-11-5-2-4-fan-disassembly#0"
    assert (first.doc_id, first.source, first.model, first.version) == (
        "slr5500-bsim-aa",
        "manual",
        "SLR5500",
        "MN001437A01-AA",
    )
    assert first.metadata == {"title": "SLR 5500 Manual"}


def test_long_sections_are_split_by_size_with_overlap() -> None:
    paragraphs = "\n\n".join(f"Paragraph {i} " + "word " * 40 for i in range(6))
    chunks = chunk_markdown(doc(f"# Long\n\n{paragraphs}"), max_chars=500, overlap=60)
    assert len(chunks) > 1, "A section longer than max_chars must become several chunks"
    assert [c.chunk_id.rsplit("#", 1)[1] for c in chunks] == [str(i) for i in range(len(chunks))]
    for chunk in chunks:
        assert len(chunk.text) <= 500 + 60 + 2, "Each piece is at most max_chars (+ the overlap)"
    for previous, chunk in zip(chunks, chunks[1:], strict=False):
        assert chunk.text.startswith(overlap_tail(previous.text, 60) + "\n\n"), (
            "Each later chunk starts with overlap_tail(previous piece, overlap) + a blank line"
        )


def test_a_long_table_keeps_its_header_in_every_piece() -> None:
    header = "| Pin | Assignment | Signal |\n|---|---|---|\n"
    rows = "".join(f"| {i} | GPIO {i} | {'open collector output ' * 3}|\n" for i in range(30))
    chunks = chunk_markdown(doc(f"# Aux pinout\n\n{header}{rows}"), max_chars=800, overlap=100)
    assert len(chunks) > 1, "The table is longer than max_chars, so it must be split"
    for chunk in chunks:
        assert chunk.text.startswith("| Pin | Assignment | Signal |"), (
            "Tables get no overlap, header first"
        )


def test_content_hash_is_stable_and_changes_with_content() -> None:
    first, second = chunk_markdown(doc())[2:4]
    digest = content_hash(first)
    assert len(digest) == 64 and int(digest, 16) >= 0, "Use hashlib.sha256(...).hexdigest()"
    assert content_hash(first) == digest, "Same chunk, same hash"
    assert content_hash(first) != content_hash(second)
    edited = first.model_copy(update={"text": first.text + " Torque 2.3 N-m."})
    assert content_hash(edited) != digest, "Changing the text must change the hash"


def test_local_embedder_returns_unit_vectors_of_768() -> None:
    vector = LocalEmbedder().embed("Fan alarm on the SLR 5500")
    assert isinstance(vector, np.ndarray) and vector.shape == (768,), "Return a numpy array of 768"
    assert vector.dtype == np.float32
    assert np.linalg.norm(vector) == pytest.approx(1.0, abs=1e-5), "L2-normalize with normalize()"


def test_local_embedder_is_deterministic_across_instances() -> None:
    a = LocalEmbedder().embed("VSWR high after rain")
    b = LocalEmbedder().embed("VSWR high after rain")
    assert np.array_equal(a, b), "Use hashlib (blake2b), not hash(): hash() changes every run"


def test_local_embedder_matches_a_known_vector() -> None:
    vector = LocalEmbedder().embed("PA fan alarm")
    expected = {293: -0.5774, 411: 0.5774, 653: 0.5774}  # pa, fan, alarm: same on every machine
    assert {int(i): round(float(vector[i]), 4) for i in np.nonzero(vector)[0]} == expected, (
        "Use hashlib.blake2b as the TODO shows. Python's hash() is salted per process, so the "
        "vectors would change on every run and never match the shipped ones"
    )


def test_local_embedder_puts_shared_words_closer() -> None:
    embedder = LocalEmbedder()
    query = embedder.embed("PA fan alarm")
    related = embedder.embed("The PA fan alarm is raised when a fan stops")
    unrelated = embedder.embed("Reference LED off after a storm")
    assert float(query @ related) > float(query @ unrelated) + 0.2, "Shared words -> higher cosine"


def test_plan_reindex_finds_inserts_updates_deletes() -> None:
    chunks = chunk_markdown(doc())
    existing = {c.chunk_id: content_hash(c) for c in chunks[:3]}
    existing[chunks[1].chunk_id] = "old-hash"
    existing["slr5500-bsim-aa#gone#0"] = "whatever"
    plan = plan_reindex(existing, chunks)
    assert [c.chunk_id for c in plan.insert] == [c.chunk_id for c in chunks[3:]]
    assert [c.chunk_id for c in plan.update] == [chunks[1].chunk_id]
    assert plan.delete == ["slr5500-bsim-aa#gone#0"]
    assert plan.unchanged == 2
    again = plan_reindex({c.chunk_id: content_hash(c) for c in chunks}, chunks)
    assert (again.insert, again.update, again.delete, again.unchanged) == ([], [], [], len(chunks))


def test_your_corpus_matches_the_shipped_embeddings(settings: Settings) -> None:
    try:
        data_dir = find_data_dir(settings)
    except DataDirNotFoundError:
        pytest.skip("The course data/ folder was not found")
    shipped_file = data_dir / "embeddings" / "chunks.jsonl"
    if not shipped_file.exists():
        pytest.skip("data/embeddings/chunks.jsonl is missing")
    shipped = [json.loads(line) for line in shipped_file.read_text(encoding="utf-8").splitlines()]
    mine = build_corpus(data_dir).chunks
    assert len(mine) == len(shipped), (
        f"You make {len(mine)} chunks; the shipped index has {len(shipped)}"
    )
    for chunk, row in zip(mine, shipped, strict=True):
        assert chunk.chunk_id == row["chunk_id"], (
            f"Chunk id differs: {chunk.chunk_id} vs {row['chunk_id']}"
        )
        differs = (
            f"{chunk.chunk_id}: your text differs from the shipped chunk (left: yours, right: "
            "shipped), so its shipped vector can't be reused. Compare your chunker/redaction "
            "with the lab steps."
        )
        assert chunk.section == row["section"], differs
        assert chunk.text.splitlines() == row["text"].splitlines(), differs
        assert content_hash(chunk) == row["content_hash"], (
            f"{chunk.chunk_id}: section and lines match, but the content hash doesn't. Check "
            'content_hash (sha256 of f"{section}\\n{text}", Step 3) and trailing whitespace.'
        )


# ---- Given embedders (read them; they show the cost rules in code) ----


class FakeGeminiModels:
    """Records embed_content calls like google.genai's client.models."""

    def __init__(self) -> None:
        self.calls: list[tuple[int, str, int]] = []

    def embed_content(self, *, model: str, contents: list[str], config: object):  # noqa: ANN201
        from types import SimpleNamespace

        self.calls.append((len(contents), config.task_type, config.output_dimensionality))  # type: ignore[attr-defined]
        values = [[float(i + 1)] * 768 for i in range(len(contents))]
        return SimpleNamespace(embeddings=[SimpleNamespace(values=v) for v in values])


def test_gemini_embedder_batches_and_sets_task_types() -> None:
    from types import SimpleNamespace

    from app.services.embeddings import GeminiEmbedder

    models = FakeGeminiModels()
    embedder = GeminiEmbedder(SimpleNamespace(models=models), "gemini-embedding-001")
    vectors = embedder.embed_documents([f"chunk {i}" for i in range(230)])
    assert vectors.shape == (230, 768)
    assert models.calls == [
        (100, "RETRIEVAL_DOCUMENT", 768),
        (100, "RETRIEVAL_DOCUMENT", 768),
        (30, "RETRIEVAL_DOCUMENT", 768),
    ], "100 texts per request"
    assert np.linalg.norm(embedder.embed_query("fan")) == pytest.approx(1.0, abs=1e-5)
    assert models.calls[-1] == (1, "RETRIEVAL_QUERY", 768) and embedder.calls == 4


def test_query_embedder_follows_the_offline_rule(tmp_path) -> None:  # noqa: ANN001
    from app.services.embeddings import PrecomputedEmbedder, QueryEmbedder

    (tmp_path / "manifest.json").write_text(
        json.dumps({"model": "gemini-embedding-001", "dimension": 768})
    )
    cached = [0.0] * 767 + [1.0]
    (tmp_path / "query-cache.jsonl").write_text(
        json.dumps({"query": "PA fan alarm", "embedding": cached}) + "\n"
    )
    shipped = PrecomputedEmbedder(tmp_path)
    offline = QueryEmbedder("precomputed", precomputed=shipped)
    hit = offline.embed_query("  pa FAN   alarm ")
    assert (hit.mode, hit.column) == ("precomputed", "embedding"), (
        "Cache matches ignore case and spaces"
    )
    assert hit.vector[-1] == 1.0
    miss = offline.embed_query("something nobody cached")
    assert (miss.mode, miss.column) == ("local-fallback", "embedding_local")
    local = QueryEmbedder("local").embed_query("PA fan alarm")
    assert (local.mode, local.column) == ("local", "embedding_local")
