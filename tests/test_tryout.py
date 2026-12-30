"""The hands-on actions drawn alone (builder/tryout.py), and what its sheets changed on 2026-12-30."""
import pytest

from builder import action, moves, relations, stage, tryout


@pytest.mark.parametrize("name", list(tryout.cases()))
def test_every_case_is_planned_as_written(name):
    """stage.tidy keeps the action: a case it drops would draw somebody standing there and prove nothing."""
    place, say, cast, things, act = tryout.cases()[name]
    acts = act if isinstance(act, list) else [act]
    x = stage.tidy({"cast": cast, "things": things, "action": acts, "camera": {"shot": "medium", "move": "still", "on": None}, "say": say}, place)
    same = {"lift": "pick up", "stroke": "pat"}                        # what tidy calls them
    assert [a["do"] for a in x["action"]] == [same.get(a["do"], a["do"]) for a in acts]


def test_the_cases_cover_nearly_every_action():
    tried = {a["do"] for c in tryout.cases().values() for a in (c[4] if isinstance(c[4], list) else [c[4]])}
    assert {*action.ACTS, *moves.OWN} - tried <= {"drive through", "fall onto", "fall past", "fall through", "haul up", "jump off", "peek out", "rise", "tear off"}      # these need a story before them (a hole, a roof, a notice already stuck on)


def test_the_same_actions_by_somebody_else():
    c = tryout.cases("neighbor", "gus", "big")
    assert c["slap"][4]["who"] == "neighbor" and c["slap"][4]["to"] == "gus" and c["slap"][2][0]["size"] == "big"


def test_carried_is_piggyback_unless_the_words_say_how():
    how = lambda ends: relations.pair({"do": "carry", "who": "gus", "to": "brother", "ends": ends})[2]      # noqa: E731
    assert how("") == "back" and how("across the room") == "back"
    assert how("over his shoulder") == "over" and how("in his arms") == "arms" and how("on his shoulders") == "shoulders"


def _order(name, who="gus", to="brother"):
    place, say, cast, things, act = tryout.cases(who, to)[name]
    x = stage.tidy({"cast": cast, "things": things, "action": [act], "camera": {"shot": "medium", "move": "still", "on": None}, "say": say}, place)
    x["say"] = say
    return stage.order(x, place, True, 3.0, "out")


def _hand(order, who, side):
    return [k for k in next(c for c in order["cast"] if c["who"] == who)["beats"][side] if k[1]]


def test_shaking_hands_both_hands_come_and_meet_in_front_of_a_big_belly():
    wide = _order("shake hands")
    plain = _order("shake hands", "neighbor", "gus")
    for o, to in ((wide, "brother"), (plain, "gus")):
        assert _hand(o, to, "R"), "the other one's hand comes too"
    reach = lambda o, who: max(abs(k[1]["at"][0]) for k in _hand(o, who, "R") if "at" in k[1])      # noqa: E731
    assert reach(wide, "gus") > reach(plain, "neighbor") + .1


def test_dragged_by_the_arm_at_arms_length():
    o = _order("drag")
    gus, brother = (next(c for c in o["cast"] if c["who"] == w) for w in ("gus", "brother"))
    assert _hand(o, "brother", "R"), "the arm they're pulled by is held out"
    start = gus["beats"]["root"]
    assert abs(brother["shift"][-1][1]) >= .5, "far enough to see who moves"
    assert any(abs(k[1] - brother["at"][0]) > .8 for k in start), "not chest to chest"


def test_a_kissed_sheet_stays_below_the_eyes():
    o = _order("kiss paper")
    high = max(k[1]["b"][2] for k in _hand(o, "gus", "R") if "b" in k[1])
    assert high < 1.31 * .98 - .05
