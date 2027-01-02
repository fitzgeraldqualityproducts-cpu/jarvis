"""The last check of a finished cartoon: every picture that is really in it, repairs that aren't lost, and the exported video against the approved drawings (Connor, 2026-12-27)."""
import json
import re
import shutil
from pathlib import Path

import numpy as np
import pytest

from builder import audit, beats, check, compose, continuity, db, diagnose, export, quality, video_dir, write
from studio import claude
from test_builder import STORY, _made, _run_until_idle, studio_box  # noqa: F401

FAIL = {"action": 2, "narration": 3}


def marks(n=9, **low):
    return [low.get(k, n) for k in audit.MARKS]


def side(n=9, weight="none", wrong="", **low):
    return {"marks": marks(n, **low), "wrong": wrong, "weight": weight, "fault": "acting", "seen": "gus"}


class Judge:
    """Claude at the last check. wrong = {shot: its low marks} at the first look, better = {shot: does the new picture win}."""
    def __init__(self, wrong, better, row=None):
        self.wrong, self.better, self.row, self.looked, self.compared, self.rows = wrong, better, row or [], [], [], 0

    def __call__(self, prompt, timeout, web):
        if "only the row counts" in prompt:
            self.rows += 1
            return json.dumps({"score": 7, "variety": 7, "arc": {"premise": True, "escalation": True, "payoff": False}, "continuity": self.row})
        if "drawn twice" in prompt:
            asked = [json.loads(r)["shot"] for r in re.findall(r'^\{"shot".*$', prompt, re.M)]
            self.compared.append(asked)
            return json.dumps({"pairs": [self.pair(n) for n in asked]})
        if "you judge" in prompt:
            only = re.search(r"only the shots in the pictures: ([\d, ]+)", prompt)
            now = [int(x) for x in only[1].split(",")] if only else [1, 2, 3]
            self.looked.append(now)
            first = len(self.looked) == 1
            return json.dumps({"audit": [{"shot": n, "marks": marks(**(self.wrong.get(n, {}) if first else {})), "why": "he only stands there" if n in self.wrong and first else ""} for n in now], "problems": []})
        raise AssertionError(prompt[:200])

    def pair(self, n):
        letters = dict(zip(check.sides(n, len(self.compared)), "AB"))
        win = self.better[n]
        return {"shot": n, letters["old"]: side(**({} if win is False else FAIL), weight="failure", wrong="nobody swings"), letters["new"]: side(**(FAIL if win is False else {}), **({"weight": "failure", "wrong": "he is gone"} if win is False else {})),
                "better": letters["new"] if win else letters["old"] if win is False else "same", "why": "the swing is seen"}


def _go(monkeypatch, judge, **how):
    vid = _made(monkeypatch)
    story = json.loads(json.dumps(STORY))
    for x in story["scenes"][0]["shots"]:
        x["feel"] = "funny"
    db.update("videos", vid, script=write.tidy(story))
    monkeypatch.setattr(claude, "RUNNER", judge)
    asked = []

    def another(script, wrong, images=()):
        asked.append(dict(wrong))
        script = json.loads(json.dumps(script))
        for n in wrong:
            s, i = quality.nth(script, n)
            s["shots"][i]["camera"]["shot"] = ("low", "wide", "face")[(len(asked) + n) % 3]
            s["shots"][i]["cast"][0]["does"] = ("jump", "dance", "wave")[(len(asked) + n) % 3]
        return script
    monkeypatch.setattr(write, "reshoot", another)
    _run_until_idle()
    return vid, db.video(vid), asked


def _colour(folder, video, at):
    """The background in the finished video at this moment."""
    import cv2
    cap = cv2.VideoCapture(str(folder / "video.mp4"))
    cap.set(cv2.CAP_PROP_POS_MSEC, 1000 * at)
    f = cap.read()[1]
    cap.release()
    return int(f[1700, 900, 1])


def test_the_better_picture_is_in_the_exported_video_and_the_worse_one_is_not(monkeypatch, studio_box):  # noqa: F811
    judge = Judge({2: FAIL, 3: FAIL}, {2: True, 3: False})
    vid, v, asked = _go(monkeypatch, judge)
    folder, m = video_dir(vid), v["meta"]
    assert sorted(asked[0]) == [2, 3] and "acting" in asked[0][2]
    rows = {(r["shot"], r["try"]): r for r in m["repairs"]["rows"]}
    kept, back = rows[2, 1], rows[3, 1]
    assert (kept["decision"], kept["in_video"]) == ("accepted", True) and kept["new_score"] > kept["old_score"]
    assert (back["decision"], back["in_video"]) == ("rejected", False) and "tells it better" in back["reason"]
    assert m["repairs"]["accepted"] == [2] and m["repairs"]["rejected"] == [3]
    assert all((folder / r[k]).stat().st_size > 1000 for r in (kept, back) for k in ("before", "after")), "both pictures of every repair are kept"
    s = m["shots"]
    new, old = (_colour(folder, v, s[n]["from"] + s[n]["seconds"] / 2) for n in (1, 2))
    assert abs(new - 140) < 12 and abs(old - 120) < 12, "drawn 1, 2, 3 and then 2 and 3 again: the video has the new 2 and the first 3"
    assert judge.looked == [[1, 2, 3]] and judge.compared == [[2, 3]], "what was seen in exactly this version isn't paid for twice"
    assert judge.rows == 2, "the row is looked at again, because the pictures changed"
    r = m["report"]
    assert (r["looked"], r["accepted"], r["rejected"]) == (3, [2], [3]) and r["export"]["ok"] and r["export"]["width"] == 1080 and r["export"]["fps"] == 30 and r["export"]["captions"] >= .95
    text = (folder / "picture-report.txt").read_text(encoding="utf-8")
    assert "Repairs tried: 2, in the finished video: 1, not used: 1" in text and "1080x1920, 30 pictures a second" in text and "the ending's payoff: not seen" in text


def test_a_lost_story_moment_gets_a_second_round_and_never_the_same_picture(monkeypatch, studio_box):  # noqa: F811
    from builder import options
    options.save({"repair_rounds": 2})                             # one round since 2026-12-28; the second still works when switched on
    vid = None
    real = check._part

    def big(shots, numbers, folder, *more):
        got = real(shots, numbers, folder, *more)
        for r in got.values():
            for p in r["problems"]:
                p["weight"] = "critical" if p["level"] == "major" else p["weight"]
        return got
    monkeypatch.setattr(check, "_part", big)
    vid, v, asked = _go(monkeypatch, Judge({2: FAIL}, {2: False}))
    rows = v["meta"]["repairs"]["rows"]
    assert len(asked) == 2 and "Tried before" in asked[1][2] and "tells it better" in asked[1][2]
    assert [(r["try"], r["decision"]) for r in rows] == [(1, "rejected"), (2, "rejected")] and v["state"] == "held"
    assert v["meta"]["report"]["critical"] == 1 and v["meta"]["report"]["failed"] == 1


def test_a_picture_that_changed_is_looked_at_again(monkeypatch, studio_box):  # noqa: F811
    judge = Judge({}, {})
    vid, v, _ = _go(monkeypatch, judge)
    assert v["state"] == "ready" and judge.looked == [[1, 2, 3]] and judge.rows == 1
    check.look(vid)
    assert len(judge.looked) == 1 and judge.rows == 1
    f = export.frames(video_dir(vid), 2)[3]
    f.write_bytes(export.frames(video_dir(vid), 1)[3].read_bytes())
    check.look(vid)
    assert judge.looked[1:] == [[2]] and judge.rows == 2
    shots = db.video(vid)["meta"]["shots"]
    shots[0]["asks"] = {"instruction": "something else"}
    db.merge_meta(vid, shots=shots)
    check.look(vid)
    assert judge.looked[2:] == [[1]], "another instruction is another question, also about the same picture"


def test_a_break_in_the_row_of_pictures_is_a_fault_of_that_shot(monkeypatch, studio_box):  # noqa: F811
    judge = Judge({}, {3: None}, [{"shot": 3, "weight": "failure", "what": "the lamp is whole again"}])
    _, v, asked = _go(monkeypatch, judge)
    assert "the lamp is whole again" in asked[0][3] and "[continuity problem]" in asked[0][3]
    assert v["meta"]["repairs"]["rows"][0]["cause"] == "continuity" and v["meta"]["repairs"]["rows"][0]["reason"].startswith("it's no clearer")
    assert v["meta"]["report"]["breaks"][0]["shot"] == 3


# ---- what counts as wrong
def shot(**kw):
    return {"say": "you drill a hole", "asks": {"checkpoints": ["the drill is in his hand", "the hole is in the wall"]}, **kw}


def row(n=9, proof=None, **low):
    return {"marks": dict(zip(audit.MARKS, marks(n, **low))), "why": "he waves", **({"proof": proof} if proof else {})}


def test_a_flaw_of_taste_never_breaks_a_picture_and_a_pretty_one_without_the_action_does():
    said = [{"weight": "failure", "what": "the red is ugly"}]
    assert check.judged(shot(), said, row(proof=[True, True]))[0]["level"] == "minor", "everything that counts is there"
    assert check.judged(shot(), [{"weight": "style", "what": "other blue"}, {"weight": "alternative", "what": "with a broom"}])[0]["level"] == "minor"
    lost = check.judged(shot(big=True, joke="the hole"), [], row(proof=[True, False]))
    assert (lost[0]["level"], lost[0]["weight"]) == ("major", "critical") and "the hole is in the wall" in lost[0]["what"]
    assert check.judged(shot(), [], row(proof=[True, False])) == [], "one missing detail of a small moment"
    assert check.judged(shot(), said, row(proof=[True, True], framing=4))[0]["level"] == "major"
    assert check.judged(shot(), [{"weight": "failure", "what": "day at night", "fault": "continuity"}], row())[0]["level"] == "major"


def test_every_shot_says_what_has_to_be_seen_in_it():
    x = {"beat": 1, "shows": "he drills", "proof": ["the hole is in the wall"], "on_phone": ["gus"], "cast": [{"who": "gus"}], "action": [{"who": "gus", "do": "stand on", "to": "couch"}, {"who": "gus", "do": "put", "what": "cake", "to": "wife"}]}
    assert beats.asks(x)["checkpoints"] == ["the hole is in the wall", "the phone is at gus's ear", "gus stands on the couch", "the cake lies on wife"]
    assert "proof" in beats.KEYS, "a new picture is held against the same facts"


def test_a_wrong_camera_is_no_reason_to_change_what_people_do():
    old = {"camera": {"shot": "wide"}, "cast": [{"who": "gus", "does": "drill", "spot": "left"}], "action": [{"do": "hit"}], "things": [{"kind": "couch", "spot": "left"}], "say": "x"}
    new = {"camera": {"shot": "low"}, "cast": [{"who": "gus", "does": "stand", "spot": "right"}, {"who": "cop", "spot": "left"}], "action": [], "things": [], "say": "x"}
    got = diagnose.confined("camera", old, new)
    assert got["camera"] == {"shot": "low"} and got["cast"] == [{"who": "gus", "does": "drill", "spot": "right"}] and got["action"] == old["action"] and got["things"] == old["things"]
    assert diagnose.confined("acting", old, new) is new
    for kind in diagnose.KINDS:
        assert diagnose.TELL[kind] or kind == "asset"


def test_only_what_leaves_nothing_to_compare_is_refused_before_it_is_drawn():
    """Cartoon 29, 29, 32 and 43: thrown away because of a number, and nobody ever saw them."""
    old = {"say": "you wave", "camera": {}, "cast": [{"who": "gus"}], "things": [], "trouble": ""}
    assert quality.worse(old, dict(old, camera={"shot": "low"}, trouble="gus is too small")) and not quality.refused(old, dict(old, camera={"shot": "low"}, trouble="gus is too small"))
    assert quality.refused(old, dict(old)) and quality.refused(old, dict(old, camera={"shot": "low"}, skipped="hit"))


# ---- the place of the story
def scene(place, *shots):
    return {"place": place, "night": False, "shots": [{"say": s, "when": when, "beat": b, "cast": [{"who": "gus", "spot": "middle"}], "things": []} for s, when, b in shots]}


def test_one_shot_of_a_conversation_is_not_out_on_the_street():
    """Cartoon 30, shot 9."""
    s = {"scenes": [scene("living_room", ("he drills until it explodes.", "now", 7), ("Hm.", "now", 8)), scene("street", ("Everybody calls it drilling, he says,", "now", 8)), scene("living_room", ("but the proper word is,", "now", 8))]}
    assert [x["place"] for x in continuity.settled(json.loads(json.dumps(s)))["scenes"]] == ["living_room"] * 3
    for say, when, beat in (("You picture it on the street,", "imagined", 8), ("so you run outside,", "now", 8), ("Something else,", "now", 9)):
        t = json.loads(json.dumps(s))
        t["scenes"][1]["shots"][0].update(say=say, when=when, beat=beat)
        assert continuity.settled(t)["scenes"][1]["place"] == "street", say


# ---- the exported video
@pytest.fixture
def film(tmp_path):
    """Three drawn shots and the video made of them."""
    import cv2
    from clipper import media
    shots, t, words = [], 0.0, []
    for n in range(3):
        d = tmp_path / "shots" / f"{n:03d}"
        d.mkdir(parents=True)
        for i in range(12):
            f = np.full((320, 180, 3), ((200, 90, 60), (60, 190, 90), (70, 80, 210))[n], np.uint8)
            cv2.rectangle(f, (10 + 8 * i, 40), (50 + 8 * i, 110), (240, 240, 240), -1)
            cv2.imwrite(str(d / f"f{i + 1:04d}.jpg"), f)
        shots.append({"from": round(t, 3), "seconds": 1.2, "say": "two words"})
        words += [[t + .04, t + .6, "two"], [t + .6, t + 1.2, "words"]]
        t += 1.2
    media.write_wav(tmp_path / "sound.wav", np.sin(np.arange(int(48000 * t)) / 20) * .3, 48000)

    def make(order=(0, 1, 2), seen=words):
        compose.video([{"frames": tmp_path / "shots" / f"{n:03d}", "seconds": 1.2, "fps": 10} for n in order], [[a, b, w, False] for a, b, w in seen], tmp_path / "sound.wav", tmp_path / "video.mp4", group=3)
        return export.verify(tmp_path / "video.mp4", tmp_path, shots, 10, words)
    return tmp_path, make


def test_a_video_made_of_the_approved_pictures_passes(film):
    got = film[1]()
    assert got["ok"], got["problems"]
    assert (got["width"], got["height"], got["fps"], got["captions"]) == (1080, 1920, 30, 1.0)


def test_swapped_missing_and_black_pictures_and_lost_words_are_found(film):
    folder, make = film
    got = make((0, 2, 1))
    assert not got["ok"] and got["shots"] == {"1": True, "2": False, "3": False} and any("shot 2 shows other pictures" in p and "those of shot 3" in p for p in got["problems"])
    got = make((0, 1))
    assert not got["shots"]["3"] and any("lasts" in p or "isn't in the video" in p for p in got["problems"])
    assert any("of the words are on the screen" in p for p in make(seen=[])["problems"])
    import cv2
    make()
    keep = folder / "keep"
    shutil.copytree(folder / "shots" / "001", keep)
    for f in (folder / "shots" / "001").glob("f*.jpg"):
        cv2.imwrite(str(f), np.zeros((320, 180, 3), np.uint8))
    compose.video([{"frames": folder / "shots" / f"{n:03d}", "seconds": 1.2, "fps": 10} for n in range(3)], [], folder / "sound.wav", folder / "video.mp4")
    shutil.rmtree(folder / "shots" / "001")
    shutil.copytree(keep, folder / "shots" / "001")
    got = export.verify(folder / "video.mp4", folder, [{"from": 1.2 * n, "seconds": 1.2, "say": "a b"} for n in range(3)], 10)
    assert "black pictures in shot 2" in got["problems"]


def test_a_shot_that_comes_too_late_and_the_same_picture_twice_are_found(film):
    folder, _ = film
    words = [[0, .5, "a"], [1.2, 1.5, "b"], [5, 6, "c"]]
    assert export.offbeat([{"from": 0, "say": "a"}, {"from": 1.2, "say": "b"}, {"from": 2.4, "say": "c"}], words) == [(3, -2.6)]
    shutil.rmtree(folder / "shots" / "002")
    shutil.copytree(folder / "shots" / "001", folder / "shots" / "002")
    assert export._twice(folder, [{}] * 3) == [(2, 3)]


def test_a_repair_counts_only_when_its_picture_is_in_the_video():
    r = {"shot": 2, "try": 1, "decision": "accepted", "reason": "better", "in_video": False}
    got = lambda rows, ok=True: [(x["decision"], x["in_video"]) for x in quality.closed(rows, Path(), {2: "s"}, {"shots": {"2": ok}})]      # noqa: E731
    assert got([r]) == [("accepted", True)] and got([r], False) == [("lost", False)]
    assert got([r, dict(r, **{"try": 2})]) == [("replaced", False), ("accepted", True)] and got([dict(r, decision="drawn")]) == [("unchecked", False)]
