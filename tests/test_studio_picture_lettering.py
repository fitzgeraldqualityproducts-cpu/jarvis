"""Video 102 (2026-12-17, "One Chip Has 25 Transistors for Every Human") passed its script and died at QA, marked
permanent, on "words on screen read back": a background circuit board had "AI" printed on a chip. Stray words are
now traced to the picture on screen then, that picture is redone once and the Short re-checked; drawn pictures
with writing in them are redone before the render."""
import json

from studio import db, picfix, screentext

FAIL = [{"name": "words on screen read back", "passed": False, "detail": "\"AI\" on screen at 6 s isn't in the script"}]


def _video(**meta):
    vid = db.insert("INSERT INTO videos(state, title) VALUES ('validating', 'Chip')")
    base = {"scenes": [{"art": "a hand"}, {"art": "a chip"}, {"art": "a crowd"}],
            "render": {"line_starts": [0.0, 4.0, 9.0]}, "screen_stray": [{"text": "AI", "t": 6.0}]}
    db.set_video(vid, meta=json.dumps(dict(base, **meta)))
    return vid


def test_the_read_back_lists_stray_words_with_their_time():
    rows = [{"t": t, "text": "AI", "box": (400, 600, 460, 640), "score": 0.95} for t in (6.0, 6.5)]
    rows += [{"t": 6.0, "text": "every human", "box": (200, 1300, 800, 1380), "score": 0.95}]
    res = screentext.check("x.mp4", ["Every human"], seen=rows, reader=lambda p: [])
    assert res["block"] and res["stray"] == [{"text": "AI", "t": 6.0}]


def test_lettering_in_a_picture_is_found():
    reader = lambda p: [("AI", (0, 0, 9, 9), 0.95), ("~", (0, 0, 1, 1), 0.99), ("CPU", (0, 0, 9, 9), 0.4)]
    assert screentext.lettering("chip.png", reader) == ["AI"]
    assert screentext.lettering("sky.png", lambda p: []) == []
    assert "no text" in picfix.fix_words("lettering in the picture: AI")


def test_stray_words_send_their_picture_back_once():
    assert picfix.scene_at(6.0, [0.0, 4.0, 9.0]) == 1 and picfix.scene_at(0.0, [0.0, 4.0]) == 0
    vid = _video()
    assert picfix.text_request(vid, FAIL)
    meta = json.loads(db.video(vid)["meta"])
    assert list(meta["redo"]) == ["1"] and meta["redo"]["1"].startswith(picfix.TEXT_TAG) and "AI" in meta["redo"]["1"]
    assert "redo_round" not in meta                           # the final review keeps its own redo round
    picfix.clear(vid)
    assert not picfix.text_request(vid, FAIL)                  # once per Short: then it fails as before


def test_other_failures_still_fail_at_once():
    vid = _video()
    assert not picfix.text_request(vid, FAIL + [{"name": "file decodes cleanly", "passed": False, "detail": "x"}])
    assert not picfix.text_request(_video(screen_stray=[]), FAIL)
    assert not picfix.text_request(_video(render={}), FAIL)            # no line times: no scene to blame


def test_validation_redoes_the_picture_instead_of_failing(monkeypatch):
    from studio import pipeline, qa, video

    class Ctx:
        def beat(self, s):
            pass
    vid = _video()
    monkeypatch.setattr(picfix, "request", lambda v, fr: False)
    monkeypatch.setattr(video, "metadata", lambda v: {})
    monkeypatch.setattr(qa, "check", lambda v: {"ok": False, "checks": FAIL, "failed": FAIL})
    assert pipeline.validating(dict(db.video(vid)), Ctx()) == "rendering"
    assert json.loads(db.video(vid)["meta"])["redo"]["1"].startswith(picfix.TEXT_TAG)


def test_drawn_pictures_with_writing_are_redone_before_the_render(monkeypatch, tmp_path):
    raws = {0: tmp_path / "a.png", 1: tmp_path / "chip.png", 2: tmp_path / "photo.png"}
    for p in raws.values():
        p.write_bytes(b"x")
    asked = []

    def redo(video_id, scenes, lines, k, raws_, look, issue="", **kw):
        asked.append((k, issue))
        return tmp_path / f"new{k}.png", "redone"
    monkeypatch.setattr(picfix, "redo", redo)
    reader = lambda p: [("AI", (0, 0, 9, 9), 0.95)] if "chip" in p or "photo" in p else []
    used = {}
    done = picfix.fix_lettering(5, [{}, {}, {}], ["a", "b", "c"], raws, {2: {"credit": "NASA"}}, used, "real",
                                reader=reader)
    assert asked == [(1, "lettering in the picture: AI")] and done and raws[1].name == "new1.png"
    assert raws[2].name == "photo.png" and "writing" in used["lettering"]       # a real photo keeps its lettering
