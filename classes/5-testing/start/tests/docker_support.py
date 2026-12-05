"""Is Docker running? Shared by tests/conftest.py and tests/containers.py."""

from __future__ import annotations

import os

import pytest

PGVECTOR_IMAGE = "pgvector/pgvector:pg17"
REDIS_IMAGE = "redis:8.2"


def docker_is_reachable() -> bool:
    """True if the Docker daemon answers (Docker Desktop running, or inside the Dev Container)."""
    try:
        import docker

        docker.from_env(timeout=3).ping()
        return True
    except Exception:  # no daemon, no socket, no permission: all mean "no Docker"
        return False


def skip_without_docker(what: str) -> None:
    """Skip the test when Docker is not running; fail instead under `make test-all`.

    `make test-all` sets FIELDASSIST_REQUIRE_DOCKER=1: a full run must not go green by
    quietly skipping every container test.
    """
    if docker_is_reachable():
        return
    if os.environ.get("FIELDASSIST_REQUIRE_DOCKER") == "1":
        pytest.fail(
            f"Docker is not running, and `make test-all` needs it for the {what} tests. "
            "Start Docker Desktop (or use the Dev Container) and run again.",
            pytrace=False,
        )
    pytest.skip(
        f"Docker is not running, so the {what} tests are skipped. Start Docker and run again."
    )
