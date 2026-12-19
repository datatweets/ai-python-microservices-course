"""Shared test setup, plus a friendly reporter for unfinished lab TODOs.

When a test fails because starter code still says
`raise NotImplementedError("TODO(lab1.3): ...")`, you'll see one clear line
instead of a long traceback. At the end, a table shows your progress per lab.
"""

from __future__ import annotations

import os
import re
from collections import OrderedDict
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import psycopg
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.db.connection import connect, init_schema
from app.main import create_app
from app.services.acl_client import get_acl_client
from tests.docker_support import docker_is_reachable, skip_without_docker  # noqa: F401
from tests.fakes import FakeAclClient

PGVECTOR_IMAGE = "pgvector/pgvector:pg17"

TODO_RE = re.compile(r"TODO\(lab(\d+)\.(\d+)\):\s*([^\"\n]*)")
LAB_MARK_RE = re.compile(r"^lab(\d+)_(\d+)$")

# nodeid -> (lab label, outcome)
_results: OrderedDict[str, tuple[str, str]] = OrderedDict()
_todos: dict[str, str] = {}
_docker_skips: set[str] = set()  # labs with a test skipped because Docker isn't running
_partial_labs: set[str] = set()  # labs with some tests left out by -k or -m


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Live tests cost money, so they run only when a command asks for them.

    `-m live` (make live-tests) or the test's own lab (make lab N=2) selects them. Any other
    command, make check included, leaves them out, even with the key in .env.
    """
    asked = config.getoption("markexpr") or ""
    wants_live = re.search(r"\blive\b", asked) and not re.search(r"\bnot live\b", asked)
    keep, dropped = [], []
    for item in items:
        labs = [mark.name for mark in item.iter_markers() if LAB_MARK_RE.match(mark.name)]
        named = any(re.search(rf"\b{lab}\b", asked) for lab in labs)
        if item.get_closest_marker("live") is None or wants_live or named:
            keep.append(item)
        else:
            dropped.append(item)
    if dropped:
        config.hook.pytest_deselected(items=dropped)
        items[:] = keep


def pytest_deselected(items: list[pytest.Item]) -> None:
    """Remember which labs lost tests to -k/-m, so their line doesn't look complete."""
    _partial_labs.update(label for item in items if (label := _lab_label(item)))


def _lab_label(item: pytest.Item) -> str | None:
    for mark in item.iter_markers():
        m = LAB_MARK_RE.match(mark.name)
        if m:
            return f"Lab {m[1]}.{m[2]}"
    return None


def _find_todo(excinfo: pytest.ExceptionInfo[BaseException]) -> str | None:
    """Look for a TODO(...) message in the exception or anything it was raised from."""
    exc: BaseException | None = excinfo.value
    seen = 0
    while exc is not None and seen < 10:
        m = TODO_RE.search(str(exc))
        if m:
            return f"TODO(lab{m[1]}.{m[2]}): {m[3].strip()}"
        exc = exc.__cause__ or exc.__context__
        seen += 1
    return None


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[None]):
    outcome = yield
    rep = outcome.get_result()
    label = _lab_label(item)

    if rep.failed and call.excinfo is not None:
        todo = _find_todo(call.excinfo)
        if todo:
            rep.longrepr = f"NOT DONE YET → {todo}\n  (search the code for '{todo.split(':')[0]}')"
            _todos[item.nodeid] = todo

    if label is None:
        return
    if rep.skipped and "Docker" in str(rep.longrepr):
        _docker_skips.add(label)
    if rep.when == "setup" and not rep.passed:
        _results[item.nodeid] = (label, "skipped" if rep.skipped else "failed")
    elif rep.when == "call":
        # xfail = a known, documented bug (pytest.mark.xfail): not a skip, not a failure.
        _results[item.nodeid] = (label, "xfailed" if hasattr(rep, "wasxfail") else rep.outcome)


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> Iterator[None]:
    """Print the lab table after pytest's own summary, so it's the last thing on screen."""
    result = yield
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    if reporter is not None:
        _print_lab_progress(reporter)
    return result


def _print_lab_progress(terminalreporter: pytest.TerminalReporter) -> None:
    """The per-lab table plus the list of TODOs that are not done yet."""
    if not _results:
        return
    per_lab: OrderedDict[str, dict[str, int]] = OrderedDict()
    for label, outcome in sorted(_results.values()):
        counts = per_lab.setdefault(label, {"passed": 0, "failed": 0, "skipped": 0, "xfailed": 0})
        counts[outcome] = counts.get(outcome, 0) + 1

    tr = terminalreporter
    tr.write_sep("=", "Lab progress")
    for label, c in per_lab.items():
        total = c["passed"] + c["failed"]  # only tests that ran; skipped ones don't count
        hint = ": start Docker" if label in _docker_skips else ""
        skipped = f"   [{c['skipped']} skipped{hint}]" if c["skipped"] else ""
        if c["xfailed"]:
            skipped += f"   [{c['xfailed']} known bug (xfail)]"
        if total == 0:  # nothing ran, so there is nothing to tick
            tr.write_line(f"  – {label:<9} 0/0 run{skipped}")
            continue
        mark = "✔" if c["failed"] == 0 else "✘"
        extra = f"   ({c['failed']} to go)" if c["failed"] else ""
        partial = "   (selected tests only)" if label in _partial_labs else ""
        tr.write_line(f"  {mark} {label:<9} {c['passed']}/{total} passing{extra}{skipped}{partial}")
    if _todos:
        tr.write_line("")
        tr.write_line("  Not done yet (that's expected while you work through the labs):")
        for todo in sorted(set(_todos.values())):
            tr.write_line(f"    • {todo}")


# ---- Day 5: command-line options ----


def pytest_addoption(parser: pytest.Parser) -> None:
    """`--update-snapshot` rewrites contracts/openapi.snapshot.json (make snapshot)."""
    parser.addoption(
        "--update-snapshot",
        action="store_true",
        default=False,
        help="Write the current OpenAPI document to contracts/openapi.snapshot.json",
    )


@pytest.fixture
def update_snapshot(request: pytest.FixtureRequest) -> bool:
    """True with `pytest --update-snapshot` or UPDATE_SNAPSHOT=1 (`make snapshot` sets it)."""
    flag = bool(request.config.getoption("--update-snapshot"))
    return flag or os.environ.get("UPDATE_SNAPSHOT", "") not in ("", "0", "false")


# ---- Shared fixtures ----


@pytest.fixture
def settings() -> Settings:
    """Test settings: fake ACL, default limits, no .env file (your local .env stays out).

    The Redis cache is off here, so tests that don't need Redis never try to reach it.
    The Lab 4.3 tests turn it on with their own Redis container.
    """
    return Settings(  # type: ignore[call-arg]
        _env_file=None, environment="test", acl_mode="fake", cache_enabled=False
    )


@pytest.fixture
def fake_acl() -> FakeAclClient:
    """A fresh fake ACL per test. Check `fake_acl.calls` to see what the app sent."""
    return FakeAclClient()


@pytest.fixture
def app(settings: Settings, fake_acl: FakeAclClient) -> FastAPI:
    """A new app with test settings and the fake ACL injected (like WebApplicationFactory)."""
    application = create_app(settings)
    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_acl_client] = lambda: fake_acl
    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    """An HTTP client that calls the app in memory: no server, no network."""
    with TestClient(app) as test_client:
        yield test_client


# A factory fixture returns a function, so each test can build the client it needs.
ApiClientFactory = Callable[..., TestClient]


@pytest.fixture
def api_client(settings: Settings) -> Iterator[ApiClientFactory]:
    """`api_client(acl=..., **setting_changes)` gives a TestClient on a fresh app.

    Like a WebApplicationFactory you can configure per test:
        client = api_client(acl=FakeAclClient(), max_image_bytes=1_000)
    """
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


# ---- Day 2: a real pgvector database in a throwaway container (Testcontainers) ----


@pytest.fixture(scope="session")
def pgvector_url() -> Iterator[str]:
    """Start one pgvector container for the whole test run; stop it at the end.

    scope="session" is like an xUnit collection fixture: started once, shared by all tests.
    Set FIELDASSIST_TEST_DATABASE_URL to use a database you already run instead, e.g.
    postgresql://course:course@pgvector:5432/knowledge_test (create it once with
    `CREATE DATABASE knowledge_test;`). Its name must end in _test: the tests empty it.
    """
    existing = os.environ.get("FIELDASSIST_TEST_DATABASE_URL")
    if existing:
        if not existing.split("?")[0].rstrip("/").endswith("_test"):
            pytest.fail(
                f"FIELDASSIST_TEST_DATABASE_URL={existing} does not end in _test. The database "
                "tests empty their tables, so they only run on a test database such as "
                "knowledge_test. Point the variable at one, or unset it to use Docker.",
                pytrace=False,
            )
        yield existing
        return
    skip_without_docker("database")
    from testcontainers.community.postgres import PostgresContainer

    with PostgresContainer(
        PGVECTOR_IMAGE, username="course", password="course", dbname="knowledge_test", driver=None
    ) as postgres:
        yield postgres.get_connection_url()


@pytest.fixture
def db_conn(pgvector_url: str) -> Iterator[psycopg.Connection]:
    """A connection to an empty knowledge index: every test starts from zero rows."""
    conn = connect(pgvector_url)
    init_schema(conn)
    conn.execute("TRUNCATE knowledge_chunks, index_runs")
    conn.commit()
    yield conn
    conn.close()


# ---- Day 3: the shipped index in its own database, loaded once per test run ----

RAG_DB_NAME = "knowledge_rag_test"  # ends in _test: these tests may rebuild it


@pytest.fixture(scope="session")
def course_data_dir() -> Path:
    """The course data/ folder (manuals, golden set, embeddings, recordings)."""
    from app.paths import DataDirNotFoundError, find_data_dir

    try:
        return find_data_dir(Settings(_env_file=None))  # type: ignore[call-arg]
    except DataDirNotFoundError:
        pytest.skip("The course data/ folder was not found. Set FIELDASSIST_DATA_DIR.")


@pytest.fixture(scope="session")
def rag_db_url(pgvector_url: str, course_data_dir: Path) -> str:
    """A separate database with all 471 shipped chunks and vectors (like `make index`).

    It lives next to the Day 2 test database, so their TRUNCATEs never touch it.
    """
    from app.services.retrieval import upsert_chunks
    from tests.fakes import shipped_index_rows

    admin = psycopg.connect(pgvector_url, autocommit=True)
    exists = admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", [RAG_DB_NAME])
    if exists.fetchone() is None:
        admin.execute(f"CREATE DATABASE {RAG_DB_NAME}")
    admin.close()
    url = pgvector_url.rsplit("/", 1)[0] + f"/{RAG_DB_NAME}"
    conn = connect(url)
    init_schema(conn)
    conn.execute("TRUNCATE knowledge_chunks, index_runs")
    upsert_chunks(conn, shipped_index_rows(course_data_dir))
    conn.close()
    return url


@pytest.fixture
def rag_conn(rag_db_url: str) -> Iterator[psycopg.Connection]:
    """A connection to the shipped index (read it; please don't change it)."""
    conn = connect(rag_db_url)
    yield conn
    conn.close()


# ---- Day 4: a real Redis 8 (with the Query Engine) in a throwaway container ----

REDIS_IMAGE = "redis:8.2"


@pytest.fixture(scope="session")
def redis_url() -> Iterator[str]:
    """Start one Redis 8 container for the whole test run (skipped without Docker)."""
    skip_without_docker("Redis")
    from testcontainers.community.redis import RedisContainer

    with RedisContainer(REDIS_IMAGE) as container:
        host, port = container.get_container_host_ip(), container.get_exposed_port(6379)
        yield f"redis://{host}:{port}/0"


@pytest.fixture
def redis_client(redis_url: str) -> Iterator[Any]:
    """A client on an empty cache: every test starts with no keys and a fresh index."""
    import redis

    from app.services.cache import ensure_index

    client = redis.Redis.from_url(redis_url)
    client.flushdb()
    ensure_index(client)
    yield client
    client.close()


# ---- Day 5: the container fixtures (in tests/containers.py) ----
# Importing them here makes them visible to every test file, like fixtures written here.
# They are separate from the given pgvector_url and redis_url above, so the Day 2-4
# tests keep working without them.
from tests.containers import (  # noqa: E402, F401
    cache_redis,
    knowledge_db,
    pgvector_container,
    redis_container,
)
