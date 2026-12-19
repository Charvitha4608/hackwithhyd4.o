"""The deterministic step engine (docs/CONTRACTS.md 10, docs/ARCHITECTURE.md 1). PURE.

Invariant 1: the LLM never decides the next step, the hint level, whether a tap was right,
whether she is lost, or whether something is a scam. All of that happens here, as plain code
over the task map, the screen she reports and the FROZEN scoreboard of session start.
Invariant 5: Sahay never taps for her; the engine only ever *points*, and it never points at
``bank.review.pay`` before the safety gate said ``allow`` or the family ``approved``.

No I/O and no clock reads: ``now`` is passed in; lines come from a ``LineBook`` value object.

Flow per event (``handle_event``): helpers / hesitation first; then, while ``review_pay`` is
current, the approval view; then the enter_amount mismatch check; then the decision table rows
1-9 (first match wins). When ``review_pay`` becomes current the result carries
``pending_check``; the runtime runs the safety rules and calls ``resolve_check``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import datetime
from fnmatch import fnmatchcase
from typing import Any

from app.contracts import (
    Action,
    Chip,
    Guidance,
    MemoryMode,
    PlannedStep,
    ScreenSnapshot,
    SessionEvent,
    SessionOutcome,
    SessionProgress,
    Step,
    TaskMap,
)
from app.engine import events as ev
from app.engine.learner import Scoreboard, stop_group
from app.engine.levels import L0, L1, line_for, step_level, wait_for
from app.engine.types import ChipBook, EngineRecord, EngineResult, EventLine, GateResult, PaymentCheck
from app.lines import LineBook

# ---------------------------------------------------------------------------
# Fixed ids and lines the engine uses outside the task maps
# ---------------------------------------------------------------------------

LINE_RESCUE_CALM = "rescue_calm"
LINE_GO_BACK = "rescue_go_back"
LINE_END_CALL = "rescue_end_call"
LINE_WRONG_PERSON = "generic_wrong_person"
LINE_CORRECT = "generic_correct"
LINE_OFFER = "generic_offer_help"
LINE_TAKE_ME_BACK = "rescue_take_me_back"
LINE_AMOUNT_MISMATCH = "sm_amount_mismatch"
LINE_CELEBRATE_ALONE = "celebrate_alone"
LINE_CELEBRATE_WITH_HELP = "celebrate_with_help"
LINE_STOP_DEFAULT = "stop_police"
LINE_STOP_SWITCH_OFFER = "stop_switch_offer"
LINE_ASK_FAMILY = "approval_ask_family"
LINE_APPROVED = "approval_approved"
LINE_DECLINED = "approval_declined"

EL_BACK = "nav.btn.back"
EL_END_CALL = "call.btn.end"
EL_PAY = "bank.review.pay"
EL_REVIEW_CANCEL = "bank.review.cancel"
EL_REVIEW_AMOUNT = "bank.review.amount"
EL_CONTACT_PHOTO = "phone.contact.photo"
EL_CALL_PHOTO = "call.info.photo"

SCREEN_HOME = "home.main"
SCREEN_CONTACT = "phone.contact"
SCREEN_REVIEW = "bank.review"
SCREEN_BANK_HOME = "bank.home"
#: "take me back" from these screens cancels the payment: navigate to bank.home (CONTRACTS 10.3)
MONEY_SCREENS: frozenset[str] = frozenset({"bank.payees", "bank.amount", "bank.review"})
#: "take me back" is hidden here (secure screen)
SECURE_SCREEN = "bank.pin"

#: an element that shows a person: row 8 compares its id suffix with the session contact
_PERSON_RE = re.compile(r"^(?:phone\.fav|phone\.recent|bank\.payee)\.([a-z][a-z0-9_]*)$")
#: the risky steps whose slips break a practice streak (CONTRACTS 7 "Practice")
PRACTICE_CLEAN_STEPS: frozenset[str] = frozenset({"choose_payee", "enter_amount", "review_pay"})


# ---------------------------------------------------------------------------
# State
# ---------------------------------------------------------------------------


@dataclass
class EngineConfig:
    """Per-session engine settings. ``trusted_person`` is an extension of ARCHITECTURE 1: it is
    the contact whose variant the STOP / approval lines use (Amma -> chinna)."""

    lines: LineBook
    soft_lock_l0: bool = False
    stop_switch_enabled: bool = False
    elder_display: str | None = None
    trusted_person: str | None = None


@dataclass
class StepFlags:
    """What happened on one step in this session (decides praise, unprompted, celebrate)."""

    slipped: bool = False
    rescued: bool = False
    corrected: bool = False
    #: hesitation offer or show_me: help was offered on this step
    offered: bool = False
    #: a voiced hint was visible before a tap (hint_shown on the tap event)
    hint_shown: bool = False


@dataclass
class LastHint:
    """The last finger/line item for a step (to interpret the next tap's ``hint_shown``)."""

    step_index: int
    action: str
    voiced: bool
    hint_level: int
    wait_ms: int | None


@dataclass
class PendingSlip:
    """A slip line waiting for "rescued after N s" (finalised at her next success on the step)."""

    line_index: int
    step_index: int
    kc: str
    label_en: str
    hint_level: int
    t_ms: int


@dataclass
class SessionState:
    session_id: str
    elder_id: str
    elder_display: str
    trusted_person: str | None
    task: TaskMap
    contact_id: str | None
    payee_masked: str | None
    amount: int | None
    memory: MemoryMode
    day: int
    practice: bool
    #: the FROZEN scoreboard of session start (fresh when memory is off): warn + levels only
    scoreboard: Scoreboard
    chipbook: ChipBook
    plan_levels: list[int]
    plan_effective: list[float]
    current: int = 0
    #: contingent help: rungs of extra help per step (a slip +1, a success -1)
    rung_offset: list[int] = field(default_factory=list)
    step_flags: list[StepFlags] = field(default_factory=list)
    any_correct: bool = False
    any_rescue: bool = False
    any_accepted_offer: bool = False
    #: an L0/L1 step line was played (a warn does not count)
    any_low_line: bool = False
    #: "take me back" confirmed at least once
    any_take_back: bool = False
    screen_id: str | None = SCREEN_HOME
    pending_slips: list[PendingSlip] = field(default_factory=list)
    lines: list[EventLine] = field(default_factory=list)
    done: bool = False
    stopped: bool = False
    #: the runtime's approval view, set before each event (its approval_status wins)
    approval: GateResult | None = None
    #: the gate result for the current review (cached for re-entry: declined stays declined)
    gate: GateResult | None = None
    gate_check: PaymentCheck | None = None
    check_pending: bool = False
    pay_allowed: bool = False
    approval_announced: bool = False
    approval_logged: str | None = None
    last_items: list[Guidance] = field(default_factory=list)
    last_hint: LastHint | None = None

    @property
    def step(self) -> Step | None:
        return None if self.done else self.task.steps[self.current]

    def flags(self, index: int | None = None) -> StepFlags:
        return self.step_flags[self.current if index is None else index]


# ---------------------------------------------------------------------------
# Small pure helpers
# ---------------------------------------------------------------------------


def fill_slots(ref: str, contact_id: str | None) -> str:
    """``phone.fav.{contact}`` -> ``phone.fav.chinna``. Unknown slots stay as they are."""
    if "{contact}" in ref:
        if not contact_id:
            raise ValueError(f"{ref!r} needs a contact_id")
        return ref.replace("{contact}", contact_id)
    return ref


def ref_matches(ref: str, element_id: str) -> bool:
    """An element ref (``*`` wildcard allowed, slots already filled) matches a concrete id."""
    return fnmatchcase(element_id, ref)


def screen_matches(pattern: str, screen_id: str | None) -> bool:
    return screen_id is not None and fnmatchcase(screen_id, pattern)


def _element(screen: ScreenSnapshot | None, element_id: str) -> Any:
    if screen is None:
        return None
    for el in screen.elements:
        if el.id == element_id:
            return el
    return None


def _visible(screen: ScreenSnapshot | None, element_id: str) -> bool:
    return _element(screen, element_id) is not None


def _label(screen: ScreenSnapshot | None, element_id: str) -> str | None:
    el = _element(screen, element_id)
    return el.label if el is not None else None


def read_amount(screen: ScreenSnapshot | None) -> int | None:
    """The digits shown in ``bank.review.amount`` (None if missing or unreadable)."""
    el = _element(screen, EL_REVIEW_AMOUNT)
    if el is None or not el.value:
        return None
    digits = el.value.replace(",", "").split(".")[0]
    return int(digits) if digits.isdigit() else None


# ---------------------------------------------------------------------------
# Session start
# ---------------------------------------------------------------------------


def plan_why(scoreboard: Scoreboard, kc: str, now: datetime) -> str | None:
    """One short English line naming the record behind a step's help level.

    PURE (``now`` is passed in) and derived only from the deterministic skill scoreboard, so it
    can never disagree with the level beside it and no LLM is involved (invariant 1). ``None``
    means "no record", which is what memory OFF always looks like, because the caller has already
    replaced the scoreboard with a fresh one.

    Display only: the Compare page puts it under a row where Amma and Nanna differ, so a judge
    can read *why* the same request produced two different plans.
    """
    st = scoreboard.kc(kc)
    # Slips are counted per (kc, element), so "5 Recents slips" sums the elements of this kc.
    slips = sum(stat.count for key, stat in scoreboard.slips.items() if key.partition("|")[0] == kc)
    if st.last_seen is None and not slips and not st.successes:
        return None
    bits: list[str] = []
    if slips:
        bits.append(f"slipped here {slips}x")
    else:
        # The contrast the Compare page is for: "Amma slipped here 5x" against "no slips here".
        bits.append("no slips here")
    if st.unprompted:
        bits.append(f"did it alone {st.unprompted}x")
    elif st.successes:
        bits.append(f"needed help {st.successes}x")
    if st.last_seen is not None:
        days = max(0, (now - st.last_seen).days)
        if days >= 2:
            bits.append(f"last seen {days} days ago")
    if not bits:
        return None
    return ", ".join(bits)[:120]


def start_session(
    task: TaskMap,
    *,
    session_id: str,
    elder_id: str,
    contact_id: str | None,
    payee_masked: str | None,
    amount: int | None,
    memory: MemoryMode,
    day: int,
    practice: bool,
    now: datetime,
    scoreboard: Scoreboard,
    chipbook: ChipBook,
    config: EngineConfig,
    trusted_person: str | None = None,
    elder_display: str | None = None,
) -> tuple[SessionState, list[Guidance], list[PlannedStep]]:
    """Plan levels from the frozen scoreboard and return the first step's point/warn.

    Memory OFF is enforced here too (not only by the runtime): a fresh scoreboard and no chips,
    so a bug upstream can never leak memory into an OFF session."""
    if "contact" in task.params and not contact_id:
        raise ValueError(f"task {task.task_id} needs a contact_id")
    if memory == "off":
        scoreboard = Scoreboard(elder_id=elder_id)
        chipbook = ChipBook.empty()
    else:
        scoreboard = scoreboard.copy()

    levels: list[int] = []
    effs: list[float] = []
    plan: list[PlannedStep] = []
    for step in task.steps:
        level, eff = step_level(scoreboard.kc(step.kc), now, risky=step.risky)
        eff = round(max(0.0, min(1.0, eff)), 4)
        levels.append(level)
        effs.append(eff)
        plan.append(
            PlannedStep(
                step_id=step.step_id,
                kc=step.kc,
                hint_level=level,
                effective=eff,
                why=plan_why(scoreboard, step.kc, now),
            )
        )

    state = SessionState(
        session_id=session_id,
        elder_id=elder_id,
        elder_display=elder_display or config.elder_display or elder_id.capitalize(),
        trusted_person=trusted_person or config.trusted_person,
        task=task,
        contact_id=contact_id,
        payee_masked=payee_masked,
        amount=amount,
        memory=memory,
        day=day,
        practice=practice,
        scoreboard=scoreboard,
        chipbook=chipbook,
        plan_levels=levels,
        plan_effective=effs,
        rung_offset=[0] * len(task.steps),
        step_flags=[StepFlags() for _ in task.steps],
    )
    result = EngineResult()
    result.items.extend(_enter_step(state, 0, None, config, result, advancing=True))
    _after_items(state, result.items)
    return state, result.items, plan


# ---------------------------------------------------------------------------
# Guidance builders
# ---------------------------------------------------------------------------


def _rung(state: SessionState, index: int) -> int:
    """The step's help level right now: plan level lowered by contingent extra help."""
    return max(L0, state.plan_levels[index] - state.rung_offset[index])


def _target(state: SessionState, step: Step) -> str | None:
    return fill_slots(step.target, state.contact_id) if step.target else None


def _allowed(state: SessionState, step: Step) -> list[str]:
    return [fill_slots(a, state.contact_id) for a in step.allowed]


def _soft_lock(step: Step, hint_level: int, config: EngineConfig) -> bool:
    return step.risky or (config.soft_lock_l0 and hint_level == L0)


def _chips(state: SessionState, step: Step) -> list[Chip]:
    """Own chips for the step's known slips that have one, then the community chip for its kc."""
    chips: list[Chip] = []
    for slip in step.known_slips:
        chip = state.chipbook.own.get((step.kc, fill_slots(slip.element, state.contact_id)))
        if chip is None:
            chip = state.chipbook.own.get((step.kc, slip.element))
        if chip is not None:
            chips.append(chip)
    community = state.chipbook.community.get(step.kc)
    if community is not None:
        chips.append(community)
    return chips


def _step_item(
    state: SessionState,
    config: EngineConfig,
    index: int,
    action: Action,
    line: str | None,
    target: str | None,
    *,
    hint_level: int,
    wait: int | None,
    variant: bool = True,
) -> Guidance:
    """A targeted item of a step (point / warn / correct / offer) with chips, soft lock, allowed."""
    step = state.task.steps[index]
    return config.lines.guidance(
        action,
        line,
        variant_for=state.contact_id if variant else None,
        hint_level=hint_level,
        wait_ms_before_hint=wait,
        target_element_id=target,
        soft_lock=_soft_lock(step, hint_level, config),
        allowed=_allowed(state, step),
        chips=_chips(state, step),
        step_id=step.step_id,
    )


def _plain(
    config: EngineConfig,
    action: Action,
    line: str | None,
    *,
    variant_for: str | None = None,
    hint_level: int = 0,
    step_id: str | None = None,
    **fields: Any,
) -> Guidance:
    """An item with no finger (rescue / praise / celebrate / stop / ask_family / confirm): wait 0."""
    return config.lines.guidance(
        action, line, variant_for=variant_for, hint_level=hint_level, wait_ms_before_hint=0,
        step_id=step_id, **fields,
    )


def _point(state: SessionState, config: EngineConfig, index: int) -> list[Guidance]:
    """The step's normal point at its current rung (L3 = silent: no line, wait None)."""
    step = state.task.steps[index]
    if step.kind == "secure":
        return [_blind(state, config, index)]
    if step.safety_check and not state.pay_allowed:
        return _gate_items(state, config, EngineResult(), log=False)
    rung = _rung(state, index)
    line = line_for(step, rung)
    return [_step_item(state, config, index, "point", line, _target(state, step),
                       hint_level=rung, wait=wait_for(rung) if line else None)]


def _repoint(state: SessionState, config: EngineConfig, index: int, line: str, target: str) -> Guidance:
    """A point that follows a rescue/correct or carries a fix/rescue line: voiced now, <= L1."""
    return _step_item(state, config, index, "point", line, target,
                      hint_level=min(_rung(state, index), L1), wait=0,
                      variant=line == state.task.steps[index].lines.L0)


def _blind(state: SessionState, config: EngineConfig, index: int) -> Guidance:
    step = state.task.steps[index]
    return config.lines.guidance(
        "blind", step.lines.L0, hint_level=_rung(state, index), wait_ms_before_hint=0,
        soft_lock=False, step_id=step.step_id,
    )


def _enter_step(
    state: SessionState,
    index: int,
    screen: ScreenSnapshot | None,
    config: EngineConfig,
    result: EngineResult,
    *,
    advancing: bool,
) -> list[Guidance]:
    """Make step ``index`` current and return what it starts with: warn (own evidence, only when
    advancing), point, blind (secure) or nothing + ``pending_check`` (safety_check)."""
    state.current = index
    step = state.task.steps[index]
    if step.kind == "secure":
        return [_blind(state, config, index)]
    if step.safety_check:
        return _start_review(state, screen, config, result)
    if advancing:
        for slip in step.known_slips:
            element = fill_slots(slip.element, state.contact_id)
            if state.scoreboard.slip_count(step.kc, element) >= 1:
                return [_step_item(state, config, index, "warn", slip.warn_line, _target(state, step),
                                   hint_level=_rung(state, index), wait=0)]
    return _point(state, config, index)


# ---------------------------------------------------------------------------
# review_pay: the safety gate
# ---------------------------------------------------------------------------


def _start_review(
    state: SessionState, screen: ScreenSnapshot | None, config: EngineConfig, result: EngineResult
) -> list[Guidance]:
    """review_pay became current: ask the runtime for a safety check (once per payee + amount);
    a re-entry with the same payee and amount reuses the cached gate (declined stays final)."""
    shown = read_amount(screen)
    candidates = [a for a in (shown, state.amount) if a is not None]
    check = PaymentCheck(
        payee_contact_id=state.contact_id or "new",
        payee_masked=state.payee_masked,
        amount=max(candidates) if candidates else None,
    )
    if state.gate is not None and state.gate_check == check:
        return _gate_items(state, config, result, log=True)
    state.gate = None
    state.gate_check = check
    state.pay_allowed = False
    state.approval_announced = False
    state.check_pending = True
    result.pending_check = check
    return []


def _approval_status(state: SessionState) -> str:
    """Declined / expired on the cached gate is final (invariant 8 spirit: no second chance for
    the same payee and amount); otherwise the runtime's current view wins."""
    cached = state.gate.approval_status if state.gate is not None else None
    if cached in ("declined", "expired"):
        return cached
    if state.approval is not None and state.approval.approval_status is not None:
        return state.approval.approval_status
    return cached or "pending"


def _gate_items(
    state: SessionState, config: EngineConfig, result: EngineResult, *, log: bool
) -> list[Guidance]:
    """The items for the current gate decision. ``log`` writes the approval lines/records."""
    gate = state.gate
    if gate is None:
        return []
    trusted = state.trusted_person
    index = state.current
    if gate.decision == "stop":
        return []  # a STOP is final and already shown (resolve_check); nothing more to say
    if gate.decision == "allow":
        state.pay_allowed = True
        return _point(state, config, index)
    status = _approval_status(state)
    if status in ("approved", "declined", "expired") and gate.approval_status != status:
        state.gate = gate = replace(gate, approval_status=status)  # type: ignore[arg-type]
    approval_id = (state.approval.approval_id if state.approval and state.approval.approval_id
                   else gate.approval_id)
    if status == "approved":
        if state.approval_announced:
            state.pay_allowed = True
            return _point(state, config, index)
        if log:
            _log_approval(state, result, approved=True)
        state.pay_allowed = True
        state.approval_announced = True
        return [
            _plain(config, "praise", LINE_APPROVED, variant_for=trusted, contact_id=trusted),
            *_point(state, config, index),
        ]
    if status in ("declined", "expired"):
        if log:
            _log_approval(state, result, approved=False)
        state.pay_allowed = False
        return [_plain(config, "ask_family", LINE_DECLINED, variant_for=trusted, contact_id=trusted,
                       approval_id=approval_id, chips=list(gate.chips))]
    return [_plain(config, "ask_family", LINE_ASK_FAMILY, variant_for=trusted, contact_id=trusted,
                   approval_id=approval_id, chips=list(gate.chips))]


def _log_approval(state: SessionState, result: EngineResult, *, approved: bool) -> None:
    key = "approved" if approved else "declined"
    if state.approval_logged == key:
        return
    state.approval_logged = key
    result.records.append(EngineRecord(kind="approval", step_id=state.task.steps[state.current].step_id))
    _add_line(state, ev.approval_text(approved), "approval")


def resolve_check(state: SessionState, gate: GateResult, *, now: datetime, config: EngineConfig) -> EngineResult:
    """The runtime's answer to ``pending_check``. stop -> final STOP (+ Stop Switch offer);
    needs_approval -> ask family (or the decision if already known); allow -> point at Pay."""
    del now  # pure: the gate already carries every time-dependent fact
    result = EngineResult()
    state.gate = gate
    state.check_pending = False
    if gate.decision == "stop":
        trusted = state.trusted_person
        result.items.append(_plain(config, "stop", gate.stop_line or LINE_STOP_DEFAULT, variant_for=trusted,
                                   contact_id=trusted, chips=list(gate.chips)))
        if config.stop_switch_enabled:
            result.items.append(_plain(config, "offer", LINE_STOP_SWITCH_OFFER, variant_for=trusted))
        state.stopped = True
        state.pay_allowed = False
        result.records.append(EngineRecord(kind="stop", step_id=state.task.steps[state.current].step_id,
                                           rules=tuple(gate.rules_fired)))
        _add_line(state, ev.stop_text(state.elder_display, stop_group(gate.rules_fired), gate.rules_fired), "stop")
    else:
        result.items.extend(_gate_items(state, config, result, log=True))
    _after_items(state, result.items)
    state.last_items = [*state.last_items, *result.items] if state.last_items else list(result.items)
    return result


# ---------------------------------------------------------------------------
# Event handling
# ---------------------------------------------------------------------------


def handle_event(state: SessionState, event: SessionEvent, *, now: datetime, config: EngineConfig) -> EngineResult:
    """One event -> the items to play (CONTRACTS 10.1-10.4). Never raises on odd input: an event
    the table does not cover returns no items."""
    del now  # levels were planned at start; records are timed by the runtime's clock
    if event.type == "helper" and event.helper in ("repeat", "slower"):
        return EngineResult(items=list(state.last_items))  # identical items: replay, never re-decide
    result = EngineResult()
    if state.done or state.stopped:
        return result

    if event.type == "helper":
        _helper(state, event, config, result)
    elif event.type == "hesitation":
        _hesitation(state, config, result)
    else:
        _screen_or_tap(state, event, config, result)
        if event.screen is not None:
            state.screen_id = event.screen.screen_id

    _after_items(state, result.items)
    if result.items or result.pending_check is not None:
        state.last_items = list(result.items)
    return result


def _helper(state: SessionState, event: SessionEvent, config: EngineConfig, result: EngineResult) -> None:
    step = state.step
    assert step is not None
    if event.helper == "call_family":
        return  # the frontend opens the call to the trusted person; nothing to say
    if event.helper == "take_me_back":
        if state.screen_id == SECURE_SCREEN or step.kind == "secure":
            return  # hidden on bank.pin
        if state.screen_id in MONEY_SCREENS or step.screen in MONEY_SCREENS:
            target = SCREEN_BANK_HOME  # cancels the payment in progress; never a payment action
        elif "*" not in step.screen:
            target = step.screen
        else:
            target = state.task.home_base_screen
        state.any_take_back = True
        state.flags().offered = True
        result.items.append(_plain(config, "confirm_intent", LINE_TAKE_ME_BACK, navigate_to=target))
        return
    if event.helper == "show_me":
        if step.kind == "secure":
            result.items.append(_blind(state, config, state.current))
            return
        if step.safety_check and not state.pay_allowed:
            result.items.extend(_gate_items(state, config, result, log=False))
            return
        rung = _rung(state, state.current)
        helpful = L1 if rung >= 2 else L0
        line = line_for(step, helpful)
        state.flags().offered = True
        state.any_accepted_offer = True
        result.records.append(EngineRecord(kind="hint", step_id=step.step_id, kc=step.kc,
                                           hint_level=helpful, t_ms=event.t_ms))
        result.items.append(_step_item(state, config, state.current, "point", line, _target(state, step),
                                       hint_level=helpful, wait=0))


def _hesitation(state: SessionState, config: EngineConfig, result: EngineResult) -> None:
    step = state.step
    assert step is not None
    # 8 s of quiet: any delayed hint has played by now
    hint = state.last_hint
    if hint and hint.step_index == state.current and hint.voiced and hint.action == "point" and hint.hint_level <= L1:
        state.any_low_line = True
    if step.kind == "secure":
        result.items.append(_blind(state, config, state.current))
        return
    if step.safety_check and not state.pay_allowed:
        result.items.extend(_gate_items(state, config, result, log=False))
        return
    state.flags().offered = True
    result.records.append(EngineRecord(kind="offer", step_id=step.step_id, kc=step.kc,
                                       hint_level=_rung(state, state.current)))
    result.items.append(_step_item(state, config, state.current, "offer", LINE_OFFER, _target(state, step),
                                   hint_level=_rung(state, state.current), wait=0, variant=False))


def _note_hint_shown(state: SessionState, event: SessionEvent) -> None:
    """Interpret ``hint_shown``: only a voiced hint of the current step counts (silent L3 never);
    a missing value means 'shown' only for an immediate (wait 0) hint."""
    hint = state.last_hint
    if hint is None or hint.step_index != state.current or not hint.voiced:
        return
    shown = event.hint_shown if event.hint_shown is not None else hint.wait_ms == 0
    if shown:
        state.flags().hint_shown = True
        if hint.action == "point" and hint.hint_level <= L1:
            state.any_low_line = True


def _person_of(element_id: str | None) -> str | None:
    if not element_id:
        return None
    m = _PERSON_RE.match(element_id)
    return m.group(1) if m else None


def _wrong_person(state: SessionState, event: SessionEvent) -> bool:
    """Row 8: a person who is not the session's contact (tapped, or shown on the after-screen)."""
    if not state.contact_id or "contact" not in state.task.params:
        return False
    person = _person_of(event.element_id)
    if person is not None and person != state.contact_id:
        return True
    screen = event.screen
    if screen is None:
        return False
    if screen.screen_id == SCREEN_CONTACT:
        label = _label(screen, EL_CONTACT_PHOTO)
        return label is not None and label != state.contact_id
    if screen.screen_id.startswith("call."):
        label = _label(screen, EL_CALL_PHOTO)
        return label is not None and label != state.contact_id
    return False


def _on_step_screen(state: SessionState, step: Step, screen: ScreenSnapshot) -> bool:
    """The screen is this step's start screen (phone.contact: only the session contact's page)."""
    if not screen_matches(step.screen, screen.screen_id):
        return False
    if screen.screen_id == SCREEN_CONTACT and state.contact_id:
        label = _label(screen, EL_CONTACT_PHOTO)
        return label is None or label == state.contact_id
    return True


def _later_step(state: SessionState, screen: ScreenSnapshot) -> int | None:
    """Row 4: the first later step starting on this screen, never skipping a risky step (a money
    step can't be skipped) and never past an uncleared safety gate."""
    for j in range(state.current + 1, len(state.task.steps)):
        if any(s.risky or s.safety_check for s in state.task.steps[state.current:j]):
            return None
        if _on_step_screen(state, state.task.steps[j], screen):
            return j
    return None


def _earlier_step(state: SessionState, screen: ScreenSnapshot) -> int | None:
    """Row 5: the nearest earlier step starting on this screen."""
    for j in range(state.current - 1, -1, -1):
        if _on_step_screen(state, state.task.steps[j], screen):
            return j
    return None


def _screen_or_tap(state: SessionState, event: SessionEvent, config: EngineConfig, result: EngineResult) -> None:
    step = state.step
    screen = event.screen
    assert step is not None and screen is not None
    prev = state.screen_id
    is_tap = event.type == "tap"
    element = event.element_id
    if is_tap:
        _note_hint_shown(state, event)

    # -- review_pay: the gate comes first --------------------------------------------------
    if step.safety_check and state.gate is not None and state.gate.decision == "needs_approval":
        status = _approval_status(state)
        if status == "approved" and not state.approval_announced:
            result.items.extend(_gate_items(state, config, result, log=True))
            return
        if status in ("declined", "expired"):
            result.items.extend(_gate_items(state, config, result, log=True))
            back = _earlier_step(state, screen) if not _on_step_screen(state, step, screen) else None
            if back is not None:
                state.current = back  # she left: re-entry re-uses the cached (declined) gate
            return
    if step.safety_check and not state.pay_allowed and is_tap and element == EL_PAY:
        # Pay is inert until allow / approved: never a success, never a target
        result.items.extend(_gate_items(state, config, result, log=False))
        return

    # -- enter_amount: amount check before row 1 -------------------------------------------
    if (step.step_id == "enter_amount" and state.amount is not None
            and screen.screen_id == SCREEN_REVIEW):
        shown = read_amount(screen)
        if shown is not None and shown != state.amount:
            _slip(state, result, ev.WRONG_AMOUNT_ELEMENT, ev.WRONG_AMOUNT_LABEL, event)
            state.flags().corrected = True
            state.any_correct = True
            result.items.append(_step_item(state, config, state.current, "correct", LINE_AMOUNT_MISMATCH,
                                           EL_REVIEW_CANCEL, hint_level=min(_rung(state, state.current), L1),
                                           wait=0, variant=False))
            return

    target = _target(state, step)

    # -- row 1: the target, landing on expect_screen (secure steps: the screen event) ------
    if (is_tap and target is not None and element == target and screen_matches(step.expect_screen, screen.screen_id)) or (
        not is_tap and step.kind == "secure" and screen_matches(step.expect_screen, screen.screen_id)
    ):
        _success(state, config, result, event, screen)
        return
    if not is_tap and screen_matches(state.task.goal_screen, screen.screen_id):
        _celebrate(state, config, result)
        return
    if is_tap and target is not None and element == target and screen.screen_id == prev:
        return  # the target did not react (e.g. a slow screen): wait for the next event

    # -- row 2: neutral taps ---------------------------------------------------------------
    allowed = _allowed(state, step)
    if is_tap and element and any(ref_matches(a, element) for a in allowed) and screen.screen_id == prev:
        return

    # -- row 3: a known slip of this step --------------------------------------------------
    if is_tap and element:
        for slip in step.known_slips:
            slip_el = fill_slots(slip.element, state.contact_id)
            if element != slip_el:
                continue
            _slip(state, result, slip_el, slip.label_en, event)
            if screen.screen_id == prev:
                state.flags().corrected = True
                state.any_correct = True
                result.items.append(_step_item(state, config, state.current, "correct",
                                               slip.correct_line or slip.fix_line, target,
                                               hint_level=min(_rung(state, state.current), L1), wait=0))
                return
            state.flags().rescued = True
            state.any_rescue = True
            result.items.append(_plain(config, "rescue", LINE_RESCUE_CALM, hint_level=min(_rung(state, state.current), L1),
                                       step_id=step.step_id))
            if target is not None and _visible(screen, target):
                result.items.append(_repoint(state, config, state.current, slip.fix_line, target))
            elif slip.recover_via == EL_END_CALL or (slip.recover_via is None and _visible(screen, EL_END_CALL)):
                result.items.append(_repoint(state, config, state.current, LINE_END_CALL, EL_END_CALL))
            else:
                result.items.append(_repoint(state, config, state.current, LINE_GO_BACK, EL_BACK))
            return

    # -- row 8 guard: a different person never counts as progress (checked before row 4) ---
    wrong_person = is_tap and _wrong_person(state, event)

    # -- rows 4 / 5: another step's start screen -------------------------------------------
    if not wrong_person and not _on_step_screen(state, step, screen):
        later = _later_step(state, screen)
        if later is not None:
            result.items.extend(_enter_step(state, later, screen, config, result, advancing=True))
            return
        earlier = _earlier_step(state, screen)
        if earlier is not None:
            result.items.extend(_enter_step(state, earlier, screen, config, result, advancing=False))
            return

    # -- rows 6 / 7: the current step's start screen ---------------------------------------
    if not wrong_person and _on_step_screen(state, step, screen):
        if prev != screen.screen_id or not is_tap:
            if prev != screen.screen_id:
                result.items.extend(_point(state, config, state.current))  # row 6: came back
            return
        state.flags().corrected = True
        state.any_correct = True
        result.records.append(EngineRecord(kind="hint", step_id=step.step_id, kc=step.kc,
                                           hint_level=_rung(state, state.current), t_ms=event.t_ms))
        if target is not None:
            result.items.append(_step_item(state, config, state.current, "correct",
                                           step.lines.correct or LINE_CORRECT, target,
                                           hint_level=min(_rung(state, state.current), L1), wait=0,
                                           variant=step.lines.correct is not None))
        return

    if not is_tap:
        return  # a screen event outside the table changes nothing

    # -- row 8: a different person ---------------------------------------------------------
    if wrong_person:
        _slip(state, result, ev.WRONG_PERSON_ELEMENT, ev.WRONG_PERSON_LABEL, event)
        state.flags().rescued = True
        state.any_rescue = True
        result.items.append(_plain(config, "rescue", LINE_WRONG_PERSON,
                                   hint_level=min(_rung(state, state.current), L1), step_id=step.step_id))
        if screen.screen_id.startswith("call.") or _visible(screen, EL_END_CALL):
            result.items.append(_repoint(state, config, state.current, LINE_END_CALL, EL_END_CALL))
        else:
            result.items.append(_repoint(state, config, state.current, LINE_GO_BACK, EL_BACK))
        return

    # -- row 9: lost -----------------------------------------------------------------------
    _lost(state, config, result, event, screen)


def _lost(
    state: SessionState, config: EngineConfig, result: EngineResult, event: SessionEvent, screen: ScreenSnapshot
) -> None:
    """Calm line, then point at the home base / end call / back: the line names that button."""
    step = state.task.steps[state.current]
    task = state.task
    if _visible(screen, task.home_base):
        line, target = task.rescue_line, task.home_base
    elif _visible(screen, EL_END_CALL):
        line, target = LINE_END_CALL, EL_END_CALL
    else:
        line, target = LINE_GO_BACK, EL_BACK
    hint_level = min(_rung(state, state.current), L1)
    state.flags().rescued = True
    state.any_rescue = True
    result.items.append(_plain(config, "rescue", LINE_RESCUE_CALM, hint_level=hint_level, step_id=step.step_id))
    result.items.append(_repoint(state, config, state.current, line, target))
    result.records.append(EngineRecord(kind="rescue", step_id=step.step_id, kc=step.kc,
                                       hint_level=hint_level, t_ms=event.t_ms))
    _add_line(state, ev.lost_text(state.elder_display, task.task_id, task.app, screen.screen_id,
                                  step.step_id, target, hint_level), "rescue", kc=step.kc,
              step_id=step.step_id, t_ms=event.t_ms)


def _slip(state: SessionState, result: EngineResult, element: str, label_en: str, event: SessionEvent) -> None:
    """Record a slip, raise this step's help one rung, and queue a provisional slip line."""
    step = state.task.steps[state.current]
    if _rung(state, state.current) > L0:
        state.rung_offset[state.current] += 1
    hint_level = min(_rung(state, state.current), L1)
    state.flags().slipped = True
    result.records.append(EngineRecord(kind="slip", step_id=step.step_id, kc=step.kc, element=element,
                                       hint_level=hint_level, t_ms=event.t_ms))
    index = _add_line(state, ev.slip_text(state.elder_display, state.task.task_id, state.task.app, label_en,
                                          step.step_id, hint_level, rescued_after_s=None),
                      "slip", kc=step.kc, step_id=step.step_id, t_ms=event.t_ms)
    if index is not None:
        state.pending_slips.append(PendingSlip(index, state.current, step.kc, label_en, hint_level, event.t_ms))


def _finalise_slips(state: SessionState, step_index: int | None, t_ms: int | None) -> None:
    """Rewrite pending slip lines: 'rescued after N s' (her next success) or 'not back on track'."""
    keep: list[PendingSlip] = []
    for p in state.pending_slips:
        if step_index is not None and p.step_index != step_index:
            keep.append(p)
            continue
        step = state.task.steps[p.step_index]
        if t_ms is not None:
            text = ev.slip_text(state.elder_display, state.task.task_id, state.task.app, p.label_en, step.step_id,
                                p.hint_level, rescued_after_s=max(0, round((t_ms - p.t_ms) / 1000)))
        else:
            text = ev.slip_text(state.elder_display, state.task.task_id, state.task.app, p.label_en, step.step_id,
                                p.hint_level, rescued_after_s=None, ended=True)
        old = state.lines[p.line_index]
        state.lines[p.line_index] = ev.make_line(text, "slip", kc=old.kc, step_id=old.step_id, t_ms=old.t_ms,
                                                 practice=state.practice)
    state.pending_slips = keep


def _add_line(
    state: SessionState, text: str, kind: str, *, kc: str | None = None, step_id: str | None = None, t_ms: int = 0
) -> int | None:
    """Queue an event line (memory OFF queues nothing: nothing may be retained)."""
    if state.memory == "off":
        return None
    state.lines.append(ev.make_line(text, kind, kc=kc, step_id=step_id, t_ms=t_ms, practice=state.practice))
    return len(state.lines) - 1


def _success(
    state: SessionState, config: EngineConfig, result: EngineResult, event: SessionEvent, screen: ScreenSnapshot
) -> None:
    """Row 1: record the success, praise if earned, then the next step or celebrate."""
    index = state.current
    step = state.task.steps[index]
    flags = state.flags(index)
    rung = _rung(state, index)
    helped = flags.corrected or flags.rescued or flags.offered or flags.slipped
    unprompted = not flags.hint_shown and not helped
    how = "alone" if unprompted else ("after help" if helped else "after a hint")
    result.records.append(EngineRecord(kind="success", step_id=step.step_id, kc=step.kc, unprompted=unprompted,
                                       hint_level=rung, t_ms=event.t_ms))
    _finalise_slips(state, index, event.t_ms)
    _add_line(state, ev.success_text(state.elder_display, state.task.task_id, state.task.app, step.step_id, how, rung),
              "success", kc=step.kc, step_id=step.step_id, t_ms=event.t_ms)
    praise_earned = rung <= L1 or flags.slipped or flags.rescued
    if step.step_id == "enter_amount" and state.amount is None:
        praise_earned = False  # no amount check, no amount praise
    if praise_earned and step.lines.praise:
        result.items.append(_plain(config, "praise", step.lines.praise, variant_for=state.contact_id,
                                   hint_level=rung, step_id=step.step_id))
    state.rung_offset[index] = max(0, state.rung_offset[index] - 1)

    if screen_matches(state.task.goal_screen, screen.screen_id) or index + 1 >= len(state.task.steps):
        if (state.task.task_id == "send_money" and not state.practice
                and screen_matches(state.task.goal_screen, screen.screen_id)):
            amount = (state.gate_check.amount if state.gate_check and state.gate_check.amount else state.amount)
            if amount:
                paid = state.gate_check.payee_contact_id if state.gate_check else state.contact_id
                result.records.append(EngineRecord(kind="payment", amount=amount, contact_id=paid,
                                                   t_ms=event.t_ms))
                _add_line(state, ev.payment_text(state.elder_display, amount, state.contact_id), "payment",
                          t_ms=event.t_ms)
        _celebrate(state, config, result)
        return
    result.items.extend(_enter_step(state, index + 1, screen, config, result, advancing=True))


def _celebrate(state: SessionState, config: EngineConfig, result: EngineResult) -> None:
    """celebrate_alone only with no correct, rescue, accepted offer or L0/L1 line (a warn is fine)."""
    alone = not (state.any_correct or state.any_rescue or state.any_accepted_offer
                 or state.any_low_line or state.any_take_back)
    result.items.append(_plain(config, "celebrate", LINE_CELEBRATE_ALONE if alone else LINE_CELEBRATE_WITH_HELP))
    state.done = True
    state.current = len(state.task.steps) - 1


def _after_items(state: SessionState, items: list[Guidance]) -> None:
    """Remember the last finger item of the current step; an immediate voiced L0/L1 point counts
    as 'a line was played' at once (a delayed one only once she saw it)."""
    for item in items:
        if item.action in ("point", "warn", "correct", "offer") and item.step_id is not None and not state.done:
            index = next((i for i, s in enumerate(state.task.steps) if s.step_id == item.step_id), state.current)
            state.last_hint = LastHint(index, item.action, item.line_id is not None, item.hint_level,
                                       item.wait_ms_before_hint)
            if item.action == "point" and item.line_id and item.wait_ms_before_hint == 0 and item.hint_level <= L1:
                state.any_low_line = True


# ---------------------------------------------------------------------------
# Progress and finish
# ---------------------------------------------------------------------------


def progress(state: SessionState) -> SessionProgress:
    total = len(state.task.steps)
    if state.done:
        return SessionProgress(step_id=None, step_index=total, total_steps=total, done=True)
    return SessionProgress(step_id=state.task.steps[state.current].step_id, step_index=state.current,
                           total_steps=total, done=False)


def finish(state: SessionState, outcome: SessionOutcome) -> list[EventLine]:
    """Finalise pending slip lines ('not back on track') and return the whole queue. Idempotent."""
    del outcome  # stop / approval lines were written when they happened
    _finalise_slips(state, None, None)
    return list(state.lines)


def is_clean_practice(state: SessionState) -> bool:
    """A practice run that counts towards 'ready': no slip on the risky money steps, no correct,
    no rescue (CONTRACTS 7 "Practice")."""
    if state.any_correct or state.any_rescue:
        return False
    return not any(
        flags.slipped for s, flags in zip(state.task.steps, state.step_flags, strict=True)
        if s.step_id in PRACTICE_CLEAN_STEPS
    )
