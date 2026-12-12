"""Shared test setup, plus a friendly reporter for unfinished lab TODOs.

When a test fails because starter code still says
`raise NotImplementedError("TODO(lab1.3): ...")`, you'll see one clear line
instead of a long traceback. At the end, a table shows your progress per lab.
"""

from __future__ import annotations

import re
from collections import OrderedDict
from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app
from app.services.acl_client import get_acl_client
from tests.fakes import FakeAclClient

TODO_RE = re.compile(r"TODO\(lab(\d+)\.(\d+)\):\s*([^\"\n]*)")
LAB_MARK_RE = re.compile(r"^lab(\d+)_(\d+)$")
# Labs that are optional practice: shown in the table, but never counted as "to go".
OPTIONAL_LABS = {"Lab 1.1", "Lab 1.5 bonus"}

# nodeid -> (lab label, outcome)
_results: OrderedDict[str, tuple[str, str]] = OrderedDict()
_todos: dict[str, str] = {}
_docker_skips: set[str] = set()  # labs with a test skipped because Docker isn't running


def _lab_label(item: pytest.Item) -> str | None:
    for mark in item.iter_markers():
        m = LAB_MARK_RE.match(mark.name)
        if m:
            bonus = " bonus" if item.get_closest_marker("bonus") else ""
            return f"Lab {m[1]}.{m[2]}{bonus}"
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
        _results[item.nodeid] = (label, rep.outcome)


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
        counts = per_lab.setdefault(label, {"passed": 0, "failed": 0, "skipped": 0})
        counts[outcome] = counts.get(outcome, 0) + 1

    tr = terminalreporter
    tr.write_sep("=", "Lab progress")
    for label, c in per_lab.items():
        total = c["passed"] + c["failed"]  # only tests that ran; skipped ones don't count
        hint = ": start Docker" if label in _docker_skips else ""
        skipped = f"   [{c['skipped']} skipped{hint}]" if c["skipped"] else ""
        if total == 0:  # nothing ran, so there is nothing to tick
            tr.write_line(f"  – {label:<9} 0/0 run{skipped}")
            continue
        optional = label in OPTIONAL_LABS
        mark = "✔" if c["failed"] == 0 else ("·" if optional else "✘")
        extra = f"   ({c['failed']} to go)" if c["failed"] and not optional else ""
        extra += "   (optional practice)" if optional else ""
        tr.write_line(f"  {mark} {label:<9} {c['passed']}/{total} passing{extra}{skipped}")
    todos = sorted(set(_todos.values()), key=_todo_order)
    needed = {t for node, t in _todos.items() if _results[node][0] not in OPTIONAL_LABS}
    required = [todo for todo in todos if todo in needed]
    if required:
        tr.write_line("")
        tr.write_line("  Not done yet (that's expected while you work through the labs):")
        for todo in required:
            tr.write_line(f"    • {todo}")
    elif todos:
        tr.write_line("")
        tr.write_line("  Optional practice still open:")
        for todo in todos:
            tr.write_line(f"    • {todo}")


def _todo_order(todo: str) -> tuple[int, ...]:
    """Sort TODOs by lab, then by step number, so 1.0.2 comes before 1.0.11."""
    numbers = re.findall(r"\d+", todo)  # "TODO(lab1.0): Step 1.0.11: ..." -> 1, 0, 1, 0, 11
    return tuple(int(n) for n in numbers[:5])


# ---- Shared fixtures ----


@pytest.fixture
def settings() -> Settings:
    """Test settings: fake ACL, default limits, and no .env file (your local .env stays out)."""
    return Settings(_env_file=None, environment="test", acl_mode="fake")  # type: ignore[call-arg]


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
