# Day 1 quiz: Build the Inspection API

> **Time:** 10 min · Eight questions on today's ideas. Answer each one first, then open the answer.

## 1. The event loop

A teammate puts `time.sleep(2)` inside an `async def` FastAPI endpoint, to wait before a retry. Why is that worse than `Thread.Sleep(2000)` in an ASP.NET Core action? What should they write?

## 2. Matching .NET to asyncio

Match each .NET tool to its asyncio version: `Task.WhenAll`, `Task.Run`, `SemaphoreSlim`, a `CancellationTokenSource` with `CancelAfter`.

## 3. Validation before the endpoint

A technician posts an inspection with `"siteId": "site-42"`. Before Lab 1.4, what does the client get back, and does the fake ACL see any call?

## 4. Validator messages

Your `field_validator` raises `ValueError("observedAt is in the future. Check the device clock.")`. What text does the client see in the error message, exactly?

## 5. Dependencies in tests

How do the tests make the app use `FakeAclClient` instead of the real `AclClient`, without changing the endpoint code? What's the ASP.NET Core equivalent?

## 6. Which errors to retry

The ACL answers one attempt with each of these: 503, 404, 400, a read timeout, a refused connection. Which ones does our `AclClient` retry, and why not the others?

## 7. Idempotency keys

Our first POST to the ACL timed out, but the ACL actually created the work order. We retry. What stops a second work order, and what must the retry send?

## 8. Files and streams

(a) A client uploads `not-really-a-png.png` with `Content-Type: image/png`. What status do we return, and how do we know? (b) A voice clip of 291,658 bytes of 16 kHz mono PCM16 completes. What `durationSeconds` does the server report, and which close code follows?

