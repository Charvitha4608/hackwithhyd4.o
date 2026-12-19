"""Engine records -> skill scoreboard (docs/ARCHITECTURE.md 1 ``scoring.py``). PURE.

Why a separate module: the runtime applies records to the LIVE scoreboard after every event,
and the replay simulator applies the very same records to its day-by-day scoreboards. One code
path means the demo banks' cached numbers and the live numbers can never disagree.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime

from app.contracts import SessionOutcome
from app.engine.learner import (
    PracticeStat,
    Scoreboard,
    apply_payment,
    apply_slip,
    apply_stop,
    apply_success,
    finish_session,
    record_practice,
    record_real_task,
)
from app.engine.steps import SessionState, is_clean_practice
from app.engine.types import EngineRecord


def apply_records(sb: Scoreboard, records: Iterable[EngineRecord], *, now: datetime) -> None:
    """success / slip / stop / payment change the scoreboard; rescue, hint, offer and approval
    are evidence for the event lines only (the learner math has no term for them)."""
    for rec in records:
        if rec.kind == "success" and rec.kc:
            apply_success(sb, rec.kc, unprompted=rec.unprompted, now=now)
        elif rec.kind == "slip" and rec.kc and rec.element:
            apply_slip(sb, rec.kc, rec.element, now=now)
        elif rec.kind == "stop":
            apply_stop(sb, rec.rules, now=now)
        elif rec.kind == "payment" and rec.amount:
            apply_payment(sb, rec.amount, contact_id=rec.contact_id, on=now.date())


def close_session(
    sb: Scoreboard, state: SessionState, outcome: SessionOutcome, *, now: datetime
) -> PracticeStat | None:
    """Count the finished session (newcomer status), the practice streak and real money tasks.

    Idempotent per session id (a replay re-run or a double /session/end counts once). Returns the
    task's PracticeStat for a practice session (the runtime offers ``practice_ready`` when its
    streak reaches PRACTICE_READY_STREAK), else None."""
    del now  # counters here are per session, not dated
    if state.session_id in sb.applied_sessions:
        return sb.practice_stat(state.task.task_id) if state.practice else None
    task_id = state.task.task_id
    finish_session(sb, task_id, state.session_id)
    if state.practice:
        clean = outcome == "completed" and state.done and is_clean_practice(state)
        return record_practice(sb, task_id, clean=clean)
    if task_id == "send_money" and state.done and outcome == "completed":
        record_real_task(sb, task_id)
    return None
