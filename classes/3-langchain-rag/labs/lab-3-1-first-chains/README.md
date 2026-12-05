# Lab 3.1: First chains and splitters

**Goal:** write two LCEL chains (plain text and structured output) and a header-aware manual splitter · **Time:** 35 min · **Files you'll edit:** `app/rag/chains.py`, `app/rag/splitting.py`

## What you'll build

Two small chains and a splitter, the warm-up for today's RAG chain. `build_summary_chain` turns a service note into one sentence. `build_triage_chain` turns symptoms into a typed `TriageHint`. `split_manual` cuts a Markdown manual by headings, then by size, and every chunk keeps its headings.

```python
build_triage_chain(llm).invoke(triage_inputs("RX-300", ["Lost GPS timing"]))
```

```text
TriageHint(likely_alarm='SYNC_LOSS', component='GNSS antenna and surge arrestor', reason="The symptoms mention 'gps'.")
```

Every test uses `FakeDiagnosisLLM`: a real LangChain chat model that never calls the network and always gives the same answer for the same prompt. Your chains don't know or care which model they get.

## Before you start

- [ ] You've read [Lesson 3.1](../../lessons/01-langchain-building-blocks.md) and [Lesson 3.2](../../lessons/02-chunking-and-embeddings.md).
- [ ] You're in `classes/3-langchain-rag/start`, and `make setup` has run. Search for `TODO(lab3.1)`: there are three markers in two files.
- [ ] Already given, so read them: `SUMMARY_PROMPT` and `TRIAGE_PROMPT` in `app/rag/prompts.py`, `TriageHint` in `app/models/diagnosis.py`, and `section_path` and `split_manual_file` in `app/rag/splitting.py`.
- [ ] No database and no API key needed for this lab.

Run `make lab N=1` now. One test passes already: `test_local_langchain_embeddings_give_768_numbers` checks the given `LocalLangChainEmbeddings` adapter.

## Steps

### Step 1: A prompt, a model, a parser

In `app/rag/chains.py`, find `# TODO(lab3.1): Chain the summary prompt, the model and a text parser.` The shape is prompt → model → parser: three Runnables joined with `|`.

The prompt (`SUMMARY_PROMPT`) turns `{"text": ...}` into chat messages. The model answers with an `AIMessage`. A parser takes the text out of it, so the chain returns a plain `str`. Use the `llm` argument; don't create a model in the function.

<details><summary>Hint</summary>

The parser is `StrOutputParser()`, already imported. Order matters: each step takes what the step before it returns, so the prompt comes first.
</details>

<details><summary>Show the answer</summary>

```python
    return SUMMARY_PROMPT | llm | StrOutputParser()
```
</details>

Check:

```bash
uv run pytest -m lab3_1 -k summary_chain
```

```text
3 passed, 151 deselected
```

One of the three tests uses a different chat model, LangChain's `FakeListChatModel`, to prove your chain works with any model.

### Step 2: Structured output

Find `# TODO(lab3.1): Pipe TRIAGE_PROMPT into the structured model.` The shape is prompt → structured model: two steps, no parser.

`llm.with_structured_output(SomeModel)` sends `SomeModel`'s JSON schema to the model and parses the reply into a `SomeModel` object. It's a Runnable of its own, with the parser built in, so there's no third step. Here the model class is `TriageHint`.

<details><summary>Hint</summary>

The prompt always comes first: it's the step that accepts a dict. The structured model *replaces* `llm` in the pipe; don't put both in.
</details>

<details><summary>Show the answer</summary>

```python
    return TRIAGE_PROMPT | llm.with_structured_output(TriageHint)
```
</details>

Check:

```bash
uv run pytest -m lab3_1 -k triage
```

```text
4 passed, 150 deselected
```

The fake model picks the alarm by keyword (`fan` → `PA_FAN_FAIL`, `gps` → `SYNC_LOSS`, nothing → `UNKNOWN`). Gemini would reason about it, but the chain is the same.

**Predict, then run.** What does `build_triage_chain(FakeDiagnosisLLM()).invoke(triage_inputs("PX-50", []))` return? Write down your guess (the type and the alarm), then run it in a scratch file (`from app.services.fake_llm import FakeDiagnosisLLM`).

<details><summary>Answer</summary>

`TriageHint(likely_alarm='UNKNOWN', component='unknown', reason='No known keyword.')`. An empty symptom list becomes `"none given"` (see `triage_inputs`), which has no keyword. You still get a `TriageHint` object, not text: the structured model always returns the schema's type.
</details>

### Step 3: Split a manual by headings, then by size

In `app/rag/splitting.py`, find `# TODO(lab3.1): Split by headers, then by size; keep the metadata.` Two splitters, one after the other. A `MarkdownHeaderTextSplitter` built with `HEADERS_TO_SPLIT_ON` cuts the Markdown into one `Document` per section, with the headings in its metadata. Then a `RecursiveCharacterTextSplitter`, built with this function's `chunk_size` and `chunk_overlap`, cuts the long sections. Give it the section `Document`s, not plain text, so every piece keeps its section's metadata.

<details><summary>Hint</summary>

Both splitters take their settings as keyword arguments: `headers_to_split_on=...`, `chunk_size=...`, `chunk_overlap=...`. The header splitter's method is `split_text(markdown)`. The size splitter has `split_text` too, but that one drops the metadata; use `split_documents(sections)`.
</details>

<details><summary>Show the answer</summary>

```python
    headers = MarkdownHeaderTextSplitter(headers_to_split_on=HEADERS_TO_SPLIT_ON)
    sections = headers.split_text(markdown)
    sizer = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    return sizer.split_documents(sections)
```
</details>

Check:

```bash
uv run pytest -m lab3_1 -k split_manual
```

```text
4 passed, 150 deselected
```

Now look at a real manual. Run the "See it" code of [Lesson 3.2](../../lessons/02-chunking-and-embeddings.md#see-it): `22 chunks, longest 1132 chars`, and the fan section's metadata holds both headings plus `doc_id`, `model`, `version` and `section`.

### Step 4: Compare with Class 2's chunker

No new code. Run this as `scratch.py` in `start/`:

```python
from pathlib import Path

from app.ingest.manuals import parse_front_matter
from app.rag.splitting import split_manual

body = parse_front_matter(Path("../../../data/manuals/rx-300-v2.0.md").read_text())[1]
for size, overlap in [(1200, 150), (600, 80), (300, 0)]:
    docs = split_manual(body, chunk_size=size, chunk_overlap=overlap)
    table = [d for d in docs if d.metadata.get("h2") == "4.2 Alarm code table"]
    print(size, overlap, len(docs), "chunks;", len(table), "table pieces;", repr(table[1].page_content[:40]))
```

```text
1200 150 15 chunks; 3 table pieces; '| E-32 | TX_POWER_HIGH | Major | Forward'
600 80 20 chunks; 6 table pieces; '| E-22 | TEMP_CRITICAL | Critical | PA h'
300 0 40 chunks; 15 table pieces; '| E-12 | PSU_VOLT_HIGH | Major | DC inpu'
```

At the default size you get the same 15 RX-300 chunks as the shipped index, but look at the second table piece: it starts with a data row, not the `| Code | Alarm | Severity | ...` header. Class 2's chunker repeats the header in every table piece; a generic splitter can't. Smaller chunks make it worse. Keep this in mind when you pick a splitter for your own documents.

## Check your work

```bash
make lab N=1
```

```text
====================== 12 passed, 142 deselected in 0.06s ======================
================================= Lab progress =================================
  ✔ Lab 3.1   12/12 passing
```

Also try, in a scratch file: the "See it" code of [Lesson 3.1](../../lessons/01-langchain-building-blocks.md#see-it), which prints a `TriageHint` and `llm.calls == 2`.

## Stretch goals (if you finish early)

- Chain two chains: build a dict Runnable `{"model": lambda _: "RX-200", "symptoms": build_summary_chain(llm)}` and pipe it into `build_triage_chain(llm)`, so a free-text note becomes a triage hint. Invoke it with `{"text": "Fan 2 was not spinning. Replaced it."}`.
- Call `.batch([...])` on your triage chain with three symptom lists.
- Add `("###", "h3")` to a copy of `HEADERS_TO_SPLIT_ON` and split the PX-50 manual. Does anything change? (Look for `###` headings first.)

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `AssertionError: End the chain with StrOutputParser() to get a str` and `where False = isinstance(AIMessage(content=...` | The chain stops at the model | Add `\| StrOutputParser()` at the end |
| `AssertionError: Use the llm argument; don't build a model inside the function` | You created a `FakeDiagnosisLLM()` (or another model) inside the function | Use the `llm` you were given |
| `ValueError: Invalid input type <class 'dict'>. Must be a PromptValue, str, or list of BaseMessages.` | The model comes before the prompt | `TRIAGE_PROMPT \| llm.with_structured_output(TriageHint)` |
| `AssertionError: Use llm.with_structured_output(TriageHint)` with `where False = isinstance('Equipment model: RX-200 ...', TriageHint)` | You used `llm \| StrOutputParser()`, so you got text | Use `llm.with_structured_output(TriageHint)` and no parser |
| `ValueError: Invalid input type <class 'langchain_core.messages.ai.AIMessage'>. ...` | Both `llm` and the structured model are in the pipe (`TRIAGE_PROMPT \| llm \| llm.with_structured_output(...)`) | The structured model replaces `llm`: `TRIAGE_PROMPT \| llm.with_structured_output(TriageHint)` |
| `AssertionError: Split with MarkdownHeaderTextSplitter(...) first` with `assert ['', '', ''] == [...]` | You split the plain text (`create_documents` or `split_text`), so the metadata is gone | `sizer.split_documents(sections)` |
| `AssertionError: Then run RecursiveCharacterTextSplitter(chunk_size=..., chunk_overlap=...)` | Only the header splitter ran, or the sizes are hard-coded | Pass the function's `chunk_size` and `chunk_overlap` |
| `NOT DONE YET → TODO(lab3.1): ...` | That TODO still raises `NotImplementedError` | Write that step |
