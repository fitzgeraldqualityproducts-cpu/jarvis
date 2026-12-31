"""An open hand held out, a "stop" hand, a thumb, a run for the door, and a front door that stays open (cartoon 67)."""
from pathlib import Path

import pytest

from builder import action, having, openhand, stage


def person(who, spot="middle", does="stand", **k):
    return {"who": who, "spot": spot, "does": does, "mood": "neutral", "holds": None, "facing": "camera", "next": None, "looks": None, "talks": False, "size": "", "wears": None, "text": "", "mess": 0.0, "cream": False, "becomes": None, **k}


def shot(cast, deed, touch="", acts=(), say="Something happens here,", doer=None, things=(), kind="medium"):
    return {"say": say, "cast": cast, "things": list(things), "gone": [], "lamp_falls": False, "camera": {"from": "front", "shot": kind, "move": "still", "on": cast[0]["who"]}, "doer": doer or cast[0]["who"], "deed": deed, "touch": touch,
            "shows": "", "when": "now", "pause": None, "stress": "", "feel": "funny", "sounds": [], "must": {"people": [c["who"] for c in cast], "things": []}, "whole": True, "action": [dict({"what": None, "to": None, "with": None, "ends": "", "text": "", "word": ""}, **a) for a in acts], "n": 0}


def carried(*shots, place="street"):
    return stage.carry([{"place": place, "night": False, "shots": list(shots)}])[0]["shots"]


def drawn(x, place="street", seconds=2.4):
    return stage.order(x, place, False, seconds, Path("x"), seed=1)


@pytest.mark.parametrize("deed,how", [
    ("holds his open palm out flat right in front of Gus", "palm"), ("holds her open palm out to Gus", "palm"), ("sticks out his hand for a tip", "palm"), ("holds his hand out and waits", "palm"),
    ("shoves his flat palm out toward the pizza guy to stop him", "stop"), ("holds up one flat palm to stop Gus", "stop"), ("thrusts his thumb up in front of the pizza guy's face and screams", "thumb"),
    ("leans in toward Gus and raises one finger while he talks", "finger"), ("steps up to Gus with one finger raised, talking", "finger"),
    ("raises his right hand high, palm open, to swear", None), ("walks up to her front door and reaches her hand out toward it", None), ("presses his thumb down on the phone screen", None), ("puts his hand to his chin and thinks", None)])
def test_the_words_say_what_the_hand_does(deed, how):
    assert openhand.own(deed) == how


@pytest.mark.parametrize("deed,text", [("holds his open palm out flat right in front of Gus", "palm"), ("shoves his flat palm out toward Gus to stop him", "stop"), ("thrusts his thumb up in front of Gus and screams", "thumb")])
@pytest.mark.parametrize("spots", [("left", "middle"), ("right", "middle")])
def test_the_hand_is_seen_between_the_two(deed, text, spots):
    x, = carried(shot([person("mailman", spots[0]), person("gus", spots[1])], deed, "", [{"who": "mailman", "do": "tap", "to": "gus"}] if text == "thumb" else []))
    o = drawn(x)
    hand = next(q for q in o["objects"] if q["kind"] == "hand")
    assert hand["text"] == text and hand["of"] == "mailman" and hand["events"][0]["by"] == "mailman"
    at = {c["who"]: action.math.fabs(c["at"][0]) and c["at"][0] or 0 for c in o["cast"]}
    root = next(c for c in o["cast"] if c["who"] == "mailman")["beats"]["root"][0][1]
    assert abs(root - at["gus"]) >= 1.1                              # room for it, and nobody is brought nearer afterwards
    side = hand["events"][0]["hand"]
    assert (side == "L") == (at["gus"] > root)                       # the arm on the other one's side
    if text != "thumb":
        far = [q["w"][0] for _, q in next(c for c in o["cast"] if c["who"] == "mailman")["beats"][side] if q]
        assert all(.4 < abs(q - root) < .7 and (q > root) == (at["gus"] > root) for q in far)


def test_the_pizza_is_in_the_other_hand():
    one = shot([person("mailman", "middle", "hold", holds="pizza"), person("gus", "right", "kneel")], "looks down at him", "the pizza in the pizza guy's hands")
    two = shot([person("mailman", "middle", "hold", holds="paper", text="YOU OWE $18"), person("gus", "right")], "holds his open palm out to Gus and waits", "the pizza on the pizza guy's other hand")
    x = carried(one, two)[1]
    assert x["cast"][0]["holds"] == "pizza"
    held = next(q for q in drawn(x)["objects"] if q["kind"] == "pizza")
    hand = next(q for q in drawn(x)["objects"] if q["kind"] == "hand")
    assert held["events"][0]["hand"] != hand["events"][0]["hand"]


def test_nobody_is_patted_when_the_plan_says_nobody_is_touched():
    folk = [person("mailman", "right", holds="pizza"), person("gus")]
    act = [{"who": "mailman", "do": "tap", "to": "gus"}]
    assert not openhand.meant(shot(folk, "steps up beside Gus with the pizza in his hands, talking to him", "the pizza in the pizza guy's hands", act), {}, "street")["action"]
    assert openhand.meant(shot(folk, "taps Gus on the shoulder", "the pizza guy's finger on gus's shoulder", act), {}, "street")["action"]


def test_the_body_does_what_the_words_say():
    x = openhand.meant(shot([person("gus", does="hips", next={"does": "shake head", "mood": "smug", "word": ""}, holds="phone")], "presses his lips shut and shakes his head hard"), {}, "street")
    assert x["cast"][0]["does"] == "shake head" and x["cast"][0]["next"] is None
    x = openhand.meant(shot([person("gus", does="tantrum"), person("mailman", "right")], "throws both arms out over the grass around him, still kneeling", "gus's knees on the grass"), {}, "street")
    assert x["cast"][0]["does"] == "kneel" and x["flings"] == "gus"
    assert {"L", "R"} <= set(drawn(x)["cast"][0]["beats"])


def test_he_runs_to_the_door_and_not_past_it():
    x, = carried(shot([person("gus", does="run")], "runs across the lawn toward his front door, arms pumping", say="You run for home, dripping,", kind="wide"))
    c = drawn(x)["cast"][0]
    assert x["goes_home"] == "gus" and c["shift"][-1][1] < 0 < c["shift"][-1][2] and abs(c["turn"]) > 90      # away from us, to the left, where the door is
    assert "goes_home" not in openhand.meant(shot([person("gus", does="run")], "runs down the street, screaming"), {}, "street")


def test_the_front_door_stays_open_behind_them():
    folk = lambda: [person("neighbor", "front door"), person("gus")]      # noqa: E731
    opens = shot(folk(), "opens the door wide", "", [{"who": "neighbor", "do": "open", "to": "door"}], say="She opens your front door.")
    talk = shot([person("gus")], "strains to speak", say="So say it,")
    shuts = shot(folk(), "pushes the front door shut", "", [{"who": "neighbor", "do": "close", "to": "door"}], say="And shuts the door.")
    a, b, c, d = carried(opens, talk, shuts, dict(talk))
    assert b.get("door_open") and drawn(b)["door_open"] and not d.get("door_open") and "door_open" not in drawn(d)


def test_a_phone_with_a_message_stands_beside_him():
    phone = {"kind": "phone", "spot": "front", "size": 2.5, "text": "TIP $900", "color": "", "enters": ""}
    x, = carried(shot([person("gus", "left"), person("mailman", "far right")], "freezes with his eyes popping", things=[phone]))
    o = drawn(dict(x, fix={"bring": ["phone"]}))
    p, gus = next(p for p in o["props"] if p["kind"] == "phone"), next(c for c in o["cast"] if c["who"] == "gus")
    assert "beside_who" not in p and abs(p["at"][0] - gus["at"][0]) >= .6 and p["size"] < 1


def test_what_she_holds_goes_to_the_other_hand_when_she_is_paid():
    one = shot([person("neighbor", "left", holds="bucket"), person("gus")], "hugs the bucket", "the bucket in her arms", [{"who": "neighbor", "do": "clutch", "what": "bucket"}])
    two = shot([person("gus", holds="money"), person("neighbor", "left")], "puts a stack of money into the neighbor's palm", "the money in gus's hand", [{"who": "gus", "do": "give", "what": "money", "to": "neighbor"}])
    o = drawn(carried(one, two)[1])
    side = {q["kind"]: [e["hand"] for e in q["events"] if e.get("by") == "neighbor"][-1] for q in o["objects"] if q["kind"] in ("bucket", "money")}
    assert side["bucket"] != side["money"]


def test_no_words_no_change():
    x = shot([person("gus", does="wave")], "waves at everybody")
    assert openhand.meant(x, {}, "street") is x
    assert having._free("waves at everybody", person("gus"), []) is None
