"""Short 127's third make (2026-12-22): a number said in words failed the number check, and the shade for a counter was
drawn in scenes that had none."""
import json

import numpy as np
import pytest

from studio import art, director, qa, rules, video


def _row(line):
    return {"hook": "", "body": line, "structure": json.dumps({"lines": [{"text": line}]})}


@pytest.mark.parametrize("said, shown", [
    ("The Sun turns about four million tons into light.", "4,000,000"),
    ("Sound would take ninety-three million miles.", "93,000,000"),
    ("It weighs twenty-five thousand pounds.", "25,000"),
    ("That is one point five million cats.", "1,500,000"),
])
def test_a_number_said_in_words_matches_its_digits(said, shown):
    assert qa.unmatched_numbers([{"type": "number", "value": shown}], _row(said)) == []


def test_a_number_nobody_says_still_fails():
    row = _row("The Sun turns about four million tons into light.")
    assert qa.unmatched_numbers([{"type": "number", "value": "57"}], row) == [(1, "value", 57.0)]
    assert qa.unmatched_numbers([{"type": "number", "value": "5,000,000"}], row)


def test_spelled_reads_each_number_whole_and_apart():
    assert [v for v, _ in rules.spelled("one of two million cats and one dog")] == [2e6]
    assert [v for v, _ in rules.spelled("two hundred and fifty, then forty-one thousand")] == [250.0, 41000.0]
    assert rules.spelled("one pyramid") == [] and rules.spelled(None) == []


@pytest.mark.parametrize("style", ["bold", "serif"])
def test_no_counter_no_smudge(monkeypatch, style):
    monkeypatch.setattr(video, "type_style", lambda: style)
    with_, without = art.hud_shade(108, 192), art.hud_shade(108, 192, counter=False)
    y, x = int(0.2 * 192), int(0.18 * 108)
    assert with_[y, x, 0] > 0.25 and without[y, x, 0] < 0.01
    assert np.allclose(with_[int(0.66 * 192):], without[int(0.66 * 192):], atol=0.01)  # the caption's part is the same


def test_the_caption_band_is_lighter_under_outlined_letters(monkeypatch):
    peak = {}
    for style in ("bold", "serif"):
        monkeypatch.setattr(video, "type_style", lambda s=style: s)
        peak[style] = float(art.hud_shade(108, 192, counter=False).max())
    assert 0.1 < peak["bold"] < 0.2 and peak["serif"] > 0.4


def test_the_planner_is_told_what_the_answer_shows():
    assert "biggest thing on screen" in director.RULES and "Great Pyramid of Giza" in director.RULES
