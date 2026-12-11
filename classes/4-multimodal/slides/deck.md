---
marp: true
theme: fielddx
paginate: true
footer: "Class 4 · Multimodal AI & API Integration"
---

<!-- _class: title -->
<!-- _paginate: false -->

# Multimodal AI & API Integration

Vision, voice and a Redis semantic cache, for C# engineers
Class 4 of 5 · AI-Enabled Python Microservices

---

<!-- _class: divider -->

# Welcome

09:00–09:15 · the story so far, today's flow

---

## The story so far

- Class 1: validated intake, uploads, audio WebSocket
- Class 2: 477 chunks in pgvector
- Class 3: cited RAG answers, guardrails, evals
- …but technicians send **photos** and **voice**
- All three classes: finished in today's starter

---

## What we build today

```text
photo ─▶ prepare ─▶ inline part ─▶ Gemini vision ─▶ checks ─▶ RackCheck      (Lab 4.1)

PCM16 ─▶ AudioBuffer ─▶ WAV ─▶ STT ─▶ /diagnose ─▶ TTS ─▶ answer + speech    (Lab 4.2)
                                        │
question ─▶ exact key? ─▶ KNN in Redis? ─┴▶ RAG chain ─▶ store with TTL       (Lab 4.3)
```

- Optional: browser mic over WebRTC (Lab 4.4)

---

## By 17:00 you can…

- Send images the cost-aware way
- Get a checked verdict, or "cannot tell"
- Handle PCM16, WAV, STT and TTS
- Cache LLM answers safely in Redis
- Explain WebSocket vs WebRTC

---

## Start here

```bash
cd classes/4-multimodal/start
make setup      # uv sync
make check      # every test + progress
make db-up      # Postgres + pgvector
make index      # shipped chunks + vectors, $0
make redis-up   # Redis 8, the answer cache
```

- Dev Container: database and Redis URLs already set

---

## A fresh `make check`

```text
39 failed, 164 passed, 6 skipped
  ✔ Lab 1.3 … ✔ Lab 3.4
  ✘ Lab 4.1   0/14 passing   (14 to go)
  ✘ Lab 4.2   0/12 passing   (12 to go)
  ✘ Lab 4.3   0/13 passing   (13 to go)
```

- "Not done yet" lists 10 of 13 TODOs
- The rest appear as you go
- No Docker? Redis tests skip, not fail

---

## It costs nothing today

| `FIELDASSIST_LLM_PROVIDER` | Vision, STT, TTS, RAG |
| --- | --- |
| `recorded` (default) | real Gemini, replayed from `data/` |
| `fake` | labels, `[unrecognized audio]`, a tone |
| `gemini` | live: trainer only today |

One switch for all four · `provider` says who **really** answered

---

<!-- _class: divider -->

# Vision

09:15–10:30 · Lessons 4.1 and 4.2 · Lab 4.1

---

## A multimodal request

- **Vision model:** an LLM that also reads images
- **Multimodal:** image + text in one request
- Ours: `gemini-3.5-flash-lite`
- The image travels as an **inline part**

```python
{"inline_data": {"mime_type": "image/jpeg", "data": ...}}
```

---

## Raw bytes or Base64

| How you call | `data` is | Size |
| --- | --- | --- |
| Python SDK | raw `bytes` | 1× |
| REST + JSON | Base64 `str` | about 1.33× |

- JSON can't hold raw bytes
- The SDK encodes for you
- `to_inline_part(img, "bytes" | "base64")`

<div class="bridge">

`base64.b64encode(...)` = `Convert.ToBase64String(...)`

</div>

---

## Tokens follow the resolution setting

- Gemini 3: a token budget per image
- `MEDIUM` ≈ 540 tokens, at any pixel size
- `LOW` ≈ 270 · `HIGH` ≈ 1,100
- Still shrink: smaller, faster upload
- `image.thumbnail((1024, 1024))`
- Our checks: about 818 input tokens each

---

## EXIF: what a photo leaks

- Camera maker, time, orientation
- Often the **GPS position** of the site
- Never send it to a third party
- Re-encode the pixels: a new JPEG has no EXIF

```text
before: (4000, 3000) 241749 bytes, EXIF tags: [271, 274, 34853]
after:  (768, 1024)   26694 bytes, EXIF tags: []
```

---

## Upright first, then re-encode

```python
with Image.open(io.BytesIO(data)) as opened:
    image = ImageOps.exif_transpose(opened).convert("RGB")
image.thumbnail((max_side, max_side))   # in place, returns None
buffer = io.BytesIO()
image.save(buffer, format="JPEG", quality=JPEG_QUALITY)
```

- Transpose while the orientation tag exists
- `thumbnail` keeps the aspect, never enlarges

<div class="bridge">

Pillow ≈ ImageSharp · `thumbnail` ≈ `ResizeMode.Max` · but in place

</div>

---

## Two small rules

- `sha256` of the **original** upload
- Same photo, same id: labels and recordings
- Pillow and live calls block
- `await asyncio.to_thread(prepare_image, data, ...)`
- Live caps: 30 s, 400 output tokens, no silent retries

---

## A checklist in the prompt

1. RX-200: TX OUT → duplexer TX IN
2. PX-50: RF OUT → duplexer TX IN
3. Fan lead plugged into J7
4. Every GND stud strapped to the ground bar

"Never guess: when unsure, say cannot_tell."

---

## The schema the model fills

```text
RackCheckAnswer
  verdict     "ok" | "miswired" | "cannot_tell"
  findings    <= 5 × {component, issue (<= 400 chars), severity}
  confidence  0..1
```

- Structured output, as in Class 3
- Here: plain google-genai, `response_json_schema`

---

## Our code decides

| The model said | We return |
| --- | --- |
| invalid JSON | `cannot_tell` + `model-output-invalid` |
| confidence < 0.6 | `cannot_tell` + `low-confidence` |
| `miswired`, no findings | `cannot_tell` + `no-findings` |

"Cannot tell" is a real answer

<div class="bridge">

Like validating an untrusted request body · shape, not truth

</div>

---

## What Gemini said: 5 of 6

| Photo | Label | Gemini | Conf. |
| --- | --- | --- | --- |
| rack-01, rack-02 | ok | ok | 1.00 |
| **rack-03 swapped** | **miswired** | **ok** | **1.00** |
| rack-04 fan out | miswired | miswired | 0.99 |
| rack-05 no ground | miswired | miswired | 0.95 |
| rack-06 blurry | cannot_tell | cannot_tell | 0.95 |

---

## Confidently wrong: rack-03

- Jumpers crossed; the model says "ok"
- Confidence 1.00: a self-report, not a probability
- The threshold catches unsure, not sure-and-wrong
- **Evaluate** on labeled photos
- **Show** findings and confidence
- **Keep a human** in the loop

---

## rack-05 thinks out loud

```text
[high] TX/RX jumpers: The TX jumper ... connects to TX OUT ... Wait,
       looking closer, ... However, the GND stud ... is ungrounded ...
[high] GND stud: The chassis GND stud ... has no ground strap ...
```

- 271 characters of self-correction
- Second finding: right
- Why `issue` allows 400 characters

---

<!-- _class: lab -->

# Lab 4.1: `rack-check`

**Goal:** prepare the photo, inline part, `check_rack`, the endpoint
**Check:** `make lab N=1` → `✔ Lab 4.1   14/14 passing`, then `make demo-vision` → `5/6`
**Time:** 40 min

---

<!-- _class: divider -->

# Break

10:30–10:45

---

<!-- _class: divider -->

# Voice

10:45–12:30 · Lesson 4.3 · Lab 4.2

---

## PCM16 in one slide

- **Sample rate:** 16 kHz = 16,000 samples/s
- **PCM16:** each sample 2 bytes, signed
- **Mono:** 1 channel
- 1 second = **32,000 bytes**
- Browsers record 48 kHz: resample first

---

## The WAV header

```text
163116 bytes of PCM = 5.097375 s
163160 bytes of WAV: b'RIFF' b'WAVE'
WavInfo(sample_rate=16000, channels=1, sample_width=2, frames=81558)
same PCM, header says 8000 Hz -> 10.19 s
```

- Raw PCM has no header
- WAV: 44 bytes that say rate, channels, width
- STT wants `audio/wav`

<div class="bridge">

`wave` ≈ NAudio's `WaveFileWriter` · header only, no resampling

</div>

---

## The voice socket

```text
client: binary PCM16 frames (<= 1 s)  -> server: {"type":"ack",...} each
client: {"type":"end"}                 -> server: {"type":"complete",...}
                                          server works: STT, /diagnose, TTS
                                       -> server: {"type":"answer",...}, close 1000
```

- Class 1's protocol, then one more message
- `?model=RX-200&tts=true`

---

## STT: check, then transcribe

- `wav_info`: 16 kHz, mono, 16-bit?
- Wrong format: `BadAudioError`, **before** paying
- Gemini: WAV inline part + "transcribe exactly"
- Empty → `[unrecognized audio]` → no `/diagnose`
- Recorded: keyed by sha256 of the **PCM**

---

## STT makes mistakes

```text
spoken:     ... and the TX light is amber. What could cause it?
transcript: ... and the TX-Lite is amber. What could cause it?
```

- The answer was still right
- Other words found RX-200 §5.2
- Send the transcript back: show what we heard

---

## TTS: short, summary, cached

- `gemini-3.8-flash-lite-tts`, API `v1beta`
- Speak `answer.summary` only
- At most 40 words (cost rule 5)
- Cache by hash of model + text
- q04's answer: 12.4 s, 605 KB of WAV

---

## The handler's rules

- Blocking work → `asyncio.to_thread`
- No question → no tokens, `answer: null`
- `voice.diagnose` → `CacheOutcome`
- `AppError` → one `error` message, close 1011
- Then: send `VoiceAnswer`, close 1000

---

## Recorded voice: what to expect

| Clip | You get |
| --- | --- |
| q01, q02, q04 | real answer, real speech |
| q04 | 0.6 N·m (v3.1), `superseded:` warnings |
| q03, q05 | real answer, fake tone (no recording) |
| q06 warranty | declines, recorded decline speech |

---

<!-- _class: lab -->

# Lab 4.2: The voice pipeline

**Goal:** `pcm_to_wav`, `transcribe`, `speak`, the voice WebSocket
**Check:** `make lab N=2` → `✔ Lab 4.2   12/12 passing`, then `make demo-voice`
**Time:** 75 min · **If behind:** paste the `speak` answer, `TTS=0`

---

<!-- _class: divider -->

# Lunch

12:30–13:30

---

<!-- _class: divider -->

# Redis semantic cache

13:30–15:00 · Lesson 4.4 · Lab 4.3

---

## Why cache answers

- Same fan alarm, every RX-200 technician
- Each answer: about 1,800 tokens
- Live Gemini: about 1 s
- A cache hit: under 1 ms, 0 tokens
- …but only when it's **safe**

---

## Exact, then semantic

```text
request -> exact key?     normalized question, same tenant/version/model  hit-exact
        -> KNN 1 in Redis same filters, cosine distance <= 0.12           hit-semantic
        -> miss           run the chain, store with a TTL                 miss
```

- Exact: "Fan  STOPPED" = "fan stopped"
- Semantic: same meaning, other words

<div class="bridge">

`IDistributedCache` with a tenant + version key · but a hit may be another question

</div>

---

## The cache key

```text
fielddx:cache:v{version}:{tenant}:{sha256(model + question + symptoms)}
fielddx:cache:v1:default:569cd0a5d222e97b...
fielddx:cache:v1:default:569cd0a5d222e97b...:vec    (hash: tags, vector, answer)
```

- Two keys per entry, same prefix
- Version and tenant first: one `SCAN` pattern

---

## Isolation

- **Tenant:** `X-Tenant-ID`, in every key and filter
- `acme:*` → 422: no key-pattern tricks
- **Source version:** from the knowledge index
- `make index` changed rows → version + 1
- Old entries: unreachable at once

---

## KNN inside a TAG filter

```text
(@tenant:{default} @version:{1} @model:{RX\-200}
 @symptoms:{81b7c13fd3d71a8d} @space:{gemini})
  =>[KNN 1 @embedding $vec AS distance]
```

- Redis 8 Query Engine: `FT.CREATE`, HNSW, COSINE, 768
- `space`: never compare Gemini with local vectors

---

## The threshold, measured

| Pair | Cosine distance |
| --- | --- |
| Typed paraphrases | 0.009–0.019 |
| Voice vs typed | ≤ 0.076 |
| Torque clip vs its typed twin | 0.117 (same intent) |
| Different golden questions | ≥ 0.206 |

**0.12** sits in the gap

---

## Only good answers, never forever

- `is_cacheable`: answered, real, checked
- No declines, no `recording-miss`
- **TTL:** 3600 s on both keys
- **Invalidate:** `SCAN` + `UNLINK`
- Never `KEYS` in production

---

## What the client sees

```text
X-Cache: hit-semantic          hit-exact | hit-semantic | miss | bypass
X-Cache-Distance: 0.0188
X-Cache-Saved-Tokens: 1832
Server-Timing: app;dur=0.9
"usage": {"inputTokens": 0, "outputTokens": 0, "cached": true}
```

- Semantic hits add a `cache:` warning
- Redis down → `bypass`, a normal answer, retry in 15 s

---

## The numbers

| | Server time | Tokens | Est. cost |
| --- | --- | --- | --- |
| Miss (recorded) | about 12 ms | 1832 | $0.00027 |
| Miss (live Gemini) | about 1 s (not measured) | 1832 | $0.00027 |
| Hit (exact / semantic) | 0.4 / 0.9 ms | 0 | $0 |

Placeholder prices: say "estimated"

---

<!-- _class: lab -->

# Lab 4.3: A cache in front of `/diagnose`

**Goal:** exact key, wiring, lookup + store, invalidate
**Check:** `make lab N=3` → `✔ Lab 4.3   13/13 passing`, then `make demo-cache`
**Time:** 65 min · **If behind:** the trainer shows invalidation

---

<!-- _class: divider -->

# Break

15:00–15:15

---

<!-- _class: divider -->

# Streaming: WebSocket vs WebRTC

15:15–16:15 · Lesson 4.5 · trainer demos · optional Lab 4.4

---

## A WebSocket is a pipe

- One TCP connection, our own messages
- Every byte arrives, in order
- A lost packet stalls everything behind it
- Fine for push-to-talk (Lab 4.2)
- Stutter for live talk on weak links

---

## WebRTC: two jobs

- **Signalling:** agree how to talk
- SDP offer → SDP answer, over any channel
- Ours: `POST /api/v1/webrtc/offer`
- **Media:** audio over UDP, not HTTP
- RTP packets of Opus, 48 kHz, encrypted

---

## ICE, jitter, data channel

- **ICE:** find a working network path
- Candidates: local, STUN, TURN relay
- Jitter buffer smooths uneven packets
- Lost packets hidden, not resent
- Data channel: "stop", then the transcript

---

## Our receiver (Lab 4.4)

```text
browser mic -> Opus/RTP -> aiortc track.recv() -> AudioFrame 48 kHz stereo
            -> AudioResampler(s16, mono, 16 kHz) -> AudioBuffer (Class 1)
"stop" on the data channel -> STT -> {"type": "transcript", ...}
```

<div class="bridge">

aiortc ≈ SIPSorcery · but no hub: peer to peer over UDP

</div>

---

## Which one when

| | WebSocket | WebRTC |
| --- | --- | --- |
| Transport | TCP, all resent | UDP, late = dropped |
| Best for | push-to-talk | live two-way talk |
| Setup | one URL | signalling + ICE |
| Proxies | usually fine | often needs TURN |

---

## Trainer demo: WebRTC

- <http://localhost:8000/webrtc>
- Browser mic → aiortc → `AudioBuffer` → STT
- Try it in Chrome or Edge
- Recorded mode: `[unrecognized audio]`, by design
- Same machine only: no STUN/TURN

---

## Trainer demo: Gemini Live

- `gemini-3.8-live`: stream **with the model**
- Speech in, speech out, as you talk
- Enable context-window compression
- Keep sessions short
- No RAG: no citations, no guardrails

---

<!-- _class: lab -->

# Optional Lab 4.4: WebRTC receiver

**Goal:** answer the offer, resample to 16 kHz mono, fill `AudioBuffer`
**Check:** `make webrtc-check` → `✔ Lab 4.4   6/6 passing` (about 20–30 s)
**Time:** fast finishers · otherwise: catch up on Labs 4.1–4.3

---

<!-- _class: divider -->

# Final demo and wrap-up

16:15–17:00 · photo, voice, cache · quiz

---

## Show it works

```bash
make db-up && make index && make redis-up
make run              # terminal 1: keeps running
# terminal 2:
curl -s -F file=@../../../data/images/rack-04-px50-fan-unplugged.png \
  localhost:8000/api/v1/inspections/3fa85f64-5717-4562-b3fc-2c963f66afa6/rack-check
make demo-vision      # 5/6 (rack-03: ok at 1.00, wrong)
make demo-voice CLIPS="q04-fan-torque q04-fan-torque"  # miss, then hit-exact
make demo-cache       # miss -> hit-semantic 0.0188 -> hit-exact
make check            # 203 passed, 6 skipped
# after Lab 4.4: 203 passed, 5 skipped, 6 deselected
```

---

## What you built today

- A rack check that says "cannot tell"
- A model that's confidently wrong, caught by an eval
- Voice in, cited answer and speech out
- A cache that's fast **and** safe
- WebSocket vs WebRTC, and when to pick each
- Zero model cost, all day

---

## Next steps

- Take the [quiz](../quiz.md)
- `git pull` tonight for `solution/`
- Class 5: unit, contract and container tests in CI
- Questions: ask now, or in the class chat
