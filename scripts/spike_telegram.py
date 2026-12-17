"""Gate 0 reality check: Telegram family alerts + Approve/Decline by long polling.

BUILD_GUIDE step 0.7. Raw HTTPS calls to the Telegram Bot API with httpx (no SDK).
Run from the repo root, after filling in .env:

    uv run --project backend python scripts/spike_telegram.py
    uv run --project backend python scripts/spike_telegram.py --wait 300
    uv run --project backend python scripts/spike_telegram.py --help

Env: TELEGRAM_BOT_TOKEN (required), TELEGRAM_FAMILY_CHAT_ID (optional; check 3 prints it).

Last line: RESULT: PASS only after a real Approve/Decline tap came back (the Gate 0 question).
RESULT: INCOMPLETE (...) means nothing failed, but the button round trip was not tested yet
(no family chat id, nobody has messaged the bot, or Telegram asked us to wait). Usually the
token was already confirmed; if Telegram asked us to wait on the very first call, the token
was not checked yet, and the text in brackets says so. Exit code 0.
RESULT: FAIL (n failed) means something really failed: exit code 1.

The bot token is part of every request URL, so this script never prints URLs, passes every
printed line through redact() (which also hides any cut-off piece of 8 or more characters of
the token), and turns off httpx's request logging. A token shorter than 16 characters is
treated as a placeholder and rejected before any request is sent.
Do not run it while the Sahay backend is polling the same bot (Telegram answers 409 Conflict).
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

import httpx
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]
ENV_FILE = REPO_ROOT / ".env"

API_BASE = "https://api.telegram.org"
CONNECT_TIMEOUT_S = 10.0  # connect / write / pool, and read for normal calls
POLL_TIMEOUT_S = 30  # long-poll length per getUpdates (Telegram's server caps it at 50)
POLL_READ_MARGIN_S = 15  # the HTTP read timeout must be longer than the long poll
MAX_AUTO_WAIT_S = 15  # on 429, wait and retry once only if Telegram asks for <= this
RETRY_PAUSE_S = 3  # pause before polling again after a network error / 5xx (429: retry_after)
MIN_REDACT_LEN = 8  # any piece of the token this long is hidden; shorter ones would garble text
MIN_TOKEN_LEN = 16  # a shorter bot token is a placeholder (real ones are about 45 characters)
ALLOWED_UPDATES = ["callback_query", "message"]
DEFAULT_WAIT_S = 120
MAX_WAIT_S = 3600

TAG = "spike1"
STOP_ALERT_TEXT = "Sahay test: Amma did the right thing by stopping. She's safe. Please call her."
APPROVAL_TEXT = (
    "Sahay test (no real money moves).\n"
    "Amma wants to send Rs 15,000 (TEST) to a new payee xxxxxx3210.\n"
    "Why you are asked: this payee is new and the amount is much bigger than she usually sends.\n"
    "Please tap Approve or Decline."
)
ANSWER_TEXT = "Got it"

PASS, FAIL, WARN, INFO = "PASS", "FAIL", "WARN", "INFO"
DETAIL_INDENT = " " * 11


# --------------------------------------------------------------------------------------------
# Small pure helpers (no network, no clock): easy to check offline.
# --------------------------------------------------------------------------------------------


def mask(secret: str | None) -> str:
    """Show only the first 4 characters of a secret."""
    if not secret:
        return "(not set)"
    if len(secret) < 8:
        return "***"
    return secret[:4] + "..."


def secret_forms(secret: str) -> list[str]:
    """Every way a whole secret can show up in printed text: as typed, repr-escaped (as in an
    exception's repr) and URL-encoded (as in a request URL). redact() hides every piece of
    MIN_REDACT_LEN or more characters of each form, so cut-off beginnings, endings and
    middles (and the part of a bot token after ':') are hidden too."""
    forms = {secret, repr(secret)[1:-1], quote(secret, safe=""), quote(secret, safe=":")}
    return sorted((f for f in forms if len(f) >= MIN_REDACT_LEN), key=len, reverse=True)


def secret_spans(text: str, form: str) -> list[tuple[int, int]]:
    """(start, end) of every stretch of text that is a piece of form at least MIN_REDACT_LEN
    characters long (each start is extended as far as the match goes)."""
    spans: list[tuple[int, int]] = []
    for start in range(len(text) - MIN_REDACT_LEN + 1):
        end = start + MIN_REDACT_LEN
        if text[start:end] not in form:
            continue
        while end < len(text) and text[start:end + 1] in form:
            end += 1
        spans.append((start, end))
    return spans


def redact(text: str, secrets: list[str]) -> str:
    """Hide every secret in text before it is printed: the whole secret becomes mask(secret),
    and any other piece of 8 or more characters of it (see secret_forms) becomes '***'.
    Pieces shorter than 8 characters are left alone so a short value cannot garble every word.
    Call this BEFORE cutting text short, so a cut never splits a secret out of view."""
    out = str(text)
    spans: list[tuple[int, int]] = []
    for secret in secrets:
        if secret:
            for form in secret_forms(secret):
                spans.extend(secret_spans(out, form))
    if not spans:
        return out
    merged: list[list[int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    pieces: list[str] = []
    pos = 0
    for start, end in merged:
        piece = out[start:end]
        pieces.append(out[pos:start])
        pieces.append(mask(piece) if piece in secrets else "***")
        pos = end
    pieces.append(out[pos:])
    return "".join(pieces)


def key_is_printable(key: str) -> bool:
    """Only visible ASCII characters (no spaces, tabs, zero-width or other invisible ones)."""
    return re.fullmatch(r"[\x21-\x7e]+", key) is not None


def first_bad_char(key: str) -> int | None:
    """1-based position of the first character outside visible ASCII (None if there is none)."""
    for pos, char in enumerate(key, start=1):
        if not "\x21" <= char <= "\x7e":
            return pos
    return None


def key_problem(token: str) -> tuple[str, str] | None:
    """(short reason, what to do) if the bot token cannot be a real one; None if it may be.
    Checked before any request is sent. (The chat id is not a secret and has no length rule.)"""
    bad = first_bad_char(token)
    if bad is not None:
        return (
            "the key contains invisible characters: copy it again",
            f"TELEGRAM_BOT_TOKEN in .env has a space or an invisible character (character {bad} "
            f"of {len(token)}). Copy the token again from @BotFather (/mybots > your bot > API "
            "Token) and paste it with nothing around it.",
        )
    if len(token) < MIN_TOKEN_LEN:
        return (
            "the key looks like a placeholder, not a real key",
            f"TELEGRAM_BOT_TOKEN in .env is only {len(token)} characters long. A real token from "
            "@BotFather is about 45 characters and looks like 123456789:AAH... Copy it from "
            "@BotFather (/mybots > your bot > API Token) into .env. Nothing was sent to Telegram.",
        )
    return None


def clean_env(raw: str | None) -> str | None:
    """Blank or whitespace-only env values count as 'not set'."""
    if raw is None:
        return None
    value = raw.strip()
    return value or None


def token_looks_valid(token: str) -> bool:
    """BotFather tokens look like 123456789:AAH... (digits, colon, 30+ url-safe characters)."""
    return re.fullmatch(r"\d{5,}:[A-Za-z0-9_-]{30,}", token) is not None


def parse_chat_id(raw: str | None) -> int | str | None:
    """'123456789' or '-1001234567890' -> int; '@channelname' -> str; anything else -> None."""
    value = clean_env(raw)
    if value is None:
        return None
    if re.fullmatch(r"-?\d{1,20}", value):
        return int(value)
    if re.fullmatch(r"@[A-Za-z][A-Za-z0-9_]{4,}", value):
        return value
    return None


def parse_retry_after(body: dict[str, Any], header: str | None) -> int | None:
    """Seconds to wait after a 429: body.parameters.retry_after first, then the HTTP header."""
    params = body.get("parameters")
    if isinstance(params, dict) and isinstance(params.get("retry_after"), int | float):
        return int(params["retry_after"])
    if header:
        try:
            return int(float(header))
        except ValueError:
            return None
    return None


def explain_error(status: int | None, description: str, retry_after: int | None = None) -> str:
    """Turn a Telegram error into one plain-English sentence with what to do next."""
    said = (description or "").strip()
    low = said.lower()
    if status == 401:
        return (
            "Telegram rejected the bot token (401 Unauthorized). Copy the token again from "
            "@BotFather (/mybots > your bot > API Token) into TELEGRAM_BOT_TOKEN in .env."
        )
    if status == 404:
        return (
            "Telegram answered 'Not Found' (404): the bot token is malformed. It should look like "
            "123456789:AAH... with no spaces or quotes. Copy it again from @BotFather."
        )
    if status == 402:
        return (
            "HTTP 402 (payment required). The Telegram Bot API is free, so this is unexpected: "
            "check that no proxy or firewall is answering instead of Telegram."
        )
    if status == 403:
        if "blocked" in low:
            return (
                "The family member has blocked the bot (403). Ask them to open the bot in "
                "Telegram and tap Restart (or Unblock), then rerun."
            )
        if "initiate" in low:
            return (
                "The bot cannot write first (403). The family member must open the bot in "
                "Telegram and press Start (or send any message), then rerun."
            )
        if "kicked" in low or "not a member" in low:
            return "The bot is no longer in that group (403). Add it to the group again, then rerun."
        return f'Telegram refused the request (403 Forbidden). Telegram said: "{said}"'
    if status == 409:
        if "webhook" in low:
            return (
                "409 Conflict: a webhook is set for this bot, so long polling (getUpdates) cannot "
                "work. Rerun with --delete-webhook."
            )
        return (
            "409 Conflict: another program is already long-polling this bot (stop the Sahay "
            f'backend), then rerun. Telegram said: "{said}"'
        )
    if status == 429:
        wait = f"{retry_after} s" if retry_after is not None else "a little while"
        return f"Telegram rate limit (429 Too Many Requests): retry-after = {wait}. Wait, then rerun."
    if status == 400:
        if "chat not found" in low:
            return (
                "Telegram does not know this chat (400 chat not found). The family member must "
                "open the bot and send it a message (e.g. /start) first; then copy the chat id "
                "that check 3 prints into TELEGRAM_FAMILY_CHAT_ID in .env."
            )
        if "not modified" in low:
            return "Nothing to change: the message already looks like that (400, harmless)."
        if "query is too old" in low or "query id is invalid" in low:
            return (
                "The tap was answered too late or its id was invalid (400). The phone may have "
                "shown a spinner for a few seconds."
            )
        if "message to edit not found" in low:
            return "The test message was deleted before it could be edited (400)."
        return f'Telegram refused the request (400 Bad Request). Telegram said: "{said}"'
    if status is not None and status >= 500:
        return f"Telegram server problem (HTTP {status}). Try again in a minute."
    return f'Telegram error (HTTP {status}). Telegram said: "{said}"'


def safe_host(url: str) -> str:
    """Only the host of a webhook URL (its path may contain a secret)."""
    try:
        return urlsplit(url).hostname or "(unknown host)"
    except ValueError:
        return "(unreadable URL)"


def describe_chat(chat: dict[str, Any]) -> str:
    """'Arjun Reddy (@arjun)' for people, the title for groups."""
    name = chat.get("title") or " ".join(
        part for part in (chat.get("first_name"), chat.get("last_name")) if part
    )
    username = chat.get("username")
    if name and username:
        return f"{name} (@{username})"
    return name or (f"@{username}" if username else "(no name)")


def chat_of_update(update: dict[str, Any]) -> dict[str, Any] | None:
    """The chat an update belongs to, whatever kind of update it is."""
    for key in ("message", "edited_message", "channel_post", "edited_channel_post",
                "my_chat_member", "chat_member"):
        part = update.get(key)
        if isinstance(part, dict) and isinstance(part.get("chat"), dict):
            return part["chat"]
    cq = update.get("callback_query")
    if isinstance(cq, dict) and isinstance(cq.get("message"), dict):
        chat = cq["message"].get("chat")
        if isinstance(chat, dict):
            return chat
    return None


def distinct_chats(updates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every distinct chat seen, first-seen order: [{id, name, type}]."""
    seen: dict[Any, dict[str, Any]] = {}
    for update in updates:
        chat = chat_of_update(update)
        if not chat or "id" not in chat or chat["id"] in seen:
            continue
        seen[chat["id"]] = {
            "id": chat["id"],
            "name": describe_chat(chat),
            "type": chat.get("type", "unknown"),
        }
    return list(seen.values())


def highest_update_id(updates: list[dict[str, Any]]) -> int | None:
    ids = [u["update_id"] for u in updates if isinstance(u.get("update_id"), int)]
    return max(ids) if ids else None


def approval_markup(tag: str = TAG) -> dict[str, Any]:
    return {
        "inline_keyboard": [
            [
                {"text": "Approve", "callback_data": f"approve:{tag}"},
                {"text": "Decline", "callback_data": f"decline:{tag}"},
            ]
        ]
    }


def classify_update(
    update: dict[str, Any], message_id: int, chat_id: int, tag: str = TAG
) -> tuple[str, dict[str, Any] | None]:
    """('tap', info) for a button tap on OUR test message, ('stale_tap', info) for any other
    button tap, ('message', chat) for a text message, ('other', None) for anything else."""
    cq = update.get("callback_query")
    if not isinstance(cq, dict):
        chat = chat_of_update(update)
        return ("message", chat) if chat else ("other", None)
    data = cq.get("data") or ""
    action = data.partition(":")[0]
    msg = cq.get("message") if isinstance(cq.get("message"), dict) else {}
    user = cq.get("from") or {}
    info = {
        "action": action,
        "data": data,
        "callback_id": cq.get("id"),
        "who": user.get("first_name") or user.get("username") or "someone",
        "user_id": user.get("id"),
        "inline_message_id": cq.get("inline_message_id"),
        "via_inline": False,
    }
    ours = data.endswith(f":{tag}") and action in ("approve", "decline")
    if ours and msg.get("message_id") == message_id and (msg.get("chat") or {}).get("id") == chat_id:
        return "tap", info
    if ours and not msg and cq.get("inline_message_id"):
        # Bot API 10.5: with callback_query_mode "inline" the tap has no message, only this id.
        info["via_inline"] = True
        return "tap", info
    return "stale_tap", info


def decision_text(original: str, action: str, who: str) -> str:
    verb = "Approved" if action == "approve" else "Declined"
    return f"{original}\n\n{verb} by {who}. (Test finished; the buttons are gone.)"


def buttons_removed(edited: Any) -> bool | None:
    """True if the Message returned by an edit has no inline keyboard; None if unknown."""
    if not isinstance(edited, dict):
        return None
    markup = edited.get("reply_markup")
    return not markup or not markup.get("inline_keyboard")


def format_line(num: str, status: str, text: str, ms: float | None = None) -> str:
    line = f"{num:>3}. {status}  {text}"
    if ms is not None:
        line += f"  [{ms:.0f} ms]"
    return line


DEFAULT_TODO = "the Approve/Decline button round trip was not tested: fix the notes above and rerun"


def result_line(n_failed: int, *, gate_tested: bool, todo: str | None = None) -> str:
    """PASS only if a real button tap came back (the Gate 0 question was exercised)."""
    if n_failed:
        return f"RESULT: FAIL ({n_failed} failed)"
    if not gate_tested:
        return f"RESULT: INCOMPLETE ({todo or DEFAULT_TODO})"
    return "RESULT: PASS"


def wait_words(retry_after: int | None) -> str:
    return f"{retry_after} s" if retry_after is not None else "a few minutes"


def rate_limit_todo(retry_after: int | None) -> str:
    return f"Telegram asked this bot to slow down: wait {wait_words(retry_after)}, then rerun"


# --------------------------------------------------------------------------------------------
# Reporting and the HTTP wrapper
# --------------------------------------------------------------------------------------------


class Report:
    """Prints every line through redact(), counts FAILs, and remembers whether the Gate 0
    question (a real Approve/Decline tap coming back) was exercised."""

    def __init__(self, secrets: list[str]) -> None:
        self.secrets = [s for s in secrets if s]
        self.failed = 0
        self.gate_tested = False
        self.todo: str | None = None  # what to do so the next run tests the buttons

    def not_tested(self, todo: str) -> None:
        """Record why the button round trip was not tested (the first reason wins)."""
        if self.todo is None:
            self.todo = todo

    def say(self, text: str = "") -> None:
        print(redact(text, self.secrets), flush=True)

    def check(self, num: str, status: str, text: str, ms: float | None = None) -> None:
        if status == FAIL:
            self.failed += 1
        self.say(format_line(num, status, text, ms))

    def detail(self, text: str) -> None:
        self.say(DETAIL_INDENT + text)

    def finish(self) -> int:
        self.say()
        self.say(result_line(self.failed, gate_tested=self.gate_tested, todo=self.todo))
        return 1 if self.failed else 0


@dataclass
class Reply:
    ok: bool
    result: Any = None
    status: int | None = None
    description: str = ""
    ms: float = 0.0
    problem: str = ""  # plain-English reason when ok is False
    network: bool = False  # timeout or connection problem (no answer from Telegram)
    retry_after: int | None = None  # seconds Telegram asked us to wait (429 flood control)


def report_failed_call(
    report: Report, num: str, what: str, reply: Reply, fallback: str = "",
    rate_limit_todo_text: str | None = None,
) -> None:
    """A call that did not work. A 429 only means 'wait': WARN, and the run ends INCOMPLETE
    (not tested yet) unless something else really failed. Anything else is a FAIL.
    rate_limit_todo_text replaces the default 'wait, then rerun' advice for a 429."""
    if reply.status == 429:
        report.check(num, WARN, f"{what}: Telegram asked us to wait (rate limit)", reply.ms)
        report.not_tested(rate_limit_todo_text or rate_limit_todo(reply.retry_after))
    else:
        report.check(num, FAIL, what, reply.ms)
    report.detail(reply.problem or fallback)


class Bot:
    def __init__(self, token: str, client: httpx.Client, report: Report) -> None:
        self._token = token
        self._client = client
        self._report = report

    def call(
        self, method: str, params: dict[str, Any] | None = None, *,
        read_timeout: float = CONNECT_TIMEOUT_S, auto_retry: bool = True,
    ) -> Reply:
        url = f"{API_BASE}/bot{self._token}/{method}"  # contains the token: never print it
        timeout = httpx.Timeout(CONNECT_TIMEOUT_S, read=read_timeout)
        reply = Reply(ok=False)
        for attempt in (1, 2):
            started = time.perf_counter()
            try:
                response = self._client.post(url, json=params or {}, timeout=timeout)
            except httpx.TimeoutException:
                return Reply(
                    ok=False, network=True, ms=(time.perf_counter() - started) * 1000,
                    problem=(f"Telegram did not answer within {read_timeout:.0f} s (timeout). "
                             "Check the internet connection and try again."),
                )
            except httpx.HTTPError as exc:
                return Reply(
                    ok=False, network=True, ms=(time.perf_counter() - started) * 1000,
                    problem=(f"Could not reach api.telegram.org ({type(exc).__name__}: "
                             f"{redact(str(exc), [self._token])}). Check the internet "
                             "connection, VPN or firewall."),
                )
            ms = (time.perf_counter() - started) * 1000
            try:
                body = response.json()
            except ValueError:
                body = None
            if not isinstance(body, dict):
                body = {"ok": False, "description": f"not a JSON answer (HTTP {response.status_code})"}
            if body.get("ok") and response.status_code == 200:
                return Reply(ok=True, result=body.get("result"), status=200, ms=ms)
            retry_after = parse_retry_after(body, response.headers.get("retry-after"))
            description = str(body.get("description") or "")
            reply = Reply(
                ok=False, status=response.status_code, description=description, ms=ms,
                problem=explain_error(response.status_code, description, retry_after),
                retry_after=retry_after if response.status_code == 429 else None,
            )
            if (response.status_code == 429 and auto_retry and attempt == 1
                    and retry_after is not None and retry_after <= MAX_AUTO_WAIT_S):
                self._report.detail(
                    f"Telegram asked us to slow down (429, retry-after {retry_after} s): "
                    "waiting, then trying once more"
                )
                time.sleep(retry_after + 0.5)
                continue
            return reply
        return reply


# --------------------------------------------------------------------------------------------
# The checks
# --------------------------------------------------------------------------------------------


def check_bot(bot: Bot, report: Report) -> str | None:
    """1. getMe. Returns the bot username ('' if it has none) or None if the token fails."""
    reply = bot.call("getMe")
    if not reply.ok or not isinstance(reply.result, dict):
        report_failed_call(
            report, "1", "Bot token check (getMe) failed", reply, "Telegram returned no bot details.",
            rate_limit_todo_text=(
                "Telegram asked us to slow down before the bot token could be checked (the token "
                f"is NOT confirmed yet): wait {wait_words(reply.retry_after)}, then rerun"
            ),
        )
        if reply.status == 429:
            report.detail("So the bot token itself has not been checked yet.")
        return None
    username = reply.result.get("username") or ""
    if username:
        report.check("1", PASS, f"Bot token works: the bot is @{username}", reply.ms)
        report.detail(f"Family testers open it here: https://t.me/{username}")
    else:
        report.check("1", PASS, f"Bot token works (bot id {reply.result.get('id')})", reply.ms)
    return username


def check_webhook(bot: Bot, report: Report, delete: bool) -> bool:
    """2. getWebhookInfo; deleteWebhook only with --delete-webhook. Returns False when the run
    must stop here: we tried to delete the webhook and could not, so getUpdates (check 3)
    would only fail with 409 Conflict for the same reason."""
    reply = bot.call("getWebhookInfo")
    if not reply.ok or not isinstance(reply.result, dict):
        report.check("2", WARN, "Could not read the webhook setting (getWebhookInfo)", reply.ms)
        report.detail(reply.problem)
        return True
    info = reply.result
    pending = info.get("pending_update_count")
    if not info.get("url"):
        report.check("2", PASS, "No webhook is set, so long polling can work", reply.ms)
        if pending is not None:
            report.detail(f"Updates waiting on Telegram's side: {pending}")
        return True
    report.check(
        "2", WARN,
        f"A webhook is set (to {safe_host(info['url'])}): long polling cannot work while it is",
        reply.ms,
    )
    if info.get("last_error_message"):
        report.detail(f"Last webhook error reported by Telegram: {info['last_error_message']}")
    if not delete:
        report.detail("Rerun with --delete-webhook to remove it (waiting messages are kept).")
        return True  # check 3 then shows the 409 Conflict with the same advice
    deleted = bot.call("deleteWebhook", {"drop_pending_updates": False})
    if deleted.ok:
        report.check("2b", PASS, "Webhook deleted (waiting messages kept)", deleted.ms)
        return True
    # A 429 only means 'wait' (WARN, INCOMPLETE); anything else is a FAIL. Either way, stop:
    # polling while the webhook is still set would just add a second, misleading 409 FAIL.
    report_failed_call(
        report, "2b", "Could not delete the webhook", deleted, "Telegram gave no reason.",
        rate_limit_todo_text=(
            "Telegram asked this bot to slow down before the webhook could be deleted: wait "
            f"{wait_words(deleted.retry_after)}, then rerun with --delete-webhook"
        ),
    )
    report.detail("Stopping here: long polling cannot work while the webhook is still set.")
    return False


def check_chats(bot: Bot, report: Report, username: str) -> tuple[bool, int | None, list[dict]]:
    """3. getUpdates (timeout 0, no offset). Lists chats; does NOT confirm the updates."""
    reply = bot.call("getUpdates", {"timeout": 0, "allowed_updates": ALLOWED_UPDATES})
    if not reply.ok or not isinstance(reply.result, list):
        report_failed_call(report, "3", "Reading the bot's messages (getUpdates) failed", reply,
                           "Telegram returned no list of updates.")
        return False, None, []
    updates = reply.result
    chats = distinct_chats(updates)
    link = f"https://t.me/{username}" if username else "the bot"
    if not chats:
        report.check("3", INFO, "getUpdates works, but no one has messaged the bot yet", reply.ms)
        report.detail(
            f"Each family tester must open {link} and send it any message (e.g. /start) first, "
            "then rerun this script."
        )
        report.detail(
            "(Telegram keeps waiting messages for 24 h only, and if the Sahay backend ran since, "
            "it may already have read them.)"
        )
        return True, highest_update_id(updates), chats
    report.check(
        "3", PASS, f"getUpdates works: {len(chats)} chat(s) have messaged the bot", reply.ms
    )
    for chat in chats:
        report.detail(f"- chat id {chat['id']}   {chat['name']}   ({chat['type']} chat)")
    report.detail("-> copy the right chat id into TELEGRAM_FAMILY_CHAT_ID in .env")
    if len(updates) >= 100:
        report.detail("(Telegram returned its maximum of 100 waiting updates; some chats may be missing.)")
    return True, highest_update_id(updates), chats


def send_stop_alert(bot: Bot, report: Report, chat_id: int | str) -> bool:
    """5. Plain-text STOP-style alert: no buttons, no amount."""
    reply = bot.call("sendMessage", {"chat_id": chat_id, "text": STOP_ALERT_TEXT})
    if not reply.ok:
        report_failed_call(report, "5", "Could not send the STOP-style family alert", reply)
        return False
    msg_id = reply.result.get("message_id") if isinstance(reply.result, dict) else None
    report.check(
        "5", PASS, f"STOP-style family alert sent (plain text, no amount, no buttons; message id {msg_id})",
        reply.ms,
    )
    report.detail(f'The family phone should now show: "{STOP_ALERT_TEXT}"')
    return True


def retry_pause(reply: Reply) -> float | None:
    """Seconds to wait before polling again after a failed getUpdates; None = do not retry.
    A 429 waits at least as long as Telegram's retry_after (polling sooner only prolongs
    the flood control); a network error or 5xx waits RETRY_PAUSE_S."""
    if reply.status == 429:
        return max(RETRY_PAUSE_S, (reply.retry_after or 0) + 0.5)
    if reply.network or (reply.status or 0) >= 500:
        return RETRY_PAUSE_S
    return None


@dataclass
class Waited:
    tap: dict | None  # info about the tap on our message, or None
    offset: int | None  # next getUpdates offset
    tap_at: float | None  # monotonic time the tap arrived
    reason: str  # "tap" | "timeout" | "interrupted" | "error" | "unreachable"
    error: Reply | None = None  # the failed call ("error"/"unreachable"; a late blip on "timeout")
    polls_ok: int = 0  # long polls that Telegram answered during the wait


def wait_ended(
    offset: int | None, last_failure: Reply | None, polls_ok: int,
    failed_for_s: float = 0.0, wait_s: float = 0.0, fails_in_row: int = 1,
) -> Waited:
    """The wait ran out without our tap. If the most recent poll failed, say why instead of
    'no tap': a 429 is 'error' (WARN, INCOMPLETE). A network error or 5xx is 'unreachable'
    only if Telegram never answered a poll, or the failure came back when we retried
    (fails_in_row >= 2), or the failures lasted at least half the wait (failed_for_s =
    seconds since the current run of failures began). A single failed poll at the end of an
    otherwise working wait (too late to retry) is still 'timeout': nobody tapped while
    polling worked. That blip is kept in .error so it can be mentioned."""
    if last_failure is None:
        return Waited(None, offset, None, "timeout", polls_ok=polls_ok)
    if last_failure.status == 429:
        return Waited(None, offset, None, "error", last_failure, polls_ok)
    if polls_ok == 0 or fails_in_row >= 2 or failed_for_s >= wait_s / 2:
        return Waited(None, offset, None, "unreachable", last_failure, polls_ok)
    return Waited(None, offset, None, "timeout", last_failure, polls_ok)


def wait_for_tap(
    bot: Bot, report: Report, message_id: int, chat_id: int, offset: int | None, wait_s: int
) -> Waited:
    """Long-poll getUpdates until our button is tapped (or the wait runs out / fails).
    Never waits past the --wait deadline: a 429 is waited out here, not by Bot.call."""
    deadline = time.monotonic() + wait_s
    tap: dict | None = None
    tap_at: float | None = None
    last_note: float | None = None
    last_failure: Reply | None = None  # the most recent poll, if it failed
    failing_since: float | None = None  # when the current run of failed polls began
    fails_in_row = 0  # failed polls since the last good one
    polls_ok = 0

    def ended() -> Waited:
        failed_for = 0.0 if failing_since is None else time.monotonic() - failing_since
        return wait_ended(offset, last_failure, polls_ok, failed_for, wait_s, fails_in_row)

    try:
        while tap is None:
            now = time.monotonic()
            remaining = deadline - now
            if remaining <= 0:
                return ended()
            poll = max(1, min(POLL_TIMEOUT_S, int(remaining)))
            if last_note is None or now - last_note >= 10:  # at most one progress line per 10 s
                report.detail(f"waiting for a tap... {int(remaining)} s left")
                last_note = now
            params: dict[str, Any] = {"timeout": poll, "allowed_updates": ALLOWED_UPDATES}
            if offset is not None:
                params["offset"] = offset
            # auto_retry=False: Bot.call's own 429 retry would sleep without looking at the
            # deadline; this loop sleeps only if a poll still fits before the deadline.
            reply = bot.call("getUpdates", params, read_timeout=poll + POLL_READ_MARGIN_S,
                             auto_retry=False)
            if not reply.ok:
                pause = retry_pause(reply)
                if pause is None:  # e.g. 409 Conflict or 401: polling again will not help
                    return Waited(None, offset, None, "error", reply, polls_ok)
                last_failure = reply
                fails_in_row += 1
                if failing_since is None:
                    failing_since = now  # when the first failed poll of this run was sent
                if pause >= deadline - time.monotonic():
                    # Not enough time left to wait as asked and still poll once more.
                    return ended()
                if reply.status == 429:
                    report.detail(f"Telegram asked us to slow down (429): waiting {pause:.0f} s, "
                                  "then checking for the tap again.")
                else:
                    report.detail(f"problem while waiting: {reply.problem} Retrying in {pause:.0f} s.")
                time.sleep(pause)
                continue
            last_failure = None
            failing_since = None
            fails_in_row = 0
            polls_ok += 1
            for update in reply.result if isinstance(reply.result, list) else []:
                if isinstance(update.get("update_id"), int):
                    offset = max(offset or 0, update["update_id"] + 1)  # recalculated every time
                kind, info = classify_update(update, message_id, chat_id)
                if kind == "tap" and tap is None:
                    tap, tap_at = info, time.monotonic()
                elif kind in ("tap", "stale_tap") and info and info.get("callback_id"):
                    # Always answer a tap, or that phone shows a spinner. Old taps may be too old.
                    bot.call("answerCallbackQuery",
                             {"callback_query_id": info["callback_id"],
                              "text": "This test button has expired."}, auto_retry=False)
                    report.detail("(ignored an old button tap from an earlier test)")
                elif kind == "message" and info:
                    report.detail(
                        f"(a message arrived from chat id {info.get('id')} "
                        f"{describe_chat(info)}; not needed for this test)"
                    )
    except KeyboardInterrupt:
        return Waited(tap, offset, tap_at, "tap" if tap else "interrupted")
    return Waited(tap, offset, tap_at, "tap")


def run_approval(
    bot: Bot, report: Report, chat_id: int | str, offset: int | None, wait_s: int
) -> None:
    """6. Approve/Decline round trip."""
    sent = bot.call("sendMessage", {
        "chat_id": chat_id, "text": APPROVAL_TEXT, "reply_markup": approval_markup(),
    })
    if not sent.ok or not isinstance(sent.result, dict):
        report_failed_call(report, "6a", "Could not send the Approve/Decline test message", sent,
                           "Telegram returned no message.")
        return
    sent_at = time.monotonic()
    message_id = sent.result.get("message_id")
    real_chat_id = (sent.result.get("chat") or {}).get("id", chat_id)
    report.check("6a", PASS, f"Approve/Decline test message sent (message id {message_id})", sent.ms)
    report.detail("NOW: on the family phone, open Telegram and tap Approve or Decline on the")
    report.detail(f'"Sahay test" message. Waiting up to {wait_s} s (change with --wait).')

    waited = wait_for_tap(bot, report, message_id, real_chat_id, offset, wait_s)
    tap, offset, tap_at, reason = waited.tap, waited.offset, waited.tap_at, waited.reason

    if tap is None:
        if reason == "timeout":
            report.check("6b", FAIL, f"no tap within {wait_s} s")
            report.detail("Tap a button sooner next time, or rerun with --wait 300.")
            if waited.error is not None:
                report.detail(
                    "(The very last check could not reach Telegram, but Telegram answered "
                    f"{waited.polls_ok} earlier check(s) during the wait, so a tap could have "
                    "arrived: this was a slow tap, not a connection problem.)"
                )
        elif reason == "interrupted":
            report.check("6b", FAIL, "Stopped with Ctrl+C before a tap arrived")
        elif reason == "unreachable":
            lost = ("Lost the connection to Telegram" if waited.polls_ok
                    else "Could not reach Telegram at any point")
            report.check("6b", FAIL, f"{lost} while waiting for the tap (so no tap could arrive)")
            report.detail((waited.error.problem if waited.error else "") or "Telegram gave no answer.")
            report.detail("This is a connection problem, not a slow tap: fix the internet, VPN or "
                          "firewall (or wait if Telegram is down), then rerun.")
        else:
            report_failed_call(report, "6b", "Waiting for the tap failed",
                               waited.error or Reply(ok=False), "Telegram gave no reason.")
        # Cleanup after the wait. It never waits on a 429 (auto_retry=False), so the script does
        # not run past --wait, and it is skipped if the wait itself ended on a 429 (Telegram
        # already said "slow down"; the buttons then simply stay on the test message).
        rate_limited = reason == "error" and waited.error is not None and waited.error.status == 429
        if rate_limited:
            report.detail("Left the buttons on the unanswered test message (Telegram asked us to "
                          "slow down); tapping them later does nothing.")
        else:
            expired = bot.call("editMessageText", {
                "chat_id": real_chat_id, "message_id": message_id,
                "text": APPROVAL_TEXT + "\n\n(Test ended without a tap. These buttons no longer work.)",
            }, auto_retry=False)
            if expired.ok:
                report.detail("Removed the buttons from the unanswered test message.")
        if reason in ("timeout", "interrupted"):  # after an error (e.g. 409) do not poll again
            confirm_offset(bot, report, offset, auto_retry=False)
        return

    received_s = (tap_at or sent_at) - sent_at
    button = "Approve" if tap["action"] == "approve" else "Decline"
    report.check(
        "6b", PASS,
        f"{button} tapped by {tap['who']} (Telegram user id {tap['user_id']}); "
        f"tap arrived {received_s:.1f} s after the message was sent",
    )
    report.gate_tested = True  # the Gate 0 question ("do the Telegram buttons work?") was exercised
    if tap["via_inline"]:
        report.detail(
            "Note: the tap carried inline_message_id instead of the message (Bot API 10.5 "
            "callback_query_mode 'inline'). The backend must handle this too."
        )

    answered = bot.call("answerCallbackQuery", {"callback_query_id": tap["callback_id"], "text": ANSWER_TEXT})
    if answered.ok:
        report.check("6c", PASS, f'Answered the tap: the phone shows "{ANSWER_TEXT}" and stops spinning', answered.ms)
    else:
        report.check("6c", WARN, "Could not answer the tap (answerCallbackQuery)", answered.ms)
        report.detail(answered.problem)

    target = ({"inline_message_id": tap["inline_message_id"]} if tap["via_inline"]
              else {"chat_id": real_chat_id, "message_id": message_id})
    edited = bot.call("editMessageText", {**target, "text": decision_text(APPROVAL_TEXT, tap["action"], tap["who"])})
    removed = buttons_removed(edited.result) if edited.ok else False
    edit_ms = edited.ms
    how = "editMessageText without reply_markup"
    problem = edited.problem
    if edited.ok and removed is False:
        # The docs do not say what leaving reply_markup out does; fall back to an empty keyboard.
        report.detail("Measured: editMessageText without reply_markup KEPT the buttons; "
                      "trying editMessageReplyMarkup with an empty keyboard")
        cleared = bot.call("editMessageReplyMarkup", {**target, "reply_markup": {"inline_keyboard": []}})
        edit_ms += cleared.ms
        how = "editMessageReplyMarkup with an empty keyboard"
        removed = buttons_removed(cleared.result) if cleared.ok else False
        problem = cleared.problem
    if edited.ok and removed is not False:
        verb = "Approved" if tap["action"] == "approve" else "Declined"
        report.check("6d", PASS, f'Buttons removed; the message now ends "{verb} by {tap["who"]}"', edit_ms)
        if removed is True:
            report.detail(f"Measured: {how} removes the inline buttons.")
    else:
        report.check("6d", WARN, "Could not update the message / remove the buttons", edit_ms)
        report.detail(problem or "Telegram still shows the buttons.")
    report.detail(
        f"Round trip: message sent -> tap received {received_s:.1f} s (includes the person's "
        f"reaction time); tap received -> answered {answered.ms:.0f} ms; -> buttons removed "
        f"{edit_ms:.0f} ms."
    )
    confirm_offset(bot, report, offset)


def confirm_offset(bot: Bot, report: Report, offset: int | None, *, auto_retry: bool = True) -> None:
    """Tell Telegram the updates we read are done, so the next run starts clean.
    auto_retry=False after a wait that ran out, so a 429 here cannot run past --wait."""
    if offset is None:
        return
    reply = bot.call("getUpdates", {"offset": offset, "timeout": 0, "allowed_updates": ALLOWED_UPDATES},
                     auto_retry=auto_retry)
    if reply.ok:
        report.detail("Marked the updates read in this run as done (the next run starts clean).")
    else:
        report.detail(f"Could not mark updates as done: {reply.problem}")


# --------------------------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------------------------


def wait_seconds(text: str) -> int:
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"must be a whole number of seconds, not {text!r}") from None
    if not 1 <= value <= MAX_WAIT_S:
        raise argparse.ArgumentTypeError(f"must be between 1 and {MAX_WAIT_S} seconds")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spike_telegram.py",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Gate 0 reality check for Telegram (BUILD_GUIDE step 0.7).\n"
            "Checks: 1 the bot token works; 2 no webhook blocks long polling; 3 lists the chats\n"
            "that have messaged the bot (to find TELEGRAM_FAMILY_CHAT_ID); 4 the family chat id\n"
            "is set; 5 sends a STOP-style family alert; 6 sends an Approve/Decline message and\n"
            "waits for someone to tap a button, then answers the tap and removes the buttons.\n"
            "Cost: free (the Telegram Bot API does not charge). Sends 2 short test messages."
        ),
        epilog=(
            "Before you run it:\n"
            "  - copy .env.example to .env and set TELEGRAM_BOT_TOKEN (from @BotFather)\n"
            "  - each family tester opens the bot in Telegram and presses Start\n"
            "  - stop the Sahay backend if it is running (only one program may poll the bot)\n"
            "First run: no TELEGRAM_FAMILY_CHAT_ID yet -> the script lists chat ids and ends with\n"
            "RESULT: INCOMPLETE; copy one into .env and run it again to test the alert and the\n"
            "Approve/Decline buttons.\n\n"
            "Example (from the repo root):\n"
            "  uv run --project backend python scripts/spike_telegram.py --wait 300\n\n"
            "Last line and exit code:\n"
            "  RESULT: PASS        a button tap came back (Gate 0 answered)          exit 0\n"
            "  RESULT: INCOMPLETE  nothing failed, but the buttons were not tested   exit 0\n"
            "                      yet; the brackets say why and what to do. Usually\n"
            "                      the token is confirmed; if Telegram asked us to\n"
            "                      wait on the very first call, it is not (it says so)\n"
            "  RESULT: FAIL        at least one check failed (also: a token shorter  exit 1\n"
            "                      than 16 characters, which is a placeholder)\n"
            "  SKIPPED             TELEGRAM_BOT_TOKEN is not set (nothing was sent)  exit 0"
        ),
    )
    parser.add_argument(
        "--wait", type=wait_seconds, default=DEFAULT_WAIT_S, metavar="SECONDS",
        help=f"how long to wait for someone to tap Approve or Decline (default {DEFAULT_WAIT_S})",
    )
    parser.add_argument(
        "--delete-webhook", action="store_true",
        help="if a webhook is set on this bot, delete it so long polling can work "
             "(waiting messages are kept)",
    )
    return parser


def print_header(report: Report, token: str, chat_raw: str | None, wait_s: int) -> None:
    report.say("Sahay reality check: Telegram family alerts + Approve/Decline (Gate 0)")
    report.say("  Checks: the bot token; long polling is possible; which chats messaged the bot;")
    report.say("          a STOP-style family alert; one Approve/Decline button round trip.")
    report.say(f"  Cost:   free (Telegram Bot API). Sends 2 test messages; waits up to {wait_s} s for a tap.")
    report.say("  Before: stop the Sahay backend if it is running (one poller per bot).")
    shown = f"{mask(token)} (hidden)" if key_is_printable(token) else "(contains invisible characters)"
    report.say(f"  Bot token: {shown}   Family chat id: {chat_raw or '(not set yet)'}")
    report.say()


def run(args: argparse.Namespace, token: str, chat_raw: str | None) -> int:
    report = Report([token])
    client: httpx.Client | None = None
    try:
        print_header(report, token, chat_raw, args.wait)
        problem = key_problem(token)  # checked before any request
        if problem is not None:
            report.check("0", FAIL, problem[0])
            report.detail(problem[1])
            return report.finish()
        if not token_looks_valid(token):
            report.detail("Note: the token does not look like 123456789:AAH... Telegram will tell us if it is wrong.")
        client = httpx.Client(timeout=httpx.Timeout(CONNECT_TIMEOUT_S, read=POLL_TIMEOUT_S + POLL_READ_MARGIN_S))
        bot = Bot(token, client, report)
        username = check_bot(bot, report)
        if username is None:
            return report.finish()
        if not check_webhook(bot, report, args.delete_webhook):
            return report.finish()
        ok, highest, chats = check_chats(bot, report, username)
        if not ok:
            return report.finish()

        if chat_raw is None:
            report.check("4", INFO, "TELEGRAM_FAMILY_CHAT_ID is not set in .env: stopping here")
            report.detail("The STOP alert and the Approve/Decline buttons were NOT tested yet.")
            if chats:
                report.detail("Copy a chat id from check 3 into .env, then rerun.")
                report.not_tested(
                    "copy a chat id from check 3 into TELEGRAM_FAMILY_CHAT_ID in .env, then rerun "
                    "to test the alert and the Approve/Decline buttons"
                )
            else:
                report.not_tested(
                    "a family tester must send the bot a message first; rerun, copy the chat id "
                    "that check 3 lists into TELEGRAM_FAMILY_CHAT_ID in .env, then rerun again"
                )
            return report.finish()
        chat_id = parse_chat_id(chat_raw)
        if chat_id is None:
            report.check("4", FAIL, "TELEGRAM_FAMILY_CHAT_ID is not a valid chat id")
            report.detail("It must be a number such as 123456789 (group ids start with -).")
            return report.finish()
        known = any(c["id"] == chat_id for c in chats)
        report.check("4", PASS, f"TELEGRAM_FAMILY_CHAT_ID is set (chat id {chat_id})")
        if chats and not known:
            report.detail("(This chat is not among the recent messages in check 3; fine if it messaged the bot earlier.)")

        if not send_stop_alert(bot, report, chat_id):
            report.check("6", INFO, "Skipped the Approve/Decline test because sending check 5 did not work")
            return report.finish()
        time.sleep(1.1)  # Telegram FAQ: about 1 message per second per chat
        run_approval(bot, report, chat_id, None if highest is None else highest + 1, args.wait)
        return report.finish()
    except KeyboardInterrupt:
        report.check("--", FAIL, "Stopped with Ctrl+C before all checks finished")
        return report.finish()
    except Exception as exc:  # never show a raw traceback: it could contain the token
        report.check("--", FAIL, f"Unexpected error: {type(exc).__name__}: {exc}")  # say() redacts
        return report.finish()
    finally:
        if client is not None:
            client.close()


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    # httpx logs every request URL at INFO level, and the URL contains the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    if ENV_FILE.exists():
        load_dotenv(ENV_FILE, override=False)
    token = clean_env(os.environ.get("TELEGRAM_BOT_TOKEN"))
    if token is None:
        print("SKIPPED: set TELEGRAM_BOT_TOKEN in .env (copy .env.example to .env first)")
        return 0
    return run(args, token, clean_env(os.environ.get("TELEGRAM_FAMILY_CHAT_ID")))


if __name__ == "__main__":
    sys.exit(main())
