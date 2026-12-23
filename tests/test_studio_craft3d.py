"""NASA's own 3D models of named spacecraft, filmed moving (Connor's pick 2026-12-22; off until a held test is OK'd)."""
import json
from pathlib import Path

import pytest
from PIL import Image

from studio import craft, craft3d, footage

VOYAGER = {"type": "headline", "real": "Voyager 1", "art": "Voyager 1 sails through black space, its white dish gleaming"}


def _names(real, **more):
    row = craft3d.model_for(dict({"real": real, "art": f"{real} drifting among the stars"}, **more))
    return row and row[3]


def test_only_a_named_deep_space_machine_gets_its_model():
    assert _names("Voyager 1") == _names("Voyager 2 spacecraft") == _names("NASA's Voyager") == "Voyager"
    assert _names("James Webb Space Telescope") == "James Webb Space Telescope" and _names("Pioneer 11") == "Pioneer 10"
    assert _names("Parker Solar Probe") == "Parker Solar Probe" and _names("Juno") == "Juno"
    for other in ("space probe", "Hubble", "International Space Station", "Perseverance rover", "Jupiter", "Mercury", "", None,
                  "Voyager Golden Record", "Voyager 1 launch", "Saturn seen from Cassini", "Cassini at Saturn", "Voyager antenna in Canberra",
                  "Voyager map"):
        assert not _names(other), other
    assert not _names("Voyager 1", art="engineers bolt Voyager together in a clean room")
    assert not _names("Voyager 1", art="a Titan rocket launches Voyager")


@pytest.fixture
def drawn(monkeypatch, tmp_path):
    """Blender swapped out: every shot's frames are flat pictures. Returns the shots asked for."""
    from builder import blender
    from studio import engines
    shots = []

    def draw(job):
        assert Path(job["model"]).stat().st_size and (job["W"], job["H"]) == (1080, 1920)
        for s in job["shots"]:
            shots.append(s)
            Path(s["folder"]).mkdir(parents=True, exist_ok=True)
            for i in range(1 if "only" in s else s["n"]):
                Image.new("RGB", (108, 192), (60, 70 + i % 100, 90)).resize((1080, 1920)).save(Path(s["folder"]) / f"{i + 1:05d}.jpg")
        return {"clips": [{"out": s["folder"], "ok": True} for s in job["shots"]]}
    monkeypatch.setattr(blender, "RUNNER", draw)
    monkeypatch.setattr(blender, "installed", lambda: True)
    monkeypatch.setattr(blender, "engine", lambda: "eevee")
    monkeypatch.setattr(engines, "outputs_dir", lambda *a: Path(tmp_path, "out", *a).mkdir(parents=True, exist_ok=True) or
                        Path(tmp_path, "out", *a))
    monkeypatch.setattr(engines, "free_gb", lambda: 8.0)
    monkeypatch.setattr(engines, "heavy", lambda what, wait=900: __import__("contextlib").nullcontext())
    got = []
    monkeypatch.setattr(craft3d, "GET", lambda url: got.append(url) or b"0" * craft3d.MODELS[0][2])
    monkeypatch.setattr(craft3d, "FORCE", True)
    monkeypatch.setattr(craft3d, "_films", {})
    shots_and = type("Shots", (list,), {})(shots)
    shots_and.shots, shots_and.urls = shots, got
    return shots_and


def test_each_scene_gets_another_move_and_the_model_is_fetched_once(drawn, tmp_path):
    used = set()
    first, a = craft.photo(VOYAGER, "Voyager 1", tmp_path, used=used, opening=True)
    used.add(a["id"])
    ids = [a["id"]]
    for _ in range(4):
        p, info = craft3d.photo(VOYAGER, "Voyager 1", tmp_path, used=used)
        if p:
            used.add(info["id"])
            ids.append(info["id"])
    assert ids == ["model_voyager_circle", "model_voyager_leave", "model_voyager_pass", "model_voyager_arrive"]
    assert Image.open(first).size == (1080, 1920) and drawn.shots[0]["sky"] and not drawn.shots[1]["sky"]
    assert len(drawn.urls) == 1 and drawn.urls[0].startswith("https://raw.githubusercontent.com/nasa/") and "%20" in drawn.urls[0]
    assert a["shows"] == "craft" and a["drawn"] and a["credit"].startswith("3D model: NASA (Voyager")


def test_off_or_broken_it_is_the_nasa_photo_as_before(drawn, monkeypatch, tmp_path):
    from builder import blender
    monkeypatch.setattr(craft, "views", lambda name, folder: [(tmp_path, {"id": "PIA1", "title": "Voyager"})])
    monkeypatch.setattr(craft3d, "FORCE", False)
    assert craft3d.on() is False                                     # ships switched off
    assert craft.photo(VOYAGER, "Voyager 1", tmp_path)[1]["id"] == "PIA1" and not drawn.shots
    monkeypatch.setattr(craft3d, "FORCE", True)

    def fails(job):
        raise blender.BlenderError("no graphics card")
    monkeypatch.setattr(blender, "RUNNER", fails)
    assert craft.photo(VOYAGER, "Voyager 1", tmp_path)[1]["id"] == "PIA1"
    monkeypatch.setattr(craft3d, "GET", lambda url: b"cut short")
    assert craft.photo(VOYAGER, "Voyager 1", tmp_path)[1]["id"] == "PIA1"


def test_the_moves_fill_their_scenes_and_never_repeat(drawn, tmp_path):
    from clipper import media
    pic, info = craft3d.photo(VOYAGER, "Voyager 1", tmp_path, used={"model_voyager_circle"})
    photos = {1: info, 2: dict(info), 0: {"id": "PIA1"}, 3: dict(info)}          # 2 keeps the peak's picture; 3 is covered
    used, n = {}, len(drawn.shots)
    out = craft3d.moves([{}, VOYAGER, VOYAGER, VOYAGER], [0, 1, 2, 2.5, 3], photos, tmp_path, used, counter={1}, skip={3}, extra=.35)
    assert set(out) == {1, 2} and out[1] == {"video": "model3d_02.mp4", "kind": "model3d"}
    a, b = drawn.shots[n:]
    assert a["move"] == "leave" and b["move"] != "leave" and (a["n"], b["n"]) == (40, 26)
    assert abs(media.probe(tmp_path / "model3d_02.mp4")["duration"] - 40 / 30) < .1
    assert used["models3d"].startswith("NASA 3D models filmed: 2 scenes") and not list((tmp_path / "out/models3d/frames").glob("*"))


def test_black_space_round_a_filmed_machine_is_no_fault(tmp_path):
    from studio import picfix
    p = tmp_path / "a.png"
    Image.new("RGB", (1080, 1920)).save(p)
    raws, photos = {0: p}, {0: {"model3d": {"name": "Voyager"}, "shows": "craft"}}
    assert not picfix.fix_dark(None, [VOYAGER], ["x"], raws, photos, {}, "hud") and raws == {0: p}


def test_the_worker_is_plain_python_for_blender():
    import ast
    tree = ast.parse(craft3d.WORKER.read_text(encoding="utf-8"))
    moves = next(n for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == "MOVES")
    names = {k.value for k in moves.value.keys}
    assert names == set(craft3d.LATER) == set(craft3d.STILL_AT) and craft3d.OPENING in names
    for v in craft3d.VIEWS.values():
        assert set(v) <= names | {"far", "lift"}
    assert set(craft3d.VIEWS) <= {m[3] for m in craft3d.MODELS}
    assert footage.LICENCES["nasa"]
    json.dumps(craft3d.VIEWS)


def test_short_136_framing_and_long_scenes(drawn, tmp_path):
    """2026-12-23, the first held test: the question covered the machine, the ruler card covered it too, and one view was
    held for over 8 seconds."""
    _, opening = craft3d.photo(VOYAGER, "Voyager 1", tmp_path, opening=True)
    _, plain = craft3d.photo(VOYAGER, "Voyager 1", tmp_path)
    _, card = craft3d.photo(dict(VOYAGER, type="measure"), "Voyager 1", tmp_path)
    assert opening["model3d"]["aim"] * 1920 > 1200 and card["model3d"]["aim"] * 1920 < 400
    assert card["model3d"]["far"] > plain["model3d"]["far"]
    n = len(drawn.shots)
    out = craft3d.moves([{}, VOYAGER, {}], [0, 1, 5.2, 6], {1: plain}, tmp_path, {}, extra=.35)
    a, b = drawn.shots[n:]
    assert set(out) == {1} and a["move"] != b["move"] and (a["n"], b["n"]) == (63, round(4.55 * 30) - 63)
    from clipper import media
    assert abs(media.probe(tmp_path / out[1]["video"])["duration"] - 4.55) < .1


def test_a_number_or_a_card_stays_clear_of_the_machine(drawn, tmp_path):
    """The second make of Short 136: its "1 day old" was written on the craft, and its lower half crossed "16 billion mi"."""
    number = craft3d.photo(dict(VOYAGER, type="number"), "Voyager 1", tmp_path)[1]
    assert number["model3d"]["aim"] == craft3d.AIM_NUMBER and "calm" not in number["model3d"]
    ruler, seen = dict(VOYAGER, type="measure"), []
    for _ in range(3):
        seen.append(craft3d.photo(ruler, "Voyager 1", tmp_path, used=[s["id"] for s in seen])[1])
    assert [s["model3d"]["move"] for s in seen] == ["pass", "arrive", "circle"] and all(s["model3d"]["calm"] for s in seen)
    n = len(drawn.shots)
    craft3d.moves([{}, ruler, {}], [0, 1, 5.2, 6], {1: seen[0]}, tmp_path, {})
    assert [s["move"] for s in drawn.shots[n:]] == ["pass", "arrive"] and all(s["calm"] for s in drawn.shots[n:])
