"""Given code for Class 4: model modes, recordings, data and the cache wiring (no lab marker).

These pass before you start: they show how fake, recorded and gemini modes behave.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import wave
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.errors import MultimodalUnavailableError
from app.models.multimodal import RackCheckAnswer
from app.services.audio import tone_wav, wav_info, wav_pcm
from app.services.multimodal import (
    TTS_MISS_WARNING,
    UNRECOGNIZED,
    audio_to_wav,
    build_speech_to_text,
    build_text_to_speech,
    build_vision_model,
    speech_key,
    to_sdk_part,
)
from app.services.recordings import RECORDING_MISS_WARNING


def test_class4_settings_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in [key for key in os.environ if key.startswith("FIELDASSIST_")]:
        monkeypatch.delenv(name)
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    assert settings.redis_url == "redis://localhost:6379/0" and settings.cache_enabled
    assert settings.cache_semantic_threshold == 0.12 and settings.cache_ttl_seconds == 3600
    assert settings.tenant_header == "X-Tenant-ID" and settings.image_max_side == 1024
    assert settings.tts_model == "gemini-3.8-flash-lite-tts" and settings.tts_max_words == 40
    assert settings.vision_model == settings.stt_model == "gemini-3.5-flash-lite"


def test_shipped_images_match_their_labels(course_data_dir: Path) -> None:
    labels = json.loads((course_data_dir / "images" / "labels.json").read_text())["images"]
    verdicts = sorted(row["expected"]["verdict"] for row in labels)
    assert verdicts == ["cannot_tell", "miswired", "miswired", "miswired", "ok", "ok"]
    for row in labels:
        data = (course_data_dir / "images" / row["file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row["sha256"], f"{row['file']} changed"


def test_shipped_clips_are_16k_mono_pcm16_with_recorded_transcripts(course_data_dir: Path) -> None:
    clips = json.loads((course_data_dir / "audio" / "transcripts.json").read_text())["clips"]
    assert len(clips) == 6 and {"noisy", "out_of_scope"} <= {clip["kind"] for clip in clips}
    for clip in clips:
        wav = (course_data_dir / "audio" / clip["file"]).read_bytes()
        info = wav_info(wav)
        assert (info.sample_rate, info.channels, info.sample_width) == (16_000, 1, 2)
        assert 2.0 <= info.duration_seconds <= 8.0, clip["file"]
        assert hashlib.sha256(wav_pcm(wav)).hexdigest() == clip["pcmSha256"]
        assert clip["recorded"]["transcript"], f"{clip['id']} has no recorded transcript"


def test_vision_modes_fake_and_recorded(settings: Settings, course_data_dir: Path) -> None:
    labels = json.loads((course_data_dir / "images" / "labels.json").read_text())["images"]
    fake = build_vision_model(settings.model_copy(update={"llm_provider": "fake"}))
    recorded = build_vision_model(settings)
    for row in labels:
        reply = recorded.generate([], schema=RackCheckAnswer, image_sha256=row["sha256"])
        assert reply.provider == "recorded" and not reply.warnings, f"{row['file']}: no recording"
        answer = json.loads(
            fake.generate([], schema=RackCheckAnswer, image_sha256=row["sha256"]).text
        )
        assert answer["verdict"] == row["expected"]["verdict"]
    unknown = recorded.generate([], schema=RackCheckAnswer, image_sha256="0" * 64)
    assert json.loads(unknown.text)["verdict"] == "cannot_tell"
    assert unknown.warnings == [RECORDING_MISS_WARNING]


def test_speech_to_text_modes(settings: Settings, course_data_dir: Path) -> None:
    clip = json.loads((course_data_dir / "audio" / "transcripts.json").read_text())["clips"][1]
    wav = (course_data_dir / "audio" / clip["file"]).read_bytes()
    recorded = build_speech_to_text(settings).transcribe(wav)
    assert recorded.provider == "recorded" and recorded.text == clip["recorded"]["transcript"]
    miss = build_speech_to_text(settings).transcribe(tone_wav(1.0))
    assert miss.text == UNRECOGNIZED and miss.warnings == [RECORDING_MISS_WARNING]
    fake = build_speech_to_text(settings.model_copy(update={"llm_provider": "fake"}))
    assert fake.transcribe(wav).text == UNRECOGNIZED


def test_text_to_speech_modes(settings: Settings, course_data_dir: Path) -> None:
    index = json.loads((course_data_dir / "recordings" / "tts" / "index.json").read_text())
    item = index["items"][0]
    assert item["key"] == speech_key(item["model"], item["voice"], item["text"])
    recorded = build_text_to_speech(settings).synthesize(item["text"])
    assert recorded.provider == "recorded" and recorded.wav[:4] == b"RIFF"
    miss = build_text_to_speech(settings).synthesize("Something nobody recorded.")
    assert miss.provider == "fake" and miss.warnings == [TTS_MISS_WARNING]
    assert wav_info(miss.wav).sample_rate == 16_000, "The fake tone is a 16 kHz WAV"


def test_gemini_mode_without_a_key_is_a_clear_503_error(settings: Settings) -> None:
    live = settings.model_copy(update={"llm_provider": "gemini", "google_api_key": None})
    for build in (build_vision_model, build_speech_to_text, build_text_to_speech):
        with pytest.raises(MultimodalUnavailableError, match="No Gemini key"):
            build(live)


def test_tts_audio_in_raw_l16_gets_a_wav_header() -> None:
    pcm = b"\x01\x00" * 2400
    wav = audio_to_wav(pcm, "audio/L16;codec=pcm;rate=24000")
    with wave.open(io.BytesIO(wav)) as reader:
        assert reader.getframerate() == 24_000 and reader.readframes(2400) == pcm
    assert audio_to_wav(wav, "audio/wav") == wav, "A WAV stays as it is"


def test_inline_parts_become_sdk_parts_with_raw_bytes() -> None:
    raw = b"\xff\xd8\xff fake jpeg"
    for data in (raw, base64.b64encode(raw).decode()):
        part = to_sdk_part({"inline_data": {"mime_type": "image/jpeg", "data": data}})
        assert part.inline_data.data == raw and part.inline_data.mime_type == "image/jpeg"
    assert to_sdk_part("a prompt") == "a prompt"


def test_diagnose_says_bypass_when_the_cache_is_off(client: TestClient) -> None:
    from app.rag.pipeline import build_rag_chain
    from app.services.fake_llm import FakeDiagnosisLLM
    from app.services.rag import DiagnosisPipeline, get_diagnosis_pipeline
    from tests.fakes import StaticRetriever, fan_docs

    llm = FakeDiagnosisLLM(abstain_score_threshold=0.5)
    pipeline = DiagnosisPipeline(
        chain=build_rag_chain(StaticRetriever.build(fan_docs()), llm),
        llm=llm,
        settings=Settings(_env_file=None),  # type: ignore[call-arg]
    )
    client.app.dependency_overrides[get_diagnosis_pipeline] = lambda: pipeline  # type: ignore[attr-defined]
    response = client.post("/api/v1/diagnose", json={"model": "RX-200", "question": "Fan stopped?"})
    assert response.status_code == 200, response.text
    assert response.headers["X-Cache"] == "bypass", "The test settings switch the cache off"
    assert response.json()["usage"]["cached"] is False


def test_webrtc_demo_page_is_served(client: TestClient) -> None:
    response = client.get("/webrtc")
    assert response.status_code == 200 and "RTCPeerConnection" in response.text


# ---- An old Redis (no vector search) turns the cache off, loudly ----

OLD_REDIS_CHECK = "fail: Redis 7.2.5 lacks vector search, use make redis-up"


class OldRedis:
    """Stands in for Redis 7.2 (e.g. Homebrew's): it answers PING, but has no FT.* commands."""

    def execute_command(self, *args: Any) -> Any:
        import redis

        raise redis.ResponseError(f"unknown command '{args[0]}'")

    def info(self, section: str | None = None) -> dict[str, str]:
        return {"redis_version": "7.2.5"}

    def ping(self) -> bool:
        return True

    def close(self) -> None:
        pass


@pytest.fixture
def old_redis(monkeypatch: pytest.MonkeyPatch, settings: Settings) -> tuple[Settings, list[str]]:
    """Cache on, every Redis connection is an OldRedis; returns (settings, logged warnings)."""
    from app.services import cache

    for name in ("_clients", "_down_until", "_problems"):
        monkeypatch.setattr(cache, name, {})  # forget clients of earlier tests
    monkeypatch.setattr(cache.redis.Redis, "from_url", lambda *args, **kwargs: OldRedis())
    warnings: list[str] = []
    monkeypatch.setattr(cache.logger, "warning", warnings.append)
    return settings.model_copy(update={"cache_enabled": True}), warnings


def test_an_old_redis_turns_the_cache_off_with_one_clear_warning(old_redis: Any) -> None:
    from app.services import cache

    on, warnings = old_redis
    assert cache.redis_client(on) is None, "Redis 7 can't hold the cache: no client"
    cache._down_until.clear()  # 15 s later: the app tries again
    assert cache.redis_client(on) is None
    assert len(warnings) == 1, f"Expected ONE warning, not one per try: {warnings}"
    assert "Redis 7.2.5 lacks vector search" in warnings[0] and "make redis-up" in warnings[0]
    assert cache.cache_check(on) == OLD_REDIS_CHECK


def ready_app_with_cache_on(on: Settings) -> TestClient:
    """A TestClient whose database ping always succeeds (no Postgres needed)."""
    from app.api.health import get_db_ping
    from app.config import get_settings
    from app.main import create_app
    from app.services.acl_client import get_acl_client
    from tests.fakes import FakeAclClient

    application = create_app(on)
    application.dependency_overrides[get_settings] = lambda: on
    application.dependency_overrides[get_acl_client] = FakeAclClient
    application.dependency_overrides[get_db_ping] = lambda: lambda url: True
    return TestClient(application)


def test_health_ready_reports_an_old_redis_but_stays_ready(old_redis: Any) -> None:
    on, warnings = old_redis
    with ready_app_with_cache_on(on) as client:  # startup checks Redis once: one warning
        assert len(warnings) == 1, "The startup check should log the problem right away"
        response = client.get("/health/ready")
    assert response.status_code == 200, "The cache is optional: no Redis is not 'unready'"
    assert response.json() == {
        "status": "ok",
        "checks": {"acl": "skipped", "db": "ok", "cache": OLD_REDIS_CHECK},
    }


def test_diagnose_with_an_old_redis_says_bypass(old_redis: Any) -> None:
    from app.rag.pipeline import build_rag_chain
    from app.services.fake_llm import FakeDiagnosisLLM
    from app.services.rag import DiagnosisPipeline, get_diagnosis_pipeline
    from tests.fakes import StaticRetriever, fan_docs

    on, _ = old_redis
    llm = FakeDiagnosisLLM(abstain_score_threshold=0.5)
    pipeline = DiagnosisPipeline(
        chain=build_rag_chain(StaticRetriever.build(fan_docs()), llm), llm=llm, settings=on
    )
    with ready_app_with_cache_on(on) as client:
        client.app.dependency_overrides[get_diagnosis_pipeline] = lambda: pipeline  # type: ignore[attr-defined]
        response = client.post(
            "/api/v1/diagnose", json={"model": "RX-200", "question": "Fan stopped?"}
        )
    assert response.status_code == 200, response.text
    assert response.headers["X-Cache"] == "bypass", "Redis 7 has no vector search: bypass"


@pytest.mark.redis
def test_health_ready_says_cache_ok_with_redis_8(redis_url: str, settings: Settings) -> None:
    from app.services import cache

    on = settings.model_copy(update={"cache_enabled": True, "redis_url": redis_url})
    assert cache.cache_check(on) == "ok"
