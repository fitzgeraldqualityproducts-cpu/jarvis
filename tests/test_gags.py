"""Pictures that were tried out beforehand (builder/gags.py), and the causes story 52 was dropped for."""
import json

import pytest

from builder import db, drawable, gags, jokes, options, stage


@pytest.fixture(autouse=True)
def _fresh(tmp_path, monkeypatch):
    monkeypatch.setenv("JARVIS_STUDIO_DATA", str(tmp_path))
    db.reset_connections()
    monkeypatch.setattr(stage, "learned", lambda kind: {})
    yield
    db.reset_connections()


def _row(name, **k):
    return {"words": "and that is what happens to you now", "joke": "He never saw it coming", "big": True, "gag": {"name": name, "text": "SOLD", **k}}


@pytest.mark.parametrize("name", list(gags.GAGS))
def test_every_gag_can_be_put_together_in_all_its_places(name, tmp_path):
    g, drawn = gags.GAGS[name], 0
    for place in g["places"]:
        if place not in stage.places():
            continue
        m = gags.whole({**_row(name), "place": place})
        assert m.get("gag") == name and m["place"] == place and "$" not in json.dumps(m), place
        x = jokes.shots([m])[1]
        assert not x.get("left"), (place, x.get("left"))
        assert [a["do"] for a in x.get("action") or []] == [a["do"] for a in jokes.composed(m).get("action") or []], place
        assert stage.order(x, x["place"], False, x["seconds"], tmp_path, seed=1)["cast"]
        drawn += 1
    assert drawn


def test_who_what_and_the_words_come_from_the_story():
    got = gags.fill({"name": "hat", "a": "boss", "b": "neighbor", "x": "bucket", "place": "kitchen"})
    assert [c["who"] for c in got["shot"]["cast"]] == ["boss", "neighbor"] and got["shot"]["action"][0]["what"] == "bucket" and got["place"] == "kitchen"
    assert "boss" in got["joke"] and "bucket" in got["joke"]
    assert gags.fill({"name": "hat", "x": "truck"})["shot"]["action"][0]["what"] == "cake"      # nobody wears a truck
    assert gags.fill({"name": "hat", "a": "wife", "b": "wife"})["shot"]["cast"][1]["who"] != "wife"
    assert gags.fill({"name": "hat", "place": "rooftop"})["place"] != "rooftop"


def test_a_page_needs_words_and_an_unknown_name_is_ignored():
    assert gags.fill({"name": "read this"}) is None and gags.fill("nonsense") is None and gags.fill(None) is None
    m = {"words": "you kneel right there", "gag": {"name": "nonsense"}, "who": "gus", "does": "kneel"}
    assert gags.whole(m) == {"words": "you kneel right there", "who": "gus", "does": "kneel"}


def test_a_gag_that_keeps_failing_leaves_the_list():
    assert gags.failing([(1, "hat", False), (2, "hat", False), (3, "hat", True), (3, "soaked", False), (4, "soaked", False)]) == {"hat"}
    assert gags.failing([(1, "hat", True), (2, "hat", False), (3, "hat", True)]) == set()


def test_how_it_went_is_read_from_the_stories(monkeypatch):
    meta = {"drawable": {"jokes": [{"gag": "hat", "state": "shown"}, {"gag": "soaked", "state": "open", "missed": "soaked"}, {"missed": "mummy", "state": "simpler"}, {"gag": "slapped", "state": "untested"}, {"state": "open"}]}}
    monkeypatch.setattr(db, "q", lambda *a: [{"id": 7, "meta": json.dumps(meta)}])
    assert gags._tried() == [(7, "hat", True), (7, "soaked", False), (7, "mummy", False)]


def test_the_list_is_in_the_menu_and_can_be_switched_off(monkeypatch):
    monkeypatch.setattr(gags, "_tried", lambda *a: [(9, "hat", True), (8, "soaked", False), (7, "soaked", False), (6, "soaked", False)])
    text = stage.menu()
    assert "PICTURES THAT WORK" in text and "- mummy:" in text and "take others: hat, soaked" in text and "- soaked:" not in text and "$" not in gags.menu()
    monkeypatch.setattr(options, "all", lambda: {**options.DEFAULTS, "gags": 0})
    assert "PICTURES THAT WORK" not in stage.menu() and gags.asked() == ""


def test_the_story_check_takes_a_gag_by_name(monkeypatch):
    story = "You wake up late. Your wife puts the whole cake right on your head, and you fall over in the kitchen."
    rows = [{"words": "Your wife puts the whole cake right on your head,", "place": "kitchen", "gag": {"name": "hat", "b": "wife", "x": "cake"}},
            {"words": "and you fall over in the kitchen.", "place": "kitchen", "who": "gus", "do": "nonsense", "big": True, "instead": {"words": "and she drags you out by your feet.", "gag": {"name": "dragged by the feet", "b": "wife"}}}]
    monkeypatch.setattr(drawable.ask, "data", lambda *a, **k: {"moments": rows})
    got = drawable.ask_claude(story)
    assert got[0]["big"] and got[0]["gag"] == "hat" and got[0]["place"] == "kitchen" and got[1]["instead"]["gag"] == "dragged by the feet"
    new, moments, changed, lost = drawable._settle(story, got, lambda s: [])
    assert "drags you out by your feet" in new and len(changed) == 1 and not lost
    assert [m["gag"] for m in moments] == ["hat", "dragged by the feet"] and all(m["shot"]["cast"] for m in moments)


def test_a_moment_that_failed_can_get_a_gag():
    m = {"words": "and she throws you out", "joke": "Out he goes", "big": True, "place": "living_room", "who": "gus", "does": "stand"}
    got = jokes._with(m, {"gag": {"name": "thrown out", "b": "wife"}})
    assert got["gag"] == "thrown out" and got["place"] == "street" and got["words"] == m["words"] and got["big"]
    assert jokes._with(m, {"gag": {"name": "nonsense"}, "who": "gus", "does": "scream"})["does"] == "scream"


def _shot(words, cast, place="living_room", **k):
    return jokes.composed({"words": words, "big": True, "place": place, "shot": {"camera": {"shot": "medium", "on": cast[0]}, "cast": [{"who": w, "spot": s, "does": "pee dance"} for w, s in zip(cast, ("middle", "left", "right"))], **k}})


@pytest.mark.parametrize("words", ["and that line's now clear through your goddamn house.", "everybody has to stand in line", "a line of forty people waits outside", "everybody's looking at the back of the line."])
def test_a_waiting_line_is_a_line(words):
    t = _shot(words, ["neighbor", "mailman", "boss"])
    assert [k["kind"] for k in t["things"]] == ["line"] and len(t["cast"]) == 1 and not t.get("left")


@pytest.mark.parametrize("words", ["she draws a line on the floor", "you cross the finish line first", "he says the line again", "that's where you draw the line"])
def test_other_lines_are_not(words):
    assert "line" not in [k["kind"] for k in _shot(words, ["gus", "boss"])["things"]]


def test_throwing_yourself_across_a_thing_is_no_leaning():
    t = _shot("throw yourself across that goddamn toilet,", ["gus"], "bathroom", action=[{"who": "gus", "do": "lean on", "to": "toilet"}])
    assert t["action"][0]["do"] == "fall onto"
    t = _shot("you lean on that toilet,", ["gus"], "bathroom", action=[{"who": "gus", "do": "lean on", "to": "toilet"}])
    assert t["action"][0]["do"] == "lean on"


def test_standing_by_the_couch_leaves_the_couch_in_view():
    t = _shot("he's standing by your new white couch,", ["brother"])
    assert t["camera"]["shot"] == "wide" and t["cast"][0]["spot"] == "left"


def test_whoever_plans_and_writes_a_story_is_told_about_the_pictures():
    from builder import write
    assert "PICTURES THAT WORK" in write.PLAN_PROMPT and "in brackets" in write.STORY_PROMPT
