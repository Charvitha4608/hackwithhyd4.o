"""The process-wide runtime: services + in-process state behind every route (ARCHITECTURE 5).

``get_runtime()`` builds it lazily (fakes under ``SAHAY_FAKE_ALL=1``); ``reset_runtime()`` gives
tests a fresh one. ``peek_demo()`` lets /health read the demo day without building services.
The pieces live in mixins so each file stays readable:

* ``core``        - services, registries, demo state, reset, background tasks, lifecycle
* ``safety_flow`` - the shared safety pipeline, alerts and family approvals
* ``sessions``    - session start / event / end around the pure engine
* ``views``       - dashboard, memory summary, Notebook, chart, consent, Teach Sahay, demo SMS
* ``voice_flow``  - voice intent, voice lines, clip slots
"""

from __future__ import annotations

from pathlib import Path

from app.runtime.core import WallClock
from app.runtime.records import Conflict, DemoSelection, Invalid, NotFound, RuntimeProblem
from app.runtime.voice_flow import VoiceMixin


class Runtime(VoiceMixin):
    """One per process. See the module docstring for where each route's logic lives."""


_RUNTIME: Runtime | None = None


def get_runtime() -> Runtime:
    global _RUNTIME
    if _RUNTIME is None:
        _RUNTIME = Runtime.from_settings()  # type: ignore[assignment]
    return _RUNTIME


def reset_runtime(
    *,
    state_dir: Path | None = None,
    notebook_dir: Path | None = None,
    metrics_dir: Path | None = None,
    wall_clock: WallClock | None = None,
) -> Runtime:
    """Tests: replace the process runtime with a fresh one (current settings, optional dirs)."""
    global _RUNTIME
    _RUNTIME = Runtime.from_settings(  # type: ignore[assignment]
        state_dir=state_dir, notebook_dir=notebook_dir, metrics_dir=metrics_dir, wall_clock=wall_clock
    )
    return _RUNTIME  # type: ignore[return-value]


def drop_runtime(rt: Runtime | None = None) -> None:
    """Forget the process runtime (after shutdown) so the next request builds a fresh one."""
    global _RUNTIME
    if rt is None or _RUNTIME is rt:
        _RUNTIME = None


def peek_demo() -> DemoSelection:
    """The current demo selection without building any service (used by /health)."""
    return _RUNTIME.demo if _RUNTIME is not None else DemoSelection()


__all__ = [
    "Conflict",
    "Invalid",
    "NotFound",
    "Runtime",
    "RuntimeProblem",
    "drop_runtime",
    "get_runtime",
    "peek_demo",
    "reset_runtime",
]
