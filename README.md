# Sahay: memory-powered digital onboarding and scam shield for people aged 60+

A grandparent says what she wants in Telugu. A simulated Android phone shows a glowing spotlight and an animated finger on the right button, and plays a pre-recorded Telugu line. **She taps; Sahay never taps for her.** Hindsight memory makes the help fade over the days, warns her before her usual slip, and every hint shows a "Why?" chip with the memory behind it. Fixed rules (never an LLM) stop scams and alert the family.

> **Status: foundation (16 Dec 2026).** Contracts, task maps, demo script and scaffolds only; features arrive Day 1–3 (see [BUILD_GUIDE.md](BUILD_GUIDE.md)). The full judge-facing README, including "How Hindsight memory is used", is written on Day 4.

## How to run (Windows 11, PowerShell)
Prerequisites: Python 3.12, Node 22+ and `uv` (`python -m pip install uv`).

```powershell
# 1. keys (optional: without them everything runs on fakes)
Copy-Item .env.example .env      # then paste your keys into .env; never commit it

# 2. backend  ->  http://localhost:8000/api/health
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000

# 3. frontend (second terminal)  ->  http://localhost:5173
cd frontend
npm install
npm run dev
```
Offline mode (no keys, no network calls): set `SAHAY_FAKE_ALL=1` in `.env`.

Tests: `cd backend; uv run pytest -q` · `cd frontend; npm run build`.

## Day-0 reality checks (spikes)
After filling `.env` (and putting the Telugu test recordings in `spikes/recordings/`, which git ignores):
```powershell
uv run --project backend python scripts/spike_groq.py
uv run --project backend python scripts/spike_sarvam.py
uv run --project backend python scripts/spike_hindsight.py
uv run --project backend python scripts/spike_telegram.py
```
The last line tells you the outcome:
- `RESULT: PASS`: the Gate 0 question was really tested and the answer is yes.
- `RESULT: FAIL (...)`: something is broken (exit code 1).
- `RESULT: INCOMPLETE (...)`: nothing is broken, but the main question could not be fully tested yet (for example: no recordings, no chat id, a rate limit, consolidation still running). The brackets say what to do next.
- `SKIPPED: ...`: its key is missing in `.env` (nothing was sent).

Paste the whole output into the Core session.

## Where things are
| Path | What |
|---|---|
| [AGENTS.md](AGENTS.md) | rules for every AI coding agent (invariants, stack, sessions) |
| [BUILD_GUIDE.md](BUILD_GUIDE.md) | the build order: who does what, day by day |
| [docs/CONTRACTS.md](docs/CONTRACTS.md) | data shapes, element ids, API, memory and safety design (source of truth) |
| [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) | the 90-second demo, beat by beat (spec for the golden test) |
| [docs/DECISIONS.md](docs/DECISIONS.md) | design decisions, newest first |
| [docs/planning/](docs/planning/) | the plan, app contents, research notes |
| `backend/` · `frontend/` · `data/` · `scripts/` | FastAPI · Vite React · task maps, voice lines, personas · scripts |

Everything shown about Amma, Nanna and their family is **fictional or simulated**. "DemoBank" is a made-up bank. No real bank names, logos, PINs or personal data.

