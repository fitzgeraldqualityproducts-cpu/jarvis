"""Connor's picks of 2027-01-01: A short cartoons, B the odds of a storyline from how the same things really came out, C his own marks held against the last check's."""
import http.client
import json
import threading

import pytest

from builder import api, blueprint, db, marks, odds, options, reportcard, simple, video_dir


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    yield
    db.reset_connections()


# ---- A: short cartoons
def test_a_story_is_written_for_45_seconds_until_the_setting_says_otherwise():
    bp = {"production": {"seconds": 80.0, "words": 253, "pace": 3.3}}
    p = blueprint.numbers(bp)
    assert p["seconds"] == 45 and p["words"] == round(45 * blueprint.PACE * .96) and bp["production"]["seconds"] == 80.0      # the blueprint itself keeps its length
    assert blueprint.numbers({"production": {"seconds": 30.0}})["seconds"] == 30.0                                            # a format that is shorter still stays as short
    assert "A SHORT CARTOON" in simple.plan_note() and "at most THREE steps" in simple.plan_note() and "about 45 seconds" in simple.story_note()
    assert options.save({"short_seconds": 0})["short_seconds"] == 0                                                            # the way back, on the page's settings
    assert blueprint.numbers(bp)["seconds"] == 80.0 and blueprint.numbers(bp)["words"] == round(80 * blueprint.PACE * .96)
    assert "SHORT CARTOON" not in simple.plan_note() + simple.story_note() and "KEEP IT SMALL" in simple.plan_note()
    assert options.save({"short_seconds": 500})["short_seconds"] == 90


def test_a_short_cartoon_has_five_beats_that_carry_the_joke_and_a_story_told_in_about_eighteen_pictures():
    from builder import beats
    comedy = {"problem": 3, "first_joke": 2, "escalation": [6, 12, 13], "biggest_joke": 17, "consequence": 18, "payoff": 24}      # cartoon 81's
    assert simple.shots() == 17 and simple.big(8) == 5 and beats.important(comedy) == [2, 3, 17, 18, 24]
    assert "about 17 things to see" in simple.story_note() and "ONE THING" in simple.plan_note()
    options.save({"short_seconds": 0})
    assert simple.big(8) == 8 and beats.important(comedy) == [2, 3, 6, 12, 13, 17, 18, 24] and "things to see" not in simple.story_note()


def test_ideas_are_thought_up_and_rated_for_gus_mostly_alone_and_the_smaller_one_is_made_first():
    from builder import write
    assert "gus mostly ALONE with ONE thing" in simple.idea_note() and "about 45 seconds" in simple.idea_note() and "gets 5 at most for drawable" in simple.rate_note()
    pid = db.insert("projects", name="Gus")
    crowd = db.insert("ideas", project_id=pid, title="The boss, the cop and the mailman all want a hug", hook="Your boss hugs you", angle="then the cop does", category="work", rating=8.0)
    alone = db.insert("ideas", project_id=pid, title="Your toaster won't let go of the bread", hook="You pull", angle="it pulls back", category="home", rating=7.0)
    assert simple.idea_cost(db.one("SELECT * FROM ideas WHERE id=?", crowd)) == 2 * simple.IDEA_COST and simple.idea_cost(db.one("SELECT * FROM ideas WHERE id=?", alone)) == 0
    assert [r["id"] for r in write.waiting(pid)] == [alone, crowd]
    options.save({"solo": 0})
    assert [r["id"] for r in write.waiting(pid)] == [crowd, alone] and simple.idea_note() == "" and simple.rate_note() == ""


def test_the_one_thing_is_solid():
    flood = {"joke": "he hides a smell", "steps": ["Gus opens every tap and the water rises", "Gus paddles through the flood on the couch", "Gus pushes the couch out of the door"], "ending": "the smell is still there"}
    candle = {"joke": "he can't blow out the candle", "steps": ["Gus blows at the candle", "Gus sits on the candle", "Gus carries the candle out"], "ending": "it is a birthday cake"}
    assert simple.shapeless("The water rises, it smells, more water") == ["water", "smells"] and simple.shapeless("a candle on the couch") == []
    assert simple.shape_cost(flood) == round(simple.SHAPELESS_COST * 4 / 5, 1) and simple.shape_cost(candle) == 0 and simple.cost(flood) - simple.cost(candle) == simple.shape_cost(flood)
    assert "The ONE thing is SOLID" in simple.plan_note() and "The ONE thing is SOLID" in simple.idea_note() and "no shape" in simple.rate_note()
    assert simple.idea_cost({"title": "You Flood the House to Hide a Smell", "hook": "x", "angle": "y"}) == simple.IDEA_SHAPELESS
    options.save({"simple": 0})
    assert simple.shape_cost(flood) == 0


def test_a_rating_never_ends_without_small_ideas_and_counts_heads_itself(monkeypatch):
    from builder import write
    pid = db.insert("projects", name="Gus", blueprint={"subject": "x"})
    monkeypatch.setattr(write.concept, "text", lambda p: "Gus")
    monkeypatch.setattr(write.stage, "menu", lambda new=False: "")
    monkeypatch.setattr(write, "_taken", lambda *a: "")
    monkeypatch.setattr(write, "not_shown", lambda *a: "")
    add = lambda title, hook="You pull": db.insert("ideas", project_id=pid, title=title, hook=hook, angle="it gets worse", category="home")      # noqa: E731
    suitcase, tape, boots, scale, crowd, flood = add("Your Suitcase Is One Pound Over"), add("One Strip of Tape"), add("New Boots"), add("The Scale"), \
        add("The Whole Office Wants a Hug", "Your boss, the cop and the mailman line up"), add("You Flood the House to Hide a Smell")
    marks = {suitcase: (8, 5), tape: (7, 5), boots: (7, 5), scale: (6.5, 5), crowd: (9, 8), flood: (8, 5)}
    monkeypatch.setattr(write.ask, "data", lambda *a, **k: {"ideas": [{"id": i, "repeats": "", "why": "fine", "scores": {"relatable": n, "rule": n, "ending": n, "drawable": d}} for i, (n, d) in marks.items()]})
    assert write.rate(pid) == 3
    state = {r["id"]: r["status"] for r in db.q("SELECT id, status FROM ideas")}
    assert [i for i in state if state[i] == "new"] == [suitcase, tape, boots]                       # three small ones stay though "drawable" was 5; the fourth, the crowd and the flood go
    saved = db.get("idea_ratings")
    assert saved[str(crowd)]["dropped"] == "too many people" and saved[str(crowd)]["people"] == ["boss", "cop", "mailman"] and saved[str(tape)]["kept_as_small"] and not saved[str(suitcase)]["kept_as_small"] and saved[str(flood)]["drawable"] == 5
    lines = [r["msg"] for r in db.q("SELECT msg FROM log ORDER BY id")]
    assert any("3 stay" in t and "Kept though rated hard to show" in t for t in lines) and any(t.startswith("Dropped:") and "too many people" in t for t in lines)
    assert "things to be handled" not in simple.rate_note() and "costs nothing" in simple.rate_note()


# ---- B: the odds
def shot(do, what=None, to=None, cast=("gus",), things=()):
    return {"action": [{"who": "gus", "do": do, "what": what, "to": to}], "cast": [{"who": w, "does": "stand"} for w in cast], "things": [{"kind": t} for t in things]}


def row(action, contact=9):
    return {"marks": {"narration": 8, "action": action, "character": 9, "object": 9, "contact": contact, "continuity": 8, "composition": 8, "comedy": 7, "position": 8, "framing": 8}}


def cartoon(rows):
    """(script, look) from [(shot, marks row)]."""
    return {"scenes": [{"shots": [s for s, _ in rows]}]}, {"audit": {str(n): r for n, (_, r) in enumerate(rows, 1)}}


def test_an_action_is_counted_by_what_it_is_done_to():
    assert odds.pairs(shot("sit", to="couch")) == {"sit couch"} and odds.pairs(shot("poke", to="wife", cast=("gus", "wife"))) == {"poke somebody"}
    assert odds.pairs({"action": [{"do": "slam", "to": "door", "kept": True}]}) == set() and odds.pairs({"action": None}) == set()
    rows = [(shot("sit", to="couch"), row(9))] * 4 + [(shot("sit", to="bed"), row(3))] * 3 + [(shot("lift", what="table"), row(2))] * 2
    counted = odds.read(*cartoon(rows))
    assert counted == {"sit couch": [True] * 4, "sit bed": [False] * 3, "lift table": [False] * 2}
    card = odds.card(counted)
    assert card == {"sit couch": ("well", 4, 4), "sit bed": ("badly", 0, 3)}                                                   # two shots say nothing yet
    text = odds.lines(counted)
    assert "comes out well: sit couch (4 of 4)" in text and "rarely comes out: sit bed (0 of 3)" in text and "lift" not in text
    assert odds.lines({"lift table": [False] * 2}) == ""


def test_a_storyline_that_stands_on_what_rarely_comes_out_ranks_lower():
    script, look = cartoon([(shot("sit", to="couch", things=("couch",)), row(9))] * 4 + [(shot("sit", to="bed", things=("bed",)), row(3))] * 3 + [(shot("slam", to="door", things=("door",)), row(2, contact=2))] * 3)
    cards = (odds.card(odds.read(script, look)), reportcard.card(reportcard.read(script, look)))
    couch = {"joke": "he can't get up", "steps": ["Gus sits on the couch and sinks in", "Gus waves at the window"], "ending": "he stays"}
    bed = {"joke": "he can't get up", "steps": ["Gus sits on the bed and sinks in", "Gus slams the door behind him"], "ending": "he stays"}
    assert odds.cost(couch, cards) == 0 and odds.told(couch, cards) == ""                                                      # "sit" alone is hit and miss here; on the couch it comes out
    assert odds.weak(bed, cards)[:2] == [["sit bed"], ["slam door"]]
    assert odds.cost(bed, cards) == odds.COST / 2 and odds.told(bed, cards) == "2 of its 4 steps stand on what rarely comes out (sit bed, slam door)"
    assert odds.cost({"joke": "", "steps": [], "ending": ""}, cards) == 0


def test_the_card_by_pair_reads_the_finished_cartoons_and_can_be_switched_off():
    pid = db.insert("projects", name="Gus")
    script, look = cartoon([(shot("sit", to="bed", things=("bed",)), row(3))] * 3)
    db.insert("videos", project_id=pid, key="k", state="held", script=script, meta={"look": look})
    assert odds.count() == {"sit bed": [False] * 3} and "sit bed (0 of 3)" in odds.lines() and "sit bed (0 of 3)" in reportcard.menu()
    line = {"joke": "x", "steps": ["Gus sits on the bed"], "ending": "y"}
    assert odds.rate([line]) == [(round(odds.COST / 3, 1), "1 of its 3 steps stand on what rarely comes out (sit bed)")]
    assert "Nothing that is done to a thing or to a person has come out well three times yet" in odds.lines() and odds.hands() == ((0, 3), (0, 0))
    alone = {"action": None, "cast": [{"who": "gus", "does": "cheer"}], "things": []}
    script, look = cartoon([(shot("sit", to="bed"), row(3))] * 15 + [(shot("sit", to="couch"), row(9))] * 5 + [(alone, row(8))] * 16 + [(alone, row(2))] * 4)
    db.insert("videos", project_id=pid, key="k2", state="held", script=script, meta={"look": look})
    assert odds.hands() == ((5, 23), (16, 20))
    assert "came out 5 times in 23, a shot without that 16 times in 20" in odds.lines() and "tell the same trouble with a pair that comes out well" in odds.lines()
    options.save({"odds": 0})
    assert odds.cost(line) == 0 and odds.lines() == "" and odds.rate([line]) == [(0, "")] and "BY WHAT IT IS DONE TO" not in reportcard.menu()


# ---- C: Connor's marks
META = {"shots": [{"from": 0.0, "seconds": 1.0, "say": "one"}, {"from": 1.0, "seconds": 1.0, "say": "two"}, {"from": 2.0, "seconds": 1.0, "say": "three"}],
        "report": {"shots": 3, "passed": 1, "problems": [{"shot": 1, "ok": False, "wrong": "he floats above the couch", "words": "one"}, {"shot": 2, "ok": True, "wrong": "a small flaw", "words": "two"},
                                                         {"shot": 3, "ok": False, "wrong": "nobody points", "words": "three"}]}}


def held(tmp_path=None, film=False):
    pid = db.insert("projects", name="Gus")
    vid = db.insert("videos", project_id=pid, key="k", state="held", title="Doorbell", meta=META, path="x" if film else None)
    if film:
        import cv2
        import numpy as np
        out = cv2.VideoWriter(str(video_dir(vid) / "video.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 10, (90, 160))
        for i in range(30):
            out.write(np.full((160, 90, 3), i * 8, np.uint8))
        out.release()
    return vid


def test_his_marks_are_held_against_the_last_checks():
    vid = held()
    assert marks.checked(META) == {1: False, 2: True, 3: False} and marks.told(marks.compare(META)) == ""
    assert marks.mark(vid, 1, True) == "You: 1 of 1 good. Jarvis's check on the same shots: 0 of 1. You agree on 0. He failed 1 you liked. 2 still to mark."
    marks.mark(vid, 2, False)
    said = marks.mark(vid, 3, False)
    assert said == "You: 1 of 3 good. Jarvis's check on the same shots: 1 of 3. You agree on 1. He failed 1 you liked. He passed 1 you didn't."
    c = marks.compare(db.video(vid)["meta"])
    assert c["strict"] == [1] and c["mild"] == [2] and c["why"] == {1: "he floats above the couch"} and c["agree"] == 1
    text = marks.report()
    assert "shot 1: he liked it; the check wrote: he floats above the couch" in text and "All together: 1 of 3 shots the same (33%); the check was stricter than Connor in 1 and milder in 1." in text
    assert "1 of 2 good" in marks.mark(vid, 3, None) and "3" not in db.video(vid)["meta"]["marks"]                           # a mark can be taken back
    with pytest.raises(ValueError):
        marks.mark(vid, 9, True)
    assert marks.compare({"shots": META["shots"], "marks": {"1": True}})["compared"] == 0                                     # a cartoon the check never looked at: only his own count
    assert "No cartoon has been marked yet" in marks.report([])


def test_the_page_shows_every_shot_and_takes_the_marks(tmp_path, monkeypatch):
    import display
    monkeypatch.setattr(api, "_report", lambda r: None)                                                                       # the report's own sentences aren't what is tested here
    vid = held(film=True)
    assert api._video(vid)["marking"] == {"shots": 3, "marks": {}, "told": ""}
    srv = display._QuietServer(("127.0.0.1", 0), display._Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        def ask(path, body=None):
            c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=20)
            c.request("POST" if body else "GET", path, body, {"X-Jarvis-Token": display.TOKEN, "Content-Type": "application/json"})
            r = c.getresponse()
            out = r.status, r.read(), r.headers.get("Content-Type")
            c.close()
            return out
        code, picture, kind = ask(f"/cartoons/shot/{vid}/2")
        assert code == 200 and kind == "image/jpeg" and picture[:2] == b"\xff\xd8"
        import cv2
        import numpy as np
        seen = cv2.imdecode(np.frombuffer(picture, np.uint8), 1)
        assert seen.shape[0] == marks.HIGH and seen.shape[1] == 3 * round(90 * marks.HIGH / 160)                              # start, middle and end, side by side
        assert seen[:, :100].mean() < seen[:, -100:].mean()                                                                   # in the order they happen
        assert (video_dir(vid) / "marks" / "002.jpg").is_file()
        assert ask(f"/cartoons/shot/{vid}/9")[0] == 404 and ask("/cartoons/shot/999/1")[0] == 404
        answer = json.loads(ask("/cartoons/action", json.dumps({"action": "mark", "video": vid, "shot": 2, "good": True}).encode())[1])
        assert answer["ok"] and answer["message"].startswith("You: 1 of 1 good.")
        assert api._video(vid)["marking"]["marks"] == {"2": True}
        assert json.loads(ask("/cartoons/action", json.dumps({"action": "mark", "video": vid, "shot": 2, "good": None}).encode())[1])["message"] == "Mark taken back."
        assert not json.loads(ask("/cartoons/action", json.dumps({"action": "mark", "video": vid, "shot": 7, "good": True}).encode())[1])["ok"]
    finally:
        srv.shutdown()
        srv.server_close()


def test_ideas_are_asked_for_big_body_actions_not_talk():
    from builder import simple
    note, rate = simple.idea_note(), simple.rate_note()
    assert "WHOLE BODY DOES" in note and "knocking" in note and "can't be the one that acts" in note
    assert "SAID" in rate and "at most" not in rate.split("An idea whose funny moments")[1], "no new cap on a score: a cap is a hard rule where the code has a pass mark"
