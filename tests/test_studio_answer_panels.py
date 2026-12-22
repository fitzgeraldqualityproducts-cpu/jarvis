"""Short 130 (2026-12-22): "about two Great Pyramids" was said over a photo of one."""
import json

import numpy as np
import pytest
from PIL import Image

from studio import art, finalreview, panels, picfix, video
from test_studio_foundation import studio_home  # noqa: F401

LINES = ["How much lighter does the Sun get while you count aloud?", "It shines by turning some of its mass into energy.",
         "Picture Egypt's Great Pyramid: roughly seven million tons.",
         "Count to three, and the Sun's lighter by about two Great Pyramids.",
         "The sunshine on your face is some of that missing Sun."]
BEATS = ["hook", "build", "build", "payoff", "cta"]


def _photo(path, seed, size=(2592, 1944)):
    small = np.random.default_rng(seed).integers(60, 230, (6, 8, 3), dtype=np.uint8)
    Image.fromarray(small).resize(size, Image.BICUBIC).save(path)
    return path


@pytest.fixture
def short(tmp_path, monkeypatch):
    monkeypatch.setattr(panels, "FORCE", True)
    monkeypatch.setattr(art, "fit_on", lambda: False)
    scenes = [{"type": "headline", "text": "x", "art": "a sun"} for _ in LINES]
    scenes[2].update(type="number", value="7,000,000", unit="tons", real="Great Pyramid of Giza")
    scenes[3].update(text="About two Great Pyramids lighter", footage="pyramids", shots=[{"art": "a"}, {"art": "b"}])
    raws = {}
    for k in range(5):
        raws[k] = tmp_path / f"raw_{k}.png"
        _photo(raws[k], k, (1080, 1920))
    _photo(tmp_path / "commons_G.jpg", 40)
    art.framed_photo(tmp_path / "commons_G.jpg", raws[2], info={}, scan=False)
    photos = {2: {"id": "commons_G", "title": "Great Pyramid of Giza.jpg", "source": "commons", "page": "https://x/g",
                  "credit": "Photo: A, CC BY"}}
    return scenes, raws, photos, tmp_path


def _go(short):
    s, raws, photos, folder = short
    used = {}
    return panels.apply(s, LINES, BEATS, raws, photos, used, folder), used


def test_two_of_a_thing_are_shown_as_two(short):
    scenes, raws, photos, folder = short
    ok, used = _go(short)
    im = np.asarray(Image.open(raws[3]).convert("RGB"), dtype=int)
    assert ok and im.shape == (1920, 1080, 3) and "scene 4" in used["answer_panels"]
    half = (1920 - panels.GAP) // 2
    assert np.abs(im[:half] - im[-half:]).max() == 0 and im[half + 2].min() == 255        # the same photo, a white line between
    assert photos[3]["panels"] == 2 and photos[3]["credit"] == "Photo: A, CC BY" and photos[3]["painted"].name == "raw_3.png"
    assert "footage" not in scenes[3] and len(scenes[3]["shots"]) == 1
    json.dumps(photos, default=str)


def test_the_panels_stay_whole_and_end_with_their_line(short):
    scenes, raws, photos, folder = short
    _go(short)
    _, crops = art.photo_shots(scenes, raws, [9.0] * 5, photos, folder)
    assert not [k for k in crops if k[0] == 3] and [k for k in crops if k[0] == 2]
    before = raws[4]
    assert not video.end_on_peak(scenes, raws, photos, 3) and raws[4] == before
    raws[1] = raws[3]                                                     # even if another scene looked just like it
    assert 4 not in picfix.fix_repeats(1, scenes, raws, photos, {}, folder)


def test_the_picture_check_is_told_why(short, monkeypatch, studio_home):  # noqa: F811
    scenes, raws, photos, folder = short
    _go(short)
    got = []
    monkeypatch.setattr(finalreview, "stills_check", lambda vid, pics, lines, ph, peak=None, name="": got.append(lines) or
                        {"bad": {}, "problems": []})
    video._stills_check(1, scenes, LINES, raws, photos, folder, {}, {})
    assert "2 times on purpose, one for each of the 2 Great Pyramids" in got[0][3] and got[0][2] == LINES[2]


def test_the_answer_still_gets_its_big_card(short):
    scenes = short[0]
    _go(short)
    video.thing_answer(scenes, LINES, BEATS)
    assert (scenes[3]["type"], scenes[3]["value"], scenes[3]["unit"]) == ("number", "2", "Great Pyramids")
    assert video.answer_things(scenes, LINES, BEATS) == (3, "2", "Great Pyramids")          # a planner's own number card too


@pytest.mark.parametrize("change", ["off", "one", "many", "other", "drawn"])
def test_nothing_else_is_doubled(short, monkeypatch, change):
    scenes, raws, photos, folder = short
    if change == "off":
        monkeypatch.setattr(panels, "FORCE", False)
    elif change in ("one", "many"):
        n = {"one": "one", "many": "12"}[change]
        scenes[3]["text"] = f"About {n} Great Pyramids"
        monkeypatch.setattr(f"{__name__}.LINES", LINES[:3] + [f"The Sun's lighter by about {n} Great Pyramids.", LINES[4]])
    elif change == "other":
        photos[2]["title"], scenes[2]["real"] = "Pyramid of Khafre.jpg", "Pyramid of Khafre"
    else:
        photos[2]["drawn"] = True
    assert not _go(short)[0] and raws[3].name == "raw_3.png" and 3 not in photos
