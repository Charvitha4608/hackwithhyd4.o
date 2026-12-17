"""Bank ids and the read-only guard for demo banks (docs/CONTRACTS.md 9, invariant 7).

* demo banks ``sahay-<elder>-day<N>`` are built by ``replay_simulator.py --build-banks`` and are
  READ-ONLY at runtime unless ``ALLOW_DEMO_BANK_WRITES=1`` (only the replay script sets it).
* ``sahay-<elder>-live`` is the scratch bank: live sessions, Teach Sahay facts, approval outcomes.
* ``sahay-family-<family_id>`` and ``sahay-community`` are seeded by script only.

The client's own ``suspend_retains()`` covers only its convenience methods, so this module's
``assert_writable`` is the guard every write path calls.
"""

from __future__ import annotations

import re

#: which demo banks exist (Day N = the state at the START of Day N: sessions of days 1..N-1)
DEMO_BANK_DAYS: dict[str, tuple[int, ...]] = {"amma": (1, 12, 21), "nanna": (12,)}
COMMUNITY_BANK = "sahay-community"
_DEMO_RE = re.compile(r"^sahay-[a-z][a-z0-9_]*-day[0-9]+$")


class ReadOnlyBankError(PermissionError):
    """A write was attempted on a demo bank (invariant 7)."""


def demo_bank_id(elder_id: str, day: int) -> str:
    return f"sahay-{elder_id}-day{day}"


def live_bank_id(elder_id: str) -> str:
    return f"sahay-{elder_id}-live"


def family_bank_id(family_id: str) -> str:
    return f"sahay-family-{family_id}"


def demo_day_for(elder_id: str, day: int) -> int | None:
    """The nearest built demo day <= day (None if no demo bank is built that early)."""
    built = [d for d in DEMO_BANK_DAYS.get(elder_id, ()) if d <= day]
    return max(built) if built else None


def demo_bank_for(elder_id: str, day: int) -> str | None:
    d = demo_day_for(elder_id, day)
    return demo_bank_id(elder_id, d) if d is not None else None


def is_demo_bank(bank_id: str) -> bool:
    return bool(_DEMO_RE.match(bank_id))


def all_demo_banks() -> list[str]:
    return [demo_bank_id(e, d) for e, days in DEMO_BANK_DAYS.items() for d in days]


def assert_writable(bank_id: str, *, allow_demo_bank_writes: bool) -> None:
    """Raise ReadOnlyBankError for a demo bank unless ALLOW_DEMO_BANK_WRITES=1."""
    if is_demo_bank(bank_id) and not allow_demo_bank_writes:
        raise ReadOnlyBankError(
            f"{bank_id} is a frozen demo bank (read-only at runtime; set ALLOW_DEMO_BANK_WRITES=1 "
            "only in replay_simulator.py --build-banks)"
        )
