"""Invariant 4: PINs, OTPs, account/card/Aadhaar/phone numbers and UPI ids never reach memory.

privacy.scrub() is the real control (Hindsight Memory Defense is Enterprise-only on Cloud and
misses Indian formats), so these tests are the proof.
"""

from __future__ import annotations

import re

import pytest

from app.config import get_settings
from app.engine.types import EventLine
from app.memory.fake_memory import FakeMemory
from app.memory.gateway import MemoryGateway
from app.privacy import scrub, scrub_item
from app.privacy.scrub import (
    AADHAAR_TOKEN,
    ACCOUNT_TOKEN,
    CARD_TOKEN,
    IFSC_TOKEN,
    MASKED_PAYEE_TOKEN,
    NUMBER_TOKEN,
    PHONE_TOKEN,
    SECRET_TOKEN,
    UPI_TOKEN,
)

#: (input, the sensitive part that must not survive, the token expected instead)
SECRETS: list[tuple[str, str, str]] = [
    ("my PIN is 4321", "4321", SECRET_TOKEN),
    ("OTP 482913", "482913", SECRET_TOKEN),
    ("pin: 1234", "1234", SECRET_TOKEN),
    ("Your OTP is 482913. Never share it.", "482913", SECRET_TOKEN),
    ("CVV 123", "123", SECRET_TOKEN),
    ("4321 is my PIN", "4321", SECRET_TOKEN),
    ("my password is 1234 5678", "1234 5678", SECRET_TOKEN),
    ("my upi pin 1 2 3 4", "1 2 3 4", SECRET_TOKEN),
    ("UPI ravi@okbank", "ravi@okbank", UPI_TOKEN),
    ("send to amma.reddy-55@oksbi please", "amma.reddy-55@oksbi", UPI_TOKEN),
    ("Aadhaar 2345 6789 0123", "2345 6789 0123", AADHAAR_TOKEN),
    ("aadhaar 234567890123", "234567890123", AADHAAR_TOKEN),
    ("card 4111 1111 1111 1111", "4111 1111 1111 1111", CARD_TOKEN),
    ("card 4111-1111-1111-1111", "4111-1111-1111-1111", CARD_TOKEN),
    ("card 4111111111111111", "4111111111111111", CARD_TOKEN),
    ("IFSC SBIN0001234", "SBIN0001234", IFSC_TOKEN),
    ("ifsc code abcd0xyz123", "abcd0xyz123", IFSC_TOKEN),
    ("call me on +91 98765 43210", "98765 43210", PHONE_TOKEN),
    ("my number 9876543210", "9876543210", PHONE_TOKEN),
    ("account 123456789012345", "123456789012345", ACCOUNT_TOKEN),
    ("pay xxxxxx7741 now", "7741", MASKED_PAYEE_TOKEN),
    ("year 1950", "1950", NUMBER_TOKEN),
]


@pytest.mark.parametrize(("text", "secret", "token"), SECRETS)
def test_sensitive_values_never_survive(text: str, secret: str, token: str) -> None:
    out = scrub(text)
    assert secret not in out
    assert token in out
    # no 4+ digit run is left anywhere (the bare-number backstop)
    assert not re.search(r"\d{4,}", out)


@pytest.mark.parametrize(
    "text",
    [
        "₹30,000",
        "Rs 2000",
        "Rs. 2000",
        "INR 2500",
        "500 rupees",
        "2500 rupees",
        "Amma sent ₹2000 to chinna with DemoBank.",
        "Amma (task video_call, app phone) tapped the clock icon (Recents) next to the star at step "
        "find_star; rescued after 9 s; hint level 1.",
        "Amma (task video_call, app phone) completed step tap_video alone; hint level 3.",
        "Amma stopped before paying after a fake-police message (rules R3, R4).",
        "Day 8",
        "after 12 s",
        "Family approved a new-payee payment.",
        "Amma (task send_money, app bank) completed step enter_pin after a hint; hint level 1.",
        "2026-12-06T18:00:01+05:30",
    ],
)
def test_money_dates_and_event_lines_are_unchanged(text: str) -> None:
    assert scrub(text) == text


#: review F5: formats that used to slip through (spoken digits, long runs after a money prefix,
#: ISO-date look-alikes). (input, the digits/words that must not survive)
LEAKS_F5: list[tuple[str, str]] = [
    ("4 8 2 1", "4 8 2 1"),
    ("she said 12 34 56", "12 34 56"),
    ("123 456", "123 456"),
    ("OTP is four eight two one", "four eight two one"),
    ("call four eight two one zero", "eight two one"),
    ("Rs.123456789012", "123456789012"),
    ("₹ 1234 5678 9012 3456", "1234"),
    ("INR 4111111111111111", "4111111111111111"),
    ("1234-56-78", "56-78"),
    ("pin 2026-12-06", "2026-12-06"),
    ("2026-12-06 is my pin", "2026-12-06"),
    ("2026-13-45", "13-45"),
]


@pytest.mark.parametrize(("text", "leak"), LEAKS_F5)
def test_f5_indian_formats_never_survive(text: str, leak: str) -> None:
    out = scrub(text)
    assert leak.casefold() not in out.casefold()
    assert not re.search(r"\d{4,}", out)
    assert len(re.findall(r"\d", out)) < 4  # no 4 digits left, even split up
    assert scrub(out) == out


def test_f5_money_and_real_dates_still_kept() -> None:
    assert scrub("Rs 1234567") == "Rs 1234567"  # 7 digits: still an amount
    assert scrub("sent ₹2000 3 times") == "sent ₹2000 3 times"
    assert scrub("on 2026-12-06 Amma called") == "on 2026-12-06 Amma called"
    assert scrub("10-12 days") == "10-12 days"


def test_money_next_to_a_secret_word_is_still_money() -> None:
    assert scrub("the OTP to send ₹5000") == "the OTP to send ₹5000"


def test_unicode_digits_count_as_digits() -> None:
    # Telugu digits 4 3 2 1 (U+0C6A U+0C69 U+0C68 U+0C67): a PIN in any script is removed
    assert "౪౩౨౧" not in scrub("pin ౪౩౨౧")


def test_scrub_is_idempotent_and_handles_empty() -> None:
    assert scrub("") == ""
    for text, _, _ in SECRETS:
        once = scrub(text)
        assert scrub(once) == once


def test_scrub_item_reaches_every_nested_string() -> None:
    item = {
        "content": "my PIN is 4321",
        "context": "OTP 482913",
        "metadata": {"note": "UPI ravi@okbank", "count": 3},
        "entities": [{"text": "card 4111 1111 1111 1111", "type": "CONCEPT"}],
        "tags": ("elder:amma", "call 9876543210"),
        "flag": True,
    }
    out = scrub_item(item)
    flat = repr(out)
    for secret in ("4321", "482913", "ravi@okbank", "4111", "9876543210"):
        assert secret not in flat
    assert out["metadata"]["count"] == 3 and out["flag"] is True
    assert out["tags"][0] == "elder:amma" and isinstance(out["tags"], tuple)
    assert set(out) == set(item)  # keys are kept


# ---------------------------------------------------------------------------
# The end-to-end proof: a PIN sent through the gateway never reaches the store
# ---------------------------------------------------------------------------


def _everything_stored(mem: FakeMemory) -> str:
    return repr([it.to_hindsight() for _, _, it in mem.retained])


async def test_pin_through_retain_session_never_reaches_memory() -> None:
    settings = get_settings()
    mem = FakeMemory(seed_community=False)
    gw = MemoryGateway(mem, settings)
    now = settings.clock.at_day(3)
    lines = [
        EventLine(text="Amma said my PIN is 4321 and OTP 482913", tags=("event:hint",)),
        EventLine(text="Amma typed UPI ravi@okbank and card 4111 1111 1111 1111", tags=("event:hint",), step_id="x9"),
        EventLine(text="Amma sent ₹2000 to chinna with DemoBank.", tags=("event:success",)),
    ]
    out = await gw.retain_session("amma", "sahay-amma-live", lines, session_id="live-ab12cd34", task="send_money",
                                  app="bank", now=now)
    assert out.written
    stored = _everything_stored(mem)
    for secret in ("4321", "482913", "ravi@okbank", "4111"):
        assert secret not in stored
    assert "₹2000" in stored  # money is kept
    assert all(secret not in line for line in out.lines for secret in ("4321", "482913"))


async def test_pin_through_retain_fact_never_reaches_memory() -> None:
    settings = get_settings()
    mem = FakeMemory(seed_community=False)
    gw = MemoryGateway(mem, settings)
    out = await gw.retain_fact("amma", "Her bank PIN is 4321, phone 9876543210", now=settings.clock.at_day(2))
    assert out.retained and out.bank_id == "sahay-amma-live"
    assert "4321" not in out.line and "9876543210" not in out.line
    stored = _everything_stored(mem)
    assert "4321" not in stored and "9876543210" not in stored
    assert out.to_response().line == out.line

def test_scrub_keeps_telugu_and_still_removes_secrets() -> None:
    """Teach Sahay accepts Telugu (families write in their own script), so the filter must keep
    the script intact while still taking out PINs, OTPs and phone numbers."""
    from app.privacy.scrub import scrub

    telugu = "\u0c1a\u0c3f\u0c28\u0c4d\u0c28"  # "chinna" in Telugu script
    out = scrub(f"{telugu} number 9876543210, pin 1234")
    assert telugu in out, "Telugu text must survive the scrubber"
    assert "9876543210" not in out and "1234" not in out


# --- a year written in prose ("late November 2026") -------------------------------------------
# Hindsight's mental models write dates as prose, so a bare 4-digit year reached the Notebook and
# scrub() replaced it with [number removed] (docs/DECISIONS.md, 19 Dec). The exception is narrow
# on purpose: the year must sit DIRECTLY after a month name, be 1900-2099, and not be next to a
# secret word. Everything below the first case must still be removed.

@pytest.mark.parametrize(
    "text",
    [
        "late November 2026 she slipped onto Recents",
        "throughout late November and early December 2026.",
        "In January 2026 she needed full guidance.",
        "Sep. 2026 was her best week",
        "between March 1999 and April 2000",
    ],
)
def test_a_year_after_a_month_name_is_kept(text: str) -> None:
    assert scrub(text) == text


@pytest.mark.parametrize(
    ("text", "gone"),
    [
        ("in 2026 she learned the star", "2026"),          # no month name: still a bare number
        ("her pin is November 2026", "2026"),              # next to a secret word
        ("OTP November 2026", "2026"),
        ("the code is December 2026", "2026"),
        ("November 4821", "4821"),                         # not a plausible year
        ("December 18995", "18995"),                       # 5 digits, not a year
        ("May 2026 2027 2028", "2027"),                    # only the first year is after a month
    ],
)
def test_the_month_year_exception_stays_narrow(text: str, gone: str) -> None:
    assert gone not in scrub(text)


def test_month_year_does_not_reopen_a_pin_or_phone_number() -> None:
    """The exception must not become a way to smuggle digits past the scrubber. With a secret
    word inside the _near_secret_word window the year itself is sacrificed too, which is the
    conservative direction and what we want."""
    out = scrub("In November 2026 her pin was 4821 and her phone is 9876543210")
    assert "4821" not in out and "9876543210" not in out
    assert "2026" not in out


def test_a_year_survives_a_sentence_that_also_holds_a_phone_number() -> None:
    """Far enough from any secret word, the year is kept and the number still goes."""
    out = scrub("She did it alone in late November 2026. Separately, her number is 9876543210.")
    assert "late November 2026" in out
    assert "9876543210" not in out


def test_month_year_is_idempotent() -> None:
    text = "She did it alone in late November 2026 and again in December 2026."
    assert scrub(scrub(text)) == scrub(text) == text
