"""Phase 10: a character who is there hasn't done it yet. Actions are performed, their result lasts, and what isn't performed is found, named and told (cartoons 33 and 37)."""
import json

import pytest

from builder import action, audit, beats, bodies, check, make, perform, quality, stage

GUS, WIFE = {"who": "gus", "spot": "left"}, {"who": "wife", "spot": "right"}


@pytest.fixture(autouse=True)
def _nothing_learned(monkeypatch):
    monkeypatch.setattr(stage, "learned", lambda k: {})


def _shot(say, place="living_room", **x):
    t = stage.tidy(dict({"cast": [GUS]}, **x), place)
    assert t, say
    return dict(t, say=say)


def _carried(place, *shots):
    return stage.carry([{"place": place, "night": False, "shots": list(shots)}])[0]["shots"]


def _order(x, place="living_room", seconds=2.4):
    o = stage.order(x, place, False, seconds, "x", seed=1)
    json.dumps(o)
    return o


def _acts(x):
    return [(a["do"], a.get("what"), a.get("to")) for a in x.get("action") or []]


# ------------------------------------------------------------------------------------------ what's planned
def test_a_planned_action_is_done_or_refused_with_a_reason_never_dropped():
    x = _shot("he adjusts it", action=[{"who": "gus", "do": "kiss", "to": "spaceship"}])
    assert not x.get("action") and "spaceship" in x["refused"][0]["why"]
    assert "can't be drawn" in perform.lacks(x, "living_room")[0]
    x = _shot("he rattles the door", action=[{"who": "gus", "do": "rattle", "to": "door"}])
    assert _acts(x) == [("try", None, "door")] and not x.get("refused")


@pytest.mark.parametrize("to, part", [("own forehead", "forehead"), ("his brow", "forehead"), ("own belly", "belly"), ("own head", "head")])
def test_somebody_can_touch_their_own_body(to, part):
    x = _shot("he checks", action=[{"who": "gus", "do": "feel", "to": to}])
    a, = x["action"]
    assert (a["to"], a["part"]) == ("gus", part)
    c = _order(x)["cast"][0]
    assert c["beats"]["R"], "the hand goes there"


def test_a_hand_goes_to_the_forehead_the_words_name():
    x = _shot("He pats his big hand on your forehead,", cast=[{"who": "brother", "spot": "right"}, GUS], action=[{"who": "brother", "do": "pat", "to": "gus"}])
    x, = _carried("living_room", x)
    assert x["action"][0]["part"] == "forehead"


def test_a_box_that_is_hugged_is_held_tight_and_nobody_is_walked_up_to():
    x = _shot("With what hands?!", "street", cast=[dict(GUS, does="hug", holds="parcel"), {"who": "mailman", "spot": "right"}])
    x, = _carried("street", x)
    assert _acts(x) == [("clutch", "parcel", None)] and x["cast"][0]["does"] == "stand"


def test_a_box_is_shaken_at_the_ear_and_dragging_means_by_the_arm():
    box, = _carried("street", _shot("you shake that box, and it jingles.", "street", action=[{"who": "gus", "do": "pick up", "what": "parcel", "ends": "shakes"}]))
    assert _acts(box) == [("shake", None, "parcel")]
    row = [{"who": "gus", "do": "drag", "to": "mailman", "ends": "by the ankles"}]
    people = [GUS, {"who": "mailman", "spot": "right"}]
    out, = _carried("street", _shot("so you drag him out to see the smoke,", "street", cast=people, action=row))
    feet, = _carried("street", _shot("so you drag him out by the ankles,", "street", cast=people, action=row))
    assert out["action"][0]["ends"] == "" and "ankle" in feet["action"][0]["ends"]


def test_a_thermostat_shows_the_new_number_and_keeps_it():
    x = _shot("you turn the heat up one degree,", action=[{"who": "gus", "do": "set", "to": "thermostat", "text": "72"}])
    first, later = _carried("living_room", x, _shot("and your wife stares at the thermostat"))
    t = next(o for o in _order(first)["objects"] if o["kind"] == "thermostat")
    assert "71" in json.dumps(t) and "72" in json.dumps(t), "it changes in the picture"
    assert any(w["kind"] == "thermostat" and w["text"] == "72" for w in later.get("world") or [])


def test_an_action_is_told_in_steps_from_its_start_to_its_end():
    x = _shot("you turn the heat up", action=[{"who": "gus", "do": "set", "to": "thermostat", "text": "72"}])
    steps = action.plan(x)[0]["steps"]
    assert set(steps) <= set(perform.HEADINGS) and {"starts", "touches", "ends"} <= set(steps) and "thermostat" in steps["touches"]


# ------------------------------------------------------------------------------------------ what lasts
def test_who_freezes_goes_on_shivering_until_the_words_warm_them():
    a, b, c = _carried("living_room", _shot("Your teeth chatter so hard."), _shot("so you smile"), _shot("until you finally warm up again"))
    assert a["cast"][0]["body"]["shiver"] == 1 and 0 < b["cast"][0]["body"]["shiver"] < 1 and "shiver" not in (c["cast"][0].get("body") or {})


def test_water_over_the_head_leaves_somebody_wet():
    a, b = _carried("living_room", _shot("and pour a glass over your head", action=[{"who": "gus", "do": "pour", "what": "glass", "to": "own head"}]), _shot("as proof"))
    assert b["cast"][0]["body"]["wet"] > 0
    assert a["action"][0]["part"] == "head"


def test_somebody_on_their_knees_stays_there_with_a_box_in_the_arms():
    box = dict(GUS, holds="parcel")
    shots = _carried("street", _shot("You drop to your knees,", "street", cast=[dict(box, does="kneel")]), _shot("and look at the box", "street", cast=[dict(box, does="look around")]), _shot("and you run", "street", cast=[dict(box, does="run")]))
    does = [_order(x, "street")["cast"][0]["does"] for x in shots]
    assert does[:2] == ["kneel", "kneel"] and does[2] != "kneel"


def test_bodies_takes_only_what_can_be_shown():
    assert bodies.tidy(["freezing", "purple", "soaked", "sobbing"]) == ["shiver", "wet"] and bodies.tidy(None) == []


# ------------------------------------------------------------------------------------------ what is seen
def test_smoke_is_never_in_front_of_people():
    x = _shot("forty people close in", "street", cast=[dict(GUS, spot="middle")], things=[{"kind": "smoke", "spot": "middle", "size": 2}])
    o = _order(x, "street")
    smoke = next(p for p in o["props"] if p["kind"] == "smoke")
    assert smoke["at"][1] > o["cast"][0]["at"][1] + .5


def test_whoever_does_something_at_a_door_isnt_behind_somebody_who_stands_there():
    x = _shot("and, click.", "street", cast=[dict(GUS, spot="middle"), {"who": "neighbor", "spot": "left"}, {"who": "mailman", "spot": "right"}], action=[{"who": "mailman", "do": "close", "to": "door"}])
    o = _order(x, "street")
    him = next(c for c in o["cast"] if c["who"] == "mailman")
    at = him["beats"]["root"][-1][1]
    for c in o["cast"]:
        assert c is him or abs(c["at"][0] - at) > .5 and abs(c["at"][0] - o["wall"]["x"]) > .5


def test_a_small_thing_in_the_hands_is_seen_from_nearby():
    near = _order(_shot("she feels it", cast=[WIFE], action=[{"who": "wife", "do": "feel", "to": "own forehead"}]))["camera"]["back"]
    far = _order(_shot("she kicks it", cast=[WIFE], action=[{"who": "wife", "do": "kick", "to": "couch"}]))["camera"]["back"]
    assert near < far


def test_an_action_gets_two_seconds_when_its_neighbours_can_spare_them():
    act = [{"who": "gus", "do": "smash", "to": "tv", "with": "hammer"}]
    shots = [{"say": "one two three four five six seven eight"}, {"say": "smash it", "action": act}, {"say": "one two three four five six seven eight"}]
    words = [[i * .3 + .04, i * .3 + .3] for i in range(18)]
    at = make.room(shots, {"words": words, "seconds": 5.4})
    assert at[2] - at[1] >= 1.8 and all(b - a >= make.LEAST for a, b in zip(at, at[1:]))


# ------------------------------------------------------------------------------------------ what isn't performed is found
def _told(say, deed, touch="", **x):
    return dict(_shot(say, **x), kind="action", deed=deed, touch=touch, when="now", beat=1)


def test_standing_beside_it_is_not_doing_it():
    idle = _told("and unfolds the paper,", "unfolds the paper", "both hands on the paper", cast=[dict(WIFE, holds="paper")])
    done = _told("and unfolds the paper,", "unfolds the paper", "both hands on the paper", cast=[WIFE], action=[{"who": "wife", "do": "unfold", "what": "paper", "text": "HAWAII"}])
    assert "nobody performs it" in perform.lacks(idle, "living_room")[0] and not perform.lacks(done, "living_room")
    assert any("nobody is seen doing it" in t for t in make.missing(dict(idle, place="living_room")))
    assert "unfolds the paper" in beats.asks(idle)["must_happen"] and "must_happen" not in beats.asks(dict(idle, kind="talk"))


def test_a_deed_nobody_did_fails_the_shot_at_four():
    row = {"marks": {k: 9 for k in audit.MARKS}, "text": ""}
    row["marks"]["action"] = 4
    assert audit.failed(row, deed=True) == ["action"] and audit.failed(row) == []


@pytest.mark.parametrize("no, fault, kind", [([3, 7], "", "missing action"), ([9], "", "incorrect action"), ([7], "", "incomplete action"), ([1], "", "incorrect character"), ([5], "", "incorrect physical interaction"),
                                             ([3], "camera", "poor camera framing"), ([10], "", "minor imperfection"), ([], "", "")])
def test_every_failure_has_a_name(no, fault, kind):
    assert action.kind_of(no, fault) == kind


def test_the_ten_questions_hold_what_was_asked_for():
    assert len(action.QUESTIONS) == 10 and all(1 <= n <= 10 for n in action.MUST)
    assert {n for _, those in action.KINDS for n in those} == set(range(1, 11))


def test_a_repair_that_still_doesnt_perform_the_action_is_sent_back():
    idle = dict(_told("and unfolds the paper,", "unfolds the paper", "hands on the paper", cast=[WIFE]), place="living_room")
    done = dict(_told("and unfolds the paper,", "unfolds the paper", "hands on the paper", cast=[WIFE], action=[{"who": "wife", "do": "unfold", "what": "paper"}]), place="living_room")
    assert any("doesn't perform the action either" in t for t in quality.refused(idle, idle)) and not any("perform" in t for t in quality.refused(idle, done))


def test_the_report_says_where_an_action_was_lost():
    asks = {"must_happen": "does it"}
    shots = [{"say": "one", "asks": asks, "plan": [{"action": "x"}]}, {"say": "two", "asks": asks, "plan": [], "lacks": ["nobody performs it"]}, {"say": "three", "asks": asks, "plan": [{"action": "x"}]},
             {"say": "four", "asks": asks, "plan": [{"action": "x"}]}, {"say": "talk", "asks": {}, "plan": []}]
    look = {"problems": [{"shot": n, "level": "major", "what": "he only stands there"} for n in (2, 3, 4)], "actions": {"kinds": {"3": "poor camera framing"}, "failed": {}}}
    got = quality.performed(shots, look, [{"shot": 4, "try": 1, "decision": "lost", "reason": "not in the file"}])
    assert (got["told"], got["done"]) == (4, 1)
    assert [r["lost"].split(":")[0] for r in got["rows"]] == ["in the plan", "in the framing", "in the export"] and got["rows"][0]["kind"] == "missing action"
    assert check._does(shots[1]) and not check._does(shots[4])
