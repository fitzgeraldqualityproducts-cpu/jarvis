"""What the third make of the held test Short 124 (Voyager 1, 2026-12-22, 7/10) still got wrong: a blue Sun in place of
a borrowed Voyager, a sunset over the closing line about Voyager, "1 times" on a bar, and a painted radio dish."""
import json

import pytest

from studio import craft, edit, photofirst, picfix, rules, space, video

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")

VOYAGER = {"id": "PIA04495", "shows": "craft", "drawn": True}


def _disc(path, rgb):
    yy, xx = np.mgrid[:200, :200]
    a = np.zeros((200, 200, 4), np.uint8)
    a[(yy - 100) ** 2 + (xx - 100) ** 2 < 90 ** 2] = (*rgb, 255)
    Image.fromarray(a, "RGBA").save(path)


def test_nasas_drawing_of_a_probe_is_never_drawn_again_as_a_planet(tmp_path, monkeypatch):
    assert not space.redrawable(VOYAGER) and space.redrawable({"drawn": True}) and not space.redrawable(None)
    monkeypatch.setattr(picfix, "repeats", lambda raws, allowed: [(1, 2)])
    monkeypatch.setattr(space, "variant", lambda *a, **k: pytest.fail("Voyager was drawn again"))
    monkeypatch.setattr(picfix, "closer_part", lambda src, out, k: out)
    raws = {1: tmp_path / "v.png", 2: tmp_path / "v.png"}
    scenes = [{}, {}, {"art": "bright sun over a beach"}]
    assert picfix.fix_repeats(124, scenes, raws, {1: VOYAGER, 2: dict(VOYAGER)}, {}, tmp_path) == [3]
    assert raws[2].name == "unrepeat_03.png"


def test_a_blue_sun_kept_from_before_is_cut_again(tmp_path, monkeypatch):
    from studio import footage
    monkeypatch.setattr(space, "store", lambda: tmp_path)
    monkeypatch.setattr(space, "pick_on", lambda: True)
    monkeypatch.setattr(footage, "commons_on", lambda: False)
    monkeypatch.setattr(footage, "_nasa_photo", lambda *a, **k: (tmp_path / "new.png", {"id": "new"}))
    monkeypatch.setattr(space, "_cut", lambda src, out, body="": _disc(out, (250, 170, 60)))
    (tmp_path / "sun.json").write_text(json.dumps({"id": "old"}))
    _disc(tmp_path / "sun.png", (40, 90, 200))
    assert space.cutout("sun")[1]["id"] == "new"
    monkeypatch.setattr(footage, "_nasa_photo", lambda *a, **k: pytest.fail("a good cut-out is kept"))
    assert space.cutout("sun")[1]["id"] == "new"


def test_the_line_about_the_probe_keeps_its_picture():
    scenes = [{}, {"peak": True}, {"real": "Voyager 1", "art": "Voyager 1 small in space"}]
    raws, photos = {0: "a", 1: "sunset", 2: "voyager"}, {2: dict(VOYAGER)}
    assert craft.is_probe(scenes[2])
    assert not video.end_on_peak(scenes, raws, photos, 1) and raws[2] == "voyager" and 2 in photos
    scenes[2] = {"art": "a comment bubble"}                       # not about the probe: the peak's picture, as before
    assert video.end_on_peak(scenes, raws, photos, 1) and raws[2] == "sunset"


def test_a_sun_scene_shows_the_sun_not_a_borrowed_probe(tmp_path, monkeypatch):
    from studio import art
    monkeypatch.setattr(video, "_photo_instead", lambda *a, **k: False)
    monkeypatch.setattr(art, "lendable", lambda scenes, pool, k: pool)
    monkeypatch.setattr(space, "bodies_on", lambda: True)
    monkeypatch.setattr(space, "draw_bodies", lambda bl, out, **k: (out, [{"id": "sun", "title": "Sun"}]))
    scenes = [{}, {"real": "Voyager 1", "art": "Voyager 1"}, {"art": "bright sun pouring light onto a beach"},
              {"art": "a city street"}]
    raws = {1: "voyager.png"}
    photos, how = {1: dict(VOYAGER)}, {}
    video._stand_ins(scenes, raws, photos, [2, 3], how, tmp_path, video_id=124)
    assert raws[2].name == "standin_space_03.png" and photos[2]["id"] == "sun" and space.redrawable(photos[2])
    assert raws[3] == "voyager.png" and photos[3]["id"] == "PIA04495"        # no planet named: borrowed, as before


def test_times_bars_have_true_lengths_and_no_one_times():
    sc = {"type": "compare", "unit": "times",
          "items": [{"label": "To the Sun", "value": 1}, {"label": "To Voyager 1", "value": 173}]}
    got, _notes = rules.heard_only("So your text goes 173 times farther than the Sun.", sc, "a text to Voyager 1")
    ov = edit.overlay(got)
    assert [i["text"] for i in ov["items"]] == ["", "173 times"]
    assert ov["note"] == "" and ov["items"][0]["frac"] < 0.02 and ov["items"][1]["frac"] == 1
    far = edit.overlay({"type": "compare", "unit": "km", "items": [{"label": "a", "value": 1}, {"label": "b", "value": 900}]})
    assert far["note"] == "log scale"                               # other units keep the log scale


def test_times_as_far_is_the_same_thing_as_times():
    """Short 133 (2026-12-23): the unit was "times as far", so "1 times as far" and a log scale came back."""
    sc = {"type": "compare", "unit": "times as far",
          "items": [{"label": "Sun", "value": 1}, {"label": "Voyager 1", "value": 173}]}
    got, _notes = rules.heard_only("That's 173 times as far as the Sun.", sc)
    ov = edit.overlay(got)
    assert [i["text"] for i in ov["items"]] == ["", "173 times"] and ov["note"] == "" and ov["items"][0]["frac"] < 0.02
    assert rules.times_unit("x") and rules.times_unit("Times farther")
    assert not rules.times_unit("x-rays") and not rules.times_unit("km") and not rules.times_unit(None)


def test_a_radio_dish_is_a_real_photo_first():
    assert photofirst.want({"art": "giant radio dish at dawn aimed at the sky"}) == "radio dish"
    assert photofirst.want({"art": "a satellite dish on a roof"}) == "radio dish"
    assert photofirst.thing_of("a satellite over Earth") == "satellite"
    assert photofirst.thing_of("a big telescope dome") == "telescope"
    assert photofirst.thing_of("Voyager 1 glides toward us, its huge white dish blazing") == ""


def test_a_dull_sun_glows_and_a_bright_one_is_left_alone():
    rng = np.random.default_rng(1)
    a = np.clip(rng.normal((100, 85, 54), 12, (120, 120, 3)), 0, 255).astype(np.uint8)
    lit = np.ones((120, 120), bool)
    r, g, b = space.glowing_sun(a, lit).reshape(-1, 3).mean(0)
    assert r > 220 and r > g > b and b < 0.5 * r
    bright = np.full((20, 20, 3), (240, 150, 40), np.uint8)
    assert space.glowing_sun(bright, np.ones((20, 20), bool)) is bright


def test_a_wide_photos_crop_goes_where_the_thing_is(tmp_path, monkeypatch):
    from studio import art
    a = np.zeros((450, 1600, 3), np.uint8)
    a[:, 1020:1250] = (255, 255, 255)                                    # the thing, right of the middle
    Image.fromarray(a).save(tmp_path / "wide.png")
    monkeypatch.setattr(art, "fit_on", lambda: True)
    monkeypatch.setattr(art, "clip_scores", lambda ps, texts: [
        [0.2 + 0.1 * float((np.asarray(Image.open(p).convert("L")) > 128).mean())] for p in ps])
    art.framed_photo(tmp_path / "wide.png", tmp_path / "out.png", thing="radio dish", scan=False)
    assert (np.asarray(Image.open(tmp_path / "out.png").convert("L")) > 128).mean() > 0.6
    monkeypatch.setattr(art, "clip_scores", lambda ps, texts: pytest.fail("no thing: the middle, unasked"))
    art.framed_photo(tmp_path / "wide.png", tmp_path / "mid.png", scan=False)
    assert (np.asarray(Image.open(tmp_path / "mid.png").convert("L")) > 128).mean() == 0
    assert photofirst.crop_thing("radio dish") == "radio dish" and photofirst.crop_thing("beach") == ""
    assert photofirst.crop_thing("Voyager 1") == ""


def test_a_real_sun_photo_glows_too_and_a_sunrise_keeps_its_colours(tmp_path):
    """Short 127 (2026-12-22) opened on a murky brown Sun; only the cut-out Sun was made to glow."""
    import numpy as np
    from PIL import Image
    from studio import space
    rng = np.random.default_rng(1)
    brown = (np.array([92, 60, 34]) * rng.uniform(0.6, 1.2, (300, 200, 1))).astype(np.uint8)
    p = tmp_path / "sun.png"
    Image.fromarray(brown).save(p)
    assert space.sun_colours(p, "Sun")
    a = np.asarray(Image.open(p)).reshape(-1, 3).mean(0)
    assert a[0] > 170 and a[0] > a[1] > a[2]
    Image.fromarray(brown).save(p)
    assert not space.sun_colours(p, "Mars")
    sky = brown.copy()
    sky[:150] = (90, 130, 200)
    Image.fromarray(sky).save(p)
    assert not space.sun_colours(p, "Sun") and (np.asarray(Image.open(p)) == sky).all()


def test_a_photo_with_a_number_printed_on_it_comes_last(tmp_path, monkeypatch):
    from studio import space
    monkeypatch.setattr(space, "whole", lambda p, b: True)
    monkeypatch.setattr(space, "natural", lambda p, b="": True)
    monkeypatch.setattr(space, "disc", lambda p: {"share": 0.5})
    monkeypatch.setattr(space, "vivid", lambda p: 1.0 if "57" in str(p) else 0.4)
    monkeypatch.setattr(space, "_written", lambda p: "57" in str(p))
    score = space.judge("Sun")
    assert score("clean.jpg") > score("with_57.jpg") > -9


def test_one_of_a_thing_is_not_written_as_many():
    """Short 139 (2026-12-29): the bar for one Moon trip read "1 trips (about)"."""
    from studio import edit, rules
    one = {"trips (about)": "trip (about)", "days": "day", "pages": "page", "school buses": "school bus", "feet": "foot",
           "inches": "inch", "miles per hour": "mile per hour", "light years": "light year", "centuries": "century",
           "Earths across": "Earth across", "times": "times", "hertz": "hertz", "degrees Celsius": "degrees Celsius",
           "km": "km", "": "", "%": "%", "glass": "glass"}
    assert {u: rules.unit_for(1, u) for u in one} == one
    assert rules.unit_for(8, "trips (about)") == "trips (about)" and rules.unit_for(1.5, "days") == "days"
    assert rules.unit_for(None, "days") == "days" and rules.unit_for(1, None) == ""
    ov = edit.overlay({"type": "compare", "unit": "trips (about)", "items": [
        {"label": "Earth to the Moon", "value": 1}, {"label": "Asteroid to asteroid", "value": 8}]})
    assert [i["text"] for i in ov["items"]] == ["1 trip (about)", "8 trips (about)"]
    from studio import video
    for kind in ("compare", "scale"):                             # the plain look, without the animated bars
        video.draw_scene({"type": kind, "unit": "trips", "items": [{"label": "A", "value": 1}, {"label": "B", "value": 8}]},
                         video.palette())
