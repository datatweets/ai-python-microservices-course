# Class 4: Multimodal AI and API integration (vision, voice, Redis cache)

The fourth slice of the **Field Diagnosis Assistant**: Classes 1–3 (intake, knowledge
index, cited RAG answers), plus a rack-photo check with a vision model, a voice pipeline
(speech-to-text, diagnose, text-to-speech) over a WebSocket, a Redis semantic cache in
front of `/diagnose`, and an optional WebRTC receiver.

```bash
make setup                    # install Python packages into .venv (uses uv)
make check                    # run every test and show your lab progress (Docker for db/redis tests)
make lab N=3                  # run only Lab 4.3's tests
make db-up && make index      # Postgres + pgvector with the shipped chunks (no API calls)
make redis-up                 # Redis 8 on localhost:6379 (the answer cache)
make run                      # start the API on http://localhost:8000 (docs at /docs)
make demo-vision              # rack-check the six photos in data/images
make demo-voice               # ask two recorded voice questions; saves the spoken answers
make demo-cache               # a question, then a paraphrase: miss, then hit-semantic
make webrtc-check             # optional Lab 4.4 (installs aiortc on first use)
make help                     # every other command
```

Check a rack photo, then ask the same question twice in different words:

```bash
curl -s -F file=@../../../data/images/rack-04-px50-fan-unplugged.png \
  localhost:8000/api/v1/inspections/3fa85f64-5717-4562-b3fc-2c963f66afa6/rack-check
curl -si localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' -d '{"model": "RX-200",
  "question": "The cooling fan on the amplifier stopped and the front panel shows a blinking red fan light. What should I check first?"}' | grep -i x-cache
```

- `app/services/vision.py`, `app/api/vision.py`: prepare the photo, inline part, `check_rack` (Lab 4.1)
- `app/services/voice.py`, `app/api/voice.py`: WAV, transcribe, speak, the voice WebSocket (Lab 4.2)
- `app/services/cache.py`: exact key, KNN lookup, store with TTL, invalidate, wiring (Lab 4.3)
- `app/webrtc/receiver.py`: resample WebRTC audio into the AudioBuffer (optional Lab 4.4)
- Given: `app/models/multimodal.py`, `app/services/multimodal.py` (vision, STT and TTS models
  in fake, recorded and gemini modes), `app/services/audio.py`, the Redis client and index
  (`ensure_index`), the cache's FastAPI wiring, `static/webrtc.html` and the demo scripts

Search the code for `TODO(lab4.` to find your work. Classes 1–3 are complete here.

**Nothing costs money by default.** `FIELDASSIST_LLM_PROVIDER=recorded` replays real
Gemini answers: rack checks from `data/recordings/vision/` (by the photo's sha256), speech
from `data/audio/transcripts.json` (by the sha256 of the PCM samples), spoken answers from
`data/recordings/tts/`, and diagnoses from `data/recordings/rag/`. A miss falls back to a
fake and says so in a warning. `gemini` makes live calls (timeouts, token caps, one retry).

**The cache is optional.** Without Redis, `/diagnose` still answers, with `X-Cache: bypass`.
With Redis, the response headers show what happened: `X-Cache: miss | hit-exact |
hit-semantic`, `X-Cache-Distance`, `X-Cache-Saved-Tokens` and `Server-Timing`. Send
`X-Tenant-ID` to keep tenants apart. After `make index` changes rows, old entries are
never read again; `make cache-invalidate` deletes them.

**WebRTC (optional Lab 4.4).** `uv sync --group webrtc`, `make run`, then open
<http://localhost:8000/webrtc>, allow the microphone, ask a question and press Stop.
