"""The ``confirm_intent`` guidance for what the voice ladder understood (CONTRACTS 6, 8, 10.3).

Why: every intent is confirmed with a big photo + tick/cross, and the transcript is never read
back to her (AGENTS.md 7.6). This module turns an ``IntentOutcome`` into exactly one Guidance:

| understood                         | line (variant per contact)        | extra                     |
|------------------------------------|-----------------------------------|---------------------------|
| video_call + known contact         | confirm_video_call(__<contact>)   | contact_id                |
| send_money + known contact         | confirm_send_money(__<contact>)   | contact_id                |
| stop_switch                        | confirm_stop_switch               |                           |
| im_lost (outside a session)        | rescue_take_me_back               | navigate_to = home.main   |
| small_talk                         | confirm_small_talk                | no contact, no tick/cross |
| unknown / task without a person    | confirm_not_understood            | picture tiles, no contact |

``hint_level`` 0 and ``wait_ms_before_hint`` 0: a confirmation belongs to no step and is always
voiced. Pure: no I/O beyond the LineBook/Family values passed in.
"""

from __future__ import annotations

from app.contracts import Guidance
from app.data import Family
from app.lines import LineBook
from app.llm.keywords import NEEDS_CONTACT
from app.llm.ladder import IntentOutcome

NOT_UNDERSTOOD_LINE = "confirm_not_understood"
SMALL_TALK_LINE = "confirm_small_talk"
TAKE_ME_BACK_LINE = "rescue_take_me_back"
#: outside a session "take me back" always means the home screen (CONTRACTS 10.3)
TAKE_ME_BACK_SCREEN = "home.main"
_TASK_LINES = {
    "video_call": "confirm_video_call",
    "send_money": "confirm_send_money",
    "stop_switch": "confirm_stop_switch",
}


def confirm_guidance(outcome: IntentOutcome, *, elder_id: str, lines: LineBook, family: Family) -> Guidance:
    """One confirm_intent item for the outcome. Raises KeyError for an unknown elder (the route
    validates the elder first, so this is a programming error, not a user path)."""
    family.elder(elder_id)

    def item(line_id: str, **fields: object) -> Guidance:
        return lines.guidance("confirm_intent", line_id, hint_level=0, wait_ms_before_hint=0, **fields)

    intent = outcome.intent
    if intent == "im_lost":
        return item(TAKE_ME_BACK_LINE, navigate_to=TAKE_ME_BACK_SCREEN)
    if intent == "small_talk":
        return item(SMALL_TALK_LINE)
    if intent in NEEDS_CONTACT:
        contact = family.contact(outcome.contact_id)
        if contact is None:
            return item(NOT_UNDERSTOOD_LINE)
        return lines.guidance(
            "confirm_intent",
            _TASK_LINES[intent],
            variant_for=contact.contact_id,
            hint_level=0,
            wait_ms_before_hint=0,
            contact_id=contact.contact_id,
        )
    if intent == "stop_switch":
        return item(_TASK_LINES["stop_switch"])
    return item(NOT_UNDERSTOOD_LINE)
