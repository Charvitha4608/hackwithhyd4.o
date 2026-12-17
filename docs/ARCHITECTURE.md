# Sahay backend + frontend architecture (internal interfaces, as built)

> Owner: Core. Companion to `docs/CONTRACTS.md` (the wire format, which always wins). This file
> describes the **internal** module boundaries as they are in the code on 17 Dec 2026.
> If you change an interface below, update this file in the same change and say so.

Contents: [0 Foundation](#0-foundation) · [1 Engine](#1-engine-appengine-pure-no-io-now-passed-in) · [2 Safety + notify](#2-safety-appsafety-pure--notify-appnotify) · [3 Memory](#3-memory-appmemory-appprivacy) · [4 Voice](#4-voice-appllm-appspeech-appvoice) · [5 Runtime + routes](#5-runtime--routes-appruntime-appmainpy) · [6 Simulation](#6-simulation-appsim) · [7 Scripts](#7-scripts) · [8 Frontend](#8-frontend-frontendsrc) · [9 One tap, end to end](#9-data-flow-of-one-tap) · [10 Invariants](#10-where-each-invariant-is-enforced-and-its-test)

## 0. Foundation
| Module | What it gives you |
|---|---|
| `app/config.py` | `get_settings()` (flags, keys, `sarvam_stt_mode`, `sarvam_tts_model/speaker`, `whisper_model`, `approval_timeout_s`), `SimClock`, `IST`, `FEATURE_DEFAULTS` |
| `app/contracts.py` | every wire model (pydantic). Mirrors: `frontend/src/contracts.ts`, `docs/schemas/` (`scripts/export_schemas.py`; CI runs `--check`) |
| `app/data.py` | cached loaders: `load_task(s)`, `load_family()` (`Family.elder()`, `.contact()`, `.trusted_payees`, `.approval_threshold`, `Contact.all_aliases()`), `load_voice_lines()`, `load_clip_map()`, `load_safety_keywords()`, `load_scam_messages()`, `load_community_seed()`, `community_kcs()`, `clear_caches()`; paths `STATE_DIR`, `NOTEBOOK_DIR`, `METRICS_DIR` |
| `app/lines.py` | `LineBook.load(clips_enabled)`: `.resolve(line, contact)` (variant `X__c`), `.guidance(action, line_id, variant_for=, hint_level=, wait_ms_before_hint=, **fields) -> Guidance` (fills `audio_url` only for APPROVED rows, `clip_url` only with a clip map entry + `FEATURE_CLIPS`, `subtitle_en`), `.resolved_line()` |
| `app/health.py` | `HEALTH.report(service, state, rung=, detail=, latency_ms=)`, `HEALTH.snapshot(settings)`; services `groq`, `sarvam`, `whisper`, `hindsight`, `telegram` |
| `frontend/src/api.ts` | typed `api.*` client for every route |

## 1. Engine (`app/engine/`, pure, no I/O, `now` passed in)
- `learner.py`: `Scoreboard` (+ `to_dict/from_dict/copy`), `KcState`, `CountStat`, `effective()`, `apply_success/slip/stop/payment`, `finish_session`, `record_practice`, `record_real_task`, `stop_group(rules)` (authority > secret > install). Half-life clamped to [0.25, 512] days.
- `levels.py`: `level_for`, `step_level(kc_state, now, risky=)` (a gap drops at most one level, risky capped at L1), `wait_for(level)`, `line_for(step, level)`, `PRACTICE_READY_STREAK = 3`.
- `types.py`: `ChipBook`, `PaymentCheck`, `GateResult`, `EngineRecord`, `EventLine`, `EngineResult`.
- `steps.py`
  - `SessionState`: the session's task, contact, payee, amount, memory, day, practice, the **frozen** scoreboard copy (a fresh `Scoreboard` when memory is off), the `chipbook`, plan levels, current step, per-step rung offsets (contingent help) and flags, the previous screen, pending slip timing, `lines: list[EventLine]`, `done`, `stopped`, the approval view (`GateResult | None`, set by the runtime before each event), last items (for `repeat`).
  - `start_session(task, *, ...) -> (SessionState, list[Guidance], list[PlannedStep])`
  - `handle_event(state, event, *, now, config) -> EngineResult`: CONTRACTS §10.1 rows 1–9 (first match wins), the special steps, §10.2 warn/chips, §10.3 hesitation/helpers, §10.4 praise/celebrate/soft lock. When `review_pay` becomes current it returns `pending_check` and no point yet.
  - `resolve_check(state, gate, *, now, config) -> EngineResult`: stop → `[stop …]` (+ `offer stop_switch_offer` if the flag is on); needs_approval → `[ask_family approval_ask_family*]`; declined/expired → `[ask_family approval_declined*]`; approved → `[praise approval_approved*, point @bank.review.pay]`; allow → the normal point/warn. Every `ask_family` item carries `approval_id`.
  - `progress(state)`, `finish(state, outcome) -> list[EventLine]` (finalises pending slip lines).
- `scoring.py`: `apply_records(sb, records, *, now)` and `close_session(sb, state, outcome, *, now)` (practice streak; `record_real_task` when a real send_money completes). Used by the runtime (live scoreboard) and the replay.
- `events.py`: the English event-line templates and tags.

### Event lines (English; scrubbed again before retain)
- success: `"{E} (task {T}, app {A}) completed step {S} {alone|after a hint|after help}; hint level {H}."`
- slip: `"{E} (task {T}, app {A}) tapped {label_en} at step {S}; rescued after {N} s; hint level {H}."` (or `"; not back on track when the session ended"`). Wrong person: `"a different person's photo"`.
- lost: `"{E} (task {T}, app {A}) was lost on the {screen} screen at step {S}; Sahay pointed her back to {target}; hint level {H}."`
- stop: `"{E} stopped before paying after a {fake-police|secret-code request|install request} message (rules R3, R4)."`
- approval: `"Family approved a new-payee payment."` / `"Family declined a new-payee payment."`
- payment: `"{E} sent ₹{amount} to {contact_id|a new payee} with DemoBank."` (amounts are kept on purpose: they feed the "never sent more than" chip; invariant 4 does not list amounts).
- Practice: suffix `" (practice, pretend money)"` and tag `event:practice`.
Tags per line: `event:<kind>` plus `kc:<kc>`; the gateway adds `elder:`, `app:`, `task:`, `source:observed`.

## 2. Safety (`app/safety/`, pure) + notify (`app/notify/`)
- `rules.py`: `SafetyInput(...)` → `evaluate(inp, keywords) -> SafetyResult(decision, rules_fired, stop_group, flagged_by_registry)`; `payee_key(elder_id, contact_id, payee_masked)` (opaque hash, never the number). STOP-flagged payee keys are checked before every rule. `message_text` is `repr=False` and never stored on a result.
- `templates.py`: `rule_chips(rules)`, `own_safety_chips(scoreboard, group, *, now)`, `stop_line(group)`, `alert_text(elder_display, pronoun=)` (no amount, no message text), `approval_text(...)`, `decision_text(...)`.
- `notify/telegram.py`: `Notifier` protocol (`enabled`, `send_alert`, `send_approval`, `mark_decided`, `start_polling(on_decision)`, `stop`). `TelegramNotifier` (httpx, long polling `getUpdates`, callback data `approve:<id>` / `decline:<id>`, only taps from the family chat count, `editMessageReplyMarkup` clears the buttons) and `FakeTelegram` (`sent`, `tap`/`atap`). Sends never raise; they report to `HEALTH`.

## 3. Memory (`app/memory/`, `app/privacy/`)
- `privacy/scrub.py`: `scrub(text)`, `scrub_item(obj)` (every string inside dicts/lists): PINs/OTPs, phone, account, IFSC, Aadhaar, card numbers, UPI ids, any bare run of 4+ digits not marked as money. Keeps ₹/Rs amounts and the small numbers in event lines.
- `adapter.py`: `RetainItem`, `RecalledItem`, `MemoryAdapter` protocol (`recall`, `retain(bank_id, items, *, document_id)`, `delete_document`, `delete_bank_memories`, `ensure_bank`), `MemoryUnavailable`.
- `fake_memory.py`: `FakeMemory` (in-process; a demo bank answers from its cached scoreboard, `sahay-community` from the seed lines, the live bank from retained lines). Counts calls.
- `hindsight_adapter.py`: `HindsightAdapter` on `hindsight_client.Hindsight` (async). `configured` is false without a key. `event_date(result)` = `occurred_start`, else `occurred_end` (never `mentioned_at`, which Hindsight documents as the save time; a naive ISO date is read as UTC). Errors and timeouts → `MemoryUnavailable`.
- `banks.py`: `demo_bank_for(elder, day)`, `live_bank_id`, `family_bank_id`, `COMMUNITY_BANK`, `is_demo_bank`, `assert_writable()` (invariant 7).
- `scoreboard_store.py`: `load_scoreboard(bank_id, elder_id)` / `save_scoreboard()` for `data/state/<bank>.json`.
- `gateway.py`: `MemoryGateway(adapter, settings)`, **the only memory path the app uses**. It never raises to the caller (failure → `source: "cache"`, `written: false`).
  - `recall_banks(elder_id, banks, *, app, query, community_query, now, memory, scope)`: at most one recall per bank, in parallel, observations only, budget `low`, strict `elder:` tag (community: `app:` tag, `any`). Live-bank results pass the day filter (`_keep_live_item`: dated → same simulated day only; undated → kept unless the text is a line this process saved only on other days). `task_start_recall(..., session_id=)` and `safety_recall(..., scope=)` wrap it with fixed queries (never message text).
  - **No-feedback-loop guard (as fixed on 17 Dec):** `_handed_out[scope]` keeps the texts each recall handed out from demo/family/community banks. `retain_session` drops lines identical to `handed_out(session_id)` (its own scope + the unscoped bucket filled by `/safety/check` recalls), then deletes that scope. Texts from the elder's own live bank are never added (they are our earlier event lines), so repeated identical sessions are still saved. At most 256 scopes are kept; the unscoped bucket is never evicted.
  - **No key:** `configured` false → every method returns at once with 0 adapter calls (`source: "cache"`, reason `NOT_CONFIGURED_REASON`); `/health` keeps Hindsight `off`.
  - `retain_session(elder_id, bank_id, lines, *, session_id, task, app, now, practice, memory) -> RetainOutcome`: scrub every field, `assert_writable`, tags, `observation_scopes`, `timestamp` = SimClock now (+1 s per item), `document_id = session-<id>`. Also `retain_fact`, `record_approval_outcome`, `remembered_sessions`, `forget_session`, `forget_bank` (live banks only), `reset`.
- `chips.py`: `build_chipbook(task, scoreboard, *, recalled, now, newcomer, community_enabled)`; `relative_day(d, now)` ("last Sunday").
- `notebook.py`: `load_notebook(elder_id)` (line diffs between consecutive days) and `template_snapshot(...)` (deterministic English beliefs from a scoreboard, `based_on = ["scoreboard (simulated template)"]`).

## 4. Voice (`app/llm/`, `app/speech/`, `app/voice/`)
- `llm/intent.py`: `GroqIntentClient`: `classify(model, transcript, contacts) -> LlmIntent` (strict JSON, CONTRACTS §8); errors `GroqRateLimited(retry_after)`, `GroqUnavailable`. The transcript is the only variable text in the prompt.
- `llm/fake.py`: `FakeLLM` (keyword rules; `calls` list, which the scam tests assert stays empty).
- `llm/keywords.py` + `llm/ladder.py`: `IntentLadder.understand(transcript, elder_id) -> IntentOutcome`: Groq models in order → rapidfuzz alias/keyword match → `unknown` (picture tiles). Cache by transcript hash (model answers only); `stop_switch` → `unknown` while the flag is off.
- `speech/base.py` (`MAX_AUDIO_BYTES` = 2 MiB, `MAX_AUDIO_SECONDS` = 30, `check_length`), `speech/stt_sarvam.py` (`is_credits_empty(status, code)`: 402, or `insufficient_quota_error` / `seat_budget_exhausted_error` on any status), `speech/stt_whisper.py`, `speech/fake.py` (`FakeSTT`: `b"text:<words>"`), `speech/ladder.py` (`SpeechLadder.transcribe(audio, mime) -> (transcript | None, path_used)`: Sarvam → Whisper `language="te"` → None = tiles; credits empty cools Sarvam down for 10 min).
- `voice/confirm.py`: the `confirm_intent` item for an intent (photo, `confirm_video_call__chinna`, `confirm_send_money`, `confirm_stop_switch`, `confirm_not_understood`, `rescue_take_me_back` with `navigate_to: home.main` for `im_lost`).

## 5. Runtime + routes (`app/runtime/`, `app/main.py`)
`app/runtime/` is a **package of mixins** (not one `runtime.py`), so each file stays readable and `main.py` stays thin:

| File | What it holds |
|---|---|
| `__init__.py` | `Runtime` (`VoiceMixin` → `ViewsMixin` → `SessionsMixin` → `SafetyMixin` → `RuntimeBase`), `get_runtime()` (one per process), `reset_runtime(*, state_dir, notebook_dir, metrics_dir, wall_clock)` (tests), `drop_runtime()`, `peek_demo()` (for `/health`, builds no services) |
| `core.py` | `RuntimeBase`: services built once (`SAHAY_FAKE_ALL=1` → FakeMemory, FakeLLM, FakeSTT, FakeTelegram); settings, flags, `APPROVAL_TIMEOUT_S` and the SimClock read from `get_settings()` on every use. In-process state: `sessions`, `live_scoreboards[(elder, day)]` (seeded from that day's cached demo scoreboard), `checks`, `approvals`, `approval_by_key`, `alerted`, `stop_scopes`, `stop_flagged`, `approved_payees`, `alerts`, `consent_overrides`, the demo selection. `demo_state`, `set_demo_state`, `reset()` (keeps the selection; `CLEARED_STORES` names), `spawn(coro, label)` (background tasks), `drain()`, `start()` (Telegram polling), `aclose()` |
| `records.py` | `DemoSelection`, `LiveSession`, `CheckRecord`, `ApprovalRecord` (no message text, no unmasked number); errors `RuntimeProblem` → `NotFound` 404, `Conflict` 409, `Invalid` 422 (mapped to `{"detail": ...}` in `main.py`) |
| `sessions.py` | `session_start` (validate → banks → recalls with `session_id` scope → frozen copy of the live scoreboard → chips → `engine.start_session`), `session_event`, `session_end` (idempotent; `abandoned` with no tap writes nothing; one retain; `next` = practice offer) |
| `safety_flow.py` | `run_safety(...)`: the one pipeline shared by the engine's `review_pay` gate and `POST /safety/check` (rules → chips → STOP registry / approval / alert / retain). One STOP per scam scope; approvals final per (elder, scope, payee key, amount); lazy wall-clock `expire_if_due`; `approval_request`, `approval_status`, `on_decision` (an Approve for a payee flagged after the request → declined) |
| `views.py` | dashboard, memory summary, forget, consent, Teach Sahay facts, Notebook (template fallback), chart (+ `pilot.json` merge, `_pilot_values`), scam SMS |
| `voice_flow.py` | `voice_intent_text`, `voice_intent_audio`, `voice_lines`, `clip_slots` |
| `multipart.py` | `parse_form(body, content_type)`: a stdlib (`email` parser) multipart reader, because `python-multipart` is not approved. `main.py` caps the body at `MAX_AUDIO_BYTES` + 64 KiB and answers **413** above it (checked on `Content-Length` and on the bytes read), **422** on a malformed form |

Background tasks (`spawn`): Telegram sends, `mark_decided`, the out-of-session STOP retain and approval memory lines. A STOP never waits on Telegram or Hindsight. Tests drain them through `TestClient.portal` (`tests/api_helpers.py`).

## 6. Simulation (`app/sim/`)
- `phone.py`: `PhoneSim`, a pure Python mirror of `frontend/src/phone/transitions.ts` plus `readScreen()` rendering (`snapshot()`, `tap(id)` raises if the id is not on screen or the screen is secure, `type_amount`, `enter_pin`, `go`, `add_message`). `tests/test_sim_phone.py` parses `transitions.ts`, `transitions.check.ts` and the CONTRACTS §2 catalogue as text, so any drift fails CI. The replay, the golden test and `scripts/e2e_smoke.py` all tap through it.
- `personas.py`: `load_persona(elder_id)` / `parse_persona(raw)` (refuses a file without `label: "simulated persona"` and a `_note`), `Speed`, `SlipModel` (`base × practice_factor^n × warned_factor`, 0 after `habit_after` completions).
- `replay.py`: plans sessions from the persona routine, runs them through the **real** runtime pieces with fakes and seed 7, and writes `data/state`, template Notebook snapshots and `chart.json` (`write_outputs`); `bank_plan` + `build_banks` for `--build-banks`. Timing model: voiced items play in order (2.5 s each); `hint_shown` = she tapped after (items before × 2.5 s + wait); a `warn` is a caution, not a hint. See CONTRACTS §9.1.

## 7. Scripts
| Script | What it does |
|---|---|
| `replay_simulator.py` | `--dry-run` (default; fakes only, rewrites `data/state`, `data/notebook`, `data/metrics/chart.json` byte for byte) · `--build-banks` (also retains to Hindsight demo banks, waits for consolidation, snapshots the mental models) · `--elder`, `--days`, `--seed`, `--data-dir` |
| `setup_banks.py` | creates/updates the banks, requests Memory Defense (WARN if refused), the 4 Promise directives, the 4 mental models, seeds community + family banks; `--dry-run` |
| `render_voice_pack.py` | APPROVED rows only → `frontend/public/voice/*.mp3`; exit 3 = Sarvam credits empty |
| `warmup.py` | pings `/api/health`, one Groq call with rate-limit headers, reports Sarvam credits |
| `e2e_smoke.py` | starts its own uvicorn (fakes, keys blanked), plays Beats 1, 2, 3, 5, 7, 7b, 8 over HTTP with `PhoneSim` snapshots, checks the data files are unchanged, always stops its server |
| `export_schemas.py` | writes `docs/schemas/*.json`; `--check` in CI |
| `spike_*.py` | Day-1 reality checks against the real services |

## 8. Frontend (`frontend/src/`)
- `phone/`: `PhoneShell` (390×844 frame + Android bar), `apps/` (`Home`, `PhoneApp`, `CallScreen`, `DemoBank`, `Messages`, `Chat`), `catalogue.ts` (ids), `transitions.ts` (the pure navigation table; `safetyScreenFor()` keeps the Stop Switch state), `transitions.check.ts` (self-check compiled by tsc), `readScreen.ts` (walks `[data-sid]` inside the current `[data-screen]`; `readScreenAfterRender()`), `secure.ts` (`bank.pin`), `PhoneDemo.tsx` (dev page only).
- `store.ts`: the **phone store** (zustand): screen, history, inbox, Pay lock, Stop Switch, judge toggles (subtitles, blur). It calls the controller's tap / tap-guard / screen hooks; the PIN never enters it.
- `session/`: the **session controller** and its helpers.
  - `controller.ts` (`SessionController`): turns taps, screen changes, hesitation (8 s, paused while any line plays) and helpers into `SessionEvent`s through **one promise chain** (in order; replies for an ended session are dropped). Runs the two frontend safety checks outside a session (message thread opens, pay-link review), keeps Pay inert on `bank.review` until a response points at Pay, polls approvals, answers offers with tick/cross, handles take-me-back as one `navigate()`.
  - `player.ts` (`GuidancePlayer`): plays items in order; audio priority clip → mp3 → subtitle only; the newest guidance always wins.
  - `uiStore.ts`: Sahay's own UI state (spotlight, finger, STOP, confirm, tiles, ask_family, trace, learned today); separate from the phone store so the overlay is never part of `readScreen()`.
  - `match.ts`: pure helpers (soft-lock matching, hint timing, `tapHintShown`, `askFamilyStatus`, `trustedPersonFor(demo)`, `memoryOffline(trace, demo)`, `TILES`, offer intents, `PRACTICE_READY_AMOUNT = 10`). `director.ts`: pure Demo Director beat plans (every beat sets elder, day and memory; beat 1 runs Reset). `selfcheck.ts`: assertions over the pure helpers. `hooks.ts`: React bindings.
- `overlay/`: `SessionOverlay` (Spotlight, Finger, PulseRing, PhoneChips, BlindEyes, Celebrate, AskFamily, PictureTiles, ConfirmIntent, StopScreen, Subtitles), `SahayDock` (MicButton + HelperButtons, beside the frame), `LearnedToday`. Full-screen views block pointer events on their whole area.
- `audio/`: `audio.ts` (one shared audio element; `unlockAudio()` runs synchronously inside the face-picker tap; `chime()` = synthesised WebAudio filler, starts in a few ms), `recorder.ts` (`MicRecorder`, 25 s max).
- `judge/`: `StatusBar` (service dots + the one "memory offline" badge, driven by `memory_trace.source === "cache"`), `MemoryPanel` (shows "Memory is OFF … 0 calls" when off), `Toggles`, `DemoDirector`, `ScreenAsSahayReadsIt`, `SplitCompare` (Beat 6; runs only on "Run compare").
- `dashboard/`: Overview, Notebook (slider + diff), Skills, Alerts, TeachSahay, RecordVoice, Practice, Promises, Remembers (forget + consent), Chart (code-split; recharts stays out of the phone bundle).
- `App.tsx`: hash routes `#/` (face picker), `#/phone`, `#/dashboard[/<tab>]`, `#/compare`; `?director=1` (or the D key) shows the Director. `config.ts`: flag fallbacks (`VITE_*`); at runtime flags come from `/api/health`.

## 9. Data flow of one tap
Example: Day 1, step `find_star`, she taps the clock (`phone.tab.recents`).
1. **Phone:** the tap handler asks the controller's tap guard (soft lock; off here). `transitions.ts` computes the next location (`phone.recents`); the phone store renders it.
2. **Controller:** waits for the render, takes `readScreen()` (labels only), and queues `POST /api/session/event {type: "tap", element_id, screen, hint_shown, t_ms}` on its promise chain. Any line still playing or hint still waiting is cancelled.
3. **Route → runtime:** `main.py` validates the body against `SessionEvent` (pydantic) and calls `Runtime.session_event`. The runtime checks the STOP-flagged gate, syncs the approval view (lazy expiry), and calls `engine.steps.handle_event` with `now` from the SimClock.
4. **Engine (pure):** row 3 (known slip, screen changed) → `[rescue rescue_calm, point vc_fix_clock @phone.tab.favourites + community chip]`, a slip record, and a provisional slip line. No LLM, no recall, no clock read.
5. **Runtime:** applies the records to the live (elder, day) scoreboard (memory ON only) and builds the `memory_trace` (`retained` = the queue so far). If the step had become `review_pay`, it would run `run_safety` here and then `resolve_check`.
6. **Controller / player:** drops the reply if the session has ended, otherwise plays the items in order: the calm line, then spotlight + finger on the star. The Memory panel shows the slip line.
7. **Session end:** `POST /session/end` → `engine.finish` → `scoring.close_session` → `gateway.retain_session` (scrub → guard → one retain to `sahay-amma-live`, `document_id = session-<id>`).

## 10. Where each invariant is enforced, and its test
| # | Invariant | Enforced in | Tests |
|---|---|---|---|
| 1 | The LLM never decides steps, levels, right/wrong, lost or scam | `app/engine/` and `app/safety/` are pure code; the runtime calls the LLM only from `voice_flow.py` | `test_engine.py`, `test_engine_money.py` (no fakes needed); `test_safety.py::test_safety_modules_are_pure` (import scan); `test_api_safety.py` and `test_golden_demo.py` Beat 7 assert `llm.calls == []` |
| 2 | The LLM's one job is a strict-JSON intent enum | `llm/intent.py` schema, `llm/ladder.py` | `test_llm_ladder.py::test_schema_is_strict_with_contact_enum_plus_none`, `test_parse_rejects_anything_off_schema`, `test_classify_signature_has_no_free_form_context`. `FEATURE_UNSEEN_APP` is a flag only; no code path uses it yet |
| 3 | Attacker text never reaches an LLM, a memory line, a log or Telegram | `safety_flow.py` (rules only; fixed recall queries), `templates.py`, `records.py` (no message text kept) | `test_llm_ladder.py::test_transcript_is_the_only_variable_text_in_the_prompt`; `test_api_safety.py::test_beat7_scam_stop` (no SMS trigram in lines, logs or Telegram); `test_memory_gateway.py::test_safety_recall_never_carries_message_text`; `test_safety.py::test_result_holds_no_message_text_and_input_repr_hides_it` |
| 4 | No PIN/OTP/account/Aadhaar/card/UPI in memory, logs, Telegram | `privacy.scrub()` on every retain field (gateway); `templates.approval_text` keeps masks only; no tap events on `bank.pin` | `test_scrub.py` (incl. `test_pin_through_retain_session_never_reaches_memory`); `test_api_memory.py::test_pin_in_teach_sahay_fact_never_reaches_memory`; `test_safety.py::test_approval_text_never_carries_an_unmasked_number`; `test_contracts.py::test_pin_key_ids_are_never_accepted` |
| 5 | Sahay never presses Pay or taps for her | engine (Pay only after allow/approved); controller (Pay inert; take-me-back = one confirmed `navigate()`) | `test_contracts.py::test_pay_step_never_targets_without_a_safety_check`; `test_engine_money.py::test_pay_is_inert_while_the_check_is_unresolved`; golden Beat 7b |
| 6 | Tests and the replay never call real services | `tests/conftest.py` (autouse `SAHAY_FAKE_ALL=1`); replay uses fakes only | `test_replay.py` (real clients set to raise); `test_llm_ladder.py::test_client_without_key_never_sends`; `test_replay.py::test_build_banks_without_a_key_writes_nothing` |
| 7 | Demo banks are read-only at runtime | `memory/banks.assert_writable` in the gateway; runtime retains only to `sahay-<elder>-live` | `test_memory_gateway.py::test_demo_bank_write_is_refused`; `test_api_memory.py::test_demo_banks_are_never_written_and_live_items_are_scrubbed`; `test_golden_demo.py::test_every_beat_in_one_process_leaves_demo_banks_unwritten` (memory spy + sha256 of the data files) |
| 8 | A STOP is final; Approve/Decline only for new payee + big amount | `safety/rules.py` (flagged payees first), `safety_flow.py` (409, Approve on a flagged payee → declined), engine (`resolve_check`) | `test_safety.py::test_cbi_scam_payment_is_stop_never_needs_approval` and the flagged-payee tests; `test_engine_money.py::test_stop_is_final`; `test_api_approval.py::test_stop_flagged_payee_can_never_be_approved` and the `f2` tests; golden Beat 7 |
| 9 | No text on the phone except digits, photos, icons and other people's SMS; no invented Telugu | phone components; `readScreen()` labels are ids; `voice_lines.csv` rows by `line_id` | `test_sim_phone.py::test_tab_bar_on_all_three_phone_tabs_and_labels_carry_ids_only`; `test_contracts.py::test_te_text_is_real_telugu`, `test_aliases_have_no_agent_written_telugu`, `test_generic_lines_never_name_a_contact`. The frontend has no test runner, so the visual text rule is checked by eye (blur toggle) |
| 10 | No real banks; secrets only from env | "DemoBank"; `config.py` reads env only | `test_config.py::test_env_example_secrets_are_empty`, `test_secrets_never_appear_in_repr`, `test_env_example_lists_every_variable` |
