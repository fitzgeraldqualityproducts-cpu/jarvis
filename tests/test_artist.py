"""The cartoon maker teaches itself to draw new things, places, people and moves (builder/artist.py), with stand-ins for Claude and Blender."""
import json
import re
from pathlib import Path

import numpy as np
import pytest

from builder import acting, api, artist, blender, check, db, learn, options, stage, write
from studio import claude, engines

ROOM = {"kind": "place", "name": "barber shop", "about": "old barber shop", "inside": True, "floor": "#e9e4d8", "wall": "#7fb8ae", "spots": {"left chair": [-1.3, 1.05, .6]},
        "parts": [{"shape": "box", "at": [x, 1.8, 1.5], "size": [.9, .1, 1.2], "color": "#8a5a34"} for x in (-1.5, -.5, .5, 1.5)] + [{"shape": "text", "at": [0, 1.7, 2.5], "words": "BARBER", "size": .3}]}
MILL = {"kind": "thing", "name": "treadmill", "about": "gym treadmill", "stand": [0, 0, .2], "facing": "right", "stays": True, "groups": {"belt": {"at": [0, 0, .2], "move": {"what": "bob", "axis": "x", "by": .1, "every": .4}}},
        "parts": [{"shape": "box", "at": [0, 0, .1], "size": [1.7, .7, .2], "color": "#222222"}, {"shape": "tube", "at": [.8, 0, .7], "r": .04, "h": 1.1}, {"shape": "box", "at": [0, 0, .2], "size": [.1, .5, .01], "in": "belt"}]}
MOP = {"kind": "thing", "name": "mop", "about": "a mop", "held": True, "grip": [0, 0, .9], "parts": [{"shape": "tube", "at": [0, 0, .7], "r": .02, "h": 1.4}, {"shape": "ball", "at": [0, 0, .05], "size": [.1, .1, .05]}]}
CLOWN = {"kind": "person", "name": "clown", "about": "party clown", "top": "#f7c62f", "style": "bald", "parts": [{"shape": "ball", "on": "head", "at": [0, -.28, .16], "size": [.06, .06, .06], "color": "#e2182a"}]}
MOPPING = {"kind": "action", "name": "mopping", "about": "mops the floor", "loop": 1, "with": "mop", "poses": [{"at": 0, "body": {"twist": -30}, "left_leg": {"bend": 20}}, {"at": .5, "body": {"twist": 30}}]}
ALL = [ROOM, MILL, MOP, CLOWN, MOPPING]


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    yield
    db.reset_connections()


@pytest.fixture
def box(monkeypatch):
    """Blender draws empty pictures. Returns the shots it was asked for."""
    import cv2
    from contextlib import nullcontext
    seen = []

    def draw(job):
        for x in job["shots"]:
            Path(x["out"]).mkdir(parents=True, exist_ok=True)
            seen.append(x)
            for i in range(len(job["only"])):
                cv2.imwrite(str(Path(x["out"]) / f"still{i}.jpg"), np.full((job["H"], job["W"], 3), 120, np.uint8))
        return {"clips": [{"ok": True, "out": x["out"]} for x in job["shots"]]}
    monkeypatch.setattr(blender, "RUNNER", draw)
    monkeypatch.setattr(engines, "heavy", lambda *a, **k: nullcontext())
    return seen


def _claude(monkeypatch, recipes, scores):
    """Claude: these recipes, and these scores for each look at the pictures, in order."""
    asked = []

    def fake(prompt, timeout, web):
        asked.append(prompt)
        if "You build drawings" in prompt:
            return json.dumps({"drawings": recipes})
        if "test pictures of new drawings" in prompt:
            row = scores.pop(0)
            return json.dumps({"drawings": [{"row": i, "seen": "a box", "score": n, "wrong": ["the seat is too small"] if n < 7 else []} for i, n in enumerate(row, 1)]})
        if "learn to draw next" in prompt:
            return json.dumps({"new": [{"kind": "place", "name": "Barber Shop", "look": "chairs and mirrors"}]})
        raise AssertionError(prompt[:100])
    monkeypatch.setattr(claude, "RUNNER", fake)
    return asked


def _know(*recipes):
    for x in recipes:
        r, _ = artist.clean(x)
        db.insert("drawings", kind=x["kind"], name=x["name"], look=x["about"], state="ready", recipe=json.dumps(r), score=8, tries=1)


def _wish(x):
    return {"kind": x["kind"], "name": x["name"], "look": x["about"]}


def test_a_new_drawing_is_learned_and_then_on_the_writers_lists(monkeypatch, box):
    asked = _claude(monkeypatch, [ROOM, CLOWN], [[8, 8]])
    assert "barber shop" not in stage.menu() and stage.tidy({"cast": [{"who": "gus"}]}, "barber shop") is None
    assert artist.learn(artist.want([_wish(ROOM), _wish(CLOWN)])) == ["barber shop", "clown"]
    assert len(asked) == 2 and "barber shop" in stage.menu() and "clown" in stage.menu()
    assert {x["set"] for x in box} >= {"barber shop"} and all("learned" in x for x in box)
    s = stage.tidy({"cast": [{"who": "clown", "spot": "left"}], "things": [{"kind": "cake", "spot": "left chair"}], "camera": {"on": "clown"}}, "barber shop")
    o = stage.order(s | {"lamp": ""}, "barber shop", True, 2.0, "x")
    assert set(o["learned"]) == {"place", "person"} and o["camera"]["on"] == "clown" and s["things"][0]["spot"] == "left chair"
    assert artist.TRYING == {}


def test_a_weak_drawing_gets_one_better_try_and_isnt_used_until_its_good(monkeypatch, box):
    asked = _claude(monkeypatch, [MILL], [[4], [5]])
    ids = artist.want([_wish(MILL)])
    assert artist.learn(ids) == [] and len(asked) == 4
    assert "the seat is too small" in asked[2] and "treadmill" not in stage.menu() and artist.pending() == ids
    _claude(monkeypatch, [MILL], [[4], [6]])
    assert artist.learn(ids) == [] and artist.pending() == [] and artist.want([_wish(MILL)]) == []          # given up
    asked = _claude(monkeypatch, [CLOWN], [[8]])
    artist.learn(artist.want([_wish(CLOWN)]))
    asked = _claude(monkeypatch, [dict(MILL, name="exercise bike")], [[8]])
    artist.learn(artist.want([dict(_wish(MILL), name="exercise bike")]))
    assert "the seat is too small" in asked[0], "what went wrong before is told to the next one of its kind"


def test_learning_never_takes_the_calls_the_video_needs(monkeypatch, box):
    asked = _claude(monkeypatch, [MILL], [[8]])
    ids = artist.want([_wish(MILL)])
    options.save({"claude_per_day": 3})
    assert artist.learn(ids, keep=2) == [] and not asked and artist.pending() == ids
    options.save({"claude_per_day": 15, "learn_new": 0})
    assert artist.learn(ids) == [] and not asked and "SOMETHING NEW" not in stage.menu(new=True)


def test_a_stop_gets_through_but_an_error_doesnt(monkeypatch, box):
    from studio.jobs import Interrupted
    ids = artist.want([_wish(MILL)])

    def stop(note):
        raise Interrupted("closing")
    monkeypatch.setattr(claude, "RUNNER", lambda *a: "{}")
    with pytest.raises(Interrupted):
        artist.learn(ids, stop)
    _claude(monkeypatch, [MILL], [[8]])
    monkeypatch.setattr(blender, "RUNNER", lambda job: {"clips": [{"ok": False, "error": "no memory"}]})
    assert artist.learn(ids) == [] and db.one("SELECT tries FROM drawings")["tries"] == 1


@pytest.mark.parametrize("junk", [
    {"parts": [{"shape": "import os", "at": [0, 0, 0]}, {"shape": "box", "size": "big"}]}, {"parts": "x"}, {},
    {"parts": [{"shape": "thing", "name": "../../etc"}] * 3}, {"parts": [None, 4, []]}])
def test_only_shapes_and_numbers_get_through(junk):
    assert artist.clean(dict(junk, kind="thing", name="x"))[0] is None
    r, _ = artist.clean(dict(MILL, parts=MILL["parts"] + [{"shape": "box", "at": [1e9, "nan", 0], "size": [1e9, 1, 1], "color": "red; drop", "evil": "x"}]))
    assert "evil" not in json.dumps(r) and max(r["box"]) < 40 and all(re.fullmatch(r"#[0-9a-f]{6}", p["color"]) for p in r["parts"])


def test_a_place_keeps_the_middle_free_and_a_thing_stands_on_the_floor():
    pillar = {"shape": "tube", "at": [0, 0, 1], "r": .3, "h": 2}
    r, notes = artist.clean(dict(ROOM, parts=ROOM["parts"] + [pillar]))
    assert len(r["parts"]) == len(ROOM["parts"]) and "left out" in notes[0]
    r, _ = artist.clean(dict(MILL, parts=[dict(p, at=[p["at"][0] + 2, p["at"][1], p["at"][2] + 1]) for p in MILL["parts"]], stand=[2, 0, 1.2]))
    assert min(artist._span(p)[2][0] for p in r["parts"]) == pytest.approx(0, abs=.01) and r["stand"][2] == pytest.approx(.2, abs=.01) and abs(r["stand"][0]) < .1


def test_people_stand_on_a_treadmill_in_their_spot_and_beside_it_otherwise():
    _know(MILL, MOP, MOPPING)
    run = {"cast": [{"who": "gus", "spot": "middle", "does": "run"}], "things": [{"kind": "treadmill", "spot": "middle"}], "camera": {"shot": "wide"}}
    c = stage.order(stage.tidy(run, "living_room") | {"lamp": ""}, "living_room", True, 2.0, "x")["cast"][0]
    assert c["z"] == pytest.approx(.2, abs=.01) and c["stays"] and c["turn"] == 58
    run["cast"][0].update(spot="right", does="stand")
    o = stage.order(stage.tidy(run, "living_room") | {"lamp": ""}, "living_room", True, 2.0, "x")
    p, c = o["props"][0], o["cast"][0]
    assert "z" not in c and (abs(p["at"][1] - c["at"][1]) > p["box"][1] / 2 or abs(p["at"][0] - c["at"][0]) > p["box"][0] / 2)
    two = {"cast": [{"who": "gus", "spot": "middle", "does": "mopping", "holds": "mop"}, {"who": "wife", "spot": "right"}], "camera": {"shot": "close", "on": "gus"}}
    o = stage.order(stage.tidy(two, "living_room") | {"lamp": ""}, "living_room", True, 2.0, "x")
    assert o["cast"][1]["at"][0] - o["cast"][0]["at"][0] >= 1 and o["camera"]["shot"] != "close" and set(o["learned"]) == {"thing", "action"}


def test_what_stays_is_still_there_in_the_next_shot():
    _know(MILL)
    x = dict(stage.tidy({"cast": [{"who": "gus"}], "things": [{"kind": "treadmill", "spot": "left"}]}, "living_room"), say="a")
    y = dict(stage.tidy({"cast": [{"who": "gus"}]}, "living_room"), say="b")
    z = dict(stage.tidy({"cast": [{"who": "gus"}], "gone": ["treadmill"]}, "living_room"), say="c")
    shots = stage.carry([{"place": "living_room", "shots": [x, y, z]}])[0]["shots"]
    assert [[t["kind"] for t in s["things"]] for s in shots] == [["treadmill"], ["treadmill"], []]


def test_the_words_know_a_learned_person():
    _know(CLOWN)
    assert acting.told("and the clown kicks the door") == [("clown", ("kick",))]


def test_a_name_that_exists_isnt_a_wish_and_one_connor_dropped_still_draws():
    assert artist.want([{"kind": "thing", "name": "Bed", "look": "x"}, {"kind": "place", "name": "kitchen", "look": "x"}, {"kind": "spell", "name": "x"}, 4]) == []
    _know(MILL)
    i = db.one("SELECT id FROM drawings")["id"]
    assert api.action({"action": "drawing_off", "drawing": i})["ok"]
    assert "treadmill" not in stage.menu() and "treadmill" in artist.known("thing")
    assert api.action({"action": "drawing_on", "drawing": i})["ok"] and "treadmill" in stage.menu()
    json.dumps(api.state(), default=str)
    assert artist.want([dict(_wish(MILL), wrong="no handles")]) == [i] and artist.pending() == [i]


STORY = "You walk into a barber shop, and the clown is holding the scissors."


def _plan(place):
    return {"new": [_wish(ROOM), _wish(CLOWN)], "scenes": [{"place": place, "shots": [{"say": STORY, "camera": {"shot": "medium", "on": "clown"}, "cast": [{"who": "gus", "spot": "left", "does": "gasp"}, {"who": "clown", "spot": "right", "does": "wave"}]}]}]}


@pytest.mark.parametrize("score,place", [(8, "barber shop"), (3, "living_room")])
def test_the_shot_plan_can_ask_for_a_new_place_and_person(monkeypatch, box, score, place):
    fake, prompts = _claude(monkeypatch, [ROOM, CLOWN], [[score, score]] * 2), []
    inner = claude.RUNNER

    def brain(prompt, timeout, web):
        if "Plan the pictures for this" in prompt:
            prompts.append(prompt)
            return json.dumps(_plan("barber shop"))
        return inner(prompt, timeout, web)
    monkeypatch.setattr(claude, "RUNNER", brain)
    monkeypatch.setattr(write, "shot_problems", lambda p, s: [])
    pid = db.insert("projects", name="t")
    got = write.shots({"id": pid}, "T", STORY, None)
    assert got["scenes"][0]["place"] == place and fake and "SOMETHING NEW" in prompts[0]
    assert ("clown" in [c["who"] for c in got["scenes"][0]["shots"][0]["cast"]]) == (score > 7)
    assert len(prompts) == (1 if score > 7 else 2) and (score > 7 or "couldn't be drawn" in prompts[1] and "SOMETHING NEW" not in prompts[1])


def _checked(**look):
    pid = db.insert("projects", name="t")
    return pid, db.insert("videos", project_id=pid, key="k", state="held", meta={"shots": [{"say": "you're at the barber", "shows": "gus stand (happy)", "from": 0, "seconds": 2}], "look": look})


def test_the_last_checks_list_of_errors_teaches_the_planner_and_the_kit(monkeypatch, box, tmp_path):
    pid, vid = _checked(score=5, problems=[{"shot": 1, "level": "major", "what": "It's a kitchen, not a barber shop."}])
    assert "It's a kitchen" in learn.for_planner(pid) and "gus stand" in learn.for_planner(pid) and learn.for_planner(99) == ""
    asked = _claude(monkeypatch, [ROOM], [[9]])
    assert artist.practice() and "not a barber shop" in asked[0] and list(artist.ready("place")) == ["barber shop"]
    assert not artist.practice(), "once a day"
    monkeypatch.setattr(check, "sheets", lambda *a: [])
    seen = []

    def brain(prompt, timeout, web):
        seen.append(prompt)
        return json.dumps({"score": 5, "problems": [], "missing": [{"shot": 1, **_wish(CLOWN)}, "x"]})
    monkeypatch.setattr(claude, "RUNNER", brain)
    look = check.look(vid)
    assert "barber shop" in seen[0] and [m["name"] for m in look["missing"]] == ["clown"]


def test_a_repair_learns_what_was_missing_first(monkeypatch, box):
    from builder import feel, worker
    _claude(monkeypatch, [CLOWN], [[8]])
    monkeypatch.setattr(feel, "directed", lambda s: True)
    told = {}
    monkeypatch.setattr(write, "reshoot", lambda script, wrong, images=(): told.update(wrong) or {"scenes": []})
    pid, vid = _checked(score=4)
    seen = {"problems": [{"shot": 1, "level": "major", "what": "no clown"}], "missing": [{"shot": 1, **_wish(CLOWN)}]}
    assert worker._repair(vid, db.video(vid) | {"script": {"scenes": []}}, seen, lambda note: None)
    assert "no clown" in told[1] and 'use the person "clown"' in told[1] and db.video(vid)["state"] == "making"


REMOTE = {"kind": "thing", "name": "flute", "about": "tv remote", "held": True, "grip": [0, 0, .3], "long": .18,
          "parts": [{"shape": "box", "at": [0, 0, .45], "size": [.2, .1, .9], "round": .04}, {"shape": "ball", "at": [0, -.05, .2], "size": [.03, .02, .03], "repeat": {"n": 4, "step": [0, 0, .15]}}]}


def test_a_thing_is_about_as_big_as_in_real_life():
    r, notes = artist.clean(REMOTE)
    assert .25 < max(r["box"]) < .28 and "real life" in notes[0]
    spans = artist._size(r["parts"])
    assert abs(spans[2][0]) < .001 and abs(spans[2][1] - r["box"][2]) < .002 and .08 < r["grip"][2] < .1
    assert artist.clean(dict(REMOTE, long=.8))[0]["box"][2] == .9              # that's no exaggeration
    assert artist.clean(dict(REMOTE, long="big"))[0]["box"][2] == .9
    assert max(artist.clean(dict(REMOTE, long=.01))[0]["box"]) == pytest.approx(artist.SMALLEST, abs=.002)
    assert artist.clean(dict(MILL, long=.2))[0]["box"][0] > 1.5                # people have to fit on it


def test_what_was_learned_before_gets_one_second_look_and_a_bad_one_is_drawn_again(monkeypatch, box):
    _know({k: v for k, v in REMOTE.items() if k != "long"}, MOP)
    db.put("drawings_caught_up", 1)
    db.put("practiced", artist.time.strftime("%Y-%m-%d"))
    assert not artist.practiced()
    asked = _claude(monkeypatch, [REMOTE], [[4, 8], [8]])
    assert artist.practice() and len(asked) == 3
    assert artist.ready("thing")["flute"]["box"][2] < .3 and "mop" in artist.ready("thing")
    assert artist.practiced() and not artist.practice() and len(asked) == 3


def test_a_bad_one_that_doesnt_get_better_isnt_offered_any_more(monkeypatch, box):
    _know(REMOTE)
    db.put("drawings_caught_up", 1)
    _claude(monkeypatch, [REMOTE], [[4], [4], [5]])
    artist.practice()
    assert "flute" not in artist.ready("thing") and "flute" in artist.known("thing")


def test_a_built_in_drawing_replaces_a_learned_one_of_the_same_name(monkeypatch):
    _know(MOP, MILL)
    artist.want([{"kind": "thing", "name": "keys", "look": "a bunch of keys"}])
    monkeypatch.setattr(stage, "THINGS", {**dict.fromkeys(stage.THINGS), "mop": "", "keys": ""})
    assert list(artist.known("thing")) == ["treadmill"] == list(artist.ready("thing")) and not artist.pending()


WIPE = {"kind": "touch", "name": "wipe", "about": "wipes it clean", "said": "wipes", "to": "thing", "try": "window", "words": 5,
        "steps": [{"secs": .4, "right": {"on": [-.6, .8, 0]}}, {"secs": .3, "right": {"on": [-.1, .6, 0]}}], "again": [0, 1]}


def test_a_move_is_tried_on_what_it_is_for():
    from builder import moves
    r, notes = artist.clean(WIPE)
    assert r["try"] == "window" and not notes
    for on in moves.touchable():                                    # whatever it's tried on, the pictures show the move
        q = artist.clean(dict(WIPE, **{"try": on}))[0]
        with artist._trying({("touch", "wipe"): q}):
            (place, x, _), = artist._tests("touch", "wipe", q)
            shot = stage.tidy(dict(x, shows=""), place)
            assert [(a["do"], a["to"]) for a in shot["action"]] == [("wipe", on)], on
            json.dumps(stage.order(dict(shot, lamp="", say=""), place, False, 2.0, "x"))
    lift = dict(WIPE, steps=[WIPE["steps"][0], dict(WIPE["steps"][1], now="takes")], again=None)
    r, notes = artist.clean(dict(lift, **{"try": "car"}))
    assert r["try"] == "parcel" and "too big" in notes[0]
    with artist._trying({("touch", "wipe"): r}):
        (place, x, _), = artist._tests("touch", "wipe", r)
        assert stage.tidy(dict(x, shows=""), place)["action"], "it can be lifted, so there's something to see"
    r, notes = artist.clean(dict(WIPE, **{"try": "spaceship", "with": "match"}))
    assert r["try"] == "printer" and "spaceship" in notes[0] and "match" in notes[1]
    assert "try" not in artist.clean(dict(WIPE, to="person"))[0]


def test_a_move_that_cannot_be_shown_is_given_up_at_once(monkeypatch, box):
    ids = artist.want([{"kind": "touch", "name": "swallow whole", "look": "swallows a person"}, {"kind": "touch", "name": "polish", "look": "polishes a window"}])
    asked = _claude(monkeypatch, [{"kind": "touch", "name": "swallow whole", "cannot": "nobody fits in a mouth"}, dict(WIPE, name="polish")], [[8]])
    assert artist.learn(ids) == ["polish"] and len(asked) == 2 and "window" in asked[1]
    row = db.one("SELECT * FROM drawings WHERE name='swallow whole'")
    assert row["state"] == "failed" and not artist.pending() and "nobody fits in a mouth" in row["notes"]


def test_everything_a_recipe_may_hold_is_known_to_the_drawing_step():
    src = (Path(blender.__file__).parent / "blender_worker.py").read_text(encoding="utf-8")
    own = src[src.index("# ---", src.index("SETS = ")):src.index("def camera(")]
    for w in (*artist.SHAPES[:-1], *artist.FINISHES, "spin", "swing", *artist.JOINTS):
        assert f'"{w}"' in own, w
    assert "eval(" not in src and "exec(" not in src
    for w in artist.STYLES[:-1]:
        assert f'"{w}"' in src, w
    for x in ALL:
        assert artist.clean(x)[0], x["name"]
