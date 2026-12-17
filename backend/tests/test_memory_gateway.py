"""MemoryGateway + FakeMemory + HindsightAdapter (docs/ARCHITECTURE.md 3, CONTRACTS 9).

Covers invariant 7 (demo banks read-only), the retain shape (scrub, tags, observation_scopes,
document_id, simulated timestamps), the task-start recall rules (<= 1 recall per bank, in
parallel, live bank filtered to the same simulated day, failures -> source cache), memory OFF
(no calls), forget, and the no-feedback-loop rule. No real Hindsight call anywhere (invariant 6).
"""

from __future__ import annotations

import asyncio
import dataclasses
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from app.config import Settings, get_settings
from app.contracts import RecalledItem
from app.data import load_task
from app.engine import learner
from app.engine.learner import Scoreboard
from app.engine.types import EventLine
from app.health import HEALTH
from app.memory.adapter import MemoryAdapter, MemoryUnavailable, RetainItem
from app.memory.banks import COMMUNITY_BANK
from app.memory.fake_memory import FakeMemory, tags_match_ok
from app.memory.gateway import (
    APPROVED_LINE,
    DECLINED_LINE,
    MEMORY_OFF_REASON,
    READ_ONLY_REASON,
    MemoryGateway,
    is_live_bank,
)
from app.memory.hindsight_adapter import HindsightAdapter, event_date
from app.memory.scoreboard_store import save_scoreboard

LIVE = "sahay-amma-live"
DAY12 = "sahay-amma-day12"
FAMILY = "sahay-family-reddy"
SLIP_LINE = (
    "Amma (task video_call, app phone) tapped the clock icon (Recents) next to the star at step "
    "find_star; rescued after 9 s; hint level 1."
)


def _settings(**overrides: Any) -> Settings:
    return dataclasses.replace(get_settings(), **overrides)


def _lines() -> list[EventLine]:
    return [
        EventLine(text=SLIP_LINE, tags=("event:slip", "kc:find_star"), kc="find_star", step_id="find_star"),
        EventLine(
            text="Amma (task video_call, app phone) completed step tap_video after a hint; hint level 0.",
            tags=("event:success", "kc:find_video_button"),
            kc="find_video_button",
            step_id="tap_video",
        ),
        EventLine(text="Amma stopped before paying after a fake-police message (rules R3, R4).", tags=("event:stop",)),
    ]


def _day12_scoreboard() -> Scoreboard:
    """5 Recents slips on days 1-5 (last Sun 29 Nov), find_star then mastered on later days."""
    clock = get_settings().clock
    sb = Scoreboard(elder_id="amma")
    for day in range(1, 6):
        learner.apply_slip(sb, "find_star", "phone.tab.recents", now=clock.at_day(day))
    for day in range(6, 12):
        learner.apply_success(sb, "open_phone_app", unprompted=True, now=clock.at_day(day))
    sb.task_sessions["video_call"] = 11
    return sb


@pytest.fixture
def state_dir(tmp_path: Path) -> Path:
    save_scoreboard(DAY12, _day12_scoreboard(), tmp_path)
    return tmp_path


# ---------------------------------------------------------------------------
# Writes
# ---------------------------------------------------------------------------


async def test_demo_bank_write_is_refused() -> None:
    mem = FakeMemory(seed_community=False)
    gw = MemoryGateway(mem, _settings(allow_demo_bank_writes=False))
    now = get_settings().clock.at_day(12)
    out = await gw.retain_session("amma", DAY12, _lines(), session_id="live-1", task="video_call", app="phone", now=now)
    assert not out.written and out.reason_not_written == READ_ONLY_REASON and out.document_id is None
    assert mem.calls["retain"] == 0 and mem.retained == []


async def test_demo_bank_write_allowed_only_with_the_flag() -> None:
    mem = FakeMemory(seed_community=False)
    gw = MemoryGateway(mem, _settings(allow_demo_bank_writes=True))
    now = get_settings().clock.at_day(3)
    out = await gw.retain_session(
        "amma", DAY12, _lines(), session_id="replay-amma-d3-s1", task="video_call", app="phone", now=now
    )
    assert out.written and mem.documents(DAY12) == ["session-replay-amma-d3-s1"]
    assert gw.remembered_sessions(DAY12) == []  # only live banks are listed for "Forget this"


async def test_live_retain_shape() -> None:
    settings = get_settings()
    mem = FakeMemory(seed_community=False)
    gw = MemoryGateway(mem, settings)
    now = settings.clock.at_day(1)
    out = await gw.retain_session("amma", LIVE, _lines(), session_id="live-3f9a1c2e", task="video_call", app="phone",
                                  now=now)
    assert out.written and out.bank_id == LIVE and out.document_id == "session-live-3f9a1c2e"
    assert mem.calls["retain"] == 1  # ONE retain call per session
    assert out.lines[0] == SLIP_LINE
    stored = [it for _, doc, it in mem.retained if doc == "session-live-3f9a1c2e"]
    assert len(stored) == 3
    slip, success, stop = stored
    # sim timestamps, +1 s per item, never the wall clock
    assert [it.timestamp for it in stored] == [now, now + timedelta(seconds=1), now + timedelta(seconds=2)]
    assert all(it.context == "sahay guidance session" for it in stored)
    assert {"elder:amma", "app:phone", "task:video_call", "kc:find_star", "event:slip", "source:observed"} <= set(
        slip.tags
    )
    assert slip.observation_scopes == (("elder:amma",), ("elder:amma", "kc:find_star"))
    assert stop.observation_scopes == (("elder:amma",),)
    assert "kc:find_video_button" in success.tags
    assert all(isinstance(v, str) for it in stored for v in it.metadata.values())
    assert slip.metadata["step_id"] == "find_star"
    assert slip.entities == ({"text": "Amma", "type": "PERSON"},)
    hs = slip.to_hindsight()
    assert hs["timestamp"] == now.isoformat() and hs["observation_scopes"] == [["elder:amma"], ["elder:amma", "kc:find_star"]]


async def test_practice_sessions_get_the_practice_tag() -> None:
    mem = FakeMemory(seed_community=False)
    gw = MemoryGateway(mem)
    await gw.retain_session("amma", LIVE, _lines()[:1], session_id="live-p", task="send_money", app="bank",
                            now=get_settings().clock.at_day(2), practice=True)
    (_, _, item), = mem.retained
    assert "event:practice" in item.tags and item.metadata["practice"] == "true"


async def test_rerun_with_same_session_replaces_document() -> None:
    mem = FakeMemory(seed_community=False)
    gw = MemoryGateway(mem)
    now = get_settings().clock.at_day(1)
    for _ in range(2):
        await gw.retain_session("amma", LIVE, _lines(), session_id="live-x", task="video_call", app="phone", now=now)
    assert len(mem.stored_items(LIVE)) == 3
    assert len(gw.remembered_sessions(LIVE)) == 1


async def test_recalled_memories_are_never_written_back(state_dir: Path) -> None:
    """A text a recall handed to THIS session (demo / family / community bank) is never retained
    by it, even if it comes back word for word as an event line (no feedback loop)."""
    settings = get_settings()
    mem = FakeMemory(state_dir=state_dir)
    gw = MemoryGateway(mem, settings)
    now = settings.clock.at_day(12)
    bundle = await gw.task_start_recall("amma", [DAY12, COMMUNITY_BANK], task=load_task("video_call"), now=now,
                                        session_id="live-b")
    echoed = [r.text for r in bundle.items]
    assert any(r.bank_id == DAY12 for r in bundle.items) and any(r.bank_id == COMMUNITY_BANK for r in bundle.items)
    fresh = _lines()[0]
    lines = [EventLine(text=t, tags=("event:slip",)) for t in echoed] + [fresh]
    out = await gw.retain_session("amma", LIVE, lines, session_id="live-b", task="video_call", app="phone", now=now)
    assert out.written and out.lines == [fresh.text]  # only her own fresh line
    stored = [it.content for it in mem.stored_items(LIVE)]
    assert stored == [fresh.text] and not set(echoed) & set(stored)
    # a session with nothing but echoed text writes nothing
    await gw.task_start_recall("amma", [DAY12], task=load_task("video_call"), now=now, session_id="live-c")
    out = await gw.retain_session("amma", LIVE, [EventLine(text=echoed[0], tags=("event:slip",))],
                                  session_id="live-c", task="video_call", app="phone", now=now)
    assert not out.written and "session-live-c" not in mem.documents(LIVE)


async def test_unscoped_recall_guards_every_later_retain(state_dir: Path) -> None:
    """A recall without a session scope (the /safety/check recall) guards every later retain."""
    settings = get_settings()
    mem = FakeMemory(state_dir=state_dir)
    gw = MemoryGateway(mem, settings)
    now = settings.clock.at_day(12)
    bundle = await gw.safety_recall("amma", [DAY12], now=now)
    text = next(r.text for r in bundle.items if r.bank_id == DAY12)
    out = await gw.retain_session("amma", LIVE, [EventLine(text=text, tags=("event:stop",))],
                                  session_id="stop-1", task="send_money", app="messages", now=now)
    assert not out.written


async def test_identical_fresh_line_from_a_new_session_is_kept() -> None:
    """Practice run 2 / a rehearsed Beat 2: the live-bank recall hands back our own earlier line,
    and the new session's identical line is a NEW observation: it is retained (own document)."""
    settings = get_settings()
    mem = FakeMemory(seed_community=False)
    gw = MemoryGateway(mem, settings)
    now = settings.clock.at_day(1)
    task = load_task("video_call")
    await gw.task_start_recall("amma", [LIVE], task=task, now=now, session_id="live-a")
    first = await gw.retain_session("amma", LIVE, _lines()[:1], session_id="live-a", task="video_call",
                                    app="phone", now=now)
    assert first.written
    bundle = await gw.task_start_recall("amma", [LIVE], task=task, now=now, session_id="live-b")
    assert [r.text for r in bundle.items] == [SLIP_LINE]  # her own line came back from the live bank
    second = await gw.retain_session("amma", LIVE, _lines()[:1], session_id="live-b", task="video_call",
                                     app="phone", now=now)
    assert second.written and second.lines == [SLIP_LINE]
    assert {"session-live-a", "session-live-b"} <= set(mem.documents(LIVE))
    assert [s.session_id for s in gw.remembered_sessions(LIVE)] == ["live-b", "live-a"]


async def test_a_text_recalled_for_one_session_does_not_block_another(state_dir: Path) -> None:
    settings = get_settings()
    mem = FakeMemory(state_dir=state_dir)
    gw = MemoryGateway(mem, settings)
    now = settings.clock.at_day(12)
    bundle = await gw.task_start_recall("amma", [DAY12], task=load_task("video_call"), now=now, session_id="live-a")
    text = bundle.items[0].text
    out = await gw.retain_session("amma", LIVE, [EventLine(text=text, tags=("event:slip",))],
                                  session_id="live-other", task="video_call", app="phone", now=now)
    assert out.written


async def test_not_configured_hindsight_makes_no_calls() -> None:
    """No HINDSIGHT_API_KEY (and not the fake): 0 adapter calls, source cache, nothing written."""
    settings = _settings(fake_all=False, hindsight_api_key=None)
    adapter = HindsightAdapter(base_url="https://example.invalid", api_key=None)
    assert adapter.configured is False

    async def boom(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("the adapter must not be called")

    for name in ("recall", "retain", "ensure_bank", "delete_document", "delete_bank_memories"):
        setattr(adapter, name, boom)
    gw = MemoryGateway(adapter, settings)
    assert gw.configured is False
    now = settings.clock.at_day(12)
    task = load_task("video_call")
    bundle = await gw.task_start_recall("amma", [DAY12, LIVE, FAMILY, COMMUNITY_BANK], task=task, now=now,
                                        session_id="live-x")
    assert (bundle.items, bundle.calls, bundle.source) == ([], 0, "cache")
    assert set(bundle.skipped_banks) == {DAY12, LIVE, FAMILY, COMMUNITY_BANK}
    safety = await gw.safety_recall("amma", [DAY12, LIVE], now=now)
    assert (safety.calls, safety.source) == (0, "cache")
    out = await gw.retain_session("amma", LIVE, _lines(), session_id="live-x", task="video_call", app="phone",
                                  now=now)
    assert not out.written and out.calls == 0 and "HINDSIGHT_API_KEY" in (out.reason_not_written or "")
    fact = await gw.retain_fact("amma", "Chinna is her grandson", now=now)
    assert not fact.retained and fact.calls == 0
    approval = await gw.record_approval_outcome("amma", True, now=now)
    assert not approval.written and approval.calls == 0
    forgot = await gw.forget_session(LIVE, "live-x")
    assert not forgot.deleted
    assert await gw.forget_bank(LIVE) is False
    # with a key the same adapter is configured again
    assert HindsightAdapter(base_url="https://example.invalid", api_key="hsk_x").configured is True


async def test_memory_off_makes_no_calls_anywhere() -> None:
    mem = FakeMemory(seed_community=False)
    gw = MemoryGateway(mem)
    now = get_settings().clock.at_day(12)
    bundle = await gw.task_start_recall("amma", [DAY12, LIVE, FAMILY, COMMUNITY_BANK], task=load_task("video_call"),
                                        now=now, memory="off")
    assert bundle.calls == 0 and bundle.source == "off" and bundle.items == []
    out = await gw.retain_session("amma", LIVE, _lines(), session_id="live-off", task="video_call", app="phone",
                                  now=now, memory="off")
    assert not out.written and out.reason_not_written == MEMORY_OFF_REASON and out.calls == 0
    fact = await gw.retain_fact("amma", "She likes the green button", now=now, memory="off")
    assert not fact.retained and fact.reason_not_written == MEMORY_OFF_REASON
    appr = await gw.record_approval_outcome("amma", True, now=now, memory="off")
    assert not appr.written
    assert (await gw.safety_recall("amma", [LIVE], now=now, memory="off")).calls == 0
    assert mem.total_calls == 0


async def test_retain_fact_and_approval_outcome_lines() -> None:
    settings = get_settings()
    mem = FakeMemory(seed_community=False)
    gw = MemoryGateway(mem, settings)
    now = settings.clock.at_day(12)
    fact = await gw.retain_fact("amma", "  Amma calls the  video app 'pachha app'  ", now=now)
    assert fact.retained and fact.line == "Amma calls the video app 'pachha app'"
    (_, doc, item), = mem.retained
    assert doc.startswith("fact-") and "source:family" in item.tags and item.timestamp == now
    ok = await gw.record_approval_outcome("amma", True, now=now)
    no = await gw.record_approval_outcome("amma", False, now=now + timedelta(minutes=1))
    assert ok.written and ok.lines == [APPROVED_LINE] and no.lines == [DECLINED_LINE]
    texts = [it.content for _, _, it in mem.retained]
    assert APPROVED_LINE in texts and DECLINED_LINE in texts
    assert all("₹" not in t and "xxxx" not in t for t in texts)  # de-identified


async def test_retain_offline_reports_not_written_without_raising() -> None:
    mem = FakeMemory(seed_community=False)
    mem.fail_all = True
    gw = MemoryGateway(mem)
    out = await gw.retain_session("amma", LIVE, _lines(), session_id="live-down", task="video_call", app="phone",
                                  now=get_settings().clock.at_day(1))
    assert not out.written and out.reason_not_written and "offline" in out.reason_not_written
    assert gw.remembered_sessions(LIVE) == []


# ---------------------------------------------------------------------------
# Recall
# ---------------------------------------------------------------------------


async def test_task_start_recall_one_per_bank_in_parallel(state_dir: Path) -> None:
    settings = get_settings()
    mem = FakeMemory(state_dir=state_dir, latency_s=0.05)
    gw = MemoryGateway(mem, settings)
    banks = [DAY12, LIVE, FAMILY, COMMUNITY_BANK, DAY12]  # duplicate on purpose
    bundle = await gw.task_start_recall("amma", banks, task=load_task("video_call"), now=settings.clock.at_day(12))
    assert bundle.calls == 4 == mem.calls["recall"]  # <= one recall per bank
    assert mem.max_in_flight == 4  # all four at once (asyncio.gather)
    assert bundle.source == "hindsight" and bundle.skipped_banks == ()
    own = [r for r in bundle.items if r.bank_id == DAY12]
    clock_obs = next(r for r in own if "clock icon (Recents)" in r.text)
    assert clock_obs.proof_count == 5 and "seen 5 times, last on 2026-11-29" in clock_obs.text
    community = [r for r in bundle.items if r.bank_id == COMMUNITY_BANK]
    assert community and all("Phone app" in r.text or "contact" in r.text or "Recents" in r.text for r in community)
    # community recall filtered by app:phone, so the bank/safety seed lines are not there
    assert not any("AnyDesk" in r.text or "Send button" in r.text for r in community)


async def test_live_bank_recall_is_filtered_to_the_same_sim_day() -> None:
    settings = get_settings()
    mem = FakeMemory(seed_community=False)
    gw = MemoryGateway(mem, settings)
    clock = settings.clock
    await gw.retain_session("amma", LIVE, _lines(), session_id="live-d1", task="video_call", app="phone",
                            now=clock.at_day(1))
    task = load_task("video_call")
    same_day = await gw.task_start_recall("amma", [LIVE], task=task, now=clock.at_day(1) + timedelta(hours=1))
    assert len(same_day.items) == 3
    later = await gw.task_start_recall("amma", [LIVE], task=task, now=clock.at_day(12))
    assert later.items == [] and later.calls == 1
    other_elder = await gw.task_start_recall("nanna", [LIVE], task=task, now=clock.at_day(1))
    assert other_elder.items == []  # strict elder tag


class _UndatedLive(FakeMemory):
    """Real Hindsight may return live-bank results with occurred_start/occurred_end = null."""

    def __init__(self, results: list[RecalledItem]) -> None:
        super().__init__(seed_community=False)
        self.results = results

    async def recall(self, bank_id: str, query: str, **kw: Any) -> list[RecalledItem]:  # type: ignore[override]
        return list(self.results)


async def test_live_bank_day_filter_keeps_undated_results() -> None:
    settings = get_settings()
    clock = settings.clock
    task = load_task("video_call")
    results = [
        RecalledItem(id="u1", text="Amma often needs a moment on the star tab", type="observation", bank_id=LIVE),
        RecalledItem(id="d1", text="dated day 1", type="observation", bank_id=LIVE, occurred_at=clock.at_day(1)),
        RecalledItem(id="d12", text="dated day 12", type="observation", bank_id=LIVE,
                     occurred_at=clock.at_day(12)),
        RecalledItem(id="u2", text=SLIP_LINE, type="observation", bank_id=LIVE),
    ]
    gw = MemoryGateway(_UndatedLive(results), settings)
    # SLIP_LINE was retained by this process on Day 1 only
    await gw.retain_session("amma", LIVE, _lines()[:1], session_id="live-d1", task="video_call", app="phone",
                            now=clock.at_day(1))
    day12 = await gw.task_start_recall("amma", [LIVE], task=task, now=clock.at_day(12), session_id="s12")
    assert [r.id for r in day12.items] == ["u1", "d12"]  # undated kept; Day-1 dated and Day-1 own line dropped
    day1 = await gw.task_start_recall("amma", [LIVE], task=task, now=clock.at_day(1), session_id="s1")
    assert [r.id for r in day1.items] == ["u1", "d1", "u2"]


def test_event_date_uses_only_documented_event_fields() -> None:
    assert event_date({"occurred_start": "2026-11-29T18:00:00+05:30", "occurred_end": "2026-11-30T18:00:00+05:30"}
                      ).day == 29  # type: ignore[union-attr]
    end_only = event_date({"occurred_start": None, "occurred_end": "2026-11-30T12:30:00Z"})
    assert end_only is not None and end_only.day == 30 and end_only.tzinfo is not None
    naive = event_date({"occurred_start": "2026-12-06T12:30:00"})
    assert naive is not None and naive.utcoffset() == timedelta(0)  # naive ISO read as UTC
    assert event_date({"mentioned_at": "2026-12-17T10:00:00Z"}) is None  # retain time is not an event date
    assert event_date({"occurred_start": "not a date"}) is None


async def test_failing_bank_is_skipped_and_source_is_cache(state_dir: Path) -> None:
    settings = get_settings()
    HEALTH.reset()
    mem = FakeMemory(state_dir=state_dir)
    mem.fail_banks = {DAY12}
    gw = MemoryGateway(mem, settings)
    bundle = await gw.task_start_recall("amma", [DAY12, COMMUNITY_BANK], task=load_task("video_call"),
                                        now=settings.clock.at_day(12))
    assert bundle.source == "cache" and bundle.skipped_banks == (DAY12,)
    assert bundle.items and all(r.bank_id == COMMUNITY_BANK for r in bundle.items)
    assert bundle.calls == 2
    snap = HEALTH.snapshot(_settings(fake_all=False, hindsight_api_key="hsk_test_key_not_real"))
    assert snap["hindsight"].state == "fallback" and snap["hindsight"].rung == "cache"
    HEALTH.reset()


class _SlowAdapter(FakeMemory):
    async def recall(self, bank_id: str, query: str, **kw: Any):  # type: ignore[override]
        await asyncio.sleep(5)
        return []


async def test_slow_recall_times_out_without_raising() -> None:
    mem = _SlowAdapter(seed_community=False)
    gw = MemoryGateway(mem, recall_timeout_s=0.05)
    bundle = await gw.task_start_recall("amma", [LIVE], task=load_task("video_call"),
                                        now=get_settings().clock.at_day(1))
    assert bundle.source == "cache" and bundle.items == [] and bundle.skipped_banks == (LIVE,)


async def test_safety_recall_never_carries_message_text() -> None:
    mem = FakeMemory()
    queries: list[str] = []
    orig = mem.recall

    async def spy(bank_id: str, query: str, **kw: Any):  # type: ignore[no-untyped-def]
        queries.append(query)
        return await orig(bank_id, query, **kw)

    mem.recall = spy  # type: ignore[method-assign]
    gw = MemoryGateway(mem)
    bundle = await gw.safety_recall("amma", [LIVE, COMMUNITY_BANK], now=get_settings().clock.at_day(12))
    assert bundle.calls == 2
    assert all("CBI" not in q and "digital arrest" not in q for q in queries)
    assert any("AnyDesk" in r.text for r in bundle.items)  # community safety seed via app:messages


def test_tags_match_semantics() -> None:
    assert tags_match_ok([], ["elder:amma"], "any") and tags_match_ok([], ["elder:amma"], "all")
    assert not tags_match_ok([], ["elder:amma"], "all_strict")
    assert tags_match_ok(["elder:amma", "kc:x"], ["elder:amma"], "all_strict")
    assert not tags_match_ok(["elder:nanna"], ["elder:amma"], "any_strict")
    assert tags_match_ok(["a", "b"], ["b", "a"], "exact") and not tags_match_ok(["a", "b"], ["a"], "exact")
    assert tags_match_ok([], [], "exact") and tags_match_ok(["x"], [], "all_strict")


def test_fake_memory_is_a_memory_adapter() -> None:
    assert isinstance(FakeMemory(seed_community=False), MemoryAdapter)
    assert isinstance(HindsightAdapter(base_url="https://example.invalid", api_key=None), MemoryAdapter)


# ---------------------------------------------------------------------------
# What Sahay remembers + forget
# ---------------------------------------------------------------------------


async def test_summary_sessions_and_forget() -> None:
    settings = get_settings()
    mem = FakeMemory(seed_community=False)
    gw = MemoryGateway(mem, settings)
    clock = settings.clock
    await gw.retain_session("amma", LIVE, _lines(), session_id="live-1", task="video_call", app="phone",
                            now=clock.at_day(1))
    await gw.retain_session("amma", LIVE, _lines()[:1], session_id="live-2", task="video_call", app="phone",
                            now=clock.at_day(12))
    sessions = gw.remembered_sessions(LIVE)
    assert [s.session_id for s in sessions] == ["live-2", "live-1"]  # newest first
    assert sessions[0].day == 12 and sessions[1].day == 1 and sessions[1].lines[0] == SLIP_LINE
    assert all(s.forgettable for s in sessions)

    res = await gw.forget_session(LIVE, "live-1")
    assert res.deleted and res.document_id == "session-live-1" and res.bank_id == LIVE
    assert "session-live-1" not in mem.documents(LIVE)
    assert [s.session_id for s in gw.remembered_sessions(LIVE)] == ["live-2"]
    again = await gw.forget_session(LIVE, "live-1")
    assert not again.deleted and again.reason

    refused = await gw.forget_session(DAY12, "replay-amma-d3-s1")
    assert not refused.deleted and refused.reason and mem.calls["delete_document"] == 2
    assert not await gw.forget_bank(DAY12)
    assert not await gw.forget_bank(COMMUNITY_BANK) and not await gw.forget_bank(FAMILY)
    assert mem.calls["delete_bank_memories"] == 0

    assert await gw.forget_bank(LIVE)
    assert mem.stored_items(LIVE) == [] and gw.remembered_sessions(LIVE) == []


async def test_reset_clears_the_session_list() -> None:
    gw = MemoryGateway(FakeMemory(seed_community=False))
    await gw.retain_session("amma", LIVE, _lines(), session_id="live-r", task="video_call", app="phone",
                            now=get_settings().clock.at_day(1))
    gw.reset()
    assert gw.remembered_sessions(LIVE) == []


def test_is_live_bank() -> None:
    assert is_live_bank("sahay-amma-live") and not is_live_bank(DAY12) and not is_live_bank(COMMUNITY_BANK)


# ---------------------------------------------------------------------------
# HindsightAdapter on a fake client (never the network)
# ---------------------------------------------------------------------------


class _ApiError(Exception):
    def __init__(self, status: int) -> None:
        super().__init__(f"status {status}")
        self.status = status


class _FakeDocs:
    def __init__(self) -> None:
        self.deleted: list[tuple[str, str]] = []

    async def delete_document(self, *, bank_id: str, document_id: str, _request_timeout: float) -> dict:
        if document_id == "missing":
            raise _ApiError(404)
        self.deleted.append((bank_id, document_id))
        return {"success": True}


class _FakeMem:
    async def clear_bank_memories(self, bank_id: str, _request_timeout: float) -> dict:
        return {"success": True}


class _FakeClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.documents = _FakeDocs()
        self.memory = _FakeMem()
        self.fail_recall: BaseException | None = None

    async def arecall(self, **kw: Any) -> dict:
        self.calls.append(("arecall", kw))
        if self.fail_recall:
            raise self.fail_recall
        return {
            "results": [
                {"id": "m1", "text": "Amma often taps the clock", "type": "observation", "proof_count": 5,
                 "occurred_start": "2026-11-29T18:00:00+05:30", "mentioned_at": "2026-12-17T10:00:00Z"},
                {"id": "m2", "text": "x", "type": "something_new", "proof_count": None, "mentioned_at": "2026-12-01T12:30:00Z"},
            ]
        }

    async def aretain_batch(self, **kw: Any) -> dict:
        self.calls.append(("aretain_batch", kw))
        return {"success": True, "items_count": len(kw["items"])}

    async def acreate_bank(self, bank_id: str, **kw: Any) -> dict:
        self.calls.append(("acreate_bank", {"bank_id": bank_id, **kw}))
        return {}


async def test_hindsight_adapter_maps_calls_and_results() -> None:
    client = _FakeClient()
    ad = HindsightAdapter(base_url="https://example.invalid", api_key="hsk_secret_value_123456", client=client)
    now = get_settings().clock.at_day(12)
    items = await ad.recall(DAY12, "q", tags=["elder:amma"], tags_match="all_strict", query_timestamp=now)
    name, kw = client.calls[0]
    assert name == "arecall" and kw["types"] == ["observation"] and kw["budget"] == "low"
    assert kw["tags"] == ["elder:amma"] and kw["tags_match"] == "all_strict" and kw["query_timestamp"] == now.isoformat()
    assert items[0].proof_count == 5 and items[0].occurred_at is not None and items[0].occurred_at.day == 29
    # mentioned_at is the retain time, not the event date: an item without occurred_* is undated
    assert items[1].type == "observation" and items[1].occurred_at is None

    item = RetainItem(content="c", timestamp=now, tags=("elder:amma",), observation_scopes=(("elder:amma",),))
    assert await ad.retain(LIVE, [item], document_id="session-s1") == 1
    name, kw = client.calls[1]
    assert kw["document_id"] == "session-s1" and kw["retain_async"] is False
    assert kw["items"][0]["timestamp"] == now.isoformat() and kw["items"][0]["observation_scopes"] == [["elder:amma"]]

    assert await ad.delete_document(LIVE, "session-s1") is True
    assert await ad.delete_document(LIVE, "missing") is False
    assert await ad.delete_bank_memories(LIVE) is True
    await ad.ensure_bank(LIVE)
    assert client.calls[-1][1]["enable_observations"] is True
    assert "hsk_secret" not in repr(ad)


async def test_hindsight_adapter_errors_become_memory_unavailable_without_the_key() -> None:
    client = _FakeClient()
    key = "hsk_secret_value_123456"
    ad = HindsightAdapter(base_url="https://example.invalid", api_key=key, timeout_s=0.05, client=client)
    now = get_settings().clock.at_day(1)
    client.fail_recall = RuntimeError(f"boom with {key}")
    with pytest.raises(MemoryUnavailable) as info:
        await ad.recall(LIVE, "q", tags=[], tags_match="any", query_timestamp=now)
    assert key not in str(info.value)

    async def slow(**kw: Any) -> dict:
        await asyncio.sleep(1)
        return {}

    client.arecall = slow  # type: ignore[method-assign]
    with pytest.raises(MemoryUnavailable, match="timed out"):
        await ad.recall(LIVE, "q", tags=[], tags_match="any", query_timestamp=now)


async def test_hindsight_adapter_without_key_is_unavailable() -> None:
    ad = HindsightAdapter(base_url="https://example.invalid", api_key=None)
    with pytest.raises(MemoryUnavailable):
        await ad.recall(LIVE, "q", tags=[], tags_match="any", query_timestamp=get_settings().clock.at_day(1))
