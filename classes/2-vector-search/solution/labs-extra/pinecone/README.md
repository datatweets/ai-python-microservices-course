# Optional Lab 2.5: the same index in Pinecone

**Goal:** upload the knowledge index to a Pinecone serverless index through
`langchain-pinecone`, run the golden set there, and compare it with pgvector.
**Time:** 20–30 min · **Needs:** an approved Pinecone account and API key.
This is given code, not a TODO, and it is not part of `make check`.

> **Status:** written against `langchain-pinecone==0.2.13` and `pinecone==7.3.0` (the
> versions in `uv.lock`) and run against a live Pinecone account on 2026-12-12:
> hit@5 0.94 and MRR 0.82, the same as pgvector.

## Why Pinecone?

pgvector keeps vectors next to your relational data, with SQL filters, transactions and
one less service to run. Pinecone is a managed vector database: no Postgres to tune, it
scales to billions of vectors, and it has namespaces and metadata filters built in. You
pay per use and your data lives in their cloud, so check data-residency rules first.

## Steps

1. Install the optional packages: `uv sync --group pinecone`
2. Set your key in the shell (never in a file you commit): `export PINECONE_API_KEY=...`
   Set `PINECONE_INDEX` to a new name beginning with `fielddx-lab-`. Optional: `PINECONE_CLOUD` (`aws`),
   `PINECONE_REGION` (`us-east-1`).
3. Upload: `uv run python labs-extra/pinecone/pinecone_lab.py upsert`
   It creates a 768-dimension cosine serverless index if needed and uploads every shipped
   chunk with its shipped Gemini vector. No Gemini calls are made.
4. Search: `uv run python labs-extra/pinecone/pinecone_lab.py search "fan alarm" --model SLR5500`
   (queries must be in `data/embeddings/query-cache.jsonl`).
5. Score the golden set: `uv run python labs-extra/pinecone/pinecone_lab.py eval`
   and compare with `make eval-retrieval` (the `gemini, semantic` row). Same vectors and
   cosine distance, so the numbers should be very close; small differences come from
   approximate search.
6. Clean up: `uv run python labs-extra/pinecone/pinecone_lab.py delete`. It only deletes the
   index named in `PINECONE_INDEX`.

## What to notice

- `PineconeVectorStore.add_texts` calls `embed_documents` for you. We pass an adapter
  (`ShippedEmbeddings`) that looks up shipped vectors instead of calling a model.
- Pinecone metadata can't hold `null`, so `metadata_for` drops empty fields.
- There is no full-text (tsvector) side here, so there's no hybrid search out of the box.
- Filters use Pinecone's syntax: `{"model": {"$eq": "SLR5500"}}` instead of SQL.

## Stuck?

| Symptom | Likely cause | Fix |
|---|---|---|
| `ModuleNotFoundError: langchain_pinecone` | optional group not installed | `uv sync --group pinecone` |
| `Set PINECONE_API_KEY first` | key not exported in this shell | `export PINECONE_API_KEY=...` |
| SSL / certificate error | corporate TLS inspection | set `FIELDASSIST_CA_BUNDLE` (see `.env.example`) |
| eval finds 0 hits right after upsert | serverless index still catching up | wait 30 s and run `eval` again |
