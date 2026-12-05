"""Lab 5.2: your own Testcontainers fixtures, a real pgvector and a real Redis.

Why: mocks of Postgres and Redis only test what you believe they do. These fixtures start
the real images in Docker, so the retrieval SQL and the cache commands run for real.

- scope="session" starts each container ONCE per test run and shares it (like an xUnit
  collection fixture, ICollectionFixture<T>). Starting one takes a few seconds.
- The per-test fixtures below (`knowledge_db`, `cache_redis`) give every test a clean
  state: empty tables, an empty Redis. That is the "isolation per test" half.
- Testcontainers also starts a small helper container, Ryuk. If pytest crashes, Ryuk still
  removes your containers, so nothing is left running.
- In the Dev Container, Docker is the host's Docker (docker-outside-of-docker). The
  container's port is published on the host, and Testcontainers works out the address
  (`get_container_host_ip()`), so the same code runs on a laptop, in the Dev Container and
  on a CI runner.

conftest.py imports the two session fixtures, so any test can ask for them by name.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import psycopg
import pytest

from app.db.connection import connect, init_schema
from tests.docker_support import PGVECTOR_IMAGE, REDIS_IMAGE, skip_without_docker  # noqa: F401

# The tests empty this database, so its name ends in _test (never a real one).
LAB5_DB_NAME = "fielddx_lab5_test"


@pytest.fixture(scope="session")
def pgvector_container() -> Iterator[Any]:
    """One pgvector/pgvector:pg17 container for the whole run. Yields the started container."""
    skip_without_docker("database")
    from testcontainers.community.postgres import PostgresContainer  # noqa: F401 (a TODO)

    # TODO(lab5.2): Start a pgvector container and yield it.
    # 1. Use PostgresContainer(PGVECTOR_IMAGE, username="course", password="course",
    #    dbname=LAB5_DB_NAME, driver=None) as a context manager (`with ... as postgres:`).
    #    driver=None gives a plain postgresql:// URL, which psycopg 3 understands.
    # 2. yield postgres inside the with block: the container stops when the session ends.
    raise NotImplementedError("TODO(lab5.2): Start a pgvector container and yield it.")


@pytest.fixture(scope="session")
def redis_container() -> Iterator[Any]:
    """One redis:8.2 container (with the vector Query Engine) for the whole run."""
    skip_without_docker("Redis")
    from testcontainers.community.redis import RedisContainer  # noqa: F401 (a TODO)

    # TODO(lab5.2): Start a Redis 8 container and yield it.
    # Use RedisContainer(REDIS_IMAGE) as a context manager and yield it inside the with block.
    raise NotImplementedError("TODO(lab5.2): Start a Redis 8 container and yield it.")


# ---- Given: per-test isolation on top of your session containers ----


def database_url(container: Any) -> str:
    """The postgresql:// URL of a started PostgresContainer."""
    return container.get_connection_url()


def redis_url_of(container: Any) -> str:
    """The redis:// URL of a started RedisContainer (host and port as Docker published them)."""
    host, port = container.get_container_host_ip(), container.get_exposed_port(6379)
    return f"redis://{host}:{port}/0"


@pytest.fixture
def knowledge_db(pgvector_container: Any) -> Iterator[psycopg.Connection]:
    """A connection to an EMPTY knowledge index in your container (fresh for every test)."""
    url = database_url(pgvector_container)
    assert url.split("?")[0].endswith("_test"), "Only ever empty a database named *_test"
    conn = connect(url)
    init_schema(conn)
    conn.execute("TRUNCATE knowledge_chunks, index_runs")
    conn.commit()
    yield conn
    conn.close()


@pytest.fixture
def cache_redis(redis_container: Any) -> Iterator[Any]:
    """A Redis client on an EMPTY cache in your container (FLUSHDB, then a fresh index)."""
    import redis

    from app.services.cache import ensure_index

    client = redis.Redis.from_url(redis_url_of(redis_container))
    client.flushdb()
    ensure_index(client)
    yield client
    client.close()
