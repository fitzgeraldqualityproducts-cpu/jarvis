"""The everyday movements (builder/stock.py): each one is whole, on the planner's lists, reaches the drawing step, and counts when the words ask for it."""
import pytest

from builder import acting, artist, db, options, recorded, stage, stock


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    yield
    db.reset_connections()


def _shot(does, place="living_room", say="you stop there"):
    x = stage.tidy({"cast": [{"who": "gus", "spot": "middle", "does": does, "mood": "sad"}], "things": [], "camera": {"shot": "medium", "move": "still", "on": "gus"}}, place)
    return dict(x, say=say)


def test_every_movement_is_whole_and_stands_for_a_plain_gesture():
    assert len(stock.MOVES) >= 12
    for name, m in stock.MOVES.items():
        assert name not in stage.DOES and name not in recorded.MOVES and m["about"] and m["like"] and set(m["like"]) <= set(stage.DOES), name
        made, notes = artist._clean_action(dict(stock.every()[name]), m["about"])
        assert made and not notes and made["poses"] == m["poses"] and made["loop"] == m["loop"], name      # nothing outside what a body can do
        assert made["body"] == bool(m.get("body")), name            # legs that move are said to move, so a close picture steps back


@pytest.mark.parametrize("name", list(stock.MOVES))
def test_a_movement_is_on_the_lists_and_reaches_the_drawing_step(name, tmp_path):
    assert name in stage.names() and name in stage.menu()
    x = _shot(name)
    o = stage.order(x, "living_room", False, 3, tmp_path)
    assert x["cast"][0]["does"] == name and o["cast"][0]["does"] == name and o["learned"]["action"][name]["poses"]


def test_switched_off_the_plain_gesture_does_it(tmp_path):
    options.save({"body_moves": 0})
    o = stage.order(_shot("demand"), "living_room", False, 3, tmp_path)
    assert o["cast"][0]["does"] == "reach" and "EVERYDAY MOVES" not in stage.menu() and not stock.verbs()


@pytest.mark.parametrize("say, does", [("The boss holds his open palm out under your nose.", "demand"), ("so you hop to the office,", "hop"), ("She lets her shoulders fall and shakes her head.", "give up"),
                                       ("Ta-da, a repair guy!", "present"), ("You do a double take.", "double take"), ("She backs away from you.", "back off"), ("He taps his foot, arms crossed.", "wait"), ("His pocket buzzes,", "pocket buzz"), ("His head jerks round toward the front door.", "head snap"), ("Both his palms push down at the sun.", "push down")])
def test_the_words_of_a_shot_ask_for_it(say, does):
    assert any(does in fits for _, fits in acting.told(say))


@pytest.mark.parametrize("say", ["Birthday presents everywhere.", "He stretches out his arm and rings the bell.", "She listens to the radio.", "The roof sags."])
def test_words_that_mean_something_else_ask_for_none(say):
    assert not any(set(fits) & set(stock.MOVES) for _, fits in acting.told(say))


def test_every_old_movement_has_a_verdict_from_the_test_pictures():
    seen = [*stock.TRIED["clear"], *stock.TRIED["needs"], *stock.TRIED["weak"]]
    assert len(seen) == len(set(seen)) and set(seen) == {*stage.DOES, *recorded.MOVES} - {"scream", "shiver", "groove"}      # those three can't be judged from stills
    assert all(k in stage.menu() for k in stock.TRIED["weak"])


def test_a_buzzing_pocket_planned_as_a_plain_startle_becomes_the_look_down_at_the_hip():
    shot = {"say": "His pocket buzzes,", "deed": "jolts from the buzzing in his pocket", "cast": [{"who": "brother", "does": "startle", "holds": None}, {"who": "gus", "does": "hold", "holds": "phone"}]}
    assert [c["does"] for c in stock.exact(shot)["cast"]] == ["pocket buzz", "hold"]                  # cartoon 72, shot 32: he threw his arms out
    assert stock.exact(dict(shot, say="He jumps.", deed="jumps")) == dict(shot, say="He jumps.", deed="jumps")
    both = dict(shot, cast=[dict(c, does="startle", holds=None) for c in shot["cast"]])
    assert stock.exact(both) == both                                # whose pocket it is isn't clear: as planned
    full = dict(shot, cast=[dict(shot["cast"][0], holds="cake")])
    assert stock.exact(full) == full


def test_a_head_that_snaps_round_does_so_even_with_something_in_the_hands_and_the_watch_comes_up_to_the_eyes():
    shot = {"say": "and the doorbell rings.", "deed": "jerks his head round toward the front door", "cast": [{"who": "gus", "does": "startle", "holds": "cake"}]}
    assert stock.exact(shot)["cast"][0]["does"] == "head snap"      # cartoon 73, shot 8: he barely reacted
    assert min(p["head"]["turn"] for p in stock.MOVES["head snap"]["poses"]) <= -55
    assert max(p.get("left_arm", {}).get("forward", 0) for p in stock.MOVES["check watch"]["poses"]) >= 90      # shot 22: an arm across the chest

