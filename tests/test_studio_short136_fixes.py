"""Short 136 (Voyager, 2026-12-23): a sunset porch looked filtered beside the space scenes, and the closing words
covered the person's face."""
import numpy as np
import pytest
from PIL import Image

from studio import art, motion, video


def _picture(path, low, high):
    """Half one colour, half another: a picture with contrast."""
    a = np.zeros((224, 128, 3), dtype=np.uint8)
    a[:112], a[112:] = low, high
    Image.fromarray(a, "RGB").save(path)
    return path


@pytest.fixture
def graded(monkeypatch):
    monkeypatch.setattr(art, "grade_on", lambda: True)
    monkeypatch.setattr(art, "_grade_stats", [])


def test_a_bright_picture_among_space_scenes_keeps_its_own_colours(graded, tmp_path):
    space = [_picture(tmp_path / f"s{n}.png", (0, 0, 4), (20 + 20 * n, 30, 60)) for n in range(4)]
    porch = _picture(tmp_path / "porch.png", (30, 20, 10), (255, 250, 240))
    assert art.set_grade(space + [porch]) is not None
    img = Image.open(porch).convert("RGB")
    assert np.array_equal(np.asarray(art.grade(img)), np.asarray(img))                  # its whites stay white
    dark = Image.open(space[0]).convert("RGB")
    assert not np.array_equal(np.asarray(art.grade(dark)), np.asarray(dark))            # the space scenes still match


def test_the_shared_grade_never_flattens_a_picture(graded, tmp_path):
    flat = [_picture(tmp_path / f"f{n}.png", (110, 110, 110), (140, 140, 140)) for n in range(3)]
    crisp = _picture(tmp_path / "crisp.png", (5, 5, 5), (250, 250, 250))
    art.set_grade(flat + [crisp])
    out = np.asarray(art.grade(Image.open(crisp)), dtype=float)
    assert out.std() >= 0.9 * np.asarray(Image.open(crisp), dtype=float).std()


def test_the_closing_words_move_off_a_face():
    card = {"text": "By Wednesday, Voyager's reply is already a day old.", "start": 20.0, "seconds": 1.0}
    assert motion.card_top(None, card) is None and motion.card_top((0.5, 0.1, 0.07), card) is None
    top = motion.card_top((0.511, 0.34, 0.07), card)                                     # Short 136's own last picture
    assert 0.34 * 1920 + 0.07 * 1920 / 2 < top < 850
    big = dict(card, sub="16 billion")
    assert 200 <= motion.card_top((0.5, 0.6, 0.35), big) < 300                           # no room under it: above
    assert motion.card_top((0.5, 0.5, 0.5), big) is None                                 # no room at all: left alone


def test_the_plain_renderers_closing_words_start_where_asked():
    base = np.zeros((video.H, video.W, 3), dtype=np.uint8)
    pal = {"amber": "#FFB020"}
    first = [int(np.nonzero(video.end_card_frame(base, dict(text="A day old.", **extra), pal).any(axis=(1, 2)))[0][0])
             for extra in ({}, {"top": 787})]
    assert first[1] - first[0] == 787 - 560


# ---------- the bent nose: small painted faces are taken again ----------

def _faces(monkeypatch, sizes):
    from pathlib import Path
    monkeypatch.setattr(art, "_face_share", lambda p: sizes[Path(p).name if Path(p).name in sizes else "retake"])


def test_only_a_small_face_of_one_person_counts(monkeypatch):
    _faces(monkeypatch, {"small": 0.061, "big": 0.4, "none": 0.0, "retake": 0.0})
    porch = {"art": "a woman on a front porch holding up a phone at sunset"}
    assert art._small_face(porch, "small")
    assert not art._small_face(porch, "big") and not art._small_face(porch, "none")
    assert not art._small_face({"art": "a stadium packed with a crowd of people"}, "small")
    assert art.face_framing(porch) == art.TURNED_AWAY
    assert art.face_framing({"art": "a man yelling at the Sun"}) == art.FACE_CLOSE


@pytest.mark.parametrize("retake, used", [(0.0, True), (0.3, True), (0.05, False)])
def test_a_small_face_is_painted_again_turned_away(monkeypatch, tmp_path, retake, used):
    from studio import engines
    _faces(monkeypatch, {"first.png": 0.061, "retake": retake})
    monkeypatch.setattr(engines, "outputs_dir", lambda *a: tmp_path)
    monkeypatch.setattr(art, "clip_scores", lambda paths, texts: [[0.3] * len(texts) for _ in paths])
    monkeypatch.setattr(art, "fit_scores", lambda paths, texts: [0.9] * len(paths))
    asked = []

    def run(_env, _worker, job):
        asked.extend(im["prompt"] for im in job["images"])
        for im in job["images"]:
            Image.new("RGB", (8, 8)).save(im["out"])
    monkeypatch.setattr(engines, "run", run)
    scenes = [{"art": "a woman on a front porch holding up a phone at sunset"}]
    raws, rep = art.harden(136, scenes, ["Text it Monday."], {0: str(tmp_path / "first.png")})
    assert rep["failed"] == {1: [art.SMALL_FACE_FAIL]} and asked
    assert all(p.startswith("person seen from behind") and "porch" in p and art.HARD_TAIL not in p for p in asked)
    assert ("first.png" not in str(raws[0])) == used and bool(rep["still"]) != used
