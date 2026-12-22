"""Pictures right the first time (Connor's picks 1-5, 2026-12-18)."""
from pathlib import Path

import numpy as np
from PIL import Image
from test_studio_foundation import studio_home  # noqa: F401


def _pic(path, seed=0, size=(1200, 1600)):
    a = np.random.default_rng(seed).integers(40, 220, (size[1] // 40, size[0] // 40, 3)).astype("uint8")
    Image.fromarray(a).resize(size, Image.NEAREST).save(path)
    return Path(path)


# ---------- 1: real photo first ----------

def test_things_the_model_breaks_get_a_real_photo_first():
    from studio import photofirst
    assert photofirst.want({"art": "a white jet cruising above golden clouds at sunset"}) == "airliner"
    assert photofirst.want({"art": "a close-up of a black computer chip on a circuit board"}) == "computer chip"
    assert photofirst.want({"art": "a tall snow-capped mountain under a clear sky"}) == "mountain"
    assert photofirst.want({"art": "a calm sea at sea level on a mild day"}) == "sea"
    # named things, comparisons, far-off worlds and the jet stream stay as they were
    assert photofirst.want({"art": "a white jet", "real": "Boeing 747"}) == ""
    assert photofirst.want({"art": "an airliner as tall as a mountain"}) == ""
    assert photofirst.want({"art": "a mountain on Mars under a pink sky"}) == ""
    assert photofirst.want({"art": "the jet stream winding over the Atlantic"}) == ""
    assert photofirst.want({"art": "a mild sea-level day on a sunny street"}) == ""
    assert photofirst.want({"art": "a table lamp on a desk"}) == ""


def test_prepare_marks_scenes_but_leaves_the_payoff_and_can_be_switched_off(monkeypatch):
    from studio import config, photofirst
    scenes = [{"art": "a white airliner high above clouds"}, {"art": "a snowy mountain peak"},
              {"art": "a frozen airliner covered in ice"}]
    out, notes = photofirst.prepare(scenes, ["a", "b", "c"], skip={2})
    assert [s.get("real") for s in out] == ["airliner", "mountain", None] and len(notes) == 2
    assert "real" not in scenes[0]                                       # the planner's own scenes untouched
    monkeypatch.setattr(config, "general", lambda: {"photo_first": False})
    assert photofirst.prepare(scenes)[0] == scenes


def test_find_uses_pixabay_then_commons(studio_home, tmp_path, monkeypatch):  # noqa: F811
    from studio import footage, photofirst
    src = _pic(tmp_path / "src.jpg")
    monkeypatch.setattr(footage, "key", lambda site="pexels": "k" if site == "pixabay" else "")
    monkeypatch.setattr(footage, "DOWNLOAD", lambda url, out: Path(out).write_bytes(src.read_bytes()))
    seen = []
    monkeypatch.setattr(photofirst, "PIXABAY_IMAGES_GET", lambda q, k: seen.append(q) or {"hits": [
        {"id": 1, "largeImageURL": "https://x/1.jpg", "imageWidth": 600, "imageHeight": 400, "tags": "plane"},
        {"id": 2, "largeImageURL": "https://x/2.jpg", "imageWidth": 1280, "imageHeight": 1700, "tags": "3d, render"},
        {"id": 3, "largeImageURL": "https://x/3.jpg", "pageURL": "https://pixabay.com/p3", "imageWidth": 1280,
         "imageHeight": 1700, "tags": "airliner, sky", "user": "Ann"}]})
    path, info = photofirst.find("airliner", tmp_path / "photos")
    assert path and info["id"] == "pixabay_3" and info["source"] == "pixabay" and "Ann" in info["credit"]
    assert seen == ["airliner flying"]
    # footage.photo sends a thing key the same way (the real-photo step and the reference cut-outs use it)
    path2, info2 = footage.photo("airliner", tmp_path / "photos2", used={"pixabay_3"})
    assert path2 is None or info2.get("id") != "pixabay_3"
    # no Pixabay key: Wikimedia Commons
    monkeypatch.setattr(footage, "key", lambda site="pexels": "")
    monkeypatch.setattr(footage, "COMMONS_GET", lambda url: {"query": {"pages": {"1": {
        "index": 1, "title": "File:Airliner in flight.jpg", "imageinfo": [{
            "url": "https://c/1.jpg", "mime": "image/jpeg", "width": 1600, "height": 1200,
            "descriptionurl": "https://commons/1",
            "extmetadata": {"LicenseShortName": {"value": "CC BY 4.0"}, "Artist": {"value": "Bo"}}}]}}}})
    path3, info3 = photofirst.find("airliner", tmp_path / "photos3")
    assert path3 and info3["source"] == "commons"


def test_pixabay_photo_credit_goes_in_the_assets():
    from studio import video
    src = Path(video.__file__).read_text()
    assert 'pixabay = ph.get("source") == "pixabay"' in src and 'photofirst.prepare(scenes, lines' in src


# ---------- 2: picture memory knows a jet is a jet ----------

def test_picture_memory_files_every_jet_under_one_thing(studio_home, monkeypatch):  # noqa: F811
    from studio import config, picmemory
    assert picmemory.subject_of({"art": "a small white airliner seen from far away"}) == "airliner"
    assert picmemory.subject_of({"art": "a white jet cruising above golden clouds"}) == "airliner"
    assert picmemory.subject_of({"art": "a table lamp on a desk"}) == "table lamp on"
    assert picmemory.same_subject("white airliner high", "out an airliner")
    # old notes filed under three different names, from two Shorts, now add up
    notes = [{"t": 1000.0, "video": 105, "subject": "small white airliner", "kind": "broken", "outcome": "failed"},
             {"t": 1000.0, "video": 109, "subject": "white airliner high", "kind": "broken", "outcome": "failed"},
             {"t": 1000.0, "video": 109, "subject": "out an airliner", "kind": "wrong", "outcome": "failed"}]
    monkeypatch.setattr(picmemory, "_all", lambda: notes)
    monkeypatch.setattr(config, "general", lambda: {"picture_memory": True})
    out, said = picmemory.prepare(200, [{"art": "a passenger jet at cruising height"}], ["It's cold up there."],
                                  now=2000.0)
    assert out[0]["real"] == "airliner" and any("real photo first" in s for s in said)


# ---------- 3: swapped pictures are looked at again before the render ----------

def test_swapped_pictures_are_rechecked_and_a_failed_repaint_never_stays(studio_home, tmp_path, monkeypatch):  # noqa: F811
    from studio import art, finalreview, picfix, video
    raws = {k: _pic(tmp_path / f"a{k}.png", k) for k in range(4)}
    scenes = [{"art": "a mountain lake"}, {"art": "a white jet over clouds"}, {"art": "a desk"}, {"art": "a fridge"}]
    calls = []

    def check(vid, pictures, lines, photos=(), peak=None, name="stills_check"):
        calls.append((name, sorted(pictures)))
        if name == "stills_check":
            return {"bad": {1: "the jet has doubled wings, malformed"}, "problems": [], "sheet": ""}
        return {"bad": dict(pictures) and {1: "still a broken jet"}, "problems": [], "sheet": ""}

    monkeypatch.setattr(finalreview, "stills_check", check)
    monkeypatch.setattr(picfix, "peak_scene", lambda vid, n: 3)
    seen = {}
    monkeypatch.setattr(art, "repaint", lambda *a, **k: (seen.update(k) or {1: _pic(tmp_path / "re1.png", 9)}, ""))
    monkeypatch.setattr(video, "_photo_instead", lambda *a, **k: False)
    used, meta = {}, {}
    video._stills_check(1, scenes, ["a", "b", "c", "d"], raws, {}, tmp_path, used, meta)
    assert calls == [("stills_check", [0, 1, 2, 3]), ("stills_recheck", [1])]
    assert seen.get("no_ref") == {1}                                    # a broken jet's repaint skips the reference
    assert Path(raws[1]).name.startswith("standin_")                   # the failed repaint didn't stay
    assert meta["stills_check"]["recheck_failed"] == [2] and "re-check" in used["stills_recheck"]


def test_recheck_costs_nothing_when_nothing_was_swapped(studio_home, tmp_path, monkeypatch):  # noqa: F811
    from studio import finalreview, picfix, video
    raws = {k: _pic(tmp_path / f"a{k}.png", k) for k in range(3)}
    calls = []
    monkeypatch.setattr(finalreview, "stills_check",
                        lambda *a, **k: calls.append(1) or {"bad": {}, "problems": [], "sheet": ""})
    monkeypatch.setattr(picfix, "peak_scene", lambda vid, n: None)
    video._stills_check(1, [{}, {}, {}], ["a", "b", "c"], raws, {}, tmp_path, {}, {})
    assert len(calls) == 1


def test_stills_check_names_the_payoff(studio_home, tmp_path, monkeypatch):  # noqa: F811
    from studio import claude, finalreview
    asked = []
    monkeypatch.setattr(claude, "ask_json", lambda prompt, **k: asked.append(prompt) or {"problems": []})
    pics = {k: _pic(tmp_path / f"p{k}.png", k, (200, 300)) for k in range(3)}
    finalreview.stills_check(1, pics, ["a", "b", "c"], peak=2)
    assert "THE PAYOFF" in asked[0] and "Scene 3 is the payoff" in asked[0]


# ---------- 4: a broken drawing is never copied ----------

def test_a_reference_with_every_take_broken_is_left_out(studio_home, tmp_path, monkeypatch):  # noqa: F811
    from studio import art, engines
    monkeypatch.setattr(art, "object_ref_on", lambda: True)
    monkeypatch.setattr(art, "returning", lambda scenes: ["white airliner"])
    monkeypatch.setattr(art, "real_refs", lambda *a: {})
    monkeypatch.setattr(engines, "outputs_dir", lambda *p: tmp_path)
    monkeypatch.setattr(engines, "run", lambda env, worker, job: [
        _pic(j["out"], 1, (64, 64)) for j in job["jobs" if "jobs" in job else "images"]] if isinstance(job, dict) else None)
    monkeypatch.setattr(art, "_job", lambda want: {"jobs": want})
    monkeypatch.setattr(art, "broken", lambda made, things: [(True, 0.3)] * len(made))
    assert art.object_refs(1, [{}, {}]) == {}


def test_redo_of_a_broken_thing_skips_the_reference():
    from studio import picfix
    assert picfix.BROKEN.search("The plane has doubled wings and stacked, duplicated parts")
    assert not picfix.BROKEN.search("the picture is a bit dark")


# ---------- 5: the payoff picture gets three tries ----------

def test_payoff_keeps_the_best_of_its_takes(studio_home, tmp_path, monkeypatch):  # noqa: F811
    from studio import art, picfix
    raws = {0: _pic(tmp_path / "a0.png", 0), 1: _pic(tmp_path / "a1.png", 1)}
    new = _pic(tmp_path / "new.png", 5)
    monkeypatch.setattr(picfix, "peak_scene", lambda vid, n: 1)
    monkeypatch.setattr(picfix, "redo", lambda *a, **k: (new, "redone"))
    monkeypatch.setattr(art, "clip_scores", lambda imgs, texts: [[0.2, 0], [0, 0.3]])
    used = {}
    assert picfix.peak_takes(1, [{}, {"art": "a castle"}], ["a", "887 years"], raws, {}, used, "hud")
    assert raws[1] == new and "best of 3" in used["peak_takes"]
    monkeypatch.setattr(art, "clip_scores", lambda imgs, texts: [[0.3, 0], [0, 0.2]])
    raws[1] = tmp_path / "a1.png"
    assert not picfix.peak_takes(1, [{}, {"art": "a castle"}], ["a", "887 years"], raws, {}, used, "hud")
    assert not picfix.peak_takes(1, [{}, {}], ["a", "b"], raws, {1: {}}, {}, "hud")   # a real photo stays


def test_wired_into_the_render():
    from studio import video
    src = Path(video.__file__).read_text()
    assert "picfix.peak_takes(video_id, scenes, lines, raws, photos, used, look)" in src
    assert "finalreview.stills_check(video_id, redo, lines, photos, peak=peak, name=\"stills_recheck\")" in src


def test_the_desert_around_a_pyramid_is_not_the_picture():
    """Short 127 (2026-12-22): the Great Pyramid's line showed a plain sand dune."""
    from studio import photofirst as pf
    for words, want in (("the Great Pyramid of Giza in the desert at noon", "pyramid"), ("in the desert, a huge stone pyramid", "pyramid"),
                        ("a lone oak tree in the desert", ""), ("a lighthouse on a rocky beach", ""),
                        ("a wide view over the desert", "desert"), ("sunrise above snow-capped mountains", "mountain"),
                        ("golden sand dunes under a clear sky", "desert"), ("an airliner above the mountains", "airliner")):
        assert pf.thing_of(words) == want, words
    out, _ = pf.prepare([{"art": "the Great Pyramid at sunset"}, {"art": "a glacier"}], skip={0, 1})
    assert out[0]["real"] == "pyramid" and "real" not in out[1]
    assert not pf.want({"art": "a pyramid made of light"})


def test_a_busy_photo_search_is_asked_again(monkeypatch):
    from studio import footage
    asked = []
    busy = {"error": {"code": "cirrussearch-too-busy-error", "info": "Search is currently too busy."}}
    monkeypatch.setattr(footage, "BUSY_WAIT", 0)
    monkeypatch.setattr(footage, "COMMONS_GET", lambda url: asked.append(url) or (busy if "filetype" in url else {"query": {}}))
    assert footage._commons_search("Great Pyramid") == {"query": {}} and len(asked) == 2
    monkeypatch.setattr(footage, "COMMONS_GET", lambda url: busy)
    got, why = footage.commons_photo("Great Pyramid", "unused")
    assert got is None and "busy" in why


def test_a_named_thing_is_never_swapped_for_the_place_around_it(monkeypatch, tmp_path):
    from studio import footage, photofirst as pf, video
    asked = []
    monkeypatch.setattr(footage, "photos_on", lambda: True)
    monkeypatch.setattr(pf, "find", lambda key, *a, **kw: asked.append(key) or (None, "none"))
    sc = [{"art": "wide desert sand, tiny people at its base", "real": "Meidum temple"},
          {"art": "the Great Pyramid of Giza at sunrise on flat desert sand, tiny people at its base", "real": "Great Pyramid of Giza"}]
    assert not video._photo_instead(1, sc, 0, {}, {}, tmp_path) and not asked
    assert not video._photo_instead(1, sc, 1, {}, {}, tmp_path) and asked == ["pyramid"]
    assert pf.also_known("Great Pyramid of Giza") == "pyramid" and not pf.also_known("food pyramid")
