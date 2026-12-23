"""Short 136 (Voyager, 2026-12-23): a sunset porch looked filtered beside the space scenes, and the closing words
covered the person's face."""
import numpy as np
import pytest
from PIL import Image

from studio import art, motion, video
from test_studio_foundation import studio_home  # noqa: F401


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


# ---------- a Short that goes back to its earlier cut keeps that cut's plan ----------

def test_the_kept_cuts_own_plan_goes_back_with_it(studio_home, tmp_path):  # noqa: F811
    import json
    from studio import db, picfix
    vid = db.insert("INSERT INTO videos(idem_key, state, title) VALUES(?,?,?)", "plan", "rendering", "Plan")
    path = tmp_path / "short.mp4"
    path.write_bytes(b"cut 1")
    first = {"scenes": [{"art": "phone held high"}], "storyboard": [{"scene": 1}], "final_review": {"score": 5.5}}
    db.run("UPDATE videos SET path=?, meta=? WHERE id=?", str(path), json.dumps(first), vid)
    assert picfix.remember_cut(vid, first["final_review"])
    meta = json.loads(db.video(vid)["meta"])
    meta.update(scenes=[{"art": "stretching"}], storyboard=[{"scene": 9}], stills_check={"problems": ["no phone"]},
                final_review={"score": 5.0}, redo_round=1)
    db.run("UPDATE videos SET meta=? WHERE id=?", json.dumps(meta), vid)
    path.write_bytes(b"cut 2")
    assert picfix.restore_best(vid) and path.read_bytes() == b"cut 1"
    meta = json.loads(db.video(vid)["meta"])
    assert meta["scenes"] == first["scenes"] and meta["storyboard"] == first["storyboard"]
    assert "stills_check" not in meta                       # the first cut had none


# ---------- a wait or a span of days is drawn, not acted out ----------

def test_the_planner_is_told_a_headline_is_not_drawn_and_a_wait_is_steps():
    from studio import director, edit
    p = director.plan_prompt(["Text it Monday, and the fastest reply lands Wednesday."], [""], "", {"steps", "headline"},
                             "", peak=0)
    assert "its words are not drawn" in p and "Monday: text sent" in p and "moments in time order" in p
    ov = edit.overlay({"type": "steps", "items": ["Monday: text sent", "Tuesday: reaches Voyager 1", "Wednesday: reply lands"]})
    assert ov["kind"] == "steps" and len(ov["items"]) == 3 and all(len(i) < 40 for i in ov["items"])


def test_the_number_in_a_name_is_not_shown_as_a_number():
    hook = "How long would Voyager 1 take to text you back?"
    sc = video.hook_scene(hook, {"type": "number", "value": "1", "label": "How long would Voyager take"})
    assert sc["type"] == "headline" and "Voyager 1" in sc["text"]
    assert video._fallback("Apollo 11 took 3 days to get there.")["value"] == "3"
    assert video._fallback("At 5 miles up, the air is thin.")["value"] == "5"
    assert video._fallback("Light needs 8 minutes from the Sun.")["value"] == "8"
    assert video._fallback("Is Earth 93,000,000 miles away?")["value"] == "93,000,000"


# ---------- the third make: the day-by-day card is big and solid enough for a phone ----------

def test_moments_in_time_get_the_big_answer_card():
    from studio import edit
    days = {"type": "steps", "items": ["Monday: text sent", "Tuesday: reaches Voyager 1", "Wednesday: reply lands"]}
    ov = edit.answer_overlay({1: edit.overlay(days)}, ["hook", "payoff"])[1]
    assert ov["rows"][1] == ["Tuesday", "reaches Voyager 1"] and ov["answer"] and ov["h"] == edit.ANSWER_BOX["h"]
    plain = edit.overlay({"type": "steps", "items": ["Pump squeezes the air", "At 9:30: it warms"]})
    assert "rows" not in plain and plain["h"] == edit.OVERLAY["h"]


def test_the_diagrams_two_voyager_labels_read_as_one_line_are_known():
    from studio import journey
    assert "to Voyager 1 Voyager 1" in journey.texts([{"type": "journey", "items": [{"label": "Voyager 1", "value": "a day"}]}])
