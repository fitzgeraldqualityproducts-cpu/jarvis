"""Grok's eighth directive ("physical peaks + visual consistency", 2026-12-10, after the Sun/pyramid sample):
fixes 1-7 (55-60 words, 26 s maximum unchanged)."""
import numpy as np
import pytest
from studio import rules as _rules

REAL_MODE = _rules.mode


@pytest.fixture(autouse=True)
def core_rules_on(monkeypatch):
    from studio import config, rules
    monkeypatch.setattr(rules, "mode", REAL_MODE)
    monkeypatch.setattr(config, "general", lambda: {"core_rules": "block"})


# ---------- 1: photos fill the screen ----------

def test_a_wide_photo_fills_the_screen_with_no_blurred_half(tmp_path):
    from PIL import Image
    from studio import art
    rng = np.random.default_rng(1)
    sun = (rng.random((600, 1800, 3)) * 80 + 150).astype(np.uint8)            # a flaring surface close-up
    Image.fromarray(sun).save(tmp_path / "sun.png")
    info = {}
    out = art.framed_photo(tmp_path / "sun.png", tmp_path / "o.png", info=info, whole=True)
    a = np.asarray(Image.open(out).convert("L"), dtype=np.float32)
    assert info["fill"] == 1.0 and a[1400:].std() > 8                         # the bottom is the photo, not blur


# ---------- 2: the photo's title must name the thing ----------

def test_a_photo_must_name_the_thing_in_its_title_and_closest_comes_first():
    from studio import footage

    def item(nid, title, desc=""):
        return {"href": f"https://x/{nid}.json", "data": [{"nasa_id": nid, "title": title, "description": desc,
                                                           "media_type": "image"}]}
    ans = {"collection": {"items": [item("a", "Pyramid of Khafre", "with the Great Pyramid behind it"),
                                    item("b", "Pyramid of Khafre and the Great Pyramid at sunset, Giza plateau"),
                                    item("c", "The Great Pyramid")]}}
    got = footage.nasa_photo_candidates(ans, "Great Pyramid")
    assert [c["nasa_id"] for c in got] == ["c", "b"]


# ---------- 3: one colour grade ----------

def test_every_picture_is_nudged_to_one_shared_grade(tmp_path, monkeypatch):
    from PIL import Image
    from studio import art
    monkeypatch.setattr(art, "grade_on", lambda: True)
    paths = []
    for n, rgb in enumerate([(230, 120, 30), (200, 180, 140), (190, 170, 150)]):
        p = tmp_path / f"{n}.png"
        Image.new("RGB", (64, 64), rgb).save(p)
        paths.append(p)
    t = art.set_grade(paths)
    assert t is not None
    orange = Image.new("RGB", (64, 64), (230, 120, 30))
    g = np.asarray(art.grade(orange), dtype=np.float32)[0, 0]
    assert abs(g[2] - 140) < abs(30 - 140)                                       # moved toward the shared balance
    monkeypatch.setattr(art, "grade_on", lambda: False)
    assert art.set_grade(paths) is None and art.grade(orange) is orange


# ---------- 4: photo-real paintings ----------

def test_photo_real_style_and_model_for_new_looks(monkeypatch):
    from studio import __main__ as cli, art, config
    monkeypatch.setattr(config, "general", lambda: {})
    monkeypatch.setattr(art, "photo_real_on", lambda: False)    # other tests' --new-looks runs may have left it on
    assert art.style_for("hud") == art.STYLE["hud"]
    monkeypatch.setattr(art, "photo_real_on", lambda: True)
    assert art.style_for("hud") == art.STYLE["real"] and "photorealistic" in art.prompt({"art": "a desert"}, "x", "hud")
    monkeypatch.setattr(art, "photo_real_on", lambda: False)
    for name in ("shots_on", "gen_size", "model_name"):
        monkeypatch.setattr(art, name, getattr(art, name))
    from studio import footage, video
    monkeypatch.setattr(footage, "photos_on", footage.photos_on)
    monkeypatch.setattr(video, "type_style", video.type_style)
    cli._new_looks(["--new-looks"])
    assert art.photo_real_on() and art.model_name() == "realvis"


# ---------- 5: physical peaks ----------

def test_the_gate_asks_for_a_peak_the_viewer_can_feel_or_do():
    from studio import rules
    assert "tap your desk" in " ".join(rules.VIRAL_ASK.split())                  # one "wow" question since the rule clean-up
    _, probs = rules.viral({k: True for k in rules.VIRAL} | {"wow": False})
    assert probs and "tap your desk" in probs[0]


# ---------- 6: the most dramatic peak take ----------

def test_the_most_dramatic_peak_take_wins(monkeypatch, tmp_path):
    import contextlib
    from studio import art, engines
    pics = {}
    for i in range(2):
        p = tmp_path / f"a{i}.png"
        p.write_bytes(b"x")
        pics[i] = p

    def run(engine, worker, job):
        for im in job["images"]:
            open(im["out"], "wb").write(b"y")
        return {}

    def scores(ims, texts):
        out = []
        for im in ims:
            nm = str(im).split("/")[-1]
            if texts == art.DRAMA:                       # the second take is the dramatic one
                out.append([0.4, 0.1] if nm == "art_02_2.png" else [0.1, 0.4])
            else:
                out.append([0.30] * len(texts))         # every picture fits its line the same
        return out
    monkeypatch.setattr(art, "clip_scores", scores)
    monkeypatch.setattr(art, "_things", lambda scenes, lines, order: ["" for _ in order])
    monkeypatch.setattr(engines, "outputs_dir", lambda *a: tmp_path)
    monkeypatch.setattr(engines, "run", run)
    monkeypatch.setattr(engines, "heavy", lambda *a: contextlib.nullcontext())
    seen = {}
    real_key = art._key
    monkeypatch.setattr(art, "_key", lambda p, seed: seen.setdefault(seed, f"{len(seen) + 1}"))
    raws, rep = art.fit(1, [{"art": "hook"}, {"art": "peak", "peak": True}], ["h", "p"], dict(pics), look="hud")
    assert raws[1] != pics[1] and 2 in rep["retaken"]
    monkeypatch.setattr(art, "_key", real_key)


# ---------- 7: the end card keeps full contrast ----------

def test_the_end_card_darkens_only_a_band_behind_the_text():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "studio" / "remotion" / "src" / "Short.tsx").read_text(encoding="utf-8")
    assert "rgba(4,7,16,0.12), rgba(4,7,16,0.42) 30%" not in src and "top: (card.top ?? 560) - 130, height: 800" in src
