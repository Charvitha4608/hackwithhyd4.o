"""FakeSTT: offline speech-to-text for tests, the replay simulator and SAHAY_FAKE_ALL=1.

Audio bytes ``b"text:<words>"`` transcribe to ``"<words>"``; anything else to ``""`` (silence).
That lets tests and the Director drive the whole voice path without a microphone or a network.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.contracts import DEFAULT_LANGUAGE, Language
from app.speech.base import SttError

FAKE_PREFIX = b"text:"


@dataclass
class FakeSTT:
    name: str = "fake"
    #: (audio length, mime) per call, so tests can assert what was (not) sent
    calls: list[tuple[int, str]] = field(default_factory=list)
    #: the language asked for per call, kept apart from ``calls`` so its shape stays stable
    languages: list[str] = field(default_factory=list)
    #: make every call raise this (to test the ladder's fallback)
    fail_with: SttError | None = None
    available: bool = True

    @property
    def ready(self) -> bool:
        return self.available

    async def transcribe(self, audio: bytes, mime: str, *, language: Language = DEFAULT_LANGUAGE) -> str:
        self.calls.append((len(audio), mime))
        self.languages.append(language)
        if self.fail_with is not None:
            raise self.fail_with
        if audio.startswith(FAKE_PREFIX):
            return audio[len(FAKE_PREFIX) :].decode("utf-8", errors="replace").strip()
        return ""

    async def aclose(self) -> None:
        """Nothing to close."""
