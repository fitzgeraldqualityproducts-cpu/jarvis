"""What the cartoon can show, in words the writer uses, and how those become a drawing order for blender_worker.py.

The writer picks a place, people, things and a camera from these lists and says where they are with named spots. Anything
not on the lists is refused here, so a script can never ask for something the drawing step would have to fake."""
PLACES = {
    "living_room": {"about": "cosy living room: white couch, floor lamp, round rug, coffee table, big window",
                    "spots": {"middle": (0, -.1, 0), "left": (-.75, 0, 0), "right": (.75, -.1, 0), "on couch": (.3, .98, .555),
                              "curtain left": (-1.45, 1.72, .25), "curtain right": (2.4, 1.72, .25), "table": (.95, -.07, .39),
                              "floor": (.1, -.7, .02), "air": (0, -.6, 1.35), "in front of face": (-.3, -.5, 1.5)}},
}
CAST = {"gus": "the star: egg-headed man, orange hair tuft and moustache, mustard shirt, suspenders", "wife": "his wife",
        "neighbor": "old neighbour in a pink robe and curlers", "cop": "police officer", "worker": "worker in a helmet",
        "boss": "his boss in a dark suit"}
DOES = ("stand", "wave", "panic", "scream", "pour", "hips", "hold", "stumble", "swat", "raise", "point", "walk", "run")
MOODS = ("neutral", "happy", "smug", "worried", "shocked", "angry", "dead inside", "scream")
HOLDS = ("bottle", "glass", "slipper")
THINGS = ("bottle", "glass", "stain", "fire", "mosquito", "tag")
CAMERAS = ("wide", "medium", "close", "low", "high", "thing")
MOVES = ("push", "crash", "pull", "slide", "shake")
TURNS = {"camera": 0, "left": -55, "right": 55, "away": 170}


def menu():
    """The lists as the writer reads them."""
    places = "\n".join(f"- {k}: {v['about']}. Spots: {', '.join(v['spots'])}" for k, v in PLACES.items())
    return (f"PLACES:\n{places}\nPEOPLE: " + "; ".join(f"{k} ({v})" for k, v in CAST.items()) +
            f"\nACTIONS: {', '.join(DOES)}\nMOODS: {', '.join(MOODS)}\nCAN HOLD: {', '.join(HOLDS)}"
            f"\nTHINGS: {', '.join(THINGS)} (a tag shows up to 12 letters; fire can be size 0.5-3)"
            f"\nCAMERA: {', '.join(CAMERAS)} (thing = a close look at one thing); moves: {', '.join(MOVES)}"
            f"\nFACING: {', '.join(TURNS)}")


def _pick(v, allowed, default):
    return v if v in allowed else default


def tidy(x, place):
    """One shot from the writer with only things that exist, or None when nothing would be on screen."""
    if not isinstance(x, dict) or place not in PLACES:
        return None
    spots = PLACES[place]["spots"]
    cast = []
    for c in x.get("cast") or []:
        if isinstance(c, dict) and c.get("who") in CAST and c["who"] not in [p["who"] for p in cast]:
            cast.append({"who": c["who"], "spot": _pick(c.get("spot"), spots, "middle"), "does": _pick(c.get("does"), DOES, "stand"),
                         "mood": _pick(c.get("mood"), MOODS, "neutral"), "becomes": _pick(c.get("becomes"), MOODS, None),
                         "holds": _pick(c.get("holds"), HOLDS, None), "facing": _pick(c.get("facing"), TURNS, "camera"),
                         "mess": min(1.0, max(0.0, _num(c.get("mess"), 0)))})
    things = [{"kind": t["kind"], "spot": _pick(t.get("spot"), spots, "floor"), "size": min(3.0, max(.3, _num(t.get("size"), 1))),
               "text": str(t.get("text") or "")[:12]}
              for t in x.get("things") or [] if isinstance(t, dict) and t.get("kind") in THINGS][:5]
    if not cast and not things:
        return None
    cam = x.get("camera") if isinstance(x.get("camera"), dict) else {}
    return {"cast": cast[:3], "things": things, "shows": str(x.get("shows") or "")[:200],
            "camera": {"shot": _pick(cam.get("shot"), CAMERAS, "medium" if cast else "thing"), "move": _pick(cam.get("move"), MOVES, "push"),
                       "on": _pick(cam.get("on"), [c["who"] for c in cast] + list(spots), None)}}


def _num(v, default):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def text(shot):
    """What a shot shows in a few words, to notice two that are the same."""
    return " ".join([shot["camera"]["shot"]] + [f"{c['who']} {c['does']} {c['mood']} {c['spot']} {c['holds'] or ''}" for c in shot["cast"]] +
                    [f"{t['kind']} {t['spot']}" for t in shot["things"]])


def order(shot, place, night, seconds, out, seed=0):
    """The drawing order for blender_worker.py."""
    spots = PLACES[place]["spots"]
    cast, props = [], []
    for i, c in enumerate(shot["cast"]):
        x, y, _ = spots[c["spot"]]
        while any(abs(x - o["at"][0]) < .55 and abs(y - o["at"][1]) < .5 for o in cast):
            x += .7                                            # two people never stand inside each other
        p = {"who": c["who"], "at": [x, y], "turn": TURNS[c["facing"]] + (6 if c["facing"] == "camera" else 0), "mood": c["mood"],
             "does": c["does"], "mess": c["mess"]}
        if c["becomes"]:
            p["then"] = [c["becomes"], round(seconds * .3, 2)]
        if c["holds"]:
            p["holds"] = {c["holds"]: "R"}
        cast.append(p)
    for t in shot["things"]:
        p = {"kind": t["kind"], "at": list(spots[t["spot"]]), "size": t["size"], "seed": seed + len(props)}
        if t["kind"] == "stain":
            p["r"] = .18 * t["size"]
        elif t["kind"] == "tag":
            p["text"] = t["text"] or "NEW"
        elif t["kind"] == "mosquito":
            p.update(fly=t["spot"] in ("air", "in front of face"), size=1.6 * t["size"])
        props.append(p)
    cam, on = shot["camera"], shot["camera"]["on"]
    focus = on if on in CAST else list(spots[on]) if on else (cast[0]["who"] if cast else props[0]["at"])
    return {"set": place, "night": night, "seconds": seconds, "out": str(out), "cast": cast, "props": props, "seed": seed,
            "camera": {"shot": cam["shot"], "move": cam["move"], "on": focus, "angle": (-14, 10, -6, 16)[seed % 4]}}
