# Lab 1.3: Inspection intake API

**Goal:** accept a technician's inspection, reject bad input with 422, compute its priority and register a work order · **Time:** 40 min · **Files you'll edit:** `app/models/inspection.py`, `app/services/triage.py`, `app/api/inspections.py`

## What you'll build

The first real endpoint of the Field Diagnosis Assistant: `POST /api/v1/inspections`. Pydantic checks the body. Your validators tidy the symptoms and reject times in the future. Your triage rules give the work a priority, and the endpoint registers a work order with the ACL (the built-in fake for now).

```bash
curl -s -X POST localhost:8000/api/v1/inspections -H "Content-Type: application/json" \
  -d @../../../data/samples/inspection-valid.json
```

```json
{"inspectionId":"6d67931c-147d-4a00-824e-6ae6aa25d77d","status":"registered","priority":"P2","workOrderId":"WO-602695","receivedAt":"2026-11-27T11:13:25.242944Z","correlationId":"26919f81-8cf9-4587-b832-7bfda1d7d749"}
```

Priorities follow one rule. Critical gives P1, high P2, medium P3 and low P4. Then move up one level (never above P1) if any symptom mentions "smoke", "burning" or "sparking", ignoring case.

## Before you start

- [ ] You've read [Lesson 1.4](../../lessons/04-fastapi-and-pydantic.md).
- [ ] You're in `classes/1-fastapi-pydantic/start`. Search for `TODO(lab1.3)`: there are seven markers in three files.
- [ ] Optional: run `make run` in a second terminal. It reloads when you save a file. Right now, posting `inspection-valid.json` gives `Internal Server Error`. The server log ends with `NotImplementedError: TODO(lab1.3): Register a work order and return the response.`

Run `make lab N=3` now. Three tests already pass: FastAPI rejects bad fields by itself, and invalid input never reaches the ACL.

## Steps

### Step 1: Clean up symptoms

Technicians type `"  PA fan  alarm"` and `"pa fan alarm"` in the same list. Turn the list into tidy, unique texts: trim, squeeze inner spaces to one, and drop repeats ignoring case. Keep the first spelling and the original order.

In `app/models/inspection.py`:

1. Find `# TODO(lab1.3): Trim, squeeze spaces and drop repeated symptoms.` and write `clean_symptoms`.
2. Find `# TODO(lab1.3): Return clean_symptoms(value) so every request gets tidy symptoms.` in the `_clean_symptoms` validator. Replace the stub's `return value`.

<details><summary>Hint</summary>

`" ".join(text.split())` trims and squeezes spaces in one go. Keep a `set` of the lowercase texts you've already seen, and a list for the results. An entry that's empty after cleaning should be skipped. Note that this is not Lab 1.1's `normalize_symptoms`: here you keep the original case.
</details>

Check:

```bash
uv run pytest -m lab1_3 -k symptoms
```

```text
2 passed, 68 deselected
```

### Step 2: Reject times in the future

A future `observedAt` means a wrong device clock. Reject it, but allow 2 minutes of drift (`CLOCK_SKEW`), because phones are rarely exact.

In the same file:

1. Find `# TODO(lab1.3): Raise ValueError if observed_at is in the future.` and write `ensure_not_in_future`.
2. Find `# TODO(lab1.3): Return ensure_not_in_future(value) so future times are rejected.` in `_not_in_future`.

<details><summary>Hint</summary>

`current = now or datetime.now(UTC)`. Then, if `observed_at > current + CLOCK_SKEW`, raise `ValueError` with a message that tells the technician what to fix. Otherwise return `observed_at` unchanged. Use `datetime.now(UTC)`, not `datetime.now()`. A naive time can't be compared with an aware one.
</details>

Check: `uv run pytest -k future` → `2 passed, 68 deselected`

With `make run` going, a future time now gets a 422. Pydantic puts `Value error, ` in front of your message:

```json
{"detail":[{"type":"value_error","loc":["body","observedAt"],"msg":"Value error, observedAt is in the future. Check the device clock.","input":"2030-01-01T00:00:00Z","ctx":{"error":{}}}]}
```

### Step 3: Compute the priority

In `app/services/triage.py`, find `# TODO(lab1.3): Map severity to a priority, then bump it if needed.` The file already gives you `BASE_PRIORITY`, `DANGER_WORDS` and `PRIORITY_ORDER`.

<details><summary>Hint</summary>

Start with `priority = BASE_PRIORITY[severity]`. To test for danger words, use `any(word in symptom.lower() for symptom in symptoms for word in DANGER_WORDS)`. To move up one level, find the index in `PRIORITY_ORDER` and take the item one to the left. Use `max(index - 1, 0)`, because index `-1` would wrap round to P4.
</details>

Check: `uv run pytest -k compute_priority` → `3 passed, 67 deselected`

### Step 4: Make a stable inspection ID

If the client sends an `Idempotency-Key` header, the same key must always give the same ID. That makes a retried POST safe. With no key, use a random ID.

In `app/services/triage.py`, find `# TODO(lab1.3): Return uuid5(namespace, key), or uuid4 if no key.`

<details><summary>Hint</summary>

`uuid.uuid5(INSPECTION_ID_NAMESPACE, idempotency_key)` if there's a key, else `uuid.uuid4()`. `if idempotency_key:` is fine here, because an empty key is no use anyway.
</details>

Check: `uv run pytest -k make_inspection_id` → `1 passed, 69 deselected`

### Step 5: Write the endpoint

In `app/api/inspections.py`, find `# TODO(lab1.3): Register a work order and return the response.` FastAPI has already validated `body` before this line runs. The ACL client and the correlation ID arrive by `Depends`.

<details><summary>Hint</summary>

Follow the three numbered comments. Build a `WorkOrderCreate` with `inspection_id`, `site_id=body.site_id`, `equipment_serial=body.equipment.serial_number`, `priority` and `summary=build_summary(body)`. `await` the call to `acl.create_work_order(...)`. Its two keyword-only arguments are `correlation_id` and `idempotency_key`. Return an `InspectionResponse` that uses `work_order.work_order_id` and `received_at=datetime.now(UTC)`. Don't catch `UnknownSiteError`: the given error handler turns it into a 422.
</details>

<details><summary>Show the answer</summary>

```python
    inspection_id = make_inspection_id(idempotency_key)
    priority = compute_priority(body.severity, body.symptoms)
    work_order = await acl.create_work_order(
        WorkOrderCreate(
            inspection_id=inspection_id,
            site_id=body.site_id,
            equipment_serial=body.equipment.serial_number,
            priority=priority,
            summary=build_summary(body),
        ),
        correlation_id=correlation_id,
        # No key from the client? The inspection id is still unique, so the ACL can
        # de-duplicate our own retries.
        idempotency_key=idempotency_key or str(inspection_id),
    )
    return InspectionResponse(
        inspection_id=inspection_id,
        status="registered",
        priority=priority,
        work_order_id=work_order.work_order_id,
        received_at=datetime.now(UTC),
        correlation_id=correlation_id,
    )
```
</details>

Check: `make lab N=3` (next section).

## Check your work

```bash
make lab N=3
```

```text
====================== 15 passed, 55 deselected in 0.05s =======================
================================= Lab progress =================================
  ✔ Lab 1.3   15/15 passing
```

Then try it by hand with `make run` going. Run these from `start/`; your IDs will differ.

```bash
curl -s -X POST localhost:8000/api/v1/inspections -H "Content-Type: application/json" \
  -d @../../../data/samples/inspection-smoke.json
```

```json
{"inspectionId":"b370b637-71ea-45c7-9453-b6b825bbd2c6","status":"registered","priority":"P2","workOrderId":"WO-881653","receivedAt":"2026-11-27T11:13:25.252174Z","correlationId":"72a05579-900b-4824-b232-69ff5a922549"}
```

Medium severity alone gives P3. "Burning smell near PSU" bumped it to P2.

Send the same `Idempotency-Key` twice. Both answers have the same `inspectionId` and `workOrderId`:

```bash
for i in 1 2; do curl -s -X POST localhost:8000/api/v1/inspections -H "Content-Type: application/json" \
  -H "Idempotency-Key: demo-key-1" -d @../../../data/samples/inspection-valid.json; echo; done
```

```text
{"inspectionId":"df9a59d6-a37f-580b-8c16-4e78fad25633","status":"registered","priority":"P2","workOrderId":"WO-015633",...}
{"inspectionId":"df9a59d6-a37f-580b-8c16-4e78fad25633","status":"registered","priority":"P2","workOrderId":"WO-015633",...}
```

`inspection-unknown-site.json` (SITE-9999) gets a 422 ProblemDetails with `"type":"https://fielddx.example/problems/unknown-site"`. `inspection-invalid.json` still gets FastAPI's default `{"detail": [...]}` body with eight errors. You change that shape in Lab 1.4.

You can also use `/docs`: open `POST /api/v1/inspections`, click **Try it out**, paste a sample, and **Execute**.

## Stretch goals (if you finish early)

- Add `"short circuit"` to the danger words. Write a test for it in `tests/test_lab1_3_intake_api.py` first, and watch it fail.
- Post `inspection-valid.json` with `"notes"` longer than 2,000 characters. Which constraint rejects it, and where is it declared?
- Open `/openapi.json` and find how `InspectionRequest.siteId` is described. Where did the pattern come from?

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `500 Internal Server Error` and `NotImplementedError: TODO(lab1.3): Register a work order and return the response.` in the server log | Step 5 isn't done yet | Write the endpoint body |
| `AssertionError: InspectionRequest kept the raw symptoms. Return clean_symptoms(value) in the validator` | The validator still returns `value`, or returns nothing | `return clean_symptoms(value)` |
| `TypeError: can't compare offset-naive and offset-aware datetimes` | You used `datetime.now()` | `datetime.now(UTC)` |
| `AssertionError: assert <Priority.P3: 'P3'> == <Priority.P2: 'P2'>` in the danger-words test | The word check is case-sensitive | Compare against `symptom.lower()` |
| `AssertionError: assert <Priority.P4: 'P4'> == <Priority.P1: 'P1'>` | Index `-1` wrapped round to P4 | `PRIORITY_ORDER[max(index - 1, 0)]` |
| `AssertionError: The same key must give the same id (uuid5)` | You used `uuid4()` even with a key | `uuid.uuid5(INSPECTION_ID_NAMESPACE, idempotency_key)` |
| `AttributeError: 'coroutine' object has no attribute 'work_order_id'` | A missing `await` on `acl.create_work_order(...)` | `work_order = await acl.create_work_order(...)` |
| `AssertionError: receivedAt must be UTC, e.g. datetime.now(UTC)` | `datetime.now()` gives a local time with no zone | `received_at=datetime.now(UTC)` |
| `TypeError: idempotency_key must be a string. Use idempotency_key or str(inspection_id)` | You passed the client's header as is, and it was `None` because no key was sent | `idempotency_key=idempotency_key or str(inspection_id)` |
| `AssertionError: Pass the client's Idempotency-Key to the ACL` | You always sent `str(inspection_id)` | `idempotency_key=idempotency_key or str(inspection_id)` |
