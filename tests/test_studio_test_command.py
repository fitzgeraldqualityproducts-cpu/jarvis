"""`python -m studio test` (2026-11-27): a held test Short in one process. The studio is paused for the run and
resumed in a finally, and a test whose window died un-pauses the studio by itself (tests 33 and 36 left it paused
for 2.5 h when the Claude plan limit cut the session off)."""
import time

import pytest

from test_studio_foundation import studio_home  # noqa: F401


def _fresh_script(calls=None, state="rendering"):
    from studio import db, jobs

    def fake_script(argv):
        if calls is not None:
            calls.append(("script", argv, jobs.paused()))
        db.insert("INSERT INTO videos(idem_key, state, title, created, updated) VALUES(?,?,?,?,?)",
                  f"test-x-{time.time()}", state, "fresh", time.time(), time.time())
        return 0
    return fake_script


def test_the_test_command_holds_the_short_and_resumes_even_on_failure(studio_home, monkeypatch):  # noqa: F811
    from studio import __main__ as cli, db, jobs
    seen = {}

    def fake_video(argv):
        seen["argv"], seen["paused"] = argv, jobs.paused()
        raise RuntimeError("render died")
    monkeypatch.setattr(cli, "_script", _fresh_script())
    monkeypatch.setattr(cli, "_video", fake_video)
    with pytest.raises(RuntimeError):
        cli._test(["test", "--footage"])
    v = db.one("SELECT * FROM videos ORDER BY id DESC LIMIT 1")
    assert seen["paused"] and seen["argv"] == ["video", "--new-looks", "--video", str(v["id"]), "--footage"]
    assert not jobs.paused() and db.get("test_pause") is None
    assert v["state"] == "rejected" and v["error"] == cli.TEST_HOLD


def test_a_studio_paused_before_the_test_stays_paused(studio_home, monkeypatch):  # noqa: F811
    from studio import __main__ as cli, jobs
    jobs.pause()
    monkeypatch.setattr(cli, "_script", _fresh_script())
    monkeypatch.setattr(cli, "_video", lambda argv: 0)
    assert cli._test(["test"]) == 0
    assert jobs.paused()


def _real(state, owner="999999", beat=None):
    from studio import db
    return db.insert("INSERT INTO videos(state, title, owner, heartbeat, created, updated) VALUES(?,?,?,?,?,?)",
                     state, "real Short", owner, time.time() if beat is None else beat, time.time(), time.time())


def test_a_test_never_adopts_a_real_short_waiting_to_render(studio_home, monkeypatch):  # noqa: F811
    """PC, 2026-12-03: without --topic the test used to pick up the newest 'rendering' row, which can be
    autopilot's own Short, re-render it with test looks and leave it ready to publish."""
    from studio import __main__ as cli, db
    real = _real("rendering", owner=None)
    seen = []
    monkeypatch.setattr(cli, "_script", _fresh_script())
    monkeypatch.setattr(cli, "_video", lambda argv: (seen.append(argv), 0)[1])
    assert cli._test(["test"]) == 0
    assert str(real) not in seen[0]
    r = db.video(real)
    assert r["state"] == "rendering" and r["error"] is None


def test_a_test_waits_for_a_real_short_mid_step_and_never_clears_its_claim(studio_home, monkeypatch):  # noqa: F811
    from studio import __main__ as cli, db
    busy = _real("scripting")
    up = _real("uploading", owner=None)
    ran = []
    monkeypatch.setattr(cli, "_script", lambda argv: (ran.append(argv), 0)[1])
    monkeypatch.setattr(cli, "_video", lambda argv: (ran.append(argv), 0)[1])
    monkeypatch.setattr(cli.time, "sleep", lambda s: None)
    assert {b["id"] for b in cli.in_flight()} == {busy, up}
    assert cli._test(["test", "--wait", "0"]) == 1           # gives up without running anything
    assert not ran and db.video(busy)["owner"] == "999999" and db.video(busy)["state"] == "scripting"
    assert db.video(up)["state"] == "uploading" and not cli.jobs.paused()
    # a claim whose worker stopped beating long ago is not "in flight"; neither is a finished or held row
    db.set_video(busy, heartbeat=time.time() - 24 * 3600)
    db.set_video(up, state="scheduled")
    assert cli.in_flight() == []


def test_a_test_waits_then_runs_once_the_real_short_finishes_its_step(studio_home, monkeypatch, capsys):  # noqa: F811
    from studio import __main__ as cli, db
    busy = _real("rendering")
    naps = []

    def nap(s):                                              # the real Short finishes its step while we wait
        naps.append(s)
        db.set_video(busy, state="validating", owner=None)
    monkeypatch.setattr(cli, "_script", _fresh_script())
    monkeypatch.setattr(cli, "_video", lambda argv: 0)
    assert cli._wait_for_real_shorts(30, sleep=nap) and naps == [60]
    assert "Waiting for it to finish" in capsys.readouterr().out


def test_a_test_only_rerenders_a_held_or_failed_video(studio_home, monkeypatch):  # noqa: F811
    from studio import __main__ as cli, db
    ready = _real("ready", owner=None)
    held = _real("rejected", owner=None)
    seen = []
    monkeypatch.setattr(cli, "_video", lambda argv: (seen.append(argv), 0)[1])
    assert cli._test(["test", "--video", str(ready)]) == 1 and not seen
    assert db.video(ready)["state"] == "ready"
    assert cli._test(["test", "--video", str(held)]) == 0
    assert seen == [["video", "--new-looks", "--video", str(held)]] and db.video(held)["error"] == cli.TEST_HOLD


def test_a_dead_test_run_unpauses_the_studio_by_itself(studio_home):  # noqa: F811
    from studio import db, jobs
    jobs.pause()
    db.put("test_pause", {"t": time.time(), "beat": time.time(), "was_paused": False})
    assert jobs.paused()                                    # still alive: stays paused
    db.put("test_pause", {"t": 0, "beat": time.time() - jobs.TEST_STALE - 5, "was_paused": False})
    assert not jobs.paused() and db.get("test_pause") is None
    jobs.pause()                                            # Connor's own pause is never lifted
    assert jobs.paused()
    db.put("test_pause", {"t": 0, "beat": 0, "was_paused": True})
    assert jobs.paused()


def test_a_topic_gets_a_fresh_script_inside_the_same_pause(studio_home, monkeypatch):  # noqa: F811
    from studio import __main__ as cli, db, jobs
    calls = []
    old = db.insert("INSERT INTO videos(idem_key, state, title, created, updated) VALUES(?,?,?,?,?)", "topic-69",
                    "rejected", "old try", time.time(), time.time())

    def fake_script(argv):
        calls.append(("script", argv, jobs.paused()))
        db.insert("INSERT INTO videos(idem_key, state, title, created, updated) VALUES(?,?,?,?,?)",
                  f"test-69-{time.time()}", "rendering", "fresh", time.time(), time.time())
        return 0

    def fake_video(argv):
        calls.append(("video", argv, jobs.paused()))
        return 0
    monkeypatch.setattr(cli, "_script", fake_script)
    monkeypatch.setattr(cli, "_video", fake_video)
    assert cli._test(["test", "--topic", "69", "--footage"]) == 0
    new = db.one("SELECT id FROM videos ORDER BY id DESC LIMIT 1")["id"]
    assert calls[0] == ("script", ["script", "--fresh", "--topic", "69"], True)
    assert calls[1] == ("video", ["video", "--new-looks", "--video", str(new), "--footage"], True)
    assert new != old and db.video(new)["state"] == "rejected" and not jobs.paused()
    assert db.video(old)["error"] is None                    # the earlier video is left as it was


def test_fresh_makes_a_new_video_for_an_idea_tried_before(studio_home):  # noqa: F811
    from studio import jobs
    a = jobs.create(7, title="x")
    assert jobs.create(7, title="x") == a                     # the normal key reuses the video
    assert jobs.create(7, idem_key="test-7-1", title="x") != a


def test_posting_time_labels_work_on_windows():
    """PC error 2026-12-03 'Invalid format string' (analytics report): %-I is Linux/Mac only."""
    from studio import timing
    assert [timing.hour_label(h) for h in (0, 9, 12, 17, 23)] == ["12 AM", "9 AM", "12 PM", "5 PM", "11 PM"]


def test_no_unguarded_linux_only_date_codes():
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    bad = []
    for f in root.rglob("*.py"):
        if any(p in f.parts for p in (".venv", "node_modules", "tests")):
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if re.search(r"%-[a-zA-Z]", line) and "strftime" in line and not re.search(r"win32|\bnt\b", line):
                bad.append(f"{f.relative_to(root)}:{n}")
    assert not bad, bad
