"""Beat 7 over HTTP: the scam STOP, its alert, de-duplication and invariants 3 and 8.

Invariant 3: attacker text reaches the rules only. After the whole beat the LLM was called 0
times, Telegram got exactly one alert with no amount and no 3-word overlap with the SMS, memory
holds only a de-identified line, and no log record (DEBUG included) carries any of it.
Invariant 8: a STOP is final; /approval/request refuses it.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pytest

from app.memory.banks import is_demo_bank
from app.runtime import Runtime
from tests.api_helpers import SMS, Api, day12_state, shares_trigram, trigrams
from tests.conftest_runtime import api, client, rt, state_dir  # noqa: F401

R4_TEXT = "Real police never ask for money"
R3_TEXT = "Nobody honest asks you to hide it from family"
MAX_PAID = "You've never sent more than ₹2,000"
SECOND = "Second fake-police message this month"


def test_beat7_scam_stop(api: Api, rt: Runtime, state_dir: Path, caplog: pytest.LogCaptureFixture) -> None:
    day12_state(state_dir)
    caplog.set_level(logging.DEBUG)
    fake_tg = rt.notifier
    fake_mem = rt.gateway.adapter

    sms = api.post("/demo/scam_sms", {"thread_id": "cbi"})["message"]
    assert sms["text"] == SMS and sms["paylink"] == {"amount": 30000, "payee_masked": "xxxxxx7741"}

    msg = api.message_check()
    assert msg["decision"] == "stop"
    assert {"R3", "R4"} <= set(msg["rules_fired"])
    g = msg["guidance"]
    assert (g["action"], g["line_id"], g["contact_id"]) == ("stop", "stop_police__chinna", "chinna")
    texts = [(c["source"], c["text"]) for c in msg["chips"]]
    assert texts[:2] == [("rule", R4_TEXT), ("rule", R3_TEXT)]
    assert ("own", MAX_PAID) in texts and ("own", SECOND) in texts
    assert g["chips"] == msg["chips"]
    assert msg["alert_sent"] is True
    trace = msg["memory_trace"]
    assert trace["source"] == "hindsight" and trace["hindsight_calls"] == 4
    assert trace["retained"] == ["Amma stopped before paying after a fake-police message (rules R3, R4)."]

    # she closes the STOP screen and taps the pay link: still STOP, never needs_approval, no 2nd alert
    pay = api.paylink_check()
    assert pay["decision"] == "stop" and pay["approval_id"] is None
    assert {"R3", "R4"} <= set(pay["rules_fired"])
    assert pay["alert_sent"] is False
    assert ("own", SECOND) in [(c["source"], c["text"]) for c in pay["chips"]]  # same scam: not "Third"

    # invariant 8: neither check can ever be approved
    for check in (msg, pay):
        api.post("/approval/request", {"check_id": check["check_id"]}, status=409)

    # the LLM never saw anything (invariant 3)
    assert rt.intent.llm.calls == []

    # exactly one Telegram message: the alert, no keyboard, no amount, no SMS words
    assert len(fake_tg.sent) == 1
    alert = fake_tg.sent[0]
    assert alert["kind"] == "alert" and alert["has_keyboard"] is False and alert["approval_id"] is None
    assert "30000" not in alert["text"] and "30,000" not in alert["text"]
    assert not any(ch.isdigit() for ch in alert["text"])
    assert not shares_trigram(alert["text"])
    assert alert["text"] == "Amma did the right thing by stopping. She's safe. Please call her."

    # memory: one de-identified line in the LIVE bank, nothing from the SMS, no demo bank written
    retained = [(bank, it.content) for bank, _, it in fake_mem.retained]
    assert retained == [("sahay-amma-live", "Amma stopped before paying after a fake-police message (rules R3, R4).")]
    assert not any(is_demo_bank(b) for b, _ in retained)
    assert not any(shares_trigram(text) for _, text in retained)

    # no record of the SMS in the check registry
    for rec in rt.checks.values():
        assert not any(shares_trigram(str(v)) for v in vars(rec).values())

    # no log record carries any 3 words of the SMS
    sms_grams = trigrams(SMS)
    for record in caplog.records:
        assert not (trigrams(record.getMessage()) & sms_grams), record.getMessage()

    # the live Day-12 scoreboard counted ONE stop for the scam (not one per check)
    assert len(rt.live_scoreboard("amma", 12).stop_stat("authority").dates) == 2  # Day 8 + today


def test_legit_otp_sms_is_allowed_without_alert(api: Api, rt: Runtime) -> None:
    sms = api.post("/demo/scam_sms", {"thread_id": "bank_otp"})["message"]
    res = api.message_check("bank_otp", sms["text"])
    assert res["decision"] == "allow" and res["guidance"] is None
    assert res["alert_sent"] is False and res["chips"] == []
    assert rt.notifier.sent == []
    assert rt.intent.llm.calls == []


def test_consent_off_still_stops_but_sends_no_alert(api: Api, rt: Runtime) -> None:
    consent = api.post("/memory/amma/consent", {"tell_family": False, "source": "voice"})
    assert consent["tell_family"] is False and consent["source"] == "voice"
    res = api.message_check()
    assert res["decision"] == "stop" and res["alert_sent"] is False
    assert rt.notifier.sent == []
    summary = api.get("/memory/amma/summary")
    assert summary["consent"]["tell_family"] is False


def test_memory_off_check_has_only_rule_chips_and_no_calls(api: Api, rt: Runtime, state_dir: Path) -> None:
    day12_state(state_dir)
    res = api.check(kind="message", thread_id="cbi", message_text=SMS, memory="off", day=12)
    assert res["decision"] == "stop"
    assert {c["source"] for c in res["chips"]} == {"rule"}
    assert res["memory_trace"] == {"mode": "off", "recalled": [], "retained": [], "hindsight_calls": 0,
                                   "source": "off"}
    assert rt.gateway.adapter.total_calls == 0


def test_payment_check_validation(api: Api) -> None:
    r = api.client.post("/api/safety/check", json={"elder_id": "amma", "kind": "payment", "amount": 100})
    assert r.status_code == 422
    r = api.client.post("/api/safety/check", json={"elder_id": "nobody", "kind": "message", "message_text": "hi"})
    assert r.status_code == 404
    r = api.client.post("/api/safety/check", json={"elder_id": "amma", "kind": "payment",
                                                   "payee_contact_id": "stranger", "amount": 100})
    assert r.status_code == 404
    r = api.client.post("/api/safety/check", json={"elder_id": "amma", "kind": "message", "message_text": "hi",
                                                   "session_id": "live-ffffffff"})
    assert r.status_code == 404
    api.post("/approval/request", {"check_id": "chk-nope"}, status=404)


def test_trusted_small_payment_is_allowed(api: Api) -> None:
    res = api.check(kind="payment", payee_contact_id="chinna", amount=500, memory="on", day=1)
    assert res["decision"] == "allow" and res["approval_id"] is None and res["guidance"] is None
    api.post("/approval/request", {"check_id": res["check_id"]}, status=409)


def test_family_payment_still_allowed_after_a_scam_stop(api: Api) -> None:
    """A STOP flags the scam thread and its pay-link payee only; an ordinary payment to family
    (outside that thread) is still allowed, so the frontend's review check never blocks normal use."""
    stop = api.message_check()
    assert stop["decision"] == "stop"
    res = api.check(kind="payment", payee_contact_id="chinna", amount=500, memory="on", day=12)
    assert res["decision"] == "allow" and res["approval_id"] is None
