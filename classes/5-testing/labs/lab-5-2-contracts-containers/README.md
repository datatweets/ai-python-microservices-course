# Lab 5.2: Contract tests and real-container tests

**Goal:** lock the API contract the C# client relies on, prove invalid payloads never reach the ACL, and test retrieval and the cache against a real pgvector and a real Redis · **Time:** 70 min · **Files you'll edit:** `tests/test_lab5_2_contracts.py`, `tests/containers.py`, `tests/test_lab5_2_containers.py`

## What you'll build

Two kinds of test from Lessons 5.3 and 5.4:

- **Contract tests** (Part 1): an OpenAPI snapshot test with an "update snapshot" switch, a test of what the generated C# client relies on, and seven invalid payloads that must never reach the C# ACL.
- **Container tests** (Part 2): your own session-scoped `pgvector_container` and `redis_container` fixtures, then retrieval tests against real pgvector and cache tests against real Redis 8.

When a contract changes, you'll see exactly where:

```text
E   AssertionError: The API contract changed in 1 places (the C# client depends on it):
E       $.components.schemas.InspectionResponse.properties.etaMinutes: added
E     If this change is on purpose, run `make snapshot` and commit the new file.
```

## Before you start

- [ ] You've read [Lesson 5.3](../../lessons/03-contract-tests.md) and [Lesson 5.4](../../lessons/04-testcontainers.md).
- [ ] You're in `classes/5-testing/start`. Search for `TODO(lab5.2)`: there are nine markers in three files.
- [ ] Part 1 (Steps 1–4) needs no Docker. Part 2 (Steps 5–10) needs Docker running. The first run downloads `pgvector/pgvector:pg17` (about 485 MB) and `redis:8.2` (about 160 MB) if Classes 2–4 didn't already.
- [ ] Your work is committed (or at least saved): Step 4 changes a file on purpose and then puts it back with `git checkout`.
- [ ] Already given, so read them: `contract_differences`, `current_contract` and `write_snapshot` at the top of `tests/test_lab5_2_contracts.py`; the `update_snapshot` fixture and the `--update-snapshot` option in `tests/conftest.py`; `knowledge_db`, `cache_redis`, `database_url` and `redis_url_of` in `tests/containers.py`; `skip_without_docker` in `tests/docker_support.py`; `sample_chunks`, `index_rows`, `TopicEmbedder` and `diagnosis_response` in `tests/fakes.py`.

Run `make lab N=2` now:

```text
ERROR tests/test_lab5_2_containers.py::test_filters_run_in_sql_and_hybrid_finds_exact_codes
ERROR tests/test_lab5_2_containers.py::test_a_cached_answer_expires_after_its_ttl
ERROR tests/test_lab5_2_containers.py::test_each_test_starts_with_an_empty_cache_and_tenants_stay_apart
============ 9 failed, 1 skipped, 243 deselected, 4 errors in 0.33s ============
================================= Lab progress =================================
  ✘ Lab 5.2   0/13 passing   (13 to go)
```

The `deselected` number varies (it depends on how many rows your Lab 5.1 table has); only the `passed`, `failed` and `errors` counts must match.

Thirteen tests: 2 contract tests, 7 invalid-payload rows and 4 container tests. The 4 errors are the container tests: they fail in setup, in your TODO fixtures (`NOT DONE YET → TODO(lab5.2): Start a pgvector container and yield it.`).

**If you're behind,** skip Step 4 (read it instead) and Step 9 (paste its answer).

## Part 1: Contract tests

### Step 1: The OpenAPI snapshot test

Open `tests/test_lab5_2_contracts.py` and find `# TODO(lab5.2): Compare the contract with the snapshot.` The test has two modes, chosen by the `update_snapshot` fixture: **compare** (the normal run) and **update** (`make snapshot`). Follow the three numbered comments.

In update mode the test writes the file and then **skips**, never passes. A run that rewrote the baseline proves nothing, and the skip message tells you to review the diff.

<details><summary>Hint</summary>

`current = current_contract()`. If `update_snapshot`: `write_snapshot(current)` then `pytest.skip("...")`, and nothing after it runs. Otherwise `snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))` and `changes = contract_differences(snapshot, current)`. The assert message can join the lines: `"\n  ".join(changes[:20])`.
</details>

<details><summary>Show the answer</summary>

```python
    current = current_contract()
    if update_snapshot:
        write_snapshot(current)
        pytest.skip(f"Snapshot updated: {SNAPSHOT.name}. Review the git diff before you commit.")
    assert SNAPSHOT.exists(), f"No snapshot yet. Create it with: make snapshot ({SNAPSHOT})"
    snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    changes = contract_differences(snapshot, current)
    assert not changes, (
        f"The API contract changed in {len(changes)} places (the C# client depends on it):\n  "
        + "\n  ".join(changes[:20])
        + "\nIf this change is on purpose, run `make snapshot` and commit the new file."
    )
```
</details>

Check:

```bash
uv run pytest -m lab5_2 -k snapshot
```

```text
================= 1 passed, 1 skipped, 255 deselected in 0.12s =================
```

(The `1 skipped` is the optional WebRTC file, as in Lab 5.1. The `deselected` number depends on how many table rows you wrote there.)

### Step 2: What the C# client relies on

Find `# TODO(lab5.2): Check what the C# client relies on.` The snapshot says "something changed". This test names the three things that must never change, so its failure explains itself.

<details><summary>Hint</summary>

`contract = current_contract()`. The operation is `contract["paths"][URL]["post"]`, and the request schema is `contract["components"]["schemas"]["InspectionRequest"]`. Compare `set(request_schema["required"])` with the six names. For "no nullable unions", the simplest check is on the text: `'{"type": "null"}' not in json.dumps(contract)`.
</details>

Check:

```bash
uv run pytest -m lab5_2 -k csharp
```

```text
================= 1 passed, 1 skipped, 255 deselected in 0.13s =================
```

### Step 3: Invalid payloads never reach the ACL

Find `# TODO(lab5.2): Prove invalid payloads never reach the ACL.` `INVALID_PAYLOADS` above it is given: seven rows, each a change to a valid inspection. This test uses the given `client` and `fake_acl` fixtures. They're the same `FakeAclClient` object, because the `app` fixture injects `fake_acl`.

<details><summary>Hint</summary>

Three asserts: `response.status_code == 422` (put `changes` and `response.text[:200]` in the message), `response.json()["type"].endswith("/validation-error")`, and `fake_acl.calls == []`.
</details>

Check:

```bash
uv run pytest -m lab5_2 -k invalid -v
```

```text
tests/test_lab5_2_contracts.py::test_an_invalid_payload_never_reaches_the_acl[bad-site-id] PASSED [ 14%]
tests/test_lab5_2_contracts.py::test_an_invalid_payload_never_reaches_the_acl[a-name-not-an-id] PASSED [ 28%]
tests/test_lab5_2_contracts.py::test_an_invalid_payload_never_reaches_the_acl[unknown-severity] PASSED [ 42%]
tests/test_lab5_2_contracts.py::test_an_invalid_payload_never_reaches_the_acl[no-symptoms] PASSED [ 57%]
tests/test_lab5_2_contracts.py::test_an_invalid_payload_never_reaches_the_acl[in-the-future] PASSED [ 71%]
tests/test_lab5_2_contracts.py::test_an_invalid_payload_never_reaches_the_acl[no-timezone] PASSED [ 85%]
tests/test_lab5_2_contracts.py::test_an_invalid_payload_never_reaches_the_acl[extra-field] PASSED [100%]
================= 7 passed, 1 skipped, 249 deselected in 0.14s =================
```

`a-name-not-an-id` matters most: `technicianId` must be an id like `TECH-0007`, never a person's name, so a name is rejected before it can reach the system of record.

### Step 4: Change the contract on purpose

No new test code: you'll watch your snapshot test work. In `app/models/inspection.py`, add one optional field to `InspectionResponse`, after `received_at`:

```python
    received_at: datetime
    eta_minutes: int | None = None
    correlation_id: str
```

Run the contract tests:

```bash
uv run pytest -m lab5_2 -k "snapshot or csharp"
```

```text
E   AssertionError: The API contract changed in 1 places (the C# client depends on it):
E       $.components.schemas.InspectionResponse.properties.etaMinutes: added
E     If this change is on purpose, run `make snapshot` and commit the new file.
```

The snapshot test caught it. The C# test still passes: an added optional field isn't one of the three things it guards. Now pretend the change is on purpose and accept it:

```bash
make snapshot
```

```text
uv run pytest tests/test_lab5_2_contracts.py --update-snapshot -q
s........                                                                [100%]
8 passed, 1 skipped in 0.14s
================================= Lab progress =================================
  ✔ Lab 5.2   8/8 passing   [1 skipped]
```

The `s` is your snapshot test, skipped on purpose after writing the file. Now do what the message says and review the diff:

```bash
git diff contracts/openapi.snapshot.json
```

```text
@@ -947,6 +947,10 @@
             "format": "date-time",
             "title": "Receivedat"
           },
+          "etaMinutes": {
+            "type": "integer",
+            "title": "Etaminutes"
+          },
           "correlationId": {
```

In a real pull request, this diff is what the C# team reviews. Notice `"type": "integer"` with no `null` option, and `etaMinutes` isn't in `required`: `drop_null_options` at work. Put both files back:

```bash
git checkout -- app/models/inspection.py contracts/openapi.snapshot.json
uv run pytest -m lab5_2 -k "snapshot or csharp"     # 2 passed again
```

Try a rename too, if you have time: `work_order_id` → `work_order_number`. The failure lists three places (removed, added, and the `required` list). That one **would** break the generated client. Then `git checkout` again.

## Part 2: Real containers

Start Docker now if it isn't running.

### Step 5: The `pgvector_container` session fixture

Open `tests/containers.py` and find `# TODO(lab5.2): Start a pgvector container and yield it.` Your fixture starts **one** pgvector container for the whole run and yields the container object. The given `knowledge_db` fixture below it turns that into an empty database per test. The `skip_without_docker("database")` line and the import are already there.

<details><summary>Hint</summary>

Three lines: a `with PostgresContainer(...) as postgres:` block using the arguments in the TODO comment, and `yield postgres` **inside** it. The container is removed when the `with` block ends, which happens when pytest resumes the fixture after the last test of the session.
</details>

<details><summary>Show the answer</summary>

```python
    with PostgresContainer(
        PGVECTOR_IMAGE, username="course", password="course", dbname=LAB5_DB_NAME, driver=None
    ) as postgres:
        yield postgres
```
</details>

Check:

```bash
uv run pytest -m lab5_2 -k "seeded or filters"
```

```text
NOT DONE YET → TODO(lab5.2): Seed 5 chunks and check the top hit.
NOT DONE YET → TODO(lab5.2): Check the filters and a hybrid search.
================= 2 failed, 1 skipped, 254 deselected in 4.40s =================
```

Errors became failures: setup now works (a real container started, in about 4 s), and the tests reach their own TODOs.

### Step 6: Seed five chunks and check the top hit

Open `tests/test_lab5_2_containers.py` and find `# TODO(lab5.2): Seed 5 chunks and check the top hit.` The `knowledge_db` parameter is a psycopg connection to an **empty** knowledge index in your container. Seed it, search it, and check the result with the real `<=>` operator.

<details><summary>Hint</summary>

`assert upsert_chunks(knowledge_db, index_rows(sample_chunks())) == 5`. Then `hits = semantic_search(knowledge_db, TopicEmbedder().embed_query("fan stopped"), k=3)`. Compare a tuple: `(hits[0].doc_id, hits[0].section) == ("rx-200-manual-v3.1", "5.1 PA fan alarm")`. For "best first": `scores = [hit.score for hit in hits]` and `scores == sorted(scores, reverse=True)`.
</details>

Check:

```bash
uv run pytest -m lab5_2 -k seeded
```

```text
================= 1 passed, 1 skipped, 255 deselected in 1.79s =================
```

### Step 7: Filters and hybrid search, in real SQL

Find `# TODO(lab5.2): Check the filters and a hybrid search.` This test starts from an **empty** table again, so it seeds the five chunks itself. That's isolation per test: it doesn't depend on Step 6's rows.

<details><summary>Hint</summary>

Search with one query vector and two filters: `filters=SearchFilters(model="RX-300")` (two hits, both `model == "RX-300"`) and `filters=SearchFilters(source="work_order")` (only `wo-sr-001037`). Then `hybrid_search(knowledge_db, "E-35", TopicEmbedder().embed_query("E-35"), k=1)`: the full-text half matches the exact alarm code, so `code[0].doc_id == "rx-300-manual-v2.0"`. `{hit.model for hit in rx300} == {"RX-300"}` is a neat way to say "every hit is an RX-300".
</details>

<details><summary>Show the answer</summary>

```python
    upsert_chunks(knowledge_db, index_rows(sample_chunks()))
    vector = TopicEmbedder().embed_query("sync lost after a storm")
    rx300 = semantic_search(knowledge_db, vector, k=5, filters=SearchFilters(model="RX-300"))
    assert {hit.model for hit in rx300} == {"RX-300"} and len(rx300) == 2
    orders = semantic_search(knowledge_db, vector, k=5, filters=SearchFilters(source="work_order"))
    assert [hit.doc_id for hit in orders] == ["wo-sr-001037"]
    code = hybrid_search(knowledge_db, "E-35", TopicEmbedder().embed_query("E-35"), k=1)
    assert code[0].doc_id == "rx-300-manual-v2.0", f"Expected the VSWR chunk, got {code[0]}"
```
</details>

Check, and watch the fixtures work with `--setup-show`:

```bash
uv run pytest -m lab5_2 -k "seeded or filters" --setup-show
```

```text
SETUP    S event_loop_policy
SETUP    S pgvector_container
        SETUP    F knowledge_db (fixtures used: pgvector_container)
        tests/test_lab5_2_containers.py::test_seeded_chunks_are_searchable_and_the_top_hit_is_right (fixtures used: event_loop_policy, knowledge_db, pgvector_container) .
        TEARDOWN F knowledge_db
        SETUP    F knowledge_db (fixtures used: pgvector_container)
        tests/test_lab5_2_containers.py::test_filters_run_in_sql_and_hybrid_finds_exact_codes (fixtures used: event_loop_policy, knowledge_db, pgvector_container) .
        TEARDOWN F knowledge_db
TEARDOWN S pgvector_container
TEARDOWN S event_loop_policy
================= 2 passed, 1 skipped, 254 deselected in 1.81s =================
```

One container (`S`, session) and a fresh, empty index per test (`F`, function). The first and last lines are `event_loop_policy`, pytest-asyncio's own session fixture (Lesson 5.4); ignore it.

### Step 8: The `redis_container` session fixture

Back in `tests/containers.py`, find `# TODO(lab5.2): Start a Redis 8 container and yield it.` It's the same pattern with `RedisContainer(REDIS_IMAGE)`. The given `cache_redis` fixture flushes it and recreates the cache's vector index for each test.

Check:

```bash
uv run pytest -m lab5_2 -k "ttl or tenants"
```

```text
NOT DONE YET → TODO(lab5.2): Store with a 1 s TTL and watch it expire.
NOT DONE YET → TODO(lab5.2): Prove isolation per test and per tenant.
================= 2 failed, 1 skipped, 254 deselected in 0.76s =================
```

Redis starts in well under a second once the image is local.

### Step 9: A 1-second TTL really expires

Find `# TODO(lab5.2): Store with a 1 s TTL and watch it expire.` The semantic cache stores two keys per answer: the answer itself, and a `:vec` hash that the vector index searches. Both must expire, or Redis fills up with orphans. Only a real Redis can prove that.

Store a second answer too, for tenant `globex`, with the default TTL of an hour. After the wait, only its two keys are left. That proves the TTL is per key, not "Redis forgot everything". It also leaves two keys behind on purpose, for Step 10.

<details><summary>Hint</summary>

`cache = cache_for(cache_redis, ttl_seconds=1)`, then `cache.store(FAN_QUESTION, fan_vector(), diagnosis_response())`. `cache.lookup(...)` now returns a hit whose `kind` is `"hit-exact"`. List the keys with `list(cache_redis.scan_iter(match="fielddx:cache:*"))`: there are 2, and `cache_redis.ttl(key)` is 0 or 1 for each. Then `cache_for(cache_redis, "globex").store(...)` with the same three arguments. After `time.sleep(1.5)`, the first lookup is `None` and 2 keys are left, both with `b":globex:"` in their name (keys come back as `bytes`).
</details>

<details><summary>Show the answer</summary>

```python
    cache = cache_for(cache_redis, ttl_seconds=1)
    cache.store(FAN_QUESTION, fan_vector(), diagnosis_response())
    hit = cache.lookup(FAN_QUESTION, fan_vector())
    assert hit is not None and hit.kind == "hit-exact"
    keys = list(cache_redis.scan_iter(match="fielddx:cache:*"))
    assert len(keys) == 2 and all(cache_redis.ttl(key) in (0, 1) for key in keys)
    cache_for(cache_redis, "globex").store(FAN_QUESTION, fan_vector(), diagnosis_response())
    time.sleep(1.5)
    assert cache.lookup(FAN_QUESTION, fan_vector()) is None, "The answer outlived its TTL"
    left = list(cache_redis.scan_iter(match="fielddx:cache:*"))
    assert len(left) == 2 and all(b":globex:" in key for key in left), "Only the 1 s keys expire"
```
</details>

Check, with timings:

```bash
uv run pytest -m lab5_2 -k ttl --durations=1
```

```text
1.52s call     tests/test_lab5_2_containers.py::test_a_cached_answer_expires_after_its_ttl
================= 1 passed, 1 skipped, 255 deselected in 2.17s =================
```

This is the one test today that waits on the clock. It waits 1.5 s for a 1 s TTL (a safe margin) and asserts on the keys being gone, not on a time.

### Step 10: Isolation per test and per tenant

Find `# TODO(lab5.2): Prove isolation per test and per tenant.` Two kinds of isolation in one test. **Per test:** Step 9 left two hour-long keys in this Redis, yet `cache_redis.dbsize()` is 0 here. **Per tenant:** an answer stored for tenant `acme` must never be served to tenant `globex`, for the same question and the same vector.

Check:

```bash
uv run pytest -m lab5_2 -k tenants
```

```text
================= 1 passed, 1 skipped, 255 deselected in 0.58s =================
```

**Break it, and watch it fail.** A passing test proves something only if it *can* fail. In `tests/containers.py`, put a `#` in front of `client.flushdb()` in the `cache_redis` fixture, then run Steps 9 and 10 together (Step 10 alone runs first, so there's nothing to flush):

```bash
uv run pytest -m lab5_2 -k "ttl or tenants"
```

```text
E   AssertionError: cache_redis should hand every test an empty Redis
E   assert 2 == 0
...
============ 1 failed, 1 passed, 1 skipped, 254 deselected in 2.32s ============
```

The 2 is Step 9's `globex` keys. Remove the `#` again. Before Step 9 left those keys, this test passed even without `flushdb()`: Step 9's own keys had expired, so "empty" was true by luck. That's a **vacuous** test (Lesson 5.5).

## Check your work

```bash
make lab N=2
```

```text
================ 13 passed, 1 skipped, 243 deselected in 3.83s =================
================================= Lab progress =================================
  ✔ Lab 5.2   13/13 passing
```

### Why `make check` starts two of each

Run `make check`, and while it runs, `docker ps` in a second terminal:

```text
redis:8.2                  Up Less than a second
pgvector/pgvector:pg17     Up 2 seconds
redis:8.2                  Up 3 seconds
pgvector/pgvector:pg17     Up 7 seconds
testcontainers/ryuk:0.8.1  Up 7 seconds
```

Two Postgres and two Redis. The Class 2–4 tests use the given `pgvector_url` and `redis_url` fixtures, and your Lab 5.2 tests use your `pgvector_container` and `redis_container`. They're kept separate so the earlier tests passed while yours were still TODOs. Ryuk is the cleanup helper. When the run ends, `docker ps` is empty again. In a real project you'd keep one session fixture per service.

Without Docker, these four tests are **skipped**, and the table says `✔ Lab 5.2   9/9 passing   [4 skipped: start Docker]`. Under `make test-all` they **fail** instead (Lab 5.4 explains why CI wants that).

## Stretch goals (if you finish early)

- Write a test that a different `source_version` misses: store with `SemanticCache(..., source_version=1)`, then look up with `source_version=2`. That's how a re-index invalidates the cache (Class 4).
- Add an eighth invalid payload row, for example a serial number with lowercase letters, or 11 symptoms.
- Time the session scope: change `pgvector_container` to `scope="function"` for one run of `make lab N=2` and compare the time. Then change it back.

## Stuck?

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `ERROR at setup of test_seeded_...` with `NOT DONE YET → TODO(lab5.2): Start a pgvector container and yield it.` | Step 5 isn't done | Write the fixture in `tests/containers.py` |
| `SKIPPED ... Docker is not running, so the database tests are skipped. Start Docker and run again.` | Docker Desktop is closed | Start Docker and run again |
| A container test hangs for a minute on the first run | The image is downloading | Wait; later runs take seconds |
| `docker.errors.NotFound: ... No such container: ...` and `RuntimeError: exception while checking for strategy ...` in setup | `yield` is outside the `with` block, so the container was already removed | Indent `yield postgres` inside the `with` |
| `AssertionError: Only ever empty a database named *_test` | `dbname` isn't `LAB5_DB_NAME` | Use `dbname=LAB5_DB_NAME` (`fielddx_lab5_test`) |
| `psycopg.ProgrammingError: missing "=" after "postgresql+psycopg2://course:course@localhost:..." in connection info string` | `driver=None` is missing, so the URL is in SQLAlchemy form | Add `driver=None` to `PostgresContainer(...)` |
| `The API contract changed in 1 places` and you didn't touch the API | Step 4's change is still there | `git checkout -- app/models/inspection.py contracts/openapi.snapshot.json` |
| `make snapshot` shows `s` and the test never passes | That's update mode: it skips on purpose | Run `uv run pytest -m lab5_2 -k snapshot` to compare |
| `AssertionError: assert (2 == 2 and False)` on the TTL line | The cache was made with the default TTL (an hour), so `ttl(key)` isn't 0 or 1 | `cache_for(cache_redis, ttl_seconds=1)` |
