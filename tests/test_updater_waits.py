"""An update never changes the code files while something is being made (2026-12-22): the updater only waited with the
RESTART, so an install in the middle of a Short left its next steps running on new files under old code in memory."""
import types

import pytest

from test_studio_foundation import studio_home  # noqa: F401


@pytest.fixture
def up(monkeypatch):
    """updater with a new version to install and its git and files stubbed; `did` lists what it changed."""
    import selfedit
    import updater
    did, saved = [], {}
    monkeypatch.setattr(selfedit, "ensure_repo", lambda: None)
    monkeypatch.setattr(selfedit, "_check", lambda: None)
    for k, v in {"_state": lambda: dict(saved, render_ok=True), "_save": saved.update, "_fetch": lambda: "newsha",
                 "_connect_history": lambda: None, "_untrack_data": lambda: [], "_out": lambda *a: "oldsha",
                 "_selftest": lambda before, fix=False: (None, None) if fix else None, "_summary": lambda a, b: [],
                 "_render_test": lambda state, baseline=False: None}.items():
        monkeypatch.setattr(updater, k, v)

    def git(*a, timeout=120):
        if a[0] == "merge":
            did.append("merge")
            assert updater.holding()                    # the studio starts nothing while the files change
        return types.SimpleNamespace(returncode=1 if a[0] == "merge-base" else 0, stdout="", stderr="")
    monkeypatch.setattr(updater, "_git", git)
    monkeypatch.setattr(updater, "_in_use", lambda: False)
    for e in (updater._ready, updater._waiting, updater._installing):
        e.clear()
    yield types.SimpleNamespace(m=updater, did=did, saved=saved)
    for e in (updater._ready, updater._waiting, updater._installing):
        e.clear()


def test_an_update_waits_while_something_is_being_made(up, monkeypatch):
    monkeypatch.setattr(up.m, "_in_use", lambda: True)
    assert up.m.check() == (None, False)
    said, restart = up.m.check(manual=True)
    assert "as soon as" in said and not restart
    assert up.did == [] and up.m._waiting.is_set() and not up.m.holding()      # untouched, and the studio carries on
    monkeypatch.setattr(up.m, "_in_use", lambda: False)
    assert up.m.check()[1] and up.did == ["merge"]
    assert up.m.holding()                                                       # until the restart loads it


def test_a_test_short_that_starts_during_the_self_check_holds_the_update(up, monkeypatch):
    """127's re-make, 2026-12-22: the update looked, checked itself for a minute, and went in under the new test."""
    making = []
    monkeypatch.setattr(up.m, "_in_use", lambda: bool(making))
    monkeypatch.setattr(up.m, "_selftest", lambda before, fix=False: (None, None) if fix else making.append(1))
    assert up.m.check() == (None, False)
    assert up.did == [] and up.m._waiting.is_set() and not up.m.holding()


def test_an_update_asked_for_by_hand_is_still_tried_after_the_wait(up, monkeypatch):
    up.saved["skip"] = ["newsha"]
    monkeypatch.setattr(up.m, "_in_use", lambda: True)
    assert up.m.check() == (None, False) and not up.m._waiting.is_set()         # skipped: nothing to wait for
    up.m.check(manual=True)
    assert up.m._waiting.is_set() and up.saved["skip"] == []


def test_a_failed_update_lets_the_studio_go_on(up, monkeypatch):
    monkeypatch.setattr(up.m, "_render_test", lambda state, baseline=False: "it broke")
    assert up.m.check() == (None, False) and not up.m.holding()


def test_the_restart_keeps_trying(up, monkeypatch):
    monkeypatch.setattr(up.m.time, "sleep", lambda s: None)
    busy, did = [False, True, True, False, False][::-1], []                     # somebody speaks just before it
    up.m._restart_when_free(lambda: busy.pop(), lambda: did.append(1))
    assert did == [1] and busy == []


def test_a_test_short_counts_as_being_made(studio_home):  # noqa: F811
    import time
    from studio import db, jobs
    assert not jobs.working()
    db.put("test_pause", {"beat": time.time(), "was_paused": False})
    assert jobs.working() and not jobs.busy()
    db.put("test_pause", {"beat": time.time() - jobs.TEST_STALE - 5})           # its window was closed
    assert not jobs.working()


def test_an_update_waits_between_the_steps_of_a_short(studio_home):  # noqa: F811
    import time
    from studio import config, db, jobs
    config.set_values(enabled=True)
    vid = jobs.create(idem_key="a")
    assert not jobs.mid_short()                                                # only being written: nothing to mix
    db.set_video(vid, state="rendering", updated=time.time())
    assert jobs.mid_short() and not jobs.working()                             # the restart itself never waits for it
    db.set_video(vid, not_before=time.time() + 600)                            # waits for its next try
    assert not jobs.mid_short()
    db.set_video(vid, not_before=0)
    jobs.pause()
    assert not jobs.mid_short()
    jobs.resume()
    db.run("UPDATE videos SET updated=? WHERE id=?", time.time() - jobs.BETWEEN - 5, vid)       # stuck
    assert not jobs.mid_short()
    db.set_video(vid, state="ready", updated=time.time())
    assert not jobs.mid_short()


def test_jarvis_tells_both_sides():
    from conftest import ROOT
    src = (ROOT / "jarvis.py").read_text(encoding="utf-8")
    assert "in_use=lambda: workforce.busy() or nightschool.busy() or background_busy() or mid_short()" in src
    assert "or heavy_program())" in src
    assert "studio_jobs.start(lambda: is_busy() or updater.holding())" in src


def test_a_program_of_its_own_holding_the_heavy_lock_is_seen(studio_home):  # noqa: F811
    """Voice samples made by a script of their own (2026-12-22) only take the lock."""
    import local_brain
    from studio import engines
    assert not local_brain.heavy_running()
    f = open(engines.data_dir() / "heavy.lock", "a+")
    try:
        assert engines._try_lock(f) and local_brain.heavy_running()
    finally:
        engines._unlock(f)
        f.close()
    assert not local_brain.heavy_running()
