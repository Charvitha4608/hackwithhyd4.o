"""PhoneSim (app/sim/phone.py) mirrors the browser phone, and the engine accepts its snapshots.

Why these tests matter: the replay builds the demo banks from PhoneSim's after-screens. If PhoneSim
drifted from frontend/src/phone/transitions.ts (or reported ids outside CONTRACTS section 2), the
cached scoreboards would describe a phone that does not exist. So this file parses the frontend's
transition table, its self-check walks and the CONTRACTS catalogue as TEXT and compares.
"""

from __future__ import annotations

import re
from datetime import date

import pytest

from app.config import REPO_ROOT, SimClock
from app.contracts import ScreenSnapshot, SessionEvent
from app.data import load_task
from app.engine import steps
from app.engine.learner import Scoreboard
from app.engine.scoring import apply_records
from app.engine.types import ChipBook, GateResult
from app.lines import LineBook
from app.sim import phone as P
from app.sim.phone import PayLink, PhoneSim

TRANSITIONS_TS = REPO_ROOT / "frontend" / "src" / "phone" / "transitions.ts"
CHECK_TS = REPO_ROOT / "frontend" / "src" / "phone" / "transitions.check.ts"
CONTRACTS_MD = REPO_ROOT / "docs" / "CONTRACTS.md"
CBI = PayLink(amount=30000, payee_masked="xxxxxx7741")
CLOCK = SimClock(date(2026, 11, 25))
SLUG = r"[a-z][a-z0-9_]{0,39}"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _catalogue_patterns() -> list[re.Pattern[str]]:
    """Element ids of CONTRACTS section 2 as regexes (<contact_id> / <thread_id> = any slug,
    `x.0`...`9` = any digit)."""
    text = CONTRACTS_MD.read_text(encoding="utf-8")
    section = text.split("## 2. Screen and element catalogue", 1)[1].split("## 3.", 1)[0]
    out: list[re.Pattern[str]] = []
    for token in re.findall(r"`([^`]+)`", section):
        if not re.fullmatch(r"[a-z][a-z0-9_]*(\.[a-z0-9_<>]+){2,3}", token) or token.startswith("sahay."):
            continue
        rx = re.escape(token)
        rx = re.sub(r"<[a-z_]+>", SLUG, rx.replace(r"\<", "<").replace(r"\>", ">"))
        out.append(re.compile(rx))
        if token.endswith(".0"):
            out.append(re.compile(re.escape(token[:-1]) + "[0-9]"))
    return out


def _all_snapshots() -> list[ScreenSnapshot]:
    """Every screen in several states (params, inbox, toggles) the replay can produce."""
    ctx = P.Context(paylinks={"cbi": CBI, "bank_otp": None})
    inbox = ("cbi", "bank_otp")
    locs = [P.location_for(s, {"contact_id": "chinna", "amount": "500", "thread_id": "cbi"}) for s in P.SCREEN_IDS]
    locs += [
        P.location_for("phone.keypad", {"dialed": "1930"}),
        P.location_for("call.voice.ringing", {"contact_id": None, "muted": True, "camera_off": True}),
        P.location_for("bank.amount", {"contact_id": "new", "payee_masked": "xxxxxx3210", "amount": ""}),
        P.location_for("bank.review", {"contact_id": "new", "amount": "30000"}),
        P.location_for("messages.thread", {"thread_id": "bank_otp"}),
        P.location_for("phone.contact", {}),
    ]
    return [P.render(loc, ctx, inbox=inbox) for loc in locs]


def _ts_block(text: str, start_marker: str, end_marker: str) -> str:
    return text.split(start_marker, 1)[1].split(end_marker, 1)[0]


def _ts_rules() -> tuple[dict[str, list[str]], list[str]]:
    """{screen: [match patterns in order]} and the GLOBAL_RULES matches, parsed from transitions.ts."""
    text = TRANSITIONS_TS.read_text(encoding="utf-8")
    shared = {
        "PHONE_TAB_RULES": re.findall(r"match: '([^']+)'", _ts_block(text, "const PHONE_TAB_RULES", "]\n")),
        "CALL_RULES": re.findall(r"match: '([^']+)'", _ts_block(text, "const CALL_RULES", "\n]\n")),
        "BANK_HOME_RULE": re.findall(r"match: '([^']+)'", _ts_block(text, "const BANK_HOME_RULE", "\n}\n")),
    }
    table = _ts_block(text, "export const TRANSITIONS", "export const GLOBAL_RULES")
    rules: dict[str, list[str]] = {}
    current: str | None = None
    for line in table.splitlines():
        head = re.match(r"^  '([a-z.]+)': ?(.*)$", line)
        if head:
            current = head.group(1)
            rules[current] = []
            rest = head.group(2)
            for name in shared:
                if re.search(rf"\b{name}\b", rest):
                    rules[current] += shared[name]
            continue
        if current is None:
            continue
        m = re.search(r"match: '([^']+)'", line)
        if m:
            rules[current].append(m.group(1))
        for name in shared:
            if re.search(rf"(\.\.\.{name}\b|^\s*{name},)", line):
                rules[current] += shared[name]
    global_rules = re.findall(r"match: '([^']+)'", _ts_block(text, "export const GLOBAL_RULES", "\n]\n"))
    return rules, global_rules


def _ts_parent() -> dict[str, str | None]:
    text = TRANSITIONS_TS.read_text(encoding="utf-8")
    block = _ts_block(text, "export const PARENT", "\n}\n")
    return {k: (None if v == "null" else v.strip("'"))
            for k, v in re.findall(r"'([a-z.]+)': ('[a-z.]+'|null)", block)}


def _ts_walks() -> list[dict]:
    """WALKS from transitions.check.ts: name, start (screen + contact), ctx flags, hops."""
    text = CHECK_TS.read_text(encoding="utf-8")
    block = _ts_block(text, "export const WALKS", "\n]\n")
    walks = []
    for chunk in block.split("name: '")[1:]:
        name = chunk.split("'", 1)[0]
        start_m = re.search(r"start: (HOME|locationFor\('([a-z.]+)'(?:, \{ contact_id: '([a-z_]+)' \})?\))", chunk)
        assert start_m, name
        walks.append({
            "name": name,
            "start": "home.main" if start_m.group(1) == "HOME" else start_m.group(2),
            "contact": start_m.group(3),
            "pay_disabled": "payDisabled: true" in chunk,
            "hops": re.findall(r"\{ tap: '([^']+)', to: '([^']+)' \}", chunk),
        })
    return walks


def _sim(start: str, contact: str | None = None, *, pay_disabled: bool = False) -> PhoneSim:
    return PhoneSim(screen=start, contact_id=contact, paylinks={"cbi": CBI, "bank_otp": None},
                    inbox=("cbi", "bank_otp"), pay_disabled=pay_disabled)


def _label(snap: ScreenSnapshot, element_id: str) -> str | None:
    return next((e.label for e in snap.elements if e.id == element_id), None)


def _value(snap: ScreenSnapshot, element_id: str) -> str | None:
    return next((e.value for e in snap.elements if e.id == element_id), None)


# ---------------------------------------------------------------------------
# catalogue + rendering
# ---------------------------------------------------------------------------


def test_every_element_id_is_in_the_contracts_catalogue() -> None:
    patterns = _catalogue_patterns()
    assert len(patterns) > 30
    seen: set[str] = set()
    for snap in _all_snapshots():
        for el in snap.elements:
            seen.add(el.id)
            assert any(p.fullmatch(el.id) for p in patterns), f"{el.id} on {snap.screen_id} is not in CONTRACTS 2"
    # the families the engine depends on are actually produced
    for must in ("phone.tab.recents", "phone.contact.photo", "call.info.photo", "bank.review.amount",
                 "messages.item.cbi", "messages.thread.paylink", "bank.payee.new", "nav.btn.back"):
        assert must in seen


def test_snapshots_are_valid_readscreen_output() -> None:
    for snap in _all_snapshots():
        again = ScreenSnapshot.model_validate(snap.model_dump())
        assert again == snap
        ids = [e.id for e in snap.elements]
        assert len(ids) == len(set(ids)), snap.screen_id
        if snap.screen_id == "bank.pin":
            assert snap.secure and snap.elements == []
            continue
        assert ids[-3:] == ["nav.btn.back", "nav.btn.home", "nav.btn.recents"]
        for e in snap.elements:
            x1, y1, x2, y2 = e.bbox
            assert 0 <= x1 < x2 <= P.PHONE_WIDTH and 0 <= y1 < y2 <= P.PHONE_HEIGHT, e
            if e.tappable:
                assert x2 - x1 >= 48 and y2 - y1 >= 48, e
            if e.value is not None:
                assert re.fullmatch(r"[0-9,.]+", e.value)


def test_tab_bar_on_all_three_phone_tabs_and_labels_carry_ids_only() -> None:
    for screen in ("phone.keypad", "phone.recents", "phone.favourites"):
        snap = P.render(P.location_for(screen))
        tabs = [e for e in snap.elements if e.id.startswith("phone.tab.")]
        assert [t.id for t in tabs] == ["phone.tab.favourites", "phone.tab.recents", "phone.tab.keypad"]
        assert [t.label for t in tabs] == ["star", "clock", "keypad"]
        active = {"phone.keypad": "keypad", "phone.recents": "recents", "phone.favourites": "favourites"}[screen]
        assert [t.colour for t in tabs if t.id.endswith(active)] == ["blue"]
    contact = P.render(P.location_for("phone.contact", {"contact_id": "ravi"}))
    assert _label(contact, "phone.contact.photo") == "ravi"
    call = P.render(P.location_for("call.video.ringing", {"contact_id": "chinna"}))
    assert _label(call, "call.info.photo") == "chinna"
    dialled = P.render(P.location_for("call.voice.ringing", {"contact_id": None, "dialed": "1930"}))
    assert _label(dialled, "call.info.photo") == "unknown number"
    inbox = P.render(P.location_for("messages.inbox"), inbox=("cbi", "bank_otp"))
    assert [(e.id, e.label) for e in inbox.elements[:2]] == [("messages.item.cbi", "cbi"),
                                                            ("messages.item.bank_otp", "bank_otp")]


# ---------------------------------------------------------------------------
# the transition table mirrors transitions.ts
# ---------------------------------------------------------------------------


def test_rule_table_matches_transitions_ts() -> None:
    ts_rules, ts_global = _ts_rules()
    assert set(ts_rules) == set(P.TRANSITIONS) == set(P.SCREEN_IDS)
    for screen, matches in ts_rules.items():
        assert [r.match for r in P.TRANSITIONS[screen]] == matches, screen
    assert [r.match for r in P.GLOBAL_RULES] == ts_global
    assert _ts_parent() == P.PARENT


@pytest.mark.parametrize("walk", _ts_walks(), ids=lambda w: w["name"])
def test_frontend_self_check_walks_land_on_the_same_screens(walk: dict) -> None:
    sim = _sim(walk["start"], walk["contact"], pay_disabled=walk["pay_disabled"])
    assert walk["hops"], walk["name"]
    for tap, expected in walk["hops"]:
        before = sim.screen
        sim.tap(tap)
        assert sim.screen == expected, f"{walk['name']}: {before} --{tap}--> {sim.screen}, expected {expected}"


def test_key_transitions_by_hand() -> None:
    sim = _sim("phone.recents")
    snap = sim.tap("phone.recent.chinna")
    assert snap.screen_id == "call.voice.ringing" and _label(snap, "call.info.photo") == "chinna"
    assert sim.tap("nav.btn.back").screen_id == "call.voice.ringing"  # back does nothing on a call
    assert sim.tap("call.btn.camera").screen_id == "call.voice.ringing"  # never becomes a video call
    assert sim.tap("call.btn.end").screen_id == "phone.recents"

    sim = PhoneSim()
    sim.tap("home.app.phone")
    assert sim.screen == "phone.keypad"
    sim.tap("phone.tab.recents")
    sim.tap("phone.tab.favourites")
    assert sim.screen == "phone.favourites"
    assert sim.tap("nav.btn.back").screen_id == "home.main"  # tabs replace: back leaves the app
    assert sim.tap("nav.btn.recents").screen_id == "home.main"

    sim = _sim("messages.thread")
    sim.location = P.location_for("messages.thread", {"thread_id": "cbi"})
    review = sim.tap("messages.thread.paylink")
    assert review.screen_id == "bank.review"
    assert _label(review, "bank.review.photo") == "new" and _value(review, "bank.review.amount") == "30000"
    assert sim.params["payee_masked"] == "xxxxxx7741"
    assert sim.tap("bank.review.cancel").screen_id == "messages.thread"

    sim = PhoneSim()
    sim.tap_many(["home.app.bank", "bank.btn.send", "bank.payee.chinna"])
    assert sim.tap("bank.amount.next").screen_id == "bank.amount"  # nothing typed
    sim.type_amount("2000")
    assert _value(sim.snapshot(), "bank.amount.display") == "2000"
    assert _value(sim.tap("bank.amount.next"), "bank.review.amount") == "2000"
    assert sim.tap("bank.review.pay").screen_id == "bank.pin"
    pin = sim.snapshot()
    assert pin.secure and pin.elements == []
    with pytest.raises(ValueError):
        sim.tap("nav.btn.back")  # nothing is ever tapped (or reported) on the PIN screen
    done = sim.enter_pin()
    assert done.screen_id == "bank.success" and sim.balance == P.DEFAULT_BALANCE - 2000
    assert [h.screen for h in sim.location.history] == ["home.main", "bank.home"]


def test_amount_typing_rules_and_pay_disabled() -> None:
    assert P.type_amount_digit("", "0") == ""
    assert P.type_amount_digit("1234567", "8") == "1234567"
    sim = _sim("bank.payees", pay_disabled=True)
    sim.tap("bank.payee.new")
    assert sim.params["payee_masked"] == P.DEFAULT_NEW_PAYEE_MASKED
    sim.type_amount("15000")
    sim.tap("bank.amount.key.del")
    assert sim.params["amount"] == "1500"
    sim.tap("bank.amount.next")
    assert sim.tap("bank.review.pay").screen_id == "bank.review"  # inert while waiting / STOP
    with pytest.raises(ValueError):
        sim.tap("phone.tab.recents")  # not on this screen


def test_go_rebuilds_the_canonical_back_stack() -> None:
    sim = PhoneSim()
    sim.go("phone.contact", contact_id="chinna")
    assert [h.screen for h in sim.location.history] == ["home.main", "phone.favourites"]
    assert sim.tap("nav.btn.back").screen_id == "phone.favourites"


# ---------------------------------------------------------------------------
# the engine accepts PhoneSim snapshots end to end
# ---------------------------------------------------------------------------

LINES = LineBook.load(clips_enabled=False)
CONFIG = steps.EngineConfig(lines=LINES, elder_display="Amma", trusted_person="chinna")


def _start(task_id: str, **kw: object) -> steps.SessionState:
    state, items, _plan = steps.start_session(
        load_task(task_id), session_id="t-1", elder_id="amma", contact_id="chinna", payee_masked=None,
        amount=kw.get("amount"), memory="on", day=1, practice=False, now=CLOCK.at_day(1),  # type: ignore[arg-type]
        scoreboard=Scoreboard(elder_id="amma"), chipbook=ChipBook.empty(), config=CONFIG,
    )
    assert items[0].target_element_id == ("home.app.phone" if task_id == "video_call" else "home.app.bank")
    return state


def _tap(state: steps.SessionState, sim: PhoneSim, element: str, t: int) -> list:
    snap = sim.tap(element)
    res = steps.handle_event(state, SessionEvent(session_id="t-1", type="tap", element_id=element, screen=snap,
                                                 hint_shown=True, t_ms=t), now=CLOCK.at_day(1), config=CONFIG)
    assert res.pending_check is None
    return [(g.action, g.line_id, g.target_element_id) for g in res.items]


def test_engine_drives_a_full_video_call_with_phonesim_snapshots() -> None:
    state, sim = _start("video_call"), PhoneSim()
    assert _tap(state, sim, "home.app.phone", 1000)[-1][2] == "phone.tab.favourites"
    # the Day-1 slip onto Recents: rescue + point at the star (row 3)
    assert _tap(state, sim, "phone.tab.recents", 2000) == [
        ("rescue", "rescue_calm", None), ("point", "vc_fix_clock", "phone.tab.favourites")]
    assert _tap(state, sim, "phone.tab.favourites", 3000)[-1][2] == "phone.fav.chinna"
    assert _tap(state, sim, "phone.fav.chinna", 4000)[-1][2] == "phone.contact.btn.video"
    # the voice slip: rescue at the red end-call button, then back on the contact page (row 6)
    assert _tap(state, sim, "phone.contact.btn.voice", 5000)[-1] == ("point", "rescue_end_call", "call.btn.end")
    assert _tap(state, sim, "call.btn.end", 6000)[-1][2] == "phone.contact.btn.video"
    assert _tap(state, sim, "phone.contact.btn.video", 7000)[-1][0] == "celebrate"
    assert state.done and sim.screen == "call.video.ringing"
    lines = steps.finish(state, "completed")
    assert any("clock icon (Recents)" in ln.text for ln in lines)


def test_engine_drives_a_full_send_money_with_phonesim_snapshots() -> None:
    state, sim = _start("send_money", amount=2000), PhoneSim()
    board = Scoreboard(elder_id="amma")
    for i, el in enumerate(["home.app.bank", "bank.btn.send", "bank.payee.chinna"]):
        _tap(state, sim, el, 1000 * (i + 1))
    for d in "20000":  # an extra zero: the amount check corrects her at review
        assert _tap(state, sim, f"bank.amount.key.{d}", 5000) == []
    assert _tap(state, sim, "bank.amount.next", 6000) == [("correct", "sm_amount_mismatch", "bank.review.cancel")]
    assert _tap(state, sim, "bank.review.cancel", 7000)[-1][2] == "bank.amount.next"
    sim.clear_amount()
    sim.type_amount("2000")
    snap = sim.tap("bank.amount.next")
    res = steps.handle_event(state, SessionEvent(session_id="t-1", type="tap", element_id="bank.amount.next",
                                                 screen=snap, hint_shown=True, t_ms=9000),
                             now=CLOCK.at_day(1), config=CONFIG)
    assert res.pending_check is not None and res.pending_check.amount == 2000
    gate = steps.resolve_check(state, GateResult(check_id="c1", decision="allow"), now=CLOCK.at_day(1),
                               config=CONFIG)
    assert gate.items[-1].target_element_id == "bank.review.pay"
    assert _tap(state, sim, "bank.review.pay", 10000)[-1][0] == "blind"
    pin_exit = sim.enter_pin()
    res = steps.handle_event(state, SessionEvent(session_id="t-1", type="screen", screen=pin_exit, t_ms=14000),
                             now=CLOCK.at_day(1), config=CONFIG)
    assert res.items[-1].action == "celebrate" and state.done
    apply_records(board, res.records, now=CLOCK.at_day(1))
    assert board.max_paid == 2000
