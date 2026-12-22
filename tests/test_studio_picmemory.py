"""Picture memory: rejected pictures teach the next Short (Connor, 2026-12-14)."""
import json

from test_studio_foundation import studio_home  # noqa: F401


def test_kinds():
    from studio import picmemory as pm
    assert pm.kind("the planet picture is soft and painterly") == "blurry"
    assert pm.kind("broken: deformed") == "broken"
    assert pm.kind("off-topic picture") == "wrong"
    assert pm.kind("key thing missing: light circling Earth") == "key"
    assert pm.kind("repeated an earlier scene's picture") == "repeat"
    assert "sphere" in pm.fix_words({"broken"}, "saturn")


def test_saved_notes_change_the_next_short_only_when_on(studio_home, monkeypatch):  # noqa: F811
    from studio import picmemory as pm
    sc = {"art": "Saturn with its rings in space", "real": "Saturn"}
    pm.note_fit(1, [sc], ["line"], {"broken": {1: "deformed rings"}, "retaken": [1]})
    pm.note_harden(2, [sc], ["line"], {"failed": {"1": ["soft"]}})
    p = pm.past("saturn")
    assert p["kinds"]["broken"] == 1 and p["kinds"]["blurry"] == 1 and p["videos"] == {1, 2}
    new = [{"art": "a giant ringed Saturn over a city"}]
    assert pm.prepare(3, new, ["x"]) == (new, [])                       # off by default
    monkeypatch.setattr(pm, "on", lambda: True)
    got, notes = pm.prepare(3, new, ["x"])
    assert "sharp focus" in got[0]["art"] and "round sphere" in got[0]["art"]
    assert got[0]["real"] == "Saturn" and len(notes) == 2               # wrong in 2 Shorts -> real photo first
    assert "saturn" in pm.planner_advice()
    assert "saturn" in pm.summary()


def test_review_notes_failed_and_worked(studio_home, monkeypatch):  # noqa: F811
    from studio import db, picfix, picmemory as pm
    scenes = [{"art": "the Moon in space"}, {"art": "Jupiter close up"}, {"art": "a city at night"}]
    vid = db.insert("INSERT INTO videos(title, state, meta) VALUES(?,?,?)", "t", "validating",
                    json.dumps({"scenes": scenes}))
    fr = {"frame_lines": [None, 0, 1, 2], "score": 8,
          "problems": [{"frame": 3, "issue": "the Jupiter picture is blurry", "severity": "minor"}]}
    picfix.request(vid, fr)
    notes = pm.recent()
    assert {(n["subject"], n["outcome"]) for n in notes} >= {("jupiter close up", "failed"), ("moon in space", "worked")}
    monkeypatch.setattr(pm, "on", lambda: True)
    assert pm.worked_words("moon in space") == "the Moon in space"


def test_never_raises_on_odd_input(studio_home):  # noqa: F811
    from studio import picmemory as pm
    pm.note_fit(1, [], [], {"broken": {5: "x"}, "retaken": [7], "plain": [9]})
    pm.note_review(1, None, None)
    assert pm.prepare(1, [None, "x"], []) == ([None, "x"], [])


def test_old_final_review_lessons_become_planner_advice(studio_home, monkeypatch):  # noqa: F811
    from studio import lessons, picmemory as pm
    lessons.record("video", ["final review: the same Earth picture is repeated in scenes 2 and 3",
                             "final review: the same picture reused for the payoff",
                             "final review: asteroids shown on a desert landscape",
                             "final review: rocks floating over an Earth landscape",
                             "final review: caption cut off at the edge"], None, 5)
    k = pm.review_kinds()
    assert k["repeat"] == 2 and k["setting"] == 2
    monkeypatch.setattr(pm, "on", lambda: True)
    adv = pm.planner_advice()
    assert "same picture twice" in adv and "starry space" in adv


def test_a_part_of_something_is_never_a_photo_name(studio_home, monkeypatch):  # noqa: F811
    """Short 116 (2026-12-22): "Top Of A" and "Detail Of A" were looked up at NASA for a Short about a cloud."""
    from studio import db, picmemory as pm
    for words, want in (("top of a", ""), ("detail of a", ""), ("the top of a white cloud", "white cloud"),
                        ("table lamp on", "table lamp"), ("close detail of a cloud", "cloud"), ("saturn", "saturn")):
        assert pm.core(words) == want, words
    assert pm.subject_of({"art": "the top of a towering white cloud above farmland"}) == "towering white cloud"
    monkeypatch.setattr(pm, "on", lambda: True)
    db.put(pm.KEY, [{"t": 1000.0, "video": v, "subject": s, "kind": "broken", "outcome": "failed"}
                    for v in (90, 91, 92) for s in ("top of a", "detail of a", "red barn on")])
    scenes = [{"art": "the top of a towering white cloud"}, {"art": "a red barn on a hill"}]
    out, notes = pm.prepare(5, scenes, ["", ""], now=2000.0)
    assert "real" not in out[0] and out[1]["real"] == "Red Barn", notes
