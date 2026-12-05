# Lesson 3.2: Chunking and embeddings the LangChain way

> **In this lesson** you'll split a manual with LangChain's two standard splitters, see what they keep and what they lose, and meet LangChain's `Embeddings` interface.
> **Time:** 8 min read + 5 min try-it · **You need:** Lesson 3.1. Class 2 is not required.

## Why this matters

A model can only answer from what we put in its prompt, and a whole manual is far too big. So we cut manuals into **chunks**: pieces small enough to retrieve one at a time, big enough to make sense alone. Each chunk must also remember where it came from (its heading), or the answer can't cite it. Class 2 wrote its own chunker for this. LangChain ships ready-made splitters, and you'll meet them in most Python RAG code.

## The idea

**RAG** (retrieval-augmented generation) means: first *retrieve* the chunks that match the question, then let the model *generate* an answer from them. Good chunks are step one.

### Two splitters, as a team

1. **`MarkdownHeaderTextSplitter`** cuts at headings. With `headers_to_split_on=[("#", "h1"), ("##", "h2")]`, each section becomes one `Document`, and its headings go into the metadata: `{"h1": "5. Troubleshooting", "h2": "5.1 PA fan alarm (PA_FAN_FAIL)"}`.
2. **`RecursiveCharacterTextSplitter`** cuts long sections down to `chunk_size` characters. It tries the biggest break first (a blank line), then a line break, then a space, and keeps `chunk_overlap` characters of shared text between neighbors. Its `split_documents(sections)` copies each section's metadata onto all of its pieces.

A LangChain **`Document`** is just `page_content` (the text) plus a `metadata` dict. `section_path(metadata)` joins the headings into Class 2's section format: `5. Troubleshooting > 5.1 PA fan alarm (PA_FAN_FAIL)`.

### The trade-offs

| | Small chunks (300) | Default (1200, overlap 150) |
| --- | --- | --- |
| RX-300 manual | 40 chunks | 15 chunks |
| The 16-row alarm table | 15 pieces | 3 pieces |
| Each chunk | one fact, but loses its context | a whole procedure, but more noise |

Overlap helps a sentence that falls across a cut: both pieces keep it. It also adds duplicate text, which costs tokens later.

### What the generic splitter loses

Our shipped index (from Class 2's chunker) and LangChain's splitters both give **68 manual chunks** (11 + 20 + 22 + 15). But look at the RX-300 alarm table. Class 2's chunker starts every table piece with the header row. LangChain's splitter doesn't know what a table is, so its second and third pieces start mid-table:

```text
| E-32 | TX_POWER_HIGH | Major | Forward ...
```

With no header row, nobody can tell what each column means. Generic splitters are a fine start, but check them on your hardest document.

### Embeddings, the LangChain interface

An **embedding** is a list of numbers that stands for a text's meaning (Class 2, Lesson 2.4). LangChain's `Embeddings` interface has two methods: `embed_documents(texts)` and `embed_query(text)`. Every LangChain vector store and retriever accepts one. `app/rag/embeddings.py` has two, both given:

- `LocalLangChainEmbeddings` wraps Class 2's free, offline `LocalEmbedder` (an adapter).
- `build_gemini_embeddings(settings)` gives `GoogleGenerativeAIEmbeddings` with `gemini-embedding-001` at `output_dimensionality=768`, `task_type` `RETRIEVAL_DOCUMENT` for chunks or `RETRIEVAL_QUERY` for questions, our 20 s timeout and no silent retries. Live calls cost money, so no lab calls it.

**Why the app doesn't use these splitters for its index:** the shipped Gemini vectors in `data/embeddings/` match chunks by exact content hash. They were made from Class 2's chunks. Different chunks would have no shipped vector, and embedding them all again would cost money. So `make index` loads Class 2's chunks and vectors, at no cost, and Lab 3.1's splitter is for learning and for new documents.

> **Coming from C#:** `Embeddings` is LangChain's version of `IEmbeddingGenerator<string, Embedding<float>>` in Microsoft.Extensions.AI: one interface, many providers. `LocalLangChainEmbeddings` is the adapter pattern, a class that makes an old type fit a new interface.
> **Where it breaks:** Nothing checks the class at compile time. `Embeddings` is an abstract base class, so a class that forgets `embed_query` fails only when you create an object: `Can't instantiate abstract class ... without an implementation for abstract method 'embed_query'`.

## See it

After Lab 3.1, Step 3, run this as `scratch.py` in `start/`:

```python
from pathlib import Path

from app.rag.splitting import split_manual_file

docs = split_manual_file(Path("../../../data/manuals/rx-200-v3.1.md"))
print(len(docs), "chunks, longest", max(len(d.page_content) for d in docs), "chars")
fan = next(d for d in docs if "5.1 PA fan" in d.metadata["section"])
print(fan.metadata)
print(fan.page_content[:120])
```

```text
22 chunks, longest 1132 chars
{'h1': '5. Troubleshooting', 'h2': '5.1 PA fan alarm (PA_FAN_FAIL)', 'doc_id': 'rx-200-manual-v3.1', 'model': 'RX-200', 'version': '3.1', 'section': '5. Troubleshooting > 5.1 PA fan alarm (PA_FAN_FAIL)'}
The controller measures the speed (tachometer) of both PA fans every second. When either
fan runs below 2400 rpm for 10
```

The headings came along as metadata. `split_manual_file` (given) added `doc_id`, `model`, `version` and `section` from the manual's front matter. That's what makes a chunk citable.

## Try it

1. Split the RX-300 manual with `split_manual(body, chunk_size=300, chunk_overlap=0)` (read `../../../data/manuals/rx-300-v2.0.md`, then `fields, body = parse_front_matter(text)` with `parse_front_matter` from `app.ingest.manuals`: it returns a `(fields, body)` tuple). Count the chunks whose `metadata["h2"]` is `"4.2 Alarm code table"`. You should get 15.
2. Embed two texts locally:

   ```python
   from app.rag.embeddings import LocalLangChainEmbeddings

   emb = LocalLangChainEmbeddings()
   q = emb.embed_query("PA fan alarm")
   docs = emb.embed_documents(["PA fan alarm on the RX-200", "VSWR high after storm"])
   print(len(q), [round(sum(a * b for a, b in zip(q, d)), 2) for d in docs])
   ```

   You get `768 [0.77, 0.0]`: 768 numbers, and only shared words count (it's lexical, not semantic).

## Watch out

- **`sizer.create_documents([...texts])` instead of `split_documents(sections)`.** You keep the text but lose the heading metadata, and the test says `Split with MarkdownHeaderTextSplitter(...) first` because every section is `''`.
- **Splitting by size only.** Then a chunk can start in one section and end in the next, and its metadata can't say which.
- **Changing the chunker of a live index.** Every chunk gets a new hash, so everything is embedded again. Fine for 477 chunks; a bill for 5 million.

## Recap

- RAG = retrieve the right chunks, then generate the answer from them.
- `MarkdownHeaderTextSplitter` cuts by headings; `RecursiveCharacterTextSplitter` cuts to size with overlap; `split_documents` keeps the metadata.
- Generic splitters don't understand tables: check your hardest document.
- LangChain's `Embeddings` interface is `embed_documents` + `embed_query`; ours give 768 numbers.
- The app's index still uses the shipped chunks and vectors, so it costs nothing.

**Next:** [Lab 3.1: First chains and splitters](../labs/lab-3-1-first-chains/README.md)
