# Team video — 3-minute screen-recorded demo

One video per team. 1080p minimum, screen recording with voiceover, face on camera optional.
Narrated by Charvitha A (swap to Ruthvika R if she records). Do **not** read this verbatim — it is a running order.
This script avoids both banned words (AGENTS.md section 1, and the content rules).

## Before you hit record

```powershell
# 1. wake the services (Render free tier sleeps after 15 min idle)
uv run --project backend python scripts/warmup.py

# 2. tests on screen in beat 3
cd backend; uv run pytest -q          # expect: 844 passed

# 3. frontend
cd frontend; npm run dev              # http://localhost:5173
```

Open three tabs: `localhost:5173/#/demo?director=1`, `localhost:5173/#/dashboard`,
and your editor on `backend/app/memory/gateway.py`.
Bump the editor and terminal font to ~18pt. Close notifications. Mute Slack/WhatsApp.

---

## 0:00–0:30 — Intro

> "Hi, I'm Charvitha A. This is Sahay. It helps people over sixty use a smartphone — including people
> who can't read a single word on the screen.
>
> She says what she wants in her own language. Sahay puts a spotlight and a moving finger on one
> button and says one short line out loud. She taps it herself. Sahay never taps for her, and it
> never presses Pay.
>
> The interesting part isn't the guidance. It's that the guidance gets quieter every day, and the
> thing that makes that possible is Hindsight."

**On screen:** the face picker at `#/demo`. Tap Amma's face. Let the phone frame settle.

---

## 0:30–1:00 — The problem: no memory

**Press D for the Demo Director → set Day 12 → toggle memory OFF → Beat 5.**

> "Here's the same person on day twelve, with memory switched off. She's done this task eleven
> times. Watch what the system does."

**On screen:** say "video call chinna", tick the photo, then tap through. Every step gets a full
spoken direction. Point at the chips panel — it is empty.

> "Full guidance on every step. No idea she's done this before. No idea who 'chinna' is. No
> warning before the mistake she makes every single time. Zero Hindsight calls — look at the
> memory panel, it says calls: 0.
>
> That's not a bad model. That's an agent with no past."

---

## 1:00–3:00 — The demo

### 1:00–1:25 · Day 1, with memory on
**Director → Reset → Day 1 → memory ON → Beat 2.**

> "Day one. Her own memory bank is empty, so there's nothing personal to lean on yet."

Tap through to the slip: tap the **clock** icon instead of the star.

> "She slipped onto Recents. Sahay doesn't say 'wrong' — it says nothing is broken, and points
> back at the star. And here's the first thing Hindsight gives us: a community chip. Other
> first-time users slip here too. That's a de-identified pattern bank, and it's the only evidence
> we have on day one."

Finish the call. **Point at the right-hand panel: `memory_trace.retained`.**

> "That line right there is what goes into Hindsight when the session ends. One retain per
> session, in English, with the day's simulated timestamp."

### 1:25–1:50 · Day 12, same request
**Director → Reset → Beat 3.**

> "Same person, same sentence, eleven days later."

Tap through. **Stop on the single `warn`.**

> "One spoken line in the whole task. It's a warning, and it fires *before* the mistake — not
> after. Click the Why chip."

**Click the "Why?" chip.** It reads *seen 5 times, last Sunday.*

> "That's the recall. Dated, counted, from her own bank. Every hint, every warning and every STOP
> in this product carries one of these. The agent can't tell you something without showing you
> where it got it."

Finish. Confetti, `celebrate_alone`.

> "She did it alone. Day one it took eleven directions and a rescue."

### 1:50–2:15 · Where the memory lives
**Switch to the editor: `backend/app/memory/gateway.py`.**

> "One gateway. Every memory call in the app goes through it, so nothing can skip the rules."

Scroll to the docstring, read three bullets out loud:

> "Scrub every string before the client sees it. Demo banks are read-only. Timestamps come from a
> simulated clock and the document id is `session-<id>`, so re-running a twenty-one-day backfill
> replaces instead of duplicating. Our first backfill died halfway through on a credit limit and
> we just re-ran the same command."

**Switch to the terminal, run `uv run pytest -q`.**

> "844 tests, ten seconds. Nothing in the decision path touches a network — because the model
> doesn't make decisions."

### 2:15–2:40 · The scam STOP
**Back to `#/demo`. Director → Trigger scam SMS. Open the thread.**

Red screen.

> "Fake police, 'don't tell anyone', thirty thousand rupees. Six fixed rules, keyword lists, no
> model anywhere near that text — the attacker is the one writing the input, so it never goes in
> a prompt.
>
> But look at the chips: two rule chips, and then one from Hindsight — *second fake-police
> message this month*. The rules caught it. Memory is what makes it personal. And a STOP is final:
> there is no Approve button on this screen, ever."

A real phone buzzes with the Telegram alert.

> "The family gets told she did the right thing. No amount in the message, nothing copied from the
> scam text."

### 2:40–2:55 · The Notebook
**Switch to `#/dashboard` → Notebook. Drag the slider Day 1 → Day 12 → Day 21.**

> "And this is what Hindsight wrote about her over three weeks. 'Doesn't know where Favourites is'
> becomes 'finds the star alone, still slips onto Recents about one time in four.' Her family
> reads this page. Nobody wrote it by hand."

---

## 2:55–3:20 — Takeaway

> "The thing that surprised me: I started out asking memory how many times she'd done a step, and
> that was the wrong question. Semantic recall isn't a COUNT. It wobbles, it's slow, and you can't
> test against it.
>
> So we split it. The counts the engine decides on live in a deterministic scoreboard. Hindsight
> holds the narrative — dated observations, corroboration counts, the mental models that fill that
> Notebook. Both come from the same event stream.
>
> Memory stopped being a bigger context window and started being the part of the product the user
> can actually see. Code's in the description. Thanks for watching."

---

## 5 YouTube titles

1. The AI that talks less every day (and why that was hard)
2. I built an agent that refuses to tap the button for you
3. Teaching a 70-year-old a smartphone — with an agent that remembers
4. This agent stops scam calls without ever showing an LLM the text
5. Agent memory isn't a bigger context window. Here's what it is.

## Description block (paste under the video)

```
Sahay guides first-time smartphone users over 60 — including people who can't read — one button
at a time, in their own language. It remembers them across days with Hindsight, so the help fades
as they learn, and it stops scams with fixed rules that no language model ever touches.

Code: https://github.com/Charvitha4608/hackwithhyd4.o
Hindsight: https://github.com/vectorize-io/hindsight
Hindsight docs: https://hindsight.vectorize.io/
What is agent memory: https://vectorize.io/what-is-agent-memory

00:00 What this is
00:30 The same task with memory switched off
01:00 Day 1: the first slip, and a community pattern
01:25 Day 12: one warning, and the memory behind it
01:50 Where the memory writes happen
02:15 Stopping a fake-police scam with zero model judgement
02:40 What Hindsight wrote about her over three weeks
02:55 What surprised me
```

## If something breaks on camera
Keep going. If a service is down, say so out loud and point at the status bar — it names the rung
in use. `SAHAY_FAKE_ALL=1` runs the whole app offline if you need a clean take.
