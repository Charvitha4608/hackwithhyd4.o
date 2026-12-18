"""Shared foundation: data loaders, line resolution, learner math, levels, bank ids."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from app.config import IST, SimClock
from app.contracts import Step
from app.data import community_kcs, load_family, load_scam_messages, load_task, load_tasks
from app.engine import learner, levels
from app.engine.learner import Scoreboard
from app.lines import LineBook
from app.memory import banks
from app.memory.scoreboard_store import load_scoreboard, save_scoreboard

CLOCK = SimClock(datetime(2026, 11, 25).date())
NOW = CLOCK.at_day(1)


def test_every_task_loads() -> None:
    assert set(load_tasks()) == {"video_call", "send_money", "stop_switch"}
    assert load_task("video_call").steps[1].step_id == "find_star"


def test_family_helpers() -> None:
    fam = load_family()
    assert fam.elder("amma").trusted_person == "chinna"
    assert fam.elder("nanna").trusted_person == "ravi"
    assert "dr_rao" not in fam.trusted_payees and "chinna" in fam.trusted_payees
    assert fam.approval_threshold == 5000
    assert "little one" in fam.contact("chinna").all_aliases()  # type: ignore[union-attr]
    with pytest.raises(KeyError):
        fam.elder("nobody")


def test_scam_messages_and_community_seed() -> None:
    msgs = load_scam_messages()
    assert msgs["cbi"].paylink_amount == 30000 and msgs["cbi"].paylink_payee_masked == "xxxxxx7741"
    assert msgs["bank_otp"].paylink_amount is None
    assert {"find_star", "find_video_button"} <= community_kcs()


def test_line_variant_and_audio_gate() -> None:
    book = LineBook.load()
    assert book.resolve("vc_contact_L0", "chinna") == "vc_contact_L0__chinna"
    assert book.resolve("vc_contact_L0", "ravi") == "vc_contact_L0"
    assert book.resolve("rescue_calm", "chinna") == "rescue_calm"
    # a row that is not APPROVED must never be played: subtitles only
    row = book.rows["vc_star_L0"]
    unchecked = {**book.rows, "vc_star_L0": type(row)(**{**row.__dict__, "status": "NEEDS_NATIVE_CHECK"})}
    book = LineBook(rows=unchecked, clip_map=book.clip_map, clips_enabled=book.clips_enabled)
    g = book.guidance("point", "vc_star_L0", hint_level=0, wait_ms_before_hint=0)
    assert g.audio_url is None and g.subtitle_en and g.clip_url is None


def test_approved_rows_get_audio_and_clips_need_the_flag() -> None:
    base = LineBook.load()
    row = base.rows["vc_star_L0"]
    approved = {**base.rows, "vc_star_L0": type(row)(**{**row.__dict__, "status": "APPROVED"})}
    book = LineBook(rows=approved, clip_map={"vc_star_L0": "clip_vc_star_L0.m4a"}, clips_enabled=True)
    g = book.guidance("point", "vc_star_L0")
    assert g.audio_url == "/voice/vc_star_L0.mp3"
    assert g.clip_url == "/clips/clip_vc_star_L0.m4a"
    off = LineBook(rows=approved, clip_map={"vc_star_L0": "x.m4a"}, clips_enabled=False)
    assert off.guidance("point", "vc_star_L0").clip_url is None


def test_unknown_line_is_an_error() -> None:
    with pytest.raises(KeyError):
        LineBook.load().guidance("point", "no_such_line")


def test_learner_updates() -> None:
    sb = Scoreboard(elder_id="amma")
    learner.apply_success(sb, "find_star", unprompted=True, now=NOW)
    st = sb.kc("find_star")
    assert st.p_known == pytest.approx(0.15 + 0.35 * 0.85)
    assert st.half_life_days == 2.0
    learner.apply_slip(sb, "find_star", "phone.tab.recents", now=NOW)
    assert sb.kc("find_star").p_known == pytest.approx((0.15 + 0.35 * 0.85) * 0.7)
    assert sb.kc("find_star").half_life_days == 1.0
    assert sb.slip_count("find_star", "phone.tab.recents") == 1
    learner.apply_success(sb, "x", unprompted=False, now=NOW)
    assert sb.kc("x").p_known == pytest.approx(0.15 + 0.10 * 0.85) and sb.kc("x").half_life_days == 1.0


def test_forgetting_and_round_trip(tmp_path) -> None:
    sb = Scoreboard(elder_id="amma")
    learner.apply_success(sb, "k", unprompted=True, now=NOW)
    later = NOW + timedelta(days=2)
    assert learner.effective(sb.kc("k"), later) == pytest.approx(sb.kc("k").p_known * 0.5)
    learner.apply_stop(sb, ["R3", "R4"], now=NOW)
    learner.apply_payment(sb, 2000)
    learner.finish_session(sb, "video_call", "s1")
    save_scoreboard("sahay-test-day1", sb, tmp_path)
    back = load_scoreboard("sahay-test-day1", "amma", tmp_path)
    assert back.to_dict() == sb.to_dict()
    assert back.stop_stat("authority").count == 1 and back.max_paid == 2000
    assert not back.is_newcomer("video_call") and back.is_newcomer("send_money")
    assert load_scoreboard("missing", "amma", tmp_path).kcs == {}


def test_stop_groups() -> None:
    assert learner.stop_group(["R1", "R2"]) is None
    assert learner.stop_group(["R5", "R4"]) == "authority"
    assert learner.stop_group(["R6"]) == "install"


def _step(risky: bool) -> Step:
    return Step.model_validate({
        "step_id": "s", "screen": "home.main", "target": "home.app.bank", "expect_screen": "bank.home",
        "kc": "k", "lines": {"L0": "sm_send_L0", "L1": "sm_send_L1", "L2": "generic_you_know_this"},
        "risky": risky, "describe_en": "x",
    })


def test_levels() -> None:
    assert [levels.level_for(v) for v in (0.0, 0.39, 0.4, 0.69, 0.7, 0.89, 0.9, 1.0)] == [0, 0, 1, 1, 2, 2, 3, 3]
    assert levels.wait_for(0) == 0 and levels.wait_for(1) == 3000 and levels.wait_for(2) == 7000
    assert levels.wait_for(3) is None
    fresh = learner.KcState()
    assert levels.step_level(fresh, NOW, risky=False) == (0, pytest.approx(0.15))
    strong = learner.KcState(p_known=0.95, half_life_days=1.0, last_seen=NOW)
    assert levels.step_level(strong, NOW, risky=False)[0] == 3
    assert levels.step_level(strong, NOW, risky=True)[0] == 1  # money steps capped at L1
    # a 19-day gap drops at most one level
    assert levels.step_level(strong, NOW + timedelta(days=19), risky=False)[0] == 2
    assert levels.line_for(_step(False), 3) is None
    assert levels.line_for(_step(True), 3) == "sm_send_L1"


def test_bank_ids_and_read_only_guard() -> None:
    assert banks.demo_bank_for("amma", 1) == "sahay-amma-day1"
    assert banks.demo_bank_for("amma", 15) == "sahay-amma-day12"
    assert banks.demo_bank_for("nanna", 5) is None
    assert banks.live_bank_id("amma") == "sahay-amma-live"
    assert banks.is_demo_bank("sahay-amma-day12") and not banks.is_demo_bank("sahay-amma-live")
    with pytest.raises(banks.ReadOnlyBankError):
        banks.assert_writable("sahay-amma-day12", allow_demo_bank_writes=False)
    banks.assert_writable("sahay-amma-day12", allow_demo_bank_writes=True)
    banks.assert_writable("sahay-amma-live", allow_demo_bank_writes=False)


def test_sim_clock_is_ist() -> None:
    assert NOW.tzinfo == IST and CLOCK.at_day(12).strftime("%a %d %b") == "Sun 06 Dec"
