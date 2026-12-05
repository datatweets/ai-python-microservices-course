# Lab 3.2: The `/api/v1/diagnose` RAG chain

**Goal:** shape the query, format the sources, compose the RAG chain with LCEL, and serve `POST /api/v1/diagnose` · **Time:** 70 min · **Files you'll edit:** `app/rag/pipeline.py`, `app/api/diagnose.py`

## What you'll build

The heart of today: a LangChain chain that takes a technician's question, retrieves evidence from pgvector, asks the model for cited steps, and returns them through the API. In the default `recorded` mode, a golden question gets a real Gemini answer, replayed for free:

```bash
curl -s localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' \
  -d '{"model": "RX-200", "question": "What torque should I use on the fan mounting screws when I replace the RX-200 PA fan?"}'
```

```json
{
  "status": "answered",
  "summary": "When replacing the RX-200 PA fan, the four fan mounting screws should be tightened to 0.6 N·m according to version 3.1 of the manual.",
  "steps": [{"order": 1, "action": "Tighten the four fan mounting screws to 0.6 N·m with a calibrated torque driver, noting that version 3.1 updated this from the earlier 1.2 N·m value ...",
             "citations": ["rx-200-manual-v3.1#6-procedures-6-1-replacing-the-pa-fan-assembly#0"]}],
  "citations": [{"chunkId": "rx-200-manual-v3.1#6-procedures-6-1-replacing-the-pa-fan-assembly#0", "docId": "rx-200-manual-v3.1",
                 "section": "6. Procedures > 6.1 Replacing the PA fan assembly", "version": "3.1", "source": "manual"}],
  "warnings": ["guardrail-skipped: flag_injection is not implemented yet (Lab 3.3)", "superseded: ...", "..."],
  "usage": {"inputTokens": 1380, "outputTokens": 178, "estCostUsd": 0.0002092},
  "provider": "recorded"
}
```

(Shortened. `answerId` is a new UUID every time.)

## Before you start

- [ ] You've read [Lesson 3.3](../../lessons/03-rag-step-by-step.md).
- [ ] You're in `classes/3-langchain-rag/start`. Search for `TODO(lab3.2)`: there are four markers in two files.
- [ ] **Docker is running.** Two of the fourteen tests run the real chain against the shipped index in a throwaway pgvector (Testcontainers, database `knowledge_rag_test`). Without Docker they're skipped, not failed.
- [ ] For Step 5, `make db-up` and `make index`. Inside the Dev Container, `FIELDASSIST_DATABASE_URL` is already set for you (if not, F1 → **Dev Containers: Rebuild Container**); outside it, the default `localhost:5432` works.
- [ ] Already given, so read them: `RetrievalQuery` and `KnowledgeRetriever` in `app/rag/retriever.py`, `screen_documents`, `drop_superseded` and `prompt_inputs` in `app/rag/pipeline.py`, `DIAGNOSIS_PROMPT` and `NO_SOURCES` in `app/rag/prompts.py`, and `invoke_chain`, `apply_guardrails` and `build_response` in `app/services/rag.py`.

Run `make lab N=2` now. Nothing passes yet, and two tests show `ERROR` instead of `FAILED`: their fixture builds your chain before the test starts. Step 3 fixes that.

## Steps

### Step 1: Shape the query

In `app/rag/pipeline.py`, find `# TODO(lab3.2): Build a RetrievalQuery from the request.` Build and return a `RetrievalQuery` with three fields:

- `question`: `" ".join(request.question.split())` squeezes runs of spaces. We embed this, and the shipped query cache matches exact questions.
- `keywords`: the question, then each symptom that isn't already in it (compare lower-case), joined with spaces. Full-text search uses these.
- `model`: `request.model`.

<details><summary>Hint</summary>

A list comprehension with a condition picks the new symptoms: `[s for s in request.symptoms if s.lower() not in question.lower()]`. Then `" ".join([question, *extra])`: the `*` spreads the list into the new one, like a spread `..` in a C# collection expression.
</details>

Check:

```bash
uv run pytest -m lab3_2 -k shape_query
```

```text
2 passed, 152 deselected
```

### Step 2: Format the sources (exactly)

Find `# TODO(lab3.2): Format the documents as numbered source blocks.` Return `NO_SOURCES` for an empty list. Otherwise write one block per document, numbered from 1, and join them with a blank line (`"\n\n"`). The values are in `doc.metadata`.

```text
<source n="1" id="{chunk_id}" doc="{doc_id}" version="{version or '-'}" section="{section}" score="{score:.2f}">
{the document's page_content, stripped}
</source>
```

The opening tag is one line. The text is stripped. A work order has no version, so it gets `-`.

**Why so strict?** A recording is found by a hash of the whole prompt, and these blocks are most of the prompt. If your block differs by one character from the one the recordings were made with, every question misses its recording. The app still works, but the fake model answers instead of Gemini, and every response says `recording-miss: answered by fake model`. Your code isn't wrong in that case; it's just different from the reference. Two tests compare your output with the reference, character for character, so you find out now and not in the demo:

```python
assert format_context(docs).splitlines() == expected.splitlines(), (
    "Match the format in the TODO exactly: the recordings are keyed by the prompt text"
)
```

When it fails, pytest shows the first whole line that differs. Here, numbering from 0:

```text
E     At index 0 diff: '<source n="0" id="m#a#0" doc="m" version="3.1" section="5. Troubleshooting > 5.1 PA fan alarm (PA_FAN_FAIL)" score="0.71">' != '<source n="1" id="m#a#0" doc="m" version="3.1" section="5. Troubleshooting > 5.1 PA fan alarm (PA_FAN_FAIL)" score="0.71">'
```

The left line is yours, the right one is the expected text. `uv run pytest -vv -k format_context` shows every line.

<details><summary>Hint</summary>

`for number, doc in enumerate(docs, start=1):`, then `meta = doc.metadata`. Build the opening tag with an f-string. Inside an f-string, use the other kind of quote for dict keys: `f'id="{meta["chunk_id"]}"'`. `{meta["score"]:.2f}` prints two decimals. `meta.get("version") or "-"` gives `-` for `None`.
</details>

<details><summary>Show the answer</summary>

```python
    if not docs:
        return NO_SOURCES
    blocks = []
    for number, doc in enumerate(docs, start=1):
        meta = doc.metadata
        header = (
            f'<source n="{number}" id="{meta["chunk_id"]}" doc="{meta["doc_id"]}" '
            f'version="{meta.get("version") or "-"}" section="{meta["section"]}" '
            f'score="{meta["score"]:.2f}">'
        )
        blocks.append(f"{header}\n{doc.page_content.strip()}\n</source>")
    return "\n\n".join(blocks)
```
</details>

Check (the third test proves the fake model can read your blocks back):

```bash
uv run pytest -m lab3_2 -k "format_context or sources_back"
```

```text
3 passed, 151 deselected
```

### Step 3: Compose the chain with LCEL

Find `# TODO(lab3.2): Compose the chain with LCEL.` The TODO comment gives the shape: four steps joined with `|`. The first builds a dict; each later one keeps the dict and adds one key.

1. **`request` and `query`.** Start with a dict of Runnables. LangChain runs each value on the same input (the request) and builds a dict from the results, so you keep the request as it is and add the shaped query.
2. **`docs`.** `RunnablePassthrough.assign(docs=...)` adds a key. The retriever wants just the `RetrievalQuery`, not the whole dict, so pick the `"query"` value out first.
3. **`evidence`.** Pick the `"docs"` value and run `screen_documents` on it.
4. **`llm_output`.** `prompt_inputs` turns the dict into the prompt's values, then `DIAGNOSIS_PROMPT`, then `answer_llm = llm.with_structured_output(DiagnosisAnswer, include_raw=True)`.

Your tools, all imported: `RunnablePassthrough()` returns its input unchanged; `RunnablePassthrough.assign(key=runnable)` adds a key; `RunnableLambda(fn)` makes a function a Runnable; `itemgetter("query")` picks one key out of a dict, like `x => x["query"]`. Lesson 3.1's "How `|` works" box explains when a plain function or dict works without a wrapper.

At the end the result holds `request`, `query`, `docs`, `evidence` and `llm_output`. The guardrails need all of them.

<details><summary>Hint</summary>

Step 1 is `{"request": RunnablePassthrough(), "query": RunnableLambda(shape_query)}`. Steps 2 and 3 have the same shape: `itemgetter("...") | something`, inside `RunnablePassthrough.assign(...)`. For step 4, the first item of the inner chain must be a Runnable, so wrap `prompt_inputs` in `RunnableLambda`.
</details>

<details><summary>Show the answer</summary>

```python
    answer_llm = llm.with_structured_output(DiagnosisAnswer, include_raw=True)
    return (
        {"request": RunnablePassthrough(), "query": RunnableLambda(shape_query)}
        | RunnablePassthrough.assign(docs=itemgetter("query") | retriever)
        | RunnablePassthrough.assign(evidence=itemgetter("docs") | RunnableLambda(screen_documents))
        | RunnablePassthrough.assign(
            llm_output=RunnableLambda(prompt_inputs) | DIAGNOSIS_PROMPT | answer_llm
        )
    )
```

`evidence=lambda x: screen_documents(x["docs"])` does the same: LangChain wraps a plain function in a `RunnableLambda` for you.
</details>

Check:

```bash
uv run pytest -m lab3_2 -k test_rag_chain
```

```text
4 passed, 150 deselected
```

Use `-k test_rag_chain`, not `-k rag_chain`: `-k` also matches the module name, and this file is `test_lab3_2_rag_chain.py`, so `-k rag_chain` selects all 14 tests.

**Predict, then run.** Give your chain a retriever that finds nothing: `build_rag_chain(StaticRetriever.build([]), FakeDiagnosisLLM())` (both from `tests.fakes` and `app.services.fake_llm`), and invoke it with any `DiagnosisRequest`. What are `result["evidence"].kept` and `result["llm_output"]["parsed"].insufficient_evidence`? Guess first, then run it.

<details><summary>Answer</summary>

`[]` and `True`, with no steps. With no sources, `format_context` returns `NO_SOURCES`, and the model has nothing to cite, so it declines. Nothing crashed on the empty list: every step still ran.
</details>

Now run the "See it" code of [Lesson 3.3](../../lessons/03-rag-step-by-step.md#see-it) to watch one request go through the chain.

### Step 4: The endpoint

In `app/api/diagnose.py`, find `# TODO(lab3.2): Run the chain, check the answer, return the response.` Call the three given functions in order, log one line, and return the response. Call them through the module (`rag.invoke_chain(...)`), as the comment shows.

- `rag.invoke_chain(pipeline, body)` runs your chain. It turns a database failure, or a Gemini failure in `gemini` mode, into a 503 ProblemDetails.
- `rag.apply_guardrails(result, pipeline)` runs Lab 3.3's checks. Until then it skips them, with a `guardrail-skipped:` warning each.
- `rag.build_response(checked)` builds the camelCase `DiagnosisResponse`: renumbered steps, one `Citation` per cited chunk, or the polite decline.

The endpoint is a plain `def`: psycopg and the live Gemini client block, so FastAPI runs it in its thread pool.

<details><summary>Hint</summary>

Four lines plus the log call: `result = ...`, `checked = ...`, `response = ...`, `logger.info(...)`, `return response`. The log values come from the response: `response.status`, `response.provider`, `response.usage.input_tokens` and `response.usage.output_tokens`. `extra={"fields": {...}}` is how our JSON logger (Class 1) adds fields to the line.
</details>

Check:

```bash
uv run pytest -m lab3_2 -k diagnose
```

```text
3 passed, 151 deselected
```

### Step 5: Ask the real index

Start the database, load the index (no API calls) and run the API:

```bash
make db-up
make index        # Embedder precomputed: 477/477 found in data/embeddings (gemini-embedding-001)
make run          # in a second terminal
```

Port 5432 taken? `PG_PORT=55432 make db-up`, then point the app at it: outside the Dev Container, run `cp .env.example .env` if you have no `.env` yet, then set `FIELDASSIST_DATABASE_URL=postgresql://course:course@localhost:55432/knowledge` in `.env`; inside it, `export FIELDASSIST_DATABASE_URL=postgresql://course:course@host.docker.internal:55432/knowledge` in the terminal (an environment variable wins over `.env`, and the Dev Container sets one).

Now send the curl from the top of this page. Read the response from the bottom up:

- `"provider": "recorded"`: your prompt matched a recording, so this is Gemini's real answer. Your `format_context` is byte-for-byte right.
- `usage`: Gemini's real token counts, and the estimated cost on live Gemini.
- `warnings`: four `guardrail-skipped:` lines (Lab 3.3 isn't done) and two `superseded:` lines. The v3.0 copies of *6.1 Replacing the PA fan assembly* and *5.1 PA fan alarm* were dropped before the model saw them, because v3.1 replaces them. So the answer says **0.6 N·m … version 3.1**, not v3.0's 1.2 N·m.

Try the fan question too (golden g01):

```bash
curl -s localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' \
  -d '{"model": "RX-200", "question": "The cooling fan on the amplifier stopped and the front panel shows a blinking red fan light. What should I check first?"}'
```

Three steps, all citing `rx-200-manual-v3.1#5-troubleshooting-5-1-pa-fan-alarm-pa-fan-fail#0`: put the transmitter in standby, reseat J7 and J8, check the alarm clears within 30 s.

Then run the two tests that use the real index:

```bash
uv run pytest -m lab3_2 -k real_index
```

```text
2 passed, 152 deselected
```

`test_real_index_recorded_gemini_answer_is_version_aware` asks g15 in recorded mode and fails with `No recording matched, so the prompt differs from the shipped one` if your prompt isn't the reference one.

### Step 6: See a recording miss

No new code. Ask something that has no recording:

```bash
curl -s localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' \
  -d '{"model": "RX-200", "question": "my fan makes a grinding noise, what now?"}'
```

Now `"provider": "fake"`, and the warnings include:

```text
recording-miss: answered by fake model
embedding: question not in the shipped query cache; used local vectors
```

Nothing broke: the fake model answered from the sources, honestly labeled. The steps are sentences copied from the manual and a work order, which is safe but clumsy. That's the price of free.

Now ask golden g16, the PX-50 cover question:

```bash
curl -s localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' \
  -d '{"model": "PX-50", "question": "The PX-50 mutes every module as soon as I open the front cover. How can I keep it transmitting while I work inside?"}'
```

It's a golden question, yet you get `recording-miss` too. Its recording was made with the injected chunk quarantined, and `flag_injection` doesn't exist yet, so the chunk is still in your prompt. Lab 3.3 fixes that.

## Check your work

```bash
make lab N=2
```

```text
====================== 14 passed, 140 deselected in 2.87s ======================
================================= Lab progress =================================
  ✔ Lab 3.2   14/14 passing
```

Also try, with `make run` going:

- `{"model": "RX-500", "question": "Hi"}` gives a 422 ProblemDetails with two `errors`: `model` ("Input should be 'RX-200', 'RX-300' or 'PX-50'") and `question` ("String should have at least 5 characters"). Leave out `model` and you get `"Field required"`: every request must name the equipment model.
- Stop the database (`make db-down`) and ask again: a 503 with ``"detail":"Could not connect to the knowledge database at postgresql://course:***@localhost:5432/knowledge. Is it running? Try `make db-up`, or fix FIELDASSIST_DATABASE_URL."``. The URL is the one the app uses, with the password hidden. Start it again with `make db-up`.
- In the `make run` terminal, find your log line: `"msg": "diagnose", "status": "answered", "provider": "recorded", ...`.
- Open <http://localhost:8000/docs> and find `POST /api/v1/diagnose`.

## Stretch goals (if you finish early)

- Send the g01 question with `"symptoms": ["PA_FAN_FAIL", "FAN LED blinking red"]` (final-demo request d01). It has its own recording. How did the answer change? Why does the extra symptom not change what is embedded?
- Restart the API with `FIELDASSIST_LLM_PROVIDER=fake make run` and ask g15 again. Compare the fake's steps with Gemini's.
- Open the g15 recording in `../../../data/recordings/rag/` (find `"label": "g15"`) and read its `"prompt"`. Find your `<source>` blocks and the two `superseded` chunks that aren't there.

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Every `/diagnose` call is a 500, even an invalid one; the log ends with `NotImplementedError: TODO(lab3.2): Compose the chain with LCEL.` | The pipeline dependency builds your chain before the request is read | Finish Step 3 |
| `ERROR at setup of test_diagnose_...` with `NOT DONE YET → TODO(lab3.2): Compose the chain with LCEL.` | The test fixture builds your chain | Finish Step 3 |
| `AssertionError: Match the format in the TODO exactly` with `At index 0 diff: '<source n="0" ...` | Your `<source>` block differs from the reference (often `n="0"`, `version="None"`, a missing space, 4 decimals, or a tag split over two lines) | Compare the two lines; the opening tag is one line |
| `"provider": "fake"` and `recording-miss: answered by fake model` for a golden question | The prompt differs from the recorded one: your format, an index built with `EMBEDDER=local`, or g16 before Lab 3.3 | Pass the `format_context` tests; run `make index`; g16 is fixed by Lab 3.3 |
| `insufficient_evidence` for every question, `provider: fake`, and `recording-miss` | The index is empty, so there are no sources | `make index` |
| `TypeError: 'DiagnosisAnswer' object is not subscriptable` | `with_structured_output(DiagnosisAnswer)` without `include_raw=True` | Add `include_raw=True` |
| `AssertionError: Feed itemgetter('query') into the retriever` | `docs=retriever`, so the retriever got the whole dict | `docs=itemgetter("query") \| retriever` |
| `KeyError: "Input to ChatPromptTemplate is missing variables {'model', 'question', 'context', 'symptoms'}..."` | The prompt got the state dict directly | `RunnableLambda(prompt_inputs) \| DIAGNOSIS_PROMPT \| answer_llm` |
| `AttributeError: 'dict' object has no attribute 'status'` | The endpoint returned the chain's result dict | `rag.apply_guardrails(...)`, then `rag.build_response(...)` |
| `TimeoutError: read timed out` in the test | You called `pipeline.chain.invoke(body)` directly, so the test's simulated slow model isn't turned into a 503 | Use `rag.invoke_chain(pipeline, body)` |
| 2 tests `SKIPPED` with `Docker is not running, so the database tests are skipped.` | Docker Desktop is closed | Start Docker, run again |
| `FIELDASSIST_TEST_DATABASE_URL=... does not end in _test.` | You pointed the tests at a real database; they empty it | Use a database named like `knowledge_test`, or unset the variable to use Docker |
| ``503 ... Could not connect to the knowledge database at postgresql://...`` | Postgres isn't running, or the URL in the message points at the wrong host or port | `make db-up`; check `FIELDASSIST_DATABASE_URL` (Step 5), then restart `make run` (it doesn't reload `.env`) |
