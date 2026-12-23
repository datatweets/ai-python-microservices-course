"""Load the Markdown service manuals (data/manuals/*.md) as SourceDocuments. Given code."""

from __future__ import annotations

from pathlib import Path

from app.ingest.documents import SourceDocument

REQUIRED_FIELDS = ("doc_id", "title", "model", "version", "source")


def parse_front_matter(text: str) -> tuple[dict[str, str], str]:
    """Split `---` front matter (simple `key: value` lines) from the Markdown body."""
    if not text.startswith("---\n"):
        return {}, text
    header, _, body = text[4:].partition("\n---\n")
    fields = {}
    for line in header.splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    return fields, body.lstrip("\n")


def load_manual(path: Path) -> SourceDocument:
    """Read one manual file. Front matter becomes ids and metadata; the body stays Markdown."""
    fields, body = parse_front_matter(path.read_text(encoding="utf-8"))
    missing = [name for name in REQUIRED_FIELDS if name not in fields]
    if missing:
        raise ValueError(f"{path.name}: front matter is missing {', '.join(missing)}")
    extras = {k: v for k, v in fields.items() if k not in REQUIRED_FIELDS}
    return SourceDocument(
        doc_id=fields["doc_id"],
        source="manual",
        model=fields["model"],
        version=fields["version"],
        title=fields["title"],
        text=body,
        metadata={"title": fields["title"], **extras},  # published, publisher, excerpt_of
    )


def load_manuals(manuals_dir: Path) -> list[SourceDocument]:
    """Every *.md file in the folder, sorted by name so the order never changes."""
    return [load_manual(path) for path in sorted(manuals_dir.glob("*.md"))]
