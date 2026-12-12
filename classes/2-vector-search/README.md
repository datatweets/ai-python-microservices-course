# Day 2: Make the Manuals Searchable

> **At a glance**
> - **When:** one full day: a tiny search engine first, then four labs on the real index (plus an optional fifth).
> - **You need:** what you learned on Day 1. Its code is already finished in this starter, so it doesn't matter if you didn't get to the end. Docker running, and `bash scripts/check-setup.sh 2` all ✔ (see [SETUP.md](../../SETUP.md)).
> - **You build:** the knowledge index of the Field Diagnosis Assistant. Legacy work orders are flattened and redacted, manuals and logs are chunked, and everything is searchable by meaning at `POST /api/v1/knowledge/search`.
> - **You leave with:** a searchable, source-traceable index in PGVector, built by a repeatable batch job, plus a retrieval-quality score that proves semantic search beats keyword search.

**Start here:** follow the [Day 2 workbook](WORKBOOK.md) ([PDF](WORKBOOK.pdf)) from top to bottom. It has every step of the day, in order, with hints.

## What you'll be able to do by the end of the day

1. Explain what an embedding is, compare two with cosine similarity, and build a small search by meaning, in Python and in SQL.
2. Flatten normalized legacy records into one lean document per work order, in batches that scale to large databases (keyset pagination, generators).
3. Redact secrets and personal data before anything is embedded, and prove it with tests.
4. Chunk Markdown manuals by structure, and explain the trade-offs of chunk size and overlap.
5. Create embeddings with provenance (doc id, version, content hash) and re-index only what changed.
6. Design a pgvector table: `vector(768)`, cosine distance, exact vs HNSW, metadata filters, and hybrid (full-text + vector) search.
7. Measure retrieval quality (hit-rate@k, MRR) on a golden set, and compare lexical with semantic embeddings.
8. Write a first Testcontainers test against a real pgvector database.
9. Explain when Pinecone fits better than pgvector.

## The day

The [workbook](WORKBOOK.md) is the plan for the day:

| Part | Time | What you do |
| --- | --- | --- |
| 0. Get ready | 15 min | Today's problem, the setup check |
| 1. Search by meaning, from scratch | 50 min | Lab 2.0: words, vectors, cosine similarity, chunks and a first search in Postgres, on ten notes |
| *Break* | 10 min | |
| 2. From an old database to clean documents | 70 min | Lab 2.1 |
| *Break* | 10 min | |
| 3. Chunks and embeddings | 70 min | Lab 2.2 |
| *Lunch* | 60 min | |
| 4. Search by meaning in Postgres | 75 min | Lab 2.3 |
| *Break* | 15 min | |
| 5. Is the search any good? | 50 min | Lab 2.4 |
| 6. Show it works | 30 min | `make check`, your demo |
| *Bonus* | if you finish early | The same index in Pinecone (Lab 2.5, or the trainer's demo) |

## Lessons and labs

For reading before or after class. The minutes are each lab's own working time.

| Topic | Lessons | Lab |
| --- | --- | --- |
| **First steps** | [2.4 Embeddings and re-indexing](lessons/04-embeddings.md) | Lab 2.0: Search by meaning, from scratch, in the [workbook](WORKBOOK.md#part-1-search-by-meaning-from-scratch-50-min) (50 min) |
| **Legacy data prep** | [2.1 From tables to documents](lessons/01-tables-to-documents.md) · [2.2 Redaction](lessons/02-redaction.md) | [Lab 2.1: Flatten and sanitize legacy data](labs/lab-2-1-flatten-sanitize/README.md) (40 min) |
| **Chunking & embeddings** | [2.3 Chunking manuals](lessons/03-chunking.md) · [2.4 Embeddings and re-indexing](lessons/04-embeddings.md) | [Lab 2.2: Chunk and embed with provenance](labs/lab-2-2-chunk-embed/README.md) (55 min) |
| **PGVector search design** | [2.5 Vectors in Postgres](lessons/05-vectors-in-postgres.md) | [Lab 2.3: Knowledge index and search API](labs/lab-2-3-knowledge-search/README.md) (55 min) |
| **Retrieval quality & first container test** | [2.6 Measuring retrieval](lessons/06-measuring-retrieval.md) | [Lab 2.4: Quality check and a Testcontainers test](labs/lab-2-4-quality-testcontainers/README.md) (45 min) |
| **Optional** | | [Lab 2.5 The same index in Pinecone](labs/lab-2-5-pinecone-optional/README.md): any time after Lab 2.3. It needs an approved Pinecone account and isn't part of `make check`. |

The [build path](BUILD-PATH.md) splits Labs 2.1 to 2.4 into small nuggets, with the same step numbers as the workbook. The trainer's [slides](slides/deck.pdf) follow the workbook.

## How to start

Run these in the Dev Container terminal (or your local terminal), from the repo root:

```bash
cd classes/2-vector-search/start
make db-up     # start Postgres + pgvector on localhost:5432 and wait until it's ready
make setup     # install the pinned packages into .venv
make check     # run every test and show your progress
```

**In the Dev Container**, the database runs on your laptop, not in the container. `FIELDASSIST_DATABASE_URL` is already set for you inside the Dev Container (it points at `host.docker.internal`); if it isn't, run F1 → **Dev Containers: Rebuild Container**. Outside the Dev Container, the default `localhost:5432` works. Port 5432 taken? `PG_PORT=55432 make db-up`, and set `FIELDASSIST_DATABASE_URL` to port 55432. To keep a moved port for every later `make db-up`, put the line (`PG_PORT=55432`) in `start/.env`: the Makefile reads only the port lines from `.env` (see [SETUP.md](../../SETUP.md#ports-in-use)).

See [SETUP.md](../../SETUP.md#day-2-the-knowledge-database) for details and for "port 5432 is already in use".

The end of a fresh `make check`, with Docker running, looks like this:

```text
============== 50 failed, 52 passed, 5 skipped, 4 errors in 3.16s ==============
================================= Lab progress =================================
  ✔ Lab 1.3   15/15 passing
  ✔ Lab 1.4   14/14 passing
  ✔ Lab 1.5   12/12 passing
  ✘ Lab 2.0   1/12 passing   (11 to go)
  ✘ Lab 2.1   0/17 passing   (17 to go)
  ✘ Lab 2.2   1/13 passing   (12 to go)
  ✘ Lab 2.3   4/13 passing   (9 to go)
  ✘ Lab 2.4   1/6 passing   (5 to go)

  Not done yet (that's expected while you work through the labs):
    • TODO(lab2.0): Step 2.0.1: score each note by its shared words; keep the best k.
    • TODO(lab2.0): Step 2.0.2: the dot product divided by the two lengths.
    ... (one line per unfinished TODO)
```

The progress table and the "Not done yet" list come last, so you don't need to scroll. While tests still fail, `make` adds one final line, `make: *** [check] Error 1`. That just means "some tests failed", so you can ignore it.

That's the expected start, not a problem:

- **Day 1 is all green.** Its code is finished in this starter, so you can build on a working intake service. (Day 1's warm-up drills, Labs 1.1 and 1.2, are not in this starter.)
- **The smoke tests pass** (`tests/test_smoke.py`): the app imports, `/health/live` and `/docs` answer, and the settings load.
- **The Lab 2 tests fail with `NOT DONE YET`.** Each one points at a `TODO(lab2.N)` marker. The "Not done yet" list shows only the TODOs the tests have reached so far: some functions call others, so their TODOs appear later. A few lab tests already pass, because they check given code (for example `/health/ready`, which now checks the database too).
- **4 errors in Lab 2.3** are expected too. Those tests need your `upsert_chunks` to fill the database before they start, so they error in setup instead of failing.
- **5 tests are skipped:** Day 1's integration tests, which need the mock C# ACL (`make acl-up`).

The database tests start their own throwaway pgvector container with Testcontainers; they don't use the database from `make db-up`. **Without Docker**, those 9 tests are skipped with `Docker is not running, so the database tests are skipped. Start Docker and run again.` and the run ends with `45 failed, 52 passed, 14 skipped`. Everything else still runs.

Then start the API and look around:

```bash
make run       # http://localhost:8000/docs is the Swagger UI
```

`POST /api/v1/knowledge/search` answers with a 500 until Lab 2.3: the log ends with `NotImplementedError: TODO(lab2.3): Embed, search, build the response.`

## Where your work goes

Search the code for `TODO(lab2.` to find every task. The workbook walks you through them one step at a time; each lab README has the longer explanations.

| Lab | Marker | Files you edit | Run its tests |
| --- | --- | --- | --- |
| 2.0 | `TODO(lab2.0)` | `basics/search.py`, `basics/pg.py` | `make lab N=0` |
| 2.1 | `TODO(lab2.1)` | `app/ingest/flatten.py`, `app/ingest/redact.py` | `make lab N=1` |
| 2.2 | `TODO(lab2.2)` | `app/ingest/chunking.py`, `app/services/embeddings.py` | `make lab N=2` |
| 2.3 | `TODO(lab2.3)` | `app/services/retrieval.py`, `app/api/knowledge.py` | `make lab N=3` |
| 2.4 | `TODO(lab2.4)` | `app/eval/retrieval_eval.py`, `tests/test_lab2_4_container.py` | `make lab N=4` |

The other commands you'll use today:

| Command | What it does |
| --- | --- |
| `make db-up` / `make db-down` | start / stop Postgres + pgvector (the data stays in a Docker volume) |
| `make db-psql` | open a SQL prompt in the knowledge database (`\q` to leave) |
| `make index` | build or refresh the index from `../../../data`, using the shipped Gemini vectors (no API calls) |
| `make index EMBEDDER=local` | the same, with local vectors only. (It's `EMBEDDER=...`, a `make` variable, not `--embedder`.) |
| `uv run python -m app.ingest.build --dry-run` | show what `make index` would do, and write nothing. `--full` re-embeds everything |
| `make eval-retrieval` | score the 16 answerable golden questions: hit@5 and MRR for five setups |

**How the labs depend on each other.** Each lab's tests mostly stand alone: Lab 2.3 and 2.4 tests use small fake chunks and vectors, not your Lab 2.2 code. The real pipeline is a chain, though: `make index` needs Labs 2.1 and 2.2 and Lab 2.3's `upsert_chunks`, and `make eval-retrieval` also needs Lab 2.3's searches.

**Embeddings cost nothing today.** `make index` uses the Gemini vectors shipped in `data/embeddings/`. Queries use a shipped cache of 60 queries (the 20 golden questions, 34 common ones and 6 from Day 4's voice demo). Any other query is embedded locally, and the response says `"embeddingMode": "local-fallback"`.

## Catch up

Every lab can be skipped. Here's how to get back on track.

**During the day:**

- Each lab README has hints for every step. When a step's time box runs out, the trainer shares the answer: paste it, run the step's check, and move on.
- **Your chunks must match the shipped ones byte for byte** to reuse the shipped Gemini vectors. `test_flatten_text_matches_the_documented_format` (Lab 2.1) and `test_your_corpus_matches_the_shipped_embeddings` (Lab 2.2) check that. If they fail, your code isn't "wrong": it's different from the reference, and the answer blocks are the reference. If you'd rather keep going, do: `make index` still works, says how many chunks have no shipped vector, and searches those chunks with local vectors only. Fix them later and run `make index` again; only the changed chunks are updated.
- Ask the trainer. Skipping a lab to stay with the group is a good choice; you can come back to it later.

**At the end of the day,** the trainer publishes the finished project. Get it with `git pull` (see the [repo README](../../README.md#how-solutions-arrive)). It appears next to your work as `classes/2-vector-search/solution/`. To catch up on one lab, copy that lab's files over yours. Run this from your `start/` folder:

```bash
# Example: take the finished Lab 2.2 files, check them, then rebuild the index
cp ../solution/app/ingest/chunking.py app/ingest/
cp ../solution/app/services/embeddings.py app/services/
make lab N=2
make index
```

Use the "Files you edit" column above for the other labs. Copying replaces your version of those files, so commit or copy your own work first if you want to keep it.

## Final demo

With Labs 2.1 to 2.4 done:

```bash
make db-up && make index                      # 471/471 found in data/embeddings
make run                                      # in a second terminal
curl -s localhost:8000/api/v1/knowledge/search -H 'Content-Type: application/json' \
  -d '{"query": "Reference LED off", "k": 3, "filters": {"source": "work_order"}}'
make eval-retrieval                           # gemini beats full-text: MRR 0.82 vs 0.66
uv run pytest tests/test_lab2_4_container.py -v   # PASSED, against a real pgvector
```

## Clean up (end of the day)

In `start/`, stop what today started, so nothing keeps running on your laptop:

```bash
docker compose -f ../../../docker-compose.yml down -v   # stop the mock ACL and Postgres; -v also deletes the index
```

Your code and `.env` stay. Next time, `make db-up && make index` rebuilds the index in seconds.

## Reference

- [Glossary](../../reference/glossary.md) (today adds embedding, vector, cosine distance, HNSW, RRF, hybrid search, chunk, provenance, redaction, hit@k, MRR, Testcontainers and more) · [Python vs C# cheat sheet](../../reference/python-vs-csharp.md) · [Tooling cheat sheet](../../reference/tooling-cheatsheet.md)
- The course data and its planted traps: [`data/README.md`](../../data/README.md) and [`data/embeddings/README.md`](../../data/embeddings/README.md)
- The optional Pinecone lab: `start/labs-extra/pinecone/README.md`
