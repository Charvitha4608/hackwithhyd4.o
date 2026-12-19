"""Sahay learns HER words (docs/CONTRACTS.md 8 "Learned words"): when it does not understand her
and she picks a person's picture tile, the phrase is remembered, so next time it understands her
straight away, still confirmed with a photo + tick.

Guarantees tested here: learning only from her own tile choice (one-shot utterance id); numbers
are never learned or retained (invariant 4); memory OFF neither learns nor uses learned words; a
learned phrase never overrides what the ladder did understand; Reset forgets it all.
"""

from __future__ import annotations

from datetime import date

import pytest

from app.engine.learner import LearnedWord, Scoreboard, learn_word
from app.llm.keywords import learnable_phrase, match_learned
from app.runtime import Runtime
from tests.api_helpers import Api
from tests.conftest_runtime import api, client, rt, state_dir  # noqa: F401

D1, D2 = date(2026, 11, 25), date(2026, 11, 26)


# -- pure helpers ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "phrase"),
    [
        ("Call the boy!", "call the boy"),
        ("send 500 rupees to the boy", "send rupees to the boy"),  # amounts are never learned
        ("Rs.5,000 to the boy", "to the boy"),
        ("123 456", None),
        ("", None),
        (None, None),
        ("one two three four five six seven eight nine", None),  # a story, not a phrase
    ],
)
def test_learnable_phrase(text: str | None, phrase: str | None) -> None:
    assert learnable_phrase(text) == phrase


def test_match_learned_is_whole_phrase_and_refuses_ties() -> None:
    words = {"call the boy": ("video_call", "chinna")}
    assert match_learned("Call the boy", words) == "call the boy"
    assert match_learned("call the boys", words) == "call the boy"  # one letter off is fine
    assert match_learned("video call the boy teacher", words) is None  # not the whole phrase
    assert match_learned("call the boy", {}) is None
    # "call the bo" is exactly as close to both, and they mean different people: show tiles
    tie = {"call the boy": ("video_call", "chinna"), "call the bot": ("video_call", "ravi")}
    assert match_learned("call the bo", tie) is None
    same = {"call the boy": ("video_call", "chinna"), "call the bot": ("video_call", "chinna")}
    assert match_learned("call the bo", same) in same  # same meaning: no ambiguity


def test_learn_word_counts_repeats_and_a_correction_replaces() -> None:
    sb = Scoreboard(elder_id="amma")
    learn_word(sb, "call the boy", "video_call", "chinna", on=D1)
    learn_word(sb, "call the boy", "video_call", "chinna", on=D2)
    assert sb.words["call the boy"] == LearnedWord("video_call", "chinna", [D1, D2])
    learn_word(sb, "call the boy", "video_call", "ravi", on=D2)  # she chose someone else this time
    assert sb.words["call the boy"] == LearnedWord("video_call", "ravi", [D2])
    assert Scoreboard.from_dict(sb.to_dict()).words == sb.words


# -- over HTTP ------------------------------------------------------------------------------------


def say(api: Api, text: str) -> dict:
    return api.post("/voice/intent_text", {"elder_id": "amma", "text": text})


def learn(api: Api, utterance_id: str, intent: str = "video_call", contact: str = "chinna", *,
          status: int = 200) -> dict:
    return api.post("/voice/learn", {"elder_id": "amma", "utterance_id": utterance_id, "intent": intent,
                                     "contact_id": contact}, status=status)


def live_lines(rt: Runtime) -> list[str]:
    return [it.content for bank, _, it in rt.gateway.adapter.retained if bank == "sahay-amma-live"]


def test_learns_her_words_then_understands_them(api: Api, rt: Runtime) -> None:
    first = say(api, "call the boy")
    assert (first["intent"], first["contact_id"]) == ("video_call", None)  # not understood: tiles
    assert first["guidance"]["line_id"] == "confirm_not_understood"
    utt = first["utterance_id"]
    assert utt

    res = learn(api, utt)
    assert res["learned"] is True and res["phrase"] == "call the boy"
    assert res["line"] == ('Amma said "call the boy" and chose Arjun (chinna) for a video call; '
                           "next time Sahay understands these words.")
    assert res["line"] in live_lines(rt)

    again = say(api, "Call the boy")
    assert (again["intent"], again["contact_id"]) == ("video_call", "chinna")
    assert again["path_used"][-1] == "intent:learned" and again["utterance_id"] is None
    g = again["guidance"]
    assert (g["action"], g["line_id"], g["contact_id"]) == ("confirm_intent", "confirm_video_call__chinna", "chinna")
    chip = g["chips"][0]
    assert chip["source"] == "own" and chip["proof_count"] == 1 and chip["last_seen"]
    assert chip["text"] == 'Learned from you: "call the boy" means a video call with Arjun'


def test_a_completely_unknown_phrase_can_be_learned(api: Api) -> None:
    first = say(api, "pachha app")
    assert first["intent"] == "unknown"
    learn(api, first["utterance_id"])
    again = say(api, "pachha app")
    assert (again["intent"], again["contact_id"], again["path_used"][-1]) == ("video_call", "chinna", "intent:learned")


def test_money_phrase_learns_the_person_never_the_amount(api: Api, rt: Runtime) -> None:
    first = say(api, "send 500 to the boy")
    res = learn(api, first["utterance_id"], "send_money")
    assert res["phrase"] == "send to the boy"
    assert not any("500" in line for line in live_lines(rt))
    again = say(api, "send 700 to the boy")
    assert (again["intent"], again["contact_id"], again["amount"]) == ("send_money", "chinna", 700)
    assert again["path_used"][-1] == "intent:learned"


def test_utterance_ids_are_one_shot_and_per_elder(api: Api) -> None:
    utt = say(api, "call the boy")["utterance_id"]
    learn(api, utt)
    learn(api, utt, status=404)  # used up
    utt2 = say(api, "call the girl")["utterance_id"]
    api.post("/voice/learn", {"elder_id": "nanna", "utterance_id": utt2, "intent": "video_call",
                              "contact_id": "ravi"}, status=404)  # not his sentence
    learn(api, "utt_unknown", status=404)


def test_only_a_family_contact_and_a_tile_task_can_be_learned(api: Api) -> None:
    utt = say(api, "call the boy")["utterance_id"]
    learn(api, utt, contact="new", status=404)  # a new payee is never a learned person
    learn(api, utt, intent="im_lost", status=422)


def test_understood_requests_get_no_utterance_and_are_never_overridden(api: Api) -> None:
    utt = say(api, "video call ravi")
    assert utt["contact_id"] == "ravi" and utt["utterance_id"] is None
    learn(api, say(api, "video call the boy")["utterance_id"])
    # the ladder understood Ravi: the learned phrase must not change that
    res = say(api, "video call ravi")
    assert res["contact_id"] == "ravi" and "intent:learned" not in res["path_used"]


def test_memory_off_neither_learns_nor_uses_learned_words(api: Api, rt: Runtime) -> None:
    utt = say(api, "call the boy")["utterance_id"]
    learn(api, utt)
    api.post("/demo/state", {"memory": "off"})
    off = say(api, "call the boy")
    assert off["contact_id"] is None and off["utterance_id"] is None  # nothing used, nothing kept

    api.post("/demo/state", {"memory": "on"})
    utt = say(api, "ring the girl")["utterance_id"]
    api.post("/demo/state", {"memory": "off"})
    before = len(rt.gateway.adapter.retained)
    res = learn(api, utt, contact="lakshmi")
    assert res["learned"] is False and res["reason_not_learned"] == "memory is off"
    assert len(rt.gateway.adapter.retained) == before


def test_reset_forgets_learned_words(api: Api) -> None:
    learn(api, say(api, "call the boy")["utterance_id"])
    api.post("/demo/reset")
    res = say(api, "call the boy")
    assert res["contact_id"] is None and "intent:learned" not in res["path_used"]
