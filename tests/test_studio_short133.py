"""Short 133 (Voyager, 2026-12-22): a finished Short thrown away over a repeated year and the dark sky around the probe, while
half a screen of black bars around the Sun went unseen."""
import cv2
import numpy as np
import pytest

from studio import footage, qa, screentext, strictness
from test_studio_foundation import studio_home  # noqa: F401


def _clip(path, frame, n=20):
    w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (frame.shape[1], frame.shape[0]))
    for _ in range(n):
        w.write(frame)
    w.release()
    return path


def _noise(h, w):
    return np.random.default_rng(3).integers(90, 230, (h, w, 3), dtype=np.uint8)


def test_black_bars_in_a_clip_are_seen_but_a_round_sun_is_not(tmp_path):
    bars, sun, full = (np.zeros((720, 1280, 3), np.uint8) for _ in range(3))
    bars[207:546] = cv2.GaussianBlur(_noise(339, 1280), (0, 0), 3)
    cv2.circle(sun, (640, 360), 290, (40, 160, 250), -1)
    full[:] = cv2.GaussianBlur(_noise(720, 1280), (0, 0), 3)
    assert footage.barred(_clip(tmp_path / "bars.mp4", bars))
    assert not footage.barred(_clip(tmp_path / "sun.mp4", sun))
    assert not footage.barred(_clip(tmp_path / "full.mp4", full))
    assert not footage.barred(tmp_path / "missing.mp4")


@pytest.mark.parametrize("box, fill, bad", [((350, 1500, 150, 900), 1.0, False), ((350, 1500, 150, 900), 0.6, True),
                                            ((0, 850, 0, 1080), 1.0, True), ((850, 1100, 400, 700), 1.0, True)])
def test_the_dark_sky_of_a_photo_that_fills_the_screen_is_the_picture(tmp_path, box, fill, bad):
    fr = np.zeros((1920, 1080, 3), np.uint8)
    y0, y1, x0, x1 = box                              # a big probe among stars; half a screen of nothing; a tiny one
    fr[y0:y1, x0:x1] = cv2.GaussianBlur(_noise(y1 - y0, x1 - x0), (0, 0), 1)
    got = qa.opening_problems(_clip(tmp_path / "v.mp4", fr, 35), {"opening": {"kind": "photo", "fill": fill}})
    assert bool(got) is bad


@pytest.mark.parametrize("mode", ["loose", "strict"])
def test_a_repeated_year_is_only_a_note_under_the_loose_rules(studio_home, monkeypatch, mode):  # noqa: F811
    monkeypatch.setattr(strictness, "mode", lambda: mode)
    rows = [{"t": t, "text": x, "box": b, "score": 0.99} for t in (3.5, 4.0, 4.5) for x, b in
            (("Launched in 1977", (120, 700, 700, 760)), ("It's a probe launched in", (120, 1200, 900, 1270)),
             ("1977,", (120, 1275, 400, 1345)))]
    said = ["It's a probe launched in 1977, now far past the planets."]
    res = screentext.check("x.mp4", said + ["Launched in 1977"], seen=rows, spoken=said, reader=lambda p: [])
    assert bool(res["repeats"]) is (mode == "loose") and bool(res["block"]) is (mode == "strict"), res
