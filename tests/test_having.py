"""What somebody has already: a thing in the hands, a place on the floor, a free arm next to the box (builder/having.py), the causes cartoon 59 lost its pictures for."""
import pytest

from builder import gestures, having
from tests.test_gestures import ALONE, TWO, _shot
from tests.test_lasting import _fresh, _one, _orders, _story  # noqa: F401

PICK = {"who": "gus", "do": "pick up", "what": "parcel"}


def _done(shot, tmp_path, *before, place="street"):
    """(the shot after carrying, how it's drawn)"""
    out = _story((place, *before, shot))
    return out[-1]["shots"][-1], _orders(out, tmp_path)[-1]


def _thing(o, kind):
    return next((q for q in o["objects"] if q["kind"] == kind), None)


def _held(shot, who, kind):
    next(c for c in shot["cast"] if c["who"] == who)["holds"] = kind
    return shot


def _box(say, acts=(), cast=TWO, who="gus", kind="parcel", **k):
    return _held(_shot(say, cast, list(acts), **k), who, kind)


BOSS = (("gus", "left", "stand"), ("boss", "right", "stand"))


def test_what_is_in_the_arms_isnt_picked_up_again(tmp_path):
    x, o = _done(_box("you're right here", [PICK], BOSS, doer="gus", deed="jumps up and down between them, waving one arm high over his head"), tmp_path, _box("so you stand there", cast=BOSS))
    assert [(a["do"], a.get("own")) for a in x["action"]] == [("tap", "wave")]
    right = [q[1]["b"] for q in _one(o, "gus")["beats"]["R"] if q[1]]
    assert max(b[2] for b in right) > 1.8 and max(b[0] for b in right) - min(b[0] for b in right) > .3
    assert _thing(o, "parcel")["events"][0]["hand"] == "L"


def test_words_that_pick_it_up_still_do():
    out = _story(("street", _box("so you stand there", cast=BOSS), _box("you grab the parcel", [PICK], BOSS, doer="gus", deed="bends and grabs the parcel off the ground")))
    assert [a["do"] for a in out[0]["shots"][-1]["action"]] == ["pick up"]


def test_a_shaken_head_is_no_hand_on_the_box():
    cast = (("gus", "left", "stand"), ("boss", "right", "shake head"))
    out = _story(("street", _shot("nobody took it", cast, [{"who": "boss", "do": "tap", "to": "parcel"}], things=("parcel",), doer="boss", deed="shakes his head slowly")))
    assert not [a for a in out[0]["shots"][0].get("action") or [] if a["do"] == "tap"]


def test_the_doorbell_is_on_the_wall(tmp_path):
    x, o = _done(_shot("you ring your own doorbell", ALONE, [{"who": "gus", "do": "press", "to": "doorbell"}], things=("doorbell",), doer="gus", deed="presses the doorbell"), tmp_path)
    assert x["action"][0]["to"] == "door" and o["wall"]["kind"] == "door" and o["wall"]["bell"]
    assert not [e for e in (_thing(o, "door") or {"events": []})["events"] if e["do"] in ("hit", "open")]


def test_who_is_slapped_down_falls_from_the_slap():
    cast = (("wife", "left", "stand"), ("gus", "right", "fall"))
    out = _story(("street", _shot("she slaps you so hard you fall over", cast, [{"who": "wife", "do": "slap", "to": "gus", "ends": "falls over"}], doer="wife", deed="slaps his face"),
                  _shot("and there you are", cast)))
    first, then = out[0]["shots"]
    assert next(c for c in first["cast"] if c["who"] == "gus")["does"] != "fall" and "gus" in first["ends_down"]
    assert then["down"] == ["gus"]


def test_who_gets_up_lies_there_no_more():
    lies = (("gus", "left", "fall"), ("boss", "right", "stand"))
    out = _story(("street", _shot("you fall over", lies), _shot("and you say sorry", BOSS), _shot("again and again", BOSS)))
    assert not out[0]["shots"][1].get("down") and not out[0]["shots"][2].get("down")


def test_rolling_on_the_back_with_the_money_up(tmp_path):
    x, o = _done(_box("three dollars saved", [{"who": "gus", "do": "pick up", "what": "money"}], BOSS, kind="money", doer="gus", deed="lies on his back and thrusts three bills up into the air in his fist"), tmp_path)
    assert x["down"] == ["gus"] and x["action"][0]["own"] == "high"
    held = _thing(o, "money")["events"]
    assert len(held) == 1 and (held[0]["do"], held[0]["hand"]) == ("held", "L")      # the arm that is up in the air as they lie there


def test_a_parcel_is_torn_out_of_the_arms(tmp_path):
    x, o = _done(_box("the boss tears the parcel out of your arms", [{"who": "boss", "do": "tear off", "what": "parcel"}], BOSS, doer="boss", deed="tears the parcel out of his arms"), tmp_path, _box("so you stand there", cast=BOSS))
    assert [e["by"] for e in _thing(o, "parcel")["events"] if e["do"] == "held"] == ["gus", "boss"]


@pytest.mark.parametrize("deed, own, count", [("holds up three fingers", "up", 3), ("holds out his open palm", "palm", None), ("jabs his thumb at his own chest", "me", None)])
def test_the_free_arm_says_it(tmp_path, deed, own, count):
    x, o = _done(_shot("that's the deal", BOSS, doer="boss", deed=deed), tmp_path)
    a = x["action"][0]
    assert (a["own"], a["count"]) == (own, count)
    assert bool(_thing(o, "fingers")) == bool(count)
    if own == "up":                                                 # the arm between the two of them
        assert _one(o, "boss")["beats"]["R"] and _thing(o, "fingers")["text"] == "3"


def test_a_flat_hand_that_lands_on_something_is_a_touch():
    out = _story(("street", _shot("he pats the car", ALONE, [{"who": "gus", "do": "pat", "to": "car"}], things=("car",), doer="gus", deed="pats it with his flat hand")))
    assert not out[0]["shots"][0]["action"][0].get("own")


def test_out_of_the_bath_is_over_its_edge(tmp_path):
    assert not gestures.OUT.search("storms out of her bath") and gestures.OUT.search("storms out of the house") and gestures.OUT.search("runs out")
    x, o = _done(_shot("your neighbor storms out of her bath", (("neighbor", "middle", "stand up"),), doer="neighbor", deed="stomps out of the bathtub"), tmp_path, place="bathroom")
    way = _one(o, "neighbor")["shift"]
    assert x["bath"] == "neighbor" and way[0][2] > 1 and way[-1][1:3] == [0, 0] and max(r[3] for r in way) > .55


def test_dragged_by_the_feet_is_seen_to_move(tmp_path):
    _, o = _done(_box("so he drags you off by the ankles", [{"who": "boss", "do": "drag", "to": "gus", "ends": "by the ankles"}], BOSS, doer="boss", deed="drags him by the ankles"), tmp_path)
    root = _one(o, "boss")["beats"]["root"]
    assert root[-1][1] - min(r[1] for r in root) > .8 and not [e for e in (_thing(o, "parcel") or {"events": []})["events"] if e["do"] == "held"]


def test_a_parcel_at_a_door_stands_on_the_ground(tmp_path):
    out = _story(("street", _box("you put it at a door", [{"who": "gus", "do": "put", "what": "parcel", "to": "door"}], ALONE, doer="gus", deed="puts the parcel at the door"), _shot("and leave", ALONE)))
    w = next(w for w in out[0]["shots"][-1]["world"] if w["kind"] == "parcel")
    assert not w.get("on") and w["spot"] == "front door"


def test_they_stand_beside_who_is_at_the_door(tmp_path):
    cast = (("wife", "front door", "stand"), ("gus", "left", "stand"), ("boss", "right", "stand"))
    _, o = _done(_box("no, he's at work", cast=cast, doer="wife", deed="says it with a smile", place="street"), tmp_path)
    x = {w: _one(o, w)["at"] for w in ("wife", "gus", "boss")}
    assert x["gus"][0] < x["wife"][0] - .6 and x["boss"][0] > x["wife"][0] + .6 and min(q[1] for q in x.values()) > 1
