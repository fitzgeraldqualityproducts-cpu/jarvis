"""What happened stays so (builder/lasting.py): the causes cartoon 53 lost its pictures for."""
import pytest

from builder import acted, action, db, gags, lasting, stage


@pytest.fixture(autouse=True)
def _fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    monkeypatch.setattr(stage, "learned", lambda kind: {})
    yield
    db.reset_connections()


def _shot(say, cast=(("gus", "middle", "stand"),), action=(), things=(), place="living_room", **k):
    x = {"camera": {"shot": "wide", "on": "middle"}, "cast": [{"who": w, "spot": s, "does": d} for w, s, d, *_ in cast], "action": list(action), "things": list(things), **k}
    return dict(stage.tidy(x, place), say=say)


def _story(*scenes):
    return stage.carry([{"place": p, "night": False, "shots": list(shots)} for p, *shots in scenes])


def _orders(scenes, tmp_path):
    return [stage.order(x, s["place"], False, 2.5, tmp_path, seed=1) for s in scenes for x in s["shots"]]


CRASH = {"who": None, "do": "drive through", "what": "truck", "to": "wall"}
COUCH = {"who": None, "do": "land on", "what": "couch", "to": "gus", "ends": "falls"}


def _truck(order):
    return next((o for o in order.get("objects") or [] if o["kind"] == "truck"), None)


def test_the_truck_stays_in_the_wall_whatever_the_plan_says(tmp_path):
    out = _story(("living_room", _shot("a truck crashes through your wall", action=[CRASH]),
                  _shot("he looks at you", things=[{"kind": "truck", "spot": "back", "size": .7}]),
                  _shot("nobody says a word", gone=["truck"])),
                 ("street", _shot("he runs out", place="street")),
                 ("living_room", _shot("and then he sighs")))
    orders = _orders(out, tmp_path)
    for o in (orders[1], orders[2], orders[4]):
        t = _truck(o)
        assert t and t.get("in_wall") and t["at"][2] == 0 and t["at"][1] > 1.5
        assert not [p for p in o["props"] if p["kind"] == "truck"] and "hole" in [q["kind"] for q in o["objects"]]
    assert not _truck(orders[3])


def test_a_hand_on_the_truck_is_where_it_came_through(tmp_path):
    out = _story(("living_room", _shot("a truck crashes through your wall", action=[CRASH]), _shot("he pats the truck", [("boss", "left", "stand")], [{"who": "boss", "do": "pat", "to": "truck"}])))
    o = _orders(out, tmp_path)[1]
    assert o["wall"]["kind"] == "wall" and _truck(o)["in_wall"]


def test_once_it_is_towed_away_it_is_gone(tmp_path):
    out = _story(("living_room", _shot("a truck crashes through your wall", action=[CRASH]), _shot("they tow it away"), _shot("he sighs")))
    assert not _truck(_orders(out, tmp_path)[2])


def test_a_truck_elsewhere_leaves_the_first_one_where_it_is(tmp_path):
    out = _story(("living_room", _shot("a truck crashes through your wall", action=[CRASH])), ("office", _shot("and one through the office wall", [("boss", "left", "stand")], [CRASH], place="office")), ("living_room", _shot("that one, he says")))
    assert _truck(_orders(out, tmp_path)[2])["in_wall"]


def test_the_couch_falls_on_him_once():
    out = _story(("living_room", _shot("the couch lands on you", action=[COUCH]), _shot("you groan", action=[COUCH]), _shot("you scream, me!", gone=["couch"]), _shot("no, hell no")),
                 ("street", _shot("he only called to say hello", [("boss", "middle", "call")], place="street")),
                 ("living_room", _shot("you stare", action=[COUCH])))
    acts = [[a for a in x.get("action") or [] if a["do"] == "land on"] for s in out for x in s["shots"]]
    assert not acts[0][0].get("kept") and [len(a) for a in acts] == [1, 1, 1, 1, 0, 1]
    assert all(a[0].get("kept") for a in (acts[1], acts[2], acts[3], acts[5]))


def test_he_can_get_out_from_under_it():
    out = _story(("living_room", _shot("the couch lands on you", action=[COUCH]), _shot("they lift it off", gone=["couch"]), _shot("you breathe")))
    assert not [a for a in out[0]["shots"][2].get("action") or [] if a["do"] == "land on"]


def test_one_room_has_one_look(monkeypatch):
    monkeypatch.setattr(stage, "learned", lambda kind: {"bare living room": {"about": "x", "spots": stage.PLACES["living_room"]["spots"], "inside": True}} if kind == "place" else {})
    monkeypatch.setattr(stage, "places", lambda: {**stage.PLACES, "bare living room": stage.PLACES["living_room"]})
    s = lambda p: {"place": p, "night": False, "shots": []}      # noqa: E731
    assert [x["place"] for x in lasting.rooms([s("living_room"), s("bare living room"), s("office")])] == ["living_room", "living_room", "office"]
    assert [x["place"] for x in lasting.rooms([s("bare living room"), s("street")])] == ["bare living room", "street"]


def test_the_page_without_words_is_the_page_he_shows_at_last(tmp_path):
    out = _story(("living_room", _shot("your boss walks in, holding some page", [("boss", "middle", "walk")], [{"who": "boss", "do": "clutch", "what": "notice"}]),
                  _shot("then he holds up that page", [("boss", "right", "stand"), ("gus", "left", "stand")], [{"who": "boss", "do": "offer", "what": "paper", "to": "gus", "text": "OFFICE CLOSED"}])))
    first, last = _orders(out, tmp_path)
    assert "notice" not in str(first["objects"]) and "SORRY" not in str(first) and "OFFICE CLOSED" in str(last["objects"])


def test_a_sheet_nobody_read_out_is_blank(tmp_path):
    say = lambda t: str(_orders(_story(("living_room", _shot(t, [("boss", "middle", "stand")], [{"who": "boss", "do": "clutch", "what": "notice"}]))), tmp_path))      # noqa: E731
    assert "SORRY" not in say("he has some page with him") and "SORRY" in say("he has a page that says sorry")


def test_walking_in_through_the_hole_is_no_second_crash():
    out = _story(("living_room", _shot("a truck crashes through your wall", action=[CRASH]), _shot("your boss walks in", [("boss", "middle", "stand"), ("gus", "left", "stand")], [{"who": "boss", "do": "drive through", "what": "car", "to": "wall"}])))
    x = out[0]["shots"][1]
    assert not x.get("action") and next(c for c in x["cast"] if c["who"] == "boss")["does"] == "walk"


def test_who_is_wound_up_isnt_wound_up_again():
    wrap = {"who": "wife", "do": "wrap", "what": "bandages", "to": "gus"}
    two = (("wife", "left", "stand"), ("gus", "middle", "stand"))
    out = _story(("living_room", _shot("she winds you in bandages", two, [wrap]), _shot("enjoying it way too much", two, [wrap])))
    a, b = out[0]["shots"]
    assert a["action"] and not b.get("action") and next(c for c in b["cast"] if c["who"] == "gus")["dressed"] == "bandages"


def test_what_the_words_read_out_is_on_the_page():
    m = gags.whole({"words": "Then he holds up that page: office closed.", "gag": {"name": "read this", "a": "boss", "text": "WE'RE CLOSED"}})
    assert m["shot"]["cast"][0]["text"] == "OFFICE CLOSED"
    assert gags.whole({"words": "and he shows you a page", "gag": {"name": "read this", "text": "YOU'RE FIRED"}})["shot"]["cast"][0]["text"] == "YOU'RE FIRED"


def test_with_somebody_under_the_couch_they_point_at_the_truck(tmp_path):
    two = (("boss", "right", "stand"), ("gus", "middle", "crawl"))
    out = _story(("living_room", _shot("a truck crashes through your wall", action=[CRASH]), _shot("the couch lands on you", action=[COUCH]), _shot("that truck!", two, [{"who": "boss", "do": "hit", "to": "truck"}])))
    o = _orders(out, tmp_path)[2]
    boss = next(c for c in o["cast"] if c["who"] == "boss")
    assert not o.get("wall") and _truck(o)["in_wall"] and boss["beats"].get("R") and "couch" in [q["kind"] for q in o["objects"]]


def test_the_page_he_carried_shows_its_words_when_he_holds_it_up(tmp_path):
    x = _shot("then he holds up that page: office closed", [("boss", "middle", "hold")])
    x["cast"][0].update(holds="paper", text="OFFICE CLOSED")
    out = _story(("living_room", _shot("he carries a page", [("boss", "middle", "stand")], [{"who": "boss", "do": "clutch", "what": "paper"}]), x))
    assert "OFFICE CLOSED" in str(_orders(out, tmp_path)[1])


# ------------------------------------------------------------------------------------------ cartoon 54: a good plan, broken on the way from shot to shot
def _crowds(x):
    return [t["spot"] for t in x["things"] if t["kind"] == "crowd"]


def _thing(kind, spot="middle", text="", size=1.0):
    return {"kind": kind, "spot": spot, "text": text, "size": size, "color": "", "enters": "", "start": 1}


def _ride(**k):
    return {"who": "gus", "do": "carry", "to": "worker", "ends": "shoulders", **k}


def test_the_ride_is_over_when_the_picture_says_so_or_he_opens_a_door():
    x = {"say": "his friends come here.", "shows": "The builder is down from Gus's shoulders at the door.", "cast": [{"who": "worker", "does": "stand"}, {"who": "gus", "does": "stand"}]}
    assert lasting.ride_over(_ride(), x, "worker", "gus", [])
    assert lasting.ride_over(_ride(), dict(x, shows=""), "worker", "gus", [{"who": "worker", "do": "open", "to": "door"}])
    assert lasting.ride_over(_ride(), dict(x, shows="", cast=[{"who": "gus", "does": "pee dance"}]), "worker", "gus", [])
    assert not lasting.ride_over(_ride(), dict(x, shows="He lets go of one leg and waves at the door."), "worker", "gus", [])
    assert lasting.SET_DOWN.search("The builder has set Gus on his feet near the sign")


def test_one_crowd_and_a_line_is_the_crowd():
    line, back, left = _thing("line"), _thing("crowd", "back"), _thing("crowd", "left")
    assert [t["kind"] for t in lasting.one_crowd([line, back, left], 2)] == ["line"]
    assert lasting.one_crowd([back, left], 1) == [back]
    assert lasting.one_crowd([back, left], 0) == [left]


def test_the_crew_goes_quiet_and_stays_so_until_it_is_loud():
    was, crowd = {}, [_thing("crowd")]
    assert lasting.hush(crowd, "The crew goes quiet,", was)[0]["quiet"]
    assert lasting.hush(crowd, "and your son says, so gently,", was)[0]["quiet"]
    assert "quiet" not in lasting.hush(crowd, "They all cheer!", was)[0]


def test_whose_back_cracked_stays_bent_until_they_are_carried():
    bent, x = {}, lambda say, does="stand", **k: {"say": say, "cast": [{"who": "gus", "does": does, "holds": None, "next": None}], "action": [], **k}
    assert lasting.stoops(x("And your back goes crack.", "scream"), bent)["stoop"] == {"gus": "now"}
    assert lasting.stoops(x("The crew goes quiet,", "back crack"), bent)["cast"][0]["does"] == "stand"
    assert lasting.stoops(x("No kids?!"), bent)["stoop"] == {"gus": "still"}
    assert "stoop" not in lasting.stoops(x("He carries you out", action=[{"who": "worker", "do": "carry", "to": "gus"}]), bent)
    assert "stoop" not in lasting.stoops(x("Your back is killing you."), {})


def test_a_slap_in_their_own_face_is_the_facepalm():
    x = lasting.own_hands({"say": "until you remember", "shows": "his hand smacks onto his face", "cast": [{"who": "gus", "does": "flex", "next": None, "holds": None}], "action": [{"who": "gus", "do": "slap", "to": "gus", "word": "remember"}]})
    assert [(a["do"], a["to"], a["part"]) for a in x["action"]] == [("slap", "gus", "face")]
    y = lasting.own_hands({"say": "You slap your own forehead.", "shows": "", "cast": [{"who": "gus", "does": "facepalm", "next": None, "holds": None}], "action": []})
    assert [(a["do"], a["part"]) for a in y["action"]] == [("slap", "forehead")] and y["cast"][0]["does"] == "stand"


def test_he_sits_on_the_couch_the_plan_has_there():
    x = {"say": "you're grounded!", "shows": "", "cast": [{"who": "worker", "does": "sit", "spot": "right"}], "things": [_thing("couch", "right")], "action": []}
    got = lasting.takes_seat(x, {}, "living_room")
    assert [(a["who"], a["do"], a["to"], a["kept"]) for a in got] == [("worker", "sit", "couch", True)]
    assert not lasting.takes_seat(dict(x, things=[]), {}, "living_room")


def test_the_bare_room_of_the_rest_home_is_not_his_living_room():
    shot = lambda shows: {"say": "He wraps you up.", "shows": shows, "cast": [], "things": []}      # noqa: E731
    two = [{"place": "living_room", "shots": [shot("")]}, {"place": "bare living room", "shots": [shot("Gus is in the bare room of the rest home.")]}]
    assert lasting.rooms(two)[1]["place"] == "bare living room"
    two[1]["shots"][0]["shows"] = ""
    assert lasting.rooms(two)[1]["place"] == "living_room"


def test_a_tight_blanket_has_the_arms_in_it():
    a = {"do": "wrap", "what": "blankets", "to": "gus", "ends": ""}
    assert lasting.swaddled({"say": "He wraps you tight in a blanket"}, a)
    assert not lasting.swaddled({"say": "You sit there in a blanket"}, a)


def test_the_arms_stay_out_when_they_are_needed_later():
    row = lambda say, acts=(), holds=None: {"say": say, "cast": [{"who": "gus", "holds": holds}], "action": list(acts)}      # noqa: E731
    assert not lasting.uses_hands([{"shots": [row("a", holds="phone"), row("b"), row("c")]}], "b", "gus")
    assert lasting.uses_hands([{"shots": [row("b"), row("c", holds="parcel")]}], "b", "gus")
    assert lasting.uses_hands([{"shots": [row("b"), row("c", [{"who": "gus", "do": "hug"}])]}], "b", "gus")


# ------------------------------------------------------------------------------ the act the words tell (cartoon 55)
def _one(order, who):
    return next(c for c in order["cast"] if c["who"] == who)


def test_begging_on_the_knees_isnt_lying_at_somebodys_feet():
    hold = {"who": "gus", "do": "hold on to", "to": "worker"}
    two = (("gus", "left", "kneel"), ("worker", "right", "stand"))
    assert not acted.meant(_shot("On your knees, you beg him,", cast=two, action=[hold]))["action"]
    assert acted.meant(_shot("you beg him and grab his ankles", cast=two, action=[hold]))["action"]


def test_what_is_held_up_isnt_picked_up_from_the_floor():
    x = _shot("he holds up your clock", action=[{"who": "worker", "do": "pick up", "what": "clock"}], cast=(("worker", "middle", "hold"),))
    x["cast"][0]["holds"] = "clock"
    got = acted.meant(x)
    assert not got["action"] and got["cast"][0]["does"] == "raise"


def test_a_tool_nobody_needs_any_more_is_put_away():
    world = {"hammer": {"kind": "hammer", "held": "gus"}, "letter": {"kind": "letter", "held": "gus"}}
    acted.put_away(world, {"shots": [_shot("You smile")]})
    assert list(world) == ["letter"]
    world = {"hammer": {"kind": "hammer", "held": "gus"}}
    acted.put_away(world, {"shots": [_shot("You drop the hammer")]})
    assert world


def test_the_hole_is_looked_at_only_where_the_plan_has_it(tmp_path):
    hole = {"kind": "hole", "spot": "wall"}
    smash = {"who": "gus", "do": "hit", "to": "wall", "with": "hammer", "ends": "a hole"}
    out = _story(("living_room", _shot("you smash a hole in the wall", action=[smash], things=[hole]), _shot("and look at it", things=[hole]), _shot("Your boss sits down", cast=(("worker", "middle", "stand"),))))
    assert [bool(x.get("at_hole")) for x in out[0]["shots"]] == [True, True, False]
    last = _orders(out, tmp_path)[2]
    assert "hole" not in [o["kind"] for o in last.get("objects") or []]


def test_the_door_is_shut_in_her_face_from_the_inside(tmp_path):
    x = _shot("he shuts the front door in her face", cast=(("wife", "left", "stand"), ("worker", "right", "stand")), action=[{"who": "worker", "do": "close", "to": "door"}], place="street")
    o = _orders(_story(("street", x)), tmp_path)[0]
    assert _one(o, "worker")["beats"]["root"][0][2] > action.WALL_Y > _one(o, "wife")["at"][1]
    y = _shot("he locks up your house", cast=(("wife", "left", "stand"), ("worker", "right", "stand")), action=[{"who": "worker", "do": "close", "to": "door"}], place="street")
    o = _orders(_story(("street", y)), tmp_path)[0]
    assert all(row[2] < action.WALL_Y for row in _one(o, "worker")["beats"]["root"])


def test_shoved_out_of_the_door_comes_through_an_open_door(tmp_path):
    two = (("gus", "left", "stand"), ("worker", "right", "stand"))
    x = _shot("he shoves you flying out the door", cast=two, action=[{"who": "worker", "do": "push", "to": "gus"}], place="street")
    o = _orders(_story(("street", x)), tmp_path)[0]
    assert o["wall"]["open"] and _one(o, "gus")["shift"][-1][2] < -1
    y = _shot("he shoves you", cast=two, action=[{"who": "worker", "do": "push", "to": "gus"}], place="street")
    assert not (_orders(_story(("street", y)), tmp_path)[0].get("wall") or {}).get("open")


def test_dragged_by_the_hoodie_goes_backwards(tmp_path):
    two = (("gus", "left", "stand"), ("worker", "right", "stand"))
    x = _shot("he drags you back by your hoodie", cast=two, action=[{"who": "worker", "do": "drag", "to": "gus"}])
    g = _one(_orders(_story(("living_room", x)), tmp_path)[0], "gus")
    way = g["shift"][-1][1]
    assert abs(way) > .4 and g["turn"] * way < 0 and g["next"][0] == "stumble"


def test_stamping_so_fast_is_more_than_one_blow(tmp_path):
    x = _shot("you stamp so fast it smokes", action=[{"who": "gus", "do": "hit", "to": "table"}], cast=(("gus", "middle", "stand"),))
    o = _orders(_story(("living_room", x)), tmp_path)[0]
    assert sum(1 for row in _one(o, "gus")["beats"]["R"] if row[1] and row[1].get("swing")) >= 3
    assert _one(o, "gus")["does"] == "kneel"


def test_who_looks_in_through_the_window_is_behind_it(tmp_path):
    x = _shot("Your wife waves through the window", cast=(("wife", "middle", "wave"),), things=[{"kind": "window", "spot": "wall"}], shows="She stands outside and looks in.")
    o = _orders(_story(("living_room", x)), tmp_path)[0]
    assert _one(o, "wife")["at"][1] > action.WALL_Y


def test_a_fall_on_the_ground_ends_on_the_ground(tmp_path):
    x = _shot("you land on your ass", action=[{"who": "gus", "do": "fall onto", "to": "floor"}], place="street")
    g = _one(_orders(_story(("street", x)), tmp_path)[0], "gus")
    from builder import perform
    assert perform.FALLS_ON["floor"] == perform.FALLS_ON["ground"] == 0 and g["shift"][-1][2] == 0


def test_a_page_he_still_has_leaves_him_a_hand_to_point_with(tmp_path):
    paper = _shot("he picks up the page", cast=(("worker", "middle", "stand"),), action=[{"who": "worker", "do": "pick up", "what": "paper"}])
    out = _story(("living_room", paper, _shot("That's mine now!", cast=(("worker", "middle", "point"),))))
    o = _orders(out, tmp_path)[1]
    held = next(e for q in o["objects"] if q["kind"] == "paper" for e in q["events"] if e["do"] == "held")
    assert held["hand"] == "L" and _one(o, "worker")["does"] == "point"


def test_the_hand_that_is_laid_on_a_shoulder_stays_there():
    two = (("gus", "left", "stand"), ("worker", "right", "stand"))
    tap = {"who": "worker", "do": "tap", "to": "gus"}
    a = acted.meant(dict(_shot("buddy, it's a job.", cast=two, action=[tap]), deed="lays a hand on Gus's shoulder"))["action"][0]
    assert (a["do"], a["part"]) == ("feel", "shoulder")
    assert acted.meant(_shot("he taps you", cast=two, action=[tap]))["action"][0]["do"] == "tap"


def test_every_noise_an_action_asks_for_is_there():
    """Cartoon 56 was drawn to the end and then stopped, because the sound of its last kiss didn't exist."""
    import inspect
    import re

    from builder import noises
    asked = {n for n in re.findall(r'"([a-z ]+)"', inspect.getsource(action.heard).split("noise = ")[-1].split("}.get")[0])}
    assert {"pop", "slap", "punch", "paper rip"} <= asked & set(noises.NOISES)
    two = (("gus", "left", "stand"), ("wife", "right", "stand"))
    x = _story(("living_room", _shot("she kisses your cheek", cast=two, action=[{"who": "wife", "do": "kiss", "to": "gus"}])))[0]["shots"][0]
    x = dict(x, place="living_room", night=False, seconds=2.5, from_=0.0)
    assert "pop" in [n for _, n in action.heard(x)] and "pop" in [c["noise"] for c in noises.cues([x])]
    assert "pop" not in noises.MENU and len(noises.clip("pop"))


def test_a_noise_nobody_has_is_left_out(monkeypatch):
    from builder import noises
    monkeypatch.setattr(action, "heard", lambda x: [(0.5, "kazoo")])
    x = dict(_shot("he sighs"), place="living_room", night=False, seconds=2.5, from_=0.0)
    assert not noises.cues([x])


# ------------------------------------------------------------------------------------- nobody stays in the hole (cartoon 56)
OUT = {"who": "neighbor", "do": "peek out", "to": "hole"}
HOLE = {"kind": "hole", "spot": "wall", "size": 1.5}


def _hers(does="stand"):
    return (("gus", "left", "stand"), ("neighbor", "middle", does))


def _seen(say, shows, **k):
    return dict(_shot(say, **k), shows=shows)


def _in_hole(x):
    return [a["who"] for a in x["action"] if a["do"] == "peek out"]


def test_who_leaned_out_of_the_hole_isnt_in_it_for_the_rest_of_the_story(tmp_path):
    out = _story(("living_room", _seen("her head pops out", "Her head comes out of the hole.", cast=_hers(), action=[OUT], things=[HOLE]),
                  _seen("was that you?", "Her head is out of the hole.", cast=_hers(), things=[HOLE]),
                  _seen("Your landlady smiles.", "She wears a wide smile.", cast=_hers()),
                  _seen("Thank you, dear", "She pats his shoulder.", cast=_hers(), things=[HOLE])))[0]["shots"]
    assert [_in_hole(x) for x in out] == [["neighbor"], ["neighbor"], [], []]


def test_she_goes_back_through_the_hole_and_he_isnt_in_it(tmp_path):
    out = _story(("living_room", _seen("her head pops out", "Her head comes out of the hole.", cast=_hers(), action=[OUT], things=[HOLE]),
                  _seen("so she's coming over", "She nods and slides her head back through the wall. The hole is empty and Gus stands beside it.", cast=_hers(), things=[HOLE],
                        action=[{"who": "neighbor", "do": "push", "to": "wall"}, dict(OUT, who="gus")]),
                  _seen("There is no rest!", "Gus stands beside the empty hole.", things=[HOLE])))
    second, third = out[0]["shots"][1:]
    assert [(a["who"], a["do"], a.get("leaves")) for a in second["action"]] == [("neighbor", "peek out", True)] and not _in_hole(third)
    seat = _one(_orders(out, tmp_path)[1], "neighbor")["beats"]["seat"]
    assert 0 < seat["until"][0] < seat["until"][1] < 2.5


def test_they_look_down_at_him_from_above(tmp_path):
    out = _story(("living_room", _seen("they cheer", "The crowd leans over the edge above him.", cast=_hers(), action=[OUT], things=[HOLE])))
    o = _orders(out, tmp_path)[0]
    assert next(q for q in o["objects"] if q["kind"] == "hole")["at"][2] > 1.5


def test_a_hammer_in_the_hand_doesnt_stop_the_jump_or_the_fall(tmp_path):
    hold = {"who": "gus", "do": "pick up", "what": "hammer"}
    out = _story(("living_room", _shot("you grab a hammer", action=[hold]), _shot("you jump", cast=(("gus", "middle", "jump"),)), _shot("you trip", cast=(("gus", "middle", "trip"),)), _shot("no, you say", cast=(("gus", "middle", "trip"),))))
    got = [_one(o, "gus") for o in _orders(out, tmp_path)[1:]]
    assert [g["does"] for g in got] == ["jump", "trip", "trip"] and [bool(g.get("down")) for g in got] == [False, False, True]


def test_the_door_he_broke_is_the_door_that_lies_there(tmp_path):
    run = {"who": "gus", "do": "break through", "to": "door"}
    hole = {"kind": "door", "spot": "front door"}
    out = _story(("street", _seen("It falls flat with you on top.", "Gus lies flat on the door, his belly on it.", cast=(("gus", "front door", "trip"),), action=[run]), _shot("Was that you?", things=[hole])))
    first = _one(_orders(out, tmp_path)[0], "gus")
    assert first["next"][0] == "trip" and first["shift"][0][2] > first["shift"][-1][2] == 0
    assert action.BROKEN_DOOR.search("door hole") and action.BROKEN_DOOR.search("broken door") and not action.BROKEN_DOOR.search("front door")
    x = dict(_shot("he lies there"), things=[dict(_thing("door hole", "front door"))])
    world = _story(("street", _shot("you run through it", action=[run]), x))[0]["shots"][1]
    assert not world["things"] and [w["state"] for w in world["world"] if w["kind"] == "door"] == ["broken"]


def test_he_points_down_at_the_floor(tmp_path):
    x = _seen("Downstairs, he's busy!", "He thrusts his finger down towards the floor.", cast=(("gus", "middle", "point"),))
    hold = _shot("you grab a hammer", action=[{"who": "gus", "do": "pick up", "what": "hammer"}])
    g = _one(_orders(_story(("living_room", hold, x)), tmp_path)[1], "gus")
    assert min(row[1]["b"][2] for s in "RL" for row in g["beats"].get(s, []) if row[1] and "b" in row[1]) < .7
