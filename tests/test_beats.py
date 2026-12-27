"""The story as beats that say what has to be seen (beats.py), the eight marks (audit.py), and what cartoons 27 and 28 got wrong line by line."""
import json

import pytest

from builder import action, ask, audit, basics, beats, db, diagnose, make, options, preview, quality, stage, write

STORY = ("He calls you and you pull out your phone. He sobs into it, someone is behind me. So he throws the cake at you, and it lands on your head. "
         "You get stuck in the window. The boss breaks a vase on your head.")
SHEET = {"beats": [
    {"words": "He calls you and you pull out your phone.", "kind": "action", "who": "gus", "others": {"boss": "holds his phone to his ear"}, "does": "pulls the phone out of his pocket", "object": "phone", "place": "street", "start": "The boss calls.", "change": "Gus reaches into his pocket.",
     "end": "Gus holds a phone.", "must": ["gus", "boss", "phone"], "brings": ["phone"], "on_phone": ["boss"], "frame": "wide"},
    {"words": "He sobs into it, someone is behind me.", "kind": "reaction", "who": "boss", "does": "cries into the phone", "place": "street", "start": "The boss cries.", "end": "He whispers.", "must": ["boss"], "on_phone": ["boss", "gus"], "frame": "close"},
    {"words": "So he throws the cake at you, and it lands on your head.", "kind": "consequence", "who": "boss", "does": "throws the cake", "touch": "the cake on gus's head", "place": "street", "start": "He throws.", "change": "It flies.", "end": "Gus wears the cake.", "must": ["boss", "gus", "cake", "a unicorn"],
     "brings": ["cake"], "joke": "the birthday cake is on his head"},
    {"words": "You get stuck in the window.", "kind": "problem", "who": "gus", "does": "is stuck halfway", "touch": "the frame holds him", "place": "street", "end": "He kicks.", "must": ["gus", "window"]},
    {"words": "The boss breaks a vase on your head.", "kind": "consequence", "who": "boss", "does": "breaks a vase", "touch": "the vase on his head", "place": "living_room", "end": "Pieces fall.", "must": ["boss", "gus", "vase"], "brings": ["vase"]}],
    "comedy": {"problem": 1, "biggest_joke": 3, "payoff": 5, "escalation": [3, 4, 99]}}


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    yield
    db.reset_connections()


@pytest.fixture
def sheet():
    return beats.tidy(SHEET, STORY)


def person(who, **kw):
    return {"who": who, "spot": "middle", **kw}


def shot(say, place, cast=(), **kw):
    return dict(stage.tidy({"cast": list(cast), "camera": {"shot": "medium", "on": None}, **kw}, place), say=say)


def script(*rows):
    """rows = (place, [shots])."""
    return {"title": "t", "scenes": [{"place": p, "night": False, "say": " ".join(x["say"] for x in xs), "shots": xs} for p, xs in rows]}


def planned():
    return script(("street", [shot("He calls you and you pull out your phone.", "street", [person("gus")]), shot("He sobs into it, someone is behind me.", "street", [person("boss", does="cry")]),
                              shot("So he throws the cake at you, and it lands on your head.", "street", [person("gus"), person("boss", spot="right")], camera={"shot": "face", "on": "gus"}),
                              shot("You get stuck in the window.", "street", [person("gus")], action=[{"who": "gus", "do": "get stuck", "to": "window"}])]),
                  ("living_room", [shot("The boss breaks a vase on your head.", "living_room", [person("boss", spot="left"), person("gus")], action=[{"who": "boss", "do": "throw", "what": "vase", "to": "gus"}])]))


# ---- the beats
def test_the_beats_cover_every_word_in_order(sheet):
    assert " ".join(b["words"] for b in sheet["beats"]) == STORY
    assert sheet["beats"][2]["things"] == ["cake"] and sheet["beats"][2]["people"] == ["boss", "gus"], "only what can be drawn is asked for"


def test_words_that_were_copied_badly_or_left_out_still_belong_to_a_beat():
    rows = [dict(b) for b in SHEET["beats"]]
    rows[1]["words"] = "he sobs in it, somebody's behind me"
    del rows[3]
    got = beats.tidy({"beats": rows}, STORY)
    assert " ".join(b["words"] for b in got["beats"]) == STORY and got["comedy"] == {}


@pytest.mark.parametrize("ans", [None, [], {}, {"beats": "x"}, {"beats": [None, 3, {}]}, {"beats": [{"words": "You", "must": "gus", "others": ["wife"], "feels": 3, "on_phone": "gus"}], "comedy": []}])
def test_nonsense_never_breaks_it(ans):
    got = beats.tidy(ans, STORY)
    assert got is None or beats.problems(beats.into(planned(), got), got) is not None


def test_the_comedy_gets_the_most_care(sheet):
    assert [n for n, b in enumerate(sheet["beats"], 1) if b.get("big")] == [1, 3, 4, 5]
    got = beats.into(planned(), sheet)
    x = got["scenes"][0]["shots"][2]
    assert x["big"] and x["joke"] == "the birthday cake is on his head" and x["shows"].startswith("He throws. Then: It flies. Then: Gus wears the cake.") and "Touching" in x["shows"]


def test_a_beat_in_two_shots_begins_in_one_and_ends_in_the_other(sheet):
    s = planned()
    a = s["scenes"][0]["shots"].pop(2)
    s["scenes"][0]["shots"][2:2] = [dict(a, say="So he throws the cake at you,"), dict(a, say="and it lands on your head.")]
    one, two = beats.into(s, sheet)["scenes"][0]["shots"][2:4]
    assert "It flies" in one["shows"] and "wears" not in one["shows"] and two["shows"].startswith("Gus wears the cake") and one["beat"] == two["beat"] == 3
    assert [bool(x.get("big")) for x in (one, two)].count(True) == 1


def test_it_is_paid_for_once_and_never_stops_a_video(monkeypatch):
    vid = db.insert("videos", project_id=1, idea_id=1, key="k", title="t")
    asked = []
    monkeypatch.setattr(ask, "room", lambda n=1: (True, ""))
    monkeypatch.setattr(ask, "data", lambda *a, **k: asked.append(a) or SHEET)
    assert beats.plan(vid, STORY) == beats.plan(vid, STORY) and len(asked) == 1
    assert "beat" in beats.told(beats.plan(vid, STORY)) and beats.told(None) == ""

    def broken(*a, **k):
        raise RuntimeError("no")
    monkeypatch.setattr(ask, "data", broken)
    assert beats.plan(vid, STORY + " More.") is None
    options.save({"beats": 0})
    assert beats.plan(vid, STORY + " More.") is None


def test_no_calls_left_means_no_beats(monkeypatch):
    monkeypatch.setattr(ask, "room", lambda n=1: (False, "used up"))
    assert beats.plan(None, STORY) is None


# ---- the plan against the beats
def test_a_forgotten_person_joins_and_a_joke_between_two_is_never_one_face(sheet):
    a, _, c, _ = beats.mended(beats.into(planned(), sheet), sheet)["scenes"][0]["shots"]
    assert {q["who"] for q in a["cast"]} == {"gus", "boss"} and a["cast"][0]["spot"] != a["cast"][1]["spot"]
    assert c["camera"]["shot"] == "medium"


def test_what_the_story_brings_later_is_not_there_yet(sheet):
    s = planned()
    s["scenes"][0]["shots"][1]["things"] = [stage._thing({"kind": "cake", "spot": "left"}, stage.places()["street"]["spots"])]
    got = beats.into(s, sheet)
    assert any("before the story brings it" in t for t in beats.problems(got, sheet))
    assert beats.mended(got, sheet)["scenes"][0]["shots"][1]["things"] == []


def test_a_gesture_beside_the_big_joke_goes_back_to_the_planner(sheet):
    notes = beats.problems(beats.mended(beats.into(planned(), sheet), sheet), sheet)
    assert notes and "beat 3" in notes[0] and any("only has people standing" in t for t in notes) and not any("beat 5" in t for t in notes)


def test_the_wrong_place_is_noticed(sheet):
    s = planned()
    s["scenes"][1]["place"] = "office"
    assert any("happens in \"living_room\"" in t for t in beats.problems(beats.into(s, sheet), sheet))


def test_the_same_gesture_over_and_over_is_noticed():
    xs = [shot(f"line number {i}", "street", [person("gus", does="shrug")]) for i in range(8)]
    assert "shrug" in beats.repeated(script(("street", xs)))[0]


def test_a_new_picture_keeps_its_instruction_and_its_people(monkeypatch, sheet):
    s = beats.into(planned(), sheet)
    prompts = []
    monkeypatch.setattr(ask, "data", lambda p, *a, **k: prompts.append(p) or {"shots": [{"shot": 5, "cast": [person("boss", does="scream")], "camera": {"shot": "wide", "on": "boss"}}]})
    new = write.reshoot(s, {5: "nobody is hit"})["scenes"][1]["shots"][0]
    assert new["shows"] == s["scenes"][1]["shots"][0]["shows"] and new["beat"] == 5 and {c["who"] for c in new["cast"]} == {"boss", "gus"}
    assert "must_be_visible" in prompts[0] and "Pieces fall" in prompts[0]


# ---- from shot to shot
def carried(s):
    return [dict(x, place=q["place"], night=q["night"]) for q in stage.carry(s["scenes"]) for x in q["shots"]]


def test_the_phone_stays_at_the_ear_for_the_whole_call(sheet):
    """Cartoon 28, shots 16, 17 and 22: it was gone as soon as he cried or walked."""
    s = script(("street", [shot("He hugs his box", "street", [person("boss", does="carry", holds="parcel")]), shot("and calls you sobbing", "street", [person("boss", does="cry")]), shot("while he walks", "street", [person("boss", does="walk", holds="phone")]),
                           shot("and hangs up", "street", [person("boss")])]))
    for i in (1, 2):
        s["scenes"][0]["shots"][i]["on_phone"] = ["boss"]
    got = carried(s)
    for x in got[1:3]:
        p = stage.order(x, "street", False, 2.0, "x")["cast"][0]
        assert p["phone"] and p["holds"]["phone"] == "R" and p["holds"]["parcel"] == "L", "and the box is under the other arm, not vanished"
    assert [stage.order(x, "street", False, 2.0, "x")["cast"][0]["does"] for x in got[1:3]] == ["cry", "walk"]
    assert not got[3]["cast"][0].get("phone")


def test_two_phones_in_one_call_and_one_comes_out_of_the_pocket():
    """Cartoon 28, shot 15: Gus knelt on the pavement to pick his own phone up from the ground."""
    x = shot("and calls you, and you pull out your buzzing phone", "street", [person("gus", spot="left"), person("boss", spot="right")], action=[{"who": "gus", "do": "pick up", "what": "phone"}])
    x.update(on_phone=["boss"], must={"people": ["gus", "boss"], "things": ["phone"]})
    x = carried(script(("street", [x])))[0]
    o = stage.order(x, "street", True, 2.6, "x")
    gus, boss = (next(c for c in o["cast"] if c["who"] == w) for w in ("gus", "boss"))
    assert boss["phone"] and boss["holds"] == {"phone": "R"}
    low = min(row[1]["b"][2] if "b" in row[1] else 9 for row in gus["beats"]["R"] if isinstance(row[1], dict))
    assert low > .5 and "stool" not in [k["kind"] for k in o["objects"]] and abs(gus["at"][0] - boss["at"][0]) < 1.9


def test_picking_something_up_from_the_floor_still_goes_down():
    x = carried(script(("street", [shot("you pick up the phone from the ground", "street", [person("gus")], action=[{"who": "gus", "do": "pick up", "what": "phone"}])])))[0]
    assert next(o for o in stage.order(x, "street", False, 2.4, "x")["objects"] if o["kind"] == "phone")["at"][2] < .1


def test_who_is_stuck_in_the_window_is_stuck_on_its_other_side_too(sheet):
    """Cartoon 28, shots 31 and 32."""
    got = carried(planned())
    last = got[-1]
    assert any(a["do"] == "get stuck" and a.get("kept") for a in last["action"])
    o = stage.order(last, "living_room", True, 2.4, "x")
    assert o["wall"]["kind"] == "window" and next(c for c in o["cast"] if c["who"] == "gus")["beats"]["seat"]["kind"] == "stuck"


@pytest.mark.parametrize("say, does", [("You pop out and the boss breaks a vase", "stand"), ("The boss breaks a vase", "run")])
def test_the_words_or_the_legs_set_somebody_free(say, does):
    s = planned()
    x = s["scenes"][1]["shots"][0]
    x["say"], x["cast"][1]["does"] = say, does
    assert not any(a["do"] == "get stuck" for a in carried(s)[-1]["action"])


def test_a_memory_or_a_fear_changes_nothing_afterwards():
    a = shot("the kitchen is fine", "kitchen", [person("gus")])
    b = shot("imagine it on fire", "kitchen", [person("gus", mess=1)], things=[{"kind": "fire", "spot": "left"}])
    c = shot("but it isn't", "kitchen", [person("gus")])
    b["when"] = "imagined"
    got = carried(script(("kitchen", [a]), ("kitchen", [b]), ("kitchen", [c])))
    assert got[1]["things"] and not got[2]["things"] and not got[2]["cast"][0]["mess"]
    b["when"] = "now"
    assert carried(script(("kitchen", [a]), ("kitchen", [b]), ("kitchen", [c])))[2]["things"]


# ---- the camera
def test_who_has_to_be_seen_is_measured_also_in_an_action():
    x = carried(planned())[-1]
    x["must"] = {"people": ["gus", "boss"], "things": ["vase"]}
    o = stage.order(x, "living_room", True, 2.4, "x")
    fine = {"in": 1, "free": 1, "held": 0, "size": .3}
    seen = {"gus": fine, "boss": dict(fine, **{"in": 0}), "": {"thing vase": {"in": 1, "free": 1, "size": .2}}}
    assert any("boss has to be seen" in t for t, _, _ in basics.judge(x, o, seen, []))
    assert not any("boss" in t for t, _, _ in basics.judge(x, o, dict(seen, boss=fine), []))


def test_the_first_shot_keeps_both_when_both_have_to_be_seen():
    x = shot("Your boss thinks a creep follows him", "street", [person("gus", mood="worried"), person("boss", spot="right")], camera={"shot": "wide", "on": "gus"})
    assert stage.opening(x)["camera"].get("tight") and not stage.opening(dict(x, must={"people": ["gus", "boss"], "things": []}))["camera"].get("tight")


# ---- the eight marks
def marks(**low):
    return {"marks": {**dict.fromkeys(audit.MARKS, 9), **low}, "why": "he only stands there"}


def test_the_right_things_without_the_action_fail():
    assert audit.failed(marks(action=3)) == ["action"] and audit.failed(marks()) == []
    assert audit.failed(marks(comedy=2)) == [] and audit.failed(marks(comedy=2), big=True) == ["comedy"]
    assert audit.failed(marks(action=5, contact=4)) == [] and audit.failed(marks(action=5, contact=4), early=True) == ["contact", "action"]
    assert audit.told(marks(action=2), ["action"]).startswith("he only stands there; the action")


def test_marks_that_are_not_complete_are_left_out():
    rows = [{"shot": 1, "marks": [9] * 8}, {"shot": 2, "marks": [9] * 7}, {"shot": 9, "marks": [9] * 8}, {"shot": 3, "marks": dict.fromkeys(audit.MARKS, 12)}, None, {"shot": "x"}]
    got = audit.tidy({"audit": rows}, 3)
    assert set(got) == {1, 3} and got[3]["marks"]["action"] == 10 and audit.average(got)["object"] == 9.5 and audit.tidy([], 3) == {} == audit.average({})


def test_a_low_mark_breaks_a_test_picture_and_says_what_kind_it_is(monkeypatch, sheet, tmp_path):
    shots = [dict(x, seconds=2) for x in carried(beats.into(planned(), sheet))]
    seen = []
    monkeypatch.setattr(preview, "sheets", lambda *a, **k: [])
    monkeypatch.setattr(ask, "data", lambda p, *a, **k: seen.append(p) or {"broken": [], "audit": [{"shot": 3, "marks": [2, 5, 8, 8, 8, 8, 8, 8], "why": "nobody throws"}]})
    wrong, _, faults = preview.look(shots, {n: [] for n in range(1, 6)}, tmp_path)
    assert list(wrong) == [3] and "nobody throws" in wrong[3] and faults[3] == "plan" and '"instruction"' in seen[0] and "narration, action, character" in seen[0]
    assert diagnose.sort(wrong[3], None, faults[3]) == "plan" and "instruction" in diagnose.advice(wrong[3], None, "plan")[1]


@pytest.mark.parametrize("new, stays", [(9, True), (4, False)])
def test_a_repair_that_ruins_something_else_goes_back_with_the_reason(tmp_path, new, stays):
    s = planned()
    (tmp_path / "before" / "001").mkdir(parents=True)
    (tmp_path / "before" / "001" / "drawn.json").write_text("{}")
    meta = {"before": {"2": s["scenes"][0]["shots"][0]}, "first_look": {"score": 5, "ok": False, "problems": [], "audit": {"2": marks(action=2)}}}
    seen = {"score": 7, "ok": True, "problems": [], "repairs": [{"shot": 2, "better": True, "new": [], "serious": False}], "audit": {"2": marks(composition=new)}}
    _, look, good, bad = quality.settle(tmp_path, s, meta, seen)
    assert (good, bad) == (([2], []) if stays else ([], [2])) and ("composition" in str(look["put_back"])) is not stays


def test_the_same_picture_again_is_no_repair():
    x = dict(carried(planned())[0], trouble="")
    assert quality.same(x, json.loads(json.dumps(x))) and not quality.same(x, dict(x, camera=dict(x["camera"], shot="low")))


def test_frames_that_were_put_away_come_back(tmp_path):
    out = tmp_path / "shots" / "003"
    out.mkdir(parents=True)
    (out / "f0001.jpg").write_bytes(b"old")
    make._done(out / "drawn.json", "one", True)
    make._aside(tmp_path, out)
    assert not out.exists() and not make._fetched(tmp_path, out, "two", 1) and make._fetched(tmp_path, out, "one", 1) and (out / "f0001.jpg").read_bytes() == b"old"


def test_the_last_try_stays_only_when_it_measures_no_worse():
    a, b = planned(), planned()
    b["scenes"][0]["shots"][0]["camera"]["shot"], b["scenes"][0]["shots"][1]["camera"]["shot"] = "low", "low"
    lay = lambda s: [dict(x, trouble="gus is out of the picture" if s is b and i == 0 else "") for i, x in enumerate(q for r in s["scenes"] for q in r["shots"])]      # noqa: E731
    got = preview._measured(a, b, [1, 2], lay, {"project_id": 1})
    assert [x["camera"]["shot"] for x in got["scenes"][0]["shots"][:2]] == ["medium", "low"]


def test_what_a_shot_is_held_against_reaches_the_last_check(sheet):
    x = beats.into(planned(), sheet)["scenes"][0]["shots"][0]
    got = beats.asks(x)
    assert got["must_be_visible"] == ["gus", "boss", "phone"] and got["on_the_phone"] == ["boss"] and beats.asks({"say": "x"}) == {}
    assert action.plan(x) == []
