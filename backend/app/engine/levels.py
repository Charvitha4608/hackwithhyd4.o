"""Help levels L0-L3 (docs/CONTRACTS.md 10.4). PURE.

* ``effective < 0.4`` -> L0 full guidance · ``< 0.7`` -> L1 short hint · ``< 0.9`` -> L2 "you know
  this one", hint only after a pause · else L3 silent, cheer at the end.
* A gap may drop at most ONE level: level = max(level(effective), level(p_known) - 1).
* Risky (money) steps are capped at L1 (never silent).
* Wait before the hint: L0 0 ms · L1 3000 · L2 7000 · L3 None (silent).
"""

from __future__ import annotations

from datetime import datetime

from app.contracts import Step
from app.engine.learner import KcState, effective

L0, L1, L2, L3 = 0, 1, 2, 3
THRESHOLDS: tuple[float, float, float] = (0.4, 0.7, 0.9)
WAIT_MS: dict[int, int | None] = {L0: 0, L1: 3000, L2: 7000, L3: None}
#: practice mode: 3 clean runs in a row -> "You're ready!"
PRACTICE_READY_STREAK = 3


def level_for(value: float) -> int:
    if value < THRESHOLDS[0]:
        return L0
    if value < THRESHOLDS[1]:
        return L1
    if value < THRESHOLDS[2]:
        return L2
    return L3


def step_level(state: KcState, now: datetime, *, risky: bool) -> tuple[int, float]:
    """(hint level, effective mastery) for a step whose kc is in ``state``."""
    eff = effective(state, now)
    level = max(level_for(eff), level_for(state.p_known) - 1)
    if risky:
        level = min(level, L1)
    return level, eff


def wait_for(level: int) -> int | None:
    return WAIT_MS[max(L0, min(L3, level))]


def line_for(step: Step, level: int) -> str | None:
    """The step's spoken line at this level (None = silent L3). Risky steps never go silent."""
    if step.risky:
        level = min(level, L1)
    if level <= L0:
        return step.lines.L0
    if level == L1:
        return step.lines.L1
    if level == L2:
        return step.lines.L2
    return None
