# Day 2 build path: Make the Manuals Searchable

> **How this page works.** Each lab is split into **nuggets**: one small change, one check, then the next. Work from top to bottom, in `classes/2-vector-search/start`, with Docker running. When a nugget isn't enough, its lab README has the full explanation.

| Mark | What you do |
| --- | --- |
| **Build** | Write it yourself. Hints and Claude Code can help you get there. |
| **Together** | The trainer writes it on the projector and explains each line. You type along. |
| **Paste and explain** | The code is long or fiddly, so the trainer shares it. Paste it, run the check, then answer the *Explain it back* question out loud. |
| **See it** | Run something and look at the result. |
| **Bonus** | Only if you're ahead. |

**Everyone follows the same path.** Each lab has a **catch-up point**. If you're behind at that minute, ask the trainer for the code of the nuggets you haven't finished, paste it, then carry on with the room. Pasting is never a fail: run the check and make sure you can explain the code.

**Day 2 starts in the [workbook](WORKBOOK.md).** Its Part 1 is Lab 2.0, a tiny search engine on ten notes that teaches embeddings, cosine similarity, chunks and pgvector (Steps 2.0.1 to 2.0.6, `make lab N=0`). It isn't split into nuggets here.

**Claude Code** is your tutor, not your typist: see [using Claude Code in class](../../reference/claude-code-in-class.md).

**By the end of the day, your app** turns 300 old work orders and three SLR 5500 documents into clean, redacted chunks, stores them in Postgres with their vectors, and answers `POST /api/v1/knowledge/search` by meaning and by keywords. A score proves the search works.

---

## Lab 2.1: Flatten and sanitize legacy data · 40 min

[Full lab](labs/lab-2-1-flatten-sanitize/README.md) · Files: `app/ingest/flatten.py`, `app/ingest/redact.py` · Progress: `make lab N=1`

**Catch-up point at minute 23:** be on 2.1.4. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 2.1.1 Read work orders in batches · Build · 8 min

Read 100 rows at a time, starting after the last ID you saw. It stays fast on a database with millions of rows.

- **TODO:** `Read work orders in keyset batches.`
- **Check:** `uv run pytest -m lab2_1 -k iter_work_orders` → `3 passed`

**Ask Claude:** "What does `yield` do, compared with `yield return` in C#?"

### 2.1.2 Flatten one work order · Paste and explain · 6 min

Join a work order, its notes and its parts into one short Markdown document. The text must match the docstring exactly.

- **TODO:** `Build the documented text and metadata.`
- **Check:** `uv run pytest -m lab2_1 -k test_flatten` → `5 passed`
- **Paste:** the trainer shares the code.

**Explain it back:** why do we leave the technician's name and the cost out of the document?

### 2.1.3 The redaction rules · Paste and explain · 6 min

A list of `(tag, regex, replacement)` rules for secrets, emails, IPs, phone numbers and addresses. Three of the regexes are given in the TODO comment.

- **TODO:** `Return the redaction rules.`
- **Check:** the tests need 2.1.4 too, so check both together there.
- **Paste:** the trainer shares the code.

**Explain it back:** why must the secret rules run before the IP rule?

### 2.1.4 Apply the rules, then the names · Build · 8 min

Run every rule over the text and count what each one replaced. Then replace the names we know.

- **TODO:** `Apply the rules, then redact names.`
- **Check:** `uv run pytest -m lab2_1 -k "test_redact or no_leaks"` → `8 passed`

### 2.1.5 No secrets reach the index · See it · 4 min

```bash
uv run pytest -m lab2_1 -k shipped_chunks     # 1 passed
make lab N=1                                  # ✔ Lab 2.1 17/17 passing
```

**Your app can now turn old database rows into clean documents, with no personal data.**

---

## Lab 2.2: Chunk and embed with provenance · 55 min

[Full lab](labs/lab-2-2-chunk-embed/README.md) · Files: `app/ingest/chunking.py`, `app/services/embeddings.py` · Progress: `make lab N=2`

**The room builds 2.2.1 together first.** Catch-up point at minute 33: be on 2.2.5. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 2.2.1 Split at the headings · Together · 12 min

Each section keeps the path of headings above it, such as `11. Maintenance > 11.9 Torque charts`. That path becomes the citation.

- **TODO:** `Split the text at its headings.`
- **Check:** `uv run pytest -m lab2_2 -k split_sections` → `1 passed`
- **The trainer types it on the projector;** type along.

**Explain it back:** a `##` heading follows a `###` one. What happens to the path?

### 2.2.2 Pack each section into chunks · Paste and explain · 6 min

Long sections are cut into pieces of at most `max_chars`. Each new piece starts with the end of the previous one (the **overlap**).

- **TODO:** `Pack each section into chunks.`
- **Check:** `uv run pytest -m lab2_2 -k "chunk_markdown or long"` → `3 passed`
- **Paste:** the trainer shares the code.

**Explain it back:** what could go wrong with no overlap at all?

### 2.2.3 Hash the content · Build · 4 min

The same text always gives the same hash, so we can spot what changed.

- **TODO:** `Return the sha256 hex of section + text.`
- **Check:** `uv run pytest -m lab2_2 -k content_hash` → `1 passed`

### 2.2.4 A local embedder · Build · 8 min

A free, offline stand-in for Gemini embeddings: each word adds +1 or -1 at one of 768 positions.

- **TODO:** `Build a hashed bag-of-words vector.`
- **Check:** `uv run pytest -m lab2_2 -k "local_embedder or offline_rule"` → `5 passed`

**Ask Claude:** "Why not use Python's built-in `hash()` here?"

### 2.2.5 Plan the re-index · Build · 10 min

Compare what's in the database with the fresh chunks: insert, update, leave alone or delete.

- **TODO:** `Sort chunks into insert, update, delete.`
- **Check:** `uv run pytest -m lab2_2 -k plan_reindex` → `1 passed`

### 2.2.6 Match the shipped embeddings · See it · 4 min

```bash
uv run pytest -m lab2_2 -k shipped_embeddings   # 1 passed: your chunks match the real Gemini vectors
make db-up                                      # start Postgres for the next lab
```

**Your app can now cut documents into cited chunks, and knows which ones changed.**

---

## Lab 2.3: Knowledge index and search API · 55 min

[Full lab](labs/lab-2-3-knowledge-search/README.md) · Files: `app/services/retrieval.py`, `app/api/knowledge.py` · Progress: `make lab N=3`

**The room builds 2.3.3 together at about minute 12.** Catch-up point at minute 32: be on 2.3.5. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 2.3.1 Upsert the chunks · Paste and explain · 6 min

**Upsert** means insert the row, or update it if the ID already exists. It's what makes `make index` safe to run again.

- **TODO:** `Upsert the rows with ON CONFLICT.`
- **Check:** `uv run pytest -m lab2_3 -k upsert` → `1 passed`
- **Paste:** the trainer shares the code.

**Explain it back:** what is `EXCLUDED` in `ON CONFLICT ... DO UPDATE`?

### 2.3.2 Build the index · See it · 3 min

```bash
make index      # 471 chunks into Postgres, with their Gemini vectors
```

### 2.3.3 Search by meaning · Together · 10 min

`<=>` is pgvector's cosine distance. Smaller means closer, and `1 - distance` is the score.

- **TODO:** `Return the k nearest chunks.`
- **Check:** `uv run pytest -m lab2_3 -k semantic_search` → `2 passed`

### 2.3.4 The search endpoint · Build · 10 min

Embed the question, run the search the request asks for, and return the hits.

- **TODO:** `Embed, search, build the response.` in `app/api/knowledge.py`
- **Check:** `uv run pytest -m lab2_3 -k search_endpoint` → `4 passed`

### 2.3.5 Merge two rankings with RRF · Build · 8 min

**Reciprocal Rank Fusion** merges ranked lists using only the ranks: each hit scores `1 / (k + rank)` in every list it appears in.

- **TODO:** `Fuse the ranked lists with RRF.`
- **Check:** `uv run pytest -m lab2_3 -k rrf` → `1 passed`

### 2.3.6 Hybrid search · Build · 4 min

Combine both searches: meaning finds "fan stopped", and keywords find an exact part number like `PMTE4023`.

- **TODO:** `Fuse semantic and full-text results.`
- **Check:** `uv run pytest -m lab2_3 -k hybrid_search` → `1 passed`

### 2.3.7 Search your index · See it · 5 min

With `make run` going:

```bash
curl -s localhost:8000/api/v1/knowledge/search -H 'Content-Type: application/json' \
  -d '{"query": "Reference LED off", "k": 3, "filters": {"source": "work_order"}}'
```

Then run `make index` twice and read the second run: no chunk changed, so nothing is embedded or rewritten.

**Your app can now search manuals and old repairs by meaning and by exact codes.**

---

## Lab 2.4: Quality check and a Testcontainers test · 45 min

[Full lab](labs/lab-2-4-quality-testcontainers/README.md) · Files: `app/eval/retrieval_eval.py`, `tests/test_lab2_4_container.py` · Progress: `make lab N=4`

**Catch-up point at minute 20:** be on 2.4.4. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 2.4.1 Hit rate at k · Build · 5 min

The share of questions with at least one right answer in the top k.

- **TODO:** `Compute the hit-rate at k.`
- **Check:** `uv run pytest -m lab2_4 -k hit_rate` → `1 passed`

### 2.4.2 Mean Reciprocal Rank · Build · 7 min

Rewards a right answer that comes *early*: rank 1 scores 1.0, rank 2 scores 0.5, rank 4 scores 0.25.

- **TODO:** `Compute the mean reciprocal rank.`
- **Check:** `uv run pytest -m lab2_4 -k mrr` → `1 passed`

### 2.4.3 Score the golden set · Paste and explain · 6 min

Run every answerable golden question through the search, and score the results.

- **TODO:** `Score the answerable golden cases.`
- **Check:** `uv run pytest -m lab2_4 -k evaluate` → `2 passed`
- **Paste:** the trainer shares the code.

**Explain it back:** why do we skip the questions marked not answerable?

### 2.4.4 Measure our search · See it · 6 min

```bash
make eval-retrieval                  # Hit@5 and MRR for our search
make eval-retrieval ARGS=--no-filter # without the model filter: compare the numbers
```

### 2.4.5 Your first Testcontainers test · Build · 12 min

A test against a real pgvector database in a throwaway container. In C#, the same library exists as Testcontainers for .NET.

- **TODO:** `Index 5 chunks, search, check the top.` in `tests/test_lab2_4_container.py`
- **Check:** `uv run pytest tests/test_lab2_4_container.py -v`

If there's time, the trainer shows the same index in Pinecone.

**Your app now has a search you can measure, and a test that runs it against a real database.**

---

## Final demo

`make index`, then a search answered with sources, then the quality report, then the container test green. Finish with the [quiz](quiz.md).

### Bonus

- [Lab 2.5: the same index in Pinecone](labs/lab-2-5-pinecone-optional/README.md). It needs an approved account, so ask the trainer first.
- The **Stretch goals** at the end of each lab README.
