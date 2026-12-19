# Recorded Gemini answers (Day 3 onward)

Real `gemini-3.5-flash-lite` answers to the 20 golden questions (`../../eval/golden.jsonl`)
and the 3 demo requests (`../../eval/demo-requests.jsonl`), recorded by the trainer with
`make record` on 2026-12-19 against the SLR 5500 corpus (23 live calls). g09 was recorded
once more the same day: the first reply was right, but its step talked about which source
is newer, so the unsupported-claim guardrail dropped it. Live, g09 answers in most runs.
`FIELDASSIST_LLM_PROVIDER=recorded` (the default) replays them, so the course needs no API
key and costs nothing.

Day 4 adds 4 recordings (labels `voice-q01-fan-seated`, `voice-q02-ref-signal`,
`voice-q03-hot-cabinet`, `voice-q05-storm-noisy`; 4 live calls on 2026-12-19 with
`make record-multimodal STEP=rag` in `solutions/day-5`): the `/diagnose` answers to the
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
correctly from work orders, but the golden set expects the manual.

Why 2026-12-19: prompt rule 6 now asks for at least one step ("A question about one value
still gets one step"). Before, live answers to a value question such as g15 sometimes put
the answer in the summary with no step, so nothing was cited and the guardrails declined.
The output cap went from 512 to 1024 tokens: live answers reach about 500 (long citation
ids), and a cut-off reply can't be parsed. The longest recorded answer, g03, uses 481.

Averages over the 20 golden answers: 1975 input + 206 output = 2181 tokens, about
$0.0011 per request at $0.30 / $2.50 per million tokens. Live answers vary from run to
run (this model ignores the temperature setting), so a live `make eval` scores about
0.80 answerable, where these recordings score 0.87.
