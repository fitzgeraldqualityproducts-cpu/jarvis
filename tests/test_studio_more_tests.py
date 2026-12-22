"""More free tests (2026-12-04, Connor picked "more free tests"): a ~20 s Short vs the normal one, music vs none,
a bright vs a dark first frame. Nothing starts until Connor starts it; no test adds a Claude call."""
import pytest

from test_studio_foundation import studio_home  # noqa: F401


@pytest.fixture(autouse=True)
def home(studio_home):  # noqa: F811
    return studio_home


def test_new_tests_are_listed_and_nothing_runs_by_default():
    from studio import experiments
    for name in ("very_short", "music", "first_frame"):
        assert name in experiments.CATALOG
    assert experiments.running() is None
    assert experiments.arm_for(1) is None and experiments.setting(1, "music", True) is True


def test_very_short_arm_changes_limits_only_for_its_own_shorts(monkeypatch):
    from studio import experiments, rules, script
    monkeypatch.setattr(rules, "mode", lambda: "block")
    experiments.start("very_short")
    say = [experiments.instruction({"id": t}) for t in (1, 2)]
    assert 'arm "very_short"' in say[0] and "35-42 words" in say[0] and say[1] == ""   # standard arm: no line
    with experiments.applied(1):
        assert rules.words() == (33, 43) and rules.seconds() == (15.0, 25.0)
        assert script._wr() == (33, 43)
        assert any("33-43" in p for p in rules.script_problems(
            [{"text": "word " * 30, "beat": "payoff"}, {"text": "x", "beat": "math"}]))
    with experiments.applied(2):
        assert rules.words() == rules.WORDS and rules.seconds() == rules.SECONDS
    assert rules.words() == rules.WORDS and script._wr() == (script.WORDS_MIN, script.WORDS_MAX)
    experiments.stop()
    with experiments.applied(1):                      # a Short started in the test is finished the same way
        assert rules.words() == (33, 43)
    with experiments.applied(3):                      # a new one isn't
        assert rules.words() == rules.WORDS


def test_render_tests_need_their_engine_and_give_arms_at_render(monkeypatch):
    from studio import engines, experiments
    monkeypatch.setattr(engines, "settings", lambda override=None: dict(engines.DEFAULTS))
    with pytest.raises(experiments.ExperimentError):
        experiments.start("music")                    # music is off: nothing to test
    monkeypatch.setattr(engines, "settings", lambda override=None: dict(engines.DEFAULTS, music="acestep"))
    experiments.start("music")
    assert experiments.instruction({"id": 5}) == ""   # the writer is told nothing
    vals = [experiments.setting(t, "music", True) for t in range(1, 5)]
    assert vals.count(False) == 2 and vals.count(True) == 2
    assert experiments.arm_for(1) is not None         # kept once given


def test_writing_test_doesnt_grab_shorts_at_render():
    from studio import experiments
    experiments.start("hook_style")
    assert experiments.arm_for(7, assign=True) is None    # a Short written before the test isn't counted in it


def test_first_frame_light_only_on_the_first_picture():
    from studio import art
    plain = art.prompt({"art": "a rocket"}, "line", "hud")
    dark = art.prompt({"art": "a rocket"}, "line", "hud", light="at night, deep shadows")
    assert "bright natural daylight" in plain
    assert "at night" in dark and "bright natural daylight" not in dark


def test_dashboard_shows_the_test_and_its_result():
    from studio import dashboard, experiments
    assert experiments.summary() is None
    experiments.start("very_short")
    for t in range(1, 4):
        experiments.instruction({"id": t})
    s = experiments.summary(index={"yt1": {"topic_id": 1, "index": 60}})
    assert s["state"] == "running" and s["label"].startswith("Very short")
    sides = {x["arm"]: x for x in s["sides"]}
    assert sides["very_short"]["shorts"] == 2 and sides["standard"]["shorts"] == 1
    assert sides["very_short"]["measured"] == 1 and s["need"] == 6
    assert dashboard._test(None)["name"] == "very_short"
    experiments.stop()
    assert experiments.summary()["state"] == "stopped"
    page = (dashboard.PAGE).read_text(encoding="utf-8")
    assert 'id="test-panel"' in page and "renderTest(d.test)" in page


def test_the_draft_itself_is_written_to_the_arms_length(monkeypatch):
    """Short 56: the arm was given out during the writing, after the length limits were already set."""
    from studio import experiments, pipeline, script
    experiments.start("very_short")
    seen = []
    monkeypatch.setattr(pipeline, "_topic", lambda v: {"id": v["topic_id"]})
    monkeypatch.setattr(script, "latest", lambda *a: None)
    monkeypatch.setattr(script, "draft_step", lambda t, vid: seen.append(script._wr()))

    class Ctx:
        def beat(self, *a):
            pass
    for tid in (1, 2):
        with experiments.applied(tid):                # as the worker does, before the arm is known
            assert pipeline.scripting({"id": tid, "topic_id": tid}, Ctx()) == "fact_checking"
    assert seen == [(33, 43), (script.WORDS_MIN, script.WORDS_MAX)]


def test_a_broken_answer_is_never_read_as_one_of_its_pieces():
    """Short 53: the outer JSON was broken, so a list inside it was taken for the whole answer."""
    from clipper import llm
    for bad in ('{"model": {"assumptions": [{"what": "x"}]}, "drafts": [{"lines": ["a" "b"]}]}',
                '{"model": {"assumptions": [{"what": "x"}]}, "drafts": [{"lines": ["a"'):
        with pytest.raises(llm.LLMError):
            llm.parse_json(bad)
    assert llm.parse_json('see [note] then {"a": 1}') == {"a": 1}


def test_a_short_started_after_the_length_test_ended_is_a_normal_one(studio_home, monkeypatch):
    """Short 125 (2026-12-22): its idea had a place in the stopped very short test, so it was written at 35 words."""
    import time
    from studio import db, experiments, jobs, rules, script
    monkeypatch.setattr(script, "WORDS_MIN", 52)
    monkeypatch.setattr(script, "WORDS_MAX", 57)
    experiments.start("very_short", now=time.time() - 100)
    experiments.instruction({"id": 1})                               # the very short arm
    old = jobs.create(topic_id=1, idem_key="old")
    db.set_video(old, created=time.time() - 50)
    experiments.stop(now=time.time() - 20)
    with experiments.applied(1):
        assert rules.words() == (33, 43)                             # begun during the test: finished the same way
    jobs.create(topic_id=1, idem_key="new")
    with experiments.applied(1):
        assert rules.words() == rules.WORDS and script._aim() == "53-56"
