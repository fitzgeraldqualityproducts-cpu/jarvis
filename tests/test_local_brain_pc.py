"""More Shorts work on the PC (Connor, 2026-12-11): a bigger local model for drafts, word-count fits and stiff-line
fixes, all switched off until Connor OKs the offline test, and the offline test itself (saves nothing)."""
import json

from test_local_brain import GOOD_LOCAL, _drafts_mode, ollama  # noqa: F401
from test_studio_foundation import studio_home  # noqa: F401
from test_studio_script import BODY, fakes  # noqa: F401


def test_drafts_and_line_fixes_are_off_until_connor_oks(ollama, studio_home):  # noqa: F811
    import local_brain
    from studio import script
    ollama.models = ["qwen2.5:3b", "qwen2.5:7b"]
    local_brain._state["checked"] = 0
    assert script._local_draft_turn() is False
    assert local_brain.ready("studio_rewrites") == (False, "turned off")
    d = {"hooks": ["Why?"], "lines": [{"text": "Hook?"}, {"text": "Is it dead by morning?"}, {"text": "Comment."}]}
    assert script.local_polish(d) == (d, [])
    assert not ollama.chats


def test_drafts_need_the_bigger_model(ollama, studio_home):  # noqa: F811
    import local_brain
    from studio import script
    _drafts_mode(ollama, "on")
    ollama.models = ["qwen2.5:3b"]                       # only the small one: it wrote 0 usable drafts in 4 tries
    local_brain._state["checked"] = 0
    ok, why = local_brain.ready("studio_drafts")
    assert not ok and "qwen2.5:7b" in why
    assert script._local_draft_turn() is False
    assert local_brain.model_for("studio_length") == "qwen2.5:3b"   # word-count fits still use the small one


def test_word_count_fit_uses_the_bigger_model_once_downloaded(ollama, studio_home, fakes):  # noqa: F811
    from studio import script
    from test_local_brain import _long_draft
    fc, _ = fakes
    _drafts_mode(ollama, "off")
    d = _long_draft()
    n = len(script.text_of(d, d["hooks"][0]).split())
    ollama.replies.append(json.dumps({"hooks": d["hooks"], "lines": BODY[:7] + ["Weight.", "Fuel.", "Speed."]}))
    assert script._fit_length(d, n) and fc.fits == 0
    assert ollama.chats[-1]["model"] == "qwen2.5:7b"


def test_a_new_local_model_gets_a_fresh_trial(ollama, studio_home):  # noqa: F811
    from studio import db, script
    _drafts_mode(ollama, "trial")
    db.put(script.TRIAL_KEY, {"local": {"n": 0, "passed": 0, "reviews": 0}, "claude": {"n": 64, "passed": 27, "reviews": 161},
                              "invalid": 4, "tried": 4})
    d = script._trial()
    assert d["model"] == "qwen2.5:7b" and d["tried"] == 0 and d["claude"]["n"] == 64
    db.put(script.TRIAL_KEY, dict(d, tried=3, invalid=1))
    assert script._trial()["tried"] == 3                 # same model: the trial goes on


def test_local_drafts_are_judged_by_claude_like_its_own(ollama, studio_home, fakes, monkeypatch):  # noqa: F811
    from studio import script, topics
    fc, tid = fakes
    _drafts_mode(ollama, "on")
    draft = dict(GOOD_LOCAL, lines=GOOD_LOCAL["lines"] + [{"text": t, "facts": ["F1"], "visual": "diagram"} for t in BODY[4:7]] * 3)
    ollama.replies += [json.dumps(draft), "not json", json.dumps(draft)]
    picked = []
    monkeypatch.setattr(script, "pick_draft", lambda raw, topic: picked.append(len(raw["drafts"])) or dict(raw["drafts"][0]))
    out = script._local_draft("prompt", script._facts(topics.topic(tid)), topics.topic(tid), 3)
    assert picked == [2] and out["by"] == "local" and fc.writes == 0
    assert len(ollama.chats) == 3 and all(c["model"] == "qwen2.5:7b" for c in ollama.chats)


def test_stiff_line_is_reworded_locally_keeping_numbers(ollama, studio_home):  # noqa: F811
    from studio import script
    _drafts_mode(ollama, "off", studio_rewrites="on")
    d = {"hooks": ["How long would the drive take?"],
         "lines": [{"text": "How long would the drive take?", "beat": "hook"},
                   {"text": "The belt is 140 million miles wide.", "beat": "setup"},
                   {"text": "Is it far for your car?", "beat": "rehook"},
                   {"text": "At 60 miles an hour that's 266 years of driving.", "beat": "payoff"},
                   {"text": "Comment your guess: over or under 300 years?", "beat": "loop"}]}
    assert set(script.polish_targets(d)) == {2}
    ollama.replies.append(json.dumps({"lines": [{"line": 3, "text": "That's a long way for your little car."}]}))
    out, fixed = script.local_polish(d)
    assert fixed == [3] and out["lines"][2]["text"] == "That's a long way for your little car."
    assert out["lines"][1] == d["lines"][1]
    ollama.replies.append(json.dumps({"lines": [{"line": 3, "text": "Your car needs 300 years, really far."}]}))
    assert script.local_polish(d) == (d, [])            # a new number: kept as it was


def test_offline_test_saves_nothing(ollama, studio_home, fakes, monkeypatch):  # noqa: F811
    from studio import db, home, jobs, localtest, script, topics
    fc, tid = fakes
    vid = jobs.create(tid, title="x")
    script.draft_step(topics.topic(tid), vid)            # Claude's own first draft (the fake writer)
    before = (db.one("SELECT COUNT(*) n FROM scripts")["n"], db.get(script.TRIAL_KEY))
    draft = dict(GOOD_LOCAL, lines=GOOD_LOCAL["lines"] + [{"text": t, "facts": ["F1"], "visual": "diagram"} for t in BODY[4:7]] * 3)
    _drafts_mode(ollama, "off")                          # the test switches drafts on for itself, this run only
    ollama.replies += [json.dumps(draft)]
    res = localtest.run(parts=("drafts",), n=1, drafts=1, say=lambda *a: None)
    row = res["drafts"][0]
    assert row["video"] == vid and row["local"][0]["usable"] and row["claude"]["words"] > 0
    asks = [c for c in ollama.chats if c["model"] == "qwen2.5:7b"]
    assert "Write a YouTube Short script" in asks[0]["messages"][1]["content"]   # the writer's own request
    assert (db.one("SELECT COUNT(*) n FROM scripts")["n"], db.get(script.TRIAL_KEY)) == before
    assert fc.writes == 1 and fc.reviews == 0            # no Claude call without --judge
    assert list((home() / "reports").glob("localtest-*.md"))
    assert any("usable drafts out of 1" in s for s in localtest.summary(res))


def test_offline_test_judges_both_side_by_side(ollama, studio_home, fakes, monkeypatch):  # noqa: F811
    from studio import jobs, localtest, script, topics
    fc, tid = fakes
    vid = jobs.create(tid, title="x")
    script.draft_step(topics.topic(tid), vid)
    draft = dict(GOOD_LOCAL, lines=GOOD_LOCAL["lines"] + [{"text": t, "facts": ["F1"], "visual": "diagram"} for t in BODY[4:7]] * 3)
    _drafts_mode(ollama, "off")
    ollama.replies += [json.dumps(draft)] * 4            # drafts, and the word-count fits in between
    seen = []

    def judge(pool, topic):
        seen.append([len(d["lines"]) for _, d in pool])
        return ({0: {"hook": 8, "payoff": 8}, 1: {"hook": 6, "payoff": 6}, 2: {"hook": 9, "payoff": 9}}, "why", {}, {})
    monkeypatch.setattr(script, "_judge", judge)
    res = localtest.run(parts=("drafts",), n=1, drafts=2, judge=True, say=lambda *a: None)
    assert len(seen) == 1 and len(seen[0]) == 3          # Claude's draft and both local ones, in one call
    row = res["drafts"][0]
    assert row["claude"]["judge"]["score"] is not None and all(x["judge"]["score"] is not None for x in row["local"])
    assert any("matched or beat Claude on" in s for s in localtest.summary(res))
