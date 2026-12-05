"""Pre-compute the embeddings in data/embeddings/ (trainer only: needs a Gemini key).

The chunks come from the Class 2 solution's own code (flatten, redact, chunk), so chunk
ids and content hashes match what `make index` produces. Run it from a Class 2 solution:

    cd classes/2-vector-search/solution        (or the trainer's solutions/class-2)
    FIELDASSIST_GOOGLE_API_KEY=... uv run python ../../../data/scripts/make_embeddings.py --app-dir .

Cost: vectors already in data/embeddings/ are reused by content hash, so a re-run only
embeds chunks or queries that changed. A full run is about 7 batched requests (cents).
Use --local-only to refresh the local vectors and chunks.jsonl without any API call
(it fails if a chunk would need a new Gemini vector).

Writes:
  chunks.jsonl          one chunk per line (row i <-> row i of each .npy file)
  gemini-embedding.npy  float32 (n, 768), gemini-embedding-001, RETRIEVAL_DOCUMENT, L2-normalized
  local-embedding.npy   float32 (n, 768), LocalEmbedder (hashed bag-of-words), L2-normalized
  query-cache.jsonl     golden questions + common technician queries, RETRIEVAL_QUERY
  manifest.json         model, dimension, task types, chunker settings, date
  README.md             the same, for people
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np

DATA_DIR = Path(__file__).resolve().parent.parent
OUT = DATA_DIR / "embeddings"
PROGRESS = OUT / ".progress.jsonl"  # vectors fetched so far; deleted after a successful run

# The free tier counts every text in a batch as one request: 100 per minute. So we send
# at most 90 texts per call and wait a minute between calls. A paid key could go faster.
BATCH = 45
PAUSE_SECONDS = 65


def patient_batch(gemini, texts, task_type):  # noqa: ANN001
    """One batched call; on a 429, wait a full minute (the free-tier window) and try again."""
    from app.errors import EmbeddingServiceUnavailableError

    for attempt in range(4):
        try:
            return gemini._embed_batch(texts, task_type)
        except EmbeddingServiceUnavailableError as exc:
            if "429" not in str(exc) or attempt == 3:
                raise
            print(f"  rate limited; waiting {PAUSE_SECONDS} s", flush=True)
            time.sleep(PAUSE_SECONDS)
    raise RuntimeError("unreachable")

# Queries a technician (or a lab step, or a curl example) is likely to type.
COMMON_QUERIES = [
    "PA fan alarm",
    "PA_FAN_FAIL",
    "fan not spinning",
    "how to replace the PA fan",
    "fan screw torque",
    "TX power low",
    "TX_POWER_LOW after storm",
    "low output power",
    "VSWR high",
    "VSWR_HIGH after rain",
    "water in the antenna connector",
    "how to measure reflected power",
    "TEMP_HIGH",
    "radio overheating",
    "shelter too hot",
    "clean the air filter",
    "SYNC_LOSS",
    "lost GPS timing",
    "how long does holdover last",
    "GNSS antenna fault",
    "E-41",
    "what does E-27 mean",
    "hot swap fan module RX-300",
    "replace PA module PX-50",
    "PX-50 fan tray alarm",
    "cover interlock",
    "bypass the interlock",
    "front panel LEDs",
    "firmware 4.2.1 fixes",
    "DC input voltage low",
    "battery string weak",
    "surge arrestor replaced",
]

# Class 4: the cache demo's paraphrases (`make demo-cache` asks the golden question, then
# one of these: a semantic cache hit needs both in the same vector space).
CLASS4_PARAPHRASES = [
    "My amplifier's cooling fan has stopped and the front panel fan light is blinking red. "
    "What do I check first?",
    "The RX-300 has lost its GPS reference. How long can it keep transmitting by itself?",
]


def class4_queries() -> list[str]:
    """Class 4: the recorded voice transcripts (data/audio/transcripts.json) + paraphrases."""
    path = DATA_DIR / "audio" / "transcripts.json"
    clips = json.loads(path.read_text(encoding="utf-8"))["clips"] if path.exists() else []
    heard = [c["recorded"]["transcript"] for c in clips if "recorded" in c]
    return heard + CLASS4_PARAPHRASES


def load_jsonl(path: Path) -> list[dict]:
    """Read a JSON-lines file (empty list if it doesn't exist)."""
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def previous_document_vectors() -> dict[str, np.ndarray]:
    """content_hash -> Gemini vector from the last run, so unchanged chunks cost nothing."""
    rows = load_jsonl(OUT / "chunks.jsonl")
    if not rows or not (OUT / "gemini-embedding.npy").exists():
        return {}
    matrix = np.load(OUT / "gemini-embedding.npy")
    return {row["content_hash"]: matrix[i] for i, row in enumerate(rows)}


def chunk_rows(chunks, content_hash) -> list[dict]:  # noqa: ANN001 (Class 2 types, imported late)
    """The chunks.jsonl rows."""
    return [
        {
            "chunk_id": c.chunk_id, "doc_id": c.doc_id, "source": c.source, "model": c.model,
            "version": c.version, "section": c.section, "text": c.text,
            "content_hash": content_hash(c), "metadata": c.metadata,
        }
        for c in chunks
    ]


def load_progress() -> dict[str, np.ndarray]:
    """Vectors saved by an interrupted run (content_hash -> vector)."""
    return {row["hash"]: np.asarray(row["v"], np.float32) for row in load_jsonl(PROGRESS)}


def document_vectors(rows, inputs, gemini, local_only):  # noqa: ANN001
    """Reuse old vectors by hash; embed only the missing ones, throttled for the free tier."""
    old = {**previous_document_vectors(), **load_progress()}
    missing = sorted({row["content_hash"]: i for i, row in enumerate(rows)
                      if row["content_hash"] not in old}.values())
    if missing and local_only:
        raise SystemExit(f"{len(missing)} chunks need new Gemini vectors; run without --local-only.")
    OUT.mkdir(parents=True, exist_ok=True)
    for start in range(0, len(missing), BATCH):
        if start:
            time.sleep(PAUSE_SECONDS)
        batch = missing[start : start + BATCH]
        matrix = patient_batch(gemini, [inputs[i] for i in batch], "RETRIEVAL_DOCUMENT")
        with PROGRESS.open("a", encoding="utf-8") as progress:
            for i, vector in zip(batch, matrix, strict=True):
                old[rows[i]["content_hash"]] = vector
                progress.write(json.dumps({"hash": rows[i]["content_hash"],
                                           "v": [float(x) for x in vector]}) + "\n")
        print(f"  embedded {min(start + BATCH, len(missing))}/{len(missing)} chunks", flush=True)
    vectors = [old[row["content_hash"]] for row in rows]
    print(f"document vectors: {len(rows) - len(missing)} reused, {len(missing)} embedded")
    return np.vstack(vectors).astype(np.float32)


def query_cache(golden: list[dict], gemini, local_only, query_key) -> list[dict]:  # noqa: ANN001
    """Golden questions + common queries, embedded as RETRIEVAL_QUERY (reused when present)."""
    old = {query_key(row["query"]): row for row in load_jsonl(OUT / "query-cache.jsonl")}
    wanted = [(g["question"], "golden") for g in golden] + [(q, "common") for q in COMMON_QUERIES]
    seen = {query_key(text) for text, _ in wanted}
    for text in class4_queries():  # skip any that are already golden questions
        if query_key(text) not in seen:
            wanted.append((text, "class4"))
            seen.add(query_key(text))
    missing = [text for text, _ in wanted if query_key(text) not in old]
    if missing and local_only:
        raise SystemExit(f"{len(missing)} queries need new Gemini vectors; run without --local-only.")
    fresh = {}
    if missing:
        for start in range(0, len(missing), BATCH):
            time.sleep(PAUSE_SECONDS)  # the previous batch used this minute's quota
            batch = missing[start : start + BATCH]
            matrix = patient_batch(gemini, batch, "RETRIEVAL_QUERY")
            fresh.update({query_key(t): v for t, v in zip(batch, matrix, strict=True)})
    print(f"query vectors: {len(wanted) - len(missing)} reused, {len(missing)} embedded")
    rows = []
    for text, kind in wanted:
        key = query_key(text)
        vector = fresh[key] if key in fresh else np.asarray(old[key]["embedding"], np.float32)
        rows.append({"query": text, "kind": kind, "embedding": [round(float(x), 7) for x in vector]})
    return rows


README = """\
# Pre-computed embeddings

Generated by `data/scripts/make_embeddings.py` on {date}. Do not edit by hand.

| Item | Value |
|---|---|
| Embedding model | `{model}` (Gemini API) |
| Dimension | {dim} (`output_dimensionality={dim}`), vectors L2-normalized |
| Document task type | `RETRIEVAL_DOCUMENT` |
| Query task type | `RETRIEVAL_QUERY` |
| Chunker | Class 2 `chunk_markdown`, max_chars={max_chars}, overlap={overlap} |
| Embedded text | `embedding_input(chunk)`: manual title > section path, blank line, chunk text |
| Chunks | {n_chunks} ({per_source}) |
| Cached queries | {n_queries} ({n_golden} golden questions + {n_common} common queries + {n_class4} Class 4 voice transcripts and paraphrases) |

## Files

- `chunks.jsonl`: one chunk per line: `chunk_id, doc_id, source, model, version, section,
  text, content_hash, metadata`. Row *i* matches row *i* of both `.npy` files.
- `gemini-embedding.npy`: float32, shape ({n_chunks}, {dim}). Load with `numpy.load`.
- `local-embedding.npy`: float32, shape ({n_chunks}, {dim}), from the deterministic
  `LocalEmbedder` (hashed bag-of-words). DATA_SPEC calls this the "fake" embedding.
- `query-cache.jsonl`: `{{query, kind, embedding}}`. Queries match after lower-casing and
  collapsing spaces. A query that is not here falls back to `LocalEmbedder` in offline mode.
- `manifest.json`: the table above, for code.

`make index EMBEDDER=precomputed` looks vectors up by `content_hash`, so a chunk whose
text changed (an edited manual, a different chunker) gets no shipped vector: the index
command reports how many.

Regenerate (trainer, needs a key; reuses unchanged vectors, so re-runs are nearly free):
`cd solutions/class-2 && FIELDASSIST_GOOGLE_API_KEY=... uv run python <course>/data/scripts/make_embeddings.py --app-dir .`
"""


def main() -> int:
    """Build every file in data/embeddings/."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--app-dir", type=Path, required=True, help="a Class 2 solution folder")
    parser.add_argument("--local-only", action="store_true", help="no API calls")
    args = parser.parse_args()
    sys.path.insert(0, str(args.app_dir.resolve()))

    from app.config import Settings
    from app.ingest.build import build_corpus
    from app.ingest.chunking import DEFAULT_MAX_CHARS, DEFAULT_OVERLAP, content_hash
    from app.services.embeddings import GeminiEmbedder, LocalEmbedder, embedding_input, query_key
    from app.tls import configure_tls

    import app.services.embeddings as embeddings_module

    # No quick in-app 429 retries here: failed calls count against the free-tier window too.
    embeddings_module.RATE_LIMIT_WAITS = ()
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    configure_tls(settings)
    corpus = build_corpus(DATA_DIR)
    rows = chunk_rows(corpus.chunks, content_hash)
    inputs = [embedding_input(chunk) for chunk in corpus.chunks]
    gemini = None
    if not args.local_only:
        from app.services.genai_client import build_genai_client

        gemini = GeminiEmbedder(build_genai_client(settings), settings.embedding_model, settings.embedding_dim)
    gemini_matrix = document_vectors(rows, inputs, gemini, args.local_only)
    local_matrix = LocalEmbedder(settings.embedding_dim).embed_documents(inputs).astype(np.float32)
    golden = load_jsonl(DATA_DIR / "eval" / "golden.jsonl")
    queries = query_cache(golden, gemini, args.local_only, query_key)

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "chunks.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    np.save(OUT / "gemini-embedding.npy", gemini_matrix)
    np.save(OUT / "local-embedding.npy", local_matrix)
    (OUT / "query-cache.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in queries), encoding="utf-8")
    per_source = {}
    for row in rows:
        per_source[row["source"]] = per_source.get(row["source"], 0) + 1
    manifest = {
        "model": settings.embedding_model, "dimension": settings.embedding_dim, "normalized": True,
        "document_task_type": "RETRIEVAL_DOCUMENT", "query_task_type": "RETRIEVAL_QUERY",
        "chunker": {"function": "app.ingest.chunking.chunk_markdown",
                    "max_chars": DEFAULT_MAX_CHARS, "overlap": DEFAULT_OVERLAP},
        "chunks": len(rows), "per_source": per_source, "queries": len(queries),
        "generated": date.today().isoformat(),
        "gemini_api_calls": gemini.calls if gemini else 0,
    }
    old_manifest = OUT / "manifest.json"
    if gemini is not None and gemini.calls == 0 and old_manifest.exists():
        manifest["generated"] = json.loads(old_manifest.read_text())["generated"]
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    PROGRESS.unlink(missing_ok=True)
    (OUT / "README.md").write_text(README.format(
        date=manifest["generated"], model=manifest["model"], dim=manifest["dimension"],
        max_chars=DEFAULT_MAX_CHARS, overlap=DEFAULT_OVERLAP, n_chunks=len(rows),
        per_source=", ".join(f"{n} {s}" for s, n in sorted(per_source.items())),
        n_queries=len(queries), n_golden=len(golden), n_common=len(COMMON_QUERIES),
        n_class4=sum(1 for q in queries if q["kind"] == "class4")), encoding="utf-8")
    print(f"wrote data/embeddings/: {len(rows)} chunks, {len(queries)} queries, "
          f"{manifest['gemini_api_calls']} Gemini API calls")
    return 0


if __name__ == "__main__":
    sys.exit(main())
