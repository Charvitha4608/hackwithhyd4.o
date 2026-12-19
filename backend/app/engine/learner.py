"""Learner model + skill scoreboard (docs/CONTRACTS.md 9 "Skill scoreboard" and 10.4).

PURE: no I/O, no clock reads (``now`` is always passed in). File load/save lives in
``app/memory/scoreboard_store.py``.

Design defaults, not research values (say so in the README):
* per kc ``p_known`` starts 0.15; unprompted correct ``p += 0.35(1-p)``; correct after a hint
  ``p += 0.10(1-p)``; slip ``p -= 0.30 p``.
* forgetting: ``half_life_days`` starts 1.0, x2 after an unprompted success, x0.5 after a slip
  (clamped to [HALF_LIFE_MIN, HALF_LIFE_MAX] so a long run cannot overflow or collapse to 0).
  ``recall = 2^(-days_since / half_life)``; ``effective = p_known x recall``.

Hindsight is not a database: every number the engine decides on lives here.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

P_START = 0.15
GAIN_UNPROMPTED = 0.35
GAIN_AFTER_HINT = 0.10
SLIP_LOSS = 0.30
HALF_LIFE_START = 1.0
HALF_LIFE_MIN = 0.25
HALF_LIFE_MAX = 512.0
#: dates kept per counter (enough for "seen N times" and "this month")
MAX_DATES = 200
#: the payee slot for a number that is not a family contact (contracts.NEW_PAYEE_SLOT)
NEW_PAYEE = "new"

#: STOP rule groups (docs/CONTRACTS.md 9): which STOP counter a rule feeds
STOP_GROUP_OF_RULE: dict[str, str] = {"R3": "authority", "R4": "authority", "R5": "secret", "R6": "install"}
#: strongest first: the group (and the STOP line) a multi-rule STOP is filed under
STOP_GROUP_ORDER: tuple[str, ...] = ("authority", "secret", "install")


def stop_group(rules: list[str] | tuple[str, ...]) -> str | None:
    """The strongest STOP group among the rules that fired (None if no R3-R6)."""
    groups = {STOP_GROUP_OF_RULE[r] for r in rules if r in STOP_GROUP_OF_RULE}
    for g in STOP_GROUP_ORDER:
        if g in groups:
            return g
    return None


def slip_key(kc: str, element: str) -> str:
    return f"{kc}|{element}"


@dataclass
class KcState:
    p_known: float = P_START
    half_life_days: float = HALF_LIFE_START
    last_seen: datetime | None = None
    successes: int = 0
    unprompted: int = 0
    slips: int = 0


@dataclass
class CountStat:
    """A counter with the simulated dates it happened on (oldest first)."""

    dates: list[date] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.dates)

    @property
    def last_seen(self) -> date | None:
        return self.dates[-1] if self.dates else None

    def add(self, d: date) -> None:
        self.dates.append(d)
        if len(self.dates) > MAX_DATES:
            del self.dates[: len(self.dates) - MAX_DATES]

    def count_since(self, since: date) -> int:
        return sum(1 for d in self.dates if d >= since)


@dataclass
class PracticeStat:
    #: practice runs in a row with no slip on the risky steps and no correct/rescue
    streak: int = 0
    runs: int = 0
    #: a real (non-practice) session of this task was completed
    real_done: int = 0


@dataclass
class PayeeStat:
    """Payments she completed to ONE family contact: the dates (oldest first) and the largest."""

    dates: list[date] = field(default_factory=list)
    max_amount: int = 0

    @property
    def count(self) -> int:
        return len(self.dates)

    @property
    def last_seen(self) -> date | None:
        return self.dates[-1] if self.dates else None


@dataclass
class LearnedWord:
    """Her own words for a task + person, learned when she picked that person's picture tile
    after Sahay did not understand her. ``dates``: each day she confirmed it (oldest first)."""

    intent: str
    contact_id: str
    dates: list[date] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.dates)

    @property
    def last_seen(self) -> date | None:
        return self.dates[-1] if self.dates else None


@dataclass
class Scoreboard:
    elder_id: str
    kcs: dict[str, KcState] = field(default_factory=dict)
    #: slip_key(kc, element) -> dates. element may be "wrong_person" (row 8)
    slips: dict[str, CountStat] = field(default_factory=dict)
    #: STOP group (authority | secret | install) -> dates
    stops: dict[str, CountStat] = field(default_factory=dict)
    #: the largest payment she actually completed (rupees)
    max_paid: int = 0
    #: family contact id -> her completed payments to that person (rule R7 "unusual for this
    #: person"). New payees are never pooled here: only real family contact ids.
    paid_to: dict[str, PayeeStat] = field(default_factory=dict)
    #: her phrase (normalised, no digits) -> what it meant when she chose a picture tile
    words: dict[str, LearnedWord] = field(default_factory=dict)
    #: finished sessions per task_id (an elder with 0 is a "newcomer" to that task)
    task_sessions: dict[str, int] = field(default_factory=dict)
    practice: dict[str, PracticeStat] = field(default_factory=dict)
    #: session ids already applied (keeps replays idempotent)
    applied_sessions: list[str] = field(default_factory=list)

    # -- reads ---------------------------------------------------------------

    def kc(self, kc: str) -> KcState:
        """The kc's state; a fresh learner (p 0.15) if never seen. Does not insert."""
        return self.kcs.get(kc) or KcState()

    def slip_stat(self, kc: str, element: str) -> CountStat:
        return self.slips.get(slip_key(kc, element)) or CountStat()

    def slip_count(self, kc: str, element: str) -> int:
        return self.slip_stat(kc, element).count

    def stop_stat(self, group: str) -> CountStat:
        return self.stops.get(group) or CountStat()

    def payee_stat(self, contact_id: str | None) -> PayeeStat:
        """Her payment history with this family contact (empty for None / unknown / "new")."""
        return (self.paid_to.get(contact_id) if contact_id else None) or PayeeStat()

    def is_newcomer(self, task_id: str) -> bool:
        return self.task_sessions.get(task_id, 0) == 0

    def practice_stat(self, task_id: str) -> PracticeStat:
        return self.practice.get(task_id) or PracticeStat()

    def copy(self) -> Scoreboard:
        return copy.deepcopy(self)

    # -- (de)serialisation (pure; file I/O is in memory/scoreboard_store.py) --

    def to_dict(self) -> dict[str, Any]:
        return {
            "elder_id": self.elder_id,
            "kcs": {
                k: {
                    "p_known": round(v.p_known, 6),
                    "half_life_days": round(v.half_life_days, 6),
                    "last_seen": v.last_seen.isoformat() if v.last_seen else None,
                    "successes": v.successes,
                    "unprompted": v.unprompted,
                    "slips": v.slips,
                }
                for k, v in sorted(self.kcs.items())
            },
            "slips": {k: [d.isoformat() for d in v.dates] for k, v in sorted(self.slips.items())},
            "stops": {k: [d.isoformat() for d in v.dates] for k, v in sorted(self.stops.items())},
            "max_paid": self.max_paid,
            "paid_to": {
                k: {"max_amount": v.max_amount, "dates": [d.isoformat() for d in v.dates]}
                for k, v in sorted(self.paid_to.items())
            },
            "words": {
                k: {"intent": v.intent, "contact_id": v.contact_id, "dates": [d.isoformat() for d in v.dates]}
                for k, v in sorted(self.words.items())
            },
            "task_sessions": dict(sorted(self.task_sessions.items())),
            "practice": {
                k: {"streak": v.streak, "runs": v.runs, "real_done": v.real_done}
                for k, v in sorted(self.practice.items())
            },
            "applied_sessions": list(self.applied_sessions),
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> Scoreboard:
        def _dates(values: list[str]) -> CountStat:
            return CountStat(dates=[date.fromisoformat(v) for v in values])

        return cls(
            elder_id=raw["elder_id"],
            kcs={
                k: KcState(
                    p_known=float(v["p_known"]),
                    half_life_days=float(v["half_life_days"]),
                    last_seen=datetime.fromisoformat(v["last_seen"]) if v.get("last_seen") else None,
                    successes=int(v.get("successes", 0)),
                    unprompted=int(v.get("unprompted", 0)),
                    slips=int(v.get("slips", 0)),
                )
                for k, v in (raw.get("kcs") or {}).items()
            },
            slips={k: _dates(v) for k, v in (raw.get("slips") or {}).items()},
            stops={k: _dates(v) for k, v in (raw.get("stops") or {}).items()},
            max_paid=int(raw.get("max_paid", 0)),
            paid_to={
                k: PayeeStat(dates=[date.fromisoformat(d) for d in v.get("dates") or []],
                             max_amount=int(v.get("max_amount", 0)))
                for k, v in (raw.get("paid_to") or {}).items()
            },
            words={
                k: LearnedWord(intent=str(v["intent"]), contact_id=str(v["contact_id"]),
                               dates=[date.fromisoformat(d) for d in v.get("dates") or []])
                for k, v in (raw.get("words") or {}).items()
            },
            task_sessions={k: int(v) for k, v in (raw.get("task_sessions") or {}).items()},
            practice={
                k: PracticeStat(streak=int(v.get("streak", 0)), runs=int(v.get("runs", 0)),
                                real_done=int(v.get("real_done", 0)))
                for k, v in (raw.get("practice") or {}).items()
            },
            applied_sessions=list(raw.get("applied_sessions") or []),
        )


# ---------------------------------------------------------------------------
# Learner math (pure)
# ---------------------------------------------------------------------------


def recall_factor(state: KcState, now: datetime) -> float:
    """2^(-days_since / half_life); 1.0 if never seen or seen 'in the future'."""
    if state.last_seen is None:
        return 1.0
    days = (now - state.last_seen).total_seconds() / 86400.0
    if days <= 0:
        return 1.0
    return 2.0 ** (-days / state.half_life_days)


def effective(state: KcState, now: datetime) -> float:
    return max(0.0, min(1.0, state.p_known * recall_factor(state, now)))


def _clamp_half_life(value: float) -> float:
    return max(HALF_LIFE_MIN, min(HALF_LIFE_MAX, value))


def _mutable_kc(sb: Scoreboard, kc: str) -> KcState:
    if kc not in sb.kcs:
        sb.kcs[kc] = KcState()
    return sb.kcs[kc]


def apply_success(sb: Scoreboard, kc: str, *, unprompted: bool, now: datetime) -> None:
    """Correct tap on the step's target. Unprompted = no hint had been shown/played."""
    st = _mutable_kc(sb, kc)
    gain = GAIN_UNPROMPTED if unprompted else GAIN_AFTER_HINT
    st.p_known = st.p_known + gain * (1.0 - st.p_known)
    if unprompted:
        st.half_life_days = _clamp_half_life(st.half_life_days * 2.0)
        st.unprompted += 1
    st.successes += 1
    st.last_seen = now


def apply_slip(sb: Scoreboard, kc: str, element: str, *, now: datetime) -> None:
    """She tapped a known slip (or a wrong person: element 'wrong_person') at this kc."""
    st = _mutable_kc(sb, kc)
    st.p_known = st.p_known - SLIP_LOSS * st.p_known
    st.half_life_days = _clamp_half_life(st.half_life_days * 0.5)
    st.slips += 1
    st.last_seen = now
    sb.slips.setdefault(slip_key(kc, element), CountStat()).add(now.date())


def apply_stop(sb: Scoreboard, rules: list[str] | tuple[str, ...], *, now: datetime) -> str | None:
    """Count a scam STOP under its strongest group. Returns the group (None if no R3-R6)."""
    group = stop_group(rules)
    if group:
        sb.stops.setdefault(group, CountStat()).add(now.date())
    return group


def apply_payment(sb: Scoreboard, amount: int, *, contact_id: str | None = None, on: date | None = None) -> None:
    """A payment she actually completed (bank.success reached in a real session).

    ``contact_id``: the family contact it went to; a new payee ("new") or None is not tracked
    per person, so two strangers can never add up to a "usual" amount."""
    sb.max_paid = max(sb.max_paid, int(amount))
    if contact_id and contact_id != NEW_PAYEE and on is not None:
        stat = sb.paid_to.setdefault(contact_id, PayeeStat())
        stat.dates.append(on)
        if len(stat.dates) > MAX_DATES:
            del stat.dates[: len(stat.dates) - MAX_DATES]
        stat.max_amount = max(stat.max_amount, int(amount))


def learn_word(sb: Scoreboard, phrase: str, intent: str, contact_id: str, *, on: date) -> LearnedWord:
    """Remember what her phrase meant. A different meaning for the same phrase REPLACES the old
    one (she corrected Sahay by choosing another tile), with a fresh history."""
    word = sb.words.get(phrase)
    if word is None or (word.intent, word.contact_id) != (intent, contact_id):
        word = LearnedWord(intent=intent, contact_id=contact_id)
        sb.words[phrase] = word
    word.dates.append(on)
    if len(word.dates) > MAX_DATES:
        del word.dates[: len(word.dates) - MAX_DATES]
    return word


def finish_session(sb: Scoreboard, task_id: str, session_id: str | None = None) -> None:
    sb.task_sessions[task_id] = sb.task_sessions.get(task_id, 0) + 1
    if session_id:
        sb.applied_sessions.append(session_id)


def record_practice(sb: Scoreboard, task_id: str, *, clean: bool) -> PracticeStat:
    """A finished practice run: clean = no slip on the risky steps and no correct/rescue."""
    st = sb.practice.setdefault(task_id, PracticeStat())
    st.runs += 1
    st.streak = st.streak + 1 if clean else 0
    return st


def record_real_task(sb: Scoreboard, task_id: str) -> None:
    sb.practice.setdefault(task_id, PracticeStat()).real_done += 1
