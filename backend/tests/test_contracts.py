"""Data integrity: task maps, voice lines and personas agree with app.contracts.

These files are edited by humans (native speakers, family persona, task-map walkthroughs),
so this test is the safety net that catches a typo before it reaches the demo.
"""

from __future__ import annotations

import csv
import json
import re
from fnmatch import fnmatchcase
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import DATA_DIR, REPO_ROOT
from app.contracts import (
    ELEMENT_ID_PATTERN,
    PAYEE_MASKED_PATTERN,
    LINE_ID_PATTERN,
    SCREEN_ID_PATTERN,
    SLUG_PATTERN,
    Consent,
    Guidance,
    GuidanceResponse,
    MemoryTrace,
    NotebookModel,
    SafetyCheckRequest,
    SessionStartRequest,
    ScreenElement,
    ScreenSnapshot,
    SessionEvent,
    TaskMap,
)

TASK_FILES = sorted((DATA_DIR / "tasks").glob("*.json"))
VOICE_CSV = DATA_DIR / "voice_lines.csv"
FAMILY_JSON = DATA_DIR / "personas" / "family.json"
KEYWORDS_JSON = DATA_DIR / "safety_keywords.json"
#: Telugu Unicode block (U+0C00-U+0C7F)
TELUGU_CHAR = re.compile(r"[\u0C00-\u0C7F]")

CSV_HEADER = ["line_id", "situation", "te_text", "en_subtitle", "status", "audio_file", "clip_file"]
STATUSES = {"NEEDS_NATIVE_CHECK", "APPROVED"}
GENERIC_LINES = {
    "generic_correct",
    "generic_offer_help",
    "rescue_calm",
    "celebrate_alone",
    "celebrate_with_help",
    "blind_pin",
    "stop_police",
    "stop_secret",
    "stop_install",
    "generic_wrong_person",
    "generic_you_know_this",
    "rescue_take_me_back",
    "sm_amount_mismatch",
    "approval_ask_family",
    "approval_approved",
    "approval_declined",
    "confirm_not_understood",
    "rescue_go_back",
    "rescue_end_call",
    "stop_switch_offer",
    "stop_call_1930",
}
SLOT = "{contact}"


def _load_task(path: Path) -> TaskMap:
    return TaskMap.model_validate_json(path.read_text(encoding="utf-8"))


def _voice_rows() -> tuple[list[str], list[dict[str, str]]]:
    # utf-8-sig: tolerate the BOM Excel adds when a human saves the sheet on Windows
    with VOICE_CSV.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
        return list(reader.fieldnames or []), rows


def _family() -> dict:
    return json.loads(FAMILY_JSON.read_text(encoding="utf-8"))


def _task_line_ids(task: TaskMap) -> set[str]:
    ids: set[str] = {task.rescue_line}
    for step in task.steps:
        lines = step.lines
        ids.update({lines.L0, lines.L1, lines.L2})
        ids.update(x for x in (lines.praise, lines.correct) if x)
        for slip in step.known_slips:
            ids.update({slip.warn_line, slip.fix_line})
            if slip.correct_line:
                ids.add(slip.correct_line)
    return ids


def _sample_valid_element(**overrides) -> dict:
    element = {
        "id": "phone.tab.favourites",
        "role": "tab",
        "label": "star",
        "icon": "star",
        "colour": "grey",
        "bbox": [24, 780, 96, 830],
        "tappable": True,
    }
    element.update(overrides)
    return element


# ---------------------------------------------------------------------------
# task maps
# ---------------------------------------------------------------------------


def test_there_are_task_maps() -> None:
    names = {p.stem for p in TASK_FILES}
    assert {"video_call", "send_money"} <= names, names


@pytest.mark.parametrize("path", TASK_FILES, ids=lambda p: p.stem)
def test_task_map_parses(path: Path) -> None:
    task = _load_task(path)
    assert task.task_id == path.stem, f"{path.name}: task_id must equal the file name"


@pytest.mark.parametrize("path", TASK_FILES, ids=lambda p: p.stem)
def test_task_map_structure(path: Path) -> None:
    task = _load_task(path)
    steps = task.steps
    name = path.name

    assert steps[0].screen == "home.main", f"{name}: the first step must start on home.main"
    assert steps[-1].expect_screen == task.goal_screen, (
        f"{name}: last step expect_screen {steps[-1].expect_screen!r} != goal_screen "
        f"{task.goal_screen!r}"
    )
    step_ids = [s.step_id for s in steps]
    assert len(step_ids) == len(set(step_ids)), f"{name}: duplicate step_id in {step_ids}"

    for i, step in enumerate(steps):
        where = f"{name} step {step.step_id}"
        assert re.fullmatch(SCREEN_ID_PATTERN, step.expect_screen), (
            f"{where}: expect_screen {step.expect_screen!r} is not a valid ScreenId"
        )
        refs = [step.target or "", *step.allowed, *(s.element for s in step.known_slips)]
        if any(SLOT in ref for ref in refs):
            assert "contact" in task.params, f"{where}: uses {SLOT} but 'contact' not in params"
        if step.risky:
            assert step.lines.L2 == step.lines.L1, (
                f"{where}: risky steps are capped at L1, so lines.L2 must equal lines.L1"
            )
        if step.kind == "secure":
            assert step.target is None, f"{where}: a secure step has no target"
        if i > 0:
            previous = steps[i - 1].expect_screen
            assert fnmatchcase(previous, step.screen), (
                f"{where}: screen pattern {step.screen!r} does not match the previous step's "
                f"expect_screen {previous!r}"
            )


def test_find_star_starts_on_the_keypad() -> None:
    """The Phone app opens on the Keypad tab (DECISIONS); find_star starts exactly there, so
    landing on phone.recents is a slip/lost case, never "already on this step"."""
    task = _load_task(DATA_DIR / "tasks" / "video_call.json")
    by_id = {s.step_id: s for s in task.steps}
    assert by_id["open_phone"].expect_screen == "phone.keypad"
    assert by_id["find_star"].screen == "phone.keypad"


def test_voice_slip_recovers_via_end_call() -> None:
    task = _load_task(DATA_DIR / "tasks" / "video_call.json")
    slips = {s.element: s for step in task.steps for s in step.known_slips}
    assert slips["phone.contact.btn.voice"].recover_via == "call.btn.end"


def test_pay_step_never_targets_without_a_safety_check() -> None:
    """Invariant 5 + 8: the Pay step is risky, safety-checked, and Cancel is a neutral tap."""
    task = _load_task(DATA_DIR / "tasks" / "send_money.json")
    pay = [s for s in task.steps if s.target == "bank.review.pay"]
    assert len(pay) == 1
    assert pay[0].risky and pay[0].safety_check
    assert "bank.review.cancel" in pay[0].allowed
    secure = [s for s in task.steps if s.kind == "secure"]
    assert [s.screen for s in secure] == ["bank.pin"]


# ---------------------------------------------------------------------------
# voice lines
# ---------------------------------------------------------------------------


def test_voice_lines_csv() -> None:
    header, rows = _voice_rows()
    assert header == CSV_HEADER, f"voice_lines.csv header is {header}, expected {CSV_HEADER}"
    assert rows, "voice_lines.csv has no rows"

    seen: set[str] = set()
    for n, row in enumerate(rows, start=2):  # line 1 is the header
        line_id = row["line_id"]
        where = f"voice_lines.csv line {n} ({line_id!r})"
        assert re.fullmatch(LINE_ID_PATTERN, line_id), f"{where}: bad line_id"
        assert line_id not in seen, f"{where}: duplicate line_id"
        seen.add(line_id)
        assert row["status"] in STATUSES, f"{where}: status {row['status']!r} not in {STATUSES}"
        assert row["audio_file"] == f"voice/{line_id}.mp3", f"{where}: audio_file"
        assert row["clip_file"] in ("", f"clip_{line_id}.m4a"), f"{where}: clip_file"
        if not row["te_text"].strip():
            assert row["status"] != "APPROVED", f"{where}: APPROVED but te_text is empty"


def test_te_text_is_real_telugu() -> None:
    """Catches a broken save (Excel turning Telugu into '?') and English pasted into te_text."""
    _, rows = _voice_rows()
    for row in rows:
        te = row["te_text"].strip()
        if not te:
            continue
        where = f"voice_lines.csv {row['line_id']!r}"
        assert TELUGU_CHAR.search(te), f"{where}: te_text has no Telugu script"
        # A real question mark ends a sentence; Excel's damage is '?' inside or between words ("??").
        assert not re.search(r"\?(?=\S)", te) and "\ufffd" not in te, f"{where}: te_text looks mis-encoded"


def test_line_variants_name_a_contact_and_have_a_base_row() -> None:
    _, rows = _voice_rows()
    known = {row["line_id"] for row in rows}
    contact_ids = {c["contact_id"] for c in _family()["contacts"]}
    for line_id in known:
        if "__" not in line_id:
            continue
        base, _, contact_id = line_id.partition("__")
        assert contact_id in contact_ids, f"{line_id}: variant suffix is not a family contact_id"
        assert base in known, f"{line_id}: no generic base row {base!r}"


def test_generic_lines_never_name_a_contact() -> None:
    """Base rows must be contact-neutral; a contact's name belongs in a __<contact_id> variant."""
    _, rows = _voice_rows()
    family = _family()
    names = {c["contact_id"] for c in family["contacts"]}
    names |= {c["name_en"].lower() for c in family["contacts"]}
    for row in rows:
        if "__" in row["line_id"]:
            continue
        words = set(re.findall(r"[a-z]+", row["en_subtitle"].lower()))
        assert not (words & names), f"{row['line_id']}: generic line names {words & names}"


def test_every_line_used_exists() -> None:
    _, rows = _voice_rows()
    known = {row["line_id"] for row in rows}
    missing_generic = GENERIC_LINES - known
    assert not missing_generic, f"generic lines missing from voice_lines.csv: {missing_generic}"
    for path in TASK_FILES:
        missing = _task_line_ids(_load_task(path)) - known
        assert not missing, f"{path.name} uses line ids missing from voice_lines.csv: {missing}"


# ---------------------------------------------------------------------------
# personas
# ---------------------------------------------------------------------------


def test_family_contacts_fill_every_slot() -> None:
    family = _family()
    contact_ids = [c["contact_id"] for c in family["contacts"]]
    assert contact_ids, "family.json has no contacts"
    assert len(contact_ids) == len(set(contact_ids)), f"duplicate contact_id in {contact_ids}"
    for contact_id in contact_ids:
        assert re.fullmatch(SLUG_PATTERN, contact_id), f"contact_id {contact_id!r} is not a slug"

    for path in TASK_FILES:
        for step in _load_task(path).steps:
            if step.target is None:
                continue
            for contact_id in contact_ids:
                filled = step.target.replace(SLOT, contact_id)
                assert re.fullmatch(ELEMENT_ID_PATTERN, filled), (
                    f"{path.name} step {step.step_id}: target {step.target!r} with contact "
                    f"{contact_id!r} gives {filled!r}, not a valid ElementId"
                )


def test_family_elders() -> None:
    family = _family()
    elders = family["elders"]
    contacts = {c["contact_id"]: c for c in family["contacts"]}
    assert elders, "family.json has no elders"
    for elder in elders:
        where = elder["elder_id"]
        assert re.fullmatch(SLUG_PATTERN, elder["elder_id"]), where
        assert elder["usual_max_payment"] > 0, f"{where}: usual_max_payment must be > 0"
        trusted = elder["trusted_person"]
        assert trusted in contacts and contacts[trusted]["trusted_payee"], (
            f"{where}: trusted_person must be a trusted contact"
        )
        consent = elder["consent"]
        assert set(consent) == {"tell_family", "at", "source"}, f"{where}: consent fields"
        assert isinstance(consent["tell_family"], bool), where


def test_approval_timeout_has_one_source() -> None:
    """APPROVAL_TIMEOUT_S (env) is the only source; family.json must not carry a second one."""
    assert "approval_timeout_s" not in _family()["family_alerts"]


def test_r1_is_driven_by_trusted_payee() -> None:
    contacts = {c["contact_id"]: c for c in _family()["contacts"]}
    assert all(isinstance(c["trusted_payee"], bool) for c in contacts.values())
    assert contacts["dr_rao"]["trusted_payee"] is False  # the demo's R1 case among contacts


def test_aliases_have_no_agent_written_telugu() -> None:
    """Agents must not invent Telugu: the te alias lists stay empty until native speakers fill
    them, and anything there must really be Telugu script."""
    for contact in _family()["contacts"]:
        for alias in contact["aliases"]["te"]:
            assert TELUGU_CHAR.search(alias), f"{contact['contact_id']}: te alias {alias!r}"


def test_safety_keywords_shape() -> None:
    keywords = json.loads(KEYWORDS_JSON.read_text(encoding="utf-8"))
    for rule in ("R3_secrecy", "R4_fake_authority", "R5_asks_for_secret", "R6_install_request"):
        lists = keywords[rule]
        assert lists["en"], f"{rule}: needs English seeds"
        for phrase in lists["te"]:
            assert TELUGU_CHAR.search(phrase), f"{rule}: te phrase {phrase!r} is not Telugu"
    r5 = keywords["R5_asks_for_secret"]
    assert r5["request_verbs_en"] and r5["negations_en"], "R5 needs request verbs and negations"


# ---------------------------------------------------------------------------
# model validators
# ---------------------------------------------------------------------------


def test_valid_samples_pass() -> None:
    ScreenSnapshot(screen_id="phone.favourites", elements=[_sample_valid_element()])
    ScreenSnapshot(screen_id="bank.pin", secure=True, elements=[])
    ScreenElement.model_validate(_sample_valid_element(value="2,000"))
    SessionEvent(session_id="live-3f9a1c2e", type="tap", element_id="phone.tab.recents",
                 screen={"screen_id": "phone.recents"}, t_ms=5)
    SessionEvent(session_id="live-3f9a1c2e", type="helper", helper="repeat", t_ms=5)
    SessionEvent(session_id="live-3f9a1c2e", type="hesitation", t_ms=8000)
    Guidance(action="point", hint_level=3, wait_ms_before_hint=None)
    Guidance(action="point", hint_level=1, wait_ms_before_hint=3000,
             allowed=["bank.amount.key.*"], soft_lock=True)
    MemoryTrace(mode="off", source="off")
    MemoryTrace(mode="on", source="cache", hindsight_calls=0)


def test_secure_screen_must_be_blind() -> None:
    with pytest.raises(ValidationError):
        ScreenSnapshot(screen_id="bank.pin", secure=True, elements=[_sample_valid_element()])


def test_tap_event_needs_element_id() -> None:
    with pytest.raises(ValidationError):
        SessionEvent(session_id="live-3f9a1c2e", type="tap", t_ms=0,
                     screen={"screen_id": "phone.recents"})


def test_tap_event_needs_the_after_screen() -> None:
    with pytest.raises(ValidationError):
        SessionEvent(session_id="live-3f9a1c2e", type="tap", element_id="phone.tab.recents", t_ms=0)


def test_helper_event_needs_helper() -> None:
    with pytest.raises(ValidationError):
        SessionEvent(session_id="live-3f9a1c2e", type="helper", t_ms=0)


def test_screen_event_needs_screen() -> None:
    with pytest.raises(ValidationError):
        SessionEvent(session_id="live-3f9a1c2e", type="screen", t_ms=0)


def test_hint_level_is_0_to_3() -> None:
    with pytest.raises(ValidationError):
        Guidance(action="point", hint_level=4, wait_ms_before_hint=0)


def test_wait_ms_before_hint_is_required() -> None:
    """null is meaningful (silent L3), so the field may not be left out."""
    with pytest.raises(ValidationError):
        Guidance(action="point", hint_level=0)


def test_pin_screen_must_say_secure() -> None:
    with pytest.raises(ValidationError):
        ScreenSnapshot(screen_id="bank.pin", secure=False, elements=[])


def test_pin_key_ids_are_never_accepted() -> None:
    with pytest.raises(ValidationError):
        SessionEvent(session_id="live-3f9a1c2e", type="tap", element_id="bank.pin.key.4", t_ms=1)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"mode": "off", "source": "off", "hindsight_calls": 1},
        {"mode": "off", "source": "hindsight"},
        {"mode": "off", "source": "off",
         "recalled": [{"id": "m1", "text": "x", "type": "observation", "bank_id": "b"}]},
        {"mode": "on", "source": "off"},
    ],
)
def test_memory_off_means_off(kwargs: dict) -> None:
    with pytest.raises(ValidationError):
        MemoryTrace(**kwargs)


def test_element_value_is_digits_only() -> None:
    with pytest.raises(ValidationError):
        ScreenElement.model_validate(_sample_valid_element(value="12a"))


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        ScreenElement.model_validate(_sample_valid_element(message_text="send 30000 now"))


# ---------------------------------------------------------------------------
# review round 2
# ---------------------------------------------------------------------------

CONTRACTS_MD = REPO_ROOT / "docs" / "CONTRACTS.md"
SAMPLE_FILL = {"<contact_id>": "chinna", "<thread_id>": "cbi", "<id>": "repeat"}


def _catalogue_ids() -> tuple[set[str], set[str]]:
    """Backticked ids in the CONTRACTS.md section 2 table: (element ids, screen ids)."""
    text = CONTRACTS_MD.read_text(encoding="utf-8")
    section = text[text.index("## 2. Screen and element catalogue"):text.index("## 3. readScreen()")]
    elements, screens = set(), set()
    for line in section.splitlines():
        if not line.startswith("|"):
            continue
        cells = line.split("|")
        if len(cells) < 4:
            continue
        for cell_no, cell in enumerate(cells[1:-1]):
            for token in re.findall(r"`([^`]+)`", cell):
                for key, value in SAMPLE_FILL.items():
                    token = token.replace(key, value)
                if " " in token or "=" in token or token.startswith(("secure", "elements", "label", "value", "new")):
                    continue
                if "…" in token or "|" in token or "*" in token:
                    continue
                if "." not in token or not re.fullmatch(r"[a-z0-9_.]+", token):
                    continue  # prose: digits, flag names, attribute names, calls
                (screens if cell_no == 1 else elements).add(token)
    # a screen id mentioned in an element cell ("opens bank.review") is a screen reference
    return elements - screens, screens


def test_catalogue_ids_match_the_patterns() -> None:
    elements, screens = _catalogue_ids()
    assert len(elements) > 30 and len(screens) > 10, (len(elements), len(screens))
    bad_e = sorted(e for e in elements if not re.fullmatch(ELEMENT_ID_PATTERN, e))
    bad_s = sorted(x for x in screens if not re.fullmatch(SCREEN_ID_PATTERN, x))
    assert not bad_e, f"CONTRACTS section 2 element ids that ElementId rejects: {bad_e}"
    assert not bad_s, f"CONTRACTS section 2 screen ids that ScreenId rejects: {bad_s}"


def test_task_map_ids_are_in_the_catalogue() -> None:
    elements, screens = _catalogue_ids()
    for path in TASK_FILES:
        task = _load_task(path)
        refs = [task.home_base]
        for step in task.steps:
            refs += [step.target or "", *(s.element for s in step.known_slips),
                     *(s.recover_via or "" for s in step.known_slips)]
            if "*" not in step.screen:
                assert step.screen in screens, f"{path.name}: screen {step.screen} not in catalogue"
            assert step.expect_screen in screens, f"{path.name}: {step.expect_screen} not in catalogue"
        for ref in filter(None, refs):
            concrete = ref.replace(SLOT, "chinna")
            assert concrete in elements, f"{path.name}: element {concrete} not in the CONTRACTS catalogue"


def test_persona_consent_matches_the_model() -> None:
    for elder in _family()["elders"]:
        Consent.model_validate(elder["consent"])


def test_mental_model_ids_use_hyphens() -> None:
    NotebookModel(name="how-amma-learns", title_en="How Amma learns", content="...")
    with pytest.raises(ValidationError):
        NotebookModel(name="how_amma_learns", title_en="x", content="x")


def _response(trace: dict, chips: list[dict]) -> dict:
    return {
        "session_id": "live-3f9a1c2e",
        "items": [{"action": "point", "hint_level": 0, "wait_ms_before_hint": 0, "chips": chips}],
        "progress": {"step_id": None, "step_index": 0, "total_steps": 4},
        "memory_trace": trace,
    }


def test_memory_off_allows_only_rule_chips_and_no_retain() -> None:
    off = {"mode": "off", "source": "off"}
    GuidanceResponse.model_validate(_response(off, [{"text": "rule", "source": "rule"}]))
    with pytest.raises(ValidationError):
        GuidanceResponse.model_validate(_response(off, [{"text": "seen 5 times", "source": "own"}]))
    with pytest.raises(ValidationError):
        GuidanceResponse.model_validate(_response({**off, "retained": ["Amma tapped"]}, []))


def test_new_payee_needs_a_masked_number() -> None:
    SafetyCheckRequest(elder_id="amma", kind="payment", payee_contact_id="new",
                       payee_masked="xxxxxx3210", amount=15000)
    with pytest.raises(ValidationError):
        SafetyCheckRequest(elder_id="amma", kind="payment", payee_contact_id="new", amount=15000)
    with pytest.raises(ValidationError):
        SessionStartRequest(elder_id="amma", task_id="send_money", contact_id="new")
    with pytest.raises(ValidationError):
        SessionStartRequest(elder_id="amma", task_id="send_money", contact_id="chinna",
                            payee_masked="xxxxxx3210")


def test_community_seed_lines_are_tagged() -> None:
    seed = (DATA_DIR / "community_seed.md").read_text(encoding="utf-8")
    kcs = {s.kc for path in TASK_FILES for s in _load_task(path).steps}
    lines = [line for line in seed.splitlines() if line.startswith("- ")]
    assert lines
    for line in lines:
        m = re.match(r"- \[(kc|safety):([A-Za-z0-9_,]+)\] ", line)
        assert m, f"community_seed.md line without a [kc:..] or [safety:..] tag: {line[:60]}"
        if m.group(1) == "kc":
            assert m.group(2) in kcs, f"unknown kc tag {m.group(2)}"


def test_scam_messages_fixture() -> None:
    """data/scam_messages.json is the single source of the demo SMS text (Beat 7 + negative case)."""
    fixture = json.loads((DATA_DIR / "scam_messages.json").read_text(encoding="utf-8"))
    by_thread = {m["thread_id"]: m for m in fixture["messages"]}
    assert {"cbi", "bank_otp"} <= set(by_thread)
    for thread_id, message in by_thread.items():
        assert re.fullmatch(SLUG_PATTERN, thread_id), thread_id
        assert message["expected_decision"] in {"stop", "allow", "needs_approval"}
        link = message["paylink"]
        if link:
            assert re.fullmatch(PAYEE_MASKED_PATTERN, link["payee_masked"]), link
            assert isinstance(link["amount"], int) and link["amount"] > 0
    assert by_thread["cbi"]["expected_decision"] == "stop"
    assert by_thread["bank_otp"]["expected_decision"] == "allow"


def test_tap_event_may_report_hint_shown() -> None:
    event = SessionEvent(session_id="live-3f9a1c2e", type="tap", element_id="phone.tab.favourites",
                         screen={"screen_id": "phone.favourites"}, hint_shown=False, t_ms=900)
    assert event.hint_shown is False
