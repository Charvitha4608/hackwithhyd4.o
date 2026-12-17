# Sahay: Our Hackathon Project Plan
*Memory-powered digital onboarding and scam shield for people aged 60+, including those who cannot read.*

> **Research backing this plan:** [reports/Sahay hackathon feature ideas.md](reports/Sahay%20hackathon%20feature%20ideas.md)
> Every number below is cited there. Read it before Day 1.

---

## 0. READ THIS FIRST: four things we got wrong

Our first draft was written against tools and rules that have changed. Fix these before Claude Code writes anything.

| # | Old plan said | What is actually true | What we do now |
|---|---|---|---|
| 1 | Use Groq `gpt-oss-120b` **or `qwen3-32b`** | `qwen3-32b` was **shut down on 17 Jul 2026**. Groq's limits page now shows **~100 requests/day per model, shared by the whole team** | `gpt-oss-120b` → `gpt-oss-20b` → `qwen3.8-27b`. **Separate Groq key for the demo.** Fake (mock) AI in all tests |
| 2 | Groq Whisper turns Telugu speech into text | Whisper gets **82–103% of Telugu characters wrong**. Close to unusable | **Sarvam Saaras** is the main recogniser. Whisper is backup. **Picture tiles** are the last resort |
| 3 | Scam demo = UPI "collect request" + "never enter PIN to receive money" | NPCI **ended person-to-person collect requests on 1 Oct 2025**. That trap no longer exists | **Fake police officer:** *"Don't tell anyone. Send ₹30,000."* This is the real, current scam |
| 4 | "A voice-first phone **tutor** for grandparents" | The hackathon brief says **"avoid student-centric projects like AI tutors"** | Teaching is *how* it works, not *what* it is. See section 2 |

**Even Sarvam gets ~28% of Telugu words wrong.** So we never rely on a perfect transcript. We only work out **which of 5 tasks** she wants, then **confirm with a big photo** and a tick/cross.

---

## 1. The problem (why we're building this)

- Only **44.7% of people aged 60–69** and **42% of those 70+** have smartphone access.
- Among urban elders, **41% own smartphones but only 5% use online services**. **66% find technology confusing**, and **51% fear making mistakes**.
- **52% learn from children or grandchildren**, but **71% say young helpers are impatient** and **49% say they explain too fast**.
- In 2025, **1,03,488 senior citizens reported losing ₹4,005 crore** to cyber fraud — about **₹3.9 lakh each**. In Hyderabad alone, seniors lost **₹102 crore in 403 cases** (Jan 2025 – Jul 2026).
- Only **8% of people aged 60+** know how to report cyber fraud (4% in rural areas).
- India's rural digital-literacy scheme (PMGDISHA) **only covered ages 14–60**, and it ended in March 2024. Nobody is teaching elders.
- Literacy among Telangana's 50–79 age group was **33.5%** (2011 census). Many cannot read any screen, in any language.

**Existing tools don't solve it.** Gemini Live now speaks Telugu and can see the screen — but it *does the task for you* and forgets you afterwards. It never teaches, and it doesn't remember how you learn.
*(Do NOT say "existing assistants are English-first" any more. That claim is out of date.)*

---

## 2. Positioning: what we call it

**Do NOT use the word "tutor"** in the README, slide 1 or the video intro.

> **Sahay: memory-powered digital onboarding and scam shield for customers aged 60+.**

- **Our user** is a 68-year-old bank customer, not a student.
- **Our buyer** is the bank's digital-adoption and fraud team, or an elder-care company.
- This maps onto the brief's own **"Customer Support Agent"** category: *"remembers a customer's full history… nothing angers a customer more than repeating their story."*

Teaching step-by-step is **how** Sahay works. Onboarding seniors and stopping fraud is **what it is for**.

---

## 3. Our solution in one line

> **She says what she wants, in her own language. Sahay reads whatever screen is open, points at the right button with a voice and an animated finger, and remembers how she learns — so she needs less help every time.**

---

## 4. How Sahay knows about any app (the core mechanism)

**We do not web-search for instructions, and we do not hard-code every app.** Sahay reads the live screen.

### The loop (repeats until the task is done)
1. **She speaks:** *"Video call chinna."* → the AI turns this into a goal.
2. **Read the screen:** get the list of everything on screen — each button, its label, its position, whether it is tappable.
3. **Pick the next button:** memory first (*"last time the path was star → chinna → camera"*). If memory has nothing, the AI picks the on-screen button that best matches the goal.
4. **Point and speak:** glowing circle + animated finger on that button, and a Telugu line about **colour, shape and position** — never an English word.
5. **Watch her tap:** which button did she actually press?
6. **Check the new screen:**
   - Expected screen → praise her, go back to step 2.
   - Unexpected → *"That was the yellow one, try the green one"*, or run the "I'm lost" rescue (section 6).
7. **Goal reached** → celebrate.
8. **Save to memory:** the path that worked, where she slipped, how much help she needed.

**Sahay never taps for her.** It reads, points and checks. She taps.

### Where the steps come from (most trusted first)
| Source | Used for |
|---|---|
| **Checked task maps** — steps tested beforehand by humans | **All money tasks.** The AI never improvises a payment step |
| **Learned app maps** — paths that worked before, stored in Hindsight | Common apps. Once one elder completes a task, every later user gets that path |
| **Live reasoning** — the AI reads an unfamiliar screen and picks the next button | Apps it has never seen, with an "I'm not sure, let's ask family" fallback |

**This is a strong memory story:** *Sahay learns apps by using them, not from the internet.*

### How this works on a real phone (for the pitch)
- Android's **accessibility permission** — the same one TalkBack (the screen reader for blind users) uses — gives an app the live button list of any other app.
- **Privacy rules we design in:** read **button labels only, never content**; process on the phone and send only a short description like *"video-call screen; buttons: camera, mute, end"*; **secure screens (UPI PIN, bank login) block screen reading anyway**, so Sahay never sees a PIN.
- **iPhone cannot do this.** iOS apps are sandboxed; Siri can only trigger a menu of actions an app publishes, so it can do tasks but can never teach. Sahay is Android-only. Say this if asked.
- **Google Play rule:** Play bans apps that use accessibility to *"autonomously initiate, plan, and execute actions."* **Reading the screen and pointing is allowed.** Our "teach, don't do" design is therefore a compliance advantage, not a limitation.

### In the hackathon
Our simulated phone exposes **the same button list that Android does**. So the teaching logic we build is the real thing — only the "eyes and finger" would change on a real phone.

---

## 5. Picture Guides: step-by-step images with arrows

For the task she asked for, Sahay builds a short **strip of picture cards**, one per step.

**Each card shows:** the real-looking screen at that step · a **big red arrow and circle** on the exact button · a **big step number** · a **🔊 play** button that speaks that step in Telugu · for a known mistake, a **red ✗** on the wrong button.

### Where the screen pictures come from
| Source | How it works | When |
|---|---|---|
| **A. Our simulated apps** | We know every button, so cards are generated automatically and are always accurate | Main demo (always works) |
| **B. Real-app screen library** | **2–3 tasks × 3–4 screens** (cut down from 20). Screenshots of real apps with each button's position marked once | A 5-second demo cut showing it works on real apps |
| **C. Her own screenshot** | ~~AI vision finds the button~~ | **CUT.** Future plans only — see section 10 |

> **We never use AI image generators for app screens.** They invent fake buttons and garbled text, which would endanger her. Real or simulated screens only, with arrows drawn in code.

### How memory makes the pictures smarter
- **Personalised:** her grandson's real name and photo on the contact.
- **Shorter:** mastered steps are skipped — 2 cards instead of 6.
- **Warnings:** a red ✗ on the button she usually mis-taps.
- **Shareable:** saved to "My Guides" or sent to family on Telegram.

---

## 6. "I'm Lost" rescue

**The real problem:** she knows her family is in **Favourites**, but a mis-touch drops her on Recents, the Keypad or Settings — and then she is frightened.

1. **Sahay notices by itself.** It knows the goal, so it knows which screen she *should* be on. Unexpected screen change, or no tap for ~6 seconds → it steps in.
2. **It calms her first:** *"Don't worry, nothing is broken. You came to a different page by mistake."* Then: *"Tap the star at the bottom"*, with the finger on the Favourites tab.
3. **A "You are here" vs "Your family page"** side-by-side picture.
4. **An always-visible 🏠 button,** or she says *"Sahay, I'm lost."* A one-tap **"go there for me"** exists for when she is stressed — described as **one pre-scripted step she confirms** (Google Play rule).
5. **It remembers her home base per app.** Phone app = Favourites.
6. **It learns her slip.** Day 1: rescue after the slip. Day 12: warn *before* it — *"Careful, the clock next to the star takes you away."*
7. **The family sees the pattern** on the dashboard, with a suggested fix.

---

## 7. Memory: the heart of the project (25% of judging)

> **The bar has moved.** "Remembers your mistakes" is now the *minimum* — an earlier Hindsight entrant built that in about six hours. What is still rare: showing the agent's **beliefs change**, every decision **citing its evidence**, and learning **across many elders**.

### What Hindsight actually gives us (v1.3, docs now at hindsight.ai/oss)
- **retain / recall / reflect** are the three operations.
- **Mental models** = standing answers that rewrite themselves in the background. Reading one is a plain database read with **no AI call**, so it is fast enough for the live app. **Each keeps 50 past versions with timestamps** → this is what makes our Notebook slider possible.
- **Observations** = beliefs consolidated in the background, each with its **evidence and an evidence count** → this is what fills our "Why?" chips.
- **reflect** returns **citations** of the exact memories, directives and mental models it used, and can return structured JSON.
- **Directives** = hard rules attached to a bank. **Memory Defense** = a filter for 45 kinds of secrets and personal data.
- **Memory banks are isolated**, with no leakage between them.

> ⚠️ **Do not copy "opinions with confidence scores" from older Hindsight tutorials.** v1.3 has no opinion type. Use the **evidence count** on observations instead.

### Speed limits to design around
Recall ~100–600 ms · **reflect 0.8–3 s** · retain 0.5–2 s · consolidation happens in the background **after** the save returns.
→ **Call reflect ONCE at the start of a task** to get the lesson plan, then run the tap-by-tap loop locally.
→ **Build the Day 1 / Day 12 / memory-OFF banks on Day 2**, not during the pitch.

### What Sahay stores
| Memory page (shown to family) | Example |
|---|---|
| **How Amma Learns** | "Understands colours and photos, not words. Likes to be shown first. Needs slower speech." |
| **Skills Progress** (per **step**, not per task) | Video call: finds star ✅ · taps photo ✅ · finds camera ⚠️ |
| **Known Stumbles** | "Presses the clock (Recents) next to the star." |
| **Her People and Words** | "Chinna = Arjun, grandson, Pune." "Pachha app = WhatsApp." |
| **Routines** | "Calls Arjun on Sunday evenings." |
| **Home Base** | "Phone app home base = Favourites." |

### The four help levels
**Level 0** full guidance (spoken + finger + picture) → **Level 1** short hints → **Level 2** "You know this one", helps only if she hesitates → **Level 3** silent, cheers at the end.

### Before vs after memory (what judges see)
| Without memory | With memory |
|---|---|
| The same 6 long steps every time | Day 1 full guidance → Day 12 one hint |
| Lets her repeat the same mistake | Warns her just before her usual slip |
| "Who do you want to call?" | "Calling chinna like every Sunday? Tap his photo." |
| 6 generic picture cards | 2 personalised cards with her grandson's photo |
| "Please go back" | "Don't worry. Tap the star, your family is there." |

---

## 8. The eight features that win this (ranked)

Ranked by **judging points gained per hour of build time**. Status: **NEW** · **UPGRADE** of something already planned.

| # | Feature | Status | Raises | Why it helps her family | Effort |
|---|---|---|---|---|---|
| **1** | **Sahay's Notebook, Day 1 → Day 21 slider.** 3–4 Hindsight mental models ("How Amma learns", "Her usual slips", "What she does alone", "Her people and words") whose saved versions replay with changed lines highlighted | UPGRADE | Memory, Innovation, UX | Family reads a plain-language profile that keeps itself up to date. Judges watch the agent's understanding **rewrite itself** | ~½ day |
| **2** | **"Why?" evidence chips** on every hint, warning, rescue and STOP: *"seen 5 times, last Sunday"*, *"Rule: never share an OTP"* | UPGRADE | Memory, Technical | An alert the family can check and therefore trust | ¼–½ day |
| **3** | **"Every grandmother teaches the next."** A separate community bank holds **only de-identified patterns**. A brand-new elder gets warnings on Day 1, labelled *"learned from other elders"*. Once her own evidence builds, the label becomes *"Amma's own pattern"* | NEW | Innovation, Memory, Impact | New users are protected **before** their first mistake. One family's scam report protects everyone | ½–1 day (light: 2–3 h) |
| **4** | **A modern scam STOP that remembers.** See section 9 | UPGRADE | Impact, Innovation, UX | Targets the costliest harm and breaks the isolation scammers depend on | ~½ day |
| **5** | **Two grandparents, one phone.** Big face-photo picker. Amma and Nanna each have their own memory, sharing one family memory. The same request gets different help | NEW | Memory, UX | Couples share one phone, so memory must belong to a **person**, not a device | ~¼ day |
| **6** | **Step-level mastery + "a bit rusty".** Track skill per **step**. After a long gap, help returns **only for faded steps**. Add a third time-travel setting: *"Day 40, after a 3-week trip"* | UPGRADE + NEW | Memory, Innovation | Real elders forget rarely-used tasks. Sahay restores one step of help, not the whole lesson | 5–7 h |
| **7** | **Her-words dictionary + picture confirmation.** Every misunderstanding she corrects becomes an alias. Every request is confirmed with a big photo and tick/cross | UPGRADE | Memory, UX, Technical | Fewer "did you mean…?" each week, and a safety net for speech errors | 2–3 h |
| **8** | **Lesson plan from memory + visible "AI outage" ladder.** One reflect call per task returns: steps to skip, hint level per step, which warning to give, memories cited. Taps then run locally. A status bar shows each service falling back | NEW | Technical, Memory | She never waits in silence, and the demo survives an outage | ~½ day |

**Total ≈ 25–35 Claude Code hours.** This only fits if we make the cuts in section 10 and run 2–3 Claude Code sessions in parallel in Band.
**If time runs short: protect 1, 2, 4 and 5**, and build the light version of 3.

### Four features the team chose to add (promoted from second tier)
| # | Feature | Raises | Effort |
|---|---|---|---|
| **A** | **The grandchild's own voice for prompts** (section 8A) | UX, Impact | 2–3 h |
| **B** | **Practice mode with pretend money**, with memory deciding when she is "ready for the real thing" (section 8B) | UX, Impact, Memory | ~½ day |
| **C** | **"Sahay's Promises" + "What Sahay remembers about me"**: directives, Memory Defense, "forget this", voice consent (section 9B) | Technical, Impact | ~½ day |
| **D** | **Family approval modelled on RBI's "trusted person"**: Telegram Approve/Decline + a "turn on your Stop Switch" task (section 9A) | Impact, Innovation | ~½ day |

> ⚠️ **Scope check:** these add about **1½–2 days of Claude Code time** on top of the 25–35 hours above. That only fits with **2–3 parallel Claude Code sessions in Band**. **If Day 3 runs late, move features 6, 7 and 8 down to second tier first.** Keep 1, 2, 4, 5 and A–D.

### 8A. The grandchild's own voice for prompts
- **Idea:** the grandchild records short clips **once**, e.g. *"Ammamma, now press the green button"*, *"Super, Ammamma!"*, *"Don't worry, nothing is broken"*. Sahay plays the right clip at the right step, **as often as needed**.
- **Why:** 52% of urban elders learn from grandchildren, but **71% say young helpers are impatient** and **49% say they explain too fast**. Sahay keeps the family's warmth and removes the impatience. It never sighs and never rushes.
- **How:**
  - A **"Record your voice" page** on the family dashboard lists about **15–20 lines** to record (each step type, praise, comfort, the lost rescue).
  - Each clip is tagged to a step type. If a clip exists, Sahay plays it; otherwise it falls back to the pre-recorded Sarvam Telugu voice.
  - Memory notes which voice she responds to best ("taps faster after Arjun's voice"), and the dashboard shows it.
- **Rules:** **real recordings only, never AI voice cloning**, and recorded with the grandchild's consent.
- **For the demo:** a teammate who has a grandparent records the clips for real.

### 8B. Practice mode with pretend money
- **Idea:** a **practice version of the DemoBank payment app** that uses **pretend money**. Nothing real can go wrong, so the fear goes away (51% of elders fear making mistakes).
- **Clearly different:** a big **"PRACTICE" watermark** and a different background colour on every practice screen, so she never confuses it with real money.
- **How memory decides "ready for the real thing":**
  - Every practice run is stored: steps done alone, slips, hesitations, especially at the **risky steps** (payee, amount, PIN screen).
  - **Ready rule (a design default, not a research value):** **3 practice runs in a row done alone, with no slips at the risky steps.**
  - Then Sahay says: *"You're ready! Shall we send a real ₹10 to chinna, with me watching?"*
  - If she slips during the real attempt, Sahay gently suggests one more practice round. That is stored too.
- **Family dashboard:** each money task shows **Practice → Ready → Doing it for real**.
- **"Why?" chip on the ready message:** *"3 practice runs alone, no slips at the amount step"*.

### Still second tier (only if we are ahead at the end of Day 2)
- **Partner Insights page** — anonymised "where seniors get stuck", scams stopped, calls avoided × an **editable** cost per call. ~½ day
- **Teaching-quality bundle** — help rises right after a slip and falls after a success; hint wait-time grows with skill; money steps "soft-locked" so stray taps do nothing; warnings fade then "retire". 4–6 h

### Free wins (under an hour each — just do them)
- **Adult register, no baby talk.** Patronising "elderspeak" roughly **doubled resistance to care** in a nursing-home study. Praise the **action** (*"you found the camera button yourself"*), blame the **design** for errors (*"these two buttons are too close together"*). **Never say "wrong".**
- **The "slower" button adds pauses between short chunks** — it does NOT slow the voice. Slower synthetic speech *worsened* word recognition at every age. Remember her chosen pace.
- **Load the interview findings as seed memories** ("she calls WhatsApp the green app"). This is exactly the "realistic data" the brief demands.

---

## 9. Safety net: the scam moment

**The scenario (current, recognisable):** a fake officer messages — *"CBI. Do not tell anyone. Send ₹30,000 to this number."*
*"Don't tell anyone" is the line every digital-arrest script uses.* Telangana cases ended well only when the victim told somebody.

**Sahay's response:**
- A spoken **STOP** that **cites her memory**: *"This is not a known number. You have never sent more than ₹2,000. This is the second fake-police message this month."*
- One-tap **"Call Chinna"** and **"1930"** (the national cyber-fraud helpline).
- A **kind** Telegram alert to family: *"Amma did the right thing by stopping"* — never worded like surveillance.

> 🔒 **Fixed rules decide the STOP** — unknown number, amount far above her usual, "don't tell anyone", a request for an OTP or an app install.
> **The AI only words the warning.** Scam text is written by the attacker, so an AI that *decides* can be manipulated by that text. **Do not build an AI "guardian" that judges scams.**

**Other current patterns to mention:** fake "KYC" calls that get seniors to install AnyDesk · fake pension/life-certificate calls asking for an OTP.
**Rules:** Sahay only guides and never presses Pay. **PINs, OTPs and account numbers are never stored.**

### 9A. Family approval modelled on RBI's "trusted person"
**Idea:** for a **large payment to a new payee**, Sahay pauses and asks a chosen family member (her "trusted person") to approve first.

1. Amma starts sending, say, ₹15,000 to a number that isn't in her memory. Sahay: *"This is a new person and a big amount. Let's ask chinna first."*
2. Arjun gets a **Telegram message with Approve / Decline buttons**, showing the amount, the payee, and **why** Sahay paused, with "Why?" chips from memory.
3. **Approve:** she continues, and the payee is remembered as trusted. **Decline, or no answer within 1 hour:** the payment stays stopped and Sahay explains kindly.
4. Every decision is stored, so Sahay learns her trusted payees and normal amounts.

- **Trigger rule (fixed, not the AI):** a new payee **and** an amount far above her usual. The family chooses the threshold.
- **"Turn on your Stop Switch" task:** a guided task in **DemoBank** that teaches her to turn on the bank's **Stop Switch**, which instantly blocks all outgoing payments. She learns it before she needs it, and it uses the same finger, voice and memory as every other task.
- **Why it matters for the pitch:** RBI's draft rules require a trusted person to approve risky transfers within one hour, plus a Stop Switch, mandatory from **1 Jul 2027**. The draft **excludes UPI**, and Sahay's family approval covers UPI too.

### 9B. Trust and privacy: "Sahay's Promises" and "What Sahay remembers about me"
- **"Sahay's Promises" page,** spoken in Telugu with big icons:
  - *"I will never ask for your PIN, OTP or money."*
  - *"I will never press Pay for you."*
  - *"I tell your family only what you agree to."*
- **The promises are real rules in Hindsight:** stored as **directives** (hard rules attached to her memory bank). They then show up in reflect's citations, e.g. the chip *"Rule: never share an OTP"*.
- **"What Sahay remembers about me" page:** her memory in photos, icons and voice (her people, her slips, her progress). She can listen to it, and the family can read it.
- **"Forget this" button:** deletes a whole session's memories. Hindsight supports deleting by session.
- **Memory Defense switched on:** Hindsight's filter for 45 kinds of secrets and personal data. **Our own PIN/OTP filter stays on too**, because nobody has checked whether Memory Defense catches a bare 4–6 digit PIN (Day 1 check).
- **Consent by voice:** *"Can I tell Arjun when something looks risky?"* Her "yes" is recorded with a timestamp, and she can change her mind any time. This replaces the old Settings page.
- **Why it matters:** India's DPDP privacy law's main obligations start around May 2027, and judges will ask about privacy. This page answers it on screen, in 5 seconds.

---

## 10. What we are CUTTING (to pay for section 8)

> The brief: *"a polished agent that does one thing brilliantly beats a sprawling prototype that does five things poorly."*

| Item | Verdict | Why |
|---|---|---|
| **Screenshot upload + AI vision finds the button** | **CUT** → future plans | No published accuracy score for Gemini 3 Flash button-finding, one report of it getting *worse*, and free quotas reportedly cut to as low as 20/day |
| **Family "Record a task"** | **CUT** → future plans | A whole new authoring flow that would have to generalise |
| **Hindi** | **Downgrade** — only after Telugu is perfect | Doubles the voice pack and the native-speaker checking |
| **Weekly digest + Settings page** | **Replace** | One "what changed this week" **Telugu voice note** if time allows. Consent moves into "What Sahay remembers" |
| **UPI collect-request trap** | **REMOVE** | It no longer exists (section 0) |
| **5 tasks + 20-screenshot library** | **Shrink** | **2 tasks fully guided** (video call, send money) + lost rescue + scam moment. Library: 2–3 tasks × 3–4 screens |
| **An AI "guardian" that decides what is a scam** | **Don't build** | Prompt-injection risk (section 9) |
| **Knowledge banks, bank templates, "memory X-ray" drawer** | **Skip** unless idle | Judges cannot see them in 60 seconds |
| **Festival helper, medicine reminders, life-certificate simulator, quiz game, fridge-card PDF** | **Future-plans slide** | The life certificate is a great *pitch* line (1.91 crore filed in Nov 2025, done once a year so everyone forgets the steps) but needs a whole new simulated app |

**Freeze features at the end of Day 3.** Any idea after Day 2 goes to the future-plans list.

---

## 11. Who does what: tools, AI and humans

| Who / what | Job |
|---|---|
| **Claude Code** | Writes **all the code**, in **2–3 parallel sessions inside Band** (lead · phone UI · memory) |
| **Groq `gpt-oss-120b`** → `gpt-oss-20b` → `qwen3.8-27b` | ⚠️ **Only two jobs:** (a) sort her speech into a **fixed list of ~5 intents** using Groq's **strict JSON mode**, (b) optionally reword a line **we already wrote**. **It never picks the next step** |
| **Sarvam Saaras** | **Main** speech → text (Telugu + Telugu-English mixing). ₹0.49/min |
| **Groq Whisper** | Backup speech → text only, forced to Telugu |
| **Sarvam Bulbul v3** | Telugu voice. **Pre-record every scripted line**; live TTS only for names and amounts |
| **Hindsight Cloud** | Memory. Promo code **MEMHACK1218** = $50 credit |
| **Telegram bot** | Family alerts and shared picture guides |
| **Band AI Desktop** (required) | The room where our 2–3 Claude Code sessions work, with the 4 of us approving changes. Audit trail + cost per agent = screenshots for the video |
| **Humans (us)** | Accounts and keys · grandparent interviews · real-app screenshots · judging the Telugu voice · testing · the demo · each member's article, post and video |

> ⚠️ **The old line "one coding AI avoids conflicts" works against the tool the brief requires.** Band is for running a crew. Use it that way.
> **Bonus story:** Hindsight has a coding-agent integration, so our Claude Code crew can remember team decisions too → *"memory used twice"* for the articles.

### Why the LLM must not pick steps
Developers report `tool_use_failed` errors with gpt-oss tool calling. Groq's **strict JSON mode always returns valid JSON** on gpt-oss models, but **cannot be combined with tools or streaming**. A fixed step engine built from our task files decides every step, hint level, right/wrong tap, and when she is lost. This also directly answers the brief's warning to *"handle function calling errors."*

---

## 12. Technology

- **Website:** React + Tailwind — the simulated phone, animations, dashboard, charts.
- **Server:** Python + FastAPI — step engine, memory, picture-guide drawing (Pillow), voice.
- **Memory:** Hindsight Cloud.
- **Hosting:** Vercel (site) + Render (server). ⚠️ **Render's free tier sleeps after 15 min, takes ~1 min to wake, and loses local files.** Deploy on **Day 2** and **warm it up before judging**.
- **Installed on the build laptop:** Node 26.15.0 · npm 11.21.3 · Git 2.56.1 · Python 3.12.10.

```
backend/  step engine, task maps, memory service, picture-guide maker,
          safety rules, voice, replay simulator
frontend/ simulated phone + apps, finger/arrow animations, picture-guide viewer,
          family dashboard, Notebook slider, learning chart
data/     personas, family, routines, real-app screenshots + button positions,
          seed memories from the grandparent interviews
README    how to run it, architecture, "How Hindsight memory is used"
```

### The real-phone path (only if we are ahead on Day 3)
1. **Cheapest proof first:** plug an Android phone in by USB with USB debugging on. Android's `adb` tool dumps a real screen's buttons and positions to a file → **real WhatsApp button positions for picture guides, with no app to build.** This replaces the manual screenshot-marking job.
2. **Only if that works:** a minimal Android helper app (Kotlin, built in Android Studio) that does three things — **read** the button list, **draw** the circle and finger, **report** taps to our server. The server, memory and teaching logic are unchanged.
3. **Catch:** on Android 13+, a sideloaded app has its Accessibility toggle greyed out. Open the app's info page → ⋮ → **"Allow restricted settings"** first.
4. **Give this to one separate Claude Code session in Band, and drop it if it is not working by the end of Day 3.**

---

## 13. Proving it learns (the chart)

We replay **3 weeks (~40 sessions)**, with memory and without. ⚠️ **Never let the replay call Groq** — mock the AI.

**But a simulated grandmother improves partly by construction**, because we wrote her learning rule. So add **agent-side lines that depend on what memory actually contains**:
- **Warning hit-rate** — the share of her slips Sahay predicted *in advance*
- **Understood-first-time rate** — requests handled with no clarifying question
- **Retention after a gap** — first-try success when she comes back

**Label clearly which lines are simulated.** Then run a **tiny real pilot: 2–3 grandparents × 3 short sessions**, and put it beside the simulated chart. Even three real people beat no evidence. (An earlier Hindsight entrant showed **no metrics at all** — a measured before/after is how we stand apart.)

---

## 14. The 90-second demo

| Beat | Time | What judges see |
|---|---|---|
| **Hook** | 0–10 s | *"Seniors lost ₹4,005 crore in 2025. Amma can't read this screen."* A short clip of a real grandparent (with consent) |
| **Day 1** | 10–25 s | Telugu request *"video call chinna"*. His **photo appears with a tick**. Full finger guidance. She slips onto Recents → *"nothing is broken, tap the star"*. A chip reads **"Other elders often slip here"** |
| **Day 12** | 25–40 s | Same request, **one hint**. A pre-warning carries the chip **"seen 5 times, last Sunday"**. She finishes alone. Confetti + the grandson's recorded *"Well done, Nani"* |
| **Notebook** | 40–48 s | The slider moves Day 1 → Day 12. *"Doesn't know where Favourites is"* becomes *"Finds the star alone; still slips onto Recents ~1 in 4; warn at step 2"* |
| **Memory OFF** | 48–53 s | The same request → long generic steps again |
| **Amma vs Nanna** | 53–58 s | Split screen: same request, different help |
| **Scam** | 58–80 s | *"CBI officer: don't tell anyone, send ₹30,000."* Red STOP citing the rule (**"Sahay's Promise"** directive) **and her memory**. She taps "Call Chinna". **A real phone buzzes** with a Telegram **Approve / Decline** message. Arjun taps **Decline** → *"Amma did the right thing"* |
| **Close** | 80–90 s | Dashboard + chart, then **one** business sentence |

### Protect the demo as if it will fail
- **Pre-built memory banks** — the Day 1 / Day 12 / OFF switches only change which bank is in use
- **A recorded backup video** with English subtitles burned in
- **Pre-recorded Telugu voice pack** for every scripted line
- **A wired microphone or headset**
- **Picture-tile fallback** for every voice action
- **A Groq key nobody uses for development**
- **Check Sarvam credits before going on stage** (they fail with HTTP 402 when empty)
- **Warm-up ping 10 minutes before judging** (Render cold start)
- **A filler sound within 300 ms** of every mic press, so she never waits in silence
- **One narrator** (QA & Demo Lead) rehearsed against a stopwatch + **a second person who owns Q&A** on memory, safety and policy

---

## 15. The business case (keep it to ~15 seconds in the pitch)

**Why now:** RBI's Nov 2026 draft rules require a **"trusted person"** to approve risky transfers within an hour, plus a **"Stop Switch"**. Mandatory from **1 Jul 2027**. Banks become liable for negligence losses from **1 Jan 2027**. The draft **excludes UPI** from the trusted-person rule — which is exactly the gap our family alert covers. Reported digital-payment fraud rose from **₹551 crore (2021) to ₹22,931 crore (2025)**.

**"Would someone pay $50/month?" — answer at the institution level.** The average senior fraud complaint in 2025 was ~**₹3.87 lakh**. At an assumed **₹30 per active senior per month**, 1,000 seniors cost ₹3.6 lakh a year — **less than one prevented fraud**. And because help fades as they learn, **our cost per user falls over time**. *(These prices are our assumptions — label them that way.)*

| Buyer | Why they pay | Speed |
|---|---|---|
| **Elder-care companies** (Anvayaa is Hyderabad-based) | Adds a "digital independence" tier their plans lack. Emoha charges ₹1,999–₹10,999/mo and lists **no** tech help | **Fastest** |
| **Banks** (start regional / co-op / small-finance) | Fraud losses, the 2027 controls, negligence liability. HDFC already ran 16,600+ awareness workshops in FY24 | Slow, biggest contracts |
| **UPI apps / NPCI** | UPI Circle needs seniors to actually adopt it | Medium |
| **Telecoms** | Scam protection retains customers (Airtel launched OTP fraud alerts in Feb 2026) | Medium |
| **Families / NRI children** | Peace of mind | Fast, low price — a channel, not the revenue |

**Path to adoption (one slide):** Pilot Jan–Mar 2027 with a Hyderabad elder-care company or regional bank, **200–500 Telugu-speaking seniors** → paid B2B2C Apr–Dec 2027, per active senior per month → scale as RBI's controls go live.
**Three pilot metrics (as hypotheses):** time to independence · repeat "how do I…" calls per senior · risky payments stopped.
**The line:** *"Families install it, banks sponsor it, memory keeps them."*

> **Claim no partnerships.** Dress the simulated payment app as a fictional **"DemoBank"** — never a real bank logo.

### Objections judges will raise
| Objection | One-line answer |
|---|---|
| **Privacy (DPDP)** | "Amma owns her data. She consents by voice in Telugu, can see what Sahay remembers, and can make it forget. PINs, OTPs and account numbers are never stored." |
| **Payment liability** | "Sahay never starts or authorises a payment — she taps Pay. Our family alert mirrors RBI's trusted-person rule and also covers UPI, which the draft leaves out." |
| **Platform policy** | "We teach instead of acting. Banks embed Sahay in their own app, so no screen-reading permission is needed." |
| **Wrong guidance** | "Steps come from verified task maps, arrows are drawn in code, and the LLM only words the sentence." |
| **Trust** | "Sahay arrives under the bank's or the family's name, and it never asks for money, a PIN or an OTP. It teaches seniors that same rule." |
| **Why not Gemini Live?** | "Gemini does the task for you and forgets you. Sahay teaches you and remembers you. Watch Day 1 versus Day 12." |

---

## 16. How we score on each criterion

| Criterion (weight) | Why we score high |
|---|---|
| **Innovation (30%)** | Not a chatbot. Voice + finger + picture guidance for people who **cannot read**, that **teaches instead of doing**. Plus the thing nobody else did: **learning across many elders** (feature 3) |
| **Hindsight memory (25%)** | Beliefs that visibly change (Notebook slider), **every decision citing its evidence** (Why? chips), a community bank, **directives as visible safety promises**, memory deciding when she's **ready for real money**, a **"forget this"** button, forgetting and refreshing. ON/OFF toggle + a measured chart |
| **Technical (20%)** | Deterministic step engine with the LLM boxed into strict JSON · visible fallback ladder · PINs/OTPs never stored, with a test proving it · mocked-AI replay · tests |
| **User experience (15%)** | Voice-first, no reading, adult register, photo confirmation, an emotional 90-second story |
| **Real-world impact (10%)** | ₹4,005 crore of senior fraud in 2025 · RBI's 2027 controls · a named pilot path and buyer |

---

## 17. Team roles

| Role | Responsibilities |
|---|---|
| **1. Product Lead** | Runs the Band room, instructs the Claude Code sessions, keeps scope tight, **enforces the Day 3 feature freeze** |
| **2. Elder Experience Lead** | Interviews grandparents, **collects the seed memories** (her words for apps), takes the real-app screenshots, runs the **2–3 person real pilot**, and gets a grandchild to **record the voice clips** (with consent) |
| **3. QA & Demo Lead** | Tests everything *as if you cannot read*, **runs real Telugu recordings through Sarvam on Day 1**, owns the demo script, narrates |
| **4. Content Lead** | Coordinates each member's **article, social post and video**. Owns Q&A on memory, safety and policy. Clips of real grandparents (with consent) make the strongest content |

---

## 18. Schedule (revised)

| Day | Claude Code builds | The team does |
|---|---|---|
| **Day 1** | Project setup, Hindsight connection, Groq strict-JSON intent sorting, **task maps**, the step engine, basic teaching loop | ⚠️ **Reality-check morning** (section 19) · accounts and keys · install Band · **interview grandparents** · take screenshots · **record the grandchild voice clips** (15–20 lines) |
| **Day 2** | Simulated phone + apps, finger/circle animations, wrong-tap correction, picture guides · **DEPLOY ONLINE** · **build the Day 1 / Day 12 / OFF memory banks** | Test every flow, report bugs, draft the demo story |
| **Day 3** | Features **1, 2, 4, 5** + **A–D** (grandchild voice, practice mode, Promises/forget, family approval) → then 6, 7, 8 if time · dashboard · learning chart · tests · README · *(real-phone path if ahead)* | Rehearse, start the articles, **run the 2–3 person real pilot** |
| **Day 3 end** | 🔒 **FEATURE FREEZE** | |
| **Day 4** | Polish and bug-fixes only | Record the demo video, finish all content, final rehearsal |

---

## 19. Day 1 reality-check morning (do this FIRST)

The tools under this plan changed while we were writing it. Find out on Day 1, not Day 4.

- [ ] **Groq console → Limits page.** Is it really 100 requests/day? Is that free or Developer? **Consider paying for Developer.**
- [ ] **Sarvam:** run **10–20 real recordings** from the grandparent interviews through it. Does it actually understand elderly Telugu?
- [ ] **Hindsight (30 min):** do replayed slips really consolidate into clean observations like *"slips onto Recents"*? **Features 1 and 2 both depend on this.**
- [ ] **Memory Defense:** does it catch a bare spoken 4–6 digit PIN? **Keep our own PIN filter regardless.**
- [ ] **Band:** does it run on Windows? **Ask the organisers what "use Band" actually requires.**
- [ ] **Ask the organisers** for the Content Guide link.
- [ ] **Top up Sarvam credits** (free credit is small — ₹100 per the docs).

---

## 20. Submission checklist

- [ ] GitHub repo with clean, documented code
- [ ] Demo video + **recorded backup** with burned-in English subtitles
- [ ] Live demo (warmed up 10 minutes before)
- [ ] **"How Hindsight memory is used"** in the README and the pitch
- [ ] **Every member:** an article, a social post and a video
- [ ] Built with **Hindsight** · **Band AI Desktop** visibly used (screenshot the task board and audit trail)
- [ ] **Two 10-second clips for the video:** the Hindsight memory graph linking Amma → chinna → Sunday calls, and the Band room's task board

---

## 21. Still to settle

1. Final name — "Sahay" is a working name. The **title must not contain "tutor"** (section 2).
2. Which 2 tasks? Suggested: **video call** + **send money**.
   ⚠️ **"Check pension" is risky for Andhra Pradesh:** ~53 lakh NTR Bharosa pensioners get **cash at the door**, and only ~9.34 lakh are paid into bank accounts. For most AP elders, "did my pension come?" is not a bank-SMS task.
3. Telugu only, or Hindi later?
