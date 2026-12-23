"""`make record-multimodal` (trainer only): record the Day 4 Gemini answers once.

    FIELDASSIST_GOOGLE_API_KEY=... uv run python -m app.eval.record_multimodal --step vision
    ... --step ports      capstone: what the model sees at each wiring-spec port
    ... --step stt        speech-to-text for every clip in data/audio (writes transcripts.json)
    ... --step rag        /diagnose answers for the recorded transcripts (needs `make index`)
    ... --step tts        spoken answers for the voice demo (data/recordings/tts)
    ... --overwrite       call Gemini even when a recording exists
    ... --max-calls 12    stop after this many live calls

Order matters: stt, then add the transcripts to the query cache (make_embeddings.py, see
data/README.md), then rag, then tts. The rag step records exactly what the voice
WebSocket will ask (same model, same question, same retrieval), so replay finds it.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.api.voice import question_from
from app.config import Settings, get_settings
from app.db.connection import connect, init_schema
from app.models.connections import PortObservations
from app.models.diagnosis import DiagnosisRequest
from app.models.multimodal import RackCheckAnswer
from app.paths import find_data_dir
from app.services import multimodal as mm
from app.services.connections import PORTS_RESOLUTION, observation_key, ports_prompt
from app.services.llm import build_fake_llm, build_gemini_chat, recordings_dir
from app.services.rag import diagnose_with
from app.services.recordings import RecordedChatModel
from app.services.vision import check_rack, prepare_image, to_inline_part
from app.services.voice import NOTHING_HEARD, speech_text, transcribe
from app.services.wiring import load_wiring_specs
from app.tls import configure_tls

PAUSE_SECONDS = 7.0  # between live calls: well under the free tier's per-minute limits
RATE_LIMIT_WAITS = (30.0, 65.0)


def now() -> str:
    """UTC time for the recordedAt fields."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def patiently(label: str, call: Any) -> Any:
    """Run one live call; on a rate limit wait and try again (at most twice)."""
    for wait in (*RATE_LIMIT_WAITS, None):
        try:
            return call()
        except Exception as exc:  # noqa: BLE001 (report and move on)
            if wait is not None and "429" in str(exc) + str(exc.__cause__):
                print(f"  {label}: rate limited, waiting {wait:.0f} s", flush=True)
                time.sleep(wait)
                continue
            print(f"  ✘ {label}: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
            return None
    return None


class Budget:
    """Counts live calls and stops at --max-calls."""

    def __init__(self, limit: int) -> None:
        self.limit, self.used = limit, 0

    def take(self) -> bool:
        """True if one more call is allowed (and counts it)."""
        if self.used >= self.limit:
            print(f"Stopping: reached --max-calls {self.limit}.")
            return False
        self.used += 1
        return True


class SavingVision:
    """A VisionModel that asks live Gemini and saves the reply as a recording."""

    def __init__(self, live: mm.GeminiVisionModel, folder: Path, file: str) -> None:
        self.live, self.folder, self.file, self.model = live, folder, file, live.model

    def generate(self, contents: Any, *, schema: Any, image_sha256: str) -> mm.ModelReply:
        """Call Gemini, write data/recordings/vision/<sha[:24]>.json, return the reply."""
        reply = self.live.generate(contents, schema=schema, image_sha256=image_sha256)
        self.folder.mkdir(parents=True, exist_ok=True)
        record = {
            "key": image_sha256[: mm.KEY_LENGTH],
            "model": self.model,
            "file": self.file,
            "sha256": image_sha256,
            "recordedAt": now(),
            "response": {
                "content": reply.text,
                "usage": {"input_tokens": reply.input_tokens, "output_tokens": reply.output_tokens},
            },
        }
        path = self.folder / f"{record['key']}.json"
        path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        return reply


def record_vision(settings: Settings, data_dir: Path, budget: Budget, overwrite: bool) -> None:
    """One live call per rack image without a recording."""
    labels = json.loads((data_dir / "images" / "labels.json").read_text(encoding="utf-8"))
    folder = data_dir / "recordings" / "vision"
    live = mm.GeminiVisionModel(
        mm.gemini_client(settings), settings.vision_model, settings.vision_max_output_tokens
    )
    for row in labels["images"]:
        exists = (folder / f"{row['sha256'][: mm.KEY_LENGTH]}.json").is_file()
        if exists and not overwrite:
            print(f"  exists   {row['file']}")
            continue
        if not budget.take():
            return
        img = prepare_image(
            (data_dir / "images" / row["file"]).read_bytes(), settings.image_max_side
        )
        saver = SavingVision(live, folder, row["file"])
        result = patiently(
            row["file"],
            lambda img=img, saver=saver: check_rack(
                img, saver, min_confidence=settings.vision_min_confidence
            ),
        )
        if result is not None:
            expected = row["expected"]["verdict"]
            mark = "✔" if result.verdict == expected else "≠"
            print(
                f"  {mark} {row['file']}: {result.verdict} ({result.confidence:.2f}), "
                f"expected {expected}; findings: {[f.component for f in result.findings]}"
            )
        time.sleep(PAUSE_SECONDS)
    _ = RackCheckAnswer  # the schema the recordings answer


def record_stt(settings: Settings, data_dir: Path, budget: Budget, overwrite: bool) -> None:
    """One live call per clip; the transcript goes into transcripts.json."""
    path = data_dir / "audio" / "transcripts.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    live = mm.GeminiSpeechToText(
        mm.gemini_client(settings), settings.stt_model, settings.stt_max_output_tokens
    )
    for clip in doc["clips"]:
        if "recorded" in clip and not overwrite:
            print(f"  exists   {clip['id']}: {clip['recorded']['transcript']}")
            continue
        if not budget.take():
            break
        wav = (data_dir / "audio" / clip["file"]).read_bytes()
        transcribe(wav, mm.FakeSpeechToText())  # the same format check the app does
        reply = patiently(clip["id"], lambda wav=wav: live.transcribe(wav))
        if reply is not None:
            clip["recorded"] = {
                "model": settings.stt_model,
                "transcript": " ".join(reply.text.split()),
                "usage": {"input_tokens": reply.input_tokens, "output_tokens": reply.output_tokens},
                "recordedAt": now(),
            }
            print(f"  ✔ {clip['id']}: {clip['recorded']['transcript']}")
            path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        time.sleep(PAUSE_SECONDS)


def voice_requests(data_dir: Path) -> list[tuple[str, DiagnosisRequest | None]]:
    """(clip id, the request the voice WebSocket would send) for every recorded clip."""
    from app.models.multimodal import Transcript

    doc = json.loads((data_dir / "audio" / "transcripts.json").read_text(encoding="utf-8"))
    out: list[tuple[str, DiagnosisRequest | None]] = []
    for clip in doc["clips"]:
        if "recorded" not in clip:
            continue
        heard = Transcript(
            text=clip["recorded"]["transcript"], duration_seconds=0, sha256="", model="",
            provider="recorded",
        )  # fmt: skip
        question = question_from(heard)
        request = None
        if question is not None:
            request = DiagnosisRequest(model=clip["model"], question=question)
        out.append((clip["id"], request))
    return out


def record_rag(settings: Settings, data_dir: Path, budget: Budget, overwrite: bool) -> None:
    """The /diagnose answer for every recorded transcript (only missing prompts cost a call)."""
    recorder = RecordedChatModel(
        model_name=settings.llm_model,
        recordings_dir=recordings_dir(settings),
        fallback=build_fake_llm(settings),
        live=build_gemini_chat(settings),
        overwrite=overwrite,
    )
    with connect(settings.database_url) as conn:
        init_schema(conn)
        for clip_id, request in voice_requests(data_dir):
            if request is None:
                print(f"  skip     {clip_id}: nothing usable was heard")
                continue
            if budget.used >= budget.limit:
                print(f"Stopping: reached --max-calls {budget.limit}.")
                break
            recorder.label = f"voice-{clip_id}"
            before = recorder.live_calls
            response = patiently(
                clip_id, lambda r=request: diagnose_with(conn, settings, r, llm=recorder)
            )
            live = recorder.live_calls - before
            budget.used += live
            if response is not None:
                print(
                    f"  {'recorded' if live else 'exists  '} {clip_id}: {response.status} "
                    f"steps={len(response.steps)} warnings={response.warnings}"
                )
            if live:
                time.sleep(PAUSE_SECONDS)


def tts_texts(settings: Settings, data_dir: Path) -> list[tuple[str, str]]:
    """(label, text) to speak: each voice answer's summary (replayed) and the fallback line."""
    replay = settings.model_copy(update={"llm_provider": "recorded"})
    texts: list[tuple[str, str]] = []
    with connect(settings.database_url) as conn:
        for clip_id, request in voice_requests(data_dir):
            answer = diagnose_with(conn, replay, request) if request else None
            if answer is not None and any(w.startswith("recording-miss") for w in answer.warnings):
                print(f"  skip     {clip_id}: its answer is not recorded yet (run --step rag)")
                continue
            texts.append((clip_id, speech_text(answer)))
    texts.append(("nothing-heard", NOTHING_HEARD))
    unique: dict[str, str] = {}
    for label, text in texts:
        spoken = " ".join(text.split()[: settings.tts_max_words])  # what speak() sends
        unique.setdefault(spoken, label)
    return [(label, text) for text, label in unique.items()]


def record_tts(
    settings: Settings, data_dir: Path, budget: Budget, overwrite: bool, only: set[str]
) -> None:
    """One live call per distinct sentence; WAVs + index.json in data/recordings/tts."""
    folder = data_dir / "recordings" / "tts"
    folder.mkdir(parents=True, exist_ok=True)
    index_path = folder / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {"items": []}
    known = {item["key"] for item in index["items"]}
    live = mm.GeminiTextToSpeech(
        mm.gemini_client(settings, api_version="v1beta"), settings.tts_model, settings.tts_voice
    )
    for label, text in tts_texts(settings, data_dir):
        if only and label not in only:
            continue
        key = mm.speech_key(settings.tts_model, settings.tts_voice, text)
        if key in known and not overwrite:
            print(f"  exists   {label}")
            continue
        if not budget.take():
            break
        audio = patiently(label, lambda text=text: live.synthesize(text))
        if audio is not None:
            (folder / f"{key}.wav").write_bytes(audio.wav)
            index["items"] = [i for i in index["items"] if i["key"] != key]
            index["items"].append({
                "key": key, "label": label, "model": settings.tts_model,
                "voice": settings.tts_voice, "text": text, "file": f"{key}.wav",
                "bytes": len(audio.wav), "recordedAt": now(),
            })  # fmt: skip
            index_path.write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
            print(f"  ✔ {label}: {len(audio.wav)} bytes")
        time.sleep(PAUSE_SECONDS)


def record_ports(settings: Settings, data_dir: Path, budget: Budget, overwrite: bool) -> None:
    """Capstone: one live call per rack image whose model has a wiring spec.

    The images are the rehearsal photos (images/labels.json) and Day 5 v2's rack test set
    (eval/rack_photos.json: the same four, plus the harder ones), each recorded once.
    """
    labels = json.loads((data_dir / "images" / "labels.json").read_text(encoding="utf-8"))
    test_set = data_dir / "eval" / "rack_photos.json"
    if test_set.is_file():
        known = {row["sha256"] for row in labels["images"]}
        extra = json.loads(test_set.read_text(encoding="utf-8"))["photos"]
        labels["images"] += [row for row in extra if row["sha256"] not in known]
    specs = load_wiring_specs(data_dir)
    folder = data_dir / "recordings" / "ports"
    live = mm.GeminiVisionModel(
        mm.gemini_client(settings),
        settings.vision_model,
        settings.ports_max_output_tokens,
        PORTS_RESOLUTION,
    )
    for row in labels["images"]:
        spec = specs.get(row["model"])
        if spec is None:
            continue
        prompt = ports_prompt(spec)
        key = observation_key(live.model, prompt, row["sha256"])
        if (folder / f"{key}.json").is_file() and not overwrite:
            print(f"  exists   {row['file']}")
            continue
        if not budget.take():
            return
        img = prepare_image(
            (data_dir / "images" / row["file"]).read_bytes(), settings.image_max_side
        )
        reply = patiently(
            row["file"],
            lambda img=img, prompt=prompt: live.generate(
                [to_inline_part(img), prompt], schema=PortObservations, image_sha256=img.sha256
            ),
        )
        if reply is not None:
            record = {
                "key": key,
                "model": live.model,
                "file": row["file"],
                "sha256": row["sha256"],
                "prompt": prompt,
                "recordedAt": now(),
                "response": {
                    "content": reply.text,
                    "usage": {
                        "input_tokens": reply.input_tokens,
                        "output_tokens": reply.output_tokens,
                    },
                },
            }
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{key}.json").write_text(json.dumps(record, indent=2) + "\n", "utf-8")
            print(f"  ✔ {row['file']}: {reply.input_tokens}/{reply.output_tokens} tokens")
            print(f"    {reply.text}")
        time.sleep(PAUSE_SECONDS)


# record_tts takes an extra `only` argument, so the shared type is Callable[..., Any].
STEPS: dict[str, Callable[..., Any]] = {
    "ports": record_ports,
    "vision": record_vision,
    "stt": record_stt,
    "rag": record_rag,
    "tts": record_tts,
}


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Record Day 4 Gemini answers (trainer only).")
    parser.add_argument("--step", choices=sorted(STEPS), required=True)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--max-calls", type=int, default=12)
    parser.add_argument("--only", default="", help="tts: comma-separated labels (clip ids)")
    parser.add_argument("--list", action="store_true", help="tts: print the sentences, no calls")
    args = parser.parse_args(argv)
    settings = get_settings().model_copy(update={"llm_provider": "gemini"})
    configure_tls(settings)
    data_dir = find_data_dir(settings)
    budget = Budget(args.max_calls)
    if args.step == "tts" and args.list:
        for label, text in tts_texts(settings, data_dir):
            print(f"  {label}: ({len(text.split())} words) {text}")
        return 0
    if args.step == "tts":
        only = {name.strip() for name in args.only.split(",") if name.strip()}
        record_tts(settings, data_dir, budget, args.overwrite, only)
    else:
        STEPS[args.step](settings, data_dir, budget, args.overwrite)
    print(f"\nLive Gemini calls in this run (budget count): {budget.used}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
