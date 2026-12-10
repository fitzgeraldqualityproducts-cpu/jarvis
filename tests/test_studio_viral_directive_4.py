"""Connor's fourth directive ("maximum virality + strong emotional peaks", 2026-12-10, after the Saturn sample):
55-65 words with a 27 s maximum and fixes 1-5."""
import pytest
from studio import rules as _rules

REAL_MODE = _rules.mode


@pytest.fixture(autouse=True)
def core_rules_on(monkeypatch):
    from studio import config, rules
    monkeypatch.setattr(rules, "mode", REAL_MODE)
    monkeypatch.setattr(config, "general", lambda: {"core_rules": "block"})


SATURN = [{"text": "Is there a planet lighter than your bathwater?", "beat": "hook"},
          {"text": "Less dense floats. Saturn is 687 kilograms per cubic meter. Water is 1,000.", "beat": "setup"},
          {"text": "Picture it in a giant tub: how much pokes out?", "beat": "math"},
          {"text": "Yes. It floats, with nearly a third, 31 percent, above the water.", "beat": "payoff"},
          {"text": "Part two: would it stay in one piece? Comment HOLD or FALL APART.", "beat": "loop"}]


def test_length_is_55_to_65_words_with_a_27_second_maximum():
    from studio import rules
    # since the seventh directive (2026-12-10): 55-60 words, 26 s maximum, 24 s ideal
    assert rules.WORDS == (55, 60) and rules.SECONDS[1] == 26.0 and rules.TARGET[1] == 24.0


# ---------- 1: the screen shows what the voice says ----------

def test_a_fraction_on_screen_becomes_the_percent_the_voice_says():
    from studio import rules
    line = SATURN[3]["text"]
    sc, note = rules.said_number(line, {"type": "number", "value": "0.313", "label": "share above water ≈ 31%"})
    assert sc["value"] == "31%" and sc["label"] == "share above water" and "31%" in note
    sc, note = rules.said_number(line, {"type": "equation", "left": "1 − 0.687", "right": "0.313",
                                        "label": "share above water", "art": "Saturn in a tub"})
    assert sc["type"] == "number" and sc["value"] == "31%" and "left" not in sc and sc["art"] == "Saturn in a tub"
    assert "working" in note


def test_a_sum_the_voice_says_exactly_stays_a_sum():
    from studio import rules
    eq = {"type": "equation", "left": "12,756 ÷ 30", "right": "425 s"}
    assert rules.said_number("That's 425 seconds.", eq) == (eq, "")
    assert rules.said_number("Seven minutes.", eq) == (eq, "")                # nothing close said: left alone
    num = {"type": "number", "value": "31%"}
    assert rules.said_number(SATURN[3]["text"], num) == (num, "")


# ---------- 2: A-or-B endings ----------

def test_binary_endings_are_allowed_again():
    from studio import rules
    for t in ("Comment HOLD or FALL APART.", "Would it hold or fall apart? Comment which."):
        assert rules.cta_type(t) == "binary" and rules.cta_problems(t) == [], t
    assert rules.cta_problems("Would you rather float or sink?")              # no comment ask, and "would you rather"
    assert rules.cta_type(SATURN[-1]["text"]) == "series" and rules.cta_problems(SATURN[-1]["text"]) == []
    assert "HOLD or FALL APART" in rules.CRITIC_ASK
    from studio import script
    assert "HOLD or FALL APART" in script.CTA_ENDING


# ---------- 3: smooth, friendly speech ----------

def test_a_choppy_run_of_tiny_sentences_is_flagged():
    from studio import rules
    assert rules.choppy(SATURN) == ["Less dense floats. Saturn is 687 kilograms per cubic meter. Water is 1,000."]
    assert any(p.startswith("rule: choppy") for p in rules.script_problems(SATURN, words=False))
    assert any("choppy" in p for p in rules.pacing_notes(SATURN))
    smooth = [dict(SATURN[0]), {"text": "Saturn's so light, 687 kilograms per cubic meter against water's 1,000, "
                                        "that it would actually float.", "beat": "setup"}] + [dict(x) for x in SATURN[2:]]
    assert rules.choppy(smooth) == []
    # decimals aren't sentence ends, and the hook and the CTA are left alone
    assert rules.choppy([{"text": "Short. Hook. Here."}, {"text": "Saturn is 0.687 times as dense as water, so it floats."},
                         {"text": "Comment. Your. Guess."}]) == []
    from studio import script
    assert "excited friend" in script.CTA_ENDING and "choppy" in script.CTA_ENDING


# ---------- 4: name the subject, draw it the way people know it ----------

def test_the_first_frame_names_the_subject_when_the_hook_doesnt():
    from studio import video
    sc = video.name_subject({"type": "headline", "text": SATURN[0]["text"]}, SATURN[0]["text"], "Saturn")
    assert sc["text"].startswith("Saturn: ")
    same = {"type": "headline", "text": "How light is Saturn?"}
    assert video.name_subject(same, "How light is Saturn?", "Saturn") == same
    assert video.name_subject(same, "x", "a giant ringed gas planet floating in a bath") == same   # too long
    n = video.name_subject({"type": "number", "value": "687", "label": "kg per m³"}, "Is 687 light?", "the Moon")
    assert n["label"] == "Moon: kg per m³"


def test_famous_things_are_drawn_with_the_feature_people_know():
    from studio import art
    p = art.prompt({"art": "a golden planet floating in a bathtub", "look": "Saturn, a pale gold gas giant"}, "x")
    assert "rings" in p and art.ROUND_TAIL not in p
    p = art.prompt({"art": "Saturn with its rings in a bathtub"}, "x")
    assert art.famous("Saturn with its rings") == "" and p.count("rings") == 1
    assert art.ROUND_TAIL in art.prompt({"art": "the Moon over the sea"}, "The Moon")


# ---------- 5: show the absurdity at the peak ----------

def test_the_peak_line_gets_the_show_the_absurdity_brief():
    import json
    from studio import video
    st = {"lines": SATURN}
    assert video.peak_line({"checks": json.dumps({"critic": {"viral": {"wow_line": 3}}})}, st) == 2
    assert video.peak_line({"checks": "{}"}, st) == 3                                  # the payoff, else
    note = video.peak_note(2, SATURN[2]["text"])
    assert "SHOW THE ABSURDITY" in note and "IN a giant bathtub" in note and "never hovering above" in note
