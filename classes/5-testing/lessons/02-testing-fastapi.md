# Lesson 5.2: Testing FastAPI: TestClient, overrides and respx

> **In this lesson** you'll test our API in memory with `TestClient`, swap dependencies with `dependency_overrides`, spy on the fake ACL, and fake the C# service at the HTTP level with `respx`.
> **Time:** 10 min read + 5 min try-it · **You need:** Lesson 5.1

## Why this matters

`POST /api/v1/inspections` validates a request, computes a priority and registers a work order with the C# ACL. A good test drives that endpoint the way the technician's phone app does, over HTTP, but without a server, a network or a running ACL. It also checks what our code **sent** to the ACL, because the C# team cares about that as much as about our response.

## The idea

### `TestClient`: HTTP calls in memory

**`TestClient`** wraps our FastAPI app and sends real HTTP requests to it in memory. There's no port and no server. It's the `HttpClient` you get from `WebApplicationFactory.CreateClient()`.

Use it in a `with` block. Entering the block runs the app's startup (its **lifespan**), and leaving it runs the shutdown, like starting and stopping the test host.

### `dependency_overrides`: `ConfigureTestServices` for FastAPI

Our endpoints get their settings and ACL client through `Depends(get_settings)` and `Depends(get_acl_client)`. A test swaps them by key:

```python
app = create_app(test_settings)
app.dependency_overrides[get_settings] = lambda: test_settings
app.dependency_overrides[get_acl_client] = lambda: fake_acl
```

The given `app` fixture in `tests/conftest.py` does exactly this. In Lab 5.1 you write `api_client`, a factory fixture that does it per test with your choice of ACL and settings changes: `api_client(acl=FakeAclClient(), max_image_bytes=1_000)`.

### Fakes, spies and mocks

| Kind | What it is | Ours |
| --- | --- | --- |
| **fake** | a simple, working implementation | `FakeAclClient`: deterministic work-order ids, no network |
| **spy** | a fake that also records how it was called | `FakeAclClient.calls`: every request, key and correlation id |
| **mock** | an object you program with expectations | not used: we assert on the spy's record instead |

A spy keeps the test readable: do the thing, then look at `acl.calls`. You assert on **what was sent** (one call, the same `Idempotency-Key`, priority P2) instead of setting up expectations beforehand.

### `respx`: fake the C# service, keep our client real

A fake `AclClient` skips our retry code, our headers and our JSON. To test those, keep the real `AclClient` and fake the **HTTP** below it. **respx** intercepts `httpx` calls and answers from routes you define:

```python
route = respx.post("http://acl.test/acl/v1/work-orders").mock(
    side_effect=[httpx.Response(503), httpx.Response(201, json=ORDER)]
)
```

`side_effect` is a list: the first call gets the 503, the second the 201. Afterwards, `route.call_count` is 2, and `route.calls.last.request` holds the real request our client sent, with its headers and JSON body. An item in the list can also be an exception, such as `httpx.ConnectTimeout("slow")`, which is how Lab 5.1 simulates a timeout. Any request that matches no route fails the test with `RESPX: ... not mocked!`, so nothing can leak to a real network.

### Async tests

`AclClient` is async, so its test is an `async def` test. Our `pyproject.toml` sets `asyncio_mode = "auto"`, so pytest-asyncio runs every `async def test_...` on an event loop with no extra marker. It's xUnit's `async Task` test.

> **Coming from C#:** `TestClient` + `dependency_overrides` is `WebApplicationFactory<Program>` + `ConfigureTestServices(s => s.AddSingleton<IAclClient>(fake))`. A recording fake is a hand-written spy, the thing you'd otherwise build with Moq's `Verify(...)`. respx is WireMock.NET, or a stub `HttpMessageHandler` behind a real typed `HttpClient`.
> **Where it breaks:** There is no service container to rebuild. An override is a plain dict entry on one `app` object, keyed by the dependency **function**, so you must override the exact function the endpoint uses (`get_acl_client`, not `AclClient`). And Python has no interfaces to mock: the fake works because it has the same methods (duck typing), so a fake that drifts from the real class only fails at run time. That's one more reason to have the respx test of the real client.

## See it

Save as `scratch.py` in `start/` and run `uv run python scratch.py`:

```python
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.acl_client import get_acl_client
from tests.fakes import FakeAclClient, valid_inspection

acl = FakeAclClient()
app = create_app()
app.dependency_overrides[get_acl_client] = lambda: acl  # ConfigureTestServices
with TestClient(app) as client:
    bad = client.post("/api/v1/inspections", json=valid_inspection(siteId="SITE-42"))
    good = client.post("/api/v1/inspections", json=valid_inspection())
print(bad.status_code, bad.headers["content-type"], bad.json()["errors"][0]["field"])
print(good.status_code, good.json()["priority"], len(acl.calls))
```

```text
422 application/problem+json siteId
201 P2 1
```

The invalid site id was rejected with ProblemDetails, naming the field in camelCase. The valid inspection got priority P2 (high severity) and made **one** call to the spy. The invalid one made none: Lab 5.2 turns that into a contract test.

## Try it

1. In `scratch.py`, print `acl.calls[0].idempotency_key` and `acl.calls[0].request.priority`. No `Idempotency-Key` header was sent: what did the endpoint use instead? (The inspection id.)
2. Send the valid inspection again with `headers={"Idempotency-Key": "demo-1"}` twice. Are the two `inspectionId`s equal? (Yes: `uuid5` of the key, from Class 1.)
3. Remove the `dependency_overrides` line and run it again. Which ACL answers now? (The default settings use `acl_mode="fake"`, so the app builds its own `FakeAclClient`; your `acl` spy records nothing.)

## Watch out

- **Overriding the wrong key.** `dependency_overrides[AclClient] = ...` does nothing. Override the function the endpoint depends on: `get_acl_client`.
- **Forgetting `with TestClient(app)`.** Without it, startup code doesn't run. Lab 5.1's factory calls `__enter__()` itself, and `__exit__()` after the test.
- **A respx `side_effect` list that's too short.** Each call takes the next item. With only one item, a retry gets `StopIteration` (shown as `RuntimeError: coroutine raised StopIteration`). Give one item per expected attempt.
- **A respx URL that doesn't match.** `AclClient` calls `/acl/v1/work-orders`. Build the route from the code's own constant (`f"{ACL_BASE_URL}{WORK_ORDERS_PATH}"`), not by retyping it.

## Recap

- `TestClient` sends real HTTP to the app in memory; `with` runs startup and shutdown.
- `dependency_overrides` swaps a dependency function, like `ConfigureTestServices`.
- `FakeAclClient.calls` is a spy: act first, then assert on what was sent.
- `respx` fakes the C# service at the HTTP level, so the real client's retries and headers are tested.
- `asyncio_mode = "auto"` runs `async def` tests with no extra marker.

**Next:** [Lab 5.1: Unit and API tests](../labs/lab-5-1-unit-api-tests/README.md), then [Lesson 5.3: Contract tests](03-contract-tests.md)
