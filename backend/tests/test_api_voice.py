"""Voice routes over HTTP (CONTRACTS 7, 8): every intent ends in one confirm_intent item; the
transcript is never read back; fakes only (FakeSTT bytes ``b"text:<words>"``, FakeLLM)."""

from __future__ import annotations

from app.data import load_voice_lines
from app.runtime import Runtime
from tests.api_helpers import Api
from tests.conftest_runtime import api, client, rt, state_dir  # noqa: F401


def test_intent_text_video_call(api: Api) -> None:
    res = api.post("/voice/intent_text", {"elder_id": "amma", "text": "video call chinna"})
    assert res["transcript"] == "video call chinna"
    assert (res["intent"], res["contact_id"], res["amount"]) == ("video_call", "chinna", None)
    assert res["path_used"][0] == "stt:text" and res["path_used"][1:] == ["intent:fake"]
    g = res["guidance"]
    assert (g["action"], g["line_id"], g["contact_id"], g["hint_level"], g["wait_ms_before_hint"]) == \
        ("confirm_intent", "confirm_video_call__chinna", "chinna", 0, 0)


def test_intent_text_unknown_shows_tiles(api: Api) -> None:
    res = api.post("/voice/intent_text", {"elder_id": "amma", "text": "the weather is nice"})
    assert res["intent"] == "unknown" and res["contact_id"] is None
    assert res["guidance"]["line_id"] == "confirm_not_understood"


def test_im_lost_outside_a_session_goes_home(api: Api) -> None:
    res = api.post("/voice/intent_text", {"elder_id": "amma", "text": "I am lost"})
    assert res["intent"] == "im_lost"
    g = res["guidance"]
    assert (g["action"], g["line_id"], g["navigate_to"]) == ("confirm_intent", "rescue_take_me_back", "home.main")


def test_intent_text_errors(api: Api) -> None:
    api.post("/voice/intent_text", {"elder_id": "nobody", "text": "video call chinna"}, status=404)
    api.post("/voice/intent_text", {"elder_id": "amma", "text": ""}, status=422)


def test_voice_intent_multipart(api: Api, rt: Runtime) -> None:
    r = api.client.post("/api/voice/intent", data={"elder_id": "amma"},
                        files={"audio": ("clip.webm", b"text:video call chinna", "audio/webm;codecs=opus")})
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["transcript"] == "video call chinna"
    assert res["path_used"] == ["stt:fake", "intent:fake"]
    assert res["guidance"]["line_id"] == "confirm_video_call__chinna"

    # unintelligible audio -> no transcript -> picture tiles, never a 5xx
    r = api.client.post("/api/voice/intent", data={"elder_id": "amma"},
                        files={"audio": ("clip.webm", b"\x1a\x45\xdf\xa3 noise", "audio/webm")})
    assert r.status_code == 200, r.text
    res = r.json()
    assert res["transcript"] is None and res["intent"] == "unknown"
    assert res["guidance"]["line_id"] == "confirm_not_understood"
    assert res["path_used"] == ["stt:fake:empty", "stt:none", "intent:tiles"]


def test_voice_intent_multipart_errors(api: Api) -> None:
    r = api.client.post("/api/voice/intent", data={"elder_id": "amma"})
    assert r.status_code == 422
    r = api.client.post("/api/voice/intent", data={"elder_id": "nobody"},
                        files={"audio": ("clip.webm", b"text:video call chinna", "audio/webm")})
    assert r.status_code == 404
    r = api.client.post("/api/voice/intent", content=b"{}", headers={"content-type": "application/json"})
    assert r.status_code == 422


def test_voice_lines_resolve_the_trusted_person_variant(api: Api) -> None:
    res = api.get("/voice/lines?elder_id=amma&ids=consent_ask,stop_call_1930")
    assert [(x["requested_id"], x["line_id"]) for x in res["lines"]] == [
        ("consent_ask", "consent_ask__chinna"), ("stop_call_1930", "stop_call_1930")]
    assert all(x["subtitle_en"] for x in res["lines"])
    rows = load_voice_lines()  # audio only for APPROVED rows, else subtitle only
    assert all(x["audio_url"] == (f"/voice/{x['line_id']}.mp3" if rows[x["line_id"]].status == "APPROVED" else None)
               for x in res["lines"])
    nanna = api.get("/voice/lines?elder_id=nanna&ids=consent_ask")
    assert nanna["lines"][0]["line_id"] == "consent_ask"  # Nanna's trusted person has no variant
    api.get("/voice/lines?elder_id=amma&ids=no_such_line", status=404)
    api.get("/voice/lines?elder_id=nobody&ids=consent_ask", status=404)
    api.get("/voice/lines?elder_id=amma&ids=BAD!", status=422)


def test_clip_slots(api: Api) -> None:
    res = api.get("/voice/clip_slots")
    slots = res["slots"]
    assert slots and all(s["clip_file"] for s in slots)
    assert all(s["has_clip"] is False and s["clip_url"] is None for s in slots)  # clip_map.json is empty
    assert {"celebrate_alone", "vc_star_praise"} <= {s["line_id"] for s in slots}
