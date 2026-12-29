"""Moving the cartoon maker to another computer (builder/move.py): everything it knows comes along, and only one of the two ever makes cartoons."""
import json
import zipfile

import pytest

from builder import api, ask, db, exam, home, move, options, video_dir, worker
from studio import config


@pytest.fixture
def pcs(tmp_path, monkeypatch):
    """go("old") / go("new"): the same code on two computers, each with its own data, settings and name."""
    def go(name):
        root = tmp_path / name
        root.mkdir(exist_ok=True)
        monkeypatch.setenv("JARVIS_STUDIO_DATA", str(root / "studio_data"))
        monkeypatch.setattr(config, "CONFIG", root / "config.json")
        monkeypatch.setattr(move.platform, "node", lambda: name)
        db.reset_connections()
        return root
    yield go
    db.reset_connections()


def _old(go):
    root = go("old")
    (root / "config.json").write_text(json.dumps({"claude_background_per_day": 150, "spotify_client_secret": "S3CRET",
                                                  "studio": {"enabled": True, "autopilot": True, "pixabay_key": "S3CRET", "engines": {"align": "whisperx"}}}), encoding="utf-8")
    pid = db.insert("projects", name="Gus", concept={"name": "Gus"}, sample_ok=1, running="on")
    db.insert("ideas", project_id=pid, title="Next one")
    db.insert("drawings", kind="thing", name="closed curtain", recipe={"parts": []}, state="ready", score=8)
    db.put(f"owed_{pid}", {"since": 1})
    options.save({"claude_per_day": 50})
    for state in ("posted", "held"):
        vid = db.insert("videos", project_id=pid, key=state, state=state, title=state, script={"title": state, "scenes": []})
        f = video_dir(vid)
        db.update("videos", vid, path=str(f / "video.mp4"))
        (f / "covers").mkdir()
        (f / "covers" / "1.jpg").write_bytes(b"jpg")
        (f / "video.mp4").write_bytes(b"film")
        (f / "voice.wav").write_bytes(b"voice")
        (f / "shots" / "000").mkdir(parents=True)
        (f / "shots" / "000" / "f0001.jpg").write_bytes(b"frame")
    (home() / "references").mkdir()
    (home() / "references" / "7.mp4").write_bytes(b"ref")
    db.insert("refs", project_id=pid, path="D:\\Jarvis\\studio_data\\builder\\references\\7.mp4", status="done")
    return root


def test_everything_comes_along_and_the_old_computer_stops(pcs, tmp_path):
    _old(pcs)
    out = tmp_path / "x.zip"
    assert move.export(out, "saucepcnew")["files"] == 5                  # a voice and a cover of both cartoons, and the reference
    assert "saucepcnew" in move.why()
    assert not worker.tick() and not ask.room()[0] and exam.main([]) == 1
    assert "saucepcnew" in api.action({"action": "make", "project": 1})["message"]
    assert db.one("SELECT COUNT(*) n FROM videos")["n"] == 2
    with zipfile.ZipFile(out) as z:
        assert not any(b"S3CRET" in z.read(n) for n in z.namelist()) and not any(n.endswith("video.mp4") for n in z.namelist())
    root = pcs("new")
    (root / "config.json").write_text(json.dumps({"voice": "mine", "studio": {"enabled": True}}), encoding="utf-8")
    got = move.import_(out, only_cartoons=True)
    assert got["cartoons"] == 2 and got["learned_drawings"] == 1 and got["ideas_waiting"] == 1
    assert not move.moved() and db.one("SELECT running FROM projects")["running"] == "stopped" and db.get("owed_1") is None
    assert options.all()["claude_per_day"] == 50
    assert db.one("SELECT path FROM videos WHERE id=2")["path"] is None and (video_dir(2) / "covers" / "1.jpg").is_file()
    ref = db.one("SELECT path FROM refs")["path"]
    assert open(ref, "rb").read() == b"ref" and str(root) in ref
    cfg = json.loads((root / "config.json").read_text(encoding="utf-8"))
    assert cfg["voice"] == "mine" and cfg["studio"]["engines"] == {"align": "whisperx"} and cfg["claude_background_per_day"] == 150
    assert cfg["studio"]["enabled"] is False and cfg["clipper"]["enabled"] is False and cfg["night_school"] is False


def test_the_unposted_videos_can_come_too(pcs, tmp_path):
    _old(pcs)
    move.export(tmp_path / "x.zip", videos=True)
    pcs("new")
    move.import_(tmp_path / "x.zip")
    assert db.one("SELECT path FROM videos WHERE id=1")["path"] is None
    assert open(db.one("SELECT path FROM videos WHERE id=2")["path"], "rb").read() == b"film"


def test_nothing_moves_while_a_cartoon_is_made(pcs, tmp_path):
    _old(pcs)
    db.update("videos", 2, state="making")
    with pytest.raises(move.MoveError, match="still being made"):
        move.export(tmp_path / "x.zip")
    assert not move.moved() and not (tmp_path / "x.zip").exists()


def test_a_failed_export_leaves_the_cartoons_here(pcs, tmp_path, monkeypatch):
    _old(pcs)
    monkeypatch.setattr(move, "_files", lambda v: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        move.export(tmp_path / "x.zip")
    assert not move.moved() and list(tmp_path.glob("x.zip*")) == []


def test_the_old_one_can_have_them_back(pcs, tmp_path):
    _old(pcs)
    move.export(tmp_path / "x.zip")
    with pytest.raises(move.MoveError, match="already"):
        move.export(tmp_path / "y.zip")
    with pytest.raises(move.MoveError, match="this computer"):
        move.import_(tmp_path / "x.zip")
    move.undo()
    assert not move.why() and db.one("SELECT running FROM projects")["running"] == "stopped"


def test_cartoons_that_are_here_are_never_lost(pcs, tmp_path):
    _old(pcs)
    move.export(tmp_path / "x.zip")
    root = pcs("new")
    db.insert("projects", name="Mine")
    with pytest.raises(move.MoveError, match="already"):
        move.import_(tmp_path / "x.zip")
    move.import_(tmp_path / "x.zip", replace=True)
    assert db.one("SELECT name FROM projects")["name"] == "Gus"
    assert len(list((root / "studio_data").glob("builder-before-move-*/builder.db"))) == 1


def test_a_bad_file_changes_nothing(pcs, tmp_path):
    _old(pcs)
    move.export(tmp_path / "x.zip")
    with zipfile.ZipFile(tmp_path / "x.zip", "a") as z:
        z.writestr("data/brand/../../../evil.txt", b"no")
    pcs("new")
    with pytest.raises(move.MoveError, match="bad path"):
        move.import_(tmp_path / "x.zip")
    assert not db.one("SELECT 1 FROM projects") and not list(tmp_path.rglob("evil.txt"))
