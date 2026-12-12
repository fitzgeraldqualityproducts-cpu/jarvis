"""Grok's tenth directive ("object consistency + visual hardening", 2026-12-10, after the asteroid-belt sample):
fixes 1-5, plus capital words said as words (Connor: "NAP was pronounced N-A-P")."""
import json

import pytest
from studio import rules as _rules

REAL_MODE = _rules.mode


@pytest.fixture(autouse=True)
def core_rules_on(monkeypatch):
    from studio import config, rules
    monkeypatch.setattr(rules, "mode", REAL_MODE)
    monkeypatch.setattr(config, "general", lambda: {"core_rules": "block"})


LINES = ["Would you really have to dodge asteroids?", "Picture a red car on a road through the belt.",
         "Mile-wide ones sit 1.9 million miles apart.", "It's mostly empty space, nothing for days.",
         "That's a football field of nothing.", "Comment DODGE or CRUISE."]


def _plan(monkeypatch, extra):
    from studio import art, claude, video
    arts = ["asteroids tumbling past a red car", "a red car on a road", "a lone asteroid", "a tiny red car",
            "a football field at night", "a red car under stars"]
    ans = {"subject": "asteroids", "look": "grey potato-shaped rocky asteroids", "story": "x",
           "scenes": [{"type": "headline", "text": "Hello there", "art": a, **({"away": True} if k == 4 else {})}
                      for k, a in enumerate(arts)], **extra}
    monkeypatch.setattr(claude, "ask_json", lambda prompt, **kw: ans)
    monkeypatch.setattr(video, "storyboard_on", lambda: True)
    monkeypatch.setattr(video, "local_plan_on", lambda: False)
    monkeypatch.setattr(art, "shots_on", lambda: True)
    row = {"structure": json.dumps({"lines": [{"text": t} for t in LINES]}), "hook": LINES[0]}
    return video.plan(row)


# ---------- 1 + 2: every returning thing keeps one look; one world ----------

def test_the_car_keeps_one_model_and_every_picture_stays_in_space(monkeypatch):
    out = _plan(monkeypatch, {"objects": [{"name": "car", "look": "a red 1970s two-door muscle car"}],
                              "world": "deep outer space, black starry sky, no ground"})
    cars = [sc for sc in out if "car" in sc["art"]]
    assert cars and all("a red 1970s two-door muscle car" in sc["look"] for sc in cars)
    assert all("a red 1970s two-door muscle car" in sc["things"] for sc in cars)
    assert out[1]["world"].startswith("deep outer space") and out[4].get("away") and "world" not in out[4]
    from studio import art
    assert "1970s" in art.prompt(out[1], LINES[1]) and "outer space" in art.prompt(out[1], LINES[1])


def test_a_picture_of_another_model_or_on_the_ground_or_soft_is_retaken(monkeypatch, tmp_path):
    from studio import art, engines
    scenes = [{"art": "a red car", "things": ["red muscle car"], "world": "outer space"},
              {"art": "a red car", "things": ["red muscle car"], "world": "outer space"},
              {"art": "a field", "away": True, "world": "outer space"}]
    raws = {0: tmp_path / "a.png", 1: tmp_path / "b.png", 2: tmp_path / "c.png"}
    monkeypatch.setattr(engines, "outputs_dir", lambda *a: tmp_path)
    ran = []

    def run(kind, worker, job):
        for im in job["images"]:
            open(im["out"], "wb").close()
            ran.append(im["out"])
    monkeypatch.setattr(engines, "run", run)
    # texts: [look, world, ground, sharp, soft, natural, creepy] (natural/creepy since the fourteenth round)
    good = [0.30, 0.30, 0.20, 0.30, 0.20, 0.30, 0.20]
    rows = {"a.png": good, "b.png": [0.20, 0.20, 0.30, 0.20, 0.30, 0.30, 0.20],
            "c.png": [0.0, 0.10, 0.30, 0.30, 0.20, 0.30, 0.20]}

    def scores(ims, texts):
        if len(texts) == 7:
            return [rows.get(str(im).split("/")[-1], good) for im in ims]
        return [[0.9] * len(texts) for _ in ims]
    monkeypatch.setattr(art, "clip_scores", scores)
    out, rep = art.harden(1, scenes, ["x", "y", "z"], dict(raws), "hud")
    assert set(rep["failed"][2]) == {"a different red muscle car", "on the ground, not in space", "soft and painterly"}
    assert 3 not in rep["failed"] and 1 not in rep["failed"]          # the away scene may show the ground
    assert rep["retaken"] == [2] and str(out[1]) != str(raws[1]) and not rep["still"]


# ---------- 4: the ending's picks come from the story ----------

def test_an_ending_with_picks_never_set_up_is_swapped():
    lines = [{"text": "Would you really have to dodge asteroids?"},
             {"text": "Mile-wide ones sit 1.9 million miles apart."},
             {"text": "Comment NAP or WATCH."}]
    assert _rules.picks_unset(lines) == ["NAP", "WATCH"]
    d, note = _rules.fix_cta({"lines": lines})
    assert "never set up" in note and "NAP" not in d["lines"][-1]["text"]
    ok = [{"text": "Would it hold?"}, {"text": "Or would it fall apart?"}, {"text": "Comment HOLD or FALL APART."}]
    assert _rules.picks_unset(ok) == []


# ---------- 5: emptiness looks empty ----------

def test_an_empty_space_peak_is_a_tiny_thing_in_a_vast_void(monkeypatch):
    from studio import art
    out = _plan(monkeypatch, {})
    assert out[3].get("empty") and not out[1].get("empty")
    p = art.prompt(out[3], LINES[3])
    assert art.EMPTY_TAIL in p and art.HARD_TAIL not in p


# ---------- Connor: capital words said as words ----------

def test_capital_words_are_said_not_spelled():
    from studio import voicecheck
    assert voicecheck.spoken("Comment NAP or WATCH.") == "Comment nap or watch."
    assert "D N A" in voicecheck.spoken("DNA") and voicecheck.spoken("TV and USA") == "TV and USA"
