"""The replay simulator: simulated personas drive the REAL engine, day by day (BUILD_GUIDE M2).

Why: the demo banks (``sahay-amma-day12`` ...), their cached scoreboards, the Notebook pages and
the learning chart must all come from the same deterministic code the live app runs, not from
hand-written numbers. So every simulated session here:

* says its sentence through ``SpeechLadder([FakeSTT])`` and ``IntentLadder(FakeLLM)`` (never a
  real service, invariant 6), and checks the understood task / contact / amount;
* walks ``PhoneSim`` (the Python mirror of the browser phone) and sends the engine exactly the
  tap / screen events the browser would (``engine.steps``), running the safety rules at Pay;
* applies the engine's records with ``engine.scoring`` (memory ON), the same path as the runtime.

Randomness = one ``random.Random`` per (seed, elder, memory mode), seeded from a string (SHA-512
based, so independent of PYTHONHASHSEED): re-runs give byte-identical files.

Persona timing model (documented choice, see docs/DECISIONS.md lines returned by the replay):
items in one response play in order, each voiced item ``persona.item_s`` long; a hint (finger +
line) appears after the voiced items queued before it plus its ``wait_ms_before_hint``.
``hint_shown`` = her tap came at or after that moment. A ``warn`` is a caution about the slip,
not the step's hint: after a warn the hint moment follows the step level's wait (as in
DEMO_SCRIPT Beat 3, where every tap after the warn is sent with ``hint_shown: false``).

Outputs (``write_outputs``): ``data/state/sahay-<elder>-day<N>.json`` (Day N = state at the START
of Day N), ``data/notebook/<elder>/day_<n>.json`` and ``data/metrics/chart.json``.
``build_banks`` additionally retains every session through ``MemoryGateway.retain_session`` into
the demo banks (Hindsight) and snapshots the real mental models; it never runs in tests.
"""

from __future__ import annotations

import asyncio
import json
import random
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import Settings, SimClock, get_settings
from app.contracts import (
    ChartMetric,
    ChartPoint,
    ChartResponse,
    ChartSeries,
    Guidance,
    MemoryMode,
    NotebookDay,
    NotebookModel,
    ScreenSnapshot,
    SessionEvent,
    SessionOutcome,
)
from app.data import METRICS_DIR, NOTEBOOK_DIR, STATE_DIR, Elder, Family, load_family, load_safety_keywords, \
    load_scam_messages, load_task
from app.engine import events as ev
from app.engine import steps
from app.engine.learner import Scoreboard
from app.engine.levels import wait_for
from app.engine.scoring import apply_records, close_session
from app.engine.types import ChipBook, EngineRecord, EventLine, GateResult, PaymentCheck
from app.lines import LineBook
from app.llm import FakeLLM, IntentLadder
from app.memory.banks import COMMUNITY_BANK, DEMO_BANK_DAYS, demo_bank_for, demo_bank_id, family_bank_id, \
    live_bank_id
from app.memory.chips import build_chipbook
from app.memory.notebook import TEMPLATE_SOURCE, model_specs, save_snapshot, template_snapshot
from app.memory.scoreboard_store import save_scoreboard
from app.notify.telegram import FakeTelegram, Notifier
from app.safety import rules as safety_rules
from app.safety.templates import alert_text, own_safety_chips, rule_chips, stop_line
from app.sim.personas import WRONG_AMOUNT, Payment, Persona, load_persona
from app.sim.phone import PhoneSim
from app.speech import FakeSTT, SpeechLadder

DEFAULT_SEED = 7
REPLAY_ELDERS: tuple[str, ...] = ("amma", "nanna")
#: Notebook snapshot days per elder (Day n = the state at the START of Day n)
NOTEBOOK_DAYS: dict[str, tuple[int, ...]] = {"amma": (1, 3, 5, 8, 12, 21), "nanna": (1, 12)}
#: the elder whose sessions make the learning chart (the demo's main story)
CHART_ELDER = "amma"
#: a scam SMS check is retained as its own document with these task / app tags
SCAM_TASK = "safety_check"
SCAM_APP = "messages"
#: an event budget per session: a persona that needs more is stuck (a bug, never a silent loop)
MAX_EVENTS = 80
#: seconds she takes to type the PIN on the secure screen (Sahay never sees it)
PIN_SECONDS = 4.0

#: targeted items that carry a finger for a step
_HINT_ACTIONS = ("point", "warn", "correct", "offer")


class ReplayError(RuntimeError):
    """The persona could not finish a session the way the routine says (a bug, not a slip)."""


# ---------------------------------------------------------------------------
# Plan: which sessions happen when
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PlannedSession:
    session_id: str
    day: int
    hour: int
    #: video_call | send_money | scam_sms
    kind: str
    contact: str | None = None
    amount: int | None = None
    say: str | None = None
    mistake: str = "extra_zero"
    thread_id: str | None = None


def replay_session_id(elder_id: str, day: int, n: int) -> str:
    """CONTRACTS 9: ``replay-<elder>-d<day>-s<n>`` (deterministic, so re-runs never duplicate)."""
    return f"replay-{elder_id}-d{day}-s{n}"


def is_sunday(clock: SimClock, day: int) -> bool:
    return clock.date_of_day(day).weekday() == 6


def session_time(clock: SimClock, day: int, hour: int) -> datetime:
    return clock.at_day(day).replace(hour=hour, minute=0, second=0)


def plan_sessions(persona: Persona, clock: SimClock) -> list[PlannedSession]:
    """Every session of the persona's routine, in time order, with deterministic ids."""
    raw: list[tuple[int, int, int, dict[str, Any]]] = []  # (day, hour, order, fields)
    for day in range(1, persona.last_day + 1):
        if persona.is_away(day):
            continue
        vc = persona.video_call
        if vc:
            for hour in vc.sunday_hours if is_sunday(clock, day) else vc.weekday_hours:
                raw.append((day, hour, 0, {"kind": "video_call", "contact": vc.contact, "say": vc.say}))
        for p in persona.payments:
            if p.day == day:
                raw.append((day, p.hour, 1, {"kind": "send_money", "contact": p.contact, "amount": p.amount,
                                             "say": p.say, "mistake": p.mistake}))
        for s in persona.scam_sms:
            if s.day == day:
                raw.append((day, s.hour, 2, {"kind": "scam_sms", "thread_id": s.thread_id}))
    raw.sort(key=lambda r: (r[0], r[1], r[2]))
    out: list[PlannedSession] = []
    count: dict[int, int] = defaultdict(int)
    for day, hour, _order, fields in raw:
        count[day] += 1
        out.append(PlannedSession(session_id=replay_session_id(persona.elder_id, day, count[day]), day=day,
                                  hour=hour, **fields))
    return out


# ---------------------------------------------------------------------------
# Logs
# ---------------------------------------------------------------------------


@dataclass
class StepStat:
    """One step opportunity in one session (the chart's unit)."""

    step_id: str
    kc: str
    #: the step started with a spoken pre-warning
    warned: bool = False
    #: Sahay spoke a direction for this step (immediate line, warn, rescue/correct, or a delayed
    #: hint she waited for)
    spoken: bool = False
    slipped: bool = False
    #: right first time, no hint showing, no help
    unprompted: bool = False
    #: she had slipped on one of this step's known slips in an EARLIER session of this run
    slip_prone: bool = False
    completed: bool = False


@dataclass
class SessionLog:
    session_id: str
    elder_id: str
    day: int
    now: datetime
    kind: str
    task_id: str
    app: str
    memory: MemoryMode
    outcome: SessionOutcome
    steps: list[StepStat] = field(default_factory=list)
    plan_levels: list[int] = field(default_factory=list)
    wrong_taps: int = 0
    lines_played: int = 0
    stt_calls: int = 0
    llm_calls: int = 0
    hindsight_calls: int = 0
    #: English event lines (memory ON only), what --build-banks retains
    lines: list[EventLine] = field(default_factory=list)
    contact_id: str | None = None
    amount: int | None = None
    events: int = 0

    @property
    def api_calls(self) -> int:
        return self.lines_played + self.stt_calls + self.llm_calls + self.hindsight_calls


@dataclass
class RunResult:
    elder_id: str
    memory: MemoryMode
    seed: int
    sessions: list[SessionLog]
    #: day -> scoreboard at the START of that day (memory ON only; empty when OFF)
    boards: dict[int, Scoreboard]
    telegram: FakeTelegram
    llm_transcripts: list[str]


# ---------------------------------------------------------------------------
# The persona's own (simulated) learning: practice counts drive speed and slip odds
# ---------------------------------------------------------------------------


@dataclass
class PersonaMemory:
    successes: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    #: (kc, element) she has slipped on at least once in this run
    slipped: set[tuple[str, str]] = field(default_factory=set)

    def n(self, kc: str) -> int:
        return self.successes[kc]


def replay_settings(base: Settings | None = None) -> Settings:
    """The replay simulates the DEFAULT feature configuration (so a local .env flag never changes
    the committed files); only the clock start, keys and URL come from the real settings."""
    base = base or get_settings()
    return replace(Settings(), sim_start_date=base.sim_start_date, hindsight_api_key=base.hindsight_api_key,
                   hindsight_base_url=base.hindsight_base_url, fake_all=True)


def recall_banks(elder_id: str, day: int, family_id: str, settings: Settings) -> list[str]:
    """CONTRACTS 9 "Which banks per session" (memory ON): demo, live, family, community."""
    banks = [demo_bank_for(elder_id, day), live_bank_id(elder_id), family_bank_id(family_id)]
    if settings.feature_community:
        banks.append(COMMUNITY_BANK)
    return [b for b in banks if b]


# ---------------------------------------------------------------------------
# One task session
# ---------------------------------------------------------------------------


class _Session:
    """Drives one task session: persona decisions + PhoneSim + engine, with the timing model."""

    def __init__(self, *, ps: PlannedSession, persona: Persona, elder: Elder, family: Family, board: Scoreboard,
                 me: PersonaMemory, memory: MemoryMode, rng: random.Random, now: datetime,
                 settings: Settings, config: steps.EngineConfig, contact_id: str, amount: int | None) -> None:
        self.ps, self.persona, self.elder, self.family = ps, persona, elder, family
        self.board, self.me, self.memory, self.rng, self.now = board, me, memory, rng, now
        self.settings, self.config = settings, config
        self.contact_id, self.amount = contact_id, amount
        self.task = load_task(ps.kind)
        self.phone = PhoneSim(balance=48250)
        self.t_ms = 0
        self.events = 0
        self.checks = 0
        self.slipped_before = set(me.slipped)
        self.slip_rolled: set[int] = set()
        self.stats: dict[int, StepStat] = {}
        self.lines_played = 0
        self.wrong_taps = 0
        # hint clock of the current step
        self.offset_s: float | None = None
        self.elapsed_s = 0.0
        self.pending_line = False
        self.pointed: str | None = None
        self.helped_now = False
        # enter_amount
        self.typed_target: str | None = None
        self.state: steps.SessionState

    # -- engine plumbing -------------------------------------------------------------------
    def start(self) -> list[Guidance]:
        frozen = self.board if self.memory == "on" else Scoreboard(elder_id=self.elder.elder_id)
        chipbook = (
            build_chipbook(self.task, frozen, recalled=[], now=self.now, newcomer=frozen.is_newcomer(self.task.task_id),
                           community_enabled=self.settings.feature_community)
            if self.memory == "on" else ChipBook.empty()
        )
        self.state, items, plan = steps.start_session(
            self.task, session_id=self.ps.session_id, elder_id=self.elder.elder_id, contact_id=self.contact_id,
            payee_masked=None, amount=self.amount, memory=self.memory, day=self.ps.day, practice=False,
            now=self.now, scoreboard=frozen, chipbook=chipbook, config=self.config,
        )
        self.plan_levels = [p.hint_level for p in plan]
        self._receive(items, [])
        return items

    def _gate(self, check: PaymentCheck) -> GateResult:
        """The runtime's job at review_pay: the deterministic rules (no LLM, no attacker text)."""
        self.checks += 1
        contact = check.payee_contact_id
        key = safety_rules.payee_key(self.elder.elder_id, contact, check.payee_masked if contact == "new" else None)
        # R7 reads her history with this person, exactly as the runtime does (memory OFF: none)
        history = self.state.scoreboard.payee_stat(contact) if self.memory == "on" else None
        res = safety_rules.check(
            kind="payment", keywords=load_safety_keywords(), payee_contact_id=contact, payee_key=key,
            amount=check.amount, usual_max_payment=self.elder.usual_max_payment,
            approval_threshold=self.family.approval_threshold, trusted_payees=self.family.trusted_payees,
            payee_payment_count=history.count if history else 0,
            payee_max_paid=history.max_amount if history else 0,
        )
        chips = rule_chips(res.rules_fired)
        if self.memory == "on":
            chips += own_safety_chips(self.state.scoreboard, res.stop_group, now=self.now)
        return GateResult(
            check_id=f"{self.ps.session_id}-check{self.checks}", decision=res.decision,
            rules_fired=tuple(res.rules_fired), chips=tuple(chips),
            stop_line=stop_line(res.stop_group) if res.decision == "stop" else None,
            approval_id=f"{self.ps.session_id}-approval{self.checks}" if res.decision == "needs_approval" else None,
            approval_status="pending" if res.decision == "needs_approval" else None,
        )

    def _send(self, event: SessionEvent) -> None:
        self.events += 1
        if self.events > MAX_EVENTS:
            raise ReplayError(f"{self.ps.session_id}: more than {MAX_EVENTS} events (persona stuck on "
                              f"{self.phone.screen}, step {self.state.step and self.state.step.step_id})")
        result = steps.handle_event(self.state, event, now=self.now, config=self.config)
        items, records = list(result.items), list(result.records)
        if result.pending_check is not None:
            resolved = steps.resolve_check(self.state, self._gate(result.pending_check), now=self.now,
                                           config=self.config)
            items += resolved.items
            records += resolved.records
        self._receive(items, records)

    def _stat(self, index: int) -> StepStat:
        if index not in self.stats:
            step = self.task.steps[index]
            elements = [steps.fill_slots(s.element, self.contact_id) for s in step.known_slips]
            if step.kind == "input":
                elements.append(WRONG_AMOUNT)
            prone = any((step.kc, e) in self.slipped_before for e in elements)
            self.stats[index] = StepStat(step_id=step.step_id, kc=step.kc, slip_prone=prone)
        return self.stats[index]

    def _index_of(self, step_id: str | None) -> int | None:
        for i, s in enumerate(self.task.steps):
            if s.step_id == step_id:
                return i
        return None

    def _receive(self, items: list[Guidance], records: list[EngineRecord]) -> None:
        """Apply records (memory ON), update stats and the hint clock from a response."""
        if self.memory == "on":
            apply_records(self.board, records, now=self.now)
        for rec in records:
            idx = self._index_of(rec.step_id)
            if rec.kind == "success" and rec.kc:
                self.me.successes[rec.kc] += 1
                if idx is not None:
                    st = self._stat(idx)
                    st.completed = True
                    st.unprompted = rec.unprompted
            elif rec.kind == "slip" and rec.kc and rec.element:
                self.me.slipped.add((rec.kc, rec.element))
                self.wrong_taps += 1
                if idx is not None:
                    self._stat(idx).slipped = True
            elif rec.kind == "rescue":
                self.wrong_taps += 1

        current_id = None if self.state.done or self.state.stopped else self.task.steps[self.state.current].step_id
        self.helped_now = any(g.action in ("rescue", "correct") for g in items)
        hint_idx: int | None = None
        voiced_before = 0
        for i, g in enumerate(items):
            immediate = g.line_id is not None and (g.action != "point" or (g.wait_ms_before_hint or 0) == 0)
            if immediate:
                self.lines_played += 1
            idx = self._index_of(g.step_id)
            if idx is not None and g.line_id is not None and immediate and g.action != "praise":
                self._stat(idx).spoken = True
            if g.action == "warn" and idx is not None:
                self._stat(idx).warned = True
            if g.action in _HINT_ACTIONS and g.step_id == current_id and g.target_element_id:
                hint_idx, voiced_before = i, sum(1 for x in items[:i] if x.line_id is not None)
        if hint_idx is None:
            return  # e.g. a neutral digit tap: the current hint clock keeps running
        hint = items[hint_idx]
        self.pointed = hint.target_element_id
        if hint.action == "warn":
            wait = wait_for(hint.hint_level)
        elif hint.line_id is None:
            wait = None
        else:
            wait = hint.wait_ms_before_hint
        self.offset_s = None if wait is None else voiced_before * self.persona.item_s + wait / 1000.0
        self.elapsed_s = 0.0
        self.pending_line = hint.action == "point" and hint.line_id is not None and (hint.wait_ms_before_hint or 0) > 0
        self._stat(self.state.current)

    # -- persona actions -----------------------------------------------------------------
    def _tap(self, element_id: str, seconds: float) -> None:
        self.elapsed_s += seconds
        shown = self.offset_s is not None and self.elapsed_s >= self.offset_s
        if shown and self.pending_line:
            self.lines_played += 1
            self.pending_line = False
            self._stat(self.state.current).spoken = True
        self.t_ms += int(round(seconds * 1000))
        snap = self.phone.tap(element_id)
        self._send(SessionEvent(session_id=self.ps.session_id, type="tap", element_id=element_id, screen=snap,
                                hint_shown=shown, t_ms=self.t_ms))

    def _screen(self, snap: ScreenSnapshot, seconds: float) -> None:
        self.t_ms += int(round(seconds * 1000))
        self._send(SessionEvent(session_id=self.ps.session_id, type="screen", screen=snap, t_ms=self.t_ms))

    def _wrong_amount(self, amount: int) -> str:
        s = str(amount)
        if self.ps.mistake == "drop_digit" and len(s) > 1:
            return s[:-1]
        return (s + "0")[:7]

    def _input_step(self, step: Any) -> None:
        seconds = self.persona.tap_seconds(step.kc, self.me.n(step.kc))
        if self.phone.screen != "bank.amount":
            # e.g. the amount-mismatch correction points at Cancel on bank.review
            self._tap(self.pointed or "bank.review.cancel", seconds)
            return
        if self.typed_target is None:
            intended = str(self.amount)
            p = self.persona.slip_probability(step.kc, WRONG_AMOUNT, self.me.n(step.kc), warned=False)
            if p > 0 and self.rng.random() < p:
                intended = self._wrong_amount(self.amount or 0)
            self.typed_target = intended
        current = self.phone.params.get("amount") or ""
        if current == self.typed_target:
            self._tap(step.target, seconds)
        elif not self.typed_target.startswith(current):
            self._tap("bank.amount.key.del", self.persona.digit_s)
        else:
            self._tap(f"bank.amount.key.{self.typed_target[len(current)]}", self.persona.digit_s)

    def act(self) -> None:
        """One persona action on the current step."""
        step = self.state.step
        assert step is not None
        index = self.state.current
        if step.kind == "secure":
            snap = self.phone.enter_pin()  # she types it herself; no digit exists here
            self._screen(snap, PIN_SECONDS)
            return
        if step.kind == "input":
            if self.helped_now and self.phone.screen == "bank.review":
                self.typed_target = str(self.amount)  # Sahay showed the mismatch: she fixes it
            self._input_step(step)
            return
        seconds = self.persona.tap_seconds(step.kc, self.me.n(step.kc))
        target = steps.fill_slots(step.target or "", self.contact_id)
        visible = self.phone.visible_ids()
        if self.helped_now and self.pointed in visible:
            self._tap(self.pointed, seconds)  # she follows the finger after a rescue / correction
            return
        if index not in self.slip_rolled:
            self.slip_rolled.add(index)
            warned = self._stat(index).warned
            for slip in step.known_slips:
                element = steps.fill_slots(slip.element, self.contact_id)
                p = self.persona.slip_probability(step.kc, element, self.me.n(step.kc), warned=warned)
                if p > 0 and self.rng.random() < p and element in visible:
                    self._tap(element, seconds)
                    return
        choice = self.pointed if self.pointed in visible else target
        if choice not in visible:
            raise ReplayError(f"{self.ps.session_id}: {choice} is not on {self.phone.screen} at step {step.step_id}")
        self._tap(choice, seconds)

    def stopped_on_gate(self) -> bool:
        """A STOP or a pending/declined family approval: she cannot (and must not) pay."""
        step = self.state.step
        return bool(step and step.safety_check and self.state.gate is not None and not self.state.pay_allowed)


async def _understand(say: str, elder_id: str, settings: Settings, family: Family) -> tuple[Any, int, int, str]:
    """Her sentence through the fake speech + intent ladders (one fresh utterance per session)."""
    stt, llm = FakeSTT(), FakeLLM()
    transcript, _path = await SpeechLadder([stt]).transcribe(b"text:" + say.encode("utf-8"), "audio/webm")
    outcome = await IntentLadder(llm, settings, family).understand(transcript, elder_id)
    return outcome, len(stt.calls), len(llm.calls), transcript or ""


async def _run_task(ps: PlannedSession, *, persona: Persona, elder: Elder, family: Family, board: Scoreboard,
                    me: PersonaMemory, memory: MemoryMode, rng: random.Random, clock: SimClock,
                    settings: Settings, config: steps.EngineConfig, transcripts: list[str]) -> SessionLog:
    now = session_time(clock, ps.day, ps.hour)
    outcome_intent, stt_calls, llm_calls, transcript = await _understand(ps.say or "", elder.elder_id, settings,
                                                                        family)
    transcripts.append(transcript)
    if (outcome_intent.intent != ps.kind or outcome_intent.contact_id != ps.contact
            or (ps.kind == "send_money" and outcome_intent.amount != ps.amount)):
        raise ReplayError(f"{ps.session_id}: {ps.say!r} was understood as {outcome_intent}")
    s = _Session(ps=ps, persona=persona, elder=elder, family=family, board=board, me=me, memory=memory, rng=rng,
                 now=now, settings=settings, config=config, contact_id=outcome_intent.contact_id,
                 amount=outcome_intent.amount)
    s.start()
    while not s.state.done and not s.state.stopped and not s.stopped_on_gate():
        s.act()
    outcome: SessionOutcome = "completed" if s.state.done else "stopped"
    lines = steps.finish(s.state, outcome)
    if memory == "on":
        close_session(board, s.state, outcome, now=now)
    hindsight = len(recall_banks(elder.elder_id, ps.day, family.family_id, settings)) + 1 if memory == "on" else 0
    return SessionLog(
        session_id=ps.session_id, elder_id=elder.elder_id, day=ps.day, now=now, kind=ps.kind,
        task_id=s.task.task_id, app=s.task.app, memory=memory, outcome=outcome,
        steps=[s.stats[i] for i in sorted(s.stats) if s.task.steps[i].kind != "secure"],
        plan_levels=s.plan_levels, wrong_taps=s.wrong_taps, lines_played=s.lines_played, stt_calls=stt_calls,
        llm_calls=llm_calls, hindsight_calls=hindsight, lines=list(lines) if memory == "on" else [],
        contact_id=s.contact_id, amount=s.amount, events=s.events,
    )


async def _run_scam(ps: PlannedSession, *, elder: Elder, board: Scoreboard, clock: SimClock,
                    notifier: Notifier) -> SessionLog:
    """A scam SMS opened outside a session: the rules STOP it, her scoreboard counts it, family
    gets the alert through the (fake) notifier. The message text goes to the rules ONLY: never an
    LLM, never an event line, never the alert (invariant 3)."""
    now = session_time(clock, ps.day, ps.hour)
    scam = load_scam_messages()[ps.thread_id or ""]
    res = safety_rules.check(kind="message", keywords=load_safety_keywords(), message_text=scam.text)
    lines: list[EventLine] = []
    if res.decision == "stop":
        apply_records(board, [EngineRecord(kind="stop", rules=tuple(res.rules_fired))], now=now)
        lines.append(ev.make_line(ev.stop_text(elder.display_en, res.stop_group, res.rules_fired), "stop"))
        if elder.consent.tell_family:
            pronoun = "he" if elder.pronoun == "he" else "she"
            await notifier.send_alert(alert_text(elder.display_en, pronoun=pronoun))
    return SessionLog(session_id=ps.session_id, elder_id=elder.elder_id, day=ps.day, now=now, kind="scam_sms",
                      task_id=SCAM_TASK, app=SCAM_APP, memory="on",
                      outcome="stopped" if res.decision == "stop" else "completed", lines=lines)


async def run_persona(
    persona: Persona,
    *,
    memory: MemoryMode,
    seed: int = DEFAULT_SEED,
    clock: SimClock | None = None,
    settings: Settings | None = None,
    family: Family | None = None,
    notifier: FakeTelegram | None = None,
) -> RunResult:
    """Replay the persona's whole routine with memory ON (scoreboard learns) or OFF (a fresh
    learner every session). OFF skips the scam SMS: it has no memory effect and the alert is
    already counted in the ON run."""
    settings = settings or replay_settings()
    clock = clock or settings.clock
    family = family or load_family()
    elder = family.elder(persona.elder_id)
    notifier = notifier if notifier is not None else FakeTelegram()
    config = steps.EngineConfig(lines=LineBook.load(clips_enabled=False), soft_lock_l0=settings.feature_soft_lock_l0,
                                stop_switch_enabled=settings.feature_stop_switch, elder_display=elder.display_en,
                                trusted_person=elder.trusted_person)
    rng = random.Random(f"sahay-replay:{seed}:{persona.elder_id}:{memory}")
    board = Scoreboard(elder_id=persona.elder_id)
    me = PersonaMemory()
    by_day: dict[int, list[PlannedSession]] = defaultdict(list)
    for ps in plan_sessions(persona, clock):
        by_day[ps.day].append(ps)
    sessions: list[SessionLog] = []
    boards: dict[int, Scoreboard] = {}
    transcripts: list[str] = []
    for day in range(1, persona.last_day + 2):
        if memory == "on":
            boards[day] = board.copy()
        if day > persona.last_day:
            break
        for ps in by_day.get(day, []):
            if ps.kind == "scam_sms":
                if memory == "on":
                    sessions.append(await _run_scam(ps, elder=elder, board=board, clock=clock, notifier=notifier))
                continue
            sessions.append(await _run_task(ps, persona=persona, elder=elder, family=family, board=board, me=me,
                                            memory=memory, rng=rng, clock=clock, settings=settings, config=config,
                                            transcripts=transcripts))
    return RunResult(elder_id=persona.elder_id, memory=memory, seed=seed, sessions=sessions, boards=boards,
                     telegram=notifier, llm_transcripts=transcripts)


# ---------------------------------------------------------------------------
# Chart
# ---------------------------------------------------------------------------

_METRICS: tuple[tuple[str, str, str], ...] = (
    ("assistance_per_step", "Steps where Sahay had to speak a direction (Amma, simulated)", "share of steps"),
    ("wrong_taps", "Wrong taps per session (Amma, simulated)", "taps per session"),
    ("warning_hit_rate", "Usual-slip steps passed without slipping (warned only when memory is on; Amma, simulated)",
     "share of steps"),
    ("understood_first_time", "Steps done right first time, without help (Amma, simulated)", "share of steps"),
    ("retention_after_gap", "Help needed on the first session after days away (Amma, simulated)",
     "share of steps"),
    # A cost metric, not an outcome: it says what one session costs to run, so it is named that
    # way on the chart and never read as "memory made her better".
    ("api_calls_per_session", "Cost per session: voice lines + speech/intent + Hindsight calls (Amma, simulated)",
     "calls per session"),
)


def _ratio(num: int, den: int) -> float | None:
    return round(num / den, 4) if den else None


def _per_day(run: RunResult, fn: Callable[[list[SessionLog]], float | None]) -> list[ChartPoint]:
    by_day: dict[int, list[SessionLog]] = defaultdict(list)
    for s in run.sessions:
        if s.kind != "scam_sms":
            by_day[s.day].append(s)
    points = []
    for day in sorted(by_day):
        value = fn(by_day[day])
        if value is not None:
            points.append(ChartPoint(day=day, value=value))
    return points


def _steps(sessions: Iterable[SessionLog]) -> list[StepStat]:
    return [st for s in sessions for st in s.steps]


def metric_values(run: RunResult, metric_id: str, gap_days: Sequence[int] = ()) -> list[ChartPoint]:
    """Daily values of one metric for one run (days with no sessions have no point)."""
    if metric_id == "assistance_per_step":
        return _per_day(run, lambda ss: _ratio(sum(st.spoken for st in _steps(ss)), len(_steps(ss))))
    if metric_id == "wrong_taps":
        return _per_day(run, lambda ss: round(sum(s.wrong_taps for s in ss) / len(ss), 4))
    if metric_id == "warning_hit_rate":
        def hit(ss: list[SessionLog]) -> float | None:
            prone = [st for st in _steps(ss) if st.slip_prone]
            return _ratio(sum(not st.slipped for st in prone), len(prone))
        return _per_day(run, hit)
    if metric_id == "understood_first_time":
        return _per_day(run, lambda ss: _ratio(sum(st.unprompted for st in _steps(ss)), len(_steps(ss))))
    if metric_id == "retention_after_gap":
        def first(ss: list[SessionLog]) -> float | None:
            s = ss[0]
            return _ratio(sum(st.spoken for st in s.steps), len(s.steps)) if s.day in gap_days else None
        return _per_day(run, first)
    if metric_id == "api_calls_per_session":
        return _per_day(run, lambda ss: round(sum(s.api_calls for s in ss) / len(ss), 4))
    raise KeyError(metric_id)


def build_chart(on: RunResult, off: RunResult, persona: Persona) -> ChartResponse:
    """ChartResponse (simulated: true) for memory ON vs OFF. retention_after_gap only if the
    persona has days away."""
    gaps = persona.gap_return_days()
    metrics: list[ChartMetric] = []
    for metric_id, title, unit in _METRICS:
        if metric_id == "retention_after_gap" and not gaps:
            continue
        series = [ChartSeries(memory=run.memory, points=metric_values(run, metric_id, gaps)) for run in (on, off)]
        metrics.append(ChartMetric(metric_id=metric_id, title_en=title, unit=unit, series=series))
    return ChartResponse(simulated=True, seed=on.seed, metrics=metrics)


# ---------------------------------------------------------------------------
# Running everything + writing the files
# ---------------------------------------------------------------------------


@dataclass
class ReplayBundle:
    seed: int
    personas: dict[str, Persona]
    on: dict[str, RunResult]
    off: dict[str, RunResult]
    chart: ChartResponse


async def replay_all(
    elders: Sequence[str] = REPLAY_ELDERS,
    *,
    seed: int = DEFAULT_SEED,
    settings: Settings | None = None,
    personas: dict[str, Persona] | None = None,
) -> ReplayBundle:
    """Every elder with memory ON and OFF. Always includes the chart elder (the chart needs it)."""
    settings = settings or replay_settings()
    wanted = list(dict.fromkeys([*elders, CHART_ELDER]))
    personas = {e: (personas or {}).get(e) or load_persona(e) for e in wanted}
    on = {e: await run_persona(personas[e], memory="on", seed=seed, settings=settings) for e in wanted}
    off = {e: await run_persona(personas[e], memory="off", seed=seed, settings=settings) for e in wanted}
    chart = build_chart(on[CHART_ELDER], off[CHART_ELDER], personas[CHART_ELDER])
    return ReplayBundle(seed=seed, personas=personas, on=on, off=off, chart=chart)


def state_bank_days(elder_id: str) -> tuple[int, ...]:
    return DEMO_BANK_DAYS.get(elder_id, ())


def write_scoreboards(bundle: ReplayBundle, state_dir: Path = STATE_DIR) -> list[Path]:
    """data/state/sahay-<elder>-day<N>.json for every demo bank (Day N = start of Day N)."""
    paths: list[Path] = []
    for elder_id, run in bundle.on.items():
        for day in state_bank_days(elder_id):
            board = run.boards.get(day)
            if board is None:
                raise ReplayError(f"{elder_id}: the persona stops before Day {day}; raise last_day")
            paths.append(save_scoreboard(demo_bank_id(elder_id, day), board, state_dir))
    return paths


def write_template_notebooks(bundle: ReplayBundle, clock: SimClock, notebook_dir: Path = NOTEBOOK_DIR) -> list[Path]:
    paths: list[Path] = []
    for elder_id, run in bundle.on.items():
        for day in NOTEBOOK_DAYS.get(elder_id, ()):
            board = run.boards.get(day)
            if board is None:
                continue
            paths.append(save_snapshot(elder_id, template_snapshot(elder_id, board, day=day, clock=clock),
                                       notebook_dir=notebook_dir))
    return paths


def write_chart(chart: ChartResponse, metrics_dir: Path = METRICS_DIR) -> Path:
    path = metrics_dir / "chart.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(chart.model_dump(mode="json"), indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return path


def write_outputs(bundle: ReplayBundle, clock: SimClock, *, state_dir: Path = STATE_DIR,
                  notebook_dir: Path = NOTEBOOK_DIR, metrics_dir: Path = METRICS_DIR,
                  notebooks: bool = True) -> list[Path]:
    """The dry-run files. ``notebooks=False`` when --build-banks writes real mental-model pages."""
    paths = write_scoreboards(bundle, state_dir)
    if notebooks:
        paths += write_template_notebooks(bundle, clock, notebook_dir)
    paths.append(write_chart(bundle.chart, metrics_dir))
    return paths


# ---------------------------------------------------------------------------
# --build-banks: the plan (pure, tested) and the Hindsight run (never in tests)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BankWrite:
    session_id: str
    day: int
    task: str
    app: str
    now: datetime
    banks: tuple[str, ...]
    lines: tuple[EventLine, ...]


def bank_plan(elder_id: str, sessions: Sequence[SessionLog], *, max_day: int | None = None) -> list[BankWrite]:
    """Which demo banks each memory-ON session goes into: a session of day d goes into every demo
    bank of that elder with N > d (Day N bank = sessions of days 1..N-1)."""
    out: list[BankWrite] = []
    for s in sessions:
        if s.memory != "on" or not s.lines or (max_day is not None and s.day > max_day):
            continue
        banks = tuple(demo_bank_id(elder_id, n) for n in state_bank_days(elder_id) if n > s.day)
        if banks:
            out.append(BankWrite(s.session_id, s.day, s.task_id, s.app, s.now, banks, tuple(s.lines)))
    return out


def _field(obj: Any, name: str) -> Any:
    return obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)


def based_on_labels(model: Any, model_id: str, limit: int = 12) -> list[str]:
    """``reflect_response.based_on`` facts as short strings (ids or text); a fallback label if the
    response carries none (the field names inside each fact are not documented)."""
    reflect = _field(model, "reflect_response") or {}
    raw = _field(reflect, "based_on")
    if isinstance(raw, dict):
        raw = next((v for v in raw.values() if isinstance(v, list)), [])
    out: list[str] = []
    for fact in raw or []:
        text = _field(fact, "text") or _field(fact, "content") or _field(fact, "id")
        if isinstance(fact, str):
            text = fact
        if text:
            out.append(str(text)[:200])
        if len(out) >= limit:
            break
    return out or [f"Hindsight mental model {model_id}"]


Reporter = Callable[[str], None]
_TERMINAL = ("completed", "failed", "cancelled")
_MAX_POLL_ERRORS = 3


async def _wait_consolidation(client: Any, bank_id: str, *, poll_s: float, timeout_s: float) -> bool:
    """Poll the bank's consolidation operations until none is pending or processing.

    A failing poll is never fatal. Consolidation runs on Hindsight's side whether or not we can
    watch it, and the caller already falls back to the scoreboard template when this returns
    ``False`` -- so a dropped connection must cost one Notebook page, not the whole bank build
    (which would also throw away every retain still queued behind it). Mirrors the guard in
    ``snapshot_mental_models`` below. After ``_MAX_POLL_ERRORS`` polls in a row fail we give up
    early rather than burn the full timeout against an endpoint that is plainly unreachable.
    """
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout_s
    errors = 0
    while loop.time() < deadline:
        try:
            busy = False
            for status in ("pending", "processing"):
                res = await client.operations.list_operations(bank_id, status=status, type="consolidation",
                                                              limit=5)
                busy = busy or bool(_field(res, "operations"))
        except Exception:  # noqa: BLE001 - see the docstring: report via the caller, never crash
            errors += 1
            if errors >= _MAX_POLL_ERRORS:
                return False
            await asyncio.sleep(poll_s)
            continue
        errors = 0
        if not busy:
            return True
        await asyncio.sleep(poll_s)
    return False


async def _wait_operation(client: Any, bank_id: str, operation_id: str | None, *, poll_s: float,
                          timeout_s: float) -> bool:
    if not operation_id:
        return True
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout_s
    while loop.time() < deadline:
        st = await client.operations.get_operation_status(bank_id, operation_id)
        if _field(st, "status") in _TERMINAL:
            return _field(st, "status") == "completed"
        await asyncio.sleep(poll_s)
    return False


async def snapshot_mental_models(client: Any, bank_id: str, elder_id: str, elder_display: str, *, day: int,
                                 clock: SimClock, fallback: NotebookDay, report: Reporter, poll_s: float,
                                 timeout_s: float) -> NotebookDay:
    """Refresh the 4 Notebook models on ``bank_id`` and keep their content as the Day ``day`` page
    (Hindsight's own history has wall-clock dates, so we save our own per simulated day)."""
    templates = {m.name: m for m in fallback.models}
    models: list[NotebookModel] = []
    for model_id, title in model_specs(elder_id, elder_display):
        try:
            op = await client.arefresh_mental_model(bank_id, model_id)
            await _wait_operation(client, bank_id, _field(op, "operation_id"), poll_s=poll_s, timeout_s=timeout_s)
            got = await client.aget_mental_model(bank_id, model_id, detail="full")
            content = (_field(got, "content") or "").strip()
        except Exception as exc:  # noqa: BLE001 - report and fall back, never crash the build
            report(f"WARN {bank_id}/{model_id}: {type(exc).__name__}; using the scoreboard template for Day {day}")
            models.append(templates[model_id])
            continue
        if not content:
            report(f"INFO {bank_id}/{model_id}: empty on Day {day}; using the scoreboard template")
            models.append(templates[model_id])
            continue
        models.append(NotebookModel(name=model_id, title_en=title, content=content,
                                    based_on=based_on_labels(got, model_id)))
    return NotebookDay(day=day, sim_date=clock.date_of_day(day), models=models)


async def build_banks(
    bundle: ReplayBundle,
    elders: Sequence[str],
    *,
    settings: Settings,
    clock: SimClock,
    max_day: int | None = None,
    notebook_dir: Path = NOTEBOOK_DIR,
    report: Reporter = print,
    poll_s: float = 3.0,
    timeout_s: float = 600.0,
    adapter_factory: Callable[[Settings], Any] | None = None,
) -> int:
    """Retain every replay session into its demo banks (backdated, ``document_id=session-<id>``,
    idempotent) and snapshot the real mental models per Notebook day. Returns the failure count.
    Needs HINDSIGHT_API_KEY; ``allow_demo_bank_writes`` is set for THIS gateway only."""
    from app.memory.gateway import MemoryGateway
    from app.memory.hindsight_adapter import HindsightAdapter

    if not settings.hindsight_api_key:
        raise ReplayError("--build-banks needs HINDSIGHT_API_KEY")
    writer_settings = replace(settings, allow_demo_bank_writes=True, fake_all=False)
    adapter = (adapter_factory or HindsightAdapter.from_settings)(writer_settings)
    gateway = MemoryGateway(adapter, writer_settings)
    client = adapter.client
    family = load_family()
    failures = 0
    try:
        for elder_id in elders:
            elder = family.elder(elder_id)
            run = bundle.on[elder_id]
            writes = bank_plan(elder_id, run.sessions, max_day=max_day)
            notebook_bank = demo_bank_id(elder_id, max(state_bank_days(elder_id)))
            snap_days = [d for d in NOTEBOOK_DAYS.get(elder_id, ()) if max_day is None or d <= max_day + 1]
            pending = list(writes)
            for snap_day in snap_days:
                while pending and pending[0].day < snap_day:
                    w = pending.pop(0)
                    for bank in w.banks:
                        out = await gateway.retain_session(elder_id, bank, list(w.lines), session_id=w.session_id,
                                                           task=w.task, app=w.app, now=w.now)
                        if out.written:
                            report(f"PASS {bank}: {out.document_id} ({len(out.lines)} lines, Day {w.day})")
                        else:
                            failures += 1
                            report(f"FAIL {bank}: session-{w.session_id} not written ({out.reason_not_written})")
                if not await _wait_consolidation(client, notebook_bank, poll_s=poll_s, timeout_s=timeout_s):
                    report(f"WARN {notebook_bank}: consolidation still running after {timeout_s:.0f} s")
                board = run.boards.get(snap_day) or Scoreboard(elder_id=elder_id)
                fallback = template_snapshot(elder_id, board, day=snap_day, clock=clock)
                page = await snapshot_mental_models(client, notebook_bank, elder_id, elder.display_en, day=snap_day,
                                                    clock=clock, fallback=fallback, report=report, poll_s=poll_s,
                                                    timeout_s=timeout_s)
                path = save_snapshot(elder_id, page, notebook_dir=notebook_dir)
                report(f"PASS Notebook Day {snap_day} for {elder_id}: {path.name}")
            for w in pending:  # sessions after the last Notebook day
                for bank in w.banks:
                    out = await gateway.retain_session(elder_id, bank, list(w.lines), session_id=w.session_id,
                                                       task=w.task, app=w.app, now=w.now)
                    failures += 0 if out.written else 1
    finally:
        close = getattr(adapter, "aclose", None)
        if close is not None:
            res = close()
            if isinstance(res, Awaitable):
                await res
    return failures


def is_template_page(day: NotebookDay) -> bool:
    return all(m.based_on == [TEMPLATE_SOURCE] for m in day.models)
