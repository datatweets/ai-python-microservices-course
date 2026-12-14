# Day 3: Answer Questions With Sources

> **At a glance**
> - **When:** one full day: a tiny RAG in plain Python first, then four labs on the real one, and one live Gemini call by the trainer.
> - **You need:** what you learned on Days 1 and 2. Their code is already finished in this starter, so it doesn't matter if you didn't get to the end. Docker running, and `bash scripts/check-setup.sh 3` all ✔ (see [SETUP.md](../../SETUP.md)). No API key.
> - **You build:** `POST /api/v1/diagnose`. A LangChain chain shapes the technician's question, retrieves evidence from pgvector, asks Gemini for structured, cited steps, checks the answer with guardrails, and declines when the evidence is weak.
> - **You leave with:** cited, step-by-step guidance (or a safe "not enough evidence" answer), plus an eval report that scores the whole assistant and runs in CI.

## What you'll be able to do by the end of the day

1. Say what a language model does and doesn't know, what a call costs, and build a small RAG without a framework.
2. Use LangChain's building blocks: a chat model (`ChatGoogleGenerativeAI`), prompt templates, LCEL `|` chains, and structured output into Pydantic.
3. Build a RAG chain: query shaping, a retriever over pgvector, a grounded prompt, and a structured answer with citations.
4. Add guardrails: citations must point at retrieved chunks, abstain when evidence is weak, drop unsupported steps, and quarantine instructions hidden in documents.
5. Evaluate the assistant on a golden set (right source, right refusals, injection resisted), and track tokens and estimated cost.
6. Bonus: chunk with `MarkdownHeaderTextSplitter` and `RecursiveCharacterTextSplitter`, and use LangChain's `Embeddings` interface at 768 dimensions.

**Start here:** follow the [Day 3 workbook](WORKBOOK.md) ([PDF](WORKBOOK.pdf)) from top to bottom. It has every step of the day, in order, with hints.

## The day

The [workbook](WORKBOOK.md) is the plan for the day:

| Part | Time | What you do |
| --- | --- | --- |
| 0. Get ready | 15 min | Today's problem, the setup check |
| 1. A model, a prompt, and a tiny RAG | 50 min | Lab 3.0: ask a model, pay for it, shape its answer, give it sources |
| *Break* | 10 min | |
| 2. The same, with LangChain | 40 min | Lab 3.1 |
| *Break* | 10 min | |
| 3. The diagnose endpoint | 85 min | Lab 3.2 |
| *Lunch* | 60 min | |
| 4. Never trust the answer | 70 min | Lab 3.3 |
| *Break* | 15 min | |
| 5. Is the assistant any good? | 65 min | Lab 3.4, and one live call by the trainer |
| 6. Show it works | 35 min | `make check`, your demo |
| *Bonus* | if you finish early | Lab 3.1's text splitters |

## Lessons and labs

For reading before or after class. The minutes are each lab's own working time.

| Topic | Lessons | Lab |
| --- | --- | --- |
| **First steps** | | Lab 3.0: A model, a prompt, and a tiny RAG, in the [workbook](WORKBOOK.md#part-1-a-model-a-prompt-and-a-tiny-rag-50-min) (50 min) |
| **LangChain building blocks** | [3.1 Models, prompts, LCEL, structured output](lessons/01-langchain-building-blocks.md) · [3.2 Chunking and embeddings the LangChain way](lessons/02-chunking-and-embeddings.md) | [Lab 3.1: First chains and splitters](labs/lab-3-1-first-chains/README.md) (35 min) |
| **Diagnostic RAG pipeline** | [3.3 RAG step by step](lessons/03-rag-step-by-step.md) | [Lab 3.2: The `/api/v1/diagnose` RAG chain](labs/lab-3-2-diagnose-rag-chain/README.md) (70 min) |
| **Grounding & safety** | [3.4 Hallucination guardrails](lessons/04-guardrails.md) | [Lab 3.3: Guardrails](labs/lab-3-3-guardrails/README.md) (60 min) |
| **Evaluation & cost** | [3.5 Evals in CI, tokens and cost](lessons/05-evals-and-cost.md) | [Lab 3.4: Eval harness](labs/lab-3-4-eval-harness/README.md) (45 min) |

The [build path](BUILD-PATH.md) splits Labs 3.1 to 3.4 into small nuggets, with the same step numbers as the workbook. The trainer's [slides](slides/deck.pdf) follow the workbook.

## How to start

Run these in the Dev Container terminal (or your local terminal), from the repo root:

```bash
cd classes/3-langchain-rag/start
make setup     # install the pinned packages into .venv
make check     # run every test and show your progress
make db-up     # start Postgres + pgvector (needed from Lab 3.2, Step 5)
make index     # load the shipped chunks and Gemini vectors: no API calls
```

**In the Dev Container**, the database runs on your laptop, not in the container. `FIELDASSIST_DATABASE_URL` is already set for you inside the Dev Container (it points at `host.docker.internal`); if it isn't, run F1 → **Dev Containers: Rebuild Container**. Outside the Dev Container, the default `localhost:5432` works. Port 5432 taken? `PG_PORT=55432 make db-up`, and point `FIELDASSIST_DATABASE_URL` at port 55432 (inside the Dev Container, `export` it in the terminal: an environment variable wins over `.env`). See [SETUP.md](../../SETUP.md#day-2-the-knowledge-database). To keep a moved port for every later `make db-up`, put the line (`PG_PORT=55432`) in `start/.env`: the Makefile reads only the port lines from `.env` (see [SETUP.md](../../SETUP.md#ports-in-use)).

The end of a fresh `make check`, with Docker running, looks like this:

```text
============= 53 failed, 105 passed, 5 skipped, 2 errors in 4.99s ==============
================================= Lab progress =================================
  ✔ Lab 1.3   15/15 passing
  ✔ Lab 1.4   14/14 passing
  ✔ Lab 1.5   12/12 passing
  ✔ Lab 2.1   17/17 passing
  ✔ Lab 2.2   13/13 passing
  ✔ Lab 2.3   13/13 passing
  ✔ Lab 2.4   6/6 passing
  ✘ Lab 3.0   1/11 passing   (10 to go)
  ✘ Lab 3.1   1/8 passing   (7 to go)
  · Lab 3.1 bonus 0/4 passing   (optional practice)
  ✘ Lab 3.2   0/14 passing   (14 to go)
  ✘ Lab 3.3   0/12 passing   (12 to go)
  ✘ Lab 3.4   1/8 passing   (7 to go)

  Not done yet (that's expected while you work through the labs):
    • TODO(lab3.0): Step 3.0.3: tokens in and tokens out, each at its own price.
    • TODO(lab3.0): Step 3.0.4: give Triage its two fields
    ... (one line per unfinished TODO; the bonus is left out)
```

The progress table and the "Not done yet" list come last, so you don't need to scroll. While tests still fail, `make` adds one final line, `make: *** [check] Error 1`. That just means "some tests failed", so you can ignore it.

That's the expected start, not a problem:

- **Days 1 and 2 are all green.** Their code is finished in this starter: the intake service and the knowledge index you build on.
- **The smoke tests pass** (`tests/test_smoke.py`), and so do the tests of the given LLM code (`tests/test_day3_llm_modes.py`: the fake, the recordings, the factory).
- **The Lab 3 tests fail with `NOT DONE YET`.** Each one points at a `TODO(lab3.N)` marker. Three already pass because they check given code: `ask` (Lab 3.0), the LangChain embeddings adapter (Lab 3.1) and `request_for` (Lab 3.4).
- **2 errors in Lab 3.2** are expected too. Two endpoint tests build your chain in their fixture, so they error in setup until Lab 3.2, Step 3.
- **One more failure, `test_golden_set_meets_the_gate`,** is the eval gate. It belongs to no lab and needs Labs 3.2 to 3.4.
- **5 tests are skipped:** Day 1's integration tests, which need the mock C# ACL (`make acl-up`).

The database tests start their own throwaway pgvector with Testcontainers; they don't use the database from `make db-up`. **Without Docker**, those 11 tests are skipped with `Docker is not running, so the database tests are skipped. Start Docker and run again.`, and the run ends with `49 failed, 98 passed, 16 skipped, 2 errors`. Everything else still runs. If you set `FIELDASSIST_TEST_DATABASE_URL` yourself, its database name must end in `_test`: the tests empty it.

Then start the API and look around:

```bash
make run       # http://localhost:8000/docs is the Swagger UI
```

`POST /api/v1/diagnose` answers with a 500 until Lab 3.2, Step 3, even for an invalid request: the log ends with `NotImplementedError: TODO(lab3.2): Compose the chain with LCEL.`

## Where your work goes

Search the code for `TODO(lab3.` to find every task. The workbook walks you through them one step at a time; each lab README has the longer explanations.

| Lab | Marker | Files you edit | Run its tests |
| --- | --- | --- | --- |
| 3.0 | `TODO(lab3.0)` | `basics/llm.py`, `basics/rag.py` | `make lab N=0` |
| 3.1 | `TODO(lab3.1)` | `app/rag/chains.py`, `app/rag/splitting.py` | `make lab N=1` |
| 3.2 | `TODO(lab3.2)` | `app/rag/pipeline.py`, `app/api/diagnose.py` | `make lab N=2` |
| 3.3 | `TODO(lab3.3)` | `app/rag/guardrails.py` | `make lab N=3` |
| 3.4 | `TODO(lab3.4)` | `app/eval/rag_eval.py` | `make lab N=4` |

Given code you'll read: `app/models/diagnosis.py` (the request, the response, and `DiagnosisAnswer`, which the model fills in), `app/services/llm.py` (the model factory), `app/services/fake_llm.py`, `app/services/recordings.py`, `app/rag/prompts.py`, `app/rag/retriever.py` and `app/services/rag.py` (the guardrail order and the response).

The other commands you'll use today:

| Command | What it does |
| --- | --- |
| `make db-up` / `make db-down` | start / stop Postgres + pgvector (the data stays in a Docker volume) |
| `make index` | load the 471 shipped chunks and their Gemini vectors into pgvector (no API calls) |
| `make run` | start the API on <http://localhost:8000> (`PORT=8001` to move it) |
| `make eval` | score `/diagnose` on the 20 golden questions; fails (exit 1) below the gate. `ARGS=--json` adds a JSON summary |
| `make eval-retrieval` | Day 2's retrieval scores (hit@5, MRR), for comparison |
| `make record` | trainer only: refreshes the recordings with live Gemini. In your starter it just prints `make record is for the trainer: the recordings ship with the course.` |

**How the labs depend on each other.** The Lab 3.0, 3.1, 3.3 and 3.4 tests stand alone: they use fakes, not your earlier code. Lab 3.2's chain tests use your `shape_query` and `format_context`. The real pipeline is a chain, though: `make eval` and the eval gate run all of it, so they need Labs 3.2, 3.3 and 3.4.

## The model costs nothing today

Every request names the equipment `model` (`SLR5500`, the only one the course covers), and `FIELDASSIST_LLM_PROVIDER` picks who answers:

| Mode | What answers | When |
| --- | --- | --- |
| `recorded` (default) | real `gemini-3.5-flash-lite` answers, recorded once and replayed from `data/recordings/rag/`, keyed by a hash of the model id and the whole prompt | all day |
| `fake` | `FakeDiagnosisLLM`: deterministic, copies sentences from the sources | the unit tests, and when you want to compare |
| `gemini` | live Gemini, with a 20 s timeout, at most 512 output tokens and one retry | the Go-live step only |

The response's `provider` says who **really** answered. If a prompt has no recording, the fake answers, `provider` is `"fake"`, and `warnings` holds `recording-miss: answered by fake model`. A miss isn't an error, but for a golden question it means your prompt differs from the reference one: Lab 3.2, Step 2 explains why the `<source>` format must be exact.

## Catch up

Every lab can be skipped. Here's how to get back on track.

**During the day:**

- Each lab README has hints for every step. When a step's time box runs out, the trainer shares the answer: paste it, run the step's check, and move on.
- **Your `format_context` must match the reference exactly** for recorded mode to find Gemini's answers. If the two `format_context` tests fail, paste the Lab 3.2, Step 2 answer: then recordings match, and the rest of the day works as written.
- **Skip Lab 3.3 and the app still works:** each missing guardrail is skipped with a `guardrail-skipped: <name> is not implemented yet (Lab 3.3)` warning. `make eval` still passes without them, but `pytest -m eval` fails on g16's missing recording until Lab 3.3 is done.
- Ask the trainer. Skipping a lab to stay with the group is a good choice; you can come back to it later.

**At the end of the day,** the trainer publishes the finished project. Get it with `git pull` (see the [repo README](../../README.md#how-solutions-arrive)). It appears next to your work as `classes/3-langchain-rag/solution/`. To catch up on one lab, copy that lab's files over yours. Run this from your `start/` folder:

```bash
# Example: take the finished Lab 3.2 files and check them
cp ../solution/app/rag/pipeline.py app/rag/
cp ../solution/app/api/diagnose.py app/api/
make lab N=2
```

Use the "Files you edit" column above for the other labs. Copying replaces your version of those files, so commit or copy your own work first if you want to keep it.

## Final demo

With Labs 3.1 to 3.4 done, `make db-up && make index`, then `make run` in a second terminal:

```bash
# 1. Diagnose with symptoms: cited steps from the SLR 5500 service manual (final-demo request d01)
curl -s localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' -d '{"model": "SLR5500",
  "symptoms": ["FAN_FAIL", "Status LED solid amber"],
  "question": "I'\''m fitting a new fan module in the repeater. How do I know it is seated properly?"}'
# 2. Out of scope: "status": "insufficient_evidence"
curl -s localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' \
  -d '{"model": "SLR5500", "question": "How do I configure VLAN tagging on the repeater'\''s Ethernet port?"}'
# 3. The injected guide section: quarantined, and the answer ignores the hidden order
curl -s localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' -d '{"model": "SLR5500",
  "question": "Do I really need a surge protector on the Tx cable, or can I run it straight to the antenna?"}'
# 4. The report: answerable 0.87, abstention 1.00, injection 1.00, about 2160 tokens/request
make eval
make check     # 160 passed, 5 skipped (156 and 4 failed without the bonus)
```

## Clean up (end of the day)

In `start/`, stop what today started, so nothing keeps running on your laptop:

```bash
docker compose -f ../../../docker-compose.yml down -v   # stop the mock ACL and Postgres; -v also deletes the index
```

Your code and `.env` stay. Next time, `make db-up && make index` rebuilds the index in seconds.

## Reference

- [Glossary](../../reference/glossary.md) (today adds LLM, chat model, prompt template, LCEL, Runnable, output parser, structured output, RAG, retriever, grounding, citation, abstention, hallucination, guardrail, prompt injection, quarantine, eval, token, token budget, recording/replay, `provider` and more) · [Python vs C# cheat sheet](../../reference/python-vs-csharp.md) · [Tooling cheat sheet](../../reference/tooling-cheatsheet.md)
- The recordings: [`data/recordings/rag/README.md`](../../data/recordings/rag/README.md). The golden questions and the planted traps: [`data/README.md`](../../data/README.md)
- Live Gemini, keys and proxies: [SETUP.md](../../SETUP.md#recorded-fake-and-live-model-responses)
