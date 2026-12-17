"""The story check's formula re-run (2026-12-17). Short 99 ("The Moon Will Drift About 3 Meters Away in Your
Lifetime") was stopped by "the formula r*T/100 works out to 0.0304 m, not 3.04 m": the writer divided by 100 to
turn centimetres into metres, and Jarvis converted to metres first, so the conversion happened twice. Video 98
("2**n works out to 8,5...") gave its answer as "8.6 billion", which Jarvis read as 8.6."""
from studio import narrative


def _lines(*texts):
    return [{"text": t, "beat": "setup", "facts": ["F1"]} for t in texts]


MOON = {"question": "How far will the Moon drift in your lifetime?", "premise": "the Moon slowly moves away",
        "answer": "about 3 meters",
        "quantities": [{"name": "r", "means": "drift per year", "value": 3.8, "unit": "cm/year", "from": "F1"},
                       {"name": "T", "means": "a lifetime", "value": 80, "unit": "years", "from": "example"}],
        "formula": {"expr": "r*T/100"}, "result": {"value": 3.04, "unit": "m"}}
MOON_LINES = _lines("The Moon drifts 3.8 centimeters away every year.", "Over 80 years, that's about 3 meters.")


def hard(model, lines):
    return [p for p in narrative.model_check(model, lines) if p["hard"]]


def test_a_conversion_written_into_the_formula_is_not_counted_twice():
    assert not hard(MOON, MOON_LINES)
    assert not [p for p in narrative.model_check(MOON, MOON_LINES) if p["kind"] == "model_result"]


def test_the_same_formula_in_si_still_passes_and_a_wrong_answer_still_fails():
    assert not hard(dict(MOON, formula={"expr": "r*T"}), MOON_LINES)     # 3.8 cm/yr x 80 yr = 3.04 m in SI too
    wrong = dict(MOON, result={"value": 30.4, "unit": "m"})
    assert any(p["kind"] == "model_result" for p in hard(wrong, MOON_LINES))


def test_a_plain_unit_mix_up_with_no_conversion_in_the_formula_still_fails():
    model = {"question": "How far?", "premise": "a car drives", "answer": "30 km",
             "quantities": [{"name": "v", "means": "speed", "value": 60, "unit": "km/h", "from": "F1"},
                            {"name": "t", "means": "time", "value": 30, "unit": "minutes", "from": "F1"}],
             "formula": {"expr": "v*t"}, "result": {"value": 1800, "unit": "km"}}
    lines = _lines("A car does 60 kilometers an hour for 30 minutes.", "That's 1,800 kilometers.")
    assert any(p["kind"] == "model_result" for p in hard(model, lines))      # right as written, wrong in reality
    model["result"] = {"value": 30, "unit": "km"}
    assert not hard(model, lines)


def test_scale_words_in_the_answer_are_read():
    assert narrative._num("8.6 billion") == 8.6e9 and narrative._num("1,200") == 1200
    assert narrative.parse_unit("billion") == ({}, 1e9)
    model = {"question": "How many after 33 doublings?", "premise": "a number doubles", "answer": "8.6 billion",
             "quantities": [{"name": "n", "means": "doublings", "value": 33, "unit": "doublings", "from": "example"}],
             "formula": {"expr": "2**n"}}
    lines = _lines("Double it 33 times.", "You get about 8.6 billion.")
    for res in ({"value": 8.6, "unit": "billion"}, {"value": "8.6 billion", "unit": ""},
                {"value": "8,589,934,592", "unit": ""}):
        assert not [p for p in narrative.model_check(dict(model, result=res), lines)
                    if p["kind"] == "model_result"], res
    assert any(p["kind"] == "model_result" for p in narrative.model_check(
        dict(model, result={"value": 86, "unit": "billion"}), lines))
