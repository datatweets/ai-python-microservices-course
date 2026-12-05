# Lab 1.5: Image upload and audio streaming

**Goal:** accept rack photos safely (413/415 checks) and receive a voice question over a WebSocket · **Time:** 40 min · **Files you'll edit:** `app/services/media.py`, `app/api/media.py`

## What you'll build

Two ways for binary data to reach the Field Diagnosis Assistant. A multipart photo upload checks the real file type by its magic bytes and enforces a 5 MB limit. A WebSocket receives raw PCM16 audio frames, acknowledges each one, and reports the total when the client says it's done.

```bash
curl -s -F "file=@../../../data/samples/rack-photo.png" \
  localhost:8000/api/v1/inspections/07debf4e-e9f5-4fe6-9fc9-e513a3f5cd43/images
```

```json
{"imageId":"794e3d0d-7ac9-44eb-a794-4a4b966762fd","inspectionId":"07debf4e-e9f5-4fe6-9fc9-e513a3f5cd43","contentType":"image/png","sizeBytes":32285,"sha256":"aa5ec13098c31552f054dc8eb6faa1abc91b81869053446f222f7410aa8de590","width":640,"height":800}
```

## Before you start

- [ ] You've read [Lesson 1.7](../../lessons/07-files-and-streaming.md).
- [ ] You're in `classes/1-fastapi-pydantic/start`. Search for `TODO(lab1.5)`: there are three markers.
- [ ] The other labs don't need to be finished. This lab's tests don't depend on them.
- [ ] Already given, so read them: `read_limited`, `describe_image` and `AudioBuffer` in `app/services/media.py`, and the Base64 endpoint plus the WebSocket helpers (`send_message`, `close_with_error`, `is_end_message`, `check_audio_limits`) in `app/api/media.py`.

## Steps

### Step 1: Check the magic bytes

In `app/services/media.py`, find `# TODO(lab1.5): Return the image type from the magic bytes.` Return `"image/png"` or `"image/jpeg"` from the first bytes, or `None` for anything else.

<details><summary>Hint</summary>

`bytes` has `.startswith()`, just like `str`. Compare `data` with `PNG_MAGIC` and `JPEG_MAGIC`, both defined at the top of the file. An empty `b""` must give `None` too, and `startswith` already handles that.
</details>

Check:

```bash
uv run pytest -k sniff
```

```text
2 passed, 68 deselected
```

### Step 2: The multipart upload endpoint

In `app/api/media.py`, find `# TODO(lab1.5): Read, check and describe the uploaded image.` Follow its three numbered comments. The given helpers do the heavy lifting. `read_limited` never asks the upload for more than one byte past the limit, and raises the 413. `describe_image` runs Pillow on a worker thread.

<details><summary>Hint</summary>

`data = await read_limited(file, settings.max_image_bytes)`, then `content_type = sniff_image_type(data)`. If it's `None`, raise `UnsupportedMediaTypeError("...")`, which becomes a 415. Don't use `file.content_type`: the client can claim anything. Finish with `return await describe_image(inspection_id, data, content_type)`.
</details>

Check: `uv run pytest -k upload` → `6 passed, 64 deselected`. Two of these tests catch shortcuts: one sends a PNG labeled `application/octet-stream` and a JPEG labeled `image/png`, and one counts every byte your endpoint reads from a 200 KB upload with a 10,000-byte limit.

With `make run` going, try the fake PNG. It's a text file with a `.png` name:

```bash
curl -s -F "file=@../../../data/samples/not-really-a-png.png;type=image/png" \
  localhost:8000/api/v1/inspections/07debf4e-e9f5-4fe6-9fc9-e513a3f5cd43/images
```

```json
{"type":"https://fielddx.example/problems/unsupported-media-type","title":"This file type is not supported","status":415,"detail":"Only PNG and JPEG images are accepted.","instance":"/api/v1/inspections/07debf4e-e9f5-4fe6-9fc9-e513a3f5cd43/images","correlationId":"1fee1e42-7089-4a4a-b63f-e885567e8e1f"}
```

Now try an upload over the 5,000,000-byte limit. This one-liner makes a 5,000,009-byte "PNG": the PNG magic bytes, then zeros.

```bash
uv run python -c "open('big.png','wb').write(b'\x89PNG\r\n\x1a\n'+bytes(5_000_001))"
curl -s -F "file=@big.png" \
  localhost:8000/api/v1/inspections/07debf4e-e9f5-4fe6-9fc9-e513a3f5cd43/images
```

```json
{"type":"https://fielddx.example/problems/payload-too-large","title":"The upload is too large","status":413,"detail":"Images may be at most 5000000 bytes.","instance":"/api/v1/inspections/07debf4e-e9f5-4fe6-9fc9-e513a3f5cd43/images","correlationId":"fe3f7388-3890-4417-bd35-938ff5ad4abd"}
```

Delete it afterward with `rm big.png`. The `correlationId` is a fresh UUID unless you send `X-Correlation-ID` (after Lab 1.4).

### Step 3: The audio WebSocket loop

In `app/api/media.py`, find `# TODO(lab1.5): Accept the socket, then run the audio protocol loop.` The protocol is in [Lesson 1.7](../../lessons/07-files-and-streaming.md#websockets-for-audio). In short:

- binary frame → check limits, add it to the buffer, reply with an ack (`seq` starts at 1),
- text `{"type":"end"}` → reply `complete`, close with 1000,
- a frame or clip that's too big → `too_large` error, close with 1009,
- any other text → `bad_message` error, close with 1003,
- the client disconnects → just return.

<details><summary>Hint</summary>

`await websocket.accept()` first, and create one `AudioBuffer()`. Then loop with `while True:` and `message = await websocket.receive()`. `message["type"] == "websocket.disconnect"` means the client left. `message.get("bytes")` is the frame for binary messages and `None` for text. `buffer.add(chunk)` returns the new total, and `buffer.chunk_count` is the `seq`. Return after every close.
</details>

<details><summary>Show the answer</summary>

```python
    await websocket.accept()
    buffer = AudioBuffer()
    while True:
        message = await websocket.receive()
        if message["type"] == "websocket.disconnect":
            return  # the client hung up; nothing to clean up
        chunk = message.get("bytes")
        if chunk is not None:
            error = check_audio_limits(chunk, buffer, settings)
            if error is not None:
                await close_with_error(websocket, error, CLOSE_TOO_BIG)
                return
            total = buffer.add(chunk)
            await send_message(websocket, AudioAck(seq=buffer.chunk_count, bytes_received=total))
        elif is_end_message(message.get("text")):
            await send_message(websocket, buffer.complete_message())
            await websocket.close(code=CLOSE_NORMAL)
            return
        else:
            error = AudioError(code="bad_message", detail='Send binary audio or {"type":"end"}.')
            await close_with_error(websocket, error, CLOSE_UNSUPPORTED_DATA)
            return
```
</details>

Check: `uv run pytest -k audio` → `4 passed, 66 deselected`

## Check your work

```bash
make lab N=5
```

```text
====================== 12 passed, 58 deselected in 0.12s =======================
================================= Lab progress =================================
  ✔ Lab 1.5   12/12 passing
```

With `make run` going, stream the voice question:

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

`durationSeconds` is `totalBytes / 32000`. Then break the frame limit on purpose:

```bash
uv run python -m scripts.send_audio ../../../data/samples/voice-question.pcm --chunk-bytes 40000
```

```text
Sending 291658 bytes (9.11 s) to ws://localhost:8000/ws/v1/inspections/c643b0fc-70ff-4aa9-aed8-8957e7a4e3d4/audio
  <- {"type":"error","code":"too_large","detail":"Frames may be at most 32000 bytes."}
Server closed the socket: code=1009
```

Finally, run everything: `make check`. All five labs should show ✔.

## Stretch goals (if you finish early)

**1. Multipart vs Base64.** Upload `rack-photo.png` to the `images:base64` endpoint from `/docs`, and compare it with the multipart upload. The photo is 32,285 bytes; as Base64 text it's 43,048 bytes (Lesson 1.7).

**2. Async helps when you wait, not when you compute.** `scripts/upload_burst.py` fires many uploads at your running API and prints requests per second plus p50 and p95 latency. Keep `make run` going and run two experiments.

*(a) Fast localhost.* Here the server only computes, and almost nothing waits.

```bash
uv run python -m scripts.upload_burst --concurrency 1 --total 100
uv run python -m scripts.upload_burst --concurrency 20 --total 100
```

*(b) A slow uplink,* like technicians on weak cellular links. Now the server mostly waits for bytes to arrive.

```bash
uv run python -m scripts.upload_burst --slow-uplink-ms 20 --concurrency 1 --total 40
uv run python -m scripts.upload_burst --slow-uplink-ms 20 --concurrency 20 --total 200
```

You'll see something like this; machines vary.

| Run | Concurrency | Requests/s | p50 latency |
| --- | --- | --- | --- |
| (a) fast localhost | 1 | about 600–700 | about 1.3 ms |
| (a) fast localhost | 20 | about 400–520 (no gain) | about 27–45 ms |
| (b) slow uplink, 20 ms per 4 KB | 1 | about 5.7 | about 175 ms |
| (b) slow uplink, 20 ms per 4 KB | 20 | about 110 (about 19×) | about 175 ms |

Explain the two results to your neighbor. In (a), each upload is about a millisecond of CPU work and nothing waits, so 20 at once just queue for the same CPU. In (b), each upload is mostly waiting, so one event loop overlaps 20 waits, and latency stays the same. That's also why `describe_image` decodes on a worker thread: it keeps CPU work from stalling all those waits.

**3. Audio without acks.** Read `scripts/send_audio.py`. What would happen to server memory if a client sent frames without waiting for each ack, and there were no clip limit?

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `NOT DONE YET → TODO(lab1.5): Return the image type from the magic bytes.` in the upload tests | The upload endpoint calls `sniff_image_type`, which isn't written yet | Finish Step 1 first |
| `Failed: The receipt got contentType='application/octet-stream' from the client's header. Use sniff_image_type(data), not file.content_type. (1 error)` | You used `file.content_type` for the receipt | Use the type that `sniff_image_type(data)` returned |
| `AssertionError: The endpoint read 200004 bytes for a 10000-byte limit. Read with read_limited(file, settings.max_image_bytes), not file.read(), so a huge upload never sits in memory` (and `test_upload_too_large_returns_413` fails with `Use read_limited(...)`) | `await file.read()` read the whole upload into memory before any size check | `data = await read_limited(file, settings.max_image_bytes)` |
| `AssertionError: Bad ack: {'type': 'ack', 'seq': 0, 'bytesReceived': 8000}` | `seq` starts at 0 | Use `buffer.chunk_count` after `buffer.add(...)`; it starts at 1 |
| `AssertionError: Close with 1009 (message too big)` with `assert 1000 == 1009` | The wrong close code on the error path | `close_with_error(websocket, error, CLOSE_TOO_BIG)` |
| `RuntimeError: Expected ASGI message "websocket.accept", "websocket.close" or "websocket.http.response.start", but got 'websocket.send'` | You sent a message before accepting | `await websocket.accept()` first |
| The test or `send_audio.py` hangs | The loop never replies, or waits again after closing | Reply to every frame, and `return` after every `close` |
