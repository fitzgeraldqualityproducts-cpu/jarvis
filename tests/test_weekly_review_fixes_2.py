"""Weekly failure review, 2026-12-27 (Connor picked all three): the payoff's number always gets the big answer card,
drawn pictures keep their main thing above the captions before the render, and a Short a hair under 15 s holds its
last frame instead of failing."""
from PIL import Image, ImageDraw

from test_studio_foundation import studio_home  # noqa: F401


def test_a_payoff_headline_that_says_a_number_gets_the_answer_card():
    from studio import video
    scenes = [{"type": "number", "value": "700", "unit": "km", "label": "belt width"},
              {"type": "headline", "text": "Pack snacks"},
              {"type": "headline", "text": "The drive"}]
    lines = ["Could you drive through the asteroid belt?", "Pack snacks.", "It would take about 3.5 years nonstop."]
    hud = video.huds(scenes, lines)
    assert hud[2] is None
    out = video.payoff_number(hud, scenes, lines, ["hook", "setup", "payoff"])
    assert out[2]["value"] == "3.5 years" and out[2]["num"] == 3.5
    assert video.answer_card(out, ["hook", "setup", "payoff"], lines)[2]["answer"]


def test_a_payoff_without_a_number_or_with_its_own_counter_is_left_alone():
    from studio import video
    scenes = [{"type": "headline", "text": "a"}, {"type": "headline", "text": "b"}]
    beats = ["hook", "payoff"]
    assert video.payoff_number([None, None], scenes, ["Hook?", "It just floats."], beats)[1] is None
    own = {"label": "X", "value": "5 m"}
    assert video.payoff_number([None, own], scenes, ["Hook?", "About 9 m."], beats)[1] is own


def test_a_payoff_diagram_keeps_the_answer(monkeypatch):
    from studio import edit, video
    monkeypatch.setattr(edit, "overlays", lambda scenes, look="hud": {1: {"kind": "thermo"}})
    out = video.payoff_number([None, None], [{}, {}], ["Hook?", "It's -70 °F up there."], ["hook", "payoff"])
    assert out[1] is None


def test_a_short_a_hair_short_is_padded_and_a_truly_short_one_is_not(monkeypatch):
    from studio import rules, video
    monkeypatch.setattr(rules, "seconds", lambda: (15.0, 25.0))     # the PC's length setting when 125 failed
    assert video.short_by(14.95) == 0.3
    assert video.short_by(15.5) == 0.0
    assert video.short_by(13.0) == 0.0                # 2 s short: still fails, as it should
    monkeypatch.setattr(rules, "seconds", lambda: (18.0, 25.0))
    assert video.short_by(17.6) == 0.65                # the default 18 s floor works the same way


def _low_subject(path):
    img = Image.new("RGB", (540, 960), (20, 30, 60))
    d = ImageDraw.Draw(img)
    for x in range(0, 540, 12):                       # lots of detail near the bottom, where the captions go
        d.line([(x, 700), (x + 6, 940)], fill=(250, 250, 250), width=3)
    img.save(path)
    return path


def test_drawn_pictures_are_lifted_before_the_render(studio_home, tmp_path):  # noqa: F811
    from studio import config, picfix
    raws = {0: _low_subject(tmp_path / "hook.png"), 1: _low_subject(tmp_path / "drawn.png"),
            2: _low_subject(tmp_path / "photo.png")}
    used = {}
    done = picfix.lift_clear(raws, {2: {"query": "a real photo"}}, used)
    assert done == [2] and raws[1].name == "drawn_lifted.png" and "lifted" in used
    assert raws[0].name == "hook.png" and raws[2].name == "photo.png"     # the hook and real photos keep their framing
    config.set_values(lift_pictures=False)
    assert picfix.lift_clear({1: tmp_path / "drawn.png"}, {}, {}) == []
