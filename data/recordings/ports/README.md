# Recorded port observations (Day 5 capstone)

Real `gemini-3.5-flash-lite` observations of the four SLR 5500 photos in `../../images/`
(what is plugged into each rear-panel port), recorded by the trainer on 2026-12-12 with
`make record-multimodal STEP=ports` in `solutions/day-5` (4 live calls), at media
resolution HIGH. Each `<key>.json` is keyed by (model, exact prompt, original image
sha256), so a changed prompt or wiring spec needs new recordings.

What the model saw: which ports have a cable and which are empty is right on all four
photos, and rack-04 is "not readable". One description is wrong: the BNC coax on
rack-02's REF jack is called "N-type". Lab 5.3 keeps that visible with an `xfail`.

Day 5 (the guided project) adds nine recordings: the harder photos in `../../images/harder/` (the rack test
set, `../../eval/rack_photos.json`), recorded on 2026-12-19 with
`make record-multimodal STEP=ports` in `solutions/day-5-v2` (9 live calls). They keep the
model's real mistakes: a missed fault on the tilted and the tiny photo, and ports it
couldn't see called "empty" on rack-08.
