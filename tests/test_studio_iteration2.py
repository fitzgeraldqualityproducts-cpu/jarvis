"""Iteration 2 quality upgrade (Connor, 2026-12-17, after Short 103 "How Much Colder Is It Where Jets Fly?"; he
picked all 7 fixes). 103 asked how cold the air is and only said "71.5 degrees colder"; its end card showed "71.5 °C";
the "6.5 °C" counter was on screen 0.3 s; captions split "6.5" from "degrees Celsius"; 4 pictures in 18 s."""
import cv2
import numpy as np
import pytest
from PIL import Image, ImageDraw
from test_studio_foundation import studio_home  # noqa: F401

from studio import config, edit, finalreview, motionpack, qa, rules, video

HOOK = "Eleven kilometers up, how cold is the air jets fly through?"
L103 = [{"text": HOOK, "beat": "hook"},
        {"text": "On average, air cools 6.5 degrees Celsius per kilometer climbed.", "beat": "math"},
        {"text": "That's 71.5 degrees colder, so a mild sea-level day turns far below freezing!", "beat": "payoff"},
        {"text": "More or less than you guessed? Comment it.", "beat": "cta"}]


# ---------- bugs ----------

def test_end_card_keeps_a_difference_a_difference(monkeypatch):
    monkeypatch.setattr(rules, "seconds", lambda: (25, 25))
    assert rules.relative_answer("71.5 °C", "COLDER THAN THE GROUND") == "71.5 °C colder"
    assert rules.relative_answer("-70 °F", "AIR AT 36,000 FT") == "-70 °F"
    huds = [None, None, {"label": "COLDER THAN THE GROUND", "value": "71.5 °C"}, None]
    assert rules.end_card(L103, 15.0, huds)["sub"] == "71.5 °C colder"
    assert rules.end_card(L103, 15.0)["sub"] == "71.5 degrees colder"       # from the line itself


def test_caption_pages_keep_a_number_with_its_unit():
    d = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    f = video._black(video.BOLD_CAPTION["size"])
    ws = [{"w": w} for w in L103[1]["text"].split()]
    pages = [" ".join(ws[j]["w"] for j in g) for g in video._even_groups(d, f, ws, list(range(len(ws))))]
    assert not any(p.rstrip(".,").endswith("6.5") for p in pages)
    assert any(p.startswith("6.5 degrees") for p in pages)


def test_counter_and_card_run_on_their_own_clock_from_when_they_appear():
    tsx = (video.Path(video.__file__).parent / "remotion" / "src" / "Short.tsx").read_text(encoding="utf-8")
    assert "Math.round((scene.textAt || 0) * p.fps)" in tsx


def test_a_thousands_comma_is_not_a_break_in_a_label():
    said = rules.heard("At 36,000 feet that puts it around -70°F.")
    assert rules._text_heard("air at 36,000 ft", said) == "air at 36,000 ft"
    assert rules._text_heard("cold, 36,000 ft, 5 km", said) == "cold, 36,000 ft"


# ---------- 1: answer the question asked ----------

def test_a_difference_never_answers_how_cold(monkeypatch):
    monkeypatch.setattr(rules, "mode", lambda: "block")       # conftest switches the core rules off
    assert rules.answer_problems(L103)
    fixed = [L103[0], L103[1], {"text": "On a standard day that puts it around -70°F, nearly 129 degrees colder "
                                        "than sea level.", "beat": "payoff"}, L103[3]]
    assert rules.answer_problems(fixed) == []
    rate = [L103[0], {"text": "It drops 3.6°F every 1,000 feet, so it's 129 degrees colder."}, L103[3]]
    assert rules.answer_problems(rate)
    assert any("no line gives the actual value" in p for p in rules.script_problems(L103, words=False))


def test_questions_that_are_not_about_an_amount_are_left_alone():
    lines = [{"text": "Why is the sky blue?"}, {"text": "Air scatters blue light 5 times more."}, {"text": "Did you know?"}]
    assert rules.answer_problems(lines) == []


# ---------- 2: US units first ----------

def test_writer_is_told_us_units_and_standard_day():
    from studio import script
    src = video.Path(script.__file__).read_text(encoding="utf-8")
    assert "US units first" in src and "on a standard day" in src and "ANSWER WHAT YOU ASK" in src


# ---------- 3: the answer card ----------

def test_payoff_number_becomes_the_big_answer_card():
    huds = [None, {"label": "PER KILOMETER", "value": "6.5 °C", "holdFor": 2.5},
            {"label": "COLDER THAN SEA LEVEL", "value": "129 °F", "holdFor": 2.5}, None]
    out = video.answer_card(huds, ["hook", "math", "payoff", "cta"])
    assert out[2]["answer"] and out[2]["value"] == "129 °F colder" and "holdFor" not in out[2]
    assert "answer" not in out[1]
    assert video.answer_size("-70 °F") == 150 > video.answer_size("129 °F colder")
    assert video.HUD_LABEL >= 44


# ---------- 4: moving demonstrations ----------

def test_thermometer_moves_from_its_start_and_marks_milestones():
    sc = {"type": "temperature", "value": "-70", "unit": "°F", "label": "air at 36,000 ft", "low": "-80",
          "high": "70", "from": "59", "marks": [{"value": "32", "label": "freezing"}]}
    sc, notes = rules.heard_only("That puts it around -70°F.", sc, "A standard day at sea level is 59°F, "
                                                                     "and water freezes at 32°F.")
    ov = edit.overlay(sc)
    assert ov["kind"] == "thermo" and ov["fromFrac"] > ov["frac"] and ov["marks"][0]["text"] == "32°F"


def test_climb_gauge_and_unsaid_numbers_come_off():
    sc = {"type": "level", "from": "0", "to": "36,000", "unit": "ft", "label": "cruising altitude",
          "marks": [{"value": "29,032", "label": "Everest"}]}
    assert video._valid(sc)
    sc, notes = rules.heard_only("Jets cruise at 36,000 feet.", sc, "")
    ov = edit.overlay(sc)
    assert ov["kind"] == "level" and ov["value"] == "36,000 ft" and ov["marks"] == [] and not ov["down"]
    gone, _ = rules.heard_only("Jets cruise way up high.", {"type": "level", "to": "36,000", "unit": "ft"}, "")
    assert gone["type"] == "headline"
    assert "level" in video.TEMPLATES and "level" in video.NEW_TEMPLATES


# ---------- 5: the motion pack ----------

def test_motion_pack_turns_on_shots_lively_edit_and_brisk_camera(studio_home, monkeypatch):  # noqa: F811
    from studio import art, engines, motion
    monkeypatch.setattr(motionpack, "FORCE", False)
    assert not motionpack.on() and not art.shots_on() and motion._setting() == "calm"
    config.set_values(motion_pack=True)
    assert motionpack.on() and art.shots_on() and motion.brisk() and motion.camera_mode() == "lively"
    assert engines.settings({"look": "hud"})["edit"] == "lively"
    assert video.MOTION_PACK_EVERY <= 2.0


# ---------- 6: the slideshow check ----------

def _clip(path, pictures, seconds, fps=10):
    out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (108, 192))
    for k, (val, s) in enumerate(zip(pictures, seconds)):
        for i in range(int(s * fps)):
            fr = np.full((192, 108, 3), val, np.uint8)
            fr[:, : (i % 20) + 10] = (val + 30) % 255           # a slow drift: never a still frame
            out.write(fr)
    out.release()


def test_one_picture_held_too_long_is_a_slideshow(tmp_path):
    p = tmp_path / "a.mp4"
    _clip(p, [40, 200, 90], [2.0, 5.0, 2.0])
    holds = qa.picture_holds(p)
    assert len(holds) == 1 and 1.5 <= holds[0][0] <= 2.5 and holds[0][1] > qa.HOLD_MAX
    q = tmp_path / "b.mp4"
    _clip(q, [40, 200, 90, 160], [2.0, 2.0, 2.0, 2.0])
    assert qa.picture_holds(q) == []


def test_final_review_story_check_becomes_problems():
    probs = finalreview.story_problems({"story": {"answers_question": False, "slideshow": True,
                                                  "diagrams_visible": True, "payoff_clear": True}})
    assert [p["severity"] for p in probs] == ["major", "minor"]
    assert finalreview.story_problems({}) == []


# ---------- 7: answer-first hooks and natural endings ----------

def test_answer_first_hook_and_natural_ending_are_allowed():
    hook = "At 36,000 feet, the air outside a passenger jet is nearly -70°F. Here's why."
    assert rules.hook_shape(hook) == "answer"
    assert rules.cta_type("Would you have guessed it gets that cold?") == "natural"
    assert rules.cta_problems("Would you have guessed it gets that cold?") == []
    assert rules.cta_problems("What do you think?")                    # open questions stay out
    assert rules.hook_shape("The air up there is cold.") is None        # a plain statement still isn't a hook
