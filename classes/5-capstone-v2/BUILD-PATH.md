# Day 5 build path: Ship verify-rack

> **How this page works.** The [workbook](WORKBOOK.md) is the page to follow today. This page is the short view of its four labs: each split into **nuggets** (one small change, one check, then the next), with the same numbers and marks. Work in `classes/5-capstone-v2/start`, with Docker running and the course key in `.env`.

| Icon | Mark | What you do |
| --- | --- | --- |
| <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> | **Build** | Write it yourself. Hints and Claude Code can help you get there. |
| <img src="../assets/marks/together.svg" width="20" height="20" alt="" align="absmiddle"> | **Together** | The trainer writes it on the projector and explains each line. You type along. |
| <img src="../assets/marks/paste.svg" width="20" height="20" alt="" align="absmiddle"> | **Paste** | The trainer shares the code. Paste it, run the check, then answer the *Explain it back* question. |
| <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> | **Try it** | Run something and look at the result. |
| <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> | **Live** | Calls the real model: a little money, and the answer can change. |

**One feature, four labs, in order.** Each lab builds on the one before: Lab 5.2 tests the endpoint you build in 5.1, and Lab 5.4 evaluates it. Each lab has a **catch-up point**: if you're behind at that minute, ask the trainer for the code of the nuggets you haven't finished, paste it, and carry on with the room. Pasting is never a fail: run the check and make sure you can explain the code.

**Parts 0, 1, 6 and 7 are only in the workbook:** the key and setup, the recorded visit, every test and the pipeline, and your demo.

**Claude Code** is your tutor, not your typist: see [using Claude Code in class](../../reference/claude-code-in-class.md).

**By the end of the day, your app** checks every port of a rack from one photo, is tested on recordings and on the live model, has a bill for every call, and a scorecard on 13 labelled photos.

---

## Lab 5.1: Build it · 45 min

[Full lab](labs/lab-5-1-build-it/README.md) · Files: `app/services/connections.py`, `app/api/connections.py` · Progress: `make lab N=1`

**Catch-up point at minute 21:** be on 5.1.3. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> 5.1.1 One check per port · Build · 12 min

One `PortCheck` for each row of the wiring spec, in the spec's order. `verify_connection` does it for one port: read it first.

- **TODO:** `One PortCheck per row of the spec.` in `app/services/connections.py`
- **Check:** `uv run pytest -m lab5_1 -k one_check` → `1 passed`

**Explain it back:** why loop over `spec.rules` instead of over what the model saw?

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> 5.1.2 One verdict for the rack · Build · 6 min

A mismatch anywhere wins, then any doubt, then `match`.

- **TODO:** `One verdict for the whole rack.` in `app/services/connections.py`
- **Check:** `uv run pytest -m lab5_1 -k whole_rack` → `5 passed`

**Explain it back:** why does a mismatch win over a doubt?

### <img src="../assets/marks/together.svg" width="20" height="20" alt="" align="absmiddle"> 5.1.3 The endpoint · Together · 12 min

`verify_rack` is `verify_connection` without a port: cheap checks first, at most one model call, then your two functions.

- **TODO:** `Check every port of the spec in one photo.` in `app/api/connections.py`
- **Check:** `make lab N=1` → `✔ Lab 5.1   8/8 passing`

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> 5.1.4 Every port of a photo · Try it · 6 min

In Swagger (`make run`, <http://localhost:8000/docs>), send `rack-02-slr5500-rx-on-ref.jpg` to **verify-rack**: one upload, seven checks, Rx and REF flagged.

**Your feature works: every port of a rack, from one photo, on recordings.**

---

## Lab 5.2: Test it · 35 min

[Full lab](labs/lab-5-2-test-it/README.md) · File: `tests/test_lab5_2_test_it.py` · Progress: `make lab N=2` (its live tests: about one cent)

**Catch-up point at minute 11:** be on 5.2.2. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> 5.2.1 The photo table · Build · 8 min

A row for rack-02, rack-03 and rack-04: the photo, the rack's verdict, the mismatched ports. It runs on recordings: free, in `make check` and the pipeline.

- **TODO:** `Add a row for rack-02, rack-03 and rack-04.`
- **Check:** `uv run pytest -m lab5_2 -k rehearsal` → `5 passed`

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> 5.2.2 Never guess on a blurry photo · Build · 10 min

On the live model, the blurry rack-04 gets `need_clearer_photo` on every port. Assert the behaviour, never the words.

- **TODO:** `Prove the live model never guesses on the blurry photo.`
- **Check:** `uv run pytest -m lab5_2 -k never_guesses` → `1 passed`

**Explain it back:** why does a live test assert `provider == "gemini"`?

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> 5.2.3 Finds the fault, most of the time · Try it · 5 min

The given test sends rack-02 five times. The live model sometimes misses the fault, so the test sets a bar: found at least 3 times in 5.

- **Check:** `make lab N=2` → `✔ Lab 5.2   7/7 passing`

**Your feature is tested on recordings and on the live model.**

---

## Lab 5.3: Go live · 40 min

[Full lab](labs/lab-5-3-go-live/README.md) · File: `app/eval/cost_report.py` · Progress: `make lab N=3`

**Catch-up point at minute 11:** be on 5.3.2. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> 5.3.1 Check the racks live · Try it · 8 min

`make run LLM=gemini`, then rack-02 and rack-04 through **verify-rack** in Swagger: `"provider": "gemini"`.

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> 5.3.2 Add up the bill · Build · 10 min

Every live call writes one `live-call` log line. Add them up by kind of call, the most expensive first.

- **TODO:** `Add up the calls by "what", then sort by cost.` in `app/eval/cost_report.py`
- **Check:** `make lab N=3` → `✔ Lab 5.3   5/5 passing`

**Explain it back:** why does an output token cost more than an input token?

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> 5.3.3 The whole visit, live · Try it · 12 min

```bash
make e2e-down && make e2e-up LLM=gemini
make e2e-demo LLM=gemini        # ✔ 19/19 checks passed, "answered by: gemini"
make e2e-cost                   # one whole visit: about one cent
```

**Your feature runs live, and you know what every call costs.**

---

## Lab 5.4: Evaluate it · 60 min

[Full lab](labs/lab-5-4-evaluate-it/README.md) · Files: `app/eval/rack_eval.py`, `app/services/connections.py` · Progress: `make lab N=4`

**Catch-up point at minute 25:** be on 5.4.4. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> 5.4.1 Score one port check · Build · 8 min

`right`, `safe`, `false_alarm` or `missed_fault`, from the label and what the check said.

- **TODO:** `Score one port check.` in `app/eval/rack_eval.py`
- **Check:** `uv run pytest -m lab5_4 -k score` → `7 passed`

**Explain it back:** why is a missed fault worse than a false alarm?

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> 5.4.2 The test set, on recordings · Try it · 6 min

`make rack-eval` → `83 right, 0 safe, 2 false alarms, 6 missed faults (of 91)`.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> 5.4.3 Find the dangerous ones · Try it · 8 min

Open the photos with missed faults (rack-08, rack-09, rack-10) and say what's wrong with each.

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> 5.4.4 Too small to read · Build · 8 min

A photo whose shorter side is under 600 pixels gets `need_clearer_photo`, without a model call.

- **TODO:** `Is this photo too small to read the port labels?` in `app/services/connections.py`
- **Check:** `make lab N=4` → `✔ Lab 5.4   13/13 passing`, and `make rack-eval` → `4 missed faults`

**Explain it back:** "right" went down from 83 to 78. Why is the fix still better?

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> 5.4.5 The test set, live · Try it · 10 min

`make rack-eval LLM=gemini`: 12 live calls, about 2 cents. What changed from the recordings?

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> 5.4.6 Would you ship it? · Try it · 12 min

`make db-up && make index`, then `make scorecard ARGS=--quick` (about 3 cents). Read `scorecard.md`: would you ship it, and with what rule for the technicians?

**Your feature is measured: you know where it's right, where it's safe, and where it's dangerous.**

---

## Bonus: no location, no verdict

On rack-08 the model gave a location (`portBoxes`) only for the ports it could see, yet called the hidden ones "empty". Make `compare_connection` give a port without a box `need_clearer_photo` (only when the model gave some boxes: the fake gives none), then run `make rack-eval`.
