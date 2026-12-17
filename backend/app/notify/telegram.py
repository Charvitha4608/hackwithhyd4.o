"""Family notifications over the Telegram Bot API: STOP alerts and Approve/Decline requests.

Checked against https://core.telegram.org/bots/api (Bot API 10.5, 17 Dec 2026) and the Gate 0
spike ``scripts/spike_telegram.py`` (verified live on 16 Dec):

* ``sendMessage`` with ``reply_markup.inline_keyboard``; ``callback_data`` is 1-64 bytes, so
  ``approve:<id>`` / ``decline:<id>`` limits approval ids to 56 characters.
* Taps arrive by LONG POLLING ``getUpdates`` (``timeout`` 30 s, ``offset`` = last update_id + 1,
  ``allowed_updates: ["callback_query"]``), so no public URL is needed and it works on localhost.
  ``getUpdates`` does not work while a webhook is set (HTTP 409); a second poller also gets 409.
* Every tap is answered with ``answerCallbackQuery`` (stops the spinner on the family phone).
* Since Bot API 10.5 a callback query may carry ``inline_message_id`` instead of ``message``
  (``setMySettings.callback_query_mode``); both are handled.
* The spike measured that ``editMessageText`` WITHOUT ``reply_markup`` keeps the buttons, so
  ``mark_decided`` edits the text and then clears the keyboard with ``editMessageReplyMarkup``.
* Errors: ``{"ok": false, "error_code", "description", "parameters": {"retry_after",
  "migrate_to_chat_id"}}``.

Safety properties (AGENTS.md invariants 3, 4, 8):
* A Telegram failure never raises into the caller and never blocks a STOP: every send returns a
  bool and reports to ``app.health.HEALTH``.
* The bot token is part of every request URL, so it is redacted from our log lines and HEALTH
  details, and a logging filter redacts it from httpx's own request log lines.
* Message text is never logged (it may hold an amount and a masked payee).
* Only templates from ``app.safety.templates`` are sent; this module never sees an SMS.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Literal, Protocol, runtime_checkable

import httpx

from app.config import Settings
from app.health import HEALTH
from app.safety.templates import decision_text

log = logging.getLogger("sahay.telegram")

API_BASE = "https://api.telegram.org"
SERVICE = "telegram"

#: long-poll length per getUpdates (Telegram caps it at 50)
POLL_TIMEOUT_S = 30
#: the HTTP read timeout must outlast the long poll
POLL_READ_MARGIN_S = 15
#: sends are short: a STOP must never wait long on Telegram
SEND_TIMEOUT = httpx.Timeout(8.0, connect=5.0)
#: a 429 on a send is retried once only if Telegram asks for at most this long
MAX_SEND_RETRY_WAIT_S = 2.0
#: pause after a network error / 5xx while polling (doubles up to the max)
RETRY_PAUSE_S = 3.0
MAX_RETRY_PAUSE_S = 60.0
#: pause after 409 Conflict (a webhook is set, or another process is polling this bot)
CONFLICT_PAUSE_S = 60.0
#: Telegram limits
MAX_TEXT_LEN = 4096
MAX_CALLBACK_DATA_BYTES = 64
#: a real BotFather token is ~45 characters; shorter ones are placeholders
MIN_TOKEN_LEN = 16
ANSWER_TEXT = "Got it, thank you"

DecisionAction = Literal["approve", "decline"]
#: on_decision(approval_id, action, who) - may be sync or async
DecisionCallback = Callable[[str, DecisionAction, str], Awaitable[None] | None]

_APPROVAL_ID = re.compile(r"^[A-Za-z0-9_-]{1,56}$")
_CALLBACK = re.compile(r"^(approve|decline):([A-Za-z0-9_-]{1,56})$")


# ---------------------------------------------------------------------------
# Token redaction (the token is in every URL)
# ---------------------------------------------------------------------------


def redact(text: str, token: str | None) -> str:
    """Hide the bot token (and its secret part after ':') in any text we log or report."""
    out = str(text)
    if not token:
        return out
    pieces = {token, token.split(":", 1)[-1]}
    for piece in sorted(pieces, key=len, reverse=True):
        if len(piece) >= 8:
            out = out.replace(piece, "***")
    return out


class _TokenRedactFilter(logging.Filter):
    """Redacts registered tokens from httpx/httpcore log records (they log full request URLs)."""

    def __init__(self) -> None:
        super().__init__("sahay-telegram-redact")
        self.tokens: set[str] = set()

    def filter(self, record: logging.LogRecord) -> bool:
        if not self.tokens:
            return True
        try:
            message = record.getMessage()
        except Exception:  # a broken record is not ours to fix
            return True
        cleaned = message
        for token in self.tokens:
            cleaned = redact(cleaned, token)
        if cleaned != message:
            record.msg, record.args = cleaned, None
        return True


_REDACT_FILTER = _TokenRedactFilter()
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).addFilter(_REDACT_FILTER)


def parse_chat_id(raw: str | None) -> int | str | None:
    """'123456789' / '-1001234567890' -> int; '@channelname' -> str; anything else -> None."""
    value = (raw or "").strip()
    if re.fullmatch(r"-?\d{1,20}", value):
        return int(value)
    if re.fullmatch(r"@[A-Za-z][A-Za-z0-9_]{4,}", value):
        return value
    return None


def approval_markup(approval_id: str) -> dict[str, Any]:
    return {
        "inline_keyboard": [[
            {"text": "Approve", "callback_data": f"approve:{approval_id}"},
            {"text": "Decline", "callback_data": f"decline:{approval_id}"},
        ]]
    }


def parse_callback_data(data: str | None) -> tuple[DecisionAction, str] | None:
    """'approve:<id>' -> ('approve', id). Anything else -> None (ignored)."""
    m = _CALLBACK.fullmatch(data or "")
    if not m:
        return None
    action: DecisionAction = "approve" if m.group(1) == "approve" else "decline"
    return action, m.group(2)


def _truncate(text: str) -> str:
    return text if len(text) <= MAX_TEXT_LEN else text[: MAX_TEXT_LEN - 1] + "…"


# ---------------------------------------------------------------------------
# Protocol
# ---------------------------------------------------------------------------


@runtime_checkable
class Notifier(Protocol):
    """What the runtime uses. Implementations never raise from send_* / mark_decided."""

    @property
    def enabled(self) -> bool: ...

    async def send_alert(self, text: str) -> bool: ...

    async def send_approval(self, approval_id: str, text: str) -> bool: ...

    async def mark_decided(self, approval_id: str, status: str, *, who: str | None = None) -> None: ...

    def start_polling(self, on_decision: DecisionCallback) -> None: ...

    async def stop(self) -> None: ...


async def _call_decision(cb: DecisionCallback, approval_id: str, action: DecisionAction, who: str) -> None:
    result = cb(approval_id, action, who)
    if inspect.isawaitable(result):
        await result


# ---------------------------------------------------------------------------
# Real notifier
# ---------------------------------------------------------------------------


@dataclass
class _Reply:
    ok: bool
    result: Any = None
    status: int | None = None
    description: str = ""
    retry_after: float | None = None
    migrate_to: int | None = None
    network: bool = False
    ms: int = 0


@dataclass
class _SentApproval:
    chat_id: int | str | None
    message_id: int | None
    text: str
    inline_message_id: str | None = None
    who: str | None = None


class TelegramNotifier:
    """httpx client for the Bot API. One per process (owned by the runtime)."""

    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None) -> None:
        self._token = (settings.telegram_bot_token or "").strip() or None
        self._chat_id = parse_chat_id(settings.telegram_family_chat_id)
        self._http = http
        self._owns_http = http is None
        self._approvals: dict[str, _SentApproval] = {}
        self._offset: int | None = None
        self._poll_task: asyncio.Task[None] | None = None
        self._on_decision: DecisionCallback | None = None
        self._stopping = False

        self._off_reason: str | None = None
        if not self._token:
            self._off_reason = "no TELEGRAM_BOT_TOKEN"
        elif len(self._token) < MIN_TOKEN_LEN:
            self._off_reason = "TELEGRAM_BOT_TOKEN looks like a placeholder"
        elif self._chat_id is None:
            self._off_reason = (
                "no TELEGRAM_FAMILY_CHAT_ID" if not (settings.telegram_family_chat_id or "").strip()
                else "TELEGRAM_FAMILY_CHAT_ID is not a valid chat id"
            )
        if self._token:
            _REDACT_FILTER.tokens.add(self._token)
        if self._off_reason:
            HEALTH.report(SERVICE, "off", detail=self._off_reason)

    # -- state ------------------------------------------------------------------

    @property
    def enabled(self) -> bool:
        return self._off_reason is None

    @property
    def polling(self) -> bool:
        return self._poll_task is not None and not self._poll_task.done()

    def _client(self) -> httpx.AsyncClient:
        if self._http is None:
            self._http = httpx.AsyncClient()
            self._owns_http = True
        return self._http

    def _redact(self, text: str) -> str:
        return redact(text, self._token)

    def _report_down(self, method: str, reply: _Reply) -> None:
        if reply.network:
            detail = f"{method}: network error ({reply.description})"
        else:
            detail = f"{method}: HTTP {reply.status} {reply.description}".strip()
        detail = self._redact(detail)
        HEALTH.report(SERVICE, "down", detail=detail, latency_ms=reply.ms)
        log.warning("telegram %s", detail)

    # -- raw call -----------------------------------------------------------------

    async def _call(self, method: str, payload: dict[str, Any], *,
                    timeout: httpx.Timeout | float = SEND_TIMEOUT) -> _Reply:
        """POST one Bot API method. Never raises (except CancelledError)."""
        url = f"{API_BASE}/bot{self._token}/{method}"
        started = time.monotonic()
        try:
            resp = await self._client().post(url, json=payload, timeout=timeout)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # network, timeout, closed client ...: never into the caller
            ms = int((time.monotonic() - started) * 1000)
            return _Reply(ok=False, network=True, description=self._redact(type(exc).__name__), ms=ms)
        ms = int((time.monotonic() - started) * 1000)
        try:
            body = resp.json()
        except ValueError:
            body = {}
        if not isinstance(body, dict):
            body = {}
        params = body.get("parameters") if isinstance(body.get("parameters"), dict) else {}
        retry_after: float | None = None
        if isinstance(params.get("retry_after"), int | float):
            retry_after = float(params["retry_after"])
        elif resp.headers.get("retry-after"):
            try:
                retry_after = float(resp.headers["retry-after"])
            except ValueError:
                retry_after = None
        migrate = params.get("migrate_to_chat_id")
        ok = resp.status_code == 200 and body.get("ok") is True
        return _Reply(
            ok=ok,
            result=body.get("result"),
            status=resp.status_code,
            description=self._redact(str(body.get("description") or ""))[:160],
            retry_after=retry_after,
            migrate_to=migrate if isinstance(migrate, int) else None,
            ms=ms,
        )

    async def _send(self, method: str, payload: dict[str, Any]) -> _Reply:
        """A send with at most one retry: a short 429 wait, or a group that became a supergroup."""
        reply = await self._call(method, payload)
        if reply.ok:
            return reply
        if reply.status == 429 and reply.retry_after is not None and reply.retry_after <= MAX_SEND_RETRY_WAIT_S:
            await asyncio.sleep(reply.retry_after)
            reply = await self._call(method, payload)
        elif reply.migrate_to is not None and "chat_id" in payload:
            # the family group was upgraded to a supergroup: use the new id from now on
            self._chat_id = reply.migrate_to
            reply = await self._call(method, {**payload, "chat_id": reply.migrate_to})
            if reply.ok:
                log.warning("telegram: family chat migrated; update TELEGRAM_FAMILY_CHAT_ID")
        return reply

    # -- sends ------------------------------------------------------------------

    async def send_alert(self, text: str) -> bool:
        """Plain message, NO buttons (a STOP is final: family can never approve it)."""
        if not self.enabled:
            return False
        reply = await self._send("sendMessage", {"chat_id": self._chat_id, "text": _truncate(text)})
        if not reply.ok:
            self._report_down("sendMessage", reply)
            return False
        HEALTH.report(SERVICE, "ok", detail="alert sent", latency_ms=reply.ms)
        return True

    async def send_approval(self, approval_id: str, text: str) -> bool:
        """Message with Approve / Decline buttons (callback data approve:<id> / decline:<id>)."""
        if not self.enabled:
            return False
        if not _APPROVAL_ID.fullmatch(approval_id or "") or \
                len(f"decline:{approval_id}".encode()) > MAX_CALLBACK_DATA_BYTES:
            log.warning("telegram: approval id is not usable as callback data; not sent")
            return False
        body = _truncate(text)
        reply = await self._send("sendMessage", {
            "chat_id": self._chat_id, "text": body, "reply_markup": approval_markup(approval_id),
        })
        if not reply.ok:
            self._report_down("sendMessage", reply)
            return False
        result = reply.result if isinstance(reply.result, dict) else {}
        chat = result.get("chat") if isinstance(result.get("chat"), dict) else {}
        self._approvals[approval_id] = _SentApproval(
            chat_id=chat.get("id", self._chat_id),
            message_id=result.get("message_id") if isinstance(result.get("message_id"), int) else None,
            text=body,
        )
        HEALTH.report(SERVICE, "ok", detail="approval request sent", latency_ms=reply.ms)
        return True

    async def mark_decided(self, approval_id: str, status: str, *, who: str | None = None) -> None:
        """Edit the approval message to show the outcome and remove the buttons. Never raises."""
        sent = self._approvals.get(approval_id)
        if not self.enabled or sent is None:
            return
        if sent.message_id is not None:
            target: dict[str, Any] = {"chat_id": sent.chat_id, "message_id": sent.message_id}
        elif sent.inline_message_id:
            target = {"inline_message_id": sent.inline_message_id}
        else:
            return
        text = _truncate(decision_text(sent.text, status, who or sent.who))
        edited = await self._call("editMessageText", {**target, "text": text})
        if not edited.ok and "not modified" not in edited.description.lower():
            self._report_down("editMessageText", edited)
        # Measured in the spike: editMessageText without reply_markup KEEPS the buttons.
        message = edited.result if isinstance(edited.result, dict) else None
        if message is None or (message.get("reply_markup") or {}).get("inline_keyboard"):
            cleared = await self._call("editMessageReplyMarkup", {**target, "reply_markup": {"inline_keyboard": []}})
            if not cleared.ok and "not modified" not in cleared.description.lower():
                self._report_down("editMessageReplyMarkup", cleared)

    # -- polling ----------------------------------------------------------------

    def start_polling(self, on_decision: DecisionCallback) -> None:
        """Start the getUpdates loop as a background task (needs a running event loop).

        Idempotent; does nothing when Telegram is off. The loop never ends on an error: it waits
        and tries again until ``stop()``.
        """
        self._on_decision = on_decision
        if not self.enabled or self.polling:
            return
        self._stopping = False
        self._poll_task = asyncio.get_running_loop().create_task(self._poll_forever(), name="telegram-poll")

    async def stop(self) -> None:
        """Cancel polling and close the HTTP client if we created it."""
        self._stopping = True
        task, self._poll_task = self._poll_task, None
        if task is not None and not task.done():
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
        if self._owns_http and self._http is not None:
            try:
                await self._http.aclose()
            except Exception:
                pass
            self._http = None

    async def poll_once(self, *, timeout_s: int = POLL_TIMEOUT_S) -> float | None:
        """One getUpdates round: handle every update, advance the offset.

        Returns None on success, or how many seconds to wait before the next round.
        """
        params: dict[str, Any] = {"timeout": timeout_s, "allowed_updates": ["callback_query"]}
        if self._offset is not None:
            params["offset"] = self._offset
        reply = await self._call(
            "getUpdates", params,
            timeout=httpx.Timeout(timeout_s + POLL_READ_MARGIN_S, connect=10.0),
        )
        if not reply.ok:
            self._report_down("getUpdates", reply)
            if reply.status == 409:
                if "webhook" in reply.description.lower():
                    HEALTH.report(SERVICE, "down", detail=(
                        "getUpdates 409: a webhook is set for this bot; delete it "
                        "(scripts/spike_telegram.py --delete-webhook)"))
                return CONFLICT_PAUSE_S
            if reply.status == 429:
                return max(RETRY_PAUSE_S, (reply.retry_after or 0) + 0.5)
            if reply.status in (401, 404):
                return MAX_RETRY_PAUSE_S
            return RETRY_PAUSE_S
        updates = reply.result if isinstance(reply.result, list) else []
        for update in updates:
            if not isinstance(update, dict):
                continue
            uid = update.get("update_id")
            if isinstance(uid, int):
                self._offset = max(self._offset or 0, uid + 1)
            try:
                await self._handle_update(update)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # one bad update must not stop the loop
                log.warning("telegram: could not handle an update (%s)", type(exc).__name__)
        return None

    async def _poll_forever(self) -> None:
        """Poll until stop(). Network errors / 5xx back off 3 s, 6 s, 12 s ... up to 60 s."""
        failures = 0
        while not self._stopping:
            try:
                wait = await self.poll_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # belt and braces: the loop must never die
                log.warning("telegram: polling error (%s)", type(exc).__name__)
                wait = RETRY_PAUSE_S
            if wait is None:
                failures = 0
                await asyncio.sleep(0)  # always yield, even if a poll came back at once
                continue
            failures += 1
            if wait == RETRY_PAUSE_S:
                wait = min(RETRY_PAUSE_S * 2 ** (failures - 1), MAX_RETRY_PAUSE_S)
            await asyncio.sleep(wait)

    async def _handle_update(self, update: dict[str, Any]) -> None:
        cq = update.get("callback_query")
        if not isinstance(cq, dict):
            return
        callback_id = cq.get("id")
        parsed = parse_callback_data(cq.get("data"))
        message = cq.get("message") if isinstance(cq.get("message"), dict) else None
        inline_id = cq.get("inline_message_id") if isinstance(cq.get("inline_message_id"), str) else None
        user = cq.get("from") if isinstance(cq.get("from"), dict) else {}
        who = str(user.get("first_name") or user.get("username") or "family")[:64]

        accepted = parsed is not None and self._from_family(message, parsed[1])
        if callback_id:
            answer = await self._call("answerCallbackQuery", {
                "callback_query_id": callback_id,
                "text": ANSWER_TEXT if accepted else "This request is closed",
            })
            if not answer.ok:
                self._report_down("answerCallbackQuery", answer)
        if not accepted or parsed is None:
            return
        action, approval_id = parsed
        sent = self._approvals.get(approval_id)
        if sent is not None:
            sent.who = who
            if inline_id and sent.inline_message_id is None:
                sent.inline_message_id = inline_id
        # An unknown approval id (e.g. the process restarted) is still passed on: the runtime
        # owns the approval records and ignores ids it does not know.
        HEALTH.report(SERVICE, "ok", detail=f"{action} tap received")
        if self._on_decision is not None:
            await _call_decision(self._on_decision, approval_id, action, who)

    def _from_family(self, message: dict[str, Any] | None, approval_id: str) -> bool:
        """Only taps in the family chat count (or inline-mode taps on approvals we sent)."""
        if message is None:
            return approval_id in self._approvals
        chat = message.get("chat") if isinstance(message.get("chat"), dict) else {}
        chat_id = chat.get("id")
        if isinstance(self._chat_id, int):
            return chat_id == self._chat_id
        # '@channel' style id: compare by username
        return isinstance(self._chat_id, str) and f"@{chat.get('username', '')}".lower() == self._chat_id.lower()


# ---------------------------------------------------------------------------
# Fake (tests, SAHAY_FAKE_ALL=1, the offline demo)
# ---------------------------------------------------------------------------


class FakeTelegram:
    """In-process stand-in with the same interface. Never touches the network.

    ``sent``: one dict per message, ``{kind: "alert"|"approval", text, approval_id, has_keyboard}``.
    ``decided``: approval_id -> final status from ``mark_decided``.
    ``tap(approval_id, action)`` plays a family member pressing a button.
    Set ``fail = True`` to simulate Telegram being down (sends return False).
    """

    def __init__(self, *, enabled: bool = True) -> None:
        self._enabled = enabled
        self.fail = False
        self.sent: list[dict[str, Any]] = []
        self.decided: dict[str, str] = {}
        self.on_decision: DecisionCallback | None = None
        self.polling = False

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def send_alert(self, text: str) -> bool:
        if not self._enabled or self.fail:
            return False
        self.sent.append({"kind": "alert", "text": text, "approval_id": None, "has_keyboard": False})
        return True

    async def send_approval(self, approval_id: str, text: str) -> bool:
        if not self._enabled or self.fail or not _APPROVAL_ID.fullmatch(approval_id or ""):
            return False
        self.sent.append({"kind": "approval", "text": text, "approval_id": approval_id, "has_keyboard": True})
        return True

    async def mark_decided(self, approval_id: str, status: str, *, who: str | None = None) -> None:
        self.decided[approval_id] = status

    def start_polling(self, on_decision: DecisionCallback) -> None:
        self.on_decision = on_decision
        self.polling = True

    async def stop(self) -> None:
        self.polling = False

    def tap(self, approval_id: str, action: DecisionAction, who: str = "Arjun") -> Awaitable[None] | None:
        """Press Approve/Decline. A sync callback runs now. An async one is awaited here when no
        event loop is running; inside a running loop it is scheduled and the Task is returned
        (``await fake.tap(...)`` or use ``atap``)."""
        if self.on_decision is None:
            raise RuntimeError("FakeTelegram.tap: start_polling(on_decision) was never called")
        result = self.on_decision(approval_id, action, who)
        if not inspect.isawaitable(result):
            return None
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            asyncio.run(_as_coro(result))
            return None
        return loop.create_task(_as_coro(result))

    async def atap(self, approval_id: str, action: DecisionAction, who: str = "Arjun") -> None:
        """Async version of ``tap`` that always waits for the callback to finish."""
        if self.on_decision is None:
            raise RuntimeError("FakeTelegram.atap: start_polling(on_decision) was never called")
        await _call_decision(self.on_decision, approval_id, action, who)


async def _as_coro(aw: Awaitable[None]) -> None:
    await aw


def make_notifier(settings: Settings, http: httpx.AsyncClient | None = None) -> Notifier:
    """FakeTelegram under SAHAY_FAKE_ALL=1 (invariant 6), else the real notifier."""
    if settings.fake_all:
        return FakeTelegram()
    return TelegramNotifier(settings, http)
