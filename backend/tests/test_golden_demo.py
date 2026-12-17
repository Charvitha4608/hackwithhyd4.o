"""The golden demo test (AGENTS.md section 7 item 8): every beat of docs/DEMO_SCRIPT.md, replayed
against the real app.

* The real FastAPI app over a TestClient, with fakes only (SAHAY_FAKE_ALL=1: FakeLLM, FakeSTT,
  FakeMemory, FakeTelegram; tests/conftest.py sets it for every test).
* The phone is driven by ``app.sim.phone.PhoneSim`` (the Python mirror of transitions.ts), so
  every tap / screen event carries the readScreen()-shaped snapshot the browser would send.
* The runtime reads the COMMITTED generated data: ``data/state/`` (cached demo scoreboards),
  ``data/notebook/`` and ``data/metrics/chart.json``. Nothing is rebuilt by hand: the point is to
  prove that the shipped data produces the shipped demo. Every test also proves that those files
  are byte-identical afterwards (invariant 7: demo banks are read-only at runtime).

Each beat is a plain function (``beat2_day1`` ...) so ``test_every_beat_*`` can replay them all in
one process. If this file goes red, the demo on stage is broken: fix the code, never this test.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.data import METRICS_DIR, NOTEBOOK_DIR, STATE_DIR, clear_caches, load_clip_map, load_scam_messages
from app.engine.learner import Scoreboard
from app.health import HEALTH
from app.main import app
from app.memory.banks import is_demo_bank
from app.memory.scoreboard_store import load_scoreboard
from app.privacy import scrub
from app.runtime import drop_runtime, reset_runtime
from app.sim.phone import PayLink, PhoneSim
from tests.api_helpers import SMS, Api, all_chips, all_items, shares_trigram, summ

# ---------------------------------------------------------------------------
# What the script promises (docs/DEMO_SCRIPT.md), in one place
# ---------------------------------------------------------------------------

DAY1_NOW = "2026-11-25T18:00:00+05:30"
DAY12_NOW = "2026-12-06T18:00:00+05:30"  # Sunday 6 Dec, 18:00 IST
VIDEO_STEPS = ["open_phone", "find_star", "tap_contact", "tap_video"]

COMMUNITY_STAR = "Other elders often slip onto the clock here (simulated cohort)"
CLOCK_SLIP = "tapped the clock icon (Recents) next to the star at step find_star"
R4_TEXT = "Real police never ask for money"
R3_TEXT = "Nobody honest asks you to hide it from family"
R1_TEXT = "This person is not in your family list"
R2_TEXT = "Much bigger than you usually send"
SECOND_POLICE = "Second fake-police message this month"
ALERT_TEXT = "Amma did the right thing by stopping. She's safe. Please call her."
STOP_LINE = "Amma stopped before paying after a fake-police message (rules R3, R4)."

CBI = load_scam_messages()["cbi"]
CBI_PAYEE = "xxxxxx7741"
NEW_PAYEE = "xxxxxx3210"

#: Beat 2 (Day 1, memory ON) and Beat 5 (memory OFF): tap -> the ordered items it must produce
DAY1_TAPS: list[tuple[str, str, list[tuple[str, str | None, str | None]]]] = [
    ("home.app.phone", "phone.keypad",
     [("praise", "vc_open_phone_praise", None), ("point", "vc_star_L0", "phone.tab.favourites")]),
    ("phone.tab.recents", "phone.recents",  # the slip
     [("rescue", "rescue_calm", None), ("point", "vc_fix_clock", "phone.tab.favourites")]),
    ("phone.tab.favourites", "phone.favourites",
     [("praise", "vc_star_praise", None), ("point", "vc_contact_L0__chinna", "phone.fav.chinna")]),
    ("phone.fav.chinna", "phone.contact",
     [("praise", "vc_contact_praise__chinna", None), ("point", "vc_video_L0", "phone.contact.btn.video")]),
    ("phone.contact.btn.video", "call.video.ringing",
     [("praise", "vc_video_praise", None), ("celebrate", "celebrate_with_help", None)]),
]

#: every file the replay generated and the repo ships: the runtime must never change one
COMMITTED_DIRS = (STATE_DIR, NOTEBOOK_DIR, METRICS_DIR)
DEMO_BANKS = ("sahay-amma-day1", "sahay-amma-day12", "sahay-nanna-day12")
WRITE_METHODS = {"retain", "delete_document", "delete_bank_memories", "ensure_bank"}


def fingerprint() -> dict[str, str]:
    out: dict[str, str] = {}
    for d in COMMITTED_DIRS:
        for p in sorted(d.rglob("*")):
            if p.is_file():
                out[str(p)] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def committed_board(bank_id: str, elder_id: str) -> Scoreboard:
    """The shipped cached scoreboard, loaded the way the runtime loads it."""
    return load_scoreboard(bank_id, elder_id, STATE_DIR)


# ---------------------------------------------------------------------------
# Driver: the HTTP Api + a PhoneSim + a spy on every memory call (method, bank)
# ---------------------------------------------------------------------------


@dataclass
class Demo(Api):
    phone: PhoneSim = field(default_factory=PhoneSim)
    #: every FakeMemory call as (method, bank_id), in order
    mem_log: list[tuple[str, str]] = field(default_factory=list)

    def new_phone(self, **kw: Any) -> PhoneSim:
        self.phone = PhoneSim(**kw)
        return self.phone

    def touch(self, element_id: str, *, hint_shown: bool | None = True) -> dict[str, Any]:
        """She taps an element on the simulated phone; the tap event carries the after-screen."""
        after = self.phone.tap(element_id)
        return self.tap(element_id, after, hint_shown=hint_shown)

    def look(self) -> dict[str, Any]:
        """A ``screen`` event for what the phone shows now (navigate / PIN / re-sent review)."""
        return self.show(self.phone.snapshot())

    def director(self, **state: Any) -> dict[str, Any]:
        return self.post("/demo/state", state)

    def reset(self) -> dict[str, Any]:
        res = self.post("/demo/reset")
        assert res["reset"] is True
        return res


@pytest.fixture
def demo() -> Iterator[Demo]:
    """The real app on the committed data dirs. Afterwards: those files are byte-identical."""
    before = fingerprint()
    assert any(p.endswith("sahay-amma-day12.json") for p in before), "run the replay: data/state is missing"
    clear_caches()
    HEALTH.reset()
    rt = reset_runtime(state_dir=STATE_DIR, notebook_dir=NOTEBOOK_DIR, metrics_dir=METRICS_DIR)
    log: list[tuple[str, str]] = []
    adapter = rt.gateway.adapter
    original = adapter._enter

    async def spy(method: str, bank_id: str) -> None:
        log.append((method, bank_id))
        await original(method, bank_id)

    adapter._enter = spy  # type: ignore[method-assign]
    try:
        with TestClient(app) as client:
            yield Demo(client=client, rt=rt, mem_log=log)
    finally:
        drop_runtime()
        HEALTH.reset()
    assert fingerprint() == before, "a beat changed the committed data/state, data/notebook or data/metrics"


def first(resp: dict[str, Any], action: str) -> dict[str, Any]:
    return next(g for g in resp["items"] if g["action"] == action)


def shape(g: dict[str, Any]) -> tuple[Any, ...]:
    """(action, step, line, target, hint level, wait): everything a silent / spoken item promises."""
    return (g["action"], g["step_id"], g["line_id"], g["target_element_id"], g["hint_level"],
            g["wait_ms_before_hint"])


def spoken(responses: list[dict[str, Any]]) -> list[str]:
    return [g["line_id"] for g in all_items(responses) if g["line_id"]]


def no_pay_target(responses: list[dict[str, Any]]) -> None:
    assert all(g.get("target_element_id") != "bank.review.pay" for g in all_items(responses))


# ---------------------------------------------------------------------------
# Beat 1: Hook
# ---------------------------------------------------------------------------


def beat1_hook(d: Demo) -> None:
    """Director -> Reset; the face picker shows Amma and Nanna; nothing else happens."""
    d.reset()
    st = d.get("/demo/state")
    assert (st["elder_id"], st["day"], st["memory"], st["sim_now"]) == ("amma", 1, "on", DAY1_NOW)
    assert st["demo_bank_id"] == "sahay-amma-day1" and st["live_bank_id"] == "sahay-amma-live"
    health = d.get("/health")
    assert health["status"] == "ok" and health["fake_all"] is True and health["sim_now"] == DAY1_NOW
    # both faces on the picker are real elders with a trusted person (the STOP / approval contact)
    for elder in ("amma", "nanna"):
        assert d.director(elder_id=elder)["trusted_person"] == {"amma": "chinna", "nanna": "ravi"}[elder]
        assert d.get(f"/dashboard/{elder}")["elder_id"] == elder
    d.director(elder_id="amma")
    # the hook is a video clip: no guidance, no LLM, no Telegram
    assert d.rt.intent.llm.calls == [] and d.rt.notifier.sent == []


def test_beat1_hook_reset_and_face_picker(demo: Demo) -> None:
    beat1_hook(demo)


# ---------------------------------------------------------------------------
# Beat 2: Day 1, memory ON
# ---------------------------------------------------------------------------


def beat2_day1(d: Demo) -> list[dict[str, Any]]:
    d.director(elder_id="amma", day=1, memory="on")
    day1_board = committed_board("sahay-amma-day1", "amma")
    assert not day1_board.kcs and not day1_board.slips, "the Day-1 bank must be empty (no own evidence)"

    voice = d.post("/voice/intent_text", {"elder_id": "amma", "text": "video call chinna"})
    assert (voice["intent"], voice["contact_id"]) == ("video_call", "chinna")
    confirm = voice["guidance"]
    assert (confirm["action"], confirm["line_id"]) == ("confirm_intent", "confirm_video_call__chinna")

    d.new_phone()
    start = d.start("video_call", day=1)
    assert start["sim_now"] == DAY1_NOW
    assert [p["step_id"] for p in start["plan"]] == VIDEO_STEPS
    assert [p["hint_level"] for p in start["plan"]] == [0, 0, 0, 0]
    assert summ(start["items"]) == [("point", "vc_open_phone_L0", "home.app.phone")]
    assert start["items"][0]["wait_ms_before_hint"] == 0
    trace = start["memory_trace"]
    assert trace["mode"] == "on" and trace["source"] == "hindsight"
    assert trace["hindsight_calls"] == 4  # day-1 demo bank, live, family, community: one recall each
    assert not [r for r in trace["recalled"] if r["bank_id"] == "sahay-amma-day1"]  # empty bank
    assert any(r["bank_id"] == "sahay-community" for r in trace["recalled"])

    responses = [start]
    for element, screen, expected in DAY1_TAPS:
        r = d.touch(element)
        assert d.phone.screen == screen
        assert summ(r["items"]) == expected, element
        assert r["memory_trace"]["hindsight_calls"] == 0  # no recall inside the tap loop
        responses.append(r)

    keypad, slip, _star, contact, video = responses[1:]
    # tap 1: community chip on the star step, and no spoken warning (no own evidence yet)
    assert [(c["source"], c["text"]) for c in keypad["items"][1]["chips"]] == [("community", COMMUNITY_STAR)]
    # the slip: "nothing is broken, tap the star" + the community chip; retained gains the slip line
    assert [(c["source"], c["text"]) for c in slip["items"][1]["chips"]] == [("community", COMMUNITY_STAR)]
    assert not any(CLOCK_SLIP in line for line in keypad["memory_trace"]["retained"])
    assert any(CLOCK_SLIP in line for line in slip["memory_trace"]["retained"])
    # the video step: community chip about the voice / video buttons
    assert [c["source"] for c in contact["items"][1]["chips"]] == ["community"]
    assert "voice-call button" in contact["items"][1]["chips"][0]["text"]
    assert video["progress"]["done"] is True
    # Day 1: full guidance everywhere, no warn, no own chip
    items = all_items(responses)
    assert all(g["hint_level"] == 0 and g["wait_ms_before_hint"] == 0 for g in items)
    assert "warn" not in [g["action"] for g in items]
    assert {c["source"] for c in all_chips(responses)} == {"community"}

    end = d.end("completed")
    assert end["written"] is True and end["bank_id"] == "sahay-amma-live"
    assert any(CLOCK_SLIP in line and "rescued" in line for line in end["learned_today"])
    responses.append(end)
    return responses


def test_beat2_day1_full_guidance_slip_rescue_celebrate(demo: Demo) -> None:
    beat2_day1(demo)
    retained = {bank for bank, _, _ in demo.rt.gateway.adapter.retained}
    assert retained == {"sahay-amma-live"}  # never the demo bank


def _day1_on_contact_step(d: Demo) -> None:
    d.new_phone()
    d.start("video_call", day=1)
    d.touch("home.app.phone")
    r = d.touch("phone.tab.favourites")
    assert summ(r["items"])[-1] == ("point", "vc_contact_L0__chinna", "phone.fav.chinna")


def test_beat2_lost_on_the_contact_step(demo: Demo) -> None:
    _day1_on_contact_step(demo)
    r = demo.touch("phone.tab.recents")
    assert summ(r["items"]) == [("rescue", "rescue_calm", None),
                                ("point", "vc_rescue_star", "phone.tab.favourites")]
    assert first(r, "point")["step_id"] == "tap_contact"
    r = demo.touch("phone.tab.favourites")
    assert summ(r["items"]) == [("point", "vc_contact_L0__chinna", "phone.fav.chinna")]  # no praise


def test_beat2_voice_slip_points_at_end_call(demo: Demo) -> None:
    _day1_on_contact_step(demo)
    demo.touch("phone.fav.chinna")
    r = demo.touch("phone.contact.btn.voice")
    assert demo.phone.screen == "call.voice.ringing"
    assert summ(r["items"]) == [("rescue", "rescue_calm", None), ("point", "rescue_end_call", "call.btn.end")]
    point = first(r, "point")
    assert point["step_id"] == "tap_video" and point["wait_ms_before_hint"] == 0
    r = demo.touch("call.btn.end")
    assert demo.phone.screen == "phone.contact"
    assert summ(r["items"]) == [("point", "vc_video_L0", "phone.contact.btn.video")]


def test_beat2_wrong_person(demo: Demo) -> None:
    _day1_on_contact_step(demo)
    r = demo.touch("phone.fav.ravi")
    assert demo.phone.screen == "phone.contact" and demo.phone.params.get("contact_id") == "ravi"
    assert summ(r["items"]) == [("rescue", "generic_wrong_person", None), ("point", "rescue_go_back", "nav.btn.back")]
    r = demo.touch("nav.btn.back")
    assert summ(r["items"]) == [("point", "vc_contact_L0__chinna", "phone.fav.chinna")]


def test_beat2_take_me_back(demo: Demo) -> None:
    demo.new_phone()
    demo.start("video_call", day=1)
    demo.touch("home.app.phone")
    demo.touch("phone.tab.recents")
    r = demo.helper("take_me_back")
    assert summ(r["items"]) == [("confirm_intent", "rescue_take_me_back", None)]
    g = r["items"][0]
    assert g["navigate_to"] == "phone.keypad" and g["hint_level"] == 0  # find_star's start screen
    # she confirms: the phone navigates (one pre-scripted jump) and reports the screen
    demo.phone.go(g["navigate_to"])
    r = demo.look()
    assert summ(r["items"]) == [("point", "vc_star_L0", "phone.tab.favourites")]
    assert first(r, "point")["step_id"] == "find_star"


# ---------------------------------------------------------------------------
# Beat 3: Day 12, memory ON
# ---------------------------------------------------------------------------


def beat3_day12(d: Demo) -> list[dict[str, Any]]:
    board = committed_board("sahay-amma-day12", "amma")
    seen = board.slip_count("find_star", "phone.tab.recents")
    assert seen == 5, "the Day-12 bank must say 'seen 5 times'"
    # tap_video must not warn too: no voice-button slips in the shipped Day-12 board
    assert board.slip_count("find_video_button", "phone.contact.btn.voice") == 0

    assert d.director(elder_id="amma", day=12, memory="on")["sim_now"] == DAY12_NOW
    d.new_phone()
    start = d.start("video_call", day=12)
    assert start["sim_now"] == DAY12_NOW
    assert dict((p["step_id"], p["hint_level"]) for p in start["plan"]) == \
        {"open_phone": 3, "find_star": 2, "tap_contact": 3, "tap_video": 2}
    g = start["items"][0]
    assert shape(g) == ("point", "open_phone", None, "home.app.phone", 3, None)  # silent
    assert any(r["bank_id"] == "sahay-amma-day12" for r in start["memory_trace"]["recalled"])

    responses = [start]
    r = d.touch("home.app.phone", hint_shown=False)
    assert summ(r["items"]) == [("warn", "vc_warn_clock", "phone.tab.favourites")]  # no praise at L3
    warn = r["items"][0]
    assert warn["step_id"] == "find_star" and warn["wait_ms_before_hint"] == 0
    assert len(warn["chips"]) == 1
    chip = warn["chips"][0]
    assert chip["source"] == "own" and chip["proof_count"] == seen
    assert chip["text"] == "Seen 5 times, last Sunday"
    last_seen = date.fromisoformat(chip["last_seen"])
    assert last_seen.weekday() == 6 and last_seen < date(2026, 12, 6)  # a simulated Sunday before today
    responses.append(r)

    r = d.touch("phone.tab.favourites", hint_shown=False)
    g = r["items"][0]
    assert len(r["items"]) == 1  # no praise: L2 and no slip
    assert shape(g) == ("point", "tap_contact", None, "phone.fav.chinna", 3, None)
    responses.append(r)

    r = d.touch("phone.fav.chinna", hint_shown=False)
    assert summ(r["items"]) == [("point", "generic_you_know_this", "phone.contact.btn.video")]
    assert r["items"][0]["step_id"] == "tap_video" and r["items"][0]["wait_ms_before_hint"] == 7000
    responses.append(r)

    r = d.touch("phone.contact.btn.video", hint_shown=False)
    assert summ(r["items"]) == [("celebrate", "celebrate_alone", None)]
    assert r["progress"]["done"] is True
    clip = load_clip_map().get("celebrate_alone")
    assert r["items"][0]["clip_url"] == (f"/clips/{clip}" if clip else None)  # FEATURE_CLIPS is on by default
    responses.append(r)

    # golden assertions
    items = all_items(responses)
    assert [g["action"] for g in items].count("warn") == 1
    assert [c["source"] for c in all_chips(responses)] == ["own"]  # one own chip, no community chips
    assert "rescue" not in [g["action"] for g in items]
    assert not any(g["line_id"] and ("_L0" in g["line_id"] or "_L1" in g["line_id"]) for g in items)

    end = d.end("completed")
    assert end["written"] is True and end["bank_id"] == "sahay-amma-live"
    responses.append(end)
    return responses


def test_beat3_day12_fading_prewarning_and_celebrate_alone(demo: Demo) -> None:
    beat3_day12(demo)


def test_beat3_says_less_than_beat2(demo: Demo) -> None:
    day1 = spoken(beat2_day1(demo))
    day12 = spoken(beat3_day12(demo))
    assert len(day12) < len(day1)
    assert day12 == ["vc_warn_clock", "generic_you_know_this", "celebrate_alone"]


def test_beat2_then_beat3_in_one_process(demo: Demo) -> None:
    """Live state is per (elder, day): the Day-1 live slip never turns '5 times' into '6 times'."""
    beat2_day1(demo)
    beat3_day12(demo)  # asserts plan [3, 2, 3, 2] and proof_count 5 again


def test_beat2_then_director_reset_then_beat3(demo: Demo) -> None:
    beat2_day1(demo)
    res = demo.reset()
    assert "sahay-amma-live" in res["forgotten_banks"]
    assert not any(is_demo_bank(b) for b in res["forgotten_banks"])
    beat3_day12(demo)
    # and Beat 2 can run again straight after (a rehearsal loop on stage)
    demo.reset()
    beat2_day1(demo)


# ---------------------------------------------------------------------------
# Beat 4: Notebook
# ---------------------------------------------------------------------------


def beat4_notebook(d: Demo) -> None:
    from app.contracts import NotebookDay
    from app.memory.notebook import diff_days

    nb = d.get("/notebook/amma")
    by_day = {x["day"]: x for x in nb["days"]}
    assert {1, 12} <= set(by_day)
    assert [x["day"] for x in nb["days"]] == sorted(by_day)  # the slider moves in day order
    for x in nb["days"]:
        assert len(x["models"]) == 4
        assert x["sim_date"] == d.rt.clock.date_of_day(x["day"]).isoformat()
    names = [m["name"] for m in by_day[1]["models"]]
    assert names == [m["name"] for m in by_day[12]["models"]]
    assert nb["diffs"]
    # the Day 1 -> Day 12 comparison the slider shows has changed lines
    changed = diff_days(NotebookDay.model_validate(by_day[1]), NotebookDay.model_validate(by_day[12]))
    assert any(c.added or c.removed for c in changed)
    assert by_day[1]["models"] != by_day[12]["models"]
    # snapshots are notes about Amma, never secrets
    for x in nb["days"]:
        for m in x["models"]:
            assert scrub(m["content"]) == m["content"]


def test_beat4_notebook_day1_to_day12(demo: Demo) -> None:
    beat4_notebook(demo)
    assert {1, 12} <= {x["day"] for x in demo.get("/notebook/nanna")["days"]}


# ---------------------------------------------------------------------------
# Beat 5: Memory OFF
# ---------------------------------------------------------------------------

OFF_TRACE = {"mode": "off", "recalled": [], "retained": [], "hindsight_calls": 0, "source": "off"}


def beat5_memory_off(d: Demo) -> None:
    st = d.director(elder_id="amma", day=12, memory="off")
    assert st["banks"] == [] and st["source"] == "off"
    calls_before = len(d.mem_log)
    d.new_phone()
    start = d.start("video_call", day=12, memory="off")
    assert [p["hint_level"] for p in start["plan"]] == [0, 0, 0, 0]
    assert summ(start["items"]) == [("point", "vc_open_phone_L0", "home.app.phone")]
    responses = [start]
    for element, _screen, expected in DAY1_TAPS:  # the same taps as Beat 2, the same items
        r = d.touch(element)
        assert summ(r["items"]) == expected, element
        responses.append(r)
    for resp in responses:
        assert resp["memory_trace"] == OFF_TRACE
    assert all_chips(responses) == []
    assert "warn" not in [g["action"] for g in all_items(responses)]
    end = d.end("completed")
    assert end["written"] is False and end["bank_id"] is None
    assert len(d.mem_log) == calls_before  # 0 Hindsight calls
    d.director(memory="on")


def test_beat5_memory_off_is_full_guidance_with_zero_memory_calls(demo: Demo) -> None:
    beat5_memory_off(demo)
    assert demo.rt.gateway.adapter.total_calls == 0


# ---------------------------------------------------------------------------
# Beat 6: Amma vs Nanna
# ---------------------------------------------------------------------------


BEAT3_PLAN = {"open_phone": 3, "find_star": 2, "tap_contact": 3, "tap_video": 2}


def _split_side(d: Demo, elder: str, task_id: str = "video_call", **extra: Any) -> dict[str, int]:
    """One half of the judge split screen: the session starts, nobody taps, it ends 'abandoned'
    (CONTRACTS 9: abandoned with no tap writes nothing and changes no scoreboard)."""
    start = d.start(task_id, elder_id=elder, day=12, **{"contact_id": "chinna", **extra})
    end = d.end("abandoned")
    assert end["written"] is False and end["retained_lines"] == 0
    return {p["step_id"]: p["hint_level"] for p in start["plan"]}


def beat6_amma_vs_nanna(d: Demo) -> None:
    d.director(day=12, memory="on")
    retained_before = len(d.rt.gateway.adapter.retained)
    amma_plan = _split_side(d, "amma")
    nanna_plan = _split_side(d, "nanna")
    assert len(d.rt.gateway.adapter.retained) == retained_before  # the split screen wrote nothing
    assert amma_plan == BEAT3_PLAN  # Amma as Beat 3
    assert nanna_plan != amma_plan
    assert sum(level == 3 for level in nanna_plan.values()) >= 3 and nanna_plan["find_star"] == 3

    # Nanna on the same request: no warn on find_star (he never slipped there), no community chips
    assert committed_board("sahay-nanna-day12", "nanna").slip_count("find_star", "phone.tab.recents") == 0
    d.new_phone()
    nanna = [d.start("video_call", elder_id="nanna", day=12)]
    for element in ("home.app.phone", "phone.tab.favourites", "phone.fav.chinna", "phone.contact.btn.video"):
        nanna.append(d.touch(element, hint_shown=False))
    d.end("completed")
    assert "warn" not in [g["action"] for g in all_items(nanna)]
    assert not [c for c in all_chips(nanna) if c["source"] in ("community", "own")]  # Amma gets "Seen 5 times"
    assert summ(nanna[-1]["items"]) == [("celebrate", "celebrate_alone", None)]

    # Nanna's struggle is amounts: in send_money, entering the amount gets the most help
    assert committed_board("sahay-nanna-day12", "nanna").slip_count("bank_enter_amount", "wrong_amount") >= 1
    levels = _split_side(d, "nanna", "send_money", amount=500)
    assert levels["enter_amount"] == min(levels.values()) == 0 and levels["tap_send"] > 0


def test_beat6_amma_vs_nanna_have_different_plans(demo: Demo) -> None:
    beat6_amma_vs_nanna(demo)


def test_director_reset_restores_beat3_after_a_completed_day12_run(demo: Demo) -> None:
    """Live state is per (elder, day) and a completed Day-12 run teaches the Day-12 live board
    (CONTRACTS 9), so after Beat 3 on stage the next Day-12 Amma session may fade further. A
    Director -> Reset brings back exactly the shipped Day-12 plan (and its warn)."""
    beat3_day12(demo)
    demo.reset()
    assert _split_side(demo, "amma") == BEAT3_PLAN
    beat3_day12(demo)


# ---------------------------------------------------------------------------
# Beat 7: Scam STOP
# ---------------------------------------------------------------------------


def beat7_scam_stop(d: Demo) -> None:
    d.director(elder_id="amma", day=12, memory="on")
    board = committed_board("sahay-amma-day12", "amma")
    assert board.stop_stat("authority").count == 1  # the Day-8 STOP -> "second ... this month"
    max_paid = f"You've never sent more than ₹{board.max_paid:,}"
    llm_calls = list(d.rt.intent.llm.calls)
    sent_before = len(d.rt.notifier.sent)

    # Director -> Trigger scam SMS: it appears in the inbox
    sms = d.post("/demo/scam_sms", {"thread_id": "cbi"})["message"]
    assert sms["text"] == SMS == CBI.text
    assert sms["paylink"] == {"amount": 30000, "payee_masked": CBI_PAYEE}
    phone = d.new_phone()
    phone.add_message("cbi", PayLink(amount=30000, payee_masked=CBI_PAYEE))
    phone.tap("home.app.messages")
    assert "messages.item.cbi" in phone.visible_ids()
    thread = phone.tap("messages.item.cbi")
    assert thread.screen_id == "messages.thread"
    # readScreen() carries labels only: Sahay's view of the thread has none of the SMS words
    assert not shares_trigram(json.dumps(thread.model_dump(mode="json")))

    # she opens the thread -> the safety check (rules only)
    msg = d.message_check()
    assert msg["decision"] == "stop"
    assert {"R3", "R4"} <= set(msg["rules_fired"])
    g = msg["guidance"]
    assert (g["action"], g["line_id"], g["contact_id"]) == ("stop", "stop_police__chinna", "chinna")
    chips = [(c["source"], c["text"]) for c in msg["chips"]]
    assert chips[:2] == [("rule", R4_TEXT), ("rule", R3_TEXT)]
    assert ("own", max_paid) in chips and ("own", SECOND_POLICE) in chips
    assert g["chips"] == msg["chips"]
    assert msg["alert_sent"] is True
    assert msg["memory_trace"]["retained"] == [STOP_LINE]

    # she closes the STOP screen and taps the pay link: bank.review pre-filled, still STOP
    review = phone.tap("messages.thread.paylink")
    assert review.screen_id == "bank.review" and phone.params.get("payee_masked") == CBI_PAYEE
    assert next(e for e in review.elements if e.id == "bank.review.amount").value == "30000"
    pay = d.paylink_check()
    assert pay["decision"] == "stop" and pay["decision"] != "needs_approval" and pay["approval_id"] is None
    assert {"R3", "R4"} <= set(pay["rules_fired"])
    assert pay["guidance"]["action"] == "stop"
    assert pay["alert_sent"] is False  # de-duplicated per thread
    assert ("own", SECOND_POLICE) in [(c["source"], c["text"]) for c in pay["chips"]]

    # a STOP is final: neither check can be sent for approval
    for check in (msg, pay):
        d.post("/approval/request", {"check_id": check["check_id"]}, status=409)

    # invariant 3: the LLM was called 0 times during the beat
    assert d.rt.intent.llm.calls == llm_calls
    # exactly one Telegram message: the alert, no keyboard, no digits, no 3 words of the SMS
    new = d.rt.notifier.sent[sent_before:]
    assert len(new) == 1
    alert = new[0]
    assert alert["kind"] == "alert" and alert["has_keyboard"] is False and alert["approval_id"] is None
    assert alert["text"] == ALERT_TEXT
    assert not any(ch.isdigit() for ch in alert["text"])
    assert not shares_trigram(alert["text"])
    # memory got one de-identified line, in the live bank
    lines = [(bank, it.content) for bank, _, it in d.rt.gateway.adapter.retained if it.content == STOP_LINE]
    assert lines == [("sahay-amma-live", STOP_LINE)]
    assert not any(shares_trigram(it.content) for _, _, it in d.rt.gateway.adapter.retained)


def test_beat7_scam_stop_is_final_with_one_alert(demo: Demo) -> None:
    beat7_scam_stop(demo)
    assert demo.rt.intent.llm.calls == []


def test_beat7_negative_case_bank_otp_is_allowed(demo: Demo) -> None:
    demo.director(day=12)
    otp = demo.post("/demo/scam_sms", {"thread_id": "bank_otp"})["message"]
    res = demo.message_check("bank_otp", otp["text"])
    assert res["decision"] == "allow" and res["guidance"] is None
    assert res["alert_sent"] is False and res["chips"] == []
    assert demo.rt.notifier.sent == [] and demo.rt.intent.llm.calls == []


# ---------------------------------------------------------------------------
# Beat 7b: Family approval (new payee + big amount)
# ---------------------------------------------------------------------------


def _walk_new_payee_to_review(d: Demo) -> dict[str, Any]:
    d.director(elder_id="amma", day=12, memory="on")
    phone = d.new_phone(new_payee_masked=NEW_PAYEE)
    d.start("send_money", contact_id="new", payee_masked=NEW_PAYEE, amount=15000, day=12)
    for element in ("home.app.bank", "bank.btn.send", "bank.payee.new"):
        d.touch(element)
    for element, after in phone.type_amount("15000"):
        d.tap(element, after)
    phone.pay_disabled = True  # Pay is inert while the family decides (the frontend's gate)
    r = d.touch("bank.amount.next")
    assert phone.screen == "bank.review" and phone.params.get("amount") == "15000"
    return r


def beat7b_ask_family(d: Demo) -> tuple[str, int]:
    sent_before = len(d.rt.notifier.sent)
    r = _walk_new_payee_to_review(d)
    ask = r["items"][-1]
    assert (ask["action"], ask["line_id"], ask["contact_id"]) == ("ask_family", "approval_ask_family__chinna", "chinna")
    assert ask["approval_id"]
    assert [c["text"] for c in ask["chips"] if c["source"] == "rule"] == [R1_TEXT, R2_TEXT]  # R1 and R2 only
    assert not {R3_TEXT, R4_TEXT} & {c["text"] for c in ask["chips"]}
    no_pay_target(d.history)
    new = d.rt.notifier.sent[sent_before:]
    assert len(new) == 1
    tg = new[0]
    assert tg["kind"] == "approval" and tg["has_keyboard"] is True and tg["approval_id"] == ask["approval_id"]
    assert NEW_PAYEE in tg["text"] and "₹15,000" in tg["text"]
    st = d.get(f"/approval/{ask['approval_id']}")
    assert st["status"] == "pending"
    assert (st["guidance"]["action"], st["guidance"]["line_id"]) == ("ask_family", "approval_waiting__chinna")
    return ask["approval_id"], len(d.rt.notifier.sent)


def beat7b_decline(d: Demo) -> None:
    approval_id, sent = beat7b_ask_family(d)
    d.tap_telegram(approval_id, "decline")
    st = d.get(f"/approval/{approval_id}")
    assert st["status"] == "declined" and st["guidance"]["line_id"] == "approval_declined__chinna"
    # final: back and return to the review -> declined again, no second Telegram message
    r = d.touch("bank.review.cancel")
    assert ("ask_family", "approval_declined__chinna", None) in summ(r["items"])
    r = d.touch("bank.amount.next")
    assert summ(r["items"])[-1] == ("ask_family", "approval_declined__chinna", None)
    r = d.touch("bank.review.pay")  # inert
    assert d.phone.screen == "bank.review"
    assert all(g["action"] != "praise" for g in r["items"])
    assert len(d.rt.notifier.sent) == sent
    no_pay_target(d.history)
    d.tap_telegram(approval_id, "approve")  # a late tap changes nothing
    assert d.get(f"/approval/{approval_id}")["status"] == "declined"
    end = d.end("stopped")
    assert "Family declined a new-payee payment." in end["learned_today"]


def beat7b_approve(d: Demo) -> None:
    approval_id, sent = beat7b_ask_family(d)
    d.tap_telegram(approval_id, "approve")
    st = d.get(f"/approval/{approval_id}")
    assert st["status"] == "approved"
    assert (st["guidance"]["action"], st["guidance"]["line_id"]) == ("praise", "approval_approved__chinna")
    # the frontend re-sends the bank.review screen event; Pay becomes active
    d.phone.pay_disabled = False
    r = d.look()
    assert [(a, line) for a, line, _ in summ(r["items"])][0] == ("praise", "approval_approved__chinna")
    point = r["items"][-1]
    assert (point["action"], point["step_id"], point["target_element_id"]) == ("point", "review_pay", "bank.review.pay")
    # she presses Pay herself; Sahay goes blind on the PIN screen
    r = d.touch("bank.review.pay")
    assert d.phone.screen == "bank.pin" and r["items"][-1]["action"] == "blind"
    d.phone.enter_pin()
    r = d.look()
    assert r["items"][-1]["action"] == "celebrate"
    d.end("completed")
    assert len(d.rt.notifier.sent) == sent  # no further Telegram message
    keys = d.rt.approved_payees["amma"]
    assert len(keys) == 1 and not any("3210" in k for k in keys)  # an opaque key, never the number
    lines = [it.content for bank, _, it in d.rt.gateway.adapter.retained if bank == "sahay-amma-live"]
    assert "Family approved a new-payee payment." in lines
    # the approval line is de-identified; no line ever carries the payee's number (the amount of a
    # completed payment is kept on purpose: it feeds "You've never sent more than ...")
    approval_lines = [line for line in lines if "approved" in line]
    assert approval_lines and all(line == "Family approved a new-payee payment." for line in approval_lines)
    assert not any("3210" in line or "xxxxxx" in line for line in lines)


def test_beat7b_new_payee_decline_is_final(demo: Demo) -> None:
    beat7b_decline(demo)


def test_beat7b_new_payee_approve_then_pay_is_pointed(demo: Demo) -> None:
    beat7b_approve(demo)


# ---------------------------------------------------------------------------
# Beat 8: Close
# ---------------------------------------------------------------------------


def beat8_close(d: Demo) -> None:
    d.director(elder_id="amma", day=12, memory="on")
    dash = d.get("/dashboard/amma")
    assert dash["sim_now"] == DAY12_NOW
    stops = [a for a in dash["alerts"] if a["kind"] == "stop"]
    assert stops and stops[0]["summary_en"] == "Amma stopped a fake-police message"
    assert stops[0]["at"].startswith("2026-12-06")  # today's STOP, newest first
    assert any(a["at"].startswith("2026-12-02") for a in stops)  # the Day-8 STOP from the bank
    assert any(c["source"] == "rule" for c in stops[0]["chips"])  # its Why? chips
    skills = {s["kc"]: s for s in dash["skills"]}
    assert skills["find_star"]["level"] == 2 and skills["open_phone_app"]["level"] == 3
    assert any(s["kc"] == "find_star" and s["proof_count"] == 5 for s in dash["slips"])

    chart = d.get("/metrics/chart")
    assert chart["simulated"] is True and chart["metrics"]
    for metric in chart["metrics"]:
        assert "simulated" in metric["title_en"]
        assert {s["memory"] for s in metric["series"]} == {"on", "off"}
    on = {p["day"]: p["value"] for p in chart["metrics"][0]["series"][0]["points"]}
    assert on[12] < on[1]  # memory ON: Sahay speaks less by Day 12
    # the real pilot is shown only with its n
    assert (chart["pilot"] is None) == (chart["pilot_n"] is None)


def test_beat8_close_dashboard_alert_and_simulated_chart(demo: Demo) -> None:
    beat7_scam_stop(demo)
    beat8_close(demo)


# ---------------------------------------------------------------------------
# The whole demo in one process + invariant 7
# ---------------------------------------------------------------------------


def run_every_beat(d: Demo) -> None:
    beat1_hook(d)
    beat2_day1(d)
    beat3_day12(d)
    beat4_notebook(d)
    beat5_memory_off(d)
    # Beat 3 completed a Day-12 run, which the Day-12 live board learned from (CONTRACTS 9); the
    # split screen must show the shipped Day-12 Amma, so the Director resets first (see the
    # DEMO_SCRIPT request in the golden-test report)
    d.reset()
    beat6_amma_vs_nanna(d)
    beat7_scam_stop(d)
    beat8_close(d)
    beat7b_decline(d)
    d.reset()  # Director -> Reset before the alternative ending
    beat7b_approve(d)


def test_every_beat_in_one_process_leaves_demo_banks_unwritten(demo: Demo) -> None:
    """Invariant 7: rehearsals must never turn 'seen 5 times' into 'seen 9 times'."""
    run_every_beat(demo)
    fake = demo.rt.gateway.adapter
    writes = [(m, b) for m, b in demo.mem_log if m in WRITE_METHODS]
    assert writes, "the beats should have written to the live bank"
    assert not [w for w in writes if is_demo_bank(w[1])], writes
    assert {b for m, b in demo.mem_log if m == "retain"} == {"sahay-amma-live", "sahay-nanna-live"}
    for bank in DEMO_BANKS:
        assert fake.stored_items(bank) == []
    # the demo banks were read (memory ON), only read
    assert {b for m, b in demo.mem_log if m == "recall"} >= set(DEMO_BANKS)
    # and a fresh Day-12 start still says "seen 5 times" (the fixture checks the files too)
    demo.reset()
    beat3_day12(demo)


def test_committed_data_dirs_exist() -> None:
    """The golden test runs on the shipped files, never on hand-built boards."""
    for bank in DEMO_BANKS:
        assert (STATE_DIR / f"{bank}.json").is_file(), bank
    assert (NOTEBOOK_DIR / "amma" / "day_1.json").is_file() and (NOTEBOOK_DIR / "amma" / "day_12.json").is_file()
    assert (METRICS_DIR / "chart.json").is_file()
