"""The cartoon TikTok maker (builder/): from a TikTok to a video ready to post, with stand-ins for Blender, the voice and Claude."""
import ast
import json
import re
import time
from pathlib import Path

import numpy as np
import pytest

from builder import compose, db, examples, noises, options, original, quality, stage, video_dir, write
from studio import claude, jobs

WORKER = Path(__file__).resolve().parent.parent / "builder" / "blender_worker.py"


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    monkeypatch.setitem(options.DEFAULTS, "story_check", 0)        # its one extra call has tests of its own (test_drawable.py)
    monkeypatch.setitem(options.DEFAULTS, "beats", 0)              # so has this one (test_beats.py)
    yield
    db.reset_connections()


def _dict_keys(name):
    for n in ast.parse(WORKER.read_text(encoding="utf-8")).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == name:
            return {k.value for k in n.value.keys}


def test_everything_the_writer_may_ask_for_can_be_drawn():
    src = WORKER.read_text(encoding="utf-8")
    assert set(stage.CAST) == _dict_keys("CAST")
    assert {*stage.MOODS, "laughing", "crying", "yawning"} == _dict_keys("MOODS")      # laughing comes from the words (stage._laughs), no plan asks for it
    assert set(stage.PLACES) == _dict_keys("SETS")
    assert {*stage.OBJECTS, "fingers", "hand", "desk phone"} == _dict_keys("THINGS")    # these come from the words (having.arm, stays.phone_seen), no plan asks for them
    assert set(stage.HOLDS) == _dict_keys("HOLDS")
    drawn = set(re.findall(r'k == "(\w+)"', src))
    assert set(stage.THINGS) - set(stage.OBJECTS) <= drawn
    for w in stage.DOES + stage.CAMERAS + stage.MOVES:
        assert f'"{w}"' in src or w in ("stand", "wide"), w


def test_a_shot_keeps_only_what_exists():
    x = {"camera": {"shot": "drone"}, "cast": [{"who": "gus", "does": "juggle"}, {"who": "batman"}], "things": [{"kind": "dragon"}]}
    s = stage.tidy(x, "living_room")
    assert [c["who"] for c in s["cast"]] == ["gus"] and s["cast"][0]["does"] == "stand" and s["things"] == []
    assert stage.tidy({"cast": [{"who": "batman"}]}, "living_room") is None
    assert stage.tidy(x, "moon") is None


def test_two_people_never_stand_in_the_same_spot():
    s = stage.tidy({"cast": [{"who": "gus", "spot": "middle"}, {"who": "cop", "spot": "middle"}]}, "living_room")
    a, b = stage.order(s, "living_room", True, 1.5, "out")["cast"]
    assert abs(a["at"][0] - b["at"][0]) >= .55


def _order(place, **kw):
    return stage.order(stage.tidy({"place": place, **kw}, place), place, False, 2.0, "x")


def test_a_truck_never_parks_between_the_camera_and_the_people():
    things = [{"kind": "truck", "spot": "road", "text": "FIRE"}]
    cast = [{"who": "gus", "spot": "middle", "does": "stand"}]
    near = _order("street", cast=cast, things=things, camera={"shot": "medium", "on": "gus"})
    far = _order("street", cast=cast, things=things, camera={"shot": "far"})
    assert all(p["at"][1] > near["cast"][0]["at"][1] + .7 for p in near["props"]) and [p["kind"] for p in far["props"]] == ["truck"]      # parked behind him
    assert far["props"][0]["at"][0] - far["cast"][0]["at"][0] > 2


def test_the_camera_stays_above_the_water_and_fits_both_people():
    spots = stage.PLACES["kitchen"]["spots"]
    wet = _order("kitchen", cast=[{"who": "gus", "spot": "middle", "does": "stand"}],
                things=[{"kind": "flood", "spot": "front"}], camera={"shot": "low", "on": "gus"})
    assert wet["camera"]["shot"] == "medium"
    two = _order("kitchen", cast=[{"who": "gus", "spot": s, "does": "stand"} if s == "left" else {"who": "wife", "spot": s, "does": "stand"}
                                 for s in spots if s in ("left", "right")], things=[], camera={"shot": "medium", "on": "gus"})
    xs = [c["at"][0] for c in two["cast"]]
    assert len(xs) == 2 and .5 < max(xs) - min(xs) <= 1.51 and two["camera"]["on"][0] == pytest.approx(sum(xs) / 2, abs=.01)


def test_words_nobody_heard_are_timed_scene_by_scene(tmp_path, monkeypatch):
    from builder import make
    from studio import narration, video
    monkeypatch.setattr(video, "word_times", lambda *a, **k: ([{"s": 0, "e": .1, "w": w} for w in "one two three four".split()], {"method": "even spread"}))
    monkeypatch.setattr(narration, "SYNTH", lambda t, v, s: (np.zeros(24000, np.float32) + .1, 24000))
    said = make.voice({"scenes": [{"say": "one two"}, {"say": "three four"}]}, tmp_path)
    assert said["how"].startswith("estimated") and said["words"][2][0] >= 1.0          # the second scene's words start in the second scene


def test_copying_the_reference_is_caught():
    pid = db.insert("projects", name="t")
    words = "you spilled the paint on the brand new floor and now the whole house is ruined forever"
    db.insert("refs", project_id=pid, measured={"transcript": words, "story": {"hook": "you spilled the paint on"}})
    assert original.problems(pid, "You spilled the paint on yourself", "something else entirely")
    assert original.problems(pid, "A new line", "well the brand new floor and now the whole street")
    assert original.problems(pid, "One mosquito", "you grab a slipper and miss it completely") == []


def _shot(say, camera="low", **more):
    return {"say": say, "camera": {"shot": camera}, "cast": [{"who": "gus", "does": "swat", "holds": "slipper"}], "shows": "the swing", **more}


def _project():
    from builder import blueprint
    prod = {"seconds": round(18 / blueprint.PACE / .96, 1), "words": 18, "pace": blueprint.PACE, "shot_s": 2.0, "hook_words": 10, "voice": {"tone": "dry"}}   # GOOD below, at today's voice
    bp = {"formula": "f", "beats": [], "rules": ["r"], "hook_templates": ["h"], "production": prod, "subject": "paint",
          "story": dict.fromkeys(("hook", "suspense", "payoff", "ending", "call_to_action"), "x"), "audio": {"narration": "n"}}
    c = {k: "x" for k in ("name", "niche", "audience", "categories", "personality", "video_format", "series")}
    pid = db.insert("projects", name="t", blueprint=bp, concept=c)
    iid = db.insert("ideas", project_id=pid, title="Mosquito", hook="One mosquito", angle="a", category="home")
    return pid, db.insert("videos", project_id=pid, idea_id=iid, key="k1", state="writing")


def _line(joke, funny=8, logic=8):
    return {"joke": joke, "opening": "a mosquito", "planted": "it wears a badge", "steps": ["because of that, a slipper"], "ending": f"the end of {joke}",
            "last_line": "bye", "scores": {"funny": funny, "surprise": 7, "logic": logic, "drawable": 8}}


PLAN = {"storylines": [_line("the mosquito is a cop", 6), _line("the slipper is the landlord's", 9), _line("the house is a hotel", 7)], "pick": 1}      # a wrong "pick" must not matter


HEARD = {"problem": "a mosquito", "others": [], "steps": [], "lost": [], "retold": "", "sense": 9}


def _answers(monkeypatch, answers, plan=PLAN, plans=None, cuts=None, heard=None):
    """Claude's answers in order: a _script() is given as its story, and later cut into its shots. The story plan and the shot plan
    aren't counted; their prompts go to `plans` and `cuts`."""
    asked, told = [], []

    def fake(prompt, timeout, web):
        if "Sketch THREE storylines" in prompt:
            if plans is not None:
                plans.append(prompt)
            return json.dumps(plan)
        if "You hear this story once" in prompt:
            return json.dumps(HEARD if heard is None else heard.pop(0) if len(heard) > 1 else heard[0])
        if "Plan the pictures for this" in prompt:
            if cuts is not None:
                cuts.append(prompt)
            return json.dumps(told[-1])
        asked.append(prompt)
        a = answers[min(len(asked), len(answers)) - 1]
        if "scenes" in a:
            told.append(a)
            a = {"title": a["title"], "story": _said(a)}
        return json.dumps(a)
    monkeypatch.setattr(claude, "RUNNER", fake)
    return asked


def _said(script):
    return " ".join(x["say"] for s in script["scenes"] for x in s["shots"])


def _script(*says):
    cams = ("low", "close", "wide")
    return {"title": "Mosquito", "scenes": [{"beat": "b", "place": "living_room", "night": True, "sfx": "whoosh",
                                             "shots": [_shot(x, cams[i % 3]) for i, x in enumerate(says)]}],
            "strong": ["Slipper!"], "caption": "One bug.", "hashtags": ["#fun"]}


GOOD = _script("There is one mosquito in your house tonight,", "so you grab a slipper and you miss it badly.")
FINE = {"scores": dict.fromkeys(write.SCORES, 8), "unsafe": [], "fixes": []}


def test_a_good_script_passes_and_a_weak_one_is_rewritten(monkeypatch):
    _, vid = _project()
    weak = dict(FINE, scores=dict.fromkeys(write.SCORES, 5), fixes=["funnier ending"])
    asked = _answers(monkeypatch, [GOOD, weak, GOOD, FINE])
    assert write.write(vid)["title"] == "Mosquito"
    assert len(asked) == 4 and "funnier ending" in asked[2]


def test_a_rewrite_that_got_worse_is_dropped_for_the_better_draft(monkeypatch):
    _, vid = _project()
    six, four = (dict(FINE, scores=dict.fromkeys(write.SCORES, n), fixes=[f"fix {n}"]) for n in (6, 4))
    worse = _script("There is one mosquito in your kitchen now,", "so you grab a slipper and you miss it sadly.")
    asked = _answers(monkeypatch, [GOOD, six, worse, four, GOOD, FINE])
    write.write(vid)
    assert "miss it badly" in asked[4] and "miss it sadly" not in asked[4] and "fix 6" in asked[4]


GAPS = ["the boss moves it outside: why can't you leave?", "anybody who eats: a second rule", "her hip: a side joke"]


def test_a_passed_story_that_loses_the_listener_is_polished_once(monkeypatch):
    _, vid = _project()
    better = _script("There is one mosquito in your kitchen now,", "so you grab a slipper and you miss it sadly.")
    asked = _answers(monkeypatch, [GOOD, dict(FINE, gaps=GAPS), better, dict(FINE, gaps=GAPS)])
    assert "sadly" in write.spoken(write.write(vid))
    assert len(asked) == 4 and "why can't you leave?" in asked[2] and "ONE LISTEN" in asked[0] and '"gaps"' in asked[1]


@pytest.mark.parametrize("second", [dict.fromkeys(write.SCORES, 5), dict.fromkeys(write.SCORES, 7.5)])
def test_polishing_never_costs_a_story_that_passed(monkeypatch, second):
    _, vid = _project()
    worse = _script("There is one mosquito in your kitchen now,", "so you grab a slipper and you miss it sadly.")
    asked = _answers(monkeypatch, [GOOD, dict(FINE, gaps=GAPS), worse, dict(FINE, scores=second, fixes=["x"])])
    assert "badly" in write.spoken(write.write(vid)) and len(asked) == 4


def test_a_polished_story_that_fails_a_basic_check_is_dropped_for_the_passed_one(monkeypatch):
    _, vid = _project()
    asked = _answers(monkeypatch, [GOOD, dict(FINE, gaps=GAPS), _script("Too short.")])
    assert "badly" in write.spoken(write.write(vid)) and len(asked) == 3


def test_the_checker_judges_by_the_rules_the_writer_got(monkeypatch):
    _, vid = _project()
    asked = _answers(monkeypatch, [GOOD, FINE])
    write.write(vid)
    assert all(write.HOUSE in a and "The joke: the slipper" in a for a in asked)
    assert _said(GOOD) in asked[1] and "camera" not in asked[1].split("THE STORY, spoken")[1].split("FOR COMPARISON")[0]


def test_a_note_is_never_cut_in_the_middle_of_a_sentence(monkeypatch):
    long = "End on the potato. " + "Bring the boss back in before it, holding the email. " * 12
    assert write._whole(long).endswith("holding the email.") and len(write._whole(long)) <= write.NOTE
    assert write._whole("word " * 200).endswith("word ...")
    _, vid = _project()
    note = "Give the town a reason to paint the roofs. " * 8
    asked = _answers(monkeypatch, [GOOD, dict(FINE, scores=dict.fromkeys(write.SCORES, 5), fixes=[note]), GOOD, FINE])
    write.write(vid)
    assert note.strip() in asked[2]


def test_a_stuck_script_gets_one_coached_try(monkeypatch):
    _, vid = _project()
    weak = dict(FINE, scores=dict.fromkeys(write.SCORES, 6), fixes=["a better ending"], keep=["the slipper"], biggest="The ending is flat.",
                example="And the mosquito was a cop.")
    asked = _answers(monkeypatch, [GOOD, weak, GOOD, weak, GOOD, weak, GOOD, FINE])
    write.write(vid)
    assert len(asked) == 8 and not any("STUCK" in a for a in asked[:6])
    last = asked[6]
    assert "THIS SCRIPT IS STUCK" in last and "The ending is flat." in last and "the slipper" in last and "was a cop" in last
    assert last.count("scored 6.0") == 3 and "miss it badly" in last.split("ALREADY TRIED")[1]


def test_a_coached_script_that_still_fails_is_dropped(monkeypatch):
    _, vid = _project()
    asked = _answers(monkeypatch, [GOOD, dict(FINE, scores=dict.fromkeys(write.SCORES, 5), fixes=["x"])] * 6)
    with pytest.raises(jobs.Permanent, match="coached try"):
        write.write(vid)
    assert len(asked) == 8


def test_the_writer_is_not_told_the_references_story_or_to_write_short():
    pid, _ = _project()
    bp = db.project(pid)["blueprint"]
    bp["rules"] = ["Keep sentences short", "Use short declarative sentences", "A new picture for every thought", "Open on a drunken accident"]
    text = write.blueprint.brief(bp)
    assert "every thought" in text and "Keep sentences short" not in text and "declarative" not in text and "drunken accident" not in text


def test_the_first_picture_is_near_somebody_in_trouble():
    def shot(**kw):
        return stage.tidy({"camera": {"shot": "wide", "move": "slide", "on": "boss"}, **kw}, "office")
    quiet = shot(cast=[{"who": "gus", "does": "walk", "mood": "happy"}, {"who": "boss", "spot": "right"}])
    assert stage.calm(quiet)
    assert not stage.calm(shot(cast=[{"who": "gus", "does": "stand", "mood": "happy", "becomes": "shocked"}]))
    assert not stage.calm(shot(cast=[{"who": "gus", "mood": "happy"}], things=[{"kind": "fire"}]))
    first = stage.opening(shot(cast=[{"who": "gus", "mood": "smug"}]))
    assert first["camera"] == {"shot": "close", "move": "push", "on": "gus", "tight": True} and first["cast"][0]["becomes"] == "shocked"
    busy = stage.opening(shot(cast=[{"who": "gus", "does": "hold", "holds": "pan", "mood": "scream"}], things=[{"kind": "fire"}]))
    assert busy["camera"]["shot"] == "medium" and busy["cast"][0]["becomes"] is None      # already upset: the face stays
    pair = shot(cast=[{"who": "gus", "does": "run", "mood": "scream"}, {"who": "boss", "spot": "right"}])
    pair["camera"]["on"] = "gus"
    pair = stage.opening(pair)
    cam = stage.order(stage.carry([{"place": "office", "shots": [pair]}])[0]["shots"][0], "office", False, 1.5, "o")["camera"]
    assert (cam["shot"], cam["on"]) == ("medium", "gus")                                  # not both of them from further away
    town = stage.tidy({"camera": {"shot": "far"}, "things": [{"kind": "flood"}]}, "town")
    assert stage.opening(town) == town                                                    # nobody there to look at
    near = shot(cast=[{"who": "gus", "mood": "worried"}])
    near["camera"].update(shot="low", move="crash")
    assert stage.opening(near)["camera"]["shot"] == "low"                                 # a strong camera is left alone


def test_a_printer_and_its_pages_leave_the_people_and_the_words_in_the_picture():
    def shot(place="office", cast=(), things=(), **cam):
        x = stage.tidy({"cast": list(cast), "things": list(things), "camera": cam}, place)
        return stage.order(stage.carry([{"place": place, "shots": [x]}])[0]["shots"][0], place, False, 2.0, "o")
    gus, big = {"who": "gus"}, {"kind": "printer", "spot": "right", "size": 2.5, "text": "PUSH ME"}
    o = shot(cast=[gus], things=[big], shot="medium", on="gus")
    machine = o["props"][0]
    assert machine["size"] <= stage.PRINTER and machine["at"][0] - o["cast"][0]["at"][0] > .8 and machine["toss"] == 1      # beside him
    assert 0 < o["camera"]["side"] < machine["at"][0]                                     # both of them in the picture
    o = shot(cast=[dict(gus, does="hold", holds="paper", text="SORRY", facing="right")], shot="medium", move="crash", on="gus")
    assert o["cast"][0]["turn"] <= 20 and o["camera"]["move"] == "push" and o["camera"]["side"] < 0       # the page can be read
    o = shot(things=[big, {"kind": "paper", "spot": "right", "text": "FINE."}], shot="thing", move="crash", on="right")
    page = o["props"][1]
    assert page["at"][2] > 1 and o["camera"]["on"][2] > 1 and o["camera"]["back"] > 1.5   # it comes out of the top
    o = shot(cast=[dict(gus, does="hold", holds="paper", text="HOME")], things=[{"kind": "papers", "size": 3}], shot="medium", on="gus")
    assert o["cast"][0]["does"] == "raise" and o["camera"]["over"] > 1.5                  # out of the heap, and so is the camera
    o = shot("street", [dict(gus, spot="front door", does="carry")], [{"kind": "printer", "spot": "front door"}], shot="medium", on="gus")
    assert o["props"][0]["size"] == .5 and o["props"][0]["at"][2] > .5                    # in his arms
    o = shot("street", [gus, {"who": "neighbor", "spot": "left"}], [dict(big, size=1)], shot="wide")
    assert abs(o["camera"]["on"][0]) < .1                                                 # all three of them, the printer too
    moved = stage.carry([{"place": "street", "shots": [stage.tidy({"cast": [gus], "things": [dict(big, spot=k)]}, "street") for k in ("right", "front door")]}])
    assert [t["spot"] for t in moved[0]["shots"][1]["things"]] == ["front door"]          # carried away, so it isn't still there as well


def test_the_same_picture_twice_is_seen_from_somewhere_else():
    shot = {"camera": {"shot": "close"}, "cast": [{"who": "gus", "does": "shrug"}]}
    s = write.tidy({"scenes": [{"place": "kitchen", "shots": [dict(shot, say="one"), dict(shot, say="two")]}]})
    a, b = s["scenes"][0]["shots"]
    assert stage.text(a) != stage.text(b)


def test_an_unsafe_script_never_passes(monkeypatch):
    _, vid = _project()
    _answers(monkeypatch, [GOOD, dict(FINE, unsafe=["a slur"])] * 4)
    with pytest.raises(jobs.Permanent):
        write.write(vid)


def test_a_script_of_the_wrong_length_is_sent_back(monkeypatch):
    _, vid = _project()
    asked = _answers(monkeypatch, [_script("Too short"), GOOD, FINE])
    write.write(vid)
    assert "spoken words" in asked[1]


def test_swear_words_are_starred_on_screen():
    assert compose.starred("fucking") == "f*cking" and compose.starred("Shit.") == "S*it." and compose.starred("lamp") == "lamp"


def test_a_video_comes_out_vertical_with_sound(tmp_path):
    import cv2
    from clipper import media
    for k in range(2):
        d = tmp_path / f"s{k}"
        d.mkdir()
        for i in range(12):
            cv2.imwrite(str(d / f"f{i + 1:04d}.jpg"), np.full((192, 108, 3), 60 + 90 * k, np.uint8))
    wav = tmp_path / "a.wav"
    media.write_wav(wav, np.sin(np.arange(96000) / 20) * .3, 48000)
    shots = [{"frames": tmp_path / f"s{k}", "seconds": 1.0, "fps": 12} for k in range(2)]
    out = compose.video(shots, [[0.2, 0.8, "fucking", True]], wav, tmp_path / "v.mp4")
    p = media.probe(out)
    assert (p["width"], p["height"]) == (1080, 1920) and abs(p["duration"] - 2) < .15
    shots[1]["seconds"] = 5
    with pytest.raises(media.MediaError):
        compose.video(shots, [], wav, tmp_path / "w.mp4")
    assert not (tmp_path / "w.mp4").exists()


def test_phrase_captions_break_where_the_voice_does():
    words = [[0, .2, "Oh", 0], [.2, .4, "no,", 0], [.4, .6, "that's", 0], [.6, .8, "not", 0], [.8, 1, "me,", 0], [1.9, 2.1, "that's", 0], [2.1, 2.5, "a", 0], [2.5, 2.9, "goddamn", 0], [2.9, 3.2, "dog!", 0]]
    got = [" ".join(w[2] for w in g) for g in compose.phrases(words)]
    assert got == ["Oh no,", "that's not me,", "that's a", "goddamn dog!"]
    a, b = compose.phrase(["that's", "not", "me,"], 1), compose.phrase(["that's", "not", "me,"], 3)
    assert a.shape == b.shape and a.shape[1] <= compose.W and (a != b).any()
    assert compose.phrase(["!"], 1) is None


# ------------------------------------------------------------------------------------------ the story's own rules
def test_tiktoks_own_closing_screen_is_not_part_of_the_format():
    from builder import blueprint
    bp = {"formula": "f", "beats": [{"name": "Hook", "from": 0, "to": .9, "job": "grabs"}, {"name": "End card", "from": .9, "to": 1, "job": "logo"}],
          "rules": ["Swear freely", "Finish on a search-bar end card"], "hook_templates": ["You ___"], "audio": {"narration": "fast"},
          "story": {"hook": "a", "suspense": "b", "payoff": "c", "ending": "d", "call_to_action": "search bar at the end"},
          "production": {"voice": {"tone": "dry"}, "words": 200, "seconds": 80, "pace": 3.3, "shot_s": 1.4, "hook_words": 12}}
    text = blueprint.brief(bp)
    assert "Swear freely" in text and "call to action: none" in text and "search" not in text.lower() and "end card" not in text.lower()


def test_the_references_own_story_is_never_an_idea():
    pid = db.insert("projects", name="t")
    db.insert("refs", project_id=pid, measured={}, blueprint={"subject": "a red wine stain on a white couch that spreads to a whole town"})
    assert not original.new_idea(pid, "You Drown the Couch Cleaning One Wine Stain", "You spill red wine on your best friend's white couch")
    assert original.new_idea(pid, "The Reply-All That Shut Down the City", "You hit reply-all on the company email")


def test_each_scene_is_acted_with_its_own_panic(tmp_path, monkeypatch):
    from builder import make
    from clipper import media
    from studio import engines, narration, video, voicecheck
    jobs = []

    def fake(tool, worker, job, timeout):
        jobs.append(job)
        parts, pos, wav = [], 0, []
        for i, s in enumerate(job["segments"]):
            n = 24000 * (i + 1)
            wav.append(np.full(n, .1 * (i + 1), np.float32))
            parts.append({"seg": i, "text": s["text"], "start": pos, "end": pos + n})
            pos += n
        media.write_wav(Path(job["out"]), np.concatenate(wav), 24000)
        return {"parts": parts, "rate": 24000}
    monkeypatch.setattr(engines, "RUNNER", fake)
    monkeypatch.setattr(voicecheck, "on", lambda: False)
    monkeypatch.setattr(narration, "SYNTH", lambda t, v, s: (np.zeros(24000, np.float32) + .1, 24000))
    monkeypatch.setattr(video, "word_times", lambda *a, **k: ([], {"method": "even spread"}))
    said = make.voice({"scenes": [{"say": "that is fine", "panic": 1}, {"say": "oh no it is him", "panic": 5}]}, tmp_path)
    feel = [s["exaggeration"] for s in jobs[0]["segments"]]
    assert feel[0] < feel[1] and "reference" in jobs[0] and not (tmp_path / "acted.wav").exists()
    assert 3.0 < said["seconds"] < 4.2 and .9 < said["words"][3][0] < 1.3          # the second scene starts after the first


def test_an_older_blueprint_follows_the_new_voice():
    from builder import blueprint
    old = {"production": {"seconds": 80.0, "words": 253, "pace": 3.3}}
    p = blueprint.numbers(old)
    from builder import simple
    assert p["pace"] == blueprint.PACE and p["words"] == round(simple.seconds(80) * blueprint.PACE * .96) and old["production"]["words"] == 253


def test_the_claude_limit_can_be_raised_to_400_and_no_further():
    from builder import options
    assert options.save({"claude_per_day": 400})["claude_per_day"] == 400
    assert options.save({"claude_per_day": 500})["claude_per_day"] == 400 and options.DEFAULTS["claude_per_day"] == 15


def test_papers_screens_and_held_pages_are_drawn_as_written():
    from builder import stage
    shot = stage.tidy({"cast": [{"who": "boss", "spot": "middle", "does": "hold", "holds": "paper", "text": "POTATOE"}],
                       "things": [{"kind": "papers", "spot": "middle", "size": 2}], "camera": {"shot": "low"}}, "office")
    a, b = stage.carry([{"place": "office", "shots": [shot, dict(shot, things=[])]}])[0]["shots"]
    o = stage.order(b, "office", False, 2, "x")
    assert o["cast"][0]["text"] == "POTATOE" and o["cast"][0]["holds"] == {"paper": "R"}
    assert o["props"][0]["kind"] == "papers" and o["props"][0]["before"] == 2 and o["camera"]["shot"] == "medium"       # the pile stays
    email = stage.tidy({"things": [{"kind": "screen", "spot": "left desk", "text": "POTATOE"}], "camera": {"shot": "thing", "on": "left desk"}}, "office")
    o = stage.order(stage.carry([{"place": "office", "shots": [email]}])[0]["shots"][0], "office", False, 1, "x")
    assert o["camera"]["shot"] == "screen" and o["props"][0]["text"] == "POTATOE"


def test_choppy_writing_is_noticed():
    assert write.choppy("You grab a slipper. You swing. You miss. You do not miss the lamp.")
    assert write.choppy("So you grab a slipper, take the biggest swing of your life, and miss it completely, but you do destroy the lamp.") is None


def test_panicked_blurts_are_not_choppy_and_the_panic_climbs():
    calm = "You hit send on the email and the whole company can read exactly what you think of your boss. "
    assert not write.choppy(calm + "Oh no. Oh no, no, no. " + calm + "It's him!")
    assert write.choppy(calm + "You run. You fall. " + calm)
    shot = {"say": "one two", "cast": [{"who": "gus"}]}
    s = write.tidy({"scenes": [{"place": "kitchen", "shots": [shot]}, {"place": "office", "shots": [shot]}, {"place": "town", "panic": 9, "shots": [shot]}]})
    assert [x["panic"] for x in s["scenes"]] == [1, 2, 5]


def test_a_fallen_lamp_and_a_fire_stay():
    fire = {"kind": "fire", "spot": "table", "size": 1}
    raw = [_shot("a", lamp_falls=True, things=[fire]), _shot("b", "close"), _shot("you put the fire out", "wide", gone=["fire"])]
    shots = stage.carry([{"place": "living_room", "shots": [dict(stage.tidy(x, "living_room"), say=x["say"]) for x in raw]}])[0]["shots"]
    assert [x["lamp"] for x in shots] == ["falls", "down", "down"]
    assert [[t["kind"] for t in x["things"]] for x in shots] == [["fire"], ["fire"], []]
    assert stage.order(shots[1], "living_room", True, 1, "o")["lamp_falls"] < 0


def test_a_flood_does_not_dry_up_while_nobody_says_so():
    """Cartoon 26: the plan took the flood away in the very shot in which the wife kicks the door in."""
    flood = {"kind": "flood", "spot": "middle", "size": .7}
    def seen(say, night=False):
        raw = [_shot("and the water cooler explodes", things=[flood]), _shot("Why is it hot?"), _shot(say, gone=["flood", "jet"]), _shot("whose is it?")]
        rows = [dict(stage.tidy(x, "office"), say=x["say"]) for x in raw]
        out = stage.carry([{"place": "office", "night": False, "shots": rows[:2]}, {"place": "office", "night": night, "shots": rows[2:]}])
        return [[t["kind"] for t in x["things"]] for s in out for x in s["shots"]]
    assert seen("Your wife kicks the door in and out drops a dog") == [["flood"]] * 4
    assert seen("so you mop it all up") == seen("The next morning she's back") == seen("She's back", night=True) == [["flood"]] * 2 + [[]] * 2


# ------------------------------------------------------------------------------------------ the whole way, with stand-ins
@pytest.fixture
def studio_box(monkeypatch):
    """A fake voice, a fake Blender (each shot a moving box of its own colour) and quiet surroundings."""
    import cv2
    from builder import blender, worker
    from studio import engines, narration, video
    drawn = []

    def synth(text, voice, speed):
        n = int(24000 * .3 * len(text.split()))
        return (np.sin(np.arange(n) / 12) * .4).astype(np.float32), 24000

    def draw(job):
        for k, x in enumerate(job["shots"]):
            drawn.append(x["out"])
            for i in range(round(x["seconds"] * job["fps"])):
                f = np.full((job["H"], job["W"], 3), (90, 60 + 20 * (len(drawn) % 6), 120), np.uint8)
                cv2.rectangle(f, (5 + i * 3 % 60, 20), (50 + i * 3 % 60, 120), (240, 240, 240), -1)
                cv2.imwrite(str(Path(x["out"]) / f"f{i + 1:04d}.jpg"), f)
        return {"clips": [{"ok": True, "out": x["out"]} for x in job["shots"]]}
    monkeypatch.setattr(narration, "SYNTH", synth)
    monkeypatch.setattr(video, "TRANSCRIBE", lambda p: [])
    monkeypatch.setattr(blender, "RUNNER", draw)
    monkeypatch.setattr(engines, "installed", lambda t: False)
    monkeypatch.setattr(worker, "_studio_first", lambda: None)
    monkeypatch.setattr(worker, "_why", [0.0, None])
    worker._stop.clear()
    from builder import options
    options.save({"draw_height": 320, "draw_fps": 10, "min_seconds": 15, "max_seconds": 15})
    return drawn


def _reference(path):
    """Six seconds of three coloured, moving scenes with a tone."""
    import cv2
    from clipper import media
    wav = path.with_suffix(".wav")
    media.write_wav(wav, np.sin(np.arange(48000 * 6) / 20) * .3, 48000)
    w = media.FrameWriter(path, 180, 320, 15, audio=wav)
    for i in range(90):
        f = np.full((320, 180, 3), ((200, 60, 60), (60, 200, 60), (60, 60, 200))[i // 30], np.uint8)
        cv2.circle(f, (30 + i % 30 * 4, 160), 20, (255, 255, 255), -1)
        w.write(f)
    w.close()
    return path


BLUEPRINT = {"formula": "You make one mistake and every fix is worse.", "subject": "paint on a floor",
             "beats": [{"name": "mistake", "from": 0, "to": .2, "job": "hook"}, {"name": "worse", "from": .2, "to": 1, "job": "grow"}],
             "rules": ["each fix is bigger"], "hook_templates": ["You ___ and now ___"], "voice": {"presentation": "male", "tone": "dry"},
             "story": {"hook": "a mistake"}, "engagement": {"why_it_works": "it keeps growing"}}


def _concept(i):
    return {"name": f"Oops {i}", "handle": f"oops{i}", "description": "Small mistakes.", "niche": "home disasters", "audience": "adults",
            "categories": ["home"], "personality": "dry", "visual_identity": "bright", "colors": ["#101418", "#ffb020", "#5ce1ff"],
            "profile_picture": "gus", "banner": "It got worse", "video_format": "story", "series": [], "production": "daily", "why": "relatable",
            "example_titles": ["One mosquito"], "risk": "sameness"}


def _brain(calls, look=None):
    """Claude, by what he's asked."""
    names = ["mosquito in the bedroom", "toaster trouble", "parking ticket", "neighbour's cat", "birthday cake", "leaking tap"]

    def fake(prompt, timeout, web):
        for key, ans in (("Reverse-engineer", BLUEPRINT), ("three clearly different concepts", {"concepts": [_concept(i) for i in range(3)]}),
                         ("story ideas for this channel", {"ideas": [{"title": n, "hook": n, "angle": n, "category": str(i)} for i, n in enumerate(names)]}),
                         ("Sketch THREE storylines", PLAN), ("Write one story for this", {"title": "Mosquito", "story": _said(STORY)}), ("Plan the pictures for this", STORY), ("editor of this 3D", FINE), ("You hear this story once", HEARD), ("last check before", look or {"score": 8, "problems": []})):
            if key in prompt:
                calls.append(key)
                return json.dumps(ans)
        raise AssertionError(prompt[:200])
    return fake


STORY = _script("There is exactly one mosquito in your house tonight, and it has chosen you,", "so you grab a slipper, take the biggest swing of your life",
                "and miss the mosquito completely, but you do absolutely destroy the lamp.")


def _run_until_idle(limit=40):
    from builder import worker
    n = 0
    while worker.tick():
        n += 1
        assert n < limit


def test_from_a_tiktok_to_a_video_ready_to_post(tmp_path, monkeypatch, studio_box):
    from builder import api, concept, video_dir
    from studio import branding, goldset
    calls = []
    monkeypatch.setattr(claude, "RUNNER", _brain(calls))
    monkeypatch.setattr(goldset, "TRANSCRIBE", lambda p: [{"w": "Paint", "s": .2, "e": .6}, {"w": "everywhere.", "s": .7, "e": 1.3}], raising=False)
    monkeypatch.setattr(branding, "check_handle", lambda h: "unknown")
    f = _reference(tmp_path / "ref.mp4")
    with open(f, "rb") as fh:
        res = api.upload(fh, f.stat().st_size, "My TikTok.mp4")
    assert res["ok"], res
    pid = res["project"]
    _run_until_idle()
    p = db.project(pid)
    assert p["status"] == "pick" and len(p["concepts"]) == 3, db.q("SELECT * FROM tasks")
    assert p["blueprint"]["editing"]["cuts"] == 2
    assert not api.action({"action": "make", "project": pid})["ok"], "nothing is made before a channel is picked"
    assert api.action({"action": "choose", "project": pid, "index": 1})["ok"]
    assert set(concept.files(pid)) == {"profile.png", "banner.png", "description.txt", "strategy.md"}
    _run_until_idle()
    assert not db.q("SELECT id FROM videos"), "nothing is made by itself before Connor says yes to a sample"
    assert not api.action({"action": "run", "project": pid})["ok"]
    assert api.action({"action": "make", "project": pid})["ok"]
    _run_until_idle()
    v = db.video(db.one("SELECT id FROM videos")["id"])
    assert v["state"] == "ready", (v["state"], v["error"], v["checks"])
    ready = video_dir(v["id"]) / "ready"
    assert (ready / "caption.txt").read_text(encoding="utf-8") == "One bug. #fun"
    assert (ready / "Mosquito.mp4").stat().st_size > 10000 and (ready / "cover.jpg").exists()
    said, ids = api.news()
    assert "ready to post" in said and ids
    json.dumps(api.state(), default=str)
    # after his yes it goes on by itself, but never past the daily number
    assert api.action({"action": "approve", "video": v["id"]})["ok"] and api.action({"action": "run", "project": pid})["ok"]
    _run_until_idle()
    assert db.one("SELECT COUNT(*) n FROM videos")["n"] == 1
    api.action({"action": "options", "options": {"videos_per_day": 2}})
    _run_until_idle()
    rows = db.q("SELECT idea_id, state FROM videos")
    assert len(rows) == 2 and len({r["idea_id"] for r in rows}) == 2


def _made(monkeypatch, look=None):
    """A project with a script that passed, ready to be drawn."""
    _, vid = _project()
    monkeypatch.setattr(claude, "RUNNER", _brain([], look))
    db.update("videos", vid, script=write.tidy(STORY), state="making", title="Mosquito")
    return vid


def test_a_crash_while_drawing_goes_on_from_the_last_finished_shot(monkeypatch, studio_box):
    from builder import blender, worker
    vid = _made(monkeypatch)
    real, n = blender.RUNNER, []

    def dies(job):
        n.append(1)
        if len(n) == 2:
            raise RuntimeError("the power went out")
        return real(job)
    monkeypatch.setattr(blender, "RUNNER", dies)
    from builder import make
    monkeypatch.setattr(make, "BATCH_S", 1.0)                      # one shot at a time
    assert worker.tick()
    v = db.video(vid)
    assert v["state"] == "making" and v["attempts"] == 1 and v["not_before"] > 0 and v["owner"] is None
    db.update("videos", vid, not_before=0, owner="gone", heartbeat=0)
    assert worker.recover() == 1
    _run_until_idle()
    assert db.video(vid)["state"] == "ready"
    assert len(studio_box) == len(set(studio_box)) == 3, "no shot was drawn twice"


def test_two_workers_never_take_the_same_job(monkeypatch, studio_box):
    from builder import worker
    vid = _made(monkeypatch)
    assert worker._claim("videos", "state='making'") == vid
    assert worker._claim("videos", "state='making'") is None


def test_one_idea_never_becomes_two_videos():
    import sqlite3
    from builder import worker
    pid, vid = _project()
    idea = db.one("SELECT idea_id FROM videos WHERE id=?", vid)["idea_id"]
    worker.new_video(pid, idea_id=idea)
    with pytest.raises(sqlite3.IntegrityError):
        worker.new_video(pid, idea_id=idea)


def test_husss_shorts_go_first(monkeypatch, studio_box):
    from builder import worker
    vid = _made(monkeypatch)
    monkeypatch.setattr(worker, "_studio_first", lambda: "HussUniversity's Short goes first")
    assert not worker.tick() and db.video(vid)["state"] == "making" and not studio_box


def test_a_broken_video_is_kept_back(monkeypatch, studio_box):
    from builder import worker
    bad = {"score": 4, "problems": [{"shot": 2, "level": "major", "what": "gus is missing"}]}
    vid = _made(monkeypatch, bad)
    _run_until_idle()
    v = db.video(vid)
    assert v["state"] == "held" and "gus is missing" in v["checks"][0]
    assert worker.caption(v["script"]).startswith("One bug.")


def test_a_frozen_black_silent_video_fails_the_technical_check(tmp_path):
    from builder import check
    from clipper import media
    wav = tmp_path / "s.wav"
    media.write_wav(wav, np.zeros(48000 * 4), 48000)
    w = media.FrameWriter(tmp_path / "v.mp4", 1080, 1920, 10, audio=wav)
    for _ in range(40):
        w.write(np.zeros((1920, 1080, 3), np.uint8))
    w.close()
    why = " ".join(check.technical(tmp_path / "v.mp4", 4.0, [[0, 1, "a"], [1, 2, "b"], [2, 3, "c"]]))
    assert "black" in why and "stands still" in why and "quiet" in why


def test_todays_claude_calls_run_out_without_losing_anything(monkeypatch, studio_box):
    from builder import options, worker
    _, vid = _project()
    options.save({"claude_per_day": 0})
    db.run("UPDATE projects SET not_ideas_before=9e12")
    assert worker.tick()
    v = db.video(vid)
    assert v["state"] == "writing" and v["attempts"] == 0 and v["note"].startswith("Waiting")


def test_files_that_are_no_video_are_refused(tmp_path):
    from builder import api
    import io
    res = api.upload(io.BytesIO(b"hello" * 100), 500, "note.mp4")
    assert not res["ok"] and not db.q("SELECT id FROM projects")


def test_a_tiktok_link_is_read_but_never_downloaded(monkeypatch):
    from builder import api, intake
    monkeypatch.setattr(intake, "FETCH", lambda url: {"title": "Wine", "author_name": "x"})
    res = api.action({"action": "link", "link": "https://www.tiktok.com/@a/video/123"})
    assert res["ok"] and "Save video" in res["message"]
    assert not api.action({"action": "link", "link": "https://evil.example/tiktok.com"})["ok"]


def test_the_page_and_its_buttons(monkeypatch):
    import threading
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer
    import display
    srv = ThreadingHTTPServer(("127.0.0.1", 0), display._Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"

    def post(headers):
        r = urllib.request.Request(base + "/cartoons/action", b'{"action": "pause"}', headers)
        return json.loads(urllib.request.urlopen(r, timeout=10).read())
    try:
        assert b"Cartoon Dashboard" in urllib.request.urlopen(base + "/cartoons", timeout=10).read()
        st = json.loads(urllib.request.urlopen(base + "/cartoons/state", timeout=10).read())
        assert st["projects"] == [] and st["token"] == display.TOKEN
        for path in ("/cartoons/video/1", "/cartoons/brand/1/..%2f..%2fbuilder.db", "/cartoons/nope"):
            with pytest.raises(urllib.error.HTTPError):
                urllib.request.urlopen(base + path, timeout=10)
        with pytest.raises(urllib.error.HTTPError):
            post({})
        with pytest.raises(urllib.error.HTTPError):
            post({"X-Jarvis-Token": display.TOKEN, "Origin": "https://evil.example"})
        assert post({"X-Jarvis-Token": display.TOKEN})["ok"] and db.get("paused") is True
    finally:
        srv.shutdown()
        srv.server_close()


def test_switching_off_lets_the_video_being_made_finish():
    from builder import api
    pid = db.insert("projects", name="Gus", sample_ok=1, running="on")
    vid = db.insert("videos", project_id=pid, state="making", title="Toast")
    res = api.action({"action": "auto_off", "project": pid})
    assert res["ok"] and "finished" in res["message"]
    assert db.project(pid)["running"] == "stopped" and db.video(vid)["state"] == "making"


def _drawn(path, faces=False):
    """A plain drawing, or one with a pair of open cartoon eyes."""
    import cv2
    path.parent.mkdir(parents=True, exist_ok=True)
    im = np.full((1280, 720, 3), (200, 180, 120), np.uint8)
    for x in (300, 420) if faces else ():
        cv2.ellipse(im, (x, 480), (52, 66), 0, 0, 360, (240, 240, 240), -1)
        cv2.ellipse(im, (x, 480), (18, 28), 0, 0, 360, (15, 15, 15), -1)
    cv2.imwrite(str(path), im)


def test_the_cover_is_the_star_with_his_eyes_open_and_can_be_changed():
    from PIL import Image
    from builder import api, cover, video_dir
    gus = lambda mood, shot: {"cast": [{"who": "gus", "mood": mood, "does": "panic"}], "things": [], "shows": "",
                               "camera": {"shot": shot, "on": "gus"}}   # noqa: E731
    town = {"cast": [], "things": [], "shows": "", "camera": {"shot": "far", "on": "far"}}
    script = {"title": "The Fucking Toast", "caption": "x", "hashtags": [], "strong": ["toast"],
              "scenes": [dict(panic=p, say="Oh no.", place="street", shots=x) for p, x in (
                  (1, [gus("happy", "medium"), town]), (5, [gus("scream", "close"), town]), (2, [town, town]))]}
    vid = db.insert("videos", project_id=1, state="held", title="Toast", script=script, path="x")
    for k in range(6):
        for f in range(1, 11):
            _drawn(video_dir(vid) / "shots" / f"{k:03d}" / f"f{f:04d}.jpg", faces=k == 2 and f == 9)
    assert [r[1] for r in cover.ranked(script)][:2] == [2, 0]
    assert cover.choose(vid, script)[0].parts[-2:] == ("002", "f0009.jpg"), "the frame where nothing hides his face"
    cover.missing()
    n = api._video(vid)["covers"]
    assert n >= 3 and api._video(vid)["cover"] == 1 and api.media("cover", vid, n) and not api.media("cover", vid, 99)
    with Image.open(api.media("cover", vid)) as im:
        assert im.size == (1080, 1440), "TikTok crops covers to 3:4"
    assert api.action({"action": "cover", "video": vid, "pick": 2})["ok"]
    assert api.media("cover", vid).read_bytes() == api.media("cover", vid, 2).read_bytes()
    assert not api.action({"action": "cover", "video": vid, "pick": 99})["ok"]


def test_every_title_fits_the_cover():
    from PIL import Image
    from builder import cover
    plain = Image.new("RGB", (cover.W, cover.H), "#808080")
    for t in ("Toast", "The Reply-All They Could Read From Space", "Supercalifragilisticexpialidocious",
              "You Borrowed Your Neighbor's Lawn Mower and Now the Entire Town Has No Grass Left at All"):
        im = cover.title(plain.copy(), t, ["toast"])
        white = Image.eval(im.convert("L"), lambda v: 255 if v > 165 else 0).getbbox()
        assert white[0] > 20 and white[2] < cover.W - 20 and white[1] > cover.H * .5 and white[3] < cover.H - 60, (t, white)


def test_the_page_shows_the_newest_finished_drawing():
    from builder import api, video_dir
    pid = db.insert("projects", name="Gus")
    vid = db.insert("videos", project_id=pid, state="making", title="Toast")
    assert api.media("live", vid) is None and api.media("live", 999) is None
    shot = video_dir(vid) / "shots" / "000"
    shot.mkdir(parents=True)
    for i in (1, 2, 3):
        (shot / f"f{i:04d}.jpg").write_bytes(b"x")
    assert api.media("live", vid).name == "f0002.jpg", "the last one may still be half written"
    assert api._video(vid)["drawn"]


def test_nothing_here_can_upload_or_touch_a_youtube_channel():
    for f in WORKER.parent.glob("*.py"):
        src = f.read_text(encoding="utf-8")
        assert not re.search(r"start_upload|send_file|studio\.publish|ytauth|import publish", src), f.name


def test_painted_roofs_astronauts_and_megaphones_are_drawn():
    def one(place, cast, things, cam):
        return stage.order(stage.carry([{"place": place, "shots": [stage.tidy({"cast": cast, "things": things, "camera": cam}, place)]}])[0]["shots"][0],
                           place, True, 1.5, "out")
    paint = {"kind": "paint", "text": "POTATOE"}
    town = one("town", [], [paint], {"shot": "high", "move": "pull"})
    assert town["props"][0]["text"] == "POTATOE" and town["camera"]["shot"] == "sky" and town["camera"]["back"] < 1      # near enough to read
    up = one("space", [{"who": "astronaut", "spot": "left", "does": "point"}], [paint], {"shot": "wide", "on": "middle"})
    assert up["set"] == "space" and up["cast"][0]["who"] == "astronaut" and up["camera"]["angle"] == 0
    cop = one("street", [{"who": "cop", "does": "announce", "holds": "megaphone"}], [], {"shot": "medium"})
    assert cop["cast"][0]["does"] == "announce" and cop["cast"][0]["holds"] == {"megaphone": "R"}
    assert one("office", [], [{"kind": "printer", "spot": "right", "text": "FASTER"}], {"shot": "medium"})["props"][0]["text"] == "FASTER"


def test_no_paper_flies_in_front_of_an_email_that_must_be_read():
    x = stage.tidy({"things": [{"kind": "screen", "spot": "left desk", "text": "POTATOE"}, {"kind": "papers"}], "camera": {"shot": "thing", "on": "left desk"}}, "office")
    o = stage.order(x, "office", True, 1.5, "out")
    assert o["camera"]["shot"] == "screen" and [p["kind"] for p in o["props"]] == ["screen"]


# ------------------------------------------------------------------------------------------ learning
def _weak(**scores):
    return dict(FINE, scores=dict(dict.fromkeys(write.SCORES, 8), **scores), fixes=["say what it cost"])


def test_every_draft_is_kept_and_the_change_that_helped_is_an_example(monkeypatch):
    from builder import api, learn
    pid, vid = _project()
    better = _script("There is one mosquito in your house tonight,", "so you swing a slipper and it costs four hundred dollars.")
    _answers(monkeypatch, [GOOD, _weak(ending=4), better, FINE])
    write.write(vid)
    rows = db.q("SELECT * FROM drafts ORDER BY id")
    assert len(rows) == 2 and json.loads(rows[0]["scores"])["ending"] == 4 and "say what it cost" in rows[0]["notes"]
    x = db.one("SELECT * FROM examples")
    assert x["kind"] == "rewrite" and "miss it badly" in x["before"] and "four hundred" in x["after"]
    db.update("videos", vid, state="failed")
    api.action({"action": "rescript", "video": vid})
    assert len(db.q("SELECT id FROM drafts")) == 2, "trying again keeps what was learned"
    learn.keep(vid, write._draft("Mosquito", _said(better)), [])
    assert len(db.q("SELECT id FROM drafts")) == 2, "the same draft isn't kept twice"
    assert "four hundred" in learn.for_writer(pid)


def test_the_writer_and_the_judge_hear_connors_words_the_usual_mistakes_and_the_best_script(monkeypatch):
    from builder import api
    pid, vid = _project()
    old = db.insert("videos", project_id=pid, key="old", state="posted", approved=1, views=900, script=write.tidy(_script("You burn the toast and the roof leaves town.")), title="Toast")
    for i in range(3):
        db.insert("drafts", project_id=pid, video_id=old, made_by="jarvis", script=str(i), scores={"ending": 5, "funny": 8}, average=6.5)
    assert api.action({"action": "feedback", "video": old, "words": "  the ending was  too slow "})["ok"]
    assert not api.action({"action": "feedback", "video": old, "words": " "})["ok"]
    asked = _answers(monkeypatch, [GOOD, FINE])
    write.write(vid)
    for prompt in asked:
        assert "the ending was too slow" in prompt and "the roof leaves town" in prompt
    assert "3 of your last 3 drafts" in asked[0] and "turning the story around" in asked[0] and "can't tell who" not in asked[0]
    assert api.state()["projects"][0]["videos"][-1]["said"] == ["the ending was too slow"] or api.state()["projects"][0]["videos"][0]["said"]


def test_the_first_script_is_written_as_before_when_nothing_was_learned(monkeypatch):
    _, vid = _project()
    asked = _answers(monkeypatch, [GOOD, FINE])
    write.write(vid)
    assert "USUAL MISTAKES" not in asked[0] and "owner said" not in asked[1] and examples.STORIES[0][1] in asked[0]


def test_the_weekly_note_keeps_connors_own_words_and_is_read_back(tmp_path, monkeypatch):
    from builder import learn
    from studio import obsidian
    pid, vid = _project()
    learn.keep(vid, write.tidy(GOOD), ["x"], {"scores": {"hook": 5}, "average": 6.0})
    assert learn.weekly(1000 * 86400) is None, "no vault, no note"
    monkeypatch.setattr(obsidian, "vault", lambda: tmp_path)
    monkeypatch.setattr(obsidian, "on", lambda: True)
    f = learn.weekly(1000 * 86400)
    assert "1 script draft" in f.read_text(encoding="utf-8") or "0 script drafts" in f.read_text(encoding="utf-8")
    assert "Cartoon maker" in (tmp_path / "Home.md").read_text(encoding="utf-8")
    f.write_text(f.read_text(encoding="utf-8") + "\nMore cats please.\n", encoding="utf-8")
    assert learn.weekly(1003 * 86400) is None
    assert learn.weekly(1008 * 86400) and "More cats please." in f.read_text(encoding="utf-8")
    assert "More cats please." in learn.for_writer(pid)


# ------------------------------------------------------------------------------------------ the story plan and the examples
def test_the_funniest_of_three_storylines_is_planned_once_and_then_written(monkeypatch):
    _, vid = _project()
    plans, weak = [], dict(FINE, scores=dict.fromkeys(write.SCORES, 5), fixes=["x"])
    asked = _answers(monkeypatch, [GOOD, weak, GOOD, FINE], plans=plans)
    write.write(vid)
    assert len(plans) == 1 and all(shape in plans[0] for shape, _ in examples.STORIES)
    for prompt in (asked[0], asked[2]):
        assert "The joke: the slipper is the landlord's" in prompt and "is a cop" not in prompt
    assert db.video(vid)["meta"]["plan"]["lines"][0]["scores"]["funny"] == 9


def test_a_storyline_that_falls_apart_loses_and_a_stuck_script_may_switch(monkeypatch):
    _, vid = _project()
    plan = dict(storylines=[_line("holds together", 7), _line("makes no sense", 10, logic=3), _line("also holds", 6)])
    weak = dict(FINE, scores=dict.fromkeys(write.SCORES, 6), fixes=["x"])
    asked = _answers(monkeypatch, [GOOD, weak] * 3 + [GOOD, FINE], plan=plan)
    write.write(vid)
    assert "The joke: holds together" in asked[0] and "also holds" not in asked[4]
    assert "The joke: holds together" in asked[6] and "tell this one instead" in asked[6] and "also holds" in asked[6]


@pytest.mark.parametrize("plan", [[], {}, {"storylines": "x"}, {"storylines": [{"joke": "x"}, None, {"steps": [None], "joke": "x", "ending": "y"}], "pick": None}])
def test_without_a_usable_plan_the_script_is_still_written(monkeypatch, plan):
    _, vid = _project()
    asked = _answers(monkeypatch, [GOOD, FINE], plan=plan)
    write.write(vid)
    assert "THE STORY PLAN" not in asked[0]


def test_the_silly_rule_and_the_running_gag_reach_the_writer(monkeypatch):
    _, vid = _project()
    ruled = dict(_line("he won't let go"), rule="the cop never lets go of your sleeve", gag="the sleeve")
    asked = _answers(monkeypatch, [GOOD, FINE], plan={"storylines": [ruled], "pick": 1})
    write.write(vid)
    assert "true in every scene: the cop never lets go" in asked[0] and "nearly every scene: the sleeve" in asked[0]
    assert "silly rule, true" not in write._storyline(_line("no rule"))


def test_a_new_script_for_the_same_idea_gets_a_new_plan(monkeypatch):
    from builder import api
    _, vid = _project()
    plans = []
    db.insert("videos", project_id=1, key="old", state="ready", title="Toast", script=write.tidy(_script("You burn toast,", "a goat gets elected,", "and it's fine.")))
    _answers(monkeypatch, [GOOD, FINE, GOOD, FINE], plans=plans)
    write.write(vid)
    db.update("videos", vid, state="ready")
    assert api.action({"action": "rescript", "video": vid})["ok"]
    write.write(vid)
    assert "a goat gets elected" in plans[0], "the middle of an earlier video is taken too"
    assert len(plans) == 2 and "turned down: the slipper is the landlord's" in plans[1] and "turned down" not in plans[0]


def test_connors_scripts_come_first_and_the_writer_always_sees_several_stories(monkeypatch):
    from builder import learn
    pid, vid = _project()
    assert learn.examples(pid, vid).count("EXAMPLE ") == len(examples.STORIES) >= 3
    for i in range(5):
        db.insert("videos", project_id=pid, key=f"o{i}", state="posted", approved=1, views=i, script=write.tidy(_script(f"Story number {i} about a goat.")))
    text = learn.examples(pid, vid)
    assert text.count("EXAMPLE ") == learn.EXAMPLES and text.index("number 4") < text.index("number 3") < text.index(examples.STORIES[0][1])
    assert "number 1 " not in text


def test_the_example_stories_follow_the_rules_and_are_not_alike():
    for _, text in examples.STORIES:
        assert write.choppy(text) is None and 200 <= len(text.split()) <= 300 and "gus" not in text.lower()
    for i, (_, a) in enumerate(examples.STORIES):
        assert all(original.shared(a, b) < .05 for _, b in examples.STORIES[i + 1:])


def test_a_copied_example_is_sent_back(monkeypatch):
    pid, vid = _project()
    copy = _script(*[" ".join(examples.STORIES[1][1].split()[i:i + 9]) for i in (0, 9)])
    assert any("example story" in x for x in write.story_problems(db.project(pid), "T", _said(copy), vid))
    asked = _answers(monkeypatch, [GOOD, dict(FINE, borrowed="the ending, from example 2"), GOOD, dict(FINE, borrowed="None.")])
    write.write(vid)
    assert "borrowed from an example story" in asked[2] and "from example 2" in asked[2]


def test_the_checker_remembers_what_it_asked_for(monkeypatch):
    _, vid = _project()
    asked = _answers(monkeypatch, [GOOD, _weak(ending=4), GOOD, FINE])
    write.write(vid)
    assert "LAST TIME YOU ASKED" not in asked[1] and "say what it cost" in asked[3].split("LAST TIME YOU ASKED")[1]


def test_a_story_that_passed_is_not_written_again_when_its_pictures_fail(monkeypatch):
    _, vid = _project()
    cuts = []
    asked = _answers(monkeypatch, [GOOD, FINE], cuts=cuts)
    real = claude.RUNNER

    def broken(prompt, timeout, web):
        return json.dumps({"scenes": "x"}) if "Plan the pictures for this" in prompt else real(prompt, timeout, web)
    monkeypatch.setattr(claude, "RUNNER", broken)
    with pytest.raises(jobs.Transient):
        write.write(vid)
    monkeypatch.setattr(claude, "RUNNER", real)
    assert write.spoken(write.write(vid)) == _said(GOOD) and len(asked) == 2 and _said(GOOD) in cuts[0]


def test_a_draft_from_the_older_way_of_writing_starts_over(monkeypatch):
    _, vid = _project()
    old = write.tidy(GOOD)
    db.update("videos", vid, script=old)
    db.merge_meta(vid, rewrites=3, fix=["add a truck"], judge={"average": 5.0}, best={"average": 9.0, "script": old, "fixes": ["x"], "judge": {}})
    asked = _answers(monkeypatch, [GOOD, _weak(ending=4), GOOD, FINE])
    write.write(vid)
    assert "add a truck" not in asked[0] and "STUCK" not in asked[2] and len(asked) == 4


def test_the_shots_keep_the_storys_exact_words_and_are_cut_where_a_teller_breathes():
    story = "You lose your brother-in-law's duck out the window, and he's here in twenty minutes, so you run."
    says = ("You lose your", "brother-in-laws duck out the", "window and he's", "here in twenty", "minutes so you jog")
    got = write.fitted(story, write.tidy(_script(*says)))
    cut = [x["say"] for x in got["scenes"][0]["shots"]]
    assert " ".join(cut) == story == got["scenes"][0]["say"]
    assert len(cut) == 5 and not any(c.split()[-1].lower() in write.HANGING for c in cut[:-1]), cut


def test_the_story_writer_and_the_checker_never_see_the_references_beats():
    pid, _ = _project()
    bp = db.project(pid)["blueprint"]
    bp["beats"] = [{"name": "Whole-town takeover", "from": 0, "to": 1, "job": "officials join in"}]
    assert "takeover" in write.blueprint.brief(bp) and "takeover" not in write.blueprint.story_brief(bp) and "paint" in write.blueprint.story_brief(bp)


def test_big_things_go_behind_the_people_the_camera_is_on():
    who = [{"who": "gus", "spot": "right"}]
    boxes = [{"kind": "boxes", "spot": "right", "size": 3}]
    o = _order("office", cast=who, things=boxes, camera={"shot": "close", "on": "gus"})
    assert o["props"][0]["at"][1] > o["cast"][0]["at"][1] + 1                         # he stood inside them, so the picture was a box
    o = _order("office", cast=who, things=[{"kind": "boxes", "spot": "left", "size": 1}], camera={"shot": "close", "on": "gus"})
    assert o["props"][0]["at"][:2] == list(stage.PLACES["office"]["spots"]["left"][:2])      # not in the way: stays where it was put
    o = _order("street", cast=who, things=[{"kind": "crowd", "spot": "front", "size": 2}], camera={"shot": "wide", "on": "gus"})
    assert o["props"][0]["at"][1] > o["cast"][0]["at"][1] + .5
    o = _order("office", cast=[], things=boxes, camera={"shot": "thing", "on": "right"})
    assert o["props"][0]["at"][:2] == list(stage.PLACES["office"]["spots"]["right"][:2])


def test_the_camera_never_looks_past_everybody():
    o = _order("street", cast=[{"who": "gus", "spot": "middle"}], camera={"shot": "low", "on": "window"})
    assert o["camera"]["on"] == "gus"
    o = _order("living_room", cast=[{"who": "gus", "spot": "middle"}], camera={"shot": "medium", "on": "front"})
    assert o["camera"]["on"] == list(stage.PLACES["living_room"]["spots"]["front"])
    o = _order("street", cast=[{"who": "boss", "does": "announce", "holds": "megaphone"}], camera={"shot": "close", "on": "boss"})
    assert o["camera"]["shot"] == "medium"                                          # up close the megaphone hides his face


def test_what_people_hold_and_eat_is_in_the_picture():
    boss = {"who": "boss", "does": "raise", "holds": "sign", "text": "QUESTIONS?"}
    cam = _order("office", cast=[boss], camera={"shot": "low", "on": "boss"})["camera"]
    assert cam["shot"] == "wide" and cam["up"] > 0                                    # the sign over his head isn't cut off
    assert _order("office", cast=[{"who": "gus", "does": "hold", "holds": "paper", "text": "BILL"}], camera={"shot": "close", "on": "gus"})["camera"]["shot"] == "medium"
    o = _order("office", cast=[{"who": "gus", "spot": "left"}, {"who": "boss", "spot": "right"}], things=[{"kind": "pizza", "spot": "in front of face", "size": 3}], camera={"shot": "medium", "on": "boss"})
    assert o["props"][0]["face"] == "boss" and o["props"][0]["size"] <= .65            # in his mouth, wherever he stands
    assert _order("street", cast=[{"who": "boss", "cream": True}])["cast"][0]["cream"] is True


def test_nobody_stands_hidden_right_behind_somebody():
    o = _order("office", cast=[{"who": "gus", "spot": "front"}, {"who": "boss", "spot": "back"}], camera={"shot": "medium"})
    a, b = o["cast"]
    assert abs(a["at"][0] - b["at"][0]) >= .5
    a, b = _order("office", cast=[{"who": "gus", "spot": "front", "does": "sit"}, {"who": "boss", "spot": "back"}])["cast"]
    assert a["at"][0] == b["at"][0]                                                    # over somebody sitting down you can see


def _told(monkeypatch, story, verdict):
    """Claude for one story with other openings; returns the prompts of the story and its check."""
    asked = []

    def fake(prompt, timeout, web):
        if "Sketch THREE storylines" in prompt:
            return json.dumps(PLAN)
        if "Plan the pictures for this" in prompt:
            return json.dumps(GOOD)
        asked.append(prompt)
        return json.dumps(story if len(asked) == 1 else verdict)
    monkeypatch.setattr(claude, "RUNNER", fake)
    return asked


TOLD = {"title": "Mosquito", "story": "There is one mosquito in your house tonight. So you grab a slipper and you miss it so badly."}


def test_the_checker_picks_the_best_opening_and_the_rest_stays(monkeypatch):
    _, vid = _project()
    bad = ["Two sentences. Here.", "no full stop", "This opening goes on and on and on and on and on and on without one single comma or an end at all."]
    asked = _told(monkeypatch, dict(TOLD, openings=bad + ["A mosquito just slapped you.", "Your slipper is broken and so are you."]), dict(FINE, opening=2))
    write.write(vid)
    meta = db.video(vid)["meta"]
    assert "1. A mosquito just slapped you." in asked[1] and "2. Your slipper" in asked[1] and "Two sentences" not in asked[1]
    assert meta["story"]["story"] == "Your slipper is broken and so are you. So you grab a slipper and you miss it so badly."
    assert write.spoken(db.video(vid)["script"]) == meta["story"]["story"] and not meta["story"]["openings"]


@pytest.mark.parametrize("pick", [0, 9, -1, None, "best"])
def test_a_missing_or_wrong_pick_keeps_the_storys_own_opening(monkeypatch, pick):
    _, vid = _project()
    _told(monkeypatch, dict(TOLD, openings=["A mosquito just slapped you."]), dict(FINE, opening=pick))
    write.write(vid)
    assert db.video(vid)["meta"]["story"]["story"] == TOLD["story"]


def _rated(monkeypatch, *rows):
    asked = []
    ans = {"ideas": [{"id": i, "repeats": r, "why": "w", "scores": dict.fromkeys(write.IDEA_JUDGED, n)} for i, n, r in rows]}
    monkeypatch.setattr(claude, "RUNNER", lambda prompt, timeout, web: asked.append(prompt) or json.dumps(ans))
    return asked


def test_ideas_are_rated_once_and_the_best_one_is_made_first(monkeypatch):
    from builder import worker
    pid, _ = _project()
    db.run("UPDATE ideas SET status='used' WHERE project_id=?", pid)
    toast, wave, cake, bus = (db.insert("ideas", project_id=pid, title=t, hook="h", angle="a", category=c)
                              for t, c in (("Toast", "home"), ("Wave", "street"), ("Cake", "home"), ("Bus", "street")))
    assert worker._unrated()
    asked = _rated(monkeypatch, (toast, 9, "the toast story"), (wave, 7, ""), (cake, 4, ""), (bus, 8, "none"), (999, 10, ""))
    assert write.rate(pid) == 2 and "Mosquito" in asked[0]
    assert [i["title"] for i in write.waiting(pid)] == ["Bus", "Wave"] and write.next_idea(pid)["id"] == bus
    assert not worker._unrated()


def test_the_best_idea_stays_even_when_all_are_weak_and_no_rating_changes_nothing(monkeypatch):
    pid, _ = _project()
    db.run("UPDATE ideas SET status='used' WHERE project_id=?", pid)
    a, b = (db.insert("ideas", project_id=pid, title=t, hook="h", angle="a", category="c") for t in ("A", "B"))
    monkeypatch.setattr(claude, "RUNNER", lambda *x: json.dumps({"ideas": [{"id": a}]}))
    with pytest.raises(jobs.Transient):
        write.rate(pid)
    assert write.next_idea(pid)["id"] == a
    _rated(monkeypatch, (a, 3, ""), (b, 5, ""))
    assert write.rate(pid) == 1 and write.next_idea(pid)["id"] == b


def test_an_old_story_is_still_taken_after_twelve_newer_ones():
    """Cartoon 66: "You Hold the Door for One Person" was started five days after "You Held the Door One Second Too Long" was approved. Only the last twelve were looked at."""
    pid, vid = _project()
    script = {"scenes": [{"say": "you held the door one second too long", "shots": []}]}
    db.update("videos", vid, title="You Held the Door One Second Too Long", state="ready", script=script)
    for n in range(20):
        db.insert("videos", project_id=pid, key=f"n{n}", state="ready", title=f"Story {n}", script={"scenes": [{"say": f"something else {n}", "shots": []}]})
    taken = write._taken(pid, 0)
    assert "You Held the Door One Second Too Long" in taken and all(f'"Story {n}"' in taken for n in range(20))


def test_the_rating_and_the_plan_know_what_the_example_stories_are_about(monkeypatch):
    pid, vid = _project()
    a = db.insert("ideas", project_id=pid, title="A", hook="h", angle="a", category="c")
    rated, plans = _rated(monkeypatch, (a, 7, "")), []
    write.rate(pid)
    _answers(monkeypatch, [GOOD, FINE], plans=plans)
    write.write(vid)
    assert all("one slice of toast" in x and "first test clip" in x for x in (rated[0], plans[0]))


def test_an_idea_taken_while_it_was_rated_stays_used(monkeypatch):
    pid, vid = _project()
    a, b = (db.insert("ideas", project_id=pid, title=t, hook="h", angle="a", category="c") for t in ("A", "B"))
    ans = {"ideas": [{"id": i, "repeats": "", "scores": dict.fromkeys(write.IDEA_JUDGED, 8)} for i in (a, b)]}

    def fake(*x):
        db.update("ideas", a, status="used", video_id=vid)
        return json.dumps(ans)
    monkeypatch.setattr(claude, "RUNNER", fake)
    write.rate(pid)
    assert db.one("SELECT status FROM ideas WHERE id=?", a)["status"] == "used" and write.next_idea(pid)["id"] == b
    db.update("ideas", a, status="new")                         # as an earlier version left it: its video still counts
    assert [i["id"] for i in write.waiting(pid) if i["id"] in (a, b)] == [b]


def test_ideas_are_topped_up_a_few_times_a_day_while_fewer_than_five_wait():
    from builder import worker
    pid, _ = _project()
    db.update("projects", pid, running="on")
    assert worker._needs_ideas()["id"] == pid                    # one idea waits: under the stock
    worker._top_ups(pid, worker.TOP_UPS)
    assert not worker._needs_ideas()                             # today's turns are used, and one idea is still there
    db.run("UPDATE ideas SET status='used' WHERE project_id=?", pid)
    assert worker._needs_ideas()                                 # none at all: two more turns
    worker._top_ups(pid, 2)
    assert not worker._needs_ideas()
    db.put(f"top_ups_{pid}", [time.time() - 90000, 9])           # yesterday's count is forgotten
    assert worker._needs_ideas()
    for n in range(worker.STOCK):
        db.insert("ideas", project_id=pid, title=f"A{n}", hook="h", angle="a", category="c")
    assert not worker._needs_ideas()                             # the stock is full


def test_a_polished_story_may_run_a_few_words_long(monkeypatch):
    _, vid = _project()
    want = 18
    long = "so you grab a slipper and you miss it " + " ".join(["badly"] * (int(write.POLISHED * want) - 17))
    better = _script("There is one mosquito in your kitchen now,", long)
    n = len(_said(better).split())
    assert write.LONGEST * want < n <= write.POLISHED * want
    asked = _answers(monkeypatch, [GOOD, dict(FINE, gaps=GAPS), better, FINE])
    assert "kitchen" in write.spoken(write.write(vid)) and len(asked) == 4 and "cut one somewhere else" in asked[2]


# ------------------------------------------------------------------------------------------ acting, camera and voice (phase 5)
def _acted_script(*shots, place="office", panic=2):
    return write.tidy({"title": "T", "scenes": [{"place": place, "panic": panic, "shots": list(shots)}]})


def _beat(say, does="stand", feel="calm", **k):
    return {"say": say, "feel": feel, "camera": {"shot": "medium", "on": "gus"}, "cast": [{"who": "gus", "does": does, "mood": "neutral", "spot": "middle", **k}]}


def test_the_words_are_acted_out_and_never_rewritten():
    from builder import acting
    s = _acted_script(_beat("You kick the desk", feel="angry"), _beat("and then you run.", feel="panic"))
    before = write.spoken(s)
    low = acting.relevance(s)
    assert low["weak"] == [1, 2] and any("kick" in m for r in acting.report(s) for m in r[2])
    acting.mended(s)
    assert [x["cast"][0]["does"] for x in s["scenes"][0]["shots"]] == ["kick", "run"]
    assert write.spoken(s) == before and acting.relevance(s)["score"] > low["score"]


def test_standing_still_on_purpose_is_no_fault():
    from builder import acting
    still = _acted_script(_beat("Nobody says a word.", feel="funny", mood="dead inside"))["scenes"][0]["shots"][0]
    lazy = _acted_script(_beat("Nobody says a word.", feel="excited"))["scenes"][0]["shots"][0]
    assert "nobody does anything" not in acting.score(still, "office")[1] and "nobody does anything" in acting.score(lazy, "office")[1]


def test_a_screen_that_says_snooze_needs_nobody_asleep():
    from builder import acting
    assert not acting.told("and it says, snooze.", "")


def test_a_second_action_starts_on_its_word():
    from builder import make
    s = _acted_script(_beat("You walk in and then you gasp loudly", "walk", then={"does": "gasp", "mood": "shocked", "word": "gasp"}))
    words = [[i * .4, i * .4 + .3, w] for i, w in enumerate(write.spoken(s).split())]
    x = make.timeline(s, {"seconds": 3.6, "words": words}, 15)[0]
    assert x["cast"][0]["next_at"] == pytest.approx(6 * .4 - .1, abs=.01)
    o = stage.order(x, "office", False, x["seconds"], "x")
    assert o["cast"][0]["next"][0] == "gasp" and o["cast"][0]["then"][0] == "shocked"


def test_what_is_thrown_goes_at_the_other_one():
    s = _acted_script({"say": "He throws it at you", "feel": "angry", "camera": {"shot": "medium", "on": "boss"}, "cast": [
        {"who": "boss", "does": "throw", "mood": "angry", "spot": "right", "holds": "clock", "looks": "gus"}, {"who": "gus", "does": "duck down", "mood": "scared", "spot": "left"}]})
    o = stage.order(s["scenes"][0]["shots"][0], "office", False, 2, "x")
    him = {c["who"]: c["at"][0] for c in o["cast"]}
    assert o["throws"]["boss"][0] < him["gus"] < him["boss"]


def test_nobody_walks_through_the_bed():
    s = _acted_script(dict(_beat("You walk", "walk", facing="right"), things=[{"kind": "bed", "spot": "middle"}]), place="living_room")
    o = stage.order(s["scenes"][0]["shots"][0], "living_room", False, 2, "x")
    bed = next(p for p in o["props"] if p["kind"] == "bed")
    assert o["cast"][0]["at"][1] <= bed["at"][1] - 1.2


def test_the_voice_plan_keeps_every_word_and_stays_in_the_safe_range():
    from builder import feel
    s = _acted_script(dict(_beat("Everything is fine today.", feel="calm")), dict(_beat("Then the whole ceiling", feel="surprise"), stress="ceiling"),
                      dict(_beat("falls right on your head.", feel="surprise"), pause="short"), panic=5)
    lines = feel.voice_lines(s)
    assert " ".join(r["text"] for r in lines) == write.spoken(s) and lines[0]["pause"] == 0
    assert lines[0]["exaggeration"] < lines[1]["exaggeration"] <= feel.FEELING[1]
    assert {m[1] for m in feel.marks(s)} == {"pause", "stress"} and set(feel.FEELS) >= {r["feel"] for r in lines}


def test_the_checks_hear_a_flat_a_rushed_and_a_cut_off_line():
    from builder import delivery
    t = np.arange(24000 * 3) / 24000
    fade = np.minimum(1, np.minimum(t, 3 - t) * 10)
    flat = (np.sin(np.cumsum(2 * np.pi * (130 + 4 * np.sin(2 * np.pi * .7 * t)) / 24000)) * .4 * fade).astype(np.float32)
    lively = (np.sin(np.cumsum(2 * np.pi * (130 + 40 * np.sin(2 * np.pi * .7 * t)) / 24000)) * .4 * fade).astype(np.float32)
    assert delivery.heard(flat, 24000, 8)["faults"] == ["flat"]
    assert delivery.heard(lively, 24000, 8)["faults"] == [] and delivery.pitch(lively, 24000) > delivery.pitch(flat, 24000)
    assert "rushed" in delivery.heard(lively, 24000, 24)["faults"]
    assert "cut off" in delivery.heard(lively[:36000], 24000, 5)["faults"]
    assert abs(delivery.level(delivery.even(lively * .2)) - delivery.level(delivery.even(lively))) < .2


def test_a_pause_never_cuts_a_word_and_moves_the_later_ones():
    from builder import delivery
    rate, tone = 24000, lambda n: (np.sin(np.arange(int(24000 * n)) / 12) * .4).astype(np.float32)
    wav = np.concatenate([tone(.5), np.zeros(int(.1 * rate), np.float32), tone(.5)])
    words = [[0, .5, "one"], [.6, 1.1, "two"]]
    out, moved, done = delivery.put_marks(wav, words, [(1, "pause", .4)], rate)
    assert done["pauses"] == 1 and moved[1][0] == pytest.approx(.9, abs=.02) and len(out) / rate == pytest.approx(1.4, abs=.02)
    out, moved, done = delivery.put_marks(tone(1.1), [[0, .55, "one"], [.55, 1.1, "two"]], [(1, "pause", .4)], rate)
    assert done["pauses"] == 0 and len(out) == len(tone(1.1))


def _chatterbox(jobs):
    from clipper import media

    def fake(tool, worker, job, timeout):
        jobs.append(job)
        parts, pos, wav = [], 0, []
        for i, s in enumerate(job["segments"]):
            n = int(24000 * .35 * len(s["text"].split()))
            t = np.arange(n) / 24000
            wav.append((np.sin(np.cumsum(2 * np.pi * (130 + 40 * np.sin(2 * np.pi * .7 * t)) / 24000)) * .4 * np.minimum(1, np.minimum(t, n / 24000 - t) * 10)).astype(np.float32))
            parts.append({"seg": i, "text": s["text"], "start": pos, "end": pos + n})
            pos += n
        media.write_wav(Path(job["out"]), np.concatenate(wav), 24000)
        return {"parts": parts, "rate": 24000}
    return fake


def test_each_sentence_gets_its_own_feeling(tmp_path, monkeypatch):
    from builder import make
    from studio import engines, narration, video, voicecheck
    jobs, story = [], _acted_script(_beat("Everything is completely fine today.", feel="calm"), _beat("Then the ceiling falls on your head!", feel="panic"))
    monkeypatch.setattr(engines, "RUNNER", _chatterbox(jobs))
    monkeypatch.setattr(voicecheck, "on", lambda: False)
    monkeypatch.setattr(narration, "SYNTH", lambda t, v, s: (np.zeros(24000, np.float32) + .1, 24000))
    monkeypatch.setattr(video, "word_times", lambda *a, **k: ([], {"method": "even spread"}))
    said = make.voice(story, tmp_path)
    segs = jobs[0]["segments"]
    assert len(segs) == 2 and all(s["whole"] for s in segs) and segs[0]["exaggeration"] < segs[1]["exaggeration"]
    assert [w[2] for w in said["words"]] == write.spoken(story).split() and said["delivery"]["feelings"] == ["calm", "panic"]
    n = len(jobs)
    assert make.voice(story, tmp_path) == said and len(jobs) == n               # recorded once


def test_the_rehearsal_steps_back_until_somebody_is_seen(tmp_path, monkeypatch):
    from builder import blender, make
    shots = [dict(x, place="office", night=False, seconds=2.0) for x in _acted_script(_beat("You wave", "wave"), _beat("and wave again", "wave"))["scenes"][0]["shots"]]
    asked = []

    def look(orders, w, h, fps, timeout=900):
        asked.append(len(orders))
        good = {"gus": {"in": 1, "free": 1, "moves": .1, "size": .2}}
        return [(good if o["camera"]["back"] > 1 or i == 0 and len(orders) == 2 else {"gus": {"in": .1, "free": .1, "moves": .1, "size": .2}}, []) for i, o in enumerate(orders)]
    monkeypatch.setattr(blender, "rehearse", look)
    out, got = make.rehearse(shots, tmp_path)
    assert asked == [2, 1] and "fix" not in out[0] and out[1]["fix"] == {"back": 1.25} and got["hidden"] == []
    make.rehearse(shots, tmp_path)
    assert asked == [2, 1]                                                       # remembered
    make.rehearse([shots[0], dict(shots[1], camera=dict(shots[1]["camera"], shot="low"))], tmp_path)
    assert asked[2] == 1                                                         # one new picture: only that one is looked at again

    def broken(*a, **k):
        raise blender.BlenderError("no")
    monkeypatch.setattr(blender, "rehearse", broken)
    assert make.rehearse(shots[:1], tmp_path / "new") == (shots[:1], [])               # drawn without it


def test_broken_shots_are_planned_and_drawn_again(monkeypatch, studio_box):
    from builder import worker
    vid = _made(monkeypatch, {"score": 5, "problems": [{"shot": 2, "level": "major", "what": "nobody swings"}]})
    story = json.loads(json.dumps(STORY))
    for s in story["scenes"]:
        for x in s["shots"]:
            x["feel"] = "funny"
    db.update("videos", vid, script=write.tidy(story))
    words, asked = write.spoken(write.tidy(story)), []

    def another(script, wrong, images=()):
        asked.append(dict(wrong))
        script = json.loads(json.dumps(script))
        s, i = quality.nth(script, 2)
        s["shots"][i]["camera"]["shot"] = "low"
        return script
    monkeypatch.setattr(write, "reshoot", another)
    _run_until_idle()
    v = db.video(vid)
    assert [list(a) for a in asked] == [[2]] and asked[0][2].startswith("nobody swings") and v["state"] == "held" and v["meta"]["repaired"] == [2] and write.spoken(v["script"]) == words
    r = v["meta"]["report"]
    assert v["meta"]["repairs"]["rejected"] == [2] == r["rejected"] and r["repaired"] == 1 and r["failed"] == 1, "nobody could say that the new picture is better, so the old one is back"
    row = v["meta"]["repairs"]["rows"][0]
    assert (row["decision"], row["in_video"], row["cause"]) == ("rejected", False, "acting") and row["reason"] and (video_dir(vid) / row["before"]).exists() and (video_dir(vid) / row["after"]).exists()
    assert r["export"]["ok"] and r["looked"] == 3 and "Repairs tried: 1, in the finished video: 0" in (video_dir(vid) / "picture-report.txt").read_text(encoding="utf-8")


def _directed_video(monkeypatch):
    """A video ready to be drawn, whose shots have a feeling (only those get new pictures)."""
    vid = _made(monkeypatch)
    story = json.loads(json.dumps(STORY))
    for s in story["scenes"]:
        for x in s["shots"]:
            x["feel"] = "funny"
    db.update("videos", vid, script=write.tidy(story))
    return vid


def _test_pictures(monkeypatch, fail=()):
    """Blender's quick stills, as grey squares. Returns the numbers of the shots it was asked for."""
    import cv2
    from builder import blender
    asked = []

    def stills(orders, w, h, fps, samples, timeout=900):
        out = []
        for o in orders:
            n = int(Path(o["out"]).name) + 1
            asked.append(n)
            if n not in fail:
                for k in range(len(o["only"])):
                    cv2.imwrite(str(Path(o["out"]) / f"still{k}.jpg"), np.full((h, w, 3), 90, np.uint8))
            out.append({"ok": n not in fail, "error": "no such thing"})
        return out
    monkeypatch.setattr(blender, "peek", stills)
    monkeypatch.setattr(blender, "RUNNER", None)
    monkeypatch.setattr(blender, "installed", lambda: True)
    return asked


def _checked(vid, tmp_path, twice=False):
    from builder import make, preview
    v = db.video(vid)
    words = write.spoken(v["script"]).split()
    said = {"seconds": len(words) * .3 + .7, "words": [[i * .3, i * .3 + .28, w] for i, w in enumerate(words)]}
    again = (lambda s: make.timeline(s, said, 10)) if twice else None
    return preview.check(vid, v["script"], make.timeline(v["script"], said, 10), tmp_path, again=again)


def test_broken_pictures_are_planned_again_before_the_drawing(tmp_path, monkeypatch, studio_box):
    vid, drawn, prompts = _directed_video(monkeypatch), _test_pictures(monkeypatch, fail=(3,)), []

    def fake(prompt, timeout, web):
        prompts.append(prompt)
        if "quick test pictures" in prompt:
            return json.dumps({"broken": [{"shot": 2, "what": "nobody swings"}, {"shot": 99, "what": "?"}, "x", {"shot": 1, "what": ""}]})
        return json.dumps({"shots": [{"shot": 2, "camera": {"shot": "low", "on": "gus"}, "cast": [{"who": "gus", "does": "swat", "mood": "angry", "holds": "slipper", "spot": "left"}]}]})
    monkeypatch.setattr(claude, "RUNNER", fake)
    before = write.spoken(db.video(vid)["script"])
    new = _checked(vid, tmp_path)
    v = db.video(vid)
    assert drawn == list(range(1, len(drawn) + 1)) and len(prompts) == 2 and "nobody swings" in prompts[1] and "can't be drawn at all" in prompts[1] and "The sheets show them" in prompts[1]
    assert v["script"] == new and write.spoken(new) == before and v["meta"]["preview"]["changed"] and set(v["meta"]["preview"]["wrong"]) == {"2", "3"}
    assert [x for s in new["scenes"] for x in s["shots"]][1]["camera"]["shot"] == "low"
    assert _checked(vid, tmp_path) is None and len(prompts) == 2                 # once per video


def test_good_pictures_cost_one_look_and_a_restart_pays_for_it_once(tmp_path, monkeypatch, studio_box):
    vid, drawn, prompts = _directed_video(monkeypatch), _test_pictures(monkeypatch), []
    monkeypatch.setattr(claude, "RUNNER", lambda prompt, *a: prompts.append(prompt) or json.dumps({"broken": []}))
    assert _checked(vid, tmp_path) is None and len(prompts) == 1
    n = len(drawn)
    db.merge_meta(vid, preview=None)                                             # as if Jarvis stopped before writing it down
    assert _checked(vid, tmp_path) is None and len(prompts) == 1 and len(drawn) == n


def _picky(monkeypatch, broken, missing=()):
    """Claude, who finds these shots broken: one list per look. Returns the prompts of his looks and of his new plans."""
    looks, plans, left = [], [], list(broken)

    def fake(prompt, timeout, web):
        if "quick test pictures" in prompt:
            looks.append(prompt)
            return json.dumps({"broken": left.pop(0), "missing": missing if len(looks) == 1 else []})
        plans.append(prompt)
        return json.dumps({"shots": [{"shot": 2, "camera": {"shot": ("low", "high")[len(plans) - 1], "on": "gus"}, "cast": [{"who": "gus", "does": "swat", "mood": "angry", "spot": "left"}]}]})
    monkeypatch.setattr(claude, "RUNNER", fake)
    return looks, plans


def _camera(vid):
    return [x for s in db.video(vid)["script"]["scenes"] for x in s["shots"]][1]["camera"]["shot"]


def test_new_pictures_get_a_second_look_and_one_more_try(tmp_path, monkeypatch, studio_box):
    options.save({"preview_again": 1})                             # off since 2026-12-28; it still works when switched on
    vid, drawn = _directed_video(monkeypatch), _test_pictures(monkeypatch)
    looks, plans = _picky(monkeypatch, [[{"shot": 2, "what": "nobody swings"}], [{"shot": 2, "what": "his face is hidden"}, {"shot": 1, "what": "not asked"}]])
    words = write.spoken(db.video(vid)["script"])
    new, seen = _checked(vid, tmp_path, twice=True), None
    seen = db.video(vid)["meta"]["preview"]
    assert len(looks) == 2 and len(plans) == 2 and "his face is hidden" in plans[1] and "nobody swings" in plans[1] and "not asked" not in plans[1]
    assert '"shot": 2' in looks[1] and '"shot": 1,' not in looks[1], "only the new pictures"
    assert drawn.count(2) == 2 and drawn.count(1) == 1, "the others aren't drawn again"
    assert _camera(vid) == "high" and new == db.video(vid)["script"] and write.spoken(new) == words
    assert seen["still"] == {"2": "his face is hidden"} and seen["changed_again"] and "recheck" not in seen
    assert _checked(vid, tmp_path, twice=True) is None and len(looks) == 2


def test_good_new_pictures_cost_one_more_look_and_a_stop_in_between_goes_on_there(tmp_path, monkeypatch, studio_box):
    from builder import options
    options.save({"preview_again": 1})
    vid = _directed_video(monkeypatch)
    _test_pictures(monkeypatch)
    looks, plans = _picky(monkeypatch, [[{"shot": 2, "what": "nobody swings"}], []])
    first = _checked(vid, tmp_path)                                              # no second look without the shots to look at
    assert first and len(looks) == 1 and db.video(vid)["meta"]["preview"]["still"] is None
    db.merge_meta(vid, preview={"wrong": {"2": "nobody swings"}, "changed": True, "recheck": [2]})       # as if Jarvis stopped right after the new plan
    assert _checked(vid, tmp_path, twice=True) is None and len(looks) == 2 and len(plans) == 1 and _camera(vid) == "low"
    options.save({"preview_again": 0})
    db.merge_meta(vid, preview={"wrong": {"2": "nobody swings"}, "changed": True, "recheck": [2]})
    assert _checked(vid, tmp_path, twice=True) is None and len(looks) == 2


def test_what_was_missing_is_learned_before_the_new_plan(tmp_path, monkeypatch, studio_box):
    from builder import artist
    vid, asked = _directed_video(monkeypatch), []
    _test_pictures(monkeypatch)
    tub = {"shot": 2, "kind": "thing", "name": "hot tub", "look": "a white tub"}
    _, plans = _picky(monkeypatch, [[{"shot": 2, "what": "no hot tub"}]], [tub, {"shot": 9, "kind": "thing", "name": "garage", "look": "a garage"}])

    def learn(ids, beat=None, keep=0, video_id=None):
        asked.append(([db.one("SELECT name FROM drawings WHERE id=?", i)["name"] for i in ids], keep))
        return ["hot tub"]
    monkeypatch.setattr(artist, "learn", learn)
    assert _checked(vid, tmp_path) and asked == [(["hot tub", "garage"], 4)], "parts of a room can be learned as things of their own"
    assert 'It can be drawn now: use the thing \\"hot tub\\"' in plans[0] and db.video(vid)["meta"]["preview"]["learned"] == ["hot tub"]


def test_a_video_is_drawn_without_the_picture_check_when_it_cannot_run(tmp_path, monkeypatch, studio_box):
    from builder import ask, blender, options, preview
    vid, drawn = _directed_video(monkeypatch), _test_pictures(monkeypatch)
    options.save({"claude_per_day": 2})                                          # the check of the finished video comes first
    assert _checked(vid, tmp_path) is None and drawn == [] and "skipped" in db.video(vid)["meta"]["preview"]
    options.save({"claude_per_day": 15})
    assert ask.room(preview.CALLS)[0]

    def broken(*a, **k):
        raise blender.BlenderError("no")
    monkeypatch.setattr(blender, "peek", broken)
    db.merge_meta(vid, preview=None)
    assert _checked(vid, tmp_path) is None and "BlenderError" in db.video(vid)["meta"]["preview"]["skipped"]
    db.merge_meta(vid, preview=None)
    options.save({"preview": 0})
    assert _checked(vid, tmp_path) is None and not db.video(vid)["meta"]["preview"]


def test_stopping_the_video_stops_the_picture_check(tmp_path, monkeypatch, studio_box):
    from builder import preview
    vid = _directed_video(monkeypatch)
    _test_pictures(monkeypatch)

    def stop(note):
        raise jobs.Interrupted("you stopped it")
    s = db.video(vid)["script"]
    shots = [dict(x, place=c["place"], night=False, seconds=1.5) for c in s["scenes"] for x in c["shots"]]
    with pytest.raises(jobs.Interrupted):
        preview.check(vid, s, shots, tmp_path, stop)
    assert not db.video(vid)["meta"].get("preview")


def test_a_shot_that_changes_halfway_is_looked_at_twice():
    from builder import preview
    x = {"seconds": 2.0, "camera": {"move": "push"}, "cast": [{"next": {"does": "gasp"}, "next_at": 1.0}]}
    a, b = preview.moments(x)
    assert a < .5 < b < 1 and len(preview.moments(dict(x, cast=[{"next": None}]))) == 1


def test_new_pictures_keep_the_damage_later_shots_count_on(monkeypatch):
    fire = {"kind": "fire", "spot": "left"}
    s = _acted_script(dict(_beat("You burn it"), things=[fire]), _beat("and leave."))
    asked = []
    monkeypatch.setattr(claude, "RUNNER", lambda prompt, *a: asked.append(prompt) or json.dumps({"shots": []}))
    assert write.reshoot(s, {1: "x"}) is None and write.reshoot(s, {2: "x"}) is None
    assert '"stays_for_later": ["fire"]' in asked[0] and '"stays_for_later": [' not in asked[1]


def test_new_pictures_never_touch_the_words(monkeypatch):
    s = _acted_script(dict(_beat("You kick it", feel="angry"), pause="short"), _beat("and leave.", feel="sad"))
    ans = {"shots": [{"shot": 1, "say": "Something else", "feel": "calm", "camera": {"shot": "low", "on": "gus"}, "cast": [{"who": "gus", "does": "kick", "mood": "angry", "spot": "left"}]}, {"shot": 9}]}
    monkeypatch.setattr(claude, "RUNNER", lambda *a: json.dumps(ans))
    new = write.reshoot(s, {1: "he stands there"})
    x = new["scenes"][0]["shots"][0]
    assert (x["say"], x["feel"], x["pause"], x["camera"]["shot"], x["cast"][0]["does"]) == ("You kick it", "angry", "short", "low", "kick")
    assert write.spoken(new) == write.spoken(s) and s["scenes"][0]["shots"][0]["cast"][0]["does"] == "stand"


def test_a_shot_that_shows_something_else_is_broken(monkeypatch, studio_box):
    vid = _made(monkeypatch, {"score": 8, "problems": [], "relevance": [{"shot": 1, "fits": 2}, "x"], "variety": 7})
    _run_until_idle()
    look = db.video(vid)["meta"]["look"]
    assert [p["shot"] for p in look["problems"] if p["level"] == "major"] == [1] and look["fits"] < 8


def test_the_teller_swears_the_way_connor_asked_and_a_rewrite_is_told_when_it_does_not(monkeypatch):
    _, vid = _project()
    asked = _answers(monkeypatch, [GOOD, dict(FINE, scores=dict.fromkeys(write.SCORES, 5), fixes=["x"]), GOOD, FINE])
    write.write(vid)
    assert len(asked) == 4 and all("five or six of the ten" in a for a in asked)      # the checker knows it too
    assert 'says "fucking" 0 times' in asked[2] and "0 times" not in asked[1]


def test_two_who_fall_in_one_place_lie_on_top_of_each_other_and_are_seen_from_above():
    fell = {"say": "and he flattens you", "camera": {"shot": "low", "on": "gus"}, "cast": [
        {"who": "boss", "does": "fall", "mood": "shocked", "spot": "middle"}, {"who": "gus", "does": "fall", "mood": "scream", "spot": "middle"}]}
    a, b = stage.carry(_acted_script(fell, dict(fell, say="and you can't move"))["scenes"])[0]["shots"]
    o = stage.order(a, "office", False, 2, "x")
    him = {c["who"]: c for c in o["cast"]}
    assert him["gus"]["lift"] == 0 < him["boss"]["lift"] and o["camera"]["shot"] == "down" and not him["gus"]["down"]
    assert all(c["down"] for c in stage.order(b, "office", False, 2, "x")["cast"])          # nobody falls twice


def test_a_sign_on_the_wall_and_a_phone_on_the_road_can_be_seen():
    one = lambda kind, spot, place, text="": stage.order(dict(stage.tidy({"camera": {"shot": "thing", "on": spot}, "things": [{"kind": kind, "spot": spot, "text": text, "size": 2}]}, place), lamp=""), place, False, 1, "x")      # noqa: E731
    o = one("sign", "wall", "living_room", "0:00")
    assert o["camera"]["on"][2] == 1.5 and o["props"][0]["at"][1] < o["camera"]["on"][1] + .1 < 1.7 and o["props"][0]["size"] < 1.3
    assert one("phone", "front", "street")["props"][0]["size"] >= 1.7


def test_hiding_in_bed_is_in_the_bed_with_open_eyes():
    s = _acted_script(dict(_beat("You hide in bed", "duck down", feel="panic"), things=[{"kind": "bed", "spot": "middle"}]), place="living_room")
    c = stage.order(s["scenes"][0]["shots"][0], "living_room", True, 2, "x")["cast"][0]
    assert c["does"] == "sleep" and c["bed"] and c["awake"]


def test_a_face_shot_shows_only_that_face_and_a_smile_smiles():
    from builder import acting
    s = _acted_script({"say": "Your boss is quiet,", "feel": "suspense", "camera": {"shot": "medium", "on": "boss"}, "cast": [{"who": "boss", "does": "hips", "mood": "neutral", "spot": "right"}]},
                      {"say": "and very slowly, he smiles.", "feel": "suspense", "camera": {"shot": "face", "on": "boss"}, "cast": [
                          {"who": "boss", "does": "nod", "mood": "neutral", "spot": "right"}, {"who": "gus", "does": "stand", "mood": "scared", "spot": "middle", "holds": "megaphone"}]})
    x = acting.mended(s)["scenes"][0]["shots"][1]
    assert x["cast"][0]["becomes"] == "smug" and x["cast"][1]["becomes"] != "smug"
    assert [c["who"] for c in stage.order(x, "office", False, 2, "x")["cast"]] == ["boss"]


def test_the_teller_leans_on_one_word_a_sentence():
    from builder import feel
    s = _acted_script(dict(_beat("You open the door,"), stress="door"), dict(_beat("and the cat is gone."), stress="gone"), dict(_beat("Not good."), stress="good"))
    assert [m for m in feel.marks(s) if m[1] == "stress"] == [(8, "stress", 2.5), (10, "stress", 2.5)]


def test_looking_at_somebody_who_is_not_there_breaks_nothing():
    x = _acted_script(_beat("You wait", looks="wife"))["scenes"][0]["shots"][0]
    x["camera"].update(move="pan", to="mailman")
    x["cast"][0]["looks"] = "wife"
    o = stage.order(x, "office", False, 2, "x")
    assert o["camera"]["move"] == "push" and o["camera"]["to"] is None


def test_somebody_who_stops_screaming_does_not_scream():
    from builder import acting
    assert not acting.told("And your boss stops screaming,") and acting.told("And your boss is screaming,")


def test_a_smaller_heap_never_buries_the_camera_first():
    heap = lambda size: dict(_beat("You stand there"), things=[{"kind": "papers", "spot": "middle", "size": size}])      # noqa: E731
    a, b = stage.carry(_acted_script(heap(3), heap(1.5))["scenes"])[0]["shots"]
    assert b["things"][0]["before"] == 1.5 and stage.carry(_acted_script(heap(1), heap(2))["scenes"])[0]["shots"][1]["things"][0]["before"] == 1


# ------------------------------------------------------------------------------------------ natural narration
TROUBLE = [{"what": f"step {i}", "trouble": n} for i, n in enumerate((2, 4, 6, 8, 9, 3))]


def test_a_story_whose_trouble_stands_still_goes_back_and_a_climbing_one_passes(monkeypatch):
    assert write.climbs(TROUBLE) is None and write.climbs(None) is None and write.climbs([{"what": "x"}] * 6) is None
    assert write.climbs([dict(x, trouble=n) for x, n in zip(TROUBLE, (3, 5, 2, 8, 10, 1))]) is None, "one false victory is fine"
    assert "stands still at: step 1; step 2; step 3" in write.climbs([dict(x, trouble=n) for x, n in zip(TROUBLE, (6, 6, 5, 6, 9, 1))])
    assert "hardly grows" in write.climbs([dict(x, trouble=n) for x, n in zip(TROUBLE, (3, 3.5, 4, 4.5, 5, 1))])
    _, vid = _project()
    flat = dict(FINE, steps=[dict(x, trouble=4) for x in TROUBLE])
    asked = _answers(monkeypatch, [GOOD, flat, GOOD, dict(FINE, steps=TROUBLE)])
    write.write(vid)
    assert len(asked) == 4 and "stands still" in asked[2] and all(write.FORMULA in a for a in asked)


def test_a_passed_story_is_polished_and_an_earlier_failed_one_never_comes_back(monkeypatch):
    # 2026-12-25: a draft with 7.6 failed because its trouble stood still, the rewrite passed with 7.2, and the polish then worked on the failed one again.
    _, vid = _project()
    flat = dict(FINE, scores=dict.fromkeys(write.SCORES, 9), steps=[dict(x, trouble=4) for x in TROUBLE])
    tidy = dict(FINE, scores=dict.fromkeys(write.SCORES, 7.5), steps=TROUBLE, gaps=["who's that?", "why?", "where?"])
    second = dict(GOOD, title="The second one")
    asked = _answers(monkeypatch, [GOOD, flat, second, tidy, second, dict(FINE, steps=TROUBLE)])
    write.write(vid)
    assert len(asked) == 6 and "The second one" in asked[4] and "gets lost here" in asked[4] and "stands still" not in asked[4]


def test_glued_shouted_and_breathless_stories_are_noticed():
    glue = "So you run to the old store today. And the man is not there at all. " * 5
    assert "start with" in write.habits(glue)[0]
    assert "that much breath" in write.habits("You walk " + "and walk " * 30 + "home.")[0]
    assert write.habits("The store is closed today, which figures. You bang on the door anyway, and a light goes on upstairs.") == []


def test_phrases_from_the_last_stories_are_worn_out(monkeypatch):
    pid, vid = _project()
    for i in range(4):
        db.insert("videos", project_id=pid, key=f"o{i}", state="ready", script=write.tidy(_script(f"Number {i} is fine, that's totally fine. Oh no. Oh no, no, no, story {i}.")))
    old = write.worn(pid, vid)
    assert "oh no no" in old and "thats totally fine" in old and not any("number" in g for g in old)
    assert write.habits("Oh no. Oh no, no, no, a cat.", old) == [], "once is fine"
    assert "leans on" in write.habits("Oh no, no, no, a cat. That's totally fine by me. A dog comes in. Oh no, no, no, a dog.", old)[0]
    asked = _answers(monkeypatch, [GOOD, FINE])
    write.write(vid)
    assert "WORN OUT" in asked[0] and "WORN OUT" not in asked[1]


def test_the_take_that_fits_its_neighbours_wins():
    from builder import delivery
    take = lambda hz, **k: dict({"faults": [], "bad": 0.0, "pace": 3.3, "pitch": 3.0, "hz": hz, "end": -2}, **k)      # noqa: E731
    lines = [{"text": "One two three four five six.", "pitch": 0, "tempo": 1, "feel": "calm"}] * 3
    assert delivery.choose([[take(150), take(290)], [take(300), take(155)], [take(150, bad=2.0), take(160)]], lines) == [0, 1, 1]
    assert delivery.choose([[take(150, end=9), take(150)]], lines[:1]) == [1], "a plain sentence doesn't end on a squeal"
    assert delivery.tempo(take(150, pace=9), lines[0]) == delivery.STRETCH[0] and delivery.tempo(take(150, pace=1), lines[0]) == delivery.STRETCH[1]


def test_silences_nobody_would_leave_are_taken_out_and_no_sound_is_lost():
    from builder import delivery
    rate, tone = 24000, lambda n: (np.sin(np.arange(int(24000 * n)) / 12) * .4).astype(np.float32)
    wav = np.concatenate([tone(.5), np.zeros(int(.5 * rate), np.float32), tone(.5)])
    out, moved, n = delivery.tighten(wav, [[0, .5, "one"], [1.0, 1.5, "two"]], {1: .1}, rate)
    assert n == 1 and len(out) / rate == pytest.approx(1.1, abs=.03) and moved[1][0] == pytest.approx(.6, abs=.03)
    assert np.abs(out).sum() == pytest.approx(np.abs(wav).sum(), rel=.01)
    out, moved, n = delivery.tighten(tone(1.5), [[0, .5, "one"], [1.0, 1.5, "two"]], {1: .1}, rate)
    assert n == 0 and len(out) == len(tone(1.5))


def test_a_long_sentence_that_turns_is_spoken_in_two_parts_and_pauses_follow_the_story():
    from builder import feel
    s = _acted_script(dict(_beat("You walk into the kitchen for one small glass of cold water,", feel="calm")),
                      dict(_beat("and the whole floor is gone and you can see the neighbors.", feel="panic")), dict(_beat("They wave at you.", feel="funny")), panic=4)
    lines = feel.voice_lines(s)
    assert [r["feel"] for r in lines] == ["calm", "panic", "funny"] and " ".join(r["text"] for r in lines) == write.spoken(s)
    assert lines[1]["pause"] < .15 < lines[2]["pause"], "no gap at a comma, and a moment to land after the shock"
    assert lines[1]["tempo"] > lines[2]["tempo"] and 12 in feel.commas(s) and feel.commas(s)[12] < .2
    assert set(feel.FEELS) >= {"curious", "worried", "relief"} and all(feel.FEELING[0] <= r["exaggeration"] <= feel.FEELING[1] for r in lines)


def test_the_report_hears_jumps_and_machine_pauses():
    from builder import delivery
    rows = [{"faults": [], "bad": 0, "pace": 3, "pitch": 3.0, "hz": hz, "end": 0} for hz in (100, 260, 100, 260, 100, 260, 100)]
    lines = [{"feel": f, "text": "x"} for f in ("panic", "calm") * 3 + ("panic",)]
    words = [[i, i + .6, "end."] for i in range(8)]
    notes = " ".join(delivery.report(rows, lines, words)["notes"])
    assert "somebody else took over" in notes and "same length" in notes and "any wilder" in notes


def test_a_stray_noise_after_the_last_word_is_cut_and_a_real_word_is_not(tmp_path, monkeypatch):
    from builder import delivery, make
    from clipper import media
    from studio import voicecheck
    rate, tone = 24000, lambda n: (np.sin(np.arange(int(24000 * n)) / 12) * .4).astype(np.float32)
    line = np.concatenate([tone(1.0), np.zeros(int(.2 * rate), np.float32), tone(.2)])
    assert delivery.without_tail(tone(1.0), rate) is None and len(delivery.without_tail(line, rate)) / rate == pytest.approx(1.05, abs=.03)
    monkeypatch.setattr(voicecheck, "on", lambda: True)

    def hear(path):                                             # line 1 is whole without its last sound, line 2 then misses "stop"
        starts = [0, 2.1, 4.2, 5.95]
        said = ["you run home", "please do stop", "you run home", "please do"]
        assert len(media.read_wav(path)[0]) / rate == pytest.approx(7.7, abs=.1)
        return [{"w": w, "s": a + .2 * k, "e": a + .2 * k + .1, "p": .9} for a, t in zip(starts, said) for k, w in enumerate(t.split())]
    monkeypatch.setattr(voicecheck, "HEAR", hear)
    one, two = make._listened([(line, rate)] * 2, ["you run home", "please do stop"], tmp_path)
    assert one[3] == 1 and len(one[0]) < len(line) and two[3] == 0 and len(two[0]) == len(line) and two[2] == 0
    assert not (tmp_path / "listen.wav").exists()
    monkeypatch.setattr(voicecheck, "HEAR", lambda path: [{"w": w, "s": a + .1 * k, "e": a + .1 * k + .05} for a in (.4, 2.1) for k, w in enumerate("you run home".split())])
    lead = make._listened([(line[::-1], rate)], ["you run home"], tmp_path)[0]
    assert lead[3] == 1 and np.allclose(lead[0], line[::-1][-len(lead[0]):]), "a noise before the first word goes too"
    monkeypatch.setattr(voicecheck, "HEAR", lambda path: [{"w": "you", "s": 0, "e": .1, "p": .2}])
    assert make._listened([(tone(1.0), rate)], ["you run home"], tmp_path)[0][2] > make.UNSURE


def test_the_sound_is_converted_without_a_buzz_and_lines_never_click():
    from builder import delivery
    x = (np.sin(np.arange(24000) * 2 * np.pi * 5000 / 24000) * .5).astype(np.float32)
    y = delivery.resample(x, 24000, 48000)
    f = np.abs(np.fft.rfft(y))
    assert len(y) == 48000 and f[12500:].max() < .001 * f.max() and np.abs(y).max() == pytest.approx(.5, abs=.02)
    z = delivery.soften(np.ones(48000, np.float32), 48000)
    assert z[0] == 0 and z[-1] == 0 and z[24000] == 1


def test_half_a_sentence_of_a_few_words_stays_with_its_other_half():
    from builder import feel
    s = write.tidy({"title": "T", "scenes": [{"place": "office", "panic": 2, "shots": [_beat("So you run home")]},
                                             {"place": "bedroom", "panic": 4, "shots": [_beat("and hide in bed until the alarm rings.", feel="panic")]}]})
    assert [r["text"] for r in feel.voice_lines(s)] == ["So you run home and hide in bed until the alarm rings."]


# ------------------------------------------------------------------------------------------ the house with a ladder and a roof
def _up(*cast, shot="medium", on=None, things=(), place="rooftop"):
    from builder import stage
    x = stage.tidy({"cast": [dict({"mood": "scared"}, **c) for c in cast], "things": list(things), "camera": {"shot": shot, "on": on}}, place)
    return stage.order(stage.carry([{"place": place, "shots": [x]}])[0]["shots"][0], place, False, 2.0, "x")


def test_climbing_and_hanging_happen_where_theres_a_ladder_and_a_roof():
    o = _up({"who": "gus", "does": "hang", "spot": "middle"}, on="gus")
    assert o["cast"][0]["on"] == "edge" and o["cast"][0]["z"] < -1.5 and o["camera"]["level"] == o["cast"][0]["z"]
    o = _up({"who": "mailman", "does": "climb"}, on="mailman")
    assert o["cast"][0]["on"] == "ladder" and o["cast"][0]["turn"] > 30
    o = _up({"who": "gus", "does": "hang"}, {"who": "boss", "does": "climb", "spot": "left"}, place="office")
    assert [c["does"] for c in o["cast"]] == ["panic", "reach"] and not any("on" in c or "z" in c for c in o["cast"]) and o["camera"]["level"] == 0


def test_people_up_and_down_are_shown_with_the_whole_house_and_two_on_the_ladder_are_apart():
    o = _up({"who": "gus", "does": "panic", "spot": "middle"}, {"who": "cop", "does": "climb"}, {"who": "worker", "does": "climb"}, shot="wide")
    cop, worker = o["cast"][1:]
    assert o["camera"]["shot"] == "house" and abs(cop["z"] - worker["z"]) > 1
    o = _up({"who": "gus", "does": "hang"}, {"who": "neighbor", "does": "scream", "spot": "ground"}, shot="close", on="neighbor")
    assert o["camera"]["shot"] == "close" and o["camera"]["on"] == "neighbor" and o["camera"]["level"] == -3.3
    o = _up({"who": "gus", "does": "stand", "spot": "middle"}, things=[{"kind": "flood", "spot": "middle"}, {"kind": "ladder", "spot": "left"}])
    assert not o["props"], "no flood hanging in the air, and the ladder is there already"


def test_a_name_tag_is_worn_and_a_parcel_is_carried_with_its_name_on_it():
    o = _up({"who": "mailman", "does": "carry", "spot": "ground", "holds": "parcel", "text": "JENNIFER"}, things=[{"kind": "tag", "spot": "ground", "text": "LINDA"}])
    assert o["cast"][0]["holds"] == {"parcel": "both"} and o["cast"][0]["text"] == "JENNIFER" and o["props"][0]["wear"] == "mailman"
    assert "wear" not in _up(things=[{"kind": "tag", "spot": "ground", "text": "LINDA"}])["props"][0]


# ---- real noises ----
def _noisy(say, place="living_room", sounds=(), seconds=3.0, **kw):
    x = stage.tidy({"camera": {"shot": "wide"}, "cast": [{"who": "gus"}], **kw}, place)
    return dict(x, say=say, sounds=list(sounds)), place, seconds


def _heard(*shots):
    """The noises of these shots, one word every .3 s."""
    from builder import make
    words, scenes, t = [], [], 0.0
    for x, place, secs in shots:
        ws = x["say"].split()
        words += [[round(t + i * .3, 2), round(t + i * .3 + .2, 2), w] for i, w in enumerate(ws)]
        t += secs
        scenes.append({"shots": [x], "place": place, "night": False, "sfx": "none"})
    return noises.cues(make.timeline({"scenes": scenes}, {"seconds": t, "words": words}, 15))


def test_every_noise_has_its_sound_and_its_licence():
    text = (noises.FOLDER / "LICENSES.md").read_text(encoding="utf-8")
    files = {v[0] for v in noises.NOISES.values() if v[0]}
    assert {p.stem for p in noises.FOLDER.glob("*.mp3")} == files
    assert all(f"`{f}.mp3`" in text for f in files) and "MIT License" in text
    used = {n for _, n in noises.SAID} | set(noises.FALLS.values()) | set(noises.THERE.values()) | set(noises.BEDS.values()) | {n for n, _ in (*noises.DOES.values(), *noises.STEPS.values())}
    assert used <= set(noises.NOISES) and set(noises.DOES) | set(noises.STEPS) <= set(stage.DOES)
    for n in noises.NOISES:
        x = noises.clip(n)
        assert x is not None and len(x) > 4800 and np.isfinite(x).all(), n


def test_the_writer_picks_noises_and_they_land_on_their_word():
    ans = json.loads(json.dumps(GOOD))
    ans["scenes"][0]["shots"][1]["sounds"] = [{"noise": "crickets", "word": "badly."}, {"noise": "kazoo", "word": "you"}]
    s = write.tidy(ans)
    assert s["scenes"][0]["shots"][1]["sounds"] == [{"noise": "crickets", "word": "badly."}] and s["scenes"][0]["shots"][0]["sounds"] == []
    assert "crickets" in write.SHOTS_PROMPT.format(story="", menu="", shot_words=1, fix="", feels="", gag="", learned="", new="", noises=noises.menu(), action="")
    got = _heard(_noisy("so you miss it badly.", sounds=[{"noise": "crickets", "word": "badly"}]))
    assert [(c["noise"], c["t"]) for c in got] == [("crickets", 1.2)]


def test_noises_from_the_words_and_from_the_picture():
    assert [c["noise"] for c in _heard(_noisy("and then you hear the sirens outside"))] == ["siren"]
    assert _heard(_noisy("and there was no siren at all")) == []
    knock = [{"who": "gus", "does": "knock"}]
    assert [c["noise"] for c in _heard(_noisy("you are here again", "street", cast=knock))] == ["door knock"]
    assert [c["noise"] for c in _heard(_noisy("you hit print", "office", cast=knock))] == ["punch"]
    assert [c["noise"] for c in _heard(_noisy("it slips away", cast=[{"who": "gus", "does": "drop", "holds": "glass"}]))] == ["glass break"]
    assert len([c for c in _heard(_noisy("you just run", cast=[{"who": "gus", "does": "run"}])) if c["noise"] == "footstep"]) > 5


def test_a_fire_burns_on_through_the_cut_and_noises_never_pile_up():
    fire = [{"kind": "fire", "spot": "left"}]
    got = _heard(_noisy("it burns", things=fire), _noisy("it still burns", things=fire))
    assert [(c["noise"], c["t"], c["for"]) for c in got] == [("fire", 0.0, 6.0)]
    got = _heard(*[_noisy("the dog barks and the sirens honk", seconds=2.2, things=[{"kind": "dog", "spot": "left"}, {"kind": "clock", "spot": "right"}]) for _ in range(6)])
    for n in {c["noise"] for c in got}:
        ts = [c["t"] for c in got if c["noise"] == n]
        assert all(b - a >= noises.AGAIN for a, b in zip(ts, ts[1:]))
    ts = [c["t"] for c in got]
    assert all(b - a >= noises.CROWDED for a, b in zip(ts, ts[1:]))


def test_noises_stay_under_the_narration_and_a_missing_file_is_only_silence(monkeypatch):
    t = np.arange(noises.RATE * 4) / noises.RATE
    voice = (.2 * np.sin(2 * np.pi * 180 * t) * (t < 3)).astype(np.float32)
    rms = lambda x: 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)      # noqa: E731
    for n, (_, kind, secs) in noises.NOISES.items():
        x = noises.track([{"t": .5, "noise": n, "for": min(secs, 2.0)}], voice)
        a, b = int(.5 * noises.RATE), int(.6 * noises.RATE)
        assert len(x) == len(voice) and x.any(), n
        assert rms(x[a:b]) < rms(voice[a:b]) - 6, n
    noises.clip.cache_clear()
    monkeypatch.setattr(noises, "FOLDER", Path("nowhere"))
    assert not noises.track([{"t": .5, "noise": "siren", "for": 2.0}], voice).any()
    noises.clip.cache_clear()


def test_nothing_floats_over_a_mouth_and_a_megaphone_leaves_the_face_free():
    o = _order("office", camera={"shot": "close", "on": "gus"}, cast=[{"who": "gus", "does": "panic"}], things=[{"kind": "phone", "spot": "air", "size": .5}])
    phone, gus = o["props"][0], o["cast"][0]
    assert abs(phone["at"][0] - gus["at"][0]) > .2 and phone["at"][2] > 1.6
    o = _order("office", camera={"shot": "thing", "on": "air"}, things=[{"kind": "phone", "spot": "air", "size": .5}])
    assert o["props"][0]["at"][2] == 1.35                                        # a close look at the thing itself stays as it was
    gus = _order("office", camera={"shot": "medium", "on": "gus"}, cast=[{"who": "gus", "does": "scream", "holds": "megaphone"}])["cast"][0]
    assert gus["does"] == "announce" and abs(gus["turn"]) > 45
    gus = _order("office", camera={"shot": "medium", "on": "gus"}, cast=[{"who": "gus", "does": "cry", "holds": "megaphone"}])["cast"][0]
    assert gus["does"] == "cry" and abs(gus["turn"]) < 45
