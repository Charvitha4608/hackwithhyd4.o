"""Settings, feature flags and the simulated clock (AGENTS.md 5.9, docs/CONTRACTS.md 12 + 14).

* Settings come only from environment variables. ``REPO_ROOT/.env`` is loaded once at import
  if it exists (it never overrides real environment variables and is never required).
* Secrets are ``repr=False``: printing or logging a Settings object never shows a key.
* ``SimClock`` is pure: it never reads the wall clock. Engine and safety code receive ``now``
  as an argument; this class is how routes and scripts compute it.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

#: backend/app/config.py -> parents[2] is the repository root
REPO_ROOT: Path = Path(__file__).resolve().parents[2]
BACKEND_DIR: Path = REPO_ROOT / "backend"
DATA_DIR: Path = REPO_ROOT / "data"
DOCS_DIR: Path = REPO_ROOT / "docs"

APP_VERSION = "0.1.0"

_ENV_FILE = REPO_ROOT / ".env"
if _ENV_FILE.is_file():
    # override=False: a variable already set in the real environment always wins.
    load_dotenv(_ENV_FILE, override=False)

# ---------------------------------------------------------------------------
# Defaults (mirrored in .env.example)
# ---------------------------------------------------------------------------

DEFAULT_GROQ_MODELS: tuple[str, ...] = (
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3.8-27b",
)
DEFAULT_SIM_START_DATE = "2026-11-25"
#: Hindsight Cloud API (verified on docs.hindsight.ai/cloud, 16 Dec 2026)
DEFAULT_HINDSIGHT_BASE_URL = "https://api.hindsight.ai"
DEFAULT_APPROVAL_TIMEOUT_S = 3600
GROQ_TIMEOUT_S = 4.0
#: Sarvam speech-to-text (docs/CONTRACTS.md 13): saaras:v4, never "translate" on the main path
SARVAM_STT_MODEL = "saaras:v4"
DEFAULT_SARVAM_STT_MODE = "transcribe"
SARVAM_STT_MODES: frozenset[str] = frozenset({"transcribe", "codemix"})
#: Sarvam text-to-speech for scripts/render_voice_pack.py (voice picked by ear at Gate 0, H4)
DEFAULT_SARVAM_TTS_MODEL = "bulbul:v3"
DEFAULT_SARVAM_TTS_SPEAKER = "neha"
#: Groq Whisper fallback for speech-to-text, forced to Telugu
DEFAULT_WHISPER_MODEL = "whisper-large-v3"

#: env var -> default. Day 3 features default on and are switched off at the freeze if unfinished.
FEATURE_DEFAULTS: dict[str, bool] = {
    "FEATURE_COMMUNITY": True,
    "FEATURE_SOFT_LOCK_L0": False,
    "FEATURE_UNSEEN_APP": False,
    "FEATURE_APPROVAL": True,
    "FEATURE_PRACTICE": True,
    "FEATURE_PROMISES": True,
    "FEATURE_CLIPS": True,
    "FEATURE_NOTEBOOK": True,
    "FEATURE_RUSTY": False,
    #: "stop switch" task (turn off a phone setting); while off, intent stop_switch -> unknown
    "FEATURE_STOP_SWITCH": False,
}

_TRUTHY = frozenset({"1", "true", "yes", "on"})


def _env_str(name: str) -> str | None:
    """The env var stripped, or None if it is unset or blank."""
    raw = os.environ.get(name)
    if raw is None:
        return None
    raw = raw.strip()
    return raw or None


def _env_bool(name: str, default: bool) -> bool:
    raw = _env_str(name)
    if raw is None:
        return default
    return raw.lower() in _TRUTHY


def _env_int(name: str, default: int) -> int:
    raw = _env_str(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a whole number, got {raw!r}") from exc


def _env_date(name: str, default: str) -> date:
    raw = _env_str(name) or default
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a date like 2026-11-25, got {raw!r}") from exc


def _env_list(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = _env_str(name)
    if raw is None:
        return default
    items = tuple(part.strip() for part in raw.split(",") if part.strip())
    return items or default


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Settings:
    # modes
    fake_all: bool = False
    allow_demo_bank_writes: bool = False

    # feature flags (docs/CONTRACTS.md 14)
    feature_community: bool = FEATURE_DEFAULTS["FEATURE_COMMUNITY"]
    feature_soft_lock_l0: bool = FEATURE_DEFAULTS["FEATURE_SOFT_LOCK_L0"]
    feature_unseen_app: bool = FEATURE_DEFAULTS["FEATURE_UNSEEN_APP"]
    feature_approval: bool = FEATURE_DEFAULTS["FEATURE_APPROVAL"]
    feature_practice: bool = FEATURE_DEFAULTS["FEATURE_PRACTICE"]
    feature_promises: bool = FEATURE_DEFAULTS["FEATURE_PROMISES"]
    feature_clips: bool = FEATURE_DEFAULTS["FEATURE_CLIPS"]
    feature_notebook: bool = FEATURE_DEFAULTS["FEATURE_NOTEBOOK"]
    feature_rusty: bool = FEATURE_DEFAULTS["FEATURE_RUSTY"]
    feature_stop_switch: bool = FEATURE_DEFAULTS["FEATURE_STOP_SWITCH"]

    # Groq (intent classification only)
    groq_models: tuple[str, ...] = DEFAULT_GROQ_MODELS
    groq_timeout_s: float = GROQ_TIMEOUT_S
    whisper_model: str = DEFAULT_WHISPER_MODEL

    # Sarvam
    sarvam_stt_mode: str = DEFAULT_SARVAM_STT_MODE
    sarvam_tts_model: str = DEFAULT_SARVAM_TTS_MODEL
    sarvam_tts_speaker: str = DEFAULT_SARVAM_TTS_SPEAKER

    # secrets: repr=False so they never appear in logs, tracebacks or test output
    groq_api_key: str | None = field(default=None, repr=False)
    sarvam_api_key: str | None = field(default=None, repr=False)
    hindsight_api_key: str | None = field(default=None, repr=False)
    telegram_bot_token: str | None = field(default=None, repr=False)

    # service endpoints / ids
    hindsight_base_url: str = DEFAULT_HINDSIGHT_BASE_URL
    telegram_family_chat_id: str | None = field(default=None, repr=False)

    # simulated clock + approvals
    sim_start_date: date = date.fromisoformat(DEFAULT_SIM_START_DATE)
    approval_timeout_s: int = DEFAULT_APPROVAL_TIMEOUT_S

    @property
    def flags(self) -> dict[str, bool]:
        """All FEATURE_* flags by env var name (for /health, the judge panel and tests)."""
        return {name: getattr(self, name.lower()) for name in FEATURE_DEFAULTS}

    @property
    def clock(self) -> SimClock:
        return SimClock(self.sim_start_date)


def _stt_mode(raw: str | None) -> str:
    """transcribe | codemix only: "translate" can turn the nickname "chinna" into "little one"."""
    if raw is None:
        return DEFAULT_SARVAM_STT_MODE
    mode = raw.lower()
    if mode not in SARVAM_STT_MODES:
        raise ValueError(f"SARVAM_STT_MODE must be one of {sorted(SARVAM_STT_MODES)}, got {raw!r}")
    return mode


def load_settings() -> Settings:
    """Build Settings from os.environ (plus REPO_ROOT/.env, loaded once at import)."""
    flags = {name.lower(): _env_bool(name, default) for name, default in FEATURE_DEFAULTS.items()}
    return Settings(
        fake_all=_env_bool("SAHAY_FAKE_ALL", False),
        allow_demo_bank_writes=_env_bool("ALLOW_DEMO_BANK_WRITES", False),
        **flags,
        groq_models=_env_list("GROQ_MODELS", DEFAULT_GROQ_MODELS),
        groq_timeout_s=GROQ_TIMEOUT_S,
        whisper_model=_env_str("WHISPER_MODEL") or DEFAULT_WHISPER_MODEL,
        sarvam_stt_mode=_stt_mode(_env_str("SARVAM_STT_MODE")),
        sarvam_tts_model=_env_str("SARVAM_TTS_MODEL") or DEFAULT_SARVAM_TTS_MODEL,
        sarvam_tts_speaker=_env_str("SARVAM_TTS_SPEAKER") or DEFAULT_SARVAM_TTS_SPEAKER,
        groq_api_key=_env_str("GROQ_API_KEY"),
        sarvam_api_key=_env_str("SARVAM_API_KEY"),
        hindsight_api_key=_env_str("HINDSIGHT_API_KEY"),
        telegram_bot_token=_env_str("TELEGRAM_BOT_TOKEN"),
        hindsight_base_url=_env_str("HINDSIGHT_BASE_URL") or DEFAULT_HINDSIGHT_BASE_URL,
        telegram_family_chat_id=_env_str("TELEGRAM_FAMILY_CHAT_ID"),
        sim_start_date=_env_date("SIM_START_DATE", DEFAULT_SIM_START_DATE),
        approval_timeout_s=_env_int("APPROVAL_TIMEOUT_S", DEFAULT_APPROVAL_TIMEOUT_S),
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached settings. Tests change env vars, then call ``get_settings.cache_clear()``."""
    return load_settings()


# ---------------------------------------------------------------------------
# Simulated clock (docs/CONTRACTS.md 12)
# ---------------------------------------------------------------------------

#: India Standard Time as a FIXED offset. No zoneinfo: Windows has no tz database and
#: tzdata is not an approved dependency. IST has no daylight saving, so this is exact.
IST = timezone(timedelta(hours=5, minutes=30), "IST")
#: every simulated day happens at 18:00 IST (Amma's Sunday-evening call routine)
SIM_HOUR = 18


@dataclass(frozen=True)
class SimClock:
    """Day N = start + (N - 1) days at 18:00 IST. Pure: never reads the wall clock."""

    start: date

    def __post_init__(self) -> None:
        if isinstance(self.start, datetime) or not isinstance(self.start, date):
            raise TypeError("SimClock.start must be a datetime.date (not a datetime)")

    def date_of_day(self, n: int) -> date:
        if isinstance(n, bool) or not isinstance(n, int):
            raise TypeError(f"day must be an int, got {n!r}")
        if n < 1:
            raise ValueError(f"days start at 1, got {n}")
        return self.start + timedelta(days=n - 1)

    def at_day(self, n: int) -> datetime:
        """The simulated 'now' for Day n: an aware datetime at 18:00 IST."""
        d = self.date_of_day(n)
        return datetime(d.year, d.month, d.day, SIM_HOUR, 0, 0, tzinfo=IST)

    def day_of(self, dt: datetime) -> int:
        """Which simulated day an aware datetime falls on (by its IST calendar date)."""
        if dt.tzinfo is None or dt.utcoffset() is None:
            raise ValueError("day_of needs a timezone-aware datetime")
        n = (dt.astimezone(IST).date() - self.start).days + 1
        if n < 1:
            raise ValueError(f"{dt.isoformat()} is before Day 1 ({self.start.isoformat()})")
        return n
