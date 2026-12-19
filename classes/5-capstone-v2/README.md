# Day 5: Ship verify-rack

> **At a glance**
> - **When:** one full day, the last of the course: a guided project from start to finish.
> - **You need:** Days 1–4: their code is finished in this starter. Docker running, `bash scripts/check-setup.sh 5` all ✔ (see [SETUP.md](../../SETUP.md)), and the course key the trainer gives you.
> - **You build:** one feature, from start to finish: **check every port of a rack from one photo**. You build it, test it, run it on the real model, read its bill, evaluate it on 13 labelled photos, fix its most dangerous mistake, and show it.
> - **You leave with:** `POST /api/v1/inspections/{id}/verify-rack`, its tests, its bill, and a scorecard you can explain.

## What you'll be able to do by the end of the day

1. Grow a given feature (one port) into a new one (every port) from parts you already have.
2. Test it on recordings, and write a live test that checks behaviour, not words.
3. Switch any command to the live model, and read the bill of every live call.
4. Score a feature on a labelled test set, and tell a safe mistake from a dangerous one.
5. Fix a dangerous mistake in plain Python, and measure the fix.
6. Say why the pipeline runs on recordings and never on the live model.

**Start here:** follow the [Day 5 workbook](WORKBOOK.md) ([PDF](WORKBOOK.pdf)) from top to bottom. It has every step of the day, in order, with hints.

## The day

| Part | Time | What you do |
| --- | --- | --- |
| 0. Get ready | 15 min | The key in `.env`, `make live-check` |
| 1. The job | 30 min | `make e2e-up`, `make e2e-demo`, and one port in Swagger |
| *Break* | 10 min | |
| 2. Build it | 60 min | Lab 5.1 |
| *Break* | 10 min | |
| 3. Test it | 50 min | Lab 5.2 |
| *Lunch* | 60 min | |
| 4. Go live | 50 min | Lab 5.3 |
| 5. Evaluate it | 80 min | Lab 5.4 |
| *Break* | 15 min | |
| 6. Gate it | 35 min | `make test-all`, `make ci-local` |
| 7. Show it | 40 min | Your demo, and the end of the course |

## Labs

The minutes are each lab's own working time.

| Lab | What you edit |
| --- | --- |
| [Lab 5.1: Build it](labs/lab-5-1-build-it/README.md) (45 min) | `app/services/connections.py`, `app/api/connections.py` |
| [Lab 5.2: Test it](labs/lab-5-2-test-it/README.md) (35 min) | `tests/test_lab5_2_test_it.py` |
| [Lab 5.3: Go live](labs/lab-5-3-go-live/README.md) (40 min) | `app/eval/cost_report.py` |
| [Lab 5.4: Evaluate it](labs/lab-5-4-evaluate-it/README.md) (60 min) | `app/eval/rack_eval.py`, `app/services/connections.py` |

The [build path](BUILD-PATH.md) is the short view of the same four labs, with the same step numbers.

## How to start

Run these in the Dev Container terminal, from the repo root:

```bash
cd classes/5-capstone-v2/start
make setup                 # install the pinned packages into .venv
cp .env.example .env       # then put the course key in it: FIELDASSIST_GOOGLE_API_KEY=...
make live-check            # free: checks the key works, generates nothing
make check                 # every test, and your progress
```

The end of a fresh `make check`, with Docker running:

```text
===== 25 failed, 284 passed, 6 skipped, 2 deselected, 1 xfailed in 11.30s ======
  ✔ Lab 4.3   13/13 passing
  ✘ Lab 5.1   0/8 passing   (8 to go)
  ✘ Lab 5.2   0/2 passing   (2 to go)   (selected tests only)
  ✘ Lab 5.3   1/5 passing   (4 to go)
  ✘ Lab 5.4   2/13 passing   (11 to go)
```

Days 1–4 are all green. The 2 deselected tests run only on the live model, so `make check` never runs them, even with your key in `.env`: `make lab N=2` or `make live-tests` runs them. More given tests are here too, finished (`tests/test_unit_api.py`, `tests/test_contracts.py`, `tests/test_containers.py`, `tests/test_ai_behaviour.py`, `tests/test_ci_workflow.py`, `tests/test_verify_connection.py`).

## Live or recorded: one switch

Add `LLM=gemini` to a command, and it uses the real model with the key from your `.env`. Without it, everything replays recordings, for free.

| Command | What it does |
| --- | --- |
| `make live-check` | checks the key works, for free |
| `make run LLM=gemini` | the API on the live model; it logs to `api.log` |
| `make lab N=2` / `make live-tests` | Lab 5.2's tests, with the live ones (about one cent) |
| `make cost` | Lab 5.3: what the live calls in `api.log` cost, by kind |
| `make e2e-up LLM=gemini` / `make e2e-demo LLM=gemini` | the whole stack on the live model, and its 19 checks |
| `make e2e-cost` | Lab 5.3: what the stack's live calls cost |
| `make rack-eval` | Lab 5.4: the 13 test photos, on recordings (`LLM=gemini`: live, about 2 cents) |
| `make scorecard ARGS=--quick` | Lab 5.4: photos and chat answers, recorded vs live, and the cost (about 3 cents) |
| `make test-all` / `make ci-local` | every test with real containers / the CI pipeline's four jobs, on recordings |
| `make e2e-down` | stop the stack and delete its data |

**If live fails** (a `503` with `API key not valid`, or a proxy or network error), run the same command without `LLM=gemini`: everything still works on recordings, so the day goes on. Tell the trainer.

**The key goes in `.env` only:** never in code, tests, chat or screenshots. `git status` must never list `.env`. A live call costs about a tenth of a cent; all day, you'll spend well under ten cents.

## Catch up

**Your progress, Days 3 to 5:** from the repo root, `bash scripts/progress.sh` lists every lab of the three days, done or still to do.

The four labs build one feature, so each needs the one before:

- Every part of the workbook ends with a **checkpoint**. Not there? Ask the trainer for the code, paste it, run the check, and carry on.
- When a step's time box runs out, the trainer shares the answer for everyone.
- At 17:00 that day the finished project is published as `classes/5-capstone-v2/solution/` (`git pull`).

## Clean up (end of the day)

```bash
make e2e-down                                            # the end-to-end stack and its data
docker compose -f ../../../docker-compose.yml down -v    # the course's Postgres and Redis, if still running
```

Remove the key from `.env` when the course ends, or delete `.env`.

## Reference

- The test set: `data/eval/rack_photos.json` and `data/images/harder/` (see [data/README.md](../../data/README.md#the-rack-test-set-imagesharder-evalrack_photosjson)).
- [Glossary](../../reference/glossary.md) · [Tooling cheat sheet](../../reference/tooling-cheatsheet.md) · [Python vs C# cheat sheet](../../reference/python-vs-csharp.md)
- Going live, keys and proxies: [SETUP.md](../../SETUP.md#recorded-fake-and-live-model-responses)
