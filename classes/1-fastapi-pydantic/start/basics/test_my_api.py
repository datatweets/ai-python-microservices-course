"""Step 1.0.7: your first test. Run it with:  uv run pytest basics/test_my_api.py

TestClient sends requests straight to the app: no server, no port, no browser.
"""

from fastapi.testclient import TestClient

from basics.api import app

client = TestClient(app)


def test_health() -> None:
    # TODO(lab1.0): Step 1.0.7: call GET /health; check the status code and the JSON.
    raise NotImplementedError(
        "TODO(lab1.0): Step 1.0.7: call GET /health; check the status code and the JSON."
    )
