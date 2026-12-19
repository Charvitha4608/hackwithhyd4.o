"""The speech-in fallback ladder: Sarvam -> Groq Whisper -> None (picture tiles).

Why: on stage the mic must never dead-end. Each engine is tried in order; a failure is recorded
in ``path_used`` ("stt:sarvam:402") and the next engine is tried. An engine that failed with a
cooldown (402 credits empty: 10 min; 429: its retry-after) is skipped until the cooldown ends,
so an empty Sarvam wallet costs one request, not one per utterance. ``None`` as the transcript
means "show the picture tiles" (the route never reads anything back to her).
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence

import httpx

from app.config import Settings
from app.contracts import DEFAULT_LANGUAGE, Language
from app.data import Family, load_family
from app.speech.base import SpeechToText, SttError


class SpeechLadder:
    def __init__(self, chain: Sequence[SpeechToText], *, clock: Callable[[], float] = time.monotonic) -> None:
        if not chain:
            raise ValueError("the speech ladder needs at least one engine")
        self._chain = list(chain)
        self._clock = clock
        #: engine name -> monotonic time until which it is skipped
        self._cooldown_until: dict[str, float] = {}

    @classmethod
    def from_settings(
        cls, settings: Settings, family: Family | None = None, http: httpx.AsyncClient | None = None
    ) -> SpeechLadder:
        """Runtime factory: FakeSTT when SAHAY_FAKE_ALL=1, else Sarvam then Whisper."""
        if settings.fake_all:
            from app.speech.fake import FakeSTT

            return cls([FakeSTT()])
        from app.speech.stt_sarvam import SarvamSTT, family_keyterms
        from app.speech.stt_whisper import WhisperSTT

        fam = family if family is not None else load_family()
        return cls([SarvamSTT(settings, http, keyterms=family_keyterms(fam)), WhisperSTT(settings, http)])

    @property
    def chain(self) -> list[SpeechToText]:
        return list(self._chain)

    async def transcribe(
        self, audio: bytes, mime: str, *, language: Language = DEFAULT_LANGUAGE
    ) -> tuple[str | None, list[str]]:
        """(transcript or None, path_used) e.g. ("video call chinna", ["stt:sarvam"]) or
        (None, ["stt:sarvam:402", "stt:whisper:timeout", "stt:none"]). Every rung is asked for the
        same language, so a fallback never silently decodes her English with the Telugu model."""
        path: list[str] = []
        if not audio:
            return None, ["stt:none"]
        for engine in self._chain:
            now = self._clock()
            if self._cooldown_until.get(engine.name, 0.0) > now:
                path.append(f"stt:{engine.name}:wait")
                continue
            if not engine.ready:
                path.append(f"stt:{engine.name}:off")
                continue
            try:
                text = await engine.transcribe(audio, mime, language=language)
            except SttError as exc:
                if exc.cooldown_s > 0:
                    self._cooldown_until[engine.name] = now + exc.cooldown_s
                path.append(f"stt:{engine.name}:{exc.code}")
                continue
            if text.strip():
                path.append(f"stt:{engine.name}")
                return text.strip(), path
            path.append(f"stt:{engine.name}:empty")
        path.append("stt:none")
        return None, path
