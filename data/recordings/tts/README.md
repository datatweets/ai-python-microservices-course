# Recorded spoken answers (Day 4 onward)

Real `gemini-3.8-flash-lite-tts` speech (voice `Kore`, `api_version="v1beta"`), recorded
by the trainer on 2026-12-12 with `make record-multimodal STEP=tts` (8 live calls: one
answer for each of the six voice clips and the "could not hear you" reply; the decline
sentence timed out once and was asked again). The model returns 24 kHz mono PCM16; the
files are WAV.

`index.json` lists every file: `key`, `label`, `model`, `voice`, `text` (exactly what was
spoken, after the 40-word cap) and `file`. `key` = the first 24 hex characters of
sha256("<model>\n<voice>\n<text>"). Recorded mode plays the file whose key matches the
sentence; any other sentence gets the fake sine tone (warning `tts-recording-miss`).
