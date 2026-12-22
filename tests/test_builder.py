"""The cartoon TikTok maker: the stage's lists, scripts and their checks, and putting a video together (no Blender, no Claude)."""
import ast
import json
import re
from pathlib import Path

import numpy as np
import pytest

from builder import compose, db, original, stage, write
from studio import claude, jobs

WORKER = Path(__file__).resolve().parent.parent / "builder" / "blender_worker.py"


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    yield
    db.reset_connections()


def _dict_keys(name):
    for n in ast.parse(WORKER.read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and n.targets[0].id == name:
            return {k.value for k in n.value.keys}


def test_everything_the_writer_may_ask_for_can_be_drawn():
    src = WORKER.read_text(encoding="utf-8")
    assert set(stage.CAST) == _dict_keys("CAST")
    assert set(stage.MOODS) == _dict_keys("MOODS")
    assert set(stage.PLACES) == _dict_keys("SETS")
    drawn = set(re.findall(r'k == "(\w+)"', src))
    assert set(stage.THINGS) <= drawn
    for w in stage.DOES + stage.CAMERAS + stage.MOVES:
        assert f'"{w}"' in src or w in ("stand", "wide"), w
    for h in stage.HOLDS:
        assert f'"{h}": {h}' in src


def test_a_shot_keeps_only_what_exists():
    x = {"camera": {"shot": "drone"}, "cast": [{"who": "gus", "does": "fly"}, {"who": "batman"}], "things": [{"kind": "dragon"}]}
    s = stage.tidy(x, "living_room")
    assert [c["who"] for c in s["cast"]] == ["gus"] and s["cast"][0]["does"] == "stand" and s["things"] == []
    assert stage.tidy({"cast": [{"who": "batman"}]}, "living_room") is None
    assert stage.tidy(x, "moon") is None


def test_two_people_never_stand_in_the_same_spot():
    s = stage.tidy({"cast": [{"who": "gus", "spot": "middle"}, {"who": "cop", "spot": "middle"}]}, "living_room")
    a, b = stage.order(s, "living_room", True, 1.5, "out")["cast"]
    assert abs(a["at"][0] - b["at"][0]) >= .55


def test_copying_the_reference_is_caught():
    pid = db.insert("projects", name="t")
    words = "you spilled the paint on the brand new floor and now the whole house is ruined forever"
    db.insert("refs", project_id=pid, measured={"transcript": words, "story": {"hook": "you spilled the paint on"}})
    assert original.problems(pid, "You spilled the paint on yourself", "something else entirely")
    assert original.problems(pid, "A new line", "well the brand new floor and now the whole street")
    assert original.problems(pid, "One mosquito", "you grab a slipper and miss it completely") == []


SCENE = {"say": "You grab a slipper and swing at the bug", "place": "living_room", "night": True, "shots": [
    {"camera": {"shot": "low"}, "cast": [{"who": "gus", "does": "swat", "holds": "slipper"}], "shows": "the swing"}]}


def _project():
    prod = {"seconds": 8, "words": 18, "pace": 2.6, "shot_s": 2.0, "hook_words": 10, "voice": {"tone": "dry"}}
    bp = {"formula": "f", "beats": [], "rules": ["r"], "hook_templates": ["h"], "production": prod, "subject": "paint",
          "story": dict.fromkeys(("hook", "suspense", "payoff", "ending", "call_to_action"), "x"), "audio": {"narration": "n"}}
    c = {k: "x" for k in ("name", "niche", "audience", "categories", "personality", "video_format", "series")}
    pid = db.insert("projects", name="t", blueprint=bp, concept=c)
    iid = db.insert("ideas", project_id=pid, title="Mosquito", hook="One mosquito", angle="a", category="home")
    return pid, db.insert("videos", project_id=pid, idea_id=iid, key="k1", state="writing")


def _answers(monkeypatch, answers):
    asked = []

    def fake(prompt, timeout, web):
        asked.append(prompt)
        return json.dumps(answers[min(len(asked), len(answers)) - 1])
    monkeypatch.setattr(claude, "RUNNER", fake)
    return asked


def _script(*says):
    return {"title": "Mosquito", "scenes": [dict(SCENE, say=s, shots=[dict(SCENE["shots"][0], camera={"shot": c})])
                                               for s, c in zip(says, ("low", "close"))], "caption": "One bug.", "hashtags": ["#fun"]}


GOOD = _script("There is one mosquito in your house tonight", "You grab a slipper and you miss it badly")
FINE = {"scores": dict.fromkeys(write.SCORES, 8), "unsafe": [], "fixes": []}


def test_a_good_script_passes_and_a_weak_one_is_rewritten(monkeypatch):
    _, vid = _project()
    weak = dict(FINE, scores=dict.fromkeys(write.SCORES, 5), fixes=["funnier ending"])
    asked = _answers(monkeypatch, [GOOD, weak, GOOD, FINE])
    assert write.write(vid)["title"] == "Mosquito"
    assert len(asked) == 4 and "funnier ending" in asked[2]


def test_an_unsafe_script_never_passes(monkeypatch):
    _, vid = _project()
    _answers(monkeypatch, [GOOD, dict(FINE, unsafe=["a slur"])] * 3)
    with pytest.raises(jobs.Permanent):
        write.write(vid)


def test_a_script_of_the_wrong_length_is_sent_back(monkeypatch):
    _, vid = _project()
    asked = _answers(monkeypatch, [_script("Too short"), GOOD, FINE])
    write.write(vid)
    assert "spoken words" in asked[1]


def test_swear_words_are_starred_on_screen():
    assert compose.starred("fucking") == "f*cking" and compose.starred("Shit.") == "S*it." and compose.starred("lamp") == "lamp"


def test_a_video_comes_out_vertical_with_sound(tmp_path):
    import cv2
    from clipper import media
    for k in range(2):
        d = tmp_path / f"s{k}"
        d.mkdir()
        for i in range(12):
            cv2.imwrite(str(d / f"f{i + 1:04d}.jpg"), np.full((192, 108, 3), 60 + 90 * k, np.uint8))
    wav = tmp_path / "a.wav"
    media.write_wav(wav, np.sin(np.arange(96000) / 20) * .3, 48000)
    shots = [{"frames": tmp_path / f"s{k}", "seconds": 1.0, "fps": 12} for k in range(2)]
    out = compose.video(shots, [[0.2, 0.8, "fucking", True]], wav, tmp_path / "v.mp4")
    p = media.probe(out)
    assert (p["width"], p["height"]) == (1080, 1920) and abs(p["duration"] - 2) < .15
    shots[1]["seconds"] = 5
    with pytest.raises(media.MediaError):
        compose.video(shots, [], wav, tmp_path / "w.mp4")
    assert not (tmp_path / "w.mp4").exists()
