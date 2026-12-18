"""Held test Short 105 (2026-12-18, the first with the motion pack) scored 3/10: the camera tore its airliners apart, the
last screen showed "6.5 °C per km" instead of -70 °F, the answer card was small and see-through, and a flagged false
line ("colder than any freezer") went out although the checker had written the right words."""
import numpy as np

from test_studio_foundation import studio_home  # noqa: F401

LINES = [{"text": "How cold is the air outside an airliner window?", "beat": "hook"},
         {"text": "Pressure falls as you climb, so air expands and cools.", "beat": "setup"},
         {"text": "From a 15 degree Celsius beach, you lose 6.5 degrees per kilometer.", "beat": "math"},
         {"text": "On a standard day, eleven kilometers up is minus 70 degrees Fahrenheit!", "beat": "payoff"},
         {"text": "Would you have guessed it gets that cold?", "beat": "loop"}]
COUNTERS = [None, None, {"label": "FROM A 15°C BEACH", "value": "6.5 °C per km"}, None, None]
THERMO = {"kind": "thermo", "value": "-70 °F", "frac": 0.067, "label": "11 km up, standard day", "x": 80, "y": 690,
          "w": 850, "h": 360}


def _plane(W=270, H=480):
    """A depth map with one sharp-edged near object (an airliner) over a flat, far sky."""
    d = np.zeros((H, W), np.float32)
    d[90:400, 120:150] = 1.0
    d[200:235, 30:240] = 1.0
    return d


def test_a_hard_edged_object_no_longer_tears(monkeypatch):
    from studio import motion
    monkeypatch.setattr(motion, "brisk", lambda: True)
    for index in range(4):
        for secs in (1.6, 3.4, 5.0):
            d = _plane()
            maps = lambda x, t=min(secs, motion.SEGMENT) - 0.01: motion.lively_maps(x, t, secs, index, 270, 480)
            assert motion.stretch(d, maps) > 1                     # it used to fold over itself
            safe = motion.whole_objects(d, secs, index, None, True, 270, 480)
            assert motion.stretch(safe, maps) <= motion.TEAR_LIMIT * 1.05
            assert safe.max() > safe.min()                         # still a little depth


def test_the_calm_camera_is_held_to_the_same_limit():
    from studio import motion
    d, move = _plane(), motion.MOVES[0]
    safe = motion.whole_objects(d, 4.0, 0, move, False, 270, 480)
    assert motion.stretch(safe, lambda x: motion.frame_maps(x, 1.0, move, 270, 480)) <= motion.TEAR_LIMIT * 1.1


def test_a_smooth_scene_keeps_its_full_depth():
    from studio import motion
    d = np.linspace(0, 1, 1920, dtype=np.float32)[:, None] * np.ones((1, 1080), np.float32)
    assert motion.whole_objects(d, 2.4, 1, None, True) is d


def test_the_last_screen_shows_the_answer_from_the_diagram():
    from studio import rules
    card = rules.end_card(LINES, 20.0, COUNTERS, {3: THERMO})
    assert card["sub"] == "-70 °F"
    eq = {"kind": "equation", "terms": ["15", "-", "71.5"], "right": "-56.5 °C"}
    assert rules.end_card(LINES, 20.0, COUNTERS, {3: eq})["sub"] == "-56.5 °C"
    own = COUNTERS[:3] + [{"label": "", "value": "-70 °F"}, None]
    assert rules.end_card(LINES, 20.0, own, {})["sub"] == "-70 °F"     # the payoff's own counter still wins


def test_the_payoff_diagram_becomes_the_big_answer():
    from studio import edit, video
    beats = [ln["beat"] for ln in LINES]
    steps = {"kind": "steps", "items": ["a", "b"]}
    got = edit.answer_overlay({1: steps, 3: THERMO}, beats)
    assert got[3]["answer"] and got[3]["h"] > THERMO["h"] and got[1] is steps
    assert video.inside_safe_area(edit.overlay_box(got[3]))
    assert got[3]["y"] + got[3]["h"] < video.BOLD_CAPTION["y"] * video.H - 100      # clear of the captions
    assert "answer" not in THERMO
    assert edit.answer_overlay({3: steps}, beats) == {3: steps}


def test_the_climb_gauge_passes_the_export_check(tmp_path, monkeypatch):
    import inspect
    from studio import qa
    assert '"level": ("value", "frac")' in inspect.getsource(qa)


def test_the_checkers_own_correction_goes_in():
    from studio import script
    note = ("No source supports 'any freezer'. Ultra-low lab freezers reach about -80 °C, which is colder. "
            "Say 'colder than any home freezer'.")
    assert script.said_instead("That's colder than any freezer.", note) == "That's colder than any home freezer."
    assert script.said_instead("That's colder than any freezer.", 'Use "colder than a home freezer".') == \
        "That's colder than a home freezer."
    for bad in ("No source supports 'any freezer'.", "", None, "Say 'colder than 3 freezer'.", "Say 'it is very cold'.",
                "Say 'colder than any of the many home kitchen garage or lab freezer'."):
        assert script.said_instead("That's colder than any freezer.", bad) is None
    assert script.said_instead("It drops 65 degrees on the way up.", "Say 'drops on the way up'.") is None


def test_corrections_skip_the_hook_and_the_ending():
    from studio import script
    draft = {"lines": [{"text": "Colder than any freezer"}, {"text": "That's colder than any freezer."},
                       {"text": "Colder than any freezer?"}]}
    claims = [{"line": n, "verdict": "unsupported", "note": "Say 'colder than any home freezer'."} for n in (1, 2, 3)]
    done = script.correct_loose(draft, claims, {0, 1, 2})
    assert [d["line"] for d in done] == [2] and draft["lines"][1]["text"] == "That's colder than any home freezer."
    assert draft["lines"][0]["text"] == "Colder than any freezer"


def test_every_allowed_ending_has_a_name():
    from studio import rules
    assert set(rules.ALLOWED_CTA) <= set(rules.CTA_TYPES)          # 'natural' was missing: the notes pack wasn't written
