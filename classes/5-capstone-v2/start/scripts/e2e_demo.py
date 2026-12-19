"""The end-to-end scenario: one technician's visit, through the whole assistant.

Usage (after `make e2e-up`):  make e2e-demo        (or: uv run python -m scripts.e2e_demo)

1. The API, database and Redis cache are ready (and the mock C# ACL, with ACL=mock).
2. Submit an inspection: priority computed, work order registered (with the built-in fake
   of the C# ACL, or the real mock); the same Idempotency-Key again gives the same work order.
3. Rack photo: the vision check finds the receive coax on the wrong jack.
4. Voice question over the WebSocket: transcript, a cited answer, and a spoken answer.
5. An unsupported question (a part price) is declined, not guessed.
6. The same voice question again is a cache hit (0 tokens), and so is the typed version.
7. Verify one connection: Rx matches the wiring spec on rack-01, not on rack-03.

It prints a ✔/✘ checklist and exits 1 if anything is ✘. Each run uses a new tenant id,
so the first voice question is always a cache miss.

With --live (`make e2e-demo LLM=gemini`, after `make e2e-up LLM=gemini`) the same 19 checks
run against the live model. They check behaviour, not recorded values: "answered by gemini",
and a real spoken answer instead of one of the recorded WAV files. The wording changes from
run to run; the checks shouldn't.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import re
import time
import uuid
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
from websockets.sync.client import connect

from app.config import get_settings
from app.paths import find_data_dir
from tests.fakes import valid_inspection

FRAME_BYTES = 32_000  # 1 s of 16 kHz mono PCM16, like a phone app would send
RACK_PHOTO = "rack-02-slr5500-rx-on-ref.jpg"
CONNECTION_PHOTOS = ("rack-01-slr5500-ok.jpg", "rack-03-slr5500-rx-empty.jpg")
ANSWERABLE_CLIP = "q01-fan-seated"
DECLINE_CLIP = "q06-price-out-of-scope"
TYPED_QUESTION = (  # golden g01: the typed version of what q01 says out loud
    "I'm fitting a new fan module in the repeater. How do I know it is seated properly?"
)


@dataclass
class Checklist:
    """✔/✘ lines, printed as they happen."""

    results: list[bool] = field(default_factory=list)

    def check(self, ok: object, text: str, detail: str = "") -> bool:
        """Record and print one check: `ok` is anything truthy (a bool, a match, a list)."""
        self.results.append(bool(ok))
        suffix = f"  ({detail})" if detail and not ok else ""
        print(f"  {'✔' if ok else '✘'} {text}{suffix}")
        return bool(ok)

    def section(self, title: str) -> None:
        """A heading for the next checks."""
        print(f"\n{title}")


@dataclass
class Scenario:
    """Where the assistant runs and what this run is called."""

    server: str
    data_dir: Path
    live: bool = False
    run_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])

    @property
    def provider(self) -> str:
        """Who should answer: the live model, or the recordings."""
        return "gemini" if self.live else "recorded"

    @property
    def tenant(self) -> str:
        """A fresh tenant per run, so cache hits are only the ones this run created."""
        return f"e2e-{self.run_id}"

    @property
    def ws_server(self) -> str:
        """The same server, as a WebSocket URL."""
        return re.sub(r"^http", "ws", self.server)


def ask_by_voice(scenario: Scenario, clip_id: str, *, tts: bool) -> dict[str, Any]:
    """Stream one clip from data/audio over the voice WebSocket; return the answer message."""
    clips = json.loads((scenario.data_dir / "audio" / "transcripts.json").read_text())["clips"]
    clip = next(c for c in clips if c["id"] == clip_id)
    with wave.open(str(scenario.data_dir / "audio" / clip["file"])) as reader:
        pcm = reader.readframes(reader.getnframes())
    url = (
        f"{scenario.ws_server}/ws/v1/inspections/{uuid.uuid4()}/voice"
        f"?model={clip['model']}&tts={'true' if tts else 'false'}"
    )
    headers = {"X-Tenant-ID": scenario.tenant}
    with connect(url, max_size=None, additional_headers=headers, open_timeout=10) as ws:
        for start in range(0, len(pcm), FRAME_BYTES):
            ws.send(pcm[start : start + FRAME_BYTES])
            ws.recv(timeout=10)  # the ack
        ws.send(json.dumps({"type": "end"}))
        ws.recv(timeout=10)  # {"type": "complete", ...}
        return json.loads(ws.recv(timeout=60))


def recorded_voices(data_dir: Path) -> set[str]:
    """sha256 of every recorded spoken answer (data/recordings/tts/*.wav)."""
    folder = data_dir / "recordings" / "tts"
    return {hashlib.sha256(path.read_bytes()).hexdigest() for path in folder.glob("*.wav")}


def wav_seconds(data: bytes) -> float:
    """The length of a WAV file, in seconds."""
    with wave.open(io.BytesIO(data)) as reader:
        return reader.getnframes() / reader.getframerate()


def step_ready(http: httpx.Client, todo: Checklist) -> str | None:
    """1. GET /health/ready: the API, the database and the Redis cache answer.

    Returns where work orders go: "the C# ACL" (ACL=mock) or "the built-in fake ACL".
    """
    todo.section("1. The assistant is up")
    response = http.get("/health/ready")
    checks = response.json().get("checks", {}) if response.status_code <= 503 else {}
    # acl is "ok" when the real mock C# ACL answers, "skipped" with the built-in fake.
    ok = todo.check(
        response.status_code == 200
        and checks.get("acl") in ("ok", "skipped")
        and (checks.get("db"), checks.get("cache")) == ("ok", "ok"),
        f"GET /health/ready: {response.status_code}, checks {checks}",
        "start the stack with `make e2e-up`",
    )
    if not ok:
        return None
    return "the C# ACL" if checks.get("acl") == "ok" else "the built-in fake ACL"


def step_inspection(
    http: httpx.Client, scenario: Scenario, acl: str, todo: Checklist
) -> str | None:
    """2. Submit an inspection; a work order is registered (idempotently)."""
    todo.section(f"2. Submit an inspection (work order from {acl})")
    body = valid_inspection(severity="high", symptoms=["Fan alarm", "Tx power low"])
    headers = {"Idempotency-Key": f"e2e-{scenario.run_id}", "X-Correlation-ID": scenario.tenant}
    first = http.post("/api/v1/inspections", json=body, headers=headers)
    created = first.json()
    ok = todo.check(
        first.status_code == 201 and re.fullmatch(r"WO-\d{6}", created.get("workOrderId", "")),
        f"POST /api/v1/inspections: {first.status_code}, work order "
        f"{created.get('workOrderId')}, priority {created.get('priority')}",
        first.text[:200],
    )
    todo.check(created.get("priority") == "P2", "high severity gives priority P2")
    todo.check(
        first.headers.get("X-Correlation-ID") == scenario.tenant,
        f"the correlation id {scenario.tenant} comes back in the response header",
    )
    again = http.post("/api/v1/inspections", json=body, headers=headers).json()
    todo.check(
        (again.get("inspectionId"), again.get("workOrderId"))
        == (created.get("inspectionId"), created.get("workOrderId")),
        "the same Idempotency-Key again gives the same inspection and work order",
    )
    return created.get("inspectionId") if ok else None


def step_rack_photo(http: httpx.Client, scenario: Scenario, inspection_id: str, todo: Checklist):
    """3. The rack photo: the vision check spots the receive coax on the wrong jack."""
    todo.section(f"3. Rack photo ({RACK_PHOTO})")
    photo = scenario.data_dir / "images" / RACK_PHOTO
    response = http.post(
        f"/api/v1/inspections/{inspection_id}/rack-check",
        files={"file": (photo.name, photo.read_bytes(), "image/jpeg")},
    )
    body = response.json()
    findings = [f"{f['component']}: {f['issue']}" for f in body.get("findings", [])]
    todo.check(
        response.status_code == 200 and body.get("verdict") == "miswired" and findings,
        f"verdict {body.get('verdict')} at confidence {body.get('confidence')}: "
        f"{findings[0] if findings else 'no findings'}",
        response.text[:200],
    )
    todo.check(body.get("provider") == scenario.provider, f"answered by: {body.get('provider')}")


def step_voice(scenario: Scenario, todo: Checklist) -> dict[str, Any] | None:
    """4. A spoken question: transcript, cited answer, spoken answer, cache miss."""
    todo.section(f"4. Voice question over the WebSocket ({ANSWERABLE_CLIP}, with speech)")
    started = time.perf_counter()
    reply = ask_by_voice(scenario, ANSWERABLE_CLIP, tts=True)
    ms = (time.perf_counter() - started) * 1000
    if not todo.check(reply.get("type") == "answer", "the voice WebSocket answered", str(reply)):
        return None
    transcript, answer = reply["transcript"], reply.get("answer") or {}
    todo.check(
        transcript["provider"] == scenario.provider,
        f'heard: "{transcript["text"]}" [{transcript["provider"]}]',
    )
    known = {c["chunkId"] for c in answer.get("citations", [])}
    cited = [chunk for step in answer.get("steps", []) for chunk in step["citations"]]
    todo.check(
        answer.get("status") == "answered" and cited and set(cited) <= known,
        f"a cited answer: {len(answer.get('steps', []))} step(s) citing {sorted(set(cited))}",
        f"{answer.get('status')}, warnings {answer.get('warnings')}",
    )
    todo.check(
        answer.get("provider") == scenario.provider
        and not any("recording-miss" in w for w in answer.get("warnings", [])),
        f"answered by: {answer.get('provider')} "
        f"({'the live model' if scenario.live else 'a replayed Gemini answer'})",
    )
    audio = base64.b64decode(reply.get("audioBase64") or "")
    is_wav = audio[:4] == b"RIFF"
    seconds = wav_seconds(audio) if is_wav else 0.0
    if scenario.live:
        todo.check(is_wav and seconds > 0.5, f"a spoken answer: {len(audio)} bytes, "
                   f"{seconds:.1f} s of live Gemini speech")  # fmt: skip
    else:
        todo.check(
            is_wav and hashlib.sha256(audio).hexdigest() in recorded_voices(scenario.data_dir),
            f"a spoken answer: {len(audio)} bytes, {seconds:.1f} s of recorded Gemini speech",
        )
    todo.check(reply.get("cache") == "miss", f"first time: X-Cache {reply.get('cache')}")
    print(f"     (round trip {ms:.0f} ms)")
    return answer


def step_decline(scenario: Scenario, todo: Checklist) -> None:
    """5. A question the manuals don't cover is declined."""
    todo.section(f"5. An unsupported question ({DECLINE_CLIP})")
    reply = ask_by_voice(scenario, DECLINE_CLIP, tts=False)
    answer = reply.get("answer") or {}
    todo.check(
        answer.get("status") == "insufficient_evidence" and not answer.get("steps"),
        f'"{reply.get("transcript", {}).get("text")}" -> {answer.get("status")}, no steps',
        str(answer)[:200],
    )


def step_repeat(http: httpx.Client, scenario: Scenario, first: dict[str, Any], todo: Checklist):
    """6. Ask again: by voice (an exact hit) and typed (a semantic hit). No tokens spent."""
    todo.section("6. Ask again: served from the cache")
    started = time.perf_counter()
    reply = ask_by_voice(scenario, ANSWERABLE_CLIP, tts=False)
    ms = (time.perf_counter() - started) * 1000
    answer = reply.get("answer") or {}
    usage = answer.get("usage", {})
    todo.check(
        reply.get("cache", "").startswith("hit-") and usage.get("cached") is True,
        f"the same voice question: X-Cache {reply.get('cache')}, {usage.get('inputTokens')} "
        f"input tokens, {ms:.0f} ms",
    )
    todo.check(answer.get("steps") == first.get("steps"), "the same steps as the first answer")
    typed = http.post(
        "/api/v1/diagnose",
        json={"model": "SLR5500", "question": TYPED_QUESTION},
        headers={"X-Tenant-ID": scenario.tenant},
    )
    todo.check(
        typed.status_code == 200 and typed.headers.get("X-Cache") == "hit-semantic",
        f"the typed question: X-Cache {typed.headers.get('X-Cache')}, distance "
        f"{typed.headers.get('X-Cache-Distance')}, "
        f"saved {typed.headers.get('X-Cache-Saved-Tokens')} tokens",
        typed.text[:200],
    )


def verify_rx(http: httpx.Client, scenario: Scenario, photo: str) -> dict[str, Any]:
    """POST one photo to verify-connection for the SLR 5500's Rx port."""
    path = scenario.data_dir / "images" / photo
    response = http.post(
        f"/api/v1/inspections/{uuid.uuid4()}/verify-connection",
        files={"file": (path.name, path.read_bytes(), "image/jpeg")},
        data={"model": "SLR5500", "port": "Rx"},
    )
    return {"status": response.status_code, **response.json()}


def step_connection(http: httpx.Client, scenario: Scenario, todo: Checklist) -> None:
    """7. The capstone feature: the model says what it sees, Python compares with the spec."""
    todo.section("7. Verify one connection (Rx against the SLR 5500 wiring spec)")
    good = verify_rx(http, scenario, CONNECTION_PHOTOS[0])
    todo.check(
        good["status"] == 200
        and good.get("verdict") == "match"
        and good.get("citation", {}).get("id") == "slr5500-wiring-v1.0#rx",
        f"rack-01: {good.get('verdict')}: {good.get('reason')} "
        f"[{good.get('citation', {}).get('id')}]",
        str(good)[:200],
    )
    bad = verify_rx(http, scenario, CONNECTION_PHOTOS[1])
    box = bad.get("box") or {}
    todo.check(
        bad["status"] == 200
        and bad.get("verdict") == "possible_mismatch"
        and bad.get("observed") == "nothing"
        and bad.get("provider") == scenario.provider
        and bool(box),
        f"rack-03: {bad.get('verdict')}: sees {bad.get('observed')}, port boxed at "
        f"({box.get('x')}, {box.get('y')}) [{bad.get('provider')}]",
        str(bad)[:200],
    )


def main() -> int:
    """Run the scenario; exit 0 only if every check is ✔."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--server", default="http://localhost:8000")
    parser.add_argument("--live", action="store_true", help="the stack runs on the live model")
    args = parser.parse_args()
    scenario = Scenario(
        server=args.server.rstrip("/"), data_dir=find_data_dir(get_settings()), live=args.live
    )
    todo = Checklist()
    mode = "live model" if scenario.live else "recordings"
    print(f"End-to-end run {scenario.run_id} against {scenario.server} ({mode})")
    try:
        with httpx.Client(base_url=scenario.server, timeout=60) as http:
            acl = step_ready(http, todo)
            if acl:
                inspection_id = step_inspection(http, scenario, acl, todo)
                if inspection_id:
                    step_rack_photo(http, scenario, inspection_id, todo)
                first = step_voice(scenario, todo)
                step_decline(scenario, todo)
                if first:
                    step_repeat(http, scenario, first, todo)
                step_connection(http, scenario, todo)
    except (httpx.HTTPError, OSError) as exc:
        todo.check(False, f"could not talk to {scenario.server}", f"{type(exc).__name__}: {exc}")
    passed = sum(todo.results)
    mark = "✔" if all(todo.results) else "✘"
    print(f"\n{mark} {passed}/{len(todo.results)} checks passed")
    return 0 if todo.results and all(todo.results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
