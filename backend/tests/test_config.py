"""Settings parsing (backend/app/config.py) and .env.example staying in sync with it."""

from __future__ import annotations

import re
from datetime import date

import pytest

from app.config import (
    DEFAULT_GROQ_MODELS,
    FEATURE_DEFAULTS,
    REPO_ROOT,
    Settings,
    load_settings,
)

START = date(2026, 11, 25)
CONFIG_PY = REPO_ROOT / "backend" / "app" / "config.py"
ENV_EXAMPLE = REPO_ROOT / ".env.example"
CONFIG_TS = REPO_ROOT / "frontend" / "src" / "config.ts"
SECRETS = (
    "GROQ_API_KEY",
    "SARVAM_API_KEY",
    "HINDSIGHT_API_KEY",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_FAMILY_CHAT_ID",
)


def _vars_config_reads() -> set[str]:
    source = CONFIG_PY.read_text(encoding="utf-8")
    return set(re.findall(r'_env_\w+\("([A-Z0-9_]+)"', source)) | set(FEATURE_DEFAULTS)


def _env_example() -> dict[str, str]:
    values: dict[str, str] = {}
    for line in ENV_EXAMPLE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            name, _, value = line.partition("=")
            values[name.strip()] = value.strip()
    return values


def test_settings_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "SAHAY_FAKE_ALL",
        "ALLOW_DEMO_BANK_WRITES",
        "GROQ_MODELS",
        "SIM_START_DATE",
        "APPROVAL_TIMEOUT_S",
        "HINDSIGHT_BASE_URL",
        *FEATURE_DEFAULTS,
    ):
        monkeypatch.delenv(name, raising=False)
    settings = load_settings()
    assert settings.fake_all is False
    assert settings.allow_demo_bank_writes is False
    assert settings.flags == FEATURE_DEFAULTS
    assert settings.groq_models == DEFAULT_GROQ_MODELS
    assert "qwen/qwen3-32b" not in settings.groq_models  # shut down (AGENTS.md 6)
    assert settings.groq_timeout_s == 4.0
    assert settings.sim_start_date == START
    assert settings.clock.at_day(12).date() == date(2026, 12, 6)
    assert settings.approval_timeout_s == 3600
    assert settings.hindsight_base_url == "https://api.hindsight.ai"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("1", True), ("true", True), ("YES", True), (" on ", True), ("0", False),
     ("false", False), ("no", False), ("off", False), ("maybe", False), ("", None)],
)
def test_flag_parsing(monkeypatch: pytest.MonkeyPatch, raw: str, expected: bool | None) -> None:
    monkeypatch.setenv("FEATURE_RUSTY", raw)  # default off
    monkeypatch.setenv("FEATURE_COMMUNITY", raw)  # default on
    settings = load_settings()
    if expected is None:  # blank = use the default
        assert settings.feature_rusty is False
        assert settings.feature_community is True
    else:
        assert settings.feature_rusty is expected
        assert settings.feature_community is expected


def test_groq_models_list(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROQ_MODELS", " a/one , b/two,, ")
    assert load_settings().groq_models == ("a/one", "b/two")


def test_bad_env_values_fail_loudly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SIM_START_DATE", "25/11/2026")
    with pytest.raises(ValueError, match="SIM_START_DATE"):
        load_settings()
    monkeypatch.setenv("SIM_START_DATE", "2026-11-25")
    monkeypatch.setenv("APPROVAL_TIMEOUT_S", "an hour")
    with pytest.raises(ValueError, match="APPROVAL_TIMEOUT_S"):
        load_settings()


def test_env_example_lists_every_variable() -> None:
    reads, listed = _vars_config_reads(), set(_env_example())
    assert reads, "could not find any _env_*(\"NAME\") call in config.py"
    assert reads == listed, (
        f"config.py reads but .env.example lacks: {sorted(reads - listed)}; "
        f".env.example lists but config.py ignores: {sorted(listed - reads)}"
    )


def test_env_example_secrets_are_empty() -> None:
    values = _env_example()
    for name in SECRETS:
        assert values.get(name) == "", f".env.example must leave {name} empty"


def test_env_example_values_are_the_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in _env_example().items():
        monkeypatch.setenv(name, value)
    assert load_settings() == Settings()


def test_secrets_never_appear_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    for i, name in enumerate(SECRETS):
        monkeypatch.setenv(name, f"TOPSECRET_{i}_value")
    settings = load_settings()
    assert settings.groq_api_key == "TOPSECRET_0_value"
    assert "TOPSECRET" not in repr(settings)
    assert "TOPSECRET" not in str(settings)


def test_frontend_flags_mirror_the_backend() -> None:
    """frontend/src/config.ts declares every FEATURE_* flag with the backend's default."""
    source = CONFIG_TS.read_text(encoding="utf-8")
    found = dict(
        re.findall(
            r"export const (FEATURE_\w+) = parseFlag\(import\.meta\.env\.VITE_\1, (true|false)\)",
            source,
        )
    )
    expected = {name: "true" if default else "false" for name, default in FEATURE_DEFAULTS.items()}
    assert found == expected, f"config.ts flags {found} != backend defaults {expected}"
    for name in FEATURE_DEFAULTS:
        assert re.search(rf"^\s+{name},$", source, re.M), f"{name} missing from FEATURES"


def test_frontend_flag_parsing_matches_the_backend() -> None:
    """Same rule both sides: blank -> default, recognised truthy -> true, anything else -> false."""
    source = CONFIG_TS.read_text(encoding="utf-8")
    body = source[source.index("export function parseFlag"):]
    body = body[: body.index("\n}\n")]
    assert "if (v === '') return defaultValue" in body
    assert "return v === '1' || v === 'true' || v === 'yes' || v === 'on'" in body
