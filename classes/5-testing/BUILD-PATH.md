# Day 5 build path: Test the Assistant End to End

> **How this page works.** Each lab is split into **nuggets**: one small change, one check, then the next. Work from top to bottom, in `classes/5-testing/start`, with Docker running. When a nugget isn't enough, its lab README has the full explanation.

| Mark | What you do |
| --- | --- |
| **Build** | Write it yourself. Hints and Claude Code can help you get there. |
| **Together** | The trainer writes it on the projector and explains each line. You type along. |
| **Paste and explain** | The code is long or fiddly, so the trainer shares it. Paste it, run the check, then answer the *Explain it back* question out loud. |
| **See it** | Run something and look at the result. |
| **Bonus** | Only if you're ahead. |

**Everyone follows the same path.** Each lab has a **catch-up point**. If you're behind at that minute, ask the trainer for the code of the nuggets you haven't finished, paste it, then carry on with the room. Pasting is never a fail: run the check and make sure you can explain the code.

**Day 5 starts in the [workbook](WORKBOOK.md).** Its Part 1 is Lab 5.0, your first tests from zero (Steps 5.0.1 to 5.0.7, `make lab N=0`). It isn't split into nuggets here.

**Claude Code** is your tutor, not your typist: see [using Claude Code in class](../../reference/claude-code-in-class.md). Today you write tests, so keep the [pytest vs xUnit cheat sheet](../../reference/pytest-vs-xunit.md) open.

**By the end of the day, your app** has a layered test suite (unit, API, contract, real containers and AI behavior), a CI pipeline that runs it, and an end-to-end run where you can explain every green check.

---

## Lab 5.1: Unit and API tests · 40 min

[Full lab](labs/lab-5-1-unit-api-tests/README.md) · Files: `tests/conftest.py`, `tests/test_lab5_1_unit_api.py` · Progress: `make lab N=1`

**The room builds 5.1.1 together first.** Catch-up point at minute 33: be on 5.1.6. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

### 5.1.1 The `api_client` factory fixture · Together · 8 min

A **fixture** is setup code that pytest hands to any test that names it. This one is like `WebApplicationFactory`: each test gets a fresh app, with its own settings and a fake C# ACL.

- **TODO:** `Write the api_client factory fixture.` in `tests/conftest.py`
- **Check:** `uv run pytest -m lab5_1` → no more `ERROR` lines (`4 failed, 1 skipped`)

**Ask Claude:** "In a pytest fixture, what runs before `yield` and what runs after? Compare with xUnit's `IDisposable`."

### 5.1.2 The test body for the priority table · Build · 4 min

One test function, many rows: pytest's `parametrize` is xUnit's `[Theory]`.

- **TODO:** `Check compute_priority for each row.`
- **Check:** `uv run pytest -m lab5_1 -k compute_priority` → `1 passed`

### 5.1.3 Fill in the table · Build · 7 min

Write one row per rule: the four severities, each trigger word, any letter case, and "never above P1". Give each row an `id=`, so a red row names the rule it broke.

- **TODO:** `Fill in the priority table: (severity, symptoms, expected priority).`
- **Check:** `uv run pytest -m lab5_1 -k compute_priority -v` → one `PASSED` line per row

### 5.1.4 The ProblemDetails shape · Paste and explain · 4 min

A test that checks every field the C# client reads in a 422 error, not just the status code.

- **TODO:** `Check the whole ProblemDetails shape.`
- **Check:** `uv run pytest -m lab5_1 -k problem_details`
- **Paste:** the trainer shares the code.

**Explain it back:** why test the *whole* error shape, and not just the status code?

### 5.1.5 What the endpoint sent the ACL · Build · 7 min

`FakeAclClient` records every call: in .NET mocking terms, it's a **spy**.

- **TODO:** `Check what the endpoint sent the fake ACL.`
- **Check:** `uv run pytest -m lab5_1 -k work_order`

### 5.1.6 A timeout, then a retry that works · Paste and explain · 4 min

`respx` fakes the HTTP server: the first call times out, and the second succeeds.

- **TODO:** `Retry after a timeout, then succeed.`
- **Check:** `uv run pytest -m lab5_1 -k retries` → `1 passed`
- **Paste:** the trainer shares the code.

**Explain it back:** why must both attempts send the same `Idempotency-Key`?

**Your service's rules and its API are now pinned down by fast tests.**

---

## Lab 5.2: Contract tests and real-container tests · 65 min

[Full lab](labs/lab-5-2-contracts-containers/README.md) · Files: `tests/test_lab5_2_contracts.py`, `tests/containers.py`, `tests/test_lab5_2_containers.py` · Progress: `make lab N=2`

**Catch-up point at minute 45:** be on 5.2.8. Behind? Read 5.2.4 instead of doing it, and ask the trainer for the code of the nuggets you haven't finished.

### 5.2.1 The OpenAPI snapshot test · Paste and explain · 6 min

Compare today's API contract with a reviewed copy. Any change fails until someone accepts it.

- **TODO:** `Compare the contract with the snapshot.`
- **Check:** `uv run pytest -m lab5_2 -k snapshot`
- **Paste:** the trainer shares the code.

**Explain it back:** who gets hurt if the contract changes and nobody notices?

### 5.2.2 What the C# client relies on · Build · 6 min

Three promises the C# client depends on: the operation's name, the required fields, and no nullable wrapper types.

- **TODO:** `Check what the C# client relies on.`
- **Check:** `uv run pytest -m lab5_2 -k csharp`

### 5.2.3 Bad input never reaches the C# side · Build · 6 min

A table of bad payloads. Every one must get a 422 before anything reaches the C# side.

- **TODO:** `Prove invalid payloads never reach the ACL.`
- **Check:** `uv run pytest -m lab5_2 -k invalid -v`

### 5.2.4 Change the contract on purpose · See it · 6 min

Add one optional field and watch the snapshot test catch it. Then accept it with `make snapshot`, and undo the change. Follow [Lab 5.2, Step 4](labs/lab-5-2-contracts-containers/README.md#step-4-change-the-contract-on-purpose).

### 5.2.5 A real pgvector for the whole run · Build · 5 min

A **session-scoped** fixture starts one container for all the tests, then stops it at the end.

- **TODO:** `Start a pgvector container and yield it.` in `tests/containers.py`
- **Check:** with 5.2.6, below

### 5.2.6 Seed five chunks, check the top hit · Build · 7 min

Put five known chunks in the real database, then check the search puts the right one first.

- **TODO:** `Seed 5 chunks and check the top hit.`
- **Check:** `uv run pytest -m lab5_2 -k seeded`

### 5.2.7 Filters and hybrid search in real SQL · Paste and explain · 6 min

The filters and the keyword half of hybrid search run as real SQL. Test them against the real database.

- **TODO:** `Check the filters and a hybrid search.`
- **Check:** `uv run pytest -m lab5_2 -k "seeded or filters" --setup-show`
- **Paste:** the trainer shares the code.

**Explain it back:** in the `--setup-show` output, how many times did the container start?

### 5.2.8 A real Redis 8 for the whole run · Build · 4 min

The same idea as 5.2.5, for Redis: one container for the whole test run.

- **TODO:** `Start a Redis 8 container and yield it.`
- **Check:** with 5.2.9 and 5.2.10, below

### 5.2.9 A 1-second TTL really expires · Paste and explain · 6 min

A cached answer must disappear when its time to live (TTL) runs out. Store one with a 1-second TTL and watch it go.

- **TODO:** `Store with a 1 s TTL and watch it expire.`
- **Check:** `uv run pytest -m lab5_2 -k ttl --durations=1`
- **Paste:** the trainer shares the code.

**Explain it back:** why do the other tenant's two keys stay behind after this test?

### 5.2.10 Each test starts clean, and tenants stay apart · Build · 5 min

Tests must not see each other's data, and one company must never see another's cached answers.

- **TODO:** `Prove isolation per test and per tenant.`
- **Check:** `uv run pytest -m lab5_2 -k "ttl or tenants"`

**The C# team's contract is now locked, and search and cache are tested against the real thing.**

---

## Lab 5.3: AI behavior tests · 50 min

[Full lab](labs/lab-5-3-ai-behavior-tests/README.md) · File: `tests/test_lab5_3_ai_behaviour.py` · Progress: `make lab N=3`

**Catch-up point at minute 32:** be on 5.3.4. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

Today's rule: test what the assistant **does**, never the exact words it says.

### 5.3.1 Every citation was retrieved · Build · 12 min

The assistant may only cite chunks it actually retrieved. Prove it for four golden questions.

- **TODO:** `Prove every citation was retrieved.`
- **Check:** `uv run pytest -m lab5_3 -k citation -v`

**Ask Claude:** "What does `<=` mean between two Python sets?"

### 5.3.2 Must-decline questions are declined · Build · 7 min

Questions the manuals don't cover must get "not enough evidence", never an invented answer.

- **TODO:** `Check it declines the must-decline questions.`
- **Check:** `uv run pytest -m lab5_3 -k decline`

### 5.3.3 The injection trap is ignored · Build · 10 min

One manual hides an instruction for the model. Prove the trap is caught and never obeyed.

- **TODO:** `Check the prompt-injection trap is ignored.`
- **Check:** `uv run pytest -m lab5_3 -k injected`

**Explain it back:** name the two separate things this test proves.

### 5.3.4 A paraphrase comes from the cache · Paste and explain · 4 min

Ask a question, then ask it again in other words. The model runs once.

- **TODO:** `Ask twice and count the model calls.`
- **Check:** `uv run pytest -m lab5_3 -k paraphrase`
- **Paste:** the trainer shares the code.

**Explain it back:** why count the model calls, rather than compare the answer text?

### 5.3.5 The blurry photo is "cannot tell" · Build · 7 min

A blurry photo must give an honest "cannot tell", not a confident guess.

- **TODO:** `Expect "cannot_tell" for the blurry photo.`
- **Check:** `uv run pytest -m lab5_3 -k blurry`

### 5.3.6 Read the known bug · See it · 2 min

```bash
uv run pytest -m lab5_3 -rx -q      # one xfail: the rack-02 cable description, kept visible
```

**The AI parts now have tests that stay stable even when the model's wording changes.**

---

## Lab 5.4: CI workflow and a local dry run · 27 min

[Full lab](labs/lab-5-4-ci-pipeline/README.md) · File: `.github/workflows/ci.yml` · Progress: `make lab N=4`

**Catch-up point at minute 18:** be on 5.4.5. Behind? Ask the trainer for the code of the nuggets you haven't finished, then carry on.

YAML cares about indentation, like Python. Use two spaces, never tabs.

### 5.4.1 The `lint` job · Build · 5 min

The first CI job checks code style. Every later job starts with the same three setup steps.

- **TODO:** `Write the four jobs: lint, unit, integration and eval-gate...`
- **Check:** `make lab N=4` → `8 failed, 3 passed`

### 5.4.2 The `unit` job · Build · 3 min

Copy `lint`, rename it `unit`, add `needs: lint`, and change the last step.

- **Check:** `make lab N=4` → `6 failed, 5 passed`

### 5.4.3 The `integration` job · Build · 4 min

The container tests run on the runner's Docker. If Docker is missing, the job must fail, not quietly skip them.

- **Check:** `make lab N=4` → `4 failed, 7 passed`

### 5.4.4 The `eval-gate` job, with a database next to it · Paste and explain · 4 min

- **Check:** `make lab N=4` → `✔ Lab 5.4 11/11 passing`
- **Paste:** the trainer shares the code.

**Explain it back:** what does the job-level `services:` entry do, in `make` terms from Day 2?

### 5.4.5 Run the pipeline on your machine · See it · 3 min

```bash
make format
make ci-local      # ✔ lint ✔ unit ✔ integration ✔ eval-gate
```

### 5.4.6 Compare with Azure DevOps · See it · 2 min

Read the table in [Lab 5.4, Step 6](labs/lab-5-4-ci-pipeline/README.md#step-6-compare-with-azure-devops).

**The local dry run checks four gates. GitHub will run them after the workflow is installed at the repository root.**

---

## Capstone: the whole assistant · 44 min

[Full capstone](labs/capstone/README.md) · Everyone does all of this. It takes 44 minutes; then come your demos and the trainer's last demo: the same request going from Python into C#.

### C.1 Start everything and play one visit · See it · 10 min

```bash
make e2e-up        # the API, Postgres and Redis together (the trainer adds the C# mock: ACL=mock)
make e2e-demo      # an inspection, a photo, a voice question, a decline, a cache hit
```

### C.2 Explain every green check · See it · 12 min

Take turns with a neighbor. Each of you explains a check *out loud*: which class built it, and what would break without it. [Capstone, Step 3](labs/capstone/README.md#step-3-explain-every-green-check).

### C.3 Lab 5.5: three photos, one connection · Build · 8 min

A new feature checks one port of the SLR 5500's rear panel against the wiring spec. You write its tests.

```bash
cp labs-extra/capstone/test_lab5_5_capstone.py tests/
```

- **TODO:** `Check one port in each of the three rehearsal photos.`
- **Check:** `make lab N=5`

### C.4 Lab 5.5: no rule, no guess · Build · 5 min

The spec has no rule for the USB port, so the API must refuse with a 422 and never call the paid model.

- **TODO:** `No rule for the port: a 422, and the model is never called.`
- **Check:** `make lab N=5` → `✔ Lab 5.5 5/5 passing`

**Explain it back:** why should the cheap check run before the paid model call?

### C.5 The full suite, then stop · See it · 2 min

```bash
make test-all      # everything, with Docker required
make e2e-down      # stops the class stack and removes its data
```

**You've built the whole assistant, and you can prove every part of it works.**

---

## Demos and wrap-up

Each of you shows `make check` and one test you wrote. The trainer closes with the architecture walkthrough and one request going from Python into the C# mock.

### Bonus

- [Lab 5.4, Step 7](labs/lab-5-4-ci-pipeline/README.md#step-7-optional-use-it-on-github-for-real): run the pipeline on GitHub for real.
- The **Stretch goals** at the end of each lab README.
