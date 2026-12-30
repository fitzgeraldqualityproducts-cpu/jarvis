"""What takes more than one body or more than one room (builder/events.py), and the moments the last check looks at: the causes cartoon 56 lost its pictures for."""
import numpy as np
import pytest

from builder import beats, check, events, perform, quality, stage
from tests.test_lasting import _fresh, _one, _orders, _shot, _story, _thing  # noqa: F401

FALL = {"who": None, "do": "fall through", "to": "floor"}
OUT = {"who": "neighbor", "do": "peek out", "to": "hole", "ends": "out"}
HOLE = _thing("hole", "wall")
TWO = (("gus", "left", "stand"), ("neighbor", "middle", "stand"))
HOLD = {"who": "gus", "do": "pick up", "what": "hammer"}


def _held(o, kind):
    return [e for q in o["objects"] if q["kind"] == kind for e in q["events"] if e["do"] == "held"]


def test_who_falls_into_the_basement_is_there_from_then_on(tmp_path):
    up = dict(_shot("she calls down, was that you", TWO, [OUT], [HOLE]), shows="Her smiling face looks down through the hole at Gus in the basement.")
    out = _story(("living_room", _shot("the floor drops you into the basement", action=[FALL])), ("living_room", up, _shot("so hell no")), ("street", _shot("he runs off", place="street")), ("living_room", _shot("and sighs")))
    assert [s["place"] for s in out] == ["living_room", "basement", "street", "living_room"]
    o = _orders(out, tmp_path)
    assert o[1]["set"] == "basement" and o[1]["overhead"] and "wall" not in o[1] and o[2]["overhead"] and "overhead" not in o[4]
    assert _one(o[1], "neighbor")["beats"]["seat"]["at"][2] > 3 and _one(o[1], "gus")["at"][1] < 0


def test_a_fall_that_goes_somewhere_else_changes_no_place():
    out = _story(("living_room", _shot("the floor gives way", action=[FALL]), _shot("he sighs")))
    assert [s["place"] for s in out] == ["living_room"]
    out = _story(("living_room", _shot("the floor drops you into the basement", action=[FALL])), ("living_room", _shot("the next day you sit there")))
    assert out[-1]["place"] == "living_room"


def test_a_crowd_that_squeezes_in_is_on_every_side_of_him(tmp_path):
    x = _shot("they squeeze in around you from every side", TWO, [{"who": "neighbor", "do": "hug", "to": "gus"}], [_thing("crowd", "back")])
    o = _orders(_story(("living_room", x)), tmp_path)[0]
    got = [p for p in o["props"] if p["kind"] == "crowd"]
    assert len(got) == 1 and got[0]["ring"] and got[0]["at"][:2] == list(_one(o, "gus")["at"]) and "beats" not in _one(o, "neighbor")


def test_the_whole_street_is_invited_and_comes(tmp_path):
    x = _shot("she invites the whole street in", (("neighbor", "middle", "wave"), ("gus", "left", "stand"), ("mailman", "right", "stand")), [{"who": "neighbor", "do": "drag", "to": "mailman"}], place="street", doer="neighbor")
    o = _orders(_story(("street", x)), tmp_path)[0]
    assert next(p for p in o["props"] if p["kind"] == "crowd")["comes"] and len(_one(o, "neighbor")["beats"]["R"]) > 4


def test_the_floor_cracks_before_it_breaks(tmp_path):
    x = _shot("but that old floor is holding the entire street", action=[{"who": "gus", "do": "stroke", "to": "floor"}])
    o = _orders(_story(("living_room", x, _shot("it drops you", action=[FALL]))), tmp_path)[0]
    assert o["decks"] and max(abs(r[3]) for r in o["decks"][0]["path"]) < .2
    assert not _orders(_story(("living_room", x)), tmp_path)[0].get("decks"), "nothing breaks after it, so nothing cracks"


def test_behind_the_back_isnt_up_the_hoodie(tmp_path):
    x = _shot("you hide the hammer behind your back and say", TWO, [{"who": "gus", "do": "hide", "what": "hammer"}])
    talk = dict(_shot("no, that is art", TWO), shows="Gus presents the hole, the hammer still behind his back.")
    o = _orders(_story(("living_room", _shot("you grab a hammer", action=[HOLD]), x, talk)), tmp_path)
    for q in o[1:]:
        g, e = _one(q, "gus"), _held(q, "hammer")
        assert "bump" not in g and len(e) == 1 and g["beats"][e[0]["hand"]][-1][1]["b"][1] > 0, "the hand is behind him, and the hammer in it"
    x = _shot("you hide the hammer under your hoodie", action=[{"who": "gus", "do": "hide", "what": "hammer"}])
    assert _one(_orders(_story(("living_room", _shot("you grab a hammer", action=[HOLD]), x)), tmp_path)[1], "gus").get("bump")


def test_an_arm_around_somebody_is_no_wrestling_hold(tmp_path):
    x = dict(_shot("told you he would fall for it, honey", TWO, [{"who": "neighbor", "do": "support", "to": "gus"}]), touch="her arm around his shoulders")
    o = _orders(_story(("living_room", x)), tmp_path)[0]
    a, b = (_one(o, w)["beats"]["root"][-1] for w in ("gus", "neighbor"))
    assert abs(a[1] - b[1]) < .7 and max(abs(a[3]), abs(b[3])) < 20, "side by side, both faces to us"


def test_he_breaks_out_of_his_own_door_and_others_break_in(tmp_path):
    run = {"who": "gus", "do": "break through", "to": "door"}
    o = _orders(_story(("living_room", _shot("before she knocks"), _shot("you run through your own front door", action=[run]))), tmp_path)[1]
    assert _one(o, "gus")["beats"]["root"][-1][2] > 1 and any(e["do"] == "break" for q in o["objects"] for e in q["events"])
    o = _orders(_story(("living_room", _shot("he waits"), _shot("your wife kicks the door open to find out", (("wife", "middle", "stand"),), [dict(run, who="wife")]))), tmp_path)[1]
    assert _one(o, "wife")["beats"]["root"][-1][2] < 0


def test_what_is_held_high_is_up_there_and_a_jump_stays_a_jump(tmp_path):
    grab = _shot("you grab a hammer", action=[HOLD])
    x = dict(_shot("screaming, it was me", action=[{"who": "gus", "do": "pat", "to": "gus", "part": "chest"}]), deed="pounds his chest, the hammer held high")
    o = _orders(_story(("living_room", grab, x)), tmp_path)[1]
    e = _held(o, "hammer")
    assert len(e) == 1 and _one(o, "gus")["beats"][e[0]["hand"]][-1][1]["b"][2] > 1.5
    x = dict(_shot("screaming, it was me", (("gus", "middle", "raise"),), [{"who": "gus", "do": "pat", "to": "gus", "part": "chest"}]), deed="pounds his chest, the hammer held high")
    o = _orders(_story(("living_room", grab, x)), tmp_path)[1]
    assert _one(o, "gus")["beats"][_held(o, "hammer")[0]["hand"]][-1][1]["b"][2] > 1.5
    x = dict(_shot("you jump up and down", (("gus", "middle", "jump"),)), deed="jumps and waves the hammer high over his head")
    assert _one(_orders(_story(("living_room", grab, x)), tmp_path)[1], "gus")["does"] == "jump"


def test_you_stomp_is_a_stomp_and_counts_as_done():
    x = _shot("you stomp to call him", (("gus", "middle", "jump"),))
    x["cast"][0]["next"] = {"does": "stomp", "mood": None, "word": ""}
    c = events.meant(x)["cast"][0]
    assert c["does"] == "stomp" and not c["next"]
    done = dict(events.meant(x), deed="lifts his knee and stomps his foot down", touch="his foot hitting the floor", kind="action", doer="gus")
    assert not perform.lacks(done, "living_room")
    assert perform.lacks(dict(done, say="you grab the phone", deed="grabs the phone and stomps off", object="phone"), "living_room"), "another act isn't done by stomping"


def test_the_last_check_looks_when_it_happens():
    flat = np.full((192, 108, 3), 90, np.uint8)
    jump, words = flat.copy(), flat.copy()
    jump[20:90, 30:80], words[112:130, 10:100] = 250, 255           # words = only another caption
    assert quality.telling([flat, flat, words, flat, jump, flat, flat, flat], 3) == [0, 4, 7]
    assert quality.telling([flat, None, flat, flat], 3) == [0, 2, 3] and quality.telling([flat], 2) == [0, 0]
    assert quality.when()[0] > 0 and quality.when()[-1] < 1 and quality.looks([]) == []


def test_the_plan_asks_for_one_act_and_the_check_goes_by_the_words():
    assert "ONE thing" in beats.PROMPT and "The words decide" in check.PROMPT and "basement" in stage.places()
