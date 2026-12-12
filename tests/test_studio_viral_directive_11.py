"""Grok's eleventh directive ("maximum peak impact + high visual standard", 2026-12-10, after the bed sample):
fixes 1-5."""
import json

import pytest
from studio import rules as _rules

REAL_MODE = _rules.mode


@pytest.fixture(autouse=True)
def core_rules_on(monkeypatch):
    from studio import config, rules
    monkeypatch.setattr(rules, "mode", REAL_MODE)
    monkeypatch.setattr(config, "general", lambda: {"core_rules": "block"})


# ---------- 1: the most extreme peak ----------

def test_the_gate_asks_for_the_most_extreme_true_peak():
    # rule clean-up (2026-12-12): "extreme", "scale" and "physical" are one "wow" question now
    assert "wow" in _rules.VIRAL and '"wow": true' in _rules.VIRAL_SHAPE and "extreme" not in _rules.VIRAL
    assert "most extreme TRUE" in _rules.VIRAL_ASK and "biggest" in _rules.VIRAL_FIX["wow"]
    assert set(_rules.VIRAL) <= set(_rules.VIRAL_LABELS)


# ---------- 2: a continent is a real photo of Earth ----------

def test_a_continent_gets_a_real_earth_photo_not_a_made_up_shape():
    from studio import video
    assert video.whole_body("your bed's continent riding a tectonic plate") == "Earth"
    assert video.whole_body("a dinner plate on a table") == ""
    sc = video.board_fields({"art": "a continent drifting on Earth's crust"}, {}, "Your continent rides a plate.")
    assert sc["real"] == "Earth"


# ---------- 3: the picture shows the thing the line names ----------

def test_a_line_naming_the_bed_shows_the_bed(monkeypatch):
    from studio import art, claude, video
    lines = ["How far will your bed drift in your lifetime?", "Your bed will go farther than you're tall.",
             "Comment your guess."]
    ans = {"subject": "the ground", "look": "dry cracked ground", "story": "x",
           "objects": [{"name": "bed", "look": "a low wooden double bed with white sheets"}],
           "scenes": [{"type": "headline", "text": "Hello there", "art": a}
                      for a in ["a bed in a desert", "a person lying in a hallway", "a hallway"]]}
    monkeypatch.setattr(claude, "ask_json", lambda prompt, **kw: ans)
    monkeypatch.setattr(video, "storyboard_on", lambda: True)
    monkeypatch.setattr(video, "local_plan_on", lambda: False)
    monkeypatch.setattr(art, "shots_on", lambda: True)
    row = {"structure": json.dumps({"lines": [{"text": t} for t in lines]}), "hook": lines[0]}
    out = video.plan(row)
    assert out[1]["art"].startswith("a low wooden double bed") and "a low wooden double bed" in out[1]["look"]
    assert "bed" not in out[2]["art"]                 # the ending doesn't name the bed


# ---------- 4: no blurry close-ups ----------

def test_a_macro_close_up_is_painted_at_arms_length_in_focus():
    from studio import art
    p = art.prompt({"art": "extreme close-up of a fingernail growing"}, "x", "hud")
    assert "close-up" not in p and p.startswith("a fingernail growing") and art.SHARP_TAIL in p
    assert art.SHARP_TAIL not in art.prompt({"art": "a fingernail growing"}, "x", "hud")
    assert art.SOFT_MARGIN == 0.0


# ---------- 5: stacked possessives are stiff ----------

def test_two_possessives_in_one_sentence_are_stiff():
    stiff = _rules.robotic("Your bed's continent rides a moving plate of Earth's shell.")
    assert stiff and stiff[0].startswith("stacked possessives")
    assert _rules.robotic("That's wild, it's moving. Saturn's rings are wide.") == []


# ---------- 2026-12-11 bug: a unit cut out of a contraction ----------

def test_a_number_before_a_contraction_has_no_made_up_unit():
    assert _rules.number_phrase("At 122 wouldn't you be tired?", "122") == "122"
    assert _rules.number_phrase("She lived 122 years.", "122") == "122 years"
    lines = [{"text": "Could you live a Neptune year?"}, {"text": "At 122 you'd still wait."},
             {"text": "Comment NOPE or YES."}]
    assert "you'd" not in (_rules.build_cta(lines) or "") and " you:" not in (_rules.build_cta(lines) or "")
