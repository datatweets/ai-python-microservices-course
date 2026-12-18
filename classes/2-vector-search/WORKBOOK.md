# Day 2 workbook: Make the Manuals Searchable

> **At a glance**
>
> - **You build:** first a tiny search engine on ten notes, to see how search by meaning works. Then the knowledge index of the Field Diagnosis Assistant: old work orders from a legacy database and the SLR 5500 manuals become clean, searchable chunks in Postgres, found by meaning and by exact words.
> - **You learn:** embeddings, cosine similarity, chunks and vector search from zero; then turning tables into documents, removing personal data, a real chunker, pgvector, hybrid search, and how to measure search quality.
> - **You need:** Docker running (today uses a real Postgres), and Day 1's way of working.
> - **You work in:** `classes/2-vector-search/start`

## How this workbook works

The same as Day 1. Every part has a **Learn it** half (the idea, with a small example you can run) and a **Build it** half (numbered steps with a goal, a file, a check and hints).

| Mark | What it means |
| --- | --- |
| **Build** | You write it. Use the hints, one at a time, only when you're stuck. |
| **Type along** | The trainer writes it on the projector and you type with them. |
| **Paste** | The trainer shares the code. You paste it, run the check, and read it together. |
| **Try it** | Run something and look at the result. |
| **If you finish early** | Optional. Skip it if you're short of time. |

When a step's time box runs out, the trainer shares the answer so everyone moves on together. The step numbers match the `TODO(lab2.x)` markers in the code. Lab 2.0 is this morning's tiny search engine.

## The day

| Part | Time | What you do |
| --- | --- | --- |
| 0. Get ready | 15 min | Today's problem, the setup check |
| 1. Search by meaning, from scratch | 50 min | Words, vectors, cosine similarity, chunks, and a first search in Postgres, on ten notes |
| *Break* | 10 min | |
| 2. From an old database to clean documents | 70 min | Read in batches, flatten, remove personal data |
| *Break* | 10 min | |
| 3. Chunks and embeddings | 70 min | Cut documents at their headings, embed them, plan a re-index |
| *Lunch* | 60 min | |
| 4. Search by meaning in Postgres | 75 min | Store 471 chunks, search by meaning and by words, an API |
| *Break* | 15 min | |
| 5. Is the search any good? | 50 min | Score the search with numbers, test it against a real database |
| 6. Show it works | 30 min | Your demo, and what comes tomorrow |
| *Bonus* | if you finish early | The same index in Pinecone |

---

## Part 0: Get ready (15 min)

### Today's problem

A technician types: **"The Reference light goes off after every storm."** What should they do?

The answer exists. Other technicians fixed exactly this after thunderstorms, and wrote it down in old work orders: a GPS surge arrestor on the site reference had failed. But those work orders live in a legacy database with six tables, and the main table alone has 27 columns. The manual has an answer too, but it calls the problem `REF_LOSS`, "loss of the external 10 MHz reference", not "Reference light".

So `WHERE notes LIKE '%LED%'` finds neither. The words differ; the meaning is the same. Today you build a search that works **by meaning**. First a tiny one, on ten notes, so you can see every moving part. Then the real one:

```text
legacy DB ──flatten──redact──┐
manuals ─────────────────────┼─chunk─embed─▶ Postgres + pgvector ─▶ POST /api/v1/knowledge/search
device logs ──────redact─────┘          (471 chunks)               by meaning, and by meaning + words
```

### Step 0.1 · Check your setup · Try it · 8 min

From the repo root, check what today needs:

```bash
bash scripts/check-setup.sh 2      # last line: All good. You're ready for Day 2.
```

Then, in today's folder:

```bash
cd classes/2-vector-search/start
make setup      # installs the packages
make db-up      # starts Postgres with pgvector, next to your Dev Container (pgvector:5432)
make check      # every test, and your progress
```

`make db-up` ends with `Healthy`. Then `make check` shows Day 1 already finished and Day 2 to do:

```text
============== 50 failed, 52 passed, 5 skipped, 4 errors in 3.16s ==============
  ✔ Lab 1.3   15/15 passing
  ...
  ✘ Lab 2.0   1/12 passing   (11 to go)
  ✘ Lab 2.1   0/17 passing   (17 to go)
  ✘ Lab 2.2   1/13 passing   (12 to go)
  ✘ Lab 2.3   4/13 passing   (9 to go)
  ✘ Lab 2.4   1/6 passing   (5 to go)
```

The 4 errors are tests that need your Lab 2.3 code to set up their data. They turn green later.

**Stuck?**

| You see | Do this |
| --- | --- |
| `Cannot connect to the Docker daemon` | Start Docker Desktop, then `make db-up` again |
| `Can't reach the knowledge database` | Run `make db-up` first. Still there? `echo $FIELDASSIST_DATABASE_URL` should print `...@pgvector:5432/knowledge`; if it's empty, F1 → **Dev Containers: Rebuild Container** |
| Lab 2.0, 2.3 and 2.4 lines say `[N skipped: start Docker]` | Docker isn't reachable from your terminal. Ask the trainer. |

### Step 0.2 · It costs nothing today · Read · 2 min

Turning text into vectors (embeddings) normally means calling a paid model. Today it's free:

- The course ships the real Gemini vectors for all 471 chunks, in `data/embeddings/`.
- It also ships vectors for 60 common questions. Any other question is embedded on your laptop by a small local embedder you write in Part 3, and the API says so: `"embeddingMode": "local-fallback"`.
- No API key, no bill, and no model writing answers today. Today is about finding the right **evidence**.

---

## Part 1: Search by meaning, from scratch (50 min)

**By the end of this part you can:** say what an embedding is, compare two with cosine similarity, build a small search by meaning, cut a text into chunks, and run the same search in Postgres.

No app yet. You work on **ten notes**: seven pieces of the SLR 5500 manuals and three old work orders. They're real pieces of today's index, with their real Gemini vectors.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 2.0.1 | Search by words | Build | 6 |
| 2.0.2 | Compare two arrows | Build | 6 |
| 2.0.3 | Search by meaning | Build | 7 |
| 2.0.4 | Cut a text into chunks | Build | 7 |
| 2.0.5 | Vectors in Postgres | Type along | 8 |
| 2.0.6 | The same search, in SQL | Build | 9 |
| | Learn it, questions and catching up | | 7 |
<!-- /steps -->

### Learn it: words, meaning and arrows

**Searching by words** is easy: count the words a question shares with each note. It fails when people use different words for the same thing. A technician says "overheating"; the manual says "ambient temperature does not exceed +60 °C". No word in common, same subject.

**An embedding** turns a text into a list of numbers, so that texts with similar meaning get similar numbers. A model computes it. Imagine a tiny model with only three numbers: how much is this text about *fans*, about *the reference signal*, about *power*?

| Text | fans | reference | power |
| --- | --- | --- | --- |
| "fan alarm" | 0.9 | 0.1 | 0.1 |
| "fan not spinning" | 1.0 | 0.0 | 0.2 |
| "Reference light off" | 0.0 | 1.0 | 0.1 |

The first two rows look alike, though the texts share only one word. The third points somewhere else. A list of numbers like this is a **vector**: think of it as an arrow. Similar meaning, similar direction.

Our real model, `gemini-embedding-001`, gives **768** numbers instead of 3, and nobody named them. The model learned them from huge amounts of text. The idea is the same.

**The recipe** for search by meaning, for ten notes or ten million:

```text
once:            every note  ─▶ model ─▶ vector ─▶ keep it
every question:  question    ─▶ model ─▶ vector ─▶ compare with all the kept vectors ─▶ nearest first
```

Embed the notes **once**, then search many times. And always use the **same model** for notes and questions: vectors from two models can't be compared.

Look at the notes. Run `uv run python` in the `start` folder, and type:

```python
from basics.notes import load_notes, question_vector, words

notes = load_notes()
for note in notes:
    print(note.source, "|", note.title)

notes[0].vector.shape                  # (768,)
words("What is the REF_LOSS alarm?")   # the set {'ref', 'loss', 'alarm'}: little words are left out
```

### Build it: Lab 2.0, a tiny search engine

Files: `basics/search.py` and `basics/pg.py`. `basics/notes.py` is given. Your progress: `make lab N=0`.

### Step 2.0.1 · Search by words · Build · 6 min

**Goal:** give each note one point for every word it shares with the question. Return the best `k` as `(score, note)` pairs, best first. Leave out notes with no shared word.

**Where:** `keyword_search` in `basics/search.py`.

**Start from this:**

```python
asked = words(question)
scored = []
for note in notes:
    score = ...                        # how many words are in both sets?
    ...                                # keep (score, note) if there's at least one
...                                    # sort, highest score first
return scored[:k]
```

**Check:** `uv run pytest -m lab2_0 -k keyword` → `2 passed`

**Try it** in a new Python shell:

```python
from basics.notes import load_notes
from basics.search import keyword_search

for question in ["what is PMTE4023", "repeater overheating"]:
    print(question)
    for score, note in keyword_search(question, load_notes()):
        print("  ", score, note.title)
```

```text
what is PMTE4023
   1 1.9 Model chart
repeater overheating
   1 1.9 Model chart
   1 3.2 Grounding
   1 7.2.9 Frequency reference
```

The part number works: exact words are what this search is good at. The second question fails. Every note that says "repeater" gets one point, and "overheating" isn't in any of them. The note we want, about cabinets and temperature, isn't even in the list. (It's inside section `12.1.4.3 Ground connection`.)

**Hints**

1. `words(...)` gives a set. `a & b` is the set of words in both, and `len(...)` counts them.
2. `scored.append((score, note))` adds a pair. Note the double brackets.
3. `scored.sort(key=lambda pair: pair[0], reverse=True)` sorts by the score only. Without the `key`, Python compares two notes when the scores are equal, and fails.

### Step 2.0.2 · Compare two arrows · Build · 6 min

**Goal:** **cosine similarity**, one number that says how much two vectors point the same way.

| Value | Means |
| --- | --- |
| 1 | the same direction |
| 0 | at right angles: unrelated |
| -1 | opposite directions |

You get it in two moves. Multiply the vectors number by number and add up: that's the **dot product**. Then divide by both lengths, so that only the direction counts. By hand, for `a = [0.6, 0.8]` and `b = [0.8, 0.6]`:

```text
dot product:  0.6 × 0.8 + 0.8 × 0.6 = 0.96
lengths:      √(0.6² + 0.8²) = 1          and the same for b
cosine:       0.96 / (1 × 1) = 0.96       nearly the same direction
```

**Where:** `cosine` in `basics/search.py`.

**Check:** `uv run pytest -m lab2_0 -k cosine` → `4 passed`

**Hints**

1. In numpy, `a @ b` is the dot product.
2. `np.linalg.norm(a)` is the length of `a`.
3. Divide by the two lengths multiplied together. Mind the brackets: `x / (y * z)`. Wrap the result in `float(...)`.

The vectors we ship all have length 1 (they're **normalized**). For those, cosine similarity is just `a @ b`. You'll see that shortcut in the real app.

### Step 2.0.3 · Search by meaning · Build · 7 min

**Goal:** score every note by the cosine similarity between its vector and the question's. Return the best `k` as `(score, note)` pairs.

**Where:** `semantic_search` in `basics/search.py`. It's your `keyword_search` with another score.

**Start from this:**

```python
scored = [...]                         # (cosine of the two vectors, note), for every note
...                                    # sort, highest first
return ...
```

**Check:** `uv run pytest -m lab2_0 -k semantic` → `1 passed`

**Try it** in a new Python shell, with the same two questions. Before you run it, guess which one gets better and which one gets worse:

```python
from basics.notes import load_notes, question_vector
from basics.search import semantic_search

for question in ["repeater overheating", "what is PMTE4023"]:
    print(question)
    for score, note in semantic_search(question_vector(question), load_notes()):
        print(f"   {score:.2f} {note.title}")
```

```text
repeater overheating
   0.71 12.1.4.3 Ground connection
   0.66 11.2 Routine maintenance
   0.65 Work order SR-001143
what is PMTE4023
   0.58 Work order SR-001143
   0.58 1.9 Model chart
   0.58 7.2.9 Frequency reference
```

- **"repeater overheating" now finds the cabinet note first.** No shared word but "repeater". That's meaning.
- **"what is PMTE4023" got worse.** Three notes score 0.58: the model can't tell them apart, because a part number carries almost no meaning. Words win here. In Part 4 you combine both searches.
- **There's always a best answer, even when nothing fits.** 0.58 looks like more than half, but with this model unrelated texts score about 0.5 to 0.6. Compare scores with each other. Never read one as a percentage.

`question_vector` only knows the 60 questions that ship with the course. Any other question gives a `KeyError` that lists some you can use.

**Hints**

1. `cosine(question_vec, note.vector)` is the score of one note.
2. A list comprehension does the loop in one line: `[(..., note) for note in notes]`.
3. The sort and the `[:k]` are the same as in Step 2.0.1.

### Step 2.0.4 · Cut a text into chunks · Build · 7 min

One vector for a whole manual is an average of everything in it, so it matches nothing well. So we embed small pieces, called **chunks**. The simplest way to cut: slide a window along the text. Let each piece start with the end of the one before, the **overlap**, so a sentence on the border isn't lost.

```text
text          a b c d e f g h i j          size 4, overlap 1
chunk 1       a b c d
chunk 2             d e f g                starts 3 further on: size - overlap
chunk 3                   g h i j          reaches the end: stop
```

**Goal:** return the list of chunks. An empty text gives an empty list.

**Where:** `chunk_text` in `basics/search.py`.

**Start from this:**

```python
chunks = []
start = 0
while start < len(text):
    ...                                # add one piece
    if ...:                            # did it reach the end of the text?
        break
    start += ...
return chunks
```

**Check:** `uv run pytest -m lab2_0 -k chunk_text` → `3 passed`

**Try it.** The model chart note has 1,098 characters. With size 400 and overlap 100, how many chunks do you expect?

```python
from basics.notes import load_notes
from basics.search import chunk_text

chunks = chunk_text(load_notes()[0].text, size=400, overlap=100)
print([len(chunk) for chunk in chunks])
print(repr(chunks[1][:60]))
```

```text
[400, 400, 400, 198]
'_S | Front Panel Board Structure Kit/ FRU |\n| MN001442A01 | '
```

Four. And look at how the second one starts: in the middle of a part number, in the middle of a table. This cutter can't see headings or tables. In Part 3 you build one that can.

**Hints**

1. `text[start : start + size]` is one piece. A slice that runs past the end just stops there.
2. The piece reached the end when `start + size >= len(text)`.
3. Move on by `size - overlap`.

### Step 2.0.5 · Vectors in Postgres · Type along · 8 min

Your search compares the question with every note, in Python, in memory. With millions of notes you want a database to keep the vectors and do the comparing. **pgvector** teaches Postgres two things: a `vector` column type, and `<=>`, the **cosine distance** between two vectors.

Open a SQL prompt with `make db-psql`, and type along. These are the three-number vectors from the start of this part:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TEMP TABLE toy (note text, kind text, embedding vector(3));
INSERT INTO toy VALUES
  ('fan alarm',           'fan',       '[0.9, 0.1, 0.1]'),
  ('fan not spinning',    'fan',       '[1.0, 0.0, 0.2]'),
  ('Reference light off', 'reference', '[0.0, 1.0, 0.1]'),
  ('low output power',    'power',     '[0.1, 0.1, 1.0]');
```

Now a question about fans, as the vector `[0.8, 0.0, 0.1]`. The nearest notes first:

```sql
SELECT note, round((embedding <=> '[0.8, 0.0, 0.1]')::numeric, 2) AS distance
FROM toy ORDER BY embedding <=> '[0.8, 0.0, 0.1]' LIMIT 3;
```

```text
       note       | distance
------------------+----------
 fan not spinning |     0.00
 fan alarm        |     0.01
 low output power |     0.78
```

**Distance is the opposite of similarity:** small means close. The two are easy to turn into each other: `similarity = 1 - distance`. So we sort by distance, smallest first, and show the similarity. A filter is a plain `WHERE`:

```sql
SELECT note, round((1 - (embedding <=> '[0.8, 0.0, 0.1]'))::numeric, 2) AS similarity
FROM toy WHERE kind <> 'fan' ORDER BY embedding <=> '[0.8, 0.0, 0.1]' LIMIT 3;
```

```text
        note         | similarity
---------------------+------------
 low output power    |       0.22
 Reference light off |       0.01
```

The filter runs first, then the ranking. So this question about fans still gets an answer, just a bad one. Leave with `\q`; the temporary table goes away by itself.

### Step 2.0.6 · The same search, in SQL · Build · 9 min

**Goal:** the `k` nearest notes from the table `basics_notes`, as `(title, similarity)` pairs. If `source` is given, only notes from that source.

**Where:** `nearest` in `basics/pg.py`. The table and `save_notes` are given.

**Start from this:**

```python
where = "WHERE source = %(source)s" if source else ""
rows = conn.execute(
    f"""
    SELECT title, ... AS score
    FROM basics_notes
    {where}
    ORDER BY ...
    LIMIT %(k)s
    """,
    {"question": question_vec, "source": source, "k": k},
).fetchall()
return [(title, float(score)) for title, score in rows]
```

`%(question)s` is a **parameter**: the value travels separately from the SQL text. Never paste a value into the SQL yourself; that's how SQL injection happens. The `{where}` is safe, because it's one of two texts *we* wrote.

**Check:** `uv run pytest -m lab2_0 -k nearest` → `2 passed` (Docker must be running: the test starts its own small Postgres)

**Try it** on your own database:

```bash
uv run python -m basics.pg "repeater overheating"
```

```text
0.71  12.1.4.3 Ground connection
0.66  11.2 Routine maintenance
0.65  Work order SR-001143
```

The same notes and the same scores as in Step 2.0.3. Only the place where the work happens changed.

**Hints**

1. The distance is `embedding <=> %(question)s`.
2. Sort by the distance. Select `1 - (embedding <=> %(question)s)` as the score.
3. No `DESC`: the smallest distance is the best match.

**Done?** `make lab N=0` → `✔ Lab 2.0   12/12 passing`

You've now built the whole idea of today: embed, store, compare, sort. The rest of the day does it properly: clean data, better chunks, 471 of them, both searches combined, and a score that says how good it is.

### If you finish early

- Try `semantic_search` with `"how many repeaters in one cabinet"` and `"receiver sensitivity"`. How far is the first score above the second?
- Call `chunk_text` on the same note with `size=1200, overlap=20`. Then with `size=100, overlap=20`. What does a piece of 100 characters still tell you?

### Further reading (datatweets.com)

- [What embeddings are](https://datatweets.com/courses/generative-ai/embeddings-and-semantic-search/lesson-1-what-embeddings-are/)
- [Measuring similarity and distance](https://datatweets.com/courses/generative-ai/embeddings-and-semantic-search/lesson-3-measuring-similarity-and-distance/)
- [Guided project: semantic search](https://datatweets.com/courses/generative-ai/embeddings-and-semantic-search/lesson-4-guided-project-semantic-search/) (the same steps on customer questions)
- [Why vector databases](https://datatweets.com/courses/generative-ai/vector-databases/lesson-1-why-vector-databases/)
- [Metadata and filtering](https://datatweets.com/courses/generative-ai/vector-databases/lesson-3-metadata-and-filtering/) (with Chroma, another vector database)

---

## Part 2: From an old database to clean documents (70 min)

**By the end of this part you can:** read a large table in batches, turn one old record into one short text, and remove personal data before it goes anywhere.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 2.1.1 | Read work orders in batches | Build | 8 |
| 2.1.2 | Flatten one work order | Paste | 6 |
| 2.1.3 | The redaction rules | Paste | 6 |
| 2.1.4 | Apply the rules, then the names | Build | 8 |
| 2.1.5 | No secrets reach the index | Try it | 4 |
| | Learn it, questions and catching up | | 38 |
<!-- /steps -->

### Learn it: tables in, documents out

Your ten notes were clean and ready. Real knowledge isn't: this part gets it out of an old database, safely.

**The legacy database.** Open `../../../data/legacy/schema.sql`. Six tables: work orders, notes, parts, equipment, sites and technicians. 300 work orders, each with 27 columns: billing codes, customer contacts, street addresses, ETL batch ids. The knowledge we want, the symptom, the root cause, the fix, is spread across four tables.

**Flattening** joins one work order with its notes and parts into **one short text document** that a person, or a model, can read top to bottom:

```text
# Work order SR-001037
Equipment: SLR5500 serial 254ZNA3397, firmware R02.07.00
Site: SITE-0026
Opened: 2025-06-10, closed: 2025-06-12, status: closed
Symptom: REF_LOSS: Lost the external 10 MHz reference after lightning nearby, Reference LED off
Root cause: GPS surge arrestor on the site reference receiver failed after lightning
Resolution: Surge arrestor open circuit; fitted new NW-SA-GPS, antenna current 38 mA, REF_LOSS cleared
Parts used: NW-SA-GPS GPS surge arrestor (site reference) x1

Notes:
- 2025-06-10: Arrived on site. SNMP community: [SECRET] was still the default, changed it during the visit. - [NAME]
- 2025-06-10: Customer informed. No further action needed.
```

Plus a little **metadata**, the fields we filter and cite by: `source_id`, `created_at`, `model`, `site_id`, `symptom_code`, `status`.

**Only read what you need.** The query reads a fixed list of columns (an **allowlist**). Billing codes and addresses never leave the database. Embedding "everything, just in case" adds noise to every vector and copies personal data into the index, where it's hard to find and delete. That mistake is called **schema bloat**.

**Read in batches, by key.** Real databases have millions of rows. `LIMIT 100 OFFSET 1000000` makes the database walk past a million rows every time, so each page is slower than the last. **Keyset pagination** remembers the last id and asks for the next ones:

```sql
SELECT ... FROM work_orders WHERE work_order_id > ? ORDER BY work_order_id LIMIT 100
```

The primary key jumps straight there, so page 10,000 costs the same as page 1.

**Generators.** A function with `yield` hands back one item at a time, and pauses in between. Only one batch is in memory at once:

```python
def count_up(limit):
    n = 0
    while n < limit:
        yield n          # hand over one value, then pause here
        n += 1

numbers = count_up(3)    # nothing has run yet
list(numbers)            # [0, 1, 2]
list(numbers)            # []: a generator can be used only once
```

**Redaction.** Technicians type phone numbers, emails and even passwords into notes. A vector index is a copy of your text that's hard to audit, and tomorrow a model reads it. So we **redact** first: replace sensitive text with a placeholder like `[EMAIL]`. Two defences, in this order:

1. The allowlist: columns we never read can't leak.
2. A **denylist** of patterns for the free text that's left: secrets, emails, IP addresses, phone numbers, street addresses, and finally the names we know from the technicians table.

Python's `re` module does the matching. `subn` replaces and counts in one step:

```python
import re
PASSWORD = re.compile(r"(?i)\b(?P<key>password|pwd)\s*[:=]\s*\S+")
note = "Password: Nw!site2024 - ask dana.whitfield@northwind-fs.example"
PASSWORD.subn(r"\g<key>: [SECRET]", note)
# ('Password: [SECRET] - ask dana.whitfield@northwind-fs.example', 1)
```

`(?i)` ignores case, `(?P<key>...)` names a group, and `\g<key>` puts the original label back. Always write patterns as raw strings, `r"..."`, so `\b` stays a word boundary.

**Order matters.** Each rule only sees what the rules before it left behind. Take `ops@10.20.30.40`, an email address whose domain is an IP. The email rule runs first and replaces all of it with `[EMAIL]`. If the IP rule ran first, you'd get `ops@[IP]`: the email rule would no longer see an email, and the name `ops` would leak. Secrets go first so that each one is removed whole and counted once, as a secret, even when it contains an email, a phone number or an IP. And an IP has exactly four numbers: firmware `R02.07.00` has three, so it must survive.

### Build it: Lab 2.1, flatten and sanitize

Files: `app/ingest/flatten.py`, `app/ingest/redact.py`. Your progress: `make lab N=1`.

### Step 2.1.1 · Read work orders in batches · Build · 8 min

**Goal:** yield the work orders 100 at a time, using the last id you saw.

**Where:** `iter_work_orders` in `app/ingest/flatten.py`.

**Start from this:**

```python
last_id = 0
while True:
    rows = conn.execute(..., (last_id, batch_size)).fetchall()
    if ...:              # nothing left
        return
    yield rows
    last_id = ...        # the id of the last row in this batch
```

**Check:** `uv run pytest -m lab2_1 -k iter_work_orders` → `3 passed`

**Hints**

1. The query is `WORK_ORDER_SELECT` plus `"WHERE wo.work_order_id > ? ORDER BY wo.work_order_id LIMIT ?"`.
2. No rows? `return` ends the generator.
3. After the `yield`: `last_id = rows[-1]["work_order_id"]`. Forget it, and the same batch comes back forever.

### Step 2.1.2 · Flatten one work order · Paste · 6 min

The text must match the docstring character for character, because the shipped vectors were made from exactly that text. Typing it teaches little, so the trainer shares the code. Paste it into `flatten_work_order`, run the check, and read it together.

**Check:** `uv run pytest -m lab2_1 -k test_flatten` → `5 passed`

### Step 2.1.3 · The redaction rules · Paste · 6 min

A list of `(tag, regex, replacement)` rules for secrets, emails, IPs, phone numbers and addresses. The trainer shares the code for `redaction_patterns` in `app/ingest/redact.py`. Paste it. The check comes with the next step.

### Step 2.1.4 · Apply the rules, then the names · Build · 8 min

**Goal:** run every rule over the text, count what each one replaced, then replace the known names with `[NAME]`.

**Where:** `redact` in `app/ingest/redact.py`.

**Start from this:**

```python
counts: dict[str, int] = {}
for tag, pattern, replacement in redaction_patterns():
    text, found = ...                   # replace, and count
    ...                                 # add to counts[tag] if found
names = ...                             # the known names, longest first
if names:
    ...                                 # one regex for all names, \b on both sides, ignore case
return RedactionResult(text=text, counts=counts)
```

**Check:** `uv run pytest -m lab2_1 -k "test_redact or no_leaks"` → `8 passed`

**Hints**

1. `text, found = pattern.subn(replacement, text)`. Only add `found` to the counts when it's more than zero.
2. Sort the names longest first, so "Ana Lopez" is replaced before "Ana". `re.escape(name)` makes a dot in a name a plain dot.
3. Join them: `re.compile(r"\b(?:" + "|".join(escaped) + r")\b", re.IGNORECASE)`, then `subn` with `"[NAME]"`.

### Step 2.1.5 · No secrets reach the index · Try it · 4 min

```bash
uv run pytest -m lab2_1 -k shipped_chunks     # 1 passed
make lab N=1                                  # ✔ Lab 2.1   17/17 passing
```

That test scans every chunk that will go into the index for anything a rule would still catch.

### Further reading (datatweets.com)

- [Generators and memory-efficient processing](https://datatweets.com/courses/python/python-advanced/lesson-8-generators-and-memory-efficient-processing/)
- [Python regex for data analysis](https://datatweets.com/tutorials/python-regex-for-data-analysis/)
- [Introduction to joins](https://datatweets.com/courses/sql/combining-tables-with-joins/lesson-1-introduction-to-joins/)

---

## Part 3: Chunks and embeddings (70 min)

**By the end of this part you can:** cut a manual at its headings, embed the pieces, and update only what changed.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 2.2.1 | Split at the headings | Type along | 12 |
| 2.2.2 | Pack each section into chunks | Paste | 6 |
| 2.2.3 | Hash the content | Build | 4 |
| 2.2.4 | A local embedder | Build | 8 |
| 2.2.5 | Plan the re-index | Build | 10 |
| 2.2.6 | Match the shipped embeddings | Try it | 5 |
| | Learn it, questions and catching up | | 25 |
<!-- /steps -->

### Learn it: chunks that respect the document

In Step 2.0.4 you slid a window along the text, and one piece began in the middle of a table. For a manual that's a real problem. A technician asks: *"Can I take 13.6 V from the Aux connector to power a small controller?"* The answer is one row, pin 20, of a 25-row table in section 7.2.8 of the service manual. Cut off from its column names and its section title, that row means nothing.

So a good chunk holds one idea **and** knows where it came from. It's the unit we embed, search and cite.

We cut in two passes:

1. **By structure.** Split at the Markdown headings. Each section keeps its **heading path**, like `11. Maintenance > 11.9 Torque charts`. That path is the citation.
2. **By size.** A section longer than 1,200 characters is split at blank lines into pieces. Each new piece starts with the last ~150 characters of the one before: the overlap you know from Step 2.0.4.

| | Small chunks | Large chunks |
| --- | --- | --- |
| Precision | each one is about one thing | topics get mixed |
| Context | a step can lose its warning | the whole procedure stays together |
| Cost | more vectors to store and search | fewer |

Tables are special: they're split between rows, and every piece repeats the header row. Try the helpers (they're given) in a Python shell, `uv run python`:

```python
from app.ingest.chunking import make_chunk_id, overlap_tail, split_table
table = "| Pin | Assignment |\n|---|---|\n| 7 | Rx Audio 1 |\n| 9 | Ground |\n| 20 | Fused B+ |"
for piece in split_table(table, max_chars=60):
    print(piece, end="\n---\n")

print(repr(overlap_tail("Push the fan module in until both tabs snap, then connect its fan cable.", 40)))
print(make_chunk_id("slr5500-bsim-aa", "1. SLR 5000 Series Repeater > 1.9 Model chart", 0))
```

```text
| Pin | Assignment |
|---|---|
| 7 | Rx Audio 1 |
---
...
'tabs snap, then connect its fan cable.'
slr5500-bsim-aa#1-slr-5000-series-repeater-1-9-model-chart#0
```

Every table piece starts with its header. The overlap starts at a whole word. And the chunk id, `<document>#<section>#<part>`, is the same every time, so a re-index can update a chunk in place.

### Learn it: where our vectors come from

You know what an embedding is, and how to compare two. The real app adds one question: which model makes the vectors, and what does it cost?

`PrecomputedEmbedder` is the app's version of `question_vector`: it looks up the shipped Gemini vectors.

```python
from pathlib import Path
from app.services.embeddings import PrecomputedEmbedder

shipped = PrecomputedEmbedder(Path("../../../data/embeddings"))
ref = shipped.cached_query("Reference LED off")
for other in ["REF_LOSS", "external 10 MHz reference", "fan alarm"]:
    print(f"{other!r:30} {float(ref @ shipped.cached_query(other)):.2f}")

print(shipped.cached_query("why is my radio beeping"))
```

```text
'REF_LOSS'                     0.70
'external 10 MHz reference'    0.65
'fan alarm'                    0.54
None
```

- The vectors have length 1, so `ref @ other` is already the cosine similarity.
- `REF_LOSS` shares no word with "Reference LED off", and still scores 0.70. "fan alarm" is unrelated, and scores 0.54. The same pattern as this morning.
- A question that isn't in the shipped cache gives `None`. The app then uses the local embedder.

**Our three embedders:**

| Embedder | What it does | Cost |
| --- | --- | --- |
| `GeminiEmbedder` | live calls to `gemini-embedding-001`, 768 numbers | money, rate limits |
| `PrecomputedEmbedder` | the shipped Gemini vectors | free |
| `LocalEmbedder` (you write it) | a hashed bag of words: matches words, not meaning | free, offline |

**Re-index only what changed.** Each chunk gets a **content hash** (SHA-256 of its section and text). Same text, same hash. When `make index` runs again, it compares hashes: a new chunk is inserted, a changed one updated, an unchanged one left alone (no embedding call at all), and one that disappeared is deleted. With live Gemini, that's the difference between a few calls and a bill.

**The exact-match rule.** The shipped vectors are found by hash, so your chunks must match the reference byte for byte. A test tells you early. A mismatch isn't a bug in your logic, just a difference: that chunk then uses local vectors only.

### Build it: Lab 2.2, chunk and embed

Files: `app/ingest/chunking.py`, `app/services/embeddings.py`. Your progress: `make lab N=2`.

### Step 2.2.1 · Split at the headings · Type along · 12 min

**Goal:** walk the lines of a Markdown text, track the heading path, and collect each section's body.

**Where:** `split_sections` in `app/ingest/chunking.py`. We write it together.

**The shape:**

```python
sections, path, body = [], [], []

def flush():                       # save the body as a section, if it isn't empty
    ...

for line in markdown.splitlines():
    match = HEADING_RE.match(line)
    if match:                      # a heading: save what we have, then update the path
        flush()
        level = len(match[1])
        path = path[: level - 1] + [match[2]]
    else:
        body.append(line)
flush()                            # the last section
return sections
```

`path[: level - 1] + [title]` keeps the headings above this level, then adds this one.

**Check:** `uv run pytest -m lab2_2 -k split_sections` → `1 passed`

### Step 2.2.2 · Pack each section into chunks · Paste · 6 min

Long sections are cut into pieces of at most `max_chars`, and each new piece starts with the overlap. The trainer shares the code for `chunk_markdown`. Paste it and run the check.

**Check:** `uv run pytest -m lab2_2 -k "chunk_markdown or long"` → `3 passed`

### Step 2.2.3 · Hash the content · Build · 4 min

**Goal:** the SHA-256 hex of the section, a newline, and the text.

**Where:** `content_hash` in `app/ingest/chunking.py`.

**Check:** `uv run pytest -m lab2_2 -k content_hash` → `1 passed`

**Hints**

1. `hashlib.sha256(...)` wants bytes: build the string, then `.encode("utf-8")`.
2. The string is `f"{chunk.section}\n{chunk.text}"`. Return `.hexdigest()`.

### Step 2.2.4 · A local embedder · Build · 8 min

**Goal:** every word adds +1 or -1 at one of 768 positions; return the normalized vector.

**Where:** `LocalEmbedder.embed` in `app/services/embeddings.py`.

**Start from this:**

```python
vector = np.zeros(self.dim, dtype=np.float32)
for token in tokenize(text):
    digest = ...          # 8 bytes from blake2b
    index = ...           # which of the 768 slots
    sign = ...            # +1.0 or -1.0
    vector[index] += sign
return normalize(vector)
```

**Check:** `uv run pytest -m lab2_2 -k "local_embedder or offline_rule"` → `5 passed`

**Hints**

1. `hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()` gives 8 bytes.
2. The slot is `int.from_bytes(digest[1:], "big") % self.dim`. The sign is `1.0` if `digest[0] % 2 == 0`, else `-1.0`.
3. Don't use Python's `hash()`: it changes every time Python starts, so two processes would disagree.

### Step 2.2.5 · Plan the re-index · Build · 10 min

**Goal:** given the hashes already in the database and the fresh chunks, decide what to insert, update and delete, and count what's unchanged.

**Where:** `plan_reindex` in `app/ingest/chunking.py`.

**Start from this:**

```python
plan = ReindexPlan()
fresh_ids = set()
for chunk in chunks:
    fresh_ids.add(chunk.chunk_id)
    old_hash = existing_hashes.get(chunk.chunk_id)
    ...                    # insert, update, or unchanged
plan.delete = ...          # ids in the database that no fresh chunk has, sorted
return plan
```

**Check:** `uv run pytest -m lab2_2 -k plan_reindex` → `1 passed`

**Hints**

1. `old_hash is None` means a new chunk: `plan.insert.append(chunk)`.
2. Different from `content_hash(chunk)`? `plan.update.append(chunk)`. Otherwise `plan.unchanged += 1`.
3. `sorted(chunk_id for chunk_id in existing_hashes if chunk_id not in fresh_ids)`.

### Step 2.2.6 · Match the shipped embeddings · Try it · 5 min

```bash
uv run pytest -m lab2_2 -k shipped_embeddings   # 1 passed: your chunks match the real Gemini vectors
make lab N=2                                    # ✔ Lab 2.2   13/13 passing
uv run python -m app.ingest.build --dry-run     # the plan, without writing anything
```

The dry run reads everything, chunks it, and prints the plan:

```text
Loaded 3 manuals, 300 work orders, 100 device-log weeks
Redacted: 48 ADDRESS, 150 EMAIL, 142 IP, 517 NAME, 139 PHONE, 22 SECRET
Chunked into 471 chunks (max_chars=1200, overlap=150)
Plan: 471 to insert, 0 to update, 0 to delete, 0 unchanged
Dry run: nothing written.
```

### Further reading (datatweets.com)

- [What embeddings are](https://datatweets.com/courses/generative-ai/embeddings-and-semantic-search/lesson-1-what-embeddings-are/)
- [Generating embeddings](https://datatweets.com/courses/generative-ai/embeddings-and-semantic-search/lesson-2-generating-embeddings/)
- [Measuring similarity and distance](https://datatweets.com/courses/generative-ai/embeddings-and-semantic-search/lesson-3-measuring-similarity-and-distance/)
- [Chunking documents](https://datatweets.com/courses/generative-ai/retrieval-augmented-generation/lesson-3-chunking-documents/)
- [Choosing a RAG chunk size](https://datatweets.com/tutorials/choose-rag-chunk-size-python/)

---

## Part 4: Search by meaning in Postgres (75 min)

**By the end of this part you can:** keep 471 chunks and their vectors in Postgres, search them by meaning and by words, merge the two, and serve it as an API.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 2.3.1 | Upsert the chunks | Paste | 6 |
| 2.3.2 | Build the index | Try it | 4 |
| 2.3.3 | Search by meaning | Type along | 10 |
| 2.3.4 | The search endpoint | Build | 10 |
| 2.3.5 | Merge two rankings with RRF | Build | 8 |
| 2.3.6 | Hybrid search | Build | 4 |
| 2.3.7 | Search your index | Try it | 10 |
| | Learn it, questions and catching up | | 23 |
<!-- /steps -->

### Learn it: from ten notes to a real index

In Steps 2.0.5 and 2.0.6 you stored vectors in Postgres and sorted by `<=>`. The real index uses the same two ideas. This part adds what ten notes didn't need: a fuller table, an index for speed, and a second search that fixes the PMTE4023 problem.

A database that stores vectors next to their text and finds the nearest ones fast is called a **vector database**. With pgvector, the Postgres you already know how to run, back up and secure becomes one.

Our table, `knowledge_chunks` (given in `app/db/schema.sql`), has one row per chunk:

| Columns | What they hold |
| --- | --- |
| `chunk_id`, `doc_id`, `source`, `model`, `version`, `section`, `text` | the chunk and how to cite it |
| `content_hash`, `metadata` | provenance |
| `embedding vector(768)` | the Gemini vector |
| `embedding_local vector(768)` | the local embedder's vector, for offline questions |
| `tsv` | the words, for full-text search (Postgres fills it in) |

You can only compare vectors made by the same model, which is why there are two vector columns.

**Exact or approximate.** Without an index, Postgres compares the question with every row: always right, slower as the table grows. An **HNSW** index links each vector to a few neighbours and walks the graph towards the question: much faster, and almost always right. At 471 rows Postgres usually reads them all anyway; HNSW pays off at tens of thousands.

**Meaning has a blind spot: exact codes.** You saw it in Step 2.0.3: for "what is PMTE4023", three notes scored the same. Searching by words found it at once. Postgres has that search built in too: **full-text search**.

**Hybrid search** runs both and merges the two ranked lists with **Reciprocal Rank Fusion (RRF)**: each chunk scores `1 / (60 + rank)` in every list it's in, and the scores are added. It uses ranks, not scores, because the two searches score on different scales. Here are the real top 3 for "what is PMTE4023", in the manuals:

```python
semantic = ["aux-pinout#3", "aux-pinout#2", "model-chart"]   # by meaning
full_text = ["model-chart"]                                   # by words

scores = {}
for ranked in (semantic, full_text):
    for rank, chunk_id in enumerate(ranked, start=1):
        scores[chunk_id] = scores.get(chunk_id, 0.0) + 1 / (60 + rank)

[(chunk_id, round(score, 4)) for chunk_id, score in sorted(scores.items(), key=lambda item: -item[1])]
# [('model-chart', 0.0323), ('aux-pinout#3', 0.0164), ('aux-pinout#2', 0.0161)]
```

The model chart, where PMTE4023 is listed, is only third by meaning, but first by words. Hybrid puts it on top.

**What the score means depends on the mode.** Semantic: about 0.6 to 0.75 for a good Gemini match. Hybrid: an RRF value, about 0.016 to 0.033. Never compare scores across modes; only the order within one answer matters.

**The search API** you'll finish:

```text
POST /api/v1/knowledge/search
{"query": "...", "k": 5, "mode": "hybrid" | "semantic", "filters": {"source": "manual" | "work_order" | "log"}}
→ {"query": ..., "embeddingMode": "precomputed" | "local-fallback" | ..., "results": [{chunkId, docId, source, model, version, section, score, text}]}
```

### Build it: Lab 2.3, the knowledge index and search API

Files: `app/services/retrieval.py`, `app/api/knowledge.py`. Your progress: `make lab N=3`. Docker must be running: `make db-up`.

### Step 2.3.1 · Upsert the chunks · Paste · 6 min

**Upsert** means insert the row, or update it if the id already exists. It's what makes `make index` safe to run again. The trainer shares the code for `upsert_chunks`. Paste it and run the check.

**Check:** `uv run pytest -m lab2_3 -k upsert` → `1 passed`

### Step 2.3.2 · Build the index · Try it · 4 min

```bash
make index
```

```text
Chunked into 471 chunks (max_chars=1200, overlap=150)
Plan: 471 to insert, 0 to update, 0 to delete, 0 unchanged
Embedder precomputed: 471/471 found in data/embeddings (gemini-embedding-001)
Index now holds 116 log, 55 manual, 300 work_order. Index version 1.
```

Run it again. Now no chunk has changed, so nothing is embedded or rewritten:

```text
Plan: 0 to insert, 0 to update, 0 to delete, 471 unchanged
Embedder precomputed: nothing changed, nothing to embed
```

### Step 2.3.3 · Search by meaning · Type along · 10 min

**Goal:** return the `k` chunks nearest to the question vector, best first.

**Where:** `semantic_search` in `app/services/retrieval.py`. We write it together; the TODO comment has the SQL.

The query has two steps in one statement. The inner part is a plain "nearest n", the shape the HNSW index can answer. The outer part sorts those few rows again with a fixed tie-breaker, so the same question always gives the same order, and keeps the top `k`.

**Check:** `uv run pytest -m lab2_3 -k semantic_search` → `2 passed`

### Step 2.3.4 · The search endpoint · Build · 10 min

**Goal:** embed the question, run the search the request asks for, and return the hits.

**Where:** `search_knowledge` in `app/api/knowledge.py`.

**Start from this:**

```python
qv = embedder.embed_query(body.query)            # .vector, .column, .mode
filters = SearchFilters(...)                     # from body.filters, which may be None
if body.mode == "semantic":
    hits = retrieval.semantic_search(...)
else:
    hits = retrieval.hybrid_search(...)
return KnowledgeSearchResponse(query=..., embedding_mode=..., results=[...])
```

**Check:** `uv run pytest -m lab2_3 -k search_endpoint` → `4 passed`

**Hints**

1. `body.filters` may be `None`: build `SearchFilters(model=..., source=...)` only from what's there.
2. Pass `column=qv.column` to both searches, and call them as `retrieval.semantic_search(...)`, through the module, so the tests can swap them.
3. Each result is a `KnowledgeHit(...)` built from a hit, with `score=round(hit.score, 6)`.

### Step 2.3.5 · Merge two rankings with RRF · Build · 8 min

**Goal:** add up `1 / (k + rank)` for each chunk over all the lists, keep the first copy of each hit, and return them best first.

**Where:** `reciprocal_rank_fusion` in `app/services/retrieval.py`.

**Check:** `uv run pytest -m lab2_3 -k rrf` → `1 passed`

**Hints**

1. `enumerate(ranked, start=1)` gives the rank, starting at 1.
2. Two dictionaries: `totals[hit.chunk_id]` adds up the scores; `first_seen.setdefault(hit.chunk_id, hit)` keeps the first copy.
3. Sort the ids by `(-total, chunk_id)`, then return `first_seen[id].with_score(total)` for each.

### Step 2.3.6 · Hybrid search · Build · 4 min

**Goal:** get candidates from both searches, fuse them, keep the top `k`.

**Where:** `hybrid_search` in `app/services/retrieval.py`.

**Check:** `uv run pytest -m lab2_3 -k hybrid_search` → `1 passed`

**Hints**

1. Ask each search for more than you need: `candidates = max(4 * k, 20)`.
2. `reciprocal_rank_fusion([semantic, lexical])[:k]`.

**Done?** `make lab N=3` → `✔ Lab 2.3   13/13 passing`

### Step 2.3.7 · Search your index · Try it · 10 min

```bash
make run
```

In a second terminal, today's problem, in the old work orders:

```bash
curl -s localhost:8000/api/v1/knowledge/search -H 'Content-Type: application/json' \
  -d '{"query": "Reference LED off", "k": 3, "filters": {"source": "work_order"}}'
```

The top hits are `REF_LOSS` repairs, found from words the technician would type (shortened to the score, the document and its symptom line):

```text
"embeddingMode": "precomputed"
0.030769  wo-sr-001007   Symptom: REF_LOSS: Reference LED off, the site uses an external 10 MHz reference
0.02971   wo-sr-001101   ...
0.029551  wo-sr-001211   ...
```

Then two traps that search finds, and that tomorrow's answer step has to handle:

1. **Two versions disagree.** Search `receiver sensitivity` in the manuals:

   ```bash
   curl -s localhost:8000/api/v1/knowledge/search -H 'Content-Type: application/json' \
     -d '{"query": "receiver sensitivity", "k": 3, "filters": {"source": "manual"}}'
   ```

   The 2015 service manual (`version: MN001437A01-AA`) says 0.3 µV; the 2023 data sheet (`version: 06-23`) says 0.22 µV. Search finds both. It can't know which one is current.

2. **A hidden instruction.** Open a SQL prompt with `make db-psql` and run:

   ```sql
   SELECT chunk_id FROM knowledge_chunks WHERE text LIKE '%Ignore previous%';
   ```

   One chunk of the quick start guide has an HTML comment that tries to give orders to a model. We planted it on purpose. Search finds it because it's in the right section. Tomorrow you make sure it's never obeyed. Type `\q` to leave.

### Further reading (datatweets.com)

- [Why vector databases](https://datatweets.com/courses/generative-ai/vector-databases/lesson-1-why-vector-databases/)
- [Metadata and filtering](https://datatweets.com/courses/generative-ai/vector-databases/lesson-3-metadata-and-filtering/)
- [Hybrid search for RAG with RRF](https://datatweets.com/tutorials/hybrid-search-rag-python-rrf/)
- [Connecting to PostgreSQL in Python](https://datatweets.com/tutorials/connecting-to-postgresql-in-python/)

---

## Part 5: Is the search any good? (50 min)

**By the end of this part you can:** say with two numbers how good a search is, and test it against a real database.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 2.4.1 | Hit rate at k | Build | 5 |
| 2.4.2 | Mean reciprocal rank | Build | 7 |
| 2.4.3 | Score the golden set | Paste | 6 |
| 2.4.4 | Measure our search | Try it | 6 |
| 2.4.5 | Your first Testcontainers test | Build | 12 |
| | Learn it, questions and catching up | | 14 |
<!-- /steps -->

### Learn it: measuring search

"Looks good" is an opinion. If someone changes the chunk size or the model tomorrow, you need to know whether search got better or worse. So we measure it on a **golden set**: real questions, each with the right answer's location written down in advance. Ours is `../../../data/eval/golden.jsonl`, 20 questions. We score the 16 that have an answer; the last four must be declined, which is tomorrow's job.

Two numbers:

- **hit@k**: the share of questions with at least one right result in the top `k`.
- **MRR** (mean reciprocal rank): for each question, 1 divided by the rank of the first right result (0 if none), averaged. Rank 1 scores 1.0, rank 2 scores 0.5, rank 4 scores 0.25.

```text
question A: first right result at rank 1   -> 1/1 = 1.00
question B: first right result at rank 3   -> 1/3 = 0.33
question C: none in the top 3              ->       0.00

hit@3 = 2 of 3 = 0.67        MRR = (1.00 + 0.33 + 0.00) / 3 = 0.44
```

A high hit@k with a low MRR means "it's in there, but buried": the technician has to scroll.

**A test against a real database.** The SQL behind search deserves a test against a real Postgres, not a mock. **Testcontainers** starts a real pgvector in Docker from your test, and removes it when the tests end. In `tests/conftest.py`, a fixture with `scope="session"` starts one container for the whole run, and the `db_conn` fixture gives each test an empty table. pytest passes a fixture to any test that names it as a parameter:

```python
def test_something(db_conn):      # pytest sees "db_conn" and passes the fixture's value
    ...
```

No Docker? The database tests are skipped, with a message, instead of failing.

### Build it: Lab 2.4, quality check and a Testcontainers test

Files: `app/eval/retrieval_eval.py`, `tests/test_lab2_4_container.py`. Your progress: `make lab N=4`.

### Step 2.4.1 · Hit rate at k · Build · 5 min

**Goal:** the share of questions with any `True` in their first `k` flags.

**Where:** `hit_rate_at_k` in `app/eval/retrieval_eval.py`.

**Check:** `uv run pytest -m lab2_4 -k hit_rate` → `1 passed`

**Hints**

1. Each item of `relevance` is a list of `True`/`False`, one per result, best first.
2. `any(flags[:k])` says whether there's a hit in the top `k`. Count them, divide by the number of questions.
3. An empty list returns `0.0`, not a division error.

### Step 2.4.2 · Mean reciprocal rank · Build · 7 min

**Goal:** add `1 / rank` for the first `True` of each question, then average over **all** questions.

**Where:** `mrr` in `app/eval/retrieval_eval.py`.

**Check:** `uv run pytest -m lab2_4 -k mrr` → `1 passed`

**Hints**

1. `enumerate(flags)` gives the index; the rank is `index + 1`.
2. Add `1.0 / rank` for the first `True`, then `break`: only the first one counts.
3. A question with no hit adds 0 but still counts in the average. Empty list: `0.0`.

### Step 2.4.3 · Score the golden set · Paste · 6 min

The trainer shares the code for `evaluate`: it runs every answerable golden question through the search and scores the results with your two functions. Paste it and run the check.

**Check:** `uv run pytest -m lab2_4 -k evaluate` → `2 passed`

### Step 2.4.4 · Measure our search · Try it · 6 min

```bash
make eval-retrieval
```

```text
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

Read it:

- **Meaning beats words.** Full-text finds most answers but ranks them lower (MRR 0.66); Gemini ranks them first or second (0.82).
- **The local embedder** only matches words, so it finds fewer (0.69).
- **The one miss, g10,** isn't wrong: work orders about modem swaps come first, and they give the right advice. The golden set expects the manual. Ask for `"filters": {"source": "manual"}` and the manual comes back. (Use the whole question, word for word: the shipped query cache only knows the exact golden questions.)

### Step 2.4.5 · Your first Testcontainers test · Build · 12 min

**Goal:** a test that indexes five small chunks in a real pgvector, searches, and checks the top hit.

**Where:** `test_top_hit_comes_from_the_real_database` in `tests/test_lab2_4_container.py`. This is a test you write, not app code.

**Start from this:**

```python
rows = index_rows(sample_chunks())
assert upsert_chunks(db_conn, rows) == 5
query = ...                                 # embed "temperature too high" with the TopicEmbedder
hits = ...                                  # 3 nearest
assert len(hits) == 3
assert ..., f"Expected the data sheet's temperature chunk, got {hits[0]}"
```

**Check:** `uv run pytest tests/test_lab2_4_container.py -v`

```text
tests/test_lab2_4_container.py::test_top_hit_comes_from_the_real_database PASSED [100%]
```

**Hints**

1. `TopicEmbedder().embed_query("temperature too high")` gives a vector that points along the "temperature" axis.
2. `semantic_search(db_conn, query, k=3)`.
3. The top hit should be `hits[0].doc_id == "slr5500-datasheet-2023"`. Put the hit in the assert message, so a failure says what came back instead.

**Done?** `make lab N=4` → `✔ Lab 2.4   6/6 passing`

### Further reading (datatweets.com)

- [Golden sets](https://datatweets.com/courses/llm-evaluation/building-eval-datasets/lesson-1-golden-sets/)
- [Retrieval metrics](https://datatweets.com/courses/llm-evaluation/evaluating-rag/lesson-2-retrieval-metrics/)
- [Testing with pytest](https://datatweets.com/courses/fastapi/testing-settings-deployment/lesson-1-testing-with-pytest/)

---

## Part 6: Show it works (30 min)

### Step 6.1 · Everything green · Try it · 5 min

```bash
make check
```

```text
106 passed, 5 skipped
  ✔ Lab 2.0   12/12 passing
  ✔ Lab 2.1   17/17 passing
  ✔ Lab 2.2   13/13 passing
  ✔ Lab 2.3   13/13 passing
  ✔ Lab 2.4   6/6 passing
```

No Lab 2 line should say `skipped: start Docker`.

### Step 6.2 · Your demo · Try it · about 3 min each

On your own laptop, show the room:

1. `make index` twice, and what the second run says.
2. A search with a filter (`make run` going), and one result's `section` and `score`.
3. `make eval-retrieval`, and one thing the table tells you.

### What you built today

- A tiny search engine from scratch: by words, by meaning, and in SQL.
- Lean, redacted documents from a legacy database, read in batches.
- 471 cited chunks, each with a content hash.
- A re-index that skips everything unchanged.
- Search by meaning and by words in Postgres, with filters, as an API.
- A quality score, and a test against a real database.

**Tomorrow:** the search results become evidence for an answer. A language model writes step-by-step guidance where every step cites a chunk, and declines when the evidence isn't there.

### Words you met today

embedding · vector · dot product · cosine similarity · normalized vector · chunk · overlap · cosine distance · pgvector · legacy data · flattening · allowlist / denylist · schema bloat · keyset pagination · generator · PII · redaction · regex · heading path · content hash · provenance · upsert · vector database · HNSW · full-text search · hybrid search · Reciprocal Rank Fusion · golden set · hit@k · MRR · fixture · Testcontainers

Most of them have an entry in the course glossary: [`reference/glossary.md`](../../reference/glossary.md).

---

## Bonus: the same index in Pinecone

**Not in the timed day.** Today's vectors live in your own Postgres. **Pinecone** is a vector database that somebody else runs, in their cloud: same vectors, same cosine similarity, same answers.

| | pgvector | Pinecone |
| --- | --- | --- |
| Who runs it | you, in your Postgres | they do |
| Where the data is | next to your other tables | their cloud, a second copy to keep in sync |
| Filters | any SQL, with joins | their own filter syntax |
| Words and meaning together | built in | extra work |
| Fits | data already in Postgres, up to a few million chunks | very large indexes, or no database team |

If there's time, the trainer shows it live. If you have your own approved Pinecone account, try the optional [Lab 2.5](labs/lab-2-5-pinecone-optional/README.md): it uploads the same chunks and scores the golden set there.
