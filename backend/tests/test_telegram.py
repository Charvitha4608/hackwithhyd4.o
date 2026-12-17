"""Telegram notifier against httpx.MockTransport (invariant 6: never the real Telegram).

Covers: sendMessage bodies (alert without buttons, approval with Approve/Decline callback data),
long polling (callback_query -> on_decision once, answerCallbackQuery, offset), only family-chat
taps count, mark_decided removes the buttons, 409 / 429 / network errors never raise and show in
HEALTH, the bot token never appears in logs or HEALTH, "off" without token/chat id, FakeTelegram.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from app.config import Settings, get_settings
from app.health import HEALTH
from app.notify import telegram as tg
from app.notify.telegram import (
    FakeTelegram,
    Notifier,
    TelegramNotifier,
    approval_markup,
    make_notifier,
    parse_callback_data,
    parse_chat_id,
    redact,
)

TOKEN = "123456789:AAHsecretSECRETsecret_abcdefghijkl"
SECRET_PART = TOKEN.split(":", 1)[1]
CHAT = 4242
SETTINGS = Settings(telegram_bot_token=TOKEN, telegram_family_chat_id=str(CHAT))

Handler = Callable[[str, dict[str, Any]], httpx.Response]


@pytest.fixture(autouse=True)
def _clean_health() -> None:
    HEALTH.reset()
    yield
    HEALTH.reset()


class Recorder:
    """MockTransport handler: records (method, body) and answers from a per-method script."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.scripts: dict[str, list[Any]] = {}

    def on(self, method: str, *responses: Any) -> None:
        self.scripts.setdefault(method, []).extend(responses)

    def methods(self) -> list[str]:
        return [m for m, _ in self.calls]

    def bodies(self, method: str) -> list[dict[str, Any]]:
        return [b for m, b in self.calls if m == method]

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        prefix = f"/bot{TOKEN}/"
        assert request.url.host == "api.telegram.org"
        assert request.url.path.startswith(prefix)
        method = request.url.path[len(prefix):]
        body = json.loads(request.content or b"{}")
        self.calls.append((method, body))
        script = self.scripts.get(method)
        if script:
            item = script.pop(0) if len(script) > 1 else script[0]
            if isinstance(item, Exception):
                raise item
            if callable(item):
                return item(body)
            return item
        if method == "getUpdates":
            await asyncio.sleep(0.01)
            return ok([])
        if method == "sendMessage":
            return ok({"message_id": 77, "chat": {"id": CHAT}, "text": body.get("text"),
                       **({"reply_markup": body["reply_markup"]} if "reply_markup" in body else {})})
        return ok(True)


def ok(result: Any) -> httpx.Response:
    return httpx.Response(200, json={"ok": True, "result": result})


def err(status: int, description: str, **params: Any) -> httpx.Response:
    body: dict[str, Any] = {"ok": False, "error_code": status, "description": description}
    if params:
        body["parameters"] = params
    return httpx.Response(status, json=body)


def make(rec: Recorder, settings: Settings = SETTINGS) -> TelegramNotifier:
    return TelegramNotifier(settings, httpx.AsyncClient(transport=httpx.MockTransport(rec)))


def tap_update(update_id: int, data: str, *, chat_id: int = CHAT, message_id: int = 77,
               inline: bool = False) -> dict[str, Any]:
    cq: dict[str, Any] = {"id": f"cb{update_id}", "from": {"id": 1, "first_name": "Arjun"},
                          "chat_instance": "x", "data": data}
    if inline:
        cq["inline_message_id"] = "inl-1"
    else:
        cq["message"] = {"message_id": message_id, "chat": {"id": chat_id, "type": "private"}}
    return {"update_id": update_id, "callback_query": cq}


def telegram_status() -> Any:
    return HEALTH.snapshot(SETTINGS)["telegram"]


# ---------------------------------------------------------------------------
# sendMessage bodies
# ---------------------------------------------------------------------------


async def test_alert_is_plain_send_message_without_buttons() -> None:
    rec = Recorder()
    n = make(rec)
    assert await n.send_alert("Amma did the right thing by stopping. She's safe. Please call her.") is True
    [body] = rec.bodies("sendMessage")
    assert body == {"chat_id": CHAT, "text": "Amma did the right thing by stopping. She's safe. Please call her."}
    assert "reply_markup" not in body
    assert telegram_status().state == "ok"


async def test_approval_has_approve_and_decline_buttons() -> None:
    rec = Recorder()
    n = make(rec)
    assert await n.send_approval("ap_123", "Amma wants to send ₹15,000") is True
    [body] = rec.bodies("sendMessage")
    assert body["chat_id"] == CHAT
    assert body["reply_markup"] == {"inline_keyboard": [[
        {"text": "Approve", "callback_data": "approve:ap_123"},
        {"text": "Decline", "callback_data": "decline:ap_123"},
    ]]}
    assert body["reply_markup"] == approval_markup("ap_123")


async def test_approval_id_must_fit_callback_data() -> None:
    rec = Recorder()
    n = make(rec)
    assert await n.send_approval("x" * 57, "text") is False
    assert await n.send_approval("bad id!", "text") is False
    assert rec.calls == []


async def test_long_text_is_truncated_to_telegram_limit() -> None:
    rec = Recorder()
    n = make(rec)
    await n.send_alert("a" * 5000)
    assert len(rec.bodies("sendMessage")[0]["text"]) == tg.MAX_TEXT_LEN


# ---------------------------------------------------------------------------
# Polling
# ---------------------------------------------------------------------------


async def test_poll_parses_callback_and_calls_on_decision_once() -> None:
    rec = Recorder()
    rec.on("getUpdates", ok([tap_update(500, "approve:ap_1")]), ok([]))
    n = make(rec)
    await n.send_approval("ap_1", "base text")
    got: list[tuple[str, str, str]] = []
    n._on_decision = lambda a, act, who: got.append((a, act, who))  # noqa: SLF001 (no task here)

    assert await n.poll_once(timeout_s=0) is None
    assert got == [("ap_1", "approve", "Arjun")]
    [answer] = rec.bodies("answerCallbackQuery")
    assert answer["callback_query_id"] == "cb500"

    first = rec.bodies("getUpdates")[0]
    assert first["allowed_updates"] == ["callback_query"]
    assert "offset" not in first

    assert await n.poll_once(timeout_s=0) is None
    assert rec.bodies("getUpdates")[1]["offset"] == 501
    assert got == [("ap_1", "approve", "Arjun")]  # not called again


async def test_async_on_decision_is_awaited() -> None:
    rec = Recorder()
    rec.on("getUpdates", ok([tap_update(1, "decline:ap_2")]), ok([]))
    n = make(rec)
    got: list[str] = []

    async def on_decision(approval_id: str, action: str, who: str) -> None:
        await asyncio.sleep(0)
        got.append(f"{approval_id}:{action}")

    n._on_decision = on_decision  # noqa: SLF001
    await n.poll_once(timeout_s=0)
    assert got == ["ap_2:decline"]


async def test_taps_from_another_chat_or_bad_data_are_ignored_but_answered() -> None:
    rec = Recorder()
    rec.on("getUpdates", ok([
        tap_update(1, "approve:ap_1", chat_id=999),
        tap_update(2, "something-else"),
        {"update_id": 3, "message": {"text": "hi", "chat": {"id": CHAT}}},
    ]))
    n = make(rec)
    got: list[Any] = []
    n._on_decision = lambda *a: got.append(a)  # noqa: SLF001
    await n.poll_once(timeout_s=0)
    assert got == []
    assert [b["callback_query_id"] for b in rec.bodies("answerCallbackQuery")] == ["cb1", "cb2"]


async def test_inline_mode_tap_on_known_approval_is_accepted() -> None:
    """Bot API 10.5: callback_query_mode 'inline' sends inline_message_id instead of message."""
    rec = Recorder()
    rec.on("getUpdates", ok([tap_update(9, "approve:ap_9", inline=True)]))
    n = make(rec)
    await n.send_approval("ap_9", "base")
    got: list[Any] = []
    n._on_decision = lambda *a: got.append(a)  # noqa: SLF001
    await n.poll_once(timeout_s=0)
    assert got == [("ap_9", "approve", "Arjun")]


async def test_inline_mode_tap_on_unknown_approval_is_ignored() -> None:
    rec = Recorder()
    rec.on("getUpdates", ok([tap_update(9, "approve:ap_x", inline=True)]))
    n = make(rec)
    got: list[Any] = []
    n._on_decision = lambda *a: got.append(a)  # noqa: SLF001
    await n.poll_once(timeout_s=0)
    assert got == []


async def test_background_polling_delivers_a_tap_and_stops_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    rec = Recorder()
    rec.on("getUpdates", httpx.ConnectError("boom"), ok([tap_update(10, "approve:ap_bg")]), ok([]))
    monkeypatch.setattr(tg, "RETRY_PAUSE_S", 0.01)
    n = make(rec)
    done = asyncio.Event()

    def on_decision(approval_id: str, action: str, who: str) -> None:
        done.set()

    n.start_polling(on_decision)
    n.start_polling(on_decision)  # idempotent
    assert n.polling
    await asyncio.wait_for(done.wait(), timeout=3)
    await n.stop()
    assert not n.polling


async def test_polling_survives_a_crashing_callback(monkeypatch: pytest.MonkeyPatch) -> None:
    rec = Recorder()
    rec.on("getUpdates", ok([tap_update(1, "approve:a1"), tap_update(2, "approve:a2")]), ok([]))
    n = make(rec)
    seen: list[str] = []

    def on_decision(approval_id: str, action: str, who: str) -> None:
        seen.append(approval_id)
        raise RuntimeError("runtime bug")

    n._on_decision = on_decision  # noqa: SLF001
    assert await n.poll_once(timeout_s=0) is None
    assert seen == ["a1", "a2"]


async def test_409_webhook_conflict_backs_off_and_reports() -> None:
    rec = Recorder()
    rec.on("getUpdates", err(409, "Conflict: can't use getUpdates method while webhook is active"))
    n = make(rec)
    assert await n.poll_once(timeout_s=0) == tg.CONFLICT_PAUSE_S
    status = telegram_status()
    assert status.state == "down"
    assert "webhook" in (status.detail or "")


async def test_429_on_poll_waits_retry_after() -> None:
    rec = Recorder()
    rec.on("getUpdates", err(429, "Too Many Requests: retry after 7", retry_after=7))
    n = make(rec)
    assert await n.poll_once(timeout_s=0) == 7.5


# ---------------------------------------------------------------------------
# mark_decided
# ---------------------------------------------------------------------------


async def test_mark_decided_edits_text_and_removes_buttons() -> None:
    rec = Recorder()
    # Measured in the spike: the edited message still carries the keyboard
    rec.on("editMessageText", lambda body: ok({"message_id": 77, "chat": {"id": CHAT}, "text": body["text"],
                                               "reply_markup": approval_markup("ap_1")}))
    n = make(rec)
    await n.send_approval("ap_1", "Amma wants to send ₹15,000")
    await n.mark_decided("ap_1", "approved", who="Arjun")
    [edit] = rec.bodies("editMessageText")
    assert edit["chat_id"] == CHAT and edit["message_id"] == 77
    assert edit["text"].endswith("Approved by Arjun.")
    assert edit["text"].startswith("Amma wants to send ₹15,000")
    [cleared] = rec.bodies("editMessageReplyMarkup")
    assert cleared == {"chat_id": CHAT, "message_id": 77, "reply_markup": {"inline_keyboard": []}}


async def test_mark_decided_skips_second_edit_when_buttons_already_gone() -> None:
    rec = Recorder()
    rec.on("editMessageText", ok({"message_id": 77, "chat": {"id": CHAT}, "text": "x"}))
    n = make(rec)
    await n.send_approval("ap_1", "base")
    await n.mark_decided("ap_1", "expired")
    assert "No answer in time" in rec.bodies("editMessageText")[0]["text"]
    assert rec.bodies("editMessageReplyMarkup") == []


async def test_mark_decided_uses_tapper_name_and_ignores_unknown_ids() -> None:
    rec = Recorder()
    rec.on("getUpdates", ok([tap_update(1, "decline:ap_1")]))
    n = make(rec)
    await n.send_approval("ap_1", "base")
    n._on_decision = lambda *a: None  # noqa: SLF001
    await n.poll_once(timeout_s=0)
    await n.mark_decided("ap_1", "declined")
    assert "Declined by Arjun" in rec.bodies("editMessageText")[0]["text"]
    before = len(rec.calls)
    await n.mark_decided("never-sent", "approved")
    assert len(rec.calls) == before


async def test_mark_decided_never_raises_on_network_error() -> None:
    rec = Recorder()
    n = make(rec)
    await n.send_approval("ap_1", "base")
    rec.on("editMessageText", httpx.ReadTimeout("slow"))
    rec.on("editMessageReplyMarkup", httpx.ReadTimeout("slow"))
    await n.mark_decided("ap_1", "approved")
    assert telegram_status().state == "down"


# ---------------------------------------------------------------------------
# Failures: never raise, HEALTH shows it, token never leaks
# ---------------------------------------------------------------------------


async def test_network_error_returns_false_and_reports_down(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    rec = Recorder()
    rec.on("sendMessage", httpx.ConnectError(f"cannot reach https://api.telegram.org/bot{TOKEN}/sendMessage"))
    n = make(rec)
    assert await n.send_alert("hello") is False
    assert await n.send_approval("ap_1", "hello") is False
    status = telegram_status()
    assert status.state == "down"
    assert TOKEN not in (status.detail or "") and SECRET_PART not in (status.detail or "")
    assert TOKEN not in caplog.text and SECRET_PART not in caplog.text


async def test_telegram_error_reply_returns_false() -> None:
    rec = Recorder()
    rec.on("sendMessage", err(403, "Forbidden: bot was blocked by the user"))
    n = make(rec)
    assert await n.send_alert("hello") is False
    status = telegram_status()
    assert status.state == "down"
    assert "403" in (status.detail or "")


async def test_short_429_on_send_is_retried_once(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []

    async def fake_sleep(s: float) -> None:
        sleeps.append(s)

    monkeypatch.setattr(tg.asyncio, "sleep", fake_sleep)
    rec = Recorder()
    rec.on("sendMessage", err(429, "Too Many Requests", retry_after=1),
           ok({"message_id": 1, "chat": {"id": CHAT}}))
    n = make(rec)
    assert await n.send_alert("hello") is True
    assert sleeps == [1.0]
    assert len(rec.bodies("sendMessage")) == 2


async def test_long_429_on_send_is_not_waited_for(monkeypatch: pytest.MonkeyPatch) -> None:
    async def no_sleep(s: float) -> None:
        raise AssertionError("a STOP alert must not wait 30 s for Telegram")

    monkeypatch.setattr(tg.asyncio, "sleep", no_sleep)
    rec = Recorder()
    rec.on("sendMessage", err(429, "Too Many Requests", retry_after=30))
    n = make(rec)
    assert await n.send_alert("hello") is False
    assert len(rec.bodies("sendMessage")) == 1


async def test_group_migration_retries_with_new_chat_id() -> None:
    rec = Recorder()
    rec.on("sendMessage", err(400, "Bad Request: group chat was upgraded to a supergroup chat",
                              migrate_to_chat_id=-100555), ok({"message_id": 2, "chat": {"id": -100555}}))
    n = make(rec)
    assert await n.send_alert("hello") is True
    assert [b["chat_id"] for b in rec.bodies("sendMessage")] == [CHAT, -100555]


async def test_httpx_request_log_lines_never_show_the_token(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    rec = Recorder()
    n = make(rec)
    await n.send_alert("hello")
    logging.getLogger("httpx").info("HTTP Request: POST https://api.telegram.org/bot%s/sendMessage", TOKEN)
    assert caplog.records  # something was logged
    assert TOKEN not in caplog.text and SECRET_PART not in caplog.text


def test_redact_hides_token_and_secret_part() -> None:
    text = f"url /bot{TOKEN}/x and {SECRET_PART}"
    out = redact(text, TOKEN)
    assert TOKEN not in out and SECRET_PART not in out
    assert redact("nothing", None) == "nothing"


# ---------------------------------------------------------------------------
# Off states
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("token", "chat"), [
    (None, "4242"), (TOKEN, None), (TOKEN, "not a chat"), ("short", "4242"),
])
async def test_missing_config_means_off_and_sends_return_false(token: str | None, chat: str | None) -> None:
    rec = Recorder()
    n = make(rec, Settings(telegram_bot_token=token, telegram_family_chat_id=chat))
    assert n.enabled is False
    assert await n.send_alert("x") is False
    assert await n.send_approval("ap_1", "x") is False
    await n.mark_decided("ap_1", "approved")
    n.start_polling(lambda *a: None)
    assert not n.polling
    assert rec.calls == []
    status = HEALTH.snapshot(Settings(telegram_bot_token=token, telegram_family_chat_id=chat))["telegram"]
    assert status.state == "off"
    if token:
        assert token not in (status.detail or "")
    await n.stop()


def test_parse_helpers() -> None:
    assert parse_chat_id("4242") == 4242
    assert parse_chat_id("-1001234567890") == -1001234567890
    assert parse_chat_id("@family_chat") == "@family_chat"
    assert parse_chat_id("hello there") is None
    assert parse_chat_id(None) is None
    assert parse_callback_data("approve:ap_1") == ("approve", "ap_1")
    assert parse_callback_data("decline:ap-2") == ("decline", "ap-2")
    assert parse_callback_data("pay:ap_1") is None
    assert parse_callback_data(None) is None


# ---------------------------------------------------------------------------
# FakeTelegram + factory
# ---------------------------------------------------------------------------


async def test_fake_records_messages() -> None:
    fake = FakeTelegram()
    assert isinstance(fake, Notifier)
    assert await fake.send_alert("alert text") is True
    assert await fake.send_approval("ap_1", "approval text") is True
    assert fake.sent == [
        {"kind": "alert", "text": "alert text", "approval_id": None, "has_keyboard": False},
        {"kind": "approval", "text": "approval text", "approval_id": "ap_1", "has_keyboard": True},
    ]
    await fake.mark_decided("ap_1", "declined")
    assert fake.decided == {"ap_1": "declined"}


async def test_fake_failure_and_off_modes() -> None:
    fake = FakeTelegram()
    fake.fail = True
    assert await fake.send_alert("x") is False
    off = FakeTelegram(enabled=False)
    assert off.enabled is False
    assert await off.send_approval("ap_1", "x") is False
    assert fake.sent == [] and off.sent == []


def test_fake_tap_sync_callback() -> None:
    fake = FakeTelegram()
    got: list[Any] = []
    fake.start_polling(lambda a, act, who: got.append((a, act, who)))
    assert fake.tap("ap_1", "approve") is None
    assert got == [("ap_1", "approve", "Arjun")]


def test_fake_tap_async_callback_outside_a_loop() -> None:
    fake = FakeTelegram()
    got: list[str] = []

    async def cb(a: str, act: str, who: str) -> None:
        got.append(act)

    fake.start_polling(cb)
    fake.tap("ap_1", "decline")
    assert got == ["decline"]


async def test_fake_tap_async_callback_inside_a_loop() -> None:
    fake = FakeTelegram()
    got: list[str] = []

    async def cb(a: str, act: str, who: str) -> None:
        got.append(act)

    fake.start_polling(cb)
    task = fake.tap("ap_1", "approve")
    assert task is not None
    await task
    await fake.atap("ap_1", "decline")
    assert got == ["approve", "decline"]


def test_fake_tap_without_polling_is_an_error() -> None:
    with pytest.raises(RuntimeError):
        FakeTelegram().tap("ap_1", "approve")


def test_make_notifier_uses_the_fake_offline() -> None:
    assert isinstance(make_notifier(get_settings()), FakeTelegram)  # conftest: SAHAY_FAKE_ALL=1
    real = make_notifier(SETTINGS)
    assert isinstance(real, TelegramNotifier) and real.enabled
