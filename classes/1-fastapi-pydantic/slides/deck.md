---
marp: true
theme: fielddx
paginate: true
footer: "Class 1 · Modern Python Backend (FastAPI & Pydantic)"
---

<!-- _class: title -->
<!-- _paginate: false -->

# Modern Python Backend

FastAPI & Pydantic for C# engineers
Class 1 of 5 · AI-Enabled Python Microservices

---

<!-- _class: divider -->

# Welcome

09:00–09:15 · the story, the five classes, a code tour

---

## A technician at a radio-site rack

- RX-200 shows a fan alarm
- Tx power is low
- They send an **inspection** from a phone
- Maybe a rack photo, maybe a voice question
- We check it, prioritize it, open a work order

---

## What runs where

```text
Technician app ──JSON, photo, voice──▶ Python API (FastAPI)
                                         │
                       work orders ──────┴──▶ C# ACL (ASP.NET Core)
```

- Our service is **stateless**: it stores nothing
- The C# **ACL** owns work orders
- Today the ACL is a mock in Docker

---

## Five classes, one app

| # | Class | Adds |
| --- | --- | --- |
| 1 | FastAPI & Pydantic | intake, errors, ACL calls, media |
| 2 | Vector search | manuals in PGVector |
| 3 | LangChain RAG | chunking, cited answers, safe "don't know" |
| 4 | Multimodal | photos, speech, Redis cache |
| 5 | Testing | container tests, CI, end-to-end run |

---

## By 17:00 you can…

- Run a Python project with `uv` and `make`
- Explain asyncio vs the thread pool
- Validate requests with Pydantic v2
- Return ProblemDetails with correlation IDs
- Call the C# ACL safely
- Accept uploads and stream audio

---

## Today's plan

| Block | Lab |
| --- | --- |
| Python for C# engineers | 1.1 warm-up |
| Async Python | 1.2 async drills |
| FastAPI & Pydantic | 1.3 intake API |
| Contracts & the C# ACL | 1.4 ACL contracts |
| Binary & streaming I/O | 1.5 media |

---

<!-- _class: divider -->

# Python for C# engineers

09:15–10:30 · Lessons 1.1 and 1.2 · Lab 1.1

---

## Four tools, one job each

| Tool | Job | .NET |
| --- | --- | --- |
| Dev Container | same setup for all | build agent image |
| `uv` | packages and `.venv` | `dotnet` + NuGet |
| `make` | short commands | build scripts |
| `pytest` | tests and progress | `dotnet test` |

---

## The four commands you need

```bash
make setup      # uv sync
make run        # API on :8000, /docs
make check      # every test + progress
make lab N=3    # only Lab 1.3
```

`make help` lists the rest

---

## The project, mapped to ASP.NET Core

| Python | ASP.NET Core |
| --- | --- |
| `app/main.py` | `Program.cs` |
| `app/config.py` | `IOptions<T>` |
| `app/api/` | controllers |
| `app/errors.py` | `UseExceptionHandler()` |
| `app/middleware.py` | `app.Use(...)` |
| `tests/conftest.py` | `WebApplicationFactory` |

---

## Your work is marked in the code

```python
def parse_firmware(version: str) -> tuple[int, int, int]:
    # TODO(lab1.1): Split on "." and return three ints.
    raise NotImplementedError("TODO(lab1.1): ...")
```

```text
NOT DONE YET → TODO(lab1.1): Split on '.' and return three ints.
```

---

## Your first green check

```bash
uv run pytest tests/test_smoke.py
```

```text
tests/test_smoke.py ....                     [100%]
4 passed in 0.02s
```

- App imports, `/health/live` and `/docs` answer
- Lab tests are red: that's expected

---

## Strings, tuples, exceptions

```python
prefix, code = "NW-7Q2K9P4M".split("-")
print(prefix, code)        # NW 7Q2K9P4M
int("x")                   # ValueError
```

<div class="bridge">

`split` is `Split`, and unpacking is deconstruction

</div>

---

## Comprehensions replace most LINQ

```python
clean = [s.strip().lower() for s in raw if s.strip()]
unique = list(dict.fromkeys(clean))   # ordered Distinct()
```

- `[f(x) for x in xs if ok(x)]`
- `Where` then `Select`, written backward

---

## Counting with `Counter`

```python
from collections import Counter

counts = Counter(["RX-200", "PX-50", "RX-200"])
dict(counts)     # {'RX-200': 2, 'PX-50': 1}
```

<div class="bridge">

`GroupBy(...).ToDictionary(g => g.Key, g => g.Count())`

</div>

---

## Records: frozen dataclasses

```python
@dataclass(frozen=True)
class Reading:
    site_id: str
    tx_power_dbm: float

    @property
    def is_low(self) -> bool:
        return self.tx_power_dbm < 40.0
```

`@property` is a get-only property

---

## Wrap errors, keep the cause

```python
try:
    text = path.read_text(encoding="utf-8")
except FileNotFoundError as exc:
    raise SiteConfigError(f"No config at {path}") from exc
```

<div class="bridge">

`from exc` is passing `innerException`

</div>

---

<!-- _class: lab -->

# Lab 1.1: Python warm-up

**Goal:** six small helpers for field data
**Check:** `make lab N=1` → `✔ Lab 1.1   13/13 passing`
**Time:** 35 min

---

<!-- _class: divider -->

# Break

10:30–10:45

---

<!-- _class: divider -->

# Async Python

10:45–11:30 · Lesson 1.3 · Lab 1.2

---

## Why async matters here

- We mostly wait: ACL, uploads, later Gemini
- Async overlaps those waits
- One process serves many technicians

---

## One thread, one event loop

- The **event loop** runs one coroutine at a time
- It switches only at an `await`
- No `await`, no switching

<div class="bridge">

.NET uses a thread pool. asyncio has one thread.

</div>

---

## The mapping

| .NET | asyncio |
| --- | --- |
| `Task.WhenAll(a, b)` | `asyncio.gather(a, b)` |
| `CancelAfter(...)` | `asyncio.timeout(2)` |
| `Task.Run(...)` | `asyncio.to_thread(f, x)` |
| `SemaphoreSlim(5)` | `asyncio.Semaphore(5)` |
| `Task.Delay(500)` | `asyncio.sleep(0.5)` |

---

## gather and timeout

```python
async def main() -> None:
    print(await asyncio.gather(ping("SITE-0042", 0.3),
                               ping("SITE-0017", 0.3)))
    try:
        async with asyncio.timeout(0.1):
            await ping("SITE-0099", 1.0)
    except TimeoutError:
        print("SITE-0099 timed out")
```

Total: 0.4 s, not 1.6 s (1.6 s with `time.sleep`)

---

## Demo: a blocking call

```bash
uv run python -m drills.blocking_demo
```

```text
await asyncio.sleep (good)          0.50s, 5 ticks
time.sleep inside async (BAD)       0.50s, 1 ticks
asyncio.to_thread(time.sleep) (fix) 0.61s, 6 ticks
```

<span class="warn">One blocking call freezes every request</span>

---

<!-- _class: lab -->

# Lab 1.2: Async drills

**Goal:** gather, timeout, to_thread, semaphore
**Check:** `make lab N=2` → `✔ Lab 1.2   7/7 passing`
**Time:** 25 min

---

<!-- _class: divider -->

# FastAPI & Pydantic

11:30–12:30 · Lesson 1.4 · Lab 1.3

---

## An endpoint is a typed function

```python
@router.post("", status_code=201)
async def create_inspection(
    body: InspectionRequest,
    acl: Annotated[AclClientProtocol, Depends(get_acl_client)],
    idempotency_key: Annotated[str | None,
                               Header(alias="Idempotency-Key")] = None,
) -> InspectionResponse:
    ...
```

---

## Rules live in type hints

```python
SiteId = Annotated[str, StringConstraints(pattern=r"^SITE-\d{4}$")]

class InspectionRequest(CamelModel):
    site_id: SiteId
    severity: Severity
    observed_at: AwareDatetime
    symptoms: Annotated[list[Symptom], Field(min_length=1)]
```

<div class="bridge">

`Annotated` constraints are data annotations

</div>

---

## Validators add custom rules

```python
@field_validator("observed_at")
@classmethod
def _not_in_future(cls, value: datetime) -> datetime:
    return ensure_not_in_future(value)
```

- Raise `ValueError` → a normal 422
- Message gets a `Value error, ` prefix

---

## CamelModel: snake_case in, camelCase out

```python
unit = Equipment.model_validate(
    {"model": "RX-200", "serialNumber": "NW-7Q2K9P4M",
     "firmwareVersion": "4.2.1"})
unit.serial_number         # 'NW-7Q2K9P4M'
unit.model_dump_json()     # {"model":"RX-200","serialNumber":...}
```

- Unknown fields are rejected: `extra="forbid"`

---

## Invalid input never runs your code

```text
POST inspection-invalid.json → 422
{"detail": [{"type": "string_pattern_mismatch",
             "loc": ["body", "siteId"], ...}, ... 8 errors]}
```

- FastAPI's default shape, for now
- Lab 1.4 turns it into ProblemDetails

---

## Priority rules

| Severity | Priority |
| --- | --- |
| critical | P1 |
| high | P2 |
| medium | P3 |
| low | P4 |

Up one level for smoke, burning, sparking

---

<!-- _class: lab -->

# Lab 1.3: Inspection intake API

**Goal:** validate, prioritize, register a work order
**Check:** `make lab N=3` → `✔ Lab 1.3   15/15 passing`
**Time:** 40 min

---

<!-- _class: divider -->

# Lunch

12:30–13:30 · then Lab 1.3 wrap-up until 13:45

---

<!-- _class: divider -->

# Contracts & the C# ACL

13:45–15:15 · Lessons 1.5 and 1.6 · demo · Lab 1.4

---

## One error shape: ProblemDetails

```json
{"type": "https://fielddx.example/problems/validation-error",
 "title": "Your request has invalid fields", "status": 422,
 "detail": "8 fields failed validation",
 "instance": "/api/v1/inspections", "correlationId": "bad-1",
 "errors": [{"field": "siteId", "message": "..."}]}
```

<div class="bridge">

Same shape as `Results.Problem()`

</div>

---

## Raise a type, map it once

| Exception | Status |
| --- | --- |
| validation failure | 422 |
| `UnknownSiteError` | 422 |
| `PayloadTooLargeError` | 413 |
| `UnsupportedMediaTypeError` | 415 |
| `UpstreamUnavailableError` | 503 |
| anything else | 500 |

---

## `Depends` is injection per parameter

```python
@app.get("/greet")
async def greet(greeting: Annotated[str, Depends(get_greeting)]):
    return {"greeting": greeting}

app.dependency_overrides[get_greeting] = lambda: "test fake"
```

<div class="bridge">

`dependency_overrides` is `ConfigureTestServices`

</div>

---

## Correlation IDs

- Read `X-Correlation-ID`, or make a UUID
- Echo it in the response
- Stamp it on every log line
- Send it to the ACL

```text
{"correlationId": "bad-1", "method": "POST", "status": 422, ...}
```

---

## Five rules for calling the ACL

1. Always set a timeout
2. Retry only 502/503/504 and transport errors
3. Send an idempotency key
4. Pass the correlation ID
5. Log every retry and the give-up

---

## tenacity is Polly

```python
retrying = AsyncRetrying(
    stop=stop_after_attempt(3),
    wait=wait_exponential_jitter(multiplier=0.2, jitter=0.2),
    retry=retry_if_exception_type(RETRYABLE_ERRORS),
    reraise=True,
    before_sleep=log_retry,      # Polly's OnRetry
)
await retrying(self._post_work_order, req, ...)
```

---

## Idempotency: same key, same result

```text
demo-key-1 → df9a59d6-a37f-580b-8c16-4e78fad25633
demo-key-1 → df9a59d6-a37f-580b-8c16-4e78fad25633
```

- `uuid5(namespace, key)` for our ID
- The ACL replays the same work order
- Every retry reuses the key

---

## Demo: a C# client from our contract

- `make openapi` writes `openapi.json`
- NSwag generates `FieldDxClient`
- `CreateInspectionAsync(...)` calls our API
- 422 arrives as `ApiException<ProblemDetails>`

---

<!-- _class: lab -->

# Lab 1.4: ACL contracts

**Goal:** correlation IDs, ProblemDetails, safe ACL calls
**Check:** `make lab N=4` → `✔ Lab 1.4   14/14 passing`
**Time:** 45 min

---

## Trainer demo: retries live (watch along)

```text
curl ... -H "X-Mock-Fail-Times: 2"   → 201

ACL attempt 1/3 failed (503 Service Unavailable);
    retrying in 0.27s correlation_id=demo-chaos-1
ACL attempt 2/3 failed (503 Service Unavailable);
    retrying in 0.44s correlation_id=demo-chaos-1
```

Three terminals: API, `make acl-logs`, curl · chaos headers work in dev only

---

<!-- _class: divider -->

# Break

15:15–15:30

---

<!-- _class: divider -->

# Binary & streaming I/O

15:30–16:30 · Lesson 1.7 · Lab 1.5

---

## Multipart vs Base64

| | Multipart | Base64 in JSON |
| --- | --- | --- |
| Size | 32,285 bytes | 43,048 bytes (1.33×) |
| Memory | chunks | whole string |
| C# | `IFormFile` | `Convert.FromBase64String` |

Multipart is our main path

---

## Trust bytes, not labels

```text
rack-photo.png         b'\x89PNG\r\n\x1a\n'
not-really-a-png.png   b'This is '
```

- Wrong magic bytes → 415
- Over 5 MB → 413, checked while reading
- Decode images in `to_thread`

---

## The audio WebSocket

- Binary PCM16 frames, ≤ 32,000 bytes each
- Ack after every frame, `seq` from 1
- `{"type":"end"}` → `complete`, close 1000
- Too big → `too_large`, close 1009
- Bad text → `bad_message`, close 1003

---

## Acks are backpressure

```text
<- {"type":"ack","seq":1,"bytesReceived":16000}
...
<- {"type":"complete","totalBytes":291658,
    "durationSeconds":9.11, ...}
```

- `durationSeconds` = bytes ÷ 32,000

---

## SSE, WebSocket or WebRTC?

| | Direction | Good for |
| --- | --- | --- |
| SSE | server → client | streaming answers (Class 3) |
| WebSocket | both ways | audio chunks + acks (today) |
| WebRTC | peer to peer | live calls (Class 4) |

---

## Async helps when you wait

| Run | ×1 | ×20 |
| --- | --- | --- |
| fast localhost (CPU-bound) | ~600–700 req/s | ~400–520 req/s |
| slow uplink (I/O-bound) | ~5.7 req/s | ~110 req/s |

Not when you compute · Lab 1.5 stretch

---

<!-- _class: lab -->

# Lab 1.5: Image upload and audio

**Goal:** safe photo upload, audio over a WebSocket
**Check:** `make lab N=5` → `✔ Lab 1.5   12/12 passing`
**Time:** 40 min

---

<!-- _class: divider -->

# Final demo and wrap-up

16:30–17:00 · all green, full flow, quiz

---

## Show it works

```bash
make check                          # all five labs ✔
make acl-up
FIELDASSIST_ACL_MODE=http make run
curl ... inspection-valid.json      # 201 + workOrderId
uv run pytest -m integration        # 5 passed
```

Trainer: retries live again, with `X-Mock-Fail-Times: 2`

---

## What you built today

- Validated intake with Pydantic v2
- Priorities and stable inspection IDs
- ProblemDetails and correlation IDs
- Safe retries against the C# ACL
- Photo upload and audio streaming

---

## Next steps

- Take the [quiz](../quiz.md)
- `git pull` tonight for `solution/`
- Class 2: search the manuals with PGVector
- Questions: ask now, or in the class chat
