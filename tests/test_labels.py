"""One label is one thing with the right words, and who is up on somebody's shoulders stays there (builder/labels.py), the causes cartoon 62 lost its pictures for."""
import re
from pathlib import Path

from builder import labels
from tests.test_gestures import _shot
from tests.test_hauling import _acts
from tests.test_having import _done
from tests.test_lasting import _fresh, _one, _orders, _story  # noqa: F401

TWO = (("gus", "middle", "stand"), ("brother", "left", "stand"))
STICK = {"who": "brother", "do": "attach", "what": "notice", "to": "gus", "text": "KEVIN"}


def _has(x, who, kind, text):
    x["cast"] = [dict(c, holds=kind, text=text) if c["who"] == who else c for c in x["cast"]]
    return x


def _slap():
    return _shot("slaps the wrapper right on your chest", TWO, [dict(STICK)], doer="brother", deed="slaps the wrapper onto Gus's chest")


def _flat(*shots):
    return [x for s in _story(("office", *shots)) for x in s["shots"]]


def _world(x, kind="notice"):
    return next((w for w in x["world"] if w["kind"] == kind), None)


def test_a_label_in_the_hand_says_what_the_plan_says():
    src = Path("builder/blender_worker.py").read_text(encoding="utf-8")
    assert "OUT OF ORDER" not in src and re.search(r'item in \("sign", "paper", "parcel", "notice"\)', src)


def test_the_same_words_are_the_same_thing():
    a = _has(_shot("with the wrapper in your hand", TWO), "gus", "paper", "KEVIN")
    page = _has(_shot("hold up a page", TWO, doer="gus"), "gus", "notice", "NOT FAMILY")
    x = _flat(a, _slap(), page)
    assert _one(x[0], "gus")["holds"] == "notice" and _one(x[2], "gus")["holds"] == "paper"


def test_he_comes_with_it_in_his_hand():
    a = _has(_shot("with the wrapper in your hand", TWO), "gus", "paper", "KEVIN")
    assert _one(_flat(a, _slap())[1], "brother")["holds"] == "notice"


def test_what_is_stuck_on_a_chest_stays_there_until_it_is_torn_off():
    later = _has(_shot("I had one sandwich", TWO, [{"who": "gus", "do": "tap", "to": "notice", "text": "KEVIN"}], doer="gus", deed="throws his arm up with one finger raised"), "gus", "notice", "KEVIN")
    rip = _shot("you rip off the wrapper", TWO, [{"who": "gus", "do": "tear off", "what": "notice", "ends": "falls", "text": "KEVIN"}], doer="gus", deed="tears it off")
    x = _flat(_slap(), later, _shot("she cries", TWO), rip, _shot("he whispers", TWO))
    assert [a["own"] for a in x[1]["action"]] == ["finger"] and _one(x[1], "gus")["holds"] is None      # one finger up (openhand.py), and no hand on the wrapper
    assert [_world(x[i])["on"] for i in (1, 2)] == ["gus", "gus"]
    assert _world(x[4])["on"] is None and _world(x[4])["held"] is None and _world(x[4])["spot"] == "floor"


def test_the_boss_picks_up_the_label_and_not_the_paycheck():
    pay = _has(_shot("not the paycheck", TWO), "brother", "paper", "PAYCHECK")
    rip = _shot("you rip off the wrapper", TWO, [{"who": "gus", "do": "tear off", "what": "notice", "ends": "falls", "text": "KEVIN"}], doer="gus")
    out = _shot("he picks up the wrapper and holds it out", TWO, [{"who": "brother", "do": "offer", "what": "paper", "to": "gus", "text": "KEVIN"}], doer="brother")
    x = _flat(_slap(), pay, rip, out)[3]
    assert x["action"][0]["what"] == "notice" and _world(x)["text"] == "KEVIN"


def test_another_sheet_on_the_car_leaves_the_label_alone():
    sold = _has(_shot("and that's your whole car", TWO, [{"who": "gus", "do": "attach", "what": "notice", "to": "car", "text": "SOLD"}], place="street", doer="gus"), "gus", "notice", "SOLD")
    out = _story(("street", _slap(), sold, _shot("but she cries", TWO)))[0]["shots"]
    assert out[1]["action"][0]["text"] == "SOLD" and _one(out[1], "gus")["holds"] == "notice"
    assert _world(out[2])["on"] == "gus" and _world(out[2])["text"] == "KEVIN"


UP = {"who": "brother", "do": "carry", "to": "gus", "ends": "shoulders"}


def test_up_on_his_shoulders_he_stays_up(tmp_path):
    hoist = _shot("he hoists you onto his shoulders", TWO, [dict(UP)], doer="brother")
    ask = _shot("To get down, you say", TWO, [{"who": "gus", "do": "get on", "to": "brother", "ends": "shoulders"}], doer="gus", shows="Gus sits unhappily on Kevin's shoulders.")
    off = _shot("you climb down", TWO, doer="gus", shows="Gus stands beside him.")
    x = _flat(hoist, ask, off)
    assert [a.get("kept") for a in x[1]["action"]] == [True] and not x[2]["action"]


def test_he_is_taken_along_up_there():
    hoist = _shot("he hoists you onto his shoulders", TWO, [dict(UP)], doer="brother")
    out = _story(("office", hoist), ("street", _shot("so he takes you straight to her", TWO, [dict(UP)], place="street", doer="brother")))
    assert [a.get("kept") for a in out[1]["shots"][0]["action"]] == [True]


def test_the_crowd_goes_home_between_two_scenes():
    full = _shot("he owes the whole office money", TWO)
    full["things"] = [{"kind": "crowd", "spot": "back", "size": 2.0, "text": "", "color": "", "enters": ""}]
    out = _story(("office", full, _shot("family pays", TWO)), ("street", _shot("so you go", TWO, place="street")), ("office", _shot("so you hop to the office", TWO)))
    crowd = lambda x: any(t["kind"] == "crowd" for t in x["things"])      # noqa: E731
    assert crowd(out[0]["shots"][1]) and not crowd(out[2]["shots"][0])


def test_ripping_off_ends_on_the_floor(tmp_path):
    rip = _shot("you rip off the wrapper", TWO, [{"who": "gus", "do": "tear off", "what": "notice", "ends": "falls", "text": "KEVIN", "part": "chest"}], doer="gus")
    o = _done(rip, tmp_path, _slap())[1]
    note = next(q for q in o["objects"] if q["kind"] == "notice")
    assert [e["do"] for e in note["events"]][-2:] == ["held", "fly"]


def test_words():
    assert labels.words("Not  family!") == "NOT FAMILY"


def test_a_step_with_a_body_part_and_nobody_else():
    from builder import perform
    s = perform.steps({"who": "gus", "do": "tear off", "what": "notice", "to": None, "part": "chest"}, {"action": "tears it off", "after": "it's off"})
    assert "chest" in s["moves"]
