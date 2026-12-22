"""Short 127's fourth make (2026-12-22): a tie kept the version with a major problem, the Great Pyramid was the one next
door again, and a painted person on a beach came out nearly undressed."""
import json
from pathlib import Path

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
