"""Lab 1.0, Part 1: Pydantic on its own.

No web server yet. A Pydantic model is a class that checks its own data. Give it the
wrong thing and it tells you exactly which field is wrong, and why.
"""

from typing import Literal  # noqa: F401 (used in a TODO)

from pydantic import BaseModel, Field, field_validator  # noqa: F401 (used in a TODO)


class Site(BaseModel):
    """One radio site: a mast, a cabinet, and a repeater inside it."""

    site_id: str = Field(pattern=r"^SITE-\d{4}$")
    name: str
    region: Literal["north", "south", "east", "west"]
    mast_height_m: int = Field(gt=0, le=150)
    online: bool = True
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def _tidy_name(cls, value: str) -> str:
        return " ".join(value.split()).title()

