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
            "close": {"to": "door"}, "slam": {"to": "door"}, "sit": {"to": "chair"}, "lie": {"to": "bathtub"}, "get stuck": {"to": "window"}, "pour": {"what": "bucket", "to": "wife"}, "press": {"to": "clock"}, "explode": {"to": "toilet"},
            "hide": {"what": "pan"}, "drop": {"what": "pan"}, "snap": {"what": "hammer"}, "kiss": {"to": "wife"}, "lean out": {"to": "window"}, "run over": {"what": "car", "to": "gus"}, "land on": {"what": "couch", "to": "gus"},
            "break through": {"to": "door"}, "drive through": {"what": "car", "to": "wall"}, "jump off": {}, "hide behind": {"to": "couch"}, "fall onto": {"to": "table"}, "fall past": {"to": "window"}, "open fridge": {"to": "fridge"}, "pile on": {"to": "wife"}, "get on": {"to": "wife"}, "carry": {"to": "wife"}, "support": {"to": "wife"}, "wrap": {"what": "toilet paper", "to": "wife"}, "rise": {"to": "chair"},
            "stand on": {"to": "table"}, "peek out": {"to": "hole"}, "hold on to": {"to": "wife"}, "haul up": {"what": "couch", "to": "ladder"}, "fall through": {"to": "floor"},
            "try": {"to": "door"}, "set": {"to": "thermostat"}, "offer": {"what": "parcel", "to": "wife"}, "clutch": {"what": "parcel"}, "unfold": {"what": "paper"}, "lay": {"what": "bathtub", "to": "wife"}, "stroke": {"to": "floor"}, "plant": {"what": "sign"}, "eat": {"what": "cookie"}}
    assert set(want) == set(action.VERBS) == set(action.ACTS)
    for place in ("living_room", "bathroom", "street", "kitchen"):
        for do, more in want.items():
            if do in ("haul up", "jump off") or do == "open fridge" and place != "kitchen" or do == "fall past" and place == "street" or do == "fall through" and place == "street" or do == "plant" and place != "street":      # only on the roof, only through a floor, and only into a lawn
                continue
            for secs in (.5, 1.2, 3.0):
                for spot in ("left", "right"):
                    s = _scene(place, ("some words here", {"cast": [dict(GUS, spot=spot)], "action": [dict(more, do=do, **({} if do in action.ALONE else {"who": "gus"}))]}))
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
    assert tidy({"who": "gus", "do": "push", "to": "wife"}, place="town") is None, "nobody stands on a floor up there"
    assert tidy({"who": "gus", "do": "push", "to": "wife"}, place="rooftop") and tidy({"who": "gus", "do": "smash", "to": "door", "with": "hammer"}, place="rooftop") is None, "people can push each other on a roof, but there's no door"
    t = stage.tidy({"cast": [GUS], "action": [{"who": "gus", "do": "push", "to": "boss"}]}, "street")
    assert [c["who"] for c in t["cast"]] == ["gus", "boss"], "whoever it happens to is in the picture"


@pytest.mark.parametrize("say, do, to", [("so you tape an out of order sign to the bathroom door", "attach", "door"), ("and you slam the front door", "slam", "door"), ("so you put a hammer through the TV", "smash", "tv"),
                                         ("and then the toilet explodes", "explode", "toilet"), ("you sit.", "sit", "toilet"), ("you sleep in the bathtub", "lie", "bathtub"), ("you're stuck halfway out the window", "get stuck", "window"), ("and he drives it over your goddamn foot", "run over", "gus"), ("and the couch lands on you", "land on", "gus"),
                                         ("while you wave from the bedroom window", "lean out", "window"), ("and you kiss that shiny hammer", "kiss", "hammer")])
def test_a_plan_that_forgot_the_action_gets_it_from_the_words(say, do, to):
    script = {"scenes": [_scene("bathroom", (say, {"cast": [GUS]}))]}
    got = acting.mended(script)["scenes"][0]["shots"][0]["action"]
    assert (got[0]["do"], got[0]["to"]) == (do, to)
    assert not action.problems(script["scenes"][0]["shots"][0], "bathroom") and acting.score(script["scenes"][0]["shots"][0], "bathroom")[0] >= acting.PASS


def test_words_that_only_talk_about_it_get_no_action():
    for say in ("you never slam the door", "you don't want to smash the TV", "the door is open", "it's a sign from above", "you're inside your own smashed TV", "you can kiss your job goodbye"):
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


def test_what_the_first_whole_cartoon_missed_is_seen_in_its_words():
    """Its own sentences (2026-12-25): only 7 of 56 shots had an action, because the words weren't recognised or there was nothing to show them with."""
    want = {"You just snapped the hammer": "snap", "and he drives it over your goddamn foot.": "run over", "so she shoves you off your own fucking porch,": "push", "and lands on you.": "land on", "but your wife's brother kisses that shiny hammer,": "kiss",
            "and he drops the hammer,": "drop", "at the old lady waving from your bedroom window,": "lean out"}
    for say, do in want.items():
        assert do in action.asked(say), say
    s = _scene("street", ("and your couch flies out", {"cast": [GUS]}), ("and lands on you.", {"cast": [GUS]}), ("so she shoves you off your own fucking porch,", {"cast": [GUS, {"who": "neighbor", "spot": "right"}], "camera": {"shot": "wide", "on": "gus"}}))
    out = acting.mended({"scenes": [s]})["scenes"][0]["shots"]
    assert [(a["do"], a["what"], a["to"]) for a in out[1]["action"]] == [("land on", "couch", "gus")] and [(a["who"], a["do"], a["to"], a["ends"]) for a in out[2]["action"]] == [("neighbor", "push", "gus", "flies")]


def test_a_couch_buries_somebody_until_they_get_away():
    under = {"cast": [dict(GUS, does="crawl")]}
    a, b, c = _orders(_scene("street", ("the couch lands on you", {"cast": [GUS], "action": [{"do": "land on", "what": "flying couch", "to": "gus"}]}), ("and you wave from under it", under), ("then you run", {"cast": [dict(GUS, does="run")]})))
    assert a["cast"][0]["beats"]["seat"]["quick"] and a["cast"][0]["beats"]["seat"]["t"] > .2 and b["cast"][0]["beats"]["seat"]["t"] == 0
    assert "beats" not in c["cast"][0] and any(o["kind"] == "couch" for o in c["objects"]), "the couch is still there, nobody is under it"
    home = _orders(_scene("living_room", ("the couch lands on you", {"cast": [GUS], "action": [{"do": "land on", "what": "couch", "to": "gus"}]})))[0]
    assert home["without"] == ["couch"], "it's the couch of that room, not a second one"


def test_a_new_hammer_is_not_the_broken_one():
    old, new = {"kind": "hammer", "spot": "front", "size": 2, "color": "#8A5A33"}, {"kind": "hammer", "spot": "table", "color": "#F4F8FF"}
    a, b = _orders(_scene("living_room", ("You just snapped the hammer", {"cast": [GUS], "things": [old], "action": [{"who": "gus", "do": "smash", "to": "hammer"}]}),
                          ("so you buy a new one", {"cast": [GUS], "things": [new], "action": [{"who": "gus", "do": "pick up", "what": "hammer"}]})))
    (x,), y = a["objects"], next(o for o in b["objects"] if o["kind"] == "hammer")
    assert [e["do"] for e in x["events"]][-1] == "snap" and x["size"] <= 1.3 and not y.get("broken") and y["color"] == "#F4F8FF"


def test_a_shove_off_the_porch_has_a_porch_and_no_parked_car_in_front_of_it():
    two = [{"who": "neighbor", "spot": "left"}, {"who": "gus", "spot": "right"}]
    s = _scene("street", ("he tapes it to the car", {"cast": [GUS], "action": [{"who": "gus", "do": "attach", "what": "notice", "to": "car", "text": "MINE"}]}), ("she shoves you off your own porch", {"cast": two, "action": [{"who": "neighbor", "do": "push", "to": "gus", "ends": "flies"}]}))
    a, b = _orders(s)
    assert b["wall"]["porch"] and not {"car", "notice"} & {o["kind"] for o in b["objects"]} and {"car", "notice"} <= {o["kind"] for o in a["objects"]}


def test_whoever_is_gone_from_the_picture_at_the_end_is_noticed():
    row = {"t": 1.9, "who": "gus", "with": "seat", "what": "neighbor", "gap": 0, "in": 0, "free": 0, "size": .1, "own": True, "end": True}
    assert "when it's over" in action.judge([row])[0][0] and action.judge([dict(row, **{"in": 1})]) == []


def test_what_the_second_whole_cartoon_missed_is_seen_in_its_words():
    """Its own sentences: the pan that never went up the hoodie, the ankles that looked like a hug, the car that broke by itself."""
    him = {"who": "brother", "spot": "left"}
    pan = dict(GUS, holds="pan")
    for say, cast, want in (("so you stuff it up your hoodie", [pan], ("gus", "hide", "pan", None)), ("and it slides out of your hoodie", [pan], ("gus", "drop", "pan", None)),
                            ("he yanks you out by the ankles", [him, GUS], ("brother", "drag", None, "gus")), ("so he hammers the whole street", [dict(him, holds="hammer")], ("brother", "smash", None, "car"))):
        a = acting.mended({"scenes": [_scene("street", (say, {"cast": cast}))]})["scenes"][0]["shots"][0]["action"]
        assert [(x["who"], x["do"], x["what"] or None, x["to"] or None) for x in a] == [want], say


def test_a_pan_up_the_hoodie_stays_out_of_sight_until_it_slides_out():
    a, b, c = _orders(_scene("kitchen", ("you hide it", {"cast": [dict(GUS, holds="pan")], "action": [{"who": "gus", "do": "hide", "what": "pan"}]}), ("you smile", {"cast": [GUS]}),
                             ("and it slides out", {"cast": [GUS], "action": [{"who": "gus", "do": "drop", "what": "pan"}]})))
    size = lambda x: next(e["sizes"] for o in x["objects"] if o["kind"] == "pan" for e in o["events"] if e.get("sizes"))
    assert size(a)[0][1] == 1 and size(a)[-1][1] < .01 and size(c)[0][1] < .01 and size(c)[-1][1] == 1
    assert not any(o["kind"] == "pan" for o in b.get("objects") or []) and not b["cast"][0].get("holds")


def test_dragged_by_the_ankles_is_lying_down_and_a_pan_on_the_head_leaves_stars():
    him = {"who": "brother", "spot": "left"}
    a = _orders(_scene("street", ("he yanks you out by the ankles", {"cast": [him, GUS], "action": [{"who": "brother", "do": "drag", "to": "gus", "ends": "by the ankles"}]})))[0]
    gus = next(c for c in a["cast"] if c["who"] == "gus")
    assert gus["does"] == "fall" and gus["down"] and gus["shift"][-1][1] > .3
    b = _orders(_scene("street", ("he throws it at your head", {"cast": [dict(him, holds="pan"), GUS], "action": [{"who": "brother", "do": "throw", "what": "pan", "to": "gus"}]})))[0]
    assert [x["who"] for x in b["stars"]] == ["gus"]


def test_a_car_from_before_does_not_push_people_out_of_the_picture():
    """The hammer cartoon, 2026-12-25: after the car had been over his foot, six later shots showed an empty street with a car."""
    two = {"cast": [{"who": "brother", "spot": "middle"}, {"who": "wife", "spot": "left"}]}
    s = _scene("street", ("he drives it over your foot", {"cast": [GUS], "action": [{"do": "run over", "what": "car", "to": "gus"}]}), ("He points at you", two), ("get out of my car", two), ("at the door", {"cast": [GUS], "things": [{"kind": "car", "spot": "road"}]}))
    alone = _orders(_scene("street", ("He points at you", two)))[0]
    a, b, c, d = _orders(s)
    at = lambda o: [x["at"] for x in o["cast"]]
    assert at(b) == at(c) == at(alone) and not b.get("objects"), "it drove on"
    car = next(o for o in c["objects"] if o["kind"] == "car")
    assert car["at"][1] == stage.CURB and all(p[1] < stage.CURB - .7 for p in at(c)), "parked behind them when the words are about it"


def test_a_planned_car_is_seen_behind_the_people():
    x = _orders(_scene("street", ("he sold you your car last month,", {"cast": [GUS, {"who": "mailman", "spot": "right"}], "things": [{"kind": "car", "spot": "road"}], "camera": {"shot": "two", "on": "gus"}})))[0]
    assert [p["at"][1] for p in x["props"] if p["kind"] == "car"] == [stage.CURB]


def test_a_couch_that_landed_on_somebody_lies_upside_down_and_leaves_with_them():
    a, b = _orders(_scene("street", ("the couch lands on you", {"cast": [GUS], "action": [{"do": "land on", "what": "couch", "to": "gus"}]}), ("she laughs", {"cast": [{"who": "wife", "spot": "middle"}]})))
    couch = next(o for o in a["objects"] if o["kind"] == "couch")
    assert couch["events"][0]["path"][-1][-1] > 3 and not b.get("objects")


def test_the_halves_are_gone_when_the_words_are_about_the_new_hammer():
    a, b, c = _orders(_scene("living_room", ("You just snapped the hammer", {"cast": [GUS], "things": [{"kind": "hammer", "spot": "front"}], "action": [{"who": "gus", "do": "snap", "what": "hammer"}]}),
                             ("The new one", {"cast": [dict(GUS, holds="hammer")]}), ("you cry", {"cast": [GUS]})))
    assert [e["do"] for o in a["objects"] for e in o["events"]][-1] == "snap"
    assert not any(o.get("broken") for x in (b, c) for o in x.get("objects") or [])


def test_the_face_of_the_hammer_lands_on_what_it_breaks():
    for to, face in (("phone", [0, 0, -1]), ("tv", [0, 1, 0])):
        o = _orders(_scene("living_room", ("so you smash it", {"cast": [dict(GUS, holds="hammer")], "things": [{"kind": to, "spot": "table"}], "action": [{"who": "gus", "do": "smash", "to": to, "with": "hammer"}]})))[0]
        ham = next(x for x in o["objects"] if x["kind"] == "hammer")
        hit = next(e for e in ham["events"] if e["do"] == "aim")
        assert hit["face"] == face and hit["at"] == next(q["t"] for q in o["contacts"] if q["what"] == to), to


def test_somebody_is_still_under_the_couch_in_the_next_scene():
    a = _scene("street", ("the couch lands on you", {"cast": [GUS], "action": [{"do": "land on", "what": "couch", "to": "gus"}]}))
    b = _scene("street", ("You're cheering under the couch", {"cast": [dict(GUS, does="cheer")]}))
    c = _scene("kitchen", ("later", {"cast": [GUS]}))
    x, y, z = _orders(a, b, c)
    assert y["cast"][0]["beats"]["seat"]["kind"] == "stuck" and any(o["kind"] == "couch" for o in y["objects"]) and "beats" not in z["cast"][0]


def test_what_happens_is_not_under_the_caption():
    gus, brother = dict(GUS), {"who": "brother", "spot": "middle", "holds": "hammer"}
    for x in ({"cast": [gus], "things": [{"kind": "hammer", "spot": "front"}], "action": [{"who": "gus", "do": "snap", "what": "hammer"}]},
              {"cast": [gus], "action": [{"do": "run over", "what": "car", "to": "gus"}]},
              {"cast": [brother], "action": [{"who": "brother", "do": "drop", "what": "hammer"}]}):
        do = x["action"][0]["do"]
        o = _orders(_scene("street", (f"it happens: {do}", x)))[0]
        cam = o["camera"]
        for q in o["contacts"]:
            if q.get("at") and not q.get("end"):
                v = action._seen_at(q["at"], cam["on"], cam["back"], cam["angle"])
                assert not .585 < v < .655 and v < 1, (do, v)
        if do == "drop":
            spot = next(e["land"] for h in o["objects"] for e in h["events"] if e["do"] == "fly")
            assert action._seen_at(spot, cam["on"], cam["back"], cam["angle"]) < .97


def test_two_whites_are_one_hammer_and_a_brown_one_is_another():
    s = _scene("living_room", ("the new hammer", {"cast": [GUS], "things": [{"kind": "hammer", "spot": "front", "color": "#F4F8FF"}], "action": [{"who": "gus", "do": "pick up", "what": "hammer"}]}), ("it's new", {"cast": [GUS], "things": [{"kind": "hammer", "spot": "front", "color": "#E6EEF5"}]}),
               ("you grab it", {"cast": [dict(GUS, holds="hammer")]}))
    last = action.carry([s])[0]["shots"][-1]
    assert [w["color"] for w in last["world"] if w["kind"] == "hammer"] == ["#F4F8FF"]
    assert action._another("#8A5A33", "#F4F8FF") and not action._another("#E6EEF5", "#F4F8FF")


def test_the_broken_hammer_and_the_new_one_each_keep_their_colour():
    held = {"cast": [dict(GUS, holds="hammer")]}
    a, b, c, d = _orders(_scene("living_room", ("You just snapped the hammer", dict(held, action=[{"who": "gus", "do": "snap", "what": "hammer"}])), ("he loved for years", held), ("The new one is shiny", held),
                                ("he sees it", {"cast": [GUS], "things": [{"kind": "hammer", "spot": "front", "color": "#f2f7ff"}]})))
    ham = [next(o for o in x["objects"] if o["kind"] == "hammer") for x in (a, b, c)]
    assert [h["color"] for h in ham] == [action.WORN, action.WORN, "#f2f7ff"] and ham[1].get("broken") and not ham[2].get("broken")


def test_a_phone_with_a_name_on_it_keeps_its_size_when_it_is_smashed():
    o = _orders(_scene("living_room", ("so you smash it", {"cast": [dict(GUS, holds="hammer")], "things": [{"kind": "phone", "spot": "table", "text": "WIFE"}], "action": [{"who": "gus", "do": "smash", "to": "phone", "with": "hammer"}]})))[0]
    assert next(q for q in o["objects"] if q["kind"] == "phone")["text"] == ""


def test_a_shove_off_the_porch_goes_through_the_air_and_ends_beyond_it():
    o = _orders(_scene("street", ("she shoves you off your own porch", {"cast": [{"who": "neighbor", "spot": "left"}, dict(GUS, spot="right")], "action": [{"who": "neighbor", "do": "push", "to": "gus", "ends": "flies"}]})))[0]
    way = next(c for c in o["cast"] if c["who"] == "gus")["shift"]
    assert way[-1][1] >= 1.4 and way[-1][3] == 0 and max(r[3] for r in way) > .3


def test_the_wheel_stands_on_the_foot():
    o = _orders(_scene("street", ("he drives over your foot", {"cast": [GUS], "action": [{"do": "run over", "what": "car", "to": "gus"}]})))[0]
    foot, car = next(q["at"] for q in o["contacts"] if q["with"] == "foot L"), next(q for q in o["objects"] if q["kind"] == "car")
    front = car["events"][0]["path"][1][2] - .58
    assert front < foot[1] < front + .2


def test_somebody_who_runs_with_the_hammer_still_runs():
    a = _scene("street", ("you grab the hammer", {"cast": [GUS], "things": [{"kind": "hammer", "spot": "front"}], "action": [{"who": "gus", "do": "pick up", "what": "hammer"}]}), ("and run", {"cast": [dict(GUS, does="run", holds="hammer")]}))
    o = _orders(a)[1]
    assert o["cast"][0]["does"] == "run" and any(e["do"] == "held" for q in o["objects"] if q["kind"] == "hammer" for e in q["events"])


def _guess(place, say, *cast, **more):
    """The shot as it's drawn when the plan only had the people and forgot what they do."""
    s = _scene(place, (say, {"cast": list(cast), **more}))
    x = s["shots"][0]
    g = action.guessed(x, place)
    assert g, say
    x["action"] = action.tidy([g], x["cast"], x["things"], place, stage.places()[place]["spots"], stage._people())
    assert x["action"], (say, g)
    return s


def test_what_goes_on_a_head_stays_on_it_in_every_later_shot():
    s = _scene("kitchen", ("Your wife puts a bucket on your head", {"cast": [GUS, {"who": "wife", "spot": "right", "holds": "bucket"}], "action": [{"who": "wife", "do": "put", "what": "bucket", "to": "gus"}]}),
               ("you walk around like that", {"cast": [dict(GUS, does="walk")]}))
    away = _scene("street", ("and your boss stares", {"cast": [GUS, {"who": "boss", "spot": "right"}]}), ("your boss sighs", {"cast": [{"who": "boss", "spot": "right"}]}))
    a, b, c, d = _orders(s, away)
    worn = [e for o in a["objects"] for e in o["events"] if e["do"] == "worn"]
    assert worn and worn[0]["by"] == "gus" and worn[0]["at"] == "head" and worn[0]["t"] > .3
    for later in (b, c):                                            # also somewhere else
        assert [(e["t"], e["by"]) for o in later["objects"] if o["kind"] == "bucket" for e in o["events"]] == [(0, "gus")]
    assert not [o for o in d.get("objects") or [] if o["kind"] == "bucket"], "he isn't there, so his bucket isn't either"


def test_a_cone_is_worn_as_soon_as_the_words_say_so_until_it_comes_off():
    s = _scene("street", ("Now you're wearing a cone like a dog", {"cast": [GUS]}), ("and the mailman laughs", {"cast": [GUS, {"who": "mailman", "spot": "right"}]}),
               ("you rip it off", {"cast": [GUS], "action": [{"who": "gus", "do": "tear off", "what": "cone"}]}), ("and run", {"cast": [dict(GUS, does="run")]}))
    a, b, _, d = _orders(s)
    assert all(any(o["kind"] == "cone" and o["events"][0]["do"] == "worn" for o in x["objects"]) for x in (a, b))
    assert not any(e["do"] == "worn" for o in d.get("objects") or [] for e in o["events"])


def test_they_really_come_through_the_door_and_it_stays_broken():
    s = _guess("living_room", "and they come crashing through your front door", {"who": "brother", "spot": "left", "does": "run"}, {"who": "neighbor", "spot": "right", "does": "run"})
    assert s["shots"][0]["action"][0]["do"] == "break through"
    s["shots"].append(dict(stage.tidy({"cast": [GUS]}, "living_room"), say="You look at the door"))
    a, b = _orders(s, seconds=2.6)
    down = next(e for o in a["objects"] if o["kind"] == "door" for e in o["events"] if e["do"] == "down")
    for c in a["cast"]:
        rows = c["beats"]["root"]
        assert rows[0][2] > action.WALL_Y and rows[-1][2] < 0, "from behind the door into the room"
        assert min(r[0] for r in rows if r[2] < action.WALL_Y) > down["t"]
    assert not a["wall"].get("down") and b["wall"]["down"]


def test_on_top_of_you_is_a_heap_with_gus_at_the_bottom():
    s = _guess("living_room", "Three grown adults land on top of you", GUS, {"who": "brother", "spot": "middle"}, {"who": "neighbor", "spot": "right"})
    o = _orders(s, seconds=2.4)[0]
    lift = {c["who"]: c["lift"] for c in o["cast"]}
    assert lift["gus"] == 0 < min(lift["brother"], lift["neighbor"]) and lift["brother"] != lift["neighbor"]


def test_a_push_or_hit_moves_the_whole_body_and_is_checked():
    for do, tool in (("push", None), ("hit", "hammer")):
        o = _orders(_scene("street", ("the neighbor gets you", {"cast": [GUS, {"who": "neighbor", "spot": "right"}], "action": [{"who": "neighbor", "do": do, "to": "gus", "with": tool, "ends": "stumbles"}]})))[0]
        gus = next(c for c in o["cast"] if c["who"] == "gus")
        assert min(r[1] for r in gus["reel"]) < -.3 and gus["shift"][-1][1] < -.4, "away from the one on the right"
        assert any("jolt" in c for c in o["contacts"])
    hit = {"who": "neighbor", "with": "R", "what": "gus", "on": "gus", "gap": 0, "in": 1, "free": 1, "size": .2}
    assert not action.judge([dict(hit, jolt=.05)])
    assert "hardly moves" in action.judge([dict(hit, jolt=.002)])[0][0]


def test_only_real_contact_words_ask_for_these_actions():
    for say, do in (("she jams a cone around your neck", "put"), ("your brother tackles you", "pile on"), ("The cops burst through the door", "break through")):
        assert do in action.asked(say), say
    for say in ("He looks through the door", "you put the bucket down", "You sit on top of the world", "she puts her hand on your head", "he walks to the door"):
        assert not {"put", "pile on", "break through"} & set(action.asked(say)), say


def test_the_wife_wears_a_wedding_dress_all_through_the_wedding():
    s = _scene("street", ("Your wife is the bride at the altar", {"cast": [GUS, {"who": "wife", "spot": "right"}]}), ("and she walks away", {"cast": [{"who": "wife", "spot": "middle", "does": "walk"}]}))
    home = _scene("kitchen", ("At home she makes toast", {"cast": [{"who": "wife", "spot": "middle"}]}))
    a, b, c = _orders(s, home)
    of = lambda o: next(p for p in o["cast"] if p["who"] == "wife").get("outfit")      # noqa: E731
    assert of(a) == of(b) == "wedding dress" and of(c) is None


def test_a_learned_thing_brings_its_recipe_into_an_action(monkeypatch):
    own = {"thing": {k: {"box": [.3, .2, .2], "parts": [], "held": True} for k in ("router", "boat")}}
    monkeypatch.setattr(stage, "learned", lambda k: own.get(k, {}))
    shots = [("he grabs the router", {"cast": [GUS], "action": [{"who": "gus", "do": "pick up", "what": "router"}]}),
             ("and he still has the router", {"cast": [GUS]})]
    for o in _orders(_scene("kitchen", *shots)):
        assert "router" in {x["kind"] for x in o["objects"]}
        assert set(o["learned"]["thing"]) == {"router"}, "the drawing step can't draw it without its recipe"


def test_what_an_action_adds_keeps_the_other_recipes(monkeypatch):
    own = {"thing": {"router": {"a": 1}, "boat": {"b": 1}}}
    monkeypatch.setattr(stage, "learned", lambda k: own.get(k, {}))
    monkeypatch.setattr(stage.basics, "cleared", lambda s: s)
    monkeypatch.setattr(stage, "_order", lambda *a, **k: {"learned": {"place": {"kitchen": {"c": 1}}}})
    monkeypatch.setattr(stage.action, "direct", lambda made, *a: dict(made, objects=[{"kind": "router"}, {"kind": "couch"}]))
    o = stage.order({"cast": [GUS], "things": [], "action": [{"who": "gus"}]}, "kitchen", False, 2, "x")
    assert o["learned"] == {"place": {"kitchen": {"c": 1}}, "thing": {"router": {"a": 1}}}
