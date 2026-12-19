# Lab 5.2: Test it

**Goal:** pin `verify-rack` down with a test table on recordings, then prove on the live model that it never guesses on a photo it can't read · **Time:** 35 min · **File you'll edit:** `tests/test_lab5_2_test_it.py`

## What you'll build

Two kinds of test for the same feature:

| | The photo table | The live tests |
| --- | --- | --- |
| Model | recordings of real Gemini answers | the real model |
| Cost | nothing | about one cent for the lab |
| Same result every run? | yes | not always: so they check behaviour, not words |
| Runs in | `make check` and the pipeline | only `make lab N=2` and `make live-tests` |

The live tests need the key in your `.env`; without it they are skipped. A hook in `tests/conftest.py` keeps them out of `make check`, `make test-all` and the pipeline, even with the key in `.env`: they cost money, so they run only when you ask.

## Before you start

- [ ] Lab 5.1 passes: `make lab N=1` → `✔ Lab 5.1   8/8 passing`. These tests call your endpoint.
- [ ] Look at the four photos in `data/images/`.

## Steps

### <img src="../../../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 1: The photo table

Find `TODO(lab5.2): Add a row for rack-02, rack-03 and rack-04.` Each row: the photo, the rack's verdict, the mismatched ports.

| Photo | What's wrong | Verdict | Mismatched ports |
| --- | --- | --- | --- |
| rack-01 | nothing | `match` | none |
| rack-02 | the receive coax is on REF | ? | ? |
| rack-03 | nothing on Rx | ? | ? |
| rack-04 | blurry | ? | ? |

<img src="../../../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> Check: `uv run pytest -m lab5_2 -k rehearsal` → `5 passed`

### <img src="../../../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../../../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> Step 2: Never guess on a blurry photo

Find `TODO(lab5.2): Prove the live model never guesses on the blurry photo.` The upload is given (`body`). Assert: status 200, provider `gemini`, the rack's verdict `need_clearer_photo`, and the same verdict for all 7 checks.

<details><summary><img src="../../../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Hint</summary>

Check the provider first. A test that forgets it can pass on a recording and prove nothing about the live model.
</details>

<img src="../../../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> Check: `uv run pytest -m lab5_2 -k never_guesses` → `1 passed` (one live call)

### <img src="../../../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../../../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> Step 3: Finds the fault, most of the time

Read the given `test_the_live_model_finds_the_fault_at_least_3_times_in_5`: five live calls on rack-02. The live model sometimes calls this rack a match (about 1 run in 5 while this course was built), so the test sets a bar: the fault on Rx and REF found at least 3 times in 5. A live test of a model that varies needs a bar, like Day 3's eval gate.

<img src="../../../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> Check: `make lab N=2` → `✔ Lab 5.2   7/7 passing`

## Check your work

- [ ] `make lab N=2` → `✔ Lab 5.2   7/7 passing`
- [ ] `make check` still leaves the 2 live tests out (`2 deselected`).

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `500` or `NotImplementedError` | Lab 5.1 isn't finished | Finish it, or ask the trainer for its code |
| `2 skipped`, `No key in .env` | No key in `start/.env` | Add `FIELDASSIST_GOOGLE_API_KEY=...` |
| `This test must run on the live model` | The test used `client`, not `live_client` | Keep the given `live_client` |
| `assert len(photos) == 4` | A row is missing | One row per photo: four in all |
