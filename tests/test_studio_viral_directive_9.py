"""Grok's ninth directive ("extreme physical peaks + strict visual realism", 2026-12-10, after the Europa Clipper
sample): fixes 1-7 (52-57 words, 25 s maximum)."""
import pytest
from studio import rules as _rules

REAL_MODE = _rules.mode


@pytest.fixture(autouse=True)
def core_rules_on(monkeypatch):
    from studio import config, rules
    monkeypatch.setattr(rules, "mode", REAL_MODE)
    monkeypatch.setattr(config, "general", lambda: {"core_rules": "block"})


# ---------- 1: a probe is hard to draw, checked for wings, and its real photo stands in ----------

def test_a_probe_is_hard_to_draw_and_checked_for_a_bird_look(monkeypatch):
    from studio import art
    assert art.hard_subject("the Europa Clipper probe skimming the goal line") == "probe"
    seen = {}

    def scores(ims, texts):
        seen["texts"] = texts
        return [[0.2, 0.3, 0.2, 0.2]]
    monkeypatch.setattr(art, "clip_scores", scores)
    got = art.broken(["p.png"], ["probe"])
    assert "bird" in seen["texts"][1] and got[0][0] is True


def test_the_same_thing_twice_counts_as_broken(monkeypatch):
    from studio import art
    monkeypatch.setattr(art, "clip_scores", lambda ims, texts: [[0.3, 0.2, 0.2, 0.3]])
    assert art.broken(["m.png"], ["moon"])[0][0] is True
    monkeypatch.setattr(art, "doubles_on", lambda: False)
    monkeypatch.setattr(art, "clip_scores", lambda ims, texts: [[0.3, 0.2]])
    assert art.broken(["m.png"], ["moon"])[0][0] is False


def test_a_still_broken_probe_gets_the_real_photo_found_for_it():
    from studio import video
    scenes = [{"art": "Europa Clipper in a clean room", "real": "Europa Clipper"}, {"art": "a football field"},
              {"art": "the probe skimming the one-yard line", "shots": [{"art": "a"}, {"art": "b"}]},
              {"art": "the Moon over the field"}]
    raws = {0: "photo.png", 1: "f.png", 2: "bird.png", 3: "moon.png"}
    got = {0: {"id": "x", "frame": {}}}
    assert video.reuse_photos(scenes, raws, got, {2, 3}) == [3]
    assert raws[2] == "photo.png" and got[2]["painted"] == "bird.png" and len(scenes[2]["shots"]) == 1
    assert raws[3] == "moon.png" and 3 not in got


# ---------- 2: an American football field ----------

def test_a_football_field_is_drawn_american():
    from studio import art
    p = art.prompt({"art": "a probe over a 100-yard football field at night"}, "")
    assert "American football field" in p and "yard lines" in p
    assert art.american_football("a soccer football pitch") == "a soccer football pitch"


# ---------- 3: the picture shows the place the line names ----------

def test_the_picture_shows_the_planet_the_line_names():
    from studio import video
    assert video.said_place("Jupiter glowing in deep space", "Europa Clipper passed Earth") == \
        "Earth glowing in deep space"
    assert video.said_place("Jupiter glowing", "heading to Jupiter.") == "Jupiter glowing"
    assert video.said_place("a field at night", "passed Earth") == "a field at night"
    sc = video.board_fields({"art": "Jupiter glowing in deep space"}, {"real": "Jupiter"}, "Clipper passed Earth")
    assert sc["art"].startswith("Earth") and sc["real"] == "Earth"


# ---------- 5: no lines written like notes ----------

def test_a_line_written_like_notes_is_a_rule_problem():
    lines = [{"text": "How close did NASA's probe skim you?"},
             {"text": "Moon: 384,400 kilometers off; Clipper's plan: within 3,450."},
             {"text": "The flyby was at 9:30 in the morning."},
             {"text": "Clipper: no way, or knew it? Comment which."}]
    assert _rules.note_lines(lines) == ["Moon: 384,400 kilometers off; Clipper's plan: within 3,450."]


# ---------- 6: 52-57 words, 25 s maximum ----------

def test_length_is_52_to_57_words_and_25_seconds_at_most():
    from studio import script
    assert _rules.WORDS == (52, 57) and _rules.SECONDS[1] == 25.0 and _rules.TARGET == (18.0, 24.0)
    assert _rules.WORDS[1] / _rules.PACE + 1.2 <= _rules.SECONDS[1]


# ---------- 7: the final review asks whether everything looks real ----------

def test_the_final_review_asks_about_realism(monkeypatch, tmp_path):
    import inspect
    from studio import finalreview
    src = inspect.getsource(finalreview)
    assert "bird wings" in src and '"realistic"' in src
