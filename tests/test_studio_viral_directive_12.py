"""Grok's twelfth directive ("maximum peak + high visual standard + natural flow", 2026-12-11, after the Moon
backpack sample): fixes 1-6."""
import pytest
from studio import rules as _rules

REAL_MODE = _rules.mode


@pytest.fixture(autouse=True)
def core_rules_on(monkeypatch):
    from studio import config, rules
    monkeypatch.setattr(rules, "mode", REAL_MODE)
    monkeypatch.setattr(config, "general", lambda: {"core_rules": "block"})


# ---------- 1: the peak and the ending never go blank ----------

def test_the_peak_takes_the_locked_things_picture_instead_of_a_blank(tmp_path):
    from studio import art
    scenes = [{"art": "astronaut", "things": ["orange backpack"]}, {"art": "moon", "things": ["orange backpack"]},
              {"art": "a grown-up piggyback", "peak": True}, {"art": "the end"}]
    raws = {0: tmp_path / "a.png", 1: tmp_path / "b.png", 2: tmp_path / "c.png", 3: tmp_path / "plain_04.png"}
    assert art.must_show(scenes, 2, sorted(raws)) and art.must_show(scenes, 3, sorted(raws))
    assert not art.must_show(scenes, 1, sorted(raws))
    assert art.stand_in(scenes, raws, 2) == raws[1]                 # nearest picture of the locked thing
    assert art.stand_in([{"art": "x"}, {"art": "y"}], {0: "a.png", 1: "b.png"}, 1) is None


# ---------- 2: no crunchy 4x sharpening on photo-real pictures ----------

def test_photo_real_pictures_are_not_sharpened(monkeypatch):
    from studio import art, config
    monkeypatch.setattr(art, "photo_real_on", lambda: config.general().get("photo_real", False) is True)
    monkeypatch.setattr(art, "model_name", lambda: str(config.general().get("art_model") or "turbo"))
    monkeypatch.setattr(config, "general", lambda: {"photo_real": True, "art_model": "realvis"})
    assert art.skip_sharpen()
    monkeypatch.setattr(config, "general", lambda: {"photo_real": True, "art_model": "realvis",
                                                    "sharpen_photo_real": True})
    assert not art.skip_sharpen()
    monkeypatch.setattr(config, "general", lambda: {})
    assert not art.skip_sharpen()


# ---------- 3: the hook shows the place it names ----------

def test_the_first_picture_is_set_where_the_hook_says():
    from studio import video
    got = video.hook_place("an astronaut with a huge orange backpack",
                           "How heavy is a 1,000-pound backpack on the Moon?")
    assert "surface of the Moon" in got
    assert video.hook_place("the Moon over a field", "How far is the Moon?") == "the Moon over a field"
    assert video.hook_place("a red car", "How fast does Earth spin?") == "a red car"


# ---------- 4: chart labels cut at whole words ----------

def test_a_long_bar_label_is_cut_at_a_word_with_no_open_bracket():
    from studio import edit
    assert edit._label("Same backpack on Moon (≈ 1/6 weight)", 24) == "Same backpack on Moon"
    assert edit._label("Backpack on Earth", 24) == "Backpack on Earth"


# ---------- 5: a clean backup ending ----------

def test_the_code_made_ending_is_clean_and_easy_to_say():
    lines = [{"text": "How heavy is it on the Moon?"}, {"text": "It feels like 165 pounds."}, {"text": "x"}]
    c = _rules.build_cta(lines)
    assert c == "Was that more or less than you guessed? Comment which."
    assert _rules.cta_problems(c) == [] and _rules.asks_given(lines[:2] + [{"text": c}]) == ""


# ---------- 6: natural flow ----------

def test_a_textbook_aside_is_flagged_and_the_writer_has_groks_example():
    from studio import script
    assert _rules.robotic("Watch the straps, since weight is just gravity's pull.")[0].startswith("explainer filler")
    assert _rules.robotic("But the Moon's gravity is so weak, that same backpack only feels like 165 pounds.") == []
    assert "full-grown adult sitting on your shoulders" in open(script.__file__).read()


# ---------- Connor (2026-12-11): compare two art styles, test runs only ----------

def test_style_3d_is_a_clean_render_with_no_photo_inserts(monkeypatch):
    from studio import __main__ as cli, art, footage
    for name in ("photo_real_on", "model_name", "style_for", "cutout_on", "guide_on", "skip_sharpen"):
        monkeypatch.setattr(art, name, getattr(art, name))
    monkeypatch.setattr(footage, "photos_on", footage.photos_on)
    assert cli._style(["test"]) is None
    assert cli._style(["sample", "--style", "3d"]) == "3d"
    assert art.style_for("hud") == art.STYLE["3d"] and not art.photo_real_on() and not footage.photos_on()
    # thirteenth directive: 3D is painted by RealVisXL (Turbo drew spikes), enlarged but not sharpened
    assert art.model_name() == "realvis" and art.skip_sharpen()
    with pytest.raises(SystemExit):
        cli._style(["test", "--style", "anime"])


def test_a_style_re_render_asks_claude_nothing(monkeypatch):
    from studio import finalreview, video
    monkeypatch.setattr(video, "NO_CLAUDE", True)
    monkeypatch.setattr(finalreview, "stills_check", lambda *a, **k: (_ for _ in ()).throw(AssertionError("asked")))
    used = {}
    video._stills_check(1, [], [], {0: "a.png"}, {}, None, used, {})
    assert used["stills"].startswith("skipped")
