---
title: "Hindsight is not a database, and I learned it twice"
published: false   # <-- LAST STEP: change to true, then click Publish
tags: ai, agents, python, memory
---

<!-- PASTE_IMAGE_URL_1  <-  images/01-phone-guidance.png -->
<!-- PASTE_IMAGE_URL_2  <-  images/02-why-chip.png -->
<!-- PASTE_IMAGE_URL_4  <-  images/04-notebook.png -->
<!-- PASTE_IMAGE_URL_6  <-  images/architecture.svg -->

The first time the fade worked end to end, my agent said almost nothing. Three weeks in, a user
opened the phone app, tapped the star, tapped her grandson's face, tapped the green camera button,
and the only thing the system produced was one short line at the end telling her she had done it
alone. On day one the same task took eleven spoken directions and a rescue.

That difference is the product. Everything else — the speech pipeline, the simulated Android
screen, the scam rules — exists to make that fade possible. This post is about the part that
makes it work, and about the design mistake I made twice before I got it right: treating
[Hindsight](https://github.com/vectorize-io/hindsight) as a database.

![The guidance overlay: one glowing button, one animated finger, no text on the screen](PASTE_IMAGE_URL_1)
*Day one. One button, one spotlight, one spoken line.*

## What the system does

Sahay is a guidance layer for people over sixty who are using a smartphone for the first time,
including people who cannot read. She speaks a request in Telugu. A spotlight and an animated
finger appear over exactly one button on screen, and one short pre-recorded line plays. She taps.
The system never taps for her, and it never presses Pay.

The pieces:

- A **simulated Android surface** where every tappable element carries a stable id
  (`phone.tab.favourites`, `bank.review.pay`) and every screen carries a screen id. A
  `readScreen()` call returns what an accessibility service would see: roles, labels, bounding
  boxes, never message content. The PIN screen reports `secure: true`, and the agent goes blind
  there on purpose.
- A **guidance engine** of pure functions. Given a task map, a learner state and the current
  screen, it returns one action: point, praise, correct, rescue, warn, celebrate, stop, blind.
- A **safety layer** of six fixed rules over keyword lists.
- **Hindsight** as the memory layer, holding observations about this person across days, plus
  mental models that get refreshed as those observations accumulate.
- One LLM call, with one job, which I will come back to.

The invariant that shapes all of it: the model never decides the next step, the help level,
whether a tap was right, or whether something is a scam. Those are deterministic code paths with
tests. The model classifies a transcript into a five-value enum. That is the whole surface area.

![Where Hindsight sits in the stack](PASTE_IMAGE_URL_6)

## The mistake: asking memory to count

The behaviour I wanted was "help fades as she learns." The obvious implementation is to ask
memory how many times she has done this step, and turn the help down when the number is high
enough.

So the first version did exactly that. At the start of a task it recalled from her bank, parsed
the returned observations, and tried to derive a count: how many times has she tapped the clock
icon instead of the star at the `find_star` step?

It worked, sort of, and it was wrong in three ways at once.

**It was slow in the wrong place.** Recall lands in roughly 100–600 ms, which is fine once per
task and completely unacceptable inside the tap loop, where a hint has to appear a fixed number
of milliseconds after she stops moving. Reflect is slower still — hundreds of milliseconds to a
few seconds. Any design where the loop waits on memory is a design where the loop is
unpredictable.

**It was non-deterministic where I needed determinism.** Semantic recall is a ranking, not a
`SELECT COUNT(*)`. Two runs with the same history can return different sets of observations, and
the help level computed from them wiggles. Help that wiggles is worse than help that is
consistently too high: she learns the system's rhythm, and the rhythm has to be real.

**It made the system untestable.** Every engine test would have needed a memory fixture, and the
one test I care about most — a replay of the whole demonstration script against the engine — would
have been a network test.

I rewrote it. Now memory and counting are two different things that come from the same events.

## The split

Every finished session produces a list of English event lines. Those lines go to two places.

They go to Hindsight, once per session, as a single retain call:

```python
async def retain_session(
    self, elder_id: str, bank_id: str, lines: Sequence[EventLine], *,
    session_id: str, task: str, app: str, now: datetime,
    practice: bool = False, memory: MemoryMode = "on",
) -> RetainOutcome:
    """ONE retain per finished session: scrubbed English event lines, tagged, sim-timestamped,
    ``document_id = session-<id>``. Demo banks are refused unless ALLOW_DEMO_BANK_WRITES=1."""
    document_id = f"session-{session_id}"
    guard = self.handed_out(session_id)
    lines = [ln for ln in lines if ln.text and ln.text not in guard]
    ...
```

And they go into a **skill scoreboard**: a plain, serialisable per-skill state that the engine
owns. Not per task — per knowledge component, the thing actually being learned. "Find the star
tab" is a skill; it appears in more than one task, and mastery should carry across.

```python
P_START = 0.15
GAIN_UNPROMPTED = 0.35
GAIN_AFTER_HINT = 0.10
SLIP_LOSS = 0.30
HALF_LIFE_START = 1.0
```

An unprompted correct tap moves `p_known` by `0.35 * (1 - p)`. A correct tap after a hint moves it
by `0.10 * (1 - p)` — you get credit for being helped, less credit. A slip costs `0.30 * p`.
Forgetting is a half-life that doubles after an unprompted success and halves after a slip:
`recall = 2 ** (-days_since / half_life)`, and `effective = p_known * recall`.

The help level is a pure function of that number and nothing else:

```python
def step_level(state: KcState, now: datetime, *, risky: bool) -> tuple[int, float]:
    """(hint level, effective mastery) for a step whose kc is in ``state``."""
    eff = effective(state, now)
    level = max(level_for(eff), level_for(state.p_known) - 1)
    if risky:
        level = min(level, L1)
    return level, eff
```

Two details in four lines that took a while to arrive at. The `max(...)` clamp means a gap of
weeks can drop her at most one level, because a system that forgets her faster than she forgets
is insulting. And `risky` caps money steps at L1, so the agent is never silent while someone is
about to send money, no matter how well she has mastered the step.

![A hint with its Why chip open, showing the memory behind it: seen 5 times, last Sunday](PASTE_IMAGE_URL_2)
*Every hint carries its evidence. This is the feature, not the recall.*

## So what is Hindsight for?

Everything the counters cannot do.

Hindsight holds **the narrative**: dated observations, in English, consolidated across sessions,
merged into `proof_count` and refreshed into mental models — "how she learns", "her usual slips",
"what she does alone", "her people and her words". Those are things I cannot compute from a float.
When a family member opens the Notebook page, they are reading prose that memory wrote, with
dates attached.

Hindsight also holds **evidence for the interface**. Every hint, warning and STOP in the product
carries a "Why?" chip, and the chip shows the memory behind it: the source bank, the number of
times, the date it last happened. That chip is the difference between an agent that is confidently
opinionated and an agent you can audit. It is also the thing that made me a believer in
[agent memory as a first-class layer](https://vectorize.io/what-is-agent-memory) rather than a
retrieval bolt-on — the user-visible artefact is not the recall, it is the citation.

And Hindsight holds **the cross-cutting stuff the scoreboard has no schema for**: a de-identified
community bank of patterns other first-time users hit, a family bank of people and nicknames and
routines. When someone says a relation word instead of a name, the resolution comes from there.

What it never holds: a number the engine makes a decision on. Those live in the scoreboard,
checkpointed to disk, replayable, diffable.

## The rules that keep memory safe

Two constraints run through the memory layer and are worth stealing.

**One gateway, no exceptions.** Routes and scripts cannot call the memory client directly. They
call a gateway, and the gateway is where scrubbing, read-only bank enforcement, tagging, simulated
timestamps and the recall budget live. If a protection is implemented anywhere else, somebody will
eventually find a path around it.

**Nothing secret goes in, and the model is not the control.** `privacy.scrub()` runs on every
string of every item — content, context, metadata values, entities, tags — before the adapter sees
it. UPI handles, IFSC codes, card numbers, Aadhaar numbers, account numbers, phone numbers, and
digit runs sitting next to the words PIN or OTP, including digits spoken one group at a time
("four eight two one"). Replacement tokens are plain English in brackets, so a reader sees *that*
something was removed and never what. Money and real dates are deliberately kept, because
"₹30,000 last Sunday" is the memory.

Hindsight's own Memory Defense is requested on every bank as a second layer. It is Enterprise-only
on Cloud, and its detectors are not tuned for Indian identifiers anyway. Treating it as the
control would have been a comfortable mistake. The scrubber is the control; defence in depth is
defence in depth.

There is also a feedback-loop guard I did not anticipate needing. Recalled text handed to a
session must not be retained back from that session, or memory slowly starts citing itself. The
gateway tracks what it handed out per session and drops matching lines on the way back in. The
elder's own earlier event lines are exempt, because a second real attempt genuinely is a second
observation.

## Building the history

A system whose whole point is multi-day behaviour cannot be tested by using it for a day. So
there is a replay harness that runs a persona through N simulated days against the real engine
and the real scoreboard, with every external service faked, and then — separately — writes the
same event stream into Hindsight with backdated timestamps.

Two properties made it usable. Every retain carries `document_id = "session-<id>"`, so a re-run
replaces rather than duplicates; the build is idempotent and can be interrupted. And every
timestamp comes from a simulated clock, not `datetime.now()`, so day twelve really is twelve days
after day one as far as memory is concerned, and "last Sunday" on a chip means last Sunday.

The honest part: the first full build failed. The account hit a hard credit limit mid-run, and all
59 writes were refused. Because of the `document_id` scheme nothing was corrupted and nothing was
half-written: the recovery is re-running the identical command, not repairing state. It is the
kind of failure that teaches you to make batch writes replayable before you need them to be,
rather than after.

The replay harness also produces the regression numbers I actually watch, comparing the same
persona with memory on and off over the last week of sessions: steps where the system had to speak
a direction, 37% with memory against 100% without; steps done right the first time without help,
89% against 47%; help needed on the first session after several days away, 25% against 100%. These
are simulated by construction and I say so wherever they appear. What they are good for is
catching the day I break fade logic.

![The Notebook: mental models per simulated day, Day 1 next to Day 12](PASTE_IMAGE_URL_4)
*What memory wrote about her over three weeks, with the changed lines highlighted.*

## Lessons

**Separate the narrative from the arithmetic.** Memory is extremely good at "what happened to this
person, with dates and corroboration". It is the wrong tool for "how many times, exactly". Derive
both from the same event stream and let each do its job. The [Hindsight
documentation](https://hindsight.vectorize.io/) is clear that observations carry `proof_count` and
timestamps rather than being a counting store — believe it the first time.

**Keep memory out of the inner loop.** One recall per bank at task start, in parallel, with a
timeout, and a cached fallback if a bank is slow. Zero memory calls while the user is mid-task.
Latency you cannot bound is latency you cannot design around.

**Make every memory write go through one function.** Scrubbing, tags, timestamps, read-only
enforcement — one place, or it is not enforced.

**Make the memory visible.** The "Why?" chip changed how people respond to the system more than
any accuracy improvement did. An agent that shows its evidence gets trusted differently from one
that is simply right.

**Make history replayable before you need it.** Idempotent writes keyed by a stable document id,
and a simulated clock everywhere. Both of those saved a failed build from being a rebuild.
