"""Shared helpers for the API tests: screens as the phone's readScreen() would send them, a small
HTTP driver that validates every response against the wire contract, and the Day-12 scoreboard
the demo banks would ship with (built in a tmp STATE_DIR, so no test needs data/state/).

Not a test module (no ``test_`` prefix): the API tests import from here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.config import SimClock
from app.contracts import (
    GuidanceResponse,
    SafetyCheckResponse,
    ScreenSnapshot,
    SessionEndResponse,
    SessionStartResponse,
)
from app.data import load_scam_messages
from app.engine.learner import CountStat, Scoreboard
from app.memory.scoreboard_store import save_scoreboard
from app.runtime import Runtime
from tests.test_engine import (  # noqa: F401 (re-exported screen builders)
    amount_screen,
    bank_home,
    call,
    contact_page,
    day12_scoreboard,
    favourites,
    home,
    keypad,
    payees,
    pin,
    recents,
    review,
    screen,
    success,
)

CLOCK = SimClock(date(2026, 11, 25))
SMS = load_scam_messages()["cbi"].text
OTP_SMS = load_scam_messages()["bank_otp"].text
CBI_PAYEE = "xxxxxx7741"
NEW_PAYEE = "xxxxxx3210"


def snap(s: ScreenSnapshot) -> dict[str, Any]:
    return s.model_dump(mode="json")


def summ(items: list[dict[str, Any]]) -> list[tuple[str, str | None, str | None]]:
    return [(g["action"], g["line_id"], g.get("target_element_id")) for g in items]


def trigrams(text: str) -> set[tuple[str, str, str]]:
    """Every run of 3 words (lower case): the attacker-text overlap test (CONTRACTS 11)."""
    words = re.findall(r"\w+", text.lower())
    return {tuple(words[i:i + 3]) for i in range(len(words) - 2)}  # type: ignore[misc]


def shares_trigram(text: str, attacker: str = SMS) -> bool:
    return bool(trigrams(text) & trigrams(attacker))


def day12_state(state_dir: Path) -> Scoreboard:
    """The Day-12 demo scoreboard (Beat 3 levels + 5 Recents slips) plus the Day-8 fake-police
    STOP and a largest payment of 2,000 (Beat 7 own chips). Written as sahay-amma-day12.json."""
    sb = day12_scoreboard()
    sb.stops = {"authority": CountStat(dates=[CLOCK.date_of_day(8)])}
    sb.max_paid = 2000
    save_scoreboard("sahay-amma-day12", sb, state_dir)
    return sb


@dataclass
class Api:
    """HTTP driver: every call drains the runtime's background tasks (Telegram sends, memory
    writes) so assertions about FakeTelegram / FakeMemory are deterministic."""

    client: TestClient
    rt: Runtime
    session_id: str | None = None
    t_ms: int = 0
    history: list[dict[str, Any]] = field(default_factory=list)

    # -- plumbing ---------------------------------------------------------------------------
    def drain(self) -> None:
        self.client.portal.call(self.rt.drain)  # type: ignore[union-attr]

    def post(self, path: str, body: Any = None, *, status: int = 200) -> dict[str, Any]:
        r = self.client.post(f"/api{path}", json=body)
        assert r.status_code == status, (path, r.status_code, r.text)
        self.drain()
        return r.json()

    def get(self, path: str, *, status: int = 200) -> dict[str, Any]:
        r = self.client.get(f"/api{path}")
        assert r.status_code == status, (path, r.status_code, r.text)
        self.drain()
        return r.json()

    def tap_telegram(self, approval_id: str, action: str) -> None:
        """Arjun presses Approve/Decline (runs the callback on the app's own event loop)."""
        self.client.portal.call(self.rt.notifier.atap, approval_id, action)  # type: ignore[union-attr]
        self.drain()

    # -- sessions ---------------------------------------------------------------------------
    def start(self, task_id: str = "video_call", *, elder_id: str = "amma", contact_id: str | None = "chinna",
              day: int = 1, memory: str = "on", **extra: Any) -> dict[str, Any]:
        body = {"elder_id": elder_id, "task_id": task_id, "contact_id": contact_id, "day": day,
                "memory": memory, **extra}
        data = self.post("/session/start", body)
        SessionStartResponse.model_validate(data)
        self.session_id = data["session_id"]
        self.t_ms = 0
        self.history.append(data)
        return data

    def _event(self, **kw: Any) -> dict[str, Any]:
        self.t_ms += 2000
        data = self.post("/session/event", {"session_id": self.session_id, "t_ms": self.t_ms, **kw})
        GuidanceResponse.model_validate(data)
        self.history.append(data)
        return data

    def tap(self, element_id: str, after: ScreenSnapshot, *, hint_shown: bool | None = True,
            wait_ms: int = 0) -> dict[str, Any]:
        self.t_ms += wait_ms
        return self._event(type="tap", element_id=element_id, screen=snap(after), hint_shown=hint_shown)

    def show(self, after: ScreenSnapshot) -> dict[str, Any]:
        return self._event(type="screen", screen=snap(after))

    def helper(self, name: str) -> dict[str, Any]:
        return self._event(type="helper", helper=name)

    def end(self, outcome: str = "completed") -> dict[str, Any]:
        data = self.post("/session/end", {"session_id": self.session_id, "outcome": outcome})
        SessionEndResponse.model_validate(data)
        return data

    # -- safety -----------------------------------------------------------------------------
    def check(self, **body: Any) -> dict[str, Any]:
        body.setdefault("elder_id", "amma")
        data = self.post("/safety/check", body)
        SafetyCheckResponse.model_validate(data)
        return data

    def message_check(self, thread_id: str = "cbi", text: str = SMS, *, day: int = 12, **kw: Any) -> dict[str, Any]:
        return self.check(kind="message", thread_id=thread_id, message_text=text, memory="on", day=day, **kw)

    def paylink_check(self, *, day: int = 12, **kw: Any) -> dict[str, Any]:
        return self.check(kind="payment", payee_contact_id="new", payee_masked=CBI_PAYEE, amount=30000,
                          message_text=SMS, thread_id="cbi", memory="on", day=day, **kw)

    # -- send_money walk --------------------------------------------------------------------
    def walk_to_review(self, amount: int, who: str = "new") -> dict[str, Any]:
        """open_bank -> tap_send -> choose_payee -> enter_amount -> bank.review (gate runs here)."""
        self.tap("home.app.bank", bank_home())
        self.tap("bank.btn.send", payees())
        self.tap(f"bank.payee.{who}", amount_screen())
        return self.tap("bank.amount.next", review(amount, who))


def all_items(responses: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [g for r in responses for g in r.get("items", [])]


def all_chips(responses: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [c for g in all_items(responses) for c in g.get("chips", [])]


def fresh_scoreboard(elder_id: str = "amma") -> Scoreboard:
    return Scoreboard(elder_id=elder_id)
