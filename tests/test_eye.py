"""The last check looks for what Connor sees first: a picture that is broken in itself (his pick "A", 2027-01-02)."""
import json

import numpy as np

from builder import audit, check, db, eye, options, video_dir, worker
from studio import claude
from test_builder import _made, studio_box  # noqa: F401
from test_final_check import Judge, _go, marks


def row(n=9, **low):
    return audit.tidy({"audit": [{"shot": 1, "marks": marks(n, **low), "why": ""}]}, 1)[1]


def test_his_marks_are_kept_with_the_check_of_that_day():
    rows = eye.kept()
    assert sorted(rows) == [82, 86, 88] and rows[82]["bad"] == [7, 8, 9, 11] and rows[86]["bad"] == [1, 2, *range(10, 21)]
    assert all(len(r["check"]) == r["shots"] and all(x[1] is None or len(x[1]) == len(audit.MARKS) for x in r["check"].values()) for r in rows.values())
    told = eye.board(looks={})
    assert "Together, the check as it was: 36 of 64 the same (56%)" in told, told
    assert "Cartoon 86, the check as it was: 8 of 22 shots the same (he 9 good, the check 11)" in told and "16, 17, 18, 19, 20" in told


def test_agreement_counts_both_ways():
    c = eye.agreed({1: True, 2: True, 3: False, 4: False}, {2, 3})
    assert c == {"shots": 4, "his": 2, "check": 2, "agree": 2, "strict": [2], "mild": [4]}


def test_the_glitch_look_fills_in_and_is_silent_when_switched_off(studio_box):  # noqa: F811
    text, piece = eye.ask()
    assert "THROUGH a bed" in text and piece.startswith(', "glitch"')
    assert "THROUGH a bed" in eye.LOOK.format(what=eye.WHAT, no=eye.NOT, shots="") and "smoke" in eye.NOT
    assert "glitches" not in check.PROMPT, "the story's look judges the story only"
    check.COMPARE.format(shots="", weight="", faults="", marks="", eye=text, glitch=piece)
    options.save({"eye": 0})
    assert eye.ask() == ("", "") and eye.found({"glitches": [{"shot": 1, "what": "she walks through the bed"}]}, [1]) == {} and eye.look([{"say": "x"}], [1], None) == {}


def test_what_was_seen_and_what_the_rehearsal_measured_are_both_glitches(studio_box):  # noqa: F811
    ans = {"glitches": [{"shot": 2, "what": "she walks  through the bed"}, {"shot": 9, "what": "not asked about"}, {"shot": 3, "what": ""}, {"shot": 3, "what": "maybe her foot is in the table", "sure": False}, "nonsense", {"shot": True, "what": "x"}]}
    got = eye.found(ans, [1, 2, 3], {"1": "the words are about the bed and it can't be seen; wife goes right through the couch", "3": "the pillow can't be seen"})
    assert got == {2: ["she walks through the bed"], 1: ["wife goes right through the couch"]}
    assert eye.found(None, [1]) == {} and eye.found({"glitches": "no"}, [1]) == {}


def test_a_glitch_fails_a_shot_with_perfect_marks_and_a_taste_remark_does_not(studio_box):  # noqa: F811
    shot = {"say": "she walks in", "shows": "she walks in"}
    fine = check.judged(shot, [{"weight": "failure", "what": "the wall is a dull colour", "fault": "acting"}], row())
    assert [p["level"] for p in fine] == ["minor"], "everything that counts is there"
    broken = check.judged(shot, eye.problems(["she walks through the bed"]), row())
    assert [(p["level"], p["glitch"], p["fault"]) for p in broken] == [("major", True, "position")] and broken[0]["what"].startswith("the picture itself looks broken: she walks")
    assert eye.problems([]) == []


def test_a_broken_picture_gets_its_repair_turn_before_a_story_detail(studio_box, monkeypatch):  # noqa: F811
    script = {"scenes": [{"shots": [{"big": n in (3, 4)} for n in range(1, 13)]}]}
    probs = [{"shot": n, "level": "major", "weight": "failure", "what": "he only stands there"} for n in range(1, 12)] + [{"shot": 12, "level": "major", "weight": "failure", "what": "the picture itself looks broken: x", "glitch": True}]
    monkeypatch.setattr(worker, "MOST_REPAIRS", 3)
    mine, wait = worker._first(script, {"problems": probs}, 0)
    assert sorted(mine) == [3, 4, 12] and 12 not in wait
    assert eye.glitched({"problems": probs}) == {12} and eye.glitched(None) == set()


class Sees(Judge):
    """Claude at the last check, who also gets the look for glitches. glitches = what it answers at the first one."""
    def __init__(self, *a, glitches=(), **k):
        super().__init__(*a, **k)
        self.glitches, self.eyes = list(glitches), []

    def __call__(self, prompt, timeout, web):
        if "BROKEN IN THEMSELVES" in prompt:
            self.eyes.append([json.loads(r)["shot"] for r in __import__("re").findall(r'^\{"shot".*$', prompt, __import__("re").M)])
            return json.dumps({"glitches": self.glitches if len(self.eyes) == 1 else []})
        return super().__call__(prompt, timeout, web)


def test_a_finished_cartoon_with_a_glitch_is_held_back_for_it(monkeypatch, studio_box):  # noqa: F811
    judge = Sees({}, {2: True}, glitches=[{"shot": 2, "what": "gus stands in the middle of the couch", "sure": True}, {"shot": 3, "what": "perhaps a foot in the rug", "sure": False}])
    vid, v, asked = _go(monkeypatch, judge)
    assert judge.eyes[0] == [1, 2, 3] and asked and list(asked[0]) == [2] and "the picture itself looks broken: gus stands in the middle of the couch" in asked[0][2], asked
    assert [r["shot"] for r in v["meta"]["repairs"]["rows"]] == [2]
    assert (video_dir(vid) / "eye_1.jpg").is_file()


def test_a_glitch_look_that_fails_never_stops_a_cartoon(monkeypatch, studio_box):  # noqa: F811
    vid, v, asked = _go(monkeypatch, Judge({}, {}))               # this judge knows nothing of the new look and raises
    assert v["state"] != "failed" and v["meta"]["look"]["looked"] == 3 and not asked
    assert any("look for glitches didn't work" in r["msg"] for r in db.q("SELECT msg FROM log"))


def test_looking_again_changes_nothing_about_the_cartoon(monkeypatch, studio_box):  # noqa: F811
    vid, v, _ = _go(monkeypatch, Sees({}, {}))
    before = json.dumps(db.video(vid)["meta"], sort_keys=True)

    def sees(prompt, timeout, web):
        if "BROKEN IN THEMSELVES" in prompt:
            return json.dumps({"glitches": [{"shot": 3, "what": "the chair is inside the table", "sure": True}]})
        assert "you judge" in prompt
        return json.dumps({"audit": [{"shot": n, "marks": marks(), "why": ""} for n in (1, 2, 3)], "problems": []})
    monkeypatch.setattr(claude, "RUNNER", sees)
    got = eye.again(vid)
    assert got["failed"] == [3] and got["glitches"] == [3] and "chair is inside the table" in got["what"]["3"]
    assert json.dumps(db.video(vid)["meta"], sort_keys=True) == before and eye._looks(vid)[-1]["failed"] == [3]
    c = eye.mark(vid, [3])
    assert db.video(vid)["meta"]["marks"] == {"1": True, "2": True, "3": False} and c["shots"] == 3 and eye.his(vid) == {1: True, 2: True, 3: False}
    told = eye.board({vid: {"title": "", "shots": 3, "bad": [3], "said": {}, "check": {"1": [True, None, ""], "2": [False, None, "x"], "3": [True, None, ""]}}}, {vid: eye._looks(vid)})
    assert "Looked at again, the newest look of each: 3 of 3 the same (100%); it failed 0 he liked and passed 0 he didn't (the check as it was: 1 and 1)." in told, told


def test_the_sheets_for_the_phone_have_every_shot_and_no_verdict(monkeypatch, studio_box, tmp_path):  # noqa: F811
    import cv2
    vid, v, _ = _go(monkeypatch, Judge({}, {}))
    files = eye.sheets(video_dir(vid) / "video.mp4", v["meta"]["shots"], tmp_path / "out", "Cartoon 88")
    assert [f.name for f in files] == ["cartoon-88-shots-1-to-3.jpg"]
    img = cv2.imdecode(np.fromfile(str(files[0]), np.uint8), cv2.IMREAD_COLOR)
    assert img.shape == (3 * (64 + eye.HIGH), 3 * eye.HIGH * 9 // 16, 3)
