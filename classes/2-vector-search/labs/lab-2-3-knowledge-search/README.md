# Lab 2.3: Knowledge index and search API

**Goal:** write chunks to pgvector, search them by meaning and by words, and serve `POST /api/v1/knowledge/search` · **Time:** 60 min · **Files you'll edit:** `app/services/retrieval.py`, `app/api/knowledge.py`

## What you'll build

The knowledge index and its API. `make index` writes the 477 chunks into Postgres, with an upsert, so a second run changes nothing. A semantic search finds the nearest vectors with `<=>`, and a hybrid search fuses them with full-text results using RRF. The endpoint ties it together and says which vectors it used.

```bash
curl -s localhost:8000/api/v1/knowledge/search -H 'Content-Type: application/json' \
  -d '{"query": "lost GPS timing", "k": 3, "filters": {"model": "RX-300", "source": "work_order"}}'
```

```text
{"query":"lost GPS timing","embeddingMode":"precomputed","results":[
  {"chunkId":"wo-sr-001037#work-order-sr-001037#0","docId":"wo-sr-001037","source":"work_order","model":"RX-300","version":null,"section":"Work order SR-001037","score":0.032522,"text":"# Work order SR-001037\n..."},
  {"chunkId":"wo-sr-001158#work-order-sr-001158#0", ... "score":0.031778, ...},
  {"chunkId":"wo-sr-001094#work-order-sr-001094#0", ... "score":0.031746, ...}]}
```

Three of the five SYNC_LOSS repairs fixed by a new GNSS surge arrestor, found from words a technician would type. (Equal scores are ordered by version, newest first, then by `chunk_id`, so you get exactly these numbers.)

## Before you start

- [ ] You've read [Lesson 2.5](../../lessons/05-vectors-in-postgres.md).
- [ ] You're in `classes/2-vector-search/start`. Search for `TODO(lab2.3)`: there are five markers in two files.
- [ ] **Docker is running.** Six of the thirteen tests use a real pgvector (Testcontainers). Without Docker they're skipped, not failed.
- [ ] For `make index` and `make run`: Labs 2.1 and 2.2 are done (or their answers pasted), and `make db-up` has started the database. Inside the Dev Container, `FIELDASSIST_DATABASE_URL` is already set for you (if not, Rebuild Container); outside it, the default `localhost` works.
- [ ] Already given, so read them: `SearchFilters`, `SearchHit`, `IndexRow`, `HIT_COLUMNS`, `hit_from_row`, `vector_column`, `filter_clause`, `row_params` and `lexical_search` in `retrieval.py`, and `app/db/schema.sql`.

Run `make lab N=3` now. Four tests pass already (request validation, the 503 when there's no database, and the two `/health/ready` checks). Four show `ERROR` instead of `FAILED`: their fixture calls your `upsert_chunks` before the test even starts. Step 1 fixes that.

## Steps

### Step 1: Upsert the chunks

In `app/services/retrieval.py`, find `# TODO(lab2.3): Upsert the rows with ON CONFLICT.` Write one `INSERT ... ON CONFLICT (chunk_id) DO UPDATE` statement and run it for all rows with `executemany`. Return the number of rows (0 when there are none).

An **upsert** inserts a row, or updates it if its key already exists. It's what makes `make index` safe to run again: the same chunk id updates in place instead of adding a copy.

<details><summary>Hint</summary>

The eleven columns and their `%(name)s` placeholders match the keys of `row_params(row)`. In the `DO UPDATE SET` part, write `column = EXCLUDED.column` for every column except `chunk_id`, plus `indexed_at = now()`. `EXCLUDED` is the row you tried to insert. Then `with conn.cursor() as cursor: cursor.executemany(statement, [row_params(row) for row in rows])` and `conn.commit()`. If `rows` is empty, return 0 straight away.
</details>

<details><summary>Show the answer</summary>

```python
    if not rows:
        return 0
    statement = """
        INSERT INTO knowledge_chunks (chunk_id, doc_id, source, model, version, section, text,
                                      content_hash, metadata, embedding, embedding_local)
        VALUES (%(chunk_id)s, %(doc_id)s, %(source)s, %(model)s, %(version)s, %(section)s,
                %(text)s, %(content_hash)s, %(metadata)s, %(embedding)s, %(embedding_local)s)
        ON CONFLICT (chunk_id) DO UPDATE SET
            doc_id = EXCLUDED.doc_id, source = EXCLUDED.source, model = EXCLUDED.model,
            version = EXCLUDED.version, section = EXCLUDED.section, text = EXCLUDED.text,
            content_hash = EXCLUDED.content_hash, metadata = EXCLUDED.metadata,
            embedding = EXCLUDED.embedding, embedding_local = EXCLUDED.embedding_local,
            indexed_at = now()
    """
    with conn.cursor() as cursor:
        cursor.executemany(statement, [row_params(row) for row in rows])
    conn.commit()
    return len(rows)
```
</details>

Check:

```bash
uv run pytest -m lab2_3 -k upsert
```

```text
1 passed, 98 deselected
```

Now build the real index:

```bash
make index
```

```text
uv run python -m app.ingest.build --embedder precomputed
Data: /workspaces/ai-python-microservices-course/data
Loaded 4 manuals, 300 work orders, 100 device-log weeks
Redacted: 46 ADDRESS, 165 EMAIL, 157 IP, 546 NAME, 153 PHONE, 27 SECRET
Chunked into 477 chunks (max_chars=1200, overlap=150)
Plan: 477 to insert, 0 to update, 0 to delete, 0 unchanged
Embedder precomputed: 477/477 found in data/embeddings (gemini-embedding-001)
Index now holds 109 log, 68 manual, 300 work_order. Index version 1.
Done in 1.9 s.
```

`477/477 found` means every chunk got its shipped Gemini vector. Run `make index` again: `Plan: 0 to insert, 0 to update, 0 to delete, 477 unchanged` and `nothing changed, nothing to embed`.

If some chunks don't match the shipped ones, you see this instead (here, 4):

```text
Plan: 0 to insert, 4 to update, 0 to delete, 473 unchanged
Embedder precomputed: 0/4 found in data/embeddings (gemini-embedding-001)
  ! 4 chunks have no shipped vector: their text differs from the shipped chunks.
    They are searchable with local vectors only. Check that your chunker and redaction match the lab (`make lab N=2`).
```

Search still works. Fix the difference when you have time (Lab 2.2, Step 6), then run `make index` again: only those chunks are updated, `4/4 found`.

### Step 2: Search by meaning

Find `# TODO(lab2.3): Return the k nearest chunks.` The TODO comment has the full SQL. Build it with `sql.SQL(...).format(...)`, run it with the parameters, and map each row with `hit_from_row`.

<details><summary>Hint</summary>

`filters_sql, params = filter_clause(filters)` gives you the `AND model = ...` part and its values. `vector_column(column)` gives a safely quoted column name. Run `conn.execute(query, {**params, "query_vec": query_vec, "k": k}).fetchall()`. `{**a, "x": 1}` makes a new dict from `a` plus one more key, like a spread in C# collection expressions. The query has two steps. The inner `SELECT` is a plain "nearest n" search (`ORDER BY {col} <=> %(query_vec)s LIMIT %(candidates)s`), the shape the HNSW index can answer. The outer `SELECT` re-sorts those few rows by `distance, {tie_breaker}` and keeps k: the v3.0 and v3.1 copies of a section score exactly the same, and `TIE_BREAKER` (`version DESC NULLS LAST, chunk_id`) puts the newest version first, every time. Pass `"candidates": k + CANDIDATE_MARGIN` with the other values.
</details>

Check:

```bash
uv run pytest -m lab2_3 -k semantic_search
```

```text
2 passed, 97 deselected
```

### Step 3: Write the endpoint

In `app/api/knowledge.py`, find `# TODO(lab2.3): Embed, search, build the response.` Follow the four numbered comments. The endpoint is a plain `def`, because psycopg calls block: FastAPI runs it in its thread pool so the event loop stays free.

<details><summary>Hint</summary>

`body.filters` is a `KnowledgeFilters` (the API model) or `None`. The search functions want a `SearchFilters`, so build one: `SearchFilters(model=body.filters.model if body.filters else None, source=...)`. Call the searches as `retrieval.semantic_search(...)` and `retrieval.hybrid_search(...)`, through the module, so the tests can swap them for fakes. Pass `column=qv.column` to both. Build each `KnowledgeHit` from a `SearchHit` field by field, with the score rounded to 6 decimals: `score=round(hit.score, 6)`.
</details>

<details><summary>Show the answer</summary>

```python
    qv = embedder.embed_query(body.query)
    filters = SearchFilters(
        model=body.filters.model if body.filters else None,
        source=body.filters.source if body.filters else None,
    )
    if body.mode == "semantic":
        hits = retrieval.semantic_search(
            conn, qv.vector, k=body.k, filters=filters, column=qv.column
        )
    else:
        hits = retrieval.hybrid_search(
            conn, body.query, qv.vector, k=body.k, filters=filters, column=qv.column
        )
    results = [
        KnowledgeHit(
            chunk_id=hit.chunk_id,
            doc_id=hit.doc_id,
            source=hit.source,  # type: ignore[arg-type]
            model=hit.model,
            version=hit.version,
            section=hit.section,
            score=round(hit.score, 6),
            text=hit.text,
        )
        for hit in hits
    ]
    return KnowledgeSearchResponse(query=body.query, embedding_mode=qv.mode, results=results)
```
</details>

Check:

```bash
uv run pytest -m lab2_3 -k search_endpoint
```

```text
4 passed, 95 deselected
```

Then try it for real. Start `make run` in a second terminal and, from `start/`, ask in **semantic** mode (hybrid comes next):

```bash
curl -s localhost:8000/api/v1/knowledge/search -H 'Content-Type: application/json' \
  -d '{"query": "PA fan alarm", "k": 1, "mode": "semantic", "filters": {"model": "RX-200"}}'
```

```json
{"query":"PA fan alarm","embeddingMode":"precomputed","results":[{"chunkId":"rx-200-manual-v3.1#5-troubleshooting-5-1-pa-fan-alarm-pa-fan-fail#0","docId":"rx-200-manual-v3.1","source":"manual","model":"RX-200","version":"3.1","section":"5. Troubleshooting > 5.1 PA fan alarm (PA_FAN_FAIL)","score":0.711989,"text":"The controller measures the speed (tachometer) of both PA fans every second. When either\nfan runs below 2400 rpm for 10 seconds, it raises `PA_FAN_FAIL`, ..."}]}
```

A semantic score of 0.71 is a good Gemini match. Without the `model` filter, a PX-50 chunk (`px-50-manual-v1.4#5-alarms#0`, 0.718) comes first: the PX-50 has a fan alarm too. Filters matter. Without `"mode": "semantic"`, you get a 500 for now, and the log ends with `NotImplementedError: TODO(lab2.3): Fuse semantic and full-text results.`

### Step 4: Fuse ranked lists with RRF

In `app/services/retrieval.py`, find `# TODO(lab2.3): Fuse the ranked lists with RRF.` Add up `1 / (k + rank)` per chunk id over all lists, keep the first `SearchHit` you saw for each id, and sort.

<details><summary>Hint</summary>

Use two dicts: `totals` (chunk id to score) and `first_seen` (chunk id to hit; `dict.setdefault` keeps the first one). Loop with `enumerate(ranked, start=1)`, because ranks start at 1. Sort the ids with `key=lambda chunk_id: (-totals[chunk_id], chunk_id)`: the minus sign gives highest first, and the id breaks ties so the order never changes. Return `first_seen[chunk_id].with_score(totals[chunk_id])` for each.
</details>

<details><summary>Show the answer</summary>

```python
    totals: dict[str, float] = {}
    first_seen: dict[str, SearchHit] = {}
    for ranked in ranked_lists:
        for rank, hit in enumerate(ranked, start=1):
            totals[hit.chunk_id] = totals.get(hit.chunk_id, 0.0) + 1.0 / (k + rank)
            first_seen.setdefault(hit.chunk_id, hit)
    order = sorted(totals, key=lambda chunk_id: (-totals[chunk_id], chunk_id))
    return [first_seen[chunk_id].with_score(totals[chunk_id]) for chunk_id in order]
```
</details>

Check:

```bash
uv run pytest -m lab2_3 -k rrf
```

```text
1 passed, 98 deselected
```

### Step 5: Hybrid search

Find `# TODO(lab2.3): Fuse semantic and full-text results.` The TODO comment lists the four lines. Ask each search for more candidates than you need (`max(4 * k, 20)`): a chunk ranked 12th by meaning and 2nd by words should still have a chance.

Check:

```bash
uv run pytest -m lab2_3 -k hybrid_search
```

```text
1 passed, 98 deselected
```

`make run` reloads when you save. Now the default mode works:

```bash
curl -s localhost:8000/api/v1/knowledge/search -H 'Content-Type: application/json' \
  -d '{"query": "fan screw torque", "k": 3, "filters": {"model": "RX-200"}}'
```

The three results, shortened:

```text
0.032266  rx-200-manual-v3.1#6-procedures-6-1-replacing-the-pa-fan-assembly#0   version 3.1
0.031754  rx-200-manual-v3.0#6-procedures-6-1-replacing-the-pa-fan-assembly#0   version 3.0
0.030798  wo-sr-001073#work-order-sr-001073#0                                   version null
```

Two things to notice:

- **Hybrid scores are RRF values,** about 0.016–0.033, not cosine similarities. Only the order matters.
- **The two RX-200 manual versions are near-twins.** v3.1 says to tighten the fan screws to **0.6 N·m**; v3.0 says **1.2 N·m** (golden question `g15`). They sit side by side, and for other queries the older one comes first. Search can't decide which one is right: choosing the newer version is a job for Class 3.

Also try a query that isn't in the shipped cache, such as `"my fan makes a grinding noise"`. The response says `"embeddingMode":"local-fallback"`: it was embedded locally and compared with `embedding_local`.

### Step 6: Watch re-indexing work

No new code. Switch the whole index to local-only vectors, then back:

```bash
make index EMBEDDER=local
make index
make index
```

The `Plan:` lines of the three runs:

```text
Plan: 0 to insert, 477 to update, 0 to delete, 0 unchanged
Plan: 0 to insert, 477 to update, 0 to delete, 0 unchanged
Plan: 0 to insert, 0 to update, 0 to delete, 477 unchanged
```

The text didn't change, but the embedding model did, so every row counts as changed (`existing_hashes` in `build.py`). The third run has nothing to do. Two more options: `uv run python -m app.ingest.build --dry-run` shows the plan and writes nothing, and `--full` re-embeds every chunk. Each run also prints the `Redacted:` counts, so you'd notice if redaction suddenly found nothing. The index version goes up only when a run changes something; yours depends on how many runs you've done.

## Check your work

```bash
make lab N=3
```

```text
====================== 13 passed, 86 deselected in 1.98s ======================
================================= Lab progress =================================
  ✔ Lab 2.3   13/13 passing
```

Also try, with `make run` going:

- `{"query": "ab", "k": 50}` gives a 422 ProblemDetails with two `errors`: `query` ("String should have at least 3 characters") and `k` ("Input should be less than or equal to 20").
- `{"query": "fan alarm", "filters": {"source": "email"}}` gives a 422 for `filters.source`.
- Stop the database (`make db-down`) and search again: a 503 with `"type":"https://fielddx.example/problems/upstream-unavailable"` and ``"detail":"Could not connect to the knowledge database. Is it running? Try `make db-up`."``. Start it again with `make db-up`.
- Open <http://localhost:8000/docs> and find `POST /api/v1/knowledge/search`.

## Stretch goals (if you finish early)

- `"what does E-27 mean"` is a cached query. Compare `"mode": "semantic"` with the default hybrid, `k=5`. The RX-300 alarm table chunk (`...4-2-alarm-code-table#0`) isn't in the semantic top 5 at all, and comes 4th in hybrid. Why do exact codes like this favor full-text search?
- Add `version` to the API's `KnowledgeFilters` and pass it through (`SearchFilters` already has it). Then ask for `"fan screw torque"` with version `3.1` only.
- Open `make db-psql` and run `EXPLAIN` on your semantic query (Lesson 2.5, "Try it").

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `ERROR at setup of test_semantic_search_...` with `NOT DONE YET → TODO(lab2.3): Upsert the rows with ON CONFLICT.` | The fixture that fills the database needs Step 1 | Write `upsert_chunks` |
| 6 tests `SKIPPED` with `Docker is not running, so the database tests are skipped.` | Docker Desktop is closed | Start Docker, run again |
| `AssertionError: Same chunk_id again must UPDATE the row (ON CONFLICT ... DO UPDATE), not add one` | A plain `INSERT`, or `DO NOTHING` | `ON CONFLICT (chunk_id) DO UPDATE SET ... = EXCLUDED....` |
| `AssertionError: score = 1 - (embedding <=> query)` with `assert 3.47e-05 == 1.0 ± 0.01` | You returned the distance as the score | `1 - ({col} <=> %(query_vec)s) AS score` |
| The top hit is `5.2 Low power` when it should be `5.1 PA fan alarm` | `ORDER BY ... DESC` on a distance | Ascending: nearest first |
| `AssertionError` with `KnowledgeFilters(model=<EquipmentModel.RX_300: 'RX-300'>, ...) != SearchFilters(...)` | You passed `body.filters` straight through | Build a `SearchFilters(model=..., source=...)` |
| `AttributeError: 'object' object has no attribute 'execute'` in an endpoint test | You imported `semantic_search` directly, so the test's fake isn't used | Call `retrieval.semantic_search(...)` and `retrieval.hybrid_search(...)` |
| `AssertionError: score = sum of 1 / (k + rank), rank from 1` | `enumerate(ranked)` starts at 0 | `enumerate(ranked, start=1)` |
| `AssertionError: c is in both lists, so it should win` | Sorted lowest score first | `key=lambda chunk_id: (-totals[chunk_id], chunk_id)` |
| ``✘ Can't reach Postgres at postgresql://course:course@localhost:5432/knowledge. Start it with `make db-up`.`` | The database isn't running, or (in the Dev Container) `localhost` is the container itself | `make db-up`. Inside the Dev Container the URL is set for you; if it says `localhost`, Rebuild Container |
| `"embeddingMode":"local"` for a cached query, and `make eval-retrieval` leaves out the gemini rows | The last run was `make index EMBEDDER=local`, so there are no Gemini vectors; search falls back to the local column | `make index` |
| 500 on the default (hybrid) mode, `NotImplementedError: TODO(lab2.3): Fuse semantic and full-text results.` | Step 5 isn't done | Use `"mode": "semantic"` for now, or finish Step 5 |
