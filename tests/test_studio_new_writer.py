"""The new script writer (Connor, 2026-12-21): the short rulebook on Opus 5.6, off until a held sample is approved."""
import json
import types

import pytest

from studio import claude, config, rules, script, writer

TOPIC = {"id": 1, "title": "How long would sound from the Sun take?", "angle": "93 million miles over 761 mph",
         "hook": "If the Sun were loud...", "scores": {}, "pillar": "x",
         "sources": [{"claim": "The Sun is 93 million miles away {really}.", "url": "https://a.gov", "verdict": "reachable"},
                     {"claim": "Sound moves at 761 mph.", "url": "https://b.gov", "verdict": "reachable"}]}
ENDINGS = ("Sunlight makes that trip in about eight minutes.", "That fast, even dust lights up the sky.",
           "It'll drift farther than you'll ever grow.",
           "Start right after college, and you'd hit the last page around retirement.")
SWAPPED = "Was that more or less than you guessed? Comment which."


class Asked(Exception):
    pass


def _asked(monkeypatch, **kw):
    got = {}

    def ask_json(prompt, **k):
        got.update(k, prompt=prompt)
        raise Asked
    monkeypatch.setattr(claude, "ask_json", ask_json)
    with pytest.raises(Asked):
        script.write(TOPIC, **kw)
    return got


def _draft(last):
    return {"hooks": [], "lines": [{"text": "How long would it take?", "beat": "hook"}, {"text": "Pretend.", "beat": "setup"},
                                   {"text": "About 14 years.", "beat": "payoff"}, {"text": last, "beat": "loop"}]}


def test_off_by_default_nothing_changes(monkeypatch):
    monkeypatch.setattr(rules, "on", lambda: True)
    got = _asked(monkeypatch)
    assert "VIRAL FIRST" in got["prompt"] and "THE GOAL" not in got["prompt"] and "model" not in got
    assert writer.model() is None
    assert rules.fix_cta(_draft(ENDINGS[0]))[0]["lines"][-1]["text"] == SWAPPED


def test_on_it_uses_the_short_rulebook_and_its_own_model(monkeypatch):
    monkeypatch.setattr(script, "WORDS_MIN", rules.WORDS[0])
    monkeypatch.setattr(script, "WORDS_MAX", rules.WORDS[1])
    long = _asked(monkeypatch)["prompt"]
    monkeypatch.setattr(writer, "FORCE", True)
    got = _asked(monkeypatch)
    p = got["prompt"]
    assert got["model"] == "claude-opus-5-6" and len(p) < len(long) / 2
    assert "THE GOAL" in p and "VIRAL FIRST" not in p and "52-57 words in total" in p
    assert "F1. The Sun is 93 million miles away {really}. (source: https://a.gov)" in p
    assert "{shape}" not in p and "{facts}" not in p and '"lines"' in p and '"model"' in p


def test_a_rewrite_still_gets_the_reviewers_notes(monkeypatch):
    monkeypatch.setattr(writer, "FORCE", True)
    got = _asked(monkeypatch, feedback=["line 2 is wrong: say 761"], previous={"lines": [{"text": "old line"}]})
    assert "line 2 is wrong: say 761" in got["prompt"] and "old line" in got["prompt"]
    assert got["model"] == "claude-opus-5-6"


def test_config_switches(monkeypatch):
    monkeypatch.setattr(config, "general", lambda: {"new_writer": True, "script_model": ""})
    assert writer.on() and writer.model() is None


def test_the_examples_fit_the_limits():
    import re
    ex = re.findall(r'^"(How.*)"$', writer.RULES, re.M)
    lo, hi = rules.WORDS
    assert len(ex) == 3 and all(lo <= len(e.split()) <= hi for e in ex)


def test_good_endings_are_kept_and_weak_ones_still_turned_down(monkeypatch):
    monkeypatch.setattr(rules, "on", lambda: True)
    monkeypatch.setattr(writer, "FORCE", True)
    for t in ENDINGS:
        assert rules.cta_problems(t) == [], t
        d, note = rules.fix_cta(_draft(t))
        assert d["lines"][-1]["text"] == t and not note
    for t in ("Like and subscribe.", "Follow for more science like this.", "What do you think?", "Let me know below what you think.",
              "Comment yes or no.", "Part 2 answers that tomorrow.", "Wow."):
        assert rules.cta_problems(t), t


def _runner(monkeypatch, answers):
    import brain
    cmds = []

    def run(cmd, timeout, cwd=None):
        cmds.append(cmd)
        code, out, err = answers[min(len(cmds), len(answers)) - 1]
        return types.SimpleNamespace(returncode=code, stdout=out, stderr=err)
    monkeypatch.setattr(brain, "find_claude", lambda: "claude")
    monkeypatch.setattr(brain, "_run_claude", run)
    monkeypatch.setattr(brain, "run_claude", run)
    return cmds


def test_the_model_reaches_the_command_and_only_when_asked(monkeypatch):
    ok = (0, json.dumps({"result": "hi", "usage": {}}), "")
    cmds = _runner(monkeypatch, [ok])
    assert claude._claude("p", 5, False, model="claude-opus-5-6") == "hi"
    assert cmds[-1][-2:] == ["--model", "claude-opus-5-6"]
    claude._claude("p", 5, False)
    assert "--model" not in cmds[-1]


def test_a_missing_model_falls_back_to_the_usual_one(monkeypatch):
    bad = (1, json.dumps({"is_error": True, "result": "The selected model may not exist or you may not have access to it"}), "")
    ok = (0, json.dumps({"result": "hi", "usage": {}}), "")
    cmds = _runner(monkeypatch, [bad, ok])
    assert claude._claude("p", 5, False, model="claude-opus-5-6") == "hi"
    assert "--model" in cmds[0] and "--model" not in cmds[1]


def test_the_test_flag_is_for_that_run_only(capsys):
    from studio import __main__ as m
    assert m._new_writer(["test"]) is False and not writer.on()
    assert m._new_writer(["test", "--new-writer"]) is True and writer.on()
    assert "claude-opus-5-6" in capsys.readouterr().out
