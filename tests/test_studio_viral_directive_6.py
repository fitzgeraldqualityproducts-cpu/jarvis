"""Grok's sixth directive ("max visceral impact + clean visuals", 2026-12-10, after the lightning/lamp sample):
the "a billion" bug from #179 and fixes 1-5 (55-65 words kept)."""
import pytest
from studio import rules as _rules

REAL_MODE = _rules.mode


@pytest.fixture(autouse=True)
def core_rules_on(monkeypatch):
    from studio import config, rules
    monkeypatch.setattr(rules, "mode", REAL_MODE)
    monkeypatch.setattr(config, "general", lambda: {"core_rules": "block"})


# ---------- the bug: "a billion" wasn't heard, so "100 joules" stayed over the lightning ----------

def test_a_billion_and_a_hundred_are_heard():
    from studio import rules
    vals = [v for v, _ in rules.heard("A bolt carries about a billion joules, a hundred times more than two hundred")]
    for want in (1e9, 100.0, 200.0):
        assert any(abs(v - want) < 1e-6 * want for v in vals), want
    card = {"type": "number", "value": "1,000,000,000", "unit": "joules"}
    assert rules.heard_only("One bolt carries about a billion joules.", card)[0] == card


def test_a_counter_never_stays_over_a_line_that_says_another_number(monkeypatch):
    from studio import video
    monkeypatch.setattr(video, "CARRY_SCENES", 1)       # off by default since the 2026-12-20 failure review
    sc = [{"type": "number", "value": "100", "unit": "joules"}, {"type": "headline", "text": "x"}]
    h = video.huds(sc, ["Its bulb uses 100 joules every second.", "A bolt carries a billion joules."])
    assert h[1] is None
    h = video.huds(sc, ["Its bulb uses 100 joules every second.", "Running on that bolt,"])
    assert h[1]["carried"]
    dropped = [sc[0], {"type": "headline", "text": "x", "no_carry": True}]
    assert video.huds(dropped)[1] is None


# ---------- 1: the opening shows the hook's dramatic moment ----------

def test_the_opening_picture_is_the_hooks_dramatic_moment():
    from studio import art, video
    calm = {"type": "headline", "text": "x", "art": "a cosy bedside table lamp in a quiet bedroom"}
    sc = video.opening_scene(calm, "a lightning bolt striking a table lamp")
    assert sc["art"] == "a lightning bolt striking a table lamp" and sc["opening"]
    assert art.line_text(sc, "How long could one lightning bolt keep your lamp on?").startswith("a lightning bolt")
    already = {"type": "headline", "text": "x", "art": "a lightning bolt striking a lamp at night"}
    assert video.opening_scene(already, "lightning bolt striking a lamp")["art"] == already["art"]
    assert video.opening_scene(calm, "") == calm


# ---------- 2: every picture gets the glitch check ----------

def test_every_picture_gets_the_glitch_check(monkeypatch):
    from studio import art
    monkeypatch.setattr(art, "drawability_on", lambda: True)
    monkeypatch.setattr(art, "broken_on", lambda: True)
    monkeypatch.setattr(art, "glitch_all_on", lambda: True)
    scenes = [{"art": "a table lamp on a bedside table"}, {"art": "a long white jet"},
              {"art": "a crowd packed shoulder to shoulder"}]
    things = art._things(scenes, ["a", "b", "c"], [0, 1, 2])
    assert things[0].startswith("table lamp") and things[1] == "jet" and things[2] == ""
    monkeypatch.setattr(art, "glitch_all_on", lambda: False)
    assert art._things(scenes, ["a", "b", "c"], [0, 1, 2])[0] == ""


def test_the_picture_checks_name_doubled_and_floating_parts():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "studio" / "finalreview.py").read_text(encoding="utf-8")
    assert src.count("floating or disconnected objects") >= 2 and "stacked parts" in src


# ---------- 3: the peak picture always gets extra takes ----------

def test_the_peak_picture_gets_extra_takes(monkeypatch, tmp_path):
    from studio import art, engines
    pics = {}
    for i in range(3):
        p = tmp_path / f"a{i}.png"
        p.write_bytes(b"x")
        pics[i] = p
    asked = []

    def run(engine, worker, job):
        for im in job["images"]:
            asked.append(im["out"])
            open(im["out"], "wb").write(b"y")
        return {}

    monkeypatch.setattr(art, "clip_scores", lambda ims, texts: [[0.9 if str(im).split("/")[-1].startswith("art_")
                                                                 else 0.3] * len(texts) for im in ims])
    monkeypatch.setattr(art, "_things", lambda scenes, lines, order: ["" for _ in order])
    monkeypatch.setattr(engines, "outputs_dir", lambda *a: tmp_path)
    monkeypatch.setattr(engines, "run", run)
    import contextlib
    monkeypatch.setattr(engines, "heavy", lambda *a: contextlib.nullcontext())
    scenes = [{"art": "hook"}, {"art": "setup"}, {"art": "peak", "peak": True}]
    raws, rep = art.fit(1, scenes, ["h", "s", "p"], dict(pics), look="hud")
    assert len(asked) == art.PEAK_TAKES and all("art_03" in a for a in asked)
    assert 3 in rep["retaken"] and raws[2] != pics[2]


# ---------- 4: no little questions in the middle ----------

def test_a_little_question_in_the_middle_is_flagged():
    from studio import rules
    lines = [{"text": "How long could one lightning bolt keep your lamp on?", "beat": "hook"},
             {"text": "Running on that bolt, is it dead by morning?", "beat": "math"},
             {"text": "It runs 116 days nonstop.", "beat": "payoff"},
             {"text": "Did you guess low or high? Comment LOW or HIGH.", "beat": "loop"}]
    assert rules.mid_questions(lines) == ["Running on that bolt, is it dead by morning?"]
    assert any("little question" in p for p in rules.script_problems(lines, words=False))
    lines[1] = {"text": "Running on that bolt, it doesn't even flicker by morning.", "beat": "math"}
    assert rules.mid_questions(lines) == []


# ---------- 5: the final review scores the peak picture (a note) ----------

def test_the_pack_notes_the_peak_picture_score():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "studio" / "finalreview.py").read_text(encoding="utf-8")
    assert '"peak_visual"' in src
    pk = (Path(__file__).resolve().parents[1] / "studio" / "pack.py").read_text(encoding="utf-8")
    assert "Peak picture:" in pk
