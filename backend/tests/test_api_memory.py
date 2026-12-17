"""Memory routes over HTTP: invariants 4 (scrub before memory) and 7 (demo banks read-only),
"What Sahay remembers" + forget, Reset, Notebook, dashboard and the learning chart.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.memory.banks import is_demo_bank
from app.memory.notebook import save_snapshot, template_snapshot
from app.privacy import scrub
from app.runtime import Runtime
from tests.api_helpers import CLOCK, Api, call, contact_page, day12_state, favourites, keypad, recents
from tests.conftest_runtime import api, client, rt, state_dir  # noqa: F401


def video_call(api: Api, day: int, *, slip: bool = True) -> dict:
    api.start("video_call", day=day)
    api.tap("home.app.phone", keypad())
    if slip:
        api.tap("phone.tab.recents", recents())
    api.tap("phone.tab.favourites", favourites())
    api.tap("phone.fav.chinna", contact_page())
    api.tap("phone.contact.btn.video", call("video"))
    return api.end("completed")


def test_demo_banks_are_never_written_and_live_items_are_scrubbed(api: Api, rt: Runtime, state_dir: Path) -> None:
    day12_state(state_dir)
    video_call(api, 1)
    video_call(api, 12)
    api.message_check()
    api.start("send_money", contact_id="new", payee_masked="xxxxxx3210", amount=15000, day=12)
    api.walk_to_review(15000, "new")
    api.end("stopped")
    retained = rt.gateway.adapter.retained
    assert retained
    assert not any(is_demo_bank(bank) for bank, _, _ in retained)
    assert {bank for bank, _, _ in retained} == {"sahay-amma-live"}
    for _, _, item in retained:
        assert scrub(item.content) == item.content
        assert "3210" not in item.content and "xxxxxx" not in item.content
        assert all(scrub(v) == v for v in item.metadata.values())


def test_pin_in_teach_sahay_fact_never_reaches_memory(api: Api, rt: Runtime) -> None:
    res = api.post("/family/reddy/fact", {"elder_id": "amma", "text": "Amma's ATM PIN is 4321; she calls Arjun on Sundays"})
    assert res["retained"] is True and res["bank_id"] == "sahay-amma-live"
    assert "4321" not in res["line"]
    stored = [it for _, _, it in rt.gateway.adapter.retained]
    assert stored and not any("4321" in it.content for it in stored)
    assert all("4321" not in json.dumps(it.to_hindsight(), default=str) for it in stored)

    api.post("/family/other/fact", {"elder_id": "amma", "text": "x"}, status=404)
    api.post("/family/reddy/fact", {"elder_id": "nobody", "text": "x"}, status=404)

    # memory OFF in the demo state: not written, no gateway call
    calls = rt.gateway.adapter.total_calls
    api.post("/demo/state", {"memory": "off"})
    res = api.post("/family/reddy/fact", {"elder_id": "amma", "text": "Her OTP is 482913"})
    assert res["retained"] is False and res["bank_id"] is None and "482913" not in res["line"]
    assert rt.gateway.adapter.total_calls == calls


def test_forget_removes_the_session_from_summary(api: Api) -> None:
    end = video_call(api, 1)
    summary = api.get("/memory/amma/summary")
    sessions = summary["sessions"]
    assert [s["session_id"] for s in sessions] == [end["session_id"]]
    assert sessions[0]["forgettable"] is True and sessions[0]["lines"]
    assert {p["contact_id"] for p in summary["people"]} >= {"chinna", "ravi"}
    assert next(p for p in summary["people"] if p["contact_id"] == "chinna")["name_en"] == "Arjun"
    assert any(s["kc"] == "find_star" and s["proof_count"] == 1 for s in summary["slips"])
    assert summary["consent"]["tell_family"] is True

    res = api.post("/memory/amma/forget", {"session_id": end["session_id"]})
    assert res == {"deleted": True, "bank_id": "sahay-amma-live",
                   "document_id": f"session-{end['session_id']}", "reason": None}
    assert api.get("/memory/amma/summary")["sessions"] == []
    api.post("/memory/nobody/forget", {"session_id": "x"}, status=404)


def test_reset_clears_everything_and_forgets_live_banks(api: Api, rt: Runtime, state_dir: Path) -> None:
    day12_state(state_dir)
    video_call(api, 1)
    api.message_check()
    api.paylink_check()
    api.post("/memory/amma/consent", {"tell_family": False})
    assert rt.sessions and rt.checks and rt.alerts and rt.stop_flagged and rt.consent_overrides
    fake = rt.gateway.adapter

    res = api.post("/demo/reset")
    assert res["reset"] is True
    assert set(res["forgotten_banks"]) == {"sahay-amma-live", "sahay-nanna-live"}
    for name in ("sessions", "live_scoreboards", "approvals", "alert_dedup", "stop_flagged_payees",
                 "approved_payees", "alerts", "consent_overrides"):
        assert name in res["cleared"]
    assert not (rt.sessions or rt.checks or rt.alerts or rt.stop_flagged or rt.consent_overrides
                or rt.alerted or rt.live_scoreboards)
    assert fake.stored_items("sahay-amma-live") == []
    assert fake.calls["delete_bank_memories"] == 2  # live banks only, never a demo bank
    summary = api.get("/memory/amma/summary")
    assert summary["sessions"] == [] and summary["consent"]["tell_family"] is True
    # after Reset the same scam alerts again (de-dup keys were cleared)
    assert api.message_check()["alert_sent"] is True


def test_notebook_templates_before_replay_and_saved_snapshots_after(api: Api, rt: Runtime, state_dir: Path) -> None:
    day12_state(state_dir)
    nb = api.get("/notebook/amma")
    days = [d["day"] for d in nb["days"]]
    assert 1 in days and 12 in days
    assert all(len(d["models"]) == 4 for d in nb["days"])
    assert nb["diffs"]
    assert nb["days"][0]["models"][0]["based_on"] == ["scoreboard (simulated template)"]
    api.get("/notebook/nobody", status=404)

    # once the replay saved snapshots, those win
    snap = template_snapshot("amma", rt.seed_scoreboard("amma", 12), day=12, clock=CLOCK)
    save_snapshot("amma", snap, notebook_dir=rt.notebook_dir)
    nb = api.get("/notebook/amma")
    assert [d["day"] for d in nb["days"]] == [12]


def test_dashboard_shows_in_process_stop_and_day8_history(api: Api, state_dir: Path) -> None:
    day12_state(state_dir)
    api.post("/demo/state", {"day": 12})
    api.message_check()
    dash = api.get("/dashboard/amma")
    assert dash["sim_now"] == "2026-12-06T18:00:00+05:30"
    stops = [a for a in dash["alerts"] if a["kind"] == "stop"]
    assert [a["summary_en"] for a in stops] == ["Amma stopped a fake-police message"] * 2
    assert stops[0]["at"].startswith("2026-12-06") and stops[1]["at"].startswith("2026-12-02")  # newest first
    assert any(c["source"] == "rule" for c in stops[0]["chips"])
    assert dash["practice"] == {"send_money": "practice"}
    skills = {s["kc"]: s for s in dash["skills"]}
    assert skills["find_star"]["level"] == 2 and skills["open_phone_app"]["level"] == 3
    assert any(s["kc"] == "find_star" and s["proof_count"] == 5 for s in dash["slips"])
    api.get("/dashboard/nobody", status=404)


def test_chart_with_and_without_the_file(api: Api, rt: Runtime) -> None:
    assert api.get("/metrics/chart") == {"simulated": True, "seed": None, "metrics": [], "pilot": None,
                                         "pilot_n": None}
    rt.metrics_dir.mkdir(parents=True, exist_ok=True)
    chart = {"simulated": True, "seed": 7, "metrics": [{
        "metric_id": "wrong_taps", "title_en": "Wrong taps per session", "unit": "taps",
        "series": [{"memory": "on", "points": [{"day": 1, "value": 3.0}, {"day": 12, "value": 0.5}]},
                   {"memory": "off", "points": [{"day": 1, "value": 3.0}, {"day": 12, "value": 2.8}]}]}]}
    (rt.metrics_dir / "chart.json").write_text(json.dumps(chart), encoding="utf-8")
    (rt.metrics_dir / "pilot.json").write_text(json.dumps({"pilot_n": 4, "values": {"wrong_taps": 1.5}}),
                                               encoding="utf-8")
    res = api.get("/metrics/chart")
    assert res["simulated"] is True and res["seed"] == 7
    assert res["metrics"][0]["metric_id"] == "wrong_taps"
    assert res["pilot"] == {"wrong_taps": 1.5} and res["pilot_n"] == 4
    # a broken file never 5xxs
    (rt.metrics_dir / "chart.json").write_text("{not json", encoding="utf-8")
    assert api.get("/metrics/chart")["metrics"] == []


def test_chart_merges_pilot_by_metric_id_with_the_real_chart(api: Api, rt: Runtime) -> None:
    """CONTRACTS 7: GET /metrics/chart = data/metrics/chart.json + pilot.json keyed by metric_id."""
    real = Path(__file__).resolve().parents[2] / "data" / "metrics" / "chart.json"
    rt.metrics_dir.mkdir(parents=True, exist_ok=True)
    (rt.metrics_dir / "chart.json").write_text(real.read_text(encoding="utf-8"), encoding="utf-8")
    without = api.get("/metrics/chart")
    ids = [m["metric_id"] for m in without["metrics"]]
    assert "understood_first_time" in ids and without["pilot"] is None and without["simulated"] is True
    pilot = {"pilot_n": 3, "values": {"understood_first_time": 0.6, "not_a_metric": 1.0, "wrong_taps": "lots"}}
    (rt.metrics_dir / "pilot.json").write_text(json.dumps(pilot), encoding="utf-8")
    res = api.get("/metrics/chart")
    assert res["pilot"] == {"understood_first_time": 0.6} and res["pilot_n"] == 3
    assert res["metrics"] == without["metrics"] and res["simulated"] is True  # replay lines unchanged
    # the flat shape works too
    (rt.metrics_dir / "pilot.json").write_text(json.dumps({"pilot_n": 2, "wrong_taps": 1.0}), encoding="utf-8")
    assert api.get("/metrics/chart")["pilot"] == {"wrong_taps": 1.0}
    # a pilot file with no usable number shows no pilot line (and no n)
    (rt.metrics_dir / "pilot.json").write_text(json.dumps({"pilot_n": 2, "values": {}}), encoding="utf-8")
    assert api.get("/metrics/chart")["pilot_n"] is None
