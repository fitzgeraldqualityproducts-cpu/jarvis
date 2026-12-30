"""The page the cloud check reads: it names what is stuck, and stays quiet about everything else (2026-12-30)."""
import threading
import time

import pytest

from builder import data_dir, db, statusfile, worker
from studio import health
from tests.test_builder import _project, fresh  # noqa: F401

HOUR = 3600


@pytest.fixture(autouse=True)
def calm(monkeypatch):
    monkeypatch.setattr(worker, "waiting", lambda: None)
    monkeypatch.setattr(worker, "_thread", None)
    monkeypatch.setattr(health, "_free_gb", lambda p: 300.0)


def _said():
    return "\n".join(statusfile.problems())


def _age(vid, hours, **cols):
    db.update("videos", vid, **cols)
    db.run("UPDATE videos SET updated=?, created=? WHERE id=?", time.time() - hours * HOUR, time.time() - hours * HOUR, vid)


def test_nothing_is_stuck_while_a_cartoon_is_made_or_waits_for_connor():
    _, vid = _project()
    _age(vid, 1, state="making", title="Mosquito", note="Drawing shot 3")
    assert statusfile.problems() == []
    page = statusfile.build()
    assert "Nothing." in page and "making (Drawing shot 3)" in page and "Making cartoons by itself: off" in page
    _age(vid, 100, state="held")
    assert statusfile.problems() == [] and "Mosquito\"): held" in statusfile.build()


def test_a_cartoon_that_stands_still_is_named_with_its_error():
    _, vid = _project()
    _age(vid, 5, state="making", title="Mosquito", error="Blender stopped")
    assert f"Cartoon {vid} (\"Mosquito\") hasn't moved for 5 hours" in _said() and "Blender stopped" in _said()


def test_waiting_for_tomorrows_calls_is_fine_for_a_day_and_not_for_two():
    _, vid = _project()
    _age(vid, 20, state="writing", note="Waiting: today's 150 Claude calls for this module are used")
    assert statusfile.problems() == []
    _age(vid, 30)
    assert "150 Claude calls" in _said()


def test_a_failure_counts_until_the_next_cartoon():
    pid, vid = _project()
    _age(vid, 1, state="failed", title="Mosquito", error="KeyError: 'boss'")
    assert "nothing was started after it: KeyError: 'boss'" in _said()
    new = db.insert("videos", project_id=pid, key="k2", state="writing", title="Toast")
    assert statusfile.problems() == []
    for i, v in enumerate((new, db.insert("videos", project_id=pid, key="k3"))):
        db.update("videos", v, state="failed", error=f"error {i}")
    assert "last three cartoons all failed" in _said() and "error 1" in _said()


def test_stories_that_cant_be_shown_and_missing_ideas():
    pid, vid = _project()
    db.merge_meta(vid, not_shown="no picture tells it", instead_of=[7, 8])
    db.update("videos", vid, state="rejected")
    assert "3 stories in a row" in _said()
    db.put(f"owed_{pid}", {"since": time.time() - HOUR})
    assert statusfile.problems() == []                           # new ideas are on their way
    db.put(f"owed_{pid}", {"since": time.time() - 6 * HOUR})
    assert "waiting for new story ideas for 6 hours" in _said()


def test_switched_on_without_cartoons_and_a_full_drive(monkeypatch):
    pid, vid = _project()
    _age(vid, 40, state="held")
    assert statusfile.problems() == []
    db.update("projects", pid, running="on")
    assert "none was started for 40 hours" in _said()
    monkeypatch.setattr(health, "_free_gb", lambda p: 1.5)
    assert "almost full (1.5 GB free" in _said()


def test_the_page_is_written_beside_a_stopped_worker_and_not_after_the_move(monkeypatch):
    dead = threading.Thread(target=lambda: None)
    dead.start()
    dead.join()
    monkeypatch.setattr(worker, "_thread", dead)
    out = statusfile.write()
    assert out == data_dir("status") / "cartoon-status.md" and "has stopped running" in out.read_text(encoding="utf-8")
    db.put("moved_to", {"to": "saucepcnew", "at": 1})
    assert statusfile.write() is None and not out.exists()


def test_its_thread_writes_and_ends_with_the_worker(monkeypatch):
    stop, wrote = threading.Event(), threading.Event()
    monkeypatch.setattr(statusfile, "_thread", None)
    monkeypatch.setattr(statusfile, "write", lambda: wrote.set())

    class Quick:
        wait = staticmethod(lambda s: stop.wait(.01))
    assert statusfile.start(Quick) and wrote.wait(5)
    assert not statusfile.start(Quick)
    stop.set()
    statusfile._thread.join(5)
    assert not statusfile._thread.is_alive()
