"""Mistake-proof pictures, Connor's picks 1-5 (2026-12-14)."""
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw
from test_studio_foundation import studio_home  # noqa: F401


def _pic(path, seed=0, size=(512, 896)):
    a = np.random.default_rng(seed).integers(0, 255, (size[1] // 32, size[0] // 32, 3)).astype("uint8")
    Image.fromarray(a).resize(size, Image.NEAREST).save(path)
    return Path(path)


# ---------- 1: flagged scenes ----------

def test_flagged_maps_frames_to_scenes_and_keeps_picture_problems_only():
    from studio import picfix
    fr = {"frame_lines": [None, 0, 1, 2, 3], "problems": [
        {"frame": 1, "issue": "the first frame is a flat grey photo, nothing to look at", "severity": "major"},
        {"frame": 3, "issue": "the planet picture is soft and painterly", "severity": "minor"},
        {"frame": 4, "issue": "caption cut off at the edge", "severity": "major"},
        {"frame": 5, "issue": "payoff is only a caption over the same Earth photo; nothing shows light circling",
         "severity": "major"},
        {"frame": 9, "issue": "wrong picture", "severity": "major"}]}
    got = picfix.flagged(fr, 4)
    assert sorted(got) == [0, 1, 3] and "soft" in got[1]
    assert picfix.flagged({"problems": fr["problems"]}, 4) == {}          # an old review without the frame map


def test_request_sets_one_round_then_stops(studio_home):  # noqa: F811
    from studio import db, picfix
    vid = db.insert("INSERT INTO videos(title, state, meta) VALUES(?,?,?)", "t", "validating",
                    json.dumps({"scenes": [{}, {}, {}]}))
    fr = {"frame_lines": [None, 0, 1, 2], "score": 6,
          "problems": [{"frame": 3, "issue": "off-topic picture", "severity": "major"}]}
    minor = dict(fr, problems=[dict(fr["problems"][0], severity="minor")])
    assert not picfix.request(vid, dict(minor, score=9))                   # a good Short's small note: no round
    assert picfix.request(vid, fr)
    meta = json.loads(db.video(vid)["meta"])
    assert meta["redo"] == {"1": "off-topic picture"} and meta["redo_round"] == 1
    assert picfix.pending(meta) == {1: "off-topic picture"}
    picfix.clear(vid)
    assert "redo" not in json.loads(db.video(vid)["meta"])
    assert not picfix.request(vid, fr)                                    # one round only (config review_repair)
    assert not picfix.request(vid, {"frame_lines": [None], "problems": []})


def test_final_review_saves_its_frame_map():
    from studio import finalreview
    assert '"frame_lines": [k for _t, k in when]' in Path(finalreview.__file__).read_text()


def test_fix_words_follow_the_issue():
    from studio import picfix
    assert "sharp focus" in picfix.fix_words("soft, painterly planet")
    assert "round sphere" in picfix.fix_words("Earth squashed into an egg")
    assert picfix.fix_words("fine") == ""


def test_redo_falls_back_to_a_closer_crop_of_another_picture(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import art, engines, picfix
    monkeypatch.setattr(engines, "run", lambda *a, **k: {"images": []})     # no new take comes out
    monkeypatch.setattr(art, "object_refs", lambda *a, **k: {})
    raws = {0: _pic(tmp_path / "a.png", 1), 1: _pic(tmp_path / "b.png", 2)}
    scenes = [{"art": "a red car on a road"}, {"art": "a red car on a road at night"}]
    got, how = picfix.redo(1, scenes, ["one", "two"], 1, raws, "hud", issue="glitched car")
    assert how == "stand_in" and Path(got) != raws[1] and Path(got).exists()


def test_apply_redo_replaces_flagged_scenes(monkeypatch, tmp_path):
    from studio import picfix
    new = _pic(tmp_path / "new.png", 9)
    monkeypatch.setattr(picfix, "redo", lambda *a, **k: (new, "redone"))
    raws = {0: _pic(tmp_path / "a.png", 1), 1: _pic(tmp_path / "b.png", 2)}
    photos, used = {1: {"page": "x"}}, {}
    scenes = [{"art": "a"}, {"art": "b", "shots": [{"art": "b"}, {"art": "c"}]}]
    done = picfix.apply_redo(1, scenes, ["x", "y"], raws, photos, used, "hud", {"redo": {"1": "off-topic"},
                                                                                "redo_round": 1})
    assert done == [2] and raws[1] == new and 1 not in photos and len(scenes[1]["shots"]) == 1
    assert "redid scene(s) [2]" in used["review_redo"]
    assert picfix.apply_redo(1, scenes, ["x"], raws, {}, {}, "hud", {}) == []


def test_pipeline_and_test_command_run_the_repair_round():
    from studio import __main__ as cli, pipeline
    src = Path(pipeline.__file__).read_text()
    assert "picfix.request(v[\"id\"], fr)" in src and 'return "rendering"' in src
    assert "picfix.request(vid," in Path(cli.__file__).read_text()


# ---------- 2: no failing picture kept ----------

def test_failing_pictures_are_replaced_unless_switched_off(monkeypatch, tmp_path):
    from studio import config, picfix
    new = _pic(tmp_path / "new.png", 9)
    monkeypatch.setattr(picfix, "redo", lambda *a, **k: (new, "redone"))
    raws = {0: _pic(tmp_path / "a.png", 1), 1: _pic(tmp_path / "b.png", 2)}
    used = {}
    assert picfix.replace_failing(1, [{}, {}], ["", ""], raws, {1: {}}, {0: "soft", 1: "soft"}, used, "hud") == \
        ["1 (redone)"]
    assert raws[0] == new and raws[1] != new                              # a real photo is left to its own checks
    monkeypatch.setattr(config, "general", lambda: {"keep_failing": True})
    assert picfix.replace_failing(1, [{}], [""], raws, {}, {0: "soft"}, {}, "hud") == []


# ---------- 3: no repeats ----------

def test_repeats_are_found_and_shown_from_another_part(tmp_path):
    from studio import picfix
    a = _pic(tmp_path / "a.png", 1)
    big = Image.open(a).resize((1080, 1920))
    big.save(tmp_path / "a_big.png")                                       # the same picture, bigger
    raws = {0: a, 1: _pic(tmp_path / "b.png", 2), 2: tmp_path / "a_big.png", 3: tmp_path / "a_big.png"}
    assert picfix.repeats(raws) == [(0, 2), (0, 3)]
    assert picfix.repeats(raws, allowed={3}) == [(0, 2)]
    used = {}
    done = picfix.fix_repeats(1, [{}] * 4, raws, {}, used, tmp_path, allowed={3})
    assert done == [3] and picfix.repeats({0: a, 2: raws[2]}) == []
    assert "scene(s) [3]" in used["repeats"]


def test_repeated_planets_are_drawn_from_other_views(monkeypatch, tmp_path):
    from studio import space
    src = tmp_path / "earth.jpg"
    im = Image.new("RGB", (1600, 1200))
    d = ImageDraw.Draw(im)
    d.ellipse((500, 300, 1100, 900), fill=(60, 110, 200))
    d.ellipse((600, 400, 760, 520), fill=(240, 240, 240))                 # a cloud, so a turn shows
    im.save(src)
    cut = tmp_path / "earth.png"
    space._cut(src, cut, "earth")
    monkeypatch.setattr(space, "cutout", lambda b: (cut, {"title": b, "page": "x", "source": "nasa"}))
    monkeypatch.setattr(space, "bodies_on", lambda: True)
    scenes = [{"art": "the Earth seen whole from space", "real": "Earth"} for _ in range(3)]
    raws = {k: tmp_path / f"art_{k}.png" for k in range(3)}
    space.apply(90, scenes, ["a", "b", "c"], raws, {}, {}, tmp_path)
    from studio import picfix
    assert picfix.repeats(raws) == []                                     # video 90: one Earth in 3 scenes


# ---------- 4: key thing ----------

def test_key_of_uses_the_storyboard_shows_only_when_new():
    from studio import picfix
    assert picfix.key_of({"art": "Earth from space", "shots": [{"shows": "light racing around Earth"}]}) == \
        "light racing around Earth"
    assert picfix.key_of({"art": "Earth from space", "shots": [{"shows": "Earth from space"}]}) == ""
    assert picfix.key_of({"art": "x", "shots": [{"shows": "closer"}]}) == ""
    assert picfix.key_of({"art": "x"}) == ""


def test_key_check_retakes_and_keeps_only_a_better_take(monkeypatch, tmp_path):
    from studio import art, picfix
    good, bad = _pic(tmp_path / "beam.png", 5), _pic(tmp_path / "earth.png", 6)

    def clip(images, texts):                                # the beam picture shows the key thing, Earth doesn't
        return [[0.30 if (Path(im) == good) == (t.startswith("a picture of light")) else 0.25 for t in texts]
                for im in images]
    monkeypatch.setattr(art, "CLIP_SCORE", clip)
    monkeypatch.setattr(art, "fit_on", lambda: True)
    monkeypatch.setattr(picfix, "redo", lambda *a, **k: (good, "redone"))
    scenes = [{"art": "Earth from space", "shots": [{"shows": "light racing around Earth"}]}]
    raws, photos, used = {0: bad}, {0: {"drawn": True}}, {}
    assert picfix.check_keys(90, scenes, ["It circled Earth 7.5 times!"], raws, photos, used, "hud") == [1]
    assert raws[0] == good and 0 not in photos and "scene(s) [1]" in used["key_check"]
    raws, photos = {0: bad}, {0: {"page": "real photo"}}                  # a real photo is never painted over
    assert picfix.check_keys(90, scenes, ["x"], raws, photos, {}, "hud") == [] and raws[0] == bad


# ---------- 5: calibration ----------

def test_calibrate_reports_catches_and_suggests_settings():
    from studio import picfix
    rows = ([{"video": 1, "scene": k, "issue": "soft picture", "fit": 0.18, "soft": 0.03, "broken": -0.01,
              "key": None} for k in range(3)] +
            [{"video": 2, "scene": k, "issue": "", "fit": 0.27 + k / 100, "soft": -0.04, "broken": -0.02,
              "key": 0.01} for k in range(8)])
    rep = picfix.calibrate(rows)
    c = rep["checks"]["soft_margin"]
    assert c["caught_now"] == 3 and c["good_failed_now"] == 0
    f = rep["checks"]["picture_fit_floor"]
    assert f["caught_now"] == 0 and f["caught_suggested"] == 3 and f["good_failed_suggested"] == 0
    assert rep["caught_any_suggested"] == 3 and rep["missed"] == []
    assert "3 of 3" in picfix.report_text(rep)


def test_checkcal_command_exists():
    from studio import __main__ as cli
    assert callable(cli._checkcal) and "checkcal" in Path(cli.__file__).read_text()
