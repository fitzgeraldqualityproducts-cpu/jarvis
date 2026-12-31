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
