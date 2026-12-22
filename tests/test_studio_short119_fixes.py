"""Short 119 (2026-12-21, "Your Puppy Would Grow Old Hearing a Vanished Sun") played two NASA explainer videos behind
its lines: their own subtitles ran across the screen, and the ruler's "Sun" label sat on the Earth and "Earth" on the
Sun. A clip with writing in it is now turned down, and a ruler between two worlds draws each one above its own end."""
import numpy as np
import pytest
from PIL import Image

from studio import footage, screentext, space, video

WORDY, CLEAN = "nasa_rossby", "nasa_flare"


@pytest.fixture
def clips(monkeypatch, tmp_path):
    """fetch gives the wordy clip first, then the clean one; clip_lettering finds writing in the wordy one only."""
    asked = []

    def fetch(q, need, used=(), skip=()):
        asked.append((q, set(skip)))
        left = [c for c in (WORDY, CLEAN) if c not in skip]
        if not left:
            return None, "nothing left"
        return tmp_path / left[0], {"id": left[0], "duration": 60.0, "skip": 0.0, "source": "nasa", "page": "", "user": ""}
    monkeypatch.setattr(footage, "ready", lambda: True)
    monkeypatch.setattr(footage, "fetch", fetch)
    monkeypatch.setattr(footage, "shade_png", lambda s, out: out)
    monkeypatch.setattr(footage, "scene_clip", lambda src, *a, **k: src)
    monkeypatch.setattr(video, "_footage_fits", lambda scenes, got, folder, report=None: (got, []))
    monkeypatch.setattr(screentext, "clip_lettering", lambda p: ["we look at"] if p.name == WORDY else [])
    return asked


def _moves(scenes, tmp_path):
    used = {}
    return video._footage_moves(1, scenes, [4.0 * k for k in range(len(scenes) + 1)], tmp_path, used, record=False), used


def test_a_clip_with_its_own_subtitles_is_swapped_for_a_clean_one(clips, tmp_path):
    out, used = _moves([{"type": "headline"}, {"type": "number", "footage": "solar flare"}], tmp_path)
    assert out == {1: {"video": CLEAN, "kind": "footage"}}
    assert clips == [("solar flare", set()), ("solar flare", {WORDY})]
    assert "writing in it" in used["footage"]


def test_a_scene_keeps_its_picture_when_every_clip_has_writing(clips, tmp_path, monkeypatch):
    monkeypatch.setattr(screentext, "clip_lettering", lambda p: ["we look at"])
    out, _ = _moves([{"type": "headline"}, {"type": "number", "footage": "solar flare"}], tmp_path)
    assert out == {}


def test_a_ruler_scene_never_plays_a_stock_clip(clips, tmp_path):
    ruler = {"type": "measure", "from": "Sun", "to": "Earth", "value": "93 million", "footage": "sun space"}
    out, used = _moves([{"type": "headline"}, ruler], tmp_path)
    assert out == {} and clips == [] and "names what is behind it" in used["footage"]


def test_writing_in_a_clip_is_found_and_reading_stops_there(monkeypatch):
    from studio import frames
    monkeypatch.setattr(frames, "sampled", lambda p, every: iter([(0.0, "a"), (0.7, "b"), (1.4, "c")]))
    seen = []

    def reader(fr):
        seen.append(fr)
        return [("we look at", (0, 0, 9, 9), 0.95)] if fr == "b" else [("~", (0, 0, 1, 1), 0.99), ("es", (0, 0, 9, 9), 0.3)]
    assert screentext.clip_lettering("x.mp4", reader=reader) == ["we look at"] and seen == ["a", "b"]
    assert screentext.clip_lettering("x.mp4", reader=lambda fr: []) == []


def test_a_skipped_clip_is_never_given_back():
    hits = {"hits": [{"id": 1, "duration": 20, "tags": "sun", "user": "A",
                      "videos": {"large": {"url": "u", "width": 1080, "height": 1920}}}]}
    footage_search, footage.PIXABAY_SEARCH = footage.PIXABAY_SEARCH, lambda q, k: hits
    try:
        got, why = footage._fetch_from("pixabay", "sun", 3.0, set(), None, skip={"pixabay_1"})
    finally:
        footage.PIXABAY_SEARCH = footage_search
    assert got is None and "nothing long enough" in why


@pytest.fixture
def discs(monkeypatch, tmp_path):
    def cut(body):
        out = tmp_path / f"{body}.png"
        yy, xx = np.mgrid[:200, :200]
        a = np.zeros((200, 200, 4), np.uint8)
        a[(yy - 100) ** 2 + (xx - 100) ** 2 < 99 ** 2] = (255, 0, 0, 255) if body == "sun" else (0, 0, 255, 255)
        Image.fromarray(a, "RGBA").save(out)
        return out, {"id": body, "title": body}
    monkeypatch.setattr(space, "cutout", cut)


@pytest.mark.parametrize("a,b", [("Sun", "Earth"), ("Earth", "the Sun")])
def test_each_world_sits_above_its_own_label(discs, tmp_path, monkeypatch, a, b):
    monkeypatch.setattr(space, "bodies_on", lambda: True)
    monkeypatch.setattr(space, "count_on", lambda: False)
    sc = {"type": "measure", "from": a, "to": b, "art": "Blazing Sun across black space from tiny Earth", "real": "Sun"}
    raws, photos = {0: tmp_path / "painted.png"}, {}
    assert space.apply(1, [sc], ["93 million miles"], raws, photos, {}, tmp_path) == [1]
    px = np.asarray(Image.open(raws[0]).convert("RGB")).astype(int)
    red = np.argwhere((px[..., 0] > 200) & (px[..., 1] < 40) & (px[..., 2] < 40))
    blue = np.argwhere((px[..., 2] > 200) & (px[..., 1] < 40) & (px[..., 0] < 40))
    left, right = (red, blue) if a == "Sun" else (blue, red)
    assert left[:, 1].max() < space.W / 2 < right[:, 1].min()
    assert max(red[:, 0].max(), blue[:, 0].max()) < 690                 # clear of the ruler card
    assert photos[0]["painted"] == tmp_path / "painted.png"


def test_only_a_ruler_between_two_worlds_is_drawn_this_way():
    assert space.pair({"type": "measure", "from": "Sun", "to": "Earth"}) == [("sun", True), ("earth", True)]
    assert space.pair({"type": "measure", "from": "your roof", "to": "Moon"}) == []
    assert space.pair({"type": "compare", "from": "Sun", "to": "Earth"}) == []
