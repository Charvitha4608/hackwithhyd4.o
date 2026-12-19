"""MemoryGateway: the ONLY path from the app to memory (docs/ARCHITECTURE.md 3, CONTRACTS 9).

Everything that protects memory lives here, so no route or script can skip it:

* **scrub** (invariant 4): ``privacy.scrub_item`` on every string of every item (content,
  context, metadata values, entities, tags) right before the adapter sees it.
* **read-only demo banks** (invariant 7): ``banks.assert_writable`` before every write.
* **tags + observation_scopes**: ``elder:/app:/task:/kc:/event:/source:`` on every item and
  ``[["elder:<id>"], ["elder:<id>", "kc:<kc>"]]`` scopes, so Hindsight's observations merge per
  elder and per skill and ``proof_count`` ("seen 5 times") does not fragment.
* **simulated time**: ``timestamp`` = the SimClock ``now`` passed in (+1 s per item to keep order),
  never the wall clock; ``document_id = "session-<id>"`` so a re-run replaces instead of duplicating.
* **no feedback loop**: only engine event lines are retained; a line identical to a text that a
  recall handed out TO THE SAME SESSION (or to an unscoped recall) from a demo, family or
  community bank is dropped, so recalled memories, chips and prompts are never written back. The
  elder's own live-bank recalls are exempt: they are our own earlier event lines, and a second
  identical session (practice run 2, a rehearsed Beat 2) is a new observation that must be kept.
  Retain de-duplication comes from ``document_id = "session-<id>"``, not from this guard.
* **not configured** (no HINDSIGHT_API_KEY, not the fake): every method short-circuits with zero
  adapter calls and ``source: "cache"`` (the memory-offline badge).
* **at most one recall per bank, in parallel**, with a 2.5 s timeout each; a failing bank is
  skipped and the bundle says ``source: "cache"`` (the cached scoreboard carries the numbers).
* **memory OFF**: callers make no gateway calls at all; as a second guard every method given
  ``memory="off"`` returns a no-op result with zero calls.

It also keeps the in-process list of what was retained per live bank (for "What Sahay remembers"
and "Forget this"); Reset / forget clear it.
"""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Literal

from app.config import Settings, SimClock, get_settings
from app.contracts import FamilyFactResponse, ForgetResponse, MemoryMode, RecalledItem, RememberedSession, TaskMap
from app.data import load_community_seed, load_family
from app.engine.types import EventLine
from app.health import HEALTH
from app.memory.adapter import SESSION_CONTEXT, MemoryAdapter, MemoryUnavailable, RetainItem, TagsMatch
from app.memory.banks import COMMUNITY_BANK, ReadOnlyBankError, assert_writable, is_demo_bank, live_bank_id
from app.memory.chips import kc_catalogue
from app.privacy import scrub, scrub_item

#: per-recall timeout at task start (the phone waits for these)
RECALL_TIMEOUT_S = 2.5
#: at most this many recall scopes (sessions) keep their handed-out texts (oldest dropped first)
MAX_RECALL_SCOPES = 256
FAMILY_CONTEXT = "sahay family note"
COMMUNITY_CONTEXT = "sahay community pattern (simulated cohort)"
MEMORY_OFF_REASON = "memory is off"
OFFLINE_REASON = "memory offline (Hindsight unreachable); the scoreboard still counts it"
NOT_CONFIGURED_REASON = "memory offline (no HINDSIGHT_API_KEY); the scoreboard still counts it"
READ_ONLY_REASON = "demo banks are read-only"
APPROVED_LINE = "Family approved a new-payee payment."
DECLINED_LINE = "Family declined a new-payee payment."
#: rule R7: a family contact, far above what she usually sends them (still no amount, no payee)
APPROVED_UNUSUAL_LINE = "Family approved a payment much larger than she usually sends that person."
DECLINED_UNUSUAL_LINE = "Family declined a payment much larger than she usually sends that person."

RecallSource = Literal["hindsight", "cache", "off"]


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RecallBundle:
    """What the task-start recalls produced (drives chips and the judge Memory panel)."""

    items: list[RecalledItem] = field(default_factory=list)
    #: Hindsight calls attempted (memory_trace.hindsight_calls)
    calls: int = 0
    source: RecallSource = "hindsight"
    #: banks whose recall failed or timed out (their evidence comes from the cache)
    skipped_banks: tuple[str, ...] = ()


@dataclass(frozen=True)
class RetainOutcome:
    written: bool
    bank_id: str
    document_id: str | None
    #: the scrubbed English lines (what was, or would have been, stored)
    lines: list[str] = field(default_factory=list)
    calls: int = 0
    reason_not_written: str | None = None


@dataclass(frozen=True)
class FactOutcome:
    retained: bool
    bank_id: str | None
    line: str
    calls: int = 0
    reason_not_written: str | None = None

    def to_response(self) -> FamilyFactResponse:
        return FamilyFactResponse(
            retained=self.retained, bank_id=self.bank_id, line=self.line, reason_not_written=self.reason_not_written
        )


# ---------------------------------------------------------------------------
# Pure helpers (also used by scripts/setup_banks.py and FakeMemory)
# ---------------------------------------------------------------------------


def is_live_bank(bank_id: str) -> bool:
    return bank_id.startswith("sahay-") and bank_id.endswith("-live") and not is_demo_bank(bank_id)


def elder_scopes(elder_id: str, kc: str | None) -> tuple[tuple[str, ...], ...]:
    """CONTRACTS 9: per-elder and per-(elder, kc) observation scopes."""
    if kc:
        return ((f"elder:{elder_id}",), (f"elder:{elder_id}", f"kc:{kc}"))
    return ((f"elder:{elder_id}",),)


def _display(elder_id: str) -> str:
    try:
        return load_family().elder(elder_id).display_en
    except KeyError:
        return elder_id.replace("_", " ").title()


def _unique(values: Sequence[str]) -> tuple[str, ...]:
    seen: set[str] = set()
    return tuple(v for v in values if v and not (v in seen or seen.add(v)))


def _scrubbed(item: RetainItem) -> RetainItem:
    """scrub every string field of an item (timestamp and scopes are ours, not user text)."""
    return replace(
        item,
        content=scrub(item.content),
        context=scrub(item.context),
        metadata={str(k): scrub(str(v)) for k, v in item.metadata.items()},
        tags=tuple(scrub_item(list(item.tags))),
        entities=tuple(scrub_item([dict(e) for e in item.entities])),
    )


def session_items(
    elder_id: str,
    lines: Sequence[EventLine],
    *,
    task_id: str,
    app: str,
    now: datetime,
    practice: bool = False,
) -> list[RetainItem]:
    """One RetainItem per event line, scrubbed, tagged, scoped and timestamped (now + i s)."""
    who = _display(elder_id)
    items: list[RetainItem] = []
    for i, line in enumerate(lines):
        tags = [f"elder:{elder_id}", f"app:{app}", f"task:{task_id}", *line.tags]
        if line.kc:
            tags.append(f"kc:{line.kc}")
        if practice:
            tags.append("event:practice")
        tags.append("source:observed")
        metadata = {"elder_id": elder_id, "task_id": task_id, "app": app, "practice": str(practice).lower()}
        if line.step_id:
            metadata["step_id"] = line.step_id
        items.append(
            _scrubbed(
                RetainItem(
                    content=line.text,
                    timestamp=now + timedelta(seconds=i),
                    context=SESSION_CONTEXT,
                    metadata=metadata,
                    tags=_unique(tags),
                    entities=({"text": who, "type": "PERSON"},),
                    observation_scopes=elder_scopes(elder_id, line.kc),
                )
            )
        )
    return items


def community_seed_document_id(n: int) -> str:
    return f"community-seed-{n}"


def community_seed_items(timestamp: datetime) -> list[RetainItem]:
    """data/community_seed.md as retain items (scrubbed; tags kc:/safety: + app:, source:community).

    ``app:`` tags let the task-start recall on the community bank filter by app (CONTRACTS 9)."""
    kcs = kc_catalogue()
    items: list[RetainItem] = []
    for n, seed in enumerate(load_community_seed()):
        if seed.kc:
            apps = [kcs[seed.kc].app] if seed.kc in kcs else []
            scopes: tuple[tuple[str, ...], ...] = ((f"kc:{seed.kc}",),)
        else:
            apps = ["messages", "bank"]
            scopes = (tuple(f"safety:{r}" for r in seed.rules),)
        items.append(
            _scrubbed(
                RetainItem(
                    content=seed.text,
                    timestamp=timestamp + timedelta(seconds=n),
                    context=COMMUNITY_CONTEXT,
                    metadata={"source": "community", "simulated": "true"},
                    tags=_unique([*seed.tags, *(f"app:{a}" for a in apps)]),
                    observation_scopes=scopes,
                )
            )
        )
    return items


def family_seed_items(timestamp: datetime) -> list[tuple[str, RetainItem]]:
    """(document_id, item) for the family bank: people, nicknames, trusted persons. Never a
    phone or payee number (and scrubbed anyway). Tagged for every elder so strict recalls find it."""
    fam = load_family()
    elder_tags = [f"elder:{e.elder_id}" for e in fam.elders]
    base_tags = [*elder_tags, "source:family", f"family:{fam.family_id}"]
    out: list[tuple[str, RetainItem]] = []
    t = 0
    for c in fam.contacts:
        words = [w for k in ("romanised", "translated") for w in c.aliases.get(k, [])]
        text = f"{c.name_en} ({c.relation_en}) is one of the family's people; on the phone this is '{c.contact_id}'."
        if words:
            text += " The elders may call this person: " + ", ".join(dict.fromkeys(words)) + "."
        if not c.trusted_payee:
            text += " Payments to this person need a family check."
        out.append(
            (
                f"family-{fam.family_id}-contact-{c.contact_id}",
                _scrubbed(
                    RetainItem(
                        content=text,
                        timestamp=timestamp + timedelta(seconds=t),
                        context=FAMILY_CONTEXT,
                        metadata={"source": "family", "contact_id": c.contact_id},
                        tags=_unique([*base_tags, f"contact:{c.contact_id}"]),
                        entities=({"text": c.name_en, "type": "PERSON"},),
                        observation_scopes=((f"family:{fam.family_id}",),),
                    )
                ),
            )
        )
        t += 1
    for e in fam.elders:
        trusted = fam.contact(e.trusted_person)
        name = f" ({trusted.name_en}, {trusted.relation_en})" if trusted else ""
        out.append(
            (
                f"family-{fam.family_id}-elder-{e.elder_id}",
                _scrubbed(
                    RetainItem(
                        content=(
                            f"{e.display_en}'s trusted person is {e.trusted_person}{name}: STOP screens "
                            "show this photo and family approvals go to this person."
                        ),
                        timestamp=timestamp + timedelta(seconds=t),
                        context=FAMILY_CONTEXT,
                        metadata={"source": "family", "elder_id": e.elder_id},
                        tags=_unique([f"elder:{e.elder_id}", "source:family", f"family:{fam.family_id}"]),
                        entities=({"text": e.display_en, "type": "PERSON"},),
                        observation_scopes=elder_scopes(e.elder_id, None),
                    )
                ),
            )
        )
        t += 1
    return out


def _short_hash(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------------------------------------
# Gateway
# ---------------------------------------------------------------------------


class MemoryGateway:
    def __init__(
        self,
        adapter: MemoryAdapter,
        settings: Settings | None = None,
        *,
        recall_timeout_s: float = RECALL_TIMEOUT_S,
    ) -> None:
        self.adapter = adapter
        self.settings = settings or get_settings()
        self.recall_timeout_s = recall_timeout_s
        #: live bank -> sessions retained this process (newest last)
        self._sessions: dict[str, list[RememberedSession]] = {}
        #: banks already ensured this process (one create-or-update each, best effort)
        self._ensured: set[str] = set()
        #: recall scope (session id, or None for an unscoped recall) -> texts handed out from a
        #: demo / family / community bank. Never written back by that session (no feedback loop).
        self._handed_out: dict[str | None, set[str]] = {}

    @property
    def clock(self) -> SimClock:
        return self.settings.clock

    @property
    def configured(self) -> bool:
        """False when the adapter says it can never work (HindsightAdapter without a key): then
        every call short-circuits with 0 adapter calls and source "cache". Adapters without the
        attribute (FakeMemory, test doubles) count as configured."""
        return bool(getattr(self.adapter, "configured", True))

    # -- recall ----------------------------------------------------------------------------

    def _recall_filter(self, elder_id: str, bank_id: str, app: str) -> tuple[list[str], TagsMatch]:
        if bank_id == COMMUNITY_BANK:
            return [f"app:{app}"], "any"
        return [f"elder:{elder_id}"], "all_strict"

    def _keep_live_item(self, bank_id: str, item: RecalledItem, now: datetime) -> bool:
        """Live-bank day filter (CONTRACTS 9: a Day-N session reads only Day-N live memories).

        ``occurred_at`` is the result's documented event date (``occurred_start``, else
        ``occurred_end``; both nullable per the Hindsight recall docs). A dated result is kept only
        on the same simulated day. An UNDATED result is kept (dropping it would empty the live
        bank on real Hindsight), unless its text is word for word a line this process retained to
        the bank on another day and never on this one."""
        today = self.clock.day_of(now)
        at = item.occurred_at
        if at is not None and at.tzinfo is not None:
            try:
                return self.clock.day_of(at) == today
            except ValueError:
                return False  # dated before Day 1: not this simulated day
        days = {s.day for s in self._sessions.get(bank_id, []) if item.text in s.lines}
        return not days or today in days

    def _remember_handed_out(self, scope: str | None, texts: Sequence[str]) -> None:
        if not texts:
            return
        bucket = self._handed_out.pop(scope, set())  # re-insert: newest scope last
        bucket.update(texts)
        self._handed_out[scope] = bucket
        # sessions that never retain (abandoned, memory off later) must not grow this forever;
        # the unscoped bucket (None) is never evicted
        scoped = [k for k in self._handed_out if k is not None]
        for k in scoped[: max(0, len(scoped) - MAX_RECALL_SCOPES)]:
            del self._handed_out[k]

    def handed_out(self, scope: str | None) -> frozenset[str]:
        """Texts a retain for ``scope`` must never write back (its own recalls + unscoped ones)."""
        return frozenset(self._handed_out.get(scope, set()) | self._handed_out.get(None, set()))

    async def recall_banks(
        self,
        elder_id: str,
        banks: Sequence[str],
        *,
        app: str,
        query: str,
        community_query: str | None = None,
        now: datetime,
        memory: MemoryMode = "on",
        scope: str | None = None,
    ) -> RecallBundle:
        """At most ONE recall per bank, all in parallel. Failing banks are skipped (source cache).

        ``scope`` (the session id) limits the no-feedback-loop guard to that session's retain;
        an unscoped recall guards every later retain."""
        if memory == "off":
            return RecallBundle(items=[], calls=0, source="off")
        unique_banks = list(dict.fromkeys(b for b in banks if b))
        if not self.configured:
            # no key: nothing can answer, so make no call at all (the judge panel shows 0 calls)
            return RecallBundle(items=[], calls=0, source="cache", skipped_banks=tuple(unique_banks))
        own_live = live_bank_id(elder_id)

        async def one(bank_id: str) -> list[RecalledItem]:
            tags, match = self._recall_filter(elder_id, bank_id, app)
            q = community_query if (bank_id == COMMUNITY_BANK and community_query) else query
            items = await asyncio.wait_for(
                self.adapter.recall(
                    bank_id,
                    q,
                    tags=tags,
                    tags_match=match,
                    query_timestamp=now,
                    budget="low",
                    types=("observation",),
                ),
                timeout=self.recall_timeout_s,
            )
            if is_live_bank(bank_id):
                items = [r for r in items if self._keep_live_item(bank_id, r, now)]
            return items

        results = await asyncio.gather(*(one(b) for b in unique_banks), return_exceptions=True)
        items: list[RecalledItem] = []
        skipped: list[str] = []
        for bank_id, res in zip(unique_banks, results, strict=True):
            if isinstance(res, BaseException):
                if not isinstance(res, Exception):
                    raise res  # CancelledError / KeyboardInterrupt must propagate
                skipped.append(bank_id)
                why = "timed out" if isinstance(res, TimeoutError) else type(res).__name__
                HEALTH.report("hindsight", "fallback", rung="cache", detail=f"recall on {bank_id} {why}; using cache")
                continue
            items.extend(res)
        # the elder's own live bank holds our own earlier event lines: not a feedback-loop risk
        self._remember_handed_out(scope, [r.text for r in items if r.text and r.bank_id != own_live])
        return RecallBundle(
            items=items,
            calls=len(unique_banks),
            source="cache" if skipped else "hindsight",
            skipped_banks=tuple(skipped),
        )

    async def task_start_recall(
        self,
        elder_id: str,
        banks: Sequence[str],
        *,
        task: TaskMap,
        now: datetime,
        memory: MemoryMode = "on",
        session_id: str | None = None,
    ) -> RecallBundle:
        """CONTRACTS 9 task start: one observation recall per bank (strict elder tag; community by
        app tag); live-bank results only from the same simulated day (undated ones are kept).
        Pass ``session_id`` so the no-feedback-loop guard applies to that session only."""
        who = _display(elder_id)
        return await self.recall_banks(
            elder_id,
            banks,
            app=task.app,
            query=f"Where does {who} slip or need help in the {task.app} app during {task.task_id}?",
            community_query=f"Where do older adults often slip in the {task.app} app?",
            now=now,
            memory=memory,
            scope=session_id,
        )

    async def safety_recall(
        self,
        elder_id: str,
        banks: Sequence[str],
        *,
        now: datetime,
        memory: MemoryMode = "on",
        scope: str | None = None,
    ) -> RecallBundle:
        """A /safety/check outside a session: one recall per bank about earlier STOPs and payments.
        The query is ours; message text (attacker-controlled) is NEVER part of it."""
        who = _display(elder_id)
        return await self.recall_banks(
            elder_id,
            banks,
            app="messages",
            query=f"Has {who} stopped scam messages or paid new people before?",
            community_query="Which scam messages do older adults often receive?",
            now=now,
            memory=memory,
            scope=scope,
        )

    # -- retain ----------------------------------------------------------------------------

    async def _ensure(self, bank_id: str) -> int:
        if bank_id in self._ensured or not self.configured:
            return 0
        try:
            await self.adapter.ensure_bank(bank_id)
            self._ensured.add(bank_id)
        except MemoryUnavailable:
            pass  # best effort: the retain itself decides whether memory is offline
        return 1

    async def _write(self, bank_id: str, items: list[RetainItem], document_id: str) -> tuple[bool, int, str | None]:
        """(written, calls, reason). Never raises for an offline memory."""
        if not self.configured:
            return False, 0, NOT_CONFIGURED_REASON
        calls = await self._ensure(bank_id)
        try:
            await self.adapter.retain(bank_id, items, document_id=document_id)
        except MemoryUnavailable as exc:
            HEALTH.report("hindsight", "fallback", rung="cache", detail=f"retain failed: {exc}")
            return False, calls + 1, OFFLINE_REASON
        return True, calls + 1, None

    async def retain_session(
        self,
        elder_id: str,
        bank_id: str,
        lines: Sequence[EventLine],
        *,
        session_id: str,
        task: str,
        app: str,
        now: datetime,
        practice: bool = False,
        memory: MemoryMode = "on",
    ) -> RetainOutcome:
        """ONE retain per finished session: scrubbed English event lines, tagged, sim-timestamped,
        ``document_id = session-<id>``. Demo banks are refused unless ALLOW_DEMO_BANK_WRITES=1."""
        document_id = f"session-{session_id}"
        guard = self.handed_out(session_id)
        lines = [ln for ln in lines if ln.text and ln.text not in guard]
        self._handed_out.pop(session_id, None)  # one retain per session: its scope is done
        items = session_items(elder_id, lines, task_id=task, app=app, now=now, practice=practice)
        texts = [it.content for it in items]
        if memory == "off":
            return RetainOutcome(False, bank_id, None, texts, 0, MEMORY_OFF_REASON)
        try:
            assert_writable(bank_id, allow_demo_bank_writes=self.settings.allow_demo_bank_writes)
        except ReadOnlyBankError:
            return RetainOutcome(False, bank_id, None, texts, 0, READ_ONLY_REASON)
        if not items:
            return RetainOutcome(False, bank_id, None, [], 0, "nothing to retain")
        written, calls, reason = await self._write(bank_id, items, document_id)
        if written and is_live_bank(bank_id):
            day = self.clock.day_of(now)
            entry = RememberedSession(session_id=session_id, task_id=task, day=day, lines=texts)  # type: ignore[arg-type]
            kept = [s for s in self._sessions.get(bank_id, []) if s.session_id != session_id]
            self._sessions[bank_id] = [*kept, entry]
        return RetainOutcome(written, bank_id, document_id if written else None, texts, calls, reason)

    async def retain_fact(
        self, elder_id: str, text: str, *, now: datetime, memory: MemoryMode = "on"
    ) -> FactOutcome:
        """Teach Sahay: a family fact, scrubbed, to ``sahay-<elder>-live`` with ``source:family``
        (so Reset clears it). The returned ``line`` is exactly what was stored."""
        bank_id = live_bank_id(elder_id)
        line = scrub(" ".join(text.split()))
        if memory == "off":
            return FactOutcome(False, None, line, 0, MEMORY_OFF_REASON)
        if not line:
            return FactOutcome(False, None, line, 0, "nothing to retain")
        item = _scrubbed(
            RetainItem(
                content=line,
                timestamp=now,
                context=FAMILY_CONTEXT,
                metadata={"source": "family", "elder_id": elder_id},
                tags=(f"elder:{elder_id}", "event:family_fact", "source:family"),
                entities=({"text": _display(elder_id), "type": "PERSON"},),
                observation_scopes=elder_scopes(elder_id, None),
            )
        )
        document_id = f"fact-{_short_hash(elder_id, line, now.isoformat())}"
        written, calls, reason = await self._write(bank_id, [item], document_id)
        return FactOutcome(written, bank_id if written else None, item.content, calls, reason)

    async def retain_word(
        self, elder_id: str, line: str, *, intent: str, contact_id: str, now: datetime, memory: MemoryMode = "on"
    ) -> FactOutcome:
        """A word Sahay learned from HER (she picked a picture tile after it did not understand
        her): one scrubbed English line to ``sahay-<elder>-live`` with ``source:observed``.
        Her own words only, never attacker text (invariant 3); numbers were removed upstream and
        ``scrub`` runs again here (invariant 4)."""
        bank_id = live_bank_id(elder_id)
        clean = scrub(" ".join(line.split()))
        if memory == "off":
            return FactOutcome(False, None, clean, 0, MEMORY_OFF_REASON)
        if not clean:
            return FactOutcome(False, None, clean, 0, "nothing to retain")
        item = _scrubbed(
            RetainItem(
                content=clean,
                timestamp=now,
                context=SESSION_CONTEXT,
                metadata={"source": "observed", "elder_id": elder_id, "intent": intent, "contact_id": contact_id},
                tags=(f"elder:{elder_id}", f"task:{intent}", "event:word", "source:observed"),
                entities=({"text": _display(elder_id), "type": "PERSON"},),
                observation_scopes=elder_scopes(elder_id, None),
            )
        )
        document_id = f"word-{_short_hash(elder_id, clean, now.isoformat())}"
        written, calls, reason = await self._write(bank_id, [item], document_id)
        return FactOutcome(written, bank_id if written else None, item.content, calls, reason)

    async def record_approval_outcome(
        self, elder_id: str, approved: bool, *, now: datetime, memory: MemoryMode = "on", unusual: bool = False
    ) -> RetainOutcome:
        """A de-identified approval line (no amount, no payee) to the live bank, source:family.
        ``unusual``: the request came from rule R7 (a family contact, unusually large)."""
        bank_id = live_bank_id(elder_id)
        if unusual:
            line = APPROVED_UNUSUAL_LINE if approved else DECLINED_UNUSUAL_LINE
        else:
            line = APPROVED_LINE if approved else DECLINED_LINE
        if memory == "off":
            return RetainOutcome(False, bank_id, None, [line], 0, MEMORY_OFF_REASON)
        item = _scrubbed(
            RetainItem(
                content=line,
                timestamp=now,
                context=FAMILY_CONTEXT,
                metadata={"source": "family", "elder_id": elder_id, "approved": str(approved).lower()},
                tags=(f"elder:{elder_id}", "app:bank", "task:send_money", "event:approval", "source:family"),
                observation_scopes=elder_scopes(elder_id, None),
            )
        )
        document_id = f"approval-{_short_hash(elder_id, line, now.isoformat())}"
        written, calls, reason = await self._write(bank_id, [item], document_id)
        return RetainOutcome(written, bank_id, document_id if written else None, [line], calls, reason)

    # -- forget ----------------------------------------------------------------------------

    def remembered_sessions(self, bank_id: str) -> list[RememberedSession]:
        """Live-bank sessions retained in this process, newest first (MemorySummaryResponse)."""
        return list(reversed(self._sessions.get(bank_id, [])))

    async def forget_session(self, bank_id: str, session_id: str) -> ForgetResponse:
        """Delete document ``session-<id>`` from a LIVE bank. Demo banks can never be changed."""
        document_id = f"session-{session_id}"
        if not is_live_bank(bank_id):
            return ForgetResponse(
                deleted=False, bank_id=bank_id, document_id=document_id, reason="only the live bank can forget"
            )
        if not self.configured:
            return ForgetResponse(deleted=False, bank_id=bank_id, document_id=document_id,
                                  reason=NOT_CONFIGURED_REASON)
        try:
            deleted = await self.adapter.delete_document(bank_id, document_id)
        except MemoryUnavailable as exc:
            HEALTH.report("hindsight", "fallback", rung="cache", detail=f"forget failed: {exc}")
            return ForgetResponse(deleted=False, bank_id=bank_id, document_id=document_id, reason=OFFLINE_REASON)
        self._sessions[bank_id] = [s for s in self._sessions.get(bank_id, []) if s.session_id != session_id]
        return ForgetResponse(
            deleted=deleted,
            bank_id=bank_id,
            document_id=document_id,
            reason=None if deleted else "no such session in memory",
        )

    async def forget_bank(self, bank_id: str) -> bool:
        """Forget everything in a LIVE bank (Director -> Reset). Refuses every other bank."""
        if not is_live_bank(bank_id):
            return False
        self._sessions.pop(bank_id, None)
        if not self.configured:
            return False
        try:
            return await self.adapter.delete_bank_memories(bank_id)
        except MemoryUnavailable as exc:
            HEALTH.report("hindsight", "fallback", rung="cache", detail=f"forget bank failed: {exc}")
            return False

    def reset(self) -> None:
        """Clear in-process state (Reset). Does not touch any bank: call forget_bank for that."""
        self._sessions.clear()
        self._handed_out.clear()
