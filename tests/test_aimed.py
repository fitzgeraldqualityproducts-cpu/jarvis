"""builder/aimed.py: where fingers, heads and legs go by the words of the shot, and what stays on a head. Every case is one from cartoon 63."""
from pathlib import Path

import pytest

from builder import action, aimed, basics, gestures, lasting, stage


def cast(*names, **k):
    return [{"who": n, "spot": s, "does": "stand", "mood": "neutral", "holds": None, "next": None, "text": "", "wears": None, "mess": 0, "facing": "camera", "becomes": None, "size": None, **k.get(n, {})} for n, s in zip(names, ("middle", "right", "left"))]


def shot(say, deed, who="gus", acts=(), people=("gus", "worker"), **k):
    row = lambda a: {"who": who, "do": "tap", "what": None, "to": None, "with": None, "ends": "", "text": "", "word": "", **a}      # noqa: E731
    return {"say": say, "deed": deed, "doer": who, "cast": cast(*people, **k.pop("each", {})), "things": [], "gone": [], "lamp_falls": False, "action": [row(a) for a in acts], "camera": {"shot": "medium", "move": "still", "on": who, "from": "front"}, **k}


def played(x, place="kitchen", n=2.0):
    q = stage.carry([{"place": place, "night": False, "shots": [x]}])[0]["shots"][0]
    return stage.order(q, place, False, n, Path("/x"))


@pytest.mark.parametrize("deed,inside,how", [
    ("points straight up at the ceiling and mumbles through the nails", True, "up"), ("points straight down at the kitchen floor", True, "down"), ("points a stretched arm at the kitchen wall and mumbles", True, "wall"),
    ("points a stretched arm at the undamaged empty house next door", False, "there"), ("points past Gus at the house with the other, nodding", False, "there"), ("points straight up", True, "up"),
    ("points at the truck in the wall, then swings his finger to Gus", True, None), ("points up at the street clock with her whole arm", False, None), ("points straight up at Gus on his shoulders", True, None),
    ("points a trembling arm at the clock on the kitchen wall", True, None), ("points at the hole in the wall", True, None)])
def test_where_a_finger_goes(deed, inside, how):
    assert aimed._aims(deed, inside) == how


def test_up_at_the_ceiling_is_no_tap_on_the_chest():
    x = aimed.meant(shot("so he mumbles at the ceiling.", "points straight up at the ceiling and mumbles", "worker", [{"to": "gus"}]), {}, "kitchen")
    assert [(a["to"], a["aims_at"]) for a in x["action"]] == [("worker", "up")]
    o = played(shot("so he mumbles at the ceiling.", "points straight up at the ceiling and mumbles", "worker", [{"to": "gus"}]))
    c = next(c for c in o["cast"] if c["who"] == "worker")
    assert max(b["b"][2] for s in "LR" for _, b in c["beats"].get(s, []) if b and "b" in b) >= 1.9
    assert not any(q.get("on") == "gus" for q in o["contacts"])


def test_down_at_the_floor_nobody_strokes_it():
    x = aimed.meant(shot("and he's already mumbling at the floor.", "points straight down at the kitchen floor", "worker", [{"do": "stroke", "to": "floor"}]), {}, "kitchen")
    assert x["action"] == [] and x["points_down"] == "worker" and next(c for c in x["cast"] if c["who"] == "worker")["does"] == "point"


def test_who_lies_there_keeps_lying():
    x = shot("No, you tell the doormat,", "talks with his cheek squashed into the doormat and points back at the house", each={"gus": {"does": "trip"}})
    assert aimed.meant(x, {}, "street") is x


def test_a_blank_sheet_goes_when_he_points():
    x = aimed.meant(shot("I'm here for the empty house.", "points a stretched arm at the undamaged empty house next door", "worker", [{"to": "notice"}], each={"worker": {"holds": "notice"}}), {}, "street")
    assert next(c for c in x["cast"] if c["who"] == "worker")["holds"] is None and x["action"][0]["aims_at"] == "there"


def test_a_shrug_is_a_shrug():
    x = aimed.meant(shot("which looks like it,", "shrugs at the hole with raised shoulders and open hands", acts=[{"do": "poke", "to": "wall"}]), {}, "kitchen")
    assert x["action"] == [] and x["cast"][0]["does"] == "shrug"
    y = shot("he pokes the wall", "pokes the wall and shrugs", acts=[{"do": "poke", "to": "wall"}])
    assert aimed.meant(y, {}, "kitchen") is y                       # the hand is told


def test_what_is_on_the_head_stays_on():
    world = [{"kind": "cone", "on": "gus", "spot": "head"}]
    assert basics._has_on({"cast": cast("gus"), "world": world}, "cone") and not basics._has_on({"cast": cast("wife"), "world": world}, "cone")


def test_nobody_has_it_on_before_he_got_it():
    hat = lambda: {"cone": {"kind": "cone", "on": "gus", "spot": "head"}}      # noqa: E731
    w = hat()
    aimed.earlier(w, {"shots": [shot("I asked you, nobody lives here, right?", "", when="earlier")]})
    assert not w
    w = hat()
    aimed.earlier(w, {"shots": [shot("I put that cone on you.", "", when="earlier")]})
    assert w
    aimed.earlier(w, {"shots": [shot("And now?", "", when="now")]})
    assert w


def test_the_smoke_of_later_is_not_in_a_memory():
    left = {"street": {"things": {("smoke", "window"): {}, ("crowd", None): {}}, "lamp": False}}
    aimed.before_smoke(left, {"place": "street", "shots": [shot("I asked you.", "", when="earlier")]})
    assert list(left["street"]["things"]) == [("crowd", None)]


def test_a_builders_cone_is_a_traffic_cone():
    s = [{"place": "kitchen", "night": False, "shots": [shot("so he puts a cone on your head,", "sets a traffic cone on gus's head", "worker", [{"do": "put", "what": "cone", "to": "gus"}])]}]
    assert aimed.settled(s)[0]["shots"][0]["road_cone"]
    assert played(s[0]["shots"][0])["road_cone"]
    vet = [{"place": "kitchen", "night": False, "shots": [shot("the vet puts a cone on you,", "puts the plastic cone round his neck", "worker", [{"do": "put", "what": "cone", "to": "gus"}])]}]
    assert "road_cone" not in aimed.settled(vet)[0]["shots"][0]


TUB = {"who": None, "do": "land on", "what": "bathtub", "to": "gus", "ends": "falls"}


def test_they_come_down_into_the_basement_together():
    o = played(shot("You land in the basement,", "slams belly-down on the basement floor under the tub", acts=[TUB], people=("gus",)), "basement")
    assert o["decks"][0]["who"] == ["gus"] and "bathtub" in o["decks"][0]["things"] and o["decks"][0]["path"][0][3] > 3
    tub = next(w for w in o["objects"] if w["kind"] == "bathtub")
    assert len({tuple(p[1:]) for p in tub["events"][0]["path"]}) == 1      # it is on him all the way


def test_the_ceiling_breaks_when_it_comes_through():
    o = played(shot("and the whole upstairs comes down, and the bathtub lands right on you!", "gets knocked flat by the bathtub that drops through the ceiling", acts=[TUB]), n=3.5)
    assert 0 < o["overhead"]["t"] < 3
    assert "overhead" not in played(shot("and the bathtub lands right on you!", "gets knocked flat by the bathtub", acts=[TUB]), n=3.5)


def test_out_from_under_it_and_free():
    rows = [shot("The bathtub lands on you!", "gets knocked flat", acts=[TUB], people=("gus",)), shot("You wriggle out from under the tub,", "crawls out from under the tub on his elbows", people=("gus",)), shot("and look around.", "looks around", people=("gus",))]
    a, b, c = stage.carry([{"place": "basement", "night": False, "shots": rows}])[0]["shots"]
    assert b["action"][0]["slides"] and not c["action"]
    o = stage.order(b, "basement", False, 1.6, Path("/x"))
    assert o["decks"][0]["who"] == ["gus"] and o["decks"][0]["path"][-1][2] < -1.2
    assert not aimed.gets_out({"say": "You can't wriggle out from under it"})


def test_up_the_stairs():
    o = played(shot("run up the basement stairs and onto the lawn,", "runs up the basement stairs with pumping arms", people=("gus",), each={"gus": {"does": "run", "spot": "stairs"}}), "basement")
    c = o["cast"][0]
    assert c["does"] == "run" and c["shift"][-1][3] > 1.2 and c["at"][0] > 2


def test_only_who_it_is_about_falls_through_the_floor():
    fall = {"who": None, "do": "fall through", "to": "floor"}
    o = played(shot("and the floor falls out!", "drops through the breaking floor, arms flung up", acts=[fall]))
    assert o["decks"][0]["who"] == ["gus"]
    both = played(shot("and the floor falls out!", "both drop through the breaking floor", acts=[fall]))
    assert sorted(both["decks"][0]["who"]) == ["gus", "worker"]


def test_a_nod_is_seen():
    o = played(shot("You nod,", "nods hard", people=("gus", "worker", "wife"), each={"gus": {"does": "nod"}}))
    assert o["camera"]["shot"] == "medium" and o["camera"]["on"] == "gus"
    rows = [shot("The bathtub lands on you!", "gets knocked flat", acts=[TUB], people=("gus",)), shot("New floors, lovely, you nod,", "nods from under the tub", people=("gus",), each={"gus": {"does": "nod"}})]
    x = stage.carry([{"place": "kitchen", "night": False, "shots": rows}])[0]["shots"][1]
    o = stage.order(x, "kitchen", False, 1.6, Path("/x"))
    heads = [p[2] for _, p in o["cast"][0]["beats"]["look"] if isinstance(p, list)]
    assert min(heads) < 0 < max(heads) and o["camera"]["back"] < 2


def test_wriggling_free_counts():
    assert lasting.LIFTED.search("You wriggle out from under the tub,") and gestures.aimed is aimed and action.BURIES


@pytest.mark.parametrize("told,shut", [("eyes shut for the big reveal,", True), ("with his eyes squeezed shut and his back to the house", True), ("closes his eyes and smiles", True),
                                       ("darts his eyes around the room, then locks them on the closed front door", False), ("rubs his eyes at the closed shop", False)])
def test_eyes_shut(told, shut):
    x = aimed.meant(shot("", told, acts=[{"do": "drink", "what": "glass"}]), {}, "kitchen")
    assert bool(x.get("eyes_shut")) is shut


def test_a_shrug_with_a_hammer_in_the_hand():
    rows = [shot("You grab the hammer,", "picks up the hammer", acts=[{"do": "pick up", "what": "hammer"}], people=("gus",)), shot("but new kitchens always do.", "shrugs with open hands", people=("gus",), each={"gus": {"does": "shrug", "holds": "hammer"}})]
    x = stage.carry([{"place": "kitchen", "night": False, "shots": rows}])[0]["shots"][1]
    b = stage.order(x, "kitchen", False, 1.6, Path("/x"))["cast"][0]["beats"]
    assert max(p["b"][0] for _, p in b["L"]) > .55 and min(p["b"][0] for _, p in b["R"]) < -.55
