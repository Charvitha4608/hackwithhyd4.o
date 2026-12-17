# Sahay — Build Guide (do things in this order)
*From today to submission: what humans do, what the AI does, which AI to use, and the prompt to paste in.*

**How to use this file**
- 👤 = a human must do it · 🤖 = an AI coding agent does it · 🤝 = AI does it, a human checks it · ⛔ = a gate: don't move on until it passes.
- Work top to bottom. Each step says **who**, **which tool**, **the prompt** (paste it as written), and **done when**.
- The AI's permanent rules are in `AGENTS.md` (Claude Code loads them through `CLAUDE.md`). The prompts below are short because the rules are already there.
- Roles (from PLAN §17): **PL** = Product Lead · **EX** = Elder Experience Lead · **QA** = QA & Demo Lead · **CL** = Content Lead.

> **Session map (updated 16 Dec): only 2 Claude Code sessions.**
> | Prompt label below | Paste it into |
> |---|---|
> | Lead · Brain (B1–B4) · Memory (M1–M3) | **Core** session (Opus) |
> | Phone UI (U1–U3) and every "Phone UI:" half of a shared prompt | **Phone UI** session (Sonnet is fine) |
> Where a prompt says "You are the **Brain** session" or "You are the **Memory** session", read it as "You are the **Core** session, doing the Brain/Memory part". Steps 0.7 and 1.1 are already done (see `docs/DECISIONS.md`).
> **Where a prompt below and `docs/CONTRACTS.md` disagree, CONTRACTS.md wins** (it was corrected after a consistency review on 17 Dec).

---

## Part 1 — Honest review: what's strong, what will hurt you

### What is already strong (keep it)
- The core idea scores on every criterion: voice + finger + pictures for people who **can't read**, **teaching instead of doing**, and memory that visibly fades help. It also has a real buyer (banks and elder-care companies) and a hard regulatory "why now" (RBI's July 2027 rules).
- The research already fixed the four big traps: `qwen3-32b` is dead, Whisper can't handle Telugu, UPI collect requests are gone, and the brief says to avoid "tutor" projects.
- The safety design (rules decide, the LLM never does) is correct and easy to defend.

### Drawbacks I found (ranked by how much they can hurt you)

| # | Problem | Why it hurts | Fix (already written into AGENTS.md) |
|---|---|---|---|
| 1 | **Scope is about 2× what 4 days allow.** 8 ranked features + A–D + the core: ~25–35 h + 1½–2 days of Claude time, before debugging | Half-finished features score worse than fewer finished ones. The brief says exactly this | Build in **tiers tied to the 90-second demo** (Part 4). A feature that no demo beat shows is built last |
| 2 | **The plan contradicts itself.** PLAN §4 says "the AI picks the on-screen button" for unknown apps; PLAN §11 says "it never picks the next step" | A judge who reads both will notice. An agent following §4 would build an LLM-driven step loop | Default: task maps only. Optional `FEATURE_UNSEEN_APP`: the LLM may only pick **one id from the buttons on screen** (strict JSON enum), never on money screens, and the path that worked is saved as a "learned app map" |
| 3 | **"A separate Groq key for the demo" won't work.** Groq limits are **per organisation**, not per key | Your whole team's testing can use up the demo's quota | Create a **second Groq account/organisation** used only on demo day |
| 4 | **The Notebook slider will show the wrong dates.** Hindsight's version history stores real refresh times (e.g. "17 Dec 14:03"), not "Day 1 … Day 12" | Feature #1, your best memory moment, would read like gibberish | The replay script **saves its own snapshot** of each mental model after each simulated day |
| 5 | **Rehearsals will change your demo memory.** Every practice run retains more slips, so "seen 5 times" becomes "seen 9 times" and the Notebook drifts | The demo changes under you on the day | Demo banks are **read-only**. Live runs write to a scratch bank. `replay_simulator.py` can rebuild everything |
| 6 | **The scam demo mixes two things.** PLAN §14: STOP, then the grandson taps **Decline** on an Approve/Decline message | A judge may ask: "So the grandson could have **approved** ₹30,000 to a fake CBI officer?" | A scam **STOP is final** and family only gets an alert. Approve/Decline is for the *other* case (big amount to a new, non-scam payee). Show that one in the longer video |
| 7 | **"The AI only words the warning" is still risky.** If the LLM sees the scam text even to word it, the attacker's text can steer the wording | It's a prompt-injection hole in the very feature that protects money | Scam text never goes to any LLM. STOP lines are templates with pre-recorded audio |
| 8 | **Translation mode can lose her words.** Sarvam's `translate` mode may turn "chinna" (= "little") into "little one" | "Video call chinna" fails at the first step of the demo | Use `transcribe`/`codemix`. Put Telugu, romanised and translated aliases in the her-words list. **Test "chinna" on Day 0** |
| 9 | **Telegram Approve/Decline on a sleeping server.** Render's free tier needs about a minute to wake | The grandson taps Decline, and nothing happens for a minute | Use long polling, **run the live demo from the laptop (localhost)**, and keep the deployed URL for judges to try themselves |
| 10 | **Hindsight is a memory, not a database.** Counting "3 practice runs in a row" or mastery from semantic recall is unreliable | Readiness and hint levels would flicker | A deterministic **skill scoreboard** holds the numbers. Hindsight holds what Sahay believes, the evidence, the Notebook, the community patterns and the Promises |
| 11 | **Privacy contradiction.** The research says "Telegram alerts never include amounts", but Approve/Decline must show amount and payee | It's an inconsistency judges can find in Q&A | The approval request shows the amount + masked payee (she agreed to this by voice). STOP alerts show no amount |
| 12 | **Claude usage limits.** 2–3 parallel sessions for 4 days can exhaust a basic Claude plan on Day 2 | Building stops mid-hackathon | Check your plan's limits on Day 0. Give low-risk chores to free tools (Part 2) |
| 13 | **"Never an English word" can fight her real speech.** Many Telugu elders say "video call" and "phone" | Sahay would sound less natural than she does | Follow the interviews: Sahay says **her** words |
| 14 | **No "simulated today".** Chips like "last Sunday" need a clock that matches the Day switch | Wrong dates on screen look fake | One `SimClock` that the Day switch controls (AGENTS.md §5.9) |
| 15 | **Pre-start rules are unknown.** The notes say the hackathon starts ~18 Dec; today is 16 Dec | You might be wasting two days, or breaking a rule | Ask the organisers now (Step 0.1). All human work (accounts, interviews, recordings) can start **today** either way |

---

## Part 2 — Which AI to use for which job

| Job | Use | Notes |
|---|---|---|
| Contracts, integration, merging · step engine, learner, safety rules, voice pipeline · Hindsight, replay simulator, Notebook snapshots · tests | **Claude Code, "Core" session in Band** (the old Lead + Brain + Memory roles), strongest model (e.g. Opus 5.5), plan mode on | One session keeps the backend and contracts consistent; it fans out its own sub-agents for parallel work in different folders |
| Simulated phone, overlays, dashboard, charts | **Claude Code, "Phone UI" session**. A faster model (e.g. Sonnet 5.5) is fine | A lot of UI code. Switch to the strongest model for tricky animation bugs |
| A second opinion before merging to `main` | A **different** agent: Claude Code `/code-review`, Codex, or Jules | A fresh reviewer catches what the author misses |
| Chores: README drafts, docstrings, extra tests, synthetic data files | **Jules** (async, free) or **OpenCode** with Groq/Ollama (free); Code.in also gives free credits | Saves Claude usage for the hard parts. They all read `AGENTS.md` |
| Understanding her request, inside the app | **Groq** `gpt-oss-120b` → `gpt-oss-20b` → `qwen3.8-27b`, strict JSON | The brief recommends Groq. The provider sits behind one interface, so it can be swapped |
| Speech → text, inside the app | **Sarvam Saaras v4** (v3 is legacy); backup Groq Whisper forced to Telugu | Stock Whisper gets most Telugu characters wrong |
| Telugu voice, inside the app | **Sarvam Bulbul** (`v3` or `v4-flash`, picked by ear at Gate 0), pre-rendered to mp3 by a script | Live TTS only if a name or amount has no recording |
| Memory | **Hindsight Cloud** (promo code `MEMHACK1218` = $50) | Required by the brief |
| Drafting Telugu voice lines | Claude / Gemini / ChatGPT write an **English** draft plus a Telugu attempt | 👤 **A native speaker rewrites every line.** LLM Telugu is not reliable enough to speak to a grandmother |
| Realistic fake data (contacts, SMS, transactions, personas) | Any chat LLM | 👤 Review it for realism: the brief calls data "the #1 thing" |
| Slides | Gamma / Canva AI / Google Slides | 👤 The story and the numbers are yours |
| Demo video editing + subtitles | CapCut (auto-captions) or DaVinci Resolve | 👤 Fix the captions by hand; burn in English subtitles |
| Articles + social posts | Any chat LLM drafts from your README | 👤 Each member rewrites in their own voice and posts from their own account |
| Fixing an error | Paste the **full** error and what you clicked into the **same** session that wrote the code | Don't start a new session for a bug; the old one has the context |

**Budget to plan for:** a Claude plan big enough for 2 parallel sessions (plus their sub-agents) · Sarvam top-up (~₹500) · possibly Groq Developer plan · optional Render Starter (~$7) for demo week so it never sleeps · Hindsight is covered by the promo.

---

## Part 3 — Jobs only humans can do (AI cannot do these for you)

| # | Job | Owner | When |
|---|---|---|---|
| H1 | **Create accounts and pay:** Groq (**two separate organisations**: dev + demo) · Sarvam (verify + top up) · Hindsight Cloud (register → Billing → promo `MEMHACK1218`) · Telegram bot via **@BotFather** + family chat id · GitHub · Vercel · Render · **Band Desktop** (install, sign in, connect Claude Code) | PL | Day 0 |
| H2 | **Ask the organisers:** what "use Band AI desktop" requires · Content Guide link · can code start before kickoff · live-demo format and length · demo-video length · submission form + deadline | PL | Day 0 |
| H3 | **Interview 2–4 grandparents** (with consent): their words for apps, what scares them, photos (with consent). Record **10–20 short requests** in Telugu for the speech test | EX | Day 0–1 |
| H4 | **Write and check every Telugu voice line** (adult register, her words), choose the Bulbul voice, listen to every rendered mp3 | EX + CL (native speakers) | Day 0–2 |
| H5 | **The grandchild records 15–20 clips** in a quiet room, with consent | EX | Day 0–1 |
| H6 | **Real-app screenshots** for the 5-second "works on real apps" cut (demo accounts only, blur personal data), and mark each button's box | EX | Day 1–2 |
| H7 | **Decide** final name, the 2 tasks, cuts, and the Day 3 **feature freeze**; approve the AI's changes in Band's "Human in the loop" column by **clicking through the app**, not just reading code | PL | Daily |
| H8 | **Test as a non-reader:** use the blur-all-text toggle; then real elders | QA | Day 2–3 |
| H9 | **Real pilot:** 2–3 grandparents × 3 short sessions; log "right first time without help" honestly | EX | Day 3 |
| H10 | **Demo hardware:** wired headset/mic · a phone with Telegram for the live "buzz" · hotspot as backup network · chargers | QA | Day 3 |
| H11 | **Rehearse** with a stopwatch: one narrator, plus one person who owns Q&A on memory, safety and policy | QA + CL | Day 3–4 |
| H12 | **Record and edit** the demo video and a backup recording of the live flow, with English subtitles burned in | QA | Day 4 |
| H13 | **Content:** every member writes an article, a social post and a video, posted from their own account | CL + all | Day 3–4 |
| H14 | **Submit:** clean public repo, video links, forms, before the deadline | PL | Day 4 |
| H15 | **Ethics:** consent forms read aloud in Telugu, no real bank logos, no real PINs or personal data anywhere, simulated data and assumptions labelled | All | Always |

---

## Part 4 — The build, step by step

### Build order = demo order
Each 90-second demo beat (PLAN §14) needs these pieces. Build top to bottom; a later row never blocks an earlier one.

| Tier | Demo beat it serves | Pieces | When |
|---|---|---|---|
| **T0 Skeleton** | (all) | Phone app, contracts, step engine, finger overlay, retain/recall | Day 1 |
| **T1 Spine** | Day 1 · Day 12 · Memory OFF · Scam | Voice in + photo confirm, voice pack, levels L0–L3, wrong-tap correction, **I'm Lost**, DemoBank + Messages, **safety STOP + Telegram alert**, replay → demo banks, **Why? chips** (#2), community chip (#3 light), status bar, deploy | Day 2 |
| **T2 Showpieces** | Notebook · Amma vs Nanna · Close | **Notebook slider** (#1), **Nanna** (#5), grandchild clips (A), dashboard + chart | Day 3 morning |
| **T3 Team picks** | Longer video + Q&A | Family **Approve/Decline** + Stop Switch task (D), **practice mode** (B), **Promises / forget / voice consent** (C) | Day 3 afternoon |
| **T4 Only if ahead** | Bonus | "Bit rusty" Day 40 (#6), her-words dictionary (#7), reflect lesson-plan card (#8), unseen-app mode, Partner Insights, real-phone `adb` path | After the freeze: **no** |

🔒 **Feature freeze at the end of Day 3.** Anything unfinished is switched off with its flag.

---

### PHASE 0 — Today, before the hackathon starts (16–17 Dec)
*Mostly human work. If the rules allow code before kickoff, also run the reality checks (0.7); otherwise they are the first thing on Day 1.*

**0.1 👤 PL: send the organisers this message (H2)**
> Hi! Team Sahay here. Quick questions: (1) What exactly does "use Band AI desktop" require, and is it fine on Windows 11? (2) Could you share the Content Guide link? (3) May we write code before the official start, or only plan and design? (4) For the live demo: in person or online, how long, can we present from our laptop? (5) Is there a maximum length for the demo video? Thanks!

**0.2 👤 PL: accounts and keys (H1).** Keep every key in one private note; never paste keys into a group chat or commit them.
- Groq: **account A** (development) and **account B** (demo day only; nobody touches it before). Open Console → **Limits** and write down the real numbers.
- Sarvam: verify, top up ~₹500, note the balance. Hindsight Cloud: register → **Billing** → add `MEMHACK1218` → create an API key.
- Telegram: message **@BotFather** → `/newbot` → copy the token. Each family tester messages the bot once; the chat id comes later from a script.
- GitHub (one private repo, `sahay`), Vercel, Render. Claude: check that your plan can run 2–3 sessions for 4 days.

**0.3 👤 PL: install Band Desktop on the build laptop** (Windows 11). Sign in, connect Claude Code, create a room **"Sahay Crew"**. If it won't install on Windows, tell the organisers immediately (0.1) and keep going with plain Claude Code in VS Code, since everything below works without Band.

**0.4 👤 EX: grandparent interviews (H3).** Use the question sheet in APP_CONTENTS §B2. Read a short consent line in Telugu first. Collect:
- her words for apps and people ("pachha app", "chinna") → `data/personas/*.json` later
- **10–20 recordings** on a phone of: "video call chinna", "send money to chinna", "I'm lost", plus 2 free requests. Say "chinna" in several of them.
- photos (with consent) for contacts; what scares her; how she prefers to learn (shown / told / doing).

**0.5 🤝 CL + native speakers: first draft of the voice lines (H4).** In any chat LLM:
> I'm building a voice guide that helps Telugu-speaking grandparents use a phone. Draft ~70 short spoken lines as a CSV with columns `line_id, situation, en_subtitle, te_text`. Cover: each step of "video call a contact" and "send money" at 3 help levels (full, short hint, "you know this one"); praise that names the action ("you found the camera button yourself"); gentle corrections that blame the design ("these two buttons are too close together"), never "wrong"; "nothing is broken" comfort lines; the lost rescue; the scam STOP ("Real police never ask for money. You are not in trouble. Let's call chinna."); the secure PIN screen ("I'm not looking. Type your secret number yourself."); celebrations. Adult, respectful register, no baby talk. Describe buttons by colour + shape + position.

Then 👤 **native speakers rewrite every `te_text`** and mark `status=APPROVED`. The AI's Telugu is only a starting point.

**0.6 👤 EX: the grandchild records clips (H5).** Read the 15–20 most-used lines (step prompts, praise, "nothing is broken", the lost rescue) on a phone in a quiet room. Save them as `clip_<line_id>.m4a`.

**0.7 🤖 QA with one Claude Code session: the reality checks** (they tell you whether the plan survives)
> You are the Lead session. Read AGENTS.md. Create `scripts/spike_groq.py`, `scripts/spike_sarvam.py`, `scripts/spike_hindsight.py`, `scripts/spike_telegram.py` and a minimal `backend/pyproject.toml` (uv). Keys come from `.env` (also create `.env.example`, and a `.gitignore` that must include `.env` and `spikes/`, because the recordings are real people's voices). Each script prints a clear PASS/FAIL report:
> 1. **Groq:** one strict-JSON intent call per model in the ladder; print latency and the `x-ratelimit-*` headers.
> 2. **Sarvam:** transcribe every file in `spikes/recordings/` with Saaras in `transcribe` and `translate` modes; print both side by side, and whether "chinna" survived.
> 3. **Hindsight:** create bank `spike-amma`; turn on Memory Defense; retain 15 backdated slip events over 7 simulated days ("tapped the clock (Recents) next to the star…") with `document_id` + `timestamp`; poll until consolidation finishes (print how long); list observations with `proof_count`; create one mental model, refresh it, print its content and history; retain the text "my PIN is 4321" and report whether it was redacted; check whether stored documents and their metadata can be listed back.
> 4. **Telegram:** read the chat id with getUpdates, send a message with Approve/Decline buttons, and long-poll until a button is tapped; print the result.
> Do not build any app features yet.

**⛔ Gate 0: decide with the whole team (30 min)**
- Sarvam understood "video call chinna" in most recordings? If not, make **picture tiles** the main path and voice the bonus.
- Hindsight produced clean observations like "slips onto Recents"? If not, the chips quote Sahay's own event counts ("from Sahay's log"), and you report this to the Hindsight Slack.
- Memory Defense caught "4321"? Our own scrubber runs either way.
- Groq limits known? Is account B's quota untouched?
- Band works? Telegram buttons work?
- Write every decision in `docs/DECISIONS.md` (or a note until the repo exists).

---

### PHASE 1 — Day 1: foundation, then a walking skeleton
*Goal by tonight: one task (video call) works end to end **with taps only**: the finger points, wrong taps are corrected, the lost rescue fires, and the session is saved to memory.*

**1.1 🤖 Lead session ALONE (about 2 h): repo and contracts.** In Band, start only the Lead session (plan mode on):
> You are the **Lead** session. Read AGENTS.md fully, then docs-to-be: PLAN.md §4–9 and §14, APP_CONTENTS.md Part A, SUMMARY.md.
> 1. `git init`. Move PLAN.md, SUMMARY.md, APP_CONTENTS.md, `reports/` and `research_notes/` into `docs/planning/` (keep AGENTS.md, CLAUDE.md and BUILD_GUIDE.md at the root). Create the full folder layout from AGENTS.md §4 with placeholder files.
> 2. Write `docs/CONTRACTS.md` by expanding AGENTS.md §5: JSON Schemas for task maps, `readScreen()` output, events and guidance; the API table; the bank/tag scheme; the learner and safety defaults. Mirror them in `backend/app/contracts.py` (pydantic) and `frontend/src/contracts.ts` (TypeScript).
> 3. Draft `data/tasks/video_call.json` (Home → Phone app → star/Favourites → chinna's photo → video camera button; known slips: the Recents clock next to the star, and the voice-call button next to the camera) and `data/tasks/send_money.json` (DemoBank: Send → payee photo → amount → review → Pay → secure PIN screen). Mark risky steps.
> 4. Write `docs/DEMO_SCRIPT.md` from PLAN §14 as numbered beats, each with the expected guidance actions, and `docs/DECISIONS.md` with today's Gate 0 decisions.
> 5. Scaffold the backend (FastAPI `/api/health`, uv, pytest) and the frontend (Vite React TS + Tailwind, proxy to :8000). Add GitHub Actions: pytest + `npm run build`.
> Show me the plan before writing files. Stop when both servers start and CI is green.

**👤 PL (15 min):** read `docs/CONTRACTS.md` and `DEMO_SCRIPT.md`. Do the steps and names match what you saw in the interviews? Then commit and push to the private GitHub repo.

**1.2 Start the Phone UI session; Core runs B1 + M1.** Paste U1 into Phone UI. Paste B1, then M1, into Core (it may run them as parallel sub-agents, since they touch different folders).

🤖 **Phone UI session (U1)**
> You are the **Phone UI** session (AGENTS.md §8: you own `frontend/`). Build the simulated Android phone in `frontend/src/phone/`: a phone frame (~390×844) with Android back/home/recents bar; **Home** (big app icons: green phone, green chat bubble, DemoBank, messages; a giant mic button); **Phone app** with Favourites (star) / Recents (clock) / Keypad tabs side by side as on real phones, contact photos, a contact screen with voice-call and video-call buttons next to each other; **Video call** ringing screen. Every tappable element gets `data-sid` and every screen `data-screen`, exactly as in docs/CONTRACTS.md. Write `readScreen()`. Build `overlay/`: a spotlight that dims everything except the target box, an animated finger, a pulse ring, a subtitle bar (the English `subtitle_en`, toggled for judges; **no Telugu text on screen**), a chip row, helper buttons (repeat, slower, show me, call family, 🏠). Add a **"blur all text" QA toggle**. Send events to `/api/session/event`; for now use a local mock of the backend's guidance so you are not blocked. No text on phone screens except digits. Targets ≥ 72 px for main actions.

🤖 **Brain session (B1)**
> You are the **Brain** session (you own `backend/app/engine`, `safety`, `llm`, `speech`, `notify`, routes). Implement the **pure** step engine in `backend/app/engine/`: given (task map, session state, event, `now`) → guidance. Follow the **decision table in docs/CONTRACTS.md §10.1** row by row: next step, right tap, allowed taps, known slip → its `fix_line` (at the target, or at `recover_via` if the target is gone), skip-ahead / move-back, wrong tap on the same screen → `correct`, wrong person → `generic_wrong_person`, **lost** (anything else) → `rescue rescue_calm` then point with the task's `rescue_line` at the home base (else `call.btn.end`, else `nav.btn.back`), coming back → point again; hesitation → `offer`; celebrate at the goal. L0 only for now. Add `/api/session/start|event|end` using `FakeMemory`. Write pytest tests for every case, including the PLAN §6 lost scenario (Favourites → mis-tap → Recents → rescue).

🤖 **Memory session (M1)**
> You are the **Memory** session (you own `backend/app/memory`, `privacy`, `scripts/setup_banks.py`, replay). Using what `scripts/spike_hindsight.py` proved works: (1) `privacy/scrub.py` removes PINs/OTPs (bare 4–8 digit runs near PIN/OTP words, or any bare digit run not marked as ₹ money), phone numbers (→ contact id), account/IFSC/Aadhaar/card numbers and UPI ids, with tests proving a PIN never reaches memory. (2) A `MemoryAdapter` interface with `HindsightAdapter` and `FakeMemory`; every retain goes through `scrub()`; demo banks are read-only unless `ALLOW_DEMO_BANK_WRITES=1`. (3) `scripts/setup_banks.py`: creates the banks from docs/CONTRACTS.md §9, requests Memory Defense (Enterprise-only on Cloud, so a 400 is a warning, not a failure; `scrub()` is the real control), the 4 Promises as untagged directives, and the 4 Notebook mental models (ids with hyphens). (4) `retain_session()` (one call per session: English event lines, tags, `document_id`, sim timestamp) and `recall_for_task()` (observations → chip candidates with `proof_count` and dates). Read the official Hindsight docs pages before writing each call.

**1.3 🤖 Integrate (late afternoon): one half per session**
> Core: wire the engine to `MemoryAdapter`. Make `SAHAY_FAKE_ALL=1` run everything offline. Add `backend/tests/test_golden_demo.py` that replays DEMO_SCRIPT beats 1–2 (Day 1 video call with a slip onto Recents and a rescue) against fakes and checks the guidance actions. Update the README "How to run" section for Windows.
> Phone UI: replace the local guidance mock with the real `/api/session/start|event|end` calls (shapes in docs/CONTRACTS.md); keep the mock behind a dev flag for offline UI work.

**👤 QA (30 min):** play the video-call task as a grandmother would: tap the wrong thing on purpose, wait without tapping, use the blur toggle. Write each bug as one line ("I did X, expected Y, saw Z") and paste it into the session that owns that area.

**⛔ Gate 1 (end of Day 1):** the tap-only video call works · the finger lands on the right button · a wrong tap gets a kind correction · the Recents slip triggers the rescue · the session shows up in the scratch bank · CI is green. If you're not there, **Day 2 starts by finishing this**, not with new features.

---

### PHASE 2 — Day 2: the demo spine
*Goal by tonight: the Day 1 / Day 12 / Memory OFF switch works on pre-built memory, voice works with a fallback, the scam STOP buzzes a real phone, and it's deployed.*

**Morning, in parallel:**

🤖 **Brain (B2): help that fades**
> Brain: implement `engine/learner.py` and `engine/levels.py` exactly as docs/CONTRACTS.md §10.4 (risky money steps capped at L1, never silent): BKT-lite per kc, half-life forgetting, levels L0–L3, at most one level lost after a gap, contingent help within a session (a slip raises help for that step only), wait-before-hint per level, soft lock on risky steps (and on L0 only with `FEATURE_SOFT_LOCK_L0`), praise/celebrate rules from docs/CONTRACTS.md §10.4. The skill scoreboard is derived from session events and saved/loaded as `data/state/<bank>.json`. Memory OFF = every step at L0 with no chips. Tests: fading over 5 sessions, regression after a slip, a gap of 19 days brings back help on the fragile step only.

🤖 **Brain (B3): voice in**
> Brain: implement `POST /api/voice/intent`. WebM upload → Sarvam Saaras (`transcribe`/`codemix`, te-IN) → intent via Groq strict JSON (`intent` enum: video_call, send_money, im_lost, stop_switch, unknown; `contact_id` enum built from the elder's family list; nullable `amount`; `confidence`), with the full fallback ladder from AGENTS.md §7 (incl. rapidfuzz alias matching on Telugu + romanised + translated aliases, e.g. "little one" → chinna). Log every call (model, latency, rung used) for `/api/health`. Handle Sarvam 402 and Groq 429 explicitly. Tests use FakeSTT/FakeLLM only.

🤖 **Phone UI (U2): voice and confirmation UI**
> Phone UI: the mic button records WebM (MediaRecorder), plays a filler sound within 300 ms, calls `/api/voice/intent`, then shows **photo confirmation**: a big photo of the person/app plus ✓ / ✗. ✗ shows picture tiles (big photos of the 3–4 possible tasks/people). Play `guidance.clip_url`, else `guidance.audio_url`, else show the subtitle only; for lines played outside guidance (1930 button, Promises, consent) use `GET /api/voice/lines`. **Never build audio paths from a line_id yourself** (the backend applies the APPROVED gate and per-contact variants). Add a status bar (one dot per service: green / amber "fallback" / red) from `/api/health`, and the celebration screen (confetti + skill stars).

**Midday, in parallel:**

🤖 **Phone UI (U3): DemoBank, Messages, STOP**
> Phone UI: build **DemoBank** (fictional brand, no real bank look): home (balance, Send, Safety → Stop Switch), payees with photos, amount keypad (big digits), review screen (payee photo + amount in big digits), Pay, a **secure PIN screen** (`secure: true` → overlay shows "Sahay isn't looking" eyes-closed icon), success. Build **Messages** with an inbox and the threads returned by `POST /api/demo/scam_sms` (text, pay-link amount and masked payee come from Core's `data/scam_messages.json`; never hard-code them), with a Pay link that opens DemoBank pre-filled. Call `POST /api/safety/check` (`kind: message`) whenever a thread opens and (`kind: payment`) when `bank.review` opens from a pay link; `bank.review.pay` stays inert until `allow` or `approved` (docs/CONTRACTS.md §11). Build the full-screen **STOP** screen: red hand ✋, the spoken STOP line, `guidance.chips`, two huge buttons (the trusted person's photo, and "1930") and a small `sahay.stop.close` cross.

🤖 **Brain (B4): safety + Telegram**
> Brain: implement `safety/rules.py` exactly as docs/CONTRACTS.md §11 (R1–R6, word-boundary matching, R5 needs a request verb and no negation, the legitimate OTP SMS must not STOP, STOP is final, needs_approval only for R1∧R2, alerts need consent and are de-duplicated per thread) with keyword lists loaded from `data/safety_keywords.json` (Telugu, romanised, English; humans will extend it). Never pass message text to any LLM; STOP lines are fixed line_ids chosen by the strongest rule, with the `__<trusted_person>` variant (docs/CONTRACTS.md §1, §11); counts appear only in chip text from `safety/templates.py`. Rule chips come from `safety/templates.py` by rule id; `own` chips come from her scoreboard (`max_paid`, STOP counts per rule group: "you've never sent more than ₹2,000", "second fake-police message this month"). STOP-flagged payees are checked before any decision. Implement `notify/telegram.py`: a kind family alert ("Amma did the right thing by stopping. She's safe. Please call her.", no amount), sent asynchronously so a Telegram failure never blocks the STOP. Tests for every rule and combination, plus a test proving scam text never reaches the LLM client.

🤖 **Memory (M2): replay simulator + demo banks + Notebook snapshots** (the most important memory task)
> Memory: write `scripts/replay_simulator.py`. Personas in `data/personas/amma.json` (confuses the star and the clock; needs pauses; video calls on Sunday evenings) and `nanna.json` (masters calls fast, struggles with amounts). Per step, slip probability falls with practice and with warnings (state in the README that this is **by construction**). It drives the **real engine** with FakeLLM and a seeded RNG over 21 simulated days (~2 sessions/day). Modes: `--dry-run` (FakeMemory, writes `data/metrics/chart.json` for memory ON vs OFF: assistance per step-opportunity, wrong taps, warning hit-rate, understood-first-time, retention after a gap, **and API calls per session**) and `--build-banks --elder amma --days N` (retains each session into Hindsight with backdated `timestamp` + `document_id`, waits for consolidation, then **saves mental-model snapshots** for days 1, 3, 5, 8, 12, 21 into `data/notebook/<elder>/day_<n>.json`, and writes the scoreboard to `data/state/<bank>.json`). **Day N = the state at the start of Day N** (sessions of days 1…N−1). Amma's persona includes **one scripted fake-police STOP on Day 8**, so the Day-12 STOP can say "second fake-police message this month". Re-running must not duplicate anything. The replay always uses FakeLLM, FakeSTT and **FakeTelegram** (only Hindsight is real, in `--build-banks`); add a test that the Day-8 STOP during replay sends nothing through a real Telegram client. Amma's persona must have **no voice-handset slips on days 1–11** (Beat 3 expects exactly one warn); check it on the built `data/state/sahay-amma-day12.json`.

🤖 **Memory (M3): "Why?" chips + community memory (light)**
> Memory: at task start, recall observations for the elder (strict tags, budget low) and match them to the task's known slips → chips like "seen 5×, last Sunday" (dates from SimClock; source `own`). For a new elder with no own evidence, recall from `sahay-community` (seeded from `data/community_seed.md`, de-identified patterns only, scrubbed) → chip "other elders often slip here (simulated cohort)", source `community`. Rules in docs/CONTRACTS.md §10.2: an `own` chip whenever her scoreboard count is ≥ 1; a `community` chip only when it is 0. Add the judge **Memory panel** data (recalled items, retained lines) to every guidance response.

**Afternoon:**

👤 **EX + CL: voice pack.** When `data/voice_lines.csv` is `APPROVED`:
🤖 any session: *"Run `scripts/render_voice_pack.py` (write it if missing: the Bulbul model + speaker picked at Gate 0, only APPROVED rows, skip files that already exist, stop cleanly on HTTP 402)."*
👤 Then **listen to every mp3** and re-record or re-word any that sound wrong. This is the one step only a Telugu ear can do.

🤖 **Lead (L3): deploy + demo controls**
> Core: deploy the frontend to Vercel and the backend to Render (env vars set in their dashboards, never in the repo). Add `scripts/warmup.py` (pings `/api/health`, prints Groq rate-limit headers and Sarvam balance). Build `/api/demo/state` (Memory ON/OFF, Day, elder: switches bank ids + SimClock + scoreboard together), `/api/demo/reset` (clears everything listed in docs/CONTRACTS.md §7) and `/api/demo/scam_sms`, and write their shapes into CONTRACTS §7 first. Extend the golden test to the Day 12, Memory OFF and Scam beats, including Beat 2 then Beat 3 in one process.
> Phone UI: the judge toggles (Memory ON/OFF, Day 1 / Day 12, Amma / Nanna) calling `/api/demo/state`, and a hidden **Demo Director** panel (`?director=1` or key `D`): jump to any beat, trigger the scam SMS, reset state, and **"pretend she said…"** buttons (via `/api/voice/intent_text`) that skip the microphone if it fails on stage.

👤 **Evening, PL + QA: build the demo banks.** Run `replay_simulator.py --build-banks` for Amma (12 and 21 days) and Nanna (12 days). Check the Notebook snapshots read like real beliefs. Then **freeze those banks** (no more writes) and tag the repo: `git tag demo-ok-day2`.

**⛔ Gate 2:** the Day 1 → Day 12 → Memory OFF switch visibly changes the help · the chips show real `proof_count`/dates · saying "video call chinna" works, or the photo/tiles fallback catches it · the scam STOP plays and **a real phone buzzes** · the deployed URL works on a teammate's laptop · the golden test is green.

---

### PHASE 3 — Day 3: the memory showpieces, the team's picks, then FREEZE

**Morning (T2), in parallel:**

🤖 **Memory + Phone UI: Sahay's Notebook (feature #1, your best memory moment)**
> Memory: `GET /api/notebook/{elder_id}` returns the saved snapshots by simulated day, plus a line-level diff between consecutive days and the `based_on` sources of the latest version.
> Phone UI: a **Notebook** page in the family dashboard. Four cards (How Amma learns · Her usual slips · What she does alone · Her people and words) with a **Day 1 → Day 21 slider**. Changed lines get a highlight (green = new belief, strikethrough = dropped). A small caption: "Written by Hindsight mental models · snapshot per simulated day". It must read well when projected (big font).

🤖 **Phone UI: Amma vs Nanna (feature #5)**
> Phone UI: a "Who is using?" screen with two big face photos (this first tap also unlocks audio). The choice sets `elder_id` everywhere. Add a judge split-screen view: the same request ("video call chinna") side by side for Amma (Day 12 bank) and Nanna, showing different guidance and chips.

🤖 **Phone UI: the grandchild's voice (feature A)**
> Phone UI: a dashboard page **"Record your voice"** listing the lines from `voice_lines.csv` that have a `clip_file` slot: record (MediaRecorder), play back, save. For the demo, clips are files committed in `public/clips/` and mapped in `data/clip_map.json`. Playback priority: clip → mp3 → subtitle only. Show "Arjun's voice" vs "Sahay's voice" in the Memory panel.

🤖 **Phone UI + Lead: family dashboard + the chart**
> Family dashboard: Overview (today, skills at a glance, alerts with their Why? chips), Skills per **step** (L0–L3 bars), Usual slips, Alerts, and **Teach Sahay** (add a fact → retained to the family bank with `source:family`). A **Chart** page from `data/metrics/chart.json`: memory ON vs OFF lines, each labelled **"simulated"**, plus a placeholder series for the real pilot labelled **"real, n=…"**. A "What Sahay learned today" card after each session (shows the retain happening).

**Afternoon (T3: the team's picks), in parallel:**

🤖 **Brain + Phone UI: family approval + Stop Switch (feature D)**
> Brain: when `safety.check` returns `needs_approval` (new payee + big amount, no scam signs), create an approval, send Telegram with **Approve / Decline** buttons (amount + payee shown masked, plus Why? chips), long-poll for the tap, auto-decline after 1 hour (a demo env var can shorten this to 60 s). Approve → the payee's **opaque key** joins the in-process approved list (docs/CONTRACTS.md §11 R1); only a de-identified line ("family approved a new-payee payment") is retained, to `sahay-<elder>-live`. Decline/expiry is final for that session, payee and amount (§10.1). Also add `data/tasks/stop_switch.json` and return the `stop_switch_offer` item after a STOP (behind `FEATURE_STOP_SWITCH`).
> Phone UI: a calm "Let's ask chinna first" waiting screen with his photo and a live status. Also build the DemoBank Safety screen so "Turn on your Stop Switch" is a normal guided task (Core writes its task map), and play the `stop_switch_offer` item the backend sends after a STOP.

🤖 **Brain + Phone UI: practice mode (feature B)**
> Practice mode = the same DemoBank with `practice=true`: a big diagonal "PRACTICE" watermark, a different background colour, pretend money, nothing sent. The readiness rule (in the engine, from the scoreboard): 3 practice runs in a row done alone with no slips at payee/amount/review → "You're ready! Shall we send a real ₹10 to chinna, with me watching?" with a Why? chip. Dashboard shows Practice → Ready → Doing it for real per money task.

🤖 **Memory + Phone UI: Promises, "What Sahay remembers about me", forget, consent (feature C)**
> A **Sahay's Promises** page (big icons + pre-recorded Telugu audio for each promise) that matches the directives in Hindsight; directive citations appear only on the Promises/Notebook pages (guidance `rule` chips come only from `safety/templates.py`). **"What Sahay remembers about me"**: her people, slips and progress as photos/icons with a 🔊 that reads them. A **Forget this** button that deletes a session's document from Hindsight (scratch bank only, never the frozen demo banks), then shows the refreshed summary. **Voice consent**: "Can I tell Arjun when something looks risky?" → ✓/✗ stored with a timestamp via the Day-3 consent endpoint (docs/CONTRACTS.md §7; not on disk); family alerts check it.

**Humans, all day:**
- 👤 **EX: real pilot (H9).** 2–3 grandparents × 3 short sessions on the simulator (practice mode only). Record: right first time without help, per step. Put the numbers into `data/metrics/pilot.json` → they appear on the chart labelled "real".
- 👤 **QA: rehearsal v1** of the 90 s script with a stopwatch, using the Director panel. Note every hesitation.
- 👤 **CL: start the content** (articles, posts, video outlines). Ask the organisers' Content Guide which challenges apply.
- 👤 **PL: at 6 pm, decide what's unfinished → switch its flag off.**

**🔒 ⛔ Gate 3 = FEATURE FREEZE (end of Day 3):** all 8 demo beats run 3 times in a row on the laptop without a code change · the golden test covers all beats · everything unfinished is flagged off · `git tag demo-ok-day3`. **From now on: bug fixes, wording and polish only.**

---

### PHASE 4 — Day 4: polish, record, publish, submit

🤖 **Lead: README + "How Hindsight memory is used"** (a submission requirement)
> Lead: write the README for judges. Title: "Sahay: memory-powered digital onboarding and scam shield for people aged 60+" (no "tutor"). Sections: the problem in 4 numbers (from docs/planning, with sources) · a 90-second GIF · how to run (Windows + `SAHAY_FAKE_ALL=1`) · architecture (a mermaid diagram: phone → engine → memory / safety / voice) · **How Hindsight memory is used**: a table mapping each feature to the exact Hindsight operation (retain with tags + timestamps, recall of observations → chips, mental models → Notebook, directives → Promises, Memory Defense, the community bank, forget = delete document) · safety design (rules decide, the LLM only classifies; the invariants and the tests that prove them) · what is simulated vs real (chart, cohort, thresholds = design defaults) · limits + future plans (real-phone path, screenshot vision, more languages, Partner Insights) · built with Band (crew screenshot) · CI badge. Keep it scannable.

🤖 **Any session: bug-fix only.** For each bug: *"Bug: I did X, expected Y, saw Z. Fix it without changing behaviour elsewhere; add a test that would have caught it; run the golden test."*

🤖 **A different agent (Codex / Jules / `/code-review`): one final review**
> Review this repo against AGENTS.md section 2 (the invariants). For each invariant: is it enforced, and is there a test? List any secret in the code or git history, any dead code, and any TODO visible to judges. Report only; don't change code.

👤 **QA + all: record**
- The **demo video** (follow the organisers' length): the 90 s story, then 60–90 s of the T3 features (Approve/Decline on a real phone, practice mode → "you're ready", Promises/forget), plus a 10 s **Hindsight Cloud memory-graph** clip (Amma ↔ chinna ↔ Sunday calls) and a 10 s **Band crew** clip (task board, per-agent cost).
- A **backup recording** of the exact live flow, English subtitles burned in, cued up on the laptop.

👤 **CL + every member: content (H13)**: article, social post and video per member. AI drafts from the README; you rewrite it in your own voice. Strong angles: "memory used twice" (Hindsight in the product, Band + agents in the build), "4 non-coders shipped with a crew of AI agents", the grandparent interviews.

👤 **PL: submit (H14)**: make the repo public, check that `.env` was never committed (if a key was, **rotate it**), fill the form, add the links, and get a confirmation before the deadline.

---

### DEMO DAY — checklist (QA owns it)

**10 minutes before**
- [ ] `uv run --project backend python scripts/warmup.py`: everything green · Groq **demo account (B)** in `.env` · Sarvam balance OK (no 402)
- [ ] Run the demo **from the laptop (localhost)**, deployed URL open in a second tab for judges
- [ ] Wired headset in, Chrome mic permission granted, volume up, Telegram phone unlocked and on loud
- [ ] Demo banks frozen (`ALLOW_DEMO_BANK_WRITES` unset), Director panel tested, English subtitles ON
- [ ] Backup video cued; hotspot ready

**If something breaks on stage**
| Failure | Say this | Do this |
|---|---|---|
| Mic / speech | "She can also just tap the picture" | Picture tiles, or Director → "pretend she said…" |
| Groq down / 429 | (nothing) | The ladder falls back to keywords; the status bar shows amber, so point at it: "it degrades gracefully" |
| Sarvam TTS fails | (nothing) | Pre-rendered mp3s play anyway |
| Hindsight slow | "Memory is pre-built for each day of the story" | Cached scoreboard + snapshots; badge "memory offline" |
| Telegram doesn't buzz | "Here's what Arjun receives" | Show a screenshot or the backup clip |
| Everything | "Let me show you the recording of this exact flow" | Backup video |

---

### Submission checklist (from the PDF)
- [ ] GitHub repo with clean, documented code · CI badge green
- [ ] Demo video · live demo · backup recording
- [ ] **"How Hindsight memory is used"** in the README and in the pitch
- [ ] **Every member:** article + social post + video (per the Content Guide)
- [ ] Built with **Hindsight** ✓ · **Band AI Desktop** visibly used (screenshots of the room, task board, audit trail)
- [ ] Simulated data and assumptions labelled · no real bank logos · no real personal data

---

## Part 5 — New ideas from this review (none are in the planning docs yet)

Ranked by value per hour. Items 1–4 are already in the steps above; 5–10 are optional.

| # | Idea | Why it wins | Cost |
|---|---|---|---|
| 1 | **Demo Director panel + "pretend she said…"**: hidden controls to jump between beats, trigger the scam, reset, and skip the mic | Turns a fragile live demo into a reliable one. The #1 cause of lost points is a demo that breaks | 2–3 h (Step L3) |
| 2 | **"Blur all text" mode**: one toggle blurs every word on the phone | QA can truly test "as if you cannot read", and it makes a striking 5-second video moment: "we tested Sahay with every word blurred" | 30 min |
| 3 | **Golden demo test**: the 90 s script replayed as an automated test | With 3 AI sessions editing at once, this is what stops one of them breaking the demo at 2 am | 1–2 h |
| 4 | **"Sahay isn't looking" on the PIN screen**: Sahay closes its eyes on secure screens, as a real phone's secure screen forces | A 3-second privacy proof that beats any slide about privacy | 30 min |
| 5 | **"API calls per session" line on the chart**: memory ON uses fewer voice and LLM calls as help fades | Turns the pitch claim "memory lowers our cost per user" into a measured number | 1 h (the replay already counts calls) |
| 6 | **"What Sahay sees" side panel**: the live `readScreen()` button list, like TalkBack | Makes the core mechanism ("reads any screen") visible, and shows judges it's an accessibility-tree approach, not screenshots | 1 h |
| 7 | **"What I learned today" card** after each session: the 1–3 lines just retained | Judges see memory being written, not only read | 1 h |
| 8 | **STOP → "Shall we switch on your Stop Switch now?"** | Links the scam beat to the RBI 2027 story in one sentence, using features you are already building | 30 min |
| 9 | **Unseen-app mode with an enum of on-screen ids → "learned app map"**: the first time, the LLM picks only from buttons that exist ("I'm not sure, let's try this one"); after success the path is saved, so the next visit needs no LLM | Resolves the PLAN §4 vs §11 contradiction, shows the *agent* learning (not just Amma), and is very hard for the LLM to get dangerously wrong | ½ day (T4) |
| 10 | **Warm handoff card** for the bank's helpline when Sahay can't solve something: what she tried, where she got stuck, her language | Answers "chatbots just move the queue" and is pure business value | 2 h (T4) |

---

## If you're behind / if you're ahead

**Behind at Gate 2 (end of Day 2)? Cut in this order** (each cut has a flag; nothing gets deleted):
1. Unseen-app mode, Partner Insights, real-phone path (T4): gone.
2. Features 6, 7, 8 (rusty, her-words dictionary, reflect lesson plan): gone, as the team already agreed.
3. Practice mode becomes a single screen with the watermark + the "you're ready" message from one pre-built bank.
4. Approve/Decline becomes the scam alert only (no approval loop).
5. Community memory stays "light": a seeded bank and one chip.
**Never cut:** Day 1 → Day 12 → Memory OFF, Why? chips, the Notebook slider, Amma vs Nanna, the scam STOP + buzz, the backup video.

**Ahead after Gate 3?** Don't add features. Spend the time on: another real pilot session, a better demo video, the articles, and rehearsing Q&A (PLAN §15 objections table). Polish beats breadth.

---

## Everything in order (one-screen summary)

| When | 👤 Humans | 🤖 AI |
|---|---|---|
| **Day 0 (now)** | Ask the organisers · accounts + keys (2 Groq orgs!) · install Band · interviews + 10–20 recordings · voice lines (native check) · grandchild clips | Reality-check spikes (if allowed) → **Gate 0** decisions |
| **Day 1** | Review contracts · click-test · report bugs as "did / expected / saw" | Core: repo + contracts (done) → Phone UI + Core (B1, M1) in parallel → integrate → **Gate 1** |
| **Day 2** | Approve voice lines → listen to every mp3 · screenshots · build + freeze demo banks (evening) | Levels, voice, DemoBank + Messages + STOP, safety + Telegram, replay + snapshots, chips + community, deploy, Director → **Gate 2** |
| **Day 3** | Real pilot · rehearsal v1 · content starts · 6 pm flag decisions | Notebook, Nanna, grandchild voice, dashboard + chart → Approve/Decline, practice, Promises → **🔒 FREEZE** |
| **Day 4** | Record video + backup · every member's content · submit | README + Hindsight table · bug fixes only · final review by a different agent |

