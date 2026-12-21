"""Connor's viral Shorts directive (2026-12-04): hook shapes, four CTA types, the virality gate inside calls that
already happen, the new length and timing, and the viral mechanism in the output pack."""
import pytest

from studio import rules as _rules

REAL_MODE = _rules.mode                     # captured before conftest switches the rules off for other tests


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


def test_length_fits_the_time_limits():
    from studio import rules
    lo, hi = rules.WORDS
    # Connor's choice (fourth directive, 2026-12-10): 55-65 words with a 27 s maximum. At the measured pace with the
    # length fit's speed-up (narration.fit_length, up to 5%) plus the shortest end card, the top end fits 27 s
    from studio import narration
    assert hi / (rules.PACE * narration.FIT_SPEEDUP_MAX) + rules.END_CARD[0] <= rules.SECONDS[1]
    assert lo / rules.PACE + rules.END_CARD[0] <= rules.TARGET[1]
    # ninth directive (2026-12-10): 52-57 words, 25 s maximum, 24 s ideal
    assert rules.SECONDS == (18.0, 25.0) and rules.TARGET == (18.0, 24.0) and rules.INTERRUPT == (8.0, 14.0)
    assert rules.NUMBER_HOLD == (2.0, 2.5)


def test_hook_shapes_and_pure_statements_are_banned():
    from studio import rules, script
    assert rules.hook_shape("The Moon is drifting away. How fast?") == "shock"
    assert rules.hook_shape("Could you outrun a raindrop?") == "challenge"
    assert rules.hook_shape("A billion tons in one teaspoon.") == "number"
    assert rules.hook_shape("Neutron stars are very dense.") is None
    assert script.hook_checks("Neutron stars are very dense.")                    # (no number or question)
    assert any("pure statement" in p for p in script.hook_checks("This is why skies glow."))
    assert script.hook_checks("Could you outrun a raindrop?") == []
    assert any("bare number statement" in p for p in script.hook_checks("A billion tons per teaspoon."))  # 2026-12-10
    assert script.hook_checks("A billion tons per teaspoon... how?") == []
    assert any("starts too late" in p for p in rules.hook_shape_problems("The big round Sun is how hot?"))


def test_four_cta_types_only():
    from studio import rules
    assert rules.cta_type("Over or under 1,000? Comment your guess.") == "overunder"
    assert rules.cta_type("Would you rather have 15 days of sun or 15 days of night?") == "binary"
    assert rules.cta_type("Part 2 works out the lunar poles.") == "series"
    assert rules.cta_type("Comment 14.8 if this surprised you.") == "comment"
    assert rules.cta_type("What would you do?") is None                       # a soft, open question is banned
    assert rules.cta_problems("Over or under 1,000? Comment your guess.") == []
    assert any("must be an ending or a CTA" in p for p in rules.cta_problems("What do you think?"))   # upgrade 4 wording
    assert rules.cta_problems("Would you rather have 15 days of sun or 15 days of night?")   # out since 2026-12-10


def test_virality_gate_answers():
    from studio import rules
    v, probs = rules.viral({"stops": True, "wow": "no", "comments": True, "one_line": True, "rewatch": False,
                            "idea": "The Sun could hold 1.3 million Earths.", "wow_line": 4, "mechanism": "scale"})
    assert v["wow"] is False and v["rewatch"] is False and v["wow_line"] == 4 and v["idea"].startswith("The Sun")
    assert len(probs) == 1 and probs[0].startswith("critic: virality gate failed") and "holy shit" in probs[0]
    assert rules.viral(None) == ({}, [])
    assert rules.viral({k: True for k in rules.VIRAL})[1] == []


def test_gate_rides_in_the_existing_calls():
    from studio import rules
    assert "VIRALITY GATE" in rules.CRITIC_ASK and '"viral"' in rules.CRITIC_SHAPE
    src = open(__import__("studio.script", fromlist=["x"]).__file__).read()
    assert "rules.VIRAL_ASK" in src and "rules.VIRAL_SHAPE" in src        # the pick-a-draft call asks it too


def test_critic_reports_the_gate_and_softens_it_after_the_rewrite():
    from studio import rules
    ans = {"critic": {"hook": 9, "pacing": 8, "cta": 9}, "viral": {"stops": True, "wow": False}}
    crit, probs = rules.critic(ans, "Comment 14.8 if this surprised you.")
    assert crit["viral"]["wow"] is False and any(p.startswith("critic: virality gate") for p in probs)
    soft = rules.critic_soften(crit, probs, 1)
    assert all(p.startswith("editor: ") for p in soft)
    # the gate kept in the saved critic is read again when the critic is re-scored
    again = rules.critic({"critic": dict(crit)}, "Comment 14.8 if this surprised you.")[1]
    assert any("virality gate" in p for p in again)
    # a score under the floor still blocks after the rewrite; the gate's "no" becomes a note
    crit2, probs2 = rules.critic({"critic": {"hook": 4, "pacing": 8, "cta": 9}, "viral": {"wow": False}},
                                 "Comment 14.8 if this surprised you.")
    soft2 = rules.critic_soften(crit2, probs2, 1)
    assert any(p.startswith("critic: hook") for p in soft2) and any(p.startswith("editor: critic: virality") for p in soft2)


def test_judge_early_sends_a_failed_gate_back_for_its_rewrite():
    from studio import script
    v = script._editor_verdict({"original": 7, "premise": 8, "gaps": [], "hook": 9, "pacing": 9, "cta": 9,
                                "answered": 9, "viral": {"stops": True, "wow": False, "comments": True,
                                                         "one_line": True, "rewatch": True}})
    assert v["viral"]["wow"] is False
    draft = {"editor": v, "hooks": ["Could you outrun a raindrop?"],
             "lines": [{"text": "Could you outrun a raindrop?", "beat": "hook"},
                       {"text": "A raindrop falls at 9 m/s.", "beat": "setup"},
                       {"text": "That's 32 km an hour.", "beat": "math"},
                       {"text": "Faster than most people sprint.", "beat": "payoff"},
                       {"text": "Over or under 30 km an hour? Comment your guess.", "beat": "loop"}]}
    probs = script.early_problems(draft)
    assert any("virality gate" in p for p in probs)
    assert script.editor_penalty(v) > script.editor_penalty(dict(v, viral={}))


def test_pack_names_the_viral_mechanism():
    from studio import pack
    lines = [{"text": "Could you outrun a raindrop?", "beat": "hook"},
             {"text": "That's 32 km an hour.", "beat": "payoff"},
             {"text": "Over or under 30? Comment your guess.", "beat": "loop"}]
    checks = {"critic": {"viral": {"stops": True, "wow": True, "idea": "Rain falls faster than you run.",
                                   "mechanism": "a challenge the viewer answers in the comments"}}}
    m = pack.mechanism(checks, lines)
    assert m["hook_shape"] == "direct challenge question" and m["wow_line"] == 2 and m["cta_type"].startswith('"over')
    assert m["gate"] == {"stops": True, "wow": True}
    md = pack.markdown({"video": 1, "title": "t", "script": {"words": 20, "estimated_seconds": 8, "lines": []},
                        "shots": [], "titles": {"recommended": "t", "alternates": []},
                        "thumbnail": {"question": "q", "big_number": None, "look": "x"}, "description": "",
                        "notes": [], "viral": m})
    assert "## Viral mechanism" in md and "Holy-shit moment (line 2)" in md and "Why it should spread" in md
