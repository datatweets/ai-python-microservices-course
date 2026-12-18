"""Step 1.0.7: your first test. Run it with:  uv run pytest basics/test_my_api.py

TestClient sends requests straight to the app: no server, no port, no browser.
"""

from fastapi.testclient import TestClient

from basics.api import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
