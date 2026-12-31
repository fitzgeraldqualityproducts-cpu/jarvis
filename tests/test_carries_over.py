"""What the birthday cartoon (68) got wrong: held-up cakes, yells, steps back, piles that tip, memories that changed what came after, and a cake that went back on his head."""
from builder import action, stage
from tests.test_meals import drawn, person, shot, thing

DOOR = {"kind": "door", "spot": "wall", "size": 1.5}


def carry(*shots, place="living_room"):
    return [x for s in stage.carry([{"place": place, "night": False, "shots": list(shots)}]) for x in s["shots"]]


def who(o, name):
    return next(c for c in o["cast"] if c["who"] == name)


def test_a_cake_is_held_up_to_the_door_in_both_hands():
    x, = carry(shot("so you hold one up to the door,", [person("gus", "left", "hold", holds="cake")], "lifts a birthday cake with both hands and holds it up to the closed door", "the cake on both his hands",
                    acts=[{"who": "gus", "do": "pick up", "what": "cake"}], things=[DOOR]))
    o = drawn(x, "living_room")
    held = [e for e in thing(o, "cake")["events"] if e["do"] == "held"]
    assert held and all(e["hand"] == "both" for e in held) and not who(o, "gus")["holds"]
    assert {"R", "L"} <= set(who(o, "gus")["beats"]) and abs(who(o, "gus")["at"][0] - o["wall"]["x"]) < 1.1


def test_without_a_door_it_goes_over_the_head_in_both_hands():
    x, = carry(shot("and you hold up the cake,", [person("gus", does="raise", holds="cake")], "raises the cake", acts=[]), place="kitchen")
    o = drawn(x)
    assert thing(o, "cake")["events"][0]["hand"] == "both" and who(o, "gus")["beats"]["R"][-1][1]["b"][2] > 1.7


def test_a_yell_has_a_hand_on_either_side_of_the_mouth():
    x, = carry(shot("So you yell back, got it!", [person("gus", "left", "call")], "cups both hands around his mouth and yells at the closed door", "both hands around his mouth",
                    acts=[{"who": "gus", "do": "feel", "to": "gus", "part": "mouth"}], things=[DOOR]))
    assert x["cups"] == "gus" and not x["action"]
    b = who(drawn(x, "living_room"), "gus")["beats"]
    assert b["R"][-1][1]["b"][0] < -.2 and b["L"][-1][1]["b"][0] > .2


def test_steps_back_go_away_from_the_door_and_keep_facing_it():
    x, = carry(shot("and you hear her take ten steps back,", [person("wife", does="back off")], "walks backward away from the door with her eyes locked on it", acts=[{"who": "wife", "do": "push", "to": "door", "ends": "shakes"}]), place="bathroom")
    assert x["backs"] == "wife" and not x["action"]
    rows = who(drawn(x, "bathroom"), "wife")["beats"]["root"]
    assert len({r[3] for r in rows}) == 1 and action.math.dist(rows[0][1:3], rows[-1][1:3]) > .9


def test_going_back_to_a_place_isnt_a_step_back():
    x, = carry(shot("so you walk back to the store,", [person("gus", does="walk")], "walks back to the store"))
    assert "backs" not in x


def test_who_yells_through_a_door_is_seen_yelling():
    x, = carry(shot("because your wife yelled, get me, through the bathroom door,", [person("wife", does="scream", mood="scream")], "yells at the door", acts=[{"who": "wife", "do": "lean on", "to": "door"}], things=[DOOR]), place="bathroom")
    o = drawn(x, "bathroom")
    assert x["locked"] == "wife" and x["calls"] and o["camera"]["angle"] == 0
    assert "camera" in [r[1] for r in who(o, "wife")["beats"]["look"]] and not [e for e in thing(o, "door")["events"] if e["do"] == "hit"]


def test_what_is_pushed_over_tips_and_stays_on_its_side():
    a, b = carry(shot("she shoves the pile over,", [person("wife", "left")], "rams the boxes", acts=[{"who": "wife", "do": "push", "to": "boxes", "ends": "tips over"}], things=[{"kind": "boxes", "spot": "middle"}]),
                 shot("and looks at the boxes.", [person("wife", "left")], "looks down at the boxes"))
    assert any(e["do"] == "tip" for e in thing(drawn(a, "living_room"), "boxes")["events"])
    assert next(w for w in b["world"] if w["kind"] == "boxes")["state"] == "tipped"


WALL = shot("and now a wall of presents is blocking her whole door.", [person("gus", "right")], "stands beside the wall of presents in front of the door")
CRASH = shot("She crashes through the door,", [person("wife", "left"), person("gus", "right")], "bursts through the closed door", acts=[{"who": "wife", "do": "break through", "to": "door"}])


def test_the_wall_of_presents_flies_out_with_the_door_and_is_gone_afterwards():
    a, b, c = carry(WALL, CRASH, shot("You stare at her,", [person("gus", "right"), person("wife", "left")], "stares"))
    o = drawn(b, "living_room")
    assert [e["way"] for e in thing(o, "box wall")["events"] if e["do"] == "tip"] == ["front"]
    assert not c.get("walled") and not any(w["kind"] == "box wall" for w in c.get("world") or [])


def test_a_memory_puts_nothing_back_for_good_and_the_door_was_whole_then():
    memory = dict(shot("and you've been walling her in with presents!", [person("gus", holds="wrapped present")], "sets a present onto the wall of presents that covers the door"), when="earlier")
    rows = carry(WALL, CRASH, memory, shot("You look up at her,", [person("gus", "right"), person("wife", "left")], "looks up"))
    assert rows[2]["walled"] and all(w["state"] == "whole" for w in rows[2].get("world") or [] if w["kind"] == "door")
    assert not rows[3].get("walled") and not any(w["kind"] == "box wall" for w in rows[3].get("world") or [])


def test_the_scenes_come_back_as_they_were_cut():
    scenes = [{"place": "living_room", "night": False, "shots": [WALL, dict(shot("you forgot the last one,", [person("gus")]), when="earlier"), shot("so you wait.", [person("gus")])]}, {"place": "kitchen", "night": False, "shots": [shot("Later you eat.", [person("gus")])]}]
    got = stage.carry(scenes)
    assert [len(s["shots"]) for s in got] == [3, 1] and all("part" not in s for s in got)


def test_hands_go_to_the_wall_of_boxes_not_through_it_to_the_door():
    _, x = carry(WALL, shot("just the door shaking against your hands.", [person("gus", "right")], "leans on the door with both palms", acts=[{"who": "gus", "do": "lean on", "to": "door", "ends": "shakes"}], things=[DOOR]))
    assert x["action"][0]["to"] == "box wall"


def test_a_cake_taken_off_his_head_isnt_put_back_by_the_plan():
    on = lambda: person("gus", "right", wears="cake")      # noqa: E731
    a, b, c = carry(shot("There's a cake on your head,", [on()], "stands there with a cake on his head"),
                    shot("She takes a bite of the cake off your head", [person("wife", "left"), on()], "takes a bite of the cake", acts=[{"who": "wife", "do": "eat", "what": "cake"}], doer="wife"),
                    shot("got it.", [person("wife", "left"), on()], "nods", doer="wife"))
    assert next(w for w in c["world"] if w["kind"] == "cake").get("on") != "gus"


def test_a_head_shaken_for_no_is_seen_from_near_with_the_palms_saying_no_too():
    x = shot("so you say no, it was an itch,", [person("gus", "middle", does="refuse", looks="boss"), person("boss", "right", does="listen")], "shakes his head hard at the boss", doer="gus")
    o = drawn(carry(x, place="office")[0], "office")
    gus = next(c for c in o["cast"] if c["who"] == "gus")
    assert gus["does"] == "shake head" and [r[1] for r in gus["looks"]] == ["camera"] and o["camera"]["shot"] == "medium" and o["camera"]["on"] == "gus"
    calm = drawn(carry(dict(x, deed="crosses his arms"), place="office")[0], "office")
    assert next(c for c in calm["cast"] if c["who"] == "gus")["does"] == "refuse"


def test_who_sinks_down_in_the_chair_slides_low_in_it_after_sitting_tall():
    sit = [{"who": "gus", "do": "sit", "to": "chair"}]
    a = shot("You sit in the chair.", [person("gus", "middle", does="sit")], "sits in the chair", acts=sit, things=[{"kind": "chair", "spot": "middle"}], doer="gus")
    b = shot("Nobody had a day off in thirty goddamn years.", [person("gus", "middle", does="sit")], "sinks down deep into the chair", acts=sit, things=[{"kind": "chair", "spot": "middle"}], doer="gus")
    lean = [next(c for c in drawn(x, "office")["cast"] if c["who"] == "gus")["beats"].get("lean") for x in carry(a, b, place="office")]
    assert not lean[0] and lean[1][0][1] == lean[1][1][1] == 0 and lean[1][-1][1] < -.6
