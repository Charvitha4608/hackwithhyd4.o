"""confirm_intent guidance per understood intent (CONTRACTS 6, 8, 10.3; DEMO_SCRIPT Beat 2).

Every intent is confirmed with a photo + tick/cross; the transcript is never read back.
"""

from __future__ import annotations

import pytest

from app.contracts import Guidance
from app.data import load_family
from app.lines import LineBook
from app.llm.ladder import IntentOutcome
from app.voice.confirm import confirm_guidance


def confirm(intent: str, contact: str | None = None, amount: int | None = None, elder: str = "amma") -> Guidance:
    outcome = IntentOutcome(intent, contact, amount, 0.9, ["intent:fake"])  # type: ignore[arg-type]
    return confirm_guidance(outcome, elder_id=elder, lines=LineBook.load(), family=load_family())


def assert_confirm_basics(g: Guidance) -> None:
    assert g.action == "confirm_intent"
    assert g.hint_level == 0 and g.wait_ms_before_hint == 0
    assert g.target_element_id is None and g.soft_lock is False
    assert g.subtitle_en  # every confirm line has an English subtitle


def test_video_call_chinna_uses_the_variant_line() -> None:
    g = confirm("video_call", "chinna")
    assert_confirm_basics(g)
    assert g.line_id == "confirm_video_call__chinna" and g.contact_id == "chinna"
    assert g.navigate_to is None


def test_video_call_other_contact_uses_generic_line() -> None:
    g = confirm("video_call", "ravi")
    assert g.line_id == "confirm_video_call" and g.contact_id == "ravi"


def test_send_money() -> None:
    g = confirm("send_money", "chinna", 500)
    assert_confirm_basics(g)
    assert g.line_id.startswith("confirm_send_money") and g.contact_id == "chinna"


def test_stop_switch() -> None:
    g = confirm("stop_switch")
    assert_confirm_basics(g)
    assert g.line_id == "confirm_stop_switch" and g.contact_id is None


def test_im_lost_navigates_home() -> None:
    g = confirm("im_lost")
    assert_confirm_basics(g)
    assert g.line_id == "rescue_take_me_back" and g.navigate_to == "home.main" and g.contact_id is None


def test_small_talk_is_a_plain_acknowledgement() -> None:
    g = confirm("small_talk")
    assert_confirm_basics(g)
    assert g.line_id == "confirm_small_talk" and g.contact_id is None and g.navigate_to is None


@pytest.mark.parametrize(
    ("intent", "contact"),
    [("unknown", None), ("video_call", None), ("send_money", None), ("video_call", "stranger"), ("unknown", "chinna")],
)
def test_not_understood_shows_tiles(intent: str, contact: str | None) -> None:
    g = confirm(intent, contact)
    assert_confirm_basics(g)
    assert g.line_id == "confirm_not_understood" and g.contact_id is None and g.navigate_to is None


def test_audio_url_only_for_approved_rows() -> None:
    g = confirm("video_call", "chinna")
    row = LineBook.load().rows[g.line_id]
    assert (g.audio_url is not None) == row.approved


def test_unknown_elder_is_a_programming_error() -> None:
    with pytest.raises(KeyError):
        confirm("video_call", "chinna", elder="nobody")
