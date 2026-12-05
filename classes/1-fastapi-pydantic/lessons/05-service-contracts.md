# Lesson 1.5: Service contracts: ProblemDetails, `Depends`, Settings and correlation IDs

> **In this lesson** you'll see how our service reports errors in one standard shape, gets its settings and clients by injection, and tags every request with a correlation ID.
> **Time:** 15 min read + 5 min try-it · **You need:** Lesson 1.4 and Lab 1.3

## Why this matters

The C# team calls our API and reads our logs. If every error has the same shape, their client code handles it in one place. If every request carries a correlation ID, a support engineer can follow one technician's inspection through our logs *and* the ACL's logs. And if settings and the ACL client arrive by injection, tests can swap in fakes without a network.

## The idea

### ProblemDetails for every error

**ProblemDetails** (RFC 9457) is a standard JSON error body with `type`, `title`, `status`, `detail` and `instance`, sent as `application/problem+json`. ASP.NET Core produces the same shape with `Results.Problem()`. We add `correlationId`, and an `errors` list for field problems.

Our code raises an **`AppError`** subclass. Each subclass carries its HTTP status, a type slug and a title (see `app/errors.py`):

| Exception | Status | `type` ends with |
| --- | --- | --- |
| validation failure (Pydantic) | 422 | `validation-error` |
| `UnknownSiteError` | 422 | `unknown-site` |
| `PayloadTooLargeError` | 413 | `payload-too-large` |
| `UnsupportedMediaTypeError` | 415 | `unsupported-media-type` |
| `UpstreamUnavailableError` | 503 | `upstream-unavailable` |
| anything else | 500 | `internal-error` (no stack trace in the body) |

An **exception handler** turns an exception into a response. `app.add_exception_handler(AppError, handle_app_error)` is like `app.UseExceptionHandler()` with a mapping per type. In Lab 1.4 you add handlers for validation errors and for everything else.

### `Depends`: dependency injection, per parameter

**`Depends(get_settings)`** tells FastAPI: "call `get_settings` and pass me the result". It's FastAPI's version of constructor injection. A dependency can be a plain function or an `async` function. It can also be a generator that `yield`s, so it can clean up after the request, like a scoped service being disposed.

Tests replace a dependency with `app.dependency_overrides[get_acl_client] = lambda: fake_acl`. That's what the `app` fixture in `tests/conftest.py` does.

> **Coming from C#:** `Depends()` is constructor injection, and `dependency_overrides` is `WebApplicationFactory.ConfigureTestServices`.
> **Where it breaks:** There's no container and no registration step. You inject per function parameter, not per class. Lifetimes come from the function: `@lru_cache` on `get_settings` makes it a singleton, and a `yield` dependency is scoped to one request.

### Settings from the environment

`Settings` in `app/config.py` is a **pydantic-settings** model. It reads `FIELDASSIST_*` environment variables and a `.env` file, and checks their types. `FIELDASSIST_ACL_TIMEOUT_SECONDS=0.5` becomes the float `0.5` in `settings.acl_timeout_seconds`. It's like binding `IOptions<T>` from `appsettings.json` and environment variables.

### Correlation IDs

A **correlation ID** is one ID per request, passed along everywhere that request goes. Our middleware reads the `X-Correlation-ID` header. If it's missing or unsafe (over 64 characters, or anything but letters, digits and `-`), it makes a new UUID. It then stores the ID, echoes it in the response header, and stamps it on every log line.

**Middleware** is code that wraps every request, like `app.Use(async (ctx, next) => …)`. The log lines find the ID through a `ContextVar`, which follows the request across `await`s. It's Python's `AsyncLocal<T>`.

## See it

`Depends` and a test override, in one small app:

```python
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient


def get_greeting() -> str:
    return "hello from the real dependency"


app = FastAPI()


@app.get("/greet")
async def greet(greeting: Annotated[str, Depends(get_greeting)]) -> dict[str, str]:
    return {"greeting": greeting}


client = TestClient(app)
print(client.get("/greet").json())
app.dependency_overrides[get_greeting] = lambda: "hello from a test fake"
print(client.get("/greet").json())
```

```text
{'greeting': 'hello from the real dependency'}
{'greeting': 'hello from a test fake'}
```

Settings read typed values from the environment. Run this from `start/`:

```python
import os

from app.config import Settings

os.environ["FIELDASSIST_ACL_MODE"] = "http"
os.environ["FIELDASSIST_ACL_TIMEOUT_SECONDS"] = "0.5"
settings = Settings(_env_file=None)
print(settings.acl_mode, settings.acl_timeout_seconds, type(settings.acl_timeout_seconds).__name__)
```

```text
http 0.5 float
```

And the finished API after Lab 1.4. The invalid sample gets a ProblemDetails body with camelCase field paths, and the correlation ID you sent comes back:

```bash
curl -s -X POST localhost:8000/api/v1/inspections -H "Content-Type: application/json" \
  -H "X-Correlation-ID: bad-1" -d @../../../data/samples/inspection-invalid.json
```

```json
{
  "type": "https://fielddx.example/problems/validation-error",
  "title": "Your request has invalid fields",
  "status": 422,
  "detail": "8 fields failed validation",
  "instance": "/api/v1/inspections",
  "correlationId": "bad-1",
  "errors": [
    {"field": "siteId", "message": "String should match pattern '^SITE-\\d{4}$'"},
    {"field": "equipment.model", "message": "Input should be 'RX-200', 'RX-300' or 'PX-50'"},
    ...
    {"field": "technicianName", "message": "Extra inputs are not permitted"}
  ]
}
```

Every request also writes one JSON log line with the same ID:

```text
{"ts": "2026-11-27T11:14:24.907Z", "level": "INFO", "logger": "app.middleware", "correlationId": "bad-1", "msg": "request handled", "method": "POST", "path": "/api/v1/inspections", "status": 422, "durationMs": 5.5}
```

## Try it

1. Run the `Depends` example. Add a second dependency, `get_site() -> str`, and use both in `greet`.
2. In `start/`, look at the `app` fixture in `tests/conftest.py`. Which two dependencies does it replace?
3. Open `app/errors.py` and find `field_path`. Its docstring and TODO give two examples. Before Lab 1.4, guess what `("body", "symptoms", 0)` should become.

## Watch out

- **A stack trace in a 500 body** leaks internals to callers. Log it with `logger.exception(...)` and send a plain message.
- **Calling a dependency yourself,** like `settings = get_settings()` inside an endpoint. It works, but tests can't override it. Take it as a parameter with `Depends`.
- **Trusting any correlation ID.** A header full of odd characters ends up in your logs. Accept only short `[A-Za-z0-9-]` IDs and make a new one otherwise.
- **`Settings()` reads your `.env` in tests.** Tests use `Settings(_env_file=None, ...)` so your local file can't change their results.

## Recap

- Every error leaves as ProblemDetails. Code raises an `AppError` subclass, and a handler maps it.
- `Depends` injects settings and clients per parameter. `dependency_overrides` swaps them in tests.
- `Settings` reads typed `FIELDASSIST_*` variables, like `IOptions<T>`.
- A correlation ID is read or created by middleware, echoed back, and stamped on every log line.

**Next:** [Lesson 1.6: Calling the C# ACL](06-calling-the-csharp-acl.md)
