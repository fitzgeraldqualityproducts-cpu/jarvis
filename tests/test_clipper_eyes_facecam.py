"""The clipper's eyes (frames of the best moments are looked at before a clip is made) and its facecam finder."""
import json

import numpy as np
import pytest

from clipper import crop, eyes, llm, moments, render


def _cand(start, score=70.0, **more):
    return dict({"start": start, "end": start + 30.0, "duration": 30.0, "score": score, "title": f"at {start}", "transcript": "we won the fight",
                 "scores": {k: 7.0 for k in moments.CRITERIA}, "context_complete": 7.0, "context_ok": True, "measures": {}}, **more)


@pytest.fixture
def video(tmp_path):
    import cv2
    out = tmp_path / "v.mp4"
    w = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), 10, (320, 180))
    for k in range(700):
        f = np.full((180, 320, 3), (k * 3) % 255, np.uint8)
        w.write(f)
    w.release()
    return out


def test_the_best_moments_are_looked_at_and_a_dead_screen_is_turned_down(video, monkeypatch):
    asked = {}

    def looker(prompt, timeout, images):
        asked.update(prompt=prompt, images=[str(i) for i in images])
        import cv2
        assert all(cv2.imread(i).shape == (540, 1440, 3) for i in asked["images"])     # six frames on one picture
        return json.dumps([{"clip": 0, "sees": "a lobby screen, nothing moves", "visual": 1, "matches": False, "dead": True, "note": "menu"},
                           {"clip": 1, "sees": "a fight, then a win", "visual": 9, "matches": True, "dead": False, "note": ""}])
    monkeypatch.setattr(llm, "LOOKER", looker)
    monkeypatch.setattr(llm, "RUNNER", lambda p, t: "[]")           # "Claude is there"
    cands = [_cand(2.0, 72.0), _cand(35.0, 66.0)]
    assert eyes.look(cands, lambda a, b: (str(video), 0.0), {"platform": "twitch"}, {}) == 2
    assert "MOMENT 0" in asked["prompt"] and "moment_1.jpg" in asked["prompt"] and "live stream" in asked["prompt"]
    report = {}
    kept = eyes.judge(cands, {"priorities": {}}, {}, report)
    assert [c["start"] for c in kept] == [35.0] and kept[0]["rank"] == 1
    assert kept[0]["parts"]["seen"] > 0 and "On screen: a fight" in kept[0]["check"]
    assert "nothing to watch on screen" in report["rejected"][0]["why"]


def test_what_was_seen_moves_a_score_by_a_few_points_only():
    plain = moments.score(_cand(0.0), {}, {})
    good = moments.score(_cand(0.0, eyes={"visual": 10, "matches": True}), {}, {})
    poor = moments.score(_cand(0.0, eyes={"visual": 2, "matches": False}), {}, {})
    dead = moments.score(_cand(0.0, eyes={"visual": 0, "dead": True}), {}, {})
    assert good == pytest.approx(plain + 8.0) and poor == pytest.approx(plain - 4.8 - 3.0) and dead <= 45.0
    assert "little to watch on screen" in moments.weaknesses(_cand(0.0, eyes={"visual": 2}), {})


def test_no_look_changes_nothing(video, monkeypatch):
    def broken(prompt, timeout, images):
        raise llm.LLMError("not signed in")
    monkeypatch.setattr(llm, "LOOKER", broken)
    monkeypatch.setattr(llm, "RUNNER", lambda p, t: "[]")
    cands, said = [_cand(2.0)], []
    assert eyes.look(cands, lambda a, b: (str(video), 0.0), {}, {}, log=said.append) == 0
    assert "eyes" not in cands[0] and "transcript alone" in said[0]


def test_a_dead_moment_is_never_made_even_when_it_is_the_only_one():
    c = _cand(0.0, eyes={"visual": 0, "dead": True, "sees": "a menu"})
    report = {}
    assert eyes.judge([c], {}, {}, report) == [] and "nothing to watch" in report["rejected"][0]["why"]


def test_a_moment_the_look_takes_under_the_pass_mark_is_turned_down():
    """Connor's stream, 2026-12-30: two moments fell to 52 and 50 after the look (cut-off 55) and were made anyway."""
    ch = {"min_score": 55}
    good = _cand(0.0, eyes={"visual": 8, "matches": True, "sees": "a fight"})
    poor = _cand(40.0, eyes={"visual": 3, "matches": False, "sees": "he looks down a scope"})
    poor["scores"] = {k: 5.5 for k in moments.CRITERIA}
    report = {}
    kept = eyes.judge([poor, good], ch, {}, report)
    assert [c["start"] for c in kept] == [0.0]
    assert "under the 55 cut-off" in report["rejected"][0]["why"] and "scope" in report["rejected"][0]["why"]
    # none passes: the best is offered, marked weak, only if there was something to watch in it
    okay = _cand(80.0, eyes={"visual": 5, "matches": False, "sees": "he walks around"})
    okay["scores"] = {k: 5.0 for k in moments.CRITERIA}
    kept = eyes.judge([dict(poor), okay], ch, {}, {})
    assert [c["start"] for c in kept] == [80.0] and kept[0]["weak"]
    assert eyes.judge([dict(poor)], ch, {}, {}) == []


def test_the_opening_text_sits_under_the_face_in_the_two_part_picture():
    from clipper import captions
    words = [{"w": "hello", "s": 0.0, "e": 0.5}]
    frame = np.zeros((1920, 1080, 3), np.uint8)
    top = captions.Captioner(words, captions.resolve("bold", {}, {}), hook_text="He never saw it coming")._hook(frame, 0.1)
    low = captions.Captioner(words, captions.resolve("bold", {}, {}), hook_text="He never saw it coming", hook_bottom=0.375)._hook(frame, 0.1)
    assert top[1] == int(1920 * 0.15)
    assert low[1] + low[3] == int(1920 * 0.375) and low[1] > 1920 * 0.22        # ends just under the join, clear of the face



# ---------- the facecam ----------

def _stream(cam, n=100, face=(0.03, 0.045), seen=1.0, game_faces=False):
    """A clip's analysis and the average / movement pictures of a 640x360 stream with a facecam in the box cam."""
    x0, y0, x1, y1 = cam
    rng = np.random.default_rng(3)
    mean = rng.uniform(95, 105, (360, 640)).astype(np.float32)            # the game, blurred to grey by its own movement
    moved = np.full((360, 640), 25.0, np.float32)
    a, b, c, d = int(x0 * 640), int(y0 * 360), int(x1 * 640), int(y1 * 360)
    mean[b:d, a:c] = 40.0                                                  # the room behind the streamer: always the same
    moved[b:d, a:c] = 1.0
    fx, fy = (x0 + x1) / 2, (y0 + y1) / 2
    samples = []
    for i in range(n):
        faces = [(fx - face[0] / 2, fy - face[1] / 2, face[0], face[1] * 1.3, 0.9)] if i < n * seen else []
        if game_faces and i % 3 == 0:                                      # a face in the game: it wanders
            faces.append((0.3 + 0.004 * i, 0.5, 0.05, 0.07, 0.8))
        samples.append({"t": i / 5, "faces": faces, "act": [0.0] * len(faces), "motion": None, "cut": False})
    an = {"w": 640, "h": 360, "samples": samples}
    an["cams"] = crop._cams(an, mean, moved)
    return an


@pytest.mark.parametrize("cam", [(0.0, 0.0, 0.2, 0.22), (0.8, 0.36, 0.98, 0.54), (0.78, 0.75, 1.0, 1.0)])
def test_a_facecam_is_found_with_its_box_in_a_corner_or_on_a_side(cam):
    an = _stream(cam, game_faces=True)
    p = crop.plan(an, 20.0)
    assert p["layout"] == "stack" and p["found"] == "seen"
    assert p["rect"] == pytest.approx(list(cam), abs=0.02)


def test_a_small_face_on_a_side_without_a_box_is_a_person_not_a_facecam():
    an = _stream((0.8, 0.36, 0.98, 0.54))
    an["cams"] = [dict(c, rect=None) for c in an["cams"]]                  # e.g. a guest sitting at the side of a wide shot
    assert crop.plan(an, 20.0)["layout"] == "track"


def test_a_streamer_who_looks_away_is_framed_where_the_camera_was_before():
    cam = (0.8, 0.36, 0.98, 0.54)
    hint = {"cam": crop.plan(_stream(cam), 20.0)["cam"], "rect": list(cam)}
    rare = _stream(cam, seen=0.12)                                         # the face is found in one frame out of eight
    assert crop.plan(rare, 20.0)["layout"] != "stack"
    p = crop.plan(rare, 20.0, hint=hint)
    assert p["layout"] == "stack" and p["found"] == "remembered" and p["rect"] == list(cam)
    gone = _stream(cam, seen=0.0)                                          # no face there at all: the camera may be off
    assert crop.plan(gone, 20.0, hint=hint)["layout"] != "stack"


def test_the_top_of_a_stack_shows_only_the_inside_of_the_facecam_box():
    frame = np.zeros((1080, 1920, 3), np.uint8)
    frame[:] = (0, 0, 255)                                                 # the game: red
    frame[389:583, 1560:1882] = (0, 255, 0)                                # the facecam: green
    p = {"layout": "stack", "cam": [0.896, 0.45, 0.048], "rect": [0.8125, 0.36, 0.98, 0.54], "top_share": 0.36}
    out = render.compose(frame, p, 0.0)
    top = out[:int(1920 * 0.36)]
    assert (top[..., 1] > 200).mean() > 0.99 and (top[..., 2] < 50).mean() > 0.99      # no game around the camera
    assert (out[800:, :, 2] > 200).mean() > 0.99                                       # and no camera in the game
    old = render.compose(frame, dict(p, rect=None), 0.0)                               # sized from the face alone, as before
    assert old.shape == out.shape


def test_a_funny_moment_is_not_marked_down_for_an_ordinary_screen():
    """Connor, 2026-12-30: "the clipper should find funny moments too". A joke is carried by the words."""
    seen = {"visual": 3, "matches": False}
    plain = moments.score(_cand(0.0), {}, {})
    game = moments.score(_cand(0.0, category="gameplay", eyes=dict(seen)), {}, {})
    funny = moments.score(_cand(0.0, category="funny", eyes=dict(seen)), {}, {})
    assert game == pytest.approx(plain - 6.2) and funny == pytest.approx(plain - 2.0)
    assert moments.score(_cand(0.0, category="funny", eyes={"visual": 0, "dead": True}), {}, {}) <= 45.0      # a dead screen still counts
    assert moments.weaknesses(_cand(0.0, category="funny", eyes={"visual": 5, "matches": False}), {}) == \
        [w for w in moments.weaknesses(_cand(0.0, category="funny"), {})]
    assert "funny" in moments.STREAM.lower()


def test_laughing_on_camera_over_a_menu_is_not_a_dead_screen(video, monkeypatch):
    cands = [_cand(0.0, category="funny", laughs=2), _cand(35.0, category="funny")]
    asked = {}

    def fake(prompt, timeout, images):
        asked["prompt"] = prompt
        return json.dumps([{"clip": 0, "sees": "the match-end screen, he laughs on camera", "visual": 2, "matches": True, "dead": True},
                           {"clip": 1, "sees": "a menu", "visual": 1, "matches": False, "dead": True}])
    monkeypatch.setattr(llm, "LOOKER", fake)
    monkeypatch.setattr(llm, "RUNNER", lambda p, t: "[]")
    assert eyes.look(cands, lambda a, b: (str(video), 0.0), {"platform": "twitch"}, {}) == 2
    assert "laughter is heard in it" in asked["prompt"] and "picked as: funny" in asked["prompt"]
    assert cands[0]["eyes"]["dead"] is False and cands[0]["eyes"]["visual"] == 4.0 and cands[1]["eyes"]["dead"] is True
    assert eyes.MOST >= 12
