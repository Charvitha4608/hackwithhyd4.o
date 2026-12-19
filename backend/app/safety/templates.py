"""Fixed wording for STOP / approval chips and family Telegram messages. PURE: no I/O, no clock.

Invariant 3 (AGENTS.md): nothing here ever sees the message that was checked. Every sentence is a
template filled only with our own values (rule ids, scoreboard numbers, the elder's display name,
the amount and the MASKED payee). Spoken STOP lines are pre-recorded (``stop_line``); chips are
English text for family and judges (the phone shows an icon + digits).

* ``rule_chips``        - one chip per fired rule (source "rule"), strongest first.
* ``own_safety_chips``  - chips from her own skill scoreboard (source "own"): the biggest payment
                          she ever made, and "second fake-police message this month". Built from
                          numbers, so they also work when Hindsight is offline (source cache).
* ``person_amount_chip`` - rule R7's own chip: "You usually send Arjun up to ₹2,000 (3 payments);
                          this is ₹20,000", from her per-person payment history.
* ``alert_text``        - the STOP alert to family: no amount, no digits, no message text.
* ``approval_text``     - the Approve/Decline request: amount + masked payee + why (she agreed by
                          voice to ask family).
* ``decision_text``     - the approval message after a decision (the buttons are removed).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from datetime import datetime, timedelta
from typing import Literal

from app.contracts import Chip
from app.engine.learner import Scoreboard

#: rule id -> chip text (CONTRACTS 11 "Chips")
RULE_CHIP_TEXT: dict[str, str] = {
    "R1": "This person is not in your family list",
    "R2": "Much bigger than you usually send",
    "R3": "Nobody honest asks you to hide it from family",
    "R4": "Real police never ask for money",
    "R5": "No one genuine asks for your OTP or PIN",
    "R6": "Never install an app a caller asks for",
    "R7": "Much more than you usually send this person",
}
#: chip order: the reason that is easiest to grasp first (police), payment rules last
RULE_CHIP_ORDER: tuple[str, ...] = ("R4", "R3", "R5", "R6", "R7", "R1", "R2")

#: STOP group -> base STOP line (the runtime/LineBook resolves the trusted-person variant)
STOP_LINES: dict[str, str] = {
    "authority": "stop_police",
    "secret": "stop_secret",
    "install": "stop_install",
}
#: used when the STOP came only from the STOP-flagged payee registry (no R3-R6 in this check)
DEFAULT_STOP_LINE = "stop_police"

#: STOP group -> what the chip calls one such event
STOP_GROUP_LABEL: dict[str, str] = {
    "authority": "fake-police message",
    "secret": "request for your secret code",
    "install": "request to install an app",
}
#: "this month" = the 30 days up to and including today (simulated)
REPEAT_WINDOW_DAYS = 30

_ORDINALS = ("First", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh", "Eighth", "Ninth", "Tenth")
_MASKED = re.compile(r"^[xX*]{4,}[0-9]{4}$")

ApprovalStatusText = Literal["approved", "declined", "expired"]


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------


def format_inr(amount: int) -> str:
    """Indian digit grouping with the rupee sign: 2000 -> '₹2,000', 150000 -> '₹1,50,000'."""
    sign = "-" if amount < 0 else ""
    digits = str(abs(int(amount)))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups: list[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        digits = ",".join(groups) + "," + tail
    return f"{sign}₹{digits}"


def ordinal_word(n: int) -> str:
    """1 -> 'First', 2 -> 'Second' ... 10 -> 'Tenth', then '11th', '12th', '21st' ..."""
    if 1 <= n <= len(_ORDINALS):
        return _ORDINALS[n - 1]
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def safe_masked(payee_masked: str | None) -> str | None:
    """The masked payee only if it really is masked (invariant 4: never a full number)."""
    if payee_masked and _MASKED.fullmatch(payee_masked.strip()):
        return payee_masked.strip()
    return None


# ---------------------------------------------------------------------------
# Chips
# ---------------------------------------------------------------------------


def rule_chips(rules: Iterable[str]) -> list[Chip]:
    """One 'rule' chip per fired rule, in RULE_CHIP_ORDER, without duplicates."""
    fired = set(rules)
    return [Chip(text=RULE_CHIP_TEXT[r], source="rule") for r in RULE_CHIP_ORDER if r in fired]


def own_safety_chips(scoreboard: Scoreboard | None, group: str | None, *, now: datetime) -> list[Chip]:
    """Chips from HER scoreboard (frozen before this check, so the current STOP is not counted).

    (a) max_paid > 0 -> "You've never sent more than ₹2,000".
    (b) a STOP group and >= 1 earlier STOP of that group in the last 30 days ->
        "Second fake-police message this month" (ordinal = earlier + 1, last_seen = the latest).
    Memory OFF: the runtime passes no scoreboard (or a fresh one) and gets no chips.
    """
    if scoreboard is None:
        return []
    chips: list[Chip] = []
    if scoreboard.max_paid > 0:
        chips.append(Chip(text=f"You've never sent more than {format_inr(scoreboard.max_paid)}", source="own"))
    if group and group in STOP_GROUP_LABEL:
        today = now.date()
        since = today - timedelta(days=REPEAT_WINDOW_DAYS)
        prior = [d for d in scoreboard.stop_stat(group).dates if since <= d <= today]
        if prior:
            chips.append(Chip(
                text=f"{ordinal_word(len(prior) + 1)} {STOP_GROUP_LABEL[group]} this month",
                source="own",
                proof_count=len(prior),
                last_seen=max(prior),
            ))
    return chips


def person_amount_chip(scoreboard: Scoreboard | None, contact_id: str | None, name_en: str,
                       amount: int | None) -> Chip | None:
    """R7's own-history chip: what she usually sends THIS person, from her scoreboard (so it also
    works when Hindsight is offline). None when there is no history or no amount."""
    if scoreboard is None or amount is None or not contact_id:
        return None
    stat = scoreboard.payee_stat(contact_id)
    if stat.count == 0 or stat.max_amount <= 0:
        return None
    times = "payment" if stat.count == 1 else "payments"
    return Chip(
        text=(f"You usually send {name_en} up to {format_inr(stat.max_amount)} "
              f"({stat.count} {times}); this is {format_inr(amount)}"),
        source="own",
        proof_count=stat.count,
        last_seen=stat.last_seen,
    )


def stop_line(group: str | None) -> str:
    """Base STOP line for the strongest rule group (variant resolved later by LineBook)."""
    if group is None:
        return DEFAULT_STOP_LINE
    return STOP_LINES.get(group, DEFAULT_STOP_LINE)


# ---------------------------------------------------------------------------
# Family messages (Telegram)
# ---------------------------------------------------------------------------


def _pronouns(pronoun: Literal["she", "he"]) -> tuple[str, str]:
    return ("He", "him") if pronoun == "he" else ("She", "her")


def alert_text(elder_display: str, *, pronoun: Literal["she", "he"] = "she") -> str:
    """STOP alert to family. Deliberately NO amount, NO digits and NO words from the message:
    family only needs to know she is safe and should be called."""
    subj, obj = _pronouns(pronoun)
    return f"{elder_display} did the right thing by stopping. {subj}'s safe. Please call {obj}."


def approval_text(
    elder_display: str,
    amount: int | None,
    payee_masked: str | None,
    chip_texts: Sequence[str],
    *,
    payee_name: str | None = None,
    pronoun: Literal["she", "he"] = "she",
) -> str:
    """Approve/Decline request for a new payee + big amount, or a payment far above what she
    usually sends a family contact (R7). Never for a STOP (invariant 8).

    Includes the amount, the masked payee (or a family-list name such as "Dr. Rao") and the chip
    texts; she agreed by voice that Sahay may ask family. A payee string that is not a proper
    mask is dropped, so a full account number can never reach Telegram.
    """
    subj, _ = _pronouns(pronoun)
    money = format_inr(amount) if amount is not None else "money (the amount could not be read)"
    masked = safe_masked(payee_masked)
    if payee_name:
        payee = payee_name
    elif masked:
        payee = f"a new payee {masked}"
    else:
        payee = "a payee who is not in the family list"
    lines = [
        "Sahay (DemoBank, no real money moves)",
        f"{elder_display} wants to send {money} to {payee}.",
    ]
    reasons = [t.strip() for t in chip_texts if t and t.strip()]
    if reasons:
        lines.append("Why you are asked: " + "; ".join(reasons) + ".")
    lines.append(f"{subj} agreed that Sahay may ask you. Please tap Approve or Decline.")
    return "\n".join(lines)


def decision_text(base: str, status: ApprovalStatusText | str, who: str | None = None) -> str:
    """The approval message after the decision (the Telegram buttons are removed with it)."""
    by = (who or "").strip() or "family"
    if status == "approved":
        tail = f"Approved by {by}."
    elif status == "declined":
        tail = f"Declined by {by}. The payment will not be sent."
    elif status == "expired":
        tail = "No answer in time, so the payment was declined."
    elif status == "stopped":
        tail = "Cancelled: a Sahay STOP flagged this payee. A STOP is final, so the payment will not be sent."
    else:
        tail = "This request is closed."
    return f"{base}\n\n{tail}"
