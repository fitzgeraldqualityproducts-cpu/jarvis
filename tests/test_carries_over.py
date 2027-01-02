"""What the birthday cartoon (68) got wrong: held-up cakes, yells, steps back, piles that tip, memories that changed what came after, and a cake that went back on his head."""
from builder import acted, action, basics, perform, stage
from tests.test_meals import drawn, person, shot, thing

DOOR = {"kind": "door", "spot": "wall", "size": 1.5}


def carry(*shots, place="living_room"):
    return [x for s in stage.carry([{"place": place, "night": False, "shots": list(shots)}]) for x in s["shots"]]


def who(o, name):
    return next(c for c in o["cast"] if c["who"] == name)


def test_a_cake_is_held_up_to_the_door_in_both_hands():
    x, = carry(shot("so you hold one up to the door,", [person("gus", "left", "hold", holds="cake")], "lifts a birthday cake with both hands and holds it up to the closed door", "the cake on both his hands",
                    acts=[{"who": "gus", "do": "pick up", "what": "cake"}], things=[DOOR]))
    o = drawn(x, "living_room")
    held = [e for e in thing(o, "cake")["events"] if e["do"] == "held"]
    assert held and all(e["hand"] == "both" for e in held) and not who(o, "gus")["holds"]
    assert {"R", "L"} <= set(who(o, "gus")["beats"]) and abs(who(o, "gus")["at"][0] - o["wall"]["x"]) < 1.1


def test_without_a_door_it_goes_over_the_head_in_both_hands():
    x, = carry(shot("and you hold up the cake,", [person("gus", does="raise", holds="cake")], "raises the cake", acts=[]), place="kitchen")
    o = drawn(x)
    assert thing(o, "cake")["events"][0]["hand"] == "both" and who(o, "gus")["beats"]["R"][-1][1]["b"][2] > 1.7


def test_a_yell_has_a_hand_on_either_side_of_the_mouth():
    x, = carry(shot("So you yell back, got it!", [person("gus", "left", "call")], "cups both hands around his mouth and yells at the closed door", "both hands around his mouth",
                    acts=[{"who": "gus", "do": "feel", "to": "gus", "part": "mouth"}], things=[DOOR]))
    assert x["cups"] == "gus" and not x["action"]
    b = who(drawn(x, "living_room"), "gus")["beats"]
    assert b["R"][-1][1]["b"][0] < -.2 and b["L"][-1][1]["b"][0] > .2


def test_steps_back_go_away_from_the_door_and_keep_facing_it():
    x, = carry(shot("and you hear her take ten steps back,", [person("wife", does="back off")], "walks backward away from the door with her eyes locked on it", acts=[{"who": "wife", "do": "push", "to": "door", "ends": "shakes"}]), place="bathroom")
    assert x["backs"] == "wife" and not x["action"]
    rows = who(drawn(x, "bathroom"), "wife")["beats"]["root"]
    assert len({r[3] for r in rows}) == 1 and action.math.dist(rows[0][1:3], rows[-1][1:3]) > .9


def test_going_back_to_a_place_isnt_a_step_back():
    x, = carry(shot("so you walk back to the store,", [person("gus", does="walk")], "walks back to the store"))
    assert "backs" not in x


def test_who_yells_through_a_door_is_seen_yelling():
    x, = carry(shot("because your wife yelled, get me, through the bathroom door,", [person("wife", does="scream", mood="scream")], "yells at the door", acts=[{"who": "wife", "do": "lean on", "to": "door"}], things=[DOOR]), place="bathroom")
    o = drawn(x, "bathroom")
    assert x["locked"] == "wife" and x["calls"] and o["camera"]["angle"] == 0
    assert "camera" in [r[1] for r in who(o, "wife")["beats"]["look"]] and not [e for e in thing(o, "door")["events"] if e["do"] == "hit"]


def test_what_is_pushed_over_tips_and_stays_on_its_side():
    a, b = carry(shot("she shoves the pile over,", [person("wife", "left")], "rams the boxes", acts=[{"who": "wife", "do": "push", "to": "boxes", "ends": "tips over"}], things=[{"kind": "boxes", "spot": "middle"}]),
                 shot("and looks at the boxes.", [person("wife", "left")], "looks down at the boxes"))
    assert any(e["do"] == "tip" for e in thing(drawn(a, "living_room"), "boxes")["events"])
    assert next(w for w in b["world"] if w["kind"] == "boxes")["state"] == "tipped"


WALL = shot("and now a wall of presents is blocking her whole door.", [person("gus", "right")], "stands beside the wall of presents in front of the door")
CRASH = shot("She crashes through the door,", [person("wife", "left"), person("gus", "right")], "bursts through the closed door", acts=[{"who": "wife", "do": "break through", "to": "door"}])


def test_the_wall_of_presents_flies_out_with_the_door_and_is_gone_afterwards():
    a, b, c = carry(WALL, CRASH, shot("You stare at her,", [person("gus", "right"), person("wife", "left")], "stares"))
    o = drawn(b, "living_room")
    assert [e["way"] for e in thing(o, "box wall")["events"] if e["do"] == "tip"] == ["front"]
    assert not c.get("walled") and not any(w["kind"] == "box wall" for w in c.get("world") or [])


def test_a_memory_puts_nothing_back_for_good_and_the_door_was_whole_then():
    memory = dict(shot("and you've been walling her in with presents!", [person("gus", holds="wrapped present")], "sets a present onto the wall of presents that covers the door"), when="earlier")
    rows = carry(WALL, CRASH, memory, shot("You look up at her,", [person("gus", "right"), person("wife", "left")], "looks up"))
    assert rows[2]["walled"] and all(w["state"] == "whole" for w in rows[2].get("world") or [] if w["kind"] == "door")
    assert not rows[3].get("walled") and not any(w["kind"] == "box wall" for w in rows[3].get("world") or [])


def test_the_scenes_come_back_as_they_were_cut():
    scenes = [{"place": "living_room", "night": False, "shots": [WALL, dict(shot("you forgot the last one,", [person("gus")]), when="earlier"), shot("so you wait.", [person("gus")])]}, {"place": "kitchen", "night": False, "shots": [shot("Later you eat.", [person("gus")])]}]
    got = stage.carry(scenes)
    assert [len(s["shots"]) for s in got] == [3, 1] and all("part" not in s for s in got)


def test_hands_go_to_the_wall_of_boxes_not_through_it_to_the_door():
    _, x = carry(WALL, shot("just the door shaking against your hands.", [person("gus", "right")], "leans on the door with both palms", acts=[{"who": "gus", "do": "lean on", "to": "door", "ends": "shakes"}], things=[DOOR]))
    assert x["action"][0]["to"] == "box wall"


def test_a_cake_taken_off_his_head_isnt_put_back_by_the_plan():
    on = lambda: person("gus", "right", wears="cake")      # noqa: E731
    a, b, c = carry(shot("There's a cake on your head,", [on()], "stands there with a cake on his head"),
                    shot("She takes a bite of the cake off your head", [person("wife", "left"), on()], "takes a bite of the cake", acts=[{"who": "wife", "do": "eat", "what": "cake"}], doer="wife"),
                    shot("got it.", [person("wife", "left"), on()], "nods", doer="wife"))
    assert next(w for w in c["world"] if w["kind"] == "cake").get("on") != "gus"


def test_a_head_shaken_for_no_is_seen_from_near_with_the_palms_saying_no_too():
    x = shot("so you say no, it was an itch,", [person("gus", "middle", does="refuse", looks="boss"), person("boss", "right", does="listen")], "shakes his head hard at the boss", doer="gus")
    o = drawn(carry(x, place="office")[0], "office")
    gus = next(c for c in o["cast"] if c["who"] == "gus")
    assert gus["does"] == "shake head" and [r[1] for r in gus["looks"]] == ["camera"] and o["camera"]["shot"] == "medium" and o["camera"]["on"] == "gus"
    calm = drawn(carry(dict(x, deed="crosses his arms"), place="office")[0], "office")
    assert next(c for c in calm["cast"] if c["who"] == "gus")["does"] == "refuse"


def test_who_sinks_down_in_the_chair_slides_low_in_it_after_sitting_tall():
    sit = [{"who": "gus", "do": "sit", "to": "chair"}]
    a = shot("You sit in the chair.", [person("gus", "middle", does="sit")], "sits in the chair", acts=sit, things=[{"kind": "chair", "spot": "middle"}], doer="gus")
    b = shot("Nobody had a day off in thirty goddamn years.", [person("gus", "middle", does="sit")], "sinks down deep into the chair", acts=sit, things=[{"kind": "chair", "spot": "middle"}], doer="gus")
    lean = [next(c for c in drawn(x, "office")["cast"] if c["who"] == "gus")["beats"].get("lean") for x in carry(a, b, place="office")]
    assert not lean[0] and lean[1][0][1] == lean[1][1][1] == 0 and lean[1][-1][1] < -.6


def test_who_runs_out_of_the_house_comes_all_the_way_out_and_so_do_the_guests():
    x, = carry(shot("Forty guests come out to see who's screaming,", [person("boss", "front door", next={"does": "walk", "mood": "confused", "word": "come"}), person("gus", "left", "scream")], "the crowd of guests pours out of the open front door",
                    acts=[{"who": "boss", "do": "open", "to": "door"}], things=[{"kind": "crowd", "spot": "right", "size": 2.5}], doer="boss"), place="street")
    o = drawn(x, "street")
    end = who(o, "boss")["beats"]["root"][-1]
    assert end[2] < 0 and next(p for p in o["props"] if p["kind"] == "crowd")["out"][2] < o["seconds"] - 1
    x, = carry(shot("The boss opens the door.", [person("boss", "front door"), person("gus", "left")], "opens the front door", acts=[{"who": "boss", "do": "open", "to": "door"}], doer="boss"), place="street")
    assert who(drawn(x, "street"), "boss")["beats"]["root"][-1][2] > .5


def test_a_learned_plate_lies_flat_without_its_stand():
    from builder import artist
    plate = {"parts": [{"shape": "turned", "at": [0, .01, .13], "rot": [50, 0, 0], "profile": [[.1, 0], [.17, .03]]}, {"shape": "tube", "at": [0, 0, .143], "rot": [50, 0, 0], "r": .1, "h": .004},
                       {"shape": "box", "at": [0, .07, .09], "rot": [21, 0, 0], "size": [.06, .012, .16]}], "grip": [-.17, 0, .14], "box": [.34, .24, .28]}
    flat = artist._laid("empty plate", plate)
    assert len(flat["parts"]) == 2 and flat["parts"][0]["rot"][0] == artist.LIES and flat["box"][2] < .12 and flat["grip"][2] < .06 and min(artist._span(p)[2][0] for p in flat["parts"]) > -.001
    assert artist._laid("doorbell", plate) is plate


def test_what_is_in_his_hands_by_the_words_is_there_and_on_the_side_of_who_looks():
    x, = carry(shot("But she sees an empty box,", [person("wife", "right"), person("gus", "left", "startle")], "leans in over the parcel", "the parcel in Gus's hands, her face just above it",
                    acts=[], things=[{"kind": "parcel", "spot": "table"}], doer="wife"))
    gus = next(c for c in x["cast"] if c["who"] == "gus")
    assert gus["holds"] == "parcel" and not x["things"]


def test_nobody_stands_before_what_is_put_on_the_floor():
    x, = carry(shot("The boss puts the parcel down.", [person("boss", "left", holds="parcel"), person("gus", "middle")], "puts the parcel on the floor", acts=[{"who": "boss", "do": "put", "what": "parcel", "to": "floor"}], doer="boss"), place="office")
    o = drawn(x, "office")
    spot, gus = next(e for e in thing(o, "parcel")["events"] if e["do"] == "rest")["at"], who(o, "gus")["at"]
    assert gus[1] > spot[1] + .15 or abs(gus[0] - spot[0]) > .4


def test_a_finger_at_somebodys_belly_points_and_doesnt_poke():
    x, = carry(shot("she thinks you ate them!", [person("neighbor", "left"), person("gus", "right")], "points at Gus's belly with a stretched arm", acts=[{"who": "neighbor", "do": "poke", "to": "gus", "part": "belly"}], doer="neighbor"))
    assert [a.get("aims_at") for a in x["action"]] == ["at gus"]
    x, = carry(shot("she thinks you ate them!", [person("neighbor", "left"), person("gus", "right")], "points at Gus's plate", acts=[{"who": "neighbor", "do": "poke", "to": "gus"}], doer="neighbor"))
    assert not any(a.get("aims_at") == "at gus" for a in x["action"])


def test_who_only_watches_doesnt_come_between_a_finger_and_whom_it_points_at():
    x, = carry(shot("You love my daughter?", [person("neighbor", "left"), person("wife", "middle"), person("gus", "right")], "points at the wife with a stretched arm", doer="neighbor", acts=[]))
    x["must"] = {"people": ["neighbor", "wife", "gus"], "things": []}
    o = drawn(x, "living_room")
    assert who(o, "gus")["at"][0] > who(o, "wife")["at"][0] > who(o, "neighbor")["beats"]["root"][-1][1]


def test_a_thermostat_from_before_doesnt_take_the_couch_away_and_a_new_one_hangs_on_the_wall():
    warm = {"kind": "thermostat", "spot": "wall", "text": "68"}
    a, b = carry(shot("One degree up.", [person("gus", "middle", holds="remote")], "aims the remote at the thermostat", acts=[{"who": "gus", "do": "press", "to": "thermostat", "with": "remote"}], things=[warm]),
                 shot("You're freezing.", [person("gus", "middle", "shiver")], "shivers all over"))
    o = drawn(a, "living_room")
    assert thing(o, "thermostat")["at"][2] > .9
    assert not drawn(b, "living_room").get("wall")


def test_who_opens_the_door_and_yawns_does_both_and_who_leans_down_to_somebody_bends():
    x, = carry(shot("who yawns and says come back tomorrow.", [person("mailman", "front door", next={"does": "yawn", "mood": "sleepy", "word": "yawns"}), person("gus", "left")], "waves Gus away", acts=[{"who": "mailman", "do": "open", "to": "door"}], doer="mailman"), place="street")
    assert who(drawn(x, "street"), "mailman")["next"][0] == "yawn"
    x, = carry(shot("and says, I mailed it to the most responsible person I know.", [person("boss", "left"), person("gus", "right", "kneel")], "leans down to Gus, talking", doer="boss"), place="street")
    assert who(drawn(x, "street"), "boss")["beats"]["lean"][-1][1] > .5


def test_a_kicked_door_stays_open():
    import re
    from pathlib import Path
    src = Path(stage.__file__).with_name("blender_worker.py").read_text(encoding="utf-8")
    hit = src[src.index('elif e["do"] == "hit":'):][:400]
    assert re.search(r'o\["do"\] in \("open"', hit) and "continue" in hit      # the shudder of a door that gives way may not close it again


def test_the_pile_stands_behind_him_before_it_comes_down():
    x, = carry(shot("until the whole damn pile lands on you.", [person("gus", "middle")], "falls flat on the floor under the toppling box pile", acts=[{"who": None, "do": "land on", "what": "boxes", "to": "gus", "ends": "falls"}], things=[{"kind": "boxes", "spot": "middle", "size": 2.5}]))
    o = drawn(x, "living_room")
    path = [e for e in thing(o, "boxes")["events"] if e["do"] == "drive"][-1]["path"]
    assert path[0][3] == 0 and path[0][2] > path[-1][2]             # on the floor, further back than where it ends up


def test_guests_who_came_out_are_still_there_when_the_last_one_shuts_the_door():
    x, = carry(shot("and the last one shuts it.", [person("worker", "middle"), person("gus", "left")], "pushes the front door shut with his hand", doer="worker", acts=[{"who": "worker", "do": "close", "to": "door"}], things=[{"kind": "crowd", "spot": "behind", "size": 3}]), place="street")
    assert not any(p["kind"] == "crowd" for p in drawn(dict(x, shows="The door is shut."), "street")["props"])
    assert any(p["kind"] == "crowd" for p in drawn(dict(x, shows="The worker stands behind all the other guests."), "street")["props"])


def test_who_took_the_couch_still_lies_on_it():
    x, = carry(shot("and says, where are the cookies?", [person("brother", "left"), person("gus", "right")], "holds out his open empty hand to Gus", doer="brother", acts=[]) | {"touch": "his body on the couch, his head on the pillow"})
    assert who(drawn(x, "living_room"), "brother")["beats"]["seat"].get("flat")


def test_what_is_dragged_in_goes_into_the_room():
    x, = carry(shot("so she's moving in with you!", [person("neighbor", "left"), person("gus", "right")], "drags a suitcase in through the doorway", doer="neighbor", acts=[{"who": "neighbor", "do": "drag", "to": "suitcase"}], things=[{"kind": "suitcase", "spot": "left"}]))
    way = who(drawn(x, "living_room"), "neighbor")["beats"]["root"]
    assert way[-1][1] > way[-2][1]


def test_the_shoulder_goes_against_the_door_again_and_again():
    x, = carry(shot("and you're locked out on the porch", [person("gus", "middle", holds="parcel")], "pushes his shoulder against his locked front door", acts=[{"who": "gus", "do": "push", "to": "door", "ends": "shakes"}], doer="gus"), place="street")
    o = drawn(x, "street")
    assert len({r[2] for r in who(o, "gus")["beats"]["root"][-4:]}) > 1


def test_a_spot_of_another_place_doesnt_stop_the_cartoon():
    x, = carry(shot("to see the smoke,", [person("gus", "middle")], "looks up at the smoke"), place="street")
    for broken in (dict(x, cast=[], action=[], things=[dict(kind="smoke", spot="roof near", size=2.0, color="", text="", enters="", before=1.0, start=0)], camera=dict(x["camera"], on="roof near")),
                   dict(x, camera=dict(x["camera"], on="roof near"), cast=[dict(x["cast"][0], spot="roof near")])):
        assert drawn(broken, "street")["camera"]


def test_a_bill_nobody_speaks_of_isnt_held_up_before_what_happens():
    bill = [person("wife", "left", holds="notice", text="HEATING BILL"), person("gus", "right")]
    a, b, c = carry(shot("She has the bill.", bill, "holds up the heating bill", doer="wife"), shot("And you shiver.", [dict(p, holds=None) for p in bill], "shivers all over"), shot("She wants it paid.", [dict(p) for p in bill], "shakes the bill at Gus", doer="wife"))
    assert [next(p["holds"] for p in x["cast"] if p["who"] == "wife") for x in (a, c)] == ["notice", "notice"]
    assert not any(p["who"] == "wife" and p["holds"] for p in b["cast"])


def test_ripped_paper_stays_in_her_two_hands():
    rip = [{"who": "wife", "do": "snap", "what": "paper", "ends": "breaks", "text": "HAWAII"}, {"who": "wife", "do": "drop", "what": "paper"}]
    cast = [person("wife", "middle", holds="paper", text="HAWAII")]
    x, = carry(shot("so she rips it up,", cast, "rips the paper in two with both hands", acts=rip, doer="wife"))
    assert [a["do"] for a in x["action"]] == ["snap"]
    x, = carry(shot("so she rips it up,", cast, "rips the paper in two and lets the halves fall", acts=rip, doer="wife"))
    assert [a["do"] for a in x["action"]] == ["snap", "drop"]


def test_a_finger_points_down_at_the_paper_on_the_table():
    x, = carry(shot("and there's the bill.", [person("wife", "left"), person("gus", "right")], "points at the folded paper on the table", doer="wife", acts=[], things=[{"kind": "paper", "spot": "table", "text": "BILL"}]))
    assert [a["aims_at"] for a in x["action"] if a.get("aims_at")] == ["thing table"]
    b = who(drawn(x, "living_room"), "wife")["beats"]
    assert ("R" in b) != ("L" in b)                                 # one arm, all the way down


def test_who_sits_there_when_the_picture_begins_doesnt_sit_down_first():
    seat = [{"who": "gus", "do": "sit", "to": "couch"}]
    for shows, kept in (("Gus sits on the couch, shaking. Then: his teeth chatter.", True), ("Gus stands by the couch. Then: he sits.", False)):
        x, = carry(shot("your teeth chatter,", [person("gus", "middle", "shiver")], "shivers on the couch", doer="gus", acts=seat) | {"shows": shows})
        assert bool(next(a for a in x["action"] if a["do"] == "sit").get("kept")) is kept


def _home(say, deed, shows, cast, doer, **more):
    x, = carry(shot(say, cast, deed, doer=doer, acts=[]) | {"shows": shows} | more, place="street")
    return x, drawn(x, "street")


def test_who_stands_in_their_own_doorway_opened_from_inside():
    x, o = _home("who yawns,", "yawns with his mouth wide open", "The mailman stands in his open doorway. Then: a long yawn.", [person("mailman", "middle", "yawn")], "mailman")
    assert [a for a in x["action"] if a.get("at_home")] and not x.get("holds_door")
    way = who(o, "mailman")["beats"]["root"]
    assert way[0][2] > action.WALL_Y > way[-1][2]                   # from inside the house to the doorstep


def test_who_runs_out_of_her_door_ends_on_the_sidewalk_beside_him():
    x, o = _home("She runs out to look,", "runs out of her open front door", "The old lady stands in her doorway.", [person("neighbor", "middle", "run"), person("gus", "left")], "neighbor")
    way = who(o, "neighbor")["beats"]["root"]
    assert way[0][2] > action.WALL_Y and way[-1][2] < -.4
    assert abs(way[-1][1] - who(o, "gus")["at"][0]) > .6


def test_gus_in_a_doorway_and_a_hand_on_the_door_stay_as_they_were():
    x, _ = _home("and you wait,", "waits", "Gus stands in his open doorway.", [person("gus", "middle")], "gus")
    assert not any(a.get("at_home") for a in x["action"])
    x, _ = _home("she holds the door open", "holds the door open", "The old lady stands in her open doorway.", [person("neighbor", "middle"), person("gus", "left")], "neighbor", touch="her hand on the open door")
    assert not any(a.get("at_home") for a in x["action"])


def test_when_all_run_down_the_street_the_camera_runs_along():
    runs = [person("gus", "right", "run", faces="right"), person("neighbor", "middle", "run", faces="right"), person("mailman", "left", "run", faces="right")]
    x, = carry(shot("so you run there,", runs, "runs down the street", doer="gus", acts=[]), place="street")
    o = drawn(dict(x, camera=dict(x["camera"], shot="wide", move="track", on="gus")), "street")
    assert o["camera"]["move"] == "track" and o["camera"]["along"] == "gus" and all(c.get("far") for c in o["cast"])
    o = drawn(dict(x, cast=[dict(c, does="stand") if c["who"] == "neighbor" else c for c in x["cast"]], camera=dict(x["camera"], shot="wide", move="track", on="gus")), "street")
    assert o["camera"]["move"] != "track"                           # she'd be left behind


def test_who_gets_screamed_at_isnt_pushed_into_who_stands_behind_him():
    x, = carry(shot("Tomorrow there's no kitchen,", [person("gus", "right", holds="parcel"), person("mailman", "middle", "startle"), person("neighbor", "left", "fret")], "screams into the mailman's face", doer="gus", acts=[]), place="street")
    o = drawn(x, "street")
    assert abs(who(o, "mailman")["at"][0] - who(o, "neighbor")["at"][0]) > .75


def test_a_bill_thrust_up_is_over_her_head_whatever_the_plan_calls_it():
    x, = carry(shot("and whoever did it pays the whole bill.", [person("wife", "left", "raise", holds="notice", text="HEATING BILL"), person("gus", "right")], "thrusts the heating bill up high with her arm", "the bill in her raised hand", doer="wife", acts=[]))
    o = drawn(x, "living_room")
    assert thing(o, "notice")["text"] == "HEATING BILL" and who(o, "wife")["beats"]["R"][0][1]["b"][2] > 1.6


def test_who_says_hes_boiling_fans_himself_on_the_couch():
    x, = carry(shot("and say, me? I'm boiling!", [person("gus", "middle", "sit"), person("wife", "left")], "fans his face with his hand", doer="gus",
                    acts=[{"who": "gus", "do": "sit", "to": "couch"}, {"who": "gus", "do": "wipe", "to": "gus", "part": "forehead"}]))
    assert x["palms"]["part"] == "fan" and not any(a["do"] == "wipe" for a in x["action"])
    assert len(who(drawn(x, "living_room"), "gus")["beats"]["R"]) > 6      # back and forth, to the end


def test_an_ear_against_the_side_of_the_box_lifts_the_box_to_the_ear():
    _, x = carry(shot("so you lift it,", [person("gus", "middle", holds="parcel")], "picks up the parcel", acts=[{"who": "gus", "do": "pick up", "what": "parcel"}]),
                 shot("and it jingles.", [person("gus", "middle", "kneel", holds="parcel")], "listens with his ear pressed against the parcel", "his ear against the side of the closed parcel, both arms around it", acts=[]), place="street")
    assert who(drawn(x, "street"), "gus")["beats"]["R"][-1][1]["b"][2] > 1.3      # the hand is under it


def test_both_of_them_have_an_ankle_even_when_the_plan_only_had_her_pull():
    x, = carry(shot("and they drag you out by the ankles.", [person("brother", "right"), person("wife", "right", "pull"), person("gus", "middle")], "drags Gus through the snow by the ankle", "the brother's hands on one ankle, the wife's hands on the other", doer="brother",
                    acts=[{"who": "brother", "do": "drag", "to": "gus", "ends": "by the ankles"}]), place="street")
    o = drawn(x, "street")
    assert all({"R", "L"} <= set(who(o, w)["beats"]) for w in ("brother", "wife")) and who(o, "wife")["does"] == "stand"


def test_the_ring_is_still_closing_in_while_we_look():
    x, = carry(shot("close in on a man in a blanket.", [person("gus", "middle", "startle")], "closes in on Gus from all sides, step by step", "the crowd in a tight ring around Gus", acts=[], things=[{"kind": "crowd", "spot": "left", "size": 2}]), place="street")
    ring = next(p for p in drawn(x, "street")["props"] if p["kind"] == "crowd")
    assert ring["ring"] and ring["far"] > 1


def test_who_carries_a_suitcase_in_still_has_it_in_the_hand():
    put = [{"who": "neighbor", "do": "put", "what": "suitcase", "to": "floor"}]
    cast = [person("neighbor", "right", "walk", holds="suitcase", faces="left"), person("gus", "left")]
    x, = carry(shot("so she's moving in with you!", cast, "carries her suitcase in through the door", "the suitcase handle in her hand", doer="neighbor", acts=put))
    assert not x["action"] and x["cast"][0]["holds"] == "suitcase"
    x, = carry(shot("so she's moving in with you!", cast, "walks in and sets her suitcase down", "the suitcase handle in her hand", doer="neighbor", acts=put))
    assert x["action"]


def test_who_shivers_in_the_picture_shivers():
    x, = carry(shot("Even the bed's ice.", [person("gus", "middle")], "", acts=[]) | {"shows": "His whole body shivers on the ice."})
    assert x["cast"][0]["body"]["shiver"] == 1.0


def test_who_sits_on_the_couch_doesnt_lie_on_it():
    x, = carry(shot("so you say that's how you sweat,", [person("gus", "middle")], "wipes his dry forehead with his sleeve", "his body sitting on the couch", doer="gus", acts=[{"who": "gus", "do": "wipe", "to": "gus", "part": "forehead"}])
               | {"shows": "Gus sits on the couch with his shoulders hunched."})
    assert [a["do"] for a in x["action"] if a.get("to") == "couch"] == ["sit"]


def test_chattering_teeth_shake_the_couch_from_where_he_sits():
    x, = carry(shot("Your teeth chatter so hard the whole couch shakes,", [person("gus", "middle")], "chatters his teeth so hard that his body shakes the couch", "his body sitting on the couch", doer="gus", acts=[{"who": "gus", "do": "shake", "to": "couch", "ends": "shakes"}])
               | {"shows": "Gus sits stiffly on the couch."})
    assert not any(a["do"] == "shake" for a in x["action"]) and x["chatters"] == "gus"
    assert "seat" in who(drawn(x, "living_room"), "gus")["beats"]


def test_who_lies_on_the_couch_in_the_picture_lies_there_from_the_start():
    x, = carry(shot("takes your couch, and says, where are the cookies?", [person("brother", "left"), person("gus", "right")], "holds out his open hand to Gus", "his body on the couch, his head on the pillow", doer="brother", acts=[{"who": "brother", "do": "fall onto", "to": "couch"}]))
    assert [(a["do"], bool(a.get("kept"))) for a in x["action"] if a.get("to") == "couch"] == [("lie", True)]


def test_an_arm_comes_out_of_the_boxes_toward_her():
    _, x = carry(shot("the boxes are up to your neck,", [person("gus", "middle")], "stands in boxes up to his neck", "the boxes around him up to his neck", acts=[], things=[{"kind": "boxes", "spot": "middle", "size": 3}]),
                 shot("All I love is your daughter!", [person("gus", "middle"), person("wife", "left")], "stretches one arm out of the boxes toward his wife", "the boxes around him up to his neck", doer="gus", acts=[]))
    assert x.get("buried") == "gus"
    o = drawn(x, "living_room")
    b = who(o, "gus")["beats"]
    assert ("L" if who(o, "wife")["at"][0] > who(o, "gus")["at"][0] else "R") in b


def test_two_people_before_a_door_are_both_in_the_picture():
    door = {"kind": "door", "spot": "wall"}
    x = carry(shot("He opens it,", [person("mailman", "left")], "opens the door", acts=[{"who": "mailman", "do": "open", "to": "door"}], things=[door]),
              shot("His spare's with his brother,", [person("mailman", "left", "present"), person("gus", "middle", "turn")], "points down the street with his outstretched arm", doer="mailman", acts=[], things=[door]), place="street")[1]
    o = drawn(dict(x, camera=dict(x["camera"], shot="wide", move="pan", on="mailman", to="far right")), "street")
    xs, cam = [c["at"][0] for c in o["cast"]], o["camera"]
    if o.get("wall"):
        assert cam["shot"] in ("two", "act") and cam["back"] * (3.4 if cam["shot"] == "two" else 1) * .298 > (max(xs) - min(xs)) / 2


def test_a_stack_of_boxes_is_carried_in_both_arms():
    x, = carry(shot("and comes back with twenty boxes.", [person("neighbor", "middle"), person("gus", "left", "gasp")], "carries a towering stack of boxes into the room", "the stack of boxes in both her arms", doer="neighbor", acts=[], things=[{"kind": "boxes", "spot": "middle", "size": 2}]))
    assert [(a["do"], a["what"]) for a in x["action"]] == [("clutch", "boxes")]
    o = drawn(x, "living_room")
    box = next(q for q in o["objects"] if q["kind"] == "boxes")
    assert box["size"] <= .9 and any(e["do"] == "held" and e["by"] == "neighbor" for e in box["events"])      # twice her size it hid her


def test_a_notice_for_the_lawn_is_a_sign_that_gets_planted():
    x, = carry(shot("and there's a sign on her lawn.", [person("neighbor", "middle", holds="notice")], "pushes the sign into her lawn with both hands", "her hands on the sign, its post in the grass", doer="neighbor", acts=[], things=[{"kind": "notice", "spot": "left", "size": 1.8, "text": "FOR SALE"}]), place="street")
    assert [(a["do"], a["what"], a["text"]) for a in x["action"]] == [("plant", "sign", "FOR SALE")]


def test_money_that_is_held_out_doesnt_fly_away():
    away = [{"who": "neighbor", "do": "drop", "what": "money", "ends": "flies away"}]
    x, = carry(shot("Your new house takes every cent she's got,", [person("neighbor", "middle", holds="money")], "holds out all her money with both hands", "the money in both her hands", doer="neighbor", acts=away), place="street")
    assert not x["action"] and {"R", "L"} <= set(who(drawn(x, "street"), "neighbor")["beats"])
    x, = carry(shot("and the money flies away.", [person("neighbor", "middle", holds="money")], "holds out the money", doer="neighbor", acts=away), place="street")
    assert x["action"]


def test_looking_round_the_room_is_no_search_in_the_couch():
    x, = carry(shot("to find out who did it.", [person("wife", "left", "look around"), person("gus", "right", "sit")], "turns her head from one side of the room to the other, searching", doer="wife", acts=[{"who": "wife", "do": "search", "to": "couch", "ends": "shakes"}]))
    assert not any(a["do"] == "search" for a in x["action"])


def test_she_points_at_the_window_and_the_camera_stays_with_her():
    x, = carry(shot("it's all about the weather.", [person("wife", "left", "present", facing="left")], "sweeps her arm toward the snowy window", doer="wife", acts=[]))
    assert x["cast"][0]["facing"] == "right" and not x["camera"].get("to") and x["camera"]["move"] == "still"


def test_both_hands_stay_on_the_window_she_opens():
    x, = carry(shot("Then she opens the window for you,", [person("wife", "middle")], "pushes the window wide open with both hands", "both her hands on the window", doer="wife", acts=[{"who": "wife", "do": "open", "to": "window"}]))
    b = who(drawn(x, "living_room"), "wife")["beats"]
    assert b["R"][-1][1] and b["L"][-1][1]


def test_hands_reach_the_mouth_of_somebody_on_their_knees():
    def high(does):
        x, = carry(shot("You can't scream,", [person("gus", "middle", does)], "clamps both hands over his mouth", "both his hands over his mouth", doer="gus", acts=[]))
        return max(k[1]["b"][2] for k in who(drawn(x, "street"), "gus")["beats"]["R"] if k[1] and "b" in k[1])
    assert high("kneel") > high("stand") - .1


def test_a_scream_or_tears_are_seen_from_near_and_the_other_one_is_no_fault():
    both = [person("gus", "middle", "scream"), person("neighbor", "right", "startle")]
    must = {"must": {"people": ["gus"], "things": []}}
    near, = carry(shot("You scream, I don't love the cookies!", both, "screams with his mouth wide open", doer="gus", acts=[]) | must)
    far, = carry(shot("You scream at her,", both, "screams at her mom", doer="gus", acts=[]) | must)
    assert near["by_face"] == "gus" and not far.get("by_face")
    wide = {"from": "front", "shot": "wide", "move": "push", "on": "gus"}
    cam = drawn(dict(near, cast=both, camera=wide), "living_room")["camera"]      # the other one is still there, among the boxes
    assert cam["alone"] == "gus" and cam["back"] < 2.6


def test_an_arm_that_sweeps_toward_the_boxes_goes_there():
    for spot, sign in (("left", 1), ("right", -1)):
        x, = carry(shot("there's no more room.", [person("gus", spot, "present")], "sweeps his arm toward the boxes filling the room", doer="gus", acts=[], things=[{"kind": "boxes", "spot": "middle", "size": 2}]))
        g = who(drawn(x, "living_room"), "gus")
        assert g.get("beats") or g["turn"] * sign > 30


def test_she_leans_over_the_plate_and_not_across_the_room():
    x, = carry(shot("But her mom sees an empty plate,", [person("neighbor", "left"), person("gus", "middle")], "leans in over the empty plate", "the empty plate on the table", doer="neighbor", acts=[], things=[{"kind": "pizza", "spot": "right", "size": 1}]) | {"deed": "leans in over the pizza"})
    o = drawn(x, "living_room")
    her = who(o, "neighbor")["beats"]
    plate = next(q for q in (*o["objects"], *o["props"]) if q["kind"] == "pizza")
    assert abs(her["root"][0][1] - plate["at"][0]) < .8 and her["lean"][-1][1] > .4 and x["looks_over"] == "neighbor"


def test_who_fans_himself_has_the_hand_beside_the_face():
    x, = carry(shot("and say, me? I'm boiling!", [person("gus", "middle", "fan")], "fans his face with his hand", doer="gus", acts=[]))
    rows = [k[1]["b"] for k in who(drawn(x, "living_room"), "gus")["beats"]["R"] if k[1]]
    assert len(rows) > 4 and max(b[0] for b in rows) < -.2      # before the mouth it was a giggle


def test_somebody_alone_on_their_knees_is_turned_so_that_the_shins_are_seen():
    x, = carry(shot("You can't scream,", [person("gus", "middle", "kneel")], "clamps both hands over his mouth", "both his hands over his mouth", doer="gus", acts=[]))
    g = who(drawn(x, "street"), "gus")
    assert abs(g["turn"]) > 30 and all(abs(r[3]) > 30 for r in g["beats"].get("root") or [])


def test_two_who_drag_somebody_bend_down_to_the_ankles():
    x, = carry(shot("and they drag you out by the ankles into the snow.", [person("brother", "right"), person("wife", "far right", "pull"), person("gus", "left")], "drags Gus by the ankles", "both ankles in their hands", doer="brother",
                    acts=[{"who": "brother", "do": "drag", "to": "gus", "ends": "by the ankles"}]), place="street")
    o = drawn(x, "street")
    for w in ("brother", "wife"):
        b = who(o, w)["beats"]
        assert max(v for _, v in b["lean"]) >= .3 and {"R", "L"} <= set(b)
    at = {w: who(o, w)["beats"]["root"][-1] for w in ("brother", "wife")}
    assert abs(at["brother"][1] - at["wife"][1]) > 1 and max(r[3] for r in at.values()) > 0      # beside each other, one with the face to us
    assert who(o, "gus")["shift"][-1][1] <= .75


def test_whoever_shuts_the_door_keeps_a_hand_on_it_on_our_side():
    door = {"kind": "door", "spot": "wall"}
    x = carry(shot("He comes out,", [person("boss", "right"), person("gus", "left")], "opens the door", doer="boss", acts=[{"who": "boss", "do": "open", "to": "door"}], things=[door]),
              shot("and the last one, very politely, shuts it.", [person("boss", "right"), person("gus", "left", "gasp")], "pulls the door gently shut with one hand", doer="boss", acts=[{"who": "boss", "do": "close", "to": "door"}], things=[door, {"kind": "crowd", "spot": "left", "size": 1.5}]), place="street")[1]
    o = drawn(x, "street")
    b = who(o, "boss")["beats"]
    assert b["L"][-1][1] and "R" not in b
    assert all(p["at"][0] <= o["wall"]["x"] - 3.4 for p in o["props"] if p["kind"] == "crowd")      # the guests don't hide it


def test_beside_somebody_buried_nobody_is_moved_into_the_boxes():
    made = {"cast": [{"who": "neighbor", "at": [1.0, -1.1], "turn": -44, "does": "stand"}, {"who": "gus", "at": [0, -.1], "turn": 0, "does": "stand"}]}
    from builder import basics
    for buried, y in (("gus", -1.1), (None, .4)):
        m = {"camera": {"move": "still"}, "cast": [dict(c, at=[*c["at"]]) for c in made["cast"]]}
        basics.aside(m, {"fix": {"front": ["neighbor"]}, "buried": buried, "cast": [], "action": []})
        assert m["cast"][0]["at"][1] == y


def test_gus_sees_the_door_shut_behind_her_and_she_has_no_idea():
    door = {"kind": "door", "spot": "wall"}
    people = [person("neighbor", "right"), person("gus", "left", "gasp")]
    swing = [{"who": "neighbor", "do": "close", "to": "door", "ends": "swings shut behind her back"}]
    for shows, calm in (("The door is shut, she hasn't noticed, and Gus is horrified.", True), ("The door is shut and Gus stares at it.", False)):
        x = carry(shot("She comes out,", people, "opens the door", doer="neighbor", acts=[{"who": "neighbor", "do": "open", "to": "door"}], things=[door]),
                  shot("and her door clicks shut behind her.", people, "lets her door swing shut behind her back", doer="neighbor", acts=swing, things=[door]) | {"shows": shows}, place="street")[1]
        o = drawn(x, "street")
        assert who(o, "gus")["beats"]["look"][-1][1] != "camera"
        assert ("R" in who(o, "neighbor")["beats"]) is not calm


def test_what_falls_out_of_the_hoodie_isnt_pulled_out():
    hid = [{"who": "gus", "do": "hide", "what": "remote", "ends": "under the hoodie"}]
    x = carry(shot("You hide the remote.", [person("gus", "middle", holds="remote")], "hides the remote under his hoodie", doer="gus", acts=hid),
              shot("And the remote falls out of your hoodie.", [person("gus", "middle", "kneel")], "drops the remote out of the bottom of his hoodie", doer="gus", acts=[{"who": "gus", "do": "drop", "what": "remote", "ends": "falls out of the hoodie"}]))[1]
    o = drawn(x, "living_room")
    b = who(o, "gus")["beats"]
    assert all(abs(k[1]["b"][0]) > .4 for s in "RL" for k in b[s] if k[1]) and b["look"][-1][1] != "camera"
    assert [e["do"] for e in next(q for q in o["objects"] if q["kind"] == "remote")["events"]][-1] == "rest"


def test_cookies_are_shoveled_with_both_hands():
    x, = carry(shot("you inhale the whole thing.", [person("gus", "middle", holds="cookie")], "shovels the cookies into his mouth with both hands", "the cookies in his hands and at his mouth", doer="gus", acts=[{"who": "gus", "do": "eat", "what": "cookie"}]))
    o = drawn(x, "living_room")
    assert {e["hand"] for q in o["objects"] if q["kind"] == "cookie" for e in q["events"] if e["do"] == "held"} == {"R", "L"}
    assert {"R", "L"} <= set(who(o, "gus")["beats"])


def test_he_cheers_on_his_knees_when_he_kneels():
    x, = carry(shot("but you won!", [person("gus", "middle", "victory")], "throws both arms up in victory", doer="gus", acts=[]) | {"shows": "He kneels there like a champion, arms high."})
    g = who(drawn(x, "street"), "gus")
    assert g["does"] == "kneel" and g["beats"]["R"][-1][1]["b"][2] > 1.5


def test_who_walks_in_ends_up_turned_to_us():
    x, = carry(shot("In comes her mom.", [person("neighbor", "right", "walk", facing="left"), person("gus", "left")], "walks in with her suitcase", doer="neighbor", acts=[]))
    c = who(drawn(x, "living_room"), "neighbor")
    assert abs(c["beats"]["root"][-1][3]) < 30 and c["looks"][-1][1] == "camera"


def test_he_freezes_with_his_ear_on_the_box_and_his_eyes_stay_open():
    _, x = carry(shot("so you lift it,", [person("gus", "middle", holds="parcel")], "picks up the parcel", acts=[{"who": "gus", "do": "pick up", "what": "parcel"}]),
                 shot("and it jingles.", [person("gus", "middle", "kneel", holds="parcel", mood="shocked")], "listens with his ear pressed against the parcel", "his ear against the side of the closed parcel", doer="gus", acts=[]), place="street")
    g = who(drawn(x | {"shows": "He freezes, mortified."}, "street"), "gus")
    assert "then" not in g and g["mood"] == "disbelief" and g["beats"]["cock"][-1][1] < 0      # the head tips to the box, and the mouth is shut


def test_whoever_the_words_say_offers_something_is_not_left_out_for_a_scream():
    people = [person("brother", "right", holds="bucket"), person("gus", "left")]
    offer = [{"who": "brother", "do": "offer", "what": "bucket", "to": "gus", "word": "offers"}]
    for say, near in (("He offers ice, so you scream,", False), ("So you scream,", True)):
        x = acted.meant(shot(say, people, "screams with his mouth wide open", doer="gus", acts=offer) | {"must": {"people": ["gus"]}})
        assert bool(x.get("by_face")) is near


def test_the_plate_on_the_table_gets_empty_right_under_him():
    x, = carry(shot("you inhale the whole thing.", [person("gus", "middle", holds="cookie")], "shovels the cookies into his mouth with both hands", "the cookies in his hands", doer="gus", things=[{"kind": "empty plate", "spot": "table", "size": 1.3}],
                    acts=[{"who": "gus", "do": "eat", "what": "cookie"}]) | {"shows": "Gus is bent over the plate of cookies on the table. Then: The plate is empty."})
    o = drawn(x, "living_room")
    plate = next(p for p in o["props"] if p["kind"] == "empty plate")["at"]
    there = [q for q in o["objects"] if q["kind"] == "cookie" and abs(q["at"][0] - plate[0]) < .3 and q["at"][2] > .3]
    assert len(there) == 5 and all(q["events"][-1]["left"] == 0 for q in there)
    assert abs(who(o, "gus")["beats"]["root"][0][1] - plate[0]) < .1


def test_smoke_comes_out_at_the_door_when_the_window_isnt_seen():
    x, = carry(shot("and you're locked out,", [person("gus", "middle")], "shoves his shut front door with his shoulder", doer="gus", things=[{"kind": "smoke", "spot": "window", "size": 2.0}], acts=[{"who": "gus", "do": "push", "to": "door", "ends": "shakes"}]), place="street")
    o = drawn(x, "street")
    assert any(p["kind"] == "smoke" and abs(p["at"][0] - o["wall"]["x"]) < 1.2 for p in o["props"])
    out, = carry(shot("Forty guests come out,", [person("boss", "right"), person("gus", "left")], "opens the door", doer="boss", things=[{"kind": "smoke", "spot": "window", "size": 2.0}], acts=[{"who": "boss", "do": "open", "to": "door"}]), place="street")
    o = drawn(out, "street")
    assert not any(p["kind"] == "smoke" and abs(p["at"][0] - o["wall"]["x"]) < .7 for p in o["props"])      # it isn't the boss's house that burns


def test_a_shoulder_against_the_door_is_seen_from_the_side():
    x, = carry(shot("and you're locked out,", [person("gus", "middle", "carry", holds="parcel")], "shoves his shut front door with his shoulder", "both arms around the parcel", doer="gus", acts=[{"who": "gus", "do": "push", "to": "door", "ends": "shakes"}]), place="street")
    o = drawn(x, "street")
    assert abs(o["camera"]["angle"]) > 45 and sum(e["do"] == "hit" for e in next(q for q in o["objects"] if q["kind"] == "door")["events"]) >= 2


# ------------------------------------------------------------------------------------------ cartoon 72, "You Get Jinxed While Your Cake Is on Fire"
FIRE = {"kind": "fire", "spot": "on couch", "size": 1.8}


def test_what_he_holds_out_to_the_fire_is_at_the_fire_and_in_his_hand():
    x, = carry(shot("hold the phone to the flames,", [person("gus", "right", "call", holds="phone")], "holds the phone out to the flames", "the phone in Gus's outstretched hand",
                    acts=[{"who": "gus", "do": "feel", "to": "couch"}], things=[FIRE]))
    assert x["holds_to"] == ["gus", "phone", "fire"] and not x["action"]
    o = drawn(x, "living_room")
    fire, gus = next(p for p in o["props"] if p["kind"] == "fire"), who(o, "gus")
    e, = thing(o, "phone")["events"]
    hand = gus["beats"][e["hand"]][-1][1]["w"]
    assert e["by"] == "gus" and .3 < action.math.dist(hand[:2], fire["at"][:2]) < .9 and "phone" not in gus["holds"]


def test_held_out_to_something_that_isnt_there_the_plans_own_act_stays():
    x, = carry(shot("hold the phone to the moon,", [person("gus", holds="phone")], "holds the phone out to the moon", acts=[{"who": "gus", "do": "feel", "to": "couch"}]))
    assert "holds_to" not in x and x["action"]


def test_a_fist_goes_up_and_the_phone_stays_in_the_other_hand():
    x, = carry(shot("he yells, finally, work,", [person("brother", holds="phone")], "punches his fist into the air", "the phone in the brother-in-law's other hand, he beams at the phone with his fist high"))
    o = drawn(x, "living_room")
    e, = thing(o, "phone")["events"]
    b = who(o, "brother")["beats"]
    fist = "L" if e["hand"] == "R" else "R"
    assert b[fist][-1][1]["b"][2] > 1.4 > 1.1 > b[e["hand"]][-1][1]["b"][2]


def test_what_is_in_the_fist_goes_up_with_it():
    x, = carry(shot("three dollars saved!", [person("gus", holds="money")], "thrusts three dollar bills up into the air in his fist", "the money in his raised fist"))
    assert x["action"][0]["own"] == "high"


def test_he_shakes_his_head_and_is_still_in_the_arms_that_carry_him():
    held = [{"who": "brother", "do": "carry", "to": "gus", "ends": "arms"}]
    _, b = carry(shot("getting carried to the bathroom like a baby.", [person("brother"), person("gus")], "carries Gus like a baby", "Gus across both arms", acts=held),
                 shot("You don't have to pee!", [person("brother"), person("gus", does="shake head")], "shakes his head wildly", "Gus lying across both of the brother-in-law's arms", acts=held, doer="gus"), place="bathroom")
    a, = b["action"]
    assert a["do"] == "carry" and a["kept"] and who(drawn(b, "bathroom"), "gus")["beats"]["ride"]


def test_soot_is_black_and_stays_until_another_day():
    a, b = carry(shot("You're alone, on your knees, black with soot,", [person("gus", does="kneel")], "kneels, black with soot", doer="gus"), shot("dying of good manners!", [person("gus", does="kneel")], "begs", doer="gus"))
    assert all(who(drawn(x, "living_room"), "gus").get("soot") and who(drawn(x, "living_room"), "gus")["mess"] >= .9 for x in (a, b))
    c, = carry(shot("and sauce is all over you.", [dict(person("gus"), mess=.6)], "looks down at himself"))
    assert "soot" not in who(drawn(c, "living_room"), "gus")


def test_both_hands_on_his_head():
    x, = carry(shot("and the couch is on fire.", [person("gus", does="scream")], "grabs his head with both hands", "both hands on his head"))
    b = who(drawn(x, "living_room"), "gus")["beats"]
    assert x["grabs_head"] == "gus" and all(b[s][-1][1]["b"][2] > 1.5 for s in "RL")


def test_a_burning_cake_isnt_put_in_his_hands():
    from builder import basics
    from tests.test_drawable import _seen
    cake, fire = {"kind": "cake", "spot": "left"}, {"kind": "fire", "spot": "left"}
    for things, fix in (([cake], {"bring": ["cake"]}), ([cake, fire], {})):
        x = shot("Your cake looks great", [person("gus", does="cheer")], "throws both arms up", things=things)
        found = basics.judge(x, drawn(x), {**_seen(), "": {"prop cake": {"in": 1, "free": 0, "size": .2}}}, [])
        assert [f for t, _, f in found if "the cake" in t] == [fix]


def test_the_side_that_shows_the_face_of_whoever_does_it():
    class S:
        cast = {"brother": {"turn": -78}, "gus": {"turn": 30}}
        rides, floor, turn = {}, {}, staticmethod(lambda w: S.cast[w]["turn"])
    assert action._faces_us(S, {"doer": "brother"}, 32) == -32 and action._faces_us(S, {"doer": "gus"}, 32) == 32 and action._faces_us(S, {"doer": "brother"}, -24) == -24


def test_he_sinks_to_his_knees_and_doesnt_stand_up_from_them():
    from builder import bodies
    x = dict(shot("You're alone, on your knees, black with soot,", [dict(person("gus"), next={"does": "to the knees", "mood": "sad", "word": "knees"})], "sinks to his knees"), body=None)
    y = shot("dying of good manners!", [person("gus", does="kneel")], "presses both hands over his mouth")
    a, b = bodies.carry([{"place": "living_room", "night": False, "shots": [x, y]}])[0]["shots"]
    assert a["cast"][0]["does"] == "kneel" and a["cast"][0]["next"] is None and not a["cast"][0].get("knelt") and b["cast"][0]["knelt"]


def test_what_the_story_has_him_wear_is_on_him_when_the_plan_forgot_it(monkeypatch):
    from builder import relations
    monkeypatch.setattr(relations, "worn_on", lambda k: "head" if k == "fire helmet" else None)
    x = acted.meant(dict(shot("Then the door crashes down,", [person("brother")], "breaks through the front door"), wears={"brother": "fire helmet"}), "living_room")
    assert x["cast"][0]["wears"] == "fire helmet"


def test_the_door_is_down_before_he_comes_through_it():
    x, = carry(shot("Then the front door crashes down flat,", [person("brother")], "breaks through the front door", acts=[{"who": "brother", "do": "break through", "to": "door"}]))
    o = drawn(x, "living_room")
    down = next(e["t"] for e in thing(o, "door")["events"] if e["do"] == "down")
    assert all(y > action.WALL_Y + .3 for t, _, y, *_ in who(o, "brother")["beats"]["root"] if t <= down + .25)


def test_out_of_the_door_with_his_eyes_on_the_phone_he_looks_at_it_first():
    def go(deed):
        x, = carry(shot("and runs out staring at his phone.", [person("brother", holds="phone")], deed, acts=[{"who": "brother", "do": "open", "to": "door", "way": "out"}]))
        x["action"] = [dict(a, way="out") for a in x["action"]]
        return who(drawn(x, "living_room"), "brother")["beats"]
    b = go("runs out with the phone before his eyes")
    assert abs(b["root"][0][3]) < 40 and abs(b["root"][-1][3]) > 90 and {"R", "L"} & set(b)


def test_hands_on_the_mouth_while_kneeling_are_before_it_and_not_inside_the_head():
    x, = carry(shot("and you can't argue,", [person("gus", does="kneel")], "clamps both hands over his own mouth", "both his hands on his mouth"), place="street")
    b = who(drawn(x, "street"), "gus")["beats"]
    assert all(-.32 < b[s][-1][1]["b"][1] < -.25 for s in "RL")


# ------------------------------------------------------------------------------------------ cartoon 73, "You Hide From the Doorbell and It Always Knows"
def test_flat_on_his_belly_he_hits_the_floor_and_still_lies_there_in_the_next_shot():
    a, b, c = carry(shot("but the second your belly lands,", [person("gus", does="trip")], "hits the floor flat with his belly", "his belly flat on the floor", acts=[{"who": "gus", "do": "fall onto", "to": "floor"}]),
                    shot("Shit, she saw that!", [person("gus", does="look around")], "looks around in panic", "his belly on the floor"),
                    shot("So you get up again.", [person("gus")], "stands up"))
    assert a["prone"] == {"gus": True} and b["prone"] == {"gus": False} and "prone" not in c and "down" not in b
    one, two = who(drawn(a, "living_room"), "gus"), who(drawn(b, "living_room"), "gus")
    assert one["beats"]["seat"]["tip"] == two["beats"]["seat"]["tip"] == 1.5 and one["beats"]["seat"]["t"] > .3 and two["beats"]["seat"]["t"] == 0
    assert "R" in two["beats"] and "down" not in two


def test_on_his_back_or_with_a_hand_on_his_belly_he_isnt_on_his_belly():
    a, b = carry(shot("Now you're flat in the basement,", [person("gus")], "lies flat on his back on the floor", "his back on the floor"), shot("and you're full.", [person("gus")], "puts a hand on his belly", "his hand on his belly"))
    assert "prone" not in a and "prone" not in b


def test_the_couch_he_pulls_over_himself_tips_over_from_where_it_stands():
    over = [{"who": None, "do": "land on", "what": "couch", "to": "gus"}]
    x, y = carry(shot("so you pull the couch over you,", [person("gus", does="pull")], "pulls the couch down on top of himself", "the couch on top of his body", acts=over),
                 shot("and the bell won't stop,", [person("gus", does="duck down")], "presses both hands over his ears", "his hands on his ears", acts=[{"who": "gus", "do": "feel", "to": "gus", "part": "ear"}]))
    o = drawn(x, "living_room")
    path = next(e for e in thing(o, "couch")["events"] if e["do"] == "drive")["path"]
    assert path[0][3] == 0 and path[-1][4] > 3 and who(o, "gus")["beats"]["seat"]["t"] == 0
    b = who(drawn(y, "living_room"), "gus")["beats"]
    assert all(b[s][-1][1]["w"][2] > .3 for s in "RL")


def test_frozen_with_shock_isnt_cold():
    from builder import bodies
    assert not bodies.SAYS["shiver"].search("He is frozen on the couch with huge eyes") and not bodies.SAYS["shiver"].search("she's frozen in place")
    assert bodies.SAYS["shiver"].search("Gus is frozen and blue") and bodies.SAYS["shiver"].search("you're freezing")


def test_a_basement_doesnt_make_it_night_upstairs():
    s = [{"place": p, "night": n, "shots": [shot("and then", [person("gus")])]} for p, n in (("living_room", False), ("basement", True), ("street", False))]
    assert [x["night"] for x in stage._evening(s)] == [False, True, False]
    s[1]["place"] = "kitchen"
    assert [x["night"] for x in stage._evening(s)] == [False, True, True]


def test_in_a_memory_the_cake_is_whole_and_nobody_has_stains():
    now = {"place": "living_room", "night": False, "shots": [dict(shot("You've eaten half the cake,", [person("gus", does="eat", holds="cake")], "stuffs cake into his mouth", acts=[{"who": "gus", "do": "eat", "what": "cake"}]), when="now")]}
    was = {"place": "living_room", "night": False, "shots": [dict(shot("When she brought it over,", [person("neighbor", holds="cake"), person("gus")], "", acts=[{"who": "neighbor", "do": "give", "what": "cake", "to": "gus"}]), when="earlier")]}
    now["shots"][0]["cast"][0]["mess"] = .4
    x = stage.carry([now, was])[1]["shots"][0]
    o = drawn(x, "living_room")
    assert not thing(o, "cake").get("left") and not who(o, "gus")["mess"]


def test_a_squashed_cake_is_flat_and_stays_flat():
    a, b = carry(shot("with cake on your head,", [dict(person("gus"), wears="cake")], "looks dazed", "the squashed cake on his head"), shot("and you scream.", [dict(person("gus", does="scream"), wears="cake")], "screams"))
    assert all(thing(drawn(x, "living_room"), "cake").get("squashed") for x in (a, b))


def test_the_bell_taken_down_comes_off_the_wall_into_his_hand(monkeypatch):
    bell = {"about": "a doorbell", "parts": [], "box": [.12, .05, .18], "held": True, "inside": True}
    monkeypatch.setattr(stage, "learned", lambda kind, real=stage.learned: {**real(kind), "doorbell": bell} if kind == "thing" else real(kind))
    refused = []
    assert action.tidy([{"who": "gus", "do": "pick up", "what": "doorbell"}], [person("gus")], [], "street", stage.places()["street"]["spots"], ("gus",), refused)[0]["what"] == "doorbell" and not refused
    x, = carry(shot("because you took it down to change the battery.", [person("gus")], "", "his hand on the doorbell", acts=[{"who": "gus", "do": "pick up", "what": "doorbell"}]), place="street")
    a = x["action"][0]
    assert (a["do"], a["to"]) == ("tear off", "door")
    o = drawn(x, "street")
    assert thing(o, "doorbell")["at"][2] > 1 and thing(o, "doorbell")["at"][0] > o["wall"]["x"] + .5


def test_flat_on_his_belly_his_head_snaps_up_from_the_floor():
    a, b = carry(shot("Then you trip flat on your belly,", [person("gus", does="trip")], "trips and hits the floor flat with his belly", "his belly flat on the floor"),
                 shot("and ding dong.", [person("gus", does="trip")], "snaps his head up", "his belly still on the floor"))
    look = who(drawn(b, "living_room"), "gus")["beats"]["look"]
    assert look[0][1] != "camera" and look[-1][1] == "camera" and not perform.lacks(b, "living_room")


def test_a_bell_in_his_hand_is_pressed_there_and_one_by_the_door_is_rung_there(monkeypatch):
    bell = {"about": "a doorbell", "parts": [], "box": [.12, .05, .18], "held": True, "inside": True}
    monkeypatch.setattr(stage, "learned", lambda kind, real=stage.learned: {**real(kind), "doorbell": bell} if kind == "thing" else real(kind))
    press = lambda: [{"who": "gus", "do": "press", "to": "doorbell"}]
    x, = carry(shot("you were putting a new battery in it,", [person("gus", holds="doorbell")], "presses a battery into the doorbell", "his thumb on the doorbell", acts=press()))
    y, = carry(shot("You ring the bell.", [person("gus")], "presses the doorbell", "his finger on the doorbell", acts=press()))
    assert x["action"][0]["to"] == "doorbell" and not x["action"][0].get("bell") and y["action"][0].get("bell")


# ------------------------------------------------------------------------------------------ cartoon 74, "You Passed Dave Twice and You're Already Out of Hellos"
def abed(say, deed, touch="Gus on the bed", acts=None, place="living_room", who_=None, things=(), **k):
    return shot(say, who_ or [person("gus")], deed, touch, acts=acts or [{"who": "gus", "do": "sit", "to": "bed"}], things=[{"kind": "bed", "spot": "middle"}, *things], **k)


def test_a_bed_somebody_sits_on_isnt_squashed():
    x, = carry(abed("You sit there.", "sits on the bed"))
    bed = thing(drawn(x, "living_room"), "bed")
    assert bed.get("flat") and "squashed" not in bed


def test_in_the_bed_he_sits_from_the_start_and_nobody_else_stands_in_it():
    x, = carry(abed("good morning, Dave,", "waves at the boss from the bed", who_=[person("gus"), person("boss", "right")]))
    o = drawn(x, "living_room")
    bed, boss = thing(o, "bed")["at"], who(o, "boss")["at"]
    assert who(o, "gus")["beats"]["seat"]["t"] == 0 and (abs(boss[0] - bed[0]) > 1.2 or abs(boss[1] - bed[1]) > .8)


def test_he_wakes_with_a_jolt():
    x, = carry(abed("because you wake up at five,", "sits bolt upright in the bed"))
    lean = who(drawn(x, "living_room"), "gus")["beats"]["lean"]
    assert lean[0][1] < -1 and lean[-1][1] == 0


def test_with_a_pillow_in_his_arms_he_sits_up_in_bed():
    x, = carry(abed("You hug your pillow,", "hugs the pillow with both arms", "both arms around the pillow", acts=[{"who": "gus", "do": "lie", "to": "bed"}, {"who": "gus", "do": "clutch", "what": "pillow"}]))
    gus = who(drawn(x, "living_room"), "gus")
    assert gus["beats"]["seat"]["kind"] == "sit" and not gus.get("bed")


def test_a_pillow_is_laid_down_when_the_words_need_his_hands():
    a, b, c = carry(abed("You hug your pillow,", "hugs the pillow with both arms", "both arms around the pillow", acts=[{"who": "gus", "do": "sit", "to": "bed"}, {"who": "gus", "do": "clutch", "what": "pillow"}]),
                    abed("so you look at it.", "looks at the pillow", "the pillow in his arms"), abed("you idiot!", "smacks his palm onto his forehead", "his palm on his forehead"))
    held = lambda x: next((w["held"] for w in x["world"] if w["kind"] == "pillow"), None)
    assert held(b) == "gus" and held(c) is None


def test_a_table_breaks_in_two_on_his_head_and_he_sits_between_the_halves_afterwards():
    table = [{"kind": "table", "spot": "front"}]
    a, b, c = carry(shot("There's one thing left to try,", [person("gus", "front")], "lifts the table above his head with both arms", "the table above his head", acts=[{"who": "gus", "do": "pick up", "what": "table"}], things=table),
                    shot("and it cracks in half,", [person("gus", "front")], "breaks the table in half with his head", "his head between the two halves", acts=[{"who": None, "do": "land on", "what": "table", "to": "gus", "ends": "breaks"}], things=table),
                    shot("and you're sitting in the middle, still awake.", [person("gus", "front", "sit")], "sits on the floor between the two table halves", "Gus on the floor", acts=[{"who": "gus", "do": "rub", "to": "gus", "part": "head"}], things=table))
    up, hit, after = (drawn(x, "living_room") for x in (a, b, c))
    assert max(r[1]["b"][2] for r in who(up, "gus")["beats"]["R"] if r[1] and "b" in r[1]) > 1.9
    assert not any(e["do"] == "held" for e in thing(hit, "table")["events"]) and any(e["do"] == "split" and e["t"] > 0 for e in thing(hit, "table")["events"])
    assert any(e["do"] == "split" and e["t"] < 0 for e in thing(after, "table")["events"]) and who(after, "gus")["beats"]["seat"]["at"][2] < .1


def test_a_finger_held_up_isnt_told_as_a_tap_on_the_chest():
    told = action.plan({"action": [{"who": "gus", "do": "tap", "to": "gus", "part": "chest", "own": "up", "what": None, "with": None, "ends": ""}]})
    assert "chest" not in told[0]["action"] and "finger" in told[0]["action"]


def test_he_shrugs_when_the_words_say_so():
    x, = carry(shot("You have run out of ways to greet Dave,", [person("gus"), person("boss", "right")], "shrugs helplessly at the boss with both arms spread", acts=[{"who": "gus", "do": "scratch", "to": "gus", "part": "head"}]))
    assert x["cast"][0]["does"] == "shrug" and not x["action"] and not perform.lacks(x, "living_room")


def test_a_whole_cake_is_eaten_up():
    x, = carry(shot("so you eat a whole cake,", [person("gus", does="eat", holds="cookie")], "eats the whole cake", "the cake in his hands", things=[{"kind": "cake", "spot": "in front of face"}]))
    assert any(e["do"] == "bite" and e["left"] == 0 for e in thing(drawn(x, "living_room"), "cake")["events"])


def letter(who="wife", text="BANK", do="tear off", **k):
    return {"who": who, "do": do, "what": "notice", "to": None, "text": text, **k}


def the_letter():
    two = lambda **k: [dict(person("wife", "left"), **k), person("gus", "right")]      # noqa: E731
    return carry(shot("She sticks a bank letter on your chest,", two(), "sticks the letter onto Gus's chest", "her palm on the letter", acts=[letter(do="attach", to="gus")]),
                 shot("She pulls the letter off your chest,", two(), "pulls the letter off Gus's chest", "her hand on the letter", acts=[letter()]),
                 shot("turns it around, and it says, you owe zero dollars.", two(holds="notice", text="YOU OWE $0"), "holds up the letter", "the letter in her hand", acts=[letter(do="offer", to="gus", text="YOU OWE $0")]),
                 shot("that's what we owe on the house.", two(holds="notice", text="YOU OWE $0"), "points at the letter with her free hand", "the letter in her other hand", acts=[{"who": "wife", "do": "poke", "to": "notice"}]))


def test_a_letter_pulled_off_his_chest_is_one_letter_with_its_other_side_in_her_hand():
    rows = the_letter()
    for x in rows[2:]:
        assert not x.get("worn")
        sheets = [w for w in x["world"] if w["kind"] in ("notice", "paper")]
        assert [(w["held"], w["on"], w["text"]) for w in sheets] == [("wife", None, "YOU OWE $0")]


def test_who_points_at_the_page_in_their_own_hand_shows_it_to_us():
    x = the_letter()[3]
    assert x["shows_page"] == "wife" and not x["action"]
    o = drawn(x, "living_room")
    wife = who(o, "wife")
    assert abs(wife["turn"]) < 20 and {"R", "L"} <= set(wife["beats"]) and thing(o, "notice")["events"][0]["yaw"] == 0


def test_a_hammer_goes_down_before_both_hands_go_to_the_head():
    a, b = carry(shot("You hold the hammer,", [dict(person("gus"), holds="hammer")], "holds the hammer", "the hammer in his hand"), shot("Oh, shit,", [person("gus")], "grabs his head with both hands", "both his hands on his head"))
    assert b["grabs_head"] == "gus" and not any(w.get("held") for w in b.get("world") or [])


def test_a_wink_shuts_one_eye():
    x, = carry(dict(shot("and she says it with a wink,", [person("wife", "left"), person("gus", "right")], "winks at Gus"), doer="wife"))
    o = drawn(x, "living_room")
    assert who(o, "wife")["winks"][1] > who(o, "wife")["winks"][0] and not who(o, "gus").get("winks")


def smashed():
    hit = [{"who": "gus", "do": "smash", "to": "wall", "with": "hammer", "ends": "breaks"}]
    return carry(shot("You hammer a hole in the wall.", [dict(person("gus"), holds="hammer")], "smashes the wall with the hammer", "the hammer in the wall", acts=hit),
                 shot("Every wall's smashed but one,", [dict(person("gus"), holds="hammer")], "smashes another wall with the hammer", "the hammer in the wall", acts=hit),
                 shot("and the ceiling's sagging.", [person("gus")], "looks up at the sagging ceiling", things=[{"kind": "beam", "spot": "middle"}]),
                 shot("Then you knock on the last wall,", [person("gus")], "knocks on the last wall", "his knuckles on the wall", acts=[{"who": "gus", "do": "knock on", "to": "wall"}]),
                 shot("you beautiful woman,", [person("gus")], "hugs the wall with both arms spread", "his arms on the wall"))


def test_every_wall_smashed_is_more_than_one_hole_and_the_last_wall_has_none():
    first, every, _, last, hug = (drawn(x, "living_room") for x in smashed())
    holes = lambda o: sum(q["kind"] == "hole" for q in o["objects"])      # noqa: E731
    assert holes(first) == 1 and holes(every) > 2 and holes(last) == 0 and holes(hug) == 0


def test_a_sagging_ceiling_hangs_over_him_and_stays():
    rows = smashed()
    low, later = drawn(rows[2], "living_room"), drawn(rows[3], "living_room")
    assert low["ceiling_sags"]["now"] and not later["ceiling_sags"]["now"] and "ceiling_sags" not in drawn(rows[1], "living_room")
    assert not any(p["kind"] == "beam" for p in low["props"])


def test_who_hugs_the_wall_stands_at_it_with_both_hands_on_it():
    gus = who(drawn(smashed()[4], "living_room"), "gus")
    hands = [gus["beats"][s][-1][1]["w"] for s in "RL"]
    assert gus["beats"]["root"][-1][2] > .5 and all(h[1] > .85 for h in hands) and abs(hands[0][0] - hands[1][0]) > 1


def test_just_any_one_wall_keeps_its_hole():
    a, b = carry(shot("You hammer a hole in the wall.", [dict(person("gus"), holds="hammer")], "smashes the wall", "the hammer in the wall", acts=[{"who": "gus", "do": "smash", "to": "wall", "with": "hammer", "ends": "breaks"}]),
                 shot("That's one wall down.", [person("gus")], "looks at the hole"))
    assert not b.get("whole_wall")


def test_the_tv_flies_out_of_the_window_and_its_cupboard_stays():
    a, b = carry(shot("Out goes the TV,", [person("gus")], "throws the TV out of the window", "both his hands on the TV", acts=[{"who": "gus", "do": "throw", "what": "tv", "to": "window", "ends": "flies"}]), shot("and you sit down.", [person("gus")], "looks at the window"))
    o = drawn(a, "living_room")
    sets = {q["bare"]: q for q in o["objects"] if q["kind"] == "tv"}
    fly = next(e for e in sets["set"]["events"] if e["do"] == "fly")
    assert fly["land"][1] > 3 and not sets["cupboard"]["events"] and any(e["do"] == "break" for e in thing(o, "window")["events"])
    assert not any(w["kind"] == "tv" for w in b["world"])


def test_cushions_fly_when_he_digs_through_the_couch():
    x, = carry(shot("You dig through the couch,", [person("gus")], "digs through the couch with both hands", "both his hands deep in the couch", acts=[{"who": "gus", "do": "search", "to": "couch"}]))
    assert sum(q["kind"] == "pillow" for q in drawn(x, "living_room")["objects"]) == 3


def test_white_dust_is_on_him_and_not_a_cloud_beside_him():
    x, = carry(shot("you're wiping white dust off you,", [person("gus")], "wipes the white dust off his chest", "his hand on his chest", acts=[{"who": "gus", "do": "wipe", "to": "gus", "part": "chest"}], things=[{"kind": "smoke", "spot": "left"}]))
    o = drawn(x, "living_room")
    assert who(o, "gus")["dusty"] and not any(p["kind"] == "smoke" for p in o["props"])


# ---------------------------------------------------------------------------- cartoon 77: the sentence is right, the order asks for something else
NOTE = {"kind": "notice", "spot": "wall", "size": 1.0, "text": "CAKE"}
TAPED = {"who": "gus", "do": "attach", "what": "notice", "to": "door", "text": "CAKE"}


def test_a_body_move_in_the_sentence_wins_over_an_act_nobody_told():
    x, = carry(shot("and wow, she's throwing shit now.", [person("gus", does="duck down", holds="paper")], "ducks down with his whole body", "the paper in his hand",
                    acts=[{"who": "gus", "do": "throw", "what": "paper", "to": "wall"}]), place="kitchen")
    assert not x["action"] and who(drawn(x), "gus")["does"] == "duck down"


def test_a_second_thing_in_the_sentence_keeps_its_act():
    x, = carry(shot("so you throw yourself on the floor,", [person("gus", does="fall")], "flings his arms up and drops flat on his back on the floor", acts=[{"who": "gus", "do": "fall onto", "to": "floor"}]))
    assert [a["do"] for a in x["action"]] == ["fall onto"]


def test_who_dozed_off_sitting_sits_there_asleep_and_she_stands():
    on = "gus sitting on the couch"
    a, b = carry(shot("are you asleep,", [person("gus", "middle", "sleep"), person("wife", "right", "scream")], "screams at him", on, acts=[]),
                 dict(shot("say sorry,", [person("wife", "left", "point"), person("gus", "middle", "sit")], "points at her husband", on, acts=[]), shows="The wife stands in front of Gus, who sits on the couch."))
    o = drawn(a, "living_room")
    assert who(o, "gus")["beats"]["seat"]["kind"] == "sit" and who(o, "gus")["beats"]["asleep"]
    assert "seat" not in (who(drawn(b, "living_room"), "wife").get("beats") or {})


def test_what_hangs_on_the_door_is_there_whenever_the_door_is():
    a, b = carry(shot("You tape up a note,", [person("gus", holds="notice")], "tapes the note to the door", acts=[TAPED], things=[DOOR]), shot("Still nothing,", [person("gus", does="lean in")], "leans in", things=[DOOR]))
    assert "notice" in {w["kind"] for w in b["world"]}
    o = drawn(b, "living_room")
    assert thing(o, "notice")["taped"] and abs(who(o, "gus")["at"][0] - o["wall"]["x"]) > .7


def test_the_front_door_is_another_door_and_the_notes_wait_on_the_first():
    a, b, c = carry(shot("You tape up a note,", [person("gus", holds="notice")], "tapes the note to the bedroom door", acts=[TAPED], things=[DOOR]),
                    shot("in walks your wife,", [person("wife")], "opens the front door with her hand", acts=[{"who": "wife", "do": "open", "to": "door"}], things=[DOOR]),
                    shot("but the bedroom is empty,", [person("gus")], "pushes the bedroom door open with his hand", acts=[{"who": "gus", "do": "push", "to": "door", "ends": "opens"}], things=[DOOR]))
    kinds = lambda x: {w["kind"] for w in x["world"]}      # noqa: E731
    assert "notice" not in kinds(b) and "notice" in kinds(c)
    o = drawn(c, "living_room")
    assert [e for e in thing(o, "door")["events"] if e["do"] == "open"] and o["wall"]["inner"] and thing(o, "notice")["events"][-1]["rot"][2] > 1


def test_an_ear_on_the_door_shows_the_face_and_tips_the_head():
    x, = carry(shot("Not a sound,", [person("gus")], "presses his ear against the door", "his ear on the door", acts=[{"who": "gus", "do": "lean on", "to": "door"}], things=[DOOR]))
    g = who(drawn(x, "living_room"), "gus")
    assert x["ear_on"] == "gus" and abs(g["beats"]["root"][-1][3]) < 45 and g["beats"]["cock"][-1][1]


def test_the_sun_comes_up_in_the_window_and_stays_up():
    from builder import lasting
    sun = {"kind": "rising sun", "spot": "back", "size": 1.0}
    rows = [{"place": "living_room", "night": False, "shots": [shot("The sky turns pink,", [person("gus")], "turns his head toward the rising sun", things=[sun])]},
            {"place": "living_room", "night": False, "shots": [shot("You're free!", [person("gus")], "smiles")]}]
    a, b = (s["shots"][0] for s in lasting.daybreak(rows))
    assert a["dawn"] and b["dawn"] and not a["things"] and a["to_window"]


def test_wedding_papers_are_no_wedding():
    assert not stage.BRIDE.search("I never mailed the wedding papers") and stage.BRIDE.search("at your own wedding")


def test_fear_makes_him_tremble_and_not_freeze():
    from builder import bodies
    body = lambda say: bodies.carry([{"place": "living_room", "shots": [dict(shot(say, [dict(person("gus"), mood="scared")], "shivers"), shows="his whole body shivers")]}])[0]["shots"][0]["cast"][0]["body"]      # noqa: E731
    assert "tremble" in body("so she's really mad,") and "shiver" in body("in the freezing cold,")


def test_who_drops_asleep_has_the_eyes_shut_in_front_of_the_table():
    x, = carry(shot("You drop flat on your back, fast asleep.", [person("gus", does="fall"), person("wife", "right")], "drops backward flat onto his back", "his back flat on the floor", acts=[{"who": "gus", "do": "fall onto", "to": "floor"}]))
    g = who(drawn(x, "living_room"), "gus")
    assert g["then"][0] == "yawning" and g["at"][1] < -.6


# ------------------------------------------------------------------------------------------ cartoon 80: a window, its sill, and a plate like a trophy
WINDOW = {"kind": "window", "spot": "middle", "size": 1.0}
STUCK = {"who": "gus", "do": "get stuck", "to": "window"}


def test_stuck_in_the_window_he_reaches_from_there_and_doesnt_walk_over():
    a, b = carry(shot("You're stuck in the window,", [person("gus")], "gets stuck halfway through the window", acts=[STUCK], things=[WINDOW]),
                 shot("You beg her,", [person("gus"), person("wife", "left")], "stretches both arms out to his wife, begging", acts=[STUCK, {"who": "gus", "do": "shake", "to": "wife"}], things=[WINDOW]))
    g = who(drawn(b, "living_room"), "gus")
    assert [q for q in b["action"] if q["do"] == "get stuck"][0]["kept"] and g["beats"]["seat"]["t"] == 0
    assert len(g["beats"]["root"]) == 1 and g["beats"]["R"][-1][1]["w"][1] < .2


def test_pulled_out_of_the_window_he_is_out_of_it():
    a, b, c = carry(shot("You're stuck in the window,", [person("gus")], "gets stuck halfway through the window", acts=[STUCK], things=[WINDOW]),
                    shot("so she drags you out by the arm,", [person("gus"), person("wife", "left")], "drags Gus out of the window by his arm", acts=[STUCK, {"who": "wife", "do": "drag", "to": "gus"}], things=[WINDOW], doer="wife"),
                    shot("You're a genius,", [person("gus", does="victory")], "pumps his fist in the air"))
    g = who(drawn(b, "living_room"), "gus")
    assert g["beats"]["seat"]["until"] and g["beats"]["root"][-1][2] < .2
    assert not [q for q in c["action"] if q["do"] == "get stuck"]


def test_seen_from_the_street_both_legs_hang_down_the_wall():
    x, = carry(shot("and get stuck halfway.", [person("gus")], "gets stuck halfway through the window, headfirst", acts=[dict(STUCK, ends="legs")], things=[WINDOW]), place="street")
    o = drawn(x, "street")
    assert who(o, "gus")["beats"]["seat"]["sag"] > 1 and o["wall"]["legs"]


def test_what_is_put_on_the_window_stands_on_its_sill():
    a, b = carry(shot("She puts the cookie up", [person("wife", holds="cookie")], "puts the cookie on the windowsill", acts=[{"who": "wife", "do": "attach", "what": "cookie", "to": "window"}], things=[WINDOW], doer="wife"),
                 shot("so you lunge for it,", [person("gus")], "lunges toward the cookie on the windowsill", acts=[{"who": "gus", "do": "push", "to": "window"}], things=[WINDOW]))
    there = thing(drawn(a, "living_room"), "cookie")["events"][-1]["at"]
    o = drawn(b, "living_room")
    assert .95 < there[2] < 1.2 and thing(o, "cookie")["at"] == there
    assert abs(who(o, "gus")["beats"]["R"][-1][1]["w"][0] - there[0]) < .35 and who(o, "gus")["beats"]["lean"][-1][1] > .3


def test_he_hops_to_the_window_and_hammers_on_the_door_with_both_fists():
    x, = carry(shot("You hop to the window,", [person("gus", does="hop")], "hops to the window with his knees together", acts=[{"who": "gus", "do": "open", "to": "window"}], things=[WINDOW]), place="street")
    b = who(drawn(x, "street"), "gus")["beats"]
    assert b["hops"] and abs(b["root"][0][1] - b["root"][-1][1]) > 1
    x, = carry(shot("so you bang on the door,", [person("gus")], "bangs on the front door with both fists", acts=[{"who": "gus", "do": "bang on", "to": "door"}], things=[DOOR]), place="street")
    b = who(drawn(x, "street"), "gus")["beats"]
    assert all(max(q[1]["w"][2] for q in b[s] if q[1]) - min(q[1]["w"][2] for q in b[s] if q[1]) > .3 for s in "RL")


def test_a_plate_goes_up_like_a_trophy_and_crumbs_fall_out_of_it():
    a, b = carry(shot("You hoist it like a trophy,", [person("gus", holds="pan")], "hoists the pan over his head with both hands", "both his hands on the pan", acts=[{"who": "gus", "do": "clutch", "what": "pan"}]),
                 dict(shot("and crumbs rain down on your face.", [person("gus", holds="pan")], "turns his face up into the falling crumbs", acts=[{"who": "gus", "do": "clutch", "what": "pan"}]), shows="Gus holds the pan over his head with both hands. Then: crumbs fall from it."))
    o = drawn(b, "living_room")
    assert all(who(drawn(x, "living_room"), "gus")["beats"][s][-1][1]["b"][2] > 1.8 for x in (a, b) for s in "RL")
    assert [p for p in o["props"] if p["kind"] == "splash" and p.get("fine")]


def test_on_his_backside_he_sits():
    x, = carry(shot("right into the street.", [person("gus")], "lands on his backside in the street", acts=[{"who": "gus", "do": "fall onto", "to": "floor"}]), place="street")
    seat = who(drawn(x, "street"), "gus")["beats"]["seat"]
    assert seat["kind"] == "sit" and seat["drop"][2] > 1


def test_did_you_eat_them_is_a_finger_at_her():
    x, = carry(shot("Did you eat all my cookies?", [person("gus", does="eat"), person("wife", "left")], "points at the crumbs on his wife's sweater", acts=[]))
    assert [a for a in x["action"] if a.get("aims_at") == "at wife"]


def test_the_one_who_watches_stands_aside_and_leaves_room():
    wipe = {"who": "wife", "do": "wipe", "to": "wife", "part": "chest"}
    x, = carry(shot("The crumbs are all down her sweater.", [person("wife", "middle"), person("gus", "right")], "wipes the crumbs off her sweater", acts=[wipe]))
    o = drawn(x, "living_room")
    assert who(o, "gus")["at"][1] > 0 and who(o, "gus")["at"][0] - who(o, "wife")["at"][0] > 1.1


# ------------------------------------------------------------------------------------------ what stories 78 and 79 were dropped for
def test_a_crack_runs_up_the_wall_and_stays_there_and_spits_the_water_back():
    a, b, c = carry(shot("and a crack runs up to the goddamn ceiling.", [person("gus", "left", "startle")], "jumps back from the wall"),
                    shot("You stare at the crack,", [person("gus", "left")], "stares at the crack"),
                    shot("then it spits the whole bucketful back out.", [person("gus", "left", "startle")], "gets soaked by the water"))
    assert [x["cracks"] for x in (a, b, c)] == ["new", "seen", "seen"]
    o = [drawn(x, "living_room") for x in (a, b, c)]
    assert all(q["wall"]["kind"] == "wall" for q in o) and o[0]["wall_crack"]["t"] and o[1]["wall_crack"]["t"] is None
    assert abs(who(o[0], "gus")["at"][0] - o[0]["wall_crack"]["x"]) > .8 and [p for p in o[2]["props"] if p.get("fat")]


def test_no_crack_for_a_back_or_a_floor():
    for say in ("Your back cracks.", "A crack runs across the floor.", "You crack up."):
        x, = carry(shot(say, [person("gus")], "stands there"))
        assert not x.get("cracks")


def test_the_stack_that_buries_him_lies_on_him():
    a, b = carry(shot("It slaps back so hard the whole stack buries you.", [person("gus")], "stands in front of the boxes", things=[{"kind": "boxes", "spot": "middle"}]),
                 shot("You lie there.", [person("gus")], "lies there and blinks"))
    assert [(y["do"], y["to"]) for y in a["action"]] == [("land on", "gus")]
    for x in (a, b):
        o = drawn(x, "living_room")
        assert who(o, "gus")["beats"]["seat"]["tip"] == 1.5 and len([p for p in o["objects"] if p["kind"] == "parcel"]) >= 9


def test_what_lands_on_his_back_lies_on_it():
    land = {"who": None, "do": "land on", "what": "parcel", "to": "gus"}
    a, b = (carry(shot(say, [person("gus")], "goes down", acts=[land]), place="street")[0] for say in ("and it lands on your back.", "and it lands on your head."))
    assert who(drawn(a, "street"), "gus")["beats"]["seat"]["tip"] == 1.5 and "seat" not in (who(drawn(b, "street"), "gus").get("beats") or {})


def test_nobody_with_a_hammer_stands_before_who_looks_out_of_the_hole():
    x, = carry(shot("Out comes a head.", [person("gus", holds="hammer"), person("neighbor")], "stares", acts=[{"who": "neighbor", "do": "peek out", "to": "hole"}]))
    o = drawn(x, "living_room")
    assert abs(who(o, "gus")["at"][0] - o["wall"]["x"]) > 1.2


# ------------------------------------------------------------------------------------------ cartoon 81: a broken chair, a bucket, a puddle, a couch on one end
CHAIR = [{"kind": "chair", "spot": "middle"}]


def test_a_chair_gives_way_and_what_is_left_of_it_stays():
    a, b = carry(shot("the chair gives out under her,", [person("wife")], "crashes through the chair", acts=[{"who": "wife", "do": "fall onto", "to": "chair", "ends": "breaks"}], things=CHAIR, doer="wife"),
                 dict(shot("You're not forgiven,", [person("wife", does="point"), person("gus", "right")], "points at the broken chair with her stretched arm", things=CHAIR, doer="wife"), shows="The wife stands facing gus, the broken chair between them."))
    o = drawn(a, "living_room")
    assert who(o, "wife")["beats"]["seat"]["kind"] == "sit" and [e for e in thing(o, "chair")["events"] if e["do"] == "break"]
    o = drawn(b, "living_room")
    assert thing(o, "chair").get("broken") and "seat" not in who(o, "wife")["beats"]
    assert (who(o, "wife")["beats"]["root"][-1][1] - thing(o, "chair")["at"][0]) * (who(o, "gus")["at"][0] - thing(o, "chair")["at"][0]) < 0      # one on either side of it


def test_a_bucket_goes_on_top_of_the_door_then_on_his_head_then_off():
    a, b, c = carry(shot("She puts a bucket on top of the door.", [person("wife", holds="bucket")], "balances the bucket on top of the door", acts=[{"who": "wife", "do": "attach", "what": "bucket", "to": "door"}], things=[DOOR], doer="wife"),
                    shot("It lands on your head.", [person("gus")], "gets the bucket upside down on his head", acts=[{"who": None, "do": "land on", "what": "bucket", "to": "gus"}], things=[DOOR]),
                    shot("You pull it off.", [person("gus")], "pulls the bucket off his head", acts=[{"who": "gus", "do": "tear off", "what": "bucket", "part": "head"}]))
    o = [drawn(x, "living_room") for x in (a, b, c)]
    assert thing(o[0], "bucket")["events"][-1]["at"][2] > 2.1
    assert thing(o[1], "bucket")["events"][-1]["do"] == "worn"
    assert who(o[2], "gus")["beats"]["R"][-1] and [e for e in thing(o[2], "bucket")["events"] if e["do"] == "held"]


def test_one_bucket_is_a_puddle_and_a_flood_stays_a_flood():
    x = {"say": "", "things": [{"kind": "flood", "spot": "middle", "size": .5}]}
    made = lambda say: acted.puddles([{"shots": [dict(x, say=say)]}])[0]["shots"][0]["things"][0]["kind"]      # noqa: E731
    assert made("The bucket spills.") == "stain" and made("The bucket can't stop it, the kitchen floods.") == "flood"


def test_a_couch_on_one_end_stays_up_and_one_that_is_dropped_on_him_does_not():
    lift = {"who": "gus", "do": "pick up", "what": "couch"}
    a, b = carry(shot("You tip the couch up,", [person("gus")], "tips the couch up on one end", acts=[lift]), shot("and look under it.", [person("gus")], "looks at the floor"))
    assert a["tipped"] == {"who": "gus", "new": True} and b["tipped"]["new"] is False
    ends = [thing(drawn(x, "living_room"), "couch")["events"][0]["path"] for x in (a, b)]
    assert ends[0][0][3] < .1 and ends[0][-1][4] == ends[1][0][4] != 0
    x, = carry(shot("He lifts the couch up on its side and drops it on you.", [person("gus"), person("neighbor", "left")], "lies under it", acts=[dict(lift, who="neighbor"), {"who": "neighbor", "do": "land on", "what": "couch", "to": "gus"}]))
    assert not x.get("tipped")


def test_who_slips_in_the_puddle_loses_both_feet():
    x, = carry(shot("You slip in the puddle,", [person("gus")], "slips in the puddle"))
    assert x["slides_off"] == "gus"
    for say in ("He slips back into the house.", "You slip your feet into your slippers.", "She slips on her shoes."):
        assert not carry(shot(say, [person("gus")], "stands there"))[0].get("slides_off"), say


def test_who_went_through_the_floor_comes_down_from_the_ceiling():
    rows = stage.carry([{"place": "living_room", "night": False, "shots": [shot("The floor gives way.", [person("gus")], "falls through the floor", acts=[{"who": "gus", "do": "fall through", "to": "floor"}])]},
                        {"place": "basement", "night": False, "shots": [shot("You land at her feet,", [person("gus"), person("wife", "right")], "lands flat on his belly")]}])
    x = rows[1]["shots"][0]
    assert x["drops_in"] == "gus" and who(drawn(x, "basement"), "gus")["beats"]["seat"]["drop"][2] > 2


def test_who_sat_on_the_floor_sits_there_already_and_is_pointed_at():
    a, b, c = carry(shot("She laughs.", [person("wife", does="sit"), person("gus", "left")], "stares"), shot("Except she laughed first,", [person("wife", does="sit"), person("gus", "left", "point")], "points at his laughing wife with a stretched arm", doer="gus"),
                    shot("She gets up.", [person("wife", does="stand"), person("gus", "left")], "stares"), place="basement")
    sat = [next(q for q in x["cast"] if q["who"] == "wife").get("sat") for x in (a, b, c)]
    assert sat == [None, True, None]
    o = drawn(b, "basement")
    assert who(o, "wife")["does"] == "sit" and who(o, "wife")["sat"] and who(o, "gus")["beats"]["L"][-1][1]["w"][0] > who(o, "gus")["beats"]["root"][-1][1]


# ------------------------------------------------------------------------------------------ cartoon 82
def test_smoke_comes_off_an_angry_head_until_he_calms_down():
    from builder import bodies
    rows = carry(*(shot(say, [person("gus")], "smiles stiffly") for say in ("Your head starts to smoke.", "I'm fine!", "Then you calm down.")))
    assert [(x["cast"][0].get("body") or {}).get("fume") for x in rows] == [1.0, bodies.LATER, None]
    o = drawn(rows[0], "living_room")
    assert who(o, "gus")["body"]["fume"] == 1.0
    for say in ("You smoke a turkey.", "Smoke comes out of the oven.", "Steam comes off the soup."):
        assert not carry(shot(say, [person("gus")], "stands there"))[0]["cast"][0].get("body"), say
    assert "fume" in bodies.menu() and bodies.tidy(["fume"]) == ["fume"]


def test_the_head_that_smokes_is_the_one_the_words_name_and_water_puts_it_out():
    pour = {"who": "gus", "do": "pour", "what": "bucket", "to": "gus", "part": "head"}
    a, b, c = carry(shot("Your wife sets a pan on your smoking head.", [person("wife", "left"), person("gus")], "stares", things=[{"kind": "smoke", "spot": "air"}]),
                    shot("You dump a bucket of water over your head,", [person("gus", holds="bucket")], "pours the bucket over his own head", acts=[pour]), shot("and it stops.", [person("gus")], "looks up"))
    fume = lambda x, w: (next(q for q in x["cast"] if q["who"] == w).get("body") or {}).get("fume")      # noqa: E731
    assert fume(a, "gus") == 1.0 and not fume(a, "wife") and not [t for t in a["things"] if t["kind"] == "smoke"] and not fume(c, "gus")
    x, = carry(shot("She's furious.", [person("wife")], "smokes from the top of her head"))
    assert fume(x, "wife") == 1.0


def test_a_pan_that_turns_out_to_hold_the_cake_is_that_one_from_the_start():
    put = lambda what: {"who": "wife", "do": "put", "what": what, "to": "gus"}      # noqa: E731
    rows = acted.one_pan([{"shots": [shot("She sets a pan on your head,", [person("wife", holds="pan"), person("gus")], acts=[put("pan")]), shot("with your lasagna inside.", [person("wife"), person("gus")], acts=[put("lasagna pan")])]}])[0]["shots"]
    assert rows[0]["action"][0]["what"] == rows[0]["cast"][0]["holds"] == "lasagna pan"
    assert (rows[1]["action"][0]["do"], rows[1]["action"][0]["to"]) == ("feel", "lasagna pan")
    rows = acted.one_pan([{"shots": [shot(say, [person("wife"), person("gus")], acts=[put("lasagna pan")]) for say in ("a", "b")]}])[0]["shots"]
    assert [x["action"][0]["do"] for x in rows] == ["put", "feel"]      # put there once, also when the plan says it twice


def test_a_hand_in_what_is_on_somebody_elses_head_comes_from_above():
    a, b = carry(shot("She sets a pan on your head,", [person("wife", "left", holds="pan"), person("gus")], "puts the pan on his head", acts=[{"who": "wife", "do": "put", "what": "pan", "to": "gus"}]),
                 shot("and pokes it.", [person("wife", "left"), person("gus")], "pokes the pan", acts=[{"who": "wife", "do": "poke", "to": "pan"}]))
    o = drawn(b, "living_room")
    assert who(o, "wife")["z"] > .3 and thing(o, "stool") and [r for s in "RL" for r in who(o, "wife")["beats"].get(s, []) if r[1]][-1][1]["w"][2] > 1.75


def test_she_calls_through_the_house_and_he_looks_up_at_the_fire():
    x, = carry(shot("Really sure, she calls,", [person("wife", does="lean in")], "leans forward as she calls"), place="kitchen")
    assert x["cups"] == "wife" and x["cast"][0]["does"] == "stand"
    x, = carry(shot("She calls a number.", [person("wife", does="call", holds="phone")], "calls"))
    assert not x.get("cups")
    x, = carry(shot("and the fire's taller than you!", [person("gus", "right")], "tips his head back to look up at the fire", things=[{"kind": "fire", "spot": "on couch", "size": 3.0}]))
    o = drawn(x, "living_room")
    assert x["gazes_up"] == "gus" and who(o, "gus")["beats"]["look"][-1][1][2] > 3


def test_food_nobody_put_down_stands_on_the_counter_in_a_kitchen():
    from builder import carryon
    for place, spot in (("kitchen", "counter"), ("living_room", "floor")):
        held = {"kind": "cake", "place": place, "size": 1.0, "held": "wife"}
        carryon.displaced({"cake": held}, held, {"say": "She waves."}, "wife")
        assert held["spot"] == spot


# ------------------------------------------------------------------------------------------ cartoon 83
STINK = {"kind": "smoke", "spot": "right", "size": 1.5, "color": "#8fae3a"}
WATER = [{"kind": "hole", "spot": "wall", "size": 1.7}, {"kind": "jet", "spot": "wall", "size": 2.0}, {"kind": "flood", "spot": "middle", "size": 1.0}]


def test_a_stink_gets_weaker_with_the_words_and_goes_for_good():
    rows = carry(shot("Your house stinks,", [person("gus")], things=[STINK]), shot("but now it stinks less.", [person("gus")]), shot("It's almost gone!", [person("gus")]),
                 shot("The stink's almost gone!", [person("gus")]), shot("And you smell nothing!", [person("gus")]), shot("Hell yes.", [person("gus")]))
    sizes = [next((t["size"] for t in x["things"] if t["kind"] == "smoke"), None) for x in rows]
    assert sizes[0] == 1.5 and abs(sizes[1] - .9) < .01 and sizes[2] == sizes[1] and abs(sizes[3] - .45) < .01 and sizes[4:] == [None, None]
    rows = carry(shot("The toaster smokes,", [person("gus")], things=[dict(STINK, color="")]), shot("and you smell nothing.", [person("gus")]))
    assert any(t["kind"] == "smoke" for t in rows[1]["things"])      # smoke of a fire isn't a stink


def test_one_shot_in_the_street_with_the_flood_of_the_living_room_is_the_living_room():
    scene = lambda place, say, things: {"place": place, "night": False, "shots": [shot(say, [person("gus")], things=things)]}      # noqa: E731
    for say, place in (("Fine, let it run,", "living_room"), ("You go outside,", "street")):
        rows = stage.carry([scene("living_room", "It won't stop!", WATER), scene("street", say, WATER), scene("living_room", "Knee-deep.", WATER)])
        assert rows[1]["place"] == place, say


def test_water_comes_out_of_the_hole_and_the_couch_stays_in_the_picture():
    _, a, b = carry(shot("so you hammer a hole,", [person("gus", holds="hammer")], "smashes the wall with the hammer", acts=[{"who": "gus", "do": "smash", "to": "wall", "with": "hammer", "ends": "breaks"}], things=WATER[:1]),
                    shot("You're knee-deep, the couch is soup,", [person("gus")], "shrugs", things=WATER), shot("You cheer at the hole.", [person("gus")], "cheers", things=WATER))
    room, wall = drawn(a, "living_room"), drawn(b, "living_room")
    assert not room.get("wall") and "lamp" in room["without"] and wall["wall"]["kind"] == "wall"
    for o in (room, wall):
        jet, hole = (next(p for p in (*o["props"], *(o.get("objects") or [])) if p["kind"] == k) for k in ("jet", "hole"))
        assert jet["at"][0] == hole["at"][0] and abs(jet["at"][2] - hole["at"][2]) < .01 and jet["to"][2] < .2


def test_he_sniffs_with_the_nose_up_and_she_sniffs_who_she_carries():
    x, = carry(shot("Now it's better,", [person("gus", does="fan", holds="bucket")], "sniffs the air with his nose held high", acts=[{"who": "gus", "do": "put", "what": "bucket", "to": "right"}]))
    o = drawn(x, "living_room")
    assert x["sniffs"] == "gus" and not x["action"] and who(o, "gus")["beats"]["look"][0][1][2] > 2 and len(who(o, "gus")["beats"]["lean"]) > 5
    a, b = carry(shot("She scoops you up.", [person("wife"), person("gus", "right")], "scoops Gus up", acts=[{"who": "wife", "do": "carry", "to": "gus", "ends": "arms"}]),
                 shot("Oh my god, she says,", [person("wife"), person("gus", "right")], "sniffs his wet hair", doer="wife", acts=[{"who": "wife", "do": "carry", "to": "gus", "ends": "arms"}, {"who": "wife", "do": "kiss", "to": "gus"}]))
    o = drawn(b, "living_room")
    assert b["sniffs"] == "wife" and not o.get("hearts") and "ride" in who(o, "gus")["beats"]


def test_the_arm_that_points_isnt_the_one_with_the_pillow():
    x, = carry(shot("next time you sleep outside.", [person("wife", "left", "point", holds="pillow"), person("gus", "right")], "", "the pillow under her other arm"))
    o = drawn(x, "living_room")
    b = who(o, "wife")["beats"]
    assert x["clamped"] == "wife" and thing(o, "pillow")["events"][0]["hand"] == "R" and b["L"][-1][1]["b"][1] < -.55 and b["R"][-1][1]["b"][2] < 1


def test_who_was_cheering_still_has_his_fists_up_when_the_door_opens():
    x, = carry(shot("when your wife walks in,", [person("gus", "left", "raise"), person("wife", "right", "walk")], "walks into the living room through the door", doer="wife"))
    o = drawn(x, "living_room")
    assert who(o, "gus")["beats"]["R"][0][1]["b"][2] > 1.8 and who(o, "gus")["beats"]["L"][0][1]["b"][2] > 1.8


def test_knuckles_leave_a_mark_on_the_wall_and_a_big_clock_is_pointed_at_from_further_away():
    x, = carry(shot("There's a pipe in there,", [person("gus")], "knocks on the wall with his fist", acts=[{"who": "gus", "do": "knock on", "to": "wall"}]))
    assert [p for p in drawn(x, "living_room")["props"] if p["kind"] == "splash"]
    far = []
    for size in (1.0, 3.0):
        x, = carry(shot("home in ten minutes,", [person("gus", does="point")], "points at the clock with his whole arm", things=[{"kind": "clock", "spot": "table", "size": size}]))
        far.append(who(drawn(x, "living_room"), "gus")["beats"]["root"][-1][1])
    assert far[1] < far[0] - .2


def test_one_more_box_goes_on_the_pile_when_they_are_stacked():
    x, = carry(shot("You stack them to the ceiling,", [person("gus", "left", holds="parcel")], "puts one more box on top of the tower", acts=[{"who": "gus", "do": "lift", "to": "parcel"}], things=[{"kind": "box wall", "spot": "right", "size": 3}]))
    o = drawn(x, "living_room")
    assert x["action"][0]["do"] == "put" and [e for e in thing(o, "parcel")["events"] if e["do"] == "rest"][-1]["at"][2] > 1.5


def test_a_couch_shoved_onto_the_lawn_goes_a_good_way():
    def way(say, deed):
        x, = carry(shot(say, [person("gus", "left")], deed, acts=[{"who": "gus", "do": "push", "to": "couch", "ends": "shakes"}], things=[{"kind": "couch", "spot": "middle"}]), place="street")
        o = drawn(x, "street")
        goes = next((e["t"] for e in thing(o, "couch")["events"] if e["do"] == "with"), None)      # from then on it goes where he goes
        steps = [r[1] for r in who(o, "gus")["beats"]["root"] if goes is not None and r[0] >= goes - .1]
        return max(steps) - min(steps) if steps else 0
    assert way("so you shove the couch onto the lawn.", "shoves the couch onto the lawn with both hands") > .8 > way("You give the couch a push.", "pushes the couch")


def test_what_goes_into_the_fridge_lies_in_it_and_not_on_top():
    put = [{"who": "gus", "do": "put", "what": "pillow", "to": "fridge"}]
    x, y = (carry(shot(say, [person("gus", holds="pillow")], deed, acts=[dict(put[0])]), place="kitchen")[0] for say, deed in (("So the pillow goes in the fridge,", "stuffs the pillow into the open fridge"), ("The pillow lands up there.", "puts the pillow on top of the fridge")))
    (a, b) = ([e for e in thing(drawn(q, "kitchen"), "pillow")["events"] if e["do"] == "rest"][-1]["at"][2] for q in (x, y))
    assert .6 < a < 1.1 and b > 1.7


def test_who_climbs_into_the_fridge_sits_in_it_until_he_is_out():
    climbs, sits, found, out = carry(
        shot("and then you climb in the fridge yourself.", [person("gus")], "climbs into the fridge"),
        shot("It's perfect in here.", [person("gus")], "shivers happily"),
        shot("Your wife opens the fridge,", [person("wife", "left"), person("gus")], "opens the fridge door", doer="wife", acts=[{"who": "wife", "do": "open fridge", "to": "fridge"}]),
        shot("so you climb out.", [person("gus")], "climbs out of the fridge"), place="kitchen")
    for x in (climbs, sits, found):
        o = drawn(x, "kitchen")
        seat, fridge = who(o, "gus")["beats"]["seat"], thing(o, "fridge")
        assert seat["at"][0] == fridge["at"][0] and seat["at"][2] < .3 and fridge["bare"] == "all"
    assert who(drawn(climbs, "kitchen"), "gus")["beats"]["seat"]["t"] > 0 and not any(a.get("ends") == "inside" for a in out.get("action") or [])
    door = [e for e in thing(drawn(found, "kitchen"), "fridge")["events"] if e["do"] == "swing"]
    assert len(door) == 1 and door[0]["was"] > 0 and abs(who(drawn(found, "kitchen"), "wife")["at"][0] - seat["at"][0]) > .5
    assert sits["action"][0].get("kept") and drawn(sits, "kitchen")["camera"]["shot"] == "act"


def test_taking_a_cookie_out_of_the_fridge_puts_nobody_in_it():
    for say, deed in (("You get a cookie in the fridge.", "takes a cookie out of the fridge"), ("You look in the fridge.", "looks into the fridge")):
        x, = carry(shot(say, [person("gus")], deed, acts=[{"who": "gus", "do": "open fridge", "to": "fridge"}]), place="kitchen")
        assert not any(a.get("ends") == "inside" for a in x["action"]), say


BED = {"kind": "bed", "spot": "back"}


def test_a_head_shaken_at_the_pillow_goes_to_the_pillow_with_the_hands_still():
    x = shot("Now it's warm,", [person("gus", "back", "sit")], "shakes his head at the pillow in disgust", acts=[{"who": "gus", "do": "sit", "to": "bed"}], things=[BED, {"kind": "pillow", "spot": "back"}])
    x["cast"][0].update(next={"does": "refuse", "mood": None, "word": ""})
    x, = carry(x)
    o = drawn(x, "living_room")
    g, pillow = who(o, "gus"), next(p for p in [*o["props"], *(o.get("objects") or [])] if p["kind"] == "pillow")
    assert g["does"] == "shake head" and g["hands_down"] and g["beats"]["look"][0][1][0] == pillow["at"][0] and abs(pillow["at"][0] - g["beats"]["seat"]["at"][0]) > .5


def test_a_finger_from_the_bed_at_the_clock_has_the_clock_in_the_picture():
    x, = carry(shot("Eight hours is 480 minutes,", [person("gus", "back", "think")], "points at the clock with his outstretched arm", acts=[{"who": "gus", "do": "sit", "to": "bed"}], things=[BED, {"kind": "clock", "spot": "right", "size": 1.5}]))
    o = drawn(x, "living_room")
    clock = next(p for p in o["props"] if p["kind"] == "clock")
    hand = who(o, "gus")["beats"]["L"][-1][1]["w"]
    assert clock["at"][2] > .3 and hand[0] > who(o, "gus")["beats"]["seat"]["at"][0] + .4 and o["camera"]["on"][0] > .3 and "table" not in o["without"]


def test_he_looks_up_at_the_wall_of_boxes_before_he_cheers():
    x, = carry(shot("The boxes block the front door, stacked over your head,", [person("gus", "middle", "cheer")], "tips his head back to look up at the wall of boxes", things=[{"kind": "box wall", "spot": "wall", "size": 3}]))
    look = who(drawn(x, "living_room"), "gus")["beats"]["look"]
    assert x["gazes_up"] == "gus" and look[-1][1][2] > 3


def test_who_looks_around_for_somebody_doesnt_pick_the_pillow_up():
    x, = carry(shot("Except somebody has to swap the pillow,", [person("gus")], "looks around the room for somebody else", acts=[{"who": "gus", "do": "pick up", "what": "pillow"}], things=[dict(BED, spot="right"), {"kind": "pillow", "spot": "right"}]))
    assert not x["action"] and x["cast"][0]["does"] == "look around"


def test_he_is_on_his_feet_before_he_drops_to_his_knees():
    x, = carry(shot("you're on your knees, sobbing,", [person("gus", "middle", "kneel", holds="pillow")], "drops to his knees in front of the pillow", things=[BED]))
    y, = carry(shot("you're on your knees, sobbing,", [person("gus", "middle", "kneel", holds="pillow")], "begs on his knees", things=[BED]))
    assert who(drawn(x, "living_room"), "gus")["kneels_at"] > .3 and not who(drawn(y, "living_room"), "gus").get("kneels_at")


def test_his_head_goes_down_to_the_pillow_in_his_hands():
    x, = carry(shot("doesn't the other one get cold?", [person("gus", "right", holds="pillow"), person("wife", "middle")], "snaps his head down to stare at the pillow"))
    assert who(drawn(x, "living_room"), "gus")["beats"]["look"][-1][1][2] < .8


def test_a_room_with_a_bed_has_one_bed_no_couch_and_nobody_in_the_mattress():
    a, b = carry(shot("You're in bed.", [person("gus", "back", "sit")], "sits on the bed", acts=[{"who": "gus", "do": "sit", "to": "bed"}], things=[BED]),
                 shot("And then you stand there.", [person("gus", "back")], "stands beside the bed", things=[dict(BED, spot="right")]))
    for x in (a, b):
        o = drawn(x, "living_room")
        beds = [p for p in [*o["props"], *(o.get("objects") or [])] if p["kind"] == "bed"]
        assert len(beds) == 1 and "couch" in o["without"]
    c = who(o, "gus")
    assert abs(c["at"][0] - beds[0]["at"][0]) > 1.0 or abs(c["at"][1] - beds[0]["at"][1]) > .5


def test_one_shot_in_another_room_without_anything_of_it_stays_where_they_are():
    scene = lambda place, say, things: {"place": place, "night": False, "shots": [shot(say, [person("gus")], things=things)]}      # noqa: E731
    at_bed = lambda say: dict(scene("living_room", say, [BED]), night=True)      # noqa: E731
    for say, place in (("and the bill says $9,000.", "living_room"), ("and the kitchen bill says $9,000.", "kitchen")):
        rows = acted.one_place([at_bed("So you buy 480 pillows,"), scene("kitchen", say, []), at_bed("The boxes come.")])
        assert rows[1]["place"] == place, say
        assert place == "kitchen" or rows[1]["night"] and [t["kind"] for t in rows[1]["shots"][0]["things"]] == ["bed"]


def test_who_sleeps_where_the_bed_stands_lies_in_it():
    _, x = carry(shot("You drop your pillow on the bed,", [person("gus", "back", holds="pillow")], "drops the pillow on the bed", acts=[{"who": "gus", "do": "put", "what": "pillow", "to": "bed"}], things=[BED]),
                 shot("and it's heaven,", [person("gus", "back", "sleep")], "lies down on the bed with closed eyes", things=[BED]))
    o = drawn(x, "living_room")
    g = who(o, "gus")
    assert g["bed"] and not g.get("awake") and next(p for p in o["objects"] if p["kind"] == "pillow")["at"][0] < next(p for p in o["objects"] if p["kind"] == "bed")["at"][0] - .6 and o["camera"]["back"] < 4


def test_half_a_step_back_is_taken_with_the_face_to_them():
    assert action._faces((0, 0), (-.3, 0), 62) == 62
    assert action._faces((0, 0), (-1.5, 0), 62) != 62 and action._faces((0, 0), (.3, 0), 62) == action._yaw((0, 0), (.3, 0))


def test_wobbly_legs_are_no_zombie_arms():
    for deed, does in (("staggers forward on wobbly legs", False), ("staggers with his arms out like a zombie", True)):
        x, = carry(shot("you've slept zero seconds,", [person("gus", "middle", "zombie walk")], deed))
        assert (who(drawn(x, "living_room"), "gus")["does"] == "zombie walk") == does, deed


def test_the_pillow_is_turned_over_before_it_is_handed_back():
    x, = carry(shot("turns it cold side up, hands it back to you.", [person("wife", "left", holds="pillow"), person("gus")], "turns the pillow over and hands it to him", acts=[{"who": "wife", "do": "give", "what": "pillow", "to": "gus"}], doer="wife"))
    p = next(p for p in drawn(x, "living_room")["objects"] if p["kind"] == "pillow")
    over = next(e for e in p["events"] if e["do"] == "over")
    assert over["t"] + over["secs"] < next(e["t"] for e in p["events"] if e["do"] == "held" and e["by"] == "gus")


def test_who_walks_through_the_bed_is_sent_around_it():
    x = shot("when your wife walks in,", [person("wife", "right", "strut"), person("gus")], "walks into the room", things=[BED])
    o = drawn(x, "living_room")
    seen = {w: {"in": 1, "free": 1, "moves": 1, "size": .5, "held": 0, "cut": 0, "shut": 0, "back": 0, "over": "", "by": "", "span": None, "half": 1} for w in ("wife", "gus")}
    seen["wife"]["stuck"] = {"bed": [.4, .7]}
    text, bad, fix = next(r for r in basics.judge(x, o, dict(seen), []) if "through the bed" in r[0])
    assert bad > .6 and fix == {"around": {"wife": [0, -.7]}}
    was, now = who(o, "wife"), who(drawn(dict(x, fix=fix), "living_room"), "wife")
    assert abs(was["at"][1] - now["at"][1] - .7) < .01
    down = dict(x, cast=[dict(c, does="fall") for c in x["cast"]])
    assert not any("through the bed" in r[0] for r in basics.judge(down, drawn(down, "living_room"), dict(seen), []))


def test_an_arm_yanked_back_goes_to_it_and_away_again():
    x, = carry(shot("One sleeve could scratch it,", [person("gus", "middle")], "yanks his arm back from the fridge", acts=[{"who": "gus", "do": "tap", "to": "fridge"}], things=[{"kind": "fridge", "spot": "middle"}], doer="gus"))
    o = drawn(x, "living_room")
    g, p = who(o, "gus"), next(q for q in o["objects"] if q["kind"] == "fridge")
    rows = [r for s in "LR" for r in g["beats"].get(s) or [] if r[1] and "w" in r[1]]
    assert min(abs(r[1]["w"][0] - p["at"][0]) for r in rows) + .5 < abs(rows[-1][1]["w"][0] - p["at"][0])


def test_what_doesnt_fit_through_the_door_is_jammed_in_an_open_one():
    x, = carry(shot("and you and the fridge won't fit through the door.", [person("gus", "middle")], "pushes the fridge against the door frame", acts=[{"who": "gus", "do": "push", "to": "fridge"}], things=[{"kind": "fridge", "spot": "middle"}, {"kind": "door", "spot": "left"}]))
    o = drawn(x, "living_room")
    p = next(q for q in o["objects"] if q["kind"] == "fridge")
    assert o["wall"]["kind"] == "door" and o["wall"]["open"] > 80 and p["at"][0] == o["wall"]["x"] and sum(e["do"] == "hit" for e in p["events"]) >= 2 and not any(e["do"] == "with" for e in p["events"])


def test_a_big_thing_in_his_arms_goes_along_with_him_right_at_it():
    x, = carry(shot("You walk it over,", [person("gus", "middle")], "shuffles along with the cardboard box in his arms", acts=[{"who": "gus", "do": "drag", "to": "fridge"}], things=[{"kind": "fridge", "spot": "middle"}]))
    o = drawn(x, "living_room")
    g, p = who(o, "gus"), next(q for q in o["objects"] if q["kind"] == "fridge")
    root = g["beats"]["root"]
    assert abs(root[0][1] - p["at"][0]) < .5 and abs(root[-1][1] - root[0][1]) > .4 and any(e["do"] == "with" for e in p["events"])


def test_the_hole_goes_into_the_bare_wall_and_not_through_the_door():
    rows = carry(shot("He shuts the door.", [person("gus")], things=[{"kind": "door", "spot": "left"}]),
                 shot("so you hammer a hole in the wall.", [person("gus")], "smashes a hole in the wall with a hammer", acts=[{"who": "gus", "do": "smash", "to": "wall", "with": "hammer"}], things=[{"kind": "door", "spot": "left"}]))
    assert drawn(rows[1], "living_room")["wall"]["kind"] == "wall"


def test_padded_as_wide_as_a_fridge_he_is_wide_from_then_on():
    a, b, c = carry(shot("so you wind yourself in toilet paper,", [person("gus")], acts=[{"who": "gus", "do": "wrap", "what": "toilet paper", "to": "gus"}]),
                    shot("except now you're wide as a fridge,", [person("gus")]), shot("and you wait.", [person("gus")]))
    assert not a["cast"][0].get("fat") and b["cast"][0]["fat"] and who(drawn(c, "living_room"), "gus")["wraps"][0]["fat"]


def test_who_fell_is_seen_before_the_floor_goes():
    x, = carry(shot("You crash through the floor,", [person("gus")], acts=[{"who": None, "do": "fall through", "to": "floor", "word": "You"}]))
    o = drawn(x, "living_room")
    assert next(r[0] for r in o["decks"][0]["path"] if r[3] < -.04) > .8


def test_her_wall_is_up_there_while_he_is_down_in_the_basement():
    from builder import events
    scene = lambda *rows: {"place": "living_room", "night": False, "shots": list(rows)}      # noqa: E731
    got = events.fallen([scene(shot("You crash into the basement!", [person("gus")], acts=[{"who": None, "do": "fall through", "to": "floor"}]),
                               shot("she says,", [person("wife"), person("gus")]), shot("Then she sees her wall,", [person("wife")], "turns her head to the hole in the wall"), shot("and points at you.", [person("wife"), person("gus")]))])
    assert [s["place"] for s in got] == ["living_room", "basement", "living_room", "basement"] and not any("split" in s for s in got)


def test_the_hat_comes_off_his_own_head_and_stays_on_till_then():
    for act in ([], [{"who": "gus", "do": "tear off", "what": "cone", "to": "gus"}]):
        on, still, off = carry(shot("so you put it on,", [person("gus", "middle", holds="cone")], "puts the cone on his own head", acts=[{"who": "gus", "do": "put", "what": "cone", "to": "gus"}]),
                               shot("and you wait.", [person("gus")]), shot("At night you sneak it off,", [person("gus")], "pulls the cone off his head with both hands", acts=act))
        assert not any(a["do"] == "tear off" for a in still.get("action") or [])
        a, = [a for a in off["action"] if not a.get("kept")]
        assert a["do"] == "tear off" and a["what"] == "cone" and not a["to"]


def test_who_showers_stands_in_the_tub_under_the_water():
    x, = carry(shot("You shower in it,", [person("gus")], "stands under the shower"), place="bathroom")
    dry, = carry(shot("You won't shower,", [person("gus")], "shakes his head"), place="bathroom")
    o = drawn(x, "bathroom")
    assert o["shower"] == who(o, "gus")["at"][:2] and "shower" not in drawn(dry, "bathroom") and "shower" not in drawn(x, "living_room")


def test_head_first_is_done_with_the_head_and_not_by_car():
    hat = [shot("so you put it on,", [person("gus", "middle", holds="bucket")], "puts the bucket on his own head", acts=[{"who": "gus", "do": "put", "what": "bucket", "to": "gus"}])]
    _, wall, top = carry(*hat, shot("Now you charge the wall like a bull,", [person("gus")], "drives the car through the wall", acts=[{"who": "gus", "do": "drive through", "what": "car", "to": "wall"}]),
                         shot("so you headbutt the ceiling.", [person("gus", does="sit")], "headbutts the ceiling", acts=[{"who": "gus", "do": "rise", "to": "chair"}], things=[{"kind": "chair", "spot": "middle"}]))
    o = drawn(wall, "living_room")
    assert not any(q["kind"] == "car" for q in o["objects"]) and any(q["kind"] == "hole" for q in o["objects"]) and max(r[1] for r in who(o, "gus")["beats"]["lean"]) > 1
    o = drawn(top, "living_room")
    assert max(r[2] for r in who(o, "gus")["beats"]["dive"]) > .6 and not o.get("decks")


def test_who_is_lifted_on_a_chair_keeps_the_hat_on():
    _, up = carry(shot("so you put it on,", [person("gus", "middle", holds="bucket")], "puts the bucket on his own head", acts=[{"who": "gus", "do": "put", "what": "bucket", "to": "gus"}]),
                  shot("and the chair rises to the ceiling.", [person("gus", does="sit")], "sits on the rising chair", acts=[{"who": "gus", "do": "rise", "to": "chair"}]))
    assert "bucket" in drawn(up, "living_room")["decks"][0]["things"]


def test_both_hands_put_it_on_and_shake_it():
    a, b = carry(shot("your neighbor made it for you,", [person("gus", "left"), person("neighbor", "right", holds="bucket")], "puts the bucket on Gus's head with both hands", doer="neighbor", acts=[{"who": "neighbor", "do": "put", "what": "bucket", "to": "gus"}]),
                 shot("you goddamn hat!", [person("gus")], "shakes the bucket on his head with both hands", acts=[{"who": "gus", "do": "rub", "to": "gus", "part": "head"}]))
    n, g = who(drawn(a, "living_room"), "neighbor")["beats"], who(drawn(b, "living_room"), "gus")
    assert all(any(r[1] and "w" in r[1] and r[1]["w"][2] > 1.6 for r in n[s]) for s in "RL") and len(g["beats"]["R"]) > 5 and len(g["beats"]["L"]) > 5 and g["reel"]


def test_the_finger_goes_to_the_thing_that_is_held_up():
    x, = carry(shot("That's a bucket,", [person("gus", "left"), person("neighbor", "middle", holds="bucket")], "points at the bucket with his outstretched arm"))
    o = drawn(x, "living_room")
    assert x["at_held"] == "neighbor" and any(r[1] and r[1].get("b", [0, 0, 0])[2] > 1.3 for s in "RL" for r in who(o, "neighbor")["beats"].get(s) or [])
    alone = dict(x, cast=[c for c in x["cast"] if c["who"] == "gus"])
    assert who(drawn(alone, "living_room"), "gus")["beats"]      # the other one isn't in this picture: no stop


def test_the_house_falls_on_him_where_he_is():
    from builder import acted
    s = lambda place, *rows: {"place": place, "night": False, "shots": list(rows)}      # noqa: E731
    fall = shot("and the whole house lands on you.", [person("gus")], "gets buried under the falling house", acts=[{"who": None, "do": "land on", "what": "boxes", "to": "gus"}])
    got = acted.comes_down_here([s("living_room", shot("You run.", [person("gus")])), s("ruined house", fall, shot("You crawl out.", [person("gus")]))])
    assert [len(q["shots"]) for q in got] == [2, 1]
    assert [len(q["shots"]) for q in acted.comes_down_here([s("living_room", shot("You run.", [person("gus")])), s("street", fall, shot("You crawl out.", [person("gus")]))])] == [1, 2]


def test_what_is_left_in_the_room_stands_clear_of_the_couch():
    rows = carry(shot("The chair shoots you up,", [person("gus", does="sit")], acts=[{"who": "gus", "do": "rise", "to": "chair"}], things=[{"kind": "chair", "spot": "middle"}]), shot("and you wait.", [person("gus")]))
    at = next(o for o in drawn(rows[1], "living_room")["objects"] if o["kind"] == "chair")["at"]
    assert abs(at[0] + .15) > 1.2 or at[1] < .3


def test_bareheaded_is_without_the_hat_from_the_start():
    _, x = carry(shot("so you put it on,", [person("gus", "middle", holds="bucket")], "puts the bucket on his own head", acts=[{"who": "gus", "do": "put", "what": "bucket", "to": "gus"}]),
                 shot("You crawl out bareheaded,", [person("gus", does="crawl")], "crawls out", acts=[{"who": "gus", "do": "tear off", "what": "bucket", "to": "gus"}]))
    o = next((o for o in drawn(x, "living_room")["objects"] if o["kind"] == "bucket"), {"events": []})
    assert not any(e["do"] in ("worn", "held") for e in o["events"])


def _up(say="You hold it over your head,"):
    return shot(say, [person("gus", does="raise", holds="parcel")], "holds the parcel over his head with both arms", touch="both his hands on the parcel, the parcel above his head")


def test_what_stays_on_the_floor_stays_there_while_he_heaves():
    _, x = carry(_up(), shot("so now this thing weighs a ton.", [person("gus", "left")], "pulls at the parcel handle with both hands", things=[{"kind": "parcel", "spot": "middle"}],
                             acts=[{"who": "gus", "do": "shake", "to": "parcel", "ends": "stays on the floor"}]))
    o = drawn(x, "living_room")
    case, g = next(q for q in o["objects"] if q["kind"] == "parcel"), who(o, "gus")
    assert not case["events"] and case["at"][2] == 0 and min(v for _, v in g["beats"]["lean"]) < -.2 and all(g["beats"][s][0][1]["w"][2] > .3 for s in "RL")


def test_it_falls_on_him_once_and_he_stays_on_his_back_under_it():
    falls = {"who": None, "do": "land on", "what": "parcel", "to": "gus", "ends": "falls"}
    _, a, b, c = carry(_up(), shot("so you drop on your back and let it.", [person("gus", does="fall")], "falls on his back under the parcel", acts=[falls]),
                       shot("You're kicking and screaming!", [person("gus", does="kick")], "kicks his legs in the air under the parcel", touch="the parcel on his chest, his back on the floor", acts=[falls]),
                       shot("so you go for the greatest lift.", [person("gus")], "heaves the parcel up from the floor with both arms", acts=[{"who": "gus", "do": "pick up", "what": "parcel"}]))
    first, then = drawn(a, "living_room"), drawn(b, "living_room")
    assert who(first, "gus")["beats"]["R"][0][1]["b"][2] > 1.8      # it was over his head till then
    seats = [who(o, "gus")["beats"]["seat"] for o in (first, then)]
    assert all(s["kicks"] and s["tip"] < 0 for s in seats) and seats[0]["t"] > 0 and seats[1]["t"] == 0
    path = next(o for o in then["objects"] if o["kind"] == "parcel")["events"][0]["path"]
    assert max(r[3] for r in path) < .7                             # no second fall
    assert "seat" not in who(drawn(c, "living_room"), "gus")["beats"]


def test_his_back_goes_and_what_he_held_falls_then():
    _, x = carry(_up(), shot("One big roar, and your goddamn back goes.", [person("gus", facing="right")], "folds forward at the waist as his back cracks", things=[{"kind": "parcel", "spot": "right"}],
                             touch="the parcel slipping out of his hands to the floor"))
    o = drawn(x, "living_room")
    does = [e["do"] for e in next(q for q in o["objects"] if q["kind"] == "parcel")["events"]]
    assert x["stoop"] == {"gus": "now"} and does == ["held", "fly"] and max(v for _, v in who(o, "gus")["beats"]["lean"]) > 1


def test_a_bent_back_stays_bent_whatever_he_does():
    bent = shot("Now you're bent in half,", [person("gus")])
    _, pokes, flexes = carry(bent, shot("beaten by a bag of air!", [person("gus", "left")], "pokes the parcel over with one finger", things=[{"kind": "parcel", "spot": "middle"}],
                                        acts=[{"who": "gus", "do": "poke", "to": "parcel", "ends": "tips over"}]),
                             shot("and you're finally strong,", [person("gus", then="victory")], "flexes both arms while bent in half"))
    o = drawn(pokes, "living_room")
    assert min(v for _, v in who(o, "gus")["beats"]["lean"]) > .6 and any(e["do"] == "tip" for e in next(q for q in o["objects"] if q["kind"] == "parcel")["events"])
    b = who(drawn(flexes, "living_room"), "gus")["beats"]
    assert b["lean"][-1][1] > .8 and all(b[s][-1][1]["b"][2] > 1.5 for s in "RL")


def test_he_shuffles_behind_her_and_the_wall_of_boxes_is_in_the_picture():
    boxes = [{"kind": "box wall", "spot": "left", "size": 3.0}]
    _, a, b, c, d = carry(shot("Now you're bent in half,", [person("gus")]),
                          shot("So you shuffle out after her,", [person("gus", "left", does="shuffle"), person("neighbor", "middle", does="walk")], "shuffles after the neighbor bent in half"),
                          shot("to a wall of moving boxes.", [person("gus", "right")], "cranes his head up at the wall of boxes", things=boxes),
                          shot("You're so strong, dear.", [person("neighbor", "far right"), person("gus", "right")], "pats his shoulder with her hand", things=boxes, doer="neighbor", acts=[{"who": "neighbor", "do": "pat", "to": "gus", "part": "shoulder"}]),
                          shot("I just sent the movers home.", [person("neighbor", "far right", then="point"), person("gus", "right")], "points at the wall of boxes with her whole arm", things=boxes, doer="neighbor"), place="street")
    o = drawn(a, "street")
    g, n = (who(o, w)["beats"]["root"] for w in ("gus", "neighbor"))
    assert n[0][1] - g[0][1] > 1 and g[-1][1] > g[0][1] and n[-1][1] > n[0][1] and g[0][3] * n[0][3] > 0
    o = drawn(b, "street")
    r = who(o, "gus")["beats"]["root"][-1]
    wall = next(p for p in [*o["objects"], *o["props"]] if p["kind"] == "box wall")
    assert (wall["at"][0] - r[1]) * r[3] > 0 and any(isinstance(q[1], list) and q[1][2] > 2.5 for q in who(o, "gus")["beats"]["look"])
    o = drawn(c, "street")
    r = who(o, "gus")["beats"]["root"][-1]
    assert (who(o, "neighbor")["beats"]["root"][-1][1] - r[1]) * r[3] < 0      # his back to the hand, not his face in hers
    o = drawn(d, "street")
    n = who(o, "neighbor")
    k = -1 if n["at"][0] > 0 else 1
    assert any(q[1] and "w" in q[1] and (q[1]["w"][0] - n["at"][0]) * k > .7 for s in "RL" for q in n["beats"].get(s) or [])


def test_nothing_stands_inside_something_else():
    from builder import basics
    x = shot("and you wait.", [person("gus", "left"), person("wife", "left")])
    o = drawn(x, "living_room")
    o["objects"] = [{"kind": "couch", "at": [0, 0, 0], "events": [{"t": 0, "do": "drive", "path": []}]}, {"kind": "bed", "at": [.4, .9, 0], "events": []}]
    free = {"in": 1, "free": 1, "size": .3, "cut": 0, "back": 0, "held": 0, "shut": 0, "span": [-.2, .2], "half": .5, "over": "", "by": "", "moves": 1}
    look = lambda **more: {"gus": dict(free), "wife": dict(free, **more)}      # noqa: E731
    got = {t: fix for t, _, fix in basics.judge(x, o, {**look(one={"gus": .9}), "*": {"couch|table": [1, -.5, -1, True], "bed|couch": [1, 1.5, -.4, True], "bed|fridge": [.1, 1, 1, False]}}, [])}
    assert got["the couch goes right through the table"] == {"clear": {"table": None}} and got["the bed goes right through the couch"] == {"clear": {"bed": [0, -.48]}} and "the bed goes right through the fridge" not in got
    assert abs(next(iter(got["wife goes right through gus"]["around"].values()))[0]) == .35
    made = basics.around(o, {"fix": {"clear": {"table": None, "bed": [0, -.48]}}})
    assert made["without"] == ["table"] and made["objects"][1]["at"] == [.4, .42, 0]
    held = dict(x, action=[{"who": "gus", "do": "carry", "to": "wife"}])
    assert not any("through gus" in t for t, *_ in basics.judge(held, o, look(one={"gus": .9}), []))
    o["objects"][1]["broken"] = True                                # a wreck lies all over the floor
    assert not any("the bed goes" in t for t, *_ in basics.judge(x, o, {**look(), "*": {"bed|couch": [1, 1.5, -.4, True]}}, []))


def a_bed(spot="middle", size=1.5):
    return {"kind": "bed", "spot": spot, "size": size, "text": "", "color": "", "enters": ""}


def night(place, *shots):
    return stage.carry([{"place": place, "night": True, "shots": list(shots)}])[0]["shots"]


def test_a_bed_out_on_the_lawn_stands_beside_them():
    got = night("street", shot("You shove the bed onto the lawn", [person("gus", "left")], "shoves the bed across the lawn", acts=[{"who": "gus", "do": "push", "to": "bed"}], things=[a_bed()]),
                shot("You did say anything", [person("gus", "middle", "kneel"), person("wife", "left")], "kneels on the grass", things=[a_bed("right", 1.0)]))
    assert len([t for t in got[1]["things"] if t["kind"] == "bed"]) <= 1
    o = drawn(got[1], "street")
    bed, g = next(p for p in [*o["props"], *(o.get("objects") or [])] if p["kind"] == "bed"), who(o, "gus")
    assert not g.get("bed") and g["does"] == "kneel" and bed["at"][1] > g["at"][1] + .8
    o = drawn(got[0], "street")
    assert o["objects"][0]["size"] == 1.15
    hands = [r[1]["w"][0] for r in who(o, "gus")["beats"]["R"] if r[1] and "w" in r[1]]
    assert abs(hands[0] - o["objects"][0]["at"][0]) > 1.03 * o["objects"][0]["size"]      # against the headboard, not through it


def test_a_head_goes_against_things():
    assert acted.BANGS_HEAD.search("bangs the back of his head into the door") and not acted.BANGS_HEAD.search("hits his wife on the head")
    fridge = {"kind": "fridge", "spot": "right", "size": 1.0, "text": "", "color": "", "enters": ""}
    x, = night("living_room", shot("You crack your head on the fridge and drop flat", [person("gus", "right")], "cracks his head against the fridge", acts=[{"who": "gus", "do": "hit", "to": "fridge"}], things=[fridge]))
    o = drawn(x, "living_room")
    b = who(o, "gus")["beats"]
    at = next(e["t"] for p in o["objects"] for e in p["events"] if e["do"] == "hit")
    assert b["lean"][0][1] > .8 and b["seat"]["flat"] and b["seat"]["t"] > at

    def lies(say, deed, does="stand"):
        x, = night("living_room", shot(say, [person("gus", "middle", does)], deed, acts=[{"who": "gus", "do": "lie", "to": "bed"}], things=[a_bed(size=1.0)]))
        o = drawn(x, "living_room")
        return who(o, "gus"), next(p for p in o["objects"] if p["kind"] == "bed")
    g, bed = lies("and your own headboard gets you", "bangs the back of his head against the headboard", "sleep")
    assert g["beats"]["seat"]["flat"] and not g.get("bed") and [e["do"] for e in bed["events"]] == ["hit"]
    g, _ = lies("so you lie down", "lies down on the bed")
    assert g["beats"]["seat"]["t"] > .2 and not g.get("bed")        # on his feet first
    g, _ = lies("and you sleep", "lies down asleep under the blanket", "sleep")
    assert g["bed"]


def test_it_is_dark_outside_a_learned_window_at_night():
    import ast
    from pathlib import Path
    src = (Path(stage.__file__).parent / "blender_worker.py").read_text(encoding="utf-8")
    at = next(n for n in ast.parse(src).body if getattr(n, "name", "") == "after_dark")
    space = {}
    exec(ast.get_source_segment(src, at), space)
    sky = {"shape": "box", "at": [.8, 1.94, 1.6], "color": "#9fdcf7", "finish": "glow", "size": [1.1, .04, 1.3]}
    frame, cloud = dict(sky, color="#fbf3e2", finish="matte", size=[.06, .09, 1.3]), {"shape": "ball", "at": [.6, 1.92, 1.9], "color": "#ffffff", "size": [.17, .01, .07]}
    lamp = {"shape": "tube", "at": [2, 1, 2], "color": "#ffe9b0", "finish": "glow", "r": .2, "h": .2}
    got = space["after_dark"]({"parts": [sky, frame, cloud, lamp]})["parts"]
    assert got[0]["color"] == "#1b2a63" and got[0]["finish"] == "matte" and got[2]["color"] != "#ffffff" and got[1] == frame and got[3] == lamp


def a_thing(kind, spot="middle", size=1.0):
    return {"kind": kind, "spot": spot, "size": size, "text": "", "color": "", "enters": ""}


def test_finger_and_body_go_to_the_thing_they_look_at():
    plan = lambda does, **more: {"camera": {"shot": "medium", "move": "still", "on": "gus"}, "cast": [{"who": "gus", "spot": "left", "does": "stand", "mood": "scared"}, {"who": "wife", "spot": "right", "does": "wait", "mood": "angry"}],      # noqa: E731
                                 "things": [{"kind": "dog", "spot": "middle", "size": .8}], **more}
    p = plan("point")
    p["cast"][0].update(does="point", looks="dog")
    x = stage.tidy(p, "kitchen")
    assert x["cast"][0]["looks"] == "middle" and x["cast"][0]["at_thing"] == "dog"
    x = stage.carry([{"place": "kitchen", "night": False, "shots": [dict(x, say="so you point and yell,")]}])[0]["shots"][0]
    o = drawn(x, "kitchen")
    hands = [r[1]["w"] for s in "RL" for r in who(o, "gus")["beats"].get(s) or [] if r[1] and "w" in r[1]]
    assert hands and max(h[2] for h in hands) < .9                  # down at the dog, and not at her
    p = plan("lean in")
    p["cast"][1].update(does="lean in", looks="dog")
    t = stage.tidy(p, "kitchen")
    t["cast"][1]["does"] = "lean in"                                # a move the cartoon computer learned by itself
    x = stage.carry([{"place": "kitchen", "night": False, "shots": [dict(t, say="She looks at his tiny legs"), shot("You poke her", [person("gus", "left"), person("wife", "right")], "pokes her", acts=[{"who": "gus", "do": "poke", "to": "wife"}])]}])[0]["shots"][0]
    o = drawn(x, "kitchen")
    dog, w = next(q for q in o["props"] if q["kind"] == "dog"), who(o, "wife")["beats"]
    assert abs(w["root"][-1][1] - dog["at"][0]) > .6 and w["lean"][-1][1] > .6


def test_a_low_thing_is_knocked_on_from_above():
    for do in ("knock on", "bang on"):
        x, = night("living_room", shot("You knock on it", [person("gus", "left")], f"{do} the stool", acts=[{"who": "gus", "do": do, "to": "stool"}], things=[a_thing("stool", size=1.5)]))
        o = drawn(x, "living_room")
        stool, g = next(q for q in o["objects"] if q["kind"] == "stool"), who(o, "gus")
        down = [r[1]["w"] for r in g["beats"]["R"] if r[1] and r[1].get("swing")]
        assert down and all(abs(h[0] - stool["at"][0]) < .4 and h[2] >= .55 * stool["size"] for h in down)
        assert g["beats"]["root"][0][2] > stool["at"][1] and g["beats"]["root"][0][3] == 0 and not [q for q in o["props"] if q["kind"] == "splash"]


def test_nobody_stands_in_the_kitchen_cupboards():
    x, = night("kitchen", shot("You just broke your wife's vase", [person("gus", "counter")], "smashes the vase", acts=[{"who": "gus", "do": "smash", "to": "parcel", "ends": "breaks"}], things=[a_thing("parcel", "counter"), a_thing("dog", "middle")]))
    o = drawn(x, "kitchen")
    assert max(r[2] for r in who(o, "gus")["beats"]["root"]) < .8 and next(q for q in o["props"] if q["kind"] == "dog")["at"][1] == .5


def test_who_runs_to_the_door_stops_at_it():
    x, = night("living_room", shot("so your wife keeps running to the door", [person("gus", "left"), person("wife", "right", "run")], "knocks on the stool", acts=[{"who": "gus", "do": "knock on", "to": "stool"}], things=[a_thing("stool", "left"), a_thing("door", "right")]))
    o = drawn(x, "living_room")
    w = who(o, "wife")
    assert w["does"] == "stand" and abs(w["beats"]["root"][-1][1] - o["wall"]["x"]) < .7 and w["beats"]["root"][-1][2] < .6


def test_first_the_cheer_and_then_down_to_the_little_chair():
    c = person("gus", "left", "cheer")
    c.update(next={"does": "lean in", "mood": "disbelief"}, looks="middle", at_thing="chair")
    x = night("living_room", shot("until you look down and it's up to your ankle", [c], "", things=[a_thing("chair", size=.5)]), shot("You poke her", [person("gus", "left"), person("wife", "right")], "pokes her", acts=[{"who": "gus", "do": "poke", "to": "wife"}]))[0]
    o = drawn(x, "living_room")
    g, chair = who(o, "gus")["beats"], next(q for q in o["props"] if q["kind"] == "chair")
    assert g["R"][0][1]["b"][2] > 1.8 and g["lean"][1][1] == 0 and g["lean"][-1][1] > .6
    assert abs(g["root"][-1][3]) < 80 and abs(g["root"][-1][1] - chair["at"][0]) > .5      # beside it, and his face still seen


def test_a_night_in_the_words_is_dark_in_the_test_picture():
    from builder import jokes
    m = lambda words, place: {"words": words, "who": "gus", "does": "walk", "place": place, "moods": {}}      # noqa: E731
    got = jokes.shots([m("You walk over,", "living_room"), m("out into the freezing night!", "street"), m("You say good night,", "living_room")])
    assert [got[i]["night"] for i in (1, 2)] == [False, True]
    assert not jokes.NIGHT.search("You say good night, and hit the night stand") and jokes.NIGHT.search("You sneak out at midnight")


def in_the_suitcase():
    """Cartoon 97: the clock on the table is shut in the suitcase, which then hops about."""
    with_, clock = [person("gus", "left"), person("wife", "right")], a_thing("clock", "table")
    return night("living_room", shot("She puts a clock on the table", with_, "puts the clock on the table", acts=[{"who": "wife", "do": "put", "what": "clock", "to": "table"}], things=[clock]),
                 dict(shot("you trap it under the lid of a big old suitcase", [person("gus", "left")], "leans on the suitcase lid with both hands", "both his hands on top of the suitcase lid", acts=[{"who": "gus", "do": "lean on", "to": "suitcase"}], things=[a_thing("suitcase", "front", 1.3)]),
                      full="Gus leans on the lid of the big old suitcase with his whole weight, shutting the ringing clock inside"),
                 shot("so you sleepwalk, arms out", [person("gus", "left", "zombie walk")], "sleepwalks towards the suitcase with both arms stretched out in front"),
                 shot("What clock?", with_, "shrugs", things=[clock]))


def test_what_is_shut_up_in_something_goes_in_and_is_gone_from_the_room():
    got = in_the_suitcase()
    assert got[1]["goes_in"] == {"clock": "suitcase"}
    o = drawn(got[1], "living_room")
    clock, case = (next(q for q in o["objects"] if q["kind"] == k) for k in ("clock", "suitcase"))
    first, last = clock["events"][0], clock["events"][-1]
    assert first["do"] == "held" and last["do"] == "rest" and last["at"][0] == case["at"][0] and last["at"][2] < action.size("suitcase")[2] * case["size"]
    for x in got[2:]:
        o = drawn(x, "living_room")
        assert "clock" not in [q["kind"] for q in [*o["objects"], *o["props"]]]
    assert next(q for q in o["objects"] if q["kind"] == "suitcase")["at"][1] < .6      # before the couch, not in it


def test_it_is_back_when_somebody_takes_it_out():
    world, shut = {}, {"clock": "suitcase"}
    x = shot("you pull the clock out of it", [person("gus", holds="clock")], "pulls the clock out of the suitcase", things=[a_thing("clock")])
    assert acted.shut_in(x, world, "living_room", shut)["things"] and not shut


def test_who_walks_up_to_a_thing_ends_beside_it_and_it_is_in_the_picture():
    o = drawn(in_the_suitcase()[2], "living_room")
    case, g = next(q for q in o["objects"] if q["kind"] == "suitcase"), who(o, "gus")["beats"]
    way = [abs(r[1] - case["at"][0]) for r in g["root"]]
    assert way[0] > way[-1] + .5 and .3 < way[-1] < 1.1 and abs(case["at"][0]) < .6
    assert all(r[1]["b"][1] < -.5 for s in "RL" for r in g[s])       # both arms out in front


def test_a_learned_look_of_a_thing_takes_its_place(monkeypatch):
    known = {"hopping suitcase": {"box": (1, .3, .9)}}
    monkeypatch.setattr(stage, "learned", lambda kind: known if kind == "thing" else {})
    was = {"kind": "suitcase", "place": "living_room", "spot": "front", "size": 1.3, "state": "whole"}
    world = {"suitcase": dict(was)}
    x = acted.one_look(shot("it hops at you", [person("gus")], "backs off", things=[a_thing("hopping suitcase", "front"), a_thing("suitcase", "front")]), world, "living_room")
    assert list(world) == ["hopping suitcase"] and {t["kind"] for t in x["things"]} == {"hopping suitcase"}
    acted.one_look(shot("you fall on it", [person("gus")], "falls", acts=[{"who": "gus", "do": "push", "to": "suitcase"}]), world, "living_room")
    assert list(world) == ["suitcase"] and world["suitcase"]["spot"] == "front"
    world = {"suitcase": dict(was)}
    acted.one_look(shot("there's another suitcase", [person("gus")], "looks", things=[a_thing("hopping suitcase")]), world, "living_room")
    assert list(world) == ["suitcase"]


def test_letters_with_marks_keep_their_letter():
    from builder import artist
    assert artist.bare("Giant Pi\u00f1ata!") == "giant pinata"
