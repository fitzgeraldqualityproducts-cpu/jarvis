"""What the cartoon can show, in words the writer uses, and how those become a drawing order for blender_worker.py.

The writer picks a place, people, things and a camera from these lists and says where they are with named spots. Anything
not on the lists is refused here, so a script can never ask for something the drawing step would have to fake."""
import math
import re

ROOM = {"middle": (0, -.1, 0), "left": (-.75, 0, 0), "right": (.75, -.1, 0), "front": (.1, -.75, 0), "back": (.1, .7, 0),
        "wall": (-1.75, 1.93, 1.85), "air": (0, -.6, 1.35), "in front of face": (-.3, -.5, 1.5)}
PLACES = {
    "living_room": {"about": "cosy living room: white couch, floor lamp, round rug, coffee table, big window with curtains",
                    "spots": dict(ROOM, **{"on couch": (.3, .98, .555), "curtain left": (-1.45, 1.72, .25), "curtain right": (2.4, 1.72, .25),
                                           "table": (.95, -.07, .39)})},
    "kitchen": {"about": "kitchen: stove, red fridge, long counter, toaster, window",
                "spots": dict(ROOM, stove=(-.55, 1.5, .93), counter=(.55, 1.5, .92), toaster=(-1.45, 1.5, 1.08), fridge=(2.0, .95, 0))},
    "bathroom": {"about": "bathroom: bathtub, toilet, sink and mirror, pink rug",
                 "spots": dict(ROOM, bathtub=(-.95, 1.2, .62), toilet=(1.75, 1.2, .46), sink=(.55, 1.6, .9))},
    "office": {"about": "office: two desks with computers, water cooler, plant",
               "spots": dict(ROOM, **{"left desk": (-1.35, 1.05, .77), "right desk": (1.4, 1.05, .77), "water cooler": (-2.2, 1.3, 0)})},
    "store": {"about": "supermarket: full shelves and a checkout", "spots": dict(ROOM, shelves=(0, 1.3, .27), checkout=(1.55, -.15, .95))},
    "street": {"about": "street in front of your house: front door, sidewalk, road, trees, neighbours' houses",
               "spots": {"middle": (0, -.1, 0), "left": (-.95, -.1, 0), "right": (.95, -.1, 0), "far right": (1.95, .1, 0), "front": (.1, -.75, 0),
                         "front door": (-.3, 2.0, 0), "window": (1.15, 2.85, 1.0), "roof": (.3, 3.6, 3.5), "road left": (-1.3, -1.9, 0),
                         "road": (1.95, -1.85, 0), "behind": (.2, .9, 0), "in front of face": (-.3, -.5, 1.5)}},
    "town": {"about": "the whole town seen from above (nobody stands here: use it for floods, fires, smoke, crowds)",
             "spots": {"middle": (0, 2.4, 0), "left": (-3.6, 3.7, .2), "right": (3.0, 3.7, .2), "far": (1.0, 8, .3),
                       "roof left": (-1.9, 4.6, .4), "roof right": (1.9, 5.8, .4), "roof near": (0, .9, .4)}},
    "space": {"about": "space, high above the Earth, everybody floats (for astronauts who can see the mess from up there)",
              "spots": {"middle": (0, -.1, 0), "left": (-.42, 0, 0), "right": (.42, -.1, 0), "front": (.1, -.75, 0)}},
}
CAST = {"gus": "the star: young man, messy blond hair, teal hoodie, jeans, red sneakers", "wife": "his wife",
        "neighbor": "old neighbour in a pink robe and curlers", "cop": "police officer", "worker": "worker in a helmet",
        "mailman": "mailman in light blue with a cap", "boss": "his boss in a dark suit", "brother": "his brother-in-law: red shirt, big beard", "astronaut": "astronaut in a white space suit"}
DOES = ("stand", "wave", "panic", "scream", "pour", "hips", "hold", "stumble", "swat", "raise", "point", "walk", "run", "facepalm", "shrug",
        "dance", "fall", "carry", "call", "announce", "sit", "sleep", "fly", "carried")
MOODS = ("neutral", "happy", "smug", "worried", "shocked", "angry", "dead inside", "scream")
HOLDS = ("bottle", "glass", "slipper", "phone", "bucket", "pan", "hammer", "money", "pizza", "cake", "sign", "duck", "cat", "paper", "megaphone", "dog", "cookie")
OBJECTS = ("bottle", "glass", "slipper", "bucket", "phone", "pan", "hammer", "pizza", "money", "cake", "sign", "boxes", "pizza boxes", "ladder", "cat",
           "duck", "hole", "car", "police car", "truck", "toast", "paper", "screen", "printer", "megaphone", "dog", "beam", "cookie", "chair")
THINGS = OBJECTS + ("papers", "stain", "fire", "smoke", "mosquito", "tag", "flood", "crowd", "jet", "paint", "ducks")
STAYS = ("stain", "fire", "smoke", "hole", "flood", "boxes", "pizza boxes", "ladder", "truck", "police car", "crowd", "jet", "papers", "printer", "paint", "ducks", "beam")   # damage doesn't undo itself
ENTERS = ("drops", "drives", "pops", "escapes")
WHOLE = ("flood", "papers", "ducks", "beam", "printer")          # one of each in a place, whatever spot it's given
BIG = ("truck", "car", "police car")                  # on the road, between the camera and the people: only in far shots
CAMERAS = ("wide", "medium", "close", "low", "high", "far", "thing")
DISTANCE = {"wide": 4.0, "medium": 2.45, "close": 1.75, "low": 2.2, "high": 3.0, "two": 3.4, "far": 9.0}      # as in blender_worker.camera
MOVES = ("push", "crash", "pull", "slide", "shake")
TURNS = {"camera": 0, "left": -55, "right": 55, "away": 170}


def menu():
    """The lists as the writer reads them."""
    places = "\n".join(f"- {k}: {v['about']}. Spots: {', '.join(v['spots'])}" for k, v in PLACES.items())
    return (f"PLACES:\n{places}\nPEOPLE: " + "; ".join(f"{k} ({v})" for k, v in CAST.items()) +
            f"\nACTIONS: {', '.join(DOES)}\nMOODS: {', '.join(MOODS)}\nCAN HOLD: {', '.join(HOLDS)}"
            f"\nTHINGS: {', '.join(THINGS)}. Each takes size 0.5-3 and color #hex. flood = liquid of any colour over the whole floor, size = "
            f"how deep; papers = loose sheets piling up over the whole floor, size = how deep (3 = up to the neck); boxes = moving boxes, pizza boxes = stacks of them (size = how many); hole = smashed wall (spot wall); jet = liquid bursting from it (same spot); sign, tag, truck, paper and screen show \"text\" (12 letters). screen = the email on an office computer (left desk or right desk, camera thing on that desk). sleep = lies on the floor asleep with Zzz; carried = hangs limp in the arms of the other person in the shot; fly = launched through the air. Someone who holds a sign or paper gets \"text\" too; a paper leaves the face free, a sign covers it. A pizza, cookie or cake in the spot \"in front of face\" is in the mouth of whoever the camera is on. printer = an office printer gone mad, throwing pages (its \"text\" = a big red button that says that). paint = \"text\" painted on every roof (town) or across the Earth (space). ducks = a crowd of hopping rubber ducks over the whole floor, size = how many. dog = a small fluffy white dog, wagging (\"text\" hoodie or tie dresses him, cookie puts one in his mouth). chair = the boss's big swivel chair; a dog, cat or duck in the same spot sits in it. beam = a low wooden beam across the room at forehead height, \"text\" on its sign. megaphone is held with the action announce. Town signs go on roof left, roof right, roof near and far.  enters: drops (falls in), "
            f"drives (rolls in), pops (jumps up, like toast), escapes (flies out through the window). Stay until \"gone\" lists them: {', '.join(STAYS)}."
            f"\nLAMP: \"lamp_falls\": true in a living_room shot knocks the lamp over; it stays down."
            f"\nCAMERA: {', '.join(CAMERAS)} (thing = a close look at one thing; far = the whole street, or the town from much higher up); moves: {', '.join(MOVES)}"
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
            cast.append({"who": c["who"], "spot": _pick(c.get("spot"), [k for k in spots if spots[k][2] < .1], "middle"), "does": _pick(c.get("does"), DOES, "stand"),
                         "mood": _pick(c.get("mood"), MOODS, "neutral"), "becomes": _pick(c.get("becomes"), MOODS, None),
                         "holds": _pick(c.get("holds"), HOLDS, None), "facing": _pick(c.get("facing"), TURNS, "camera"),
                         "text": str(c.get("text") or "")[:12], "mess": min(1.0, max(0.0, _num(c.get("mess"), 0))), "cream": bool(c.get("cream"))})
    if place == "town":
        cast = []
    things = [_thing(t, spots) for t in x.get("things") or [] if isinstance(t, dict) and t.get("kind") in THINGS][:5]
    if not cast and not things:
        return None
    cam = x.get("camera") if isinstance(x.get("camera"), dict) else {}
    return {"cast": cast[:3], "things": things, "gone": [k for k in x.get("gone") or [] if k in STAYS],
            "lamp_falls": bool(x.get("lamp_falls")) and place == "living_room", "shows": str(x.get("shows") or "")[:200],
            "camera": {"shot": _pick(cam.get("shot"), CAMERAS, "medium" if cast else "thing"), "move": _pick(cam.get("move"), MOVES, "push"),
                       "on": _pick(cam.get("on"), [c["who"] for c in cast] + list(spots), None)}}


def _thing(t, spots):
    k = t["kind"]
    home = {"hole": "wall", "jet": "wall", "toast": "toaster", "police car": "road left", "truck": "road", "car": "road", "mosquito": "in front of face"}.get(k)
    color = str(t.get("color") or "")
    return {"kind": k, "spot": home if k in ("hole", "jet") and home in spots else _pick(t.get("spot"), spots, home if home in spots else "front" if "front" in spots else "middle"),
            "size": min(3.0, max(.3, _num(t.get("size"), 1))), "text": str(t.get("text") or "")[:12],
            "color": color if re.fullmatch(r"#[0-9a-fA-F]{6}", color) else "", "enters": _pick(t.get("enters"), ENTERS, "")}


def carry(scenes):
    """The same scenes with damage carried on: a fire, flood or fallen lamp is still there in the next shot of that place, unless
    the shot says it's gone. Shots seen again show it as it was left (no second falling lamp, no flood rising from nothing)."""
    out, left = [], {}
    for s in scenes:
        shots = []
        for x in s["shots"]:
            was = left.setdefault(s["place"], {"things": {}, "lamp": False})
            for k in x["gone"]:
                was["things"] = {key: t for key, t in was["things"].items() if key[0] != k}
            things, seen = [], set()
            for t in x["things"]:
                key = (t["kind"], None if t["kind"] in WHOLE else t["spot"])
                old = was["things"].get(key)
                things.append(dict(t, before=old["size"] if old else 0, start=0 if old else .12))
                seen.add(key)
            things += [dict(t, before=t["size"], start=0, enters="") for key, t in was["things"].items() if key not in seen]
            for t in things:
                if t["kind"] in STAYS:
                    was["things"][(t["kind"], None if t["kind"] in WHOLE else t["spot"])] = t
            shots.append(dict(x, things=things[:7], lamp="falls" if x["lamp_falls"] and not was["lamp"] else "down" if was["lamp"] else ""))
            was["lamp"] = was["lamp"] or x["lamp_falls"]
        out.append(dict(s, shots=shots))
    return out


def _num(v, default):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def text(shot):
    """What a shot shows in a few words, to notice two that are the same."""
    return " ".join([shot["camera"]["shot"]] + [f"{c['who']} {c['does']} {c['mood']} {c['spot']} {c['holds'] or ''}" for c in shot["cast"]] +
                    [f"{t['kind']} {t['spot']}" for t in shot["things"]])


CALM = ("neutral", "happy", "smug")
QUIET = ("stand", "sit", "walk", "wave", "hold", "point", "hips")


def calm(shot):
    """True when a shot shows people just being there: nobody upset, nobody doing much, and nothing gone wrong around them."""
    return bool(shot["cast"]) and not shot["things"] and not shot["lamp_falls"] and all(
        c["does"] in QUIET and c["mood"] in CALM and c["becomes"] in (None, *CALM) and not c["mess"] for c in shot["cast"])


def opening(shot):
    """The first picture decides who keeps watching: a face near the camera that is already in trouble, never people far away in
    a tidy room. Changes the camera and the face, not what happens."""
    if not shot["cast"]:
        return shot
    cam = shot["camera"]
    who = next((c for c in shot["cast"] if c["who"] == cam["on"]), next((c for c in shot["cast"] if c["who"] == "gus"), shot["cast"][0]))
    moving = who["does"] in ("walk", "run")
    if cam["shot"] in ("wide", "high", "far", "medium"):
        cam = dict(cam, shot="medium" if moving or shot["things"] or who["holds"] else "close", on=who["who"])
    if cam["move"] in ("pull", "slide"):
        cam = dict(cam, move="push")
    cam = dict(cam, tight=True)                                     # on that one person, also when others are there
    cast = [dict(c, becomes="shocked") if c is who and c["mood"] in CALM and c["becomes"] in (None, *CALM) else c for c in shot["cast"]]
    return dict(shot, camera=cam, cast=cast)


def _clear(props, cast, view, focus, angle, back):
    """Moves tall boxes, ladders and crowds behind the people, so nothing big stands between the camera and somebody's face."""
    seen = next((c["at"] for c in cast if c["who"] == focus), None) or focus
    a, d = math.radians(angle), DISTANCE[view] * back
    eye = (seen[0] + math.sin(a) * d, seen[1] - math.cos(a) * d)

    def blocks(p, who):
        (x, y), (px, py) = who["at"], p["at"][:2]
        y += .8 if who["does"] in ("fall", "sleep") else 0          # lying on their back, head away from the camera
        if p["kind"] == "crowd":                                    # a wide block of people, four rows deep
            return py < y + .6 and py + 1.7 > eye[1]
        if math.hypot(px - x, py - y) < .45:                        # standing inside it
            return True
        if (2.0 if p["kind"] == "ladder" else .74) * p["size"] < (.35 if view == "low" else .9):
            return False                                            # low enough to look over
        dx, dy = eye[0] - x, eye[1] - y
        u = min(1.0, max(0.0, ((px - x) * dx + (py - y) * dy) / (dx * dx + dy * dy)))
        return math.hypot(px - x - u * dx, py - y - u * dy) < .4 * p["size"] + .25

    for p in props:
        if p["kind"] in ("boxes", "pizza boxes", "ladder", "crowd"):
            for who in sorted(cast, key=lambda c: c["at"][1]):      # the one furthest back last
                if blocks(p, who):
                    p["at"][1] = round(who["at"][1] + (.8 if who["does"] in ("fall", "sleep") else 0) + (.65 if p["kind"] == "crowd" else .35 + .4 * p["size"]), 3)


PRINTER = 1.0                     # at most this big: already as high as somebody's chest


def _printer(p, t, cast):
    """Puts a printer beside people instead of into them, or in the arms of the one who carries it."""
    p["size"] = min(p["size"], PRINTER if p["at"][2] < .3 else .75)
    for c in cast:
        if c["does"] == "carry" and math.hypot(c["at"][0] - p["at"][0], c["at"][1] - p["at"][1]) < .6:
            p["size"], p["at"] = .5, [c["at"][0], c["at"][1] - .5, .55]
            return
    near = [c for c in cast if abs(c["at"][1] - p["at"][1]) < .7]
    for c in near:
        gap = .42 * p["size"] + .42
        if abs(p["at"][0] - c["at"][0]) < gap:
            p["at"][0] = round(c["at"][0] + (gap if p["at"][0] >= c["at"][0] else -gap), 3)
    if cast:
        p["toss"] = 1 if p["at"][0] >= min(cast, key=lambda c: abs(c["at"][0] - p["at"][0]))["at"][0] else -1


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
        if c.get("cream"):
            p["cream"] = True
        if c["does"] == "carried":                                 # in the arms of whoever else is there
            if len(shot["cast"]) > 1:
                other = shot["cast"][1 if i == 0 else 0]
                p["in_arms"] = other["who"]
            else:
                p["does"] = "fly"
        if c["becomes"]:
            p["then"] = [c["becomes"], round(seconds * .3, 2)]
        if c["holds"]:
            p["holds"] = {c["holds"]: "both" if c["does"] == "carry" else "R"}
        if c.get("text"):
            p["text"] = c["text"]
            if c["holds"] == "paper":                              # from the side it's only an edge
                p["turn"] = max(-20, min(20, p["turn"]))
                if c["does"] == "hold" and any(t["kind"] == "papers" and t["size"] > 1.9 for t in shot["things"]):
                    p["does"] = "raise"                            # held up, out of the heap
        cast.append(p)
    for p in cast:                                                  # nobody stands hidden right behind somebody on their feet
        for o in cast:
            if .5 <= p["at"][1] - o["at"][1] and abs(p["at"][0] - o["at"][0]) < .5 and o["does"] not in ("sit", "sleep", "fall", "carried") and "in_arms" not in p:
                taken = [c["at"][0] for c in cast if c is not p]
                p["at"][0] = max((o["at"][0] - .75, o["at"][0] + .75), key=lambda x: min(abs(x - k) for k in taken))
    for p in cast:
        who = p.pop("in_arms", None)
        by = next((o for o in cast if o["who"] == who), None)
        if by:
            by["does"], by["turn"], p["turn"] = "carry", 0, 0
            p["at"] = [by["at"][0], by["at"][1] - .34]
    for t in shot["things"]:
        spot = spots[t["spot"]]
        machine = t["kind"] == "printer" or any(o["kind"] == "printer" and o["spot"] == t["spot"] for o in shot["things"])
        p = {"kind": t["kind"], "at": list(spot), "size": t["size"], "seed": seed % 7 + len(props), "color": t["color"], "start": t.get("start", 0)}
        if t["kind"] == "stain":
            p["at"][2] += .02
            p["r"] = .18 * t["size"]
        elif t["kind"] in ("tag", "sign", "truck", "paper", "screen", "printer", "paint", "beam", "dog"):
            p["text"] = t["text"] or {"tag": "NEW", "sign": "SORRY"}.get(t["kind"], "")
        if t["kind"] == "printer":                                  # as big as a person it would hide everybody
            _printer(p, t, cast)
        elif t["kind"] == "paper" and machine and spot[2] < .7:     # a page coming out of the printer's top, big enough to read
            top = next(o for o in shot["things"] if o["kind"] == "printer" and o["spot"] == t["spot"])
            size = min(top["size"], PRINTER)
            p["at"], p["size"] = [spot[0], spot[1] - .3 * size, round(spot[2] + (1.2 if top["text"] else .95) * size, 3)], min(1.3, max(1.0, t["size"]))
        if t["kind"] == "mosquito":
            p.update(fly=t["spot"] in ("air", "in front of face"), size=1.6 * t["size"])
        if t["kind"] in ("flood", "papers", "ducks"):
            p["before"] = t.get("before", 0)
        if t["kind"] in ("dog", "cat", "duck") and any(o["kind"] == "chair" and o["spot"] == t["spot"] for o in shot["things"]):
            p["at"][2] += .5
        if t["spot"] == "in front of face" and t["kind"] in OBJECTS and cast:      # that person's face, wherever they stand
            p["face"] = next((c for c in cast if c["who"] == shot["camera"]["on"]), cast[0])["who"]
            p["at"], p["rot"] = ([0, -.3, .02], [-1.2, 0, 0]) if t["kind"] == "cake" else ([0, -.27, .03], [math.pi / 2 if t["kind"] in ("pizza", "cookie") else 0, 0, 0])
            p["size"] = min(p["size"], {"pizza": .65, "cake": 1.2, "paper": .85}.get(t["kind"], 1.0))      # the eyes stay free
        if t["enters"]:
            p[t["enters"]] = True if t["enters"] in ("drops", "pops", "escapes") else (-7.0 if spot[0] < 0 else 7.0)
        props.append(p)
    cam, on = shot["camera"], shot["camera"]["on"]
    focus = on if on in CAST else list(spots[on]) if on else (cast[0]["who"] if cast else props[0]["at"])
    view = "sky" if place == "town" else cam["shot"]
    if view in ("low", "close", "medium") and any(t["kind"] == "printer" and t["spot"] == on for t in shot["things"]):
        view = "thing"                                              # aimed at the printer: that's what it's about
    if cast and isinstance(focus, list) and view in DISTANCE and view != "far":
        near = min(math.hypot(c["at"][0] - focus[0], c["at"][1] - focus[1]) for c in cast)
        if near > (1.6 if view == "wide" else 1.0):                 # aimed at a far window, the camera would leave everybody out
            focus = cast[0]["who"]
    if any(p["does"] in ("fly", "carried", "sleep") for p in cast) and view in ("medium", "close", "low", "two"):
        view = "wide"                                               # a whole body lying sideways needs the room
    if view == "close" and any({"megaphone", "sign", "cake"} & set(p.get("holds", {})) or "paper" in p.get("holds", {}) and p.get("text") for p in cast if p["who"] == focus):
        view = "medium"                                             # up close it hides the face, or its words are cut off
    reads = next((p for p in cast if "paper" in p.get("holds", {}) and p.get("text")), None)
    if reads and view in ("medium", "close", "low"):                # words are to be read: near whoever holds them, all of the page in it
        view, focus, cam = "medium", reads["who"], dict(cam, tight=True, move="push" if cam["move"] == "crash" else cam["move"])
    aloft = any(p["does"] == "raise" and p.get("holds") for p in cast)
    if aloft and view == "low":
        view = "medium"
    if view == "far" and place != "street":
        view = "wide"
    if view == "thing" and any(t["kind"] in ("flood", "papers", "ducks", "beam", "crowd", "car", "truck", "police car", "ladder", "pizza boxes") for t in shot["things"][:1]):
        view = "far" if place == "street" else "wide"               # too big for a close look
    if view == "low" and any(t["kind"] in ("flood", "papers") for t in shot["things"]):
        view = "medium"                                             # a camera at floor height would be under water
    if view == "thing" and any(t["kind"] == "screen" for t in shot["things"][:1]):
        view, focus = "screen", [focus[0], focus[1] + .185, 1.05]
    back = max([1.0] + [1.15 * t["size"] for t in shot["things"] if on and t["spot"] == on]) if view == "thing" else 1.7 if view == "sky" and cam["shot"] == "far" else 1.0
    if view == "thing" and any(t["kind"] == "dog" and t["spot"] == on for t in shot["things"]):
        lap = .5 if any(t["kind"] == "chair" and t["spot"] == on for t in shot["things"]) else 0
        focus, back = [focus[0], focus[1], focus[2] + .33 + lap], back * 1.25    # his face, not his feet
    if view == "sky" and any(t["kind"] == "paint" for t in shot["things"]):
        back = {"far": 1.15, "high": .85}.get(cam["shot"], .7)      # near enough to read the roofs
    if view in ("medium", "low", "wide") and len(cast) > 1 and place != "town" and not (cam.get("tight") and view != "wide"):
        xs = [c["at"][0] for c in cast]
        if max(xs) - min(xs) > 1.5 and view != "wide":              # they talk to each other, not across a hall
            mid, squeeze = sum(xs) / len(xs), 1.5 / (max(xs) - min(xs))
            for c in cast:
                c["at"][0] = round(mid + (c["at"][0] - mid) * squeeze, 3)
            xs = [c["at"][0] for c in cast]
        xs += [p["at"][0] for p in props if p["kind"] == "printer" and abs(p["at"][1] - cast[0]["at"][1]) < .7]      # it's one of them
        view, focus = "two" if view != "wide" else "wide", [sum(xs) / len(xs), cast[0]["at"][1], 1.0 if view != "wide" else .8]
        back = min(1.6, max(1.0, (max(xs) - min(xs) + 1.1) / (1.75 if view == "two" else 2.35)))      # both of them fit, arms and all
    if aloft and view in ("medium", "two"):                         # room for what's held above the head
        if view == "medium" and any("sign" in p.get("holds", {}) for p in cast):
            view, back = "wide", 1.02
        else:
            back = max(back, 1.35)
    if view == "medium" and any("megaphone" in p.get("holds", {}) and abs(p["turn"]) > 30 for p in cast):
        back = max(back, 1.3)                                       # seen from the side it sticks out a long way
    side = 0
    if view == "wide" and isinstance(focus, list) and len(cast) == 1:      # looking at a thing with somebody beside it: both of them
        focus = [round((focus[0] + cast[0]["at"][0]) / 2, 3), *focus[1:]]
    if reads and view == "medium":
        hand = reads["at"][0]                                       # somebody right behind the page would only be half a person
        cast = [c for c in cast if c is reads or not hand - 1.3 < c["at"][0] < hand]
        back, side = max(back, 1.15), -.2                           # the page is in the hand on the left of the picture
    beside = next((p for p in props if p["kind"] == "printer" and p["size"] > .5), None)
    if view == "medium" and beside and isinstance(focus, str):      # the printer is in the story: it stays in the picture
        dx = beside["at"][0] - next(c["at"][0] for c in cast if c["who"] == focus)
        if abs(dx) < 1.3:
            full = reads or any(c.get("holds") and abs(c["turn"]) < 30 for c in cast if c["who"] == focus)
            back, side = (max(back, 1.55), round(dx * .5 - .45, 3)) if full else (max(back, 1.4), round(dx * .5, 3))
    if view == "thing":                                             # a printer needs more room than a cup
        found = next((p for p, t in zip(props, shot["things"]) if t["kind"] == "printer" and (not on or t["spot"] == on)), None)
        if found:
            page = any(p["kind"] == "paper" and abs(p["at"][0] - spots[t["spot"]][0]) < .3 for p, t in zip(props, shot["things"]))
            focus, back = [found["at"][0], found["at"][1], round(found["at"][2] + (1.2 if page else .85) * found["size"], 3)], 1.9 if page else 1.4
            cam = dict(cam, move="push" if cam["move"] == "crash" else cam["move"])
            cast = []                                               # half a person at the edge only distracts
            found["toss"] = 4 * found.get("toss", 1)                # its pages fly well past the words on it
    if view != "far" and place == "street":
        props = [p for p in props if p["kind"] not in BIG]
    big = [p for p in props if p["kind"] in BIG]
    if big and view == "far":                                       # one vehicle at a time, with the people beside it, not behind it
        keep = max(big, key=lambda p: (p["kind"] == "truck", p.get("start", 0)))
        props = [p for p in props if p["kind"] not in BIG or p is keep]
        side = -1 if keep["at"][0] >= 0 else 1
        for i, c in enumerate(cast):
            c["at"][0] = side * (1.35 - .75 * i)
    if view == "thing":                                             # damage from before doesn't drift in front of a close look
        props = [p for p, t in zip(props, shot["things"]) if t.get("start", 0) or t["kind"] != "smoke" or list(spots[t["spot"]]) == focus] or props
    heap = max([t["size"] for t in shot["things"] if t["kind"] == "papers"] or [0])
    if view == "screen":                                            # nothing flies in front of words that must be read
        back = 1.15
        props = [p for p in props if p["kind"] != "papers"]
    if view in ("far", "sky"):
        focus = [0, .4, 0] if view == "far" else [0, 2.4, 0]
    angle = 0 if view in ("far", "sky") or place == "space" else (-14, 10, -6, 16)[seed % 4]
    if cast and view in DISTANCE:
        _clear(props, cast, view, focus, angle, back)
    move = "still" if cam["move"] == "slide" and any(c["does"] in ("walk", "run") for c in cast) else cam["move"]      # or they'd leave the picture
    out = {"set": place, "night": night, "seconds": seconds, "out": str(out), "cast": cast, "props": props, "seed": seed,
           "camera": {"shot": view, "move": move, "on": focus, "angle": angle, "back": back, "side": side, "over": round(.36 * heap + .55, 3) if heap else 0,
                      "up": .45 if view == "wide" and any(p["does"] == "raise" and "sign" in p.get("holds", {}) for p in cast) else 0}}
    if shot.get("lamp"):
        out["lamp_falls"] = .3 if shot["lamp"] == "falls" else -.7
    return out
