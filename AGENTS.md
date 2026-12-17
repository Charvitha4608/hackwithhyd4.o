# AGENTS.md — rules for every AI coding agent working on Sahay

> Applies to **any** coding agent: Claude Code (in Band), Jules, OpenCode, Codex, Copilot.
> Read this whole file before writing code. Humans: the ordered build plan is in `BUILD_GUIDE.md`.
> Background (read when a task touches it): `docs/planning/PLAN.md`, `docs/planning/APP_CONTENTS.md`,
> `docs/planning/research_notes/*` (these live in the repo root until Step 1.1 moves them).

---

## 1. What we are building (read in 30 seconds)

**Sahay: memory-powered digital onboarding and scam shield for people aged 60+, including people who cannot read.**
Hackathon: "AI Agents That Learn Using Hindsight". Judging: Innovation 30 · Hindsight memory 25 · Technical 20 · UX 15 · Impact 10.

- A grandparent says what she wants in Telugu ("video call chinna"). A **simulated Android phone in the browser** shows a glowing spotlight + animated finger on the right button and plays a **pre-recorded Telugu line**. She taps. **Sahay never taps for her.**
- **Hindsight memory** makes help fade (Day 1 full guidance → Day 12 one hint), warns before her usual slip, and every hint/warning/STOP shows a **"Why?" chip** with the memory behind it.
- A **rule-based** safety checker stops scams (fake police: "don't tell anyone, send ₹30,000"), alerts family on Telegram, and asks a trusted family member to **Approve/Decline** a big payment to a new payee.
- Family dashboard + judge tools (memory ON/OFF, Day 1/Day 12 switch, Notebook slider, learning chart).
- **Never use the word "tutor"** in UI, README, titles or commit messages.

---

## 2. Non-negotiable invariants — each one MUST have an automated test

1. **The LLM never decides** the next step, the hint level, whether a tap was right, whether she is lost, or whether something is a scam. Those are deterministic code in `backend/app/engine/` and `backend/app/safety/`.
2. **The LLM has exactly one job by default:** classify a transcript into a fixed intent enum (strict JSON). Optional, behind `FEATURE_UNSEEN_APP`: pick **one element id from the ids currently on screen** (enum-constrained) for an app with no task map. Never on a money screen.
3. **Attacker-controlled text** (SMS bodies, caller text, payee names typed by others) is **never sent to any LLM**, not even "just to word the warning". STOP wording = templates + pre-recorded audio.
4. **PINs, OTPs, account numbers, Aadhaar, card numbers, UPI IDs never reach** Hindsight, logs, Telegram or analytics. Every memory write goes through `privacy.scrub()`, **which is the real control.** Hindsight Memory Defense is also requested on every bank (defence in depth), but on Hindsight Cloud it is Enterprise-only and its detectors miss Indian PINs/OTPs/Aadhaar/UPI IDs (verified 16 Dec, see `docs/DECISIONS.md`).
5. Sahay **never presses Pay, confirms a payment, or taps for the user.** "Take me back" = one pre-scripted navigation she confirms.
6. **Tests and the replay simulator never call real Groq / Sarvam / Telegram.** Use the fakes. Hindsight is called only by the live app and by `scripts/replay_simulator.py --build-banks`.
7. **Demo memory banks are read-only at runtime.** Live sessions write to the scratch bank `sahay-<elder>-live` unless `ALLOW_DEMO_BANK_WRITES=1`. (Rehearsals must not change "seen 5 times" into "seen 9 times".)
8. A scam **STOP is final**: family can be alerted but can never "approve" a STOP-flagged payment. Approve/Decline exists only for the separate "new payee + big amount" rule.
9. **No text on the simulated phone** except digits, photos and icons. (One exception: message bubbles written by *other people*, i.e. the scam SMS, so judges can read it; the blur toggle hides them too.) Spoken lines come from `data/voice_lines.csv` by `line_id`. **Agents must not invent Telugu.** Add rows with an English draft and `status=NEEDS_NATIVE_CHECK`.
10. No real bank names or logos (our payment app is **"DemoBank"**). No real people's data except consenting team members. Secrets only from environment variables; never commit `.env`.

---

## 3. Tech stack — approved dependencies only (ask the human before adding anything else)

| Layer | Use | Do NOT use |
|---|---|---|
| Backend | Python 3.12, **uv** (env + runner), FastAPI, uvicorn, pydantic v2, httpx, python-dotenv, rapidfuzz, pytest, pytest-asyncio, the official Hindsight Python client (confirm package name in hindsight.ai/oss docs), `groq` SDK or httpx | LangChain / agent frameworks, native LLM tool-calling, Postgres/Redis, Pillow, real payment APIs |
| Frontend | Vite + React + TypeScript, Tailwind CSS, zustand, recharts, `diff`, `html-to-image`, CSS animations (or `motion`) | Next.js, UI kits that add text-heavy components, AI image generators for screens |
| Storage | Hindsight (memory) · JSON/CSV files in `data/` · browser state. Nothing important on the server disk in production (Render wipes it) | A database server |
| Scripts | Python scripts or npm scripts only — **the team is on Windows**, so no bash-only scripts | `.sh` files as the only way to run something |

Ports: backend `:8000`, frontend `:5173` with Vite proxy `/api → :8000`.

---

## 4. Repository layout

```
AGENTS.md  CLAUDE.md  BUILD_GUIDE.md  README.md  .env.example  .gitignore
docs/
  planning/            PLAN.md, SUMMARY.md, APP_CONTENTS.md, report + research notes (moved here)
  CONTRACTS.md         schemas + API (source of truth; Core owns it)
  DECISIONS.md         one line per design decision, newest first (every agent appends)
  DEMO_SCRIPT.md       the 90-second script, beat by beat
backend/
  pyproject.toml
  app/
    main.py            FastAPI app + routes
    config.py          env, feature flags, model names, sim clock
    contracts.py       pydantic models (mirror of docs/CONTRACTS.md)
    engine/            PURE logic, no I/O: steps.py, learner.py, lost.py, levels.py
    safety/            rules.py (deterministic), templates.py
    llm/               intent.py (Groq strict JSON), fake.py, ladder.py (fallbacks)
    speech/            stt_sarvam.py, stt_whisper.py, fake.py
    memory/            hindsight_adapter.py, fake_memory.py, banks.py, chips.py, notebook.py
    privacy/           scrub.py
    notify/            telegram.py (send + long-polling for Approve/Decline)
  tests/               test_engine.py, test_safety.py, test_scrub.py, test_llm_ladder.py,
                       test_golden_demo.py, ...
frontend/
  src/
    contracts.ts       TS types mirroring backend/app/contracts.py
    phone/             PhoneShell, apps/Home, apps/PhoneApp, apps/Chat, apps/DemoBank,
                       apps/Messages, apps/VideoCall, readScreen.ts
    overlay/           Spotlight, Finger, Subtitles, Chips, HelperButtons, StopScreen
    dashboard/         Overview, Notebook, Skills, Alerts, TeachSahay, RecordVoice, Practice
    judge/             MemoryPanel, Toggles, StatusBar, DemoDirector, ScreenAsSahayReadsIt
  public/
    voice/             pre-rendered Telugu mp3s (one per line_id)
    clips/             grandchild's recorded clips
    photos/            consenting family photos / fictional personas
data/
  tasks/               video_call.json, send_money.json, stop_switch.json
  voice_lines.csv      line_id, situation, te_text, en_subtitle, status, audio_file, clip_file
  clip_map.json        line_id → grandchild clip file
  safety_keywords.json scam phrases per rule (Telugu, romanised, English; humans extend it)
  personas/            amma.json, nanna.json, family.json (contacts, aliases, routines)
  community_seed.md    de-identified patterns for the community bank
  screens/             real-app screenshots + button boxes (json)
  state/               derived skill scoreboards for demo banks (built by replay)
  notebook/            mental-model snapshots per simulated day (built by replay)
  metrics/             chart.json (built by replay), pilot.json (real pilot, entered by humans)
spikes/                GIT-IGNORED. recordings/ = real grandparents' voices for the Day-1 speech test.
                       Never commit, upload or share these; delete after the hackathon.
scripts/
  spike_groq.py  spike_sarvam.py  spike_hindsight.py  spike_telegram.py   (Day-1 reality checks)
  setup_banks.py       create banks, directives, Memory Defense, mental models
  render_voice_pack.py Sarvam Bulbul → public/voice/*.mp3 (only status=APPROVED rows)
  replay_simulator.py  --dry-run (fakes, makes chart) | --build-banks (Hindsight, backdated)
  warmup.py            pings the deployed backend + checks quotas/credits
```

---

## 5. Contracts (seed version — `docs/CONTRACTS.md` is the source of truth; only the Core session changes it)

> **Superseded in detail by `docs/CONTRACTS.md`.** This section is the original seed and is kept for orientation. Where they differ (e.g. the guidance envelope, soft lock, line-id variants, the engine decision table), CONTRACTS.md wins.

### 5.1 Element and screen ids (our version of Android's accessibility tree)
- Every tappable element in the simulated phone has `data-sid="<app>.<area>.<name>"`, e.g. `home.app.phone`, `phone.tab.favourites` (star), `phone.tab.recents` (clock), `phone.fav.chinna`, `phone.contact.btn.video`, `phone.contact.btn.voice`, `bank.btn.send`, `bank.review.pay`.
- Every screen has `data-screen="<app>.<screen>"`, e.g. `home.main`, `phone.favourites`, `phone.recents`, `phone.contact`, `call.video.ringing`, `bank.amount`, `bank.pin`, `messages.thread`.
- `readScreen()` (frontend) returns what TalkBack would see. **Labels only, never message content:**
```json
{"screen_id":"phone.favourites","secure":false,
 "elements":[{"id":"phone.tab.favourites","role":"tab","label":"star","icon":"star",
              "colour":"grey","bbox":[24,780,96,830],"tappable":true}]}
```
- `bank.pin` has `"secure": true` → Sahay goes "blind" there (covers its eyes, says "type your secret number yourself"), exactly like a real `FLAG_SECURE` screen.

### 5.2 Task map (`data/tasks/<task_id>.json`) — humans verify every money task
```json
{"task_id":"video_call","app":"phone","home_base":"phone.tab.favourites","source":"checked_task_map",
 "steps":[
  {"step_id":"open_phone","screen":"home.main","target":"home.app.phone","kc":"open_phone_app",
   "lines":{"L0":"vc_open_phone_L0","L1":"vc_open_phone_L1","L2":"generic_you_know_this"},
   "known_slips":[], "risky":false},
  {"step_id":"find_star","screen":"phone.*","target":"phone.tab.favourites","kc":"find_star",
   "lines":{"L0":"vc_star_L0","L1":"vc_star_L1","L2":"generic_you_know_this"},
   "known_slips":[{"element":"phone.tab.recents","warn_line":"vc_warn_clock","fix_line":"vc_fix_clock"}],
   "risky":false}
 ]}
```
`kc` = knowledge component (the skill being learned). Mastery is tracked **per kc**, never per task.

### 5.3 Events (frontend → backend, `POST /api/session/event`)
`{session_id, type: "screen"|"tap"|"hesitation"|"helper", screen?: <readScreen() output>, element_id?, helper?: "repeat"|"slower"|"show_me"|"call_family"|"take_me_back", t_ms}`

### 5.4 Guidance (backend → frontend)
`{action: "point"|"praise"|"correct"|"rescue"|"warn"|"celebrate"|"stop"|"blind"|"confirm_intent",
  target_element_id?, line_id, audio_url, subtitle_en, hint_level: 0-3, soft_lock: bool,
  wait_ms_before_hint, chips: [{text, source: "own"|"community"|"rule"|"family", memory_ids: [], proof_count?, last_seen?}],
  memory_trace: {recalled: [...], retained: [...]} }`

### 5.5 API (prefix `/api`)
| Method + path | Purpose |
|---|---|
| `GET /health` | per-service status + fallback in use (drives the status bar) |
| `POST /session/start` `{elder_id, task_id, memory: "on"\|"off", day}` | lesson plan, first guidance, chips |
| `POST /session/event` | next guidance |
| `POST /session/end` | retain to memory; returns "what Sahay learned today" |
| `POST /voice/intent` (multipart WebM) | `{transcript, intent, contact_id, amount, confidence, path_used}` |
| `POST /safety/check` | `{decision: "allow"\|"stop"\|"needs_approval", rules_fired[], chips[]}` |
| `POST /approval/request` · `GET /approval/{id}` | Telegram Approve/Decline + status (1-hour timeout = declined) |
| `GET /notebook/{elder_id}` | mental-model snapshots by simulated day (+ diff) |
| `GET /memory/{elder_id}/summary` · `POST /memory/{elder_id}/forget` | "What Sahay remembers" + forget a session |
| `GET /dashboard/{elder_id}` · `GET /metrics/chart` | family dashboard data · replay chart data |

### 5.6 Memory design (Hindsight)
- **Banks:** `sahay-amma-day1`, `sahay-amma-day12`, `sahay-nanna-day12` (demo, read-only) · `sahay-<elder>-live` (scratch) · `sahay-family-reddy` (people, nicknames, routines) · `sahay-community` (de-identified patterns only). **Memory OFF = no Hindsight calls at all.**
- **Retain:** one call per finished session, `document_id="session-<id>"`, `timestamp=<simulated time>`, `context="sahay guidance session"`, items = one **English** event line each, e.g. *"Amma (task video_call, app phone) tapped the clock icon (Recents) next to the star at step find_star; rescued after 9 s; hint level 1."* Her Telugu words go in `metadata`/`entities`. Tags: `elder:<id>`, `app:<app>`, `task:<task>`, `kc:<kc>`, `event:slip|success|rescue|hint|stop|practice`, `source:observed|family|community`.
- **Never retain** the recalled memories or LLM prompts back into memory (feedback loop). Retain only event lines.
- **Task start:** at most one `recall` per bank, all in parallel (types `["observation"]`, budget `low`, strict tag match on the elder) → chips (`proof_count`, dates). Spoken warnings come from the deterministic scoreboard, not from recall. **No recall or `reflect` inside the tap loop** (reflect takes 0.8–3 s).
- **Mental models (the Notebook):** "How Amma learns", "Amma's usual slips", "What Amma does alone", "Amma's people and words". Keep their tags loose (strict tags can return empty). Hindsight's own version history stores wall-clock `changed_at`, so the replay script **saves its own snapshot per simulated day** to `data/notebook/<elder>/day_<n>.json` (Day N = the state at the start of Day N).
- **Directives (= "Sahay's Promises"):** never ask for or keep a PIN/OTP/money · never press Pay · tell family only what she agreed to · adult register, colours + shapes + positions, never say "wrong".
- **Hindsight is not a database.** Counters and mastery numbers live in the deterministic **skill scoreboard** (5.7), derived from the same session events. Demo banks ship with a cached scoreboard in `data/state/<bank>.json`.

### 5.7 Learner model (design defaults, not research values — say so in the README)
- Per kc: `p_known` (start 0.15). Unprompted correct → `p += 0.35·(1−p)`; correct after hint → `p += 0.10·(1−p)`; slip → `p −= 0.30·p`.
- Forgetting: `half_life_days` starts 1.0, ×2 after an unprompted success, ×0.5 after a slip. `recall = 2^(−days_since / half_life)`; `effective = p_known × recall`, dropping **at most one level** after a gap.
- Levels: `effective < 0.4 → L0` full guidance (soft lock only on risky money steps, or on L0 if `FEATURE_SOFT_LOCK_L0=1`) · `< 0.7 → L1` short hint · `< 0.9 → L2` "you know this one", hint only after a pause · else `L3` silent, cheer at the end.
- Within a session: a slip raises help by one rung for that step only; a success lowers it again (contingent help).
- Wait before a hint: L0 0 s · L1 3 s · L2 7 s · L3 none. Hesitation **offers** help; nothing ever times out.

### 5.8 Safety rules (`backend/app/safety/rules.py`, deterministic, no LLM)
| Rule | Fires when |
|---|---|
| R1 unknown payee | payee not in family / trusted list |
| R2 big amount | amount > max(3 × her usual max, family threshold) |
| R3 secrecy | "don't tell anyone" in Telugu / English / romanised (lists provided by humans) |
| R4 fake authority | CBI, police, NIA, RBI, customs, "digital arrest" … |
| R5 asks for a secret | OTP, PIN, CVV, password |
| R6 install request | AnyDesk, QuickSupport, TeamViewer, "screen share", .apk link |
Decision: any of R3–R6 → **STOP** (final). Else R1 ∧ R2 → **needs_approval** (Telegram Approve/Decline). Else allow.

### 5.9 Simulated clock
One `SimClock` in `backend/app/config.py`. The Day switch sets `now` (Day N = `SIM_START_DATE` + N − 1, 18:00 IST) together with the bank ids and scoreboard. Every chip date ("last Sunday") and every recall `query_timestamp` uses it.

---

## 6. External services: what is true as of Dec 2026 (check the official docs page before coding against any of these)

| Service | Facts that matter |
|---|---|
| **Groq** (intent only) | `qwen/qwen3-32b` is **shut down**. Models from env: `openai/gpt-oss-120b` → `openai/gpt-oss-20b` → `qwen/qwen3.8-27b`. Use **strict structured output** (`strict: true`, every property required, `additionalProperties: false`, nullable optionals). Strict mode **cannot be combined with tools or streaming**. Limits are **per organisation** (possibly 10 RPM / 100 RPD per model). Honour `retry-after`. Timeout 4 s. Cache by transcript hash. |
| **Sarvam** | STT: **`saaras:v4`** (v3 is legacy), `te-IN`, accepts browser **WebM** (send as `audio/webm`), sync calls ≤ 30 s of audio. Prefer `transcribe`/`codemix` mode: `translate` can turn the nickname "chinna" into "little one". TTS: Bulbul (`v3` or the newer `v4-flash` with Telugu personas, picked by ear at Gate 0), **pre-rendered** by script. **HTTP 402 = credits empty** (not a rate limit). |
| **Hindsight v1.3** (1.3.2) | Docs at **hindsight.ai/oss**; Cloud API `https://api.hindsight.ai`; Python package `hindsight-client`. retain / recall / reflect. **There is no "opinion" type**: use observations' `proof_count` + dates. Consolidation and mental-model refresh are **async** (poll operations). Recall ~100–600 ms, reflect 0.8–3 s, retain 0.5–2 s (self-hosted figures). Default `tags_match` for recall/reflect includes untagged memories; tagged mental models default to `all_strict`. Use `document_id` or re-runs duplicate everything. Use `timestamp` or everything says "today". Send `observation_scopes` or `proof_count` fragments. **Directives only affect reflect. Memory Defense is Enterprise-only on Cloud.** |
| **Telegram Bot API** | `sendMessage` with `inline_keyboard` (callback data `approve:<id>` / `decline:<id>`). Receive taps with **long polling** (`getUpdates`) in a background task, so no public URL is needed and it works on localhost. |
| **Render free tier** | Sleeps after 15 min idle, ~1 min cold start, **disk wiped on sleep**. Nothing important on disk in production. |

If a service behaves differently from this table, **stop**, write the finding in `docs/DECISIONS.md`, and tell the human.

---

## 7. How to work (definition of done)

1. **Before coding:** read this file, `docs/CONTRACTS.md`, and the prompt. For anything bigger than one file, write a short plan and wait for the human to approve it.
2. **Stay in your lane** (section 8). Never change a contract or another area's files without asking. Commit only your own folders.
3. **Every feature ships with tests.** Engine and safety code must be pure functions (no network, no clock reads: pass `now` in).
4. **Fakes everywhere in tests:** `FakeLLM`, `FakeSTT`, `FakeMemory`, `FakeTelegram`. One env var `SAHAY_FAKE_ALL=1` runs the whole app offline, which is also the demo's last-resort mode.
5. **Fallback ladders** are required, and the status bar shows which rung is in use:
   - Intent: Groq 120b → 20b → qwen3.8 → keyword/alias fuzzy match (rapidfuzz) → picture tiles.
   - Speech in: Sarvam → Groq Whisper (`language="te"`) → picture tiles.
   - Speech out: grandchild clip → pre-rendered mp3 → subtitles only.
   - Memory: Hindsight → cached scoreboard + "memory offline" badge.
6. **Every intent is confirmed with a big photo + tick/cross.** Never read a transcript back to her.
7. **Feature flags** for everything outside the demo spine: `backend/app/config.py` + `frontend/src/config.ts`. A broken feature is switched off, not hot-fixed on stage.
8. **The golden demo test** (`backend/tests/test_golden_demo.py`) replays every beat of `docs/DEMO_SCRIPT.md` against the engine with fakes. It must stay green. Never weaken or delete a safety test or the golden test to make something pass.
9. **Done means:** `uv run pytest` green · `npm run build` + typecheck green · golden test green · `docs/CONTRACTS.md` / README updated if behaviour changed · one line in `docs/DECISIONS.md` if you made a design choice · a short summary to the human saying what to click to see it working.

### UX rules (the judges test these by eye)
- Main target of each step ≥ 72 px (~19 mm); nothing tappable under 48 px; ≥ 8 px gaps.
- Spoken directions say **colour + shape + position** ("the green round button with the camera, bottom right"), never colour alone. Use **her** words where memory has them ("pachha app", "video call").
- Adult register: praise the action ("you found the camera button yourself"), blame the design ("these two buttons are too close together"), **never say "wrong"**, no baby talk. Praise fades as levels rise.
- "Slower" adds pauses between short chunks; it does **not** slow the voice. "Repeat" replays the identical audio first.
- Calm colours; red only for STOP. Always-visible 🏠 "take me back". No time limits anywhere.
- A filler sound within 300 ms of every mic press. The first user tap (face picker) unlocks browser audio.
- English subtitles toggle for judges; a "blur all text" QA toggle to test the app as a non-reader.

---

## 8. Parallel sessions: who owns what

**Two sessions only** (decided 16 Dec, see `docs/DECISIONS.md`). The old Lead, Brain and Memory roles are merged into **Core**.

| Session (in Band) | Owns | Must not touch without asking |
|---|---|---|
| **Core** (= Lead + Brain + Memory) | `backend/` (all of it), `data/`, `scripts/`, `docs/`, `backend/app/contracts.py`, `frontend/src/contracts.ts`, `frontend/public/voice/` + `frontend/public/clips/` (rendered/mapped audio), `README.md`, `.github/`, integration, merges | `frontend/` (except `contracts.ts` and the two audio folders) |
| **Phone UI** | `frontend/` (except `contracts.ts`), `frontend/public/` (except `voice/` and `clips/`, which Core's scripts render and map) | backend, `data/`, contracts |

- Inside Core, keep the old lanes as **folders**, not sessions: engine/safety/llm/speech/notify (ex-Brain), memory/privacy/replay (ex-Memory), contracts/docs/integration (ex-Lead). Core may fan out its own sub-agents for parallel work in different folders.
- BUILD_GUIDE prompts labelled Lead, Brain or Memory go to **Core**; prompts labelled Phone UI go to **Phone UI**.
- A different agent (`/code-review`, Codex or Jules) does reviews; it is not a standing session.

Both sessions share one working tree and commit only their own folders, small and often. `main` must always run the demo. Tag a working state before anything risky: `git tag demo-ok-day2`.

---

## 9. Commands

```powershell
# backend (from backend/)
uv sync
uv run uvicorn app.main:app --reload --port 8000
uv run pytest -q
# frontend (from frontend/)
npm install
npm run dev        # http://localhost:5173
npm run build
# scripts (from repo root)
uv run --project backend python scripts/replay_simulator.py --dry-run
uv run --project backend python scripts/replay_simulator.py --build-banks --elder amma --days 12
uv run --project backend python scripts/render_voice_pack.py
uv run --project backend python scripts/warmup.py
```
Windows note: `uv run` avoids activating a virtualenv, which PowerShell often blocks.

