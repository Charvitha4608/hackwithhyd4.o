"""Shared speech-to-text pieces: the engine interface, typed errors and audio helpers.

Why the local 30 s check: Sarvam's synchronous endpoint takes at most 30 s of audio. Spending a
network round-trip (and credits) to learn that is wasteful, so we read the duration from the
container header when we can (WAV always; WebM when the browser wrote a Duration element,
which MediaRecorder often does not) and also cap the size, since a spoken command is short.
"""

from __future__ import annotations

import io
import struct
import wave
from typing import Protocol, runtime_checkable

from app.contracts import DEFAULT_LANGUAGE, Language

#: Sarvam synchronous speech-to-text limit
MAX_AUDIO_SECONDS = 30.0
#: ~30 s of browser Opus at 128 kbit/s is ~480 KB; 2 MB leaves room for higher bitrates
MAX_AUDIO_BYTES = 2 * 1024 * 1024

_MIME_EXT = {
    "audio/webm": "webm",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/wave": "wav",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/mp4": "m4a",
    "audio/ogg": "ogg",
    "audio/opus": "opus",
    "audio/flac": "flac",
    "audio/aac": "aac",
}


class SttError(Exception):
    """Base class. ``code`` is a short tag for ``path_used`` ("402", "timeout", "too_long"...).
    ``cooldown_s``: how long the ladder should skip this engine afterwards (0 = try next time)."""

    def __init__(self, code: str, message: str = "", *, cooldown_s: float = 0.0) -> None:
        super().__init__(message or code)
        self.code = code
        self.cooldown_s = cooldown_s


class SttUnavailable(SttError):
    """No key, network, timeout, non-200, or an answer that is not shaped like the docs say."""


class SarvamCreditsEmpty(SttError):
    """HTTP 402, or error code insufficient_quota_error / seat_budget_exhausted_error on any status
    (402 or 429): Sarvam credits are used up. Not a rate limit: retrying will not help, so the
    ladder skips Sarvam for a long while. ``code`` stays "402" (path_used "stt:sarvam:402")."""

    def __init__(self, message: str = "Sarvam credits are empty (HTTP 402)") -> None:
        super().__init__("402", message, cooldown_s=600.0)


class AudioTooLong(SttError):
    def __init__(self, seconds: float | None, size: int) -> None:
        what = f"{seconds:.1f} s" if seconds is not None else f"{size} bytes"
        super().__init__("too_long", f"audio too long for a spoken command ({what})")


@runtime_checkable
class SpeechToText(Protocol):
    #: short engine name used in path_used ("stt:<name>") and HEALTH ("sarvam", "whisper", "fake")
    name: str

    @property
    def ready(self) -> bool:
        """False when the engine cannot be called at all (no API key)."""
        ...

    async def transcribe(self, audio: bytes, mime: str, *, language: Language = DEFAULT_LANGUAGE) -> str:
        """``language`` is keyword-only with a default so every existing caller stays Telugu."""
        ...


def plain_mime(mime: str | None) -> str:
    """"audio/webm;codecs=opus" -> "audio/webm" (Sarvam wants the plain type)."""
    return (mime or "audio/webm").split(";", 1)[0].strip().lower() or "audio/webm"


def filename_for(mime: str) -> str:
    return f"speech.{_MIME_EXT.get(plain_mime(mime), 'webm')}"


def _wav_seconds(audio: bytes) -> float | None:
    try:
        with wave.open(io.BytesIO(audio)) as w:
            rate = w.getframerate()
            return w.getnframes() / rate if rate else None
    except (wave.Error, EOFError, struct.error):
        return None


def _ebml_vint(data: bytes, pos: int) -> tuple[int, int] | None:
    """(value, length) of an EBML variable-size integer, marker bit removed."""
    if pos >= len(data):
        return None
    first = data[pos]
    length = 1
    mask = 0x80
    while length <= 8 and not (first & mask):
        mask >>= 1
        length += 1
    if length > 8 or pos + length > len(data):
        return None
    value = first & (mask - 1)
    for b in data[pos + 1 : pos + length]:
        value = (value << 8) | b
    return value, length


def _webm_seconds(audio: bytes) -> float | None:
    """Best effort: the Segment Info Duration (float, in TimecodeScale units). Only the header
    before the first Cluster is scanned, so audio payload bytes are never misread as a header."""
    head = audio[: audio.find(b"\x1f\x43\xb6\x75")] if b"\x1f\x43\xb6\x75" in audio[:65536] else audio[:4096]
    scale_ns = 1_000_000
    i = head.find(b"\x2a\xd7\xb1")  # TimecodeScale
    if i >= 0:
        size = _ebml_vint(head, i + 3)
        if size and 1 <= size[0] <= 8:
            start = i + 3 + size[1]
            raw = head[start : start + size[0]]
            if len(raw) == size[0]:
                scale_ns = int.from_bytes(raw, "big") or scale_ns
    j = head.find(b"\x44\x89")  # Duration
    if j < 0:
        return None
    size = _ebml_vint(head, j + 2)
    if not size or size[0] not in (4, 8):
        return None
    start = j + 2 + size[1]
    raw = head[start : start + size[0]]
    if len(raw) != size[0]:
        return None
    ticks = struct.unpack(">f" if size[0] == 4 else ">d", raw)[0]
    seconds = ticks * scale_ns / 1e9
    return seconds if seconds >= 0 else None


def audio_seconds(audio: bytes, mime: str) -> float | None:
    """Duration from the container header, or None if it cannot be read cheaply."""
    kind = plain_mime(mime)
    if kind in ("audio/wav", "audio/x-wav", "audio/wave"):
        return _wav_seconds(audio)
    if kind == "audio/webm":
        return _webm_seconds(audio)
    return None


def check_length(audio: bytes, mime: str, *, max_seconds: float = MAX_AUDIO_SECONDS) -> None:
    """Raise AudioTooLong for audio Sarvam's sync API would reject anyway."""
    seconds = audio_seconds(audio, mime)
    if (seconds is not None and seconds > max_seconds) or len(audio) > MAX_AUDIO_BYTES:
        raise AudioTooLong(seconds, len(audio))
