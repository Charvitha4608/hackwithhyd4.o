"""Voice routes: speech ladder -> intent ladder -> one confirm_intent item (CONTRACTS 7, 8).

Why the backend picks the confirm item: every intent is confirmed with a photo + tick/cross and
the transcript is never read back to her (AGENTS.md 7.6); the LLM only classifies her own words.
"""

from __future__ import annotations

import re

from app.contracts import (
    DEFAULT_LANGUAGE,
    LINE_ID_PATTERN,
    ClipSlot,
    ClipSlotsResponse,
    Language,
    VoiceIntentResponse,
    VoiceLinesResponse,
)
from app.data import load_voice_lines
from app.llm.ladder import IntentOutcome
from app.runtime.records import Invalid, NotFound
from app.runtime.views import ViewsMixin
from app.voice import confirm_guidance

_LINE_ID = re.compile(LINE_ID_PATTERN)
#: a GET /voice/lines request asks for a handful of lines (STOP 1930, promises, consent)
MAX_LINE_IDS = 40


class VoiceMixin(ViewsMixin):
    def _voice_response(self, elder_id: str, transcript: str | None, stt_path: list[str],
                        outcome: IntentOutcome) -> VoiceIntentResponse:
        guidance = confirm_guidance(outcome, elder_id=elder_id, lines=self.lines(), family=self.family)
        return VoiceIntentResponse(
            transcript=transcript,
            intent=outcome.intent,
            contact_id=outcome.contact_id,
            amount=outcome.amount,
            confidence=max(0.0, min(1.0, outcome.confidence)),
            path_used=[*stt_path, *outcome.path_used],
            guidance=guidance,
        )

    async def voice_intent_text(self, elder_id: str, text: str) -> VoiceIntentResponse:
        """Director "pretend she said..." and tests: the same ladder without the microphone."""
        self.elder_or_404(elder_id)
        outcome = await self.intent.understand(text, elder_id)
        return self._voice_response(elder_id, text, ["stt:text"], outcome)

    async def voice_intent_audio(
        self, elder_id: str, audio: bytes, mime: str, language: Language = DEFAULT_LANGUAGE
    ) -> VoiceIntentResponse:
        """Sarvam -> Whisper -> None (picture tiles). Never raises for a service failure."""
        self.elder_or_404(elder_id)
        transcript, stt_path = await self.speech.transcribe(audio, mime, language=language)
        outcome = await self.intent.understand(transcript, elder_id)
        return self._voice_response(elder_id, transcript, list(stt_path), outcome)

    def voice_lines(self, elder_id: str, ids_csv: str) -> VoiceLinesResponse:
        """Lines the frontend plays on its own, variant-resolved for the elder's trusted person."""
        elder = self.elder_or_404(elder_id)
        ids = [i.strip() for i in ids_csv.split(",") if i.strip()]
        if not ids:
            raise Invalid("ids must list at least one line id")
        if len(ids) > MAX_LINE_IDS:
            raise Invalid(f"at most {MAX_LINE_IDS} line ids per request")
        lines = self.lines()
        out = []
        for line_id in ids:
            if not _LINE_ID.match(line_id):
                raise Invalid(f"{line_id!r} is not a line id")
            try:
                out.append(lines.resolved_line(line_id, elder.trusted_person))
            except KeyError:
                raise NotFound(f"unknown line {line_id!r}") from None
        return VoiceLinesResponse(elder_id=elder_id, lines=out)

    def clip_slots(self) -> ClipSlotsResponse:
        """Rows of voice_lines.csv with a grandchild-clip slot (feature A, Record voice page)."""
        lines = self.lines()
        slots = []
        for row in load_voice_lines().values():
            if not row.clip_file:
                continue
            has_clip = row.line_id in lines.clip_map
            slots.append(ClipSlot(line_id=row.line_id, subtitle_en=row.en_subtitle or None,
                                  clip_file=row.clip_file, has_clip=has_clip,
                                  clip_url=lines.clip_url(row.line_id) if has_clip else None))
        return ClipSlotsResponse(slots=slots)
