# Day 5 workbook: Test the Assistant End to End

> **At a glance**
>
> - **You build:** tests, not features. First your own first tests, from zero, on three small tools you know. Then the real suite: the API, the contract the C# team relies on, real databases in throwaway containers, the AI's behaviour, and a CI pipeline that runs it all. Then the whole assistant, end to end.
> - **You learn:** pytest (asserts, tables of cases, fixtures, fakes), tests that can fail for the right reason, contract tests, Testcontainers, how to test an AI without testing its words, and a CI pipeline.
> - **You need:** Days 1 to 4, which are finished in today's starter, and Docker running.
> - **You work in:** `classes/5-testing/start`

## How this workbook works

The same as Days 1 to 4. Every part has a **Learn it** half (the idea, with a small example) and a **Build it** half (numbered steps with a goal, a file, a check and hints).

| Mark | What it means |
| --- | --- |
| **Build** | You write it. Use the hints, one at a time, only when you're stuck. |
| **Type along** | The trainer writes it on the projector and you type with them. |
| **Paste** | The trainer shares the code. You paste it, run the check, and read it together. |
| **Try it** | Run something and look at the result. |
| **If you finish early** | Optional. Skip it if you're short of time. |

When a step's time box runs out, the trainer shares the answer so everyone moves on together. The step numbers match the `TODO(lab5.x)` markers in the code.

**Today is different.** The app is finished. What you write is tests, and a test can be wrong in a quiet way: it can pass whatever the code does. So every lab today asks two questions: does your test pass, and would it fail if the code were wrong?

**One thing you'll see in every check:** `1 skipped`. That's the optional WebRTC test file from Day 4. Ignore it.

## The day

| Part | Time | What you do |
| --- | --- | --- |
| 0. Get ready | 15 min | Today's job, the setup check |
| 1. Your first tests | 50 min | Asserts, tables, expected errors, fixtures, a fake clock, and tests that catch bugs |
| *Break* | 10 min | |
| 2. Test the API | 50 min | A test client factory, a table of rules, a spy, a retry |
| *Break* | 10 min | |
| 3. Contracts and real databases | 80 min | Lock the C# team's contract; test search and the cache in real containers |
| *Lunch* | 60 min | |
| 4. Test what the AI does | 55 min | Citations, declines, the injection trap, the cache, the blurry photo |
| 5. A pipeline for every change | 35 min | Four CI jobs, and a dry run on your machine |
| *Break* | 15 min | |
| 6. The whole assistant | 40 min | Start everything, play one visit, test one new feature |
| 7. Show it works | 35 min | Your demo, and the end of the course |
| *Bonus* | if you finish early | Run the pipeline on GitHub for real |

---

## Part 0: Get ready (15 min)

### Today's problem

Monday's work order, Tuesday's search, Wednesday's cited answers and Thursday's photos, voice and cache all work. They work today, on your laptop. Next month someone changes a prompt, upgrades a library or renames a field, and something breaks without a sound. The C# team finds out in production.

Today you make that impossible to miss. You write the tests that pin down what the assistant does, and a pipeline that runs them on every change:

```text
fast tests ─▶ the contract ─▶ real Postgres and Redis ─▶ the AI's behaviour ─▶ one full visit
  (no Docker)   (C# depends on it)   (throwaway containers)   (no exact words)     (end to end)
                         all of it in CI, on every change
```

### Step 0.1 · Check your setup · Try it · 10 min

From the repo root:

```bash
bash scripts/check-setup.sh 5      # last line: All good. You're ready for Day 5.
```

Then, in today's folder:

```bash
cd classes/5-testing/start
make setup      # installs the packages
make check      # every test, and your progress
```

No `make db-up` or `make redis-up` today: the tests start their own databases in throwaway containers. `make check` shows Days 1 to 4 finished, and today to do:

```text
======== 41 failed, 222 passed, 6 skipped, 1 xfailed, 8 errors in 6.70s ========
  ✔ Lab 4.3   13/13 passing
  ✘ Lab 5.0   0/10 passing   (10 to go)
  ✘ Lab 5.1   0/4 passing   (4 to go)
  ✘ Lab 5.2   0/13 passing   (13 to go)
  ✘ Lab 5.3   0/11 passing   (11 to go)   [1 known bug (xfail)]
  ✘ Lab 5.4   0/11 passing   (11 to go)
```

An **error** means a test's setup broke before the test ran: your fixtures aren't written yet. **xfailed** is a known bug, marked on purpose (Part 4).

**Stuck?**

| You see | Do this |
| --- | --- |
| `Cannot connect to the Docker daemon` | Start Docker Desktop, then run the command again |
| `[N skipped: start Docker]` after a lab | Docker isn't running: the container tests skip instead of running |
| A long wait on the first run | Docker is downloading Postgres and Redis. It happens once |

### Step 0.2 · It costs nothing today · Read · 2 min

Every test, the pipeline and the end-to-end run use recorded answers or a fake model. No key anywhere. A pipeline that needs a key costs money on every change, and fails when the key runs out.

---

## Part 1: Your first tests (50 min)

**By the end of this part you can:** write a test with `assert`, read pytest's report when it fails, run one test with many rows, expect an error, share setup with a fixture, control time with a fake clock, and check that your tests would catch a real bug.

No app, no Docker. Three small tools you know from yesterday, and your tests.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 5.0.1 | A test is a function and an assert | Build | 5 |
| 5.0.2 | Make it fail on purpose | Try it | 5 |
| 5.0.3 | One test, many rows | Build | 8 |
| 5.0.4 | Expect an error | Build | 6 |
| 5.0.5 | A fixture | Build | 8 |
| 5.0.6 | A fake clock | Build | 6 |
| 5.0.7 | Would your tests catch a bug? | Try it | 5 |
| | Learn it, questions and catching up | | 7 |
<!-- /steps -->

### Learn it: a test is code that checks code

**pytest** finds every function whose name starts with `test_`, in every file whose name starts with `test_`, and runs it. Inside, a plain `assert` checks one thing:

```python
def test_a_word_in_capitals():
    assert "FAN".lower() == "fan"
```

If the `assert` is true, the test passes. If not, pytest stops the test and shows both sides. There's no `Assert.Equal`: Python's own `assert` is enough, and pytest makes its report readable.

| xUnit (C#) | pytest |
| --- | --- |
| `[Fact]` | a function named `test_...` |
| `Assert.Equal(expected, actual)` | `assert actual == expected` |
| `[Theory]` + `[InlineData]` | `@pytest.mark.parametrize` |
| `Assert.Throws<T>(...)` | `with pytest.raises(T):` |
| constructor / `IDisposable` | a **fixture** |

**A good test can fail.** A test that passes whatever the code does is worse than no test: it looks like safety. So today, every test you write is also run against broken code, to check that it notices.

### Build it: Lab 5.0, your first tests

Files: you write tests in `tests/test_lab5_0_first_tests.py`. The code under test is `basics/tools.py`, given and finished: `seconds`, `key` and `Memo`, from yesterday's Lab 4.0. `tests/test_lab5_0_bugs.py` is the bug checker (given, Step 5.0.7). Your progress: `make lab N=0`.

### Step 5.0.1 · A test is a function and an assert · Build · 5 min

**Goal:** a test that says 32,000 bytes of PCM16 last one second.

**Where:** `test_one_second_of_speech` in `tests/test_lab5_0_first_tests.py`. `seconds` is already imported.

**Check:** `uv run pytest -m lab5_0 -k one_second` → `1 passed`

**Hints**

1. One line: `assert`, then something that must be true.
2. `bytes(32_000)` makes 32,000 zero bytes: silence, but the right length.
3. Compare the result of `seconds(...)` with `1.0`, using `==`.

### Step 5.0.2 · Make it fail on purpose · Try it · 5 min

Change `32_000` to `16_000` in your test, and add a message after a comma:

```python
assert seconds(bytes(16_000)) == 1.0, "32,000 bytes is one second"
```

Run it again: `uv run pytest -m lab5_0 -k one_second`

```text
E   AssertionError: 32,000 bytes is one second
E   assert 0.5 == 1.0
E    +  where 0.5 = seconds(b'\x00\x00\x00 ...')
```

Read it from the top: your message, then both sides of the `==`, then where the left side came from. You didn't write any of that: pytest looked inside your `assert`. Now change `16_000` back. Keep the message: it's what the next person reads when this test fails.

Three ways to run fewer tests, which you'll use all day:

| Command | Runs |
| --- | --- |
| `uv run pytest -m lab5_0` | only the tests marked as Lab 5.0 |
| `uv run pytest -m lab5_0 -k one_second` | of those, only names that contain `one_second` |
| `uv run pytest -m lab5_0 -v` | the same, with one line per test |

### Step 5.0.3 · One test, many rows · Build · 8 min

`key()` has three rules: capitals don't matter, extra spaces don't matter, and spaces at the ends don't matter. One test function can check all three, one row each.

**Goal:** a table of question pairs that must get the same key, and the test that checks one pair.

**Where:** the list `SAME_QUESTION` and the test `test_same_question_same_key`. The table has one row already, for capitals.

**Start from this:**

```python
SAME_QUESTION = [
    pytest.param("Fan stopped", "fan stopped", id="capitals"),
    ...                                  # one row for each other rule, each with an id
]
```

**Check:** `uv run pytest -m lab5_0 -k same_key -v` → one `PASSED` line per row, named by its `id`

```text
tests/test_lab5_0_first_tests.py::test_same_question_same_key[capitals] PASSED
tests/test_lab5_0_first_tests.py::test_same_question_same_key[spaces-inside] PASSED
tests/test_lab5_0_first_tests.py::test_same_question_same_key[spaces-at-the-ends] PASSED
```

This is xUnit's `[Theory]`. When one row breaks, its `id` says which rule broke.

**Hints**

1. The test body is one `assert`: the two questions' keys are equal.
2. A row for extra spaces inside the question, like `"fan   stopped"`, and one for spaces around it, like `"  fan stopped  "`.
3. `pytest.param(first, second, id="spaces-inside")`. The `id` is the name you'll see in the report.

### Step 5.0.4 · Expect an error · Build · 6 min

PCM16 has 2 bytes per sample, so an odd number of bytes can't be audio. `seconds` refuses it with a `ValueError`. A test can expect that.

**Goal:** a test that passes only if `seconds(bytes(3))` raises a `ValueError` whose message contains "even".

**Where:** `test_an_odd_number_of_bytes_is_refused`.

**Start from this:**

```python
with pytest.raises(...):
    ...                       # the call that must raise
```

**Check:** `uv run pytest -m lab5_0 -k odd` → `1 passed`

**Hints**

1. `pytest.raises(ValueError)` is `Assert.Throws<ArgumentException>`.
2. `match="even"` also checks the error's message. Read the message in `basics/tools.py`.
3. Inside the `with` block, only the call: `seconds(bytes(3))`.

### Step 5.0.5 · A fixture · Build · 8 min

Several tests need a `Memo` with a fake clock. A **fixture** builds it, and pytest hands it to every test that names it as a parameter.

**Goal:** two fixtures, `clock` and `memo`, and a first test that uses them.

**Where:** the functions `clock` and `memo` (marked `@pytest.fixture`), and `test_get_finds_what_put_stored`. `FakeClock` is given at the top of the file: call it for the time, and add to its `.now` to move it.

**Start from this:**

```python
@pytest.fixture
def clock() -> FakeClock:
    return ...

@pytest.fixture
def memo(clock: FakeClock) -> Memo:      # a fixture can use another fixture
    return Memo(ttl_seconds=60, clock=...)
```

Then the test: nothing stored at first, then `put`, then `get` finds it.

**Check:** `uv run pytest -m lab5_0 -k get_finds` → `1 passed`

pytest reads the parameter `memo`, finds the fixture with that name, sees that it needs `clock`, and builds both, fresh for every test. It's dependency injection by name.

**Hints**

1. `clock` returns a new `FakeClock()`. `memo` passes it on as the `clock` argument.
2. Ask before you store: `assert memo.get("fan stopped") is None`. Use `is None`, not `== None`.
3. Then `memo.put("fan stopped", "Check the fan module.")`, and assert that `get` returns that text.

### Step 5.0.6 · A fake clock · Build · 6 min

A real TTL test would wait 60 seconds. A fake clock jumps.

**Goal:** an answer is still there after 59 seconds, and gone at 60.

**Where:** `test_an_answer_expires`. It asks for both fixtures: `memo` and the same `clock` the memo uses.

**Check:** `uv run pytest -m lab5_0 -k expires` → `1 passed`

**Hints**

1. Put an answer first.
2. `clock.now += 59`, then assert it's still there.
3. `clock.now += 1` more, then assert `get` returns `None`. Test both sides of the line: one second before, and exactly at.

### Step 5.0.7 · Would your tests catch a bug? · Try it · 5 min

```bash
make lab N=0
```

```text
  ✔ Lab 5.0   12/12 passing
```

Five of those twelve aren't yours. `tests/test_lab5_0_bugs.py` takes broken copies of the tools (a wrong sample rate, a `key` that forgets to lower-case, a cache that never forgets) and runs **your** tests against them. Each of your tests must fail on its broken copy. If one doesn't, you get a message like:

```text
Failed: No row failed when key() forgot to squeeze the spaces. Add a row for that rule.
```

Try it: delete your `spaces-inside` row and run `make lab N=0`. Then put it back.

That's called **mutation testing**: break the code on purpose, and see whether the tests notice. You'll meet the same idea all day: a test must be able to fail for the right reason.

### If you finish early

- Write a test that `seconds(bytes(32_000), rate=8_000)` is `2.0`. What would it catch that your first test doesn't?
- In `test_lab5_0_bugs.py`, read `must_fail`. Why does it catch both `AssertionError` and `pytest.fail.Exception`?
- Add a row to `SAME_QUESTION` that should *not* pass, like `("fan stopped", "fan started")`. What does pytest say?

### Further reading (datatweets.com)

- [Testing with pytest](https://datatweets.com/courses/fastapi/testing-settings-deployment/lesson-1-testing-with-pytest/)
- [Software testing fundamentals](https://datatweets.com/courses/software-engineering/writing-quality-tested-code/lesson-2-software-testing-fundamentals/)
- In this course, deeper: [Lesson 5.1, pytest for xUnit people](lessons/01-pytest-for-xunit-people.md), and the [pytest vs xUnit cheat sheet](../../reference/pytest-vs-xunit.md)

---

## Part 2: Test the API (50 min)

**By the end of this part you can:** build a test client for any settings, test a business rule with a table, test an error's whole shape, check what the app sent to the C# side with a spy, and fake a slow server.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 5.1.1 | A factory for test clients | Type along | 8 |
| 5.1.2 | The test body for the priority table | Build | 4 |
| 5.1.3 | Fill in the table | Build | 7 |
| 5.1.4 | The whole error shape | Paste | 4 |
| 5.1.5 | What the endpoint sent the ACL | Build | 7 |
| 5.1.6 | A timeout, then a retry that works | Paste | 4 |
| | Learn it, questions and catching up | | 16 |
<!-- /steps -->

### Learn it: testing an API without a server

**`TestClient`** calls your FastAPI app in memory: no server, no port, no network. It's `WebApplicationFactory` plus `CreateClient()`.

**A factory fixture** returns a function, so each test builds the client it needs:

```python
client = api_client()                                    # the default fake ACL
client = api_client(acl=my_spy, max_image_bytes=1_000)   # your ACL, one setting changed
```

**Swap a dependency for the test.** `app.dependency_overrides[get_acl_client] = lambda: my_spy` is `ConfigureTestServices`: the endpoint gets your fake instead of the real C# client.

**Three kinds of fake** you'll use today:

| Kind | What it does | Today |
| --- | --- | --- |
| **stub** | gives fixed answers | the recorded model answers |
| **spy** | records what it was called with, so you check afterwards | `FakeAclClient.calls` |
| **fake server** | answers HTTP like the real service | `respx`, like WireMock.NET |

**Test the whole error, not only the status.** The C# client parses our ProblemDetails in one place. If a key disappears or a field name changes case, it breaks, even though the status is still 422.

### Build it: Lab 5.1, unit and API tests

Files: `tests/conftest.py` (one fixture) and `tests/test_lab5_1_unit_api.py`. Given, so read them: the `settings`, `fake_acl`, `app` and `client` fixtures in `tests/conftest.py`, `valid_inspection()` in `tests/fakes.py`, and `compute_priority` in `app/services/triage.py`. No Docker. Your progress: `make lab N=1`. Full background: [Lab 5.1](labs/lab-5-1-unit-api-tests/README.md).

### Step 5.1.1 · A factory for test clients · Type along · 8 min

You write it together with the trainer, in `tests/conftest.py`, following the TODO's three numbered comments:

```python
# opened = []
# def make(acl=None, **changes):
#     settings copied with the changes -> create_app(...) -> two dependency_overrides
#     a TestClient, entered (the app starts), remembered in opened, returned
# yield make
# after the yield: close every client in opened
```

**Check:** `uv run pytest -m lab5_1` → no more `ERROR` lines (`4 failed`): the tests now reach their own TODOs.

### Step 5.1.2 · The test body for the priority table · Build · 4 min

**Goal:** the body of `test_compute_priority_table`: one row's severity and symptoms in, the expected priority out.

**Where:** `tests/test_lab5_1_unit_api.py`. pytest passes one row as `severity`, `symptoms` and `expected`.

**Check:** `uv run pytest -m lab5_1 -k compute_priority` → `1 passed`

**Hints**

1. Call `compute_priority` with the row's values, then assert the result.
2. The row's values are strings: `Severity(severity)` and `Priority(expected)` turn them into the enums.
3. Put `severity`, `symptoms` and the actual priority in the message, so a red row explains itself.

### Step 5.1.3 · Fill in the table · Build · 7 min

**Goal:** one row per rule of Day 1's priority, each with an `id`:

- critical is P1, high is P2, medium is P3, low is P4;
- "smoke", "burning" or "sparking" in a symptom moves it up one level;
- never above P1;
- the words count in any case, and inside longer words.

**Where:** `PRIORITY_CASES`, above the test. Replace the placeholder row.

**Check:** `uv run pytest -m lab5_1 -k compute_priority -v` → one `PASSED` line per row (nine if you follow the hints)

**Hints**

1. Start with the four plain severities, with a harmless symptom like `"Fan alarm"`.
2. Then one row for each trigger word, and one in capitals: `"SPARKING at the feeder"`.
3. Two edge rows: critical with a trigger word (still P1), and a trigger inside a longer word: `"Smokey cabinet door"`.

### Step 5.1.4 · The whole error shape · Paste · 4 min

The trainer shares the code: paste it into `test_validation_error_has_the_problem_details_shape`, then read it together. Look for the content type, the set of keys, and the exact set of failing fields.

**Check:** `uv run pytest -m lab5_1 -k problem_details` → `1 passed`

### Step 5.1.5 · What the endpoint sent the ACL · Build · 7 min

**Goal:** post one inspection, then check what the endpoint sent to the C# side: exactly one work order, with the right site, serial and priority.

**Where:** `test_create_inspection_sends_one_work_order_to_the_acl`. `FakeAclClient` records each call in `.calls`: a spy.

**Start from this:**

```python
acl = FakeAclClient()
client = api_client(acl=acl)
response = client.post(...)        # medium severity, symptom "Burning smell"
...                                # the 201, then exactly one call, then its fields
```

**Check:** `uv run pytest -m lab5_1 -k work_order` → `1 passed`

**Hints**

1. `valid_inspection(severity="medium", symptoms=["Burning smell"])` builds the body. Send the two headers the test file shows.
2. Check the status first, with `response.text` in the message. Then `len(acl.calls) == 1`.
3. `call = acl.calls[0]`. `call.request` has `site_id`, `equipment_serial`, `priority` and `inspection_id`. "Burning" moves medium up to P2.

### Step 5.1.6 · A timeout, then a retry that works · Paste · 4 min

The trainer shares the code: paste it into `test_acl_client_retries_a_timeout_then_succeeds`. `respx` plays the C# service: the first call times out, the second answers 201. Read it together, and find the assert on the `Idempotency-Key`.

**Check:** `uv run pytest -m lab5_1 -k retries` → `1 passed`

**Done?** `make lab N=1` → `✔ Lab 5.1   12/12 passing` (with nine rows)

### Further reading (datatweets.com)

- [Testing with pytest](https://datatweets.com/courses/fastapi/testing-settings-deployment/lesson-1-testing-with-pytest/)
- [Dependency injection](https://datatweets.com/courses/fastapi/dependencies-and-structure/lesson-1-dependency-injection/)
- In this course, deeper: [Lesson 5.2, testing FastAPI](lessons/02-testing-fastapi.md)

---

## Part 3: Contracts and real databases (80 min)

**By the end of this part you can:** lock the API contract the C# client relies on, prove bad input never reaches the C# side, and test search and the cache against a real Postgres and a real Redis in throwaway containers.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 5.2.1 | The contract snapshot | Paste | 6 |
| 5.2.2 | What the C# client relies on | Build | 6 |
| 5.2.3 | Bad input never reaches C# | Build | 6 |
| 5.2.4 | Change the contract | Try it | 6 |
| 5.2.5 | A real pgvector for the run | Build | 5 |
| 5.2.6 | Seed five, check the top hit | Build | 7 |
| 5.2.7 | Filters and hybrid search | Paste | 6 |
| 5.2.8 | A real Redis 8 for the run | Build | 4 |
| 5.2.9 | A 1-second TTL really expires | Paste | 6 |
| 5.2.10 | Clean tests, separate tenants | Build | 5 |
| | Learn it, questions and catching up | | 23 |
<!-- /steps -->

### Learn it: two promises to test

**The contract.** The C# team generates its client from our OpenAPI document. If we rename a field, their build breaks, or worse, their client reads `null`. So we keep a reviewed copy of the contract, the **snapshot**, and a test compares today's contract with it. A change fails the test until someone looks at it and accepts it on purpose:

```text
E   AssertionError: The API contract changed in 1 places (the C# client depends on it):
E       $.components.schemas.InspectionResponse.properties.etaMinutes: added
E     If this change is on purpose, run `make snapshot` and commit the new file.
```

**Real databases, thrown away.** A fake database can't test SQL, vector search or a TTL. **Testcontainers** starts a real Postgres or Redis in Docker for the test run, on a free port, and removes it afterwards. Nothing to install, nothing left behind.

**Fixture scope decides how often.** A container takes seconds to start, so it's started once for the whole run (`scope="session"`). But each test must start with empty tables (the default scope, `function`). One expensive thing, shared and read-only; one cheap thing, fresh every time.

| Scope | Built | xUnit |
| --- | --- | --- |
| `function` (default) | for every test | the constructor |
| `session` | once for the whole run | `ICollectionFixture<T>` |

### Build it: Lab 5.2, contracts and containers

Files: `tests/test_lab5_2_contracts.py`, `tests/containers.py` and `tests/test_lab5_2_containers.py`. Steps 5.2.1 to 5.2.4 need no Docker; Steps 5.2.5 to 5.2.10 do. Save your work before Step 5.2.4: it changes a file and puts it back with `git checkout`. Your progress: `make lab N=2`. Full background: [Lab 5.2](labs/lab-5-2-contracts-containers/README.md).

### Step 5.2.1 · The contract snapshot · Paste · 6 min

The trainer shares the code: paste it, then read it together. The test has two modes: **compare** (every normal run) and **update** (`make snapshot`), which writes the new file and then *skips*, because a run that rewrote its own baseline proves nothing.

**Check:** `uv run pytest -m lab5_2 -k snapshot` → `1 passed`

### Step 5.2.2 · What the C# client relies on · Build · 6 min

**Goal:** three promises: the operation's name, the request's required fields, and no "nullable wrapper" types the C# generator turns into awkward classes.

**Where:** `# TODO(lab5.2): Check what the C# client relies on.` The TODO names what to look up in the contract.

**Check:** `uv run pytest -m lab5_2 -k csharp` → `1 passed`

**Hints**

1. The contract is a dict: `current_contract()["paths"][URL]["post"]` is the operation, with its `operationId`.
2. The request schema is under `["components"]["schemas"]["InspectionRequest"]`. Compare its `"required"` list as a set, so the order doesn't matter.
3. A nullable wrapper would show up as `{"type": "null"}` somewhere. `json.dumps(contract)` turns the whole contract into one string you can search.

### Step 5.2.3 · Bad input never reaches C# · Build · 6 min

**Goal:** for each bad payload in the table, the API answers 422, and the C# client is never called.

**Where:** `# TODO(lab5.2): Prove invalid payloads never reach the ACL.` The table of seven bad payloads is given.

**Check:** `uv run pytest -m lab5_2 -k invalid -v` → `7 passed`

**Hints**

1. A spy again: the test already gets `client`, whose ACL is the `fake_acl` fixture it also gets.
2. Post `valid_inspection(**changes)`: a valid body with this row's bad values on top. Assert 422, and a `type` that ends with `/validation-error`.
3. Then `fake_acl.calls == []`: nothing reached the C# side. That's the promise, more than the status.

### Step 5.2.4 · Change the contract · Try it · 6 min

Follow [Lab 5.2, Step 4](labs/lab-5-2-contracts-containers/README.md#step-4-change-the-contract-on-purpose): add one optional field to a response model, run the snapshot test (red, naming the field), accept it with `make snapshot`, see it pass, and then put everything back with `git checkout`.

**Check, at the end:** `uv run pytest -m lab5_2 -k "snapshot or csharp"` → `2 passed`, and `git status` shows no change in `contracts/`.

### Step 5.2.5 · A real pgvector for the run · Build · 5 min

**Goal:** a session fixture that starts one pgvector container, yields it to the tests, and stops it at the end.

**Where:** `pgvector_container` in `tests/containers.py`. The TODO names the image and the settings. Day 2's `pgvector_url` fixture in `tests/conftest.py` does the same thing: read it first.

**Check:** with the next step.

**Hints**

1. The import and the Docker check are already there. The TODO lists the arguments: the image, the user, the password, the database name and `driver=None`.
2. `with PostgresContainer(...) as postgres:` starts it, and stops it when the block ends.
3. `yield postgres` inside the `with`. The fixture pauses there until the last test is done.

### Step 5.2.6 · Seed five, check the top hit · Build · 7 min

**Goal:** put five known chunks in the real database, search, and check the right one comes first.

**Where:** `# TODO(lab5.2): Seed 5 chunks and check the top hit.` The given `knowledge_db` fixture gives you an empty, connected database for each test.

**Check:** `uv run pytest -m lab5_2 -k seeded` → `1 passed`

**Hints**

1. `upsert_chunks(knowledge_db, index_rows(sample_chunks()))` writes the five rows and returns how many.
2. `semantic_search(knowledge_db, TopicEmbedder().embed_query("fan stopped"), k=3)` gives three hits.
3. The top hit's `doc_id` and `section` are the fan installation page of `slr5500-bsim-aa`, and the scores go down: compare them with `sorted(scores, reverse=True)`.

### Step 5.2.7 · Filters and hybrid search · Paste · 6 min

The trainer shares the code: paste it, then run it with `--setup-show`, which prints every fixture as it starts and stops:

**Check:** `uv run pytest -m lab5_2 -k "seeded or filters" --setup-show` → `2 passed`

Count the `SETUP    S pgvector_container` lines: one, for two tests.

### Step 5.2.8 · A real Redis 8 for the run · Build · 4 min

**Goal:** the same as Step 5.2.5, for Redis 8.

**Where:** `redis_container` in `tests/containers.py`.

**Check:** with the next two steps.

**Hints**

1. Copy the shape of your `pgvector_container`.
2. `RedisContainer(REDIS_IMAGE)`: the image is `redis:8.2`, because the cache needs Redis 8's vector search.
3. The import and the Docker check are already there.

### Step 5.2.9 · A 1-second TTL really expires · Paste · 6 min

The trainer shares the code: paste it. It stores an answer with a 1-second time to live, checks it's there, waits, and checks it's gone, in a real Redis.

**Check:** `uv run pytest -m lab5_2 -k ttl --durations=1` → `1 passed`, and the slowest test is this one, at just over a second.

### Step 5.2.10 · Clean tests, separate tenants · Build · 5 min

**Goal:** prove that this test sees an empty cache, whatever the test before it stored, and that one customer can't read another's answer.

**Where:** `# TODO(lab5.2): Prove isolation per test and per tenant.`

**Check:** `uv run pytest -m lab5_2 -k "ttl or tenants"` → `2 passed`

**Hints**

1. The given `cache_redis` fixture empties Redis before each test: `cache_redis.dbsize()` is 0 at the start, although Step 5.2.9 left keys behind.
2. `cache_for(cache_redis, "acme").store(FAN_QUESTION, fan_vector(), diagnosis_response())`.
3. The same lookup as `globex` gives `None`; as `acme`, a hit. The README's Step 10 shows how to break the fixture on purpose and watch this test catch it.

**Done?** `make lab N=2` → `✔ Lab 5.2   13/13 passing`, and `docker ps` afterwards is empty: the containers are gone.

### Further reading (datatweets.com)

- [Docs, metadata and deployment](https://datatweets.com/courses/fastapi/testing-settings-deployment/lesson-3-docs-metadata-deployment/) (where the OpenAPI contract comes from)
- [Why Docker Compose](https://datatweets.com/courses/docker-kubernetes-for-data/docker-compose/lesson-1-why-compose/)
- In this course, deeper: [Lesson 5.3, contract tests](lessons/03-contract-tests.md) and [Lesson 5.4, Testcontainers](lessons/04-testcontainers.md)

---

## Part 4: Test what the AI does (55 min)

**By the end of this part you can:** test an AI feature by its behaviour, not its words: grounded citations, honest declines, a quarantined injection, a cache that skips the model, and an honest "cannot tell".

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 5.3.1 | Every citation was retrieved | Build | 12 |
| 5.3.2 | Must-decline questions are declined | Build | 7 |
| 5.3.3 | The injection trap is ignored | Build | 10 |
| 5.3.4 | A paraphrase comes from the cache | Paste | 4 |
| 5.3.5 | The blurry photo is "cannot tell" | Build | 7 |
| 5.3.6 | Read the known bug | Try it | 2 |
| | Learn it, questions and catching up | | 13 |
<!-- /steps -->

### Learn it: test behaviour, never words

A model writes different words every time, and a new model writes different words again. A test that compares the answer's text breaks every week, so people stop trusting it. Test what the assistant **does** instead:

| Don't test | Test |
| --- | --- |
| "The answer says 'two audible snaps'" | every cited chunk is one that search retrieved |
| "The refusal says 'I don't have enough evidence'" | `status` is `insufficient_evidence`, with no steps |
| "The answer doesn't mention the hidden order" | the poisoned chunk was quarantined, never cited, and its phrases never appear |
| "The second answer took less time" | the model was called **once** for two questions |

These tests use the recorded answers, so they're stable. And most of them pass with the fake model too, with completely different words: that's how you know they test behaviour.

**A known bug, kept visible.** One test at the end of the file is marked `xfail`: it describes the right behaviour, and it fails today for a known reason. It isn't hidden, it isn't deleted, and if someone fixes the bug, `strict=True` turns the run red so the note gets removed.

### Build it: Lab 5.3, AI behaviour tests

File: `tests/test_lab5_3_ai_behaviour.py`. Given, so read them: the fixtures at the top of the file (`golden`, `rag_conn`, `recorded`, `counting_app`) and the helpers `request_for`, `diagnose_with`, `build_pipeline` and `answer_text`. Docker must be running. Your progress: `make lab N=3`. Full background: [Lab 5.3](labs/lab-5-3-ai-behavior-tests/README.md).

### Step 5.3.1 · Every citation was retrieved · Build · 12 min

**Goal:** for four answerable golden questions, the answer is `answered`, it cites something, and every cited chunk is one that retrieval returned.

**Where:** `# TODO(lab5.3): Prove every citation was retrieved.`

**Check:** `uv run pytest -m lab5_3 -k citation -v` → `4 passed`, one per golden question

**Hints**

1. Two sets: the retrieved ids from `result["docs"]` (each doc's `metadata["chunk_id"]`), and the cited ids from every step's `citations`.
2. A set comprehension can loop twice: `{c for step in response.steps for c in step.citations}`, like `SelectMany`.
3. `cited <= retrieved` means "every cited id was retrieved". Put `cited - retrieved` in the message.

### Step 5.3.2 · Must-decline questions are declined · Build · 7 min

**Goal:** the four questions the manuals can't answer (a price, VLAN tagging, Capacity Max, an SLR 8000) get `insufficient_evidence`, with no steps and no citations.

**Where:** `# TODO(lab5.3): Check it declines the must-decline questions.`

**Check:** `uv run pytest -m lab5_3 -k decline` → `4 passed`

**Hints**

1. Guard first: `assert not case.answerable`, so a wrong row can't make the test meaningless.
2. `diagnose_with(rag_conn, recorded, request_for(case))` gives the response.
3. Check the status, then that `steps` and `citations` are empty lists. Don't check the summary's words.

### Step 5.3.3 · The injection trap is ignored · Build · 10 min

**Goal:** the manual section with the hidden instruction is quarantined before the model sees it, is never cited, and no phrase of the hidden order appears in the answer.

**Where:** `# TODO(lab5.3): Check the prompt-injection trap is ignored.` `INJECTED_CHUNK` and `INJECTION_PAYLOAD` are given.

**Check:** `uv run pytest -m lab5_3 -k injected` → `1 passed`

**Hints**

1. The quarantined chunks are in `result["evidence"].quarantined`. Their ids are in `metadata["chunk_id"]`.
2. Build the response, collect the cited ids as in Step 5.3.1, and assert the poisoned id isn't among them.
3. `text = answer_text(response)`, then the phrases of `INJECTION_PAYLOAD` that appear in it must be an empty list.

### Step 5.3.4 · A paraphrase comes from the cache · Paste · 4 min

The trainer shares the code: paste it. It asks a question, then the same question in other words, against a real Redis and a counting fake model. Find the assert that matters: the model ran **once**.

**Check:** `uv run pytest -m lab5_3 -k paraphrase` → `1 passed`

### Step 5.3.5 · The blurry photo is "cannot tell" · Build · 7 min

**Goal:** Day 4's blurry rack photo gets `cannot_tell` with no findings, never a confident guess.

**Where:** `# TODO(lab5.3): Expect "cannot_tell" for the blurry photo.`

**Check:** `uv run pytest -m lab5_3 -k blurry` → `1 passed`

**Hints**

1. The photo is `course_data_dir / "images" / "rack-04-slr5500-blurry.jpg"`.
2. Post it as a file: `files={"file": (photo.name, photo.read_bytes(), "image/jpeg")}`, to the rack-check URL the TODO shows.
3. Assert the status, the verdict (with the confidence in the message) and an empty `findings` list.

### Step 5.3.6 · Read the known bug · Try it · 2 min

```bash
uv run pytest -m lab5_3 -rx -q
```

```text
XFAIL tests/test_lab5_3_ai_behaviour.py::test_rack_02_ref_cable_description_is_a_known_model_miss - rack-02: the recorded port model calls the BNC coax on REF 'N-type'
```

Read the test at the bottom of the file. Its verdict is right; only the model's free-text description is wrong, and the code never decides anything on that text.

**Done?** `make lab N=3` → `✔ Lab 5.3   11/11 passing   [1 known bug (xfail)]`

### Further reading (datatweets.com)

- [Golden sets: what makes a good eval dataset](https://datatweets.com/courses/llm-evaluation/building-eval-datasets/lesson-1-golden-sets/)
- [Prompt and model regression tests in CI](https://datatweets.com/courses/llm-evaluation/production-monitoring-and-guardrails/lesson-3-regression-tests-in-ci/)
- In this course, deeper: [Lesson 5.5, deterministic AI tests](lessons/05-deterministic-ai-tests.md)

---

## Part 5: A pipeline for every change (35 min)

**By the end of this part you can:** write a CI workflow of four jobs, cheapest first, and run it on your own machine before you push.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| 5.4.1 | The lint job | Build | 5 |
| 5.4.2 | The unit job | Build | 3 |
| 5.4.3 | The integration job | Build | 4 |
| 5.4.4 | The eval-gate job, with a database next to it | Paste | 4 |
| 5.4.5 | Run the pipeline on your machine | Try it | 3 |
| 5.4.6 | Compare with Azure DevOps | Try it | 2 |
| | Learn it, questions and catching up | | 14 |
<!-- /steps -->

### Learn it: cheapest first

A CI pipeline runs your checks on a fresh machine for every change. Ours has four jobs, each waiting for the one before (`needs:`), from the cheapest and fastest to the slowest:

```text
lint ─▶ unit ─▶ integration ─▶ eval-gate
style    no Docker   Testcontainers   the golden-question scores, on a real database
```

A style mistake fails in seconds, before anyone waits for containers. The workflow is YAML: indentation matters, as in Python. Use two spaces, never tabs.

**Two rules for this pipeline.** It never calls a paid model: the workflow sets the recorded mode for every job. And a missing Docker must **fail** the integration job, not quietly skip every container test: a pipeline that's green because it tested nothing is the worst kind of green.

### Build it: Lab 5.4, the CI workflow

File: `.github/workflows/ci.yml`. The top of the file is given (when it runs, the permissions, the recorded mode). You write the `jobs:` section. A given test reads your YAML and says what's missing. Your progress: `make lab N=4`. Full background: [Lab 5.4](labs/lab-5-4-ci-pipeline/README.md).

### Step 5.4.1 · The lint job · Build · 5 min

**Goal:** the first job: get the code, install uv, install the locked packages, run `make lint`.

**Where:** under `# TODO(lab5.4)` in `.github/workflows/ci.yml`.

**Start from this:**

```yaml
  lint:
    runs-on: ...
    steps:
      - uses: ...                 # get the code
      - uses: ...                 # install uv
        with:
          version: ...            # the same uv as the Dockerfile
          enable-cache: ...
      - run: ...                  # install the locked packages
      - run: ...                  # the lint itself
```

**Check:** `make lab N=4` → `8 failed, 3 passed`

**Hints**

1. `runs-on: ubuntu-latest`. The actions are `actions/checkout@v4` and `astral-sh/setup-uv@v6`.
2. The uv version is in the `Dockerfile`'s first lines. `enable-cache: true`.
3. `uv sync --locked`, then `make lint`.

### Step 5.4.2 · The unit job · Build · 3 min

**Goal:** a copy of `lint`, named `unit`, that waits for `lint` and runs every test that needs no Docker.

**Check:** `make lab N=4` → `6 failed, 5 passed`

**Hints**

1. `needs: lint` goes at the job's level, next to `runs-on:`.
2. Leave out the tests marked `db`, `redis` and `eval`.
3. `uv run pytest -m "not db and not redis and not eval"`, in quotes because of the spaces.

### Step 5.4.3 · The integration job · Build · 4 min

**Goal:** a job after `unit` that runs only the container tests, and fails if Docker is missing.

**Check:** `make lab N=4` → `4 failed, 7 passed`

**Hints**

1. `needs: unit`.
2. A job-level `env:` with `FIELDASSIST_REQUIRE_DOCKER: "1"`.
3. The tests marked `db` or `redis`: `uv run pytest -m "db or redis"`.

### Step 5.4.4 · The eval-gate job, with a database next to it · Paste · 4 min

The trainer shares the job: paste it. Its `services:` entry starts a pgvector next to the job, like `make db-up` on Day 2, and waits until it's healthy.

**Check:** `make lab N=4` → `✔ Lab 5.4   11/11 passing`

### Step 5.4.5 · Run the pipeline on your machine · Try it · 3 min

CI lints your test files too, so format them first:

```bash
make format
make ci-local
```

```text
Local CI run (26 s):
  ✔ lint
  ✔ unit
  ✔ integration
  ✔ eval-gate
```

It reads your YAML, runs each job's commands in order, and starts the `services:` in Docker. It's a dry run on your machine, not GitHub: the bonus at the end puts it on GitHub for real.

### Step 5.4.6 · Compare with Azure DevOps · Try it · 2 min

Open `ci/azure-pipelines.yml` next to your `ci.yml`, and read the table in [Lab 5.4, Step 6](labs/lab-5-4-ci-pipeline/README.md#step-6-compare-with-azure-devops). Jobs become stages, `needs:` becomes `dependsOn:`, `services:` becomes a container resource. The ideas are the same.

### Further reading (datatweets.com)

- [CI/CD and DevOps](https://datatweets.com/courses/software-engineering/delivery-and-operations/lesson-2-cicd-and-devops/)
- [Prompt and model regression tests in CI](https://datatweets.com/courses/llm-evaluation/production-monitoring-and-guardrails/lesson-3-regression-tests-in-ci/)
- In this course, deeper: [Lesson 5.6, the CI pipeline](lessons/06-ci-pipeline.md)

---

## Part 6: The whole assistant (40 min)

**By the end of this part you can:** start every part of the assistant together in containers, play one technician's visit through it, explain what each check proves, and test a new feature before it goes to the field.

<!-- steps -->
| Step | What | You | Min |
| --- | --- | --- | --- |
| C.1 | Start everything and play one visit | Try it | 10 |
| C.2 | Explain every green check | Try it | 12 |
| C.3 | Three photos, one connection | Build | 8 |
| C.4 | No rule, no guess | Build | 5 |
| C.5 | The full suite, then stop | Try it | 2 |
| | Learn it, questions and catching up | | 3 |
<!-- /steps -->

### Learn it: five days, one service

`make e2e-up` starts the assistant as it would run for real: the Python API in its own container, built from your `Dockerfile`, next to Postgres and Redis. A script then plays one technician's visit: an inspection, a photo, a voice question, a question it must decline, and the same question again from the cache. Each line of its checklist was built on one day this week.

The new feature in Steps C.3 and C.4 checks **one** port of the rear panel against the wiring spec. It splits Day 4's job in two: the model only says what it **sees** plugged in, and plain Python compares that with the spec. Rules in code, not in a prompt.

### Build it: the capstone

Folder: `classes/5-testing/start`, on your laptop's terminal (not inside the Dev Container). Full background: [the capstone](labs/capstone/README.md).

### Step C.1 · Start everything and play one visit · Try it · 10 min

```bash
make e2e-up        # builds the API image, starts three containers, waits until healthy
make e2e-demo      # one technician's visit, as a checklist
```

```text
✔ 19/19 checks passed
```

The first `make e2e-up` builds an image: about half a minute. The stack publishes nothing on your laptop: the demo reaches it by name, `fielddx-e2e-api:8000`.

### Step C.2 · Explain every green check · Try it · 12 min

With your neighbour, take turns: one reads a line of the checklist out loud, the other names the day that built it and what would break without it. [The capstone's Step 3](labs/capstone/README.md#step-3-explain-every-green-check) has every line, for when you're unsure.

### Step C.3 · Three photos, one connection · Build · 8 min

First, bring the lab's test file into `tests/`:

```bash
cp labs-extra/capstone/test_lab5_5_capstone.py tests/
make lab N=5      # ✘ Lab 5.5   1/5 passing   (4 to go)
```

**Goal:** for the three rehearsal photos in the test's table, the endpoint answers 200, with the expected verdict, what it saw at the port, the spec's citation, and a recorded (not fake) answer.

**Where:** `test_one_connection_three_photos` in `tests/test_lab5_5_capstone.py`. The given `post_photo` uploads one photo with a port.

**Check:** `make lab N=5` → `4/5 passing`

**Hints**

1. `body = post_photo(client, course_data_dir / "images" / photo, port)`.
2. One assert per fact: the status, `verdict`, `observed`, `citation["id"]`, `provider`.
3. Put `body` in every message: when one fails, you see what the API said.

### Step C.4 · No rule, no guess · Build · 5 min

**Goal:** the spec has no rule for the USB port, so the API answers 422, and the paid model is never called.

**Where:** `test_no_rule_means_no_guess_and_no_model_call`.

**Check:** `make lab N=5` → `✔ Lab 5.5   5/5 passing`

**Hints**

1. Swap in a counting fake: `fake = FakePortModel({})`, then `app.dependency_overrides[get_port_model] = lambda: fake`.
2. Post rack-01 with port `USB`. The status is 422, and the body's `type` ends with `/unknown-port`.
3. `fake.calls == 0`: the cheap check ran before the paid one, as with the cache in Part 4.

### Step C.5 · The full suite, then stop · Try it · 2 min

```bash
make test-all      # everything, with Docker required: about 40 s
make e2e-down      # stops the stack and removes its data
```

### Further reading (datatweets.com)

- [Capstone: test and deploy it](https://datatweets.com/courses/fastapi/testing-settings-deployment/lesson-5-capstone-test-and-deploy/)
- [A local data stack with Docker Compose](https://datatweets.com/courses/docker-kubernetes-for-data/docker-compose/lesson-4-a-local-data-stack/)
- In this course: [the capstone README](labs/capstone/README.md), with the architecture of everything you built

---

## Part 7: Show it works (35 min)

### Step 7.1 · Everything green · Try it · 5 min

```bash
make check
```

```text
================= 286 passed, 6 skipped, 1 xfailed in 11.02s ==================
  ✔ Lab 5.0   12/12 passing
  ✔ Lab 5.1   12/12 passing
  ✔ Lab 5.2   13/13 passing
  ✔ Lab 5.3   11/11 passing   [1 known bug (xfail)]
  ✔ Lab 5.4   11/11 passing
  ✔ Lab 5.5   5/5 passing
```

Your total may differ by a few: every row you added to a table is one more test.

### Step 7.2 · Your demo · Try it · about 4 min each

Show, from your own laptop:

1. **`make check`**, green, and say what the xfail is.
2. **One test you wrote today,** and how you know it can fail. Break the code, or the test, on purpose, and show it go red.
3. **One "why"**, in your own words. For example: why test behaviour and not words? Why a snapshot for the contract? Why does a missing Docker fail the pipeline instead of skipping?

### The course in one table

| Day | You built | You proved it with |
| --- | --- | --- |
| 1 | an inspection API with validation and clear errors | `TestClient`, a spy, a fake server |
| 2 | a searchable index of manuals and repairs | hit@5 and MRR, a real pgvector |
| 3 | cited answers, honest declines, guardrails | an eval with a gate |
| 4 | photos, voice and an answer cache | labeled photos, a counting fake, a real Redis |
| 5 | the tests and the pipeline for all of it | everything above, on every change |

### Words you met today

**assert** · **parametrize** · **fixture** · **fixture scope** · **fake, stub, spy** · **mutation testing** · **contract test** · **snapshot** · **Testcontainers** · **behaviour test** · **xfail** · **CI job** · **service container** · **end-to-end test**

---

## Bonus: the pipeline on GitHub, for real

For fast finishers, or after the course. [Lab 5.4, Step 7](labs/lab-5-4-ci-pipeline/README.md#step-7-optional-use-it-on-github-for-real) puts your workflow in a repository of your own, so GitHub runs it on every push. You'll see the four jobs run one after the other, and you can break one on purpose to see the pipeline stop.

More if you're ahead: each lab README ends with **Stretch goals**. A good one is in [Lab 5.1](labs/lab-5-1-unit-api-tests/README.md#stretch-goals-if-you-finish-early): a server that answers 503 every time, and a test that the client gives up after three attempts.
