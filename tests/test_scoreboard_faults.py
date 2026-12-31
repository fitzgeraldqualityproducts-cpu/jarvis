"""What the first fresh scoreboard (2026-12-31, cartoons 33, 37 and 38 planned again) showed most often: people inside each other, a wall of boxes that nobody put there, a seat without a couch, tears that got
somebody up from their knees, a freezing crowd that waved."""
import math

from builder import acted, blocked, lasting, stage
from tests.test_meals import carried, drawn, person, shot, thing


def _who(o, w):
    return next(c for c in o["cast"] if c["who"] == w)


def test_a_heap_in_the_middle_of_the_room_is_no_wall_in_front_of_the_door():
    x, = carried(dict(shot("The boxes pour in", [person("gus")]), shows="The driver stands in the open door with a box in his hands. Then: Boxes pile up high in front of Gus, and he backs away."), place="living_room")
    assert not x.get("walled")
    y, = carried(shot("and now a wall of boxes is blocking the door", [person("gus")]), place="living_room")
    assert y["walled"]


def test_the_wall_of_boxes_is_gone_once_it_is_hauled_away():
    a, b, c = carried(shot("and now a wall of boxes is blocking the door", [person("gus")]), shot("and she has every box hauled away.", [person("gus")]), shot("Finally.", [person("gus")]), place="living_room")
    assert a["walled"] and not b.get("walled") and not c.get("walled")


def test_nobody_stands_inside_somebody_beside_the_boxes():
    x, = carried(shot("and now a wall of boxes is blocking the door", [person("gus", "middle"), person("neighbor", "right"), person("wife", "middle")]), place="living_room")
    at = [c["at"] for c in drawn(x, "living_room")["cast"]]
    assert all(math.dist(p[:2], q[:2]) > .4 for i, p in enumerate(at) for q in at[i + 1:])


def test_boxes_up_to_the_neck_are_all_around_him():
    x, = carried(shot("the boxes are up to your neck,", [person("gus")]), place="living_room")
    o = drawn(x, "living_room")
    gus, walls = _who(o, "gus"), [w for w in o["objects"] if w["kind"] == "box wall"]
    front = next(w for w in walls if abs(w["at"][0] - gus["at"][0]) < .1 and w["at"][1] < gus["at"][1])
    assert len(walls) > 4 and .95 < blocked.HIGH * front["size"] < 1.25      # the head looks out over it


def test_he_sits_on_the_couch_when_the_story_says_so_and_goes_on_shivering():
    x, = carried(dict(shot("Your teeth chatter so hard,", [person("gus", does="shiver")]), shows="Gus sits stiffly on the couch while snow blows in."), place="living_room")
    gus = _who(drawn(x, "living_room"), "gus")
    assert gus["beats"]["seat"]["kind"] == "sit" and gus["does"] == "shiver"


def test_nobody_sits_in_the_air_in_front_of_a_door():
    a, b = carried(shot("You sit on the couch,", [person("gus", does="sit")]), shot("and your wife kicks the door open", [person("wife", "left"), person("gus", does="sit")], acts=[{"who": "wife", "do": "kick", "to": "door", "ends": "opens"}]), place="living_room")
    assert not (_who(drawn(b, "living_room"), "gus").get("beats") or {}).get("seat")


def test_tears_do_not_get_anybody_up_from_their_knees():
    a, b = carried(shot("Your wife kneels down,", [person("wife", does="kneel")]), shot("crying,", [person("wife", does="cry")], deed="sobs with tears running down her face", doer="wife"), place="street")
    assert next(c for c in b["cast"])["does"] == "kneel"


def test_a_freezing_crowd_has_its_arms_down_and_a_cheering_one_does_not():
    crowd = [{"kind": "crowd"}]
    assert lasting.hush(crowd, "forty freezing people in party clothes", {}, "The guests stand packed together. Then: They hunch their shoulders and shiver.")[0]["cold"]
    assert "quiet" not in lasting.hush(crowd, "you won!", {}, "The crowd cheers and jumps.")[0]
    assert "quiet" not in lasting.hush(crowd, "you won!", {})[0]


def test_the_yell_is_in_the_face_when_the_hand_is_on_the_belly():
    x = acted.meant(shot("so you pat the lump and yell,", [person("gus", does="scream")], acts=[{"who": "gus", "do": "pat", "to": "gus", "part": "belly"}], deed="pats the lump on his belly with his flat hand"))
    assert x["cast"][0]["does"] == "stand" and x["cast"][0]["mood"] == "scream"


def test_the_remote_falls_and_not_he():
    x = acted.meant(shot("And the remote falls out of your hoodie.", [person("gus", next={"does": "fall", "mood": "scared", "word": "hoodie"})], acts=[{"who": "gus", "do": "drop", "what": "remote"}], deed="stands rigid as the remote drops out"))
    assert x["cast"][0]["next"] is None


def test_a_sign_in_the_lawn_stands_on_its_post():
    x, = carried(shot("and there's a sign on her lawn.", [person("neighbor", "right")], acts=[{"who": "neighbor", "do": "pat", "to": "notice"}], things=[{"kind": "sign", "spot": "far right", "text": "FOR SALE"}],
                      deed="pats the top of the sign that stands in her lawn"), place="street")
    o = thing(drawn(x, "street"), "sign")
    assert o and o["rot"] == [0, 0, 0] and o["size"] >= 1.4


def test_who_looks_at_somebody_is_turned_to_where_that_one_is():
    x, = carried(shot("who turns out to be your boss,", [person("boss", "middle"), person("gus", "middle", does="gasp", looks="boss")], acts=[{"who": "boss", "do": "lean out", "to": "window"}]), place="street")
    o = drawn(x, "street")
    gus, k = _who(o, "gus"), 1 if o["wall"]["x"] > _who(o, "gus")["at"][0] else -1
    assert abs(gus["turn"]) < 20 or gus["turn"] * k > 0


def test_a_pat_does_not_take_the_phone_from_the_ear():
    s = shot("She orders a whole truck of cookies.", [person("neighbor", "right"), person("gus", "left")], acts=[{"who": "neighbor", "do": "pat", "to": "gus"}], deed="talks into the phone at her ear")
    assert stage._calling(dict(s, on_phone=["neighbor"]), {})[0]["does"] == "call"


def test_with_both_arms_round_a_box_a_door_is_tried_with_the_shoulder():
    x, = carried(shot("and you're locked out on the porch", [person("gus", holds="parcel")], acts=[{"who": "gus", "do": "try", "to": "door"}]), place="street")
    o = drawn(x, "street")
    assert not [r for r in _who(o, "gus")["beats"]["R"] if r[1] and "w" in r[1]] and sum(e["do"] == "hit" for e in thing(o, "door")["events"]) >= 2
