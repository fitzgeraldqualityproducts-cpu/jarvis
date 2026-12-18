"""Held test Short 109 (2026-12-18): QA failed it for its own thermometer's "from 59°F", the "pressure falls, air spreads
out, air cools" line was three lines of small text over a plane, and nothing in the opening looked cold."""
import pytest

from studio import edit, motionpack, screentext, video

BEATS = ["hook", "setup", "payoff", "math", "loop"]
COLD = {"type": "temperature", "value": "-70", "from": "59", "unit": "°F", "label": "air at 36,000 ft", "low": "-80",
        "high": "70"}
STEPS = {"type": "steps", "items": ["Pressure falls", "Air spreads out", "Air cools"]}


@pytest.fixture
def pack(monkeypatch):
    monkeypatch.setattr(motionpack, "FORCE", True)


def test_the_thermometers_own_words_are_not_stray_text():
    ov = edit.overlay(dict(COLD, marks=[{"value": "32", "label": "freezing"}]))
    exp = screentext.expected_texts({"render": {"overlays": {"2": ov}}}, {"hook": "How cold?", "body": "59 degrees"})
    exp = [screentext.norm(e) for e in exp]
    for seen in ("from 59°F", "from 59°℉", "32°F freezing"):
        assert screentext.matches(screentext.norm(seen), exp)
    assert not screentext.matches(screentext.norm("from 12°F"), exp)       # a wrong number is still caught
    assert not screentext.matches("from 59 f", [screentext.norm("59 degrees Fahrenheit")])      # what used to fail


def test_gas_steps_are_drawn_as_moving_air(pack):
    ov = edit.overlay(STEPS)
    assert ov["kind"] == "gas" and [s["label"] for s in ov["stages"]] == STEPS["items"]
    a, (p, s, c) = ov["start"], ov["stages"]
    assert p["press"] < a["press"] and p["spread"] == a["spread"] and p["heat"] == a["heat"]
    assert s["spread"] > p["spread"] and s["heat"] == p["heat"]
    assert c["heat"] < s["heat"] and c["spread"] == s["spread"]
    assert video.inside_safe_area(edit.overlay_box(ov))


def test_a_squeezed_gas_warms_the_other_way(pack):
    ov = edit.overlay({"type": "steps", "items": ["Pump squeezes the air", "Pressure rises", "Air heats up"]})
    a, z = ov["start"], ov["stages"][-1]
    assert z["press"] > a["press"] and z["spread"] < a["spread"] and z["heat"] > a["heat"]


def test_other_steps_stay_a_list(pack, monkeypatch):
    for items in (["Cloud charges up", "Air breaks down", "Lightning strikes"], ["Air cools", "Water droplets form"],
                  ["Metal heats", "Metal expands"], ["Warm air cools", "Air spreads out"]):
        assert edit.overlay({"type": "steps", "items": items})["kind"] == "steps"
    monkeypatch.setattr(motionpack, "FORCE", False)
    monkeypatch.setattr(motionpack, "on", lambda: False)                   # real Shorts: unchanged until Connor says so
    assert edit.overlay(STEPS)["kind"] == "steps"


def test_the_opening_shows_the_temperature_dropping_without_the_answer(pack, monkeypatch):
    ovs = edit.answer_overlay({2: edit.overlay(COLD)}, BEATS)
    title = [100, 676, 909, 827]
    got = edit.opening_tease(ovs, BEATS, title)
    tz = got[0]
    assert tz["cold"] and tz["frac"] == 0.0 < tz["fromFrac"] and tz["value"] == "? °F"
    assert not any(ch.isdigit() for ch in tz["value"] + tz["label"] + tz["low"] + tz["high"])
    assert got[2] is ovs[2] and 0 not in ovs
    assert tz["y"] > title[3] and video.inside_safe_area(edit.overlay_box(tz))
    assert edit.opening_tease(ovs, BEATS, [100, 676, 909, 1000]) is ovs                # no room under a long title
    assert edit.opening_tease({2: edit.overlay(STEPS)}, BEATS, title).get(0) is None   # nothing to tease
    hot = edit.opening_tease({2: edit.overlay({"type": "temperature", "value": "50,000", "unit": "°F"})}, BEATS, title)[0]
    assert hot["frac"] == 1.0 and not hot["cold"]
    monkeypatch.setattr(motionpack, "on", lambda: False)
    assert edit.opening_tease(ovs, BEATS, title) is ovs


def test_the_export_check_and_the_planner_know_the_new_drawings():
    import inspect
    from studio import qa
    assert '"gas": ("stages", "start")' in inspect.getsource(qa)
    assert "SHOW that quality" in video.OPENING_NOTE


def test_a_card_never_waits_for_its_own_lines_caption():
    pages = [{"s": 10.85, "e": 13.01, "text": "minus 70 degrees"}, {"s": 13.01, "e": 14.79, "text": "Higher up, air"}]
    assert video.text_wait(pages, 13.133, 18.218) == 0                     # Short 109: the air card came 1.7 s late
    late = [{"s": 10.85, "e": 13.6, "text": "minus 70 degrees"}]
    assert video.text_wait(late, 13.133, 18.218) == pytest.approx(0.467)   # the last line's caption still counts
