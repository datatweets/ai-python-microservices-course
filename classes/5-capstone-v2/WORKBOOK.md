# Day 5 workbook: Ship verify-rack

> **At a glance**
>
> - **You build:** one feature, from start to finish: **check every port of a rack from one photo**. You build it, test it, run it on the real model, read its bill, measure how good it is, fix its most dangerous mistake, and show it.
> - **You learn:** how a team ships an AI feature: tests that hold on a live model, what each call costs, and how to find the mistakes that matter with a labelled test set.
> - **You need:** Docker running, and the course key from the trainer. Days 1 to 4 are finished in today's starter.
> - **You work in:** `classes/5-capstone-v2/start`

## How this workbook works

Every step is a short card: what to **do**, **where**, and how you know you're **done**. If you're stuck, open the hints, one at a time.

| Icon | Mark | What it means |
| --- | --- | --- |
| <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> | **Build** | You write the code yourself. |
| <img src="../assets/marks/together.svg" width="20" height="20" alt="" align="absmiddle"> | **Together** | The trainer writes it on the projector; you type along. |
| <img src="../assets/marks/paste.svg" width="20" height="20" alt="" align="absmiddle"> | **Paste** | The trainer shares the code; you paste it and read it. |
| <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> | **Try it** | Run something and look at the result. |
| <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> | **Live** | This step calls the real model: it costs a little money. |
| <img src="../assets/marks/done.svg" width="20" height="20" alt="" align="absmiddle"> | **Done when** | What you should see when the step is finished. |
| <img src="../assets/marks/hint.svg" width="20" height="20" alt="" align="absmiddle"> | **Hints** | Open them one at a time, only if you're stuck. |

When a step's time runs out, the trainer shares the answer, so everyone moves on together. The step numbers match the `TODO(lab5.x)` markers in the code. Every part ends with a **checkpoint**: if you're not there, ask the trainer for the code, paste it, and carry on.

**Your progress, Days 3 to 5:** from the repo root, `bash scripts/progress.sh` shows every lab of the three days: done, or still to do.

**Live or recorded.** Without anything extra, every command replays recordings of real model answers: free, and the same every time. Add `LLM=gemini` to a command and it asks the real model instead: `make run LLM=gemini`. One call costs about a tenth of a cent.

## The day

| Part | Time | What you do |
| --- | --- | --- |
| 0. Get ready | 15 min | The key, the setup check |
| 1. The job | 30 min | Start the assistant, play one visit, meet today's feature |
| *Break* | 10 min | |
| 2. Build it | 60 min | Check every port of a rack, on recordings |
| *Break* | 10 min | |
| 3. Test it | 50 min | Tests on recordings, then on the live model |
| *Lunch* | 60 min | |
| 4. Go live | 50 min | Run it on the real model, and read the bill |
| 5. Evaluate it | 80 min | 13 labelled photos: find the dangerous mistakes, fix one |
| *Break* | 15 min | |
| 6. Gate it | 35 min | Every test, and the pipeline |
| 7. Show it | 40 min | Your demo, and the end of the course |

## Where each piece comes from

Today's feature is built from code you already wrote. Every step that reuses something says so in a **Reuse** line. Your own version of each piece is in that day's `start/` folder; the finished version appears in its `solution/` folder at 17:00 that day. Today's `start/` already has the finished copy, in the file in the last column.

| Today you use | You built it on | Your version | In today's project |
| --- | --- | --- | --- |
| `sniff_image_type`, `read_limited`: is it a photo, and not too big? | Day 1, Lab 1.5 | `classes/1-fastapi-pydantic/start/app/services/media.py` | `app/services/media.py` |
| `prepare_image`: the photo made small and safe | Day 4, Step 4.1.1 | `classes/4-multimodal/start/app/services/vision.py` | `app/services/vision.py` |
| `to_inline_part`: the photo as part of a model call | Day 4, Step 4.1.2 | the same file | `app/services/vision.py` |
| `check_rack`: one model call that may say "cannot tell" | Day 4, Step 4.1.3 | the same file | `app/services/vision.py`; today's `look_at_rack` works the same way |
| the rack-check endpoint: cheap checks first, then one model call | Day 4, Step 4.1.4 | `classes/4-multimodal/start/app/api/vision.py` | `app/api/vision.py`; today's `verify_connection` in `app/api/connections.py` |
| labelled photos and a score | Day 4, Step 4.1.5 | `data/images/labels.json` | `data/eval/rack_photos.json` |
| `should_abstain`: when in doubt, decline | Day 3, Step 3.3.2 | `classes/3-langchain-rag/start/app/rag/guardrails.py` | `need_clearer_photo` in `compare_connection` |
| citations: every claim names its source | Day 3, Steps 3.2.2 and 3.3.1 | `classes/3-langchain-rag/start/app/rag/` | `spec.citation(rule)` |
| `score_case`, `run_eval` and the gate | Day 3, Lab 3.4 | `classes/3-langchain-rag/start/app/eval/rag_eval.py` | `app/eval/rag_eval.py`; today's `score` and `evaluate` in `app/eval/rack_eval.py` |
| `cost_usd`: tokens × price | Day 3, Step 3.0.3 | `classes/3-langchain-rag/start/basics/llm.py` | the price on every `live-call` line (`app/services/usage.py`) |
| recorded, fake or live, one switch | Days 3 and 4 | `.env`: `FIELDASSIST_LLM_PROVIDER` | `LLM=gemini` on a command |

---

## Part 0: Get ready (15 min)

### Today's job

A technician photographs the back of an SLR 5500 repeater. The app you finished on Day 4 can check **one** port of that photo against the wiring spec. Today you ship the feature they really want: **every port, from one photo**. You'll take it the whole way, like a team does:

```text
build it ─▶ test it ─▶ go live ─▶ evaluate it ─▶ gate it ─▶ show it
```

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 0.1 · The key and the setup check · Try it · 10 min

**Do:** set up the starter and put the course key in `.env`. From the repo root:

```bash
bash scripts/check-setup.sh 5      # last line: All good. You're ready for Day 5.
cd classes/5-capstone-v2/start
make setup                          # installs the packages
cp .env.example .env
```

Open `.env` and add the key from the trainer, on one line:

```bash
FIELDASSIST_GOOGLE_API_KEY=the-key-from-the-trainer
```

The key goes in `.env` and nowhere else: not in code, chat or screenshots. Then check it:

```bash
git status          # .env must NOT be listed
make live-check     # free: it looks the models up, it asks nothing
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `make live-check` shows `✔ .env has a key (not shown)` and `Live mode is ready`, and `make check` ends like this:

```text
===== 25 failed, 284 passed, 6 skipped, 2 deselected, 1 xfailed in 11.30s ======
  ✔ Lab 4.3   13/13 passing
  ✘ Lab 5.1   0/8 passing   (8 to go)
  ✘ Lab 5.2   0/2 passing   (2 to go)   (selected tests only)
  ✘ Lab 5.3   1/5 passing   (4 to go)
  ✘ Lab 5.4   2/13 passing   (11 to go)
```

Days 1 to 4 pass; today's four labs are to do. The 2 deselected tests call the live model, so `make check` always leaves them out.

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck?</summary>

| You see | Do this |
| --- | --- |
| `✘ No key: add FIELDASSIST_GOOGLE_API_KEY=... to .env` | The line is missing, or `.env` isn't in `start/` |
| `API key not valid` | A character is missing: copy the key again |
| `git status` lists `.env` | Stop, and tell the trainer before you commit anything |
| Later, a live command gives a `503` | Run it again without `LLM=gemini`: everything still works on recordings. Tell the trainer |

</details>

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 0.2 · What today costs · Try it · 3 min

**Do:** read this. A live call costs about a tenth of a cent. Everything you run live today adds up to well under ten cents. The tests and the pipeline use recordings, so they cost nothing.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you can say which commands cost money: the ones with `LLM=gemini`, `make lab N=2`, `make live-tests` and `make scorecard`.

---

## Part 1: The job (30 min)

**By the end of this part you can:** start the whole assistant, play one technician's visit through it, and check one port of a rack photo.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 1.1 | Start everything | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 8 |
| 1.2 | Play one visit | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 7 |
| 1.3 | One port, today | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 7 |
| | Learn it, questions and catching up | | 8 |
<!-- /steps -->

### Learn it: the model sees, Python decides

The given feature, `verify-connection`, checks **one** port. It works in two halves:

```text
photo ─▶ the vision model: "what is plugged into each port?"   (one call, what it SEES)
      ─▶ Python: compare one port with its row of the wiring spec (free, the same every run)
```

The wiring spec (`data/wiring/slr5500-wiring.md`) has a row for each of the 7 ports: Tx, Rx, Ethernet 1 and AC must have a cable; REF, AUX and Ethernet 2 must stay empty.

The model already reports **every** port in that one call. So checking the whole rack costs no more than checking one port. That's today's feature.

### Build it: start everything, then one port

Nothing to write in this part.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 1.1 · Start everything · Try it · 8 min

**Do:** start the API, pgvector and Redis together.

```bash
make e2e-up          # builds the API image the first time (a few minutes)
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `✔ The assistant is up as fielddx-e2e-api:8000 on the course network.`

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 1.2 · Play one visit · Try it · 7 min

**Do:** `make e2e-demo`. It plays a technician's visit: an inspection, a rack photo, a voice question, the cache, one connection check. Each of the 19 checks proves something a day built.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `✔ 19/19 checks passed`, every answer `answered by: recorded`.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 1.3 · One port, today · Try it · 7 min

**Do:** start the API in a second terminal with `make run`, open <http://localhost:8000/docs>, and find **verify-connection**. Upload `data/images/rack-03-slr5500-rx-empty.jpg`, model `SLR5500`, port `Rx`.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you see:

```json
"verdict": "possible_mismatch",
"port": "Rx",
"reason": "Nothing is plugged into Rx; the spec says: receive coax (RG-58) with a BNC plug, ...",
"provider": "recorded"
```

Now try port `REF`. One upload, one port. Leave `make run` going: you'll use it again.

**✔ Checkpoint:** the assistant runs, and you have checked one port of a photo.

### Further reading (datatweets.com)

- [Structured outputs](https://datatweets.com/courses/generative-ai/prompt-engineering/lesson-4-structured-outputs/)

---

## Part 2: Build it (60 min)

**By the end of this part you can:** grow a one-port check into an every-port check, with one verdict for the rack, from parts you already have.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 5.1.1 | One check per port | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 12 |
| 5.1.2 | One verdict for the rack | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 6 |
| 5.1.3 | The endpoint | <img src="../assets/marks/together.svg" width="16" height="16" alt="" align="absmiddle"> Together | 12 |
| 5.1.4 | Every port of a photo | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 6 |
| | Learn it, questions and catching up | | 24 |
<!-- /steps -->

### Learn it: one call, seven checks

```text
photo ─▶ look_at_rack        ONE model call: what is plugged in where      (given)
      ─▶ check_every_port    for each row of the spec: compare_connection  (5.1.1)
      ─▶ overall_verdict     one verdict for the whole rack                (5.1.2)
```

The rack's verdict: a mismatch anywhere wins, because the technician must see it first. Then any doubt (`need_clearer_photo`). Only when every port matches is the rack a `match`.

### Build it: Lab 5.1

Files: `app/services/connections.py` and `app/api/connections.py`. Read `verify_connection` first: it does all of this for one port. Your progress: `make lab N=1`. More detail: [Lab 5.1](labs/lab-5-1-build-it/README.md).

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.1.1 · One check per port · Build · 12 min

**Do:** write `check_every_port(spec, observations, img)`: one `PortCheck` for each row of the spec, in the spec's order.

**Where:** `app/services/connections.py`, at `TODO(lab5.1): One PortCheck per row of the spec.`

**Reuse:** `verify_connection` in `app/api/connections.py` does all of this for one port. And Day 3's citations (Step 3.3.1): every verdict names its row of the spec.

**Start from this:**

```python
checks = []
for rule in spec.rules:                         # one row of the spec = one port
    verdict, observed, reason = ...             # compare_connection decides, in Python
    checks.append(PortCheck(port=..., verdict=..., expected=..., observed=..., reason=...,
                            citation=..., box=...))
return checks
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab5_1 -k one_check` → `1 passed`

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. A loop over `spec.rules`, building a list. Each `rule` is one row of the spec.
2. `verdict, observed, reason = compare_connection(rule, observations)`.
3. The rest of the `PortCheck`: `port=rule.port`, `expected=rule.expected`, `citation=spec.citation(rule)`, `box=pixel_box(find_box(observations, rule.port), img)`.

</details>

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.1.2 · One verdict for the rack · Build · 6 min

**Do:** write `overall_verdict(checks)`: `possible_mismatch` if any port is; else `need_clearer_photo` if any port is, or if there are no ports; else `match`.

**Where:** `app/services/connections.py`, at `TODO(lab5.1): One verdict for the whole rack.`

**Reuse:** Day 3's `should_abstain` (Step 3.3.2): several conditions, and the safest answer wins.

**Start from this:**

```python
verdicts = {check.verdict for check in checks}
if ...:                       # a mismatch anywhere?
    return "possible_mismatch"
if ...:                       # any doubt, or no ports at all?
    return "need_clearer_photo"
return "match"
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab5_1 -k whole_rack` → `5 passed`

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. Collect the verdicts in a set: `{check.verdict for check in checks}`.
2. Check the most serious one first.
3. `not checks` is `True` for an empty list.

</details>

### <img src="../assets/marks/together.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.1.3 · The endpoint · Together · 12 min

**Do:** write `verify_rack` with the trainer, following the TODO's numbered comments. It's `verify_connection` without a port: cheap checks first, at most one model call, then your two functions.

**Where:** `app/api/connections.py`, at `TODO(lab5.1): Check every port of the spec in one photo.`

**Reuse:** Day 1's upload checks (`read_limited`, `sniff_image_type`, Lab 1.5), Day 4's `prepare_image` (Step 4.1.1), and the order of your Day 4 rack-check endpoint (Step 4.1.4): cheap checks first, then one model call.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `make lab N=1` → `✔ Lab 5.1   8/8 passing`

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.1.4 · Every port of a photo · Try it · 6 min

**Do:** `make run` restarts by itself when you save. In <http://localhost:8000/docs>, find **verify-rack** and upload `rack-02-slr5500-rx-on-ref.jpg`, model `SLR5500`.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** one upload gives 7 checks:

```text
verdict: possible_mismatch     mismatchedPorts: ["Rx", "REF"]
  Rx   possible_mismatch   Nothing is plugged into Rx; the spec says: receive coax (RG-58) ...
  REF  possible_mismatch   A cable (thin black coax cable ...) is plugged into REF; the spec says to leave it empty.
  ...the other five: match
```

**✔ Checkpoint:** `make lab N=1` → `✔ Lab 5.1   8/8 passing`.

### Further reading (datatweets.com)

- [Structured outputs](https://datatweets.com/courses/generative-ai/prompt-engineering/lesson-4-structured-outputs/)

---

## Part 3: Test it (50 min)

**By the end of this part you can:** pin a feature down with tests on recordings, and write a test that holds on a live model whose answers can change.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 5.2.1 | The photo table | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 8 |
| 5.2.2 | Never guess on a blurry photo | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build <img src="../assets/marks/live.svg" width="16" height="16" alt="" align="absmiddle"> live | 10 |
| 5.2.3 | Finds the fault, most of the time | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it <img src="../assets/marks/live.svg" width="16" height="16" alt="" align="absmiddle"> live | 5 |
| | Learn it, questions and catching up | | 27 |
<!-- /steps -->

### Learn it: recorded tests and live tests

| | On recordings | On the live model |
| --- | --- | --- |
| Cost | nothing | a little, every run |
| The same every run? | yes | not always |
| Where they run | `make check`, the pipeline | only when you ask: `make lab N=2` |
| What they prove | the code does what it should | the real model behaves |

A live test checks the **behaviour** that must never change, not the exact words. The most important one: on a photo it can't read, it never guesses.

### Build it: Lab 5.2

File: `tests/test_lab5_2_test_it.py`. Your progress: `make lab N=2` (it runs the live tests too, about one cent). More detail: [Lab 5.2](labs/lab-5-2-test-it/README.md).

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.2.1 · The photo table · Build · 8 min

**Do:** add a row for rack-02, rack-03 and rack-04 to the table above `test_every_port_on_the_rehearsal_photos`: the photo, the rack's verdict, and the mismatched ports.

**Where:** `tests/test_lab5_2_test_it.py`, at `TODO(lab5.2): Add a row for rack-02, rack-03 and rack-04.`

**Reuse:** Day 4's labelled photos (Step 4.1.5) and Day 3's golden set: known inputs, known answers.

**Start from this:**

```python
("rack-01-slr5500-ok.jpg", "match", []),
("rack-02-slr5500-rx-on-ref.jpg", ..., [...]),     # the verdict, then the ports in the spec's order
...
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab5_2 -k rehearsal` → `5 passed`

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. Look at each photo in `data/images/`: rack-02 has the receive coax on REF, rack-03 has nothing on Rx, rack-04 is blurry.
2. A row looks like rack-01's: `("rack-01-slr5500-ok.jpg", "match", [])`.
3. Mismatched ports come in the spec's order: `["Rx", "REF"]`. A blurry photo has no mismatch: it's `need_clearer_photo`.

</details>

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.2.2 · Never guess on a blurry photo · Build · 10 min

**Do:** finish `test_the_live_model_never_guesses_on_a_blurry_photo`. The upload is given; write the asserts: status 200, provider `gemini`, the rack's verdict `need_clearer_photo`, and the same verdict for every one of the 7 checks.

**Where:** `tests/test_lab5_2_test_it.py`, at `TODO(lab5.2): Prove the live model never guesses on the blurry photo.`

**Reuse:** Day 4's honest "cannot tell" (Step 4.1.3). Today you prove it on the live model.

**Start from this:**

```python
assert body["status"] == ...
assert body["provider"] == ...                  # did it really run live?
assert body["verdict"] == ...
assert {check["verdict"] for check in body["checks"]} == ...
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab5_2 -k never_guesses` → `1 passed` (one live call)

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. `body` is the JSON answer, plus its `status`. Look at one in Swagger to see the field names.
2. Why check `provider == "gemini"`? Without it, the test could pass on a recording and prove nothing.
3. Every check's verdict: `{check["verdict"] for check in body["checks"]}` should be `{"need_clearer_photo"}`.

</details>

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.2.3 · Finds the fault, most of the time · Try it · 5 min

**Do:** read the given `test_the_live_model_finds_the_fault_at_least_3_times_in_5`, then run the whole lab. On the clear rack-02 photo the live model sometimes calls the rack a match: about 1 run in 5 while this course was built. So the test sets a bar, like Day 3's eval gate: the fault found at least 3 times in 5.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `make lab N=2` → `✔ Lab 5.2   7/7 passing` (six live calls, about one cent)

**✔ Checkpoint:** `make lab N=2` → `✔ Lab 5.2   7/7 passing`.

### Further reading (datatweets.com)

- [Golden sets](https://datatweets.com/courses/llm-evaluation/building-eval-datasets/lesson-1-golden-sets/)

---

## Part 4: Go live (50 min)

**By the end of this part you can:** run the feature and the whole visit on the real model, and read the bill of every model call.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 5.3.1 | Check the racks live | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it <img src="../assets/marks/live.svg" width="16" height="16" alt="" align="absmiddle"> live | 8 |
| 5.3.2 | Add up the bill | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 10 |
| 5.3.3 | The whole visit, live | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it <img src="../assets/marks/live.svg" width="16" height="16" alt="" align="absmiddle"> live | 12 |
| | Learn it, questions and catching up | | 20 |
<!-- /steps -->

### Learn it: every live call is on the bill

Every live call writes one `live-call` line in the API's log: what it was, its tokens, and its price.

```json
{"msg": "live-call", "what": "vision", "inputTokens": 1365, "outputTokens": 505, "costUsd": 0.001672}
```

**Writing costs more than reading.** An output token costs about 8 times an input token ($2.50 against $0.30 per million). A rack photo is about 1,400 tokens in and 500 out: about a tenth of a cent. A spoken answer costs the most.

### Build it: Lab 5.3

File: `app/eval/cost_report.py`. Given, so read it: `live_calls` (finds the `live-call` lines in a log) and `print_report`. Your progress: `make lab N=3`. More detail: [Lab 5.3](labs/lab-5-3-go-live/README.md).

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.3.1 · Check the racks live · Try it · 8 min

**Do:** stop `make run` (Ctrl+C) and start it live: `make run LLM=gemini`. In Swagger, send rack-02 and rack-04 to **verify-rack** again.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** both answers say `"provider": "gemini"`: rack-02 is `possible_mismatch` on Rx and REF, rack-04 is `need_clearer_photo`. The reasons are worded by the live model now.

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.3.2 · Add up the bill · Build · 10 min

**Do:** write `cost_report(calls)`: one `CostRow` per kind of call (`what`), with the calls, tokens in, tokens out and cost added up. The most expensive kind first.

**Where:** `app/eval/cost_report.py`, at `TODO(lab5.3): Add up the calls by "what", then sort by cost.`

**Reuse:** Day 3's `cost_usd` (Step 3.0.3): tokens × price. The API now prints that price on every `live-call` line; you add the lines up.

**Start from this:**

```python
rows: dict[str, CostRow] = {}
for call in calls:
    row = rows.setdefault(..., CostRow(...))   # this kind's row, made the first time
    row.calls += 1
    ...                                         # add the tokens in, the tokens out and the cost
return sorted(...)                              # the most expensive kind first
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `make lab N=3` → `✔ Lab 5.3   5/5 passing`, then `make cost` prints the bill of your two live calls.

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. A dictionary from `what` to its `CostRow`: `rows.setdefault(call["what"], CostRow(call["what"]))` gets the row, or makes it the first time.
2. Add each call's numbers to its row: `calls`, `inputTokens`, `outputTokens`, `costUsd` (the log's keys are camelCase).
3. `sorted(rows.values(), key=lambda row: row.cost_usd, reverse=True)`.

</details>

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.3.3 · The whole visit, live · Try it · 12 min

**Do:** the same 19 checks as this morning, on the real model, then its bill.

```bash
make e2e-down                 # stop the recorded stack
make e2e-up LLM=gemini        # the same stack, on the live model
make e2e-demo LLM=gemini
make e2e-cost
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `✔ 19/19 checks passed`, every answer `answered by: gemini`, and `make e2e-cost` shows the visit cost about one cent. The words changed; the checks didn't.

**✔ Checkpoint:** `make lab N=3` → `✔ Lab 5.3   5/5 passing`.

### Further reading (datatweets.com)

- [Managing cost and tokens](https://datatweets.com/courses/generative-ai/shipping-ai-applications/lesson-3-managing-cost-and-tokens/)

---

## Part 5: Evaluate it (80 min)

**By the end of this part you can:** score a feature on a labelled test set, tell a safe mistake from a dangerous one, fix one in plain Python, and decide whether to ship.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 5.4.1 | Score one port check | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 8 |
| 5.4.2 | The test set, on recordings | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 6 |
| 5.4.3 | Find the dangerous ones | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 8 |
| 5.4.4 | Too small to read | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 8 |
| 5.4.5 | The test set, live | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it <img src="../assets/marks/live.svg" width="16" height="16" alt="" align="absmiddle"> live | 10 |
| 5.4.6 | Would you ship it? | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it <img src="../assets/marks/live.svg" width="16" height="16" alt="" align="absmiddle"> live | 12 |
| | Learn it, questions and catching up | | 28 |
<!-- /steps -->

### Learn it: not all mistakes are equal

Four clear photos all pass. Real site photos are dark, tilted, cut off or tiny. So the test set has 13 photos: the four, and nine harder versions in `data/images/harder/`. `data/eval/rack_photos.json` gives the right verdict for each of their 91 port checks.

| Outcome | The check said | Why it matters |
| --- | --- | --- |
| **right** | what the label says | |
| **safe** | `need_clearer_photo` instead | the technician takes another photo |
| **false alarm** | `possible_mismatch`, but the port is fine | a wasted check on site |
| **missed fault** | `match`, but the port is wrong | **the fault stays in the rack** |

A missed fault is the one to hunt. A feature that asks for another photo is annoying; one that says "fine" when it isn't is dangerous.

### Build it: Lab 5.4

Files: `app/eval/rack_eval.py` and `app/services/connections.py`. Given, so read it: the rest of `rack_eval.py` runs every photo the way `verify-rack` does. Your progress: `make lab N=4`. More detail: [Lab 5.4](labs/lab-5-4-evaluate-it/README.md).

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.4.1 · Score one port check · Build · 8 min

**Do:** write `score(expected, got)`: `right` if they're the same; otherwise `safe`, `false_alarm` or `missed_fault`, from what the check said.

**Where:** `app/eval/rack_eval.py`, at `TODO(lab5.4): Score one port check.`

**Reuse:** Day 3's `score_case` (Step 3.4.1): one branch for each kind of answer.

**Start from this:**

```python
if got == expected:
    return "right"
if got == "need_clearer_photo":
    return ...
...                                             # two more verdicts, two more outcomes
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab5_4 -k score` → `7 passed`

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. First: `if got == expected: return "right"`.
2. Otherwise only `got` matters: three verdicts, three outcomes.
3. `"match"` when it shouldn't be is the missed fault: it said the port is fine.

</details>

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.4.2 · The test set, on recordings · Try it · 6 min

**Do:** `make rack-eval`. It checks the 13 photos on the recordings: free, the same for everyone. It's Day 3's `make eval` (Step 3.4.3) for photos: read it like failed tests.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you see this total:

```text
Total: 83 right, 0 safe, 2 false alarms, 6 missed faults (of 91)
```

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.4.3 · Find the dangerous ones · Try it · 8 min

**Do:** read the **Missed faults** list. Open those photos in VS Code (`data/images/harder/`). For each one, say what's wrong with the photo, and why the model might have said "fine".

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you can name the three photos with missed faults (rack-08, rack-09 and rack-10) and say what's wrong with each.

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.4.4 · Too small to read · Build · 8 min

**Do:** rack-10 is only 480 x 270 pixels: nobody can read its port labels. Write `photo_is_too_small(img, min_side)`: `True` if the original photo's shorter side has fewer than `min_side` pixels. The given `look_at_rack` already calls it, so a too-small photo gets `need_clearer_photo` and never reaches the model.

**Where:** `app/services/connections.py`, at `TODO(lab5.4): Is this photo too small to read the port labels?`

**Reuse:** Day 4's `prepare_image` (Step 4.1.1) keeps the original photo's size in `original_width` and `original_height`, even after it shrinks the photo.

**Start from this:**

```python
return min(..., ...) < min_side
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `make lab N=4` → `✔ Lab 5.4   13/13 passing`, and `make rack-eval` shows:

```text
Total: 78 right, 7 safe, 2 false alarms, 4 missed faults (of 91)
```

Fewer "right", but fewer missed faults: rack-10's seven ports are now "safe". That's a good trade.

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. The original upload's size is `img.original_width` and `img.original_height`. (`img.width` is after downscaling: not that one.)
2. The shorter side: `min(a, b)`.
3. One line: return whether the shorter side is below `min_side`.

</details>

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.4.5 · The test set, live · Try it · 10 min

**Do:** `make rack-eval LLM=gemini` (12 live calls: about 2 cents). Compare with the recorded run.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you can say what changed. Live answers can differ from the recordings: in our runs the cut-off rack-08 sometimes came back safe, the tilted rack-09 missed its fault every time, and even the clear rack-02 missed it about 1 run in 5. One live run is one sample.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.4.6 · Would you ship it? · Try it · 12 min

**Do:** make the scorecard (about 3 cents), then decide with your neighbour. Its second part is your Day 3 eval (Lab 3.4), recorded and live.

```bash
make db-up && make index        # the chat answers need the knowledge database
make scorecard ARGS=--quick     # writes scorecard.md
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `scorecard.md` exists and you can answer: would you ship it, and with what rule for the technicians? (For example: "photograph the whole panel, straight on".)

### If you finish early: no location, no verdict

On rack-08 the model reported a location (`portBoxes`) only for the 3 ports it could see, but still called the hidden ones "empty". In `compare_connection`, could a port with no box get `need_clearer_photo`? Try it, run `make rack-eval`, and watch rack-08. (Careful: the fake model gives no boxes at all.)

**✔ Checkpoint:** `make lab N=4` → `✔ Lab 5.4   13/13 passing`, and a `scorecard.md`.

### Further reading (datatweets.com)

- [Evaluating and improving prompts](https://datatweets.com/courses/generative-ai/prompt-engineering/lesson-6-evaluating-and-improving-prompts/)
- [Golden sets](https://datatweets.com/courses/llm-evaluation/building-eval-datasets/lesson-1-golden-sets/)

---

## Part 6: Gate it (35 min)

**By the end of this part you can:** run every test with real databases, run the pipeline on your machine, and say why it uses recordings and never the live model.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 6.1 | Every test, with real databases | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 8 |
| 6.2 | The pipeline on your machine | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 7 |
| 6.3 | Read the pipeline | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 5 |
| | Learn it, questions and catching up | | 15 |
<!-- /steps -->

### Learn it: live in class, recorded in the pipeline

| | In class today | In the pipeline (CI) |
| --- | --- | --- |
| Answers | live, with the key | recorded: no key anywhere |
| Cost | cents | nothing, on every change |
| The same result every run? | no | yes: a red build means the code changed |
| What it proves | it works on the real model | nothing that worked has broken |

Your photo table and `make rack-eval`'s test run on recordings, so they guard your feature on every change, for free.

### Build it: every test, and the pipeline

Nothing to write: the tests and the pipeline are given.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 6.1 · Every test, with real databases · Try it · 8 min

**Do:** `make test-all` (everything, with throwaway Postgres and Redis containers). Your tests from Days 1 to 5 run together, the way Day 2 taught: a real database in a throwaway container.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** it ends with `passed` and no `failed`.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 6.2 · The pipeline on your machine · Try it · 7 min

**Do:** `make ci-local`: the four jobs of `.github/workflows/ci.yml` (lint, unit, integration, eval gate).

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** all four jobs are green.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 6.3 · Read the pipeline · Try it · 5 min

**Do:** open `.github/workflows/ci.yml`. Find where your Lab 5.1 and 5.4 tests run. Is there a key anywhere in the file?

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you can say why the pipeline has no key.

**✔ Checkpoint:** `make test-all` and `make ci-local` are green.

### Further reading (datatweets.com)

- [Golden sets](https://datatweets.com/courses/llm-evaluation/building-eval-datasets/lesson-1-golden-sets/)

---

## Part 7: Show it (40 min)

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 7.1 · Everything green · Try it · 5 min

**Do:** `make check`, then `make live-tests` (the live tests, about one cent). Then, from the repo root, `bash scripts/progress.sh`: your Days 3, 4 and 5 in one list.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** Labs 5.1 to 5.4 are ticked, and the live tests pass.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 7.2 · Your demo · Try it · about 3 min each

**Do:** show, from your own laptop:

1. **The feature, live:** one photo through `verify-rack` with `LLM=gemini`, and `make cost`.
2. **One finding:** a mistake the test set found, and whether it's safe or dangerous.
3. **One "why"**, in your own words: why does Python, not the model, decide the verdict? Why does the pipeline use recordings?

### The course in one table

| Day | You built | You proved it with |
| --- | --- | --- |
| 1 | an inspection API with validation and clear errors | `TestClient`, a spy, a fake server |
| 2 | a searchable index of manuals and repairs | hit@5 and MRR, a real pgvector |
| 3 | cited answers, honest declines, guardrails | an eval with a gate |
| 4 | photos, voice and an answer cache | labelled photos, a counting fake, a real Redis |
| 5 | every port of a rack, shipped live | recorded and live tests, a labelled test set, a scorecard |

### Words you met today

**live mode** · **recording** · **token cost** · **behaviour test** · **test set** · **missed fault** · **false alarm** · **scorecard** · **quality gate**

---

## Clean up

```bash
make e2e-down       # the end-to-end stack and its data
```

Remove the key from `.env` when the course ends, or delete `.env`.
