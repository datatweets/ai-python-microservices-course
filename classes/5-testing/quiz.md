# Day 5 quiz: Test the Assistant End to End

> **Time:** 10 min · Eight questions on today's ideas. Answer each one first, then open the answer.

## 1. Two fixtures for one container

Lab 5.2 has a session-scoped `pgvector_container` (yours) and a function-scoped `knowledge_db` (given). Why two fixtures instead of one? What would go wrong with only a session-scoped connection, and what with only a function-scoped container?

## 2. Errors versus failures

A fresh `make check` reports `33 failed ... 6 errors`. What's the difference between a failed test and an errored one in pytest, and why are exactly those six tests errors?

## 3. A spy or respx?

Lab 5.1 tests the inspection endpoint with a `FakeAclClient` and checks `acl.calls`. It tests `AclClient` with respx instead. Why not use the fake for both, or respx for both?

## 4. The snapshot went red

You add `eta_minutes: int | None = None` to `InspectionResponse`. `test_openapi_matches_the_reviewed_snapshot` fails, while `test_the_contract_keeps_what_the_csharp_client_relies_on` passes. Why do both results make sense, and what do you do next?

## 5. Skipped, failed or xfailed?

Classify each one and say why: (a) a Redis test on a laptop where Docker is off, under `make check`; (b) the same test in the CI integration job; (c) rack-02's REF cable, which the recorded model describes as "N-type" (it's a BNC plug); (d) the same test after a new recording says "BNC".

## 6. Behavior, not wording

A colleague writes `assert "two audible snaps" in response.steps[0].action.lower()` for golden g01. It passes today. Why is it a poor test, and what would you assert instead?

## 7. Proving the cache saved a model call

How does `test_a_paraphrase_is_served_from_the_cache_without_the_llm` prove that the second question didn't call the model? Why not measure that the second response was faster?

## 8. Reading the pipeline

The CI workflow has four jobs: `lint` → `unit` → `integration` → `eval-gate`. Why this order? Why does `integration` use Testcontainers while `eval-gate` uses a `services:` container? And what is `needs:` in Azure DevOps?

