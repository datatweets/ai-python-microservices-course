# Recorded rack checks (Day 4 onward)

Real `gemini-3.5-flash-lite` answers for the four SLR 5500 photos in `../../images/`,
recorded by the trainer on 2026-12-12 with `make record-multimodal STEP=vision` (8 live
calls in all: 4 with a first prompt, 4 after a leading hint was taken out of it; see
below). `FIELDASSIST_LLM_PROVIDER=recorded` (the default) replays them.

`<key>.json` = the first 24 hex characters of the ORIGINAL file's sha256 (as in
`../../images/labels.json`). Each file holds `model`, `file`, `sha256`, `recordedAt` and
the model's reply (`response.content`, the raw JSON text, and `response.usage`).

What the model said: all 4 verdicts match `labels.json`. The first prompt's rule 3 ended
"a coax on REF is usually the receive coax on the wrong jack". With that hint, the model
reported exactly that fault on the correctly wired rack-01, at confidence 0.98. Without
it, rack-01 is "ok". The photo is prepared by `prepare_image` (1024 px, JPEG, no EXIF)
before it is sent; the recordings are keyed by the image, not the prompt, so a prompt
change needs `--overwrite`.
