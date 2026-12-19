# Lab 5.4: Evaluate it

**Goal:** score `verify-rack` on 13 labelled photos, find the mistakes that are dangerous, fix one in plain Python, and decide whether to ship · **Time:** 60 min · **Files you'll edit:** `app/eval/rack_eval.py`, `app/services/connections.py`

## What you'll build

`make rack-eval`: every photo of the test set through the same steps as `verify-rack`, every port check scored.

```text
Rack test set: 13 photos, 91 port checks, on recorded

photo                                          right  safe  false alarm  missed fault
rack-01-slr5500-ok                                 7     0            0             0
...
rack-09-slr5500-tilted-rx-on-ref                   5     0            0             2  ✘
rack-10-slr5500-tiny-rx-on-ref                     5     0            0             2  ✘

Total: 83 right, 0 safe, 2 false alarms, 6 missed faults (of 91)
```

## The test set

`data/eval/rack_photos.json` lists 13 photos and, for each, the verdict every port should get. Four are the photos you know. Nine, in `data/images/harder/`, are the same photos with one thing made worse, the way real site photos go wrong: too dark, washed out, tilted, cut off, tiny, heavily compressed, or turned sideways. A port that is cut off should get `need_clearer_photo`: nobody can tell from that photo.

| Outcome | The check said | What happens on site |
| --- | --- | --- |
| right | what the label says | the right thing |
| safe | `need_clearer_photo` instead | the technician takes another photo |
| false alarm | `possible_mismatch`, but the port is fine | a wasted check |
| missed fault | `match`, but the port is wrong (or can't be seen) | **the fault stays in the rack** |

## Before you start

- [ ] Lab 5.1 passes: the evaluation uses your `check_every_port`.
- [ ] Read `check_photo` and `evaluate` in `app/eval/rack_eval.py`, and `look_at_rack` in `app/services/connections.py`.

## Steps

### <img src="../../../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 1: Score one port check

Find `TODO(lab5.4): Score one port check.` The same verdict as the label: `right`. Otherwise it depends only on what the check said: `need_clearer_photo` → `safe`, `possible_mismatch` → `false_alarm`, `match` → `missed_fault`.

<img src="../../../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> Check: `uv run pytest -m lab5_4 -k score` → `7 passed`

### <img src="../../../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 2: The test set, on recordings

`make rack-eval`. Free, the same for everyone: `83 right, 0 safe, 2 false alarms, 6 missed faults`.

### <img src="../../../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 3: Find the dangerous ones

Open the photos with missed faults (rack-08, rack-09, rack-10 in `data/images/harder/`). What's wrong with each photo? On rack-09 and rack-10 the model put the receive coax on Rx, where the spec says it belongs, not on REF, where it is. A model can see what it expects to see.

### <img src="../../../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 4: Too small to read

Find `TODO(lab5.4): Is this photo too small to read the port labels?` `True` if the original photo's shorter side has fewer than `min_side` pixels (`min_photo_side` in `app/config.py`: 600). The given `look_at_rack` calls it, so a tiny photo gets `need_clearer_photo` without a model call.

<details><summary><img src="../../../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Hint</summary>

Use `img.original_width` and `img.original_height`: the photo as it was uploaded. `img.width` and `img.height` are after downscaling.
</details>

<img src="../../../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> Check: `make lab N=4` → `✔ Lab 5.4   13/13 passing`, and `make rack-eval` → `78 right, 7 safe, 2 false alarms, 4 missed faults`

### <img src="../../../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../../../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> Step 5: The test set, live

`make rack-eval LLM=gemini`: 12 live calls, about 2 cents (rack-10 no longer reaches the model). Live answers can differ from the recordings. Which photos changed?

### <img src="../../../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../../../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> Step 6: Would you ship it?

```bash
make db-up && make index        # the chat answers need the knowledge database
make scorecard ARGS=--quick     # the photos and the chat answers, recorded vs live, and the cost
```

Read `scorecard.md` with your neighbour. Would you ship it? With what rule for the technicians?

## If you finish early: no location, no verdict

On rack-08 the model gave a location (`portBoxes`) only for the 3 ports it could see, but still called the hidden ones "empty". Could `compare_connection` give a port without a box `need_clearer_photo`? Try it and run `make rack-eval`. Careful: the fake model gives no boxes at all, so make the rule apply only when the model gave some.

## Check your work

- [ ] `make lab N=4` → `✔ Lab 5.4   13/13 passing`
- [ ] `make rack-eval` → `4 missed faults`, and you can name the photos.
- [ ] A `scorecard.md`, and your answer to "would you ship it?".

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `NotImplementedError: TODO(lab5.1)` from `make rack-eval` | Lab 5.1 isn't finished | Finish it, or ask the trainer for its code |
| `assert 'safe' == 'missed_fault'` | Checked the label before the answer | After `right`, look only at `got` |
| `thin-strip` fails | Only one side compared | The shorter side: `min(...)` |
| `tiny` fails, `phone-photo` passes | `img.width` used | `img.original_width` |
| The scorecard says `Skipped: can't reach the knowledge database` | No database | `make db-up && make index` |
