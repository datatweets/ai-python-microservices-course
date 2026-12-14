# Lesson 4.3: Audio for developers: PCM16, WAV, buffers, STT and TTS

> **In this lesson** you'll learn what audio bytes really are, why a WAV header matters, how to buffer a WebSocket stream, and how speech-to-text and text-to-speech fit in our pipeline.
> **Time:** 12 min read + 5 min try-it · **You need:** Day 1's audio WebSocket (Lesson 1.7)

## Why this matters

A technician with gloves on wants to ask, not type: "What's the receiver sensitivity?" The phone streams the question, we turn it into text, ask `/diagnose`, and can read the answer back. Each step has a format trap. Get the sample rate wrong and the speech-to-text model hears nonsense. Send a 60-second spoken answer and you pay for it and the technician waits for it.

## The idea

### PCM16, sample rate, channels

Sound is a wave. A microphone measures it many times a second. Each measurement is a **sample**.

- **Sample rate:** samples per second. Ours is 16 kHz (16,000 per second), plenty for speech. Browsers record at 48 kHz.
- **PCM16:** each sample is a 16-bit signed integer (2 bytes, little-endian), with no compression.
- **Channels:** 1 for mono, 2 for stereo. Speech needs mono.

So one second of our audio is 16,000 × 2 bytes = **32,000 bytes**. That's the format Day 1's audio WebSocket accepts, and every step of today's pipeline uses it (`SAMPLE_RATE_HZ` and `BYTES_PER_SAMPLE` in `app/services/media.py`).

### The WAV header

Raw PCM is just numbers. Nothing in the bytes says "16 kHz, mono, 16-bit". A receiver that guesses 8 kHz plays your question in slow motion, at half the pitch. A **WAV file** is the same samples with a 44-byte **header** in front that says the rate, the channels and the sample size. It starts with the letters `RIFF` and `WAVE`.

Speech-to-text APIs want a real audio file (`audio/wav`), so we add the header just before the call. `pcm_to_wav` (Lab 4.2) does it with Python's built-in `wave` module, into an in-memory `io.BytesIO`. The given `wav_info` reads a header back.

### Buffering the stream

Day 1's protocol stays the same: the client sends binary frames of PCM16, at most 1 s each, and gets an ack for each one. Then it sends `{"type":"end"}` and gets `{"type":"complete", "totalBytes", "durationSeconds", "sha256"}`. The given `receive_audio` in `app/api/voice.py` runs this with Day 1's `AudioBuffer` and its size limits.

What's new in Lab 4.2: the socket stays open after `complete`. The server works (STT, `/diagnose`, maybe TTS), sends **one** more message, and closes with code 1000:

```text
{"type": "answer", "transcript": {...}, "answer": {DiagnosisResponse} | null,
 "cache": "miss", "audioBase64": "UklGR..."}      (audioBase64 only with ?tts=true)
```

### Speech-to-text (STT)

**STT** turns speech into text. We use the same Gemini model as for vision: the WAV goes in as an inline part with a short instruction (`STT_PROMPT`: "Transcribe this voice message ... exactly"), and plain text comes back. Our 5–6 second clips cost about 150–220 input tokens each, and the output is capped at `stt_max_output_tokens = 200`.

`transcribe` (Lab 4.2) checks the format first. Anything but 16 kHz mono PCM16 raises `BadAudioError` **before** any paid call. Then it squeezes the spaces, and turns an empty answer into `[unrecognized audio]`, so we never ask `/diagnose` a blank question.

In recorded mode, `data/audio/transcripts.json` holds the real Gemini transcript of each shipped clip, keyed by the **sha256 of the PCM samples** (not of the WAV: the header could differ, the samples don't). It's the same `sha256` the `complete` message reports.

**STT makes mistakes.** The noisy clip `q05-storm-noisy` says "What fixed it at other sites?". Gemini wrote "**What's fixed it at other site?**". The answer was still right, because the other words ("lightning storm", "reference light") found the right work orders. That's why the reply sends the transcript back: the app can show the technician what we heard.

### Text-to-speech (TTS)

**TTS** turns text into speech. Ours is `gemini-3.8-flash-lite-tts` with the voice `Kore`. It needs the API version `v1beta` (the given factory sets it) and returns 24 kHz PCM16, which the given `audio_to_wav` wraps in a header.

Speech is slow and big. The spoken q04 answer is 20.3 s of audio and 983,600 bytes, about 1.3 MB once Base64'd into the JSON reply. So:

- **Say only the summary.** The given `speech_text` speaks `answer.summary`; the steps stay on screen.
- **Keep it short.** `speak` keeps at most `tts_max_words = 40` words (cost rule 5).
- **Cache by text.** The same sentence is synthesized once: `speak` keeps WAVs in `SPEECH_CACHE`, a small in-memory **LRU** cache (it drops the least recently used entry when full), keyed by `speech_key(model, voice, text)`: change the voice and you get a new recording, not the old voice replayed.

In recorded mode, `data/recordings/tts/` holds 7 real spoken answers, keyed by (model, voice, exact text): one for each shipped clip, and one for "nothing heard". Any other sentence gets the fake voice: a short 440 Hz tone.

> **Coming from C#:** `wave.open(buffer, "wb")` with `setnchannels(1)`, `setsampwidth(2)` and `setframerate(16000)` is NAudio's `WaveFileWriter` with `new WaveFormat(16000, 16, 1)`, writing into a `MemoryStream`. `SpeechCache` is a tiny `MemoryCache` with a size limit.
> **Where it breaks:** Python's `wave` module only reads and writes the header. It also counts in **frames**, not samples or bytes: a frame is one sample for every channel, so for our mono PCM16 one frame is one 2-byte sample, and `setframerate(16000)` means 16,000 samples per second. It can't resample or convert formats. Lab 4.4 uses PyAV's `AudioResampler` for that.

## See it

After Lab 4.2, Step 1, run this as `scratch.py` in `start/`:

```python
import wave
from app.services.audio import wav_info
from app.services.voice import pcm_to_wav

with wave.open("../../../data/audio/q04-sensitivity.wav") as reader:
    pcm = reader.readframes(reader.getnframes())    # raw samples, no header
wav = pcm_to_wav(pcm)
print(len(pcm), "bytes of PCM =", len(pcm) / 32_000, "s")
print(len(wav), "bytes of WAV:", wav[:4], wav[8:12])
print(wav_info(wav))
print(wav_info(pcm_to_wav(pcm, rate=8_000)).duration_seconds)
```

```text
150536 bytes of PCM = 4.70425 s
150580 bytes of WAV: b'RIFF' b'WAVE'
WavInfo(sample_rate=16000, channels=1, sample_width=2, frames=75268)
9.41
```

The WAV is exactly 44 bytes longer. With the wrong rate in the header, the same samples "last" 9.41 s: a player, or a speech model, would hear them at half speed.

## Try it

1. Open `data/audio/transcripts.json`. Compare `spoken` (what the voice said) with `recorded.transcript` (what Gemini heard) for all six clips. Which one differs?
2. Open `data/recordings/tts/index.json`. Which clips have a recorded spoken answer, and which will get the fake tone? (Hint: there are seven entries, one of them for "nothing heard".)
3. After Step 3 of Lab 4.2: call `speak("word " * 100, FakeTextToSpeech(), cache={})` twice with the same cache dict, and check `tts.calls`. (Import `FakeTextToSpeech` from `app.services.multimodal`.)

## Watch out

- **Sample width in bits.** `setsampwidth` takes **bytes**: 2, not 16. `setsampwidth(16)` raises `wave.Error: bad sample width`.
- **Hashing the WAV instead of the PCM.** Recordings are keyed by the samples. Hash `wav_pcm(wav)`, as the TODO says.
- **Calling STT before checking the format.** A wrong-format clip costs tokens and returns nonsense. Check with `wav_info` first.
- **Speaking the whole answer.** Six steps read aloud take a minute and cost a lot. Speak the summary, at most 40 words.

## Recap

- 16 kHz mono PCM16 = 32,000 bytes per second, on the way in (microphone and STT). TTS answers come back at 24 kHz.
- Raw PCM has no header; a WAV adds 44 bytes that say rate, channels and sample size.
- Lab 4.2's socket keeps Day 1's protocol, then sends one `answer` message and closes with 1000.
- STT: check the format first, then transcribe; show the transcript, because it can be wrong.
- TTS: summary only, at most 40 words, cached by model, voice and text.

**Next:** [Lab 4.2: The voice pipeline](../labs/lab-4-2-voice-pipeline/README.md)
