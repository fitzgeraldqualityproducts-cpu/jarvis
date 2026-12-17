"""The idea finder under strictness "loose" (Connor, 2026-12-17: "loosen the checker guardrails significantly"; the
idea pool ran dry: 0 of 9 ideas kept, dropped for fun 4-5/10, a 2-step answer, or a term like "solstice")."""
import json

from studio import config, db, topics

C = {"_checked": [{"url": "https://a.gov/x", "tier": 3, "http_status": 200},
                  {"url": "https://b.gov/y", "tier": 3, "http_status": 200}]}
BASE = {"relevance": 8, "interest": 8, "curiosity": 8, "value": 8, "novelty": 8, "feasibility": 8, "story": 8,
        "copyright_risk": 0, "originality": 6, "fun": 7, "steps": 1}


def why(**r):
    r = dict(BASE, **r)
    return topics.gate(C, r, 10.0, topics.score_one(r, 10.0)[1])


def test_loose_ideas_need_less_fun_and_may_take_two_steps_and_two_terms():
    config.set_values(strictness="loose")
    assert why(fun=4) == [] and any("fun" in w for w in why(fun=3))
    assert why(steps=2) == [] and any("chain of 3" in w for w in why(steps=3))
    assert why(jargon=["solstice"]) == [] and why(jargon=["white dwarf", "solar mass"]) == []
    assert any("too many terms" in w for w in why(jargon=["parsec", "magnitude", "redshift"]))
    assert why(originality=4) == [] and any("too ordinary" in w for w in why(originality=3))
    assert why(originality=3, fun=8) == []                  # a really fun familiar question ("drive to the Moon")
    assert any("too ordinary" in w for w in why(originality=2, fun=10))


def test_strict_keeps_the_old_bars():
    config.set_values(strictness="strict")
    assert any("fun" in w for w in why(fun=5))
    assert any("chain of 2" in w for w in why(steps=2))
    assert any("too many terms" in w for w in why(jargon=["white dwarf", "solar mass"]))
    assert any("too ordinary" in w for w in why(originality=4))


def test_two_step_ideas_stay_in_the_loose_pool():
    config.set_values(strictness="loose")
    now = 1.8e9
    for title, steps in (("Two-step idea", 2), ("Three-step idea", 3)):
        db.insert("INSERT INTO topics(title, fingerprint, status, score, scores, discovered, updated) VALUES(?,?,?,?,?,?,?)",
                  title, title, "idea", 70, json.dumps({"steps": steps}), now, now)
    got = {t["title"] for t in topics.pool(now)}
    assert "Two-step idea" in got and "Three-step idea" not in got
