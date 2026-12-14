"""Lab 5.0: do your tests catch bugs? Given code: you don't edit this file.

Each test here plants one bug in a copy of a tool from basics/tools.py, runs YOUR test
from tests/test_lab5_0_first_tests.py against it, and expects your test to fail.
A test that passes whatever the code does proves nothing.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable

import pytest

from basics import tools
from tests import test_lab5_0_first_tests as yours

pytestmark = pytest.mark.lab5_0


def must_fail(test: Callable[[], None], bug: str) -> None:
    """Run one of your tests on buggy code; it must fail."""
    try:
        test()
    except (AssertionError, pytest.fail.Exception):
        return
    pytest.fail(f"Your test passed although {bug}. A test must fail when the code is wrong.")


def test_your_seconds_test_catches_a_wrong_rate(monkeypatch: pytest.MonkeyPatch) -> None:
    yours.test_one_second_of_speech()  # first, it must pass on the real code
    monkeypatch.setattr(yours, "seconds", lambda pcm, rate=8_000: len(pcm) / 2 / rate)
    must_fail(yours.test_one_second_of_speech, "seconds() used the wrong sample rate")


def rows() -> list[tuple[str, str]]:
    found = [tuple(row.values) for row in yours.SAME_QUESTION]
    if len(found) < 3:
        pytest.fail(
            "TODO(lab5.0): Step 5.0.3: pairs of questions that must get the same key.\n"
            f"Write at least three rows in SAME_QUESTION (found {len(found)})."
        )
    return found  # type: ignore[return-value]


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.mark.parametrize(
    ("bug", "broken_key"),
    [
        ("key() forgot to lower-case", lambda q: sha(" ".join(q.split()))),
        ("key() forgot to squeeze the spaces", lambda q: sha(q.lower())),
    ],
    ids=["no-lower-case", "no-squeezing"],
)
def test_your_key_rows_cover_each_rule(
    monkeypatch: pytest.MonkeyPatch, bug: str, broken_key: Callable[[str], str]
) -> None:
    table = rows()
    for first, second in table:
        yours.test_same_question_same_key(first, second)  # every row passes on the real code
    monkeypatch.setattr(yours, "key", broken_key)
    caught = 0
    for first, second in table:
        try:
            yours.test_same_question_same_key(first, second)
        except AssertionError:
            caught += 1
    assert caught, f"No row failed when {bug}. Add a row for that rule."


def test_your_error_test_needs_the_error(monkeypatch: pytest.MonkeyPatch) -> None:
    yours.test_an_odd_number_of_bytes_is_refused()
    monkeypatch.setattr(yours, "seconds", lambda pcm, rate=16_000: len(pcm) / 2 / rate)
    must_fail(yours.test_an_odd_number_of_bytes_is_refused, "seconds() accepted 3 bytes")


class ForgetfulMemo(tools.Memo):
    """A bug: get never finds anything."""

    def get(self, question: str) -> str | None:
        return None


class EverlastingMemo(tools.Memo):
    """A bug: answers never expire."""

    def get(self, question: str) -> str | None:
        entry = self.entries.get(tools.key(question))
        return entry.answer if entry else None


def test_your_memo_tests_catch_a_broken_cache() -> None:
    clock = yours.FakeClock()
    yours.test_get_finds_what_put_stored(tools.Memo(ttl_seconds=60, clock=clock))
    must_fail(
        lambda: yours.test_get_finds_what_put_stored(ForgetfulMemo(ttl_seconds=60, clock=clock)),
        "get() never found anything",
    )
    clock = yours.FakeClock()
    yours.test_an_answer_expires(tools.Memo(ttl_seconds=60, clock=clock), clock)
    clock = yours.FakeClock()
    must_fail(
        lambda: yours.test_an_answer_expires(EverlastingMemo(ttl_seconds=60, clock=clock), clock),
        "answers never expired",
    )
