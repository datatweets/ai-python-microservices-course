# Lesson 4.2: Structured rack checks and "cannot tell"

> **In this lesson** you'll turn a vision model's answer into a checked `RackCheck`, say "cannot tell" when the evidence is weak, and meet a photo the model gets confidently wrong.
> **Time:** 10 min read + 5 min try-it · **You need:** Lesson 4.1, and structured output from Day 3 (Lesson 3.1)

## Why this matters

A technician acts on our answer: they recable a rack or they leave. A free-text reply like "Looks mostly fine, maybe check the jumpers?" can't be tested, logged or shown as a clear status. We want a fixed shape (a verdict, findings, a confidence), and an honest "I can't tell" when the photo is blurry. And because a vision model can be wrong while sounding sure, we need to measure it, not trust it.

## The idea

### A checklist in the prompt, a schema for the answer

`RACK_CHECK_PROMPT` (given, in `app/services/vision.py`) gives the model four rules it can check in a photo of an SLR 5500's rear panel:

1. The Tx jack (N-type) has the transmit coax.
2. The Rx jack (BNC) has the receive coax. An empty Rx jack is a fault.
3. The REF jack (BNC, next to Rx) stays empty at this site. A coax on REF is a fault.
4. Ethernet port 1 has the network cable, and the AC inlet its power cord.

Rules make the answer checkable: each finding should name a rule that's broken. The prompt also says: "Never guess: when unsure, say cannot_tell."

The model fills in `RackCheckAnswer` (given, in `app/models/multimodal.py`). This is **structured output** again, as in Day 3, but this time without LangChain: the given `GeminiVisionModel` sends the Pydantic model's JSON schema as `response_json_schema` and gets JSON text back.

```text
verdict     "ok" | "miswired" | "cannot_tell"
findings    at most 5 of {component (<= 80 chars), issue (<= 400 chars), severity low|medium|high}
confidence  0..1, how sure the model says it is
```

### Our code decides, not the model

`check_rack` (Lab 4.1) reads the reply and applies three rules of its own. Each one turns a doubtful answer into `cannot_tell` and adds a warning that says why:

| The model said | We return | Warning |
| --- | --- | --- |
| JSON that doesn't fit the schema | `cannot_tell`, confidence 0 | `model-output-invalid: the reply did not match RackCheckAnswer` |
| `ok` or `miswired` below `vision_min_confidence` (0.6) | `cannot_tell` | `low-confidence: the model said ok at 0.40` |
| `miswired` with no findings | `cannot_tell` | `no-findings: the model said miswired but named no fault` |

**"Cannot tell" is a real answer.** It tells the technician to take a better photo or check by hand. A guess that looks like a verdict is worse than no verdict.

The response is a `RackCheck`: the verdict, the findings, the confidence, plus `model`, `provider` (`recorded`, `fake` or `gemini`, as in Day 3) and `warnings`.

### What the model really said

The four photos in `data/images/` come with ground truth in `labels.json`. They were made with an image model from a real photo of the SLR 5500 rear panel, so the jacks and their labels are real. In the default `recorded` mode, you get real `gemini-3.5-flash-lite` answers, recorded once and looked up by the photo's sha256. `make demo-vision` compares them with the labels:

| Photo | Label | Gemini said | Confidence |
| --- | --- | --- | --- |
| rack-01, correct wiring | ok | ok | 0.95 |
| rack-02, receive coax on REF | miswired | miswired: "the receive coax is incorrectly plugged into the REF jack instead of the Rx jack" | 0.98 |
| rack-03, Rx jack empty | miswired | miswired: "the receive coax is not plugged into the Rx jack" | 0.95 |
| rack-04, blurry | cannot_tell | cannot_tell | 0.95 |

All four match. That's the prompt you have now. The first prompt we wrote was different, and the difference is the lesson.

**A hint in the prompt became the answer.** Rule 3 used to end with a helpful-sounding hint: "a coax on REF is usually the receive coax on the wrong jack". With that hint, the model looked at the correctly wired rack-01 and reported exactly that fault, at confidence **0.98**. Nothing was on REF. We took the hint out, recorded again, and rack-01 came back "ok". Two things to learn:

- **A model's confidence is a number it writes about itself,** not a measured probability. Our 0.6 threshold catches unsure answers; it can't catch a sure wrong one.
- **Prompt wording can lead the model.** Describe what to check, not what you expect to find.

Three habits follow:

- **Evaluate.** Keep labeled photos and score the model on them (`make demo-vision`), as Day 3's eval did for answers. Re-run it after every prompt change.
- **Show the evidence.** Return the findings and the confidence, so the technician sees *why*, not just a green tick.
- **Keep a human in the loop.** A rack check is advice for the technician, never an automatic "done" in the work order.

### Fake mode is "always right"

In `fake` mode (the tests), `FakeVisionModel` answers from `labels.json`: the label's verdict at confidence 0.95 (0.2 for the blurry photo), and `cannot_tell` for any photo it doesn't know. So the tests check **your code**, not the model.

> **Coming from C#:** Validating the model's JSON is like validating an untrusted request body: `RackCheckAnswer.model_validate_json(...)` is `JsonSerializer.Deserialize` plus DataAnnotations, and `Literal["ok", "miswired", "cannot_tell"]` acts like an enum.
> **Where it breaks:** Validation proves the **shape**, not the **truth**. The hinted reply for rack-01 was perfectly valid JSON, and wrong.

## See it

After Lab 4.1, Step 3, run this as `scratch.py` in `start/`. `ScriptedVisionModel` (from the tests) always gives the reply you hand it:

```python
from app.services.vision import check_rack, prepare_image
from tests.fakes import ScriptedVisionModel, make_png

img = prepare_image(make_png(64, 48))
replies = [
    {"verdict": "ok", "findings": [], "confidence": 0.4},
    {"verdict": "miswired", "findings": [], "confidence": 0.95},
    '{"verdict": "ok", "findi',
]
for reply in replies:
    result = check_rack(img, ScriptedVisionModel(reply))
    print(result.verdict, result.confidence, result.warnings)
```

```text
cannot_tell 0.4 ['low-confidence: the model said ok at 0.40']
cannot_tell 0.95 ['no-findings: the model said miswired but named no fault']
cannot_tell 0.0 ['model-output-invalid: the reply did not match RackCheckAnswer']
```

Three doubtful answers, three honest `cannot_tell`s, and each warning says why. The confidence stays what the model said, so a log reader can see it.

## Try it

1. Open `data/recordings/vision/1415e32f0e97f52c2cbfc349.json` (rack-02). Find `response.content` and `response.usage`. How many input tokens did the photo and prompt cost?
2. Open `data/images/rack-02-slr5500-rx-on-ref.jpg` and find the two BNC jacks, Rx and REF. Could a technician glancing at a phone screen miss which one the coax is on?
3. Add `{"verdict": "miswired", "findings": [{"component": "Rx jack", "issue": "empty", "severity": "high"}], "confidence": 0.7}` to the list. What comes back?

## Watch out

- **Trusting `confidence` as a probability.** It's the model's self-report. The hinted rack-01 answer said 0.98 and was wrong. Measure on labeled photos.
- **Catching the wrong exception.** `model_validate_json` raises pydantic's `ValidationError` for broken JSON too, not `json.JSONDecodeError`.
- **Dropping the model's warnings.** In recorded mode a miss adds `recording-miss: answered by fake model` to `reply.warnings`. Start your list from `reply.warnings`, then add yours.
- **Overwriting `confidence` with 0 on a low-confidence answer.** Keep the number; change only the verdict.

## Recap

- Rules in the prompt and a schema for the reply make a vision answer checkable.
- Our code turns invalid, unsure or evidence-free answers into `cannot_tell`, with a warning.
- "Cannot tell" is a useful answer; a confident guess is not.
- Vision models can be confidently wrong, and a hint in the prompt can lead them: evaluate, show the evidence, keep a human in the loop.

**Next:** [Lab 4.1: `POST /api/v1/inspections/{id}/rack-check`](../labs/lab-4-1-rack-check/README.md)
