"""People big enough to read (the scoreboard of 2026-12-31 called about ten shots "tiny" or "far away"), and faces that can be seen."""
from builder import stage
from tests.test_meals import carried, drawn, person, shot, thing


def _who(o, w):
    return next(c for c in o["cast"] if c["who"] == w)


def test_who_stands_by_the_couch_or_the_tub_stands_right_by_it():
    for seat, place in (("couch", "living_room"), ("bathtub", "bathroom")):
        x, = carried(shot("You feel great,", [person("gus", does="sit"), person("brother", "right"), person("wife", "far right")], acts=[{"who": "gus", "do": "sit", "to": seat, "kept": True}]), place=place)
        o = drawn(x, place)
        sits = _who(o, "gus")["beats"]["seat"]["at"][0]
        at = sorted(_who(o, w)["at"][0] - sits for w in ("brother", "wife"))
        assert all(abs(d) < 1.65 for d in at) and abs(at[1] - at[0]) > .4, (seat, at)


def test_two_who_run_the_same_way_run_next_to_each_other():
    x, = carried(shot("across the road,", [person("gus", "road", does="run", facing="right"), person("neighbor", "road left", does="run", facing="right")], kind="wide"), place="street")
    o = drawn(x, "street")
    assert abs(_who(o, "gus")["at"][0] - _who(o, "neighbor")["at"][0]) <= 1
    y, = carried(shot("She chases you across the road,", [person("gus", "road", does="run", facing="right"), person("neighbor", "road left", does="run", facing="right")], kind="wide"), place="street")
    o = drawn(y, "street")
    assert abs(_who(o, "gus")["at"][0] - _who(o, "neighbor")["at"][0]) >= 1


def test_two_people_fill_the_picture_and_are_both_in_it():
    x, = carried(shot("you said you too,", [person("gus", does="wave"), person("mailman", "right")]), place="living_room")
    o = drawn(x, "living_room")
    cam, half = o["camera"], o["camera"]["back"] * stage.DISTANCE["two"] * .298
    assert cam["shot"] == "two" and cam["back"] < 1 and all(abs(c["at"][0] - cam["on"][0]) + .2 < half for c in o["cast"])


def test_a_face_that_tells_it_is_not_seen_from_behind():
    order = {"camera": {"shot": "two", "angle": 22, "on": [0, 0, 1], "back": 1}, "cast": [{"who": "neighbor", "at": [.5, 0], "turn": -55, "does": "gasp"}, {"who": "gus", "at": [-.5, 0], "turn": 55, "does": "hold"}]}
    assert stage._face_side(order)["camera"]["angle"] == -22
    assert stage._face_side(order)["camera"]["angle"] == -22       # and it stays there


def test_a_quiet_crowd_is_behind_the_ones_it_is_about():
    order = lambda: {"camera": {"shot": "wide", "back": 1.6}, "props": [{"kind": "crowd", "quiet": True}], "cast": [{}, {}]}      # noqa: E731
    assert stage._nearer_than_the_crowd(order(), {"say": "which gets yours."})["camera"]["back"] < 1.2
    assert stage._nearer_than_the_crowd(order(), {"say": "Everybody is staring at you."})["camera"]["back"] == 1.6


def test_all_her_money_is_more_than_one_bill():
    for say, rich in (("Your house takes every cent she's got,", True), ("She gives you a dollar,", False)):
        x, = carried(shot(say, [person("neighbor", holds="money", does="hold")]), place="street")
        assert bool(_who(drawn(x, "street"), "neighbor").get("rich")) is rich


def test_an_ear_on_the_box_has_the_box_at_the_ear():
    _, x = carried(shot("you shake that box,", [person("gus", holds="parcel")], acts=[{"who": "gus", "do": "shake", "to": "parcel"}]), shot("and it jingles.", [person("gus", does="listen", holds="parcel"), person("boss", "far right")], touch="his ear against the parcel, both hands on it"), place="street")
    o = drawn(x, "street")
    gus, box = _who(o, "gus"), next(q for q in o["objects"] if q["kind"] == "parcel")["events"][-1]
    assert gus["beats"]["R"][-1][1]["b"][2] + box["off_by"][2] >= 1.3 and gus["beats"]["R"][-1][1]["b"][0] < -.6      # the hand is under the box, the box at the ear


def test_a_hand_lands_on_the_part_of_the_body_that_was_meant():
    x, = carried(shot("and says nobody could do this,", [person("wife", "right", does="kneel"), person("gus", does="sit")], acts=[{"who": "wife", "do": "pat", "to": "gus", "part": "chest"}]), place="street")
    keys = [k[1]["at"][2] for s in "LR" for k in (_who(drawn(x, "street"), "wife").get("beats") or {}).get(s, []) if k[1] and "p" in k[1]]
    assert keys and max(keys) < .95                                 # he sits on the ground: his chest is where the others' hips are
    y, = carried(shot("You can't feel your ass,", [person("gus")], deed="slaps his own snow-covered backside and grins", acts=[{"who": "gus", "do": "slap", "to": "gus", "part": "knee"}]), place="street")
    assert y["action"][0]["part"] == "backside"
    assert abs(_who(drawn(y, "street"), "gus")["beats"]["root"][0][3]) > 60      # from the side, or nobody sees it


def test_what_burns_at_the_window_burns_behind_the_glass():
    x, = carried(shot("Your pizza's about to burn the house down,", [person("gus", does="gasp", holds="parcel")], things=[{"kind": "pizza", "spot": "window"}, {"kind": "smoke", "spot": "window"}]), place="street")
    o = drawn(x, "street")
    assert o["wall"]["kind"] == "window" and not any(p["kind"] == "pizza" for p in o["props"])
    fire = next(p for p in o["props"] if p["kind"] == "fire")
    assert fire["at"][1] > .95 and _who(o, "gus")["at"][0] < o["wall"]["x"] - .5


def test_no_drawing_function_hides_a_builder_it_calls():
    """A local "box" in act_out() hid the function box(): a bucket of ice couldn't be drawn, and the brother offered nothing (scoreboard 2, cartoon 33, shot 25)."""
    import ast
    from pathlib import Path
    tree = ast.parse((Path(stage.__file__).parent / "blender_worker.py").read_text(encoding="utf-8"))
    top = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    for f in (n for n in tree.body if isinstance(n, ast.FunctionDef)):
        own = {x.id for x in ast.walk(f) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
        calls = {x.func.id for x in ast.walk(f) if isinstance(x, ast.Call) and isinstance(x.func, ast.Name)}
        assert not own & calls & top, f.name


# ---- the second scoreboard: why the big jokes didn't read (2026-12-31)
def test_an_arm_that_jabs_goes_to_where_somebody_is():
    for spot, mirror in (("right", True), ("left", None)):
        x, = carried(shot("whoever did it pays!", [person("wife", does="tell off", looks="gus"), person("gus", spot)]), place="living_room")
        assert _who(drawn(x, "living_room"), "wife").get("mirror") is mirror


def test_who_fans_himself_does_not_pat_his_chest():
    x, = carried(shot("and say, me? I'm boiling!", [person("gus")], deed="fans his face fast with one flat hand, with a big fake grin"), place="living_room")
    assert not x["action"] and x["cast"][0]["does"] == "fan"


def test_a_note_that_is_ripped_is_in_two_halves():
    x, = carried(shot("so she rips it up,", [person("wife", holds="paper")], acts=[{"who": "wife", "do": "smash", "to": "note", "ends": "breaks"}]), place="street")
    assert (x["action"][0]["do"], x["action"][0]["what"]) == ("snap", "paper")


def test_what_was_under_the_hoodie_falls_out_of_it_and_not_out_of_the_hand():
    x, = carried(shot("And the remote falls out of your hoodie.", [person("gus", belly="remote")], acts=[{"who": "gus", "do": "drop", "what": "remote"}]), place="street")
    x["cast"][0]["belly"] = "remote"
    remote = thing(drawn(x, "street"), "remote")
    assert remote["inside"] == "gus" and not any(e["do"] == "held" for e in remote["events"])


def test_a_bath_is_seen_from_above_the_rim():
    x, = carried(shot("I've never felt better!", [person("gus")], acts=[{"who": "gus", "do": "lie", "to": "bathtub", "kept": True}]), place="bathroom")
    assert drawn(x, "bathroom")["camera"].get("above", 0) > .5


def test_a_door_that_shuts_behind_her_is_behind_her():
    x, = carried(shot("and her door clicks shut behind her.", [person("neighbor", "front door"), person("gus", "right")], acts=[{"who": "neighbor", "do": "close", "to": "door"}]), place="street")
    o = drawn(x, "street")
    she = _who(o, "neighbor")
    assert abs(she["beats"]["root"][-1][3]) < 20 and she["beats"]["root"][-1][2] < thing(o, "door")["at"][1] - .4
    assert any(e["do"] == "open" and e["deg"] == 0 for e in thing(o, "door")["events"])


def test_up_to_the_neck_wins_over_a_push_at_the_pile():
    x, = carried(shot("the boxes are up to your neck,", [person("gus")], acts=[{"who": "gus", "do": "push", "to": "boxes"}]), place="living_room")
    assert x.get("buried") == "gus" and not x["action"]


def test_who_walks_in_stops_before_the_others():
    x, = carried(shot("In walks her son with his pillow,", [person("brother", does="walk", holds="pillow", facing="left", size="big"), person("gus", "left")]), place="living_room")
    o = drawn(x, "living_room")
    rows = _who(o, "brother")["beats"]["root"]
    assert rows[0][1] > rows[-1][1] > _who(o, "gus")["at"][0] + .8


def test_a_sign_out_of_the_lawn_is_held_below_the_face():
    x, = carried(shot("pulls down the sign,", [person("neighbor")], acts=[{"who": "neighbor", "do": "pick up", "what": "sign", "text": "FOR SALE"}]), place="street")
    o = drawn(x, "street")
    if "sign" not in [q["kind"] for q in o["objects"]]:             # drawn as a sheet instead: nothing to hide a face with
        raise AssertionError([q["kind"] for q in o["objects"]])
    sign = thing(o, "sign")
    held = next(e for e in sign["events"] if e["do"] == "held")
    hands = _who(o, "neighbor")["beats"]
    top = hands["L"][-1][1]["b"][2] + held["off_by"][2] + .83 * sign["size"]
    assert held["hand"] == "both" and top < 1.25 and abs(hands["root"][-1][3]) < 20


def test_the_gap_in_the_ring_is_where_the_camera_is():
    from pathlib import Path
    src = (Path(__file__).parent.parent / "builder" / "blender_worker.py").read_text(encoding="utf-8")
    assert 'seen=math.radians((shot.get("camera") or {}).get("angle") or 0)' in src and "for a in [seen + gap" in src
