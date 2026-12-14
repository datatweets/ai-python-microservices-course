"""Lab 5.0: your first tests, on three tools you know from Day 4 (basics/tools.py).

You write the tests in this file. Then `make lab N=0` also runs tests/test_lab5_0_bugs.py,
which tries your tests on broken copies of the tools: a test that can't fail proves nothing.
"""

from __future__ import annotations

import pytest

from basics.tools import Memo, key, seconds  # noqa: F401 (used in a TODO)

pytestmark = pytest.mark.lab5_0


class FakeClock:
    """A clock the test moves by hand. Given: call it for the time, add to .now to move it."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


# ---- Step 5.0.1: a test is a function and an assert ----


def test_one_second_of_speech() -> None:
    # TODO(lab5.0): Step 5.0.1: 32,000 bytes of PCM16 last one second.
    raise NotImplementedError("TODO(lab5.0): Step 5.0.1: 32,000 bytes of PCM16 last one second.")


# ---- Step 5.0.3: one test, many rows ----

SAME_QUESTION = [
    # TODO(lab5.0): Step 5.0.3: pairs of questions that must get the same key.
    # One row per rule of key(): capitals, extra spaces, spaces at the ends.
    pytest.param("Fan stopped", "fan stopped", id="capitals"),
    # your rows go here: one for each other rule
]


@pytest.mark.parametrize(("first", "second"), SAME_QUESTION)
def test_same_question_same_key(first: str, second: str) -> None:
    # TODO(lab5.0): Step 5.0.3: the two questions get the same key.
    raise NotImplementedError("TODO(lab5.0): Step 5.0.3: the two questions get the same key.")


# ---- Step 5.0.4: expect an error ----


def test_an_odd_number_of_bytes_is_refused() -> None:
    # TODO(lab5.0): Step 5.0.4: three bytes can't be PCM16: expect a ValueError.
    raise NotImplementedError(
        "TODO(lab5.0): Step 5.0.4: three bytes can't be PCM16: expect a ValueError."
    )


# ---- Step 5.0.5: a fixture ----


@pytest.fixture
def clock() -> FakeClock:
    # TODO(lab5.0): Step 5.0.5: first, return a new FakeClock.
    raise NotImplementedError("TODO(lab5.0): Step 5.0.5: first, return a new FakeClock.")


@pytest.fixture
def memo(clock: FakeClock) -> Memo:
    # TODO(lab5.0): Step 5.0.5: then a Memo with a 60 s TTL that uses the fake clock.
    raise NotImplementedError(
        "TODO(lab5.0): Step 5.0.5: then a Memo with a 60 s TTL that uses the fake clock."
    )


def test_get_finds_what_put_stored(memo: Memo) -> None:
    # TODO(lab5.0): Step 5.0.5: use the memo: nothing at first; after put, get finds it.
    raise NotImplementedError(
        "TODO(lab5.0): Step 5.0.5: use the memo: nothing at first; after put, get finds it."
    )


# ---- Step 5.0.6: a fake clock ----


def test_an_answer_expires(memo: Memo, clock: FakeClock) -> None:
    # TODO(lab5.0): Step 5.0.6: still there at 59 s, gone at 60 s.
    raise NotImplementedError("TODO(lab5.0): Step 5.0.6: still there at 59 s, gone at 60 s.")
