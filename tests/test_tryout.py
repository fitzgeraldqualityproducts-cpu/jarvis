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


# ---- cartoon 64
def test_hugging_a_leg_is_done_on_the_knees_beside_them():
    o = _order("hug leg", "worker", "gus")
    worker = next(c for c in o["cast"] if c["who"] == "worker")
    assert worker["does"] == "kneel" and abs(worker["turn"]) <= 16, "nearly facing us, so the upturned face is seen"
    assert all(k[1]["at"][2] < .7 for k in _hand(o, "worker", "R") if "at" in k[1]), "the arms are round the leg, not the belly"


def test_dragged_on_by_the_ankles_when_only_the_picture_says_so():
    drag = {"who": "boss", "do": "drag", "what": None, "to": "gus", "with": None, "ends": "by the ankles", "text": "", "word": ""}
    raw = {"cast": [{"who": "gus", "spot": "middle", "does": "scream"}, {"who": "boss", "spot": "left", "does": "pull"}], "things": [], "action": [drag], "camera": {"shot": "wide", "move": "still", "on": "gus"}, "say": "and he drags you off by the ankles"}
    x = stage.tidy(raw, "street")
    assert x["action"][0]["ends"] == "by the ankles"
    x = dict(x, say="You howl, I can't work,", joke="")
    assert stage._as_said(dict(x, touch="the boss's hands still around Gus's ankles"))["action"][0]["ends"] == "by the ankles"
    assert stage._as_said(dict(x, say="so you drag him out to see"))["action"][0]["ends"] == ""


def test_dropped_out_of_the_arms_is_a_fall_not_a_hover():
    def shot(say):
        pose = {"gus": {"who": "neighbor", "do": "carry", "what": None, "to": "gus", "ends": "arms", "place": "street"}}
        cast = [{"who": "neighbor", "does": "carry", "next": None, "holds": None}, {"who": "gus", "does": "carried", "next": None, "holds": None}]
        x = {"say": say, "cast": cast, "camera": {"shot": "wide"}, "shows": "Gus hits the pavement at the old lady's feet.", "deed": "opens her arms"}
        kept = relations.kept(pose, x, {c["who"]: c for c in cast}, "street", [])
        return kept, {c["who"]: c["does"] for c in cast}
    kept, does = shot("The old lady drops you,")
    assert not kept and does == {"neighbor": "stand", "gus": "fall"}
    kept, does = shot("and she puts you down again.")
    assert not kept and does == {"neighbor": "stand", "gus": "stand"}


def test_in_the_arms_of_somebody_small_the_hands_are_at_her_height():
    place, say, cast, things, act = tryout.cases("neighbor", "gus")["carry"]
    x = stage.tidy({"cast": cast, "things": things, "action": [dict(act, ends="arms")], "camera": {"shot": "medium", "move": "still", "on": None}, "say": say}, place)
    x["say"] = say
    o = stage.order(x, place, True, 3.0, "out")
    assert max(k[1]["b"][2] for k in _hand(o, "neighbor", "R") if "b" in k[1]) < .9


# ---- cartoon 67
def test_a_bucket_is_poured_from_beside_them_over_the_top_of_the_head():
    for who, to in (("gus", "brother"), ("neighbor", "gus"), ("gus", "neighbor")):
        o = _order("pour bucket", who, to)
        doer, wet = (next(c for c in o["cast"] if c["who"] == w) for w in (who, to))
        hand = max(k[1]["w"][2] for k in _hand(o, who, "R") if "w" in k[1])
        reach = 2.02 * {"gus": .98, "neighbor": .86}[who]
        assert hand >= min(1.7 * {"gus": .98, "neighbor": .86, "brother": 1.1}[to], reach) - .02, "as high as the head, or as the arms go"
        assert doer["beats"]["root"][-1][2] >= wet["at"][1], "not between them and us"


# ---- cartoons 68 and 69
def _carried(shot, place):
    x = stage.tidy(shot, place)
    x["say"] = shot["say"]
    x = stage.carry([{"place": place, "night": True, "shots": [x]}])[0]["shots"][0]
    return x, stage.order(x, place, True, 4.0, "out")


def test_carried_home_the_one_who_carries_walks_with_them_in_the_arms_from_the_start():
    shot = {"say": "and your wife's brother carries you home like a baby.", "camera": {"shot": "wide", "move": "track", "on": "brother"},
            "cast": [{"who": "brother", "spot": "middle", "does": "stand"}, {"who": "gus", "spot": "middle", "does": "stand"}], "action": [{"who": "brother", "do": "carry", "to": "gus", "ends": "arms"}]}
    _, o = _carried(shot, "street")
    by, up = (next(c for c in o["cast"] if c["who"] == w) for w in ("brother", "gus"))
    root = by["beats"]["root"]
    assert root[-1][1] - root[0][1] > .5, "he goes along the street"
    assert abs(root[0][3]) < 30, "turned so little that both faces show"
    assert up["beats"]["ride"]["t"] == 0, "in the arms from the first picture on"
    _, o = _carried(dict(shot, say="and your wife's brother picks you up like a baby."), "street")
    assert next(c for c in o["cast"] if c["who"] == "gus")["beats"]["ride"]["t"] > 0, "picked up here: that's shown"


def test_what_is_eaten_off_somebody_elses_head_is_taken_off_it_first():
    world = {"cake": {"kind": "cake", "on": "gus", "spot": "head", "held": None}}
    cast = [{"who": "gus"}, {"who": "wife"}]
    eat = {"who": "wife", "do": "eat", "what": "cake", "to": None, "with": None, "ends": "", "text": "", "word": "bite"}
    assert [a["do"] for a in relations.off_the_head([dict(eat)], world, cast)] == ["tear off", "eat"]
    assert [a["do"] for a in relations.off_the_head([dict(eat, who="gus")], world, cast)] == ["eat"], "his own"
    assert [a["do"] for a in relations.off_the_head([dict(eat)], {"cake": {"kind": "cake", "on": None, "held": "wife"}}, cast)] == ["eat"], "in her hands already"
    assert [a["do"] for a in relations.off_the_head([dict(eat, do="tear off"), dict(eat)], world, cast)] == ["tear off", "eat"], "not twice"


def test_a_couch_heaved_on_top_ends_on_top_of_the_wall_of_boxes():
    shot = {"say": "so you sell the car for a giant couch and shove it on top", "camera": {"shot": "wide", "move": "still", "on": "gus", "from": "front"},
            "cast": [{"who": "gus", "spot": "middle", "does": "stand"}], "action": [{"who": "gus", "do": "lift", "to": "couch"}],
            "things": [{"kind": "couch", "spot": "middle", "size": 2.5}, {"kind": "boxes", "spot": "back", "size": 3}]}
    x, o = _carried(shot, "living_room")
    assert [(a["do"], a["what"], a["to"]) for a in x["action"]] == [("put", "couch", "boxes")]
    rest = [e for t in o["objects"] if t["kind"] == "couch" for e in t["events"] if e["do"] == "rest"]
    assert rest and rest[-1]["at"][2] >= 1.8, "on top of all of them, not inside the pile"
    x, _ = _carried(dict(shot, say="so you sell the car for a giant couch and lift it"), "living_room")
    assert x["action"][0]["do"] == "pick up", "only when the words say on top"


# ---- the birthday cartoon (68, made 12-31)
def test_a_toilet_is_flushed_from_beside_it_on_top_of_the_tank_and_water_jumps():
    o = _order("flush toilet")
    c = next(c for c in o["cast"] if c["who"] == "gus")
    hands = [k[1]["w"][2] for s in "RL" for k in c["beats"].get(s) or [] if isinstance(k[1], dict) and "w" in k[1]]
    assert hands and min(hands) > .75, "on top of the tank: nobody crouches"
    assert abs(c["beats"]["root"][-1][3]) < 60, "turned to us"
    assert [p for p in o["props"] if p["kind"] == "splash" and p.get("color")], "the water"


def test_in_a_car_one_sits_inside_and_it_drives_off_with_them_when_the_words_say_so():
    o = _order("sit in car")
    c = next(c for c in o["cast"] if c["who"] == "gus")
    car = next(t for t in o["objects"] if t["kind"] == "car")
    path = next(e for e in car["events"] if e["do"] == "drive")["path"]
    assert "seat" not in c["beats"] and c["z"] < 0, "in it, not on its roof"
    assert path[-1][1] < path[0][1] - 2 and abs((c["beats"]["root"][-1][1] - c["beats"]["root"][0][1]) - (path[-1][1] - path[0][1])) < .01, "and off they go together"
    place, say, cast, things, act = tryout.cases()["sit in car"]
    for say, moves_, sits in (("You sit in the car and wait.", False, False), ("You sit on the roof of the car.", False, True)):
        x = stage.tidy({"cast": cast, "things": things, "action": [act], "camera": {"shot": "medium", "move": "still", "on": None}, "say": say}, place)
        x["say"] = say
        o = stage.order(x, place, True, 3.0, "out")
        c = next(c for c in o["cast"] if c["who"] == "gus")
        assert ("seat" in c["beats"]) == sits
        assert any(e["do"] == "drive" for t in o["objects"] if t["kind"] == "car" for e in t["events"]) == moves_


# ---- lessons from cartoon 71
def test_pressed_to_the_chest_it_comes_up_under_the_chin_with_both_arms_around_it():
    o = _order("clutch")
    hands = {s: [k[1]["b"] for k in _hand(o, "gus", s) if "b" in k[1]] for s in "RL"}
    assert max(b[2] for b in hands["R"]) > 1.05, "up at the chest, not carried in front of the belly"
    assert min(abs(b[0]) for b in hands["R"][1:]) < .12, "the arms go around it"
    assert max(b[0] for b in hands["R"][1:]) - min(b[0] for b in hands["R"][1:]) > .1, "and it's rocked"


def test_a_thing_too_big_for_under_the_arm_hangs_at_the_side_when_a_hand_goes_to_the_head(monkeypatch):
    from builder import action
    was = action.size
    monkeypatch.setattr(action, "size", lambda kind: (.63, .22, .58, .29) if kind == "parcel" else was(kind))      # as big as the suitcase the PC drew
    place, say, cast, things, act = tryout.cases()["scratch head, parcel in the hands"]
    cam = {"shot": "medium", "move": "still", "on": None}
    first = {"cast": [dict(cast[0], holds=None)], "things": [{"kind": "parcel", "spot": "right"}], "action": [{"who": "gus", "do": "pick up", "what": "parcel"}], "camera": cam, "say": "You pick up the parcel."}
    shots = [dict(stage.tidy(dict(q), place), say=q["say"]) for q in (first, {"cast": cast, "things": things, "action": [act], "camera": cam, "say": say})]
    x = stage.carry([{"place": place, "night": True, "shots": shots}])[0]["shots"][1]
    o = stage.order(x, place, True, 3.0, "out")
    held = [e for t in o["objects"] if t["kind"] == "parcel" for e in t["events"] if e["do"] == "held"]
    assert held and all(e["hand"] == "L" for e in held), "in the other hand: it doesn't go up with the one that scratches"
    assert held[-1]["off_by"][2] < -.5, "hanging from it"
    assert max(k[1]["b"][2] for k in _hand(o, "gus", "R") if "b" in k[1]) > 1.5


def test_a_clap_on_the_shoulder_lands_on_the_shoulder_and_he_keeps_his_face_to_us():
    def drawn(say):
        shot = {"say": say, "camera": {"shot": "act", "move": "still", "on": "brother"},
                "cast": [{"who": "brother", "spot": "left", "does": "stand"}, {"who": "gus", "spot": "right", "does": "stand"}], "action": [{"who": "brother", "do": "pat", "to": "gus", "part": "arm"}]}
        _, o = _carried(shot, "kitchen")
        by = next(c for c in o["cast"] if c["who"] == "brother")
        hand = next(v for v in by["beats"].values() if isinstance(v, list) and any(isinstance(q[1], dict) and q[1].get("p") == "gus" for q in v))
        return by, max(q[1]["at"][2] for q in hand if isinstance(q[1], dict) and "at" in q[1])
    arm, low = drawn("Your brother pats you on the arm.")
    by, high = drawn("Your brother claps his hand on your shoulder: no problem.")
    assert high > low + .15                                         # it was a pat low on the arm (cartoon 72, shot 8)
    assert abs(by["beats"]["root"][-1][3]) < abs(arm["beats"]["root"][-1][3]) - 15      # and not with his back to us


def _alone(say, act, place="living_room"):
    shot = {"say": say, "camera": {"shot": "medium", "move": "still", "on": "gus"}, "cast": [{"who": "gus", "spot": "middle", "does": "stand"}], "action": [act]}
    return _carried(shot, place)[1]


def test_a_hand_in_the_own_pocket_goes_into_it_and_a_buzz_in_there_is_seen():
    quiet = _alone("You put your hand in your pocket,", {"who": "gus", "do": "feel", "to": "gus", "part": "belly"})
    hand = quiet["cast"][0]["beats"]["R"]
    assert hand[-1][1]["b"][2] <= .82 and hand[-1][1]["b"][1] > -.3 and hand[-1][0] >= 3.9       # down in it, and it stays: it hung in front of him (cartoon 73, shot 38)
    assert not [p for p in quiet["props"] if p["kind"] == "splash"]
    loud = _alone("Your pocket buzzes under your hand, ding dong.", {"who": "gus", "do": "feel", "to": "gus", "part": "belly"})
    sparks = [p for p in loud["props"] if p["kind"] == "splash"]
    assert len(sparks) >= 4 and all(p["color"] == "#ffd21f" and .6 < p["at"][2] < 1.0 for p in sparks)      # the bell in his pocket was never seen (shot 39)
    plain = _alone("You feel your belly.", {"who": "gus", "do": "feel", "to": "gus", "part": "belly"})
    assert plain["cast"][0]["beats"]["R"][-1][1] != hand[-1][1]


def test_who_winds_paper_around_themselves_does_it_with_their_own_hands():
    o = _alone("and wind yourself in toilet paper up to the eyes,", {"who": "gus", "do": "wrap", "what": "toilet paper", "to": "gus"})
    b = o["cast"][0]["beats"]
    for side in ("R", "L"):
        high = [q[1]["b"][2] for q in b[side] if q[1]]
        assert len(high) >= 4 and high == sorted(high) and high[-1] - high[0] > .6       # from the hips up to the head: the paper built up by itself (cartoon 73, shot 18)


def test_palms_pushed_down_through_the_air_touch_nothing_and_he_stays_where_he_is():
    act = {"who": "gus", "do": "push", "to": "window"}
    shot = {"say": "no, no, go back down!", "deed": "pushes both palms down through the air at the window", "camera": {"shot": "medium", "move": "still", "on": "gus"},
            "cast": [{"who": "gus", "spot": "middle", "does": "stand"}], "action": [act]}
    x = stage.tidy(shot, "living_room")
    x.update(say=shot["say"], deed=shot["deed"])
    o = stage.order(stage.carry([{"place": "living_room", "night": False, "shots": [x]}])[0]["shots"][0], "living_room", False, 4.0, "out")
    b = o["cast"][0]["beats"]
    for side in ("R", "L"):
        high = [q[1]["b"][2] for q in b[side] if q[1]]
        assert len(high) >= 4 and max(high) - min(high) > .3 and all("p" not in q[1] and "w" not in q[1] for q in b[side] if q[1])      # down and up again, on nothing: he leaned on the window (cartoon 74, shot 36)
    assert not b.get("root") or abs(b["root"][-1][1] - b["root"][0][1]) < .05
    touched = _alone("You push the window.", act)["cast"][0]["beats"]
    assert touched != b


def test_who_collapses_onto_the_bed_out_cold_lies_there_with_the_eyes_shut():
    def fell(say):
        shot = {"say": say, "camera": {"shot": "wide", "move": "still", "on": "gus"}, "cast": [{"who": "gus", "spot": "front", "does": "stand"}],
                "things": [{"kind": "bed", "spot": "middle"}], "action": [{"who": "gus", "do": "fall onto", "to": "bed", "ends": "falls"}]}
        return _carried(shot, "office")[1]["cast"][0]
    out, loud = fell("You collapse backwards onto the bed, out cold."), fell("You crash down onto the bed.")
    assert out["then"][0] == "yawning" and loud["then"][0] == "scream"      # eyes shut, mouth open: he dived screaming with his eyes open (cartoon 74, shot 22)
    assert max(q[3] for q in out["shift"]) < max(q[3] for q in loud["shift"])

