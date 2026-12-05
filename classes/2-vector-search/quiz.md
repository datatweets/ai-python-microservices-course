# Class 2 quiz

> **Time:** 10 min · Eight questions on today's ideas. Answer each one first, then open the answer.

## 1. Keyset or OFFSET

The legacy database grows to 30 million work orders. A teammate reads them with `LIMIT 100 OFFSET ?`, adding 100 each time. Why does the job get slower and slower? What does `iter_work_orders` do instead, and why is it a generator?

<details><summary>Answer</summary>

`OFFSET n` makes the database walk past `n` rows before it returns anything, so batch 300,000 walks past 30 million rows. Keyset pagination remembers the last id and asks for `WHERE work_order_id > ? ORDER BY work_order_id LIMIT ?`; the primary key index jumps straight there, so every batch costs the same. It's a generator (`yield`) so only one batch is in memory at a time, like `yield return` in C#. (Lesson 2.1, Lab 2.1)
</details>

## 2. Allowlist and denylist

Why do we read only a fixed list of columns from `work_orders` (an allowlist) *and* run regex redaction over the notes (a denylist)? Wouldn't one of them be enough?

<details><summary>Answer</summary>

Neither is enough alone. The allowlist is the strong defense: columns like `customer_contact`, `dispatch_notes` and the `technicians` table never leave the database, so they can't leak, and billing or ETL columns don't add noise (schema bloat). But free text, like notes, can't be allowlisted: a technician can type a phone number or a password anywhere. The denylist catches those known patterns, and a test sweeps all 300 real documents for leaks. (Lessons 2.1 and 2.2)
</details>

## 3. Chunks and the hard table

The RX-300 alarm code table (section 4.2) is longer than one chunk. How does our chunker split it, and why does each piece repeat the header row? Why does it get no overlap?

<details><summary>Answer</summary>

`split_table` cuts it between rows, into three chunks, and starts every piece with the two header lines. Without the header, a row like `| E-27 | FAN_MODULE_MISSING | Major | ...` has no column names, so neither a person nor a model can tell what each value means. Overlap would repeat half a row, which is noise, and the repeated header already gives each piece its context. (Lesson 2.3)
</details>

## 4. Why didn't my chunk get a vector?

`make index` prints `! 4 chunks have no shipped vector: their text differs from the shipped chunks.` What happened, what does it mean for search, and how do you fix it?

<details><summary>Answer</summary>

Shipped Gemini vectors are looked up by content hash (SHA-256 of `section` + `"\n"` + `text`). Four of your chunks aren't byte-for-byte the same as the shipped ones, for example `, closed: ` written for an open work order, or a different redaction placeholder. Those four are still indexed, but searched with local vectors only. Run `test_your_corpus_matches_the_shipped_embeddings` to find the first one, fix the code (or paste the lab's answer), and run `make index` again: only those four chunks are updated. (Lessons 2.4, Labs 2.2 and 2.3)
</details>

## 5. Offline queries

With the default settings, what happens to each of these queries, and what does `embeddingMode` say? (a) `"  PA FAN   alarm "` (b) `"my fan makes a grinding noise"`

<details><summary>Answer</summary>

(a) Cache matching ignores case and extra spaces, so it finds the shipped Gemini vector for "PA fan alarm", compares it with the `embedding` column, and says `"precomputed"`. (b) It isn't in the 52-query cache, so it's embedded with `LocalEmbedder` (no API call), compared with `embedding_local`, and says `"local-fallback"`. Live Gemini calls happen only with `FIELDASSIST_EMBEDDING_PROVIDER=gemini`. (Lesson 2.4, Lab 2.3)
</details>

## 6. Reading scores

A semantic search returns a top score of 0.71. The same query in hybrid mode returns 0.0323. A colleague says "hybrid is much worse". What do you tell them?

<details><summary>Answer</summary>

The two scores aren't comparable. Semantic scores are 1 − cosine distance; with Gemini, good matches are about 0.6–0.75 and unrelated text is still about 0.5. Hybrid scores are RRF values: the sum of 1 / (60 + rank) over the two lists, from about 0.016 to 0.033 (1/61 + 1/61 ≈ 0.0328 for a chunk that is first in both). Only the order within one response matters. To compare search quality, use hit@k and MRR on the golden set. (Lesson 2.5)
</details>

## 7. hit@k and MRR

Three questions. The first relevant result is at rank 1 for the first question, at rank 4 for the second, and the third question has none in the top 5. What are hit@5 and MRR? What does the gap between them tell you?

<details><summary>Answer</summary>

hit@5 = 2/3 ≈ 0.67 (two questions found something in the top 5). MRR = (1/1 + 1/4 + 0) / 3 ≈ 0.42. When hit@k is much higher than MRR, the answers are there but buried. That's what the words-only setups show today (hit@5 0.81–0.94, MRR about 0.55–0.61), while Gemini semantic search ranks them first or second (MRR 0.91). (Lesson 2.6, Lab 2.4)
</details>

## 8. A real database in a test

Your Lab 2.4 test uses `db_conn`. Where does that database come from, what happens on a laptop without Docker, and why shouldn't you set `FIELDASSIST_TEST_DATABASE_URL` to your class database?

<details><summary>Answer</summary>

The session fixture `pgvector_url` in `tests/conftest.py` starts `pgvector/pgvector:pg17` with Testcontainers once per test run (like an xUnit collection fixture) and stops it at the end. `db_conn` connects, creates the schema and empties the table before each test. Without Docker, the db tests are skipped with `Docker is not running, so the database tests are skipped.`, not failed. Because `db_conn` empties `knowledge_chunks`, pointing it at your class database would delete your index. That's why the tests refuse any database name that doesn't end in `_test`: use a separate `knowledge_test` database. (Lesson 2.6, Lab 2.4)
</details>
