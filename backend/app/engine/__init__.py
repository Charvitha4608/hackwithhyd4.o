"""Pure step engine: steps, learner model, lost detection, help levels. No I/O, no clock reads.

Public entry points (docs/ARCHITECTURE.md 1) are re-exported lazily so that importing a
foundation module (``app.engine.learner``) never drags in the whole engine.
"""

from __future__ import annotations

from typing import Any

_EXPORTS = {
    "EngineConfig": "app.engine.steps",
    "SessionState": "app.engine.steps",
    "start_session": "app.engine.steps",
    "handle_event": "app.engine.steps",
    "resolve_check": "app.engine.steps",
    "progress": "app.engine.steps",
    "finish": "app.engine.steps",
    "apply_records": "app.engine.scoring",
    "close_session": "app.engine.scoring",
}

__all__ = sorted(_EXPORTS)


def __getattr__(name: str) -> Any:
    if name in _EXPORTS:
        import importlib

        return getattr(importlib.import_module(_EXPORTS[name]), name)
    raise AttributeError(name)
