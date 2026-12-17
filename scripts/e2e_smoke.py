"""End-to-end smoke test against a REAL running backend (uvicorn), driven over HTTP like the browser.

What it does:
  1. Starts its own uvicorn (cwd backend/, SAHAY_FAKE_ALL=1, every service key blanked) on a free
     port (default 8765), and waits for GET /api/health.
  2. Plays the demo beats of docs/DEMO_SCRIPT.md over HTTP. Every tap and screen event carries a
     readScreen()-shaped snapshot built by app.sim.phone.PhoneSim (the Python mirror of the phone).
  3. Prints one PASS/FAIL line per beat, checks that data/state, data/notebook and data/metrics are
     byte-identical afterwards (invariant 7), and exits 1 on any failure.
  4. ALWAYS stops the uvicorn it started (try/finally), and only that one.

It never needs real keys and never calls Groq, Sarvam, Telegram or Hindsight (fakes only).

Run from the repo root (Windows PowerShell or any shell):
    uv run --project backend python scripts/e2e_smoke.py
    uv run --project backend python scripts/e2e_smoke.py --port 8770 --verbose
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import traceback
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

DEFAULT_PORT = 8765
HOST = "127.0.0.1"
STARTUP_TIMEOUT_S = 60.0
REQUEST_TIMEOUT_S = 15.0

#: blanked in the child env: an empty variable wins over REPO_ROOT/.env (load_dotenv override=False)
SECRET_ENV_VARS = (
    "GROQ_API_KEY",
    "SARVAM_API_KEY",
    "HINDSIGHT_API_KEY",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_FAMILY_CHAT_ID",
)
#: the committed generated data the runtime must never change (invariant 7)
COMMITTED_DATA_DIRS = ("data/state", "data/notebook", "data/metrics")

# What the script promises (docs/DEMO_SCRIPT.md); kept in step with backend/tests/test_golden_demo.py
DAY1_NOW = "2026-11-25T18:00:00+05:30"
DAY12_NOW = "2026-12-06T18:00:00+05:30"
VIDEO_STEPS = ["open_phone", "find_star", "tap_contact", "tap_video"]
BEAT3_PLAN = {"open_phone": 3, "find_star": 2, "tap_contact": 3, "tap_video": 2}
CBI_PAYEE = "xxxxxx7741"
NEW_PAYEE = "xxxxxx3210"
SECOND_POLICE = "Second fake-police message this month"
CLOCK_SLIP = "tapped the clock icon (Recents) next to the star at step find_star"
Item = tuple[str, "str | None", "str | None"]
DAY1_TAPS: list[tuple[str, str, list[tuple[str, str | None, str | None]]]] = [
    ("home.app.phone", "phone.keypad",
     [("praise", "vc_open_phone_praise", None), ("point", "vc_star_L0", "phone.tab.favourites")]),
    ("phone.tab.recents", "phone.recents",
     [("rescue", "rescue_calm", None), ("point", "vc_fix_clock", "phone.tab.favourites")]),
    ("phone.tab.favourites", "phone.favourites",
     [("praise", "vc_star_praise", None), ("point", "vc_contact_L0__chinna", "phone.fav.chinna")]),
    ("phone.fav.chinna", "phone.contact",
     [("praise", "vc_contact_praise__chinna", None), ("point", "vc_video_L0", "phone.contact.btn.video")]),
    ("phone.contact.btn.video", "call.video.ringing",
     [("praise", "vc_video_praise", None), ("celebrate", "celebrate_with_help", None)]),
]


# ---------------------------------------------------------------------------
# Pure helpers (tested by backend/tests/test_e2e_smoke_helpers.py)
# ---------------------------------------------------------------------------


class SmokeFailure(AssertionError):
    """A beat did not behave as docs/DEMO_SCRIPT.md promises."""


def check(cond: Any, message: str) -> None:
    if not cond:
        raise SmokeFailure(message)


def port_is_free(port: int, host: str = HOST) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
        except OSError:
            return False
    return True


def pick_port(preferred: int = DEFAULT_PORT, host: str = HOST) -> int:
    """The preferred port if nothing listens there, else any free port the OS hands out."""
    if preferred and port_is_free(preferred, host):
        return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return int(s.getsockname()[1])


def server_env(base: Mapping[str, str]) -> dict[str, str]:
    """The child's environment: fakes everywhere, no secrets, demo banks read-only."""
    env = {k: v for k, v in base.items() if not k.startswith("FEATURE_")}
    for name in SECRET_ENV_VARS:
        env[name] = ""
    env["SAHAY_FAKE_ALL"] = "1"
    env["ALLOW_DEMO_BANK_WRITES"] = "0"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    return env


def uvicorn_command(port: int, python: str = sys.executable, host: str = HOST) -> list[str]:
    return [python, "-m", "uvicorn", "app.main:app", "--host", host, "--port", str(port), "--log-level", "warning"]


def summ(items: list[dict[str, Any]]) -> list[tuple[str, str | None, str | None]]:
    """(action, line_id, target) of each guidance item: the DEMO_SCRIPT notation."""
    return [(g["action"], g.get("line_id"), g.get("target_element_id")) for g in items]


def fingerprint(root: Path, dirs: tuple[str, ...] = COMMITTED_DATA_DIRS) -> dict[str, str]:
    out: dict[str, str] = {}
    for d in dirs:
        base = root / d
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if p.is_file():
                out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def changed_files(before: Mapping[str, str], after: Mapping[str, str]) -> list[str]:
    return sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))


def trigrams(text: str) -> set[tuple[str, ...]]:
    import re

    words = re.findall(r"\w+", text.lower())
    return {tuple(words[i:i + 3]) for i in range(len(words) - 2)}


# ---------------------------------------------------------------------------
# The uvicorn child process
# ---------------------------------------------------------------------------


@dataclass
class Server:
    port: int
    proc: subprocess.Popen[bytes] | None = None
    log_path: Path | None = None
    _log_file: Any = None

    @property
    def base_url(self) -> str:
        return f"http://{HOST}:{self.port}"

    def start(self) -> None:
        fd, name = tempfile.mkstemp(prefix="sahay-e2e-uvicorn-", suffix=".log")
        os.close(fd)
        self.log_path = Path(name)
        self._log_file = open(self.log_path, "wb")  # noqa: SIM115 (closed in stop())
        flags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
        self.proc = subprocess.Popen(
            uvicorn_command(self.port),
            cwd=str(BACKEND_DIR),
            env=server_env(os.environ),
            stdout=self._log_file,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            creationflags=flags,
        )

    def wait_ready(self, timeout_s: float = STARTUP_TIMEOUT_S) -> dict[str, Any]:
        deadline = time.monotonic() + timeout_s
        last: str = ""
        while time.monotonic() < deadline:
            if self.proc is not None and self.proc.poll() is not None:
                raise SmokeFailure(f"uvicorn exited early with code {self.proc.returncode}\n{self.log_tail()}")
            try:
                r = httpx.get(f"{self.base_url}/api/health", timeout=2.0)
                if r.status_code == 200:
                    return r.json()
                last = f"HTTP {r.status_code}"
            except httpx.HTTPError as exc:
                last = type(exc).__name__
            time.sleep(0.3)
        raise SmokeFailure(f"/api/health not ready after {timeout_s:.0f} s ({last})\n{self.log_tail()}")

    def log_tail(self, lines: int = 40) -> str:
        if self._log_file is not None:
            self._log_file.flush()
        if not self.log_path or not self.log_path.exists():
            return ""
        text = self.log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(text[-lines:])

    def stop(self) -> None:
        """Stop OUR uvicorn only (by its own process handle), then remove its log."""
        proc = self.proc
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=10)
        if self._log_file is not None:
            self._log_file.close()
            self._log_file = None


# ---------------------------------------------------------------------------
# HTTP driver (what the browser's session controller sends)
# ---------------------------------------------------------------------------


@dataclass
class Driver:
    http: httpx.Client
    session_id: str | None = None
    t_ms: int = 0
    phone: Any = None
    calls: list[str] = field(default_factory=list)

    def _do(self, method: str, path: str, body: Any, status: int) -> Any:
        from app import contracts as c

        self.calls.append(f"{method} {path}")
        r = self.http.request(method, f"/api{path}", json=body) if body is not None else \
            self.http.request(method, f"/api{path}")
        check(r.status_code == status, f"{method} {path} -> HTTP {r.status_code} (wanted {status}): {r.text[:400]}")
        data = r.json()
        model = RESPONSE_MODELS.get(path.split("?")[0]) or _prefix_model(path)
        if model and status == 200:
            getattr(c, model).model_validate(data)  # the wire contract (docs/CONTRACTS.md)
        return data

    def get(self, path: str, *, status: int = 200) -> Any:
        return self._do("GET", path, None, status)

    def post(self, path: str, body: Any = None, *, status: int = 200) -> Any:
        return self._do("POST", path, body if body is not None else {}, status)

    # -- phone + session --------------------------------------------------------------------
    def new_phone(self, **kw: Any) -> Any:
        from app.sim.phone import PhoneSim

        self.phone = PhoneSim(**kw)
        return self.phone

    def start(self, task_id: str = "video_call", *, elder_id: str = "amma", contact_id: str | None = "chinna",
              day: int = 1, memory: str = "on", **extra: Any) -> dict[str, Any]:
        data = self.post("/session/start", {"elder_id": elder_id, "task_id": task_id, "contact_id": contact_id,
                                            "day": day, "memory": memory, **extra})
        self.session_id = data["session_id"]
        self.t_ms = 0
        return data

    def _event(self, **kw: Any) -> dict[str, Any]:
        self.t_ms += 2000
        return self.post("/session/event", {"session_id": self.session_id, "t_ms": self.t_ms, **kw})

    def touch(self, element_id: str, *, hint_shown: bool | None = True) -> dict[str, Any]:
        """She taps an element; the tap event carries the screen shown AFTER the tap."""
        after = self.phone.tap(element_id)
        return self._event(type="tap", element_id=element_id, screen=after.model_dump(mode="json"),
                           hint_shown=hint_shown)

    def tap_snapshot(self, element_id: str, after: Any) -> dict[str, Any]:
        return self._event(type="tap", element_id=element_id, screen=after.model_dump(mode="json"), hint_shown=True)

    def end(self, outcome: str = "completed") -> dict[str, Any]:
        return self.post("/session/end", {"session_id": self.session_id, "outcome": outcome})

    def director(self, **state: Any) -> dict[str, Any]:
        return self.post("/demo/state", state)


RESPONSE_MODELS: dict[str, str] = {
    "/health": "HealthResponse",
    "/demo/state": "DemoState",
    "/demo/reset": "DemoResetResponse",
    "/demo/scam_sms": "ScamSmsResponse",
    "/session/start": "SessionStartResponse",
    "/session/event": "GuidanceResponse",
    "/session/end": "SessionEndResponse",
    "/voice/intent_text": "VoiceIntentResponse",
    "/safety/check": "SafetyCheckResponse",
    "/approval/request": "ApprovalStatus",
    "/metrics/chart": "ChartResponse",
}


def _prefix_model(path: str) -> str | None:
    if path.startswith("/approval/"):
        return "ApprovalStatus"
    if path.startswith("/dashboard/"):
        return "DashboardResponse"
    if path.startswith("/notebook/"):
        return "NotebookResponse"
    if path.startswith("/memory/") and path.endswith("/summary"):
        return "MemorySummaryResponse"
    return None


# ---------------------------------------------------------------------------
# The beats
# ---------------------------------------------------------------------------


def beat1_reset(d: Driver) -> str:
    res = d.post("/demo/reset")
    check(res["reset"] is True, f"reset={res['reset']}")
    st = d.get("/demo/state")
    check((st["elder_id"], st["day"], st["memory"]) == ("amma", 1, "on"),
          f"demo state after reset: {st['elder_id']}/{st['day']}/{st['memory']}")
    health = d.get("/health")
    check(health["fake_all"] is True, "server is not in fake mode (SAHAY_FAKE_ALL)")
    check(health["status"] == "ok", f"health status {health['status']}")
    return f"reset cleared {len(res['cleared'])} stores"


def beat2_day1(d: Driver) -> str:
    d.director(elder_id="amma", day=1, memory="on")
    voice = d.post("/voice/intent_text", {"elder_id": "amma", "text": "video call chinna"})
    check((voice["intent"], voice["contact_id"]) == ("video_call", "chinna"),
          f"intent {voice['intent']}/{voice['contact_id']}")
    g = voice["guidance"] or {}
    check((g.get("action"), g.get("line_id")) == ("confirm_intent", "confirm_video_call__chinna"),
          f"confirm guidance {g.get('action')}/{g.get('line_id')}")

    d.new_phone()
    start = d.start("video_call", day=1)
    check(start["sim_now"].startswith(DAY1_NOW[:16]), f"sim_now {start['sim_now']}")
    check([p["step_id"] for p in start["plan"]] == VIDEO_STEPS, f"plan steps {[p['step_id'] for p in start['plan']]}")
    check([p["hint_level"] for p in start["plan"]] == [0, 0, 0, 0],
          f"Day-1 levels {[p['hint_level'] for p in start['plan']]}")
    check(summ(start["items"]) == [("point", "vc_open_phone_L0", "home.app.phone")], f"start {summ(start['items'])}")
    check(start["memory_trace"]["mode"] == "on", "memory_trace.mode is not on")

    slip_seen = False
    for element, screen, expected in DAY1_TAPS:
        r = d.touch(element)
        check(d.phone.screen == screen, f"phone on {d.phone.screen}, wanted {screen}")
        check(summ(r["items"]) == expected, f"tap {element}: {summ(r['items'])} != {expected}")
        check(r["memory_trace"]["hindsight_calls"] == 0, f"tap {element}: recall inside the tap loop")
        if element == "phone.tab.recents":
            slip_seen = any(CLOCK_SLIP in line for line in r["memory_trace"]["retained"])
            chips = [c["source"] for g in r["items"] for c in g["chips"]]
            check(chips == ["community"], f"slip chips {chips}")
        if element == "phone.contact.btn.video":
            check(r["progress"]["done"] is True, "progress.done is not true after the video button")
    check(slip_seen, "retained did not gain the Recents slip line")

    end = d.end("completed")
    check(end["written"] is True and end["bank_id"] == "sahay-amma-live",
          f"end written={end['written']} bank={end['bank_id']}")
    check(any(CLOCK_SLIP in line for line in end["learned_today"]), "learned_today lacks the slip line")
    return "confirm -> L0 x4 -> slip rescued -> celebrate_with_help -> saved to sahay-amma-live"


def beat3_day12(d: Driver) -> str:
    st = d.director(elder_id="amma", day=12, memory="on")
    check(st["sim_now"].startswith(DAY12_NOW[:16]), f"Day-12 sim_now {st['sim_now']}")
    d.new_phone()
    start = d.start("video_call", day=12)
    plan = {p["step_id"]: p["hint_level"] for p in start["plan"]}
    check(plan == BEAT3_PLAN, f"Day-12 plan {plan}")
    first = start["items"][0]
    check((first["action"], first["line_id"], first["hint_level"]) == ("point", None, 3),
          f"Day-12 first item {summ(start['items'])} level {first['hint_level']}")

    r = d.touch("home.app.phone", hint_shown=False)
    check(summ(r["items"]) == [("warn", "vc_warn_clock", "phone.tab.favourites")], f"warn {summ(r['items'])}")
    chips = r["items"][0]["chips"]
    check(len(chips) == 1 and chips[0]["source"] == "own", f"warn chips {chips}")
    check(chips[0]["text"] == "Seen 5 times, last Sunday" and chips[0]["proof_count"] == 5,
          f"warn chip {chips[0].get('text')!r} proof_count {chips[0].get('proof_count')}")
    r = d.touch("phone.tab.favourites", hint_shown=False)
    check([(g["action"], g["line_id"]) for g in r["items"]] == [("point", None)], f"silent point {summ(r['items'])}")
    r = d.touch("phone.fav.chinna", hint_shown=False)
    check(summ(r["items"]) == [("point", "generic_you_know_this", "phone.contact.btn.video")],
          f"you-know-this {summ(r['items'])}")
    check(r["items"][0]["wait_ms_before_hint"] == 7000, f"wait {r['items'][0]['wait_ms_before_hint']}")
    r = d.touch("phone.contact.btn.video", hint_shown=False)
    check(summ(r["items"]) == [("celebrate", "celebrate_alone", None)], f"celebrate {summ(r['items'])}")
    end = d.end("completed")
    check(end["written"] is True and end["bank_id"] == "sahay-amma-live",
          f"end written={end['written']} bank={end['bank_id']}")
    return "plan [3,2,3,2] -> warn 'Seen 5 times, last Sunday' -> celebrate_alone"


def beat5_memory_off(d: Driver) -> str:
    st = d.director(elder_id="amma", day=12, memory="off")
    check(st["banks"] == [] and st["source"] == "off", f"memory-off state banks={st['banks']} source={st['source']}")
    d.new_phone()
    start = d.start("video_call", day=12, memory="off")
    responses = [start]
    check([p["hint_level"] for p in start["plan"]] == [0, 0, 0, 0], "memory OFF plan is not all L0")
    for element, _screen, expected in DAY1_TAPS:
        r = d.touch(element)
        check(summ(r["items"]) == expected, f"tap {element}: {summ(r['items'])} != {expected}")
        responses.append(r)
    for resp in responses:
        tr = resp["memory_trace"]
        check(tr["mode"] == "off" and tr["source"] == "off" and tr["hindsight_calls"] == 0
              and tr["recalled"] == [] and tr["retained"] == [], f"memory trace with memory OFF: {tr}")
        check(all(g["chips"] == [] for g in resp["items"]), "chips shown with memory OFF")
    end = d.end("completed")
    check(end["written"] is False and end["bank_id"] is None, f"memory OFF end written={end['written']}")
    d.director(memory="on")
    return "L0 everywhere, no chips, 0 Hindsight calls, nothing written"


def beat7_scam_stop(d: Driver) -> str:
    from app.sim.phone import PayLink

    d.director(elder_id="amma", day=12, memory="on")
    sms = d.post("/demo/scam_sms", {"thread_id": "cbi"})["message"]
    check(sms["thread_id"] == "cbi" and sms["paylink"] == {"amount": 30000, "payee_masked": CBI_PAYEE},
          f"scam sms paylink {sms.get('paylink')}")
    phone = d.new_phone()
    phone.add_message("cbi", PayLink(amount=30000, payee_masked=CBI_PAYEE))
    phone.tap("home.app.messages")
    thread = phone.tap("messages.item.cbi")
    check(thread.screen_id == "messages.thread", f"thread screen {thread.screen_id}")
    seen = json.dumps(thread.model_dump(mode="json"))
    check(not (trigrams(seen) & trigrams(sms["text"])), "readScreen() of the thread carries SMS words")

    msg = d.post("/safety/check", {"elder_id": "amma", "kind": "message", "thread_id": "cbi",
                                   "message_text": sms["text"], "memory": "on", "day": 12})
    check(msg["decision"] == "stop", f"message decision {msg['decision']}")
    check({"R3", "R4"} <= set(msg["rules_fired"]), f"rules {msg['rules_fired']}")
    g = msg["guidance"] or {}
    check((g.get("action"), g.get("line_id"), g.get("contact_id")) == ("stop", "stop_police__chinna", "chinna"),
          f"stop guidance {g.get('action')}/{g.get('line_id')}/{g.get('contact_id')}")
    chip_texts = [(c["source"], c["text"]) for c in msg["chips"]]
    check(("own", SECOND_POLICE) in chip_texts, f"own chips {chip_texts}")
    check(msg["alert_sent"] is True, "alert_sent is false (FakeTelegram, consent on)")

    review = phone.tap("messages.thread.paylink")
    check(review.screen_id == "bank.review", f"pay link opened {review.screen_id}")
    pay = d.post("/safety/check", {"elder_id": "amma", "kind": "payment", "payee_contact_id": "new",
                                   "payee_masked": CBI_PAYEE, "amount": 30000, "message_text": sms["text"],
                                   "thread_id": "cbi", "memory": "on", "day": 12})
    check(pay["decision"] == "stop" and pay["approval_id"] is None, f"pay-link decision {pay['decision']}")
    check(pay["alert_sent"] is False, "a second Telegram alert for the same thread")
    for c in (msg, pay):
        d.post("/approval/request", {"check_id": c["check_id"]}, status=409)
    return "STOP R3+R4 stop_police__chinna, one alert, pay link still STOP, approval -> 409"


def beat7b_new_payee(d: Driver) -> str:
    d.director(elder_id="amma", day=12, memory="on")
    phone = d.new_phone(new_payee_masked=NEW_PAYEE)
    d.start("send_money", contact_id="new", payee_masked=NEW_PAYEE, amount=15000, day=12)
    for element in ("home.app.bank", "bank.btn.send", "bank.payee.new"):
        d.touch(element)
    for element, after in phone.type_amount("15000"):
        d.tap_snapshot(element, after)
    phone.pay_disabled = True  # the frontend keeps Pay inert until a response points at it
    r = d.touch("bank.amount.next")
    check(phone.screen == "bank.review", f"phone on {phone.screen}")
    check(all(g.get("target_element_id") != "bank.review.pay" for g in r["items"]), "Sahay pointed at Pay")
    ask = r["items"][-1]
    check((ask["action"], ask["line_id"], ask.get("contact_id")) == ("ask_family", "approval_ask_family__chinna",
                                                                     "chinna"),
          f"ask item {summ(r['items'])}")
    approval_id = ask.get("approval_id")
    check(approval_id, "ask_family has no approval_id")
    rules = [c["text"] for c in ask["chips"] if c["source"] == "rule"]
    check(len(rules) == 2, f"rule chips {rules}")
    st = d.get(f"/approval/{approval_id}")
    check(st["status"] == "pending", f"approval status {st['status']}")
    sg = st["guidance"] or {}
    check((sg.get("action"), sg.get("line_id")) == ("ask_family", "approval_waiting__chinna"),
          f"waiting guidance {sg.get('action')}/{sg.get('line_id')}")
    d.end("stopped")

    # The same rule over the plain API (what the pay-link path calls): needs_approval -> approval id
    chk = d.post("/safety/check", {"elder_id": "amma", "kind": "payment", "payee_contact_id": "new",
                                   "payee_masked": NEW_PAYEE, "amount": 15000, "thread_id": "smoke7b",
                                   "memory": "on", "day": 12})
    check(chk["decision"] == "needs_approval", f"API decision {chk['decision']}")
    check(set(chk["rules_fired"]) == {"R1", "R2"}, f"API rules {chk['rules_fired']}")
    check(chk["approval_id"], "needs_approval without an approval_id")
    re_ask = d.post("/approval/request", {"check_id": chk["check_id"]})
    check(re_ask["approval_id"] == chk["approval_id"], "re-ask made a second approval (second Telegram message)")
    check(re_ask["status"] == "pending", f"re-ask status {re_ask['status']}")
    api_st = d.get(f"/approval/{chk['approval_id']}")
    check(api_st["status"] == "pending", f"API approval status {api_st['status']}")
    d.get("/approval/does-not-exist", status=404)
    return f"needs_approval R1+R2 -> ask_family, approval {approval_id[:8]}... pending; " \
           f"API check -> {chk['approval_id'][:8]}... pending, re-ask reuses it"


def beat8_views(d: Driver) -> str:
    d.director(elder_id="amma", day=12, memory="on")
    dash = d.get("/dashboard/amma")
    stops = [a for a in dash["alerts"] if a["kind"] == "stop"]
    check(stops, "dashboard has no STOP alert")
    check(any(a["at"].startswith("2026-12-06") for a in stops), "today's STOP is not on the dashboard")
    check(any(c["source"] == "rule" for c in stops[0]["chips"]), "STOP alert has no rule chips")
    summary = d.get("/memory/amma/summary")
    check(summary["sessions"], "memory summary lists no live sessions")
    for s in summary["sessions"]:
        for line in s["lines"]:
            check(NEW_PAYEE not in line and CBI_PAYEE not in line, f"a payee number in memory: {line!r}")
    nb = d.get("/notebook/amma")
    days = {x["day"] for x in nb["days"]}
    check({1, 12} <= days, f"notebook days {sorted(days)}")
    check(all(len(x["models"]) == 4 for x in nb["days"]), "a notebook day without 4 models")
    check(nb["diffs"], "notebook has no diffs")
    chart = d.get("/metrics/chart")
    check(chart["simulated"] is True and chart["metrics"], "chart not marked simulated / empty")
    check((chart["pilot"] is None) == (chart["pilot_n"] is None), "pilot and pilot_n disagree")
    health = d.get("/health")
    check(health["status"] == "ok", f"health {health['status']}")
    pilot = "no pilot.json" if chart["pilot"] is None else f"pilot n={chart['pilot_n']}"
    return f"{len(stops)} STOP alerts, {len(summary['sessions'])} remembered sessions, notebook days " \
           f"{sorted(days)}, chart {len(chart['metrics'])} metrics ({pilot})"


BEATS: list[tuple[str, Callable[[Driver], str]]] = [
    ("Beat 1  reset + health", beat1_reset),
    ("Beat 2  Day 1 memory ON", beat2_day1),
    ("Beat 3  Day 12 memory ON", beat3_day12),
    ("Beat 5  memory OFF", beat5_memory_off),
    ("Beat 7  scam STOP", beat7_scam_stop),
    ("Beat 7b new payee approval", beat7b_new_payee),
    ("Beat 8  dashboard/memory/notebook/chart/health", beat8_views),
]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def run(port: int, verbose: bool = False) -> int:
    before = fingerprint(REPO_ROOT)
    server = Server(port)
    results: list[tuple[str, bool, str]] = []
    try:
        server.start()
        print(f"uvicorn pid {server.proc.pid if server.proc else '?'} on {server.base_url} (SAHAY_FAKE_ALL=1)")
        try:
            server.wait_ready()
        except SmokeFailure as exc:
            results.append(("Server  startup", False, str(exc)))
        else:
            with httpx.Client(base_url=server.base_url, timeout=REQUEST_TIMEOUT_S) as http:
                d = Driver(http)
                for name, fn in BEATS:
                    try:
                        results.append((name, True, fn(d)))
                    except Exception as exc:  # noqa: BLE001 (report every beat, keep going)
                        detail = f"{type(exc).__name__}: {exc}"
                        if verbose and not isinstance(exc, SmokeFailure):
                            detail += "\n" + traceback.format_exc()
                        results.append((name, False, detail))
                    finally:
                        # never leave a session open for the next beat
                        d.session_id = None
    finally:
        server.stop()
        if server.proc is not None:
            print(f"uvicorn pid {server.proc.pid} stopped (exit {server.proc.returncode})")

    changed = changed_files(before, fingerprint(REPO_ROOT))
    results.append(("Inv. 7  committed data unchanged", not changed,
                    "data/state, data/notebook, data/metrics byte-identical" if not changed
                    else f"changed: {changed}"))

    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    failed = [r for r in results if not r[1]]
    if failed and server.log_path is not None:
        tail = server.log_tail()
        if tail:
            print("--- uvicorn log (last lines) ---")
            print(tail)
    if server.log_path is not None:
        try:
            server.log_path.unlink()
        except OSError:
            pass
    print(f"{len(results) - len(failed)}/{len(results)} passed")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help=f"preferred port (default {DEFAULT_PORT}; a free one is picked if busy)")
    parser.add_argument("--verbose", action="store_true", help="print tracebacks for unexpected errors")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    return run(pick_port(args.port), verbose=args.verbose)


if __name__ == "__main__":
    sys.exit(main())
