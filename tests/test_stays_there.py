"""Scoreboard 3 (cartoons 33, 37 and 38 planned once more): he stood again right after he had dropped to his knees, walked about free while the boxes were still up to his neck, sat on the rug in front of the
couch, was dragged over a dry street "into the snow"; whoever came in through the door was there already, and a finger that pointed at him lay on his mouth."""
from builder import action, bodies, gestures, lasting, stage
from tests.test_meals import carried, drawn, person, shot, thing
from tests.test_near_enough import _who


def told(x, **k):
    return dict(x, **k)


def kneels(*shots, place="street"):
    return bodies.carry([{"place": place, "night": False, "shots": list(shots)}])[0]["shots"]


def test_on_the_knees_until_somebody_gets_up():
    down = told(shot("You drop to your knees,", [person("gus", does="kneel")]), deed="drops to his knees", doer="gus")
    gasp = shot("Oh, shit.", [person("gus", does="gasp")])
    away = shot("His key gets the mailman's,", [person("boss"), person("mailman", "left")])
    back = shot("which gets yours.", [person("neighbor"), person("gus", "left", does="hold", holds="parcel")])
    up = shot("You get up", [person("gus")])
    out = kneels(down, gasp, away, back, up)
    assert [next((c["does"] for c in x["cast"] if c["who"] == "gus"), None) for x in out] == ["kneel", "kneel", None, "kneel", "stand"]


def test_the_picture_has_them_kneeling():
    x, = kneels(told(shot("Everybody looks at the box,", [person("gus", does="hold", holds="parcel"), person("boss", "right")]), shows="Gus kneels in the middle with everybody around him. Then: Every head turns."))
    assert next(c for c in x["cast"] if c["who"] == "gus")["knelt"]
    y, = kneels(told(shot("and he helps you,", [person("gus"), person("boss", "right")]), shows="The boss bends to the kneeling Gus. Then: Gus stands up."))
    assert next(c for c in y["cast"] if c["who"] == "gus")["does"] == "stand"


def test_packed_in_stays_packed_in():
    a = told(shot("the boxes are up to your neck,", [person("gus")]), shows="Only Gus's head shows above a sea of boxes.", touch="boxes packed against his neck")
    b = shot("Your new house takes every cent she's got,", [person("neighbor", "left", holds="money"), person("gus")], acts=[{"who": "neighbor", "do": "put", "what": "money", "to": "box pile"}])
    c = told(shot("All I love is your daughter!", [person("gus"), person("wife", "left")]), deed="shoves one arm up out of the boxes and points at his wife", doer="gus")
    d = shot("You crawl out", [person("gus")])
    out = carried(a, b, c, d, place="living_room")
    assert [x.get("buried") for x in out] == ["gus", "gus", "gus", None]
    o = drawn(out[1], "living_room")
    bills = thing(o, "money")
    assert [e["do"] for e in bills["events"]] == ["held", "rest"] and bills["events"][-1]["at"][2] > .9
    arm = _who(drawn(out[2], "living_room"), "gus")["beats"]
    assert any(isinstance(g, dict) and g["b"][2] > 1.35 for s in "RL" for _, g in arm.get(s) or [])


def test_comes_in_through_the_door_with_what_they_carry():
    x, = carried(told(shot("so she's moving in with you!", [person("neighbor", "left", holds="suitcase"), person("gus")], acts=[{"who": "neighbor", "do": "put", "what": "suitcase", "to": "floor"}]),
                      deed="marches in through the door carrying her suitcase", doer="neighbor"), place="living_room")
    assert [a.get("way") for a in x["action"]] == ["in"]
    o = drawn(x, "living_room")
    way = _who(o, "neighbor")["beats"]["root"]
    assert o["wall"]["kind"] == "door" and way[0][2] > action.WALL_Y > way[-1][2]


def test_stops_in_the_doorway_and_carries_out():
    x, y = carried(told(shot("Then she stops in the doorway,", [person("neighbor", does="walk"), person("gus", "left")]), deed="stops dead in the open doorway on her way out and turns her head back", doer="neighbor"),
                   told(shot("and has every box hauled away.", [person("worker"), person("gus", "left")], acts=[{"who": "worker", "do": "pick up", "what": "boxes"}]), deed="carries the last stack of boxes out through the door", doer="worker"), place="living_room")
    root = _who(drawn(x, "living_room"), "neighbor")["beats"]["root"]
    assert abs(root[-1][2] - action.WALL_Y) < .2 and abs((root[-1][3] + 180) % 360 - 180) < 60
    o = drawn(y, "living_room")
    assert _who(o, "worker")["beats"]["root"][-1][2] > action.WALL_Y and any(e["do"] == "held" for e in thing(o, "boxes")["events"])


def test_a_finger_points_and_doesnt_touch():
    x, = carried(told(shot("You.", [person("boss"), person("gus", "left", does="kneel")], acts=[{"who": "boss", "do": "poke", "to": "gus"}]), deed="points straight down at Gus", doer="boss", touch="Gus's both arms around the parcel"))
    assert [a.get("aims_at") for a in x["action"] if a["who"] == "boss"] == ["at gus"]
    o = drawn(x)
    boss, gus = _who(o, "boss"), _who(o, "gus")
    tip = [g["w"][0] for s in "RL" for _, g in boss["beats"].get(s) or [] if isinstance(g, dict) and "w" in g]
    assert tip and min(abs(v - gus["at"][0]) for v in tip) > .4
    y, = carried(told(shot("You.", [person("boss"), person("gus", "left")], acts=[{"who": "boss", "do": "poke", "to": "gus"}]), deed="points at Gus and pokes him", doer="boss", touch="his finger on Gus's chest"))
    assert not any(a.get("aims_at") for a in y["action"])


def test_dragged_by_the_ankles_he_lies_there_in_the_snow():
    s = [{"place": "street", "night": False, "shots": [
        told(shot("and they drag you out by the ankles into the snow.", [person("brother"), person("gus", "left"), person("wife", "right")], acts=[{"who": "brother", "do": "drag", "to": "gus", "ends": "by the ankles"}]), shows="They pull and he slides into the deep snow."),
        told(shot("Your wife kneels down, crying,", [person("wife", "right", does="kneel"), person("gus")]), shows="The wife sinks to her knees.", doer="wife", deed="drops to her knees")]}]
    a, b = action.carry(lasting.settled(s))[0]["shots"]
    assert all(any(t["kind"] == "flood" for t in x["things"]) for x in (a, b)) and b["down"] == ["gus"]
    o = stage.order(a, "street", False, 2.4, __import__("pathlib").Path("/x"))
    assert all("lean" in _who(o, w)["beats"] and _who(o, w)["beats"].get("R") for w in ("brother", "wife"))


def test_what_the_sheet_says():
    s = [{"place": "street", "night": False, "shots": [shot("and it says Hawaii.", [person("wife", holds="folded note")]), shot("and it says you never came home.", [person("wife", holds="paper")])]}]
    a, b = lasting.settled(s)[0]["shots"]
    assert (a["cast"][0]["holds"], a["cast"][0]["text"]) == ("paper", "HAWAII") and not b["cast"][0].get("text")


def test_a_burning_pizza_is_black_and_doesnt_blow_up():
    x = shot("Your pizza's about to burn the house down,", [person("gus")], acts=[{"who": None, "do": "explode", "to": "pizza"}])
    x["things"] = [{"kind": "pizza", "spot": "middle", "size": 1.0, "color": "", "text": "", "enters": ""}]
    y = lasting.burnt(x)
    assert not y["action"] and y["things"][0]["color"] == "#1f1613"
    assert lasting.burnt(dict(x, say="Your pizza burns and explodes,"))["action"]


def test_the_doorway_isnt_in_every_shot():
    x = told(shot("She waves at you,", [person("neighbor"), person("gus", "left")]), deed="waves at Gus", doer="neighbor", shows="She waves. Then: Gus stands in the doorway.")
    assert gestures.meant(x, "living_room") is x or not any(a.get("way") for a in gestures.meant(x, "living_room").get("action") or [])


def test_he_is_wedged_in_while_the_driver_throws_more():
    x, = carried(told(shot("The driver's still throwing boxes onto the pile,", [person("worker", "right"), person("gus")], acts=[{"who": "worker", "do": "throw", "what": "boxes", "to": "box pile"}]), shows="He heaves a box up. Then: Gus is wedged in the middle of it."), place="living_room")
    o = drawn(x, "living_room")
    assert x["buried"] == "gus" and [e["do"] for e in thing(o, "parcel")["events"]] == ["held", "fly", "rest"]


def test_she_carries_the_tower_in():
    x, = carried(told(shot("and comes back with twenty boxes.", [person("neighbor", "right"), person("gus", "left")], acts=[{"who": "neighbor", "do": "put", "what": "boxes", "to": "floor"}]), deed="walks in through the door carrying a swaying tower of boxes", doer="neighbor"), place="living_room")
    assert any(e["do"] == "held" and e["by"] == "neighbor" for e in thing(drawn(x, "living_room"), "boxes")["events"])


def test_stretched_out_on_the_couch_with_the_other_one_at_the_feet():
    x = lasting.lies_down(told(shot("he takes your couch,", [person("brother"), person("gus", "left")], acts=[{"who": "brother", "do": "sit", "to": "couch"}]), deed="drops onto the couch and stretches out along its whole length", doer="brother"))
    assert x["action"][0]["do"] == "lie"
    o = drawn(carried(x, place="living_room")[0], "living_room")
    lies, gus = _who(o, "brother"), _who(o, "gus")
    assert lies["beats"]["seat"]["kind"] == "tub" and gus["at"][0] > lies["beats"]["seat"]["at"][0] + .8


def test_all_gone_means_all():
    x = lasting.gone_too(told(shot("By morning they're all gone,", [person("gus")]), shows="Every doorstep is empty. Then: Not one box is in sight."))
    assert {"parcel", "boxes"} <= set(x["gone"])
    assert not lasting.gone_too(told(shot("and now it's gone,", [person("gus")]), shows="Gus looks at his hands."))["gone"]
