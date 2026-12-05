# Lab 4.2: The voice pipeline

**Goal:** turn a spoken question into a cited answer (and optionally speech) over a WebSocket: audio → STT → diagnose → TTS · **Time:** 75 min · **Files you'll edit:** `app/services/voice.py`, `app/api/voice.py`

## What you'll build

`WS /ws/v1/inspections/{inspectionId}/voice?model=RX-200&tts=true`. The phone streams PCM16 exactly as in Class 1, sends `{"type":"end"}`, and gets one more message: what we heard, the `/diagnose` answer, and the answer as a spoken WAV. In `recorded` mode the six shipped clips get real Gemini transcripts, answers and speech, for free:

```text
▶ q04-fan-torque (RX-200, 5.1 s, answerable)
  spoken:     What torque should I use on the fan mounting screws when I replace the PA fan?
  complete:   163116 bytes, 5.1 s
  transcript: What torque should I use on the fan mounting screws when I replace the PA fan?  [recorded]
  answer:     answered [recorded, cache bypass]
              When replacing the PA fan assembly, the four fan mounting screws should be tightened to 0.6 N·m
              using a calibrated torque driver, according to version 3.1 of the manual.
  audio:      /tmp/fielddx-voice/q04-fan-torque-answer.wav (605308 bytes, 12.4 s)
```

The final message, shortened. `cache` says `bypass` until Lab 4.3 puts Redis in front of `/diagnose`:

```json
{"type": "answer",
 "transcript": {"text": "What torque should I use ...?", "durationSeconds": 5.1, "sha256": "7d30f894...",
                "model": "gemini-3.5-flash-lite", "provider": "recorded", "warnings": []},
 "answer": {"status": "answered", "summary": "... 0.6 N·m ...", "steps": [...], "citations": [...],
            "warnings": ["superseded: rx-200-manual-v3.0#6-procedures-6-1-replacing-the-pa-fan-assembly#0 (v3.0) ..."],
            "usage": {"inputTokens": 1375, "outputTokens": 183, "estCostUsd": 0.0002107, "cached": false},
            "provider": "recorded"},
 "cache": "bypass",
 "audioBase64": "UklGRiQsAQBXQVZF..."}
```

## Before you start

- [ ] You've read [Lesson 4.3](../../lessons/03-audio-stt-tts.md).
- [ ] You're in `classes/4-multimodal/start`. Search for `TODO(lab4.2)`: there are four markers in two files.
- [ ] Already given, so read them: `Transcript`, `VoiceAnswer` and `VoiceError` in `app/models/multimodal.py`; `wav_info` and `wav_pcm` in `app/services/audio.py`; `SpeechCache` and `speech_text` in `app/services/voice.py`; `speech_key` in `app/services/multimodal.py`; `VoiceServices`, `receive_audio`, `question_from` and `error_for` in `app/api/voice.py`.
- [ ] For Step 5: `make db-up` and `make index` (as in Class 3). Redis isn't needed: without Lab 4.3, the answers say `cache: bypass`.
- [ ] Lab 4.1 isn't needed. This lab stands alone.

Run `make lab N=2` now: `✘ Lab 4.2   0/12 passing   (12 to go)`, with all four TODOs listed.

## Steps

### Step 1: A WAV header for raw PCM

In `app/services/voice.py`, find `# TODO(lab4.2): Write a WAV file in memory with the wave module.` Open a `wave` writer on an `io.BytesIO()`, set 1 channel, a sample width of `BYTES_PER_SAMPLE` (2 **bytes**) and a frame rate of `rate`, write the samples, and return the buffer's bytes.

The `wave` module counts in **frames**: one frame is one sample for every channel. For our mono PCM16, a frame is one 2-byte sample, so the frame rate is the sample rate (16,000 frames per second) and 1 s of audio is 16,000 frames, 32,000 bytes.

<details><summary>Hint</summary>

```python
buffer = io.BytesIO()
with wave.open(buffer, "wb") as wav:
    wav.setnchannels(1)
    ...
return buffer.getvalue()
```

Return after the `with` block: the writer completes the header when it closes.
</details>

<details><summary>Show the answer</summary>

```python
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(BYTES_PER_SAMPLE)
        wav.setframerate(rate)
        wav.writeframes(pcm)
    return buffer.getvalue()
```
</details>

Check:

```bash
uv run pytest -m lab4_2 -k pcm_to_wav
```

```text
2 passed, 1 skipped, 206 deselected
```

Now run the "See it" code of [Lesson 4.3](../../lessons/03-audio-stt-tts.md#see-it): 44 more bytes, and the wrong rate doubles the duration.

### Step 2: Transcribe, after checking the format

Find `# TODO(lab4.2): Check the format, call STT, return a Transcript.`

1. Read the header with `wav_info`. Anything but 16 kHz, 1 channel and sample width 2 raises `BadAudioError`, with a message that says what you got and what we need. Check **before** the paid call.
2. Ask `stt.transcribe`. Squeeze runs of spaces and newlines in its text to single spaces. Nothing left? Use `UNRECOGNIZED`.
3. Return a `Transcript` with the text, the clip's duration, the sha256 of `wav_pcm(wav)` (the samples, not the file: recorded STT is keyed by it), and the reply's `model`, `provider` and `warnings`.

<details><summary>Hint</summary>

Compare all three values at once: `(info.sample_rate, info.channels, info.sample_width) != (SAMPLE_RATE_HZ, 1, 2)`. `" ".join(text.split())` squeezes the whitespace. `x or y` gives `y` when `x` is empty, like `string.IsNullOrEmpty(x) ? y : x`.
</details>

<details><summary>Show the answer</summary>

```python
    info = wav_info(wav)
    if (info.sample_rate, info.channels, info.sample_width) != (SAMPLE_RATE_HZ, 1, 2):
        raise BadAudioError(
            f"Got {info.sample_rate} Hz, {info.channels} channel(s), "
            f"{info.sample_width * 8}-bit audio; we need 16000 Hz, mono, 16-bit PCM."
        )
    reply = stt.transcribe(wav)
    text = " ".join(reply.text.split()) or UNRECOGNIZED
    return Transcript(
        text=text,
        duration_seconds=info.duration_seconds,
        sha256=hashlib.sha256(wav_pcm(wav)).hexdigest(),
        model=reply.model,
        provider=reply.provider,
        warnings=reply.warnings,
    )
```
</details>

Check:

```bash
uv run pytest -m lab4_2 -k test_transcribe
```

```text
3 passed, 1 skipped, 205 deselected
```

### Step 3: Speak, briefly, once

Find `# TODO(lab4.2): Shorten, look in the cache, synthesize, remember.`

1. Keep at most `max_words` words, joined by single spaces.
2. Use `SPEECH_CACHE` unless the caller passed a cache. The key is the given `speech_key(...)` of the TTS model, its voice and the **shortened** text: another voice is another recording.
3. In the cache? Return it. Otherwise synthesize, store the WAV bytes, and return them.

<details><summary>Hint</summary>

`text.split()[:max_words]` keeps the first words. Test `if cache is None`, not `cache or SPEECH_CACHE`: an empty dict is falsy, so a caller's fresh `{}` would be swapped for the global cache. `tts.synthesize(text)` returns a `SpeechAudio`; its `.wav` holds the bytes.
</details>

**If your class is behind,** the trainer may skip text-to-speech. Paste the answer below and move on, and use `TTS=0` in Step 5.

<details><summary>Show the answer</summary>

```python
    text = " ".join(text.split()[:max_words])
    cache = SPEECH_CACHE if cache is None else cache
    key = speech_key(tts.model, tts.voice, text)
    if key in cache:
        return cache[key]
    wav = tts.synthesize(text).wav
    cache[key] = wav
    return wav
```
</details>

Check:

```bash
uv run pytest -m lab4_2 -k test_speak
```

```text
2 passed, 1 skipped, 206 deselected
```

**Predict, then run.** With an empty cache `c`, you call `speak("Reseat the fan connector J7 now.", tts, max_words=3, cache=c)`, then `speak("Reseat   the fan", tts, cache=c)`. How many times does `tts.synthesize` run? Guess, then try it in `uv run python` with `tts = RecordingTextToSpeech()` (`from tests.fakes import RecordingTextToSpeech`) and look at `tts.texts`.

<details><summary>Answer</summary>

Once: `tts.texts` is `['Reseat the fan']`. The key is built from the **shortened** text, and shortening also squeezes the spaces, so both calls ask for the same three words. (If you keyed the long text, it would run twice.)
</details>

Use `-k test_speak`, not `-k speak`: `-k speak` also selects `test_voice_socket_can_speak_the_answer` (3 tests). And `-k voice` selects all 12, because `-k` also matches the module name, `test_lab4_2_voice.py`.

### Step 4: The voice WebSocket

In `app/api/voice.py`, find `# TODO(lab4.2): Run the voice pipeline: audio -> STT -> diagnose -> (TTS) -> answer.` The comment has five steps. The flow:

```text
accept -> receive_audio (given: Class 1's protocol) -> None? return
       -> transcribe(pcm_to_wav(buffer.audio()))      in a thread
       -> question_from(transcript)  -> a question? voice.diagnose(DiagnosisRequest)   in a thread
       -> tts? speak(speech_text(answer)) -> Base64    in a thread
       -> send VoiceAnswer, close(CLOSE_NORMAL)
       any AppError -> error_for(exc) -> close_with(websocket, message, code)
```

Four rules:

- **No question, no tokens.** If `question_from` returns `None` (nothing usable heard), don't call `voice.diagnose`. Send the answer with `answer=None` and `cache="bypass"`. With `tts=true`, `speech_text(None)` still says "Sorry, I could not hear a question."
- **Blocking work goes to a thread.** STT, `/diagnose` (psycopg, the chain) and TTS all block, so each goes through `asyncio.to_thread`.
- **`voice.diagnose` returns a `CacheOutcome`**: the response is `outcome.response` and the cache status `outcome.status`. It's Class 3's `/diagnose` behind Lab 4.3's cache.
- **Errors become one message, then a close.** Catch `AppError` around the work and call `close_with(websocket, *error_for(exc))`: a STT or Gemini failure sends `{"type":"error","code":"upstream_unavailable",...}` and closes with 1011.

<details><summary>Hint</summary>

Set typed defaults first, so every path has values: `answer: DiagnosisResponse | None = None`, `cache: CacheStatus = "bypass"` and `audio_base64 = None`. The type on `cache` tells mypy it can only be one of the four `X-Cache` values. `DiagnosisRequest(inspection_id=inspection_id, model=model, question=question)`: Pydantic accepts the Python field names. `base64.b64encode(wav).decode("ascii")` makes the string for `audioBase64`. Build the reply with `VoiceAnswer(transcript=..., answer=..., cache=..., audio_base64=...)` and send it with the given `send_message(websocket, reply)`.
</details>

<details><summary>Show the answer</summary>

```python
    await websocket.accept()
    buffer = await receive_audio(websocket, settings)
    if buffer is None:
        return
    try:
        transcript = await asyncio.to_thread(transcribe, pcm_to_wav(buffer.audio()), voice.stt)
        question = question_from(transcript)
        answer: DiagnosisResponse | None = None
        cache: CacheStatus = "bypass"
        if question is not None:
            request = DiagnosisRequest(inspection_id=inspection_id, model=model, question=question)
            outcome = await asyncio.to_thread(voice.diagnose, request)
            answer, cache = outcome.response, outcome.status
        audio_base64 = None
        if tts:
            wav = await asyncio.to_thread(
                speak, speech_text(answer), voice.tts, max_words=settings.tts_max_words
            )
            audio_base64 = base64.b64encode(wav).decode("ascii")
    except AppError as exc:
        message, code = error_for(exc)
        await close_with(websocket, message, code)
        return
    reply = VoiceAnswer(
        transcript=transcript, answer=answer, cache=cache, audio_base64=audio_base64
    )
    logger.info(
        "voice-answer",
        extra={"fields": {"provider": transcript.provider, "cache": cache, "tts": tts}},
    )
    await send_message(websocket, reply)
    await websocket.close(code=CLOSE_NORMAL)
```
</details>

Check:

```bash
uv run pytest -m lab4_2 -k voice_socket
```

```text
5 passed, 1 skipped, 203 deselected
```

The tests replace `get_voice_services` with fakes (`ScriptedSpeechToText`, a recording TTS and a fake diagnoser), so they need no database. The last one, `test_voice_socket_with_a_shipped_clip_in_recorded_mode`, streams `q01-fan-alarm.wav` and checks that recorded STT found its transcript by the PCM's sha256.

### Step 5: Ask by voice

Start the database and the API, then run the demo in a second terminal:

```bash
make db-up && make index
make run
make demo-voice                    # q01 and q04, with spoken answers
```

Moved Postgres to another port? Set `FIELDASSIST_DATABASE_URL` to match and restart `make run`: `fastapi dev` reloads only on `.py` changes, not on `.env`.

You get the q04 output from the top of this page, and q01. The first line is the tenant (`X-Tenant-ID`): a fresh `demo-…` id each run, so the cache (Lab 4.3) starts empty for every run. Pick one with `TENANT=acme`.

```text
Tenant demo-08e77087

▶ q01-fan-alarm (RX-200, 6.0 s, answerable)
  spoken:     The cooling fan on the amplifier stopped, and the fan light is blinking red. What should I check first?
  complete:   190604 bytes, 5.96 s
  transcript: The cooling fan on the amplifier stopped and the fan light is blinking red. What should I check first?  [recorded]
  answer:     answered [recorded, cache bypass]
              The cooling fan stopped and the FAN LED is blinking red due to a loose fan connector J7 or J8.
     1. Put the transmitter in standby, reseat J7 and J8, check the alarm clears within 30 s  ['rx-200-manual-v3.1#5-troubleshooting-5-1-pa-fan-alarm-pa-fan-fail#0']
  audio:      /tmp/fielddx-voice/q01-fan-alarm-answer.wav (376828 bytes, 7.7 s; play: afplay /tmp/fielddx-voice/q01-fan-alarm-answer.wav)
  round trip: 107 ms
```

`cache bypass` until Lab 4.3 is done; `cache miss` after. The spoken answers are saved in your system's temp folder, under `fielddx-voice/`: `/tmp/fielddx-voice/` in the Dev Container, `$TMPDIR/fielddx-voice/` on a Mac. On a Mac, `afplay` plays them. In the Dev Container there's no speaker, so write them into your project with `--out` and open them from VS Code's Explorer (it can play WAV files):

```bash
uv run python -m scripts.demo_voice q04-fan-torque --server ws://localhost:8000 --out answers
```

q04's answer is the RX-200 v3.1 torque, 0.6 N·m. Its `answer.warnings` (in the JSON, not in the demo's printout) include two `superseded:` lines: the v3.0 sections with the old 1.2 N·m value were dropped before the model saw them, as in Class 3.

Now the other clips:

```bash
make demo-voice CLIPS="q05-storm-noisy q06-warranty-out-of-scope"
```

- **q05** (noisy): the transcript says "the **TX-Lite** is amber" for "the TX light is amber". The answer is still right (surge arrestor, water in the jumper). This clip has no recorded speech, so you hear the fake voice: a 2.6 s tone.
- **q06** (out of scope): `insufficient_evidence`, and the spoken answer is the recorded decline: "I don't have enough evidence in the manuals or the service history to answer this safely. Please escalate to second-line support."

q03 has no recorded speech either (a 3.0 s tone). Text only: `make demo-voice TTS=0`.

## Check your work

```bash
make lab N=2
```

```text
================ 12 passed, 1 skipped, 196 deselected in 0.18s =================
================================= Lab progress =================================
  ✔ Lab 4.2   12/12 passing
```

Also try, with `make run` going:

- Leave out `?model=` (or use `model=RX-500`): the connection is refused with HTTP 403 before it opens. Every question must name the equipment model, and FastAPI rejects a WebSocket with a bad query parameter that way.
- Send one second of silence (`bytes(32_000)`) with `tts=true`, for example by adapting `scripts/demo_voice.py`. You get `"text": "[unrecognized audio]"`, `"provider": "fake"`, `recording-miss: answered by fake model`, `"answer": null`, and the recorded "Sorry, I could not hear a question" speech.
- In the `make run` terminal, find the `voice-answer` log line.

## Stretch goals (if you finish early)

- Run `make demo-voice CLIPS="q01-fan-alarm q01-fan-alarm"`. Both answers say `cache bypass`, and both cost the same tokens. After Lab 4.3, the second one says `cache hit-exact` and costs none.
- Make a 48 kHz WAV (`pcm_to_wav(pcm, rate=48_000)`) and pass it to `transcribe`. Read the `BadAudioError` text. Would a technician's app developer know what to fix?
- `speech_text` speaks only the summary. Change it locally to add step 1, and count the words. When does the 40-word cap cut it?

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `make demo-voice` fails with `websockets.exceptions.InvalidStatus: server rejected WebSocket connection: HTTP 500`; the API log ends with `NotImplementedError: TODO(lab4.2): Run the voice pipeline` | The handler is still the TODO | Finish Step 4 |
| `wave.Error: bad sample width` | `setsampwidth(16)`: it takes bytes | `wav.setsampwidth(BYTES_PER_SAMPLE)` (2) |
| `wave.Error: sample width not specified` | `writeframes` before the three `set...` calls, or one is missing | Set channels, width and rate first |
| `AssertionError: Got (rate, channels, bytes/sample) = (48000, 1, 2)` | A fixed rate instead of the `rate` argument | `wav.setframerate(rate)` |
| `app.errors.BadAudioError: Got 48000 Hz, 1 channel(s), 16-bit audio; we need 16000 Hz, mono, 16-bit PCM.` | Your own check works; the WAV was written with the wrong rate | Fix `pcm_to_wav` (Step 1) |
| `AssertionError: Check the format BEFORE paying for a speech-to-text call` | `stt.transcribe` runs before `wav_info` | Check first, then call |
| `Failed: DID NOT RAISE` in `test_transcribe_rejects_audio_in_the_wrong_format` (the stereo or the 8-bit case) | Only the sample rate is checked, so a 16 kHz stereo or 8-bit file would go to the paid call | Compare all three: rate, channels and sample width |
| `AttributeError: 'NoneType' object has no attribute 'summary'` in `test_voice_socket_does_not_diagnose_when_nothing_was_heard` | `speak(answer.summary, ...)`, but nothing was heard, so `answer` is `None` | `speak(speech_text(answer), ...)`: it has a short spoken reply for `None` |
| `AssertionError: Another voice is another recording: speech_key(model, voice, text)` | The cache key has no voice (for example a hash of the model and the text only) | `key = speech_key(tts.model, tts.voice, text)` |
| `AssertionError: No question heard: don't spend tokens on /diagnose` | `voice.diagnose` runs for `[unrecognized audio]` | Use `question_from(transcript)` and skip when it's `None` |
| `AssertionError: Catch AppError and send error_for(exc)` | An upstream error escaped, or you sent your own message | `except AppError as exc:` then `close_with(websocket, *error_for(exc))` |
| `AttributeError: 'WebSocketDenialResponse' object has no attribute 'code'` | There's no `except AppError` at all, so the error escaped the socket handler | Add the `except AppError as exc:` block above |
| `Recording miss: {...}. Send the PCM through pcm_to_wav unchanged.` | The samples changed on the way (sliced, resampled, header bytes added) | `pcm_to_wav(buffer.audio())`, nothing else |
| The answer has `"provider": "fake"` and `recording-miss` for a shipped clip | The question text differs from the recording (STT miss, or you changed `question_from`) | Check the transcript's `provider` first; it must be `recorded` |
| The demo prints ``✘ error:    upstream_unavailable: Could not connect to the knowledge database at postgresql://...`` | Postgres isn't running, or isn't at that URL (your `try/except AppError` works!) | `make db-up && make index`; moved the port? Fix `FIELDASSIST_DATABASE_URL` and restart `make run` |
