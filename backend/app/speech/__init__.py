"""Speech to text: Sarvam (primary) and Groq Whisper (fallback), plus a fake for tests."""

from app.speech.base import AudioTooLong, SarvamCreditsEmpty, SpeechToText, SttError, SttUnavailable
from app.speech.fake import FakeSTT
from app.speech.ladder import SpeechLadder
from app.speech.stt_sarvam import SarvamSTT
from app.speech.stt_whisper import WhisperSTT

__all__ = [
    "AudioTooLong",
    "FakeSTT",
    "SarvamCreditsEmpty",
    "SarvamSTT",
    "SpeechLadder",
    "SpeechToText",
    "SttError",
    "SttUnavailable",
    "WhisperSTT",
]
