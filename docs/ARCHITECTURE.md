# Sahay backend + frontend architecture (internal interfaces)

> Owner: Core. Companion to `docs/CONTRACTS.md` (the wire format, which always wins). This file
> fixes the **internal** module boundaries so parallel agents build pieces that fit together.
> If you must change an interface below, update this file in the same change and say so.

## 0. Already built (foundation, do not rewrite; extend only if needed and tell Core)
| Module | What it gives you |
|---|---|
| `app/config.py` | `get_settings()` (flags, keys, `sarvam_stt_mode`, `sarvam_tts_model/speaker`, `whisper_model`, `approval_timeout_s`), `SimClock`, `IST` |
| `app/contracts.py` | every wire model (pydantic). Mirrors: `frontend/src/contracts.ts`, `docs/schemas/` (`scripts/export_schemas.py`) |
| `app/data.py` | cached loaders: `load_task(s)`, `load_family()` (`Family.elder()`, `.contact()`, `.trusted_payees`, `.approval_threshold`, `Contact.all_aliases()`), `load_voice_lines()`, `load_clip_map()`, `load_safety_keywords()`, `load_scam_messages()`, `load_community_seed()`, `community_kcs()`, `clear_caches()`; paths `STATE_DIR`, `NOTEBOOK_DIR`, `METRICS_DIR` |
| `app/lines.py` | `LineBook.load(clips_enabled)`: `.resolve(line, contact)` (variant `X__c`), `.guidance(action, line_id, variant_for=, hint_level=, wait_ms_before_hint=, **fields) -> Guidance` (fills audio_url only for APPROVED rows, clip_url only with a clip map entry + FEATURE_CLIPS, subtitle_en), `.resolved_line()` |
| `app/engine/learner.py` | `Scoreboard` (+ `to_dict/from_dict/copy`), `KcState`, `CountStat`, `effective()`, `apply_success/slip/stop/payment`, `finish_session`, `record_practice`, `record_real_task`, `stop_group(rules)` (authority > secret > install) |
| `app/engine/levels.py` | `level_for`, `step_level(kc_state, now, risky=)` (gap drops ≤ 1 level, risky capped L1), `wait_for(level)`, `line_for(step, level)`, `PRACTICE_READY_STREAK = 3` |
| `app/engine/types.py` | `ChipBook`, `PaymentCheck`, `GateResult`, `EngineRecord`, `EventLine`, `EngineResult` |
| `app/memory/banks.py` | bank ids (`demo_bank_for(elder, day)`, `live_bank_id`, `family_bank_id`, `COMMUNITY_BANK`), `is_demo_bank`, `assert_writable()` (invariant 7) |
| `app/memory/scoreboard_store.py` | `load_scoreboard(bank_id, elder_id)` / `save_scoreboard()` for `data/state/<bank>.json` |
| `app/health.py` | `HEALTH.report(service, state, rung=, detail=, latency_ms=)`, `HEALTH.snapshot(settings)` |
| `frontend/src/api.ts` | typed `api.*` client for every route |

## 1. Engine (`app/engine/`, pure, no I/O, `now` passed in)
- `steps.py`
  - `SessionState` (dataclass): session_id, elder_id, elder_display, trusted_person, task (TaskMap), contact_id, payee_masked, amount, memory, day, practice, `scoreboard` (the **frozen** copy at start; a fresh `Scoreboard` when memory is off), `chipbook`, plan levels per step, current step index, per-step rung offset (contingent help), per-step flags (slipped, rescued, corrected, offered, hint_shown), session flags (any correct/rescue/accepted offer, any L0/L1 line played), previous screen id, pending slip timing, `lines: list[EventLine]`, `done`, `stopped`, `approval` view (set by the runtime before each event: `GateResult | None`), last items (for `repeat`).
  - `EngineConfig` (dataclass): `lines: LineBook`, `soft_lock_l0`, `stop_switch_enabled` (append `offer stop_switch_offer` after a stop), `elder_display`.
  - `start_session(task, *, session_id, elder_id, contact_id, payee_masked, amount, memory, day, practice, now, scoreboard, chipbook, config) -> tuple[SessionState, list[Guidance], list[PlannedStep]]`
  - `handle_event(state, event: SessionEvent, *, now, config) -> EngineResult` — implements CONTRACTS §10.1 rows 1-9 (first match wins), the special steps, §10.2 warn/chips, §10.3 hesitation/helpers, §10.4 praise/celebrate/soft lock. When `review_pay` becomes current it returns `pending_check` (and no point yet).
  - `resolve_check(state, gate: GateResult, *, now, config) -> EngineResult` — stop → `[stop <line>__trusted, chips]` (+ offer if stop_switch); needs_approval → `[ask_family approval_ask_family*, approval_id]`; declined/expired → `[ask_family approval_declined*]`; approved → `[praise approval_approved*, point @bank.review.pay]`; allow → the normal point/warn.
  - `progress(state) -> SessionProgress`; `finish(state, outcome) -> list[EventLine]` (finalises pending slip lines).
- `scoring.py`: `apply_records(sb, records, *, now)` (success/slip/stop/payment → learner functions) and `close_session(sb, state, outcome, *, now)` (finish_session, practice streak: clean = no slip at choose_payee/enter_amount/review_pay and no correct/rescue; `record_real_task` when a real send_money completes). Used by the runtime (live scoreboard) and by the replay.
- `events.py`: the English event-line templates (exact wording below), tags.
- Chips rule in the engine: on the `point`/`warn`/`correct` item of a step, attach `chipbook.own[(kc, el)]` for each of the step's known slips that has one, plus `chipbook.community[kc]` if present. Warn = the frozen scoreboard's `slip_count(kc, el) >= 1` for one of the step's known slips.

### Event lines (English; scrubbed again before retain)
- success: `"{E} (task {T}, app {A}) completed step {S} {alone|after a hint|after help}; hint level {H}."`
- slip: `"{E} (task {T}, app {A}) tapped {label_en} at step {S}; rescued after {N} s; hint level {H}."` (N = seconds from the slip to her next correct tap on that step; if she never got back: `"; not back on track when the session ended"`). Wrong person: label `"a different person's photo"`.
- lost: `"{E} (task {T}, app {A}) was lost on the {screen} screen at step {S}; Sahay pointed her back to {target}; hint level {H}."`
- stop: `"{E} stopped before paying after a {fake-police|secret-code request|install request} message (rules R3, R4)."`
- approval: `"Family approved a new-payee payment."` / `"Family declined a new-payee payment."`
- payment: `"{E} sent ₹{amount} to {contact_id|a new payee} with DemoBank."`
- Practice sessions: every line gets the suffix `" (practice, pretend money)"` and the tag `event:practice`.
Tags per line: `event:<kind>`, plus `kc:<kc>` when there is one (the memory gateway adds `elder:`, `app:`, `task:`, `source:observed`).

## 2. Safety (`app/safety/`, pure) + notify (`app/notify/`)
- `rules.py`: `SafetyInput(kind, payee_contact_id, payee_key, amount, message_text, usual_max_payment, approval_threshold, trusted_payees, approved_payee_keys, stop_flagged_payee_keys)` → `evaluate(inp, keywords) -> SafetyResult(decision, rules_fired, stop_group, flagged_by_registry)`; `payee_key(elder_id, contact_id, payee_masked) -> str` (opaque hash, never the number); matching helpers. CONTRACTS §11 exactly.
- `templates.py`: `rule_chips(rules) -> list[Chip]`, `own_safety_chips(scoreboard, group, *, now) -> list[Chip]` (max_paid "You've never sent more than ₹2,000", "Second fake-police message this month"), `stop_line(group)`, `alert_text(elder_display)` (no amount, no message text), `approval_text(elder_display, amount, payee_masked, chips)`, `decision_text(...)`.
- `notify/telegram.py`: `Notifier` protocol: `async send_alert(text) -> bool`, `async send_approval(approval_id, text) -> bool`, `async mark_decided(approval_id, status) -> None`, `start_polling(on_decision)` / `stop()`. `TelegramNotifier` (httpx, long polling `getUpdates`, callback data `approve:<id>` / `decline:<id>`, `answerCallbackQuery`, edits the message) and `FakeTelegram` (records `sent: list[dict]`, `tap(approval_id, "approve"|"decline")`). Sends never raise into the caller (a Telegram failure never blocks a STOP); they report to `HEALTH`.

## 3. Memory (`app/memory/`, `app/privacy/`)
- `privacy/scrub.py`: `scrub(text) -> str`, `scrub_item(obj)` (every string inside dicts/lists). PINs/OTPs, phone numbers, account/IFSC/Aadhaar/card numbers, UPI ids. Keeps ₹/Rs money amounts and small numbers in event lines ("9 s", "hint level 1").
- `adapter.py`: `RetainItem` (content, timestamp, context, metadata, tags, entities, observation_scopes), `MemoryAdapter` protocol: `recall(bank_id, query, *, tags, tags_match, query_timestamp, budget="low", types=("observation",)) -> list[RecalledItem]`, `retain(bank_id, items, *, document_id) -> int`, `delete_document(bank_id, document_id) -> bool`, `delete_bank_memories(bank_id) -> bool`, `ensure_bank(bank_id)`.
- `fake_memory.py`: `FakeMemory` (in-process; recall on a demo bank returns observations derived from its cached scoreboard; on `sahay-community` the seed lines; on the live bank the retained lines, filtered by tags and simulated day). Counts calls.
- `hindsight_adapter.py`: `HindsightAdapter` on `hindsight_client.Hindsight` (async methods `arecall`, `aretain_batch`, `documents.delete_document`, ...). Timeouts; errors → raise `MemoryUnavailable`.
- `gateway.py`: `MemoryGateway(adapter, settings)`: the ONLY path the app uses. `async task_start_recall(elder_id, banks, *, task, now) -> RecallBundle(items, calls, source)` (≤ 1 recall per bank, in parallel, strict elder tag; community bank by `app:` / `kc:` tags; live-bank results filtered to the same simulated day), `async retain_session(elder_id, bank_id, lines, *, session_id, task, app, now, practice) -> RetainOutcome` (scrub every field, `assert_writable`, tags, observation_scopes, `document_id=session-<id>`), `async retain_fact(...)`, `async forget_session(bank_id, session_id)`, `async forget_bank(bank_id)` (live only). Hindsight failure → `source="cache"` and no exception to the caller.
- `chips.py`: `build_chipbook(task, scoreboard, *, recalled, now, newcomer, community_enabled) -> ChipBook`; `relative_day(d, now) -> str` ("today", "yesterday", "last Sunday", "on 29 Nov").
- `notebook.py`: `load_notebook(elder_id) -> NotebookResponse` from `data/notebook/<elder>/day_<n>.json` with line-level diffs between consecutive days; `template_snapshot(elder_id, scoreboard, *, day, clock) -> NotebookDay` (deterministic English beliefs from a scoreboard; used when Hindsight mental models are not built yet, `based_on = ["scoreboard (simulated template)"]`).

## 4. Voice (`app/llm/`, `app/speech/`)
- `llm/intent.py`: `GroqIntentClient(settings, http)`: `async classify(model, transcript, contacts) -> LlmIntent` (strict JSON, CONTRACTS §8), errors `GroqRateLimited(retry_after)`, `GroqUnavailable`.
- `llm/fake.py`: `FakeLLM` (keyword rules; `calls` counter: the scam tests assert it stays 0).
- `llm/ladder.py`: `IntentLadder(llm, settings)`: `async understand(transcript, elder_id) -> IntentOutcome(intent, contact_id, amount, confidence, path_used)`: models in order → rapidfuzz alias match on `Contact.all_aliases()` + task keywords → `unknown`. Cache by transcript hash; `stop_switch` → `unknown` while the flag is off; `"none"` → None.
- `speech/stt_sarvam.py`, `speech/stt_whisper.py`, `speech/fake.py` (`FakeSTT`: bytes `b"text:<words>"` → transcript), `speech/ladder.py`: `SpeechLadder.transcribe(audio, mime) -> (transcript | None, path_used)` (Sarvam → Whisper `language="te"` → None = picture tiles). 402 = credits empty.
- `voice/confirm.py` (optional location): build the `confirm_intent` guidance for an intent (photo of the contact, `confirm_video_call__chinna`, `confirm_send_money`, `confirm_stop_switch`, `confirm_not_understood` for tiles, `rescue_take_me_back` with `navigate_to: home.main` for `im_lost`).

## 5. Runtime + routes (`app/runtime.py`, `app/main.py`)
`Runtime` (one per process, `get_runtime()`; `SAHAY_FAKE_ALL=1` ⇒ FakeMemory, FakeLLM, FakeSTT, FakeTelegram) holds the services and all in-process state: sessions, live scoreboards per (elder, day) (seeded from the day's cached demo scoreboard), approvals, alert de-dup keys, STOP-flagged payee keys, approved payee keys, alerts list, consent overrides, demo state, live-session registry (for "What Sahay remembers" / forget). Routes in `main.py` stay thin.
Session flow: start → bank ids → recalls (memory on) → frozen scoreboard = live scoreboard copy → `build_chipbook` → `engine.start_session`. Event → set `state.approval` → `handle_event` → if `pending_check`: run safety (rules + chips + approval/alert) → `resolve_check` → apply records to the live scoreboard → trace. End → `engine.finish` → `close_session` → `gateway.retain_session` (memory on) → `SessionEndResponse` (+ `next` practice offer).

## 6. Scripts
- `replay_simulator.py`: personas `data/personas/amma.json`, `nanna.json`; drives the **real engine** (FakeLLM/FakeSTT/FakeTelegram, seeded RNG); `--dry-run` writes `data/metrics/chart.json`, `data/state/<bank>.json` and template Notebook snapshots `data/notebook/<elder>/day_<n>.json`; `--build-banks` additionally retains to Hindsight (backdated, `document_id`), waits for consolidation and snapshots the real mental models.
- `setup_banks.py`, `render_voice_pack.py`, `warmup.py`.

## 7. Frontend (`frontend/src/`)
- `store.ts` (zustand): elder, day, memory, flags, current screen snapshot, session id, guidance queue + playing item, last memory_trace, chips, stop/ask_family state, inbox, judge toggles (subtitles, blur).
- `phone/`: `PhoneShell` (390×844 frame + Android bar), apps (`Home`, `PhoneApp`, `CallScreen`, `DemoBank`, `Messages`, `Chat`), `readScreen.ts` (walks `[data-sid]` inside the current `[data-screen]`, bbox relative to the frame, `secure` on `bank.pin`).
- `overlay/`: `Spotlight`, `Finger`, `Subtitles`, `Chips`, `HelperButtons`, `StopScreen`, `ConfirmIntent`, `PictureTiles`, `AskFamily`, `Celebrate`, `BlindEyes`.
- `session/`: the controller that turns taps into `SessionEvent`s, plays guidance items in order (clip → mp3 → subtitle), handles waits/hesitation (8 s), soft lock, take-me-back navigation, safety checks on message/paylink screens, approval polling.
- `dashboard/`: Overview, Notebook (slider + diff), Skills, Alerts, TeachSahay, RecordVoice, Practice, Promises, Remembers (forget + consent), Chart.
- `judge/`: MemoryPanel, Toggles, StatusBar, DemoDirector, ScreenAsSahayReadsIt.
