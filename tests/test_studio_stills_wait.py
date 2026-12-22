"""Short 122 (2026-12-21): Claude's 5-hour limit was reached at the check of the scene pictures, and the Short went on
with pictures nobody had looked at. A real Short waits for that check now."""
import json
import time

import pytest

from studio import claude, db, finalreview, jobs, picfix, pipeline, video
from test_studio_foundation import studio_home  # noqa: F401


@pytest.fixture
def out_of_claude(monkeypatch):
    until = time.time() + 3600

    def no(*a, **k):
        raise jobs.QuotaWait("the plan's limit is reached", until)
    monkeypatch.setattr(finalreview, "stills_check", no)
    monkeypatch.setattr(picfix, "peak_scene", lambda *a: None)
    return until


def _short(state="rendering"):
    return db.insert("INSERT INTO videos(state, created, updated, meta) VALUES(?,?,?,?)", state, time.time(), time.time(),
                     json.dumps({"keep": 1}))


def _look(vid, tmp_path):
    used = {}
    video._stills_check(vid, [{}], ["a"], {0: "a.png"}, {}, tmp_path, used, {})
    return used


def test_a_real_short_waits_for_the_picture_check(studio_home, out_of_claude, tmp_path):  # noqa: F811
    vid = _short()
    with pytest.raises(video.StillsWait) as e:
        _look(vid, tmp_path)
    assert e.value.until == out_of_claude and jobs.classify(e.value) == "quota"      # waits, no attempt used up
    assert json.loads(db.video(vid)["meta"]) == {"keep": 1, "stills_wait": True}


def test_a_test_render_goes_on(studio_home, out_of_claude, tmp_path):  # noqa: F811
    assert "not checked" in _look(_short("rejected"), tmp_path)["stills"]
    vid = _short()
    db.put("test_pause", {"t": time.time(), "beat": time.time()})
    assert "not checked" in _look(vid, tmp_path)["stills"]


def test_nothing_is_rendered_again_until_claude_is_back(studio_home, monkeypatch):  # noqa: F811
    done = []
    monkeypatch.setattr(video, "render", lambda vid, progress=None: done.append(vid))
    vid = _short()
    db.set_video(vid, meta=json.dumps({"stills_wait": True}))
    monkeypatch.setattr(claude, "check_open", lambda: (_ for _ in ()).throw(jobs.QuotaWait("not yet")))
    with pytest.raises(jobs.QuotaWait):
        pipeline.rendering(db.video(vid), None)
    assert not done
    monkeypatch.setattr(claude, "check_open", lambda: None)
    assert pipeline.rendering(db.video(vid), None) == "validating" and done == [vid]


def test_looking_whether_claude_is_back_spends_nothing(studio_home, monkeypatch):  # noqa: F811
    import budget
    spent = []
    monkeypatch.setattr(budget, "spend", lambda who: spent.append(who))
    monkeypatch.setattr(budget, "check", lambda who: (True, ""))
    monkeypatch.setattr(claude, "check_cap", lambda: None)
    claude.check_open()
    assert not spent
    claude._shared_budget()
    assert spent == ["studio"]
    monkeypatch.setattr(budget, "check", lambda who: (False, "the plan's limit"))
    with pytest.raises(jobs.QuotaWait):
        claude.check_open()
