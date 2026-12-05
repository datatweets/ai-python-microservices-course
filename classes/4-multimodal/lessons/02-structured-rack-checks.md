# Lesson 4.2: Structured rack checks and "cannot tell"

> **In this lesson** you'll turn a vision model's answer into a checked `RackCheck`, say "cannot tell" when the evidence is weak, and meet a photo the model gets confidently wrong.
> **Time:** 10 min read + 5 min try-it · **You need:** Lesson 4.1, and structured output from Class 3 (Lesson 3.1)

## Why this matters

A technician acts on our answer: they recable a rack or they leave. A free-text reply like "Looks mostly fine, maybe check the jumpers?" can't be tested, logged or shown as a clear status. We want a fixed shape (a verdict, findings, a confidence), and an honest "I can't tell" when the photo is blurry. And because a vision model can be wrong while sounding sure, we need to measure it, not trust it.

## The idea

### A checklist in the prompt, a schema for the answer

`RACK_CHECK_PROMPT` (given, in `app/services/vision.py`) gives the model four rules it can check in a photo:

1. RX-200: TX OUT goes to the duplexer's TX IN, RX IN to its RX OUT.
2. PX-50: RF OUT goes to the duplexer's TX IN.
3. The fan lead ends in a plug seated in J7.
4. Every chassis GND stud has a green/yellow ground strap to the rack ground bar.

Rules make the answer checkable: each finding should name a rule that's broken. The prompt also says: "Never guess: when unsure, say cannot_tell."

The model fills in `RackCheckAnswer` (given, in `app/models/multimodal.py`). This is **structured output** again, as in Class 3, but this time without LangChain: the given `GeminiVisionModel` sends the Pydantic model's JSON schema as `response_json_schema` and gets JSON text back.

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

The response is a `RackCheck`: the verdict, the findings, the confidence, plus `model`, `provider` (`recorded`, `fake` or `gemini`, as in Class 3) and `warnings`.

### What the model really said

The six photos in `data/images/` come with ground truth in `labels.json`. In the default `recorded` mode, you get real `gemini-3.5-flash-lite` answers, recorded once and looked up by the photo's sha256. `make demo-vision` compares them with the labels:

| Photo | Label | Gemini said | Confidence |
| --- | --- | --- | --- |
| rack-01 RX-200 | ok | ok | 1.00 |
| rack-02 PX-50 | ok | ok | 1.00 |
| **rack-03 RX-200, TX/RX swapped** | **miswired** | **ok** | **1.00** |
| rack-04 PX-50, fan unplugged | miswired | miswired: "plug is lying outside the J7 FAN socket" | 0.99 |
| rack-05 RX-200, no ground strap | miswired | miswired, two findings (see below) | 0.95 |
| rack-06 PX-50, blurry | cannot_tell | cannot_tell | 0.95 |

Five of six match. Two answers are worth a closer look.

**rack-03 is confidently wrong.** The jumpers are crossed, and the model says "ok" at confidence 1.00. We kept this recording on purpose. A model's **confidence** is a number it writes about itself, not a measured probability. Our 0.6 threshold catches unsure answers; it can't catch a sure wrong one. Three habits follow:

- **Evaluate.** Keep labeled photos and score the model on them (`make demo-vision`), as Class 3's eval did for answers.
- **Show the evidence.** Return the findings and the confidence, so the technician sees *why*, not just a green tick.
- **Keep a human in the loop.** A rack check is advice for the technician, never an automatic "done" in the work order.

**rack-05 thinks out loud.** Its first finding reads: "The TX jumper from the duplexer TX IN connects to TX OUT, but the RX jumper goes from RX OUT to RX IN correctly. Wait, looking closer, ... However, the GND stud on the Northwind RX-2 is completely ungrounded to the rack GND bar." That's 271 characters of self-correction under the wrong component. Its second finding is right: no ground strap. This is why `issue` allows up to 400 characters: with a tighter limit, the whole reply would fail validation and become `cannot_tell`, and we'd lose the right finding too. Every schema limit is a trade-off.

### Fake mode is "always right"

In `fake` mode (the tests), `FakeVisionModel` answers from `labels.json`: the label's verdict at confidence 0.95 (0.2 for the blurry photo), and `cannot_tell` for any photo it doesn't know. So the tests check **your code**, not the model.

> **Coming from C#:** Validating the model's JSON is like validating an untrusted request body: `RackCheckAnswer.model_validate_json(...)` is `JsonSerializer.Deserialize` plus DataAnnotations, and `Literal["ok", "miswired", "cannot_tell"]` acts like an enum.
> **Where it breaks:** Validation proves the **shape**, not the **truth**. rack-03's reply is perfectly valid JSON, and wrong.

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

1. Open `data/recordings/vision/ad0fec6c85d27e20425a814f.json` (rack-03). Find `response.content` and `response.usage`. How many input tokens did the photo and prompt cost?
2. Open `data/images/rack-03-rx200-txrx-swapped.png` and follow the two jumpers yourself. Could a technician glancing at a phone screen miss it too?
3. Add `{"verdict": "miswired", "findings": [{"component": "J7", "issue": "plug out", "severity": "high"}], "confidence": 0.7}` to the list. What comes back?

## Watch out

- **Trusting `confidence` as a probability.** It's the model's self-report. rack-03 says 1.00 and is wrong. Measure on labeled photos.
- **Catching the wrong exception.** `model_validate_json` raises pydantic's `ValidationError` for broken JSON too, not `json.JSONDecodeError`.
- **Dropping the model's warnings.** In recorded mode a miss adds `recording-miss: answered by fake model` to `reply.warnings`. Start your list from `reply.warnings`, then add yours.
- **Overwriting `confidence` with 0 on a low-confidence answer.** Keep the number; change only the verdict.

## Recap

- Rules in the prompt and a schema for the reply make a vision answer checkable.
- Our code turns invalid, unsure or evidence-free answers into `cannot_tell`, with a warning.
- "Cannot tell" is a useful answer; a confident guess is not.
- Vision models can be confidently wrong (rack-03): evaluate, show the evidence, keep a human in the loop.

**Next:** [Lab 4.1: `POST /api/v1/inspections/{id}/rack-check`](../labs/lab-4-1-rack-check/README.md)
