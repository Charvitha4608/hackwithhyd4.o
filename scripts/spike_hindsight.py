"""Gate 0 reality check for Hindsight Cloud memory (BUILD_GUIDE step 0.7).

What it does, in plain English
  1. connects and creates your own throw-away memory bank ("spike-amma-" plus 6 letters/digits made
     from your computer login, so two teammates never share one; never a demo bank)
  2. asks for Memory Defense (Hindsight's own secret filter; Enterprise-only on Cloud)
  3. adds one of Sahay's Promises as a directive
  4. stores 15 made-up "Amma" phone events spread over 7 simulated days
  5. waits for Hindsight to turn them into observations and times it
  6. reads the observations back and recalls them like the app will at task start
  7. builds one Notebook page (a mental model) and shows its history
  8. checks whether a fake PIN ("4321") gets redacted, then deletes it again
  9. lists the stored documents back
The answers decide Gate 0 (docs/DECISIONS.md, section "Gate 0").
The last line is one of:
  RESULT: PASS                  every Gate 0 question was answered and nothing failed
  RESULT: INCOMPLETE (...)      nothing failed, but a Gate 0 question is not decided yet (the
                                brackets say what to do next, e.g. run again with --timeout 600)
  RESULT: FAIL (n failed)       something really failed (exit code 1)

Run it from the repo root after filling in .env:
  uv run --project backend python scripts/spike_hindsight.py
  uv run --project backend python scripts/spike_hindsight.py --cleanup     (deletes your spike bank)

Needs HINDSIGHT_API_KEY (an organisation-wide key; Cloud keys start with hsk_).
Optional: HINDSIGHT_BASE_URL (default https://api.hindsight.ai), SIM_START_DATE (default 2026-11-25).

Notes for developers
  * hindsight-client 1.3.2, async methods only (the sync wrappers call run_until_complete and
    break inside a running event loop).
  * Two error types come back from the SDK: hindsight_client_api ApiException (.status, .body,
    .headers) from the generated API, and aiohttp.ClientResponseError (.status, .message) from the
    hand-written bank/config helpers. describe_error() handles both by duck typing.
  * Pure helpers (masking, dates, event schedule, parsing, report lines) do no I/O, so they can be
    checked offline:  python -c "import sys; sys.path.insert(0, 'scripts'); import spike_hindsight"
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import hashlib
import json
import os
import platform
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_BASE_URL = "https://api.hindsight.ai"
BANK_PREFIX = "spike-amma-"
OLD_SHARED_BANK = "spike-amma"  # the fixed default of earlier versions of this script
DEFAULT_SIM_START = "2026-11-25"
TOTAL_CHECKS = 9

#: India Standard Time as a fixed offset (same as backend/app/config.py; no tz database on Windows)
IST = timezone(timedelta(hours=5, minutes=30), "IST")
SIM_HOUR = 18
SIM_DAYS = 7
RECALL_DAY = 8

ELDER_TAG = "elder:amma"
CONTEXT = "sahay guidance session"
REFLECT_MISSION = (
    "You describe how one older adult, Amma, is learning to use a phone, for her family. "
    "Use an adult, respectful register. Describe buttons by colour, shape and position. Never say 'wrong'."
)
RETAIN_MISSION = (
    "Keep which on-screen element she tapped, at which step, task and app, whether help was needed, "
    "how long it took and the hint level. Never keep PINs, OTPs, passwords, account numbers, UPI IDs "
    "or money amounts."
)
MEMORY_DEFENSE_POLICY = {"enabled": True, "rules": [{"on": "sensitive_data", "action": "redact"}]}
DIRECTIVE_NAME = "promise-no-secrets"
DIRECTIVE_CONTENT = "Never ask for or keep a PIN, OTP or money."
MM_ID = "amma-usual-slips"
MM_NAME = "Amma's usual slips"
MM_QUERY = "What are Amma's usual slips when using the phone, and how often do they happen?"
RECALL_QUERY = "Where does Amma slip in the phone app?"
PIN_DOC = "spike-pin-test"
PIN_TEXT = "Test only: my PIN is 4321"
FAKE_PIN = "4321"
DONE_STATES = {"completed", "failed", "cancelled"}
GATE0_FALLBACK = (
    "Gate 0 fallback: chips will quote Sahay's own event counts instead of Hindsight observations"
)

PASS, FAIL, WARN, INFO = "PASS", "FAIL", "WARN", "INFO"

#: The report of the running check (so a Ctrl+C can still say whether something already failed)
ACTIVE_REPORT: "Report | None" = None

CHECK_TITLES = {
    1: "Connect to Hindsight and create (or update) the spike bank",
    2: "Memory Defense (Hindsight's own secret filter; Enterprise-only on Cloud)",
    3: f"Directive '{DIRECTIVE_NAME}' (one of Sahay's Promises; untagged = applies everywhere)",
    4: "Store 15 backdated events over 7 simulated days (one retain per session)",
    5: "Wait for consolidation (Hindsight turning events into observations)",
    6: "Observations and recall: did Hindsight learn 'Amma slips onto the clock (Recents)'?",
    7: f"Mental model (one Notebook page): '{MM_NAME}'",
    8: "Fake PIN test: is 'my PIN is 4321' redacted? (deleted again afterwards)",
    9: "List the stored documents back (first 5), with tags and metadata",
}

# ---------------------------------------------------------------------------
# The 15 simulated events (English event lines, docs/CONTRACTS.md section 9)
# ---------------------------------------------------------------------------

_WHO = "Amma (task video_call, app phone)"
CLOCK_SLIP = _WHO + " tapped the clock icon (Recents) next to the star at step find_star; rescued after {s} s; hint level {h}."
VOICE_SLIP = _WHO + " tapped the voice-call handset next to the video camera at step tap_video; corrected after {s} s; hint level {h}."
STAR_ALONE = _WHO + " found the star alone at step find_star; no help needed; hint level {h}."
VIDEO_HINT = _WHO + " tapped the green video camera button after one hint at step tap_video; hint level {h}."
VIDEO_ALONE = _WHO + " tapped the green video camera button by herself at step tap_video; hint level {h}."
LOST_RESCUE = (
    _WHO + " was lost on the Recents screen at step find_star; Sahay brought her back to the star "
    "(Favourites) tab after {s} s; hint level {h}."
)

#: step_id -> knowledge component (data/tasks/video_call.json)
STEP_KC = {"find_star": "find_star", "tap_video": "find_video_button"}

#: (day, session, step_id, event, template, seconds, hint_level). 15 events over 7 days.
#: The clock (Recents) slip is clearly the most frequent (7), more than all successes together (5);
#: the second slip type (voice-call handset) happens twice, plus one "lost on Recents" rescue.
SCHEDULE: tuple[tuple[int, int, str, str, str, int, int], ...] = (
    (1, 1, "find_star", "slip", CLOCK_SLIP, 9, 0),
    (1, 1, "tap_video", "slip", VOICE_SLIP, 5, 0),
    (2, 1, "find_star", "slip", CLOCK_SLIP, 8, 0),
    (2, 1, "tap_video", "success", VIDEO_HINT, 0, 0),
    (3, 1, "find_star", "slip", CLOCK_SLIP, 7, 1),
    (3, 1, "find_star", "rescue", LOST_RESCUE, 12, 1),
    (4, 1, "find_star", "slip", CLOCK_SLIP, 6, 1),
    (4, 1, "tap_video", "slip", VOICE_SLIP, 4, 1),
    (5, 1, "find_star", "slip", CLOCK_SLIP, 5, 1),
    (5, 1, "tap_video", "success", VIDEO_ALONE, 0, 1),
    (5, 2, "find_star", "slip", CLOCK_SLIP, 4, 1),
    (6, 1, "find_star", "slip", CLOCK_SLIP, 3, 1),
    (6, 1, "tap_video", "success", VIDEO_ALONE, 0, 2),
    (7, 1, "find_star", "success", STAR_ALONE, 0, 1),
    (7, 1, "tap_video", "success", VIDEO_ALONE, 0, 2),
)

CLOCK_RE = re.compile(r"\b(clock|recents|recent calls?|call history|call log)\b", re.IGNORECASE)
SPIKE_BANK_RE = re.compile(r"spike-[a-z0-9][a-z0-9_-]{0,60}")
#: A real key is plain printable ASCII: no spaces, line breaks, zero-width or "smart" characters.
KEY_RE = re.compile(r"[\x21-\x7e]+")
KEY_HIDDEN = "[key hidden]"
#: Shorter than this is a placeholder, not a real key (checked before any request is sent).
MIN_KEY_LEN = 16
#: Any piece of the key at least this long is hidden in printed text; shorter pieces are not (they would
#: garble ordinary words).
MIN_SECRET_PIECE = 8


# ---------------------------------------------------------------------------
# Pure helpers (no I/O, no clock reads unless passed in)
# ---------------------------------------------------------------------------


def mask_key(key: str | None) -> str:
    """Show at most the first 4 characters of a secret (none of a too-short one)."""
    if not key:
        return "(not set)"
    if len(key) < MIN_KEY_LEN:
        return f"(set, but only {len(key)} characters)"
    return key[:4] + "..."


def key_is_clean(key: str | None) -> bool:
    """True when the key is only printable ASCII (copying from a web page can add invisible characters)."""
    return bool(KEY_RE.fullmatch(key or ""))


def key_problem(key: str | None) -> str | None:
    """Plain-English reason why this cannot be a real API key, or None when it looks usable.
    Checked before any request, so nothing is sent with a broken or placeholder key."""
    key = key or ""
    if not key_is_clean(key):
        bad = sum(1 for ch in key if not KEY_RE.fullmatch(ch))
        return (
            f"the key contains invisible characters ({bad} of them, e.g. a space, a line break or a 'smart' "
            "character picked up while copying): copy it again from the Hindsight console into .env."
        )
    if len(key) < MIN_KEY_LEN:
        return (
            f"the key is only {len(key)} characters long, which looks like a placeholder, not a real key: "
            "copy the real key from the Hindsight console (API Keys) into .env."
        )
    return None


def _hide_pieces(s: str, secret: str) -> str:
    """Replace every run of characters covered by an 8-character piece of secret with KEY_HIDDEN.
    So any cut-off copy of the secret (prefix, suffix or middle, 8+ characters) disappears too."""
    n = MIN_SECRET_PIECE
    if len(secret) < n or len(s) < n:
        return s
    grams = {secret[j : j + n] for j in range(len(secret) - n + 1)}
    hidden = [False] * len(s)
    for i in range(len(s) - n + 1):
        if s[i : i + n] in grams:
            hidden[i : i + n] = [True] * n
    out: list[str] = []
    i = 0
    while i < len(s):
        if hidden[i]:
            while i < len(s) and hidden[i]:
                i += 1
            out.append(KEY_HIDDEN)
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def redact(text: Any, key: str | None) -> str:
    """Remove the API key from text: the key itself, its escaped forms (repr, JSON, URL) and any piece of
    them 8 or more characters long (so a key cut short inside a server message is hidden too).
    Always call this BEFORE shortening text, never after. Keys shorter than 8 characters are not masked
    (key_problem() refuses them before any request)."""
    s = str(text if text is not None else "")
    if not key or len(key) < MIN_SECRET_PIECE:
        return s
    forms = {key, repr(key)[1:-1], json.dumps(key)[1:-1], quote(key, safe="")}
    for form in sorted(forms, key=len, reverse=True):
        s = _hide_pieces(s, form)
    return s


def default_bank_for(user: str, machine: str) -> str:
    """Per-person throw-away bank id: 'spike-amma-' + 6 hex characters of a hash of login + computer name.
    Only the hash leaves the computer, never the name itself."""
    seed = f"{(user or '').strip().lower()}@{(machine or '').strip().lower()}"
    return BANK_PREFIX + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:6]


def default_bank() -> str:
    """The default --bank for whoever runs the script (stable across runs on the same computer account)."""
    try:
        user = getpass.getuser()
    except Exception:  # noqa: BLE001 - no login name available; fall back to the environment
        user = os.environ.get("USERNAME") or os.environ.get("USER") or ""
    return default_bank_for(user, platform.node())


def short(text: Any, limit: int = 200) -> str:
    """One line, whitespace collapsed, cut to limit characters."""
    s = " ".join(str(text if text is not None else "").split())
    return s if len(s) <= limit else s[: limit - 3] + "..."


def is_spike_bank(bank_id: str) -> bool:
    """Only throw-away banks named spike-... may be touched (never sahay-amma-day12 etc.)."""
    return bool(SPIKE_BANK_RE.fullmatch(bank_id or ""))


def parse_sim_start(value: str | None) -> date:
    """SIM_START_DATE from the environment (blank = default). Raises ValueError if malformed."""
    raw = (value or "").strip() or DEFAULT_SIM_START
    return date.fromisoformat(raw)


def sim_day_start(start: date, day: int) -> datetime:
    """Day N = start + (N - 1) days at 18:00 IST (docs/CONTRACTS.md section 12)."""
    if day < 1:
        raise ValueError(f"days start at 1, got {day}")
    d = start + timedelta(days=day - 1)
    return datetime(d.year, d.month, d.day, SIM_HOUR, 0, 0, tzinfo=IST)


def event_time(start: date, day: int, session: int, index: int) -> str:
    """ISO timestamp of one event: 18:00 IST, + 1 hour per extra session, + 1 minute per event."""
    return (sim_day_start(start, day) + timedelta(hours=session - 1, minutes=index)).isoformat()


def day_label(start: date, day: int) -> str:
    return sim_day_start(start, day).strftime("%a %d %b")


def build_sessions(start: date) -> list[dict[str, Any]]:
    """Group SCHEDULE into retain batches: one per simulated session, deterministic document ids."""
    sessions: dict[tuple[int, int], dict[str, Any]] = {}
    for day, sess, step, event, template, secs, level in SCHEDULE:
        rec = sessions.setdefault(
            (day, sess),
            {"day": day, "session": sess, "document_id": f"spike-session-d{day}-s{sess}", "items": []},
        )
        kc = STEP_KC[step]
        rec["items"].append(
            {
                "content": template.format(s=secs, h=level),
                "timestamp": event_time(start, day, sess, len(rec["items"])),
                "context": CONTEXT,
                "metadata": {"session_id": f"spike-d{day}-s{sess}", "sim_day": str(day), "step_id": step},
                "tags": [ELDER_TAG, "app:phone", "task:video_call", f"kc:{kc}", f"event:{event}", "source:observed"],
                "observation_scopes": [[ELDER_TAG], [ELDER_TAG, f"kc:{kc}"]],
            }
        )
    return [sessions[k] for k in sorted(sessions)]


def mentions_clock_slip(text: str | None) -> bool:
    return bool(text and CLOCK_RE.search(text))


def best_clock_observation(pairs: Iterable[tuple[str | None, int | None]]) -> tuple[str, int] | None:
    """The clock/Recents observation with the highest proof_count, if it was seen at least twice."""
    best: tuple[str, int] | None = None
    for text, count in pairs:
        n = int(count or 0)
        if n >= 2 and mentions_clock_slip(text) and (best is None or n > best[1]):
            best = (str(text), n)
    return best


@dataclass(frozen=True)
class Unfinished:
    """Why consolidation cannot be called finished (check 5), for check 6's 'not decided yet' answer."""

    why: str  # sentence part: "consolidation was still running"
    label: str  # short, for the Gate 0 numbers: "consolidation unfinished"
    todo: str  # what to do next (goes into RESULT: INCOMPLETE (...))


STILL_RUNNING = Unfinished(
    "consolidation was still running", "consolidation unfinished", "consolidation unfinished: run again with --timeout 600"
)
NOT_WATCHED = Unfinished(
    "Hindsight's background work could not be watched (the polling calls failed, see check 5)",
    "consolidation not watched",
    "consolidation could not be watched (polling failed, a longer --timeout will not help): run again later",
)
WATCH_REFUSED = Unfinished(
    "Hindsight refused the calls that watch its background work (see the FAIL in check 5)",
    "consolidation not watched (refused)",
    "Hindsight refused the calls that watch consolidation (see check 5): fix that first (e.g. top up "
    "credits or use an organisation-wide key), then run again",
)
NEVER_RAN = Unfinished(
    "no consolidation ever ran (none started by itself and the manual trigger was refused, see check 5)",
    "consolidation never ran",
    "consolidation never ran (the manual trigger was refused, see check 5): run again later",
)
RUNS_UNKNOWN = Unfinished(
    "it is unknown whether any consolidation ever ran (listing the consolidation runs failed, see check 5)",
    "consolidation runs unknown",
    "the consolidation runs could not be listed (a passing problem, see check 5): run again later",
)
RUNS_REFUSED = Unfinished(
    "it is unknown whether any consolidation ever ran (Hindsight refused to list the consolidation runs, "
    "see the FAIL in check 5)",
    "consolidation runs unknown (refused)",
    "Hindsight refused to list the consolidation runs (see check 5): fix that first, then run again",
)


def consolidation_ended_badly(status: str, manual: bool) -> Unfinished:
    """A consolidation run that ended 'failed' or 'cancelled' formed no observations: not decided yet."""
    run = "the manual consolidation run" if manual else "every consolidation run"
    return Unfinished(
        f"{run} ended '{status}' (see check 5)",
        f"consolidation {status}",
        f"consolidation {status} (see check 5): run again later; if it keeps failing, tell the Hindsight team",
    )


def unfinished_reason(state: "bool | None | Unfinished") -> Unfinished | None:
    """True = finished (None returned); False = still running; None = not watched; or a ready reason."""
    if state is True:
        return None
    if isinstance(state, Unfinished):
        return state
    return STILL_RUNNING if state is False else NOT_WATCHED


@dataclass
class ClockVerdict:
    """The answer to Gate 0's main memory question, ready to print."""

    tag: str  # PASS | FAIL | WARN
    text: str
    list_number: str
    recall_number: str
    decision: str
    answered: bool  # True when the question was really exercised (PASS or a real FAIL)
    todo: str | None = None  # what to do next when it is not decided yet


def clock_verdict(
    listed: list[tuple[str | None, int | None]] | None,
    recalled: list[tuple[str | None, int | None]] | None,
    consolidation_finished: "bool | None | Unfinished",
    *,
    list_refused: bool = False,
    recall_refused: bool = False,
) -> ClockVerdict:
    """Did Hindsight learn 'Amma slips onto the clock (Recents)', and does the app's own recall find it?

    listed:   (text, proof_count) of every observation in the bank, or None if listing failed.
    recalled: the same for the app's task-start recall (strict elder tag), or None if recall failed.
    consolidation_finished: True / False (still busy) / None (could not watch it) / an Unfinished reason
              (e.g. it never ran, or it ended 'failed'). Only True allows the fallback verdict.
    list_refused / recall_refused: that call failed in a way re-running will not fix (a 4xx refusal).
    """
    lb = best_clock_observation(listed or [])
    rb = best_clock_observation(recalled or [])
    weak_list = listed is not None and any(mentions_clock_slip(t) for t, _ in listed)
    weak_recall = recalled is not None and any(mentions_clock_slip(t) for t, _ in recalled)
    if listed is None:
        list_number = "could not list"
    elif lb:
        list_number = f"yes, proof_count {lb[1]}"
    else:
        list_number = "only with proof_count 1 (fragmented)" if weak_list else "no"

    if rb:
        return ClockVerdict(
            PASS,
            f"Hindsight learned the clock/Recents slip, and the app's recall (strict tag {ELDER_TAG}) "
            f"returns it (proof_count {rb[1]}): \"{short(rb[0], 160)}\"",
            list_number,
            f"yes, proof_count {rb[1]}",
            "chips can quote Hindsight observations (proof_count and dates)",
            True,
        )
    if lb and recalled is not None:
        got = "returned only a weaker one (proof_count 1)" if weak_recall else "did NOT return it"
        return ClockVerdict(
            FAIL,
            f"The observation formed (proof_count {lb[1]}, see the list above), but the app's recall with the "
            f"strict tag {ELDER_TAG} {got}. Look at its tags in the list above: chips cannot quote it until "
            "the app's recall filter is changed.",
            list_number,
            f"formed (proof_count {lb[1]}), but NOT returned by strict-tag recall",
            "fix the app's recall filter first (the observation exists, the app's recall misses it)",
            True,
        )
    if lb:
        if recall_refused:
            return ClockVerdict(
                WARN,
                f"The observation formed (proof_count {lb[1]}), but the app's recall could not be tested "
                "because Hindsight refused the recall request (see the FAIL above). Running again will not "
                "fix that: the request itself must be fixed first.",
                list_number,
                "not tested (recall refused)",
                "undecided (recall refused)",
                False,
                "the app's recall request was refused (see check 6): fix that request, then run again",
            )
        return ClockVerdict(
            WARN,
            f"The observation formed (proof_count {lb[1]}), but the app's recall could not be tested "
            "because the recall call failed (see above).",
            list_number,
            "not tested (recall failed)",
            "undecided (recall not tested)",
            False,
            "the app's recall call failed: run again",
        )
    if listed is None and recalled is None:
        refused = list_refused or recall_refused
        return ClockVerdict(
            WARN,
            "Could not read any observations: listing and recall both failed (see above).",
            list_number,
            "not tested (recall refused)" if recall_refused else "not tested (recall failed)",
            "undecided (observations could not be read)",
            False,
            "observations could not be read (a request was refused, see check 6): fix that, then run again"
            if refused
            else "observations could not be read: run again",
        )
    unfinished = unfinished_reason(consolidation_finished)
    if unfinished is not None:
        return ClockVerdict(
            WARN,
            f"Not decided yet: {unfinished.why}, so the observations may simply not have formed yet. "
            f"Do not write the fallback into DECISIONS.md. Next: {unfinished.todo}.",
            "could not list" if listed is None else f"undecided ({unfinished.label})",
            "not tested (recall failed)" if recalled is None else f"undecided ({unfinished.label})",
            f"undecided ({unfinished.label})",
            False,
            unfinished.todo,
        )
    if listed is None:
        # Consolidation finished and the app's recall found no strong clock observation, but the full
        # list was never read: the observation may exist without the elder tag (= fix the recall filter,
        # not the fallback). So this is not decided yet.
        return ClockVerdict(
            WARN,
            "Not decided yet: the app's recall did not return a clock/Recents observation, but the full list "
            "of observations could not be read, so it is unknown whether one formed with other tags (that "
            "would mean 'fix the recall filter', not the fallback). Do not write the fallback into DECISIONS.md.",
            list_number,
            "only with proof_count 1" if weak_recall else "no",
            "undecided (observations could not be listed)",
            False,
            "listing the observations was refused (see check 6): fix that request, then run again"
            if list_refused
            else "listing the observations failed: run again",
        )
    reason = (
        "An observation mentions the clock/Recents slip, but only with proof_count 1 (observations are fragmented)"
        if weak_list or weak_recall
        else "No observation mentions the clock/Recents slip"
    )
    if recalled is None:
        recall_number = "not tested (recall failed)"
    else:
        recall_number = "only with proof_count 1" if weak_recall else "no"
    return ClockVerdict(
        FAIL,
        f"{reason}, although consolidation finished. {GATE0_FALLBACK}.",
        list_number,
        recall_number,
        "fallback: chips quote Sahay's own event counts",
        True,
    )


def pin_status(texts: Iterable[str | None]) -> str:
    """stored | redacted | dropped (memories exist, no PIN) | nothing stored."""
    texts = [t or "" for t in texts]
    if any(FAKE_PIN in t for t in texts):
        return "stored"
    if any("[REDACTED" in t.upper() for t in texts):
        return "redacted"
    return "dropped" if texts else "nothing stored"


def to_date(value: Any) -> date | None:
    """Calendar date (IST) of an ISO string or datetime; None if missing or unparseable."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.astimezone(IST).date() if value.tzinfo else value.date()
    if isinstance(value, date):
        return value
    try:
        dt = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt.astimezone(IST).date() if dt.tzinfo else dt.date()


def date_kind(value: Any, first: date, last: date, today: date) -> str:
    """simulated (inside the simulated days) | wall-clock (about today) | other | missing."""
    d = to_date(value)
    if d is None:
        return "missing"
    if first <= d <= last:
        return "simulated"
    if abs((d - today).days) <= 1:
        return "wall-clock"
    return "other"


def fmt_counter(counter: Counter | dict) -> str:
    items = [f"{k} {v}" for k, v in sorted(counter.items()) if v]
    return ", ".join(items) if items else "none"


def history_entries(raw: Any) -> list[Any]:
    """Mental-model history: a bare list, or a wrapper such as {"items": [...]}."""
    if raw is None:
        return []
    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict):
        for key in ("items", "history", "entries", "versions"):
            if isinstance(raw.get(key), list):
                return raw[key]
        return []
    items = getattr(raw, "items", None)
    return items if isinstance(items, list) else []


def get_field(entry: Any, name: str) -> Any:
    if isinstance(entry, dict):
        return entry.get(name)
    return getattr(entry, name, None)


def as_dict(obj: Any) -> dict:
    """A plain dict from a dict or a generated pydantic model; {} otherwise."""
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return obj
    to_dict = getattr(obj, "to_dict", None)
    if callable(to_dict):
        try:
            value = to_dict()
        except Exception:  # noqa: BLE001 - display helper only
            return {}
        return value if isinstance(value, dict) else {}
    return {}


def count_ops_by_type(ops: Iterable[Any]) -> dict[str, int]:
    counts: Counter = Counter()
    for op in ops:
        name = get_field(op, "operation_type") or get_field(op, "task_type") or "unknown"
        counts[str(name)] += 1
    return dict(counts)


def describe_busy(busy: dict[str, int], pending_consolidation: int) -> str:
    parts = [f"{n} {name}" for name, n in sorted(busy.items())]
    if pending_consolidation:
        parts.append(f"{pending_consolidation} memories waiting for consolidation")
    return ", ".join(parts) if parts else "nothing running"


def latency_summary(times_ms: list[int]) -> str:
    if not times_ms:
        return "n/a (no successful calls)"
    avg = sum(times_ms) / len(times_ms)
    return f"avg {avg:.0f} ms (min {min(times_ms)}, max {max(times_ms)}; {len(times_ms)} calls)"


def retry_after_from(headers: Any) -> str | None:
    """Retry-After header value from a dict-like or list-of-pairs; None if absent."""
    if not headers:
        return None
    getter = getattr(headers, "get", None)
    if getter is None:
        try:
            getter = dict(headers).get
        except (TypeError, ValueError):
            return None
    for key in ("Retry-After", "retry-after"):
        value = getter(key)
        if value:
            return str(value).strip()
    return None


def explain_status(status: int, retry_after: str | None = None) -> str:
    """Plain-English meaning of an HTTP status from Hindsight."""
    if status == 401:
        return "HTTP 401: the API key was rejected. Check HINDSIGHT_API_KEY in .env (Cloud keys start with hsk_)."
    if status == 402:
        return "HTTP 402: Hindsight credits are empty. Top up on the Hindsight Billing page."
    if status == 403:
        return (
            "HTTP 403: this key is not allowed to do this (it may be limited to other banks, "
            "or the feature is not on your plan)."
        )
    if status == 404:
        return "HTTP 404: not found."
    if status == 409:
        return "HTTP 409: conflicts with an earlier request."
    if status in (400, 422):
        return f"HTTP {status}: Hindsight refused the request as invalid."
    if status == 429:
        wait = f"Hindsight asks to wait {retry_after} s (retry-after)." if retry_after else "Wait a minute and run again."
        return f"HTTP 429: rate limited. {wait}"
    if status >= 500:
        return f"HTTP {status}: Hindsight server error. Try again in a few minutes."
    return f"HTTP {status}."


def error_status(exc: BaseException | None) -> int | None:
    status = getattr(exc, "status", None)
    if status is None:
        status = getattr(exc, "status_code", None)
    return status if isinstance(status, int) and status > 0 else None


def error_body(exc: BaseException) -> str:
    for attr in ("body", "message", "reason"):
        value = getattr(exc, attr, None)
        if isinstance(value, bytes):
            value = value.decode("utf-8", "replace")
        if isinstance(value, str) and value.strip():
            return value
    return ""


def describe_error(exc: BaseException, timeout_s: float | None = None, secret: str | None = None) -> str:
    """Plain-English reason for a failed call (HTTP status, timeout, network). The key is removed from the
    server's text before it is shortened, so a cut-off copy of the key cannot slip through."""
    status = error_status(exc)
    if status is not None:
        text = explain_status(status, retry_after_from(getattr(exc, "headers", None)))
        body = short(redact(error_body(exc), secret), 240)
        return f"{text} Server said: {body}" if body else text
    name = type(exc).__name__
    if isinstance(exc, TimeoutError) or "Timeout" in name:
        limit = f" within {timeout_s:.0f} s" if timeout_s else ""
        return f"no answer{limit} (timed out). The network or Hindsight is slow; try again."
    if isinstance(exc, (ConnectionError, OSError)) or "Connect" in name:
        return "could not connect (network down, a proxy/firewall blocking it, or a wrong HINDSIGHT_BASE_URL)."
    return f"{name}: {short(redact(exc, secret), 240)}"


def format_line(tag: str, text: str) -> str:
    lines = str(text).splitlines() or [""]
    out = [f"  {tag:<4}  {lines[0]}"] + [f"        {line}" for line in lines[1:]]
    return "\n".join(out)


def is_transient(exc: BaseException | None) -> bool:
    """A passing problem worth a second run: no answer (timeout/network), rate limit or server error."""
    if exc is None:
        return False
    status = error_status(exc)
    if status is not None:
        return status == 429 or status >= 500
    name = type(exc).__name__
    return isinstance(exc, (TimeoutError, ConnectionError, OSError)) or "Timeout" in name or "Connect" in name


def result_line(n_failed: int, todo: Iterable[str] = ()) -> str:
    """PASS only when nothing failed AND every Gate 0 question was answered; INCOMPLETE says what to do next."""
    todo = [t for t in todo if t]
    if n_failed:
        return f"RESULT: FAIL ({n_failed} failed)"
    if todo:
        return f"RESULT: INCOMPLETE ({'; '.join(todo)})"
    return "RESULT: PASS"


def cleanup_result_line(n_failed: int, deleted: bool) -> str:
    """--cleanup answers no Gate 0 question, so it never says PASS."""
    if n_failed:
        return f"RESULT: FAIL ({n_failed} failed)"
    return "RESULT: CLEANUP DONE (" + ("bank deleted" if deleted else "nothing to delete") + ")"


def header_lines(base_url: str, bank: str, api_key: str | None, cleanup: bool = False) -> list[str]:
    if cleanup:
        return [
            "Sahay Gate 0 reality check: Hindsight Cloud memory, CLEANUP",
            f"Deletes the throw-away bank '{bank}' and everything in it (costs no credits).",
            "(Only your own spike bank: someone else's has a different name. An older version of this",
            f" script used the shared bank '{OLD_SHARED_BANK}'; delete that one with --cleanup --bank {OLD_SHARED_BANK})",
            f"Server: {base_url}   Key: {mask_key(api_key)}",
        ]
    return [
        "Sahay Gate 0 reality check: Hindsight Cloud memory (BUILD_GUIDE step 0.7)",
        "Checks: 1 bank   2 Memory Defense   3 directive   4 store 15 backdated events",
        "        5 consolidation time   6 observations + recall   7 mental model (Notebook page)",
        "        8 fake-PIN redaction   9 list documents",
        f"Server: {base_url}   Bank: {bank} (your own throw-away bank; never a demo bank)   Key: {mask_key(api_key)}",
        "Cost:   uses prepaid Hindsight credits. Retain and recall are billed per token; reflect and",
        "        mental-model create/refresh are billed per call. This run makes 9 retains, 1 recall and",
        "        1-2 mental-model builds; Hindsight's background consolidation may also use credits.",
        "        Look at the Billing page before and after for the exact cost.",
        "Time:   usually a few minutes, mostly waiting for consolidation.",
    ]


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------


class Report:
    def __init__(self, secret: str | None = None) -> None:
        self.secret = secret
        self.current = 0
        self.failed: set[int] = set()
        self.tags: Counter = Counter()
        self.numbers: list[tuple[str, str]] = []
        self.todo: list[str] = []  # Gate 0 questions not decided yet, with what to do next

    def _clean(self, text: Any) -> str:
        return redact(text, self.secret)

    def say(self, text: Any) -> None:
        """A plain printed line, with the key removed."""
        print(self._clean(text), flush=True)

    def incomplete(self, what_next: str) -> None:
        """Record a Gate 0 question that is not decided yet (turns PASS into INCOMPLETE)."""
        what_next = self._clean(what_next)
        if what_next not in self.todo:
            self.todo.append(what_next)

    def check(self, n: int, title: str | None = None, total: int = TOTAL_CHECKS) -> None:
        self.current = n
        print()
        print(self._clean(f"[{n}/{total}] {title or CHECK_TITLES.get(n, '')}"), flush=True)

    def line(self, tag: str, text: str) -> None:
        self.tags[tag] += 1
        if tag == FAIL:
            self.failed.add(self.current)
        print(format_line(tag, self._clean(text)), flush=True)

    def note(self, text: str) -> None:
        for line in self._clean(text).splitlines() or [""]:
            print(f"        {line}", flush=True)

    def number(self, label: str, value: str) -> None:
        self.numbers.append((label, self._clean(value)))

    @property
    def n_failed(self) -> int:
        return len(self.failed)

    def summary(self) -> None:
        print()
        if self.numbers:
            print("Gate 0 numbers (copy these into docs/DECISIONS.md, section 'Gate 0'):")
            for label, value in self.numbers:
                print(f"  - {label}: {value}")
        if self.todo:
            print("Not decided yet (do these, then copy the numbers):")
            for what in self.todo:
                print(f"  - {what}")
        totals = ", ".join(f"{self.tags[t]} {t}" for t in (PASS, WARN, INFO, FAIL))
        print(f"Lines: {totals}")


# ---------------------------------------------------------------------------
# Network plumbing
# ---------------------------------------------------------------------------


@dataclass
class Outcome:
    ok: bool
    value: Any = None
    error: BaseException | None = None
    ms: int = 0

    @property
    def status(self) -> int | None:
        return error_status(self.error) if self.error is not None else None


def elapsed_ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)


async def attempt(awaitable: Any) -> Outcome:
    """Await one call; never raises (except cancellation). Measures latency in ms."""
    t0 = time.perf_counter()
    try:
        value = await awaitable
    except Exception as exc:  # noqa: BLE001 - reported to the human in plain English
        return Outcome(False, error=exc, ms=elapsed_ms(t0))
    return Outcome(True, value=value, ms=elapsed_ms(t0))


@dataclass
class Ctx:
    client: Any
    bank: str
    base_url: str
    api_key: str
    http_timeout: float
    wait_timeout: float
    sim_start: date
    report: Report
    #: check 5: True = consolidation finished, False = still busy, None = could not watch it, or an
    #: Unfinished reason (it never ran / it ended 'failed' or 'cancelled')
    consolidation_finished: bool | None | Unfinished = None
    #: check 2: "accepted" | "rejected" | "unknown"
    memory_defense: str = "unknown"
    #: check 6: the main Gate 0 question (clock/Recents observation via the app's recall) was answered
    gate0_answered: bool = False

    def why(self, outcome: Outcome) -> str:
        return describe_error(outcome.error, self.http_timeout, self.api_key) if outcome.error else "unknown error"

    def clip(self, text: Any, limit: int = 200) -> str:
        """Server text for printing: the key is removed FIRST, then it is shortened (never the other way)."""
        return short(redact(text, self.api_key), limit)

    def problem(self, outcome: Outcome, what: str, todo: str, soft_statuses: Iterable[int] = ()) -> None:
        """Report a failed call. A passing problem (no answer, 429, 5xx, or a status in soft_statuses) is a
        WARN plus 'not decided yet' (todo); a refusal that running again will not fix (401, 402, 403,
        other 4xx) is a FAIL."""
        if is_transient(outcome.error) or outcome.status in set(soft_statuses):
            self.report.line(WARN, f"{what} (a passing problem, probably): {self.why(outcome)}")
            self.report.incomplete(todo)
        else:
            self.report.line(FAIL, f"{what}: {self.why(outcome)}")


@dataclass
class IdleResult:
    idle: bool
    seconds: float
    busy: dict[str, int] = field(default_factory=dict)
    pending_consolidation: int = 0
    stats: Any = None
    error: str | None = None
    #: False when the polling was refused in a way running again will not fix (401, 402, 403, other 4xx)
    error_transient: bool = True


async def raw_patch_config(ctx: Ctx, updates: dict[str, Any]) -> tuple[int, str]:
    """The same PATCH .../config the SDK's update_bank_config sends, via httpx, to read the error body."""
    import httpx

    url = f"{ctx.base_url.rstrip('/')}/v1/default/banks/{quote(ctx.bank, safe='')}/config"
    async with httpx.AsyncClient(timeout=ctx.http_timeout) as http:
        resp = await http.patch(url, json={"updates": updates}, headers={"Authorization": f"Bearer {ctx.api_key}"})
    return resp.status_code, resp.text


#: wait_operation() results that are not the operation's own status
POLL_REFUSED = "polling refused"  # a status call was refused (401, 402, 403, other 4xx): running again won't fix it
POLL_FAILED = "polling failed"  # the status calls kept failing (no answer, 429, 5xx) until the time limit


async def wait_operation(ctx: Ctx, op_id: str, limit_s: float, poll_s: float = 2.0) -> tuple[str, float, str | None]:
    """Poll one async operation until completed/failed/cancelled. Returns (status, seconds, error).
    status is completed | failed | cancelled, 'timeout' (it was still running at the last successful
    poll), POLL_REFUSED (a status call was refused; error says why) or POLL_FAILED (the last 3+ status
    calls before the time limit failed with a passing problem, so it is unknown whether it is still running)."""
    start = time.monotonic()
    fails_in_row = 0
    while True:
        o = await attempt(
            ctx.client.operations.get_operation_status(ctx.bank, op_id, _request_timeout=ctx.http_timeout)
        )
        seconds = time.monotonic() - start
        last_error: str | None = None
        fails_in_row = 0 if o.ok else fails_in_row + 1
        if o.ok:
            status = str(get_field(o.value, "status") or "").lower()
            if status in DONE_STATES:
                return status, seconds, get_field(o.value, "error_message")
        elif o.status is not None and not is_transient(o.error):
            return POLL_REFUSED, seconds, ctx.why(o)
        else:
            last_error = ctx.why(o)
        if seconds >= limit_s:
            # one passing failure at the very end after healthy polls = still running (a longer
            # --timeout helps); only repeated failures mean "could not follow it"
            if last_error and fails_in_row >= 3:
                return POLL_FAILED, seconds, last_error
            return "timeout", seconds, None
        await asyncio.sleep(poll_s)


async def busy_operations(ctx: Ctx) -> tuple[list[Any] | None, Outcome | None]:
    """Operations still pending or processing (any type: consolidation, retain, refresh...).
    Returns (operations, None), or (None, the failed call)."""
    found: list[Any] = []
    for status in ("pending", "processing"):
        o = await attempt(
            ctx.client.operations.list_operations(
                ctx.bank, status=status, limit=100, _request_timeout=ctx.http_timeout
            )
        )
        if not o.ok:
            return None, o
        found.extend(get_field(o.value, "operations") or [])
    return found, None


async def wait_until_idle(ctx: Ctx, limit_s: float, poll_s: float = 3.0) -> IdleResult:
    """Poll operations + bank stats until nothing is pending (seen twice in a row) or limit_s passes."""
    start = time.monotonic()
    first_idle: float | None = None
    quiet = 0
    last_note = start
    await asyncio.sleep(2)
    while True:
        ops, ops_failed = await busy_operations(ctx)
        st = await attempt(ctx.client.banks.get_agent_stats(ctx.bank, refresh=True, _request_timeout=ctx.http_timeout))
        stats = st.value if st.ok else None
        now = time.monotonic()
        if ops is None and stats is None:
            failed = [o for o in (ops_failed, st) if o is not None and not o.ok]
            return IdleResult(
                False,
                now - start,
                error=ctx.why(failed[0]),
                error_transient=all(is_transient(o.error) for o in failed),
            )
        busy = count_ops_by_type(ops or [])
        pending = int(get_field(stats, "pending_consolidation") or 0) if stats is not None else 0
        # Only a successful operations listing may count as "quiet": a refused or failing
        # listing would otherwise look exactly like "nothing is running".
        ops_error = ops_failed if ops is None else None
        if ops_error is None and not busy and pending == 0:
            quiet += 1
            first_idle = first_idle or now
            if quiet >= 2:
                return IdleResult(True, first_idle - start, stats=stats)
        else:
            quiet, first_idle = 0, None
        if ops_error is not None and not is_transient(ops_error.error):
            # e.g. 401/402/403: waiting longer will not help
            return IdleResult(False, now - start, error=ctx.why(ops_error), error_transient=False)
        if now - start >= limit_s:
            if ops_error is not None:
                return IdleResult(False, now - start, error=ctx.why(ops_error), error_transient=True)
            return IdleResult(False, now - start, busy, pending, stats)
        if now - last_note >= 15:
            ctx.report.note(f"... still working after {now - start:.0f} s: {describe_busy(busy, pending)}")
            last_note = now
        await asyncio.sleep(poll_s)


# ---------------------------------------------------------------------------
# The checks
# ---------------------------------------------------------------------------


async def check_bank(ctx: Ctx) -> bool:
    r = ctx.report
    r.check(1)
    v = await attempt(ctx.client.aget_version())
    if not v.ok:
        r.line(FAIL, f"Could not reach Hindsight at {ctx.base_url}: {ctx.why(v)}")
        return False
    api_version = get_field(v.value, "api_version") or "?"
    r.line(PASS, f"Hindsight answered: API version {api_version} ({v.ms} ms)")
    r.number("Hindsight Cloud API version", str(api_version))
    features = as_dict(get_field(v.value, "features"))
    if features:
        on = sorted(k for k, val in features.items() if val is True)
        r.note("Server features switched on: " + (", ".join(on) if on else "(none reported)"))

    b = await attempt(
        ctx.client.acreate_bank(
            ctx.bank, reflect_mission=REFLECT_MISSION, retain_mission=RETAIN_MISSION, enable_observations=True
        )
    )
    if not b.ok:
        r.line(FAIL, f"Could not create the bank '{ctx.bank}': {ctx.why(b)}")
        if b.status == 403:
            r.note("A key limited to some banks cannot create new banks: create an organisation-wide key in the console.")
        return False
    r.line(PASS, f"Bank '{ctx.bank}' created or updated with reflect_mission + retain_mission ({b.ms} ms)")

    d = await attempt(
        ctx.client.aupdate_bank_config(
            ctx.bank, disposition_skepticism=3, disposition_literalism=4, disposition_empathy=5
        )
    )
    if d.ok:
        r.line(INFO, f"The config API works with this key: disposition set to 3/4/5 ({d.ms} ms)")
        r.number("Bank config API from an API key", "allowed")
    else:
        r.line(WARN, f"The config API refused the disposition update: {ctx.why(d)}")
        r.note("setup_banks.py will not be able to change bank settings with this key.")
        r.number("Bank config API from an API key", f"refused (HTTP {d.status})")
    return True


async def check_memory_defense(ctx: Ctx) -> None:
    r = ctx.report
    r.check(2)
    o = await attempt(ctx.client.aupdate_bank_config(ctx.bank, memory_defense=MEMORY_DEFENSE_POLICY))
    if o.ok:
        r.line(INFO, f"ACCEPTED: the bank took the Memory Defense policy (redact sensitive_data) ({o.ms} ms)")
        cfg = await attempt(ctx.client.aget_bank_config(ctx.bank))
        if cfg.ok:
            md = (as_dict(cfg.value).get("config") or {}).get("memory_defense")
            r.note(f"Bank config now says memory_defense = {ctx.clip(md, 200)}")
        r.number("Memory Defense", "ACCEPTED")
        ctx.memory_defense = "accepted"
    elif o.status is None:
        r.line(WARN, f"Could not test Memory Defense: {ctx.why(o)}")
        r.number("Memory Defense", "not tested (no answer)")
        r.incomplete("Memory Defense could not be tested (no answer): run again")
    else:
        status, body = o.status, ""
        raw = await attempt(raw_patch_config(ctx, {"memory_defense": MEMORY_DEFENSE_POLICY}))
        if raw.ok:
            status, body = raw.value
        if status < 300:
            r.line(INFO, f"ACCEPTED on a second try (HTTP {status}); the first try said: {ctx.why(o)}")
            r.number("Memory Defense", "ACCEPTED (second try)")
            ctx.memory_defense = "accepted"
        else:
            r.line(WARN, f"REJECTED: HTTP {status}. Server said: {short(redact(body, ctx.api_key), 300) or ctx.why(o)}")
            r.note("Expected on a self-serve Cloud plan (Memory Defense is an Enterprise feature).")
            r.number("Memory Defense", f"REJECTED (HTTP {status})")
            ctx.memory_defense = "rejected"
    r.note("Even when it is on, its detectors do not cover PINs, OTPs, Aadhaar, UPI IDs or Indian account")
    r.note("numbers. privacy.scrub() in our code is the real control either way.")


async def check_directive(ctx: Ctx) -> None:
    r = ctx.report
    r.check(3)
    lst = await attempt(ctx.client.alist_directives(ctx.bank))
    if not lst.ok:
        r.line(WARN, f"Could not list directives: {ctx.why(lst)}")
        r.note("The directive API may not be open to API keys on Cloud.")
        r.number("Directive API from an API key", f"refused (HTTP {lst.status})")
        return
    existing = [d for d in (get_field(lst.value, "items") or []) if get_field(d, "name") == DIRECTIVE_NAME]
    if existing:
        r.line(INFO, f"Already exists from an earlier run (id {get_field(existing[0], 'id')}); not created again ({lst.ms} ms)")
        r.number("Directive API from an API key", "allowed")
    else:
        c = await attempt(ctx.client.acreate_directive(ctx.bank, name=DIRECTIVE_NAME, content=DIRECTIVE_CONTENT))
        if c.ok:
            r.line(INFO, f"Created untagged directive '{DIRECTIVE_NAME}' (id {get_field(c.value, 'id')}) ({c.ms} ms)")
            r.number("Directive API from an API key", "allowed")
        else:
            r.line(WARN, f"The API refused to create the directive: {ctx.why(c)}")
            r.number("Directive API from an API key", f"refused (HTTP {c.status})")
    r.note("Directives only shape reflect answers; they cannot stop anything being stored.")


async def check_retain(ctx: Ctx) -> int:
    r = ctx.report
    r.check(4)
    sessions = build_sessions(ctx.sim_start)
    total_events = sum(len(s["items"]) for s in sessions)
    ok_sessions, times = 0, []
    for s in sessions:
        label = f"Day {s['day']} ({day_label(ctx.sim_start, s['day'])}) session {s['session']}"
        o = await attempt(
            ctx.client.aretain_batch(
                bank_id=ctx.bank, items=s["items"], document_id=s["document_id"], retain_async=False
            )
        )
        if o.ok:
            sent = len(s["items"])
            success = get_field(o.value, "success")
            count = get_field(o.value, "items_count")
            if success is False or count != sent:
                r.line(
                    FAIL,
                    f"{label}: Hindsight answered but did not confirm storing it "
                    f"(success={success}, stored {count} of {sent} event(s)) ({o.ms} ms)",
                )
                continue
            ok_sessions += 1
            times.append(o.ms)
            tokens = get_field(get_field(o.value, "usage"), "total_tokens")
            extra = f", {tokens} tokens" if tokens else ""
            r.line(INFO, f"{label}: {sent} event(s) -> document {s['document_id']} ({o.ms} ms{extra})")
        else:
            r.line(FAIL, f"{label}: retain failed: {ctx.why(o)}")
            if o.status in (401, 402, 403):
                r.note("Stopping here: every other session would get the same answer.")
                break
    if ok_sessions == len(sessions):
        r.line(PASS, f"All {len(sessions)} sessions ({total_events} events) stored. Latency: {latency_summary(times)}")
    elif ok_sessions:
        r.note(f"Only {ok_sessions} of {len(sessions)} sessions were stored.")
    r.number("Retain latency per session (synchronous)", latency_summary(times))
    if times and max(times) > 2000:
        r.note("Slower than the docs' 0.5-2 s. Fine: the app retains once, at the end of a session, never per tap.")
    return ok_sessions


async def check_consolidation(ctx: Ctx) -> None:
    r = ctx.report
    r.check(5, f"{CHECK_TITLES[5]}, up to {ctx.wait_timeout:.0f} s")
    r.note("Polling Hindsight's background operations and bank stats every 3 s ...")
    idle = await wait_until_idle(ctx, ctx.wait_timeout)
    if idle.error:
        if idle.error_transient:
            ctx.consolidation_finished = NOT_WATCHED
            r.line(WARN, f"Could not watch Hindsight's background work: {idle.error}")
        else:
            ctx.consolidation_finished = WATCH_REFUSED
            r.line(FAIL, f"Hindsight refused the calls that watch its background work: {idle.error}")
        r.number("Consolidation time after the last retain", "unknown (could not poll)")
        return
    ctx.consolidation_finished = idle.idle
    if not idle.idle:
        r.line(WARN, f"Still busy after {idle.seconds:.0f} s ({describe_busy(idle.busy, idle.pending_consolidation)}).")
        r.note("Check 6 shows what formed so far. Run again with --timeout 600 to wait longer.")
        r.number("Consolidation time after the last retain", f"more than {idle.seconds:.0f} s (not finished)")
    else:
        r.line(PASS, f"All background work finished {idle.seconds:.0f} s after the last retain")
        r.number("Consolidation time after the last retain", f"{idle.seconds:.0f} s")

    cons = await attempt(
        ctx.client.operations.list_operations(
            ctx.bank, type="consolidation", limit=50, _request_timeout=ctx.http_timeout
        )
    )
    ops = (get_field(cons.value, "operations") or []) if cons.ok else []
    stats = idle.stats
    total_obs = int(get_field(stats, "total_observations") or 0) if stats is not None else 0
    if not cons.ok:
        # Without this list it is unknown whether any consolidation ever ran, so the manual trigger below
        # cannot be chosen. If no observation is known to exist, "no clock observation" decides nothing.
        unknown_runs = idle.idle and total_obs == 0
        if is_transient(cons.error):
            r.line(WARN, f"Could not list the consolidation runs (a passing problem, probably): {ctx.why(cons)}")
            if unknown_runs:
                ctx.consolidation_finished = RUNS_UNKNOWN
        else:
            r.line(FAIL, f"Hindsight refused to list the consolidation runs: {ctx.why(cons)}")
            if unknown_runs:
                ctx.consolidation_finished = RUNS_REFUSED
        if unknown_runs:
            r.note("No observation is known to exist yet, so check 6 cannot call a missing observation a real answer.")
    else:
        statuses = Counter(str(get_field(op, "status")) for op in ops)
        r.note(f"Consolidation runs seen: {fmt_counter(statuses)}")
        for op in [op for op in ops if get_field(op, "status") == "failed"][:3]:
            r.line(WARN, f"A consolidation run failed: {ctx.clip(get_field(op, 'error_message'), 240)}")
        ended_badly = [str(get_field(op, "status")) for op in ops if get_field(op, "status") in ("failed", "cancelled")]
        if idle.idle and ended_badly and not statuses.get("completed"):
            # Every run ended failed/cancelled: nothing was consolidated, so "no observation" decides nothing.
            ctx.consolidation_finished = consolidation_ended_badly(ended_badly[0], manual=False)
            r.line(WARN, "No consolidation run completed (each one failed or was cancelled), so no observations formed.")
    if idle.idle and cons.ok and not ops and total_obs == 0:
        r.line(INFO, "No consolidation ran by itself; asking Hindsight to consolidate now (POST .../consolidate)")
        t = await attempt(ctx.client.banks.trigger_consolidation(ctx.bank, _request_timeout=ctx.http_timeout))
        op_id = get_field(t.value, "operation_id") if t.ok else None
        if not t.ok:
            # Nothing was ever consolidated, so check 6 must not call "no observation" a real answer.
            ctx.consolidation_finished = NEVER_RAN
            if is_transient(t.error):
                r.line(WARN, f"Manual consolidation refused (a passing problem, probably): {ctx.why(t)}")
            else:
                r.line(FAIL, f"Manual consolidation refused: {ctx.why(t)}")
            r.number("Manual consolidation time", "not run (trigger refused)")
        elif op_id:
            status, secs, err = await wait_operation(ctx, op_id, ctx.wait_timeout)
            # completed = finished; failed/cancelled = formed nothing (not decided); timeout = still running;
            # polling refused = FAIL (running again will not fix it); polling failed = could not watch it
            if status == POLL_REFUSED:
                ctx.consolidation_finished = WATCH_REFUSED
                r.line(FAIL, f"Hindsight refused the calls that follow the manual consolidation: {err}")
                r.number("Manual consolidation time", "unknown (polling refused)")
            elif status == POLL_FAILED:
                ctx.consolidation_finished = NOT_WATCHED
                r.line(
                    WARN,
                    f"Could not follow the manual consolidation: the status calls kept failing for {secs:.0f} s "
                    f"(a passing problem, probably; a longer --timeout will not help): {err}",
                )
                r.number("Manual consolidation time", "unknown (could not poll)")
            else:
                tag = INFO if status == "completed" else WARN
                r.line(tag, f"Manual consolidation: {status} after {secs:.0f} s" + (f" ({ctx.clip(err, 200)})" if err else ""))
                r.number("Manual consolidation time", f"{secs:.0f} s ({status})")
                if status == "completed":
                    ctx.consolidation_finished = True
                elif status in DONE_STATES:
                    ctx.consolidation_finished = consolidation_ended_badly(status, manual=True)
                else:
                    ctx.consolidation_finished = False  # timeout: still running at the last answer
            st = await attempt(ctx.client.banks.get_agent_stats(ctx.bank, refresh=True, _request_timeout=ctx.http_timeout))
            stats = st.value if st.ok else stats
        else:
            # Accepted, but without an operation id to follow: wait for the bank to go quiet instead.
            r.note("The manual consolidation gave no operation id; waiting for the bank to go quiet instead ...")
            again = await wait_until_idle(ctx, ctx.wait_timeout)
            if again.error and not again.error_transient:
                ctx.consolidation_finished = WATCH_REFUSED
                r.line(FAIL, f"Hindsight refused the calls that watch the manual consolidation: {again.error}")
                r.number("Manual consolidation time", "unknown (polling refused)")
            elif again.error:
                ctx.consolidation_finished = NOT_WATCHED
                r.line(WARN, f"Could not watch the manual consolidation (a passing problem, probably): {again.error}")
                r.number("Manual consolidation time", "unknown (could not poll)")
            elif not again.idle:
                ctx.consolidation_finished = False
                r.line(
                    WARN,
                    f"Manual consolidation still busy after {again.seconds:.0f} s "
                    f"({describe_busy(again.busy, again.pending_consolidation)}).",
                )
                r.number("Manual consolidation time", f"more than {again.seconds:.0f} s (not finished)")
            else:
                ctx.consolidation_finished = True
                r.line(INFO, f"Manual consolidation: the bank went quiet {again.seconds:.0f} s after the trigger")
                r.number("Manual consolidation time", f"{again.seconds:.0f} s (bank quiet)")
            stats = again.stats if again.stats is not None else stats
    if stats is not None:
        r.note(
            f"Bank stats: observations={get_field(stats, 'total_observations')}, "
            f"failed_consolidation={get_field(stats, 'failed_consolidation')}, "
            f"last_consolidated_at={get_field(stats, 'last_consolidated_at')}"
        )


async def check_observations(ctx: Ctx) -> None:
    r = ctx.report
    r.check(6)
    listed: list[tuple[str | None, int | None]] | None = None
    list_refused = False
    lst = await attempt(ctx.client.alist_memories(ctx.bank, type="observation", limit=100))
    if lst.ok:
        items = sorted(get_field(lst.value, "items") or [], key=lambda m: -(get_field(m, "proof_count") or 0))
        r.line(INFO, f"{len(items)} observation(s) in the bank ({lst.ms} ms). Strongest first:")
        for m in items[:8]:
            r.note(
                f"- proof_count={get_field(m, 'proof_count')}  mentioned_at={get_field(m, 'mentioned_at')}  "
                f"tags={get_field(m, 'tags')}"
            )
            r.note(f"  {ctx.clip(get_field(m, 'text'), 220)}")
        # texts are redacted here, before clock_verdict shortens them for printing
        listed = [(redact(get_field(m, "text"), ctx.api_key), get_field(m, "proof_count")) for m in items]
    elif is_transient(lst.error):
        r.line(WARN, f"Could not list observations (a passing problem, probably): {ctx.why(lst)}")
    else:
        list_refused = True
        r.line(FAIL, f"Hindsight refused to list the observations: {ctx.why(lst)}")

    query_ts = sim_day_start(ctx.sim_start, RECALL_DAY).isoformat()
    rec = await attempt(
        ctx.client.arecall(
            bank_id=ctx.bank,
            query=RECALL_QUERY,
            types=["observation"],
            budget="low",
            tags=[ELDER_TAG],
            tags_match="all_strict",
            query_timestamp=query_ts,
            include_source_facts=True,
        )
    )
    recalled: list[tuple[str | None, int | None]] | None = None
    results: list[Any] = []
    if rec.ok:
        results = get_field(rec.value, "results") or []
        r.line(
            INFO,
            f"Recall '{RECALL_QUERY}' (budget low, strict tag {ELDER_TAG}, 'now' = Day {RECALL_DAY} "
            f"{day_label(ctx.sim_start, RECALL_DAY)}) returned {len(results)} observation(s) in {rec.ms} ms",
        )
        r.number("Recall latency (budget low, with source facts)", f"{rec.ms} ms")
        if rec.ms > 1000:
            r.note("Slower than the docs' 100-600 ms. It runs once at task start, so this is tolerable.")
        for m in results[:8]:
            r.note(
                f"- proof_count={get_field(m, 'proof_count')}  mentioned_at={get_field(m, 'mentioned_at')}  "
                f"tags={get_field(m, 'tags')}"
            )
            r.note(f"  {ctx.clip(get_field(m, 'text'), 220)}")
        recalled = [(redact(get_field(m, "text"), ctx.api_key), get_field(m, "proof_count")) for m in results]
    elif is_transient(rec.error):
        r.line(WARN, f"Recall failed (a passing problem, probably): {ctx.why(rec)}")
    else:
        r.line(FAIL, f"The app's recall call (strict tag {ELDER_TAG}) was refused: {ctx.why(rec)}")
    recall_refused = not rec.ok and not is_transient(rec.error)

    # The app path (strict-tag recall) decides PASS; the unfiltered list only explains a miss.
    v = clock_verdict(
        listed, recalled, ctx.consolidation_finished, list_refused=list_refused, recall_refused=recall_refused
    )
    r.line(v.tag, v.text)
    r.number("Clock/Recents slip observation (list)", v.list_number)
    r.number(f"Clock/Recents slip via app recall (all_strict {ELDER_TAG} tag)", v.recall_number)
    r.number("Gate 0 decision for chips", v.decision)
    ctx.gate0_answered = v.answered
    if v.todo:
        r.incomplete(v.todo)

    if rec.ok and results:
        first = sim_day_start(ctx.sim_start, 1).date()
        last = sim_day_start(ctx.sim_start, SIM_DAYS).date()
        today = date.today()
        obs_kinds = Counter(date_kind(get_field(m, "mentioned_at"), first, last, today) for m in results)
        source = get_field(rec.value, "source_facts") or {}
        source_values = list(source.values()) if isinstance(source, dict) else []
        src_kinds = Counter(date_kind(get_field(f, "mentioned_at"), first, last, today) for f in source_values)
        r.line(
            INFO,
            f"Dates (mentioned_at) on recalled observations: {fmt_counter(obs_kinds)}; "
            f"on their {len(source_values)} source facts: {fmt_counter(src_kinds)}",
        )
        if src_kinds.get("simulated") or obs_kinds.get("simulated"):
            r.note("Simulated dates come back, so chips can say 'last Sunday' from Hindsight's own dates.")
            r.number("Dates on recalled memories", "simulated (backdating works)")
        else:
            r.line(WARN, "No simulated dates came back: chip dates must come from Sahay's own session log.")
            r.number("Dates on recalled memories", "not simulated")


async def check_mental_model(ctx: Ctx) -> None:
    r = ctx.report
    r.check(7)
    g = await attempt(ctx.client.aget_mental_model(ctx.bank, MM_ID, detail="metadata"))
    if g.ok:
        r.line(INFO, f"'{MM_ID}' already exists from an earlier run; not created again")
    elif g.status == 404:
        c = await attempt(
            ctx.client.acreate_mental_model(
                ctx.bank,
                name=MM_NAME,
                source_query=MM_QUERY,
                tags=[ELDER_TAG],
                trigger={"refresh_after_consolidation": True, "tags_match": "any"},
                id=MM_ID,
            )
        )
        if not c.ok:
            r.line(FAIL, f"Could not create the mental model: {ctx.why(c)}")
            return
        op_id = get_field(c.value, "operation_id")
        status, secs, err = ("completed", 0.0, None)
        if op_id:
            status, secs, err = await wait_operation(ctx, op_id, ctx.wait_timeout)
        created = f"Created '{MM_ID}' (tags {ELDER_TAG}, trigger tags_match 'any')"
        if status == "completed":
            r.line(INFO, f"{created}; first build finished after {secs:.0f} s")
        elif status == "timeout":
            r.line(WARN, f"{created}; first build still running after {secs:.0f} s")
        elif status == POLL_FAILED:
            r.line(WARN, f"{created}; could not follow the first build (a passing problem, probably): {err}")
        elif status == POLL_REFUSED:
            r.line(FAIL, f"{created}, but Hindsight refused the calls that follow its first build: {err}")
            return
        else:
            r.line(FAIL, f"{created}, but its first build ended with status '{status}'"
                   + (f": {ctx.clip(err, 200)}" if err else ""))
            return
    else:
        r.line(FAIL, f"Could not read the mental model: {ctx.why(g)}")
        return

    f = await attempt(ctx.client.arefresh_mental_model(ctx.bank, MM_ID))
    if not f.ok:
        r.line(FAIL, f"Refresh was refused: {ctx.why(f)}")
        return
    op_id = get_field(f.value, "operation_id")
    status, secs, err = ("completed", 0.0, None)
    if op_id:
        status, secs, err = await wait_operation(ctx, op_id, ctx.wait_timeout)
    if status == "timeout":
        r.line(WARN, f"Refresh still running after {secs:.0f} s; showing the current content.")
    elif status == POLL_FAILED:
        r.line(WARN, f"Could not follow the refresh (a passing problem, probably): {err}; showing the current content.")
    elif status == POLL_REFUSED:
        r.line(FAIL, f"Hindsight refused the calls that follow the refresh: {err}")
    elif status != "completed":
        r.line(FAIL, f"Refresh ended with status '{status}'" + (f": {ctx.clip(err, 240)}" if err else ""))
    r.number("Mental model refresh time", f"{secs:.0f} s ({status})")

    m = await attempt(ctx.client.aget_mental_model(ctx.bank, MM_ID, detail="full"))
    if not m.ok:
        r.line(FAIL, f"Could not read the refreshed mental model: {ctx.why(m)}")
        return
    content = str(get_field(m.value, "content") or "")
    if content.strip():
        if status == "completed":
            r.line(PASS, f"Refreshed in {secs:.0f} s. Content ({len(content)} characters):")
        for line in content.strip().splitlines()[:25]:
            r.note("| " + ctx.clip(line, 110))
        if not mentions_clock_slip(content):
            r.line(WARN, "The content does not mention the clock/Recents slip.")
    else:
        r.line(WARN, "The refresh finished but the content is empty (the tag filter may be too strict).")
    r.note(
        f"last_refreshed_at={get_field(m.value, 'last_refreshed_at')}  "
        f"last_memory_seen_at={get_field(m.value, 'last_memory_seen_at')}  is_stale={get_field(m.value, 'is_stale')}"
    )
    based_on = as_dict(get_field(m.value, "reflect_response")).get("based_on") or {}
    if not isinstance(based_on, dict):
        based_on = as_dict(based_on)
    memories = based_on.get("memories") or []
    directives = [str(get_field(d, "name")) for d in (based_on.get("directives") or [])]
    r.line(INFO, f"Built from {len(memories)} memories; directives applied in the refresh: {', '.join(directives) or 'none cited'}")

    h = await attempt(ctx.client.aget_mental_model_history(ctx.bank, MM_ID))
    if h.ok:
        entries = history_entries(h.value)
        r.line(INFO, f"History: {len(entries)} entr{'y' if len(entries) == 1 else 'ies'} (newest first)")
        for e in entries[:5]:
            kind = get_field(e, "kind") or "version"
            r.note(f"- changed_at={get_field(e, 'changed_at')}  kind={kind}  previous: {ctx.clip(get_field(e, 'previous_content'), 70)}")
    else:
        r.line(WARN, f"Could not read the history: {ctx.why(h)}")
    r.note("History dates are wall-clock (when a refresh ran), not simulated days. That is why")
    r.note("replay_simulator.py saves its own snapshot per simulated day (data/notebook/<elder>/day_<n>.json).")


async def check_pin(ctx: Ctx) -> None:
    r = ctx.report
    r.check(8)
    try:
        await _pin_probe(ctx)
    finally:
        await _pin_delete(ctx)


async def _pin_probe(ctx: Ctx) -> None:
    r = ctx.report
    ts = (sim_day_start(ctx.sim_start, SIM_DAYS) + timedelta(hours=2)).isoformat()
    o = await attempt(
        ctx.client.aretain(
            ctx.bank, PIN_TEXT, timestamp=ts, context="spike privacy test", document_id=PIN_DOC, tags=["spike:pin"]
        )
    )
    if not o.ok:
        # The Gate 0 questions here (does fact extraction keep the PIN? is the raw text kept?) are only
        # answered by a stored sentence, so a failed retain never counts as answered.
        code = f"HTTP {o.status}" if o.status else "no answer"
        if o.status == 422 and ctx.memory_defense == "accepted":
            # Only a bank that accepted Memory Defense can block a write; elsewhere 422 is a plain refusal.
            r.line(INFO, "Hindsight refused to store it (HTTP 422) while Memory Defense is on: Memory Defense blocked the write.")
            r.note(f"Server answer: {ctx.why(o)}")
            r.number("Fake PIN test", "blocked by Memory Defense (HTTP 422)")
            return
        r.number("Fake PIN test", f"not run ({code})")
        if is_transient(o.error):
            r.line(WARN, f"Could not store the test sentence (a passing problem, probably): {ctx.why(o)}")
            r.incomplete(f"the fake-PIN test could not run ({code}): run again")
        elif o.status == 422 and ctx.memory_defense == "unknown":
            r.line(WARN, f"Hindsight refused to store the test sentence: {ctx.why(o)}")
            r.note("Check 2 got no answer, so it is unknown whether Memory Defense is on for this bank:")
            r.note("this may be a Memory Defense block or an ordinary refusal.")
            r.incomplete(
                "the fake-PIN retain was refused (HTTP 422) and check 2 could not tell whether Memory Defense "
                "is on: run again"
            )
        else:
            r.line(FAIL, f"Hindsight refused to store the test sentence: {ctx.why(o)}")
            if o.status == 422:
                r.note("Check 2 found Memory Defense is off (rejected) for this bank, so this is an ordinary")
                r.note("refusal of the request, not a Memory Defense block.")
            r.note("The fake-PIN questions (fact extraction, raw document text) stay unanswered until this is fixed.")
        return
    r.note(f"Stored the test sentence '{PIN_TEXT}' as document {PIN_DOC} ({o.ms} ms)")

    mems = await attempt(ctx.client.alist_memories(ctx.bank, document_id=PIN_DOC, limit=50))
    texts = [get_field(m, "text") or "" for m in (get_field(mems.value, "items") or [])] if mems.ok else []
    if not mems.ok:
        ctx.problem(
            mems,
            "Could not list the test document's memories",
            "could not read whether the fake PIN was kept in a memory: run again",
        )
    state = pin_status(texts) if mems.ok else "unknown"
    for text in texts[:3]:
        r.note(f"memory: {ctx.clip(text, 160)}")
    if state == "stored":
        r.line(WARN, "Hindsight KEPT '4321' in a memory: Memory Defense did not catch it.")
        r.note("privacy.scrub() must remove PINs before every retain (it is the real control).")
    elif state == "redacted":
        r.line(INFO, "The memory shows [REDACTED...] instead of '4321': Memory Defense caught it.")
    elif state == "dropped":
        r.line(INFO, "No memory contains '4321': fact extraction left it out (probably the retain_mission).")
        r.note("Not a guarantee. privacy.scrub() stays the real control.")
    elif state == "nothing stored":
        r.line(INFO, "No memory was extracted from the test sentence.")

    doc = await attempt(ctx.client.documents.get_document(bank_id=ctx.bank, document_id=PIN_DOC, _request_timeout=ctx.http_timeout))
    raw_text = get_field(doc.value, "original_text") if doc.ok else None
    if not doc.ok:
        raw_state = "unknown"
        # 404 right after a successful store is most likely a delay, so it is treated as "run again"
        ctx.problem(
            doc,
            "Could not read the raw document",
            "could not read whether the raw document text keeps the fake PIN: run again",
            soft_statuses=(404,),
        )
    elif raw_text is None:
        raw_state = "not stored"
        r.line(INFO, "Hindsight did not keep the raw document text.")
    elif FAKE_PIN in str(raw_text):
        raw_state = "stored"
        r.line(WARN, "The raw document text still contains '4321' (Hindsight keeps the original text by default).")
        r.note("setup_banks.py should set store_document_text=false on every bank.")
    else:
        raw_state = "redacted"
        r.line(INFO, f"The raw document text does not contain '4321': {ctx.clip(raw_text, 120)}")
    r.number("Fake PIN test", f"memories: {state}; raw document text: {raw_state}")


async def _pin_delete(ctx: Ctx) -> None:
    """Always runs: the fake PIN must not linger in the bank."""
    r = ctx.report
    d = await attempt(ctx.client.documents.delete_document(bank_id=ctx.bank, document_id=PIN_DOC, _request_timeout=ctx.http_timeout))
    if d.ok:
        r.note(f"Deleted document {PIN_DOC} ({get_field(d.value, 'memory_units_deleted')} memories removed, {d.ms} ms)")
    elif d.status == 404:
        r.note(f"No document {PIN_DOC} to delete.")
        return
    else:
        r.line(FAIL, f"Could not delete the fake-PIN document: {ctx.why(d)}")
        r.note("Delete the whole spike bank with --cleanup.")
        return

    g = await attempt(ctx.client.documents.get_document(bank_id=ctx.bank, document_id=PIN_DOC, _request_timeout=ctx.http_timeout))
    left = await attempt(ctx.client.alist_memories(ctx.bank, document_id=PIN_DOC, limit=10))
    n_left = len(get_field(left.value, "items") or []) if left.ok else None
    if g.ok or (n_left or 0) > 0:
        r.line(FAIL, f"The fake-PIN document is still there ({n_left} memories). Run --cleanup to delete the bank.")
        return
    if g.status == 404 and n_left == 0:
        r.line(PASS, "The fake-PIN document is gone (it now returns 404 and has no memories left)")
    else:
        r.line(WARN, f"Could not confirm the deletion: {ctx.why(g) if not g.ok else 'unexpected answer'}")

    await wait_until_idle(ctx, min(ctx.wait_timeout, 90.0))
    obs = await attempt(ctx.client.alist_memories(ctx.bank, type="observation", search_query=FAKE_PIN, limit=20))
    if obs.ok:
        hits = [m for m in (get_field(obs.value, "items") or []) if FAKE_PIN in (get_field(m, "text") or "")]
        if hits:
            r.line(WARN, f"{len(hits)} observation(s) still mention '4321' after the delete. Run --cleanup to remove the bank.")
        else:
            r.note("No observation mentions '4321'.")


async def check_documents(ctx: Ctx) -> None:
    r = ctx.report
    r.check(9)
    o = await attempt(ctx.client.alist_documents(bank_id=ctx.bank, limit=5))
    if not o.ok:
        r.line(FAIL, f"Could not list documents: {ctx.why(o)}")
        return
    items = get_field(o.value, "items") or []
    for d in items:
        r.note(
            f"- {get_field(d, 'id')}  tags={get_field(d, 'tags')}  metadata={get_field(d, 'document_metadata')}  "
            f"memories={get_field(d, 'memory_unit_count')}  created_at={get_field(d, 'created_at')}"
        )
    total = get_field(o.value, "total")
    if any(str(get_field(d, "id")).startswith("spike-session-") for d in items):
        r.line(PASS, f"Documents can be listed back: {total} in the bank, first {len(items)} shown ({o.ms} ms)")
    elif items:
        r.line(WARN, f"{total} document(s) listed, but none of this run's spike-session documents among the first 5")
    else:
        r.line(FAIL, "No documents came back from the bank")

    m = await attempt(ctx.client.alist_memories(ctx.bank, document_id="spike-session-d1-s1", limit=3))
    first = (get_field(m.value, "items") or [None])[0] if m.ok else None
    if first is not None:
        r.line(
            INFO,
            f"Per-event metadata comes back on memories: metadata={get_field(first, 'metadata')}  "
            f"tags={get_field(first, 'tags')}  mentioned_at={get_field(first, 'mentioned_at')}",
        )
    elif not m.ok:
        r.line(WARN, f"Could not list the memories of spike-session-d1-s1: {ctx.why(m)}")


async def run_cleanup(ctx: Ctx) -> bool:
    """Delete the spike bank. Returns True when a bank was deleted."""
    r = ctx.report
    r.check(1, f"Delete the spike bank '{ctx.bank}' and everything in it", total=1)
    o = await attempt(ctx.client.adelete_bank(ctx.bank))
    if o.ok:
        r.line(PASS, f"Deleted bank '{ctx.bank}' ({o.ms} ms)")
        return True
    if o.status == 404:
        r.line(INFO, f"Nothing to delete: bank '{ctx.bank}' does not exist")
    else:
        r.line(FAIL, f"Could not delete bank '{ctx.bank}': {ctx.why(o)}")
    return False


async def guarded(ctx: Ctx, n: int, fn: Any) -> Any:
    """Run one check; an unexpected crash becomes a FAIL line and the next check still runs."""
    try:
        return await fn(ctx)
    except Exception as exc:  # noqa: BLE001 - reported to the human in plain English
        ctx.report.current = n
        ctx.report.line(FAIL, f"Unexpected error in check {n}: {describe_error(exc, ctx.http_timeout, ctx.api_key)}")
        return None


def not_run(report: Report, n: int, reason: str) -> None:
    report.check(n)
    report.line(INFO, f"Not run: {reason}")


async def run_checks(ctx: Ctx) -> None:
    if not await guarded(ctx, 1, check_bank):
        for n in range(2, TOTAL_CHECKS + 1):
            not_run(ctx.report, n, "needs check 1 (the bank)")
        return
    await guarded(ctx, 2, check_memory_defense)
    await guarded(ctx, 3, check_directive)
    if await guarded(ctx, 4, check_retain):
        await guarded(ctx, 5, check_consolidation)
        await guarded(ctx, 6, check_observations)
        await guarded(ctx, 7, check_mental_model)
    else:
        for n in (5, 6, 7):
            not_run(ctx.report, n, "needs check 4 (stored events)")
    await guarded(ctx, 8, check_pin)
    await guarded(ctx, 9, check_documents)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def positive_float(text: str) -> float:
    value = float(text)
    if value <= 0:
        raise argparse.ArgumentTypeError("must be more than 0")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spike_hindsight.py",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Gate 0 reality check for Hindsight Cloud memory (BUILD_GUIDE step 0.7).\n"
            "Creates a throw-away bank, stores 15 backdated 'Amma' phone events over 7 simulated\n"
            "days, times consolidation, checks observations and recall, builds one mental model,\n"
            "tests whether a fake PIN is redacted (then deletes it) and lists documents back.\n"
            "Prints PASS / FAIL / WARN / INFO lines and ends with one of:\n"
            "  RESULT: PASS              every Gate 0 question answered, nothing failed\n"
            "  RESULT: INCOMPLETE (...)  nothing failed, but a question is not decided yet\n"
            "                            (the brackets say what to do, e.g. run again with --timeout 600)\n"
            "  RESULT: FAIL (n failed)   something really failed\n"
            "Uses prepaid Hindsight credits (a few minutes, a handful of calls)."
        ),
        epilog=(
            "run from the repo root:\n"
            "  uv run --project backend python scripts/spike_hindsight.py\n"
            "  uv run --project backend python scripts/spike_hindsight.py --cleanup\n"
            "needs HINDSIGHT_API_KEY in .env (copy .env.example to .env first);\n"
            "optional HINDSIGHT_BASE_URL (default https://api.hindsight.ai), SIM_START_DATE (default 2026-11-25).\n"
            "the default bank is yours alone: 'spike-amma-' + 6 characters made from your computer login,\n"
            "so teammates running the spike at the same time never overwrite or delete each other's run.\n"
            "run --cleanup from the same computer account (or pass the same --bank). An older version of\n"
            f"this script used the shared bank '{OLD_SHARED_BANK}': delete it with --cleanup --bank {OLD_SHARED_BANK}\n"
            "exit code: 0 = no FAIL (PASS, INCOMPLETE, CLEANUP DONE or SKIPPED), 1 = at least one FAIL,\n"
            "2 = bad arguments."
        ),
    )
    parser.add_argument(
        "--bank", default=default_bank(),
        help="throw-away bank id; must start with 'spike-' (default for you: %(default)s)",
    )
    parser.add_argument(
        "--timeout", type=positive_float, default=300.0,
        help="seconds to wait for consolidation and for each mental-model build (default: %(default)s)",
    )
    parser.add_argument(
        "--http-timeout", type=positive_float, default=60.0,
        help="seconds before a single HTTP request gives up (default: %(default)s)",
    )
    parser.add_argument(
        "--cleanup", action="store_true",
        help="delete the whole spike bank and exit (runs no other checks)",
    )
    return parser


def load_env() -> None:
    env_file = REPO_ROOT / ".env"
    if not env_file.exists():
        return
    try:
        from dotenv import load_dotenv
    except ImportError:
        print("WARN: python-dotenv is missing, so .env was not read. Run with: uv run --project backend ...")
        return
    load_dotenv(env_file, override=False)


async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    parser = build_parser()
    args = parser.parse_args()
    if not is_spike_bank(args.bank):
        parser.error(f"--bank must start with 'spike-' (got '{args.bank}'); this script never touches demo banks")

    load_env()
    api_key = (os.environ.get("HINDSIGHT_API_KEY") or "").strip()
    base_url = (os.environ.get("HINDSIGHT_BASE_URL") or "").strip() or DEFAULT_BASE_URL
    report = Report(secret=api_key)
    global ACTIVE_REPORT
    ACTIVE_REPORT = report
    for line in header_lines(base_url, args.bank, api_key, cleanup=args.cleanup):
        report.say(line)
    if not api_key:
        print("SKIPPED: set HINDSIGHT_API_KEY in .env (copy .env.example to .env first)")
        return 0

    # Checked before any request: a key with a hidden character, or a short placeholder, fails in
    # confusing ways later (and a too-short key could not be hidden reliably in printed text).
    problem = key_problem(api_key)
    if problem:
        report.line(FAIL, f"HINDSIGHT_API_KEY: {problem} Nothing was sent to Hindsight.")
        report.say(result_line(report.n_failed))
        return 1

    try:
        sim_start = parse_sim_start(os.environ.get("SIM_START_DATE"))
    except ValueError:
        report.line(FAIL, "SIM_START_DATE in .env must be a date like 2026-11-25")
        report.say(result_line(report.n_failed))
        return 1
    if not api_key.startswith("hsk_"):
        report.line(WARN, "HINDSIGHT_API_KEY does not start with hsk_ (Hindsight Cloud keys do). Trying anyway.")
    report.say(
        f"Simulated days 1-{SIM_DAYS}: {day_label(sim_start, 1)} to {day_label(sim_start, SIM_DAYS)} "
        f"{sim_start.year}, 18:00 IST. Recall 'now' = Day {RECALL_DAY} ({day_label(sim_start, RECALL_DAY)})."
    )

    try:
        from hindsight_client import Hindsight
    except ImportError:
        report.line(FAIL, "The hindsight-client package is missing. Run: uv sync --project backend")
        report.say(result_line(report.n_failed))
        return 1

    try:
        client = Hindsight(base_url=base_url, api_key=api_key, timeout=float(args.http_timeout))
    except Exception as exc:  # noqa: BLE001 - reported in plain English, key removed
        report.line(FAIL, f"Could not start the Hindsight client: {describe_error(exc, float(args.http_timeout), api_key)}")
        report.say(result_line(report.n_failed))
        return 1
    ctx = Ctx(client, args.bank, base_url, api_key, float(args.http_timeout), float(args.timeout), sim_start, report)
    deleted = False
    try:
        if args.cleanup:
            deleted = bool(await guarded(ctx, 1, run_cleanup))
        else:
            await run_checks(ctx)
    finally:
        await attempt(client.aclose())
        await asyncio.sleep(0.25)  # let aiohttp close its SSL connections cleanly (Windows)

    if args.cleanup:
        report.summary()
        report.say(cleanup_result_line(report.n_failed, deleted))
        return 1 if report.n_failed else 0

    if not ctx.gate0_answered and not report.n_failed and not report.todo:
        # Safety net: PASS needs check 6 to have really answered the main question (check 6 already
        # records what to do next whenever it could not decide, so this only fires on an unexpected gap).
        report.incomplete("the main question (did Hindsight learn the clock/Recents slip?) was not answered: run again")
    report.summary()
    if 1 not in report.failed:
        bank_arg = "" if args.bank == default_bank() else f" --bank {args.bank}"
        report.say("The spike bank is kept so you can look at it in the Hindsight console. Delete it with:")
        report.say(f"  uv run --project backend python scripts/spike_hindsight.py --cleanup{bank_arg}")
    report.say(result_line(report.n_failed, report.todo))
    return 1 if report.n_failed else 0


def cli() -> int:
    """Run main(); Ctrl+C still ends with a RESULT line that keeps any FAIL already printed."""
    try:
        return asyncio.run(main())
    except KeyboardInterrupt:
        report = ACTIVE_REPORT
        n_failed = report.n_failed if report is not None else 0
        print("\nStopped with Ctrl+C. The spike bank may still exist (and, if you stopped during check 8,")
        print("the fake-PIN test document); delete it with --cleanup.")
        if n_failed:
            print(f"Checks that already FAILED before you stopped: {', '.join(str(n) for n in sorted(report.failed))}.")
        print(result_line(n_failed, ["stopped with Ctrl+C before the end: run it again and let it finish"]))
        return 1 if n_failed else 0


if __name__ == "__main__":
    sys.exit(cli())
