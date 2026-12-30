"""The cartoon maker keeps going by itself (2026-12-28): a mistake in its own code costs a rehearsal or a repair, not the cartoon; ideas that
can't be drawn never reach the writer; ideas don't run out; and its Claude calls are counted on their own."""
import json
import time

import pytest

from builder import ask, db, make, options, showable, worker, write
from studio import claude, jobs
from tests.test_builder import STORY, _brain, _made, _project, fresh, studio_box  # noqa: F401


def _shots(vid):
    said = {"seconds": 6.0, "words": [[i * .3, i * .3 + .25, w] for i, w in enumerate(write.spoken(db.video(vid)["script"]).split())]}
    return make.timeline(db.video(vid)["script"], said, 15)


# ------------------------------------------------------------------------------------------ a mistake in the code
def test_a_rehearsal_that_breaks_costs_the_rehearsal_and_says_where(monkeypatch, tmp_path):
    vid = _made(monkeypatch)

    def broken(shots, folder, beat=None):
        raise KeyError("L")
    monkeypatch.setattr(make, "_rehearse", broken)
    shots, changed = make.rehearse(_shots(vid), tmp_path)
    assert len(shots) == len(_shots(vid)) and changed == []
    told = db.one("SELECT msg FROM log ORDER BY id DESC LIMIT 1")["msg"]
    assert "The rehearsal broke" in told and "KeyError" in told and "test_builder_autonomy.py line" in told


def test_a_stop_or_used_up_calls_is_never_swallowed_as_a_broken_bonus(monkeypatch, tmp_path):
    vid = _made(monkeypatch)

    def stopped(shots, folder, beat=None):
        raise jobs.Interrupted("you stopped it")
    monkeypatch.setattr(make, "_rehearse", stopped)
    with pytest.raises(jobs.Interrupted):
        make.rehearse(_shots(vid), tmp_path)


def test_a_shot_whose_notes_cant_be_written_is_drawn_simpler(monkeypatch, tmp_path):
    vid = _made(monkeypatch)
    shots, real = _shots(vid), make._told
    first = next(i for i, x in enumerate(shots) if make.plainer(x))

    def told(x):
        if not x.get("skipped"):
            raise TypeError("can only concatenate str (not \"float\") to str")
        return real(x)
    monkeypatch.setattr(make, "_told", told)
    order, y = make._plan(shots[first], first, tmp_path)
    assert y["skipped"] and order["seconds"] == shots[first]["seconds"]


def _crash(vid, err):
    try:
        raise err
    except Exception as e:
        worker._failed("videos", vid, e, db.video(vid)["project_id"])
    return db.video(vid)


def test_a_code_mistake_while_making_goes_on_the_plain_way_once(monkeypatch, studio_box):  # noqa: F811
    vid = _made(monkeypatch)
    v = _crash(vid, KeyError("boss"))
    assert v["state"] == "making" and "KeyError" in v["meta"]["plain"] and v["attempts"] == 0 and v["not_before"] == 0
    looked = []
    monkeypatch.setattr(make, "_rehearse", lambda *a, **k: looked.append(1))
    make.make(vid)                                               # straight to the drawing
    assert not looked and db.video(vid)["path"]
    assert _crash(vid, KeyError("boss"))["state"] == "failed"   # plain already: that's a real failure


def test_blender_trouble_and_waits_are_not_code_mistakes(monkeypatch):
    from builder import blender
    vid = _made(monkeypatch)
    assert not _crash(vid, blender.BlenderError("Blender stopped"))["meta"].get("plain")
    assert not _crash(vid, jobs.QuotaWait("no calls", time.time() + 60))["meta"].get("plain")


def test_a_check_that_breaks_twice_keeps_the_finished_cartoon(monkeypatch, studio_box):  # noqa: F811
    from builder import video_dir
    vid = _made(monkeypatch)
    make.make(vid)
    db.update("videos", vid, state="checking")
    v = _crash(vid, AttributeError("'NoneType' object has no attribute 'get'"))
    assert v["state"] == "checking" and v["meta"]["as_it_is"]
    v = _crash(vid, AttributeError("'NoneType' object has no attribute 'get'"))
    assert v["state"] == "held" and "check broke" in v["checks"][0] and (video_dir(vid) / "ready").is_dir()


def test_a_story_that_breaks_while_written_gives_the_next_idea_its_turn(monkeypatch):
    pid, vid = _project()
    db.run("UPDATE ideas SET status='used', video_id=?", vid)
    db.insert("ideas", project_id=pid, title="Toast", hook="One toast", angle="a", category="kitchen")
    monkeypatch.setattr(claude, "RUNNER", _brain([]))
    v = _crash(vid, IndexError("list index out of range"))
    assert v["state"] == "failed" and "IndexError" in v["error"]
    new = db.one("SELECT * FROM videos WHERE id<>?", vid)
    assert new["title"] == "Toast" and new["state"] == "writing" and json.loads(new["meta"])["instead_of"] == [vid]


def test_a_story_that_fails_its_checks_gives_the_next_idea_its_turn_at_most_three_times(monkeypatch):
    """Cartoon 65: one story was turned down and the night was over, with four good ideas on the list."""
    pid, vid = _project()
    db.run("UPDATE ideas SET status='used', video_id=?", vid)
    db.insert("ideas", project_id=pid, title="Toast", hook="One toast", angle="a", category="kitchen")
    monkeypatch.setattr(claude, "RUNNER", _brain([]))
    v = _crash(vid, write.Dropped("the story didn't pass its checks"))
    assert v["state"] == "failed" and "didn't pass" in v["error"]
    new = db.one("SELECT * FROM videos WHERE id<>?", vid)
    assert new["title"] == "Toast" and json.loads(new["meta"])["instead_of"] == [vid]
    db.insert("ideas", project_id=pid, title="Soup", hook="One soup", angle="a", category="kitchen")
    db.merge_meta(new["id"], instead_of=[98, 99])
    _crash(new["id"], write.Dropped("no"))
    assert not db.one("SELECT 1 FROM videos WHERE title='Soup'") and "3 stories in a row" in db.one("SELECT msg FROM log WHERE level='tell' ORDER BY id DESC LIMIT 1")["msg"]


# ------------------------------------------------------------------------------------------ ideas
def _undrawable(name="drill"):
    db.insert("drawings", kind="thing", name=name, state="failed", tries=2)


def test_an_idea_that_needs_what_cant_be_drawn_never_gets_on_the_list(monkeypatch):
    pid, _ = _project()
    _undrawable()
    got = {"ideas": [{"title": "You Borrow His Drill", "hook": "You borrow a drill", "angle": "a", "category": "home", "needs": [{"kind": "thing", "name": "giant drill"}]},
                     {"title": "You Wave Back at Nobody", "hook": "You wave back", "angle": "a", "category": "street", "needs": [{"kind": "thing", "name": "couch"}]}]}
    asked = []
    monkeypatch.setattr(ask, "data", lambda prompt, purpose, **k: asked.append(prompt) or got)
    assert write.ideas(pid) == 1 and '"needs"' in asked[0]
    titles = [r["title"] for r in db.q("SELECT title FROM ideas WHERE project_id=?", pid)]
    assert "You Wave Back at Nobody" in titles and "You Borrow His Drill" not in titles
    assert "can't draw what they need" in " ".join(r["msg"] for r in db.q("SELECT msg FROM log"))


def test_a_waiting_idea_is_passed_over_and_dropped_once_its_thing_fails(monkeypatch):
    pid, _ = _project()
    db.run("UPDATE ideas SET status='used'")
    a = db.insert("ideas", project_id=pid, title="Drill", hook="h", angle="a", category="c", rating=9, needs=[{"kind": "thing", "name": "drill", "look": ""}])
    b = db.insert("ideas", project_id=pid, title="Couch", hook="h", angle="a", category="c", rating=6, needs=[{"kind": "thing", "name": "couch", "look": ""}])
    assert write.next_idea(pid)["id"] == a
    _undrawable()
    assert write.next_idea(pid)["id"] == b
    assert write.weed(pid) == 1 and db.one("SELECT status FROM ideas WHERE id=?", a)["status"] == "dropped"
    monkeypatch.setitem(options.DEFAULTS, "only_shown", 0)       # switched off: nothing is held against an idea
    db.run("UPDATE ideas SET status='new' WHERE id=?", a)
    assert write.next_idea(pid)["id"] == a


def test_the_raters_hear_which_stories_were_thrown_away_for_their_pictures():
    pid, vid = _project()
    assert write.not_shown(pid) == ""
    db.update("videos", vid, state="rejected", title="You Ripped His Suit")
    db.merge_meta(vid, not_shown="6 of its 8 big moments can't be understood from the picture: \"and the seam goes\"")
    assert "You Ripped His Suit" in write.not_shown(pid) and "seam goes" in write.not_shown(pid)


def test_with_no_ideas_left_a_dropped_story_waits_for_new_ones_and_then_starts(monkeypatch):
    pid, vid = _project()
    db.run("UPDATE ideas SET status='used', video_id=?", vid)
    monkeypatch.setattr(claude, "RUNNER", _brain([]))
    assert worker._dropped(vid, "its big moments can't be seen") is None
    assert db.get(f"owed_{pid}")["gone"] == [vid] and worker._needs_ideas()["id"] == pid      # though "make videos by itself" is off
    worker._owed()
    assert not db.one("SELECT 1 FROM videos WHERE id<>?", vid)   # nothing to start it from yet
    db.insert("ideas", project_id=pid, title="Toast", hook="One toast", angle="a", category="kitchen", rating=8)
    worker._owed()
    new = db.one("SELECT * FROM videos WHERE id<>?", vid)
    assert new["title"] == "Toast" and json.loads(new["meta"])["instead_of"] == [vid] and not db.get(f"owed_{pid}")


def test_three_dropped_stories_in_a_row_still_stop_and_say_so(monkeypatch):
    pid, vid = _project()
    db.merge_meta(vid, instead_of=[98, 99])
    assert worker._dropped(vid, "no") is None and not db.get(f"owed_{pid}")
    assert "3 stories in a row" in db.one("SELECT msg FROM log WHERE level='tell' ORDER BY id DESC LIMIT 1")["msg"]


# ------------------------------------------------------------------------------------------ Claude calls and the lean settings
def test_cartoon_calls_are_counted_on_their_own(monkeypatch, tmp_path):
    from studio import config
    monkeypatch.setenv("JARVIS_BUDGET_FILE", str(tmp_path / "budget.json"))
    monkeypatch.setattr(claude, "RUNNER", lambda prompt, timeout, web: "ok")
    cap = config.general()["claude_calls_per_day"]
    claude.db.put(f"claude_calls_{claude._today()}", cap)        # the Shorts studio has used all of its own
    assert ask.room()[0] and ask.text("hello", "test") == "ok"
    assert claude.used_today() == cap and ask.used() == 1        # counted here, not there
    monkeypatch.setitem(options.DEFAULTS, "own_calls", 0)        # as before: both numbers
    assert not ask.room()[0]
    with pytest.raises(jobs.QuotaWait):
        ask.text("hello", "test")


def test_its_own_number_still_ends_the_day(monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_BUDGET_FILE", str(tmp_path / "budget.json"))
    db.put(ask._key(), options.all()["claude_per_day"])
    assert not ask.room()[0]


def test_the_limit_for_all_background_work_still_holds_and_leaves_the_shorts_their_share(monkeypatch, tmp_path):
    import budget
    from studio import config
    monkeypatch.setenv("JARVIS_BUDGET_FILE", str(tmp_path / "budget.json"))
    monkeypatch.setattr(budget, "per_day", lambda: 50)
    monkeypatch.setattr(ask, "_studio_wants", lambda: True)
    cap = config.general()["claude_calls_per_day"]
    claude.db.put(f"claude_calls_{claude._today()}", cap - 5)    # the Shorts may still need 5 today
    (tmp_path / "budget.json").write_text(json.dumps({"day": budget._today(), "used": 44, "by": {}}), encoding="utf-8")
    assert ask.room(1)[0] and not ask.room(2)[0]                 # 6 left, 5 of them kept
    monkeypatch.setattr(ask, "_studio_wants", lambda: False)
    assert ask.room(6)[0] and not ask.room(7)[0]


def test_the_second_look_is_switched_off_once_and_then_the_page_decides():
    db.put("options", dict(options.DEFAULTS, preview_again=1, claude_per_day=150))
    o = options.all()
    assert o["preview_again"] == 0 and o["claude_per_day"] == 150 and o["repair_rounds"] == 1 and o["own_calls"] == 1
    assert options.save({"preview_again": 1})["preview_again"] == 1 and options.all()["preview_again"] == 1
