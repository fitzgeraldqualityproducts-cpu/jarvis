"""Bites, a slice in the mouth, leftovers, a belly that grows (cartoon 69), and a shut door with a wall of boxes in front of it (story 68)."""
from pathlib import Path

import pytest

from builder import action, blocked, meals, stage


def person(who, spot="middle", does="stand", **k):
    return {"who": who, "spot": spot, "does": does, "mood": "neutral", "holds": None, "facing": "camera", "next": None, "looks": None, "talks": False, "size": "", "wears": None, "text": "", "mess": 0.0, "cream": False, "becomes": None, **k}


def shot(say, cast, deed="", touch="", acts=(), things=(), kind="medium", doer=None):
    return {"say": say, "cast": cast, "things": [dict({"size": 1.0, "color": "", "text": "", "enters": ""}, **t) for t in things], "gone": [], "lamp_falls": False, "camera": {"from": "front", "shot": kind, "move": "still", "on": cast[0]["who"]},
            "doer": doer or cast[0]["who"], "deed": deed, "touch": touch, "shows": "", "when": "now", "pause": None, "stress": "", "feel": "funny", "sounds": [], "must": {"people": [], "things": []}, "whole": True,
            "action": [dict({"what": None, "to": None, "with": None, "ends": "", "text": "", "word": ""}, **a) for a in acts]}


def carried(*shots, place="kitchen"):
    return stage.carry([{"place": place, "night": False, "shots": list(shots)}])[0]["shots"]


def drawn(x, place="kitchen", seconds=2.6):
    return stage.order(x, place, False, seconds, Path("x"), seed=1)


def thing(o, kind):
    return next((q for q in o.get("objects") or [] if q["kind"] == kind), None)


def bites(o, kind):
    return [e["left"] for e in thing(o, kind)["events"] if e["do"] == "bite"]


EAT = {"who": "gus", "do": "eat", "what": "cake"}


def test_a_polite_bite_leaves_the_rest_and_it_stays_bitten():
    a, b = carried(shot("You take a polite bite and say it's fine,", [person("gus", holds="cake")], "takes one small bite of the cake", acts=[EAT]),
                   shot("but that could be luck, dear,", [person("gus", holds="cake")], "holds the cake"))
    o = drawn(a)
    assert bites(o, "cake") == [.75] and all(e["mouth"] == "gus" for e in thing(o, "cake")["events"] if e["do"] == "bite")
    assert thing(drawn(b), "cake")["left"] == .75


def test_the_whole_cake_is_gone_at_the_end_also_over_two_shots():
    a, b = carried(shot("so you shove the whole cake down", [person("gus", holds="cake")], acts=[EAT]), shot("while she waits for you to die.", [person("gus", holds="cake")], acts=[EAT]))
    one, two = bites(drawn(a), "cake"), bites(drawn(b), "cake")
    assert one == sorted(one, reverse=True) and one[-1] >= .2 and two[0] < one[-1] and two[-1] == 0


def test_her_pizza_hangs_out_of_his_mouth():
    x, = carried(shot("and her pizza's hanging out of your mouth.", [person("gus")], "bites into her pizza and freezes with it hanging out of his mouth", acts=[dict(EAT, what="pizza")]))
    slice_ = thing(drawn(x), "pizza slice")
    assert slice_["events"][-1]["do"] == "worn" and slice_["events"][-1]["at"] == "mouth"


def test_a_slice_stays_in_the_mouth_while_somebody_pats_the_cheek():
    x, = carried(shot("and says, honey, that's what you said last time.", [person("wife", "left"), person("gus", does="eat", holds="pizza slice")], "pats his cheek", "her hand on his cheek, the pizza slice in his mouth",
                      [{"who": "wife", "do": "pat", "to": "gus"}]), place="living_room")
    assert thing(drawn(x, "living_room"), "pizza slice")["events"] == [{"t": 0, "do": "worn", "at": "mouth", "by": "gus", "roll": 0}]


def test_a_bitten_slice_isnt_held_through_a_hug():
    a, b = carried(shot("So you say, mouth full, I'm not eating,", [person("gus")], "one bite of the pizza slice", acts=[dict(EAT, what="pizza slice", ends="one bite")]),
                   shot("She melts,", [person("wife", "left"), person("gus")], "throws both arms around him and hugs him tight", acts=[{"who": "wife", "do": "hug", "to": "gus"}]))
    assert thing(drawn(b), "pizza slice") is None


def test_the_belly_grows_and_stays():
    a, b, c, d = carried(shot("You don't, you just get rounder,", [person("gus")], "pats his belly"), shot("so she tells everybody,", [person("gus")]),
                         shot("By five your belly's hiding your sneakers,", [person("gus")], "looks down and pats his huge belly"), shot("until you're thin again.", [person("gus")]))
    r = [((drawn(x)["cast"][0].get("bump") or {}).get("r"), "t" in (drawn(x)["cast"][0].get("bump") or {})) for x in (a, b, c, d)]
    assert r == [(meals.RADIUS[1], True), (meals.RADIUS[1], False), (meals.RADIUS[3], True), (None, False)]


@pytest.mark.parametrize("say", ["You hold your belly laughing,", "Your stomach drops,", "You hug the round pillow,"])
def test_nobody_gets_fat_from_other_words(say):
    x, = carried(shot(say, [person("gus")]))
    assert not x["cast"][0].get("round")


def test_a_dog_up_the_hoodie_isnt_fat():
    a, b = carried(shot("You stuff the dog up your hoodie", [person("gus", holds="dog")], acts=[{"who": "gus", "do": "hide", "what": "dog"}]), shot("and pat your big round belly,", [person("gus")]))
    assert not b["cast"][0].get("round")


def test_what_lies_on_the_table_lies_on_it():
    x, = carried(shot("I'm not hungry, you told your wife,", [person("gus")], "waves both hands", "the pizza lies on the table, nobody touches it", things=[{"kind": "table", "spot": "front"}, {"kind": "pizza", "spot": "front", "size": 1.8}]))
    p = next(q for q in drawn(x)["props"] if q["kind"] == "pizza")
    assert p["at"][2] > .3


def test_a_giant_pizza_is_big_and_shows_its_top():
    x, = carried(shot("There's your wife with a giant pizza,", [person("wife", "left", "hold", holds="pizza"), person("gus")], "holds a giant pizza out to him", acts=[{"who": "wife", "do": "offer", "what": "pizza", "to": "gus"}]))
    p = thing(drawn(x), "pizza")
    assert p["size"] == 1.9 and all(e.get("tilt") for e in p["events"] if e["do"] == "held")


def test_the_cake_she_eats_is_the_one_on_his_head():
    x, = carried(shot("She takes a bite of the cake off your head", [person("wife", "right"), person("gus", wears="cake")], acts=[{"who": "wife", "do": "eat", "what": "cake"}]))
    e = thing(drawn(x), "cake")["events"]
    assert e[0]["do"] == "worn" and e[0]["by"] == "gus" and any(q["do"] == "held" and q["by"] == "wife" for q in e)


# ------------------------------------------------------------------------------------------ the shut door
def test_a_bang_on_the_door_flips_the_cake_onto_his_head():
    x, = carried(shot("and she bangs so hard it flips onto your head", [person("gus", holds="cake")], acts=[{"who": None, "do": "hit", "to": "door", "ends": "shakes"}, {"who": "gus", "do": "put", "what": "cake", "to": "gus", "part": "head"}],
                      things=[{"kind": "door", "spot": "right"}]), place="living_room")
    o = drawn(x, "living_room")
    e = thing(o, "cake")["events"]
    assert [q["do"] for q in e if q["do"] != "held"] == ["fly", "worn"] and o["wall"]["kind"] == "door" and any(q["do"] == "hit" for q in thing(o, "door")["events"])


def test_putting_it_on_calmly_is_still_that():
    x, = carried(shot("so you put the cake on your head", [person("gus", holds="cake")], acts=[{"who": "gus", "do": "put", "what": "cake", "to": "gus", "part": "head"}]), place="living_room")
    assert not any(e["do"] == "fly" for e in thing(drawn(x, "living_room"), "cake")["events"])


def test_a_wall_of_boxes_stands_in_front_of_the_door_until_it_comes_down():
    a, b, c = carried(shot("and now a wall of boxes is blocking her whole door.", [person("gus")], things=[{"kind": "boxes", "spot": "back", "size": 3}], kind="wide"), shot("You're dancing,", [person("gus", does="dance")]),
                      shot("She crashes through the door, the whole pile tips,", [person("gus", "right"), person("wife", "left")], acts=[{"who": "wife", "do": "break through", "to": "door"}]), place="living_room")
    for x in (a, b):
        o = drawn(x, "living_room")
        w = thing(o, "box wall")
        assert o["wall"]["kind"] == "door" and w["at"][0] == o["wall"]["x"] and w["at"][1] < action.WALL_Y and not any(p["kind"] in ("boxes", "box wall") for p in o["props"])
        assert abs(o["cast"][0]["at"][0] - w["at"][0]) > .6 or o["cast"][0]["at"][1] < .2
    assert any(e["do"] == "tip" for e in thing(drawn(c, "living_room"), "box wall")["events"]) and not c.get("walled")      # it comes down in front of us, and isn't simply gone


def test_birthday_boxes_are_presents():
    a, b = carried(shot("It's her birthday,", [person("gus")]), shot("and now a wall of boxes is blocking her door.", [person("gus")]), place="living_room")
    assert thing(drawn(b, "living_room"), "box wall")["color"] == "#d8382c"


def test_who_is_locked_in_rattles_and_hammers_and_we_see_the_face():
    x, = carried(shot("she's been locked in all day", [person("wife", does="stand")], acts=[{"who": "wife", "do": "try", "to": "door"}, {"who": "wife", "do": "bang on", "to": "door"}], things=[{"kind": "door", "spot": "right"}]), place="bathroom")
    o = drawn(x, "bathroom")
    c = o["cast"][0]
    assert abs(c["turn"]) < 80 and len(c["beats"]["R"]) > 5 and len(c["beats"]["L"]) > 10 and sum(e["do"] == "hit" for e in thing(o, "door")["events"]) >= 3


@pytest.mark.parametrize("say", ["You lock the door,", "He's standing in front of the door,", "A pile of boxes sits in the office,"])
def test_other_doors_and_boxes_stay_as_they_were(say):
    x, = carried(shot(say, [person("gus")]), place="living_room")
    assert not any(x.get(k) for k in ("walled", "locked", "banged"))
    assert blocked.WIDE == action.size("box wall")[0]


def test_who_puts_a_stack_down_comes_with_it():
    x, = carried(shot("and it's pizza day!", [person("worker", "left"), person("gus", "right")], "puts a tall stack of pizza boxes down in front of Gus", acts=[{"who": "worker", "do": "put", "what": "pizza boxes", "to": "middle"}],
                      things=[{"kind": "pizza boxes", "spot": "middle"}]), place="office")
    e = [q for q in thing(drawn(x, "office"), "pizza boxes")["events"]]
    assert e[0]["do"] == "held" and e[0]["t"] == 0 and e[-1]["do"] == "rest"


def test_the_slice_still_hangs_there_while_she_tells_him_off_and_pizza_day_isnt_about_it():
    first = shot("and her pizza's hanging out of your mouth.", [person("gus")], "freezes with it hanging out of his mouth", acts=[dict(EAT, what="pizza")])
    a, b, c = carried(first, shot("You do this every time, she says,", [person("wife", "left"), person("gus")], "points at his face", "the pizza slice in front of his face"), shot("and it's pizza day!", [person("gus")]))
    assert thing(drawn(b), "pizza slice")["events"][0]["at"] == "mouth"
    assert thing(drawn(c), "pizza slice") is None
