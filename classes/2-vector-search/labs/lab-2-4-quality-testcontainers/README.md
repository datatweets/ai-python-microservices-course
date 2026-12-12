# Lab 2.4: Quality check and a Testcontainers test

**Goal:** score retrieval on the golden set (hit@5, MRR), compare lexical with semantic search, and write a test against a real pgvector · **Time:** 45 min · **Files you'll edit:** `app/eval/retrieval_eval.py`, `tests/test_lab2_4_container.py`

## What you'll build

Two numbers that tell you whether search is good, and a test that proves the SQL works on a real database. You write the metrics and the scoring loop. The given `make eval-retrieval` runs the 16 answerable golden questions through five setups and prints a table. Then you write your first Testcontainers test.

```text
Retrieval quality: 16 answerable golden questions, k=5, filtered by each question's model

  setup                          hit@5     MRR
  full-text only (tsvector)       0.81    0.66
  local, semantic                 0.69    0.55
  local, hybrid                   0.81    0.67
  gemini, semantic                0.94    0.82
  gemini, hybrid                  0.94    0.83

Best: gemini, hybrid. Misses: 1
  - g10: I swapped the modem module. Do I have to adjust anything afterwards?
      top hit: wo-sr-001226#work-order-sr-001226#0
```

## Before you start

- [ ] You've read [Lesson 2.6](../../lessons/06-measuring-retrieval.md).
- [ ] You're in `classes/2-vector-search/start`. Search for `TODO(lab2.4)`: there are four markers in two files.
- [ ] Steps 1–3 and Step 5 don't need the other labs. Step 4 (`make eval-retrieval`) needs an index built with Labs 2.1–2.3 (`make db-up`, then `make index`).
- [ ] Step 5 needs Docker running.
- [ ] Already given, so read them: `GoldenCase`, `CaseResult`, `EvalReport`, `load_golden`, `is_relevant` and the CLI (`search_configs`, `print_report`, `main`) in `retrieval_eval.py`; the `pgvector_url` and `db_conn` fixtures in `tests/conftest.py`; `TopicEmbedder`, `sample_chunks` and `index_rows` in `tests/fakes.py`.

Run `make lab N=4` now. One test passes already: `test_the_shipped_golden_set_is_well_formed`.

**If you're behind,** Step 2 (MRR) is the one to skip: paste its answer and move on.

## Steps

### Step 1: hit-rate at k

In `app/eval/retrieval_eval.py`, find `# TODO(lab2.4): Compute the hit-rate at k.` `relevance[i][j]` is `True` when result `j` (0 is the top) of question `i` is relevant. Return the share of questions with at least one `True` in their first `k` flags.

<details><summary>Hint</summary>

Return `0.0` first if `relevance` is empty. Then `sum(1 for flags in relevance if any(flags[:k]))` counts the questions, and you divide by `len(relevance)`. `any(...)` is LINQ's `Any()`. `flags[:k]` is `Take(k)`.
</details>

Check:

```bash
uv run pytest -m lab2_4 -k hit_rate
```

```text
1 passed, 98 deselected
```

### Step 2: Mean Reciprocal Rank

Find `# TODO(lab2.4): Compute the mean reciprocal rank.` For each question, add `1 / rank` of the first relevant result (rank = index + 1), or 0 if there's none. Divide by the number of questions.

<details><summary>Hint</summary>

A nested loop works well: `for flags in relevance:`, then `for index, relevant in enumerate(flags):`. On the first `relevant`, add `1.0 / (index + 1)` and `break`. The `break` matters: only the first relevant hit counts. Return `0.0` for an empty list.
</details>

Check:

```bash
uv run pytest -m lab2_4 -k mrr
```

```text
1 passed, 98 deselected
```

### Step 3: Score the golden set

Find `# TODO(lab2.4): Score the answerable golden cases.` Run every answerable case through `search_fn`, keep the top `k` hits, turn them into relevance flags with the given `is_relevant`, and build the report.

<details><summary>Hint</summary>

Skip a case unless `case.answerable and case.expected_doc_ids`. For the rest: `hits = search_fn(case)[:k]` and `flags = [is_relevant(hit, case) for hit in hits]`. Keep every `flags` list for the two metrics. The rank is `flags.index(True) + 1 if True in flags else None`, and the top hit is `hits[0].chunk_id if hits else None`. `cases` is the number of results you made.
</details>

Check:

```bash
uv run pytest -m lab2_4 -k evaluate
```

```text
2 passed, 97 deselected
```

### Step 4: Measure our search

No new code. With the index built (`make index`):

```bash
make eval-retrieval
```

```text
Retrieval quality: 16 answerable golden questions, k=5, filtered by each question's model

  setup                          hit@5     MRR
  full-text only (tsvector)       0.81    0.66
  local, semantic                 0.69    0.55
  local, hybrid                   0.81    0.67
  gemini, semantic                0.94    0.82
  gemini, hybrid                  0.94    0.83

Best: gemini, hybrid. Misses: 1
  - g10: I swapped the modem module. Do I have to adjust anything afterwards?
      top hit: wo-sr-001226#work-order-sr-001226#0
```

The last line (a JSON summary) is left out here. It shows that Gemini semantic and hybrid tie on hit@5 (0.938), and hybrid has the slightly higher MRR (0.828 against 0.825). Ties between chunks are broken the same way on every machine (by `chunk_id`), so your numbers match these exactly.

Read the table with Lesson 2.6 in mind:

- **Semantic beats lexical.** The words-only setups find many answers but rank them lower (MRR about 0.55–0.67). Gemini ranks them first or second (0.82).
- **Hybrid adds exact words.** A part number like `PMTE4023` or a pin name in the Aux table is easy for full-text search and hard for meaning. Here hybrid only just beats semantic: our golden questions are mostly worded like a technician, not like a parts list.
- **The miss teaches something.** For `g10`, work orders come first, and they aren't wrong: each says "Replaced the Modem FRU, then aligned the reference oscillator (10.3)". The golden set expects the manual, so it counts as a miss. In Lab 2.3's API, add `"source": "manual"` to the filters for this question, and the manual comes back.

  Send the whole g10 question, word for word. The shipped query cache only knows the exact golden questions; a shortened one falls back to local vectors (`"embeddingMode": "local-fallback"`). With `make run` going:

  ```bash
  curl -s localhost:8000/api/v1/knowledge/search -H 'Content-Type: application/json' \
    -d '{"query": "I swapped the modem module. Do I have to adjust anything afterwards?", "k": 3, "mode": "semantic", "filters": {"source": "manual"}}'
  ```

  The top result is *11.2 Routine maintenance* (0.631444), which says the only routine task is the reference oscillator calibration, and *10.3 Reference oscillator alignment* is third. Without `"source": "manual"`, three modem-swap work orders come first.

Then try two variations:

```bash
make eval-retrieval ARGS=--no-filter
make eval-retrieval ARGS="--k 3"
```

Without the model filter, nothing changes: every chunk is an SLR 5500, so the filter has nothing to remove. It starts to matter the day a second repeater model is indexed. With k=3, Gemini drops to hit@3 0.88 and full-text to 0.75, while local hybrid holds at 0.81.

### Step 5: Your first Testcontainers test

Open `tests/test_lab2_4_container.py` and find `# TODO(lab2.4): Index 5 chunks, search, check the top.` This is a test body, not app code. The `db_conn` parameter is the fixture: pytest passes you a connection to an empty table in a real `pgvector/pgvector:pg17` container. Follow the five numbered comments.

<details><summary>Hint</summary>

`rows = index_rows(sample_chunks())` makes five `IndexRow`s with `TopicEmbedder` vectors, which point along one axis per topic word, so the results are easy to predict. `assert upsert_chunks(db_conn, rows) == 5`. Embed `"temperature too high"` with `TopicEmbedder().embed_query(...)`, run `semantic_search(db_conn, query, k=3)`, and assert the length and the top `doc_id`. Put a helpful message on each assert, like the other tests do.
</details>

Check:

```bash
uv run pytest tests/test_lab2_4_container.py -v
```

```text
tests/test_lab2_4_container.py::test_top_hit_comes_from_the_real_database PASSED [100%]
```

It takes about 2 seconds once the image is on your machine; the very first run also downloads `pgvector/pgvector:pg17`. This test uses your Lab 2.3 `upsert_chunks` and `semantic_search`. If you skipped Lab 2.3, it fails with that lab's `NOT DONE YET`.

**Reusing a database instead.** If containers start slowly on your machine, point the tests at a Postgres you already run with `FIELDASSIST_TEST_DATABASE_URL`. Don't point it at your class database: the `db_conn` fixture **empties `knowledge_chunks`** before every test, so the tests refuse any database whose name doesn't end in `_test`. Make a separate one in `make db-psql` with `CREATE DATABASE knowledge_test;`, then:

```bash
FIELDASSIST_TEST_DATABASE_URL=postgresql://course:course@localhost:5432/knowledge_test uv run pytest -m db
```

(In the Dev Container, use `host.docker.internal` instead of `localhost`.) The `_test` rule keeps your class index safe. A test database only ever holds the tests' 5 small sample chunks.

## Check your work

```bash
make lab N=4
```

```text
====================== 6 passed, 93 deselected in 1.69s =======================
================================= Lab progress =================================
  ✔ Lab 2.4   6/6 passing
```

Then run everything. With all four labs done and Docker running:

```bash
make check
```

```text
======================== 106 passed, 5 skipped in 3.04s ========================
================================= Lab progress =================================
  ✔ Lab 1.3   15/15 passing
  ✔ Lab 1.4   14/14 passing
  ✔ Lab 1.5   12/12 passing
  ✔ Lab 2.0   12/12 passing
  ✔ Lab 2.1   17/17 passing
  ✔ Lab 2.2   13/13 passing
  ✔ Lab 2.3   13/13 passing
  ✔ Lab 2.4   6/6 passing
```

The 5 skipped tests are Day 1's integration tests, which need the mock C# ACL (`make acl-up`).

## Stretch goals (if you finish early)

- Add a `recall_at_k` metric: the share of *all* expected documents found in the top k (useful for `g13`, which has five correct work orders).
- Print the rank of every case for the `gemini, hybrid` setup. Which questions are found, but not first?
- Write a second container test: upsert the five chunks, change one chunk's text, upsert again, and check that `count(*)` is still 5.

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `assert 0.6666666666666666 == 0.3333333333333333` in the hit-rate test | You checked every flag, not the first `k` | `any(flags[:k])` |
| `ZeroDivisionError: division by zero` | No check for an empty list | `if not relevance: return 0.0` |
| `AssertionError: Ranks start at 1; only the first hit counts` with `0.5625 == 0.4375` | No `break`: every relevant hit was added | `break` after the first relevant hit |
| `ZeroDivisionError: float division by zero` in the MRR test | `1.0 / index` with index 0 | `1.0 / (index + 1)` |
| `AssertionError: Skip cases with answerable=False (they have nothing to find)` with `assert 3 == 2` | Decline cases were scored | `if not (case.answerable and case.expected_doc_ids): continue` |
| `NotImplementedError: TODO(lab2.3): ...` from `make eval-retrieval` | The eval uses Lab 2.3's searches | Finish Lab 2.3, or paste its answers |
| ``✘ Can't reach Postgres at postgresql://...`` from `make eval-retrieval` | The database isn't running | `make db-up` (inside the Dev Container the URL is set for you) |
| `Note: the index has no Gemini vectors ...` and no gemini rows | The last index run was `EMBEDDER=local` | `make index` |
| `SKIPPED ... Docker is not running, so the database tests are skipped.` | Docker Desktop is closed | Start Docker and run again |
| The container test hangs for a minute on the first run | The `pgvector/pgvector:pg17` image is downloading | Wait; later runs take about 2 s |
| `FIELDASSIST_TEST_DATABASE_URL=... does not end in _test` | The variable points at your class database (`knowledge`) | Use a separate `knowledge_test` database |
