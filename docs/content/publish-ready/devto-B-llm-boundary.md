---
title: "I gave my agent one job and Hindsight the rest"
published: false   # <-- LAST STEP: change to true, then click Publish
tags: ai, agents, python, memory
---

<!-- PASTE_IMAGE_URL_3  <-  images/03-stop-screen.png -->
<!-- PASTE_IMAGE_URL_5  <-  images/05-tests.png -->
<!-- PASTE_IMAGE_URL_6  <-  images/architecture.svg -->

The scam message says: *"CBI case. Do not tell anyone. Send ₹30,000 now."* My agent puts a red
screen over the phone, speaks one pre-recorded line, and alerts the family. The language model
never sees that text. It will never see that text. That is not a limitation I am working around —
it is the design.

I build an assistant for people over sixty who are using a smartphone for the first time,
including people who cannot read. It guides them through tasks by spotlighting one button at a
time and speaking one short line in their language. It remembers them across days using
[Hindsight](https://github.com/vectorize-io/hindsight), so the help fades as they learn. And it
contains exactly one LLM call, which does exactly one thing.

This post is about where I drew that line and what I got in exchange.

![The STOP screen: red, templated, no model involved](PASTE_IMAGE_URL_3)
*Six fixed rules produced this. The message text never entered a prompt.*

## The shape of the system

A request comes in as speech. It becomes a transcript. The transcript becomes an intent. The
intent becomes a task plan. The plan plus the current screen becomes a single piece of guidance:
point at this element, say this line, wait this long. The person taps. Repeat.

Memory sits beside all of it. At task start the system recalls, in parallel, from the person's own
bank, a family bank of people and nicknames, and a de-identified community bank of patterns.
Those recalls produce the evidence chips the interface shows, and they are the reason the system
knows that "chinna" means a specific grandson and that this particular person has slipped onto the
Recents tab five times at this exact step.

The model's involvement in that entire paragraph is: turning a sentence into an enum value.

![Where Hindsight sits in the stack](PASTE_IMAGE_URL_6)

## One job, strictly typed

The LLM gets a transcript and returns an intent, a contact id, an amount and a confidence. All
four fields required, no additional properties, contact ids constrained to an enum built per
family at call time, intent constrained to a fixed list of five values.

```python
{
    "additionalProperties": False,
    "required": ["intent", "contact_id", "amount", "confidence"],
    "properties": {
        "intent": {"type": "string", "enum": list(INTENTS)},
        "contact_id": {"type": "string", "enum": [*contact_ids, NONE_CONTACT]},
        # a numeric string is accepted and converted: 20b quotes confidence and the API
        # 400s its own answer despite strict mode (json_validate_failed, probes 19 Dec).
        "confidence": {"type": ["number", "string"]},
    },
}
```

That comment is real and it cost me an afternoon. Strict structured output is supposed to make
schema violations impossible. In practice one of the models I ladder down to emitted
`"confidence": "0.95"` — a quoted number — on five of six probe calls, and the API rejected its
own output with `json_validate_failed`. Prompt engineering did not move it. Raising the reasoning
effort did not move it; it just got slower and still failed four times out of five.

The fix was to widen the schema to accept `["number", "string"]` and coerce on my side, clamped to
0–1. After that the model answered correctly on every probe. I also kept an independent validator
that re-checks the parsed JSON against the same enums, because trusting a provider's strict mode
as the only gate is the same category of mistake as trusting a vendor's content filter as your
only privacy control.

Everything downstream of that enum is ordinary code with ordinary tests. There are 844 of them,
and they run in ten seconds, because nothing in the decision path touches a network.

## Why the model does not get the scam text

The safety layer is six rules over keyword lists. R1: payee is not a trusted contact. R2: amount
exceeds three times the usual maximum, or the family's threshold. R3: secrecy phrasing. R4: fake
authority — CBI, police, RBI, customs, "digital arrest". R5: a request for a secret. R6: an
install or screen-share request.

```python
# Invariant 8: STOP is checked before anything that could ask the family to approve.
if flagged:
    return SafetyResult("stop", rules, group, flagged_by_registry=True)
if fired & STOP_RULES:
    return SafetyResult("stop", rules, group)
if "R1" in fired and ("R2" in fired or untrusted_without_amount):
    return SafetyResult("needs_approval", rules, None)
return SafetyResult("allow", rules, None)
```

Three things in that block are deliberate.

A STOP is **final**. The family can be told, but there is no path where a family member approves a
STOP-flagged payment. Approve/Decline exists only for the separate, much milder case of a large
payment to someone new. If approval could override a STOP, then social-engineering the elder
becomes social-engineering the elder *and* one relative at 11pm, which is a solved problem for
attackers.

An untrusted payee whose amount could not be read goes to `needs_approval`, not `allow`. The
absence of evidence is not evidence of a small payment.

And the attacker-controlled text — the message body — is matched against keyword lists and then
dropped. It is never stored on the result, never logged, never put in an exception message, and
the input dataclass hides it from `repr` so it cannot leak through a traceback. It never reaches a
model, not even to word the warning. The STOP wording is a template with pre-recorded audio.

The temptation to use a model here is real, and I understand it: keyword lists miss things,
and an LLM would catch novel phrasings. But the failure modes are not symmetric. A missed scam is
bad. A prompt-injected scam checker that confidently clears a fraudulent payment is catastrophic,
and the attacker in this threat model is literally writing text and sending it to the device. So
the rules stay dumb, and I make them better by extending the lists with real reported phrasings
rather than by making them clever.

What I did spend effort on instead: normalisation. Attackers use zero-width characters, Cyrillic
look-alikes and dotted acronyms. `C​BI` with a zero-width space, `ОТР` in Cyrillic, `C.B.I.` with
periods — all of those slipped past the rules in the first version, and a zero-width space inside
a PIN slipped past the scrubber. Now everything is normalised to NFKC with invisible format
characters stripped and look-alike scripts mapped before matching, with a test file dedicated to
exactly those cases.

![844 backend tests passing in ten seconds](PASTE_IMAGE_URL_5)
*Nothing in the decision path touches a network, because the model is not in the decision path.*

## What memory buys that the model cannot

Here is the before and after that convinced me.

**Without memory**, every session is day one. The system speaks a full direction at every step,
because it has no basis for doing anything else. It cannot warn before a slip, because it does not
know there is a usual slip. It does not know who "chinna" is, so it falls back to picture tiles.
It cannot say "this is the second message like this one this month".

**With Hindsight**, the task plan arrives already shaped by history. Help level per step is
computed from a deterministic scoreboard, but the *reasons* on screen come from memory: a chip
saying she has slipped at this step five times, with the dates; a community chip saying other
first-time users slip here too; a family chip resolving a relation word to a person.

In regression runs over the last week of a simulated persona, the share of steps where the system
had to speak a direction is 37% with memory and 100% without. Steps done right the first time
without help: 89% against 47%. After several days away, the help needed on the next session is 25%
with memory against 100% without, because the forgetting curve lets her drop at most one level
rather than restarting.

Those numbers come from a replay harness with every external service faked, so they measure the
system's logic rather than a population. They exist to catch the day someone breaks fade logic.

The part I did not expect to matter as much as it does: because memory supplies a *citation* and
not just a decision, every piece of guidance carries a "Why?" chip showing the observation behind
it. That is only possible because the memory layer returns dated, corroborated observations with a
`proof_count` rather than an opaque relevance score. Reading the [Hindsight
docs](https://hindsight.vectorize.io/) I initially treated that as metadata. It turned out to be
the user-facing feature.

## The architecture rule underneath all of this

Every external dependency has a ladder, and the status bar shows which rung is live. Intent:
primary model, then a smaller model, then a third, then fuzzy keyword matching with rapidfuzz,
then picture tiles. Speech in: primary provider, then a fallback transcriber, then picture tiles.
Speech out: a recorded family voice clip, then a pre-rendered file, then subtitles. Memory:
Hindsight, then a cached scoreboard with an honest "from saved snapshot" badge.

One environment variable runs the entire application with every service faked. That is a test
mode, and it is also the last-resort mode if every provider is down at once.

The reason this is cheap to build is the same reason the LLM boundary is narrow. When the model's
only job is producing an enum value, "the model is unavailable" degrades to "match keywords", not
to "the product does not work". When memory's only job is evidence and narrative rather than
arithmetic, "memory is unavailable" degrades to "show cached counts", not to "the guidance engine
has no inputs". Every component you let into the decision path is a component whose outage you
have to design for. Keeping [agent memory](https://vectorize.io/what-is-agent-memory) as a
first-class layer with its own fallback, rather than as retrieval glued onto a prompt, is what
made that degradation graceful instead of catastrophic.

## Lessons

**Decide what the model is allowed to decide, and write it down as an invariant with a test.**
Mine is a static check that the engine package imports nothing that does I/O. It has caught real
drift.

**Do not trust strict mode as your only validator.** Providers violate their own schemas. Validate
the parsed result against your enums yourself; it is twenty lines.

**Never put attacker-controlled text in a prompt, including to phrase the response.** Templates
and pre-recorded audio are less elegant and dramatically harder to subvert.

**Separate "what happened" from "how many times".** Memory is excellent at the first and is the
wrong shape for the second. Derive both from one event stream.

**Normalise before you match.** Unicode look-alikes and zero-width characters beat keyword rules
and naive scrubbers, and they beat them silently.
