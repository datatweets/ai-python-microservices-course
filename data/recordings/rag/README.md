# Recorded Gemini answers (Day 3 onward)

Real `gemini-3.5-flash-lite` answers to the 20 golden questions (`../../eval/golden.jsonl`)
and the 3 demo requests (`../../eval/demo-requests.jsonl`), recorded by the trainer with
`make record` on 2026-12-12 against the SLR 5500 corpus (23 live calls; g03 and d02
re-recorded the same day after their wording changed, 2 more calls).
`FIELDASSIST_LLM_PROVIDER=recorded` (the default) replays them, so the course needs no API
key and costs nothing.

Day 4 added 4 recordings (labels `voice-q01-fan-seated`, `voice-q02-ref-signal`,
`voice-q03-hot-cabinet`, `voice-q05-storm-noisy`; 4 live calls on 2026-12-12 with
`make record-multimodal STEP=rag` in `solutions/day-4`): the `/diagnose` answers to the
recorded voice transcripts in `../../audio/transcripts.json`, exactly as the voice
WebSocket asks them (no symptoms). q04's and q06's transcripts equal golden g15 and g17
word for word, so they reuse those recordings.

Each `<key>.json` holds `key`, `model`, `label` (the case id), `recordedAt`, the model's
reply (`response.content`, the raw JSON text) with its real token counts
(`response.usage`), and the full rendered `prompt`, so you can see exactly what Gemini saw.

`key` = the first 24 hex characters of sha256("<model id>\n<rendered prompt>"). The
rendered prompt is every message's role and text: the system rules, the question, and
the Sources block (chunk ids, versions, sections, scores and text). Any change to the
prompt template, the retrieved chunks or their scores gives a new key: the replay
misses, the fake model answers, and the response warns `recording-miss: answered by
fake model`.

Known: two answerable questions miss. g07 (13.6 V from the Aux connector) declines,
because the Aux table piece with pin 20 isn't retrieved. g10 (after a modem swap) answers
correctly from work orders, but the golden set expects the manual. No answer hits the
512-token output cap; the longest, g12, uses 467 output tokens.
