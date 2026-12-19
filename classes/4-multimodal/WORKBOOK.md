# Day 4 workbook: Add Photos, Voice, and Caching

> **At a glance**
>
> - **You build:** first a photo, a sound and an answer cache in plain Python. Then three new ways into the assistant: a rack photo that gets a checked verdict, a spoken question that gets a cited answer (as text and speech), and a Redis cache that answers repeat questions without the model.
> - **You learn:** that images and audio are just bytes, Base64, EXIF, PCM and WAV, speech-to-text and text-to-speech, an honest "cannot tell", cache keys, time to live, and a cache that matches by meaning.
> - **You need:** yesterday's `/diagnose`, which is finished in today's starter, and Docker running.
> - **You work in:** `classes/4-multimodal/start`

## How this workbook works

The same as Day 3. Every part has a **Learn it** half (the idea, with a small example) and a **Build it** half. Every step is a short card: what to **do**, **where**, and how you know you're **done**. If you're stuck, open the hints, one at a time.

| Icon | Mark | What it means |
| --- | --- | --- |
| <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> | **Build** | You write the code yourself. |
| <img src="../assets/marks/together.svg" width="20" height="20" alt="" align="absmiddle"> | **Together** | The trainer writes it on the projector; you type along. |
| <img src="../assets/marks/paste.svg" width="20" height="20" alt="" align="absmiddle"> | **Paste** | The trainer shares the code; you paste it, run the check, and read it together. |
| <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> | **Try it** | Run something and look at the result. |
| <img src="../assets/marks/watch.svg" width="20" height="20" alt="" align="absmiddle"> | **Watch** | The trainer shows it. Nothing to type. |
| <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> | **Live** | This step calls the real model: it costs a little money. |
| <img src="../assets/marks/done.svg" width="20" height="20" alt="" align="absmiddle"> | **Done when** | What you should see when the step is finished. |
| <img src="../assets/marks/hint.svg" width="20" height="20" alt="" align="absmiddle"> | **Hints** | Open them one at a time, only if you're stuck. |

When a step's time box runs out, the trainer shares the answer, so everyone moves on together. The step numbers match the `TODO(lab4.x)` markers in the code; Lab 4.0 is this morning's plain-Python warm-up. Every part ends with a **checkpoint**. *If you finish early* sections are optional.

**Your progress, Days 3 to 5:** from the repo root, `bash scripts/progress.sh` shows every lab of the three days: done, or still to do.

**One thing you'll see in every check:** `1 skipped`. That's the test file of the optional WebRTC lab (the bonus at the end). It stays skipped until you install that lab's packages. Ignore it.

## The day

| Part | Time | What you do |
| --- | --- | --- |
| 0. Get ready | 15 min | Today's problem, the setup check |
| 1. A photo, a sound, and a cache | 50 min | Bytes, Base64, a smaller photo, seconds of audio, a cache with a time limit |
| *Break* | 10 min | |
| 2. Check a rack photo | 70 min | A vision model reads the photo; your code decides what to trust |
| *Break* | 10 min | |
| 3. Ask by voice | 85 min | Speech in, a cited answer out, and the answer read aloud |
| *Lunch* | 60 min | |
| 4. Answer repeats for free | 80 min | A Redis cache in front of `/diagnose`, by key and by meaning |
| *Break* | 15 min | |
| 5. Streaming, and a live voice | 25 min | WebSocket or WebRTC, and a live talk with the model |
| 6. Show it works | 35 min | The real model, your demo, and what comes tomorrow |
| *Bonus* | if you finish early | Lab 4.4: receive a browser's microphone over WebRTC |

---

## Part 0: Get ready (15 min)

### Today's problem

Yesterday a technician could type a question and get steps with sources. But a technician on a tower doesn't type much. They take a photo of the rack and ask, "Is this wired right?" They have gloves on, so they ask out loud. And twenty technicians ask about the same fan module every week, and every answer costs the same tokens again.

Today the assistant gets eyes, ears and a memory:

```text
rack photo ─▶ shrink, strip GPS ─▶ vision model ─▶ your checks ─▶ ok / miswired / cannot tell
spoken question ─▶ speech-to-text ─▶ /diagnose ─▶ answer ─▶ text-to-speech ─▶ spoken answer
question ─▶ seen it, or something that means the same? ─▶ yes: the stored answer, no tokens
                                                       └─▶ no: ask the model, then remember
```

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 0.1 · Check your setup · Try it · 10 min

**Do:** check what today needs, from the repo root:

```bash
bash scripts/check-setup.sh 4      # last line: All good. You're ready for Day 4.
```

Then, in today's folder:

```bash
cd classes/4-multimodal/start
make setup      # installs the packages
make db-up      # starts Postgres, in Docker
make index      # loads the 471 chunks from Day 2
make redis-up   # starts Redis 8, for this afternoon's cache
make check      # every test, and your progress
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `make check` shows Days 1 to 3 finished, and today to do:

```text
================== 53 failed, 173 passed, 6 skipped in 7.67s ===================
  ✔ Lab 3.4   8/8 passing
  ✘ Lab 4.0   1/16 passing   (15 to go)
  ✘ Lab 4.1   0/14 passing   (14 to go)
  ✘ Lab 4.2   1/12 passing   (11 to go)
  ✘ Lab 4.3   0/13 passing   (13 to go)
```

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck?</summary>

| You see | Do this |
| --- | --- |
| `Cannot connect to the Docker daemon` | Start Docker Desktop, then run the command again |
| `Lab 4.3 ... [8 skipped: start Docker]` | Docker isn't running: eight of the cache tests use a real Redis |

</details>

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 0.2 · Recordings first, the real model last · Try it · 2 min

**Do:** read this. Photos, voice and answers all go to Gemini, and every call costs money. So today, as yesterday, most answers are **recordings**: real Gemini answers, saved once and replayed. A photo's recording is found by the photo's fingerprint, and a voice clip's by its sound. At the end of the day, you send a photo and a question to the real model yourself, with yesterday's key (Step 6.2).

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you can say how a photo's recording is found again.

---

## Part 1: A photo, a sound, and a cache (50 min)

**By the end of this part you can:** say what a photo and a sound are as bytes, turn bytes into Base64 text, make a photo smaller without its hidden data, work out how long a sound lasts, and build a small cache that finds a question by its key or by its meaning.

No web, no model yet. Plain Python, three small files, and the shipped photos, clips and vectors.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 4.0.1 | A photo is bytes | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 5 |
| 4.0.2 | Make the photo smaller | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 8 |
| 4.0.3 | A sound is bytes too | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 4 |
| 4.0.4 | How long is it? | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 5 |
| 4.0.5 | One key per question | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 7 |
| 4.0.6 | Remember it, for a while | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 8 |
| 4.0.7 | Same meaning, other words | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 8 |
| | Learn it, questions and catching up | | 5 |
<!-- /steps -->

### Learn it: everything is bytes

A file is a row of **bytes**: numbers from 0 to 255. What makes it a photo or a sound is how the program reads them.

| | Starts with | What the bytes are |
| --- | --- | --- |
| **JPEG photo** | `FF D8 FF` | compressed pixels, plus **EXIF**: hidden data like the camera, the time, often the GPS position |
| **Raw audio (PCM16)** | anything | one number per measurement of the sound wave, 2 bytes each |
| **WAV file** | `RIFF ... WAVE` | the same audio numbers, with a 44-byte header that says how to play them |

**Base64** turns bytes into plain text (letters, digits, `+` and `/`), so they can travel inside JSON. Three bytes become four characters, so the text is about **33% bigger**. In C#, it's `Convert.ToBase64String`.

**A cache** remembers answers, so you don't pay for the same work twice. It needs three things: a **key** (how to find an answer again), a **time to live** or TTL (when to forget it), and a rule for what counts as "the same question".

### Build it: Lab 4.0, three small files

Files: `basics/photo.py`, `basics/sound.py` and `basics/memo.py`. Each has some given code (read it) and some `TODO(lab4.0)` functions for you. Your progress: `make lab N=0`.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.0.1 · A photo is bytes · Try it · 5 min

**Do:** look at a photo's bytes. Open a Python shell with `uv run python`, in the `start` folder:

```python
import base64
from basics.photo import read_photo, size_of

data = read_photo("rack-01-slr5500-ok.jpg")
print(len(data), data[:3], size_of(data))

text = base64.b64encode(data).decode("ascii")
print(len(text), text[:12])
```

```text
364549 b'\xff\xd8\xff' (1920, 1080)
486068 /9j/4AAQSkZJ
```

About 365 KB, 1920 × 1080 pixels, and the three bytes every JPEG starts with. As Base64 text, it's a third longer, and starts with `/9j/`: that's `FF D8 FF` written as text. When you see `/9j/` in a JSON body, there's a JPEG inside.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you've seen the photo's size and its first bytes, as numbers and as Base64 (`/9j/`).

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.0.2 · Make the photo smaller · Build · 8 min

A phone photo is several megabytes, and its EXIF can hold the GPS position of the site. A vision model needs neither.

**Do:** a new JPEG of the photo, at most `max_side` pixels on its longest side, and with no EXIF.

**Where:** `shrink` in `basics/photo.py`. **Pillow** (the `PIL` package) is Python's image library, like ImageSharp in .NET. `io.BytesIO` is a file in memory, like a `MemoryStream`.

**Start from this:**

```python
image = Image.open(io.BytesIO(data))   # bytes in, a picture Pillow can change
...                                    # at most max_side wide and high, same shape
out = io.BytesIO()                     # a new, empty file in memory
...                                    # save the picture into it, as a JPEG
return out.getvalue()                  # the new file's bytes
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_0 -k shrink` → `5 passed`

**Try it** in a new Python shell:

```python
from basics.photo import exif_tags, read_photo, shrink, size_of
from tests.fakes import make_photo

small = shrink(read_photo("rack-01-slr5500-ok.jpg"))
print(len(small), size_of(small))

phone = make_photo(4000, 3000, gps=True)    # a made-up phone photo, with GPS in its EXIF
print(exif_tags(phone), exif_tags(shrink(phone)))
```

```text
76353 (1024, 576)
[271, 34853] []
```

A fifth of the bytes, the same shape. Tag 271 is the camera maker, 34853 the GPS position. The new file has neither, because you never copied them: a new JPEG starts with no EXIF at all.

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. `image.thumbnail((max_side, max_side))` makes the picture fit in that square. It keeps the shape and never makes a picture bigger.
2. `thumbnail` changes `image` itself and returns `None`. Write it on its own line, not `image = image.thumbnail(...)`.
3. `image.save(out, "JPEG")` writes the picture into `out` as a JPEG.

</details>

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.0.3 · A sound is bytes too · Try it · 4 min

**Do:** read a WAV file's header. A microphone measures the sound wave many times a second. Each measurement is a **sample**. Python's `wave` module reads the header of a WAV file:

```python
import wave
from basics.sound import clip_path

with wave.open(str(clip_path("q04-sensitivity"))) as reader:
    print(reader.getframerate(), reader.getnchannels(), reader.getsampwidth(), reader.getnframes())
```

```text
16000 1 2 75268
```

16,000 samples a second, 1 channel (mono), 2 bytes per sample, and 75,268 samples in all. That's **PCM16**: raw 16-bit numbers, nothing compressed. The file on disk is 150,580 bytes: 150,536 bytes of samples, plus the 44-byte header. The given `read_samples` returns only the samples.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you see `16000 1 2 75268`, and can say what each number means.

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.0.4 · How long is it? · Build · 5 min

**Do:** how many seconds of sound are in some PCM16 bytes.

**Where:** `seconds` in `basics/sound.py`. `BYTES_PER_SAMPLE` and `SAMPLE_RATE` are at the top of the file.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_0 -k seconds` → `3 passed`

**Try it:**

```python
from basics.sound import read_samples, seconds

pcm = read_samples("q04-sensitivity")
print(seconds(pcm), seconds(pcm, rate=8_000))
```

```text
4.70425 9.4085
```

The same bytes, read at the wrong rate, last twice as long: a player would play them in slow motion. Raw samples don't say their rate. That's why a WAV file has a header, and why you'll check it before you pay for speech-to-text this afternoon.

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. `len(pcm)` counts bytes. One sample is `BYTES_PER_SAMPLE` bytes.
2. Samples divided by the rate (samples per second) gives seconds.
3. Divide twice: once by the bytes per sample, once by the rate. Use the `rate` argument, not the constant.

</details>

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.0.5 · One key per question · Build · 7 min

Two technicians type "Fan stopped" and "  fan   STOPPED ". It's the same question, so it should find the same answer.

**Do:** a key that is the same for the same question, whatever its capitals and spaces.

**Where:** `key` in `basics/memo.py`.

**Start from this:**

```python
text = ...                          # lower case, single spaces, none at the ends
return hashlib.sha256(...).hexdigest()
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_0 -k key` → `2 passed`

**Try it:**

```python
from basics.memo import key

print(key("Fan stopped"))
print(key("  fan   STOPPED ") == key("fan stopped"))
```

```text
5cec02b427f2c94c56ec3b7144f62af90969fdfd950d602568d7d201d1947b9e
True
```

A **hash** like SHA-256 turns any text into 64 hex characters. The same text always gives the same hash, and a long question becomes a short, safe key.

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. `question.lower()` makes it lower case.
2. `" ".join(text.split())` squeezes every run of spaces into one, and drops the spaces at the ends.
3. `hashlib.sha256` wants bytes: `text.encode("utf-8")`.

</details>

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.0.6 · Remember it, for a while · Build · 8 min

**Do:** `put` stores an answer, and `get` finds it again, until it expires.

**Where:** `put` and `get` in the class `Memo`, in `basics/memo.py`. Read the class first: `self.entries` is a dict, `Entry` holds the question, the answer and when it expires, and `self.clock()` gives the time now, in seconds. (The tests pass their own clock, so they can jump an hour ahead without waiting.)

**Start from this:**

```python
def put(self, question, answer):
    self.entries[...] = Entry(question, answer, ...)   # it expires at now + the TTL

def get(self, question):
    entry = self.entries.get(...)
    if ...:                                            # missing, or expired
        return None
    return entry.answer
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_0 -k "get or expires"` → `2 passed`

**Try it:**

```python
from basics.memo import Memo

FAN = "I'm fitting a new fan module in the repeater. How do I know it is seated properly?"
OTHER = "I'm putting a new fan module into the repeater. How can I tell it's seated correctly?"

memo = Memo(ttl_seconds=3600)
memo.put(FAN, "Push until you hear two snaps, then check both tabs.")
print(memo.get(FAN))
print(memo.get(OTHER))
```

```text
Push until you hear two snaps, then check both tabs.
None
```

Why forget at all? The manuals change, and an answer is only as good as the manual it came from. The TTL makes sure nothing is served forever.

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. Both methods find the entry by `key(question)`.
2. `self.clock() + self.ttl_seconds` is the moment the answer expires.
3. It's expired when `self.clock() >= entry.expires`. Check `entry is None` first.

</details>

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.0.7 · Same meaning, other words · Build · 8 min

The second question above means the same as the first, but it has another key. On Day 2 you measured meaning with **cosine distance** between two embeddings: 0 is the same meaning. The given `distance` does that for the questions in today's data:

```python
from basics.memo import distance

print(round(distance(FAN, OTHER), 4))
print(round(distance(FAN, "fan module seated"), 4))
print(round(distance(FAN, "How many repeaters can I put in one cabinet, and how should they be spaced?"), 4))
```

```text
0.0156
0.1632
0.3185
```

Other words, the same question: 0.016. Three words about the same topic: 0.163. Another question: 0.319. A cache that reuses answers by meaning needs a **threshold**: below it, "the same question". Ours is 0.12.

**Do:** `similar` returns the answer to the closest stored question, if it's within the threshold and hasn't expired.

**Where:** `similar` in the class `Memo`.

**Start from this:**

```python
alive = [...]                      # the entries that haven't expired
if not alive:
    return None
best = min(alive, key=...)         # the entry whose question is closest to this one
if ...:                            # too far away
    return None
return best.answer
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_0 -k similar` → `3 passed`

**Try it,** with the `memo` from Step 4.0.6:

```python
print(memo.similar(OTHER))
print(memo.similar("fan module seated"))
```

```text
Push until you hear two snaps, then check both tabs.
None
```

The threshold is a trade. Higher, and more questions get a free answer, but some get the answer to a different question. Lower, and it's safer but saves less. The real cache's 0.12 was measured, as you'll see this afternoon.

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. Keep only the entries with `self.clock() < entry.expires`.
2. `min(alive, key=lambda entry: distance(entry.question, question))` finds the closest one.
3. Too far away means `distance(best.question, question) > threshold`.

</details>

**✔ Checkpoint:** `make lab N=0` → `✔ Lab 4.0   16/16 passing`

That's today in three files. The rest of the day puts each one in the real app: the photo goes to a vision model, the sound to speech-to-text, and the cache in front of `/diagnose`, in Redis.

### If you finish early

- `shrink(phone)` above came out 1024 × 768. Try `make_photo(4000, 3000, orientation=6)`: a phone held sideways. Is the shrunk photo the right way up? (Lab 4.1 fixes this.)
- Make the Base64 of `small` and compare its length with `len(small)`. Is it still a third longer?
- Put two answers in a `Memo` and ask `similar` with `threshold=0.2`. Which question now gets which answer, and would that be right?

### Further reading (datatweets.com)

- [Measuring similarity and distance](https://datatweets.com/courses/generative-ai/embeddings-and-semantic-search/lesson-3-measuring-similarity-and-distance/)
- [Working with files](https://datatweets.com/courses/python/python-basics/lesson-10-working-with-files/)
- [Managing cost and tokens](https://datatweets.com/courses/generative-ai/shipping-ai-applications/lesson-3-managing-cost-and-tokens/)

---

## Part 2: Check a rack photo (70 min)

**By the end of this part you can:** prepare a photo for a vision model, send it as bytes or Base64, turn the model's answer into a checked verdict that says "cannot tell" when it should, and serve it as an endpoint.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 4.1.1 | Prepare the photo | <img src="../assets/marks/paste.svg" width="16" height="16" alt="" align="absmiddle"> Paste | 8 |
| 4.1.2 | The photo as an inline part | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 5 |
| 4.1.3 | Ask the model, and be honest | <img src="../assets/marks/together.svg" width="16" height="16" alt="" align="absmiddle"> Together | 12 |
| 4.1.4 | The endpoint | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 8 |
| 4.1.5 | Score the model on four photos | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 6 |
| | Learn it, questions and catching up | | 31 |
<!-- /steps -->

### Learn it: a model that reads photos

A **vision model** is a language model that also reads images. **Multimodal** means one request mixes kinds of input: here, a photo and a text prompt. Ours is the same cheap Gemini model as yesterday.

**The photo travels as an inline part:** a small dict with the type and the data.

```python
{"inline_data": {"mime_type": "image/jpeg", "data": ...}}
```

| You talk to the API with | `data` is |
| --- | --- |
| Google's Python library | the raw `bytes`: the library Base64s them for you |
| plain HTTP and JSON | a Base64 string, because JSON can't hold raw bytes |

**What a photo costs.** Gemini charges a photo by the **media resolution** you ask for, not by its pixels: about 540 tokens at `MEDIUM`, whether the photo is small or huge. So why shrink it? A big photo is a slow upload, the pixels add nothing the model can use, and you re-encode it anyway to drop the EXIF.

**Turn it upright first.** A phone often saves a photo sideways and adds an EXIF note: "turn me 90°". Drop the EXIF first, and the photo stays sideways. So turn it upright, then re-encode.

**Keep the original's fingerprint.** The SHA-256 of the **original** upload is the photo's id. The labels and the recordings find a photo by it.

**Your code decides, not the model.** The model answers in a fixed shape: a verdict (`ok`, `miswired` or `cannot_tell`), the faults it found, and how sure it is (0 to 1). Then your code checks that answer:

| The model said | You return | And a warning |
| --- | --- | --- |
| JSON that doesn't fit the shape | `cannot_tell`, confidence 0 | `model-output-invalid: ...` |
| `ok` or `miswired`, less than 0.6 sure | `cannot_tell` | `low-confidence: ...` |
| `miswired`, but no fault named | `cannot_tell` | `no-findings: ...` |

**"Cannot tell" is a real answer.** It tells the technician to take a better photo, or to look. A guess that looks like a verdict is worse.

**And a model can be sure and wrong.** The first prompt we wrote had a helpful-sounding hint: "a coax on REF is usually the receive coax on the wrong jack". The model looked at a correctly wired rack and reported exactly that fault, 0.98 sure. Nothing was on REF. The model's confidence is a number it writes about itself, not a measurement. So: score the model on labeled photos, show the technician what it found, and never act on a verdict without a person.

### Build it: Lab 4.1, the rack check

Files: `app/services/vision.py` and `app/api/vision.py`. Given, so read them: `RACK_CHECK_PROMPT` and `PreparedImage` in `app/services/vision.py`, and `RackCheckAnswer` and `RackCheck` in `app/models/multimodal.py`. Your progress: `make lab N=1`. Full background: [Lab 4.1](labs/lab-4-1-rack-check/README.md).

### <img src="../assets/marks/paste.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.1.1 · Prepare the photo · Paste · 8 min

**Do:** paste the trainer's code into `prepare_image` in `app/services/vision.py`, then read it together. It's this morning's `shrink`, made safe for real uploads. It returns a `PreparedImage`: the new JPEG, its size, the original's size, and the original's SHA-256. Find this morning's `shrink` in it, plus three new things:

- `ImageOps.exif_transpose(image)` turns a phone photo upright;
- `.convert("RGB")` makes any PNG fit in a JPEG;
- a file Pillow can't read becomes a `415` (`UnsupportedMediaTypeError`), not a crash.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_1 -k prepare_image` → `6 passed`

**Explain it back:** why is the hash taken from the original bytes, not from the smaller JPEG?

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.1.2 · The photo as an inline part · Build · 5 min

**Do:** the inline part dict, with `data` as raw bytes in mode `"bytes"`, or as a Base64 string in mode `"base64"`. Any other mode raises `ValueError`.

**Where:** `to_inline_part` in `app/services/vision.py`.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_1 -k inline_part` → `2 passed`

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. The photo's bytes are `img.data`, and its type is `img.mime_type`.
2. `base64.b64encode(...)` gives bytes. `.decode("ascii")` turns them into a string.
3. One `if`, one `elif` and an `else` that raises.

</details>

### <img src="../assets/marks/together.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.1.3 · Ask the model, and be honest · Together · 12 min

**Do:** the heart of the lab. You write it together with the trainer, in this order:

```python
# 1. reply = llm.generate([...the photo part..., RACK_CHECK_PROMPT],
#                         schema=RackCheckAnswer, image_sha256=img.sha256)
# 2. warnings = a copy of reply.warnings
# 3. try: parse reply.text into a RackCheckAnswer
#    except ValidationError: cannot_tell, no findings, confidence 0, a warning
# 4. too unsure, or "miswired" with no findings: change only the verdict, add a warning
# 5. return a RackCheck: the verdict, the findings, the model's confidence,
#    reply.model, reply.provider, and the warnings
```

**Where:** `check_rack` in `app/services/vision.py`.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_1 -k test_check_rack` → `4 passed`

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.1.4 · The endpoint · Build · 8 min

**Do:** `POST /api/v1/inspections/{id}/rack-check` takes a photo, prepares it, checks it, and returns the `RackCheck`.

**Where:** `rack_check` in `app/api/vision.py`. The first part is Day 1's upload check.

**Start from this:**

```python
data = await read_limited(file, settings.max_image_bytes)    # 413 if too big
if ...:                                                      # sniff_image_type found no image
    raise UnsupportedMediaTypeError("Only PNG and JPEG images are accepted.")
img = await asyncio.to_thread(...)                           # prepare_image
result = await asyncio.to_thread(...)                        # check_rack
```

Then log one `rack-check` line and return `result`.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_1 -k endpoint` → `2 passed`

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. Pillow and the model both block. `asyncio.to_thread` runs them on a worker thread, like `await Task.Run(...)` in C#, so the server keeps serving others.
2. Pass the function and its arguments separately: `asyncio.to_thread(prepare_image, data, settings.image_max_side)`.
3. `check_rack` takes `min_confidence=settings.vision_min_confidence`. The log line: `logger.info("rack-check", extra={"fields": {...}})`, with the verdict and the provider.

</details>

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.1.5 · Score the model on four photos · Try it · 6 min

**Do:** start the API, then run the demo in a second terminal:

```bash
make run
make demo-vision
```

```text
✔ rack-01-slr5500-ok.jpg             ok           (expected ok         ) confidence 0.95  recorded  54 ms
✔ rack-02-slr5500-rx-on-ref.jpg      miswired     (expected miswired   ) confidence 0.98  recorded  31 ms
     - [high] Rx jack: The receive coax is incorrectly plugged into the REF jack instead of the Rx jack, leaving the Rx jack empty.
✔ rack-03-slr5500-rx-empty.jpg       miswired     (expected miswired   ) confidence 0.95  recorded  31 ms
     - [high] Rx jack: The receive coax is not plugged into the Rx jack, leaving it empty.
✔ rack-04-slr5500-blurry.jpg         cannot_tell  (expected cannot_tell) confidence 0.95  recorded  29 ms

4/4 verdicts match labels.json
```

Open `data/images/rack-02-slr5500-rx-on-ref.jpg`. Could you see, on a phone screen, which jack the coax is in? Then try a bad upload:

```bash
curl -s -F 'file=@README.md;type=image/png' \
  localhost:8000/api/v1/inspections/3fa85f64-5717-4562-b3fc-2c963f66afa6/rack-check
```

A 415 with `"detail":"Only PNG and JPEG images are accepted."`: Day 1's check, still working.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `4/4 verdicts match labels.json`, and the text file gets a `415`.

**✔ Checkpoint:** `make lab N=1` → `✔ Lab 4.1   14/14 passing`

### Further reading (datatweets.com)

- [Working with files in FastAPI](https://datatweets.com/courses/fastapi/http-status-errors-forms-files/lesson-4-working-with-files/)
- [Structured outputs you can trust](https://datatweets.com/courses/generative-ai/prompt-engineering/lesson-4-structured-outputs/)
- [async and concurrency](https://datatweets.com/courses/fastapi/async-background-streaming/lesson-1-async-and-concurrency/)
- In this course, deeper: [Lesson 4.1, images to vision models](lessons/01-images-for-vision-models.md) and [Lesson 4.2, structured rack checks](lessons/02-structured-rack-checks.md)

---

## Part 3: Ask by voice (85 min)

**By the end of this part you can:** put raw audio in a WAV file, check its format before paying for speech-to-text, read an answer back with text-to-speech, and run the whole voice pipeline over a WebSocket.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 4.2.1 | A WAV header for raw audio | <img src="../assets/marks/paste.svg" width="16" height="16" alt="" align="absmiddle"> Paste | 8 |
| 4.2.2 | Transcribe, after checking the format | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 12 |
| 4.2.3 | Speak, briefly, once | <img src="../assets/marks/paste.svg" width="16" height="16" alt="" align="absmiddle"> Paste | 5 |
| 4.2.4 | The voice WebSocket | <img src="../assets/marks/together.svg" width="16" height="16" alt="" align="absmiddle"> Together | 25 |
| 4.2.5 | Ask by voice | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 10 |
| | Learn it, questions and catching up | | 25 |
<!-- /steps -->

### Learn it: speech in, speech out

On Day 1 you built an audio WebSocket: the phone sends PCM16 in pieces, gets an `ack` for each, then sends `{"type":"end"}` and gets `complete`. Today the socket stays open for one more message, the answer:

```text
phone ──PCM16──▶ buffer ─▶ WAV ─▶ speech-to-text ─▶ "What is the receiver sensitivity?"
                                                   ─▶ /diagnose ─▶ answer, with sources
                                                   ─▶ text-to-speech ─▶ spoken answer
phone ◀── {"type": "answer", transcript, answer, cache, audioBase64} ── close
```

**Speech-to-text (STT)** turns speech into text. Our Gemini model takes the WAV as an inline part, like this morning's photo, with the instruction "transcribe exactly". It wants a real audio file, so the samples get their header first: that's Step 4.2.1.

**Check before you pay.** A clip in the wrong format costs tokens and comes back as nonsense. So read the header first: anything but 16 kHz, mono, 16-bit is refused before the call.

**STT makes mistakes.** The noisy clip says "What fixed it at other sites?". Gemini heard "What's fixed it at other site?". The answer was still right. That's why the reply sends the transcript back: the app shows the technician what it heard.

**Text-to-speech (TTS)** turns text into speech. Speech is slow and big: one spoken answer of 20 seconds is about 1 MB. So we speak only the **summary** (the steps stay on screen), at most **40 words**, and we keep the audio of each sentence, so the same sentence is made only once.

**Blocking work goes to a thread.** STT, `/diagnose` (the database and the chain) and TTS all block. In an `async` handler, each goes through `asyncio.to_thread`, as in Part 2.

### Build it: Lab 4.2, the voice pipeline

Files: `app/services/voice.py` and `app/api/voice.py`. Given, so read them: `wav_info` in `app/services/audio.py`, `speech_text` in `app/services/voice.py`, and `receive_audio`, `question_from` and `error_for` in `app/api/voice.py`. Your progress: `make lab N=2`. Full background: [Lab 4.2](labs/lab-4-2-voice-pipeline/README.md).

### <img src="../assets/marks/paste.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.2.1 · A WAV header for raw audio · Paste · 8 min

The phone streams bare samples. Speech-to-text wants a WAV file: the same samples with a small header in front that says "16 kHz, mono, 2 bytes per sample". This morning you *read* such a header with the `wave` module. **Do:** the trainer shares the code that *writes* one: paste it into `pcm_to_wav` in `app/services/voice.py`, then read it together.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_2 -k pcm_to_wav` → `2 passed`

**Explain it back:** why does `return buffer.getvalue()` come *after* the `with` block?

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.2.2 · Transcribe, after checking the format · Build · 12 min

**Do:** ask speech-to-text, and return a tidy `Transcript`.

**Where:** `transcribe` in `app/services/voice.py`. Its first line is given: `check_audio_format(wav)` refuses anything but 16 kHz, mono, 16-bit audio, **before** we pay for a call. You write the rest.

**Start from this:**

```python
reply = stt.transcribe(wav)
text = ...                                # single spaces; nothing left? UNRECOGNIZED
return Transcript(text=text, duration_seconds=..., sha256=..., model=..., provider=..., warnings=...)
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_2 -k test_transcribe` → `3 passed`

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. `" ".join(reply.text.split()) or UNRECOGNIZED`: `or` gives the second value when the first is empty.
2. The clip's length is `wav_info(wav).duration_seconds`. `model`, `provider` and `warnings` come from `reply`.
3. The hash is of the **samples**, not the file: `hashlib.sha256(wav_pcm(wav)).hexdigest()`. The recordings are found by it.

</details>

### <img src="../assets/marks/paste.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.2.3 · Speak, briefly, once · Paste · 5 min

**Do:** paste the trainer's code into `speak` in `app/services/voice.py`, then read it together. `speak` keeps the first 40 words, looks in the speech cache, and only calls TTS for a sentence it hasn't spoken before. Look for this morning's idea: a key, and "seen it before?".

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_2 -k test_speak` → `2 passed`

### <img src="../assets/marks/together.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.2.4 · The voice WebSocket · Together · 25 min

**Do:** write the handler together with the trainer, one stage at a time:

```python
await websocket.accept()
buffer = await receive_audio(websocket, settings)     # given: Day 1's protocol. None: they left
# try:
#   transcript = to_thread(transcribe, pcm_to_wav(buffer.audio()), voice.stt)
#   a question?  -> outcome = to_thread(voice.diagnose, DiagnosisRequest(...))
#   tts?         -> wav = to_thread(speak, ...), then Base64 it
# except AppError: close with error_for(exc), and return
# send a VoiceAnswer, then close normally
```

**Where:** `voice_question` in `app/api/voice.py`.

Four rules you'll meet on the way:

- **No question, no tokens.** If `question_from` finds nothing usable, don't call `/diagnose`.
- **Every slow step runs on a thread.**
- **`voice.diagnose` returns more than an answer:** `.response` is the answer, `.status` says what the cache did. (The cache comes after lunch; until then it says `bypass`.)
- **An error becomes one message, then the socket closes.**

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_2 -k voice_socket` → `5 passed`

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.2.5 · Ask by voice · Try it · 10 min

**Do:** with `make run` going, ask by voice in a second terminal:

```bash
make demo-voice
```

```text
▶ q04-sensitivity (SLR5500, 4.7 s, answerable)
  spoken:     What is the receiver sensitivity of the SLR 5500?
  complete:   150536 bytes, 4.7 s
  transcript: What is the receiver sensitivity of the SLR 5500?  [recorded]
  answer:     answered [recorded, cache bypass]
              The receiver sensitivity for the SLR 5500 is 0.22 uV (Sensitivity, 12 dB SINAD and
              Sensitivity, 5% BER) according to the newer 2023 datasheet, while the older 2015
              specification lists it as 0.3 uV.
  audio:      answers/q04-sensitivity-answer.wav (945680 bytes, 19.5 s; open it in VS Code)
```

To hear it, click `answers/q04-sensitivity-answer.wav` in VS Code's Explorer: the demo saves the spoken answers in your project. Then the two harder clips:

```bash
make demo-voice CLIPS="q05-storm-noisy q06-price-out-of-scope"
```

q05 is noisy: read its transcript, then its answer. q06 asks for a price: listen to how it declines.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you've heard one spoken answer, and seen how q06 declines.

**✔ Checkpoint:** `make lab N=2` → `✔ Lab 4.2   12/12 passing`

### Further reading (datatweets.com)

- [WebSockets in FastAPI](https://datatweets.com/courses/fastapi/async-background-streaming/lesson-4-websockets/)
- [async and concurrency](https://datatweets.com/courses/fastapi/async-background-streaming/lesson-1-async-and-concurrency/)
- In this course, deeper: [Lesson 4.3, audio for developers](lessons/03-audio-stt-tts.md)

---

## Part 4: Answer repeats for free (80 min)

**By the end of this part you can:** build a cache key that keeps customers and manual versions apart, put a cache in front of the RAG chain, find a cached answer by meaning in Redis, and clear old answers after a re-index.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 4.3.1 | The exact-match key | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 6 |
| 4.3.2 | Wire the cache around the chain | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 8 |
| 4.3.3 | Look up and store in Redis | <img src="../assets/marks/together.svg" width="16" height="16" alt="" align="absmiddle"> Together | 20 |
| 4.3.4 | The whole endpoint, with a counting fake | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 3 |
| 4.3.5 | See it on the real stack | <img src="../assets/marks/try.svg" width="16" height="16" alt="" align="absmiddle"> Try it | 10 |
| 4.3.6 | Clear the old answers | <img src="../assets/marks/build.svg" width="16" height="16" alt="" align="absmiddle"> Build | 8 |
| | Learn it, questions and catching up | | 25 |
<!-- /steps -->

### Learn it: this morning's cache, made safe

Every `/diagnose` answer costs about 2,200 tokens, and on the live model about a second. This morning's `Memo` would answer a repeat in a microsecond. Now it moves into **Redis**, and it has to be safe as well as fast:

```text
question ─▶ exact key?        same customer, manual version, model, symptoms, question  ─▶ hit-exact
         ─▶ close in meaning?  the nearest cached question, within 0.12                   ─▶ hit-semantic
         ─▶ neither            run the chain, store the answer with a TTL                 ─▶ miss
```

**What goes in the key.** Everything that would change the answer:

```text
fielddx:cache:v{version}:{tenant}:{sha256 of model + question + symptoms}
```

- **Tenant:** one customer of a shared service, from the `X-Tenant-ID` header. Two customers never see each other's answers.
- **Version:** the index's version number. `make index` raises it when the manuals change. Old answers then can't be found, so a technician never gets an answer from last month's manual.

**Same meaning, in Redis.** Redis 8 can search vectors, like pgvector on Day 2. The cache asks for the **one** nearest stored question (KNN 1), but only among entries of the same tenant, version, model and symptoms. That's this morning's `min(...)`, done by Redis.

**The threshold was measured.** Paraphrases of the same question: about 0.016. The two closest *different* questions: 0.283. The cache uses 0.12, in the gap.

**Only good answers, never forever.** A decline ("not enough evidence") is never stored: someone may add the missing manual page tomorrow. Everything stored gets a TTL of an hour.

**The cache never breaks a request.** If Redis is down, the request goes to the model as usual, with the header `X-Cache: bypass`.

**The client sees what happened:**

```text
X-Cache: hit-semantic            hit-exact | hit-semantic | miss | bypass
X-Cache-Distance: 0.0156         how close, for a semantic hit
X-Cache-Saved-Tokens: 2327       the tokens this request didn't spend
```

### Build it: Lab 4.3, the answer cache

File: `app/services/cache.py`, five TODOs. Given, so read them: `normalize_question`, `symptoms_key`, `prefilter`, `is_cacheable` and `cached_response`, all in that file. Docker must be running: eight of the tests start a real Redis. Your progress: `make lab N=3`. Full background: [Lab 4.3](labs/lab-4-3-semantic-cache/README.md).

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.3.1 · The exact-match key · Build · 6 min

**Do:** this morning's `key`, grown up: the model, the question and the symptoms in the hash; the version and the tenant in front.

**Where:** `exact_key` in `app/services/cache.py`. The TODO shows the exact format.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_3 -k exact_key` → `3 passed`

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. Three parts, joined by `"\n"`: `req.model.value`, `normalize_question(req.question)` and `symptoms_key(req.symptoms)`.
2. Hash them as this morning: `hashlib.sha256(text.encode()).hexdigest()`.
3. `f"{KEY_PREFIX}:v{source_version}:{tenant}:{digest}"`.

</details>

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.3.2 · Wire the cache around the chain · Build · 8 min

**Do:** the whole cache policy, in six lines: look, and on a miss, compute and maybe store.

**Where:** `answer_with_cache` in `app/services/cache.py`. `compute()` runs yesterday's RAG chain.

**Start from this:**

```python
hit = cache.lookup(request)
if hit is not None:
    return CacheOutcome(...)               # cached_response(hit), and the hit's details
response = compute()
if ...:                                    # only answers worth keeping
    cache.store(request, response)
return CacheOutcome(response, cache.miss_status)
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_3 -k answer_with_cache` → `2 passed`

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. A hit has `kind`, `distance` and `saved_tokens`.
2. `CacheOutcome(cached_response(hit), hit.kind, hit.distance, hit.saved_tokens)`.
3. `is_cacheable(response)` says no to declines.

</details>

### <img src="../assets/marks/together.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.3.3 · Look up and store in Redis · Together · 20 min

**Do:** write two methods of `SemanticCache` together with the trainer. The Redis details are given, in two helpers you read but don't type: `self.nearest(req, embedding)` runs the vector search and returns the nearest stored answer and its distance (or `None`), and `self.index_fields(...)` lists the fields the search index reads. What you write is the idea. `store` first, because it's simpler:

```python
# store: in ONE pipeline (one round trip to Redis)
#   - the answer's JSON under the exact key, with the TTL
#   - a hash under key + ":vec" with self.index_fields(...)
#   - the same TTL on the hash
# lookup:
#   1. an answer under the exact key?  -> a "hit-exact"
#   2. else self.nearest(...): the nearest stored question
#   3. nothing, or farther than self.threshold?  -> None.  Else a "hit-semantic"
```

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_3 -k "lookup or semantic_hit or expire"` → `4 passed`

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.3.4 · The whole endpoint, with a counting fake · Try it · 3 min

**Do:** run three tests that call `/diagnose` end to end, with a real Redis and a fake model that counts its calls:

```bash
uv run pytest -m lab4_3 -k "skips_the_llm or tenants_do_not or reindexing"
```

`3 passed`. One question, then the same question in other words: two answers, **one** model call. That's the whole point of the cache, as a test.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `3 passed`.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.3.5 · See it on the real stack · Try it · 10 min

**Do:** with `make run` going (restart it if it was running before `make redis-up`), ask twice in other words:

```bash
make demo-cache
```

```text
  Q: I'm fitting a new fan module in the repeater. How do I know it is seated properly?
     X-Cache: miss             54.5 ms   tokens 1925+402   cached=False   provider=recorded
  Q: I'm putting a new fan module into the repeater. How can I tell it's seated correctly?
     X-Cache: hit-semantic     24.2 ms   tokens 0+0   cached=True   provider=recorded
     X-Cache-Distance: 0.0156   X-Cache-Saved-Tokens: 2327
  Q: I'm fitting a new fan module in the repeater. How do I know it is seated properly?
     X-Cache: hit-exact        22.4 ms   tokens 0+0   cached=True   provider=recorded
```

The same two questions as this morning, at the same distance. Now look at the headers yourself. Run this twice:

```bash
curl -si localhost:8000/api/v1/diagnose -H 'Content-Type: application/json' -H 'X-Tenant-ID: acme' \
  -d '{"model": "SLR5500", "question": "I'\''m fitting a new fan module in the repeater. How do I know it is seated properly?"}' \
  | grep -iE 'x-cache|server-timing'
```

```text
x-cache: miss
server-timing: app;dur=16.8
```

```text
x-cache: hit-exact
x-cache-saved-tokens: 2327
server-timing: app;dur=0.6
```

About 17 ms without the cache, under 1 ms with it. Now try `X-Tenant-ID: globex` (a miss: customers never share), and `make redis-down` (`x-cache: bypass`, and still a normal answer). Then `make redis-up` again.

The voice uses the same cache: `make demo-voice CLIPS="q01-fan-seated q01-fan-seated"` says `cache miss`, then `cache hit-exact`.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you've seen `miss`, then `hit-semantic`, then `hit-exact`.

### <img src="../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 4.3.6 · Clear the old answers · Build · 8 min

After a re-index, the old answers can't be found any more, but they still fill Redis. Clean them up.

**Do:** delete every key of one index version, and return how many you deleted.

**Where:** `invalidate` in `app/services/cache.py`.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** `uv run pytest -m lab4_3 -k invalidate` → `1 passed`

**Try it:**

```bash
make index ARGS=--full      # every chunk again: the index version goes up by one
make cache-invalidate       # deletes the keys of the older versions
```

<details><summary><img src="../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Stuck? Hints, one at a time</summary>

1. All keys of a version start with `f"{KEY_PREFIX}:v{source_version}:"`. Add `*` for "anything after".
2. `client.scan_iter(match=..., count=500)` walks them a few hundred at a time. Never `KEYS` in code: it stops Redis while it reads every key.
3. `client.unlink(key)` deletes one and returns 1. Add them up.

</details>

**✔ Checkpoint:** `make lab N=3` → `✔ Lab 4.3   13/13 passing`

### Further reading (datatweets.com)

- [Managing cost and tokens](https://datatweets.com/courses/generative-ai/shipping-ai-applications/lesson-3-managing-cost-and-tokens/)
- [Cost, latency and token accounting](https://datatweets.com/courses/llm-evaluation/observability-and-tracing/lesson-4-cost-latency-and-token-accounting/)
- In this course, deeper: [Lesson 4.4, caching LLM answers safely](lessons/04-semantic-cache.md)

---

## Part 5: Streaming, and a live voice (25 min)

**By the end of this part you can:** say when a WebSocket is enough and when live audio needs WebRTC, and what a live voice model skips.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 5.1 | WebRTC, both sides in one test | <img src="../assets/marks/watch.svg" width="16" height="16" alt="" align="absmiddle"> Watch | 10 |
| 5.2 | Talk to a live model | <img src="../assets/marks/watch.svg" width="16" height="16" alt="" align="absmiddle"> Watch | 6 |
| | Learn it, questions and catching up | | 9 |
<!-- /steps -->

### Learn it: push-to-talk or a real conversation

Your voice socket is **push-to-talk**: record, send, wait. It runs on one TCP connection, and TCP delivers every byte in order. When a packet is lost, everything behind it waits until it's sent again. Fine for a question. For a live conversation on a weak mobile link, it means stutter and growing delay.

**WebRTC** is the browser's tool for live audio and video. It splits the work in two:

- **Signalling:** the two sides agree how to talk, by swapping two texts (an offer and an answer). Ours go through a normal `POST`.
- **Media:** the audio itself goes over **UDP**, in small packets. A late packet is dropped, not waited for: you'd rather lose 20 ms of sound than wait for it.

| | WebSocket (your Lab 4.2) | WebRTC |
| --- | --- | --- |
| Best for | push-to-talk, any client | live, two-way talk on poor links |
| A lost packet | everything waits | skipped |
| Setup | one URL | signalling, then a network path |
| Testing | easy | needs real audio and timing |

For a technician asking one question at a time, the WebSocket is the sensible choice.

**A live voice model** goes further: you talk to the model itself, and it answers while you talk. No separate speech-to-text, `/diagnose` or text-to-speech. Fast and natural, but it skips everything you built yesterday: no manuals, no sources, no guardrails.

### Build it: two demos to watch

Nothing to build in this part. Use the time to catch up on Labs 4.1 to 4.3 if you need it. Finished? The bonus at the end, Lab 4.4, builds the server side of the first demo.

### <img src="../assets/marks/watch.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.1 · WebRTC, both sides in one test · Watch · 10 min

**Do:** watch. The trainer shows the web page's code first: the browser only swaps two texts with the server (an offer and an answer). Then the trainer runs `make webrtc-check`. A fake browser sends a real second of 48 kHz stereo audio over UDP, and the server turns it into 16 kHz mono PCM16, into the same buffer as your voice socket.

Watch for the number: one second of your speech is 32,000 bytes. The test checks that exactly that arrived. And notice what the test needs that your WebSocket didn't: a direct network path for the UDP packets.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you can say what WebRTC needs that your WebSocket didn't.

### <img src="../assets/marks/watch.svg" width="20" height="20" alt="" align="absmiddle"> Step 5.2 · Talk to a live model · Watch · 6 min

**Do:** watch and listen. The trainer asks a live Gemini model about a fan alarm, out loud, and then a follow-up. Listen to the answer, and compare it with yours from Part 3:

- Does it name a manual or an old repair?
- Is it about the SLR 5500, or about any fan?
- The follow-up is ten words long. Look at how many tokens it costs, and why.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you can answer the three questions above.

### Further reading (datatweets.com)

- [WebSockets in FastAPI](https://datatweets.com/courses/fastapi/async-background-streaming/lesson-4-websockets/)
- [Streaming and server-sent events](https://datatweets.com/courses/fastapi/async-background-streaming/lesson-3-streaming-and-sse/)
- In this course, deeper: [Lesson 4.5, WebSocket vs WebRTC](lessons/05-websocket-vs-webrtc.md)

---

## Part 6: Show it works (35 min)

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 6.1 · Everything green · Try it · 5 min

**Do:** run every test.

```bash
make check
```

```text
======================== 226 passed, 6 skipped in 6.18s ========================
  ✔ Lab 4.0   16/16 passing
  ✔ Lab 4.1   14/14 passing
  ✔ Lab 4.2   12/12 passing
  ✔ Lab 4.3   13/13 passing
```

Not green? Ask for the code of the steps you're missing, paste it, and run the check again. Everyone shows a working app.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** every lab is ticked, as above.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> <img src="../assets/marks/live.svg" width="20" height="20" alt="" align="absmiddle"> Step 6.2 · Try it live · Try it · 8 min

**Do:** the same photo and the same question, on the real model. Today's `start/` folder has its own `.env`, so copy yesterday's (it holds the key from the trainer), then switch on live mode in it:

```bash
cp ../../3-langchain-rag/start/.env .env      # or: cp .env.example .env, and add the key again
# in .env:  FIELDASSIST_LLM_PROVIDER=gemini
make run
```

In a second terminal:

```bash
curl -s -F "file=@../../../data/images/rack-02-slr5500-rx-on-ref.jpg" \
  localhost:8000/api/v1/inspections/3fa85f64-5717-4562-b3fc-2c963f66afa6/rack-check
make demo-voice CLIPS="q01-fan-seated"
```

Read `provider` (now `gemini`), the verdict and the transcript. In the `make run` terminal, each live call prints one `live-call` line: what it was (`vision`, `speech-to-text`, `chat`, `text-to-speech`), its tokens and its price. A photo and a spoken answer cost less than a cent together, mostly for the speech. Then set `FIELDASSIST_LLM_PROVIDER=recorded` again and restart.

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** the photo and the voice answer both say `"provider": "gemini"`, and your `.env` says `FIELDASSIST_LLM_PROVIDER=recorded` again.

### <img src="../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 6.3 · Your demo · Try it · about 3 min each

**Do:** show, from your own laptop, with `make run` going:

1. **A photo:** send `rack-02-slr5500-rx-on-ref.jpg` (or the blurry `rack-04`) with curl, and read the verdict out.
2. **A voice question, twice:** `make demo-voice CLIPS="q01-fan-seated q01-fan-seated"`. The first says `cache miss`, the second `cache hit-exact`.
3. **One thing that goes wrong, handled:** stop Redis (`make redis-down`) and ask again; or send a text file as a photo; or use a tenant with a space in it.
4. **One "why"**, in your own words. For example: why is "cannot tell" better than a guess? Why is a decline never cached? Why is the version in the key?

<img src="../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> **Done when:** you've shown all four, in about three minutes.

### What you built today

- A rack photo goes in; a checked verdict comes out, honest when it can't tell.
- A spoken question goes in; a cited answer comes out, as text and speech.
- A repeat question, or the same question in other words, costs no tokens.
- Each one started as a few lines of plain Python this morning.

**Where this goes.** On Day 5 you reuse today's photo code: `prepare_image`, `to_inline_part`, the honest "cannot tell" of `check_rack`, the order of your rack-check endpoint, and the labelled photos.

**Tomorrow** you ship one more feature, all the way: every port of a rack, from one photo. You build it from today's rack check, test it on recordings and on the live model, read its bill, measure it on 13 labelled photos, and gate it in a pipeline.

### Words you met today

**Base64** · **EXIF** · **vision model** · **multimodal** · **inline part** · **media resolution** · **PCM16** · **sample rate** · **WAV header** · **speech-to-text (STT)** · **text-to-speech (TTS)** · **cache key** · **time to live (TTL)** · **tenant** · **semantic cache** · **KNN** · **invalidation** · **WebRTC** · **signalling** · **UDP**

---

## Bonus: receive a browser's microphone (Lab 4.4)

For fast finishers only. It builds the server side of the WebRTC demo in Part 5: answer the browser's WebRTC offer, receive its audio, and resample it from 48 kHz stereo to the 16 kHz mono PCM16 your buffer expects.

Start with the [Lab 4.4 README](labs/lab-4-4-webrtc-optional/README.md). Its first command installs the extra packages:

```bash
make webrtc-check      # 1/6 passing at the start; 6/6 when you're done
```

More if you're ahead: each lab README ends with **Stretch goals**. Good ones to start with:

- [Lab 4.1](labs/lab-4-1-rack-check/README.md#stretch-goals-if-you-finish-early): send your own made-up phone photo, with GPS, and find the warning that says why it can't tell.
- [Lab 4.3](labs/lab-4-3-semantic-cache/README.md#stretch-goals-if-you-finish-early): the "voice twin", where a spoken question gets the answer to a typed one, and what that means for spoken answers.
