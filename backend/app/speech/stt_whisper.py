"""Groq Whisper speech-to-text: the fallback rung when Sarvam is down or out of credits.

``POST https://api.groq.com/openai/v1/audio/transcriptions`` (multipart): ``file``,
``model=settings.whisper_model``, ``language`` (the bare ISO code she chose, Telugu by default;
forcing one language improves accuracy and latency per Groq's docs), ``response_format=json``
(answer ``{"text": ...}``), ``temperature=0``.
Uses the Groq key; a 429 here shares the organisation's limits with intent classification.
"""

from __future__ import annotations

import time

import httpx

from app.config import Settings
from app.contracts import DEFAULT_LANGUAGE, Language
from app.health import HEALTH
from app.llm.intent import parse_retry_after
from app.speech.base import SttUnavailable, filename_for, plain_mime

WHISPER_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
WHISPER_TIMEOUT_S = 10.0
#: Groq free-tier upload limit
WHISPER_MAX_BYTES = 25 * 1024 * 1024


class WhisperSTT:
    name = "whisper"

    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._http = http
        self._owns_http = http is None

    @property
    def ready(self) -> bool:
        return bool(self._settings.groq_api_key)

    async def aclose(self) -> None:
        if self._owns_http and self._http is not None:
            await self._http.aclose()
            self._http = None

    def form_fields(self, language: Language = DEFAULT_LANGUAGE) -> dict[str, str]:
        return {
            "model": self._settings.whisper_model,
            "language": language,
            "response_format": "json",
            "temperature": "0",
        }

    async def transcribe(self, audio: bytes, mime: str, *, language: Language = DEFAULT_LANGUAGE) -> str:
        key = self._settings.groq_api_key
        if not key:
            raise SttUnavailable("off", "no GROQ_API_KEY")
        if len(audio) > WHISPER_MAX_BYTES:
            raise SttUnavailable("too_big", "audio larger than Groq's 25 MB upload limit")
        kind = plain_mime(mime)
        if self._http is None:
            self._http = httpx.AsyncClient()
        started = time.perf_counter()
        try:
            resp = await self._http.post(
                WHISPER_URL,
                headers={"Authorization": f"Bearer {key}"},
                data=self.form_fields(language),
                files={"file": (filename_for(kind), audio, kind)},
                timeout=WHISPER_TIMEOUT_S,
            )
        except httpx.TimeoutException as exc:
            HEALTH.report("whisper", "down", detail="timeout")
            raise SttUnavailable("timeout", f"no answer within {WHISPER_TIMEOUT_S:g} s") from exc
        except httpx.HTTPError as exc:
            HEALTH.report("whisper", "down", detail=f"network ({type(exc).__name__})")
            raise SttUnavailable("network", type(exc).__name__) from exc
        latency = int((time.perf_counter() - started) * 1000)
        if resp.status_code == 429:
            wait = parse_retry_after(resp.headers.get("retry-after"))
            HEALTH.report("whisper", "fallback", detail="rate limited (429)", latency_ms=latency)
            raise SttUnavailable("429", "Groq Whisper is rate limited", cooldown_s=wait if wait is not None else 60.0)
        if resp.status_code != 200:
            HEALTH.report("whisper", "down", detail=f"HTTP {resp.status_code}", latency_ms=latency)
            raise SttUnavailable(str(resp.status_code), f"Groq Whisper answered HTTP {resp.status_code}")
        try:
            text = resp.json()["text"]
        except (ValueError, KeyError, TypeError) as exc:
            HEALTH.report("whisper", "down", detail="unexpected answer shape", latency_ms=latency)
            raise SttUnavailable("bad_json", "no 'text' in Whisper's answer") from exc
        if not isinstance(text, str):
            raise SttUnavailable("bad_json", "'text' is not text")
        HEALTH.report("whisper", "ok", rung=self._settings.whisper_model, latency_ms=latency)
        return text.strip()
