"""A second real photo in the opening (2026-12-22, Short 94: "the first 3+ seconds feel static")."""
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from studio import art, craft, finalreview, openphoto, picfix, video
from test_studio_foundation import studio_home  # noqa: F401


def _photo(path, seed, size=(1200, 1600)):
    small = np.random.default_rng(seed).integers(60, 255, (8, 6, 3), dtype=np.uint8)
    Image.fromarray(small).resize(size, Image.BICUBIC).save(path)
    return path


@pytest.fixture
def short(tmp_path, monkeypatch, studio_home):  # noqa: F811
    monkeypatch.setattr(openphoto, "FORCE", True)
    monkeypatch.setattr(art, "fit_on", lambda: False)
    a = art.framed_photo(_photo(tmp_path / "a.jpg", 1), tmp_path / "a_hd.png", info={})
    scenes = [{"real": "lightning", "art": "a storm", "shots": [{"art": "a storm"}]}, {"art": "a cloud"}]
    photos = {0: {"id": "A", "title": "bolt", "page": "https://x/a", "painted": tmp_path / "p.png"}}
    return scenes, {0: Path(a), 1: tmp_path / "c.png"}, photos, tmp_path


def _found(monkeypatch, *photos):
    (p, i), rest = photos[0], photos[1:]
    info = dict(i, others=[dict(x, path=str(q)) for q, x in rest])
    asked = []
    monkeypatch.setattr(craft, "photo", lambda sc, name, folder, used=(), opening=False: asked.append(used) or (p, info))
    return asked


def test_another_photo_of_the_same_thing_takes_over_halfway(short, monkeypatch):
    scenes, raws, photos, folder = short
    copy = _photo(folder / "b.jpg", 1)                                    # the same picture under another name: no
    asked = _found(monkeypatch, (copy, {"id": "B", "title": "copy", "page": "https://x/b"}),
                   (_photo(folder / "c.jpg", 9), {"id": "C", "title": "other", "page": "https://x/c"}))
    assert openphoto.find(scenes, raws, photos, folder) and asked == [{"A"}]
    path, info = openphoto.second(photos)
    assert info["id"] == "C" and "path" not in info and Image.open(path).size == (1080, 1920)
    crops = {(0, 1): "closer.png", (0, 2): "closer2.png", (1, 1): "x.png"}
    out, got = openphoto.shots(scenes, photos, [3.6, 3.0], crops)
    assert got == {(0, 1): path, (1, 1): "x.png"} and len(out[0]["shots"]) == 2 and out[0]["shots"][1]["crop"]
    assert openphoto.shots(scenes, photos, [2.2, 3.0], crops) == (scenes, crops)          # too short for two
    photos.pop(0)
    assert openphoto.shots(scenes, photos, [3.6, 3.0], crops) == (scenes, crops)          # it goes with the first


def test_off_or_nothing_else_leaves_the_opening_alone(short, monkeypatch):
    scenes, raws, photos, folder = short
    _found(monkeypatch, (_photo(folder / "b.jpg", 1), {"id": "B"}))
    assert not openphoto.find(scenes, raws, photos, folder) and openphoto.second(photos) is None
    monkeypatch.setattr(craft, "photo", lambda *a, **k: (None, "none"))
    assert not openphoto.find(scenes, raws, photos, folder)
    monkeypatch.setattr(openphoto, "FORCE", False)
    _found(monkeypatch, (_photo(folder / "c.jpg", 9), {"id": "C"}))
    assert not openphoto.find(scenes, raws, photos, folder)
    monkeypatch.setattr(openphoto, "FORCE", True)
    assert not openphoto.find(scenes, raws, {0: {"id": "S", "drawn": True}}, folder)       # a drawn planet stays


def test_the_stills_check_sees_it_and_can_turn_only_it_down(short, monkeypatch):
    scenes, raws, photos, folder = short
    monkeypatch.setattr(video, "NO_CLAUDE", False)
    monkeypatch.setattr(picfix, "peak_scene", lambda *a: None)
    seen, bad = [], {}

    def check(vid, pictures, lines, ph, peak=None, name=""):
        seen.append((sorted(pictures), lines, sorted(ph)))
        return {"bad": dict(bad), "problems": [], "instead": {}}
    monkeypatch.setattr(finalreview, "stills_check", check)
    photos[0]["second"] = {"path": str(folder / "c.png"), "info": {"id": "C"}}
    before = dict(raws)
    video._stills_check(1, scenes, ["Lightning!", "A cloud."], raws, photos, folder, {}, {})
    assert seen == [([0, 1, 2], ["Lightning!", "A cloud.", "Lightning!"], [0, 2])]
    assert openphoto.second(photos) and raws == before
    bad[2] = "blurry"
    used = {}
    video._stills_check(1, scenes, ["Lightning!", "A cloud."], raws, photos, folder, used, {})
    assert openphoto.second(photos) is None and raws == before and 0 in photos and "turned down" in used["opening_second"]
    video._stills_check(1, scenes, ["Lightning!", "A cloud."], raws, photos, folder, {}, {}, only={1})
    assert seen[-1][0] == [1]
