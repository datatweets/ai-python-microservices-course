"""Retrieval quality on the golden set: hit-rate@k and MRR. `make eval-retrieval`.

    uv run python -m app.eval.retrieval_eval            (k=5, filtered by each question's model)
    uv run python -m app.eval.retrieval_eval --k 3 --no-filter

A golden set is a short list of real questions with the answer's location written down
in advance. Run it after every change to chunking, embeddings or search, like a
regression test suite for relevance.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import numpy as np
import psycopg
from pydantic import BaseModel

from app.services.retrieval import SearchHit

SearchFn = Callable[["GoldenCase"], list[SearchHit]]


class GoldenCase(BaseModel):
    """One golden question (a row of data/eval/golden.jsonl)."""

    id: str
    question: str
    model: str | None = None
    expected_doc_ids: list[str] = []
    expected_section: str | None = None
    answerable: bool = True
    category: str = "answerable"  # answerable | decline | version | injection
    # Version cases: a phrase only the NEWER source has ("0.22" uV, not the 2015 "0.3").
    expected_phrase: str | None = None
    notes: str = ""


class CaseResult(BaseModel):
    """How one question did: the rank (1 = top) of the first relevant hit, or None."""

    case_id: str
    question: str
    rank: int | None
    top_hit: str | None  # chunk id of the first result, to help you see what went wrong


class EvalReport(BaseModel):
    """The scores over all answerable cases."""

    k: int
    cases: int
    hit_rate: float
    mrr: float
    results: list[CaseResult]


def load_golden(path: Path) -> list[GoldenCase]:
    """Read a JSON-lines golden file."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [GoldenCase.model_validate_json(line) for line in lines if line.strip()]


def is_relevant(hit: SearchHit, case: GoldenCase) -> bool:
    """A hit counts if it comes from an expected document (and section, when one is given)."""
    if hit.doc_id not in case.expected_doc_ids:
        return False
    return case.expected_section is None or case.expected_section in hit.section


# ---- Lab 2.4 ----


def hit_rate_at_k(relevance: Sequence[Sequence[bool]], k: int) -> float:
    """Share of questions with at least one relevant hit in the top k. 0.0 for no questions."""
    # TODO(lab2.4): Compute the hit-rate at k.
    # Count questions with any(flags[:k]) and divide by the number of questions.
    # relevance[i][j] is True when result j (0 = top) of question i is relevant.
    # Return 0.0 when relevance is empty (no division by zero).
    raise NotImplementedError("TODO(lab2.4): Compute the hit-rate at k.")


def mrr(relevance: Sequence[Sequence[bool]]) -> float:
    """Mean Reciprocal Rank: the average of 1 / rank of the first relevant hit (0 if none)."""
    # TODO(lab2.4): Compute the mean reciprocal rank.
    # For each question, find the first True (rank = index + 1) and add 1 / rank.
    # A question with no relevant hit adds 0. Divide by the number of questions (0.0 if empty).
    # Example: first relevant hit at rank 1 -> 1.0, rank 2 -> 0.5, rank 4 -> 0.25.
    raise NotImplementedError("TODO(lab2.4): Compute the mean reciprocal rank.")


def evaluate(golden: Sequence[GoldenCase], search_fn: SearchFn, k: int = 5) -> EvalReport:
    """Run every answerable golden question through search_fn and score the results."""
    # TODO(lab2.4): Score the answerable golden cases.
    # Score only the cases with answerable=True and some expected_doc_ids.
    # For each case: hits = search_fn(case)[:k]; flags = [is_relevant(hit, case) for hit in hits];
    # keep flags in a list, and add a CaseResult(case_id, question, rank, top_hit) where rank is
    # flags.index(True) + 1 (or None) and top_hit is hits[0].chunk_id (or None).
    # Return EvalReport(k=k, cases=..., hit_rate=hit_rate_at_k(all_flags, k),
    #                   mrr=mrr(all_flags), results=...)
    raise NotImplementedError("TODO(lab2.4): Score the answerable golden cases.")


# ---- The `make eval-retrieval` CLI (given) ----


def search_configs(conn: psycopg.Connection, use_filter: bool) -> dict[str, SearchFn]:
    """The five setups we compare, each as a function golden case -> hits."""
    from app.config import get_settings
    from app.services import retrieval
    from app.services.embeddings import LocalEmbedder, PrecomputedEmbedder, embeddings_dir

    settings = get_settings()
    local = LocalEmbedder(settings.embedding_dim)
    shipped = PrecomputedEmbedder(embeddings_dir(settings), settings.embedding_dim)

    def filters(case: GoldenCase) -> retrieval.SearchFilters | None:
        return retrieval.SearchFilters(model=case.model) if use_filter and case.model else None

    def gemini_vec(case: GoldenCase) -> np.ndarray:
        vector = shipped.cached_query(case.question)
        if vector is None:
            raise SystemExit(f"'{case.question}' is not in data/embeddings/query-cache.jsonl")
        return vector

    k = 20  # fetch more than needed; evaluate() keeps the top k
    return {
        "full-text only (tsvector)": lambda c: retrieval.lexical_search(
            conn, c.question, k=k, filters=filters(c)
        ),
        "local, semantic": lambda c: retrieval.semantic_search(
            conn, local.embed_query(c.question), k=k, filters=filters(c), column="embedding_local"
        ),
        "local, hybrid": lambda c: retrieval.hybrid_search(
            conn,
            c.question,
            local.embed_query(c.question),
            k=k,
            filters=filters(c),
            column="embedding_local",
        ),
        "gemini, semantic": lambda c: retrieval.semantic_search(
            conn, gemini_vec(c), k=k, filters=filters(c), column="embedding"
        ),
        "gemini, hybrid": lambda c: retrieval.hybrid_search(
            conn, c.question, gemini_vec(c), k=k, filters=filters(c), column="embedding"
        ),
    }


def print_report(reports: dict[str, EvalReport], use_filter: bool) -> None:
    """A small table, then the misses of the best setup."""
    first = next(iter(reports.values()))
    scope = "filtered by each question's model" if use_filter else "no filters"
    print(f"\nRetrieval quality: {first.cases} answerable golden questions, k={first.k}, {scope}\n")
    print(f"  {'setup':<28} {'hit@' + str(first.k):>7} {'MRR':>7}")
    for name, report in reports.items():
        print(f"  {name:<28} {report.hit_rate:>7.2f} {report.mrr:>7.2f}")
    best_name = max(reports, key=lambda name: (reports[name].mrr, reports[name].hit_rate))
    misses = [r for r in reports[best_name].results if r.rank is None]
    print(f"\nBest: {best_name}. Misses: {len(misses)}")
    for miss in misses:
        print(f"  - {miss.case_id}: {miss.question}\n      top hit: {miss.top_hit}")


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    from app.config import get_settings
    from app.db.connection import connect, postgres_fix
    from app.paths import find_data_dir
    from app.services.embeddings import has_semantic_vectors

    parser = argparse.ArgumentParser(description="Score retrieval on the golden set.")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--golden", type=Path, default=None)
    parser.add_argument("--no-filter", action="store_true", help="don't filter by equipment model")
    args = parser.parse_args(argv)
    settings = get_settings()
    golden = load_golden(args.golden or find_data_dir(settings) / "eval" / "golden.jsonl")
    try:
        conn = connect(settings.database_url)
    except psycopg.OperationalError:
        print(f"✘ Can't reach the knowledge database. {postgres_fix()}")
        return 2
    with conn:
        configs = search_configs(conn, use_filter=not args.no_filter)
        if not has_semantic_vectors(conn):
            print(
                "Note: the index has no Gemini vectors (built with EMBEDDER=local), so the "
                "gemini setups are left out. Run `make index` for the shipped vectors."
            )
            configs = {name: fn for name, fn in configs.items() if not name.startswith("gemini")}
        reports = {name: evaluate(golden, fn, k=args.k) for name, fn in configs.items()}
    print_report(reports, use_filter=not args.no_filter)
    if args.k == 5:
        summary = {
            name: {"hit@5": round(r.hit_rate, 3), "mrr": round(r.mrr, 3)}
            for name, r in reports.items()
        }
        print("\n" + json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
