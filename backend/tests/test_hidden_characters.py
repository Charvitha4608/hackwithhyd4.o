"""Attacker text cannot hide keywords or secrets with invisible or look-alike characters.

Invariants 3, 4 and 8 (AGENTS.md): a scam must still STOP, and a PIN must still be scrubbed,
when the text uses zero-width spaces, soft hyphens, full-width letters, Cyrillic look-alikes or
dotted acronyms ("C.B.I."). Telugu text, which needs ZWJ/ZWNJ, must be left alone.
"""

from __future__ import annotations

import pytest

from app.data import load_safety_keywords
from app.privacy.scrub import scrub
from app.safety.rules import check, message_rules

ZWSP = "\u200b"
SHY = "\u00ad"


@pytest.fixture(scope="module")
def kw():
    return load_safety_keywords()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (f"This is C{ZWSP}BI. Don{ZWSP}'t tell any{ZWSP}one. Share your O{ZWSP}TP now.", {"R3", "R4", "R5"}),
        ("This is ＣＢＩ. Share your ＯＴＰ now.", {"R4", "R5"}),
        (f"Share your O{SHY}TP now and install Any{SHY}Desk", {"R5", "R6"}),
        ("Share your \u041eTP now", {"R5"}),  # Cyrillic capital O
        ("This is C.B.I. Share your O.T.P now", {"R4", "R5"}),
        (f"Install Team{ZWSP}Viewer\u2060 please", {"R6"}),  # word joiner too
    ],
)
def test_hidden_characters_do_not_hide_scam_keywords(kw, text, expected):
    assert expected <= set(message_rules(text, kw))


def test_hidden_characters_still_stop_a_payment(kw):
    result = check(
        kind="payment",
        keywords=kw,
        payee_contact_id="new",
        payee_key="k",
        amount=500,
        message_text=f"N{ZWSP}I{ZWSP}A officer. Do not tell your son.",
        usual_max_payment=2000,
        approval_threshold=5000,
    )
    assert result.decision == "stop"


def test_ordinary_text_with_dots_is_not_flagged(kw):
    assert message_rules("Lunch at 1 p.m. with Ravi, e.g. at home", kw) == ()


@pytest.mark.parametrize(
    "text",
    [
        f"my PIN is 4{ZWSP}8{ZWSP}2{ZWSP}1",
        f"pin 4821{SHY}",
        "OTP ４８２１９３",
        "OTP 4\u200d8\u200c2\u200d1",  # joiners between digits
        "my pin is 48\u206021",  # word joiner
    ],
)
def test_hidden_characters_do_not_hide_secrets(text):
    out = scrub(text)
    assert "[secret removed]" in out
    assert not any(ch.isdigit() for ch in out)


def test_telugu_joiners_are_kept_and_scrub_stays_idempotent():
    text = "అమ్మ\u200c కి pin 4821"
    out = scrub(text)
    assert "అమ్మ\u200c" in out
    assert "4821" not in out
    assert scrub(out) == out
