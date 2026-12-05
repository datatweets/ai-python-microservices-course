# Lesson 1.6: Calling the C# ACL: httpx, timeouts, retries and idempotency

> **In this lesson** you'll learn the five rules for calling another team's service safely, and watch them work against the mock C# ACL.
> **Time:** 15 min read + 5 min try-it · **You need:** Lesson 1.5, Docker running

## Why this matters

Every inspection opens a work order in the C# **ACL** (Anti-Corruption Layer), the system of record. Networks drop packets, and services restart. If we never time out, a technician's phone hangs forever. If we retry carelessly, one inspection creates two work orders. These rules keep both from happening.

## The idea

Five rules, all in `app/services/acl_client.py`:

1. **Always set a timeout.** `httpx.AsyncClient(timeout=2.0)` gives up on one attempt after 2 s.
2. **Retry only what might fix itself:** 502, 503 and 504, timeouts, and dropped connections. Never retry a 4xx. A 404 "unknown site" will be just as unknown next time.
3. **Send an idempotency key.** An **idempotency key** is a unique value in the `Idempotency-Key` header. The ACL remembers it. If our retry arrives after the first attempt actually worked, the ACL returns the same work order instead of a new one. Every retry must reuse the *same* key.
4. **Send the correlation ID** in `X-Correlation-ID`, so both teams can find the request in their logs.
5. **Log every retry and the give-up,** with the correlation ID, so a slow day at the ACL is visible in our logs.

**httpx** is the HTTP client we use, and `httpx.AsyncClient` supports `await`. **tenacity** is the retry library: `AsyncRetrying(stop=…, wait=…, retry=…)` says how many attempts, how long to wait between them, and which errors count. We wait with **exponential backoff** plus **jitter**: about 0.2 s, 0.4 s, then 0.8 s, each plus a small random amount. The randomness stops many clients from retrying at the same moment.

Our inspection ID comes from the key too. `uuid5(namespace, key)` always gives the same UUID for the same key, so a retried POST to *our* API gets the same `inspectionId`.

> **Coming from C#:** `httpx.AsyncClient` is `HttpClient`, and tenacity is Polly's retry policy. One shared client reuses connections, just like one shared `HttpClient`.
> **Where it breaks:** There's no `IHttpClientFactory`. Our dependency creates one client per request and closes it with `async with`. That's fine for a teaching service. Production code keeps one `AsyncClient` for the app's lifetime, created in the FastAPI lifespan, just like `IHttpClientFactory` or a singleton `HttpClient`. Also, tenacity re-raises the last error when you pass `reraise=True`; without it you get a `RetryError` wrapper.

In tests, **respx** replaces the network. It plays the C# service, returns 503s on demand, and records exactly what our client sent. That makes the Lab 1.4 tests **consumer contract tests**: they check our requests match what the ACL expects, with no ACL running.

## See it

A retry policy around a call that fails twice:

```python
import asyncio

from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_fixed

attempts = 0


async def flaky_acl_call() -> str:
    global attempts
    attempts += 1
    if attempts < 3:
        raise ConnectionError(f"attempt {attempts}: ACL busy")
    return "WO-000123"


async def main() -> None:
    retrying = AsyncRetrying(
        stop=stop_after_attempt(3),
        wait=wait_fixed(0.1),
        retry=retry_if_exception_type(ConnectionError),
        reraise=True,
    )
    print(await retrying(flaky_acl_call), "after", attempts, "attempts")


asyncio.run(main())
```

```text
WO-000123 after 3 attempts
```

The same key always gives the same ID (run from `start/`):

```python
import uuid

from app.services.triage import INSPECTION_ID_NAMESPACE

print(uuid.uuid5(INSPECTION_ID_NAMESPACE, "demo-key-1"))
print(uuid.uuid5(INSPECTION_ID_NAMESPACE, "demo-key-1"))   # same key, same id
print(uuid.uuid5(INSPECTION_ID_NAMESPACE, "demo-key-2"))
```

```text
df9a59d6-a37f-580b-8c16-4e78fad25633
df9a59d6-a37f-580b-8c16-4e78fad25633
8eadfafb-a760-55fe-b862-9560b481aa61
```

### Watch retries live

The mock ACL understands two **chaos headers**. `X-Mock-Fail-Times: n` makes the first `n` attempts for a key return 503. `X-Mock-Delay-Ms: n` makes it wait before answering. In dev mode, our API forwards these two headers to the mock, so you can trigger them with curl. (Outside dev, nothing is forwarded.)

After Lab 1.4, with `make acl-up` running and the API started with `FIELDASSIST_ACL_MODE=http make run`:

Using `dotnet run` instead of Docker? Start it with `dotnet run --urls http://localhost:8080` in `mock-acl/`; its terminal is the log; Ctrl+C stops it.

```bash
curl -s -X POST localhost:8000/api/v1/inspections -H "Content-Type: application/json" \
  -H "X-Correlation-ID: demo-chaos-1" -H "Idempotency-Key: demo-key-chaos-1" \
  -H "X-Mock-Fail-Times: 2" -d @../../../data/samples/inspection-valid.json
```

```json
{"inspectionId":"59d1c3c9-b1b3-5826-bbf4-263c7442ae3e","status":"registered","priority":"P2","workOrderId":"WO-000101","receivedAt":"2026-11-27T11:44:13.362004Z","correlationId":"demo-chaos-1"}
```

The technician got a normal 201. Underneath, our API logged one line per retry. Each one says which attempt failed, why, how long we wait, and the correlation ID (the `msg` field of each JSON log line):

```text
ACL attempt 1/3 failed (503 Service Unavailable); retrying in 0.27s correlation_id=demo-chaos-1
ACL attempt 2/3 failed (503 Service Unavailable); retrying in 0.44s correlation_id=demo-chaos-1
```

The waits differ on every run, because of the jitter. `make acl-logs` shows the same three attempts from the mock's side, all with the same key. If you started the mock with `dotnet run`, these lines appear in its own terminal instead.

```text
11:44:12 info: Program[0] correlationId=demo-chaos-1 POST /acl/v1/work-orders -> 503 key=demo-key-chaos-1
11:44:12 info: Program[0] correlationId=demo-chaos-1 POST /acl/v1/work-orders -> 503 key=demo-key-chaos-1
11:44:13 info: Program[0] correlationId=demo-chaos-1 POST /acl/v1/work-orders -> 201 key=demo-key-chaos-1
```

The retry lines come from `log_retry`, a given helper you plug into tenacity as `before_sleep=log_retry`. tenacity calls it after a failed attempt, just before it waits. Retry lines are WARNING; the final "giving up" line is ERROR.

> **Coming from C#:** `before_sleep=log_retry` is Polly's `OnRetry` callback: same moment, same job.
> **Where it breaks:** tenacity passes one `RetryCallState` object instead of separate arguments. The helper reads the attempt number, the error and the next wait from it.

With `X-Mock-Fail-Times: 5`, three attempts aren't enough. Our API answers 503 ProblemDetails with `"detail": "The work-order system did not answer after 3 attempts."`, and the log ends with:

```text
ACL gave up after 3 attempts correlation_id=demo-chaos-2
```

With `X-Mock-Delay-Ms: 3000`, each attempt times out after 2 s. Our retry lines say `failed (ReadTimeout)`, as in `ACL attempt 1/3 failed (ReadTimeout); retrying in 0.26s correlation_id=demo-slow-1`. The mock logs `aborted by caller (timeout?)` three times, and the call takes about 6.8 s before the 503.

Your work order numbers will differ. The mock counts up from `WO-000101` each time it starts.

### The C# side of the contract

`make openapi` writes `openapi.json`. The trainer's demo generates a typed C# client from it with NSwag. `createInspection` becomes `CreateInspectionAsync(...)`, and a 422 arrives as `ApiException<ProblemDetails>`. Python and .NET meet at the contract, not at the code.

## Try it

1. Run the tenacity example. Change `stop_after_attempt(3)` to `stop_after_attempt(2)`. You now get the `ConnectionError` from attempt 2, because of `reraise=True`.
2. Remove `reraise=True` as well and run it again. What do you get instead?
3. Read `mock-acl/Program.cs`. Find where a repeated `Idempotency-Key` returns 200 with the existing work order.

## Watch out

- **Retrying a 4xx.** A bad request or an unknown site won't change on retry. Retry only `RETRYABLE_ERRORS`.
- **A new idempotency key per attempt.** Then the ACL can't spot the duplicate. Create the key once, outside the retry loop.
- **No timeout,** or a timeout longer than your caller waits. Our default is 2 s per attempt, 3 attempts.
- **Catching every exception around the call.** Let `UnknownSiteError` bubble up. The error handler turns it into a 422 ProblemDetails.

## Recap

- Always time out, retry only 502/503/504 and transport errors, send an idempotency key, pass the correlation ID, and log retries.
- `httpx.AsyncClient` is `HttpClient`; tenacity is Polly. respx fakes the ACL in tests.
- `uuid5(namespace, key)` makes a retried POST return the same inspection ID.
- `before_sleep=log_retry` logs every retry with the correlation ID, like Polly's `OnRetry`.
- The chaos headers let you watch retries and timeouts in both logs.

**Next:** [Lab 1.4: ACL contracts](../labs/lab-1-4-acl-contracts/README.md), then [Lesson 1.7: Files and streaming](07-files-and-streaming.md)
