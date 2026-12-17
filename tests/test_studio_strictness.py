"""Strictness "loose", the default since 2026-12-17 (Connor: "loosen the checker guardrails significantly. this
channel should be entertaining too"). Wrong facts and maths still stop a Short; taste and story checks advise."""
import pytest

from studio import config, db, narrative, qa, rules, script, strictness


@pytest.fixture
def loose(monkeypatch):
    config.set_values(strictness="loose")
    monkeypatch.setattr(rules, "mode", lambda: "block")      # conftest switches the core rules off


def test_loose_is_the_default_and_strict_is_one_switch(monkeypatch):
    import importlib
    shipped = importlib.reload(strictness).DEFAULT           # conftest pins the older tests to "strict"
    assert shipped == "loose"
    assert strictness.mode() == "loose" and strictness.loose()      # nothing in the config: loose
    assert (rules.critic_min(), script.original_min()) == (6, 4)
    config.set_values(strictness="strict")
    assert strictness.mode() == "strict" and (rules.critic_min(), script.original_min()) == (8, 5)


def _critic_probs(score):
    _, probs = rules.critic({"critic": {"hook": score, "pacing": score, "cta": score}},
                            "Comment REAL or FAKE.")
    return [p for p in probs if p.startswith("critic: ") and "hook" in p]


def test_critic_needs_6_when_loose(loose):
    assert not _critic_probs(7) and not _critic_probs(6)
    assert _critic_probs(5)
    config.set_values(strictness="strict")
    assert _critic_probs(7)


LINES = ["Why does popcorn explode?",
         "Inside, the kernel turns into a tiny, angry steam bomb.",
         "At 180 C the hull bursts.",
         "Each kernel holds 14% water.",
         "The Sun is a star.",
         "Comment your guess."]


def _soft(claims):
    return script.loose_claims(claims, LINES)


def test_fact_check_fails_only_on_real_contradictions(loose):
    claims = [{"line": 2, "verdict": "unsupported", "note": "playful framing no source states"},    # 0: note
              {"line": 3, "verdict": "wrong", "fact": "F1", "note": "the hull bursts at 175 C"},     # 1: note (<10%)
              {"line": 3, "verdict": "wrong", "fact": "F1", "note": "the hull bursts at 205 C"},     # 2: hard (>10%)
              {"line": 4, "verdict": "unsupported", "note": "no source gives 14%"},                   # 3: hard (made up)
              {"line": 3, "verdict": "wrong", "fact": "F1", "note": "at 180 C the kernel splits, not the hull"},  # 4
              {"line": 5, "verdict": "wrong", "note": "comparison check: off by 10 times"},          # 5: hard
              {"line": 5, "verdict": "unsupported", "note": "common knowledge"}]                     # 6: note
    assert _soft(claims) == {0, 1, 6}


def test_a_supported_number_elsewhere_lets_an_unsupported_line_pass(loose):
    claims = [{"line": 3, "verdict": "supported", "fact": "F1"},
              {"line": 4, "verdict": "unsupported", "note": "no source"}]
    lines = list(LINES)
    lines[3] = "So at 180 C, boom."
    assert script.loose_claims(claims, lines) == {1}


def _story(premise):
    model = {"question": "How fast?", "premise": "a car drives", "answer": "fast",
             "quantities": [{"name": "d", "means": "distance", "value": 100, "unit": "m", "from": "F1"},
                            {"name": "t", "means": "time", "value": 20, "unit": "s", "from": "F1"}],
             "formula": {"expr": "d/t"}, "result": {"value": 5, "unit": "m/s"}}
    lines = [{"text": "A car covers 100 meters in 20 seconds.", "beat": "hook", "facts": ["F1"]},
             {"text": "That's 5 meters every second.", "beat": "payoff", "facts": ["F1"]}]
    return model, lines, {"premise_clear": premise}


def test_story_findings_advise_but_maths_still_stops(loose):
    model, lines, story = _story(3)
    nar = narrative.evaluate({"lines": lines, "model": model}, story)
    assert not nar["hard"] and any("unclear premise" in t for t in nar["loosened"])
    model["result"] = {"value": 50, "unit": "m/s"}
    nar = narrative.evaluate({"lines": lines, "model": model}, story)
    assert any("works out to" in h for h in nar["hard"])
    config.set_values(strictness="strict")
    model["result"] = {"value": 5, "unit": "m/s"}
    assert any("unclear premise" in h for h in narrative.evaluate({"lines": lines, "model": model}, story)["hard"])


def _src(vid, url, tier, verdict="supported"):
    db.insert("INSERT INTO sources(video_id, claim, url, verdict, tier, confidence) VALUES (?,?,?,?,?,?)",
              vid, "line 2", url, verdict, tier, 0.7)


def test_one_supporting_source_of_any_kind_passes(loose):
    _src(1, "https://www.ebsco.com/popcorn", 1)
    _src(1, None, None, "unsupported")
    assert qa.sources_ok(1)[0]
    _src(2, None, None, "unsupported")
    assert not qa.sources_ok(2)[0]
    config.set_values(strictness="strict")
    assert not qa.sources_ok(1)[0]


def test_phone_check_advises_when_loose(loose):
    row = {"structure": '{"lines": [{"text": "Hook"}, {"text": "Middle"}, {"text": "So, yeah."}]}', "hook": "Hook"}
    checks = []
    found = qa.phone_gate(checks, {"phone": {"stops_scroll": False}}, row, 22.0)
    assert found and checks[0]["passed"]
    config.set_values(strictness="strict")
    checks = []
    qa.phone_gate(checks, {"phone": {"stops_scroll": False}}, row, 22.0)
    assert not checks[0]["passed"]


def test_what_loose_lets_through_is_saved_as_a_lesson():
    strictness.remember("script", ["line 2 is unsupported: playful framing"], None, 7)
    r = db.one("SELECT detail, video_id FROM lessons ORDER BY id DESC LIMIT 1")
    assert r["detail"].startswith("advisory (loose): line 2") and r["video_id"] == 7


def test_final_review_fails_only_under_5_when_loose(loose):
    fr = {"ok": False, "score": 6, "problems": [{"issue": "a blurry planet", "severity": "major"}]}
    assert qa.loose_review(fr, 3)["ok"]
    assert not qa.loose_review(dict(fr, score=4))["ok"]
    assert not qa.loose_review(dict(fr, score=None))["ok"]
    config.set_values(strictness="strict")
    assert not qa.loose_review(fr)["ok"]
