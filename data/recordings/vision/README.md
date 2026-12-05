# Recorded rack checks (Class 4 onward)

Real `gemini-3.5-flash-lite` answers for the six photos in `../../images/`, recorded once
by the trainer on 2026-11-28 with `make record-multimodal STEP=vision` (12 live calls in
all: 6 for a first drawing, 6 after the fan connector was redrawn to be unambiguous).
`FIELDASSIST_LLM_PROVIDER=recorded` (the default) replays them.

`<key>.json` = the first 24 hex characters of the ORIGINAL file's sha256 (as in
`../../images/labels.json`). Each file holds `model`, `file`, `sha256`, `recordedAt` and
the model's reply (`response.content`, the raw JSON text, and `response.usage`: 776 to
818 input tokens per photo at media resolution MEDIUM).

What the model said: 5 of 6 verdicts match `labels.json`. It calls
`rack-03-rx200-txrx-swapped.png` **ok at confidence 1.00**: a real miss, kept on purpose
for the lesson. The photo is prepared by `prepare_image` (1024 px, JPEG, no EXIF) before
it is sent, so the recordings depend on the image, not on the prompt.
