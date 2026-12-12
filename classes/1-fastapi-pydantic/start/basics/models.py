"""Lab 1.0, Part 1: Pydantic on its own.

No web server yet. A Pydantic model is a class that checks its own data. Give it the
wrong thing and it tells you exactly which field is wrong, and why.
"""

from typing import Literal  # noqa: F401 (used in a TODO)

from pydantic import BaseModel, Field, field_validator  # noqa: F401 (used in a TODO)


class Site(BaseModel):
    """One radio site: a mast, a cabinet, and a repeater inside it."""

    # TODO(lab1.0): Give Site its fields (Step 1.0.1), then add rules (Step 1.0.3).
    # Step 1.0.1: site_id, name, region, mast_height_m, online (True unless we're told),
    #             and notes (text, or None when there are no notes).
    # Step 1.0.3: site_id looks like SITE-0042; region is north, south, east or west;
    #             the mast is taller than 0 and at most 150 metres.
    # your fields go here

    # TODO(lab1.0): Tidy the name (Step 1.0.4): trim, squeeze spaces, Title Case.
    # "  hilltop   NORTH " becomes "Hilltop North".
    # your validator goes here
