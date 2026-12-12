# Day 1 build path: Build the Inspection API

> **How this page works.** Each lab is split into **nuggets**: one small change, one check, then the next. Work from top to bottom, in `classes/1-fastapi-pydantic/start`. When a nugget isn't enough, its lab README has the full explanation.

| Mark | What you do |
| --- | --- |
| **Build** | Write it yourself. Hints and Claude Code can help you get there. |
| **Together** | The trainer writes it on the projector and explains each line. You type along. |
| **Paste and explain** | The code is long or fiddly, so the trainer shares it. Paste it, run the check, then answer the *Explain it back* question out loud. |
| **See it** | Run something and look at the result. |
| **Bonus** | Only if you're ahead. |

**Everyone follows the same path.** Each lab has a **catch-up point**. If you're behind at that minute, ask the trainer for the code of the nuggets you haven't finished, paste it, then carry on with the room. Pasting is never a fail: run the check and make sure you can explain the code.

**Day 1 starts in the [workbook](WORKBOOK.md).** Its Parts 1 and 2 are Lab 1.0, a small site directory that teaches Pydantic and FastAPI one step at a time (Steps 1.0.1 to 1.0.11, `make lab N=0`). It isn't split into nuggets here. Lab 1.1 is optional practice, and nugget 1.5.3, the audio WebSocket, is a bonus.

**Claude Code** is your tutor, not your typist: see [using Claude Code in class](../../reference/claude-code-in-class.md).

**By the end of the day, your app** accepts a technician's inspection, rejects bad input with clear errors, gives it a priority, opens a work order in the C# system (a built-in fake in the labs; the trainer shows the real mock), and takes rack photos and voice audio.

---

## Lab 1.1: Python warm-up drills · 35 min

[Full lab](labs/lab-1-1-python-warmup/README.md) · File: `drills/python_drills.py` · Progress: `make lab N=1`

**Optional practice:** not in the timed day. Do it at home or when you finish early.

**Catch-up point at minute 22:** be on 1.1.5. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 1.1.1 Parse a firmware version · Build · 5 min

Turn `"R02.07.00"` into the tuple `(2, 7, 0)`. Anything else is an error.

- **TODO:** `Drop the leading "R", split on "." and return three ints.`
- **Check:** `uv run pytest -k parse_firmware` → `5 passed`

**Ask Claude:** "What's the C# equivalent of a Python tuple, and where is it different?"

### 1.1.2 Tidy the symptom list · Build · 5 min

Trim, lowercase, and drop blanks and repeats, keeping the order.

- **TODO:** `Trim, lowercase and dedupe the symptoms.`
- **Check:** `uv run pytest -k normalize` → `1 passed`

### 1.1.3 Count by severity · Build · 5 min

How many inspections of each severity came in today? One line of Python answers it.

- **TODO:** `Count each "severity" value; return a plain dict.`
- **Check:** `uv run pytest -k count_by_severity` → `2 passed`

### 1.1.4 Is this unit legacy? · Build · 5 min

A property on a dataclass. Reuse 1.1.1.

- **TODO:** `Return True if the firmware major is below 2.`
- **Check:** `uv run pytest -k equipment` → `2 passed`

### 1.1.5 Load a site config safely · Build · 5 min

Read a JSON file, and wrap failures in our own error, keeping the original as the cause.

- **TODO:** `Read the JSON file; wrap failures in SiteConfigError.`
- **Check:** `uv run pytest -k load_site_config` → `2 passed`

**Explain it back:** what does `from exc` add when the error is printed?

### 1.1.6 Top N · Build · 5 min

Which symptoms come up most often? Sort the counts and keep the top few.

- **TODO:** `Sort by count (high to low), then name; keep n.`
- **Check:** `uv run pytest -k top_n` → `1 passed`

**Explain it back:** why `-pair[1]` and not `reverse=True`?

**Your Python is warmed up.** `make lab N=1` → `✔ Lab 1.1 13/13 passing`.

---

## Lab 1.2: Async drills · 25 min

[Full lab](labs/lab-1-2-async-drills/README.md) · File: `drills/async_drills.py` · Progress: `make lab N=2`

**Catch-up point at minute 13:** the room builds 1.2.4 together, so finish 1.2.1 to 1.2.3 by then. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 1.2.1 Run many fetches at once · Build · 5 min

`asyncio.gather` is Python's `Task.WhenAll`.

- **TODO:** `Run every fetch at once with asyncio.gather.`
- **Check:** `uv run pytest -k fetch_all` → `2 passed`

**Ask Claude:** "What does the `*` do in `gather(*...)`?"

### 1.2.2 Give up after a timeout · Build · 4 min

A site that doesn't answer shouldn't hold up the whole request. Wait a set time, then move on.

- **TODO:** ``Return the status, or None after `timeout` seconds.``
- **Check:** `uv run pytest -k fetch_with_timeout` → `2 passed`

### 1.2.3 Move blocking work off the event loop · Build · 2 min

Some libraries block (file reads, image work). Run them on a worker thread so other requests keep moving.

- **TODO:** `Run func on a worker thread with asyncio.to_thread.`
- **Check:** `uv run pytest -k run_blocking` → `2 passed`

### 1.2.4 Limit how many run at once · Together · 6 min

`asyncio.Semaphore` is `SemaphoreSlim`.

- **TODO:** `Limit concurrency with asyncio.Semaphore(limit).`
- **Check:** `uv run pytest -k bounded_gather` → `1 passed`

**Explain it back:** why are the jobs functions that *start* work, not coroutines that already exist?

**You can now run work side by side, with limits and timeouts.**

---

## Lab 1.3: Inspection intake API · 40 min

[Full lab](labs/lab-1-3-intake-api/README.md) · Files: `app/models/inspection.py`, `app/services/triage.py`, `app/api/inspections.py` · Progress: `make lab N=3`

**Catch-up point at minute 25:** be on 1.3.5. The endpoint is the goal, so ask for help early. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 1.3.1 Clean up the symptoms · Build · 7 min

Technicians type in a hurry. Tidy the symptoms before anything else sees them.

- **TODOs:** two in this file. First `Trim, squeeze spaces and drop repeated symptoms.`, then, in the `_clean_symptoms` validator, `Return clean_symptoms(value) so every request gets tidy symptoms.`
- **Check:** `uv run pytest -m lab1_3 -k symptoms` → `2 passed`

**Ask Claude:** "What is a Pydantic `field_validator`, compared with a C# data annotation?"

### 1.3.2 Reject times in the future · Build · 5 min

A device with a wrong clock can send a time in the future. Reject it, with a message that says why.

- **TODOs:** two in this file. First `Raise ValueError if observed_at is in the future.`, then, in the `_not_in_future` validator, `Return ensure_not_in_future(value) so future times are rejected.`
- **Check:** `uv run pytest -k future` → `2 passed`

### 1.3.3 Compute the priority · Build · 6 min

Severity gives a starting priority. A danger word, such as "smoke", bumps it up one level.

- **TODO:** `Map severity to a priority, then bump it if needed.`
- **Check:** `uv run pytest -k compute_priority` → `3 passed`

### 1.3.4 A stable inspection ID · Build · 4 min

The same idempotency key always gives the same ID, so a retried POST makes no duplicate.

- **TODO:** `Return uuid5(namespace, key), or uuid4 if no key.`
- **Check:** `uv run pytest -k make_inspection_id` → `1 passed`

### 1.3.5 The endpoint · Build · 12 min

FastAPI has already checked the body before your code runs. You connect the pieces from 1.3.3 and 1.3.4.

- **TODO:** `Register a work order and return the response.` in `app/api/inspections.py`
- **Do:** (1) make the ID and the priority; (2) `await acl.create_work_order(...)`; (3) return an `InspectionResponse`.
- **Check:** `make lab N=3` → `✔ Lab 1.3 15/15 passing`

**Ask Claude:** "How is `Depends(get_acl_client)` like constructor injection in ASP.NET Core?"

### 1.3.6 See it in Swagger · See it · 3 min

Run `make run` and open <http://localhost:8000/docs>. Post an inspection, then post one with `"severity": "urgent"` and read the 422.

**Your app now takes an inspection, checks it, gives it a priority and opens a work order.**

---

## Lab 1.4: Contracts and the C# ACL · 45 min

[Full lab](labs/lab-1-4-acl-contracts/README.md) · Files: `app/middleware.py`, `app/errors.py`, `app/services/acl_client.py` · Progress: `make lab N=4`

**Catch-up point at minute 23:** the room builds 1.4.6 together. Be on it by then. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 1.4.1 Pick a safe correlation ID · Build · 3 min

Use the caller's correlation ID if it's safe, so one ID follows a request through both systems. Otherwise, make a new one.

- **TODO:** `Return the header if valid, else a new uuid4.`
- **Check:** `uv run pytest -k resolve_correlation_id` → `1 passed`

### 1.4.2 The correlation-ID middleware · Paste and explain · 4 min

Every request gets an ID. It goes into the log lines and back in the response header.

- **TODO:** `Resolve the id, store it, call the endpoint, echo the header and log.`
- **Check:** `uv run pytest -k "correlation and not retry"` → `4 passed`
- **Paste:** the trainer shares the code.

**Explain it back:** why does the code reset `correlation_id_var` in `finally`?

### 1.4.3 Field paths for errors · Paste and explain · 4 min

Turn `("body", "equipment", "serial_number")` into `"equipment.serialNumber"`, the name the C# client knows.

- **TODO:** `Join the loc parts into a dotted camelCase path.`
- **Check:** `uv run pytest -k field_path` → `1 passed`
- **Paste:** the trainer shares the code.

**Explain it back:** what does `symptoms[0]` mean in an error, and where does the `0` come from?

### 1.4.4 Validation errors as ProblemDetails · Build · 6 min

One error format for every failure, like ASP.NET Core's `ProblemDetails`.

- **TODOs:** `Return a 422 ProblemDetails with an errors list.`, then `Also register handle_validation_error and handle_unexpected_error.` (add the first of the two lines now).
- **Check:** `uv run pytest -k problem_details` → `2 passed`

### 1.4.5 Unexpected errors as a safe 500 · Build · 3 min

The stack trace goes to the log, never to the caller.

- **TODOs:** `Log it, then return a 500 internal-error problem.`, then go back to `register_error_handlers`, add the second line, and delete the `pass`.
- **Check:** `uv run pytest -k unexpected` → `1 passed`

### 1.4.6 Retry only when it's safe · Together · 7 min

Retry timeouts and 503s with growing waits. Give up with a 503 of our own.

- **TODO:** `Retry _post_work_order; give up with a 503.`
- **Check:** `make lab N=4` (the retry tests pass after 1.4.7)
- **Full code:** [Lab 1.4, Step 6](labs/lab-1-4-acl-contracts/README.md#step-6-retry-the-acl-call-safely)

**Explain it back:** why is it safe to retry this POST? (Hint: the idempotency key.)

### 1.4.7 One POST, and what each answer means · Build · 5 min

Send one request to the C# ACL, then turn its answer into something our code understands: retry, unknown site or success.

- **TODO:** `POST once with both headers; map the status.`
- **Check:** `uv run pytest -k acl_client` → `5 passed`

### 1.4.8 Trace one request, then watch the C# side · See it · 7 min

One ID follows a request through every log. That's how support finds a failed call.

With `make run` going, open <http://localhost:8000/docs> and post `inspection-valid.json` with `"severity": "urgent"`. The 422 lists the bad field and has a `correlationId`. Find the same ID in your `make run` terminal.

- **Check:** the 422's `errors` has `"field": "severity"`, and its `correlationId` appears in the API log.

Then watch the trainer's demo on the projector: the real mock C# ACL fails twice, our client retries with the same `Idempotency-Key`, and both logs show the same correlation ID. (Optional, with Docker: `make acl-up`, then `uv run pytest -m integration` → `5 passed`.)

**Your app now speaks to the C# side safely: one error format, traceable requests, and retries that never duplicate.**

---

## Lab 1.5: Image upload and audio streaming · 40 min

[Full lab](labs/lab-1-5-media-streaming/README.md) · Files: `app/services/media.py`, `app/api/media.py` · Progress: `make lab N=5`

**Catch-up point at minute 17:** the room builds 1.5.3 together. Finish 1.5.1 and 1.5.2 by then. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 1.5.1 Check the magic bytes · Build · 5 min

Don't trust the file name or the content type. Check the first bytes of the file.

- **TODO:** `Return the image type from the magic bytes.`
- **Check:** `uv run pytest -k sniff` → `2 passed`

### 1.5.2 The upload endpoint · Build · 10 min

A technician uploads a rack photo. Check its size and its real type before you trust it.

- **TODO:** `Read, check and describe the uploaded image.`
- **Check:** `uv run pytest -k upload` → `6 passed`

### 1.5.3 The audio WebSocket loop · Together · 15 min

Receive audio in binary chunks, acknowledge each one, and finish on `{"type": "end"}`.

- **TODO:** `Accept the socket, then run the audio protocol loop.`
- **Check:** `uv run pytest -k audio` → `4 passed`
- **Full code:** [Lab 1.5, Step 3](labs/lab-1-5-media-streaming/README.md#step-3-the-audio-websocket-loop)

<details><summary>The shape of the loop</summary>

```python
await websocket.accept()
buffer = AudioBuffer()
while True:
    message = await websocket.receive()
    # disconnect -> return
    # bytes      -> check limits, buffer.add(chunk), send an AudioAck
    # "end" text -> send buffer.complete_message(), close normally
    # anything else -> send an error and close
```

</details>

**Explain it back:** why does the server send an ack for every chunk?

### 1.5.4 Send a photo and some audio · See it · 5 min

With `make run` going, in a second terminal:

```bash
curl -s -F "file=@../../../data/samples/rack-photo.png" \
  localhost:8000/api/v1/inspections/07debf4e-e9f5-4fe6-9fc9-e513a3f5cd43/images
uv run python -m scripts.send_audio ../../../data/samples/voice-question.pcm
```

The photo comes back described. The audio shows one `ack` per chunk, then `complete`. Then send `not-really-a-png.png` the same way as the photo (add `;type=image/png` after the file name) and read the 415.

**Your app now accepts photos safely and streams voice audio.**

---

## Final demo

`make check` shows every Day 1 lab green. In Swagger, show one valid inspection (201) and one useful 422. Then the trainer runs the full flow against the mock C# ACL, and you take the [quiz](quiz.md).

### Bonus

- The **Stretch goals** at the end of each lab README.
- Helping a neighbor: ask them questions, and don't type for them.
