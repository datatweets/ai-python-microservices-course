"""Find the course `data/` folder (manuals, legacy DB, logs, golden set, embeddings)."""

from __future__ import annotations

from pathlib import Path

from app.config import Settings

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class DataDirNotFoundError(FileNotFoundError):
    """The data/ folder could not be found."""


def find_data_dir(settings: Settings | None = None) -> Path:
    """Return the data folder: FIELDASSIST_DATA_DIR if set, else the nearest parent `data/`.

    The course repo keeps it at the top (`classes/2-vector-search/start/../../../data`).
    The trainer repo sits next to the course repo, so we also look in that sibling.
    """
    if settings is not None and settings.data_dir:
        path = Path(settings.data_dir).expanduser().resolve()
        if not (path / "manuals").is_dir():
            raise DataDirNotFoundError(f"FIELDASSIST_DATA_DIR={path} has no manuals/ folder.")
        return path
    for parent in [PROJECT_ROOT, *PROJECT_ROOT.parents]:
        for candidate in (parent / "data", parent / "ai-python-microservices-course" / "data"):
            if (candidate / "manuals").is_dir():
                return candidate
    raise DataDirNotFoundError(
        "Could not find the course data/ folder. Set FIELDASSIST_DATA_DIR to its path."
    )
