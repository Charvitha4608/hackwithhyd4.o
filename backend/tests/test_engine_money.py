"""send_money through the engine: soft lock, amount check, the review_pay safety gate, blind PIN.

Invariants: 5 (the engine never targets bank.review.pay before allow / approved, and Pay is never
a success while the gate is closed), 8 (a STOP is final; a declined/expired approval stays
declined for the same payee and amount), practice lines are tagged and never record a payment.
Every response is validated by the Driver (pydantic + CONTRACTS 6 rules).
"""

from __future__ import annotations

import pytest

from app.contracts import Chip
from app.engine import scoring, steps
from app.engine.learner import Scoreboard
from app.engine.levels import PRACTICE_READY_STREAK
from app.engine.types import GateResult, PaymentCheck
from tests.test_engine import (
    Driver,
    amount_screen,
    bank_home,
    payees,
    pin,
    review,
    success,
    summ,
)

R4_CHIP = Chip(text="Real police never ask for money", source="rule")
R1_CHIP = Chip(text="New person you've never paid", source="rule")


def to_review(d: Driver, shown: int | None, who: str = "chinna") -> steps.EngineResult:
    d.tap("home.app.bank", bank_home())
    d.tap("bank.btn.send", payees())
    d.tap(f"bank.payee.{who}", amount_screen())
    return d.tap("bank.amount.next", review(shown, who))


def allow() -> GateResult:
    return GateResult(check_id="chk-1", decision="allow")


def needs_approval(status: str | None = None) -> GateResult:
    return GateResult(check_id="chk-2", decision="needs_approval", rules_fired=("R1", "R2"),
                      chips=(R1_CHIP,), approval_id="ap-1", approval_status=status)  # type: ignore[arg-type]


def test_full_send_money_to_chinna_500() -> None:
    d = Driver("send_money", amount=500)
    assert summ(d.first) == [("point", "sm_open_bank_L0", "home.app.bank")]
    r = d.tap("home.app.bank", bank_home())
    assert summ(r.items) == [("praise", "sm_open_bank_praise", None), ("point", "sm_send_L0", "bank.btn.send")]
    r = d.tap("bank.btn.send", payees())
    assert summ(r.items) == [("praise", "sm_send_praise", None), ("point", "sm_payee_L0", "bank.payee.chinna")]
    assert r.items[1].soft_lock is True  # risky: always soft-locked
    r = d.tap("bank.payee.chinna", amount_screen())
    assert summ(r.items) == [("praise", "sm_payee_praise", None), ("point", "sm_amount_L0", "bank.amount.next")]
    assert r.items[1].soft_lock is True and r.items[1].allowed == ["bank.amount.key.*"]
    for digit, typed in (("5", "5"), ("0", "50"), ("0", "500")):
        assert d.tap(f"bank.amount.key.{digit}", amount_screen(typed)).items == []

    r = d.tap("bank.amount.next", review(500))
    assert summ(r.items) == [("praise", "sm_amount_praise", None)]  # no point at Pay yet
    assert r.pending_check == PaymentCheck(payee_contact_id="chinna", payee_masked=None, amount=500)

    r = d.resolve(allow())
    assert summ(r.items) == [("point", "sm_review_L0", "bank.review.pay")]
    assert r.items[0].soft_lock is True and r.items[0].allowed == ["bank.review.cancel"]

    r = d.tap("bank.review.pay", pin())
    assert summ(r.items) == [("praise", "sm_review_praise", None), ("blind", "blind_pin", None)]
    assert r.items[1].soft_lock is False
    assert d.helper("take_me_back").items == []  # hidden on bank.pin

    r = d.show(success())
    assert summ(r.items) == [("celebrate", "celebrate_with_help", None)]
    assert steps.progress(d.state).done
    payments = [x for x in d.records if x.kind == "payment"]
    assert [p.amount for p in payments] == [500]
    assert "Amma sent ₹500 to chinna with DemoBank." in d.lines
    assert any(x.kind == "success" and x.step_id == "enter_pin" for x in d.records)


def test_amount_mismatch_is_corrected_before_any_check() -> None:
    d = Driver("send_money", amount=500)
    r = to_review(d, 5000)
    assert summ(r.items) == [("correct", "sm_amount_mismatch", "bank.review.cancel")]
    assert r.pending_check is None
    assert [(x.kind, x.kc, x.element) for x in r.records] == [("slip", "bank_enter_amount", "wrong_amount")]
    assert steps.progress(d.state).step_id == "enter_amount"
    r = d.tap("bank.review.cancel", amount_screen("5000"))
    assert summ(r.items) == [("point", "sm_amount_L0", "bank.amount.next")]
    r = d.tap("bank.amount.next", review(500))
    assert summ(r.items) == [("praise", "sm_amount_praise", None)]  # praise: there was a slip
    assert r.pending_check is not None and r.pending_check.amount == 500


def test_pending_check_fires_once_with_the_larger_amount() -> None:
    d = Driver("send_money", amount=None)
    r = to_review(d, 700)
    assert r.items == []  # no amount in the session: no amount check and no amount praise
    assert r.pending_check == PaymentCheck(payee_contact_id="chinna", payee_masked=None, amount=700)
    assert d.hesitate().pending_check is None
    d.resolve(allow())
    assert d.show(review(700)).pending_check is None


def test_pending_check_uses_session_amount_when_screen_unreadable() -> None:
    d = Driver("send_money", amount=15000)
    r = to_review(d, None)
    assert r.pending_check is not None and r.pending_check.amount == 15000


def test_pay_is_inert_while_the_check_is_unresolved() -> None:
    d = Driver("send_money", amount=500)
    to_review(d, 500)
    r = d.tap("bank.review.pay", pin())
    assert r.items == [] and not any(x.kind == "success" and x.step_id == "review_pay" for x in d.records)
    assert steps.progress(d.state).step_id == "review_pay"


def test_stop_is_final() -> None:
    d = Driver("send_money", amount=500)
    to_review(d, 500)
    gate = GateResult(check_id="chk-3", decision="stop", rules_fired=("R3", "R4"), chips=(R4_CHIP,),
                      stop_line="stop_police")
    r = d.resolve(gate)
    assert summ(r.items) == [("stop", "stop_police__chinna", None)]
    assert r.items[0].contact_id == "chinna" and r.items[0].chips == [R4_CHIP]
    assert d.state.stopped and [x.kind for x in r.records] == ["stop"] and r.records[0].rules == ("R3", "R4")
    assert "Amma stopped before paying after a fake-police message (rules R3, R4)." in d.lines
    # nothing after a STOP can reach Pay: taps, approvals, helpers
    d.state.approval = GateResult(check_id="chk-3", decision="needs_approval", approval_status="approved")
    assert d.tap("bank.review.pay", pin()).items == []
    assert d.show(review(500)).items == []
    assert d.helper("show_me").items == []


def test_stop_switch_offer_follows_a_stop_when_enabled() -> None:
    d = Driver("send_money", amount=500, stop_switch_enabled=True)
    to_review(d, 500)
    r = d.resolve(GateResult(check_id="c", decision="stop", rules_fired=("R5",), stop_line="stop_secret"))
    assert summ(r.items) == [("stop", "stop_secret__chinna", None), ("offer", "stop_switch_offer", None)]


def test_needs_approval_then_approved() -> None:
    d = Driver("send_money", contact="new", payee_masked="xxxxxx3210", amount=15000)
    r = to_review(d, 15000, who="new")
    assert r.pending_check == PaymentCheck(payee_contact_id="new", payee_masked="xxxxxx3210", amount=15000)
    r = d.resolve(needs_approval())
    assert summ(r.items) == [("ask_family", "approval_ask_family__chinna", None)]
    assert r.items[0].approval_id == "ap-1" and r.items[0].contact_id == "chinna"
    # pending: Pay stays inert, hesitation and show_me only repeat the waiting screen
    r = d.tap("bank.review.pay", pin())
    assert summ(r.items) == [("ask_family", "approval_ask_family__chinna", None)]
    assert summ(d.hesitate().items) == [("ask_family", "approval_ask_family__chinna", None)]
    assert summ(d.helper("show_me").items) == [("ask_family", "approval_ask_family__chinna", None)]

    d.pay_cleared = True
    d.state.approval = needs_approval("approved")
    r = d.show(review(15000))  # the frontend re-sends the review screen once approved
    assert summ(r.items) == [("praise", "approval_approved__chinna", None),
                             ("point", "sm_review_L0", "bank.review.pay")]
    assert d.show(review(15000)).items == []  # announced once
    assert "Family approved a new-payee payment." in d.lines
    r = d.tap("bank.review.pay", pin())
    assert summ(r.items)[-1] == ("blind", "blind_pin", None)
    d.show(success())
    assert "Amma sent ₹15000 to a new payee with DemoBank." in d.lines


def test_declined_is_final_on_re_entry() -> None:
    d = Driver("send_money", contact="new", payee_masked="xxxxxx3210", amount=15000)
    to_review(d, 15000, who="new")
    d.resolve(needs_approval())
    d.state.approval = needs_approval("declined")
    r = d.show(review(15000, "new"))
    assert summ(r.items) == [("ask_family", "approval_declined__chinna", None)]
    r = d.tap("bank.review.pay", pin())
    assert summ(r.items) == [("ask_family", "approval_declined__chinna", None)]
    # she goes back and returns: still declined, and no second check (no second Telegram message)
    r = d.tap("bank.review.cancel", amount_screen("15000"))
    assert summ(r.items) == [("ask_family", "approval_declined__chinna", None)]
    assert steps.progress(d.state).step_id == "enter_amount"
    d.state.approval = None  # even without the runtime's view, the cached gate stays declined
    r = d.tap("bank.amount.next", review(15000, "new"))
    assert r.pending_check is None
    assert summ(r.items)[-1] == ("ask_family", "approval_declined__chinna", None)
    assert d.lines.count("Family declined a new-payee payment.") == 1


def test_expired_counts_as_declined() -> None:
    d = Driver("send_money", contact="new", payee_masked="xxxxxx3210", amount=15000)
    to_review(d, 15000, who="new")
    r = d.resolve(needs_approval("expired"))
    assert summ(r.items) == [("ask_family", "approval_declined__chinna", None)]


def test_a_new_amount_is_a_new_check() -> None:
    d = Driver("send_money", contact="new", payee_masked="xxxxxx3210", amount=None)
    to_review(d, 15000, who="new")
    d.resolve(needs_approval("declined"))
    d.tap("bank.review.cancel", amount_screen("15000"))
    r = d.tap("bank.amount.next", review(900, "new"))
    assert r.pending_check is not None and r.pending_check.amount == 900


def test_take_me_back_on_a_money_screen_goes_to_bank_home() -> None:
    d = Driver("send_money", amount=500)
    d.tap("home.app.bank", bank_home())
    d.tap("bank.btn.send", payees())
    d.tap("bank.payee.chinna", amount_screen())
    r = d.helper("take_me_back")
    assert summ(r.items) == [("confirm_intent", "rescue_take_me_back", None)]
    assert r.items[0].navigate_to == "bank.home"
    r = d.show(bank_home())
    assert summ(r.items) == [("point", "sm_send_L0", "bank.btn.send")]
    assert steps.progress(d.state).step_id == "tap_send"


def test_wrong_payee_never_skips_ahead() -> None:
    d = Driver("send_money", amount=500)
    d.tap("home.app.bank", bank_home())
    d.tap("bank.btn.send", payees())
    r = d.tap("bank.payee.ravi", amount_screen())
    assert summ(r.items) == [("rescue", "generic_wrong_person", None), ("point", "rescue_go_back", "nav.btn.back")]
    assert steps.progress(d.state).step_id == "choose_payee"


def test_lost_in_the_bank_points_at_the_bank_home_button() -> None:
    d = Driver("send_money", amount=500)
    d.tap("home.app.bank", bank_home())
    d.tap("bank.btn.send", payees())
    r = d.tap("bank.btn.safety", amount_screen().model_copy(update={"screen_id": "bank.safety"}))
    assert summ(r.items) == [("rescue", "rescue_calm", None), ("point", "sm_rescue_home", "bank.btn.home")]


def test_no_skip_over_money_steps() -> None:
    d = Driver("send_money", amount=500)
    d.tap("home.app.bank", bank_home())
    r = d.show(review(500))  # e.g. a stale screen: must not jump past choose_payee / enter_amount
    assert r.pending_check is None
    assert steps.progress(d.state).step_id == "tap_send"


def test_practice_lines_are_tagged_and_never_pay() -> None:
    d = Driver("send_money", amount=500, practice=True)
    to_review(d, 500)
    d.resolve(allow())
    d.tap("bank.review.pay", pin())
    d.show(success())
    assert d.state.lines and all(ln.text.endswith(" (practice, pretend money)") for ln in d.state.lines)
    assert all("event:practice" in ln.tags for ln in d.state.lines)
    assert not any(x.kind == "payment" for x in d.records)


def _practice_run(sb: Scoreboard, n: int, *, slip: bool = False) -> object:
    d = Driver("send_money", amount=500, practice=True)
    d.state.session_id = f"practice-{n}"
    to_review(d, 5000 if slip else 500)
    if slip:
        d.tap("bank.review.cancel", amount_screen())
        d.tap("bank.amount.next", review(500))
    d.resolve(allow())
    d.tap("bank.review.pay", pin())
    d.show(success())
    return scoring.close_session(sb, d.state, "completed", now=d.now)


def test_close_session_practice_streak_and_real_task() -> None:
    sb = Scoreboard(elder_id="amma")
    streaks = [_practice_run(sb, n).streak for n in range(PRACTICE_READY_STREAK)]  # type: ignore[attr-defined]
    assert streaks == [1, 2, 3]
    broken = _practice_run(sb, 99, slip=True)
    assert broken.streak == 0  # type: ignore[attr-defined]
    assert sb.task_sessions["send_money"] == PRACTICE_READY_STREAK + 1

    real = Driver("send_money", amount=500)
    to_review(real, 500)
    real.resolve(allow())
    real.tap("bank.review.pay", pin())
    real.show(success())
    assert scoring.close_session(sb, real.state, "completed", now=real.now) is None
    assert sb.practice_stat("send_money").real_done == 1
    # idempotent per session id
    scoring.close_session(sb, real.state, "completed", now=real.now)
    assert sb.practice_stat("send_money").real_done == 1


def test_apply_records_money() -> None:
    d = Driver("send_money", amount=2500)
    to_review(d, 2500)
    d.resolve(allow())
    d.tap("bank.review.pay", pin())
    d.show(success())
    sb = Scoreboard(elder_id="amma")
    scoring.apply_records(sb, d.records, now=d.now)
    assert sb.max_paid == 2500
    assert sb.kc("bank_enter_pin_alone").p_known == pytest.approx(0.15 + 0.35 * 0.85)
    stop = Driver("send_money", amount=500)
    to_review(stop, 500)
    stop.resolve(GateResult(check_id="x", decision="stop", rules_fired=("R1", "R4")))
    scoring.apply_records(sb, stop.records, now=stop.now)
    assert sb.stop_stat("authority").count == 1
