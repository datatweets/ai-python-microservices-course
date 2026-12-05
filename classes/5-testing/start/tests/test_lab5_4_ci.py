"""Lab 5.4: checks your CI workflow, .github/workflows/ci.yml (given; you write the YAML).

A pipeline file is code too: a typo in `needs:` or a wrong marker expression only shows
up after a push, ten minutes later. These tests read the YAML and check the jobs, their
order and their commands in a second, on your laptop.

They don't run the pipeline. `make ci-local` does that: it runs each job's commands in
order, like a runner would.
"""

from __future__ import annotations

import re
import shlex
from pathlib import Path
from typing import Any

import pytest
import yaml

pytestmark = pytest.mark.lab5_4

PROJECT = Path(__file__).resolve().parent.parent
WORKFLOW = PROJECT / ".github" / "workflows" / "ci.yml"
JOB_ORDER = ["lint", "unit", "integration", "eval-gate"]


# ---- Given helpers ----


def load_workflow() -> dict[str, Any]:
    """The workflow as a dict. PyYAML reads the key `on:` as True (YAML 1.1), so fix it."""
    document = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    if True in document:
        document["on"] = document.pop(True)
    return document


def ci_jobs() -> dict[str, Any]:
    """The `jobs:` section. While it is still empty, Lab 5.4 is not done yet."""
    jobs = load_workflow().get("jobs")
    if not jobs:
        raise NotImplementedError(
            "TODO(lab5.4): Write the four jobs: lint, unit, integration and eval-gate, "
            "in that order (.github/workflows/ci.yml)"
        )
    return jobs


def needs_of(job: dict[str, Any]) -> list[str]:
    """`needs:` can be one name or a list of names."""
    needs = job.get("needs", [])
    return [needs] if isinstance(needs, str) else list(needs)


def run_commands(job: dict[str, Any]) -> list[str]:
    """Every `run:` command of a job, in order (multi-line scripts split into lines)."""
    lines = []
    for step in job.get("steps", []):
        lines += [line.strip() for line in str(step.get("run", "")).splitlines() if line.strip()]
    return lines


def marker_expression(command: str) -> str | None:
    """The `-m "..."` of a pytest command, or None."""
    words = shlex.split(command)
    if "pytest" not in words or "-m" not in words:
        return None
    return words[words.index("-m") + 1]


def pytest_markers(job: dict[str, Any]) -> list[str]:
    """The marker expressions of every pytest command in a job."""
    found = [marker_expression(command) for command in run_commands(job)]
    return [expression for expression in found if expression is not None]


def uses_of(job: dict[str, Any]) -> list[str]:
    """The actions a job uses, e.g. ["actions/checkout@v4", ...]."""
    return [step["uses"] for step in job.get("steps", []) if "uses" in step]


# ---- The checks ----


def test_the_workflow_runs_on_pull_requests_and_has_the_four_jobs() -> None:
    workflow = load_workflow()
    assert "pull_request" in (workflow.get("on") or {}), "Run CI on every pull request"
    jobs = ci_jobs()
    missing = [name for name in JOB_ORDER if name not in jobs]
    assert not missing, f"Missing jobs: {missing}. Use exactly these names: {JOB_ORDER}"


def test_the_jobs_run_in_order() -> None:
    jobs = ci_jobs()
    assert needs_of(jobs["lint"]) == [], "lint goes first: it needs nothing"
    for before, after in zip(JOB_ORDER, JOB_ORDER[1:], strict=False):
        assert before in needs_of(jobs[after]), (
            f"{after} must wait for {before}: add `needs: {before}` (Azure DevOps: dependsOn)"
        )


@pytest.mark.parametrize("name", JOB_ORDER)
def test_every_job_checks_out_installs_and_runs_on_ubuntu(name: str) -> None:
    job = ci_jobs()[name]
    assert job.get("runs-on") == "ubuntu-latest", (
        f"{name}: use runs-on: ubuntu-latest (Linux runners have Docker for Testcontainers)"
    )
    actions = uses_of(job)
    assert any(action.startswith("actions/checkout@") for action in actions), (
        f"{name}: the runner starts empty; check the code out first (actions/checkout@v4)"
    )
    assert any(action.startswith("astral-sh/setup-uv@") for action in actions), (
        f"{name}: install uv with astral-sh/setup-uv@v6"
    )
    assert "uv sync --locked" in run_commands(job), (
        f"{name}: run `uv sync --locked`, so an out-of-date uv.lock fails the build"
    )


def test_lint_runs_ruff_through_make() -> None:
    assert "make lint" in run_commands(ci_jobs()["lint"])


def test_unit_skips_everything_that_needs_docker() -> None:
    markers = pytest_markers(ci_jobs()["unit"])
    assert markers, 'unit: run `uv run pytest -m "not db and not redis and not eval"`'
    words = set(re.findall(r"not \w+", markers[0]))
    assert {"not db", "not redis", "not eval"} <= words, (
        f"unit got -m {markers[0]!r}: it must leave out db, redis and eval tests"
    )


def test_integration_runs_the_container_tests_and_never_skips_them() -> None:
    job = ci_jobs()["integration"]
    markers = pytest_markers(job)
    assert markers and set(re.findall(r"\w+", markers[0])) >= {"db", "or", "redis"}, (
        f'integration: run `uv run pytest -m "db or redis"` (got {markers})'
    )
    assert "not" not in markers[0].split(), "integration selects the container tests"
    assert str(job.get("env", {}).get("FIELDASSIST_REQUIRE_DOCKER")) == "1", (
        'integration: set env FIELDASSIST_REQUIRE_DOCKER: "1", so a missing Docker fails'
    )


def test_the_eval_gate_indexes_a_real_pgvector_then_runs_the_eval() -> None:
    job = ci_jobs()["eval-gate"]
    services = job.get("services", {})
    images = [service.get("image", "") for service in services.values()]
    assert "pgvector/pgvector:pg17" in images, "eval-gate: add a pgvector/pgvector:pg17 service"
    commands = run_commands(job)
    assert "make index" in commands and "make eval" in commands, (
        "eval-gate: run `make index`, then `make eval`"
    )
    assert commands.index("make index") < commands.index("make eval"), "Index before the eval"
    url = str(job.get("env", {}).get("FIELDASSIST_DATABASE_URL", ""))
    assert "@localhost:5432/knowledge" in url, (
        "eval-gate: set env FIELDASSIST_DATABASE_URL: "
        "postgresql://course:course@localhost:5432/knowledge (the service's port; "
        "make ci-local rewrites it to its own container)"
    )


def test_ci_never_calls_gemini_and_every_make_target_exists() -> None:
    workflow = load_workflow()
    text = WORKFLOW.read_text(encoding="utf-8")
    assert workflow.get("env", {}).get("FIELDASSIST_LLM_PROVIDER") == "recorded"
    assert "gemini" not in re.findall(r"FIELDASSIST_LLM_PROVIDER:\s*(\w+)", text)
    assert "GOOGLE_API_KEY" not in text, "CI replays recordings: it needs no Gemini key"
    makefile = (PROJECT / "Makefile").read_text(encoding="utf-8")
    targets = set(re.findall(r"^([a-z][a-z0-9-]*):", makefile, flags=re.MULTILINE))
    used = {
        command.split()[1]
        for job in ci_jobs().values()
        for command in run_commands(job)
        if command.startswith("make ")
    }
    assert used <= targets, f"The Makefile has no target(s): {sorted(used - targets)}"
