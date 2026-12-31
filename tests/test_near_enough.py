"""People big enough to read (the scoreboard of 2026-12-31 called about ten shots "tiny" or "far away"), and faces that can be seen."""
from builder import stage
from tests.test_meals import carried, drawn, person, shot, thing


def _who(o, w):
    return next(c for c in o["cast"] if c["who"] == w)


def test_who_stands_by_the_couch_or_the_tub_stands_right_by_it():
    for seat, place in (("couch", "living_room"), ("bathtub", "bathroom")):
        x, = carried(shot("You feel great,", [person("gus", does="sit"), person("brother", "right"), person("wife", "far right")], acts=[{"who": "gus", "do": "sit", "to": seat, "kept": True}]), place=place)
        o = drawn(x, place)
        sits = _who(o, "gus")["beats"]["seat"]["at"][0]
        at = sorted(_who(o, w)["at"][0] - sits for w in ("brother", "wife"))
        assert all(abs(d) < 1.65 for d in at) and abs(at[1] - at[0]) > .4, (seat, at)


def test_two_who_run_the_same_way_run_next_to_each_other():
    x, = carried(shot("across the road,", [person("gus", "road", does="run", facing="right"), person("neighbor", "road left", does="run", facing="right")], kind="wide"), place="street")
    o = drawn(x, "street")
    assert abs(_who(o, "gus")["at"][0] - _who(o, "neighbor")["at"][0]) <= 1
    y, = carried(shot("She chases you across the road,", [person("gus", "road", does="run", facing="right"), person("neighbor", "road left", does="run", facing="right")], kind="wide"), place="street")
    o = drawn(y, "street")
    assert abs(_who(o, "gus")["at"][0] - _who(o, "neighbor")["at"][0]) >= 1


def test_two_people_fill_the_picture_and_are_both_in_it():
    x, = carried(shot("you said you too,", [person("gus", does="wave"), person("mailman", "right")]), place="living_room")
    o = drawn(x, "living_room")
    cam, half = o["camera"], o["camera"]["back"] * stage.DISTANCE["two"] * .298
    assert cam["shot"] == "two" and cam["back"] < 1 and all(abs(c["at"][0] - cam["on"][0]) + .2 < half for c in o["cast"])


def test_a_face_that_tells_it_is_not_seen_from_behind():
    order = {"camera": {"shot": "two", "angle": 22, "on": [0, 0, 1], "back": 1}, "cast": [{"who": "neighbor", "at": [.5, 0], "turn": -55, "does": "gasp"}, {"who": "gus", "at": [-.5, 0], "turn": 55, "does": "hold"}]}
    assert stage._face_side(order)["camera"]["angle"] == -22
    assert stage._face_side(order)["camera"]["angle"] == -22       # and it stays there


def test_a_quiet_crowd_is_behind_the_ones_it_is_about():
    order = lambda: {"camera": {"shot": "wide", "back": 1.6}, "props": [{"kind": "crowd", "quiet": True}], "cast": [{}, {}]}      # noqa: E731
    assert stage._nearer_than_the_crowd(order(), {"say": "which gets yours."})["camera"]["back"] < 1.2
    assert stage._nearer_than_the_crowd(order(), {"say": "Everybody is staring at you."})["camera"]["back"] == 1.6


def test_all_her_money_is_more_than_one_bill():
    for say, rich in (("Your house takes every cent she's got,", True), ("She gives you a dollar,", False)):
        x, = carried(shot(say, [person("neighbor", holds="money", does="hold")]), place="street")
        assert bool(_who(drawn(x, "street"), "neighbor").get("rich")) is rich


def test_an_ear_on_the_box_has_the_box_at_the_ear():
    _, x = carried(shot("you shake that box,", [person("gus", holds="parcel")], acts=[{"who": "gus", "do": "shake", "to": "parcel"}]), shot("and it jingles.", [person("gus", does="listen", holds="parcel"), person("boss", "far right")], touch="his ear against the parcel, both hands on it"), place="street")
    gus = _who(drawn(x, "street"), "gus")
    assert gus["beats"]["R"][-1][1]["b"][2] > 1.3 and gus["beats"]["R"][-1][1]["b"][0] < -.6


def test_a_hand_lands_on_the_part_of_the_body_that_was_meant():
    x, = carried(shot("and says nobody could do this,", [person("wife", "right", does="kneel"), person("gus", does="sit")], acts=[{"who": "wife", "do": "pat", "to": "gus", "part": "chest"}]), place="street")
    keys = [k[1]["at"][2] for s in "LR" for k in (_who(drawn(x, "street"), "wife").get("beats") or {}).get(s, []) if k[1] and "p" in k[1]]
    assert keys and max(keys) < .95                                 # he sits on the ground: his chest is where the others' hips are
    y, = carried(shot("You can't feel your ass,", [person("gus")], deed="slaps his own snow-covered backside and grins", acts=[{"who": "gus", "do": "slap", "to": "gus", "part": "knee"}]), place="street")
    assert y["action"][0]["part"] == "backside"
    assert abs(_who(drawn(y, "street"), "gus")["beats"]["root"][0][3]) > 60      # from the side, or nobody sees it


def test_what_burns_at_the_window_burns_behind_the_glass():
    x, = carried(shot("Your pizza's about to burn the house down,", [person("gus", does="gasp", holds="parcel")], things=[{"kind": "pizza", "spot": "window"}, {"kind": "smoke", "spot": "window"}]), place="street")
    o = drawn(x, "street")
    assert o["wall"]["kind"] == "window" and not any(p["kind"] == "pizza" for p in o["props"])
    fire = next(p for p in o["props"] if p["kind"] == "fire")
    assert fire["at"][1] > .95 and _who(o, "gus")["at"][0] < o["wall"]["x"] - .5
