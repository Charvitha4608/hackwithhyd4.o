"""FastAPI app: every route lives under /api (docs/CONTRACTS.md 7).

Run from backend/:  uv run uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import APP_VERSION, Settings, SimClock, get_settings
from app.contracts import HealthResponse, ServiceStatus

#: the exact service keys /api/health reports (the judge status bar reads these)
SERVICE_NAMES: tuple[str, ...] = ("groq", "sarvam", "whisper", "hindsight", "telegram")

FRONTEND_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]

app = FastAPI(title="Sahay API", version=APP_VERSION)
app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

router = APIRouter(prefix="/api")


def _service_keys(settings: Settings) -> dict[str, str | None]:
    """Which secret each service needs. Whisper runs on Groq, so it shares the Groq key."""
    return {
        "groq": settings.groq_api_key,
        "sarvam": settings.sarvam_api_key,
        "whisper": settings.groq_api_key,
        "hindsight": settings.hindsight_api_key,
        "telegram": settings.telegram_bot_token,
    }


def _service_status(name: str, key: str | None, settings: Settings) -> ServiceStatus:
    # Never put a key value in here: this goes straight to the browser.
    if settings.fake_all:
        return ServiceStatus(state="fake", rung="fake", detail="SAHAY_FAKE_ALL=1")
    if not key:
        return ServiceStatus(state="off", detail="no key in .env")
    rung = settings.groq_models[0] if name == "groq" and settings.groq_models else None
    return ServiceStatus(state="ok", rung=rung, detail="key present (not pinged yet)")


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Per-service status and fallback rung (drives the judge status bar). No network calls yet."""
    settings = get_settings()
    keys = _service_keys(settings)
    services = {name: _service_status(name, keys[name], settings) for name in SERVICE_NAMES}
    degraded = any(s.state == "down" for s in services.values())
    return HealthResponse(
        status="degraded" if degraded else "ok",
        version=APP_VERSION,
        fake_all=settings.fake_all,
        sim_now=SimClock(settings.sim_start_date).at_day(1),
        services=services,
        flags=settings.flags,
    )


app.include_router(router)
