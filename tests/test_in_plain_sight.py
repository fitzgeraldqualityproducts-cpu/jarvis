"""Scoreboard 4 (31 of 134 shots right): her brother's face behind her head for a whole shot and nobody noticed, somebody nearer to the camera with their back to us, a son who hovered over the couch,
a door that stood ajar at "and, click.", a parcel on the lawn that was meant to be in his arms, HAWAII on the sheet before she turned it round."""
from builder import acted, action, basics, labels, lasting, stage
from tests.test_meals import carried, drawn, person, shot, thing
from tests.test_near_enough import _who


def told(x, **k):
    return dict(x, **k)


def sees(span, free=1.0, **k):
    return {"in": 1.0, "free": free, "moves": .1, "size": .2, "held": 0, "cut": 0, "shut": 0, "back": 0, "span": span, "half": 1.0, "over": "", "by": "", **k}


def judged(x, seen, place="living_room"):
    o = drawn(x, place)
    return basics.judge(x, o, seen, [])


def test_a_face_behind_somebody_else_is_noticed_and_they_step_apart():
    x, = carried(told(shot("Now they think you love the cold,", [person("wife", "left"), person("brother", "middle")]), must={"people": ["wife", "brother"], "things": []}), place="living_room")
    got = judged(x, {"wife": sees([-.1, .5]), "brother": sees([.1, .8], free=.25, over="who wife", shut=.9, by="who wife"), "": {}})
    text, bad, fix = next(r for r in got if "face is hidden" in r[0])
    assert bad > .4 and set(fix["aside"]) <= {"wife", "brother"}
    who, dx = next(iter(fix["aside"].items()))
    before, after = (next(c["at"][0] for c in drawn(dict(x, fix=f), "living_room")["cast"] if c["who"] == who) for f in ({}, fix))
    assert abs(after - before - dx) < .01 and abs(dx) > .1


def test_an_arm_across_the_mouth_counts():
    x, = carried(shot("and she'll get you another one, only bigger.", [person("wife", "left"), person("gus")]), place="living_room")
    got = judged(x, {"wife": sees([-.9, -.4]), "gus": sees([-.1, .5], shut=.5, by="who wife"), "": {}})
    assert any("in front of gus's face" in r[0] for r in got)
    assert not judged(x, {"wife": sees([-.9, -.4]), "gus": sees([-.1, .5]), "": {}})


def test_who_turns_their_back_on_us_turns_round():
    x, = carried(shot("because you just said you love something.", [person("gus"), person("neighbor", "right")]), place="living_room")
    got = judged(x, {"gus": sees([-.7, -.1]), "neighbor": sees([.1, .8], back=1.0), "": {}})
    fix = next(r[2] for r in got if "back to us" in r[0])
    c, g = (_who(drawn(dict(x, fix=fix), "living_room"), w) for w in ("neighbor", "gus"))
    assert fix == {"front": ["neighbor"]} and abs(c["turn"]) <= 60 and c["at"][1] >= g["at"][1]


def test_two_far_apart_get_a_camera_that_stays_back():
    x, = carried(told(shot("With what fucking hands?!", [person("gus"), person("mailman", "right")]), camera={"from": "front", "shot": "medium", "move": "push", "on": "gus"}), place="street")
    fix = basics._frame(x, {"gus": sees([-1.1, -.3], cut=.9), "mailman": sees([.6, 2.0], cut=.9)}, drawn(x, "street"))
    assert fix["still"] and fix["back"] > 1.4
    assert drawn(dict(x, fix=fix), "street")["camera"]["move"] == "still"


def test_stretched_out_on_the_couch():
    x, = carried(told(shot("with a grown son who will not leave her couch.", [person("brother", does="sleep"), person("neighbor", "right")], acts=[{"who": "neighbor", "do": "shake", "to": "brother"}]),
                      shows="The brother lies on her couch with his pillow.", touch="his whole body lying on the couch"), place="living_room")
    o = drawn(x, "living_room")
    assert _who(o, "brother")["beats"]["seat"]["flat"]
    pull = _who(o, "neighbor")["beats"]
    assert pull["root"][0][1] < _who(o, "brother")["beats"]["seat"]["at"][0] - 1 and pull["R"] and pull["L"]      # at his head, not in front of him


def test_a_bed_of_another_kind_is_lain_on():
    assert action._abed_kind("ice bed") and not action._abed_kind("bed") and not action._abed_kind("bedroom")
    assert action._told_to_lie({"touch": "Gus's back on the ice bed"}, "gus") and not action._told_to_lie({"shows": "Gus sits on the edge of the bed, his wife lies there"}, "gus")


def test_the_remote_works_from_the_couch():
    x, = carried(told(shot("One degree, that's all you turned the heat up,", [person("gus", holds="remote")], acts=[{"who": "gus", "do": "press", "to": "printer", "with": "remote"}], things=[]),
                      shows="Gus sits hunched on the couch, the remote in his hand."), place="living_room")
    o = drawn(x, "living_room")
    gus = _who(o, "gus")["beats"]
    assert [a["do"] for a in x["action"]] == ["sit", "press"] and gus["seat"]["kind"] == "sit"
    assert thing(o, "printer")["at"][0] > gus["seat"]["at"][0] + .8 and gus["root"][0][3] > 0      # beside the couch, and he aims at it


def test_a_door_shuts_all_the_way_in_half_a_second():
    x, = carried(told(shot("and, click.", [person("mailman", "front door"), person("gus", "left")], acts=[{"who": "mailman", "do": "close", "to": "door"}]),
                      deed="freezes stiff as his door shuts behind him", shows="The mailman stands outside with his open door behind him. Then: The door swings shut."), place="street")
    assert acted.SHUTS_BEHIND.search(acted.told(x))
    o = stage.order(dict(x, action=[dict(a, at=.3) for a in x["action"]]), "street", False, .54, "x")
    e = next(e for e in thing(o, "door")["events"] if e["do"] == "open")
    assert e["deg"] == 0 and e["t"] >= 0 and e["t"] + e["secs"] < .45


def test_what_the_arms_are_around_is_in_them():
    x = told(shot("and you're locked out on the porch in a blanket,", [person("gus")], things=[{"kind": "parcel", "spot": "left", "size": 1, "color": "", "text": "", "enters": "", "before": 1, "start": 0}]),
             touch="his shoulder against the shut door, both arms around the parcel", doer="gus")
    y = lasting.in_arms(x)
    assert y["cast"][0]["holds"] == "parcel" and not y["things"]
    assert lasting.in_arms(told(x, touch="his hand on the door")) == told(x, touch="his hand on the door")


def test_the_box_he_holds_is_in_the_close_look_too():
    x = told(shot("Oh, shit.", [person("gus", holds="parcel")]), camera={"from": "front", "shot": "face", "move": "push", "on": "gus"}, must={"people": ["gus"], "things": ["parcel"]})
    assert lasting.with_it(x)["camera"]["shot"] == "medium"
    assert lasting.with_it(told(x, must={"people": ["gus"], "things": []}))["camera"]["shot"] == "face"


def test_hawaii_is_read_when_the_words_get_there():
    a = shot("she says, and unfolds the paper,", [person("wife", holds="paper")], acts=[{"who": "wife", "do": "unfold", "what": "paper", "text": "HAWAII"}])
    b = shot("and it says Hawaii.", [person("wife", holds="paper"), person("gus", "left")], acts=[{"who": "wife", "do": "offer", "what": "paper", "to": "gus"}])
    x, y = labels.settled([{"place": "street", "night": False, "shots": [a, b]}])[0]["shots"]
    assert not x["action"][0]["text"]
    wife = next(c for c in y["cast"] if c["who"] == "wife")
    assert not y["action"] and (wife["does"], wife["text"], wife["facing"]) == ("hold", "HAWAII", "camera")


def test_the_whole_truck_with_its_word():
    x, = carried(told(shot("a whole truck of cookies.", [person("gus"), person("neighbor", "left")], things=[{"kind": "truck", "spot": "road", "size": 1.5, "color": "", "text": "COOKIES", "enters": "", "before": 1.5, "start": 0}]),
                      must={"people": ["gus"], "things": ["truck"]}), place="street")
    o = drawn(x, "street")
    truck = next(p for p in o["props"] if p["kind"] == "truck")
    assert o["camera"]["back"] >= 1.4 and truck["size"] <= 1.2


def test_arms_out_in_front_stop_before_the_other_one():
    from builder import basics
    made = {"camera": {"move": "push"}, "cast": [{"who": "gus", "at": [-.15, -.1], "turn": 6, "does": "stand"}, {"who": "boss", "at": [.41, .02], "turn": -62, "does": "zombie walk"}]}
    basics.aside(made, {})
    boss = made["cast"][1]
    assert boss["at"][0] - made["cast"][0]["at"][0] >= .95 and boss["arrives"]


def test_who_leans_in_is_put_further_back_with_all_their_steps():
    from builder import basics
    made = {"camera": {"move": "push"}, "cast": [{"who": "gus", "at": [0, -.1], "turn": 14, "does": "hold"},
            {"who": "neighbor", "at": [.75, -.1], "turn": -55, "does": "stand", "beats": {"root": [[0, 1.0, -.22, -68], [.5, .85, -.22, -68]], "lean": [[0, 0]]}}]}
    basics.aside(made, {"fix": {"front": ["neighbor"]}})
    rows = made["cast"][1]["beats"]["root"]
    assert all(r[2] >= .35 and abs(r[3]) <= 52 for r in rows)
    reach = {"who": "wife", "beats": {"root": [[0, 0, 0, 0]], "R": [[0, None]]}}
    assert not basics._own_feet(reach) and basics._own_feet({"who": "gus"})
