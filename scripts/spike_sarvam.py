"""Reality check 0.7 (Gate 0): Sarvam speech-to-text and voice samples for Telugu.

What it answers
  1. Does Sarvam's Saaras v4 understand the grandparents' Telugu recordings, and does the
     nickname "chinna" survive? Every recording in spikes/recordings/ is sent in the modes
     transcribe, codemix, translit and translate; the script prints what Sarvam heard, how long
     each answer took, and a per-mode count of recordings where the nickname survived. Gate 0 is
     judged over ALL recordings that got an answer (or only those named with --nickname-files)
     and needs at least 10 of them. Recordings that could not be sent or got no answer (too big,
     too long, empty ...) are not forgotten: for PASS they count as if the nickname was lost.
     An answer only counts if it looks like Sarvam's (a 'transcript' text, or an 'audios' list).
  2. Which Telugu voice should Sahay use? It saves one sample of an APPROVED Telugu line with
     Bulbul v3 and one with Bulbul v4-flash in spikes/tts_samples/ for a native speaker to judge.

How to run (from the repo root; PowerShell is fine)
  uv run --project backend python scripts/spike_sarvam.py
  uv run --project backend python scripts/spike_sarvam.py --help

It needs SARVAM_API_KEY in .env. Without it the script prints SKIPPED and sends nothing.
It spends a few rupees of Sarvam credits. Recordings are sent only to Sarvam. Nothing it
saves leaves spikes/, which is git-ignored.
The last line is RESULT: PASS only when the Gate 0 speech question was really answered (and the
voice samples were made, unless --skip-tts). If Sarvam answered but the question could not be
judged yet (fewer than 10 recordings, no Telugu spelling of the nickname, no APPROVED line ...),
it says RESULT: INCOMPLETE and what to do next. Real failures say RESULT: FAIL.
Facts used here were checked on docs.sarvam.ai on 16 Dec 2026 (see docs/CONTRACTS.md section 13).
Agents never write Telugu: the voice sample text comes from a human (voice_lines.csv or --tts-text).
"""

from __future__ import annotations

import argparse
import base64
import binascii
import csv
import fnmatch
import json
import math
import os
import re
import statistics
import sys
import time
import unicodedata
import wave
from dataclasses import dataclass, field
from pathlib import Path

import httpx
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = REPO_ROOT / ".env"
RECORDINGS_DIR = REPO_ROOT / "spikes" / "recordings"
TTS_SAMPLES_DIR = REPO_ROOT / "spikes" / "tts_samples"
VOICE_LINES_CSV = REPO_ROOT / "data" / "voice_lines.csv"

BASE_URL = "https://api.sarvam.ai"
AUTH_HEADER = "api-subscription-key"
STT_PATH = "/speech-to-text"
TTS_PATH = "/text-to-speech"
LANGUAGE_CODE = "te-IN"

# --- Speech-to-text (Saaras) ---------------------------------------------------------------
STT_MODEL = "saaras:v4"  # v3 is "legacy"; keyterms work only on v4
STT_MODES = ("transcribe", "codemix", "translit", "translate", "verbatim")
DEFAULT_STT_MODES = ("transcribe", "codemix", "translit", "translate")
SYNC_LIMIT_S = 30  # the synchronous API takes at most 30 s of audio per call
MAX_KEYTERMS = 50
MAX_KEYTERM_CHARS = 64
DEFAULT_NICKNAME = "chinna"
# Gate 0 asks about the modes Sahay will really use (docs/CONTRACTS.md section 13).
GATE0_MODES = ("transcribe", "codemix")
GATE0_SHARE = 0.70  # rule of thumb: voice stays the main path at 70% or more
GATE0_MIN_RECORDINGS = 10  # BUILD_GUIDE: the humans record 10-20 requests; fewer cannot decide Gate 0
# transcribe/codemix/verbatim write Telugu words in Telugu script (Unicode block U+0C00-U+0C7F).
TELUGU_FIRST, TELUGU_LAST = chr(0x0C00), chr(0x0C7F)
NICK_YES, NICK_NO, NICK_UNKNOWN = "yes", "no", "unknown"
TELUGU_KEYWORD_TODO = ('add --keyword "<chinna written in Telugu script>", spelled by a native speaker '
                       '(Latin letters cannot match Telugu-script answers)')
# Formats Sarvam accepts (codec auto-detected). Raw PCM is left out: it needs extra settings.
AUDIO_MIME = {
    ".webm": "audio/webm",  # plain audio/webm, without ";codecs=opus"
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".mp4": "audio/mp4",
    ".aac": "audio/aac",
    ".ogg": "audio/ogg",
    ".opus": "audio/opus",
    ".flac": "audio/flac",
    ".aiff": "audio/aiff",
    ".aif": "audio/aiff",
    ".amr": "audio/amr",
    ".wma": "audio/x-ms-wma",
}
SILENT_SKIP_NAMES = {"desktop.ini", "thumbs.db", ".ds_store"}

# --- Text-to-speech (Bulbul) ---------------------------------------------------------------
TTS_V3 = "bulbul:v3"
TTS_V4_FLASH = "bulbul:v4-flash"
TTS_MAX_CHARS = 2500
TTS_CODEC = "mp3"
V3_SPEAKERS = (
    "shubh", "aditya", "ritu", "priya", "neha", "rahul", "pooja", "rohan", "simran", "kavya",
    "amit", "dev", "ishita", "shreya", "ratan", "varun", "manan", "sumit", "roopa", "kabir",
    "aayan", "ashutosh", "advait", "anand", "tanya", "tarun", "sunny", "mani", "gokul", "vijay",
    "shruti", "suhani", "mohit", "kavitha", "rehan", "soham", "rupali",
)
V4_FLASH_TELUGU_SPEAKERS = (
    "kavitha_te_conversation", "kavitha_te_narration", "pooja_te_conversation", "tarun_te_narration",
)
DEFAULT_V3_SPEAKER = "neha"  # docs: recommended female te-IN voice on v3
DEFAULT_V4_SPEAKER = "kavitha_te_conversation"
# Key check when nothing else is sent: a 2-character English voice (about Rs 0.006). English
# on purpose: agents never write Telugu. The audio is thrown away.
PROBE_TEXT = "ok"
PROBE_LANGUAGE = "en-IN"

# --- Prices (Sarvam pay-as-you-go, docs 16 Dec 2026) ---------------------------------------
PRICE_STT_RS_PER_MIN = 0.49  # billed per second, rounded up, 1 s minimum
PRICE_TTS_RS_PER_1K_CHARS = {TTS_V3: 3.00, TTS_V4_FLASH: 2.00}

# --- Error handling ------------------------------------------------------------------------
MAX_RETRIES = 2  # only for "not now" answers (429 rate limit, 500/502/503)
MAX_RETRY_WAIT_S = 60.0
MIN_KEY_CHARS = 16  # real Sarvam keys are much longer; shorter is a placeholder like "test"
REDACT_MIN_CHARS = 8  # any piece of the key this long or longer is masked; shorter pieces are not
FATAL_KINDS = frozenset({"auth", "credits", "budget", "network"})  # stop every further call
RETRY_KINDS = frozenset({"rate_limit", "server"})
FILE_KINDS = frozenset({"too_long", "too_big", "unreadable"})  # skip the rest of that file


# =========================================================================================
# Small pure helpers (no network, no clock) - safe to check offline
# =========================================================================================
def mask_key(key: str) -> str:
    """Show at most the first 4 characters of a secret."""
    key = (key or "").strip()
    return key[:4] + "..." if len(key) >= 12 else "***"


def key_problem(key: str) -> str | None:
    """None if the key looks like a real Sarvam key: plain printable ASCII and at least 16
    characters. Else a plain-English reason that never quotes the key.
    A key with a hidden character makes httpx raise an error that quotes the whole key."""
    if not re.fullmatch(r"[\x21-\x7e]+", key or ""):
        return "the key contains invisible characters: copy it again from the Sarvam dashboard"
    if len(key) < MIN_KEY_CHARS:
        return (f"the key looks like a placeholder, not a real Sarvam key (only {len(key)} characters; "
                "real keys are much longer): copy the real key from the Sarvam dashboard")
    return None


def secret_forms(secret: str) -> list[str]:
    """Every way a secret can show up in an error text, longest first: the key itself and how
    Python, httpx and JSON escape it (str repr, bytes repr, unicode_escape, JSON string)."""
    if not secret:
        return []
    forms = {
        secret,
        repr(secret)[1:-1],
        repr(secret.encode("utf-8", "backslashreplace"))[2:-1],
        secret.encode("unicode_escape").decode("ascii"),
        json.dumps(secret)[1:-1],
    }
    return sorted((f for f in forms if f), key=len, reverse=True)


def redact(text: str, secret: str) -> str:
    """Remove the key from any text before it is printed (exceptions, server messages).
    Masks every piece of the text that is a piece of the key (or of an escaped form of it) of
    8 or more characters, so a key cut off at either end is hidden too. Shorter pieces are left
    alone, so a placeholder key such as 'a' cannot garble every word. Redact BEFORE shortening."""
    out = str(text)
    forms = [f for f in secret_forms(secret) if len(f) >= REDACT_MIN_CHARS]
    if not forms:
        return out

    def in_key(piece: str) -> bool:
        return any(piece in form for form in forms)

    mask = mask_key(secret)
    pieces: list[str] = []
    i = 0
    while i < len(out):
        if len(out) - i >= REDACT_MIN_CHARS and in_key(out[i:i + REDACT_MIN_CHARS]):
            end = i + REDACT_MIN_CHARS
            while end < len(out) and in_key(out[i:end + 1]):  # longest piece starting here
                end += 1
            pieces.append(mask)
            i = end
        else:
            pieces.append(out[i])
            i += 1
    return "".join(pieces)


def audio_mime(path: Path) -> str | None:
    """Content type to send for a recording, or None if Sarvam does not accept the format."""
    return AUDIO_MIME.get(path.suffix.lower())


def parse_csv_list(text: str) -> list[str]:
    """'a, b,,c' -> ['a', 'b', 'c'] (order kept, duplicates dropped)."""
    out: list[str] = []
    for part in (text or "").split(","):
        part = part.strip()
        if part and part not in out:
            out.append(part)
    return out


def keyterm_problems(terms: list[str]) -> list[str]:
    """Sarvam limits: at most 50 keyterms, each at most 64 characters."""
    problems = []
    if not terms:
        problems.append("no keyterms given")
    if len(terms) > MAX_KEYTERMS:
        problems.append(f"{len(terms)} keyterms given, Sarvam allows at most {MAX_KEYTERMS}")
    problems += [f"keyterm longer than {MAX_KEYTERM_CHARS} characters: {t[:20]}..."
                 for t in terms if len(t) > MAX_KEYTERM_CHARS]
    return problems


def build_keywords(extra: list[str] | None) -> list[str]:
    """'chinna' is always checked; --keyword adds more spellings (e.g. the Telugu-script one)."""
    words: list[str] = []
    for word in [DEFAULT_NICKNAME, *(extra or [])]:
        word = word.strip()
        if word and normalise(word) not in {normalise(w) for w in words}:
            words.append(word)
    return words


def normalise(text: str) -> str:
    """Comparable form: Unicode NFC, case-folded, zero-width joiners removed."""
    text = unicodedata.normalize("NFC", text or "")
    for zw in ("\u200b", "\u200c", "\u200d"):  # zero-width space / non-joiner / joiner
        text = text.replace(zw, "")
    return text.casefold()


def nickname_found(transcript: str, keywords: list[str]) -> str | None:
    """The first keyword found inside the transcript (case-insensitive substring), else None."""
    haystack = normalise(transcript)
    for word in keywords:
        if normalise(word) and normalise(word) in haystack:
            return word
    return None


def has_telugu_script(text: str) -> bool:
    """True if the text holds at least one character of the Telugu Unicode block."""
    return any(TELUGU_FIRST <= ch <= TELUGU_LAST for ch in (text or ""))


def nickname_check(transcript: str, keywords: list[str]) -> tuple[str, str | None]:
    """(NICK_YES, keyword) if a spelling is in the transcript; (NICK_UNKNOWN, None) if the answer
    is in Telugu script but every spelling given is in Latin letters, so a miss proves nothing;
    else (NICK_NO, None)."""
    hit = nickname_found(transcript, keywords)
    if hit:
        return NICK_YES, hit
    if has_telugu_script(transcript) and not any(has_telugu_script(k) for k in keywords):
        return NICK_UNKNOWN, None
    return NICK_NO, None


def nickname_mark(verdict: str, hit: str | None) -> str:
    if verdict == NICK_YES:
        return f"YES ({hit})"
    if verdict == NICK_UNKNOWN:
        return "not checkable (Telugu script)"
    return "no"


def says_little(transcript: str) -> bool:
    """translate mode may turn the nickname chinna ("little") into "little one"."""
    return re.search(r"\blittle\b", transcript or "", flags=re.IGNORECASE) is not None


def show_text(text: str, limit: int = 160) -> str:
    """One-line quoted transcript, shortened if long."""
    text = " ".join((text or "").split())
    if not text:
        return "(empty: Sarvam heard nothing)"
    if len(text) > limit:
        text = text[: limit - 3] + "..."
    return f'"{text}"'


def parse_retry_after(value: str | None) -> float | None:
    """Seconds from a Retry-After header ('7' or '7.5'); None if missing or a date."""
    try:
        return max(0.0, float(value)) if value not in (None, "") else None
    except ValueError:
        return None


def retry_wait_s(retry_after: str | None, attempt: int) -> float:
    """How long to wait before retry number attempt+1: Retry-After if given, else 2 s, 4 s."""
    seconds = parse_retry_after(retry_after)
    if seconds is None:
        seconds = 2.0 ** (attempt + 1)
    return min(seconds, MAX_RETRY_WAIT_S)


@dataclass
class ApiProblem:
    status: int | None  # None for network trouble
    code: str | None
    message: str
    kind: str
    retry_after: str | None = None
    request_id: str | None = None


def classify(status: int, code: str | None, message: str) -> str:
    low = (message or "").lower()
    if status in (401, 403):
        return "auth"
    if status == 402 or code == "insufficient_quota_error":
        return "credits"
    if status == 429 and code == "seat_budget_exhausted_error":
        return "budget"
    if status == 429:
        return "rate_limit"
    if status == 409:
        return "conflict"
    if status == 413:
        return "too_big"
    if status == 400 and ("30 seconds" in low or "duration exceeds" in low):
        return "too_long"
    if status == 400 and "failed to read" in low:
        return "unreadable"
    if status in (500, 502, 503):
        return "server"
    if status in (400, 404, 415, 422):
        return "bad_request"
    return "other"


def problem_from_response(status: int, body_text: str, retry_after: str | None = None,
                          secret: str = "") -> ApiProblem:
    """Turn an error answer into an ApiProblem. Envelope: {"error": {message, code, request_id}};
    deprecated or unsupported models answer {"detail": ...} instead. Every text taken from the
    answer is redacted first and only then shortened, so a key cut off at 300 characters cannot
    slip through."""
    def clean(value: object) -> str:
        return " ".join(redact(str(value), secret).split())

    code = request_id = None
    message = clean(body_text or "") or "(no message)"
    try:
        body = json.loads(body_text) if body_text else None
    except ValueError:
        body = None
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict):
            code = clean(err["code"]) if err.get("code") is not None else None
            message = clean(err.get("message") or "") or message
            request_id = clean(err["request_id"]) if err.get("request_id") else None
        elif "detail" in body:
            detail = body["detail"]
            message = clean(detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False))
    if len(message) > 300:
        message = message[:297] + "..."
    return ApiProblem(status, code, message, classify(status, code, message), retry_after, request_id)


def explain(p: ApiProblem, timeout_s: float | None = None) -> str:
    """Plain-English reason for a failed call."""
    http = f"HTTP {p.status}" + (f", {p.code}" if p.code else "")
    rid = f" (Sarvam request id {p.request_id})" if p.request_id else ""
    retry = f"Retry-After header: {p.retry_after} s" if p.retry_after else "Retry-After header: not sent"
    match p.kind:
        case "auth":
            return (f"Sarvam refused the key ({http}): check SARVAM_API_KEY in .env "
                    "(copy it again from the Sarvam dashboard).")
        case "credits":
            return f"Sarvam credits are empty: top up in the Sarvam dashboard ({http}). Not retried."
        case "budget":
            return (f"Sarvam says the spending budget for this key/workspace is used up ({http}). "
                    "Waiting will not help: raise it in the Sarvam dashboard.")
        case "rate_limit":
            return f"Sarvam is rate-limiting us ({http}). {retry}. Wait a minute and run again."
        case "too_long":
            return (f"longer than {SYNC_LIMIT_S} s: Sarvam's quick API only takes clips up to "
                    f"{SYNC_LIMIT_S} s. Cut it shorter and run again.")
        case "too_big":
            return f"the file is too big for Sarvam's quick API ({http}). Cut it shorter."
        case "conflict":
            return (f"HTTP 409 conflict{', ' + p.code if p.code else ''}: another request is in "
                    f"progress; wait a few seconds and rerun.{rid}")
        case "unreadable":
            return (f"Sarvam could not read this audio ({http}): {p.message} "
                    "Try re-saving it as .wav or .m4a.")
        case "server":
            return f"Sarvam had a server problem ({http}): {p.message}. Try again later.{rid}"
        case "timeout":
            limit = f"{timeout_s:.0f} s" if timeout_s else "the time limit"
            return f"no answer within {limit} (timeout). Sarvam may be slow now, or the internet is weak."
        case "network":
            return (f"could not reach {BASE_URL} ({p.message}). Is the internet on? "
                    "Some office or college Wi-Fi blocks it.")
        case "bad_request":
            return f"Sarvam rejected the request ({http}): {p.message}{rid}"
        case _:
            return f"unexpected answer from Sarvam ({http}): {p.message}{rid}"


def stt_shape_problem(data: dict) -> str | None:
    """Speech-to-text answers {request_id, transcript, language_code, ...}; transcript is text
    (it may be empty when nothing was heard). None if the answer has it, else why not."""
    return None if isinstance(data.get("transcript"), str) else "it has no 'transcript' text"


def tts_shape_problem(data: dict) -> str | None:
    """Text-to-speech answers {request_id, audios: ["<base64>", ...]}. None if audios is a
    non-empty list of non-empty texts, else why not."""
    audios = data.get("audios")
    if isinstance(audios, list) and audios and all(isinstance(a, str) and a for a in audios):
        return None
    return "it has no 'audios' list"


def unexpected_shape_text(data: dict, wrong: str, secret: str = "") -> str:
    """Message for a 2xx JSON answer that is not shaped like Sarvam's. Field names are redacted
    before they are shortened."""
    names = [redact(str(k), secret)[:30] for k in list(data)[:6]]
    fields = ", ".join(names) if names else "none"
    return (f"the answer was JSON but {wrong} (fields: {fields}). It may come from a Wi-Fi login "
            "page or a proxy, not from Sarvam: check the internet connection")


def retry_note(p: ApiProblem, wait_s: float) -> str:
    """One line shown while waiting to retry a 'not now' answer (429 / 500 / 502 / 503)."""
    http = f"HTTP {p.status}" + (f", {p.code}" if p.code else "")
    retry = f"Retry-After header: {p.retry_after} s" if p.retry_after else "Retry-After header: not sent"
    return f"Sarvam said 'not now' ({http}). {retry}. Waiting {wait_s:.0f} s and trying again."


def safe_filename(model: str, speaker: str, ext: str) -> str:
    """'bulbul:v3', 'neha', 'mp3' -> 'bulbul-v3_neha.mp3' (Windows forbids ':' in names)."""
    clean = lambda s: re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-") or "x"  # noqa: E731
    return f"{clean(model)}_{clean(speaker)}.{clean(ext)}"


def sniff_audio(data: bytes) -> str:
    """Rough format check of decoded audio bytes: 'mp3', 'wav' or 'unknown'."""
    if data[:3] == b"ID3" or (len(data) > 1 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0):
        return "mp3"
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    return "unknown"


def first_approved_line(csv_path: Path) -> tuple[str, str] | None:
    """(line_id, te_text) of the first row with status APPROVED and a non-empty te_text."""
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            text = (row.get("te_text") or "").strip()
            if (row.get("status") or "").strip().upper() == "APPROVED" and text:
                return (row.get("line_id") or "?").strip(), text
    return None


def pick_tts_text(cli_text: str | None, csv_path: Path) -> tuple[str | None, str]:
    """(text, where it came from) or (None, why there is none)."""
    if cli_text is not None:
        text = cli_text.strip()
        return (text, "--tts-text") if text else (None, "--tts-text was empty")
    if not csv_path.exists():
        return None, f"{csv_path.name} not found"
    try:
        found = first_approved_line(csv_path)
    except UnicodeDecodeError:
        return None, "data/voice_lines.csv is not saved as UTF-8 (save it again as 'CSV UTF-8')"
    if found is None:
        return None, "no APPROVED Telugu line yet: a native speaker must write one first"
    return found[1], f"data/voice_lines.csv, line_id {found[0]}"


def stt_cost_rs(durations: list[float | None]) -> float:
    """Most this many speech-to-text calls can cost. Unknown length counts as 30 s (the cap)."""
    seconds = sum(SYNC_LIMIT_S if d is None else max(1, math.ceil(d)) for d in durations)
    return seconds / 60.0 * PRICE_STT_RS_PER_MIN


def tts_cost_rs(chars_by_model: dict[str, int]) -> float:
    return sum(n / 1000.0 * PRICE_TTS_RS_PER_1K_CHARS.get(m, 3.00) for m, n in chars_by_model.items())


Hits = dict[str, dict[str, tuple[str, str | None]]]  # file -> label -> (verdict, keyword found)


@dataclass
class NickRow:
    """One mode's nickname count over the recordings that count for Gate 0. Those are ALL
    usable recordings (any mode got a normal answer), or only the ones the humans marked with
    --nickname-files. Never chosen from Sarvam's own answers, which would flatter Sarvam."""
    label: str
    kept: int  # counted recordings whose answer from this mode had the nickname
    answered: int  # counted recordings this mode answered
    unknown: int  # answers in Telugu script that the Latin spellings cannot check
    total: int  # recordings that count for Gate 0

    @property
    def missing(self) -> int:
        """Counted recordings this mode did not answer (an error or timeout)."""
        return self.total - self.answered

    @property
    def low(self) -> float:
        """Share kept, counting every not-checkable or missing answer as lost."""
        return self.kept / self.total if self.total else 0.0

    @property
    def high(self) -> float:
        """Same share, counting every not-checkable or missing answer as kept."""
        return (self.kept + self.unknown + self.missing) / self.total if self.total else 0.0


def nickname_table(hits: Hits, labels: list[str],
                   counted: list[str] | None = None) -> tuple[list[NickRow], int]:
    """hits[file][label] = (verdict, keyword) for calls that returned a transcript.
    counted = the files that count for Gate 0 (default: every file that got any answer).
    Returns one row per label and how many counted files at least one mode heard the nickname in
    (context only: it is NOT the denominator, because every mode shares one acoustic model)."""
    files = [f for f in (counted if counted is not None else hits) if hits.get(f)]
    heard = sum(any(v == NICK_YES for v, _ in hits[f].values()) for f in files)
    rows = []
    for label in labels:
        got = [f for f in files if label in hits[f]]
        rows.append(NickRow(
            label=label,
            kept=sum(hits[f][label][0] == NICK_YES for f in got),
            answered=len(got),
            unknown=sum(hits[f][label][0] == NICK_UNKNOWN for f in got),
            total=len(files),
        ))
    return rows, heard


def share_text(row: NickRow) -> str:
    """'transcribe 9/12 (75%)', or how much of it could not be checked."""
    if not row.total:
        return f"{row.label} not measurable (no recordings)"
    if row.answered and row.unknown == row.answered:
        return f"{row.label} not measurable ({row.unknown} answer(s) in Telugu script)"
    open_ = ([f"{row.unknown} not checkable"] if row.unknown else []) + \
            ([f"{row.missing} without an answer"] if row.missing else [])
    if open_:
        return f"{row.label} at least {row.kept}/{row.total} ({row.low:.0%}; {', '.join(open_)})"
    return f"{row.label} {row.kept}/{row.total} ({row.low:.0%})"


@dataclass
class Gate0:
    verdict: str  # "pass" | "fail" | "incomplete"
    text: str  # pass/fail: the finding; incomplete: what to do next


def gate0_verdict(rows: list[NickRow], gate_labels: list[str], filtered: bool = False,
                  dropped: int = 0) -> Gate0:
    """Gate 0 speech answer from the nickname table. Only transcribe/codemix (with or without
    keyterms) count, over ALL counted recordings, and only with at least 10 of them.
    dropped = recordings that should count but got no answer at all (too big, too long, empty,
    unreadable ...). They are not in the table, but they are not forgotten either: PASS needs
    >= 70% even if every dropped one lost the nickname, FAIL needs < 70% even if every dropped
    one kept it, else INCOMPLETE ('fix those recordings').
    PASS if one of them surely kept the nickname in >= 70%, FAIL if none can reach 70% even
    counting not-checkable or missing answers as kept, else INCOMPLETE."""
    total = rows[0].total if rows else 0
    which = "that match --nickname-files" if filtered else "that got an answer"
    if filtered and total == 0:
        if dropped:
            return Gate0("incomplete", f"none of the {dropped} recording(s) that match --nickname-files "
                                       "got an answer: fix them (see the WARN/FAIL lines above)")
        return Gate0("incomplete", "no recording that got an answer matches --nickname-files: check "
                                   "the pattern (it is matched against the file names)")
    main = [r for r in rows if r.label in gate_labels and r.answered]
    if not main:
        return Gate0("incomplete", "no transcribe or codemix answer to judge: put transcribe or "
                                   "codemix in --modes and fix any FAIL/WARN lines above")
    if total < GATE0_MIN_RECORDINGS:
        todo = (f"only {total} recording(s) {which}, too few to decide: record at least "
                f"{GATE0_MIN_RECORDINGS} Telugu requests where she says the nickname "
                "(spikes/recordings/)")
        if any(r.unknown for r in main):
            todo += "; also " + TELUGU_KEYWORD_TODO
        if dropped:
            todo += (f"; also {dropped} more recording(s) could not be sent or got no answer: fix them "
                     "(see the WARN/FAIL lines above)")
        return Gate0("incomplete", todo)
    if not dropped:  # every recording got an answer: the shares over the answered ones
        best = max(main, key=lambda r: (r.low, r.high))
        if best.low >= GATE0_SHARE:
            return Gate0("pass", f"{best.label} kept the nickname in {best.kept}/{best.total} "
                                 f"({best.low:.0%}) of the recordings {which}")
        top = max(main, key=lambda r: r.high)
        if top.high < GATE0_SHARE:
            most = top.kept + top.unknown + top.missing
            count = f"at most {most}/{top.total}" if most > top.kept else f"only {top.kept}/{top.total}"
            return Gate0("fail", f"the best of transcribe/codemix ({top.label}) kept the nickname in "
                                 f"{count} ({top.high:.0%}) of the {top.total} recordings {which}, below "
                                 f"the {GATE0_SHARE:.0%} rule of thumb")
        if any(r.unknown for r in main):
            return Gate0("incomplete", TELUGU_KEYWORD_TODO)
        return Gate0("incomplete", "some transcribe/codemix calls got no answer, so 70% is still "
                                   "possible: fix the FAIL/WARN lines above")
    # Some recordings got no answer at all: count them in, as lost (for PASS) or kept (for FAIL).
    n = total + dropped
    scope = " that match --nickname-files" if filtered else ""

    def low(r: NickRow) -> float:
        return r.kept / n

    def high(r: NickRow) -> float:
        return (r.kept + r.unknown + r.missing + dropped) / n

    best = max(main, key=lambda r: (low(r), high(r)))
    if low(best) >= GATE0_SHARE:
        return Gate0("pass", f"{best.label} kept the nickname in {best.kept}/{n} ({low(best):.0%}) of "
                             f"the recordings{scope}; {dropped} of the {n} could not be sent or got no "
                             "answer and count as lost (see the WARN/FAIL lines above)")
    top = max(main, key=high)
    if high(top) < GATE0_SHARE:
        most = top.kept + top.unknown + top.missing + dropped
        return Gate0("fail", f"the best of transcribe/codemix ({top.label}) kept the nickname in at most "
                             f"{most}/{n} ({high(top):.0%}) of the {n} recordings{scope}, even counting the "
                             f"{dropped} of them that could not be sent or got no answer as kept, below "
                             f"the {GATE0_SHARE:.0%} rule of thumb")
    todo_parts = [TELUGU_KEYWORD_TODO] if any(r.unknown for r in main) else []
    todo_parts.append(f"{dropped} of {n} recording(s){scope} could not be sent or got no answer, so the "
                      f"share is somewhere between {low(best):.0%} and {high(top):.0%}: fix or shorten those "
                      "recordings (see the WARN/FAIL lines above)")
    return Gate0("incomplete", "; ".join(todo_parts))


def format_check(n: int, status: str, text: str, ms: float | None = None) -> str:
    timing = f" ({ms:.0f} ms)" if ms is not None else ""
    return f"{n:>2}. {status:<4}  {text}{timing}"


def format_sub(status: str, text: str) -> str:
    return f"      {status:<4}  {text}"


def result_line(failed: int, todo: list[str] | None = None, done: str = "") -> str:
    """FAIL if anything failed; INCOMPLETE if Gate 0 was not fully answered (todo says what to do
    next); PASS only when it was. done = what already worked, shown in brackets."""
    if failed:
        return f"RESULT: FAIL ({failed} failed)"
    if todo:
        head = f"{done}; still to do: " if done else "still to do: "
        return f"RESULT: INCOMPLETE ({head}{'; '.join(todo)}; then run again)"
    return "RESULT: PASS" + (f" ({done})" if done else "")


def shown_path(path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


# =========================================================================================
# Small I/O helpers
# =========================================================================================
def wav_duration_s(path: Path) -> float | None:
    try:
        with wave.open(str(path), "rb") as w:
            rate = w.getframerate()
            return w.getnframes() / rate if rate else None
    except (wave.Error, EOFError, OSError):
        return None


def find_recordings(folder: Path) -> tuple[list[Path], list[Path]]:
    """(audio files Sarvam accepts, other files) inside folder and its sub-folders."""
    good, other = [], []
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        if path.name.startswith(".") or path.name.lower() in SILENT_SKIP_NAMES:
            continue
        (good if audio_mime(path) else other).append(path)
    return good, other


class Reporter:
    """Numbered OK/PASS/FAIL/WARN/INFO lines; counts FAILs for the RESULT line.
    Every line goes through redact(), so the key can never be printed by accident."""

    def __init__(self, secret: str = "") -> None:
        self.n = 0
        self.failed = 0
        self.secret = secret

    def say(self, text: str) -> None:
        print(redact(text, self.secret), flush=True)

    def check(self, status: str, text: str, ms: float | None = None) -> None:
        self.n += 1
        self.failed += status == "FAIL"
        self.say(format_check(self.n, status, text, ms))

    def sub(self, status: str, text: str) -> None:
        self.failed += status == "FAIL"
        self.say(format_sub(status, text))

    def note(self, text: str) -> None:
        self.say(f"            {text}")


# =========================================================================================
# Network (raw httpx; the SDK has a keyterms quirk)
# =========================================================================================
@dataclass
class CallResult:
    ok: bool
    ms: float = 0.0
    data: dict | None = None
    problem: ApiProblem | None = None
    notes: list[str] = field(default_factory=list)
    skipped: bool = False  # not sent, because an earlier error stopped everything


def make_client(key: str, timeout_s: float, transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(base_url=BASE_URL, headers={AUTH_HEADER: key}, transport=transport,
                        timeout=httpx.Timeout(timeout_s, connect=min(10.0, timeout_s)))


class SarvamSession:
    def __init__(self, client: httpx.Client, timeout_s: float, sleep=time.sleep, secret: str = "") -> None:
        self.client = client
        self.timeout_s = timeout_s
        self.sleep = sleep
        self.secret = secret  # only used to scrub it out of error texts
        self.stopped: ApiProblem | None = None  # set by a fatal error: no more calls
        self.sent = 0  # requests tried (retries included)
        self.answered = 0  # requests Sarvam answered with any HTTP status
        self.succeeded = 0  # normal answers (2xx JSON with a transcript / audios): only these prove the key

    def _clean(self, exc: Exception) -> str:
        return redact(str(exc) or type(exc).__name__, self.secret)

    def post(self, path: str, expect=None, **kwargs) -> CallResult:
        """expect(data) -> None if the JSON answer has the shape Sarvam's docs promise, else a short
        reason. Only such answers count as succeeded (a Wi-Fi login page or proxy can answer 200 JSON)."""
        if self.stopped:
            return CallResult(False, problem=self.stopped, skipped=True)
        notes: list[str] = []
        attempt = 0
        while True:
            t0 = time.perf_counter()
            self.sent += 1
            try:
                resp = self.client.post(path, **kwargs)
            except httpx.TimeoutException as exc:
                ms = (time.perf_counter() - t0) * 1000
                kind = "network" if isinstance(exc, httpx.ConnectTimeout) else "timeout"
                problem = ApiProblem(None, None, self._clean(exc), kind)
                if kind == "network":
                    self.stopped = problem
                return CallResult(False, ms, problem=problem, notes=notes)
            except httpx.HTTPError as exc:  # connection refused, DNS failure, TLS trouble ...
                ms = (time.perf_counter() - t0) * 1000
                self.stopped = ApiProblem(None, None, self._clean(exc), "network")
                return CallResult(False, ms, problem=self.stopped, notes=notes)
            ms = (time.perf_counter() - t0) * 1000
            self.answered += 1
            if resp.is_success:
                try:
                    data = resp.json()
                except ValueError:
                    data = None
                if not isinstance(data, dict):  # e.g. a Wi-Fi login page: proves nothing about the key
                    problem = ApiProblem(resp.status_code, None, "the answer was not JSON", "other")
                    return CallResult(False, ms, problem=problem, notes=notes)
                wrong = expect(data) if expect else None
                if wrong:  # JSON, but not Sarvam's answer: proves nothing about the key either
                    problem = ApiProblem(resp.status_code, None, unexpected_shape_text(data, wrong, self.secret),
                                         "other")
                    return CallResult(False, ms, problem=problem, notes=notes)
                self.succeeded += 1
                return CallResult(True, ms, data=data, notes=notes)
            # A server may echo the key header: redacted inside, before the message is shortened.
            problem = problem_from_response(resp.status_code, resp.text, resp.headers.get("retry-after"),
                                            secret=self.secret)
            if problem.kind in FATAL_KINDS:
                self.stopped = problem
                return CallResult(False, ms, problem=problem, notes=notes)
            if problem.kind in RETRY_KINDS and attempt < MAX_RETRIES:
                wait = retry_wait_s(problem.retry_after, attempt)
                notes.append(retry_note(problem, wait))
                self.sleep(wait)
                attempt += 1
                continue
            return CallResult(False, ms, problem=problem, notes=notes)

    def stt(self, audio: bytes, filename: str, mime: str, mode: str, keyterms: list[str] | None) -> CallResult:
        data = {"model": STT_MODEL, "mode": mode, "language_code": LANGUAGE_CODE}
        if keyterms:  # one form field holding a JSON array (saaras:v4 only)
            data["keyterms"] = json.dumps(keyterms, ensure_ascii=False)
        return self.post(STT_PATH, expect=stt_shape_problem, data=data, files={"file": (filename, audio, mime)})

    def tts(self, text: str, model: str, speaker: str, pace: float | None,
            language_code: str = LANGUAGE_CODE) -> CallResult:
        payload: dict = {"text": text, "language_code": language_code, "model": model,
                         "speaker": speaker, "output_audio_codec": TTS_CODEC}
        if pace is not None:
            payload["pace"] = pace
        return self.post(TTS_PATH, expect=tts_shape_problem, json=payload)


# =========================================================================================
# Check 1: speech-to-text
# =========================================================================================
@dataclass
class SttTotals:
    billed: list[float | None] = field(default_factory=list)  # duration per answered call
    hits: Hits = field(default_factory=dict)
    ms: dict[str, list[float]] = field(default_factory=dict)
    little: dict[str, int] = field(default_factory=dict)
    largest_ok_bytes: int = 0
    marked: set[str] | None = None  # files matching --nickname-files (None: no such option given)
    files: list[str] = field(default_factory=list)  # every recording this run meant to send


NO_RECORDINGS_TODO = "put 10-20 Telugu recordings in spikes/recordings/ (git-ignored)"


def matches_patterns(rel_path: str, patterns: list[str]) -> bool:
    """Does a recording (path inside the recordings folder, e.g. 'amma/video_call_chinna_1.m4a')
    match one of the --nickname-files patterns? Case-insensitive; '*' and '?' work as in Windows.
    A pattern without '/' is matched against the file name only."""
    rel = rel_path.replace("\\", "/").lower()
    name = rel.rsplit("/", 1)[-1]
    for pattern in patterns:
        pat = pattern.replace("\\", "/").lower()
        if fnmatch.fnmatchcase(rel if "/" in pat else name, pat):
            return True
    return False


def run_stt(sess: SarvamSession, rep: Reporter, args: argparse.Namespace, totals: SttTotals) -> Gate0:
    folder = Path(args.recordings) if args.recordings else RECORDINGS_DIR
    keywords = build_keywords(args.keyword)
    if not folder.is_dir():
        rep.check("INFO", f"No folder {shown_path(folder)}: {NO_RECORDINGS_TODO}. Speech-to-text skipped.")
        return Gate0("incomplete", NO_RECORDINGS_TODO)
    files, other = find_recordings(folder)
    if other:
        names = ", ".join(p.name for p in other[:5]) + (" ..." if len(other) > 5 else "")
        rep.check("INFO", f"Ignored {len(other)} file(s) Sarvam does not accept: {names} "
                          f"(use {', '.join(sorted(AUDIO_MIME))}).")
    if not files:
        rep.check("INFO", f"No recordings found: {NO_RECORDINGS_TODO}. Speech-to-text skipped.")
        return Gate0("incomplete", NO_RECORDINGS_TODO)
    if args.max_files:
        files = files[: args.max_files]
    totals.files = [shown_path(p) for p in files]
    plan = [(m, m, None) for m in args.modes]
    if args.keyterms:
        plan += [(f"{m}+keyterms", m, args.keyterms) for m in args.modes]
    durations = {p: wav_duration_s(p) if p.suffix.lower() == ".wav" else None for p in files}
    sendable = [p for p in files if p.stat().st_size > 0
                and (durations[p] is None or durations[p] <= SYNC_LIMIT_S)]
    most = stt_cost_rs([durations[p] for p in sendable for _ in plan])
    rep.check("INFO", f"Found {len(files)} recording(s) in {shown_path(folder)}. Model {STT_MODEL}, "
                      f"language {LANGUAGE_CODE}, modes: {', '.join(label for label, _, _ in plan)}.")
    rep.note(f"Nickname spellings checked: {', '.join(keywords)}"
             + (f" | keyterms sent: {', '.join(args.keyterms)}" if args.keyterms else ""))
    if not any(has_telugu_script(k) for k in keywords):
        rep.note("All spellings are in Latin letters, so answers in Telugu script (transcribe, codemix)")
        rep.note('cannot be checked: add --keyword "<chinna written in Telugu script>" from a native speaker.')
    if not any(m in GATE0_MODES for m in args.modes):
        rep.note(f"Note: Gate 0 is judged on {' or '.join(GATE0_MODES)}, and --modes has neither.")
    patterns = args.nickname_files or []
    if patterns:
        totals.marked = {shown_path(p) for p in files
                         if matches_patterns(p.relative_to(folder).as_posix(), patterns)}
        if totals.marked:
            rep.note(f"Gate 0 counts only the {len(totals.marked)} of {len(files)} recording(s) whose names "
                     f"match --nickname-files {', '.join(patterns)} (where she says the nickname).")
        else:
            rep.check("WARN", f"No recording name matches --nickname-files {', '.join(patterns)}, so Gate 0 "
                              "cannot be judged. Check the pattern, e.g. \"*chinna*\" for files with chinna "
                              "in their names.")
    else:
        rep.note(f"Gate 0 counts every recording that gets an answer (at least {GATE0_MIN_RECORDINGS} "
                 "needed), as if she says the nickname in each one.")
    rep.note(f"Most this part can cost: Rs {most:.2f} ({len(sendable)} files x {len(plan)} calls, "
             f"counting every clip as {SYNC_LIMIT_S} s unless it is a .wav we can measure).")

    for i, path in enumerate(files, 1):
        if sess.stopped:
            break
        size = path.stat().st_size
        dur = durations[path]
        length = f", {dur:.1f} s" if dur is not None else ""
        rep.check("INFO", f"Recording {i}/{len(files)}: {shown_path(path)} ({audio_mime(path)}, "
                          f"{size / 1024:.0f} KB{length})")
        if size == 0:
            rep.sub("WARN", "empty file (0 bytes): nothing to send. Record it again.")
            continue
        if dur is not None and dur > SYNC_LIMIT_S:
            rep.sub("WARN", f"{dur:.0f} s long: Sarvam's quick API takes at most {SYNC_LIMIT_S} s. "
                            "Not sent; cut it shorter.")
            continue
        audio = path.read_bytes()
        file_hits: dict[str, tuple[str, str | None]] = {}
        for label, mode, terms in plan:
            res = sess.stt(audio, path.name, audio_mime(path) or "application/octet-stream", mode, terms)
            if res.skipped:
                break
            for note in res.notes:
                rep.note(f"{label}: {note}")
            if res.ok:
                transcript = str((res.data or {}).get("transcript") or "")
                verdict, hit = nickname_check(transcript, keywords)
                file_hits[label] = (verdict, hit)
                totals.billed.append(dur)
                totals.ms.setdefault(label, []).append(res.ms)
                totals.largest_ok_bytes = max(totals.largest_ok_bytes, size)
                if mode == "translate" and says_little(transcript):
                    totals.little[label] = totals.little.get(label, 0) + 1
                # OK = Sarvam answered. Whether that answer is good enough is the Gate 0 line below.
                status = "OK" if transcript.strip() else "WARN"
                mark = nickname_mark(verdict, hit)
                shown = show_text(redact(transcript, sess.secret))  # redact before shortening
                rep.sub(status, f"{label:<20}{res.ms:>7.0f} ms  nickname: {mark:<12} {shown}")
                continue
            p = res.problem
            assert p is not None
            if p.kind in ("too_long", "too_big"):
                rep.sub("WARN", f"{label:<20} {explain(p)} (not fatal)")
                break
            rep.sub("FAIL", f"{label:<20} {explain(p, sess.timeout_s)}")
            if p.kind in FILE_KINDS or sess.stopped:
                break
        totals.hits[shown_path(path)] = file_hits

    labels = [label for label, _, _ in plan]
    if not (totals.hits and any(totals.hits.values())):
        if sess.stopped:
            return Gate0("incomplete", "fix the problem above")  # its FAIL already ends the run
        return Gate0("incomplete", "no recording got an answer: fix the recordings marked WARN/FAIL above")
    return report_stt_summary(rep, labels, keywords, totals, args.modes)


def report_stt_summary(rep: Reporter, labels: list[str], keywords: list[str], totals: SttTotals,
                       modes: list[str]) -> Gate0:
    usable = [f for f, per in totals.hits.items() if per]  # got at least one normal answer
    filtered = totals.marked is not None
    counted = [f for f in usable if f in totals.marked] if filtered else usable
    # Recordings that should count but got no normal answer at all (empty, too long, too big,
    # unreadable ...). Left out of the table, but the Gate 0 verdict still counts them.
    pool = [f for f in totals.files if not filtered or f in totals.marked]
    dropped = [f for f in pool if not totals.hits.get(f)]
    rows, heard = nickname_table(totals.hits, labels, counted)
    if any(r.unknown for r in rows) and not any(has_telugu_script(k) for k in keywords):
        rep.check("WARN", "transcribe/codemix answered in Telugu script, and 'chinna' in Latin letters "
                          "cannot match it, so those answers show 'not checkable'. A native speaker must "
                          'run again with --keyword "<chinna written in Telugu script>", or read the '
                          "per-file lines above.")
    rep.check("INFO", f"Did the nickname survive? (spellings checked: {', '.join(keywords)})")
    if filtered:
        rep.note(f"Counting the {len(counted)} recording(s) that match --nickname-files and got an "
                 f"answer ({len(usable)} got an answer in all).")
    else:
        rep.note(f"Counting all {len(usable)} recording(s) that got an answer, as if she said the "
                 "nickname in each one.")
    if dropped:
        names = ", ".join(dropped[:5]) + (" ..." if len(dropped) > 5 else "")
        rep.note(f"{len(dropped)} of {len(pool)} recording(s){' that match --nickname-files' if filtered else ''} "
                 f"could not be sent or got no answer (see the WARN/FAIL lines above): {names}.")
        rep.note("The Gate 0 line below counts them as lost for PASS and as kept for FAIL.")
    for r in rows:
        extra = f", {r.unknown} not checkable (Telugu script)" if r.unknown else ""
        rep.note(f"{r.label:<20} found in {r.kept:>3}/{r.answered:<3} answers{extra}")
    rep.note(f"Heard by at least one mode in {heard} of these {len(counted)} recording(s) (context only: "
             "all modes share one ear, so this is not the Gate 0 share).")
    gate_labels = [lab for lab in labels if lab.split("+")[0] in GATE0_MODES]
    gate_rows = [r for r in rows if r.label in gate_labels]
    if gate_rows:
        rep.note(f"Gate 0 share over all {len(counted)} that got an answer: "
                 f"{', '.join(share_text(r) for r in gate_rows)}.")
    rep.note("Gate 0 rule of thumb: voice stays the main path if transcribe or codemix keeps the")
    rep.note(f"nickname in at least {GATE0_SHARE:.0%} of at least {GATE0_MIN_RECORDINGS} recordings where "
             "she said it.")
    if not filtered:
        rep.note("If some recordings do not have the nickname (e.g. \"I'm lost\"), put chinna in the names")
        rep.note('of the ones that do and run again with --nickname-files "*chinna*".')
    gate = gate0_verdict(rows, gate_labels, filtered, dropped=len(dropped))
    if gate.verdict == "pass":
        rep.check("PASS", f"Gate 0 speech: {gate.text}. Voice can stay the main path.")
    elif gate.verdict == "fail":
        hint = ("" if filtered else " If she did not say the nickname in some of them, run again with "
                "--nickname-files to count only those.")
        rep.check("FAIL", f"Gate 0 speech: {gate.text}. Gate 0 answer is probably NO: make picture "
                          "tiles the main path and voice the bonus. (This is the Gate 0 answer, not a "
                          f"script error.{hint})")
    else:
        rep.check("WARN", f"Gate 0 speech not judged yet: {gate.text}.")
    if "translate" in modes:
        rep.check("INFO", 'Did translate mode turn the nickname into "little"? (chinna means little; '
                          "this is why Sahay never uses translate)")
        for label in [lab for lab in labels if lab.startswith("translate")]:
            rep.note(f'{label:<20} said "little" in {totals.little.get(label, 0)} of '
                     f"{len(totals.ms.get(label, []))} file(s)")
    rep.check("INFO", "Speed of each answer (upload + Sarvam's work), in milliseconds:")
    for label in labels:
        times = totals.ms.get(label, [])
        if times:
            rep.note(f"{label:<20} median {statistics.median(times):>6.0f} ms, slowest "
                     f"{max(times):>6.0f} ms ({len(times)} calls)")
    rep.note(f"Largest file Sarvam accepted: {totals.largest_ok_bytes / 1024:.0f} KB.")
    return gate


# =========================================================================================
# Check 2: voice samples
# =========================================================================================
NO_TTS_TEXT_TODO = ("a native speaker marks one data/voice_lines.csv row APPROVED with its te_text "
                    "(or pass --tts-text) for the voice samples")


def run_tts(sess: SarvamSession, rep: Reporter, args: argparse.Namespace, chars: dict[str, int],
            out_dir: Path) -> str | None:
    """Makes the voice samples. Returns what is still to do, or None if at least one was saved
    (a sample that failed is a FAIL line, which already decides the RESULT)."""
    text, source = pick_tts_text(args.tts_text, VOICE_LINES_CSV)
    if text is None:
        rep.check("INFO", f"{source} (data/voice_lines.csv, status=APPROVED), or pass --tts-text. "
                          "Voice samples skipped.")
        return NO_TTS_TEXT_TODO
    if len(text) > TTS_MAX_CHARS:
        rep.check("WARN", f"Voice sample text is {len(text)} characters; Sarvam takes at most "
                          f"{TTS_MAX_CHARS}. Voice samples skipped.")
        return f"give a voice sample text of at most {TTS_MAX_CHARS} characters"
    rep.check("INFO", f"Voice sample text from {source} ({len(text)} characters): {show_text(text, 120)}")
    for model, speaker, known in ((TTS_V3, args.v3_speaker, V3_SPEAKERS),
                                  (TTS_V4_FLASH, args.v4_speaker, V4_FLASH_TELUGU_SPEAKERS)):
        label = f"Voice sample {model} / {speaker}"
        if sess.stopped:
            rep.check("INFO", f"{label}: not sent (stopped after an earlier error).")
            continue
        if speaker not in known:
            rep.check("WARN", f"{label}: '{speaker}' is not in the {model} speaker list from Sarvam's "
                              "docs (16 Dec 2026). Trying anyway; Sarvam lists the valid names if it is wrong.")
        res = sess.tts(text, model, speaker, args.pace)
        for note in res.notes:
            rep.note(f"{model}: {note}")
        if not res.ok:
            assert res.problem is not None
            rep.check("FAIL", f"{label}: {explain(res.problem, sess.timeout_s)}", res.ms)
            continue
        chunks = (res.data or {}).get("audios")
        try:
            if not isinstance(chunks, list) or not chunks:
                raise ValueError("no 'audios' in the answer")
            audio = b"".join(base64.b64decode(c, validate=True) for c in chunks)
        except (ValueError, TypeError, binascii.Error) as exc:
            rep.check("FAIL", f"{label}: Sarvam answered but the audio could not be decoded ({exc}).", res.ms)
            continue
        chars[model] = chars.get(model, 0) + len(text)
        out = out_dir / safe_filename(model, speaker, TTS_CODEC)
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(audio)
        except OSError as exc:
            rep.check("FAIL", f"{label}: could not save {shown_path(out)} ({exc}).", res.ms)
            continue
        kind = sniff_audio(audio)
        status = "OK" if kind == TTS_CODEC else "WARN"
        extra = "" if kind == TTS_CODEC else f" - but it does not look like an mp3 (looks like: {kind})"
        rep.check(status, f"{label}: saved {shown_path(out)} ({len(audio) / 1024:.0f} KB){extra}", res.ms)
    if chars:
        rep.note("Next: a native speaker listens to the files in spikes/tts_samples/ and picks the")
        rep.note("voice (H4). Write the choice in docs/DECISIONS.md.")
        return None
    return "make the voice samples (see the lines above)"


def run_probe(sess: SarvamSession, rep: Reporter, chars: dict[str, int]) -> None:
    """No call got a normal answer yet (nothing sent, or only errors such as 'file too big'):
    check the key and the credits with one 2-character English voice (Sarvam has no balance
    API). The audio is thrown away."""
    why = "Nothing else was sent" if sess.sent == 0 else "No call got a normal answer from Sarvam yet"
    rep.check("INFO", f"{why}, so the key and credits are checked with one tiny "
                      f"English test voice ('{PROBE_TEXT}', {len(PROBE_TEXT)} characters, about Rs 0.01). "
                      "Nothing is saved.")
    res = sess.tts(PROBE_TEXT, TTS_V3, DEFAULT_V3_SPEAKER, None, language_code=PROBE_LANGUAGE)
    for note in res.notes:
        rep.note(f"key check: {note}")
    if not res.ok:
        assert res.problem is not None
        rep.check("FAIL", f"Key check: {explain(res.problem, sess.timeout_s)}", res.ms)
        return
    chars[TTS_V3] = chars.get(TTS_V3, 0) + len(PROBE_TEXT)
    rep.check("OK", "Key check: Sarvam answered, so the key works and there are credits.", res.ms)


# =========================================================================================
# Main
# =========================================================================================
HEADER = """\
Sahay reality check 0.7: Sarvam (Telugu speech-to-text and voice samples)
What it checks:
  1. Speech-to-text (Saaras v4, Telugu): sends every recording in spikes/recordings/ in the modes
     transcribe, codemix, translit and translate, shows what Sarvam heard and whether the
     nickname "chinna" survived. This answers Gate 0: "does Sarvam understand her Telugu?"
  2. Voice samples (Bulbul v3 and Bulbul v4-flash): saves one sample of an APPROVED Telugu line
     in spikes/tts_samples/ so a native speaker can pick the voice.
What it costs (Sarvam credits, Dec 2026 prices): speech-to-text Rs 0.49 per minute of audio for
  each mode; voices Rs 3.00 (v3) / Rs 2.00 (v4-flash) per 1,000 characters. A run with 15 short
  recordings costs about Rs 5. Recordings go only to Sarvam; saved files stay in spikes/ (git-ignored).
How to read it: OK = Sarvam answered. PASS / FAIL = the Gate 0 answer or a real problem.
  WARN = look at this. INFO = for your notes. The last line is RESULT: PASS, INCOMPLETE or FAIL.
"""

EPILOG = """\
examples (run from the repo root; PowerShell is fine):
  uv run --project backend python scripts/spike_sarvam.py
  uv run --project backend python scripts/spike_sarvam.py --keyword "<chinna written in Telugu script>"
  uv run --project backend python scripts/spike_sarvam.py --keyterms chinna --max-files 5
  uv run --project backend python scripts/spike_sarvam.py --skip-stt --tts-text "<a native speaker's line>"

needs SARVAM_API_KEY in .env (copy .env.example to .env first). Without it: SKIPPED, nothing sent.
A key that is too short (a placeholder such as "test") is refused before anything is sent.
If no call got a normal answer (nothing sent, or only errors such as "file too big"), it makes
one tiny English test voice (2 characters, about Rs 0.01) so the key and credits are still checked.

Gate 0 counts every recording that got an answer, as if she says the nickname in each one, and
needs at least 10 of them. If some recordings do not have the nickname (e.g. "I'm lost"), put
chinna in the names of the ones that do and add --nickname-files "*chinna*".
Recordings that could not be sent or got no answer (too big, longer than 30 s, empty ...) count
as lost for PASS; if they could change the answer, the result is INCOMPLETE: fix them and rerun.
An answer that is not shaped like Sarvam's (no 'transcript' text, no 'audios' list; e.g. a
Wi-Fi login page) is a FAIL "unexpected answer", never a sign that the key works.

last line:
  RESULT: PASS        transcribe or codemix kept the nickname in at least 70% of at least 10
                      recordings, and the voice samples were saved (or --skip-tts).
  RESULT: INCOMPLETE  the key works, but the Gate 0 question could not be judged yet (fewer than
                      10 recordings, no Telugu spelling of the nickname, no APPROVED line ...).
                      The line says what to do next.
  RESULT: FAIL        something failed (key, credits, network, a rejected call) or the nickname
                      was kept in fewer than 70% of those recordings.
exit code: 0 = PASS, INCOMPLETE or SKIPPED; 1 = at least one FAIL; 2 = wrong options.
"""


def _modes(text: str) -> list[str]:
    modes = parse_csv_list(text)
    bad = [m for m in modes if m not in STT_MODES]
    if bad or not modes:
        raise argparse.ArgumentTypeError(f"unknown mode(s) {', '.join(bad) or '(none)'}; "
                                         f"choose from {', '.join(STT_MODES)}")
    return modes


def _keyterms(text: str) -> list[str]:
    terms = parse_csv_list(text)
    problems = keyterm_problems(terms)
    if problems:
        raise argparse.ArgumentTypeError("; ".join(problems))
    return terms


def _positive(kind):
    def check(text: str):
        try:
            value = kind(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"'{text}' is not a number") from None
        if value <= 0:
            raise argparse.ArgumentTypeError("must be more than 0")
        return value
    return check


def _pace(text: str) -> float:
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{text}' is not a number") from None
    if not 0.5 <= value <= 2.0:
        raise argparse.ArgumentTypeError("pace must be between 0.5 and 2.0")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spike_sarvam.py",
        description="Gate 0 reality check for Sarvam: does Saaras v4 understand the grandparents' "
                    "Telugu recordings and keep the nickname 'chinna'? Also saves one Bulbul v3 and "
                    "one Bulbul v4-flash voice sample for a native speaker to judge.",
        epilog=EPILOG, formatter_class=argparse.RawDescriptionHelpFormatter)
    stt = parser.add_argument_group("speech-to-text")
    stt.add_argument("--recordings", metavar="FOLDER",
                     help="folder with the recordings (default: spikes/recordings, sub-folders included)")
    stt.add_argument("--keyword", action="append", metavar="WORD",
                     help="another spelling of the nickname to look for, e.g. the Telugu-script one. "
                          "Repeat it for more spellings. 'chinna' is always checked.")
    stt.add_argument("--nickname-files", action="append", metavar="PATTERN",
                     help="count only recordings whose names match this pattern for Gate 0, e.g. "
                          "\"*chinna*\" (use it when some recordings, like \"I'm lost\", do not have the "
                          "nickname). Repeat it for more patterns. Default: every recording counts")
    stt.add_argument("--modes", type=_modes, default=list(DEFAULT_STT_MODES), metavar="LIST",
                     help="comma-separated Saaras modes (default: transcribe,codemix,translit,translate; "
                          "also allowed: verbatim)")
    stt.add_argument("--keyterms", type=_keyterms, metavar="LIST",
                     help="comma-separated words to bias Sarvam towards, e.g. chinna. Runs every mode a "
                          "second time with them, to compare (doubles the speech-to-text cost)")
    stt.add_argument("--max-files", type=_positive(int), metavar="N",
                     help="send only the first N recordings (saves credits)")
    stt.add_argument("--skip-stt", action="store_true", help="do not run the speech-to-text check")
    tts = parser.add_argument_group("voice samples")
    tts.add_argument("--tts-text", metavar="TEXT",
                     help="Telugu line written by a native speaker (default: te_text of the first "
                          "APPROVED row in data/voice_lines.csv)")
    tts.add_argument("--v3-speaker", default=DEFAULT_V3_SPEAKER, metavar="NAME",
                     help=f"Bulbul v3 voice (default {DEFAULT_V3_SPEAKER}; Telugu picks: neha, priya, shubh, ratan)")
    tts.add_argument("--v4-speaker", default=DEFAULT_V4_SPEAKER, metavar="NAME",
                     help=f"Bulbul v4-flash voice (default {DEFAULT_V4_SPEAKER}; others: "
                          f"{', '.join(V4_FLASH_TELUGU_SPEAKERS[1:])})")
    tts.add_argument("--pace", type=_pace, metavar="X",
                     help="speaking speed 0.5-2.0 (Sarvam's default is 1.0; it suggests 0.8-0.9 for calm voices)")
    tts.add_argument("--skip-tts", action="store_true", help="do not make the voice samples")
    parser.add_argument("--timeout", type=_positive(float), default=30.0, metavar="SECONDS",
                        help="give up on one call after this many seconds (default 30)")
    return parser


def run(args: argparse.Namespace, key: str, transport: httpx.BaseTransport | None = None,
        sleep=time.sleep, out_dir: Path | None = None) -> int:
    rep = Reporter(secret=key)
    problem = key_problem(key)
    if problem:  # checked before any request: httpx would quote the whole key in its error
        rep.check("FAIL", f"SARVAM_API_KEY in .env: {problem}. Nothing was sent.")
        rep.say(result_line(rep.failed))
        return 1
    rep.check("INFO", f"Sarvam key found ({mask_key(key)}). Talking to {BASE_URL}.")
    totals = SttTotals()
    tts_chars: dict[str, int] = {}
    todo: list[str] = []
    done: list[str] = []
    with make_client(key, args.timeout, transport) as client:
        sess = SarvamSession(client, args.timeout, sleep, secret=key)
        if args.skip_stt:
            rep.check("INFO", "Speech-to-text skipped (--skip-stt).")
            todo.append("run without --skip-stt to answer the Gate 0 speech question")
        else:
            gate = run_stt(sess, rep, args, totals)
            if gate.verdict == "pass":
                done.append(f"Gate 0 speech: {gate.text}")
            elif gate.verdict == "incomplete":
                todo.append(gate.text)
        if args.skip_tts:
            rep.check("INFO", "Voice samples skipped (--skip-tts).")
        else:
            tts_todo = run_tts(sess, rep, args, tts_chars, out_dir or TTS_SAMPLES_DIR)
            if tts_todo:
                todo.append(tts_todo)
            elif tts_chars:
                done.append("voice samples saved")
        if sess.succeeded == 0 and not sess.stopped:  # an error answer proves neither key nor credits
            run_probe(sess, rep, tts_chars)
    if sess.stopped:
        rep.check("INFO", f"Stopped early: {explain(sess.stopped, args.timeout)} Later calls were not sent.")
    stt_rs, tts_rs = stt_cost_rs(totals.billed), tts_cost_rs(tts_chars)
    exact = all(d is not None for d in totals.billed)
    rep.check("INFO", f"Approximate cost of this run: speech-to-text {'about' if exact else 'at most'} "
                      f"Rs {stt_rs:.2f} ({len(totals.billed)} answered calls) + voices Rs {tts_rs:.2f} "
                      f"({sum(tts_chars.values())} characters) = Rs {stt_rs + tts_rs:.2f}. "
                      f"Sarvam answered {sess.answered} of {sess.sent} request(s), "
                      f"{sess.succeeded} of them normally.")
    rep.note("Exact figure: Sarvam dashboard -> Settings -> Usage. Write the results under Gate 0 in")
    rep.note("docs/DECISIONS.md.")
    rep.note("OK lines only mean Sarvam answered. RESULT is PASS only when the Gate 0 speech line")
    rep.note("above is PASS (and the voice samples were saved, unless --skip-tts).")
    if not done and sess.succeeded and not rep.failed:  # only a normal (2xx) answer proves the key
        done.append("the key works and Sarvam answered")
    rep.say(result_line(rep.failed, todo, "; ".join(done)))
    return 1 if rep.failed else 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    if ENV_FILE.exists():
        load_dotenv(ENV_FILE, override=False)
    print(HEADER, flush=True)
    key = (os.environ.get("SARVAM_API_KEY") or "").strip()
    if not key:
        print("SKIPPED: set SARVAM_API_KEY in .env (copy .env.example to .env first)")
        return 0
    try:
        return run(args, key)
    except KeyboardInterrupt:
        print("\nStopped by you (Ctrl+C) before the end.")
        print("RESULT: FAIL (stopped before the end)")
        return 1
    except Exception as exc:  # noqa: BLE001 - a raw traceback could show the key; print a scrubbed line
        print(redact(f"Unexpected error, the script stopped: {type(exc).__name__}: {exc}", key))
        print("RESULT: FAIL (unexpected error; please send this output to the Core session)")
        return 1


if __name__ == "__main__":
    sys.exit(main())
