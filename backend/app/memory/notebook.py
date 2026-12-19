"""Sahay's Notebook: four mental models per elder, snapshotted per SIMULATED day (CONTRACTS 9).

Hindsight's own mental-model history stores wall-clock refresh times ("17 Dec 14:03"), so the
replay saves its own snapshot per simulated day to ``data/notebook/<elder>/day_<n>.json``
(Day N = the state at the START of Day N). This module:

* ``load_notebook(elder_id)`` reads those files for ``GET /api/notebook/{elder_id}`` and adds
  line-level diffs between consecutive days (green = new belief, struck = dropped belief);
* ``template_snapshot(...)`` writes the same four pages deterministically from a skill scoreboard,
  for when Hindsight's mental models are not built yet (``--dry-run``, Hindsight offline). Its
  ``based_on`` says so: ``["scoreboard (simulated template)"]``.

The text is English for family and judges; nothing here is spoken on the phone.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from pydantic import ValidationError

from app.config import SimClock
from app.contracts import NotebookDay, NotebookDiff, NotebookModel, NotebookResponse
from app.data import NOTEBOOK_DIR, load_family
from app.engine.learner import Scoreboard
from app.engine.levels import L0, L3, level_for, step_level
from app.memory.chips import kc_catalogue, slip_catalogue, slip_label

TEMPLATE_SOURCE = "scoreboard (simulated template)"
_DAY_FILE = re.compile(r"^day_(\d+)\.json$")

#: what each help level means, in family words (CONTRACTS 10.4)
LEVEL_TEXT: dict[int, str] = {
    0: "needs full guidance (finger and the full spoken direction)",
    1: "a short spoken hint is enough",
    2: "knows it; Sahay waits a few seconds before any hint",
    3: "does it alone; Sahay stays quiet and cheers at the end",
}
_STOP_TEXT: dict[str, str] = {
    "authority": "a fake-police message",
    "secret": "a secret-code request",
    "install": "an install request",
}


# ---------------------------------------------------------------------------
# Model ids and titles
# ---------------------------------------------------------------------------


def _slug(elder_id: str) -> str:
    """Mental-model ids use hyphens only (Hindsight rejects underscores)."""
    return elder_id.replace("_", "-")


def model_specs(elder_id: str, elder_display: str) -> list[tuple[str, str]]:
    """[(mental-model id, English title)] in Notebook order."""
    e = _slug(elder_id)
    return [
        (f"how-{e}-learns", f"How {elder_display} learns"),
        (f"{e}-usual-slips", f"{elder_display}'s usual slips"),
        (f"what-{e}-does-alone", f"What {elder_display} does alone"),
        (f"{e}-people-and-words", f"{elder_display}'s people and words"),
    ]


# ---------------------------------------------------------------------------
# Reading snapshots + diffs
# ---------------------------------------------------------------------------


def _lines(content: str) -> list[str]:
    return [ln.strip() for ln in content.splitlines() if ln.strip()]


def diff_days(old: NotebookDay, new: NotebookDay) -> list[NotebookDiff]:
    """Line-level diff per model (stable order: added in the new page's order, removed in the old)."""
    old_models = {m.name: m for m in old.models}
    new_models = {m.name: m for m in new.models}
    names = [m.name for m in new.models] + [n for n in old_models if n not in new_models]
    out: list[NotebookDiff] = []
    for name in names:
        before = _lines(old_models[name].content) if name in old_models else []
        after = _lines(new_models[name].content) if name in new_models else []
        before_set, after_set = set(before), set(after)
        out.append(
            NotebookDiff(
                from_day=old.day,
                to_day=new.day,
                model_name=name,
                added=[ln for ln in after if ln not in before_set],
                removed=[ln for ln in before if ln not in after_set],
            )
        )
    return out


def load_notebook(elder_id: str, *, notebook_dir: Path = NOTEBOOK_DIR) -> NotebookResponse:
    """Every saved snapshot of the elder, sorted by day, with diffs between consecutive days.
    A missing folder gives ``days: []`` (the replay has not run yet). Unreadable files are skipped
    so one bad file never breaks the Notebook page on stage."""
    folder = notebook_dir / elder_id
    days: list[NotebookDay] = []
    if folder.is_dir():
        for path in folder.iterdir():
            if not _DAY_FILE.match(path.name):
                continue
            try:
                days.append(_plain_step_names(
                    NotebookDay.model_validate(json.loads(path.read_text(encoding="utf-8")))))
            except (OSError, ValueError, ValidationError):
                continue
    days.sort(key=lambda d: d.day)
    diffs = [d for a, b in zip(days, days[1:], strict=False) for d in diff_days(a, b)]
    return NotebookResponse(elder_id=elder_id, days=days, diffs=diffs)


#: step slugs as they appear quoted in prose Hindsight wrote ("the 'find_star' step")
_SLUG_IN_PROSE = re.compile(r"'(?P<slug>[a-z][a-z0-9]*(?:_[a-z0-9]+)+)'")


def _plain_step_names(day: NotebookDay) -> NotebookDay:
    """Rewrite any step slug quoted in a page's prose to the plain name families read
    ("the 'find_star' step" -> "the Find star (video call) step"), whatever wrote the page.

    The template pages already do this when they are built. Hindsight's mental models quote the
    retained event lines instead, and those carry slugs by design (AGENTS.md 5.6), so the same
    rule has to be applied when the page is read. Memory itself is untouched: this is display
    only (docs/DECISIONS.md, 19 Dec, "The Notebook names steps in plain words, never the slug").
    """
    steps = {info.step_id: info for info in kc_catalogue().values()}
    if not steps:
        return day

    def fix(text: str) -> str:
        return _SLUG_IN_PROSE.sub(
            lambda m: (f"{_step_name(m.group('slug'), steps[m.group('slug')].task_id)}"
                       if m.group("slug") in steps else m.group(0)),
            text,
        )

    changed = [m.model_copy(update={"content": fix(m.content)}) for m in day.models]
    return day.model_copy(update={"models": changed})


def save_snapshot(elder_id: str, snapshot: NotebookDay, *, notebook_dir: Path = NOTEBOOK_DIR) -> Path:
    """Scripts only (replay). Deterministic JSON so re-runs give identical files."""
    path = notebook_dir / elder_id / f"day_{snapshot.day}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(snapshot.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return path


# ---------------------------------------------------------------------------
# Deterministic template pages from a scoreboard
# ---------------------------------------------------------------------------


def _step_name(step_id: str, task_id: str) -> str:
    return f"{step_id.replace('_', ' ').capitalize()} ({task_id.replace('_', ' ')})"


def _date_text(d: date | None) -> str:
    return f"{d.strftime('%a')} {d.day} {d.strftime('%b')}" if d else "an earlier day"


def _times(n: int) -> str:
    return "once" if n == 1 else ("twice" if n == 2 else f"{n} times")


def _seen_kcs(sb: Scoreboard) -> list[str]:
    """kcs she has practised, in task-map order (unknown kcs last, sorted)."""
    order = list(kc_catalogue())
    seen = [k for k in order if k in sb.kcs]
    return seen + sorted(k for k in sb.kcs if k not in order)


def _has_history(sb: Scoreboard) -> bool:
    return bool(sb.kcs or sb.slips or sb.stops or any(sb.task_sessions.values()) or sb.max_paid)


def _learns(sb: Scoreboard, clock_day: int, clock: SimClock) -> list[str]:
    if not _has_history(sb):
        return ["- No sessions yet: Sahay will give full guidance on every step."]
    now = clock.at_day(clock_day)
    kcs = kc_catalogue()
    out: list[str] = []
    sessions = [f"{t.replace('_', ' ')} {n}" for t, n in sorted(sb.task_sessions.items()) if n]
    if sessions:
        out.append(f"- Sessions so far: {', '.join(sessions)}.")
    rusty: list[str] = []
    for kc in _seen_kcs(sb):
        info = kcs.get(kc)
        st = sb.kc(kc)
        level, _eff = step_level(st, now, risky=bool(info and info.risky))
        name = _step_name(info.step_id, info.task_id) if info else kc.replace("_", " ")
        out.append(f"- {name}: {LEVEL_TEXT[level]}.")
        if level < level_for(st.p_known) and not (info and info.risky and level == 1):
            rusty.append(name)
    for name in rusty:
        out.append(f"- {name} is a bit rusty after a gap: one more hint than last time.")
    if any(kcs[k].risky for k in sb.kcs if k in kcs):
        out.append("- Money steps always get at least a short spoken check, never silence.")
    unprompted = sum(st.unprompted for st in sb.kcs.values())
    if unprompted:
        out.append(f"- Found the right button without any hint {_times(unprompted)}.")
    return out


def _slips(sb: Scoreboard, who: str) -> list[str]:
    cat = slip_catalogue()
    kcs = kc_catalogue()
    out: list[str] = []
    for key, stat in sorted(sb.slips.items(), key=lambda kv: (-kv[1].count, kv[0])):
        if not stat.count:
            continue
        kc, _, element = key.partition("|")
        info = cat.get((kc, element))
        kc_info = kcs.get(kc)
        # Plain words, not the slug: this page is read by families and judges, so a step is named
        # the way the Skills list names it ("Find star (video call)"), never "find_star".
        step_id = info.step_id if info else (kc_info.step_id if kc_info else kc)
        task_id = info.task_id if info else (kc_info.task_id if kc_info else "")
        step = _step_name(step_id, task_id) if task_id else step_id.replace("_", " ").capitalize()
        out.append(
            f"- Taps {slip_label(kc, element)} at the {step} step: {_times(stat.count)}, "
            f"last on {_date_text(stat.last_seen)}. Sahay now warns before this step."
        )
    for group, stat in sorted(sb.stops.items()):
        if stat.count:
            out.append(
                f"- Stopped before paying after {_STOP_TEXT.get(group, 'a scam message')}: "
                f"{_times(stat.count)}, last on {_date_text(stat.last_seen)}."
            )
    return out or [f"- No slips seen yet: Sahay does not warn {who} about anything in advance."]


def _alone(sb: Scoreboard, clock_day: int, clock: SimClock, who: str) -> list[str]:
    if not _has_history(sb):
        return ["- Nothing yet: Sahay guides every step."]
    now = clock.at_day(clock_day)
    kcs = kc_catalogue()
    out: list[str] = []
    for kc in _seen_kcs(sb):
        info = kcs.get(kc)
        level, _ = step_level(sb.kc(kc), now, risky=bool(info and info.risky))
        if level == L3:
            name = _step_name(info.step_id, info.task_id) if info else kc.replace("_", " ")
            out.append(f"- {name}: alone, no help needed.")
    if not out:
        guided = all(
            step_level(sb.kc(k), now, risky=bool(kcs.get(k) and kcs[k].risky))[0] == L0 for k in sb.kcs
        )
        out.append(
            "- Nothing fully alone yet: Sahay still guides every step."
            if guided
            else "- Nothing fully alone yet, but the hints are getting shorter."
        )
    if sb.max_paid:
        out.append(f"- Largest payment {who} completed: ₹{sb.max_paid:,}.")
    for task_id, p in sorted(sb.practice.items()):
        if p.runs or p.real_done:
            line = f"- Practice runs of {task_id.replace('_', ' ')} (pretend money): {p.runs}, clean in a row: {p.streak}."
            if p.real_done:
                line += f" Real ones done: {p.real_done}."
            out.append(line)
    return out


def _people(elder_id: str) -> list[str]:
    try:
        fam = load_family()
        elder = fam.elder(elder_id)
    except (KeyError, FileNotFoundError):
        return ["- No family list yet."]
    out: list[str] = []
    trusted = fam.contact(elder.trusted_person)
    if trusted:
        out.append(
            f"- Trusted person: {trusted.contact_id} ({trusted.name_en}, {trusted.relation_en}); "
            "the STOP screen shows this photo."
        )
    for c in fam.contacts:
        words = list(dict.fromkeys(w for k in ("romanised", "translated") for w in c.aliases.get(k, [])))
        line = f"- {c.contact_id}: {c.name_en}, {c.relation_en}"
        if words:
            line += f"; may be called {', '.join(words)}"
        out.append(line + ".")
    limit = max(3 * elder.usual_max_payment, fam.approval_threshold)
    names = ", ".join(sorted(fam.trusted_payees))
    out.append(f"- Trusted payees: {names}. A new payee with more than ₹{limit:,} needs a family check.")
    consent = elder.consent.tell_family
    told = "yes" if consent else ("no" if consent is False else "not asked yet")
    out.append(f"- Family may be told about risky moments: {told}.")
    return out


def template_snapshot(
    elder_id: str,
    scoreboard: Scoreboard,
    *,
    day: int,
    clock: SimClock,
    elder_display: str | None = None,
) -> NotebookDay:
    """The four Notebook pages for the START of ``day`` from a scoreboard (deterministic)."""
    who = elder_display
    if who is None:
        try:
            who = load_family().elder(elder_id).display_en
        except KeyError:
            who = elder_id.replace("_", " ").title()
    bodies: Sequence[list[str]] = (
        _learns(scoreboard, day, clock),
        _slips(scoreboard, who),
        _alone(scoreboard, day, clock, who),
        _people(elder_id),
    )
    models = [
        NotebookModel(name=name, title_en=title, content="\n".join(body), based_on=[TEMPLATE_SOURCE])
        for (name, title), body in zip(model_specs(elder_id, who), bodies, strict=True)
    ]
    return NotebookDay(day=day, sim_date=clock.date_of_day(day), models=models)
