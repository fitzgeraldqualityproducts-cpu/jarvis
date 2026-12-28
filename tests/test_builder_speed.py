"""The cartoon maker's speed: plain shapes are copied instead of made by Blender's slow "add" commands, and every step is timed."""
import re
from pathlib import Path

import pytest

from builder import clock, db

WORKER = Path(__file__).resolve().parent.parent / "builder" / "blender_worker.py"


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    yield
    db.reset_connections()


def test_no_shape_is_made_with_blenders_slow_commands():
    """bpy.ops goes through the whole scene every time: 330 of the 345 seconds it took to build the 42 shots of cartoon 37 (2026-12-28). Shapes come from _shape() and
    _torus(), and nothing may lean on "the object Blender made last"."""
    src = WORKER.read_text(encoding="utf-8")
    assert set(re.findall(r"bpy\.ops\.(\w+\.\w+)", src)) == {"wm.read_factory_settings", "preferences.addon_enable", "render.render"}
    assert "bpy.context.object" not in src and "selected_objects" not in src and "view_layer.objects.active" not in src
    assert "MATS.clear(), SHAPES.clear()" in src                       # a new scene throws the old shapes away, so no copy is taken from one that's gone


def test_a_ball_keeps_its_size_in_the_shape_not_in_the_object():
    """Drops and other small things grow from scale 1 with keys of their own, so a ball's size has to be in its points."""
    src = WORKER.read_text(encoding="utf-8")
    ball = src[src.index("def ball("):src.index("def tube(")]
    assert "_sized(" in ball and ".scale" not in ball
    assert "o.data.transform(" in src[src.index("def _sized("):src.index("def box(")]
    assert "src.copy()" in src[src.index("def _shape("):src.index("def _torus(")]      # everybody gets a shape of their own: a blanket that is bent bends nothing else


def test_steps_add_up_over_restarts_and_never_stop_the_work():
    with clock.step(7, "drawing"):
        pass
    db.put("minutes_7", {"drawing": 600.0, "voice": 45.0})
    with clock.step(7, "drawing"):
        pass
    took = clock.steps(7)
    assert 600 <= took["drawing"] < 601 and took["voice"] == 45
    with pytest.raises(ValueError):                                    # what goes wrong inside is still seen, and its time still counts
        with clock.step(7, "sound"):
            raise ValueError("no music")
    assert "sound" in clock.steps(7)


def test_told_in_minutes_longest_first_with_the_waiting():
    db.put("minutes_3", {"voice": 540, "drawing": 1020, "putting together": 40})
    assert clock.told(3) == "27 min: drawing 17, voice 9, putting together 40 s"
    assert clock.told(3, started=1000, now=1000 + 1600 + 1800) == "57 min: drawing 17, voice 9, putting together 40 s, waiting 30"
    assert clock.told(99) == ""
