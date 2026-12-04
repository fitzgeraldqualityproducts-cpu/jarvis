"""Judge early (Connor, 2026-12-03): the critic, story, core-rules and "answered" judging happens in the
pick-a-draft call before the paid web fact-check, with one rewrite; the fact-check then only hard-blocks on facts,
originality and the code's own rules (a critic score under the floor still stops it)."""
import json

import pytest

from test_studio_foundation import studio_home  # noqa: F401
from test_studio_better_shorts import _draft  # noqa: F401
from test_studio_script import FakeClaude, fakes  # noqa: F401

HOOK = "Why do rockets throw away 88 percent of themselves?"


@pytest.fixture(autouse=True)
def core_rules_on(monkeypatch):
    from studio import rules
    monkeypatch.setattr(rules, "mode", lambda: "block")      # conftest switches Connor's core rules off for other tests


def _ed(**kw):
    base = {"original": 8, "original_fix": "", "premise": 8, "gaps": [], "hook": 8, "pacing": 8, "cta": 8,
            "answered": 8}
    base.update(kw)
    return base


class LoneDraft(FakeClaude):
    """The writer's three drafts come back as one usable draft; the judge still scores it."""

    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.judge_prompts = []

    def __call__(self, prompt, timeout, web):
        if prompt.startswith("Write a YouTube Short script") and '"drafts"' in prompt:
            return json.dumps({"drafts": [_draft("a kitchen scale", HOOK)]})
        if prompt.startswith("Judge these drafts"):
            assert not web
            self.judge_prompts.append(prompt)
            return json.dumps({"scores": {"A": {"hook": 8, "payoff": 8, "clarity": 8, "momentum": 8, "you": 8,
                                                "original": 8}}, "best": "A", "why": "only one",
                               "editor": {"A": self.editor}})
        return super().__call__(prompt, timeout, web)


def test_on_by_default_and_can_be_switched_off(studio_home):  # noqa: F811
    from studio import config, script
    assert script.judge_early_on() and script.early_bar() == 8
    config.set_values(judge_early=False, early_bar=99)
    assert not script.judge_early_on() and script.early_bar() == script.EARLY_BAR


def test_a_lone_draft_is_scored_with_the_critic_scale_before_the_fact_check(fakes, monkeypatch):  # noqa: F811
    from studio import claude, script, topics
    _, tid = fakes
    fc = LoneDraft(_ed(pacing=6, note="line 5 adds nothing"))
    monkeypatch.setattr(claude, "RUNNER", fc)
    d = script.write(topics.topic(tid))
    assert len(fc.judge_prompts) == 1
    p = fc.judge_prompts[0]
    assert "8 = clean and ready to film" in p and '"pacing"' in p and '"answered"' in p
    assert d["editor"]["pacing"] == 6 and d["editor"]["note"] == "line 5 adds nothing"


def test_early_problems_cover_critic_answered_and_core_rules(studio_home):  # noqa: F811
    from studio import config, script
    d = dict(script._clean(_draft("x", HOOK)), editor=_ed(hook=6, cta=7, answered=3, note="the CTA is vague"))
    probs = script.early_problems(d)
    assert probs[0].startswith("critic: hook 6/10, cta 7/10: the CTA is vague")
    assert any(p.startswith("one question:") for p in probs)
    assert any(p.startswith("rule: ") for p in probs)          # the last line isn't a CTA (code check, free)
    good = dict(d, editor=_ed())
    assert not [p for p in script.early_problems(good) if not p.startswith("rule: ")]
    config.set_values(judge_early=False)
    assert script.early_problems(d) == []


def test_weak_critic_scores_lose_the_pick():
    from studio import script
    assert script.editor_penalty(_ed(pacing=5)) > script.editor_penalty(_ed()) == 0


def test_one_rewrite_before_the_fact_check(fakes, monkeypatch):  # noqa: F811
    from studio import script, topics
    _, tid = fakes
    t = topics.topic(tid)
    weak = dict(script._clean(_draft("x", HOOK)), editor=_ed(pacing=6))
    better = script._clean(_draft("y", "What does a rocket do with 2,290 tonnes?"))
    asked = []

    def fake_write(topic, feedback=None, previous=None, only_originality=False, keep_original=False):
        asked.append((feedback, only_originality, keep_original))
        return dict(better)
    monkeypatch.setattr(script, "write", fake_write)
    out = script._pre_fix(weak, t)
    assert len(asked) == 1 and asked[0][2] is True and not asked[0][1]
    assert any(p.startswith("critic: pacing 6/10") for p in asked[0][0])
    assert out["pre_fix"]["kind"] == "early judge" and out["hooks"] == better["hooks"]
    asked.clear()                                              # a rewrite that breaks a hard rule isn't used
    monkeypatch.setattr(script, "write", lambda *a, **k: asked.append(1) or script._clean(_draft("z", HOOK, 0.5)))
    out = script._pre_fix(weak, t)
    assert asked == [1] and out["lines"] == weak["lines"] and out["pre_fix"]["kind"] == "none"


def _answer(**kw):
    a = {"claims": [{"line": 2, "verdict": "supported", "fact": "F1"}, {"line": 3, "verdict": "supported", "fact": "F2"}],
         "hooks": {"0": {"curiosity": 9, "clarity": 9, "specificity": 9, "honesty": 9, "speed": 9, "strength": 9}},
         "loop": 8, "rehook": 8, "answered": 8, "question": "why", "originality": 8,
         "critic": {"hook": 9, "pacing": 7, "cta": 7, "note": "line 6 is long"}}
    a.update(kw)
    return a


def _rocket_draft():
    from studio import script
    d = script._clean(_draft("x", HOOK))
    d["lines"][-1]["text"] = "Comment 0.77 if this surprised you."
    return d


def test_the_fact_check_only_blocks_on_facts_and_originality(studio_home):  # noqa: F811
    from studio import script
    d = _rocket_draft()
    r = script._judged(d, _answer(answered=2), None)
    assert r["ok"], r["hard_problems"]                          # critic 7 and a weak answer are notes now
    assert any(p.startswith("editor: critic: ") for p in r["problems"])
    assert any(p.startswith("editor: one question") for p in r["problems"])
    r = script._judged(d, _answer(claims=[{"line": 2, "verdict": "wrong", "note": "it's 2,950 t"}]), None)
    assert not r["ok"] and r["hard_problems"][0].startswith("line 2 is wrong")
    r = script._judged(d, _answer(originality=4), None)
    assert not r["ok"] and r["hard_problems"][0].startswith("originality 4/10")
    r = script._judged(d, _answer(critic={"hook": 9, "pacing": 4, "cta": 8}), None)
    assert not r["ok"] and r["hard_problems"][0].startswith("critic: ")   # under the floor still stops it


def test_old_order_still_blocks_on_the_critic_when_switched_off(studio_home):  # noqa: F811
    from studio import config, script
    config.set_values(judge_early=False)
    r = script._judged(_rocket_draft(), _answer(), None)
    assert not r["ok"] and r["hard_problems"][0].startswith("critic: ")


def test_no_polish_rewrite_after_the_check(studio_home):  # noqa: F811
    from studio import script
    rev = {"problems": ["editor: no real re-hook halfway (rehook 4/10); add one short line"]}
    assert script.polish_problems(rev, None) == []


def test_a_failed_story_check_stops_the_script_before_the_render(studio_home, monkeypatch):  # noqa: F811
    """Shorts 51 and 55: the story failed here as a note only, the video was made, and the QA gate then rejected it."""
    from studio import narrative, script
    bad = {"hard": ["narrative: unclear premise (4/10)"], "advice": [], "score": 49}
    monkeypatch.setattr(script, "_narrative_on", lambda: True)
    monkeypatch.setattr(narrative, "evaluate", lambda *a, **k: dict(bad))
    monkeypatch.setattr(narrative, "mode", lambda: "block")
    r = script._judged(_rocket_draft(), _answer(), None)
    assert not r["ok"] and r["hard_problems"] == bad["hard"]
    monkeypatch.setattr(narrative, "mode", lambda: "advise")
    assert script._judged(_rocket_draft(), _answer(), None)["ok"]
