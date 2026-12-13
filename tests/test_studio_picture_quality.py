"""Picture quality fixes 1-5 (Connor, 2026-12-12, after test video 87 scored 3/10 on its pictures)."""
import json
from pathlib import Path

import numpy as np
import pytest
from test_studio_foundation import studio_home  # noqa: F401
from PIL import Image, ImageDraw


def _body(path, colour=(190, 190, 185), crescent=False, patch=False, size=(1600, 1200)):
    if patch:                                     # a flat grey ground photo (video 87's Apollo opening)
        a = np.random.default_rng(1).normal(120, 8, (size[1], size[0], 3)).clip(0, 255).astype("uint8")
        Image.fromarray(a).save(path)
        return path
    im = Image.new("RGB", size, (0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((500, 300, 1100, 900), fill=colour)
    if crescent:
        d.ellipse((650, 250, 1250, 850), fill=(0, 0, 0))
    im.save(path)
    return path


# ---------- 1: sharper photo-real pictures ----------

def test_half_sharpening_blends_and_only_for_photo_real(monkeypatch, tmp_path):
    from studio import art, config
    cfg = {"sharpen_photo_real": "half", "photo_real": True, "art_model": "realvis"}
    monkeypatch.setattr(config, "general", lambda: cfg)
    assert art.sharpen_mix() == art.HALF_MIX and not art.skip_sharpen()
    cfg["art_model"] = "turbo"
    assert art.sharpen_mix() == 1.0
    cfg.update(art_model="realvis", sharpen_photo_real=False)
    assert art.sharpen_mix() == 1.0 and art.skip_sharpen()          # as before: photo-real only enlarged
    raw, hd = tmp_path / "raw.png", tmp_path / "raw_hd.png"
    Image.new("RGB", (768, 1344), (0, 0, 0)).save(raw)
    Image.new("RGB", (3072, 5376), (200, 200, 200)).save(hd)
    pal = {"background": "#000000"}
    monkeypatch.setattr(art, "sharpen_mix", lambda: 0.5)
    _s, img, _sh = art.prepare(raw, pal, "hud", hd=hd, parts=True)
    assert abs(float(np.asarray(img).mean()) - 100) < 3           # half the sharpened copy, half the smooth one
    monkeypatch.setattr(art, "sharpen_mix", lambda: 1.0)
    _s, img, _sh = art.prepare(raw, pal, "hud", hd=hd, parts=True)
    assert float(np.asarray(img).mean()) > 190


# ---------- 3: a body's photo shows it whole; the opening is vivid ----------

def test_whole_disc_and_vivid(tmp_path):
    from studio import space
    full = _body(tmp_path / "full.jpg", (60, 110, 200))
    assert space.whole(full, "earth")
    assert not space.whole(_body(tmp_path / "cres.jpg", crescent=True), "moon")     # half-lit: not whole
    flat = _body(tmp_path / "flat.jpg", patch=True)
    assert not space.whole(flat, "moon")
    assert space.vivid(full) > space.vivid(flat) + 0.5
    assert space.judge("Moon")(flat) is None and space.judge("Moon")(full) > 0
    assert space.judge("Hubble", opening=True) is space.vivid and space.judge("Hubble") is None
    assert space.queries("Moon")[0] == "full moon" and space.queries("Hubble") == ["Hubble"]


def test_photo_prefers_a_whole_moon_over_the_first_found(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import footage
    items = [{"data": [{"nasa_id": nid, "title": f"Moon {nid}", "media_type": "image"}],
              "href": f"https://images-assets.nasa.gov/image/{nid}/collection.json"} for nid in ("ground", "disc")]

    def get(url):
        if url.startswith(footage.NASA_API):
            return {"collection": {"items": items}}
        nid = url.split("/image/")[1].split("/")[0]
        return [f"https://images-assets.nasa.gov/image/{nid}/{nid}~large.jpg"]

    def download(url, out):
        _body(out, patch=True) if "ground" in url else _body(out, (200, 200, 190))
    monkeypatch.setattr(footage, "NASA_GET", get)
    monkeypatch.setattr(footage, "DOWNLOAD", download)
    path, info = footage.photo("Moon", tmp_path)
    assert info["nasa_id"] == "disc"
    from studio import config
    monkeypatch.setattr(config, "general", lambda: {"photo_pick": False})
    path, info = footage.photo("Moon", tmp_path / "old")
    assert info["nasa_id"] == "ground"                              # switched off: the first one, as before


# ---------- 2: planets drawn from real photos ----------

def test_which_scenes_are_bodies_in_space():
    from studio import space
    sb = space.scene_bodies
    assert sb({"art": "a giant moon orbiting a gas giant planet in deep space"}) == [("moon", False), ("jupiter", False)]
    assert sb({"art": "the Moon seen whole from space"}) == [("moon", True)]
    assert sb({"art": "a moon bigger than Earth floating beside it in space"}) == [("moon", False), ("earth", True)]
    assert sb({"art": "a grey rocky world", "real": "Moon"}) == [("moon", True)]
    for keep in ("an astronaut standing on the Moon surface", "Europa Clipper probe flying past Jupiter",
                 "a backpack on the grey ground, on the surface of the Moon", "a kid looking at the Moon from a bed"):
        assert sb({"art": keep}) == [], keep
    assert space.sizes_for([("earth", True), ("jupiter", True)])[1] == pytest.approx(0.85 * space.W)
    assert space.sizes_for([("earth", True), ("jupiter", True)])[0] < 0.1 * space.W   # true relative size
    w = space.sizes_for([("moon", False), ("earth", True)])
    assert w[0] > w[1]                                               # "a moon bigger than Earth": the moon is big


@pytest.fixture
def fake_cutouts(monkeypatch, tmp_path):
    from studio import space
    made = []

    def cut(body):
        src = _body(tmp_path / f"{body}.jpg", (60, 110, 200) if body == "earth" else (190, 190, 185))
        out = tmp_path / f"{body}_cut.png"
        space._cut(src, out, body)
        made.append(body)
        return out, {"id": f"nasa_{body}", "title": f"{body} full disk", "page": "https://images.nasa.gov/x",
                     "source": "nasa", "credit": "Photo: NASA"}
    monkeypatch.setattr(space, "cutout", cut)
    return made


def test_cut_out_is_tight_and_see_through(tmp_path):
    from studio import space
    out = space._cut(_body(tmp_path / "m.jpg"), tmp_path / "m.png", "moon")
    im = Image.open(out)
    assert im.mode == "RGBA" and abs(im.width - 601) < 12 and abs(im.height - 601) < 12
    a = np.asarray(im)[..., 3]
    assert a[0, 0] < 20 and a[im.height // 2, im.width // 2] >= 250


def test_apply_swaps_body_scenes_and_credits_them(fake_cutouts, monkeypatch, tmp_path):
    from studio import space
    monkeypatch.setattr(space, "bodies_on", lambda: True)
    monkeypatch.setattr(space, "count_on", lambda: True)
    scenes = [{"art": "the Moon seen whole from space", "real": "Moon", "shots": [{"art": "a"}, {"art": "b"}]},
              {"art": "a cozy bedroom at night"},
              {"art": "a row of moons in space"}]
    lines = ["Could a moon be bigger than Earth?", "Picture your bed.", "11 Moons each as wide as the US."]
    raws = {k: tmp_path / f"art_{k}.png" for k in range(3)}
    photos, used = {0: {"painted": "p0.png", "title": "Apollo ground"}}, {}
    done = space.apply(87, scenes, lines, raws, photos, used, tmp_path)
    assert done == [1, 3] and "scene(s) [1, 3]" in used["space"]
    assert Image.open(raws[0]).size == (1080, 1920) and Path(raws[2]).name == "count_03.png"
    assert photos[0]["painted"] == "p0.png" and photos[2]["painted"] == tmp_path / "art_2.png"
    assert photos[2]["drawn"] and photos[2]["page"] and "11 moons vs US" in photos[2]["title"]
    assert len(scenes[0]["shots"]) == 1 and 1 not in photos
    monkeypatch.setattr(space, "bodies_on", lambda: False)
    monkeypatch.setattr(space, "count_on", lambda: False)
    raws2 = {k: tmp_path / f"art_{k}.png" for k in range(3)}
    assert space.apply(87, scenes, lines, raws2, {}, {}, tmp_path) == []          # off: nothing changes


def test_a_body_without_a_whole_photo_keeps_its_painting(monkeypatch, tmp_path):
    from studio import space
    monkeypatch.setattr(space, "bodies_on", lambda: True)
    monkeypatch.setattr(space, "cutout", lambda b: (None, "NASA: no photo"))
    raws, used = {0: tmp_path / "art.png"}, {}
    assert space.apply(1, [{"art": "Jupiter seen whole from space"}], ["x"], raws, {}, used, tmp_path) == []
    assert raws[0] == tmp_path / "art.png" and "NASA: no photo" in used["space"]


def test_cutouts_are_kept_for_later_shorts(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import footage, space
    calls = []

    def nasa(name, folder, used=(), query=None, accept=None, most=4, body=False):
        calls.append(query)
        p = _body(Path(folder) / "moon.jpg")
        return (p, {"id": "nasa_m", "title": "Full Moon"}) if accept(p) is not None else (None, "no")
    monkeypatch.setattr(footage, "_nasa_photo", nasa)
    monkeypatch.setattr(space, "store", lambda: tmp_path)
    png, info = space.cutout("moon")
    assert png.exists() and info["title"] == "Full Moon" and calls == ["full moon"]
    assert json.loads((tmp_path / "moon.json").read_text())["id"] == "nasa_m"
    assert space.cutout("moon")[0] == png and calls == ["full moon"]          # no second download


# ---------- 4: counting lines drawn exactly ----------

def test_count_lines_are_read():
    from studio import space
    assert space.count_of("11 Moons each as wide as the US.") == \
        {"n": 11, "thing": "moon", "ref": "US", "ref_body": "", "each": True}
    got = space.count_of("Eleven Earths would fit side by side across Jupiter, and more")
    assert (got["n"], got["thing"], got["ref_body"], got["each"]) == (11, "earth", "jupiter", False)
    assert space.count_of("Three possible moons bigger than Earth") is None
    assert space.count_of("You'd need 1,300 Earths to fill Jupiter.") is None         # too many to show
    assert space.count_of("11 cars each as wide as the US.") is None                  # only bodies are counted


def test_count_picture_has_exactly_n_bodies(fake_cutouts, tmp_path):
    from studio import space
    out, infos = space.draw_count(space.count_of("Eleven Earths fit across Jupiter!"), tmp_path / "c.png", 1)
    assert fake_cutouts == ["earth", "jupiter"] and len(infos) == 2
    a = np.asarray(Image.open(out).convert("RGB")).astype(int)
    row = a[int(0.42 * space.H)]
    blue = (row[:, 2] > row[:, 0] + 60).astype(int)                 # Earths are blue, Jupiter is grey here
    assert int((np.diff(blue) == 1).sum()) + int(blue[0]) == 11
    out, _ = space.draw_count(space.count_of("25 Moons lined up across the Pacific."), tmp_path / "d.png", 1)
    assert Image.open(out).size == (1080, 1920)


# ---------- 5: long real-photo scenes get extra shots (crops of the photo) ----------

def test_photo_scenes_get_crops_and_crops_are_never_painted(monkeypatch, tmp_path):
    from studio import art, engines
    photo = tmp_path / "framed.png"
    Image.new("RGB", (1080, 1920), (90, 90, 90)).save(photo)
    scenes = [{"art": "the Moon", "shots": [{"art": "the Moon"}]}, {"art": "a bed"}]
    raws = {0: photo, 1: tmp_path / "art.png"}
    scenes2, crops = art.photo_shots(scenes, raws, [9.0, 9.0], {0: {}}, tmp_path)
    assert len(scenes2[0]["shots"]) == 4 and sorted(crops) == [(0, 1), (0, 2), (0, 3)]
    assert all(Path(p).exists() and Image.open(p).size == (1080, 1920) for p in crops.values())
    assert scenes2[1] is scenes[1]                                   # not a photo scene: left to fill_shots
    assert art.photo_shots(scenes, raws, [2.0, 9.0], {0: {}}, tmp_path)[1] == {}    # short scene: none
    jobs = []
    monkeypatch.setattr(engines, "run", lambda *a, **k: jobs.append(a[2]) or {"images": []})
    monkeypatch.setattr(art, "object_refs", lambda *a, **k: {})
    art.shot_pictures(1, scenes2, "hud")
    assert not jobs                                                  # crops are never sent to the picture model


def test_better_pictures_flag_turns_fixes_on_for_one_run():
    from studio import __main__ as cli, art, space
    assert not space.bodies_on() and not space.count_on()
    assert cli._better(["sample", "--better-pictures"])
    assert space.bodies_on() and space.count_on() and not art.skip_sharpen()
    src = Path(cli.__file__).read_text()
    assert "short_{style}{tag}.mp4" in src and '"_better"' in src


def test_video_87_follow_ups_pronoun_label_puffy_planet_and_full_opening(fake_cutouts, tmp_path):
    from studio import space
    got = space.count_of("That's 11 Moons each as wide as it.")
    assert got["n"] == 11 and got["ref"] == ""                        # no "THE IT" label
    assert space.scene_bodies({"art": "a puffy planet beside Earth in space"})[0] == ("neptune", False)
    out, _ = space.draw_bodies([("moon", True)], tmp_path / "o.png", opening=True)
    a = np.asarray(Image.open(out).convert("L"))
    assert a[int(0.62 * space.H)].max() > 100                         # the lower half isn't empty black


def test_video_87_second_follow_ups_line_kind_hills_and_low_opening(fake_cutouts, tmp_path):
    from studio import space
    sb = space.scene_bodies
    assert sb({"art": "a pale planet floating in space"}, "and seem puffy, barely heavier than Earth") == \
        [("neptune", False)]
    assert sb({"art": "the red planet in space"}, "puffy") == [("mars", False)]          # said red: stays red
    assert sb({"art": "a giant planet with three moons circling it above a grassy hill"}) == \
        [("jupiter", False), ("moon", False)]
    assert sb({"art": "a grassy hill at dusk with a planet in the sky"}) == []           # the place comes first
    assert sb({"art": "an astronaut on a hill looking at a planet"}) == []
    out, _ = space.draw_bodies([("earth", True), ("moon", True)], tmp_path / "o.png", opening=True)
    a = np.asarray(Image.open(out).convert("L"))
    assert a[int(0.9 * space.H)].max() > 100 and a[int(0.75 * space.H)].mean() > 60     # lower third filled
