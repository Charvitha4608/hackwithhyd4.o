"""Family dashboard, "What Sahay remembers", Notebook, chart, consent, Teach Sahay, demo SMS.

Why these read the live scoreboard of the CURRENT demo day: the dashboard must show the same
numbers the engine plans with (Hindsight is not a database), and switching the Day toggle must
switch the dashboard with it.
"""

from __future__ import annotations

import json
import logging
from datetime import date, datetime

from pydantic import ValidationError

from app.config import IST, SIM_HOUR
from app.contracts import (
    Alert,
    ChartResponse,
    Consent,
    ConsentRequest,
    DashboardResponse,
    FamilyFactRequest,
    FamilyFactResponse,
    ForgetResponse,
    InboxMessage,
    MemorySummaryResponse,
    NotebookResponse,
    PayLink,
    Person,
    ScamSmsResponse,
    SkillRow,
    SlipRow,
)
from app.data import load_scam_messages, load_tasks
from app.engine.learner import Scoreboard
from app.engine.levels import PRACTICE_READY_STREAK, step_level
from app.memory.banks import DEMO_BANK_DAYS, live_bank_id
from app.memory.chips import kc_catalogue, slip_label
from app.memory.gateway import MEMORY_OFF_REASON
from app.memory.notebook import diff_days, load_notebook, template_snapshot
from app.privacy import scrub
from app.runtime.records import NotFound
from app.runtime.sessions import SessionsMixin
from app.runtime.safety_flow import stop_summary

log = logging.getLogger("sahay.runtime.views")

#: tasks whose practice stage the dashboard shows
MONEY_TASKS: tuple[str, ...] = ("send_money",)


def _sim_evening(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, SIM_HOUR, 0, 0, tzinfo=IST)


class ViewsMixin(SessionsMixin):
    # -- skills and slips ---------------------------------------------------------------------

    def _task_kcs(self) -> list[str]:
        """Every kc of the enabled tasks, in task-map order (stop_switch only with its flag)."""
        out: list[str] = []
        for task in load_tasks().values():
            if task.task_id == "stop_switch" and not self.settings.feature_stop_switch:
                continue
            for step in task.steps:
                if step.kc not in out:
                    out.append(step.kc)
        return out

    def _skills(self, sb: Scoreboard, now: datetime) -> list[SkillRow]:
        catalogue = kc_catalogue()
        rows: list[SkillRow] = []
        task_kcs = self._task_kcs()
        kcs = task_kcs + [kc for kc in sb.kcs if kc not in task_kcs]
        for kc in kcs:
            state = sb.kc(kc)
            info = catalogue.get(kc)
            level, eff = step_level(state, now, risky=bool(info and info.risky))
            rows.append(SkillRow(kc=kc, level=level, p_known=round(min(1.0, max(0.0, state.p_known)), 4),
                                 effective=round(min(1.0, max(0.0, eff)), 4)))
        return rows

    @staticmethod
    def _slips(sb: Scoreboard) -> list[SlipRow]:
        rows: list[SlipRow] = []
        for key, stat in sb.slips.items():
            if not stat.count:
                continue
            kc, _, element = key.partition("|")
            rows.append(SlipRow(kc=kc, label_en=slip_label(kc, element), proof_count=stat.count,
                                last_seen=stat.last_seen))
        rows.sort(key=lambda r: (-r.proof_count, r.kc))
        return rows

    # -- GET /memory/{elder}/summary ----------------------------------------------------------

    def memory_summary(self, elder_id: str) -> MemorySummaryResponse:
        elder = self.elder_or_404(elder_id)
        sb = self.live_scoreboard(elder_id, self.demo.day)
        people = [Person(contact_id=c.contact_id, relation_en=c.relation_en, photo=c.photo, name_en=c.name_en)
                  for c in self.family.contacts]
        return MemorySummaryResponse(
            elder_id=elder_id,
            people=people,
            slips=self._slips(sb),
            skills=self._skills(sb, self.demo_now()),
            consent=self.consent_for(elder),
            sessions=self.gateway.remembered_sessions(live_bank_id(elder_id)),
        )

    async def forget(self, elder_id: str, session_id: str) -> ForgetResponse:
        """Live bank only (the gateway refuses every other bank)."""
        self.elder_or_404(elder_id)
        return await self.gateway.forget_session(live_bank_id(elder_id), session_id)

    def set_consent(self, elder_id: str, req: ConsentRequest) -> Consent:
        """Kept in process memory only (Render wipes the disk; Reset restores family.json)."""
        self.elder_or_404(elder_id)
        consent = Consent(tell_family=req.tell_family, at=self.demo_now(), source=req.source)
        self.consent_overrides[elder_id] = consent
        return consent

    async def family_fact(self, family_id: str, req: FamilyFactRequest) -> FamilyFactResponse:
        """Teach Sahay: scrubbed, to the live bank with source:family. Memory OFF in the demo state
        means no gateway call at all."""
        if family_id != self.family.family_id:
            raise NotFound(f"unknown family {family_id!r}")
        self.elder_or_404(req.elder_id)
        if self.demo.memory == "off":
            return FamilyFactResponse(retained=False, bank_id=None, line=scrub(" ".join(req.text.split())),
                                      reason_not_written=MEMORY_OFF_REASON)
        outcome = await self.gateway.retain_fact(req.elder_id, req.text, now=self.demo_now())
        return outcome.to_response()

    # -- GET /dashboard/{elder} ---------------------------------------------------------------

    def _historical_alerts(self, elder_id: str, display: str) -> list[Alert]:
        """One Alert per STOP date in the day's cached demo scoreboard (e.g. the Day-8 STOP).
        The seed, not the live board, so today's in-process STOP is not listed twice."""
        seed = self.seed_scoreboard(elder_id, self.demo.day)
        out: list[Alert] = []
        for group, stat in seed.stops.items():
            for d in sorted(set(stat.dates)):
                out.append(Alert(id=f"past-{group}-{d.isoformat()}", kind="stop", at=_sim_evening(d),
                                 summary_en=stop_summary(display, group)))
        return out

    def dashboard(self, elder_id: str) -> DashboardResponse:
        elder = self.elder_or_404(elder_id)
        now = self.demo_now()
        sb = self.live_scoreboard(elder_id, self.demo.day)
        live_alerts = list(self.alerts.get(elder_id, []))
        alerts = live_alerts + self._historical_alerts(elder_id, elder.display_en)
        # newest first; in-process alerts win ties (stable sort keeps their order)
        alerts.sort(key=lambda a: a.at, reverse=True)
        practice = {}
        for task_id in MONEY_TASKS:
            stat = sb.practice_stat(task_id)
            if stat.real_done >= 1:
                practice[task_id] = "real"
            elif stat.streak >= PRACTICE_READY_STREAK:
                practice[task_id] = "ready"
            else:
                practice[task_id] = "practice"
        return DashboardResponse(elder_id=elder_id, sim_now=now, skills=self._skills(sb, now),
                                 slips=self._slips(sb), alerts=alerts, practice=practice)  # type: ignore[arg-type]

    # -- GET /notebook/{elder} ----------------------------------------------------------------

    def notebook(self, elder_id: str) -> NotebookResponse:
        """Saved per-day snapshots; before the replay has run, template pages from the cached
        demo scoreboards of the built days (labelled 'scoreboard (simulated template)')."""
        elder = self.elder_or_404(elder_id)
        saved = load_notebook(elder_id, notebook_dir=self.notebook_dir)
        if saved.days:
            return saved
        days = [
            template_snapshot(elder_id, self.seed_scoreboard(elder_id, d), day=d, clock=self.clock,
                              elder_display=elder.display_en)
            for d in DEMO_BANK_DAYS.get(elder_id, ()) or (1,)
        ]
        diffs = [x for a, b in zip(days, days[1:], strict=False) for x in diff_days(a, b)]
        return NotebookResponse(elder_id=elder_id, days=days, diffs=diffs)

    # -- GET /metrics/chart -------------------------------------------------------------------

    def chart(self) -> ChartResponse:
        """data/metrics/chart.json (replay output) + pilot.json; a missing or broken file gives an
        empty simulated chart (never a 5xx on stage)."""
        path = self.metrics_dir / "chart.json"
        try:
            chart = ChartResponse.model_validate(json.loads(path.read_text(encoding="utf-8")))
        except FileNotFoundError:
            chart = ChartResponse(simulated=True, metrics=[])
        except (OSError, ValueError, ValidationError) as exc:
            log.warning("chart.json unreadable: %s", type(exc).__name__)
            chart = ChartResponse(simulated=True, metrics=[])
        pilot_path = self.metrics_dir / "pilot.json"
        if pilot_path.is_file():
            try:
                raw = json.loads(pilot_path.read_text(encoding="utf-8"))
                values, n = _pilot_values(raw, {m.metric_id for m in chart.metrics})
                chart = chart.model_copy(update={"pilot": values or None, "pilot_n": n if values else None})
            except (OSError, ValueError, TypeError, AttributeError) as exc:
                log.warning("pilot.json unreadable: %s", type(exc).__name__)
        # replay output is always simulated; the UI labels it so
        return chart.model_copy(update={"simulated": True})

    # -- POST /demo/scam_sms ------------------------------------------------------------------

    @staticmethod
    def scam_sms(thread_id: str) -> ScamSmsResponse:
        """data/scam_messages.json is the only source of the scam text and pay link."""
        msg = load_scam_messages().get(thread_id)
        if msg is None:
            raise NotFound(f"unknown message thread {thread_id!r}")
        link = None
        if msg.paylink_amount is not None and msg.paylink_payee_masked:
            link = PayLink(amount=msg.paylink_amount, payee_masked=msg.paylink_payee_masked)
        return ScamSmsResponse(message=InboxMessage(thread_id=msg.thread_id, text=msg.text, paylink=link))


def _pilot_values(raw: object, metric_ids: set[str]) -> tuple[dict[str, float], int | None]:
    """data/metrics/pilot.json (written by humans after the real pilot) -> (values by metric_id, n).

    Accepted shapes: ``{"pilot_n": 3, "values": {"<metric_id>": 0.6}}`` (canonical), the same with
    ``"pilot"`` instead of ``"values"``, or a flat ``{"pilot_n": 3, "<metric_id>": 0.6, ...}``.
    A value that is not a number, and (when chart.json lists metrics) an unknown metric_id, is
    skipped on its own, so one typo never hides the whole pilot line."""
    if not isinstance(raw, dict):
        raise TypeError("pilot.json must be a JSON object")
    body = raw.get("values", raw.get("pilot"))
    if not isinstance(body, dict):
        body = {k: v for k, v in raw.items() if k not in ("pilot_n", "values", "pilot", "_note", "note")}
    values: dict[str, float] = {}
    for key, value in body.items():
        if isinstance(value, bool) or not isinstance(value, int | float):
            log.warning("pilot.json: %s is not a number; skipped", key)
            continue
        if metric_ids and str(key) not in metric_ids:
            log.warning("pilot.json: %s is not a chart metric_id; skipped", key)
            continue
        values[str(key)] = float(value)
    n = raw.get("pilot_n")
    pilot_n = int(n) if isinstance(n, int | float) and not isinstance(n, bool) and n > 0 else None
    return values, pilot_n
