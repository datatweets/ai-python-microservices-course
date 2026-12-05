# Class 1: Modern Python Backend (FastAPI & Pydantic)

> **At a glance**
> - **When:** one day, 9:00–17:00, with five hands-on labs.
> - **You need:** the [pre-work](../../prework/README.md) done, and `bash scripts/check-setup.sh` all ✔ (see [SETUP.md](../../SETUP.md)).
> - **You build:** the intake service of the Field Diagnosis Assistant. It validates a technician's inspection, gives it a priority, registers a work order with the C# ACL, accepts rack photos, and streams voice questions.
> - **You leave with:** a validated, tested, containerized Python service that the C# side can call through its OpenAPI contract.

## What you'll be able to do by 17:00

1. Set up and run a Python project in a Dev Container with `uv`, `make` and `pytest`.
2. Write typed Python with dataclasses, comprehensions and exceptions, and map each to its C# equivalent.
3. Explain the asyncio event loop versus the .NET thread pool, and use `gather`, timeouts, `to_thread` and a semaphore.
4. Build FastAPI endpoints with strict Pydantic v2 request and response models, and read the generated OpenAPI.
5. Return consistent ProblemDetails errors, use `Depends` for settings and clients, and pass correlation IDs along.
6. Call the C# ACL safely: timeouts, retries only when safe, and idempotency keys.
7. Accept image uploads with size and type checks, and stream audio chunks over a WebSocket.

## Schedule

| Time | Block | Lessons | Lab |
| --- | --- | --- | --- |
| 09:00–09:15 | Welcome: the story, the five classes, a tour of the code | | |
| 09:15–10:30 | **Python for C# engineers** | [1.1 Dev Container and tools](lessons/01-dev-container-and-tools.md) · [1.2 Python essentials](lessons/02-python-essentials-for-csharp.md) | [Lab 1.1 Python warm-up](labs/lab-1-1-python-warmup/README.md) (35 min) |
| 10:30–10:45 | Break | | |
| 10:45–11:30 | **Async Python** | [1.3 asyncio vs the .NET thread pool](lessons/03-async-python.md) | [Lab 1.2 Async drills](labs/lab-1-2-async-drills/README.md) (25 min) |
| 11:30–12:30 | **FastAPI & Pydantic** | [1.4 FastAPI and Pydantic](lessons/04-fastapi-and-pydantic.md) | [Lab 1.3 Inspection intake API](labs/lab-1-3-intake-api/README.md) (40 min) |
| 12:30–13:30 | Lunch | | |
| 13:30–13:45 | Lab 1.3 wrap-up and review | | |
| 13:45–15:15 | **Contracts & the C# ACL** | [1.5 Service contracts](lessons/05-service-contracts.md) · [1.6 Calling the C# ACL](lessons/06-calling-the-csharp-acl.md) · demo: a C# client from `openapi.json` | [Lab 1.4 ACL contracts](labs/lab-1-4-acl-contracts/README.md) (45 min) |
| 15:15–15:30 | Break | | |
| 15:30–16:30 | **Binary & streaming I/O** | [1.7 Files and streaming](lessons/07-files-and-streaming.md) | [Lab 1.5 Image upload and audio](labs/lab-1-5-media-streaming/README.md) (40 min) |
| 16:30–17:00 | **Final demo:** `make check` all green, the full flow against the mock C# ACL, the [quiz](quiz.md), wrap-up | | |

The [slides](slides/deck.md) follow the same blocks ([PDF](slides/deck.pdf)).

## How to start

Run these in the Dev Container terminal, from the repo root:

```bash
cd classes/1-fastapi-pydantic/start
make setup     # install the pinned packages into .venv
make check     # run every test and show your progress
```

Port 8080 taken when you start the mock C# ACL (Lab 1.4)? `ACL_PORT=8081 make acl-up`, and set `FIELDASSIST_ACL_BASE_URL` to port 8081. To keep it for every later `make acl-up`, put `ACL_PORT=8081` in `start/.env`: the Makefile reads only the port lines from `.env` (see [SETUP.md](../../SETUP.md#ports-in-use)).

The end of `make check` shows where you stand. On a fresh starter, the last lines look like this:

```text
=================== 55 failed, 10 passed, 5 skipped in 1.69s ===================
================================= Lab progress =================================
  ✘ Lab 1.1   1/13 passing   (12 to go)
  ✘ Lab 1.2   0/7 passing   (7 to go)
  ✘ Lab 1.3   3/15 passing   (12 to go)
  ✘ Lab 1.4   2/14 passing   (12 to go)
  ✘ Lab 1.5   0/12 passing   (12 to go)

  Not done yet (that's expected while you work through the labs):
    • TODO(lab1.1): Count each 'severity' value; return a plain dict.
    • TODO(lab1.1): Read the JSON file; wrap failures in SiteConfigError.
    ... (22 lines in all, one per unfinished TODO)
```

The progress table and the "Not done yet" list come last, so you don't need to scroll. While tests still fail, `make` adds one final line, `make: *** [check] Error 1`. That just means "some tests failed", so you can ignore it.

That's the expected start, not a problem:

- **The smoke tests pass.** `tests/test_smoke.py` checks that the app imports, `/health/live` and `/docs` answer, and the settings load. Those four green dots are your first green check: your setup works.
- **The lab tests fail with `NOT DONE YET`.** Each one points at a `TODO(lab1.N)` marker in the code. Some lab tests already pass, because they check things the starter gets right.
- **The 5 integration tests are skipped** until the mock C# ACL runs (`make acl-up`). Once it runs, they fail with `NOT DONE YET` until you finish Labs 1.3 and 1.4.

Then start the API and look around:

```bash
make run       # http://localhost:8000/docs is the Swagger UI
```

## Where your work goes

Search the code for `TODO(lab1.` to find every task. Each lab README walks you through its markers one at a time.

| Lab | Marker | Files you edit | Run its tests |
| --- | --- | --- | --- |
| 1.1 | `TODO(lab1.1)` | `drills/python_drills.py` | `make lab N=1` |
| 1.2 | `TODO(lab1.2)` | `drills/async_drills.py` | `make lab N=2` |
| 1.3 | `TODO(lab1.3)` | `app/models/inspection.py`, `app/services/triage.py`, `app/api/inspections.py` | `make lab N=3` |
| 1.4 | `TODO(lab1.4)` | `app/middleware.py`, `app/errors.py`, `app/services/acl_client.py` | `make lab N=4` |
| 1.5 | `TODO(lab1.5)` | `app/services/media.py`, `app/api/media.py` | `make lab N=5` |

The labs are independent. Each lab's tests need only that lab's TODOs, so you can skip one and still finish the next. The optional integration tests (`uv run pytest -m integration`) need Labs 1.3 and 1.4.

## Catch up

Every lab can be skipped. Here's how to get back on track.

**During the day:**

- Each lab README has hints for every step and the full answer for the hard steps, in collapsed **Show the answer** blocks. Paste the answer, run the step's check, and move on.
- Ask the trainer. Skipping a lab to stay with the group is a good choice; you can come back to it later.

**At the end of the day,** the trainer publishes the finished project. Get it with `git pull` (see the [repo README](../../README.md#how-solutions-arrive)). It appears next to your work as `classes/1-fastapi-pydantic/solution/`. To catch up on one lab, copy that lab's files over yours. Run this from your `start/` folder:

```bash
# Example: take the finished Lab 1.3 files, then check them
cp ../solution/app/models/inspection.py app/models/
cp ../solution/app/services/triage.py app/services/
cp ../solution/app/api/inspections.py app/api/
make lab N=3
```

Use the "Files you edit" column above for the other labs. Copying replaces your version of those files, so commit or copy your own work first if you want to keep it.

## Clean up (end of the day)

In `start/`, stop what today started, so nothing keeps running on your laptop:

```bash
make acl-down     # stop the mock C# ACL (make acl-up starts it again)
```

Your code and `.env` stay.

## Reference

- [Python vs C# cheat sheet](../../reference/python-vs-csharp.md) · [Async Python vs C#](../../reference/async-python-vs-csharp.md) · [Tooling cheat sheet](../../reference/tooling-cheatsheet.md) · [Glossary](../../reference/glossary.md)
- Sample requests and files: `data/samples/` at the repo root (`../../../data/samples/` from `start/`)
- The mock C# ACL: [`mock-acl/README.md`](../../mock-acl/README.md)
