"""What the words of a shot say a hand does wins over the pose the plan picked (scoreboard 5)."""
from builder import action, basics, openhand


def shot(deed, touch="", does="stand", doer="gus", holds=None, others=(), acts=()):
    cast = [{"who": doer, "spot": "middle", "does": does, "next": None, "mood": "happy", "holds": holds, "text": "", "facing": "camera"}]
    cast += [{"who": w, "spot": "right", "does": "stand", "next": None, "mood": "neutral", "holds": None, "text": "", "facing": "left"} for w in others]
    return {"say": "x", "deed": deed, "touch": touch, "shows": "", "doer": doer, "cast": cast, "things": [], "action": list(acts)}


def test_a_hand_on_the_own_body_beats_the_pose_of_the_plan():
    x = openhand.meant(shot("clamps both hands over his own mouth to keep the scream in", "both his palms pressed on his mouth", "fret"), {}, "street")
    assert (x["palms"]["part"], x["palms"]["hands"]) == ("mouth", 2) and x["cast"][0]["does"] == "stand"
    x = openhand.meant(shot("slaps his own snow-covered backside with one hand", "his palm on the seat of his snowy trousers", "victory"), {}, "street")
    assert x["palms"]["part"] == "backside" and x["palms"]["pats"]


def test_the_second_shot_of_a_moment_keeps_the_hand_there():
    a = shot("pats the square lump on the front of his hoodie with his flat hand", "his palm on the lump in his hoodie, over his belly", "scream")
    assert not openhand.meant(a, {}, "living_room")["palms"]["still"]
    assert openhand.meant(a, {}, "living_room", a)["palms"]["still"]


def test_somebody_elses_belly_is_left_alone():
    x = shot("pats his belly with her flat hand, amazed", "her hand on Gus's belly", doer="neighbor", others=("gus",), acts=[{"who": "neighbor", "do": "pat", "to": "gus", "what": None}])
    assert "palms" not in openhand.meant(x, {}, "street")


def test_a_raised_hammer_and_a_laugh_stay():
    for does in ("raise", "belly laugh"):
        assert "palms" not in openhand.meant(shot("throws his head back with both hands on his belly", "his hands on his own belly", does), {}, "street")


def test_a_scream_with_full_arms_uses_the_body():
    x = openhand.meant(shot("lunges at the shut door and screams at it", "both arms around the parcel", "scream", holds="parcel"), {}, "street")
    assert x["roars"] == "gus"
    assert "roars" not in openhand.meant(shot("screams", "", "scream"), {}, "street")


def test_the_phone_is_at_the_ear_we_see():
    order = {"seconds": 2, "cast": [{"who": "wife", "at": [.8, 0], "does": "call", "holds": {"phone": "R"}}, {"who": "gus", "at": [0, 0], "does": "sit"}]}
    openhand.calls(order, {})
    assert order["cast"][0]["holds"]["phone"] == "L" == order["cast"][0]["calls"] and order["cast"][0]["turn"] < 0


def test_the_couch_of_the_room_is_not_missing():
    assert "couch" in action.FURNITURE["living_room"]
    x = {"say": "takes your couch", "cast": [], "things": [], "camera": {"shot": "wide", "on": None}, "must": {"people": [], "things": ["couch"]}, "world": [{"kind": "couch"}]}
    assert basics.wants(x) == ["couch"]
    out = basics.judge(x, {"set": "living_room", "cast": [], "camera": {}}, {"": {}}, [])
    assert not any("couch" in r[0] for r in out)


def test_the_exam_can_hold_the_pictures_against_the_long_description_too(tmp_path, monkeypatch):
    from builder import ask, exam, make, preview
    monkeypatch.setattr(exam, "cases", lambda only=None: [("c", {"title": "t", "scenes": []}, [1])])
    x = {"say": "a", "deed": "nods", "full": "nods and waves", "cast": [], "things": [], "camera": {}, "kind": "action"}
    monkeypatch.setattr(exam, "shots", lambda *a, **k: [dict(x)])
    monkeypatch.setattr(exam, "unknown", lambda *a, **k: "")
    monkeypatch.setattr(exam, "judge", lambda x, wrong, faults, failed: {"performed": [wrong] if wrong else [], "clean": []})
    monkeypatch.setattr(make, "rehearse", lambda xs, work: (xs, 0))
    monkeypatch.setattr(preview, "stills", lambda xs, work, beat: (["f"], {}))
    monkeypatch.setattr(ask, "room", lambda: (True, ""))
    asked = []

    def look(xs, pictures, work, name):
        asked.append(xs[0]["deed"])
        return ({1: "no wave"} if "waves" in xs[0]["deed"] else {}), None, {}
    monkeypatch.setattr(preview, "look", look)
    out = exam.run(tmp_path, beat=lambda m: None, full=True)
    assert asked == ["nods", "nods and waves"]
    assert out["counts"]["both"] == [1, 1] and out["counts_full"]["both"] == [0, 1] and "wobble" not in out
    asked.clear()
    assert "counts_full" not in exam.run(tmp_path, beat=lambda m: None) and asked == ["nods"]


def test_whoever_does_it_comes_in_from_the_edge_of_the_picture():
    from builder import basics
    row = lambda a, b: {"in": 1, "free": 1, "cut": 0, "span": [a, b], "half": 1.6}      # noqa: E731
    shot = {"doer": "gus", "say": "You won!", "cast": [{"who": "gus"}, {"who": "wife"}], "things": [], "camera": {"shot": "wide", "move": "still", "on": "gus"}, "must": {"people": ["gus"]}}
    order = {"cast": [{"who": "gus", "does": "cheer"}, {"who": "wife", "does": "stand"}], "camera": {}, "props": []}
    fix = basics._inward(shot, {"gus": row(-.9, -.6), "wife": row(.1, .4)}, order, set(), ["gus"])
    assert fix and fix["slide"] < -.5
    must = basics._inward(shot, {"gus": row(-.9, -.6), "wife": row(.5, .8)}, order, set(), ["gus", "wife"])
    assert must and fix["slide"] < must["slide"] < 0, "only as far as there is room for the one who has to be seen too"
    assert basics._inward(shot, {"gus": row(-.9, -.6), "wife": row(.6, .93)}, order, set(), ["gus", "wife"]) is None
    assert basics._inward(shot, {"gus": row(-.2, .2), "wife": row(.6, .9)}, order, set(), []) is None
    assert any(basics.QUIET in t for t, *_ in basics.judge(shot, order, {"gus": row(-.9, -.6), "wife": row(.1, .4)}, None))


def test_hands_on_the_own_body_count_as_something_done():
    from builder import exam, openhand
    x = {"palms": {"who": "gus", "part": "mouth", "hands": 2, "pats": False, "still": False}, "action": []}
    assert exam.asks(x) and openhand.done(x)
    assert not exam.asks({"palms": dict(x["palms"], still=True), "action": []})


# ---- scoreboard 7: why 93 of 126 shots still failed



def test_nobody_stands_in_the_coffee_table_or_through_the_couch():
    from builder import stage
    made = {"cast": [{"who": "gus", "at": [1.0, -.1], "does": "stand"}, {"who": "wife", "at": [0, .9], "does": "stand"}, {"who": "mom", "at": [0, .9], "does": "sit"}]}
    stage._off_the_furniture(made)
    gus, wife, mom = made["cast"]
    assert gus["at"] == [1.0, .44] and wife["at"] == [0, .5] and mom["at"] == [0, .9]
    asleep = {"cast": [{"who": "gus", "at": [0, .93], "does": "sleep", "bed": 1}, {"who": "wife", "at": [.8, -.1], "does": "stand"}]}
    stage._off_the_furniture(asleep)
    assert asleep["cast"][1]["at"] == [.38, -.1]


def test_the_startle_throws_the_arms_out_and_not_over_the_face():
    from builder import recorded
    got = recorded.every()["startle"]
    assert got["poses"] and "recorded" not in got and got["body"]


def _story(place, **more):
    from tests.test_meals import carried, drawn, person, shot as told
    x = dict(told("x", [person("gus"), person("wife", "right")]), doer="gus", must={"people": ["gus"], "things": []}, **more)
    out, = carried(x, place=place)
    return out, drawn(out, place)


def test_who_only_watches_is_left_out_of_a_shot_about_one_person():
    x, _ = _story("living_room", deed="shrugs", touch="", shows="Gus lifts his shoulders.")
    assert [c["who"] for c in x["cast"]] == ["gus"]
    x, _ = _story("living_room", deed="shrugs at his wife", touch="", shows="Gus lifts his shoulders.")
    assert {c["who"] for c in x["cast"]} == {"gus", "wife"}
    x, _ = _story("living_room", deed="shrugs", touch="", shows="Gus lifts his shoulders.", proof=["his wife stares at him"])
    assert {c["who"] for c in x["cast"]} == {"gus", "wife"}


def test_a_box_in_both_arms_stays_there_while_he_pushes_the_door():
    from tests.test_meals import carried, drawn, person, shot as told
    x, = carried(told("he shoves the door", [person("gus", holds="parcel")], deed="shoves the door", acts=[{"who": "gus", "do": "push", "to": "door"}]), place="living_room")
    gus = drawn(x, "living_room")["cast"][0]
    last = [gus["beats"][s][-1][1] for s in "RL"]
    assert all("b" in q for q in last)                                 # both hands on the box in front of the body, not flat on the door


def test_the_nod_shows_the_one_in_the_tub_too():
    from tests.test_meals import carried, drawn, person, shot as told
    x = dict(told("they nod", [person("wife", does="nod"), person("gus", "left")], acts=[{"who": "gus", "do": "sit", "to": "bathtub"}]), doer="wife", must={"people": ["wife", "gus"], "things": ["bathtub"]})
    a, b = carried(x, dict(x), place="bathroom")
    assert drawn(b, "bathroom")["camera"]["shot"] == "act"


# ---- scoreboard 8: feelings that all looked the same

def test_a_fist_in_the_air_for_joy_is_no_boxer():
    assert openhand.meant(shot("punches his fist up into the air", does="punch"), {}, "street")["cast"][0]["does"] == "victory"
    assert openhand.meant(shot("punches the wall", does="punch"), {}, "street")["cast"][0]["does"] == "punch"


def test_no_box_is_left_after_every_box_was_hauled_away():
    from builder import blocked
    world = {"parcel": {"held": None}, "boxes": {"held": None}, "suitcase": {"held": None}}
    blocked.all_hauled({"say": "and has every box hauled away.", "deed": ""}, world)
    assert list(world) == ["suitcase"]
    world = {"parcel": {"held": "gus"}, "boxes": {"held": None}}
    blocked.all_hauled({"say": "and has every box hauled away.", "deed": ""}, world)
    assert list(world) == ["parcel"]
    blocked.all_hauled({"say": "He takes a box away.", "deed": ""}, dict(world, boxes={}))
    assert "parcel" in world


def test_panic_scream_yawn_and_cry_have_their_own_pose_and_face():
    import re
    from pathlib import Path
    from builder import stage
    src = (Path(stage.__file__).parent / "blender_worker.py").read_text(encoding="utf-8")
    assert 'elif does in ("panic", "scream")' not in src and re.search(r'FACES = \{"cry": "crying", "yawn": "yawning", "scream": "scream"\}', src)


# ---- cartoon 71

def test_nobody_is_a_dwarf_for_one_shot():
    from builder import relations
    who = lambda size, w="boss": {"who": w, "size": size}      # noqa: E731
    say = lambda s, *c: {"say": s, "cast": list(c)}      # noqa: E731
    got = relations.one_height([{"shots": [say("He nods.", who("")), say("He nods.", who("")), say("He nods.", who("")), say("You pour it over his head.", who("small")), say("He sits.", who("")), say("He feels so small.", who("small")), say("From the wall.", who("tiny"))]}])[0]["shots"]
    assert [x["cast"][0]["size"] for x in got] == ["", "", "", "", "", "small", "tiny"]
    always = [{"shots": [say("a", who("big", "brother")), say("b", who("big", "brother"))]}]
    assert relations.one_height(always) is always


def test_a_box_wall_goes_up_and_nobody_stands_in_it():
    from tests.test_meals import carried, drawn, person, shot as told
    x, = carried(told("Up goes a wall of boxes, way over your head,", [person("gus", "left")], deed="stares up at the box wall rising over him", acts=[{"who": "gus", "do": "feel", "to": "box wall"}]), place="office")
    o = drawn(x, "office")
    wall = next(q for q in o["objects"] if q["kind"] == "box wall")
    path = next(e for e in wall["events"] if e["do"] == "drive")["path"]
    assert path[0][3] < -1.7 and path[-1][3] == wall["at"][2] and path[-1][0] < 2.6
    assert abs(o["cast"][0]["at"][0] - wall["at"][0]) > 1


def test_who_struts_to_the_door_goes_away_from_the_others():
    from tests.test_meals import carried, drawn, person, shot as told
    x, = carried(told("He struts to the door,", [person("boss", "left", does="strut"), person("gus", "middle")], deed="struts away from gus with big proud steps"), place="office")
    o = drawn(x, "office")
    boss = next(c for c in o["cast"] if c["who"] == "boss")["beats"]["root"]
    gus = next(c for c in o["cast"] if c["who"] == "gus")["at"][0]
    assert abs(boss[-1][1] - gus) > abs(boss[0][1] - gus) >= .7


def test_a_raised_finger_is_no_tap_on_the_chest():
    x = shot("raises his arm high with one finger up", acts=[{"who": "gus", "do": "tap", "to": "gus", "part": "chest"}])
    assert not openhand.meant(x, {}, "office")["action"]
    x = shot("taps his own chest with one finger", acts=[{"who": "gus", "do": "tap", "to": "gus", "part": "chest"}])
    assert openhand.meant(x, {}, "office").get("palms") or openhand.meant(x, {}, "office")["action"]


def test_the_feet_hang_over_the_front_of_a_giant_chair():
    from tests.test_meals import carried, drawn, person, shot as told
    acts = [{"who": "gus", "do": "sit", "to": "chair"}]
    x, = carried(dict(told("You drop into his giant chair", [person("gus", does="cheer")], acts=acts, things=[{"kind": "chair", "spot": "middle", "size": 1.5}])), place="office")
    o = drawn(x, "office")
    chair = next(q for q in o["objects"] if q["kind"] == "chair")
    seat = o["cast"][0]["beats"]["seat"]["at"]
    assert chair["size"] < 1.1 or chair["at"][1] - seat[1] > .15
