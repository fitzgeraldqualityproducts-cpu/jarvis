"""The lightning re-make (video 93, 2026-12-16, 6/10): near-black payoff, painted night map, OCR "overlaps" of one
caption's own lines, a slow hook grab, the hook's header repeating its title, one source, a title from another
draft."""
from pathlib import Path

import numpy as np
from PIL import Image


def _pic(path, bright_rows=0.1, value=200):
    a = np.zeros((1920, 1080, 3), dtype=np.uint8)
    a[int(1920 * (1 - bright_rows)):, :] = value
    Image.fromarray(a).save(path)
    return Path(path)


# ---------- 1) no near-black pictures ----------

def test_a_near_black_picture_is_found(tmp_path):
    from studio import picfix
    assert picfix.too_dark(_pic(tmp_path / "night.png", 0.1))
    assert not picfix.too_dark(_pic(tmp_path / "day.png", 0.9, 120))


def test_a_near_black_photo_falls_back_to_its_painting(tmp_path, monkeypatch):
    from studio import picfix
    dark, painted = _pic(tmp_path / "dark.png", 0.1), _pic(tmp_path / "painted.png", 0.9, 120)
    raws, photos, used = {0: _pic(tmp_path / "a.png", 0.9, 120), 1: dark}, {1: {"painted": painted}}, {}
    scenes = [{"art": "a"}, {"art": "storm", "shots": [{}, {}]}]
    assert picfix.fix_dark(1, scenes, ["a", "b"], raws, photos, used, "hud") == ["2 (its painting: the photo was almost black)"]
    assert raws[1] == painted and 1 not in photos and len(scenes[1]["shots"]) == 1


def test_a_near_black_painting_is_redone_or_replaced(tmp_path, monkeypatch):
    from studio import engines, picfix
    monkeypatch.setattr(engines, "outputs_dir", lambda *a: tmp_path)
    monkeypatch.setattr(picfix, "redo", lambda *a, **k: (None, "nothing better"))
    good = _pic(tmp_path / "good.png", 0.9, 120)
    raws = {0: good, 1: _pic(tmp_path / "dark.png", 0.05)}
    done = picfix.fix_dark(1, [{}, {}], ["a", "b"], raws, {}, {}, "hud")
    assert done and "scene 1" in done[0] and not picfix.too_dark(raws[1])


def test_black_extra_shots_are_dropped(tmp_path):
    from studio import picfix
    shots = {(1, 1): _pic(tmp_path / "s1.png", 0.05), (1, 2): _pic(tmp_path / "s2.png", 0.9, 120)}
    assert list(picfix.drop_dark_shots(shots)) == [(1, 2)]


# ---------- 2) a real night photo, never a painted map ----------

def test_night_photos_refuse_near_black_and_fall_back_to_real_earth(monkeypatch, tmp_path):
    from studio import footage
    asked = []
    monkeypatch.setattr(footage, "_nasa_photo", lambda name, *a, **k: (asked.append((name, k.get("loose"))) or
                                                                         (None, "none")))
    monkeypatch.setattr(footage, "commons_on", lambda: False)
    monkeypatch.setattr(footage, "_download", lambda url, out: (_ for _ in ()).throw(OSError("offline")))
    monkeypatch.setattr(footage, "space", None, raising=False)
    from studio import space
    monkeypatch.setattr(space, "judge", lambda name, opening=False: None)
    footage.photo("Earth at night", tmp_path)
    assert asked[0] == ("Black Marble", True)
    assert asked[-1][0] == "Earth"                   # the real daytime Earth, never a painting
    assert footage._not_black(_pic(tmp_path / "n.png", 0.02)) is None


def test_loose_nasa_matching_reads_the_description():
    from studio import footage
    ans = {"collection": {"items": [{"href": "m", "data": [{"nasa_id": "iss030e1", "title": "iss030e1",
                                                            "description": "Lightning seen from the station"}]}]}}
    assert not footage.nasa_photo_candidates(ans, "lightning")
    assert footage.nasa_photo_candidates(ans, "lightning", loose=True)


# ---------- 3) one caption's own lines are not "overlapping text" ----------

def test_stacked_caption_lines_are_not_an_overlap():
    from studio import screentext
    assert screentext.stacked((100, 1200, 900, 1290), (120, 1270, 880, 1360))
    assert not screentext.stacked((100, 1200, 900, 1290), (120, 1215, 880, 1300))


# ---------- 4) the hook's grab said by 1.5 s ----------

def test_a_slow_hook_grab_is_sped_up(monkeypatch):
    from studio import narration
    monkeypatch.setattr(narration, "STRETCH", lambda x, rate, f: x[: int(len(x) / f)])
    rate = 1000
    x = np.zeros(7000, dtype=np.float32)
    x[100:4600] = 0.5                                       # a 4.5 s hook: under HOOK_FIT, but its grab ends late
    share = narration.grab_share("You wait 25 seconds. How many lightning flashes happen worldwide?")
    y, rep = narration.fit_hook(x, rate, 4700, share=share)
    assert rep.get("speedup", 1) > 1.0
    y2, rep2 = narration.fit_hook(x, rate, 4700)            # the whole hook alone is short enough
    assert "speedup" not in rep2


# ---------- 5) the hook's header doesn't repeat its title ----------

def test_the_opening_header_is_dropped_when_the_title_says_it():
    from studio import video
    hook = "You wait 25 seconds. How many lightning flashes happen worldwide?"
    assert video.hook_header([{"label": "YOU WAIT", "value": "25 seconds"}, {"v": 1}], hook)[0] is None
    assert video.hook_header([{"label": "FLASHES A SECOND", "value": "44"}], hook)[0]


# ---------- 6) more than one source; 7) the title fits the script ----------

def test_a_draft_resting_on_one_page_is_told_to_use_another():
    from studio import script
    topic = {"sources": [{"verdict": "reachable", "url": "https://a", "claim": "x"},
                         {"verdict": "reachable", "url": "https://b", "claim": "y"}]}
    one = {"lines": [{"text": "a", "facts": ["F1"]}, {"text": "b", "facts": ["F1"]}]}
    two = {"lines": [{"text": "a", "facts": ["F1"]}, {"text": "b", "facts": ["F2"]}]}
    assert script.one_source(one, topic) and not script.one_source(two, topic)


def test_a_title_from_another_draft_is_not_used():
    from studio import video
    said = "You wait 25 seconds. How many lightning flashes happen worldwide? That's about 1,100 flashes!"
    assert video.title_misses("1,100 Lightning Flashes in One Reheat", said) == ["Reheat"]
    assert video.fitting_titles(["1,100 Lightning Flashes in One Reheat", "1,100 Lightning Flashes While You Wait"],
                                said)[0] == "1,100 Lightning Flashes While You Wait"
