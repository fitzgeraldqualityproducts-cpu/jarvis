"""Who and what is carried and when that ends, bare rooms, the lawn sign (builder/hauling.py), the causes cartoon 60 lost its pictures for."""
import re

from builder import gestures, hauling
from tests.test_gestures import ALONE, _shot
from tests.test_having import _box, _done, _held, _thing
from tests.test_lasting import _fresh, _one, _orders, _story  # noqa: F401

MAIL = (("gus", "left", "stand"), ("mailman", "right", "stand"))
WIFE = (("gus", "left", "stand"), ("wife", "right", "stand"))
CARRY = {"who": "mailman", "do": "carry", "to": "gus", "ends": "arms"}


def _acts(x):
    return [a["do"] for a in x["action"]]


def test_carrying_ends_when_the_hands_do_something_else():
    out = _story(("living_room", _shot("he carries you like a baby", MAIL, [CARRY], deed="carries Gus in his arms"),
                  _shot("he grabs the couch", MAIL, [{"who": "mailman", "do": "pick up", "what": "couch"}], doer="mailman", deed="grabs the couch")))
    assert "carry" in _acts(out[0]["shots"][0]) and "carry" not in _acts(out[0]["shots"][1])


def test_carrying_isnt_started_twice():
    out = _story(("living_room", *[_shot("he carries you like a baby", MAIL, [dict(CARRY)], deed="carries Gus in his arms") for _ in range(2)]))
    acts = [a for a in out[0]["shots"][1]["action"] if a["do"] == "carry"]
    assert len(acts) == 1 and acts[0]["kept"]


def test_a_couch_goes_up_over_the_head_and_stays_there(tmp_path):
    x, o = _done(_shot("there goes your couch", MAIL, [{"who": "mailman", "do": "pick up", "what": "couch"}], doer="mailman", deed="lifts the couch over his head"), tmp_path, place="living_room")
    held = [e for e in _thing(o, "couch")["events"] if e["do"] == "held"]
    assert held and held[0]["mode"] == "up" and "couch" in o["without"]
    assert max(q[1]["b"][2] for s in "RL" for q in _one(o, "mailman")["beats"][s] if q[1] and "b" in q[1]) > 1.8


def test_an_emptied_room_has_no_furniture(tmp_path):
    full = ("living_room", _shot("he takes the couch, he takes everything", MAIL))
    out = _story(full, ("bare living room", _shot("until you stand in an empty room", ALONE)))
    assert not out[0]["shots"][0].get("emptied")
    if out[1]["shots"][0].get("emptied"):
        assert set(hauling.ROOM_THINGS) <= set(_orders(out, tmp_path)[-1]["without"])


def test_bare_only_counts_after_the_full_room_and_a_clearing_out():
    s = lambda place, say: {"place": place, "shots": [{"say": say}]}      # noqa: E731
    marks = lambda *r: [bool(q["shots"][0].get("emptied")) for q in hauling.emptied(list(r))]      # noqa: E731
    assert marks(s("living room", "he takes everything"), s("bare living room", "an empty room")) == [False, True]
    assert marks(s("living room", "hello"), s("bare living room", "good night")) == [False, False]
    assert marks(s("bare living room", "an empty room")) == [False]


def test_two_big_things_dont_fit_in_two_arms():
    world = {"couch": {"kind": "couch", "place": "living_room", "held": "mailman", "size": 1}}
    x = {"say": "", "cast": [{"who": "mailman", "holds": "couch", "does": "stand"}], "things": [], "action": [{"who": "mailman", "do": "pick up", "what": "tv"}]}
    out = hauling.one_load(x, world, "living_room")
    assert out["gone"] == ["couch"] and out["cast"][0]["holds"] is None and world["couch"]["held"] is None


def test_a_sign_in_her_hands_isnt_picked_up_and_has_no_made_up_word(tmp_path):
    shot = _held(_shot("it's your wife's lawn sign", (("wife", "middle", "stand"),), [{"who": "wife", "do": "pick up", "what": "sign"}], doer="wife", shows="The wife stands with a sign in her hands. Then: She lifts it high over her head."), "wife", "sign")
    x, o = _done(shot, tmp_path)
    assert not x["action"] and x["cast"][0]["does"] == "raise"
    assert "SORRY" not in str(o)


def _planted(*after):
    return _story(("street", _held(_shot("she plants it on the lawn", WIFE, [{"who": "wife", "do": "plant", "what": "sign", "text": "WELCOME HOME"}], place="street", doer="wife", deed="rams the post of the sign into the grass"), "wife", "sign"), *after))


def test_the_planted_sign_is_one_sign(tmp_path):
    o = _orders(_planted(), tmp_path)[0]
    assert "sign" not in (_one(o, "wife").get("holds") or {}) and [q["kind"] for q in o["objects"]].count("sign") == 1


def test_the_lawn_sign_stands_between_them(tmp_path):
    o = _orders(_planted(_shot("and you finally read the sign", WIFE, place="street", doer="gus", deed="leans in to the front of the sign")), tmp_path)[1]
    sign, gus, wife = _thing(o, "sign"), _one(o, "gus"), _one(o, "wife")
    assert gus["at"][0] + .5 < sign["at"][0] < wife["at"][0] - .5 and sign["at"][1] > gus["at"][1] and sign["text"] == "WELCOME HOME"


def test_what_the_plan_puts_on_the_table_is_out_of_the_hands():
    world = {"parcel": {"kind": "parcel", "place": "living_room", "held": "mailman", "size": 1, "on": None}}
    hauling.meant({"cast": [{"who": "mailman", "holds": None, "does": "stand"}], "things": [{"kind": "parcel", "spot": "table"}], "action": []}, world, "living_room")
    assert world["parcel"]["held"] is None and world["parcel"]["spot"] == "table"


def test_a_wave_isnt_a_pat_on_the_box():
    cast = [{"who": "gus", "does": "wave", "holds": None}, {"who": "mailman", "does": "stand", "holds": "parcel"}]
    x = {"say": "you said you too", "deed": "", "cast": cast, "things": [], "action": [{"who": "gus", "do": "pat", "to": "parcel"}]}
    assert hauling.meant(x, {}, "living_room")["action"] == []


def test_walking_in_goes_in():
    assert [bool(gestures.IN.search(t)) for t in ("Your wife walks in,", "walks through the front door into the bare room", "he walks in circles")] == [True, True, False]


def test_out_of_the_box(tmp_path):
    x, o = _done(_box("she gets the sign", [{"who": "wife", "do": "search", "to": "parcel"}, {"who": "wife", "do": "pick up", "what": "sign"}], WIFE, doer="wife", deed="pulls the lawn sign out of the parcel"), tmp_path)
    assert _acts(x) == ["pick up"]
    assert next(q for q in o["contacts"] if q["who"] == "wife")["what"] == "parcel"


def test_a_free_hand_points_and_shrugs_beside_the_box(tmp_path):
    for does, how in (("point", "at"), ("shrug", "shrug")):
        x, o = _done(_box("it has to come true", (), (("gus", "left", "stand"), ("mailman", "right", does)), who="mailman", doer="mailman", deed="points at Gus" if does == "point" else "shrugs"), tmp_path, _box("he stands there", (), MAIL, who="mailman"))
        assert how in [a.get("own") for a in x["action"]]


def test_hands_on_the_head(tmp_path):
    _, o = _done(_shot("oh no", WIFE, doer="gus", deed="clutches his head with both hands"), tmp_path, _shot("so", WIFE, [{"who": "wife", "do": "pick up", "what": "bucket"}]))
    assert all(max(q[1]["b"][2] for q in _one(o, "gus")["beats"][s] if q[1]) > 1.5 for s in "RL")
