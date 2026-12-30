"""Pointing, waving in, going through a door, pulling at the own clothes, a door that comes off (builder/gestures.py), and the pictures that were clear already: the causes cartoon 57 lost its pictures for."""
import pytest

from builder import drawable, perform, preview, quality
from tests import test_lasting
from tests.test_lasting import _fresh, _one, _orders, _story, _thing  # noqa: F401

TWO = (("gus", "left", "stand"), ("wife", "right", "stand"))
ALONE = (("gus", "middle", "stand"),)
OFF = {"who": "gus", "do": "drag", "to": "door"}


def _shot(say, *a, **k):
    """A shot with the story's own words on it, which the plan's clean-up doesn't know."""
    told = {q: k.pop(q) for q in ("doer", "deed", "touch", "when") if q in k}
    return dict(test_lasting._shot(say, *a, **k), **told)


def _done(shot, tmp_path, *before):
    """(the shot after carrying, how it's drawn)"""
    out = _story(("living_room", *before, shot))
    return out[0]["shots"][-1], _orders(out, tmp_path)[-1]


@pytest.mark.parametrize("deed, how", [("points at the empty doorway", "point"), ("jerks his thumb over his shoulder at the door", "thumb"), ("beckons toward the open door", "beckon")])
def test_a_gesture_at_the_door_touches_nothing(tmp_path, deed, how):
    x, o = _done(_shot("so there it is", TWO, [{"who": "gus", "do": "tap", "to": "door"}], doer="gus", deed=deed), tmp_path)
    assert [(a["do"], a["aim"]) for a in x["action"]] == [("tap", how)]
    assert o["wall"]["kind"] == "door" and not [e for q in o["objects"] if q["kind"] == "door" for e in q["events"] if e["do"] in ("hit", "open", "break")]
    assert {"R", "L"} & set(_one(o, "gus")["beats"]) and not [c for c in o.get("contacts") or [] if c["what"] == "door" and not c.get("own")]


def test_the_clock_somebody_points_at_hangs_on_the_wall(tmp_path):
    _, o = _done(_shot("you have one hour", TWO, [{"who": "wife", "do": "tap", "to": "clock"}], doer="wife", deed="points at the clock on the wall"), tmp_path)
    clock = next(q for q in o["objects"] if q["kind"] == "clock")
    assert o["wall"]["kind"] == "wall" and clock["at"][2] > 1.4


def test_a_real_touch_stays_one():
    out = _story(("living_room", _shot("she pokes you", TWO, [{"who": "wife", "do": "poke", "to": "gus"}], doer="wife", deed="points a finger and pokes his chest")))
    assert not out[0]["shots"][0]["action"][0].get("aim")


def test_who_is_waved_in_walks_in(tmp_path):
    x, o = _done(_shot("so she calls her brother in", TWO, [{"who": "wife", "do": "pull", "to": "gus"}], doer="wife", deed="waves him in with a big arm"), tmp_path)
    assert x["action"][0]["aim"] == "call"
    root = _one(o, "gus")["beats"]["root"]
    assert abs(root[0][1] - root[-1][1]) > .4


@pytest.mark.parametrize("say, way", [("so you run out the door", "out"), ("you hurl yourself out the front door", "dive"), ("and you run back inside", "in")])
def test_through_the_door_means_through_it(tmp_path, say, way):
    x, o = _done(_shot(say, TWO, doer="gus", deed="moves fast"), tmp_path)
    a, g = x["action"][0], _one(o, "gus")
    assert (a["do"], a["way"]) == ("open", way) and o["wall"]["kind"] == "door"
    ys = [r[2] for r in g["beats"]["root"]]
    assert (ys[0] > ys[-1]) == (way == "in") and ("dive" in g["beats"]) == (way == "dive")


def test_out_of_breath_is_no_door():
    assert not _story(("living_room", _shot("you run out of breath", ALONE, doer="gus", deed="pants")))[0]["shots"][0].get("action")


def test_the_own_hoodie_and_the_own_hand(tmp_path):
    x, o = _done(_shot("you drag yourself", ALONE, [{"who": "gus", "do": "drag", "to": "gus"}], doer="gus", deed="yanks at his own hoodie"), tmp_path)
    assert x["action"][0]["own"] == "clothes" and {"R", "L", "lean"} <= set(_one(o, "gus")["beats"])
    x, o = _done(_shot("deal", ALONE, [{"who": "gus", "do": "shake", "to": "gus"}], doer="gus", deed="shakes his own hand"), tmp_path)
    assert x["action"][0]["own"] == "hand" and {"R", "L"} <= set(_one(o, "gus")["beats"])


def test_a_hand_doesnt_hide_the_tears():
    wipe = {"who": "gus", "do": "tap", "to": "gus", "part": "face"}
    x = _story(("living_room", _shot("you're crying", (("gus", "middle", "cry"),), [wipe], doer="gus", deed="sobs loudly")))[0]["shots"][0]
    assert not x.get("action") and x["cast"][0]["does"] == "cry" and x["cast"][0]["body"]["sob"]


def test_crying_and_dancing_keeps_the_dance(tmp_path):
    said = dict(_shot("you're crying, you're dancing", ALONE, doer="gus", deed="cries happily"))
    said["cast"] = [dict(said["cast"][0], does="cry", next={"does": "dance", "mood": "", "word": ""}, body=["tremble"])]
    x, o = _done(said, tmp_path)
    assert x["cast"][0]["next"]["does"] == "dance" and {"sob", "tremble"} <= set(x["cast"][0]["body"]) and o["cast"]


def test_a_whisper_leans_to_the_other(tmp_path):
    said = _shot("and she whispers", TWO, doer="wife", deed="leans in and whispers")
    said["cast"][1]["does"] = "lean in"                             # a move that computer learned by itself
    x, o = _done(said, tmp_path)
    w, g = _one(o, "wife"), _one(o, "gus")
    assert x["leans"] == {"wife": True} and abs(w["beats"]["root"][-1][1] - g["at"][0]) < .8 and w["beats"]["lean"][-1][1] > 0


def test_a_door_that_comes_off_stays_in_the_hand(tmp_path):
    out = _story(("living_room", _shot("the door comes right off", ALONE, [OFF]), _shot("you hold it", ALONE, [{"who": "gus", "do": "feel", "to": "door"}])))
    o = _orders(out, tmp_path)
    assert out[0]["shots"][0]["action"][0]["comes_off"] and "off" in [e["do"] for q in o[0]["objects"] if q["kind"] == "door" for e in q["events"]]
    assert o[1]["wall"].get("loose") and _one(o[1], "gus")["beats"]["R"]


def test_a_door_that_is_kicked_down_falls_and_stays_down(tmp_path):
    kick = {"who": "gus", "do": "kick", "to": "door", "ends": "falls"}
    out = _story(("living_room", _shot("he kicks the door down", ALONE, [kick]), _shot("so you stand there", ALONE, [{"who": "gus", "do": "tap", "to": "door"}], doer="gus", deed="points at the doorway")))
    o = _orders(out, tmp_path)
    assert [e["way"] for q in o[0]["objects"] if q["kind"] == "door" for e in q["events"] if e["do"] == "break"] == [-1]
    assert o[1]["wall"].get("down")


def test_a_look_back_has_the_whole_door_and_later_it_is_broken_again(tmp_path):
    kick = {"who": "gus", "do": "kick", "to": "door", "ends": "falls"}
    knock = {"who": "gus", "do": "knock on", "to": "door"}
    out = _story(("living_room", _shot("he kicks the door down", ALONE, [kick])), ("living_room", _shot("you barely touched that door", ALONE, [knock], when="earlier")), ("living_room", _shot("and now", ALONE, [{"who": "gus", "do": "tap", "to": "door"}], doer="gus", deed="points at the doorway")))
    out_orders = _orders(out, tmp_path)
    if any(x.get("when") == "earlier" for x in out[1]["shots"]):
        assert not out_orders[1]["wall"].get("down")
    assert out_orders[2]["wall"].get("down")


def test_the_door_hole_is_the_broken_front_door(tmp_path):
    kick = {"who": "gus", "do": "kick", "to": "door", "ends": "falls"}
    hole = _shot("look at that", ALONE, [{"who": "gus", "do": "feel", "to": "door"}], [_thing("hole", "wall")])
    hole["action"][0]["to"] = hole["things"][0]["kind"] = "door hole"      # a thing that computer learned by itself
    x, o = _done(hole, tmp_path, _shot("he kicks the door down", ALONE, [kick]))
    assert [a["to"] for a in x["action"]] == ["door"] and not [t for t in x["things"] if t["kind"] == "door hole"]
    assert "door hole" not in [q["kind"] for q in [*o["objects"], *o["props"]]]


def test_sobbing_is_crying():
    assert perform.told_by("sobs with heaving shoulders", "cry") and perform.told_by("hurls himself out", "fly") and not perform.told_by("sits down", "cry") and not perform.told_by("sits", None)
    x = dict(_shot("you're crying", (("gus", "middle", "cry"),), doer="gus", deed="sobs with heaving shoulders"), kind="action")
    assert not perform.lacks(x, "living_room")


def test_a_clear_test_picture_isnt_planned_anew(tmp_path, monkeypatch):
    x = dict(_shot("you juggle knives", ALONE, doer="gus", deed="juggles nine knives", touch="hands on the knives"), kind="action")
    assert perform.lacks(x, "living_room")
    drawable._as_tried(x, {"does": "cry", "joke": "he sobs"})
    assert x["tried"] and not perform.lacks(x, "living_room") and x["shows"] == "he sobs" and not x["deed"]
    shots = [x, dict(_shot("so what"), trouble="nobody can see it"), dict(x, trouble="too small")]
    monkeypatch.setattr(preview, "stills", lambda *a: ([None] * 3, {}))
    assert list(preview._seen(shots, None, tmp_path, lambda t: None, "first")[0]) == [2]
    monkeypatch.setattr(preview, "stills", lambda *a: ([None] * 3, {3: "no"}))
    assert 3 in preview._seen(shots, None, tmp_path, lambda t: None, "again")[0]      # what can't be drawn is always planned again


def test_a_repair_that_draws_the_same_isnt_drawn():
    a = dict(_story(("living_room", _shot("so what", TWO)))[0]["shots"][0], place="living_room", seconds=2.0)
    b = dict(a, why="in other words")
    c = dict(a, cast=[dict(a["cast"][0], does="jump"), a["cast"][1]])
    assert quality._drawn_alike(a, b) and quality.refused(a, b) and not quality._drawn_alike(a, c) and not quality._drawn_alike(dict(a, seconds=None), b)
