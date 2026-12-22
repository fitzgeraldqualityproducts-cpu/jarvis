"""Bugs the held test Short 124 (Voyager 1, 2026-12-22) showed: "1,970s", and a review frame caught mid-fade."""
import json

from studio import finalreview, qa, rules


def test_a_decade_gets_no_comma():
    assert rules.commas("A 1970s probe") == "A 1970s probe"
    assert rules.commas("the 1970's") == "the 1970's" and rules.commas("1970\u2019s") == "1970\u2019s"
    assert rules.no_comma_numbers(["A 1970s probe"]) == []
    assert rules.commas("1500 s") == "1,500 s" and rules.commas("3600s") == "3,600s"      # seconds keep theirs
    assert rules.commas("1970 steps") == "1,970 steps"


def _row(line):
    return {"hook": "", "body": "", "structure": json.dumps({"lines": [{"text": line}]})}


def test_a_decade_on_screen_matches_the_spoken_word():
    scenes = [{"type": "headline", "text": "A 1970s probe"}]
    assert qa.unmatched_numbers(scenes, _row("It's a seventies space probe.")) == []
    assert qa.unmatched_numbers(scenes, _row("It's an old space probe.")) == [(1, "text", 1970.0)]
    assert rules.is_heard(1970.0, rules.heard("It's a seventies space probe."))


def test_the_review_looks_before_the_end_card_fades_in():
    rep = {"line_starts": [0.0, 3.083, 17.917, 22.9], "core_rules": {"end_card": {"start": 21.7}}}
    assert finalreview.moments(rep, 22.9)[-1] == (21.6, 2)
    rep["core_rules"]["end_card"]["start"] = 20.0                # the card is fully up: its own frame is fine
    assert finalreview.moments(rep, 22.9)[-1] == (21.9, 2)
    rep.pop("core_rules")
    assert finalreview.moments(rep, 22.9)[-1] == (21.9, 2)
