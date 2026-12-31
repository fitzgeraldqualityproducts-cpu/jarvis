"""The movements of real bodies (builder/recorded.py, builder/motions): every one has its file, and none is used where it can't work."""
import json
from pathlib import Path

import pytest

from builder import acting, artist, db, noises, options, recorded, stage

FOLDER = Path(__file__).resolve().parent.parent / "builder" / "motions"


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    yield
    db.reset_connections()


def _shot(does, place="living_room", say="you stop there", spot="middle", **more):
    x = stage.tidy({"cast": [{"who": "gus", "spot": spot, "does": does, "mood": "sad", **more}], "things": [], "camera": {"shot": "medium", "move": "still", "on": "gus"}}, place)
    return dict(x, say=say)


def _order(x, tmp_path, place="living_room"):
    return stage.order(x, place, False, 3, tmp_path)


def test_every_movement_has_a_whole_file_and_a_plain_gesture():
    assert recorded.MOVES and {f"{k.replace(chr(32), chr(95))}.json" for k in recorded.MOVES} == {f.name for f in FOLDER.glob("*.json")}
    for name, m in recorded.MOVES.items():
        d = json.loads((FOLDER / f"{name.replace(' ', '_')}.json").read_text(encoding="utf-8"))
        rows = len(d["way"])
        assert rows > 10 and all(len(v) == rows for v in [*d["up"].values(), *d["turns"].values()]) and len(d["up"]) >= 2 and len(d["ends"]) == 2, name
        assert {"hips", "spine", "neck", "head", *(f"{q} {s}" for q in ("arm", "fore", "leg", "shin") for s in "LR")} <= set(d["turns"]), name
        assert "loop" not in d or 0 <= d["loop"][0] < d["loop"][1] < rows, name
        assert name not in stage.DOES and m["about"] and m["like"] and set(m["like"]) <= set(stage.DOES), name


@pytest.mark.parametrize("name", list(recorded.MOVES))
def test_a_movement_is_on_the_lists_and_reaches_the_drawing_step(name, tmp_path):
    assert name in stage.names() and name in stage.menu()
    x = _shot(name)
    o = _order(x, tmp_path)
    assert x["cast"][0]["does"] == name and o["cast"][0]["does"] == name and (o["learned"]["action"][name]["poses"] if name in recorded.DRAWN else o["learned"]["action"][name]["recorded"])


def test_where_it_cannot_work_the_plain_gesture_does_it(tmp_path):
    name, like = next((k, m["like"][0]) for k, m in recorded.MOVES.items())
    assert _order(_shot(name, "space"), tmp_path, "space")["cast"][0]["does"] == like
    options.save({"body_moves": 0})
    o = _order(_shot(name), tmp_path)
    assert o["cast"][0]["does"] == like and "recorded" not in str(o.get("learned"))
    assert name not in stage.names().replace(like, "") and "WHOLE BODY" not in stage.menu() and not recorded.verbs()


def test_who_ends_up_on_the_floor_is_still_there_in_the_next_shot():
    name = next(k for k in recorded.MOVES if recorded.flat(k))
    scenes = [{"place": "living_room", "shots": [_shot(name), _shot("fall")]}]
    a, b = stage.carry(scenes)[0]["shots"]
    assert not a["cast"][0].get("down") and b["cast"][0]["down"]


def test_the_words_ask_for_it_and_the_gestures_it_stands_for_count():
    assert any(does[0] == "collapse" for who, does in acting.told("gus collapses"))
    x = _shot("collapse", say="gus falls")
    assert {"collapse", "fall"} <= acting._doing(x)


def test_a_falling_body_is_heard():
    name = next(k for k, m in recorded.MOVES.items() if m.get("lands"))
    x = dict(_shot(name), place="living_room", from_=2.0, seconds=3.0)
    assert any(q["noise"] == "body fall" and abs(q["t"] - 2 - recorded.MOVES[name]["lands"]) < .1 for q in noises.cues([x]))


def test_a_learned_drawing_never_hides_one_of_these():
    assert set(recorded.MOVES) <= artist._built_in("action")
