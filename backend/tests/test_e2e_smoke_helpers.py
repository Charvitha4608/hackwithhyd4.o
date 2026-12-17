"""Pure helpers of scripts/e2e_smoke.py (no server, no network)."""

from __future__ import annotations

import importlib.util
import socket
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "e2e_smoke.py"


@pytest.fixture(scope="module")
def smoke():
    spec = importlib.util.spec_from_file_location("e2e_smoke", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["e2e_smoke"] = mod
    spec.loader.exec_module(mod)
    yield mod
    sys.modules.pop("e2e_smoke", None)


def test_server_env_forces_fakes_and_blanks_secrets(smoke):
    env = smoke.server_env({"GROQ_API_KEY": "gsk_real", "TELEGRAM_BOT_TOKEN": "123:abc", "FEATURE_X": "1",
                            "SAHAY_FAKE_ALL": "0", "ALLOW_DEMO_BANK_WRITES": "1", "PATH": "p"})
    assert env["SAHAY_FAKE_ALL"] == "1"
    assert env["ALLOW_DEMO_BANK_WRITES"] == "0"
    for name in smoke.SECRET_ENV_VARS:
        assert env[name] == ""
    assert "FEATURE_X" not in env
    assert env["PATH"] == "p"


def test_pick_port_skips_a_busy_port(smoke):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((smoke.HOST, 0))
        s.listen(1)
        busy = s.getsockname()[1]
        assert not smoke.port_is_free(busy)
        port = smoke.pick_port(busy)
        assert port != busy and port > 0


def test_uvicorn_command_targets_the_app(smoke):
    cmd = smoke.uvicorn_command(8765, python="py")
    assert cmd[:4] == ["py", "-m", "uvicorn", "app.main:app"]
    assert cmd[cmd.index("--port") + 1] == "8765"


def test_summ_and_trigrams(smoke):
    items = [{"action": "point", "line_id": "vc_star_L0", "target_element_id": "phone.tab.favourites"},
             {"action": "celebrate", "line_id": "celebrate_alone"}]
    assert smoke.summ(items) == [("point", "vc_star_L0", "phone.tab.favourites"),
                                 ("celebrate", "celebrate_alone", None)]
    assert ("send", "money", "now") in smoke.trigrams("Please SEND money now!")
    assert smoke.trigrams("two words") == set()


def test_fingerprint_detects_changes(smoke, tmp_path):
    (tmp_path / "data" / "state").mkdir(parents=True)
    f = tmp_path / "data" / "state" / "a.json"
    f.write_text("{}", encoding="utf-8")
    before = smoke.fingerprint(tmp_path)
    assert list(before) == ["data/state/a.json"]
    assert smoke.changed_files(before, smoke.fingerprint(tmp_path)) == []
    f.write_text('{"x": 1}', encoding="utf-8")
    assert smoke.changed_files(before, smoke.fingerprint(tmp_path)) == ["data/state/a.json"]


def test_check_raises_smoke_failure(smoke):
    smoke.check(True, "fine")
    with pytest.raises(smoke.SmokeFailure, match="boom"):
        smoke.check(False, "boom")


def test_every_beat_is_listed(smoke):
    names = [n for n, _ in smoke.BEATS]
    for beat in ("Beat 1", "Beat 2", "Beat 3", "Beat 5", "Beat 7 ", "Beat 7b", "Beat 8"):
        assert any(n.startswith(beat) for n in names), beat
