# Class 5 quiz

> **Time:** 10 min · Eight questions on today's ideas. Answer each one first, then open the answer.

## 1. Two fixtures for one container

Lab 5.2 has a session-scoped `pgvector_container` (yours) and a function-scoped `knowledge_db` (given). Why two fixtures instead of one? What would go wrong with only a session-scoped connection, and what with only a function-scoped container?

<details><summary>Answer</summary>

The session fixture pays the expensive part once: starting pgvector takes seconds, so one container serves the whole run (an xUnit `ICollectionFixture<T>`). The function fixture gives every test a clean state: it connects, creates the schema and runs `TRUNCATE`, so no test depends on another test's rows. With only a session-scoped connection, the tests would share rows: Step 7's filter test would see Step 6's chunks twice, or pass only in one order. With only a function-scoped container, every test would wait for a new container: correct, but many times slower. `pytest --setup-show` shows the pattern: `SETUP S pgvector_container` once, `SETUP F knowledge_db` per test. (Lessons 5.1 and 5.4, Lab 5.2)
</details>

## 2. Errors versus failures

A fresh `make check` reports `33 failed ... 6 errors`. What's the difference between a failed test and an errored one in pytest, and why are exactly those six tests errors?

<details><summary>Answer</summary>

A **failure** is the test body raising: an `assert` that didn't hold, or a TODO's `NotImplementedError`. An **error** means something broke **before** the body ran, in a fixture's setup (or teardown). The two Lab 5.1 tests that take `api_client`, and the four Lab 5.2 container tests that take `knowledge_db` or `cache_redis`, error because those fixtures depend on TODO fixtures (`api_client`, `pgvector_container`, `redis_container`), which raise `NotImplementedError`. The reporter still shows them as `NOT DONE YET → TODO(lab5.1): Write the api_client factory fixture.` Once you write the fixtures, the errors become ordinary failures in the test bodies. (Lesson 5.1, Labs 5.1 and 5.2)
</details>

## 3. A spy or respx?

Lab 5.1 tests the inspection endpoint with a `FakeAclClient` and checks `acl.calls`. It tests `AclClient` with respx instead. Why not use the fake for both, or respx for both?

<details><summary>Answer</summary>

They test different code. The endpoint test is about **our endpoint**: did it compute P2 and call the ACL once, with the client's `Idempotency-Key` and correlation id? A spying fake, injected with `dependency_overrides`, answers that without any HTTP. The respx test is about **the client itself**: the retry after a timeout, the same `Idempotency-Key` on both attempts, the camelCase JSON body. A fake `AclClient` would skip exactly that code, so respx fakes the C# service one level lower, at the HTTP layer, and keeps our client real. Using respx for the endpoint test would work, but it would test two things at once and fail for either. (Lesson 5.2, Lab 5.1)
</details>

## 4. The snapshot went red

You add `eta_minutes: int | None = None` to `InspectionResponse`. `test_openapi_matches_the_reviewed_snapshot` fails, while `test_the_contract_keeps_what_the_csharp_client_relies_on` passes. Why do both results make sense, and what do you do next?

<details><summary>Answer</summary>

The snapshot test fails on **any** change, here `$.components.schemas.InspectionResponse.properties.etaMinutes: added`, so a contract change is always a decision. The second test only guards what a generated C# client depends on: `operationId` `createInspection`, the required request fields, and no `{"type": "null"}` options. An optional field added to a response breaks none of those, and `drop_null_options` turned `int | None` into a plain, not-required `integer`. Next: decide it's on purpose, run `make snapshot` (the test **skips** after rewriting the file), review `git diff contracts/openapi.snapshot.json`, and commit it with the code, so the C# team sees the change in the pull request. Never run `make snapshot` just to turn a red test green. (Lesson 5.3, Lab 5.2)
</details>

## 5. Skipped, failed or xfailed?

Classify each one and say why: (a) a Redis test on a laptop where Docker is off, under `make check`; (b) the same test in the CI integration job; (c) rack-03, which the recorded model reads as `ok`; (d) rack-03 after a new recording says `miswired`.

<details><summary>Answer</summary>

(a) **Skipped**: `skip_without_docker` skips with `Docker is not running, so the Redis tests are skipped. Start Docker and run again.` The test can't run here, which says nothing about the code. (b) **Failed** (an error in setup): the job sets `FIELDASSIST_REQUIRE_DOCKER=1`, so a missing Docker fails loudly. Otherwise a broken runner would go green having tested nothing. (c) **xfailed**: `@pytest.mark.xfail(strict=True, reason=...)` documents a known bug. The test runs, fails as expected, and the table shows `[1 known bug (xfail)]`. (d) **Failed**, as `[XPASS(strict)]`: the known bug is gone, and strict mode makes you notice and remove the marker, so the note can't go stale. (Lessons 5.4 and 5.5, Lab 5.3)
</details>

## 6. Behavior, not wording

A colleague writes `assert "check the PA fan" in response.steps[0].action.lower()` for golden g01. It passes today. Why is it a poor test, and what would you assert instead?

<details><summary>Answer</summary>

It asserts **wording**, which changes with every model version, prompt tweak or re-recording. It will go red without any real regression, and a suite that goes red for no reason stops being trusted: a flaky test. Assert the **behavior** instead: `response.status == "answered"`, at least one citation, and every cited chunk id in the set of retrieved ids (`cited <= retrieved`). That's what "grounded" means, and it holds for any wording. In Lab 5.3 the citation test even passes with the fake model, whose words are completely different. (Lesson 5.5, Lab 5.3)
</details>

## 7. Proving the cache saved a model call

How does `test_a_paraphrase_is_served_from_the_cache_without_the_llm` prove that the second question didn't call the model? Why not measure that the second response was faster?

<details><summary>Answer</summary>

The `counting_app` fixture wires `/diagnose` to `FakeDiagnosisLLM`, whose `calls` counter goes up each time the model really runs, and to a real, empty Redis. The test asserts `X-Cache` is `miss` then `hit-semantic`, `llm.calls == 1`, and the second `usage` has `cached: true` and `inputTokens: 0`. Those are facts about what happened, the Moq `Verify(..., Times.Once)` of this test. A timing assert ("the second call took under 50 ms") is a flaky-test trap: a busy CI runner or a cold container makes it fail on correct code. The end-to-end demo does print the timings (about 142 ms, then 31 ms), but it checks the cache header and the 0 tokens, not the milliseconds. (Lesson 5.5, Lab 5.3, Capstone)
</details>

## 8. Reading the pipeline

The CI workflow has four jobs: `lint` → `unit` → `integration` → `eval-gate`. Why this order? Why does `integration` use Testcontainers while `eval-gate` uses a `services:` container? And what is `needs:` in Azure DevOps?

<details><summary>Answer</summary>

Cheapest first: a lint error fails in seconds, before any container starts, and each job runs only if the one it `needs` passed. That saves runner minutes and gives the fastest feedback. `integration` runs the same Testcontainers fixtures as your laptop, on the Ubuntu runner's built-in Docker: tests start what they need. `eval-gate` runs plain **commands**, `make index` then `make eval`, which expect a database already running. A service container provides it, health-checked and mapped to `localhost:5432`, like `make db-up` in class. `needs: lint` is `dependsOn: Lint` in Azure DevOps (see `ci/azure-pipelines.yml`), `runs-on` is `pool: vmImage`, and `uses:` is a task. (Lesson 5.6, Lab 5.4)
</details>
