"""Demo controls (judge toggles + Director): one switch moves bank ids, SimClock and scoreboard
together; /health.sim_now follows it; the scam SMS comes only from data/scam_messages.json."""

from __future__ import annotations

from app.data import load_scam_messages
from app.runtime import Runtime
from tests.api_helpers import Api
from tests.conftest_runtime import api, client, rt, state_dir  # noqa: F401


def test_default_state_and_health(api: Api) -> None:
    st = api.get("/demo/state")
    assert st == {
        "elder_id": "amma", "day": 1, "memory": "on", "sim_now": "2026-11-25T18:00:00+05:30",
        "demo_bank_id": "sahay-amma-day1", "live_bank_id": "sahay-amma-live",
        "banks": ["sahay-amma-day1", "sahay-amma-live", "sahay-family-reddy", "sahay-community"],
        "source": "hindsight", "trusted_person": "chinna",
    }
    assert api.get("/health")["sim_now"] == "2026-11-25T18:00:00+05:30"


def test_switch_day_elder_and_memory(api: Api) -> None:
    st = api.post("/demo/state", {"day": 12})
    assert st["sim_now"] == "2026-12-06T18:00:00+05:30" and st["demo_bank_id"] == "sahay-amma-day12"
    assert api.get("/health")["sim_now"] == "2026-12-06T18:00:00+05:30"

    st = api.post("/demo/state", {"elder_id": "nanna", "day": 5})
    assert st["elder_id"] == "nanna" and st["demo_bank_id"] is None
    assert st["live_bank_id"] == "sahay-nanna-live"
    assert st["banks"] == ["sahay-nanna-live", "sahay-family-reddy", "sahay-community"]

    st = api.post("/demo/state", {"memory": "off"})
    assert (st["memory"], st["banks"], st["source"], st["demo_bank_id"], st["live_bank_id"]) == \
        ("off", [], "off", None, None)
    assert st["elder_id"] == "nanna" and st["day"] == 5  # omitted fields keep their value

    api.post("/demo/state", {"elder_id": "nobody"}, status=404)
    api.post("/demo/state", {"day": 0}, status=422)


def test_community_flag_changes_the_banks(api: Api, monkeypatch, reload_settings) -> None:
    monkeypatch.setenv("FEATURE_COMMUNITY", "0")
    reload_settings()
    assert "sahay-community" not in api.get("/demo/state")["banks"]


def test_scam_sms_from_the_fixture_file(api: Api) -> None:
    cbi = load_scam_messages()["cbi"]
    res = api.post("/demo/scam_sms", {"thread_id": "cbi"})
    assert res["message"]["text"] == cbi.text
    assert res["message"]["paylink"] == {"amount": cbi.paylink_amount, "payee_masked": cbi.paylink_payee_masked}
    default = api.post("/demo/scam_sms", {})
    assert default == res
    otp = api.post("/demo/scam_sms", {"thread_id": "bank_otp"})
    assert otp["message"]["paylink"] is None
    api.post("/demo/scam_sms", {"thread_id": "nope"}, status=404)


def test_reset_keeps_demo_choice_and_clears_state(api: Api, rt: Runtime) -> None:
    api.post("/demo/state", {"day": 12})
    api.start("video_call", day=12)
    res = api.post("/demo/reset")
    assert res["reset"] is True and "sessions" in res["cleared"]
    assert rt.sessions == {}
    assert api.get("/demo/state")["day"] == 12
    api.post("/session/event", {"session_id": api.session_id, "type": "hesitation", "t_ms": 1}, status=404)


def test_lifespan_started_telegram_polling(api: Api, rt: Runtime) -> None:
    assert rt.notifier.polling is True and rt.notifier.on_decision is not None
