"""What happened stays so (builder/lasting.py): the causes cartoon 53 lost its pictures for."""
import pytest

from builder import db, gags, lasting, stage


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
