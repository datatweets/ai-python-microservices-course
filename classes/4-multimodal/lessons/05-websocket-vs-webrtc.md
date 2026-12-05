# Lesson 4.5: Streaming: WebSocket vs WebRTC

> **In this lesson** you'll learn what WebRTC adds to a WebSocket (signalling, ICE, media over UDP), when field audio needs it, and where Gemini Live fits.
> **Time:** 10 min read + 5 min try-it · **You need:** Lesson 4.3 and Lab 4.2

## Why this matters

Lab 4.2's voice socket works well for push-to-talk: record, send, wait. But technicians stand at radio sites on weak mobile links. A WebSocket is one TCP connection: when a packet is lost, everything behind it waits until it's resent. For a live conversation, that means stutter and growing delay. Browsers and phones solve this with **WebRTC**, and it's worth knowing what it adds before you choose it.

## The idea

### A WebSocket is a pipe

Lab 4.2's protocol: one TCP connection, our own messages (binary PCM16 frames, acks, `end`, `answer`), every byte delivered in order. Simple, easy to test, works through every proxy. It has no idea it carries audio.

### WebRTC splits the job in two

**WebRTC** is a browser technology for real-time audio, video and data between two peers. Here the peers are the browser and our service. It separates two jobs:

- **Signalling:** agreeing *how* to talk. The browser describes what it can do in an **SDP** offer (Session Description Protocol: plain text listing codecs, encryption keys and network addresses). We reply with an SDP answer. WebRTC doesn't care how the two texts travel. Ours go through a normal HTTP request: `POST /api/v1/webrtc/offer`.
- **Media:** the audio itself, sent over **UDP**, not over the signalling channel. **RTP** (Real-time Transport Protocol) carries small packets of **Opus**-encoded audio (a speech codec, 48 kHz), encrypted.

To find a network path between the peers, **ICE** (Interactive Connectivity Establishment) collects **candidates**: addresses where a peer might be reached (its local address, or its public address as seen by a STUN server, or a TURN relay). It tries pairs until one works. On your laptop, the local address is enough, so our demo uses no STUN or TURN server.

### What UDP buys you

On a lossy link, a late audio packet is useless: you'd rather skip 20 ms than wait. With RTP over UDP:

- a **jitter buffer** smooths out packets that arrive unevenly;
- a lost packet is hidden (the codec fills the gap) instead of resent;
- the browser adds echo cancellation, noise suppression and automatic gain for free.

A **data channel** rides on the same connection for small messages. Our demo uses it for "stop" (browser → us) and the transcript (us → browser).

### Our WebRTC receiver (optional Lab 4.4)

```text
browser mic -> Opus/RTP over UDP -> aiortc track.recv() -> AudioFrame (48 kHz, stereo)
            -> AudioResampler(s16, mono, 16 kHz) -> PCM16 -> AudioBuffer (Class 1)
browser sends "stop" on the data channel -> STT -> {"type": "transcript", ...} back
```

**aiortc** is a WebRTC implementation in pure Python, on asyncio. It decodes Opus for us and hands us `AudioFrame`s. **Resampling** converts 48 kHz stereo into our 16 kHz mono PCM16, so the rest of the pipeline (`AudioBuffer`, STT) doesn't change. aiortc is optional (`uv sync --group webrtc`): the app starts without it, and `POST /api/v1/webrtc/offer` then answers 503 with "Install them with: uv sync --group webrtc".

### Which one when

| | WebSocket (Lab 4.2) | WebRTC (Lab 4.4) |
| --- | --- | --- |
| Transport | TCP: ordered, every byte resent | UDP: late packets dropped |
| Best for | push-to-talk, files, any client | live, two-way talk on poor links |
| Setup | one URL | signalling + ICE (+ STUN/TURN in real networks) |
| Through corporate proxies | usually fine | often needs a TURN relay |
| Testing | `TestClient`, plain bytes | needs aiortc, codecs, timing |

For our technicians, push-to-talk over a WebSocket is the sensible default. WebRTC is worth it when you need a real conversation.

### Gemini Live

**Gemini Live** (`gemini-3.8-live`, the setting `live_model`) goes one step further: a two-way stream **with the model itself**. Audio goes in continuously and spoken answers come back while you talk, with no separate STT, `/diagnose` and TTS steps. It runs over a WebSocket to Google. Two cost rules: turn on context-window compression (the session's history otherwise grows with every second), and keep sessions short. It skips our RAG chain, so it has no citations or guardrails of its own. Your trainer shows it in a short demo; there's no Gemini Live code in your starter.

> **Coming from C#:** The voice WebSocket is like an ASP.NET Core WebSocket endpoint (or a SignalR hub). WebRTC on the server side is like SIPSorcery in .NET; aiortc plays the same role in Python. The SDP offer endpoint is an ordinary minimal-API `POST`.
> **Where it breaks:** There's no hub that routes messages. After signalling, the browser and our service talk directly over UDP, and the HTTP request is long over.

## See it

The trainer demos the browser page. On your machine, the optional lab's tests play both sides headless: a fake browser track at 48 kHz stereo, a real aiortc peer connection and the data channel. With the solution in place:

```bash
make webrtc-check      # installs aiortc on first use
```

```text
====================== 6 passed, 208 deselected in 21.49s ======================
================================= Lab progress =================================
  ✔ Lab 4.4   6/6 passing
```

About 20–30 seconds, most of it ICE and a real 1 s audio stream. In your starter, before Lab 4.4, it shows `✘ Lab 4.4   1/6 passing   (5 to go)`.

## Try it

1. Open `static/webrtc.html` and find the three steps of signalling: `createOffer`, the `fetch("/api/v1/webrtc/offer", ...)`, and `setRemoteDescription`. Why does it wait for `iceGatheringComplete` before posting the offer?
2. In `app/webrtc/receiver.py`, read `finish`. Which given pieces from Lab 4.2 and Class 1 does it reuse?
3. A 20 ms browser frame has 960 samples at 48 kHz, stereo. How many bytes of 16 kHz mono PCM16 does it become? (Answer: 320 samples × 2 bytes = 640 bytes.)

## Watch out

- **Media through the signalling channel.** The `POST` carries only the SDP text. If you find yourself sending audio over HTTP, you've rebuilt a WebSocket.
- **Forgetting to resample.** 48 kHz stereo bytes in a buffer that assumes 16 kHz mono sound three times too slow and garbled to STT, and the duration is wrong.
- **Expecting a transcript in `recorded` mode.** Your live voice has no recording, so the fake answers `[unrecognized audio]`. That's a recording miss, not a bug.
- **Assuming it works on any network.** Without STUN/TURN, our demo only connects on the same machine. Real deployments need them.

## Recap

- A WebSocket is one ordered TCP pipe: ideal for push-to-talk.
- WebRTC = signalling (SDP offer/answer, here over HTTP) + ICE + media over UDP (RTP, Opus).
- UDP with jitter buffers beats TCP for live audio on lossy links.
- aiortc receives the audio; we resample to 16 kHz mono PCM16 and reuse `AudioBuffer`.
- Gemini Live streams with the model directly: low latency, but no RAG, citations or guardrails.

**Next:** [Optional Lab 4.4: WebRTC receiver](../labs/lab-4-4-webrtc-optional/README.md), or catch up on Labs 4.1–4.3
