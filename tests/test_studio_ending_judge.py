"""Short 128 (2026-12-22): the writer ends on a plain statement, and the judge marked it 4 for having no call to action."""
from studio import claude, rules, script


def test_the_fact_check_judge_accepts_a_plain_ending():
    assert rules.ENDING_ASK in rules.CRITIC_ASK
    assert "never mark it down for having no call to action" in rules.CRITIC_ASK
    assert "one specific call" not in rules.CRITIC_ASK


def test_the_first_judge_is_asked_the_same(monkeypatch):
    asked = []
    monkeypatch.setattr(rules, "on", lambda: True)
    monkeypatch.setattr(script, "judge_early_on", lambda: True)
    monkeypatch.setattr(script, "editor_on", lambda: True)
    monkeypatch.setattr(claude, "ask_json", lambda p, **k: asked.append(p) or {"pick": "A"})
    drafts = [{"hooks": ["How dim is a planet?"], "lines": [{"text": f"Line {i} of draft {d}."} for i in range(4)]}
              for d in "AB"]
    script.pick_draft({"drafts": drafts}, {"id": 1, "title": "Planets"})
    assert asked and rules.ENDING_ASK in asked[0] and "one clear call to action" not in asked[0]


def test_a_low_ending_is_still_a_problem_and_no_longer_asks_for_a_call_to_action(monkeypatch):
    monkeypatch.setattr(rules, "on", lambda: True)
    _out, probs = rules.critic({"critic": {"hook": 8, "pacing": 8, "cta": 4, "note": "leaves the answer hanging"}},
                               "But Roman's designed to spot that penny.")
    p = next(x for x in probs if x.startswith("critic: "))
    assert "cta 4/10" in p and "fix the last line" in p and "end on a CTA" not in p


def test_banned_asks_still_fail_in_the_code():
    assert rules.cta_problems("Could you have found the penny? Comment YES or NO.")
