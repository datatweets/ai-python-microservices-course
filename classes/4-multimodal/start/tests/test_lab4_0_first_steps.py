"""Lab 4.0: a photo, a sound and an answer cache, in plain Python (basics/).

No database, no Redis and no model: everything runs on the shipped files in data/.
"""

from __future__ import annotations

import io

import pytest
from PIL import Image

from basics.memo import Memo, distance, key
from basics.photo import exif_tags, read_photo, shrink, size_of
from basics.sound import read_samples, seconds
from tests.fakes import make_photo

pytestmark = pytest.mark.lab4_0

RACK = "rack-01-slr5500-ok.jpg"
FAN = "I'm fitting a new fan module in the repeater. How do I know it is seated properly?"
FAN_OTHER_WORDS = (
    "I'm putting a new fan module into the repeater. How can I tell it's seated correctly?"
)
FAN_SHORT = "fan module seated"
CABINET = "How many repeaters can I put in one cabinet, and how should they be spaced?"


class Clock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


# ---- Step 4.0.2: shrink a photo ----


def test_shrink_keeps_the_longest_side_under_the_limit() -> None:
    small = shrink(read_photo(RACK))
    assert size_of(small) == (1024, 576), "1920 x 1080 shrinks to 1024 x 576: same shape, smaller"


def test_shrink_saves_a_new_jpeg() -> None:
    small = shrink(read_photo(RACK))
    assert small[:3] == b"\xff\xd8\xff", "Save it as a JPEG: image.save(out, 'JPEG')"
    assert len(small) < len(read_photo(RACK)) / 2


def test_shrink_uses_max_side() -> None:
    assert size_of(shrink(read_photo(RACK), max_side=512)) == (512, 288), (
        "Use the max_side argument"
    )


def test_shrink_never_makes_a_small_photo_bigger() -> None:
    tiny = make_photo(400, 300)
    assert size_of(shrink(tiny)) == (400, 300), "Use thumbnail(), not resize(): it never enlarges"


def test_shrink_drops_the_exif_with_its_gps() -> None:
    phone = make_photo(4000, 3000, gps=True)
    assert 34853 in exif_tags(phone)
    small = shrink(phone)
    assert exif_tags(small) == [], "Save into a NEW BytesIO, without exif=: then nothing is copied"
    with Image.open(io.BytesIO(small)) as image:
        assert image.format == "JPEG"


# ---- Step 4.0.4: how long is a sound ----


def test_seconds_of_32000_bytes_is_one() -> None:
    assert seconds(bytes(32_000)) == pytest.approx(1.0), "16,000 samples x 2 bytes = 1 second"


def test_seconds_of_a_shipped_clip() -> None:
    assert seconds(read_samples("q04-sensitivity")) == pytest.approx(4.70425)


def test_seconds_uses_the_rate() -> None:
    assert seconds(bytes(32_000), rate=8_000) == pytest.approx(2.0), "Divide by the rate argument"


# ---- Step 4.0.5: one key per question ----


def test_key_ignores_capitals_and_spaces() -> None:
    assert key("  Fan  STOPPED ") == key("fan stopped"), "Lower-case it and squeeze the spaces"


def test_key_is_a_sha256() -> None:
    value = key("fan stopped")
    assert len(value) == 64 and int(value, 16) >= 0, "Return hashlib.sha256(...).hexdigest()"
    assert key("fan stopped") != key("fan started")


# ---- Step 4.0.6: remember it, for a while ----


def test_get_finds_what_put_stored() -> None:
    memo = Memo()
    assert memo.get(FAN) is None, "Nothing stored yet: return None"
    memo.put(FAN, "Listen for two snaps.")
    assert memo.get(FAN) == "Listen for two snaps."
    assert memo.get("  " + FAN.upper()) == "Listen for two snaps.", "Look it up by key(question)"


def test_an_answer_expires_after_its_ttl() -> None:
    clock = Clock()
    memo = Memo(ttl_seconds=60, clock=clock)
    memo.put(FAN, "Listen for two snaps.")
    clock.now += 59
    assert memo.get(FAN) == "Listen for two snaps."
    clock.now += 1
    assert memo.get(FAN) is None, "At now + ttl_seconds the answer has expired"


# ---- Step 4.0.7: same meaning, other words ----


def test_the_distances_the_workbook_shows() -> None:
    assert distance(FAN, FAN_OTHER_WORDS) == pytest.approx(0.0156, abs=0.0005)
    assert distance(FAN, FAN_SHORT) == pytest.approx(0.1632, abs=0.0005)
    assert distance(FAN, CABINET) == pytest.approx(0.3185, abs=0.0005)


def test_similar_finds_the_same_question_in_other_words() -> None:
    memo = Memo()
    memo.put(CABINET, "One per cabinet.")
    memo.put(FAN, "Listen for two snaps.")
    assert memo.get(FAN_OTHER_WORDS) is None, "Other words, another key"
    assert memo.similar(FAN_OTHER_WORDS) == "Listen for two snaps.", "Distance 0.016: a hit"


def test_similar_says_no_when_nothing_is_close_enough() -> None:
    memo = Memo()
    assert memo.similar(FAN) is None, "An empty cache: return None"
    memo.put(FAN, "Listen for two snaps.")
    assert memo.similar(FAN_SHORT) is None, "0.163 is more than the threshold: a miss"
    assert memo.similar(FAN_SHORT, threshold=0.2) == "Listen for two snaps.", "Use threshold"


def test_similar_skips_expired_answers() -> None:
    clock = Clock()
    memo = Memo(ttl_seconds=60, clock=clock)
    memo.put(FAN, "Listen for two snaps.")
    clock.now += 60
    assert memo.similar(FAN_OTHER_WORDS) is None, "An expired answer is never served"
