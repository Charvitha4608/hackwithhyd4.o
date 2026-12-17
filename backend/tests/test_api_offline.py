"""No HINDSIGHT_API_KEY and not in fake mode: memory is "offline" without a single Hindsight call.

The judge panel must then show hindsight_calls 0 and source "cache" (the memory-offline badge),
and nothing may 5xx. Every key is blanked, so no real Groq / Sarvam / Telegram / Hindsight call
can happen (invariant 6); the Hindsight adapter's methods are also set to fail the test if called.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.data import clear_caches
from app.health import HEALTH
from app.main import app
from app.memory.hindsight_adapter import HindsightAdapter
from app.runtime import Runtime, drop_runtime, reset_runtime
from tests.api_helpers import Api, keypad

KEYS = ("HINDSIGHT_API_KEY", "GROQ_API_KEY", "SARVAM_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_FAMILY_CHAT_ID")


@pytest.fixture
def offline_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reload_settings) -> Iterator[Api]:
    monkeypatch.setenv("SAHAY_FAKE_ALL", "0")
    for key in KEYS:
        monkeypatch.setenv(key, "")
    settings = reload_settings()
    assert not settings.fake_all and settings.hindsight_api_key is None
    clear_caches()
    HEALTH.reset()
    (tmp_path / "state").mkdir()
    rt: Runtime = reset_runtime(state_dir=tmp_path / "state", notebook_dir=tmp_path / "notebook",
                                metrics_dir=tmp_path / "metrics")
    adapter = rt.gateway.adapter
    assert isinstance(adapter, HindsightAdapter) and adapter.configured is False

    async def boom(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("Hindsight must not be called without a key")

    for name in ("recall", "retain", "ensure_bank", "delete_document", "delete_bank_memories"):
        monkeypatch.setattr(adapter, name, boom)
    with TestClient(app) as client:
        yield Api(client=client, rt=rt)
    drop_runtime()
    HEALTH.reset()


def test_no_key_means_zero_hindsight_calls_and_source_cache(offline_api: Api) -> None:
    api = offline_api
    state = api.get("/demo/state")
    assert state["memory"] == "on" and state["source"] == "cache"

    start = api.start("video_call", day=1)
    trace = start["memory_trace"]
    assert (trace["mode"], trace["hindsight_calls"], trace["source"], trace["recalled"]) == ("on", 0, "cache", [])
    r = api.tap("home.app.phone", keypad())
    assert r["memory_trace"]["hindsight_calls"] == 0 and r["memory_trace"]["source"] == "cache"
    end = api.end("abandoned")
    assert end["written"] is False and "HINDSIGHT_API_KEY" in (end["reason_not_written"] or "")

    check = api.message_check(day=12)
    assert check["decision"] == "stop"
    assert (check["memory_trace"]["hindsight_calls"], check["memory_trace"]["source"]) == (0, "cache")

    forgot = api.post("/memory/amma/forget", {"session_id": start["session_id"]})
    assert forgot["deleted"] is False
    reset = api.post("/demo/reset", {})
    assert reset["forgotten_banks"] == []
    health = api.get("/health")
    assert health["services"]["hindsight"]["state"] != "ok"  # the status bar shows memory offline
