# Sahay: Summary for the Team
*Memory-powered digital onboarding and scam shield for people aged 60+, including those who cannot read.*

**Full details:**
- [PLAN.md](PLAN.md): the complete hackathon plan
- [APP_CONTENTS.md](APP_CONTENTS.md): everything in the app, plus the idea brainstorming guide
- [reports/Sahay hackathon feature ideas.md](reports/Sahay%20hackathon%20feature%20ideas.md): the research behind every number and decision

---

## ⚠️ Four things changed since our first draft

| What we assumed | What is actually true |
|---|---|
| Use Groq `qwen3-32b` | **Shut down on 17 Jul 2026.** Use `gpt-oss-120b`. Limits may be ~100 requests/day for the whole team |
| Groq Whisper handles Telugu | It gets **82–103% of Telugu characters wrong**. Use **Sarvam Saaras** instead |
| Demo the UPI "collect request" scam | **UPI ended it on 1 Oct 2025.** Use the fake-police *"don't tell anyone, send ₹30,000"* scam |
| Call it a "phone tutor" | The brief says **avoid AI tutors.** Call it an **onboarding and scam shield** that banks give customers aged 60+ |

---

## The idea
- **What it does:** a grandparent says what she wants in Telugu (*"video call my grandson"*). Sahay guides her step by step with a spoken voice, an animated finger on the right button, and **picture cards with big arrows**. Nothing needs to be read. It praises right taps and gently corrects wrong ones.
- **How it knows any app:** it **reads the live screen** — every button, its label and position — the same way Android's screen reader for blind users does. **No web search, and nothing hard-coded.** It never taps for her; it points, and she taps.
- **Why memory matters (Hindsight):** it remembers how *each* grandparent learns — her words, her usual slips, which steps she has mastered. **Help fades over time.** Day 1 is full guidance; Day 12 is *"you know this one"*, with a warning just before her usual mistake. Switch memory off and it goes back to generic help: that's the before/after for judges.
- **"I'm Lost" rescue:** if a mis-touch takes her away from Favourites, Sahay notices, calms her (*"nothing is broken"*), and points her back to the star. It learns her usual slip and warns her before it happens next time.
- **Safety net:** a fake officer says *"don't tell anyone, send ₹30,000"* → a spoken **STOP** citing her memory, one-tap "Call Chinna" and **1930**, and a Telegram alert to the family. **Fixed rules decide the STOP; the AI only words it.**
- **Family dashboard:** what Amma has learned, her usual slips, and the alerts, each with the memory behind it.

---

## The 8 features that win this (build in this order)

> *"Remembers your mistakes" is now the minimum — an earlier Hindsight entrant built that in six hours. What is still rare: showing the agent's beliefs change, citing its evidence, and learning across many elders.*

| # | Feature | Raises |
|---|---|---|
| **1** | **Sahay's Notebook** — a Day 1 → Day 21 slider showing its description of Amma rewriting itself | Memory, Innovation |
| **2** | **"Why?" chips** on every hint and STOP: *"seen 5 times, last Sunday"* | Memory, Technical |
| **3** | **"Every grandmother teaches the next"** — de-identified slips and scams shared, so a brand-new elder is warned on Day 1 | Innovation, Impact |
| **4** | **A scam STOP that remembers past attempts** | Impact, UX |
| **5** | **Two grandparents, one phone** — each with their own memory | Memory, UX |
| **6** | **Step-level mastery + "a bit rusty"** — help returns after a long gap, only for faded steps | Memory |
| **7** | **Her-words dictionary** + photo confirmation of what Sahay heard | Memory, UX |
| **8** | **Lesson plan from memory** + a visible "AI outage" fallback bar | Technical |

**≈25–35 Claude Code hours.** If time runs short, protect **1, 2, 4, 5**.

### ✅ Plus four features the team chose
| # | Feature | Raises |
|---|---|---|
| **A** | **The grandchild's own voice**: the grandchild records 15–20 short clips once (*"Ammamma, now press the green button"*), and Sahay plays them at the right step, as often as needed. Real recordings, never cloning | UX, Impact |
| **B** | **Practice mode with pretend money**: memory decides when she's **"ready for the real thing"** (3 runs alone, no slips at the risky steps) | UX, Impact, Memory |
| **C** | **"Sahay's Promises" + "What Sahay remembers about me"**: safety rules stored as Hindsight **directives**, **Memory Defense** on, a **"forget this"** button, **consent by voice** | Technical, Impact |
| **D** | **Family approval, modelled on RBI's "trusted person"**: Telegram **Approve / Decline** for a big payment to a new payee, plus a **"turn on your Stop Switch"** task | Impact, Innovation |

⚠️ **These add about 1½–2 days of Claude Code time.** If Day 3 runs late, **drop features 6, 7, 8 first**. Keep 1, 2, 4, 5 and A–D.

**Cutting to make room:** screenshot-vision, family "record a task", Hindi, the weekly digest, the old collect-request trap. **Two tasks fully guided** (video call, send money) instead of five.

---

## Judging criteria at a glance
| Criterion | Weight | Our angle |
|---|---|---|
| **Innovation** | 30% | Voice + finger + picture guidance for people who can't read; **teaches instead of doing**; and it learns **across many elders**, which nobody else did |
| **Hindsight memory** | 25% | Beliefs that visibly change, every decision citing its evidence, a community bank, forgetting and refreshing. ON/OFF toggle + a measured chart |
| **Technical** | 20% | Fixed step engine with the LLM boxed into strict JSON; visible fallback ladder; PINs never stored, with a test proving it; live deployment |
| **User experience** | 15% | Voice-first, no reading, adult register (no baby talk), emotional 90-second demo |
| **Real-world impact** | 10% | ₹4,005 crore of senior fraud in 2025; RBI's trusted-person rules mandatory from Jul 2027; a named pilot path |

---

## The numbers that make the pitch
- **1,03,488 seniors** reported losing **₹4,005 crore** to cyber fraud in 2025 — about **₹3.9 lakh each**.
- Hyderabad seniors lost **₹102 crore in 403 cases** (Jan 2025 – Jul 2026).
- Only **44.7% of 60–69-year-olds** have smartphone access. Of urban elders with smartphones, **only 5% use online services**; **66% find technology confusing**.
- **71% of elders say young helpers are impatient**; **49% say they explain too fast**.
- **RBI's draft rules** make family approval for risky transfers and a "Stop Switch" **mandatory from 1 Jul 2027** — and they **exclude UPI**, which is the gap we cover.
- At an assumed **₹30/senior/month**, 1,000 seniors cost less than **one prevented fraud**. *(Our assumption — label it.)*

---

## Team
Claude Code writes all the code, in **2–3 parallel sessions inside Band**. The 4 members handle decisions, grandparent interviews, screenshots, testing, the demo, a **2–3 person real pilot**, and each member's article, social post and video.

**Build laptop is ready:** Node 26.15.0 · npm 11.21.3 · Git 2.56.1 · Python 3.12.10.

---

## 🚨 Day 1 reality-check morning (before anything else)
- [ ] Groq console → **Limits page**. Really 100/day? Free or paid?
- [ ] Run **10–20 real elderly Telugu recordings** through Sarvam
- [ ] **30 min:** do replayed slips consolidate into clean Hindsight observations? *(Features 1 and 2 both depend on this)*
- [ ] Does Memory Defense catch a spoken PIN? **Keep our own filter regardless**
- [ ] Does **Band run on Windows**? Ask the organisers what "use Band" requires
- [ ] Ask for the **Content Guide** link
- [ ] **Top up Sarvam credits** (free credit is small)
