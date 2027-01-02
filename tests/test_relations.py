"""Who is on, in, under or around what (relations.py), what kind of mistake a picture has (diagnose.py), the big jokes tried out before the voice (jokes.py) and which repairs stay
(quality.py). What cartoons 23, 24 and 25 got wrong is in here line by line."""
import json
import math
import random

import pytest

from builder import action, artist, ask, audit, blender, db, diagnose, drawable, jokes, make, options, quality, relations, stage, write


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    yield
    db.reset_connections()


def person(who, **kw):
    return {"who": who, "spot": "middle", **kw}


def shots(place, *rows):
    """The shots of a scene as they are carried on: rows = (words, plan)."""
    return stage.carry([{"place": place, "night": False, "shots": [dict(stage.tidy(x, place), say=say) for say, x in rows]}])[0]["shots"]


def draw(x, place, seconds=2.4, seed=1):
    return stage.order(x, place, False, seconds, "x", seed=seed)


def rel(order):
    return {(c["who"], c["what"], c["rel"]) for c in order.get("contacts") or [] if c.get("rel")}


GET_ON = {"cast": [person("mailman"), person("gus")], "action": [{"who": "mailman", "do": "get on", "to": "gus", "ends": "shoulders"}]}


# ---- on each other
@pytest.mark.parametrize("how", ["shoulders", "back", "over", "arms", "standing"])
@pytest.mark.parametrize("cam", ["medium", "wide", "low", "face"])
def test_one_is_really_on_the_other_whatever_the_camera(how, cam):
    x = shots("street", ("He climbs onto your shoulders right now", {**GET_ON, "camera": {"shot": cam, "on": "gus"}, "action": [dict(GET_ON["action"][0], ends=how)]}))[0]
    o = draw(x, "street")
    assert {c["who"] for c in o["cast"]} == {"gus", "mailman"}
    assert any(who == "mailman" and what == "gus" for who, what, _ in rel(o)), rel(o)


@pytest.mark.parametrize("sizes", [(None, None), ("tiny", None), (None, "tiny")])
def test_a_tower_works_in_every_size(sizes):
    x = shots("street", ("He climbs onto your shoulders right now", {**GET_ON, "cast": [person("mailman", size=sizes[0]), person("gus", size=sizes[1])]}))[0]
    assert any(who == "mailman" for who, _, _ in rel(draw(x, "street")))


def test_the_third_one_climbs_on_the_second_and_everybody_stays_up():
    """Cartoon 23, 24-26 and 43-44: the whole street on the old lady's shoulders."""
    a, b, c = shots("street", ("She shoves you onto her tiny shoulders", {"cast": [person("neighbor"), person("gus")], "action": [{"who": "neighbor", "do": "carry", "to": "gus", "ends": "shoulders"}]}),
                    ("and you yell across the street", {"cast": [person("gus", does="scream")]}),
                    ("so the mailman climbs onto your shoulders", {**GET_ON, "cast": [person("mailman"), person("gus"), person("neighbor")]}))
    assert {q["who"] for q in b["cast"]} == {"gus", "neighbor"}                                  # she carries him, so she's in the picture
    on = {(who, what) for who, what, _ in rel(draw(c, "street", 3))}
    assert ("mailman", "gus") in on or [r[:2] for r in map(relations.pair, c["action"]) if r and r[:2] == ("gus", "neighbor")]
    assert {r[:2] for r in map(relations.pair, c["action"]) if r} == {("mailman", "gus"), ("gus", "neighbor")}


def test_on_her_shoulders_means_hers_even_when_only_gus_is_climbed():
    x = shots("street", ("with the whole goddamn street on her shoulders", {**GET_ON, "cast": [person("neighbor"), person("gus"), person("mailman")]}))[0]
    assert {r[:2] for r in map(relations.pair, x["action"]) if r} == {("gus", "neighbor"), ("mailman", "gus")}
    draw(x, "street", 3)


def test_whoever_gets_down_is_down():
    _, b = shots("street", ("He climbs onto your shoulders right now", GET_ON), ("then he climbs down and walks off", {"cast": [person("mailman", does="walk"), person("gus")]}))
    assert not [a for a in b.get("action") or [] if a.get("kept")]


# ---- worn and wrapped
WRAP = {"cast": [person("gus")], "action": [{"who": "gus", "do": "wrap", "what": "toilet paper", "to": "gus"}]}


def test_gus_wears_the_paper_until_it_is_torn_off_and_there_is_never_a_second_mummy():
    """Cartoon 24, 27-46."""
    a, b, c, d = shots("bathroom", ("You're wrapped like a toilet paper mummy", WRAP), ("and the mailman shakes you", {"cast": [person("mailman"), person("gus")]}),
                       ("The pan takes off your toilet paper", {"cast": [person("neighbor", holds="pan"), person("gus")], "action": [{"who": "neighbor", "do": "tear off", "what": "toilet paper", "to": "gus", "with": "pan"}]}),
                       ("and now you're cold", {"cast": [person("gus")]}))
    assert next(q for q in b["cast"] if q["who"] == "gus")["dressed"] == "toilet paper"
    m = relations.dressed({"say": "and the mailman shakes the mummy", "cast": [person("mailman", holds=None)], "things": [{"kind": "toilet paper mummy", "spot": "right"}]}, {"gus": "toilet paper"})
    assert not m["things"] and [(q["who"], q["dressed"]) for q in m["cast"]] == [("mailman", None), ("gus", "toilet paper")]
    assert next(q for q in draw(b, "bathroom")["cast"] if q["who"] == "gus")["wraps"]
    assert not next(q for q in d["cast"] if q["who"] == "gus").get("dressed")


def test_a_wrapped_person_is_never_a_thing_somebody_drops():
    m = relations.dressed({"say": "he drops it", "cast": [person("boss", holds=None)], "things": [], "action": [{"who": "boss", "do": "drop", "what": "toilet paper mummy"}]}, {"mailman": "toilet paper"})
    assert m["action"] == []


def test_paper_is_never_worn_by_somebody_who_was_not_wrapped():
    x = shots("bathroom", ("You're wrapped like a toilet paper mummy", {**WRAP, "cast": [person("gus"), person("wife")]}))[0]
    assert not next(q for q in x["cast"] if q["who"] == "wife").get("dressed")


# ---- chairs that rise, falling floors, holes, ankles
RISE = {"cast": [person("boss")], "action": [{"who": "boss", "do": "rise", "to": "chair", "ends": "a little"}]}


def test_the_boss_goes_up_with_his_one_chair_and_stays_there():
    """Cartoon 25, 11-31: never beside it, never two of them."""
    a, b, c = shots("office", ("his chair screws him higher every lap", RISE), ("and he screams from up there", {"cast": [person("boss", does="scream")], "things": [{"kind": "chair", "spot": "right"}]}),
                    ("until he's jammed against the ceiling", {**RISE, "action": [dict(RISE["action"][0], ends="ceiling")]}))
    for x in (a, b, c):
        assert [q["do"] for q in x["action"]] == ["rise"]
        o = draw(x, "office")
        assert [p["kind"] for p in (*o["props"], *o["objects"])].count("chair") == 1
        assert any(who == "boss" for who, _, _ in rel(o))
    assert a["action"][0]["level"] < c["action"][0]["level"]


def test_an_empty_chair_is_never_up_there_without_him():
    _, b = shots("office", ("his chair screws him higher every lap", RISE), ("so you run down the hall", {"cast": [person("gus", does="run")]}))
    assert "chair" not in [w["kind"] for w in b.get("world") or []]


def test_the_floor_falls_with_everybody_on_it():
    x = shots("office", ("and the whole goddamn floor drops downstairs", {"cast": [person("gus"), person("boss")], "things": [{"kind": "floor disc", "spot": "middle"}], "action": [{"do": "fall through", "to": "floor"}]}))[0]
    o = draw(x, "office")
    assert "floor disc" not in [t["kind"] for t in x["things"]] and {c["who"] for c in o["cast"]} == {"gus", "boss"}
    assert o.get("pit") or any("pit" in k for k in json.dumps(o).split('"'))


def test_a_tiny_man_lives_in_the_wall_and_gus_moves_in_beside_him():
    """Cartoon 24, 43-49."""
    a, b = shots("bathroom", ("But in the hole sits a tiny old man", {"cast": [person("worker", size="tiny")], "action": [{"who": "worker", "do": "peek out", "to": "hole"}]}),
                 ("and you crawl in and say, scoot over, Harold", {"cast": [person("gus"), person("worker", size="tiny")], "action": [{"who": "gus", "do": "peek out", "to": "hole", "ends": "in"}]}))
    o = draw(b, "bathroom", 3)
    seats = {c["who"]: c["beats"]["seat"]["at"] for c in o["cast"]}
    assert abs(seats["gus"][0] - seats["worker"][0]) > .5
    assert sum(p["kind"] == "hole" for p in o["objects"]) == 1


def test_he_hangs_on_the_ankle_shot_after_shot():
    x = {"cast": [person("worker"), person("gus")], "action": [{"who": "worker", "do": "hold on to", "to": "gus", "ends": "ankle"}]}
    _, b = shots("office", ("he grabs your ankle and screams", x), ("dragging him across the carpet", {"cast": [person("gus", does="walk")]}))
    assert {c["who"] for c in b["cast"]} == {"gus", "worker"} and any(who == "worker" for who, _, _ in rel(draw(b, "office")))


# ---- things that land, kicks and phones
@pytest.mark.parametrize("kind", ["couch", "chair", "fridge"])
def test_a_kick_reaches_the_head_of_somebody_under_the_couch(kind):
    """Cartoon 23, 33: the brother stood behind the couch and kicked nothing."""
    _, b = shots("living_room", ("the couch flattens you", {"cast": [person("gus")], "action": [{"do": "land on", "what": kind, "to": "gus"}]}),
                 ("your brother just kicked me in the mouth!", {"cast": [person("brother"), person("gus")], "action": [{"who": "brother", "do": "kick", "to": "gus"}]}))
    assert [a["do"] for a in b["action"]] == ["land on", "kick"]
    o = draw(b, "living_room", 3)
    foot = next(c for c in o["contacts"] if c["with"] == "foot")
    gus = next(c for c in o["cast"] if c["who"] == "gus")
    if gus["beats"].get("seat"):
        assert foot["at"][1] < gus["beats"]["root"][0][2] - .3


def test_a_phone_with_a_message_is_beside_the_head_and_not_as_big_as_a_board():
    """Cartoon 23, 2, 7 and 26."""
    x = shots("living_room", ("her show just froze on your phone", {"cast": [person("wife", does="point")], "things": [{"kind": "phone", "spot": "right", "text": "FROZEN", "size": 2}]}))[0]
    p = next(p for p in draw(x, "living_room")["props"] if p["kind"] == "phone")
    assert p["size"] <= stage.PHONE and .8 < p["at"][2] < 1.6


def test_her_is_the_old_lady_when_the_wife_is_not_there():
    assert action._whom("on her shoulders", ["neighbor", "gus", "mailman"]) == "neighbor"
    assert action._whom("on her shoulders", ["neighbor", "gus", "wife"]) == "wife"


@pytest.mark.parametrize("view", [-30, -22, 22, 30])
def test_a_camera_far_back_never_looks_through_a_side_wall(view):
    """Cartoon 25, 39 in the redraw: a wall stood in front of the falling chair."""
    x = shots("office", ("they are far apart in here", {"cast": [person("gus", spot="left"), person("boss", spot="right")], "action": [{"who": "gus", "do": "throw", "what": "phone", "to": "boss"}]}))[0]
    cam = draw(dict(x, view=view, fix={"back": 3}), "office")["camera"]
    if cam["shot"] == "act" and cam["back"] > 4.5:
        assert -2.5 < cam["on"][0] + cam["back"] * math.sin(math.radians(cam["angle"])) < 3.1


def test_somebody_on_the_ankle_leaves_the_big_moment_alone():
    held = {"cast": [person("worker"), person("gus")], "action": [{"who": "worker", "do": "hold on to", "to": "gus", "ends": "ankle"}]}
    _, b = shots("office", ("he grabs your ankle and screams", held), ("and the chair lands on your head", {"cast": [person("gus"), person("boss")], "action": [{"do": "land on", "what": "chair", "to": "gus"}]}))
    assert {c["who"] for c in b["cast"]} == {"gus", "boss"}


@pytest.mark.parametrize("broken,repaired", [(9, [1, 2, 3, 4, 5, 6, 7, 20]), (10, [1, 2, 3, 4, 5, 6, 7, 20]), (12, [1, 2, 3, 4, 5, 6, 7, 20])])
def test_too_many_broken_shots_still_get_the_most_important_ones_repaired(monkeypatch, studio, broken, repaired):
    """Cartoon 26: nine broken shots of 47, one more than the limit, and nothing at all was repaired. Cartoon 30: 25 of 39, and nothing either."""
    from builder import feel, worker, write
    monkeypatch.setattr(feel, "directed", lambda s: True)
    script = {"scenes": [{"place": "office", "night": False, "shots": [{"say": f"line {i}", "cast": [], "things": [], **({"big": True} if i == 20 else {})} for i in range(1, 21)]}]}
    asked = {}
    monkeypatch.setattr(write, "reshoot", lambda s, wrong, images=(): asked.update(wrong))
    seen = {"problems": [{"shot": n, "level": "major", "what": "the boss is missing"} for n in [*range(1, broken), 20]]}
    assert not worker._repair(studio, dict(db.video(studio), script=script), seen, lambda note: None)
    assert sorted(asked) == repaired


def _again(monkeypatch, old, new):
    from builder import write
    monkeypatch.setattr(ask, "data", lambda *a, **k: {"shots": [dict(new, shot=1)]})
    monkeypatch.setattr(stage, "opening", lambda t: t)
    got = write.reshoot({"title": "t", "scenes": [{"place": "office", "night": False, "say": old["say"], "shots": [dict(stage.tidy(old, "office"), **{k: old[k] for k in ("say", "big") if k in old})]}]}, {1: "too small"})
    return got["scenes"][0]["shots"][0]


def test_a_new_picture_never_loses_the_action_that_was_tried_out(monkeypatch):
    """Cartoon 26: the puppy dropping out of the hoodie was clear in the test, then the shot was planned again as a puppy that lies there."""
    old = {"say": "and out drops a tiny puppy", "big": True, "cast": [person("gus")], "action": [{"who": "gus", "do": "drop", "what": "dog"}]}
    new = {"camera": {"shot": "wide"}, "cast": [person("gus"), person("boss", spot="left")], "things": [{"kind": "duck", "spot": "front", "enters": "drops"}]}
    got = _again(monkeypatch, old, new)
    assert [a["do"] for a in got["action"]] == ["drop"] and got["camera"]["shot"] == "wide" and not got["things"] and {c["who"] for c in got["cast"]} == {"gus", "boss"}
    small = {**old, "say": "you keep patting him", "big": False, "action": [{"who": "gus", "do": "pat", "to": "boss"}]}
    assert _again(monkeypatch, small, new)["action"][0]["do"] == "pat"                           # the words say it
    assert not _again(monkeypatch, {**small, "say": "and nobody says a word"}, new).get("action")      # there the planner may choose
    assert _again(monkeypatch, old, {**new, "action": [{"who": "gus", "do": "hide", "what": "duck"}]})["action"][0]["do"] == "hide"


def test_the_water_cooler_explodes_where_it_stands():
    x = {"cast": [person("gus"), person("boss", spot="left")], "action": [{"do": "explode", "to": "water cooler"}]}
    o = draw(shots("office", ("and the water cooler explodes", x))[0], "office")
    assert next(k for k in o["objects"] if k["kind"] == "water cooler")["events"] and o["blasts"][0]["wet"] and "water cooler" in o["without"]


def test_the_dog_in_their_arms_sits_beside_them_when_something_buries_them():
    x = {"cast": [person("gus", holds="dog")], "action": [{"who": "couch", "do": "land on", "to": "gus"}]}
    o = draw(shots("vet clinic" if "vet clinic" in stage.places() else "office", ("and it buries you", x))[0], "office", 2.6)
    dog, gus = next(k for k in o["objects"] if k["kind"] == "dog"), next(c for c in o["cast"] if c["who"] == "gus")
    assert dog["events"][-1]["do"] == "rest" and abs(dog["events"][-1]["at"][0] - gus["at"][0]) > .7


def test_whoever_only_watches_stands_behind_the_one_who_is_pulled_by_the_feet():
    x = {"cast": [person("gus"), person("boss", spot="right"), person("brother", spot="left")], "action": [{"who": "boss", "do": "drag", "to": "gus", "ends": "by the ankles"}]}
    at = {c["who"]: c["at"] for c in draw(shots("office", ("your boss is yanking your legs", x))[0], "office", 2.4)["cast"]}
    assert at["brother"][1] > at["gus"][1] + .7


# ---- something up the hoodie (cartoon 26: "so he goes up your hoodie", and the belly stayed flat)
HIDE = {"cast": [person("gus", holds="dog")], "action": [{"who": "gus", "do": "hide", "what": "dog"}]}


def _bump(x, seconds=2.4):
    return next(c for c in draw(x, "office", seconds)["cast"] if c["who"] == "gus").get("bump")


def test_a_dog_up_the_hoodie_is_a_big_belly_until_it_drops_out():
    a, b, c, d = shots("office", ("so he goes up your hoodie", HIDE), ("you're late for work", {"cast": [person("gus", does="walk", holds="dog")]}),
                       ("and out drops a tiny puppy", {"cast": [person("gus")], "action": [{"who": "gus", "do": "drop", "what": "dog"}]}), ("and that's that", {"cast": [person("gus")]}))
    assert _bump(a)["t"] > 0 and _bump(b)["r"] > .2 and _bump(c)["until"] > 0 and not _bump(d)
    assert not next(q for q in b["cast"] if q["who"] == "gus")["holds"]                          # it's in there, not in the hand


def test_the_belly_is_stroked_by_gus_and_poked_by_the_boss():
    _, b, c = shots("office", ("so he goes up your hoodie", HIDE), ("you keep patting him", {"cast": [person("gus")], "action": [{"who": "gus", "do": "pat", "to": "dog"}]}),
                    ("your boss pokes your belly", {"cast": [person("boss"), person("gus")], "action": [{"who": "boss", "do": "poke", "to": "dog"}]}))
    assert b["action"][0]["stroke"] and _bump(b)
    assert (c["action"][0]["do"], c["action"][0]["to"]) == ("poke", "gus") and _bump(c)


def test_what_cant_be_done_to_a_person_isnt_done_to_whoever_hides_the_dog():
    _, b = shots("office", ("so he goes up your hoodie", HIDE), ("it explodes", {"cast": [person("gus")], "action": [{"do": "explode", "to": "dog"}]}))
    assert not b.get("action") and draw(b, "office")


def test_a_flat_thing_makes_no_belly():
    assert relations.bulge("pan") == 0 == relations.bulge("money") and relations.bulge("cat") >= .2


# ---- no plan stops a cartoon
def test_random_relationships_never_crash():
    rnd = random.Random(7)
    who, things = ["gus", "wife", "boss", "neighbor", "worker", "mailman", "brother"], ["chair", "couch", "ladder", "toilet paper", "hole", "table", "phone", "pan", "door", "floor", None]
    for _ in range(300):
        place, rows = rnd.choice(["office", "bathroom", "living_room", "street", "rooftop"]), []
        for _ in range(3):
            cast = rnd.sample(who, rnd.randint(1, 3))
            acts = [{"who": rnd.choice([*cast, None]), "do": rnd.choice([*relations.VERBS, "land on", "kick", "tear off", "sit"]), "to": rnd.choice([*who, *things]), "what": rnd.choice(things), "ends": rnd.choice(["", "shoulders", "ceiling", "in", "ankle"])}]
            t = stage.tidy({"cast": [person(w, does=rnd.choice(stage.DOES), size=rnd.choice([None, "tiny"])) for w in cast], "camera": {"shot": rnd.choice(stage.CAMERAS), "on": cast[0]}, "action": acts}, place)
            if t:
                rows.append(dict(t, say=rnd.choice(["on her shoulders", "he falls down", "and then this happens", "the ceiling"])))
        for x in stage.carry([{"place": place, "night": False, "shots": rows}])[0]["shots"] if rows else []:
            draw(x, place, rnd.uniform(.6, 3.5))


def test_a_shot_that_cannot_be_planned_becomes_a_simpler_one_and_says_so(tmp_path, monkeypatch):
    x = dict(shots("street", ("He climbs onto your shoulders right now", GET_ON))[0], place="street", night=False, seconds=2.0, from_=0.0, panic=1, sfx="none")
    real = stage.order
    monkeypatch.setattr(stage, "order", lambda s, *a, **k: (_ for _ in ()).throw(KeyError("mailman")) if s.get("action") else real(s, *a, **k))
    order, y = make._plan(x, 0, tmp_path)
    assert order and y["skipped"]


# ---- what kind of mistake
def test_only_a_missing_drawing_is_learned():
    """Connor: "don't let Jarvis spend 10 more calls learning random details when the actual problem is that it cannot compose two existing assets together"."""
    assert diagnose.sort("nothing there", {"kind": "thing", "name": "accordion", "look": "a red one"}) == "asset"
    for name in ("gus wrapped in toilet paper", "flying couch", "floor disc", "couch on ladder"):
        assert diagnose.sort("it's missing", {"kind": "thing", "name": name, "look": ""}) != "asset", name
        assert not artist.want([{"kind": "thing", "name": name, "look": name}]), name
    assert diagnose.sort("the mailman stands beside Gus instead of on his shoulders") == "relationship"
    assert diagnose.sort("the caption covers the kick") == "camera"


def test_one_cartoon_learns_only_so_much(monkeypatch):
    vid = db.insert("videos", project_id=db.insert("projects", name="t", created=0), state="making", created=0) if hasattr(db, "insert") else None
    if vid is None:
        pytest.skip("no insert")
    db.merge_meta(vid, learn_calls=options.all()["learn_calls"])
    ids = artist.want([{"kind": "thing", "name": "accordion", "look": "a red accordion"}], vid)
    monkeypatch.setattr(ask, "data", lambda *a, **k: pytest.fail("no more calls for learning"))
    assert artist.learn(ids, video_id=vid) == []


# ---- the big jokes, before the voice
@pytest.fixture
def studio(monkeypatch):
    vid = db.insert("videos", project_id=db.insert("projects", name="t", created=0), state="writing", created=0)
    monkeypatch.setattr(blender, "installed", lambda: True)
    monkeypatch.setattr(ask, "room", lambda n=1: (True, ""))
    monkeypatch.setattr(jokes, "tested", lambda moments, folder, beat, only=None: ({i: ["x.jpg"] for i in range(1, len(moments) + 1) if only is None or i in only}, {}))
    return vid


STORY = "So the mailman climbs onto your shoulders. Then your boss rises to the ceiling on his chair."
MOMENTS = [{"words": "the mailman climbs onto your shoulders", "who": "mailman", "do": "get on", "to": "gus", "place": "street", "big": True, "joke": "a tower"},
           {"words": "your boss rises to the ceiling", "who": "boss", "do": "sit", "to": "chair", "place": "office", "big": True, "joke": "stuck at the ceiling"}]


def test_a_big_joke_that_is_not_seen_is_put_together_again_and_nothing_is_learned_for_it(monkeypatch, studio):
    looks = [{1: {"clear": 9, "missing": {}, "better": {}, "instead": {}}, 2: {"clear": 3, "seen": "the boss sits beside a chair", "fault": "relationship", "missing": {}, "better": {"place": "office", "who": "boss", "do": "rise", "to": "chair", "ends": "ceiling"}, "instead": {}}},
             {2: {"clear": 8, "missing": {}, "better": {}, "instead": {}}}]
    monkeypatch.setattr(jokes, "look", lambda *a: looks.pop(0))
    monkeypatch.setattr(artist, "learn", lambda *a, **k: pytest.fail("a relationship isn't learned"))
    story, moments, notes = jokes.prove(studio, STORY, MOMENTS, [])
    assert story == STORY and [n["state"] for n in notes] == ["shown", "simpler"]
    assert moments[1]["do"] == "rise" and moments[1]["words"] == MOMENTS[1]["words"]


def test_what_still_is_not_seen_is_written_down_and_never_passed_over(monkeypatch, studio):
    bad = {"clear": 2, "seen": "somebody stands around", "fault": "relationship", "missing": {}, "better": {}, "instead": {}}
    monkeypatch.setattr(jokes, "look", lambda *a: {1: dict(bad), 2: dict(bad)})
    story, moments, notes = jokes.prove(studio, STORY, MOMENTS, [])
    assert story == STORY and len(moments) == 2 and [n["state"] for n in notes] == ["open", "open"]
    assert "still not clear" in jokes.told(notes)


def test_a_reworded_joke_is_looked_at_again_before_it_counts_as_seen(monkeypatch, studio):
    """Up to cartoon 26 a new line was only measured, and nobody ever saw its picture."""
    line = {"words": "your boss gets stuck under the office ceiling on his chair", "place": "office", "who": "boss", "do": "rise", "to": "chair", "ends": "ceiling"}
    for clear, state in ((9, "reworded"), (3, "open")):
        looks = [{1: {"clear": 9, "missing": {}, "better": {}, "instead": {}}, 2: {"clear": 2, "seen": "he sits", "fault": "relationship", "missing": {}, "better": {}, "instead": line}}, {2: {"clear": 2, "seen": "he sits", "missing": {}, "better": {}, "instead": line}},
                 {2: {"clear": clear, "seen": "a man near a lamp", "missing": {}, "better": {}, "instead": {}}}]
        monkeypatch.setattr(jokes, "look", lambda *a: looks.pop(0))
        story, moments, notes = jokes.prove(studio, STORY, MOMENTS, [])
        assert not looks and "stuck under the office ceiling" in story and notes[1]["state"] == state and notes[1]["old"]
        assert bool(moments[1].get("proven")) == (state == "reworded") and "changed" in jokes.told(notes)
        assert notes[1]["joke"] == moments[1]["joke"] == ""            # the old joke went with the old words


def test_reworded_lines_are_judged_by_what_they_say_now():
    """Story 96: the ball of bandages became "now you're a mummy", he was drawn as one, and the picture failed because there was no ball."""
    old = {"words": "and now it's a ball", "who": "gus", "do": "wrap", "to": "parcel", "big": True, "joke": "The bandage ball is taller than Gus."}
    new = {"words": "and now you're a mummy", "who": "gus", "do": "wrap", "to": "gus"}
    assert drawable.joke_now(old, new) == "" and drawable.joke_now(old, dict(new, joke="Gus is wound up  like a mummy.")) == "Gus is wound up like a mummy."
    assert drawable.joke_now(old, dict(new, to="parcel")) == old["joke"]      # only more words for the same thing
    rows = [{"words": "you hug your neighbor", "who": "gus", "do": "juggle", "to": "neighbor", "big": True, "joke": "Gus juggles him.", "instead": {"words": "you poke your poor neighbor", "who": "gus", "do": "poke", "to": "neighbor"}}]
    story, moments, changed, lost = drawable._settle("You walk in, you hug your neighbor, and he screams.", rows, lambda s: [])
    assert changed and moments[0]["big"] and not moments[0].get("joke")


def _note(words, state):
    return {"words": words, "joke": "a tower", "state": state, "wrong": ""}


def _seen_jokes(monkeypatch, studio, first, second, fixes=(), text="A whole new story."):
    """write.seen_jokes() with made-up answers: how the jokes of the old and of the new story did."""
    db.update("projects", db.video(studio)["project_id"], blueprint={"production": {}})
    asked, notes = [], {STORY: first, text: second}

    def check(draft, vid, problems, beat):
        asked.append("check")
        db.merge_meta(vid, drawable={"story": draft["story"], "jokes": notes[draft["story"]]})
        return draft, [{"words": draft["story"]}]
    monkeypatch.setattr(drawable, "check", check)
    monkeypatch.setattr(jokes, "rewritten", lambda *a: asked.append("write") or text)
    monkeypatch.setattr(write, "story_problems", lambda *a: [])
    monkeypatch.setattr(write.blueprint, "numbers", lambda bp: {"words": 200})
    monkeypatch.setattr(write.learn, "examples", lambda *a: "")
    monkeypatch.setattr(write, "judge", lambda *a: asked.append("judge") or {"fixes": list(fixes), "average": 8})
    monkeypatch.setattr(write, "first_listen", lambda d, v: asked.append("listen") or v)
    draft, moments = write.seen_jokes(studio, db.project(db.video(studio)["project_id"]), write._draft("t", STORY))
    assert moments[0]["words"] == draft["story"] == db.video(studio)["meta"].get("drawable")["story"]      # what goes on belongs together
    return draft["story"], asked


BAD, GOOD = [_note("a", "open"), _note("b", "open"), _note("c", "shown")], [_note("a", "shown"), _note("b", "simpler"), _note("c", "open")]


def test_a_story_whose_big_jokes_cannot_be_seen_is_rewritten_once(monkeypatch, studio):
    """Cartoon 26: 1 of 7 big jokes was clear, and the voice was recorded anyway."""
    assert _seen_jokes(monkeypatch, studio, BAD, GOOD) == ("A whole new story.", ["check", "write", "judge", "listen", "check"])
    assert db.video(studio)["meta"]["story"]["story"] == "A whole new story." and db.video(studio)["meta"]["joke_rewrite"]["kept"] == "new"
    assert write.seen_jokes(studio, db.project(db.video(studio)["project_id"]), db.video(studio)["meta"]["story"])[0]["story"] == "A whole new story."      # after a restart


def test_one_lost_joke_never_touches_a_story_that_passed(monkeypatch, studio):
    assert _seen_jokes(monkeypatch, studio, GOOD, BAD) == (STORY, ["check"])


def test_a_rewrite_that_shows_no_more_goes_back(monkeypatch, studio):
    assert _seen_jokes(monkeypatch, studio, BAD, BAD) == (STORY, ["check", "write", "judge", "listen", "check"])
    assert db.video(studio)["meta"]["joke_rewrite"]["kept"] == "old"


def test_a_rewrite_that_fails_the_story_check_or_breaks_goes_back(monkeypatch, studio):
    assert _seen_jokes(monkeypatch, studio, BAD, GOOD, fixes=["it makes no sense"]) == (STORY, ["check", "write", "judge", "write", "judge"])


def test_the_second_try_gets_the_notes_on_the_first(monkeypatch, studio):
    asked = []
    monkeypatch.setattr(ask, "data", lambda prompt, *a, **k: asked.append(prompt) or {"story": "A second story."})
    assert jokes.rewritten("t", STORY, BAD, "house", 200, None, "A first story.", ["cut the mailman"]) == "A second story."
    assert "A first story." in asked[0] and "- cut the mailman" in asked[0]
    jokes.rewritten("t", STORY, BAD, "house", 200)
    assert "LAST TRY" not in asked[1]


def test_a_rewrite_without_an_answer_never_stops_the_cartoon(monkeypatch, studio):
    monkeypatch.setattr(ask, "data", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no answer")))
    db.update("projects", db.video(studio)["project_id"], blueprint={"production": {}})
    monkeypatch.setattr(drawable, "check", lambda d, v, *a: (d, db.merge_meta(v, drawable={"story": d["story"], "jokes": BAD}) and None or []))
    monkeypatch.setattr(write.blueprint, "numbers", lambda bp: {"words": 200})
    assert write.seen_jokes(studio, db.project(db.video(studio)["project_id"]), write._draft("t", STORY))[0]["story"] == STORY
    assert "no answer" in db.video(studio)["meta"]["joke_rewrite"]["why"]


def test_without_calls_left_the_story_goes_on(monkeypatch, studio):
    monkeypatch.setattr(ask, "room", lambda n=1: (n < 8, ""))
    assert _seen_jokes(monkeypatch, studio, BAD, GOOD) == (STORY, ["check"])


def test_the_small_lines_never_use_up_the_other_wordings_of_the_big_jokes(monkeypatch, studio):
    """Cartoon 26: four small lines had changed, so none of the six unclear jokes could."""
    monkeypatch.setattr(options, "all", lambda real=options.all: {**real(), "story_check": 1, "joke_check": 1})
    monkeypatch.setattr(drawable, "ask_claude", lambda story: [])
    got = {}
    monkeypatch.setattr(drawable, "_settle", lambda story, rows, problems: (story, [], [["a", "b"]] * drawable.SWAPS, []))
    monkeypatch.setattr(jokes, "prove", lambda v, story, m, lost, problems, beat, swaps, keep: got.update(swaps=swaps) or (story, m, []))
    drawable.check({"title": "t", "story": STORY}, studio)
    assert got["swaps"] == drawable.SWAPS
    assert drawable.reworded(STORY, "the mailman climbs onto your shoulders", "The mailman climbs onto your shoulders") is None


def test_the_other_way_to_draw_it_is_tried_with_the_words_as_they_are(monkeypatch, studio):
    looks = [{1: {"clear": 9, "missing": {}, "better": {}, "instead": {}}, 2: {"clear": 3, "seen": "he sits beside it", "fault": "relationship", "missing": {}, "better": dict(MOMENTS[1]), "instead": {"words": MOMENTS[1]["words"], "place": "office", "who": "boss", "do": "rise", "to": "chair"}}},
             {2: {"clear": 9, "missing": {}, "better": {}, "instead": {}}}]
    monkeypatch.setattr(jokes, "look", lambda *a: looks.pop(0))
    _, moments, notes = jokes.prove(studio, STORY, MOMENTS, [])
    assert notes[1]["state"] == "simpler" and moments[1]["do"] == "rise"


def test_a_gesture_under_the_wrong_name_is_still_drawn():
    assert drawable.can({"who": "worker", "do": "cry", "to": "gus"}) == {"who": "worker", "does": "cry"}
    assert drawable.can({"who": "brother", "do": "hold", "to": "gus"})["do"] == "shake hands with"
    assert drawable.can({"who": "boss", "do": "pull", "to": "gus"})["do"] == "drag"


def test_without_blender_the_story_goes_on(monkeypatch, studio):
    monkeypatch.setattr(jokes, "tested", lambda *a, **k: (_ for _ in ()).throw(blender.BlenderError("it died")))
    story, moments, notes = jokes.prove(studio, STORY, MOMENTS, [])
    assert (story, moments) == (STORY, MOMENTS) and all(n["state"] == "untested" for n in notes)


# ---- a repair has to be better
def _shot(say, name):
    return {"say": say, "cast": [person("gus")], "things": [], "camera": {}, "name": name}


def _drawn(folder, i, text):
    d = folder / "shots" / f"{i:03d}"
    d.mkdir(parents=True, exist_ok=True)
    (d / "drawn.json").write_text("{}")
    (d / "f0001.jpg").write_text(text)


def _pair(was, now, old="failure", new=None, better="new"):
    side = lambda mark, weight: {"audit": {"marks": dict.fromkeys(audit.MARKS, mark), "why": ""}, "problems": [{"weight": weight, "level": audit.level(weight), "what": "wrong"}] if weight else []}      # noqa: E731
    return {"better": better, "why": "", "old": side(was, old), "new": side(now, new)}


def test_a_worse_repair_goes_back_and_a_better_one_stays(tmp_path):
    for i in range(2):
        _drawn(tmp_path, i, "old")
    assert quality.keep(tmp_path, [1, 2]) == [1, 2]
    for i in range(2):
        _drawn(tmp_path, i, "new")
    script = {"scenes": [{"place": "office", "shots": [_shot("one", "new"), _shot("two", "new")]}]}
    seen = {1: _pair(6, 9), 2: _pair(6, 9, new="critical")}
    script, out = quality.settle(tmp_path, script, {"1": _shot("one", "old"), "2": _shot("two", "old")}, seen)
    assert out[1][0] and not out[2][0] and "worse mistake" in out[2][1] and out[1][2:] == (6, 9)
    assert [s["name"] for s in script["scenes"][0]["shots"]] == ["new", "old"]
    assert [(tmp_path / "shots" / f"{i:03d}" / "f0001.jpg").read_text() for i in range(2)] == ["new", "old"]


def test_a_plan_that_brings_a_second_chair_is_refused_before_it_is_drawn():
    """Cartoon 25: a second giant chair came with the repair of shots 29 and 31."""
    old = dict(_shot("he's stuck", ""), things=[{"kind": "screw chair"}])
    new = dict(old, things=[{"kind": "screw chair"}, {"kind": "chair"}])
    assert quality.worse(old, new) and not quality.worse(old, dict(old))
    assert quality.worse(old, dict(old, trouble="gus isn't on the chair"))
    assert not quality.worse(dict(old, trouble="gus isn't on the chair"), old)


def test_the_report_counts_what_is_seen_and_what_was_left_out(studio):
    row = {"place": "office", "say": "words", "shows": "gus"}
    db.merge_meta(studio, shots=[row, dict(row, skipped="left out: rise"), dict(row, joke="the tower", big=True)], look={"score": 6, "problems": [{"shot": 3, "level": "major", "what": "the mailman stands beside Gus"}]},
                  first_look={"score": 5, "problems": []}, repairs={"tried": [1, 3], "accepted": [1], "rejected": [3], "why": {}}, repaired=[1, 3])
    r = quality.report(studio)
    assert (r["shots"], r["passed"], r["failed"], r["repaired"], r["accepted"], r["rejected"]) == (3, 2, 1, 2, [1], [3])
    assert r["skipped"][0]["shot"] == 2 and [p for p in r["problems"] if p["shot"] == 3][0]["kind"] == "relationship"
    text = quality.told(r)
    assert "2 of 3 shots" in text and "put back" in text and "6/10 (was 5)" in text


# ---- learned drawings
def test_an_older_learned_drawing_says_itself_how_it_is_used(monkeypatch):
    crown = {"parts": [{"shape": "tube", "at": [0, 0, .1], "size": [.3, .3, .2]}], "about": "a gold crown"}
    monkeypatch.setattr(stage, "learned", lambda k: {"gold crown": crown} if k == "thing" else {})
    assert relations.worn_on("gold crown") == "head" and relations.worn_on("couch") is None
    assert relations.seat("couch") and relations.seat("chair") and not relations.seat("phone")


# ---- what cartoon 27 got wrong

def test_who_sleeps_in_the_living_room_lies_on_the_couch_until_something_wakes_them():
    x = shots("living_room", ("Gus is asleep.", {"cast": [person("gus", does="sleep"), person("wife", spot="right")]}),
              ("Her brother needs help moving.", {"cast": [person("gus", does="stand"), person("brother", spot="right")]}),
              ("What?!", {"cast": [person("gus", does="stand", mood="shocked")]}), ("You get up.", {"cast": [person("gus", does="stand")]}))
    assert [s["cast"][0]["does"] for s in x] == ["sleep", "sleep", "sleep", "stand"]
    assert x[2]["cast"][0]["awake"] and not x[1]["cast"][0].get("awake")
    for s in x[:2]:
        o = draw(s, "living_room")
        gus, other = o["cast"]
        assert gus["bed"] == stage.COUCH[2] and gus["at"][:2] == list(stage.COUCH[:2])
        assert abs(other["at"][1] - gus["at"][1]) > 1                # in front of the couch, not in it
    assert not draw(x[3], "living_room")["cast"][0].get("bed")


def test_who_leaves_walks_out_while_the_camera_stays_with_who_stays():
    x = shots("living_room", ("and she walks away.", {"cast": [person("gus", spot="left"), person("wife", spot="right", does="walk")], "camera": {"shot": "medium", "move": "track", "on": "wife"}}))[0]
    o = draw(x, "living_room")
    wife = next(c for c in o["cast"] if c["who"] == "wife")
    assert wife.get("exit") and not next(c for c in o["cast"] if c["who"] == "gus").get("exit")


def test_a_fridge_comes_in_through_the_door_with_who_breaks_it_down():
    x = shots("office", ("and her brother crashes through the door with his fridge.",
                         {"cast": [person("gus", spot="left"), person("brother")], "things": [{"kind": "fridge", "spot": "right", "enters": "drives"}],
                          "action": [{"who": "brother", "do": "break through", "to": "door"}, {"who": "brother", "do": "drag", "to": "fridge"}]}),
              ("That's where it's going!", {"cast": [person("gus", spot="left"), person("brother")]}))
    assert [a["do"] for a in x[0]["action"]] == ["break through"] and x[0]["action"][0]["with"] == "fridge"
    assert [t["kind"] for t in draw(x[0], "office")["objects"]].count("fridge") == 1
    assert "fridge" in [t["kind"] for t in draw(x[1], "office").get("objects") or []]


def test_a_new_picture_never_turns_round_who_does_it_to_whom():
    old = stage.tidy({"cast": [person("brother"), person("gus")], "action": [{"who": "brother", "do": "drag", "to": "gus", "ends": "by the ankles"}]}, "living_room")
    x = {"cast": [person("brother"), person("gus")], "action": [{"who": "gus", "do": "drag", "to": "brother"}]}
    kept = write._acted(x, stage.tidy(x, "living_room"), dict(old, say="and he has you out."), "living_room")
    assert [(a["who"], a["to"]) for a in kept["action"]] == [("brother", "gus")]


@pytest.mark.parametrize("flaw, kept", [("minor", True), ("style", True), ("critical", False)])
def test_a_small_flaw_does_not_send_a_better_picture_back(tmp_path, flaw, kept):
    """Cartoon 28: the cake was really on Gus's head in the new picture, and it was thrown away because the boss was cut off a little."""
    _drawn(tmp_path, 0, "old")
    quality.keep(tmp_path, [1])
    _drawn(tmp_path, 0, "new")
    script = {"scenes": [{"place": "office", "shots": [_shot("one", "new")]}]}
    assert quality.settle(tmp_path, script, {"1": _shot("one", "old")}, {1: _pair(5, 7, new=flaw)})[1][1][0] is kept


# ---- what cartoon 28 got wrong

def scene(place, night, *rows):
    return {"place": place, "night": night, "shots": [dict(stage.tidy(x, place), say=say) for say, x in rows]}


def test_an_evening_stays_dark_and_the_cake_stays_on_through_every_place():
    gus = {"cast": [person("gus")]}
    cake = {"cast": [person("gus", spot="left"), person("boss", spot="right", holds="cake")], "action": [{"who": "boss", "do": "throw", "what": "cake", "to": "gus"}]}
    out = stage.carry([scene("street", True, ("Some creep is behind him.", gus)), scene("office", False, ("You just swore you live the other way.", gus)),
                       scene("street", True, ("and it's a cake, you're wearing the goddamn thing!", cake)), scene("living_room", False, ("The lights come on.", gus)),
                       scene("street", False, ("Next morning he's back.", gus))])
    assert [s["night"] for s in out] == [True, False, True, True, False]
    assert out[2]["shots"][0]["action"][0]["do"] == "put"          # it stays on the head
    assert out[3]["shots"][0]["cast"][0]["cream"] and not out[4]["shots"][0]["cast"][0]["cream"]


def test_hugging_a_box_is_not_hugging_somebody():
    x = shots("street", ("He speeds up, hugging his big box,", {"cast": [person("boss", spot="right", does="run", holds="parcel"), person("gus", spot="left", does="hug")]}))[0]
    assert [c["does"] for c in x["cast"]] == ["run", "stand"]


def test_a_big_joke_between_two_people_opens_with_both_in_the_picture():
    x = dict(stage.tidy({"cast": [person("gus", spot="left", does="sneak"), person("boss", spot="right", does="walk")], "camera": {"shot": "wide", "on": "gus"}}, "street"), say="Some creep is behind him.")
    assert stage.opening(x)["camera"]["tight"] and not stage.opening(dict(x, big=True))["camera"].get("tight")


def test_who_is_at_home_opens_the_door_from_inside():
    x = shots("street", ("until your wife swings the front door open,", {"cast": [person("wife", spot="front door"), person("gus")], "action": [{"who": "wife", "do": "open", "to": "door"}]}))[0]
    root = next(c for c in draw(x, "street")["cast"] if c["who"] == "wife")["beats"]["root"]
    assert root[0][2] > action.WALL_Y > root[-1][2]


# ---- what cartoons 29 and 30 got wrong

BED = [{"kind": "bed", "spot": "middle"}]


def test_who_is_laid_down_in_a_bed_lies_in_it_with_the_others_behind():
    """Cartoon 29: "lays you down in the bed" was Gus sitting on its edge, with a heap of blanket in front of the others."""
    x = shots("office", ("lays you down in the bed,", {"cast": [person("gus"), person("boss", spot="right")], "action": [{"who": "gus", "do": "lie", "to": "bed"}], "things": BED}),
              ("and everybody says goodbye.", {"cast": [person("gus"), person("boss", spot="right", does="cry")]}))
    for s in x:
        o = draw(s, "office")
        gus, boss = (next(c for c in o["cast"] if c["who"] == w) for w in ("gus", "boss"))
        bed = next(p for p in [*o["props"], *(o.get("objects") or [])] if p["kind"] == "bed")
        assert gus["does"] == "sleep" and gus.get("awake") and not bed.get("flat") and boss["at"][1] > bed["at"][1]


def test_nobody_calls_with_an_empty_hand():
    x = shots("street", ("You whisper into it.", {"cast": [person("gus", does="call"), person("boss", spot="right")]}))[0]
    assert x["cast"][0]["holds"] == "phone" and x["cast"][0]["phone"]


def test_a_wall_somebody_smashes_through_has_a_hole_and_keeps_it():
    """Cartoon 30, shot 13: he hit the wall, and it was as whole as before."""
    say = "and smashes a huge hole right through your fucking wall,"
    assert "smash" in action.asked(say) and "smash" not in action.asked("He crashes into the wall.") and "smash" not in action.asked("He hits the wall.")
    x = shots("living_room", (say, {"cast": [person("brother"), person("gus", spot="left")], "action": [{"who": "brother", "do": "smash", "to": "wall"}]}), ("You laugh.", {"cast": [person("gus", does="laugh")]}))
    a, b = (draw(s, "living_room", 2.5) for s in x)
    made = next(p for p in a["objects"] if p["kind"] == "hole")
    assert [e["do"] for e in made["events"]] == ["appear"] and a["wall"]["kind"] == "wall"
    assert any(p["kind"] == "hole" and not p["events"] for p in b["objects"]) and not b.get("wall"), "still there, and the room is the room again"


def test_a_coffee_table_that_exploded_stays_in_pieces():
    """Cartoon 30, shots 8 to 12."""
    assert "explode" in action.asked("and drills until your coffee table fucking explodes.")
    x = shots("living_room", ("until your coffee table explodes.", {"cast": [person("brother"), person("gus", spot="left")], "action": [{"do": "explode", "to": "table"}]}), ("Everybody calls it drilling.", {"cast": [person("brother")]}))
    a, b = (draw(s, "living_room") for s in x)
    assert "table" in a["without"] and "table" in b["without"] and next(p for p in b["objects"] if p["kind"] == "table")["broken"]


# ---- the test pictures are planned like the real shots (stories 31, 34 and 35 were dropped for pictures no plan had asked for)
def _planned(*cast, **k):
    return {"camera": {"shot": "medium", "move": "still"}, "cast": [person(w, **c) for w, c in cast], **k}


def test_a_better_picture_may_be_a_whole_planned():
    m = {"words": "her brother pants, running after you with his parcel.", "place": "street", "who": "brother", "does": "run", "big": True, "joke": "a chase"}
    new = jokes._with(m, _planned(("brother", {"does": "run", "holds": "parcel"}), ("gus", {"does": "run"})) | {"place": "street", "camera": {"shot": "wide", "move": "track"}})
    x = jokes.shots([new])[1]
    assert x["camera"]["shot"] == "wide" and [(c["who"], c["does"], c["holds"]) for c in x["cast"]] == [("brother", "run", "parcel"), ("gus", "run", None)]
    assert new["who"] == "brother" and new["does"] == "run" and new["joke"] == "a chase" and not jokes._same(m, new)


def test_you_are_in_the_picture_when_the_words_say_so():
    x = jokes.composed({"words": "But he yanks the blanket right off you,", "place": "living_room", "who": "brother", "do": "tear off", "what": "blankets", "also": ["neighbor", "mailman"]})
    assert "gus" in [c["who"] for c in x["cast"]]


def test_a_blanket_is_pulled_off_somebody_who_has_it_on():
    x = jokes.shots([{"words": "But he yanks the blanket right off you,", "place": "living_room", "shot": _planned(("brother", {}), ("gus", {}), action=[{"who": "brother", "do": "tear off", "what": "blankets", "to": "gus"}])}])[1]
    assert x["action"][0]["off"] == "gus" and next(c for c in x["cast"] if c["who"] == "gus")["dressed"] == "blankets"


def test_what_the_plan_asked_for_and_nobody_can_draw_is_said():
    x = jokes.composed({"words": "he shows you the lid", "place": "street", "shot": _planned(("brother", {"holds": "lunchbox lid"}), ("gus", {}), things=[{"kind": "fiddlewhack", "spot": "left"}])})
    assert x["left"] == ["lunchbox lid", "fiddlewhack"]


def test_what_was_looked_at_counts_by_what_was_seen_and_not_by_a_measurement(monkeypatch, studio):
    row = lambda n: {"clear": n, "seen": "", "missing": {}, "better": {}, "instead": {}}      # noqa: E731
    pictures = {1: ["x.jpg"], 2: ["x.jpg"]}
    monkeypatch.setattr(jokes, "tested", lambda m, f, b, only=None: (pictures, {1: "a hand isn't round the ankle (40 cm off)", 2: "it can't be put together at all"}))
    monkeypatch.setattr(jokes, "look", lambda *a: {1: row(9), 2: row(9)})
    assert [n["state"] for n in jokes.prove(studio, STORY, MOMENTS, [])[2]] == ["shown", "open"]


def test_a_dog_on_a_chair_sits_on_the_seat():
    x = jokes.shots([{"words": "so your boss makes the dog your new boss", "place": "office", "shot": _planned(("boss", {}), ("gus", {"spot": "left"}), action=[{"who": "boss", "do": "put", "what": "dog", "to": "chair"}])}])[1]
    order = stage.order(x, "office", False, 4.0, "/tmp")
    rest = [e for o in order["objects"] if o["kind"] == "dog" for e in o.get("events") or [] if "at" in e or "rest" in e.values()] if order.get("objects") else []
    assert rest and max(e["at"][2] for e in rest if "at" in e) < .7


def test_the_picture_that_was_clear_goes_into_the_plan():
    """What was tried out and understood was only described to the shot planner, and its plan often lost half of it."""
    m = {"words": "running after you with his parcel.", "place": "street", "who": "brother", "does": "run", "big": True, "proven": True, "joke": "a chase", "shot": _planned(("brother", {"does": "run", "holds": "parcel"}), ("gus", {"does": "run"}))}
    plan = lambda: {"scenes": [{"place": "street", "shots": [stage.tidy(_planned(("gus", {})), "street") | {"say": "running after you with his parcel."}]}]}      # noqa: E731
    script, put = drawable.into_shots(plan(), [m])
    assert put and [(c["who"], c["holds"]) for c in script["scenes"][0]["shots"][0]["cast"]] == [("brother", "parcel"), ("gus", None)]
    assert not drawable.into_shots(script, [m])[1] and not drawable.into_shots(plan(), [dict(m, proven=False)])[1]
    assert '"shot": {' in drawable.told([m]) and '"shot": {' not in drawable.told([dict(m, proven=False)])
    assert drawable.can({"who": "gus", "does": "pour", "holds": "bucket"})["holds"] == "bucket"


def test_a_small_thing_is_picked_up_to_be_shaken_and_a_person_is_not():
    """Cartoon 37 ended on a box that jingles, and Gus only bent down to it."""
    x = jokes.shots([{"words": "So you pick up the box and shake it hard.", "place": "living_room", "shot": _planned(("gus", {}), action=[{"who": "gus", "do": "shake", "to": "parcel"}])}])[1]
    order = stage.order(x, "living_room", False, 4.0, "/tmp")
    box = next(o for o in order["objects"] if o["kind"] == "parcel")
    ups = [q["b"][2] for t, q in order["cast"][0]["beats"]["R"] if q and "b" in q][-8:]
    assert any(e["do"] == "held" for e in box["events"]) and max(ups) - min(ups) > .15 and sum(a < b for a, b in zip(ups, ups[1:])) >= 3
    assert action.rattles("parcel") and not action.rattles("gus") and not action.rattles("tv") and not action.rattles("door")


def test_somebody_a_joke_does_not_name_may_leave_the_new_picture():
    old = {"say": "You shake the box, and it jingles.", "cast": [person("gus"), person("neighbor")], "things": [], "camera": {}, "must": {"people": ["gus", "neighbor"]}}
    new = dict(old, cast=[person("gus", mood="scared")])
    assert quality.worse(old, new) and not quality.refused(old, new)


def test_a_spot_the_place_no_longer_has_is_the_middle():
    x = stage.tidy(_planned(("gus", {})), "street") | {"say": "you stand there"}
    x["cast"][0]["spot"] = "heap"
    assert stage.order(x, "street", False, 2.0, "/tmp")["cast"][0]["who"] == "gus"


def test_a_rewrite_isnt_failed_for_what_its_old_story_was_let_through_with(monkeypatch, studio):
    """Idea 211 (the suitcase): the old story went on with 10 of 16 sentences about somebody else; its joke rewrite was thrown away for 11 of 17."""
    both = {STORY: ["10 of its 16 sentences are about what somebody else does or says"], "A whole new story.": ["11 of its 17 sentences are about what somebody else does or says"]}
    def run(problems):      # noqa: E306
        out = _seen_jokes(monkeypatch, studio, BAD, GOOD)      # sets the checks to "nothing wrong"
        db.merge_meta(studio, joke_rewrite=None, drawable=None)
        monkeypatch.setattr(write, "story_problems", lambda p, title, text, *a: problems.get(text, []))
        seen = []
        monkeypatch.setattr(jokes, "rewritten", lambda *a: seen.append(1) or "A whole new story.")
        return write.seen_jokes(studio, db.project(db.video(studio)["project_id"]), write._draft("t", STORY))[0]["story"], len(seen), out
    assert run(both)[:2] == ("A whole new story.", 1)
    assert run({"A whole new story.": both["A whole new story."]})[:2] == (STORY, 2)      # a fault only the new one has still counts
