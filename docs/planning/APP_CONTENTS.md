# Sahay: Everything inside the app, plus a guide for coming up with ideas
*Companion to PLAN.md (the full plan) and SUMMARY.md (the short version).*

> ⚠️ **Updated after research.** Items marked **CUT** are out. Items marked **NEW** came from the research and are now top priority. See PLAN.md §0 and §8.

**Tags used below:**
- **[MUST]**: needed for the demo
- **[NICE]**: build if there's time
- **[WILD]**: only if we're ahead of schedule
- **[CUT]**: removed — mention under "future plans" only

## Part A0: How Sahay knows about any app (the core mechanism)

**No web search. Nothing hard-coded per app.** Sahay reads the live screen.

**The loop:** she speaks → **read the screen** (every button, its label, its position) → **pick the next button** (memory first, then AI reasoning) → **point and speak** → **watch her tap** → **check the new screen** → praise or correct → repeat → save to memory.

**Sahay never taps for her.** It reads, points and checks. She taps.

**Where the steps come from, most trusted first:**
1. **Checked task maps** written and tested by us → all money tasks. The AI never improvises a payment step.
2. **Learned app maps** — paths that worked before, stored in Hindsight → once one elder completes a task, every later user gets that path.
3. **Live reasoning** — the AI reads an unfamiliar screen and picks the next button → with an "I'm not sure, let's ask family" fallback.

**On a real phone:** Android's accessibility permission (the one TalkBack uses) gives the live button list of any app. Read **button labels only, never content**. Secure screens (UPI PIN, bank login) block screen reading anyway. **iPhone cannot do this** — iOS apps are sandboxed, so Siri can only trigger an app's published actions and can never teach.

**In the hackathon:** our simulated apps expose **the same button list Android does**, so the teaching logic is the real thing. Only the "eyes and finger" would change.

> 💡 **Build an "unseen app" test:** add one simulated app with **no task map written for it**, and show Sahay working it out live by reading the screen. This proves it isn't hard-coded — a strong 10-second demo beat.

## Part A: What the app contains

The app has **3 sides**:
1. **Grandparent side**: the simulated phone
2. **Family side**: the caregiver dashboard
3. **Judge / demo side**: tools that make memory visible during the pitch

The **brain** (server) sits behind all three.

### A1. Grandparent side: the simulated phone
| # | Screen / feature | What it does | Tag |
|---|---|---|---|
| 1 | **Home screen** | Grandparent's photo and name greeting, **one giant mic button**, 4 big app tiles, a "My Guides" tile | MUST |
| 2 | **First-time setup by voice** | "What should I call you? Who is in your family?" Answers become the first memories. | NICE |
| 3 | **Language choice by picture** | Pick Telugu or Hindi by tapping a picture or saying it, with no reading | NICE |
| 4 | **Chat app** (WhatsApp-style, our own design) | Contacts with photos, messages, send photo, **video call** | MUST |
| 5 | **Pay app** ("DemoBank", our own design — ⚠️ never a real bank logo) | Send money, check balance, scan QR. ⚠️ **The "collect request" trap is CUT** — UPI ended person-to-person collect requests on 1 Oct 2025 | MUST |
| 6 | **Messages (SMS) app** | Bank SMS, OTPs, **the fake-police scam message**: *"CBI. Do not tell anyone. Send ₹30,000."* | MUST |
| 7 | **Video call screen** | Ringing, answer, camera on/off, end call | MUST |
| 8 | **Guidance overlay** | **Animated finger and glowing circle** on the right button. The rest of the screen dims (spotlight). Voice plus subtitles. | MUST |
| 9 | **Helper buttons** (icons only) | 👂 repeat, 🐢 slower, 👀 "show me first", 📞 "call family" | MUST |
| 10 | **Wrong-tap correction** | Gentle voice: "That was the yellow one. Try the green one." ⚠️ **Never say "wrong."** Blame the design: *"these two buttons are too close together"* | MUST |
| 10b | **Photo confirmation of what Sahay heard** 🆕 | Speech recognition gets ~28% of Telugu words wrong, so **never trust the transcript**. Work out which of ~5 tasks she means, then show a **big photo + tick/cross** | **MUST** |
| 11 | **"Show me first" ghost demo** | A ghost finger performs the whole task, then hands over. Memory-driven: the ghost does **fewer steps from the end** each session | NICE |
| 12 | **Picture Guide viewer** | Swipe through step cards (screen + arrow + big number + 🔊). Save to My Guides or send to family. | MUST |
| 13 | **"My Guides" library** | Her saved picture guides, with big photo thumbnails ("Call chinna", "Send money") | NICE |
| 14 | **Celebration screen** | Confetti and "You did it alone!" with skill stars ⭐⭐⭐ | MUST (cheap, emotional) |
| 14b | **"Who is using?" face picker** 🆕 | Big photos of Amma and Nanna. **Each has their own memory**, sharing one family memory. Couples share one phone, so memory belongs to a *person*, not a device | **MUST** (~¼ day, feature #5) |
| 15 | **Safety STOP screen** | Full-screen ✋ red hand, a voice warning **that cites her memory**, one-tap **"Call Arjun"** and **"1930"** (national cyber-fraud helpline) | MUST |
| 16 | **Hesitation detector** | No tap for ~8 seconds, so Sahay gently offers help. **The wait grows as her skill grows** (3 s at Level 0 → 10 s at Level 3) | NICE |
| 16b | **"I'm Lost" rescue** | Detects an unexpected screen change (e.g. Favourites → Recents after a mis-touch). Calms her ("nothing is broken"), points to the star, and shows a "You are here vs your family page" picture. | **MUST** |
| 16c | **"Take me back" button** | Always-visible 🏠 / family-photo button, or say "Sahay, I'm lost". Guides her back, or "go there for me". | **MUST** |
| 16d | **Home base memory** | Remembers each app's home base (Phone = Favourites). Points there whenever the app opens elsewhere, and warns before her usual mis-tap. | **MUST** |
| 17 | **Practice mode with pretend money** ✅ *team pick* | A practice version of DemoBank with a big **"PRACTICE" watermark** and a different colour. **51% of elders fear making mistakes.** **Memory decides "ready for the real thing"**: 3 runs in a row alone, no slips at payee/amount/PIN → *"You're ready! Shall we send a real ₹10 to chinna, with me watching?"* | **MUST** (feature B) |
| 18 | **Routine nudges** | "It's Sunday evening. Want to call chinna?" (from memory) | NICE |
| 19 | **The grandchild's own voice for prompts** ✅ *team pick* | The grandchild records **15–20 short clips once** (*"Ammamma, now press the green button"*, *"Super, Ammamma!"*), played at the right step, as often as needed, with the Sarvam voice as fallback. **52% of elders learn from grandchildren, but 71% say they're impatient**: this keeps the warmth and removes the impatience. Real recordings only, **never voice cloning** | **MUST** (feature A, 2–3 h) |
| 19b | **"Sahay's Promises" page** ✅ *team pick* | Spoken in Telugu with big icons: *"I will never ask for your PIN, OTP or money. I will never press Pay for you. I tell your family only what you agree to."* Stored as Hindsight **directives**, so they appear in citations | **MUST** (feature C) |
| 19d | **Family approval pause** ✅ *team pick* | Large payment to a new payee → *"This is a new person and a big amount. Let's ask chinna first."* Waits for the family's Telegram Approve / Decline (1-hour limit, then stays stopped) | **MUST** (feature D) |
| 19e | **"Turn on your Stop Switch" task** ✅ *team pick* | A guided DemoBank task that teaches her to switch on the bank's Stop Switch, which instantly blocks all outgoing payments | **MUST** (feature D) |
| 20 | **Fridge cheat-sheet** | Print a big-picture guide as a PDF to stick on the fridge | WILD |
| 21 | **Errorless "soft lock"** 🆕 | On brand-new steps and money steps, taps outside the spotlight simply do nothing. Pitch it as **reducing fear**, not as faster learning (the evidence is mixed) | NICE |
| 22 | **"What Sahay remembers about me"** ✅ *team pick* | Her memory in photos, icons and voice. A **"Forget this"** button deletes a whole session's memories. **Consent by voice** in Telugu: *"Can I tell Arjun when something looks risky?"* (replaces the Settings page) | **MUST** (feature C, answers the privacy question) |

### A2. Family side: caregiver dashboard
| # | Screen / feature | What it does | Tag |
|---|---|---|---|
| 1 | **Overview** | Today's activity, skill levels at a glance, alerts | MUST |
| 2 | **Sahay's Notebook** ⭐ **FEATURE #1** | **How Amma Learns**, **Her Usual Slips**, **What She Does Alone**, **Her People and Words** — these are Hindsight **mental models**, which rewrite themselves in the background. Reading one needs **no AI call**, so it's fast enough for the live app | **MUST — build first** |
| 2b | **Day 1 → Day 21 history slider** ⭐ **FEATURE #1** 🆕 | Hindsight keeps **50 past versions of each mental model, with timestamps**. Drag the slider and watch the changed lines highlight: *"Doesn't know where Favourites is"* → *"Finds the star alone; still slips onto Recents ~1 in 4; warn at step 2"*. **This is judges watching the agent's beliefs rewrite themselves** | **MUST — the single best memory moment** |
| 3 | **Skills Progress** | Each **step** with Level 0 → 3 and a mini progress line. ⚠️ **Track per step, not per task** — "finds star ✅ · taps photo ✅ · finds camera ⚠️" | MUST |
| 3c | **"A bit rusty" after a gap** 🆕 | Skills decay without practice (about half the gains fade after ~6.5 months). After a long break, help returns **only for the faded steps**, not a reset to Level 0 | NICE (feature #6) |
| 3b | **Getting-lost report** | "Lost 5 times this week in the Phone app, usually by tapping Recents", plus a suggested fix (a direct-call photo shortcut) | NICE |
| 4 | **Alerts feed** | Scam/STOP events, with *why* (the memories it used) | MUST |
| 5 | **Weekly digest** | "This week Amma learned video calls alone and needed help twice with payments. One scam was blocked." | NICE |
| 6 | **Teach Sahay** | Add facts ("Dr. Rao is her doctor", "Ravi is her son") | MUST |
| 7 | **Record a task** | The family does a task once in the simulator, and Sahay teaches it later | WILD |
| 8 | **Settings** | ~~Alert rules, spending limit, language, consent~~ → consent moves to "What Sahay remembers about me" (A1 #22); approval threshold moves to #10 | **REPLACED** |
| 9 | **Telegram alerts** | Instant phone alert to the family, and picture guides shared there | MUST (live demo wow) |
| 10 | **Trusted person + Telegram Approve / Decline** ✅ *team pick* | Modelled on RBI's draft "trusted person" rule. The family picks the trusted person and the amount threshold. For a large payment to a new payee, Telegram shows amount, payee and **why** (memory chips) with **Approve / Decline**. Approved payees are remembered as trusted. Covers **UPI**, which RBI's draft leaves out | **MUST** (feature D) |
| 11 | **"Record your voice" page** ✅ *team pick* | The grandchild sees the 15–20 lines to record, records each one, and replays it. Shows which voice Amma responds to best | **MUST** (feature A) |
| 12 | **Practice progress** ✅ *team pick* | Each money task shows **Practice → Ready → Doing it for real**, with the "why" (e.g. *"3 runs alone, no slips at the amount step"*) | **MUST** (feature B) |

### A3. Judge / demo side (makes memory visible)
| # | Feature | What it does | Tag |
|---|---|---|---|
| 1 | **Memory ON/OFF switch** | The same request with and without memory, as a clear before/after | MUST |
| 2 | **Time-travel switch: Day 1 / Day 12** | Jump between a fresh memory and a learned memory | MUST |
| 3 | **Live memory panel** | Side panel: "Recalled: Known Stumble #2 · Retained: mastered step 3" | MUST |
| 4 | **Learning chart** | Prompts, wrong taps and time to independence: memory ON vs OFF | MUST |
| 5 | **Real-app picture guide** | Arrows drawn on real WhatsApp/PhonePe screenshots | MUST |
| 6 | **Real screenshot upload** | Upload any screenshot; the AI finds the button and we draw the arrow | NICE |
| 7 | **"How it works" page** | Architecture diagram and how Hindsight is used | NICE |

### A4. The brain (server), invisible to users
| Part | Job | Tag |
|---|---|---|
| **Task library** | For each task: the steps, which button, the common mistakes, the spoken lines | MUST |
| **Guidance engine** | Request + current screen + memory → next step, hint level, spoken line | MUST |
| **Memory service** | Saves and recalls with Hindsight, builds the memory pages, **removes PINs and OTPs before saving** | MUST |
| **Promises as directives** ✅ | Sahay's Promises stored as **Hindsight directives** on each bank, so they appear in reflect's citations (*"Rule: never share an OTP"*) | MUST |
| **Memory Defense + forget** ✅ | Hindsight **Memory Defense** switched on (masks 45 kinds of secrets/personal data), **plus** our own PIN/OTP filter. **"Forget this"** deletes by session ID. Voice consent stored with a timestamp | MUST |
| **Approval service** ✅ | Fixed rule (new payee **and** amount above the family threshold) → pause → Telegram Approve/Decline → 1-hour timeout = stays stopped → decision retained | MUST |
| **Readiness rule** ✅ | Reads practice history from memory → "ready for real money" when 3 runs in a row are done alone with no slips at risky steps (a design default) | MUST |
| **Voice-clip player** ✅ | Maps each step type to the grandchild's clip if one exists, else the pre-recorded Sarvam line | MUST |
| **Picture-guide maker** | Draws arrows, circles, numbers and ✗ marks on screens | MUST |
| **Voice** | Speech → text (Groq Whisper), text → Telugu speech (Sarvam) | MUST |
| **Safety checker** | Unknown number? Amount far above usual? "Don't tell anyone"? OTP or app-install request? → STOP + alert. (The old "PIN to receive" check is cut: UPI collect requests no longer exist) | MUST |
| **Telegram notifier** | Sends alerts and guides to family | MUST |
| **Replay simulator** | Fakes 3 weeks of Grandma to produce the learning chart | MUST |
| **Error handling** | Retries when the AI or voice service fails, with friendly fallback lines | MUST |

---

## Part B: How to come up with more ideas (brainstorm guide)

### B1. Five lenses to think through
1. **Grandma's day:** walk through a whole day (morning, pension day, a festival, a doctor visit). Where does she need the phone? What does she give up on?
2. **Moments of fear:** when is she *scared* to touch the phone? (Money, unknown calls, "your account is blocked" SMS.) Every fear is a feature idea.
3. **The family's worry:** what does her son or grandson worry about when they're away? What would make them feel calm?
4. **Memory angle:** *"What would a patient grandchild remember about her?"* Every answer is a memory feature (and memory is 25% of the score).
5. **The judges' 60 seconds:** would a judge *see* this idea and understand it in 10 seconds? If not, it's not for the demo.

### B2. Questions to ask real grandparents (interview sheet)
- Which apps do you use? What do you **call** them? (Their words: "green app", "money app")
- What do you want to do on the phone but **can't**?
- Who do you ask for help? How often? How does it feel?
- What scared you on the phone recently?
- When someone teaches you, what helps more: **being shown**, **told**, or **doing it with help**?
- Do you recognise numbers? Colours? Photos? (This tells us what to point at.)

### B3. Idea starters (fill in the blanks as a team)
- "Grandma gets stuck when ______, so Sahay could ______."
- "After the 5th time, Sahay should remember ______ and stop ______."
- "Her son would love to know ______ every week."
- "A scammer might try ______; Sahay knows from memory that ______."
- "Without memory Sahay says ______; with memory it says ______." (best demo lines!)

### B4. Idea bank to react to (vote 👍/👎)
- ~~**Practice mode** with fake money~~ → ✅ chosen, now MUST (A1 #17)
- **Festival helper:** "It's Diwali, want to send wishes to the family group?"
- **Pension day check:** on the 1st, "Shall I show you if your pension came?"
- **Grandparent-to-grandparent guides:** one elder's saved guide helps another (a community)
- **"I'm confused" button:** simplifies everything (fewer words, slower, show first)
- **Say the name before paying:** "Say who you're sending money to" (a voice confirmation for safety)
- **Photo contacts everywhere:** never show a name without a face
- **Undo panic button:** "I pressed something wrong!", so Sahay explains what happened and how to go back
- **Doctor and medicine reminders.** ⚠️ This is scope creep; save it for "future plans".

### B5. Filter: should we build this idea? (needs 4 out of 5 yes)
1. Does it **use memory** (it gets better or more personal over time)?
2. Can a judge **understand it in 10 seconds**?
3. Can Claude build it in **half a day or less**?
4. Does it work for someone who **can't read**?
5. Does it raise a **judging criterion** (Innovation, Memory, Technical, UX, Impact)?

### B6. Scope rule (protects us)
- Ideas that come up **after Day 2** go to a **"Future plans"** list for the pitch and article, not into the build.
- **Better to polish 5 tasks well than to build 10 badly** (the PDF says the same: "keep the scope tight").
