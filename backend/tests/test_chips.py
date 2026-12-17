"""The "Why?" chips (CONTRACTS 10.2; DEMO_SCRIPT beats 2, 3, 6).

Own chips come from the deterministic scoreboard (count >= 1); community chips only for a
newcomer with FEATURE_COMMUNITY on, on steps with a known slip and a community seed line.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pytest

from app.config import IST, get_settings
from app.data import load_task
from app.engine import learner
from app.engine.learner import Scoreboard
from app.memory.banks import COMMUNITY_BANK
from app.memory.chips import (
    COMMUNITY_TEXT_DEFAULT,
    build_chipbook,
    relative_day,
    seen_text,
    slip_catalogue,
    slip_label,
)
from app.memory.fake_memory import FakeMemory
from app.memory.gateway import MemoryGateway
from app.memory.scoreboard_store import save_scoreboard

DAY12 = "sahay-amma-day12"
RECENTS = ("find_star", "phone.tab.recents")


def _day12_scoreboard() -> Scoreboard:
    clock = get_settings().clock
    sb = Scoreboard(elder_id="amma")
    for day in range(1, 6):  # 5 Recents slips, the last on Day 5 = Sun 29 Nov
        learner.apply_slip(sb, "find_star", "phone.tab.recents", now=clock.at_day(day))
    sb.task_sessions["video_call"] = 11
    return sb


def test_sim_calendar_matches_the_demo_script() -> None:
    clock = get_settings().clock
    assert clock.date_of_day(12) == date(2026, 12, 6) and clock.date_of_day(12).strftime("%A") == "Sunday"
    assert clock.date_of_day(5) == date(2026, 11, 29)


async def test_beat2_day1_newcomer_gets_community_chips_only() -> None:
    settings = get_settings()
    now = settings.clock.at_day(1)
    task = load_task("video_call")
    gw = MemoryGateway(FakeMemory(), settings)
    bundle = await gw.task_start_recall("amma", ["sahay-amma-day1", "sahay-amma-live", COMMUNITY_BANK],
                                        task=task, now=now)
    sb = Scoreboard(elder_id="amma")
    book = build_chipbook(task, sb, recalled=bundle.items, now=now, newcomer=sb.is_newcomer("video_call"),
                          community_enabled=settings.feature_community)
    assert book.own == {}
    assert set(book.community) == {"find_star", "find_video_button"}
    star = book.community["find_star"]
    assert star.source == "community"
    assert star.text == "Other elders often slip onto the clock here (simulated cohort)"
    assert book.community["find_video_button"].text == (
        "Other elders often press the voice-call button here (simulated cohort)"
    )
    community_ids = {r.id for r in bundle.items if r.bank_id == COMMUNITY_BANK}
    assert star.memory_ids and set(star.memory_ids) <= community_ids
    assert book.community["find_video_button"].memory_ids
    assert star.proof_count is None and star.last_seen is None


async def test_beat3_day12_own_chip_seen_5_times_last_sunday(tmp_path: Path) -> None:
    settings = get_settings()
    now = settings.clock.at_day(12)
    task = load_task("video_call")
    sb = _day12_scoreboard()
    save_scoreboard(DAY12, sb, tmp_path)
    gw = MemoryGateway(FakeMemory(state_dir=tmp_path), settings)
    bundle = await gw.task_start_recall("amma", [DAY12, "sahay-amma-live", COMMUNITY_BANK], task=task, now=now)
    book = build_chipbook(task, sb, recalled=bundle.items, now=now, newcomer=sb.is_newcomer("video_call"),
                          community_enabled=True)
    assert book.community == {}  # not a newcomer
    chip = book.own[RECENTS]
    assert chip.text == "Seen 5 times, last Sunday"
    assert chip.source == "own" and chip.proof_count == 5 and chip.last_seen == date(2026, 11, 29)
    own_obs = [r for r in bundle.items if r.bank_id == DAY12 and "clock icon" in r.text]
    assert chip.memory_ids == [r.id for r in own_obs]
    # no voice-handset slip in the scoreboard -> no chip for tap_video (Beat 3: exactly one warn)
    assert ("find_video_button", "phone.contact.btn.voice") not in book.own


def test_own_chip_works_without_any_recall_source_cache() -> None:
    now = get_settings().clock.at_day(12)
    book = build_chipbook(load_task("video_call"), _day12_scoreboard(), recalled=[], now=now, newcomer=False,
                          community_enabled=True)
    assert book.own[RECENTS].text == "Seen 5 times, last Sunday" and book.own[RECENTS].memory_ids == []


def test_seen_once_and_older_dates() -> None:
    clock = get_settings().clock
    sb = Scoreboard(elder_id="amma")
    learner.apply_slip(sb, "find_star", "phone.tab.recents", now=clock.at_day(11))
    book = build_chipbook(load_task("video_call"), sb, recalled=[], now=clock.at_day(12), newcomer=False,
                          community_enabled=False)
    assert book.own[RECENTS].text == "Seen once, yesterday" and book.own[RECENTS].proof_count == 1
    assert seen_text(3, date(2026, 11, 25), clock.at_day(12)) == "Seen 3 times, last on 25 Nov"


def test_no_community_chip_when_flag_off_or_not_newcomer() -> None:
    now = get_settings().clock.at_day(1)
    task = load_task("video_call")
    fresh = Scoreboard(elder_id="nanna")
    assert build_chipbook(task, fresh, recalled=[], now=now, newcomer=True, community_enabled=False).community == {}
    assert build_chipbook(task, fresh, recalled=[], now=now, newcomer=False, community_enabled=True).community == {}


def test_community_chip_needs_a_known_slip_and_a_seed_line() -> None:
    # send_money's bank_find_send has a seed line but no known slip -> no community chip
    now = get_settings().clock.at_day(1)
    book = build_chipbook(load_task("send_money"), Scoreboard(elder_id="amma"), recalled=[], now=now,
                          newcomer=True, community_enabled=True)
    assert book.community == {} and book.own == {}
    assert COMMUNITY_TEXT_DEFAULT.endswith("(simulated cohort)")


def test_memory_off_scoreboard_gives_an_empty_chipbook() -> None:
    now = get_settings().clock.at_day(12)
    book = build_chipbook(load_task("video_call"), Scoreboard(elder_id="amma"), recalled=[], now=now,
                          newcomer=True, community_enabled=False)
    assert book.own == {} and book.community == {}


@pytest.mark.parametrize(
    ("d", "expected"),
    [
        (date(2026, 12, 6), "today"),
        (date(2026, 12, 5), "yesterday"),
        (date(2026, 12, 4), "last Friday"),
        (date(2026, 11, 29), "last Sunday"),
        (date(2026, 11, 28), "on 28 Nov"),
        (date(2025, 12, 1), "on 1 Dec 2025"),
        (date(2026, 12, 9), "on 9 Dec"),  # a future date is never "last ..."
    ],
)
def test_relative_day(d: date, expected: str) -> None:
    now = datetime(2026, 12, 6, 18, 0, tzinfo=IST)
    assert relative_day(d, now) == expected


def test_slip_catalogue_and_labels() -> None:
    cat = slip_catalogue()
    assert cat[RECENTS].label_en == "the clock icon (Recents) next to the star"
    assert cat[RECENTS].step_id == "find_star" and cat[RECENTS].app == "phone"
    assert slip_label("find_contact_photo", "wrong_person") == "a different person's photo"
    assert slip_label("find_star", "unknown.el.x") == "unknown.el.x"
