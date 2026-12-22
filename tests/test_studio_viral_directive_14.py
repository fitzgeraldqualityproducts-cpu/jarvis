"""Grok's fourteenth round (2026-12-12, after the sun-yell sample, video 85): Connor picked 2, 3, 4 and 6."""
import pytest
from studio import rules as _rules

REAL_MODE = _rules.mode


@pytest.fixture(autouse=True)
def core_rules_on(monkeypatch):
    from studio import config, rules
    monkeypatch.setattr(rules, "mode", REAL_MODE)
    monkeypatch.setattr(config, "general", lambda: {"core_rules": "block"})


# ---------- 2: an image the viewer is asked to picture keeps one look ----------

def test_a_pictured_image_becomes_a_locked_thing():
    from studio import video
    lines = ["How long until you hear the Sun yell?", "Sound is shaking air, so picture an air hallway to the Sun.",
             "It's 93 million miles.", "Comment which."]
    scenes = [{}, {"art": "a long glowing tunnel of air across black space to the Sun"}, {}, {}]
    got = video.imagined_things(lines, scenes)
    assert got == [({"hallway"}, "a long glowing tunnel of air across black space to the Sun")]
    assert video.imagined_things(lines, scenes, [({"hallway"}, "x")]) == []        # a plan object already has it
    assert video.imagined_things(["Picture this."], [{"art": "a"}]) == []
    assert "never an everyday room, office or building" in open(video.__file__).read()


# ---------- 3: sharp faces, nothing creepy ----------

def test_creepy_pictures_and_blurred_faces_fail_and_retake_with_a_fix(monkeypatch):
    from studio import art
    assert art.shows_person({"art": "a girl blowing out candles on a birthday cake"})
    assert not art.shows_person({"art": "a crowded beach seen from a person's point of view"})
    scenes = [{"art": "a crib by a window"}, {"art": "a girl blowing out candles on a cake"}]
    texts, cols = art._harden_texts(scenes, [0, 1])
    assert art.CREEPY_TEXTS[1] in texts and art.FACE_TEXTS[1] in texts
    row = [0.0] * len(texts)
    row[cols[("sharp",)]] = 0.3
    row[cols[("creepy",)] + 1] = 0.3                       # creepy beats natural
    row[cols[("face",)] + 1] = 0.3                         # blurred face beats sharp face
    assert art._harden_fails(scenes, 1, row, cols, {}) == ["creepy", "blurred face"]
    assert art._harden_fails(scenes, 0, row, cols, {}) == ["creepy"]          # no person: no face check
    tail = art.fix_tail(["creepy", "blurred face", "soft and painterly"])
    assert "no blood-red" in tail and "face sharp" in tail
    texts, cols = art._harden_texts([{"art": "a hallway"}], [0])
    assert ("face",) not in cols


# ---------- 4: the ending keeps the peak's picture ----------

def test_the_comment_line_keeps_the_peak_picture():
    from studio import video
    scenes = [{}, {}, {"peak": True}, {"shots": [{"a": 1}, {"b": 2}], "footage": "sun"}]
    raws = {0: "a.png", 1: "b.png", 2: "cake.png", 3: "sun.png"}
    photos = {3: {"title": "Sun"}}
    assert video.end_on_peak(scenes, raws, photos, 2)
    assert raws[3] == "cake.png" and 3 not in photos and len(scenes[3]["shots"]) == 1 and "footage" not in scenes[3]
    assert not video.end_on_peak(scenes, dict(raws), {}, 3)                     # the peak is the last line
    assert not video.end_on_peak(scenes, dict(raws), {}, None)
    raws2, photos2 = dict(raws), {2: {"title": "real photo", "page": "x"}}
    assert video.end_on_peak(scenes, raws2, photos2, 2) and photos2[3]["page"] == "x"   # a photo keeps its credit


# ---------- 6: semicolons said as two sentences; labels big enough ----------

def test_semicolons_become_full_stops():
    from studio import rules
    d = {"lines": [{"text": "How long?"}, {"text": "It's 93 million miles; sound travels 761 miles an hour."},
                   {"text": "It yells as you're born; kindergarten's still silent."}, {"text": "Comment which."}]}
    got, note = rules.no_semicolons(d)
    assert got["lines"][1]["text"] == "It's 93 million miles. Sound travels 761 miles an hour."
    assert got["lines"][2]["text"] == "It yells as you're born. Kindergarten's still silent."
    assert note.startswith("2 semicolon")
    assert rules.no_semicolons({"lines": [{"text": "No marks here."}]})[1] == ""


def test_small_labels_are_readable_on_a_phone():
    import re
    from pathlib import Path
    tsx = (Path(__file__).resolve().parents[1] / "studio" / "remotion" / "src" / "Short.tsx").read_text()
    sizes = [int(n) for n in re.findall(r"fontSize: (\d+)", tsx)]
    assert min(sizes) >= 30                                    # 30 only for the step numbers in their 54 px circles
    assert sizes.count(30) == 1 and "fontSize: 26" not in tsx and "fontSize: 28" not in tsx


# ---------- ChatGPT's quality directive, fix 3: no picture held over ~4 s ----------

def test_a_long_scene_gets_a_second_closer_shot(monkeypatch, tmp_path):
    import numpy as np
    from PIL import Image
    from studio import art, motion, video
    raw, depth = tmp_path / "raw.png", tmp_path / "depth.png"
    a = np.zeros((200, 120, 3), "uint8")
    a[:, :60] = 200
    Image.fromarray(a).save(raw)
    Image.fromarray((np.arange(200 * 120).reshape(200, 120) % 65535).astype("uint16")).save(depth)
    made = []
    monkeypatch.setattr(art, "prepare", lambda rp, pal, look, hd=None, parts=False, counter=True: (None, rp, None))
    monkeypatch.setattr(motion, "load_depth", lambda p: p)

    def clip(img, dep, seconds, seed, out, fps, shade, camera=None, **_kw):
        made.append((str(img), str(dep), round(seconds, 2)))
        out.write_bytes(b"x")
        return out
    monkeypatch.setattr(motion, "depth_clip", clip)
    monkeypatch.setattr(motion, "move_for", lambda k, cam: ("push",))
    used = {}
    enh = {0: {"depth": str(depth)}, 1: {"depth": str(depth)}}
    out = video._depth_moves({0: raw, 1: raw}, enh, [0.0, 6.0, 9.0], tmp_path, {}, used, [{}, {}])
    assert len(out[0]["shots"]) == 1 and "shots" not in out[1]             # 6 s scene split, 3 s scene not
    assert any("closer_01" in m[0] and "closer_01_depth" in m[1] for m in made)
    assert Image.open(tmp_path / "closer_01_depth.png").mode == "I;16"
    assert art.closer(raw, {}, tmp_path, 0) is None                        # no depth map: no second shot
