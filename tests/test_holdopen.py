"""Holding a door open (builder/holdopen.py): the hand is on the door, in every shot until the words let go."""
import math

import pytest

from builder import action, holdopen, stage


def _person(who="gus", does="stand", spot="left"):
    return {"who": who, "spot": spot, "does": does, "mood": "worried"}


def _act(do, to="door", who="gus", ends=""):
    return {"who": who, "do": do, "what": None, "to": to, "with": None, "ends": ends, "text": "", "word": ""}


def _shot(say, cast=None, acts=(), deed="", camera="medium", place="street"):
    x = stage.tidy({"cast": cast or [_person()], "things": [], "action": list(acts), "camera": {"shot": camera, "move": "still", "on": None}, "say": say}, place)
    return dict(x, say=say, deed=deed, doer="gus")


def _carried(*shots, place="street"):
    return stage.carry([{"place": place, "night": False, "shots": list(shots)}])[0]["shots"]


def _held(x):
    return [a for a in x.get("action") or [] if a.get("holds")]


def _order(x, place="street", seconds=3.0):
    return stage.order(x, place, False, seconds, "/tmp/none", seed=1)


@pytest.mark.parametrize("say,acts", [("You're stuck holding your front door for your old neighbor.", []), ("You hold the door open for her.", [_act("open")]), ("So you keep the door open with your back.", [_act("lean on")]),
                                      ("You open it wide for her.", [_act("open", ends="held")])])
def test_words_that_hold_a_door_put_a_hand_on_it(say, acts):
    x, = _carried(_shot(say, acts=acts))
    assert [a["who"] for a in _held(x)] == ["gus"] and len([a for a in x["action"] if a["do"] == "open"]) == 1


@pytest.mark.parametrize("say", ["Nobody moves, because nobody's holding the door.", "You hold the door shut with both hands.", "She holds your hand at the front door.", "But you were holding the door."])
def test_words_that_only_talk_about_it_dont(say):
    x, = _carried(_shot(say))
    assert not _held(x)


def test_it_stays_in_the_hand_until_the_words_let_go():
    a, b, c, d, e = _carried(_shot("You're holding the front door for your neighbor."), _shot("You can't let go on any of them."), _shot("You're dripping sweat.", camera="face"), _shot("Your arm is shaking."), _shot("The door clicks shut and you're free!"))
    assert not _held(a)[0]["still"] and _held(b)[0]["still"] and not _held(c) and _held(d)[0]["still"] and not _held(e)
    f = _carried(_shot("You're holding the front door for your neighbor."), _shot("Finally you let go."), _shot("You lie down on the floor."))
    assert not _held(f[1]) and not _held(f[2])


def test_the_hand_is_on_the_edge_of_the_open_door_from_the_first_picture_on():
    a, b = _carried(_shot("You're holding the front door for your neighbor."), _shot("You can't let go on any of them."))
    first, then = _order(a), _order(b)
    assert first["wall"]["open"] == 0 and any(e["do"] == "open" and e["deg"] == holdopen.AJAR for o in first["objects"] for e in o["events"])
    assert then["wall"]["open"] == holdopen.AJAR
    x, hand = then["wall"]["x"], next(c for c in then["cast"] if c["who"] == "gus")["beats"]["L"]
    far = holdopen.WIDE - .04
    want = (x - holdopen.WIDE / 2 + math.cos(math.radians(holdopen.AJAR)) * far, action.WALL_Y + math.sin(math.radians(holdopen.AJAR)) * far)
    for _, at in hand:
        assert math.dist(at["w"][:2], want) < .02


@pytest.mark.parametrize("place,goes", [("street", 1), ("living_room", -1)])
def test_who_it_is_held_for_walks_through_the_doorway(place, goes):
    x, = _carried(_shot("You hold the door open while she comes in.", cast=[_person(), _person("neighbor", "walk", "right")], place=place), place=place)
    o = _order(x, place)
    way = next(c for c in o["cast"] if c["who"] == "neighbor")["beats"]["root"]
    assert (way[-1][2] - way[0][2]) * goes > .5 and any(abs(p[1] - o["wall"]["x"]) < .47 and abs(p[2] - action.WALL_Y) < .55 for p in way)


# ------------------------------------------------------------------------------------------ cartoon 66, "You Hold the Door for One Person and Can Never Let Go"
def _root(o, who):
    return next(c for c in o["cast"] if c["who"] == who)["beats"]["root"]


def test_the_plan_says_whose_hand_is_on_it():
    her = _person("neighbor", "shuffle", "far right")
    x, = _carried(dict(_shot("who's half a street away.", cast=[_person(), her], acts=[_act("feel")], deed="shuffles along the sidewalk, very far away"), doer="neighbor", touch="Gus's hand on the open door"))
    assert [a["who"] for a in _held(x)] == ["gus"] and not [a for a in x["action"] if a["do"] == "feel"]
    way, him = _root(_order(x), "neighbor"), _root(_order(x), "gus")
    assert way[-1][1] - him[-1][1] > 2 and way[0][1] > way[-1][1], "still on her way, not next to him"
    opens, = _carried(dict(_shot("Then the door swings open behind you,", cast=[_person("neighbor"), _person(spot="middle")], acts=[_act("open", who="neighbor")], deed="opens the front door from inside"), doer="neighbor", touch="the neighbor's hand on the door"))
    assert not _held(opens), "she only opens it"


def test_it_ends_where_the_plan_gives_the_hands_something_else():
    a, b, c = _carried(dict(_shot("You're holding the front door."), touch="his hand on the open door"), dict(_shot("he hands you a page,", deed="takes the page"), touch="the page in his hand"), dict(_shot("and you say, you're welcome!", deed="shouts after him"), touch="one hand on the open door"))
    assert _held(a) and not _held(b) and _held(c)[0]["still"], "and it's still open when he has it again"


def test_the_free_arm_waves_and_a_tired_back_bends():
    a, b = _carried(dict(_shot("so you wave your free arm to hurry them.", cast=[_person(does="wave")]), touch="one hand on the open door"), dict(_shot("because you're holding it, bent like a shrimp.", deed="sags over"), touch="his hand on the open door"))
    gus = _order(a)["cast"][0]
    assert gus["does"] == "wave" and "R" not in gus["beats"] and gus["beats"]["L"]
    assert max(v for _, v in _order(b)["cast"][0]["beats"]["lean"]) > .5


def test_nobody_walks_past_him_in_front_of_the_door():
    x, = _carried(dict(_shot("At nine your boss marches up to find you,", cast=[_person(), _person("boss", "strut", "right")], deed="marches along the street"), doer="boss", touch="Gus's hand on the open door"))
    o = _order(x)
    boss = next(c for c in o["cast"] if c["who"] == "boss")
    assert min(p[1] for p in (boss.get("beats") or {}).get("root") or [[0, *boss["at"]]]) > o["wall"]["x"] + .5


def _truck(spot="road left", size=1.5, camera="far"):
    cast = [_person("worker", "nod", "road left"), _person(does="wave", spot="front door")]
    x = stage.tidy({"cast": cast, "things": [{"kind": "truck", "spot": spot, "size": size}], "action": [], "camera": {"shot": camera, "move": "still", "on": "road left"}, "say": "A truck driver thinks you're waving him in,"}, "street")
    return dict(x, say="A truck driver thinks you're waving him in,", deed="leans over the steering wheel and nods", doer="worker", touch="the driver's hands on the steering wheel")


def test_the_camera_is_never_inside_the_truck():
    """Shot 21 was one blue wall: near the man who nodded, behind a truck on the road."""
    x = _carried(dict(_shot("You're holding the front door."), touch="his hand on the open door"), _truck())[1]
    o = _order(x)
    truck = next(p for p in o["props"] if p["kind"] == "truck")
    assert o["camera"]["shot"] == "far" and not o.get("wall")
    nose = truck["at"][0] - 1.85 * truck["size"]
    assert len(o["cast"]) == 2 and all(c["at"][0] < nose for c in o["cast"]), "in front of its nose, not behind it"
    near = _order(_carried(_truck(camera="medium"))[0])
    assert all(p["at"][1] > min(c["at"][1] for c in near["cast"]) for p in near["props"] if p["kind"] == "truck")


def test_a_truck_stands_on_the_ground():
    x = _truck(spot="window", size=1.0)
    assert [p["at"][2] for p in _order(_carried(x)[0])["props"] if p["kind"] == "truck"] == [0]


def test_who_drives_through_the_wall_sits_in_the_truck():
    cast = [_person("neighbor", spot="right"), _person("worker")]
    x = _shot("right through your living room wall.", cast=cast, acts=[dict(_act("drive through", "wall", None), what="truck")], place="living_room", deed="drives the truck straight through the living room wall")
    x, = _carried(dict(x, doer="worker"), place="living_room")
    assert [a["who"] for a in x["action"] if a["do"] == "drive through"] == ["worker"]
    x, = _carried(dict(_shot("right through the wall.", cast=cast, acts=[dict(_act("drive through", "wall", None), what="truck")], place="living_room", deed="screams at the truck"), doer="neighbor"), place="living_room")
    assert [a["who"] for a in x["action"] if a["do"] == "drive through"] == [None]


def test_an_empty_picture_is_repaired_before_everything_else():
    from builder import worker
    said = {n: "The hand misses the door." for n in range(1, 12)}
    said[9] = "Completely blank screen: no truck, driver or waving."
    seen = {"problems": [{"shot": n, "level": "major", "what": w, "weight": "critical" if n < 9 else ""} for n, w in said.items()]}
    now, later = worker._first({"scenes": []}, seen, 0)
    assert 9 in now and later and not worker.EMPTY.search("He looks at an empty glass")
