# What to say over the recorded video

Voiceover for the walkthrough Claude records from
[demo-video-claude-prompt.md](demo-video-claude-prompt.md). The beat numbers and timecodes are the
same ones in that prompt, so the two files are cut to each other.

**Read it out loud once before you record it.** The word counts assume ~145 words a minute, which
is slower than you will naturally go. If a line overruns its beat, do not cut the line — ask
Claude to re-hold that beat a few seconds longer and re-record. Holds are free; words are not.

**Never say the word "tutor"** (AGENTS.md §1, and the brief explicitly tells teams to avoid
student-facing projects). Say *guidance*, *a second pair of eyes*, *it points, she taps*.

`[silence — N s]` means stop talking. The app is speaking Telugu there. Those gaps are not dead
air; they are the only proof on the tape that it talks to her in her own language.

---

## Where the three minutes go, and what each second buys

| Criterion | Weight | Seconds on it | The beats |
|---|---|---|---|
| Innovation | 30% | ~65 s | 1 (no text at all), 3 (it never taps for her), 7 (no model near attacker text) |
| Use of Hindsight memory | 25% | ~80 s | 2 → 3 → 4 is one continuous before/after; 5 and 6 |
| Technical implementation | 20% | ~40 s | 8, plus the boundary claim in 7 and the honesty line in 4 |
| User experience | 15% | ~30 s | 1 (blur), 3 ("nothing is broken"), 4 (the silence) |
| Real-world impact | 10% | ~25 s | 7 (the family alert), 9 (the chart and the business line) |

Beats overlap criteria on purpose — the memory contrast is also the story arc, which is what the
brief's "think like a demo" section is actually asking for.

---

## 0:00 – 0:15 · Beat 1 — the hook
*(face picker → Amma → blur on → blur off)*

> "Seniors in India lost over four thousand crore rupees to digital fraud last year. Not because
> they are careless — because nobody ever taught them this screen."

`[the blur comes on here]`

> "And a lot of them cannot read a single word of it. This is what Amma sees. Everything that
> follows works without text."

*33 + 18 words. The second half must land while the screen is blurred.*

---

## 0:15 – 0:35 · Beat 2 — the same task, memory switched off
*(day 12, memory OFF, full run)*

> "Memory off. Day twelve. She has done this exact task eleven times already."

`[silence — 8 s, the Telugu directions play]`

> "A full spoken direction on every single step. The chips panel is empty. Hindsight calls: zero.
> That is not a weak model. That is an agent with no past."

*13 + 29 words.*

---

## 0:35 – 1:05 · Beat 3 — day 1, memory on
*(the slip, the rescue, the community chip, the retain)*

> "Day one, memory on. Her own bank is empty — there is nothing personal to lean on yet."

`[she taps the clock icon instead of the star]`

> "She slipped. Sahay does not say 'wrong' — it says nothing is broken, and moves the light back to
> the star. It never taps for her. Not here, and never on a Pay button."

`[the Why? chip opens]`

> "And this is the only evidence it has on day one: other first-time users slip onto the same
> clock icon. A de-identified pattern bank."

`[the call connects — memory panel, retained]`

> "That line is what goes into Hindsight when the session ends. One write per session, in English,
> stamped with the simulated day."

*18 + 36 + 25 + 22 words. Tight — this is the beat to rehearse.*

---

## 1:05 – 1:35 · Beat 4 — day twelve, same sentence
*(one warning, the Why? chip, then silence)*

> "Same person. Same sentence. Eleven days later."

`[the single warning fires]`

> "One spoken line in the whole task — and it fires *before* the mistake, not after."

`[the Why? chip opens]`

> "Seen five times, last Sunday. Counted, dated, from her own bank. Every hint, every warning and
> every stop in this product carries one of these. It cannot tell her something without showing
> where it got it."

`[silence — 6 s while she finishes the task alone]`

> "Three steps, no voice at all. Day one took eleven directions and a rescue. One honest note: our
> Hindsight credits ran out mid-week, so what you are watching reads a frozen snapshot of banks we
> built with it — two hundred and forty-two observations in this one. The status bar says so
> rather than hiding it."

*7 + 15 + 38 + 11 + 48 words.*

> **If you topped up credits and re-ran `--build-banks`, delete the honesty sentence** and say
> instead: "every number on that chip came back from a live recall."

---

## 1:35 – 1:47 · Beat 5 — Amma and Nanna
*(the split compare)*

> "Same app, same request, two people. Her plan warns her about the clock. His does not — he has
> never slipped there. His trouble is amounts. The guidance is not a difficulty setting; it is
> built per person, per skill, from what each of them actually did."

*47 words.*

---

## 1:47 – 2:05 · Beat 6 — the Notebook
*(Day 1 → Day 3, citations)*

> "And this is what Hindsight wrote about her, in its own words, for her family to read."

`[slider stops on Day 3]`

> "The twenty-fifth of November. She tapped the clock icon next to the star. It worked out that the
> icons being close together is the cause — and here are the dated observations it drew that from.
> Nobody wrote this page by hand."

*18 + 42 words.*

---

## 2:05 – 2:30 · Beat 7 — the scam
*(the SMS, the red stop, the chips, the alert)*

> "Fake police. Digital arrest. Don't tell anyone. Thirty thousand rupees."

`[the red screen]`

> "Six fixed rules and a keyword list. No language model goes anywhere near that text — the
> attacker is the one writing the input, so it never enters a prompt, not even to word the
> warning."

`[the chips open]`

> "Two rule chips. And one from memory: second fake-police message this month. The rules caught
> it. Memory is what makes it hers. A stop is final — there is no approve button on this screen,
> and there never will be."

`[the family phone buzzes]`

> "Her son is told she did the right thing. No amount, nothing copied from the scam text."

*10 + 34 + 42 + 17 words.*

---

## 2:30 – 2:50 · Beat 8 — the engineering
*(status bar, screen-as-read, pytest)*

> "The model has exactly one job: turn what she said into one value from a fixed list. It does not
> decide the next step, the hint level, whether she is lost, or whether something is a scam. All of
> that is plain deterministic code, which is why it can be tested."

`[the test run finishes]`

> "Eight hundred and forty-four tests, ten seconds, nothing in the decision path touching a
> network. Every memory write goes through one gateway that scrubs PINs, OTPs and account numbers
> before the client ever sees the string."

*52 + 36 words. Say the real number the run printed, not this one.*

---

## 2:50 – 3:07 · Beat 9 — close
*(the Memory ON vs OFF tab, then the family Alerts page)*

> "Help needed drops; tasks done alone climb. Both lines are labelled simulated, because they are —
> from a twenty-one day replay, not a pilot."

`[alerts tab]`

> "Families install it. Banks and telcos sponsor it, because an elder who does not get defrauded
> and does not call support is worth more than the licence. And memory is what keeps them. That's
> Sahay."

*24 + 35 words.*

---

## Things to check before you record

- **The four thousand crore figure.** DEMO_SCRIPT.md beat 1 quotes ₹4,005 crore for 2025. Find the
  source line and have it ready — a judge may ask, and "I read it somewhere" undoes the beat. If
  you cannot source it in two minutes, say "thousands of crores" instead.
- **Say the real pytest number** Claude reports from beat 8, not the one written above.
- **Say the real observation count** in beat 4 if you rebuilt the banks.
- There is no pilot. Do not say "we tested with real grandparents" — `data/metrics/pilot.json` does
  not exist, and the chart says simulated in writing. The 19 Dec spike with ten real recordings is
  a true thing you *can* say in Q&A: ten elders, every request transcribed correctly, and not one
  of them used a nickname — they said "my grandson". That finding changed the contact aliases.

## Recording the audio

One take per beat, not one take for the whole thing — you will fluff beat 3 and it is miserable to
restart from zero. Record the voice dry in a quiet room, lay it over the video, then pull the app's
own audio down to about 30% under your voice and back to full in every `[silence]` gap.
