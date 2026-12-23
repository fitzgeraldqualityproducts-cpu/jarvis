"""Gaps review (2026-12-04), Connor's picks 1, 2, 3 and 5: the hook said by 2.5 s (measured and sped up as soon
as the voice exists), the final review on every test Short, a weak ending swapped by the code, and night school
not building the same lesson again."""
import json
import os
import time

import numpy as np
import pytest

from test_studio_foundation import studio_home  # noqa: F401

from studio import rules as _rules

REAL_MODE = _rules.mode


# ---------- 1: the hook ----------

def _tone(seconds, rate=24000):
    t = np.arange(int(seconds * rate)) / rate
    return (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def test_hook_limits_fit_the_narrators_pace():
    from studio import rules
    assert rules.HOOK_MAX_WORDS / rules.PACE < rules.HOOK_BY       # 12 words at 2.44 a second: about 4.9 s
    assert rules.HOOK_GRAB_WORDS / rules.PACE < rules.HOOK_GRAB_BY + 0.25   # the grab still lands by about 1.5 s
    assert 14 / rules.PACE > rules.HOOK_BY                        # a 14-word hook still couldn't fit


def test_spoken_words_count_numbers_read_out():
    from studio import script
    assert script.hook_spoken_words("Could you outrun a sneeze?") == 5
    assert script.hook_spoken_words("Earth spins 1,670 km/h?") >= 9


def test_fit_hook_speeds_up_only_a_long_hook(monkeypatch):
    from studio import narration
    calls = []

    def fake(x, rate, factor):
        calls.append(factor)
        return x[:int(len(x) / factor)]
    monkeypatch.setattr(narration, "STRETCH", fake)
    rate = 24000
    gap = np.zeros(int(0.3 * rate), dtype=np.float32)
    short = np.concatenate([_tone(1.8), gap, _tone(3.0)])
    y, rep = narration.fit_hook(short, rate, len(_tone(1.8)) + len(gap))
    assert calls == [] and len(y) == len(short) and rep["hook_seconds"] <= narration.HOOK_FIT
    hook = _tone(5.6)
    long = np.concatenate([hook, gap, _tone(3.0)])
    y, rep = narration.fit_hook(long, rate, len(hook) + len(gap))
    assert calls and 1.0 < calls[0] <= narration.HOOK_SPEEDUP_MAX
    assert rep["speedup"] == round(calls[0], 3) and rep["after"] <= narration.HOOK_FIT + 0.05
    assert len(y) < len(long) and np.allclose(y[-len(_tone(3.0)):], _tone(3.0))   # the rest is untouched
    very = np.concatenate([_tone(7.5), gap, _tone(1.0)])
    calls.clear()
    narration.fit_hook(very, rate, len(_tone(7.5)) + len(gap))
    assert calls == [narration.HOOK_SPEEDUP_MAX]                  # never faster than that


def test_part_end_follows_retakes():
    from studio import narration
    parts = [{"start": 0, "end": 100}, {"start": 120, "end": 200}, {"start": 220, "end": 300}]
    assert narration._part_end(parts, {}, 1) == 200
    assert narration._part_end(parts, {0: 150}, 1) == 250          # part 0 came back 50 samples longer
    assert narration._part_end(parts, {1: 60}, 1) == 180


def test_kokoro_reads_a_long_hook_faster(monkeypatch, tmp_path):
    from studio import narration
    seen = []

    def synth(text, voice, speed):
        seen.append((text, speed))
        words = len(text.split())
        return _tone(words / (2.0 * speed)), 24000                  # 2 words a second at speed 1
    monkeypatch.setattr(narration, "_synth", synth)
    long_hook = "Could you really outrun a falling sneeze if you tried very very hard?"   # 13 words: 6.5 s
    monkeypatch.setattr(narration, "_hook_text", lambda text, vid: long_hook)
    s = {"voice": "am_michael", "speed": 1.0}
    text = long_hook + " It flies at 160 km an hour. Comment 160 if you guessed lower."
    x, rate, rep = narration._kokoro_fitted(text, s, 7)
    assert rep["speedup"] > 1.0 and seen[1] == (long_hook, pytest.approx(rep["speedup"]))
    assert seen[2][1] == 1.0 and seen[2][0].startswith("It flies")
    seen.clear()
    monkeypatch.setattr(narration, "_hook_text", lambda text, vid: "Outrun a sneeze?")
    x, rate, rep = narration._kokoro_fitted(text, s, 7)
    assert "speedup" not in rep and len(seen) == 2 and seen[1][0].startswith("Could")   # read whole, as before
    monkeypatch.setattr(narration, "fit_on", lambda: False)
    seen.clear()
    narration._kokoro_fitted(text, s, 7)
    assert len(seen) == 1


# ---------- 2: the final review on every test Short ----------

def test_testing_is_only_the_test_process(studio_home):  # noqa: F811  (its own studio_data, not the real one)
    from studio import db, qa
    assert not qa.testing()
    db.put("test_pause", {"t": time.time(), "pid": os.getpid() + 1})
    assert not qa.testing()                                       # another process's test
    db.put("test_pause", {"t": time.time(), "pid": os.getpid()})
    assert qa.testing()
    src = open(qa.__file__).read()
    assert "if testing() or all(" in src


# ---------- 3: endings built by the code ----------

@pytest.fixture
def rules_on(monkeypatch):
    from studio import config, rules, script
    monkeypatch.setattr(rules, "mode", REAL_MODE)
    monkeypatch.setattr(config, "general", lambda: {"core_rules": "block"})
    monkeypatch.setattr(script, "WORDS_MIN", 10)
    monkeypatch.setattr(script, "WORDS_MAX", 80)


def test_build_cta_from_the_shorts_numbers():
    from studio import rules
    two = [{"text": "Earth spins 1,670 km an hour?", "beat": "hook"},
           {"text": "That's 40,000 km every day.", "beat": "payoff"}, {"text": "Comment below.", "beat": "loop"}]
    c = rules.build_cta(two)
    # an A-or-B reaction since the seventh directive (2026-12-10): never a guess at a number already given
    assert c == "Was that more or less than you guessed? Comment which."
    assert rules.cta_type(c) == "overunder" and rules.cta_problems(c) == []
    one = [{"text": "Why is the sky blue?", "beat": "hook"},
           {"text": "Blue light scatters 16 times more.", "beat": "payoff"}, {"text": "x", "beat": "loop"}]
    c = rules.build_cta(one)
    assert c and rules.cta_type(c) == "overunder" and rules.cta_problems(c) == []
    assert rules.build_cta([{"text": "No numbers here?"}, {"text": "None."}, {"text": "x"}]) is None


def _draft(cta_score):
    lines = [{"text": "Earth spins 1,670 km an hour?", "beat": "hook"},
             {"text": "Every day you ride a loop round the planet.", "beat": "setup"},
             {"text": "That's 40,000 km every day.", "beat": "payoff"},
             {"text": "Comment if that surprised you.", "beat": "loop"}]
    return {"hooks": [lines[0]["text"]], "lines": lines,
            "editor": {"hook": 9, "pacing": 9, "cta": cta_score, "answered": 9}}


def test_weak_ending_is_swapped_without_a_rewrite(rules_on, monkeypatch):
    from studio import script
    monkeypatch.setattr(script, "judge_early_on", lambda: True)
    d = script._code_cta(_draft(6))
    assert d["lines"][-1]["text"] == "Was that more or less than you guessed? Comment which."
    assert d["editor"]["cta"] >= script.early_bar() and d["editor"]["cta_was"] == 6
    assert "weak ending" in d["rules_fixed"][-1]
    assert not any("cta" in p for p in script.early_problems(d))
    ok = _draft(9)
    assert script._code_cta(ok) is ok                              # a good ending is left alone


def test_swap_never_breaks_the_length(rules_on, monkeypatch):
    from studio import script
    monkeypatch.setattr(script, "judge_early_on", lambda: True)
    monkeypatch.setattr(script, "WORDS_MAX", 25)                    # the swap would take it to 26 words
    d = _draft(5)
    assert script._code_cta(d) is d


# ---------- 5: night school ----------

@pytest.fixture
def night(tmp_path, monkeypatch):
    import learn
    import nightschool
    monkeypatch.setattr(nightschool, "FILE", tmp_path / "nightschool.json")
    monkeypatch.setattr(nightschool, "LOG", tmp_path / "jarvis.log")
    monkeypatch.setattr(nightschool, "_git", lambda *a, **k: None)
    monkeypatch.setattr(learn, "_load", lambda: {"ideas": [
        {"type": "code", "status": "offered", "about": "shut down by voice",
         "request": "Jarvis, add a voice command to power off the computer, asking first."},
        {"type": "code", "status": "new", "about": "OBS", "request": "Jarvis, learn to start and stop OBS recording."}],
        "misses": []})
    return nightschool


def test_unanswered_lesson_is_not_built_again(night):
    old = time.time() - 6 * 86400
    night._save({"pending": None, "history": [
        {"about": "shut down", "request": "Jarvis, add a voice command to power off the computer, asking first.",
         "learned": "shut down", "t": old, "result": "expired"}]})
    _misses, _errors, ideas, declined = night._gather()
    assert [i["about"] for i in ideas] == ["OBS"] and "shut down" in declined


def test_a_never_asked_lesson_waits(night):
    t = time.time() - 6 * 86400
    night._save({"pending": {"id": 1, "learned": "shut down the PC", "try_it": "shut down", "t": t, "offered": 0},
                 "history": []})
    assert night.pending()["id"] == 1                              # never asked: still waiting after 6 days
    assert night.summary() == {"learned": "shut down the PC", "try_it": "shut down", "since": t, "asked": 0}
    night._save({"pending": {"id": 2, "learned": "x", "t": t, "offered": 1}, "history": []})
    assert night.pending() is None                                 # asked and not answered: let go after 4 days
    assert json.loads(night.FILE.read_text())["history"][-1]["result"] == "expired"
    night._save({"pending": {"id": 3, "learned": "x", "t": time.time() - 15 * 86400, "offered": 0}, "history": []})
    assert night.pending() is None and night.summary() is None


def test_dashboard_shows_the_waiting_lesson(night, monkeypatch):
    from studio import dashboard
    monkeypatch.setattr(night, "summary", lambda: {"learned": "shut down the PC"})
    assert dashboard._lesson() == {"learned": "shut down the PC"}
    page = open(os.path.join(os.path.dirname(dashboard.__file__), "..", "studio.html"), encoding="utf-8").read()
    assert "renderLesson(S.lesson)" in page


def test_real_stretch_keeps_the_rate():
    import shutil
    if not shutil.which("ffmpeg"):
        pytest.skip("needs ffmpeg")
    from studio import narration
    y = narration._stretch(_tone(2.6), 24000, 1.2)
    assert abs(len(y) / 24000 - 2.6 / 1.2) < 0.05
