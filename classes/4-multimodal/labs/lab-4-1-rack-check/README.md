# Lab 4.1: `POST /api/v1/inspections/{id}/rack-check`

**Goal:** prepare a rack photo for a vision model, ask for a structured verdict, and serve it as an endpoint · **Time:** 40 min · **Files you'll edit:** `app/services/vision.py`, `app/api/vision.py`

## What you'll build

An endpoint that takes a rack photo (multipart, like Class 1's upload), shrinks it and strips its EXIF, asks the vision model to check the wiring, and returns a checked `RackCheck`. In the default `recorded` mode, the six shipped photos get real Gemini answers, replayed for free:

```bash
curl -s -F file=@../../../data/images/rack-04-px50-fan-unplugged.png \
  localhost:8000/api/v1/inspections/3fa85f64-5717-4562-b3fc-2c963f66afa6/rack-check
```

```json
{"verdict": "miswired",
 "findings": [{"component": "J7 FAN", "severity": "high",
               "issue": "The fan tray lead plug is lying outside the J7 FAN socket, leaving the socket pins exposed."}],
 "confidence": 0.99, "model": "gemini-3.5-flash-lite", "provider": "recorded", "warnings": []}
```

## Before you start

- [ ] You've read [Lesson 4.1](../../lessons/01-images-for-vision-models.md) and [Lesson 4.2](../../lessons/02-structured-rack-checks.md).
- [ ] You're in `classes/4-multimodal/start`, and `make setup` has run. Search for `TODO(lab4.1)`: there are four markers in two files.
- [ ] Already given, so read them: `RackFinding`, `RackCheckAnswer` and `RackCheck` in `app/models/multimodal.py`; `RACK_CHECK_PROMPT` and `PreparedImage` in `app/services/vision.py`; `VisionModel`, `ModelReply` and `build_vision_model` in `app/services/multimodal.py`.
- [ ] No database, no Redis and no API key needed for this lab.

Run `make lab N=1` now: `✘ Lab 4.1   0/14 passing   (14 to go)`. The "Not done yet" list shows only **two** of your four TODOs. That's normal: the reporter names only the first unfinished TODO each test runs into. The inline-part and `check_rack` tests prepare a photo first, so they all stop at `prepare_image`, and the endpoint tests stop at the endpoint. The other two TODOs appear once Step 1 is done.

## Steps

### Step 1: Prepare the photo

In `app/services/vision.py`, find `# TODO(lab4.1): Prepare the photo for the vision model with Pillow.` The comment lists five steps. In words:

1. Open the bytes with `Image.open(io.BytesIO(data))`. A file Pillow can't read raises `UnidentifiedImageError` or `OSError`: turn both into `UnsupportedMediaTypeError`, so the client gets a 415.
2. `ImageOps.exif_transpose(image)`: turn it upright while the EXIF orientation is still there.
3. `.convert("RGB")` (JPEG has no transparency), remember the original size, then `image.thumbnail((max_side, max_side))`.
4. Save into a **new** `io.BytesIO()` as `"JPEG"` with `quality=JPEG_QUALITY`. Don't pass `exif=`: the new file has none.
5. Return a `PreparedImage`. `sha256` is of the **original** `data`.

<details><summary>Hint</summary>

`with Image.open(io.BytesIO(data)) as opened:` closes the file for you, like `using` in C#. Put only the open and the transpose inside `try`, so a bug in your own code later isn't reported as "not an image". `image.thumbnail(...)` changes `image` and returns `None`: don't assign its result. `buffer.getvalue()` gives the bytes back.
</details>

<details><summary>Show the answer</summary>

```python
    try:
        with Image.open(io.BytesIO(data)) as opened:
            image = ImageOps.exif_transpose(opened).convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise UnsupportedMediaTypeError("The file starts like an image but can't be read.") from exc
    original_width, original_height = image.size
    image.thumbnail((max_side, max_side))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=JPEG_QUALITY)
    return PreparedImage(
        data=buffer.getvalue(),
        mime_type="image/jpeg",
        width=image.width,
        height=image.height,
        original_width=original_width,
        original_height=original_height,
        original_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )
```
</details>

Check:

```bash
uv run pytest -m lab4_1 -k prepare_image
```

```text
6 passed, 1 skipped, 202 deselected
```

The `1 skipped` is the optional WebRTC lab's test file: it's skipped until you install its packages (Lab 4.4). After `make webrtc-check`, that word disappears and the deselected count grows by 6. The Lab progress table under it says `✔ Lab 4.1   6/6 passing   (selected tests only)`: `-k` picked 6 of the lab's 14 tests, so the lab isn't done until `make lab N=1` shows 14/14.

Now run the "See it" code of [Lesson 4.1](../../lessons/01-images-for-vision-models.md#see-it) after Step 2: a 4000 × 3000 phone photo becomes 768 × 1024 with no EXIF.

### Step 2: The inline part, as bytes or Base64

Find `# TODO(lab4.1): Build the inline part, with raw bytes or a Base64 string.` Return `{"inline_data": {"mime_type": ..., "data": ...}}` with the image's MIME type, where `data` is:

- the JPEG bytes as they are in mode `"bytes"` (the SDK encodes them for you);
- a Base64 **string** in mode `"base64"`: what you'd put in a JSON body yourself;
- anything else: `raise ValueError(...)`.

<details><summary>Hint</summary>

`base64.b64encode(...)` returns `bytes` (`b"/9j/..."`). `.decode("ascii")` turns them into a `str`. The test checks `isinstance(data, str)`.
</details>

<details><summary>Show the answer</summary>

```python
    if mode == "bytes":
        data: bytes | str = img.data
    elif mode == "base64":
        data = base64.b64encode(img.data).decode("ascii")
    else:
        raise ValueError(f"mode must be 'bytes' or 'base64', not {mode!r}")
    return {"inline_data": {"mime_type": img.mime_type, "data": data}}
```
</details>

**Predict, then run.** Every JPEG starts with the bytes `FF D8 FF`. What are the first four characters of `to_inline_part(img, "base64")["inline_data"]["data"]`, and about how much longer is it than `img.data`? Guess, then try it in `uv run python` with `img = prepare_image(make_photo(400, 300), 1024)` (`from tests.fakes import make_photo`).

<details><summary>Answer</summary>

`/9j/`, and about 1.33 times as long. Base64 turns every 3 bytes into 4 characters, so `FF D8 FF` always becomes `/9j/`: you can spot a Base64 JPEG in a log by its first four characters.
</details>

Check:

```bash
uv run pytest -m lab4_1 -k inline_part
```

```text
2 passed, 1 skipped, 206 deselected
```

### Step 3: Ask the model and be honest

Find `# TODO(lab4.1): Ask the model, parse its JSON, and be honest when it is unsure.` This is the heart of the lab (Lesson 4.2):

1. Call `llm.generate` once: the image part first (`to_inline_part`), then `RACK_CHECK_PROMPT`, with `schema=RackCheckAnswer` and `image_sha256=img.sha256` (recordings are keyed by it).
2. Parse `reply.text` with `RackCheckAnswer.model_validate_json`. On `ValidationError`: verdict `"cannot_tell"`, no findings, confidence 0, and a `model-output-invalid` warning.
3. Confidence below `min_confidence` (and the verdict isn't already `cannot_tell`): `"cannot_tell"` + a `low-confidence: ...` warning. `"miswired"` with no findings: `"cannot_tell"` + a `no-findings: ...` warning.
4. Return a `RackCheck` with the model's confidence, `model=reply.model`, `provider=reply.provider`, and `warnings` = the reply's warnings plus yours.

<details><summary>Hint</summary>

Start with `warnings = list(reply.warnings)`: a copy, so you don't change the reply's list. Keep `verdict = answer.verdict` in a variable and change only that. An `if ... elif ...` covers the two downgrade rules. The tests look for warnings that **start with** `low-confidence`, `no-findings` and `model-output-invalid`; the rest of each text is up to you.
</details>

<details><summary>Show the answer</summary>

```python
    reply = llm.generate(
        [to_inline_part(img), RACK_CHECK_PROMPT], schema=RackCheckAnswer, image_sha256=img.sha256
    )
    warnings = list(reply.warnings)
    try:
        answer = RackCheckAnswer.model_validate_json(reply.text)
    except ValidationError:
        warnings.append("model-output-invalid: the reply did not match RackCheckAnswer")
        answer = RackCheckAnswer(verdict="cannot_tell", findings=[], confidence=0.0)
    verdict = answer.verdict
    if verdict != "cannot_tell" and answer.confidence < min_confidence:
        warnings.append(f"low-confidence: the model said {verdict} at {answer.confidence:.2f}")
        verdict = "cannot_tell"
    elif verdict == "miswired" and not answer.findings:
        warnings.append("no-findings: the model said miswired but named no fault")
        verdict = "cannot_tell"
    return RackCheck(
        verdict=verdict,
        findings=answer.findings,
        confidence=answer.confidence,
        model=reply.model,
        provider=reply.provider,
        warnings=warnings,
    )
```
</details>

Check:

```bash
uv run pytest -m lab4_1 -k test_check_rack
```

```text
4 passed, 1 skipped, 204 deselected
```

Then run the "See it" code of [Lesson 4.2](../../lessons/02-structured-rack-checks.md#see-it): three doubtful replies, three `cannot_tell`s.

### Step 4: The endpoint

In `app/api/vision.py`, find `# TODO(lab4.1): Read the upload, prepare it, check it, return the RackCheck.` The endpoint is an `async def`, like Class 1's upload:

1. Lab 1.5's checks: read at most `settings.max_image_bytes` with `read_limited` (413 if too big), and raise `UnsupportedMediaTypeError("Only PNG and JPEG images are accepted.")` if `sniff_image_type` finds no image (415).
2. `prepare_image` (with `settings.image_max_side`) in a worker thread: Pillow is blocking CPU work.
3. `check_rack` (with `min_confidence=settings.vision_min_confidence`) in a worker thread too: the live model is a blocking HTTP call.
4. Log one `rack-check` line and return the result.

<details><summary>Hint</summary>

`asyncio.to_thread(func, *args, **kwargs)` runs `func(*args, **kwargs)` in a worker thread and gives you an awaitable, like `await Task.Run(() => func(args))`. Pass the function and its arguments separately: `to_thread(prepare_image, data, ...)`, not `to_thread(prepare_image(data))`. For the log line, `logger.info("rack-check", extra={"fields": {...}})` as in Class 3; useful fields are the verdict, the provider, `img.original_bytes`, `len(img.data)` and `f"{img.width}x{img.height}"`.
</details>

<details><summary>Show the answer</summary>

```python
    data = await read_limited(file, settings.max_image_bytes)
    if sniff_image_type(data) is None:
        raise UnsupportedMediaTypeError("Only PNG and JPEG images are accepted.")
    img = await asyncio.to_thread(prepare_image, data, settings.image_max_side)
    result = await asyncio.to_thread(
        check_rack, img, llm, min_confidence=settings.vision_min_confidence
    )
    logger.info(
        "rack-check",
        extra={
            "fields": {
                "inspectionId": str(inspection_id),
                "verdict": result.verdict,
                "confidence": result.confidence,
                "provider": result.provider,
                "originalBytes": img.original_bytes,
                "sentBytes": len(img.data),
                "sentSize": f"{img.width}x{img.height}",
            }
        },
    )
    return result
```
</details>

Check (these tests run in `fake` mode, so the verdicts come from `labels.json`):

```bash
uv run pytest -m lab4_1 -k endpoint
```

```text
2 passed, 1 skipped, 206 deselected
```

### Step 5: Score the model on the six photos

No new code. Start the API, then run the demo in a second terminal:

```bash
make run
make demo-vision
```

```text
✔ rack-01-rx200-ok.png               ok           (expected ok         ) confidence 1.00  recorded  23 ms
✔ rack-02-px50-ok.png                ok           (expected ok         ) confidence 1.00  recorded  9 ms
✘ rack-03-rx200-txrx-swapped.png     ok           (expected miswired   ) confidence 1.00  recorded  9 ms
✔ rack-04-px50-fan-unplugged.png     miswired     (expected miswired   ) confidence 0.99  recorded  9 ms
     - [high] J7 FAN: The fan tray lead plug is lying outside the J7 FAN socket, leaving the socket pins exposed.
✔ rack-05-rx200-no-ground.png        miswired     (expected miswired   ) confidence 0.95  recorded  11 ms
     - [high] TX/RX jumpers: The TX jumper from the duplexer TX IN connects to TX OUT, but ... Wait, looking closer, ...
     - [high] GND stud: The chassis GND stud on the Northwind RX-2 has no ground strap connected to the GND bar.
✔ rack-06-px50-blurry.png            cannot_tell  (expected cannot_tell) confidence 0.95  recorded  11 ms

5/6 verdicts match labels.json
```

(rack-05's first finding is shortened here.) **The ✘ is the point of this step.** rack-03's jumpers are crossed, and Gemini said "ok" at confidence 1.00. Your code did everything right: the threshold catches *unsure* answers, not *sure, wrong* ones. Discuss with your neighbor: what would you show the technician, and what must never happen automatically because of this verdict? (Lesson 4.2 has three habits.)

Then look at your log line in the `make run` terminal:

```text
"msg": "rack-check", ..., "verdict": "miswired", "confidence": 0.99, "provider": "recorded",
"originalBytes": 26303, "sentBytes": 64920, "sentSize": "1024x768"
```

Our shipped PNGs are small drawings, so the JPEG we send is bigger than the original. Real phone photos are the opposite, and either way the token bill follows the pixels (1024 × 768), not the bytes.

## Check your work

```bash
make lab N=1
```

```text
================ 14 passed, 1 skipped, 194 deselected in 0.22s =================
================================= Lab progress =================================
  ✔ Lab 4.1   14/14 passing
```

Also try, with `make run` going:

- Send a text file as a "photo": `curl -s -F 'file=@README.md;type=image/png' localhost:8000/api/v1/inspections/3fa85f64-5717-4562-b3fc-2c963f66afa6/rack-check` gives a 415 ProblemDetails with `"detail":"Only PNG and JPEG images are accepted."`.
- Use `not-a-uuid` as the inspection id: a 422 with `"field":"inspectionId"`.
- Restart with `FIELDASSIST_LLM_PROVIDER=fake make run` and run `make demo-vision` again: now it's 6/6, because the fake answers from the labels. That's why tests use the fake: they check your code, not the model.
- Open <http://localhost:8000/docs> and try `POST /api/v1/inspections/{inspection_id}/rack-check` with a file.

## Stretch goals (if you finish early)

- Make a photo of your own with `tests.fakes.make_photo(4000, 3000, gps=True)`, save it to a file and send it with curl. In `recorded` mode you get `cannot_tell` at confidence 0.0 from `"provider": "fake"`. Which warning tells you why?
- `to_inline_part(img, "base64")` makes a string 33% longer. Compute both sizes for `rack-06-px50-blurry.png`.
- In `app/services/multimodal.py`, read `GeminiVisionModel.generate`. Find the four cost controls (token cap, thinking level, media resolution, timeout).

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `500` for every upload; the log ends with `NotImplementedError: TODO(lab4.1): Read the upload, prepare it, check it, return the RackCheck.` | The endpoint body is still the TODO | Finish Step 4 |
| `AssertionError: Got 1024x1024. Use image.thumbnail((max_side, max_side))` and `thumbnail() only shrinks; don't use resize()` | `resize` stretches and enlarges | `image.thumbnail((max_side, max_side))` |
| `AttributeError: 'NoneType' object has no attribute 'save'` | `image = image.thumbnail(...)`: `thumbnail` returns `None` | Call `image.thumbnail(...)` on its own line |
| `AssertionError: Call ImageOps.exif_transpose(image) first` | The photo was re-encoded sideways | Transpose before you save |
| `OSError: cannot write mode RGBA as JPEG` | A PNG with transparency | `.convert("RGB")` before saving |
| `AssertionError: sha256 must be of the ORIGINAL upload`, or the endpoint test says `got cannot_tell. The fake answers from labels.json by the ORIGINAL file's sha256` | You hashed the re-encoded JPEG | `hashlib.sha256(data).hexdigest()` of the upload |
| `AssertionError: base64 mode: base64.b64encode(...).decode('ascii')` | The Base64 is still `bytes` | Add `.decode("ascii")` |
| `AttributeError: 'coroutine' object has no attribute 'startswith'` | `read_limited(...)` without `await` | `data = await read_limited(...)` |
| `AssertionError: Catch pydantic's ValidationError and add a 'model-output-invalid' warning` | You caught `json.JSONDecodeError`, or nothing | `except ValidationError:` |
| `"provider": "fake"` with `recording-miss: answered by fake model` for a shipped photo | The sha256 isn't the original's, or `FIELDASSIST_VISION_MODEL` was changed | Hash the upload; keep the default model id |
