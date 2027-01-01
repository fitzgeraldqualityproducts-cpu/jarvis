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


# ------------------------------------------------------------------------------------------ cartoon 38: the check let three missing actions through
def test_somebody_elses_movement_is_not_the_deed():
    cast = [dict(WIFE, does="cheer"), dict(GUS, next={"does": "to the knees", "mood": "scream"}), {"who": "neighbor", "spot": "middle"}]
    x = dict(_told("and there's a sign on her lawn.", "pushes the post of a sign into the grass", "her hands on the sign", place="street", cast=cast), kind="problem", doer="neighbor", object="sign")
    assert "neighbor does not perform it" in perform.lacks(x, "street")[0]
    x = dict(_told("and there's a sign on her lawn.", "pushes the post of a sign into the grass", "her hands on the sign", place="street", cast=cast, action=[{"who": "neighbor", "do": "put", "what": "sign", "to": "lawn"}]), kind="problem", doer="neighbor", object="sign")
    assert _acts(x) == [("plant", "sign", None)] and not perform.lacks(x, "street")


def test_walking_in_with_a_pillow_needs_the_pillow():
    son = {"who": "brother", "spot": "middle", "does": "walk"}
    told = lambda **k: dict(_told("In walks her son with his pillow,", "shuffles in with a pillow clamped under his arm", "the pillow under his arm", cast=[dict(son, **k)]), kind="problem", doer="brother", object="pillow")      # noqa: E731
    assert "the pillow to hold" in perform.lacks(told(), "living_room")[0] and not perform.lacks(told(holds="pillow"), "living_room")


def test_a_walk_with_nothing_to_hold_is_still_enough():
    x = dict(_told("he marches out,", "struts out of the room", "", cast=[dict(GUS, does="walk")]), doer="gus", object="")
    assert not perform.lacks(x, "living_room")


def test_a_beat_tells_the_shot_who_does_it_and_with_what():
    sheet = beats.tidy({"beats": [{"words": "she plants a sign", "kind": "action", "who": "neighbor", "does": "plants a sign", "object": "sign", "touch": "hands on the sign"}]}, "she plants a sign")
    x = beats.into({"scenes": [{"place": "street", "shots": [_shot("she plants a sign", "street")]}]}, sheet)["scenes"][0]["shots"][0]
    assert (x["doer"], x["object"]) == ("neighbor", "sign") and {"doer", "object"} <= set(beats.KEYS)


def test_a_planted_sign_goes_down_and_stays_in_the_lawn():
    a = _shot("she sells her house", "street", cast=[GUS], things=[{"kind": "sign", "spot": "middle", "text": "FOR SALE"}], action=[{"who": "gus", "do": "plant", "what": "sign"}])
    first, later = _carried("street", a, _shot("and waits", "street"))
    o = _order(first, "street")
    sign, = [q for q in o["objects"] if q["kind"] == "sign"]
    assert sign["text"] == "FOR SALE" and sign["events"][-1]["at"][2] < 0 < sign["at"][2] and not any(p["kind"] == "sign" for p in o["props"])
    assert [q["text"] for q in _order(later, "street")["objects"] if q["kind"] == "sign"] == ["FOR SALE"]
    assert _shot("x", action=[{"who": "gus", "do": "plant", "what": "sign"}])["refused"], "not in the living room"


def test_the_floor_is_stroked_on_the_knees_and_a_cat_is_not():
    first, later = _carried("living_room", _shot("you can see your floor", action=[{"who": "gus", "do": "rub", "to": "floor"}]), _shot("so shiny", cast=[GUS]))
    assert _acts(first) == [("stroke", None, "floor")]
    c = _order(first)["cast"][0]
    assert c["does"] == "kneel" and c["beats"]["L"][-1][1]["w"][2] < .1 and later["cast"][0]["does"] == "kneel"
    assert _acts(_shot("he strokes the cat", action=[{"who": "gus", "do": "stroke", "to": "cat"}])) == [("pat", None, "cat")]


@pytest.mark.parametrize("a", [{"do": "put", "what": "bucket", "to": "own head"}, {"do": "feel", "to": "own chest"}, {"do": "slap", "to": "own forehead"}, {"do": "poke", "to": "wife's belly"}, {"do": "pour", "what": "bucket", "to": "own head"},
                               {"do": "put", "what": "cookie", "to": "own mouth"}, {"do": "rub", "to": "floor"}, {"do": "hug", "to": "parcel"}])
def test_a_saved_shot_that_is_tidied_again_stays_the_same(a):
    """In cartoon 38 every new plan forgot which part of the body the hand goes to: "cookie to his mouth" became a cookie on his head."""
    first = _shot("x", cast=[GUS, WIFE], action=[dict(a, who="gus")])
    again = stage.tidy(first, "living_room")
    assert first["action"] == again["action"] and first["action"] and not again.get("refused")


def test_food_goes_into_the_mouth_bite_by_bite_and_is_gone():
    first, later = _carried("living_room", _shot("you shovel in the cookie", action=[{"who": "gus", "do": "put", "what": "cookie", "to": "gus's mouth"}]), _shot("so good", cast=[GUS]))
    assert _acts(first) == [("eat", "cookie", None)]
    o = _order(first)
    cookie, = [q for q in o["objects"] if q["kind"] == "cookie"]
    left = [e["left"] for e in cookie["events"] if e["do"] == "bite"]
    assert left == sorted(left, reverse=True) and left[-1] == 0 and not any(e["do"] == "worn" for e in cookie["events"])
    assert "cookie" not in {w["kind"] for w in later.get("world") or []}


def test_somebody_else_can_be_fed():
    x = _shot("she feeds you", cast=[GUS, WIFE], action=[{"who": "wife", "do": "give", "what": "cookie", "to": "gus's mouth"}])
    assert _acts(x) == [("eat", "cookie", "gus")] and stage.tidy(x, "living_room")["action"] == x["action"]
    assert _order(x)["cast"]


def test_what_cant_be_eaten_or_stay_there_is_refused():
    assert "nothing to eat" in _shot("x", action=[{"who": "gus", "do": "eat", "what": "hammer"}])["refused"][0]["why"]
    assert "belly" in _shot("x", action=[{"who": "gus", "do": "put", "what": "pan", "to": "own belly"}])["refused"][0]["why"]


def test_what_somebody_held_at_home_doesnt_lie_in_the_street():
    """A plate from the living room lay on the pavement in five shots of cartoon 38."""
    home = _shot("he takes the vase", cast=[dict(GUS, holds="vase")], action=[{"who": "gus", "do": "pick up", "what": "vase"}])
    out = _shot("he sneaks a box there", "street", cast=[dict(GUS, holds="parcel")], action=[{"who": "gus", "do": "put", "what": "parcel", "to": "floor"}])
    later = _shot("like a genius", "street", cast=[GUS])
    scenes = stage.carry([{"place": "living_room", "night": False, "shots": [home]}, {"place": "street", "night": True, "shots": [out, later]}])
    kinds = {w["kind"] for w in scenes[1]["shots"][1].get("world") or []}
    assert "vase" not in kinds and "parcel" in kinds


def test_a_box_left_on_the_floor_isnt_in_front_of_what_happens_later():
    first = _shot("he puts it down", action=[{"who": "gus", "do": "put", "what": "parcel", "to": "floor"}])
    _, later = _carried("living_room", first, _shot("and grabs the vase", cast=[GUS], things=[{"kind": "vase", "spot": "middle"}], action=[{"who": "gus", "do": "pick up", "what": "vase"}]))
    box, = [q for q in _order(later)["objects"] if q["kind"] == "parcel"]
    assert box["at"][1] >= .6


def test_the_head_of_a_giant_on_the_couch_is_in_the_picture():
    son = {"who": "brother", "spot": "middle", "size": "giant"}
    shots = _carried("living_room", _shot("takes your couch", cast=[son], action=[{"who": "brother", "do": "sit", "to": "couch"}]), _shot("where the hell are the cookies?", cast=[son, dict(GUS, does="kneel")], camera={"shot": "medium", "on": "brother"}))
    cam = _order(shots[1])["camera"]
    assert cam["on"][2] + .28 + action.HIGH * cam["back"] > .56 + .95 * 1.5 * 1.1, "the top of his head"
    assert abs(cam["angle"]) <= 8


def test_whoever_we_look_past_keeps_their_arms_down():
    x = _shot("she said", "kitchen", cast=[dict(WIFE, does="point"), dict(GUS, does="shrug")], camera={"shot": "shoulder", "on": "wife"})
    assert {c["who"]: c["does"] for c in _order(x, "kitchen")["cast"]}["gus"] == "stand"


def test_somebody_across_the_room_doesnt_make_everybody_small():
    """Cartoon 33, shot 29: Gus in the tub was a dot because his neighbour stood at the other wall."""
    def back(spot):
        him = {"who": "brother", "spot": spot}
        tub = {"kind": "bathtub", "spot": "left"}
        shots = _carried("bathroom", _shot("he lies in the tub", cast=[GUS], things=[tub], action=[{"who": "gus", "do": "lie", "to": "bathtub"}]), _shot("never felt better!", cast=[GUS, him], things=[tub], camera={"shot": "medium", "on": "gus"}))
        return _order(shots[1], "bathroom")["camera"]["back"]
    assert back("right") < 5


def test_a_name_tag_slapped_on_somebody_stays_on_their_chest():
    """Cartoon 43 hung on name tags, and "slaps his tag on Gus" had no picture at all."""
    for do, what in (("slap", "tag"), ("put", "name tag"), ("stick", "sticker"), ("tape", "label")):
        x = _shot("Kevin slaps his name tag on you", "office", cast=[GUS, WIFE], things=[{"kind": "tag", "spot": GUS.get("spot", "left"), "text": "KEVIN"}], action=[{"who": "wife", "do": do, "what": what, "to": "gus"}])
        a, = x["action"]
        assert (a["do"], a["what"], a["to"], a["text"]) == ("attach", "notice", "gus", "KEVIN") and not x["things"], (do, what)


def test_a_slap_in_ones_own_face_lands_on_it():
    """It pointed across the room: the movement was the one for somebody who stands there."""
    x = _order(_shot("you slap yourself", cast=[GUS], action=[{"who": "gus", "do": "slap", "to": "own face"}]))
    me = next(c for c in x["cast"] if c["who"] == "gus")
    last = me["beats"]["hands"]["R"][-1][1]["b"] if "hands" in me["beats"] else None
    hit = next(c for c in x["contacts"] if c["who"] == "gus" and c["what"] == "own face")
    assert abs(hit["body"][0]) < .3 and hit["body"][2] > 1.3 and (last is None or last == hit["body"])


def test_whoever_picks_up_something_written_shows_it_to_us():
    x = _order(_shot("you pick up the card", cast=[GUS], action=[{"who": "gus", "do": "pick up", "what": "paper", "text": "KEVIN"}]))
    assert abs(x["cast"][0]["beats"]["root"][-1][3]) <= 12


def test_a_car_comes_through_the_wall_and_so_does_a_person():
    """Cartoon 45, shot 31: "your brother drives his car through the wall" was refused, and the two of them only stood there."""
    him = {"who": "brother", "spot": "right"}
    for act in ({"who": "brother", "do": "break through", "to": "wall", "with": "car"}, {"who": "brother", "do": "drive", "what": "car", "to": "wall"}, {"who": "brother", "do": "crash", "what": "car", "to": "house"}):
        x = _shot("he drives it through the wall", cast=[GUS, him], action=[act])
        a, = x["action"]
        assert (a["do"], a["what"], a["to"]) == ("drive through", "car", "wall") and not x.get("refused"), act
    o = _order(x)
    car = next(q for q in o["objects"] if q["kind"] == "car")["events"][0]["path"]
    assert car[0][2] > action.WALL_Y + 1 and car[-1][2] < action.WALL_Y + .3, "from behind the wall into the room"
    assert next(q for q in o["objects"] if q["kind"] == "hole")["events"][0]["do"] == "appear"
    x = _shot("you run straight through the wall", cast=[GUS], action=[{"who": "gus", "do": "break through", "to": "wall"}])
    root = _order(x)["cast"][0]["beats"]["root"]
    assert root[0][2] > action.WALL_Y > root[-1][2]
    x = _shot("the car hits him", "street", cast=[GUS], action=[{"who": "car", "do": "crash into", "to": "gus"}])
    assert x["action"][0]["do"] == "run over"


def test_jumping_off_the_roof_ends_on_the_lawn():
    x = _shot("you jump off the roof", "rooftop", cast=[GUS], action=[{"who": "gus", "do": "jump off", "to": "roof"}])
    c = _order(x, "rooftop")["cast"][0]
    assert not x.get("refused") and c["shift"][0][3] == 0 and c["shift"][-1][3] < -3
    assert _shot("you jump off the couch", cast=[GUS], action=[{"who": "gus", "do": "jump off", "to": "couch"}]).get("refused")


def test_the_words_put_him_on_his_knees_and_a_cake_that_runs_doesnt_make_him_run():
    shots = _carried("kitchen", _shot("so you confess, on your knees", "kitchen", cast=[dict(GUS, does="scream")]), _shot("I forgot!", "kitchen", cast=[dict(GUS, does="raise")]), _shot("the cake is running down your face", "kitchen", cast=[dict(GUS, does="run")]))
    does = [s["cast"][0]["does"] for s in shots]
    assert does[:2] == ["kneel", "kneel"] and does[2] != "run"


def test_what_happens_on_the_lawn_is_seen_on_grass():
    """Cartoon 45: he slept, fell and knelt on the pavement, and the pillow for the lawn lay up on the roof."""
    a, b = _carried("street", _shot("you're sleeping on the lawn", "street", cast=[dict(GUS, does="sleep")]), _shot("and she laughs", "street", cast=[WIFE]))
    assert a["lawn"] and b["lawn"] and _order(a, "street")["lawn"]
    x = _shot("she lays the pillow out on the lawn", "rooftop", cast=[dict(WIFE, holds="pillow"), {"who": "gus", "spot": "ground right"}], action=[{"who": "wife", "do": "put", "what": "pillow", "to": "floor"}])
    s, = stage.carry([{"place": "rooftop", "night": False, "shots": [x]}])
    assert s["place"] == "street" and s["shots"][0]["lawn"]
    s, = stage.carry([{"place": "rooftop", "night": False, "shots": [_shot("you jump off the roof onto the lawn", "rooftop", cast=[GUS])]}])
    assert s["place"] == "rooftop"
    assert "lawn" not in _carried("street", _shot("the cop waves", "street", cast=[GUS]))[0]


def test_somebody_hidden_behind_the_curtain_stays_there_until_they_come_out():
    him = {"who": "brother", "spot": "middle"}
    shots = _carried("living_room", _shot("you hide her brother behind the curtain", cast=[GUS, him], action=[{"who": "gus", "do": "hide behind", "what": "brother", "to": "closed curtain"}]),
                     _shot("your shoes are showing", cast=[GUS, him]), _shot("he jumps out screaming", cast=[GUS, dict(him, does="scream")]))
    a, = shots[0]["action"]
    assert (a["who"], a["by"], a["to"]) == ("brother", "gus", "curtain")
    o = _order(shots[1])
    curtain = next(q for q in o["objects"] if q["kind"] == "curtain")
    c = next(c for c in o["cast"] if c["who"] == "brother")
    assert shots[1]["action"][0]["kept"] and c["beats"]["root"][-1][2] > curtain["at"][1] + .3
    assert all(abs(q["at"][0] - curtain["at"][0]) > 1 for q in o["cast"] if q["who"] != "brother"), "nobody in front of the shoes"
    assert not [a for a in shots[2]["action"] or [] if a["do"] == "hide behind"]


def test_a_fall_onto_the_table_breaks_it_and_a_fall_past_the_window_is_outside():
    shots = _carried("living_room", _shot("you fall onto the coffee table", cast=[GUS, WIFE], action=[{"who": "gus", "do": "fall onto", "to": "coffee table"}]), _shot("she looks at the table", cast=[WIFE]))
    o = _order(shots[0])
    table = next(q for q in o["objects"] if q["kind"] == "table")
    gus = next(c for c in o["cast"] if c["who"] == "gus")
    assert "break" in [e["do"] for e in table["events"]] and abs(gus["at"][0] - table["at"][0]) < .1
    assert next(w for w in shots[1]["world"] if w["kind"] == "table")["state"] == "broken"
    o = _order(_shot("and fall right past her window", cast=[GUS, WIFE], action=[{"who": "gus", "do": "fall past", "to": "window"}]))
    gus = next(c for c in o["cast"] if c["who"] == "gus")
    assert o["wall"]["kind"] == "window" and gus["at"][1] > action.WALL_Y and gus["shift"][0][3] > 2 > -2 > gus["shift"][-1][3]


def test_a_thing_in_the_fridge_comes_out_of_the_open_fridge():
    x = _shot("there's cake in the fridge", "kitchen", cast=[GUS], things=[{"kind": "cake", "spot": "fridge"}], action=[{"who": "gus", "do": "pick up", "what": "cake"}])
    o = _order(_carried("kitchen", x)[0], "kitchen")
    fridge, cake = (next(q for q in o["objects"] if q["kind"] == k) for k in ("fridge", "cake"))
    swing = next(e for e in fridge["events"] if e["do"] == "swing")
    assert swing["t"] + swing["secs"] <= next(e for e in cake["events"] if e["do"] == "held")["t"] and cake["at"][2] > .5


def test_a_finger_to_the_ear_doesnt_put_the_pillow_in_the_face():
    a, b = _carried("street", _shot("she picks up a pillow", "street", cast=[WIFE], action=[{"who": "wife", "do": "pick up", "what": "pillow"}]), _shot("she heard the ladder", "street", cast=[dict(WIFE, holds="pillow")], action=[{"who": "wife", "do": "tap", "to": "wife", "part": "head"}]))
    o = _order(b, "street")
    held = [e["hand"] for q in o["objects"] if q["kind"] == "pillow" for e in q["events"] if e["do"] == "held"] + list(o["cast"][0].get("holds", {}).values())
    assert held and set(held) == {"L"}


def test_a_picture_that_lost_its_action_says_why():
    from builder import jokes
    m = {"words": "he kicks the moon", "joke": "", "place": "living_room", "shot": {"cast": [{"who": "gus", "spot": "middle"}], "action": [{"who": "gus", "do": "pick up", "what": "moon base"}, {"who": "gus", "do": "wave to", "to": "floor"}, {"who": "gus", "do": "stroke", "to": "floor"}]}}
    assert any("(" in v for v in jokes.composed(m)["left"])


def test_dropping_to_the_knees_is_seen_and_staying_there_isnt_done_twice():
    first = _shot("You drop to your knees,", "street", cast=[dict(GUS, does="kneel")])
    then = _shot("boss, who has your spare key?", "street", cast=[dict(GUS, does="kneel")])
    a, b = _carried("street", first, then)
    assert not a["cast"][0].get("knelt") and b["cast"][0]["knelt"]                       # cartoon 37, shot 30: he was down there before the words said so


def test_a_pat_goes_on_the_shoulder_not_the_mouth():
    x, = _carried("street", _shot("he pats her kindly", "street", cast=[dict(GUS, spot="left"), dict(WIFE, spot="right")], action=[{"who": "gus", "do": "pat", "to": "wife"}]))
    rows = [k for c in _order(x, "street")["cast"] for s in "LR" for _, k in (c.get("beats") or {}).get(s, []) if isinstance(k, dict) and k.get("p") == "wife"]
    assert rows and max(k["at"][2] for k in rows) < 1.36


def _chair(size=1.5):
    return {"kind": "chair", "spot": "middle", "size": size, "text": "", "color": "", "enters": ""}


def _seat(order, who="gus"):
    return next((c.get("beats") or {}).get("seat") for c in order["cast"] if c["who"] == who)


def test_a_big_chair_has_a_high_seat():
    seats = [_seat(_order(_carried("office", _shot("you sit down", "office", things=[_chair(v)], action=[{"who": "gus", "do": "sit", "to": "chair"}]))[0], "office")) for v in (1.0, 1.5)]
    assert seats[1]["at"][2] == pytest.approx(seats[0]["at"][2] * 1.5, abs=.01)           # cartoon 46, shot 39: he stood behind it


def test_a_hand_on_the_heart_gets_nobody_up_from_their_chair():
    down = _shot("you sink into the chair", "office", things=[_chair()], action=[{"who": "gus", "do": "sit", "to": "chair"}])
    heart = _shot("oh no", "office", cast=[dict(GUS, does="sit")], things=[_chair()], action=[{"who": "gus", "do": "feel", "to": "gus", "part": "chest"}])
    again = _shot("he sits there", "office", cast=[dict(GUS, does="sit")], things=[_chair()], action=[{"who": "gus", "do": "sit", "to": "chair"}])
    for x in (_carried("office", heart)[0], *_carried("office", down, heart, again)[1:]):
        assert _seat(_order(x, "office"))["t"] == 0


def test_a_page_slaps_flat_onto_the_face_and_a_box_bounces_off():
    page, box = (_order(_carried("office", _shot(f"a {k} hits you", "office", action=[{"do": "land on", "what": k, "to": "gus"}]))[0], "office") for k in ("paper", "parcel"))
    done = lambda o: [(e["do"], e.get("at")) for q in o["objects"] for e in q["events"]]      # noqa: E731
    assert ("worn", "face") in done(page) and ("worn", "face") not in done(box)


@pytest.mark.parametrize("size", [1.0, 1.5])
def test_the_face_isnt_in_the_machine_somebody_hammers_on(size):
    x, = _carried("office", _shot("you bang on it", "office", cast=[dict(GUS, spot="left")], things=[dict(_chair(size), kind="printer")], action=[{"who": "gus", "do": "bang on", "to": "printer"}]))
    o = _order(x, "office")
    b, machine = o["cast"][0]["beats"], next(q for q in o["objects"] if q["kind"] == "printer")
    assert max(v for _, v in b["lean"]) < .13 and abs(b["root"][-1][3]) <= 70                 # upright, half turned to us
    assert abs(b["root"][-1][1] - machine["at"][0]) > .55 * size


def test_a_heap_of_pages_is_low_where_somebody_kneels():
    heap = dict(_chair(.8), kind="papers")
    size = lambda does: next(p["size"] for p in _order(_shot("please", "street", cast=[dict(GUS, does=does)], things=[heap]), "street")["props"] if p["kind"] == "papers")      # noqa: E731
    assert size("kneel") < .2 < size("stand")


# ---- cartoon 47 and ChatGPT's audit of it
def _thing(kind, **x):
    return dict(_chair(), kind=kind, **x)


def _acts_of(o, kind):
    return [e["do"] for q in o["objects"] if q["kind"] == kind for e in q["events"]]


def _bills(o):
    return [q for q in o["objects"] if q["kind"] == "money" and q["events"] and q["events"][0]["do"] == "drive"]


def test_money_leaves_the_hand_or_the_pocket_bill_by_bill():
    away = _shot("and there goes your rent", things=[_thing("money", spot="air", enters="escapes")])
    pocket = _shot("the money is dropping out of your pocket", cast=[dict(GUS, holds="money")], action=[{"who": "gus", "do": "drop", "what": "money", "word": "dropping"}])
    for x, falls in ((away, False), (pocket, True)):
        o = _order(_carried("living_room", x)[0])
        bills = _bills(o)
        assert len(bills) > 5
        starts = [q["events"][0]["path"][1][0] for q in bills]
        assert starts == sorted(starts) and starts[-1] - starts[0] >= .45      # one after the other
        ends = [q["events"][0]["path"][-1][3] for q in bills]
        assert all(z < .3 for z in ends) if falls else all(z > 1 for z in ends)


def test_an_avalanche_starts_with_single_boxes_and_then_buries():
    x, = _carried("living_room", _shot("now a hundred boxes have buried you up to the neck", action=[{"do": "land on", "what": "boxes", "to": "gus", "word": "buried"}]))
    o = _order(x, seconds=2.8)
    first = [q["events"][0]["path"][2][0] for q in o["objects"] if q["kind"] == "parcel"][:5]      # and then the rest of them on his back
    assert len(first) == 5 and max(first) < o["cast"][0]["beats"]["seat"]["t"] + .1 and max(first) - min(first) > .4


def test_whoever_trips_with_something_in_the_hands_goes_down():
    x, = _carried("living_room", _shot("you trip on the rug", cast=[dict(GUS, holds="cake", does="trip")], action=[{"who": "gus", "do": "drop", "what": "cake", "word": "trip"}]))
    o = _order(x)
    assert o["cast"][0]["next"][0] == "trip" and "root" not in o["cast"][0]["beats"] and "fly" in _acts_of(o, "cake")


def test_a_dropped_cake_is_whole_again_when_its_put_on_a_head():
    drop = _shot("you drop the cake", cast=[dict(GUS, holds="cake")], action=[{"who": "gus", "do": "drop", "what": "cake"}])
    put = _shot("and now you wear it as a hat", action=[{"who": "gus", "do": "put", "what": "cake", "to": "gus"}])
    o = _order(_carried("living_room", drop, put)[1])
    cake = next(q for q in o["objects"] if q["kind"] == "cake")
    assert not cake.get("broken") and "worn" in _acts_of(o, "cake")


def test_what_is_done_to_a_paper_in_the_own_hand_happens_there():
    x, = _carried("living_room", _shot("I want every cent back", cast=[dict(GUS, holds="paper", text="DEAR IDIOT")], action=[{"who": "gus", "do": "poke", "to": "paper", "word": "every"}]))
    o = _order(x)
    b = o["cast"][0]["beats"]
    assert _acts_of(o, "paper")[0] == "held" and all("b" in q for _, q in b["R"] if q) and all(q["b"][2] > .8 for _, q in b["R"] if q)


def test_somebody_who_bows_or_stands_by_a_chair_keeps_clear_of_the_other_one():
    boss = dict(GUS, who="boss", spot="right", facing="left")
    bow, = _carried("living_room", _shot("it's yours now", cast=[dict(boss, does="bow"), dict(GUS, spot="middle")], action=[{"who": "gus", "do": "feel", "to": "gus", "part": "chest"}]))
    sit, = _carried("living_room", _shot("you sink into it", cast=[dict(GUS, spot="middle"), boss], things=[_chair(1.2)], action=[{"who": "gus", "do": "sit", "to": "chair"}]))
    bow = dict(bow, cast=[dict(c, does="bow") if c["who"] == "boss" else c for c in bow["cast"]])      # a movement Jarvis learned, so the plan of a test doesn't know it
    for x, far in ((bow, 1.2), (sit, .95)):
        at = {c["who"]: c["at"][0] for c in _order(x)["cast"]}
        assert abs(at["boss"] - at["gus"]) >= far


def test_somebody_who_sits_stays_seated_in_the_next_scene_of_the_same_place():
    from builder import stage
    sit = _shot("you sink into it", things=[_chair()], action=[{"who": "gus", "do": "sit", "to": "chair"}])
    then = _shot("then he reads", cast=[dict(GUS, does="sit")], things=[_chair()])
    got = stage.carry([{"place": "living_room", "night": False, "shots": [sit]}, {"place": "living_room", "night": False, "shots": [then]}])
    assert _seat(_order(got[1]["shots"][0]))["t"] == 0


def test_both_fists_up_is_acted_out_while_seated():
    x, = _carried("living_room", _shot("you're the owner", cast=[dict(GUS, does="sit", mood="excited")], things=[_chair()], shows="His eyes light up. Then: He throws both fists up and cheers.",
                                       action=[{"who": "gus", "do": "sit", "to": "chair"}]))
    assert x["cast"][0]["does"] == "cheer"


def test_there_is_one_tv_in_a_story():
    from builder import relations
    shots = [_shot("the TV shows cake", things=[_thing("cake tv")]), _shot("sold, says the TV", things=[_thing("sold tv")]), _shot("you stare", things=[_thing("tv")])]
    out = relations.one_tv([{"place": "living_room", "night": False, "shots": shots}])
    for x in out[0]["shots"]:
        assert len([t for t in x["things"] if t["kind"].endswith("tv")]) <= 1


# ---- cartoon 48: a last slice, towers of boxes, and whose hands a thing is in
def test_the_last_slice_is_a_slice_and_goes_into_the_mouth_bite_by_bite():
    x, = _carried("living_room", _shot("you eat the last slice", cast=[dict(GUS, does="eat", holds="cookie")], things=[_thing("pizza", spot="in front of face")], action=[{"who": "gus", "do": "eat", "what": "pizza", "word": "eat"}]))
    assert _acts(x) == [("eat", "pizza slice", None)] or x["action"][0]["what"] == "pizza slice"
    o = _order(x, seconds=3)
    left = [e["left"] for q in o["objects"] if q["kind"] == "pizza slice" for e in q["events"] if e["do"] == "bite"]
    assert len(left) >= 2 and left == sorted(left, reverse=True) and left[-1] == 0
    assert not any(q["kind"] in ("pizza", "cookie") for q in o["objects"] + o["props"])


def test_a_whole_pizza_stays_one():
    x, = _carried("living_room", _shot("you bought a pizza", cast=[dict(GUS, holds="pizza")]))
    assert x["cast"][0]["holds"] == "pizza"


def test_a_finger_goes_to_the_thing_in_the_other_ones_hand():
    boss = dict(GUS, who="boss", spot="right", facing="left")
    x, = _carried("living_room", _shot("you gonna eat that?", cast=[dict(GUS, holds="pizza"), boss], action=[{"who": "boss", "do": "poke", "to": "pizza"}]))
    o = _order(x)
    touched = next(q for q in o["contacts"] if q["who"] == "boss" and q.get("at"))
    assert touched["at"][2] > .7                                                              # it lay on the floor for them


def test_what_somebody_picks_up_out_of_other_hands_is_handed_over():
    boss = dict(GUS, who="boss", spot="right", facing="left")
    x, = _carried("living_room", _shot("he picks it up", cast=[dict(GUS, holds="pizza"), boss], action=[{"who": "boss", "do": "pick up", "what": "pizza"}]))
    held = [e["by"] for q in _order(x)["objects"] if q["kind"] == "pizza" for e in q["events"] if e["do"] == "held"]
    assert held[0] == "gus" and held[-1] == "boss"


def test_two_boxes_become_towers_when_the_plan_says_so():
    few = _shot("you hold two boxes", action=[{"who": "gus", "do": "pick up", "what": "pizza boxes"}])
    put = _shot("you put them down", action=[{"who": "gus", "do": "put", "what": "pizza boxes", "to": "floor"}])
    many = _shot("now it's five hundred", things=[_thing("pizza boxes", size=3.0, spot="left"), _thing("pizza boxes", size=3.0, spot="back")])
    got = _carried("living_room", few, put, many)[2]
    assert [t["size"] for t in got["things"] if t["kind"] == "pizza boxes"] == [3.0, 3.0]


def test_who_kneels_begs_from_there_and_who_sits_hugs_it_on_the_floor():
    boss = dict(GUS, who="boss", spot="right", facing="left")
    beg, = _carried("living_room", _shot("you beg him", cast=[dict(GUS, spot="middle", does="kneel", holds="pizza"), boss], action=[{"who": "gus", "do": "offer", "what": "pizza", "to": "boss"}]))
    assert next(c for c in _order(beg)["cast"] if c["who"] == "gus")["does"] == "kneel"
    hug, = _carried("living_room", _shot("it would cost your house", cast=[dict(GUS, does="sit", holds="parcel")], action=[{"who": "gus", "do": "clutch", "what": "parcel"}]))
    assert _seat(_order(hug))["at"][2] < .1


def test_who_kneels_hands_it_up_from_there():
    boss = dict(GUS, who="boss", spot="right", facing="left")
    x, = _carried("living_room", _shot("he picks it up", cast=[dict(GUS, does="kneel", holds="pizza"), boss], action=[{"who": "boss", "do": "pick up", "what": "pizza"}]))
    assert next(c for c in _order(x)["cast"] if c["who"] == "gus")["does"] == "kneel"


def test_who_holds_something_out_is_in_the_picture():
    men = [dict(GUS, who=w, spot=s, does="cry") for w, s in (("boss", "left"), ("cop", "middle"), ("brother", "right"))]
    x = dict(_shot("they shrink back", cast=men), action=[{"who": "gus", "do": "offer", "what": "pizza", "to": "boss", "with": None, "ends": "", "text": "", "word": ""}])
    got = _carried("living_room", x)[0]
    assert {"gus", "boss"} <= {c["who"] for c in got["cast"]} and len(got["cast"]) == 3


# ---- stories 49 to 51, dropped at the test pictures: laughing, a hole, one box, a tree
BROTHER = dict(GUS, who="brother", spot="right", facing="left")
BOX = {"do": "pick up", "what": "parcel", "who": "gus"}


def _gus(o):
    return next(c for c in o["cast"] if c["who"] == "gus")


def test_whoever_laughs_in_the_words_laughs_whatever_the_gesture():
    assert _gus(_order(_shot("you laugh so hard you fall over", cast=[dict(GUS, does="fall")]))).get("laughs")
    assert not _gus(_order(_shot("nobody laughs", cast=[dict(GUS, does="stand")]))).get("laughs")
    assert not _gus(_order(_shot("you never laughed at all", cast=[dict(GUS, does="stand")]))).get("laughs")


def test_in_her_face_is_face_to_face():
    o = _order(_shot("you laugh in her face", cast=[dict(GUS, does="laugh"), WIFE]))
    a, b = (next(c for c in o["cast"] if c["who"] == w) for w in ("gus", "wife"))
    assert abs(a["at"][0] - b["at"][0]) < .9 and a["turn"] * b["turn"] < 0


TREE = {"tree": {"held": False, "box": [2.0, 1.6, 2.0], "parts": []}}


def _with_a_tree(monkeypatch):
    monkeypatch.setattr(stage, "learned", lambda k: TREE if k == "thing" else {})


def test_a_thing_with_a_word_in_front_is_that_thing(monkeypatch):
    _with_a_tree(monkeypatch)
    assert action.known("roof tree") == "tree" and action.known("cracked bathtub") == "bathtub"
    assert action.known("toilet paper") == "toilet paper"                                     # that one is no sheet of paper
    assert _shot("a tree on the roof", "rooftop", things=[_thing("roof tree")])["things"][0]["kind"] == "tree"


def test_he_sits_in_the_branches_not_on_the_bare_roof(monkeypatch):
    _with_a_tree(monkeypatch)
    g = _gus(_order(_shot("and up he goes, with you in his branches", "rooftop", cast=[dict(GUS, spot="middle", does="sit")], things=[_thing("tree", spot="middle")]), "rooftop"))
    assert g["z"] > .5


def test_one_action_that_cant_be_done_leaves_the_tree_in_the_picture(monkeypatch):
    _with_a_tree(monkeypatch)
    x = _shot("a tree", things=[_thing("tree")], action=[{"who": "gus", "do": "kiss", "to": "spaceship"}])
    assert [t["kind"] for t in x["things"]] == ["tree"]


def test_a_bathtub_that_cracks_in_half_leaves_him_sitting_between_with_his_box():
    fall = _shot("the bathtub lands on you and cracks in half", cast=[dict(GUS, holds="parcel"), BROTHER], action=[{"do": "land on", "what": "bathtub", "to": "gus", "ends": "breaks in half"}])
    walk = _shot("now you walk on with the box", cast=[dict(GUS, does="walk", holds="parcel"), BROTHER])
    one, two = _carried("living_room", fall, walk)
    o = _order(one)
    assert "split" in _acts_of(o, "bathtub") and _seat(o)["kind"] == "sit"
    assert [e["by"] for q in o["objects"] if q["kind"] == "parcel" for e in q["events"] if e["do"] == "held"]
    assert not _acts(two) and _seat(_order(two)) is None
    assert _gus(_order(two))["does"] == "walk"                                                # both hands on the box, and the legs go


def test_a_big_thing_that_only_lands_on_him_still_buries_him():
    x, = _carried("living_room", _shot("the bathtub lands on you", action=[{"do": "land on", "what": "bathtub", "to": "gus"}]))
    o = _order(x)
    assert "split" not in _acts_of(o, "bathtub") and _seat(o)["kind"] == "stuck"


def test_a_box_takes_both_hands_and_leaves_the_feet_free():
    assert _gus(_order(_shot("you stand there", cast=[dict(GUS, does="hold", holds="parcel")])))["does"] == "carry"
    x = _carried("living_room", _shot("this box", action=[BOX]), _shot("you kick him", cast=[dict(GUS, does="kick", holds="parcel"), BROTHER]))[1]
    assert _gus(_order(x))["does"] == "kick"


def test_whoever_breaks_in_with_a_box_still_has_it_in_both_hands():
    x = _carried("living_room", _shot("this box", action=[BOX]), _shot("the door falls flat", cast=[dict(GUS, holds="parcel")], action=[{"who": "gus", "do": "break through", "to": "door"}]))[1]
    b = _gus(_order(x, seconds=3))["beats"]
    assert b["R"][-1][1] and b["L"][-1][1]


def test_lifted_like_a_cup_it_goes_over_the_head():
    x = _carried("living_room", _shot("this box", action=[BOX]), dict(_shot("you lift the box over your head", action=[BOX]), big=True))[1]
    b = _gus(_order(x, seconds=3))["beats"]
    assert max(k[1]["b"][2] for k in b["R"] if k[1] and "b" in k[1]) > 1.5


def test_the_box_he_opens_is_the_box_you_carried(monkeypatch):
    monkeypatch.setattr(stage, "learned", lambda k: {"empty box": {"held": True, "box": [.6, .4, .5], "parts": []}} if k == "thing" else {})
    first = _shot("you hold the box", action=[BOX])
    him = dict(BROTHER, holds="empty box")
    opened = _carried("living_room", first, _shot("he opens the box upside down", cast=[dict(GUS, holds="parcel"), him]))[1]
    assert [c["holds"] for c in opened["cast"]] == [None, "empty box"] and "parcel" not in [w["kind"] for w in opened.get("world") or []]
    other = _carried("living_room", first, _shot("he opens another box", cast=[dict(GUS, holds="parcel"), him]))[1]
    assert [c["holds"] for c in other["cast"]] == ["parcel", "empty box"]
