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


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}




def get_store() -> dict[str, Site]:
    """Hand an endpoint the store. A test can swap in its own with app.dependency_overrides."""
    return SITES




@app.get("/sites/{site_id}")
def get_site(site_id: str, store: Annotated[dict[str, Site], Depends(get_store)]) -> Site:
    if site_id not in store:
        raise HTTPException(status_code=404, detail=f"Site {site_id} not found")
    return store[site_id]




@app.get("/sites")
def list_sites(
    store: Annotated[dict[str, Site], Depends(get_store)],
    region: str | None = None,
    limit: int = 10,
) -> list[Site]:
    sites = [site for site in store.values() if region is None or site.region == region]
    return sites[:limit]




@app.post("/sites", status_code=201)
def create_site(site: Site, store: Annotated[dict[str, Site], Depends(get_store)]) -> Site:
    if site.site_id in store:
        raise HTTPException(status_code=409, detail=f"Site {site.site_id} already exists")
    store[site.site_id] = site
    return site


