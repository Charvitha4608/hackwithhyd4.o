"""Sahay's Notebook (DEMO_SCRIPT beat 4): per-day snapshots, line diffs, template pages."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from app.config import get_settings
from app.contracts import MENTAL_MODEL_ID_PATTERN, NotebookDay, NotebookModel
from app.engine import learner
from app.engine.learner import Scoreboard
from app.memory.notebook import (
    TEMPLATE_SOURCE,
    diff_days,
    load_notebook,
    model_specs,
    save_snapshot,
    template_snapshot,
)

IDS = ["how-amma-learns", "amma-usual-slips", "what-amma-does-alone", "amma-people-and-words"]
TITLES = ["How Amma learns", "Amma's usual slips", "What Amma does alone", "Amma's people and words"]


def _day(n: int, slips: str, alone: str) -> NotebookDay:
    return NotebookDay(
        day=n,
        sim_date=get_settings().clock.date_of_day(n),
        models=[
            NotebookModel(name="amma-usual-slips", title_en="Amma's usual slips", content=slips, based_on=["hindsight"]),
            NotebookModel(name="what-amma-does-alone", title_en="What Amma does alone", content=alone),
        ],
    )


def _trained_scoreboard() -> Scoreboard:
    """Days 1-11 of Amma: Recents slips on days 1-5, then mostly alone; one fake-police STOP on day 8."""
    clock = get_settings().clock
    sb = Scoreboard(elder_id="amma")
    for day in range(1, 12):
        now = clock.at_day(day)
        learner.apply_success(sb, "open_phone_app", unprompted=day > 1, now=now)
        if day <= 5:
            learner.apply_slip(sb, "find_star", "phone.tab.recents", now=now)
            learner.apply_success(sb, "find_star", unprompted=False, now=now)
        else:
            learner.apply_success(sb, "find_star", unprompted=True, now=now)
        learner.apply_success(sb, "find_contact_photo", unprompted=day > 2, now=now)
        learner.apply_success(sb, "find_video_button", unprompted=day > 3, now=now)
        learner.finish_session(sb, "video_call")
    learner.apply_stop(sb, ["R3", "R4"], now=clock.at_day(8))
    learner.apply_payment(sb, 2000)
    return sb


def test_load_notebook_sorts_days_and_diffs_lines(tmp_path: Path) -> None:
    save_snapshot("amma", _day(12, "- Slips onto Recents ~1 in 4\n- Warn at step 2", "- Finds the star alone"),
                  notebook_dir=tmp_path)
    save_snapshot("amma", _day(1, "- Doesn't know where Favourites is\n- Warn at step 2", ""), notebook_dir=tmp_path)
    (tmp_path / "amma" / "notes.txt").write_text("ignored", encoding="utf-8")
    (tmp_path / "amma" / "day_99.json").write_text("{not json", encoding="utf-8")  # skipped, not fatal

    nb = load_notebook("amma", notebook_dir=tmp_path)
    assert [d.day for d in nb.days] == [1, 12]
    assert nb.days[1].sim_date == date(2026, 12, 6)
    by_model = {d.model_name: d for d in nb.diffs}
    slips = by_model["amma-usual-slips"]
    assert (slips.from_day, slips.to_day) == (1, 12)
    assert slips.added == ["- Slips onto Recents ~1 in 4"]
    assert slips.removed == ["- Doesn't know where Favourites is"]
    assert by_model["what-amma-does-alone"].added == ["- Finds the star alone"]
    assert by_model["what-amma-does-alone"].removed == []
    assert nb.days[1].models[0].based_on == ["hindsight"]


def test_missing_folder_gives_no_days(tmp_path: Path) -> None:
    nb = load_notebook("nanna", notebook_dir=tmp_path)
    assert nb.elder_id == "nanna" and nb.days == [] and nb.diffs == []


def test_diff_handles_a_model_that_appears_or_disappears() -> None:
    a = _day(1, "- a", "- b")
    b = NotebookDay(day=3, sim_date=date(2026, 11, 27), models=[a.models[0]])
    diffs = {d.model_name: d for d in diff_days(a, b)}
    assert diffs["what-amma-does-alone"].removed == ["- b"] and diffs["what-amma-does-alone"].added == []
    assert diffs["amma-usual-slips"].added == diffs["amma-usual-slips"].removed == []


def test_snapshot_roundtrip_is_deterministic(tmp_path: Path) -> None:
    snap = template_snapshot("amma", _trained_scoreboard(), day=12, clock=get_settings().clock)
    p1 = save_snapshot("amma", snap, notebook_dir=tmp_path)
    first = p1.read_text(encoding="utf-8")
    save_snapshot("amma", template_snapshot("amma", _trained_scoreboard(), day=12, clock=get_settings().clock),
                  notebook_dir=tmp_path)
    assert p1.read_text(encoding="utf-8") == first
    assert NotebookDay.model_validate(json.loads(first)) == snap


def test_template_day1_reads_sensibly() -> None:
    snap = template_snapshot("amma", Scoreboard(elder_id="amma"), day=1, clock=get_settings().clock)
    assert snap.day == 1 and snap.sim_date == date(2026, 11, 25)
    assert [m.name for m in snap.models] == IDS and [m.title_en for m in snap.models] == TITLES
    assert all(re.match(MENTAL_MODEL_ID_PATTERN, m.name) for m in snap.models)
    assert all(m.based_on == [TEMPLATE_SOURCE] for m in snap.models)
    pages = {m.name: m.content for m in snap.models}
    assert pages["how-amma-learns"] == "- No sessions yet: Sahay will give full guidance on every step."
    assert pages["amma-usual-slips"].startswith("- No slips seen yet")
    assert pages["what-amma-does-alone"] == "- Nothing yet: Sahay guides every step."
    assert "Trusted person: chinna (Arjun" in pages["amma-people-and-words"]
    assert "₹6,000" in pages["amma-people-and-words"]  # max(3 x 2,000, 5,000)
    for m in snap.models:
        assert all(line.startswith("- ") for line in m.content.splitlines())


def test_template_trained_scoreboard_and_diff_from_day1() -> None:
    clock = get_settings().clock
    day1 = template_snapshot("amma", Scoreboard(elder_id="amma"), day=1, clock=clock)
    day12 = template_snapshot("amma", _trained_scoreboard(), day=12, clock=clock)
    pages = {m.name: m.content for m in day12.models}
    assert "Sessions so far: video call 11." in pages["how-amma-learns"]
    # Plain step name, never the slug: families and judges read this page (website audit, 19 Dec).
    assert "find_star" not in pages["amma-usual-slips"]
    assert (
        "Taps the clock icon (Recents) next to the star at the Find star (video call) step: "
        "5 times, last on Sun 29 Nov."
    ) in pages["amma-usual-slips"]
    assert "fake-police message: once, last on Wed 2 Dec" in pages["amma-usual-slips"]
    assert "alone, no help needed" in pages["what-amma-does-alone"]
    assert "Largest payment Amma completed: ₹2,000." in pages["what-amma-does-alone"]
    diffs = diff_days(day1, day12)
    assert len(diffs) == 4
    assert any(d.added for d in diffs) and any(d.removed for d in diffs)
    # people page is the same on both days (nothing about her people changed)
    people = next(d for d in diffs if d.model_name == "amma-people-and-words")
    assert people.added == people.removed == []


def test_model_ids_use_hyphens_for_elder_ids_with_underscores() -> None:
    ids = [mid for mid, _ in model_specs("big_amma", "Big Amma")]
    assert ids == ["how-big-amma-learns", "big-amma-usual-slips", "what-big-amma-does-alone",
                   "big-amma-people-and-words"]
    assert all(re.match(MENTAL_MODEL_ID_PATTERN, i) for i in ids)


def test_served_notebook_never_shows_a_step_slug() -> None:
    """Hindsight's mental models quote the retained event lines, which carry step slugs by design
    (AGENTS.md 5.6). load_notebook() must rewrite every one to the plain name families read
    (docs/DECISIONS.md, 19 Dec), whoever wrote the page."""
    import re

    from app.memory.notebook import load_notebook

    slug = re.compile(r"'[a-z][a-z0-9]*(?:_[a-z0-9]+)+'")
    for elder in ("amma", "nanna"):
        nb = load_notebook(elder)
        for day in nb.days:
            for model in day.models:
                found = slug.findall(model.content)
                assert not found, f"{elder} day {day.day} [{model.name}] shows {found}"
    # and the plain name really is there on a page Hindsight wrote
    amma = {d.day: d for d in load_notebook("amma").days}
    assert "Find star (video call)" in amma[8].models[0].content
