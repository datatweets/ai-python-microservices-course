# Lesson 2.4: Embeddings, provenance and re-indexing

> **In this lesson** you'll learn what an embedding is, how we get them without spending money, and how a content hash lets `make index` re-embed only what changed.
> **Time:** 15 min read + 5 min try-it · **You need:** Lesson 2.3

## Why this matters

A technician types "Reference LED off". The service records call it `REF_LOSS`. A `LIKE '%LED%'` query, or any word match, finds nothing in common between the two. An embedding model knows they mean the same thing. That's the whole point of today: **search by meaning**. But embeddings cost money and time, so we must also make sure we never embed the same text twice.

## The idea

An **embedding** is a list of numbers (a **vector**) that a model computes from a text. Texts with similar meaning get vectors that point in similar directions. Ours have 768 numbers each.

We compare two vectors with **cosine similarity**: 1.0 means the same direction, 0 means unrelated. All our vectors are **L2-normalized** (scaled to length 1), so cosine similarity is just the dot product, `a @ b` in numpy. Lesson 2.5 uses the opposite number, **cosine distance** = 1 − similarity.

### Three embedders, one interface

| Embedder | What it is | Cost | Knows meaning? |
| --- | --- | --- | --- |
| `GeminiEmbedder` | live calls to `gemini-embedding-001`, `output_dimensionality=768` | money, plus a rate limit (100 texts a minute on the free tier) | yes |
| `PrecomputedEmbedder` | Gemini vectors shipped in `data/embeddings/` | free | yes (same vectors) |
| `LocalEmbedder` (you write it) | a "hashing trick" bag of words | free, offline | no, only shared words |

Gemini needs a **task type**: `RETRIEVAL_DOCUMENT` when it embeds chunks, and `RETRIEVAL_QUERY` when it embeds a search query. Questions and passages are written differently, so the model treats them differently.

`LocalEmbedder` is **lexical**: it matches words, not meaning. It splits text into lower-case words (dropping stop words like "the"), hashes each word to one of 768 slots with `blake2b`, adds +1 or −1 there, and normalizes. Texts that share words share slots. It's useful offline and in tests, and it's the baseline that shows how much the real model adds.

### How we avoid spending money (the offline rule)

1. **Chunks:** `make index` uses the shipped Gemini vectors. No API calls.
2. **Queries:** the shipped **query cache** has Gemini vectors for 60 queries: the 20 golden questions, 34 common ones and 6 from Day 4's voice demo. Common ones include "fan alarm", "Reference LED off", "external 10 MHz reference", "what is PMTE4023", "TX power low", "VSWR high", "Aux connector pinout" and "torque for the ground screw". Matching ignores case and extra spaces.
3. **Any other query** is embedded with `LocalEmbedder` and compared with a second vector column, `embedding_local`. The response says `"embeddingMode": "local-fallback"`, so you always know which one you got.
4. **Live Gemini** runs only when you set `FIELDASSIST_EMBEDDING_PROVIDER=gemini`. It isn't part of any lab today.

### Provenance and re-indexing

**Provenance** means every chunk can say where it came from and how it was made: its `doc_id`, `version`, `section`, the **content hash**, and which embedding model made its vector (`metadata.embedding_model`).

The content hash is the SHA-256 of `section + "\n" + text`. Same content, same hash; change one character and the hash changes. `make index` compares the hashes in the database with the hashes of fresh chunks (`plan_reindex`):

| Chunk id | In the database? | Hash | Plan |
| --- | --- | --- | --- |
| new | no | | insert |
| known | yes | different | update |
| known | yes | same | unchanged: no embedding call |
| gone | yes, but no fresh chunk has it | | delete |

A row made by a different embedding model also counts as changed. Run `make index` twice and the second run embeds nothing.

### The exact-match rule

The shipped vectors are looked up **by content hash**. So they match your chunks only if your flattened text, your redaction and your chunks are the same as the shipped ones, **byte for byte**. One extra space, a `closed:` with no date, or a different placeholder gives a different hash, and that chunk has no shipped vector.

That isn't a failure of your code's logic. It only means "different from the reference". Two tests tell you early: `test_flatten_text_matches_the_documented_format` (Lab 2.1) and `test_your_corpus_matches_the_shipped_embeddings` (Lab 2.2). If they pass, every chunk gets its Gemini vector. If some chunks still differ, `make index` says how many, and those chunks are searchable with local vectors only. Fix the code (or paste the lab's answer), run `make index` again, and only the changed chunks are updated.

> **Coming from C#:** The content hash is an ETag for each chunk: `SHA256.HashData(Encoding.UTF8.GetBytes(...))` turned into hex with `Convert.ToHexString`. `plan_reindex` is the diff a sync job does before it writes, like comparing `RowVersion` values.
> **Where it breaks:** An ETag usually changes on any write. Our hash covers only `section` and `text`, the things we embed. A change to metadata alone (say, a work order's `status`) keeps the same hash, so `make index` leaves that row alone. Use `--full` to rewrite every row. And as with `string.GetHashCode()` in .NET Core, Python's built-in `hash()` changes in every process, so never store it: use `hashlib`.

## See it

The shipped query vectors work right now, before any lab. Run this as `scratch.py` in `start/`:

```python
from pathlib import Path

from app.services.embeddings import PrecomputedEmbedder

shipped = PrecomputedEmbedder(Path("../../../data/embeddings"))
ref = shipped.cached_query("Reference LED off")
print(ref.shape, ref.dtype, round(float(ref @ ref), 3))
for other in ["  REFERENCE led   OFF ", "REF_LOSS", "external 10 MHz reference", "fan alarm"]:
    print(f"{other!r:30} {float(ref @ shipped.cached_query(other)):.2f}")
print(shipped.cached_query("why is my radio beeping"))
```

```text
(768,) float32 1.0
'  REFERENCE led   OFF '       1.00
'REF_LOSS'                     0.70
'external 10 MHz reference'    0.65
'fan alarm'                    0.54
None
```

- The messy spelling finds the same cached vector: case and spaces don't matter.
- `REF_LOSS` shares no word with "Reference LED off", and still scores 0.70.
- Gemini scores sit in a narrow band. Unrelated text is still about 0.5, and good matches are about 0.6–0.75. Compare scores with each other, not with 1.0.
- A query that isn't cached gives `None`. The API then falls back to local vectors.

## Try it

1. Run the "See it" code.
2. After Lab 2.2 Step 4, compare the local embedder on the same pairs:

   ```python
   from app.services.embeddings import LocalEmbedder

   local = LocalEmbedder()
   ref = local.embed("Reference LED off")
   for other in ["REF_LOSS", "external 10 MHz reference", "Reference LED off after storm"]:
       print(f"{other!r:32} {float(ref @ local.embed(other)):.2f}")
   ```

   You get `0.00`, `0.29` and `0.77`: one shared word ("reference") gives a little, no shared words give nothing.
3. Open `../../../data/embeddings/manifest.json` and find the model, the dimension, the task types and the chunker settings. That's provenance for the whole index.

## Watch out

- **`hash()` instead of `hashlib`.** It looks fine in tests (one process), but the API and `make index` run in different processes, so their local vectors won't agree. Use `hashlib.blake2b`.
- **Forgetting to normalize.** Without `normalize(...)`, long texts get long vectors and the dot product stops being cosine similarity.
- **Reading a Gemini score as a percentage.** 0.65 is a good match here, not "65% sure".
- **"Just re-embed everything."** With 471 chunks it's cheap; with 5 million it's a bill. Hash, compare, and embed only what changed.

## Recap

- An embedding is a vector; similar meaning gives similar direction. Ours have 768 numbers, normalized.
- Gemini `gemini-embedding-001` knows meaning. `LocalEmbedder` only matches words.
- Offline by default: shipped chunk vectors, a 60-query cache, and a `local-fallback` that says so.
- Each chunk has provenance (doc id, version, section, content hash, model). Re-index only what changed.
- Shipped vectors match only byte-identical chunks. Two tests check that for you.

**Next:** [Lab 2.2: Chunk and embed with provenance](../labs/lab-2-2-chunk-embed/README.md)
