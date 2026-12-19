"""The weekly failure evidence file the PC writes for the cloud failure review (read only, no Claude calls)."""
import datetime
import json
import time

from test_studio_foundation import studio_home  # noqa: F401


def _video(db, vid, state, error=None, meta=None):
    now = time.time()
    db.run("INSERT INTO videos (id, state, error, title, meta, created, updated) VALUES (?,?,?,?,?,?,?)",
         vid, state, error, f"Short {vid}", json.dumps(meta or {}), now, now)


def test_evidence_lists_failed_and_redrawn_shorts():
    from studio import db, failreview
    _video(db, 1, "failed", "final review 4/10: payoff picture black",
           {"final_review": {"score": 4, "problems": [{"issue": "payoff picture is black", "severity": "major"}],
                             "improve": {"pictures": "use a real night photo"}},
            "redo_history": [{"round": 1, "score": 5}, {"round": 2, "score": 4}]})
    _video(db, 2, "published")
    db.run("INSERT INTO qa_checks (video_id, check_name, passed, detail, t) VALUES (?,?,?,?,?)",
         1, "hook_grab", 0, "hook grab 2.0 s vs 1.5 s", time.time())
    text = failreview.build()
    assert "| 1 Short 1 |" in text and "final review 4/10" in text and "5 -> 4" in text
    assert "major payoff picture is black" in text and "use a real night photo" in text
    assert "hook grab 1" in text and "## Claude calls" in text


def test_written_once_a_week_from_saturday_evening(monkeypatch):
    from studio import config, data_dir, db, failreview
    monkeypatch.setattr(config, "enabled", lambda: True)
    sat = time.mktime(datetime.datetime(2026, 12, 19, 20, 0).timetuple())        # a Saturday, 8 PM
    fri = sat - 86400
    assert failreview.maybe_write(fri) is None
    path = failreview.maybe_write(sat)
    assert path and path.endswith("failures-2026-12-19.md")
    assert failreview.maybe_write(sat + 3600) is None                             # not again the same weekend
    assert (data_dir("reports") / "failures-2026-12-19.md").exists()
    assert db.get("failreview_last") == sat
