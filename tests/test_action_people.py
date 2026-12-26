"""Cartoon 25: whoever takes part in an action is really in the picture (KeyError 'boss'), whatever the camera, the paper or a second action does."""
import json
import random

import pytest

from builder import action, stage


@pytest.fixture(autouse=True)
def _nothing_learned(monkeypatch):
    monkeypatch.setattr(stage, "learned", lambda k: {})


def _plan(place, shot, tight=False):
    x = stage.carry([{"place": place, "night": False, "shots": [dict(stage.tidy(shot, place), say="some words here")]}])[0]["shots"][0]
    x["camera"]["tight"] = tight
    return x, stage.order(x, place, False, 2.2, "x", seed=1)


@pytest.mark.parametrize("shot", ["medium", "close", "low", "face", "top"])
def test_the_one_who_gets_the_page_is_there(shot):
    for spot in ("left", "middle"):
        _, a = _plan("office", {"cast": [{"who": "worker", "spot": "right", "holds": "paper", "text": "FLOOR SAFE?"}, {"who": "boss", "spot": spot}], "camera": {"shot": shot, "on": "worker"},
                                "action": [{"who": "worker", "do": "give", "what": "paper", "to": "boss", "text": "FLOOR SAFE?"}]}, tight=True)
        assert {c["who"] for c in a["cast"]} == {"worker", "boss"}


def test_a_face_and_a_printer_leave_the_action_whole():
    _, a = _plan("office", {"cast": [{"who": "gus", "spot": "left"}, {"who": "wife", "spot": "right"}], "camera": {"shot": "face", "on": "gus"}, "action": [{"who": "gus", "do": "kiss", "to": "wife"}]})
    assert {c["who"] for c in a["cast"]} == {"gus", "wife"}
    _, a = _plan("office", {"cast": [{"who": "gus", "spot": "left"}], "things": [{"kind": "printer", "spot": "middle"}], "camera": {"shot": "thing", "on": "middle"}, "action": [{"who": "gus", "do": "kick", "to": "printer"}]})
    assert [c["who"] for c in a["cast"]] == ["gus"]


def test_without_an_action_a_face_is_still_alone():
    _, a = _plan("office", {"cast": [{"who": "gus", "spot": "left"}, {"who": "wife", "spot": "right"}], "camera": {"shot": "face", "on": "gus"}})
    assert [c["who"] for c in a["cast"]] == ["gus"]


def test_a_second_action_never_takes_away_the_people_of_the_first():
    cast = [{"who": w, "spot": s} for w, s in (("gus", "left"), ("wife", "middle"), ("boss", "right"))]
    x, _ = _plan("office", {"cast": cast, "action": [{"who": "gus", "do": "push", "to": "wife"}, {"who": "cop", "do": "hit", "to": "gus", "with": "pan"}]})
    assert {c["who"] for c in x["cast"]} == {"gus", "wife", "cop"} and len(x["action"]) == 2
    x, _ = _plan("office", {"cast": cast, "action": [{"who": "gus", "do": "push", "to": "wife"}, {"who": "cop", "do": "hit", "to": "boss", "with": "pan"}]})
    assert [a["to"] for a in x["action"]] == ["wife"], "no room for four: the first one is shown"


def test_a_screen_with_the_camera_on_a_person():
    _plan("office", {"cast": [{"who": "gus", "spot": "left"}], "things": [{"kind": "screen", "spot": "middle"}], "camera": {"shot": "thing", "on": "gus"}})


def _random_shots(seed, count):
    r = random.Random(seed)
    people, kinds = list(stage.CAST), list(stage.OBJECTS)
    for _ in range(count):
        place = r.choice(sorted(stage.places()))
        spots, who = list(stage.places()[place]["spots"]), r.sample(people, r.choice([1, 2, 3]))
        yield place, r.random() < .5, {
            "cast": [{"who": w, "spot": r.choice(spots), "does": r.choice(stage.DOES), "holds": r.choice([None, "paper", r.choice(stage.HOLDS)]), "text": r.choice(["", "READ ME"])} for w in who],
            "things": [{"kind": r.choice(kinds), "spot": r.choice(spots)} for _ in range(r.choice([0, 1, 2]))],
            "camera": {"shot": r.choice(stage.CAMERAS), "move": r.choice(stage.MOVES), "on": r.choice([None, *people])},
            "action": [{"who": r.choice(people), "do": r.choice(list(action.VERBS)), "what": r.choice([None, *kinds]), "to": r.choice([None, *people, *kinds, *spots, "floor", "wall", "door"]), "with": r.choice([None, "pan"])}
                       for _ in range(r.choice([1, 2]))]}


def test_no_mix_of_people_things_cameras_and_actions_stops_the_drawing():
    planned = 0
    for place, tight, shot in _random_shots(25, 1500):
        if stage.tidy(shot, place):                                 # some can't be shown there at all, and the planner is told so
            json.dumps(_plan(place, shot, tight)[1])
            planned += 1
    assert planned > 1200
