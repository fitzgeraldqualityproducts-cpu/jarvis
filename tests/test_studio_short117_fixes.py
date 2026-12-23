"""Test Short 117 (cloud weight remake, 2026-12-20): Connor's fixes 1-5."""
import numpy as np

from studio import art, edit, motion, photofirst, rules, script, video


# ---------- 1: the payoff number is split the way it was said ----------

def test_more_than_a_count_reads_the_way_it_was_said():
    assert rules.relative_answer("7,000 of you", "MORE THAN, IN WATER WEIGHT") == "more than 7,000 of you"
    assert rules.relative_answer("7,000", "MORE THAN", "That weighs more than 7,000!") == "more than 7,000"
    # a difference in a unit stays a difference
    assert rules.relative_answer("71.5 °C", "COLDER THAN THE GROUND") == "71.5 °C colder"
    assert rules.relative_answer("-70 °F", "AIR AT 36,000 FT") == "-70 °F"


def test_answer_card_keeps_the_number_whole_with_more_than_above_it():
    huds = [None, {"label": "MORE THAN, IN WATER WEIGHT", "value": "7,000 of you"}]
    out = video.answer_card(huds, ["hook", "payoff"], ["q", "That water weighs more than 7,000 of you!"])
    assert out[1]["value"] == "7,000 of you" and out[1]["label"] == "MORE THAN" and out[1]["answer"]
    out = video.answer_card([None, {"label": "COLDER THAN SEA LEVEL", "value": "129 °F"}], ["hook", "payoff"])
    assert out[1]["value"] == "129 °F colder"


def test_end_card_says_more_than_first(monkeypatch):
    monkeypatch.setattr(rules, "seconds", lambda: (25, 25))
    lines = [{"text": "Could one cloud outweigh thousands of you?", "beat": "hook"},
             {"text": "That water weighs more than 7,000 of you!", "beat": "payoff"},
             {"text": "Did you guess that? Comment yes or no.", "beat": "cta"}]
    huds = [None, {"label": "MORE THAN", "value": "7,000 of you", "answer": True}, None]
    assert rules.end_card(lines, 10.0, huds)["sub"] == "more than 7,000 of you"


# ---------- 2: big crowds are drawn scaled; crowds are real photos; the idea's comparison is kept ----------

def test_crowd_over_100_is_drawn_scaled():
    assert edit.crowd_scale(100) == 1 and edit.crowd_scale(7000) == 100 and edit.crowd_scale(1) == 0
    ov = edit.overlay({"type": "crowd", "value": "7,000", "label": "of you", "icon": "person"})
    assert ov["n"] == 70 and ov["each"] == "100" and ov["value"] == "7,000" and ov["icon"] == "person"
    ov = edit.overlay({"type": "crowd", "value": "7,333", "label": "of you", "icon": "person"})
    assert ov["n"] == 74 and ov["each"] == "100"
    ov = edit.overlay({"type": "crowd", "value": "100", "label": "elephants", "icon": "elephant"})
    assert ov["n"] == 100 and ov["each"] == ""
    assert video._valid({"type": "crowd", "value": "7,000"}) and "7,000" in video.TEMPLATES["crowd"]


def test_a_painted_crowd_gets_a_real_photo_first_even_at_the_payoff():
    sc = {"art": "a huge white cloud pressing down onto a packed stadium full of tiny people, seen whole from far away"}
    out, notes = photofirst.prepare([dict(sc), {"art": "a jet next to a car"}], skip={0})
    assert out[0]["real"] == "crowd" and notes and "real" not in out[1]
    assert photofirst.want({"art": "an empty stadium at night"}) == ""


def test_the_idea_comparison_is_handed_to_the_writer():
    topic = {"hook": "That fluffy cloud over your head weighs about as much as 100 elephants, and here is the one "
                     "multiplication that shows it.", "title": "A Cloud Weighs About 500 Tonnes"}
    assert script.idea_comparison(topic) == "weighs about as much as 100 elephants"
    assert "100 elephants" in script.comparison_text(topic)
    assert script.idea_comparison({"hook": "Rain falls at 20 mph. Why not 440?"}) == ""
    assert script.comparison_text({"hook": "It takes 5 years."}) == ""


# ---------- 3: the drawings that are the picture are big enough for a phone ----------

def test_shape_forces_and_crowd_cards_are_tall_and_safe():
    shape = edit.overlay({"type": "shape", "shape": "cube", "side": "1 km", "label": "cloud", "value": "1 billion"})
    forces = edit.overlay({"type": "forces", "pull": "gravity", "push": "rising warm air", "label": "holds it up"})
    for ov in (shape, forces):
        assert ov["h"] >= 650 and ov["w"] == 850 and video.inside_safe_area(edit.overlay_box(ov))
        assert ov["y"] >= 450                    # below the counter (it ends about y 440)
        assert ov["y"] + ov["h"] <= 1150         # above the captions
    got = edit.answer_overlay({1: forces}, ["hook", "payoff"])
    assert got[1]["h"] == edit.BIG_BOX["h"] and got[1]["answer"]
    tsx = (video.Path(video.__file__).parent / "remotion" / "src" / "Short.tsx").read_text(encoding="utf-8")
    assert "const tall = ov.h >= 600" in tsx and "ov.each" in tsx


# ---------- 4: the "150 lb" card says what it is, and the camera keeps the person ----------

def test_a_bare_number_gets_the_scene_idea_as_its_label():
    sc = [{"type": "headline", "text": "q"},
          {"type": "number", "value": "150", "unit": "lb", "label": "you", "idea": "your weight"}]
    lines = ["Could one cloud outweigh thousands of you?", "Say you weigh 150 pounds."]
    out = video.no_echo_labels(video.huds(sc, lines), lines, sc)
    assert out[1]["label"] == "YOUR WEIGHT" and out[1]["value"] == "150 lb"
    # an idea the caption already says isn't added
    sc[1]["idea"] = "you weigh"
    assert video.no_echo_labels(video.huds(sc, lines), lines, sc)[1]["label"] == ""


def test_camera_pushes_in_towards_a_person_at_the_bottom():
    d = np.zeros((480, 270), dtype=np.float32)
    d[400:470, 110:160] = 1.0                    # the nearest thing: a person low in the picture
    fx, fy = motion.near_focus(d)
    assert 0.4 < fx < 0.6 and fy == motion.FOCUS_Y[1]
    assert motion.near_focus(np.zeros((48, 27), dtype=np.float32)) == motion.FOCUS
    mx, my = motion.lively_maps(d, 2.0, 4.0, 0, 270, 480, focus=(fx, fy))
    # the point the camera pushes towards stays near where it was
    assert abs(float(my[int(fy * 480), 135]) - fy * 480) < 80


# ---------- 5: person pictures ----------

def test_you_is_read_as_a_person_and_a_person_picture_can_fit_its_own_plan(monkeypatch):
    assert art.you_as_person("Could one cloud outweigh thousands of you?").endswith("thousands of a person?")
    sc = {"art": "a huge bright cumulus cloud towering over a tiny person in a sunlit field"}
    texts = art.fit_texts(sc, "Did you guess that?")
    assert len(texts) == 2 and texts[1] == sc["art"]
    assert len(art.fit_texts({"art": "a cloud over a valley"}, "Did you guess that?")) == 1
    monkeypatch.setattr(art, "CLIP_SCORE", lambda ims, txs: [[0.07, 0.29, 0.1]])
    assert art.fit_scores(["a.png"], [["line", "own picture"]]) == [0.29]


def test_people_get_no_reference_picture():
    scenes = [{"things": ["a small adult in a plain red jacket, seen from behind", "a red car"]}] * 2
    assert art.returning(scenes) == ["a red car"]
    assert video._BESIDE.sub("", "a small adult in a red jacket, seen from behind").endswith("seen from behind")
    assert video._BESIDE.sub("", "a red car next to a huge asteroid") == "a red car"


# ---------- Short 132 (2026-12-22): the camera pushed in on the blanket, and the question covered the sleeper's face ----------

def test_camera_pushes_in_on_the_face_before_the_nearest_thing(monkeypatch, tmp_path):
    from clipper import crop
    (tmp_path / "yunet").write_bytes(b"x")
    monkeypatch.setattr(crop, "YUNET", tmp_path / "yunet")
    monkeypatch.setattr(crop, "_det", {"kind": "yunet"})
    img = np.zeros((1920, 1080, 3), dtype=np.uint8)
    img[560:720, 600:760] = 255                              # the "face", found whichever way the picture is turned

    def faces(a):
        ys, xs = np.nonzero(a[:, :, 0] > 128)
        return [(float(xs.min()), float(ys.min()), float(np.ptp(xs)), float(np.ptp(ys)), 0.9)]
    monkeypatch.setattr(crop, "faces", faces)
    d = np.zeros((480, 270), dtype=np.float32)
    d[400:470, 110:160] = 1.0                                # the blanket is nearest
    fx, fy = motion.person_focus(img, d)
    assert abs(fx - 680 / 1080) < 0.02 and abs(fy - 640 / 1920) < 0.02
    monkeypatch.setattr(crop, "faces", lambda a: [(5.0, 5.0, 40.0, 40.0, 0.4)])                  # not sure enough
    assert motion.face_box(img) is None and motion.person_focus(img, d) == motion.near_focus(d)
    monkeypatch.setattr(crop, "YUNET", tmp_path / "missing")                                       # never downloaded here
    assert motion.face_box(img) is None


def test_the_hook_question_moves_off_a_face():
    assert motion.title_top(None) is None and motion.title_top((0.5, 0.15, 0.1)) is None           # not under it
    assert 980 < motion.title_top((0.6, 0.336, 0.199)) < 1030        # below the face, also once the camera is close
    up = motion.title_top((0.5, 0.42, 0.5))
    assert up is None or up >= 200


def test_the_camera_slows_down_on_a_face_that_already_fills_the_screen(monkeypatch):
    monkeypatch.setattr(motion, "_setting", lambda: "brisk")
    assert motion.face_pace(None, 3.0, 0) == 1.0 and motion.face_pace((0.5, 0.4, 0.2), 3.0, 0) == 1.0
    pace = motion.face_pace((0.5, 0.35, 0.46), 3.0, 4)                                   # Short 130's smiling face
    assert 0.05 < pace < 0.5
    d = np.full((1920, 1080), 1.0, dtype=np.float32)
    _mx, my = motion.lively_maps(d, 2.9, 3.0, 4, focus=(0.5, 0.35), pace=pace)
    grown = 1919 / float(my[-1, 540] - my[0, 540])
    assert 1.1 < grown and 0.46 * grown < 0.62
