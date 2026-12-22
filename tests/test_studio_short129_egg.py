"""Short 129 (boiling an egg, 2026-12-22): both egg pictures failed their checks and the scenes showed Earth instead."""
from studio import art, footage, photofirst, picfix, video

EGG = "One brown egg boiling in a small steel saucepan of bubbling water on a kitchen stove, soft morning light"


def test_searches_name_the_things_and_get_shorter():
    assert photofirst.searches(EGG) == ["egg boiling steel saucepan", "egg boiling steel", "egg boiling"]
    assert photofirst.searches("Soft-boiled egg in a white egg cup, toast beside it")[0] == "soft-boiled egg cup"
    for no in ("two identical sunlit Earths side by side", "an egg as big as a car", "Voyager 1, a space probe", "", None):
        assert photofirst.searches(no) == []


def _pixabay(monkeypatch, good):
    asked = []

    def photo(key, query, folder, used=()):
        asked.append(query)
        return (folder / f"{query}.jpg", {"id": f"pixabay_{query}"}) if f"pixabay_{query}" not in used else (None, "no more")
    monkeypatch.setattr(photofirst, "pixabay_photo", photo)
    monkeypatch.setattr(photofirst, "on", lambda: True)
    monkeypatch.setattr(footage, "photos_on", lambda: True)
    monkeypatch.setattr(footage, "commons_on", lambda: False)
    monkeypatch.setattr(art, "framed_photo", lambda src, out, info=None, thing="", **k: out)
    monkeypatch.setattr(video, "_photos_that_fit", lambda scenes, cands: {
        k: c for k, c in cands.items() if c[1]["id"] == good})
    return asked


def test_a_failed_everyday_picture_becomes_a_real_photo_of_it(monkeypatch, tmp_path):
    asked = _pixabay(monkeypatch, "pixabay_egg boiling steel")
    scenes, raws, photos = [{"art": EGG, "shots": [{}, {}]}], {0: "broken.png"}, {}
    assert video._photo_instead(129, scenes, 0, raws, photos, tmp_path, any_thing=True)
    assert asked[0] == "egg boiling steel saucepan" and photos[0]["id"] == "pixabay_egg boiling steel"
    assert str(raws[0]).endswith("_hd.png") and len(scenes[0]["shots"]) == 1


def test_no_photo_that_fits_changes_nothing(monkeypatch, tmp_path):
    _pixabay(monkeypatch, "none of them")
    raws, photos = {0: "broken.png"}, {}
    assert not video._photo_instead(129, [{"art": EGG}], 0, raws, photos, tmp_path, any_thing=True)
    assert raws == {0: "broken.png"} and photos == {}


def test_a_failing_scene_looks_for_its_own_photo_before_borrowing(monkeypatch):
    monkeypatch.setattr(picfix, "keep_failing", lambda: False)
    monkeypatch.setattr(picfix, "prepaint", lambda *a, **k: None)
    monkeypatch.setattr(picfix, "redo", lambda *a, **k: ("earth.png", "another picture"))

    def photo(video_id, scenes, k, raws, photos, folder, any_thing=False):
        if k:
            return False
        raws[k], photos[k] = "egg.jpg", {"id": "e", "painted": "broken.png"}
        return True
    monkeypatch.setattr(video, "_photo_instead", photo)
    raws, photos, used = {0: "broken.png", 1: "bad.png"}, {}, {}
    picfix.replace_failing(129, [{"art": EGG}, {"art": "x"}], ["a", "b"], raws, photos, {0: "broken", 1: "broken"}, used, "hud")
    assert raws == {0: "egg.jpg", 1: "earth.png"} and "painted" not in photos[0]
    assert used["failing_replaced"].startswith("1 (a real photo of its own thing)")
