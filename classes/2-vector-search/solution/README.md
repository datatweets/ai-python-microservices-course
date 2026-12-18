# Day 2: Vector databases & semantic search (knowledge index)

The second slice of the **Field Diagnosis Assistant**. Day 1's intake service, plus a
searchable, source-traceable knowledge index in Postgres + pgvector: service manuals,
flattened and redacted legacy work orders, and device logs, searched by meaning (and by
words) at `POST /api/v1/knowledge/search`.

```bash
make setup                    # install Python packages into .venv (uses uv)
make check                    # run every test and show your lab progress (Docker for db tests)
make lab N=1                  # run only Lab 2.1's tests
make db-up                    # start Postgres + pgvector (pgvector:5432 on the course network)
make index                    # build the index from ../../../data (no API calls)
make eval-retrieval           # hit@5 and MRR on the golden set: lexical vs semantic vs hybrid
make run                      # start the API on http://localhost:8000 (docs at /docs)
make help                     # every other command
```

Try a search once the index is built (this query is in the shipped query cache):

```bash
curl -s localhost:8000/api/v1/knowledge/search -H 'Content-Type: application/json' \
  -d '{"query": "fan alarm", "k": 3, "filters": {"source": "manual"}}'
```

- `app/ingest/`: flatten (Lab 2.1), redact (Lab 2.1), chunking (Lab 2.2), `build.py` (`make index`)
- `app/services/embeddings.py`: Local (Lab 2.2), Precomputed and Gemini embedders
- `app/services/retrieval.py` and `app/api/knowledge.py`: upsert and search (Lab 2.3)
- `app/eval/retrieval_eval.py`: hit@k and MRR (Lab 2.4); `tests/test_lab2_4_container.py`
- `app/db/schema.sql`: the `knowledge_chunks` table (given)
- `labs-extra/pinecone/`: optional Lab 2.5, the same index in Pinecone (not part of `make check`)

Search the code for `TODO(lab2.` to find your work. Day 1's code is complete here.

**Embeddings cost nothing by default.** `make index` uses the Gemini vectors shipped in
`data/embeddings/`, and queries use the shipped query cache. A query that isn't in the
cache is embedded locally and the response says `"embeddingMode": "local-fallback"`.
Live Gemini calls happen only with `FIELDASSIST_EMBEDDING_PROVIDER=gemini`.
