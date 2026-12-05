# Lesson 5.4: Testcontainers: real pgvector and Redis in your tests

> **In this lesson** you'll learn how Testcontainers starts and removes real databases from test code, what Ryuk is for, and how session fixtures, seeding and per-test cleanup keep container tests fast and isolated.
> **Time:** 10 min read + 5 min try-it · **You need:** Lesson 5.1, Docker running

## Why this matters

Retrieval is SQL: the `<=>` distance operator, `WHERE` filters, full-text ranking and an HNSW index. The cache is Redis commands: TTLs, tenant prefixes and a vector index. A mock of Postgres or Redis only proves what you **believe** they do. It will happily "find" a row your SQL never matches. The project brief asks for exactly this: test the retrieval logic against real databases, in CI, without anything left running afterwards.

## The idea

**Testcontainers** is a library that starts a real service in Docker from test code, tells you its address, and removes it when you're done. You met it in Class 2 (Lab 2.4). Today you write the fixtures yourself.

### The lifecycle

```python
with PostgresContainer(PGVECTOR_IMAGE, username="course", password="course",
                       dbname=LAB5_DB_NAME, driver=None) as postgres:
    url = postgres.get_connection_url()   # postgresql://course:course@localhost:53412/...
    ...                                   # the tests use the database here
# leaving the with-block stops and removes the container
```

1. **Start:** `docker run` the image (`pgvector/pgvector:pg17`) with a random free host port.
2. **Wait:** until the service really answers, not just until the process started.
3. **Use:** `get_connection_url()`, or `get_container_host_ip()` and `get_exposed_port(6379)`, give you the address. Never hard-code `localhost:5432`.
4. **Stop:** the context manager removes the container, even if a test failed.

`driver=None` asks for a plain `postgresql://` URL, which psycopg 3 understands. Without it you'd get `postgresql+psycopg2://`, the SQLAlchemy form.

### Ryuk: the cleanup safety net

What if pytest crashes, or you press Ctrl+C in the middle? The `with` block never finishes. Testcontainers covers that with **Ryuk**, a tiny helper container (`testcontainers/ryuk`) started next to yours. It watches the test process, and when the connection drops, it removes every container that process started. That's why a container test leaves nothing behind, even after a crash. Don't turn Ryuk off (`TESTCONTAINERS_RYUK_DISABLED`) unless your CI's own cleanup replaces it.

### Session scope plus per-test isolation

Starting pgvector takes a few seconds; one test takes milliseconds. So split the work into two fixtures:

| Fixture | Scope | Job | Who writes it |
| --- | --- | --- | --- |
| `pgvector_container` | session | start pgvector once, yield the container | you (Lab 5.2) |
| `knowledge_db` | function | connect, create the schema, `TRUNCATE` the tables, yield a connection | given |
| `redis_container` | session | start `redis:8.2` once, yield the container | you (Lab 5.2) |
| `cache_redis` | function | connect, `FLUSHDB`, recreate the vector index, yield a client | given |

Every test gets **empty** tables and an **empty** Redis, so no test depends on what another test left behind. That's **isolation per test**. `pytest --setup-show` makes the pattern visible:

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
```

`S` is session, `F` is function: one container, a fresh database state for each test. `event_loop_policy` is the other `S`: a session fixture of **pytest-asyncio**, the plugin that runs `async def` tests. It wraps every run and every test lists it, so you can ignore it.

### Seeding: small, known data

A test that needs data **seeds** it, meaning it inserts exactly what it needs first. Lab 5.2 seeds the five `sample_chunks()` with `TopicEmbedder` vectors, which point along one axis per topic word. Then "fan stopped" must find the RX-200 PA fan chunk first, every time. Small, known seed data makes the expected result obvious. The full 477-chunk index is for the AI behavior tests (Lab 5.3), which load it once per session into their own database.

### The `_test` rule

The per-test fixtures **empty** tables. So they refuse to touch any database whose name doesn't end in `_test`. The Lab 5.2 database is `fielddx_lab5_test`. Class 2's is `knowledge_test`, and Class 3's is `knowledge_rag_test`. Your class database, `knowledge`, is never touched.

### Why a full run starts two of each

Classes 2–4 already have given session fixtures, `pgvector_url` and `redis_url`, and their tests use them. Your new `pgvector_container` and `redis_container` are **separate** on purpose: while yours are still TODOs, the earlier tests keep passing. So `make check` starts five containers. This is what `docker ps` showed during one run:

```text
redis:8.2                  Up Less than a second
pgvector/pgvector:pg17     Up 2 seconds
redis:8.2                  Up 3 seconds
pgvector/pgvector:pg17     Up 7 seconds
testcontainers/ryuk:0.8.1  Up 7 seconds
```

When the run ends, all five are gone. In a real project you'd keep one session fixture per service and point every test at it.

### Speed

| What | Time on a laptop |
| --- | --- |
| first ever run | pulls the images (`pgvector/pgvector:pg17` is about 485 MB, `redis:8.2` about 160 MB) |
| start Redis (image already local) | well under a second |
| start pgvector and wait for it | a few seconds |
| all four Lab 5.2 container tests | about 4 s, including the starts |
| the whole `make check` (five containers) | about 10 s |

Keep the scope wide, keep the seed data small, and clean with `TRUNCATE`/`FLUSHDB` rather than a new container per test.

### Without Docker, and inside the Dev Container

- **No Docker:** the session fixtures call `skip_without_docker(...)`, so container tests **skip** with `Docker is not running, so the database tests are skipped. Start Docker and run again.`, and the lab table says `[4 skipped: start Docker]`. `make test-all` and the CI integration job set `FIELDASSIST_REQUIRE_DOCKER=1`, and then the same tests **fail** instead. A full run must never go green by quietly skipping its most important tests.
- **Dev Container:** it uses your laptop's Docker ("Docker outside of Docker"). The containers run on the laptop, so the Dev Container sets `TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal`. `get_container_host_ip()` then returns an address the Dev Container can reach. The same test code runs on a laptop, in the Dev Container and on a CI runner.

> **Coming from C#:** This is Testcontainers for .NET, in Python. `new PostgreSqlBuilder().WithImage("pgvector/pgvector:pg17").Build()` plus `IAsyncLifetime.InitializeAsync/DisposeAsync` becomes a `with PostgresContainer(...)` block in a fixture. A session fixture is the container held by an `ICollectionFixture<T>`, and `TRUNCATE` per test is what Respawn does for you in .NET.
> **Where it breaks:** In .NET you usually pick the scope by attaching the fixture to a class or a collection. In pytest the **fixture** declares its scope, and any test that names it shares it. And Python's `with` block replaces `await using`, so the container's lifetime is the code inside the block. That's why the fixture must `yield` **inside** it.

## See it

With Docker running, save as `scratch.py` in `start/` and run `uv run python scratch.py`:

```python
import time

from testcontainers.community.redis import RedisContainer

started = time.perf_counter()
with RedisContainer("redis:8.2") as container:
    client = container.get_client()
    print(f"started in {time.perf_counter() - started:.1f} s on port", container.get_exposed_port(6379))
    client.set("fielddx:demo", "hello", ex=1)  # a 1-second TTL
    print(client.get("fielddx:demo"), client.ttl("fielddx:demo"))
    time.sleep(1.5)
    print(client.get("fielddx:demo"))
print("stopped and removed")
```

```text
started in 0.4 s on port 53730
b'hello' 1
None
stopped and removed
```

Your port differs: Docker picks a free one. A real Redis really expired the key. A mock would only have returned what you told it to. Lab 5.2's TTL test does the same with the semantic cache.

## Try it

1. Run the script again and, while it sleeps, run `docker ps` in a second terminal. You see `redis:8.2` and `testcontainers/ryuk`. Run `docker ps` again afterwards: both are gone.
2. Change `ex=1` to `ex=5` and run it. What does the last line print now? (`b'hello'`: the key outlived the 1.5 s sleep.)
3. Stop Docker Desktop and run `make lab N=2`. Which tests skip, and what does the progress table say? Then start Docker again.

## Watch out

- **`yield` outside the `with` block.** The container is already removed when the tests run, and setup fails with `docker.errors.NotFound: ... No such container`. Yield inside the block.
- **Hard-coding `localhost:5432`.** That's your class database from `make db-up`, not the test container. Use `get_connection_url()`.
- **A new container per test.** It's correct but slow: function scope on the container multiplies the start time by the number of tests. Use session scope plus per-test cleanup.
- **A test that relies on another test's rows.** It passes alone and fails in a different order, or the other way round. Seed what you need in the test itself.

## Recap

- Testcontainers starts real services from test code and removes them; Ryuk cleans up even after a crash.
- Session-scoped containers (yours) + function-scoped cleanup (given) = fast **and** isolated.
- Seed small, known data in each test; only ever empty databases named `*_test`.
- A full run starts two Postgres and two Redis, because the earlier classes' fixtures are kept separate from yours.
- No Docker: skip in `make check`, fail in `make test-all` and CI.

**Next:** [Lab 5.2: Contract tests and container tests](../labs/lab-5-2-contracts-containers/README.md)
