"""Optional Lab 2.5: the same knowledge index in Pinecone, through langchain-pinecone.

Given code (not a TODO, not part of `make check`). Needs an approved Pinecone account.

    uv sync --group pinecone
    export PINECONE_API_KEY=...                 # never commit it
    export PINECONE_INDEX=fielddx-lab-your-unique-suffix
    uv run python labs-extra/pinecone/pinecone_lab.py upsert   # create the index, upload
    uv run python labs-extra/pinecone/pinecone_lab.py eval     # golden set: hit@5, MRR
    uv run python labs-extra/pinecone/pinecone_lab.py search "fan alarm" --model SLR5500
    uv run python labs-extra/pinecone/pinecone_lab.py delete   # always, at the end

No Gemini calls: it uploads the shipped vectors (data/embeddings/) and uses the shipped
query cache, through a small LangChain `Embeddings` adapter.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from langchain_core.embeddings import Embeddings  # noqa: E402
from langchain_pinecone import PineconeVectorStore  # noqa: E402
from pinecone import Pinecone, ServerlessSpec  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.eval.retrieval_eval import GoldenCase, evaluate, load_golden  # noqa: E402
from app.paths import find_data_dir  # noqa: E402
from app.services.embeddings import query_key  # noqa: E402
from app.services.retrieval import SearchHit  # noqa: E402
from app.tls import configure_tls  # noqa: E402

INDEX_NAME = os.environ.get("PINECONE_INDEX", "")
CLOUD, REGION = (
    os.environ.get("PINECONE_CLOUD", "aws"),
    os.environ.get("PINECONE_REGION", "us-east-1"),
)
DIMENSION = 768


class ShippedEmbeddings(Embeddings):
    """LangChain Embeddings backed by data/embeddings/: a lookup, not a model.

    PineconeVectorStore calls embed_documents(texts) inside add_texts, so we map each
    chunk text to its shipped vector. Queries must be in the shipped query cache.
    """

    def __init__(self, embeddings_dir: Path) -> None:
        rows = [
            json.loads(line) for line in (embeddings_dir / "chunks.jsonl").read_text().splitlines()
        ]
        vectors = np.load(embeddings_dir / "gemini-embedding.npy")
        self.rows = rows
        self.by_text = {row["text"]: vectors[i].tolist() for i, row in enumerate(rows)}
        cache = (embeddings_dir / "query-cache.jsonl").read_text().splitlines()
        self.queries = {query_key(r["query"]): r["embedding"] for r in map(json.loads, cache)}

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Shipped vector for each chunk text."""
        return [self.by_text[text] for text in texts]

    def embed_query(self, text: str) -> list[float]:
        """Shipped vector for a cached query."""
        try:
            return self.queries[query_key(text)]
        except KeyError:
            raise SystemExit(f"'{text}' is not in data/embeddings/query-cache.jsonl") from None


def pinecone_client() -> Pinecone:
    """A Pinecone client from PINECONE_API_KEY."""
    api_key = os.environ.get("PINECONE_API_KEY")
    if not api_key:
        raise SystemExit("Set PINECONE_API_KEY first (see the README).")
    return Pinecone(api_key=api_key)


def vector_store(pc: Pinecone, embeddings: ShippedEmbeddings) -> PineconeVectorStore:
    """The LangChain vector store over our Pinecone index."""
    return PineconeVectorStore(index=pc.Index(INDEX_NAME), embedding=embeddings, text_key="text")


def metadata_for(row: dict) -> dict:
    """Pinecone metadata: flat strings only, and no nulls (Pinecone rejects null values)."""
    keys = ("chunk_id", "doc_id", "source", "model", "version", "section")
    return {key: row[key] for key in keys if row.get(key) is not None}


def upsert(pc: Pinecone, embeddings: ShippedEmbeddings) -> None:
    """Create a new lab index and upload every chunk."""
    if pc.has_index(INDEX_NAME):
        raise SystemExit(f"{INDEX_NAME} already exists. Choose a fresh name for this lab.")
    print(f"Creating serverless index {INDEX_NAME} ({CLOUD}/{REGION}, {DIMENSION} dims, cosine)")
    pc.create_index(
        name=INDEX_NAME,
        dimension=DIMENSION,
        metric="cosine",
        spec=ServerlessSpec(cloud=CLOUD, region=REGION),
    )
    store = vector_store(pc, embeddings)
    rows = embeddings.rows
    store.add_texts(
        texts=[r["text"] for r in rows],
        metadatas=[metadata_for(r) for r in rows],
        ids=[r["chunk_id"] for r in rows],
        batch_size=100,
    )
    time.sleep(5)  # serverless indexes are eventually consistent: give the upload a moment
    print(f"Upserted {len(rows)} chunks into {INDEX_NAME}")


def search(
    store: PineconeVectorStore,
    embeddings: ShippedEmbeddings,
    text: str,
    model: str | None,
    k: int = 5,
) -> list[SearchHit]:
    """Vector search in Pinecone, with the same model filter as our pgvector search."""
    flt = {"model": {"$eq": model}} if model else None
    found = store.similarity_search_by_vector_with_score(
        embeddings.embed_query(text), k=k, filter=flt
    )
    return [
        SearchHit(
            doc.metadata["chunk_id"],
            doc.metadata["doc_id"],
            doc.metadata["source"],
            doc.metadata.get("model"),
            doc.metadata.get("version"),
            doc.metadata["section"],
            doc.page_content,
            float(score),
        )
        for doc, score in found
    ]


def main() -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=["upsert", "eval", "search", "delete"])
    parser.add_argument("query", nargs="?", default="fan alarm")
    parser.add_argument("--model", default=None)
    args = parser.parse_args()
    if not INDEX_NAME.startswith("fielddx-lab-") or INDEX_NAME == "fielddx-lab-":
        parser.error("set PINECONE_INDEX to a unique name starting with fielddx-lab-")
    configure_tls(get_settings())  # corporate TLS: the Pinecone SDK uses the OS store too
    data_dir = find_data_dir(get_settings())
    pc = pinecone_client()
    embeddings = ShippedEmbeddings(data_dir / "embeddings")
    if args.command == "upsert":
        upsert(pc, embeddings)
        return 0
    if args.command == "delete":  # only ever an index named fielddx-lab-... (checked above)
        if pc.has_index(INDEX_NAME):
            pc.delete_index(INDEX_NAME)
        print(f"{INDEX_NAME} is gone")
        return 0
    store = vector_store(pc, embeddings)
    if args.command == "search":
        for hit in search(store, embeddings, args.query, args.model):
            print(f"{hit.score:.3f}  {hit.chunk_id}\n       {hit.section}")
        return 0
    golden = load_golden(data_dir / "eval" / "golden.jsonl")

    def search_fn(case: GoldenCase) -> list[SearchHit]:
        return search(store, embeddings, case.question, case.model)

    report = evaluate(golden, search_fn, k=5)
    print(
        f"Pinecone, semantic: hit@5 {report.hit_rate:.2f}  MRR {report.mrr:.2f} "
        f"({report.cases} questions)"
    )
    print(
        "Compare with `make eval-retrieval` (gemini, semantic): the numbers should match closely."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
