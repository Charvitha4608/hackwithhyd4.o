"""Warm up the backend before a demo and check the quotas that can bite on stage.

What it does
  1. GET <url>/api/health (a long timeout: Render's free tier sleeps and takes ~1 min to wake)
     and prints every service's state + rung and the feature flags.
  2. With GROQ_API_KEY set (and no --no-groq): ONE tiny intent call ("video call chinna") to the
     first model in GROQ_MODELS, using the app's own request builder, and prints Groq's
     x-ratelimit-* headers. Groq documents x-ratelimit-*-requests as per DAY and
     x-ratelimit-*-tokens as per MINUTE; a per-minute request limit only shows up as a 429.
     This call spends one of the day's requests.
  3. Sarvam: there is no documented balance endpoint, so nothing is sent; an empty wallet (HTTP 402,
     or error code insufficient_quota_error / seat_budget_exhausted_error, which can come with a
     429) shows up in /api/health as sarvam: down, rung credits_empty, "credits empty (HTTP ...)".
     warmup reports it as its own failed check "sarvam-credits", not as a rate limit.
  4. A PASS / WARN summary (exit 0 / 1). Keys are never printed.

Run from the repo root:
    uv run --project backend python scripts/warmup.py
    uv run --project backend python scripts/warmup.py --url https://<your-backend>.onrender.com
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
ENV_FILE = REPO_ROOT / ".env"
DEFAULT_URL = "http://localhost:8000"
#: Render free tier cold start is ~1 min
HEALTH_TIMEOUT_S = 90.0
GROQ_TIMEOUT_S = 15.0
PROBE_TRANSCRIPT = "video call chinna"
DEFAULT_FIRST_MODEL = "openai/gpt-oss-120b"
#: below this many requests left today, warn (free tier is ~100 per model per day)
LOW_DAILY_REQUESTS = 20


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


@dataclass
class WarmupReport:
    checks: list[Check] = field(default_factory=list)

    def add(self, name: str, ok: bool, detail: str) -> None:
        self.checks.append(Check(name, ok, detail))

    @property
    def passed(self) -> bool:
        return all(c.ok for c in self.checks)


def redact(text: str, secrets: Sequence[str | None]) -> str:
    for s in secrets:
        if s:
            text = text.replace(s, "***")
    return text


def check_health(client: httpx.Client, url: str, report: WarmupReport, say: Callable[[str], None]) -> dict[str, Any] | None:
    target = url.rstrip("/") + "/api/health"
    say(f"Health: GET {target} (waits up to {HEALTH_TIMEOUT_S:g} s for a sleeping server)")
    started = time.perf_counter()
    try:
        resp = client.get(target, timeout=HEALTH_TIMEOUT_S)
    except httpx.HTTPError as exc:
        report.add("health", False, f"backend not reachable ({type(exc).__name__})")
        say(f"  WARN backend not reachable ({type(exc).__name__}). Is it running on {url}?")
        return None
    ms = (time.perf_counter() - started) * 1000
    if resp.status_code != 200:
        report.add("health", False, f"HTTP {resp.status_code}")
        say(f"  WARN /api/health answered HTTP {resp.status_code}")
        return None
    try:
        data = resp.json()
    except ValueError:
        report.add("health", False, "not JSON")
        say("  WARN /api/health did not answer JSON")
        return None
    status = data.get("status", "?")
    say(f"  status {status} | version {data.get('version', '?')} | fake_all {data.get('fake_all')} | "
        f"sim_now {data.get('sim_now', '?')} | {ms:.0f} ms")
    services = data.get("services") or {}
    down: list[str] = []
    for name, svc in services.items():
        svc = svc or {}
        state = svc.get("state", "?")
        rung = svc.get("rung") or "-"
        detail = svc.get("detail") or ""
        say(f"  {name:<10} {state:<9} rung {rung:<22} {detail}")
        if state == "down":
            down.append(name)
        if name == "sarvam" and (svc.get("rung") == "credits_empty" or detail.startswith("credits empty")):
            report.add("sarvam-credits", False, f"Sarvam {detail or 'credits empty'}: top up (not a rate limit)")
            say("  WARN Sarvam credits are empty: top up the wallet; speech falls back to Whisper meanwhile")
    flags = data.get("flags") or {}
    if flags:
        on = [k for k, v in flags.items() if v]
        say(f"  flags on: {', '.join(on) or 'none'}")
    report.add("health", status == "ok" and not down,
               f"status {status}" + (f", down: {', '.join(down)}" if down else ""))
    return data


def groq_probe(client: httpx.Client, key: str, model: str, report: WarmupReport,
               say: Callable[[str], None]) -> dict[str, str]:
    """One intent call with the app's own body builder. Returns the rate headers."""
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    from app.data import load_family
    from app.llm.intent import GROQ_CHAT_URL, build_request_body, parse_intent, pick_rate_headers

    contacts = load_family().contacts
    body = build_request_body(model, PROBE_TRANSCRIPT, contacts)
    say(f"Groq: one intent call to {model} (spends 1 request of today's quota)")
    started = time.perf_counter()
    try:
        resp = client.post(GROQ_CHAT_URL, json=body, headers={"Authorization": f"Bearer {key}"},
                           timeout=GROQ_TIMEOUT_S)
    except httpx.HTTPError as exc:
        report.add("groq", False, f"not reachable ({type(exc).__name__})")
        say(f"  WARN Groq not reachable ({type(exc).__name__})")
        return {}
    ms = (time.perf_counter() - started) * 1000
    rate = pick_rate_headers(resp.headers)
    if resp.status_code != 200:
        extra = f", retry-after {rate['retry-after']} s" if "retry-after" in rate else ""
        report.add("groq", False, f"HTTP {resp.status_code}{extra}")
        say(f"  WARN Groq answered HTTP {resp.status_code}{extra}")
    else:
        try:
            content = resp.json()["choices"][0]["message"]["content"]
            answer = parse_intent(content, [c.contact_id for c in contacts])
            ok = answer.intent == "video_call" and answer.contact_id == "chinna"
            report.add("groq", ok, f"{answer.intent}/{answer.contact_id} in {ms:.0f} ms")
            say(f"  {'ok' if ok else 'WARN'}  understood {answer.intent} / {answer.contact_id} in {ms:.0f} ms")
        except Exception as exc:  # noqa: BLE001 - any shape problem is a WARN, never a crash
            report.add("groq", False, f"answer not usable ({type(exc).__name__})")
            say(f"  WARN answer not usable ({type(exc).__name__})")
    describe_rate(rate, report, say)
    return rate


def describe_rate(rate: dict[str, str], report: WarmupReport, say: Callable[[str], None]) -> None:
    def val(name: str) -> str:
        return rate.get(name, "not sent")

    say(f"  requests per DAY:    limit {val('x-ratelimit-limit-requests')}, "
        f"remaining {val('x-ratelimit-remaining-requests')}, resets in {val('x-ratelimit-reset-requests')}")
    say(f"  tokens per MINUTE:   limit {val('x-ratelimit-limit-tokens')}, "
        f"remaining {val('x-ratelimit-remaining-tokens')}, resets in {val('x-ratelimit-reset-tokens')}")
    remaining = rate.get("x-ratelimit-remaining-requests")
    if remaining is not None:
        try:
            left = int(float(remaining))
        except ValueError:
            return
        if left < LOW_DAILY_REQUESTS:
            report.add("groq-quota", False, f"only {left} requests left today on this model")
            say(f"  WARN only {left} requests left today: the ladder will fall back to other models / keywords")


def summarise(report: WarmupReport, say: Callable[[str], None]) -> int:
    say("")
    for c in report.checks:
        say(f"  {'PASS' if c.ok else 'WARN'}  {c.name}: {c.detail}")
    verdict = "PASS" if report.passed else "WARN"
    say(f"RESULT: {verdict}")
    return 0 if report.passed else 1


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Ping the Sahay backend and check Groq quotas before a demo.")
    p.add_argument("--url", default=DEFAULT_URL, help=f"backend base URL (default {DEFAULT_URL})")
    p.add_argument("--no-groq", action="store_true", help="skip the Groq call (saves one request)")
    p.add_argument("--model", default=None, help="model for the Groq call (default: first of GROQ_MODELS)")
    return p.parse_args(argv)


def main(argv: Sequence[str] | None = None, *, transport: httpx.BaseTransport | None = None) -> int:
    from dotenv import load_dotenv

    if ENV_FILE.is_file():
        load_dotenv(ENV_FILE, override=False)
    args = parse_args(argv)
    key = (os.environ.get("GROQ_API_KEY") or "").strip() or None
    sarvam_key = (os.environ.get("SARVAM_API_KEY") or "").strip() or None

    def say(line: str) -> None:
        print(redact(line, [key, sarvam_key]))

    report = WarmupReport()
    with httpx.Client(transport=transport) as client:
        check_health(client, args.url, report, say)
        if args.no_groq:
            say("Groq: skipped (--no-groq)")
        elif not key:
            say("Groq: GROQ_API_KEY not set here, so no quota check (the backend may still have its own key)")
        else:
            models = [m.strip() for m in (os.environ.get("GROQ_MODELS") or "").split(",") if m.strip()]
            groq_probe(client, key, args.model or (models[0] if models else DEFAULT_FIRST_MODEL), report, say)
    say("Sarvam: no balance endpoint; an empty wallet shows as 'credits empty (HTTP 402 or 429 ...)' in the health list above")
    return summarise(report, say)


if __name__ == "__main__":
    sys.exit(main())
