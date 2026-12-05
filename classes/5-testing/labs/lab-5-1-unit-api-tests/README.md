# Lab 5.1: Unit and API tests

**Goal:** write a factory fixture, a parametrized table, a ProblemDetails test, an endpoint test with a spying fake ACL, and a respx retry test · **Time:** 40 min · **Files you'll edit:** `tests/conftest.py` (one fixture), `tests/test_lab5_1_unit_api.py`

## What you'll build

Today the app code is finished; you write the **tests**. In this lab you write five pieces, each showing one pytest idea from Lessons 5.1 and 5.2:

| You write | pytest idea | xUnit / .NET |
| --- | --- | --- |
| `api_client` in `conftest.py` | a factory fixture | a configurable `WebApplicationFactory` |
| `PRIORITY_CASES` + `test_compute_priority_table` | `parametrize` | `[Theory]` + `[InlineData]` |
| `test_validation_error_has_the_problem_details_shape` | `TestClient` | `HttpClient` from `CreateClient()` |
| `test_create_inspection_sends_one_work_order_to_the_acl` | `dependency_overrides` + a spy | `ConfigureTestServices` + `Verify` |
| `test_acl_client_retries_a_timeout_then_succeeds` | `respx` | WireMock.NET |

At the end, `make lab N=1` shows:

```text
================ 12 passed, 1 skipped, 244 deselected in 0.13s =================
================================= Lab progress =================================
  ✔ Lab 5.1   12/12 passing
```

## Before you start

- [ ] You've read [Lesson 5.1](../../lessons/01-pytest-for-xunit-people.md) and [Lesson 5.2](../../lessons/02-testing-fastapi.md).
- [ ] You're in `classes/5-testing/start`, and `make setup` has run. Search for `TODO(lab5.1)`: there are six markers, five in the test file and one in `conftest.py`.
- [ ] Docker isn't needed for this lab.
- [ ] Already given, so read them: the `settings`, `fake_acl`, `app` and `client` fixtures in `tests/conftest.py`; `valid_inspection()` in `tests/fakes.py` (a valid request body; keyword arguments replace fields); `FakeAclClient` and its `calls` list in `app/services/fake_acl.py`; `compute_priority` in `app/services/triage.py`.

Run `make lab N=1` now:

```text
FAILED tests/test_lab5_1_unit_api.py::test_compute_priority_table[todo-add-rows]
FAILED tests/test_lab5_1_unit_api.py::test_acl_client_retries_a_timeout_then_succeeds
ERROR tests/test_lab5_1_unit_api.py::test_validation_error_has_the_problem_details_shape
ERROR tests/test_lab5_1_unit_api.py::test_create_inspection_sends_one_work_order_to_the_acl
============ 2 failed, 1 skipped, 244 deselected, 2 errors in 0.20s ============
================================= Lab progress =================================
  ✘ Lab 5.1   0/4 passing   (4 to go)
```

Two tests **fail** with their own TODO. Two more **error**: an error means a fixture broke in setup, before the test body ran. Their message is `NOT DONE YET → TODO(lab5.1): Write the api_client factory fixture.`, so that's Step 1. The `1 skipped` in every run is the optional WebRTC test file (Lab 4.4), which skips itself when its packages aren't installed.

## Steps

### Step 1: The `api_client` factory fixture

Open `tests/conftest.py` and find `# TODO(lab5.1): Write the api_client factory fixture.` The fixture **returns a function**. Each test calls it to get a `TestClient` on a fresh app, with the ACL it chooses and any settings changed:

```python
client = api_client()                                   # the fake ACL, test settings
client = api_client(acl=my_spy, max_image_bytes=1_000)  # your ACL, one setting changed
```

Follow the three numbered comments. Two Python details help here. `settings.model_copy(update=changes)` makes a copy of a Pydantic model with some fields changed. `**changes` collects every extra keyword argument into a dict, like `params` with names. The fixture must also close every client it opened, after the test.

<details><summary>Hint</summary>

Inside the fixture, keep a list, `opened: list[TestClient] = []`, and define an inner function `def make(acl: Any = None, **changes: Any) -> TestClient:`. In it, build `create_app(test_settings)`, set the two `dependency_overrides` (copy the given `app` fixture just above), and use `lambda: acl or FakeAclClient()` for the ACL. `test_client.__enter__()` is what `with TestClient(app) as test_client:` does when it enters. Then `yield make`, and after the `yield`, loop over `opened` and call `__exit__(None, None, None)`.
</details>

<details><summary>Show the answer</summary>

```python
    opened: list[TestClient] = []

    def make(acl: Any = None, **changes: Any) -> TestClient:
        test_settings = settings.model_copy(update=changes)
        application = create_app(test_settings)
        application.dependency_overrides[get_settings] = lambda: test_settings
        application.dependency_overrides[get_acl_client] = lambda: acl or FakeAclClient()
        test_client = TestClient(application)
        test_client.__enter__()
        opened.append(test_client)
        return test_client

    yield make
    for test_client in opened:
        test_client.__exit__(None, None, None)
```
</details>

Check:

```bash
uv run pytest -m lab5_1
```

```text
================= 4 failed, 1 skipped, 244 deselected in 0.17s =================
```

No more errors: the two tests that use `api_client` now reach their own `NOT DONE YET`.

### Step 2: The test body for the priority table

Open `tests/test_lab5_1_unit_api.py` and find `# TODO(lab5.1): Check compute_priority for each row.` The table above it, `PRIORITY_CASES`, has one placeholder row so far. Write the body first; Step 3 fills the table. pytest passes one row's values as the three parameters: `severity`, `symptoms` and `expected`.

<details><summary>Hint</summary>

Two lines. `actual = compute_priority(Severity(severity), symptoms)`, then `assert actual == Priority(expected), f"..."`. `Severity("high")` turns the string into the enum, like `Enum.Parse<Severity>("high")`. Put `severity`, `symptoms` and `actual` in the message, so a red row explains itself without a debugger.
</details>

Check:

```bash
uv run pytest -m lab5_1 -k compute_priority
```

```text
================= 1 passed, 1 skipped, 247 deselected in 0.10s =================
```

### Step 3: Fill in the table

Find `# TODO(lab5.1): Fill in the priority table: (severity, symptoms, expected priority).` Replace the `todo-add-rows` placeholder with one row per rule. The rules are in `compute_priority` in `app/services/triage.py` (read `BASE_PRIORITY` and `DANGER_WORDS` there), and in Class 1's Lab 1.3:

- critical → P1, high → P2, medium → P3, low → P4;
- a symptom containing "smoke", "burning" or "sparking" moves it up one level;
- never above P1;
- the words match in any case, and inside longer words.

Give each row an `id=`. It becomes the test's name, so a red row says which rule broke.

<details><summary>Hint</summary>

Start with the four plain severities, using a harmless symptom like `"PA fan alarm"`. Then one row for each trigger word, one with capitals (`"SPARKING at the feeder"`), one at critical with a trigger (still P1), and one where the word is part of a longer one (`"Smokey cabinet door"`). Nine rows in all.
</details>

<details><summary>Show the answer</summary>

```python
PRIORITY_CASES = [
    pytest.param("critical", ["PA fan alarm"], "P1", id="critical-is-p1"),
    pytest.param("high", ["PA fan alarm"], "P2", id="high-is-p2"),
    pytest.param("medium", ["PA fan alarm"], "P3", id="medium-is-p3"),
    pytest.param("low", ["Fan noisy"], "P4", id="low-is-p4"),
    pytest.param("medium", ["Smoke from the PA shelf"], "P2", id="smoke-moves-up"),
    pytest.param("low", ["Burning smell near PSU"], "P3", id="burning-moves-up"),
    pytest.param("high", ["SPARKING at the feeder"], "P1", id="any-case-moves-up"),
    pytest.param("critical", ["Smoke and sparking"], "P1", id="never-above-p1"),
    pytest.param("medium", ["Smokey cabinet door", "Tx power low"], "P2", id="substring"),
]
```
</details>

Check:

```bash
uv run pytest -m lab5_1 -k compute_priority -v
```

```text
tests/test_lab5_1_unit_api.py::test_compute_priority_table[critical-is-p1] PASSED [ 11%]
tests/test_lab5_1_unit_api.py::test_compute_priority_table[high-is-p2] PASSED [ 22%]
tests/test_lab5_1_unit_api.py::test_compute_priority_table[medium-is-p3] PASSED [ 33%]
tests/test_lab5_1_unit_api.py::test_compute_priority_table[low-is-p4] PASSED [ 44%]
tests/test_lab5_1_unit_api.py::test_compute_priority_table[smoke-moves-up] PASSED [ 55%]
tests/test_lab5_1_unit_api.py::test_compute_priority_table[burning-moves-up] PASSED [ 66%]
tests/test_lab5_1_unit_api.py::test_compute_priority_table[any-case-moves-up] PASSED [ 77%]
tests/test_lab5_1_unit_api.py::test_compute_priority_table[never-above-p1] PASSED [ 88%]
tests/test_lab5_1_unit_api.py::test_compute_priority_table[substring] PASSED [100%]
================= 9 passed, 1 skipped, 247 deselected in 0.10s =================
```

One test function, nine tests: 9 rows if you follow the hint. **Your row count drives the totals.** Each extra row is one more test, so it adds one to every later total that includes Lab 5.1 (`make lab N=1`, `make check`, `make test-all`, the `unit` job of `make ci-local`), and it changes the `deselected` number of the other labs' runs. The totals in this course assume 9 rows.

### Step 4: The ProblemDetails shape

Find `# TODO(lab5.1): Check the whole ProblemDetails shape.` The C# client parses our errors in one place, so the **whole** shape is the contract: the status, the content type, every key, the echoed correlation id, and exactly which fields failed.

<details><summary>Hint</summary>

`response.headers["content-type"]` must be `application/problem+json`, not `application/json`. For the keys, a set test reads well: `expected_keys <= set(problem)` ("every expected key is present"), with `expected_keys - set(problem)` in the message. The error fields are camelCase on the wire: `{error["field"] for error in problem["errors"]} == {"siteId", "severity"}`. Use `==` here, not `<=`: exactly these two, nothing more.
</details>

<details><summary>Show the answer</summary>

```python
    client = api_client()
    body = valid_inspection(siteId="SITE-42", severity="urgent")
    response = client.post(URL, json=body, headers={"X-Correlation-ID": "lab51-trace"})
    assert response.status_code == 422
    assert response.headers["content-type"] == "application/problem+json"
    problem = response.json()
    expected_keys = {"type", "title", "status", "detail", "instance", "correlationId", "errors"}
    assert expected_keys <= set(problem), f"Missing keys: {expected_keys - set(problem)}"
    assert problem["type"] == "https://fielddx.example/problems/validation-error"
    assert problem["status"] == 422 and problem["instance"] == URL
    assert problem["correlationId"] == "lab51-trace" == response.headers["X-Correlation-ID"]
    assert {error["field"] for error in problem["errors"]} == {"siteId", "severity"}
    assert all(error["message"] for error in problem["errors"]), "Every error needs a message"
```

`a == b == c` is a chained comparison: both `a == b` and `b == c` must hold.
</details>

Check:

```bash
uv run pytest -m lab5_1 -k problem_details
```

```text
================= 1 passed, 1 skipped, 255 deselected in 0.11s =================
```

### Step 5: What the endpoint sent the ACL (a spy)

Find `# TODO(lab5.1): Check what the endpoint sent the fake ACL.` `FakeAclClient` records every call in `acl.calls`. Each item is a `RecordedCall` with `request` (the `WorkOrderCreate`), `correlation_id` and `idempotency_key`. Act first, then look at what was recorded: that's a spy.

<details><summary>Hint</summary>

`acl = FakeAclClient()` and `client = api_client(acl=acl)`. Post `valid_inspection(severity="medium", symptoms=["Burning smell"])` with both headers. "Burning" moves medium up to P2. Assert the 201 body first (`response.text` in the message shows the error if it isn't 201), then `len(acl.calls) == 1`, then `call = acl.calls[0]` and its fields. `call.request` uses Python names: `site_id`, `equipment_serial`, `priority` and `inspection_id`. Compare `str(call.request.inspection_id)` with the response's `inspectionId`.
</details>

Check:

```bash
uv run pytest -m lab5_1 -k work_order
```

```text
================= 1 passed, 1 skipped, 255 deselected in 0.11s =================
```

### Step 6: A timeout, then a retry that succeeds (respx)

Find `# TODO(lab5.1): Retry after a timeout, then succeed.` This test uses the **real** `AclClient`, with respx in place of the C# service. The first attempt times out, the second gets a 201. The test is `async def`, and `@respx.mock` is already on it.

You need a `WorkOrderCreate` to send. `WorkOrderCreate.model_validate({...})` builds one from a camelCase dict: `inspectionId`, `siteId`, `equipmentSerial`, `priority` and `summary`.

<details><summary>Hint</summary>

The route: `respx.post(f"{ACL_BASE_URL}{WORK_ORDERS_PATH}").mock(side_effect=[httpx.ConnectTimeout("slow"), httpx.Response(201, json=WORK_ORDER_JSON)])`. Then `async with AclClient(ACL_BASE_URL, max_attempts=3, backoff_seconds=0) as client:` and `await client.create_work_order(request, correlation_id=..., idempotency_key="lab51-key")`. `backoff_seconds=0` keeps the test fast. Afterwards: `route.call_count == 2`; `{call.request.headers["Idempotency-Key"] for call in route.calls} == {"lab51-key"}` (a set with one item means every attempt used the same key); and `json.loads(route.calls.last.request.content)` has the camelCase key `equipmentSerial`.
</details>

<details><summary>Show the answer</summary>

```python
    route = respx.post(f"{ACL_BASE_URL}{WORK_ORDERS_PATH}").mock(
        side_effect=[httpx.ConnectTimeout("slow"), httpx.Response(201, json=WORK_ORDER_JSON)]
    )
    request = WorkOrderCreate.model_validate(
        {
            "inspectionId": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
            "siteId": "SITE-0042",
            "equipmentSerial": "NW-7Q2K9P4M",
            "priority": "P2",
            "summary": "RX-200: PA fan alarm",
        }
    )
    async with AclClient(ACL_BASE_URL, max_attempts=3, backoff_seconds=0) as client:
        work_order = await client.create_work_order(
            request, correlation_id="lab51-trace", idempotency_key="lab51-key"
        )
    assert work_order.work_order_id == "WO-000777"
    assert route.call_count == 2, (
        f"One timeout, one retry: expected 2 calls, saw {route.call_count}"
    )
    keys = {call.request.headers["Idempotency-Key"] for call in route.calls}
    assert keys == {"lab51-key"}, "A retry must reuse the same Idempotency-Key"
    assert "equipmentSerial" in json.loads(route.calls.last.request.content)
```
</details>

Check:

```bash
uv run pytest -m lab5_1 -k retries
```

```text
================= 1 passed, 1 skipped, 255 deselected in 0.12s =================
```

pytest captures the log of a passing test, so you don't see the retry yet. Add `-o log_cli=true` (or `-s`) to the command and the log shows it, as in Class 1: `ACL attempt 1/3 failed (ConnectTimeout); retrying in 0.00s correlation_id=lab51-trace`.

## Check your work

```bash
make lab N=1
```

```text
================ 12 passed, 1 skipped, 244 deselected in 0.13s =================
================================= Lab progress =================================
  ✔ Lab 5.1   12/12 passing
```

Twelve tests: nine table rows and three API tests. Nothing here needed a server, a network or Docker. All of it also runs in the CI `unit` job (Lab 5.4).

## Stretch goals (if you finish early)

- Use the factory with a setting change: `api_client(max_image_bytes=10)`, then upload `make_png()` from `tests/fakes.py` (any real PNG is bigger than 10 bytes) to `/api/v1/inspections/<any uuid>/images` and assert a 413 with type `payload-too-large`.
- Add a respx test where every attempt returns 503: the client raises `UpstreamUnavailableError`, and `route.call_count == 3`. Use `pytest.raises(UpstreamUnavailableError)`, pytest's `Assert.ThrowsAsync`.
- Add a test that a 404 from the ACL is **not** retried: `route.call_count == 1` and `UnknownSiteError`.

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `ERROR at setup of test_validation_error_...` with `NOT DONE YET → TODO(lab5.1): Write the api_client factory fixture.` | Step 1 isn't done | Write the `api_client` fixture in `tests/conftest.py` |
| `AttributeError: 'function' object has no attribute 'post'` | `client = api_client` (the factory itself) | Call it: `client = api_client()` |
| `in "parametrize" the number of names (3): ... must be equal to the number of values (2)`, then `Interrupted: 1 error during collection` | A table row is missing a value, and a collection error stops the whole run | Give every row three values: severity, symptoms (a list), expected |
| `AssertionError: assert 'application/problem+json' == 'application/json'` | Wrong content type expected | ProblemDetails is `application/problem+json` |
| `assert {'severity', 'siteId'} == {'severity', 'site_id'}` | Python names in the expectation | The wire uses camelCase: `siteId` |
| `respx.models.AllMockedAssertionError: RESPX: <Request('POST', 'http://acl.test/acl/v1/work-orders')> not mocked!` | The route's URL doesn't match the request | Build it from the constants: `f"{ACL_BASE_URL}{WORK_ORDERS_PATH}"` |
| `RuntimeError: coroutine raised StopIteration` after `ACL attempt 1/3 failed (ConnectTimeout)` | The `side_effect` list has one item, but the client retried | One item per attempt: the timeout, then the 201 response |
| `httpx.ConnectError: [Errno 8] nodename nor servname provided`, then `UpstreamUnavailableError: The work-order system did not answer after 3 attempts.` | No `@respx.mock`: the client tried the real network | Keep the `@respx.mock` decorator on the test |
| The retry test is slow: `--durations=1` shows about 0.2 s or more for its `call` (it should be about 0.02 s) | Real backoff between attempts | `AclClient(..., backoff_seconds=0)` |
| `fixture 'fake_acI' not found` | A typo in a fixture parameter's name | Copy the name from `tests/conftest.py`; the error lists the available fixtures |
