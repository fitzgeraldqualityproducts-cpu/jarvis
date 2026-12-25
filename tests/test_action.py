"""Actions in the cartoons: the plan's one line becomes steps with real contact, things stay as they were left, and what can't be seen is found."""
import json

import pytest

from builder import acting, action, noises, stage

GUS = {"who": "gus", "spot": "left"}


@pytest.fixture(autouse=True)
def _nothing_learned(monkeypatch):
    monkeypatch.setattr(stage, "learned", lambda k: {})


def _scene(place, *shots):
    out = []
    for say, x in shots:
        t = stage.tidy(x, place)
        assert t, say
        out.append(dict(t, say=say))
    return {"place": place, "night": False, "shots": out}


def _orders(*scenes, seconds=2.2):
    return [stage.order(x, s["place"], False, seconds, "x", seed=i) for s in stage.carry(list(scenes)) for i, x in enumerate(s["shots"])]


def _sign():
    return _scene("bathroom", ("He grabs the out of order sign", {"cast": [GUS], "action": [{"who": "gus", "do": "pick up", "what": "sign", "text": "OUT OF ORDER"}]}),
                  ("and tapes it to the bathroom door", {"cast": [GUS], "action": [{"who": "gus", "do": "attach", "what": "notice", "to": "door"}]}),
                  ("and your brother stares at the sign", {"cast": [{"who": "brother", "spot": "left"}]}))


def test_every_action_can_be_planned_everywhere_and_shown_in_any_time():
    """No combination of an action, a place and a length stops the drawing, and every one says what is touched when, inside the shot."""
    want = {"pick up": {"what": "bottle"}, "attach": {"what": "notice", "to": "door"}, "tear off": {"what": "notice"}, "put": {"what": "parcel", "to": "floor"}, "throw": {"what": "vase", "to": "wall"}, "smash": {"to": "tv", "with": "hammer"},
            "hit": {"to": "wife", "with": "pan"}, "kick": {"to": "printer", "ends": "tips over"}, "push": {"to": "wife", "ends": "falls"}, "drag": {"to": "wife"}, "give": {"what": "money", "to": "wife"}, "open": {"to": "door"},
            "close": {"to": "door"}, "slam": {"to": "door"}, "sit": {"to": "chair"}, "lie": {"to": "bathtub"}, "get stuck": {"to": "window"}, "pour": {"what": "bucket", "to": "wife"}, "press": {"to": "clock"}, "explode": {"to": "toilet"}}
    assert set(want) == set(action.VERBS) == set(action.ACTS)
    for place in ("living_room", "bathroom", "street", "kitchen"):
        for do, more in want.items():
            for secs in (.5, 1.2, 3.0):
                for spot in ("left", "right"):
                    s = _scene(place, ("some words here", {"cast": [dict(GUS, spot=spot)], "action": [dict(more, do=do, **({} if do == "explode" else {"who": "gus"}))]}))
                    o = _orders(s, seconds=secs)[0]
                    json.dumps(o)
                    assert o["camera"]["shot"] == "act", (place, do)
                    assert all(0 <= c["t"] <= secs for c in o["contacts"]) and (o["contacts"] or do == "explode" or secs < 1), (place, do, secs)
                    for c in o["cast"]:
                        for k in ("root", "L", "R", "look"):
                            t = [r[0] for r in (c.get("beats") or {}).get(k) or []]
                            assert t == sorted(t), (place, do, secs, k)


def test_a_sign_is_picked_up_taped_to_the_door_and_stays_there():
    a, b, c = _orders(_sign())
    held = [e for o in a["objects"] if o["kind"] == "notice" for e in o["events"]]
    assert held[0]["do"] == "held" and held[0]["by"] == "gus" and held[0]["t"] > .1, "it lies there until the hand is on it"
    sheet = next(o for o in b["objects"] if o["kind"] == "notice")
    assert b["wall"]["kind"] == "door" and sheet["text"] == "OUT OF ORDER"
    assert [e["do"] for e in sheet["events"]][0] == "held" and sheet["events"][0]["t"] == 0 and sheet["events"][-1]["do"] == "rest", "it comes along in the hand and ends on the door"
    later = next(o for o in c["objects"] if o["kind"] == "notice")
    assert later["taped"] and later["text"] == "OUT OF ORDER" and later["at"] == sheet["events"][-1]["at"] or abs(later["at"][1] - sheet["events"][-1]["at"][1]) < .03


def test_what_is_broken_stays_broken_and_what_is_given_changes_hands():
    s = _scene("living_room", ("you put a hammer through the TV", {"cast": [GUS], "action": [{"who": "gus", "do": "smash", "to": "tv", "with": "hammer"}]}),
               ("and hand your wife the hammer", {"cast": [GUS, {"who": "wife", "spot": "right"}], "action": [{"who": "gus", "do": "give", "what": "hammer", "to": "wife"}]}),
               ("who looks at the TV", {"cast": [{"who": "wife", "spot": "right"}]}))
    a, b, c = _orders(s)
    assert [e["do"] for o in a["objects"] if o["kind"] == "tv" for e in o["events"]][0] == "break" and not next(o for o in a["objects"] if o["kind"] == "tv").get("broken")
    assert next(o for o in c["objects"] if o["kind"] == "tv")["broken"]
    assert [e["by"] for o in b["objects"] if o["kind"] == "hammer" for e in o["events"]] == ["gus", "wife"]
    assert "hammer" in json.dumps(next(p for p in c["cast"] if p["who"] == "wife")) or any(o["kind"] == "hammer" and o["events"][0]["by"] == "wife" for o in c["objects"])


def test_a_thing_left_in_another_place_does_not_follow():
    home = _scene("living_room", ("you put a hammer through the TV", {"cast": [GUS], "action": [{"who": "gus", "do": "smash", "to": "tv", "with": "hammer"}]}))
    street = _scene("street", ("your boss shoves you", {"cast": [{"who": "boss", "spot": "left"}, {"who": "gus", "spot": "right"}], "action": [{"who": "boss", "do": "push", "to": "gus", "ends": "falls"}]}))
    o = _orders(home, street)[1]
    assert o["objects"] == [] and next(c for c in o["cast"] if c["who"] == "gus")["next"][0] == "fall", "no hammer, and the one who is pushed falls over"


def test_an_explosion_throws_off_whoever_sat_there():
    s = _scene("bathroom", ("your brother sits down on the toilet", {"cast": [{"who": "brother"}], "action": [{"who": "brother", "do": "sit", "to": "toilet"}]}),
               ("and the toilet explodes", {"cast": [{"who": "brother"}], "action": [{"do": "explode", "to": "toilet"}]}))
    a, b = _orders(s)
    assert a["cast"][0]["beats"]["seat"]["t"] > 0 and "without" not in a
    assert b["cast"][0]["beats"]["seat"]["off"] == b["blasts"][0]["t"] and b["without"] == ["toilet"], "still sitting there when it goes up"


def test_only_actions_that_can_be_shown_are_kept():
    tidy = lambda *rows, place="living_room": (stage.tidy({"cast": [GUS], "action": list(rows)}, place) or {}).get("action")      # noqa: E731
    assert tidy({"who": "gus", "do": "juggle", "what": "vase"}, {"who": "gus", "do": "smash", "to": "wife"}, {"who": "gus", "do": "attach", "what": "notice", "to": "gus"}, {"who": "gus", "do": "throw", "what": "dragon", "to": "wall"}) is None
    assert tidy({"who": "gus", "do": "push", "to": "wife"}, place="rooftop") is None, "nobody stands on a floor up there"
    t = stage.tidy({"cast": [GUS], "action": [{"who": "gus", "do": "push", "to": "boss"}]}, "street")
    assert [c["who"] for c in t["cast"]] == ["gus", "boss"], "whoever it happens to is in the picture"


@pytest.mark.parametrize("say, do, to", [("so you tape an out of order sign to the bathroom door", "attach", "door"), ("and you slam the front door", "slam", "door"), ("so you put a hammer through the TV", "smash", "tv"),
                                         ("and then the toilet explodes", "explode", "toilet"), ("you sit.", "sit", "toilet"), ("you sleep in the bathtub", "lie", "bathtub"), ("you're stuck halfway out the window", "get stuck", "window")])
def test_a_plan_that_forgot_the_action_gets_it_from_the_words(say, do, to):
    script = {"scenes": [_scene("bathroom", (say, {"cast": [GUS]}))]}
    got = acting.mended(script)["scenes"][0]["shots"][0]["action"]
    assert (got[0]["do"], got[0]["to"]) == (do, to)
    assert not action.problems(script["scenes"][0]["shots"][0], "bathroom") and acting.score(script["scenes"][0]["shots"][0], "bathroom")[0] >= acting.PASS


def test_words_that_only_talk_about_it_get_no_action():
    for say in ("you never slam the door", "you don't want to smash the TV", "the door is open", "it's a sign from above", "you're inside your own smashed TV"):
        assert action.asked(say) == [], say


def test_a_missing_or_rushed_action_goes_back_to_the_planner():
    s = _scene("living_room", ("and you break the vase", {"cast": [GUS, {"who": "wife"}]}), ("tape it", {"cast": [GUS], "action": [{"who": "gus", "do": "attach", "what": "notice", "to": "wall"}]}))
    assert "smash" in action.problems(s["shots"][0], "living_room")[0] and "too few words" in action.problems(s["shots"][1], "living_room")[0]


def test_the_rehearsal_finds_a_hand_that_does_not_reach_and_an_action_out_of_sight(tmp_path, monkeypatch):
    from builder import blender, make
    ok = {"t": 1, "who": "gus", "with": "R", "what": "vase", "gap": .02, "in": 1, "free": 1, "size": .2}
    assert action.judge([ok]) == [] and "reach" in action.judge([dict(ok, gap=.4)])[0][0] and "hidden" in action.judge([dict(ok, free=0)])[0][0] and "out of the picture" in action.judge([dict(ok, **{"in": 0})])[0][0]
    shots = [dict(x, place="living_room", night=False, seconds=2.0) for x in stage.carry([_scene("living_room", ("he takes the vase", {"cast": [GUS], "action": [{"who": "gus", "do": "pick up", "what": "vase"}]}),
                                                                                                 ("he throws the vase", {"cast": [GUS], "action": [{"who": "gus", "do": "throw", "what": "vase", "to": "wall"}]}))])[0]["shots"]]
    asked = []

    def look(orders, w, h, fps, timeout=900):
        asked.append(len(orders))
        return [({}, [dict(ok, free=int(len(asked) > 1))] if len(asked) == 1 and i == 0 or len(asked) > 1 else [dict(ok, gap=.5)]) for i, _ in enumerate(orders)]
    monkeypatch.setattr(blender, "rehearse", look)
    out, got = make.rehearse(shots, tmp_path)
    assert asked == [2, 1], "another camera can't help a hand that's too far away"
    assert out[0]["fix"] and "trouble" not in out[0] and "reach" in out[1]["trouble"] and list(got["actions"]) == ["2"]


def test_actions_are_looked_at_before_during_and_after(tmp_path):
    from builder import make, preview
    x = dict(_sign()["shots"][1], seconds=2.0)
    assert len(preview.moments(x)) == 3 and "sticks the notice on the door" in make._shows(x) and "stays on the door" in make._shows(x)


def test_actions_make_their_own_noise():
    s = stage.carry([_scene("living_room", ("you put a hammer through the TV", {"cast": [GUS], "action": [{"who": "gus", "do": "smash", "to": "tv", "with": "hammer"}]}))])[0]
    x = dict(s["shots"][0], place="living_room", night=False, seconds=2.2, from_=0.0)
    assert "glass break" in [n for _, n in action.heard(x)] and "glass break" in [c["noise"] for c in noises.cues([x])]
    assert all(n in noises.NOISES for n in ("crash", "door slam", "door creak", "splash", "explosion", "slap", "paper rip", "pan clang", "punch", "body fall"))
