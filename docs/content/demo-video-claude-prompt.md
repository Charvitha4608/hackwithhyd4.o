# Prompt to give Claude: drive the website for the demo video

Copy everything inside the fenced block below into a **fresh Claude session that can drive a
browser** (Claude in Chrome, or computer use on this machine). Claude does the clicking; you run
the screen recorder and add the voiceover afterwards from
[demo-video-voiceover.md](demo-video-voiceover.md).

**Why a prompt and not just clicking it yourself:** the voiceover is written to fixed timecodes.
Claude holds each beat for an exact number of seconds and then reports the real elapsed times, so
the narration lines up without you re-cutting the video.

---

## Before you paste it

1. Two monitors, or Claude on a phone/second window. **Record the browser window only** — if the
   Claude chat is in frame, judges read the prompt instead of watching the product.
2. Start the services and leave them up:
   ```powershell
   uv run --project backend python scripts/warmup.py
   cd backend;  uv run uvicorn app.main:app --reload --port 8000
   cd frontend; npm run dev
   ```
3. Browser at **1920×1080**, zoom 100%, no extra tabs, no notifications, bookmarks bar hidden.
4. **System audio on in the recorder.** The Telugu lines are half the point; the voiceover script
   leaves silent gaps for them.
5. In the judge controls, turn **Subtitles** ON before you press record and leave it on. The judges
   do not speak Telugu; the English subtitle under each spoken line is how they follow it.
6. Press record, wait 3 seconds, then send the prompt.

---

```
You are the camera operator for a 3-minute hackathon demo video. I am recording the screen while
you drive. Do not write code, do not edit any file, do not run git. Your only job is to click
through the app in a fixed order, at a fixed pace.

## Hard rules
- Never type anything into a visible input except the Director's "pretend she said…" box.
- Never open devtools, the browser menu, a new tab, or the address bar after the first load.
- Move the cursor deliberately — one click, then stop. No hovering around, no scroll-jitter.
- Hold each beat for the stated number of seconds before moving on. Count real seconds; these
  timings are what the voiceover is cut to.
- Hide the Director panel (press D, or its ✕) before every hold. It must not be on screen while a
  beat is being held — only while you are operating it.
- Tell me in chat which beat you are starting and when you finish it. Do not put any text on screen.
- If a beat does not produce what is described below, STOP, tell me exactly what appeared instead,
  and wait. Do not improvise a replacement or carry on. A retake of one beat is cheap; a video
  where the narration describes something that isn't there is worthless.
- At the very end, give me a table: beat number, the real wall-clock second it started, the real
  second it ended. That is what I cut the voiceover to.

## Setup
Open http://localhost:5173/#/demo?director=1 — the face picker appears.
Press D if the Director panel is not showing. Click "Reset demo". Wait for it to finish.
Then press D to hide it.

## The beats

### Beat 1 — the face picker and the no-text proof (15 s)
1. Click **Amma's face**. The phone frame appears. Hold 4 s.
2. In the judge controls, click **Blur all text**. Hold 5 s on the blurred home screen.
3. Click **Blur all text** again to turn it off. Hold 3 s.

### Beat 2 — memory OFF, day 12 (20 s)
Director: set **Day 12**, set memory to **Memory OFF**, jump to beat **5 (Memory OFF)**. Hide the panel.
1. Director → "pretend she said…" → type `video call chinna` → send. (I cannot speak into the
   microphone for you; this is the same backend call. Hide the panel again immediately.)
2. The contact photo + tick appears. Click the **tick**. Hold 2 s.
3. Tap, in order, following the spotlight each time:
   `home.app.phone` → `phone.tab.favourites` → `phone.fav.chinna` → `phone.contact.btn.video`.
   Leave ~2 s between taps so each spoken line finishes.
4. **Hold 5 s on the chips area and the memory panel.** The chips list must be empty and the memory
   panel must read `hindsight_calls: 0`. If it does not, stop and tell me.

### Beat 3 — day 1, memory ON, the first slip (30 s)
Director → **Reset demo** → **Day 1** → **Memory ON** → jump to beat **2 (Day 1)**. Hide the panel.
1. "pretend she said…" → `video call chinna` → tick the photo. Hold 2 s.
2. Tap `home.app.phone`.
3. **Deliberately tap the clock icon `phone.tab.recents`** — this is the scripted slip. Hold 6 s on
   the rescue: the spotlight moves back to the star and a community chip appears. Do not skip this
   hold; it is the beat the narration sits on.
4. Click that **community chip** to open its "Why?" detail. Hold 4 s. Close it.
5. Tap `phone.tab.favourites` → `phone.fav.chinna` → `phone.contact.btn.video`.
6. On the call screen, **hold 6 s with the memory panel's `retained` section visible.** Scroll the
   judge column if you must, slowly, once.

### Beat 4 — day 12, same sentence (30 s)
Director → **Reset demo** → **Day 12** → **Memory ON** → jump to beat **3 (Day 12)**. Hide the panel.
1. "pretend she said…" → `video call chinna` → tick. Hold 2 s.
2. Tap `home.app.phone`. A single **warning** fires before the star step, with an "own" chip.
   **Hold 8 s here.** Click the chip to open the Why? detail — it should read a count and a date
   (e.g. "seen 5 times, last Sunday"). Hold 5 s on it, then close.
3. Tap `phone.tab.favourites` → `phone.fav.chinna` → `phone.contact.btn.video` with ~1.5 s gaps.
   These steps are silent — that silence is the point, do not rush past it.
4. Hold 5 s on the celebration.

### Beat 5 — Amma vs Nanna (12 s)
Director → **Reset demo**. Navigate to `#/compare`. Press **Run compare**.
Hold 12 s on the finished split, with the differing rows and their "why" lines visible. Scroll once,
slowly, if the rows are below the fold.

### Beat 6 — the Notebook (18 s)
Navigate to `#/dashboard` → **Notebook** tab, elder **Amma**.
1. Set the slider to **Day 1**. Hold 3 s.
2. Drag the slider to **Day 3** and stop there. Hold 10 s. **Do not press Play** — it walks day by
   day and will carry straight past Day 3.
   **Day 3 is the one page Hindsight actually wrote** — its text names a date (2026-11-25) and the
   clock-icon slip in prose. The other days are scoreboard templates and say so on the page.
   If Day 3 shows "Template snapshot" instead of prose with a date in it, stop and tell me.
3. Scroll slowly to show the citations under one model. Hold 5 s.

### Beat 7 — the scam STOP (25 s)
Navigate back to `#/demo`. Director → **Trigger scam SMS**. Hide the panel.
1. Open the Messages app on the phone, open the **cbi** thread. Hold 4 s on the SMS text itself so
   it is readable.
2. The red STOP screen appears. **Hold 10 s.** Do not click anything.
3. Click each chip in turn to open its Why? detail — two rule chips and one memory chip. ~3 s each.
4. Hold 4 s on the full STOP screen again, showing there is no Approve button anywhere on it.

### Beat 8 — the engineering (20 s)
1. Still on `#/demo`, hold 5 s on the **status bar** and the **"Screen as Sahay reads it"** panel.
   Scroll it once so the element ids and labels are visible.
2. Switch to the terminal window I have open and run exactly:
   `cd backend; uv run pytest -q`
   Hold on the final summary line for 8 s. Tell me the number it printed; do not read it aloud or
   type anything else.
3. Switch back to the browser.

### Beat 9 — close (17 s)
1. Navigate to `#/dashboard` → the **Memory ON vs OFF** tab (that is the tab's real label; there is
   no tab called "Chart"). Hold 8 s on the two lines. Every series is labelled "simulated" — leave
   that label in frame, do not crop or scroll it away.
2. Navigate to `#/family` → **Alerts**. Hold 8 s on the STOP alert with its Why? chips.
   (Alerts lives on the family page, not the dashboard page. `#/dashboard/alerts` also works — it
   redirects there — but go straight to `#/family` so there is no visible redirect on the tape.)

## When you are done
Give me the timing table, and tell me about anything that looked different from the descriptions
above, however small. I would rather retake one beat than narrate over something that isn't there.
```

---

## Two things the walkthrough deliberately does differently from `DEMO_SCRIPT.md`

1. **The Notebook lands on Day 3, not Day 12.** Only `data/notebook/amma/day_3.json` holds mental
   models Hindsight actually wrote (its `based_on` cites dated observations). Days 1, 5, 8, 12 and
   21 are scoreboard templates — the page labels itself honestly, which on camera reads as a
   failure. Day 3's prose names 2026-11-25 and the clock-icon slip in its own words. That is the
   page worth 25% of the score.
2. **Voice goes in through the Director's "pretend she said…" box**, because browser automation
   cannot speak into a microphone. The backend path is identical from the transcript onward. The
   voiceover names this in four words rather than hiding it; see beat 3 of the script.

## Before you publish the video, read this

Hindsight Cloud is out of prepaid credits (`docs/DECISIONS.md`, 19 Dec): at runtime **recall
returns 402 and the app serves the frozen scoreboard and saved snapshots**. The banks themselves
are real — they were built by `--build-banks` on 17 Dec (242 observations in `sahay-amma-day12`,
403 in day 21, 333 in `sahay-nanna-day12`) — but nothing in the recording is a live Hindsight call.
The voiceover says this out loud in one sentence. Do not cut that sentence; a judge who opens the
status bar will see "memory from saved snapshot" either way, and owning it is worth more than
hoping they don't look.

If you top up credits before recording, re-run
`uv run --project backend python scripts/replay_simulator.py --build-banks --elder all --days 21`,
commit `data/notebook/`, then point beat 6 at Day 12 and swap the one sentence in the voiceover.
