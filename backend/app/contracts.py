"""Sahay contracts: the single source of truth for data shapes.

Mirrors:
  * docs/CONTRACTS.md        - the human-readable version (Core/Lead owns it)
  * docs/schemas/*.json      - generated from this file by scripts/export_schemas.py
  * frontend/src/contracts.ts - hand-written TypeScript mirror (same names, same fields)

Change a shape here only together with all three mirrors, in one commit.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

# ---------------------------------------------------------------------------
# Id patterns (AGENTS.md section 5.1)
# ---------------------------------------------------------------------------

#: A concrete tappable element: <app>.<area>.<name>[.<sub>]  e.g. phone.contact.btn.video
ELEMENT_ID_PATTERN = r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+){2,3}$"
#: An element reference inside a task map: may use a {slot} or a trailing * wildcard,
#: e.g. phone.fav.{contact}  or  bank.amount.key.*
ELEMENT_REF_PATTERN = r"^[a-z][a-z0-9_]*(\.([a-z0-9_]+|\{[a-z_]+\}|\*)){2,3}$"
#: A screen: <app>.<screen>[.<sub>]  e.g. home.main, call.video.ringing
SCREEN_ID_PATTERN = r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+){1,2}$"
#: A screen pattern inside a task map: may end in *  e.g. phone.*
SCREEN_PATTERN_PATTERN = r"^[a-z][a-z0-9_]*(\.([a-z0-9_]+|\*)){1,2}$"
#: A spoken line id from data/voice_lines.csv. Lower case, an optional level suffix _L0.._L2,
#: and an optional per-contact variant suffix __<contact_id>: vc_star_L0, vc_contact_L0__chinna
LINE_ID_PATTERN = r"^[a-z][a-z0-9_]*(_L[0-2])?(__[a-z][a-z0-9_]*)?$"
#: elder / contact / step / kc ids
SLUG_PATTERN = r"^[a-z][a-z0-9_]{0,39}$"
#: Hindsight mental-model ids use hyphens, e.g. how-amma-learns (Hindsight rejects underscores)
MENTAL_MODEL_ID_PATTERN = r"^[a-z][a-z0-9-]{0,63}$"
#: a new payee shown masked: at least 4 x/X/* then exactly the last 4 digits, e.g. xxxxxx3210
PAYEE_MASKED_PATTERN = r"^[xX*]{4,}[0-9]{4}$"

#: FLAG_SECURE-style screens: readScreen() must report secure=true and no elements there
SECURE_SCREENS: frozenset[str] = frozenset({"bank.pin"})
#: element ids that must never leave the browser (PIN keypad keys)
SECURE_ELEMENT_PREFIXES: tuple[str, ...] = ("bank.pin.",)
#: reserved contact slot value for a payee who is not in the family list (bank.payee.new)
NEW_PAYEE_SLOT = "new"
#: with soft_lock on, taps on these still work besides the target and Guidance.allowed
#: (a trailing ".*" matches any id under that prefix). Any id ending in ".cancel" also works.
SOFT_LOCK_ALWAYS_ALLOWED: tuple[str, ...] = ("nav.*", "call.btn.end", "sahay.*")

ElementId = Annotated[str, StringConstraints(pattern=ELEMENT_ID_PATTERN)]
ElementRef = Annotated[str, StringConstraints(pattern=ELEMENT_REF_PATTERN)]
ScreenId = Annotated[str, StringConstraints(pattern=SCREEN_ID_PATTERN)]
ScreenPattern = Annotated[str, StringConstraints(pattern=SCREEN_PATTERN_PATTERN)]
LineId = Annotated[str, StringConstraints(pattern=LINE_ID_PATTERN)]
Slug = Annotated[str, StringConstraints(pattern=SLUG_PATTERN)]
MentalModelId = Annotated[str, StringConstraints(pattern=MENTAL_MODEL_ID_PATTERN)]

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

AppId = Literal["home", "phone", "call", "chat", "bank", "messages", "nav"]
TaskId = Literal["video_call", "send_money", "stop_switch"]
Intent = Literal["video_call", "send_money", "im_lost", "stop_switch", "small_talk", "unknown"]
MemoryMode = Literal["on", "off"]
#: The language she speaks into the microphone. Only "te" and "en" are wired up end to end:
#: the other three are in the enum so the picker can offer them without a contract change.
Language = Literal["te", "en", "hi", "ta", "kn"]
#: Telugu unless the request says otherwise, so every existing caller keeps its behaviour.
DEFAULT_LANGUAGE: Language = "te"
#: for validating a language that arrives as a plain multipart form field
LANGUAGES: frozenset[str] = frozenset(get_args(Language))
Colour = Literal["green", "red", "grey", "blue", "yellow", "orange", "purple", "white", "black"]
Role = Literal["button", "tab", "icon", "photo", "key", "text", "input", "link", "list_item"]
EventType = Literal["screen", "tap", "hesitation", "helper"]
Helper = Literal["repeat", "slower", "show_me", "call_family", "take_me_back"]
Action = Literal[
    "point",  # finger + spotlight on target, play line (after wait_ms_before_hint)
    "praise",  # line only; praise the action, fades as levels rise
    "correct",  # tap was not the target: kind line (blame the design) + point at target
    "rescue",  # she is lost: calm line first, then point at the home base
    "warn",  # before her usual slip: warning line + point at the right target
    "celebrate",  # goal reached
    "stop",  # scam STOP (final; red only here)
    "blind",  # secure screen: Sahay covers its eyes, she types the secret herself
    "confirm_intent",  # big photo + tick/cross of what Sahay understood
    "offer",  # after hesitation: gently offer help, never a time-out
    "ask_family",  # needs_approval: "let's ask chinna first" waiting screen
]
ChipSource = Literal["own", "community", "rule", "family"]
StepKind = Literal["tap", "input", "secure"]
TaskSource = Literal["checked_task_map", "learned_app_map"]
TaskParam = Literal["contact", "amount"]
RecalledType = Literal[
    "observation", "world", "experience", "mental_model", "directive", "scoreboard"
]
ServiceState = Literal["ok", "fallback", "down", "fake", "off"]
SafetyDecision = Literal["allow", "stop", "needs_approval"]
SafetyRule = Literal["R1", "R2", "R3", "R4", "R5", "R6", "R7"]
SafetyKind = Literal["payment", "message"]
ApprovalState = Literal["pending", "approved", "declined", "expired"]
SessionOutcome = Literal["completed", "abandoned", "stopped"]


class Model(BaseModel):
    """Base for every contract: unknown fields are rejected (no silent content leaks)."""

    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------
# 5.1  readScreen(): what TalkBack would see. Labels only, never message content.
# ---------------------------------------------------------------------------


class ScreenElement(Model):
    id: ElementId
    role: Role
    #: short TalkBack-style label in English ("star", "video camera"). Never message content.
    label: Annotated[str, StringConstraints(min_length=1, max_length=40)]
    icon: str | None = None
    colour: Colour | None = None
    #: [x1, y1, x2, y2] in phone CSS pixels (phone frame is 390 x 844)
    bbox: tuple[int, int, int, int]
    tappable: bool
    #: digits only (e.g. the typed amount). Never present on a secure screen.
    value: Annotated[str, StringConstraints(pattern=r"^[0-9,.]*$", max_length=12)] | None = None


class ScreenSnapshot(Model):
    screen_id: ScreenId
    #: true on FLAG_SECURE-style screens (bank.pin). Then elements MUST be empty: Sahay is blind.
    secure: bool = False
    elements: list[ScreenElement] = Field(default_factory=list)

    @model_validator(mode="after")
    def _secure_screens_are_blind(self) -> ScreenSnapshot:
        if self.screen_id in SECURE_SCREENS and not self.secure:
            raise ValueError(f"{self.screen_id} is a secure screen: secure must be true")
        if self.secure and self.elements:
            raise ValueError("a secure screen must not expose any elements")
        return self


# ---------------------------------------------------------------------------
# 5.2  Task maps (data/tasks/<task_id>.json)
# ---------------------------------------------------------------------------


class KnownSlip(Model):
    #: the element she tends to tap by mistake at this step
    element: ElementRef
    #: spoken BEFORE the slip once memory has seen it (Day 12)
    warn_line: LineId
    #: spoken AFTER the slip (rescue / correction)
    fix_line: LineId
    #: English description used in memory event lines and chips
    label_en: str
    #: where to point after this slip when the step's target is no longer on screen
    #: (e.g. the voice-call slip lands on call.voice.ringing -> call.btn.end)
    recover_via: ElementRef | None = None
    #: spoken when she tapped this element but the screen did NOT change (e.g. under soft lock)
    correct_line: LineId | None = None


class StepLines(Model):
    L0: LineId  # full guidance: colour + shape + position
    L1: LineId  # short hint
    L2: LineId  # "you know this one" (only after a pause)
    praise: LineId | None = None
    correct: LineId | None = None  # step-specific gentle correction; else generic_correct


class Step(Model):
    step_id: Slug
    kind: StepKind = "tap"
    #: the screen this step starts on (may be a pattern like phone.*)
    screen: ScreenPattern
    #: what she should tap. None only for kind="secure" (Sahay is blind there).
    target: ElementRef | None
    #: the screen that proves the step is done
    expect_screen: ScreenId
    #: taps that are neither right nor wrong (e.g. amount keypad digits)
    allowed: list[ElementRef] = Field(default_factory=list)
    #: knowledge component: mastery is tracked per kc, never per task
    kc: Slug
    lines: StepLines
    known_slips: list[KnownSlip] = Field(default_factory=list)
    #: money step: always soft-locked, never skipped, never "you know this one" silence
    risky: bool = False
    #: run safety/rules.py before pointing at the target (e.g. before Pay)
    safety_check: bool = False
    #: colour + shape + position in English (subtitle drafts, docs, tests)
    describe_en: str

    @model_validator(mode="after")
    def _target_rules(self) -> Step:
        if self.kind == "secure":
            if self.target is not None:
                raise ValueError("a secure step has no target: Sahay is blind there")
        elif self.target is None:
            raise ValueError(f"step {self.step_id}: only secure steps may omit target")
        return self


class TaskMap(Model):
    task_id: TaskId
    app: AppId
    #: the element that takes her back to safety in this app (Phone app = the star)
    home_base: ElementRef
    home_base_screen: ScreenId
    #: spoken with the point at the home base when she is lost in this app
    rescue_line: LineId
    goal_screen: ScreenId
    source: TaskSource
    #: values the intent must supply, e.g. contact for {contact} slots
    params: list[TaskParam] = Field(default_factory=list)
    #: humans must set this true after checking a money task step by step
    verified_by_human: bool = False
    steps: list[Step] = Field(min_length=1)


# ---------------------------------------------------------------------------
# 5.3  Events (frontend -> backend)
# ---------------------------------------------------------------------------


class SessionEvent(Model):
    session_id: str
    type: EventType
    #: for "screen": the new screen. For "tap": the screen shown AFTER the tap.
    screen: ScreenSnapshot | None = None
    #: for "tap". Never sent on a secure screen (no PIN key ids, ever).
    element_id: ElementId | None = None
    helper: Helper | None = None
    #: for "tap": had the last point's finger/line already appeared before this tap?
    #: (decides "unprompted" for the learner and celebrate_alone)
    hint_shown: bool | None = None
    #: ms since session start (client clock)
    t_ms: int = Field(ge=0)

    @model_validator(mode="after")
    def _fields_match_type(self) -> SessionEvent:
        if self.element_id and self.element_id.startswith(SECURE_ELEMENT_PREFIXES):
            raise ValueError("secure-screen element ids (PIN keys) must never be sent")
        if self.type == "tap" and (self.element_id is None or self.screen is None):
            raise ValueError("a tap event needs element_id and the screen shown after the tap")
        if self.type == "screen" and self.screen is None:
            raise ValueError("a screen event needs screen")
        if self.type == "helper" and self.helper is None:
            raise ValueError("a helper event needs helper")
        return self


# ---------------------------------------------------------------------------
# 5.4  Guidance (backend -> frontend)
# ---------------------------------------------------------------------------


class Chip(Model):
    #: English, for family and judges (the phone itself shows only an icon + digits)
    text: str
    source: ChipSource
    memory_ids: list[str] = Field(default_factory=list)
    proof_count: int | None = Field(default=None, ge=0)
    #: simulated date (SimClock), not wall-clock
    last_seen: date | None = None
    #: optional pre-recorded spoken version
    line_id: LineId | None = None


class RecalledItem(Model):
    id: str
    text: str
    type: RecalledType
    bank_id: str
    proof_count: int | None = None
    occurred_at: datetime | None = None


def _check_memory_off(trace: MemoryTrace, items: list[Guidance]) -> None:
    """Memory OFF: nothing retained and no memory-derived chips (only `rule` chips may remain)."""
    if trace.mode != "off":
        return
    if trace.retained:
        raise ValueError("memory OFF: nothing may be queued for retain")
    for item in items:
        if any(chip.source != "rule" for chip in item.chips):
            raise ValueError("memory OFF: only 'rule' chips are allowed")


class MemoryTrace(Model):
    mode: MemoryMode
    recalled: list[RecalledItem] = Field(default_factory=list)
    #: English event lines queued for retain at session end (shown live in the Memory panel)
    retained: list[str] = Field(default_factory=list)
    #: Hindsight calls made while producing this response (memory OFF => always 0)
    hindsight_calls: int = Field(default=0, ge=0)
    #: "hindsight" | "cache" (scoreboard + snapshots, memory offline) | "off". Always explicit.
    source: Literal["hindsight", "cache", "off"]

    @model_validator(mode="after")
    def _off_means_off(self) -> MemoryTrace:
        if self.mode == "off":
            if self.hindsight_calls or self.source != "off" or self.recalled:
                raise ValueError("memory OFF: no Hindsight calls, source 'off', nothing recalled")
        elif self.source == "off":
            raise ValueError("memory ON: source must be 'hindsight' or 'cache'")
        return self


class Guidance(Model):
    action: Action
    target_element_id: ElementId | None = None
    #: None only for silent L3 "point" items and for confirm_intent without speech
    line_id: LineId | None = None
    #: pre-rendered mp3, e.g. /voice/vc_star_L0.mp3
    audio_url: str | None = None
    #: grandchild's clip if mapped in data/clip_map.json (plays first)
    clip_url: str | None = None
    subtitle_en: str | None = None
    hint_level: int = Field(ge=0, le=3)
    #: taps outside the spotlight do nothing (risky steps; L0 only if FEATURE_SOFT_LOCK_L0)
    soft_lock: bool = False
    #: REQUIRED (null is meaningful). Wait this long before showing finger + line, unless she
    #: taps first. L0 0, L1 3000, L2 7000, L3 None (= silent; help only if she asks).
    #: warn / correct / rescue / stop / blind items always use 0.
    wait_ms_before_hint: Annotated[int, Field(ge=0)] | None
    chips: list[Chip] = Field(default_factory=list)
    #: with soft_lock: the step's other neutral taps (slots filled), e.g. bank.amount.key.*.
    #: SOFT_LOCK_ALWAYS_ALLOWED and any *.cancel id work too.
    allowed: list[ElementRef] = Field(default_factory=list)
    step_id: Slug | None = None
    #: for confirm_intent / ask_family / stop: which contact photo to show
    contact_id: Slug | None = None
    #: for ask_family: poll GET /api/approval/{approval_id}
    approval_id: str | None = None
    #: for confirm_intent of "take me back": the ONE pre-scripted navigation the frontend performs
    #: after she taps the tick (then it sends a normal screen event). Never a money action.
    navigate_to: ScreenId | None = None


class SessionProgress(Model):
    step_id: Slug | None
    step_index: int = Field(ge=0)
    total_steps: int = Field(ge=0)
    done: bool = False


class GuidanceResponse(Model):
    """One response may carry several guidance items, played in order (e.g. calm line, then point)."""

    session_id: str
    items: list[Guidance] = Field(default_factory=list)
    progress: SessionProgress
    memory_trace: MemoryTrace

    @model_validator(mode="after")
    def _memory_off_has_no_memory_chips(self) -> GuidanceResponse:
        _check_memory_off(self.memory_trace, self.items)
        return self


# ---------------------------------------------------------------------------
# 5.5  API request / response bodies
# ---------------------------------------------------------------------------


class ServiceStatus(Model):
    state: ServiceState
    #: which rung of the fallback ladder is in use, e.g. "openai/gpt-oss-20b" or "keyword"
    rung: str | None = None
    detail: str | None = None
    latency_ms: int | None = None


class HealthResponse(Model):
    status: Literal["ok", "degraded"]
    version: str
    fake_all: bool
    sim_now: datetime
    #: keys: groq, sarvam, whisper, hindsight, telegram
    services: dict[str, ServiceStatus]
    #: every FEATURE_* flag by env var name; the frontend reads flags from here at runtime
    flags: dict[str, bool]


class SessionStartRequest(Model):
    elder_id: Slug
    task_id: TaskId
    #: a family contact, or "new" for a payee not in the family list (then payee_masked is set)
    contact_id: Slug | None = None
    payee_masked: Annotated[str, StringConstraints(pattern=PAYEE_MASKED_PATTERN)] | None = None
    amount: int | None = Field(default=None, ge=1)
    memory: MemoryMode = "on"
    day: int = Field(default=1, ge=1, le=60)
    practice: bool = False

    @model_validator(mode="after")
    def _new_payee_is_masked(self) -> SessionStartRequest:
        if (self.contact_id == NEW_PAYEE_SLOT) != (self.payee_masked is not None):
            raise ValueError("contact_id 'new' and payee_masked go together")
        return self


class PlannedStep(Model):
    step_id: Slug
    kc: Slug
    hint_level: int = Field(ge=0, le=3)
    #: effective mastery (p_known x recall) from the skill scoreboard
    effective: float | None = Field(default=None, ge=0, le=1)
    #: one short English line naming the record behind this level ("slipped here 5 times, last
    #: seen 7 days ago"). Built from the deterministic scoreboard, never by an LLM; None when
    #: memory is OFF or the step has no history. Display only: nothing reads it back.
    why: str | None = Field(default=None, max_length=120)


class SessionStartResponse(GuidanceResponse):
    task_id: TaskId
    elder_id: Slug
    sim_now: datetime
    plan: list[PlannedStep]


class SessionEndRequest(Model):
    session_id: str
    outcome: SessionOutcome


class SessionEndResponse(Model):
    session_id: str
    #: "What Sahay learned today": the 1-3 English event lines just retained
    learned_today: list[str]
    retained_lines: int = Field(ge=0)
    bank_id: str | None
    #: False for memory OFF or a read-only demo bank
    written: bool
    reason_not_written: str | None = None
    #: something to play after the session, e.g. practice mode's "You're ready!" offer
    #: (action "offer", line practice_ready*, with a Why? chip). None most of the time.
    next: Guidance | None = None


class IntentTextRequest(Model):
    """Director "pretend she said..." and tests: skip the microphone."""

    elder_id: Slug
    text: str = Field(min_length=1, max_length=200)


class VoiceIntentResponse(Model):
    #: for the judge panel only; never read back to her
    transcript: str | None
    intent: Intent
    contact_id: Slug | None
    amount: int | None
    confidence: float = Field(ge=0, le=1)
    #: every rung tried, in order, e.g. ["stt:sarvam", "intent:openai/gpt-oss-120b"]
    path_used: list[str]
    #: the confirm_intent item (photo + tick/cross + line), chosen by the backend
    guidance: Guidance | None = None
    #: set when Sahay did not understand her (picture tiles) and memory is ON: if she then picks a
    #: person's tile, POST /voice/learn with this id so Sahay understands her words next time
    utterance_id: str | None = None


#: what a learned phrase can mean: a task that needs a person (the tasks on picture tiles)
LearnableIntent = Literal["video_call", "send_money"]


class VoiceLearnRequest(Model):
    """She picked a person's picture tile after Sahay did not understand her (memory ON)."""

    elder_id: Slug
    utterance_id: str = Field(min_length=1, max_length=40)
    intent: LearnableIntent
    contact_id: Slug


class VoiceLearnResponse(Model):
    #: the phrase is now known (False with memory OFF or nothing learnable)
    learned: bool
    #: her phrase as learned: normalised, numbers removed (judge panel / family only)
    phrase: str | None = None
    #: the English memory line retained to her live bank (None if not retained)
    line: str | None = None
    reason_not_learned: str | None = None


class LlmIntent(Model):
    """The ONLY thing the LLM may return (Groq strict JSON). contact_id is an enum at call time."""

    intent: Intent
    contact_id: str | None
    amount: int | None
    confidence: float = Field(ge=0, le=1)


class SafetyCheckRequest(Model):
    elder_id: Slug
    session_id: str | None = None
    kind: SafetyKind
    #: a family contact, or "new" (NEW_PAYEE_SLOT) for a payee not in the family list; then
    #: payee_masked is required. None only for kind="message".
    payee_contact_id: Slug | None = None
    #: masked display of a new payee, e.g. "xxxxxx3210" (never the full number)
    payee_masked: Annotated[str, StringConstraints(pattern=PAYEE_MASKED_PATTERN)] | None = None
    amount: int | None = Field(default=None, ge=1)
    #: ATTACKER-CONTROLLED. Rules only. Never sent to any LLM; no substring of it is ever
    #: retained, logged or sent to Telegram.
    message_text: str | None = Field(default=None, max_length=2000)
    #: the message thread a pay link came from (alert de-duplication per thread)
    thread_id: Slug | None = None
    #: which demo day / memory mode (picks the bank and SimClock now). Inside a session the
    #: session's own values win.
    memory: MemoryMode = "on"
    day: int = Field(default=1, ge=1, le=60)

    @model_validator(mode="after")
    def _new_payee_is_masked(self) -> SafetyCheckRequest:
        if (self.payee_contact_id == NEW_PAYEE_SLOT) != (self.payee_masked is not None):
            raise ValueError("payee_contact_id 'new' and payee_masked go together")
        return self


class SafetyCheckResponse(Model):
    #: server-side id of this decision; approvals refer to it (never to client-sent amounts)
    check_id: str
    decision: SafetyDecision
    rules_fired: list[SafetyRule]
    chips: list[Chip] = Field(default_factory=list)
    #: the STOP / ask_family guidance item, if any (template lines only)
    guidance: Guidance | None = None
    #: family alert queued (STOP alerts never include the amount; needs consent)
    alert_sent: bool = False
    #: set when decision == needs_approval: the backend has already asked the trusted person
    approval_id: str | None = None
    #: Memory panel for this check (memory OFF => 0 Hindsight calls, only rule chips)
    memory_trace: MemoryTrace

    @model_validator(mode="after")
    def _memory_off_has_no_memory_chips(self) -> SafetyCheckResponse:
        items = [self.guidance] if self.guidance else []
        _check_memory_off(self.memory_trace, items)
        if self.memory_trace.mode == "off" and any(c.source != "rule" for c in self.chips):
            raise ValueError("memory OFF: only 'rule' chips are allowed")
        return self


class ApprovalRequest(Model):
    """Re-ask for approval of an earlier needs_approval decision. The server rebuilds the amount,
    payee and chips from its own record of check_id; a STOP check can never be approved."""

    check_id: str


class ApprovalStatus(Model):
    approval_id: str
    status: ApprovalState
    expires_at: datetime
    decided_at: datetime | None = None
    #: what to play now, variant already resolved: approval_waiting* while pending,
    #: approval_approved* or approval_declined* once decided or expired
    guidance: Guidance | None = None


class ResolvedLine(Model):
    """A spoken line the frontend plays on its own (STOP screen 1930 button, Promises, consent)."""

    #: the id the frontend asked for
    requested_id: LineId
    #: the id actually used (per-contact variant if one exists for this elder's trusted person)
    line_id: LineId
    #: only for APPROVED rows; else null (subtitle only)
    audio_url: str | None = None
    clip_url: str | None = None
    subtitle_en: str | None = None


class VoiceLinesResponse(Model):
    elder_id: Slug
    lines: list[ResolvedLine]


class NotebookModel(Model):
    #: Hindsight mental-model id, e.g. how-amma-learns
    name: MentalModelId
    title_en: str
    content: str
    based_on: list[str] = Field(default_factory=list)


class NotebookDay(Model):
    day: int = Field(ge=1)
    sim_date: date
    models: list[NotebookModel]


class NotebookDiff(Model):
    from_day: int
    to_day: int
    model_name: MentalModelId
    added: list[str]
    removed: list[str]


class NotebookResponse(Model):
    elder_id: Slug
    days: list[NotebookDay]
    diffs: list[NotebookDiff] = Field(default_factory=list)


class ForgetRequest(Model):
    session_id: str


class ForgetResponse(Model):
    deleted: bool
    bank_id: str
    document_id: str
    reason: str | None = None


class SkillRow(Model):
    kc: Slug
    level: int = Field(ge=0, le=3)
    p_known: float = Field(ge=0, le=1)
    effective: float = Field(ge=0, le=1)


class SlipRow(Model):
    kc: Slug
    label_en: str
    proof_count: int = Field(ge=0)
    last_seen: date | None = None


class Person(Model):
    contact_id: Slug
    relation_en: str
    photo: str
    #: display name for the family dashboard ("Arjun", "Dr. Rao")
    name_en: str | None = None


class Consent(Model):
    tell_family: bool | None = None
    at: datetime | None = None
    #: how it was given, e.g. "voice" or "demo persona"
    source: str | None = None


class RememberedSession(Model):
    """One live-bank session she can ask Sahay to forget ("Forget this")."""

    session_id: str
    task_id: TaskId
    day: int = Field(ge=1)
    #: the English event lines retained for it (already scrubbed)
    lines: list[str] = Field(default_factory=list)
    #: True only for the live/scratch bank (frozen demo banks can never be changed)
    forgettable: bool = True


class MemorySummaryResponse(Model):
    elder_id: Slug
    people: list[Person]
    slips: list[SlipRow]
    skills: list[SkillRow]
    consent: Consent
    #: live-bank sessions of this elder (newest first), each with a "Forget this" button
    sessions: list[RememberedSession] = Field(default_factory=list)


class ConsentRequest(Model):
    """Voice consent: "Can I tell chinna when something looks risky?" -> tick / cross."""

    tell_family: bool
    source: str = Field(default="voice", max_length=40)


class FamilyFactRequest(Model):
    """Teach Sahay: a family member adds a fact (scrubbed, retained to the live bank, source:family)."""

    elder_id: Slug
    text: str = Field(min_length=1, max_length=300)


class FamilyFactResponse(Model):
    retained: bool
    bank_id: str | None
    #: the scrubbed English line actually stored (PINs, numbers, UPI ids removed)
    line: str
    reason_not_written: str | None = None


class ClipSlot(Model):
    """A voice line that can carry a grandchild's recorded clip (feature A)."""

    line_id: LineId
    subtitle_en: str | None = None
    #: expected file name in frontend/public/clips/
    clip_file: str
    #: data/clip_map.json maps this line to a file
    has_clip: bool
    #: /clips/<file> when has_clip and FEATURE_CLIPS is on
    clip_url: str | None = None


class ClipSlotsResponse(Model):
    slots: list[ClipSlot]


# ---------------------------------------------------------------------------
# Demo controls (judge toggles + Director panel)
# ---------------------------------------------------------------------------


class DemoStateRequest(Model):
    """Judge toggles. Omitted fields keep their current value."""

    elder_id: Slug | None = None
    day: int | None = Field(default=None, ge=1, le=60)
    memory: MemoryMode | None = None


class DemoState(Model):
    elder_id: Slug
    day: int = Field(ge=1, le=60)
    memory: MemoryMode
    #: SimClock "now" for this day (18:00 IST)
    sim_now: datetime
    #: the read-only demo bank used (nearest built day <= day); None with memory off or none built
    demo_bank_id: str | None
    #: where live sessions are retained (None with memory off)
    live_bank_id: str | None
    #: every bank a session would read right now (empty with memory off)
    banks: list[str] = Field(default_factory=list)
    #: hindsight = live Hindsight (or its fake) · cache = scoreboard + snapshots · off = memory OFF
    source: Literal["hindsight", "cache", "off"]
    #: contact_id of the elder's trusted family member (family.json); the call-family shortcut uses it
    trusted_person: Slug | None = None


class DemoResetResponse(Model):
    reset: bool
    #: names of the in-process stores that were cleared
    cleared: list[str]
    #: live banks whose memories were deleted (never a demo bank)
    forgotten_banks: list[str] = Field(default_factory=list)


class ScamSmsRequest(Model):
    #: which message to deliver to the simulated inbox (data/scam_messages.json)
    thread_id: Slug = "cbi"


class PayLink(Model):
    amount: int = Field(ge=1)
    payee_masked: Annotated[str, StringConstraints(pattern=PAYEE_MASKED_PATTERN)]


class InboxMessage(Model):
    thread_id: Slug
    #: written by ANOTHER person (attacker-controlled for a scam). Shown on the phone so judges
    #: can read it (the blur toggle hides it); sent back only in /safety/check message_text.
    text: str
    paylink: PayLink | None = None


class ScamSmsResponse(Model):
    message: InboxMessage


class Alert(Model):
    id: str
    kind: Literal["stop", "approval", "lost"]
    at: datetime
    summary_en: str
    chips: list[Chip] = Field(default_factory=list)


class DashboardResponse(Model):
    elder_id: Slug
    sim_now: datetime
    skills: list[SkillRow]
    slips: list[SlipRow]
    alerts: list[Alert]
    #: per money task: "practice" | "ready" | "real"
    practice: dict[str, Literal["practice", "ready", "real"]] = Field(default_factory=dict)


class ChartPoint(Model):
    day: int = Field(ge=1)
    value: float


class ChartSeries(Model):
    memory: MemoryMode
    points: list[ChartPoint]


class ChartMetric(Model):
    #: assistance_per_step, wrong_taps, warning_hit_rate, understood_first_time,
    #: retention_after_gap, api_calls_per_session
    metric_id: Slug
    title_en: str
    unit: str
    series: list[ChartSeries]


class ChartResponse(Model):
    #: always True for replay output: the UI must label these lines "simulated"
    simulated: bool = True
    seed: int | None = None
    metrics: list[ChartMetric]
    #: real pilot numbers (data/metrics/pilot.json), labelled "real, n=..."
    pilot: dict[str, float] | None = None
    pilot_n: int | None = None
