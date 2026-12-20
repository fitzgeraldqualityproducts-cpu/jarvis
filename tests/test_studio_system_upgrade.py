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


# ---------- redraw ghosting (Shorts 114 and 115) ----------

def _png(path, colour, size=(64, 112)):
    from PIL import Image
    Image.new("RGB", size, colour).save(path)


def test_a_redrawn_picture_never_uses_the_old_pictures_sharpened_copy(tmp_path, monkeypatch):
    import os
    from studio import art, engines
    raw = tmp_path / "standin_03.png"
    _png(raw, (255, 0, 0))
    _png(art._hd(raw), (255, 0, 0), (256, 448))
    _png(art._depth(raw), (128, 128, 128))
    old = raw.stat().st_mtime - 60
    os.utime(art._hd(raw), (old, old))                      # made from round 1's picture...
    os.utime(art._depth(raw), (old, old))
    _png(raw, (0, 0, 255))                                  # ...then the redraw wrote a new picture under the same name
    assert not art.fresh(art._hd(raw), raw)
    calls = []

    class Heavy:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(engines, "heavy", lambda *a, **k: Heavy())
    monkeypatch.setattr(engines, "models_dir", lambda: tmp_path)
    monkeypatch.setattr(engines, "run", lambda tool, worker, job: calls.append(job) or {"images": []})
    out = art.enhance({2: raw}, sharpen=True, depth=True)
    assert calls and calls[0]["images"][0]["src"] == str(raw)    # it is enhanced again
    assert not art._hd(raw).exists() and not art._depth(raw).exists() and out[2] == {}


def test_prepare_ignores_an_out_of_date_sharpened_copy(tmp_path):
    import os
    from studio import art
    raw, hd = tmp_path / "unrepeat_02.png", tmp_path / "unrepeat_02_hd.png"
    _png(raw, (0, 0, 255))
    _png(hd, (255, 0, 0), (256, 448))
    old = raw.stat().st_mtime - 60
    os.utime(hd, (old, old))
    from studio import video
    img = art.prepare(raw, video.palette(), look="hud", hd=hd)
    r, g, b = (img[0] if isinstance(img, tuple) else img).convert("RGB").resize((1, 1)).getpixel((0, 0))
    assert b > r                                            # the new (blue) picture, no red ghost blended in


def test_a_tied_redo_keeps_the_earlier_cut(studio_home, tmp_path):
    from pathlib import Path
    from studio import db, picfix
    vid = db.insert("INSERT INTO videos(idem_key, state, title) VALUES(?,?,?)", "tie", "rendering", "Tie")
    path = tmp_path / "short.mp4"
    path.write_bytes(b"cut 1")
    best = tmp_path / "best" / "short.mp4"
    best.parent.mkdir()
    best.write_bytes(b"cut 1")
    meta = {"best_cut": {"score": 5.0, "round": 0, "path": str(best), "final_review": {"score": 5.0}},
            "final_review": {"score": 5.0}, "redo_round": 1}
    db.run("UPDATE videos SET path=?, meta=? WHERE id=?", str(path), json.dumps(meta), vid)
    path.write_bytes(b"cut 2")
    assert picfix.restore_best(vid) and path.read_bytes() == b"cut 1"
    meta = json.loads(db.video(vid)["meta"])
    meta["best_cut"]["round"] = 1                           # the best IS the latest cut: nothing to put back
    db.run("UPDATE videos SET meta=? WHERE id=?", json.dumps(meta), vid)
    assert not picfix.restore_best(vid)
    assert Path(path).read_bytes() == b"cut 1"


# ---------- the review hears the hook that was spoken ----------

def test_spoken_lines_use_the_picked_hook():
    from studio import script
    row = {"hook": "How much does one cloud above you weigh?", "structure": json.dumps(
        {"lines": [{"text": "How heavy is the cloud over your house?"}, {"text": "About 1.1 million pounds."}]})}
    assert script.spoken_lines(row) == ["How much does one cloud above you weigh?", "About 1.1 million pounds."]
    assert script.spoken_lines(None) == [] and script.spoken_lines({"hook": "x", "structure": "{}"}) == []


def test_final_review_is_told_the_spoken_hook(studio_home, tmp_path, monkeypatch):
    from studio import claude, db, finalreview
    from clipper import media
    monkeypatch.setattr(finalreview, "mode", lambda: "advise")
    monkeypatch.setattr(media, "probe", lambda p: {"duration": 6.0})
    monkeypatch.setattr(finalreview, "sheet", lambda *a, **k: None)
    seen = []
    monkeypatch.setattr(claude, "ask_json", lambda prompt, **k: seen.append(prompt) or {"score": 7, "problems": []})
    vid = db.insert("INSERT INTO videos(idem_key, state, title, path, meta) VALUES(?,?,?,?,?)", "hk", "rendering", "C",
                    str(tmp_path / "short.mp4"), json.dumps({"render": {"line_starts": [0.0, 3.0, 6.0], "duration": 6.0}}))
    db.insert("INSERT INTO scripts(video_id, version, hook, body, structure, status) VALUES(?,?,?,?,?,?)", vid, 1,
              "How much does one cloud above you weigh?", "b", json.dumps(
                  {"lines": [{"text": "How heavy is the cloud over your house?", "beat": "hook"},
                             {"text": "About 1.1 million pounds.", "beat": "payoff"}]}), "passed")
    finalreview.review(vid)
    assert seen and "How much does one cloud above you weigh?" in seen[0]
    assert "How heavy is the cloud over your house?" not in seen[0]


# ---------- what the voice asks you to picture (Shorts 115/116, Connor's pick) ----------

def test_a_fraction_label_keeps_its_unit():
    from studio import video
    assert video.with_unit("Half", "Each cube holds half a gram of water.") == "Half a gram"
    assert video.with_unit("HALF", "about half a gram") == "HALF A GRAM"
    assert video.with_unit("About four", "about four inches of rain") == "About four inches"
    assert video.with_unit("About four", "about four a day") == "About four"          # no unit after it: left alone
    h = video.huds([{"type": "number", "value": "Half", "unit": "", "label": "water in a cloud"}],
                   ["A cube of cloud holds about half a gram of water."])
    assert h[0]["value"] == "Half a gram"


def test_shape_and_crowd_diagrams_are_offered_only_with_the_switch(studio_home, monkeypatch):
    from studio import claude, video
    seen = []

    def ask(prompt, **k):
        seen.append(prompt)
        raise RuntimeError("stop after the prompt")
    monkeypatch.setattr(claude, "ask_json", ask)
    row = {"hook": "How heavy is a cloud?", "structure": json.dumps(
        {"lines": [{"text": "How heavy is a cloud?", "beat": "hook"}, {"text": "About 100 elephants.", "beat": "payoff"}]})}
    assert video.drawings_on() is False
    video.plan(row)
    assert "- crowd:" not in seen[-1] and "- shape:" not in seen[-1]
    monkeypatch.setattr(video, "drawings_on", lambda: True)
    video.plan(row)
    assert "- crowd:" in seen[-1] and "- shape:" in seen[-1] and "the screen draws it" in seen[-1]


def test_shape_and_crowd_scenes_validate_and_become_answer_cards():
    from studio import edit, video
    crowd = {"type": "crowd", "value": "100", "label": "elephants", "icon": "elephant"}
    cube = {"type": "shape", "shape": "cube", "side": "1 km", "label": "cloud", "value": "1.1 million lb"}
    assert video._valid(crowd) and video._valid(cube)
    assert not video._valid(dict(crowd, value="250")) and not video._valid(dict(cube, shape="pyramid"))
    assert {"crowd", "shape"} <= video.DEMO_TYPES
    ov = edit.overlay(crowd)
    assert ov["kind"] == "crowd" and ov["n"] == 100 and ov["icon"] == "elephant" and ov["h"] == edit.ANSWER_BOX["h"]
    assert edit.overlay(dict(crowd, icon="dragon"))["icon"] == "ball"
    ov = edit.overlay(cube)
    assert ov["kind"] == "shape" and ov["side"] == "1 km" and ov["value"] == "1.1 million lb"
    assert edit.overlay(dict(cube, side="")) is None


def test_screen_rules_keep_only_said_numbers_on_the_new_drawings():
    from studio import rules
    line = "Picture a cube of cloud one kilometer across."
    sc, notes = rules.heard_only(line, {"type": "shape", "shape": "cube", "side": "1 km", "label": "cloud",
                                        "value": "1.1 million lb"}, "")
    assert sc["type"] == "shape" and sc["value"] == "" and notes
    sc, _ = rules.heard_only("That's about 100 elephants.", {"type": "crowd", "value": "100", "label": "elephants"}, "")
    assert sc["type"] == "crowd"
    sc, _ = rules.heard_only("That's a herd of elephants.", {"type": "crowd", "value": "100", "label": "elephants"}, "")
    assert sc["type"] != "crowd"


def test_new_looks_turns_the_drawings_on(studio_home, monkeypatch):
    from studio import __main__ as cli, art, footage, motionpack, video
    for name in ("_picks", "_lively", "_better", "_style"):
        monkeypatch.setattr(cli, name, lambda argv: None)
    for mod, attr in ((art, "shots_on"), (video, "type_style"), (footage, "photos_on"), (art, "gen_size"),
                      (art, "photo_real_on"), (art, "model_name"), (art, "object_ref_on"), (art, "cutout_on"),
                      (art, "guide_on"), (video, "count_on"), (video, "meaning_on"), (video, "forces_on"),
                      (video, "drawings_on")):
        monkeypatch.setattr(mod, attr, getattr(mod, attr))
    monkeypatch.setattr(motionpack, "FORCE", motionpack.FORCE, raising=False)
    cli._new_looks(["--new-looks"])
    assert video.drawings_on() is True
