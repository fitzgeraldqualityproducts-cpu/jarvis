"""Connor's originality plan (2026-11-26): ideas whose answer is already a famous explainer are screened before
writing, the writer gets one originality-only rewrite with the checker's own idea before the repeat stop, and an
originality 5 that is otherwise excellent may pass, held for Connor's review and never sent out by itself.
2026-12-08 ("yes a thumbs up would work. require less originality?"): 5 is the bar now, and any script that runs
out of rewrites only a point or two short waits for Connor's thumbs up instead of being thrown away."""
import json
import time

import pytest

from test_studio_foundation import studio_home  # noqa: F401
from test_studio_script import fakes, FakeClaude  # noqa: F401


def _rating(**kw):
    r = {"relevance": 8, "interest": 8, "curiosity": 8, "value": 8, "novelty": 7, "story": 8, "feasibility": 8,
         "originality": 7, "copyright_risk": 0, "avoid": False, "note": ""}
    r.update(kw)
    return r


def test_a_famous_explainer_needs_a_twist_of_our_own():
    from studio import topics
    c = {"title": "How long to walk around the Moon?", "angle": "circumference over walking speed",
         "_checked": [{"http_status": 200, "url": "https://nasa.gov/a"}, {"http_status": 200, "url": "https://space.com/b"}]}
    plain = _rating()
    _, f = topics.score_one(plain, 8)
    assert not any("famous" in w for w in topics.gate(c, plain, 8, f))
    famous = _rating(famous="Space.com: how long to walk around the Moon", twist="")
    assert any("famous explainer" in w for w in topics.gate(c, famous, 8, f))
    twisted = _rating(famous="Space.com: how long to walk around the Moon",
                      twist="in school days of your own commute walk")
    assert not any("famous" in w for w in topics.gate(c, twisted, 8, f))
    angle = topics.with_twist(c["angle"], *topics.famous_of(twisted))
    assert angle.startswith("in school days") and "don't retell Space.com" in angle
    assert topics.famous_of({"famous": "none", "twist": "x"}) == ("", "")


def test_rating_and_writing_ask_about_famous_explainers(fakes, monkeypatch):  # noqa: F811
    from studio import claude, script, topics
    fc, tid = fakes
    seen = []
    real = claude.RUNNER
    monkeypatch.setattr(claude, "RUNNER", lambda p, timeout, web: (seen.append(p), real(p, timeout, web))[1])
    script.write(topics.topic(tid))
    assert "famous explainer" in seen[0]
    monkeypatch.setattr(claude, "RUNNER", lambda p, timeout, web: (seen.append(p), "{}")[1])
    topics.rate([{"title": "x", "angle": "y", "facts": []}])
    assert '"famous"' in seen[-1] and '"twist"' in seen[-1]


def test_one_originality_only_rewrite_before_the_repeat_stop(fakes, monkeypatch):  # noqa: F811
    from studio import claude, db, jobs, script, topics
    fc, tid = fakes
    fc.orig, fc.orig_on = 4, {3: 8}        # v1 and v2 read like the standard explainer; the extra rewrite is our own
    prompts = []
    real = claude.RUNNER
    monkeypatch.setattr(claude, "RUNNER", lambda p, timeout, web: (prompts.append(p), real(p, timeout, web))[1])
    vid = jobs.create(tid)
    row = script.make(topics.topic(tid), vid, progress=lambda s: None)
    assert row["status"] == "passed" and fc.reviews == 3
    only = [p for p in prompts if "ONLY about originality" in p]
    assert len(only) == 1 and "hiker dropping empty water bottles" in only[0]
    st = [json.loads(r["structure"]) for r in db.q("SELECT structure FROM scripts WHERE video_id=?", vid)]
    assert sum(1 for s in st if s.get("originality_fix")) == 1


def test_the_extra_rewrite_is_given_once(fakes, monkeypatch):  # noqa: F811
    from studio import jobs, script, topics
    fc, tid = fakes
    fc.orig = 4
    monkeypatch.setattr(script, "review_hold_on", lambda: False)
    vid = jobs.create(tid)
    with pytest.raises(script.ScriptRejected, match="same problem came back"):
        script.make(topics.topic(tid), vid, progress=lambda s: None)
    assert fc.reviews == 3                 # draft, normal rewrite, the one originality rewrite; then it moves on


def test_a_five_passes_now(fakes):  # noqa: F811
    from studio import script, topics
    fc, tid = fakes
    fc.orig = 5
    rev = script.review(script.write(topics.topic(tid)), topics.topic(tid))
    assert rev["ok"] and not any(p.startswith("originality") for p in rev["problems"])


def test_no_extra_rewrite_when_something_else_is_wrong_too():
    from studio import script
    assert not script._originality_due(None, ["originality 4/10: needs its own explanation",
                                              "no worked calculation, but this channel always shows the math"])


CRIT_OK = {"hook": 5, "pacing": 7, "cta": 7}
CRIT = "critic: hook 5/10, pacing 7/10, cta 7/10 (every score must be 8+): L1 is generic"
LISTEN = "narrative: hard to follow in one listen (7/10): say the test aloud (fix: one new idea per line)"
GAP = "narrative: line 5 leans on something never established (why divide): x (fix: make every line follow)"


def test_story_misses_are_never_held_by_default():
    from studio import script
    # ChatGPT directive 2, fix 6: a broken story is never a near miss (video 87 was held with these two)
    assert not script.near_misses([LISTEN], {})
    assert not script.near_misses([GAP], {})
    assert not script.near_misses([CRIT, "originality 4/10: x", LISTEN, GAP], CRIT_OK)
    assert script.near_misses([CRIT, "originality 4/10: x"], CRIT_OK)     # style misses still wait for a thumbs up


def test_only_a_point_or_two_short_is_a_near_miss(monkeypatch):
    from studio import script
    monkeypatch.setattr(script, "_hold_story_misses", lambda: True)      # the old rule, behind its switch
    assert script.near_misses([CRIT, "originality 4/10: x", LISTEN, GAP], CRIT_OK)     # the LEGO tower, test 70
    assert script.near_misses([LISTEN.replace("7/10", "6/10")], {})
    assert not script.near_misses([], {})                                              # nothing wrong: not held
    assert not script.near_misses([CRIT], dict(CRIT_OK, hook=4))                       # the critic misses by more
    assert not script.near_misses(["originality 3/10: x"], {})
    assert not script.near_misses([LISTEN.replace("7/10", "5/10")], {})
    assert not script.near_misses([GAP, GAP.replace("line 5", "line 6")], {})          # two lines leaning on nothing
    assert not script.near_misses(["critic: virality gate: no"], CRIT_OK)
    for other in ["line 2 is unsupported: x", "line 3: the maths is wrong", "no hook passes the rules: x",
                  "narrative: unexplained number: line 8 says 504", "too close to the script of video 3 (70%)"]:
        assert not script.near_misses([LISTEN, other], {})                             # facts, maths and rules never


def _video(n=[0]):
    from studio import db
    n[0] += 1
    return db.insert("INSERT INTO videos(idem_key, state, title, created, updated) VALUES(?,?,?,?,?)",
                     f"held-{n[0]}-{time.time()}", "ready", f"Short {n[0]}", time.time(), time.time())


def _fail_rows(vid, hards, crit=None):
    from studio import db
    for i, hard in enumerate(hards, 1):
        nar = {"hard": [h for h in hard if h.startswith("narrative: ")], "advice": [], "score": 49}
        db.insert("INSERT INTO scripts(video_id, version, hooks, hook, body, structure, checks, status, created) "
                  "VALUES(?,?,?,?,?,?,?,?,?)", vid, i, "[]", "h", "b", json.dumps({"lines": [{"text": "h"}]}),
                  json.dumps({"ok": False, "hard_problems": hard, "problems": hard, "critic": crit or CRIT_OK,
                              "originality": 5, "narrative": nar, "claims": []}), "failed", time.time())


def test_the_best_near_miss_waits_for_a_thumbs_up(fakes, monkeypatch):  # noqa: F811
    from studio import db, jobs, qa, script, topics
    fc, tid = fakes
    monkeypatch.setattr(script, "_hold_story_misses", lambda: True)
    vid = jobs.create(tid)
    _fail_rows(vid, [[LISTEN, GAP], [CRIT, LISTEN, GAP, GAP.replace("line 5", "line 6")], [CRIT, LISTEN, GAP]])
    row = script.hold_near_miss(topics.topic(tid), vid)
    assert row and row["version"] == 1 and row["status"] == "passed"     # the version with the fewest misses
    ck = json.loads(row["checks"])
    assert ck["ok"] and not ck["hard_problems"] and not ck["narrative"]["hard"]   # so the finished video passes QA
    assert ck["originality_hold"]["items"] == [LISTEN, GAP]
    assert "hard to follow in one listen (7/10)" in ck["originality_hold"]["why"]
    assert all(p.startswith("editor: held for Connor's review: ") for p in ck["problems"])
    assert script.latest(vid, "passed")["id"] == row["id"]
    assert "held for Connor's review: hard to follow" in script.held_for_review(vid)
    news = db.q("SELECT msg FROM notices WHERE key=?", f"held_{vid}")
    assert news and "thumbs up" in news[0]["msg"]


def test_a_real_problem_is_still_thrown_away(fakes):  # noqa: F811
    from studio import jobs, script, topics
    fc, tid = fakes
    vid = jobs.create(tid)
    _fail_rows(vid, [[LISTEN, "line 2 is unsupported: x"], ["originality 3/10: x"]])
    assert script.hold_near_miss(topics.topic(tid), vid) is None


def test_no_more_than_three_wait_at_once(fakes, monkeypatch):  # noqa: F811
    from studio import jobs, script, topics
    fc, tid = fakes
    monkeypatch.setattr(script, "_hold_story_misses", lambda: True)
    vids = [_video() for _ in range(5)]
    for v in vids:
        _fail_rows(v, [[LISTEN]])
    held = [script.hold_near_miss(topics.topic(tid), v) for v in vids]
    assert [bool(h) for h in held] == [True, True, True, False, False]
    monkeypatch.setattr(script, "review_hold_on", lambda: False)
    script.approve(vids[0])
    assert script.hold_near_miss(topics.topic(tid), vids[3]) is None     # switched off


def test_make_holds_a_near_miss_instead_of_giving_up(fakes):  # noqa: F811
    from studio import jobs, script, topics
    fc, tid = fakes
    fc.orig = 4                            # every version a point under the bar, even after the originality rewrite
    vid = jobs.create(tid)
    row = script.make(topics.topic(tid), vid, progress=lambda s: None)
    assert row["status"] == "passed" and script.held_for_review(vid)
    assert json.loads(row["checks"])["originality_hold"]["items"][0].startswith("originality 4/10")


def _held_video(tid):
    from studio import db
    vid = _video()
    db.insert("INSERT INTO scripts(video_id, version, hooks, hook, body, structure, checks, status, created) "
              "VALUES(?,?,?,?,?,?,?,?,?)", vid, 1, "[]", "h", "b", "{}",
              json.dumps({"ok": True, "originality_hold": {"originality": 5, "story": 86, "why": "x"}}), "passed",
              time.time())
    db.set_video(vid, state="ready")
    return vid


def test_a_held_short_never_goes_out_until_connor_approves(fakes, capsys):  # noqa: F811
    from studio import __main__ as cli, autopilot, db, jobs, pipeline, script
    fc, tid = fakes
    vid = _held_video(tid)
    assert "held for Connor's review" in script.held_for_review(vid)
    assert script.held_videos() == [(vid, script.held_for_review(vid))]
    with pytest.raises(jobs.Wait, match="held for Connor's review"):
        pipeline.ready(db.video(vid), None)
    assert autopilot._ready_count() == 0               # it doesn't stop the line making the next Short
    cli._approve(["approve"])
    assert f"video {vid}" in capsys.readouterr().out
    cli._approve(["approve", "--video", str(vid)])
    assert script.held_for_review(vid) is None and autopilot._ready_count() == 1
    assert not script.approve(vid)                     # nothing left to approve


def _held_command(said):
    """Just the thumbs-up command from jarvis.py (importing the whole app needs config.json and audio)."""
    import ast
    import re
    import types
    from pathlib import Path
    src = (Path(__file__).resolve().parent.parent / "jarvis.py").read_text(encoding="utf-8")
    keep = [n for n in ast.parse(src).body
            if isinstance(n, ast.FunctionDef) and n.name == "studio_held_command"
            or isinstance(n, ast.Assign) and any(getattr(t, "id", "") in ("HELD_APPROVE", "HELD_LIST") for t in n.targets)]
    ns = {"re": re, "voice": types.SimpleNamespace(say=lambda s, *a, **k: said.append(s))}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "jarvis.py", "exec"), ns)
    return types.SimpleNamespace(studio_held_command=ns["studio_held_command"])


def test_jarvis_gives_the_thumbs_up(fakes):  # noqa: F811
    from studio import script
    fc, tid = fakes
    said = []
    jarvis = _held_command(said)
    assert not jarvis.studio_held_command("show me the youtube dashboard")
    assert not jarvis.studio_held_command("i held the door for my short friend")
    assert jarvis.studio_held_command("approve the held short") and "No Shorts are waiting" in said[-1]
    a, b = _held_video(tid), _held_video(tid)
    assert jarvis.studio_held_command("which shorts are held") and "2 Shorts are waiting" in said[-1]
    assert script.held_videos()                        # listing approves nothing
    assert jarvis.studio_held_command("thumbs up the held short") and "1 more is still waiting" in said[-1]
    assert not script.held_for_review(a) and script.held_for_review(b)
    assert jarvis.studio_held_command("approve all the held shorts") and not script.held_videos()


def test_a_fix_rewrite_keeps_an_image_that_passed_originality(fakes, monkeypatch):  # noqa: F811
    from studio import claude, jobs, script, topics
    fc, tid = fakes
    fc.bad_reviews = 1                     # v1 has a wrong line (originality 8 is fine), v2 passes
    fc.flag = {1: [(3, "unsupported"), (5, "wrong")]}   # more than a near-miss, so it is a full rewrite
    prompts = []
    real = claude.RUNNER
    monkeypatch.setattr(claude, "RUNNER", lambda p, timeout, web: (prompts.append(p), real(p, timeout, web))[1])
    monkeypatch.setattr(script, "_fix_lines", lambda *a, **k: None)
    vid = jobs.create(tid)
    row = script.make(topics.topic(tid), vid, progress=lambda s: None)
    assert row["status"] == "passed"
    rewrites = [p for p in prompts if p.startswith("Write a YouTube Short script") and "failed review" in p]
    assert rewrites and all("PASSED the originality check" in p for p in rewrites)


def test_an_unoriginal_draft_is_not_told_to_keep_its_image(fakes, monkeypatch):  # noqa: F811
    from studio import claude, script, topics
    fc, tid = fakes
    seen = []
    real = claude.RUNNER
    monkeypatch.setattr(claude, "RUNNER", lambda p, timeout, web: (seen.append(p), real(p, timeout, web))[1])
    script.write(topics.topic(tid), ["originality 5/10: needs its own explanation (use a hiker)"], {"lines": []},
                 keep_original=True)
    assert "PASSED the originality check" not in seen[-1]


def test_an_idea_needing_several_new_terms_is_dropped_before_writing():
    from studio import topics
    c = {"title": "Check a supernova's distance by hand", "angle": "distance modulus",
         "_checked": [{"http_status": 200, "url": "https://nasa.gov/a"}, {"http_status": 200, "url": "https://esa.int/b"}]}
    heavy = _rating(jargon=["absolute magnitude", "parsec", "distance modulus (log formula)"])
    _, f = topics.score_one(heavy, 8)
    assert any("terms a viewer hasn't heard" in w and "parsec" in w for w in topics.gate(c, heavy, 8, f))
    one = _rating(jargon=["escape velocity"])
    assert not any("terms" in w for w in topics.gate(c, one, 8, f))
    assert topics.jargon_of({"jargon": "parsec; magnitude"}) == ["parsec", "magnitude"]
    assert topics.jargon_of({"jargon": ["none"]}) == [] and topics.jargon_of({}) == []


def test_rating_asks_for_newcomer_terms(fakes, monkeypatch):  # noqa: F811
    from studio import claude, topics
    seen = []
    monkeypatch.setattr(claude, "RUNNER", lambda p, timeout, web: (seen.append(p), "{}")[1])
    topics.rate([{"title": "x", "angle": "y", "facts": []}])
    assert '"jargon"' in seen[-1] and "NEWCOMER TERMS" in seen[-1]


def test_ideas_needing_a_chain_of_steps_are_dropped_and_the_writer_keeps_to_one(fakes, monkeypatch):  # noqa: F811
    from studio import claude, script, topics
    fc, tid = fakes
    c = {"title": "Run sideways on the Moon", "angle": "speed, then force, then grip",
         "_checked": [{"http_status": 200, "url": "https://nasa.gov/a"}, {"http_status": 200, "url": "https://esa.int/b"}]}
    chain = _rating(steps=3)
    _, f = topics.score_one(chain, 8)
    assert any("chain of 3 worked-out numbers" in w for w in topics.gate(c, chain, 8, f))
    assert any("chain of 2 worked-out numbers" in w for w in topics.gate(c, _rating(steps=2), 8, f))   # Connor, 2026-12-06
    for ok in (_rating(steps=1), _rating(steps="n/a"), _rating()):
        assert not any("worked-out" in w for w in topics.gate(c, ok, 8, f))
    seen = []
    real = claude.RUNNER
    monkeypatch.setattr(claude, "RUNNER", lambda p, timeout, web: (seen.append(p), real(p, timeout, web))[1])
    script.write(topics.topic(tid))
    assert "ONE STEP" in seen[0]
    monkeypatch.setattr(claude, "RUNNER", lambda p, timeout, web: (seen.append(p), "{}")[1])
    topics.rate([{"title": "x", "angle": "y", "facts": []}])
    assert '"steps"' in seen[-1]
