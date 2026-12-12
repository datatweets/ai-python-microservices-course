"""Lab 1.0, Part 2: FastAPI one idea at a time, on a small site directory.

Run it:   uv run fastapi dev basics/api.py --port 8002
Then open http://localhost:8002/docs
"""

from typing import Annotated  # noqa: F401 (used in a TODO)

from fastapi import Depends, FastAPI, HTTPException  # noqa: F401 (used in a TODO)

from basics.models import Site

app = FastAPI(title="Site directory")

# Our "database" for now: a dict in memory, keyed by site id. It resets when the app restarts.
# Each row is checked by Site, just like JSON from a request (model_validate, Step 1.0.5).
SITES: dict[str, Site] = {
    "SITE-0042": Site.model_validate(
        {"site_id": "SITE-0042", "name": "Hilltop North", "region": "north", "mast_height_m": 35}
    ),
    "SITE-0107": Site.model_validate(
        {
            "site_id": "SITE-0107",
            "name": "Harbour View",
            "region": "south",
            "mast_height_m": 28,
            "online": False,
            "notes": "Fan alarm since the storm.",
        }
    ),
    "SITE-0213": Site.model_validate(
        {"site_id": "SITE-0213", "name": "Ridge Road", "region": "north", "mast_height_m": 42}
    ),
    "SITE-0318": Site.model_validate(
        {"site_id": "SITE-0318", "name": "Old Mill", "region": "east", "mast_height_m": 20}
    ),
}


# TODO(lab1.0): Step 1.0.6: GET /health answers {"status": "ok"}.
# Step 1.0.6: GET /health goes here.


# TODO(lab1.0): Step 1.0.11: return the store, so endpoints can ask for it with Depends.
def get_store() -> dict[str, Site]:
    """Hand an endpoint the store. A test can swap in its own with app.dependency_overrides."""
    raise NotImplementedError("TODO(lab1.0): Step 1.0.11: return the store.")


# TODO(lab1.0): Step 1.0.8: GET /sites/{site_id} returns one site, or a 404.
# Step 1.0.8: GET /sites/{site_id} goes here.


# TODO(lab1.0): Step 1.0.9: GET /sites lists the sites, with ?region= and ?limit=.
# Step 1.0.9: GET /sites goes here.


# TODO(lab1.0): Step 1.0.10: POST /sites adds a site: 201, or 409 if the id is taken.
# Step 1.0.10: POST /sites goes here.
