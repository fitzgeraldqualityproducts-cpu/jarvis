"""The ten picks of 2026-12-30: the scoreboard, small stories, captions off the action, a close look for what no repair mends, things that carry on, the pass rule, and fewer voice takes."""
import json

import pytest

from builder import carryon, closeup, compose, db, delivery, exam, export, options, simple, stage, verdict, words


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    yield
    db.reset_connections()


def person(who, **kw):
    return {"who": who, "spot": "middle", **kw}


def row(case, shot, wrong=(), glitch=(), big=False, asks=True):
    return {"case": case, "shot": shot, "say": "x", "asks": asks, "big": big, "performed": list(wrong), "clean": list(glitch)}


# ---- the scoreboard
def test_every_whole_exam_is_a_line_on_the_scoreboard(tmp_path):
    rows = [row("a", 1), row("a", 2, ["no pour"]), row("a", 3, glitch=["cut off"])]
    out = {"rows": rows, "counts": exam.counts(rows), "looked": True, "fresh": False}
    assert exam.keep(tmp_path, out, "2026-12-30T10:00")["counts"]["both"] == [1, 3]
    assert exam.keep(tmp_path, dict(out, looked=False)) is None                     # nobody looked: nothing to hold against the others
    assert exam.keep(tmp_path, dict(out, only=["33"])) is None                      # some cartoons only
    better = [row("a", 1), row("a", 2), row("a", 3)]
    exam.keep(tmp_path, {"rows": better, "counts": exam.counts(better), "looked": True, "wobble": {"flipped": 1, "shots": 3}}, "2026-12-31T10:00")
    (tmp_path / "history.jsonl").open("a").write("{cut short")
    got = exam.history(tmp_path)
    assert [r["counts"]["both"][0] for r in got] == [1, 3]
    text = exam.board(got)
    assert "+2 shots with nothing wrong" in text and "that's a real step" in text and "1 of 3" in text
    assert "No exam has been kept yet" in exam.board([])


def test_a_step_no_bigger_than_the_looks_wobble_proves_nothing():
    a = {"when": "2026-12-30T10:00", "commit": "abc", "counts": {"shots": 10, "performed": [5, 8], "clean": [6, 10], "big": [1, 3], "both": [4, 10]}, "wobble": {"flipped": 3, "shots": 10}}
    b = dict(a, when="2026-12-31T10:00", counts=dict(a["counts"], both=[6, 10]))
    b.pop("wobble")
    assert "within its wobble" in exam.board([a, b])
    assert exam.flips([row("a", 1), row("a", 2, ["x"]), row("a", 3)], [row("a", 1, ["y"]), row("a", 2, ["x"]), row("a", 3)]) == {"flipped": 1, "shots": 3, "which": [["a", 1, "nothing wrong", "y"]]}


# ---- small stories
def test_a_story_has_gus_and_two_others_at_most():
    crowded = "You tip the pizza guy by accident, so the mailman holds out his hand, your neighbor brings a bucket, and a builder carries you home to your wife."
    assert simple.people(crowded) == ["mailman", "neighbor", "worker", "wife"]
    assert "at most 2" in simple.story_problems(crowded)[0]
    assert simple.story_problems("You nod at your neighbor, and the cop writes you a ticket.") == []
    assert simple.crowded({"joke": "the boss, the cop and the mailman all want a hug", "steps": [], "ending": ""}) and not simple.crowded({"joke": "the boss wants a hug", "steps": ["the boss follows you"]})
    options.save({"simple": 0})
    assert simple.story_problems(crowded) == [] and simple.shot_words(6) == 6 and simple.plan_note() == ""
    options.save({"simple": 1})
    assert simple.shot_words(6) == 8 and "at most 2 other people" in simple.plan_note()


def test_a_shot_never_stands_on_a_movement_that_reads_badly_alone():
    shot = lambda *cast, **more: {"say": "x", "cast": list(cast), "things": [], **more}      # noqa: E731
    script = {"scenes": [{"place": "street", "shots": [shot(person("gus", does="stomp")), shot(person("gus", does="wave")), shot(person("gus", does="kick"), action=[{"who": "gus", "do": "kick", "to": "door"}]),
                                                       shot(person("gus", does="stand", next={"does": "flex"}))]}]}
    got = simple.shot_problems(script)
    assert len(got) == 2 and got[0].startswith('shot 1: "stomp"') and got[1].startswith('shot 4: "flex"')
    many = {"scenes": [{"place": "street", "shots": [shot(*[person(w) for w in ("gus", "boss", "cop", "wife")])]}]}
    assert "4 different people" in simple.shot_problems(many)[0]


# ---- captions off the action
def test_a_caption_leaves_its_line_only_for_what_the_shot_is_about():
    assert words.line(None) == words.HOME and words.line({"faces": [(.2, .38)], "things": []}) == words.HOME
    assert words.line({"faces": [(.2, .38)], "things": [(.58, .66)]}) == .735             # the key in her hand: the words go lower
    assert words.line({"faces": [(.2, .38)], "things": [(.58, .8)]}) == .5                # a pizza box down to the hips: higher
    assert words.line({"faces": [(.42, .58)], "things": [(.58, .8)]}) == words.HOME       # never onto a face
    assert words.line({"faces": [], "things": [(.3, .31), (.675, .75)]}) == words.HOME     # a corner isn't worth wandering words


def test_what_a_shot_is_about_comes_from_the_rehearsal():
    shot = {"cast": [person("neighbor", holds="house key")], "things": [{"kind": "sign", "text": "YOU OWE $18", "spot": "left"}], "must": {"things": ["pizza"]}}
    seen = {"neighbor": {"in": 1, "rows": [.2, .4]}, "gus": {"in": .1, "rows": [.3, .5]},
            "": {"held neighbor house key": {"in": 1, "rows": [.6, .64]}, "thing sign": {"in": 1, "rows": [.5, .7]}, "thing couch": {"in": 1, "rows": [.4, .95]}, "thing lamp": {"in": 1, "rows": [.1, .3]}, "thing pizza": {"in": .1, "rows": [.6, .7]}}}
    got = words.matter(shot, seen, [{"row": .61}, {"row": .7, "end": True}])
    assert got["faces"] == [(.2, .4)] and sorted(got["things"]) == [(.5, .7), (.6, .64), (.61, .61)]


def test_the_video_puts_each_phrase_on_its_shots_line_and_the_check_looks_there():
    shots = [{"seconds": 2.0}, {"seconds": 1.5, "caption_y": .735}, {"seconds": 2.0}]
    assert [compose.line_at(shots, t) for t in (0, 1.99, 2.0, 3.4, 3.5, 99)] == [compose.CAPTION_Y, compose.CAPTION_Y, .735, .735, compose.CAPTION_Y, compose.CAPTION_Y]
    assert export.strip_of(shots)[0] == export.STRIP[0] and export.strip_of(shots)[1] > .8 and export.strip_of([{"seconds": 1}]) == export.STRIP
    assert words.of({"caption_y": .735}) == .735 and words.of({"caption_y": .9}) == words.HOME and words.of({}) == words.HOME
    options.save({"caption_moves": 0})
    assert words.of({"caption_y": .735}) == words.HOME


# ---- a close look
def tidy(x, place="street", **more):
    return dict(stage.tidy(x, place), say="x", **more)


def test_a_close_look_is_the_note_or_the_face_of_whoever_it_happens_to():
    sign = tidy({"cast": [person("gus"), person("mailman", spot="right")], "things": [{"kind": "sign", "spot": "left", "text": "YOU OWE $18"}], "camera": {"shot": "wide", "on": "gus"}})
    near = closeup.plan(sign)
    assert near["camera"]["shot"] == "thing" and near["camera"]["on"] == "left" and {c["who"] for c in near["cast"]} == {"gus", "mailman"}
    assert closeup.plan(near) is not None and closeup.plan(near)["camera"]["shot"] == "close"      # it is a close look at the sign already: then a face
    pour = tidy({"cast": [person("neighbor", spot="left", holds="bucket"), person("gus")], "action": [{"who": "neighbor", "do": "pour", "what": "bucket", "to": "gus"}], "camera": {"shot": "wide", "on": "neighbor"}})
    near = closeup.plan(pour)
    assert near["camera"] == {"shot": "close", "move": "push", "on": "gus", "from": "front"} and not near["action"] and all(c["does"] in closeup.CALM for c in near["cast"])
    assert closeup.plan(near) is None and closeup.plan({"cast": [], "things": [], "say": "x"}) is None


def test_broken_shots_without_a_better_plan_get_a_close_look():
    pour = tidy({"cast": [person("neighbor", spot="left", holds="bucket"), person("gus")], "action": [{"who": "neighbor", "do": "pour", "what": "bucket", "to": "gus"}], "camera": {"shot": "wide", "on": "neighbor"}})
    script = {"scenes": [{"place": "street", "night": False, "shots": [pour, json.loads(json.dumps(pour)), json.loads(json.dumps(pour)), tidy({"cast": [person("gus")], "camera": {"shot": "close", "on": "gus"}})]}]}
    wrong, why, cause = {1: "the bucket never tips"}, {1: "the bucket never tips"}, {1: "acting"}
    problems = [{"shot": 2, "level": "major", "what": "she never pours", "fault": "acting"}, {"shot": 3, "level": "major", "what": "the street should be a kitchen", "fault": "place"},
                {"shot": 4, "level": "major", "what": "he never gasps", "fault": "acting"}]
    new, refused, near = closeup.instead(script, None, wrong, why, cause, {1: "it's the same picture again"}, [2, 3, 4], problems)
    assert near == [1, 2] and refused == {} and cause[2] == "acting" and 3 not in wrong and 4 not in wrong      # a wrong place isn't mended from nearer, and a close-up has nothing nearer
    assert new["scenes"][0]["shots"][0]["camera"]["shot"] == "close" and script["scenes"][0]["shots"][0]["camera"]["shot"] == "wide"
    again = closeup.instead(script, None, {1: "x"}, {1: "x"}, {1: "acting"}, {1: "same"}, [], [], {1: [new["scenes"][0]["shots"][0]]})
    assert again[2] == [] and again[1] == {1: "same"}                                # tried already
    options.save({"closeup": 0})
    assert closeup.instead(script, None, {1: "x"}, {1: "x"}, {1: "acting"}, {1: "same"}, [2], problems)[2] == []


# ---- things carry on
def carried(place, *rows):
    return stage.carry([{"place": place, "night": False, "shots": [dict(stage.tidy(x, place), say=say) for say, x in rows]}])[0]["shots"]


def test_a_letter_that_leaves_a_hand_is_put_away_and_not_laid_on_the_lawn():
    rows = (("the mailman hands you a letter", {"cast": [person("mailman", spot="left", holds="paper"), person("gus")], "action": [{"who": "mailman", "do": "give", "what": "paper", "to": "gus"}]}),
            ("and holds out his hand", {"cast": [person("mailman", spot="left"), person("gus", holds="paper")]}),
            ("so you pay him", {"cast": [person("gus", holds="money"), person("mailman", spot="left")]}), ("and he leaves", {"cast": [person("gus")]}))
    after = carried("street", *rows)
    assert [t["held"] for t in after[1].get("world") or [] if t["kind"] == "paper"] == ["gus"]
    assert not [t for t in after[3].get("world") or [] if t["kind"] == "paper"]      # cartoon 67: it lay on the grass for the rest of the story
    options.save({"carry_check": 0})
    assert [t["spot"] for t in carried("street", *rows)[3].get("world") or [] if t["kind"] == "paper"] == ["floor"]


def test_displaced_things_and_what_the_plan_is_told():
    world = {"paper": {"kind": "paper", "held": "gus", "state": "whole"}, "bucket": {"kind": "bucket", "held": "gus", "state": "whole"}}
    shot = {"say": "so you pay him"}
    carryon.displaced(world, world["paper"], shot, "gus")
    assert "paper" not in world and "slips" not in shot
    carryon.displaced(world, world["bucket"], shot, "gus")
    assert world["bucket"]["spot"] == "floor" and "no hand left for the bucket" in shot["slips"][0]
    told = {"say": "you drop the bucket on the ground"}
    world["bucket"].update(held="gus", spot=None)
    carryon.displaced(world, world["bucket"], told, "gus")
    assert "slips" not in told and carryon.small("house key") and not carryon.small("pizza")


def test_somebody_who_jumps_across_the_place_is_told_to_the_planner():
    shot = lambda spot, does="stand": {"say": "and he looks at you", "cast": [person("gus", spot=spot, does=does)], "things": []}      # noqa: E731
    spots = stage.places()["street"]["spots"]
    left, right = min(spots, key=lambda k: spots[k][0]), max(spots, key=lambda k: spots[k][0])
    script = lambda *s: {"scenes": [{"place": "street", "night": False, "shots": [dict(stage.tidy(x, "street"), say=x["say"]) for x in s]}]}      # noqa: E731
    assert any("nobody walks" in t for t in carryon.problems(script(shot(left), shot(right))))
    assert carryon.problems(script(shot(left), shot(right, "walk"))) == [] and carryon.problems(script(shot(left), shot(left))) == []
    options.save({"carry_check": 0})
    assert carryon.problems(script(shot(left), shot(right))) == []


# ---- the pass rule
def test_eight_of_ten_shots_and_most_big_jokes_pass():
    r = lambda good, shots, shown, jokes: {"shots": shots, "passed": good, "jokes": jokes, "jokes_shown": shown, "looked": 40}      # noqa: E731
    assert verdict.passes(r(34, 42, 6, 9))[0] and "34 of 42 shots" in verdict.passes(r(34, 42, 6, 9))[1]
    assert not verdict.passes(r(33, 42, 9, 9))[0]                                     # 79%
    assert not verdict.passes(r(40, 42, 4, 9))[0] and not verdict.passes(r(40, 42, 5, 10))[0] and verdict.passes(r(40, 42, 6, 10))[0]
    assert not verdict.passes(r(40, 42, 1, 2))[0] and verdict.passes(r(40, 42, 0, 0))[0]
    assert not verdict.passes(r(42, 42, 9, 9), film_ok=False)[0] and not verdict.passes({"shots": 0})[0]


def test_two_passes_in_a_row_switch_a_stopped_channel_back_on_once():
    pid = db.insert("projects", name="Gus", running="stopped", sample_ok=1)
    made = lambda passed: db.insert("videos", project_id=pid, key=f"k{passed}{db.one('SELECT COUNT(*) n FROM videos')['n']}", state="ready" if passed else "held", title="t", meta=json.dumps({"verdict": {"passed": passed}}))      # noqa: E731
    a = made(True)
    assert not verdict.restart(pid, a)
    made(False)
    b = made(True)
    assert not verdict.restart(pid, b)                                                # one held between them
    c = made(True)
    assert verdict.restart(pid, c) and db.project(pid)["running"] == "on"
    db.update("projects", pid, running="stopped")                                     # Connor stops it: the same two passes don't start it again
    assert not verdict.restart(pid, c)
    d, e = made(True), made(True)
    assert d and verdict.restart(pid, e)


# ---- the voice
def test_only_lines_whose_first_take_leaves_something_to_wish_for_are_said_again():
    line = {"text": "so you smile and pay him from your savings", "pitch": 0, "tempo": 1}
    good = {"faults": [], "bad": 0.0, "pace": 3.35, "pitch": 5.0, "hz": 150.0, "end": 0, "unclear": 0}
    assert delivery.weak([good, good, good], [line] * 3) == []
    assert delivery.weak([good, dict(good, faults=["rushed"], bad=1.4), good, dict(good, unclear=1)], [line] * 4) == [1, 3]
    assert delivery.weak([good, dict(good, hz=300.0), good], [line] * 3) == [0, 1, 2]      # an octave up: either neighbour may be the one that's off
    assert delivery.weak([dict(good, hz=0)], [line]) == [0]


def test_a_shot_between_two_moved_captions_goes_along_unless_a_face_is_there():
    from builder import words
    low, free, face = {"things": [(.56, .66)], "faces": []}, None, {"things": [], "faces": [(.68, .8)]}
    assert words.lines([low, free, free, low]) == [.735] * 4
    assert words.lines([low, free, free, free, low])[1:4] == [words.HOME] * 3
    assert words.lines([low, face, low])[1] == words.HOME
    assert words.lines([free, low, free]) == [words.HOME, .735, words.HOME]


# ---- the views from TikTok
def test_tiktok_is_never_asked_while_it_is_not_connected(monkeypatch):
    from builder import tiktok
    monkeypatch.setattr(tiktok, "SEND", lambda *a: pytest.fail("asked TikTok"))
    assert not tiktok.connected() and tiktok.daily() is False


def test_views_from_tiktok_land_on_the_cartoon_with_that_caption(monkeypatch):
    from builder import tiktok
    pid = db.insert("projects", name="Gus")
    script = lambda t: json.dumps({"title": t, "caption": t + " and nobody saw it coming", "hashtags": ["gus", "fyp"]})      # noqa: E731
    a = db.insert("videos", project_id=pid, key="a", state="ready", title="x", script=script("You Tipped the Pizza Guy $900 by Accident"))
    b = db.insert("videos", project_id=pid, key="b", state="held", title="y", script=script("You Hold the Door for One Person"))
    asked = []

    def send(url, data, headers):
        asked.append(url)
        if "oauth" in url:
            assert data["grant_type"] in ("authorization_code", "refresh_token")
            return {"access_token": "act.1", "expires_in": 86400, "refresh_token": "rft.1", "open_id": "me"}
        assert headers["Authorization"] == "Bearer act.1" and "view_count" in url
        return {"data": {"videos": [{"id": "7", "video_description": "You Tipped the Pizza Guy $900 by Accident and nobody saw it coming #gus #fyp", "view_count": 1234, "like_count": 50},
                                    {"id": "8", "video_description": "my dog at the lake", "view_count": 99}], "has_more": False, "cursor": 0}, "error": {"code": "ok", "message": ""}}
    monkeypatch.setattr(tiktok, "SEND", send)
    tiktok.finish("key", "secret", "code", "v" * 50)
    assert tiktok.connected() and tiktok.daily() is True
    assert (db.video(a)["state"], db.video(a)["views"], db.video(a)["meta"]["tiktok"]["likes"]) == ("posted", 1234, 50)
    assert (db.video(b)["state"], db.video(b)["views"]) == ("held", None)             # not on TikTok: left as it was
    n = len(asked)
    assert tiktok.daily() is False and len(asked) == n                                  # once a day
    assert tiktok.challenge("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad" and "code_challenge_method=S256" in tiktok.link("k", "abc", "s")


def test_a_tiktok_that_says_no_changes_nothing(monkeypatch):
    from builder import tiktok
    db.put("tiktok", {"client_key": "k", "client_secret": "s", "refresh_token": "r", "access_token": "a", "until": 9e12})
    monkeypatch.setattr(tiktok, "SEND", lambda *a: {"error": {"code": "scope_not_authorized", "message": "no"}})
    assert tiktok.daily() is True                                                       # tried, logged, nothing raised
    with pytest.raises(tiktok.TikTokError):
        tiktok.videos()


def test_a_door_is_no_drawing_a_computer_can_lack_and_such_shots_are_marked():
    shot = {"place": "living_room", "cast": [], "things": [], "world": [{"kind": "door", "place": "living room"}]}
    assert exam.unknown(shot) == "" and "door" in exam.unknown(shot, walled=False)
    assert "zeppelin" in exam.unknown(dict(shot, world=[{"kind": "zeppelin"}]))


def test_two_looks_say_which_shots_changed_sides_and_the_board_keeps_only_the_count(tmp_path):
    first, second = [row("a", 1), row("a", 2, ["no pour"])], [row("a", 1, glitch=["cut off"]), row("a", 2, ["no pour"])]
    w = exam.flips(first, second)
    assert (w["flipped"], w["shots"], w["which"]) == (1, 2, [["a", 1, "nothing wrong", "cut off"]])
    rows = [row("a", 1), dict(row("a", 2), once_left=True)]
    out = {"rows": rows, "counts": exam.counts(rows), "counts_as_before": exam.counts(rows[:1]), "looked": True, "fresh": True, "wobble": w}
    line = exam.keep(tmp_path, out, "2026-12-31T04:00")
    assert line["wobble"] == {"flipped": 1, "shots": 2} and line["counts_as_before"]["shots"] == 1
    assert "the way runs before" in exam.told(out)


def test_a_thing_that_is_gone_for_a_shot_and_back_is_told_to_the_planner(monkeypatch):
    shot = lambda say, *kinds: {"say": say, "cast": [person("Gus")], "world": [{"kind": k, "place": "living_room", "spot": "back", "state": "whole"} for k in kinds]}      # noqa: E731
    scenes = [{"place": "living_room", "shots": [shot("one", "box wall", "door"), shot("two"), shot("three", "box wall", "door")]}]
    monkeypatch.setattr(stage, "carry", lambda s: s)
    got = carryon.problems({"scenes": scenes})
    assert len(got) == 1 and "box wall" in got[0] and "shot 3" in got[0]              # the door is part of the room: listed only where a shot is about it
    scenes[0]["shots"][2]["world"][0]["state"] = "whole"
    scenes[0]["shots"][0]["world"][0]["state"] = "tipped"
    scenes[0]["shots"][1]["world"] = [dict(scenes[0]["shots"][0]["world"][0])]
    assert any("whole again" in t for t in carryon.problems({"scenes": scenes}))


def test_the_kept_plans_are_drawn_again_and_compared_shot_by_shot(tmp_path, monkeypatch):
    before = {"rows": [row("a", 1, ["no pour"]), row("a", 2)], "looked": True, "fresh": True}
    now = {"rows": [row("a", 1), row("a", 2, glitch=["cut off"])], "looked": True, "fresh": True, "kept": True}
    before["counts"], now["counts"] = exam.counts(before["rows"]), exam.counts(now["rows"])
    text = exam.told(now, before)
    assert "Now right: 1. Now wrong: 1" in text and "+ a shot 1" in text and "only the counts compare" not in text
    assert exam.keep(tmp_path, now, "2026-12-31T06:00")["kept"] and "same plans" in exam.board(exam.history(tmp_path))
    monkeypatch.setattr(exam, "cases", lambda only=None: [("a", {"title": "A", "scenes": []}, [1.0])])
    monkeypatch.setattr(exam, "replanned", lambda *a: pytest.fail("planned again"))
    with pytest.raises(RuntimeError, match="no kept plan"):
        exam.run(tmp_path / "x", fresh=True, kept=True, look=False)


# ---- a plan that contradicts its own deed
def planned(deed, action=(), does="stand", then=None, kind="action", **more):
    return {"say": "and then it happens to you", "deed": deed, "kind": kind, "doer": "gus", "things": [], "action": list(action),
            "cast": [person("gus", does=does, holds=None, **({"next": {"does": then}} if then else {}))], **more}


def test_a_deed_and_the_action_ordered_for_it_have_to_be_the_same_act():
    from builder import deeds
    kick = planned("kicks the bathroom door open with one straight leg", [{"who": "gus", "do": "bang on", "to": "door"}])
    assert any('"kick"' in t and '"bang on"' in t for t in deeds.of(kick, "bathroom"))
    assert deeds.of(planned("kicks the bathroom door open", [{"who": "gus", "do": "kick", "to": "door"}]), "bathroom") == []
    assert deeds.of(planned("screams across the lawn at the open door", does="scream"), "street") == []          # an open door is no opening
    assert deeds.of(dict(kick, kind="reaction"), "bathroom") == [] and deeds.of(dict(kick, deed=""), "bathroom") == []


def test_two_acts_in_one_deed_need_two_orders():
    from builder import deeds
    deed = "clamps the parcel to his chest with one arm and drags the mailman outside by the sleeve"
    assert len(deeds.acts(deed)) == 2 and deeds.acts("lies flat under the pile, only his head and arms sticking out") == []
    assert any("2 acts" in t for t in deeds.of(planned(deed, [{"who": "gus", "do": "drag", "to": "mailman"}]), "street"))
    assert deeds.of(planned(deed, [{"who": "gus", "do": "drag", "to": "mailman"}, {"who": "gus", "do": "clutch", "what": "parcel"}]), "street") == []
    assert deeds.of(planned("jerks back and gasps at the sight of the boss", does="back off", then="gasp"), "street") == []


def test_a_beat_cut_over_two_shots_and_hands_on_the_own_body(monkeypatch):
    from builder import deeds
    first = planned("pushes the couch against the door", [{"who": "gus", "do": "push", "what": "couch", "to": "door"}])
    assert any("shot before" in t for t in deeds.of(planned("pushes the couch against the door"), "living_room", first))
    own = planned("clamps both hands over his mouth", does="fret")
    assert any("own mouth" in t for t in deeds.of(own, "living_room"))
    assert deeds.of(dict(own, action=[{"who": "gus", "do": "cover", "to": "gus"}]), "living_room") == []
    script = {"scenes": [{"place": "living_room", "shots": [own, dict(own, big=True, say="the big one")]}]}
    assert "the big one" in deeds.problems(script)[0]
    monkeypatch.setattr(deeds, "on", lambda: False)
    assert deeds.problems(script) == []


def test_what_a_shot_has_to_show_is_one_act_and_the_whole_sentence_is_kept(monkeypatch):
    from builder import beats
    got = beats._one("clamps the parcel to his chest with one arm and drags the mailman outside by the sleeve", "")
    assert got == {"does": "drags the mailman outside by the sleeve", "full": "clamps the parcel to his chest with one arm and drags the mailman outside by the sleeve"}
    assert beats._one("turns the dial up", "walks to the thermostat and turns the dial up") == {"does": "turns the dial up", "full": "walks to the thermostat and turns the dial up"}
    for whole in ("grips the sign with both hands and yanks it out of the lawn",            # "yanks it out" names nothing alone
                  "lays her hand on her own chest and nods at Gus",                         # the hand on the own body is what the drawing reads
                  "slaps his backside and feels nothing", "shivers with hunched shoulders"):
        assert beats._one(whole, "")["does"] == whole
    monkeypatch.setattr(beats.options, "all", lambda: {"one_act": 0})
    assert beats._one("bends down and lowers Gus into the bathtub", "")["does"] == "bends down and lowers Gus into the bathtub"


# ---- lessons for actions that couldn't be drawn
def test_an_action_that_could_not_be_drawn_is_written_down_once_per_kind(tmp_path):
    from builder import lessons
    assert lessons.name(deed="wife pushes the box wall") == "push box wall" and lessons.name(deed="gus hugs brother") == "hug somebody"
    assert lessons.name("drag", to="brother") == lessons.name("drag", to="wife") == "drag -> somebody"
    pid = db.insert("projects", name="Gus")
    shots = [{"say": "the whole pile tips,", "plan": [{"action": "wife pushes the box wall"}]}, {"say": "and you wave.", "plan": []}, {"say": "it tips again,", "plan": [{"action": "gus pushes the box wall"}]}]
    vid = db.insert("videos", project_id=pid, key="k", state="held", title="Birthday", meta=json.dumps({"shots": shots}))
    report = {"problems": [{"shot": 1, "ok": False, "kind": "acting", "wrong": "the pile never tips"}, {"shot": 2, "ok": False, "kind": "acting", "wrong": "no wave"},
                           {"shot": 3, "ok": False, "kind": "camera", "wrong": "cut off"}]}
    assert lessons.from_video(vid, report) == ["push box wall"] and lessons.from_video(vid, report) == ["push box wall"]
    row = lessons.waiting()[0]
    assert (row["wanted"], len(row["examples"]), row["examples"][0]["why"]) == (1, 1, "the pile never tips")       # the same shot twice is one wish
    assert lessons.from_story(vid, [{"words": "you juggle the cats", "do": "juggle", "what": "cat"}, {"words": "you sit", "do": "sit"}], lambda r: r["do"] == "sit") == ["juggle cat"]
    assert lessons.main([str(tmp_path)]) == 0 and "juggle cat" in (tmp_path / "lessons.txt").read_text(encoding="utf-8") and len(json.loads((tmp_path / "lessons.json").read_text(encoding="utf-8"))) == 2
    assert lessons.taught("juggle cat") and [r["name"] for r in lessons.waiting()] == ["push box wall"]
    lessons.note("last look", vid, "Birthday", "again you juggle", "juggle", "cat")                              # wanted again: the lesson didn't hold
    assert len(lessons.waiting()) == 2


def test_an_act_that_needs_nobody_else_is_a_picture_of_the_doer_alone(monkeypatch):
    from builder import beats
    names = ("gus", "wife", "brother")
    beat = lambda who, does, **k: {"who": who, "does": does, "touch": "", "object": "", "on_phone": [], "when": "now", "kind": "action", "people": ["gus", "wife"], "frame": "wide",      # noqa: E731
                                   "start": "Gus sits shaking on the couch and the wife looks at him.", "change": "His forearm sweeps across his forehead.", "end": "He grins, still trembling, and the wife raises an eyebrow.", **k}
    got = beats._alone(beat("gus", "wipes his dry forehead with a big sweep of his forearm"), names)
    assert (got["people"], got["frame"], got["start"], got["end"]) == (["gus"], "medium", "Gus sits shaking on the couch.", "He grins, still trembling.")
    for who, does in (("wife", "bends down and bites into the cake on his head"), ("gus", "pats the wife on the shoulder"), ("gus", "screams at her"), ("wife", "gives him a thumbs-up")):
        assert "alone" not in beats._alone(beat(who, does), names)                    # somebody else's head, shoulder or face is in it
    assert beats._alone(beat("gus", "jumps to his feet and throws both arms up"), names)["frame"] == "wide"       # a whole body needs room
    assert "alone" not in beats._alone(beat("gus", "wipes his forehead", when="imagined"), names)
    b = dict(beat("gus", "wipes his forehead"), touch="his forearm on his forehead")
    assert beats._sees(b, 0, 1, words=5).count("Then:") == 1 and beats._sees(b, 0, 1, words=12).count("Then:") == 2
    monkeypatch.setattr(beats.options, "all", lambda: {"alone": 0})
    assert "alone" not in beats._alone(beat("gus", "wipes his forehead"), names) and beats._sees(b, 0, 1, words=5).count("Then:") == 2


def test_a_beat_asks_for_no_more_people_than_a_picture_holds_and_keeps_who_the_act_names():
    from builder import beats
    b = {"who": "boss", "does": "points at the mailman beside him", "touch": "", "object": "mailman", "on_phone": [], "people": ["boss", "neighbor", "gus", "mailman"]}
    assert beats._room(b)["people"] == ["boss", "mailman", "neighbor"]
    assert beats._room(dict(b, people=["boss", "gus"]))["people"] == ["boss", "gus"]


def test_what_somebody_has_on_stays_on_in_the_beats_after_it_and_undrawable_clothes_are_not_asked_for():
    from builder import beats
    story = "She comes in wrapped up. She yells at you. She unwraps."
    row = lambda words, **k: {"words": words, "kind": "action", "who": "wife", "does": "yells", "must": ["wife", "gus"], "when": "now", **k}      # noqa: E731
    got = beats.tidy({"beats": [row("She comes in wrapped up.", wears={"wife": "blankets", "gus": "bathrobe"}, proof=["she wears a bathrobe", "her hand is out"]),
                                row("She yells at you.", proof=["Gus is dressed in a bathrobe"]), row("She unwraps.", wears={"wife": "nothing"}, proof=["she wears a bathrobe"])]}, story)["beats"]
    assert [b["wears"] for b in got] == [{"wife": "blankets"}, {"wife": "blankets"}, {}]
    assert got[0]["proof"] == ["she wears a bathrobe", "her hand is out"] and got[2]["proof"] == []        # nothing on that can be drawn: the picture isn't held to it


def test_an_act_sent_to_the_wrong_person_in_the_picture_goes_to_the_one_the_beat_names():
    from builder import deeds
    shot = lambda to: {"say": "You. His key gets the mailman's,", "kind": "talk", "deed": "points at the mailman beside him", "doer": "boss", "object": "mailman",      # noqa: E731
                       "cast": [{"who": "boss", "does": "stand"}, {"who": "gus", "does": "kneel"}, {"who": "mailman", "does": "stand"}], "action": [{"who": "boss", "do": "poke", "to": to}]}
    got = deeds.aimed({"scenes": [{"place": "street", "shots": [shot("gus"), shot("mailman")]}]})["scenes"][0]["shots"]
    assert [x["action"][0]["to"] for x in got] == ["mailman", "mailman"] and got[0]["mended"] == ["done to mailman"] and "mended" not in got[1]
    kept = dict(shot("gus"), deed="pushes Gus toward the mailman")
    assert deeds.aimed({"scenes": [{"place": "street", "shots": [kept]}]})["scenes"][0]["shots"][0]["action"][0]["to"] == "gus"


def test_a_move_of_the_body_alone_that_was_not_seen_is_a_lesson_too_and_names_drop_the_small_words(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    from builder import db, lessons
    assert lessons.name(deed="boss presses to the chest: the suitcase") == "press to chest suitcase" and lessons.name(deed="shakes his head hard at the boss") == "shake their head hard at somebody"
    pid = db.insert("projects", name="Gus")
    shots = [{"say": "so you say no,", "plan": [], "asks": {"must_happen": "shakes his head hard at the boss"}}, {"say": "and you wave.", "plan": []}]
    vid = db.insert("videos", project_id=pid, key="k2", state="held", title="Itch", meta=json.dumps({"shots": shots}))
    report = {"problems": [{"shot": 1, "ok": False, "kind": "acting", "wrong": "he only stands"}, {"shot": 2, "ok": False, "kind": "acting", "wrong": "no wave"}]}
    assert lessons.from_video(vid, report) == ["shake their head hard at somebody"]
    eg = lessons.waiting()[0]["examples"][0]
    assert eg["shot"] == 1 and eg["story"] == "shakes his head hard at the boss"
    assert lessons.main([str(tmp_path)]) == 0 and f"cartoon {vid} shot 1:" in (tmp_path / "lessons.txt").read_text(encoding="utf-8")


def test_the_planner_is_told_what_somebody_wears_and_that_size_is_for_the_whole_story():
    from builder import beats
    b = {"words": "She comes in.", "kind": "action", "place": None, "who": "wife", "others": {}, "does": "walks in", "touch": "", "start": "", "change": "", "end": "", "feels": {}, "people": ["wife"], "things": [], "wears": {"wife": "blankets"},
         "brings": [], "on_phone": [], "frame": "medium", "joke": "", "when": "now"}
    told = beats.told({"story": "She comes in.", "beats": [b], "comedy": {}})
    assert '"wears": {"wife": "blankets"}' in told and "the same in every shot" in told


def test_with_the_kept_plans_a_shot_whose_pictures_did_not_change_keeps_its_verdict(tmp_path, monkeypatch):
    import cv2
    import numpy as np
    from builder import ask, make, preview
    work = tmp_path / "a"
    work.mkdir()
    (work / "fresh-plan.json").write_text("{}", encoding="utf-8")
    rng = np.random.default_rng(1)
    base = [rng.integers(0, 255, (340, 192), dtype=np.uint8) for _ in range(2)]
    def draw(changed=()):                                          # noqa: E306
        files = []
        for i, g in enumerate(base):
            g = g.copy()
            if i in changed:
                g[100:200, 50:150] = 255                            # a hand somewhere else
            cv2.imwrite(str(work / f"s{i}.png"), g)
            files.append([work / f"s{i}.png"])
        return files
    looks, state = [], {"changed": ()}
    monkeypatch.setattr(exam, "cases", lambda only=None: [("a", {"title": "A", "scenes": []}, [1.0, 1.0])])
    monkeypatch.setattr(exam, "shots", lambda script, seconds, planned=None: [{"say": "one", "deed": "waves", "kind": "action"}, {"say": "two", "deed": "jumps", "kind": "action"}])
    monkeypatch.setattr(exam, "unknown", lambda x, walled=True: None)
    monkeypatch.setattr(make, "rehearse", lambda shots, work: (shots, {}))
    monkeypatch.setattr(preview, "stills", lambda shots, work, beat: (draw(state["changed"]), {}))
    monkeypatch.setattr(ask, "room", lambda n=1: (True, ""))
    def look(shots, pictures, work, name):                         # noqa: E306
        looks.append(sorted(pictures))
        return {n: f"wrong at look {len(looks)}" for n in pictures}, None, {n: "acting" for n in pictures}
    monkeypatch.setattr(preview, "look", look)
    first = exam.run(tmp_path, fresh=True, kept=True)
    assert looks == [[1, 2]] and "drawn_again" in first and first["drawn_again"] == [2, 2]
    second = exam.run(tmp_path, fresh=True, kept=True)             # nothing changed: nobody looks, every verdict stays
    assert looks == [[1, 2]] and second["drawn_again"] == [0, 2] and [r["performed"] for r in second["rows"]] == [["wrong at look 1"]] * 2 and all(r["same"] for r in second["rows"])
    state["changed"] = (1,)
    third = exam.run(tmp_path, fresh=True, kept=True)              # only the shot that was drawn differently is looked at
    assert looks[-1] == [2] and third["drawn_again"] == [1, 2] and [r["performed"] for r in third["rows"]] == [["wrong at look 1"], ["wrong at look 2"]]
    assert "Drawn differently from last time: 1 of 2 shots" in exam.told(third)
    exam.run(tmp_path, fresh=True, kept=True, all_again=True)
    assert looks[-1] == [1, 2]
    one, tear = np.zeros((170, 192), np.uint8), np.zeros((170, 192), np.uint8)
    tear[10:13, 100:102] = 200                                      # six points in the second still: a tear
    assert exam.same(one, one.copy()) and not exam.same(one, tear) and not exam.same(one, one[:, :96])


def lost_shot(**more):
    return {"say": "and kicks it in,", "kind": "action", "when": "now", "deed": "kicks the door open with her foot", "doer": "wife", "cast": [{"who": "wife", "does": "run"}], **more}


def test_a_plan_that_cannot_show_the_deed_is_caught():
    from builder import deeds
    assert "order it as an action" in deeds.lost(lost_shot())
    assert deeds.lost(lost_shot(action=[{"who": "wife", "do": "kick", "to": "door"}])) == ""
    assert "nobody is in the picture" in deeds.lost(lost_shot(cast=[])) and "isn't in the cast" in deeds.lost(lost_shot(cast=[{"who": "brother", "does": "call"}]))
    assert "only stands there, while somebody else acts" in deeds.lost(lost_shot(deed="throws both arms wide open", doer="gus", cast=[{"who": "gus", "does": "stand"}], action=[{"who": "brother", "do": "offer", "to": "gus"}]))
    for deed, does in (("shakes his head hard at the boss", "refuse"), ("talks into the phone at her ear", "stand"), ("drops to his knees", "kneel"), ("stomps his foot at the worker", "tantrum")):
        assert deeds.lost(lost_shot(deed=deed, cast=[{"who": "wife", "does": does}])) == "", deed
    assert deeds.lost(lost_shot(kind="transition")) == "" and deeds.lost(lost_shot(when="imagined")) == ""
    scream = lost_shot(deed="screams with his blue-lipped mouth wide open", doer="gus", kind="talk", cast=[{"who": "brother", "does": "stand"}, {"who": "gus", "does": "sit"}], action=[{"who": "brother", "do": "offer", "to": "gus"}])
    assert "only stands there" in deeds.lost(scream) and deeds.lost(dict(scream, cast=[{"who": "gus", "does": "sit", "next": {"does": "scream"}}])) == ""      # a scream is told and can be ordered
    assert deeds.lost(lost_shot(deed="presses his lips shut", doer="boss", kind="reaction", cast=[{"who": "boss", "does": "stand"}])) == ""                  # a face is the mood, not a move
    script = {"scenes": [{"place": "hall", "shots": [lost_shot(), lost_shot(action=[{"who": "wife", "do": "kick", "to": "door"}]), lost_shot(), lost_shot(cast=[]),
                                                    lost_shot(cast=[], big=True, deed="slams the door behind her")]}]}
    assert list(deeds.flagged(script)) == [5, 1, 4]                 # shot 3 is the second shot of a beat whose first shot shows it, with her in it; shot 4 has nobody, so it shows nothing and deeds.problems(script, most=9)[0].startswith("shot \"and kicks it in,\": ")


def test_only_the_shots_that_lost_their_action_are_planned_again_and_a_new_one_is_kept_only_if_it_shows_it(monkeypatch):
    from builder import ask, write
    script = {"scenes": [{"place": "hall", "shots": [lost_shot(), lost_shot(action=[{"who": "wife", "do": "kick", "to": "door"}]), lost_shot(cast=[], deed="slams the door behind her")]}]}
    asked = []
    def reshoot(s, wrong):                                         # noqa: E306
        asked.append(sorted(wrong))
        new = json.loads(json.dumps(s))
        new["scenes"][0]["shots"][0] = lost_shot(action=[{"who": "wife", "do": "kick", "to": "door"}], new=True)       # this one is right now
        new["scenes"][0]["shots"][2] = lost_shot(cast=[{"who": "gus", "does": "stand"}], deed="slams the door behind her", new=True)                    # this one still isn't
        return new
    monkeypatch.setattr(write, "reshoot", reshoot)
    monkeypatch.setattr(ask, "room", lambda n=1: (True, ""))
    monkeypatch.setattr(write.db, "log", lambda *a, **k: None)
    got = write.again(script)["scenes"][0]["shots"]
    assert asked == [[1, 3]] and got[0].get("new") and not got[2].get("new") and got[2]["cast"] == []
    monkeypatch.setattr(ask, "room", lambda n=1: (False, "used up"))
    write.again({"scenes": [{"place": "hall", "shots": [lost_shot()]}]})
    monkeypatch.setattr(write, "reshoot", lambda s, wrong: pytest.fail("nothing is wrong"))
    monkeypatch.setattr(ask, "room", lambda n=1: (True, ""))
    write.again({"scenes": [{"place": "hall", "shots": [lost_shot(action=[{"who": "wife", "do": "kick", "to": "door"}])]}]})
    assert asked == [[1, 3]]


def test_a_one_person_beat_does_not_offer_its_bystanders_to_the_planner():
    from builder import beats
    b = {"words": "You wipe it.", "kind": "action", "place": None, "who": "gus", "others": {"wife": "watches, arms crossed"}, "does": "wipes his forehead", "touch": "", "start": "", "change": "", "end": "", "feels": {}, "people": ["gus"],
         "things": [], "brings": [], "on_phone": [], "frame": "medium", "joke": "", "when": "now"}
    assert "arms crossed" in beats.told({"story": "x", "beats": [b], "comedy": {}}) and "arms crossed" not in beats.told({"story": "x", "beats": [dict(b, alone=True)], "comedy": {}})


def test_a_big_joke_keeps_its_doer_and_the_one_person_it_is_played_to():
    from builder import beats
    story = "She rips it up. The remote falls out. You wipe your face."
    row = lambda words, who, does, proof: {"words": words, "kind": "action", "who": who, "does": does, "must": ["wife", "gus", "brother"], "when": "now", "frame": "wide", "proof": proof}      # noqa: E731
    got = beats.tidy({"beats": [row("She rips it up.", "wife", "rips the paper in two with both hands", ["The paper is torn in two", "Gus looks horrified at the paper", "The brother grins"]),
                                row("The remote falls out.", "gus", "drops the remote out from under his hoodie", ["The remote is below the hem of the hoodie"]),
                                row("You wipe your face.", "gus", "wipes the snow off with a sleeve", [])], "comedy": {"biggest_joke": 1, "payoff": 2}}, story)["beats"]
    assert got[0]["big"] and got[0]["people"] == ["wife", "gus"] and got[0]["proof"] == ["The paper is torn in two", "Gus looks horrified at the paper"]      # one watcher, and nothing asked of the third
    assert got[1]["big"] and got[1]["people"] == ["gus"] and got[1]["alone"]                # complete with the doer and the thing
    assert got[2]["people"] == ["gus"] and got[2]["alone"]
    hug = beats.tidy({"beats": [row("She rips it up.", "wife", "hugs the brother with both arms", ["Gus looks on"])], "comedy": {"biggest_joke": 1}}, "She rips it up.")["beats"][0]
    assert hug["people"] == ["wife", "gus", "brother"]                                       # the act is done to somebody: left as the writer had it


def test_a_scoreboard_run_that_stopped_goes_on_from_the_cartoons_it_had_finished(tmp_path, monkeypatch):
    from builder import ask, make, preview
    planned, looked, state = [], [], {"crash": "b"}
    monkeypatch.setattr(exam, "cases", lambda only=None: [(n, {"title": n.upper(), "scenes": []}, [1.0]) for n in ("a", "b", "c")])
    def replanned(script, beat=print):                             # noqa: E306
        planned.append(script["title"])
        return {"title": script["title"]}
    monkeypatch.setattr(exam, "replanned", replanned)
    monkeypatch.setattr(exam, "shots", lambda script, seconds, planned=None: [{"say": planned["title"], "deed": "waves", "kind": "action"}])
    monkeypatch.setattr(exam, "unknown", lambda x, walled=True: None)
    monkeypatch.setattr(exam, "thumb", lambda files: None)
    monkeypatch.setattr(make, "rehearse", lambda shots, work: (shots, {}))
    def stills(shots, work, beat):                                 # noqa: E306
        if shots[0]["say"] == state["crash"].upper():
            raise KeyError("roof near")
        return [[work / "s.jpg"]], {}
    monkeypatch.setattr(preview, "stills", stills)
    monkeypatch.setattr(ask, "room", lambda n=1: (True, ""))
    def look(shots, pictures, work, name):                         # noqa: E306
        looked.append(shots[0]["say"])
        return {}, None, {}
    monkeypatch.setattr(preview, "look", look)
    with pytest.raises(KeyError):
        exam.run(tmp_path, fresh=True)
    assert planned == ["A", "B"] and looked == ["A"] and (tmp_path / "exam-part.json").exists() and not (tmp_path / "exam.json").exists()
    state["crash"] = "none"
    out = exam.run(tmp_path, fresh=True, resume=True)               # A keeps its result, B keeps its plan, C is new
    assert planned == ["A", "B", "C"] and looked == ["A", "B", "C"] and out["resumed"] == ["a"] and [r["case"] for r in out["rows"]] == ["a", "b", "c"]
    assert not (tmp_path / "exam-part.json").exists() and "Taken from the run that stopped" in exam.told(out)
    exam.run(tmp_path, fresh=True, resume=True)                     # nothing to go on from: a whole new run
    assert planned == ["A", "B", "C", "A", "B", "C"]


def test_stories_are_mostly_gus_alone(tmp_path, monkeypatch):
    """Connor, 2027-01-01: stories with mostly Gus alone, a second person only when the joke needs one."""
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    from builder import options, simple
    assert options.DEFAULTS["solo"] == 1 and simple.solo()
    assert "MOSTLY GUS ALONE" in simple.plan_note() and "MOSTLY YOU ALONE" in simple.story_note()
    alone = "You glue the vase back. " * 6 + "Your wife walks in. She screams at it. You glue yourself to the vase."
    assert simple.others(alone) == (2, 9) and simple.story_problems(alone) == []
    theirs = "You drop the vase. " + "She yells at you. Your wife calls her mom. " * 4
    note = simple.story_problems(theirs)
    assert simple.others(theirs) == (8, 9) and len(note) == 1 and "8 of its 9 sentences" in note[0]
    assert simple.story_problems("You drop it. She yells. He laughs.") == []                       # too short to count
    one, two = {"joke": "the vase grows", "steps": ["your wife sees it"]}, {"joke": "the vase grows", "steps": ["your wife sees it", "the cop and the boss come"]}
    assert simple.cost({"joke": "the vase grows", "steps": ["it fills the room"]}) == 0 and simple.cost(one) == simple.STEPS_COST and simple.cost(two) == 2 * simple.SOLO_COST + simple.STEPS_COST
    half = {"joke": "the vase grows", "steps": ["it fills the room", "your wife sees it", "you glue it", "He laughs at you"]}      # the other person in half the steps costs half
    assert simple.cost(half) == simple.STEPS_COST / 2 and "at least ONE of your three storylines has gus alone" in simple.plan_note() and simple.ASKED in note[0]
    monkeypatch.setattr(options, "all", lambda: dict(options.DEFAULTS, solo=0))
    assert not simple.solo() and simple.story_problems(theirs) == [] and simple.cost(two) == 0 and "MOSTLY" not in simple.plan_note() + simple.story_note()
    monkeypatch.setattr(options, "all", lambda: dict(options.DEFAULTS, simple=0))
    assert not simple.solo() and simple.plan_note() == ""


def test_a_close_look_keeps_what_the_shot_is_about():
    """Cartoon 72: four close looks, four put back (arms cut off, the second person gone)."""
    from builder import closeup
    cast = lambda *rows: [{"who": w, "does": d, "spot": s, "mood": "shocked"} for w, d, s in rows]      # noqa: E731
    cam = {"shot": "wide", "move": "still", "on": "gus", "from": "front"}
    both = {"cast": cast(("brother", "stand", "middle"), ("gus", "stand", "right")), "camera": cam, "must": {"people": ["gus", "brother"]}, "doer": "brother", "action": [{"who": "brother", "do": "take", "to": "gus"}]}
    assert closeup.plan(both) is None                                                               # the story needs both in the picture
    arms = {"cast": cast(("gus", "panic_arms", "left")), "camera": cam, "must": {"people": ["gus"]}, "doer": "gus", "action": []}
    assert closeup.plan(arms) is None                                                               # the move is what is told
    calm = dict(arms, cast=cast(("gus", "gasp", "left")))
    acted = dict(arms, action=[{"who": "gus", "do": "push", "to": "door"}])
    assert closeup.plan(calm)["camera"]["shot"] == "close" and closeup.plan(acted)["camera"]["shot"] == "close"
    bystander = dict(both, must={"people": ["gus"]}, doer="gus", action=[{"who": "gus", "do": "push", "to": "door"}])
    assert closeup.plan(bystander)["camera"]["on"] == "gus"


def test_own_knees_against_each_other_is_one_person(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    from builder import beats, stage
    b = {"when": "now", "who": "gus", "kind": "problem", "on_phone": [], "does": "hops with his knees squeezed together", "touch": "Gus's knees pressed against each other", "object": "",
         "people": ["gus", "brother"], "frame": "medium", "start": "", "change": "", "end": "", "proof": []}
    assert beats._alone(b, stage._people())["people"] == ["gus"]
    assert beats._alone(dict(b, does="they shove against each other", touch=""), stage._people())["people"] == ["gus", "brother"]


def test_a_learned_thing_is_not_swapped_for_its_stand_in(tmp_path, monkeypatch):
    """Cartoon 73: a story about a doorbell, a doorbell was learned, and the beat sheet asked for "door" everywhere."""
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    from builder import beats, stage
    assert beats._thing("the doorbell") == "door" and beats._thing("sofa") == "couch"               # no drawing of its own: the stand-in
    monkeypatch.setattr(stage, "learned", lambda kind="thing": {"doorbell": {}} if kind == "thing" else {})
    assert beats._thing("the doorbell") == "doorbell" and beats._thing("sofa") == "couch"
    shot = {"things": [{"kind": "doorbell"}], "cast": [{"who": "gus", "holds": None}], "action": []}
    assert "doorbell" in beats._there(shot, "street") and "door" not in beats._there(shot, "street")


def test_a_story_that_hangs_on_what_cant_be_drawn(tmp_path, monkeypatch):
    """Cartoon 75 started from a wink that had just been refused; 73 ended on a battery with no picture."""
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    from builder import options, showable, simple, write
    monkeypatch.setattr(showable, "_rows", lambda: [{"name": "wink", "kind": "action"}, {"name": "smirk", "kind": "action"}, {"name": "drill", "kind": "thing"}])
    plain = ("You're about to wreck your house over one wink. She says nothing, with a wink and a poke. You dig through the couch. Out goes the couch. "
             "You hammer a hole in the wall. She comes home. She turns the letter around. So where is the house?")
    assert write.hangs(plain) == []                                                                 # a wink can be drawn since 2027-01-01, though learning it as a move was refused
    from builder import drawable
    assert drawable._brings("and she says it, like that.", "and she says it, with a smirk and a poke.") == ["smirk"] and drawable._brings("with a smirk,", "with a big smirk,") == []
    assert drawable._brings("like that.", "with a wink and a poke.") == []
    story = plain.replace("wink", "smirk")
    got = write.hangs(story)
    assert [h["name"] for h in got] == ["smirk"] and "one smirk" in got[0]["words"] and "can't be drawn" in got[0]["why"]
    middle = story.replace("over one smirk", "over nothing").replace("with a smirk and a poke", "with a poke").replace("You hammer a hole in the wall.", "She smirked, so you hammer a hole in the wall.")
    assert write.hangs(middle) == []                                                                # once, in the middle: the story doesn't stand on it
    assert [h["name"] for h in write.hangs(middle, ["She turns the letter around"])] == ["She turns the letter around"]      # an ending without a picture
    assert write.hangs(middle, ["Out goes the couch"]) == []
    assert "A FACE ONLY SHOWS A MOOD" in simple.story_note() and "can't raise an eyebrow" in simple.plan_note()
    monkeypatch.setattr(options, "all", lambda: dict(options.DEFAULTS, hang_rewrite=0))
    assert write.hangs(story) == []


def test_a_rewrite_isnt_sent_back_for_lines_that_passed_before():
    """Idea 205: the joke rewrite failed on a line of the old story that had passed, and the story was dropped."""
    from builder import write
    old = "You drag the couch onto the lawn. Lovely, dear, she calls, I'll have that too, but I still want it. Great, no couch. You plant a sold sign on the lawn."
    new = "You drag the couch onto the lawn. Lovely, dear, she calls, I'll have that too, but I still want it. Great, no couch. You tape a sold notice on your door."
    note = "somebody who hears it once can't follow it here: \"I'll have that too, but I still want it\" (It was offered as a swap, so why does she get both?)"
    assert write.untouched(note, old, new)
    assert not write.untouched("can't follow: \"You tape a sold notice on your door\" (why a notice?)", old, new)      # the new part
    moved = new.replace("You drag the couch onto the lawn.", "You kick the couch over.")
    assert not write.untouched(note, old, moved)                                                    # what leads up to it changed
    assert not write.untouched("the middle step is rushed", old, new)                               # names no words: it counts


def test_a_body_move_isnt_planned_as_another_act():
    """Cartoon 77, shots 10, 25 and 38: the deed was a move of the body, the plan ordered something else for the hands."""
    from builder import deeds
    shot = lambda deed, act, does="stand", full="": {"say": "and wow, she's throwing shit now.", "kind": "action", "deed": deed, "full": full or deed, "doer": "gus",      # noqa: E731
                                                     "cast": [{"who": "gus", "does": does, "holds": "paper"}], "action": [dict(act, who="gus")] if act else []}
    assert deeds.beside(shot("ducks down with his whole body", {"do": "throw", "what": "paper", "to": "wall"}, "duck down")) == "throw paper to wall"
    assert deeds.beside(shot("throws both arms up at the closed door", {"do": "put", "what": "suitcase", "to": "floor"})) == "put suitcase to floor"
    assert deeds.beside(shot("throws both arms up in a cheer", {"do": "clutch", "what": "paper"})) == "clutch paper"
    assert "leave it out" in deeds.of(shot("ducks down with his whole body", {"do": "throw", "what": "paper", "to": "wall"}, "duck down"), "living_room")[0]
    assert deeds.beside(shot("kicks the door open with her foot", {"do": "kick", "to": "door"})) == ""       # the act the deed tells
    assert deeds.beside(shot("throws the paper at the wall", {"do": "throw", "what": "paper", "to": "wall"})) == ""
    assert deeds.beside(shot("hugs the pillow with both arms", {"do": "clutch", "what": "pillow"})) == ""     # how the move is made
    assert deeds.beside(shot("pulls the letter off his chest with one hand", {"do": "tear off", "what": "notice"})) == ""
    assert deeds.beside(shot("snaps his head up", {"do": "stroke", "to": "floor"})) == ""                   # no thing in the hands
    assert deeds.beside(shot("ducks down with his whole body", None, "duck down")) == ""


def test_a_short_cartoon_tells_the_beat_sheet_how_many_beats(monkeypatch):
    """Cartoons 81 and 82: 150 words cut into 24 and 23 beats, ten of them 3 to 5 words long."""
    from builder import beats, options
    story = " ".join(["word"] * 144)
    monkeypatch.setattr(options, "all", lambda: dict(options.DEFAULTS, short_seconds=45))
    assert "about 18 beats, never more than 20" in beats.few(story) and "no beat of its own" in beats.few(story)
    monkeypatch.setattr(options, "all", lambda: dict(options.DEFAULTS, short_seconds=0))
    assert beats.few(story) == ""


def test_one_thing_has_one_name_in_neighbouring_shots():
    """Cartoon 82, shots 20 and 21: a "pan" and then a "lasagna pan"; a frying pan sat on his head where the lasagna should be."""
    from builder import carryon
    shot = lambda holds, what, *things: {"say": "x", "cast": [{"who": "wife", "does": "stand", "holds": holds}], "things": [{"kind": t} for t in things], "action": [{"who": "wife", "do": "put", "what": what, "to": "gus"}]}      # noqa: E731
    plan = lambda *shots: {"scenes": [{"place": "living_room", "shots": list(shots)}]}      # noqa: E731
    got = carryon.one_name(plan(shot("pan", "pan", "smoke"), shot(None, "lasagna pan", "smoke")))["scenes"][0]["shots"][0]
    assert got["cast"][0]["holds"] == "lasagna pan" and got["action"][0]["what"] == "lasagna pan" and got["things"] == [{"kind": "smoke"}]
    both = carryon.one_name(plan(shot("pan", "pan", "lasagna pan")))["scenes"][0]["shots"][0]
    assert both["cast"][0]["holds"] == "pan"                                                          # both in one picture are two things
    far = carryon.one_name(plan(shot("pan", "pan"), shot(None, "cake"), shot(None, "cake"), shot(None, "lasagna pan")))["scenes"][0]["shots"][0]
    assert far["cast"][0]["holds"] == "pan"
    two = carryon.one_name(plan(shot("pan", "pan"), shot(None, "lasagna pan", "frying pan")))["scenes"][0]["shots"][0]
    assert two["cast"][0]["holds"] == "pan"                                                           # which of two it is, nobody can tell


def test_a_short_cartoon_has_one_shot_for_a_short_beat(monkeypatch):
    """Cartoon 83: 21 beats became 24 shots, three of one beat with the same shrug."""
    from builder import beats, options
    shot = lambda say, n, act=None: {"say": say, "beat": n, "cast": [{"who": "gus", "does": "shrug"}], "things": [], "action": [act] if act else [], "sounds": []}      # noqa: E731
    plan = lambda: {"scenes": [{"place": "living_room", "shots": [shot("Oh my god, she says,", 1), shot("you finally took a bath!", 1, {"who": "wife", "do": "stroke", "to": "gus"}), shot("Fine, let it run,", 2),      # noqa: E731
                                                                  shot("you're knee-deep, the couch is fucking soup, and that is that, says the man,", 2), shot("and you smell nothing!", 3)]}]}
    monkeypatch.setattr(options, "all", lambda: dict(options.DEFAULTS, short_seconds=45))
    got = beats.fewer(plan(), {"beats": []})["scenes"][0]["shots"]
    assert [x["say"] for x in got] == ["Oh my god, she says, you finally took a bath!", "Fine, let it run,", "you're knee-deep, the couch is fucking soup, and that is that, says the man,", "and you smell nothing!"]
    assert got[0]["action"]                                                                           # the picture with the action stays
    assert "one beat is ONE shot" in beats._split()
    monkeypatch.setattr(options, "all", lambda: dict(options.DEFAULTS, short_seconds=0))
    assert len(beats.fewer(plan(), {"beats": []})["scenes"][0]["shots"]) == 5 and "about nine words" in beats._split()
