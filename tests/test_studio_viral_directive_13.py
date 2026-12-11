"""Grok's thirteenth round (2026-12-11, after the lightning/taps style test, video 84): no grey blank scenes, a frame
sheet with no black tile (the "black last second"), a header cut at a whole phrase with real units only, real photos
for weather, and the 3D style painted by RealVisXL."""
import numpy as np

from test_studio_foundation import studio_home  # noqa: F401


def _png(path, shade, size=(512, 896)):
    from PIL import Image
    a = np.zeros((size[1], size[0], 3), "uint8")
    a[:, :, 0] = shade
    a[:, : size[0] // 2, 1] = 200                                  # left half differs, so crops differ
    Image.fromarray(a, "RGB").save(path)
    return path


# ---------- 1: no scene ever gets the plain blurred background ----------

def test_a_blank_scene_borrows_a_picture_in_the_right_order(tmp_path):
    from PIL import Image
    from studio import art
    scenes = [{"things": ["lamp"]}, {"art": "storm"}, {"things": ["lamp"]}, {"art": "end"}]
    raws = {k: _png(tmp_path / f"r{k}.png", 40 * k) for k in range(4)}
    pic, how = art.no_blank(scenes, raws, 2, tmp_path)               # the same locked thing first
    assert how == "stand_in" and pic.name == "standin_03.png"
    assert Image.open(pic).size == Image.open(raws[0]).size
    assert np.asarray(Image.open(pic)).tolist() != np.asarray(Image.open(raws[0])).tolist()   # shown closer
    assert art.no_blank(scenes, raws, 1, tmp_path, keep=raws[1]) == (raws[1], "kept_weak")   # its own weak take
    pic, how = art.no_blank(scenes, raws, 3, tmp_path)               # else the nearest picture
    assert how == "stand_in" and pic.name == "standin_04.png"
    pic, how = art.no_blank([{}], {0: tmp_path / "plain_01.png"}, 0, tmp_path)   # nothing at all: plain, said
    assert how == "plain" and art.blank_scenes({0: pic}) == [1]


def test_the_fit_check_never_leaves_a_broken_scene_blank(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from studio import art, engines
    monkeypatch.setattr(engines, "RUNNER", lambda *a: {"ok": True})                  # retakes never appear
    raws = {k: _png(tmp_path / f"{n}.png", 30 * k) for k, n in enumerate("abc")}
    monkeypatch.setattr(art, "CLIP_SCORE", lambda images, texts: [[0.3 if not str(p).endswith("b.png") else 0.05]
                                                                  * len(texts) for p in images])
    got, rep = art.fit(7, [{"art": "a rocket"}, {"art": "lava"}, {"art": "the end"}], ["R", "L", "E"], dict(raws))
    assert rep["plain"] == [] and not any(p.name.startswith("plain_") for p in got.values())


def test_a_scene_left_blank_fails_the_final_check_loudly():
    from studio import qa
    ok, detail = qa.every_scene_pictured({"cinematic": True, "scenes": 6, "engines": {"blank_scenes": [3]}})
    assert not ok and "scene(s) 3" in detail
    assert qa.every_scene_pictured({"cinematic": True, "scenes": 6, "engines": {}})[0]
    assert qa.every_scene_pictured({"cinematic": False}) is None


# ---------- 2: the "black last second" was the frame sheet's unreadable last tile ----------

def test_a_frame_sheet_never_shows_a_black_tile(tmp_path):
    import cv2
    from PIL import Image
    from studio import finalreview
    clip = tmp_path / "short.mp4"
    w = cv2.VideoWriter(str(clip), cv2.VideoWriter_fourcc(*"mp4v"), 30, (108, 192))
    for _ in range(60):                                                  # 2 s of a mid-grey end card
        w.write(np.full((192, 108, 3), 120, dtype="uint8"))
    w.release()
    times = finalreview.second_times(2.0)
    assert times[0] == 0.0 and times[-1] == round(2.0 - 1 / 30, 2) and 1.0 in times
    out = finalreview.sheet(clip, times + [2.5], tmp_path / "sheet.jpg")    # 2.5 s is past the end
    board = np.asarray(Image.open(out).convert("L")).astype(float)
    tw, th = finalreview.TILE_W, finalreview.TILE_H
    x, y = 8 + 3 * (tw + 8), 8 + 34                                          # the 4th tile (past the end)
    assert board[y + 5: y + th - 5, x + 5: x + tw - 5].mean() > 80


def test_the_end_card_keeps_its_picture_visible():
    from studio import video
    assert video.END_CARD_DIM >= 0.4


# ---------- 3: the header ends on a whole phrase, units are real units ----------

def test_the_backup_header_is_a_whole_phrase_without_a_fake_unit():
    from studio import video
    fb = video._fallback("40 lightning flashes a second... can your lamp survive one?")
    assert fb == {"type": "number", "value": "40", "unit": "", "label": "lightning flashes a second"}
    fb = video._fallback("Your bed drifts 3 cm a year, about as fast as a fingernail grows.")
    assert fb["unit"] == "cm" and fb["label"] == "Your bed drifts a year"
    assert video._fallback("It weighs 1,000 pounds on Jupiter!")["unit"] == "pounds"
    assert video.phrase_label("40 lightning flashes a second... can", 6) == "40 lightning flashes a second"
    assert video.phrase_label("how far would your bed go if you slept for a year", 6) == "how far would your bed go"
    assert video.phrase_label("1 - 0.687 = 0.313", 6) == "1 - 0.687 = 0.313"      # an equation stays whole
    assert video.real_unit("km") == "km" and video.real_unit("lightning") == ""


def test_the_counter_label_is_cut_at_a_phrase():
    from studio import video
    h = video.huds([{"type": "number", "value": "40", "label": "40 lightning flashes a second... can your lamp"}])
    assert h[0]["label"] == "40 LIGHTNING FLASHES A SECOND"


# ---------- optional: weather gets a real photo; 3D is painted by RealVisXL ----------

def test_weather_pictures_ask_for_a_real_photo():
    from studio import video
    assert video.weather("a lightning bolt striking a table lamp") == "lightning"
    assert video.weather("a tornado over a field") == "tornado"
    assert video.weather("a quiet kitchen") == ""
    sc = video.board_fields({"art": "a huge lightning bolt over a city"}, {}, "Lightning is hot.")
    assert sc["real"] == "lightning"
