"""Short 127's fourth make (2026-12-22): a tie kept the version with a major problem, the Great Pyramid was the one next
door again, and a painted person on a beach came out nearly undressed."""
import json
from pathlib import Path

import pytest

from studio import db, director, picfix
from test_studio_foundation import studio_home  # noqa: F401


def _cuts(tmp_path, best_major, now_major, now_score=6):
    vid = db.insert("INSERT INTO videos(idem_key, state, title) VALUES(?,?,?)", f"t{best_major}{now_major}{now_score}",
                    "rendering", "Tie")
    path, best = tmp_path / "short.mp4", tmp_path / "best" / "short.mp4"
    best.parent.mkdir(exist_ok=True)
    best.write_bytes(b"cut 1")
    path.write_bytes(b"cut 2")
    now = {"score": now_score, "major": now_major}
    meta = {"best_cut": {"score": 6.0, "round": 0, "path": str(best), "final_review": {"score": 6, "major": best_major}},
            "final_review": now, "redo_round": 1}
    db.run("UPDATE videos SET path=?, meta=? WHERE id=?", str(path), json.dumps(meta), vid)
    return vid, path, now


def test_on_a_tie_the_cut_with_fewer_major_problems_stays(studio_home, tmp_path):
    vid, path, now = _cuts(tmp_path, best_major=1, now_major=0)
    assert not picfix.restore_best(vid) and path.read_bytes() == b"cut 2"
    assert picfix.remember_cut(vid, now)                      # and it becomes the best one kept
    assert json.loads(db.video(vid)["meta"])["best_cut"]["final_review"]["major"] == 0


def test_a_full_tie_or_a_worse_redo_still_puts_the_first_back(studio_home, tmp_path):
    vid, path, now = _cuts(tmp_path, best_major=1, now_major=1)
    assert not picfix.remember_cut(vid, now)
    assert picfix.restore_best(vid) and path.read_bytes() == b"cut 1"
    vid, path, _ = _cuts(tmp_path, best_major=0, now_major=1)
    assert picfix.restore_best(vid) and path.read_bytes() == b"cut 1"
    vid, path, _ = _cuts(tmp_path, best_major=2, now_major=0, now_score=5)   # the score still counts first
    assert picfix.restore_best(vid) and path.read_bytes() == b"cut 1"


def test_people_are_painted_dressed():
    src = (Path(picfix.__file__).parent / "workers" / "sdxl_worker.py").read_text(encoding="utf-8")
    assert 'NEGATIVE_REALVIS = ("nudity, swimwear, "' in src
    assert "Never swimwear" in director.RULES


# ---------- the right pyramid ----------

def test_the_pyramid_never_comes_from_a_library_that_cannot_say_which(tmp_path, monkeypatch):
    from studio import footage, photofirst
    asked = []
    monkeypatch.setattr(footage, "commons_on", lambda: True)
    monkeypatch.setattr(footage, "commons_photo",
                        lambda word, folder, used, query=None: (asked.append(query), (None, "busy"))[1])
    monkeypatch.setattr(photofirst, "pixabay_photo", lambda *a, **k: pytest.fail("asked Pixabay"))
    got, why = photofirst.find("pyramid", tmp_path)
    assert got is None and "busy" in why and asked[0] == "Pyramid of Khufu" and len(asked) == 3


def test_a_painting_of_the_pyramid_is_not_a_photo():
    from studio import footage
    assert footage.COMMONS_SKIP.search("Lepsius expedition, watercolor") and footage.COMMONS_SKIP.search("a Daguerreotype")
    assert not footage.COMMONS_SKIP.search("Khufu Pyramid (2347083369).jpg")


def test_a_busy_commons_uses_the_kept_answer(tmp_path, monkeypatch):
    import os
    import time
    from studio import engines, footage
    monkeypatch.setattr(engines, "outputs_dir", lambda *a: tmp_path.joinpath(*a))
    monkeypatch.setattr(footage, "COMMONS_GET", None)
    monkeypatch.setattr(footage, "BUSY_WAIT", 0)
    good, calls = {"query": {"pages": {"1": {"title": "File:Khufu Pyramid.jpg"}}}}, []
    answers = [good]
    monkeypatch.setattr(footage, "_commons_get",
                        lambda url: (calls.append(url), answers[0])[1])
    assert footage._commons_search("Pyramid of Khufu") == good and len(calls) == 1
    assert footage._commons_search("Pyramid of Khufu") == good and len(calls) == 1      # kept, not asked again
    answers[0] = {"error": {"info": "Search is currently too busy"}}
    f = next((tmp_path / "commons_searches").glob("*.json"))
    os.utime(f, (time.time() - 40 * 86400,) * 2)
    assert footage._commons_search("Pyramid of Khufu") == good and len(calls) == 3      # old, but Commons is busy
    with pytest.raises(RuntimeError):
        footage._commons_search("something never asked")
    answers[0] = {"query": {}}
    assert footage._commons_search("nothing found") == {"query": {}}                    # an empty answer isn't kept
    assert len(list((tmp_path / "commons_searches").glob("*.json"))) == 1
