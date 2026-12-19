"""Deterministic scam safety rules R1-R7 (docs/CONTRACTS.md 11). PURE: no I/O, no clock, no LLM.

Invariant 1 + 3 (AGENTS.md): whether something is a scam is decided here, by fixed keyword lists
from ``data/safety_keywords.json`` (passed in as ``keywords``, normally
``app.data.load_safety_keywords()``), never by a model. ``message_text`` is attacker-controlled:
it is only matched against the lists below. It is never stored on the result, never logged and
never put in an exception message (``SafetyInput`` hides it from ``repr``).

Rules
-----
* R1 unknown payee   - payment to a payee who is not a trusted family contact and was not approved
                       by the family earlier (opaque ``payee_key``).
* R2 big amount      - payment amount > max(3 x usual_max_payment, approval_threshold).
* R3 secrecy         - "don't tell anyone" ...
* R4 fake authority  - CBI, police, NIA, RBI, customs, "digital arrest" ...
* R5 asks for secret - a secret word (OTP, PIN ...) together with a request verb that is not
                       directly negated (see ``_r5_fires``).
* R6 install request - AnyDesk, TeamViewer, "screen share", ``.apk`` links ...
* R7 unusual for this person - a payment to a FAMILY contact she has paid at least
                       ``PERSON_MIN_PAYMENTS`` times before, for more than
                       ``PERSON_FACTOR`` x the largest she ever sent them and more than
                       ``PERSON_FLOOR`` rupees. The history comes from her skill scoreboard
                       (memory ON); with no history R7 cannot fire.

Decision: a STOP-flagged payee key -> ``stop`` first, whatever else. Then any of R3-R6 ->
``stop`` (final, invariant 8). Else R1 and R2 -> ``needs_approval``; an untrusted payee whose
amount could not be read -> ``needs_approval`` too (we cannot prove it is small). Else R7 ->
``needs_approval`` (the family, usually that very person, is asked). Else ``allow``.
R7 only ever ADDS a check: it can never turn a STOP or an approval request into ``allow``.

Matching (the ``_note`` in safety_keywords.json)
------------------------------------------------
* Case-insensitive (``casefold``); curly apostrophes count as straight ones; "don't" also
  matches "dont".
* English and Telugu-script phrases match on WORD BOUNDARIES, so "pin" is not found in
  "spinach", "nia" not in "pneumonia", "rbi" not in "herbicide". Telugu vowel signs are
  combining marks that Python's ``\\w`` does not count as word characters, so the boundary class
  adds the Indic blocks explicitly. A phrase that starts with punctuation (".apk") needs no
  boundary on that side, so "update.apk" matches but ".apkx" does not.
* English phrases ending in a letter also match a plural "s" ("PINs", "OTPs").
* Words inside a phrase may be separated by any run of spaces/punctuation ("screen-share").
* rapidfuzz fuzzy matching is used ONLY for multi-word romanised phrases (Telugu written in
  Latin letters is spelled many ways); single romanised words match exactly on boundaries.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Literal

from rapidfuzz import fuzz

from app.contracts import SafetyDecision, SafetyRule
from app.engine.learner import stop_group as _stop_group

SafetyKind = Literal["payment", "message"]

#: rules that make a STOP (final); R1 + R2 only ever ask the family
STOP_RULES: frozenset[str] = frozenset({"R3", "R4", "R5", "R6"})
#: the order rules are reported in (and the order rule chips are shown, templates.RULE_ORDER)
RULE_IDS: tuple[SafetyRule, ...] = ("R1", "R2", "R3", "R4", "R5", "R6", "R7")

#: R7: past payments to this person needed before "usual" means anything
PERSON_MIN_PAYMENTS = 2
#: R7: more than this many times the largest payment she ever sent this person
PERSON_FACTOR = 3
#: R7: and more than this many rupees (so ₹50 -> ₹200 never asks the family)
PERSON_FLOOR = 1000

#: keyword-file sections per phrase rule
_PHRASE_SECTIONS: dict[str, str] = {
    "R3": "R3_secrecy",
    "R4": "R4_fake_authority",
    "R6": "R6_install_request",
}
_R5_SECTION = "R5_asks_for_secret"

#: rapidfuzz.fuzz.ratio score (0-100) at which a multi-word romanised phrase counts as found
FUZZY_THRESHOLD = 85.0
#: R5: a negation counts only if it ends within this many tokens before the request verb
NEGATION_WINDOW = 2
#: R5: a conditional cancels the negation if it ends within this many tokens before it
CONDITIONAL_WINDOW = 3

# Word characters: Python's \w plus the Indic blocks (Devanagari .. Malayalam, U+0900-U+0D7F),
# because vowel signs/viramas (Mn/Mc) are not \w and would split a Telugu word in two.
_WORD = r"\wऀ-ൿ"
_WORD_CHAR = re.compile(f"[{_WORD}]")
_TOKEN = re.compile(f"[{_WORD}]+(?:'[{_WORD}]+)*")
_SEP = f"[^{_WORD}]+"
_APOSTROPHES = str.maketrans({"’": "'", "‘": "'", "ʼ": "'", "`": "'", "´": "'"})


# ---------------------------------------------------------------------------
# Payee keys
# ---------------------------------------------------------------------------


#: every masked payee is keyed as this many mask characters + its last 4 digits
_MASK_WIDTH = 6


def _normalise_masked(payee_masked: str | None) -> str:
    """'XXXXXX7741', '******7741' and 'xxxx7741' are the same masked payee: only the last 4
    digits identify it (contracts PAYEE_MASKED_PATTERN allows any mask length of 4 or more), so
    a shorter or longer mask can never slip past the STOP-flagged registry."""
    if not payee_masked:
        return ""
    digits = "".join(ch for ch in payee_masked if ch.isdigit())
    if not digits:
        return payee_masked.strip().lower().replace("*", "x")
    return "x" * _MASK_WIDTH + digits[-4:]


def payee_key(elder_id: str, contact_id: str | None, payee_masked: str | None) -> str:
    """Opaque key for "this payee, for this elder" (approved list + STOP-flagged registry).

    Salted sha256, first 16 hex chars: the registries can be kept in process memory, shown in
    debug output or compared in tests without ever holding a (masked) account number.
    """
    raw = f"sahay-payee|{elder_id}|{contact_id or ''}|{_normalise_masked(payee_masked)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Input / result
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SafetyInput:
    """Everything the rules look at. Built by the runtime (route or engine gate)."""

    kind: SafetyKind
    #: family contact id, "new" for an unknown number, or None (message checks)
    payee_contact_id: str | None = None
    #: payee_key(elder, contact, masked); used for the approved list and the STOP registry
    payee_key: str | None = None
    amount: int | None = None
    #: ATTACKER-CONTROLLED. repr=False so it never lands in a log line or a traceback.
    message_text: str | None = field(default=None, repr=False)
    usual_max_payment: int = 0
    approval_threshold: int = 0
    #: R7: her completed payments to THIS family contact (count) and the largest of them
    payee_payment_count: int = 0
    payee_max_paid: int = 0
    trusted_payees: frozenset[str] = frozenset()
    approved_payee_keys: frozenset[str] = frozenset()
    stop_flagged_payee_keys: frozenset[str] = frozenset()


@dataclass(frozen=True)
class SafetyResult:
    """Only the decision and rule ids: no text from the message is ever kept."""

    decision: SafetyDecision
    rules_fired: tuple[SafetyRule, ...] = ()
    #: authority | secret | install (strongest first) when a STOP rule fired, else None
    stop_group: str | None = None
    #: True when the stop came from the STOP-flagged payee registry
    flagged_by_registry: bool = False

    @property
    def is_stop(self) -> bool:
        return self.decision == "stop"


def big_amount_limit(usual_max_payment: int, approval_threshold: int) -> int:
    """R2 fires above this: max(3 x her usual max, the family threshold). Amma: max(6000, 5000)."""
    return max(3 * max(usual_max_payment, 0), max(approval_threshold, 0))


# ---------------------------------------------------------------------------
# Text normalisation and phrase matching
# ---------------------------------------------------------------------------


#: Cyrillic / Greek letters that look like Latin ones ("ОТР" in Cyrillic reads as "OTP").
#: Applied after casefold, so only lower-case forms are needed.
_CONFUSABLES = str.maketrans({
    "а": "a", "в": "b", "с": "c", "е": "e", "һ": "h", "і": "i", "ј": "j", "к": "k",
    "м": "m", "н": "h", "о": "o", "р": "p", "ѕ": "s", "т": "t", "у": "y", "х": "x",
    "ԁ": "d", "ԛ": "q", "ԝ": "w",
    "α": "a", "β": "b", "ε": "e", "η": "n", "ι": "i", "κ": "k", "ν": "v", "ο": "o",
    "ρ": "p", "τ": "t", "υ": "u", "χ": "x",
})
#: single Latin letters joined by dots: "c.b.i", "o.t.p." -> "cbi", "otp"
_DOTTED_ACRONYM = re.compile(r"(?<![a-z])(?:[a-z]\.){1,}[a-z](?![a-z])\.?")


def _strip_hidden(text: str) -> str:
    """Drop invisible format characters (zero-width space/joiners, soft hyphen, BOM, direction
    marks: Unicode category Cf). Attacker text can hide them inside "O\u200bTP" to split a
    keyword; the keyword lists never contain them, so removing them on both sides is safe."""
    return "".join(ch for ch in text if unicodedata.category(ch) != "Cf")


def normalise_text(text: str) -> str:
    """NFKC (full-width "ＯＴＰ" -> "OTP") + invisible characters removed + casefold + Latin
    look-alikes mapped + dotted acronyms joined + straight apostrophes + single spaces.
    Pure; used for every match, on the keyword lists and on the message alike."""
    text = _strip_hidden(unicodedata.normalize("NFKC", text))
    text = text.translate(_APOSTROPHES).casefold().translate(_CONFUSABLES)
    text = _DOTTED_ACRONYM.sub(lambda m: m.group(0).replace(".", ""), text)
    return " ".join(text.split())


def tokens(text: str) -> list[str]:
    """Word tokens of already-normalised text ("don't" stays one token; punctuation dropped)."""
    return _TOKEN.findall(text)


def _phrase_pattern(phrase: str, *, plural: bool) -> re.Pattern[str] | None:
    """Regex for a phrase on word boundaries (see module docstring)."""
    norm = normalise_text(phrase)
    if not norm:
        return None
    pieces = [p for p in norm.split(" ") if p]
    escaped = [re.escape(p).replace("'", "'?") for p in pieces]
    body = _SEP.join(escaped)
    if plural and norm[-1].isascii() and norm[-1].isalpha():
        body += "s?"
    lead = f"(?<![{_WORD}])" if _WORD_CHAR.match(norm[0]) else ""
    tail = f"(?![{_WORD}])" if _WORD_CHAR.match(norm[-1]) else ""
    return re.compile(lead + body + tail)


@dataclass(frozen=True)
class PhraseMatcher:
    """Exact boundary patterns (English, Telugu, single romanised words) + fuzzy romanised phrases."""

    patterns: tuple[re.Pattern[str], ...]
    #: multi-word romanised phrases, normalised, as token tuples
    fuzzy: tuple[tuple[str, ...], ...]

    def found(self, norm_text: str, toks: list[str] | None = None) -> bool:
        if any(p.search(norm_text) for p in self.patterns):
            return True
        if self.fuzzy:
            return _fuzzy_found(self.fuzzy, toks if toks is not None else tokens(norm_text))
        return False


def _fuzzy_found(phrases: tuple[tuple[str, ...], ...], toks: list[str]) -> bool:
    """A window of the text's tokens (same length as the phrase, +/- 1) is close enough."""
    for phrase in phrases:
        target = " ".join(phrase)
        for size in {max(1, len(phrase) - 1), len(phrase), len(phrase) + 1}:
            for start in range(0, max(0, len(toks) - size) + 1):
                window = " ".join(toks[start:start + size])
                if window and fuzz.ratio(window, target) >= FUZZY_THRESHOLD:
                    return True
    return False


def _strings(section: Mapping[str, Any], key: str) -> list[str]:
    values = section.get(key) or []
    return [v for v in values if isinstance(v, str) and v.strip()]


def _build_matcher(section: Mapping[str, Any], *, en: str = "en", romanised: str = "romanised",
                   te: str = "te") -> PhraseMatcher:
    patterns: list[re.Pattern[str]] = []
    fuzzy: list[tuple[str, ...]] = []
    for phrase in _strings(section, en):
        if (p := _phrase_pattern(phrase, plural=True)) is not None:
            patterns.append(p)
    for phrase in _strings(section, te):
        if (p := _phrase_pattern(phrase, plural=False)) is not None:
            patterns.append(p)
    for phrase in _strings(section, romanised):
        toks = tuple(tokens(normalise_text(phrase)))
        if len(toks) >= 2:
            fuzzy.append(toks)
        elif (p := _phrase_pattern(phrase, plural=False)) is not None:
            patterns.append(p)
    return PhraseMatcher(tuple(patterns), tuple(fuzzy))


def _token_phrases(section: Mapping[str, Any], *keys: str) -> tuple[tuple[str, ...], ...]:
    """Word lists (verbs, negations, conditionals) as token tuples, longest first."""
    out: set[tuple[str, ...]] = set()
    for key in keys:
        for phrase in _strings(section, key):
            toks = tuple(tokens(normalise_text(phrase)))
            if toks:
                out.add(toks)
                if any("'" in t for t in toks):
                    out.add(tuple(t.replace("'", "") for t in toks))
    return tuple(sorted(out, key=lambda t: (-len(t), t)))


@dataclass(frozen=True)
class CompiledKeywords:
    """safety_keywords.json compiled once (cached by content)."""

    phrase_rules: Mapping[str, PhraseMatcher]
    secret_words: PhraseMatcher
    request_verbs: tuple[tuple[str, ...], ...]
    negations: tuple[tuple[str, ...], ...]
    conditionals: tuple[tuple[str, ...], ...]


@lru_cache(maxsize=8)
def _compile_cached(blob: str) -> CompiledKeywords:
    raw: dict[str, Any] = json.loads(blob)
    phrase_rules = {
        rule: _build_matcher(raw.get(section) or {}) for rule, section in _PHRASE_SECTIONS.items()
    }
    r5 = raw.get(_R5_SECTION) or {}
    return CompiledKeywords(
        phrase_rules=phrase_rules,
        secret_words=_build_matcher(r5),
        request_verbs=_token_phrases(r5, "request_verbs_en", "request_verbs_romanised", "request_verbs_te"),
        negations=_token_phrases(r5, "negations_en", "negations_romanised", "negations_te"),
        conditionals=_token_phrases(r5, "conditionals_en", "conditionals_romanised", "conditionals_te"),
    )


def compile_keywords(keywords: Mapping[str, Any] | CompiledKeywords) -> CompiledKeywords:
    """Compile the keyword lists (cached by their JSON content, so repeated checks are cheap)."""
    if isinstance(keywords, CompiledKeywords):
        return keywords
    blob = json.dumps({k: v for k, v in keywords.items() if not str(k).startswith("_")},
                      sort_keys=True, ensure_ascii=False)
    return _compile_cached(blob)


# ---------------------------------------------------------------------------
# R5: a secret word + a request verb that is not directly negated
# ---------------------------------------------------------------------------


def _occurrences(toks: list[str], phrases: tuple[tuple[str, ...], ...]) -> list[tuple[int, int]]:
    """(start, end_inclusive) token index of every occurrence of every phrase."""
    out: list[tuple[int, int]] = []
    for phrase in phrases:
        n = len(phrase)
        for i in range(len(toks) - n + 1):
            if tuple(toks[i:i + n]) == phrase:
                out.append((i, i + n - 1))
    return out


def _verb_is_negated(verb_start: int, negations: list[tuple[int, int]],
                     conditionals: list[tuple[int, int]]) -> bool:
    """Directly negated = a negation ending within NEGATION_WINDOW tokens before the verb, with
    no conditional ending within CONDITIONAL_WINDOW tokens before that negation.

    "Never share this code" -> negated. "If you do not share the OTP ..." -> the "if" cancels
    the negation (it is a threat, not advice), so the verb counts as a request.
    """
    for n_start, n_end in negations:
        if not (verb_start - NEGATION_WINDOW <= n_end <= verb_start - 1):
            continue
        conditioned = any(n_start - CONDITIONAL_WINDOW <= c_end <= n_start - 1 for _, c_end in conditionals)
        if not conditioned:
            return True
    return False


def _r5_fires(norm: str, toks: list[str], kw: CompiledKeywords) -> bool:
    if not kw.secret_words.found(norm, toks):
        return False
    verbs = _occurrences(toks, kw.request_verbs)
    if not verbs:
        return False
    negations = _occurrences(toks, kw.negations)
    conditionals = _occurrences(toks, kw.conditionals)
    return any(not _verb_is_negated(start, negations, conditionals) for start, _ in verbs)


def message_rules(message_text: str | None, keywords: Mapping[str, Any] | CompiledKeywords) -> tuple[SafetyRule, ...]:
    """Which of R3-R6 the text triggers (in rule order). Never returns or keeps any of the text."""
    if not message_text or not message_text.strip():
        return ()
    kw = compile_keywords(keywords)
    norm = normalise_text(message_text)
    toks = tokens(norm)
    fired: list[SafetyRule] = []
    if kw.phrase_rules["R3"].found(norm, toks):
        fired.append("R3")
    if kw.phrase_rules["R4"].found(norm, toks):
        fired.append("R4")
    if _r5_fires(norm, toks, kw):
        fired.append("R5")
    if kw.phrase_rules["R6"].found(norm, toks):
        fired.append("R6")
    return tuple(fired)


# ---------------------------------------------------------------------------
# Decision
# ---------------------------------------------------------------------------


def unusual_for_person(contact_id: str | None, amount: int | None, payment_count: int, max_paid: int) -> bool:
    """R7: far above what she usually sends this family contact (pure; see module docstring)."""
    if not contact_id or contact_id == "new" or amount is None:
        return False
    if payment_count < PERSON_MIN_PAYMENTS or max_paid <= 0:
        return False
    return amount > PERSON_FACTOR * max_paid and amount > PERSON_FLOOR


def _payee_trusted(inp: SafetyInput) -> bool:
    if inp.payee_contact_id and inp.payee_contact_id != "new" and inp.payee_contact_id in inp.trusted_payees:
        return True
    return inp.payee_key is not None and inp.payee_key in inp.approved_payee_keys


def evaluate(inp: SafetyInput, keywords: Mapping[str, Any] | CompiledKeywords) -> SafetyResult:
    """Run R1-R6 and decide. Pure and deterministic: same input, same answer."""
    fired: set[str] = set(message_rules(inp.message_text, keywords))

    untrusted_without_amount = False
    if inp.kind == "payment":
        if not _payee_trusted(inp):
            fired.add("R1")
            if inp.amount is None:
                untrusted_without_amount = True
        if inp.amount is not None and inp.amount > big_amount_limit(inp.usual_max_payment, inp.approval_threshold):
            fired.add("R2")
        if unusual_for_person(inp.payee_contact_id, inp.amount, inp.payee_payment_count, inp.payee_max_paid):
            fired.add("R7")

    rules = tuple(r for r in RULE_IDS if r in fired)
    group = _stop_group(rules)
    flagged = inp.payee_key is not None and inp.payee_key in inp.stop_flagged_payee_keys

    # Invariant 8: STOP is checked before anything that could ask the family to approve.
    if flagged:
        return SafetyResult("stop", rules, group, flagged_by_registry=True)
    if fired & STOP_RULES:
        return SafetyResult("stop", rules, group)
    if "R1" in fired and ("R2" in fired or untrusted_without_amount):
        return SafetyResult("needs_approval", rules, None)
    if "R7" in fired:
        return SafetyResult("needs_approval", rules, None)
    return SafetyResult("allow", rules, None)


def check(
    *,
    kind: SafetyKind,
    keywords: Mapping[str, Any] | CompiledKeywords,
    payee_contact_id: str | None = None,
    payee_key: str | None = None,
    amount: int | None = None,
    message_text: str | None = None,
    usual_max_payment: int = 0,
    approval_threshold: int = 0,
    payee_payment_count: int = 0,
    payee_max_paid: int = 0,
    trusted_payees: Collection[str] = (),
    approved_payee_keys: Collection[str] = (),
    stop_flagged_payee_keys: Collection[str] = (),
) -> SafetyResult:
    """Keyword-argument convenience wrapper around ``evaluate`` (accepts any collections)."""
    return evaluate(
        SafetyInput(
            kind=kind,
            payee_contact_id=payee_contact_id,
            payee_key=payee_key,
            amount=amount,
            message_text=message_text,
            usual_max_payment=usual_max_payment,
            approval_threshold=approval_threshold,
            payee_payment_count=payee_payment_count,
            payee_max_paid=payee_max_paid,
            trusted_payees=frozenset(trusted_payees),
            approved_payee_keys=frozenset(approved_payee_keys),
            stop_flagged_payee_keys=frozenset(stop_flagged_payee_keys),
        ),
        keywords,
    )
