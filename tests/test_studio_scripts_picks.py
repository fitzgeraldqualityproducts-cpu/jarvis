"""Connor's picks 2026-12-07 ("Improve Shorts scripts and whole system"): 1 the writer sees the channel's own winning
Shorts, 2 a rules diet (Moon-only notes only for Moon Shorts, a few words over is a note), 3 fun formats (off until
he approves a sample)."""
import json
import time

from test_studio_foundation import studio_home  # noqa: F401
from test_studio_script import fakes, FakeClaude  # noqa: F401


def _kept(title, lines, state="published", hook=None, topic_id=None):
    from studio import db
    vid = db.insert("INSERT INTO videos(topic_id, state, title, created) VALUES(?,?,?,?)",
                    topic_id, state, title, time.time())
    st = {"lines": [{"text": t, "beat": b} for b, t in lines]}
    db.insert("INSERT INTO scripts(video_id, version, hook, body, structure, checks, status, created) "
              "VALUES(?,?,?,?,?,?,?,?)", vid, 1, lines[0][1], " ".join(t for _, t in lines), json.dumps(st),
              json.dumps({"hook": hook} if hook else {}), "passed", time.time())
    return vid


LINES = [("hook", "Clouds weigh a ton?"), ("setup", "A small cloud holds tiny drops."),
         ("math", "Half a gram a cubic meter, times a billion cubic meters."), ("payoff", "Five hundred tons."),
         ("loop", "Did you guess higher or lower? Comment which.")]


def test_the_writer_sees_kept_winners_best_first_never_a_thumbs_down(studio_home):  # noqa: F811
    from studio import db, examples, taste
    a = _kept("Cloud weight", LINES, hook="How heavy is a cloud?")
    b = _kept("Lava heat", LINES)
    c = _kept("Disliked one", LINES)
    _kept("Held test", LINES, state="rejected")
    _kept("Too short", LINES[:2])
    db.put(taste.KEY, {str(b): {"v": 1, "t": 1}, str(c): {"v": -1, "t": 1}})
    got = examples.pick(None, 65)
    assert [g["video_id"] for g in got] == [b, a]                 # thumbs up first; down, tests and stubs never
    assert got[0]["why"] == "Connor gave it a thumbs up"
    assert got[1]["lines"][0] == ("hook", "How heavy is a cloud?")  # the hook the check chose
    text = examples.prompt_text(None, 65)
    assert "SHORTS FROM THIS CHANNEL THAT WORKED" in text and "Never copy their topic" in text
    assert examples.pick({"id": None}, 65, n=0) == []


def test_examples_skip_the_same_idea_and_prefer_ones_near_todays_length(studio_home):  # noqa: F811
    from studio import examples
    long_lines = LINES + [("setup", "word " * 40)]
    old = _kept("Long old one", long_lines)
    same = _kept("Same idea", LINES, topic_id=7)
    fits = _kept("Fits", LINES)
    got = [g["video_id"] for g in examples.pick({"id": 7}, 65)]
    assert same not in got and got == [fits, old]


def test_first_drafts_get_examples_and_rewrites_do_not(fakes, monkeypatch):  # noqa: F811
    from studio import claude, script, topics
    fc, tid = fakes
    _kept("Cloud weight", LINES)
    seen = []
    real = claude.RUNNER
    monkeypatch.setattr(claude, "RUNNER", lambda p, timeout, web: (seen.append(p), real(p, timeout, web))[1])
    d = script.write(topics.topic(tid))
    assert "THAT WORKED" in seen[0] and "Cloud weight" in seen[0]
    seen.clear()
    script.write(topics.topic(tid), feedback=["line 2 is unsupported"], previous=d)
    assert not any("THAT WORKED" in p for p in seen)


def test_rules_diet_moon_notes_only_for_moon_shorts_and_no_dated_notes(fakes, monkeypatch):  # noqa: F811
    from studio import claude, script, topics
    fc, tid = fakes
    seen = []
    real = claude.RUNNER
    monkeypatch.setattr(claude, "RUNNER", lambda p, timeout, web: (seen.append(p), real(p, timeout, web))[1])
    script.write(topics.topic(tid))                             # rockets: no Moon cycle names
    assert "synodic" not in seen[0] and "A repeating period says which cycle" in seen[0]
    assert "(Connor, 2026" not in seen[0] and "Connor's directive, 2026" not in seen[0]
    assert "synodic" in script._story_first({"title": "Sunrise on the Moon's far side"})


def test_a_few_words_over_is_a_note_far_over_still_stops():
    from studio import script
    base = {"hooks": ["How fast do rockets go?"], "calcs": [{"expr": "2290/2970", "result": 0.77, "unit": ""}]}

    def judged(n):
        d = dict(base, lines=[{"text": "How fast do rockets go?", "facts": ["F1"], "beat": "hook"},
                              {"text": " ".join(["word"] * (n - 5)), "facts": ["F1"], "beat": "payoff"}])
        ans = {"claims": [{"line": 2, "verdict": "supported"}], "originality": 8}
        return script._judged(d, ans, None)
    near = judged(script._wr()[1] + script.WORD_SLACK)
    assert not any("words; it must be" in p for p in near["hard_problems"])
    assert any(p.startswith("editor: ") and "words; it must be" in p for p in near["problems"])
    far = judged(script._wr()[1] + script.WORD_SLACK + 1)
    assert any("words; it must be" in p for p in far["hard_problems"])


def test_fun_formats_are_off_until_switched_on_then_take_turns(studio_home, monkeypatch):  # noqa: F811
    from studio import config, formats
    assert formats.chosen() == [] and formats.instruction({"id": 1}) == ""
    cfg = json.loads(config.CONFIG.read_text())
    cfg["studio"].update(fun_formats=True, fun_formats_every=2)
    config.CONFIG.write_text(json.dumps(cfg))
    names = [formats.for_topic({"id": i}) for i in range(1, 7)]
    assert names == ["", "guess", "", "survive", "", "rank"]
    assert formats.for_topic({"id": 2}) == "guess"            # a topic keeps its format for its rewrites
    assert "Guess first" in formats.instruction({"id": 2})


def test_format_flag_is_for_one_run_and_writes_into_the_prompt(fakes, monkeypatch):  # noqa: F811
    from studio import __main__ as cli, claude, formats, script, topics
    fc, tid = fakes
    monkeypatch.setattr(formats, "force", None)
    assert cli._format(["test", "--format", "rank", "--picks"]) == ["test", "--picks"] and formats.force == "rank"
    seen = []
    real = claude.RUNNER
    monkeypatch.setattr(claude, "RUNNER", lambda p, timeout, web: (seen.append(p), real(p, timeout, web))[1])
    script.write(topics.topic(tid))
    assert 'FORMAT "Rank these 3"' in seen[0]


def test_format_hooks_fit_the_hook_rules():
    from studio import rules
    for h in ("Guess how heavy a cloud is?", "Could you survive Venus?", "Rank these three by heat?"):
        assert rules.hook_shape_problems(h) == [], h
    for cta in ("Did you guess higher or lower? Comment which.", "Would you stay or run?",
                "Comment your ranking before the reveal."):
        assert rules.cta_type(cta), cta
