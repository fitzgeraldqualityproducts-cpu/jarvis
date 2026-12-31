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
