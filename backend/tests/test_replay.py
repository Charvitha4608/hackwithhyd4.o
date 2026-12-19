"""Replay simulator (app/sim/replay.py + scripts/replay_simulator.py) and the demo data it builds.

Why these tests matter: the demo's "seen 5 times, last Sunday", the Day 1 vs Day 12 switch, the
Notebook pages and the learning chart all come from these generated files. They are asserted
twice: on the COMMITTED files (what the app serves) and on a fresh in-process run (what the code
produces), and the script's output must be byte-identical to the committed files.
Invariant 6: the whole replay runs on fakes; real Telegram, Hindsight and the network are patched
to explode, so a regression that reaches for them fails here.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import re
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest

from app.privacy import scrub

from app.config import REPO_ROOT, Settings, SimClock
from app.contracts import ChartResponse
from app.data import METRICS_DIR, NOTEBOOK_DIR, STATE_DIR, load_scam_messages
from app.engine.learner import Scoreboard
from app.engine.levels import step_level
from app.llm import FakeLLM
from app.memory.gateway import MemoryGateway
from app.memory.hindsight_adapter import HindsightAdapter
from app.memory.notebook import diff_days, load_notebook
from app.memory.scoreboard_store import load_scoreboard
from app.notify.telegram import TelegramNotifier
from app.sim import replay as R
from app.sim.personas import PERSONAS_DIR, SIMULATED_LABEL, load_persona, parse_persona

SCRIPT = REPO_ROOT / "scripts" / "replay_simulator.py"
CLOCK = SimClock(date(2026, 11, 25))
VIDEO_KCS = ("open_phone_app", "find_star", "find_contact_photo", "find_video_button")
RECENTS = ("find_star", "phone.tab.recents")
VOICE = ("find_video_button", "phone.contact.btn.voice")
WRONG_AMOUNT = ("bank_enter_amount", "wrong_amount")


# ---------------------------------------------------------------------------
# fixtures: one in-process replay with every real service rigged to explode
# ---------------------------------------------------------------------------


def _explode(what: str) -> Any:
    def boom(*_a: Any, **_k: Any) -> Any:
        raise AssertionError(f"the replay dry-run must never use {what}")
    return boom


def _forbid_real_services(mp: pytest.MonkeyPatch, llm_seen: list[str]) -> None:
    for name in ("send_alert", "send_approval", "mark_decided", "_call", "_send", "start_polling"):
        mp.setattr(TelegramNotifier, name, _explode(f"TelegramNotifier.{name}"))
    mp.setattr(TelegramNotifier, "__init__", _explode("a real TelegramNotifier"))
    mp.setattr(HindsightAdapter, "__init__", _explode("HindsightAdapter"))
    for name in ("retain_session", "retain_fact", "recall_banks", "task_start_recall", "safety_recall"):
        mp.setattr(MemoryGateway, name, _explode(f"MemoryGateway.{name}"))
    mp.setattr(httpx.AsyncClient, "send", _explode("the network (httpx)"))
    mp.setattr(httpx.Client, "send", _explode("the network (httpx)"))
    real_classify = FakeLLM.classify

    async def recording_classify(self: FakeLLM, model: str, transcript: str, contacts: Any) -> Any:
        llm_seen.append(transcript)
        return await real_classify(self, model, transcript, contacts)

    mp.setattr(FakeLLM, "classify", recording_classify)


@pytest.fixture(scope="module")
def llm_seen() -> list[str]:
    return []


@pytest.fixture(scope="module")
def bundle(llm_seen: list[str]) -> Iterator[R.ReplayBundle]:
    with pytest.MonkeyPatch.context() as mp:
        _forbid_real_services(mp, llm_seen)
        yield asyncio.run(R.replay_all(R.REPLAY_ELDERS, seed=R.DEFAULT_SEED, settings=R.replay_settings(Settings())))


def _load_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location("replay_simulator_under_test", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _levels(board: Scoreboard, day: int) -> dict[str, int]:
    return {kc: step_level(board.kc(kc), CLOCK.at_day(day), risky=False)[0] for kc in VIDEO_KCS}


def _boards(bundle: R.ReplayBundle) -> dict[str, Scoreboard]:
    """The in-process scoreboards, keyed like the committed files."""
    out: dict[str, Scoreboard] = {}
    for elder, run in bundle.on.items():
        for day in R.state_bank_days(elder):
            out[f"sahay-{elder}-day{day}"] = run.boards[day]
    return out


def _committed() -> dict[str, Scoreboard]:
    return {f"sahay-{e}-day{d}": load_scoreboard(f"sahay-{e}-day{d}", e)
            for e in R.REPLAY_ELDERS for d in R.state_bank_days(e)}


@pytest.fixture(params=["committed", "in_process"])
def boards(request: pytest.FixtureRequest, bundle: R.ReplayBundle) -> dict[str, Scoreboard]:
    return _committed() if request.param == "committed" else _boards(bundle)


# ---------------------------------------------------------------------------
# required outcomes (committed files AND the in-process run)
# ---------------------------------------------------------------------------


def test_amma_day12_levels_slips_and_history(boards: dict[str, Scoreboard]) -> None:
    sb = boards["sahay-amma-day12"]
    assert _levels(sb, 12) == {"open_phone_app": 3, "find_star": 2, "find_contact_photo": 3, "find_video_button": 2}
    star = sb.slip_stat(*RECENTS)
    assert 3 <= star.count <= 7
    assert star.count == 5 and star.last_seen == date(2026, 11, 29) == CLOCK.date_of_day(5)
    assert CLOCK.date_of_day(5).weekday() == 6  # "last Sunday" in the Day-12 chip
    assert sb.slip_count(*VOICE) == 0  # Beat 3's voice slip is NEW on Day 12
    assert sb.task_sessions.get("video_call", 0) >= 1
    assert sb.max_paid == 2000
    authority = sb.stop_stat("authority")
    assert authority.count == 1 and authority.last_seen == date(2026, 12, 2) == CLOCK.date_of_day(8)
    assert set(sb.stops) == {"authority"}


def test_amma_day1_is_fresh_and_day21_exists(boards: dict[str, Scoreboard]) -> None:
    fresh = boards["sahay-amma-day1"]
    assert fresh.to_dict() == Scoreboard(elder_id="amma").to_dict()
    assert (STATE_DIR / "sahay-amma-day1.json").is_file() and (STATE_DIR / "sahay-amma-day21.json").is_file()
    d21 = boards["sahay-amma-day21"]
    assert set(_levels(d21, 21).values()) == {3}  # after the gap she is fluent on video calls
    assert d21.slip_count(*RECENTS) == boards["sahay-amma-day12"].slip_count(*RECENTS)  # the habit is gone
    assert d21.task_sessions["video_call"] > boards["sahay-amma-day12"].task_sessions["video_call"]


def test_nanna_day12_is_a_different_learner(boards: dict[str, Scoreboard]) -> None:
    sb = boards["sahay-nanna-day12"]
    assert sum(level == 3 for level in _levels(sb, 12).values()) >= 3
    assert sb.slip_count(*RECENTS) == 0
    assert sb.slip_count(*WRONG_AMOUNT) >= 2
    assert all(k.startswith("bank_enter_amount|") for k in sb.slips)
    assert sb.stops == {}
    assert sb.task_sessions["video_call"] >= 1 and sb.task_sessions["send_money"] >= 1


def test_committed_files_equal_the_in_process_run(bundle: R.ReplayBundle) -> None:
    committed = _committed()
    for bank_id, board in _boards(bundle).items():
        assert committed[bank_id].to_dict() == board.to_dict(), bank_id
    chart = ChartResponse.model_validate(json.loads((METRICS_DIR / "chart.json").read_text(encoding="utf-8")))
    assert chart == bundle.chart


# ---------------------------------------------------------------------------
# Notebook + chart
# ---------------------------------------------------------------------------


def test_notebook_snapshots_and_day1_to_day12_diffs() -> None:
    for elder, days in R.NOTEBOOK_DAYS.items():
        nb = load_notebook(elder)
        assert [d.day for d in nb.days] == list(days)
        for d in nb.days:
            assert d.sim_date == CLOCK.date_of_day(d.day)
            assert len(d.models) == 4
        by_day = {d.day: d for d in nb.days}
        diffs = diff_days(by_day[1], by_day[12])
        assert any(x.added or x.removed for x in diffs), elder
        assert nb.diffs  # consecutive diffs are served to the Notebook slider
    assert days_text("amma", 12).count("Sun 29 Nov") >= 1


def days_text(elder: str, day: int) -> str:
    data = json.loads((NOTEBOOK_DIR / elder / f"day_{day}.json").read_text(encoding="utf-8"))
    return "\n".join(m["content"] for m in data["models"])


def test_notebook_pages_carry_no_secrets_or_attacker_text() -> None:
    scam_words = _words(load_scam_messages()["cbi"].text)
    for elder, days in R.NOTEBOOK_DAYS.items():
        for day in days:
            text = days_text(elder, day)
            assert "7741" not in text and not re.search(r"\d{6,}", text)
            assert not (_trigrams(_words(text)) & _trigrams(scam_words)), (elder, day)


def _series(chart: ChartResponse, metric_id: str) -> dict[str, dict[int, float]]:
    metric = next(m for m in chart.metrics if m.metric_id == metric_id)
    return {s.memory: {p.day: p.value for p in s.points} for s in metric.series}


@pytest.mark.parametrize("source", ["committed", "in_process"])
def test_chart_memory_on_learns_and_off_does_not(source: str, bundle: R.ReplayBundle) -> None:
    chart = (ChartResponse.model_validate(json.loads((METRICS_DIR / "chart.json").read_text(encoding="utf-8")))
             if source == "committed" else bundle.chart)
    assert chart.simulated is True and chart.seed == R.DEFAULT_SEED
    assist = _series(chart, "assistance_per_step")
    on, off = assist["on"], assist["off"]
    assert on[1] >= 0.9 and on[max(on)] < on[1]
    late = [v for d, v in on.items() if d >= 11]
    assert sum(late) / len(late) <= 0.5 and min(late) <= 0.25  # money days need more help (newer kcs)
    assert all(on[d] <= off[d] for d in on)
    assert min(off.values()) >= 0.8  # a fresh learner every session keeps needing full help
    assert sum(on.values()) < sum(off.values())
    calls = _series(chart, "api_calls_per_session")
    late_on = [v for d, v in calls["on"].items() if d >= 11]
    late_off = [v for d, v in calls["off"].items() if d >= 11]
    assert late_on and sum(late_on) / len(late_on) < sum(late_off) / len(late_off)
    gap = _series(chart, "retention_after_gap")
    assert gap["on"] and all(gap["on"][d] < gap["off"][d] for d in gap["on"])


# ---------------------------------------------------------------------------
# safety + privacy of the run itself
# ---------------------------------------------------------------------------


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text.lower())


def _trigrams(words: list[str]) -> set[tuple[str, ...]]:
    return {tuple(words[i:i + 3]) for i in range(len(words) - 2)}


def test_day8_stop_alerts_family_only_through_the_fake(bundle: R.ReplayBundle) -> None:
    run = bundle.on["amma"]
    scams = [s for s in run.sessions if s.kind == "scam_sms"]
    assert [(s.day, s.outcome, s.task_id) for s in scams] == [(8, "stopped", R.SCAM_TASK)]
    assert len(run.telegram.sent) == 1
    alert = run.telegram.sent[0]
    assert alert["kind"] == "alert" and not alert["has_keyboard"]
    assert not re.search(r"\d", alert["text"])
    scam_text = load_scam_messages()["cbi"].text
    assert not (_trigrams(_words(alert["text"])) & _trigrams(_words(scam_text)))
    for s in scams:
        for line in s.lines:
            assert not (_trigrams(_words(line.text)) & _trigrams(_words(scam_text)))
    assert bundle.on["nanna"].telegram.sent == []
    assert all(r.telegram.sent == [] for r in bundle.off.values())


def test_the_llm_only_ever_hears_her_own_requests(bundle: R.ReplayBundle, llm_seen: list[str]) -> None:
    said = {s.say.lower() for e in R.REPLAY_ELDERS
            for s in R.plan_sessions(bundle.personas[e], CLOCK) if s.say}
    assert llm_seen and {t.lower() for t in llm_seen} <= said
    scam_words = set(_trigrams(_words(load_scam_messages()["cbi"].text)))
    assert not any(_trigrams(_words(t)) & scam_words for t in llm_seen)
    for run in [*bundle.on.values(), *bundle.off.values()]:
        assert {t.lower() for t in run.llm_transcripts} <= said


def test_event_lines_are_english_and_carry_no_secrets(bundle: R.ReplayBundle) -> None:
    lines = [ln.text for run in bundle.on.values() for s in run.sessions for ln in s.lines]
    assert lines
    for text in lines:
        assert text.isascii() or "₹" in text, text
        assert "7741" not in text and not re.search(r"\d{6,}", text)
    assert all(s.lines == [] for run in bundle.off.values() for s in run.sessions)  # memory OFF writes nothing


def test_replay_is_deterministic() -> None:
    settings = R.replay_settings(Settings())
    a = asyncio.run(R.run_persona(load_persona("nanna"), memory="on", settings=settings))
    b = asyncio.run(R.run_persona(load_persona("nanna"), memory="on", settings=settings))
    assert {d: x.to_dict() for d, x in a.boards.items()} == {d: x.to_dict() for d, x in b.boards.items()}
    assert [(s.session_id, s.api_calls, [ln.text for ln in s.lines]) for s in a.sessions] == \
           [(s.session_id, s.api_calls, [ln.text for ln in s.lines]) for s in b.sessions]
    c = asyncio.run(R.run_persona(load_persona("nanna"), memory="on", settings=settings, seed=8))
    assert [s.session_id for s in c.sessions] == [s.session_id for s in a.sessions]  # plan is seed-free


# ---------------------------------------------------------------------------
# the script: dry-run is byte-identical and never touches Hindsight
# ---------------------------------------------------------------------------


def test_dry_run_script_reproduces_the_committed_files_byte_for_byte(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    script = _load_script()
    monkeypatch.setattr(script, "_load_env", lambda: None)
    monkeypatch.delenv("SIM_START_DATE", raising=False)
    _forbid_real_services(monkeypatch, [])
    assert asyncio.run(script.amain(["--dry-run", "--data-dir", str(tmp_path)])) == 0
    out = capsys.readouterr().out
    assert "RESULT: DRY RUN OK (no Hindsight calls)" in out and "nothing sent" in out
    produced = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*.json"))
    expected = sorted([f"state/sahay-{e}-day{d}.json" for e in R.REPLAY_ELDERS for d in R.state_bank_days(e)]
                      + [f"notebook/{e}/day_{d}.json" for e, days in R.NOTEBOOK_DAYS.items() for d in days]
                      + ["metrics/chart.json"])
    assert produced == expected
    committed_root = {"state": STATE_DIR, "notebook": NOTEBOOK_DIR, "metrics": METRICS_DIR}
    for rel in produced:
        top, rest = rel.split("/", 1)
        fresh, committed = tmp_path / rel, committed_root[top] / rest
        if top == "notebook" and _is_hindsight_written(committed):
            # This page was written by Hindsight's mental models, deliberately kept in place of
            # the dry-run template (docs/DECISIONS.md, 19 Dec). It cannot match the template, so
            # check what still has to hold instead of the bytes.
            _assert_notebook_page_is_sound(committed, fresh)
            continue
        assert fresh.read_bytes() == committed.read_bytes(), rel


#: what a scoreboard-built (dry-run) Notebook page cites
TEMPLATE_SOURCE = "scoreboard (simulated template)"


def _is_hindsight_written(path: Path) -> bool:
    """A page Hindsight wrote cites dated observations or its own mental models; a scoreboard
    template cites only TEMPLATE_SOURCE."""
    models = json.loads(path.read_text(encoding="utf-8"))["models"]
    sources = {b for m in models for b in (m.get("based_on") or [])}
    return bool(sources) and sources != {TEMPLATE_SOURCE}


def _assert_notebook_page_is_sound(committed: Path, template: Path) -> None:
    """A Hindsight-written Notebook page must still be the same shape as the template it replaces,
    carry real prose, and hold nothing privacy.scrub() would take out (invariant 4)."""
    got = json.loads(committed.read_text(encoding="utf-8"))
    want = json.loads(template.read_text(encoding="utf-8"))
    assert got["day"] == want["day"] and got["sim_date"] == want["sim_date"], committed.name
    assert [m["name"] for m in got["models"]] == [m["name"] for m in want["models"]], committed.name
    assert [m["title_en"] for m in got["models"]] == [m["title_en"] for m in want["models"]], committed.name
    for m in got["models"]:
        assert m["based_on"], f"{committed.name}: {m['name']} cites nothing"
        assert len(m["content"].strip()) >= 80, f"{committed.name}: {m['name']} is not real prose"
        assert scrub(m["content"]) == m["content"], f"{committed.name}: {m['name']} is not scrub-clean"
        for cite in m["based_on"]:
            assert scrub(cite) == cite, f"{committed.name}: a citation of {m['name']} is not scrub-clean"
    # A raw page Hindsight wrote may quote a step slug, because its mental models cite the
    # retained event lines. load_notebook() rewrites those to plain names on the way out; that
    # rule is pinned in tests/test_notebook.py::test_served_notebook_never_shows_a_step_slug.


def test_build_banks_without_a_key_writes_nothing(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    script = _load_script()
    monkeypatch.setattr(script, "_load_env", lambda: None)
    monkeypatch.delenv("HINDSIGHT_API_KEY", raising=False)
    _forbid_real_services(monkeypatch, [])
    assert asyncio.run(script.amain(["--build-banks", "--data-dir", str(tmp_path)])) == 2
    assert "HINDSIGHT_API_KEY" in capsys.readouterr().out
    assert not any(tmp_path.iterdir())


def test_cli_rejects_both_modes_at_once() -> None:
    with pytest.raises(SystemExit):
        _load_script().build_parser().parse_args(["--dry-run", "--build-banks"])


# ---------------------------------------------------------------------------
# --build-banks plan (pure)
# ---------------------------------------------------------------------------


def test_bank_plan_puts_each_session_into_later_demo_banks_only(bundle: R.ReplayBundle) -> None:
    amma = R.bank_plan("amma", bundle.on["amma"].sessions)
    assert amma and all(w.lines for w in amma)
    for w in amma:
        expected = tuple(f"sahay-amma-day{n}" for n in (12, 21) if n > w.day)
        assert w.banks == expected, (w.session_id, w.day)
        assert "sahay-amma-day1" not in w.banks
        assert w.session_id.startswith(f"replay-amma-d{w.day}-s")
    by_day = {w.day: w.banks for w in amma}
    assert by_day[11] == ("sahay-amma-day12", "sahay-amma-day21")
    assert by_day[12] == ("sahay-amma-day21",)
    assert by_day[8] == ("sahay-amma-day12", "sahay-amma-day21")  # the Day-8 STOP is in the Day-12 bank
    assert len({w.session_id for w in amma}) == len(amma)

    nanna = R.bank_plan("nanna", bundle.on["nanna"].sessions)
    assert nanna and {w.banks for w in nanna} == {("sahay-nanna-day12",)}

    early = R.bank_plan("amma", bundle.on["amma"].sessions, max_day=5)
    assert early and max(w.day for w in early) == 5
    assert R.bank_plan("amma", bundle.off["amma"].sessions) == []  # memory OFF retains nothing


def test_plan_sessions_follows_the_routine() -> None:
    amma = R.plan_sessions(load_persona("amma"), CLOCK)
    days = {s.day for s in amma}
    assert not days & {16, 17, 18}  # away
    assert [s.hour for s in amma if s.day == 5 and s.kind == "video_call"] == [11, 17]  # Sunday: two calls
    assert [s.kind for s in amma if s.day == 8] == ["scam_sms", "video_call"]
    assert len({s.session_id for s in amma}) == len(amma)
    assert [s.amount for s in amma if s.kind == "send_money" and s.day < 12] == [1000, 2000, 500]


# ---------------------------------------------------------------------------
# personas
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("elder", R.REPLAY_ELDERS)
def test_persona_files_are_labelled_simulated_and_english_only(elder: str) -> None:
    path = PERSONAS_DIR / f"{elder}.json"
    raw_text = path.read_text(encoding="utf-8")
    assert raw_text.isascii()  # no invented Telugu
    raw = json.loads(raw_text)
    assert raw["label"] == SIMULATED_LABEL and raw["_note"]
    assert load_persona(elder).elder_id == elder


@pytest.mark.parametrize("broken", [{"label": "real person"}, {"_note": ""}])
def test_parse_persona_rejects_unlabelled_files(broken: dict[str, str]) -> None:
    raw = json.loads((PERSONAS_DIR / "amma.json").read_text(encoding="utf-8"))
    raw.update(broken)
    with pytest.raises(ValueError):
        parse_persona(raw)


def test_slip_model_habit_and_practice() -> None:
    star = load_persona("amma").skill("find_star").slips["phone.tab.recents"]
    assert star.probability(0, warned=False) > star.probability(0, warned=True) > 0
    assert star.probability(star.habit_after, warned=False) == 0.0
    assert load_persona("amma").slip_probability(*VOICE, 0, warned=False) == 0.0


# --- the consolidation poll must never kill a bank build (19 Dec) -------------------------------
# Two real --build-banks runs died here: a DNS drop, then a read timeout. Each one threw away the
# retains still queued behind it, so the demo banks were left part-filled. Consolidation runs on
# Hindsight's side whether or not we can watch it, and build_banks already treats False as "use the
# scoreboard template for this Notebook page", so a failing poll must degrade, never raise.


class _Ops:
    """Stands in for client.operations. Raises for the first ``fail_times`` polls, then answers."""

    def __init__(self, fail_times: int, exc: BaseException | None = None) -> None:
        self.fail_times = fail_times
        self.calls = 0
        self._exc = exc or OSError("getaddrinfo failed")

    async def list_operations(self, bank_id: str, *, status: str, type: str, limit: int) -> Any:
        self.calls += 1
        if self.calls <= self.fail_times:
            raise self._exc
        return {"operations": []}


class _Client:
    def __init__(self, ops: _Ops) -> None:
        self.operations = ops


def _wait(ops: _Ops, *, timeout_s: float = 5.0) -> bool:
    replay = importlib.import_module("app.sim.replay")
    return asyncio.run(replay._wait_consolidation(_Client(ops), "sahay-amma-day12",
                                                  poll_s=0.0, timeout_s=timeout_s))


def test_consolidation_poll_survives_a_transient_failure() -> None:
    """One dropped connection is retried, not fatal: the build goes on and the page is real."""
    ops = _Ops(fail_times=1)
    assert _wait(ops) is True
    assert ops.calls > 1, "the poll must retry after a transient error, not give up"


def test_consolidation_poll_gives_up_without_raising_when_hindsight_is_unreachable() -> None:
    """A permanently unreachable endpoint returns False (-> template page), and does NOT raise."""
    ops = _Ops(fail_times=10_000)
    assert _wait(ops) is False


def test_consolidation_poll_gives_up_early_rather_than_burning_the_timeout() -> None:
    """Bounded by _MAX_POLL_ERRORS, so a dead endpoint costs a few polls, not timeout_s per day."""
    replay = importlib.import_module("app.sim.replay")
    ops = _Ops(fail_times=10_000)
    assert _wait(ops, timeout_s=10_000.0) is False
    assert ops.calls <= replay._MAX_POLL_ERRORS, f"polled {ops.calls}x against a dead endpoint"


def test_consolidation_poll_still_reports_success_normally() -> None:
    """The happy path is unchanged: no pending or processing operation means consolidation is done."""
    ops = _Ops(fail_times=0)
    assert _wait(ops) is True
