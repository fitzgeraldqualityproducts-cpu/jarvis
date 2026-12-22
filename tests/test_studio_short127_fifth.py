"""Short 127's fifth make (2026-12-22): its real NASA Sun was swapped for a painted fireball twice, its pyramid for a small
Sun on black, and its answer, "about one pyramid", was only read in the caption."""
import pytest

from studio import picfix, space, video

BEATS = ["hook", "setup", "payoff", "loop"]
LINES = ["How much Sun disappears in two heartbeats?", "It burns four million tons a second.",
         "In two beats, the Sun loses about one pyramid.", "That's sunshine."]


def _scenes(text, **kw):
    return [{"type": "headline", "text": "x"}, {"type": "headline", "text": "y"},
            dict({"type": "headline", "text": text, "label": "lost in two heartbeats"}, **kw), {"type": "headline", "text": "z"}]


@pytest.mark.parametrize("text, line, value, unit", [
    ("About one pyramid", LINES[2], "1", "pyramid"),
    ("12 school buses", "That's 12 school buses, nose to tail.", "12", "school buses"),
    ("A whole planet", "It has moved a whole planet over.", "1", "whole planet"),
])
def test_an_answer_that_is_a_thing_gets_the_big_answer_card(text, line, value, unit):
    lines = LINES[:2] + [line] + LINES[3:]
    sc = _scenes(text)
    out = video.answer_card(video.huds(video.thing_answer(sc, lines, BEATS), lines), BEATS, lines)
    assert (sc[2]["type"], sc[2]["value"], sc[2]["unit"]) == ("number", value, unit)
    assert out[2]["answer"] and out[2]["value"] == f"{value} {unit}"


@pytest.mark.parametrize("text", ["Every raindrop hits the brakes", "About two pyramids", "Sunshine"])
def test_other_headlines_and_things_nobody_says_stay_headlines(text):
    assert video.thing_answer(_scenes(text), LINES, BEATS)[2]["type"] == "headline"


def test_the_real_sun_is_never_retaken_as_a_painting(monkeypatch):
    skipped = []
    monkeypatch.setattr(picfix, "key_on", lambda: True)
    monkeypatch.setattr(picfix, "key_misses", lambda scenes, raws, skip=(): (skipped.append(set(skip)), {})[1])
    monkeypatch.setattr(picfix, "prepaint", lambda *a, **k: None)
    scenes = [{"real": "Sun"}, {"art": "a planet far away"}]
    drawn = {"drawn": True, "source": "nasa"}
    picfix.check_keys(1, scenes, ["a", "b"], {0: "a.png", 1: "b.png"}, {0: drawn, 1: drawn}, {}, "hud")
    assert skipped == [{0}]


def test_a_pyramid_in_front_of_the_sun_is_about_the_pyramid(monkeypatch, tmp_path):
    drew = []
    monkeypatch.setattr(space, "bodies_on", lambda: True)
    monkeypatch.setattr(space, "count_on", lambda: False)
    monkeypatch.setattr(space, "draw_bodies", lambda bl, out, **k: (drew.append(bl), (None, "no"))[1])
    art = "one pyramid dissolving into golden light before a gigantic Sun, whole in space"
    for real in ("pyramid", "Great Pyramid of Giza"):
        space.apply(1, [{"art": art, "real": real}], ["x"], {0: "p.png"}, {}, {}, tmp_path)
    assert not drew
    space.apply(1, [{"art": "the whole Sun in space", "real": "Sun"}], ["x"], {0: "p.png"}, {}, {}, tmp_path)
    assert len(drew) == 1


def test_two_suns_in_a_row_get_another_real_view(monkeypatch):
    from studio import art
    monkeypatch.setattr(picfix, "lookalike_on", lambda: True)
    monkeypatch.setattr(picfix, "lookalike_runs", lambda raws, sec: [[0, 1]])
    monkeypatch.setattr(space, "bodies_on", lambda: True)
    monkeypatch.setattr(space, "another_view", lambda *a, **k: ("sun2.png", {"id": "nasa_1", "drawn": True}))
    monkeypatch.setattr(art, "repaint", lambda *a, **k: pytest.fail("painted a Sun"))
    checked = []
    monkeypatch.setattr(picfix, "fix_dark", lambda *a, only=None, **k: checked.append(only))
    raws, photos, used = {0: "s1.png", 1: "s2.png"}, {}, {}
    assert picfix.fix_lookalikes(1, [{"real": "Sun"}, {"real": "Sun"}], ["a b", "c d"], raws, photos, used) == [2]
    assert raws[1] == "sun2.png" and photos[1]["id"] == "nasa_1" and photos[1]["painted"] == "s2.png" and checked == [{1}]
