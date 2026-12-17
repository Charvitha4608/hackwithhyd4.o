"""In-process records the runtime keeps between requests, and its typed errors.

Why plain dataclasses in process memory: nothing important may live on the server disk (Render
wipes it), and Director -> Reset must be able to clear everything at once. None of these records
ever holds message text (invariant 3) or an unmasked account number (invariant 4): a safety check
keeps only rule ids, the opaque payee key and the masked payee.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from app.contracts import (
    ApprovalState,
    Chip,
    MemoryMode,
    SafetyDecision,
    SafetyKind,
    SessionEndResponse,
)
from app.data import Elder
from app.engine.steps import EngineConfig, SessionState

MemorySource = Literal["hindsight", "cache", "off"]


# ---------------------------------------------------------------------------
# Errors (main.py maps them to 4xx; never 5xx for a user path)
# ---------------------------------------------------------------------------


class RuntimeProblem(Exception):
    """Base for request problems the routes turn into ``{"detail": ...}``."""

    status_code = 400

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class NotFound(RuntimeProblem):
    status_code = 404


class Conflict(RuntimeProblem):
    status_code = 409


class Invalid(RuntimeProblem):
    status_code = 422


# ---------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------


@dataclass
class DemoSelection:
    """The judge toggles: which elder, simulated day and memory mode the demo is on."""

    elder_id: str = "amma"
    day: int = 1
    memory: MemoryMode = "on"


@dataclass
class LiveSession:
    """One guidance session: the engine state plus what the runtime needs around it."""

    state: SessionState
    config: EngineConfig
    elder: Elder
    #: SimClock now of the session's day (every record and retain uses it)
    now: datetime
    memory: MemoryMode
    day: int
    #: where this session's evidence comes from (memory_trace.source on every response)
    source: MemorySource
    #: at least one tap event arrived (an abandoned session without taps writes nothing)
    tapped: bool = False
    #: the cached /session/end answer (a second end returns it unchanged)
    end: SessionEndResponse | None = None


@dataclass
class CheckRecord:
    """A safety decision, by check_id. NEVER the message text (attacker-controlled)."""

    check_id: str
    elder_id: str
    kind: SafetyKind
    decision: SafetyDecision
    rules_fired: tuple[str, ...]
    stop_group: str | None
    session_id: str | None
    thread_id: str | None
    payee_contact_id: str | None
    #: opaque salted hash (safety.rules.payee_key), never the number
    payee_key: str | None
    #: masked only (xxxxxx3210), already validated by the request model
    payee_masked: str | None
    amount: int | None
    chips: tuple[Chip, ...]
    memory: MemoryMode
    day: int
    approval_id: str | None = None

    @property
    def is_stop(self) -> bool:
        return self.decision == "stop"


@dataclass
class ApprovalRecord:
    """A family Approve/Decline request for one needs_approval check."""

    approval_id: str
    check_id: str
    elder_id: str
    status: ApprovalState
    #: wall clock (the family answers in real time, not simulated time)
    expires_at: datetime
    decided_at: datetime | None
    session_id: str | None
    #: (elder, session or thread, payee key, amount): a decline/expiry is final for this key
    final_key: tuple[str, str, str | None, int | None]
    payee_key: str | None
    amount: int | None
    memory: MemoryMode
    day: int
    who: str | None = None
