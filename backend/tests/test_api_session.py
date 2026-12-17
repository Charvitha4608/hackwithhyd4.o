"""Sessions over HTTP (DEMO_SCRIPT Beats 2, 3, 5): the runtime around the engine.

Invariants: 6 (fakes only), 7 (live sessions retain to sahay-<elder>-live, never a demo bank),
memory OFF = zero Hindsight calls and no memory chips, live state per (elder, day).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.memory.banks import is_demo_bank
from app.runtime import Runtime
from app.sim.phone import PhoneSim
from tests.api_helpers import (
    CBI_PAYEE,
    Api,
    all_chips,
    all_items,
    call,
    contact_page,
    day12_state,
    favourites,
    keypad,
    pin,
    recents,
    success,
    summ,
)
from tests.conftest_runtime import api, client, rt, state_dir  # noqa: F401

COMMUNITY_STAR = "Other elders often slip onto the clock here (simulated cohort)"
CLOCK_SLIP = "tapped the clock icon (Recents) next to the star at step find_star"


def beat2(api: Api) -> dict:
    """Day 1, memory ON: voice -> start -> the Recents slip -> rescue -> ... -> celebrate -> end."""
    voice = api.post("/voice/intent_text", {"elder_id": "amma", "text": "video call chinna"})
    assert voice["intent"] == "video_call" and voice["contact_id"] == "chinna"
    assert voice["guidance"]["action"] == "confirm_intent"
    assert voice["guidance"]["line_id"] == "confirm_video_call__chinna"

    start = api.start("video_call", day=1)
    assert [p["hint_level"] for p in start["plan"]] == [0, 0, 0, 0]
    assert summ(start["items"]) == [("point", "vc_open_phone_L0", "home.app.phone")]
    assert start["items"][0]["wait_ms_before_hint"] == 0
    trace = start["memory_trace"]
    # day-1 demo bank, live bank, family bank, community bank: one recall each
    assert trace["mode"] == "on" and trace["source"] == "hindsight" and trace["hindsight_calls"] == 4
    assert any(r["bank_id"] == "sahay-community" for r in trace["recalled"])

    r = api.tap("home.app.phone", keypad())
    assert summ(r["items"]) == [("praise", "vc_open_phone_praise", None),
                                ("point", "vc_star_L0", "phone.tab.favourites")]
    assert [c["text"] for c in r["items"][1]["chips"]] == [COMMUNITY_STAR]
    assert r["memory_trace"]["hindsight_calls"] == 0  # no recall inside the tap loop

    r = api.tap("phone.tab.recents", recents())
    assert summ(r["items"]) == [("rescue", "rescue_calm", None),
                                ("point", "vc_fix_clock", "phone.tab.favourites")]
    chips = r["items"][1]["chips"]
    assert [(c["source"], c["text"]) for c in chips] == [("community", COMMUNITY_STAR)]
    assert any(CLOCK_SLIP in line for line in r["memory_trace"]["retained"])

    r = api.tap("phone.tab.favourites", favourites(), wait_ms=7000)
    assert summ(r["items"]) == [("praise", "vc_star_praise", None),
                                ("point", "vc_contact_L0__chinna", "phone.fav.chinna")]

    r = api.tap("phone.fav.chinna", contact_page())
    assert summ(r["items"]) == [("praise", "vc_contact_praise__chinna", None),
                                ("point", "vc_video_L0", "phone.contact.btn.video")]
    assert [c["source"] for c in r["items"][1]["chips"]] == ["community"]

    r = api.tap("phone.contact.btn.video", call("video"))
    assert summ(r["items"]) == [("praise", "vc_video_praise", None), ("celebrate", "celebrate_with_help", None)]
    assert r["progress"]["done"] is True

    end = api.end("completed")
    assert end["written"] is True and end["bank_id"] == "sahay-amma-live"
    assert any(CLOCK_SLIP in line and "rescued after" in line for line in end["learned_today"])
    return end


def test_beat2_day1_over_http(api: Api, rt: Runtime) -> None:
    beat2(api)
    retained_banks = {bank for bank, _, _ in rt.gateway.adapter.retained}
    assert retained_banks == {"sahay-amma-live"}
    assert not any(is_demo_bank(b) for b in retained_banks)
    assert rt.intent.llm.calls  # the voice step used the (fake) LLM; scam beats must not


def test_day12_in_same_process_is_unaffected_by_day1_live_slip(api: Api, rt: Runtime, state_dir: Path) -> None:
    day12_state(state_dir)
    beat2(api)  # Day 1 live slip onto Recents (count 1 on the Day-1 live board)

    start = api.start("video_call", day=12)
    assert [p["hint_level"] for p in start["plan"]] == [3, 2, 3, 2]
    first = start["items"][0]
    assert (first["action"], first["line_id"], first["wait_ms_before_hint"], first["hint_level"]) == \
        ("point", None, None, 3)
    r = api.tap("home.app.phone", keypad(), hint_shown=False)
    assert summ(r["items"]) == [("warn", "vc_warn_clock", "phone.tab.favourites")]
    own = [c for c in r["items"][0]["chips"] if c["source"] == "own"]
    assert len(own) == 1 and own[0]["proof_count"] == 5  # the demo bank's 5, not 6
    assert own[0]["last_seen"] is not None
    api.tap("phone.tab.favourites", favourites(), hint_shown=False)
    api.tap("phone.fav.chinna", contact_page(), hint_shown=False)
    r = api.tap("phone.contact.btn.video", call("video"), hint_shown=False)
    assert summ(r["items"]) == [("celebrate", "celebrate_alone", None)]
    assert not [c for c in all_chips(api.history[-5:]) if c["source"] == "community"]


def test_beat5_memory_off_makes_no_memory_calls(api: Api, rt: Runtime, state_dir: Path) -> None:
    day12_state(state_dir)
    fake = rt.gateway.adapter
    start = api.start("video_call", day=12, memory="off")
    assert [p["hint_level"] for p in start["plan"]] == [0, 0, 0, 0]
    api.tap("home.app.phone", keypad())
    api.tap("phone.tab.recents", recents())
    api.tap("phone.tab.favourites", favourites())
    api.tap("phone.fav.chinna", contact_page())
    api.tap("phone.contact.btn.video", call("video"))
    for resp in api.history:
        trace = resp["memory_trace"]
        assert trace == {"mode": "off", "recalled": [], "retained": [], "hindsight_calls": 0, "source": "off"}
    assert all_chips(api.history) == []
    assert "warn" not in [g["action"] for g in all_items(api.history)]
    end = api.end("completed")
    assert end["written"] is False and end["bank_id"] is None
    assert fake.total_calls == 0
    # the live scoreboard is untouched (no scoreboard read or written with memory off)
    assert ("amma", 12) not in rt.live_scoreboards


def test_abandoned_without_taps_writes_nothing(api: Api, rt: Runtime) -> None:
    api.start("video_call", day=1)
    end = api.end("abandoned")
    assert end["written"] is False and end["learned_today"] == [] and end["retained_lines"] == 0
    assert rt.gateway.adapter.retained == []
    assert rt.live_scoreboard("amma", 1).is_newcomer("video_call")
    # a second end is idempotent
    assert api.end("completed") == end


def test_abandoned_after_a_tap_is_remembered(api: Api, rt: Runtime) -> None:
    api.start("video_call", day=1)
    api.tap("home.app.phone", keypad())
    end = api.end("abandoned")
    assert end["written"] is True
    assert not rt.live_scoreboard("amma", 1).is_newcomer("video_call")


def test_not_found_and_validation(api: Api) -> None:
    api.post("/session/start", {"elder_id": "nobody", "task_id": "video_call", "contact_id": "chinna"},
             status=404)
    api.post("/session/start", {"elder_id": "amma", "task_id": "video_call", "contact_id": "nobody"}, status=404)
    api.post("/session/start", {"elder_id": "amma", "task_id": "video_call"}, status=422)
    api.post("/session/start", {"elder_id": "amma", "task_id": "stop_switch"}, status=409)
    api.post("/session/event", {"session_id": "live-00000000", "type": "hesitation", "t_ms": 1}, status=404)
    api.post("/session/end", {"session_id": "live-00000000", "outcome": "completed"}, status=404)


def test_practice_ready_after_three_clean_runs(api: Api, rt: Runtime) -> None:
    for run in range(3):
        api.start("send_money", day=1, amount=500, practice=True)
        r = api.walk_to_review(500, "chinna")
        # trusted payee, small amount -> allow -> the engine points at Pay (she presses it)
        assert r["items"][-1]["action"] == "point"
        assert r["items"][-1]["target_element_id"] == "bank.review.pay"
        r = api.tap("bank.review.pay", pin())
        assert r["items"][-1]["action"] == "blind"
        r = api.show(success())
        assert r["items"][-1]["action"] == "celebrate"
        end = api.end("completed")
        # every run is written: runs 2 and 3 produce the same lines as run 1, and the live-bank
        # recall at their start handed run 1's lines back, but our own fresh lines are kept
        assert end["written"] is True and end["retained_lines"] == len(end["learned_today"]) > 0
        if run < 2:
            assert end["next"] is None
    assert end["next"]["action"] == "offer" and end["next"]["line_id"] == "practice_ready__chinna"
    assert end["next"]["chips"][0]["text"] == "3 practice runs in a row without a slip"
    dash = api.get("/dashboard/amma")
    assert dash["practice"]["send_money"] == "ready"
    lines = [it.content for _, _, it in rt.gateway.adapter.retained]
    assert lines and all(line.endswith("(practice, pretend money)") for line in lines)
    docs = {doc for _, doc, _ in rt.gateway.adapter.retained}
    assert len(docs) == 3 and all(d.startswith("session-") for d in docs)  # one document per run


# ---------------------------------------------------------------------------
# Answer offers (tick / cross): the tick is a plain POST /session/start; the cross sends nothing
# ---------------------------------------------------------------------------


def _three_clean_practice_runs(api: Api) -> dict:
    end: dict = {}
    for _ in range(3):
        api.start("send_money", day=1, amount=500, practice=True)
        api.walk_to_review(500, "chinna")
        api.tap("bank.review.pay", pin())
        api.show(success())
        end = api.end("completed")
    return end


def test_practice_ready_tick_starts_a_real_ten_rupee_payment(api: Api, rt: Runtime) -> None:
    offer = _three_clean_practice_runs(api)["next"]
    assert (offer["action"], offer["line_id"], offer["contact_id"]) == ("offer", "practice_ready__chinna", "chinna")
    # tick = POST /session/start {task send_money, contact = the offer's contact_id, amount 10, practice false}
    start = api.start("send_money", contact_id=offer["contact_id"], amount=10, day=1, practice=False)
    assert start["task_id"] == "send_money"
    r = api.walk_to_review(10, "chinna")
    last = r["items"][-1]  # trusted payee, ₹10 -> allow -> the engine points at Pay (she presses it)
    assert (last["action"], last["target_element_id"]) == ("point", "bank.review.pay")
    api.tap("bank.review.pay", pin())
    r = api.show(success())
    assert r["items"][-1]["action"] == "celebrate"
    end = api.end("completed")
    assert end["written"] is True and end["next"] is None
    assert api.get("/dashboard/amma")["practice"]["send_money"] == "real"


def test_stop_switch_offer_tick_starts_the_stop_switch_task(
    api: Api, rt: Runtime, monkeypatch: pytest.MonkeyPatch, reload_settings
) -> None:
    monkeypatch.setenv("FEATURE_STOP_SWITCH", "1")
    reload_settings()
    assert api.paylink_check()["decision"] == "stop"  # the SMS pay link flags the payee
    phone = PhoneSim(screen="home.main")
    api.start("send_money", contact_id="new", payee_masked=CBI_PAYEE, amount=30000, day=12)
    for el in ("home.app.bank", "bank.btn.send", "bank.payee.new"):
        api.tap(el, phone.tap(el))
    phone.type_amount("30000")
    r = api.tap("bank.amount.next", phone.tap("bank.amount.next"))
    assert [(a, line) for a, line, _ in summ(r["items"])][-2:] == [("stop", "stop_police__chinna"),
                                                                    ("offer", "stop_switch_offer")]
    assert api.end("stopped")["written"] is True
    # tick (after the STOP screen is closed): the phone goes home, then POST /session/start stop_switch
    start = api.start("stop_switch", contact_id=None, day=12)
    assert summ(start["items"]) == [("point", "sm_open_bank_L0", "home.app.bank")]
    phone = PhoneSim(screen="home.main")
    r: dict = {}
    for el in ("home.app.bank", "bank.btn.safety", "bank.safety.stop_switch"):
        r = api.tap(el, phone.tap(el))
    assert phone.screen == "bank.safety.on" and r["items"][-1]["action"] == "celebrate"
    assert api.end("completed")["written"] is True


def test_unprompted_credit_after_a_warn_with_hint_shown_false(api: Api, rt: Runtime, state_dir: Path) -> None:
    """The phone sends hint_shown=false for a tap after a 'warn' (a caution, not the hint): the
    step still counts as done alone, and the session can end with celebrate_alone."""
    board = day12_state(state_dir)
    before = board.kcs["find_star"].unprompted if "find_star" in board.kcs else 0
    api.start("video_call", day=12)
    r = api.tap("home.app.phone", keypad(), hint_shown=False)
    assert summ(r["items"]) == [("warn", "vc_warn_clock", "phone.tab.favourites")]
    r = api.tap("phone.tab.favourites", favourites(), hint_shown=False)
    assert any("completed step find_star alone" in line for line in r["memory_trace"]["retained"])
    api.tap("phone.fav.chinna", contact_page(), hint_shown=False)
    r = api.tap("phone.contact.btn.video", call("video"), hint_shown=False)
    assert summ(r["items"]) == [("celebrate", "celebrate_alone", None)]
    assert rt.live_scoreboard("amma", 12).kcs["find_star"].unprompted == before + 1  # unprompted credit
