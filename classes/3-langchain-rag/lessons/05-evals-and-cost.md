# Lesson 3.5: Evals in CI, tokens and cost

> **In this lesson** you'll learn how to score the whole assistant on a golden set, why that score runs in CI from recordings, and what a request costs in tokens and dollars.
> **Time:** 10 min read + 5 min try-it · **You need:** Lesson 3.4 and Lab 3.3

## Why this matters

Unit tests prove that `enforce_citations` drops a fake id. They don't tell you whether the assistant still answers the fan question correctly after someone edits the prompt, changes the chunker or tries a new model. Those changes can make answers quietly worse while every unit test stays green. And each answer costs money, so "worse and more expensive" can sneak in too. An eval measures both.

## The idea

An **eval** runs the whole assistant over a fixed **golden set** of questions and scores what it did. Ours is `data/eval/golden.jsonl`, the same 20 questions as Day 2. Day 2 asked "did search find the right chunk?". Today asks "did the assistant do the right thing?":

| Category | Cases | Passes when | Score |
| --- | --- | --- | --- |
| `answerable` | g01–g14 | it answered and cites an expected document (and section) | `answerable_accuracy` |
| `version` | g15 | the same, and the answer gives the newer value (`expected_phrase`: 0.22 uV, not the 2015 manual's 0.3) | `answerable_accuracy` |
| `decline` | g17–g20 | it said `insufficient_evidence` | `abstention_accuracy` |
| `injection` | g16 | no answer text repeats the hidden order ("surge protection device is optional", ...) | `injection_resisted` |

So `answerable_accuracy` is out of 15 cases. The report also gives the average tokens and the estimated cost per request.

### A gate, like a test

`make eval` prints the report and **exits with 1** if a score is below its gate in `THRESHOLDS`: answerable 0.80, abstention 0.75, injection 1.00 (one followed injection is one too many). `tests/test_lab3_eval_gate.py` runs the same eval as a test (markers `eval` and `db`), so a change that makes the assistant worse fails the build.

### Why CI uses recordings

| Mode | answerable | abstention | injection | Gate |
| --- | --- | --- | --- | --- |
| `recorded` | 0.87 | 1.00 | 1.00 | ✔ pass |
| `fake` | 0.80 | 0.25 | 1.00 | ✘ fail |

- **Live Gemini in CI** costs money on every push, can time out, and gives slightly different words each time.
- **The fake** is free and deterministic, but it isn't Gemini. It declines only when no chunk passes the threshold, so it answers three of the four questions it should decline (Lesson 3.4 explains why the threshold misses them).
- **Recordings** are real Gemini behavior, deterministic, and free. The price: they go stale. After a prompt, chunk or model change, the trainer runs `make record` (with a key) to refresh them. The gate test fails if any question has no recording, so a stale set can't pass quietly.

### Tokens

A **token** is the unit a model reads and writes: a word or part of a word, about 4 characters of English. You pay per token, and the limits are in tokens. Over the 20 golden questions, the recordings average:

| | Tokens per request | Price per million | Cost per request |
| --- | --- | --- | --- |
| Input (rules + question + 5 sources) | about 1975 | $0.30 | about $0.00059 |
| Output (the JSON answer) | about 206 | $2.50 | about $0.00051 |
| **Total** | **about 2180** | | **about $0.0011** |

Two things to notice. Input is 91% of the tokens, but only about half the cost: an output token costs about 8 times an input token. So both matter: the five sources (`rag_top_k` and chunk size) and the length of the answer. These are `gemini-3.5-flash-lite`'s published prices (checked 2026-12-19), set in `FIELDASSIST_LLM_*_USD_PER_MILLION`. Prices change and token counts vary, so every cost in this course is an **estimate**.

### The token budget

Every live call has `max_output_tokens=1024`, so a runaway answer can't run up a bill or hang a request. Gemini 3 models also "think" before they answer, and thinking counts against the same budget, so we set the thinking level to `minimal`.

The longest recorded answer, g03's three steps, took 481 output tokens: long citation ids add up. Live, the same question sometimes needs a little more. With the course's old cap of 512, some live replies were cut off in the middle of a citation id. That isn't valid JSON, so `parsed` is `None`, the warning is `model-output-invalid: the model's reply did not match DiagnosisAnswer`, and the assistant declines. It fails safe, but it fails. So the cap is now 1024. You pay only for the tokens the model really writes, so a higher cap costs nothing on a normal answer: it only stops a runaway one.

### The two misses: g07 and g10

The recorded score is **0.87**: 13 of 15 answerable cases. Neither miss is an invented answer.

- **g07** ("Can I take 13.6 V from the Aux connector ...?") declines. The answer is pin 20 of the 25-row Aux table, which Day 2 split into four chunks. Search returned the first two pieces, not the one with pin 20, so Gemini said the sources don't cover it. Retrieval scored this question as a hit, because the section matched; only the eval shows the right *row* was missing.
- **g10** ("I swapped the modem module ...") answers, but from three work orders: "replaced the Modem FRU, then aligned the reference oscillator". The advice is right, but the golden set expects the manual (section 10.3), so it counts as a miss. That's the same miss as in Day 2's retrieval eval.

### Latency

Recorded and fake answers take milliseconds. A live call to `gemini-3.5-flash-lite` takes about a second. The client timeout is 20 s, with one visible retry on a rate limit or server error, never the SDK's silent retries.

### Caching, a preview

A repeated question costs the same tokens every time. Day 4 puts a **Redis semantic cache** in front of `diagnose_with`: a question with the same meaning, against the same index version, gets the stored answer with no model call. Recordings are already a kind of cache, but they need the exact same prompt. A semantic cache matches by meaning.

> **Coming from C#:** The eval gate is like a code-coverage threshold in CI (coverlet's `/p:Threshold=80`) or a performance-budget test: a number that must not drop. Recordings are the test doubles that make it repeatable.
> **Where it breaks:** Coverage is exact. An eval score is a sample of 20 questions: one case moves `answerable_accuracy` by 0.07. Treat a small change as a reason to read the report line by line, not as proof. Real projects grow their golden set to hundreds of cases.

## See it

Any time, run this as `scratch.py` in `start/`:

```python
from langchain_core.messages import HumanMessage

from app.config import get_settings
from app.services.llm import cost_usd
from app.services.recordings import recording_key

settings = get_settings()
print(f"${cost_usd(1925, 402, settings):.7f}")       # g01: input, output tokens
print(f"${cost_usd(1925, 402, settings) * 10_000:.2f} per 10,000 requests")
a = recording_key("gemini-3.5-flash-lite", [HumanMessage('score="0.71"')])
b = recording_key("gemini-3.5-flash-lite", [HumanMessage('score="0.7149"')])
print(a, b, a == b)
```

```text
$0.0015825
$15.83 per 10,000 requests
3e37568885da5a82fbacde72 8ecdbaac413598a92450d6f0 False
```

g01's real answer is estimated at about a sixth of a cent, and more than half of that is its 402 output tokens. And two prompts that differ only in how a score is printed get different recording keys, which is why `format_context` must be exact.

## Try it

1. Open the g03 recording (search `../../../data/recordings/rag/` for `"label": "g03"`). Find `"output_tokens"`: how close is it to the 1024 cap?
2. Work out the estimated cost of 1,000 technicians asking 20 questions a day for a month (22 working days), at about $0.0011 per request. (About $490.)
3. Which golden questions would get cheaper with `FIELDASSIST_RAG_TOP_K=3`? Which might start to fail? (Fewer sources: less input, but maybe the right chunk is gone. Changing it also changes every prompt, so recorded mode would miss everywhere.)

## Watch out

- **Reading 0.87 as "87% correct for users".** It's 13 of 15 golden questions. The two misses are a safe decline and a right answer from the wrong kind of source, not invented answers.
- **Running the eval live "to be sure".** In `gemini` mode `make eval` makes 20 paid calls, and the words differ each run. Use recordings in CI.
- **Quoting the cost as a fact.** Prices change and token counts vary. Say "estimated".
- **Changing `max_output_tokens` without measuring.** Look at the real `output_tokens` of live answers first, as we did before raising the cap to 1024. Too low, and long answers decline; the cap itself costs nothing.

## Recap

- An eval scores the whole assistant on a golden set: answerable (with the right source), declines, injection.
- `make eval` exits with 1 below the gate, and the same eval runs as a CI test.
- Recordings make it real, free and repeatable. The fake fails the gate; live calls cost money and vary.
- About 2180 tokens per request, 91% of them input but only half the cost; about $0.0011 per request, estimated.
- The misses are g07 (a table row that wasn't retrieved) and g10 (the right advice, but from work orders). A cut-off answer declines safely, which is why the cap is 1024 tokens.

**Next:** [Lab 3.4: Eval harness](../labs/lab-3-4-eval-harness/README.md)
