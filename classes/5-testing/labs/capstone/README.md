# Capstone: the whole assistant, end to end

**Goal:** start every part of the Field Diagnosis Assistant together, play one technician's visit through it, explain every green check, prove one new feature (verify one rack connection) with three photos, and run the full test suite · **Time:** 75 min (15:45–17:00, with the quiz and wrap-up) · **Files you'll edit:** `tests/test_lab5_5_capstone.py`, copied in from `labs-extra/capstone/` (Step 5)

## What you'll run

Five classes built five slices of one service. Today you start them all at once, in containers, as they'd run in a real environment: our API, the mock C# ACL, pgvector and Redis. A script then plays one technician's visit and prints a checklist:

```text
✔ 19/19 checks passed
```

The last two checks are a new feature that puts Classes 1–4 together: **verify one visible rack connection**. A technician uploads a photo and names one port (say, `TX OUT`). The vision model says only what it sees at the cable's ends. Plain Python compares that with the approved wiring spec and answers `match`, `possible_mismatch` or `need_clearer_photo`, with a citation. In Step 5 you prove it with three rehearsal photos, as a field team would.

Then `make test-all` runs every test, and you walk through the architecture you built.

## Before you start

- [ ] Docker is running, with at least 4 GB of free disk.
- [ ] Labs 5.1–5.4 aren't needed: the end-to-end run uses the app code, which is complete. (`make test-all` at the end does run your tests.) Step 5 needs no Docker.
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
| Verify one connection: the model sees, Python decides, the wiring spec is cited | Capstone (given) | checks the TX OUT jumper on two photos: one right, one swapped |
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

7. Verify one connection (TX OUT against the RX-200 wiring spec)
  ✔ rack-01: match: TX OUT goes to TX IN, as the spec says. [rx-200-wiring-v3.1#tx-out]
  ✔ rack-03: possible_mismatch: sees RX OUT, port boxed at (449, 368) [recorded]

✔ 19/19 checks passed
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

**7. Verify one connection**

| Check | What it proves | Built in |
| --- | --- | --- |
| `rack-01: match: TX OUT goes to TX IN, as the spec says. [rx-200-wiring-v3.1#tx-out]` | Upload checks, image preparation, then the model's observation compared with `data/wiring/rx-200-wiring.md` by plain Python. The rule is cited, like a RAG answer. | Classes 1, 3, 4; tested in Step 5 |
| `rack-03: possible_mismatch: sees RX OUT, port boxed at (449, 368) [recorded]` | The photo Class 4's rack check got wrong (it said `ok`) is now caught. The model also returns where the port is, so an app can draw a box around it. | Class 4; tested in Step 5 |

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
✔ 19/19 checks passed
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

### Step 5: Verify one rack connection (Lab 5.5)

Section 7 of the checklist is a feature you haven't seen yet. It's given and complete: `POST /api/v1/inspections/{inspectionId}/verify-connection`. Your job is the one a QA engineer does before a feature goes to the field: rehearse it with known photos and pin down what it does.

**Why it's built this way.** In Class 4, one prompt asked the model "is this rack wired right?", and it said `ok` for rack-03, where TX and RX are swapped. You kept that visible with an `xfail` in Lab 5.3. This feature splits the job in two:

```text
photo ──> Gemini: "what is each cable plugged into?"   (only what it SEES)
                  TX OUT <-> RX OUT, and a box_2d for each port
spec  ──> data/wiring/rx-200-wiring.md: TX OUT -> TX IN   (cited)
Python ─> match | possible_mismatch | need_clearer_photo
```

- **The model reports, Python compares.** Asked only to trace each cable, the same model reads rack-03 correctly. Asked to compare too, it sometimes gets the comparison wrong, and not the same way each time. Comparing two labels is a job for plain code: exact, free and the same on every run.
- **The wiring spec is a lookup, not a search.** A rule is an exact fact you find by model and port. A lookup finds the rule or says there is none. It never returns "the closest rule".
- **Unsure means `need_clearer_photo`.** A blurry photo, a cable that leaves the frame or two cables at one port: the API says so, and never guesses a match.
- **`possible_mismatch`, not "fault".** A photo shows where a cable is plugged in. It can't show whether the connector is tight or the signal is good.

> **Coming from C#:** it's like keeping business rules out of a deserializer. The model is the parser that turns pixels into data (`PortObservations`), and the rule lives in a plain method you can unit test (`compare_connection` in `app/services/connections.py`). Where the analogy breaks: this parser can misread its input, so the code treats every "I'm not sure" as its own outcome.

**Try it in Swagger.** Run `make run` (stop the e2e stack first, or use `PORT=8001`), open <http://localhost:8000/docs>, and find `verify-connection`. Upload `data/images/rack-03-rx200-txrx-swapped.png`, model `RX-200`, port `TX OUT`:

```json
{
  "verdict": "possible_mismatch",
  "model": "RX-200",
  "port": "TX OUT",
  "expected": "TX IN",
  "observed": "RX OUT",
  "reason": "TX OUT seems to go to RX OUT; the spec says TX IN. Check it on site.",
  "citation": {"id": "rx-200-wiring-v3.1#tx-out", "source": "rx-200-wiring", "version": "3.1", "section": "2.3 Rack wiring"},
  "box": {"x": 449, "y": 368, "width": 36, "height": 32},
  "visionModel": "gemini-3.5-flash-lite",
  "provider": "recorded",
  "warnings": []
}
```

**Your tests.** Your starter keeps this lab's test file outside `tests/`, in `labs-extra/capstone/`. That's why Lab 5.4's pipeline stayed green this afternoon: unfinished tests don't belong where CI runs them. Copy it in now:

```bash
cp labs-extra/capstone/test_lab5_5_capstone.py tests/
make lab N=5      # ✘ Lab 5.5   0/4 passing   (4 to go)   [1 known bug (xfail)]
```

It has two `TODO(lab5.5)` tests and a given helper, `post_photo`, that uploads one photo with a model and a port.

1. **`test_one_connection_three_photos`**: the three rehearsal photos, already in its `parametrize` table. For each, assert status 200, the `verdict`, the `observed` label, the citation's `id`, and `provider == "recorded"` (a replayed Gemini answer, not the fake).

   | Photo | Port | Verdict | Observed |
   | --- | --- | --- | --- |
   | `rack-01-rx200-ok.png` | TX OUT | `match` | `TX IN` |
   | `rack-03-rx200-txrx-swapped.png` | TX OUT | `possible_mismatch` | `RX OUT` |
   | `rack-06-px50-blurry.png` | RF OUT | `need_clearer_photo` | `None` |

2. **`test_no_spec_means_no_guess_and_no_model_call`**: there is no wiring spec for the RX-300. Swap in a counting fake (`FakePortModel({})`) with `app.dependency_overrides[get_port_model]`, post rack-01 as an `RX-300`, and assert a 422 whose `type` ends with `/no-wiring-spec`, and `fake.calls == 0`. The cheap check runs before the paid one, as in Lab 5.3's cache test.

<details><summary>Hint</summary>

`body = post_photo(client, course_data_dir / "images" / photo, model, port)` gives one dict with `status` added. Put `body` in every assert message (`assert body["verdict"] == verdict, body`): when a check fails, you see what the API said. Both tests use the given `client` fixture. The second also asks for `app`, the same app `client` calls, so your override applies to it.

</details>

**Check:**

```bash
make lab N=5
```

```text
4 passed, 1 skipped, 273 deselected, 1 xfailed in 0.34s
================================= Lab progress =================================
  ✔ Lab 5.5   4/4 passing   [1 known bug (xfail)]
```

**The xfail is a real model miss, kept visible.** Ask about `J7 FAN` on rack-01 and the recorded model reports the seated fan plug as an empty socket: `possible_mismatch`, a false alarm. The given test `test_fan_plug_on_rack_01_is_a_known_model_miss` pins it with `xfail(strict=True)`, like rack-03 in Lab 5.3. Notice which way every miss goes: a false alarm or "need a clearer photo", never a wrong `match`. Python says `match` only when the model reads exactly the label the spec expects.

### Step 6: The full suite, with Docker required

```bash
make test-all
```

```text
================== 277 passed, 5 skipped, 2 xfailed in 36.40s ==================
================================= Lab progress =================================
  ...
  ✔ Lab 5.1   12/12 passing
  ✔ Lab 5.2   13/13 passing
  ✔ Lab 5.3   11/11 passing   [1 known bug (xfail)]
  ✔ Lab 5.4   11/11 passing
  ✔ Lab 5.5   4/4 passing   [1 known bug (xfail)]
```

That's every test: `make check`'s 271, plus the 6 optional WebRTC tests (`make test-all` installs their packages). It takes about 35–40 s. The 5 skipped tests are Class 1's mock-ACL integration tests, which look for the ACL on `localhost:8080`; the end-to-end ACL isn't published there. `make acl-up` first would run them too.

`make test-all` sets `FIELDASSIST_REQUIRE_DOCKER=1`. Without Docker it doesn't go green by skipping. It fails, loudly:

```text
Docker is not running, and `make test-all` needs it for the database tests. Start Docker Desktop (or use the Dev Container) and run again.
============ 243 passed, 5 skipped, 2 xfailed, 34 errors in 28.99s =============
```

### Step 7: Stop everything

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
| 5. QA & integration | contract tests for the C# client, real-container tests, AI behavior tests, a CI pipeline, and one cited rack-connection check | `make test-all`, `make ci-local`, three rehearsal photos, and this 19/19 run |

And the rules that held all week: the service is **stateless** (the ACL owns records, pgvector owns knowledge, Redis is only a cache); every AI call has a free, deterministic mode; and every test says what to do when it fails.

## Stretch goals (if you finish early)

- **Rehearse a fourth photo.** Add a row to the Step 5 table: rack-02 (`PX-50`), port `RF IN`. Its feeder leaves the bottom of the photo. What should the assistant say, and does it? (Run it before you write the expected verdict.)
- **Voice as the question.** A technician on a ladder says "check TX OUT". Which parts of Class 4's voice pipeline would turn that into the `port` field, and what should happen when the transcript names no port the spec knows?
- **Read the evidence.** Open `data/recordings/ports/` and find the rack-03 recording: the model's raw `cables`, `emptyPorts` and `portBoxes`. Which line does `compare_connection` use, and which does it ignore?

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
| Step 5: `provider` is `fake`, with a `recording-miss` warning | The port prompt or the wiring spec changed, so the recording key changed (like Class 3's fixed `<source>` format) | Undo the change in `app/services/connections.py` or `data/wiring/`; the recordings are keyed by model, exact prompt and photo |
| Step 5: `422` with `unknown-port` | A typo in the port, or a port the spec has no rule for (`ANT`) | Use a label from the spec table; the problem's `detail` lists them |
| Step 5: `fake.calls` is 1, and the status is 200 | You posted `RX-200`, which has a spec, so the model ran | Post the same photo as `RX-300`: no spec, so no model call |
| `make test-all` fails with `Docker is not running, and make test-all needs it ...` | Docker is off | Start Docker; `make check` skips instead of failing |
