"""Session start / event / end around the pure engine (ARCHITECTURE 5, CONTRACTS 7, 9, 10).

* start: bank ids -> at most one recall per bank, in parallel (memory ON only) -> FROZEN copy of
  the live (elder, day) scoreboard -> chips -> engine plan. Memory OFF makes no gateway call at
  all: a fresh learner, no chips, ``source: off`` (Beat 5).
* event: the engine decides; the runtime only supplies the approval view, runs the safety
  pipeline when review_pay becomes current, and applies the records to the live scoreboard
  (memory ON). No recall and no reflect inside the tap loop.
* end: one retain per finished session to ``sahay-<elder>-live`` (never a demo bank); an
  abandoned session with no taps writes nothing and changes nothing (CONTRACTS 10.1).
"""

from __future__ import annotations

from app.contracts import (
    NEW_PAYEE_SLOT,
    Chip,
    GuidanceResponse,
    MemoryTrace,
    RecalledItem,
    SessionEndRequest,
    SessionEndResponse,
    SessionEvent,
    SessionStartRequest,
    SessionStartResponse,
)
from app.data import load_tasks
from app.engine import scoring, steps
from app.engine.learner import Scoreboard
from app.engine.levels import PRACTICE_READY_STREAK
from app.engine.types import ChipBook, GateResult, PaymentCheck
from app.memory.banks import live_bank_id
from app.memory.chips import build_chipbook
from app.memory.gateway import MEMORY_OFF_REASON
from app.runtime.core import new_id
from app.runtime.records import Conflict, Invalid, LiveSession, MemorySource, NotFound
from app.runtime.safety_flow import SafetyMixin
from app.safety.rules import payee_key

ABANDONED_REASON = "ended before any tap: nothing to remember"
PRACTICE_LINE = "practice_ready"


class SessionsMixin(SafetyMixin):
    # ------------------------------------------------------------------------------------------
    # start
    # ------------------------------------------------------------------------------------------

    def _validate_start(self, req: SessionStartRequest) -> None:
        settings = self.settings
        task = load_tasks().get(req.task_id)
        if task is None:
            raise NotFound(f"unknown task {req.task_id!r}")
        if req.task_id == "stop_switch" and not settings.feature_stop_switch:
            raise Conflict("the stop_switch task is switched off (FEATURE_STOP_SWITCH=0)")
        if req.practice and not settings.feature_practice:
            raise Conflict("practice mode is switched off (FEATURE_PRACTICE=0)")
        if "contact" in task.params:
            if not req.contact_id:
                raise Invalid(f"task {req.task_id} needs contact_id")
            if req.contact_id == NEW_PAYEE_SLOT:
                if req.task_id != "send_money":
                    raise Invalid("'new' (an unknown payee) is only valid for send_money")
            elif self.family.contact(req.contact_id) is None:
                raise NotFound(f"unknown contact {req.contact_id!r}")

    async def session_start(self, req: SessionStartRequest) -> SessionStartResponse:
        elder = self.elder_or_404(req.elder_id)
        self._validate_start(req)
        settings = self.settings
        task = load_tasks()[req.task_id]
        now = self.clock.at_day(req.day)
        # the id comes first: the recall is scoped to this session (no-feedback-loop guard)
        session_id = new_id("live")
        recalled: list[RecalledItem] = []
        calls = 0
        source: MemorySource = "off"
        if req.memory == "on":
            bundle = await self.gateway.task_start_recall(
                elder.elder_id, self.banks_for(elder.elder_id, req.day, "on"), task=task, now=now,
                session_id=session_id,
            )
            recalled, calls = list(bundle.items), bundle.calls
            source = "cache" if self.memory_source() == "cache" else bundle.source
            frozen = self.live_scoreboard(elder.elder_id, req.day).copy()
            chipbook = build_chipbook(
                task, frozen, recalled=recalled, now=now,
                newcomer=frozen.is_newcomer(task.task_id), community_enabled=settings.feature_community,
            )
        else:
            frozen = Scoreboard(elder_id=elder.elder_id)
            chipbook = ChipBook.empty()
        config = steps.EngineConfig(
            lines=self.lines(),
            soft_lock_l0=settings.feature_soft_lock_l0,
            stop_switch_enabled=settings.feature_stop_switch,
            elder_display=elder.display_en,
            trusted_person=elder.trusted_person,
        )
        state, items, plan = steps.start_session(
            task,
            session_id=session_id,
            elder_id=elder.elder_id,
            contact_id=req.contact_id,
            payee_masked=req.payee_masked,
            amount=req.amount,
            memory=req.memory,
            day=req.day,
            practice=req.practice,
            now=now,
            scoreboard=frozen,
            chipbook=chipbook,
            config=config,
        )
        self.sessions[session_id] = LiveSession(
            state=state, config=config, elder=elder, now=now, memory=req.memory, day=req.day, source=source
        )
        trace = self._trace(self.sessions[session_id], recalled=recalled, calls=calls)
        return SessionStartResponse(
            session_id=session_id,
            items=items,
            progress=steps.progress(state),
            memory_trace=trace,
            task_id=task.task_id,
            elder_id=elder.elder_id,
            sim_now=now,
            plan=plan,
        )

    def _trace(self, s: LiveSession, *, recalled: list[RecalledItem] | None = None, calls: int = 0) -> MemoryTrace:
        if s.memory == "off":
            return MemoryTrace(mode="off", source="off")
        return MemoryTrace(
            mode="on",
            recalled=list(recalled or []),
            retained=[ln.text for ln in s.state.lines],
            hindsight_calls=calls,
            source=s.source,
        )

    # ------------------------------------------------------------------------------------------
    # event
    # ------------------------------------------------------------------------------------------

    def _sync_approval(self, s: LiveSession) -> None:
        """The engine's approval view for the current gate (expired by wall clock first)."""
        gate = s.state.gate
        if gate is None or gate.decision != "needs_approval" or not gate.approval_id:
            return
        rec = self.approvals.get(gate.approval_id)
        if rec is None:
            return
        self.expire_if_due(rec)
        s.state.approval = GateResult(
            check_id=rec.check_id, decision="needs_approval", rules_fired=gate.rules_fired, chips=gate.chips,
            approval_id=rec.approval_id, approval_status=rec.status,
        )

    def _gate_payee_flagged(self, s: LiveSession) -> bool:
        """The session's cached gate (allow, or needs_approval in any status) is for a payee that
        a STOP flagged since. Invariant 8: that gate must become a STOP before anything else
        happens, even if the family already approved (race: Approve first, STOP afterwards)."""
        state = s.state
        gate, check = state.gate, state.gate_check
        if gate is None or check is None or gate.decision == "stop" or state.done or state.stopped:
            return False
        masked = check.payee_masked if check.payee_contact_id == NEW_PAYEE_SLOT else None
        return self.is_flagged(s.elder.elder_id, payee_key(s.elder.elder_id, check.payee_contact_id, masked))

    async def _run_gate(self, s: LiveSession, check: PaymentCheck) -> tuple[list, list]:
        """Run the safety pipeline for the engine's payment check and hand the answer back."""
        state = s.state
        outcome = await self.run_safety(
            elder=s.elder,
            kind="payment",
            payee_contact_id=check.payee_contact_id,
            payee_masked=check.payee_masked,
            amount=check.amount,
            message_text=None,
            thread_id=None,
            session_id=state.session_id,
            memory=s.memory,
            day=s.day,
            now=s.now,
            in_engine=True,  # resolve_check emits the stop record; apply_records counts it once
        )
        resolved = steps.resolve_check(state, outcome.gate, now=s.now, config=s.config)
        return list(resolved.items), list(resolved.records)

    async def session_event(self, event: SessionEvent) -> GuidanceResponse:
        s = self.session_or_404(event.session_id)
        state = s.state
        if event.type == "tap":
            s.tapped = True
        if self._gate_payee_flagged(s):
            # the STOP replaces this event: a tap on Pay after the STOP is never handled
            assert state.gate_check is not None
            items, records = await self._run_gate(s, state.gate_check)
            if s.memory == "on" and records:
                scoring.apply_records(self.live_scoreboard(s.elder.elder_id, s.day), records, now=s.now)
            return GuidanceResponse(
                session_id=state.session_id, items=items, progress=steps.progress(state), memory_trace=self._trace(s)
            )
        self._sync_approval(s)
        result = steps.handle_event(state, event, now=s.now, config=s.config)
        items = list(result.items)
        records = list(result.records)
        if result.pending_check is not None:
            gate_items, gate_records = await self._run_gate(s, result.pending_check)
            items.extend(gate_items)
            records.extend(gate_records)
        if s.memory == "on" and records:
            scoring.apply_records(self.live_scoreboard(s.elder.elder_id, s.day), records, now=s.now)
        return GuidanceResponse(
            session_id=state.session_id, items=items, progress=steps.progress(state), memory_trace=self._trace(s)
        )

    # ------------------------------------------------------------------------------------------
    # end
    # ------------------------------------------------------------------------------------------

    async def session_end(self, req: SessionEndRequest) -> SessionEndResponse:
        s = self.session_or_404(req.session_id)
        if s.end is not None:
            return s.end  # idempotent: a double end never retains or counts twice
        state = s.state
        lines = steps.finish(state, req.outcome)
        elder_id = s.elder.elder_id
        if req.outcome == "abandoned" and not s.tapped:
            s.end = SessionEndResponse(session_id=state.session_id, learned_today=[], retained_lines=0,
                                       bank_id=None, written=False, reason_not_written=ABANDONED_REASON)
            return s.end
        if s.memory == "off":
            s.end = SessionEndResponse(session_id=state.session_id, learned_today=[], retained_lines=0,
                                       bank_id=None, written=False, reason_not_written=MEMORY_OFF_REASON)
            return s.end
        live = self.live_scoreboard(elder_id, s.day)
        stat = scoring.close_session(live, state, req.outcome, now=s.now)
        retained = await self.gateway.retain_session(
            elder_id, live_bank_id(elder_id), lines, session_id=state.session_id, task=state.task.task_id,
            app=state.task.app, now=s.now, practice=state.practice, memory=s.memory,
        )
        nxt = None
        if (stat is not None and stat.streak >= PRACTICE_READY_STREAK and state.task.task_id == "send_money"
                and self.settings.feature_practice):
            trusted = s.elder.trusted_person
            chip = Chip(text=f"{stat.streak} practice runs in a row without a slip", source="own",
                        proof_count=stat.streak)
            nxt = self.lines().guidance("offer", PRACTICE_LINE, variant_for=trusted, contact_id=trusted,
                                        chips=[chip])
        s.end = SessionEndResponse(
            session_id=state.session_id,
            learned_today=list(retained.lines),
            retained_lines=len(retained.lines) if retained.written else 0,
            bank_id=retained.bank_id,
            written=retained.written,
            reason_not_written=retained.reason_not_written,
            next=nxt,
        )
        return s.end
