"""Only stories that can be shown are made (showable.py). Cartoon 30 was about a drill nobody could draw, and most of its big jokes weren't clear in the test pictures; it was recorded and drawn anyway."""
import pytest

from builder import ask, db, artist, showable, stage, worker, write


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    yield
    db.reset_connections()


@pytest.fixture
def channel():
    pid = db.insert("projects", name="t", created=0)
    ideas = [db.insert("ideas", project_id=pid, title=t, hook="h", angle="a", category=t, rating=r) for t, r in (("Drill", 9), ("Suit", 8), ("Lid", 7), ("Boss", 6.5), ("Toast", 6))]
    return pid, ideas


def tried(name, state="failed", kind="thing", tries=2, score=5):
    return db.insert("drawings", kind=kind, name=name, look="x", state=state, tries=tries, score=score, notes=[])


def line(joke, *needs, **more):
    return {"joke": joke, "steps": ["x"], "ending": "y", "needs": showable.needs(list(needs)), **more}


def jokes_of(vid, *states):
    db.merge_meta(vid, drawable={"story": "S", "jokes": [{"words": f"w{i}", "state": s} for i, s in enumerate(states)]})


def test_a_giant_drill_is_a_drill():
    tried("power drill")
    assert showable.can("drill") is False and showable.can("giant drill") is False
    assert showable.can("couch") is True and showable.can("living_room") is True and showable.can("gus") is True
    assert showable.can("cement mixer") is None                       # nobody tried yet


def test_a_drawing_that_worked_later_counts(monkeypatch):
    tried("coffin lid")
    tried("drill", state="wanted", tries=1)
    assert showable.can("drill") is False
    monkeypatch.setattr(artist, "ready", lambda kind: {"big drill": {}} if kind == "thing" else {})
    assert showable.can("drill") is True and showable.can("lid") is False


def test_what_he_failed_at_until_cartoon_30():
    for kind, name in (("thing", "burnt pan"), ("thing", "hood phone"), ("thing", "coffin lid"), ("thing", "giant drill"), ("thing", "drill truck"), ("person", "giant arm man"), ("place", "wrecked lobby")):
        tried(name, kind=kind, state="wanted", tries=1)
    assert [showable.can(n) for n in ("drill", "drill truck", "lid", "burnt pan", "wrecked lobby")] == [False] * 5
    assert [showable.can(n) for n in ("pan", "frying pan", "phone", "fire truck")] == [True] * 4      # one odd version of a thing says nothing about the thing
    assert showable.can("delivery man") is None


def test_the_lists_say_what_no_story_may_need():
    assert "TRIED" not in stage.menu(new=True)
    tried("drill")
    tried("cement mixer", state="wanted", tries=0)                    # only wished for
    assert "TRIED, AND IT CAN'T BE DRAWN: drill." in stage.menu(new=True) and "TRIED" not in stage.menu()


def test_a_storyline_that_needs_what_cannot_be_drawn_is_out(channel):
    tried("drill")
    vid = worker.new_video(channel[0])
    plot = showable.ready(vid, {"lines": [line("tunnel", "giant drill"), line("couch", "couch")]})
    assert [x["joke"] for x in plot["lines"]] == ["couch"] and db.video(vid)["meta"]["plan"] == plot
    assert showable.ready(vid, plot) is plot                          # settled


def test_one_that_holds_together_goes_before_one_that_is_only_easy_to_draw(channel, monkeypatch):
    monkeypatch.setattr(artist, "learn", lambda ids, *a, **k: [db.update("drawings", i, state="ready", tries=1, score=8, recipe={}) for i in ids])
    monkeypatch.setattr(artist, "ready", lambda kind: {r["name"]: {} for r in db.q("SELECT * FROM drawings WHERE state='ready' AND kind=?", kind)})
    vid = worker.new_video(channel[0])
    plot = showable.ready(vid, {"lines": [line("mixer", "cement mixer"), line("senseless", "couch", weak=True)]})
    assert plot["lines"][0]["joke"] == "mixer"


def test_what_nobody_tried_is_learned_before_a_word_is_written(channel, monkeypatch):
    asked = []

    def learn(ids, beat, keep, video_id):
        asked.append([db.one("SELECT name FROM drawings WHERE id=?", i)["name"] for i in ids])
        for i in ids:
            db.update("drawings", i, tries=1, score=4)
        return []
    monkeypatch.setattr(artist, "learn", learn)
    vid = worker.new_video(channel[0])
    plot = {"lines": [line("tunnel", {"kind": "thing", "name": "drill", "look": "a big drill"}), line("wall", {"kind": "thing", "name": "drill", "look": "x"}, "couch")]}
    with pytest.raises(showable.NotShown, match="drill"):
        showable.ready(vid, plot)
    assert asked == [["drill"]]
    with pytest.raises(showable.NotShown):                            # after a restart: nothing is learned or paid for again
        showable.ready(vid, db.video(vid)["meta"]["plan"])
    assert asked == [["drill"]]


def test_what_could_not_be_tried_never_drops_a_story(channel, monkeypatch):
    monkeypatch.setattr(artist, "learn", lambda *a, **k: [])          # no calls left, no Blender
    vid = worker.new_video(channel[0])
    plot = showable.ready(vid, {"lines": [line("mixer", {"kind": "thing", "name": "cement mixer", "look": "x"})]})
    assert plot["lines"][0]["joke"] == "mixer"
    for states in ((), ("untested",) * 5, ("open",)):
        jokes_of(vid, *states)
        showable.seen(vid, {"story": "S"})
    jokes_of(vid, "open", "open", "open")
    showable.seen(vid, {"story": "another story than the one that was tried out"})
    assert showable.ready(vid, {}) == {} and showable.ready(vid, None) is None


def test_cartoon_27_is_made_and_26_and_28_to_30_are_not(channel):
    """How their big moments really ended: 27 got 7 of 10 for its pictures, the others 6, 5, 4 and 4."""
    vid = worker.new_video(channel[0])
    jokes_of(vid, *["shown"] * 4, *["open"] * 4)
    showable.seen(vid, {"story": "S"})
    for shown, of in ((1, 7), (0, 8), (1, 7), (2, 9)):
        jokes_of(vid, *["shown"] * shown, *["open"] * (of - shown))
        with pytest.raises(showable.NotShown, match=f"{of - shown} of its {of} big moments"):
            showable.seen(vid, {"story": "S"})


def _writes(monkeypatch, *how):
    how = list(how)

    def write_it(vid, beat):
        if how.pop(0):
            raise showable.NotShown("I can't draw a drill")
    monkeypatch.setattr(write, "write", write_it)


def test_the_next_idea_gets_its_turn(channel, monkeypatch):
    pid, ideas = channel
    _writes(monkeypatch, True, False)
    first = worker.new_video(pid)
    worker._video(first, lambda s: None)
    old, new = db.video(first), db.one("SELECT * FROM videos ORDER BY id DESC LIMIT 1")
    assert old["state"] == "rejected" and "drill" in old["note"] and new["title"] == "Suit" and new["state"] == "writing"
    assert db.video(new["id"])["meta"]["instead_of"] == [first] and db.one("SELECT status FROM ideas WHERE id=?", ideas[0])["status"] == "used"
    worker._video(new["id"], lambda s: None)
    assert db.video(new["id"])["state"] == "making"


def test_after_three_in_a_row_it_stops_and_says_so(channel, monkeypatch):
    _writes(monkeypatch, True, True, True)
    worker.new_video(channel[0])
    for _ in range(3):
        worker._video(db.one("SELECT MAX(id) i FROM videos")["i"], lambda s: None)
    assert [r["state"] for r in db.q("SELECT state FROM videos")] == ["rejected"] * 3
    assert "3 stories in a row" in db.one("SELECT msg FROM log WHERE level='tell' ORDER BY id DESC")["msg"]


def test_a_stop_meanwhile_starts_nothing_new(channel, monkeypatch):
    vid = worker.new_video(channel[0])
    monkeypatch.setattr(write, "write", lambda v, b: db.update("videos", v, state="rejected") or (_ for _ in ()).throw(showable.NotShown("x")))
    worker._video(vid, lambda s: None)
    assert db.one("SELECT COUNT(*) n FROM videos")["n"] == 1


def test_it_can_be_switched_off(channel, monkeypatch):
    from builder import options
    options.save({"only_shown": 0})
    tried("drill")
    vid = worker.new_video(channel[0])
    jokes_of(vid, "open", "open", "open")
    showable.seen(vid, {"story": "S"})
    assert showable.ready(vid, {"lines": [line("tunnel", "drill")]})["lines"][0]["joke"] == "tunnel" and showable.refused() == ""


def test_a_good_idea_that_cannot_be_shown_is_dropped(channel, monkeypatch):
    pid, ideas = channel
    db.update("projects", pid, concept={k: "x" for k in ("name", "niche", "audience", "categories", "personality", "video_format", "series")})
    score = lambda d: {"relatable": 9, "rule": 9, "ending": 9, "drawable": d}      # noqa: E731
    monkeypatch.setattr(ask, "data", lambda *a, **k: {"ideas": [{"id": i, "repeats": "", "why": "", "scores": score(3 if n == 0 else 7)} for n, i in enumerate(ideas)]})
    assert write.rate(pid) == 4 and db.one("SELECT status FROM ideas WHERE id=?", ideas[0])["status"] == "dropped"


def test_the_plan_names_what_each_storyline_needs(channel, monkeypatch):
    assert showable.needs(["Drill!", {"kind": "person", "name": "clown", "look": " a  clown "}, {"kind": "touch", "name": "hug"}, None, 3, "drill"]) == [
        {"kind": "thing", "name": "drill", "look": ""}, {"kind": "person", "name": "clown", "look": "a clown"}]
    assert showable.needs("x") == [] and '"needs"' in write.PLAN_PROMPT
