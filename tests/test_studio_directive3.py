"""ChatGPT directive 3 (Connor, 2026-12-20, after test Short 112 "how many sunrises does the ISS see?", 5/10; he
picked all 6 fixes). 112 opened on a plain Earth photo (the station never appeared), showed one bedroom for 11 of
its 20 seconds (payoff and end card included), picked a bright ground sunrise over the crew's orbital ones, never
showed the "five sunrises", and ended on 1.45 s of silence."""
import wave

import numpy as np
import pytest
from test_studio_foundation import studio_home  # noqa: F401

from studio import art, edit, footage, music, picfix, qa, rules, video

HOOK = "You sleep eight hours... how many sunrises does the ISS see?"
L112 = [HOOK, "It laps Earth about every ninety minutes, and each lap crosses night into day.",
        "So during your eight hours of sleep, it sees about five sunrises!",
        "You're still under the covers while it watches five mornings begin.",
        "Would you have guessed five? Comment yes or no."]
BEATS = ["hook", "build", "payoff", "peak", "cta"]
PLAN112 = [{"type": "headline", "text": "x", "art": "Earth from space"},
           {"type": "headline", "text": "x", "art": "night side of Earth from orbit, city lights"},
           {"type": "number", "value": "5", "art": "a cosy bedroom at night, rumpled bed"},
           {"type": "headline", "text": "x", "art": "a person asleep under covers in a bedroom"},
           {"type": "headline", "text": "x", "art": "an empty bed in the morning light"}]
SUBJECT = "the International Space Station"


# ---------- 1: stand-ins limited, payoff and ending on the subject ----------

def test_bed_gets_one_scene_and_the_payoff_and_ending_go_back_to_the_station():
    out = video.standin_limit(PLAN112, L112, BEATS, SUBJECT, None, HOOK)
    beds = [k for k, sc in enumerate(out) if "bed" in sc["art"]]
    assert beds == [3]                                   # one stand-in left, not the payoff (2) or the ending (4)
    assert "seen from orbit" in out[2]["art"]            # the payoff: what the station sees (a real sky photo)
    assert video.board_fields(out[2], out[2], L112[2], HOOK).get("real") == "sunrise from space"
    assert video.board_fields(out[4], out[4], L112[4], HOOK).get("real") == "International Space Station"
    assert out[0] is PLAN112[0] and out[1] is PLAN112[1]  # real views of the world are no stand-ins


def test_never_two_stand_ins_in_a_row_and_switch_off(monkeypatch):
    plan = [dict(PLAN112[0]), dict(PLAN112[2]), dict(PLAN112[3]), dict(PLAN112[1]), dict(PLAN112[1])]
    out = video.standin_limit(plan, L112, ["hook", "build", "build", "payoff", "cta"], SUBJECT, None, HOOK)
    assert "bed" in out[1]["art"] and "bed" not in out[2]["art"]
    monkeypatch.setattr(video, "standin_on", lambda: False)
    assert video.standin_limit(plan, L112, BEATS, SUBJECT, None, HOOK) is plan


def test_stand_in_share_and_diagrams(monkeypatch):
    lines = ["Hook line about the Moon tonight?"] + ["a long line " * 6] * 4
    plan = [{"type": "headline", "art": "the Moon over a field"},
            {"type": "headline", "art": "a kitchen table with a lamp"},
            {"type": "compare", "art": "a kitchen with a ball"},         # a diagram demonstrates: not a stand-in
            {"type": "headline", "art": "a kitchen sink"},
            {"type": "headline", "art": "the Moon, close up"}]
    out = video.standin_limit(plan, lines, ["hook", "build", "build", "build", "cta"], "the Moon", None)
    assert out[2] is plan[2]
    assert sum("kitchen" in sc["art"] for sc in out) >= 2  # one stand-in plus the diagram's own picture
    assert video.standin_limit(plan, lines, [], "", None) is plan     # no subject: left alone


def test_planner_is_told_the_limit():
    src = (video.Path(video.__file__)).read_text(encoding="utf-8")
    assert "gets at most ONE scene in a row and never the payoff or the last line" in src


# ---------- 2: look-alike runs ----------

def test_lookalike_runs_need_neighbours_alike_for_over_four_seconds():
    raws = {0: "a", 1: "b", 2: "c", 3: "d"}
    sims = [[1, .5, .4, .4], [.5, 1, .95, .9], [.4, .95, 1, .96], [.4, .9, .96, 1]]
    assert picfix.lookalike_runs(raws, {0: 3, 1: 2, 2: 2, 3: 2}, sims) == [[1, 2, 3]]
    assert picfix.lookalike_runs(raws, {0: 3, 1: 1, 2: 1, 3: 1}, sims) == []          # 3 s: a fine sequence


def test_fix_lookalikes_redraws_every_other_and_keeps_photos(monkeypatch, tmp_path):
    raws = {k: tmp_path / f"{k}.png" for k in range(4)}
    monkeypatch.setattr(art, "IMAGE_SIMS", lambda ims: [[1, .5, .4, .4], [.5, 1, .95, .95], [.4, .95, 1, .95],
                                                         [.4, .95, .95, 1]])
    asked = {}

    def repaint(vid, scenes, lines, which, look="diagram", **kw):
        asked["which"] = which
        return {k: tmp_path / f"new{k}.png" for k in which}, ""
    monkeypatch.setattr(art, "repaint", repaint)
    used = {}
    scenes = [{"art": "x", "shots": [{"art": "a"}, {"art": "b"}]} for _ in range(4)]
    done = picfix.fix_lookalikes(1, scenes, ["word " * 6] * 4, raws, {}, used)
    assert asked["which"] == [2] and done == [3] and "looked alike" in used["lookalikes"]
    assert len(scenes[2]["shots"]) == 1
    asked.clear()
    picfix.fix_lookalikes(1, scenes, ["word " * 6] * 4, dict(raws), {2: {"id": "p"}}, {})
    assert asked["which"] == [1]                          # the photo stays; the painted one is redrawn


def test_clip_worker_can_compare_pictures():
    src = (video.Path(video.__file__).parent / "workers" / "clip_worker.py").read_text(encoding="utf-8")
    assert "image_sims" in src and "isims" in src


# ---------- 3: orbital photos first, runners-up tried ----------

def test_orbital_photo_beats_a_brighter_ground_one(monkeypatch):
    monkeypatch.setattr(footage, "_not_black", lambda p: {"ksc": 0.9, "iss": 0.4}[p])
    ground = {"nasa_id": "KSC-20100405", "title": "Sunrise at Kennedy", "about": "sunrise over Launch Pad 39A"}
    orbit = {"nasa_id": "iss023e057948", "title": "iss023e057948", "about": "Earth observation taken by the Expedition 23 crew"}
    best = footage._Best(footage._orbit_first)
    best.offer("ksc", ground)
    best.offer("iss", orbit)
    path, info = best.pick
    assert path == "iss" and info["others"][0]["path"] == "ksc"
    assert footage.from_orbit({"nasa_id": "x", "title": "Sunrise", "about": "seen from the International Space Station"}) == 1
    assert footage.from_orbit({"nasa_id": "x", "title": "Sunrise", "about": ""}) == 0


def test_sky_photos_use_the_orbit_first_score():
    src = (video.Path(footage.__file__)).read_text(encoding="utf-8")
    assert "accept=_orbit_first" in src and "accept=_not_black, most=6, body=True, loose=True" not in src


def test_runner_up_photo_is_tried_when_the_best_is_turned_down(monkeypatch, tmp_path):
    spare = tmp_path / "iss.jpg"
    spare.write_bytes(b"x")
    monkeypatch.setattr(art, "framed_photo", lambda src, out, info=None, whole=False, thing="": out.write_bytes(b"y"))
    monkeypatch.setattr(art, "fit_on", lambda: True)
    monkeypatch.setattr(art, "clip_scores", lambda ims, texts: [[0.9]])
    scenes = [{"real": "sunrise from space", "art": "a sunrise seen from orbit"}]
    cands = {0: (tmp_path / "f.png", {"id": "nasa_ksc", "others": [{"id": "nasa_iss", "path": str(spare)}]})}
    got = video._spare_photos(scenes, cands, {}, tmp_path, set())
    assert got[0][1]["id"] == "nasa_iss" and "others" not in got[0][1]


# ---------- 4: the hook's craft opens the Short ----------

def test_hook_naming_the_iss_opens_on_the_station():
    out = video.hook_real(PLAN112, HOOK)
    assert out[0]["real"] == "International Space Station" and out[0]["setting"] == "Earth from space"
    assert video.board_fields(out[0], out[0], HOOK, HOOK)["real"] == "International Space Station"


def test_hook_real_by_initials_and_left_alone_for_planets():
    plan = [{"art": "dark sky"}, {"real": "Hubble Space Telescope", "art": "x"}]
    assert video.hook_real(plan, "How far can HST see?")[0]["real"] == "Hubble Space Telescope"
    plan = [{"art": "grey dust", "real": "Moon"}, {"real": "Apollo 11 lunar module"}]
    assert video.hook_real(plan, "Why is the Moon grey?") is plan
    plan = [{"art": "a rocket", "real": "Starship"}]
    assert video.hook_real(plan, "How tall is the ISS?") is plan          # already shows a named machine


# ---------- 5: the count diagram (off until Connor's OK) ----------

def test_count_diagram_is_off_by_default_and_valid_only_for_whole_counts(studio_home):
    if video.count_on.__name__ == "count_on":         # not already switched on by a --new-looks run in this session
        assert video.count_on() is False
    assert video._valid({"type": "count", "value": "5"})
    assert not video._valid({"type": "count", "value": "2.5"}) and not video._valid({"type": "count", "value": "90"})
    ov = edit.overlay({"type": "count", "value": "5", "label": "sunrises while you sleep", "icon": "sun"})
    assert ov["kind"] == "count" and ov["n"] == 5 and ov["value"] == "5" and ov["icon"] == "sun"
    assert edit.overlay({"type": "count", "value": "5", "icon": "rocket"})["icon"] == "star"
    assert edit.answer_overlay({2: ov}, BEATS)[2]["answer"] is True


def test_count_must_be_said():
    sc, notes = rules.heard_only("It sees about five sunrises!", {"type": "count", "value": "5"}, "")
    assert sc["type"] == "count"
    sc, notes = rules.heard_only("It sees a few sunrises!", {"type": "count", "value": "5"}, "")
    assert sc["type"] == "headline" and notes


def test_new_looks_turns_the_count_diagram_on_and_remotion_draws_it():
    main = (video.Path(video.__file__).parent / "__main__.py").read_text(encoding="utf-8")
    assert "video.count_on = lambda: True" in main
    tsx = (video.Path(video.__file__).parent / "remotion" / "src" / "Short.tsx").read_text(encoding="utf-8")
    assert "ov.kind === 'count'" in tsx
    assert qa  # noqa: the QA "diagram is complete" table knows it
    assert '"count": ("n", "value")' in (video.Path(qa.__file__)).read_text(encoding="utf-8")


# ---------- 6: music never goes quiet early; the ending is checked ----------

def _wav(path, seconds, quiet_from=None, rate=8000):
    t = np.arange(int(seconds * rate)) / rate
    x = 0.3 * np.sin(2 * np.pi * 220 * t)
    if quiet_from is not None:
        x[t >= quiet_from] *= 0.001
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((x * 32767).astype("<i2").tobytes())
    return path


def test_music_starts_later_when_its_own_fade_lands_inside_the_short(tmp_path):
    pytest.importorskip("clipper.media")
    from clipper import media
    try:
        media.ffmpeg()
    except Exception:
        pytest.skip("no ffmpeg")
    track = _wav(tmp_path / "m.wav", 24.0, quiet_from=19.0)
    until, total = music.loud_until(track)
    assert 18.5 <= until <= 19.25 and total == pytest.approx(24.0, abs=0.05)
    off = music.start_offset(track, 20.5)
    assert 1.5 <= off <= 2.0
    assert music.start_offset(_wav(tmp_path / "ok.wav", 24.0), 20.5) == 0.0
    assert music.MUSIC_SPARE >= 3


def test_ending_check_hears_a_silent_end_card(tmp_path):
    pytest.importorskip("clipper.media")
    from clipper import media
    try:
        media.ffmpeg()
    except Exception:
        pytest.skip("no ffmpeg")
    quiet = _wav(tmp_path / "q.wav", 6.0, quiet_from=4.0)
    loud = _wav(tmp_path / "l.wav", 6.0)
    assert qa.ending_quiet(quiet, after=4.0) <= qa.ENDING_SILENT_DB
    assert qa.ending_quiet(loud, after=4.0) > qa.ENDING_SILENT_DB


def test_a_planned_scale_comparison_elsewhere_stays_unless_it_is_the_payoff():
    plan = [dict(PLAN112[0]), dict(PLAN112[3]), dict(PLAN112[2], away=True), dict(PLAN112[1]), dict(PLAN112[1])]
    out = video.standin_limit(plan, L112, ["hook", "build", "build", "peak", "cta"], SUBJECT, None, HOOK)
    assert out[2] is plan[2]
    out = video.standin_limit(plan, L112, ["hook", "build", "payoff", "peak", "cta"], SUBJECT, None, HOOK)
    assert out[2] is not plan[2]


def test_picture_likeness_is_skipped_when_tests_stand_in_for_openclip(monkeypatch):
    monkeypatch.setattr(art, "IMAGE_SIMS", None)
    monkeypatch.setattr(art, "CLIP_SCORE", lambda ims, texts: [[0.9]])
    with pytest.raises(Exception):
        art.image_sims(["a.png", "b.png"])


# ---------- test Short 113 (2026-12-20): bugs in the update ----------

def test_kept_cut_puts_its_own_picture_credits_back(studio_home, tmp_path):  # noqa: F811
    from test_studio_pre111_tuneup import _set_review, _video
    from studio import db
    vid, path = _video(db, tmp_path, {"scenes": [{}, {}], "render": {"n": 1}})
    add = "INSERT INTO assets(video_id, kind, path, origin, attribution) VALUES(?,?,?,?,?)"
    db.insert(add, vid, "photo:scene", "a.jpg", "nasa", "Photo: NASA (first cut)")
    db.insert(add, vid, "cover", "cover.jpg", "generated", "")
    first = {"frame_lines": [None, 0, 1], "score": 6.0, "problems": [
        {"frame": 2, "issue": "the picture is melted", "severity": "major"}]}
    _set_review(db, vid, first)
    assert picfix.request(vid, first)
    picfix.clear(vid)
    db.run("DELETE FROM assets WHERE video_id=? AND kind != 'cover'", vid)
    db.insert(add, vid, "photo:scene", "b.jpg", "nasa", "Photo: NASA (second cut)")
    path.write_bytes(b"cut 2")
    _set_review(db, vid, dict(first, score=5.0), render={"n": 2})
    assert picfix.restore_best(vid)
    rows = db.q("SELECT kind, attribution FROM assets WHERE video_id=? ORDER BY kind", vid)
    assert [(r["kind"], r["attribution"]) for r in rows] == [("cover", ""), ("photo:scene", "Photo: NASA (first cut)")]


def test_nasa_renders_are_no_photos():
    ans = {"collection": {"items": [
        {"href": "m1", "data": [{"nasa_id": "9802669", "title": "International Space Station",
                                 "description": "Artist's concept of the completed station", "media_type": "image"}]},
        {"href": "m2", "data": [{"nasa_id": "iss056e201248", "title": "International Space Station",
                                 "description": "The station photographed from the departing Soyuz", "media_type": "image"}]}]}}
    got = footage.nasa_photo_candidates(ans, "International Space Station")
    assert [c["nasa_id"] for c in got] == ["iss056e201248"]


def test_a_sunrise_picture_in_a_station_short_is_the_real_one_from_orbit():
    hook = "Could you sleep through the space station's sunrises?"
    assert video.sky_photo("a sunrise over Earth's curve", "That's about five sunrises,", hook) == "sunrise from space"
    assert video.sky_photo("a cosy bed at night", "while you sleep", hook) == ""
    assert video.sky_photo("a sunrise over a quiet beach", "Dawn comes slowly.", "Why is the sky red?") == ""


def test_count_card_is_big_and_runs_round_fast():
    ov = edit.overlay({"type": "count", "value": "5", "label": "sunrises before your alarm", "icon": "sun"})
    assert (ov["w"], ov["h"]) == (edit.ANSWER_BOX["w"], edit.ANSWER_BOX["h"])
    tsx = (video.Path(video.__file__).parent / "remotion" / "src" / "Short.tsx").read_text(encoding="utf-8")
    assert "0.15 * n + 0.45" in tsx and "ov.h >= 450 ? 440 : 330" in tsx


# ---------- Short 113, Connor's picks 1 and 2 ----------

def _lines(hook, payoff):
    return [{"text": hook, "beat": "hook"}, {"text": "It circles Earth every 90 minutes.", "beat": "math"},
            {"text": payoff, "beat": "payoff"}, {"text": "Comment yes or no.", "beat": "cta"}]


def test_a_hook_that_says_the_answer_is_caught_but_an_input_is_not(monkeypatch):
    monkeypatch.setattr(rules, "on", lambda: True)
    assert rules.answer_in_hook(_lines("Could you sleep through five sunrises on the space station?",
                                       "That's about five sunrises, and sometimes six,")) == "five"
    assert rules.answer_in_hook(_lines(HOOK, "So during your eight hours of sleep, it sees about five sunrises!")) == ""
    assert rules.answer_in_hook(_lines("How many laps in 24 hours?", "In 24 hours it makes 16 laps")) == ""
    probs = rules.script_problems(_lines("Could you sleep through five sunrises on the space station?",
                                         "That's about five sunrises."), words=False)
    assert any("gives away the answer" in p and p.startswith("rule: ") for p in probs)


def test_the_first_frame_shows_the_whole_spoken_hook():
    hook = "Could you sleep through five sunrises? Most astronauts can't."
    assert video.hook_scene(hook)["text"] == hook
    assert video.hook_scene("Why do rockets fall apart?")["text"] == "Why do rockets fall apart?"


def test_every_shot_of_the_ending_shows_the_subject():
    lines = [HOOK, "It circles Earth every 90 minutes.", "That is about five sunrises.",
             "Did you guess five? Comment yes or no."]
    plan = [{"art": "the International Space Station"}, {"art": "Earth from orbit"},
            {"type": "count", "value": "5", "art": "sunrise over Earth from orbit"},
            {"art": "a sunrise over the curve of the Earth from orbit",
             "shots": [{"art": "a sunrise over Earth seen from orbit"},
                       {"art": "a lone person standing on a sand dune under the Milky Way"}]}]
    out = video.standin_limit(plan, lines, ["hook", "math", "payoff", "cta"], SUBJECT, None, HOOK)
    assert out[3]["shots"][0] == plan[3]["shots"][0]
    assert "International Space Station" in out[3]["shots"][1]["art"] and "dune" not in out[3]["shots"][1]["art"]


def test_end_card_never_takes_another_lines_counter_over_a_payoff_chart(monkeypatch):
    # Short 114 (raindrop): the payoff was a bar chart, so the card showed the no-air "440 mph" instead of 20 mph
    monkeypatch.setattr(rules, "seconds", lambda: (25, 25))
    lines = [{"text": "How fast does rain fall?", "beat": "hook"},
             {"text": "Without air, a drop from a cloud would hit 440 mph.", "beat": "math"},
             {"text": "But air pushes back, so rain tops out at about 20 mph.", "beat": "payoff"},
             {"text": "Would you have guessed that gentle?", "beat": "cta"}]
    huds = [None, {"value": "440 mph", "label": "NO AIR"}, None, None]
    assert rules.end_card(lines, 18.0, huds, {2: {"kind": "bars", "items": []}})["sub"] == "20 mph"
    huds[2] = {"value": "20 mph", "label": "TOP SPEED"}
    assert rules.end_card(lines, 18.0, huds)["sub"].startswith("20 mph")


# ---------- Short 114 (raindrop, Connor's picks 1-4) ----------

def _png(path, seed):
    from PIL import Image
    rng = np.random.default_rng(seed)
    Image.fromarray(rng.integers(0, 255, (160, 120, 3), dtype=np.uint8)).save(path)
    return path


def test_one_good_picture_fills_in_for_one_other_scene_and_the_opening_tries_a_photo_first(tmp_path, monkeypatch):
    # 114: four hand pictures were thrown out and all four became the one surviving palm
    raws = {k: _png(tmp_path / f"a{k}.png", k) for k in range(6)}
    scenes = [{"art": f"scene {k}"} for k in range(6)]
    tried = []
    monkeypatch.setattr(video, "_photo_instead", lambda vid, sc, k, *a, **kw: tried.append(k) or False)
    monkeypatch.setattr(art, "stand_in_index", lambda sc, good, k: None)
    how = {}
    video._stand_ins(scenes, raws, {}, [0, 1, 2, 3], how, tmp_path, video_id=7)
    assert tried == [0, 1, 2, 3]                            # a real photo looked for first, the opening first
    assert "already lent" not in how[0] and "already lent" not in how[1]   # scenes 4 and 5 lend once each
    assert all("already lent" in how[k] for k in (2, 3))   # only then a picture is lent twice
    assert all(k in raws for k in range(4))


def test_a_picture_lent_in_an_earlier_round_counts(tmp_path, monkeypatch):
    # the re-made Short 85: one photo of the Sun behind nearly every line
    raws = {k: _png(tmp_path / f"a{k}.png", k) for k in range(6)}
    raws[2] = raws[3] = raws[1]
    photos = {k: {"id": "sun"} for k in (1, 2, 3)}
    scenes = [{"art": f"scene {k}"} for k in range(6)]
    monkeypatch.setattr(video, "_photo_instead", lambda *a, **kw: False)
    monkeypatch.setattr(art, "stand_in_index", lambda sc, good, k: None)
    how = {}
    video._stand_ins(scenes, raws, photos, [4], how, tmp_path, video_id=7)
    assert scenes[4]["lent_from"] == 5 and "already lent" not in how[4]
    assert video._lent_already(scenes, raws, photos, raws)[5] == 1       # and the next call knows


def test_a_real_photo_of_the_scenes_own_thing_goes_in_instead_of_a_copy(tmp_path, monkeypatch):
    raws = {k: _png(tmp_path / f"a{k}.png", k) for k in range(3)}
    scenes = [{"art": "a hand catching raindrops"}, {"art": "x"}, {"art": "y"}]

    def photo(vid, sc, k, raws, photos, folder, any_thing=False):
        assert any_thing
        raws[k] = tmp_path / "real.png"
        return True

    monkeypatch.setattr(video, "_photo_instead", photo)
    how = {}
    video._stand_ins(scenes, raws, {}, [0], how, tmp_path, video_id=7)
    assert how[0] == "a real photo of its own thing" and raws[0] == tmp_path / "real.png"


def test_the_payoff_bar_chart_becomes_the_answer_card_with_the_said_bar_marked():
    sc = {"type": "compare", "items": [{"label": "small drop", "value": "4", }, {"label": "big drop", "value": "20"}],
          "unit": "mph"}
    ov = edit.overlay(sc)
    assert ov and ov["kind"] == "bars"
    lines = ["How fast does rain fall?", "Small drops drift at 4 mph.", "Big drops top out at about 20 mph.", "Guess?"]
    got = edit.answer_overlay({2: ov}, ["hook", "build", "payoff", "cta"], lines)[2]
    assert got["answer"] is True and got["h"] == edit.ANSWER_BOX["h"]
    assert [i["hit"] for i in got["items"]] == [False, True]
    # a chart whose numbers the payoff never says stays as it was
    assert edit.answer_overlay({2: ov}, ["hook", "build", "payoff", "cta"], ["a", "b", "No numbers here.", "c"])[2] is ov


def test_forces_diagram_is_off_until_approved_and_draws_push_and_pull(studio_home):  # noqa: F811
    if video.forces_on.__name__ == "forces_on":
        assert video.forces_on() is False
    sc = {"type": "forces", "pull": "gravity", "push": "air pushing back", "label": "top speed", "value": "20 mph"}
    assert video._valid(sc) and not video._valid({"type": "forces", "pull": "gravity", "push": ""})
    ov = edit.overlay(sc)
    assert ov["kind"] == "forces" and ov["pull"] == "gravity" and ov["value"] == "20 mph"
    assert "forces" in video.DEMO_TYPES and "forces" in edit.ANSWER_KINDS


def test_forces_number_nobody_says_comes_off():
    sc = {"type": "forces", "pull": "gravity", "push": "air", "label": "top speed", "value": "25 mph"}
    out, notes = rules.heard_only("Air pushes back until the drop stops speeding up.", sc)
    assert out["type"] == "forces" and out["value"] == "" and notes
    out, notes = rules.heard_only("Air pushes back, so it tops out at 25 mph.", sc)
    assert out["value"] == "25 mph" and not notes


def test_fact_check_narrowed_line_goes_in_for_free():
    from studio import certainty
    draft = {"lines": [{"text": "How fast does rain fall?"}, {"text": "Rain tops out at 20 mph."},
                       {"text": "Guess?"}]}
    claims = [{"line": 2, "verdict": "supported", "narrowed": "The biggest raindrops top out at about 20 mph."}]
    got = certainty.narrow(draft, claims, 57)
    assert got and draft["lines"][1]["text"] == "The biggest raindrops top out at about 20 mph."
    assert "narrowed" in certainty.ASK
    # a narrowed line that changes the number, adds too many words or breaks the word cap is left out
    for bad, cap in (("The biggest raindrops top out at about 25 mph.", 57),
                     ("Only the very biggest and heaviest falling raindrops ever top out at 20 mph.", 57),
                     ("The biggest raindrops top out at about 20 mph.", 12)):
        d = {"lines": [{"text": "How fast does rain fall?"}, {"text": "Rain tops out at 20 mph."}, {"text": "Guess?"}]}
        assert certainty.narrow(d, [{"line": 2, "narrowed": bad}], cap) == []
