"""Per-service status for GET /api/health (the judge status bar). In-process only.

Every adapter reports what just happened (``HEALTH.report("groq", "fallback", rung=...)``); the
route shows the latest report per service, or a default derived from the keys if nothing has
been reported yet. Never put a key value in ``detail``: it goes straight to the browser.
"""

from __future__ import annotations

import threading

from app.config import Settings
from app.contracts import ServiceState, ServiceStatus

SERVICE_NAMES: tuple[str, ...] = ("groq", "sarvam", "whisper", "hindsight", "telegram")


def _service_keys(settings: Settings) -> dict[str, str | None]:
    """Which secret each service needs. Whisper runs on Groq, so it shares the Groq key."""
    return {
        "groq": settings.groq_api_key,
        "sarvam": settings.sarvam_api_key,
        "whisper": settings.groq_api_key,
        "hindsight": settings.hindsight_api_key,
        "telegram": settings.telegram_bot_token,
    }


def default_status(name: str, settings: Settings) -> ServiceStatus:
    if settings.fake_all:
        return ServiceStatus(state="fake", rung="fake", detail="SAHAY_FAKE_ALL=1")
    key = _service_keys(settings).get(name)
    if not key:
        return ServiceStatus(state="off", detail="no key in .env")
    rung = settings.groq_models[0] if name == "groq" and settings.groq_models else None
    return ServiceStatus(state="ok", rung=rung, detail="key present (not pinged yet)")


class HealthBoard:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._latest: dict[str, ServiceStatus] = {}

    def report(
        self,
        service: str,
        state: ServiceState,
        *,
        rung: str | None = None,
        detail: str | None = None,
        latency_ms: int | None = None,
    ) -> None:
        status = ServiceStatus(state=state, rung=rung, detail=(detail or None) and detail[:200], latency_ms=latency_ms)
        with self._lock:
            self._latest[service] = status

    def snapshot(self, settings: Settings) -> dict[str, ServiceStatus]:
        with self._lock:
            latest = dict(self._latest)
        out: dict[str, ServiceStatus] = {}
        for name in SERVICE_NAMES:
            reported = latest.get(name)
            if settings.fake_all:
                # offline mode always shows "fake", whatever was reported
                out[name] = default_status(name, settings)
            else:
                out[name] = reported or default_status(name, settings)
        for name, status in latest.items():
            out.setdefault(name, status)
        return out

    def reset(self) -> None:
        with self._lock:
            self._latest.clear()


def public_rung(name: str, rung: str | None, settings: Settings) -> str | None:
    """The rung as the browser may see it: model ids become "main model" / "backup model N".

    The status bar names each service by what it does; vendor and model ids stay server-side
    (logs and HEALTH keep the real id for tests and debugging)."""
    if rung is None:
        return None
    if name == "groq" and rung in settings.groq_models:
        index = settings.groq_models.index(rung)
        return "main model" if index == 0 else f"backup model {index}"
    if "/" in rung:
        return "model"
    return rung


def public_snapshot(settings: Settings) -> dict[str, ServiceStatus]:
    """HEALTH.snapshot() with public rung names, for GET /api/health."""
    return {
        name: status.model_copy(update={"rung": public_rung(name, status.rung, settings)})
        for name, status in HEALTH.snapshot(settings).items()
    }


#: the process-wide board
HEALTH = HealthBoard()
