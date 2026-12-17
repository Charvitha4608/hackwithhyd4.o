"""The "Why?" chips (docs/CONTRACTS.md 10.2): built ONCE at session start, then only attached.

* ``own`` chip: for every known slip ``(kc, element)`` of the task whose count in the FROZEN
  scoreboard is >= 1: "Seen 5 times, last Sunday" with ``proof_count`` and ``last_seen`` (a
  simulated date). The NUMBERS come from the deterministic scoreboard (invariant 1: memory never
  decides); Hindsight's recalled observations only add their ids as evidence (``memory_ids``),
  so the chip works the same with ``source: cache``.
* ``community`` chip: only for a NEWCOMER to the task (no earlier sessions) with
  ``FEATURE_COMMUNITY`` on, and only on steps that have a known slip AND a community seed line
  (``app.data.community_kcs()``). Text is labelled "(simulated cohort)" until real pilot data.

Pure: ``now`` is passed in; the only reads are the cached task maps / community seed.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime

from app.config import IST
from app.contracts import Chip, RecalledItem, TaskMap
from app.data import community_kcs, load_tasks
from app.engine.learner import Scoreboard
from app.engine.types import ChipBook
from app.memory.banks import COMMUNITY_BANK

#: slip element used by engine row 8 (a different person's photo)
WRONG_PERSON = "wrong_person"
WRONG_PERSON_LABEL = "a different person's photo"

#: kc-specific community chip text (CONTRACTS 10.2); anything else gets the default
COMMUNITY_TEXT: dict[str, str] = {
    "find_star": "Other elders often slip onto the clock here (simulated cohort)",
    "find_video_button": "Other elders often press the voice-call button here (simulated cohort)",
}
COMMUNITY_TEXT_DEFAULT = "Other elders often slip here (simulated cohort)"

_WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


@dataclass(frozen=True)
class SlipInfo:
    """What the task maps say about one known slip (used by chips, FakeMemory, the Notebook)."""

    kc: str
    element: str
    label_en: str
    step_id: str
    task_id: str
    app: str


@dataclass(frozen=True)
class KcInfo:
    kc: str
    step_id: str
    task_id: str
    app: str
    risky: bool


def slip_catalogue() -> dict[tuple[str, str], SlipInfo]:
    """(kc, element) -> SlipInfo for every known slip in every task map (first task wins)."""
    out: dict[tuple[str, str], SlipInfo] = {}
    for task in load_tasks().values():
        for step in task.steps:
            for slip in step.known_slips:
                out.setdefault(
                    (step.kc, slip.element),
                    SlipInfo(step.kc, slip.element, slip.label_en, step.step_id, task.task_id, task.app),
                )
    return out


def kc_catalogue() -> dict[str, KcInfo]:
    """kc -> the first step that trains it (a kc shared by tasks, e.g. open_bank_app, is risky if
    any of its steps is risky)."""
    out: dict[str, KcInfo] = {}
    for task in load_tasks().values():
        for step in task.steps:
            prev = out.get(step.kc)
            if prev is None:
                out[step.kc] = KcInfo(step.kc, step.step_id, task.task_id, task.app, step.risky)
            elif step.risky and not prev.risky:
                out[step.kc] = KcInfo(prev.kc, prev.step_id, prev.task_id, prev.app, True)
    return out


def slip_label(kc: str, element: str) -> str:
    """English label of a slip element ("the clock icon (Recents) next to the star")."""
    if element == WRONG_PERSON:
        return WRONG_PERSON_LABEL
    info = slip_catalogue().get((kc, element))
    return info.label_en if info else element


def _sim_date(now: datetime) -> date:
    return now.astimezone(IST).date() if now.tzinfo else now.date()


def relative_day(d: date, now: datetime) -> str:
    """'today' · 'yesterday' · 'last Sunday' (2-7 days ago) · 'on 29 Nov' (else; + year if not
    the year of ``now``). ``now`` is the SimClock now, never the wall clock."""
    today = _sim_date(now)
    delta = (today - d).days
    if delta == 0:
        return "today"
    if delta == 1:
        return "yesterday"
    if 2 <= delta <= 7:
        return f"last {_WEEKDAYS[d.weekday()]}"
    label = f"on {d.day} {d.strftime('%b')}"
    return label if d.year == today.year else f"{label} {d.year}"


def seen_text(count: int, last: date | None, now: datetime) -> str:
    """'Seen 5 times, last Sunday' / 'Seen once, yesterday' / 'Seen 3 times, last on 29 Nov'."""
    times = "once" if count == 1 else f"{count} times"
    if last is None:
        return f"Seen {times}"
    rel = relative_day(last, now)
    if rel.startswith("on "):
        rel = f"last {rel}"
    return f"Seen {times}, {rel}"


def _keywords(*phrases: str) -> list[str]:
    """Lower-case phrases worth looking for in recalled text: each phrase, its words in
    brackets ("Recents"), and the part before 'next to' / '(' ("the clock icon")."""
    out: list[str] = []
    for p in phrases:
        if not p:
            continue
        low = p.lower().strip()
        out.append(low)
        out.append(low.replace("_", " "))
        out.extend(w.strip().lower() for w in re.findall(r"\(([^)]+)\)", p))
        head = re.split(r"\s+next to\s+|\s*\(", low)[0].strip()
        if head.startswith("the "):
            head = head[4:]
        out.append(head)
    seen: set[str] = set()
    return [k for k in out if len(k) >= 4 and not (k in seen or seen.add(k))]


def _matching_ids(items: Iterable[RecalledItem], keywords: Sequence[str]) -> list[str]:
    ids: list[str] = []
    for item in items:
        text = item.text.lower()
        if any(k in text for k in keywords) and item.id not in ids:
            ids.append(item.id)
    return ids


def build_chipbook(
    task: TaskMap,
    scoreboard: Scoreboard,
    *,
    recalled: Sequence[RecalledItem],
    now: datetime,
    newcomer: bool,
    community_enabled: bool,
) -> ChipBook:
    """Own chips (scoreboard count >= 1) + community chips (newcomer, flag on, seed line exists).

    ``scoreboard`` must be the FROZEN copy taken at session start. With memory OFF the caller
    passes a fresh Scoreboard, no recalls and ``community_enabled=False`` -> an empty ChipBook.
    """
    own_items = [r for r in recalled if r.bank_id != COMMUNITY_BANK]
    community_items = [r for r in recalled if r.bank_id == COMMUNITY_BANK]
    own: dict[tuple[str, str], Chip] = {}
    community: dict[str, Chip] = {}
    seeded = community_kcs() if (newcomer and community_enabled) else frozenset()

    for step in task.steps:
        for slip in step.known_slips:
            stat = scoreboard.slip_stat(step.kc, slip.element)
            if stat.count >= 1:
                own[(step.kc, slip.element)] = Chip(
                    text=seen_text(stat.count, stat.last_seen, now),
                    source="own",
                    memory_ids=_matching_ids(own_items, _keywords(slip.label_en, step.kc, step.step_id)),
                    proof_count=stat.count,
                    last_seen=stat.last_seen,
                )
        if step.known_slips and step.kc in seeded and step.kc not in community:
            labels = [s.label_en for s in step.known_slips]
            community[step.kc] = Chip(
                text=COMMUNITY_TEXT.get(step.kc, COMMUNITY_TEXT_DEFAULT),
                source="community",
                memory_ids=_matching_ids(community_items, _keywords(*labels, step.kc)),
            )
    return ChipBook(own=own, community=community)
