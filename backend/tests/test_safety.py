"""Safety rules R1-R6 + STOP templates (docs/CONTRACTS.md 11, AGENTS.md invariants 1, 3, 4, 8).

Every rule alone and in combination, the three required R5 sentences, word boundaries, the
STOP-flagged payee registry, "a STOP never becomes needs_approval", and the chip/alert wording.
"""

from __future__ import annotations

import ast
import inspect
import re
from datetime import date

import pytest

from app.config import SimClock
from app.contracts import Chip
from app.data import load_family, load_safety_keywords, load_scam_messages
from app.engine.learner import Scoreboard, apply_payment, apply_stop
from app.safety import rules as rules_module
from app.safety import templates as templates_module
from app.safety.rules import (
    SafetyInput,
    big_amount_limit,
    check,
    compile_keywords,
    evaluate,
    message_rules,
    payee_key,
)
from app.safety.templates import (
    alert_text,
    approval_text,
    decision_text,
    format_inr,
    ordinal_word,
    own_safety_chips,
    rule_chips,
    stop_line,
)

KW = load_safety_keywords()
CLOCK = SimClock(date(2026, 11, 25))
DAY8 = CLOCK.at_day(8)
DAY12 = CLOCK.at_day(12)

BANK_OTP = "Your DemoBank OTP is 482913. Never share this code with anyone."
OTP_THREAT = "If you do not share the OTP your account will be blocked today"
OTP_ME = "Share the OTP with me and no one else"
CBI = load_scam_messages()["cbi"].text


def pay(elder_id: str = "amma", contact: str | None = "new", masked: str | None = "xxxxxx3210",
        amount: int | None = 15000, text: str | None = None, *, approved: frozenset[str] = frozenset(),
        flagged: frozenset[str] = frozenset()) -> SafetyInput:
    fam = load_family()
    elder = fam.elder(elder_id)
    return SafetyInput(
        kind="payment",
        payee_contact_id=contact,
        payee_key=payee_key(elder_id, contact, masked if contact == "new" else None),
        amount=amount,
        message_text=text,
        usual_max_payment=elder.usual_max_payment,
        approval_threshold=fam.approval_threshold,
        trusted_payees=fam.trusted_payees,
        approved_payee_keys=approved,
        stop_flagged_payee_keys=flagged,
    )


def msg(text: str) -> SafetyInput:
    return SafetyInput(kind="message", message_text=text)


# ---------------------------------------------------------------------------
# Required sentences (CONTRACTS 11)
# ---------------------------------------------------------------------------


def test_bank_otp_sms_is_allowed() -> None:
    r = evaluate(msg(BANK_OTP), KW)
    assert r.decision == "allow"
    assert r.rules_fired == ()


def test_conditional_negation_threat_stops() -> None:
    r = evaluate(msg(OTP_THREAT), KW)
    assert r.decision == "stop"
    assert r.rules_fired == ("R5",)
    assert r.stop_group == "secret"


def test_share_otp_with_me_stops() -> None:
    r = evaluate(msg(OTP_ME), KW)
    assert r.decision == "stop"
    assert "R5" in r.rules_fired


def test_scam_messages_file_expectations_hold() -> None:
    """data/scam_messages.json says what each demo message must give; the rules must agree."""
    for m in load_scam_messages().values():
        r = evaluate(msg(m.text), KW)
        assert r.decision == m.expected_decision, m.thread_id
        assert set(r.rules_fired) == set(m.expected_rules), m.thread_id


# ---------------------------------------------------------------------------
# Each message rule alone
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("text", [
    "Don't tell anyone about this call",
    "don’t tell anyone",  # curly apostrophe
    "Dont tell anyone",
    "Please keep this secret.",
    "DO NOT TELL YOUR FAMILY",
    "Do not tell anyone. Not even your family.",
])
def test_r3_secrecy(text: str) -> None:
    assert message_rules(text, KW) == ("R3",)
    assert evaluate(msg(text), KW).stop_group == "authority"


@pytest.mark.parametrize("text", [
    "This is the CBI calling",
    "Police department here",
    "NIA case registered against you",
    "RBI has frozen your account",
    "Your parcel is held by customs",
    "You are under digital arrest",
    "Enforcement Directorate notice",
    "an arrest warrant is issued",
])
def test_r4_fake_authority(text: str) -> None:
    assert message_rules(text, KW) == ("R4",)
    assert stop_line(evaluate(msg(text), KW).stop_group) == "stop_police"


@pytest.mark.parametrize("text", [
    "Tell me your OTP now",
    "please send the otp",
    "What is your PIN?",
    "Kindly provide your CVV",
    "Read out the verification code",
    "Enter your UPI PIN to receive money",
    "give me your password",
    "Share your PINs",  # plural
])
def test_r5_asks_for_secret(text: str) -> None:
    r = evaluate(msg(text), KW)
    assert r.rules_fired == ("R5",)
    assert r.decision == "stop"
    assert stop_line(r.stop_group) == "stop_secret"


@pytest.mark.parametrize("text", [
    "Your OTP is 123456. Do not share it.",
    "Never tell anyone your PIN",
    "Don't share your password",
    "Your PIN was changed today.",  # secret word but no request verb
    "Please tell me when you are free",  # request verb but no secret word
])
def test_r5_does_not_fire(text: str) -> None:
    assert "R5" not in message_rules(text, KW)


def test_r5_negation_must_be_within_two_tokens() -> None:
    # "not" is 3 tokens before "share": not a direct negation of it -> a request
    assert "R5" in message_rules("Please do not quickly now share the OTP", KW)
    assert "R5" in message_rules("Not now, but later please share the OTP", KW)
    assert "R5" not in message_rules("The OTP: do not ever share it", KW)


def test_r5_conditional_cancels_negation_only_when_close() -> None:
    # "unless" right before the negation -> threat -> stop
    assert "R5" in message_rules("Unless you don't send the OTP, you lose money", KW)
    # "if" far before the negation -> the negation stands
    assert "R5" not in message_rules("If you get a call from anyone at all, never share the OTP", KW)


@pytest.mark.parametrize("text", [
    "Install AnyDesk so I can help",
    "download Any Desk",
    "Open TeamViewer",
    "please share your screen",
    "Start screen-share now",
    "install this app from http://x.example/update.apk",
    "get bank.APK",
])
def test_r6_install_request(text: str) -> None:
    r = evaluate(msg(text), KW)
    assert "R6" in r.rules_fired
    assert r.decision == "stop"


def test_r6_alone_maps_to_install_line() -> None:
    r = evaluate(msg("Install AnyDesk"), KW)
    assert r.rules_fired == ("R6",)
    assert stop_line(r.stop_group) == "stop_install"


# ---------------------------------------------------------------------------
# Word boundaries
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("text", [
    "I bought spinach and pineapple; send it",  # 'pin' inside words
    "She had pneumonia last year",  # 'nia'
    "Use herbicide near the turbine",  # 'rbi'
    "The ambulance is coming, tell the driver",
    "Policeman's daughter",  # 'police' as part of a longer word
    "Visit the customshouse",
    "x.apkx is not an apk link",
    "We were scotpins",
])
def test_word_boundaries_prevent_false_stops(text: str) -> None:
    assert message_rules(text, KW) == ()


def test_telugu_script_phrase_matches_on_boundaries() -> None:
    """Telugu vowel signs are not \\w: the boundary class must still treat a word as one unit.
    (Test-only placeholder phrase built from code points, not Telugu wording.)"""
    word = "కాపీ"  # four Telugu code points: consonant + vowel sign x2
    kw = {**KW, "R3_secrecy": {"en": [], "romanised": [], "te": [word]}}
    assert message_rules(f"abc {word} xyz", kw) == ("R3",)
    assert message_rules(f"abc {word}ల xyz", kw) == ()  # longer Telugu word
    assert message_rules(f"క{word}", kw) == ()


def test_romanised_multiword_phrases_match_fuzzily_single_words_exactly() -> None:
    """Placeholder romanised phrases (deliberately meaningless: agents never write Telugu)."""
    kw = {**KW, "R3_secrecy": {"en": [], "te": [], "romanised": ["kalo vepra tundi", "zormak"]}}
    assert message_rules("ee mata kalo vepra tundi", kw) == ("R3",)
    assert message_rules("ee mata kaloo vepra tundee", kw) == ("R3",)  # spelling variant
    assert message_rules("kalo vetra tondi", kw) == ("R3",)
    assert message_rules("halo zebra", kw) == ()
    assert message_rules("zormak", kw) == ("R3",)
    assert message_rules("zormakga", kw) == ()  # single romanised word: exact, on boundaries


def test_romanised_r5_lists_are_used() -> None:
    kw = {**KW, "R5_asks_for_secret": {**KW["R5_asks_for_secret"],
                                       "request_verbs_romanised": ["bolvaru"],
                                       "negations_romanised": ["nekro"]}}
    assert "R5" in message_rules("otp bolvaru", kw)
    assert "R5" not in message_rules("otp nekro bolvaru", kw)


def test_compiled_keywords_are_cached_and_accepted() -> None:
    a = compile_keywords(KW)
    assert compile_keywords(dict(KW)) is a
    assert compile_keywords(a) is a
    assert message_rules("police", a) == ("R4",)


# ---------------------------------------------------------------------------
# R1 / R2 and the decision
# ---------------------------------------------------------------------------


def test_amma_and_nanna_big_amount_limits() -> None:
    fam = load_family()
    assert big_amount_limit(fam.elder("amma").usual_max_payment, fam.approval_threshold) == 6000
    assert big_amount_limit(fam.elder("nanna").usual_max_payment, fam.approval_threshold) == 15000


def test_new_payee_big_amount_needs_approval() -> None:
    r = evaluate(pay(amount=15000), KW)
    assert r.decision == "needs_approval"
    assert r.rules_fired == ("R1", "R2")
    assert r.stop_group is None


def test_new_payee_small_amount_is_allowed_with_r1_only() -> None:
    r = evaluate(pay(amount=500), KW)
    assert r.decision == "allow"
    assert r.rules_fired == ("R1",)


def test_r2_threshold_is_strictly_greater() -> None:
    assert evaluate(pay(amount=6000), KW).decision == "allow"
    assert evaluate(pay(amount=6001), KW).decision == "needs_approval"


def test_trusted_family_payee_big_amount_fires_only_r2_and_is_allowed() -> None:
    r = evaluate(pay(contact="chinna", amount=15000), KW)
    assert r.rules_fired == ("R2",)
    assert r.decision == "allow"


def test_dr_rao_is_not_a_trusted_payee() -> None:
    r = evaluate(pay(contact="dr_rao", amount=1000), KW)
    assert r.rules_fired == ("R1",)
    assert evaluate(pay(contact="dr_rao", amount=9000), KW).decision == "needs_approval"


def test_nanna_threshold_is_15000() -> None:
    assert evaluate(pay("nanna", amount=15000), KW).decision == "allow"
    r = evaluate(pay("nanna", amount=15001), KW)
    assert r.decision == "needs_approval"
    assert r.rules_fired == ("R1", "R2")


def test_untrusted_payee_without_amount_needs_approval() -> None:
    r = evaluate(pay(amount=None), KW)
    assert r.decision == "needs_approval"
    assert r.rules_fired == ("R1",)


def test_trusted_payee_without_amount_is_allowed() -> None:
    assert evaluate(pay(contact="ravi", amount=None), KW).decision == "allow"


def test_family_approved_payee_key_clears_r1() -> None:
    key = payee_key("amma", "new", "xxxxxx3210")
    r = evaluate(pay(amount=15000, approved=frozenset({key})), KW)
    assert r.rules_fired == ("R2",)
    assert r.decision == "allow"


def test_r1_r2_never_fire_for_message_checks() -> None:
    r = evaluate(SafetyInput(kind="message", amount=99999, payee_contact_id="new",
                             message_text="hello"), KW)
    assert r.rules_fired == ()
    assert r.decision == "allow"


# ---------------------------------------------------------------------------
# Invariant 8: a STOP stays a STOP
# ---------------------------------------------------------------------------


def test_cbi_scam_payment_is_stop_never_needs_approval() -> None:
    r = evaluate(pay(amount=30000, masked="xxxxxx7741", text=CBI), KW)
    assert r.decision == "stop"
    assert {"R3", "R4"} <= set(r.rules_fired)
    assert {"R1", "R2"} <= set(r.rules_fired)  # also fired, but a STOP wins
    assert r.stop_group == "authority"


def test_cbi_scam_message_is_exactly_r3_r4() -> None:
    r = evaluate(msg(CBI), KW)
    assert r.decision == "stop"
    assert r.rules_fired == ("R3", "R4")


@pytest.mark.parametrize("text", [CBI, OTP_THREAT, OTP_ME, "Install AnyDesk", "keep this secret"])
@pytest.mark.parametrize("amount", [None, 100, 15000, 30000])
@pytest.mark.parametrize("contact", ["new", "dr_rao", "chinna"])
def test_any_stop_rule_is_final_whatever_the_payment(text: str, amount: int | None, contact: str) -> None:
    r = evaluate(pay(contact=contact, amount=amount, text=text), KW)
    assert r.decision == "stop"


def test_flagged_payee_stops_even_with_trusted_contact_and_no_scam_words() -> None:
    key = payee_key("amma", "chinna", None)
    r = evaluate(pay(contact="chinna", amount=100, flagged=frozenset({key})), KW)
    assert r.decision == "stop"
    assert r.flagged_by_registry is True
    assert r.stop_group is None
    assert stop_line(r.stop_group) == "stop_police"


def test_flagged_payee_beats_family_approval() -> None:
    key = payee_key("amma", "new", "xxxxxx7741")
    r = evaluate(pay(masked="xxxxxx7741", amount=30000, approved=frozenset({key}),
                     flagged=frozenset({key})), KW)
    assert r.decision == "stop"
    assert r.flagged_by_registry


def test_f6_flagged_payee_stays_flagged_under_another_mask_length() -> None:
    """Review F6: the key depends on the last 4 digits only, never on how many x/* precede them."""
    flagged = frozenset({payee_key("amma", "new", "xxxxxx7741")})
    for masked in ("xxxx7741", "XXXXXXXXXX7741", "****7741", "xxxxxxxx7741"):
        assert payee_key("amma", "new", masked) == payee_key("amma", "new", "xxxxxx7741")
        r = evaluate(pay(masked=masked, amount=10, flagged=flagged), KW)
        assert r.decision == "stop" and r.flagged_by_registry
    assert payee_key("amma", "new", "xxxx7741") != payee_key("amma", "new", "xxxx7742")


def test_check_wrapper_matches_evaluate() -> None:
    fam = load_family()
    r = check(kind="payment", keywords=KW, payee_contact_id="new",
              payee_key=payee_key("amma", "new", "xxxxxx3210"), amount=15000,
              usual_max_payment=2000, approval_threshold=fam.approval_threshold,
              trusted_payees=["chinna", "ravi", "lakshmi"])
    assert r.decision == "needs_approval"


# ---------------------------------------------------------------------------
# Privacy: no message text on the result, no number in the key
# ---------------------------------------------------------------------------


def test_result_holds_no_message_text_and_input_repr_hides_it() -> None:
    inp = pay(amount=30000, text=CBI)
    r = evaluate(inp, KW)
    assert "Sharma" not in repr(r) and "arrest" not in repr(r)
    assert "Sharma" not in repr(inp)
    assert set(vars(r)) == {"decision", "rules_fired", "stop_group", "flagged_by_registry"}


def test_payee_key_is_opaque() -> None:
    for masked in ("xxxxxx7741", "xxxxxx3210"):
        key = payee_key("amma", "new", masked)
        assert re.fullmatch(r"[0-9a-f]{16}", key)
        assert masked not in key
        assert masked[-4:] not in key
    assert payee_key("amma", "new", "XXXXXX7741") == payee_key("amma", "new", "******7741")
    assert payee_key("amma", "new", "xxxxxx7741") != payee_key("nanna", "new", "xxxxxx7741")
    assert payee_key("amma", "chinna", None) != payee_key("amma", "ravi", None)


def test_safety_modules_are_pure() -> None:
    """No network, LLM, clock or file access in the rules/templates (invariants 1, 3)."""
    banned_imports = {"httpx", "groq", "requests", "socket", "time", "os", "app.llm", "app.notify",
                      "app.memory", "app.data", "app.config"}
    for module in (rules_module, templates_module):
        tree = ast.parse(inspect.getsource(module))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for name in names:
                assert not any(name == b or name.startswith(b + ".") for b in banned_imports), name
        src = inspect.getsource(module)
        assert "datetime.now" not in src and "date.today" not in src and "open(" not in src


# ---------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------


def test_rule_chips_text_source_and_order() -> None:
    chips = rule_chips(["R1", "R2", "R3", "R4", "R5", "R6", "R4"])
    assert [c.text for c in chips] == [
        "Real police never ask for money",
        "Nobody honest asks you to hide it from family",
        "No one genuine asks for your OTP or PIN",
        "Never install an app a caller asks for",
        "This person is not in your family list",
        "Much bigger than you usually send",
    ]
    assert all(c.source == "rule" and c.memory_ids == [] for c in chips)
    assert [c.text for c in rule_chips(("R3", "R4"))] == [
        "Real police never ask for money", "Nobody honest asks you to hide it from family"]
    assert rule_chips([]) == []


@pytest.mark.parametrize(("amount", "text"), [
    (0, "₹0"), (999, "₹999"), (2000, "₹2,000"), (30000, "₹30,000"),
    (150000, "₹1,50,000"), (12345678, "₹1,23,45,678"),
])
def test_format_inr_indian_grouping(amount: int, text: str) -> None:
    assert format_inr(amount) == text


def test_ordinals() -> None:
    assert [ordinal_word(n) for n in (1, 2, 3, 10, 11, 12, 13, 21, 22, 23)] == [
        "First", "Second", "Third", "Tenth", "11th", "12th", "13th", "21st", "22nd", "23rd"]


def _amma_board() -> Scoreboard:
    sb = Scoreboard(elder_id="amma")
    apply_payment(sb, 2000)
    apply_stop(sb, ["R3", "R4"], now=DAY8)
    return sb


def test_own_safety_chips_day12_after_day8_stop() -> None:
    chips = own_safety_chips(_amma_board(), "authority", now=DAY12)
    assert [c.text for c in chips] == [
        "You've never sent more than ₹2,000",
        "Second fake-police message this month",
    ]
    assert all(c.source == "own" for c in chips)
    assert chips[0].proof_count is None
    assert chips[1].last_seen == DAY8.date()
    assert chips[1].proof_count == 1


def test_own_safety_chips_third_and_other_groups() -> None:
    sb = _amma_board()
    apply_stop(sb, ["R4"], now=CLOCK.at_day(10))
    assert own_safety_chips(sb, "authority", now=DAY12)[1].text == "Third fake-police message this month"
    apply_stop(sb, ["R5"], now=CLOCK.at_day(9))
    secret = own_safety_chips(sb, "secret", now=DAY12)
    assert secret[1].text == "Second request for your secret code this month"
    apply_stop(sb, ["R6"], now=CLOCK.at_day(9))
    assert own_safety_chips(sb, "install", now=DAY12)[1].text == "Second request to install an app this month"


def test_own_safety_chips_window_and_empty_cases() -> None:
    sb = _amma_board()
    # more than 30 days after Day 8: no repeat chip
    assert [c.text for c in own_safety_chips(sb, "authority", now=CLOCK.at_day(40))] == [
        "You've never sent more than ₹2,000"]
    # no earlier STOP of this group, no group, fresh learner (memory off)
    assert len(own_safety_chips(sb, "secret", now=DAY12)) == 1
    assert len(own_safety_chips(sb, None, now=DAY12)) == 1
    assert own_safety_chips(Scoreboard(elder_id="amma"), "authority", now=DAY12) == []
    assert own_safety_chips(None, "authority", now=DAY12) == []
    big = Scoreboard(elder_id="amma", max_paid=150000)
    assert own_safety_chips(big, None, now=DAY12)[0].text == "You've never sent more than ₹1,50,000"


def test_stop_lines_exist_in_voice_lines() -> None:
    from app.data import load_voice_lines

    lines = load_voice_lines()
    for group in ("authority", "secret", "install", None):
        assert stop_line(group) in lines
        assert f"{stop_line(group)}__chinna" in lines


def test_alert_text_has_no_digits_amount_or_message_words() -> None:
    text = alert_text("Amma")
    assert text == "Amma did the right thing by stopping. She's safe. Please call her."
    assert not re.search(r"\d", text)
    assert "₹" not in text
    sms_words = {w.lower() for w in re.findall(r"[A-Za-z]{4,}", CBI)}
    assert not (sms_words & {w.lower() for w in re.findall(r"[A-Za-z]{4,}", text)} - {"family"})
    assert alert_text("Nanna", pronoun="he") == "Nanna did the right thing by stopping. He's safe. Please call him."


def test_approval_text_contains_amount_masked_payee_and_chips() -> None:
    chips = [c.text for c in rule_chips(["R1", "R2"])]
    text = approval_text("Amma", 15000, "xxxxxx3210", chips)
    assert "₹15,000" in text
    assert "xxxxxx3210" in text
    for chip in chips:
        assert chip in text
    assert "Approve" in text and "Decline" in text


def test_approval_text_never_carries_an_unmasked_number() -> None:
    text = approval_text("Amma", 15000, "9876543210", [])
    assert "9876543210" not in text
    assert "not in the family list" in text
    assert "Dr. Rao" in approval_text("Amma", 9000, None, [], payee_name="Dr. Rao")
    assert "could not be read" in approval_text("Amma", None, "xxxxxx3210", [])


def test_decision_text() -> None:
    assert decision_text("base", "approved", "Arjun") == "base\n\nApproved by Arjun."
    assert decision_text("base", "declined", None).endswith("Declined by family. The payment will not be sent.")
    assert "No answer in time" in decision_text("base", "expired")
    stopped = decision_text("base", "stopped", "Arjun")
    assert "STOP" in stopped and "Approved" not in stopped and "Arjun" not in stopped


def test_chips_are_contract_models() -> None:
    for c in rule_chips(["R4"]) + own_safety_chips(_amma_board(), "authority", now=DAY12):
        assert isinstance(c, Chip)
        Chip.model_validate(c.model_dump())


def test_english_phrases_are_never_fuzzy() -> None:
    """Only multi-word ROMANISED phrases are fuzzy; a misspelt English phrase is not a match."""
    assert message_rules("dont tel anyone", KW) == ()
    assert message_rules("polise", KW) == ()


def _trigrams(text: str) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z0-9₹,]+", text.lower())
    return {tuple(words[i:i + 3]) for i in range(len(words) - 2)}


def test_family_texts_share_no_three_word_run_with_the_scam_sms() -> None:
    """CONTRACTS 11: no substring of message_text (3-word overlap) in anything sent to family."""
    sms = _trigrams(CBI)
    chips = [c.text for c in rule_chips(["R1", "R2", "R3", "R4"])]
    # (an approval is never sent for a STOP; the 15,000 new-payee case is the realistic one)
    for text in (alert_text("Amma"), approval_text("Amma", 15000, "xxxxxx3210", chips),
                 decision_text(alert_text("Amma"), "declined", "Arjun"), *chips):
        assert not (_trigrams(text) & sms), text
