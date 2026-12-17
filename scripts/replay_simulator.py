"""Replay simulated sessions to build Sahay's demo memory (BUILD_GUIDE step M2).

What it does, in plain English
  Two FICTIONAL personas (data/personas/amma.json, nanna.json) live through their simulated days.
  Every session drives the REAL step engine with a Python copy of the browser phone, fake speech,
  fake intent and a fake Telegram (nothing real is ever called in --dry-run), with a fixed seed.

  --dry-run (the default; no Hindsight key needed, never calls Hindsight)
      writes data/state/sahay-<elder>-day<N>.json   (the cached scoreboard of each demo bank;
                                                     Day N = the state at the START of Day N)
             data/notebook/<elder>/day_<n>.json     (Notebook pages from a scoreboard template)
             data/metrics/chart.json                (memory ON vs OFF, labelled simulated)
      Running it again gives byte-identical files.

  --build-banks (needs HINDSIGHT_API_KEY; run scripts/setup_banks.py first)
      also retains every session into the demo banks (backdated, document_id session-<id>, so a
      re-run replaces instead of duplicating), waits for consolidation, refreshes the 4 Notebook
      mental models and saves their content per Notebook day. Only this run may write demo banks.

Run from the repo root:
  uv run --project backend python scripts/replay_simulator.py --dry-run
  uv run --project backend python scripts/replay_simulator.py --build-banks --elder amma --days 20
Exit codes: 0 OK, 1 some Hindsight writes failed, 2 setup problem (e.g. no key for --build-banks).
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from collections.abc import Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.data import METRICS_DIR, NOTEBOOK_DIR, STATE_DIR  # noqa: E402
from app.sim.replay import (  # noqa: E402
    DEFAULT_SEED,
    REPLAY_ELDERS,
    ReplayError,
    build_banks,
    replay_all,
    replay_settings,
    write_outputs,
)


def _load_env() -> None:
    env_file = REPO_ROOT / ".env"
    if not env_file.exists():
        return
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(env_file, override=False)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Replay simulated personas through the real engine.")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="fakes only, write the data files (default)")
    mode.add_argument("--build-banks", action="store_true", help="also retain to Hindsight demo banks")
    p.add_argument("--elder", choices=[*REPLAY_ELDERS, "all"], default="all", help="which persona (default all)")
    p.add_argument("--days", type=int, default=None,
                   help="--build-banks only: retain sessions up to this simulated day (default: whole routine)")
    p.add_argument("--seed", type=int, default=DEFAULT_SEED, help=f"random seed (default {DEFAULT_SEED})")
    p.add_argument("--data-dir", type=Path, default=None,
                   help="write state/, notebook/ and metrics/ under this folder instead of data/ (tests)")
    return p


def _dirs(data_dir: Path | None) -> tuple[Path, Path, Path]:
    if data_dir is None:
        return STATE_DIR, NOTEBOOK_DIR, METRICS_DIR
    return data_dir / "state", data_dir / "notebook", data_dir / "metrics"


async def amain(argv: Sequence[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    _load_env()
    get_settings.cache_clear()
    settings = replay_settings(get_settings())
    clock = settings.clock
    elders = list(REPLAY_ELDERS) if args.elder == "all" else [args.elder]
    state_dir, notebook_dir, metrics_dir = _dirs(args.data_dir)

    if args.build_banks and not (os.environ.get("HINDSIGHT_API_KEY") or "").strip():
        print("SETUP: --build-banks needs HINDSIGHT_API_KEY in .env (or use --dry-run). Nothing was written.")
        return 2

    # The scoreboards and chart always come from the WHOLE replay of every persona: they are
    # deterministic and the app reads them even when Hindsight is offline.
    bundle = await replay_all(REPLAY_ELDERS, seed=args.seed, settings=settings)
    paths = write_outputs(bundle, clock, state_dir=state_dir, notebook_dir=notebook_dir, metrics_dir=metrics_dir,
                          notebooks=not args.build_banks)
    for elder_id, run in bundle.on.items():
        tasks = sum(1 for s in run.sessions if s.kind != "scam_sms")
        stops = sum(1 for s in run.sessions if s.kind == "scam_sms")
        print(f"{elder_id}: {tasks} task sessions, {stops} scam SMS checks, {len(run.telegram.sent)} fake family "
              f"alerts (FakeTelegram, nothing sent)")
    for path in paths:
        print(f"wrote {path.relative_to(REPO_ROOT) if path.is_relative_to(REPO_ROOT) else path}")

    if not args.build_banks:
        print("RESULT: DRY RUN OK (no Hindsight calls)")
        return 0

    print(f"Hindsight: {settings.hindsight_base_url} (key hidden)")
    try:
        failures = await build_banks(bundle, elders, settings=settings, clock=clock, max_day=args.days,
                                     notebook_dir=notebook_dir)
    except ReplayError as exc:
        print(f"SETUP: {exc}")
        return 2
    finally:
        await asyncio.sleep(0.25)  # let aiohttp close its SSL connections cleanly (Windows)
    print("RESULT: PASS" if failures == 0 else f"RESULT: FAIL ({failures} writes failed)")
    return 0 if failures == 0 else 1


def main(argv: Sequence[str] | None = None) -> int:
    return asyncio.run(amain(argv))


if __name__ == "__main__":
    sys.exit(main())
