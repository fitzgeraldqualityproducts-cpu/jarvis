"""builder/goeson.py: what goes on from the shot before, and what the words say about a body. Every case is one from cartoon 64."""
import copy
from pathlib import Path

import pytest

from builder import action, aimed, goeson, stage


def one(who, spot="middle", does="stand", **k):
    return {"who": who, "spot": spot, "does": does, "mood": "neutral", "holds": None, "next": None, "text": "", "wears": None, "mess": 0, "facing": "camera", "becomes": None, "size": None, **k}


def act(who, do, **k):
    return {"who": who, "do": do, "what": None, "to": None, "with": None, "ends": "", "text": "", "word": "", **k}


def shot(say, deed, cast, acts=(), doer="gus", on=None, **k):
    return {"say": say, "deed": deed, "doer": doer, "cast": cast, "things": [], "gone": [], "lamp_falls": False, "action": list(acts), "camera": {"shot": "medium", "move": "still", "on": on or doer, "from": "front"}, **k}


def played(*shots, place="living_room", n=2.2):
    rows = [x for s in stage.carry([{"place": place, "night": False, "shots": list(shots)}]) for x in s["shots"]]
    return rows, stage.order(rows[-1], place, False, n, Path("/x"))


def who(o, name):
    return next(c for c in o["cast"] if c["who"] == name)


THROWS = shot("so you throw yourself on the floor,", "throws himself flat on the floor", [one("gus", does="fall"), one("worker", "right", "startle")], [act("gus", "fall onto", to="floor", ends="falls")])


def test_he_points_from_the_floor_he_is_lying_on():
    asks = shot("fake amnesia, and ask him, who are you?", "lifts his head off the floor and points up at the builder with a blank, wide-eyed stare", [one("gus", does="fall"), one("worker", "right", "lean in")],
                [act("gus", "poke", to="worker")], touch="Gus's back on the floor")
    rows, o = played(THROWS, asks)
    assert rows[1]["down"] == ["gus"] and [a["own"] for a in rows[1]["action"]] == ["at"]
    g = who(o, "gus")
    assert g["does"] == "fall" and g["down"] and "root" not in g["beats"] and g["beats"]["L"]
    assert who(o, "worker")["at"][0] > g["at"][0] + 1


@pytest.mark.parametrize("deed", ["gets up off the floor and points at the builder", "stands and points at the builder", "walks over and pokes the builder"])
def test_who_gets_up_is_up(deed):
    rows, _ = played(THROWS, shot("and ask him, who are you?", deed, [one("gus"), one("worker", "right")], [act("gus", "poke", to="worker")], touch="Gus's finger on the builder's chest"))
    assert not rows[1].get("down")


def test_a_bow_is_no_hand_on_his_own_chest():
    x = shot("You apologize for being late,", "bows deeply from the waist to the boss with his hands pressed together", [one("gus", "left", "bow"), one("boss", "right", "wait")], [act("gus", "feel", to="gus", part="chest")],
             shows="He presses his hands together and bends down low. Touching: Gus's bandaged palms pressed together.")
    y = aimed.meant(x, {}, "living_room")
    assert not y["action"] and y["cast"][0]["does"] == "bow"


def test_lips_pressed_together_touch_nobody():
    x = shot("you have to say it, she's my wife!", "squeezes his eyes shut and presses his trembling lips together", [one("gus"), one("neighbor", "right")], [act("gus", "poke", to="neighbor")], shows="Gus's lips tremble in agony.")
    assert not aimed.meant(x, {}, "street")["action"]
    x = dict(x, deed="presses a finger into her arm")
    assert aimed.meant(x, {}, "street")["action"]


def test_he_sends_them_out_and_grabs_nobody():
    assert aimed._aims("thrusts his whole bandaged arm out toward the way out, calling orders", True) == "there"
    assert aimed._aims("points at the door", True) is None


def test_a_shrug_while_somebody_hugs_him():
    x = shot("and you still don't know his name.", "lifts both open palms behind the builder's back in a clueless shrug", [one("gus"), one("worker", "right")], [act("worker", "hug", to="gus")])
    rows, o = played(x)
    g = who(o, "gus")
    assert rows[0]["shrugs"] == "gus" and max(b["b"][0] for _, b in g["beats"]["L"] if b) >= .6 and min(b["b"][0] for _, b in g["beats"]["R"] if b) <= -.6
    assert goeson.meant(dict(x, deed="hugs him back")).get("shrugs") is None


def test_he_winds_you_with_his_own_hands():
    x = shot("and winds you in bandages from head to foot.", "holds his body stiff", [one("gus"), one("worker", "right")], [act("gus", "wrap", what="bandages", to="gus")])
    assert goeson.meant(x)["action"][0]["who"] == "worker"
    assert goeson.meant(dict(x, say="so you wind yourself in bandages")) .get("action")[0]["who"] == "gus"
    alone = dict(x, cast=x["cast"][:1])
    assert goeson.meant(alone) is alone


def test_no_bandage_on_the_tuesday_before():
    wears = {"gus": "toilet paper"}
    memory = {"shots": [shot("You bought it Tuesday,", "", [one("gus")], when="earlier")]}
    was = dict(wears)
    goeson.before_it(was, memory)
    assert was == {}
    now = copy.deepcopy(memory)
    now["shots"][0]["when"] = "now"
    goeson.before_it(wears, now)
    assert wears
    memory["shots"][0]["cast"][0]["wears"] = "bandages"
    goeson.before_it(wears, memory)
    assert wears


def test_bandages_slide_down_and_stay_there():
    x = shot("the last bandage falls off,", "pulls the last strip of bandage off his body", [one("gus", wears="toilet paper")], [act("gus", "tear off", what="toilet paper")])
    _, o = played(x, place="street")
    w = who(o, "gus")["wraps"][0]
    assert w["until"] < 1.5 and w["falls"] > .2 and w["until"] + w["falls"] < 2.2


def test_she_comes_to_the_cake_and_does_not_stand_in_it():
    x = shot("but she's out getting his goddamn cake,", "picks up the birthday cake with both hands", [one("wife")], [act("wife", "pick up", what="cake")], doer="wife")
    x["things"] = [{"kind": "cake", "spot": "middle", "size": 1.3, "text": "", "color": "", "enters": ""}]
    _, o = played(x, place="store")
    cake, root = next(k for k in o["objects"] if k["kind"] == "cake"), who(o, "wife")["beats"]["root"]
    held = next(e["t"] for e in cake["events"] if e["do"] == "held")
    assert all(abs(r[1] - cake["at"][0]) > action.size("cake")[0] / 2 for r in root if r[0] < held)


CARRIED = [one("neighbor", "right", "carry"), one("gus", "right", "carried")]


def test_the_wife_walks_into_the_picture_and_nobody_stands_behind_his_head():
    x = shot("At one minute to six your real wife shows up with the cake", "walks up the street carrying the cake", [one("wife", "left", "walk", holds="cake"), *CARRIED], [act("neighbor", "carry", to="gus", ends="arms", kept=True)], doer="wife")
    rows, o = played(x, place="street", n=2.7)
    root = who(o, "wife")["beats"]["root"]
    assert rows[0]["comes"] == "wife" and abs(root[0][1] - root[-1][1]) >= 1.4
    assert abs(root[-1][1] - who(o, "neighbor")["beats"]["root"][0][1]) >= .95


def test_a_thrown_ring_is_big_enough_and_seen_from_near():
    x = shot("The real one pulls off her ring,", "pulls the wedding ring off and throws it at Gus", [one("wife", "left", holds="key"), one("gus", "right")], [act("wife", "throw", what="key", to="gus")], doer="wife")
    if not action.can("key"):
        x["cast"][0]["holds"], x["action"][0]["what"] = "remote", "remote"
    _, o = played(x, place="street")
    kind = x["action"][0]["what"]
    k = next(k for k in o["objects"] if k["kind"] == kind)
    assert max(action.size(kind)[:3]) * k["size"] >= goeson.SMALL
    if k["size"] > 1.01:
        assert o["camera"]["shot"] == "act" and o["camera"]["back"] < 4.5
