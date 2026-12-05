# Lab 2.2: Chunk and embed with provenance

**Goal:** split every document into cited chunks, hash them, embed them locally, and plan a re-index · **Time:** 55 min · **Files you'll edit:** `app/ingest/chunking.py`, `app/services/embeddings.py`

## What you'll build

The middle of the ingest pipeline. Manuals, work orders and device logs are split at their headings, then by size, into 477 chunks. Each chunk has a stable id, its heading path and a content hash. You also write the free, offline `LocalEmbedder`, and the plan that tells `make index` what to insert, update or delete.

At the end, a dry run against the database shows the plan for an empty index:

```text
Data: /workspaces/ai-python-microservices-course/data
Loaded 4 manuals, 300 work orders, 100 device-log weeks
Redacted: 46 ADDRESS, 165 EMAIL, 157 IP, 546 NAME, 153 PHONE, 27 SECRET
Chunked into 477 chunks (max_chars=1200, overlap=150)
Plan: 477 to insert, 0 to update, 0 to delete, 0 unchanged
Dry run: nothing written.
```

## Before you start

- [ ] You've read [Lesson 2.3](../../lessons/03-chunking.md) and [Lesson 2.4](../../lessons/04-embeddings.md).
- [ ] You're in `classes/2-vector-search/start`. Search for `TODO(lab2.2)`: there are five markers in two files.
- [ ] Steps 1–5 don't need Lab 2.1. Step 6 builds the whole corpus, so it needs Lab 2.1 finished (or its answers pasted).
- [ ] Already given, so read them: `slugify`, `make_chunk_id`, `is_table`, `split_table`, `split_long_text`, `split_blocks` and `overlap_tail` in `chunking.py`; `tokenize`, `normalize`, `embedding_input`, `PrecomputedEmbedder`, `GeminiEmbedder` and `QueryEmbedder` in `embeddings.py`.

Run `make lab N=2` now. One test already passes: `test_gemini_embedder_batches_and_sets_task_types` checks the given Gemini code (100 texts per request, the right task types) with a fake client.

## Steps

### Step 1: Split at the headings

In `app/ingest/chunking.py`, find `# TODO(lab2.2): Split the text at its headings.` Walk the lines, keep the current heading path, and collect each section's body as a `Section(path, body)`.

<details><summary>Hint</summary>

Keep `sections`, `path` (a list) and `body` (a list of lines). A small inner function `flush()` saves the current section if `"\n".join(body).strip()` isn't empty, then empties `body` with `body.clear()`. Don't write `body = []` there: inside a nested function that makes a new local `body`, and Python fails with `UnboundLocalError`. For each line, `match = HEADING_RE.match(line)`. On a heading: `flush()`, then `level = len(match[1])` and `path = path[: level - 1] + [match[2]]`. Otherwise append the line to `body`. Call `flush()` once more after the loop. Store `tuple(path)`, because a `Section` is immutable.
</details>

<details><summary>Show the answer</summary>

```python
    sections: list[Section] = []
    path: list[str] = []
    body: list[str] = []

    def flush() -> None:
        text = "\n".join(body).strip()
        if text:
            sections.append(Section(tuple(path), text))
        body.clear()

    for line in markdown.splitlines():
        match = HEADING_RE.match(line)
        if match:
            flush()
            level = len(match[1])
            path = path[: level - 1] + [match[2]]
        else:
            body.append(line)
    flush()
    return sections
```
</details>

Check:

```bash
uv run pytest -m lab2_2 -k split_sections
```

```text
1 passed, 98 deselected
```

### Step 2: Pack each section into chunks

Find `# TODO(lab2.2): Pack each section into chunks.` For every section, pack the blocks from `split_blocks(section.body, max_chars)` into pieces of at most `max_chars`, add the overlap, and make one `Chunk` per piece.

<details><summary>Hint</summary>

The section name is `" > ".join(section.path) or doc.title`. To pack: if there's a last piece and `len(pieces[-1]) + 2 + len(block) <= max_chars` (the 2 is the `"\n\n"` between them), add the block to it; otherwise start a new piece. Then loop with `enumerate(pieces)`: for `part > 0`, `tail = overlap_tail(pieces[part - 1], overlap)`, and the chunk text is `f"{tail}\n\n{piece}"` when `tail` isn't empty. Take the overlap from the previous **piece**, not from the previous chunk's text (which already has its own overlap). Copy `doc_id`, `source`, `model`, `version` and `metadata` from the document.
</details>

<details><summary>Show the answer</summary>

```python
    chunks: list[Chunk] = []
    for section in split_sections(doc.text):
        name = " > ".join(section.path) or doc.title
        pieces: list[str] = []
        for block in split_blocks(section.body, max_chars):
            if pieces and len(pieces[-1]) + 2 + len(block) <= max_chars:
                pieces[-1] = f"{pieces[-1]}\n\n{block}"
            else:
                pieces.append(block)
        for part, piece in enumerate(pieces):
            tail = overlap_tail(pieces[part - 1], overlap) if part > 0 else ""
            chunks.append(
                Chunk(
                    chunk_id=make_chunk_id(doc.doc_id, name, part),
                    doc_id=doc.doc_id,
                    source=doc.source,
                    model=doc.model,
                    version=doc.version,
                    section=name,
                    text=f"{tail}\n\n{piece}" if tail else piece,
                    metadata=doc.metadata,
                )
            )
    return chunks
```
</details>

Check:

```bash
uv run pytest -m lab2_2 -k "chunk_markdown or long"
```

```text
3 passed, 96 deselected
```

The three tests check the section names and ids, a long section with overlap, and a long table that keeps its header in every piece.

### Step 3: Hash the content

Find `# TODO(lab2.2): Return the sha256 hex of section + text.`

<details><summary>Hint</summary>

`hashlib.sha256(f"{chunk.section}\n{chunk.text}".encode("utf-8")).hexdigest()`. The `"\n"` between the two matters: the shipped hashes were made with it.
</details>

Check:

```bash
uv run pytest -m lab2_2 -k content_hash
```

```text
1 passed, 98 deselected
```

### Step 4: Build the local embedder

In `app/services/embeddings.py`, find `# TODO(lab2.2): Build a hashed bag-of-words vector.` in `LocalEmbedder.embed`. The TODO comment lists every line you need.

<details><summary>Hint</summary>

Start with `vector = np.zeros(self.dim, dtype=np.float32)`. For each `token` in `tokenize(text)`, make an 8-byte `blake2b` digest. The first byte picks the sign (even gives +1.0, odd gives −1.0). The other seven, read as one big number with `int.from_bytes(digest[1:], "big")`, modulo `self.dim`, pick the slot. Add the sign to that slot. Return `normalize(vector)`. Don't use Python's `hash()`: it changes in every process.
</details>

Check:

```bash
uv run pytest -m lab2_2 -k "local_embedder or offline_rule"
```

```text
5 passed, 94 deselected
```

`test_query_embedder_follows_the_offline_rule` also passes now. It checks the given `QueryEmbedder`: a cached query (in any case and spacing) gets the Gemini vector and the `embedding` column, and anything else gets `local-fallback` and `embedding_local`.

### Step 5: Plan the re-index

In `app/ingest/chunking.py`, find `# TODO(lab2.2): Sort chunks into insert, update, delete.` Compare `existing_hashes` (chunk id to hash, from the database) with the fresh chunks.

<details><summary>Hint</summary>

Start with `plan = ReindexPlan()` and an empty set of fresh ids. For each chunk: add its id to the set, then `old_hash = existing_hashes.get(chunk.chunk_id)`. `None` means insert; a different hash from `content_hash(chunk)` means update; otherwise add 1 to `plan.unchanged`. After the loop, `plan.delete` is the **sorted** list of ids in `existing_hashes` that aren't in the set. It's like `Except` in LINQ.
</details>

Check:

```bash
uv run pytest -m lab2_2 -k plan_reindex
```

```text
1 passed, 98 deselected
```

### Step 6: Match the shipped embeddings

No new code. This test builds the whole corpus (manuals, your Lab 2.1 work orders, the logs) with your chunker, and compares every chunk id and content hash with `data/embeddings/chunks.jsonl`:

```bash
uv run pytest -m lab2_2 -k shipped_embeddings
```

```text
1 passed, 98 deselected
```

If it passes, all 477 of your chunks are byte for byte the shipped ones, so `make index` can reuse every shipped Gemini vector.

If it fails, the message names the first chunk that differs, and pytest shows the first line that differs, yours on the left:

```text
E   AssertionError: wo-sr-001091#work-order-sr-001091#0: your text differs from the shipped chunk (left: yours, right: shipped), so its shipped vector can't be reused. Compare your chunker/redaction with the lab steps.
...
E     At index 2 diff: 'Opened: 2026-11-03, closed: , status: open' != 'Opened: 2026-11-03, status: open'
```

To see the whole shipped chunk, search for its id: `grep 'wo-sr-001091#' ../../../data/embeddings/chunks.jsonl`.

That's not a bug in your thinking. It's a small difference from the reference text, and the chunk id tells you where to look: a `wo-` chunk points at flattening or redaction (Lab 2.1), a manual chunk points at Steps 1–3 here. SR-001091, for example, is one of the four open work orders: writing `, closed: ` with no date is enough to change its hash. Compare your code with the answer blocks, fix it, and run the test again. You can also keep going: the index still works, and those chunks are searched with local vectors only until you fix them.

Then start the database and ask `make index` for its plan, without writing anything:

```bash
make db-up
uv run python -m app.ingest.build --dry-run
```

```text
Data: /workspaces/ai-python-microservices-course/data
Loaded 4 manuals, 300 work orders, 100 device-log weeks
Redacted: 46 ADDRESS, 165 EMAIL, 157 IP, 546 NAME, 153 PHONE, 27 SECRET
Chunked into 477 chunks (max_chars=1200, overlap=150)
Plan: 477 to insert, 0 to update, 0 to delete, 0 unchanged
Dry run: nothing written.
```

Your `Data:` path may differ. Inside the Dev Container the database URL is already set for you (if not, Rebuild Container); outside it, the default `localhost` works. A real `make index` needs `upsert_chunks`, which you write first in Lab 2.3.

## Check your work

```bash
make lab N=2
```

```text
====================== 13 passed, 86 deselected in 0.41s ======================
================================= Lab progress =================================
  ✔ Lab 2.2   13/13 passing
```

Then compare the two embedders on words and meaning: see Lesson 2.4, "Try it", step 2.

## Stretch goals (if you finish early)

- Chunk the RX-300 manual with `max_chars=600` in a scratch file. How many pieces does section 4.2 get now, and does each still start with the header?
- Change `overlap` to 0 and count how many chunks get shorter. Then put it back: the shipped vectors use 150.
- Read `existing_hashes` in `app/ingest/build.py`. Why does a row made by another embedding model count as changed?

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `AssertionError: A ## heading sits under the last # heading; ...` with `('5. Troubleshooting', '5.1 PA fan alarm', '5.2 Low power')` | The path keeps growing: you append without cutting back to the level | `path = path[: level - 1] + [match[2]]` |
| The same message, with `('6. Procedures',) != ('6. Procedures', '6.1 Replace the fan')` | An empty section was kept | Save a section only if its body `.strip()` isn't empty |
| `AssertionError: Each later chunk starts with overlap_tail(previous piece, overlap) + a blank line` | No overlap, or overlap taken from the previous chunk's text | `overlap_tail(pieces[part - 1], overlap)` + `"\n\n"` + piece |
| `AssertionError: Join the path with ' > '; ...` | Another separator, or no title for text before the first heading | `" > ".join(section.path) or doc.title` |
| `UnboundLocalError: cannot access local variable 'body' where it is not associated with a value` | `body = []` inside `flush()` makes a new local variable | `body.clear()` empties the outer list instead |
| `TypeError: Strings must be encoded before hashing` | You passed a `str` to `sha256` | `.encode("utf-8")` first |
| `AssertionError: Use hashlib (blake2b), not hash(): hash() changes every run` | Something random in the vector, such as `np.random` | `hashlib.blake2b(token.encode("utf-8"), digest_size=8)` |
| All Lab 2.2 tests pass with `hash()`, but local search in the API looks random | `hash()` is the same inside one test run, but differs between `make index` and `make run` | Use `hashlib.blake2b`, then `make index EMBEDDER=local` and `make index` again |
| `AssertionError: L2-normalize with normalize()` | You returned the raw counts | `return normalize(vector)` |
| `... your text differs from the shipped chunk ...` on a `px-50-...`, `rx-...` chunk | Your chunk text differs, e.g. the overlap is joined with a space | Compare with Steps 1–2; the `At index ... diff:` line shows the first line that differs |
| `... section and lines match, but the content hash doesn't ...` | The hash input differs, e.g. no `"\n"` between section and text | The hash is of `f"{chunk.section}\n{chunk.text}"` (Step 3) |
| `... your text differs from the shipped chunk ...` on a `wo-sr-...` chunk | Flatten or redact output differs from the reference | Run Lab 2.1's `-k shipped_chunks` test; compare with the Lab 2.1 answers (often `closed:`, `Root cause:` or a regex) |
| You can't tell what the shipped chunk should be | The diff shows only the first line that differs | `grep '<chunk id>' ../../../data/embeddings/chunks.jsonl` shows the whole shipped chunk; `uv run pytest -vv ...` shows the full diff |
| `NOT DONE YET → TODO(lab2.1): ...` in `test_your_corpus_matches_the_shipped_embeddings` | Lab 2.1 isn't finished | Finish it, or paste its answers |
| `make db-up` fails with `Bind for 0.0.0.0:5432 failed: port is already allocated` | Another Postgres uses port 5432 on your laptop | Stop it (or its container), then `make db-up` again. See SETUP.md |
