"""A named spacecraft is shown as itself, never by its launch rocket (Shorts 118 and 124; Connor's yes 2026-12-22)."""
import pytest
from PIL import Image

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
         _item("PIA00003", "Voyager Heliosphere Chart", "Illustration of the heliosphere.")]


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
