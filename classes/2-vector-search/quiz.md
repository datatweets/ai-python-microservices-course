# Day 2 quiz: Make the Manuals Searchable

> **Time:** 10 min · Eight questions on today's ideas. Answer each one first, then open the answer.

## 1. Keyset or OFFSET

The legacy database grows to 30 million work orders. A teammate reads them with `LIMIT 100 OFFSET ?`, adding 100 each time. Why does the job get slower and slower? What does `iter_work_orders` do instead, and why is it a generator?

## 2. Allowlist and denylist

Why do we read only a fixed list of columns from `work_orders` (an allowlist) *and* run regex redaction over the notes (a denylist)? Wouldn't one of them be enough?

## 3. Chunks and the hard table

The 25-row Aux connector pinout table (service manual section 7.2.8) is longer than one chunk. How does our chunker split it, and why does each piece repeat the header row? Why does it get no overlap?

## 4. Why didn't my chunk get a vector?

`make index` prints `! 4 chunks have no shipped vector: their text differs from the shipped chunks.` What happened, what does it mean for search, and how do you fix it?

## 5. Offline queries

With the default settings, what happens to each of these queries, and what does `embeddingMode` say? (a) `"  FAN   alarm "` (b) `"my fan makes a grinding noise"`

## 6. Reading scores

A semantic search returns a top score of 0.71. The same query in hybrid mode returns 0.0323. A colleague says "hybrid is much worse". What do you tell them?

## 7. hit@k and MRR

Three questions. The first relevant result is at rank 1 for the first question, at rank 4 for the second, and the third question has none in the top 5. What are hit@5 and MRR? What does the gap between them tell you?

## 8. A real database in a test

Your Lab 2.4 test uses `db_conn`. Where does that database come from, what happens on a laptop without Docker, and why shouldn't you set `FIELDASSIST_TEST_DATABASE_URL` to your class database?

