# Lesson 1.4: First endpoints with FastAPI and Pydantic

> **In this lesson** you'll write a FastAPI endpoint with a strict Pydantic v2 model, read its validation errors, and find it in the generated OpenAPI.
> **Time:** 15 min read + 5 min try-it · **You need:** Lessons 1.1–1.3

## Why this matters

A technician's phone sends an `InspectionRequest`. If the site ID is mistyped or the time has no time zone, we must reject it *before* anything reaches the C# ACL. Pydantic checks every field from your type hints, and FastAPI turns failures into a 422 response. You write the rules once, and the OpenAPI contract for the C# team comes for free.

## The idea

**FastAPI** is a web framework where an endpoint is a typed `async def` function. **Pydantic** checks and converts data against a class's type hints. A **Pydantic model** is a class that extends `BaseModel`.

Each parameter of an endpoint function says where its value comes from:

| Parameter | Comes from | ASP.NET Core |
| --- | --- | --- |
| `body: InspectionRequest` (a model) | the JSON body | `[FromBody]` |
| `inspection_id: UUID` (in the path) | `/inspections/{inspection_id}` | `[FromRoute]` |
| `Annotated[str \| None, Header(alias="Idempotency-Key")]` | a request header | `[FromHeader(Name = "…")]` |
| `Annotated[Settings, Depends(get_settings)]` | a dependency (Lesson 1.5) | constructor injection |

Rules for a field go in its type hint. `Annotated[str, StringConstraints(pattern=…)]` adds a regex, like `[RegularExpression]`. A **validator** is a method marked `@field_validator("field")`. It runs after the built-in checks. If it raises `ValueError`, Pydantic reports a normal field error, with its message prefixed by `Value error, `.

> **Coming from C#:** A Pydantic model is a DTO with data annotations and `System.Text.Json` settings in one class. FastAPI validates it before your function runs, like `[ApiController]`.
> **Where it breaks:** Pydantic also *converts* values by default. The string `"41.5"` becomes the float `41.5`. And the default error body is FastAPI's own `{"detail": [...]}` shape, not ProblemDetails. You change that in Lab 1.4.

Our models extend `CamelModel` (in `app/models/common.py`). It writes camelCase JSON, accepts snake_case in Python code, and rejects unknown fields (`extra="forbid"`). So a stray `technicianName` is an error, not silently dropped.

## See it

A model with a regex rule and a validator:

```python
from typing import Annotated

from pydantic import BaseModel, StringConstraints, ValidationError, field_validator


class Reading(BaseModel):
    site_id: Annotated[str, StringConstraints(pattern=r"^SITE-\d{4}$")]
    tx_power_dbm: float

    @field_validator("tx_power_dbm")
    @classmethod
    def _plausible(cls, value: float) -> float:
        if not 0 <= value <= 60:
            raise ValueError("tx power must be 0-60 dBm")
        return value


print(Reading.model_validate({"site_id": "SITE-0042", "tx_power_dbm": "41.5"}))
try:
    Reading.model_validate({"site_id": "site-42", "tx_power_dbm": 99})
except ValidationError as exc:
    for err in exc.errors():
        print(err["loc"], err["msg"])
```

```text
site_id='SITE-0042' tx_power_dbm=41.5
('site_id',) String should match pattern '^SITE-\d{4}$'
('tx_power_dbm',) Value error, tx power must be 0-60 dBm
```

The same model as an endpoint, called in memory with FastAPI's `TestClient`:

```python
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel


class Reading(BaseModel):
    site_id: str
    tx_power_dbm: float


app = FastAPI()


@app.post("/readings", status_code=201)
async def add_reading(body: Reading) -> Reading:
    """FastAPI validated `body` before this line runs."""
    return body


client = TestClient(app)            # calls the app in memory, like WebApplicationFactory
ok = client.post("/readings", json={"site_id": "SITE-0042", "tx_power_dbm": 41.5})
bad = client.post("/readings", json={"site_id": "SITE-0042"})
print(ok.status_code, ok.json())
print(bad.status_code, bad.json()["detail"][0]["msg"], bad.json()["detail"][0]["loc"])
```

```text
201 {'site_id': 'SITE-0042', 'tx_power_dbm': 41.5}
422 Field required ['body', 'tx_power_dbm']
```

The return type hint (`-> Reading`) is the **response model**. FastAPI uses it to shape the JSON and to describe the response in OpenAPI.

### The real API, before your labs

Run `make run` in `start/`, then post the sample with mistakes. From the `start/` folder:

```bash
curl -s -X POST localhost:8000/api/v1/inspections \
  -H "Content-Type: application/json" -d @../../../data/samples/inspection-invalid.json
```

You get a 422 with one entry per mistake: eight of them. The first entry:

```json
{"detail": [{"type": "string_pattern_mismatch", "loc": ["body", "siteId"],
  "msg": "String should match pattern '^SITE-\\d{4}$'", "input": "site-42",
  "ctx": {"pattern": "^SITE-\\d{4}$"}}, ...]}
```

Post `inspection-valid.json` instead and you get `Internal Server Error` (500). The server log ends with `NotImplementedError: TODO(lab1.3): Register a work order and return the response.` That's the endpoint you write in Lab 1.3.

## Try it

1. Run the `Reading` model example. Then validate `"tx_power_dbm": "loud"`. You get `Input should be a valid number, unable to parse string as a number`.
2. With `make run` going, open <http://localhost:8000/docs>. Expand `POST /api/v1/inspections` and look at the **Schemas** section at the bottom of the page. Find the `siteId` pattern.
3. Open <http://localhost:8000/openapi.json> and search for `createInspection`. That's the name a generated C# client turns into `CreateInspectionAsync`.

## Watch out

- **A typo in the field name,** like `@field_validator("symptom")`. The app fails at import with `PydanticUserError: Decorators defined with incorrect fields`. Use the Python attribute name (`symptoms`, `observed_at`), not the camelCase alias.
- **A validator that returns nothing.** The field becomes `None`. Always `return value` (or the cleaned value).
- **Raising the wrong error in a validator.** Raise `ValueError` (or `AssertionError`) for a normal 422. Other exceptions become a 500.
- **A naive datetime.** `"2026-11-20T08:15:00"` has no time zone, so `AwareDatetime` rejects it. Send `Z` or `+01:00`.

## Recap

- A FastAPI endpoint is a typed `async def`. Parameters say where values come from.
- Pydantic models validate and convert data from type hints. Validators add custom rules with `ValueError`.
- Invalid input gets a 422 before your function runs. Today's default body is `{"detail": [...]}`; Lab 1.4 changes it to ProblemDetails.
- `/docs` and `/openapi.json` are generated from your code: the contract the C# team uses.

**Next:** [Lab 1.3: Inspection intake API](../labs/lab-1-3-intake-api/README.md), then [Lesson 1.5: Service contracts](05-service-contracts.md)
