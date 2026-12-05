"""Lab 3.1: first chains (prompt | llm | parser, structured output) and the splitters.

Every chain test uses FakeDiagnosisLLM: a real LangChain chat model that never calls
the network and always gives the same answer for the same prompt.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from langchain_core.language_models import FakeListChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnableSequence

from app.models.diagnosis import TriageHint
from app.rag.chains import build_summary_chain, build_triage_chain, triage_inputs
from app.rag.embeddings import LocalLangChainEmbeddings
from app.rag.splitting import section_path, split_manual
from app.services.fake_llm import FakeDiagnosisLLM

pytestmark = pytest.mark.lab3_1

NOTE = "Fan 2 was not spinning at 08:40. Replaced the PA fan assembly and checked 3100 rpm."

SMALL_MANUAL = """# 5. Troubleshooting

Use this section when an alarm is active.

## 5.1 PA fan alarm (PA_FAN_FAIL)

Fan stopped. Reseat J7 and J8.

## 5.2 Low transmit power (TX_POWER_LOW)

Check the surge arrestor.
"""


@pytest.fixture
def rx300_manual(course_data_dir: Path) -> str:
    """The RX-300 manual body (it has the long 16-row alarm table)."""
    from app.ingest.manuals import parse_front_matter

    text = (course_data_dir / "manuals" / "rx-300-v2.0.md").read_text(encoding="utf-8")
    return parse_front_matter(text)[1]


def test_summary_chain_returns_plain_text() -> None:
    summary = build_summary_chain(FakeDiagnosisLLM()).invoke({"text": NOTE})
    assert isinstance(summary, str), "End the chain with StrOutputParser() to get a str"
    assert summary == "Fan 2 was not spinning at 08:40."


def test_summary_chain_is_prompt_then_model_then_parser() -> None:
    chain = build_summary_chain(FakeDiagnosisLLM())
    assert isinstance(chain, RunnableSequence), "Join the steps with |: SUMMARY_PROMPT | llm | ..."
    assert isinstance(chain.last, StrOutputParser), "The last step should be StrOutputParser()"


def test_summary_chain_works_with_any_chat_model() -> None:
    other = FakeListChatModel(responses=["Fan replaced; 3100 rpm after the fix."])
    summary = build_summary_chain(other).invoke({"text": NOTE})
    assert summary == "Fan replaced; 3100 rpm after the fix.", (
        "Use the llm argument; don't build a model inside the function"
    )


def test_triage_chain_returns_a_triage_hint() -> None:
    hint = build_triage_chain(FakeDiagnosisLLM()).invoke(
        triage_inputs("RX-200", ["PA fan alarm", "Tx power low"])
    )
    assert isinstance(hint, TriageHint), "Use llm.with_structured_output(TriageHint)"
    assert hint.likely_alarm == "PA_FAN_FAIL"
    assert hint.component == "PA fan assembly"


@pytest.mark.parametrize(
    ("symptoms", "alarm"),
    [(["Lost GPS timing"], "SYNC_LOSS"), (["Strange smell"], "UNKNOWN")],
)
def test_triage_chain_uses_the_symptoms(symptoms: list[str], alarm: str) -> None:
    hint = build_triage_chain(FakeDiagnosisLLM()).invoke(triage_inputs("RX-300", symptoms))
    assert hint.likely_alarm == alarm, "Pipe TRIAGE_PROMPT into the structured model"


def test_triage_chain_calls_the_model_once() -> None:
    llm = FakeDiagnosisLLM()
    build_triage_chain(llm).invoke(triage_inputs("PX-50", ["Shelf too hot"]))
    assert llm.calls == 1, "One chain run = one model call"


def test_split_manual_keeps_the_headings_as_metadata() -> None:
    docs = split_manual(SMALL_MANUAL)
    sections = [section_path(doc.metadata) for doc in docs]
    assert sections == [
        "5. Troubleshooting",
        "5. Troubleshooting > 5.1 PA fan alarm (PA_FAN_FAIL)",
        "5. Troubleshooting > 5.2 Low transmit power (TX_POWER_LOW)",
    ], "Split with MarkdownHeaderTextSplitter(headers_to_split_on=HEADERS_TO_SPLIT_ON) first"
    assert docs[1].page_content == "Fan stopped. Reseat J7 and J8."


def test_split_manual_cuts_long_sections_to_size(rx300_manual: str) -> None:
    docs = split_manual(rx300_manual, chunk_size=600, chunk_overlap=80)
    assert max(len(doc.page_content) for doc in docs) <= 600, (
        "Then run RecursiveCharacterTextSplitter(chunk_size=..., chunk_overlap=...)"
    )
    table = [doc for doc in docs if doc.metadata.get("h2") == "4.2 Alarm code table"]
    assert len(table) >= 2, "The 16-row alarm table is longer than one chunk"
    assert all(doc.metadata.get("h1") for doc in docs), (
        "Use sizer.split_documents(sections) so every piece keeps its heading metadata"
    )


def test_split_manual_overlaps_neighbouring_pieces() -> None:
    words = " ".join(f"word{n}" for n in range(60))
    docs = split_manual(f"# 1. Long\n\n{words}\n", chunk_size=100, chunk_overlap=40)
    assert len(docs) > 2
    last_word = docs[0].page_content.split()[-1]
    assert docs[1].page_content.startswith(last_word) or last_word in docs[1].page_content, (
        "Pass chunk_overlap to RecursiveCharacterTextSplitter, so pieces share some text"
    )


def test_split_manual_uses_the_default_sizes(rx300_manual: str) -> None:
    docs = split_manual(rx300_manual)
    assert max(len(doc.page_content) for doc in docs) <= 1200, "Default chunk_size is 1200"
    assert len(docs) < 25


def test_local_langchain_embeddings_give_768_numbers() -> None:
    embeddings = LocalLangChainEmbeddings()
    vectors = embeddings.embed_documents(["PA fan alarm", "VSWR high"])
    assert len(vectors) == 2 and len(vectors[0]) == 768
    assert embeddings.embed_query("PA fan alarm") == pytest.approx(vectors[0])
