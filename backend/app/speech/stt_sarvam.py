"""Sarvam Saaras speech-to-text: the primary rung for her Telugu (docs/CONTRACTS.md section 13).

Request shape (verified in the Gate 0 spike, 16 Dec, and docs.sarvam.ai on 17 Dec):
``POST https://api.sarvam.ai/speech-to-text``, header ``api-subscription-key``, multipart
``file`` + form fields ``model=saaras:v4``, ``mode`` (``transcribe`` or ``codemix``, never
``translate``: it turns the nickname "chinna" into "little one"), ``language_code`` (BCP-47 for
the language she chose, ``te-IN`` by default) and
``keyterms`` = ONE form field holding a JSON array (saaras:v4 only; max 50 terms x 64 chars).
Browser WebM is sent as plain ``audio/webm`` (without ``;codecs=opus``).

Errors (docs.sarvam.ai/api/errors-troubleshooting, read 17 Dec): the body is
``{"error": {"message", "code"}}``. Credits empty = HTTP 402, or error code
``insufficient_quota_error`` on ANY status (an older docs page listed it under 429), or
``seat_budget_exhausted_error`` (429; "waiting will not help, top up") -> ``SarvamCreditsEmpty``:
not a rate limit, so no short retry. Every other non-200 -> ``SttUnavailable`` (a plain 429 =
rate limit, short cooldown). The health board says "credits empty (HTTP <status> <code>)". The key
never appears in a message.
"""

from __future__ import annotations

import json
import time
from collections.abc import Sequence

import httpx

from app.config import SARVAM_STT_MODEL, Settings
from app.contracts import DEFAULT_LANGUAGE, Language
from app.data import Family, load_family
from app.health import HEALTH
from app.speech.base import SarvamCreditsEmpty, SttUnavailable, check_length, filename_for, plain_mime

SARVAM_STT_URL = "https://api.sarvam.ai/speech-to-text"
#: Saaras wants BCP-47 ("te-IN"), not the bare ISO code the rest of the app passes around.
LANGUAGE_CODES: dict[str, str] = {"te": "te-IN", "en": "en-IN", "hi": "hi-IN", "ta": "ta-IN", "kn": "kn-IN"}
LANGUAGE_CODE = LANGUAGE_CODES[DEFAULT_LANGUAGE]
AUTH_HEADER = "api-subscription-key"
#: a 30 s clip takes a few seconds to transcribe; the phone shows a filler sound meanwhile
SARVAM_TIMEOUT_S = 10.0
MAX_KEYTERMS = 50
MAX_KEYTERM_CHARS = 64


def family_keyterms(family: Family) -> list[str]:
    """Bias words for Saaras: "chinna" first, then every contact's romanised and Telugu-script
    aliases (both written by humans in family.json). English translations are left out: they are
    not what she says."""
    terms: list[str] = ["chinna"]
    for contact in family.contacts:
        for kind in ("romanised", "te"):
            terms.extend(contact.aliases.get(kind) or [])
    out: list[str] = []
    seen: set[str] = set()
    for t in terms:
        t = t.strip()
        if t and len(t) <= MAX_KEYTERM_CHARS and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out[:MAX_KEYTERMS]


#: error codes that mean "money, not speed": top up, retrying will not help
CREDITS_EMPTY_CODES = frozenset({"insufficient_quota_error", "seat_budget_exhausted_error"})


def _error_code(resp: httpx.Response) -> str | None:
    try:
        err = resp.json().get("error")
    except (ValueError, AttributeError):
        return None
    code = err.get("code") if isinstance(err, dict) else None
    return code if isinstance(code, str) else None


def is_credits_empty(status: int, code: str | None) -> bool:
    """CONTRACTS 13: HTTP 402, or a credits error code on any status (402 or 429)."""
    return status == 402 or (code in CREDITS_EMPTY_CODES)


def credits_detail(status: int, code: str | None) -> str:
    """Health-board text; always starts with "credits empty" (warmup and the status bar match it)."""
    return f"credits empty (HTTP {status}{' ' + code if code else ''})"


class SarvamSTT:
    name = "sarvam"

    def __init__(
        self,
        settings: Settings,
        http: httpx.AsyncClient | None = None,
        *,
        keyterms: Sequence[str] | None = None,
    ) -> None:
        self._settings = settings
        self._http = http
        self._owns_http = http is None
        self.keyterms = list(keyterms) if keyterms is not None else family_keyterms(load_family())

    @property
    def ready(self) -> bool:
        return bool(self._settings.sarvam_api_key)

    async def aclose(self) -> None:
        if self._owns_http and self._http is not None:
            await self._http.aclose()
            self._http = None

    def form_fields(self, language: Language = DEFAULT_LANGUAGE) -> dict[str, str]:
        fields = {
            "model": SARVAM_STT_MODEL,
            "mode": self._settings.sarvam_stt_mode,
            "language_code": LANGUAGE_CODES.get(language, LANGUAGE_CODE),
        }
        if self.keyterms:
            fields["keyterms"] = json.dumps(self.keyterms[:MAX_KEYTERMS], ensure_ascii=False)
        return fields

    async def transcribe(self, audio: bytes, mime: str, *, language: Language = DEFAULT_LANGUAGE) -> str:
        key = self._settings.sarvam_api_key
        if not key:
            raise SttUnavailable("off", "no SARVAM_API_KEY")
        check_length(audio, mime)
        kind = plain_mime(mime)
        if self._http is None:
            self._http = httpx.AsyncClient()
        started = time.perf_counter()
        try:
            resp = await self._http.post(
                SARVAM_STT_URL,
                headers={AUTH_HEADER: key},
                data=self.form_fields(language),
                files={"file": (filename_for(kind), audio, kind)},
                timeout=SARVAM_TIMEOUT_S,
            )
        except httpx.TimeoutException as exc:
            HEALTH.report("sarvam", "down", detail="timeout")
            raise SttUnavailable("timeout", f"no answer within {SARVAM_TIMEOUT_S:g} s") from exc
        except httpx.HTTPError as exc:
            HEALTH.report("sarvam", "down", detail=f"network ({type(exc).__name__})")
            raise SttUnavailable("network", type(exc).__name__) from exc
        latency = int((time.perf_counter() - started) * 1000)
        code = _error_code(resp)
        if is_credits_empty(resp.status_code, code):
            detail = credits_detail(resp.status_code, code)
            HEALTH.report("sarvam", "down", rung="credits_empty", detail=detail, latency_ms=latency)
            raise SarvamCreditsEmpty(f"Sarvam {detail}")
        if resp.status_code != 200:
            cooldown = 30.0 if resp.status_code == 429 else 0.0
            HEALTH.report("sarvam", "down", detail=f"HTTP {resp.status_code}", latency_ms=latency)
            raise SttUnavailable(str(resp.status_code), f"Sarvam answered HTTP {resp.status_code}", cooldown_s=cooldown)
        try:
            transcript = resp.json()["transcript"]
        except (ValueError, KeyError, TypeError) as exc:
            HEALTH.report("sarvam", "down", detail="unexpected answer shape", latency_ms=latency)
            raise SttUnavailable("bad_json", "no 'transcript' in Sarvam's answer") from exc
        if not isinstance(transcript, str):
            raise SttUnavailable("bad_json", "'transcript' is not text")
        HEALTH.report("sarvam", "ok", rung=SARVAM_STT_MODEL, latency_ms=latency)
        return transcript.strip()
