"""A named spacecraft is shown as itself, never by its launch rocket (Shorts 118 and 124; Connor's yes 2026-12-22)."""
import urllib.parse

import numpy as np
import pytest
from PIL import Image, ImageDraw

from studio import art, craft, footage, video

SC = {"real": "Voyager 1", "art": "Voyager 1 sails through starry space, its huge white dish gleaming",
      "picture": {"thing": "Voyager 1 spacecraft with its huge round white dish antenna"}}


def _item(nid, title, about=""):
    return {"href": f"m/{nid}", "data": [{"nasa_id": nid, "title": title, "description": about, "media_type": "image"}]}


ITEMS = [_item("PIA21747", "Voyager 1 Launch", "Voyager 1 lifts off on a Titan rocket."),
         _item("PIA04495", "Artist Concept of Voyager", "This artist's concept shows the spacecraft."),
         _item("PIA17462", "Voyager 1 Entering Interstellar Space (Artist Concept)", "An artist's concept."),
         _item("PIA00001", "Voyager 2 at Neptune (Artist Concept)", "An artist's concept."),
         _item("PIA00002", "Voyager 1 Image of Jupiter", "Jupiter seen by Voyager 1."),
         _item("PIA17033", "Voyagers in the Heliosheath Cropped", "An artist's concept."),
         _item("PIA15173", "Voyager 1 Encounters Stagnation Region Artist Concept", "An artist's concept."),
         _item("PIA00003", "Voyager and a Glowing Bubble", "Illustration of the heliosphere.")]


@pytest.fixture
def nasa(monkeypatch, tmp_path):
    craft._found.clear()
    monkeypatch.setattr(footage, "_nasa_get", lambda url: {"collection": {"items": ITEMS}})

    def file(c, folder, dark_ok=False):
        p = tmp_path / f"{c['id']}.jpg"
        Image.new("RGB", (900, 1600), (90, 90, 90)).save(p)
        return p
    monkeypatch.setattr(footage, "nasa_file", file)
    monkeypatch.setattr(art, "fit_on", lambda: True)
    n = len(craft.SHOWS)
    monkeypatch.setattr(art, "clip_scores", lambda ps, ts: [
        [0.1] * n + [0.3] * (len(ts) - n) if "PIA00003" in str(p) else [0.3] * n + [0.1] * (len(ts) - n) for p in ps])
    yield tmp_path
    craft._found.clear()


def test_each_voyager_scene_gets_its_own_view_of_the_probe(nasa, monkeypatch):
    monkeypatch.setattr(footage, "photo", lambda *a, **k: (nasa / "l.jpg", {"id": "nasa_PIA21747", "title": "Voyager 1 Launch"}))
    used, got = set(), []
    for _ in range(3):
        path, info = craft.photo(SC, "Voyager 1", nasa, used=used)
        got.append(info["id"] if path else info)
        if path:
            used.add(info["id"])
            assert info["drawn"] and "Illustration" in info["credit"]
    assert set(got[:2]) == {"nasa_PIA04495", "nasa_PIA17462"} and got[2] == "only a launch photo of Voyager 1"


def test_a_launch_scene_or_a_place_is_looked_up_as_before(nasa, monkeypatch):
    asked = []
    monkeypatch.setattr(footage, "photo", lambda name, *a, **k: (asked.append(name), (None, "none"))[1])
    craft.photo({"real": "Voyager 1", "art": "the rocket carrying Voyager 1 climbs"}, "Voyager 1", nasa)
    craft.photo({"real": "Grand Canyon", "art": "the canyon at dusk"}, "Grand Canyon", nasa)
    assert asked == ["Voyager 1", "Grand Canyon"]


def test_titles():
    assert craft.titled("Artist Concept of Voyager", "Voyager 1") and craft.titled("Voyager 1 in Space", "Voyager 1")
    assert not craft.titled("Voyager 2 at Neptune", "Voyager 1") and not craft.titled("Cassini at Saturn", "Voyager 1")
    assert craft.is_probe(SC) and not craft.is_probe({"real": "Saturn", "art": "Saturn seen from a probe"})


def test_a_blue_sun_is_never_used_whatever_the_scene_names(monkeypatch, tmp_path):
    monkeypatch.setattr(art, "fit_on", lambda: False)
    blue, warm = tmp_path / "b.png", tmp_path / "w.png"
    Image.new("RGB", (64, 64), (70, 90, 150)).save(blue)
    Image.new("RGB", (64, 64), (250, 190, 60)).save(warm)
    info = {"title": "Full disk view of the sun June 21, 2010"}
    scenes = {0: {"real": "Sun"}, 1: {"real": "Voyager 1"}, 2: {"real": "Neptune"}}
    got = video._photos_that_fit(scenes, {0: (blue, info), 1: (blue, info), 2: (blue, {"title": "Neptune"})})
    assert set(got) == {2}
    assert 0 in video._photos_that_fit(scenes, {0: (warm, info)})


def test_a_checked_spacecraft_picture_is_not_turned_down_later(monkeypatch, tmp_path):
    monkeypatch.setattr(art, "fit_on", lambda: True)
    monkeypatch.setattr(art, "clip_scores", lambda ps, ts: [[0.0] * len(ts) for _ in ps])
    p = tmp_path / "v.png"
    Image.new("RGB", (64, 64), (90, 90, 90)).save(p)
    got = video._photos_that_fit([SC, SC], {0: (p, {"shows": "craft"}), 1: (p, {"title": "Voyager 1"})})
    assert set(got) == {0}


def _probe_on_space(p, box, size=(1200, 900), level=70, strip=0):
    im = Image.new("RGB", size, (4, 4, 6))
    d = ImageDraw.Draw(im)
    for y in range(box[1], box[3], 12):
        d.rectangle((box[0], y, box[2], y + 6), fill=(level, level, level))
    if strip:
        d.rectangle((0, size[1] - strip, size[0], size[1]), fill=(255, 255, 255))
    im.save(p)
    return p


def test_a_dim_probe_at_the_side_is_centred_brought_closer_and_lit(tmp_path):
    p = _probe_on_space(tmp_path / "p.png", (150, 300, 400, 560))
    out = craft.fill_frame(p, tmp_path / "o.jpg")
    im = Image.open(out)
    assert abs(im.width / im.height - 9 / 16) < 0.01
    a = np.asarray(im.convert("L"))
    xs = np.nonzero(a.max(0) > 60)[0]
    assert xs[0] > 5 and xs[-1] < im.width - 5 and a.max() > 110      # all of it in the picture, brighter than 70


def test_the_white_caption_strip_is_cut_off(tmp_path):
    im = Image.open(craft.fill_frame(_probe_on_space(tmp_path / "p.png", (400, 200, 900, 600), strip=24), tmp_path / "o.jpg"))
    assert np.asarray(im.convert("L"))[-1].max() < 60


def test_a_photo_of_a_rover_in_a_bright_room_is_left_alone(tmp_path):
    Image.new("RGB", (900, 700), (200, 200, 190)).save(tmp_path / "r.png")
    assert Image.open(craft.fill_frame(tmp_path / "r.png", tmp_path / "o.jpg")).size == (900, 700)


def test_printed_labels_are_refused_but_a_hull_name_or_a_wall_sign_is_not(monkeypatch, tmp_path):
    from studio import screentext
    p = tmp_path / "x.png"
    Image.new("RGB", (1000, 1000)).save(p)
    monkeypatch.setattr(screentext, "mode", lambda: "block")
    monkeypatch.setattr(screentext, "available", lambda: True)

    def reads(*lines):
        monkeypatch.setattr(screentext, "ocr", lambda path: [(t, (0, 0, w, 20), 0.99) for t, w in lines])
    reads(("Stagnation region", 120), ("Inner edge", 90))
    assert craft.labelled(p, drawn=True)
    reads(("NASA", 80), ("United States", 200))
    assert not craft.labelled(p, drawn=True)
    reads(("S/C POWER", 90), ("CASSINI", 70), ("BLDG. 179", 80))
    assert not craft.labelled(p, drawn=False)
    reads(("UBBLE SPACE TELESC", 950))
    assert craft.labelled(p, drawn=False)


def test_a_map_that_only_just_looks_like_a_spacecraft_is_refused(monkeypatch):
    n, m = len(craft.SHOWS), len(craft.NOT_SHOWS)
    monkeypatch.setattr(art, "fit_on", lambda: True)
    monkeypatch.setattr(art, "clip_scores", lambda ps, ts: [[0.31] * n + [0.256] * m, [0.28] * n + [0.202] * m])
    assert craft._that_show_it([("map", {}, True), ("rover", {}, False)]) == [("rover", {})]


def test_credits():
    assert not footage.not_nasas("the mirror. credit: nasa/chris gunn") and not footage.not_nasas("image credit: nasa/jpl-caltech")
    assert not footage.not_nasas("no credit line")
    assert footage.not_nasas("credit: spacex") and footage.not_nasas("credit: nasa/northrop grumman/ball")


def test_the_dark_picture_rule_keeps_a_probe_on_black_space(monkeypatch, tmp_path):
    from studio import picfix
    monkeypatch.setattr(picfix, "dark", lambda p: 0.6)
    p = tmp_path / "v.png"
    p.write_bytes(b"x")
    raws, photos, used = {0: p}, {0: {"id": "a", "shows": "craft", "painted": str(p)}}, {}
    picfix.fix_dark(1, [SC], [""], raws, photos, used, "hud")
    assert 0 in photos and not used


def test_the_plain_name_is_searched_only_when_nothing_else_was_found(nasa, monkeypatch):
    asked = []

    def get(url):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["q"][0]
        asked.append(q)
        webb = [_item("e000349", "James Webb Space Telescope Mirror Seen in Full Bloom")] if q == "James Webb Space Telescope" else []
        return {"collection": {"items": ITEMS + webb}}
    monkeypatch.setattr(footage, "_nasa_get", get)
    assert [i["id"] for _, i in craft.views("James Webb Space Telescope", nasa)] == ["nasa_e000349"]
    asked.clear()
    assert craft.views("Voyager 1", nasa) and "Voyager 1" not in asked


def _struts(p):
    """A lit truss with thin black gaps: what the missing-lines test sees in a brightened Voyager view."""
    a = np.full((1920, 1080, 3), 4, np.uint8)
    a[600:1200, 200:900] = 180
    a[600:1200:12, 200:900] = 0
    Image.fromarray(a).save(p)
    return p


def test_a_brightened_view_is_framed_and_a_refused_photo_is_followed_by_the_next(monkeypatch, tmp_path):
    p = _struts(tmp_path / "v.png")
    with pytest.raises(ValueError):
        art.framed_photo(p, tmp_path / "o.png")
    ok = tmp_path / "ok.png"
    Image.new("RGB", (1080, 1920), (90, 90, 90)).save(ok)
    offers = [(p, {"id": "a"}), (ok, {"id": "b"})]
    monkeypatch.setattr(craft, "photo", lambda sc, name, f, used=(), opening=False:
                        next((o for o in offers if o[1]["id"] not in used), (None, "none")))
    used = set()
    out, info = video._framed_next(SC, "Voyager 1", tmp_path, 1, used)
    assert out and info["id"] == "b" and used == {"a", "b"}
    offers[:] = [(p, {"id": "c", "shows": "craft"})]
    assert video._framed_next(SC, "Voyager 1", tmp_path, 1, set())[1]["id"] == "c"


def test_the_planet_step_leaves_a_spacecraft_picture_alone(monkeypatch, tmp_path):
    from studio import space
    monkeypatch.setattr(space, "bodies_on", lambda: True)
    monkeypatch.setattr(space, "count_on", lambda: False)
    monkeypatch.setattr(space, "pair", lambda sc: None)
    monkeypatch.setattr(space, "scene_bodies", lambda sc, line: [("sun", True)])
    drawn = []
    monkeypatch.setattr(space, "draw_bodies", lambda *a, **k: (drawn.append(1), (None, "x"))[1])
    raws = {0: "a.png", 1: "b.png"}
    space.apply(1, [SC, SC], ["173 times farther than the Sun."] * 2, raws, {0: {"shows": "craft"}}, {}, tmp_path)
    assert len(drawn) == 1                                    # only scene 2, which has no spacecraft picture


def test_the_probe_replaces_its_launch_rocket_unless_the_line_is_about_the_launch():
    sc = {"type": "headline", "text": "A seventies probe", "real": "Voyager 1 launch", "art": "Voyager 1's rocket climbing",
          "picture": {"thing": "rocket"}, "shots": [{"art": "rocket"}]}
    got = craft.not_its_rocket(sc, "It's a seventies space probe beyond the planets.")
    assert got["real"] == "Voyager 1" and craft.is_probe(got) and "picture" not in got and got["text"] == sc["text"]
    assert craft.not_its_rocket(sc, "It launched in 1977.") is sc
    falcon = {"real": "Falcon 9 rocket", "art": "a rocket"}
    assert craft.not_its_rocket(falcon, "It is taller than a house.") is falcon


def test_a_crowd_is_only_drawn_of_things_it_has_a_picture_for():
    trips = {"type": "crowd", "value": 173, "label": "sunlight trips in one day", "icon": "ball", "art": "a balcony"}
    assert video.real_crowd(trips, "173 of those trips fill a day.") == {
        "type": "number", "value": 173, "unit": "", "label": "sunlight trips in one day", "art": "a balcony"}
    you = {"type": "crowd", "value": 7000, "label": "", "icon": "person"}
    assert video.real_crowd(you, "It weighs more than 7,000 of you.") is you
    whales = {"type": "crowd", "value": 30, "label": "blue whales", "icon": "whale"}
    assert video.real_crowd(whales, "") is whales
