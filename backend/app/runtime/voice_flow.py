"""Voice routes: speech ladder -> intent ladder -> one confirm_intent item (CONTRACTS 7, 8).

Why the backend picks the confirm item: every intent is confirmed with a photo + tick/cross and
the transcript is never read back to her (AGENTS.md 7.6); the LLM only classifies her own words.

Learned words (memory ON, docs/CONTRACTS.md 8): when the ladder would end in picture tiles, a
phrase she taught Sahay earlier (by picking a tile) fills the gap ("intent:learned"), still
confirmed with a photo + tick. A not-understood sentence gets an ``utterance_id``; if she then
picks a person's tile, POST /voice/learn stores her phrase (numbers removed) in the live
scoreboard and retains one English line. The LLM's job is unchanged: it never sees the learned
table, and a learned word never makes a payee trusted or skips a safety rule.
"""

from __future__ import annotations

import re
from collections import OrderedDict
from dataclasses import dataclass

from app.contracts import (
    DEFAULT_LANGUAGE,
    LINE_ID_PATTERN,
    Chip,
    ClipSlot,
    ClipSlotsResponse,
    Language,
    VoiceIntentResponse,
    VoiceLearnRequest,
    VoiceLearnResponse,
    VoiceLinesResponse,
)
from app.data import load_voice_lines
from app.engine.learner import learn_word
from app.llm.keywords import learnable_phrase, match_learned, parse_amount
from app.llm.ladder import IntentOutcome
from app.memory.gateway import MEMORY_OFF_REASON
from app.runtime.core import new_id
from app.runtime.records import Invalid, NotFound
from app.runtime.views import ViewsMixin
from app.voice import confirm_guidance

#: not-understood sentences kept for /voice/learn (oldest dropped first)
MAX_UTTERANCES = 100
#: confidence reported for an answer that came from a learned phrase
LEARNED_CONFIDENCE = 0.7
_TASK_WORDS = {"video_call": "a video call", "send_money": "sending money"}


@dataclass(frozen=True)
class Utterance:
    """A sentence Sahay did not understand: who said it, on which simulated day, and the phrase
    that would be learned (normalised, no numbers). Never the raw transcript."""

    elder_id: str
    day: int
    phrase: str

_LINE_ID = re.compile(LINE_ID_PATTERN)
#: a GET /voice/lines request asks for a handful of lines (STOP 1930, promises, consent)
MAX_LINE_IDS = 40


class VoiceMixin(ViewsMixin):
    utterances: OrderedDict[str, Utterance]

    def _voice_response(self, elder_id: str, transcript: str | None, stt_path: list[str],
                        outcome: IntentOutcome) -> VoiceIntentResponse:
        outcome, chip = self._with_learned(elder_id, transcript, outcome)
        guidance = confirm_guidance(outcome, elder_id=elder_id, lines=self.lines(), family=self.family)
        if chip is not None and guidance.action == "confirm_intent":
            guidance = guidance.model_copy(update={"chips": [chip]})
        return VoiceIntentResponse(
            transcript=transcript,
            intent=outcome.intent,
            contact_id=outcome.contact_id,
            amount=outcome.amount,
            confidence=max(0.0, min(1.0, outcome.confidence)),
            path_used=[*stt_path, *outcome.path_used],
            guidance=guidance,
            utterance_id=self._remember_utterance(elder_id, transcript) if outcome.needs_tiles else None,
        )

    # -- learned words ---------------------------------------------------------------------

    def _with_learned(self, elder_id: str, transcript: str | None,
                      outcome: IntentOutcome) -> tuple[IntentOutcome, Chip | None]:
        """Fill a picture-tiles answer from a phrase she taught Sahay (memory ON only). Only when
        the ladder found no task, or found the SAME task but no person: a learned phrase never
        overrides what the ladder did understand."""
        if not outcome.needs_tiles or self.demo.memory == "off":
            return outcome, None
        sb = self.live_scoreboard(elder_id, self.demo.day)
        if not sb.words:
            return outcome, None
        phrase = match_learned(transcript, {k: (w.intent, w.contact_id) for k, w in sb.words.items()})
        if phrase is None:
            return outcome, None
        word = sb.words[phrase]
        contact = self.family.contact(word.contact_id)
        if contact is None or outcome.intent not in ("unknown", word.intent):
            return outcome, None
        amount = parse_amount(transcript or "") if word.intent == "send_money" else None
        learned = IntentOutcome(word.intent, contact.contact_id, amount, LEARNED_CONFIDENCE,  # type: ignore[arg-type]
                                [*outcome.path_used, "intent:learned"])
        chip = Chip(
            text=f'Learned from you: "{phrase}" means {_TASK_WORDS[word.intent]} with {contact.name_en}',
            source="own",
            proof_count=word.count,
            last_seen=word.last_seen,
        )
        return learned, chip

    def _remember_utterance(self, elder_id: str, transcript: str | None) -> str | None:
        """Keep the learnable phrase of a not-understood sentence for /voice/learn (memory ON)."""
        if self.demo.memory == "off":
            return None
        phrase = learnable_phrase(transcript)
        if phrase is None:
            return None
        utterance_id = new_id("utt", 8)
        self.utterances[utterance_id] = Utterance(elder_id=elder_id, day=self.demo.day, phrase=phrase)
        while len(self.utterances) > MAX_UTTERANCES:
            self.utterances.popitem(last=False)
        return utterance_id

    async def voice_learn(self, req: VoiceLearnRequest) -> VoiceLearnResponse:
        """POST /voice/learn: she picked ``contact_id``'s tile for ``intent`` after Sahay did not
        understand ``utterance_id``. One-shot: the utterance is used up either way."""
        elder = self.elder_or_404(req.elder_id)
        contact = self.family.contact(req.contact_id)
        if contact is None:
            raise NotFound(f"unknown contact {req.contact_id!r}")
        utt = self.utterances.get(req.utterance_id)
        if utt is None or utt.elder_id != elder.elder_id:
            raise NotFound(f"unknown utterance {req.utterance_id!r}")
        del self.utterances[req.utterance_id]
        if self.demo.memory == "off":
            return VoiceLearnResponse(learned=False, reason_not_learned=MEMORY_OFF_REASON)
        now = self.clock.at_day(utt.day)
        learn_word(self.live_scoreboard(elder.elder_id, utt.day), utt.phrase, req.intent, contact.contact_id,
                   on=now.date())
        line = (f'{elder.display_en} said "{utt.phrase}" and chose {contact.name_en} ({contact.contact_id}) '
                f"for {_TASK_WORDS[req.intent]}; next time Sahay understands these words.")
        outcome = await self.gateway.retain_word(elder.elder_id, line, intent=req.intent,
                                                 contact_id=contact.contact_id, now=now, memory="on")
        return VoiceLearnResponse(learned=True, phrase=utt.phrase, line=outcome.line if outcome.retained else None,
                                  reason_not_learned=None)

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
