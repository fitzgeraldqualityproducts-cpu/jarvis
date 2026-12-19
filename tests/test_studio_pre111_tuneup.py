"""Tune-up before the Short 111 re-make (Connor picked 1-5, 2026-12-19)."""
import json
from pathlib import Path

from test_studio_foundation import studio_home  # noqa: F401


# ---------- 1: a peak on the middle line is on time ----------

def test_peak_on_the_middle_line_is_not_late():
    from studio import rules
    # Shorts 98, 99, 111 were told "the peak comes late (line 3 of 5)"; 100 and 103 "line 3 of 4"
    assert not rules.peak_late(3, 5) and not rules.peak_late(3, 4) and not rules.peak_late(4, 6)
    assert rules.peak_late(4, 5) and rules.peak_late(5, 6) and rules.peak_late(6, 7)
    assert not rules.peak_late(2, 5)


# ---------- 2: keep the best cut ----------

def _video(db, tmp_path, meta):
    folder = tmp_path / "vid"
    folder.mkdir(exist_ok=True)
    path = folder / "short.mp4"
    path.write_bytes(b"cut 1")
    (folder / "cover.jpg").write_bytes(b"cover 1")
    vid = db.insert("INSERT INTO videos(title, state, path, meta) VALUES(?,?,?,?)", "t", "validating", str(path),
                    json.dumps(meta))
    return vid, path


def _set_review(db, vid, fr, render=None):
    meta = json.loads(db.video(vid)["meta"])
    meta["final_review"] = fr
    if render is not None:
        meta["render"] = render
    db.set_video(vid, meta=json.dumps(meta))


def test_a_worse_redo_puts_the_better_cut_back_and_ends_the_rounds(studio_home, tmp_path):  # noqa: F811
    from studio import db, picfix
    vid, path = _video(db, tmp_path, {"scenes": [{}, {}, {}], "render": {"n": 1}})
    first = {"frame_lines": [None, 0, 1, 2], "score": 6.0, "peak_visual": 3,
             "problems": [{"frame": 2, "issue": "the chip picture is melted", "severity": "major"}]}
    _set_review(db, vid, first)
    assert picfix.request(vid, first)                       # round 1, and the 6/10 cut is kept aside
    best = json.loads(db.video(vid)["meta"])["best_cut"]
    assert best["score"] == 6.0 and Path(best["path"]).read_bytes() == b"cut 1"
    picfix.clear(vid)
    path.write_bytes(b"cut 2")                              # the redo renders a new cut
    (path.parent / "cover.jpg").write_bytes(b"cover 2")
    second = dict(first, score=5.0)
    _set_review(db, vid, second, render={"n": 2})
    assert not picfix.request(vid, second)                  # 6 -> 5: no peak round after a round that didn't help
    assert picfix.restore_best(vid)
    meta = json.loads(db.video(vid)["meta"])
    assert path.read_bytes() == b"cut 1" and (path.parent / "cover.jpg").read_bytes() == b"cover 1"
    assert meta["final_review"]["score"] == 6.0 and meta["render"] == {"n": 1} and "6/10" in meta["kept_best"]
    assert not picfix.restore_best(vid)                     # already the best


def test_a_better_redo_is_kept_and_the_peak_round_still_runs(studio_home, tmp_path, monkeypatch):  # noqa: F811
    from studio import db, picfix
    monkeypatch.setattr(picfix, "peak_scene", lambda video_id, n: 1)
    vid, path = _video(db, tmp_path, {"scenes": [{}, {}, {}]})
    first = {"frame_lines": [None, 0, 1, 2], "score": 4.0,
             "problems": [{"frame": 2, "issue": "off-topic picture", "severity": "major"}]}
    _set_review(db, vid, first)
    assert picfix.request(vid, first)
    picfix.clear(vid)
    path.write_bytes(b"cut 2")
    second = dict(first, score=6.0, peak_visual=3)
    _set_review(db, vid, second)
    assert picfix.request(vid, second)                      # 4 -> 6 helped: the weak peak gets its round
    meta = json.loads(db.video(vid)["meta"])
    assert meta["peak_round"] and meta["best_cut"]["score"] == 6.0
    assert not picfix.restore_best(vid)                     # the latest cut is the best one


def test_keep_best_can_be_switched_off(studio_home, tmp_path, monkeypatch):  # noqa: F811
    from studio import db, picfix
    monkeypatch.setattr(picfix, "_cfg", lambda k, d: False if k == "keep_best_cut" else d)
    vid, _path = _video(db, tmp_path, {"scenes": [{}, {}]})
    assert not picfix.remember_cut(vid, {"score": 6.0})
    assert not picfix.restore_best(vid)


def test_a_reviewed_cut_is_not_reviewed_twice(studio_home, tmp_path, monkeypatch):  # noqa: F811
    from studio import db, finalreview
    monkeypatch.setattr(finalreview, "mode", lambda: "block")
    vid, path = _video(db, tmp_path, {"scenes": [{}]})
    sig = finalreview.cut_sig(str(path))
    cached = {"score": 6.0, "ok": True, "mode": "block", "major": 0, "problems": []}
    meta = json.loads(db.video(vid)["meta"])
    db.set_video(vid, meta=json.dumps(dict(meta, review_cache={sig: cached})))
    assert finalreview.review(vid) == cached                # no Claude call: the fake would have been asked
    assert json.loads(db.video(vid)["meta"])["final_review"]["score"] == 6.0
    path.write_bytes(b"another cut")
    assert finalreview.cut_sig(str(path)) != sig


# ---------- 3: Short 108's three after-render stops ----------

def test_hidden_bar_values_are_not_checked_as_on_screen():
    from studio import qa
    scenes = [{"template": "compare", "items": [{"label": "Light", "value": "1", "hide": True},
                                                {"label": "Thunder", "value": "0.2", "hide": True}]},
              {"template": "scale", "items": [{"label": "3 miles", "value": "3"},
                                              {"label": "Football field", "value": "0.057", "hide": True}]}]
    assert all(v not in (0.2, 0.057) for _k, _f, v in qa.screen_numbers(scenes))
    shown = [{"template": "compare", "items": [{"label": "Thunder", "value": "0.2"}]}]
    assert any(v == 0.2 for _k, _f, v in qa.screen_numbers(shown))


def test_black_frames_get_the_scene_redone_once(studio_home):  # noqa: F811
    from studio import db, picfix
    vid = db.insert("INSERT INTO videos(title, state, meta) VALUES(?,?,?)", "t", "validating", json.dumps(
        {"scenes": [{}, {}, {}, {}, {}], "render": {"line_starts": [0.0, 4.104, 9.629, 13.933, 18.097, 22.64]}}))
    failed = [{"name": "export complete", "detail": "black frames at 10, 13 s"}]
    assert picfix.text_request(vid, failed)
    meta = json.loads(db.video(vid)["meta"])
    assert list(meta["redo"]) == ["2"] and meta["redo"]["2"].startswith(picfix.BLACK_TAG)
    assert "bright" in picfix.fix_words(meta["redo"]["2"])
    picfix.clear(vid)
    assert not picfix.text_request(vid, failed)              # once per Short
    other = [{"name": "export complete", "detail": "black frames at 10 s; no audio stream"}]
    assert not picfix.black_only(other[0])
    assert not picfix.text_request(vid, failed + [{"name": "loudness", "detail": "-25 LUFS"}])


def test_a_slightly_late_hook_grab_is_a_note_when_loose(monkeypatch):
    from studio import rules, strictness
    words = [{"w": w, "s": i * 0.5, "e": i * 0.5 + 0.5} for i, w in enumerate(
        "Lightning then fifteen seconds of silence how far away and more words here to fill".split())]
    lines = ["Lightning, then 15 seconds of silence. How far away?", "and more words here to fill"]
    monkeypatch.setattr(strictness, "DEFAULT", "loose")
    r = rules.timing(words, lines, [0.0, 4.5], 20.0, [{"t": 10, "kind": "rehook"}])
    assert not any("grab must land" in p for p in r["problems"]) and any("grab must land" in n for n in r["notes"])
    monkeypatch.setattr(strictness, "DEFAULT", "strict")
    r = rules.timing(words, lines, [0.0, 4.5], 20.0, [{"t": 10, "kind": "rehook"}])
    assert any("grab must land" in p for p in r["problems"])


# ---------- 4: Short 111's space pictures ----------

def test_sunrise_from_orbit_and_the_station_get_real_photos():
    from studio import footage, video
    assert video.sky_photo("a sunrise over the curve of Earth seen from the space station", "") == "sunrise from space"
    assert "sunrise from space" in footage.SKY_PHOTOS
    # a sleeper in bed keeps its bed although the line says the crew sees five sunrises
    assert video.sky_photo("a person asleep in bed, alarm clock on the nightstand",
                           "the crew sees about five sunrises", "ISS sunrises") == ""
    sc = video.board_fields({"art": "the International Space Station above the blue Earth"}, {},
                            "The ISS circles Earth every 90 minutes.", "ISS")
    assert sc["real"] == "International Space Station"
    sc = video.board_fields({"art": "a sunrise over Earth seen from orbit"}, {"real": "Earth"}, "one sunrise", "ISS")
    assert sc["real"] == "sunrise from space"


# ---------- 5: real chip photos, not stock renders ----------

def test_cgi_stock_chips_are_refused_and_commons_comes_first(tmp_path, monkeypatch):
    from studio import footage, photofirst
    monkeypatch.setattr(footage, "key", lambda name: "k")
    hits = {"hits": [{"id": 1, "type": "photo", "tags": "processor, chip, technology, digital", "imageWidth": 4000,
                      "imageHeight": 3000, "largeImageURL": "https://x/1.jpg"},
                     {"id": 2, "type": "illustration", "tags": "cpu, chip", "imageWidth": 4000, "imageHeight": 3000,
                      "largeImageURL": "https://x/2.jpg"}]}
    monkeypatch.setattr(photofirst, "PIXABAY_IMAGES_GET", lambda q, k: hits)
    got, why = photofirst.pixabay_photo("computer chip", "computer chip processor", tmp_path)
    assert got is None and "no photo" in why
    order = []
    monkeypatch.setattr(footage, "commons_on", lambda: True)
    monkeypatch.setattr(footage, "commons_photo", lambda word, folder, used, query=None: (order.append("commons"), (None, "none"))[1])
    monkeypatch.setattr(photofirst, "pixabay_photo", lambda *a, **k: (order.append("pixabay"), (None, "none"))[1])
    monkeypatch.setattr(footage, "_nasa_photo", lambda *a, **k: (None, "none"))
    photofirst.find("computer chip", tmp_path)
    assert order[0] == "commons" and "pixabay" in order
    order.clear()
    photofirst.find("airliner", tmp_path)
    assert order[0] == "pixabay"
