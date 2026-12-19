"""RuntimeBase: the services and the in-process state shared by every route (ARCHITECTURE 5).

Why one object per process: the live scoreboards, approvals, alert de-duplication keys and the
STOP-flagged registry must be shared by all routes, and Director -> Reset must clear them in one
place. Services are built once (``SAHAY_FAKE_ALL=1`` -> every fake, invariant 6); flags, the
approval timeout and the SimClock are read from ``get_settings()`` on every use, so a test or a
judge can switch a flag without rebuilding the runtime.
"""

from __future__ import annotations

import asyncio
import logging
import secrets
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Coroutine
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.config import Settings, SimClock, get_settings
from app.contracts import Alert, Chip, Consent, DemoResetResponse, DemoState, DemoStateRequest, MemoryMode
from app.data import METRICS_DIR, NOTEBOOK_DIR, STATE_DIR, Elder, Family, load_family
from app.engine.learner import Scoreboard
from app.lines import LineBook
from app.llm.ladder import IntentLadder
from app.memory.banks import COMMUNITY_BANK, demo_bank_for, family_bank_id, live_bank_id
from app.memory.fake_memory import FakeMemory
from app.memory.gateway import MemoryGateway
from app.memory.scoreboard_store import load_scoreboard
from app.notify.telegram import Notifier, make_notifier
from app.runtime.records import (
    ApprovalRecord,
    CheckRecord,
    DemoSelection,
    LiveSession,
    MemorySource,
    NotFound,
)
from app.speech.ladder import SpeechLadder

log = logging.getLogger("sahay.runtime")

WallClock = Callable[[], datetime]

#: names reported in DemoResetResponse.cleared (CONTRACTS 7 "Reset")
CLEARED_STORES: tuple[str, ...] = (
    "sessions",
    "live_scoreboards",
    "safety_checks",
    "approvals",
    "alert_dedup",
    "stop_flagged_payees",
    "approved_payees",
    "alerts",
    "consent_overrides",
    "utterances",
    "intent_cache",
    "memory_gateway",
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def new_id(prefix: str, n_bytes: int = 4) -> str:
    """Random ids (``live-3f9a1c2e``): never derived from user input."""
    return f"{prefix}-{secrets.token_hex(n_bytes)}"


class RuntimeBase:
    """Services + in-process state. The route logic lives in the mixins (sessions, safety, ...)."""

    def __init__(
        self,
        *,
        gateway: MemoryGateway,
        notifier: Notifier,
        speech: SpeechLadder,
        intent: IntentLadder,
        fake: bool,
        state_dir: Path | None = None,
        notebook_dir: Path | None = None,
        metrics_dir: Path | None = None,
        wall_clock: WallClock | None = None,
    ) -> None:
        self.gateway = gateway
        self.notifier = notifier
        self.speech = speech
        self.intent = intent
        self.fake = fake
        self.state_dir = state_dir or STATE_DIR
        self.notebook_dir = notebook_dir or NOTEBOOK_DIR
        self.metrics_dir = metrics_dir or METRICS_DIR
        self.wall_clock: WallClock = wall_clock or _utc_now
        self.demo = DemoSelection()
        self._started = False
        self._closed = False
        self._background: set[asyncio.Task[Any]] = set()
        self._init_state()

    # -- construction ------------------------------------------------------------------------

    @classmethod
    def from_settings(
        cls,
        settings: Settings | None = None,
        *,
        state_dir: Path | None = None,
        notebook_dir: Path | None = None,
        metrics_dir: Path | None = None,
        wall_clock: WallClock | None = None,
    ) -> RuntimeBase:
        """Fakes under SAHAY_FAKE_ALL=1 (tests, offline demo); real adapters otherwise. Nothing
        here touches the network: every real client connects lazily on first use."""
        settings = settings or get_settings()
        family = load_family()
        if settings.fake_all:
            adapter: Any = FakeMemory(clock=settings.clock, state_dir=state_dir or STATE_DIR)
        else:
            from app.memory.hindsight_adapter import HindsightAdapter

            adapter = HindsightAdapter.from_settings(settings)
        return cls(
            gateway=MemoryGateway(adapter, settings),
            notifier=make_notifier(settings),
            speech=SpeechLadder.from_settings(settings, family),
            intent=IntentLadder.from_settings(settings, family),
            fake=settings.fake_all,
            state_dir=state_dir,
            notebook_dir=notebook_dir,
            metrics_dir=metrics_dir,
            wall_clock=wall_clock,
        )

    def _init_state(self) -> None:
        self.sessions: dict[str, LiveSession] = {}
        #: (elder, day) -> live scoreboard (seeded from the day's cached demo scoreboard)
        self.live_scoreboards: dict[tuple[str, int], Scoreboard] = {}
        self.checks: dict[str, CheckRecord] = {}
        self.approvals: dict[str, ApprovalRecord] = {}
        self.approval_by_key: dict[tuple[str, str, str | None, int | None], str] = {}
        #: (elder, session_id or thread_id or check_id) that already sent a family alert
        self.alerted: set[tuple[str, str]] = set()
        #: (elder, scope) -> own chips of the first STOP in that scope (one scam = one STOP)
        self.stop_scopes: dict[tuple[str, str], list[Chip]] = {}
        self.stop_flagged: dict[str, set[str]] = {}
        #: elder -> message thread ids that STOPPED (any later payment from them is a STOP)
        self.stop_threads: dict[str, set[str]] = {}
        self.approved_payees: dict[str, set[str]] = {}
        self.alerts: dict[str, list[Alert]] = {}
        self.consent_overrides: dict[str, Consent] = {}
        #: utterance_id -> a not-understood sentence's learnable phrase (POST /voice/learn)
        self.utterances: OrderedDict[str, Any] = OrderedDict()

    # -- dynamic settings --------------------------------------------------------------------

    @property
    def settings(self) -> Settings:
        return get_settings()

    @property
    def clock(self) -> SimClock:
        return self.settings.clock

    @property
    def family(self) -> Family:
        return load_family()

    def lines(self) -> LineBook:
        return LineBook.load(self.settings.feature_clips)

    # -- lookups -----------------------------------------------------------------------------

    def elder_or_404(self, elder_id: str) -> Elder:
        try:
            return self.family.elder(elder_id)
        except KeyError:
            raise NotFound(f"unknown elder {elder_id!r}") from None

    def session_or_404(self, session_id: str) -> LiveSession:
        s = self.sessions.get(session_id)
        if s is None:
            raise NotFound(f"unknown session {session_id!r}")
        return s

    def consent_for(self, elder: Elder) -> Consent:
        """The in-memory override (voice / dashboard) or the demo default from family.json."""
        return self.consent_overrides.get(elder.elder_id) or elder.consent

    def demo_now(self) -> datetime:
        return self.clock.at_day(self.demo.day)

    # -- memory: banks and scoreboards -------------------------------------------------------

    def banks_for(self, elder_id: str, day: int, memory: MemoryMode) -> list[str]:
        """CONTRACTS 9 "Which banks per session": none when OFF; else the day's demo bank (if
        built), the live bank, the family bank and (FEATURE_COMMUNITY) the community bank."""
        if memory == "off":
            return []
        banks = [b for b in (demo_bank_for(elder_id, day), live_bank_id(elder_id)) if b]
        banks.append(family_bank_id(self.family.family_id))
        if self.settings.feature_community:
            banks.append(COMMUNITY_BANK)
        return banks

    def seed_scoreboard(self, elder_id: str, day: int) -> Scoreboard:
        """The day's cached demo scoreboard (read-only file), or a fresh learner if none is built."""
        bank = demo_bank_for(elder_id, day)
        if bank is None:
            return Scoreboard(elder_id=elder_id)
        return load_scoreboard(bank, elder_id, self.state_dir)

    def live_scoreboard(self, elder_id: str, day: int) -> Scoreboard:
        """Live state is per (elder, day) (CONTRACTS 9): Beat 2 on Day 1 never changes Day 12."""
        key = (elder_id, day)
        sb = self.live_scoreboards.get(key)
        if sb is None:
            sb = self.seed_scoreboard(elder_id, day)
            self.live_scoreboards[key] = sb
        return sb

    def memory_source(self) -> MemorySource:
        """What a memory-ON request is served from: the fake or a keyed Hindsight -> hindsight;
        no key -> the cached scoreboard ("cache", the memory-offline badge)."""
        if self.fake or self.settings.hindsight_api_key:
            return "hindsight"
        return "cache"

    # -- demo state --------------------------------------------------------------------------

    def demo_state(self) -> DemoState:
        d = self.demo
        on = d.memory == "on"
        return DemoState(
            elder_id=d.elder_id,
            day=d.day,
            memory=d.memory,
            sim_now=self.clock.at_day(d.day),
            demo_bank_id=demo_bank_for(d.elder_id, d.day) if on else None,
            live_bank_id=live_bank_id(d.elder_id) if on else None,
            banks=self.banks_for(d.elder_id, d.day, d.memory),
            source=self.memory_source() if on else "off",
            trusted_person=self.elder_or_404(d.elder_id).trusted_person,
        )

    def set_demo_state(self, req: DemoStateRequest) -> DemoState:
        """Bank ids, SimClock and scoreboard switch together: all three derive from (elder, day)."""
        if req.elder_id is not None:
            self.elder_or_404(req.elder_id)
            self.demo.elder_id = req.elder_id
        if req.day is not None:
            self.demo.day = req.day
        if req.memory is not None:
            self.demo.memory = req.memory
        return self.demo_state()

    async def reset(self) -> DemoResetResponse:
        """Director -> Reset: forget every LIVE bank and clear all in-process state. Demo banks are
        never touched (forget_bank refuses them). The judge's elder/day/memory choice is kept."""
        forgotten: list[str] = []
        for elder in self.family.elders:
            bank = live_bank_id(elder.elder_id)
            if await self.gateway.forget_bank(bank):
                forgotten.append(bank)
        self.gateway.reset()
        self.intent.clear_cache()
        self._init_state()
        return DemoResetResponse(reset=True, cleared=list(CLEARED_STORES), forgotten_banks=forgotten)

    # -- background work ---------------------------------------------------------------------

    def spawn(self, work: Coroutine[Any, Any, Any] | Awaitable[Any], label: str) -> None:
        """Run Telegram sends and best-effort retains off the request path: a STOP must never wait
        on Telegram, and a failure is logged by type name only (never a message body)."""

        async def runner() -> None:
            try:
                await work
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - background work must never crash the app
                log.warning("background task %s failed: %s", label, type(exc).__name__)

        task = asyncio.get_running_loop().create_task(runner())
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    async def drain(self) -> None:
        """Wait for every background task (tests, shutdown)."""
        while self._background:
            await asyncio.gather(*list(self._background), return_exceptions=True)

    # -- lifecycle ---------------------------------------------------------------------------

    def start(self) -> None:
        """Start Telegram long polling (needs a running loop: call from the FastAPI lifespan)."""
        if self._started:
            return
        self._started = True
        self.notifier.start_polling(self.on_decision)

    async def on_decision(self, approval_id: str, action: str, who: str) -> None:  # pragma: no cover
        raise NotImplementedError  # provided by the safety mixin

    async def aclose(self) -> None:
        """Stop polling, finish background sends and close every HTTP client."""
        if self._closed:
            return
        self._closed = True
        try:
            await self.notifier.stop()
        except Exception as exc:  # noqa: BLE001
            log.warning("notifier stop failed: %s", type(exc).__name__)
        await self.drain()
        closers = [
            getattr(self.gateway.adapter, "aclose", None),
            getattr(self.intent.llm, "aclose", None),
            *(getattr(engine, "aclose", None) for engine in self.speech.chain),
        ]
        for close in closers:
            if close is None:
                continue
            try:
                await close()
            except Exception as exc:  # noqa: BLE001
                log.warning("client close failed: %s", type(exc).__name__)
