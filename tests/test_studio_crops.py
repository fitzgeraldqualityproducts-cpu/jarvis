"""Short 121 (2026-12-22): blurry crops of crops on a bare wall, and a good "pounds" read upside down as "spunod"."""
import numpy as np
import pytest
from PIL import Image

from studio import art, crops, picfix, screentext


def _room(path, x0, wide=160, w=512, h=896):
    """A bare wall with one detailed thing on it, x0 pixels from the left."""
    a = np.full((h, w, 3), 120, np.uint8)
    a[300:600, x0:x0 + wide] = np.random.default_rng(1).integers(0, 255, (300, wide, 3), np.uint8)
    Image.fromarray(a).save(path)
    return path


def _busy(path, w=512, h=896):
    Image.fromarray(np.random.default_rng(2).integers(0, 255, (h, w, 3), np.uint8)).save(path)
    return path


@pytest.mark.parametrize("suffix", [".png", ".jpg"])
def test_crops_of_crops_stop_before_they_blur(tmp_path, suffix):
    src = _busy(tmp_path / f"scene{suffix}")
    one = art.reframe(src, tmp_path / f"standin{suffix}", 0)
    assert crops.zoom_of(one) == pytest.approx(1.3, abs=0.01) and Image.open(one).size == (512, 896)
    two = picfix.closer_part(one, tmp_path / f"unrepeat{suffix}", 0)          # asked for 1.6x more
    assert crops.zoom_of(two) == pytest.approx(crops.MAX_ZOOM, abs=0.02)
    assert picfix.closer_part(two, tmp_path / f"again{suffix}", 1) is None     # the picture is kept as it is
    assert art.reframe(two, tmp_path / f"more{suffix}", 1) == two
    assert art.closer(two, {"depth": str(two)}, tmp_path, 0) is None


def test_one_crop_is_as_close_as_before(tmp_path):
    src = _busy(tmp_path / "a.png")
    for k, z in enumerate(picfix.ZOOMS):
        assert crops.zoom_of(picfix.closer_part(src, tmp_path / f"b{k}.png", k)) == pytest.approx(z, abs=0.01)
    assert crops.plan(src, 1.3, ((0, 0.5), (1, 0.5)), 1)[0] == pytest.approx(1 - 1 / 1.3, abs=0.01)   # its usual part


def test_a_bare_wall_is_never_the_part_shown(tmp_path):
    src = _room(tmp_path / "room.png", 340)
    whole = crops.detail(np.asarray(Image.open(src).convert("L")))
    for k in range(5):
        got = picfix.closer_part(src, tmp_path / f"c{k}.png", k)
        z = crops.zoom_of(got)
        # enlarging spreads the same detail over more pixels, so it is compared at the picture's own size
        assert crops.detail(np.asarray(Image.open(got).convert("L"))) * z > crops.BARE * whole


def test_picture_sharp_copy_and_depth_show_the_same_part(tmp_path):
    src = _room(tmp_path / "room.png", 400, 100)
    hd = tmp_path / "room_hd.png"
    Image.open(src).resize((1024, 1792)).save(hd)
    depth = tmp_path / "room_depth.png"
    Image.fromarray(np.tile(np.arange(512, dtype=np.uint16) * 100, (896, 1))).save(depth)
    got, e = art.closer(src, {"depth": str(depth), "hd": str(hd)}, tmp_path, 2)
    left = np.asarray(Image.open(e["depth"]))[0, 5] / 100
    a = np.asarray(Image.open(got).convert("L").resize((128, 224)), np.float32)
    b = np.asarray(Image.open(e["hd"]).convert("L").resize((128, 224)), np.float32)
    assert np.abs(a - b).mean() < 6 and Image.open(e["hd"]).size == (1024, 1792)
    assert left > 50                                               # the right-hand part, where the thing is


def test_a_scene_borrows_an_uncropped_picture_when_there_is_one(tmp_path):
    from studio import video
    whole = _busy(tmp_path / "whole.png")
    far = picfix.closer_part(whole, tmp_path / "unrepeat_02.png", 2)
    scenes = [{"art": "a room"}, {"art": "a room"}, {"art": "a room"}, {"art": "a room"}]
    raws, how = {0: whole, 1: far, 2: _busy(tmp_path / "bad.png")}, {}
    video._stand_ins(scenes, raws, {}, [2], how, tmp_path)                    # scene 2 is nearer, but a crop already
    assert crops.zoom_of(raws[2]) == pytest.approx(1.3, abs=0.01)
    got, _ = art.no_blank(scenes, {0: whole, 1: far}, 2, tmp_path)
    assert crops.zoom_of(got) == pytest.approx(1.3, abs=0.01)
    assert art.no_blank(scenes, {1: far, 2: whole}, 2, tmp_path)[1] == "stand_in"   # never the scene's own, or a blank
    assert crops.least_cropped({1: far, 3: tmp_path / "plain_04.png"}) == {1: far, 3: tmp_path / "plain_04.png"}
    assert crops.least_cropped({1: far}) == {1: far}                          # nothing else left: better than nothing


def test_short_121s_two_passes_no_longer_feed_each_other(tmp_path):
    """Scene 5 borrowed scene 6's picture, 6 was shown closer as a repeat of 5, and the redo round did it again: 7.1x."""
    six = _busy(tmp_path / "redo_06.png")
    for _ in range(3):
        five = art.reframe(six, tmp_path / "standin_05.png", 4)
        six = picfix.closer_part(five, tmp_path / "unrepeat_06.png", 5) or five
    assert crops.zoom_of(six) <= crops.MAX_ZOOM + 0.01 and crops.zoom_of(five) <= crops.MAX_ZOOM + 0.01


def test_the_shorts_own_text_is_never_read_upside_down(monkeypatch):
    class R:
        boxes, scores = [[(0, 0), (9, 0), (9, 9), (0, 9)]], [0.99]

        def __init__(self, turned):
            self.txts = ["spunod" if turned else "pounds"]
    asked = []
    monkeypatch.setattr(screentext, "engine", lambda: lambda im, use_cls=None: (asked.append(use_cls), R(use_cls))[1])
    from studio import frames
    monkeypatch.setattr(frames, "sampled", lambda path, every: [(0.0, "f"), (0.5, "f")])
    assert [r["text"] for r in screentext.read("x.mp4")] == ["pounds", "pounds"]
    assert not screentext.check("x.mp4", ["135 pounds"], ["pic.png"])["block"] and set(asked) == {False}
    assert screentext.ocr("pic.png")[0][0] == "spunod" and asked[-1] is True   # said each time: it's remembered
