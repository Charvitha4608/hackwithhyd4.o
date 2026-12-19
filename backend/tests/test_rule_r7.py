"""Rule R7 "unusual for this person" (docs/CONTRACTS.md 11): memory of what she usually sends each
family contact turns a huge payment to a trusted person into an Approve/Decline request.

Why it exists: R1 never fires for a trusted contact, so before R7 a payment of any size to Chinna
was allowed. R7 can only ADD a check: a STOP stays a STOP (invariant 8) and the new-payee rules
are unchanged. The history comes from her scoreboard, so memory OFF = no history = no R7.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from app.contracts import NEW_PAYEE_SLOT
from app.data import load_family, load_safety_keywords, load_scam_messages
from app.engine.learner import NEW_PAYEE, PayeeStat, Scoreboard, apply_payment
from app.memory.gateway import APPROVED_UNUSUAL_LINE, DECLINED_UNUSUAL_LINE
from app.memory.scoreboard_store import save_scoreboard
from app.runtime import Runtime
from app.safety.rules import (
    PERSON_FACTOR,
    PERSON_FLOOR,
    PERSON_MIN_PAYMENTS,
    RULE_IDS,
    STOP_RULES,
    SafetyInput,
    evaluate,
    unusual_for_person,
)
from app.safety.templates import RULE_CHIP_ORDER, RULE_CHIP_TEXT, person_amount_chip
from tests.api_helpers import NEW_PAYEE as NEW_PAYEE_MASKED
from tests.api_helpers import Api, day12_state
from tests.conftest_runtime import api, client, rt, state_dir  # noqa: F401

KW = load_safety_keywords()
CBI = load_scam_messages()["cbi"].text
D = [date(2026, 11, 27), date(2026, 11, 30), date(2026, 12, 4)]
R7_CHIP = "Much more than you usually send this person"
PERSON_CHIP = "You usually send Arjun up to ₹2,000 (3 payments); this is ₹20,000"


def pay(contact: str | None = "chinna", amount: int | None = 20000, *, count: int = 3, biggest: int = 2000,
        text: str | None = None, masked: bool = False) -> SafetyInput:
    fam = load_family()
    return SafetyInput(
        kind="payment",
        payee_contact_id=contact,
        payee_key=f"key-{contact}" + ("-masked" if masked else ""),
        amount=amount,
        message_text=text,
        usual_max_payment=fam.elder("amma").usual_max_payment,
        approval_threshold=fam.approval_threshold,
        payee_payment_count=count,
        payee_max_paid=biggest,
        trusted_payees=fam.trusted_payees,
    )


# -- the pure rule ------------------------------------------------------------------------------


def test_defaults_are_the_agreed_ones() -> None:
    assert (PERSON_MIN_PAYMENTS, PERSON_FACTOR, PERSON_FLOOR) == (2, 3, 1000)
    assert "R7" in RULE_IDS and "R7" not in STOP_RULES  # R7 asks family; it is never a STOP
    assert NEW_PAYEE == NEW_PAYEE_SLOT


@pytest.mark.parametrize(
    ("contact", "amount", "count", "biggest", "fires"),
    [
        ("chinna", 20000, 3, 2000, True),
        ("chinna", 6001, 3, 2000, True),     # just above 3 x 2,000
        ("chinna", 6000, 3, 2000, False),    # exactly 3 x is still usual enough
        ("chinna", 900, 2, 200, False),      # 4.5 x, but under the ₹1,000 floor
        ("chinna", 1001, 2, 200, True),      # over both
        ("chinna", 20000, 1, 2000, False),   # one earlier payment is not a habit
        ("chinna", 20000, 0, 0, False),      # no history (memory OFF / never paid)
        ("new", 20000, 3, 2000, False),      # a new payee has no per-person history
        (None, 20000, 3, 2000, False),
        ("chinna", None, 3, 2000, False),    # amount unreadable: R1/R2 handle that
    ],
)
def test_unusual_for_person(contact: str | None, amount: int | None, count: int, biggest: int,
                            fires: bool) -> None:
    assert unusual_for_person(contact, amount, count, biggest) is fires


def test_trusted_person_huge_amount_now_asks_family() -> None:
    res = evaluate(pay(), KW)
    assert res.decision == "needs_approval"
    assert "R7" in res.rules_fired and "R1" not in res.rules_fired


def test_without_history_a_trusted_person_is_allowed_as_before() -> None:
    assert evaluate(pay(count=0, biggest=0), KW).decision == "allow"
    assert evaluate(pay(amount=1500), KW).decision == "allow"  # usual amount


def test_a_stop_always_beats_r7() -> None:
    res = evaluate(pay(text=CBI), KW)
    assert res.decision == "stop" and "R7" in res.rules_fired


def test_new_payee_rules_are_unchanged() -> None:
    res = evaluate(pay(contact="new", amount=15000, count=0, biggest=0, masked=True), KW)
    assert res.decision == "needs_approval" and set(res.rules_fired) == {"R1", "R2"}


# -- the scoreboard keeps a per-person history ----------------------------------------------------


def test_apply_payment_tracks_each_family_contact_but_never_new_payees() -> None:
    sb = Scoreboard(elder_id="amma")
    apply_payment(sb, 1000, contact_id="chinna", on=D[0])
    apply_payment(sb, 2000, contact_id="chinna", on=D[1])
    apply_payment(sb, 500, contact_id="chinna", on=D[2])
    apply_payment(sb, 9000, contact_id="new", on=D[2])
    apply_payment(sb, 300, on=D[2])  # no contact: only max_paid
    stat = sb.payee_stat("chinna")
    assert (stat.count, stat.max_amount, stat.last_seen) == (3, 2000, D[2])
    assert set(sb.paid_to) == {"chinna"}
    assert sb.payee_stat("new").count == 0 and sb.payee_stat(None).count == 0
    assert sb.max_paid == 9000
    assert Scoreboard.from_dict(sb.to_dict()).paid_to == sb.paid_to


def test_old_scoreboard_files_without_paid_to_still_load() -> None:
    raw = Scoreboard(elder_id="amma").to_dict()
    del raw["paid_to"]
    assert Scoreboard.from_dict(raw).paid_to == {}


def test_committed_day12_bank_knows_amma_pays_chinna() -> None:
    from app.memory.scoreboard_store import load_scoreboard

    sb = load_scoreboard("sahay-amma-day12", "amma")
    stat = sb.payee_stat("chinna")
    assert stat.count >= PERSON_MIN_PAYMENTS and stat.max_amount == 2000


# -- chips ----------------------------------------------------------------------------------------


def test_person_chip_and_rule_chip_wording() -> None:
    sb = Scoreboard(elder_id="amma", paid_to={"chinna": PayeeStat(dates=list(D), max_amount=2000)})
    chip = person_amount_chip(sb, "chinna", "Arjun", 20000)
    assert chip is not None
    assert (chip.text, chip.source, chip.proof_count, chip.last_seen) == (PERSON_CHIP, "own", 3, D[2])
    assert person_amount_chip(None, "chinna", "Arjun", 20000) is None
    assert person_amount_chip(Scoreboard(elder_id="amma"), "chinna", "Arjun", 20000) is None
    assert RULE_CHIP_TEXT["R7"] == R7_CHIP and "R7" in RULE_CHIP_ORDER


# -- over HTTP ------------------------------------------------------------------------------------


def chinna_history(state_dir: Path) -> None:
    sb = day12_state(state_dir)
    sb.paid_to = {"chinna": PayeeStat(dates=list(D), max_amount=2000)}
    save_scoreboard("sahay-amma-day12", sb, state_dir)


def chinna_check(api: Api, *, amount: int = 20000, memory: str = "on") -> dict:
    return api.check(kind="payment", payee_contact_id="chinna", amount=amount, memory=memory, day=12)


def test_api_unusual_amount_to_chinna_asks_chinna(api: Api, rt: Runtime, state_dir: Path) -> None:
    chinna_history(state_dir)
    res = chinna_check(api)
    assert res["decision"] == "needs_approval" and "R7" in res["rules_fired"] and res["approval_id"]
    chips = [(c["source"], c["text"]) for c in res["chips"]]
    assert ("rule", R7_CHIP) in chips and ("own", PERSON_CHIP) in chips
    g = res["guidance"]
    assert (g["action"], g["line_id"], g["contact_id"]) == ("ask_family", "approval_ask_family__chinna", "chinna")
    sent = rt.notifier.sent
    assert len(sent) == 1 and sent[0]["kind"] == "approval" and sent[0]["has_keyboard"] is True
    assert "Arjun" in sent[0]["text"] and "₹20,000" in sent[0]["text"] and PERSON_CHIP in sent[0]["text"]

    api.tap_telegram(res["approval_id"], "decline")
    assert api.get(f"/approval/{res['approval_id']}")["status"] == "declined"
    dash = api.get("/dashboard/amma")
    assert any(a["kind"] == "approval" and "much larger than usual" in a["summary_en"] for a in dash["alerts"])
    lines = [it.content for bank, _, it in rt.gateway.adapter.retained if bank == "sahay-amma-live"]
    assert DECLINED_UNUSUAL_LINE in lines
    assert not any("20000" in ln or "20,000" in ln for ln in lines)  # never the amount


def test_api_usual_amount_to_chinna_is_allowed(api: Api, rt: Runtime, state_dir: Path) -> None:
    chinna_history(state_dir)
    res = chinna_check(api, amount=1500)
    assert res["decision"] == "allow" and rt.notifier.sent == []


def test_api_memory_off_has_no_history_so_no_r7(api: Api, rt: Runtime, state_dir: Path) -> None:
    chinna_history(state_dir)
    res = chinna_check(api, memory="off")
    assert res["decision"] == "allow" and "R7" not in res["rules_fired"]


def test_api_approved_unusual_payment_is_remembered_without_amount(api: Api, rt: Runtime, state_dir: Path) -> None:
    chinna_history(state_dir)
    res = chinna_check(api)
    api.tap_telegram(res["approval_id"], "approve")
    lines = [it.content for bank, _, it in rt.gateway.adapter.retained if bank == "sahay-amma-live"]
    assert APPROVED_UNUSUAL_LINE in lines


def test_api_new_payee_flow_is_unchanged(api: Api, rt: Runtime, state_dir: Path) -> None:
    chinna_history(state_dir)
    res = api.check(kind="payment", payee_contact_id="new", payee_masked=NEW_PAYEE_MASKED, amount=15000,
                    memory="on", day=12)
    assert res["decision"] == "needs_approval" and "R7" not in res["rules_fired"]


def test_session_walk_to_review_asks_family_and_pay_stays_inert(api: Api, rt: Runtime, state_dir: Path) -> None:
    """The engine's review_pay gate reaches the same R7 decision as a direct check (one pipeline)."""
    from tests.api_helpers import all_items

    chinna_history(state_dir)
    api.start("send_money", contact_id="chinna", amount=20000, day=12)
    r = api.walk_to_review(20000, "chinna")
    ask = r["items"][-1]
    assert (ask["action"], ask["line_id"]) == ("ask_family", "approval_ask_family__chinna")
    assert ("own", PERSON_CHIP) in [(c["source"], c["text"]) for c in ask["chips"]]
    # invariant 5: nothing points at Pay before the family answered
    assert all(g.get("target_element_id") != "bank.review.pay" for g in all_items(api.history))
