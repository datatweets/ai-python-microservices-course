"""Lab 2.4: retrieval metrics. hit-rate@k and MRR on hand-made results, then evaluate()."""

from __future__ import annotations

import pytest

from app.config import Settings
from app.eval.retrieval_eval import GoldenCase, evaluate, hit_rate_at_k, load_golden, mrr
from app.paths import DataDirNotFoundError, find_data_dir
from app.services.retrieval import SearchHit

pytestmark = pytest.mark.lab2_4


def hit(doc_id: str, section: str = "5.1 PA fan alarm") -> SearchHit:
    """A search hit from one document and section."""
    return SearchHit(
        f"{doc_id}#x#0", doc_id, "manual", "SLR5500", "MN001437A01-AA", section, "text", 0.5
    )


def test_hit_rate_counts_questions_with_a_relevant_hit_in_the_top_k() -> None:
    relevance = [[True, False], [False, False, True], [False, False]]
    assert hit_rate_at_k(relevance, k=1) == pytest.approx(1 / 3)
    assert hit_rate_at_k(relevance, k=3) == pytest.approx(2 / 3), "Only look at the first k results"
    assert hit_rate_at_k([], k=5) == 0.0, "No questions -> 0.0, not ZeroDivisionError"


def test_mrr_averages_one_over_the_first_relevant_rank() -> None:
    relevance = [[True, True], [False, True], [False, False, False, True], [False]]
    assert mrr(relevance) == pytest.approx((1 + 0.5 + 0.25 + 0) / 4), (
        "Ranks start at 1; only the first hit counts"
    )
    assert mrr([]) == 0.0


def test_evaluate_scores_only_answerable_cases() -> None:
    golden = [
        GoldenCase(id="a", question="fan?", expected_doc_ids=["manual-a"], expected_section="5.1"),
        GoldenCase(id="b", question="power?", expected_doc_ids=["manual-b"]),
        GoldenCase(id="c", question="warranty?", answerable=False, category="decline"),
    ]
    results = {
        "fan?": [hit("other"), hit("manual-a")],
        "power?": [hit("nope")],
        "warranty?": [hit("x")],
    }
    report = evaluate(golden, lambda case: results[case.question], k=5)
    assert report.cases == 2, "Skip cases with answerable=False (they have nothing to find)"
    assert report.hit_rate == pytest.approx(0.5)
    assert report.mrr == pytest.approx(0.25), "Case a: first relevant at rank 2 -> 0.5; case b: 0"
    assert [(r.case_id, r.rank, r.top_hit) for r in report.results] == [
        ("a", 2, "other#x#0"),
        ("b", None, "nope#x#0"),
    ]


def test_evaluate_checks_the_section_and_cuts_at_k() -> None:
    case = GoldenCase(
        id="v", question="torque?", expected_doc_ids=["m"], expected_section="6.1 Replace"
    )
    wrong_section = [hit("m", "5.1 PA fan alarm"), hit("m", "6. Procedures > 6.1 Replace the fan")]
    assert evaluate([case], lambda _: wrong_section, k=1).hit_rate == 0.0, (
        "Keep only the top k hits"
    )
    assert evaluate([case], lambda _: wrong_section, k=2).results[0].rank == 2, (
        "A hit counts only if its section contains expected_section (is_relevant does this)"
    )
    assert evaluate([], lambda _: [], k=5).cases == 0


def test_the_shipped_golden_set_is_well_formed(settings: Settings) -> None:
    try:
        path = find_data_dir(settings) / "eval" / "golden.jsonl"
    except DataDirNotFoundError:
        pytest.skip("The course data/ folder was not found")
    golden = load_golden(path)
    categories = [case.category for case in golden]
    assert len(golden) == 20
    assert categories.count("decline") == 4 and categories.count("answerable") == 14
    assert all(case.expected_doc_ids for case in golden if case.answerable)
