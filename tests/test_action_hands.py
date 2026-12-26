"""Cartoon 24: tearing something small off with the left hand stopped the drawing (KeyError 'L'), and so did picking up a room's own furniture."""
import json

import pytest

from builder import stage


@pytest.fixture(autouse=True)
def _nothing_learned(monkeypatch):
    monkeypatch.setattr(stage, "learned", lambda k: {})


def _plan(place, *shots):
    tidy = [dict(stage.tidy(x, place), say="some words here") for x in shots]
    return [stage.order(x, place, False, 2.2, "x", seed=i) for i, x in enumerate(stage.carry([{"place": place, "night": False, "shots": tidy}])[0]["shots"])]


@pytest.mark.parametrize("spot", ["left", "right"])
@pytest.mark.parametrize("kind", ["paper", "bottle", "phone", "notice", "vase"])
def test_a_small_thing_is_torn_off_from_either_side(kind, spot):
    for place in ("bathroom", "living_room", "street"):
        a = _plan(place, {"cast": [{"who": "neighbor", "spot": spot, "holds": "pan"}], "things": [{"kind": kind, "spot": "middle"}], "action": [{"who": "neighbor", "do": "tear off", "what": kind}]})[0]
        json.dumps(a)
        assert any(e["do"] == "held" for o in a["objects"] if o["kind"] == kind for e in o["events"]), (place, kind, spot)


@pytest.mark.parametrize("do", ["pick up", "throw", "drop", "put", "attach", "tear off"])
def test_furniture_of_the_room_can_be_carried(do):
    for place, kind in (("living_room", "couch"), ("bathroom", "toilet"), ("bathroom", "bathtub")):
        to = {"to": {"throw": "wall", "put": "floor", "attach": "door"}[do]} if do in ("throw", "put", "attach") else {}
        for spot in ("left", "right"):
            a = _plan(place, {"cast": [{"who": "gus", "spot": spot}], "action": [dict(to, who="gus", do=do, what=kind)]})[0]
            json.dumps(a)
            assert any(o["kind"] == kind for o in a["objects"]), (place, do)


def test_hitting_a_spot_with_nothing_there_never_stops_the_drawing():
    for place in ("living_room", "street"):
        for do in ("hit", "kick", "push", "drag", "press"):
            for to in ("floor", "ground", "middle", "right"):
                assert not _plan(place, {"cast": [{"who": "gus", "spot": "left"}], "action": [{"who": "gus", "do": do, "to": to}]})[0].get("objects"), (place, do, to)
