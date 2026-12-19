"""GET /api/health: shape, fake mode, missing keys, and no secret ever leaks."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import SimClock
from app.contracts import HealthResponse
from app.main import app

SERVICES = {"groq", "sarvam", "whisper", "hindsight", "telegram"}
KEY_VARS = ("GROQ_API_KEY", "SARVAM_API_KEY", "HINDSIGHT_API_KEY", "TELEGRAM_BOT_TOKEN")
FAKE_SECRETS = {
    "GROQ_API_KEY": "gsk_TEST_groq_SECRET_1111",
    "SARVAM_API_KEY": "sk_TEST_sarvam_SECRET_2222",
    "HINDSIGHT_API_KEY": "hs_TEST_hindsight_SECRET_3333",
    "TELEGRAM_BOT_TOKEN": "123456:TEST_telegram_SECRET_4444",
    "TELEGRAM_FAMILY_CHAT_ID": "-100TEST_chat_SECRET_5555",
}


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def _health(client: TestClient) -> tuple[HealthResponse, str]:
    response = client.get("/api/health")
    assert response.status_code == 200, response.text
    return HealthResponse.model_validate(response.json()), response.text


def _clear_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in KEY_VARS:
        monkeypatch.delenv(name, raising=False)


def test_health_shape(client: TestClient, monkeypatch: pytest.MonkeyPatch, reload_settings) -> None:
    monkeypatch.delenv("SIM_START_DATE", raising=False)
    settings = reload_settings()
    health, _ = _health(client)
    assert set(health.services) == SERVICES
    assert health.version == "0.1.0"
    assert health.status == "ok"
    assert health.sim_now == SimClock(settings.sim_start_date).at_day(1)
    assert health.sim_now.isoformat() == "2026-11-25T18:00:00+05:30"
    assert health.flags == settings.flags  # the frontend reads flags from here at runtime


def test_health_follows_sim_start_date(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, reload_settings
) -> None:
    monkeypatch.setenv("SIM_START_DATE", "2027-01-03")
    reload_settings()
    health, _ = _health(client)
    assert health.sim_now.isoformat() == "2027-01-03T18:00:00+05:30"


def test_fake_all_makes_every_service_fake(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, reload_settings
) -> None:
    monkeypatch.setenv("SAHAY_FAKE_ALL", "1")
    reload_settings()
    health, _ = _health(client)
    assert health.fake_all is True
    assert {name: s.state for name, s in health.services.items()} == dict.fromkeys(SERVICES, "fake")
    assert health.status == "ok"


def test_no_keys_and_fake_off_means_off(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, reload_settings
) -> None:
    monkeypatch.setenv("SAHAY_FAKE_ALL", "0")
    _clear_keys(monkeypatch)
    reload_settings()
    health, _ = _health(client)
    assert health.fake_all is False
    for name, service in health.services.items():
        assert service.state == "off", name
        assert service.detail == "no key in .env", name
    assert health.status == "ok"  # "off" is not "down"


def test_keys_present_means_ok_and_never_leak(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, reload_settings
) -> None:
    monkeypatch.setenv("SAHAY_FAKE_ALL", "0")
    for name, value in FAKE_SECRETS.items():
        monkeypatch.setenv(name, value)
    settings = reload_settings()

    health, text = _health(client)
    for name, service in health.services.items():
        assert service.state == "ok", name
        assert service.detail == "key present (not pinged yet)", name
    for value in FAKE_SECRETS.values():
        assert value not in text
        assert value not in repr(settings)


def test_whisper_follows_the_groq_key(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, reload_settings
) -> None:
    monkeypatch.setenv("SAHAY_FAKE_ALL", "0")
    _clear_keys(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", FAKE_SECRETS["GROQ_API_KEY"])
    reload_settings()
    health, text = _health(client)
    states = {name: s.state for name, s in health.services.items()}
    assert states == {
        "groq": "ok",
        "whisper": "ok",
        "sarvam": "off",
        "hindsight": "off",
        "telegram": "off",
    }
    assert FAKE_SECRETS["GROQ_API_KEY"] not in text


def test_cors_allows_the_vite_dev_server(client: TestClient) -> None:
    for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
        response = client.get("/api/health", headers={"Origin": origin})
        assert response.headers.get("access-control-allow-origin") == origin
    response = client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in response.headers


def test_health_reports_flag_changes(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, reload_settings
) -> None:
    monkeypatch.setenv("FEATURE_APPROVAL", "0")
    monkeypatch.setenv("FEATURE_STOP_SWITCH", "1")
    reload_settings()
    health, _ = _health(client)
    assert health.flags["FEATURE_APPROVAL"] is False
    assert health.flags["FEATURE_STOP_SWITCH"] is True


def test_health_never_shows_model_ids(client: TestClient, monkeypatch: pytest.MonkeyPatch, reload_settings) -> None:
    """The browser sees "main model" / "backup model N", never a vendor/model id (HEALTH keeps it)."""
    from app.health import HEALTH, public_rung

    monkeypatch.setenv("SAHAY_FAKE_ALL", "0")
    for name, value in FAKE_SECRETS.items():
        monkeypatch.setenv(name, value)
    settings = reload_settings()
    first, second = settings.groq_models[0], settings.groq_models[1]
    assert public_rung("groq", first, settings) == "main model"
    assert public_rung("groq", second, settings) == "backup model 1"
    assert public_rung("hindsight", "cache", settings) == "cache"
    assert public_rung("groq", "vendor/some-model", settings) == "model"

    HEALTH.reset()
    HEALTH.report("groq", "fallback", rung=second)
    try:
        body, text = _health(client)
        assert body.services["groq"].rung == "backup model 1"
        for model in settings.groq_models:
            assert model not in text
    finally:
        HEALTH.reset()
