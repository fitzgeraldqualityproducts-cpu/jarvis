"""The lively camera (2026-12-12): top science Shorts' pictures keep moving (gold set movement 2.8-6.3, standing
still 4-38% of the time); ours eased in and out of small moves (1.8, still 71%). Off until Connor OKs a sample."""
import numpy as np

from test_studio_foundation import studio_home  # noqa: F401


def test_the_camera_stays_calm_until_switched(studio_home, monkeypatch):  # noqa: F811
    from studio import config, motion
    assert motion.camera_mode() == "calm"
    config.set_values(camera="lively")
    assert motion.camera_mode() == "lively"


def test_a_lively_clip_never_stands_still(tmp_path, monkeypatch):
    from PIL import Image
    from studio import goldset, motion
    rng = np.random.default_rng(1)
    a = (rng.random((96, 54, 3)) * 255).astype("uint8")
    img = Image.fromarray(a).resize((1080, 1920), Image.BICUBIC)
    depth = np.linspace(0, 1, 1920, dtype=np.float32)[:, None] * np.ones((1, 1080), np.float32)
    out = {}
    for mode in ("calm", "lively"):
        monkeypatch.setattr(motion, "camera_mode", lambda m=mode: m)
        p = motion.depth_clip(img, depth, 7.0, 0, tmp_path / f"{mode}.mp4")     # a long scene, like video 87's 18 s
        mv = np.array(goldset.picture_stats(p)["moves"])
        out[mode] = (mv.mean(), (mv < goldset.STILL_DIFF).mean())
    assert out["lively"][1] == 0.0 and out["calm"][1] > 0.1          # eased start and stop read as a still picture
    assert out["lively"][0] > out["calm"][0] * 1.5


def test_lively_flag_is_for_one_run_only(studio_home, monkeypatch):  # noqa: F811
    from studio import __main__ as cli, motion
    assert not cli._lively(["test"])
    monkeypatch.setattr(motion, "camera_mode", motion.camera_mode)
    assert cli._lively(["test", "--lively"]) and motion.camera_mode() == "lively"


def test_a_long_scene_is_reframed_every_few_seconds_and_starts_on_the_picture():
    from studio import motion
    assert motion.segment(0.0, 18) == (0, 0.0) and motion.segment(2.6, 18)[0] == 1
    assert motion.segment(7.6, 7.9)[0] == 2                       # a 0.4 s tail joins the framing before it
    assert motion.flat_lively(0.0, 18, 0) == (1.0, 0, 0)          # frame 0 is exactly the picture (hook, loop)
    a, b = motion.flat_lively(2.4, 18, 0), motion.flat_lively(2.6, 18, 0)
    assert a != b and b[0] >= 1.0
    depth = np.zeros((40, 30), np.float32)
    mx, my = motion.lively_maps(depth, 0.0, 18, 0, W=30, H=40)
    xs, ys = np.meshgrid(np.arange(30, dtype=np.float32), np.arange(40, dtype=np.float32))
    assert np.allclose(mx, xs) and np.allclose(my, ys)
    for t in np.arange(0, 18, 0.5):                                # the picture always covers the frame
        s, x, y = motion.flat_lively(float(t), 18, 1)
        assert abs(x) <= (s - 1) * 1080 / 2 + 1e-6 and abs(y) <= (s - 1) * 1920 / 2 + 1e-6


def test_long_scenes_get_a_new_picture_about_every_few_seconds():
    from studio import art
    scenes = [{"art": "a giant moon over a desert"}, {"art": "Saturn's rings", "shots": [{"art": "Saturn"},
                                                                                       {"art": "ring ice"}]},
              {"art": "a NASA probe"}, {"art": "a short line"}, "not a scene"]
    got = art.fill_shots(scenes, [18.0, 5.0, 9.0, 1.5, 4.0], skip={2})
    assert len(got[0]["shots"]) == art.MAX_SHOTS                         # 18 s: capped at 5 pictures
    assert got[0]["shots"][0]["art"] == "a giant moon over a desert"
    assert got[0]["shots"][1] == {"art": "close-up detail of a giant moon over a desert", "camera": "push-in",
                                  "shows": "a giant moon over a desert", "auto": True}
    assert got[1]["shots"] == scenes[1]["shots"]                         # the planner's 2 shots already fit 5 s
    assert got[2] is scenes[2] and got[3] is scenes[3] and got[4] == "not a scene"   # real photo, short, junk
    assert "shots" not in scenes[0]                                      # the input isn't changed
