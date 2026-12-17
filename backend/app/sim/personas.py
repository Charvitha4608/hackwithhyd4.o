"""Simulated personas for the replay (``data/personas/<elder>.json``). Pure data + small math.

A persona is a FICTIONAL elder model, built by construction to tell the demo's story (Amma slips
onto Recents in her first week and then stops; Nanna is quick with calls but fumbles amounts).
Nothing here is measured: the numbers are design choices, and every file says so in ``_note``.

What a persona decides (the engine decides everything else, invariant 1):
* **slips**: per (kc, slip element) a probability ``base * practice_factor ** n`` where ``n`` is
  how many times she has already completed that kc, multiplied by ``warned_factor`` when Sahay
  warned her before the step.
* **speed**: seconds to make the tap at a step, ``max(min, start * factor ** n)``. Whether a hint
  was showing when she tapped (``hint_shown``) follows from this speed and the guidance queue.
* **routine**: which tasks on which simulated days, the sentence she says, amounts, scam SMS
  days and days away from the phone.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import DATA_DIR

PERSONAS_DIR: Path = DATA_DIR / "personas"
SIMULATED_LABEL = "simulated persona"
#: element key of the amount-mismatch slip (engine.events.WRONG_AMOUNT_ELEMENT)
WRONG_AMOUNT = "wrong_amount"


@dataclass(frozen=True)
class Speed:
    """Seconds per tap at a step: ``max(min_s, start_s * factor ** n)`` after n completions."""

    start_s: float = 5.0
    factor: float = 0.8
    min_s: float = 1.5

    def seconds(self, n: int) -> float:
        return max(self.min_s, self.start_s * self.factor ** max(0, n))


@dataclass(frozen=True)
class SlipModel:
    """P(slip) = base * practice_factor ** n, times warned_factor if Sahay warned first; 0 once
    the habit has formed (``habit_after`` completions, if set)."""

    base: float
    practice_factor: float = 0.8
    warned_factor: float = 0.5
    habit_after: int | None = None

    def probability(self, n: int, *, warned: bool) -> float:
        if self.habit_after is not None and n >= self.habit_after:
            return 0.0
        p = self.base * self.practice_factor ** max(0, n)
        if warned:
            p *= self.warned_factor
        return max(0.0, min(1.0, p))


@dataclass(frozen=True)
class Skill:
    speed: Speed = field(default_factory=Speed)
    #: slip element -> model ("phone.tab.recents", "phone.contact.btn.voice", "wrong_amount", ...)
    slips: dict[str, SlipModel] = field(default_factory=dict)


@dataclass(frozen=True)
class CallRoutine:
    contact: str
    say: str
    #: session hours on a weekday and on a Sunday (one video call per listed hour)
    weekday_hours: tuple[int, ...]
    sunday_hours: tuple[int, ...]


@dataclass(frozen=True)
class Payment:
    day: int
    hour: int
    contact: str
    amount: int
    say: str
    #: how she gets the amount wrong when she slips: "extra_zero" or "drop_digit"
    mistake: str = "extra_zero"


@dataclass(frozen=True)
class ScamSms:
    day: int
    hour: int
    thread_id: str


@dataclass(frozen=True)
class Persona:
    elder_id: str
    label: str
    note: str
    #: last simulated day with sessions (Day N bank = days 1..N-1)
    last_day: int
    skills: dict[str, Skill]
    default_skill: Skill
    #: seconds per amount key press
    digit_s: float
    #: seconds a voiced item takes to play before the next item in the same response starts
    item_s: float
    video_call: CallRoutine | None
    payments: tuple[Payment, ...]
    scam_sms: tuple[ScamSms, ...]
    away_days: frozenset[int]

    def skill(self, kc: str) -> Skill:
        return self.skills.get(kc, self.default_skill)

    def tap_seconds(self, kc: str, n: int) -> float:
        return self.skill(kc).speed.seconds(n)

    def slip_probability(self, kc: str, element: str, n: int, *, warned: bool) -> float:
        model = self.skill(kc).slips.get(element)
        return model.probability(n, warned=warned) if model else 0.0

    def is_away(self, day: int) -> bool:
        return day in self.away_days

    def gap_return_days(self) -> list[int]:
        """The first day back after each run of away days (retention_after_gap)."""
        return sorted(d + 1 for d in self.away_days if d + 1 not in self.away_days and d + 1 <= self.last_day)


def _speed(raw: dict[str, Any] | None, default: Speed) -> Speed:
    if not raw:
        return default
    return Speed(start_s=float(raw.get("start_s", default.start_s)), factor=float(raw.get("factor", default.factor)),
                 min_s=float(raw.get("min_s", default.min_s)))


def _skill(raw: dict[str, Any] | None, default: Skill) -> Skill:
    raw = raw or {}
    slips = {
        element: SlipModel(base=float(m["base"]), practice_factor=float(m.get("practice_factor", 0.8)),
                           warned_factor=float(m.get("warned_factor", 0.5)),
                           habit_after=int(m["habit_after"]) if m.get("habit_after") is not None else None)
        for element, m in (raw.get("slips") or {}).items()
    }
    return Skill(speed=_speed(raw.get("speed"), default.speed), slips=slips)


def parse_persona(raw: dict[str, Any]) -> Persona:
    """Validate and build a Persona from its JSON (raises ValueError on a malformed file)."""
    if raw.get("label") != SIMULATED_LABEL:
        raise ValueError(f"a persona must be labelled {SIMULATED_LABEL!r}")
    if not raw.get("_note"):
        raise ValueError("a persona needs a _note saying its numbers are by construction")
    default = _skill(raw.get("default_skill"), Skill())
    skills = {kc: _skill(s, default) for kc, s in (raw.get("skills") or {}).items()}
    for kc, sk in skills.items():
        for element, m in sk.slips.items():
            if not 0.0 <= m.base <= 1.0 or not 0.0 <= m.warned_factor <= 1.0:
                raise ValueError(f"{kc}/{element}: probabilities must be within 0..1")
    routine = raw.get("routine") or {}
    vc = routine.get("video_call")
    video_call = (
        CallRoutine(contact=vc["contact"], say=vc["say"], weekday_hours=tuple(vc["weekday_hours"]),
                    sunday_hours=tuple(vc["sunday_hours"]))
        if vc else None
    )
    payments = tuple(
        Payment(day=int(p["day"]), hour=int(p["hour"]), contact=p["contact"], amount=int(p["amount"]), say=p["say"],
                mistake=p.get("mistake", "extra_zero"))
        for p in routine.get("send_money") or []
    )
    scams = tuple(ScamSms(day=int(s["day"]), hour=int(s["hour"]), thread_id=s["thread_id"])
                  for s in routine.get("scam_sms") or [])
    last_day = int(raw["last_day"])
    for d in [p.day for p in payments] + [s.day for s in scams]:
        if not 1 <= d <= last_day:
            raise ValueError(f"routine day {d} is outside 1..{last_day}")
    return Persona(
        elder_id=raw["elder_id"],
        label=raw["label"],
        note=raw["_note"],
        last_day=last_day,
        skills=skills,
        default_skill=default,
        digit_s=float(raw.get("digit_s", 0.8)),
        item_s=float(raw.get("item_s", 2.5)),
        video_call=video_call,
        payments=payments,
        scam_sms=scams,
        away_days=frozenset(int(d) for d in routine.get("away_days") or []),
    )


def persona_path(elder_id: str, personas_dir: Path = PERSONAS_DIR) -> Path:
    return personas_dir / f"{elder_id}.json"


@lru_cache(maxsize=8)
def load_persona(elder_id: str, personas_dir: Path = PERSONAS_DIR) -> Persona:
    path = persona_path(elder_id, personas_dir)
    return parse_persona(json.loads(path.read_text(encoding="utf-8")))
