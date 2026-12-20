"""Connor's system upgrade (2026-12-20): pictures planned by what each scene teaches, one science word explained
in plain words, each line's job judged before the fact-check, and creative choices set next to real viewer numbers.
None of it adds a Claude call; Short 114's story shape and the loose checker rules are untouched."""
import json

import pytest

from test_studio_analytics import FakeStats, _published, stats  # noqa: F401
from test_studio_foundation import studio_home  # noqa: F401
from test_studio_viewers_titletest import _measured


# ---------- science word + line jobs (script side) ----------

def test_writer_may_name_one_science_word_explained_plainly():
    from studio import script
    r = script.SCIENCE_TERM_RULE
    assert "ONE real science term" in r and "terminal velocity" in r and "plain words first" in r
    assert "never adds a line" in r and "what-if" in r


def test_judge_asks_each_lines_job_in_the_same_call():
    from studio import script
    assert '"jobs"' in script.LINE_JOBS_SHAPE and "term_ok" in script.LINE_JOBS_SHAPE
    assert "the hook and the last line are never \"none\"" in script.LINE_JOBS_ASK


def test_idle_and_repeated_lines_become_rewrite_notes():
    from studio import script
    ed = {"jobs": ["curious", "new", "none", "builds", "payoff", "curious"], "repeats": [4], "reveal_late": True,
          "ending_ties": False, "term": "inertia", "term_ok": False}
    notes = script.retention_notes(ed)
    assert any("line(s) 3, 4 add nothing new" in n for n in notes)
    assert any("reveal lands too late" in n for n in notes)
    assert any("drifts off" in n for n in notes)
    assert any('"inertia"' in n for n in notes)
    good = {"jobs": ["curious", "new", "clarifies", "anticipation", "payoff", "curious"], "repeats": [],
            "reveal_late": False, "ending_ties": True, "term": "terminal velocity", "term_ok": True}
    assert script.retention_notes(good) == []
    assert script.retention_notes({}) == [] and script.line_jobs({"original": 8}) == {}


def test_hook_and_last_line_are_never_idle_and_odd_jobs_are_read_safely():
    from studio import script
    lj = script.line_jobs({"jobs": ["none", "weird", "none", "none"], "repeats": ["x", 1, 3]})
    assert lj["idle"] == [3] and lj["jobs"][1] == "new" and lj["repeats"] == [3]


def test_editor_verdict_keeps_line_jobs_and_idle_lines_weigh_a_draft_down():
    from studio import script
    v = script._editor_verdict({"original": 8, "premise": 8, "gaps": [], "jobs": ["curious", "none", "payoff"],
                                "repeats": [], "term": "", "term_ok": True})
    assert v["jobs"] == ["curious", "none", "payoff"]
    clean = script._editor_verdict({"original": 8, "premise": 8, "gaps": [], "jobs": ["curious", "new", "payoff"]})
    assert script.editor_penalty(v) > script.editor_penalty(clean)


def test_line_job_notes_ride_on_the_rewrite_and_never_cost_a_call_alone(monkeypatch):
    from studio import script
    monkeypatch.setattr(script, "early_problems", lambda d: [])
    monkeypatch.setattr(script, "one_source", lambda d, t: "")
    monkeypatch.setattr(script, "_code_cta", lambda d: d)
    monkeypatch.setattr(script, "judge_early_on", lambda: True)
    monkeypatch.setattr(script, "write", lambda *a, **k: pytest.fail("no rewrite for notes alone"))
    d = {"lines": [{"text": "a"}, {"text": "b"}, {"text": "c"}],
         "editor": {"original": 8, "premise": 8, "gaps": [], "jobs": ["curious", "none", "payoff"]}}
    assert script._pre_fix(d, {"id": 1, "title": "t"}) is d


# ---------- pictures planned by meaning ----------

PALMS = [
    {"type": "headline", "text": "x", "art": "raindrop landing on an open palm, close-up", "idea": "the drop lands",
     "teaches": "a raindrop taps your palm softly"},
    {"type": "headline", "text": "y", "art": "raindrop on a palm, side view", "idea": "the drop lands",
     "teaches": "the raindrop taps the palm softly"},
    {"type": "headline", "text": "z", "art": "a raindrop falling through empty space, drawn", "idea": "falling speed",
     "teaches": "with no air it keeps speeding up"},
    {"type": "number", "value": "20 mph", "art": "a speed readout beside a falling drop", "idea": "falling speed",
     "teaches": "its speed would pass 300 mph"},
    {"type": "headline", "text": "w", "art": "air streaming past a falling drop", "idea": "air resistance",
     "teaches": "air pushes back harder as it speeds up"},
    {"type": "headline", "text": "v", "art": "raindrop landing gently on an open palm", "idea": "the drop lands",
     "teaches": "why it lands gently: speed capped"},
]


def test_a_new_angle_of_the_same_idea_teaches_nothing_new():
    from studio import video
    assert video.same_idea(PALMS) == [1]                 # palm again from the side
    assert 5 not in video.same_idea(PALMS)               # the planned return to the palm, now with the answer


def test_same_idea_counts_for_the_replan_only_with_the_switch(monkeypatch):
    from studio import video
    monkeypatch.setattr(video, "meaning_on", lambda: False)
    plain = video.repeats(PALMS)
    monkeypatch.setattr(video, "meaning_on", lambda: True)
    assert set(video.repeats(PALMS)) >= set(plain) | {1}


def test_diagrams_and_plans_without_ideas_are_left_alone():
    from studio import video
    assert video.same_idea([{"type": "compare", "idea": "x"}, {"type": "compare", "idea": "x"}]) == []
    assert video.same_idea([{"type": "headline", "art": "the moon"}, {"type": "headline", "art": "the moon"}]) == []


def test_meaning_note_is_off_by_default_and_on_for_new_looks(studio_home, monkeypatch):
    from studio import config, video
    # read the switch itself: another test file's --new-looks run may have left video.meaning_on patched on
    assert config.general().get("scene_meaning", False) is not True
    assert '"teaches"' in video.MEANING_NOTE and '"idea"' in video.MEANING_NOTE
    from studio import __main__ as cli
    monkeypatch.setattr(cli, "_style", lambda argv: None)
    for name in ("_picks", "_lively", "_better"):
        monkeypatch.setattr(cli, name, lambda argv: None)
    from studio import art, footage, motionpack
    for mod, attr in ((art, "shots_on"), (video, "type_style"), (footage, "photos_on"), (art, "gen_size"),
                      (art, "photo_real_on"), (art, "model_name"), (art, "object_ref_on"), (art, "cutout_on"),
                      (art, "guide_on"), (video, "count_on"), (video, "meaning_on"), (video, "forces_on")):
        monkeypatch.setattr(mod, attr, getattr(mod, attr))
    monkeypatch.setattr(motionpack, "FORCE", motionpack.FORCE, raising=False)
    cli._new_looks(["--new-looks"])
    assert video.meaning_on() is True


def test_plan_prompt_asks_what_each_scene_teaches(studio_home, monkeypatch):
    from studio import claude, video
    monkeypatch.setattr(video, "meaning_on", lambda: True)
    seen = []

    def ask(prompt, **k):
        seen.append(prompt)
        raise RuntimeError("stop after the prompt")
    monkeypatch.setattr(claude, "ask_json", ask)
    row = {"hook": "Why don't raindrops hurt?", "structure": json.dumps(
        {"lines": [{"text": "Why don't raindrops hurt?", "beat": "hook"}, {"text": "Air slows them.", "beat": "payoff"}]})}
    video.plan(row)
    assert seen and '"teaches"' in seen[0] and "by MEANING" in seen[0]


# ---------- real viewers: traffic sources + creative fingerprints ----------

def test_feed_share_is_read_from_traffic_sources():
    from studio import analytics
    assert analytics.feed_share({"SHORTS": 750, "YT_SEARCH": 250}) == 0.75
    assert analytics.feed_share({}) is None and analytics.feed_share(None) is None


def test_traffic_sources_come_from_their_own_call(monkeypatch):
    from studio import analytics
    monkeypatch.setattr(analytics, "_report", lambda p: {
        "columnHeaders": [{"name": "insightTrafficSourceType"}, {"name": "views"}],
        "rows": [["SHORTS", 90], ["YT_SEARCH", 10]]} if p.get("dimensions") == "insightTrafficSourceType" else {})
    assert analytics._sources({"youtube_id": "y"}, "2026-12-01") == {"SHORTS": 90, "YT_SEARCH": 10}
    monkeypatch.setattr(analytics, "_report", lambda p: {"columnHeaders": [{"name": "views"}], "rows": [[5]]})
    assert analytics._sources({"youtube_id": "y"}, "2026-12-01") is None


def _with_plan(vid, scenes, duration, lines):
    from studio import db
    db.run("UPDATE videos SET duration=?, meta=? WHERE id=?", duration, json.dumps({"scenes": scenes}), vid)
    db.run("UPDATE scripts SET structure=? WHERE video_id=?", json.dumps({"lines": lines}), vid)


def test_fingerprint_reads_only_what_the_studio_saved(studio_home):
    from studio import viewers
    yid, row = _measured(1, "Why don't raindrops hurt?", "P", 0.7, 0.3)
    assert set(viewers.fingerprint(row["video_id"])) >= {"words", "question_hook", "science_term"}
    lines = [{"text": "Why don't raindrops hurt?", "beat": "hook"}, {"text": "Air slows them.", "beat": "setup"},
             {"text": "Scientists call it terminal velocity.", "beat": "payoff"}, {"text": "What else?", "beat": "loop"}]
    _with_plan(row["video_id"], PALMS[:4], 22.5, lines)
    fp = viewers.fingerprint(row["video_id"])
    assert fp["scenes"] == 4 and fp["ideas"] == 2 and fp["seconds"] == 22.5 and fp["science_term"] is True
    assert fp["real_opening"] is False and fp["diagram_payoff"] is False and fp["question_ending"] is True
    assert viewers.fingerprint(999999) == {}


def test_creative_choices_are_compared_only_with_enough_shorts(studio_home):
    from studio import viewers
    idx = dict(_measured(i, "Why?" if i % 2 else "It is 5.", "P", 0.8 if i % 2 else 0.5, None) for i in range(6))
    viewers.learn(idx)
    assert "waiting for 10+ measured Shorts (6 so far)" in viewers.text()
    idx.update(_measured(i, "Why?" if i % 2 else "It is 5.", "P", 0.8 if i % 2 else 0.5, None) for i in range(6, 12))
    viewers.learn(idx)
    found = viewers.db.get(viewers.KEY)["creative"]["found"]
    assert any(f["feature"] == "question_hook" and f["outcome"] == "stayed" and f["yes"] > f["no"] for f in found)
    t = viewers.text()
    assert "a question in the hook: didn't swipe away 80% vs 50%" in t and "not proof" in t
    a = viewers.advice()
    assert "for the rest (6 vs 6 Shorts)" in a and "doesn't prove" in a
