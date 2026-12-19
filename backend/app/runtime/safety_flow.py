"""The safety pipeline shared by the engine's review_pay gate and POST /safety/check, plus the
family approvals (CONTRACTS 7, 11; DEMO_SCRIPT Beats 7 and 7b).

Why one pipeline: a pay link opened from a scam SMS, a direct /safety/check and the engine's gate
must reach the same decision, the same chips and the same registries, or a STOP could be undone
by taking another path (invariant 8).

Attacker text (invariant 3): ``message_text`` reaches ``rules.evaluate`` and nothing else. It is
not stored in any record, never logged, never part of a recall query, and never sent to Telegram
or memory. Alerts, approval messages and memory lines are templates filled with our own values.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Literal

from app.contracts import (
    NEW_PAYEE_SLOT,
    Alert,
    ApprovalStatus,
    Chip,
    Guidance,
    MemoryMode,
    MemoryTrace,
    RecalledItem,
    SafetyCheckRequest,
    SafetyCheckResponse,
    SafetyKind,
)
from app.data import Elder, load_safety_keywords, load_scam_messages
from app.engine.events import make_line, stop_text
from app.engine.learner import Scoreboard, apply_stop
from app.engine.types import GateResult
from app.memory.banks import live_bank_id
from app.runtime.core import RuntimeBase, new_id
from app.runtime.records import ApprovalRecord, CheckRecord, Conflict, Invalid, NotFound
from app.safety.rules import SafetyInput, evaluate, payee_key
from app.safety.templates import (
    STOP_GROUP_LABEL,
    alert_text,
    approval_text,
    own_safety_chips,
    person_amount_chip,
    rule_chips,
    stop_line,
)

log = logging.getLogger("sahay.runtime.safety")

LINE_ASK_FAMILY = "approval_ask_family"
LINE_WAITING = "approval_waiting"
LINE_APPROVED = "approval_approved"
LINE_DECLINED = "approval_declined"
FINAL_STATUSES = frozenset({"declined", "expired"})
#: notifier status for an approval that a later STOP cancelled (the record itself says declined)
STOPPED_STATUS = "stopped"


@dataclass
class SafetyOutcome:
    record: CheckRecord
    gate: GateResult
    guidance: Guidance | None
    alert_sent: bool
    #: event lines written outside a session (shown in the Memory panel)
    retained: list[str] = field(default_factory=list)


def _pronoun(elder: Elder) -> Literal["she", "he"]:
    return "he" if elder.pronoun == "he" else "she"


def stop_summary(display: str, group: str | None) -> str:
    """'Amma stopped a fake-police message' (dashboard alert; never words from the message)."""
    label = STOP_GROUP_LABEL.get(group or "")
    if label:
        return f"{display} stopped a {label}"
    return f"{display} stopped a payment to a payee flagged in an earlier STOP"


class SafetyMixin(RuntimeBase):
    # ------------------------------------------------------------------------------------------
    # The pipeline
    # ------------------------------------------------------------------------------------------

    async def run_safety(
        self,
        *,
        elder: Elder,
        kind: SafetyKind,
        payee_contact_id: str | None,
        payee_masked: str | None,
        amount: int | None,
        message_text: str | None,
        thread_id: str | None,
        session_id: str | None,
        memory: MemoryMode,
        day: int,
        now: datetime,
        in_engine: bool,
    ) -> SafetyOutcome:
        """Rules -> chips -> registries -> alert / approval. ``in_engine``: the engine records the
        STOP itself (resolve_check -> apply_records), so the pipeline must not count it again."""
        elder_id = elder.elder_id
        family = self.family
        key = None
        if kind == "payment":
            masked_for_key = payee_masked if payee_contact_id == NEW_PAYEE_SLOT else None
            key = payee_key(elder_id, payee_contact_id, masked_for_key)
            # a payment from a thread that already STOPPED is a STOP (one scam = one STOP)
            if thread_id is not None and thread_id in self.stop_threads.get(elder_id, set()):
                self._flag_payee(elder_id, key)
        live = self.live_scoreboard(elder_id, day) if memory == "on" else None
        # R7 reads her history with THIS person; memory OFF = a fresh learner = no history
        history = live.payee_stat(payee_contact_id) if live is not None and kind == "payment" else None
        result = evaluate(
            SafetyInput(
                kind=kind,
                payee_contact_id=payee_contact_id,
                payee_key=key,
                amount=amount,
                message_text=_rules_text(message_text, thread_id),
                usual_max_payment=elder.usual_max_payment,
                approval_threshold=family.approval_threshold,
                payee_payment_count=history.count if history else 0,
                payee_max_paid=history.max_amount if history else 0,
                trusted_payees=family.trusted_payees,
                approved_payee_keys=frozenset(self.approved_payees.get(elder_id, ())),
                stop_flagged_payee_keys=frozenset(self.stop_flagged.get(elder_id, ())),
            ),
            load_safety_keywords(),
        )
        check_id = new_id("chk", 6)
        scope = session_id or thread_id or check_id
        trusted = elder.trusted_person
        lines = self.lines()
        guidance: Guidance | None = None
        alert_sent = False
        retained: list[str] = []
        approval: ApprovalRecord | None = None
        chips: list[Chip] = []

        if result.is_stop:
            chips, alert_sent, retained = self._on_stop(
                elder, result.rules_fired, result.stop_group, key=key, thread_id=thread_id, scope=scope, live=live,
                session_id=session_id, memory=memory, now=now, in_engine=in_engine,
            )
            guidance = lines.guidance("stop", stop_line(result.stop_group), variant_for=trusted,
                                      contact_id=trusted, chips=chips)
        elif result.decision == "needs_approval":
            person = None
            if "R7" in result.rules_fired:
                contact = self.family.contact(payee_contact_id) if payee_contact_id else None
                person = person_amount_chip(live, payee_contact_id, contact.name_en if contact else "this person",
                                            amount)
            # R7: her history with this person says more than "never sent more than ₹2,000"
            own = [person] if person is not None else own_safety_chips(live, None, now=now)
            chips = rule_chips(result.rules_fired) + own
            approval = self._approval_for(
                elder, check_id=check_id, scope=session_id or thread_id or "", key=key, amount=amount,
                payee_contact_id=payee_contact_id, payee_masked=payee_masked, chips=chips,
                session_id=session_id, memory=memory, day=day,
            )
            guidance = self._approval_guidance(approval, elder)
            if guidance.action == "ask_family":
                guidance = guidance.model_copy(update={"chips": chips})

        record = CheckRecord(
            check_id=check_id,
            elder_id=elder_id,
            kind=kind,
            decision=result.decision,
            rules_fired=tuple(result.rules_fired),
            stop_group=result.stop_group,
            session_id=session_id,
            thread_id=thread_id,
            payee_contact_id=payee_contact_id,
            payee_key=key,
            payee_masked=payee_masked,
            amount=amount,
            chips=tuple(chips),
            memory=memory,
            day=day,
            approval_id=approval.approval_id if approval else None,
        )
        self.checks[check_id] = record
        status = approval.status if approval and approval.status != "pending" else None
        gate = GateResult(
            check_id=check_id,
            decision=result.decision,
            rules_fired=tuple(result.rules_fired),
            chips=tuple(chips),
            stop_line=stop_line(result.stop_group) if result.is_stop else None,
            approval_id=record.approval_id,
            approval_status=status,  # type: ignore[arg-type]
        )
        return SafetyOutcome(record=record, gate=gate, guidance=guidance, alert_sent=alert_sent, retained=retained)

    def _on_stop(
        self,
        elder: Elder,
        rules: tuple[str, ...],
        group: str | None,
        *,
        key: str | None,
        thread_id: str | None,
        scope: str,
        live: Scoreboard | None,
        session_id: str | None,
        memory: MemoryMode,
        now: datetime,
        in_engine: bool,
    ) -> tuple[list[Chip], bool, list[str]]:
        """A STOP: flag the payee (and, for a thread, that thread and the payee of its pay link),
        count it once per scam (scope), alert family once per scope with consent, and remember one
        de-identified line outside a session."""
        elder_id = elder.elder_id
        scope_key = (elder_id, scope)
        first = scope_key not in self.stop_scopes
        if first:
            # chips from the scoreboard BEFORE this STOP is counted ("second", not "third")
            self.stop_scopes[scope_key] = own_safety_chips(live, group, now=now) if live is not None else []
        chips = rule_chips(rules) + list(self.stop_scopes[scope_key])
        if key:
            self._flag_payee(elder_id, key)
        if thread_id is not None:
            # invariant 8: a message STOP also flags the pay link that came with that message, so
            # its payee can never reach Approve/Decline by another path (session, direct check)
            self.stop_threads.setdefault(elder_id, set()).add(thread_id)
            msg = load_scam_messages().get(thread_id)
            if msg is not None and msg.paylink_payee_masked:
                self._flag_payee(elder_id, payee_key(elder_id, NEW_PAYEE_SLOT, msg.paylink_payee_masked))
        retained: list[str] = []
        if first:
            if live is not None and not in_engine:
                apply_stop(live, rules, now=now)
            self.alerts.setdefault(elder_id, []).append(
                Alert(id=new_id("alert", 6), kind="stop", at=now,
                      summary_en=stop_summary(elder.display_en, group), chips=chips)
            )
            if session_id is None and memory == "on":
                line = make_line(stop_text(elder.display_en, group, rules), "stop")
                retained.append(line.text)
                self.spawn(
                    self.gateway.retain_session(
                        elder_id, live_bank_id(elder_id), [line], session_id=new_id("stop", 6),
                        task="send_money", app="messages", now=now, memory=memory,
                    ),
                    "retain-stop",
                )
        alert_sent = False
        consent = self.consent_for(elder)
        # alert_sent is claimed only when a notifier can actually send (Telegram off = no token)
        if consent.tell_family and self.notifier.enabled and scope_key not in self.alerted:
            self.alerted.add(scope_key)
            self.spawn(self.notifier.send_alert(alert_text(elder.display_en, pronoun=_pronoun(elder))), "stop-alert")
            alert_sent = True
        return chips, alert_sent, retained

    def _flag_payee(self, elder_id: str, key: str) -> None:
        """Add ``key`` to the STOP-flagged registry and revoke every approval for it, pending OR
        already approved (invariant 8: a STOP is final, even when the family tapped Approve before
        the STOP arrived). The Telegram message is closed as cancelled by a STOP."""
        self.stop_flagged.setdefault(elder_id, set()).add(key)
        self.approved_payees.get(elder_id, set()).discard(key)
        for rec in list(self.approvals.values()):
            if rec.elder_id != elder_id or rec.payee_key != key or rec.status not in ("pending", "approved"):
                continue
            rec.status = "declined"
            rec.decided_at = self.wall_clock()
            rec.who = None
            self.spawn(self.notifier.mark_decided(rec.approval_id, STOPPED_STATUS), "approval-stopped")
            self._after_decision(rec, approved=False, stopped=True)

    def is_flagged(self, elder_id: str, key: str | None) -> bool:
        return key is not None and key in self.stop_flagged.get(elder_id, set())

    # ------------------------------------------------------------------------------------------
    # POST /safety/check
    # ------------------------------------------------------------------------------------------

    async def safety_check(self, req: SafetyCheckRequest) -> SafetyCheckResponse:
        elder = self.elder_or_404(req.elder_id)
        if req.kind == "payment":
            if req.payee_contact_id is None:
                raise Invalid("a payment check needs payee_contact_id (a family contact or 'new')")
            if req.payee_contact_id != NEW_PAYEE_SLOT and self.family.contact(req.payee_contact_id) is None:
                raise NotFound(f"unknown payee {req.payee_contact_id!r}")
        recalled: list[RecalledItem] = []
        calls = 0
        retained_before: list[str] = []
        if req.session_id is not None:
            s = self.session_or_404(req.session_id)
            if s.state.elder_id != elder.elder_id:
                raise Invalid("this session belongs to another elder")
            memory, day, now, source = s.memory, s.day, s.now, s.source
            retained_before = [ln.text for ln in s.state.lines]
        else:
            memory, day = req.memory, req.day
            now = self.clock.at_day(day)
            source = self.memory_source() if memory == "on" else "off"
            if memory == "on":
                # one recall per bank, about earlier STOPs/payments; the query never has the SMS
                bundle = await self.gateway.safety_recall(
                    elder.elder_id, self.banks_for(elder.elder_id, day, memory), now=now, memory=memory
                )
                recalled, calls = list(bundle.items), bundle.calls
                source = bundle.source if source == "hindsight" else source
        outcome = await self.run_safety(
            elder=elder,
            kind=req.kind,
            payee_contact_id=req.payee_contact_id if req.kind == "payment" else None,
            payee_masked=req.payee_masked if req.kind == "payment" else None,
            amount=req.amount if req.kind == "payment" else None,
            message_text=req.message_text,
            thread_id=req.thread_id,
            session_id=req.session_id,
            memory=memory,
            day=day,
            now=now,
            in_engine=False,
        )
        rec = outcome.record
        trace = MemoryTrace(
            mode=memory,
            recalled=recalled if memory == "on" else [],
            retained=[*retained_before, *outcome.retained] if memory == "on" else [],
            hindsight_calls=calls if memory == "on" else 0,
            source=source if memory == "on" else "off",
        )
        return SafetyCheckResponse(
            check_id=rec.check_id,
            decision=rec.decision,
            rules_fired=list(rec.rules_fired),  # type: ignore[arg-type]
            chips=list(rec.chips),
            guidance=outcome.guidance,
            alert_sent=outcome.alert_sent,
            approval_id=rec.approval_id,
            memory_trace=trace,
        )

    # ------------------------------------------------------------------------------------------
    # Approvals
    # ------------------------------------------------------------------------------------------

    def _approval_for(
        self,
        elder: Elder,
        *,
        check_id: str,
        scope: str,
        key: str | None,
        amount: int | None,
        payee_contact_id: str | None,
        payee_masked: str | None,
        chips: list[Chip],
        session_id: str | None,
        memory: MemoryMode,
        day: int,
    ) -> ApprovalRecord:
        """Reuse the approval for (elder, scope, payee, amount) if there is one (a decline or an
        expiry is final; no second Telegram message), else create it and ask the family."""
        final_key = (elder.elder_id, scope, key, amount)
        existing_id = self.approval_by_key.get(final_key)
        if existing_id and existing_id in self.approvals:
            rec = self.approvals[existing_id]
            self.expire_if_due(rec)
            return rec
        now_wall = self.wall_clock()
        rec = ApprovalRecord(
            approval_id=new_id("apr", 6),
            check_id=check_id,
            elder_id=elder.elder_id,
            status="pending",
            expires_at=now_wall + timedelta(seconds=max(0, self.settings.approval_timeout_s)),
            decided_at=None,
            session_id=session_id,
            final_key=final_key,
            payee_key=key,
            amount=amount,
            memory=memory,
            day=day,
        )
        self.approvals[rec.approval_id] = rec
        self.approval_by_key[final_key] = rec.approval_id
        if self.settings.feature_approval:
            contact = self.family.contact(payee_contact_id) if payee_contact_id != NEW_PAYEE_SLOT else None
            text = approval_text(
                elder.display_en, amount, payee_masked, [c.text for c in chips],
                payee_name=contact.name_en if contact else None, pronoun=_pronoun(elder),
            )
            self.spawn(self.notifier.send_approval(rec.approval_id, text), "approval-request")
        return rec

    def expire_if_due(self, rec: ApprovalRecord) -> None:
        """No answer within APPROVAL_TIMEOUT_S (wall clock) = declined ("expired")."""
        if rec.status != "pending":
            return
        now_wall = self.wall_clock()
        if now_wall < rec.expires_at:
            return
        rec.status = "expired"
        rec.decided_at = now_wall
        self.spawn(self.notifier.mark_decided(rec.approval_id, "expired"), "approval-expired")
        self._after_decision(rec, approved=False)

    def _approval_guidance(self, rec: ApprovalRecord, elder: Elder) -> Guidance:
        """The check's own item: ask family (new or still pending), or the final answer if this
        (scope, payee, amount) was already decided."""
        trusted = elder.trusted_person
        lines = self.lines()
        if rec.status == "approved":
            return lines.guidance("praise", LINE_APPROVED, variant_for=trusted, contact_id=trusted,
                                  approval_id=rec.approval_id)
        line = LINE_DECLINED if rec.status in FINAL_STATUSES else LINE_ASK_FAMILY
        return lines.guidance("ask_family", line, variant_for=trusted, contact_id=trusted,
                              approval_id=rec.approval_id)

    def approval_status(self, approval_id: str) -> ApprovalStatus:
        """GET /approval/{id}: expire by wall clock; guidance = what to play now."""
        rec = self.approvals.get(approval_id)
        if rec is None:
            raise NotFound(f"unknown approval {approval_id!r}")
        self.expire_if_due(rec)
        elder = self.elder_or_404(rec.elder_id)
        trusted = elder.trusted_person
        lines = self.lines()
        if rec.status == "pending":
            g = lines.guidance("ask_family", LINE_WAITING, variant_for=trusted, contact_id=trusted,
                               approval_id=rec.approval_id)
        elif rec.status == "approved":
            g = lines.guidance("praise", LINE_APPROVED, variant_for=trusted, contact_id=trusted,
                               approval_id=rec.approval_id)
        else:
            g = lines.guidance("ask_family", LINE_DECLINED, variant_for=trusted, contact_id=trusted,
                               approval_id=rec.approval_id)
        return ApprovalStatus(approval_id=rec.approval_id, status=rec.status, expires_at=rec.expires_at,
                              decided_at=rec.decided_at, guidance=g)

    def approval_request(self, check_id: str) -> ApprovalStatus:
        """Re-ask for an earlier needs_approval check. Refused (409) for a STOP check and for a
        payee that a STOP has flagged since (invariant 8: a STOP is final, whatever the path)."""
        rec = self.checks.get(check_id)
        if rec is None:
            raise NotFound(f"unknown check {check_id!r}")
        if rec.is_stop:
            raise Conflict("a STOP is final: family can be alerted but can never approve it")
        if rec.decision != "needs_approval":
            raise Conflict(f"check {check_id} does not need approval (decision {rec.decision})")
        if rec.payee_key and rec.payee_key in self.stop_flagged.get(rec.elder_id, set()):
            raise Conflict("this payee was flagged by a STOP: it can never be approved")
        if rec.approval_id and rec.approval_id in self.approvals:
            return self.approval_status(rec.approval_id)
        elder = self.elder_or_404(rec.elder_id)
        approval = self._approval_for(
            elder, check_id=rec.check_id, scope=rec.session_id or rec.thread_id or "", key=rec.payee_key,
            amount=rec.amount, payee_contact_id=rec.payee_contact_id, payee_masked=rec.payee_masked,
            chips=list(rec.chips), session_id=rec.session_id, memory=rec.memory, day=rec.day,
        )
        rec.approval_id = approval.approval_id
        return self.approval_status(approval.approval_id)

    async def on_decision(self, approval_id: str, action: str, who: str) -> None:
        """Telegram Approve/Decline. Unknown or already-decided ids are ignored. A payee flagged by
        a STOP can never become approved: such a tap is turned into a decline (invariant 8)."""
        rec = self.approvals.get(approval_id)
        if rec is None:
            return
        self.expire_if_due(rec)
        if rec.status != "pending" or action not in ("approve", "decline"):
            return
        flagged = rec.payee_key is not None and rec.payee_key in self.stop_flagged.get(rec.elder_id, set())
        approved = action == "approve" and not flagged
        rec.status = "approved" if approved else "declined"
        rec.decided_at = self.wall_clock()
        rec.who = (who or "").strip()[:40] or None
        if approved and rec.payee_key:
            self.approved_payees.setdefault(rec.elder_id, set()).add(rec.payee_key)
        try:
            await self.notifier.mark_decided(approval_id, rec.status, who=rec.who)
        except Exception as exc:  # noqa: BLE001 - Telegram never blocks a decision
            log.warning("mark_decided failed: %s", type(exc).__name__)
        self._after_decision(rec, approved=approved)

    def _after_decision(self, rec: ApprovalRecord, *, approved: bool, stopped: bool = False) -> None:
        """Dashboard alert + one de-identified memory line (no amount, no payee; memory ON only).
        ``stopped``: a STOP cancelled the request; the STOP itself is what memory keeps."""
        elder = self.family.elder(rec.elder_id)
        now = self.clock.at_day(rec.day)
        by = rec.who or "Family"
        check = self.checks.get(rec.check_id)
        unusual = check is not None and "R7" in check.rules_fired and "R1" not in check.rules_fired
        what = "payment much larger than usual for that person" if unusual else "new-payee payment"
        if stopped:
            summary = f"A STOP cancelled a {what} request; it can never be approved"
        elif rec.status == "expired":
            summary = f"No answer in time, so the {what} was declined"
        else:
            summary = f"{by} {'approved' if approved else 'declined'} a {what}"
        chips = list(self.checks[rec.check_id].chips) if rec.check_id in self.checks else []
        self.alerts.setdefault(elder.elder_id, []).append(
            Alert(id=new_id("alert", 6), kind="approval", at=now, summary_en=summary, chips=chips)
        )
        if rec.memory == "on" and not stopped:
            self.spawn(
                self.gateway.record_approval_outcome(elder.elder_id, approved, now=now, memory=rec.memory,
                                                     unusual=unusual),
                "approval-memory",
            )


def _rules_text(client_text: str | None, thread_id: str | None) -> str | None:
    """The text the rules read. For a thread we know (data/scam_messages.json), the backend's own
    copy is always included, so a pay-link check cannot dodge R3-R6 by leaving message_text out.
    Attacker text: rules only (invariant 3); this value is never stored, logged or sent anywhere."""
    msg = load_scam_messages().get(thread_id) if thread_id else None
    own = msg.text if msg is not None else None
    parts = [t for t in (own, client_text) if t]
    if len(parts) == 2 and parts[0] == parts[1]:
        parts = parts[:1]
    return "\n".join(parts) if parts else None
