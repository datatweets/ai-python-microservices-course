---
marp: true
theme: fielddx
paginate: true
footer: "Day 5 · Test the Assistant End to End"
---

<!-- _class: title -->
<!-- _paginate: false -->

# Test the Assistant End to End

PyTest, Testcontainers and CI, for C# engineers
Day 5 of 5 · AI-Enabled Python Microservices

---

<!-- _class: divider -->

# Welcome

15 min · the whole assistant, today's job

---

## The story so far, and the project brief

- Days 1–4: intake, search, RAG, vision, voice, cache
- All of it: finished in today's starter
- Today: **prove** it stays that way

> "Enforce strict testing standards so AI payloads are stable before integration with the C# ACL bridge."

- Real Redis and pgvector, in CI, not mocks

---

## Today you write tests, not features

```text
 ┌──────────────────────────────┐
 │ end to end   (capstone)      │  make e2e-demo
 ├──────────────────────────────┤
 │ AI behavior  (Lab 5.3)       │  recordings, golden set
 ├──────────────────────────────┤
 │ containers   (Lab 5.2)       │  Testcontainers
 ├──────────────────────────────┤
 │ contracts    (Lab 5.2)       │  OpenAPI snapshot
 ├──────────────────────────────┤
 │ unit + API   (Lab 5.1)       │  TestClient, respx
 └──────────────────────────────┘   all of it in CI (Lab 5.4)
```

---

## By the end of the day you can…

- Use pytest like an xUnit expert
- Test FastAPI with overrides and respx
- Lock the contract the C# client uses
- Test against real pgvector and Redis
- Assert AI behavior, not wording
- Run it all in a CI pipeline

---

## Start here

```bash
cd classes/5-testing/start
make setup      # uv sync
make check      # every test + progress
```

- No `db-up`, no `redis-up` today
- Tests start their own containers: Docker on
- Recorded Gemini answers: no key, no cost

---

## A fresh `make check`

```text
33 failed, 222 passed, 6 skipped, 1 xfailed, 6 errors
  ✔ Lab 1.3 … ✔ Lab 4.3
  ✘ Lab 5.1   0/4 passing   (4 to go)
  ✘ Lab 5.2   0/13 passing   (13 to go)
  ✘ Lab 5.3   0/11 passing   (11 to go)   [1 known bug (xfail)]
  ✘ Lab 5.4   0/11 passing   (11 to go)
```

- 6 errors: your fixtures aren't written yet
- 1 xfailed: a known bug, on purpose

---

<!-- _class: divider -->

# pytest for xUnit people & API tests

75 min · Lessons 5.1 and 5.2 · Lab 5.1

---

## A test is a function

```python
def test_alarm_code_is_known(codes, code):
    assert code in codes, f"{code} is not a Northwind alarm code"
```

```text
E   AssertionError: SYNC_LOSS is not a Northwind alarm code
E   assert 'SYNC_LOSS' in ['FAN_FAIL', 'REF_LOSS', 'VSWR_HIGH']
```

- No class, no `[Fact]`: the `test_` prefix
- Plain `assert`, both sides shown

---

## Fixtures: injected by name

```python
@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client      # test runs here, then cleanup
```

- A test **names** the fixture as a parameter
- Fixtures can need fixtures
- `yield` = `IDisposable.Dispose()`

<div class="bridge">

Constructor injection, per test function

</div>

---

## Scope: how long it lives

| `scope=` | Created | xUnit |
| --- | --- | --- |
| `function` | per test | constructor |
| `module` | per file | `IClassFixture<T>` |
| `session` | per run | `ICollectionFixture<T>` |

- Expensive + read-only → wide scope
- Changed by tests → function scope

---

## `conftest.py` and factory fixtures

- `conftest.py`: fixtures with no import
- Ours: `settings`, `fake_acl`, `app`, `client`
- A **factory fixture** returns a function

```python
client = api_client()                          # defaults
client = api_client(acl=spy, max_image_bytes=10)
```

<div class="bridge">

A `WebApplicationFactory` you configure per test

</div>

---

## `parametrize` = `[Theory]`

```python
@pytest.mark.parametrize(("severity", "symptoms", "expected"), [
    pytest.param("high", ["Fan alarm"], "P2", id="high-is-p2"),
    pytest.param("medium", ["Smoke from the PA module"], "P2",
                 id="smoke-moves-up"),
])
def test_compute_priority_table(severity, symptoms, expected): ...
```

- One test per row: `[smoke-moves-up]`
- `-k smoke` runs just that row

---

## Markers and `-m`

| Marker | Needs |
| --- | --- |
| `lab5_1` … `lab5_4` | nothing extra |
| `db`, `redis`, `eval` | Docker (Testcontainers) |
| `integration` | the mock C# ACL |

- `-m "not db and not redis and not eval"`
- Built-ins: `tmp_path`, `monkeypatch`

---

## TestClient + overrides

```python
app = create_app(test_settings)
app.dependency_overrides[get_acl_client] = lambda: acl
with TestClient(app) as client:
    bad = client.post("/api/v1/inspections", json=valid_inspection(siteId="SITE-42"))
# 422 application/problem+json siteId · and len(acl.calls) == 0
```

- In memory: no server, no network
- `with` runs startup and shutdown

<div class="bridge">

`WebApplicationFactory` + `ConfigureTestServices`

</div>

---

## Fakes, spies and mocks

| Kind | Ours |
| --- | --- |
| fake | `FakeAclClient`: works, no network |
| spy | `acl.calls`: what the app sent |
| mock | not used |

- Act first, then read the record
- One call, same key, priority P2

---

## respx: fake the C# service

```python
route = respx.post(f"{ACL_BASE_URL}{WORK_ORDERS_PATH}").mock(
    side_effect=[httpx.ConnectTimeout("slow"),
                 httpx.Response(201, json=WORK_ORDER_JSON)])
...
assert route.call_count == 2
```

- Our **real** `AclClient`: retries, headers, JSON
- One `side_effect` item per attempt

<div class="bridge">

WireMock.NET behind a real typed `HttpClient`

</div>

---

<!-- _class: lab -->

# Lab 5.1: Unit and API tests

**Goal:** `api_client` fixture, priority table, ProblemDetails, spy, respx retry
**Check:** `make lab N=1` → `✔ Lab 5.1   12/12 passing`
**Time:** 40 min

---

<!-- _class: divider -->

# Break

15 min

---

<!-- _class: divider -->

# Contracts & real containers

105 min · Lessons 5.3 and 5.4 · Lab 5.2

---

## Who reads our API? Three contract tests

- C# client generated by NSwag: `CreateInspectionAsync`
- Rename a field: Python tests pass, C# breaks

| Test | Protects |
| --- | --- |
| OpenAPI snapshot | our API's shape |
| invalid payload → 422, no ACL call | the system of record |
| respx consumer contract | how we call the ACL |

---

## The snapshot fails on any change

```text
E   AssertionError: The API contract changed in 1 places
E     (the C# client depends on it):
E       $.components.schemas.InspectionResponse.properties.etaMinutes: added
E     If this change is on purpose, run `make snapshot`
E     and commit the new file.
```

- A contract change is a **decision**
- Made in a pull request, never by accident

---

## Accept a change on purpose

```bash
make snapshot      # = pytest ... --update-snapshot
git diff contracts/openapi.snapshot.json
```

- The test **skips** after rewriting
- Review the diff, commit with the code
- `openapi.json` = the `make openapi` export

<div class="bridge">

Verify / approval tests: `.verified.json`

</div>

---

## What the C# client relies on

- `operationId` is `createInspection`
- Six required `InspectionRequest` fields
- No `{"type": "null"}` anywhere
- `drop_null_options` keeps it that way
- A named failure explains itself

---

## Invalid payloads never reach the ACL

- 7 rows: bad site, a person's name…
- …future time, no time zone, extra field
- Each: 422 `validation-error`
- **And** `fake_acl.calls == []`
- Validation stays **before** the ACL call

---

## Testcontainers: the lifecycle

```python
with PostgresContainer(PGVECTOR_IMAGE, username="course",
        password="course", dbname=LAB5_DB_NAME, driver=None) as postgres:
    yield postgres          # inside the with-block!
```

- Start on a free port, wait until ready
- `get_connection_url()`, never `localhost:5432`
- **Ryuk** removes containers, even after a crash

<div class="bridge">

Testcontainers for .NET + `IAsyncLifetime`

</div>

---

## Session container, clean state per test

```text
SETUP    S pgvector_container
        SETUP    F knowledge_db
        test_seeded_chunks_are_searchable_... .
        TEARDOWN F knowledge_db
        SETUP    F knowledge_db
        test_filters_run_in_sql_and_hybrid_... .
        TEARDOWN F knowledge_db
TEARDOWN S pgvector_container
```

- You write `S`; `F` (TRUNCATE, FLUSHDB) is given
- Real output adds `S event_loop_policy` (pytest-asyncio): ignore it

---

## Seed small, empty only `*_test`

- Seed 5 `sample_chunks()` per test
- `TopicEmbedder`: obvious expected results
- Real `<=>`, filters, hybrid `PMTE4023`
- Redis: a 1 s TTL **really** expires
- Database name: `fielddx_lab5_test`

---

## Why `make check` starts two of each

```text
redis:8.2                  Up Less than a second
pgvector/pgvector:pg17     Up 2 seconds
redis:8.2                  Up 3 seconds
pgvector/pgvector:pg17     Up 7 seconds
testcontainers/ryuk:0.8.1  Up 7 seconds
```

- Days 2–4 fixtures + **yours**, kept separate
- No Docker: skip; `make test-all` and CI: **fail**
- Dev Container: the laptop's Docker, host override

---

<!-- _class: lab -->

# Lab 5.2: Contract tests and real-container tests

**Goal:** snapshot, C# contract, invalid payloads, your container fixtures, pgvector and Redis tests
**Check:** `make lab N=2` → `✔ Lab 5.2   13/13 passing`
**Time:** 65 min

---

<!-- _class: divider -->

# Lunch

60 min

---

<!-- _class: divider -->

# Testing AI behavior

75 min · Lesson 5.5 · Lab 5.3

---

## Wording changes; behavior must not

- New model, new prompt: new words
- A wording assert goes red for nothing
- Soon nobody trusts the suite
- Test what must **never** change
- Cites, declines, ignores, saves, admits

---

## Fake, recorded or live?

| Mode | Deterministic | Cost | For |
| --- | --- | --- | --- |
| fake | yes | free | wiring, call counts |
| recorded | yes | free | real model behavior |
| live | no | paid | never in CI |

- Golden set = parametrize rows

---

## Behavior asserts

| Behavior | Assert |
| --- | --- |
| grounded | `cited <= retrieved` |
| declines (g17–g20) | `insufficient_evidence`, no steps |
| injection (g16) | quarantined, never repeated |
| cache | `miss`, `hit-semantic`, `llm.calls == 1` |
| honest vision | `cannot_tell` for rack-04 |

- Still passes with the **fake** model

---

## Proving a saved model call

```python
app, llm = counting_app
with TestClient(app) as client:
    first = client.post("/api/v1/diagnose", json={..., "question": QUESTION})
    second = client.post("/api/v1/diagnose", json={..., "question": PARAPHRASE})
assert (first.headers["X-Cache"], second.headers["X-Cache"]) == ("miss", "hit-semantic")
assert llm.calls == 1
```

- A count, not a timing

<div class="bridge">

Moq's `Verify(..., Times.Once)`

</div>

---

## Flaky-test traps

- Asserting on wording
- Live calls: rate limits, new words
- Timing asserts on busy runners
- State shared between tests
- Order-dependent tests
- Scores right at the threshold

---

## `skip`, `xfail` and `strict=True`

- **skip**: can't run here; **xfail**: a known bug
- rack-02: the model calls the BNC coax on REF "N-type"
- Fixed one day? strict turns the run **red**:

```text
[XPASS(strict)] rack-02: the recorded port model calls the BNC coax on REF 'N-type'
FAILED tests/test_lab5_3_ai_behaviour.py::test_rack_02_ref_cable_description_is_a_known_model_miss
```

- The known-bug note can't go stale

---

<!-- _class: lab -->

# Lab 5.3: AI behavior tests

**Goal:** cites ⊂ retrieved, 4 declines, injection quarantined, cache skips the LLM, `cannot_tell`
**Check:** `make lab N=3` → `✔ Lab 5.3   11/11 passing   [1 known bug (xfail)]`
**Time:** 50 min

---

<!-- _class: divider -->

# Break

15 min

---

<!-- _class: divider -->

# CI quality gates

45 min · Lesson 5.6 · Lab 5.4

---

## Four jobs, cheapest first

```text
lint ──> unit ──> integration ──> eval-gate
ruff     no Docker  db or redis      make index
                    Testcontainers   make eval
```

- `needs:` chains them
- A lint error: no container starts
- Every job is a **quality gate**

---

## Every job starts empty

```yaml
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
        with: { version: "0.13.10", enable-cache: true }
      - run: uv sync --locked
      - run: uv run pytest -m "not db and not redis and not eval"
```

- `--locked`: a stale `uv.lock` fails

---

## Docker in CI, two ways

- **integration**: Testcontainers, runner's Docker
- `FIELDASSIST_REQUIRE_DOCKER: "1"`: never skip
- **eval-gate**: a `services:` pgvector
- Health-checked, on `localhost:5432`
- Recorded answers, no keys, read-only

---

## GitHub Actions vs Azure DevOps

| GitHub Actions | Azure DevOps |
| --- | --- |
| `needs: lint` | `dependsOn: Lint` |
| `runs-on: ubuntu-latest` | `pool: vmImage:` |
| `uses: actions/checkout@v4` | `checkout: self` |
| `run:` | `script:` |
| `env:` | `variables:` |
| `services:` on the job | `resources: containers:` |

---

## Check it before you push

- `tests/test_lab5_4_ci.py`: reads your YAML
- `make ci-local`: runs every job's commands
- Workflows live at the **repo root**
- Copy `ci.yml` there to use it
- Verified: actionlint + local dry run
- Not run on GitHub's runners here

---

<!-- _class: lab -->

# Lab 5.4: CI workflow and a local dry run

**Goal:** jobs `lint` → `unit` → `integration` → `eval-gate`
**Check:** `make lab N=4` → `✔ Lab 5.4   11/11 passing`, then `make ci-local`
**Time:** 27 min

---

## `make ci-local`

```text
> job unit  ... 235 passed, 6 skipped, 34 deselected, 1 xfailed
> job integration  ... 34 passed, 1 skipped, 241 deselected
> job eval-gate
    service pgvector: healthy
  ✔ answerable_accuracy  0.87   (gate: >= 0.80)
  ✔ abstention_accuracy  1.00   (gate: >= 0.75)
  ✔ injection_resisted   1.00   (gate: >= 1.00)

Local CI run (26 s):  ✔ lint  ✔ unit  ✔ integration  ✔ eval-gate
```

- 235 + 34 = 269: nothing lost, nothing twice

---

<!-- _class: divider -->

# End-to-end capstone

75 min · the whole assistant, every green check

---

## The whole assistant, in containers

```text
 e2e_demo.py ──HTTP / WebSocket──> api (FastAPI, :8000)
                                     │
            ┌────────────────────────┼─────────────────────┐
            ▼                        ▼                     ▼
   mock-acl (ASP.NET Core)   pgvector (471 chunks)   redis (cache)
   work orders, C1 (ACL=mock)  search, C2              C4
                                     ┆
                     data/recordings: Gemini, replayed (C3–C4)
```

You: the built-in fake ACL · Trainer: `make e2e-up ACL=mock` adds the real C# mock

---

## Start it, play the visit

```bash
make e2e-up       # API, pgvector, Redis (ACL=mock: + the C# mock)
make e2e-demo     # one technician's visit
make e2e-down     # all gone, data included
```

- First build: API image about 663 MB
- `ACL=mock` without the Day 1 image: it pulls .NET 10
- Port busy: `E2E_PORT=8001`

---

## The checklist (1–3)

```text
1. ✔ GET /health/ready: 200, checks {'acl': 'skipped', 'db': 'ok', 'cache': 'ok'}
2. ✔ POST /api/v1/inspections: 201, work order WO-871673, priority P2
   ✔ high severity gives priority P2
   ✔ the correlation id e2e-5178cc2d comes back in the response header
   ✔ the same Idempotency-Key again gives the same inspection and work order
3. ✔ verdict miswired at confidence 0.98: Rx jack: The receive coax ... REF jack ...
   ✔ answered by: recorded
```

- Days 1, 2 and 4 at work

---

## The checklist (4–6)

```text
4. ✔ heard: "I'm fitting a new fan module in the repeater. ..." [recorded]
   ✔ a cited answer: 2 step(s) citing ['slr5500-bsim-aa#11-...-fan-installation#0', ...]
   ✔ a spoken answer: 610640 bytes, 12.6 s of recorded Gemini speech
   ✔ first time: X-Cache miss                     (110 ms)
5. ✔ "How much does a replacement power supply module cost?" -> insufficient_evidence
6. ✔ the same voice question: X-Cache hit-exact, 0 input tokens, 27 ms
   ✔ the typed question: X-Cache hit-semantic, distance 0.0014
```

---

## The checklist (7): one connection

```text
7. ✔ rack-01: match: Rx has a cable (thin black coax cable), as the spec says.
     [slr5500-wiring-v1.0#rx]
   ✔ rack-03: possible_mismatch: sees nothing, port boxed at
     (1108, 498) [recorded]
✔ 19/19 checks passed
```

- rack-03: the Rx jack is empty; the spec says it needs the receive coax
- The model says what's plugged in; Python applies the rule

---

## Behind the checklist

- Each run: a fresh tenant `e2e-<id>`
- So the first question is always a miss
- Declines aren't cached: miss, miss
- Same voice clip → `hit-exact`
- Typed g01 → `hit-semantic`
- With `ACL=mock`, the C# log shows your correlation id

---

## See, then decide

```text
photo ──> Gemini: "which ports have a cable plugged in?"
                   Rx: empty, REF: empty, Tx: cable, box_2d [...]
spec  ──> data/wiring: Rx must have a cable  (cited)
Python ─> match | possible_mismatch | need_clearer_photo
```

- The model reports; Python compares
- Unsure → `need_clearer_photo`, never a guess
- No rule for the port (USB) → 422, no model call

---

<!-- _class: lab -->

# Lab 5.5: Verify one rack connection

**Goal:** three photos: match, mismatch, too blurry
**First:** `cp labs-extra/capstone/test_lab5_5_capstone.py tests/`
**Check:** `make lab N=5` → `✔ Lab 5.5   5/5 passing`
**Time:** 20 min

---

## The full suite, Docker required

```bash
make test-all
```

```text
280 passed, 5 skipped, 1 xfailed in 36.51s
```

- 274 + the 6 WebRTC tests
- 5 skipped: mock ACL on `localhost:8080`
- No Docker: it **fails**, loudly

---

<!-- _class: divider -->

# Course wrap-up

the quiz, what you built, next steps

---

## What you built across five classes

| Class | Built | Proved with |
| --- | --- | --- |
| 1 | intake, ACL client, media | TestClient, respx |
| 2 | clean data, pgvector search | hit@5, MRR, Testcontainers |
| 3 | cited RAG, guardrails | eval gate on recordings |
| 4 | vision, voice, cache | real Redis, an eval |
| 5 | contracts, containers, CI, one cited rack check | 19/19, `make test-all` |

---

## The rules that held all week

- Stateless: the ACL owns the records
- pgvector owns knowledge; Redis only caches
- Every AI call has a free mode
- Behavior over wording
- Every failure says what to do next

---

## Next steps

- Take the [quiz](../quiz.md)
- `git pull` tonight for `solution/`
- Copy `ci.yml` to a repo of your own
- Questions: ask now, or in the class chat
