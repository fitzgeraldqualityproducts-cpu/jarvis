"""Faster from script to video with the same pictures, and no wasted work around test Shorts (Connor, 2026-12-21)."""
import json
import os
import time
from pathlib import Path

import numpy as np
import pytest

from test_studio_foundation import studio_home  # noqa: F401


# ---------- the quality checks read the video once, in order ----------

def test_sampled_frames_are_the_ones_a_seek_would_give(tmp_path):
    cv2 = pytest.importorskip("cv2")
    from studio import frames
    p = str(tmp_path / "v.mp4")
    w = cv2.VideoWriter(p, cv2.VideoWriter_fourcc(*"mp4v"), 30, (64, 96))
    for i in range(75):
        w.write(np.full((96, 64, 3), i * 3, np.uint8))
    w.release()
    got = [(round(t, 3), int(fr.mean())) for t, fr in frames.sampled(p, 0.5)]
    cap, want = cv2.VideoCapture(p), []
    for f in range(0, 75, 15):
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        want.append((round(f / 30, 3), int(cap.read()[1].mean())))
    cap.release()
    assert got == want and len(got) == 5
    assert [round(t, 2) for t, _ in frames.sampled(p, 0.5, end=1.0)] == [0.0, 0.5, 1.0]
    assert frames.size(p) == (30, 75)


# ---------- a redo round starts from the reviewed pictures ----------

def _pics(folder, n):
    out = {}
    for k in range(n):
        out[k] = folder / f"p{k}.png"
        out[k].write_bytes(b"picture %d" % k)
    return out


REDO = {"redo": {"1": "melted chip"}, "redo_round": 1}


def test_kept_pictures_come_back_only_for_a_redo_of_the_same_script(tmp_path):
    from studio import keptpics
    raws, scenes = _pics(tmp_path, 3), [{"art": "a"}, {"art": "b"}, {"art": "c"}]
    photos = {2: {"id": 5, "painted": tmp_path / "p0.png", "page": "u"}}
    assert keptpics.save(tmp_path, 7, {}, scenes, raws, photos, {"fit": "ok", "blank_scenes": [1]})
    assert keptpics.load(tmp_path, 7, {}, 3) is None                    # not a redo round: everything as usual
    got = keptpics.load(tmp_path, 7, REDO, 3)
    assert got["raws"] == raws and got["scenes"] == scenes and not got["done"]
    assert got["photos"][2]["painted"] == tmp_path / "p0.png" and got["used"] == {"fit": "ok"}
    assert keptpics.load(tmp_path, 8, REDO, 3) is None                  # another script
    assert keptpics.load(tmp_path, 7, REDO, 4) is None                  # another plan
    raws[1].write_bytes(b"something else entirely")
    assert keptpics.load(tmp_path, 7, REDO, 3) is None                  # a picture changed since


def test_a_cut_off_redo_render_does_not_redo_twice(tmp_path):
    from studio import keptpics
    keptpics.save(tmp_path, 7, REDO, [{}, {}], _pics(tmp_path, 2), {}, {})
    assert keptpics.load(tmp_path, 7, REDO, 2)["done"]
    assert not keptpics.load(tmp_path, 7, dict(REDO, redo_round=2), 2)["done"]


def test_only_the_flagged_scene_changes(monkeypatch, tmp_path):
    from studio import keptpics, picfix
    raws = _pics(tmp_path, 4)
    before, new, seen = dict(raws), tmp_path / "new.png", {}
    monkeypatch.setattr(picfix, "prepaint", lambda *a: None)
    monkeypatch.setattr(picfix, "redo", lambda *a, **k: (new, "redone"))
    monkeypatch.setattr(picfix, "fix_dark", lambda *a, only=None: seen.update(dark=only))
    monkeypatch.setattr(picfix, "fix_lettering", lambda *a, only=None: seen.update(letters=only))
    used = {}
    done = keptpics.redo(1, [{}, {}, {}, {}], list("abcd"), raws, {}, tmp_path, used, "hud", REDO,
                         lambda only: seen.update(stills=only))
    assert done == {1} and seen == {"dark": {1}, "letters": {1}, "stills": {1}}
    assert raws == {**before, 1: new} and "3 of 4" in used["kept_pictures"]


def test_the_stills_check_of_a_redo_round_looks_at_the_new_pictures_only(monkeypatch, tmp_path):
    from studio import finalreview, picfix, video
    looked = []
    monkeypatch.setattr(picfix, "peak_scene", lambda *a: None)
    monkeypatch.setattr(finalreview, "stills_check",
                        lambda vid, pics, *a, **k: looked.append(sorted(pics)) or {"bad": {}, "problems": []})
    video._stills_check(1, [{}] * 3, list("abc"), _pics(tmp_path, 3), {}, tmp_path, {}, {}, only={2})
    assert looked == [[2]]


def test_repeats_fixed_in_a_redo_round_move_the_new_picture(monkeypatch, tmp_path):
    from studio import picfix, picmemory
    monkeypatch.setattr(picmemory, "note_many", lambda *a: None)
    monkeypatch.setattr(picfix, "repeats", lambda raws, allowed=(): [(0, 2)])
    monkeypatch.setattr(picfix, "closer_part", lambda src, out, k: out)
    raws = _pics(tmp_path, 3)
    old = dict(raws)
    assert picfix.fix_repeats(1, [{}] * 3, raws, {}, {}, tmp_path, only={0}) == [1]
    assert raws[1] == old[1] and raws[2] == old[2] and raws[0] != old[0]
    assert picfix.fix_repeats(1, [{}] * 3, dict(old), {}, {}, tmp_path, only={1}) == []


def test_word_times_are_worked_out_once_per_recording(tmp_path):
    from studio import keptpics
    wav, calls = tmp_path / "v.wav", []
    wav.write_bytes(b"sound")

    def timer(audio, text, align=None):
        calls.append(text)
        return [{"w": text, "s": 0.0, "e": 1.0}], {"method": "whisperX forced alignment", "matched": 1.0}
    first = keptpics.timed_words(tmp_path, wav, "hi", "whisperx", timer)
    assert keptpics.timed_words(tmp_path, wav, "hi", "whisperx", timer) == first and len(calls) == 1
    wav.write_bytes(b"another take")
    keptpics.timed_words(tmp_path, wav, "hi", "whisperx", timer)
    assert len(calls) == 2


# ---------- several scenes' new pictures in one job ----------

def _fake_painter(monkeypatch, tmp_path):
    import contextlib
    from studio import art, engines, picmemory
    jobs = []

    def run(env, worker, job):
        jobs.append([i["out"] for i in job["images"]])
        for i in job["images"]:
            Path(i["out"]).write_bytes(b"x")
        return {"images": [{"ok": True} for _ in job["images"]]}
    monkeypatch.setattr(engines, "run", run)
    monkeypatch.setattr(engines, "heavy", lambda *a, **k: contextlib.nullcontext())
    monkeypatch.setattr(engines, "outputs_dir", lambda *a: tmp_path)
    monkeypatch.setattr(picmemory, "on", lambda: False)
    monkeypatch.setattr(art, "clip_scores", lambda pics, texts: [[0.5] * len(texts) for _ in pics])
    monkeypatch.setattr(art, "broken", lambda pics, things: [(False, 0.0) for _ in pics])
    return jobs


def test_redo_finds_its_takes_painted_in_one_job(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import picfix
    scenes, lines = [{"art": "a red kite"}, {"art": "a tin cup"}, {"art": "a green hill"}], ["one", "two", "three"]
    alone = _fake_painter(monkeypatch, tmp_path)
    for k in (0, 2):
        picfix.redo(9, scenes, lines, k, {}, "hud", issue="blurry", attempt=1)
    want = sorted(o for j in alone for o in j)
    assert len(alone) == 2 and len(want) == 2 * picfix.REDO_TAKES
    for o in want:
        os.remove(o)
    jobs = _fake_painter(monkeypatch, tmp_path)
    picfix.prepaint(9, scenes, lines, "hud", [(k, {"issue": "blurry", "attempt": 1}) for k in (0, 2)])
    for k in (0, 2):
        assert picfix.redo(9, scenes, lines, k, {}, "hud", issue="blurry", attempt=1)[1] == "redone"
    assert len(jobs) == 1 and sorted(jobs[0]) == want                    # the very same pictures, one model load


def test_apply_redo_paints_everything_ahead(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import picfix
    scenes = [{"art": "a red kite"}, {"art": "a tin cup"}, {"art": "a green hill"}]
    jobs = _fake_painter(monkeypatch, tmp_path)
    raws = _pics(tmp_path, 3)
    meta = {"redo_round": 1, "redo": {"0": "blurry", "1": picfix.PEAK_TAG + "weak", "2": picfix.TEXT_TAG + "AI"}}
    assert picfix.apply_redo(9, scenes, ["one", "two", "three"], raws, {}, {}, "hud", meta) == [1, 2, 3]
    assert len(jobs) == 1 and len(jobs[0]) == 3 * picfix.REDO_TAKES


def test_the_peaks_extra_takes_are_painted_with_the_first_pictures(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import art
    jobs = _fake_painter(monkeypatch, tmp_path)
    monkeypatch.setattr(art, "fit_on", lambda: True)
    monkeypatch.setattr(art, "fit_scores", lambda pics, texts: [0.5 for _ in pics])
    scenes, lines = [{"art": "a red kite"}, {"art": "a giant wave", "peak": True}], ["one", "two"]
    raws = art.raw_pictures(9, scenes, lines, "hud")
    assert len(jobs) == 1 and len(jobs[0]) == 2 + art.PEAK_TAKES and sorted(raws) == [0, 1]
    art.fit(9, scenes, lines, raws, "hud")
    assert len(jobs) == 1                                                # fit found them ready: no second load


# ---------- out of today's Claude calls ----------

def test_a_cut_waiting_for_its_review_is_not_checked_again(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import claude, db, jobs, pipeline, qa, video
    p = tmp_path / "short.mp4"
    p.write_bytes(b"cut")
    vid = db.insert("INSERT INTO videos(title, state, path, meta) VALUES(?,?,?,?)", "t", "validating", str(p), "{}")
    runs, cap = [], [True]

    def spent():
        if cap[0]:
            raise jobs.QuotaWait("used up", time.time() + 1800)

    def check(v):
        runs.append(v)
        spent()
        return {"ok": True, "failed": [], "checks": []}
    monkeypatch.setattr(claude, "check_cap", spent)
    monkeypatch.setattr(qa, "check", check)
    monkeypatch.setattr(video, "metadata", lambda v: {})
    for _ in range(3):
        with pytest.raises(jobs.QuotaWait):
            pipeline.validating(dict(db.video(vid)), None)
    assert len(runs) == 1
    cap[0] = False                                                       # tomorrow
    assert pipeline.validating(dict(db.video(vid)), None) == "ready" and len(runs) == 2


def test_waiting_for_calls_is_logged_once(studio_home):  # noqa: F811
    from studio import db, jobs
    vid = db.insert("INSERT INTO videos(title, state, attempts, meta) VALUES(?,?,?,?)", "t", "validating", 0, "{}")
    for _ in range(3):
        jobs._failed(dict(db.video(vid)), "validating", jobs.QuotaWait("used today's 40", time.time() + 1800))
    assert db.one("SELECT COUNT(*) n FROM errors WHERE video_id=?", vid)["n"] == 1


# ---------- ideas used by test Shorts ----------

def _idea(db, title, until=None, status="in_production"):
    return db.insert("INSERT INTO topics(title, kind, status, score, fresh_until) VALUES(?,?,?,?,?)", title,
                     "trending" if until else "evergreen", status, 70, until)


def test_ideas_only_tested_go_back_on_the_list(studio_home):  # noqa: F811
    from studio import db, topics
    from studio.__main__ import TEST_HOLD
    tested, posted, stale, running = (_idea(db, "a"), _idea(db, "b"), _idea(db, "c", until=time.time() - 5),
                                      _idea(db, "d"))
    for t, state, err in ((tested, "rejected", TEST_HOLD), (tested, "rejected", TEST_HOLD),
                          (posted, "rejected", TEST_HOLD), (posted, "published", None),
                          (stale, "rejected", TEST_HOLD), (running, "scripting", None)):
        db.insert("INSERT INTO videos(topic_id, title, state, error) VALUES(?,?,?,?)", t, "v", state, err)
    assert topics.release_tested() == 1
    st = {r["id"]: r["status"] for r in db.q("SELECT id, status FROM topics")}
    assert st[tested] == "idea" and {st[posted], st[stale], st[running]} == {"in_production"}


def test_a_held_test_does_not_make_the_real_short_a_remake(studio_home):  # noqa: F811
    from studio import db, script
    from studio.__main__ import TEST_HOLD
    body = "lightning strikes earth forty times every second across stormy tropical oceans"
    held = db.insert("INSERT INTO videos(title, state, error) VALUES(?,?,?)", "v", "rejected", TEST_HOLD)
    db.insert("INSERT INTO scripts(video_id, version, body, status) VALUES(?,?,?,?)", held, 1, body, "passed")
    assert script.similar_script(body, 999)[0] == 0
    db.set_video(held, state="published", error=None)
    assert script.similar_script(body, 999) == (1.0, held)


def test_test_shorts_take_no_place_in_an_experiment(studio_home):  # noqa: F811
    from studio import db, experiments
    name = next(n for n, s in experiments.CATALOG.items() if any(experiments._arm_spec(s, a).get("say") for a in s["arms"])
                and experiments._needs_ok(s))
    experiments.start(name)
    db.put("test_pause", {"t": time.time(), "beat": time.time(), "pid": os.getpid()})
    assert experiments.instruction({"id": 5}) == "" and experiments.arm_for(5, assign=True) is None
    assert not experiments.running()["result"]["assign"]
    db.put("test_pause", None)
    experiments.instruction({"id": 5})
    assert "5" in experiments.running()["result"]["assign"]


# ---------- the autopilot's stop ----------

def test_a_later_pass_lifts_a_stop_for_failures_only(studio_home):  # noqa: F811
    from studio import autopilot, config, db
    n = config.general()["stop_after_failures"]
    for k in range(n):
        db.insert("INSERT INTO videos(title, state, idem_key) VALUES(?,?,?)", "v", "failed", f"auto-x-{k}")
    autopilot.halt("the last Shorts failed", streak=True)
    assert not autopilot.clear_streak() and autopilot.halted()
    db.run("UPDATE videos SET state='rejected' WHERE idem_key='auto-x-0'")      # a failed one re-made as a held test
    assert not autopilot.clear_streak() and autopilot.halted()
    db.insert("INSERT INTO videos(title, state, idem_key) VALUES(?,?,?)", "v", "published", "auto-x-9")
    assert autopilot.clear_streak() and not autopilot.halted()
    autopilot.halt("a tool isn't working")                               # any other stop stays until it's sorted out
    assert not autopilot.clear_streak() and autopilot.halted()


def test_a_stop_for_failures_still_tries_one_short_a_day(studio_home, monkeypatch):  # noqa: F811
    from studio import autopilot, config, db, guard, jobs, topics
    config.set_values(autopilot=True, enabled=True, allow_windows=True)
    monkeypatch.setattr(guard, "locked_channel", lambda: "UCx")
    monkeypatch.setattr(topics, "niche", lambda: {"name": "science"})
    monkeypatch.setattr(topics, "pool", lambda now=None: [{"id": 1}])
    monkeypatch.setattr(jobs, "paused", lambda: False)
    now = time.time()
    for k in range(config.general()["stop_after_failures"]):
        db.insert("INSERT INTO videos(title, state, idem_key) VALUES(?,?,?)", "v", "failed", f"auto-x-{k}")
    assert autopilot.maybe_make(now) is None and autopilot.halted()["streak"]      # it stops, as before
    assert autopilot.maybe_make(now + 3600) is None
    vid = autopilot.maybe_make(now + 21 * 3600)
    assert vid and autopilot.halted()                                              # one try, still stopped
    db.set_video(vid, state="failed")
    assert autopilot.maybe_make(now + 22 * 3600) is None                           # failed: not before tomorrow
    vid = autopilot.maybe_make(now + 43 * 3600)
    db.set_video(vid, state="ready")
    autopilot.maybe_make(now + 44 * 3600)
    assert not autopilot.halted()                                                  # passed: making Shorts again
    autopilot.halt("a tool isn't working")
    assert not autopilot.daily_try(now + 99 * 3600)                                # other stops never retry


# ---------- a held test made real on Connor's yes ----------

def test_promote_needs_a_full_pass_and_no_twin(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import db, pipeline, qa, video
    from studio.__main__ import TEST_HOLD
    p = tmp_path / "short.mp4"
    p.write_bytes(b"cut")
    t = _idea(db, "a", status="idea")
    vid = db.insert("INSERT INTO videos(topic_id, title, state, error, path, meta) VALUES(?,?,?,?,?,?)", t, "v",
                    "rejected", TEST_HOLD, str(p), "{}")
    res = {"ok": False, "failed": [{"name": "sources", "detail": "none"}]}
    monkeypatch.setattr(video, "metadata", lambda v: {})
    monkeypatch.setattr(qa, "check", lambda v: res)
    assert pipeline.promote(vid)[0] == "rejected" and db.video(vid)["error"] == TEST_HOLD
    res = {"ok": True, "failed": []}
    twin = db.insert("INSERT INTO videos(topic_id, title, state) VALUES(?,?,?)", t, "v", "published")
    assert pipeline.promote(vid)[0] is None and db.video(vid)["state"] == "rejected"
    db.set_video(twin, state="failed")
    assert pipeline.promote(vid)[0] == "ready" and db.video(vid)["state"] == "ready"
    assert db.one("SELECT status FROM topics WHERE id=?", t)["status"] == "in_production"
    assert pipeline.promote(twin)[0] is None                             # a real failed Short: recheck's job, not this
