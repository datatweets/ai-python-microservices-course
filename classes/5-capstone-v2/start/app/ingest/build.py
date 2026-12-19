"""`make index`: build or refresh the knowledge index. Given code.

    uv run python -m app.ingest.build --embedder precomputed   (default: no API calls)
    uv run python -m app.ingest.build --embedder local         (offline, lexical vectors only)
    uv run python -m app.ingest.build --embedder gemini        (live API calls, trainer only)

Steps: load manuals -> flatten + redact work orders -> redact logs -> chunk -> compare
content hashes with the database (plan_reindex) -> embed only what changed -> upsert ->
delete what disappeared -> record the run. Run it twice: the second run changes nothing.
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np
import psycopg

from app.config import Settings, get_settings
from app.db.connection import CONNECT_TIMEOUT_SECONDS, connect, init_schema, postgres_fix
from app.ingest.chunking import (
    DEFAULT_MAX_CHARS,
    DEFAULT_OVERLAP,
    ReindexPlan,
    chunk_markdown,
    content_hash,
    plan_reindex,
)
from app.ingest.documents import Chunk, SourceDocument
from app.ingest.flatten import iter_work_order_documents, load_technician_names, open_legacy_db
from app.ingest.logs import load_log_documents
from app.ingest.manuals import load_manuals
from app.paths import find_data_dir
from app.services import retrieval
from app.services.embeddings import (
    GeminiEmbedder,
    LocalEmbedder,
    PrecomputedEmbedder,
    embedding_input,
)
from app.tls import configure_tls

EmbedderName = Literal["local", "precomputed", "gemini"]


@dataclass
class Corpus:
    """Everything that goes into the index, before embedding."""

    documents: list[SourceDocument]
    chunks: list[Chunk]
    redactions: dict[str, int] = field(default_factory=dict)

    def count(self, source: str) -> int:
        """How many documents of one source."""
        return sum(1 for doc in self.documents if doc.source == source)


def build_corpus(
    data_dir: Path, *, max_chars: int = DEFAULT_MAX_CHARS, overlap: int = DEFAULT_OVERLAP
) -> Corpus:
    """Load, clean and chunk every source. Same input, same chunks (ids and text)."""
    redactions: dict[str, int] = {}
    documents = load_manuals(data_dir / "manuals")
    legacy = open_legacy_db(data_dir / "legacy" / "service_history.sqlite")
    try:
        names = load_technician_names(legacy)
        documents += iter_work_order_documents(
            legacy, known_names=names, redaction_counts=redactions
        )
    finally:
        legacy.close()
    documents += load_log_documents(
        data_dir / "logs", known_names=names, redaction_counts=redactions
    )
    chunks = [chunk for doc in documents for chunk in chunk_markdown(doc, max_chars, overlap)]
    return Corpus(documents, chunks, redactions)


def semantic_vectors(
    embedder: EmbedderName,
    chunks: list[Chunk],
    hashes: list[str],
    settings: Settings,
    data_dir: Path,
) -> tuple[list[np.ndarray | None], str | None, str]:
    """Semantic vectors for these chunks, the model that made them, and a report line."""
    if not chunks:
        return [], None, "nothing changed, nothing to embed"
    if embedder == "local":
        return [None] * len(chunks), None, "no semantic vectors (local only)"
    if embedder == "precomputed":
        shipped = PrecomputedEmbedder(data_dir / "embeddings", settings.embedding_dim)
        vectors = [shipped.vector_for_hash(h) for h in hashes]
        found = sum(v is not None for v in vectors)
        line = f"{found}/{len(chunks)} found in data/embeddings ({shipped.name})"
        if found < len(chunks):
            line += (
                f"\n  ! {len(chunks) - found} chunks have no shipped vector: their text differs"
                " from the shipped chunks.\n    They are searchable with local vectors only."
                " Check that your chunker and redaction match the lab (`make lab N=2`)."
            )
        return vectors, shipped.name, line
    from app.services.genai_client import build_genai_client

    gemini = GeminiEmbedder(
        build_genai_client(settings), settings.embedding_model, settings.embedding_dim
    )
    matrix = gemini.embed_documents([embedding_input(chunk) for chunk in chunks])
    return (
        list(matrix),
        gemini.name,
        f"{len(chunks)} embedded live with {gemini.name} ({gemini.calls} API calls)",
    )


def existing_hashes(
    existing: dict[str, tuple[str, str | None]], model: str | None, full: bool
) -> dict[str, str]:
    """chunk_id -> hash; rows made by another embedding model count as changed."""
    return {
        chunk_id: (old_hash if (old_model == model and not full) else f"stale:{old_hash}")
        for chunk_id, (old_hash, old_model) in existing.items()
    }


def apply_plan(
    conn: psycopg.Connection,
    plan: ReindexPlan,
    embedder: EmbedderName,
    settings: Settings,
    data_dir: Path,
) -> str:
    """Embed the inserts and updates, upsert them, delete removed chunks. Returns a report line."""
    todo = plan.insert + plan.update
    hashes = [content_hash(chunk) for chunk in todo]
    local = LocalEmbedder(settings.embedding_dim).embed_documents(
        [embedding_input(c) for c in todo]
    )
    vectors, model, report = semantic_vectors(embedder, todo, hashes, settings, data_dir)
    rows = [
        retrieval.IndexRow(chunk, digest, vector, local_vector, model)
        for chunk, digest, vector, local_vector in zip(todo, hashes, vectors, local, strict=True)
    ]
    retrieval.upsert_chunks(conn, rows)
    retrieval.delete_chunks(conn, plan.delete)
    return report


def model_for(embedder: EmbedderName, settings: Settings, data_dir: Path) -> str | None:
    """Which model this run's semantic vectors come from (None for local)."""
    if embedder == "local":
        return None
    if embedder == "precomputed":
        return PrecomputedEmbedder(data_dir / "embeddings", settings.embedding_dim).name
    return settings.embedding_model


def run(embedder: EmbedderName, *, full: bool = False, dry_run: bool = False) -> int:
    """Build the corpus and bring the index up to date. Returns a process exit code."""
    started = time.perf_counter()
    settings = get_settings()
    configure_tls(settings)
    data_dir = find_data_dir(settings)
    corpus = build_corpus(data_dir)
    print(f"Data: {data_dir}")
    print(
        f"Loaded {corpus.count('manual')} manuals, {corpus.count('work_order')} work orders, "
        f"{corpus.count('log')} device-log weeks"
    )
    print("Redacted: " + ", ".join(f"{n} {tag}" for tag, n in sorted(corpus.redactions.items())))
    print(
        f"Chunked into {len(corpus.chunks)} chunks "
        f"(max_chars={DEFAULT_MAX_CHARS}, overlap={DEFAULT_OVERLAP})"
    )
    try:
        if dry_run:
            conn = psycopg.connect(settings.database_url, connect_timeout=CONNECT_TIMEOUT_SECONDS)
            conn.read_only = True
        else:
            conn = connect(settings.database_url)
    except psycopg.OperationalError:
        print(f"\n✘ Can't reach the knowledge database. {postgres_fix()}")
        return 2
    with conn:
        if dry_run:
            table = conn.execute("SELECT to_regclass('knowledge_chunks')").fetchone()
            existing = retrieval.fetch_existing(conn) if table and table[0] else {}
        else:
            init_schema(conn)
            existing = retrieval.fetch_existing(conn)
        model = model_for(embedder, settings, data_dir)
        plan = plan_reindex(existing_hashes(existing, model, full), corpus.chunks)
        print(f"Plan: {plan.summary()}")
        if dry_run:
            print("Dry run: nothing written.")
            return 0
        report = apply_plan(conn, plan, embedder, settings, data_dir)
        print(f"Embedder {embedder}: {report}")
        counts = {
            "inserted": len(plan.insert),
            "updated": len(plan.update),
            "deleted": len(plan.delete),
            "unchanged": plan.unchanged,
        }
        retrieval.record_index_run(conn, embedder, counts)
        if plan.insert or plan.update or plan.delete:
            retrieval.vacuum_index(conn)
        per_source = ", ".join(
            f"{n} {source}" for source, n in retrieval.count_chunks(conn).items()
        )
        print(
            f"Index now holds {per_source}. Index version {retrieval.current_index_version(conn)}."
        )
    print(f"Done in {time.perf_counter() - started:.1f} s.")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Build or refresh the knowledge index.")
    parser.add_argument(
        "--embedder",
        choices=["local", "precomputed", "gemini"],
        default=None,
        help="default: FIELDASSIST_EMBEDDING_PROVIDER (precomputed)",
    )
    parser.add_argument(
        "--full", action="store_true", help="re-embed every chunk, not just changes"
    )
    parser.add_argument("--dry-run", action="store_true", help="show the plan, write nothing")
    args = parser.parse_args(argv)
    embedder = args.embedder or get_settings().embedding_provider
    return run(embedder, full=args.full, dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
