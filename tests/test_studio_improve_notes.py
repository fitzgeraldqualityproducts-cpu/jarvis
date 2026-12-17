"""Connor (2026-12-17): "when a short passes all checks and uploads but has a low review score, leave notes on how
to improve for next time so that future shorts can improve". The final review's "next time" notes from a Short that
passed under 7/10 are saved as lessons, and the writer and the picture planner read them."""
import json

from studio import db, finalreview, lessons


def _video(score, improve=None, problems=(), **meta):
    vid = db.insert("INSERT INTO videos(state, title) VALUES ('validating', 'Popcorn')")
    fr = {"score": score, "ok": True, "problems": list(problems), **({"improve": improve} if improve else {})}
    db.set_video(vid, meta=json.dumps(dict(meta, final_review=fr)))
    return vid


def test_the_review_answer_keeps_its_next_time_notes():
    ans = {"improve": {"script": "  open on the kernel itself  ", "pictures": "", "other": "x"}}
    assert finalreview._improve(ans) == {"script": "open on the kernel itself"}
    assert finalreview._improve({}) == {} and finalreview._improve({"improve": "x"}) == {}


def test_a_low_scoring_pass_leaves_notes_the_writer_and_pictures_read():
    vid = _video(5, {"script": "say the temperature in the hook", "pictures": "show one kernel, close up"})
    saved = finalreview.remember_low_score(vid)
    assert len(saved) == 2
    assert "say the temperature in the hook" in lessons.advice("script")
    assert "show one kernel, close up" in lessons.advice("video")
    assert "show one kernel" not in lessons.advice("script")
    assert finalreview.remember_low_score(vid) == []                 # once per video
    assert json.loads(db.video(vid)["meta"])["improve_noted"]


def test_problems_stand_in_when_the_reviewer_gave_no_picture_note():
    vid = _video(6, problems=[{"issue": "the lamp floats in mid-air", "severity": "minor"}])
    assert finalreview.remember_low_score(vid) == [f"improve next time (pictures, video {vid}, 6/10): "
                                                   "the lamp floats in mid-air"]
    assert "the lamp floats in mid-air" in lessons.advice("video")


def test_a_good_score_or_no_score_leaves_nothing():
    assert finalreview.remember_low_score(_video(7, {"script": "x", "pictures": "y"})) == []
    assert finalreview.remember_low_score(_video(None, {"script": "x"})) == []
    assert lessons.advice("script") == ""


def test_passing_validation_saves_the_notes(monkeypatch):
    from studio import pipeline, picfix, qa, video
    vid = _video(4, {"script": "end on a sharper question"})
    monkeypatch.setattr(picfix, "clear", lambda v: None)
    monkeypatch.setattr(picfix, "request", lambda v, fr: False)
    monkeypatch.setattr(video, "metadata", lambda v: {})
    monkeypatch.setattr(qa, "check", lambda v: {"ok": True, "checks": [], "failed": []})
    assert pipeline.validating(dict(db.video(vid)), None) == "ready"
    assert "end on a sharper question" in lessons.advice("script")
