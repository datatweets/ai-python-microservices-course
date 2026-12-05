# Lesson 5.3: Contract tests for the C# ACL bridge

> **In this lesson** you'll learn how three kinds of contract test keep the Python service and the C# side in step: an OpenAPI snapshot, payload rejection, and consumer contracts.
> **Time:** 10 min read + 5 min try-it · **You need:** Lesson 5.2 and Lab 5.1

## Why this matters

The C# team doesn't read our Python. They generate a client from our OpenAPI document with NSwag and call `CreateInspectionAsync`. If someone renames `workOrderId` in a Python refactor, every unit test still passes. Their build breaks, or worse, their code reads `null` in production. The project brief asks that AI payloads are **stable** before they reach the C# ACL bridge. A contract test is how we prove it.

## The idea

A **contract** is what two services agree on: paths, field names, types, required fields and error shapes. A **contract test** checks one side keeps its promise without starting the other side. We have three, one per direction.

| Test | Protects | Who relies on it | Where |
| --- | --- | --- | --- |
| OpenAPI snapshot | our API's shape | the C# client generated from it | Lab 5.2 |
| "invalid payload never reaches the ACL" | what we send on | the C# ACL (system of record) | Lab 5.2 |
| consumer contract (respx) | how we call the ACL | us, as the ACL's consumer | Class 1, Lab 5.1 |

### 1. The OpenAPI snapshot

A **snapshot test** keeps a reviewed copy of an output in git and fails when the output changes. Ours compares the live OpenAPI document (`create_app().openapi()`) with `contracts/openapi.snapshot.json`. The given `contract_differences` turns any difference into readable lines. Here is the real failure after renaming `work_order_id` to `work_order_number` in `InspectionResponse`:

```text
E   AssertionError: The API contract changed in 3 places (the C# client depends on it):
E       $.components.schemas.InspectionResponse.properties.workOrderId: removed
E       $.components.schemas.InspectionResponse.properties.workOrderNumber: added
E       $.components.schemas.InspectionResponse.required: ["inspectionId", "priority", "workOrderId", "receivedAt", "c -> ["inspectionId", "priority", "workOrderNumber", "receivedAt"
E     If this change is on purpose, run `make snapshot` and commit the new file.
```

(Long values are cut at 60 characters, so a line stays readable.)

The snapshot fails on **every** change, even a harmless one. That's the point: a contract change becomes a decision someone makes in a pull request, never an accident. When the change is on purpose:

```bash
make snapshot     # = uv run pytest tests/test_lab5_2_contracts.py --update-snapshot
git diff contracts/openapi.snapshot.json    # review it, then commit it with the code
```

`make snapshot` rewrites the file and the test **skips** with `Snapshot updated: openapi.snapshot.json. Review the git diff before you commit.` A run that rewrites the snapshot must never count as a pass. `UPDATE_SNAPSHOT=1` does the same as `--update-snapshot`, for tools that can't pass pytest options.

Two files hold the same document for different jobs:

| File | Written by | Purpose |
| --- | --- | --- |
| `openapi.json` (project root) | `make openapi` (since Class 1) | the export you hand to the C# team for NSwag |
| `contracts/openapi.snapshot.json` | `make snapshot` | the reviewed baseline the test compares against |

### What a generated C# client relies on

A full snapshot says "something changed". A second, smaller test names the things that **must not** change, so its failure explains itself:

- `operationId` is `createInspection`, so NSwag generates `CreateInspectionAsync`.
- `InspectionRequest` still requires `siteId`, `technicianId`, `equipment`, `symptoms`, `severity` and `observedAt`.
- No schema has a `{"type": "null"}` option. OpenAPI 3.1 writes an optional field as `anyOf: [T, null]`, and NSwag turns that into a wrapper class. Our `drop_null_options` rewrites it as a plain, not-required `T` (Class 1).

### 2. Invalid payloads never reach the ACL

The ACL is the system of record. A bad inspection must be stopped at our door with a 422, and **nothing** may be sent on. The test posts seven invalid payloads (a bad site id, a person's name as `technicianId`, an unknown severity, no symptoms, a time in the future, a time with no time zone, an extra field), and checks two things for each one: a `validation-error` ProblemDetails, and `fake_acl.calls == []`. The second assert is the contract: validation happens **before** the ACL call, and a refactor can't quietly reverse that.

### 3. Consumer contracts and consumer-driven contracts

A **consumer contract test** checks that our client sends what the provider expects and handles what it replies. Class 1's respx tests did this for the ACL, and Lab 5.1 adds the timeout-then-retry case. We are the consumer; the C# ACL is the provider.

A **consumer-driven contract** turns it around: the consumer writes down what it relies on, and the provider runs those expectations in its own CI. Tools like Pact automate the exchange. We don't use Pact in this course. The "what the C# client relies on" test is the lightweight version: the C# team's expectations, written as a test in our repo.

> **Coming from C#:** The snapshot test is "verify" testing, as in the Verify library or approval tests: a `.verified.json` in git, a diff on failure, and an explicit accept step. `operationId` is what NSwag (or Kiota) uses for method names, and the generated client is your `CreateInspectionAsync`.
> **Where it breaks:** System.Text.Json ignores unknown properties by default, so **adding** a response field rarely breaks a generated C# client, but removing or renaming one does. The snapshot fails on both anyway. A person decides which kind of change it is. The test only makes sure someone looks.

## See it

Save as `scratch.py` in `start/` and run `uv run python scratch.py`:

```python
from app.main import create_app
from tests.test_lab5_2_contracts import contract_differences

contract = create_app().openapi()
print(contract["paths"]["/api/v1/inspections"]["post"]["operationId"])
print(contract["components"]["schemas"]["InspectionRequest"]["properties"]["notes"])
old = {"required": ["workOrderId"], "properties": {"workOrderId": {"type": "string"}}}
new = {"required": ["workOrderNo"], "properties": {"workOrderNo": {"type": "string"}}}
for line in contract_differences(old, new):
    print(line)
```

```text
createInspection
{'type': 'string', 'maxLength': 2000, 'title': 'Notes'}
$.properties.workOrderId: removed
$.properties.workOrderNo: added
$.required: ["workOrderId"] -> ["workOrderNo"]
```

`notes` is optional (`str | None` in Python), yet its schema is a plain `string` with no `null` option. That's `drop_null_options` at work. The rename shows up as three lines: one removed, one added, and the `required` list.

## Try it

1. Open `contracts/openapi.snapshot.json` and find `createInspection`. Then find `InspectionResponse` and read its `required` list.
2. Which of these changes would break a generated C# client: a new optional response field, a renamed request field, a new allowed value in `Severity`? (The rename certainly. The new enum value can, if their code has a `switch` with no default. The new response field usually doesn't. The snapshot test flags all three.)
3. Where in the request pipeline is the 422 produced: before or after `create_inspection` runs? (Before. FastAPI validates the body against `InspectionRequest` first, so the endpoint and the ACL call never run.)

## Watch out

- **Running `make snapshot` to make a red test green.** That accepts the change without reading it. Read the failure, decide, then update and review `git diff`.
- **Confusing `make openapi` with `make snapshot`.** One writes the export at the project root; the other writes the baseline in `contracts/`. The test only reads `contracts/openapi.snapshot.json`.
- **Asserting only the status code for invalid payloads.** A 422 says the request failed. `fake_acl.calls == []` proves nothing reached the C# side.
- **Comparing the JSON text instead of parsed documents.** Key order and whitespace would fail the test for nothing. Compare dicts, as `contract_differences` does.

## Recap

- A contract test checks one side's promise without starting the other side.
- The OpenAPI snapshot fails on any change; `make snapshot` accepts it, then you review the diff.
- A second test names what the C# client relies on: `operationId`, required fields, no nullable unions.
- Invalid payloads get a 422 and **zero** ACL calls.
- respx tests are consumer contracts; a consumer-driven contract is the C# team's expectations, run by us.

**Next:** [Lesson 5.4: Testcontainers](04-testcontainers.md)
