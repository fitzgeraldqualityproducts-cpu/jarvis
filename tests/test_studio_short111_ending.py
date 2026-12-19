"""Held test Short 111 (2026-12-19): all three script versions were binned for their last line, though it was the ending
rule's own example."""
import re

from studio import rules


def test_every_example_in_the_ending_rule_passes_the_code():
    examples = re.findall(r'\("([^"]+)"', rules.CTA_RULE)
    assert len(examples) >= 5 and "How many did you guess? Comment it" in examples
    for e in examples:
        assert rules.cta_problems(e) == [], e
        assert rules.cta_problems(e.rstrip(".?") + ("?" if e.endswith("?") else ".")) == [], e


def test_the_endings_that_were_turned_down_now_pass():
    for t in ("How many did you guess? Comment it.", "Would you have guessed that many? Comment yes or no.",
              "Would you have guessed that small? Comment yes or no.", "Is that more than you expected? Comment yes or no."):
        assert rules.cta_problems(t) == [], t
        assert rules.critic({"critic": {"hook": 8, "pacing": 7, "cta": 7}}, t)[0]["cta"] == 7


def test_soft_and_generic_endings_are_still_turned_down():
    for t in ("What do you think? Comment it.", "Would you rather fly or walk? Comment which.", "Bet you can't guess.",
              "Which one shocked you more?", "Like and subscribe. Comment it.", "It laps Earth. Comment it.",
              "How many did you guess?"):
        assert rules.cta_problems(t), t
