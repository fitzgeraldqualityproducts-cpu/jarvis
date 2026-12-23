"""The dashboard's "Needs your OK" page (studio/approvals.py): it lists only what Connor has to decide, and its buttons go
through the same checks as before."""
import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from studio import approvals, dashboard, db, pipeline, qa, script, video
from studio.__main__ import TEST_HOLD
from test_studio_foundation import studio_home  # noqa: F401

GLITCH = {"frame": 2, "issue": "a glitched slab instead of an asteroid", "severity": "major"}
SMALL = {"frame": 1, "issue": "the caption is a little low", "severity": "minor"}


@pytest.fixture
def make(studio_home, tmp_path):
    def go(state="ready", score=6, problems=(), topic=None, **kw):
        n = (db.one("SELECT MAX(id) n FROM videos")["n"] or 0) + 1
        f = tmp_path / f"{n}.mp4"
        f.write_bytes(b"0123456789" * n)
        vid = db.insert("INSERT INTO videos(idem_key, state, title, topic_id) VALUES(?,?,?,?)", f"test-{n}", state, f"Short {n}", topic)
        meta = {"render": {"line_starts": [0.0, 5.0, 10.0]}, "final_review": {"score": score, "problems": list(problems), "frames": 3}}
        db.set_video(vid, **{"stage_done": "validating", "path": str(f), "duration": 10.0, "finished": time.time(),
                             "meta": json.dumps(meta), **kw})
        return vid
    return go


def _test(make, score=7, **kw):
    return make("rejected", score, error=TEST_HOLD, **kw)


def _idea():
    return db.insert("INSERT INTO topics(title, status, updated) VALUES(?,?,?)", "Egg", "idea", time.time())


def _wait():
    for t in threading.enumerate():
        if t.name.startswith("studio-approve-"):
            t.join(10)


def test_only_what_needs_an_answer_is_listed(make):
    broken = make(problems=[SMALL, GLITCH])
    make()                                                                   # finished and fine: it goes out by itself
    good = _test(make)
    _test(make, score=6)                                                     # a weaker test stays in the library
    _test(make, problems=[GLITCH])
    _test(make, finished=time.time() - 30 * 86400)
    make("failed")
    got = {x["id"]: x for x in approvals.waiting()}
    assert set(got) == {broken, good} and got[broken]["kind"] == "held" and got[good]["kind"] == "test"
    assert [(p["major"], p["at"]) for p in got[broken]["notes"]] == [(True, 4.0), (False, 0.0)]    # the serious one first


def test_one_test_per_idea_and_none_once_the_idea_has_a_real_short(make):
    idea = _idea()
    _test(make, topic=idea)
    newer = _test(make, topic=idea)
    assert [x["id"] for x in approvals.waiting()] == [newer]
    make("published", topic=idea)
    assert approvals.waiting() == []


def test_approving_a_held_short_lets_it_go_out(make):
    vid = make(problems=[GLITCH])
    seen = approvals.waiting()[0]["cut"]
    assert not approvals.approve(vid, "another cut")[0] and script.held_for_review(vid)      # not the video they watched
    assert approvals.approve(vid, seen)[0]
    assert script.held_for_review(vid) is None and db.video(vid)["state"] == "ready" and approvals.waiting() == []


def test_approving_a_test_runs_every_check_first(make, monkeypatch):
    monkeypatch.setattr(video, "metadata", lambda v: None)
    monkeypatch.setattr(qa, "check", lambda v: {"ok": False, "failed": [{"name": "sources", "detail": "none"}]})
    vid = _test(make, topic=_idea())
    assert approvals.approve(vid)[0]
    _wait()
    x = approvals.waiting()[0]
    assert db.video(vid)["state"] == "rejected" and "sources (none)" in x["stuck"] and not approvals.working()
    monkeypatch.setattr(qa, "check", lambda v: {"ok": True, "failed": []})
    approvals.approve(vid)
    _wait()
    assert db.video(vid)["state"] == "ready" and approvals.waiting() == []


def test_a_crash_in_the_last_check_is_shown_not_lost(make, monkeypatch):
    def boom(v):
        raise RuntimeError("no room")
    monkeypatch.setattr(pipeline, "promote", boom)
    vid = _test(make)
    approvals.approve(vid)
    _wait()
    assert "no room" in approvals.waiting()[0]["stuck"] and db.video(vid)["state"] == "rejected"


def test_a_yes_from_the_library_stays_in_sight_until_it_is_in_line(make, monkeypatch):
    monkeypatch.setattr(pipeline, "promote", lambda v: (None, f"Video {v}'s rendered video is gone; nothing done."))
    vid = _test(make, score=5)
    approvals.turn_down(vid)
    assert approvals.waiting() == []
    approvals.approve(vid)
    _wait()
    assert approvals.waiting()[0]["stuck"] == f"Short {vid}'s rendered video is gone."


def test_an_update_waits_for_the_last_check(make, monkeypatch):
    go = threading.Event()
    monkeypatch.setattr(pipeline, "promote", lambda v: (go.wait(10), (None, "x"))[1])
    vid = _test(make)
    approvals.approve(vid)
    assert approvals.working() and approvals.waiting()[0]["checking"] and not approvals.turn_down(vid)[0]
    go.set()
    _wait()
    assert not approvals.working()


def test_turned_down_stays_down_until_it_is_made_again(make):
    idea = _idea()
    held, test = make(problems=[GLITCH], topic=idea), _test(make)
    for vid in (held, test):
        assert approvals.turn_down(vid, "too slow")[0]
        v = db.video(vid)
        assert v["state"] == "rejected" and v["error"] == TEST_HOLD
    assert approvals.waiting() == [] and held not in pipeline.keeping_idea()
    assert [x["note"] for x in dashboard.library()["down"]] == ["too slow"] * 2
    assert not any(x["checking"] for x in approvals.waiting())
    with open(db.video(test)["path"], "ab") as f:                       # re-made: a new cut asks again
        f.write(b"new")
    assert [x["id"] for x in approvals.waiting()] == [test]


def test_only_a_short_still_in_line_can_be_taken_out(make):
    vid, live = make(), make("uploading")
    assert approvals.pull(vid)[0] and db.video(vid)["state"] == "rejected"
    assert not approvals.pull(live)[0] and db.video(live)["state"] == "uploading"
    assert not approvals.approve(live)[0] and not approvals.turn_down(live)[0]


def test_reasons_are_in_plain_words():
    assert approvals.plain("critic: cta 5/10 (every score must be 6+)") == "The ending scored 5/10"
    assert approvals.plain("critic: the peak comes late (line 3 of 4): reach it") == "The peak comes late (line 3 of 4)"
    assert approvals.plain("originality 3/10: too close") == "Originality scored 3/10"
    assert dashboard.plain_error("Permanent: failed QA: length (15.0 s); clean opening (55%)") == \
        "Quality check: the opening looked too empty; it came out too long or too short."
    assert dashboard.plain_error("RuntimeError: render crashed") == "Render crashed"


def test_the_server_streams_videos_and_wants_the_token(make):
    import display
    vid = make(problems=[GLITCH])
    srv = display._QuietServer(("127.0.0.1", 0), display._Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}/studio"

    def ask(path, data=None, **headers):
        try:
            with urllib.request.urlopen(urllib.request.Request(base + path, data=data, headers=headers), timeout=5) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, b""
    try:
        assert ask(f"/video/{vid}.mp4", Range="bytes=2-4") == (206, b"234")
        assert ask("/video/999.mp4")[0] == 404
        press = json.dumps({"action": "approve", "id": vid}).encode()
        assert ask("/action", press)[0] == 403
        token = json.loads(ask("/state")[1])["token"]
        assert ask("/action", press, **{"X-Jarvis-Token": token, "Origin": "http://evil.example"})[0] == 403
        assert script.held_for_review(vid)
        assert json.loads(ask("/action", press, **{"X-Jarvis-Token": token})[1])["ok"] and not script.held_for_review(vid)
        assert json.loads(ask(f"/short/{vid}")[1])["can_pull"]
    finally:
        srv.shutdown()
