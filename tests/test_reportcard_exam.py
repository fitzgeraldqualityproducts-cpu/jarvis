"""The report card (what really came out in past cartoons) and the practice exam (the same shots again, counted)."""
import json

import pytest

from builder import db, exam, options, reportcard, stage


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    yield
    db.reset_connections()


def person(does="stand", holds=None, nxt=None):
    return {"who": "gus", "spot": "middle", "does": does, "holds": holds, "next": nxt}


def shot(action=(), cast=None, things=(), **more):
    return {"say": "x", "cast": cast or [person()], "things": [{"kind": k} for k in things], "action": [{"who": "gus", "do": d, "to": "door"} for d in action], **more}


def marks(action=8, contact=8, obj=8):
    return {"marks": {"narration": 8, "action": action, "character": 8, "object": obj, "contact": contact, "continuity": 8, "composition": 8, "comedy": 8, "position": 8, "framing": 8}}


def cartoon(shots, rows):
    return {"scenes": [{"place": "street", "night": False, "shots": shots}]}, {"audit": {str(i): r for i, r in enumerate(rows, 1)}}


def test_what_a_shot_asks_for():
    x = shot(["knock"], [person("kneel", "parcel", {"does": "cry"}), person("stand")], ["smoke"])
    assert reportcard.names(x) == {("action", "knock"), ("pose", "kneel"), ("pose", "cry"), ("thing", "parcel"), ("thing", "smoke")}
    assert reportcard.names(shot(cast=[person("stand")])) == set()          # standing says nothing
    kept = shot()
    kept["action"] = [{"who": "gus", "do": "smash", "kept": True}]          # what an earlier shot did and this one only still shows
    assert reportcard.names(kept) == set()


def test_well_mixed_and_badly():
    script, look = cartoon([shot(["knock"]), shot(["knock"]), shot(["knock"]), shot(["pat"]), shot(["pat"]), shot(["pat"]), shot(["pour"]), shot(["pull"]), shot(["pull"]), shot(["pull"]), shot(["pull"])],
                           [marks(), marks(), marks(9), marks(3), marks(8, 4), marks(5), marks(2), marks(), marks(3), marks(4), marks(7)])
    got = reportcard.card(reportcard.read(script, look))
    assert got[("action", "knock")] == ("well", 3, 3)
    assert got[("action", "pat")] == ("badly", 0, 3)                        # the hand that doesn't touch (contact 4) didn't work either
    assert got[("action", "pull")] == ("mixed", 2, 4)
    assert ("action", "pour") not in got                                    # once says nothing yet
    assert reportcard.wanted(reportcard.read(script, look))[0][:3] == ("action", "pat", 3)


def test_a_pose_isnt_blamed_for_a_missing_action_and_a_refused_plan_counts():
    rows = [shot(cast=[person("run")]) for _ in range(3)]
    script, look = cartoon(rows + [shot(refused=[{"do": "unfold the paper", "why": "no"}]) for _ in range(3)], [marks(3)] * 6)
    got = reportcard.card(reportcard.read(script, look))
    assert got[("pose", "run")][0] == "mixed"
    assert got[("action", "unfold")] == ("badly", 0, 3)


def test_things_go_by_the_object_mark():
    script, look = cartoon([shot(things=["vase"], cast=[person(holds="phone")]) for _ in range(3)], [marks(3, 3, 9)] * 3)
    got = reportcard.card(reportcard.read(script, look))
    assert got[("thing", "vase")][0] == got[("thing", "phone")][0] == "well"


def test_only_the_latest_checked_cartoons_count_and_the_lists_say_it():
    pid = db.insert("projects", name="t", created=0)
    old, _ = cartoon([shot(["pat"])] * 3, [])
    for i in range(3):                                                      # two old failures, one cartoon nobody marked shot by shot
        script, look = cartoon([shot(["pat"])] * 3, [marks(2)] * 3)
        db.insert("videos", project_id=pid, key=f"old{i}", script=json.dumps(script), meta=json.dumps({"look": look} if i else {"look": {"score": 7}}))
    for i in range(reportcard.LATEST):
        script, look = cartoon([shot(["pat"]), shot(["knock"])], [marks(), marks(2)])
        db.insert("videos", project_id=pid, key=f"new{i}", script=json.dumps(script), meta=json.dumps({"look": look}))
    got = reportcard.card()
    assert got[("action", "pat")] == ("well", 10, 10) and got[("action", "knock")] == ("badly", 0, 10)
    text = stage.menu()
    assert "comes out well: doing: pat (10 of 10)" in text and "rarely comes out: doing: knock (0 of 10)" in text
    options.save({"report_card": 0})
    assert "HOW IT REALLY CAME OUT" not in stage.menu()


def test_nothing_checked_yet_says_nothing():
    assert reportcard.menu() == "" and reportcard.card() == {}


def test_the_exams_cartoons_are_whole():
    got = exam.cases()
    assert len(got) >= 3
    for name, script, seconds in got:
        flat = [x for s in script["scenes"] for x in s["shots"]]
        assert len(flat) == len(seconds) and all(s > 0 for s in seconds), name
        said = exam.said(script, seconds)
        assert len(said["words"]) == sum(len(x["say"].split()) for x in flat) and abs(said["seconds"] - sum(seconds)) < .01
        assert not any(k in x for x in flat for k in ("fix", "trouble"))    # as they were planned, not as one run mended them
    assert [n for n, *_ in exam.cases(["33"])] == ["cartoon-33"]


def test_the_exam_plans_a_past_cartoon_like_a_new_one():
    name, script, seconds = exam.cases(["33"])[0]
    shots = exam.shots(script, seconds)
    assert len(shots) == len(seconds) and all(x["place"] and x["seconds"] > 0 for x in shots)
    assert abs(sum(x["seconds"] for x in shots) - sum(seconds)) < .2
    assert exam.unknown(dict(shots[0], place="ice hotel")) == 'the place "ice hotel"' and exam.unknown(dict(shots[0], things=[{"kind": "fish stick"}])) == 'the thing "fish stick"'


def test_a_glitch_fails_a_shot_whose_action_is_right():
    does, stands = shot(["knock"], camera={"shot": "medium"}), shot(camera={"shot": "medium"})
    assert exam.judge(does) == {"performed": [], "clean": []}
    assert exam.judge(does, "he stands beside the door", "acting") == {"performed": ["he stands beside the door"], "clean": []}
    assert exam.judge(does, "the smoke covers his face", "camera") == {"performed": [], "clean": ["the smoke covers his face"]}
    assert exam.judge(stands, "the wrong person", "plan")["clean"] == ["the wrong person"]      # nobody had to do anything: it's a flaw of the picture
    assert exam.judge(dict(does, trouble="gus's hand doesn't reach the door (40 cm away); gus's face is hidden"))["performed"] == ["gus's hand doesn't reach the door (40 cm away)"]
    assert exam.judge(does, failed="KeyError")["performed"]
    assert exam.judge(dict(stands, trouble="nobody is seen doing it: the words say somebody does \"pour\""))["performed"]
    rows = [dict(case="a", shot=1, asks=True, big=True, performed=[], clean=["x"]), dict(case="a", shot=2, asks=True, big=False, performed=[], clean=[]),
            dict(case="a", shot=3, asks=False, big=False, performed=[], clean=[]), dict(case="a", shot=4, asks=True, big=True, left="no drawing")]
    assert exam.counts(rows) == {"shots": 3, "performed": [2, 2], "clean": [2, 3], "big": [0, 1], "both": [2, 3]}


def test_a_fix_that_breaks_a_shot_is_told():
    row = lambda n, wrong: dict(case="a", shot=n, say="s", asks=True, big=False, performed=[wrong] if wrong else [], clean=[])      # noqa: E731
    before = {"rows": [row(1, "no pour"), row(2, ""), row(3, "")], "looked": True}
    now = {"rows": [row(1, ""), row(2, "hand in the air"), row(3, "")], "looked": True}
    before["counts"], now["counts"] = exam.counts(before["rows"]), exam.counts(now["rows"])
    assert exam.compare(before, now) == ([("a", 1, "no pour")], [("a", 2, "hand in the air")])
    text = exam.told(now, before)
    assert "Now right: 1. Now wrong: 1" in text and "- a shot 2: hand in the air" in text


def joke(words, state, fault="", wrong="", shows=""):
    return {"words": words, "joke": "j", "state": state, "fault": fault, "wrong": wrong, "shows": shows}


def test_a_dropped_story_teaches_the_next_one():
    pid = db.insert("projects", name="t", created=0)
    assert reportcard.lessons() == ""
    lost = [joke("thirty adults pile on top of you", "open", "relationship", "A lump on a bed. Nobody piles on.", "gus sleep; crowd; bed"),
            joke("so you crawl after her", "open", "relationship", "Two people peek over a bed.", "gus crawl; bed"),
            joke("your wife tiptoes in through the window", "open", "camera", "A tiny figure far back.", "wife sneak"), joke("you rip off the blanket", "simpler", shows="gus pull; bed")]
    for i in range(3):
        db.insert("videos", project_id=pid, key=f"d{i}", state="rejected", meta=json.dumps({"not_shown": "5 of 8", "drawable": {"story": "s", "jokes": lost}}))
    text = reportcard.lessons()
    assert "9 of 12 couldn't be understood" in text and "3 of those stories were dropped for it" in text
    assert text.index("6 times: two things that had to be joined") < text.index("3 times: it was there, but hidden")
    assert '"thirty adults pile on top of you" -> A lump on a bed. Nobody piles on.' in text
    got = reportcard.card()                                                 # and what they were planned with counts like a shot of a finished cartoon
    assert got[("pose", "crawl")][1:] == (0, 3) and got[("thing", "bed")] == ("badly", 3, 9) and got[("pose", "pull")] == ("well", 3, 3)
    assert "WHY BIG MOMENTS FAILED" in stage.menu() and "WHY BIG MOMENTS FAILED" in stage.menu(new=True)
    options.save({"report_card": 0})
    assert "WHY BIG MOMENTS FAILED" not in stage.menu()


def test_a_finished_cartoons_test_pictures_arent_counted_twice():
    pid = db.insert("projects", name="t", created=0)
    script, look = cartoon([shot(["knock"])] * 4, [marks()] * 4)
    db.insert("videos", project_id=pid, key="f", script=json.dumps(script), meta=json.dumps({"look": look, "drawable": {"story": "s", "jokes": [joke("w", "open", "acting", "x", "gus knock on door")] * 4}}))
    assert reportcard.card()[("action", "knock")] == ("well", 4, 4)
    assert "4 of 4 couldn't be understood" in reportcard.lessons()          # but why they weren't clear is still told


def test_the_exam_can_have_the_same_words_planned_again(monkeypatch):
    from builder import beats, write
    db.insert("projects", name="t", created=0)
    name, script, seconds = exam.cases(["33"])[0]
    old = [x for s in script["scenes"] for x in s["shots"]]
    asked = {}

    def planner(p, title, story, plot, beat, video_id, moments, sheet, learn_new=True):
        asked.update(story=story, learn_new=learn_new, sheet=sheet)
        first = dict(old[0], say=old[0]["say"] + " " + old[1]["say"])          # today's planner cuts elsewhere: the first two shots are one
        scenes = [dict(script["scenes"][0], shots=[first])] + [dict(s, shots=[x for x in s["shots"] if x is not old[0] and x is not old[1]]) for s in script["scenes"]]
        return {"title": title, "scenes": [s for s in scenes if s["shots"]]}
    monkeypatch.setattr(write, "shots", planner)
    monkeypatch.setattr(beats, "plan", lambda video_id, story, moments, beat, model: {"beats": []})
    new = exam.replanned(script, lambda s: None)
    assert asked["learn_new"] is False and asked["story"].split() == [w for x in old for w in x["say"].split()] and asked["sheet"] == {"beats": []}
    shots = exam.shots(script, seconds, planned=new)
    assert len(shots) == len(old) - 1 and abs(sum(x["seconds"] for x in shots) - sum(seconds)) < .2
    assert abs(shots[0]["seconds"] - (seconds[0] + seconds[1])) < .25           # timed by the old voice: as long as the two it replaces
    monkeypatch.setattr(write, "shots", lambda *a, **k: {"title": "t", "scenes": [dict(script["scenes"][0], shots=[dict(old[0], say="other words")])]})
    with pytest.raises(RuntimeError):
        exam.replanned(script, lambda s: None)


def test_a_fresh_exam_compares_counts_only():
    row = lambda n, wrong: dict(case="a", shot=n, say="s", asks=True, big=False, performed=[wrong] if wrong else [], clean=[])      # noqa: E731
    before = {"rows": [row(1, "no pour"), row(2, "")], "looked": True, "fresh": True}
    now = {"rows": [row(1, ""), row(2, ""), row(3, "x")], "looked": True, "fresh": True}
    before["counts"], now["counts"] = exam.counts(before["rows"]), exam.counts(now["rows"])
    text = exam.told(now, before)
    assert "planned afresh" in text and "actions 1 -> 2" in text and "only the counts compare" in text and "Now right" not in text
