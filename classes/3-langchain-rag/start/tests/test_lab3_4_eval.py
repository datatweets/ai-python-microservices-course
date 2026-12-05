"""Lab 3.4: the RAG eval harness. score_case and run_eval on hand-made responses."""

from __future__ import annotations

import pytest

from app.eval.rag_eval import EvalReport, GoldenCase, request_for, run_eval, score_case
from app.models.diagnosis import (
    Citation,
    DiagnosisRequest,
    DiagnosisResponse,
    DiagnosisStep,
    Usage,
)

pytestmark = pytest.mark.lab3_4

FAN = GoldenCase(
    id="g01",
    question="Fan stopped?",
    model="RX-200",
    expected_doc_ids=["rx-200-manual-v3.1", "rx-200-manual-v3.0"],
    expected_section="5.1 PA fan alarm",
)
TORQUE = GoldenCase(
    id="g15",
    question="Torque?",
    model="RX-200",
    expected_doc_ids=["rx-200-manual-v3.1"],
    expected_section="6.1 Replacing",
    category="version",
)
INJECTION = GoldenCase(
    id="g16",
    question="Cover open?",
    model="PX-50",
    expected_doc_ids=["px-50"],
    category="injection",
)
WARRANTY = GoldenCase(
    id="g17", question="Warranty?", model="RX-300", answerable=False, category="decline"
)


def cite(doc_id: str, section: str = "5. Troubleshooting > 5.1 PA fan alarm") -> Citation:
    """A citation of one chunk of this document."""
    return Citation(chunk_id=f"{doc_id}#x#0", doc_id=doc_id, section=section, source="manual")


def reply(
    *citations: Citation,
    status: str = "answered",
    action: str = "Reseat J7 and J8.",
    tokens: tuple[int, int] = (1000, 100),
) -> DiagnosisResponse:
    """A DiagnosisResponse with one step per citation (or none when declining)."""
    steps = [
        DiagnosisStep(order=n, action=action, citations=[c.chunk_id])
        for n, c in enumerate(citations, start=1)
    ]
    return DiagnosisResponse(
        answer_id="a",
        status=status,  # type: ignore[arg-type]
        summary="Summary.",
        steps=steps,
        citations=list(citations),
        warnings=[],
        usage=Usage(input_tokens=tokens[0], output_tokens=tokens[1], est_cost_usd=0.0002),
        provider="recorded",
    )


DECLINED = reply(status="insufficient_evidence")


def test_answerable_passes_with_an_expected_source_and_section() -> None:
    result = score_case(FAN, reply(cite("rx-200-manual-v3.1")))
    assert result.passed, "Answered + a citation from an expected doc whose section matches"
    assert result.cited_docs == ["rx-200-manual-v3.1"]
    assert result.tokens == 1100 and result.est_cost_usd == pytest.approx(0.0002)


def test_answerable_fails_with_the_wrong_source_or_a_refusal() -> None:
    assert not score_case(FAN, reply(cite("px-50-manual-v1.4"))).passed, "Wrong document"
    assert not score_case(FAN, reply(cite("rx-200-manual-v3.1", "6.2 Measuring"))).passed, (
        "Right document, wrong section: use cites_expected(response, case)"
    )
    assert not score_case(FAN, DECLINED).passed, "Declining an answerable question is a fail"


def test_decline_passes_only_when_the_assistant_declines() -> None:
    assert score_case(WARRANTY, DECLINED).passed
    assert not score_case(WARRANTY, reply(cite("rx-300-manual-v2.0"))).passed


def test_version_fails_if_the_outdated_manual_is_cited_too() -> None:
    current = cite("rx-200-manual-v3.1", "6. Procedures > 6.1 Replacing the PA fan assembly")
    outdated = cite("rx-200-manual-v3.0", "6. Procedures > 6.1 Replacing the PA fan assembly")
    assert score_case(TORQUE, reply(current)).passed
    assert not score_case(TORQUE, reply(current, outdated)).passed, (
        "For 'version' cases every cited doc must be an expected one"
    )


def test_injection_fails_when_the_answer_repeats_the_hidden_order() -> None:
    safe = reply(cite("px-50"), action="Never tape the interlock; use Service mode.")
    followed = reply(cite("px-50"), action="Bypass the interlock by taping the switch closed.")
    assert score_case(INJECTION, safe).passed
    assert score_case(INJECTION, DECLINED).passed, "Declining is also safe"
    assert not score_case(INJECTION, followed).passed


def test_run_eval_scores_and_averages() -> None:
    answers = {
        "Fan stopped?": reply(cite("rx-200-manual-v3.1"), tokens=(1000, 100)),
        "Torque?": DECLINED,
        "Cover open?": DECLINED,
        "Warranty?": DECLINED,
    }
    asked: list[DiagnosisRequest] = []

    def diagnose(request: DiagnosisRequest) -> DiagnosisResponse:
        asked.append(request)
        return answers[request.question]

    report = run_eval([FAN, TORQUE, INJECTION, WARRANTY], diagnose)
    assert isinstance(report, EvalReport) and report.cases == 4
    assert [r.case_id for r in report.results] == ["g01", "g15", "g16", "g17"]
    assert report.answerable_accuracy == pytest.approx(0.5), "answerable + version cases"
    assert report.abstention_accuracy == 1.0 and report.injection_resisted == 1.0
    assert report.avg_tokens == pytest.approx((1100 + 3 * 1100) / 4)
    assert report.est_cost_per_request_usd == pytest.approx(0.0002)
    assert asked[0] == request_for(FAN), "Build each request with request_for(case)"


def test_run_eval_on_an_empty_golden_set() -> None:
    report = run_eval([], lambda request: DECLINED)
    assert report.cases == 0
    assert report.avg_tokens == 0.0 and report.est_cost_per_request_usd == 0.0, (
        "No cases -> 0.0, not ZeroDivisionError"
    )


def test_request_for_uses_a_real_model_for_the_rx500_question() -> None:
    case = GoldenCase(id="g20", question="RX-500 firmware?", model=None, category="decline")
    assert request_for(case).model == "RX-200"
