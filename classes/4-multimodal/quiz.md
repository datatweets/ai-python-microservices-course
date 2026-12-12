# Day 4 quiz: Add Photos, Voice, and Caching

> **Time:** 15–20 min · Eight questions on today's ideas. Answer each one first, then open the answer.

## 1. Bytes, Base64 and the bill

A technician uploads a 4000 × 3000 JPEG of 4 MB. `prepare_image` turns it into a 1024 × 768 JPEG. Name three things that changed. Does any of them lower the **token** cost on Gemini 3, and if not, what does? When would you send the image as Base64 instead of raw bytes?

## 2. Upright first

Why must `ImageOps.exif_transpose(image)` run **before** the image is re-encoded? What goes wrong if you skip it, and which test catches it?

## 3. Confidently wrong

With the course's first rack-check prompt (rule 3 ended "a coax on REF is usually the receive coax on the wrong jack"), the correctly wired rack-01 came back `miswired` at confidence 0.98: "the receive coax is plugged into the REF jack". Nothing was on REF. `check_rack` was correct. Why didn't the 0.6 threshold help, and what three things should a production system do about it?

## 4. Raw PCM and the WAV header

A teammate sends you raw PCM from a browser and your speech-to-text answers nonsense. Give the numbers that define our audio format, how many bytes one second takes, and what the WAV header adds. Why does `transcribe` check the header before calling STT?

## 5. "What's fixed it at other site?"

The noisy clip says "What fixed it at other sites?". Recorded STT heard "What's fixed it at other site?", yet the answer was right. Why? And why does the voice reply send the `transcript` back to the phone?

## 6. What a hit really is

A paraphrase gets `X-Cache: hit-semantic`, `X-Cache-Distance: 0.0156`, `X-Cache-Saved-Tokens: 2169`. What happened inside, what does the response body say about cost, and why does the response also carry the warning `cache: reused the answer to a similar question (distance 0.016)`?

## 7. Why 0.12?

Why is `cache_semantic_threshold` 0.12, and not 0.05 or 0.25? What would each of those do?

## 8. Stale manuals, other tenants

Name the two things in every key and search filter that keep the cache safe across customers and over time. What happens after `make index ARGS=--full`, and what does `make cache-invalidate` add? Why does `invalidate` use `SCAN` and `UNLINK`, not `KEYS` and `DEL`?

