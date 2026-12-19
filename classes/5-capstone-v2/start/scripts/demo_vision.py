"""Rack-check every photo in data/images and compare the verdict with labels.json.

Usage (with the API running via `make run`):
    uv run python -m scripts.demo_vision
    uv run python -m scripts.demo_vision --server http://localhost:8001
"""

from __future__ import annotations

import argparse
import json
import time
import uuid

import httpx

from app.config import get_settings
from app.paths import find_data_dir


def main() -> int:
    """POST each image to /rack-check and print verdict, findings and timing."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--server", default="http://localhost:8000")
    args = parser.parse_args()
    images = find_data_dir(get_settings()) / "images"
    labels = json.loads((images / "labels.json").read_text(encoding="utf-8"))["images"]
    url = f"{args.server}/api/v1/inspections/{uuid.uuid4()}/rack-check"
    matches = 0
    with httpx.Client(timeout=60) as client:
        for row in labels:
            started = time.perf_counter()
            files = {"file": (row["file"], (images / row["file"]).read_bytes(), "image/jpeg")}
            response = client.post(url, files=files)
            ms = (time.perf_counter() - started) * 1000
            if response.status_code != 200:
                print(f"✘ {row['file']}: {response.status_code} {response.text[:200]}")
                continue
            body = response.json()
            expected = row["expected"]["verdict"]
            matches += body["verdict"] == expected
            mark = "✔" if body["verdict"] == expected else "✘"
            print(
                f"{mark} {row['file']:<34} {body['verdict']:<12} (expected {expected:<11}) "
                f"confidence {body['confidence']:.2f}  {body['provider']}  {ms:.0f} ms"
            )
            for finding in body["findings"]:
                print(f"     - [{finding['severity']}] {finding['component']}: {finding['issue']}")
            for warning in body["warnings"]:
                print(f"     ! {warning}")
    print(f"\n{matches}/{len(labels)} verdicts match labels.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
