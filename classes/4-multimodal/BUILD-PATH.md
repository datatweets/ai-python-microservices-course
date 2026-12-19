# Day 4 build path: Add Photos, Voice, and Caching

> **How this page works.** Each lab is split into **nuggets**: one small change, one check, then the next. Work from top to bottom, in `classes/4-multimodal/start`, with Docker running. When a nugget isn't enough, its lab README has the full explanation.

| Icon | Mark | What you do |
| --- | --- | --- |
| <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> | **Build** | Write it yourself. Hints and Claude Code can help you get there. |
| <img src="../assets/marks/together.svg" width="20" height="20" alt="" align="absmiddle"> | **Together** | The trainer writes it on the projector and explains each line. You type along. |
| <img src="../assets/marks/paste.svg" width="20" height="20" alt="" align="absmiddle"> | **Paste** | The code is long or fiddly, so the trainer shares it. Paste it, run the check, then answer the *Explain it back* question out loud. |
| <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> | **Try it** | Run something and look at the result. |
| <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> | **Live** | Calls the real model: a little money, and the answer can change. |
| | **Bonus** | Only if you're ahead. |

The [workbook](WORKBOOK.md) is the page to follow; this page has the same steps, with the same titles, marks and minutes.

**Everyone follows the same path.** Each lab has a **catch-up point**. If you're behind at that minute, ask the trainer for the code of the nuggets you haven't finished, paste it, then carry on with the room. Pasting is never a fail: run the check and make sure you can explain the code.

**Day 4 starts in the [workbook](WORKBOOK.md).** Its Part 1 is Lab 4.0, a photo, a sound and a cache in plain Python (Steps 4.0.1 to 4.0.7, `make lab N=0`). It isn't split into nuggets here.

**Claude Code** is your tutor, not your typist: see [using Claude Code in class](../../reference/claude-code-in-class.md).

**By the end of the day, your app** checks a rack photo and says honestly when it can't tell. It takes a spoken question and answers with cited steps, as text and speech. When a similar question comes back, it skips the model and serves the answer from a Redis cache.

---

## Lab 4.1: `POST /api/v1/inspections/{id}/rack-check` · 40 min

[Full lab](labs/lab-4-1-rack-check/README.md) · Files: `app/services/vision.py`, `app/api/vision.py` · Progress: `make lab N=1`

**The room builds 4.1.3 together at about minute 14.** Catch-up point at minute 26: be on 4.1.4. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### <img src="../assets/marks/paste.svg" width="20" height="20" alt="" align="absmiddle"> 4.1.1 Prepare the photo · Paste · 8 min

Shrink the photo so its longest side is 1024 px, drop its EXIF data (GPS, camera), and save it as JPEG. Resize to limit the upload. The Gemini media-resolution setting controls the image token budget.

- **TODO:** `Prepare the photo for the vision model with Pillow.`
- **Check:** `uv run pytest -m lab4_1 -k prepare_image` → `6 passed, 1 skipped`
- **Paste:** the trainer shares the code.

**Explain it back:** why turn the photo upright *before* the EXIF data is dropped?

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> 4.1.2 The photo as an inline part · Build · 5 min

Gemini takes an image as an "inline part": the bytes plus their type. Base64 is how those bytes travel inside JSON.

- **TODO:** `Build the inline part, with raw bytes or a Base64 string.`
- **Check:** `uv run pytest -m lab4_1 -k inline_part` → `2 passed, 1 skipped`

### <img src="../assets/marks/together.svg" width="20" height="20" alt="" align="absmiddle"> 4.1.3 Ask the model, and be honest · Together · 12 min

Parse the model's JSON into a `RackCheck`. If the reply is broken, the confidence is low, or it says "miswired" without naming a fault, the verdict becomes `cannot_tell`.

- **TODO:** `Ask the model, parse its JSON, and be honest when it is unsure.`
- **Check:** `uv run pytest -m lab4_1 -k test_check_rack` → `4 passed, 1 skipped`
- **Full code:** [Lab 4.1, Step 3](labs/lab-4-1-rack-check/README.md#step-3-ask-the-model-and-be-honest)

**Explain it back:** for a technician on a tower, why is `cannot_tell` better than a confident guess?

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> 4.1.4 The endpoint · Build · 8 min

The same checks as Lab 1.5's upload, then two slow steps moved off the event loop.

- **TODO:** `Read the upload, prepare it, check it, return the RackCheck.` in `app/api/vision.py`
- **Check:** `uv run pytest -m lab4_1 -k endpoint` → `2 passed, 1 skipped`

**Ask Claude:** "Why `asyncio.to_thread` here? What would happen without it?"

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> 4.1.5 Score the model on four photos · Try it · 6 min

```bash
make run          # in a second terminal
make demo-vision  # 4 of 4 photos right
```

All four match today. But with the first prompt's hint, the correct rack-01 came back miswired at 0.98: a confident model can still be wrong, and a prompt can lead it.

**Your app can now look at a rack photo and give a checked, honest verdict.**

---

## Lab 4.2: The voice pipeline · 75 min

[Full lab](labs/lab-4-2-voice-pipeline/README.md) · Files: `app/services/voice.py`, `app/api/voice.py` · Progress: `make lab N=2`

**Catch-up point at minute 28:** the room builds 4.2.4 together. Skipped 4.2.3? Use `TTS=0` in 4.2.5. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### <img src="../assets/marks/paste.svg" width="20" height="20" alt="" align="absmiddle"> 4.2.1 A WAV header for raw audio · Paste · 8 min

The phone sends raw **PCM16** samples: numbers with no header. Speech-to-text needs a WAV file, which is the same samples plus a small header.

- **TODO:** `Write a WAV file in memory with the wave module.`
- **Check:** `uv run pytest -m lab4_2 -k pcm_to_wav` → `2 passed, 1 skipped`
- **Paste:** the trainer shares the code.

**Explain it back:** why does `return buffer.getvalue()` come *after* the `with` block?

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> 4.2.2 Transcribe, after checking the format · Build · 12 min

The format check is given: `check_audio_format(wav)` runs first and refuses wrong audio *before* the paid call. You call speech-to-text and return a tidy `Transcript`.

- **TODO:** `Call speech-to-text and return a Transcript.`
- **Check:** `uv run pytest -m lab4_2 -k test_transcribe` → `3 passed, 1 skipped`

### <img src="../assets/marks/paste.svg" width="20" height="20" alt="" align="absmiddle"> 4.2.3 Speak, briefly, once · Paste · 5 min

Read back only the first few words, and reuse audio we already made for the same text.

- **TODO:** `Shorten, look in the cache, synthesize, remember.`
- **Check:** `uv run pytest -m lab4_2 -k test_speak` → `2 passed, 1 skipped`

**Explain it back:** why is the voice part of the cache key?

### <img src="../assets/marks/together.svg" width="20" height="20" alt="" align="absmiddle"> 4.2.4 The voice WebSocket · Together · 25 min

Audio in, then speech-to-text, then `/diagnose`, then optional text-to-speech, then one answer out. Each slow step runs on a worker thread.

- **TODO:** `Run the voice pipeline: audio -> STT -> diagnose -> (TTS) -> answer.`
- **Check:** `uv run pytest -m lab4_2 -k voice_socket` → `5 passed, 1 skipped`
- **Full code:** [Lab 4.2, Step 4](labs/lab-4-2-voice-pipeline/README.md#step-4-the-voice-websocket)

<details><summary>The shape</summary>

```python
await websocket.accept()
buffer = await receive_audio(websocket, settings)   # None: the client left
# try:
#   transcript = to_thread(transcribe, pcm_to_wav(buffer.audio()), ...)
#   a question?  -> outcome = to_thread(voice.diagnose, DiagnosisRequest(...))
#   tts?         -> wav = to_thread(speak, ...), then Base64 it
# except AppError: close with the matching code, and return
# send a VoiceAnswer, then close normally
```

</details>

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> 4.2.5 Ask by voice · Try it · 10 min

```bash
make db-up && make index
make run                # in a second terminal
make demo-voice         # q01 and q04, with spoken answers
```

**Your app now takes a spoken question and answers it with cited steps, in text and speech.**

---

## Lab 4.3: A cache in front of `/diagnose` · 65 min

[Full lab](labs/lab-4-3-semantic-cache/README.md) · File: `app/services/cache.py` · Progress: `make lab N=3`

**The room builds 4.3.3 together at about minute 17.** Catch-up point at minute 50: be on 4.3.6. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

The idea in two lines: an **exact key** catches the same question asked again. A **semantic** lookup catches the same meaning in other words.

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> 4.3.1 The exact-match key · Build · 6 min

The tenant and the index version come first in the key, so one company never sees another's answers and a re-index can't serve stale ones.

- **TODO:** `Build the exact-match key.`
- **Check:** `uv run pytest -m lab4_3 -k exact_key` → `3 passed, 1 skipped`

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> 4.3.2 Wire the cache around the chain · Build · 8 min

This is the **cache-aside** pattern, as with `IMemoryCache` in .NET: look first, compute on a miss, store, return.

- **TODO:** `Wire the cache around compute() (which runs the RAG chain).`
- **Check:** `uv run pytest -m lab4_3 -k answer_with_cache` → `2 passed, 1 skipped`

### <img src="../assets/marks/together.svg" width="20" height="20" alt="" align="absmiddle"> 4.3.3 Look up and store in Redis · Together · 20 min

`lookup`: try the exact key, then ask the given `self.nearest(...)` for the nearest cached question, and keep it only within the distance threshold. `store`: write both keys in one round trip, each with a time to live (TTL); the given `self.index_fields(...)` lists what the search index reads.

- **TODOs:** `Look up the exact key first, then the nearest question.` and `Write both keys in one pipeline, each with the TTL.`
- **Check:** `uv run pytest -m lab4_3 -k "lookup or semantic_hit or expire"` → `4 passed, 1 skipped`
- **Full code:** [Lab 4.3, Step 3](labs/lab-4-3-semantic-cache/README.md#step-3-look-up-and-store-in-redis)

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> 4.3.4 The whole endpoint, with a counting fake · Try it · 3 min

```bash
uv run pytest -m lab4_3 -k "skips_the_llm or tenants_do_not or reindexing"   # 3 passed
```

`skips_the_llm` counts the model calls: two questions, one call.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> 4.3.5 See it on the real stack · Try it · 10 min

```bash
make db-up && make index && make redis-up
make run              # in a second terminal
make demo-cache       # a miss, then a semantic hit, then an exact hit
```

Is `X-Cache: bypass` every time? Your Redis is too old or isn't running. Ask the trainer.

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> 4.3.6 Clear the old answers · Build · 8 min

A re-index changes the manuals, so answers cached for the old version must go.

- **TODO:** `Delete all keys of this version and count them.`
- **Check:** `uv run pytest -m lab4_3 -k invalidate` → `1 passed, 1 skipped`

**Explain it back:** after a re-index, why are the old answers wrong to serve?

**Your app now answers repeat and look-alike questions for free, with the tokens saved shown in the headers.**

---

## Streaming: WebSocket and WebRTC

Watch the trainer's demos: browser mic → WebRTC → speech-to-text, and Gemini Live. Then use the time to catch up on Labs 4.1–4.3.

## Final demo

A photo gives findings. A spoken question gives a cited spoken answer. The same question again is a cache hit.

### Bonus

- [Lab 4.4: a WebRTC receiver](labs/lab-4-4-webrtc-optional/README.md), for fast finishers only (`make webrtc-check` first).
- The **Stretch goals** at the end of each lab README.
