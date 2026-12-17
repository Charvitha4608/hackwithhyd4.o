"""Read-only loaders for everything in data/ (task maps, voice lines, family, keywords, scams).

Every loader is cached: the files never change while the app runs. Tests that point a loader at
other files call ``clear_caches()``. Nothing here writes to disk.
"""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict

from app.config import DATA_DIR
from app.contracts import Consent, TaskMap

TASKS_DIR: Path = DATA_DIR / "tasks"
VOICE_LINES_CSV: Path = DATA_DIR / "voice_lines.csv"
CLIP_MAP_JSON: Path = DATA_DIR / "clip_map.json"
FAMILY_JSON: Path = DATA_DIR / "personas" / "family.json"
SAFETY_KEYWORDS_JSON: Path = DATA_DIR / "safety_keywords.json"
SCAM_MESSAGES_JSON: Path = DATA_DIR / "scam_messages.json"
COMMUNITY_SEED_MD: Path = DATA_DIR / "community_seed.md"
STATE_DIR: Path = DATA_DIR / "state"
NOTEBOOK_DIR: Path = DATA_DIR / "notebook"
METRICS_DIR: Path = DATA_DIR / "metrics"

APPROVED = "APPROVED"


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Task maps
# ---------------------------------------------------------------------------


@lru_cache(maxsize=None)
def load_tasks() -> dict[str, TaskMap]:
    """task_id -> TaskMap for every data/tasks/*.json."""
    tasks: dict[str, TaskMap] = {}
    for path in sorted(TASKS_DIR.glob("*.json")):
        task = TaskMap.model_validate(_read_json(path))
        tasks[task.task_id] = task
    return tasks


def load_task(task_id: str) -> TaskMap:
    """One task map. KeyError if there is no such task."""
    return load_tasks()[task_id]


# ---------------------------------------------------------------------------
# Family / personas
# ---------------------------------------------------------------------------


class _Data(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Elder(_Data):
    elder_id: str
    display_en: str
    photo: str
    usual_max_payment: int
    #: contact_id of the trusted person (STOP screen photo, approvals, line variants)
    trusted_person: str
    consent: Consent
    #: for family alert wording ("She's safe" / "He's safe")
    pronoun: str = "she"


class Contact(_Data):
    contact_id: str
    name_en: str
    relation_en: str
    photo: str
    #: drives safety rule R1 deterministically
    trusted_payee: bool
    #: {"te": [...], "romanised": [...], "translated": [...]}
    aliases: dict[str, list[str]]

    def all_aliases(self) -> list[str]:
        out = [self.contact_id.replace("_", " "), self.name_en]
        for words in self.aliases.values():
            out.extend(words)
        seen: set[str] = set()
        return [a for a in out if a and not (a.lower() in seen or seen.add(a.lower()))]


class Family(_Data):
    family_id: str
    elders: list[Elder]
    contacts: list[Contact]
    #: R2: big amount = amount > max(3 x usual_max_payment, approval_threshold)
    approval_threshold: int

    def elder(self, elder_id: str) -> Elder:
        for e in self.elders:
            if e.elder_id == elder_id:
                return e
        raise KeyError(f"unknown elder {elder_id!r}")

    def has_elder(self, elder_id: str) -> bool:
        return any(e.elder_id == elder_id for e in self.elders)

    def contact(self, contact_id: str | None) -> Contact | None:
        for c in self.contacts:
            if c.contact_id == contact_id:
                return c
        return None

    @property
    def contact_ids(self) -> list[str]:
        return [c.contact_id for c in self.contacts]

    @property
    def trusted_payees(self) -> frozenset[str]:
        return frozenset(c.contact_id for c in self.contacts if c.trusted_payee)


@lru_cache(maxsize=1)
def load_family() -> Family:
    raw = _read_json(FAMILY_JSON)
    return Family(
        family_id=raw["family_id"],
        elders=[Elder.model_validate(e) for e in raw["elders"]],
        contacts=[Contact.model_validate(c) for c in raw["contacts"]],
        approval_threshold=int(raw["family_alerts"]["approval_threshold"]),
    )


# ---------------------------------------------------------------------------
# Voice lines + grandchild clips
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class VoiceLine:
    line_id: str
    situation: str
    te_text: str
    en_subtitle: str
    status: str
    #: e.g. voice/vc_star_L0.mp3 (under frontend/public/)
    audio_file: str
    #: non-empty = this line has a grandchild-clip slot
    clip_file: str

    @property
    def approved(self) -> bool:
        return self.status == APPROVED


@lru_cache(maxsize=1)
def load_voice_lines() -> dict[str, VoiceLine]:
    with VOICE_LINES_CSV.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return {
        r["line_id"]: VoiceLine(
            line_id=r["line_id"],
            situation=r.get("situation") or "",
            te_text=r.get("te_text") or "",
            en_subtitle=r.get("en_subtitle") or "",
            status=(r.get("status") or "").strip(),
            audio_file=(r.get("audio_file") or "").strip(),
            clip_file=(r.get("clip_file") or "").strip(),
        )
        for r in rows
    }


@lru_cache(maxsize=1)
def load_clip_map() -> dict[str, str]:
    """line_id -> clip file name in frontend/public/clips/ (empty until EX records clips)."""
    raw = _read_json(CLIP_MAP_JSON)
    return {str(k): str(v) for k, v in (raw.get("clips") or {}).items()}


# ---------------------------------------------------------------------------
# Safety data
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def load_safety_keywords() -> dict[str, Any]:
    raw = _read_json(SAFETY_KEYWORDS_JSON)
    return {k: v for k, v in raw.items() if not k.startswith("_")}


@dataclass(frozen=True)
class ScamMessage:
    thread_id: str
    kind: str
    #: attacker-controlled for a scam: rules only, never an LLM, never retained/logged/sent
    text: str
    paylink_amount: int | None
    paylink_payee_masked: str | None
    expected_decision: str
    expected_rules: tuple[str, ...]


@lru_cache(maxsize=1)
def load_scam_messages() -> dict[str, ScamMessage]:
    out: dict[str, ScamMessage] = {}
    for m in _read_json(SCAM_MESSAGES_JSON)["messages"]:
        link = m.get("paylink") or None
        out[m["thread_id"]] = ScamMessage(
            thread_id=m["thread_id"],
            kind=m["kind"],
            text=m["text"],
            paylink_amount=int(link["amount"]) if link else None,
            paylink_payee_masked=link["payee_masked"] if link else None,
            expected_decision=m.get("expected_decision", ""),
            expected_rules=tuple(m.get("expected_rules") or ()),
        )
    return out


# ---------------------------------------------------------------------------
# Community seed (de-identified patterns)
# ---------------------------------------------------------------------------

_SEED_LINE = re.compile(r"^- \[(kc|safety):([A-Za-z0-9_,]+)\]\s+(.+)$")


@dataclass(frozen=True)
class CommunitySeedLine:
    #: set for [kc:<kc>] lines
    kc: str | None
    #: set for [safety:R3,R4] lines
    rules: tuple[str, ...]
    #: the pattern text (the tag prefix is not part of it)
    text: str

    @property
    def tags(self) -> list[str]:
        if self.kc:
            return [f"kc:{self.kc}", "source:community"]
        return [*(f"safety:{r}" for r in self.rules), "source:community"]


@lru_cache(maxsize=1)
def load_community_seed() -> list[CommunitySeedLine]:
    out: list[CommunitySeedLine] = []
    for line in COMMUNITY_SEED_MD.read_text(encoding="utf-8").splitlines():
        m = _SEED_LINE.match(line.strip())
        if not m:
            continue
        kind, value, text = m.groups()
        if kind == "kc":
            out.append(CommunitySeedLine(kc=value, rules=(), text=text.strip()))
        else:
            out.append(CommunitySeedLine(kc=None, rules=tuple(value.split(",")), text=text.strip()))
    return out


def community_kcs() -> frozenset[str]:
    """kcs that have at least one community observation (seed tag kc:<kc>)."""
    return frozenset(line.kc for line in load_community_seed() if line.kc)


def clear_caches() -> None:
    """Tests that swap data files call this."""
    for fn in (
        load_tasks,
        load_family,
        load_voice_lines,
        load_clip_map,
        load_safety_keywords,
        load_scam_messages,
        load_community_seed,
    ):
        fn.cache_clear()
