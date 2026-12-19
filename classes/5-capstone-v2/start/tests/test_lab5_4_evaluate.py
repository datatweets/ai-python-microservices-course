"""Lab 5.4: evaluate it. Score every port check, find the dangerous ones, fix one.

The test set is data/eval/rack_photos.json: 13 labelled photos, 91 port checks. These
tests replay real Gemini observations (recorded mode): free, and the same every run.
`make rack-eval` prints the whole table; `make rack-eval LLM=gemini` runs it live.

Run only this lab: make lab N=4
"""

from __future__ import annotations

import pytest

from app.config import Settings
from app.eval.rack_eval import evaluate, score, totals
from app.services.connections import TOO_SMALL_WARNING, photo_is_too_small
from app.services.vision import PreparedImage

pytestmark = pytest.mark.lab5_4


def photo(width: int, height: int) -> PreparedImage:
    """A prepared photo: the original upload was width x height; it was sent at 1024 x 576."""
    return PreparedImage(b"", "image/jpeg", 1024, 576, width, height, 0, "sha")


# ---- score: how did one port check go? ----


@pytest.mark.parametrize(
    ("expected", "got", "outcome"),
    [
        ("match", "match", "right"),
        ("possible_mismatch", "possible_mismatch", "right"),
        ("need_clearer_photo", "need_clearer_photo", "right"),
        ("possible_mismatch", "need_clearer_photo", "safe"),
        ("match", "possible_mismatch", "false_alarm"),
        ("possible_mismatch", "match", "missed_fault"),
        ("need_clearer_photo", "match", "missed_fault"),
    ],
    ids=["match", "mismatch", "unclear", "asked-again", "false-alarm", "missed", "guessed"],
)
def test_score_one_port_check(expected: str, got: str, outcome: str) -> None:
    assert score(expected, got) == outcome  # type: ignore[arg-type]


# ---- the fix: a photo too small to read never reaches the model ----


@pytest.mark.parametrize(
    ("width", "height", "too_small"),
    [(1920, 1080, False), (480, 270, True), (1080, 1920, False), (1920, 590, True)],
    ids=["phone-photo", "tiny", "portrait", "thin-strip"],
)
def test_photo_is_too_small_looks_at_the_shorter_side(
    width: int, height: int, too_small: bool
) -> None:
    assert photo_is_too_small(photo(width, height), 600) is too_small, (
        "TODO(lab5.4): Use the ORIGINAL size (img.original_width, img.original_height), and "
        "the shorter side"
    )


def test_the_tiny_photo_now_asks_for_a_clearer_one(settings: Settings) -> None:
    (tiny,) = evaluate(settings, ["rack-10"])
    assert [p.outcome for p in tiny.ports] == ["safe"] * 7, (
        "TODO(lab5.4): rack-10 is 480 x 270: every port should be need_clearer_photo"
    )
    assert TOO_SMALL_WARNING in tiny.warnings, "It should never have reached the model"


def test_the_test_set_on_recordings(settings: Settings) -> None:
    counts = totals(evaluate(settings))
    assert sum(counts.values()) == 91, "13 photos x 7 ports"
    assert counts["missed_fault"] == 4, (
        "TODO(lab5.4): With the size check, only rack-08 (cut off) and rack-09 (tilted) "
        f"still miss: {dict(counts)}"
    )
