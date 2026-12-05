# Lesson 1.7: Files and streams: uploads, size limits and WebSockets

> **In this lesson** you'll accept rack photos safely, compare multipart with Base64, and stream a voice question over a WebSocket with acknowledgments.
> **Time:** 15 min read + 5 min try-it · **You need:** Lessons 1.4 and 1.5

## Why this matters

Technicians send rack photos from their phones, and in Class 4 they ask questions out loud. Binary data brings new risks. A file named `photo.png` can be anything, a huge upload can fill memory, and a slow phone connection keeps a request open for seconds. Today you put limits and checks around all three.

## The idea

### Two ways to upload a photo

| | Multipart (`multipart/form-data`) | Base64 in JSON |
| --- | --- | --- |
| What it is | the file travels as raw bytes in its own part of the body | the bytes are written as text inside a JSON field |
| Size on the wire | the file's size | about 33% bigger |
| Memory | can be read in chunks | the whole string must be in memory to decode |
| Our endpoint | `POST /api/v1/inspections/{id}/images`, field `file` (Lab 1.5) | `POST /api/v1/inspections/{id}/images:base64` (given) |
| ASP.NET Core | `IFormFile` | a `string` property plus `Convert.FromBase64String` |

**Multipart** is the normal way to upload files, and it's our main path. **Base64** writes binary as plain text using 64 safe characters. It's handy when a client can only send JSON.

### Don't trust the label: check the magic bytes

The file name and the declared `Content-Type` are claims the client makes. The **magic bytes**, the first few bytes of the file, are evidence. Every PNG starts with `\x89PNG\r\n\x1a\n`, and every JPEG starts with `\xff\xd8\xff`. We accept only those two types: anything else gets **415** Unsupported Media Type.

### Size limits

`read_limited(upload, max_bytes)` reads the upload in chunks of up to 64 KB. It never asks for more than one byte past the limit, so a huge file never sits in memory. As soon as it passes `max_image_bytes` (5,000,000), it raises **413** Payload Too Large. Then Pillow reads the width and height. Image decoding is CPU work, so `describe_image` runs it with `asyncio.to_thread` and keeps the event loop free.

### WebSockets for audio

A **WebSocket** is a long-lived, two-way connection, opened with an HTTP upgrade. Our audio protocol on `WS /ws/v1/inspections/{id}/audio`:

1. The client sends **binary** frames of raw PCM16 audio (16 kHz, mono), each at most 32,000 bytes (1 second).
2. After each frame, the server replies `{"type":"ack","seq":n,"bytesReceived":total}`. `seq` starts at 1.
3. The client sends the text `{"type":"end"}`. The server replies `{"type":"complete","totalBytes":…,"durationSeconds":…,"sha256":"…"}` and closes with code **1000** (normal).
4. A frame over 32,000 bytes, or a clip over 960,000 bytes (30 s), gets `{"type":"error","code":"too_large",…}` and close code **1009** (message too big).
5. Any other text gets `{"type":"error","code":"bad_message",…}` and close code **1003** (unsupported data).

**PCM16** is raw audio where each sample is a 16-bit number. At 16,000 samples per second that's 32,000 bytes per second, so `durationSeconds = totalBytes / 32000`.

Waiting for each ack before sending the next frame is simple **backpressure**: a slow server automatically slows the sender down, so audio never piles up in memory.

> **Coming from C#:** A FastAPI WebSocket endpoint is like `HttpContext.WebSockets.AcceptWebSocketAsync()` and a receive loop. SignalR sits a level higher; here you handle raw frames yourself.
> **Where it breaks:** `await websocket.receive()` returns a plain dict. It has a `"bytes"` key for binary frames, a `"text"` key for text frames, and `"type": "websocket.disconnect"` when the client leaves. You check which one you got.

### SSE, WebSocket or WebRTC?

| | SSE (server-sent events) | WebSocket | WebRTC |
| --- | --- | --- | --- |
| Direction | server → client only | both ways | both ways, peer to peer |
| Carries | text events | text and binary frames | live audio and video |
| Good for | streaming an LLM answer (Class 3) | uploading audio chunks with acks (today) | live voice calls (Class 4 demo) |
| Complexity | low: a normal HTTP response | medium | high: signaling, NAT traversal |

## See it

Magic bytes of the two sample "PNG" files (run from `start/`):

```python
from pathlib import Path

samples = Path("../../../data/samples")
for name in ["rack-photo.png", "not-really-a-png.png"]:
    head = (samples / name).read_bytes()[:8]
    print(f"{name:<22} {head!r}")
```

```text
rack-photo.png         b'\x89PNG\r\n\x1a\n'
not-really-a-png.png   b'This is '
```

Base64's size cost:

```python
import base64
from pathlib import Path

photo = Path("../../../data/samples/rack-photo.png").read_bytes()
text = base64.b64encode(photo)
print(len(photo), "bytes as binary")
print(len(text), "bytes as Base64", f"({len(text) / len(photo):.2f}x)")
print(text[:24])
```

```text
32285 bytes as binary
43048 bytes as Base64 (1.33x)
b'iVBORw0KGgoAAAANSUhEUgAA'
```

After Lab 1.5, with `make run` going, upload the real photo and the fake one (any UUID works as the inspection ID):

```bash
curl -s -F "file=@../../../data/samples/rack-photo.png" \
  localhost:8000/api/v1/inspections/07debf4e-e9f5-4fe6-9fc9-e513a3f5cd43/images
```

```json
{"imageId":"794e3d0d-7ac9-44eb-a794-4a4b966762fd","inspectionId":"07debf4e-e9f5-4fe6-9fc9-e513a3f5cd43","contentType":"image/png","sizeBytes":32285,"sha256":"aa5ec13098c31552f054dc8eb6faa1abc91b81869053446f222f7410aa8de590","width":640,"height":800}
```

`not-really-a-png.png` with `;type=image/png` gets a 415 with `"detail":"Only PNG and JPEG images are accepted."`.

Stream the voice question:

```bash
uv run python -m scripts.send_audio ../../../data/samples/voice-question.pcm
```

```text
Sending 291658 bytes (9.11 s) to ws://localhost:8000/ws/v1/inspections/5f0458f2-82eb-4483-89ed-1978ee004ae1/audio
  <- {"type":"ack","seq":1,"bytesReceived":16000}
  <- {"type":"ack","seq":2,"bytesReceived":32000}
  ...
  <- {"type":"ack","seq":19,"bytesReceived":291658}
  <- {"type":"complete","totalBytes":291658,"durationSeconds":9.11,"sha256":"934856782d0a87963c9577f606fa9bc5b48cd48a3ee1b05b188aaf8f92033e37"}
```

291,658 bytes ÷ 32,000 bytes per second = 9.11 seconds of audio.

## Try it

1. Run the magic-bytes example. Add `voice-question.wav` to the list. WAV files start with `RIFF`.
2. Send the audio in frames that are too big: `uv run python -m scripts.send_audio ../../../data/samples/voice-question.pcm --chunk-bytes 40000`. Expect `{"type":"error","code":"too_large","detail":"Frames may be at most 32000 bytes."}` and `Server closed the socket: code=1009`.
3. Open `/docs` and compare the request bodies of the two image endpoints.

## Watch out

- **Trusting `file.content_type` or the file name.** The client can claim anything. Check the bytes.
- **`await file.read()` with no limit** reads the whole upload into memory. Use `read_limited`, which stops at the limit.
- **Decoding images on the event loop.** Pillow is CPU work. Use `describe_image`, which runs it with `asyncio.to_thread`.
- **Forgetting `await websocket.accept()`.** The handshake never finishes, so the client just waits; in tests, `websocket_connect` hangs. Accept first, then loop.

## Recap

- Multipart is the main upload path; Base64 costs about a third more bytes and memory.
- Check magic bytes (415), cap the size while reading (413), and decode on a worker thread.
- Our audio WebSocket acks every frame from `seq` 1, completes on `{"type":"end"}`, and closes with 1000, 1009 or 1003.
- SSE streams text one way, WebSockets go both ways, and WebRTC is for live media.
- Async helps when you wait, not when you compute. Lab 1.5's stretch measures it.

**Next:** [Lab 1.5: Image upload and audio streaming](../labs/lab-1-5-media-streaming/README.md)
