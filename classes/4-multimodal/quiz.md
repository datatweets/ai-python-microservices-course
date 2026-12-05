# Class 4 quiz

> **Time:** 15–20 min · Eight questions on today's ideas. Answer each one first, then open the answer.

## 1. Bytes, Base64 and the bill

A technician uploads a 4000 × 3000 JPEG of 4 MB. `prepare_image` turns it into a 1024 × 768 JPEG. Name three things that changed, and say which one lowers the **token** cost. When would you send the image as Base64 instead of raw bytes?

<details><summary>Answer</summary>

The size in pixels (4000 × 3000 → 1024 × 768, aspect ratio kept by `thumbnail`), the metadata (EXIF, including GPS, is gone because the pixels were saved into a new JPEG), and the file size. The token cost follows the **pixels** (and the media resolution setting), not the bytes: our shipped PNGs are only 26–59 KB, and the JPEG we send is bigger, yet the bill is the same as for any 1024 × 768 image. Base64 is for a JSON body, for example a plain REST call: JSON can't carry raw bytes, and Base64 makes them about 33% bigger. With the Python SDK you pass raw bytes and it encodes them for you. (Lesson 4.1, Lab 4.1)
</details>

## 2. Upright first

Why must `ImageOps.exif_transpose(image)` run **before** the image is re-encoded? What goes wrong if you skip it, and which test catches it?

<details><summary>Answer</summary>

Phones often store a photo sideways and add an EXIF orientation tag that says "rotate to display". Re-encoding drops all EXIF, including that tag, so afterwards nobody knows the photo was sideways: the model gets a rotated rack and reads labels at 90°. `exif_transpose` applies the rotation to the pixels while the tag still exists. `test_prepare_image_turns_the_photo_upright_before_dropping_exif` sends a 200 × 100 photo with orientation 6 and expects 100 × 200. (Lesson 4.1, Lab 4.1)
</details>

## 3. Confidently wrong

`make demo-vision` prints `5/6 verdicts match labels.json`. rack-03 (TX/RX jumpers swapped) comes back `ok` at confidence 1.00. Your `check_rack` is correct. Why didn't the 0.6 threshold help, and what three things should a production system do about it?

<details><summary>Answer</summary>

The threshold only catches answers the model itself is **unsure** about. Confidence is the model's self-report, not a measured probability, and here it is sure and wrong. Valid JSON proves the shape, not the truth. So: (1) **evaluate** the model on labeled photos, as `make demo-vision` does, and track the score when the model or prompt changes; (2) **show the evidence**: the findings and the confidence, not just a green tick; (3) **keep a human in the loop**: a rack check is advice for the technician, never an automatic "done" in the work order. (Lesson 4.2, Lab 4.1)
</details>

## 4. Raw PCM and the WAV header

A teammate sends you raw PCM from a browser and your speech-to-text answers nonsense. Give the numbers that define our audio format, how many bytes one second takes, and what the WAV header adds. Why does `transcribe` check the header before calling STT?

<details><summary>Answer</summary>

16,000 samples per second (16 kHz), mono (1 channel), PCM16 (2 bytes per signed sample): 32,000 bytes per second. Raw PCM has no header, so nothing says which rate or sample size it uses; a browser records at 48 kHz, often stereo. A WAV file is the same samples with a 44-byte header that states the rate, channels and sample width (starting with `RIFF` and `WAVE`). `transcribe` reads it with `wav_info` and raises `BadAudioError` for anything but 16 kHz mono 16-bit **before** the paid call: a wrong-format clip would cost tokens and return nonsense. (Lesson 4.3, Lab 4.2)
</details>

## 5. "TX-Lite is amber"

The noisy clip says "the TX light is amber". Recorded STT heard "the TX-Lite is amber", yet the answer was right. Why? And why does the voice reply send the `transcript` back to the phone?

<details><summary>Answer</summary>

Retrieval didn't depend on that one word: "lightning storm", "coverage dropped" and "amber" still found RX-200 §5.2 (low transmit power), so Gemini answered from the right section. But STT can be wrong in ways that matter (a model number, a torque value), so the reply includes the `Transcript` object (`text`, `durationSeconds`, `sha256`, `provider`, `warnings`): the app can show "We heard: ..." and the technician can ask again. When nothing usable is heard, `answer` is `null` and no tokens are spent on `/diagnose`. (Lesson 4.3, Lab 4.2)
</details>

## 6. What a hit really is

A paraphrase gets `X-Cache: hit-semantic`, `X-Cache-Distance: 0.0188`, `X-Cache-Saved-Tokens: 1832`. What happened inside, what does the response body say about cost, and why does the response also carry the warning `cache: reused the answer to a similar question (distance 0.019)`?

<details><summary>Answer</summary>

The exact key missed (different words). The question's embedding then went into a KNN 1 search inside the TAG filter for this tenant, index version, model, symptoms and vector space. The nearest cached question was 0.0188 away, below the 0.12 threshold, so its stored answer came back without running the chain. The body has a new `answerId` and `"usage": {"inputTokens": 0, "outputTokens": 0, "estCostUsd": 0.0, "cached": true}`; the header says the original cost 1,832 tokens. The server time drops from about 12 ms (recorded miss; about 1 s on live Gemini) to under 1 ms. The warning is there because the answer was written for **different words**: a semantic hit is a correctness decision, so we label it. (Lesson 4.4, Lab 4.3)
</details>

## 7. Why 0.12?

Why is `cache_semantic_threshold` 0.12, and not 0.05 or 0.25? What would each of those do?

<details><summary>Answer</summary>

It was measured on the shipped Gemini vectors: typed paraphrases are 0.009–0.019 apart, voice transcripts vs the typed question at most 0.076, the torque voice clip vs its typed twin 0.117 (same intent), and the two closest **different** golden questions 0.206. 0.12 sits in the gap. At 0.05, voice questions (up to 0.076) and the torque twin (0.117) would miss: safe, but fewer tokens saved. At 0.25, two different questions (0.206) would share an answer: a wrong, confident reply from the cache. A threshold is a trade-off between savings and correctness, so measure it on your own data. (Lesson 4.4)
</details>

## 8. Stale manuals, other tenants

Name the two things in every key and search filter that keep the cache safe across customers and over time. What happens after `make index ARGS=--full`, and what does `make cache-invalidate` add? Why does `invalidate` use `SCAN` and `UNLINK`, not `KEYS` and `DEL`?

<details><summary>Answer</summary>

The **tenant** (from `X-Tenant-ID`, validated so `acme:*` gets a 422) and the **source version** of the knowledge index. Re-indexing with changed rows bumps the version (1 → 2), so every lookup now builds `v2` keys and filters on `@version:{2}`: old entries are unreachable at once, without deleting anything. `make cache-invalidate` then frees the memory ("version 1: deleted 20 keys"); every entry also expires by its TTL (3600 s) anyway. `KEYS` reads every key in one blocking call and stalls Redis for all clients; `SCAN` walks with a cursor, a few hundred at a time. `UNLINK` frees the memory in the background, where `DEL` does it inline. (Lesson 4.4, Lab 4.3)
</details>
