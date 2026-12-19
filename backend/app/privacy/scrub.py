"""privacy.scrub(): the REAL control that keeps secrets out of memory (AGENTS.md invariant 4).

Every memory write (``memory/gateway.py``), every Telegram text and every log line that could
carry user text goes through ``scrub()`` / ``scrub_item()``. Hindsight Memory Defense is also
requested on every bank, but on Hindsight Cloud it is Enterprise-only and its detectors miss
Indian PINs, OTPs, Aadhaar, UPI ids and account numbers (docs/DECISIONS.md, 16 Dec), so this
module must be enough on its own.

What is removed (replacement tokens are plain English in square brackets, so a judge reading the
Memory panel sees *that* something was removed, never what):

* UPI ids / e-mail-like handles ``name@bank``      -> ``[UPI id removed]``
* IFSC codes ``ABCD0123456``                       -> ``[IFSC removed]``
* masked payees ``xxxxxx7741``                      -> ``a new payee`` (even the last 4 digits go)
* card numbers (13-19 digits, spaced or dashed)     -> ``[card number removed]``
* Indian phone numbers (+91 / 10-digit mobile)      -> the contact id if it is a known family
  number, else ``[phone removed]``
* Aadhaar (12 digits, maybe 4-4-4)                  -> ``[Aadhaar number removed]``
* account numbers (9-18 bare digits)                -> ``[account number removed]``
* PINs / OTPs / CVVs / passwords: a digit run of 3+ digits next to such a word -> ``[secret removed]``
* digits spoken one group at a time ("4 8 2 1", "12 34 56"), 3+ dashed groups that are not a
  real date, and 4+ English digit words ("four eight two one") -> ``[number removed]``
  (``[secret removed]`` for digit words next to PIN/OTP/code)
* any other bare run of 4+ digits                   -> ``[number removed]``

What is kept: money (``₹30,000``, ``Rs 2000``, ``INR 500``, ``500 rupees``; at most 7 unbroken
digits, so ``Rs.123456789012`` is NOT money), real ISO dates (``2026-12-06``; month 01-12, day
01-31, never next to a secret word), a 4-digit year DIRECTLY after a month name ("late November
2026"; 1900-2099 only, never next to a secret word -- Hindsight's mental models write dates in
prose and a bare year is not a secret) and the small numbers of event lines ("after 9 s",
"hint level 1", "Day 8"). A bare year with no month ("in 2026") is still removed: the exception
is deliberately narrow.
Unicode digits (e.g. Telugu numerals) count as digits too (``\\d`` is Unicode-aware).

Pure functions: no I/O except the cached, read-only family list for phone -> contact mapping.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Mapping
from functools import lru_cache
from typing import Any

UPI_TOKEN = "[UPI id removed]"
IFSC_TOKEN = "[IFSC removed]"
MASKED_PAYEE_TOKEN = "a new payee"
CARD_TOKEN = "[card number removed]"
PHONE_TOKEN = "[phone removed]"
AADHAAR_TOKEN = "[Aadhaar number removed]"
ACCOUNT_TOKEN = "[account number removed]"
SECRET_TOKEN = "[secret removed]"
NUMBER_TOKEN = "[number removed]"

# --- patterns ---------------------------------------------------------------------------------

#: name@handle (UPI ids; also catches e-mail addresses, which are never needed in memory)
_UPI = re.compile(r"(?<![\w.\-])[\w.\-]{2,256}@[A-Za-z][A-Za-z0-9.\-]{1,64}(?![\w@])")
#: IFSC: 4 letters, a zero, 6 letters/digits
_IFSC = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{4}0[A-Za-z0-9]{6}(?![A-Za-z0-9])")
#: masked payee (contracts PAYEE_MASKED_PATTERN): 4+ x/X/* then 4 digits
_MASKED = re.compile(r"(?<![\w*])[xX*]{4,}\d{4}(?!\d)")
#: 13-19 digits, single spaces or dashes allowed between digits
_CARD = re.compile(r"(?<![\d])\d(?:[ -]?\d){12,18}(?![\d])")
#: Indian mobile: optional +91 / 91 / 0 prefix, then 10 digits starting 6-9 (5+5 split allowed)
_PHONE = re.compile(r"(?<![\d+])(?:(?:\+|00)?91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}(?![\d])")
#: Aadhaar: 12 digits, optionally 4-4-4 with spaces or dashes
_AADHAAR = re.compile(r"(?<![\d])\d{4}[ -]?\d{4}[ -]?\d{4}(?![\d])")
#: bank account numbers: 9-18 bare digits
_ACCOUNT = re.compile(r"(?<![\d])\d{9,18}(?![\d])")
#: words that make a nearby digit run a secret
_SECRET_WORDS = (
    r"m?pin|otp|o\.t\.p|cvv|cvc|password|passwd|passcode|pass\s?code|code|secret(?:\s+(?:number|code))?"
)
#: "PIN is 4321", "OTP: 482913", "my upi pin 1 2 3 4" (3+ digits, spaces/dashes allowed)
_SECRET_AFTER = re.compile(
    rf"(?P<kw>\b(?:{_SECRET_WORDS})\b)(?P<gap>[^\d\n]{{0,25}}?)(?P<num>\d(?:[ -]?\d){{2,}})(?![\d])",
    re.IGNORECASE,
)
#: "4321 is my PIN", "482913 is the OTP"
_SECRET_BEFORE = re.compile(
    rf"(?<![\d])(?P<num>\d(?:[ -]?\d){{2,}})(?P<gap>[^\d\n]{{0,15}}?)(?P<kw>\b(?:{_SECRET_WORDS})\b)",
    re.IGNORECASE,
)
#: any other bare run of 4+ digits
_BARE = re.compile(r"(?<![\d])\d{4,}(?![\d])")
#: 4+ digits spoken or typed one small group at a time: "4 8 2 1", "12 34 56", "123 456"
_SPACED = re.compile(r"(?<![\d])\d{1,3}(?: \d{1,3})+(?![\d])")
#: 3+ dash-joined digit groups that are not a real ISO date ("1234-56-78")
_DASHED = re.compile(r"(?<![\d])\d{1,4}(?:-\d{1,4}){2,}(?![\d])")
#: digits spoken as English words: "four eight two one" (4 or more in a row)
_DIGIT_WORD = r"(?:zero|oh|one|two|three|four|five|six|seven|eight|nine)"
_SPOKEN = re.compile(rf"\b{_DIGIT_WORD}(?:[\s,.-]+{_DIGIT_WORD}){{3,}}\b", re.IGNORECASE)
#: ISO dates are not personal secrets and event lines / chips need them (validated in _protect)
_ISO_DATE = re.compile(
    r"(?<![\d])(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?(?![\d])"
)
#: month names, full and the usual abbreviations, for the month-year exception below
_MONTHS = (
    "january|february|march|april|may|june|july|august|september|october|november|december"
    "|jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec"
)
#: "late November 2026" -- a year directly after a month name is a date in prose, not a secret.
#: Only 1900-2099, so "November 4821" is still removed, and _protect_span still refuses it next
#: to a secret word. Hindsight's mental models write dates this way (docs/DECISIONS.md, 19 Dec).
_MONTH_YEAR = re.compile(rf"\b(?:{_MONTHS})\.?\s+(?:19|20)\d{{2}}(?![\d])", re.IGNORECASE)
_SECRET_WORD_RE = re.compile(rf"\b(?:{_SECRET_WORDS})\b", re.IGNORECASE)
#: a money amount is at most this many digits (₹99,99,999); longer runs are never "money"
MONEY_MAX_DIGITS = 7

_MONEY_BEFORE = re.compile(r"(?:₹|\brs\.?|\binr)\s*$", re.IGNORECASE)
_MONEY_AFTER = re.compile(r"^\s*(?:rupees?\b|rs\b\.?|inr\b|/-)", re.IGNORECASE)
#: placeholders used while scrubbing so protected spans are never matched by later rules
_PROTECT_OPEN, _PROTECT_CLOSE = "", ""


def _money_shaped(raw: str) -> bool:
    """Only a short unbroken run can be an amount. A 12-digit (Aadhaar-shaped) or 13-19 digit
    (card-shaped) run, or spaced / dashed groups, is never exempted as money, even after a ₹."""
    digits = _digits(raw)
    return 0 < len(digits) <= MONEY_MAX_DIGITS and not re.search(r"\d[ -]+\d", raw)


def _is_money(text: str, start: int, end: int) -> bool:
    """A short digit run directly preceded by ₹ / Rs / INR or followed by 'rupees' is an amount."""
    if not _money_shaped(text[start:end]):
        return False
    return bool(_MONEY_BEFORE.search(text[max(0, start - 8) : start]) or _MONEY_AFTER.match(text[end : end + 10]))


def _near_secret_word(text: str, start: int, end: int) -> bool:
    return bool(_SECRET_WORD_RE.search(text[max(0, start - 25) : start]) or _SECRET_WORD_RE.search(text[end : end + 15]))


def _grouped(pattern: re.Pattern[str], token: str) -> Callable[[str], str]:
    """Digit groups that together hold 4+ digits are one number (spoken PINs, odd separators)."""

    def apply(text: str) -> str:
        return pattern.sub(lambda m: token if len(_digits(m.group(0))) >= 4 else m.group(0), text)

    return apply


def _digits(s: str) -> str:
    return "".join(ch for ch in s if ch.isdigit())


@lru_cache(maxsize=1)
def _known_phones() -> Mapping[str, str]:
    """Last 10 digits of a family contact's phone -> contact id (empty if family.json has none).

    family.json carries no phone numbers today; the mapping exists so a number Sahay *does*
    know becomes "chinna" in memory instead of a bare "[phone removed]".
    """
    try:
        from app.data import load_family

        fam = load_family()
    except Exception:  # noqa: BLE001 - scrubbing must never fail because data could not load
        return {}
    out: dict[str, str] = {}
    for c in fam.contacts:
        phone = getattr(c, "phone", None)
        if isinstance(phone, str) and len(_digits(phone)) >= 10:
            out[_digits(phone)[-10:]] = c.contact_id
    return out


def _sub_unless_money(pattern: re.Pattern[str], token: str | Callable[[str], str]) -> Callable[[str], str]:
    def apply(text: str) -> str:
        def repl(m: re.Match[str]) -> str:
            if _is_money(text, m.start(), m.end()):
                return m.group(0)
            return token(m.group(0)) if callable(token) else token

        return pattern.sub(repl, text)

    return apply


def _luhn_ok(number: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(number)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def _card(text: str) -> str:
    """Grouped 13-19 digit runs are cards; a bare run is a card only if it passes Luhn
    (otherwise the account rule below removes it with a more accurate label)."""

    def repl(m: re.Match[str]) -> str:
        raw = m.group(0)
        if _is_money(text, m.start(), m.end()):
            return raw
        digits = _digits(raw)
        if raw == digits and not (len(digits) >= 13 and _luhn_ok(digits)):
            return raw
        return CARD_TOKEN

    return _CARD.sub(repl, text)


def _phone_token(raw: str) -> str:
    contact = _known_phones().get(_digits(raw)[-10:])
    return contact or PHONE_TOKEN


def _secret_after(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        gap = m.group("gap")
        money_gap = _MONEY_BEFORE.search(gap) and _money_shaped(m.group("num"))
        if money_gap or _is_money(text, m.start("num"), m.end("num")):
            return m.group(0)
        return f"{m.group('kw')}{gap}{SECRET_TOKEN}"

    return _SECRET_AFTER.sub(repl, text)


def _secret_before(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        if _is_money(text, m.start("num"), m.end("num")):
            return m.group(0)
        return f"{SECRET_TOKEN}{m.group('gap')}{m.group('kw')}"

    return _SECRET_BEFORE.sub(repl, text)


#: order matters: the most specific shapes first, then secrets by context, then any long number
_RULES: tuple[Callable[[str], str], ...] = (
    lambda t: _UPI.sub(UPI_TOKEN, t),
    lambda t: _IFSC.sub(IFSC_TOKEN, t),
    lambda t: _MASKED.sub(MASKED_PAYEE_TOKEN, t),
    _secret_after,
    _secret_before,
    _card,
    _sub_unless_money(_PHONE, _phone_token),
    _sub_unless_money(_AADHAAR, AADHAAR_TOKEN),
    _sub_unless_money(_ACCOUNT, ACCOUNT_TOKEN),
    _grouped(_SPACED, NUMBER_TOKEN),
    _grouped(_DASHED, NUMBER_TOKEN),
    _sub_unless_money(_BARE, NUMBER_TOKEN),
)


#: Telugu (and other Indic scripts) need ZWJ / ZWNJ to render some letters, so those two are only
#: dropped when they sit inside a run of digits; every other invisible format character goes.
_JOINERS = "\u200c\u200d"
_JOINER_IN_DIGITS = re.compile(rf"(?<=\d)[{_JOINERS}]+(?=\d)")


def _strip_hidden(text: str) -> str:
    """Remove invisible format characters (Unicode category Cf: zero-width space, soft hyphen,
    BOM, direction marks) so "4\u200b8\u200b2\u200b1" cannot hide a PIN from the digit rules."""
    text = "".join(ch for ch in text if ch in _JOINERS or unicodedata.category(ch) != "Cf")
    return _JOINER_IN_DIGITS.sub("", text)


def scrub(text: str) -> str:
    """Remove PINs, OTPs, phone/account/IFSC/Aadhaar/card numbers and UPI ids from ``text``.

    Money amounts, ISO dates and small numbers are kept, so event lines stay readable.
    Idempotent: ``scrub(scrub(x)) == scrub(x)``.
    """
    if not text:
        return text
    # Protect ISO dates (event timestamps, chip dates) from the number rules. The placeholder
    # index is spelled with letters (0 -> a, 1 -> b, ...) so no rule can see a digit in it.
    protected: list[str] = []

    def _protect_span(m: re.Match[str]) -> str:
        """Hold a span back from the number rules, unless it sits next to a secret word."""
        if _near_secret_word(m.string, m.start(), m.end()):
            return m.group(0)
        protected.append(m.group(0))
        return _PROTECT_OPEN + _letters(len(protected) - 1) + _PROTECT_CLOSE

    def _protect(m: re.Match[str]) -> str:
        # only a real calendar date, and never one next to PIN/OTP/code ("pin 2026-12-06")
        if not (1 <= int(m.group("m")) <= 12 and 1 <= int(m.group("d")) <= 31):
            return m.group(0)
        return _protect_span(m)

    work = _strip_hidden(text).replace(_PROTECT_OPEN, "").replace(_PROTECT_CLOSE, "")
    # digits spoken as words are removed first ("OTP is four eight two one")
    work = _SPOKEN.sub(lambda m: SECRET_TOKEN if _near_secret_word(m.string, m.start(), m.end()) else NUMBER_TOKEN,
                       work)
    work = _ISO_DATE.sub(_protect, work)
    # "late November 2026": a year in prose, written by Hindsight's mental models
    work = _MONTH_YEAR.sub(_protect_span, work)
    for rule in _RULES:
        work = rule(work)
    return _PLACEHOLDER.sub(lambda m: protected[_index(m.group(1))], work)


_PLACEHOLDER = re.compile(rf"{_PROTECT_OPEN}([a-j]+){_PROTECT_CLOSE}")


def _letters(n: int) -> str:
    return "".join(chr(ord("a") + int(d)) for d in str(n))


def _index(letters: str) -> int:
    return int("".join(str(ord(ch) - ord("a")) for ch in letters))


def scrub_item(obj: Any) -> Any:
    """Scrub every string inside ``obj`` (dict values, list/tuple/set items, nested), keep keys.

    Used on whole retain items (content, context, metadata values, entities) so nothing slips
    through a field that "only" holds metadata.
    """
    if isinstance(obj, str):
        return scrub(obj)
    if isinstance(obj, Mapping):
        return {k: scrub_item(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [scrub_item(v) for v in obj]
    if isinstance(obj, tuple):
        return tuple(scrub_item(v) for v in obj)
    if isinstance(obj, (set, frozenset)):
        return type(obj)(scrub_item(v) for v in obj)
    return obj
