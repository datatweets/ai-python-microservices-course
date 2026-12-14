# Day 5: Test the Assistant End to End

> **At a glance**
> - **When:** one full day: your first tests from zero, then four labs and an end-to-end capstone (with one short lab of its own). This is the last class of the course.
> - **You need:** Docker running and `bash scripts/check-setup.sh 5` all ✔ (see [SETUP.md](../../SETUP.md)). The earlier classes help but aren't required: this starter contains the **finished** assistant from Days 1–4. No API key all day.
> - **You build:** tests, not features. A layered suite for the whole Field Diagnosis Assistant (unit → API and contract → real-container integration → AI behavior), and a CI pipeline that runs it on every pull request.
> - **You leave with:** proof that the AI payloads are stable before the C# ACL bridge depends on them, a pipeline you can read like Azure DevOps, and an end-to-end run of the whole assistant where you can explain every green check.

## What you'll be able to do by the end of the day

1. Write tests from zero: `assert`, a table of cases, an expected error, a fixture, a fake clock, and tests that fail on broken code.
2. Use pytest the way an xUnit or NUnit user expects: fixtures and scopes (≈ class and collection fixtures), `parametrize` (≈ `[Theory]`), markers, `conftest.py`, `tmp_path` and `monkeypatch`.
3. Test FastAPI services with `TestClient` and `dependency_overrides` (≈ `WebApplicationFactory`), fake outbound HTTP with `respx`, and write **contract tests**: the OpenAPI snapshot the C# team relies on, and proof that invalid payloads never reach the ACL.
4. Run real pgvector and Redis in tests with Testcontainers: session-scoped containers, seeding, isolation per test, and Docker in the Dev Container.
5. Test AI behavior deterministically with fakes, recordings and golden sets, asserting on **behavior** (cites ⊂ retrieved, declines, the cache skips the LLM) rather than wording.
6. Build a CI pipeline in GitHub Actions (lint → unit → integration → eval gate), and read it like an Azure DevOps pipeline.
7. Run the whole assistant end to end and explain every green check.

**Start here:** follow the [Day 5 workbook](WORKBOOK.md) ([PDF](WORKBOOK.pdf)) from top to bottom. It has every step of the day, in order, with hints. The [pytest vs xUnit cheat sheet](../../reference/pytest-vs-xunit.md) is worth keeping open all day.

## The day

The [workbook](WORKBOOK.md) is the plan for the day:

| Part | Time | What you do |
| --- | --- | --- |
| 0. Get ready | 15 min | Today's job, the setup check |
| 1. Your first tests | 50 min | Lab 5.0: asserts, tables, errors, fixtures, a fake clock, and tests that catch bugs |
| *Break* | 10 min | |
| 2. Test the API | 50 min | Lab 5.1 |
| *Break* | 10 min | |
| 3. Contracts and real databases | 80 min | Lab 5.2 |
| *Lunch* | 60 min | |
| 4. Test what the AI does | 55 min | Lab 5.3 |
| 5. A pipeline for every change | 35 min | Lab 5.4 |
| *Break* | 15 min | |
| 6. The whole assistant | 40 min | The capstone, with Lab 5.5 |
| 7. Show it works | 35 min | `make check`, your demo, the trainer's C# demo |
| *Bonus* | if you finish early | Lab 5.4, Step 7: the pipeline on GitHub for real |

## Lessons and labs

For reading before or after class. The minutes are each lab's own working time.

| Topic | Lessons | Lab |
| --- | --- | --- |
| **First steps** | | Lab 5.0: Your first tests, in the [workbook](WORKBOOK.md#part-1-your-first-tests-50-min) (50 min) |
| **pytest and API tests** | [5.1 pytest vs xUnit](lessons/01-pytest-for-xunit-people.md) · [5.2 Testing FastAPI](lessons/02-testing-fastapi.md) | [Lab 5.1: Unit and API tests](labs/lab-5-1-unit-api-tests/README.md) (40 min) |
| **Contracts and real containers** | [5.3 Contract tests](lessons/03-contract-tests.md) · [5.4 Testcontainers](lessons/04-testcontainers.md) | [Lab 5.2: Contract tests and real-container tests](labs/lab-5-2-contracts-containers/README.md) (65 min) |
| **Testing AI behavior** | [5.5 Deterministic AI tests](lessons/05-deterministic-ai-tests.md) | [Lab 5.3: AI behavior tests](labs/lab-5-3-ai-behavior-tests/README.md) (50 min) |
| **CI quality gates** | [5.6 A pipeline in stages](lessons/06-ci-pipeline.md) | [Lab 5.4: CI workflow and a local dry run](labs/lab-5-4-ci-pipeline/README.md) (27 min) |
| **End to end** | | [Capstone](labs/capstone/README.md), with Lab 5.5 |

The [build path](BUILD-PATH.md) splits Labs 5.1 to 5.5 into small nuggets, with the same step numbers as the workbook. The trainer's [slides](slides/deck.pdf) follow the workbook.

## How to start

Run these in the Dev Container terminal, from the repo root:

```bash
cd classes/5-testing/start
make setup     # install the pinned packages into .venv
make check     # run every test and show your progress
```

You don't need `make db-up` or `make redis-up` today. The tests start their own throwaway pgvector and Redis with **Testcontainers**, so Docker must be running. The first run downloads `pgvector/pgvector:pg17` and `redis:8.2` if Days 2–4 didn't already. Pull them before class to save time:

```bash
docker pull pgvector/pgvector:pg17 && docker pull redis:8.2
```

The end of a fresh `make check`, with Docker running, looks like this:

```text
======== 41 failed, 222 passed, 6 skipped, 1 xfailed, 8 errors in 6.70s ========
================================= Lab progress =================================
  ✔ Lab 1.3   15/15 passing
  ✔ Lab 1.4   14/14 passing
  ✔ Lab 1.5   12/12 passing
  ✔ Lab 2.1   17/17 passing
  ✔ Lab 2.2   13/13 passing
  ✔ Lab 2.3   13/13 passing
  ✔ Lab 2.4   6/6 passing
  ✔ Lab 3.1   12/12 passing
  ✔ Lab 3.2   14/14 passing
  ✔ Lab 3.3   12/12 passing
  ✔ Lab 3.4   8/8 passing
  ✔ Lab 4.1   14/14 passing
  ✔ Lab 4.2   12/12 passing
  ✔ Lab 4.3   13/13 passing
  ✘ Lab 5.0   0/10 passing   (10 to go)
  ✘ Lab 5.1   0/4 passing   (4 to go)
  ✘ Lab 5.2   0/13 passing   (13 to go)
  ✘ Lab 5.3   0/11 passing   (11 to go)   [1 known bug (xfail)]
  ✘ Lab 5.4   0/11 passing   (11 to go)

  Not done yet (that's expected while you work through the labs):
    • TODO(lab5.0): Step 5.0.1: 32,000 bytes of PCM16 last one second.
    • TODO(lab5.0): Step 5.0.3: pairs of questions that must get the same key.
    ... (one line per unfinished TODO)
```

The progress table and the "Not done yet" list come last, so you don't need to scroll. While tests still fail, `make` adds one final line, `make: *** [check] Error 1`. That just means "some tests failed", so you can ignore it.

That's the expected start, not a problem:

- **Days 1–4 are all green.** The whole assistant is finished in this starter: intake, the knowledge index, cited RAG answers, vision, voice and the Redis cache. Today you don't change any app code.
- **The Lab 5 tests fail with `NOT DONE YET`.** Each one points at a `TODO(lab5.N)` marker. Here the TODOs are mostly **test bodies and fixtures**, plus the CI jobs in a YAML file.
- **8 errors** are expected too. Two Lab 5.0 tests need your `clock` and `memo` fixtures, two Lab 5.1 tests need your `api_client` fixture, and four Lab 5.2 tests need your container fixtures. They fail in setup until you write those fixtures (Lab 5.0 Step 5, Lab 5.1 Step 1, Lab 5.2 Steps 5 and 8).
- **Lab 5.0 shows 0/10, not 0/12.** Its table of questions starts with one row; you add the others.
- **Lab 5.1 shows 0/4, not 0/12.** Its priority table has one placeholder row; you add the real rows, and the count grows to 12.
- **1 xfailed** is a known bug, on purpose: on rack photo rack-02, the recorded model calls a BNC plug "N-type". Lab 5.3 explains `xfail`.
- **6 tests are skipped:** Day 1's 5 integration tests, which need the mock C# ACL (`make acl-up`), and the optional WebRTC test file (`make webrtc-check`).

**Without Docker,** the container tests are skipped with `Docker is not running, so the database tests are skipped. Start Docker and run again.`, and the progress table marks those labs `[N skipped: start Docker]`. Everything else still runs. If you set `FIELDASSIST_TEST_DATABASE_URL` yourself, its database name must end in `_test`: the tests empty it.

## Where your work goes

Search the code for `TODO(lab5.` to find every task. The workbook walks you through them one step at a time; each lab README has the longer explanations.

| Lab | Marker | Files you edit | Run its tests |
| --- | --- | --- | --- |
| 5.0 | `TODO(lab5.0)` | `tests/test_lab5_0_first_tests.py` (the code under test is `basics/tools.py`) | `make lab N=0` |
| 5.1 | `TODO(lab5.1)` | `tests/test_lab5_1_unit_api.py`, `tests/conftest.py` (the `api_client` fixture) | `make lab N=1` |
| 5.2 | `TODO(lab5.2)` | `tests/test_lab5_2_contracts.py`, `tests/containers.py`, `tests/test_lab5_2_containers.py` | `make lab N=2` |
| 5.3 | `TODO(lab5.3)` | `tests/test_lab5_3_ai_behaviour.py` | `make lab N=3` |
| 5.4 | `TODO(lab5.4)` | `.github/workflows/ci.yml` (YAML: the TODO is a comment) | `make lab N=4` |
| 5.5 (capstone) | `TODO(lab5.5)` | `tests/test_lab5_5_capstone.py`, copied in from `labs-extra/capstone/` when the capstone starts | `make lab N=5` |

Given, so read it: all the app code; the earlier classes' tests; the shared fixtures in `tests/conftest.py`; the per-test fixtures `knowledge_db` and `cache_redis` in `tests/containers.py`; `tests/docker_support.py`; the snapshot helpers; `tests/test_lab5_4_ci.py` (it checks your YAML); `scripts/ci_local.py`; `compose.e2e.yml`; `scripts/e2e_demo.py`; and `ci/azure-pipelines.yml`, the same pipeline in Azure DevOps YAML.

The commands you'll use today:

| Command | What it does |
| --- | --- |
| `make check` | every test that runs without Docker, plus the container tests (skipped without Docker) |
| `make lab N=2` | only Lab 5.2's tests |
| `make test-all` | **everything**, Docker required: container tests fail instead of skipping; includes the WebRTC tests |
| `make test-unit` | the CI unit job: `uv run pytest -m "not db and not redis and not eval"` |
| `make test-integration` | the CI integration job: `uv run pytest -m "db or redis"`, Docker required |
| `make snapshot` | accept an API change on purpose: rewrite `contracts/openapi.snapshot.json`, then review `git diff` |
| `make ci-local` | dry-run `.github/workflows/ci.yml` here, job by job (`JOBS="lint unit"` for some) |
| `make e2e-up` / `make e2e-demo` / `make e2e-down` | start the whole assistant in Docker, play the end-to-end scenario, stop it all. Nothing is published on your laptop: the demo reaches it by name, `fielddx-e2e-api:8000` |
| `make e2e-logs` | follow the API log of the end-to-end stack (`ACL=mock`: and the mock C# ACL's) |
| `make openapi` | (since Day 1) write the OpenAPI export to `openapi.json` for the C# team |

### Test markers

| Marker | Needs | In CI job |
| --- | --- | --- |
| `db` | Docker (a Testcontainers pgvector) | integration |
| `redis` | Docker (a Testcontainers Redis 8) | integration |
| `eval` | Docker: the golden-set gate | integration (and `make eval` in eval-gate) |
| `integration` | the mock C# ACL (`make acl-up`, reached as `mock-acl:8080`); skipped otherwise | – |
| `webrtc` | `uv sync --group webrtc`; not in `make check` | – |
| everything else | nothing | unit |

## Nothing costs money today

Tests, CI and the end-to-end run all use `FIELDASSIST_LLM_PROVIDER=recorded`: real Gemini answers, recorded once and replayed from `data/recordings/` (RAG, vision, speech-to-text and text-to-speech). The cache test uses the counting `FakeDiagnosisLLM`. There is no Go-live step and no key in any file. A CI pipeline that needs a Gemini key is a pipeline that costs money on every push.

## Catch up

Every lab can be skipped. Here's how to get back on track.

**During the day:**

- Each lab README has hints for every step. When a step's time box runs out, the trainer shares the answer: paste it, run the step's check, and move on.
- The labs are independent: each one tests the finished app, not your earlier tests. Skip Lab 5.1 and Lab 5.2 still works. The only links are the CI jobs (Lab 5.4), which run every test, and `make test-all`.
- The capstone needs none of the labs: it runs the app, which is complete. Its Lab 5.5 needs only the given `client` fixture.
- Ask the trainer. Skipping a lab to stay with the group is a good choice; you can come back to it later.

**At the end of the day,** the trainer publishes the finished project. Get it with `git pull` (see the [repo README](../../README.md#how-solutions-arrive)). It appears next to your work as `classes/5-testing/solution/`. To catch up on one lab, copy that lab's files over yours. Run this from your `start/` folder:

```bash
# Example: take the finished Lab 5.2 files and check them
cp ../solution/tests/test_lab5_2_contracts.py ../solution/tests/test_lab5_2_containers.py tests/
cp ../solution/tests/containers.py tests/
make lab N=2
```

Use the "Files you edit" column above for the other labs. For Lab 5.4, copy `../solution/.github/workflows/ci.yml` to `.github/workflows/`. Copying replaces your version of those files, so commit or copy your own work first if you want to keep it.

## End-to-end capstone

The [capstone walkthrough](labs/capstone/README.md) starts the whole assistant (our API, pgvector and Redis) with `make e2e-up`, plays one technician's visit with `make e2e-demo`, and explains each of its 19 checks. In the wrap-up, the trainer runs it with the real mock C# ACL (`make e2e-up ACL=mock`), so you see one correlation id go from Python into C#. Then you prove one new feature, verify one rack connection, with three rehearsal photos (Lab 5.5). Pre-pull its images before class if you can: the walkthrough lists them. Then:

```bash
make e2e-up       # about 20–30 s once the images exist
make e2e-demo     # ✔ 19/19 checks passed
make lab N=5      # ✔ Lab 5.5   5/5 passing
make test-all     # 292 passed, 5 skipped, 1 xfailed
make e2e-down     # stop it all and delete its data
```

With Labs 5.0–5.4 done, `make check` ends with `281 passed, 6 skipped, 1 xfailed` (about 10 s). With the capstone's Lab 5.5 too: `286 passed, 6 skipped, 1 xfailed`.

## Clean up (end of the day)

In `start/`, stop what today started, so nothing keeps running on your laptop:

```bash
make e2e-down                                            # the end-to-end stack and its data
docker compose -f ../../../docker-compose.yml down -v   # the mock ACL, Postgres and Redis of earlier classes, if still running
```

It ends with `Network fielddx-course_default Resource is still in use`: your Dev Container is still on that network, so it stays. That's expected. Your code and `.env` stay. The Testcontainers containers are already gone: Ryuk removes them after every test run (check with `docker ps`).

## Reference

- [pytest vs xUnit cheat sheet](../../reference/pytest-vs-xunit.md) (new today) · [Glossary](../../reference/glossary.md) (today adds fixture scope, factory fixture, parametrize, skip, xfail, snapshot test, contract test, consumer-driven contract, Testcontainers, Ryuk, service container, CI, workflow, job, runner, `needs`, quality gate, flaky test, spy, end-to-end test and more) · [Tooling cheat sheet](../../reference/tooling-cheatsheet.md) · [Python vs C# cheat sheet](../../reference/python-vs-csharp.md)
- The recordings: [`data/recordings/rag/README.md`](../../data/recordings/rag/README.md). The golden questions and the planted traps: [`data/README.md`](../../data/README.md)
- Docker, ports and proxies: [SETUP.md](../../SETUP.md)
