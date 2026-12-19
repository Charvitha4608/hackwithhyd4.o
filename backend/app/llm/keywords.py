"""Deterministic intent matching: the ladder's keyword rung and the FakeLLM's brain.

Why it exists: when every Groq model is rate-limited or down (or the demo runs offline), "video
call chinna" must still work. This is plain code, so it is predictable on stage:

* **Task keywords** (English only: agents never invent Telugu, including romanised Telugu; native
  speakers can extend ``TASK_KEYWORDS``). A word matches exactly, or by rapidfuzz ``ratio >= 85``
  for words of 5+ letters ("vidio" -> "video"). Priority when several tasks match:
  stop_switch > send_money > video_call > im_lost > small_talk ("help me video call chinna" is a
  call; small_talk is last so a greeting attached to a real task never steals it, e.g. "hi, can
  you call chinna").
* **Contact aliases** from ``Contact.all_aliases()`` (English name, Telugu-script, romanised and
  translated aliases, e.g. "little one" -> chinna) with rapidfuzz ``token_set_ratio >= 85``.
  Two different contacts tied for the best score = ambiguous = no contact (picture tiles).
* **Amount**: the first number in the transcript ("500", "Rs.5,000", Telugu digits too).
* **Learned words** (``learnable_phrase`` / ``match_learned``): her own phrase for a task + person,
  learned when she picked a picture tile after Sahay did not understand her. The phrase is
  normalised with every number removed (an amount is never learned), and a new sentence must
  match the WHOLE phrase (rapidfuzz ``ratio >= 90``), so "the boy" cannot hijack "video call
  the boy's teacher". Two different meanings tied = no match = picture tiles again.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from rapidfuzz import fuzz

from app.contracts import Intent
from app.data import Contact

ALIAS_THRESHOLD = 85
#: whole-phrase similarity for a learned phrase (stricter than aliases: it was heard only once)
LEARNED_THRESHOLD = 90
#: a learnable phrase: at most this many characters and words (a sentence, not a story)
LEARNED_MAX_CHARS = 60
LEARNED_MAX_WORDS = 8
KEYWORD_THRESHOLD = 85
#: shorter words only match exactly ("pay" must not fuzzy-match "play")
FUZZY_MIN_LEN = 5

#: phrases (one or more words) per intent, in priority order
TASK_KEYWORDS: dict[Intent, tuple[str, ...]] = {
    "stop_switch": ("stop switch", "safety switch", "block payments", "block all payments"),
    "send_money": ("money", "send", "pay", "rupees", "rupee", "rs", "transfer", "payment"),
    "video_call": ("video", "call", "face", "camera"),
    "im_lost": ("lost", "help", "back", "stuck", "confused", "home", "start again"),
    "small_talk": ("hi", "hello", "hey", "thanks", "thank you", "good morning", "good evening", "how are you"),
}
#: tasks that need a contact before Sahay can show a confirmation photo
NEEDS_CONTACT: frozenset[str] = frozenset({"video_call", "send_money"})

_AMOUNT = re.compile(r"\d[\d,]*")
_DIGIT_LETTER = re.compile(r"(\d)([^\W\d_])")
_LETTER_DIGIT = re.compile(r"([^\W\d_])(\d)")


@dataclass(frozen=True)
class KeywordMatch:
    intent: Intent
    contact_id: str | None
    amount: int | None
    confidence: float


def normalise(text: str) -> str:
    """Lower case; every char that is not a letter, digit or combining mark becomes a space.
    (Marks are kept on purpose: Telugu vowel signs are marks, and dropping them breaks words.)"""
    out = []
    for ch in str(text).lower().replace("₹", " rs "):
        cat = unicodedata.category(ch)
        out.append(ch if cat[0] in ("L", "N", "M") else " ")
    # "500rs" -> "500 rs", "rs500" -> "rs 500": numbers and words are separate tokens
    joined = _DIGIT_LETTER.sub(r"\1 \2", _LETTER_DIGIT.sub(r"\1 \2", "".join(out)))
    return " ".join(joined.split())


def _phrase_in(phrase: str, words: Sequence[str]) -> bool:
    parts = phrase.split()
    n = len(parts)
    for i in range(len(words) - n + 1):
        window = words[i : i + n]
        if all(_word_match(p, w) for p, w in zip(parts, window, strict=True)):
            return True
    return False


def _word_match(keyword: str, word: str) -> bool:
    if keyword == word:
        return True
    if len(keyword) >= FUZZY_MIN_LEN and len(word) >= FUZZY_MIN_LEN - 1:
        return fuzz.ratio(keyword, word) >= KEYWORD_THRESHOLD
    return False


def match_task(transcript: str) -> Intent | None:
    """The highest-priority task whose keywords appear, or None."""
    words = normalise(transcript).split()
    if not words:
        return None
    for intent, phrases in TASK_KEYWORDS.items():
        if any(_phrase_in(p, words) for p in phrases):
            return intent
    return None


def match_contact(transcript: str, contacts: Sequence[Contact]) -> str | None:
    """The contact whose alias best matches (token_set_ratio >= 85); None if none or a tie
    between different contacts (a wrong photo is worse than picture tiles)."""
    text = normalise(transcript)
    if not text:
        return None
    best_score = 0.0
    best: set[str] = set()
    for contact in contacts:
        for alias in contact.all_aliases():
            a = normalise(alias)
            if not a:
                continue
            score = fuzz.token_set_ratio(a, text)
            if score < ALIAS_THRESHOLD:
                continue
            if score > best_score:
                best_score, best = score, {contact.contact_id}
            elif score == best_score:
                best.add(contact.contact_id)
    return next(iter(best)) if len(best) == 1 else None


def parse_amount(transcript: str) -> int | None:
    """First whole number in the text: "500", "5,000", Telugu digits. None if there is none."""
    m = _AMOUNT.search(str(transcript))
    if not m:
        return None
    digits = m.group(0).replace(",", "")
    try:
        value = int(digits)
    except ValueError:
        return None
    return value if value > 0 else None


def keyword_intent(transcript: str, contacts: Sequence[Contact]) -> KeywordMatch:
    """Task keywords + alias match + amount, normalised so each intent carries only its fields."""
    intent = match_task(transcript)
    if intent is None:
        return KeywordMatch("unknown", None, None, 0.0)
    if intent in NEEDS_CONTACT:
        contact = match_contact(transcript, contacts)
        amount = parse_amount(transcript) if intent == "send_money" else None
        return KeywordMatch(intent, contact, amount, 0.6 if contact else 0.4)
    return KeywordMatch(intent, None, None, 0.6)


def learnable_phrase(transcript: str | None) -> str | None:
    """Her phrase as Sahay would learn it: normalised, every number and "rs" removed (amounts are
    never learned), at least one letter, at most LEARNED_MAX_WORDS words / LEARNED_MAX_CHARS
    characters. None if nothing is left to learn."""
    if not transcript:
        return None
    words = [w for w in normalise(transcript).split() if not any(ch.isdigit() for ch in w) and w != "rs"]
    phrase = " ".join(words)
    if not phrase or len(words) > LEARNED_MAX_WORDS or len(phrase) > LEARNED_MAX_CHARS:
        return None
    return phrase


def match_learned(transcript: str | None, learned: Mapping[str, tuple[str, str]]) -> str | None:
    """The learned phrase this transcript says (whole-phrase ratio >= LEARNED_THRESHOLD), or None.
    ``learned``: phrase -> (intent, contact_id). A tie between different meanings -> None."""
    phrase = learnable_phrase(transcript)
    if phrase is None or not learned:
        return None
    best_score = 0.0
    best: dict[tuple[str, str], str] = {}
    for known, meaning in learned.items():
        score = 100.0 if known == phrase else fuzz.ratio(known, phrase)
        if score < LEARNED_THRESHOLD:
            continue
        if score > best_score:
            best_score, best = score, {meaning: known}
        elif score == best_score:
            best.setdefault(meaning, known)
    return next(iter(best.values())) if len(best) == 1 else None
