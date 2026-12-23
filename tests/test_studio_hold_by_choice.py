"""Short 129 (2026-12-22) passed and Connor held it: that undid its pass and freed its idea."""
import time

import pytest

from studio import autopilot, db, pipeline, topics
from studio.__main__ import TEST_HOLD
from test_studio_foundation import studio_home  # noqa: F401


def _short(n, state, topic=None, **kw):
    vid = db.insert("INSERT INTO videos(idem_key, state, title, topic_id) VALUES(?,?,?,?)", f"auto-2026-12-22-{n}", state,
                    f"Short {n}", topic)
    db.set_video(vid, **kw) if kw else None
    return vid


@pytest.fixture
def idea(studio_home):
    return db.insert("INSERT INTO topics(title, status, updated) VALUES(?,?,?)", "Egg", "in_production", time.time())


def test_a_short_held_by_choice_still_counts_as_passed_and_keeps_its_idea(idea):
    _short(1, "failed")
    _short(2, "failed")
    vid = _short(3, "ready", idea, stage_done="validating")
    assert autopilot.failure_streak() == 0
    ok, msg = pipeline.hold(vid)
    v = db.video(vid)
    assert ok and v["state"] == "rejected" and v["error"] == TEST_HOLD
    assert autopilot.failure_streak() == 0
    assert topics.release_tested() == 0 and topics.topic(idea)["status"] == "in_production"
    _short(4, "failed")
    assert autopilot.failure_streak() == 1


def test_one_already_held_by_hand_is_marked_and_can_be_let_go(idea):
    _short(1, "failed")
    vid = _short(2, "rejected", idea, stage_done="validating", error=TEST_HOLD)
    assert autopilot.failure_streak() == 1                    # held by hand: as if it had never passed
    assert pipeline.hold(vid)[0] and autopilot.failure_streak() == 0
    assert pipeline.let_go(vid)[0] and topics.topic(idea)["status"] == "idea"
    assert pipeline.let_go(vid)[0] is None


@pytest.mark.parametrize("state, done", [("failed", "rendering"), ("uploading", "ready"), ("published", "scheduled"),
                                         ("rejected", "rendering"), ("rendering", "generating_audio")])
def test_nothing_else_can_be_held(studio_home, state, done):
    vid = _short(1, state, stage_done=done, error=TEST_HOLD if state == "rejected" else None)
    assert pipeline.hold(vid)[0] is None and db.video(vid)["state"] == state and not pipeline.held_by_choice()
    assert pipeline.hold(999)[0] is None


def test_a_failed_short_remade_as_a_test_does_not_lift_the_count(studio_home):
    _short(1, "published")
    for n in (2, 3):
        _short(n, "failed")
    _short(4, "rejected", stage_done="rendering", error=TEST_HOLD)
    assert autopilot.failure_streak() == 2


def test_promoting_it_takes_the_mark_off(idea, tmp_path, monkeypatch):
    from studio import qa, video
    f = tmp_path / "short.mp4"
    f.write_bytes(b"x")
    vid = _short(1, "ready", idea, stage_done="validating", path=str(f))
    pipeline.hold(vid)
    monkeypatch.setattr(video, "metadata", lambda v: {})
    monkeypatch.setattr(qa, "check", lambda v: {"ok": True, "failed": []})
    assert pipeline.promote(vid)[0] == "ready" and not pipeline.held_by_choice()


def test_a_real_short_held_like_a_test_keeps_its_idea_for_two_weeks(idea):
    """Short 127 was held and re-made as a test, and autopilot made Short 130 from the same idea."""
    now = time.time()
    vid = _short(1, "rejected", idea, stage_done="validating", error=TEST_HOLD, finished=now)
    assert topics.release_tested() == 0 and topics.topic(idea)["status"] == "in_production"
    assert topics.release_tested(now + 15 * 86400) == 1
    topics.set_status(idea, "in_production")
    assert pipeline.let_go(vid)[0] and topics.topic(idea)["status"] == "idea"


def test_a_plain_test_short_still_gives_its_idea_back(idea):
    vid = _short(1, "rejected", idea, stage_done="validating", error=TEST_HOLD, finished=time.time())
    db.set_video(vid, idem_key="test-1")
    assert topics.release_tested() == 1 and topics.topic(idea)["status"] == "idea"


def test_an_idea_already_put_back_is_not_picked_while_its_short_is_held(idea, monkeypatch):
    """Short 122's idea was back on the list before this was fixed."""
    from studio import lessons
    monkeypatch.setattr(lessons, "usable", lambda t: True)
    monkeypatch.setattr(topics, "pool", lambda now=None: [topics.topic(idea)])
    vid = _short(1, "rejected", idea, stage_done="rendering", error=TEST_HOLD, finished=time.time())
    topics.set_status(idea, "idea")
    assert topics.pick_next(mark=False) is None
    pipeline.let_go(vid)
    assert topics.pick_next(mark=False)["id"] == idea


@pytest.mark.parametrize("score, severity, kept", [(7, "minor", True), (6, "minor", False), (7, "major", False)])
def test_a_test_short_good_enough_to_post_keeps_its_idea(idea, score, severity, kept):
    """Short 133 (2026-12-22) was started on the idea of test Short 124, a finished 7/10."""
    import json
    review = {"final_review": {"score": score, "problems": [{"issue": "x", "severity": severity}]}}
    vid = _short(1, "rejected", idea, stage_done="validating", error=TEST_HOLD, finished=time.time(), meta=json.dumps(review))
    db.set_video(vid, idem_key="test-1")
    assert topics.release_tested() == (0 if kept else 1)
