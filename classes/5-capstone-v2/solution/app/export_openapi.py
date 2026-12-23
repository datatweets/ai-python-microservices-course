"""Our OpenAPI contract, tidied for code generators, and a CLI to save it to a file.

Usage: uv run python -m app.export_openapi openapi.json   (or `make openapi`)
The C# team generates a typed client from this file (see the trainer's NSwag demo).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

NULL_SCHEMA = {"type": "null"}


def drop_null_options(node: Any) -> Any:
    """Turn every `anyOf: [<schema>, {"type": "null"}]` into just `<schema>`, recursively.

    Pydantic writes `str | None` that way (valid OpenAPI 3.1), but NSwag and Kiota turn it
    into odd wrapper classes. Our optional fields are simply left out when empty, so
    "not required" says the same thing and C# gets a plain `string?`.
    """
    if isinstance(node, list):
        return [drop_null_options(item) for item in node]
    if not isinstance(node, dict):
        return node
    cleaned = {key: drop_null_options(value) for key, value in node.items()}
    options = cleaned.get("anyOf")
    if isinstance(options, list) and NULL_SCHEMA in options:
        rest = [option for option in options if option != NULL_SCHEMA]
        if len(rest) == 1:
            del cleaned["anyOf"]
            cleaned = {**rest[0], **cleaned}
    return cleaned


def export_openapi(path: Path) -> None:
    """Build the app and save its OpenAPI document as pretty-printed JSON."""
    from app.main import create_app  # imported here: app.main imports this module too

    schema = create_app().openapi()
    path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    """CLI entry point. The first argument is the output file (default: openapi.json)."""
    path = Path(argv[1]) if len(argv) > 1 else Path("openapi.json")
    export_openapi(path)
    print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
