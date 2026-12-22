"""Returning objects drawn from one reference picture (IP-Adapter, Connor's pick 2026-12-11): the asteroid sample's
car changed model five times with words alone. Off until Connor approves a sample; on for --new-looks tests."""
from pathlib import Path

import pytest


@pytest.fixture
def studio_art(monkeypatch, tmp_path):
    from studio import art, engines
    monkeypatch.setattr(engines, "outputs_dir", lambda *a: tmp_path)
    jobs = []

    def run(kind, worker, job):
        jobs.append(job)
        for im in job["images"]:
            Path(im["out"]).write_bytes(b"png" + str(im["seed"]).encode())
        return {"images": [{"out": im["out"], "ok": True} for im in job["images"]]}
    monkeypatch.setattr(engines, "run", run)
    return art, jobs


CAR = "a red 1970s two-door muscle car"
SCENES = [{"art": "a red car on a road", "things": [CAR]},
          {"art": "a lone asteroid"},
          {"art": "a tiny red car", "things": [CAR], "empty": True},
          {"art": "the launch pad", "things": [CAR], "real": "Falcon 9", "setting": "a launch pad at dawn"},
          {"art": "a probe", "things": ["a boxy silver probe"]}]
LINES = ["a", "b", "c", "d", "e"]


def test_off_by_default_nothing_changes(studio_art):
    art, jobs = studio_art
    assert art.object_ref_on() is False
    have = art.raw_pictures(1, SCENES, LINES, "hud")
    assert len(jobs) == 1 and not any("ref" in im for im in jobs[0]["images"])
    p = art.prompt(SCENES[0], LINES[0], "hud")
    assert have[0].name == f"art_01_{art._key(p, 100)}.png"          # yesterday's pictures are still reused
    assert "IP-Adapter" not in art.licence()


def test_the_car_is_drawn_once_and_followed_in_every_painted_scene(studio_art, monkeypatch):
    art, jobs = studio_art
    monkeypatch.setattr(art, "object_ref_on", lambda: True)
    monkeypatch.setattr(art, "clip_scores", lambda ims, texts: [[0.2 + 0.1 * k] for k in range(len(ims))])
    art.raw_pictures(1, SCENES, LINES, "hud")
    ref_job, scene_job = jobs
    assert len(ref_job["images"]) == art.REF_TAKES and all(CAR in im["prompt"] and "grey studio" in im["prompt"]
                                                           and "ref" not in im for im in ref_job["images"])
    ref = Path(ref_job["images"][0]["out"]).parent / f"ref_{art._key(art.ref_prompt(CAR, 'hud'), 0)}.png"
    assert ref.read_bytes() == Path(ref_job["images"][1]["out"]).read_bytes()      # the better-matching take
    by = {im["out"].split("art_")[1][:2]: im for im in scene_job["images"]}
    assert by["01"]["ref"] == str(ref) and by["01"]["ref_scale"] == art.REF_SCALE
    assert by["03"]["ref"] == str(ref) and by["03"]["ref_scale"] < art.REF_SCALE     # tiny in the void: less
    assert "ref" not in by["02"] and "ref" not in by["04"] and "ref" not in by["05"]  # no car, real place, once only
    assert "IP-Adapter" in art.licence()
    jobs.clear()
    art.raw_pictures(1, SCENES, LINES, "hud")                          # a re-render reuses all of it
    assert jobs == []


def test_retakes_and_shots_follow_the_same_reference(studio_art, monkeypatch):
    art, jobs = studio_art
    monkeypatch.setattr(art, "object_ref_on", lambda: True)
    scenes = [dict(SCENES[0], shots=[{"art": "x"}, {"art": "the red car drifting"}]), SCENES[2]]
    art.shot_pictures(1, scenes, "hud")
    assert jobs[-1]["images"][0]["ref"].endswith(".png") and "ref_" in jobs[-1]["images"][0]["ref"]
    monkeypatch.setattr(art, "clip_scores", lambda ims, texts: [[0.0] * len(texts) for _ in ims])
    raws = {0: Path(jobs[-1]["images"][0]["out"]), 1: Path(jobs[-1]["images"][0]["out"])}
    art.fit(1, scenes, LINES[:2], dict(raws), "hud")
    assert all(im.get("ref") for im in jobs[-1]["images"])


def test_new_looks_switch_it_on_for_the_run(monkeypatch):
    from studio import __main__ as cli, art, footage, narration, video
    for mod, name in [(art, "object_ref_on"), (art, "shots_on"), (art, "gen_size"), (art, "photo_real_on"),
                      (art, "model_name"), (video, "type_style"), (footage, "photos_on"), (narration, "tighten")]:
        monkeypatch.setattr(mod, name, getattr(mod, name))
    assert cli._new_looks(["video", "--new-looks"]) and art.object_ref_on() is True


def test_sample_sheet_without_claude(studio_art):
    art, jobs = studio_art
    pytest.importorskip("PIL")
    from PIL import Image
    real = Image.new("RGB", (64, 112), (90, 20, 20))

    def make(job_images):
        for im in job_images:
            real.save(im["out"], format="PNG")
    from studio import engines
    engines.run = lambda kind, worker, job: (jobs.append(job), make(job["images"]), {"images": []})[2]
    out = art.ref_sample()
    assert out.exists() and any(im.get("ref") for im in jobs[-1]["images"])
    assert not any(im.get("ref") for im in jobs[0]["images"])


# ---------- Connor's picks 2-4 (2026-12-11): real cut-outs, photo outlines, SDXL-Lightning ----------

def test_a_real_machine_is_drawn_from_its_own_photo_cut_out(studio_art, monkeypatch, tmp_path):
    art, jobs = studio_art
    from studio import engines, footage
    monkeypatch.setattr(art, "object_ref_on", lambda: True)
    monkeypatch.setattr(art, "cutout_on", lambda: True)
    photo = tmp_path / "clipper.jpg"
    photo.write_bytes(b"jpg")
    monkeypatch.setattr(footage, "photo", lambda name, folder, used=(), **k: (photo, {"id": "PIA1"}))
    probe = "a boxy silver probe with a huge solar wing"
    scenes = [{"art": "the probe launches", "things": [probe], "real": "Europa Clipper"},
              {"art": "the probe drifting", "things": [probe]}, {"art": "the probe at Europa", "things": [probe]}]
    real_run = engines.run
    cut = []

    def run(kind, worker, job):
        if worker == "cutout_worker":
            cut.append(job)
            Path(job["images"][0]["out"]).write_bytes(b"cut")
            return {"images": [{"out": job["images"][0]["out"], "ok": True}]}
        return real_run(kind, worker, job)
    monkeypatch.setattr(engines, "run", run)
    art.raw_pictures(1, scenes, ["a", "b", "c"], "hud")
    assert cut and cut[0]["images"][0]["src"] == str(photo)
    assert len(jobs) == 1                                        # no painted reference was needed
    painted = {im["out"].split("art_")[1][:2]: im for im in jobs[0]["images"]}
    assert painted["02"]["ref"] == cut[0]["images"][0]["out"] and painted["03"]["ref"] == painted["02"]["ref"]
    assert "Segment Anything" in art.licence()


def test_a_broken_machine_is_redrawn_along_the_real_photo_not_shown_twice(studio_art, monkeypatch, tmp_path):
    art, jobs = studio_art
    from studio import video
    monkeypatch.setattr(art, "guide_on", lambda: True)
    monkeypatch.setattr(art, "clip_scores", lambda ims, texts: [[0.3] * len(texts) for _ in ims])
    monkeypatch.setattr(art, "broken", lambda ims, things: [(False, 0.0)] * len(ims))
    scenes = [{"art": "Europa Clipper launching", "real": "Europa Clipper"}, {"art": "the probe at the peak"}]
    photo = tmp_path / "framed_01.png"
    photo.write_bytes(b"png")
    raws = {0: photo, 1: tmp_path / "art_02.png"}
    got = {0: {"id": "PIA1"}}
    done = video.reuse_photos(scenes, raws, got, {1}, video_id=1, lines=["a", "b"], look="hud")
    assert done == [2] and raws[1] != photo and raws[1].name.startswith("guided_02_")
    assert all(im["guide"] == str(photo) and im["guide_scale"] == art.GUIDE_SCALE for im in jobs[-1]["images"])
    monkeypatch.setattr(art, "guide_on", lambda: False)          # off: the real photo is reused, as before
    raws = {0: photo, 1: tmp_path / "art_02.png"}
    assert video.reuse_photos(scenes, raws, {0: {"id": "PIA1"}}, {1}, video_id=1, lines=["a", "b"]) == [2]
    assert raws[1] == photo


def test_sdxl_lightning_is_a_picture_model_choice_off_by_default(monkeypatch):
    from studio import art, config
    assert art.model_name() == "turbo"
    monkeypatch.setattr(config, "general", lambda: {"art_model": "lightning"})
    job = art._job([{"prompt": "x", "out": "y", "seed": 1}])
    assert job["model"] == "lightning" and job["steps"] == 4 and "SDXL-Lightning" in art.licence()


def test_new_looks_switch_cut_outs_and_outlines_on(monkeypatch):
    from studio import __main__ as cli, art, footage, narration, video
    for mod, name in [(art, "object_ref_on"), (art, "cutout_on"), (art, "guide_on"), (art, "shots_on"),
                      (art, "gen_size"), (art, "photo_real_on"), (art, "model_name"), (video, "type_style"),
                      (footage, "photos_on"), (narration, "tighten")]:
        monkeypatch.setattr(mod, name, getattr(mod, name))
    assert art.cutout_on() is False and art.guide_on() is False
    cli._new_looks(["video", "--new-looks"])
    assert art.cutout_on() and art.guide_on()


def test_a_piece_of_photo_is_never_a_reference(tmp_path, monkeypatch):
    """Short 131 (2026-12-22): Vesta's surface close-up was "cut out" as a rectangle, and the painted asteroids copied it."""
    import numpy as np
    from studio import art
    from PIL import Image, ImageDraw
    rock = Image.fromarray(np.random.default_rng(1).integers(140, 250, (300, 400, 3), dtype=np.uint8))
    slab, ball = Image.new("RGB", (512, 896), (128, 128, 128)), Image.new("RGB", (512, 896), (128, 128, 128))
    slab.paste(rock, (56, 298))
    mask = Image.new("L", rock.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 399, 299), fill=255)
    ball.paste(rock, (56, 298), mask)
    slab.save(tmp_path / "slab.png")
    ball.save(tmp_path / "ball.png")
    assert art.cutout("x.jpg", tmp_path / "slab.png") is None                       # also one saved before
    assert art.cutout("x.jpg", tmp_path / "ball.png") == tmp_path / "ball.png"

    def run(tool, worker, job):
        slab.save(job["images"][0]["out"])
        return {"images": [{"ok": True}]}
    monkeypatch.setattr(art.engines, "run", run)
    monkeypatch.setattr(art.engines, "heavy", lambda *a, **k: __import__("contextlib").nullcontext())
    assert art.cutout("x.jpg", tmp_path / "new.png") is None
