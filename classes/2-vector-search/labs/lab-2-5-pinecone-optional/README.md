# Lab 2.5 (optional): The same index in Pinecone

**Goal:** upload the knowledge index to a Pinecone serverless index, run the golden set there, and compare it with pgvector · **Time:** 20–30 min · **Files you'll edit:** none (given code)

> **This lab is optional.** It needs an **approved Pinecone account and API key**. Your company must allow sending the course's synthetic data to Pinecone's cloud. It isn't part of `make check`, and nothing else today depends on it. The trainer shows the same steps as a 15-minute demo.

## What you'll do

Run a given script that puts the same 477 chunks, with the same shipped Gemini vectors, into Pinecone through `langchain-pinecone`. Then score the golden set there and compare with the `gemini, semantic` row of `make eval-retrieval`. Same vectors and the same cosine distance, so the numbers should be very close. Small differences come from approximate search.

Everything is in `start/labs-extra/pinecone/`: the script, `pinecone_lab.py`, and a README with the details.

> **Status:** the course authors wrote this against `langchain-pinecone==0.2.13` and `pinecone==7.3.0` (the versions in `uv.lock`). It installs and starts, but it has **not been run against a live Pinecone account**. If an SDK call has changed, the error names it: tell your trainer.

## Before you start

- [ ] You've read the "pgvector or Pinecone?" part of [Lesson 2.5](../../lessons/05-vectors-in-postgres.md#pgvector-or-pinecone).
- [ ] You have a Pinecone API key from your trainer or your own approved account.
- [ ] Lab 2.4 Steps 1–3 are done: the `eval` command uses your `evaluate()`.

## Steps

Run these in `classes/2-vector-search/start`.

1. Install the optional packages:

   ```bash
   uv sync --group pinecone
   ```

   `uv run` keeps them, but a plain `make setup` (or `uv sync`) removes them again. Run this line again if you see `ModuleNotFoundError: No module named 'langchain_pinecone'`.

2. Set your key in the shell, never in a file you commit:

   ```bash
   export PINECONE_API_KEY=...
   ```

   Optional: `PINECONE_INDEX` (default `fielddx-knowledge`), `PINECONE_CLOUD` (`aws`) and `PINECONE_REGION` (`us-east-1`).

3. Upload. This creates a 768-dimension cosine serverless index if needed, and uploads every shipped chunk with its shipped vector. No Gemini calls.

   ```bash
   uv run python labs-extra/pinecone/pinecone_lab.py upsert
   ```

4. Search (queries must be in the shipped query cache):

   ```bash
   uv run python labs-extra/pinecone/pinecone_lab.py search "PA fan alarm" --model RX-200
   ```

5. Score the golden set, and compare with `make eval-retrieval` (`gemini, semantic`: hit@5 0.94, MRR 0.91):

   ```bash
   uv run python labs-extra/pinecone/pinecone_lab.py eval
   ```

6. Clean up, so the index doesn't keep costing money:

   ```bash
   uv run python labs-extra/pinecone/pinecone_lab.py delete
   ```

## What to notice

- `PineconeVectorStore.add_texts` calls `embed_documents` for you. The script passes an adapter, `ShippedEmbeddings`, that looks up shipped vectors instead of calling a model. That's LangChain's `Embeddings` interface, which you'll meet again in Class 3.
- Pinecone metadata can't hold `null`, so `metadata_for` drops empty fields.
- Filters use Pinecone's syntax, `{"model": {"$eq": "RX-200"}}`, instead of SQL.
- There's no full-text side, so there's no hybrid search out of the box.

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'langchain_pinecone'` | The optional group isn't installed, or `make setup` removed it | `uv sync --group pinecone` |
| `Set PINECONE_API_KEY first (see the README).` | The key isn't exported in this shell | `export PINECONE_API_KEY=...` |
| SSL or certificate error | Corporate TLS inspection | Set `FIELDASSIST_CA_BUNDLE` (see `.env.example` and SETUP.md) |
| `eval` finds 0 hits right after `upsert` | The serverless index is still catching up | Wait 30 s and run `eval` again |
| An error that names a Pinecone or LangChain function | The SDK changed since the course was written | Tell the trainer, and copy the full error into the class chat |
