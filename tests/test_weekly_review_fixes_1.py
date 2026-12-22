"""Weekly failure review, 2026-12-20 (Connor picked 1 and 2): tidy on-screen words, and hard-to-draw subjects keep
their checked picture instead of new unchecked paintings."""
from PIL import Image

from test_studio_foundation import studio_home  # noqa: F401


def test_no_leftover_counter_on_a_scene_without_a_number():
    from studio import video
    h = video.huds([{"type": "number", "value": "44", "unit": "times", "label": "map lights up"},
                    {"type": "headline", "text": "Now count along"}],
                   ["The map lights up 44 times.", "Now count along out loud."])
    assert h[0]["value"] == "44 times" and h[1] is None


def test_a_label_that_only_repeats_the_caption_is_dropped_but_the_number_stays():
    from studio import video
    hs = [{"label": "THE HOOK"}, {"label": "SWITCHES", "value": "28 billion"}, {"label": "SECONDS EACH", "value": "1"}]
    out = video.no_echo_labels(hs, ["Hook line", "Apple's M4 has 28 billion switches.", "Flip one a second."])
    assert out[0]["label"] == "THE HOOK"                       # the hook is hook_header's job
    assert out[1]["label"] == "" and out[1]["value"] == "28 billion"
    assert out[2]["label"] == "SECONDS EACH"                   # "each" is never said: kept


def test_a_bare_number_gets_its_unit_from_the_line():
    from studio import video
    line = "Light only gets about four inches before the chip ticks again."
    assert video.with_unit("About four", line) == "About four inches"
    assert video.with_unit("ABOUT FOUR", line) == "ABOUT FOUR INCHES"
    assert video.with_unit("About four", "About four of them sleep.") == "About four"   # "of" isn't a unit
    assert video.with_unit("Four inches", line) == "Four inches"
    h = video.huds([{"type": "number", "value": "About four", "label": "light per tick"}], [line])
    assert h[0]["value"] == "About four inches"


def test_hard_subjects_get_crops_of_their_checked_picture(studio_home, tmp_path):  # noqa: F811
    from studio import art
    pic = tmp_path / "jet.png"
    Image.new("RGB", (64, 112), (90, 120, 200)).save(pic)
    scenes = [{"art": "a jet airliner at cruising height", "shots": [{"art": "a jet"}, {"art": "close-up of the jet wing"},
                                                                    {"art": "the jet from below"}]},
              {"art": "a frozen lake at dawn", "shots": [{"art": "lake"}, {"art": "ice close up"}]}]
    out, crops = art.hard_shot_crops(scenes, {0: pic, 1: pic}, {}, tmp_path)
    assert sorted(crops) == [(0, 1), (0, 2)] and all(p.exists() for p in crops.values())
    assert all(sh.get("crop") for sh in out[0]["shots"][1:])
    assert out[1] == scenes[1]                                  # a lake draws fine: still painted
    # a scene with a real photo is photo_shots' job
    assert art.hard_shot_crops(scenes, {0: pic}, {0: {"query": "jet"}}, tmp_path)[1] == {}


def test_a_swapped_picture_gets_crops_not_new_paintings(studio_home, tmp_path):  # noqa: F811
    """Short 94 (2026-12-21): the check swapped scene 4's picture, then its extra shot was painted from the turned-down
    words, unchecked: lightning crawling along a wooden table."""
    from studio import art, config
    pic = tmp_path / "storm.png"
    Image.new("RGB", (64, 112), (40, 50, 90)).save(pic)
    sc = {"art": "a storm over a field", "shots": [{"art": "a storm"}]}
    for mode in ("crop", "paint"):                             # also when hard subjects are painted the old way
        config.set_values(hard_shots=mode)
        filled = art.fill_shots([dict(sc, swapped=True), sc], [6, 6], every=2)
        out, crops = art.hard_shot_crops(filled, {0: pic, 1: pic}, {}, tmp_path)
        assert crops and {i for i, _ in crops} == {0} and all(sh.get("crop") for sh in out[0]["shots"][1:])
        assert out[1] == filled[1] and len(out[1]["shots"]) > 1


def test_the_check_marks_the_scenes_it_swaps(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import finalreview, video
    monkeypatch.setattr(video, "NO_CLAUDE", False)
    monkeypatch.setattr(video, "recheck_on", lambda: False)
    monkeypatch.setattr(finalreview, "stills_check", lambda *a, **k: {"bad": {1: "impossible"}, "problems": [], "instead": {}})
    old = tmp_path / "painted.png"
    Image.new("RGB", (64, 112), (90, 50, 90)).save(old)
    scenes = [{"art": "a"}, {"art": "b", "shots": [{"art": "b"}, {"art": "b2"}]}]
    raws, photos = {0: old, 1: tmp_path / "photo.png"}, {1: {"painted": old}}
    video._stills_check(1, scenes, ["x", "y"], raws, photos, tmp_path, {}, {})
    assert "swapped" not in scenes[0] and scenes[1]["swapped"] and len(scenes[1]["shots"]) == 1 and raws[1] == old


def test_impossible_nature_counts_as_a_picture_fault():
    from studio import picfix
    fr = {"frame_lines": [None, 0, 1], "problems": [
        {"frame": 3, "severity": "major", "issue": "A bolt crawls along a table. Real lightning doesn't do that"}]}
    assert list(picfix.flagged(fr, 2)) == [1]


def test_the_old_way_is_one_setting_away(studio_home, tmp_path):  # noqa: F811
    from studio import art, config
    config.set_values(hard_shots="paint")
    scenes = [{"art": "a jet", "shots": [{"art": "a jet"}, {"art": "the jet wing"}]}]
    assert art.hard_shot_crops(scenes, {0: tmp_path / "x.png"}, {}, tmp_path) == (scenes, {})


def test_lookalikes_never_repaint_a_hard_subject(studio_home, monkeypatch):  # noqa: F811
    from studio import art, picfix
    monkeypatch.setattr(picfix, "lookalike_on", lambda: True)
    monkeypatch.setattr(picfix, "lookalike_runs", lambda raws, seconds: [[0, 1, 2]])
    asked = []
    monkeypatch.setattr(art, "repaint", lambda vid, sc, ln, which, look: (asked.append(which), ({}, ""))[1])
    scenes = [{"art": "a jet"}, {"art": "the jet again"}, {"art": "a jet"}]
    used = {}
    assert picfix.fix_lookalikes(1, scenes, ["a", "b", "c"], {0: "a", 1: "b", 2: "c"}, {}, used) == []
    assert asked == [] and "kept" in used["lookalikes"]


def test_the_stills_check_calls_warped_machines_major():
    import inspect
    from studio import finalreview
    src = inspect.getsource(finalreview.stills_check)
    assert "melted, warped, stretched, doubled or fused is always \"major\"" in src


def test_a_scene_borrows_a_picture_that_shows_it_never_the_answers(monkeypatch, tmp_path):
    """Short 85 (2026-12-21): "It's 93 million miles" borrowed the birthday cake of the "age 14" answer."""
    from studio import art, picfix
    scenes = [{"art": "the Sun over a city"}, {"art": "a hallway"}, {"art": "the Sun far from the Earth"},
              {"art": "a baby in a crib"}, {"art": "a girl with a birthday cake", "peak": True}]
    good = {0: "sun.png", 1: "hall.png", 3: "crib.png", 4: "cake.png"}
    seen = []

    def clip(fits):
        monkeypatch.setattr(art, "CLIP_SCORE", lambda ims, ts: seen.append(ts) or [[fits[i]] for i in ims])
    clip({"sun.png": .30, "hall.png": .12, "crib.png": .11, "cake.png": .13})
    assert art.lendable(scenes, good, 2) == {0: "sun.png"} and seen[0] == ["the Sun far from the Earth"]
    clip({"sun.png": .24, "hall.png": .24, "crib.png": .23, "cake.png": .13})          # as good without the opening
    assert art.lendable(scenes, good, 2) == {1: "hall.png", 3: "crib.png"}
    clip({"sun.png": .11, "hall.png": .12, "crib.png": .11, "cake.png": .13})          # nothing shows it
    assert art.lendable(scenes, good, 2) == {1: "hall.png"}
    assert art.lendable(scenes, {3: "crib.png", 4: "cake.png"}, 2) == {3: "crib.png"}
    assert art.lendable(scenes, {4: "cake.png"}, 2) == {4: "cake.png"}      # better than a blank
    # a planet drawn small on black space is dark by nature: it keeps its picture
    monkeypatch.setattr(picfix, "dark", lambda p: .7)
    raws, used = {2: "space_03.png"}, {}
    assert picfix.fix_dark(1, scenes, [""] * 5, raws, {2: {"drawn": True}}, used, "hud") == [] and not used


def test_a_big_number_is_written_the_way_it_is_said():
    from studio import rules, screenplan
    line = "It's 93 million miles; sound travels 761 miles an hour."
    got = rules.spoken_scale(line, {"type": "measure", "value": "93,000,000", "unit": "miles"})
    assert got["value"] == "93 million" and got["unit"] == "miles"
    assert rules.spoken_scale(line, {"value": 93000000})["value"] == "93 million"
    assert rules.spoken_scale(line, {"value": "761"})["value"] == "761"
    assert rules.spoken_scale("93,000,000 miles", {"value": "93,000,000"})["value"] == "93,000,000"
    assert screenplan.numbers("93 million miles") == screenplan.numbers("93,000,000 miles") == {"93000000"}
    assert screenplan.numbers("1.5 billion") == {"1500000000"} and screenplan.numbers("Voyager 1 messages") == set()
    assert not screenplan.twice("93 million miles", "It's 93 million miles")            # the number hold, as before
    assert screenplan.twice("the Sun: 93 million miles", "It's 93,000,000 miles away")


def test_a_number_in_words_is_the_same_number():
    """Short 116 (2026-12-22): "ABOUT 100 ELEPHANTS" over the caption "about a hundred elephants!", "1,000,000,000 m³"
    over "a billion cubic meters", and "Half a gram" shown before the voice said it."""
    from studio import rules, screenplan as sp
    assert sp.numbers("about a hundred elephants!") == {"100"} and sp.numbers("a billion cubic meters") == {"1000000000"}
    assert sp.numbers("Half a gram") == {"0.5"} and sp.numbers("eleven hundred flashes") == {"1100"}
    assert sp.numbers("a few hundred, half of them, one of them") == set()
    assert sp.twice("ABOUT 100 ELEPHANTS", "about a hundred elephants!")
    assert sp.twice("WATER IN A CLOUD Half a gram", "half a gram per cubic meter")       # the label goes...
    assert not sp.twice("Half a gram", "half a gram per cubic meter")                    # ...and the number may stay
    got = rules.spoken_scale("That cube holds a billion cubic meters.", {"value": "1,000,000,000 m³"})
    assert got["value"] == "1 billion m³"
    words = [{"w": w, "s": 0.4 * i} for i, w in enumerate("A cloud holds only half a gram per cubic meter".split())]
    assert sp.value_time({"value": "Half a gram"}, words, 0, 6) == 1.6
    assert sp.value_time({"value": "1 billion m³"}, [{"w": w, "s": i} for i, w in enumerate("it is a billion now".split())], 0, 6) == 2
