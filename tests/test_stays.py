"""What is over, who is out of sight and what hangs where (builder/stays.py), the causes cartoon 61 lost its pictures for."""
from builder import stays
from tests.test_gestures import ALONE, _shot
from tests.test_hauling import _acts
from tests.test_having import _done, _held, _thing
from tests.test_lasting import _fresh, _one, _orders, _story  # noqa: F401

LADY = (("gus", "left", "stand"), ("neighbor", "right", "stand"))
GRIP = {"who": "gus", "do": "hold on to", "to": "neighbor", "ends": "ankle"}


def _beg(**k):
    return _shot("so you throw yourself down and grab her ankle", LADY, [dict(GRIP)], place="street", doer="gus", deed="clings to her ankle with both hands", shows="Gus stands before her. Then: He holds her ankle.", **k)


def test_letting_go_of_the_ankle_ends_it(tmp_path):
    rub = _shot("now you skinned both knees", (("gus", "left", "stand up"), ("neighbor", "right", "stand")), [{"who": "gus", "do": "rub", "to": "gus", "part": "knee"}], place="street", doer="gus", deed="sits on the sidewalk and rubs both his knees", shows="Gus has let go of her ankle and sits on the sidewalk.")
    x, o = _done(rub, tmp_path, _beg())
    assert _acts(x) == ["rub"] and _one(o, "gus")["beats"]["seat"]["kind"] == "sit"
    assert _one(o, "gus")["beats"]["R"][0][1]["part"] == "knee R"


def test_it_goes_on_while_the_words_say_so():
    out = _story(("street", _beg(), _shot("which is beautiful work", LADY, place="street", doer="gus", deed="turns his face from her ankle", shows="Gus lies there holding her ankle.")))
    assert _acts(out[0]["shots"][1]) == ["hold on to"]


def test_he_throws_himself_down_first(tmp_path):
    o = _done(_beg(), tmp_path)[1]
    assert _one(o, "gus")["beats"]["seat"]["t"] > .3


def _shuts(say, deed):
    return _shot(say, (("neighbor", "front door", "stand"), ("gus", "left", "stand")), [{"who": "neighbor", "do": "close", "to": "door"}], place="street", doer="neighbor", deed=deed)


def test_behind_a_shut_door_nobody_is_seen():
    after = _shot("she did not just say that", LADY, place="street", doer="gus", deed="points at the shut door")
    seen = lambda first: [c["who"] for c in _story(("street", first, after))[0]["shots"][1]["cast"]]      # noqa: E731
    assert seen(_shuts("so she steps inside and shuts the door on you", "pulls the front door shut from inside")) == ["gus"]
    assert seen(_shuts("and her door clicks shut behind her", "stands outside as the door falls shut")) == ["gus", "neighbor"]


def test_a_door_only_breaks_once():
    through = {"who": "gus", "do": "break through", "to": "door"}
    out = _story(("living_room", _shot("so you run straight through the shut door", LADY, [dict(through)], doer="gus", deed="bursts through the door"),
                  _shot("land flat on it at her feet", LADY, [dict(through)], doer="gus", deed="lands flat on top of it"), _shot("so you're free", LADY, doer="gus", deed="cheers on top of the fallen door")))
    shots = out[0]["shots"]
    assert _acts(shots[0]) == ["break through"] and "break through" not in _acts(shots[1])
    assert any(w["kind"] == "door" and w["state"] == "broken" for w in shots[2]["world"])


def test_first_the_knees_then_all_of_him():
    wrap = lambda who: {"who": who, "do": "wrap", "what": "bandages", "to": "gus"}      # noqa: E731
    out = _story(("street", _shot("she bandages them", LADY, [wrap("neighbor")], place="street", doer="neighbor", deed="winds the bandage around his knees"),
                  _shot("and keeps going until you're wrapped", LADY, [wrap("gus")], place="street", doer="gus", deed="stands stiff as it closes around his whole body")))
    a, b = (next(a for a in x["action"] if a["do"] == "wrap") for x in out[0]["shots"])
    assert a["only"] == "legs" and b["who"] == "neighbor" and not b.get("only")


def test_the_street_clock_is_over_their_heads(tmp_path):
    o = _done(_shot("she's due at nine", LADY, things=[{"kind": "clock", "spot": "right"}], place="street", doer="neighbor", deed="points up at the street clock with her whole arm"), tmp_path)[1]
    clock = next(p for p in o["props"] if p["kind"] == "clock")
    assert clock["pole"] and clock["at"][2] > 1.6 and clock["at"][0] > max(c["at"][0] for c in o["cast"])
    assert _one(o, "neighbor")["beats"]["L"]


def test_the_notice_hangs_on_the_wall_and_he_points(tmp_path):
    x, o = _done(_held(_shot("He points at the notice, COMPLAINTS,", (("boss", "middle", "stand"), ("gus", "right", "stand")), doer="boss", deed="stretches out his arm and points at the notice"), "boss", "notice"), tmp_path, place="office")
    note = _thing(o, "notice")
    assert note["text"] == "COMPLAINTS" and note["size"] > 2 and not any(e["do"] == "held" for e in note["events"])
    assert [a.get("aim") for a in x["action"]] == ["point"]


def test_the_phone_of_the_last_joke_is_seen(tmp_path):
    o = _done(_shot("the whole job is saying sorry on the phone", LADY, things=[{"kind": "phone", "spot": "middle"}], place="office", doer="gus", deed="grabs his bandaged head"), tmp_path, place="office")[1]
    assert [p["kind"] for p in o["props"]].count("desk phone") == 1


def test_a_page_says_nothing_of_another_story():
    order = {"learned": {"thing": {"folded note": {"parts": [{"shape": "box"}, {"shape": "text", "words": "DON'T"}]}, "mail truck": {"parts": [{"shape": "text", "words": "MAIL"}]}}}}
    stays.pages(order, {"say": "you never read the rest"})
    own = order["learned"]["thing"]
    assert [p["shape"] for p in own["folded note"]["parts"]] == ["box"] and own["mail truck"]["parts"]


def test_a_crash_isnt_a_hug():
    acts = [{"who": "gus", "do": "hug", "to": "neighbor"}, {"who": "gus", "do": "push", "to": "neighbor", "ends": "stumbles"}]
    assert _acts(_story(("street", _shot("because you crashed right into her", LADY, acts, place="street", doer="gus", deed="knocks her backwards")))[0]["shots"][0]) == ["push"]


def test_pointing_at_a_shut_door_shows_the_door():
    x = _story(("street", _shot("she did not just say that", ALONE, place="street", doer="gus", deed="thrusts his arm out and points at the shut door")))[0]["shots"][0]
    assert [(a["to"], a["aim"]) for a in x["action"]] == [("door", "point")]
