# Day 4: Add Photos, Voice, and Caching

> **At a glance**
> - **When:** one full day, with three hands-on labs, one optional lab and two trainer demos.
> - **You need:** Day 3, or just its ideas: this starter already contains the finished code of Days 1–3. Docker running, and `bash scripts/check-setup.sh 4` all ✔ (see [SETUP.md](../../SETUP.md)). No API key: everything replays real Gemini answers for free.
> - **You build:** `POST /api/v1/inspections/{id}/rack-check` (a vision model checks a rack photo), `WS /ws/v1/inspections/{id}/voice` (a spoken question in, a cited answer and speech out), and a Redis semantic cache in front of `/api/v1/diagnose`.
> - **You leave with:** an assistant that checks a rack photo, takes a spoken question, answers (optionally as speech), and skips the model when a similar question comes back, with the latency and tokens saved in the headers.

## What you'll be able to do by the end of the day

1. Send images to a vision model the cost-aware way: raw bytes vs Base64, downscale to 1024 px, strip EXIF, pick the media resolution (it sets an image's token cost), cap the tokens.
2. Get a structured, checked verdict (`RackCheck`), including an honest `cannot_tell`, and explain why a confident model can still be wrong.
3. Handle audio correctly: PCM16, sample rate, WAV headers, buffering WebSocket chunks; speech-to-text with Gemini; short, cached text-to-speech.
4. Build a Redis semantic cache: exact and semantic keys, tenant and source-version isolation, TTL and invalidation, with measured latency and tokens saved.
5. Explain WebSocket vs WebRTC (signalling vs media), and see a WebRTC → speech-to-text pipeline run.

## Schedule

| Time | Block | Lessons | Lab |
| --- | --- | --- | --- |
| 15 min | Welcome: the story so far, today's flow | | |
| 75 min | **Vision** | [4.1 Images to vision models](lessons/01-images-for-vision-models.md) · [4.2 Structured rack checks and "cannot tell"](lessons/02-structured-rack-checks.md) | [Lab 4.1: `POST /api/v1/inspections/{id}/rack-check`](labs/lab-4-1-rack-check/README.md) (40 min) |
| 15 min | Break | | |
| 105 min | **Voice** | [4.3 Audio for developers: PCM16, WAV, STT and TTS](lessons/03-audio-stt-tts.md) | [Lab 4.2: The voice pipeline](labs/lab-4-2-voice-pipeline/README.md) (75 min) |
| 60 min | Lunch | | |
| 90 min | **Redis semantic cache** | [4.4 Caching LLM answers safely](lessons/04-semantic-cache.md) | [Lab 4.3: A cache in front of `/diagnose`](labs/lab-4-3-semantic-cache/README.md) (65 min) |
| 15 min | Break | | |
| 60 min | **Streaming: WebSocket vs WebRTC** | [4.5 Signalling vs media, WebRTC, Gemini Live](lessons/05-websocket-vs-webrtc.md) · trainer demos: browser mic → WebRTC → speech-to-text, and Gemini Live | [Optional Lab 4.4 WebRTC receiver](labs/lab-4-4-webrtc-optional/README.md), or catch-up time |
| 45 min | **Final demo:** photo → findings; spoken question → cited spoken answer; the same question again → cache hit · the [quiz](quiz.md) | | |

The [slides](slides/deck.md) follow the same blocks ([PDF](slides/deck.pdf)).

**Work through the day step by step** with the [build path](BUILD-PATH.md). It splits every lab into small nuggets, each with its own check, and marks which ones you write yourself, which you build together with the trainer, and which you paste and explain.

## How to start

Run these in the Dev Container terminal (or your local terminal), from the repo root:

```bash
cd classes/4-multimodal/start
make setup     # install the pinned packages into .venv
make check     # run every test and show your progress
make db-up     # start Postgres + pgvector (needed from Lab 4.2, Step 5)
make index     # load the shipped chunks and Gemini vectors: no API calls
make redis-up  # start Redis 8 (needed from Lab 4.3, Step 5)
```

**In the Dev Container**, Postgres and Redis run on your laptop, not in the container. `FIELDASSIST_DATABASE_URL` and `FIELDASSIST_REDIS_URL` are already set for you (they point at `host.docker.internal`); if `echo $FIELDASSIST_REDIS_URL` prints nothing, run F1 → **Dev Containers: Rebuild Container**. Outside the Dev Container, the defaults (`localhost:5432` and `localhost:6379`) work. A port taken? `PG_PORT=55432 make db-up` or `REDIS_PORT=6380 make redis-up`, and point the matching URL at the new port (inside the Dev Container, `export` it in the terminal: an environment variable wins over `.env`). See [SETUP.md](../../SETUP.md#day-4-redis-the-answer-cache). To keep a moved port for every later `make db-up` or `make redis-up`, put the line (`PG_PORT=55432` or `REDIS_PORT=6380`) in `start/.env`: the Makefile reads only the port lines from `.env` (see [SETUP.md](../../SETUP.md#ports-in-use)).

The end of a fresh `make check`, with Docker running, looks like this:

```text
================== 39 failed, 164 passed, 6 skipped in 6.01s ===================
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
  ✘ Lab 4.1   0/14 passing   (14 to go)
  ✘ Lab 4.2   0/12 passing   (12 to go)
  ✘ Lab 4.3   0/13 passing   (13 to go)

  Not done yet (that's expected while you work through the labs):
    • TODO(lab4.1): Prepare the photo for the vision model with Pillow.
    • TODO(lab4.1): Read the upload, prepare it, check it, return the RackCheck.
    • TODO(lab4.2): Check the format, call STT, return a Transcript.
    • TODO(lab4.2): Run the voice pipeline: audio -> STT -> diagnose -> (TTS) -> answer.
    • TODO(lab4.2): Shorten, look in the cache, synthesize, remember.
    • TODO(lab4.2): Write a WAV file in memory with the wave module.
    • TODO(lab4.3): Build the exact-match key.
    • TODO(lab4.3): Look up the exact key first, then do a KNN 1 vector search.
    • TODO(lab4.3): Wire the cache around compute() (which runs the RAG chain).
    • TODO(lab4.3): Write both keys in one pipeline, each with the TTL.
```

The progress table and the "Not done yet" list come last, so you don't need to scroll. While tests still fail, `make` adds one final line, `make: *** [check] Error 1`. That just means "some tests failed", so you can ignore it.

That's the expected start, not a problem:

- **Days 1–3 are all green.** Their code is finished in this starter: intake, the knowledge index and the cited RAG answers you build on.
- **The smoke tests and the tests of the given Day 4 code pass** (`tests/test_day4_given.py`: the vision, STT and TTS models in each mode, the shipped photos and clips, `X-Cache: bypass`).
- **The Lab 4 tests fail with `NOT DONE YET`.** Each one points at a `TODO(lab4.N)` marker.
- **The list shows 10 of your 13 TODOs.** The reporter names only the first unfinished TODO each test runs into. The other three (`to_inline_part`, `check_rack` and `invalidate`) appear as you finish the steps before them.
- **6 tests are skipped:** Day 1's 5 integration tests, which need the mock C# ACL (`make acl-up`), and the optional WebRTC lab's test file, which needs its own packages (`make webrtc-check`).

The database and Redis tests start their own throwaway containers with Testcontainers; they don't use the ones from `make db-up` and `make redis-up`. **Without Docker**, those tests are skipped with `Docker is not running, so the ... tests are skipped. Start Docker and run again.`, and the run ends with `31 failed, 152 passed, 26 skipped` (Lab 4.3 shows `0/5 passing   (5 to go)   [8 skipped: start Docker]`). Everything else still runs.

Then start the API and look around:

```bash
make run       # http://localhost:8000/docs is the Swagger UI
```

`POST /api/v1/diagnose` already works as in Day 3, with a new header, `X-Cache: bypass`: the cache isn't built yet. The rack check and the voice socket answer with a 500 until their labs are done; the log names the TODO.

## Where your work goes

Search the code for `TODO(lab4.` to find every task. Each lab README walks you through its markers one at a time.

| Lab | Marker | Files you edit | Run its tests |
| --- | --- | --- | --- |
| 4.1 | `TODO(lab4.1)` | `app/services/vision.py`, `app/api/vision.py` | `make lab N=1` |
| 4.2 | `TODO(lab4.2)` | `app/services/voice.py`, `app/api/voice.py` | `make lab N=2` |
| 4.3 | `TODO(lab4.3)` | `app/services/cache.py` | `make lab N=3` |
| 4.4 (optional) | `TODO(lab4.4)` | `app/webrtc/receiver.py` | `make webrtc-check` |

Given code you'll read: `app/models/multimodal.py` (`RackCheckAnswer`, `RackCheck`, `Transcript`, `VoiceAnswer`), `app/services/multimodal.py` (the vision, STT and TTS models in each mode), `app/services/audio.py` (WAV helpers), the rest of `app/services/cache.py` (Redis client, index, tenant, safety wrapper), `app/api/diagnose.py` (the cache headers), `static/webrtc.html` and the demo scripts in `scripts/`.

The other commands you'll use today:

| Command | What it does |
| --- | --- |
| `make db-up` / `make index` | Postgres + pgvector with the 471 shipped chunks (no API calls); `make index ARGS=--full` re-writes every row and bumps the index version |
| `make redis-up` / `make redis-down` | start / stop Redis 8 on `localhost:6379` (`REDIS_PORT=6380` to move it). It's only a cache: losing it loses nothing |
| `make redis-cli` | a Redis prompt (try `KEYS fielddx:cache:*`, `FT.INFO fielddx-cache-idx`) |
| `make run` | start the API on <http://localhost:8000> (`PORT=8001` to move it) |
| `make demo-vision` | rack-check the four photos in `data/images` and compare with `labels.json` (API running) |
| `make demo-voice` | ask the clips `q01-fan-seated` and `q04-sensitivity` over the voice WebSocket; `CLIPS="..."` for others, `TTS=0` for text only (API running) |
| `make demo-cache` | a question, a paraphrase and the question again: miss, hit-semantic, hit-exact (API, Postgres and Redis running) |
| `make cache-invalidate` | delete cached answers of older index versions (`ARGS=--all` for every version) |
| `make webrtc-check` | the optional Lab 4.4 tests; installs aiortc on first use, about 20–30 s |
| `make record-multimodal` | trainer only. In your starter it prints `make record-multimodal is for the trainer: the recordings ship with the course.` |

**How the labs depend on each other.** They don't: each lab's tests use fakes, so you can do them in any order or skip one. The real stack connects them, though. The voice socket calls `/diagnose` through Lab 4.3's cache (it says `cache: bypass` until that lab is done), and the final demo needs all three.

## The model costs nothing today

One setting, `FIELDASSIST_LLM_PROVIDER`, picks who answers for **everything**: the RAG answers (Day 3), vision, speech-to-text and text-to-speech.

| Mode | Vision | Speech-to-text | Text-to-speech | When |
| --- | --- | --- | --- | --- |
| `recorded` (default) | real Gemini answers by the photo's sha256 (`data/recordings/vision/`) | real transcripts by the sha256 of the PCM samples (`data/audio/transcripts.json`) | 5 real spoken answers by exact text (`data/recordings/tts/`) | all day |
| `fake` | the label from `labels.json`; `cannot_tell` for unknown photos | always `[unrecognized audio]` | a short sine tone | the unit tests, and experiments |
| `gemini` | live `gemini-3.5-flash-lite` | live `gemini-3.5-flash-lite` | live `gemini-3.8-flash-lite-tts` (API `v1beta`) | only if your trainer runs a live moment; not part of the labs |

As in Day 3, `provider` in every response says who **really** answered. A recording miss isn't an error: the fake answers, and the warnings say `recording-miss: answered by fake model`. For speech, a miss plays the fake tone instead of a voice. Two shipped clips (q03 and q05) have no recorded spoken answer, so you'll hear that tone for them.

## Catch up

Every lab can be skipped. Here's how to get back on track.

**During the day:**

- Each lab README has hints for every step. When a step's time box runs out, the trainer shares the answer: paste it, run the step's check, and move on.
- **Skip Lab 4.3 and the app still works:** `/diagnose` and the voice socket answer without the cache, with `X-Cache: bypass` and `cache: bypass`.
- **If the class is behind,** the trainer may skip text-to-speech (paste Lab 4.2's Step 3 answer and use `TTS=0`) and show Lab 4.3's invalidation step instead of you writing it.
- Ask the trainer. Skipping a lab to stay with the group is a good choice; you can come back to it later.

**At the end of the day,** the trainer publishes the finished project. Get it with `git pull` (see the [repo README](../../README.md#how-solutions-arrive)). It appears next to your work as `classes/4-multimodal/solution/`. To catch up on one lab, copy that lab's files over yours. Run this from your `start/` folder:

```bash
# Example: take the finished Lab 4.3 file and check it
cp ../solution/app/services/cache.py app/services/
make lab N=3
```

Use the "Files you edit" column above for the other labs. Copying replaces your version of those files, so commit or copy your own work first if you want to keep it.

## Final demo

With Labs 4.1–4.3 done, `make db-up && make index && make redis-up`, then `make run` in a second terminal:

```bash
# 1. A photo -> findings: miswired, "The receive coax is incorrectly plugged into the REF jack ..." (0.98)
curl -s -F file=@../../../data/images/rack-02-slr5500-rx-on-ref.jpg \
  localhost:8000/api/v1/inspections/3fa85f64-5717-4562-b3fc-2c963f66afa6/rack-check
make demo-vision          # 4/4 verdicts match labels.json
# 2. A spoken question -> a cited, spoken answer (0.22 uV, 2023 data sheet); asked again -> from the cache
make demo-voice CLIPS="q04-sensitivity q04-sensitivity"    # cache miss, then cache hit-exact
# 3. Typed, paraphrased, repeated: miss -> hit-semantic (distance 0.0156) -> hit-exact, 2169 tokens saved
make demo-cache
make check                # 203 passed, 6 skipped
```

Did Lab 4.4? Then `make check` says `203 passed, 5 skipped, 6 deselected`: `make webrtc-check` installed aiortc, so pytest now collects the WebRTC tests and leaves them out instead of skipping the file. `uv sync` (or `make setup`) removes aiortc again.

## Clean up (end of the day)

In `start/`, stop what today started, so nothing keeps running on your laptop:

```bash
docker compose -f ../../../docker-compose.yml down -v   # stop the mock ACL, Postgres and Redis; -v also deletes the index
```

Your code and `.env` stay. Next time, `make db-up && make index` rebuilds the index in seconds; the cache was only a cache.

## Reference

- [Glossary](../../reference/glossary.md) (today adds vision model, multimodal, inline part, EXIF, Pillow, sample rate, WAV header, STT, TTS, LRU, semantic cache, cache key, TTL, tenant isolation, source version, invalidation, KNN, Redis Query Engine, signalling, SDP, ICE, RTP, Opus, jitter buffer, aiortc, Gemini Live and more) · [Python vs C# cheat sheet](../../reference/python-vs-csharp.md) · [Tooling cheat sheet](../../reference/tooling-cheatsheet.md)
- The data: [`data/images/labels.json`](../../data/images/labels.json), [`data/audio/transcripts.json`](../../data/audio/transcripts.json), and the recordings in [`data/recordings/vision/`](../../data/recordings/vision/README.md) and [`data/recordings/tts/`](../../data/recordings/tts/README.md)
- Redis, ports and the Dev Container: [SETUP.md](../../SETUP.md#day-4-redis-the-answer-cache)
