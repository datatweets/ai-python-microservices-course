# Capstone: the whole assistant, end to end

**Goal:** start every part of the Field Diagnosis Assistant together, play one technician's visit through it, explain every green check, and run the full test suite · **Time:** 75 min (15:45–17:00, with the quiz and wrap-up) · **Files you'll edit:** none

## What you'll run

Five classes built five slices of one service. Today you start them all at once, in containers, as they'd run in a real environment: our API, the mock C# ACL, pgvector and Redis. A script then plays one technician's visit and prints a checklist:

```text
✔ 17/17 checks passed
```

Then `make test-all` runs every test, and you walk through the architecture you built.

## Before you start

- [ ] Docker is running, with at least 4 GB of free disk.
- [ ] Labs 5.1–5.4 aren't needed: the end-to-end run uses the app code, which is complete. (`make test-all` at the end does run your tests.)
- [ ] **The first `make e2e-up` builds images.** The API image is about 663 MB. The stack reuses the mock C# ACL image that `make acl-up` built (`<your course folder>-mock-acl`; the Makefile works the name out, so any clone name works, and `MOCK_ACL_IMAGE=...` overrides it). If you don't have that image, it also builds the mock C# ACL, which downloads the .NET 10 SDK (about 1 GB): before class or at the start of the lunch break, run `make acl-up` once (from this folder), or pull the images it needs:

  ```bash
  docker pull mcr.microsoft.com/dotnet/sdk:10.0
  docker pull mcr.microsoft.com/dotnet/aspnet:10.0
  docker pull python:3.12-slim
  ```

- [ ] Port 8000 is free (stop `make run`). If it's taken, add `E2E_PORT=8001` to **every** `make e2e-...` command below.
- [ ] **Dev Container or laptop terminal: both work** (both tested). In the Dev Container, the containers run on your laptop's Docker, and the Makefile handles the two differences for you: it mounts `data/` by its laptop path (`LOCAL_WORKSPACE_FOLDER`, which the Dev Container sets), and `make e2e-demo` calls `http://host.docker.internal:8000` instead of `localhost` (another one: `make e2e-demo SERVER=http://...`). Your browser still opens <http://localhost:8000/docs>. Stay on one side, though: `uv` or `make` in a **laptop** terminal inside this `start/` folder replaces the Dev Container's Linux `.venv` with a macOS or Windows one (and the other way round). If you must use both, prefix the laptop commands: `UV_PROJECT_ENVIRONMENT=.venv-host make e2e-demo`.

## The architecture you built

```mermaid
flowchart LR
    tech["Technician app<br/>(scripts/e2e_demo.py)"]
    subgraph stack["make e2e-up: one compose network"]
        direction LR
        api["Field Diagnosis Assistant<br/>FastAPI · our Python service<br/>published on localhost:8000"]
        acl["mock C# ACL<br/>ASP.NET Core<br/>http://mock-acl:8080"]
        pg[("pgvector<br/>477 chunks<br/>pgvector:5432")]
        redis[("Redis 8<br/>semantic cache<br/>redis:6379")]
    end
    rec[["data/recordings<br/>real Gemini answers,<br/>replayed: no key, no cost"]]
    tech -->|"HTTP: inspection, photo,<br/>typed question"| api
    tech -->|"WebSocket: voice"| api
    api -->|"work orders (Class 1)"| acl
    api -->|"hybrid search (Class 2)"| pg
    api -->|"answer cache (Class 4)"| redis
    api -.->|"RAG, vision, STT, TTS<br/>(Classes 3–4)"| rec
```

| Part | Built in | What it does in this run |
| --- | --- | --- |
| Intake API, ProblemDetails, correlation IDs, `AclClient` with retries | Class 1 | registers the inspection as a work order with the C# ACL |
| Flatten, redact, chunk, embed, pgvector hybrid search | Class 2 | the `api` container loads the 477 shipped chunks on start, then searches them |
| LangChain RAG chain, guardrails, eval gate | Class 3 | cited steps, or a polite decline |
| Rack-photo check, voice WebSocket (STT → RAG → TTS), Redis semantic cache | Class 4 | reads the photo, hears the question, speaks the answer, serves repeats from Redis |
| Unit, contract, container and behavior tests, CI | Class 5 | `make test-all` and `make ci-local` prove all of the above |

Only the API is published on your laptop. The other services talk by service name on the compose network (`http://mock-acl:8080`, `pgvector:5432`, `redis:6379`), so they never clash with a `make acl-up`, `db-up` or `redis-up` you already have running.

## Steps

### Step 1: Start everything

```bash
cd classes/5-testing/start
make e2e-up
```

It builds the API image from this folder's `Dockerfile`, starts four containers from `compose.e2e.yml`, and waits until each one is healthy. The end of the output:

```text
 Container fielddx-e2e-pgvector-1 Healthy
 Container fielddx-e2e-mock-acl-1 Healthy
 Container fielddx-e2e-redis-1 Healthy
 Container fielddx-e2e-api-1 Healthy
✔ The assistant is up on http://localhost:8000 (docs at /docs). Next: make e2e-demo
```

Once the images exist, this takes about 20–30 seconds. The API container runs `python -m app.ingest.build --embedder precomputed` before it serves, like a migration step before an app starts, so its log starts with `Plan: 477 to insert, 0 to update, 0 to delete, 0 unchanged`. It is "healthy" only when `GET /health/ready` returns 200, which means the C# ACL and the database both answer (Class 1's readiness check, with Class 2's database ping). It also reports the Redis cache (Class 4's check), but a cache problem never makes the API unready: answers just bypass the cache.

Open <http://localhost:8000/docs>: the same Swagger UI as in Class 1, now with every endpoint from Classes 1–4.

### Step 2: Play one technician's visit

```bash
make e2e-demo
```

This is a real run, in full:

```text
End-to-end run 57fe7ef2 against http://localhost:8000

1. The assistant is up
  ✔ GET /health/ready: 200, checks {'acl': 'ok', 'db': 'ok', 'cache': 'ok'}

2. Submit an inspection (registered with the C# ACL)
  ✔ POST /api/v1/inspections: 201, work order WO-000101, priority P2
  ✔ high severity gives priority P2
  ✔ the correlation id e2e-57fe7ef2 comes back in the response header
  ✔ the same Idempotency-Key again gives the same inspection and work order

3. Rack photo (rack-04-px50-fan-unplugged.png)
  ✔ verdict miswired at confidence 0.99: J7 FAN: The fan tray lead plug is lying outside the J7 FAN socket, leaving the socket pins exposed.
  ✔ answered by: recorded

4. Voice question over the WebSocket (q01-fan-alarm, with speech)
  ✔ the voice WebSocket answered
  ✔ heard: "The cooling fan on the amplifier stopped and the fan light is blinking red. What should I check first?" [recorded]
  ✔ a cited answer: 1 step(s) citing ['rx-200-manual-v3.1#5-troubleshooting-5-1-pa-fan-alarm-pa-fan-fail#0']
  ✔ answered by: recorded (a replayed Gemini answer)
  ✔ a spoken answer: 376828 bytes, 7.7 s of recorded Gemini speech
  ✔ first time: X-Cache miss
     (round trip 142 ms)

5. An unsupported question (q06-warranty-out-of-scope)
  ✔ "What is the warranty period on an RX-300?" -> insufficient_evidence, no steps

6. Ask again: served from the cache
  ✔ the same voice question: X-Cache hit-exact, 0 input tokens, 31 ms
  ✔ the same steps as the first answer
  ✔ the typed question: X-Cache hit-semantic, distance 0.0224, saved 1688 tokens

✔ 17/17 checks passed
```

Your run id, work-order number and timings differ. Everything else should match. The script exits with 0 only if every line is ✔, so it could be a CI step too.

### Step 3: Explain every green check

Read the checklist one line at a time. For each line, name the code that made it pass.

**1. The assistant is up**

| Check | What it proves | Built in |
| --- | --- | --- |
| `GET /health/ready: 200, checks {'acl': 'ok', 'db': 'ok', 'cache': 'ok'}` | The readiness probe calls the real ACL over HTTP (`acl_mode=http`), pings Postgres, and checks that Redis is a Redis 8 with vector search. A Kubernetes readiness probe would use the same endpoint. | Class 1 (`/health/ready`), Class 2 (the `db` check) |

**2. Submit an inspection**

| Check | What it proves | Built in |
| --- | --- | --- |
| `201, work order WO-000101, priority P2` | Validation passed, and `AclClient` registered a work order with the **real** ASP.NET Core mock, over HTTP, on the compose network | Class 1, Labs 1.3–1.4 |
| `high severity gives priority P2` | `compute_priority`: the table you tested in Lab 5.1 | Class 1; tested in Lab 5.1 |
| `the correlation id e2e-… comes back` | The middleware echoed `X-Correlation-ID`, and the same id is in the mock ACL's log (Step 4) | Class 1, Lesson 1.5 |
| `the same Idempotency-Key again gives the same inspection and work order` | `uuid5(key)` gives the same `inspectionId`, and the ACL answered 200 with the same work order instead of creating a second one. A retry after a timeout is safe. | Class 1, Lab 1.4 |

**3. Rack photo**

| Check | What it proves | Built in |
| --- | --- | --- |
| `verdict miswired at confidence 0.99: J7 FAN: ...` | Upload, magic-byte check, downscaling, then a structured `RackCheck` from the vision model: the unplugged fan lead on rack-04 | Class 1 (upload), Class 4 (Lab 4.1) |
| `answered by: recorded` | The vision answer is a real Gemini answer replayed by image sha256: no key, no cost | Class 4 |

**4. Voice question**

| Check | What it proves | Built in |
| --- | --- | --- |
| `the voice WebSocket answered` | The client streamed 1-second PCM16 frames, each acknowledged, then `{"type": "end"}` | Class 1 (audio streaming), Class 4 (Lab 4.2) |
| `heard: "The cooling fan ..." [recorded]` | Speech-to-text turned the audio into a transcript (recorded, keyed by the audio's sha256) | Class 4 |
| `a cited answer: 1 step(s) citing [...]` | The transcript went through the **whole** RAG chain: hybrid search in pgvector, the grounded prompt, structured output, the guardrails. The script checks every cited id is one of the answer's listed sources. Lab 5.3 tests the stronger rule: cited ⊂ retrieved. | Classes 2–3; tested in Lab 5.3 |
| `answered by: recorded (a replayed Gemini answer)` | The prompt matched a recording exactly. A `recording-miss` warning would mean the prompt changed (Class 3's fixed `<source>` format). | Class 3 |
| `a spoken answer: 376828 bytes, 7.7 s of recorded Gemini speech` | Text-to-speech returned a WAV file, and the script checked it is byte-for-byte one of the recorded answers | Class 4 |
| `first time: X-Cache miss` | A new tenant (`e2e-<run id>`) starts with an empty cache, so the first question really ran the model | Class 4 (Lab 4.3) |

**5. An unsupported question**

| Check | What it proves | Built in |
| --- | --- | --- |
| `"What is the warranty period on an RX-300?" -> insufficient_evidence, no steps` | The assistant declined instead of guessing. The manuals have RX-300 pages, but none gives a warranty period. | Class 3 (Lab 3.3); tested in Lab 5.3 (g17) |

**6. Ask again**

| Check | What it proves | Built in |
| --- | --- | --- |
| `the same voice question: X-Cache hit-exact, 0 input tokens, 31 ms` | The same clip gives the same transcript, so the exact-match key hit. No model call: 0 tokens, and about 31 ms instead of about 142 ms. | Class 4 |
| `the same steps as the first answer` | The cache returned the stored answer, unchanged | Class 4 |
| `the typed question: X-Cache hit-semantic, distance 0.0224, saved 1688 tokens` | Golden g01, typed, words the question differently from the spoken one. Its embedding is within 0.12 (cosine distance) of the cached one, so it's a semantic hit, saving about 1,700 tokens. | Class 4; tested in Lab 5.3 (paraphrase) |

### Step 4: Look behind the checklist

Run it again:

```bash
make e2e-demo
```

```text
End-to-end run 0d24c4fd against http://localhost:8000
  ✔ POST /api/v1/inspections: 201, work order WO-000102, priority P2
  ...
  ✔ first time: X-Cache miss
  ...
✔ 17/17 checks passed
```

The voice question is a **miss** again, not a hit. Each run uses a fresh tenant, `e2e-<run id>`, and the cache is isolated per tenant (Lab 5.2's tenant test). Without that, a second run would start with a hit and the "first time" check would fail: a flaky end-to-end test, caused by shared state.

**Declines aren't cached.** Ask the warranty question twice with the same tenant and look at `X-Cache`:

```bash
for i in 1 2; do
  curl -s -o /dev/null -D - localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' \
    -H 'X-Tenant-ID: e2e-declinetest' \
    -d '{"model":"RX-300","question":"What is the warranty period for an RX-300?"}' | grep -i x-cache
done
```

```text
x-cache: miss
x-cache: miss
```

Both are misses. The cache stores only real, answered responses (`is_cacheable` in `app/services/cache.py`): no declines and no fake fallbacks. A decline is cheap to repeat, and caching it could keep serving "not enough evidence" after the manuals are fixed.

**The C# side saw it too.** The mock ACL's log has your correlation id and the idempotent replay (`201`, then `200` for the same key):

```bash
make e2e-logs      # Ctrl+C to stop following
```

```text
mock-acl-1  | 10:08:18 info: Program[0] correlationId=e2e-0d24c4fd POST /acl/v1/work-orders -> 201 key=e2e-0d24c4fd
mock-acl-1  | 10:08:18 info: Program[0] correlationId=e2e-0d24c4fd POST /acl/v1/work-orders -> 200 key=e2e-0d24c4fd
```

One id follows the request from the technician's app, through Python, into C#. That's what a support engineer searches for.

### Step 5: The full suite, with Docker required

```bash
make test-all
```

```text
================== 256 passed, 5 skipped, 1 xfailed in 38.64s ==================
================================= Lab progress =================================
  ...
  ✔ Lab 5.1   12/12 passing
  ✔ Lab 5.2   13/13 passing
  ✔ Lab 5.3   11/11 passing   [1 known bug (xfail)]
  ✔ Lab 5.4   11/11 passing
```

That's every test: `make check`'s 250, plus the 6 optional WebRTC tests (`make test-all` installs their packages). It takes about 35–40 s. The 5 skipped tests are Class 1's mock-ACL integration tests, which look for the ACL on `localhost:8080`; the end-to-end ACL isn't published there. `make acl-up` first would run them too.

`make test-all` sets `FIELDASSIST_REQUIRE_DOCKER=1`. Without Docker it doesn't go green by skipping. It fails, loudly:

```text
Docker is not running, and `make test-all` needs it for the database tests. Start Docker Desktop (or use the Dev Container) and run again.
============ 222 passed, 5 skipped, 1 xfailed, 34 errors in 23.44s =============
```

### Step 6: Stop everything

```bash
make e2e-down
```

It stops and removes the four containers, their network and their data volumes. It's all throwaway: the index is rebuilt from `data/` on the next `make e2e-up`. The API image stays, so the next start is quick. Remove it with `docker rmi fielddx-class5:e2e` when you're done with the course.

## What you built across the five classes

| Class | You built | You proved it with |
| --- | --- | --- |
| 1. FastAPI & Pydantic | validated intake, priority, ProblemDetails, correlation IDs, a retrying `AclClient`, image upload, audio streaming | `TestClient`, respx consumer contracts, the mock C# ACL |
| 2. Vector search | flattening and redaction of legacy data, chunks with provenance, embeddings, pgvector hybrid search | hit@5 and MRR on a golden set, your first Testcontainers test |
| 3. LangChain RAG | a cited, structured `/diagnose` answer; guardrails for citations, abstention, injection and unsupported claims | an eval gate (0.87 / 1.00 / 1.00) on recorded Gemini answers |
| 4. Multimodal | rack-photo checks, voice in and spoken answers out, a tenant-safe Redis semantic cache | a "confidently wrong" photo caught by an eval, cache tests on real Redis |
| 5. QA & integration | contract tests for the C# client, real-container tests, AI behavior tests, a CI pipeline | `make test-all`, `make ci-local`, and this 17/17 run |

And the rules that held all week: the service is **stateless** (the ACL owns records, pgvector owns knowledge, Redis is only a cache); every AI call has a free, deterministic mode; and every test says what to do when it fails.

## Stretch goals (if you finish early)

- `FIELDASSIST_LLM_PROVIDER=gemini make e2e-up` would switch the stack to live Gemini (with a key in your environment). **Don't** do it unless your trainer says so: the demo then makes paid calls, and the words, timings and some checks change. Reading `compose.e2e.yml` to see how the setting reaches the container is free.
- `make e2e-demo` exits 1 on any ✘. Add it as a fifth CI job that `needs: eval-gate`, and think about what the runner would need: Docker Compose and the mock ACL image.
- Stop the mock ACL while the stack runs (`docker stop fielddx-e2e-mock-acl-1`) and run `make e2e-demo`. Which checks fail first, and what does `/health/ready` say? Then `make e2e-down` and `make e2e-up` again.

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `Bind for 0.0.0.0:8000 failed: port is already allocated` | `make run` (or something else) uses port 8000 | Stop it, or `make e2e-up E2E_PORT=8001`, then `make e2e-demo E2E_PORT=8001` |
| `✘ could not talk to http://localhost:8000 (ConnectError: ...)` (or `host.docker.internal:8000` in the Dev Container) | The stack isn't up, or it's on another port | `make e2e-up` first; use the same `E2E_PORT` for both commands |
| `Bind for 0.0.0.0:8000 failed` only in the Dev Container | VS Code forwards the container's port 8000 to the same laptop port | `make e2e-up E2E_PORT=8001`, then `make e2e-demo E2E_PORT=8001` |
| `ModuleNotFoundError` or a rebuilt `.venv` after switching between the laptop and the Dev Container | Both sides used the same `.venv` | Stay on one side, or `UV_PROJECT_ENVIRONMENT=.venv-host` on the laptop; `make setup` repairs it |
| `make e2e-up` sits at "Building" for minutes | The first build downloads base images and installs packages | Wait; pre-pull the images listed in "Before you start" |
| `GET /health/ready: 503` | The API started before the ACL or the database was ready, or one of them stopped | `make e2e-logs`; `make e2e-down && make e2e-up` |
| `first time: X-Cache hit-exact` (✘) | Two demo runs shared a tenant: an edited script, or a fixed `X-Tenant-ID` | Use the script unchanged: it makes a new tenant every run |
| `answered by: fake` and a `recording-miss` warning | The stack runs with a different provider or changed data | Unset `FIELDASSIST_LLM_PROVIDER` and run `make e2e-down && make e2e-up` |
| `make test-all` fails with `Docker is not running, and make test-all needs it ...` | Docker is off | Start Docker; `make check` skips instead of failing |
