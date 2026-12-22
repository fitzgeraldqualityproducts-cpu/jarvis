"""Short 129 (boiling an egg, 2026-12-22): both egg pictures failed their checks and the scenes showed Earth instead."""
from studio import art, footage, photofirst, picfix, video

EGG = "One brown egg boiling in a small steel saucepan of bubbling water on a kitchen stove, soft morning light"


def test_searches_name_the_things_and_get_shorter():
    assert photofirst.searches(EGG) == ["egg boiling steel saucepan", "egg boiling steel", "egg boiling"]
    assert photofirst.searches("Soft-boiled egg in a white egg cup, toast beside it")[0] == "soft-boiled egg cup"
    for no in ("two identical sunlit Earths side by side", "an egg as big as a car", "Voyager 1, a space probe", "", None):
        assert photofirst.searches(no) == []


def _pixabay(monkeypatch, tmp_path, tags, scores, upright=()):
    """tags: {photo id: its tags}, in Pixabay's order; scores: {photo id: what the picture check says}."""
    def photo(key, query, folder, used=(), upright=False, tall=tuple(upright)):
        n = next((n for n in tags if n not in used and (n in tall or not upright)), None)
        return (tmp_path / f"{n}.jpg", {"id": n, "title": f"{key} ({tags[n]})"}) if n else (None, "no more")
    monkeypatch.setattr(photofirst, "pixabay_photo", photo)
    monkeypatch.setattr(photofirst, "on", lambda: True)
    monkeypatch.setattr(footage, "photos_on", lambda: True)
    monkeypatch.setattr(footage, "commons_on", lambda: False)
    monkeypatch.setattr(art, "fit_on", lambda: True)
    monkeypatch.setattr(art, "framed_photo", lambda src, out, info=None, side=None, **k: info.update(kept=0.4, side=side))
    monkeypatch.setattr(art, "clip_scores", lambda ps, texts: [
        [scores[p.name.split("_")[2]] + (0.03 if "_80_" in p.name else 0.01 if "_20_" in p.name else 0)] for p in ps])


def test_a_failed_everyday_picture_becomes_the_photo_that_shows_it_best(monkeypatch, tmp_path):
    _pixabay(monkeypatch, tmp_path, {"soup": "soup, food", "pan": "egg, saucepan", "best": "boiling egg"},
             {"pan": 0.27, "best": 0.35})                      # soup is never even scored: its tags name no egg
    scenes, raws, photos = [{"art": EGG, "shots": [{}, {}]}], {0: "broken.png"}, {}
    assert video._photo_instead(129, scenes, 0, raws, photos, tmp_path, any_thing=True)
    assert photos[0]["id"] == "best" and photos[0]["frame"]["side"] == 0.8       # and the part of it that shows it best
    assert raws[0].name == "framed_01_best_80_hd.png" and len(scenes[0]["shots"]) == 1


def test_an_upright_photo_goes_before_a_wide_one_that_scores_higher(monkeypatch, tmp_path):
    tags, scores = {"wide": "egg", "tall": "egg"}, {"wide": 0.35, "tall": 0.3}
    _pixabay(monkeypatch, tmp_path, tags, scores, upright=["tall"])
    assert video._everyday_photo({"art": EGG}, 0, tmp_path, set())[1]["id"] == "tall"
    scores["tall"] = 0.2                                       # it doesn't show the scene: the wide one after all
    assert video._everyday_photo({"art": EGG}, 0, tmp_path, set())[1]["id"] == "wide"


def test_a_black_and_white_photo_is_not_used(tmp_path):
    from PIL import Image
    Image.effect_noise((300, 400), 60).convert("RGB").save(tmp_path / "grey.jpg")
    colour = Image.effect_noise((300, 400), 60).convert("RGB")
    colour.paste((200, 40, 30), (100, 100, 200, 200))
    colour.save(tmp_path / "colour.jpg")
    assert photofirst.colourless(tmp_path / "grey.jpg") and not photofirst.colourless(tmp_path / "colour.jpg")


def test_a_side_crop_that_wins_narrowly_loses_to_the_middle(monkeypatch, tmp_path):
    _pixabay(monkeypatch, tmp_path, {"jar": "egg"}, {"jar": 0.3})
    monkeypatch.setattr(art, "clip_scores", lambda ps, texts: [[0.3 if "_50_" in p.name else 0.31] for p in ps])
    assert video._everyday_photo({"art": EGG}, 0, tmp_path, set())[1]["frame"]["side"] == 0.5


def test_a_photo_that_only_nearly_fits_is_not_used(monkeypatch, tmp_path):
    _pixabay(monkeypatch, tmp_path, {"legs": "child, egg"}, {"legs": 0.22})
    raws, photos = {0: "broken.png"}, {}
    assert not video._photo_instead(129, [{"art": EGG}], 0, raws, photos, tmp_path, any_thing=True)
    assert raws == {0: "broken.png"} and photos == {}
    monkeypatch.setattr(art, "fit_on", lambda: False)                             # no picture check: no photo either
    assert not video._photo_instead(129, [{"art": EGG}], 0, raws, photos, tmp_path, any_thing=True)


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


def test_the_ending_goes_back_to_the_openings_own_thing():
    cup = "Soft-boiled egg in a white egg cup, top cut open showing runny yolk"
    scenes = [{"art": EGG}, {"art": "Earth"}, {"art": cup}]
    raws, photos = {0: "pan", 1: "earth", 2: "cup"}, {2: {"source": "pixabay"}}
    assert not video.end_on_peak(scenes, raws, photos, 1) and raws[2] == "cup"
    scenes[2]["art"] = "a birthday cake with lit candles"                         # not what the Short opened on
    assert video.end_on_peak(scenes, raws, photos, 1) and raws[2] == "earth"
    raws, photos, scenes[2]["art"] = {0: "pan", 1: "earth", 2: "painted cup"}, {}, cup      # only a real photo stays
    assert video.end_on_peak(scenes, raws, photos, 1)


def test_a_rulers_end_labels_are_never_cut_inside_a_word():
    from studio import edit
    ov = edit.overlay({"type": "measure", "from": "Earth at the start", "to": "Earth seven minutes later", "value": "8,000",
                       "unit": "miles"})
    assert ov["to"] == "Earth seven minutes later" and ov["from"] == "Earth at the start"
    assert edit.whole_words("Earth seven minutes later", 18) == "Earth seven" and edit.whole_words("Supercalifragilistic", 5) == "Super"
