"""Short 129 (2026-12-22) said Earth's speed in kilometers and its width in miles."""
import pytest

from studio import rules, script


def _d(*lines):
    return {"lines": [{"text": t} for t in lines], "editor": {"hook": 8, "pacing": 8, "cta": 8}}


def test_metric_and_us_units_together_go_to_the_one_early_rewrite(monkeypatch):
    monkeypatch.setattr(rules, "on", lambda: True)
    monkeypatch.setattr(script, "judge_early_on", lambda: True)
    d = _d("Earth moves about 30 kilometers every second.", "That's a whole planet, 8,000 miles wide.")
    p = [x for x in script.early_problems(d) if x.startswith("units: ")]
    assert len(p) == 1 and '"kilometers"' in p[0] and '"miles"' in p[0] and "US units" in p[0]


@pytest.mark.parametrize("lines", [
    ("Earth moves about 18 miles every second.", "It's 8,000 miles wide."),
    ("Picture a cloud a kilometer on each side.", "It holds about a million pounds of water."),
    ("Your foot covers about 12 inches.",),
    (),
])
def test_one_system_is_fine(lines):
    assert script.mixed_units(_d(*lines)) == ""
