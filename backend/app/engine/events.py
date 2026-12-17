"""English event lines for Hindsight (docs/ARCHITECTURE.md 1 "Event lines"). PURE.

Why fixed templates: Hindsight consolidates observations from these lines, so the same event must
always be worded the same way ("seen 5 times" only works if five slips read alike). The memory
gateway scrubs every line again before retain; these templates never contain attacker text,
PINs, OTPs or account numbers by construction (STOP lines name only the rule group and rule ids).
"""

from __future__ import annotations

from collections.abc import Iterable

from app.engine.types import EventLine

#: appended to every line of a practice session (CONTRACTS 7 "Practice")
PRACTICE_SUFFIX = " (practice, pretend money)"
PRACTICE_TAG = "event:practice"

#: label_en for a slip of row 8 (a different person's photo)
WRONG_PERSON_ELEMENT = "wrong_person"
WRONG_PERSON_LABEL = "a different person's photo"
#: label_en for the enter_amount mismatch slip (CONTRACTS 10.1 enter_amount)
WRONG_AMOUNT_ELEMENT = "wrong_amount"
WRONG_AMOUNT_LABEL = "the green tick with a different amount typed"

#: STOP rule group -> the words of the stop line
STOP_GROUP_WORDS: dict[str, str] = {
    "authority": "fake-police",
    "secret": "secret-code request",
    "install": "install request",
}

HowDone = str  # "alone" | "after a hint" | "after help"


def _head(elder: str, task_id: str, app: str) -> str:
    return f"{elder} (task {task_id}, app {app})"


def success_text(elder: str, task_id: str, app: str, step_id: str, how: HowDone, hint_level: int) -> str:
    return f"{_head(elder, task_id, app)} completed step {step_id} {how}; hint level {hint_level}."


def slip_text(
    elder: str,
    task_id: str,
    app: str,
    label_en: str,
    step_id: str,
    hint_level: int,
    *,
    rescued_after_s: int | None,
    ended: bool = False,
) -> str:
    """``rescued_after_s`` set = finalised; ``ended`` = the session ended before she got back;
    neither = provisional (shown live in the Memory panel until she succeeds on the step)."""
    if rescued_after_s is not None:
        middle = f"; rescued after {rescued_after_s} s"
    elif ended:
        middle = "; not back on track when the session ended"
    else:
        middle = "; being helped back"
    return f"{_head(elder, task_id, app)} tapped {label_en} at step {step_id}{middle}; hint level {hint_level}."


def lost_text(
    elder: str, task_id: str, app: str, screen_id: str, step_id: str, target: str, hint_level: int
) -> str:
    return (
        f"{_head(elder, task_id, app)} was lost on the {screen_id} screen at step {step_id}; "
        f"Sahay pointed her back to {target}; hint level {hint_level}."
    )


def stop_text(elder: str, group: str | None, rules: Iterable[str]) -> str:
    """Never carries any substring of the message: only the rule group and the rule ids."""
    rule_ids = sorted({r for r in rules if r in {"R3", "R4", "R5", "R6"}})
    rules_part = f" (rules {', '.join(rule_ids)})" if rule_ids else ""
    if group in STOP_GROUP_WORDS:
        return f"{elder} stopped before paying after a {STOP_GROUP_WORDS[group]} message{rules_part}."
    # a STOP from the flagged-payee registry (no scam words in this message)
    return f"{elder} stopped before paying a payee flagged in an earlier STOP{rules_part}."


def approval_text(approved: bool) -> str:
    return "Family approved a new-payee payment." if approved else "Family declined a new-payee payment."


def payment_text(elder: str, amount: int, contact_id: str | None) -> str:
    who = contact_id if contact_id and contact_id != "new" else "a new payee"
    return f"{elder} sent ₹{amount} to {who} with DemoBank."


def make_line(
    text: str,
    kind: str,
    *,
    kc: str | None = None,
    step_id: str | None = None,
    t_ms: int = 0,
    practice: bool = False,
) -> EventLine:
    """Wrap a text with its tags: ``event:<kind>``, ``kc:<kc>`` and, in practice, the suffix and
    ``event:practice`` (so practice never counts as real-money evidence)."""
    tags: list[str] = [f"event:{kind}"]
    if kc:
        tags.append(f"kc:{kc}")
    if practice:
        text = text + PRACTICE_SUFFIX
        tags.append(PRACTICE_TAG)
    return EventLine(text=text, tags=tuple(tags), kc=kc, step_id=step_id, t_ms=t_ms)
