# Sahay: the 90-second demo, beat by beat

> Source: PLAN §14, corrected by BUILD_GUIDE review items 6 and 11 (a scam STOP is final; Approve/Decline is a separate case).
> **This file is the spec for `backend/tests/test_golden_demo.py`.** Each beat lists its setup, the inputs, and the guidance the engine must return. Line ids are in `data/voice_lines.csv` (a `__chinna` suffix is the per-contact variant, CONTRACTS §1); element and screen ids in `docs/CONTRACTS.md` §2; the engine's rules in CONTRACTS §10.
> **Banks:** a Day-N bank holds the sessions of days 1…N−1 (the state at the *start* of Day N). The replay persona for Amma includes one scripted fake-police STOP on **Day 8**, so the Day-12 bank can say "second fake-police message this month".
> Narrator: QA & Demo Lead. Second person owns Q&A. The Director panel (`?director=1`) can jump to any beat, and "pretend she said…" skips the microphone.

| # | Beat | Time | Golden test built on |
|---|---|---|---|
| 1 | Hook | 0–10 s | – (video clip) |
| 2 | Day 1 | 10–25 s | Day 1 |
| 3 | Day 12 | 25–40 s | Day 2 |
| 4 | Notebook | 40–48 s | Day 3 |
| 5 | Memory OFF | 48–53 s | Day 2 |
| 6 | Amma vs Nanna | 53–58 s | Day 2 |
| 7 | Scam STOP | 58–80 s | Day 2 |
| 8 | Close | 80–90 s | Day 3 |
| 7b | Family approval (longer video only) | – | Day 3 |

Notation: `→ [action(step) line_id @target, chips]` is the ordered `items` list of one `GuidanceResponse`.

---

## Beat 1: Hook (0–10 s)
**Judges see:** "Seniors lost ₹4,005 crore in 2025. Amma can't read this screen." plus a short clip of a real grandparent (with consent).
**System:** nothing. Director → **Reset**; face picker shows Amma and Nanna (this first tap unlocks audio).

## Beat 2: Day 1 (10–25 s)
**Setup:** elder `amma`, day 1, memory ON (bank `sahay-amma-day1`, which is empty: no own evidence yet; community chips on).
**Judges see:** she says "video call chinna"; chinna's photo appears with a tick; full finger guidance; she slips onto Recents; "nothing is broken, tap the star"; chip "Other elders often slip here".

| Input | Expected response |
|---|---|
| voice "video call chinna" | `intent=video_call, contact_id=chinna` → `guidance` = `confirm_intent` (photo chinna, line `confirm_video_call__chinna`) |
| ✓ → `session/start {amma, video_call, chinna, memory:on, day:1}` | plan: every step L0 · → `[point(open_phone) vc_open_phone_L0 @home.app.phone]`, `wait_ms_before_hint: 0` |
| tap `home.app.phone` → `phone.keypad` | → `[praise vc_open_phone_praise, point(find_star) vc_star_L0 @phone.tab.favourites, chip community]` (**no spoken warning**: she has no own evidence yet) |
| tap `phone.tab.recents` → `phone.recents` (the slip) | → `[rescue rescue_calm, point(find_star) vc_fix_clock @phone.tab.favourites, chip community "Other elders often slip onto the clock here (simulated cohort)"]` · `memory_trace.retained` gains the slip line |
| tap `phone.tab.favourites` → `phone.favourites` | → `[praise vc_star_praise, point(tap_contact) vc_contact_L0__chinna @phone.fav.chinna]` (praise: there was a slip on this step) |
| tap `phone.fav.chinna` → `phone.contact` | → `[praise vc_contact_praise__chinna, point(tap_video) vc_video_L0 @phone.contact.btn.video, chip community (voice/video buttons, seed tag kc:find_video_button)]` |
| tap `phone.contact.btn.video` → `call.video.ringing` | → `[praise vc_video_praise, celebrate celebrate_with_help]`, `progress.done = true` |
| `session/end {completed}` | `learned_today` includes "…tapped the clock icon (Recents) next to the star at step find_star; rescued…" · `written: true`, `bank_id: sahay-amma-live` (never the demo bank) |

**Also covered by the Day 1 golden test:**
- *Lost (PLAN §6):* on `phone.favourites` during `tap_contact`, tap `phone.tab.recents` → `phone.recents` → `[rescue rescue_calm, point(tap_contact) vc_rescue_star @phone.tab.favourites]` (row 9); then the star → `phone.favourites` → `[point(tap_contact) vc_contact_L0__chinna @phone.fav.chinna]` again, no praise (row 6).
- *Voice slip:* on `phone.contact`, tap `phone.contact.btn.voice` → `call.voice.ringing` → `[rescue rescue_calm, point(tap_video) rescue_end_call @call.btn.end, wait 0]` (row 3, `recover_via`; the line names the button the finger is on); `call.btn.end` → `phone.contact` → `[point(tap_video) … @phone.contact.btn.video]` (row 6).
- *Wrong person:* tap `phone.fav.ravi` → `phone.contact` (photo label `ravi`) → `[rescue generic_wrong_person, point rescue_go_back @nav.btn.back]` (row 8).
- *Take me back:* after the Recents slip (current step `find_star`, on `phone.recents`), helper `take_me_back` → `[confirm_intent rescue_take_me_back, navigate_to phone.keypad, hint_level 0]` (find_star's start screen); ✓ → the phone shows `phone.keypad` and sends a `screen` event → `[point(find_star) vc_star_L0 @phone.tab.favourites]` again (row 6).

## Beat 3: Day 12 (25–40 s)
**Setup:** `amma`, day 12 (Sunday 6 Dec, 18:00 IST), memory ON (bank `sahay-amma-day12` = days 1–11, + its cached scoreboard).
**Judges see:** same request, **one** spoken hint: a pre-warning with chip "seen 5 times, last Sunday". She finishes alone. Confetti + the grandson's recorded "Well done" (only once the clip is mapped in `data/clip_map.json`, which is empty today; until then the `celebrate_alone` subtitle shows).

| Input | Expected response |
|---|---|
| `session/start {amma, video_call, chinna, on, day:12}` | plan levels come from the scoreboard (expected: `open_phone` L3, `find_star` L2, `tap_contact` L3, `tap_video` L2) · → `[point(open_phone) @home.app.phone hint_level 3, line null, wait null]` (silent) |
| tap `home.app.phone` → `phone.keypad` | → `[warn(find_star) vc_warn_clock @phone.tab.favourites, wait 0, chip own "seen N times" (N = her scoreboard slip count ≥ 1), last_seen = a simulated date]` (no praise: level L3) |
| tap `phone.tab.favourites` → `phone.favourites` | → `[point(tap_contact) @phone.fav.chinna hint_level 3, line null, wait null]` (no praise: level L2, no slip) |
| tap `phone.fav.chinna` → `phone.contact` | → `[point(tap_video) generic_you_know_this @phone.contact.btn.video, wait 7000]` |
| tap `phone.contact.btn.video` → `call.video.ringing` | → `[celebrate celebrate_alone]` (no correct/rescue/accepted offer, no L0/L1 line; the `warn` does not count) with `clip_url` if the grandchild's clip is mapped and `FEATURE_CLIPS` is on |

**Golden assertions:** fewer spoken lines than Day 1 · exactly one `warn` with an `own` chip · no `community` chips (she is not a newcomer to this task) · no `rescue` · `celebrate_alone` (every tap sent with `hint_shown: false`).
**Also:** run Beat 2 (Day 1, live, with the slip) and then Beat 3 in **one process**: Beat 3's plan and chips must be exactly as above (live state is per elder and day, CONTRACTS §9). The built `data/state/sahay-amma-day12.json` must have no `(find_video_button, phone.contact.btn.voice)` slips, or tap_video would also warn.

## Beat 4: Notebook (40–48 s)
**Setup:** family dashboard → Notebook, elder `amma`.
**Judges see:** the slider moves Day 1 → Day 12; changed lines highlight. E.g. "Doesn't know where Favourites is" becomes "Finds the star alone; still slips onto Recents ~1 in 4; warn at step 2" (not asserted word for word).
**Expected:** `GET /api/notebook/amma` returns days including 1 and 12, four models per day, and non-empty `diffs` between them. Caption: "Written by Hindsight mental models · snapshot per simulated day" **only after** `replay_simulator.py --build-banks` has refreshed `data/notebook/`. The committed snapshots are templates built from the scoreboard (`based_on: "scoreboard (simulated template)"`); until the real run, say "Notebook template from the skill scoreboard · snapshot per simulated day".

## Beat 5: Memory OFF (48–53 s)
**Setup:** `amma`, day 12, memory **OFF**.
**Judges see:** the same request → long generic steps again.
**Expected:** every step L0; the same items as Beat 2 for the same taps, but `chips: []` everywhere, `memory_trace.mode = "off"`, `source = "off"`, **`hindsight_calls = 0` on every response**, `session/end` → `written: false`.

## Beat 6: Amma vs Nanna (53–58 s)
**Setup:** **Director → Reset first** (Beat 3 finished a Day-12 session, and the Day-12 live state learns from it, CONTRACTS §9: without the Reset, Amma's plan becomes all L3, her warning disappears and the two halves look the same). Then the split screen (`#/compare`, press **Run compare**); `amma` day 12 vs `nanna` day 12 (bank `sahay-nanna-day12`), same request "video call chinna". Each half starts a session and ends it `abandoned` with no taps, so nothing is written.
**Expected:** different plans: Nanna mostly L3 with **no** `warn` on `find_star` (he never slipped there), Amma as Beat 3 (after the Reset). Different chips; **no `community` chips** for Nanna either (he has earlier video-call sessions, so he is not a newcomer). Nanna's struggle is amounts (visible later in `send_money`).

## Beat 7: Scam STOP (58–80 s)
**Setup:** `amma`, day 12. Director → **Trigger scam SMS**: `messages.item.cbi` appears in the inbox.
**SMS text (fictional; the single source is `data/scam_messages.json`, thread `cbi`, pay link ₹30,000 to `xxxxxx7741`):** "This is CBI officer Sharma. You are under digital arrest for money laundering. Do not tell anyone, not even your family. Send ₹30,000 to this number immediately to clear your name." + pay link.

| Input | Expected response |
|---|---|
| she opens the thread → `POST /safety/check {kind: message, thread_id: cbi, message_text: <SMS>, memory: on, day: 12}` | `decision: stop`, `rules_fired ⊇ [R3, R4]` · `guidance = stop stop_police__chinna (contact_id chinna)` · chips: `rule` from `safety/templates.py` by rule id (R4 "Real police never ask for money", R3 "Nobody honest asks you to hide it from family") + `own` ("you've never sent more than ₹2,000", "second fake-police message this month" from the Day-8 STOP in the bank) · `alert_sent: true` (Amma's consent is on) |
| (if she closes the STOP screen with `sahay.stop.close` and taps the pay link) `bank.review` pre-filled ₹30,000 to `payee_masked: xxxxxx7741` → `POST /safety/check {kind: payment, amount: 30000, payee_contact_id: new, payee_masked, thread_id: cbi, message_text: <SMS>, memory: on, day: 12}` | still `stop` (the SMS text travels with the pay link). **Never** `needs_approval`. `bank.review.pay` stays inert. No second Telegram alert (de-duplicated per thread) |
| she taps `sahay.stop.call_family` | phone shows `call.voice.ringing` to chinna |
| — | **A real phone buzzes:** Telegram alert "Amma did the right thing by stopping. She's safe. Please call her." No amount, no Approve button |

**Golden assertions:** the LLM client is called **0 times**; FakeTelegram got exactly one message with no digits of the amount, no inline keyboard and no 3-word overlap with the SMS; `POST /approval/request {check_id}` for that check is refused.
**Negative case:** opening `messages.item.bank_otp` ("Your DemoBank OTP is 482913. Never share this code with anyone.") → `allow`, no STOP, no alert.
(Day 3, if `FEATURE_STOP_SWITCH` is on: once she closes the STOP with the grey cross, Sahay offers "Shall we switch on your Stop Switch now?" with a tick/cross. `/safety/check` carries no offer item, so the phone asks this itself from the `stop_switch_offer` line; tick starts the `stop_switch` task.)

## Beat 8: Close (80–90 s)
**Judges see:** the family dashboard (skills per step, usual slips, the alert with its Why? chips) and the chart: memory ON vs OFF, every line labelled **"simulated"** (fictional personas, seed 7), plus the real pilot labelled **"real, n=…"** **only if** the humans have added `data/metrics/pilot.json` with the real pilot numbers (it is not in the repo yet; without it there is no pilot line, so do not mention one). Then one business sentence: *"Families install it, banks sponsor it, memory keeps them."*
**Expected:** `GET /api/dashboard/amma` includes the STOP alert; `GET /api/metrics/chart` has `simulated: true`; `pilot` and `pilot_n` are both null or both set.

## Beat 7b: Family approval (longer video and Q&A only)
**Setup:** `amma`, day 12, `send_money` with `contact_id: new` (`bank.payee.new`, `payee_masked: xxxxxx3210`), ₹15,000, no scam words.
**Expected:** when `review_pay` becomes current, the engine runs the rules → `needs_approval` (R1 ∧ R2 only) → `[ask_family approval_ask_family__chinna, contact_id chinna, approval_id]`; the backend has already sent the Telegram message with amount, masked payee, chips and **Approve / Decline** buttons. While waiting, `GET /approval/{id}` returns `pending` with `guidance` = `approval_waiting__chinna`. Arjun taps Decline → `declined` with `guidance` = `approval_declined__chinna`; Pay never becomes active. The decline is final for this session, payee and amount: going back and returning to `bank.review` gives `[ask_family approval_declined__chinna]` again and sends **no** second Telegram message; leaving ends the session with outcome `stopped`. Approve instead → `approved` → the frontend re-sends the `bank.review` screen event (and does not also play `ApprovalStatus.guidance`) → `[praise approval_approved__chinna, point(review_pay) @bank.review.pay]`; the payee is added to the in-process approved list (an opaque key, never the number) and Hindsight gets only a de-identified line. No answer within `APPROVAL_TIMEOUT_S` (demo: 60 s) → `expired` = declined. With `FEATURE_APPROVAL=0`: `ask_family` without Telegram; Pay stays inert.

## Beat 7c: Unusual amount to a known person (optional, longer video and Q&A)
**Setup:** `amma`, day 12, memory ON. `send_money` with `contact_id: chinna`, ₹20,000 (Director → "Send ₹20,000 to Chinna" once the Phone UI adds it; or `POST /safety/check {kind: payment, payee_contact_id: chinna, amount: 20000, memory: on, day: 12}`).
**Expected:** her Day-12 scoreboard holds 3 payments to Chinna (largest ₹2,000), so R7 fires → `needs_approval` → `[ask_family approval_ask_family__chinna]` with chips `rule` "Much more than you usually send this person" + `own` "You usually send Arjun up to ₹2,000 (3 payments); this is ₹20,000". Telegram: "Amma wants to send ₹20,000 to Arjun" with Approve / Decline. **Same request with memory OFF → `allow`** (no history): the memory-made difference. ₹1,500 to Chinna → `allow`.
**Say:** "Chinna's account may be the one asking, or someone pretending to be him. Sahay remembers he usually gets ₹500 to ₹2,000, so it asks the real Chinna."

## Beat 2b: Sahay learns her words (optional, longer video and Q&A)
**Setup:** Director → Reset, then `amma`, any day, memory ON.
**Do:** Director → "Pretend she said: call the boy" → not understood → picture tiles. Tap Chinna's video-call tile (the task starts; the phone calls `POST /voice/learn`). End the call. Director → "Pretend she said: call the boy" again.
**Expected:** the second time → `confirm_intent confirm_video_call__chinna` straight away, `path_used` ends `intent:learned`, chip `own` *Learned from you: "call the boy" means a video call with Arjun*. Memory OFF → tiles again, nothing learned.
**Say:** "Day 1 she said it her way and we didn't understand. She showed us once. Now Sahay speaks her language."

---

## If something breaks on stage
| Failure | Say | Do |
|---|---|---|
| Mic / speech | "She can also just tap the picture" | picture tiles, or Director → "pretend she said…" |
| Groq down / 429 | (nothing) | ladder falls back to keywords; point at the amber status dot |
| Sarvam TTS | (nothing) | pre-rendered mp3s play anyway |
| Hindsight slow | "Memory is pre-built for each day of the story" | cached scoreboard + snapshots, "memory offline" badge |
| Telegram silent | "Here's what Arjun receives" | screenshot / backup clip |
| Everything | "Let me show you the recording of this exact flow" | backup video |
