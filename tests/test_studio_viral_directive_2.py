"""Connor's second viral directive (2026-12-08), after the LEGO sample: commas on every on-screen number, the
screen matching the narration, one picture per sentence, a quick sum card, natural hooks, a sixth gate question,
tougher endings (a Part 2 tease must ask for a guess; challenge questions), and a 32 s hard maximum."""
import pytest

from studio import rules as _rules

REAL_MODE = _rules.mode


@pytest.fixture(autouse=True)
def core_rules_on(monkeypatch):
    from studio import config, rules, script
    monkeypatch.setattr(rules, "mode", REAL_MODE)
    monkeypatch.setattr(config, "general", lambda: {"core_rules": "block"})
    monkeypatch.setattr(script, "WORDS_MIN", rules.WORDS[0])
    monkeypatch.setattr(script, "WORDS_MAX", rules.WORDS[1])
    monkeypatch.setattr(script, "HOOK_MAX_WORDS", rules.HOOK_MAX_WORDS)
    monkeypatch.setattr(script, "HOOK_SPOKEN_MAX", rules.HOOK_SPOKEN_MAX)
    monkeypatch.setattr(script, "HOOK_GRAB_WORDS", rules.HOOK_GRAB_WORDS)


# ---------- A: numbers ----------

def test_commas_on_screen_numbers_but_years_stay():
    from studio import rules
    assert rules.commas("375000") == "375,000"
    assert rules.commas("3600 m") == "3,600 m"
    assert rules.commas("= 375000 bricks") == "= 375,000 bricks"
    assert rules.commas("375,000 bricks") == "375,000 bricks"           # already right: untouched
    assert rules.commas("1969") == "1969" and rules.commas("in 2023") == "in 2023"
    assert rules.commas("1969", "launch year") == "1969" and rules.commas("1500 AD") == "1500 AD"
    assert rules.commas("1500 kg") == "1,500 kg"
    assert rules.commas("12345.67 km") == "12,345.67 km" and rules.commas("0.0025 lb") == "0.0025 lb"
    assert rules.commas(950) == "950"
    assert rules.no_comma_numbers(["3600 m", "1969", "375,000"]) == ["3600"]


def test_huds_and_scenes_get_commas():
    from studio import video
    hs = video.huds([{"type": "number", "label": "Lego tower", "value": "3600", "unit": "m"},
                     {"type": "equation", "left": "crush load ÷ one brick", "right": "375000 bricks"}])
    assert hs[0]["value"] == "3,600 m" and hs[1]["value"] == "375,000 bricks"
    sc = video.screen_commas({"type": "compare", "unit": "m", "items": [{"label": "LEGO tower", "value": "3600"},
                                                                       {"label": "Burj Khalifa", "value": 828}]})
    assert sc["items"][0]["value"] == "3,600" and sc["items"][1]["value"] == 828


def test_end_card_shows_the_number_with_commas_and_unit():
    from studio import rules
    lines = [{"text": "How high can you actually stack LEGO before it crushes?", "beat": "hook"},
             {"text": "One brick holds 375,000 bricks.", "beat": "payoff"},
             {"text": "Part 2: why it buckles first. Guess the reason below.", "beat": "loop"}]
    card = rules.end_card(lines, 23.0)
    assert card["sub"] == "375,000 bricks"


def test_screen_unit_must_match_the_narration():
    from studio import rules
    assert "narration says miles" in rules.screen_unit_mismatch("About two miles, taller than four Burj Khalifas.",
                                                                 {"type": "number", "value": "3,600", "unit": "m"})
    assert rules.screen_unit_mismatch("About 2 miles up.", {"type": "number", "value": "2", "unit": "miles"}) == ""
    assert rules.screen_unit_mismatch("It cracked at 950 pounds.", {"type": "number", "value": "950 lb"}) == ""
    assert rules.screen_unit_mismatch("It's very tall.", {"type": "number", "value": "3,600", "unit": "m"}) == ""


# ---------- B: pictures ----------

def test_one_picture_per_sentence():
    from studio import video
    assert video.sentences("Build a tower on your desk. The bottom brick carries every brick above it.") == [
        "Build a tower on your desk.", "The bottom brick carries every brick above it."]
    shots = [{"art": "a desk", "camera": "push-in"}, {"art": "towers in a desert", "camera": "pan-left"},
             {"art": "the bottom brick", "camera": "close-up"}]
    sc = video.board_fields({"type": "headline", "art": "a red brick tower on a wooden desk"}, {"shots": shots},
                            "Build a tower on your desk. The bottom brick carries every brick above it.")
    assert len(sc["shots"]) == 2
    words = [{"w": w, "s": 2.0 + i * 0.4, "e": 2.0 + i * 0.4 + 0.3} for i, w in enumerate(
        "Build a tower on your desk. The bottom brick carries every brick above it.".split())]
    marks = video.sentence_marks(["hook", "Build a tower on your desk. The bottom brick carries every brick above it."],
                                 words, [0.0, 2.0, 7.0])
    assert marks[1] == [2.4]                      # "The" starts 6 words in
    assert video.shot_times(5.0, 2, [1.6, 3.0], marks[1]) == [0.0, 2.4]     # the cut lands on the sentence
    assert video.shot_times(5.0, 3, [1.6, 3.0], marks[1]) == [0.0, 1.6, 3.0]  # not enough sentences: as before


def test_the_sum_card_is_up_within_a_second():
    src = open(__import__("pathlib").Path(__import__("studio").__file__).parent / "remotion" / "src" /
               "Short.tsx", encoding="utf-8").read()
    assert "Math.min(0.12, Math.max(0.05, Math.min(span * 0.3, 0.6)" in src


def test_planner_is_told_sentences_units_and_commas():
    from studio import video
    src = open(video.__file__, encoding="utf-8").read()
    assert "one shot per\nsentence" in src and "never \"3,600 m\"" in src


# ---------- E: hooks ----------

def test_natural_hooks_fit_and_the_gate_asks_about_them():
    from studio import rules, script
    assert script.hook_checks("How high can you actually stack LEGO before it crushes?") == []
    assert script.hook_checks("What's the tallest tower you could theoretically build?") == []
    assert rules.HOOK_GRAB_BY == 1.5 and rules.HOOK_BY == 4.5
    assert "natural" in rules.VIRAL and '"natural"' in rules.VIRAL_SHAPE and '"natural"' in rules.VIRAL_ASK
    v, probs = rules.viral({k: True for k in rules.VIRAL} | {"natural": False})
    assert probs and "natural hook" in probs[0]


# ---------- F: endings ----------

def test_a_tease_alone_is_not_enough():
    from studio import rules
    assert rules.cta_type("Part 2: why a real tower would buckle first.") == "series"
    assert any("tease alone" in p for p in rules.cta_problems("Part 2: why a real tower would buckle first."))
    assert rules.cta_problems("Part 2 explains why it would collapse first. Guess the reason below.") == []


def test_the_tease_gets_a_comment_ask_for_free():
    from studio import rules
    draft = {"lines": [{"text": "How high can you stack LEGO?", "beat": "hook"},
                       {"text": "One brick holds 375,000 others.", "beat": "payoff"},
                       {"text": "Part 2: why a real tower would buckle first.", "beat": "loop"}]}
    fixed, note = rules.fix_cta(draft)
    assert fixed["lines"][-1]["text"] == "Part 2: why a real tower would buckle first. Guess why in the comments."
    assert "didn't ask for a comment" in note and rules.cta_problems(fixed["lines"][-1]["text"]) == []


def test_challenge_questions_are_an_ending_type():
    from studio import rules
    for t in ("Bet you can't guess which brick cracks first.", "Can you guess how many bricks that is?",
              "Guess how tall it gets before you rewatch."):
        assert rules.cta_type(t) == "challenge" and rules.cta_problems(t) == [], t
    assert rules.cta_type("What do you think?") is None
    assert "challenge" in rules.CTA_TYPES
    assert "Bet you can't" in rules.CRITIC_ASK and "opinion question" not in rules.CRITIC_ASK


# ---------- the 32 s cap ----------

def test_hard_maximum_is_28_seconds():
    from studio import rules
    assert rules.SECONDS == (18.0, 28.0) and rules.TARGET == (18.0, 26.0) and rules.WORDS == (50, 60)
    words = [{"w": w, "s": i * 0.3, "e": i * 0.3 + 0.25} for i, w in enumerate("How tall is it?".split())]
    tm = rules.timing(words, ["How tall is it?"], [0, 30], 33.0, [{"t": 11.0, "kind": "rehook"}])
    assert any("33.0 s long" in p and "18-28 s" in p for p in tm["problems"])


# ---------- 2026-12-10: the Earth sample's two bugs ----------

def test_end_card_shows_the_answer_not_the_hooks_number():
    from studio import rules
    lines = [{"text": "You're moving 30 kilometers every second.", "beat": "hook"},
             {"text": "Earth's 12,756 kilometers wide.", "beat": "setup"},
             {"text": "Seven minutes, about one coffee break.", "beat": "payoff"},
             {"text": "How many Earth-widths in an hour? Comment your guess.", "beat": "loop"}]
    huds = [{"value": "30 km/s"}, {"value": "12,756 km"}, {"value": "≈ 7 min"}, None]
    assert rules.end_card(lines, 24.0, huds)["sub"] == "≈ 7 min"
    assert rules.end_card(lines, 24.0)["sub"] == ""            # said in words and nothing on screen: no stray "30"


def test_a_tease_ending_still_gets_a_comment_prompt_in_the_description():
    from studio import rules
    lines = [{"text": "How far do you travel in a coffee break?", "beat": "hook"},
             {"text": "Seven minutes, about one Earth-width.", "beat": "payoff"},
             {"text": "Part 2 answers how many Earth-widths you cover in an hour. Guess.", "beat": "loop"}]
    h, fact, ask = rules.description_parts(lines[0]["text"], lines)
    assert ask.startswith("Comment your guess below.") and "Part 2" in ask
    desc = "\n".join([h, fact, "", ask])
    assert rules.description_problems(desc, lines, lines[0]["text"]) == []
