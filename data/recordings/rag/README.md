# Recorded Gemini answers (Class 3 onward)

Real `gemini-3.5-flash-lite` answers to the 20 golden questions (`../../eval/golden.jsonl`)
and the 3 demo requests (`../../eval/demo-requests.jsonl`), recorded once by the trainer
with `make record` on 2026-11-28 (24 live calls; g03, g07 and g17 re-recorded the same day after the search tie-breaker changed their prompts, 3 more calls). `FIELDASSIST_LLM_PROVIDER=recorded`
(the default) replays them, so the course needs no API key and costs nothing.

Class 4 added 5 recordings (labels `voice-q01-fan-alarm` ... `voice-q06-...`; 5 live
calls on 2026-11-28): the `/diagnose` answers to the recorded voice transcripts in
`../../audio/transcripts.json`, exactly as the voice WebSocket asks them (no symptoms).
q02's transcript equals golden g05, so it reuses g05's recording.

Each `<key>.json` holds `key`, `model`, `label` (the case id), `recordedAt`, the model's
reply (`response.content`, the raw JSON text) with its real token counts
(`response.usage`), and the full rendered `prompt`, so you can see exactly what Gemini saw.

`key` = the first 24 hex characters of sha256("<model id>\n<rendered prompt>"). The
rendered prompt is every message's role and text: the system rules, the question, and
the Sources block (chunk ids, versions, sections, scores and text). Any change to the
prompt template, the retrieved chunks or their scores gives a new key: the replay
misses, the fake model answers, and the response warns `recording-miss: answered by
fake model`.

Known: g03 and g10 (6-step procedures) hit the 512-token output cap, so their JSON is
cut off. The pipeline reports `model-output-invalid` and declines. That is the expected,
safe behavior, and a useful example for the lesson on token caps.
