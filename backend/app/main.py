"""FastAPI app: every route lives under /api (docs/CONTRACTS.md 7). Routes stay thin; the logic is
in ``app.runtime`` (one Runtime per process).

Run from backend/:  uv run uvicorn app.main:app --reload --port 8000

Privacy: no request body is ever logged here (``message_text`` in /safety/check is attacker text,
invariant 3). Errors are FastAPI's ``{"detail": ...}`` with a 4xx; a failing external service
never produces a 5xx because every service call goes through a fallback ladder.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import cast

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import APP_VERSION, get_settings
from app.contracts import (
    DEFAULT_LANGUAGE,
    LANGUAGES,
    ApprovalRequest,
    ApprovalStatus,
    ChartResponse,
    ClipSlotsResponse,
    Consent,
    ConsentRequest,
    DashboardResponse,
    DemoResetResponse,
    DemoState,
    DemoStateRequest,
    FamilyFactRequest,
    FamilyFactResponse,
    ForgetRequest,
    ForgetResponse,
    GuidanceResponse,
    HealthResponse,
    IntentTextRequest,
    Language,
    MemorySummaryResponse,
    NotebookResponse,
    SafetyCheckRequest,
    SafetyCheckResponse,
    ScamSmsRequest,
    ScamSmsResponse,
    SessionEndRequest,
    SessionEndResponse,
    SessionEvent,
    SessionStartRequest,
    SessionStartResponse,
    VoiceIntentResponse,
    VoiceLearnRequest,
    VoiceLearnResponse,
    VoiceLinesResponse,
)
from app.health import HEALTH, SERVICE_NAMES, public_snapshot  # noqa: F401 (SERVICE_NAMES re-exported for tests)
from app.runtime import RuntimeProblem, drop_runtime, get_runtime, peek_demo
from app.runtime.multipart import MultipartError, parse_form
from app.speech.base import MAX_AUDIO_BYTES

FRONTEND_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
#: multipart overhead allowed on top of the audio cap (boundaries, headers, elder_id)
FORM_OVERHEAD_BYTES = 64 * 1024


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Telegram long polling needs a running loop: start it here, stop it (and close every HTTP
    client) at shutdown."""
    rt = get_runtime()
    rt.start()
    try:
        yield
    finally:
        await rt.aclose()
        drop_runtime(rt)


app = FastAPI(title="Sahay API", version=APP_VERSION, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RuntimeProblem)
async def _runtime_problem(_request: Request, exc: RuntimeProblem) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


router = APIRouter(prefix="/api")


# ---------------------------------------------------------------------------
# Health + demo controls
# ---------------------------------------------------------------------------


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Per-service status and fallback rung (drives the judge status bar). No network calls.
    ``sim_now`` follows the demo state (Day toggle)."""
    settings = get_settings()
    services = public_snapshot(settings)
    degraded = any(s.state == "down" for s in services.values())
    return HealthResponse(
        status="degraded" if degraded else "ok",
        version=APP_VERSION,
        fake_all=settings.fake_all,
        sim_now=settings.clock.at_day(peek_demo().day),
        services=services,
        flags=settings.flags,
    )


@router.get("/demo/state", response_model=DemoState)
async def demo_state() -> DemoState:
    return get_runtime().demo_state()


@router.post("/demo/state", response_model=DemoState)
async def set_demo_state(body: DemoStateRequest) -> DemoState:
    return get_runtime().set_demo_state(body)


@router.post("/demo/reset", response_model=DemoResetResponse)
async def demo_reset() -> DemoResetResponse:
    return await get_runtime().reset()


@router.post("/demo/scam_sms", response_model=ScamSmsResponse)
async def demo_scam_sms(body: ScamSmsRequest | None = None) -> ScamSmsResponse:
    return get_runtime().scam_sms((body or ScamSmsRequest()).thread_id)


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------


@router.post("/session/start", response_model=SessionStartResponse)
async def session_start(body: SessionStartRequest) -> SessionStartResponse:
    return await get_runtime().session_start(body)


@router.post("/session/event", response_model=GuidanceResponse)
async def session_event(body: SessionEvent) -> GuidanceResponse:
    return await get_runtime().session_event(body)


@router.post("/session/end", response_model=SessionEndResponse)
async def session_end(body: SessionEndRequest) -> SessionEndResponse:
    return await get_runtime().session_end(body)


# ---------------------------------------------------------------------------
# Voice
# ---------------------------------------------------------------------------


@router.post("/voice/intent", response_model=VoiceIntentResponse)
async def voice_intent(request: Request) -> VoiceIntentResponse:
    """multipart: ``audio`` (WebM/Opus) + ``elder_id``, optional ``language`` (default Telugu).
    Parsed with the stdlib (no new deps)."""
    limit = MAX_AUDIO_BYTES + FORM_OVERHEAD_BYTES
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise HTTPException(status_code=413, detail="audio too long (max about 30 s)")
    body = await request.body()
    if len(body) > limit:
        raise HTTPException(status_code=413, detail="audio too long (max about 30 s)")
    try:
        form = parse_form(body, request.headers.get("content-type", ""))
    except MultipartError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    elder = form.get("elder_id")
    audio = form.get("audio")
    if elder is None or audio is None:
        raise HTTPException(status_code=422, detail="fields 'audio' and 'elder_id' are required")
    elder_id = elder.data.decode("utf-8", "replace").strip()
    chosen = form.get("language")
    language = chosen.data.decode("utf-8", "replace").strip().lower() if chosen else DEFAULT_LANGUAGE
    if language not in LANGUAGES:
        raise HTTPException(status_code=422, detail=f"unknown language {language!r}")
    return await get_runtime().voice_intent_audio(
        elder_id, audio.data, audio.content_type or "audio/webm", cast(Language, language)
    )


@router.post("/voice/intent_text", response_model=VoiceIntentResponse)
async def voice_intent_text(body: IntentTextRequest) -> VoiceIntentResponse:
    return await get_runtime().voice_intent_text(body.elder_id, body.text)


@router.post("/voice/learn", response_model=VoiceLearnResponse)
async def voice_learn(body: VoiceLearnRequest) -> VoiceLearnResponse:
    """She picked a person's picture tile after Sahay did not understand her: learn her words."""
    return await get_runtime().voice_learn(body)


@router.get("/voice/lines", response_model=VoiceLinesResponse)
async def voice_lines(elder_id: str = Query(...), ids: str = Query(...)) -> VoiceLinesResponse:
    return get_runtime().voice_lines(elder_id, ids)


@router.get("/voice/clip_slots", response_model=ClipSlotsResponse)
async def clip_slots() -> ClipSlotsResponse:
    return get_runtime().clip_slots()


# ---------------------------------------------------------------------------
# Safety + approvals
# ---------------------------------------------------------------------------


@router.post("/safety/check", response_model=SafetyCheckResponse)
async def safety_check(body: SafetyCheckRequest) -> SafetyCheckResponse:
    return await get_runtime().safety_check(body)


@router.post("/approval/request", response_model=ApprovalStatus)
async def approval_request(body: ApprovalRequest) -> ApprovalStatus:
    return get_runtime().approval_request(body.check_id)


@router.get("/approval/{approval_id}", response_model=ApprovalStatus)
async def approval_status(approval_id: str) -> ApprovalStatus:
    return get_runtime().approval_status(approval_id)


# ---------------------------------------------------------------------------
# Memory views, family, dashboard
# ---------------------------------------------------------------------------


@router.get("/notebook/{elder_id}", response_model=NotebookResponse)
async def notebook(elder_id: str) -> NotebookResponse:
    return get_runtime().notebook(elder_id)


@router.get("/memory/{elder_id}/summary", response_model=MemorySummaryResponse)
async def memory_summary(elder_id: str) -> MemorySummaryResponse:
    return get_runtime().memory_summary(elder_id)


@router.post("/memory/{elder_id}/forget", response_model=ForgetResponse)
async def memory_forget(elder_id: str, body: ForgetRequest) -> ForgetResponse:
    return await get_runtime().forget(elder_id, body.session_id)


@router.post("/memory/{elder_id}/consent", response_model=Consent)
async def memory_consent(elder_id: str, body: ConsentRequest) -> Consent:
    return get_runtime().set_consent(elder_id, body)


@router.post("/family/{family_id}/fact", response_model=FamilyFactResponse)
async def family_fact(family_id: str, body: FamilyFactRequest) -> FamilyFactResponse:
    return await get_runtime().family_fact(family_id, body)


@router.get("/dashboard/{elder_id}", response_model=DashboardResponse)
async def dashboard(elder_id: str) -> DashboardResponse:
    return get_runtime().dashboard(elder_id)


@router.get("/metrics/chart", response_model=ChartResponse)
async def metrics_chart() -> ChartResponse:
    return get_runtime().chart()


app.include_router(router)
