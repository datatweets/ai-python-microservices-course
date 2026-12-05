# Lab 1.4: Contracts and the C# ACL

**Goal:** add correlation IDs, return every error as ProblemDetails, and call the C# ACL with timeouts, safe retries and idempotency keys · **Time:** 45 min · **Files you'll edit:** `app/middleware.py`, `app/errors.py`, `app/services/acl_client.py`

## What you'll build

Three contracts with the C# side. Every response carries an `X-Correlation-ID`. Every error is `application/problem+json`. And the real `AclClient` retries only what's safe, so a busy ACL never creates two work orders. Every retry writes one log line with the correlation ID. After the lab, the trainer shows those retries live in both logs.

```bash
curl -s -X POST localhost:8000/api/v1/inspections -H "Content-Type: application/json" \
  -H "X-Correlation-ID: bad-1" -d @../../../data/samples/inspection-invalid.json
```

```json
{"type":"https://fielddx.example/problems/validation-error","title":"Your request has invalid fields","status":422,"detail":"8 fields failed validation","instance":"/api/v1/inspections","correlationId":"bad-1","errors":[{"field":"siteId","message":"String should match pattern '^SITE-\\d{4}$'"}, ...]}
```

## Before you start

- [ ] You've read [Lesson 1.5](../../lessons/05-service-contracts.md) and [Lesson 1.6](../../lessons/06-calling-the-csharp-acl.md).
- [ ] You're in `classes/1-fastapi-pydantic/start`. Search for `TODO(lab1.4)`.
- [ ] Lab 1.3 doesn't have to be finished for this lab's tests. You need it only for the live demo at the end.
- [ ] For the integration tests at the end: Docker is running (or you have the .NET 10 SDK). You start the mock ACL in "Check your work".

Run `make lab N=4` now. Two of the 14 tests pass: the given `AppError` handler and the chaos-header helper.

Some TODOs show up only after the one before them is done. The test for `_post_work_order` can't reach it until `create_work_order` calls it. That's normal: keep going down the list.

## Steps

### Step 1: Pick a safe correlation ID

In `app/middleware.py`, find `# TODO(lab1.4): Return the header if valid, else a new uuid4.` Keep the caller's ID if it's 1–64 characters of `A–Z a–z 0–9 -`. Otherwise, make a new one. A missing header arrives as `None`.

<details><summary>Hint</summary>

`if header_value and VALID_CORRELATION_ID.fullmatch(header_value): return header_value`. Otherwise `return str(uuid.uuid4())`. `fullmatch` must match the whole string, and the `and` stops before calling it with `None`.
</details>

Check:

```bash
uv run pytest -k resolve_correlation_id
```

```text
1 passed, 69 deselected
```

### Step 2: The correlation-ID middleware

Find `# TODO(lab1.4): Resolve the id, store it, call the endpoint, echo the header and log.` Today the middleware just passes requests through. Follow its four numbered comments.

<details><summary>Hint</summary>

Start a timer with `time.perf_counter()`. Store the ID in two places: `request.state.correlation_id` (for `Depends(get_correlation_id)`) and `correlation_id_var.set(...)` (for log lines). `.set()` returns a token. Put the old value back in a `finally:` with `correlation_id_var.reset(token)`, so one request's ID can't leak into the next.
</details>

<details><summary>Show the answer</summary>

```python
    started = time.perf_counter()
    correlation_id = resolve_correlation_id(request.headers.get(CORRELATION_HEADER))
    request.state.correlation_id = correlation_id
    # .set() returns a token so we can put the old value back when the request ends.
    token = correlation_id_var.set(correlation_id)
    try:
        response = await call_next(request)
        response.headers[CORRELATION_HEADER] = correlation_id
        log_request(request, response.status_code, started)
        return response
    finally:
        correlation_id_var.reset(token)
```
</details>

Check: `uv run pytest -k "correlation and not retry"` → `4 passed, 66 deselected`

With `make run` going, every request now logs one JSON line:

```text
{"ts": "2026-11-27T11:14:16.463Z", "level": "INFO", "logger": "app.middleware", "correlationId": "demo-123", "msg": "request handled", "method": "POST", "path": "/api/v1/inspections", "status": 201, "durationMs": 31.8}
```

### Step 3: Field paths for validation errors

Pydantic reports *where* a field failed as a tuple, such as `("body", "equipment", "serialNumber")`. The C# client wants `"equipment.serialNumber"`.

In `app/errors.py`, find `# TODO(lab1.4): Join the loc parts into a dotted camelCase path.` The rules:

- Drop the first part if it's in `REQUEST_PARTS` (`body`, `query`, `path`, `header`, `cookie`).
- Join text parts with `.`, and write list indexes as `[0]`: `("body", "symptoms", 0)` → `"symptoms[0]"`.
- Turn snake_case parts into camelCase: `"site_id"` → `"siteId"`.

<details><summary>Hint</summary>

Build the string in a loop. `isinstance(part, int)` tells you it's an index. For text, add a `.` only if the path isn't empty yet. `to_camel("site_id")` gives `"siteId"`; the TODO tells you where to import it from.
</details>

<details><summary>Show the answer</summary>

```python
    from pydantic.alias_generators import to_camel

    parts = list(loc)
    if len(parts) > 1 and parts[0] in REQUEST_PARTS and isinstance(parts[1], str):
        parts = parts[1:]
    path = ""
    for part in parts:
        if isinstance(part, int):
            path += f"[{part}]"
        else:
            name = to_camel(part) if "_" in part else part
            path += f".{name}" if path else name
    return path
```
</details>

Check: `uv run pytest -k field_path` → `1 passed, 69 deselected`

### Step 4: Validation errors as ProblemDetails

Find `# TODO(lab1.4): Return a 422 ProblemDetails with an errors list.` in `handle_validation_error`. Then register it: find `# TODO(lab1.4): Also register handle_validation_error and handle_unexpected_error.` in `register_error_handlers`, and add the first of the two lines.

Until the handler is registered, FastAPI keeps using its own `{"detail": [...]}` body, and the test says `Got FastAPI's default error body.` If you register it before writing it, the test says `NOT DONE YET` instead.

<details><summary>Hint</summary>

One `FieldError(field=field_path(err["loc"]), message=err["msg"])` per item in `exc.errors()`. Then copy `handle_app_error`: `build_problem(request, status=422, type_slug=..., title=..., detail=..., errors=errors)` and `problem_response(request, problem)`. `ValidationFailedError.type_slug` and `.title` hold the right text. The detail is `"2 fields failed validation"`, with your count. Register it with `app.add_exception_handler(RequestValidationError, handle_validation_error)`.
</details>

Check: `uv run pytest -k problem_details` → `2 passed, 68 deselected`

### Step 5: Unexpected errors as a safe 500

Find `# TODO(lab1.4): Log it, then return a 500 internal-error problem.` in `handle_unexpected_error`. Then register it for `Exception` in `register_error_handlers`, and delete the `pass` line.

<details><summary>Hint</summary>

`logger.exception("Unhandled error")` is enough. It writes the stack trace to the log, and the correlation ID is added to the line automatically. The body uses `AppError.type_slug` and `AppError.title`, plus a detail that asks the caller to quote the `correlationId`. Never put `str(exc)` in the body. Register it with `app.add_exception_handler(Exception, handle_unexpected_error)`.
</details>

Check: `uv run pytest -k unexpected` → `1 passed, 69 deselected`

### Step 6: Retry the ACL call safely

In `app/services/acl_client.py`, find `# TODO(lab1.4): Retry _post_work_order; give up with a 503.` in `create_work_order`. Build a tenacity `AsyncRetrying` policy and call `_post_work_order` through it. Log every retry, and turn "retries ran out" into a 503.

Two helpers above the class are given. `log_retry` writes one WARNING line per failed attempt, such as `ACL attempt 1/3 failed (503 Service Unavailable); retrying in 0.27s correlation_id=demo-chaos-1`. `give_up(attempts, correlation_id)` writes the final ERROR line and returns the `UpstreamUnavailableError` for you to raise.

<details><summary>Hint</summary>

`stop=stop_after_attempt(self._max_attempts)`, `wait=wait_exponential_jitter(multiplier=self._backoff_seconds, jitter=self._backoff_seconds)`, and `retry=retry_if_exception_type(RETRYABLE_ERRORS)`. Pass `reraise=True`, so you get the last real error instead of tenacity's `RetryError`, and `before_sleep=log_retry`, which tenacity calls before each wait. Wrap the call in `try:`, catch `RETRYABLE_ERRORS`, and `raise give_up(self._max_attempts, correlation_id) from exc`. Don't catch `UnknownSiteError`: it must reach the error handler as a 422.
</details>

<details><summary>Show the answer</summary>

```python
        retrying = AsyncRetrying(
            stop=stop_after_attempt(self._max_attempts),
            # Exponential backoff with jitter: about 0.2 s, 0.4 s, 0.8 s ... plus a random bit,
            # so many clients don't all retry at the same moment.
            wait=wait_exponential_jitter(
                multiplier=self._backoff_seconds, jitter=self._backoff_seconds
            ),
            retry=retry_if_exception_type(RETRYABLE_ERRORS),
            reraise=True,  # give us the last real error, not tenacity's RetryError
            before_sleep=log_retry,  # one log line per retry, with the correlation id
        )
        try:
            return await retrying(
                self._post_work_order,
                req,
                correlation_id=correlation_id,
                idempotency_key=idempotency_key,
            )
        except RETRYABLE_ERRORS as exc:
            raise give_up(self._max_attempts, correlation_id) from exc
```
</details>

Check: `make lab N=4`. The last TODO now appears in the list:

```text
  ✘ Lab 1.4   9/14 passing   (5 to go)

  Not done yet (that's expected while you work through the labs):
    • TODO(lab1.4): POST once with both headers; map the status.
```

### Step 7: One POST, and what each answer means

Find `# TODO(lab1.4): POST once with both headers; map the status.` in `_post_work_order`. This is one attempt; Step 6 repeats it.

<details><summary>Hint</summary>

`await self._http.post(WORK_ORDERS_PATH, json=req.model_dump(mode="json"), headers={...})` with both `IDEMPOTENCY_HEADER` and `CORRELATION_HEADER`. `model_dump` writes camelCase, because `CamelModel` dumps by alias. Then check the status in this order: in `RETRYABLE_STATUS` → raise `RetryableStatusError(response.status_code)`; 404 → raise `UnknownSiteError(...)`; anything else → `response.raise_for_status()`. Finally `return WorkOrder.model_validate(response.json())`.
</details>

<details><summary>Show the answer</summary>

```python
        response = await self._http.post(
            WORK_ORDERS_PATH,
            json=req.model_dump(mode="json"),  # camelCase, because CamelModel dumps by alias
            headers={IDEMPOTENCY_HEADER: idempotency_key, CORRELATION_HEADER: correlation_id},
        )
        if response.status_code in RETRYABLE_STATUS:
            raise RetryableStatusError(response.status_code)
        if response.status_code == 404:
            raise UnknownSiteError(f"Site {req.site_id} is not registered.")
        response.raise_for_status()  # other 4xx/5xx: a bug on our side -> 500 internal-error
        return WorkOrder.model_validate(response.json())
```
</details>

Check: `uv run pytest -k acl_client` → `5 passed, 65 deselected`. The fifth test checks your retry log lines.

## Check your work

```bash
make lab N=4
```

```text
====================== 14 passed, 56 deselected in 0.09s =======================
================================= Lab progress =================================
  ✔ Lab 1.4   14/14 passing
```

### Against the real mock C# ACL

Start the mock, then run the integration tests. They need Lab 1.3 too.

```bash
make acl-up
uv run pytest -m integration
```

Using `dotnet run` instead of Docker? Start it with `dotnet run --urls http://localhost:8080` in `mock-acl/`; its terminal is the log; Ctrl+C stops it.

```text
======================= 5 passed, 65 deselected in 1.04s =======================
```

Leave the mock running for the trainer demo. Stop it at the end of the day with `make acl-down`.

## Trainer demo, watch along: retries live

The trainer runs this on the projector after the lab, so you can watch without spending lab time on it. It's optional to repeat it yourself afterward. It needs three terminals: the API in http mode, the mock's log, and one for curl.

```bash
FIELDASSIST_ACL_MODE=http make run      # terminal 1
make acl-logs                           # terminal 2
```

Using `dotnet run` instead of Docker? Start it with `dotnet run --urls http://localhost:8080` in `mock-acl/`; its terminal is the log; Ctrl+C stops it.

In a third terminal, ask the mock to fail twice for this key:

> **Repeating the demo yourself?** The mock counts failures *per Idempotency-Key* and remembers them until it restarts. So use a new key each time (the command below makes one from the current time). Reusing a key gives a plain 201 with no retries.

```bash
curl -s -X POST localhost:8000/api/v1/inspections -H "Content-Type: application/json" \
  -H "X-Correlation-ID: demo-chaos-1" -H "Idempotency-Key: my-chaos-$(date +%s)" \
  -H "X-Mock-Fail-Times: 2" -d @../../../data/samples/inspection-valid.json
```

You get a normal 201, with `"correlationId":"demo-chaos-1"`. Our API's log (terminal 1) shows each retry. The waits differ every time, because of the jitter:

```text
{"ts": "2026-11-27T11:44:12.616Z", "level": "WARNING", "logger": "app.services.acl_client", "correlationId": "demo-chaos-1", "msg": "ACL attempt 1/3 failed (503 Service Unavailable); retrying in 0.27s correlation_id=demo-chaos-1"}
{"ts": "2026-11-27T11:44:12.895Z", "level": "WARNING", "logger": "app.services.acl_client", "correlationId": "demo-chaos-1", "msg": "ACL attempt 2/3 failed (503 Service Unavailable); retrying in 0.44s correlation_id=demo-chaos-1"}
{"ts": "2026-11-27T11:44:13.362Z", "level": "INFO", "logger": "app.middleware", "correlationId": "demo-chaos-1", "msg": "request handled", "method": "POST", "path": "/api/v1/inspections", "status": 201, "durationMs": 805.2}
```

The mock's log (terminal 2) shows the same three attempts from the other side, all with the same key:

```text
11:44:12 info: Program[0] correlationId=demo-chaos-1 POST /acl/v1/work-orders -> 503 key=my-chaos-1764240252
11:44:12 info: Program[0] correlationId=demo-chaos-1 POST /acl/v1/work-orders -> 503 key=my-chaos-1764240252
11:44:13 info: Program[0] correlationId=demo-chaos-1 POST /acl/v1/work-orders -> 201 key=my-chaos-1764240252
```

Then the trainer tries these, each with a new `Idempotency-Key`:

| Header | What you'll see |
| --- | --- |
| `X-Mock-Fail-Times: 5` | 503 ProblemDetails: `"detail":"The work-order system did not answer after 3 attempts."` Our log shows two retry lines, then the ERROR line `ACL gave up after 3 attempts correlation_id=…` |
| `X-Mock-Delay-Ms: 3000` | about 6.8 s, then the same 503. Our retry lines say `failed (ReadTimeout)`, and the mock logs `aborted by caller (timeout?)` three times. |
| no chaos header, `inspection-unknown-site.json` | 422 `unknown-site`, and the mock logs one `404`: no retry |

`curl -s localhost:8000/health/ready` now answers `{"status":"ok","checks":{"acl":"ok"}}`.

## Stretch goals (if you finish early)

- Send the same `Idempotency-Key` twice in http mode. The mock logs `201` the first time and `200` the second, with the same work order.
- Run `make openapi` and find the 422 and 503 responses of `createInspection` in `openapi.json`. Which schema do they use?
- Set `FIELDASSIST_ENVIRONMENT=prod` and repeat the `X-Mock-Fail-Times: 2` call. Why does the mock no longer fail?

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `AssertionError: Echo the id: set response.headers[CORRELATION_HEADER] in correlation_id_middleware` | The middleware doesn't set the response header | `response.headers[CORRELATION_HEADER] = correlation_id` after `call_next` |
| `AssertionError: List indexes look like [0]` and `'symptoms.0' == 'symptoms[0]'` | Ints were joined with a dot | For `int` parts, add `f"[{part}]"` |
| `AssertionError: snake_case parts become camelCase` | `site_id` kept its underscore | `to_camel(part)` for parts with `_` |
| `AssertionError: Got FastAPI's default error body. Register handle_validation_error for RequestValidationError in register_error_handlers` | The handler isn't registered | `app.add_exception_handler(RequestValidationError, handle_validation_error)` |
| `AssertionError: Never put the exception text in the body` | `detail=str(exc)` in the 500 handler | Log the exception; send a fixed, friendly detail |
| `tenacity.RetryError: RetryError[<Future ... raised ReadTimeout>]` | `reraise=True` is missing | Add `reraise=True` to `AsyncRetrying(...)` |
| `httpx.ReadTimeout: too slow` escapes the client | Retries ran out but weren't turned into a 503 | `except RETRYABLE_ERRORS as exc: raise give_up(self._max_attempts, correlation_id) from exc` |
| `AssertionError: Expected 2 retry log lines, got []. Pass before_sleep=log_retry` | The retry policy doesn't log | Add `before_sleep=log_retry` to `AsyncRetrying(...)` |
| `httpx.HTTPStatusError: Client error '404 Not Found'` | 404 isn't mapped before `raise_for_status()` | `if response.status_code == 404: raise UnknownSiteError(...)` first |
| `AssertionError: The ACL expects camelCase JSON; you sent ['equipment_serial', 'inspection_id', ...]` | The body was dumped without aliases | `json=req.model_dump(mode="json")` (CamelModel dumps by alias) |
| `/health/ready` says `"acl":"fail"` | The mock isn't running, or the base URL is wrong | `make acl-up`; check `FIELDASSIST_ACL_BASE_URL`, then restart `make run` (it doesn't reload `.env`) |
