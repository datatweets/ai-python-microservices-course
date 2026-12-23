# Day 5 project: Ship verify-rack

The whole Field Diagnosis Assistant from Days 1–4, finished, plus today's one feature: **check every port of a rack from one photo**. Follow the [workbook](../WORKBOOK.md); this page is the map of the folder.

## The labs (search the code for `TODO(lab5.`)

| Lab | You write | Where |
| --- | --- | --- |
| 5.1 Build it | `check_every_port`, `overall_verdict`, and (together) `POST .../verify-rack` | `app/services/connections.py`, `app/api/connections.py` |
| 5.2 Test it | the photo table (recorded), and the blurry-photo test (live) | `tests/test_lab5_2_test_it.py` |
| 5.3 Go live | `cost_report`: the bill of every live call, by kind | `app/eval/cost_report.py` |
| 5.4 Evaluate it | `score` for one port check, and `photo_is_too_small` | `app/eval/rack_eval.py`, `app/services/connections.py` |

## Live or recorded

`LLM=gemini` on a command uses the real model, with the key from `.env` (`FIELDASSIST_GOOGLE_API_KEY=...`). Without it, everything replays recordings: free, and the same every run. `make help` lists every command; the ones you'll use today:

```bash
make live-check                 # the key works (free)
make lab N=1                    # one lab's tests (N=2 runs its live tests too)
make run LLM=gemini             # the API on the live model, logging to api.log
make cost                       # the bill of api.log
make e2e-up LLM=gemini && make e2e-demo LLM=gemini && make e2e-cost
make rack-eval                  # the 13 test photos, on recordings (LLM=gemini: live)
make scorecard ARGS=--quick     # recorded vs live, and the cost
```

Every live call writes one `live-call` log line with its price and the running total (`app/services/usage.py`). The key goes in `.env` only: never in code, tests or commits.

## The test set

`data/eval/rack_photos.json` lists 13 photos and the verdict every port should get: the four rehearsal photos in `data/images/`, and nine harder versions in `data/images/harder/` (dark, tilted, cut off, tiny ...), made by `data/scripts/harder_photos.py`.

## Given and finished

Days 1–4, and more given tests: `tests/test_unit_api.py`, `tests/test_contracts.py`, `tests/test_containers.py`, `tests/test_ai_behaviour.py`, `tests/test_ci_workflow.py`, `tests/test_verify_connection.py`. The CI pipeline (`.github/workflows/ci.yml`) runs on recordings: no key anywhere.
