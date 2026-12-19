"""Speech in: Sarvam STT, Groq Whisper fallback, FakeSTT and the speech ladder.

No network (invariant 6): every HTTP call goes to an httpx.MockTransport. Checks the Sarvam form
fields (saaras:v4, mode, te-IN, keyterms as one JSON-array field, plain audio/webm), HTTP 402 =
credits empty, the local 30 s limit, Whisper's form fields, the fallback order and cooldowns.
"""

from __future__ import annotations

import dataclasses
import io
import json
import struct
import wave
from typing import Any

import httpx
import pytest

from app.config import Settings, get_settings
from app.data import load_family
from app.health import HEALTH
from app.speech.base import (
    AudioTooLong,
    SarvamCreditsEmpty,
    SttUnavailable,
    audio_seconds,
    check_length,
    plain_mime,
)
from app.speech.fake import FakeSTT
from app.speech.ladder import SpeechLadder
from app.speech.stt_sarvam import SARVAM_STT_URL, SarvamSTT, family_keyterms
from app.speech.stt_whisper import WHISPER_URL, WhisperSTT

SARVAM_KEY = "sk_sarvam_test_key_1234567890"
GROQ_KEY = "gsk_groq_test_key_1234567890"
WEBM = b"\x1a\x45\xdf\xa3" + b"\x00" * 64  # EBML magic, no Duration (like MediaRecorder output)


@pytest.fixture(autouse=True)
def _clean_health():
    HEALTH.reset()
    yield
    HEALTH.reset()


def live_settings(**overrides: Any) -> Settings:
    base = dataclasses.replace(get_settings(), fake_all=False, sarvam_api_key=SARVAM_KEY, groq_api_key=GROQ_KEY)
    return dataclasses.replace(base, **overrides)


class Recorder:
    def __init__(self, responses: dict[str, list[httpx.Response | Exception]]) -> None:
        self.responses = responses
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        queue = self.responses[str(request.url)]
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(item, Exception):
            raise item
        return item

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self))

    def urls(self) -> list[str]:
        return [str(r.url) for r in self.requests]


def form_field(content: bytes, name: str) -> str | None:
    """Value of a simple multipart form field (enough for these tests)."""
    marker = f'name="{name}"\r\n\r\n'.encode()
    i = content.find(marker)
    if i < 0:
        return None
    start = i + len(marker)
    return content[start : content.find(b"\r\n--", start)].decode()


def wav_bytes(seconds: float, rate: int = 8000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate))
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Sarvam
# ---------------------------------------------------------------------------


async def test_sarvam_request_shape() -> None:
    rec = Recorder({SARVAM_STT_URL: [httpx.Response(200, json={"request_id": "r1", "transcript": " video call chinna "})]})
    stt = SarvamSTT(live_settings(sarvam_stt_mode="codemix"), rec.client(), keyterms=["chinna", "arjun"])
    assert await stt.transcribe(WEBM, "audio/webm;codecs=opus") == "video call chinna"
    req = rec.requests[0]
    assert req.method == "POST" and str(req.url) == "https://api.sarvam.ai/speech-to-text"
    assert req.headers["api-subscription-key"] == SARVAM_KEY
    body = req.content
    assert form_field(body, "model") == "saaras:v4"
    assert form_field(body, "mode") == "codemix"
    assert form_field(body, "language_code") == "te-IN"
    assert json.loads(form_field(body, "keyterms") or "") == ["chinna", "arjun"]
    # plain audio/webm, never ";codecs=opus"
    assert b"Content-Type: audio/webm\r\n" in body and b"codecs" not in body
    assert b'filename="speech.webm"' in body
    status = HEALTH.snapshot(live_settings())["sarvam"]
    assert status.state == "ok" and status.rung == "saaras:v4"


async def test_english_reaches_both_engines_and_telugu_stays_the_default() -> None:
    """The one thing a language picker must do: the chosen language reaches the service. Sarvam
    wants BCP-47 ("en-IN"), Whisper the bare code ("en"); a caller that says nothing gets Telugu."""
    rec = Recorder({SARVAM_STT_URL: [httpx.Response(200, json={"transcript": "video call chinna"})]})
    sarvam = SarvamSTT(live_settings(), rec.client(), keyterms=[])
    await sarvam.transcribe(WEBM, "audio/webm", language="en")
    assert form_field(rec.requests[0].content, "language_code") == "en-IN"
    assert sarvam.form_fields()["language_code"] == "te-IN"

    rec = Recorder({WHISPER_URL: [httpx.Response(200, json={"text": "video call chinna"})]})
    whisper = WhisperSTT(live_settings(), rec.client())
    await whisper.transcribe(WEBM, "audio/webm", language="en")
    assert form_field(rec.requests[0].content, "language") == "en"
    assert whisper.form_fields()["language"] == "te"


async def test_ladder_asks_every_rung_for_the_same_language() -> None:
    """A fallback must not decode her English with the Telugu model."""
    first = FakeSTT(name="first", fail_with=SttUnavailable("500", "boom"))
    second = FakeSTT(name="second")
    ladder = SpeechLadder([first, second])
    assert await ladder.transcribe(b"text:hello", "audio/webm", language="en") == (
        "hello",
        ["stt:first:500", "stt:second"],
    )
    assert first.languages == ["en"] and second.languages == ["en"]
    await ladder.transcribe(b"text:hello", "audio/webm")
    assert second.languages == ["en", "te"]


def test_default_mode_is_transcribe_and_keyterms_start_with_chinna() -> None:
    stt = SarvamSTT(live_settings())
    assert stt.form_fields()["mode"] == "transcribe"
    terms = family_keyterms(load_family())
    assert terms[0] == "chinna"
    assert "arjun" in terms and "ravi" in terms
    assert "little one" not in terms  # translations are not what she says
    assert len(terms) <= 50 and all(len(t) <= 64 for t in terms)
    assert len({t.lower() for t in terms}) == len(terms)


@pytest.mark.parametrize(
    ("response", "shown"),
    [
        (httpx.Response(402, json={"error": {"code": "payment_required", "message": "no credits"}}),
         "credits empty (HTTP 402 payment_required)"),
        (httpx.Response(402, json={"error": {"code": "insufficient_quota_error", "message": "No credits available."}}),
         "credits empty (HTTP 402 insufficient_quota_error)"),
        (httpx.Response(429, json={"error": {"code": "insufficient_quota_error", "message": "quota"}}),
         "credits empty (HTTP 429 insufficient_quota_error)"),
        (httpx.Response(429, json={"error": {"code": "seat_budget_exhausted_error", "message": "budget"}}),
         "credits empty (HTTP 429 seat_budget_exhausted_error)"),
        (httpx.Response(402, text="not json"), "credits empty (HTTP 402)"),
    ],
)
async def test_sarvam_credits_empty(response: httpx.Response, shown: str) -> None:
    """CONTRACTS 13: 402, or insufficient_quota_error on any status = credits empty, NOT a rate
    limit (long cooldown, no short retry), and the health board says so."""
    rec = Recorder({SARVAM_STT_URL: [response]})
    with pytest.raises(SarvamCreditsEmpty) as info:
        await SarvamSTT(live_settings(), rec.client(), keyterms=[]).transcribe(WEBM, "audio/webm")
    assert info.value.code == "402" and info.value.cooldown_s >= 600
    status = HEALTH.snapshot(live_settings())["sarvam"]
    assert (status.state, status.rung, status.detail) == ("down", "credits_empty", shown)


async def test_sarvam_plain_429_is_a_rate_limit_not_credits() -> None:
    rec = Recorder({SARVAM_STT_URL: [
        httpx.Response(429, json={"error": {"code": "rate_limit_exceeded_error", "message": "slow down"}})]})
    with pytest.raises(SttUnavailable) as info:
        await SarvamSTT(live_settings(), rec.client(), keyterms=[]).transcribe(WEBM, "audio/webm")
    assert not isinstance(info.value, SarvamCreditsEmpty)
    assert info.value.code == "429" and 0 < info.value.cooldown_s < 600
    assert "credits" not in (HEALTH.snapshot(live_settings())["sarvam"].detail or "")


async def test_sarvam_other_errors_and_no_key_leak() -> None:
    for response, code in [
        (httpx.Response(500), "500"),
        (httpx.Response(429, json={"error": {"code": "rate_limit_exceeded_error"}}), "429"),
        (httpx.Response(200, json={"nope": 1}), "bad_json"),
        (httpx.ReadTimeout("slow"), "timeout"),
    ]:
        rec = Recorder({SARVAM_STT_URL: [response]})
        with pytest.raises(SttUnavailable) as info:
            await SarvamSTT(live_settings(), rec.client(), keyterms=[]).transcribe(WEBM, "audio/webm")
        assert info.value.code == code
        assert SARVAM_KEY not in str(info.value)
        assert SARVAM_KEY not in (HEALTH.snapshot(live_settings())["sarvam"].detail or "")


async def test_sarvam_without_key_sends_nothing() -> None:
    rec = Recorder({SARVAM_STT_URL: [httpx.Response(200, json={"transcript": "x"})]})
    with pytest.raises(SttUnavailable) as info:
        await SarvamSTT(live_settings(sarvam_api_key=None), rec.client(), keyterms=[]).transcribe(WEBM, "audio/webm")
    assert info.value.code == "off" and rec.requests == []


async def test_sarvam_rejects_over_30_seconds_locally() -> None:
    rec = Recorder({SARVAM_STT_URL: [httpx.Response(200, json={"transcript": "x"})]})
    stt = SarvamSTT(live_settings(), rec.client(), keyterms=[])
    with pytest.raises(AudioTooLong):
        await stt.transcribe(wav_bytes(31), "audio/wav")
    assert rec.requests == []
    assert await stt.transcribe(wav_bytes(2), "audio/wav") == "x"


def _webm_with_duration(ms: float) -> bytes:
    info = b"\x2a\xd7\xb1\x83" + (1_000_000).to_bytes(3, "big") + b"\x44\x89\x88" + struct.pack(">d", ms)
    return b"\x1a\x45\xdf\xa3\x80" + b"\x15\x49\xa9\x66" + bytes([0x80 | len(info)]) + info + b"\x1f\x43\xb6\x75" + b"\xff" * 32


def test_audio_duration_helpers() -> None:
    assert audio_seconds(wav_bytes(1.5), "audio/wav") == pytest.approx(1.5)
    assert audio_seconds(_webm_with_duration(12_000), "audio/webm") == pytest.approx(12.0)
    assert audio_seconds(WEBM, "audio/webm") is None  # MediaRecorder often writes no Duration
    assert audio_seconds(b"garbage", "audio/wav") is None
    with pytest.raises(AudioTooLong):
        check_length(_webm_with_duration(45_000), "audio/webm")
    with pytest.raises(AudioTooLong):
        check_length(b"\x00" * (3 * 1024 * 1024), "audio/webm")  # size cap when no header
    check_length(_webm_with_duration(5_000), "audio/webm")
    assert plain_mime("audio/webm;codecs=opus") == "audio/webm"
    assert plain_mime(None) == "audio/webm"


# ---------------------------------------------------------------------------
# Whisper
# ---------------------------------------------------------------------------


async def test_whisper_request_shape() -> None:
    rec = Recorder({WHISPER_URL: [httpx.Response(200, json={"text": "video call chinna"})]})
    stt = WhisperSTT(live_settings(whisper_model="whisper-large-v3"), rec.client())
    assert await stt.transcribe(WEBM, "audio/webm;codecs=opus") == "video call chinna"
    req = rec.requests[0]
    assert str(req.url) == "https://api.groq.com/openai/v1/audio/transcriptions"
    assert req.headers["authorization"] == f"Bearer {GROQ_KEY}"
    assert form_field(req.content, "model") == "whisper-large-v3"
    assert form_field(req.content, "language") == "te"
    assert form_field(req.content, "response_format") == "json"
    assert HEALTH.snapshot(live_settings())["whisper"].state == "ok"


async def test_whisper_429_sets_cooldown_from_retry_after() -> None:
    rec = Recorder({WHISPER_URL: [httpx.Response(429, headers={"retry-after": "20"})]})
    with pytest.raises(SttUnavailable) as info:
        await WhisperSTT(live_settings(), rec.client()).transcribe(WEBM, "audio/webm")
    assert info.value.code == "429" and info.value.cooldown_s == 20.0


# ---------------------------------------------------------------------------
# FakeSTT + ladder
# ---------------------------------------------------------------------------


async def test_fake_stt() -> None:
    fake = FakeSTT()
    assert await fake.transcribe(b"text:video call chinna", "audio/webm") == "video call chinna"
    assert await fake.transcribe(b"\x1a\x45\xdf\xa3 real audio", "audio/webm") == ""
    assert len(fake.calls) == 2


async def test_fake_mode_ladder() -> None:
    ladder = SpeechLadder.from_settings(get_settings())  # SAHAY_FAKE_ALL=1
    assert [e.name for e in ladder.chain] == ["fake"]
    assert await ladder.transcribe(b"text:help", "audio/webm") == ("help", ["stt:fake"])
    assert await ladder.transcribe(b"silence", "audio/webm") == (None, ["stt:fake:empty", "stt:none"])


def test_live_ladder_order() -> None:
    ladder = SpeechLadder.from_settings(live_settings())
    assert [e.name for e in ladder.chain] == ["sarvam", "whisper"]


async def test_sarvam_402_falls_back_to_whisper_and_cools_down() -> None:
    now = [0.0]
    rec = Recorder(
        {
            SARVAM_STT_URL: [httpx.Response(402)],
            WHISPER_URL: [httpx.Response(200, json={"text": "video call chinna"})],
        }
    )
    http = rec.client()
    settings = live_settings()
    ladder = SpeechLadder([SarvamSTT(settings, http, keyterms=[]), WhisperSTT(settings, http)], clock=lambda: now[0])
    assert await ladder.transcribe(WEBM, "audio/webm") == ("video call chinna", ["stt:sarvam:402", "stt:whisper"])
    # credits stay empty: Sarvam is skipped (no request) during the cooldown
    assert await ladder.transcribe(WEBM, "audio/webm") == ("video call chinna", ["stt:sarvam:wait", "stt:whisper"])
    assert rec.urls().count(SARVAM_STT_URL) == 1
    now[0] += 601
    await ladder.transcribe(WEBM, "audio/webm")
    assert rec.urls().count(SARVAM_STT_URL) == 2


async def test_everything_down_means_tiles() -> None:
    rec = Recorder({SARVAM_STT_URL: [httpx.Response(500)], WHISPER_URL: [httpx.ConnectError("x")]})
    http = rec.client()
    settings = live_settings()
    ladder = SpeechLadder([SarvamSTT(settings, http, keyterms=[]), WhisperSTT(settings, http)])
    assert await ladder.transcribe(WEBM, "audio/webm") == (None, ["stt:sarvam:500", "stt:whisper:network", "stt:none"])


async def test_engines_without_keys_are_skipped() -> None:
    settings = live_settings(sarvam_api_key=None)
    rec = Recorder({WHISPER_URL: [httpx.Response(200, json={"text": "help"})]})
    http = rec.client()
    ladder = SpeechLadder([SarvamSTT(settings, http, keyterms=[]), WhisperSTT(settings, http)])
    assert await ladder.transcribe(WEBM, "audio/webm") == ("help", ["stt:sarvam:off", "stt:whisper"])


async def test_empty_audio_and_failing_fake() -> None:
    ladder = SpeechLadder([FakeSTT(fail_with=SttUnavailable("timeout")), FakeSTT(name="backup")])
    assert await ladder.transcribe(b"", "audio/webm") == (None, ["stt:none"])
    assert await ladder.transcribe(b"text:hi", "audio/webm") == ("hi", ["stt:fake:timeout", "stt:backup"])
    with pytest.raises(ValueError):
        SpeechLadder([])
