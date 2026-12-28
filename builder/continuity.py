"""Does the story stay where it is? What code can tell about the shots in a row, before and after the drawing.

stage.carry() and action.carry() already keep every thing's place, holder and state. What they can't know is that a shot was planned somewhere the story never went: in cartoon 30 one shot of a
conversation in the living room was out on the street, and the next one was inside again.

settled()   the script with such a lonely jump brought back to where the story is
breaks()    {shot number: what doesn't go on from the shots before}, as suspects for the last look. A picture can still be right: Claude decides
No Claude calls."""
import re

GOES = re.compile(r"\b(?:go(?:es|ing)?|went|walk\w*|r[ua]n(?:s|ning)?|driv\w*|drove|leav\w*|left|arriv\w*|enter\w*|outside|inside|meanwhile|next (?:day|morning|week)|later|tomorrow|yesterday|back (?:home|at|in|to)|at (?:the|your|his|her|my) (?!same|end|door|table|phone)\w+|"
                  r"in(?:to)? (?:the|your|his|her|my) (?:office|kitchen|bathroom|street|car|house|store|garden|yard|garage|park|hospital|court\w*|church|school|gym|bar|plane|elevator|bedroom)|upstairs|downstairs|across the street|down the street|follow\w*|chas\w*|escap\w*|"
                  r"text\w*|call\w*(?! it\b| that\b| this\b)|phone\w*|whole town|neighborhood|remember|imagine\w*|dream\w*)\b", re.I)


def _elsewhere(scene, place, places):
    """Do the words of this scene themselves say it's somewhere else than in `place`?"""
    say = " ".join(x["say"] for x in scene["shots"])
    return bool(GOES.search(say)) or any(re.search(rf"\b{re.escape(p.replace('_', ' '))}\b", say, re.I) for p in places if p != place)


def lonely(script, sheet=None):
    """[(the scene, where it should be)]: one or two shots in another place between two scenes in one and the same place, though nobody went there and the
    beats (beats.py) say it's here. Without beats nothing is moved: cartoon 28 cut to both ends of a phone call, and that was right."""
    from builder import stage
    scenes, out, places = script["scenes"], [], stage.places()
    beats = (sheet or {}).get("beats") or []
    for a, s, b in zip(scenes, scenes[1:], scenes[2:]):
        if a["place"] != b["place"] or s["place"] == a["place"] or len(s["shots"]) > 2 or a.get("night") != b.get("night"):
            continue
        if any(x.get("when", "now") != "now" for x in s["shots"]) or _elsewhere(s, a["place"], places):
            continue
        meant = {beats[x["beat"] - 1]["place"] for x in s["shots"] if x.get("beat") and x["beat"] <= len(beats)} - {None}
        near = {x["beat"] for x in (a["shots"][-1], b["shots"][0]) if x.get("beat") and x.get("when", "now") == "now"}
        if meant != {a["place"]} and not (s["shots"][0].get("beat") in near and not meant - {a["place"], s["place"]}):      # nobody said it's here: two places at once can be meant, like both ends of a phone call
            continue
        used = {c["spot"] for x in s["shots"] for c in x["cast"]} | {t["spot"] for x in s["shots"] for t in x["things"]}
        out.append((s, a["place"], used))
    return out


def settled(script, sheet=None):
    """The script with every lonely jump back where the story is. The people, their actions and the words stay."""
    from builder import stage
    for s, place, _ in lonely(script, sheet):
        spots = list(stage.places()[place]["spots"])
        for x in s["shots"]:
            taken = set()
            for c in x["cast"]:
                if c["spot"] not in spots or c["spot"] in taken:
                    c["spot"] = next((p for p in ("middle", "left", "right", *spots) if p in spots and p not in taken), spots[0])
                taken.add(c["spot"])
            for t in x["things"]:
                if t["spot"] not in spots and t["spot"] not in ("air", "floor"):
                    t["spot"] = next((p for p in ("right", "left", *spots) if p in spots), spots[0])
            x["mended"] = [*(x.get("mended") or []), f"the story is still in the {place.replace('_', ' ')}"]
        s["place"] = place
    return script


def breaks(shots):
    """{shot number: suspicion} from the finished shots (video meta "shots"): a place for a moment only, or day in the middle of a night."""
    out = {}
    for n, (a, x, b) in enumerate(zip(shots, shots[1:], shots[2:]), 2):
        when = (x.get("asks") or {}).get("when", "now")
        if when != "now":
            continue
        if a.get("place") == b.get("place") != x.get("place") and not GOES.search(x["say"]):
            out[n] = f"it's in the {x['place']} for this one shot, and the shots around it are in the {a['place']}"
        if x.get("night") is not None and a.get("night") == b.get("night") != x["night"] and a.get("place") == x.get("place"):
            out[n] = "it's " + ("night" if x["night"] else "day") + " for this one shot"
    return out
