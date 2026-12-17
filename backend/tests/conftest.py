"""Shared test setup.

Invariant 6 (AGENTS.md): tests never call real Groq / Sarvam / Telegram. Every test therefore
starts with SAHAY_FAKE_ALL=1 and a freshly built Settings object. A test that needs a different
environment changes it with ``monkeypatch`` and then calls ``get_settings.cache_clear()``
(or uses the ``reload_settings`` fixture).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest

from app.config import Settings, get_settings


@pytest.fixture(autouse=True)
def _offline_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("SAHAY_FAKE_ALL", "1")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def reload_settings() -> Callable[[], Settings]:
    """Call after changing env vars: drops the cached Settings and returns the new one."""

    def _reload() -> Settings:
        get_settings.cache_clear()
        return get_settings()

    return _reload
