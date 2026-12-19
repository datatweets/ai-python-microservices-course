# Lab 5.3: Go live

**Goal:** run `verify-rack` and the whole technician's visit on the real model, and add up the bill of every live call · **Time:** 40 min · **File you'll edit:** `app/eval/cost_report.py`

## What you'll build

`make cost`: the bill of the live calls in `api.log`, by kind, the most expensive first.

```text
what        calls   tokens in   tokens out      cost
vision          2        2730          537   $0.0022
```

Every live call writes one JSON line to the log (`app/services/usage.py`):

```json
{"msg": "live-call", "what": "vision", "model": "gemini-3.5-flash-lite", "inputTokens": 1365, "outputTokens": 505, "costUsd": 0.001672, "spentUsd": 0.0034}
```

**Writing costs more than reading.** On `gemini-3.5-flash-lite`, a million input tokens cost $0.30 and a million output tokens $2.50: about 8 times more. Spoken answers (`text-to-speech`) cost the most: about $12 per million audio tokens out.

## Before you start

- [ ] Your `.env` has the key, and `make live-check` passes.
- [ ] Read `live_calls` and `print_report` in `app/eval/cost_report.py`: they're given.

## Steps

### <img src="../../../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../../../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> Step 1: Check the racks live

Stop `make run` (Ctrl+C), then `make run LLM=gemini`. In Swagger, send rack-02 and rack-04 to **verify-rack**. Both say `"provider": "gemini"`; the verdicts are the same as on the recordings, the reasons are worded by the live model.

### <img src="../../../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 2: Add up the bill

Find `TODO(lab5.3): Add up the calls by "what", then sort by cost.` One `CostRow` per kind of call: the calls, tokens in, tokens out and cost added up. The most expensive kind first.

<details><summary><img src="../../../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Hint</summary>

`rows.setdefault(call["what"], CostRow(call["what"]))` gets the row for that kind, or makes it the first time: like `TryGetValue` plus `Add` in C#. The log's keys are camelCase: `inputTokens`, `outputTokens`, `costUsd`.
</details>

<img src="../../../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> Check: `make lab N=3` → `✔ Lab 5.3   5/5 passing`, then `make cost`.

### <img src="../../../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../../../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> Step 3: The whole visit, live

```bash
make e2e-down && make e2e-up LLM=gemini
make e2e-demo LLM=gemini      # ✔ 19/19 checks passed, every answer "answered by: gemini"
make e2e-cost                 # one whole visit: about one cent
```

The words change from the recorded run; the 19 checks don't. They test what the assistant does, not what it says.

## Check your work

- [ ] `make lab N=3` → `✔ Lab 5.3   5/5 passing`
- [ ] `make e2e-demo LLM=gemini` → `✔ 19/19 checks passed`, and you can say which call cost the most.

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `"provider": "recorded"` after `make run LLM=gemini` | The old server is still running | Stop it with Ctrl+C, start it again |
| `KeyError: 'input_tokens'` | snake_case keys | The log is camelCase: `inputTokens` |
| The rows come out in name order | Not sorted by cost | `sorted(..., key=lambda row: row.cost_usd, reverse=True)` |
| `answered by: recorded` in the live demo | The stack wasn't restarted with `LLM=gemini` | `make e2e-down && make e2e-up LLM=gemini` |
| `503` with `API key not valid` | The key is wrong, or `.env` is in the wrong folder | Check `start/.env`; run without `LLM=gemini` meanwhile |
