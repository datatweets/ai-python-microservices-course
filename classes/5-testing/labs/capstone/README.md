# Capstone: the whole assistant, end to end

**Goal:** start every part of the Field Diagnosis Assistant together, play one technician's visit through it, explain every green check, prove one new feature (verify one rack connection) with three photos, and run the full test suite · **Time:** 75 min, with the quiz and wrap-up · **Files you'll edit:** `tests/test_lab5_5_capstone.py`, copied in from `labs-extra/capstone/` (Step 5)

## What you'll run

Five classes built five slices of one service. Today you start them all at once, in containers, as they'd run in a real environment: the Python API, pgvector, and Redis. A script then plays one technician's visit and prints a checklist:

```text
✔ 19/19 checks passed
```

The last two checks are a new feature that puts Days 1–4 together: **verify one visible rack connection**. A technician uploads a photo of the SLR 5500's rear panel and names one port (say, `Rx`). The vision model says only what it sees: which ports have a cable plugged in and which are empty. Plain Python compares that with the approved wiring spec ("Rx must have a cable", "REF stays empty") and answers `match`, `possible_mismatch` or `need_clearer_photo`, with a citation. In Step 5 you prove it with three rehearsal photos, as a field team would.

Then `make test-all` runs every test, and you walk through the architecture you built.

## Before you start

- [ ] Docker is running, with at least 4 GB of free disk.
- [ ] Labs 5.1–5.4 aren't needed: the end-to-end run uses the app code, which is complete. (`make test-all` at the end does run your tests.) Step 5 needs no Docker.
- [ ] The first `make e2e-up` builds the Python API image. Before class, stage `python:3.12-slim`, `pgvector/pgvector:pg17` and `redis:8.2` and build the image once.
- [ ] Port 8000 is free (stop `make run`). If it's taken, add `E2E_PORT=8001` to **every** `make e2e-...` command below.
- [ ] **Dev Container or laptop terminal: both work** (both tested). In the Dev Container, the containers run on your laptop's Docker, and the Makefile handles the two differences for you: it mounts `data/` by its laptop path (`LOCAL_WORKSPACE_FOLDER`, which the Dev Container sets), and `make e2e-demo` calls `http://host.docker.internal:8000` instead of `localhost` (another one: `make e2e-demo SERVER=http://...`). Your browser still opens <http://localhost:8000/docs>. Stay on one side, though: `uv` or `make` in a **laptop** terminal inside this `start/` folder replaces the Dev Container's Linux `.venv` with a macOS or Windows one (and the other way round). If you must use both, prefix the laptop commands: `UV_PROJECT_ENVIRONMENT=.venv-host make e2e-demo`.

## The architecture you built

```mermaid
flowchart LR
    tech["Technician app<br/>(scripts/e2e_demo.py)"]
    subgraph stack["make e2e-up: one compose network"]
        direction LR
        api["Field Diagnosis Assistant<br/>FastAPI · our Python service<br/>published on localhost:8000"]
        pg[("pgvector<br/>471 chunks<br/>pgvector:5432")]
        redis[("Redis 8<br/>semantic cache<br/>redis:6379")]
    end
    rec[["data/recordings<br/>real Gemini answers,<br/>replayed: no key, no cost"]]
    tech -->|"HTTP: inspection, photo,<br/>typed question"| api
    tech -->|"WebSocket: voice"| api
    api -->|"hybrid search (Day 2)"| pg
    api -->|"answer cache (Day 4)"| redis
    api -.->|"RAG, vision, STT, TTS<br/>(Days 3–4)"| rec
    acl["mock C# ACL<br/>ASP.NET Core<br/>(trainer: ACL=mock)"]
    api -.->|"work orders (Day 1)"| acl
```

In your run, work orders come from the API's built-in fake of the C# ACL, so you need no .NET image. On the projector, the trainer starts the same stack with the real mock C# ACL added: [The C# side](#the-c-side-trainer-demo) below.

| Part | Built in | What it does in this run |
| --- | --- | --- |
| Intake API, ProblemDetails, correlation IDs, `AclClient` | Day 1 | validates the inspection and registers a work order (built-in fake; the real mock C# ACL with `ACL=mock`) |
| Flatten, redact, chunk, embed, pgvector hybrid search | Day 2 | the `api` container loads the 471 shipped chunks on start, then searches them |
| LangChain RAG chain, guardrails, eval gate | Day 3 | cited steps, or a polite decline |
| Rack-photo check, voice WebSocket (STT → RAG → TTS), Redis semantic cache | Day 4 | reads the photo, hears the question, speaks the answer, serves repeats from Redis |
| Verify one connection: the model sees, Python decides, the wiring spec is cited | Capstone (given) | checks the Rx jack on two photos: one cabled, one empty |
| Unit, contract, container and behavior tests, CI | Day 5 | `make test-all` and `make ci-local` prove all of the above |

Only the API is published on your laptop. The other services talk by service name on the compose network (`pgvector:5432`, `redis:6379`), so their ports stay within this stack.

## Steps

### Step 1: Start everything

```bash
cd classes/5-testing/start
make e2e-up
```

It builds the API image from this folder's `Dockerfile`, starts three containers from `compose.e2e.yml`, and waits until each one is healthy. The end of the output:

```text
 Container fielddx-e2e-pgvector-1 Healthy
 Container fielddx-e2e-redis-1 Healthy
 Container fielddx-e2e-api-1 Healthy
✔ The assistant is up on http://localhost:8000 (docs at /docs). Next: make e2e-demo
```

Once the images exist, this takes about 20–30 seconds. The API container runs `python -m app.ingest.build --embedder precomputed` before it serves, like a migration step before an app starts, so its log starts with `Plan: 471 to insert, 0 to update, 0 to delete, 0 unchanged`. It is "healthy" only when `GET /health/ready` returns 200, which means the database answers. It also reports the Redis cache (Day 4's check), but a cache problem never makes the API unready: answers just bypass the cache.

Open <http://localhost:8000/docs>: the same Swagger UI as in Day 1, now with every endpoint from Days 1–4.

### Step 2: Play one technician's visit

```bash
make e2e-demo
```

This is a real run, in full:

```text
End-to-end run 5178cc2d against http://localhost:8000

1. The assistant is up
  ✔ GET /health/ready: 200, checks {'acl': 'skipped', 'db': 'ok', 'cache': 'ok'}

2. Submit an inspection (work order from the built-in fake ACL)
  ✔ POST /api/v1/inspections: 201, work order WO-871673, priority P2
  ✔ high severity gives priority P2
  ✔ the correlation id e2e-5178cc2d comes back in the response header
  ✔ the same Idempotency-Key again gives the same inspection and work order

3. Rack photo (rack-02-slr5500-rx-on-ref.jpg)
  ✔ verdict miswired at confidence 0.98: Rx jack: The receive coax is incorrectly plugged into the REF jack instead of the Rx jack, leaving the Rx jack empty.
  ✔ answered by: recorded

4. Voice question over the WebSocket (q01-fan-seated, with speech)
  ✔ the voice WebSocket answered
  ✔ heard: "I'm fitting a new fan module in the repeater. How do I know it's seated properly?" [recorded]
  ✔ a cited answer: 2 step(s) citing ['slr5500-bsim-aa#11-slr-5000-series-maintenance-and-disassembly-reassembly-11-6-1-6-fan-installation#0', 'wo-sr-001044#work-order-sr-001044#0', 'wo-sr-001058#work-order-sr-001058#0', 'wo-sr-001083#work-order-sr-001083#0', 'wo-sr-001188#work-order-sr-001188#0']
  ✔ answered by: recorded (a replayed Gemini answer)
  ✔ a spoken answer: 610640 bytes, 12.6 s of recorded Gemini speech
  ✔ first time: X-Cache miss
     (round trip 110 ms)

5. An unsupported question (q06-price-out-of-scope)
  ✔ "How much does a replacement power supply module cost?" -> insufficient_evidence, no steps

6. Ask again: served from the cache
  ✔ the same voice question: X-Cache hit-exact, 0 input tokens, 27 ms
  ✔ the same steps as the first answer
  ✔ the typed question: X-Cache hit-semantic, distance 0.0014, saved 2286 tokens

7. Verify one connection (Rx against the SLR 5500 wiring spec)
  ✔ rack-01: match: Rx has a cable (thin black coax cable), as the spec says. [slr5500-wiring-v1.0#rx]
  ✔ rack-03: possible_mismatch: sees nothing, port boxed at (1108, 498) [recorded]

✔ 19/19 checks passed
```

Your run id, work-order number and timings differ. Everything else should match. The script exits with 0 only if every line is ✔, so it could be a CI step too.

### Step 3: Explain every green check

Read the checklist one line at a time. For each line, name the code that made it pass.

**1. The assistant is up**

| Check | What it proves | Built in |
| --- | --- | --- |
| `GET /health/ready: 200, checks {'acl': 'skipped', 'db': 'ok', 'cache': 'ok'}` | The readiness probe pings Postgres and reports whether Redis supports vector search. The `acl` check says `skipped` with the built-in fake, and `ok` when the API reaches the real mock C# ACL (`ACL=mock`). A Kubernetes readiness probe would use the same endpoint. | Day 1 (`/health/ready`), Day 2 (the `db` check) |

**2. Submit an inspection**

| Check | What it proves | Built in |
| --- | --- | --- |
| `201, work order WO-670518, priority P2` | Validation passed, and the work order came back from the ACL: the built-in fake here, the real ASP.NET Core mock over HTTP with `ACL=mock` | Day 1, Labs 1.3–1.4 |
| `high severity gives priority P2` | `compute_priority`: the table you tested in Lab 5.1 | Day 1; tested in Lab 5.1 |
| `the correlation id e2e-… comes back` | The middleware echoed `X-Correlation-ID`, and the same id is in the Python API log (Step 4) | Day 1, Lesson 1.5 |
| `the same Idempotency-Key again gives the same inspection and work order` | `uuid5(key)` gives the same `inspectionId`, and the ACL answers with the work order it already made for that key instead of creating a second one. A retry after a timeout is safe. | Day 1, Lab 1.4 |

**3. Rack photo**

| Check | What it proves | Built in |
| --- | --- | --- |
| `verdict miswired at confidence 0.98: Rx jack: ...` | Upload, magic-byte check, downscaling, then a structured `RackCheck` from the vision model: the receive coax on the wrong jack (REF) in rack-02 | Day 1 (upload), Day 4 (Lab 4.1) |
| `answered by: recorded` | The vision answer is a real Gemini answer replayed by image sha256: no key, no cost | Day 4 |

**4. Voice question**

| Check | What it proves | Built in |
| --- | --- | --- |
| `the voice WebSocket answered` | The client streamed 1-second PCM16 frames, each acknowledged, then `{"type": "end"}` | Day 1 (audio streaming), Day 4 (Lab 4.2) |
| `heard: "The cooling fan ..." [recorded]` | Speech-to-text turned the audio into a transcript (recorded, keyed by the audio's sha256) | Day 4 |
| `a cited answer: 2 step(s) citing [...]` | The transcript went through the **whole** RAG chain: hybrid search in pgvector, the grounded prompt, structured output, the guardrails. The script checks every cited id is one of the answer's listed sources. Lab 5.3 tests the stronger rule: cited ⊂ retrieved. | Days 2–3; tested in Lab 5.3 |
| `answered by: recorded (a replayed Gemini answer)` | The prompt matched a recording exactly. A `recording-miss` warning would mean the prompt changed (Day 3's fixed `<source>` format). | Day 3 |
| `a spoken answer: 610640 bytes, 12.6 s of recorded Gemini speech` | Text-to-speech returned a WAV file, and the script checked it is byte-for-byte one of the recorded answers | Day 4 |
| `first time: X-Cache miss` | A new tenant (`e2e-<run id>`) starts with an empty cache, so the first question really ran the model | Day 4 (Lab 4.3) |

**5. An unsupported question**

| Check | What it proves | Built in |
| --- | --- | --- |
| `"How much does a replacement power supply module cost?" -> insufficient_evidence, no steps` | The assistant declined instead of guessing. The manual names the power supply kit, but no document gives a price. | Day 3 (Lab 3.3); tested in Lab 5.3 (g17) |

**6. Ask again**

| Check | What it proves | Built in |
| --- | --- | --- |
| `the same voice question: X-Cache hit-exact, 0 input tokens, 27 ms` | The same clip gives the same transcript, so the exact-match key hit. No model call: 0 tokens, and about 27 ms instead of about 110 ms. | Day 4 |
| `the same steps as the first answer` | The cache returned the stored answer, unchanged | Day 4 |
| `the typed question: X-Cache hit-semantic, distance 0.0014, saved 2286 tokens` | Golden g01, typed, says "it is" where the spoken one said "it's": a different exact key. Its embedding is within 0.12 (cosine distance) of the cached one, so it's a semantic hit, saving about 2,300 tokens. | Day 4; tested in Lab 5.3 (paraphrase) |

**7. Verify one connection**

| Check | What it proves | Built in |
| --- | --- | --- |
| `rack-01: match: Rx has a cable (thin black coax cable), as the spec says. [slr5500-wiring-v1.0#rx]` | Upload checks, image preparation, then the model's observation compared with `data/wiring/slr5500-wiring.md` by plain Python. The rule is cited, like a RAG answer. | Days 1, 3, 4; tested in Step 5 |
| `rack-03: possible_mismatch: sees nothing, port boxed at (1108, 498) [recorded]` | The Rx jack is empty, and the spec says it needs the receive coax. The model also returns where the port is, so an app can draw a box around it. | Day 4; tested in Step 5 |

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

**Declines aren't cached.** Ask the part-price question twice with the same tenant and look at `X-Cache`:

```bash
for i in 1 2; do
  curl -s -o /dev/null -D - localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' \
    -H 'X-Tenant-ID: e2e-declinetest' \
    -d '{"model":"SLR5500","question":"How much does a replacement power supply module cost?"}' | grep -i x-cache
done
```

```text
x-cache: miss
x-cache: miss
```

Both are misses. The cache stores only real, answered responses (`is_cacheable` in `app/services/cache.py`): no declines and no fake fallbacks. A decline is cheap to repeat, and caching it could keep serving "not enough evidence" after the manuals are fixed.

**Trace the request.** Run `make e2e-logs` and look for the correlation ID from the demo output. It appears in the Python API request log.

### The C# side (trainer demo)

The trainer runs the stack once more on the projector, with the real mock C# ACL:

```bash
make e2e-up ACL=mock    # the same stack, plus the mock C# ACL (needs its .NET image)
make e2e-demo           # step 1 now says 'acl': 'ok'; step 2 says "work order from the C# ACL"
make e2e-logs ACL=mock  # the C# log, Ctrl+C to stop following
```

```text
mock-acl-1  | 14:31:32 info: Program[0] correlationId=e2e-71b22691 POST /acl/v1/work-orders -> 201 key=e2e-71b22691
mock-acl-1  | 14:31:32 info: Program[0] correlationId=e2e-71b22691 POST /acl/v1/work-orders -> 200 key=e2e-71b22691
```

One id follows the request from the technician's app, through Python, into C#: `201` creates the work order, and `200` for the same key replays it. That's what a support engineer searches for.

### Step 5: Verify one rack connection (Lab 5.5)

Section 7 of the checklist is a feature you haven't seen yet. It's given and complete: `POST /api/v1/inspections/{inspectionId}/verify-connection`. Your job is the one a QA engineer does before a feature goes to the field: rehearse it with known photos and pin down what it does.

**Why it's built this way.** In Day 4, one prompt asked the model "is this rack wired right?". It mixes two jobs: reading the photo and applying the rules. And Lesson 4.2 showed how one leading hint in that prompt made the model report a fault that wasn't there, at confidence 0.98. This feature splits the job in two:

```text
photo ──> Gemini: "which ports have a cable plugged in?"   (only what it SEES)
                  cables at Tx, Ethernet 1, AC; Rx and REF empty; a box_2d for each port
spec  ──> data/wiring/slr5500-wiring.md: Rx must have a cable   (cited)
Python ─> match | possible_mismatch | need_clearer_photo
```

- **The model reports, Python compares.** The model only says what is plugged in where; the rules ("Rx needs the receive coax", "REF stays empty at Northwind sites") live in the spec, and a plain function applies them: exact, free and the same on every run.
- **The wiring spec is a lookup, not a search.** A rule is an exact fact you find by model and port: one row per rear-panel port, `cable` or `nothing`. A lookup finds the rule or says there is none. It never returns "the closest rule".
- **Unsure means `need_clearer_photo`.** A blurry photo, a port that is neither clearly cabled nor clearly empty, or two cables at one port: the API says so, and never guesses a match.
- **`possible_mismatch`, not "fault".** A photo shows whether a cable is plugged in. It can't show where the cable goes (it leaves the photo), whether the connector is tight or the signal is good.

> **Coming from C#:** it's like keeping business rules out of a deserializer. The model is the parser that turns pixels into data (`PortObservations`), and the rule lives in a plain method you can unit test (`compare_connection` in `app/services/connections.py`). Where the analogy breaks: this parser can misread its input, so the code treats every "I'm not sure" as its own outcome.

**Try it in Swagger.** Run `make run` (stop the e2e stack first, or use `PORT=8001`), open <http://localhost:8000/docs>, and find `verify-connection`. Upload `data/images/rack-03-slr5500-rx-empty.jpg`, model `SLR5500`, port `Rx`:

```json
{
  "verdict": "possible_mismatch",
  "model": "SLR5500",
  "port": "Rx",
  "expected": "receive coax (RG-58) with a BNC plug, to the receive surge arrestor",
  "observed": "nothing",
  "reason": "Nothing is plugged into Rx; the spec says: receive coax (RG-58) with a BNC plug, to the receive surge arrestor.",
  "citation": {"id": "slr5500-wiring-v1.0#rx", "source": "slr5500-wiring", "version": "1.0", "section": "Northwind site standard, rear panel"},
  "box": {"x": 1108, "y": 498, "width": 60, "height": 58},
  "visionModel": "gemini-3.5-flash-lite",
  "provider": "recorded",
  "warnings": []
}
```

**Your tests.** Your starter keeps this lab's test file outside `tests/`, in `labs-extra/capstone/`. That's why Lab 5.4's pipeline stayed green this afternoon: unfinished tests don't belong where CI runs them. Copy it in now:

```bash
cp labs-extra/capstone/test_lab5_5_capstone.py tests/
make lab N=5      # ✘ Lab 5.5   1/5 passing   (4 to go)
```

It has two `TODO(lab5.5)` tests, a given helper, `post_photo`, that uploads one photo with a port (the model defaults to `SLR5500`), and one given test that already passes.

1. **`test_one_connection_three_photos`**: the three rehearsal photos, already in its `parametrize` table. For each, assert status 200, the `verdict`, what the photo shows at the port (`observed`: `"cable"` or `"nothing"`), the citation's `id`, and `provider == "recorded"` (a replayed Gemini answer, not the fake).

   | Photo | Port | Verdict | Observed |
   | --- | --- | --- | --- |
   | `rack-01-slr5500-ok.jpg` | Rx | `match` | `cable` |
   | `rack-03-slr5500-rx-empty.jpg` | Rx | `possible_mismatch` | `nothing` |
   | `rack-04-slr5500-blurry.jpg` | Rx | `need_clearer_photo` | `None` |

2. **`test_no_rule_means_no_guess_and_no_model_call`**: the spec has no rule for the USB port. Swap in a counting fake (`FakePortModel({})`) with `app.dependency_overrides[get_port_model]`, post rack-01 with port `USB`, and assert a 422 whose `type` ends with `/unknown-port`, and `fake.calls == 0`. The cheap check runs before the paid one, as in Lab 5.3's cache test.

<details><summary>Hint</summary>

`body = post_photo(client, course_data_dir / "images" / photo, port)` gives one dict with `status` added. Put `body` in every assert message (`assert body["verdict"] == verdict, body`): when a check fails, you see what the API said. Both tests use the given `client` fixture. The second also asks for `app`, the same app `client` calls, so your override applies to it.

</details>

**Check:**

```bash
make lab N=5
```

```text
5 passed, 1 skipped, 275 deselected in 0.42s
================================= Lab progress =================================
  ✔ Lab 5.5   5/5 passing
```

**One photo, two findings.** The given test `test_the_coax_on_ref_shows_up_on_both_jacks` asks about rack-02, where the receive coax is on the REF jack. Rx comes back `possible_mismatch` with `observed: "nothing"`, and REF `possible_mismatch` with `observed: "cable"`: one mistake, two rows of the spec broken, each cited. The model's reading of these photos is right on every port; its one known miss is in its free-text description (Lab 5.3's `xfail`), which `compare_connection` never uses. Python says `match` only when what the model saw at a port is exactly what the spec asks for.

### Step 6: The full suite, with Docker required

```bash
make test-all
```

```text
================== 280 passed, 5 skipped, 1 xfailed in 36.51s ==================
================================= Lab progress =================================
  ...
  ✔ Lab 5.1   12/12 passing
  ✔ Lab 5.2   13/13 passing
  ✔ Lab 5.3   11/11 passing   [1 known bug (xfail)]
  ✔ Lab 5.4   11/11 passing
  ✔ Lab 5.5   5/5 passing
```

That's every test: `make check`'s 274, plus the 6 optional WebRTC tests (`make test-all` installs their packages). It takes about 35–40 s. The 5 skipped tests are Day 1's mock-ACL integration tests, which look for the ACL on `localhost:8080`; the end-to-end stack never publishes the ACL there. `make acl-up` first would run them too.

`make test-all` sets `FIELDASSIST_REQUIRE_DOCKER=1`. Without Docker it doesn't go green by skipping. It fails, loudly:

```text
Docker is not running, and `make test-all` needs it for the database tests. Start Docker Desktop (or use the Dev Container) and run again.
============ 246 passed, 5 skipped, 1 xfailed, 34 errors in 28.10s =============
```

### Step 7: Stop everything

```bash
make e2e-down
```

It stops and removes the three containers, their network and their data volumes. It's all throwaway: the index is rebuilt from `data/` on the next `make e2e-up`. The API image stays, so the next start is quick. Remove it with `docker rmi fielddx-class5:e2e` when you're done with the course.

## What you built across the five classes

| Class | You built | You proved it with |
| --- | --- | --- |
| 1. FastAPI & Pydantic | validated intake, priority, ProblemDetails, correlation IDs, image upload, audio streaming | `TestClient`, respx tests with stubbed HTTP responses |
| 2. Vector search | flattening and redaction of legacy data, chunks with provenance, embeddings, pgvector hybrid search | hit@5 and MRR on a golden set, your first Testcontainers test |
| 3. LangChain RAG | a cited, structured `/diagnose` answer; guardrails for citations, abstention, injection and unsupported claims | an eval gate (0.87 / 1.00 / 1.00) on recorded Gemini answers |
| 4. Multimodal | rack-photo checks, voice in and spoken answers out, a tenant-safe Redis semantic cache | a labeled-photo eval that caught a "confidently wrong" prompt, cache tests on real Redis |
| 5. QA & integration | tests for the API contract, real-container tests, AI behavior tests, a CI pipeline, and one cited rack-connection check | `make test-all`, `make ci-local`, three rehearsal photos, and this 19/19 run |

And the rules that held all week: the service is **stateless** (the C# ACL owns work orders, pgvector holds the knowledge, Redis is only a cache); every AI call has a free, deterministic mode; and every test says what to do when it fails.

## Stretch goals (if you finish early)

- **Rehearse a fourth photo.** Add a row to the Step 5 table: rack-03, port `REF`. Both BNC jacks are empty there. What should the assistant say for REF, and does it? (Run it before you write the expected verdict.)
- **Voice as the question.** A technician on a ladder says "check the Rx jack". Which parts of Day 4's voice pipeline would turn that into the `port` field, and what should happen when the transcript names no port the spec knows?
- **Read the evidence.** Open `data/recordings/ports/` and find the rack-02 recording: the model's raw `cables`, `emptyPorts` and `portBoxes`. Which parts does `compare_connection` use, and which does it ignore? (Look at the `cable` text for REF.)

- `FIELDASSIST_LLM_PROVIDER=gemini make e2e-up` would switch the stack to live Gemini (with a key in your environment). **Don't** do it unless your trainer says so: the demo then makes paid calls, and the words, timings and some checks change. Reading `compose.e2e.yml` to see how the setting reaches the container is free.
- `make e2e-demo` exits 1 on any ✘. Add it as a fifth CI job that `needs: eval-gate`, and think about what the runner would need: Docker Compose and the course data.
- From this disposable stack, stop pgvector with `docker stop fielddx-e2e-pgvector-1` and run `make e2e-demo`. Which checks fail first, and what does `/health/ready` say? Then `make e2e-down` and `make e2e-up` again.

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `Bind for 0.0.0.0:8000 failed: port is already allocated` | `make run` (or something else) uses port 8000 | Stop it, or `make e2e-up E2E_PORT=8001`, then `make e2e-demo E2E_PORT=8001` |
| `✘ could not talk to http://localhost:8000 (ConnectError: ...)` (or `host.docker.internal:8000` in the Dev Container) | The stack isn't up, or it's on another port | `make e2e-up` first; use the same `E2E_PORT` for both commands |
| `Bind for 0.0.0.0:8000 failed` only in the Dev Container | VS Code forwards the container's port 8000 to the same laptop port | `make e2e-up E2E_PORT=8001`, then `make e2e-demo E2E_PORT=8001` |
| `ModuleNotFoundError` or a rebuilt `.venv` after switching between the laptop and the Dev Container | Both sides used the same `.venv` | Stay on one side, or `UV_PROJECT_ENVIRONMENT=.venv-host` on the laptop; `make setup` repairs it |
| `make e2e-up` sits at "Building" for minutes | The first build downloads base images and installs packages | Wait; pre-pull the images listed in "Before you start" |
| `GET /health/ready: 503` | The API started before the database was ready or it stopped | `make e2e-logs`; `make e2e-down && make e2e-up` |
| `first time: X-Cache hit-exact` (✘) | Two demo runs shared a tenant: an edited script, or a fixed `X-Tenant-ID` | Use the script unchanged: it makes a new tenant every run |
| `answered by: fake` and a `recording-miss` warning | The stack runs with a different provider or changed data | Unset `FIELDASSIST_LLM_PROVIDER` and run `make e2e-down && make e2e-up` |
| Step 5: `provider` is `fake`, with a `recording-miss` warning | The port prompt or the wiring spec changed, so the recording key changed (like Day 3's fixed `<source>` format) | Undo the change in `app/services/connections.py` or `data/wiring/`; the recordings are keyed by model, exact prompt and photo |
| Step 5: `422` with `unknown-port` in a parametrized case | A typo in the port, or a port the spec has no rule for (`USB`) | Use a label from the spec table; the problem's `detail` lists them |
| Step 5: `fake.calls` is 1, and the status is 200 | You posted a port the spec has a rule for (such as `Rx`), so the model ran | Post port `USB`: no rule, so no model call |
| `make test-all` fails with `Docker is not running, and make test-all needs it ...` | Docker is off | Start Docker; `make check` skips instead of failing |
