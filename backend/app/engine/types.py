"""Value types shared by the engine, the runtime (routes) and the replay simulator. PURE.

The engine never does I/O. Where a step needs something from outside (chips from memory, a
safety decision that may create an approval and send Telegram), the runtime prepares or performs
it and hands the engine plain values:

* ``ChipBook``   - built once at session start (memory/chips.py) from the FROZEN scoreboard and
                   the task-start recalls. The engine only attaches chips from it.
* ``PaymentCheck`` -> runtime -> ``GateResult``: when ``review_pay`` becomes current, the engine
                   returns ``EngineResult.pending_check``; the runtime runs the safety rules (and
                   creates the approval / alert), then calls ``engine.steps.resolve_check``.
* ``EngineRecord`` - what happened (success, slip, ...): the runtime applies records to the live
                   scoreboard (``engine.scoring``), the replay applies them to its scoreboards.
* ``EventLine``  - the English event lines retained to Hindsight at session end.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

from app.contracts import Chip, Guidance, SafetyDecision

RecordKind = Literal["success", "slip", "rescue", "hint", "offer", "stop", "approval", "payment"]


@dataclass(frozen=True)
class ChipBook:
    #: (kc, slip element) -> her own chip ("seen 5 times, last Sunday"); only counts >= 1
    own: Mapping[tuple[str, str], Chip] = field(default_factory=dict)
    #: kc -> community chip; filled ONLY for a newcomer to the task with FEATURE_COMMUNITY on
    community: Mapping[str, Chip] = field(default_factory=dict)

    @staticmethod
    def empty() -> ChipBook:
        return ChipBook()


@dataclass(frozen=True)
class PaymentCheck:
    """What the engine asks at review_pay (amount = max(review screen amount, session amount))."""

    payee_contact_id: str
    payee_masked: str | None
    amount: int | None


@dataclass(frozen=True)
class GateResult:
    """The runtime's answer to a PaymentCheck (rules already run, approval/alert already handled)."""

    check_id: str
    decision: SafetyDecision
    rules_fired: tuple[str, ...] = ()
    #: rule + own safety chips (safety/templates.py)
    chips: tuple[Chip, ...] = ()
    #: base STOP line (stop_police | stop_secret | stop_install) when decision == "stop"
    stop_line: str | None = None
    #: set when decision == "needs_approval"
    approval_id: str | None = None
    #: approval already decided for (session, payee, amount)? "declined" / "expired" is final
    approval_status: Literal["pending", "approved", "declined", "expired"] | None = None


@dataclass(frozen=True)
class EngineRecord:
    kind: RecordKind
    step_id: str | None = None
    kc: str | None = None
    #: slip element (a known_slips element id, or "wrong_person")
    element: str | None = None
    #: success with no hint shown and no correct/rescue/offer on this step
    unprompted: bool = False
    hint_level: int = 0
    #: STOP rules
    rules: tuple[str, ...] = ()
    #: payment completed (bank.success in a real session)
    amount: int | None = None
    #: payment: the family contact paid ("new" for a new payee), for the per-person history (R7)
    contact_id: str | None = None
    t_ms: int = 0


@dataclass(frozen=True)
class EventLine:
    """One English event line for Hindsight (scrubbed again by the memory gateway)."""

    text: str
    #: event:slip|success|rescue|hint|stop|practice plus kc:<kc> when there is one
    tags: tuple[str, ...]
    kc: str | None = None
    step_id: str | None = None
    t_ms: int = 0


@dataclass
class EngineResult:
    items: list[Guidance] = field(default_factory=list)
    records: list[EngineRecord] = field(default_factory=list)
    #: set when review_pay just became current: run the safety rules, then resolve_check()
    pending_check: PaymentCheck | None = None
