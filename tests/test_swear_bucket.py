"""Cartoon 70 ("You Stub Your Toe Next to the Swear Bucket"): the dollar went to the floor, Gus vanished under the couch he held up and stayed under it for four shots, sat in Grandma's lap, and hid his wife."""
from tests.test_meals import carried, drawn, person, shot, thing
from tests.test_near_enough import _who


def test_a_dollar_goes_into_the_bucket_somebody_else_holds():
    x, = carried(shot("Fine, take your dollar,", [person("gus", holds="money"), person("wife", "left", holds="bucket")], acts=[{"who": "gus", "do": "put", "what": "money", "to": "bucket"}]), place="living_room")
    o = drawn(x, "living_room")
    bucket, bill = thing(o, "bucket"), thing(o, "money")
    held = [e for e in bucket["events"] if e["do"] == "held"]
    assert held and held[-1]["by"] == "wife" and held[-1]["hand"] == "both"
    end = next(e for e in bill["events"] if e["do"] == "rest")["at"]
    hands = [_who(o, "wife")["beats"][s][-1][1]["w"] for s in "RL"]
    assert end[2] > .7 and min(h[0] for h in hands) - .05 <= end[0] <= max(h[0] for h in hands) + .05


def test_the_couch_he_holds_up_falls_out_of_his_hands():
    a, b = carried(shot("You lift the couch,", [person("gus")], acts=[{"who": "gus", "do": "pick up", "what": "couch"}]),
                   shot("it lands on you,", [person("gus", holds="couch")], acts=[{"who": None, "do": "land on", "what": "couch", "to": "gus"}]), place="living_room")
    couch = thing(drawn(b, "living_room"), "couch")
    assert not any(e["do"] == "held" for e in couch["events"]) and any(e["do"] == "drive" for e in couch["events"])


def test_who_stands_in_the_next_picture_is_out_from_under_it():
    a = shot("The couch lands on you,", [person("gus")], acts=[{"who": None, "do": "land on", "what": "couch", "to": "gus"}])
    b = dict(shot("so you wind yourself in bubble wrap,", [person("gus")]), shows="Gus stands with the loose end of the wrap. Then: It goes round him.")
    c = dict(shot("and you wait there.", [person("gus")]), shows="Gus lies pinned under the couch.")
    assert not any(q["do"] == "land on" for q in carried(a, b, place="living_room")[1].get("action") or [])
    assert any(q["do"] == "land on" for q in carried(a, c, place="living_room")[1].get("action") or [])


def test_nobody_sits_down_in_her_lap():
    x, = carried(dict(shot("like a show's about to start.", [person("neighbor", does="sit"), person("gus", "left")]),
                      deed="leans forward on the couch, eyes fixed on Gus like a spectator", touch="she is sitting on the couch", shows="The neighbor sits back on the couch, looking at Gus. Then: She leans towards him.", doer="neighbor"), place="living_room")
    assert not any(a.get("who") == "gus" and a["do"] == "sit" for a in x.get("action") or [])


def test_she_pats_the_seat_and_stays_on_it():
    sit = shot("She sits down,", [person("neighbor"), person("gus", "right")], acts=[{"who": "neighbor", "do": "sit", "to": "couch"}])
    pat = shot("I paid for this seat.", [person("neighbor", does="sit"), person("gus", "right")], acts=[{"who": "neighbor", "do": "pat", "to": "couch"}])
    pat["must"] = {"people": ["neighbor"], "things": ["couch"]}
    x = carried(sit, pat, place="living_room")[1]
    assert [a["do"] for a in x["action"]] == ["sit", "pat"] and x["action"][0]["kept"]
    c = _who(drawn(x, "living_room"), "neighbor")
    assert c["beats"]["seat"]["kind"] == "sit" and any(isinstance(g, dict) and "w" in g for s in "RL" for _, g in c["beats"].get(s) or [])


def test_the_palms_of_a_monk():
    x, = carried(dict(shot("because you're a monk now.", [person("gus", does="bow")]), deed="presses his palms together in front of his chest and bows", doer="gus", shows="Gus stands upright. Then: He bows."), place="living_room")
    b = _who(drawn(x, "living_room"), "gus")["beats"]
    r, l = b["R"][-1][1]["b"], b["L"][-1][1]["b"]
    assert abs(r[0] - l[0]) < .1 and 1 < r[2] < 1.25


def test_he_points_down_at_his_own_foot():
    x, = carried(dict(shot("You explain it doesn't count with a broken toe,", [person("gus", does="refuse"), person("wife", "right")]), deed="points with his whole arm down at his bare foot while he argues", doer="gus"), place="living_room")
    assert x.get("points_down") == "gus"
    b = _who(drawn(x, "living_room"), "gus")["beats"]
    assert min(g["b"][2] for s in "RL" for _, g in b.get(s) or [] if isinstance(g, dict) and "b" in g) < .75
