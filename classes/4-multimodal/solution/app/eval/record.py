"""`make record` (trainer only): refresh data/recordings/rag with real Gemini answers.

    FIELDASSIST_GOOGLE_API_KEY=... uv run python -m app.eval.record
    ... --only g01,d01        just these cases
    ... --overwrite           call Gemini even when a recording already exists
    ... --max-calls 40        stop after this many live calls (cost and free-tier guard)

Runs the golden set and data/eval/demo-requests.jsonl through the real pipeline (same
retrieval, same prompt) against the database from `make index`. Only prompts without a
recording cost a call. Calls are spaced out, and a 429 waits and retries a few times.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from app.config import get_settings
from app.db.connection import connect, init_schema
from app.eval.rag_eval import load_golden, request_for
from app.models.diagnosis import DiagnosisRequest
from app.paths import find_data_dir
from app.services.llm import build_fake_llm, build_gemini_chat, recordings_dir
from app.services.rag import diagnose_with
from app.services.recordings import RecordedChatModel
from app.tls import configure_tls

PAUSE_SECONDS = 6.0  # between live calls: stays well under the free tier's per-minute limit
RATE_LIMIT_WAITS = (30.0, 65.0)  # after a 429 (on top of the model's own single retry)


def load_cases(data_dir: Path) -> list[tuple[str, DiagnosisRequest]]:
    """(label, request) for every golden question and every demo request."""
    cases = [
        (case.id, request_for(case)) for case in load_golden(data_dir / "eval" / "golden.jsonl")
    ]
    demo_path = data_dir / "eval" / "demo-requests.jsonl"
    for line in demo_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            cases.append((row["id"], DiagnosisRequest.model_validate(row["request"])))
    return cases


def is_rate_limit(exc: BaseException) -> bool:
    """True for a 429 from Gemini, however deep it is wrapped."""
    while exc is not None:
        if "429" in str(exc) or "RateLimit" in type(exc).__name__:
            return True
        exc = exc.__cause__ or exc.__context__  # type: ignore[assignment]
    return False


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Record real Gemini answers (trainer only).")
    parser.add_argument("--only", default="", help="comma-separated case ids, e.g. g01,d01")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--max-calls", type=int, default=40)
    args = parser.parse_args(argv)
    settings = get_settings().model_copy(update={"llm_provider": "gemini"})
    configure_tls(settings)
    data_dir = find_data_dir(settings)
    wanted = {name.strip() for name in args.only.split(",") if name.strip()}
    cases = [(label, req) for label, req in load_cases(data_dir) if not wanted or label in wanted]
    recorder = RecordedChatModel(
        model_name=settings.llm_model,
        recordings_dir=recordings_dir(settings),
        fallback=build_fake_llm(settings),
        live=build_gemini_chat(settings),
        overwrite=args.overwrite,
    )
    failed: list[str] = []
    with connect(settings.database_url) as conn:
        init_schema(conn)
        for label, request in cases:
            if recorder.live_calls >= args.max_calls:
                print(f"Stopping: reached --max-calls {args.max_calls}.")
                break
            recorder.label = label
            before = recorder.live_calls
            for wait in (*RATE_LIMIT_WAITS, None):
                try:
                    response = diagnose_with(conn, settings, request, llm=recorder)
                    break
                except Exception as exc:  # noqa: BLE001 (report and move on)
                    if wait is not None and is_rate_limit(exc):
                        print(f"  {label}: rate limited (429), waiting {wait:.0f} s")
                        time.sleep(wait)
                        continue
                    print(f"  ✘ {label}: {type(exc).__name__}: {str(exc)[:200]}")
                    failed.append(label)
                    response = None
                    break
            if response is None:
                continue
            live = recorder.live_calls - before
            tag = "recorded" if live else "exists  "
            usage = response.usage
            print(
                f"  ✔ {label} {tag} {response.status:<21} steps={len(response.steps)} "
                f"tokens={usage.input_tokens}+{usage.output_tokens} "
                f"warnings={len(response.warnings)}"
            )
            if live:
                time.sleep(PAUSE_SECONDS)
    print(f"\nLive Gemini calls: {recorder.live_calls}. Failed: {', '.join(failed) or 'none'}.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
