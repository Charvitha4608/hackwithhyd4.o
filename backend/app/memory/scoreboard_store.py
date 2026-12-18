"""Load / save the cached skill scoreboard of a demo bank: ``data/state/<bank_id>.json``.

The demo banks ship with these files (built by scripts/replay_simulator.py), so the app works
with Hindsight offline (``memory_trace.source = "cache"``). The app only READS them at runtime.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.data import STATE_DIR
from app.engine.learner import Scoreboard


def state_path(bank_id: str, state_dir: Path = STATE_DIR) -> Path:
    return state_dir / f"{bank_id}.json"


def load_scoreboard(bank_id: str, elder_id: str, state_dir: Path = STATE_DIR) -> Scoreboard:
    """The cached scoreboard of a demo bank, or a fresh one if the file does not exist yet."""
    path = state_path(bank_id, state_dir)
    if not path.is_file():
        return Scoreboard(elder_id=elder_id)
    return Scoreboard.from_dict(json.loads(path.read_text(encoding="utf-8")))


def save_scoreboard(bank_id: str, scoreboard: Scoreboard, state_dir: Path = STATE_DIR) -> Path:
    """Scripts only (replay). Deterministic JSON so re-runs produce identical files."""
    path = state_path(bank_id, state_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(scoreboard.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return path
