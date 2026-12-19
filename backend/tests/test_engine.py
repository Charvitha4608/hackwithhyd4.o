"""Deterministic step engine (CONTRACTS 10, DEMO_SCRIPT Beats 2, 3, 5): pure, no fakes needed.

The first half holds shared builders (screens as readScreen() would report them, chips and a small
driver that validates every response against the wire contract); test_engine_money.py imports them.
Invariants covered here: 1 (the engine alone decides steps, levels, slips, lost), 5 (never targets
Pay before allow/approved; Sahay never taps), memory OFF = fresh learner with no memory chips.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from app.config import SimClock
from app.contracts import Chip, Guidance, ScreenElement, ScreenSnapshot, SessionEvent
from app.data import load_task
from app.engine import steps
from app.engine.learner import Scoreboard
from app.engine.types import ChipBook, EngineResult, GateResult
from app.lines import LineBook

CLOCK = SimClock(date(2026, 11, 25))
LINES = LineBook.load(clips_enabled=False)

NAV = ("nav.btn.back", "nav.btn.home", "nav.btn.recents")
PHONE_TABS = ("phone.tab.favourites", "phone.tab.recents", "phone.tab.keypad")


def _el(element_id: str, *, label: str | None = None, value: str | None = None, tappable: bool = True) -> ScreenElement:
    return ScreenElement(id=element_id, role="button", label=label or element_id.split(".")[-1], icon=None,
                         colour=None, bbox=(0, 0, 80, 80), tappable=tappable, value=value)


def screen(screen_id: str, *ids: str, labels: dict[str, str] | None = None,
           values: dict[str, str] | None = None) -> ScreenSnapshot:
    labels = labels or {}
    values = values or {}
    if screen_id == "bank.pin":
        return ScreenSnapshot(screen_id="bank.pin", secure=True, elements=[])
    elements = [_el(i, label=labels.get(i), value=values.get(i),
                    tappable=not i.endswith((".photo", ".display", "review.amount")))
                for i in (*ids, *NAV)]
    return ScreenSnapshot(screen_id=screen_id, elements=elements)


# -- the phone ------------------------------------------------------------------------------
def home() -> ScreenSnapshot:
    return screen("home.main", "home.app.messages", "home.app.bank", "home.app.phone", "home.app.chat")


def keypad() -> ScreenSnapshot:
    return screen("phone.keypad", "phone.keypad.key.1", "phone.keypad.call", *PHONE_TABS)


def recents() -> ScreenSnapshot:
    return screen("phone.recents", "phone.recent.chinna", "phone.recent.ravi", *PHONE_TABS)


def favourites() -> ScreenSnapshot:
    return screen("phone.favourites", "phone.fav.chinna", "phone.fav.ravi", "phone.fav.lakshmi",
                  "phone.fav.dr_rao", *PHONE_TABS)


def contact_page(who: str = "chinna") -> ScreenSnapshot:
    return screen("phone.contact", "phone.contact.photo", "phone.contact.btn.voice", "phone.contact.btn.video",
                  labels={"phone.contact.photo": who})


def call(kind: str = "video", who: str = "chinna") -> ScreenSnapshot:
    return screen(f"call.{kind}.ringing", "call.btn.end", "call.btn.mute", "call.btn.camera", "call.info.photo",
                  labels={"call.info.photo": who})


# -- DemoBank -------------------------------------------------------------------------------
def bank_home() -> ScreenSnapshot:
    return screen("bank.home", "bank.btn.home", "bank.btn.send", "bank.btn.safety")


def payees() -> ScreenSnapshot:
    return screen("bank.payees", "bank.btn.home", "bank.payee.chinna", "bank.payee.ravi", "bank.payee.new")


def amount_screen(typed: str = "") -> ScreenSnapshot:
    return screen("bank.amount", "bank.btn.home", *(f"bank.amount.key.{d}" for d in range(10)),
                  "bank.amount.key.del", "bank.amount.next", "bank.amount.display",
                  values={"bank.amount.display": typed} if typed else None)


def review(amount: int | None, who: str = "chinna") -> ScreenSnapshot:
    values = {"bank.review.amount": str(amount)} if amount is not None else None
    return screen("bank.review", "bank.btn.home", "bank.review.photo", "bank.review.amount", "bank.review.pay",
                  "bank.review.cancel", labels={"bank.review.photo": who}, values=values)


def pin() -> ScreenSnapshot:
    return screen("bank.pin")


def success() -> ScreenSnapshot:
    return screen("bank.success", "bank.success.done")


# -- chips ----------------------------------------------------------------------------------
COMMUNITY_STAR = Chip(text="Other elders often slip onto the clock here (simulated cohort)", source="community",
                      memory_ids=["c1"], proof_count=12)
COMMUNITY_VIDEO = Chip(text="Other elders often press the voice button by mistake (simulated cohort)",
                       source="community", memory_ids=["c2"], proof_count=9)


def own_star_chip(count: int = 5) -> Chip:
    return Chip(text=f"seen {count} times, last Sunday", source="own", memory_ids=["m1"], proof_count=count,
                last_seen=CLOCK.date_of_day(5))


def newcomer_chips() -> ChipBook:
    return ChipBook(community={"find_star": COMMUNITY_STAR, "find_video_button": COMMUNITY_VIDEO})


# -- summaries ------------------------------------------------------------------------------
def summ(items: list[Guidance]) -> list[tuple[str, str | None, str | None]]:
    return [(g.action, g.line_id, g.target_element_id) for g in items]


def validate(items: list[Guidance]) -> None:
    """Every item round-trips through pydantic (the wire contract) and follows CONTRACTS 6."""
    for i, g in enumerate(items):
        Guidance.model_validate(g.model_dump())
        if g.action == "point":
            if g.line_id is None:
                assert g.wait_ms_before_hint is None and g.hint_level == 3
            prev = items[i - 1].action if i else None
            if prev in ("rescue", "correct"):
                assert g.wait_ms_before_hint == 0 and g.line_id and g.hint_level <= 1
        else:
            assert g.wait_ms_before_hint == 0, g
        if g.action == "blind":
            assert g.soft_lock is False and g.target_element_id is None
        if g.action in ("stop", "ask_family", "confirm_intent", "celebrate"):
            assert g.hint_level == 0
        if g.target_element_id:
            assert "{" not in g.target_element_id and "*" not in g.target_element_id


@dataclass
class Driver:
    """Feeds events to one engine session and checks every response against the contract."""

    task_id: str
    contact: str | None = "chinna"
    day: int = 1
    memory: str = "on"
    scoreboard: Scoreboard | None = None
    chipbook: ChipBook | None = None
    amount: int | None = None
    payee_masked: str | None = None
    practice: bool = False
    soft_lock_l0: bool = False
    stop_switch_enabled: bool = False
    t_ms: int = 0
    records: list[Any] = field(default_factory=list)
    #: guards invariant 5: no item may target Pay before allow / approved
    pay_cleared: bool = False

    def __post_init__(self) -> None:
        self.config = steps.EngineConfig(lines=LINES, soft_lock_l0=self.soft_lock_l0,
                                         stop_switch_enabled=self.stop_switch_enabled, elder_display="Amma",
                                         trusted_person="chinna")
        self.now: datetime = CLOCK.at_day(self.day)
        self.state, self.first, self.plan = steps.start_session(
            load_task(self.task_id), session_id="live-test0001", elder_id="amma", contact_id=self.contact,
            payee_masked=self.payee_masked, amount=self.amount, memory=self.memory,  # type: ignore[arg-type]
            day=self.day, practice=self.practice, now=self.now,
            scoreboard=self.scoreboard or Scoreboard(elder_id="amma"),
            chipbook=self.chipbook or ChipBook.empty(), config=self.config,
        )
        self._check(self.first)

    def _check(self, items: list[Guidance]) -> None:
        validate(items)
        if not self.pay_cleared:
            assert all(g.target_element_id != "bank.review.pay" for g in items), items

    def _send(self, **kw: Any) -> EngineResult:
        self.t_ms += 2000
        ev = SessionEvent(session_id=self.state.session_id, t_ms=self.t_ms, **kw)
        res = steps.handle_event(self.state, ev, now=self.now, config=self.config)
        self._check(res.items)
        self.records.extend(res.records)
        return res

    def tap(self, element_id: str, after: ScreenSnapshot, *, hint_shown: bool | None = True,
            wait_ms: int = 0) -> EngineResult:
        self.t_ms += wait_ms
        return self._send(type="tap", element_id=element_id, screen=after, hint_shown=hint_shown)

    def show(self, after: ScreenSnapshot) -> EngineResult:
        return self._send(type="screen", screen=after)

    def helper(self, name: str) -> EngineResult:
        return self._send(type="helper", helper=name)

    def hesitate(self) -> EngineResult:
        return self._send(type="hesitation")

    def resolve(self, gate: GateResult) -> EngineResult:
        if gate.decision == "allow" or gate.approval_status == "approved":
            self.pay_cleared = True
        res = steps.resolve_check(self.state, gate, now=self.now, config=self.config)
        self._check(res.items)
        self.records.extend(res.records)
        return res

    @property
    def lines(self) -> list[str]:
        return [ln.text for ln in self.state.lines]


# ===========================================================================================
# Tests
# ===========================================================================================

import pytest  # noqa: E402

from app.engine import scoring  # noqa: E402
from app.engine.learner import CountStat, KcState, slip_key  # noqa: E402

E = "Amma (task video_call, app phone)"


def day12_scoreboard() -> Scoreboard:
    """Beat 3: open_phone L3, find_star L2 (5 Recents slips), tap_contact L3, tap_video L2."""
    seen = CLOCK.at_day(11)
    sb = Scoreboard(elder_id="amma")
    sb.kcs = {
        "open_phone_app": KcState(p_known=0.97, half_life_days=64.0, last_seen=seen),
        "find_star": KcState(p_known=0.85, half_life_days=32.0, last_seen=seen),
        "find_contact_photo": KcState(p_known=0.97, half_life_days=64.0, last_seen=seen),
        "find_video_button": KcState(p_known=0.80, half_life_days=32.0, last_seen=seen),
    }
    sb.slips = {slip_key("find_star", "phone.tab.recents"):
                CountStat(dates=[CLOCK.date_of_day(d) for d in (1, 2, 3, 5, 9)])}
    sb.task_sessions = {"video_call": 11}
    return sb


def day12_chips() -> ChipBook:
    return ChipBook(own={("find_star", "phone.tab.recents"): own_star_chip(5)})


def to_contact_page(d: Driver) -> None:
    d.tap("home.app.phone", keypad())
    d.tap("phone.tab.favourites", favourites())
    d.tap("phone.fav.chinna", contact_page())


# -- Beat 2: Day 1 ----------------------------------------------------------------------------


def test_beat2_day1_exact_items() -> None:
    d = Driver("video_call", chipbook=newcomer_chips())
    assert [p.hint_level for p in d.plan] == [0, 0, 0, 0]
    assert summ(d.first) == [("point", "vc_open_phone_L0", "home.app.phone")]
    assert d.first[0].wait_ms_before_hint == 0 and d.first[0].chips == []

    r = d.tap("home.app.phone", keypad())
    assert summ(r.items) == [("praise", "vc_open_phone_praise", None),
                             ("point", "vc_star_L0", "phone.tab.favourites")]
    assert r.items[1].chips == [COMMUNITY_STAR]  # community chip, no spoken warning (no own evidence)

    r = d.tap("phone.tab.recents", recents())
    assert summ(r.items) == [("rescue", "rescue_calm", None), ("point", "vc_fix_clock", "phone.tab.favourites")]
    assert r.items[1].chips == [COMMUNITY_STAR] and r.items[1].wait_ms_before_hint == 0
    assert any("tapped the clock icon (Recents) next to the star at step find_star" in ln for ln in d.lines)
    assert [x.kind for x in r.records] == ["slip"] and r.records[0].element == "phone.tab.recents"

    r = d.tap("phone.tab.favourites", favourites(), wait_ms=7000)
    assert summ(r.items) == [("praise", "vc_star_praise", None),
                             ("point", "vc_contact_L0__chinna", "phone.fav.chinna")]
    assert r.items[1].chips == []

    r = d.tap("phone.fav.chinna", contact_page())
    assert summ(r.items) == [("praise", "vc_contact_praise__chinna", None),
                             ("point", "vc_video_L0", "phone.contact.btn.video")]
    assert r.items[1].chips == [COMMUNITY_VIDEO]

    r = d.tap("phone.contact.btn.video", call("video"))
    assert summ(r.items) == [("praise", "vc_video_praise", None), ("celebrate", "celebrate_with_help", None)]
    prog = steps.progress(d.state)
    assert prog.done and prog.step_id is None and prog.step_index == prog.total_steps == 4

    lines = steps.finish(d.state, "completed")
    slip = next(ln.text for ln in lines if "tapped" in ln.text)
    assert slip == (f"{E} tapped the clock icon (Recents) next to the star at step find_star; "
                    "rescued after 9 s; hint level 0.")
    assert f"{E} completed step find_star after help; hint level 0." in [ln.text for ln in lines]
    assert f"{E} completed step open_phone after a hint; hint level 0." in [ln.text for ln in lines]
    tags = {t for ln in lines for t in ln.tags}
    assert {"event:slip", "event:success", "kc:find_star"} <= tags


def test_lost_on_recents_during_tap_contact_row9_then_row6() -> None:
    d = Driver("video_call")
    d.tap("home.app.phone", keypad())
    d.tap("phone.tab.favourites", favourites())
    r = d.tap("phone.tab.recents", recents())
    assert summ(r.items) == [("rescue", "rescue_calm", None), ("point", "vc_rescue_star", "phone.tab.favourites")]
    assert [x.kind for x in r.records] == ["rescue"]
    assert (f"{E} was lost on the phone.recents screen at step tap_contact; Sahay pointed her back to "
            "phone.tab.favourites; hint level 0.") in d.lines
    r = d.tap("phone.tab.favourites", favourites())
    assert summ(r.items) == [("point", "vc_contact_L0__chinna", "phone.fav.chinna")]  # no praise


def test_voice_slip_row3_recover_via_end_call_then_back_to_video() -> None:
    d = Driver("video_call")
    to_contact_page(d)
    r = d.tap("phone.contact.btn.voice", call("voice"))
    assert summ(r.items) == [("rescue", "rescue_calm", None), ("point", "rescue_end_call", "call.btn.end")]
    assert r.items[1].wait_ms_before_hint == 0
    assert r.records[0].kind == "slip" and r.records[0].element == "phone.contact.btn.voice"
    r = d.tap("call.btn.end", contact_page())
    assert summ(r.items) == [("point", "vc_video_L0", "phone.contact.btn.video")]


def test_voice_slip_screen_unchanged_is_a_correct() -> None:
    d = Driver("video_call")
    to_contact_page(d)
    r = d.tap("phone.contact.btn.voice", contact_page())
    assert summ(r.items) == [("correct", "vc_correct_voice", "phone.contact.btn.video")]


def test_wrong_person_row8() -> None:
    d = Driver("video_call")
    d.tap("home.app.phone", keypad())
    d.tap("phone.tab.favourites", favourites())
    r = d.tap("phone.fav.ravi", contact_page("ravi"))
    assert summ(r.items) == [("rescue", "generic_wrong_person", None), ("point", "rescue_go_back", "nav.btn.back")]
    assert r.records[0].kind == "slip" and r.records[0].element == "wrong_person"
    assert steps.progress(d.state).step_id == "tap_contact"  # never skips ahead on someone else's page
    assert any("tapped a different person's photo at step tap_contact" in ln for ln in d.lines)
    r = d.tap("nav.btn.back", favourites())
    assert summ(r.items) == [("point", "vc_contact_L0__chinna", "phone.fav.chinna")]


def test_wrong_person_call_started_points_at_end_call() -> None:
    d = Driver("video_call")
    d.tap("home.app.phone", keypad())
    d.tap("phone.tab.recents", recents())  # the usual slip
    r = d.tap("phone.recent.ravi", call("voice", "ravi"))
    assert summ(r.items) == [("rescue", "generic_wrong_person", None), ("point", "rescue_end_call", "call.btn.end")]


def test_own_contact_call_from_recents_is_lost_row9_end_call() -> None:
    d = Driver("video_call")
    d.tap("home.app.phone", keypad())
    d.tap("phone.tab.favourites", favourites())
    d.tap("phone.tab.recents", recents())
    r = d.tap("phone.recent.chinna", call("voice"))
    assert summ(r.items) == [("rescue", "rescue_calm", None), ("point", "rescue_end_call", "call.btn.end")]


def test_take_me_back_after_recents_slip() -> None:
    d = Driver("video_call", chipbook=newcomer_chips())
    d.tap("home.app.phone", keypad())
    d.tap("phone.tab.recents", recents())
    r = d.helper("take_me_back")
    assert summ(r.items) == [("confirm_intent", "rescue_take_me_back", None)]
    assert r.items[0].navigate_to == "phone.keypad" and r.items[0].hint_level == 0
    r = d.show(keypad())
    assert summ(r.items) == [("point", "vc_star_L0", "phone.tab.favourites")]  # row 6


def test_row4_skip_ahead_without_praise_or_records() -> None:
    d = Driver("video_call")
    r = d.show(keypad())  # the phone app opened by voice
    assert summ(r.items) == [("point", "vc_star_L0", "phone.tab.favourites")]
    assert r.records == [] and steps.progress(d.state).step_id == "find_star"


def test_row4_contact_page_skip_only_for_the_session_contact() -> None:
    d = Driver("video_call")
    d.tap("home.app.phone", keypad())
    r = d.show(contact_page("ravi"))
    assert r.items == [] and steps.progress(d.state).step_id == "find_star"
    r = d.show(contact_page("chinna"))
    assert summ(r.items) == [("point", "vc_video_L0", "phone.contact.btn.video")]


def test_row5_back_to_an_earlier_step_points_without_warn_or_slip() -> None:
    d = Driver("video_call", day=12, scoreboard=day12_scoreboard(), chipbook=day12_chips())
    d.tap("home.app.phone", keypad(), hint_shown=False)
    d.tap("phone.tab.favourites", favourites(), hint_shown=False)
    r = d.tap("phone.tab.keypad", keypad())
    assert summ(r.items) == [("point", "generic_you_know_this", "phone.tab.favourites")]
    assert r.records == [] and steps.progress(d.state).step_id == "find_star"


def test_row7_other_element_same_screen_is_a_correct() -> None:
    d = Driver("video_call")
    d.tap("home.app.phone", keypad())
    r = d.tap("phone.keypad.key.1", keypad())
    assert summ(r.items) == [("correct", "generic_correct", "phone.tab.favourites")]
    assert [x.kind for x in r.records] == ["hint"]


def test_row2_allowed_taps_are_neutral() -> None:
    d = Driver("send_money", amount=500)
    d.tap("home.app.bank", bank_home())
    d.tap("bank.btn.send", payees())
    d.tap("bank.payee.chinna", amount_screen())
    r = d.tap("bank.amount.key.5", amount_screen("5"))
    assert r.items == [] and r.records == []


# -- Beat 3: Day 12 ---------------------------------------------------------------------------


def test_beat3_day12_exact_items() -> None:
    d = Driver("video_call", day=12, scoreboard=day12_scoreboard(), chipbook=day12_chips())
    assert [(p.step_id, p.hint_level) for p in d.plan] == [
        ("open_phone", 3), ("find_star", 2), ("tap_contact", 3), ("tap_video", 2)]
    first = d.first[0]
    assert summ(d.first) == [("point", None, "home.app.phone")]
    assert first.hint_level == 3 and first.wait_ms_before_hint is None

    r = d.tap("home.app.phone", keypad(), hint_shown=False)
    assert summ(r.items) == [("warn", "vc_warn_clock", "phone.tab.favourites")]
    warn = r.items[0]
    assert warn.wait_ms_before_hint == 0 and [c.source for c in warn.chips] == ["own"]
    assert warn.chips[0].proof_count == 5 and warn.chips[0].last_seen == CLOCK.date_of_day(5)

    r = d.tap("phone.tab.favourites", favourites(), hint_shown=False)
    assert summ(r.items) == [("point", None, "phone.fav.chinna")]
    assert r.items[0].hint_level == 3 and r.items[0].wait_ms_before_hint is None

    r = d.tap("phone.fav.chinna", contact_page(), hint_shown=False)
    assert summ(r.items) == [("point", "generic_you_know_this", "phone.contact.btn.video")]
    assert r.items[0].wait_ms_before_hint == 7000 and r.items[0].hint_level == 2

    r = d.tap("phone.contact.btn.video", call("video"), hint_shown=False)
    assert summ(r.items) == [("celebrate", "celebrate_alone", None)]

    successes = [x for x in d.records if x.kind == "success"]
    assert len(successes) == 4 and all(x.unprompted for x in successes)
    assert not any(x.kind in ("slip", "rescue") for x in d.records)
    assert all("completed step" in ln and " alone;" in ln for ln in d.lines)
    assert d.state.scoreboard.slip_count("find_star", "phone.tab.recents") == 5  # frozen copy


def test_beat3_silent_point_with_hint_shown_still_unprompted() -> None:
    d = Driver("video_call", day=12, scoreboard=day12_scoreboard(), chipbook=day12_chips())
    r = d.tap("home.app.phone", keypad(), hint_shown=True)  # silent L3 point never counts as a hint
    assert [x.unprompted for x in r.records if x.kind == "success"] == [True]


def test_beat3_slip_raises_help_one_rung_for_that_step() -> None:
    d = Driver("video_call", day=12, scoreboard=day12_scoreboard(), chipbook=day12_chips())
    d.tap("home.app.phone", keypad(), hint_shown=False)
    r = d.tap("phone.tab.recents", recents())
    point = r.items[1]
    assert point.line_id == "vc_fix_clock" and point.hint_level == 1 and point.chips == [own_star_chip(5)]
    r = d.tap("phone.tab.favourites", favourites())
    # praise: there was a slip on this step; next step back at its own plan level (silent L3)
    assert summ(r.items) == [("praise", "vc_star_praise", None), ("point", None, "phone.fav.chinna")]
    assert d.state.rung_offset[1] == 0  # the success lowered the extra help again
    r = d.tap("phone.fav.chinna", contact_page(), hint_shown=False)
    r = d.tap("phone.contact.btn.video", call("video"), hint_shown=False)
    assert summ(r.items) == [("celebrate", "celebrate_with_help", None)]


def test_beat3_show_me_is_one_rung_more_helpful_and_counts_as_hint() -> None:
    d = Driver("video_call", day=12, scoreboard=day12_scoreboard(), chipbook=day12_chips())
    to_contact_page(d)
    r = d.helper("show_me")
    assert summ(r.items) == [("point", "vc_video_L1", "phone.contact.btn.video")]
    assert r.items[0].hint_level == 1 and r.items[0].wait_ms_before_hint == 0
    assert [x.kind for x in r.records] == ["hint"]
    r = d.tap("phone.contact.btn.video", call("video"), hint_shown=False)
    assert summ(r.items)[-1] == ("celebrate", "celebrate_with_help", None)
    assert [x.unprompted for x in r.records if x.kind == "success"] == [False]


def test_show_me_from_L1_gives_the_L0_line() -> None:
    sb = Scoreboard(elder_id="amma")
    sb.kcs["open_phone_app"] = KcState(p_known=0.5, half_life_days=64.0, last_seen=CLOCK.at_day(1))
    d = Driver("video_call", day=2, scoreboard=sb)
    assert d.first[0].line_id == "vc_open_phone_L1" and d.first[0].wait_ms_before_hint == 3000
    r = d.helper("show_me")
    assert summ(r.items) == [("point", "vc_open_phone_L0", "home.app.phone")] and r.items[0].hint_level == 0


def test_tap_before_the_wait_ended_is_unprompted() -> None:
    sb = Scoreboard(elder_id="amma")
    sb.kcs["open_phone_app"] = KcState(p_known=0.5, half_life_days=64.0, last_seen=CLOCK.at_day(1))
    d = Driver("video_call", day=2, scoreboard=sb)
    r = d.tap("home.app.phone", keypad(), hint_shown=False)
    assert [x.unprompted for x in r.records if x.kind == "success"] == [True]
    assert summ(r.items)[0] == ("praise", "vc_open_phone_praise", None)  # L1 still earns praise


# -- Beat 5: memory OFF -----------------------------------------------------------------------


def test_beat5_memory_off_is_a_fresh_learner() -> None:
    # even if a buggy caller passes Day-12 memory, OFF ignores it
    d = Driver("video_call", day=12, memory="off", scoreboard=day12_scoreboard(),
               chipbook=ChipBook(own=day12_chips().own, community=newcomer_chips().community))
    assert all(p.hint_level == 0 for p in d.plan)
    items = list(d.first)
    items += d.tap("home.app.phone", keypad()).items
    items += d.tap("phone.tab.recents", recents()).items
    items += d.tap("phone.tab.favourites", favourites()).items
    items += d.tap("phone.fav.chinna", contact_page()).items
    items += d.tap("phone.contact.btn.video", call("video")).items
    assert all(g.chips == [] for g in items)
    assert not any(g.action == "warn" for g in items)
    assert summ(items) == [
        ("point", "vc_open_phone_L0", "home.app.phone"),
        ("praise", "vc_open_phone_praise", None), ("point", "vc_star_L0", "phone.tab.favourites"),
        ("rescue", "rescue_calm", None), ("point", "vc_fix_clock", "phone.tab.favourites"),
        ("praise", "vc_star_praise", None), ("point", "vc_contact_L0__chinna", "phone.fav.chinna"),
        ("praise", "vc_contact_praise__chinna", None), ("point", "vc_video_L0", "phone.contact.btn.video"),
        ("praise", "vc_video_praise", None), ("celebrate", "celebrate_with_help", None),
    ]
    assert d.state.lines == [] and steps.finish(d.state, "completed") == []  # nothing to retain


# -- hesitation, helpers, soft lock -----------------------------------------------------------


def test_hesitation_offers_help() -> None:
    d = Driver("video_call", day=12, scoreboard=day12_scoreboard())
    r = d.hesitate()
    assert summ(r.items) == [("offer", "generic_offer_help", "home.app.phone")]
    assert r.items[0].wait_ms_before_hint == 0 and r.items[0].hint_level == 3
    r = d.tap("home.app.phone", keypad(), hint_shown=False)
    assert [x.unprompted for x in r.records if x.kind == "success"] == [False]


def test_repeat_and_slower_return_the_same_items() -> None:
    d = Driver("video_call")
    d.tap("home.app.phone", keypad())
    last = d.tap("phone.tab.recents", recents()).items
    assert d.helper("repeat").items == last
    assert d.helper("slower").items == last
    assert d.helper("repeat").records == []


def test_call_family_says_nothing() -> None:
    d = Driver("video_call")
    assert d.helper("call_family").items == []


def test_soft_lock_off_by_default_and_on_with_flag() -> None:
    assert Driver("video_call").first[0].soft_lock is False
    assert Driver("video_call", soft_lock_l0=True).first[0].soft_lock is True
    # an L3 step is never soft-locked by the L0 flag
    d = Driver("video_call", day=12, soft_lock_l0=True, scoreboard=day12_scoreboard())
    assert d.first[0].soft_lock is False


def test_events_after_the_end_change_nothing() -> None:
    d = Driver("video_call")
    to_contact_page(d)
    d.tap("phone.contact.btn.video", call("video"))
    assert d.tap("call.btn.end", contact_page()).items == []
    assert d.helper("repeat").items[-1].action == "celebrate"


def test_finish_marks_unresolved_slips() -> None:
    d = Driver("video_call")
    d.tap("home.app.phone", keypad())
    d.tap("phone.tab.recents", recents())
    assert any("being helped back" in ln for ln in d.lines)
    lines = [ln.text for ln in steps.finish(d.state, "abandoned")]
    assert (f"{E} tapped the clock icon (Recents) next to the star at step find_star; "
            "not back on track when the session ended; hint level 0.") in lines
    assert [ln.text for ln in steps.finish(d.state, "abandoned")] == lines  # idempotent


def test_contact_task_needs_a_contact() -> None:
    with pytest.raises(ValueError):
        Driver("video_call", contact=None)


def test_apply_records_uses_learner_math_exactly() -> None:
    d = Driver("video_call")
    d.tap("home.app.phone", keypad(), hint_shown=False)  # tapped before the hint appeared
    d.tap("phone.tab.recents", recents())
    d.tap("phone.tab.favourites", favourites())
    sb = Scoreboard(elder_id="amma")
    scoring.apply_records(sb, d.records, now=d.now)
    assert sb.kc("open_phone_app").p_known == pytest.approx(0.15 + 0.35 * 0.85)
    star = 0.15 * 0.7
    assert sb.kc("find_star").p_known == pytest.approx(star + 0.10 * (1 - star))
    assert sb.slip_count("find_star", "phone.tab.recents") == 1
    assert sb.kc("find_star").half_life_days == 0.5


def test_engine_modules_are_pure() -> None:
    """Invariant 1: the engine decides steps, levels and correctness with no LLM, network,
    memory, clock or file access (the runtime does the I/O and passes `now` in)."""
    import ast
    import inspect
    import importlib
    import pkgutil

    import app.engine as engine_pkg

    banned = {"httpx", "groq", "requests", "socket", "time", "os", "app.llm", "app.speech", "app.notify",
              "app.memory", "app.runtime", "app.config", "app.data", "app.voice"}
    seen = 0
    for info in pkgutil.iter_modules(engine_pkg.__path__):
        module = importlib.import_module(f"app.engine.{info.name}")
        src = inspect.getsource(module)
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for name in names:
                assert not any(name == b or name.startswith(b + ".") for b in banned), (info.name, name)
        assert "datetime.now" not in src and "date.today" not in src and "open(" not in src, info.name
        seen += 1
    assert seen >= 6

# -- plan "why" (Compare page) ------------------------------------------------------------------


def test_plan_why_names_the_record_behind_each_level() -> None:
    """The Compare page's one-line reason. Deterministic, from the scoreboard only (invariant 1)."""
    now = CLOCK.at_day(12)
    sb = day12_scoreboard()
    # find_star carries the 5 Recents slips of the demo story
    assert steps.plan_why(sb, "find_star", now) == "slipped here 5x"
    # a kc she has never met has no record at all
    assert steps.plan_why(sb, "bank_find_send", now) is None
    # a clean kc says so: that contrast is the whole point of the Compare page
    assert steps.plan_why(sb, "open_phone_app", now) == "no slips here"
    # a gap of two days or more is named; one day is not ("1 days ago" reads badly)
    assert "last seen 8 days ago" in str(steps.plan_why(sb, "find_star", CLOCK.at_day(19)))


def test_plan_why_is_empty_with_memory_off() -> None:
    """Memory OFF must look like a brand-new elder here too, or the Compare page would leak."""
    d = Driver("video_call", day=12, memory="off", scoreboard=day12_scoreboard(),
               chipbook=ChipBook(own=day12_chips().own, community=newcomer_chips().community))
    assert all(p.why is None for p in d.plan)


def test_plan_why_is_on_every_planned_step_with_memory_on() -> None:
    d = Driver("video_call", day=12, memory="on", scoreboard=day12_scoreboard(), chipbook=day12_chips())
    whys = {p.step_id: p.why for p in d.plan}
    assert whys["find_star"] is not None and "slipped here 5x" in whys["find_star"]
    assert all(w is None or len(w) <= 120 for w in whys.values())
