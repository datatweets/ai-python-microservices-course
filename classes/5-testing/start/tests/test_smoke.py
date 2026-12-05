"""Smoke tests: your setup works. These pass before you start any lab (no lab marker)."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

from app.config import Settings


def test_app_imports() -> None:
    from app.main import app

    assert app.title == "Field Diagnosis Assistant"


def test_health_live_answers(client: TestClient) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_docs_page_answers(client: TestClient) -> None:
    response = client.get("/docs")
    assert response.status_code == 200, "Swagger UI should be at /docs"


def test_settings_load_with_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    # Ignore FIELDASSIST_* variables from your shell or the Dev Container for this check.
    for name in [key for key in os.environ if key.startswith("FIELDASSIST_")]:
        monkeypatch.delenv(name)
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.acl_mode == "fake"
    assert settings.acl_base_url == "http://localhost:8080"
    assert settings.max_image_bytes == 5_000_000
    assert settings.llm_provider == "recorded", "Class 3: real answers replayed, no API calls"
