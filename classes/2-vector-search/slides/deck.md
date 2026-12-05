---
marp: true
theme: fielddx
paginate: true
footer: "Class 2 · Vector Databases & Semantic Search"
---

<!-- _class: title -->
<!-- _paginate: false -->

# Vector Databases & Semantic Search

PGVector, plus Pinecone, for C# engineers
Class 2 of 5 · AI-Enabled Python Microservices

---

<!-- _class: divider -->

# Welcome

09:00–09:15 · Class 1 recap, today's goal

---

## Class 1 recap: the intake service

- `POST /api/v1/inspections` with strict Pydantic
- Priorities, stable ids, ProblemDetails
- Safe retries to the C# ACL
- Photo upload, audio over a WebSocket
- All finished in today's starter

---

## Today's problem: where is the answer?

- "RX-300 keeps losing GPS timing"
- The fix is in old work orders
- …spread over 6 tables, 27 columns
- And in manuals, under `SYNC_LOSS`
- `LIKE '%GPS%'` finds neither

---

## What we build today

```text
legacy DB ──flatten──redact──┐
manuals ─────────────────────┼─chunk─embed─▶ pgvector ─▶ /knowledge/search
device logs ──────redact─────┘      (477 chunks)          semantic + hybrid
```

- One batch job: `make index`
- Every result cites doc, version, section
- A quality score: `make eval-retrieval`

---

## By 17:00 you can…

- Flatten and batch a large legacy DB
- Redact secrets and PII, with tests
- Chunk by structure, with overlap
- Embed with provenance, re-index changes
- Search pgvector: filters, HNSW, hybrid
- Score retrieval: hit@k, MRR

---

## Start here

```bash
cd classes/2-vector-search/start
make db-up      # Postgres + pgvector on :5432
make setup      # uv sync
make check      # every test + progress
```

- Dev Container: database URL already set
- Class 1 labs: already green

---

## A fresh `make check`

```text
39 failed, 51 passed, 5 skipped, 4 errors
  ✔ Lab 1.3 … ✔ Lab 1.5
  ✘ Lab 2.1   0/17 passing   (17 to go)
  ✘ Lab 2.2   1/13 passing   (12 to go)
  ✘ Lab 2.3   4/13 passing   (9 to go)
  ✘ Lab 2.4   1/6 passing   (5 to go)
```

- 4 errors: Lab 2.3 fixtures need your upsert
- No Docker? DB tests skip, not fail

---

## It costs nothing today

- Chunk vectors: shipped Gemini, in `data/embeddings/`
- Queries: a shipped cache of 52
- Anything else: `"local-fallback"`
- Live Gemini: only if you switch it on

---

<!-- _class: divider -->

# Legacy data prep

09:15–10:30 · Lessons 2.1 and 2.2 · Lab 2.1

---

## The legacy database

| Table | Rows |
| --- | --- |
| `work_orders` (27 columns) | 300 |
| `work_order_notes` | about 950 |
| `parts_used`, `equipment` | 163, 130 |
| `sites`, `technicians` | 60, 18 |

Normalized, wide, full of personal data

---

## Schema bloat

- Billing codes, ETL ids, CRM refs, row versions
- Customer contacts, street addresses
- Embedding them adds noise to search
- …and copies PII into the index
- Fix: an **allowlist** of columns
- Free text still needs a **denylist**

---

## One lean document per work order

```text
# Work order SR-001037
Equipment: RX-300 serial NW-LLWLAWYZ, firmware 5.0.2
Site: SITE-0016
Opened: 2026-06-20, closed: 2026-06-22, status: closed
Symptom: SYNC_LOSS: Lost GNSS timing after lightning ...
Root cause: GNSS surge arrestor failed after lightning
Parts used: NW-SA-GPS GNSS surge arrestor x1

Notes:
- 2026-06-20: Arrived on site. Send the report to [EMAIL] ...
```

Metadata: `source_id`, `created_at`, `model`, `site_id`, `symptom_code`, `status`

---

## Big tables: keyset, not OFFSET

```sql
-- slower every page
SELECT ... ORDER BY id LIMIT 100 OFFSET 1000000;

-- same cost every page
SELECT ... WHERE work_order_id > ?
ORDER BY work_order_id LIMIT 100;
```

<div class="bridge">

EF Core: `Where(x => x.Id > lastId).OrderBy(x => x.Id).Take(100)`

</div>

---

## Generators: one batch at a time

```python
def iter_work_orders(conn, batch_size=100):
    last_id = 0
    while True:
        rows = conn.execute(QUERY, (last_id, batch_size)).fetchall()
        if not rows:
            return
        yield rows
        last_id = rows[-1]["work_order_id"]
```

<div class="bridge">

`IEnumerable<T>` with `yield return`, but you can iterate it only once

</div>

---

## Why redact before embedding?

- The index is a copy of your text
- Hard to audit, hard to delete from
- Search results show it
- Class 3's LLM will quote it
- So: clean first, then embed

---

## Order matters

1. Secrets: `password: [SECRET]`, `nwk_live_…`
2. Emails
3. IPs (not firmware `4.2.1`)
4. Phones, three formats
5. Street addresses
6. Names, from the technician list

---

## Replace and count with `subn`

```python
PASSWORD = re.compile(r"(?i)\b(?P<key>password|pwd)\s*[:=]\s*\S+")
note = "Password: Nw!site2024 - ask dana.whitfield@northwind-fs.example"
note, found = PASSWORD.subn(r"\g<key>: [SECRET]", note)
# 'Password: [SECRET] - ask dana...'   found == 1
```

<div class="bridge">

`Regex.Replace` plus a count · `(?P<key>…)` and `\g<key>`, not `${key}`

</div>

---

## Prove it with tests

- Unit cases: `(212) 555-0142` → `[PHONE]`
- A sweep over all 300 real work orders
- No email, phone, IP, secret or name left
- Every run prints its counts:

```text
Redacted: 46 ADDRESS, 165 EMAIL, 157 IP, 546 NAME, 153 PHONE, 27 SECRET
```

---

<!-- _class: lab -->

# Lab 2.1: Flatten and sanitize

**Goal:** lean, redacted documents, read in keyset batches
**Check:** `make lab N=1` → `✔ Lab 2.1   17/17 passing`
**Time:** 40 min

---

<!-- _class: divider -->

# Break

10:30–10:45

---

<!-- _class: divider -->

# Chunking & embeddings

10:45–12:30 · Lessons 2.3 and 2.4 · Lab 2.2

---

## Split by structure first

```text
# 5. Troubleshooting
## 5.1 PA fan alarm (PA_FAN_FAIL)
   → section = "5. Troubleshooting > 5.1 PA fan alarm (PA_FAN_FAIL)"
```

- Then by size: 1,200 characters
- Blocks at blank lines; long ones by lines

<div class="bridge">

A breadcrumb, or a `Stack<string>` of headings

</div>

---

## Size and overlap trade-offs

| | Small chunks | Large chunks |
| --- | --- | --- |
| Precision | one topic each | topics mixed |
| Context | can lose a warning | whole procedure |
| Cost | more vectors | fewer |

Overlap 150 chars: keeps text across a cut, adds duplicates

---

## The hard table

- RX-300 §4.2: 16 rows × 7 columns
- Split between rows → **3 chunks**
- Each repeats the header row
- No overlap for tables
- Golden questions `g07`, `g08`

---

## Ids you can trust

```text
rx-200-manual-v3.1#5-troubleshooting-5-1-pa-fan-alarm-pa-fan-fail#0
<doc_id>          #<section slug>                                #<part>
```

- Same input, same id
- So re-indexing updates in place
- 477 chunks: 68 manual, 300 work order, 109 log

---

## What is an embedding?

- 768 numbers computed from a text
- Similar meaning → similar direction
- Compare with cosine similarity
- Normalized: similarity = dot product

---

## Meaning, not words

| "lost GPS timing" vs | Local | Gemini |
| --- | --- | --- |
| "SYNC_LOSS" | 0.00 | 0.75 |
| "GNSS antenna fault" | 0.00 | 0.68 |
| "PA fan alarm" | 0.00 | 0.49 |

Gemini: good ≈ 0.6–0.75, unrelated ≈ 0.5

---

## Our embedders

| | What | Cost |
| --- | --- | --- |
| `GeminiEmbedder` | `gemini-embedding-001` @ 768 | money, rate limit |
| `PrecomputedEmbedder` | shipped Gemini vectors | free |
| `LocalEmbedder` (you) | hashed bag of words | free, lexical |

Task types: `RETRIEVAL_DOCUMENT`, `RETRIEVAL_QUERY`

---

## The hashing trick

```python
for token in tokenize(text):           # "pa", "fan", "alarm"
    digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
    index = int.from_bytes(digest[1:], "big") % 768
    sign = 1.0 if digest[0] % 2 == 0 else -1.0
    vector[index] += sign
return normalize(vector)
```

Not `hash()`: it changes every process

---

## Re-index only what changed

| In DB? | Hash | Plan |
| --- | --- | --- |
| no | | insert |
| yes | different | update |
| yes | same | unchanged: no embedding |
| only in DB | | delete |

Second `make index`: `477 unchanged`

<div class="bridge">

The content hash (SHA-256 of section + text) is an ETag per chunk

</div>

---

## The exact-match rule

- Shipped vectors are found **by hash**
- Your chunks must match byte for byte
- Two tests tell you early
- A miss isn't a bug: it's "different"
- `make index` says how many differ

---

<!-- _class: lab -->

# Lab 2.2: Chunk and embed with provenance

**Goal:** 477 cited chunks, local vectors, a re-index plan
**Check:** `make lab N=2` → `✔ Lab 2.2   13/13 passing`
**Time:** 55 min

---

<!-- _class: divider -->

# Lunch

12:30–13:30

---

<!-- _class: divider -->

# PGVector search design

13:30–15:00 · Lesson 2.5 · Lab 2.3

---

## The `knowledge_chunks` table

```sql
chunk_id        text PRIMARY KEY,
doc_id, source, model, version, section, text,
content_hash    text,
metadata        jsonb,
embedding       vector(768),   -- Gemini
embedding_local vector(768),   -- local fallback
tsv             tsvector GENERATED ALWAYS AS (...) STORED
```

---

## Nearest first with `<=>`

```sql
SELECT chunk_id, 1 - (embedding <=> %(query_vec)s) AS score
FROM knowledge_chunks
WHERE embedding IS NOT NULL AND model = %(model)s
ORDER BY embedding <=> %(query_vec)s
LIMIT %(k)s;
```

- `<=>` = cosine distance; score = 1 − distance

---

## Exact or HNSW

- Exact: compare with every row
- HNSW: a graph of neighbors, approximate
- `USING hnsw (embedding vector_cosine_ops)`
- At 477 rows Postgres still reads them all
- Pays off at tens of thousands

---

## Filters are just `WHERE`

- `model`, `source`, `version` columns
- A B-tree index helps
- HNSW filters after the walk…
- …so we set `hnsw.iterative_scan`

<div class="bridge">

`%(model)s` is `@model` · `sql.Identifier` for column names

</div>

---

## Hybrid: Reciprocal Rank Fusion

```python
for ranked in (semantic, full_text):
    for rank, hit in enumerate(ranked, start=1):
        totals[hit.chunk_id] = totals.get(hit.chunk_id, 0.0) + 1 / (60 + rank)
```

- "what does E-27 mean": semantic misses the table
- Full-text ranks it 2nd: exact codes
- Ranks, not scores: no tuning

---

## What does `score` mean?

| Mode | Score | Typical |
| --- | --- | --- |
| semantic, Gemini | 1 − distance | 0.6–0.75 good |
| semantic, local | 1 − distance | 0 to ~0.7 |
| hybrid (default) | RRF | 0.016–0.033 |

Never compare across modes

---

## The search API

```text
POST /api/v1/knowledge/search
{"query": "...", "k": 5, "mode": "hybrid",
 "filters": {"model": "RX-300", "source": "work_order"}}

→ {"query": ..., "embeddingMode": "precomputed",
   "results": [{chunkId, docId, source, model,
                version, section, score, text}]}
```

A plain `def`: psycopg blocks, so FastAPI uses its thread pool

---

<!-- _class: lab -->

# Lab 2.3: Knowledge index and search API

**Goal:** upsert, semantic and hybrid search, the endpoint
**Check:** `make lab N=3` → `✔ Lab 2.3   13/13 passing`
**Time:** 60 min

---

## Re-index, live

```text
make index EMBEDDER=local   Plan: 0 to insert, 477 to update, ...
make index                  Plan: 0 to insert, 477 to update, ...
make index                  Plan: ... 477 unchanged
```

- New model → every row changed
- Same content, same model → nothing
- `--dry-run` shows, `--full` redoes all

---

## Traps in today's data

- RX-200 §6.1: 1.2 N·m (v3.0) vs 0.6 N·m (v3.1)
- Near-duplicates tie in results
- PX-50 §4.2 hides a prompt injection
- Search finds them; Class 3 decides

---

## pgvector or Pinecone?

| | pgvector | Pinecone |
| --- | --- | --- |
| Runs | your Postgres | their cloud |
| Next to your data | joins, one backup | separate store |
| Filters | any SQL | metadata syntax |
| Hybrid | built in | not out of the box |
| Scale | you tune | billions, managed |

---

<!-- _class: divider -->

# Break

15:00–15:15

---

<!-- _class: divider -->

# Retrieval quality & first container test

15:15–16:30 · Lesson 2.6 · Lab 2.4 · Pinecone demo

---

## A golden set

- 20 questions, answers located in advance
- `g01`–`g14` answerable
- `g15` version trap · `g16` injection
- `g17`–`g20` must be declined
- We score the 16 answerable ones

---

## Two numbers

- **hit@k:** any relevant result in the top k?
- **MRR:** average of 1 / first relevant rank
- Rank 1 → 1.0, rank 2 → 0.5, none → 0
- High hit@k, low MRR: buried answers

---

## Semantic beats lexical

| Setup | hit@5 | MRR |
| --- | --- | --- |
| full-text only | 0.81 | 0.56 |
| local, semantic | 0.94 | 0.55 |
| local, hybrid | 0.88 | 0.61 |
| Gemini, semantic | 0.94 | 0.91 |
| Gemini, hybrid | 1.00 | 0.91 |

16 answerable, k=5, model filter

---

## What the miss teaches

- `g02`: "Coverage dropped … after a lightning storm"
- Storm work orders crowd out the manual
- Add `"source": "manual"` → §5.2 first
- Or use hybrid search
- Try it with the **full** question (Lab 2.4's `curl`)

---

## Testcontainers in one slide

```python
@pytest.fixture(scope="session")
def pgvector_url():
    with PostgresContainer("pgvector/pgvector:pg17", ...) as pg:
        yield pg.get_connection_url()
```

- One real pgvector per test run
- No Docker → skipped, not failed

<div class="bridge">

`scope="session"` is an xUnit collection fixture

</div>

---

<!-- _class: lab -->

# Lab 2.4: Quality check and Testcontainers

**Goal:** hit@k, MRR, the eval table, a real-DB test
**Check:** `make lab N=4` → `✔ Lab 2.4   6/6 passing`
**Time:** 45 min

---

## Trainer demo: Pinecone (watch along)

```bash
uv sync --group pinecone
uv run python labs-extra/pinecone/pinecone_lab.py upsert
uv run python labs-extra/pinecone/pinecone_lab.py eval
uv run python labs-extra/pinecone/pinecone_lab.py delete
```

- Same shipped vectors, same cosine distance
- Optional Lab 2.5: needs an approved account

---

<!-- _class: divider -->

# Final demo and wrap-up

16:30–17:00 · index, search, quality, container test

---

## Show it works

```bash
make index              # 477/477 found in data/embeddings
make run                # then curl /api/v1/knowledge/search
make eval-retrieval     # Gemini MRR 0.91 vs full-text 0.56
uv run pytest tests/test_lab2_4_container.py -v
make check              # 94 passed, 5 skipped
```

---

## What you built today

- Lean, redacted documents from a legacy DB
- 477 cited chunks with content hashes
- A re-index that skips unchanged chunks
- Semantic and hybrid search in pgvector
- A quality score and a real-DB test

---

## Next steps

- Take the [quiz](../quiz.md)
- `git pull` tonight for `solution/`
- Class 3: cited answers with LangChain and Gemini
- Questions: ask now, or in the class chat
