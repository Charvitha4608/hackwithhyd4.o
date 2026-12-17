"""Render the Telugu voice pack: APPROVED rows of data/voice_lines.csv -> frontend/public/voice/*.mp3.

Why it is careful:
* Only rows with ``status=APPROVED`` AND a non-empty ``te_text`` are rendered. A native speaker
  sets APPROVED (H4); an unchecked line is never spoken to a grandmother (the app shows the
  subtitle instead), and agents never write Telugu.
* Files that already exist are skipped (``--force`` re-renders), so a re-run after a 402 or a
  network blip only spends credits on what is missing.
* HTTP 402, or error code insufficient_quota_error / seat_budget_exhausted_error on ANY status
  (402 or 429; docs.sarvam.ai/api/errors-troubleshooting, read 17 Dec) = Sarvam credits are empty:
  stop at once with a clear message (exit 3); every further call would fail the same way. Only a
  plain 429 (rate limit) or 5xx is retried.
* The API key is never printed (error texts are scrubbed of it).

Sarvam TTS request (docs.sarvam.ai, checked 17 Dec): ``POST https://api.sarvam.ai/text-to-speech``,
header ``api-subscription-key``, JSON ``{text, language_code: "te-IN", model, speaker,
output_audio_codec: "mp3"[, pace]}`` -> ``{"request_id", "audios": ["<base64>", ...]}``.

Run from the repo root:
    uv run --project backend python scripts/render_voice_pack.py --dry-run
    uv run --project backend python scripts/render_voice_pack.py
    uv run --project backend python scripts/render_voice_pack.py --force --only vc_star_L0
Exit codes: 0 done, 1 some lines failed, 2 setup problem (no key / no CSV), 3 credits empty.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import csv
import os
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CSV = REPO_ROOT / "data" / "voice_lines.csv"
DEFAULT_OUT_DIR = REPO_ROOT / "frontend" / "public" / "voice"
ENV_FILE = REPO_ROOT / ".env"

TTS_URL = "https://api.sarvam.ai/text-to-speech"
AUTH_HEADER = "api-subscription-key"
LANGUAGE_CODE = "te-IN"
CODEC = "mp3"
#: same defaults as backend/app/config.py (not imported: importing it would load .env)
DEFAULT_MODEL = "bulbul:v3"
DEFAULT_SPEAKER = "neha"
TTS_MAX_CHARS = 2500
TIMEOUT_S = 30.0
MAX_RETRIES = 2
MAX_RETRY_WAIT_S = 30.0

EXIT_OK, EXIT_SOME_FAILED, EXIT_SETUP, EXIT_CREDITS = 0, 1, 2, 3


@dataclass(frozen=True)
class Line:
    line_id: str
    te_text: str


@dataclass
class RenderReport:
    rendered: list[str] = field(default_factory=list)
    skipped_existing: list[str] = field(default_factory=list)
    failed: dict[str, str] = field(default_factory=dict)
    planned: list[str] = field(default_factory=list)
    credits_empty: bool = False

    @property
    def exit_code(self) -> int:
        if self.credits_empty:
            return EXIT_CREDITS
        return EXIT_SOME_FAILED if self.failed else EXIT_OK


#: error codes that mean "money, not speed" (same set as backend/app/speech/stt_sarvam.py)
CREDITS_EMPTY_CODES = frozenset({"insufficient_quota_error", "seat_budget_exhausted_error"})


class CreditsEmpty(Exception):
    """Sarvam says the credits (or the seat budget) are empty: stop everything."""

    def __init__(self, status: int = 402, code: str | None = None) -> None:
        self.status = status
        self.code = code
        super().__init__(f"credits empty (HTTP {status}{' ' + code if code else ''})")


def is_credits_empty(status: int, code: str | None) -> bool:
    """HTTP 402, or a credits error code on any status (CONTRACTS 13)."""
    return status == 402 or code in CREDITS_EMPTY_CODES


def redact(text: str, secret: str | None) -> str:
    return text.replace(secret, "***") if secret else text


def load_lines(csv_path: Path) -> list[Line]:
    """Rows that may be rendered: status APPROVED and non-empty te_text, in file order."""
    with csv_path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out: list[Line] = []
    for r in rows:
        status = (r.get("status") or "").strip()
        text = (r.get("te_text") or "").strip()
        line_id = (r.get("line_id") or "").strip()
        if line_id and status == "APPROVED" and text:
            out.append(Line(line_id, text))
    return out


def out_path(out_dir: Path, line_id: str) -> Path:
    return out_dir / f"{line_id}.{CODEC}"


def plan(lines: Sequence[Line], out_dir: Path, *, force: bool) -> tuple[list[Line], list[Line]]:
    """(to_render, already_there)."""
    todo, existing = [], []
    for line in lines:
        (existing if out_path(out_dir, line.line_id).exists() and not force else todo).append(line)
    return todo, existing


def tts_body(text: str, model: str, speaker: str, pace: float | None) -> dict[str, object]:
    body: dict[str, object] = {
        "text": text,
        "language_code": LANGUAGE_CODE,
        "model": model,
        "speaker": speaker,
        "output_audio_codec": CODEC,
    }
    if pace is not None:
        body["pace"] = pace
    return body


def _error_code(resp: httpx.Response) -> str | None:
    try:
        err = resp.json().get("error")
    except (ValueError, AttributeError):
        return None
    code = err.get("code") if isinstance(err, dict) else None
    return code if isinstance(code, str) else None


def synthesise(
    client: httpx.Client,
    key: str,
    text: str,
    *,
    model: str,
    speaker: str,
    pace: float | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> bytes:
    """One line -> mp3 bytes. Retries a rate-limit 429 / 5xx briefly; raises CreditsEmpty on 402 or a
    credits error code (even on a 429), RuntimeError
    with a key-free message otherwise."""
    attempt = 0
    while True:
        try:
            resp = client.post(
                TTS_URL, headers={AUTH_HEADER: key}, json=tts_body(text, model, speaker, pace), timeout=TIMEOUT_S
            )
        except httpx.HTTPError as exc:
            raise RuntimeError(f"network problem ({type(exc).__name__})") from exc
        code = _error_code(resp)
        if is_credits_empty(resp.status_code, code):
            raise CreditsEmpty(resp.status_code, code)  # never retried: waiting will not help
        if resp.status_code in (429, 500, 502, 503) and attempt < MAX_RETRIES:
            attempt += 1
            try:
                wait = float(resp.headers.get("retry-after", "") or 2 * attempt)
            except ValueError:
                wait = 2.0 * attempt
            sleep(min(max(wait, 0.0), MAX_RETRY_WAIT_S))
            continue
        if resp.status_code != 200:
            raise RuntimeError(f"Sarvam answered HTTP {resp.status_code}: {redact(resp.text[:200], key)}")
        try:
            chunks = resp.json()["audios"]
            if not isinstance(chunks, list) or not chunks:
                raise ValueError("no audios")
            return b"".join(base64.b64decode(c, validate=True) for c in chunks)
        except (ValueError, KeyError, TypeError, binascii.Error) as exc:
            raise RuntimeError("Sarvam answered, but without decodable 'audios'") from exc


def render_pack(
    lines: Sequence[Line],
    out_dir: Path,
    *,
    client: httpx.Client | None,
    key: str | None,
    model: str,
    speaker: str,
    pace: float | None = None,
    force: bool = False,
    dry_run: bool = False,
    say: Callable[[str], None] = print,
    sleep: Callable[[float], None] = time.sleep,
) -> RenderReport:
    report = RenderReport()
    todo, existing = plan(lines, out_dir, force=force)
    report.skipped_existing = [ln.line_id for ln in existing]
    report.planned = [ln.line_id for ln in todo]
    for ln in existing:
        say(f"  skip   {ln.line_id} (already rendered; --force to redo)")
    if dry_run:
        for ln in todo:
            say(f"  would render {ln.line_id} ({len(ln.te_text)} chars) -> {out_path(out_dir, ln.line_id).name}")
        return report
    if todo and (client is None or not key):
        raise ValueError("a Sarvam client and key are needed to render")
    out_dir.mkdir(parents=True, exist_ok=True)
    for ln in todo:
        if len(ln.te_text) > TTS_MAX_CHARS:
            report.failed[ln.line_id] = f"text longer than {TTS_MAX_CHARS} characters"
            say(f"  FAIL   {ln.line_id}: {report.failed[ln.line_id]}")
            continue
        try:
            audio = synthesise(client, key, ln.te_text, model=model, speaker=speaker, pace=pace, sleep=sleep)  # type: ignore[arg-type]
        except CreditsEmpty as exc:
            report.credits_empty = True
            say(f"  STOP   Sarvam says the {exc}. Nothing more was sent.")
            say("         Top up the Sarvam account, then re-run: finished files are kept and skipped.")
            break
        except RuntimeError as exc:
            report.failed[ln.line_id] = str(exc)
            say(f"  FAIL   {ln.line_id}: {exc}")
            continue
        target = out_path(out_dir, ln.line_id)
        tmp = target.with_suffix(".mp3.part")
        tmp.write_bytes(audio)
        os.replace(tmp, target)  # atomic: a crash never leaves a half file that would be "skipped"
        report.rendered.append(ln.line_id)
        say(f"  ok     {ln.line_id} ({len(audio) / 1024:.0f} KB)")
    return report


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Render APPROVED Telugu voice lines to mp3 with Sarvam Bulbul.")
    p.add_argument("--csv", type=Path, default=DEFAULT_CSV, help="voice lines CSV (default data/voice_lines.csv)")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR, help="output folder (default frontend/public/voice)")
    p.add_argument("--model", default=None, help="Bulbul model (default SARVAM_TTS_MODEL or bulbul:v3)")
    p.add_argument("--speaker", default=None, help="speaker (default SARVAM_TTS_SPEAKER or neha)")
    p.add_argument("--pace", type=float, default=None, help="0.5-2.0 (default: Sarvam's 1.0)")
    p.add_argument("--only", action="append", default=[], metavar="LINE_ID", help="render only these line ids")
    p.add_argument("--force", action="store_true", help="re-render files that already exist")
    p.add_argument("--dry-run", action="store_true", help="list what would be rendered; send nothing")
    args = p.parse_args(argv)
    if args.pace is not None and not 0.5 <= args.pace <= 2.0:
        p.error("--pace must be between 0.5 and 2.0")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    from dotenv import load_dotenv

    if ENV_FILE.is_file():
        load_dotenv(ENV_FILE, override=False)
    args = parse_args(argv)
    if not args.csv.is_file():
        print(f"No voice lines file at {args.csv}.")
        return EXIT_SETUP
    model = args.model or os.environ.get("SARVAM_TTS_MODEL", "").strip() or DEFAULT_MODEL
    speaker = args.speaker or os.environ.get("SARVAM_TTS_SPEAKER", "").strip() or DEFAULT_SPEAKER
    lines = load_lines(args.csv)
    if args.only:
        wanted = set(args.only)
        lines = [ln for ln in lines if ln.line_id in wanted]
    print(f"Voice pack: {len(lines)} APPROVED line(s) with Telugu text | model {model} | speaker {speaker}")
    if not lines:
        print("Nothing to render: a native speaker must fill te_text and set status=APPROVED first.")
        return EXIT_OK
    key = (os.environ.get("SARVAM_API_KEY") or "").strip() or None
    if not key and not args.dry_run:
        print("SARVAM_API_KEY is not set (put it in .env). Use --dry-run to see the plan without a key.")
        return EXIT_SETUP
    with httpx.Client() as client:
        report = render_pack(
            lines, args.out, client=client, key=key, model=model, speaker=speaker,
            pace=args.pace, force=args.force, dry_run=args.dry_run,
        )
    verb = "would render" if args.dry_run else "rendered"
    count = len(report.planned) if args.dry_run else len(report.rendered)
    print(f"Done: {verb} {count}, skipped {len(report.skipped_existing)} existing, failed {len(report.failed)}.")
    if not args.dry_run and report.rendered:
        print("Next (human): listen to every new mp3 and re-word or re-record any that sound wrong.")
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
