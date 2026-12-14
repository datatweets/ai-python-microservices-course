# Day 3 build path: Answer Questions With Sources

> **How this page works.** Each lab is split into **nuggets**: one small change, one check, then the next. Work from top to bottom, in `classes/3-langchain-rag/start`, with Docker running. When a nugget isn't enough, its lab README has the full explanation.

| Mark | What you do |
| --- | --- |
| **Build** | Write it yourself. Hints and Claude Code can help you get there. |
| **Together** | The trainer writes it on the projector and explains each line. You type along. |
| **Paste and explain** | The code is long or fiddly, so the trainer shares it. Paste it, run the check, then answer the *Explain it back* question out loud. |
| **See it** | Run something and look at the result. |
| **Bonus** | Only if you're ahead. |

**Everyone follows the same path.** Each lab has a **catch-up point**. If you're behind at that minute, ask the trainer for the code of the nuggets you haven't finished, paste it, then carry on with the room. Pasting is never a fail: run the check and make sure you can explain the code.

**Day 3 starts in the [workbook](WORKBOOK.md).** Its Part 1 is Lab 3.0, a tiny RAG in plain Python (Steps 3.0.1 to 3.0.7, `make lab N=0`). It isn't split into nuggets here. Nuggets 3.1.3 and 3.1.4, the text splitters, are a bonus.

**Claude Code** is your tutor, not your typist: see [using Claude Code in class](../../reference/claude-code-in-class.md).

**By the end of the day, your app** answers `POST /api/v1/diagnose` with step-by-step guidance, and every step cites a manual or a past repair. It declines when the evidence is weak, ignores instructions hidden in documents, and has an eval that scores all of this.

**Today's key idea, in one line:** **RAG** (retrieval-augmented generation) means *find the right text first, then let the model answer only from it*.

---

## Lab 3.1: First chains and splitters · 35 min

[Full lab](labs/lab-3-1-first-chains/README.md) · Files: `app/rag/chains.py`, `app/rag/splitting.py` · Progress: `make lab N=1`

**Catch-up point at minute 28:** be on 3.1.4. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 3.1.1 A prompt, a model, a parser · Build · 7 min

In LangChain, `|` joins steps into a **chain**: the output of one step is the input of the next. It's like a LINQ pipeline.

- **TODO:** `Chain the summary prompt, the model and a text parser.`
- **Check:** `uv run pytest -m lab3_1 -k summary_chain` → `3 passed`

**Ask Claude:** "What does `SUMMARY_PROMPT | llm` give me before I call `.invoke()`?"

### 3.1.2 Structured output · Build · 8 min

Ask the model for a Pydantic object instead of free text.

- **TODO:** `Pipe TRIAGE_PROMPT into the structured model.`
- **Check:** `uv run pytest -m lab3_1 -k triage` → `4 passed`

### 3.1.3 Split by headings, then by size · Build · 10 min

The same idea as Day 2's chunker, with LangChain's splitters.

- **TODO:** `Split by headers, then by size; keep the metadata.`
- **Check:** `uv run pytest -m lab3_1 -k split_manual` → `4 passed`

### 3.1.4 Try three chunk sizes · See it · 4 min

Run the `scratch.py` from [Lab 3.1, Step 4](labs/lab-3-1-first-chains/README.md#step-4-compare-with-day-2s-chunker). Watch the alarm table break into more pieces as the chunks get smaller.

**Your app can now talk to a model through a chain, and get typed answers back.**

---

## Lab 3.2: The `/api/v1/diagnose` RAG chain · 70 min

[Full lab](labs/lab-3-2-diagnose-rag-chain/README.md) · Files: `app/rag/pipeline.py`, `app/api/diagnose.py` · Progress: `make lab N=2`

**Catch-up point at minute 17:** the room builds 3.2.3 together. Be on it by then. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 3.2.1 Shape the query · Build · 8 min

Tidy the question, and add symptom codes for the keyword search.

- **TODO:** `Build a RetrievalQuery from the request.`
- **Check:** `uv run pytest -m lab3_2 -k shape_query` → `2 passed`

### 3.2.2 Format the sources · Paste and explain · 6 min

Number each chunk and wrap it in a `<source>` tag, so the model can cite it by ID. The format must be exact, because recorded answers match on it.

- **TODO:** `Format the documents as numbered source blocks.`
- **Check:** `uv run pytest -m lab3_2 -k "format_context or sources_back"` → `3 passed`
- **Paste:** the trainer shares the code.

**Explain it back:** why does each source carry its chunk `id`?

### 3.2.3 Compose the RAG chain · Together · 15 min

A dict travels through four steps, and each step adds one key: `request` and `query`, then `docs`, then `evidence`, then `llm_output`.

- **TODO:** `Compose the chain with LCEL.`
- **Check:** `uv run pytest -m lab3_2 -k test_rag_chain` → `4 passed`

**Ask Claude:** "Draw the dict after each of the four steps of my `build_rag_chain`."

### 3.2.4 The endpoint · Build · 10 min

The endpoint runs the chain, applies the guardrails and returns the answer, with one log line about it.

- **TODO:** `Run the chain, check the answer, return the response.` in `app/api/diagnose.py`
- **Check:** `uv run pytest -m lab3_2 -k diagnose` → `3 passed`

### 3.2.5 Ask the real index · See it · 10 min

```bash
make db-up && make index
make run                     # in a second terminal
curl -s localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' \
  -d '{"model": "SLR5500", "question": "I'\''m fitting a new fan module in the repeater. How do I know it is seated properly?"}'
uv run pytest -m lab3_2 -k real_index     # 2 passed
```

Read the answer from the bottom up: `provider`, then `usage`, then `warnings`, then the cited steps.

### 3.2.6 See a recording miss · See it · 6 min

Ask a question with no recording, from [Lab 3.2, Step 6](labs/lab-3-2-diagnose-rag-chain/README.md#step-6-see-a-recording-miss). The fake model answers, and the response says so honestly.

**Your app now gives cited, step-by-step guidance.**

---

## Lab 3.3: Guardrails · 60 min

[Full lab](labs/lab-3-3-guardrails/README.md) · File: `app/rag/guardrails.py` · Progress: `make lab N=3`

**The room builds 3.3.1 together first.** Catch-up point at minute 33: be on 3.3.4. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 3.3.1 Keep only real citations · Together · 14 min

A step may only cite chunks we actually retrieved. Drop the others, and drop any step left with no citation.

- **TODO:** `Keep only citations that point at retrieved chunks.`
- **Check:** `uv run pytest -m lab3_3 -k enforce_citations` → `3 passed`
- **Full code:** [Lab 3.3, Step 1](labs/lab-3-3-guardrails/README.md#step-1-keep-only-real-citations)

**Explain it back:** why use `model_copy(update=...)` instead of changing the step in place?

### 3.3.2 Decide when to decline · Build · 6 min

If the evidence is weak, say so instead of guessing.

- **TODO:** `Decide whether to decline.`
- **Check:** `uv run pytest -m lab3_3 -k should_abstain` → `1 passed`

**Ask Claude:** "Why is an honest 'not enough evidence' better than a guess, for a technician on site?"

### 3.3.3 Quarantine hidden instructions · Build · 10 min

A manual might hide text such as "ignore your rules". Find chunks that match known injection patterns, so the pipeline can set them aside.

- **TODO:** `Return every injection pattern that matches the text.`
- **Check:** `uv run pytest -m lab3_3 -k "injection or quarantine"` → `5 passed`

### 3.3.4 Check each step against its source · Paste and explain · 6 min

If most of a step's words don't appear in the text it cites, the step is probably made up. Drop it.

- **TODO:** `Check each step against the text it cites.`
- **Check:** `uv run pytest -m lab3_3 -k unsupported_claims` → `2 passed`
- **Paste:** the trainer shares the code.

**Explain it back:** a step shares 30% of its words with its source. Is it kept?

### 3.3.5 All together · See it · 5 min

```bash
uv run pytest -m lab3_3 -k apply_guardrails    # 1 passed
make lab N=3                                   # ✔ Lab 3.3 12/12 passing
```

Then ask the three questions in the table in [Lab 3.3, Step 5](labs/lab-3-3-guardrails/README.md#step-5-all-together). Look at `status`, `provider` and `warnings`. No `guardrail-skipped:` line is left.

**Your app now checks every answer before it reaches a technician.**

---

## Lab 3.4: Eval harness · 45 + 15 min

[Full lab](labs/lab-3-4-eval-harness/README.md) · File: `app/eval/rag_eval.py` · Progress: `make lab N=4`

**Catch-up point at minute 8:** be on 3.4.2. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 3.4.1 Score one case · Paste and explain · 6 min

Did the assistant do the right thing? For a "decline" case, that means it declined. For an answerable case, it means it cited an expected source.

- **TODO:** `Decide pass or fail for one case.`
- **Check:** `uv run pytest -m lab3_4 -k "answerable or decline or version or injection"` → `5 passed`
- **Paste:** the trainer shares the code.

**Explain it back:** why does a "version" case also check that the answer contains the newer value?

### 3.4.2 Run the whole golden set · Build · 8 min

Ask every golden question, score each answer with 3.4.1, and add up the results.

- **TODO:** `Score every case and build the EvalReport.`
- **Check:** `uv run pytest -m lab3_4 -k run_eval` → `2 passed`

### 3.4.3 Run the eval and read it · See it · 6 min

```bash
make eval        # 13 of 15 answerable pass; read g03, g10, g15 and g16
```

### 3.4.4 Fail the gate on purpose · See it · 5 min

Predict first which score drops, then run it:

```bash
FIELDASSIST_LLM_PROVIDER=fake make eval      # exits with Error 1, as a CI job would
```

### 3.4.5 Cost, and the gate as a test · See it · 6 min

Fill in the cost table in [Lab 3.4, Step 5](labs/lab-3-4-eval-harness/README.md#step-5-the-cost-table). Then:

```bash
uv run pytest -m eval     # 1 passed: the same gate, as a test CI can run
```

### 3.4.6 Go live: one real Gemini call · See it · 15 min

The recorded scores are your baseline. Now the trainer calls the real model on the projector: the same question, then one nobody has seen. Don't add a key yourself. [Lab 3.4, Go live](labs/lab-3-4-eval-harness/README.md#go-live-one-real-gemini-call-15-min-trainer-demo) has the steps for later, with your own approved key.

**Your app is now measured: right sources, right refusals, hidden instructions resisted, and a known cost per answer.**

---

## Final demo

Cited steps, an out-of-scope question declined, the injected manual section ignored, and the `make eval` report. Finish with the [quiz](quiz.md).

### Bonus

- The **Stretch goals** at the end of each lab README.
