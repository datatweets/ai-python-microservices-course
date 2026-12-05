# Lesson 2.3: Chunking manuals by structure

> **In this lesson** you'll split Markdown manuals into chunks at their headings, then by size, and see what chunk size and overlap change.
> **Time:** 15 min read + 5 min try-it · **You need:** Lessons 2.1 and 2.2

## Why this matters

A technician asks "When does the E-35 VSWR warning clear on the RX-300?". The answer is one row of a table in section 4.2 of a 9-section manual. If we embed the whole manual as one vector, that row is lost in the average. If we embed every line alone, the row loses its column headers. We need pieces that hold **one idea each**, labeled with where they came from, so a search result can say "RX-300 manual v2.0, section 4.2".

## The idea

A **chunk** is the unit we embed, search and cite: a piece of one document with its own id and metadata. **Chunking** is splitting documents into chunks.

We split in two passes:

1. **By structure.** Split at the Markdown headings. Each section keeps its **heading path**, the list of headings above it, like `5. Troubleshooting > 5.1 PA fan alarm (PA_FAN_FAIL)`. That path is stored in the chunk's `section` field.
2. **By size.** A section longer than `max_chars` (1,200 characters) is split at blank lines into blocks, and the blocks are packed into pieces that fit. A single block that is still too long is split by lines, and a table is split between rows.

Text before the first heading gets the document title as its section name. Work orders and log weeks go through the same chunker. Every work order fits in one chunk, named after its `#` heading (`Work order SR-001037`).

**Overlap** repeats the end of one piece at the start of the next. If a sentence that matters spans the cut, both chunks still have it. We repeat about 150 characters, starting at a word. Tables get no overlap: half a row is noise.

### The trade-offs

| Choice | Smaller (e.g. 300 chars) | Larger (e.g. 3,000 chars) |
| --- | --- | --- |
| Precision | each chunk is about one thing | several topics share one vector |
| Context | a step can lose its warning | the whole procedure stays together |
| Count | more chunks, more vectors, more cost | fewer chunks |
| In an LLM prompt (Class 3) | many small citations | fewer, longer citations |

| Choice | No overlap | Lots of overlap (e.g. 50%) |
| --- | --- | --- |
| Boundaries | a sentence cut in two is lost | always kept |
| Duplicates | none | the same text in two results |

We use 1,200 characters and 150 of overlap. Our sections are short and well structured, so most of them fit in one chunk. The settings are constants in `app/ingest/chunking.py` (`DEFAULT_MAX_CHARS`, `DEFAULT_OVERLAP`), and the shipped embeddings were made with them.

### The hard table

RX-300 section *4.2 Alarm code table* has 16 rows and 7 columns. It's longer than one chunk, so `split_table` cuts it between rows into **three chunks**, and repeats the two header lines in each. Without the header, `| E-27 | FAN_MODULE_MISSING | Major | ...` has no column names. Two golden questions (`g07`, `g08`) depend on this.

### Ids and provenance

Each chunk gets a stable, readable id: `<doc_id>#<section-slug>#<part>`, for example `rx-200-manual-v3.1#5-troubleshooting-5-1-pa-fan-alarm-pa-fan-fail#0`. The same document and section always give the same id. That's what lets `make index` update a chunk in place instead of adding a copy (Lesson 2.4).

> **Coming from C#:** The heading path works like a breadcrumb, or a `Stack<string>` of headings: on a `##` heading you pop back to level 1, then push the new title. `path[: level - 1] + [title]` does that in one line with a list slice.
> **Where it breaks:** Python slices never throw. `path[:5]` on a two-item list just gives the two items, where C# `GetRange(0, 5)` throws `ArgumentException`. That's handy here, but it can also hide a wrong level.

## See it

The table splitter, the overlap helper and the id maker are given code, so you can run them now:

```python
from app.ingest.chunking import make_chunk_id, overlap_tail, split_table

table = "| Code | Alarm |\n|---|---|\n| E-11 | PSU_VOLT_LOW |\n| E-27 | FAN_MODULE_MISSING |\n| E-35 | VSWR_WARN |"
for piece in split_table(table, max_chars=60):
    print(piece, end="\n---\n")

previous = "Put the radio in standby. Reseat fan connectors J7 and J8, then check the alarm clears."
print(repr(overlap_tail(previous, 40)))
print(make_chunk_id("rx-200-manual-v3.1", "5. Troubleshooting > 5.1 PA fan alarm (PA_FAN_FAIL)", 0))
```

```text
| Code | Alarm |
|---|---|
| E-11 | PSU_VOLT_LOW |
---
| Code | Alarm |
|---|---|
| E-27 | FAN_MODULE_MISSING |
---
| Code | Alarm |
|---|---|
| E-35 | VSWR_WARN |
---
'J7 and J8, then check the alarm clears.'
rx-200-manual-v3.1#5-troubleshooting-5-1-pa-fan-alarm-pa-fan-fail#0
```

Every table piece starts with its header. The overlap starts at a whole word, not in the middle of `connectors`.

After Lab 2.2, the real manuals give 20 chunks for RX-200 v3.0, 22 for v3.1, 15 for RX-300 v2.0 and 11 for PX-50 v1.4: 68 manual chunks. With 300 work orders and 109 log-week chunks, that's 477 chunks in all.

## Try it

1. Save the "See it" code as `scratch.py` in `start/` and run `uv run python scratch.py`.
2. Change `max_chars=60` to `max_chars=200`. The whole table now fits in one piece.
3. Open `../../../data/manuals/rx-300-v2.0.md` and find section 4.2. Count its rows, and guess where the 1,200-character cuts fall.

## Watch out

- **Losing the heading path.** A `##` heading sits under the last `#` heading, and a new `#` heading resets the path. Keep `path[: level - 1]`, then add the new title.
- **Keeping empty sections.** A `#` heading followed straight away by a `##` heading has no body of its own. Skip sections whose body is empty after `.strip()`.
- **Counting parts across sections.** The `#<part>` number starts at 0 again in every section, so ids stay stable when another section changes.
- **Changing the size "a little".** Any change to `max_chars`, `overlap` or the packing rule changes the chunk text, so the shipped vectors no longer match (Lesson 2.4).

## Recap

- A chunk is what we embed, search and cite. It carries its heading path in `section`.
- Split by headings first, then by size. Tables split between rows and repeat their header.
- Overlap keeps text that spans a cut, at the price of some duplicates.
- Chunk ids are stable, `<doc_id>#<section-slug>#<part>`, so re-indexing updates chunks in place.

**Next:** [Lesson 2.4: Embeddings](04-embeddings.md)
