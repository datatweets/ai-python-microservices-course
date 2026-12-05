# Class 1 quiz

> **Time:** 10 min · Eight questions on today's ideas. Answer each one first, then open the answer.

## 1. The event loop

A teammate puts `time.sleep(2)` inside an `async def` FastAPI endpoint, to wait before a retry. Why is that worse than `Thread.Sleep(2000)` in an ASP.NET Core action? What should they write?

<details><summary>Answer</summary>

asyncio runs every request on one event-loop thread. A blocking sleep stops that thread, so *every* request in the process waits 2 seconds. In ASP.NET Core it would only tie up one thread-pool thread. Write `await asyncio.sleep(2)`. For blocking code you can't change, use `await asyncio.to_thread(func, arg)`. (Lesson 1.3)
</details>

## 2. Matching .NET to asyncio

Match each .NET tool to its asyncio version: `Task.WhenAll`, `Task.Run`, `SemaphoreSlim`, a `CancellationTokenSource` with `CancelAfter`.

<details><summary>Answer</summary>

- `Task.WhenAll` → `asyncio.gather(*coroutines)`
- `Task.Run` → `asyncio.to_thread(func, *args)`
- `SemaphoreSlim` → `asyncio.Semaphore(n)` with `async with`
- `CancelAfter` → `async with asyncio.timeout(seconds):`, then catch `TimeoutError`

(Lesson 1.3, Lab 1.2)
</details>

## 3. Validation before the endpoint

A technician posts an inspection with `"siteId": "site-42"`. Before Lab 1.4, what does the client get back, and does the fake ACL see any call?

<details><summary>Answer</summary>

A 422 with FastAPI's default body: `{"detail": [{"type": "string_pattern_mismatch", "loc": ["body", "siteId"], ...}]}`. Pydantic rejects the body before the endpoint function runs, so the ACL is never called (`fake_acl.calls == []`). After Lab 1.4, the same error comes back as ProblemDetails with `"field": "siteId"`. (Lessons 1.4 and 1.5)
</details>

## 4. Validator messages

Your `field_validator` raises `ValueError("observedAt is in the future. Check the device clock.")`. What text does the client see in the error message, exactly?

<details><summary>Answer</summary>

`Value error, observedAt is in the future. Check the device clock.` Pydantic adds the `Value error, ` prefix to messages from `ValueError`. Raising any other exception type gives a 500 instead of a 422. (Lesson 1.4, Lab 1.3)
</details>

## 5. Dependencies in tests

How do the tests make the app use `FakeAclClient` instead of the real `AclClient`, without changing the endpoint code? What's the ASP.NET Core equivalent?

<details><summary>Answer</summary>

The endpoint receives its client with `Depends(get_acl_client)`. The `app` fixture in `tests/conftest.py` sets `app.dependency_overrides[get_acl_client] = lambda: fake_acl`. In ASP.NET Core, that's replacing a service in `WebApplicationFactory` with `ConfigureTestServices`. (Lesson 1.5)
</details>

## 6. Which errors to retry

The ACL answers one attempt with each of these: 503, 404, 400, a read timeout, a refused connection. Which ones does our `AclClient` retry, and why not the others?

<details><summary>Answer</summary>

It retries 503, the read timeout and the refused connection. Those might fix themselves, because the service may just be busy or restarting. It never retries 404 or 400: a 4xx means the request itself is wrong, and the answer won't change. The 404 becomes `UnknownSiteError` (422 `unknown-site`). The 400 is raised by `raise_for_status()` and becomes a 500 `internal-error`, because it's a bug on our side. (Lesson 1.6, Lab 1.4)
</details>

## 7. Idempotency keys

Our first POST to the ACL timed out, but the ACL actually created the work order. We retry. What stops a second work order, and what must the retry send?

<details><summary>Answer</summary>

The **same** `Idempotency-Key` header as the first attempt. The ACL remembers the key and answers 200 with the existing work order instead of creating a new one. On our side, `uuid5(namespace, key)` also gives the same `inspectionId` for the same key. A new key per attempt would defeat both. (Lesson 1.6)
</details>

## 8. Files and streams

(a) A client uploads `not-really-a-png.png` with `Content-Type: image/png`. What status do we return, and how do we know? (b) A voice clip of 291,658 bytes of 16 kHz mono PCM16 completes. What `durationSeconds` does the server report, and which close code follows?

<details><summary>Answer</summary>

(a) 415 `unsupported-media-type`. We check the file's first bytes (the magic bytes), not its name or declared type. A PNG must start with `\x89PNG\r\n\x1a\n`; this file starts with `This is `.

(b) `9.11`: 291,658 ÷ 32,000 bytes per second. The server sends `{"type":"complete",...}` and closes with code 1000 (normal). A frame over 32,000 bytes would get `too_large` and code 1009 instead. (Lesson 1.7, Lab 1.5)
</details>
