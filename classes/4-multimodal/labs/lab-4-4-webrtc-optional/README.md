# Optional Lab 4.4: WebRTC receiver

**Goal:** accept a browser's WebRTC offer, read its microphone audio, and resample it into the `AudioBuffer` for speech-to-text · **Time:** 30–45 min (for fast finishers) · **Files you'll edit:** `app/webrtc/receiver.py`

This lab is **optional**. It isn't part of `make check`, and nothing else depends on it. If Labs 4.1–4.3 aren't done, finish those first.

## What you'll build

The server side of the trainer's demo. The given page `static/webrtc.html` (served at <http://localhost:8000/webrtc>) sends an SDP offer to `POST /api/v1/webrtc/offer`. Your code answers it with **aiortc**, receives the Opus audio over UDP, resamples it to 16 kHz mono PCM16, and fills Class 1's `AudioBuffer`. When the page sends "stop" on the data channel, the given `finish` transcribes the buffer and sends back:

```text
{"type": "transcript", "text": <what STT heard>, "provider": "recorded" | "fake" | "gemini",
 "durationSeconds": <seconds of audio>, "totalBytes": <bytes in the buffer>, "sha256": <of the PCM>}
```

```text
browser mic -> Opus/RTP -> aiortc track.recv() -> AudioFrame (48 kHz, stereo)
            -> AudioResampler(s16, mono, 16 kHz) -> PCM16 -> AudioBuffer      (you)
"stop" on the data channel -> finish(): STT -> {"type": "transcript", ...}     (given)
```

## Before you start

- [ ] You've read [Lesson 4.5](../../lessons/05-websocket-vs-webrtc.md).
- [ ] Search for `TODO(lab4.4)` in `app/webrtc/receiver.py`: there are two markers.
- [ ] Already given, so read them: `WebRtcSession`, `SESSIONS`, `finish`, `attach_controls` and `close_session` in `app/webrtc/receiver.py`; the endpoint in `app/api/webrtc.py`; `WebRtcDescription` in `app/models/multimodal.py`.
- [ ] Run the lab's tests once. This also installs the optional packages (`aiortc==1.16.0`, `av==19.0.2`) into your `.venv` the first time:

```bash
make webrtc-check
```

```text
================= 5 failed, 1 passed, 208 deselected in 19.54s =================
================================= Lab progress =================================
  ✘ Lab 4.4   1/6 passing   (5 to go)

  Not done yet (that's expected while you work through the labs):
    • TODO(lab4.4): Create the peer connection, hook up the audio track, answer the offer.
    • TODO(lab4.4): Resample every frame and feed the buffer.
```

The one passing test checks the given endpoint: an SDP **answer** sent to the offer endpoint gets a 422. Once aiortc is installed, the other labs' test lines change slightly: `1 skipped` disappears and `deselected` grows by 6, because pytest can now collect this file. `make check` then ends with `203 passed, 5 skipped, 6 deselected`.

Below, each step's check uses `uv run --group webrtc pytest ...`. The `--group webrtc` keeps aiortc installed. (`make setup` runs a plain `uv sync`, which removes it again; `make webrtc-check` puts it back.)

## Steps

### Step 1: Read, resample, buffer

Find `# TODO(lab4.4): Resample every frame and feed the buffer.` in `read_audio`.

1. Import inside the function (aiortc is optional, so the module must import without it): `AudioResampler` from `av.audio.resampler` and `MediaStreamError` from `aiortc.mediastreams`.
2. Make **one** resampler to 16-bit (`"s16"`), mono, `SAMPLE_RATE_HZ`.
3. Loop on `await track.recv()`. `MediaStreamError` means the track ended: return.
4. Resample each frame and turn every frame it gives back into PCM bytes (`to_ndarray().tobytes()`). If adding them would pass `max_bytes`, return; otherwise add them to the buffer.

<details><summary>Hint</summary>

`resample` returns a **list** of frames (it may hold samples back, or split them), so loop over it. A 20 ms browser frame (960 samples at 48 kHz, stereo) becomes about 320 mono samples at 16 kHz: 640 bytes. Compare `buffer.total_bytes + len(pcm)` with `max_bytes`.
</details>

<details><summary>Show the answer</summary>

```python
    from aiortc.mediastreams import MediaStreamError
    from av.audio.resampler import AudioResampler

    resampler = AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE_HZ)
    while True:
        try:
            frame = await track.recv()
        except MediaStreamError:
            return
        for out in resampler.resample(frame):
            pcm = out.to_ndarray().tobytes()
            if buffer.total_bytes + len(pcm) > max_bytes:
                return
            buffer.add(pcm)
```
</details>

Check:

```bash
uv run --group webrtc pytest -m lab4_4 -k read_audio
```

```text
3 passed, 211 deselected
```

The tests feed a fake "browser" track: 50 frames of a 48 kHz stereo tone (1 s) must become 30,000–32,000 bytes.

**Predict, then run.** Why does the test accept a range, not exactly 32,000 bytes? Guess, then run `read_audio(BrowserLikeTrack(frames=50), buffer, 10_000_000)` yourself (`BrowserLikeTrack` is in `tests/test_lab4_4_webrtc.py`) and print `buffer.total_bytes`.

<details><summary>Answer</summary>

You get 31,968 bytes, 32 short of 1 s. 1 s of 16 kHz mono PCM16 is 32,000 bytes, but a resampler keeps a few samples back to filter across frame edges, and they only come out when you flush it. For speech, 1 ms less doesn't matter.
</details>

### Step 2: Answer the offer (signalling)

Find `# TODO(lab4.4): Create the peer connection, hook up the audio track, answer the offer.` in `accept_offer`.

1. Import `RTCPeerConnection` and `RTCSessionDescription` from `aiortc` (inside the function).
2. Put a new peer connection in a `WebRtcSession` (`max_bytes` from `settings.max_audio_bytes`), add it to `SESSIONS`, and call the given `attach_controls`.
3. Register a track handler: when an `"audio"` track arrives, start `read_audio` for it as a task and keep it in `session.reader`.
4. Apply the browser's offer as the remote description, then create an answer and set it as the local description. Both calls are `await`ed.
5. Return a `WebRtcDescription` of type `"answer"` with the local SDP.

Why keep the session in `SESSIONS`? The endpoint returns long before the call ends. Without a reference, Python's garbage collector may delete the peer connection mid-call.

<details><summary>Hint</summary>

aiortc uses decorators for events, like `+=` on a C# event:

```python
@pc.on("track")
def on_track(track):
    if track.kind == "audio":
        session.reader = asyncio.ensure_future(read_audio(...))
```

Register it **before** `setRemoteDescription`: the track arrives while the offer is applied.
</details>

<details><summary>Show the answer</summary>

```python
    from aiortc import RTCPeerConnection, RTCSessionDescription

    pc = RTCPeerConnection()
    session = WebRtcSession(pc=pc, max_bytes=settings.max_audio_bytes)
    SESSIONS.add(session)
    attach_controls(session, stt)

    @pc.on("track")
    def on_track(track: Any) -> None:
        if track.kind == "audio":
            session.reader = asyncio.ensure_future(
                read_audio(track, session.buffer, session.max_bytes)
            )

    await pc.setRemoteDescription(RTCSessionDescription(sdp=offer.sdp, type=offer.type))
    await pc.setLocalDescription(await pc.createAnswer())
    return WebRtcDescription(sdp=pc.localDescription.sdp, type="answer")
```
</details>

Check (about 10 s: real ICE runs between two peers on your machine):

```bash
uv run --group webrtc pytest -m lab4_4 -k offer
```

```text
2 passed, 212 deselected
```

The given endpoint around your code also handles a broken offer: an SDP that aiortc can't use (it raises `ValueError`) becomes a 422 ProblemDetails, and the half-made peer connection is hung up (`close_new_sessions`), so nothing leaks. The `answers_with_sdp` test checks both.

### Step 3: Audio flows, "stop" returns a transcript

No new code. The last test plays the browser: a real aiortc peer with a silent audio track and a `control` data channel. It posts its offer to your endpoint, streams about a second of audio over RTP, sends "stop", and waits for `{"type": "transcript", ...}`:

```bash
uv run --group webrtc pytest -m lab4_4 -k audio_flows
```

```text
1 passed, 213 deselected
```

If it fails with `No audio reached the AudioBuffer: check on('track')`, your track handler didn't start `read_audio`.

### Step 4: Try the browser page (optional)

```bash
uv sync --group webrtc      # once, if `make setup` removed aiortc again
make run
```

Open <http://localhost:8000/webrtc> in Chrome or Edge, press **Start talking**, allow the microphone, ask a question, and press **Stop**. The status line shows the connection state, then the transcript and its details.

Two things to expect:

- **In `recorded` mode, the transcript is `[unrecognized audio]` with `"provider": "fake"`.** Your live voice has no recording, so the fake STT answers. The `durationSeconds` and `totalBytes` still prove the audio arrived. A real transcript needs `FIELDASSIST_LLM_PROVIDER=gemini` and a key, only if your trainer says so.
- **Same machine only.** The page uses no STUN or TURN server, so the browser and the API must run on the same computer. Inside the Dev Container, the UDP media may not reach the container; if the status stays at `Connection: connecting` or turns to `failed`, rely on `make webrtc-check`, which plays both sides headless. (The course team has run the headless tests; the browser page with a real microphone is for you to try.)

## Check your work

```bash
make webrtc-check
```

```text
====================== 6 passed, 208 deselected in 21.49s ======================
================================= Lab progress =================================
  ✔ Lab 4.4   6/6 passing
```

About 20–30 seconds, most of it ICE and real audio timing. The first run also downloads the packages.

## Stretch goals (if you finish early)

- In `finish`, the buffer goes through `wav_file` and STT. Make it call Lab 4.2's `question_from` and the cached `/diagnose`, and send the answer's summary back on the data channel.
- Print `pc.localDescription.sdp` in `accept_offer` and find the `m=audio` line, the `a=rtpmap:... opus/48000/2` codec line and the `a=candidate:` lines. Which part is signalling, which is ICE?
- Why does `static/webrtc.html` wait for `iceGatheringComplete` before posting the offer? (aiortc doesn't do "trickle ICE": it needs every candidate in the first SDP.)

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `make lab N=4` prints `1 skipped, 208 deselected` and `make: *** [lab] Error 5` (no tests ran) | aiortc isn't installed, so pytest skips the whole file (`Optional Lab 4.4: run make webrtc-check`) | `make webrtc-check` (or `uv sync --group webrtc`) |
| The page says `The server said 503: WebRTC needs the optional packages. Install them with: uv sync --group webrtc` | The API runs without aiortc | `uv sync --group webrtc`, then restart `make run` |
| `NOT DONE YET → TODO(lab4.4): Resample every frame and feed the buffer.` | Step 1 isn't done | Finish `read_audio` |
| `AssertionError: Got ... bytes for 1 s. 16 kHz mono PCM16 is 32 000 bytes per second` | No resampling, or the wrong format, layout or rate | `AudioResampler(format="s16", layout="mono", rate=SAMPLE_RATE_HZ)` |
| `AssertionError: Stop before the buffer passes max_bytes` | The size check is missing or after `buffer.add` | Check `buffer.total_bytes + len(pcm) > max_bytes` first |
| `ModuleNotFoundError: No module named 'aiortc'` when the app starts | The import is at the top of the module | Import aiortc and av inside the functions |
| `AssertionError: No audio reached the AudioBuffer: check on('track')` | The track handler is missing, registered too late, or not started as a task | `@pc.on("track")` before `setRemoteDescription`; `asyncio.ensure_future(read_audio(...))` |
| The browser stays at `Connection: connecting` | UDP can't reach the API (Dev Container, VPN or another machine) | Run the API on the same machine as the browser, or use `make webrtc-check` |
| The transcript is `[unrecognized audio]` | Recorded mode has no recording of your voice | Expected; see Step 4 |
