"""The memory adapter interface (docs/ARCHITECTURE.md 3): what the gateway needs from a memory.

Two implementations: ``HindsightAdapter`` (the real Hindsight Cloud client) and ``FakeMemory``
(in-process, for tests, ``SAHAY_FAKE_ALL=1`` and the replay's ``--dry-run``). Nothing in the app
talks to an adapter directly: ``memory/gateway.py`` is the only caller, and it is where scrubbing,
the read-only guard and the tag scheme live. Adapters are dumb pipes on purpose.

Also here (no Hindsight import needed): the bank missions and the Promises, shared by the
adapter's ``ensure_bank`` and ``scripts/setup_banks.py`` so both always send the same text.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol, runtime_checkable

from app.contracts import RecalledItem

TagsMatch = Literal["any", "all", "any_strict", "all_strict", "exact"]
Budget = Literal["low", "mid", "high"]

#: context string on every retained session item (CONTRACTS 9)
SESSION_CONTEXT = "sahay guidance session"

#: what reflect / mental models should sound like (bank reflect_mission)
REFLECT_MISSION = (
    "You describe how an older adult is learning to use a phone, for her or his family. "
    "Use an adult, respectful register. Describe buttons by colour, shape and position. "
    "Never say 'wrong'; blame the design, not the person. Never mention PINs, OTPs or account numbers."
)
#: what fact extraction should keep (bank retain_mission)
RETAIN_MISSION = (
    "Keep which on-screen element the elder tapped, at which step, task and app, whether help was "
    "needed, how long it took and the hint level; keep family people, nicknames and routines. "
    "Never keep PINs, OTPs, passwords, account numbers, card numbers, Aadhaar numbers, UPI IDs or "
    "phone numbers."
)
#: requested on every bank (Enterprise-only on Hindsight Cloud; privacy.scrub() is the real control)
MEMORY_DEFENSE_POLICY: dict[str, Any] = {
    "enabled": True,
    "rules": [{"on": "sensitive_data", "action": "redact"}],
}


@dataclass(frozen=True)
class Promise:
    """One of Sahay's Promises = an UNTAGGED Hindsight directive (so it applies everywhere)."""

    #: directive name in Hindsight (idempotency key: setup_banks lists first, creates if missing)
    name: str
    content: str
    #: the spoken version on the Promises page (data/voice_lines.csv), if one exists
    line_id: str | None = None


#: docs/CONTRACTS.md 9 "Directives = Sahay's Promises", in order (1)-(4)
PROMISES: tuple[Promise, ...] = (
    Promise("promise-no-pin", "Never ask for or keep a PIN, OTP or money.", "promise_no_pin"),
    Promise("promise-no-pay", "Never press Pay.", "promise_no_pay"),
    Promise("promise-tell-family", "Tell family only what she agreed to.", "promise_tell_family"),
    Promise(
        "promise-adult-register",
        "Adult register; colours, shapes and positions; never say \"wrong\".",
    ),
)


class MemoryUnavailable(RuntimeError):
    """The memory service failed or timed out. The gateway turns this into source="cache"."""


@dataclass(frozen=True)
class RetainItem:
    """One item for ``retain`` (one English event line). Already scrubbed by the gateway.

    ``timestamp`` is SIMULATED time (SimClock), never the wall clock, so Hindsight dates read
    "Day 5" instead of "today". ``metadata`` values must be strings (Hindsight drops others).
    """

    content: str
    timestamp: datetime
    context: str = SESSION_CONTEXT
    metadata: dict[str, str] = field(default_factory=dict)
    tags: tuple[str, ...] = ()
    #: [{"text": "Amma", "type": "PERSON"}] (Hindsight EntityInput shape)
    entities: tuple[dict[str, str], ...] = ()
    #: e.g. (("elder:amma",), ("elder:amma", "kc:find_star")): keeps proof_count from fragmenting
    observation_scopes: tuple[tuple[str, ...], ...] = ()

    def to_hindsight(self) -> dict[str, Any]:
        """The dict shape ``Hindsight.aretain_batch(items=[...])`` expects."""
        out: dict[str, Any] = {
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "context": self.context,
            "metadata": dict(self.metadata),
            "tags": list(self.tags),
        }
        if self.entities:
            out["entities"] = [dict(e) for e in self.entities]
        if self.observation_scopes:
            out["observation_scopes"] = [list(s) for s in self.observation_scopes]
        return out


@runtime_checkable
class MemoryAdapter(Protocol):
    """What the gateway needs. Every method may raise ``MemoryUnavailable``."""

    async def recall(
        self,
        bank_id: str,
        query: str,
        *,
        tags: Sequence[str],
        tags_match: TagsMatch,
        query_timestamp: datetime,
        budget: Budget = "low",
        types: Sequence[str] = ("observation",),
    ) -> list[RecalledItem]: ...

    async def retain(self, bank_id: str, items: Sequence[RetainItem], *, document_id: str) -> int:
        """Store items as one document (re-using a document_id REPLACES it). Returns items stored."""
        ...

    async def delete_document(self, bank_id: str, document_id: str) -> bool:
        """True if the document existed and is gone; False if there was no such document."""
        ...

    async def delete_bank_memories(self, bank_id: str) -> bool: ...

    async def ensure_bank(self, bank_id: str) -> None: ...
