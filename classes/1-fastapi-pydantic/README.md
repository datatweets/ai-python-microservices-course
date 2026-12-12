# Day 1: Build the Inspection API

> **At a glance**
> - **When:** one full day: a small site directory first, then five labs on the real service.
> - **You need:** the [pre-work](../../prework/README.md) done, and `bash scripts/check-setup.sh` all ✔ (see [SETUP.md](../../SETUP.md)).
> - **You build:** the intake service of the Field Diagnosis Assistant. It validates a technician's inspection, gives it a priority, registers a work order with the C# ACL (in the labs, a built-in fake of it), accepts rack photos, and (as a bonus) streams voice questions.
> - **You leave with:** a validated, tested, containerized Python service that the C# side can call through its OpenAPI contract.

**Start here:** follow the [Day 1 workbook](WORKBOOK.md) ([PDF](WORKBOOK.pdf)) from top to bottom. It has every step of the day, in order, with hints.

## What you'll be able to do by the end of the day

1. Set up and run a Python project with `uv`, `make` and `pytest`.
2. Describe data with Pydantic models: types, rules, validators, and JSON in and out.
3. Build FastAPI endpoints step by step: path and query parameters, JSON bodies, status codes, `HTTPException`, Swagger, and tests with `TestClient`.
4. Hand endpoints what they need with `Depends`, and swap it in tests.
5. Explain what `async` and `await` do, and use `gather`, timeouts, `to_thread` and a semaphore.
6. Return consistent ProblemDetails errors, and pass correlation IDs along.
7. Call the C# ACL safely: timeouts, retries only when safe, and idempotency keys.
8. Accept image uploads with size and type checks. Bonus: stream audio over a WebSocket.

## The day

The [workbook](WORKBOOK.md) is the plan for the day:

| Part | Time | What you do |
| --- | --- | --- |
| 0. Get ready | 20 min | The story, the setup check |
| 1. Pydantic on its own | 35 min | Lab 1.0, Steps 1.0.1–1.0.5: a model, its errors, rules, a validator, JSON |
| 2. FastAPI, one step at a time | 55 min | Lab 1.0, Steps 1.0.6–1.0.11: endpoints, a test, path and query parameters, a POST, `Depends` |
| *Break* | 15 min | |
| 3. The inspection endpoint | 85 min | Lab 1.3 |
| *Lunch* | 60 min | |
| 4. Async Python | 40 min | Lab 1.2 |
| 5. Errors, logs and the work-order service | 65 min | Lab 1.4 |
| *Break* | 15 min | |
| 6. Photo uploads | 30 min | Lab 1.5 |
| 7. Show it works | 30 min | `make check`, your demo |
| *Bonus* | if you finish early | Lab 1.5's voice WebSocket |
| *Optional practice* | at home | Lab 1.1, Python drills |

## Lessons and labs

For reading before or after class. The minutes are each lab's own working time.

| Topic | Lessons | Lab |
| --- | --- | --- |
| **First steps** | [1.4 FastAPI and Pydantic](lessons/04-fastapi-and-pydantic.md) | Lab 1.0: First steps with Pydantic and FastAPI, in the [workbook](WORKBOOK.md#part-1-pydantic-on-its-own-35-min) (90 min) |
| **Python** (optional practice) | [1.1 Dev Container and tools](lessons/01-dev-container-and-tools.md) · [1.2 Python essentials](lessons/02-python-essentials-for-csharp.md) | [Lab 1.1: Python warm-up drills](labs/lab-1-1-python-warmup/README.md) (35 min), optional |
| **Async Python** | [1.3 asyncio vs the .NET thread pool](lessons/03-async-python.md) | [Lab 1.2: Async drills](labs/lab-1-2-async-drills/README.md) (25 min) |
| **The intake API** | [1.4 FastAPI and Pydantic](lessons/04-fastapi-and-pydantic.md) | [Lab 1.3: Inspection intake API](labs/lab-1-3-intake-api/README.md) (40 min) |
| **Contracts & the C# ACL** | [1.5 Service contracts](lessons/05-service-contracts.md) · [1.6 Calling the C# ACL](lessons/06-calling-the-csharp-acl.md) | [Lab 1.4: Contracts and the C# ACL](labs/lab-1-4-acl-contracts/README.md) (45 min) |
| **Binary & streaming I/O** | [1.7 Files and streaming](lessons/07-files-and-streaming.md) | [Lab 1.5: Image upload and audio streaming](labs/lab-1-5-media-streaming/README.md) (40 min) |

The [build path](BUILD-PATH.md) splits Labs 1.1 to 1.5 into small nuggets, with the same step numbers as the workbook. The trainer's [slides](slides/deck.pdf) follow the workbook.

## How to start

Run these in the Dev Container terminal, from the repo root:

```bash
cd classes/1-fastapi-pydantic/start
make setup
uv run pytest tests/test_smoke.py  # four green checks
make check                         # reports the unfinished labs
```

**You don't need the mock C# ACL for the labs.** The trainer runs it on the projector. To run it yourself too (optional, needs Docker): `make acl-up`. Port 8080 taken? `ACL_PORT=8081 make acl-up`, and set `FIELDASSIST_ACL_BASE_URL` to port 8081. To keep it for every later `make acl-up`, put `ACL_PORT=8081` in `start/.env`: the Makefile reads only the port lines from `.env` (see [SETUP.md](../../SETUP.md#ports-in-use)).

The end of `make check` shows where you stand. On a fresh starter, the last lines look like this:

```text
=================== 71 failed, 10 passed, 5 skipped in 2.80s ===================
================================= Lab progress =================================
  ✘ Lab 1.0   0/16 passing   (16 to go)
  · Lab 1.1   1/13 passing   (optional practice)
  ✘ Lab 1.2   0/7 passing   (7 to go)
  ✘ Lab 1.3   3/15 passing   (12 to go)
  ✘ Lab 1.4   2/14 passing   (12 to go)
  ✘ Lab 1.5   0/8 passing   (8 to go)
  · Lab 1.5 bonus 0/4 passing   (optional practice)

  Not done yet (that's expected while you work through the labs):
    • TODO(lab1.0): Step 1.0.1: give Site its six fields
    • TODO(lab1.0): Step 1.0.6: GET /health
    ... (one line per unfinished TODO; optional steps are left out)
```

The progress table and the "Not done yet" list come last, so you don't need to scroll. While tests still fail, `make` adds one final line, `make: *** [check] Error 1`. That just means "some tests failed", so you can ignore it.

That's the expected start, not a problem:

- **The smoke tests pass.** `tests/test_smoke.py` checks that the app imports, `/health/live` and `/docs` answer, and the settings load. Those four green dots are your first green check: your setup works.
- **The lab tests fail with `NOT DONE YET`.** Each one points at a `TODO(lab1.N)` marker in the code. Some lab tests already pass, because they check things the starter gets right.
- **The 5 integration tests are skipped.** They run only while the optional mock C# ACL runs (`make acl-up`), and then fail with `NOT DONE YET` until you finish Labs 1.3 and 1.4. The trainer runs them in the demo after Lab 1.4.

Then start the API and look around:

```bash
make run       # http://localhost:8000/docs is the Swagger UI
```

## Where your work goes

Search the code for `TODO(lab1.` to find every task. The workbook walks you through them one step at a time; each lab README has the longer explanations.

| Lab | Marker | Files you edit | Run its tests |
| --- | --- | --- | --- |
| 1.0 | `TODO(lab1.0)` | `basics/models.py`, `basics/api.py`, `basics/test_my_api.py` | `make lab N=0`, and `uv run pytest basics/test_my_api.py` |
| 1.1 (optional) | `TODO(lab1.1)` | `drills/python_drills.py` | `make lab N=1` |
| 1.2 | `TODO(lab1.2)` | `drills/async_drills.py` | `make lab N=2` |
| 1.3 | `TODO(lab1.3)` | `app/models/inspection.py`, `app/services/triage.py`, `app/api/inspections.py` | `make lab N=3` |
| 1.4 | `TODO(lab1.4)` | `app/middleware.py`, `app/errors.py`, `app/services/acl_client.py` | `make lab N=4` |
| 1.5 | `TODO(lab1.5)` | `app/services/media.py`, `app/api/media.py` | `make lab N=5` |

The labs are independent. Each lab's tests need only that lab's TODOs, so you can skip one and still finish the next. The optional integration tests (`uv run pytest -m integration`, with `make acl-up` running) need Labs 1.3 and 1.4.

## Catch up

Every lab can be skipped. Here's how to get back on track.

**During the day:**

- Each lab README has hints for every step. When a step's time box runs out, the trainer shares the answer: paste it, run the step's check, and move on.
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

Press Ctrl+C in the terminal running `make run`. If you started the optional mock C# ACL, stop it in `start/`:

```bash
make acl-down     # stop the mock C# ACL (make acl-up starts it again)
```

Your code and `.env` stay.

## Reference

- [Python vs C# cheat sheet](../../reference/python-vs-csharp.md) · [Async Python vs C#](../../reference/async-python-vs-csharp.md) · [Tooling cheat sheet](../../reference/tooling-cheatsheet.md) · [Glossary](../../reference/glossary.md)
- Sample requests and files: `data/samples/` at the repo root (`../../../data/samples/` from `start/`)
- The mock C# ACL: [`mock-acl/README.md`](../../mock-acl/README.md)
