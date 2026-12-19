# Sahay: memory-powered digital onboarding and scam shield for people aged 60+

> Amma says *"video call chinna"* in Telugu. Sahay lights up the right button on her phone and speaks one short line. **She taps. Sahay never taps for her.**
> Every day Sahay remembers a little more about how she learns, so every day it says a little less. And when a fake "CBI officer" tells her to send ₹30,000 and tell no one, Sahay stops her and calls her family.

Sahay helps grandparents use a smartphone, **including grandparents who cannot read**. A simulated Android phone in the browser shows a glowing spotlight and an animated finger on the right button. **Hindsight memory** makes the help fade: full guidance on Day 1, one well-timed warning on Day 12. Every hint, warning and STOP has a **"Why?" chip** that shows the memory behind it. **Fixed rules, never an LLM,** stop scams, alert the family on Telegram, and ask a trusted family member to Approve or Decline a large payment to someone new.

Seniors in India reported **₹4,005 crore** of fraud losses in 2025 ([The CSR Journal](https://thecsrjournal.in/over-1-lakh-senior-citizens-4-63-lakh-women-reported-financial-cyber-fraud-complaints-2025/)).

*Everything about Amma, Nanna and their family is fictional or simulated. "DemoBank" is a made-up bank. No real bank names, logos, PINs or personal data.*

### Innovation
There is no chat box at all. Sahay sees her screen, points at one button and speaks one short line in Telugu; she never types or reads, and the LLM never makes a decision.
And when traps occur , family will be notified by Telegram bot

### Hindsight memory
Memory decides how much help she gets: every step is spoken on Day 1, and by Day 12 only one warning is left, just before the slip she made 5 times. It also learns her own words ("call the boy" = video call Chinna) and what she usually sends each person.

### Technical
All 888 backend tests pass, a golden test replays the whole demo, and every outside service falls back step by step, down to fully offline.

### User experience
Built for someone who cannot read: photos, colours, shapes and her own words, never "wrong", no time limits. We showed it to a team member's grandmother, and she loved it.

### Real-world impact
Seniors in India lost ₹4,005 crore to fraud in 2025. Families and banks have a reason to pay, and a read-only Android companion can bring the same engine to her real phone.

## Try it
- **Live demo:** https://hackwithhyd4-o.vercel.app (tap Amma's face). Presenters: add `?director=1` or press **D** for the Demo Director, which jumps to any beat.
- **Backend:** https://hackwithhyd4-o.onrender.com/api/health (free tier: it sleeps when idle, so open this a minute before a demo).
- **Code:** https://github.com/Charvitha4608/hackwithhyd4.o
- **Demo video:** _add the link_
- **Articles:** [I gave my agent one job, and Hindsight the rest](https://dev.to/ramireddyruthvika/i-gave-my-agent-one-job-and-hindsight-the-rest-34ad) · 
[Hindsight is not a database, and I learned it twice](https://dev.to/ramireddyruthvika/hindsight-is-not-a-database-and-i-learned-it-twice-1610)
- **Post:** [Sahay on r/SideProject](https://www.reddit.com/r/SideProject/s/jy3fjznFDY)

The site has one page per audience, so a grandparent never sees judge tools:

| Page | For | Address | What is on it |
|---|---|---|---|
| Grandparent view | Amma, Nanna | `#/` then `#/phone` | Only the phone and Sahay's dock, sized to the window, with small names under every icon in her language. A press-and-hold button in the corner leads to the family page. |
| Family page | her family | `#/family` | Safety alerts, progress, practice, people and consent, "Teach Sahay", recording a familiar voice, Sahay's Promises |
| Demo | judges | `#/demo` | The phone at real size plus the judge column: what she said and how it was understood, the memory recalled and retained, why a STOP fired, the screen as Sahay reads it |
| Memory | judges | `#/dashboard` | The Notebook (Day 1 → Day 21), skill levels, memory ON vs OFF |
| Compare | judges | `#/compare` | The same request for Amma and Nanna, planned from two different memories |

---

## 1. Innovation: beyond chat

Most "AI for seniors" ideas are a chatbot with a bigger font. A person who cannot read cannot use a chatbot. Sahay is a different kind of agent:

| A chatbot would… | Sahay instead… |
|---|---|
| wait for a typed question | listens to her speak Telugu (or lets her tap a photo). **She never types and never reads.** |
| answer with a paragraph | **points**: a glowing spotlight and an animated finger on the exact button, plus one short spoken line ("the green round button with the camera, bottom right") |
| give everyone the same answer every day | **plans each session from her memory**: help fades as she learns, and it warns her just before the slip she keeps making |
| decide everything with the LLM | gives the LLM **one job**: turn her words into one item of a fixed intent list (strict JSON). The next step, the hint level, whether a tap was right and whether something is a scam are all **deterministic code** |
| "just do it for her" | **never taps and never presses Pay**. She learns by doing, and on the PIN screen Sahay goes blind |
| read the scam message to explain it | **never sends scam text to any LLM**. Fixed rules STOP it, and the family gets a Telegram alert |

![Day 1: the simulated phone's home screen with a glowing outline and an animated finger on the green phone app; Sahay's dock on the right has big round buttons for speak, repeat, slower, show me, call Chinna and take me back](docs/images/day1-guidance.png)

*Day 1: Sahay points at the green phone app. No text to read: icons, photos and one spoken line.*

**Sahay sees the screen the way Android's TalkBack screen reader does.** `readScreen()` returns element ids, roles, icons and positions, never message content. That keeps the agent grounded in what is really on the screen, and it is also what makes the real-Android path in section 5 a small step for the engine.

**Every intent is confirmed with a big photo and a tick.** Sahay never reads a transcript back to someone who cannot read it.

## 2. Hindsight memory: Sahay clearly improves over time

### Amma, Day 1 → Day 12: the same request, two very different sessions
Amma asks for the same thing both days: *"video call chinna"* (Chinna is her grandson).

| Step | **Day 1** (empty memory) | **Day 12** (memory of 15 sessions over 11 days) | What memory knew |
|---|---|---|---|
| Open the phone app | full spoken direction + finger | **silent**: she just does it | 12 successes, 7 of them with no help |
| Find the star (Favourites) | full direction; she taps the clock icon right next to it; a calm rescue; a community chip: "other elders often slip here" | **one spoken warning *before* she taps**, with her own chip: **"seen 5 times, last Sunday"** | she slipped onto the clock icon (Recents) on 25, 27, 28 and 29 Nov (twice on the 29th) |
| Tap Chinna's photo | full direction + finger | **silent** | 12 successes, 10 with no help |
| Tap the video button | full direction + finger | "you know this one", and only if she pauses for 7 s | 12 successes, only 2 with no help, so a light touch stays |
| End | Sahay helped her through | **she finished alone**: celebration | |

![Two phones at the same step, Day 12. Left, memory ON: the star tab has an amber warning outline and the phone shows a chip with a person icon and the number 5. Right, memory OFF: the same star tab with a plain blue pointer, no warning and no chip](docs/images/day12-memory-on-vs-off.png)

*Captured from the live site: the same step on Day 12, memory ON vs OFF.*

**Same request, memory OFF:** back to full help on every step, no chips, and **0 Hindsight calls**.
**Same request, different person** (`#/compare`): Nanna gets **no** star warning, because he never slipped there. His struggle is typing amounts, and his memory shows that.

These numbers come from Amma's real scoreboard, `data/state/sahay-amma-day12.json`. The golden test checks the Day-12 plan beat by beat.

### What Hindsight wrote about Amma, in its own words
On Day 3, Hindsight's mental model "How Amma learns", built only from the retained event lines, said this (unedited, from [data/notebook/amma/day_3.json](data/notebook/amma/day_3.json)):

> *"During a task to find the star icon, the design of the interface led her to tap the clock icon (the Recents button) instead. In these instances, a quick intervention (such as a hint provided after about 5 seconds) is enough to bring her back on track … she does not need heavy instruction, but rather small nudges to help her distinguish between similar-looking or closely placed icons."*
>
> **Based on:** "Amma completed the 'find_star' step in the 'video_call' task on the 'phone' app with help. | When: 2026-11-25"

![The Notebook on Day 3: a Day 1 to Day 21 slider set to Day 3, and two Hindsight mental models, "How Amma learns" and "Amma's usual slips", with every new belief highlighted in green and the Day 1 placeholder struck through; each model ends with its "Based on" observations and their dates](docs/images/notebook-day3.png)

Hindsight found her one real weakness from scattered session logs, cited its evidence with a date, and **blamed the design, not her**. That is exactly the tone Sahay's Promises ask for. The family reads this as the **Notebook** (`#/dashboard`), and a slider moves it day by day.

### The numbers: memory ON vs OFF
From `data/metrics/chart.json`: the real engine replayed with the fictional Amma persona, memory ON vs OFF (seed 7). Values are averages over her last 7 sessions (days 12–20) unless noted.

| Measure | Memory ON | Memory OFF |
|---|---|---|
| Steps where Sahay had to speak a direction | **37%** | 100% |
| Steps done right first time, without help | **89%** | 47% |
| Help needed on the first session after days away (day 19) | **25%** | 100% |
| Usual-slip steps passed without slipping | 100% | 100% |
| Calls per session (voice lines + speech/intent + memory) | **10.6** | 11.4 |

![Memory ON vs OFF chart: with memory ON the share of steps needing a spoken direction falls from 100% to 37% on average in her last week; with memory OFF it stays at 100%](docs/images/memory-on-vs-off.png)

*The Memory page (`#/dashboard`, tab "Memory ON vs OFF"). Every series is labelled simulated: the persona's slip rates were chosen to tell the story. A real pilot line appears once `data/metrics/pilot.json` exists.*

Memory also **makes Sahay cheaper as she learns**: once she knows the steps, fewer lines are spoken, so a memory-ON session ends up making fewer calls than a memory-OFF one.

### Sahay learns what Amma means
Grandparents rarely say "video call Chinna". They say *"call the boy"*. The first time, Sahay does not understand, so it shows picture tiles and she taps Chinna's photo. **That one tap teaches Sahay her phrase.** The next time she says *"call the boy"*, Sahay shows Chinna's photo straight away, with a chip: *Learned from you: "call the boy" means a video call with Arjun.*
- It learns only from **her own choice** (the tile she tapped), never from a guess.
- It never learns an amount: "send 500 to the boy" is remembered as "send to the boy".
- It is still confirmed with a big photo and a tick, and the LLM never sees the learned words.
- With memory OFF, it learns nothing and uses nothing.

### Sahay remembers what is normal for her
Memory makes the scam shield personal. By Day 12, Amma has paid Chinna 3 times: ₹1,000, ₹2,000 and ₹500. If someone gets her to send **₹20,000 to Chinna**, the new rule **R7 "unusual for this person"** fires. Sahay asks the family to Approve or Decline, and the Telegram message goes to the real Chinna: *"Amma wants to send ₹20,000 to Arjun. Why you are asked: You usually send Arjun up to ₹2,000 (3 payments); this is ₹20,000."*
**Same payment with memory OFF: allowed,** because Sahay has no history to compare with. ₹1,500 to Chinna is allowed either way.

### Why Hindsight, and not just a counter?
A counter knows "slipped 5 times". **Hindsight knows the story behind it.** It knows which icon she tapped, what it sits next to, how long the rescue took and on which day. Across sessions it merges that into dated observations with a `proof_count`. That gives Sahay things a counter cannot:
- the **"Why?" chips** ("seen 5 times, last Sunday"), each carrying the ids of the Hindsight observations behind it;
- the **Notebook**: Hindsight mental models a family member can actually read;
- **family knowledge** the family teaches it ("Teach Sahay"), kept in a family bank;
- a **community bank** of de-identified patterns, so even a newcomer gets a Day-1 warning ("other elders often slip here");
- **scam history**, so a STOP can say "second fake-police message this month";
- **her own words**, learned from the tile she chose, so Sahay understands her better every week;
- **what she usually sends each person**, so a sudden huge payment to a familiar name gets a second look;
- **forgetting on request**: the family can delete a session.

The number that drives the spoken warning comes from a deterministic scoreboard built from the **same events** we retain to Hindsight. That is deliberate: a safety warning must be reproducible and testable, and it must still work if the memory service is down.

### Every Hindsight feature we use
| Hindsight feature | What Sahay does with it |
|---|---|
| **Banks** | `sahay-amma-day1`, `sahay-amma-day12`, `sahay-amma-day21`, `sahay-nanna-day12` (demo banks, one per story day, **read-only at runtime**) · `sahay-<elder>-live` (scratch bank for live sessions; Director → Reset clears it) · `sahay-family-reddy` (people, nicknames, routines) · `sahay-community` (de-identified patterns only). A Day-N bank holds what she did on days 1…N−1. |
| **Retain** | One call per finished session, to the live bank only (also one line each for a STOP outside a session, a "Teach Sahay" family fact and an approval outcome). Each item is one English event line, e.g. *"Amma (task video_call, app phone) tapped the clock icon (Recents) next to the star at step find_star; rescued after 9 s; hint level 1."* `document_id = session-<id>` (re-runs replace, never duplicate), `timestamp` = the **simulated** day, tags `elder:`, `app:`, `task:`, `kc:`, `event:`, `source:`, and `observation_scopes` per elder and per skill so observations merge cleanly. |
| **Recall** | **Only at task start:** at most one recall per bank, all in parallel (observations, budget `low`, strict elder tag; the community bank by app tag). A scam check outside a session does the same once. Never inside the tap loop, so a tap never waits on the network. |
| **Observations → "Why?" chips** | Hindsight has no "opinion" type, so Sahay recalls **observations**; the judge Memory panel shows each one with its `proof_count` and date. A chip carries the observation ids behind it (`memory_ids`); its count and date come from the scoreboard, so the chip reads the same when memory is offline. |
| **Mental models → the Notebook** | Four models per elder: "How Amma learns", "Amma's usual slips", "What Amma does alone", "Amma's people and words". The replay saves a snapshot per simulated day, and the Notebook slider highlights what changed. |
| **Directives → Sahay's Promises** | Never ask for or keep a PIN, OTP or money · never press Pay · tell family only what she agreed to · adult register, never say "wrong". Directives shape what Hindsight writes; our code also *enforces* each promise, with tests. |
| **Retain → her own words** | When she teaches Sahay a phrase by tapping a photo, one line is retained: *"Amma said "call the boy" and chose Arjun (chinna) for a video call; next time Sahay understands these words."* (tag `event:word`, scrubbed, numbers never kept). |
| **Retain → payments per person** | Every completed payment is already an event line (*"Amma sent ₹500 to chinna with DemoBank."*); the scoreboard keeps the per-person history behind rule R7, and the approval outcome is retained without amount or payee. |
| **Delete document → "Forget this"** | The family can forget one session (live bank only). |
| **Memory ON/OFF** | OFF = **no Hindsight calls at all**, a fresh learner, no memory chips. The judge panel shows the call count. |

Three design rules around it:
- **`privacy.scrub()` guards every memory write.** It runs on every string and removes PINs, OTPs, account, card, Aadhaar and UPI numbers, including digits hidden with invisible characters or written in other scripts. We also request Hindsight Memory Defense on every bank, but on Hindsight Cloud it is Enterprise-only and its detectors miss Indian PINs, OTPs, Aadhaar and UPI IDs, so our own scrub is the real control.
- **No feedback loop.** Recalled memories, chips and prompts are never written back. A session's retain drops any line identical to a text recalled for that same session.
- **The demo banks are read-only at runtime**, so a rehearsal can never turn "seen 5 times" into "seen 9 times".

### The family page
The family sees Sahay's Promises (the same four directives that sit on every Hindsight bank) and can teach Sahay facts about her people and routines. A taught fact is scrubbed by `privacy.scrub()` and retained to her live bank, tagged `source:family`.

![Family page, Promises tab: never asks for your PIN, OTP or money; never presses Pay for you; tells family only what you agree to; speaks to you as an adult](docs/images/family-promises.png)

![Family page, Teach Sahay tab: a box to add a fact about Amma, with a privacy note that PINs, OTPs, account, card, Aadhaar and phone numbers are removed before anything is stored](docs/images/family-teach.png)

### Can be done with memory
1. **Every Notebook page written by Hindsight.** Today 1 of 8 pages (Amma, Day 3) holds Hindsight's own text; the others are templates built from the scoreboard. With a Hindsight Cloud credit top-up we re-run `--build-banks` with a longer wait for consolidation, so the Day 1 → Day 12 slider shows Hindsight's own words changing.
2. **Use `reflect` live, outside the tap loop.** For example an "Ask Sahay about Amma" box on the family page, or "What Sahay learned today" at the end of a session. Today nothing calls `reflect` while the app runs, so Sahay's Promises (the directives) shape only the Notebook text, not the live app.
3. **More screenshots of memory at work:** the judge Memory panel (recalled observations, `proof_count`, the Hindsight call count) and a "Why?" chip opened to "seen 5 times, last Sunday". We will capture them once the live site's Hindsight credits are topped up, so they show real recalls rather than the saved snapshot.
4. **One real learning trace (n = 1).** A team member does 3 sessions on the live bank with memory ON, and we show the chip appearing and `proof_count` rising: real evidence beside the simulated chart.
5. **The raw memory.** One real retained line shown next to the observation Hindsight turned it into (scrubbed), so judges can see exactly what goes in and what comes out.

## 3. Technical: built to survive edge cases

![Architecture: the browser phone sends screen and tap events to the FastAPI backend; the deterministic engine and safety rules decide; Groq only classifies intent; Hindsight is recalled at task start and retained at session end; Telegram alerts the family](docs/content/images/architecture.svg)

**All 888 backend tests pass** (run 20 Dec 2026), with fakes only: tests never call real Groq, Sarvam, Telegram or Hindsight. **The frontend typecheck and production build pass.**

![Backend test run: 888 passed, 1 warning](docs/images/pytest-run.png)

*The one warning is a library deprecation notice (Starlette's test client), not a failing test.*

| Area | Tests | Edge cases it covers (examples) |
|---|---|---|
| Scam rules | 152 + 14 | zero-width characters, full-width letters, Cyrillic look-alikes and "C.B.I." cannot sneak a keyword past the rules · a bank's own "never share this code" SMS must **not** fire · a STOP-flagged payee can **never** be approved, even after an earlier approval |
| Learned words | 17 | learns only from her tile choice, one-shot ids, never an amount, never overrides what the ladder understood, a tie between two meanings shows tiles, memory OFF learns and uses nothing, Reset forgets |
| R7 "unusual for this person" | 25 | exactly 3× is still usual, the ₹1,000 floor, one earlier payment is not a habit, new payees are never pooled, a STOP always wins, the new-payee flow is unchanged, memory OFF has no history |
| Privacy scrub | 72 | PINs, OTPs, Aadhaar, card and UPI numbers, including ones hidden with invisible characters or written in other scripts |
| LLM ladder | 86 | rate limits with and without `retry-after`, models down, off-schema JSON (wrong enum, `"nan"`, `"1e400"`, extra keys) → next rung · quotes in her words cannot break out of the prompt · her words are the **only** variable text sent |
| Data contracts | 140 | backend and TypeScript types stay identical |
| Telegram + approval | 50 | no answer within the timeout counts as declined · a decline is final · no digits of the amount in an alert |
| Engine | 50 | hint levels, forgetting, contingent help, money steps never go silent |
| **Golden demo** | 21 | plays every beat of [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) against the real app, and checks the demo banks and committed data never change |

Each of the 10 invariants in [AGENTS.md](AGENTS.md) has its own tests; [docs/ARCHITECTURE.md §10](docs/ARCHITECTURE.md) maps each one to the code and the tests. `scripts/e2e_smoke.py` starts its own backend and plays the demo over HTTP.

**Every outside service has a fallback ladder**, and the judge status bar shows which rung is in use:
- **Intent:** Groq `gpt-oss-120b` → `gpt-oss-20b` → `qwen3.8-27b` → keyword/alias match → picture tiles.
- **Speech in:** Sarvam `saaras:v4` → Groq Whisper (Telugu) → picture tiles. Empty Sarvam credits show as `credits_empty`.
- **Speech out:** the grandchild's recorded clip → the pre-rendered mp3 → subtitles only.
- **Memory:** Hindsight → the cached scoreboard + a "memory offline" badge.
- **Family alerts:** Telegram; without a token the STOP still shows.
- **Everything:** `SAHAY_FAKE_ALL=1` runs the whole app offline. It is also the stage's last-resort mode.

## 4. User experience: made for a grandparent

- **No text to read.** The phone shows only digits, photos and icons. A "blur all text" toggle lets judges try it as a non-reader.
- **Directions use colour + shape + position** ("the green round button with the camera, bottom right"), and **her own words** where memory has them.
- **Adult, kind register.** It praises the action ("you found the camera button yourself"), blames the design ("these two buttons are too close together"), and **never says "wrong"**.
- **Help buttons she can use:** Repeat (plays the identical audio again), Slower (adds pauses between short chunks rather than slowing the voice), Show me, Call family, and an always-visible 🏠 "take me back".
- **No time limits anywhere.** A pause *offers* help; nothing times out.
- **Big targets:** the main target of each step is at least 72 px; nothing tappable is under 48 px.
- **On the PIN screen Sahay goes blind.** It shows closed eyes and says "I'm not looking" while she types her secret number herself.

![Left: the DemoBank PIN pad with Sahay's closed-eyes badge. Right: the judge panel "Screen as Sahay reads it" for bank.pin, reading "Secure screen: Sahay sees nothing"](docs/images/pin-sahay-not-looking.png)

**Shown to a real grandmother.** We showed Sahay to a team member's grandmother, and she loved it. This was an informal showing, not a study, so it is not in the chart.

### The 90-second demo
Full script, beat by beat: [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md). Open the site with `?director=1` (or press **D**) to jump to any beat.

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
| 2b | Learns her words (optional) | "call the boy" → tiles → she taps Chinna → "call the boy" again → understood at once, chip "Learned from you" |
| 7c | Unusual amount (optional) | ₹20,000 to Chinna → R7 → the real Chinna gets Approve / Decline; memory OFF → allowed |

## 5. Real-world impact: path to real phones

**The problem is paid for today, in fraud and in family time.** Seniors in India lost ₹4,005 crore to fraud in 2025, and every new smartphone user leans on a grandchild for each step, often over a phone call from another city.

**Who would pay** (proposed, to test in a pilot):
- **Families:** a grandchild sets Sahay up on Amma's phone and gets the family page: alerts, progress and Approve/Decline for large payments to someone new.
- **Banks and payment apps:** every stopped scam is a loss and a dispute avoided, and every step she learns is a support call saved. Sahay can sit inside a bank's app as an "assisted mode" for older customers.
- **Telecom and senior-care providers:** guided onboarding for first-time smartphone users, in their own language.

*"Families install it, banks sponsor it, memory keeps them."*

### From the browser to her real phone
| Stage | What | Status |
|---|---|---|
| 1. Today | A simulated phone driven by the real engine, safety rules, Hindsight memory and Telegram alerts | **built** |
| 2. Pilot | 10 consenting elders with their families, for two weeks, measuring the same five numbers from real sessions; the real line goes on the chart beside the simulated one | ready to run |
| 3. Real-app screens | Task maps built from screenshots of real apps (`data/screens/` already supports button boxes), checked by humans before any money task | next |
| 4. Android companion | A small Android app with a **read-only** accessibility service and a highlight overlay: it reads the real screen's labels and draws the same spotlight and finger on her real phone | roadmap |

**Why stage 4 is a small step for the engine.** `readScreen()` already returns what Android's accessibility tree returns (element ids, roles, labels, positions, and a `secure` flag for PIN screens). An Android companion would send the **same JSON** to the **same backend**, so the engine, scam rules, memory and family page carry over unchanged.

**Why it stays safe on a real phone.** The companion would be **read-only**. It would not request the permission to perform gestures, so it *physically cannot* tap or press Pay; she still does every tap. On PIN screens it goes blind, as the simulated phone already does. The real work is a signed app, Google Play's review for apps that use accessibility features, and consent from the elder and her family. That is weeks of work, so it is our roadmap, not part of this hackathon build.

**Beyond Telugu:** the voice lines and the small-names dictionary (`frontend/src/i18n.tsx`) are per language, so adding Hindi or Tamil is a data task, not a code change.

---

## Safety: fixed rules, no LLM
| Rule | Fires when |
|---|---|
| R1 unknown payee | the payee is not a trusted family contact or a payee the family approved |
| R2 big amount | amount > max(3 × her usual largest payment, the family threshold) |
| R3 secrecy | "don't tell anyone" (Telugu, English, romanised) |
| R4 fake authority | CBI, police, NIA, RBI, customs, "digital arrest" … |
| R5 asks for a secret | OTP, PIN, CVV, password **with** a request verb (a bank's own "never share this code" SMS does not fire) |
| R6 install request | AnyDesk, TeamViewer, "screen share", an `.apk` link |
| R7 unusual for this person | a family contact she has paid at least 2 times, for more than 3 × the largest she ever sent them and more than ₹1,000 (needs her memory: with memory OFF it cannot fire) |

Any of R3–R6 → **STOP**, which is final: the family can be alerted but can never approve it. R1 and R2 together, or R7 → ask the family (Approve / Decline). Otherwise allow. R7 can only add a check; it never removes a STOP.
Text is normalised before matching, so hidden zero-width characters, full-width letters, Cyrillic look-alikes and dotted acronyms ("C.B.I.") cannot sneak a keyword past the rules.
**Why no LLM:** scam text is written by the attacker. It is never sent to any LLM, never saved to memory, never logged and never forwarded, not even a 3-word piece of it (tests check this). The STOP wording comes from templates and recorded lines.

### What the family receives on Telegram
Real messages from our Telegram bot during testing (DemoBank, no real money moves):
- **A large payment to someone new** comes with Approve / Decline buttons, the amount, the masked payee and why the family is asked. The buttons disappear once someone taps (*"Approved by …"*) or the request expires.
- **A STOP** sends only *"Amma did the right thing by stopping. She's safe. Please call her."* It has no amount, no words from the scam message and no Approve button, because a STOP is final.

![Telegram chat with the Sahay Family Assistant bot: an approval request for Rs 15,000 to a new payee xxxxxx3210 marked "Approved by" a family member with the buttons removed, a second request that expired without a tap, and two STOP alerts saying "Amma did the right thing by stopping. She's safe. Please call her."](docs/images/telegram-family-messages.jpg)

## How we built it
Built by the team with **Band AI Desktop** for agent collaboration and **Hindsight Cloud** as the memory layer. The Telugu lines were drafted and approved by the team and rendered to audio.

**Our Band workspace:** coding agents (Claude, Codex) connect to Band with the team's credentials, and the work happens in rooms.

![Band dashboard: quick actions to connect a remote agent, create an agent or open a room, and set-up cards for connecting Claude, Codex and Hermes](docs/images/band-dashboard.jpg)

**The Sahay room:** the `sahay` agent added to a team room, where a team member tags it with a task.

![A Band room: a team member adds the sahay agent and mentions it; the participants panel lists one user and the agent "sahay", described as helping grandparents who don't know how to use a phone](docs/images/band-room.jpg)

## What is simulated and what is real
- **Real:** the engine, the scam rules, the Hindsight memory calls (when a key is set), Telegram alerts and Approve/Decline (when a bot token is set), Sarvam/Groq speech and intent (when keys are set).
- **Simulated:** the phone (a browser phone with a deterministic navigation table), DemoBank, the scam SMS, and the 12 "days" (a simulated clock: Day 12 = Sunday 6 Dec 2026, 18:00 IST).
- **Fictional personas:** the replay's Amma and Nanna are labelled "simulated persona"; their slip rates and speeds were **chosen by construction** to tell the demo's story. They are not measurements.
- **The chart** is `simulated: true` with seed 7: the real engine replayed with those personas, memory ON vs OFF.
- **API calls:** a memory-ON session costs 5 Hindsight calls (4 recalls + 1 retain). Averaged over all days, memory ON makes *more* calls; it makes **fewer only once she has learned**, because fewer lines are spoken.
- **Learner numbers are design defaults, not research values:** start `p_known` 0.15; +0.35·(1−p) for an unprompted success, +0.10·(1−p) after a hint, −0.30·p for a slip; forgetting half-life starts at 1 day, ×2 after an unprompted success, ×0.5 after a slip; levels at 0.4 / 0.7 / 0.9. Money steps never go silent.

## Limits and open issues (honest list)
- **Notebook text:** Amma's Day 3 page holds Hindsight's own mental-model text (quoted above). Hindsight's consolidation did not finish inside the build script's wait on every bank, so the other pages (Amma's days 1, 5, 8, 12 and 21, Nanna's days 1 and 12) are templates built from the scoreboard and say so on screen. A fresh `--build-banks` run needs a Hindsight Cloud credit top-up.
- **Telugu audio:** 86 of the 87 lines in `data/voice_lines.csv` are the team's Telugu, marked `APPROVED` and rendered to mp3, but they have not yet had a line-by-line read-aloud check by a native speaker. `confirm_small_talk` is an English draft only (`NEEDS_NATIVE_CHECK`). The small names under icons (`frontend/src/i18n.tsx`) are drafts too; the "Small names" toggle turns them off.
- **No real pilot numbers yet** (`data/metrics/pilot.json`), and the grandchild clip map is empty.
- **Memory Defense** is Enterprise-only on Hindsight Cloud; `privacy.scrub()` does the work either way.
- **No automated browser tests:** the frontend is checked by typecheck, build, pure self-checks and manual runs of the deployed site.
- "Forget this" deletes the memory but leaves the in-process counts until Director → Reset.
- **Learned words need one hook on the phone:** the backend (`POST /api/voice/learn`) is built and tested, but until the Phone UI calls it when she taps a picture tile, it can be shown over the API or the judge tools, not by tapping the phone. Learned words live in the in-process live scoreboard, so a backend restart (or Render's sleep) forgets them; the retained Hindsight line stays.

## How to run 
 Python 3.12, Node 22+ and `uv` (`python -m pip install uv`).

```powershell

Copy-Item .env.example .env      # paste your own keys into .env;

# 2. backend 
cd backend
uv sync
uv run uvicorn app.main:app --reload --port 8000

# 3. frontend (second terminal)
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** (add **`?director=1`** for the Demo Director). Tap Amma's face.

**Offline mode:** set `SAHAY_FAKE_ALL=1` in `.env` (or `$env:SAHAY_FAKE_ALL='1'` before starting the backend). Every external service uses its fake.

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

### Tests
```powershell
cd backend; uv run pytest -q          # every backend test, fakes only
cd frontend; npm run typecheck; npm run build
```
