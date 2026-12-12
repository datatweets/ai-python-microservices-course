# Lesson 4.1: Images to vision models

> **In this lesson** you'll learn how a photo travels to a vision model (raw bytes or Base64), and why we shrink it, strip its EXIF and cap the tokens first.
> **Time:** 10 min read + 5 min try-it · **You need:** Day 1's upload checks (Lesson 1.7), or just the idea of multipart

## Why this matters

A technician photographs a rack with a phone and asks, "Is this wired right?" The phone's photo is 4000 pixels wide, a few megabytes, and its **EXIF** data holds the site's GPS position. A vision model doesn't need any of that to read port labels. Sending it anyway costs more tokens, takes longer, and gives a third party data it should never see.

## The idea

A **vision model** is a language model that also reads images. **Multimodal** means one request can mix kinds of input: here, a photo and a text prompt. Ours is `gemini-3.5-flash-lite` (the setting `vision_model`), the same cheap model as Day 3.

Lab 4.1 builds three small steps in `app/services/vision.py`:

```text
raw upload -> prepare_image    downscale to <= 1024 px, drop EXIF, re-encode as JPEG
           -> to_inline_part   the image as an inline part: raw bytes or Base64
           -> check_rack       prompt + structured output -> RackCheck   (Lesson 4.2)
```

### Raw bytes or Base64

An image goes to Gemini as an **inline part**: a small dict with the MIME type and the data.

```python
{"inline_data": {"mime_type": "image/jpeg", "data": ...}}
```

What goes in `data` depends on how you talk to the API:

- **Over plain REST,** the request body is JSON, and JSON can't hold raw bytes. You write the image as **Base64** text, which is about 33% bigger.
- **With the Python SDK** (`google-genai`), you pass raw `bytes`, and the SDK does the Base64 for you on the way out.

`to_inline_part(img, mode="bytes" | "base64")` builds both, so you can see the difference. The given `to_sdk_part` in `app/services/multimodal.py` turns a Base64 string back into bytes before the SDK sees it. Inline data is fine for our small images. For files of many megabytes (long videos, for example), Gemini has a separate Files API; we don't need it.

### What an image costs, and why we still shrink it

Gemini 3 bills an image by the **media resolution** you ask for, not by its pixels or its file size. The setting is a token budget per image: about 270 tokens at `LOW`, 540 at `MEDIUM` and 1,100 at `HIGH`. We measured it on `gemini-3.5-flash-lite` with one rack photo saved at three sizes:

| Photo sent | File | Image tokens at `MEDIUM` |
| --- | --- | --- |
| 384 × 288 | 15 KB | about 540 |
| 1024 × 768 | 63 KB | about 540 |
| 4000 × 3000 | 392 KB | about 540 |

So the cost dial is the resolution setting. The given model code asks for `MEDIA_RESOLUTION_MEDIUM`, which keeps our port labels readable: our recorded checks used 755 input tokens each (photo plus prompt). Need finer detail, like small printed labels? `HIGH` doubles the image tokens.

`prepare_image` still shrinks the photo with `image.thumbnail((1024, 1024))`, for three reasons. A 4000-pixel phone photo is a big, slow upload, and inline requests stop at 20 MB. At a fixed budget of about 540 tokens, the extra pixels add no detail the model can use. And we re-encode the photo anyway to drop EXIF (next section), so shrinking it costs nothing extra. `thumbnail` keeps the aspect ratio and never makes a small image bigger.

> **Watch out:** older Gemini models and some other vendors' vision models do bill by pixels (by tiles of the image). There, shrinking also cuts tokens. Check the pricing page of the model you use.

### Why strip EXIF

**EXIF** is metadata a camera writes into a JPEG: the maker, the time, the orientation, and often the GPS position. For us that's a site location and maybe a person's phone. Never send it to a third party. The simplest way to drop it: decode the pixels and save them into a **new** JPEG without passing `exif=`. The new file has no metadata at all.

One trap: a phone often stores a photo sideways and adds an EXIF tag that says "rotate 90° to display". If you drop EXIF first, the photo stays sideways. So call `ImageOps.exif_transpose(image)` **before** you re-encode.

### Keep the original's fingerprint

`PreparedImage.sha256` is the hash of the **original** upload, not of the JPEG we send. The same photo always gets the same id: that's how `labels.json` and the recordings find it. Re-encoded bytes can change with the Pillow version or the quality setting.

### Blocking work and caps

**Pillow** (the `PIL` package) is Python's standard image library. Its work is blocking CPU work, and a live model call is a blocking HTTP call. In an `async def` endpoint, both go through `asyncio.to_thread`, as in Day 1. The live model also has caps: a 30 s timeout, `vision_max_output_tokens = 400`, and no silent retries.

> **Coming from C#:** Pillow is Python's ImageSharp. `image.thumbnail((1024, 1024))` is like ImageSharp's `Resize` with `ResizeMode.Max`, `base64.b64encode` is `Convert.ToBase64String`, and `io.BytesIO` is a `MemoryStream`.
> **Where it breaks:** `thumbnail()` changes the image **in place** and returns `None`. Write `image.thumbnail(...)` on its own line, never `image = image.thumbnail(...)`.

## See it

After Lab 4.1, Steps 1 and 2, save this as `scratch.py` in `start/` and run `uv run python scratch.py`. `make_photo` (from the tests) draws a fake phone photo with EXIF:

```python
import io
from PIL import Image
from app.services.vision import prepare_image, to_inline_part
from tests.fakes import make_photo

raw = make_photo(4000, 3000, orientation=6, gps=True)   # a sideways phone photo with GPS
before = Image.open(io.BytesIO(raw))
print("before:", before.size, len(raw), "bytes, EXIF tags:", sorted(before.getexif()))
img = prepare_image(raw)
after = Image.open(io.BytesIO(img.data))
print("after: ", (img.width, img.height), len(img.data), "bytes, EXIF tags:", sorted(after.getexif()))
b64 = to_inline_part(img, "base64")["inline_data"]["data"]
print("base64:", len(b64), "chars, starts", b64[:12])
```

```text
before: (4000, 3000) 241749 bytes, EXIF tags: [271, 274, 34853]
after:  (768, 1024) 26694 bytes, EXIF tags: []
base64: 35592 chars, starts /9j/4AAQSkZJ
```

Tag 271 is the camera maker, 274 the orientation, 34853 the GPS block. All gone. The photo is now upright (768 wide, 1024 high), and the Base64 text is 33% longer than the JPEG bytes. `/9j/` is how every JPEG starts in Base64.

## Try it

1. Change `orientation=6` to `orientation=None` and run again. What size do you get now, and why?
2. The four shipped photos in `data/images/` are 1920 × 1080 JPEGs of 240–365 KB. Prepare `rack-02-slr5500-rx-on-ref.jpg` and print `len(img.data)` and `img.width`. You get 1024 px and about 83 KB, a quarter of the bytes. Why doesn't the smaller file change the token bill?
3. Print `img.sha256[:24]` for that photo and find the file with that name in `data/recordings/vision/`.

## Watch out

- **`image = image.thumbnail(...)`**: `thumbnail` returns `None`, and the next line fails with `AttributeError: 'NoneType' object has no attribute 'save'`. Call it on its own line.
- **`resize((1024, 1024))` instead of `thumbnail`**: it stretches the photo into a square and enlarges small ones. Use `thumbnail`.
- **Hashing the JPEG instead of the upload**: every photo then misses its label and its recording. Hash `data`, the original bytes.
- **Saving an RGBA PNG as JPEG**: `OSError: cannot write mode RGBA as JPEG`. Call `image.convert("RGB")` first.

## Recap

- A vision model reads images and text in one request; the image is an inline part.
- Raw bytes with the SDK, Base64 (33% bigger) in a JSON body.
- An image's tokens follow the media resolution setting (about 540 at `MEDIUM`), not its pixels or bytes. Shrink to 1024 px anyway: a smaller, faster upload.
- Turn the photo upright, then re-encode: the new JPEG has no EXIF, so no GPS leaks.
- Keep the sha256 of the original: it's the photo's id.

**Next:** [Lesson 4.2: Structured rack checks and "cannot tell"](02-structured-rack-checks.md)
