"""Right the first time: the story is held against what can be drawn before the voice, actions get enough time, and code puts the basics of a picture right."""
import json
from pathlib import Path

import pytest

from builder import action, artist, ask, basics, blender, db, drawable, jokes, make, moves, options, stage

GUS, WIFE = {"who": "gus", "spot": "left"}, {"who": "wife", "spot": "right"}
STORY = "You knock on the door, and your wife juggles the chainsaw. You smash it, and she leaves forever because you never listen to her."


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    monkeypatch.setattr(ask, "room", lambda n=1: (True, ""))
    yield
    db.reset_connections()


def _shot(say, place="living_room", **x):
    return dict(stage.tidy({"cast": [GUS, WIFE], **x}, place), say=say)




def _row(words, **k):
    return {"words": words, **k}


def test_words_are_found_once_and_only_exactly():
    assert drawable.find(STORY, "your wife juggles the chainsaw") == (6, 11)
    assert drawable.find(STORY, "Your WIFE juggles, the chainsaw!") == (6, 11)
    assert drawable.find(STORY, "your wife eats the chainsaw") is None and drawable.find("a b a b", "a b") is None and drawable.find(STORY, "") is None


def test_what_is_on_the_lists_can_be_drawn_and_nothing_else():
    assert drawable.can({"who": "gus", "do": "knock on", "to": "door"})["do"] == "knock on"
    assert drawable.can({"who": "gus", "does": "run"}) == {"who": "gus", "does": "run"}
    for bad in ({"who": "gus", "do": "juggle", "to": "chainsaw"}, {"who": "batman", "do": "knock on", "to": "door"}, {"who": "gus", "does": "levitate"}, {"who": "gus", "do": "smash", "to": "chainsaw"}, {}, None, {"do": 3}):
        assert drawable.can(bad) is None, bad


def test_a_line_that_cannot_be_drawn_or_goes_by_too_fast_gets_its_other_wording():
    rows = [_row("You knock on the door", who="gus", do="knock on", to="door"),
            _row("your wife juggles the chainsaw", who="wife", do="juggle", to="chainsaw", instead={"words": "Your wife hits you with the pan", "who": "wife", "do": "hit", "to": "gus", "with": "pan"}),
            _row("You smash it", who="gus", do="smash", to="tv", **{"with": "hammer"}, instead={"words": "you smash the TV with a hammer", "who": "gus", "do": "smash", "to": "tv", "with": "hammer"})]
    story, moments, changed, lost = drawable._settle(STORY, rows, lambda s: [])
    assert "and your wife hits you with the pan. You smash the TV with a hammer, and she" in story and len(changed) == 2 and lost == []
    assert [m["do"] for m in moments] == ["knock on", "hit", "smash"] and all(drawable.find(story, m["words"]) for m in moments)
    story, moments, changed, lost = drawable._settle(STORY, rows, lambda s: ["too long"])      # the story's own checks have the last word
    assert story == STORY and changed == [] and lost == ["your wife juggles the chainsaw"]


def test_the_check_is_paid_for_once_and_never_stops_a_story(monkeypatch):
    calls, meta = [], {}
    monkeypatch.setattr(db, "video", lambda v: {"meta": meta, "project_id": 1})
    monkeypatch.setattr(db, "merge_meta", lambda v, **k: meta.update(json.loads(json.dumps(k))))
    monkeypatch.setattr(db, "log", lambda *a, **k: None)
    monkeypatch.setattr(artist, "want", lambda w, v=None: w)
    monkeypatch.setattr(artist, "learn", lambda w, beat, keep=0, video_id=None: calls.append([x["name"] for x in w]) or [])
    rows = [_row("your wife juggles the chainsaw", who="wife", do="juggle", missing={"kind": "touch", "name": "juggle", "look": "x"}, instead={"words": "your wife hits you with the pan", "who": "wife", "do": "hit", "to": "gus", "with": "pan"})]
    monkeypatch.setattr(ask, "data", lambda *a, **k: calls.append("ask") or {"moments": rows})
    draft = {"title": "T", "story": STORY, "scenes": []}
    new, moments = drawable.check(draft, 1)
    assert calls == ["ask", ["juggle"]] and "hits you" in new["story"] and meta["story"]["story"] == new["story"] and moments[0]["do"] == "hit"
    assert drawable.check(new, 1) == (new, moments) and len(calls) == 2
    meta.clear()
    monkeypatch.setattr(ask, "data", lambda *a, **k: 1 / 0)
    assert drawable.check(draft, 1) == (draft, [])
    monkeypatch.setattr(ask, "data", lambda *a, **k: ["nonsense"])
    assert drawable.check(draft, 1)[0] is draft or drawable.check(draft, 1)[0]["story"] == STORY
    monkeypatch.setattr(ask, "room", lambda n=1: (False, "no calls"))
    meta.clear()
    assert drawable.check(draft, 1) == (draft, [])


def test_a_checked_action_the_plan_forgot_is_put_in():
    s = {"scenes": [{"place": "street", "night": False, "shots": [_shot("You knock on the door,", "street"), _shot("and she laughs.", "street")]}]}
    m = [{"words": "You knock on the door", "who": "gus", "do": "knock on", "to": "door"}]
    out, put = drawable.into_shots(s, m)
    assert [a["do"] for a in out["scenes"][0]["shots"][0]["action"]] == ["knock on"] and len(put) == 1
    assert drawable.into_shots(out, m)[1] == [] and "knock on" in drawable.told(m) and drawable.told([]) == ""


def test_a_short_action_takes_in_a_neighbour_without_one():
    act = [{"who": "gus", "do": "smash", "to": "tv", "with": "hammer"}]
    s = {"scenes": [{"place": "living_room", "shots": [_shot("Your wife is watching.", ), _shot("You smash it,", action=act), _shot("and it's gone."), _shot("She screams at you.")]}]}
    words = " ".join(x["say"] for x in s["scenes"][0]["shots"])
    out, made = drawable.roomy(s)
    shots = out["scenes"][0]["shots"]
    assert made == 1 and " ".join(x["say"] for x in shots) == words and "You smash it, and it's gone." in [x["say"] for x in shots]


def test_an_action_borrows_time_from_its_neighbours():
    act = [{"who": "gus", "do": "smash", "to": "tv", "with": "hammer"}]
    shots = [_shot("one two three four five six"), _shot("smash it", action=act), _shot("one two three four five six")]
    words = [[i * .3 + .04, i * .3 + .3] for i in range(14)]
    at = make.room(shots, {"words": words, "seconds": 4.2})
    assert at[0] == 0 and at[-1] == 4.2 and action.seconds_for(shots[1]) < at[2] - at[1] <= make.SHORTEST
    assert at[1] >= 1.8 - make.EARLIER - .01 and at[1] - at[0] >= make.LEAST and at[2] <= 2.4 + make.LATER + .01 and at[3] - at[2] >= make.LEAST
    assert make.room([shots[0], shots[2]], {"words": words, "seconds": 3.6}) == pytest.approx([0, 1.8, 3.6])      # nothing to see: the cuts stay on the words


def test_who_sleeps_on_the_couch_is_on_it():
    x = _shot("and he's waking up on your couch.", cast=[dict(GUS, does="sleep")])
    got = stage.carry([{"place": "living_room", "night": False, "shots": [x]}])[0]["shots"][0]
    assert [(a["who"], a["to"]) for a in got["action"]] == [("gus", "couch")]
    assert stage.order(got, "living_room", False, 2.0, "x")["cast"][0]["beats"]["seat"]


def _seen(who="gus", **k):
    return {who: {"in": 1, "free": 1, "held": 0, "over": "", "size": .3, "moves": 1, **k}}


def test_the_basics_are_judged_and_every_fault_that_can_be_has_its_fix():
    x = _shot("You look at the phone.", cast=[GUS], things=[{"kind": "phone", "spot": "table"}, {"kind": "boxes", "spot": "front"}], camera={"shot": "medium", "on": "gus"})
    o = stage.order(x, "living_room", False, 2.0, "x")
    ok = {"prop phone": {"in": 1, "free": 1, "size": .2}}
    assert basics.judge(x, o, {**_seen(), "": ok}, []) == []
    away = basics.judge(x, o, {**_seen(free=.1, over="prop boxes"), "": ok}, [])
    assert away[0][2] == {"away": ["boxes"]} and "hidden behind the boxes" in away[0][0]
    bring = basics.judge(x, o, {**_seen(), "": {"prop phone": {"in": 1, "free": 0, "size": .2}}}, [])
    assert bring[0][2] == {"bring": ["phone"]} and "phone" in bring[0][0]
    lower = basics.judge(x, o, {**_seen(held=.9), "": ok}, [])
    assert lower[0][2] == {"lower": ["gus"]}
    far = basics.judge(x, o, {**_seen(), "": ok}, [{"t": 1, "who": "gus", "what": "phone", "with": "R", "gap": .4, "off": [.4, 0, 0], "in": 1, "free": 1, "size": .2}])
    assert far[0][2] == {"step": {"gus": [.4, 0]}}


def test_the_fixes_change_the_drawing():
    x = _shot("You look at the phone.", cast=[dict(GUS, does="stand")], things=[{"kind": "phone", "spot": "table"}, {"kind": "boxes", "spot": "front"}], camera={"shot": "medium", "on": "gus"})
    draw = lambda fix: stage.order(dict(x, fix=fix), "living_room", False, 2.0, "x")      # noqa: E731
    assert [p["kind"] for p in draw({"away": ["boxes"]})["props"]] == ["phone"]
    held = draw({"bring": ["phone"]})
    assert "phone" in held["cast"][0]["holds"] and "phone" not in [p["kind"] for p in held["props"]]
    y = _shot("Your wife smashes the TV.", action=[{"who": "wife", "do": "smash", "to": "tv", "with": "hammer"}])
    y = stage.carry([{"place": "living_room", "night": False, "shots": [y]}])[0]["shots"][0]
    a, b = (next(c for c in stage.order(dict(y, fix=f), "living_room", False, 2.0, "x")["cast"] if c["who"] == "wife")["beats"]["root"][-1] for f in ({}, {"step": {"wife": [.2, -.1]}}))
    assert b[1] - a[1] == pytest.approx(.2) and b[2] - a[2] == pytest.approx(-.1)


def test_the_rehearsal_puts_the_basics_right_without_claude(tmp_path, monkeypatch):
    monkeypatch.setattr(ask, "data", lambda *a, **k: pytest.fail("no Claude calls here"))
    x = _shot("You look around.", cast=[GUS], things=[{"kind": "boxes", "spot": "front"}], camera={"shot": "medium", "on": "gus"})
    x.update(place="living_room", night=False, seconds=2.0)

    def look(orders, w, h, fps):
        return [({**_seen(**({"free": 0, "over": "prop boxes"} if any(p["kind"] == "boxes" for p in o["props"]) else {})), "": {}}, []) for o in orders]
    monkeypatch.setattr(blender, "rehearse", look)
    out, got = make.rehearse([x], tmp_path)
    assert out[0]["fix"] == {"away": ["boxes"]} and "trouble" not in out[0] and got["hidden"] == []


def test_every_built_in_move_plans_everywhere_in_any_time():
    for do, r in moves.OWN.items():
        for place in stage.PLACES:
            to = {"person": "wife", "thing": "printer", "any": "wife"}[r["to"]] if r["to"] in ("person", "thing", "any") else r["to"]
            x = stage.tidy({"cast": [GUS, WIFE], "action": [{"who": "gus", "do": do, "to": to, "what": to}]}, place)
            if not x:                                               # town: nobody is that near
                continue
            x["say"] = "Gus does it now"
            for secs in (.6, 2.0, 5.0):
                for s in stage.carry([{"place": place, "night": False, "shots": [json.loads(json.dumps(x))]}]):
                    o = stage.order(s["shots"][0], place, False, secs, "x")
                    json.dumps(o)
                    assert all(0 <= c["t"] <= secs for c in o.get("contacts") or []), (do, place)


def test_a_learned_move_is_data_and_junk_is_refused():
    for junk in ({}, {"steps": "x"}, {"steps": [{"secs": "no"}]}, None, []):
        assert moves.clean(junk, "x")[0] is None
    good, why = moves.clean(json.loads(json.dumps(moves.OWN["knock on"])), "knocks")
    assert good["steps"] and not why


def test_practice_goes_through_the_common_list(monkeypatch):
    a = artist.usual()
    assert 0 < len(a) <= 3 and len({w["name"] for w in artist.COMMON}) == len(artist.COMMON)
    assert options.DEFAULTS["story_check"] == 1


def test_a_verb_is_not_a_thing_and_a_lone_speck_is_drawn_bigger():
    assert basics.named("so he hammers the whole street", ["hammer"]) == [] and basics.named("with the hammer", ["hammer"]) == ["hammer"]
    x = _shot("except nobody has a smartphone, not even a phone,", cast=[], things=[{"kind": "phone", "spot": "table"}], camera={"shot": "medium", "on": "table"})
    o = stage.order(x, "living_room", False, 2.0, "x")
    assert basics.judge(x, o, {"": {"prop phone": {"in": 1, "free": 1, "size": .03}}}, [])[0][2] == {"near": ["phone"]}
    assert stage.order(dict(x, fix={"near": ["phone"]}), "living_room", False, 2.0, "x")["props"][0]["size"] > 2 * o["props"][0]["size"] - .1


def test_a_close_look_at_a_thing_the_plan_did_not_name_never_stops_a_cartoon():
    """Video 22 stopped at shot 41: camera "thing" without "on", a phone that says WEDDING? beside gus."""
    for place in stage.PLACES:
        for kind in stage.THINGS:
            for cast in ([GUS], []):
                x = stage.tidy({"cast": cast, "things": [{"kind": kind, "spot": "table", "text": "WEDDING?"}], "camera": {"shot": "thing"}}, place)
                if x:
                    for on in (None, ""):
                        o = stage.order(dict(x, say="You said maybe to your own wedding!", camera=dict(x["camera"], on=on)), place, False, 1.8, "x")
                        json.dumps(o)
    x = _shot("You said maybe!", cast=[GUS], things=[{"kind": "phone", "spot": "table", "text": "WEDDING?"}], camera={"shot": "thing"})
    on = stage.order(dict(x, camera=dict(x["camera"], on=None)), "living_room", False, 1.8, "x")["camera"]["on"]
    assert isinstance(on, list) and on[:2] == list(stage.PLACES["living_room"]["spots"]["table"])[:2]


def _plan(*cast, **kw):
    return {"place": "living_room", "camera": {"shot": "wide", "on": "gus"}, "cast": [dict({"spot": "middle", "does": "stand"}, **c) for c in cast], "things": [], **kw}


def test_a_reworded_line_keeps_the_people_and_the_furniture_of_its_picture():
    """Story 39: "crouch down and meow" was Gus alone in an empty room, without the bed and the lump the joke is about."""
    row = _row("you do the smart thing and meow", who="gus", does="sneak", place="living_room", big=True, joke="he meows beside the bed",
               shot=_plan({"who": "gus", "spot": "left", "does": "sneak"}, {"who": "wife", "spot": "right"}, things=[{"kind": "bed", "spot": "back"}]),
               instead={"words": "you do the smart thing, crouch down and meow", "who": "gus", "does": "duck down"})
    there = jokes.onto(row, {"who": "gus", "does": "duck down"})
    x = jokes.composed({**row, "shot": there})
    assert {c["who"]: c["does"] for c in x["cast"]} == {"gus": "duck down", "wife": "stand"} and [t["kind"] for t in x["things"]] == ["bed"]
    assert {c["who"] for c in jokes.composed(jokes._with(row, {"who": "gus", "does": "duck down"}))["cast"]} == {"gus", "wife"}


def test_whoever_the_joke_names_is_in_its_picture():
    kinds = lambda x: {t["kind"] for t in x["things"]}      # noqa: E731
    who = lambda x: {c["who"] for c in x["cast"]}      # noqa: E731
    m = {"words": "you put the bucket back on", "place": "living_room", "who": "gus", "does": "stand", "joke": "He hides from his own wife while the whole goddamn town stares."}
    assert who(jokes.composed(m)) == {"gus", "wife"} and "crowd" in kinds(jokes.composed(m))
    assert "crowd" in kinds(jokes.composed({**m, "joke": "", "words": "and all thirty meow at once", "shot": _plan({"who": "gus"})}))
    m = {**m, "joke": "No wife, only pillows, past his wife's bed.", "words": "and you stand there"}
    assert who(jokes.composed(m)) == {"gus"} and not kinds(jokes.composed(m)), "she's what isn't there"


def test_nobody_still_lies_in_bed_from_three_jokes_ago():
    bed = [{"kind": "bed", "spot": "middle"}]
    made = jokes.shots([{"words": "they squash you on the bed", "place": "living_room", "shot": _plan({"who": "gus"}, things=bed, action=[{"who": "gus", "do": "lie", "to": "bed"}])},
                        {"words": "your wife freezes and stares", "place": "living_room", "shot": _plan({"who": "wife", "spot": "right"}, {"who": "gus", "spot": "left", "does": "gasp"}, things=bed)}])
    assert [a["do"] for a in made[1]["action"]] == ["lie"] and not made[2].get("action")


def test_nobody_crawls_through_the_bed():
    from pathlib import Path
    from builder import stage
    t = stage.tidy(_plan({"who": "gus", "does": "crawl"}, things=[{"kind": "bed", "spot": "back", "size": 1.5}]), "living_room")
    x = stage.carry([{"place": "living_room", "night": False, "shots": [dict(t, say="you crawl after her")]}])[0]["shots"][0]
    q = stage.order(x, "living_room", False, 2.0, Path("x"))
    bed = next(p for k in ("props", "things") for p in q.get(k) or [] if p["kind"] == "bed")
    assert q["cast"][0]["at"][1] < bed["at"][1] - .75


def test_a_head_at_the_edge_moves_the_camera_until_all_of_it_is_seen():
    x, o = {"say": "she waves", "camera": {"shot": "two"}, "cast": [{"who": "gus"}, {"who": "wife"}], "things": [], "action": []}, {"camera": {"on": [0, 0, 1]}, "cast": [{"who": "gus", "does": "stand"}, {"who": "wife", "does": "stand"}], "props": []}
    seen = {"gus": {"in": 1, "free": 1, "held": 0, "over": "", "size": .3, "moves": 1, "cut": 0, "span": [-.6, -.1], "half": 1.0}, "wife": {"in": .5, "free": .5, "held": 0, "over": "", "size": .3, "moves": 1, "cut": 1.0, "span": [.8, 1.3], "half": 1.0}, "": {}}
    why, bad, fix = basics.judge(x, o, seen, [])[0]
    assert "cut off" in why and bad > 1 - make.SEEN and fix == {"slide": .35}
    apart = {**seen, "gus": dict(seen["gus"], cut=1.0, span=[-1.3, -.8])}
    fix = basics.judge(x, o, apart, [])[0][2]
    assert fix["slide"] == 0 and fix["back"] > 1.3                                       # one at each edge: further back
    assert basics.judge(x, dict(o, camera={"on": [0, 0, 1], "past": "wife"}), seen, []) == []      # over her shoulder: she belongs at the edge


def test_the_rehearsal_looks_at_the_tall_picture_that_gets_drawn():
    """Blender's own picture is 1920 x 1080: measured in that, nobody at the sides was ever cut off (until 2026-12-28)."""
    main = (Path(basics.__file__).parent / "blender_worker.py").read_text(encoding="utf-8").split("def main():")[1]
    assert main.index("resolution_x") < main.index("measure(shot, people)")
