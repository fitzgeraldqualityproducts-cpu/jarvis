"""The fact-check reads lines the way a viewer hears them (Short 100, popcorn, 2026-12-17): it was stopped for
"'pressure cooker' is a comparison not on the page" (the page backs the steam pressure underneath) and for calling
"nearly all pop" wrong when the page says 96% (48 of 50) popped. A real wrong number still fails."""
from studio import script

LINES = ["Why does popcorn explode?",
         "Inside each kernel, water turns to steam, like a tiny pressure cooker.",
         "At about 180 C the hull bursts, and nearly all pop.",
         "Comment your guess."]


def _one(claim):
    return script.fair_reading([dict(claim)], LINES)[0]


def test_a_marked_comparison_whose_fact_is_sourced_passes():
    c = _one({"line": 2, "verdict": "unsupported", "fact": "F1",
              "note": "'pressure cooker' is a comparison not on the page"})
    assert c["verdict"] == "supported" and c["overruled"] == "unsupported"


def test_a_comparison_that_misleads_or_has_no_source_still_fails():
    for claim in ({"line": 2, "verdict": "unsupported", "note": "the pressure cooker comparison is not on the page"},
                  {"line": 2, "verdict": "unsupported", "fact": "F1",
                   "note": "the comparison is not on the page, and actually the steam escapes slowly"},
                  {"line": 2, "verdict": "unsupported", "fact": "F1", "note": "no source says kernels hold water"},
                  {"line": 2, "verdict": "wrong", "fact": "F1", "note": "the comparison isn't on the page"}):
        assert _one(claim)["verdict"] == claim["verdict"], claim


def test_hedged_wording_is_read_with_its_hedge():
    for note in ("the source says 96% popped, not all", "48 of 50 kernels popped",
                 "only 96 percent popped (48 of 50)"):
        c = _one({"line": 3, "verdict": "wrong", "fact": "F2", "note": note})
        assert c["verdict"] == "supported", note


def test_a_real_wrong_number_still_fails():
    for note in ("only 60% popped", "the source says 30 of 50 popped",
                 "96% popped, but the hull bursts at 200 C, not 180 C",
                 "the hull bursts at 200 C"):
        assert _one({"line": 3, "verdict": "wrong", "fact": "F2", "note": note})["verdict"] == "wrong", note
    lines = ["Every kernel pops."]
    assert script.fair_reading([{"line": 1, "verdict": "wrong", "note": "96% popped"}], lines)[0]["verdict"] == "wrong"


def test_the_checker_is_told_to_read_fairly():
    assert "pressure\ncooker" in script.FAIR_READING and "96%" in script.FAIR_READING
    import inspect
    src = inspect.getsource(script)
    assert src.count("{FAIR_READING}{EVENT_CHECK}") == 2
