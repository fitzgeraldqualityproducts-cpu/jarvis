"""Short 131 (2026-12-22) passed at 5/10 with a glitched slab for an asteroid: such a Short waits for Connor's thumbs up."""
import json
import time

import pytest

from studio import autopilot, db, jobs, pipeline, script
from test_studio_foundation import studio_home  # noqa: F401

GLITCH = {"frame": 4, "issue": "The asteroid is smeared and glitchy, with torn edges", "severity": "major"}


def _short(*problems, state="ready"):
    return db.insert("INSERT INTO videos(state, title, created, updated, meta) VALUES(?,?,?,?,?)", state, "Belt", time.time(),
                     time.time(), json.dumps({"final_review": {"score": 5, "problems": list(problems)}}))


@pytest.fixture
def on(studio_home, monkeypatch):  # noqa: F811
    monkeypatch.setattr(script, "broken_hold_on", lambda: True)


def test_a_broken_picture_waits_for_a_thumbs_up(on):
    vid = _short(GLITCH)
    with pytest.raises(jobs.Wait, match="broken"):
        pipeline.ready(dict(db.video(vid)), None)
    assert autopilot._ready_count() == 0                      # the next Short is made meanwhile
    assert script.held_count() == 0                           # and near-miss scripts keep their own three places
    assert [i for i, _ in script.held_videos()] == [vid]
    assert db.one("SELECT COUNT(*) n FROM notices WHERE key=?", f"broken_picture_{vid}")["n"] == 1
    assert script.approve(vid) and script.held_for_review(vid) is None and autopilot._ready_count() == 1


@pytest.mark.parametrize("problem", [dict(GLITCH, severity="minor"), dict(GLITCH, frame=None),
                                     {"frame": 5, "issue": "The payoff is only a small caption", "severity": "major"}])
def test_every_other_loose_pass_still_goes_out(on, problem):
    assert script.held_for_review(_short(problem)) is None


def test_off_or_not_finished_changes_nothing(studio_home, monkeypatch):  # noqa: F811
    monkeypatch.setattr(script, "broken_hold_on", lambda: False)
    assert script.held_for_review(_short(GLITCH)) is None
    monkeypatch.setattr(script, "broken_hold_on", lambda: True)
    assert script.held_for_review(_short(GLITCH, state="rendering")) is None
