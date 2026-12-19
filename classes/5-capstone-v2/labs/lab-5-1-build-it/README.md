# Lab 5.1: Build it

**Goal:** grow the given one-port check into a whole-rack check: one model call, every port of the wiring spec, one verdict for the rack · **Time:** 45 min · **Files you'll edit:** `app/services/connections.py`, `app/api/connections.py`

## What you'll build

`POST /api/v1/inspections/{id}/verify-rack`: a photo in, every port checked against the approved wiring spec out.

```json
{"verdict": "possible_mismatch", "mismatchedPorts": ["Rx", "REF"],
 "checks": [{"port": "Rx", "verdict": "possible_mismatch", "expected": "receive coax (RG-58) with a BNC plug, ...",
             "observed": "nothing", "reason": "Nothing is plugged into Rx; the spec says: ...",
             "citation": {"id": "slr5500-wiring-v1.0#rx", ...}}, "... six more ports ..."],
 "provider": "recorded"}
```

The model already reports what it sees at every port in one call (`look_at_rack`). Deciding each port is plain Python (`compare_connection`): exact, free, and the same on every run. So the whole rack costs one model call, the same as one port.

> **Coming from C#:** it's like keeping business rules out of a deserializer. The model is the parser that turns pixels into data (`PortObservations`); the rules live in plain methods you can unit test. Where the comparison breaks: this parser can misread its input, so "I'm not sure" (`need_clearer_photo`) is its own outcome.

## Before you start

- [ ] Read `verify_connection` in `app/api/connections.py`: it does all of this for one port.
- [ ] Read `compare_connection` in `app/services/connections.py`, and `PortCheck` and `RackVerification` in `app/models/connections.py`.

## Steps

### <img src="../../../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 1: One check per port

Find `TODO(lab5.1): One PortCheck per row of the spec.` Loop over `spec.rules`. For each rule: `verdict, observed, reason = compare_connection(rule, observations)`, then a `PortCheck` with the port, the verdict, `rule.expected`, the observed value, the reason, `spec.citation(rule)` and the box.

<details><summary><img src="../../../assets/marks/hint.svg" width="16" height="16" alt="" align="absmiddle"> Hint</summary>

The box is `pixel_box(find_box(observations, rule.port), img)`, as in `verify_connection`. Keep the spec's order: the technician reads the ports in the order of the rear panel.
</details>

<img src="../../../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> Check: `uv run pytest -m lab5_1 -k one_check` → `1 passed`

### <img src="../../../assets/marks/build.svg" width="20" height="20" alt="" align="absmiddle"> Step 2: One verdict for the rack

Find `TODO(lab5.1): One verdict for the whole rack.` A mismatch anywhere wins, then any doubt (or no ports at all), and only then `match`.

<img src="../../../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> Check: `uv run pytest -m lab5_1 -k whole_rack` → `5 passed`

### <img src="../../../assets/marks/together.svg" width="20" height="20" alt="" align="absmiddle"> Step 3: The endpoint

The trainer writes `verify_rack` on the projector, from its TODO's numbered comments: no spec → 422; the upload checks (413, 415); `prepare_image` and `look_at_rack` on a worker thread; then your two functions, the mismatched ports and one log line.

<img src="../../../assets/marks/done.svg" width="16" height="16" alt="" align="absmiddle"> Check: `make lab N=1` → `✔ Lab 5.1   8/8 passing`

### <img src="../../../assets/marks/try.svg" width="20" height="20" alt="" align="absmiddle"> Step 4: Every port of a photo

With `make run` going, open <http://localhost:8000/docs>, find **verify-rack**, and upload `data/images/rack-02-slr5500-rx-on-ref.jpg` with model `SLR5500`. One upload, seven checks: Rx and REF don't match the spec.

## Check your work

- [ ] `make lab N=1` → `✔ Lab 5.1   8/8 passing`
- [ ] One `verify-rack` call in Swagger, with 7 checks.

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `assert ['REF', 'Rx'] == ['Rx', 'REF']` | Ports in the wrong order | Loop over `spec.rules`, in order |
| `Each check cites its own row` | One citation for every port | `spec.citation(rule)` inside the loop |
| `assert 'need_clearer_photo' == 'possible_mismatch'` | Doubt checked before mismatch | Check `possible_mismatch` first |
| `500` with `NotImplementedError` from `/verify-rack` | Step 3 isn't done yet | Do it with the trainer |
| `A request we can't answer must never cost a model call` | The upload is checked after the model call | Check the upload before `look_at_rack` |
