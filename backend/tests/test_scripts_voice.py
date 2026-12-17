"""scripts/render_voice_pack.py and scripts/warmup.py, with no network (httpx.MockTransport).

render_voice_pack: only APPROVED rows with te_text are rendered; existing files are skipped
unless forced; HTTP 402 stops at once; the key is never printed. warmup: health + one Groq call
with the app's own request body, rate headers printed, PASS/WARN summary.
"""

from __future__ import annotations

import base64
import csv
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import httpx
import pytest

from app.config import REPO_ROOT

SARVAM_KEY = "sk_sarvam_secret_key_abcdef123456"
GROQ_KEY = "gsk_groq_secret_key_abcdef123456"
#: opaque placeholder for te_text in the temp CSV (agents never write Telugu, not even in tests)
TELUGU = "TE_TEXT_PLACEHOLDER"
MP3 = b"ID3\x04fake-mp3-bytes"


def load_script(name: str) -> ModuleType:
    path = REPO_ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_script_{name}", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses need the module registered
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def _no_repo_env(monkeypatch: pytest.MonkeyPatch, rvp: ModuleType, warmup: ModuleType, tmp_path: Path) -> None:
    """Scripts' main() must not read the developer's real .env during tests."""
    monkeypatch.setattr(rvp, "ENV_FILE", tmp_path / "missing.env")
    monkeypatch.setattr(warmup, "ENV_FILE", tmp_path / "missing.env")
    for name in ("GROQ_API_KEY", "GROQ_MODELS", "SARVAM_API_KEY"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(scope="module")
def rvp() -> ModuleType:
    return load_script("render_voice_pack")


@pytest.fixture(scope="module")
def warmup() -> ModuleType:
    return load_script("warmup")


def write_csv(path: Path) -> None:
    rows = [
        ("a_ok", TELUGU, "APPROVED"),
        ("b_needs_check", TELUGU, "NEEDS_NATIVE_CHECK"),
        ("c_no_text", "", "APPROVED"),
        ("d_ok", TELUGU + " 2", "APPROVED"),
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["line_id", "situation", "te_text", "en_subtitle", "status", "audio_file", "clip_file"])
        for line_id, te, status in rows:
            w.writerow([line_id, "test", te, "English", status, f"voice/{line_id}.mp3", ""])


class TtsMock:
    def __init__(self, responses: list[httpx.Response]) -> None:
        self.responses = responses
        self.bodies: list[dict] = []
        self.keys: list[str] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://api.sarvam.ai/text-to-speech"
        self.bodies.append(json.loads(request.content))
        self.keys.append(request.headers["api-subscription-key"])
        return self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self))


def ok_audio() -> httpx.Response:
    return httpx.Response(200, json={"request_id": "r", "audios": [base64.b64encode(MP3).decode()]})


# ---------------------------------------------------------------------------
# render_voice_pack
# ---------------------------------------------------------------------------


def test_scripts_import_without_side_effects(rvp: ModuleType, warmup: ModuleType) -> None:
    assert callable(rvp.main) and callable(warmup.main)


def test_only_approved_rows_with_te_text(rvp: ModuleType, tmp_path: Path) -> None:
    csv_path = tmp_path / "lines.csv"
    write_csv(csv_path)
    assert [ln.line_id for ln in rvp.load_lines(csv_path)] == ["a_ok", "d_ok"]


def test_render_writes_mp3s_and_request_shape(rvp: ModuleType, tmp_path: Path) -> None:
    csv_path, out = tmp_path / "lines.csv", tmp_path / "voice"
    write_csv(csv_path)
    mock = TtsMock([ok_audio()])
    printed: list[str] = []
    report = rvp.render_pack(
        rvp.load_lines(csv_path), out, client=mock.client(), key=SARVAM_KEY,
        model="bulbul:v3", speaker="neha", say=printed.append,
    )
    assert report.rendered == ["a_ok", "d_ok"] and report.exit_code == 0
    assert (out / "a_ok.mp3").read_bytes() == MP3
    assert not (out / "b_needs_check.mp3").exists() and not (out / "c_no_text.mp3").exists()
    assert not list(out.glob("*.part"))
    body = mock.bodies[0]
    assert body == {"text": TELUGU, "language_code": "te-IN", "model": "bulbul:v3", "speaker": "neha", "output_audio_codec": "mp3"}
    assert mock.keys == [SARVAM_KEY, SARVAM_KEY]
    assert all(SARVAM_KEY not in line for line in printed)


def test_existing_files_are_skipped_unless_forced(rvp: ModuleType, tmp_path: Path) -> None:
    csv_path, out = tmp_path / "lines.csv", tmp_path / "voice"
    write_csv(csv_path)
    out.mkdir()
    (out / "a_ok.mp3").write_bytes(b"old")
    mock = TtsMock([ok_audio()])
    lines = rvp.load_lines(csv_path)
    report = rvp.render_pack(lines, out, client=mock.client(), key=SARVAM_KEY, model="m", speaker="s", say=lambda _: None)
    assert report.skipped_existing == ["a_ok"] and report.rendered == ["d_ok"]
    assert (out / "a_ok.mp3").read_bytes() == b"old" and len(mock.bodies) == 1
    forced = rvp.render_pack(lines, out, client=mock.client(), key=SARVAM_KEY, model="m", speaker="s", force=True, say=lambda _: None)
    assert forced.rendered == ["a_ok", "d_ok"] and (out / "a_ok.mp3").read_bytes() == MP3


def test_dry_run_sends_nothing(rvp: ModuleType, tmp_path: Path) -> None:
    csv_path, out = tmp_path / "lines.csv", tmp_path / "voice"
    write_csv(csv_path)
    printed: list[str] = []
    report = rvp.render_pack(rvp.load_lines(csv_path), out, client=None, key=None, model="m", speaker="s", dry_run=True, say=printed.append)
    assert report.planned == ["a_ok", "d_ok"] and report.rendered == []
    assert not out.exists()
    assert any("would render a_ok" in p for p in printed)


def test_402_stops_cleanly(rvp: ModuleType, tmp_path: Path) -> None:
    csv_path, out = tmp_path / "lines.csv", tmp_path / "voice"
    write_csv(csv_path)
    mock = TtsMock([httpx.Response(402, json={"error": {"message": "no credits"}})])
    printed: list[str] = []
    report = rvp.render_pack(rvp.load_lines(csv_path), out, client=mock.client(), key=SARVAM_KEY, model="m", speaker="s", say=printed.append)
    assert report.credits_empty and report.exit_code == 3
    assert len(mock.bodies) == 1  # stopped after the first 402: nothing more was sent
    assert report.rendered == [] and not list(out.glob("*.mp3"))
    assert any("402" in p for p in printed)


@pytest.mark.parametrize("code", ["insufficient_quota_error", "seat_budget_exhausted_error"])
def test_429_with_a_credits_code_stops_without_retrying(rvp: ModuleType, tmp_path: Path, code: str) -> None:
    """CONTRACTS 13: a credits error code is credits empty even on a 429 (not a rate limit)."""
    csv_path, out = tmp_path / "lines.csv", tmp_path / "voice"
    write_csv(csv_path)
    mock = TtsMock([httpx.Response(429, json={"error": {"code": code, "message": "no credits"}})])
    printed: list[str] = []
    slept: list[float] = []
    report = rvp.render_pack(rvp.load_lines(csv_path), out, client=mock.client(), key=SARVAM_KEY, model="m",
                             speaker="s", say=printed.append, sleep=slept.append)
    assert report.credits_empty and report.exit_code == 3
    assert len(mock.bodies) == 1 and slept == []  # no retry, nothing more sent
    assert any(f"credits empty (HTTP 429 {code})" in line for line in printed)


def test_plain_429_is_retried_as_a_rate_limit(rvp: ModuleType) -> None:
    assert rvp.is_credits_empty(429, "rate_limit_exceeded_error") is False
    assert rvp.is_credits_empty(429, None) is False
    assert rvp.is_credits_empty(402, None) is True
    assert rvp.is_credits_empty(429, "insufficient_quota_error") is True


def test_errors_never_print_the_key(rvp: ModuleType, tmp_path: Path) -> None:
    csv_path, out = tmp_path / "lines.csv", tmp_path / "voice"
    write_csv(csv_path)
    mock = TtsMock([httpx.Response(400, text=f"bad key {SARVAM_KEY}")])
    printed: list[str] = []
    report = rvp.render_pack(rvp.load_lines(csv_path), out, client=mock.client(), key=SARVAM_KEY, model="m", speaker="s", say=printed.append)
    assert set(report.failed) == {"a_ok", "d_ok"} and report.exit_code == 1
    assert all(SARVAM_KEY not in p for p in printed)
    assert all(SARVAM_KEY not in v for v in report.failed.values())


def test_429_is_retried_with_retry_after(rvp: ModuleType, tmp_path: Path) -> None:
    mock = TtsMock([httpx.Response(429, headers={"retry-after": "3"}), ok_audio()])
    waits: list[float] = []
    audio = rvp.synthesise(mock.client(), SARVAM_KEY, TELUGU, model="m", speaker="s", sleep=waits.append)
    assert audio == MP3 and waits == [3.0]


def test_main_dry_run_with_real_csv(rvp: ModuleType, capsys: pytest.CaptureFixture[str]) -> None:
    assert rvp.main(["--dry-run"]) == 0
    assert "Voice pack:" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# warmup
# ---------------------------------------------------------------------------


HEALTH_JSON = {
    "status": "ok",
    "version": "0.1.0",
    "fake_all": False,
    "sim_now": "2026-12-06T18:00:00+05:30",
    "services": {
        "groq": {"state": "ok", "rung": "openai/gpt-oss-120b", "detail": None, "latency_ms": None},
        "sarvam": {"state": "ok", "rung": None, "detail": None, "latency_ms": None},
    },
    "flags": {"FEATURE_COMMUNITY": True, "FEATURE_RUSTY": False},
}


def groq_ok(remaining: str = "87") -> httpx.Response:
    content = json.dumps({"intent": "video_call", "contact_id": "chinna", "amount": None, "confidence": 0.9})
    return httpx.Response(
        200,
        json={"choices": [{"message": {"content": content}, "finish_reason": "stop"}]},
        headers={
            "x-ratelimit-limit-requests": "100",
            "x-ratelimit-remaining-requests": remaining,
            "x-ratelimit-reset-requests": "2h10m",
            "x-ratelimit-limit-tokens": "8000",
            "x-ratelimit-remaining-tokens": "7900",
            "x-ratelimit-reset-tokens": "1s",
        },
    )


def warmup_transport(health: httpx.Response, groq: httpx.Response, seen: list[httpx.Request]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path == "/api/health":
            return health
        if str(request.url) == "https://api.groq.com/openai/v1/chat/completions":
            return groq
        return httpx.Response(404)

    return httpx.MockTransport(handler)


def test_warmup_pass(warmup: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("GROQ_API_KEY", GROQ_KEY)
    monkeypatch.setenv("GROQ_MODELS", "openai/gpt-oss-20b,qwen/qwen3.8-27b")
    seen: list[httpx.Request] = []
    code = warmup.main(["--url", "http://backend.test"], transport=warmup_transport(httpx.Response(200, json=HEALTH_JSON), groq_ok(), seen))
    out = capsys.readouterr().out
    assert code == 0 and "RESULT: PASS" in out
    assert "remaining 87" in out and "per DAY" in out
    assert GROQ_KEY not in out
    groq_req = [r for r in seen if "groq" in str(r.url)][0]
    body = json.loads(groq_req.content)
    assert body["model"] == "openai/gpt-oss-20b"  # first of GROQ_MODELS
    assert body["response_format"]["json_schema"]["strict"] is True


def test_warmup_warns_when_backend_down_and_quota_low(warmup: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("GROQ_API_KEY", GROQ_KEY)
    seen: list[httpx.Request] = []
    code = warmup.main(["--url", "http://backend.test"], transport=warmup_transport(httpx.Response(503), groq_ok("5"), seen))
    out = capsys.readouterr().out
    assert code == 1 and "RESULT: WARN" in out
    assert "only 5 requests left today" in out


def test_warmup_no_groq_flag_sends_no_groq_request(warmup: ModuleType, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setenv("GROQ_API_KEY", GROQ_KEY)
    seen: list[httpx.Request] = []
    degraded = dict(HEALTH_JSON, status="degraded", services={"sarvam": {"state": "down", "detail": "credits empty (HTTP 402)"}})
    code = warmup.main(["--url", "http://backend.test", "--no-groq"], transport=warmup_transport(httpx.Response(200, json=degraded), groq_ok(), seen))
    out = capsys.readouterr().out
    assert code == 1 and "down: sarvam" in out
    assert all("groq" not in str(r.url) for r in seen)


def test_warmup_reports_sarvam_credits_empty(warmup: ModuleType, monkeypatch: pytest.MonkeyPatch,
                                            capsys: pytest.CaptureFixture[str]) -> None:
    seen: list[httpx.Request] = []
    detail = "credits empty (HTTP 429 insufficient_quota_error)"
    degraded = dict(HEALTH_JSON, status="degraded",
                    services={"sarvam": {"state": "down", "rung": "credits_empty", "detail": detail}})
    code = warmup.main(["--url", "http://backend.test", "--no-groq"],
                       transport=warmup_transport(httpx.Response(200, json=degraded), groq_ok(), seen))
    out = capsys.readouterr().out
    assert code == 1 and "sarvam-credits" in out and "not a rate limit" in out
