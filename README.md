# Sahay: memory-powered digital onboarding and scam shield for people aged 60+

Sahay helps grandparents use a smartphone, including grandparents who cannot read. Amma says what she wants in Telugu ("video call chinna"). A simulated Android phone in the browser shows a glowing spotlight and an animated finger on the right button and speaks one short line. **She taps. Sahay never taps for her.**

Over the days, **Hindsight memory** makes the help fade: full guidance on Day 1, one hint on Day 12. Sahay warns her just before her usual slip, and every hint, warning and STOP has a **"Why?" chip** showing the memory behind it. **Fixed rules, never an LLM,** stop scams such as the fake-police "digital arrest", alert the family on Telegram, and ask a trusted family member to Approve or Decline a large payment to someone new.

Why it matters: seniors in India reported ₹4,005 crore of fraud losses in 2025 ([The CSR Journal](https://thecsrjournal.in/over-1-lakh-senior-citizens-4-63-lakh-women-reported-financial-cyber-fraud-complaints-2025/)).

Everything about Amma, Nanna and their family is **fictional or simulated**. "DemoBank" is a made-up bank. No real bank names, logos, PINs or personal data.

## Try it
- **Live demo:** https://hackwithhyd4-o.vercel.app (tap Amma's face). Presenters: add `?director=1` or press **D** for the Demo Director.
- **Backend:** https://hackwithhyd4-o.onrender.com/api/health (free tier: it sleeps when idle, so open this a minute before a demo).
- **Demo video:** _add the link_ · **Articles and posts:** _add each member's links_

The site has one page per audience, so a grandparent never sees judge tools:

| Page | For | Address | What is on it |
|---|---|---|---|
| Grandparent view | Amma, Nanna | `#/` then `#/phone` | Only the phone and Sahay's dock, sized to the window, with small names under every icon in her language. A press-and-hold button in the corner leads to the family page. |
| Family page | her family | `#/family` | Safety alerts, progress, practice, people and consent, "Teach Sahay", recording a familiar voice, Sahay's Promises |
| Demo | judges | `#/demo` | The phone at real size plus the judge column: what she said and how it was understood, the memory recalled and retained, why a STOP fired, the screen as Sahay reads it |
| Memory | judges | `#/dashboard` | The Notebook (Day 1 → Day 21), skill levels, memory ON vs OFF |
| Compare | judges | `#/compare` | The same request for Amma and Nanna, planned from two different memories |

## Who pays, and why memory is the product
**The problem is paid for today in fraud and in family time.** Seniors in India lost ₹4,005 crore to fraud in 2025 (source above), and every new smartphone user leans on a grandchild for each step, often over a phone call from another city.

**Who would pay** (proposed, to test in a pilot):
- **Families:** a grandchild sets Sahay up on Amma's phone and gets the family page: alerts, progress and an Approve/Decline button for large payments to someone new.
- **Banks and payment apps:** every stopped scam is a loss and a dispute avoided, and every step she learns is a support call saved. Sahay can sit inside a bank's app as an "assisted mode" for older customers.
- **Telecom and senior-care providers:** guided onboarding for first-time smartphone users, in their own language.

**Why it only works with memory.** Without memory every session is Day 1: the same long help on every step, no warning before her usual slip, no idea who "chinna" is, no scam history. With Hindsight memory, help fades step by step as she learns, Sahay warns her just before the slip she keeps making, and a STOP can say "second fake-police message this month". The chart below is that difference in numbers.

## Results so far (simulated)
From `data/metrics/chart.json`: the real engine replayed with the fictional Amma persona, memory ON vs OFF (seed 7). Values are averages over her last 7 sessions (days 12–20) unless noted.

| Measure | Memory ON | Memory OFF |
|---|---|---|
| Steps where Sahay had to speak a direction | 37% | 100% |
| Steps done right first time, without help | 89% | 47% |
| Help needed on the first session after days away (day 19) | 25% | 100% |
| Usual-slip steps passed without slipping | 100% | 100% |
| Calls per session (voice lines + speech/intent + memory) | 10.6 | 11.4 |

These are **simulated**: the persona's slip rates and speeds were chosen by construction to tell the story. A real pilot line appears on the chart once `data/metrics/pilot.json` exists.

**Path to real use:** a small consenting pilot (for example 10 elders for two weeks, with their families), measuring the same five numbers from real sessions; Telugu first, with the same small-names dictionary (`frontend/src/i18n.tsx`) for other languages.

## How we built it
Built by the team in a **Band AI Desktop** room (task board, human-in-the-loop approvals and audit trail: _add screenshots_), with **Hindsight Cloud** as the memory layer. The Telugu lines were drafted and approved by the team and rendered to audio; a line-by-line read-aloud check by a native speaker is still outstanding.

## The 90-second demo
Full script, beat by beat: [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md). Open the site with `?director=1` (or press **D**) to jump to any beat; phone beats open the Demo page (`#/demo`).

| # | Beat | What you see |
|---|---|---|
| 1 | Hook | Director → Reset; the face picker (this first tap also unlocks audio) |
| 2 | Day 1 | "video call chinna" → photo + tick → full finger guidance; she slips onto Recents; calm rescue; a community chip "other elders often slip here" |
| 3 | Day 12 | Same request: silent steps, **one** spoken pre-warning with her own chip "seen 5 times, last Sunday", she finishes alone |
| 4 | Notebook | Sahay's beliefs about Amma, Day 1 → Day 12, with the changed lines highlighted |
| 5 | Memory OFF | Same request with memory off: long generic help again, no chips, **0 Hindsight calls** |
| 6 | Amma vs Nanna | Director → Reset, then the split screen: same request, two memories, two different plans |
| 7 | Scam STOP | A fake "CBI officer" SMS → full red STOP; the judge column shows the rule chips and her own history; one Telegram alert to the family, no Approve button |
| 7b | Family approval (longer video) | ₹15,000 to a new payee → the family gets Approve / Decline on Telegram; Pay stays inert until approved |
| 8 | Close | The memory ON vs OFF chart (labelled "simulated") and the family page |

## How Hindsight memory is used
| Hindsight feature | What Sahay does with it |
|---|---|
| **Banks** | `sahay-amma-day1`, `sahay-amma-day12`, `sahay-amma-day21`, `sahay-nanna-day12` (demo banks, one per story day, **read-only at runtime**) · `sahay-<elder>-live` (scratch bank for live sessions; Director → Reset clears it) · `sahay-family-reddy` (people, nicknames, routines) · `sahay-community` (de-identified patterns only). A Day-N bank holds what she did on days 1…N−1. |
| **Retain** | One call per finished session, to the live bank only (also one line each for a STOP outside a session, a "Teach Sahay" family fact and an approval outcome). Each item is one English event line, e.g. *"Amma (task video_call, app phone) tapped the clock icon (Recents) next to the star at step find_star; rescued after 9 s; hint level 1."* `document_id = session-<id>` (re-runs replace, never duplicate), `timestamp` = the **simulated** day, tags `elder:`, `app:`, `task:`, `kc:`, `event:`, `source:`, and `observation_scopes` per elder and per skill so observations merge cleanly. |
| **Recall** | **Only at task start:** at most one recall per bank, all in parallel (observations, budget `low`, strict elder tag; the community bank by app tag). A scam check outside a session does the same once. Never inside the tap loop, and never `reflect` there. |
| **Observations → "Why?" chips** | Hindsight has no "opinion" type, so Sahay recalls **observations**; the Memory panel shows each one with its `proof_count` and date. A chip ("seen 5 times, last Sunday") carries the ids of the observations behind it (`memory_ids`), while its number and date come from the deterministic scoreboard built from the same events, so the chip reads the same when memory is offline. Community observations give a newcomer a chip on Day 1 ("other elders often slip here, simulated cohort"). |
| **Mental models → the Notebook** | Four models per elder: "How Amma learns", "Amma's usual slips", "What Amma does alone", "Amma's people and words". The replay saves a snapshot per simulated day, and the Notebook slider diffs them. *Honest note:* the committed snapshots are templates built from the scoreboard; real mental-model text appears after `replay_simulator.py --build-banks` runs with a key. |
| **Directives → Sahay's Promises** | Never ask for or keep a PIN, OTP or money · never press Pay · tell family only what she agreed to · adult register, never say "wrong". Directives only shape `reflect`, so our code *enforces* the promises; the directives are cited on the Notebook and Promises pages. |
| **Delete document → "Forget this"** | The family can forget one session (live bank only). |
| **Memory ON/OFF** | OFF = **no Hindsight calls at all**, a fresh learner, no memory chips. The judge panel shows the call count. |

Three design rules around it:
- **`privacy.scrub()` is the real privacy control.** It runs on every string of every memory write and removes PINs, OTPs, account, card, Aadhaar and UPI numbers, including digits hidden with invisible characters or written in other scripts. Hindsight Memory Defense is also requested on every bank, but on Hindsight Cloud it is Enterprise-only and its detectors miss Indian PINs, OTPs, Aadhaar and UPI IDs.
- **Hindsight is not a database.** Counts and mastery live in a deterministic **skill scoreboard** built from the same session events (cached per demo bank in `data/state/`). Spoken warnings come from the scoreboard, never from a memory's opinion; recall gives the chips and the Memory panel.
- **No feedback loop.** Recalled memories, chips and prompts are never written back. A session's retain drops any line identical to a text that was recalled for that same session.

## Safety: fixed rules, no LLM
| Rule | Fires when |
|---|---|
| R1 unknown payee | the payee is not a trusted family contact or a payee the family approved |
| R2 big amount | amount > max(3 × her usual largest payment, the family threshold) |
| R3 secrecy | "don't tell anyone" (Telugu, English, romanised) |
| R4 fake authority | CBI, police, NIA, RBI, customs, "digital arrest" … |
| R5 asks for a secret | OTP, PIN, CVV, password **with** a request verb (a bank's own "never share this code" SMS does not fire) |
| R6 install request | AnyDesk, TeamViewer, "screen share", an `.apk` link |

Any of R3–R6 → **STOP**, which is final: the family can be alerted but can never approve it. R1 and R2 together → ask the family (Approve / Decline). Otherwise allow.
Text is normalised before matching, so hidden zero-width characters, full-width letters, Cyrillic look-alikes and dotted acronyms ("C.B.I.") cannot sneak a keyword past the rules.
**Why no LLM:** scam text is written by the attacker. It is never sent to any LLM, never saved to memory, never logged and never forwarded, not even a 3-word piece of it (tests check this). The STOP wording comes from templates and recorded lines. The LLM has one job: turn *her own* words into one item of a fixed intent list (strict JSON), which she then confirms with a photo and a tick.

## What is simulated and what is real
- **Simulated:** the phone (a browser phone with a deterministic navigation table), DemoBank, the scam SMS, the 12 "days" (a simulated clock: Day 12 = Sunday 6 Dec 2026, 18:00 IST).
- **Fictional personas:** the replay's Amma and Nanna are labelled "simulated persona"; their slip rates and speeds were **chosen by construction** to tell the demo's story. They are not measurements.
- **The chart** is `simulated: true` with seed 7: the real engine replayed with those personas, memory ON vs OFF. A real pilot line ("real, n=…") appears only after the team adds `data/metrics/pilot.json`.
- **API calls:** a memory-ON session costs 5 Hindsight calls (4 recalls + 1 retain). Averaged over all days, memory ON makes *more* calls; it makes **fewer calls only once she has learned**, because fewer lines are spoken.
- **Learner numbers are design defaults, not research values:** start `p_known` 0.15; +0.35·(1−p) for an unprompted success, +0.10·(1−p) after a hint, −0.30·p for a slip; forgetting half-life starts at 1 day, ×2 after an unprompted success, ×0.5 after a slip; levels at 0.4 / 0.7 / 0.9. Money steps never go silent.
- **Real:** the engine, the rules, the memory calls (when a key is set), Telegram alerts and Approve/Decline (when a bot token is set), Sarvam/Groq speech and intent (when keys are set).

## How to run (Windows 11, PowerShell)
Prerequisites: Python 3.12, Node 22+ and `uv` (`python -m pip install uv`).

```powershell
# 1. keys (optional: without them everything runs on fakes or falls back)
Copy-Item .env.example .env      # paste your own keys into .env; never commit it

# 2. backend  ->  http://localhost:8000/api/health
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000

# 3. frontend (second terminal)
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** (add **`?director=1`** for the Demo Director). Tap Amma's face.

**Offline mode:** set `SAHAY_FAKE_ALL=1` in `.env` (or `$env:SAHAY_FAKE_ALL='1'` before starting the backend). Every external service uses its fake; this is also the stage's last-resort mode.

Every environment variable is listed, with a comment, in [.env.example](.env.example).

### Scripts (run from the repo root)
```powershell
uv run --project backend python scripts/replay_simulator.py --dry-run      # fakes only: rewrites data/state, data/notebook, data/metrics/chart.json
uv run --project backend python scripts/setup_banks.py                     # create banks, Promises, mental models (needs HINDSIGHT_API_KEY)
uv run --project backend python scripts/replay_simulator.py --build-banks --elder amma --days 12   # fill the demo banks in Hindsight
uv run --project backend python scripts/render_voice_pack.py               # Sarvam TTS -> frontend/public/voice/*.mp3 (APPROVED lines only)
uv run --project backend python scripts/warmup.py                          # wake the deployed backend, check quotas
uv run --project backend python scripts/e2e_smoke.py                       # starts its own backend on fakes and plays Beats 1, 2, 3, 5, 7, 7b, 8 over HTTP
```
Day-0 reality checks against the real services (need keys; Telugu test recordings go in the git-ignored `spikes/recordings/`): `scripts/spike_groq.py`, `spike_sarvam.py`, `spike_hindsight.py`, `spike_telegram.py`, run the same way. Each ends with `RESULT: PASS`, `FAIL (...)`, `INCOMPLETE (...)` or `SKIPPED: ...`.

## Tests
```powershell
cd backend; uv run pytest -q          # every backend test, fakes only (never real Groq, Sarvam, Telegram or Hindsight)
cd frontend; npm run typecheck; npm run build
```
`backend/tests/test_golden_demo.py` is the **golden test**: it plays every beat of the demo script against the real app with fakes, and checks that the demo banks and the committed data files are never changed. Each of the 10 invariants in [AGENTS.md](AGENTS.md) has its own tests; [docs/ARCHITECTURE.md §10](docs/ARCHITECTURE.md) maps each one to the code and the tests.

![Backend test run: 844 passed, 1 warning in 9.74s](docs/images/pytest-run.png)

*Backend test run on 20 Dec 2026: 844 passed. The one warning is a library deprecation notice (Starlette's test client), not a failing test.*

## Fallbacks and the status bar
Every outside service has a ladder, and the judge status bar shows which rung is in use (a dot per service: ok, fallback, down, fake, off):
- **Intent:** Groq `gpt-oss-120b` → `gpt-oss-20b` → `qwen3.8-27b` → keyword/alias match → picture tiles.
- **Speech in:** Sarvam `saaras:v4` → Groq Whisper (Telugu) → picture tiles. Empty Sarvam credits show as `credits_empty`.
- **Speech out:** the grandchild's recorded clip → the pre-rendered mp3 → subtitles only.
- **Memory:** Hindsight → the cached scoreboard + a "memory offline" badge. With no Hindsight key, Sahay makes 0 memory calls.
- **Family alerts:** Telegram; without a token the STOP still shows, and `alert_sent` is false.

## Feature flags
Set in `.env`; the frontend reads them from `/api/health`. A broken feature is switched off, never hot-fixed on stage.
`SAHAY_FAKE_ALL` (0) · `ALLOW_DEMO_BANK_WRITES` (0, only for `--build-banks`) · `FEATURE_COMMUNITY` (1) · `FEATURE_SOFT_LOCK_L0` (0) · `FEATURE_UNSEEN_APP` (0, not built yet) · `FEATURE_APPROVAL`, `FEATURE_PRACTICE`, `FEATURE_PROMISES`, `FEATURE_CLIPS`, `FEATURE_NOTEBOOK` (1) · `FEATURE_RUSTY` (0) · `FEATURE_STOP_SWITCH` (0).

## Limits and open issues (honest list)
- **Telugu audio:** 86 of the 87 lines in `data/voice_lines.csv` hold the team's Telugu draft, are marked `APPROVED` by the project owner and are rendered to mp3 — but they have **not** had a line-by-line read-aloud check by a native speaker, so a phrasing error could still be spoken aloud. `confirm_small_talk` is an English draft only (`NEEDS_NATIVE_CHECK`).
- **Small names under icons** (`frontend/src/i18n.tsx`) are drafts until a native speaker approves each one; the "Small names" toggle on the Demo page turns them off.
- **Notebook pages are still templates.** The demo banks were filled on 17 Dec (`--build-banks`, see `docs/DECISIONS.md`), but the committed pages in `data/notebook/` come from the scoreboard template. Run `replay_simulator.py --build-banks` once more with the key and commit `data/notebook/`, so the Notebook shows Hindsight's own mental-model text instead of "Template snapshot".
- **Memory Defense** is Enterprise-only on Hindsight Cloud; `privacy.scrub()` does the work either way.
- **No real pilot numbers** are in the repo yet (`data/metrics/pilot.json`), and the grandchild clip map is empty.
- **No automated browser tests:** the frontend is checked by typecheck, build, the pure self-checks and manual runs of the deployed site.
- "Forget this" deletes the memory but leaves the in-process counts until Director → Reset.

## Where things are
| Path | What |
|---|---|
| [AGENTS.md](AGENTS.md) | project rules: the 10 invariants, the stack, UX rules |
| [docs/CONTRACTS.md](docs/CONTRACTS.md) | data shapes, element ids, API, memory and safety design (source of truth) |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | internal modules, the path of one tap, where each invariant is enforced |
| [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) | the 90-second demo, beat by beat (spec for the golden test) |
| [docs/DECISIONS.md](docs/DECISIONS.md) | design decisions, newest first |
| `backend/` · `frontend/` · `data/` · `scripts/` | FastAPI · Vite + React · task maps, voice lines, personas, cached state · scripts |
