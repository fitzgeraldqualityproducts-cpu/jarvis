"""Connor's four picks to let the Shorts studio run by itself (2026-12-28): a status page for the daily check, small
faults repaired, a broken picture made again once, a weak opening redrawn, and one small test always running."""
import json
import time
from pathlib import Path

import pytest

from studio import config, db, experiments, jobs, picfix, pipeline, script, statusfile
from test_studio_foundation import studio_home  # noqa: F401

GLITCH = {"frame": 2, "issue": "The asteroid is smeared and glitchy", "severity": "major", "kind": "broken"}
SCENES = [{"type": "headline", "text": "How cold?", "art": "a car", "picture": {"thing": "a red car"}, "look": "a red car"},
          {"type": "number", "value": 19, "unit": "degrees", "label": "per mile", "art": "clouds"},
          {"type": "steps", "items": ["a", "b"], "art": "sky"}]
FR = {"score": 7, "visual_hook": 8, "problems": [], "frame_lines": [None, 0, 1, 2]}


@pytest.fixture(autouse=True)
def home(studio_home, monkeypatch):  # noqa: F811
    monkeypatch.setattr(config, "enabled", lambda: True)
    return studio_home


def _short(state="ready", key="auto-1", **meta):
    now = time.time()
    return db.insert("INSERT INTO videos(state, idem_key, title, created, updated, meta) VALUES(?,?,?,?,?,?)", state, key,
                     "Belt", now, now, json.dumps(dict({"scenes": SCENES, "final_review": FR}, **meta)))


def _meta(vid):
    return json.loads(db.video(vid)["meta"])


def _set(vid, **kw):
    db.set_video(vid, meta=json.dumps(dict(_meta(vid), **kw)))


# ---------- a broken picture ----------

def test_a_broken_picture_is_made_again_once_then_dropped(monkeypatch):
    monkeypatch.setattr(script, "broken_hold_on", lambda: True)
    vid = _short(final_review=dict(FR, score=5, problems=[GLITCH]))
    assert pipeline.ready(dict(db.video(vid)), None) == "rendering"
    m = _meta(vid)
    assert list(m["redo"]) == ["0"] and m["broken_round"]                # frame 2 shows the first line
    with pytest.raises(jobs.Permanent, match="dropped"):
        pipeline.ready(dict(db.video(vid)), None)


def test_only_the_autopilots_own_shorts_and_not_one_connor_approved(monkeypatch):
    monkeypatch.setattr(script, "broken_hold_on", lambda: True)
    bad = dict(FR, problems=[GLITCH])
    for vid in (_short(key="test-1", final_review=bad), _short(key="auto-2", final_review=bad, review_ok=True)):
        assert not script.remakes_itself(vid)
    mine = _short(key="auto-3", final_review=bad)
    assert script.remakes_itself(mine)
    monkeypatch.setattr(script, "_near_miss_hold", lambda v: "originality 5")
    assert not script.remakes_itself(mine)


def test_a_clean_cut_beats_a_broken_one_with_a_better_score():
    best = {"score": 6, "final_review": dict(FR, score=6, problems=[GLITCH])}
    assert picfix._beats({"broken_round": True}, dict(FR, score=5), best)
    assert not picfix._beats({"broken_round": True}, dict(FR, score=4), best)
    assert not picfix._beats({}, dict(FR, score=5), best)


# ---------- small faults ----------

def _text_fault(**kw):
    return _short("validating", render={"line_starts": [0, 3, 8, 12], "core_rules": {"end_card": {"start": 11}}}, **kw)


def test_a_text_fault_takes_that_scenes_text_away_once():
    vid = _text_fault(screen_block=['"a" and "b" show the same number twice at 4 s'])
    failed = [{"name": "words on screen read back", "detail": "x at 4 s"}]
    assert picfix.repair_request(vid, failed)
    m = _meta(vid)
    assert m["plain_scenes"] == [1] and m["redo"]["1"].startswith(picfix.PLAIN_TAG)
    assert picfix.plain_scenes(m, 3) == {1}
    assert picfix.plain_scenes(dict(m, redo={}), 3) == set()              # a new make has all its text again
    assert not picfix.repair_request(vid, failed)


@pytest.mark.parametrize("failed,block", [
    ([{"name": "words on screen read back", "detail": ""}], ['"x" on screen at 11.5 s isn\'t in the script']),   # end card
    ([{"name": "words on screen read back", "detail": ""}, {"name": "sources", "detail": ""}], ["x at 4 s"]),
    ([{"name": "loudness", "detail": "scene 1"}], []), ([], [])])
def test_anything_else_still_fails(failed, block):
    vid = _text_fault(screen_block=block)
    assert not picfix.repair_request(vid, failed) and "repair_round" not in _meta(vid)


def test_writing_still_in_the_picture_borrows_another():
    vid = _text_fault(screen_block=['"spunod" on screen at 9 s isn\'t in the script'], text_redo_round=1,
                      screen_stray=[{"text": "spunod", "t": 9.0}])
    assert picfix.repair_request(vid, [{"name": "words on screen read back", "detail": ""}])
    assert _meta(vid)["redo"] == {"2": picfix.BORROW_TAG + "writing in the picture"}


def test_a_scene_without_text_has_no_counter_and_no_diagram():
    from studio import edit, qa, video
    plain = [picfix.without_text(s) for s in SCENES]
    assert video.huds(plain) == [None] * 3 and edit.overlays(plain) == {} and qa.screen_numbers(plain) == []
    assert plain[1]["art"] == "clouds" and SCENES[1]["value"] == 19


def test_the_repair_round_keeps_the_picture(monkeypatch):
    raws, used = {0: Path("a.png"), 1: Path("b.png"), 2: Path("c.png")}, {}
    monkeypatch.setattr(picfix, "redo", lambda *a, **k: pytest.fail("no picture is redrawn"))
    meta = {"redo": {"1": picfix.PLAIN_TAG + "words"}, "redo_round": 1}
    assert picfix.apply_redo(1, SCENES, ["", "", ""], raws, {}, used, "hud", meta) == []
    assert raws[1] == Path("b.png")


# ---------- a weak opening ----------

WEAK = dict(FR, visual_hook=4, opening_picture="a red car hanging nose-up among icy storm clouds")


def test_a_weak_opening_gets_one_round():
    vid = _short("validating", final_review=WEAK, redo_round=1, redo_history=[{"round": 1, "scenes": [2], "score": 6}])
    assert picfix.request(vid, WEAK)
    m = _meta(vid)
    assert m["redo"] == {"0": picfix.OPENING_TAG + WEAK["opening_picture"]} and m["redo_round"] == 2
    assert not picfix.request(vid, dict(WEAK, score=8))


def test_it_shares_the_round_other_pictures_already_get():
    vid = _short("validating")
    fr = dict(WEAK, score=5, problems=[{"frame": 3, "issue": "the clouds are blurry", "severity": "major"}])
    assert picfix.request(vid, fr)
    m = _meta(vid)
    assert set(m["redo"]) == {"0", "1"} and m["redo_round"] == 1 and len(m["redo_history"]) == 1
    assert m["redo_history"][0]["scenes"] == [1, 2]


def test_a_good_opening_changes_nothing():
    for fr in (FR, dict(FR, visual_hook=5), dict(FR, visual_hook=None)):
        assert not picfix.request(_short("validating", key=None), fr)
    assert picfix.weak_opening(dict(FR, visual_hook=5, phone={"stops_scroll": False}))


def test_a_tie_keeps_the_new_opening_only_when_clearly_better():
    best = {"score": 7, "final_review": WEAK}
    assert picfix._beats({"opening_round": True}, dict(FR, visual_hook=6), best)
    assert not picfix._beats({"opening_round": True}, dict(FR, visual_hook=5), best)
    assert not picfix._beats({"opening_round": True}, dict(FR, score=6, visual_hook=9), best)
    assert not picfix._beats({}, dict(FR, visual_hook=9), best)


def test_the_new_opening_is_drawn_from_the_reviews_words(monkeypatch):
    seen, raws, used = [], {0: Path("a.png"), 1: Path("b.png")}, {}

    def redo(vid, scenes, lines, k, raws, look, issue="", extra="", attempt=1):
        seen.append(scenes[k])
        return Path("new.png"), "redone"
    monkeypatch.setattr(picfix, "redo", redo)
    meta = {"redo": {"0": picfix.OPENING_TAG + WEAK["opening_picture"]}, "redo_round": 1}
    scenes = [dict(s) for s in SCENES[:2]]
    assert picfix.apply_redo(1, scenes, ["How cold?", ""], raws, {}, used, "hud", meta) == [1]
    assert seen[0]["art"] == WEAK["opening_picture"] and "picture" not in seen[0] and "look" not in seen[0]
    assert raws[0] == Path("new.png")
    monkeypatch.setattr(picfix, "redo", lambda *a, **k: (Path("borrowed.png"), "stand_in"))
    raws[0] = Path("a.png")
    assert picfix.apply_redo(1, scenes, ["How cold?", ""], raws, {}, used, "hud", meta) == [] and raws[0] == Path("a.png")


# ---------- one test always running ----------

def test_the_next_test_starts_by_itself(monkeypatch):
    now = time.time()
    monkeypatch.setattr(config, "general", lambda real=config.general: dict(real(), autopilot=True))
    assert experiments.maybe_start(now) == "hook_style" and experiments.maybe_start(now) is None
    db.run("UPDATE experiments SET status='done', ended=?", now)
    assert experiments.maybe_start(now) == "length"
    experiments.stop(now=now)                                             # one Connor stops is never started again
    assert experiments.maybe_start(now) is None
    assert experiments.next_auto(now + 61 * 86400) == "hook_style"


def test_no_test_starts_while_shorts_are_off(monkeypatch):
    monkeypatch.setattr(config, "general", lambda real=config.general: dict(real(), autopilot=False))
    assert experiments.maybe_start() is None
    monkeypatch.setattr(config, "general", lambda real=config.general: dict(real(), autopilot=True, auto_tests=False))
    assert experiments.maybe_start() is None


def test_both_kinds_of_hook_pass_the_hook_rules():
    from studio import rules
    assert "one question" in experiments.CATALOG["hook_style"]["arms"]["question"]
    for h in ("How heavy is the cloud over your house?", "A million pounds, floating over your house. How?"):
        assert rules.hook_shape_problems(h) == [] and script.hook_checks(h) == []


# ---------- the status page ----------

def _posted(hours, now):
    iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - hours * 3600))
    db.insert("INSERT INTO published(video_id, youtube_id, title, privacy, published_at) VALUES(?,?,?,?,?)", 900 + hours,
              f"y{hours}", "Clouds", "public", iso)


def test_the_page_says_when_posting_stopped(monkeypatch):
    now = time.time()
    monkeypatch.setattr(config, "general", lambda real=config.general: dict(real(), autopilot=True, min_free_gb=0))
    monkeypatch.setattr("studio.health._free_gb", lambda p: 50)
    _posted(70, now)
    assert any("Nothing has been posted for 70 hours" in p for p in statusfile.problems(now))
    _posted(20, now)
    assert statusfile.problems(now) == [] and "Nothing." in statusfile.build(now)


def test_the_page_names_shorts_that_need_connor(monkeypatch):
    monkeypatch.setattr(script, "broken_hold_on", lambda: True)
    bad = dict(FR, problems=[GLITCH])
    mine, his = _short(final_review=bad), _short(key="test-9", final_review=bad)
    text = "\n".join(statusfile.problems())
    assert f"Short {his} " in text and f"Short {mine} " not in text       # the first one settles itself
    stuck = _short("rendering", key="auto-8")
    db.run("UPDATE videos SET updated=? WHERE id=?", time.time() - 20 * 3600, stuck)
    assert f"Short {stuck} (\"Belt\") hasn't moved for 20 hours" in "\n".join(statusfile.problems())


def test_written_every_few_hours_and_sent_to_one_file(monkeypatch):
    from studio import drive
    calls, now = [], time.time()
    monkeypatch.setattr(drive, "connected", lambda: True)
    monkeypatch.setattr(drive, "_find", lambda key: {"id": "f1"} if key == statusfile.KEY else None)
    monkeypatch.setattr(drive, "_call", lambda m, url, *a, **k: calls.append((m, url, k["data"])) or {"id": "f1"})
    path = statusfile.maybe_write(now)
    assert Path(path).read_text(encoding="utf-8").startswith("# Shorts status")
    assert calls[0][:2] == ("PATCH", f"{drive.UPLOAD}/f1") and b"Needs Connor" in calls[0][2]
    assert statusfile.maybe_write(now + 3600) is None and statusfile.maybe_write(now + 4 * 3600)
    monkeypatch.setattr(config, "enabled", lambda: False)                 # the Mac, whose studio is handed over
    assert statusfile.maybe_write(now + 9 * 3600) is None
