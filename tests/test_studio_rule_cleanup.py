"""Connor's rule clean-up (2026-12-12): the rules that contradicted each other now say one thing."""
import pytest

from studio import narrative, rules, script

REAL_MODE = rules.mode


@pytest.fixture(autouse=True)
def core_rules_on(monkeypatch):
    from studio import config
    monkeypatch.setattr(rules, "mode", REAL_MODE)
    monkeypatch.setattr(config, "general", lambda: {"core_rules": "block"})


def L(text, beat="setup", **more):
    return dict(text=text, beat=beat, **more)


def hard(d, facts=None):
    return narrative.evaluate(d, None, facts)["hard"]


# ---------- 1: the hidden maths stays hidden ----------

def test_a_unit_change_behind_a_said_number_needs_no_saying():
    d = {"hooks": ["How fast is a falling raindrop?"],
         "lines": [L("How fast is a falling raindrop?", "hook"), L("It falls 140 meters every second.", "math"),
                   L("That's 504 kilometers an hour.", "payoff"), L("Over or under 500? Comment your guess.", "loop")],
         "calcs": [{"expr": "140*3.6", "result": 504, "unit": "km/h"}]}
    assert not [h for h in hard(d) if "unexplained" in h]


def test_a_well_known_or_sourced_input_needs_no_saying():
    moon = {"hooks": ["How many Earths fit to the Moon?"],
            "lines": [L("How many Earths fit to the Moon?", "hook"), L("Line them up: about 30 Earths.", "payoff"),
                      L("Did you guess more or less? Comment which.", "loop")],
            "calcs": [{"expr": "384400/12742", "result": 30.17, "unit": "Earths"}]}
    assert not [h for h in hard(moon) if "unexplained" in h]
    brick = {"hooks": ["How much can one LEGO brick hold?"],
             "lines": [L("How much can one LEGO brick hold?", "hook"), L("It held about 432 kilograms.", "payoff"),
                       L("Comment your guess.", "loop")],
             "calcs": [{"expr": "4240/9.81", "result": 432.2, "unit": "kg"}]}
    facts = [{"claim": "One 2x2 brick withstood a force of 4,240 newtons."}]
    assert not [h for h in hard(brick, facts) if "unexplained" in h]


def test_a_constant_in_the_model_needs_no_saying_but_an_example_pick_does():
    model = {"question": "q", "premise": "p", "answer": "a",
             "quantities": [{"name": "g", "means": "gravity", "value": 9.81, "unit": "m/s^2", "from": "standard"},
                            {"name": "h", "means": "bedroom ceiling height (my pick)", "value": 2.5, "unit": "m",
                             "from": "example"}],
             "formula": {"expr": "g*h"}}
    lines = [L("How hard does a dropped phone land?", "hook", uses=[]), L("It lands fast.", "math", uses=["g", "h"])]
    probs = [p for p in narrative.model_check(model, lines) + narrative.storyboard_check(lines, model) if p["hard"]]
    assert not [p for p in probs if "gravity" in p["text"]]
    assert [p for p in probs if "ceiling" in p["text"]]


def test_a_number_said_only_after_the_line_that_needs_it_still_stops():
    d = {"hooks": ["How deep is a 4 second drop?"],
         "lines": [L("How deep is a 4 second drop?", "hook"), L("That's about 78 meters deep.", "math"),
                   L("Gravity adds 9.8 meters a second, every second.", "math"),
                   L("Half of 9.8, times 4 squared, is 78.", "payoff"), L("Count to 4 next time.", "loop")],
         "calcs": [{"expr": "0.5*9.8*4**2", "result": 78.4, "unit": "m"}]}
    assert any("before the viewer has heard 9.8" in h for h in hard(d))


def test_the_writer_is_no_longer_told_to_read_out_the_working():
    assert "Every unit\n   conversion is said" not in script.STORY_FIRST
    assert "derived out loud" not in script.STORY_FIRST
    assert "hidden" in script.STORY_FIRST and "hidden" in narrative.REVIEW_ASK


# ---------- 2 + 3: one order, one peak question ----------

def test_the_payoff_is_the_peak_and_lands_by_the_middle():
    assert "(the line before the last)" not in script.STORY_FIRST
    import inspect
    src = inspect.getsource(script.write)
    assert "RE-HOOK (optional)" in src and "MIND-BLOWN MOMENT" not in src


def test_the_virality_gate_asks_five_questions():
    assert rules.VIRAL == ("stops", "wow", "tight", "one_line", "rewatch")
    v, probs = rules.viral({"stops": True, "wow": True, "tight": True, "one_line": True, "rewatch": True,
                            "scale": False, "comments": False, "question": False})     # an older answer's keys
    assert probs == []
    _, probs = rules.viral({k: True for k in rules.VIRAL} | {"wow": False})
    assert probs and "most shocking TRUE comparison" in probs[0]


# ---------- 4: hooks ----------

def test_the_writer_example_hooks_pass_the_code():
    import inspect
    src = inspect.getsource(script.write)
    assert "A billion tons in one teaspoon... how?" in src
    assert script.hook_checks("A billion tons in one teaspoon... how?") == []
    assert "first 5 words" not in rules.CRITIC_ASK and "first 5 words" not in inspect.getsource(script._judge)


# ---------- 5: one ending rule everywhere ----------

def test_the_ending_rule_is_worded_the_same_everywhere():
    import inspect
    assert rules.CTA_RULE in script.CTA_ENDING
    assert rules.CTA_RULE in rules.CRITIC_ASK
    assert rules.CTA_RULE in rules.ENDING_ASK and "rules.ENDING_ASK" in inspect.getsource(script._judge)
    assert any(rules.CTA_RULE in p for p in rules.cta_problems("What do you think?"))
    assert "under 14 words" not in script.CTA_ENDING
    assert rules.cta_problems("Under 200, or close to a thousand? Comment your guess.") == []


# ---------- 6 + 7: one comparison, no mid-script questions ----------

def test_one_comparison_and_no_question_transitions():
    import inspect
    src = inspect.getsource(script.write)
    assert "every surprising number gets a comparison" not in src
    assert "A transition is a question" not in src
    assert "never a question" in src
