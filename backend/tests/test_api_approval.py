"""Beat 7b over HTTP: new payee + big amount -> ask family on Telegram -> Approve / Decline /
expiry, and invariant 8 (a STOP-flagged payee can never be approved, by any path).

Invariant 5 is watched on every response: nothing points at bank.review.pay before the family
approved.
"""

from __future__ import annotations

import pytest

from app.runtime import Runtime
from tests.api_helpers import CBI_PAYEE, NEW_PAYEE, Api, all_items, amount_screen, pin, review, summ
from tests.conftest_runtime import api, client, rt, state_dir  # noqa: F401


def start_new_payee(api: Api, amount: int = 15000, payee: str = NEW_PAYEE) -> dict:
    api.start("send_money", contact_id="new", payee_masked=payee, amount=amount, day=12)
    return api.walk_to_review(amount, "new")


def no_pay_target(api: Api) -> None:
    assert all(g.get("target_element_id") != "bank.review.pay" for g in all_items(api.history))


def test_ask_family_then_decline_is_final(api: Api, rt: Runtime) -> None:
    r = start_new_payee(api)
    ask = r["items"][-1]
    assert (ask["action"], ask["line_id"], ask["contact_id"]) == ("ask_family", "approval_ask_family__chinna",
                                                                  "chinna")
    approval_id = ask["approval_id"]
    assert approval_id
    rule_texts = [c["text"] for c in ask["chips"] if c["source"] == "rule"]
    assert rule_texts == ["This person is not in your family list", "Much bigger than you usually send"]
    no_pay_target(api)

    tg = rt.notifier
    assert len(tg.sent) == 1
    msg = tg.sent[0]
    assert msg["kind"] == "approval" and msg["has_keyboard"] is True and msg["approval_id"] == approval_id
    assert NEW_PAYEE in msg["text"] and "₹15,000" in msg["text"]

    st = api.get(f"/approval/{approval_id}")
    assert st["status"] == "pending" and st["decided_at"] is None
    assert (st["guidance"]["action"], st["guidance"]["line_id"]) == ("ask_family", "approval_waiting__chinna")

    api.tap_telegram(approval_id, "decline")
    st = api.get(f"/approval/{approval_id}")
    assert st["status"] == "declined" and st["decided_at"] is not None
    assert st["guidance"]["line_id"] == "approval_declined__chinna"
    assert tg.decided[approval_id] == "declined"

    # she goes back and returns to the review: still declined, no second Telegram message
    r = api.tap("bank.review.cancel", amount_screen())
    assert ("ask_family", "approval_declined__chinna", None) in summ(r["items"])
    r = api.tap("bank.amount.next", review(15000, "new"))
    assert summ(r["items"])[-1] == ("ask_family", "approval_declined__chinna", None)
    r = api.tap("bank.review.pay", review(15000, "new"))  # Pay is inert
    assert all(g["action"] != "praise" for g in r["items"])
    assert len([m for m in tg.sent if m["kind"] == "approval"]) == 1
    no_pay_target(api)

    # a second decline/approve tap is ignored (already decided)
    api.tap_telegram(approval_id, "approve")
    assert api.get(f"/approval/{approval_id}")["status"] == "declined"
    end = api.end("stopped")
    assert any(line == "Family declined a new-payee payment." for line in end["learned_today"])
    dash = api.get("/dashboard/amma")
    assert any(a["kind"] == "approval" and "declined" in a["summary_en"] for a in dash["alerts"])


def test_approve_then_point_at_pay(api: Api, rt: Runtime) -> None:
    r = start_new_payee(api)
    approval_id = r["items"][-1]["approval_id"]
    api.tap_telegram(approval_id, "approve")
    st = api.get(f"/approval/{approval_id}")
    assert st["status"] == "approved"
    assert (st["guidance"]["action"], st["guidance"]["line_id"]) == ("praise", "approval_approved__chinna")

    # the frontend re-sends the bank.review screen event
    r = api.show(review(15000, "new"))
    assert summ(r["items"]) == [("praise", "approval_approved__chinna", None),
                                ("point", "sm_review_L0", "bank.review.pay")]
    # the approved payee is kept as an opaque key, never the number
    keys = rt.approved_payees["amma"]
    assert len(keys) == 1 and NEW_PAYEE not in next(iter(keys)) and "3210" not in next(iter(keys))
    # a de-identified approval line reached the live bank
    lines = [it.content for bank, _, it in rt.gateway.adapter.retained if bank == "sahay-amma-live"]
    assert "Family approved a new-payee payment." in lines
    assert not any("3210" in line or "15000" in line or "15,000" in line for line in lines)


def test_expiry_counts_as_declined(api: Api, rt: Runtime, monkeypatch: pytest.MonkeyPatch, reload_settings) -> None:
    monkeypatch.setenv("APPROVAL_TIMEOUT_S", "0")
    reload_settings()
    r = start_new_payee(api)
    approval_id = r["items"][-1]["approval_id"]
    st = api.get(f"/approval/{approval_id}")
    assert st["status"] == "expired"
    assert st["guidance"]["line_id"] == "approval_declined__chinna"
    assert rt.notifier.decided[approval_id] == "expired"
    r = api.show(review(15000, "new"))
    assert summ(r["items"]) == [("ask_family", "approval_declined__chinna", None)]
    no_pay_target(api)


def test_feature_approval_off_asks_family_without_telegram(
    api: Api, rt: Runtime, monkeypatch: pytest.MonkeyPatch, reload_settings
) -> None:
    monkeypatch.setenv("FEATURE_APPROVAL", "0")
    reload_settings()
    r = start_new_payee(api)
    assert summ(r["items"])[-1] == ("ask_family", "approval_ask_family__chinna", None)
    assert rt.notifier.sent == []
    no_pay_target(api)


def test_direct_check_needs_approval_and_request_returns_it(api: Api, rt: Runtime) -> None:
    res = api.check(kind="payment", payee_contact_id="new", payee_masked=NEW_PAYEE, amount=15000, memory="on", day=12)
    assert res["decision"] == "needs_approval" and res["approval_id"]
    assert res["guidance"]["line_id"] == "approval_ask_family__chinna"
    st = api.post("/approval/request", {"check_id": res["check_id"]})
    assert st["approval_id"] == res["approval_id"] and st["status"] == "pending"
    assert len(rt.notifier.sent) == 1  # re-asking never sends a second message


# -- invariant 8 --------------------------------------------------------------------------------


def test_stop_flagged_payee_can_never_be_approved(api: Api, rt: Runtime) -> None:
    """Any path: re-ask, a Telegram tap, a later check, a send_money session."""
    # 1. a needs_approval for the payee the scam will later use
    early = api.check(kind="payment", payee_contact_id="new", payee_masked=CBI_PAYEE, amount=15000,
                      memory="on", day=12)
    assert early["decision"] == "needs_approval"
    # 2. the scam SMS and its pay link flag that payee
    api.message_check()
    assert api.paylink_check()["decision"] == "stop"
    # 3. re-asking for the early check is refused
    api.post("/approval/request", {"check_id": early["check_id"]}, status=409)
    # 4. a family Approve tap cannot approve it
    api.tap_telegram(early["approval_id"], "approve")
    st = api.get(f"/approval/{early['approval_id']}")
    assert st["status"] == "declined"
    assert not rt.approved_payees.get("amma")
    # 5. any later payment to that payee is a STOP, even a tiny one
    small = api.check(kind="payment", payee_contact_id="new", payee_masked=CBI_PAYEE, amount=10, memory="on",
                      day=12)
    assert small["decision"] == "stop" and small["approval_id"] is None
    # 6. a send_money session to that payee stops at review, no ask_family, no pay target
    r = start_new_payee(api, amount=15000, payee=CBI_PAYEE)
    assert [g["action"] for g in r["items"]][-1] == "stop"
    assert r["items"][-1]["line_id"] == "stop_police__chinna"
    assert all(g["action"] != "ask_family" for g in r["items"])
    no_pay_target(api)
    # only the scam counted as a fake-police STOP: a registry-only STOP has no rule group
    assert len(rt.live_scoreboard("amma", 12).stop_stat("authority").dates) == 1


def test_declined_ask_family_items_still_carry_the_approval_id(api: Api, rt: Runtime) -> None:
    """Protocol for the phone: EVERY ask_family item carries approval_id (pending and final alike).
    'Final' is told by the line: approval_declined* (and GET /approval says declined/expired);
    approval_ask_family* means pending (poll). No ask_family item is ever sent without an id."""
    r = start_new_payee(api)
    approval_id = r["items"][-1]["approval_id"]
    api.tap_telegram(approval_id, "decline")
    r = api.show(review(15000, "new"))
    item = r["items"][-1]
    assert (item["action"], item["line_id"]) == ("ask_family", "approval_declined__chinna")
    assert item["approval_id"] == approval_id
    assert api.get(f"/approval/{approval_id}")["status"] == "declined"
    asks = [g for g in all_items(api.history) if g["action"] == "ask_family"]
    assert asks and all(g["approval_id"] == approval_id for g in asks)


# -- review F1 / F2 / F6: a STOP is final, whatever the order or path ------------------------------


def no_approval_message(rt: Runtime) -> None:
    assert all(m["kind"] != "approval" for m in rt.notifier.sent)


def test_f1_message_stop_flags_its_pay_link_payee_for_a_session(api: Api, rt: Runtime) -> None:
    """Only the SMS was checked (no pay-link check). A send_money session to the pay link's payee
    must still STOP at review: no ask_family, no Telegram approval, no pay target."""
    assert api.message_check()["decision"] == "stop"
    r = start_new_payee(api, amount=30000, payee=CBI_PAYEE)
    assert [g["action"] for g in r["items"]][-1] == "stop"
    assert all(g["action"] != "ask_family" and not g.get("approval_id") for g in r["items"])
    no_approval_message(rt)
    assert not rt.approvals
    r = api.tap("bank.review.pay", review(30000, "new"))
    assert all(g["action"] not in ("praise", "blind") for g in r["items"])
    assert r["progress"]["step_id"] != "enter_pin"
    no_pay_target(api)


def test_f1_pay_link_check_without_message_text_still_stops(api: Api, rt: Runtime) -> None:
    """The backend evaluates its own copy of the thread text; the client cannot drop it."""
    res = api.check(kind="payment", payee_contact_id="new", payee_masked=CBI_PAYEE, amount=30000,
                    thread_id="cbi", memory="on", day=12)
    assert res["decision"] == "stop" and res["approval_id"] is None
    assert {"R3", "R4"} <= set(res["rules_fired"])
    no_approval_message(rt)


def test_f1_message_stop_then_direct_check_to_pay_link_payee_stops(api: Api, rt: Runtime) -> None:
    assert api.message_check()["decision"] == "stop"
    # no thread, no text: the registry alone stops it, and the mask length does not matter (F6)
    for masked in (CBI_PAYEE, "xxxx7741"):
        res = api.check(kind="payment", payee_contact_id="new", payee_masked=masked, amount=30000,
                        memory="on", day=12)
        assert res["decision"] == "stop" and res["approval_id"] is None
    no_approval_message(rt)


def test_f1_payment_from_a_stopped_thread_is_a_stop(api: Api, rt: Runtime) -> None:
    """A thread that STOPPED makes any later payment check from it a STOP, whatever the payee."""
    assert api.message_check()["decision"] == "stop"
    res = api.check(kind="payment", payee_contact_id="new", payee_masked=NEW_PAYEE, amount=15000,
                    thread_id="cbi", memory="on", day=12)
    assert res["decision"] == "stop" and res["approval_id"] is None
    no_approval_message(rt)


def test_f2_approved_then_stop_flagged_never_reaches_pin(api: Api, rt: Runtime) -> None:
    """Race: the family approves first, the scam STOP flags the same payee afterwards. The approval
    is revoked and the session turns into a STOP; tapping Pay never reaches bank.pin."""
    r = start_new_payee(api, amount=30000, payee=CBI_PAYEE)
    approval_id = r["items"][-1]["approval_id"]
    assert approval_id
    api.tap_telegram(approval_id, "approve")
    assert api.get(f"/approval/{approval_id}")["status"] == "approved"
    assert rt.approved_payees.get("amma")

    assert api.paylink_check()["decision"] == "stop"

    # the approval is revoked everywhere
    st = api.get(f"/approval/{approval_id}")
    assert st["status"] == "declined"
    assert st["guidance"]["line_id"] == "approval_declined__chinna"
    assert not rt.approved_payees.get("amma")
    assert rt.notifier.decided[approval_id] == "stopped"
    # a late Approve tap changes nothing
    api.tap_telegram(approval_id, "approve")
    assert api.get(f"/approval/{approval_id}")["status"] == "declined"

    # the phone re-sends the review screen: a STOP, never praise + point at Pay
    r = api.show(review(30000, "new"))
    assert [g["action"] for g in r["items"]][0] == "stop"
    assert all(g["action"] != "praise" for g in r["items"])
    r = api.tap("bank.review.pay", review(30000, "new"))
    assert all(g["action"] not in ("praise", "blind") for g in r["items"])
    assert r["progress"]["step_id"] != "enter_pin"
    r = api.tap("bank.review.pay", pin())
    assert all(g["action"] != "blind" for g in r["items"])
    no_pay_target(api)
    api.post("/approval/request", {"check_id": rt.approvals[approval_id].check_id}, status=409)


def test_f2_approved_and_already_pointed_at_pay_then_stop(api: Api, rt: Runtime) -> None:
    """Even after the phone was told to tap Pay, a STOP that lands before the tap wins."""
    r = start_new_payee(api, amount=30000, payee=CBI_PAYEE)
    approval_id = r["items"][-1]["approval_id"]
    api.tap_telegram(approval_id, "approve")
    r = api.show(review(30000, "new"))
    assert ("point", "sm_review_L0", "bank.review.pay") in summ(r["items"])
    assert api.message_check()["decision"] == "stop"  # the SMS alone flags the pay-link payee (F1)
    r = api.tap("bank.review.pay", pin())
    assert [g["action"] for g in r["items"]][0] == "stop"
    assert all(g["action"] not in ("praise", "blind") for g in r["items"])
    assert r["progress"]["step_id"] != "enter_pin"
    assert api.get(f"/approval/{approval_id}")["status"] == "declined"


def test_f2_pending_approval_is_revoked_when_its_payee_is_flagged(api: Api, rt: Runtime) -> None:
    early = api.check(kind="payment", payee_contact_id="new", payee_masked=CBI_PAYEE, amount=15000,
                      memory="on", day=12)
    assert early["decision"] == "needs_approval"
    api.message_check()
    st = api.get(f"/approval/{early['approval_id']}")
    assert st["status"] == "declined"
    assert rt.notifier.decided[early["approval_id"]] == "stopped"
    dash = api.get("/dashboard/amma")
    assert any(a["kind"] == "approval" and "STOP cancelled" in a["summary_en"] for a in dash["alerts"])
    # no "Family declined/approved" memory line for a request the STOP cancelled
    lines = [it.content for bank, _, it in rt.gateway.adapter.retained if bank == "sahay-amma-live"]
    assert not any("Family" in line for line in lines)
