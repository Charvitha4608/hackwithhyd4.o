"""Spoken lines: variant resolution and the audio/clip/subtitle fields of a Guidance item.

docs/CONTRACTS.md 1 (variants), 6 (audio_url / clip_url) and 13 (voice lines):
* variant: for a guidance item that concerns contact ``c``, line ``X`` becomes ``X__c`` if that
  row exists in data/voice_lines.csv, else stays ``X``.
* ``audio_url`` = ``/voice/<line_id>.mp3`` ONLY if the row is APPROVED (never play an unchecked
  line to a grandmother); else None = subtitle only.
* ``clip_url`` = ``/clips/<file>`` only if data/clip_map.json maps the line AND FEATURE_CLIPS is on.

``LineBook`` is a plain value object: the engine receives one and stays free of I/O.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from app.contracts import Action, Guidance, ResolvedLine
from app.data import VoiceLine, load_clip_map, load_voice_lines


@dataclass(frozen=True)
class LineBook:
    rows: Mapping[str, VoiceLine]
    clip_map: Mapping[str, str] = field(default_factory=dict)
    clips_enabled: bool = True

    @classmethod
    def load(cls, clips_enabled: bool = True) -> LineBook:
        return cls(rows=load_voice_lines(), clip_map=load_clip_map(), clips_enabled=clips_enabled)

    # -- lookups -------------------------------------------------------------

    def exists(self, line_id: str) -> bool:
        return line_id in self.rows

    def resolve(self, line_id: str, contact_id: str | None = None) -> str:
        """The per-contact variant ``line_id__contact`` if it exists, else ``line_id``."""
        if "__" in line_id:
            return line_id
        if contact_id:
            variant = f"{line_id}__{contact_id}"
            if variant in self.rows:
                return variant
        return line_id

    def audio_url(self, line_id: str) -> str | None:
        row = self.rows.get(line_id)
        if row is None or not row.approved:
            return None
        file = row.audio_file or f"voice/{line_id}.mp3"
        return "/" + file.lstrip("/")

    def clip_url(self, line_id: str) -> str | None:
        if not self.clips_enabled:
            return None
        file = self.clip_map.get(line_id)
        return f"/clips/{file}" if file else None

    def subtitle(self, line_id: str) -> str | None:
        row = self.rows.get(line_id)
        return row.en_subtitle if row else None

    # -- builders ------------------------------------------------------------

    def guidance(
        self,
        action: Action,
        line_id: str | None,
        *,
        variant_for: str | None = None,
        hint_level: int = 0,
        wait_ms_before_hint: int | None = 0,
        **fields: Any,
    ) -> Guidance:
        """A Guidance item with the line resolved (variant for ``variant_for``) and its
        audio_url / clip_url / subtitle_en filled. ``line_id=None`` = a silent item."""
        resolved = self.resolve(line_id, variant_for) if line_id else None
        if resolved is not None and resolved not in self.rows:
            raise KeyError(f"line {resolved!r} is not in data/voice_lines.csv")
        return Guidance(
            action=action,
            line_id=resolved,
            audio_url=self.audio_url(resolved) if resolved else None,
            clip_url=self.clip_url(resolved) if resolved else None,
            subtitle_en=self.subtitle(resolved) if resolved else None,
            hint_level=hint_level,
            wait_ms_before_hint=wait_ms_before_hint,
            **fields,
        )

    def resolved_line(self, requested_id: str, contact_id: str | None) -> ResolvedLine:
        """For GET /voice/lines: lines the frontend plays on its own (variant-resolved)."""
        line_id = self.resolve(requested_id, contact_id)
        if line_id not in self.rows:
            raise KeyError(f"line {requested_id!r} is not in data/voice_lines.csv")
        return ResolvedLine(
            requested_id=requested_id,
            line_id=line_id,
            audio_url=self.audio_url(line_id),
            clip_url=self.clip_url(line_id),
            subtitle_en=self.subtitle(line_id),
        )
