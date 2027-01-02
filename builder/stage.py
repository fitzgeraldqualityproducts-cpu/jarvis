"""What the cartoon can show, in words the writer uses, and how those become a drawing order for blender_worker.py.

The writer picks a place, people, things and a camera from these lists and says where they are with named spots. Anything
not on the lists is refused here, so a script can never ask for something the drawing step would have to fake.

The lists grow by themselves: what Jarvis learned to draw (artist.py) counts as one of them, under its own name."""
import copy
import math
import re

from builder import action, basics, bodies, moves, recorded, relations, perform, stock
from builder.feel import FEELS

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
    "basement": {"about": "the basement under a house: bare concrete walls, no window, shelves with old boxes, a boiler with pipes, wooden stairs. Whoever falls through a floor of the house lands here, and those upstairs look down through the hole in the ceiling (peek out)",
                 "spots": dict(ROOM, stairs=(1.9, .9, 0), shelves=(-1.7, 1.55, .9))},
    "store": {"about": "supermarket: full shelves and a checkout", "spots": dict(ROOM, shelves=(0, 1.3, .27), checkout=(1.55, -.15, .95))},
    "street": {"about": "street in front of your house: front door, sidewalk, road, trees, neighbours' houses",
               "spots": {"middle": (0, -.1, 0), "left": (-.95, -.1, 0), "right": (.95, -.1, 0), "far right": (1.95, .1, 0), "front": (.1, -.75, 0),
                         "front door": (-.3, 2.0, 0), "window": (1.15, 2.85, 1.0), "roof": (.3, 3.6, 3.5), "road left": (-1.3, -1.9, 0),
                         "road": (1.95, -1.85, 0), "behind": (.2, .9, 0), "in front of face": (-.3, -.5, 1.5)}},
    "rooftop": {"about": "your house with a tall ladder against it. middle, left, right, front and back are ON the roof, and nobody down in the street can be seen from there: a crowd that looks up at somebody belongs to the place street; on ladder and ladder top are people climbing; edge = "
                         "hanging off the roof by the hands; ladder foot and ground are down on the lawn",
                "spots": {"middle": (.1, .1, 0), "left": (-.65, .1, 0), "right": (.85, .05, 0), "front": (.1, -.45, 0), "back": (.2, .95, 0), "on ladder": (-2.13, -.3, -2.0),
                          "ladder top": (-1.88, -.3, -.8), "edge": (.1, -1.28, -1.75), "edge right": (1.05, -1.28, -1.75), "ladder foot": (-2.42, -.35, -3.3),
                          "ground": (-.5, -2.0, -3.3), "ground right": (.6, -2.0, -3.3), "air": (0, -.6, 1.35), "in front of face": (-.3, -.5, 1.5)}},
    "town": {"about": "the whole town seen from above (nobody stands here: use it for floods, fires, smoke, crowds)",
             "spots": {"middle": (0, 2.4, 0), "left": (-3.6, 3.7, .2), "right": (3.0, 3.7, .2), "far": (1.0, 8, .3),
                       "roof left": (-1.9, 4.6, .4), "roof right": (1.9, 5.8, .4), "roof near": (0, .9, .4)}},
    "space": {"about": "space, high above the Earth, everybody floats (for astronauts who can see the mess from up there)",
              "spots": {"middle": (0, -.1, 0), "left": (-.42, 0, 0), "right": (.42, -.1, 0), "front": (.1, -.75, 0)}},
}
CAST = {"gus": "the star: young man, messy blond hair, teal hoodie, jeans, red sneakers", "wife": "his wife (in a white wedding dress and veil in every scene whose words say bride, veil, altar, wedding or wedding dress)",
        "neighbor": "old neighbour in a pink robe and curlers", "cop": "police officer", "worker": "worker in a helmet",
        "mailman": "mailman in light blue with a cap", "boss": "his boss in a dark suit", "brother": "his brother-in-law: red shirt, big beard", "astronaut": "astronaut in a white space suit"}
DOES = ("stand", "wave", "panic", "scream", "pour", "hips", "hold", "stumble", "swat", "raise", "point", "walk", "run", "facepalm", "shrug",
        "dance", "fall", "carry", "call", "announce", "sit", "sleep", "fly", "carried", "kick", "stomp", "jump", "cheer", "gasp", "look around", "turn",
        "pick up", "drop", "throw", "reach", "shove", "hug", "pull", "cry", "laugh", "think", "nod", "shake head", "type", "kneel", "duck down",
        "trip", "knock", "stand up", "cut", "eat", "sneak", "climb", "hang", "crawl", "shiver", "wipe sweat", "fan")
FLAT = ("fall", "sleep", "trip")                                  # ends up on the floor
GOES = ("walk", "run", "sneak")
UP = re.compile(r"\b(?:wak\w*|woke|up|stand\w*|stood|jump\w*|leap\w*|run\w*|ran|walk\w*|crawl\w*|go|goes|get|gets)\b", re.I)      # somebody who slept is on their feet again
DOWN = re.compile(r"\b(?:floor|carpet|rug|ground)\b", re.I)
COUCH = (-.08, .93, .55)          # who sleeps on it: where, and how high it is
LEAVES = re.compile(r"\b(?:leaves|(?:he|she|they|just|has|wife) left|walks? (?:out|off|away)|storms? (?:out|off)|runs? (?:out|off|away)|is gone)\b", re.I)
LYING = ("sleep", "fly", "carried", "crawl")
AIMED = ("kick", "shove", "reach", "point", "hug", "pull", "knock", "throw", "pick up", "swat")      # done to somebody or something: they face it
HITS = {"kick": .34, "shove": .36, "swat": .46, "knock": .13}                 # when it lands, seconds after the action starts
MOODS = ("neutral", "happy", "smug", "worried", "shocked", "angry", "dead inside", "scream", "confused", "sad", "scared", "excited", "disbelief", "frustrated")
HOLDS = ("bottle", "glass", "slipper", "phone", "bucket", "pan", "hammer", "money", "pizza", "pizza slice", "cake", "sign", "duck", "cat", "paper", "megaphone", "dog", "cookie", "clock", "knife", "parcel", "notice", "remote", "vase", "cone", "pillow")
OBJECTS = ("bottle", "glass", "slipper", "bucket", "phone", "pan", "hammer", "pizza", "pizza slice", "money", "cake", "sign", "boxes", "pizza boxes", "ladder", "cat",
           "duck", "hole", "curtain", "car", "police car", "truck", "toast", "paper", "screen", "printer", "megaphone", "dog", "beam", "cookie", "chair", "clock", "bed", "knife", "parcel",
           "notice", "remote", "vase", "cone", "stool", "tv", "toilet", "bathtub", "couch", "table", "fridge", "water cooler", "thermostat", "pillow", "box wall")
THINGS = OBJECTS + ("papers", "stain", "fire", "smoke", "mosquito", "tag", "flood", "crowd", "jet", "paint", "ducks", "line")
STAYS = ("stain", "fire", "smoke", "hole", "flood", "boxes", "pizza boxes", "ladder", "truck", "police car", "crowd", "jet", "papers", "printer", "paint", "ducks", "beam", "bed")   # damage doesn't undo itself
ENTERS = ("drops", "drives", "pops", "escapes")
LOW_HEAP = .12                                                       # of loose sheets, where somebody is down on the floor
SOOT = re.compile(r"\b(?:black|dark|covered|smeared|grey|gray) (?:\w+ )?(?:with|in|from) (?:\w+ )?(?:soot|smoke|ash(?:es)?)\b|\bsooty\b|\bsoot (?:all over|on) (?:his|her|their|your) \w+", re.I)
WHOLE = ("flood", "papers", "ducks", "beam", "printer")          # one of each in a place, whatever spot it's given
PHONE = .45                                                        # a phone with a message on it, next to people: a third of a metre
SMALL = ("phone", "glass", "bottle", "money", "toast", "cookie", "knife", "slipper", "hammer")
BIG = ("truck", "car", "police car")                  # on the road, between the camera and the people: only in far shots; else at the curb behind them
CURB = .95
CAMERAS = ("wide", "medium", "close", "low", "high", "far", "thing", "face", "shoulder", "top")
DISTANCE = {"wide": 4.0, "medium": 2.45, "close": 1.75, "low": 2.2, "high": 3.0, "two": 3.4, "far": 9.0, "face": 1.2, "shoulder": 2.4, "top": 1.75}      # as in blender_worker.camera
MOVES = ("push", "crash", "pull", "slide", "shake", "still", "track", "pan", "tilt", "arc")
SIDES = {"front": 0, "left": -32, "right": 32}
TURNS = {"camera": 0, "left": -55, "right": 55, "away": 170}


def learned(kind):
    """{name: recipe} of what Jarvis taught himself to draw: kind = thing, place, person or action."""
    from builder import artist
    return {**recorded.every(), **stock.every(), **artist.known(kind)} if kind == "action" else artist.known(kind)


def places():
    """Every place there is, the learned ones too, with their spots."""
    more = learned("place")
    return dict(PLACES, **{k: {"about": r["about"], "spots": {**{a: v for a, v in ROOM.items() if r["inside"] or a != "wall"}, **{a: tuple(v) for a, v in r["spots"].items()}}}
                           for k, r in more.items()}) if more else PLACES


def _people():
    return (*CAST, *learned("person"))


def _does():
    return (*DOES, *learned("action"))


def _stays(kind):
    return kind in STAYS or bool((learned("thing").get(kind) or {}).get("stays"))


def _goes(does):
    return does in GOES or bool(recorded.MOVES.get(does, {}).get("goes"))


def names():
    """Everything that can be drawn, by name only."""
    from builder import artist
    more = {k: list(artist.ready(k)) for k in artist.KINDS}
    return (f"places: {', '.join([*PLACES, *more['place']])}. people: {', '.join([*CAST, *more['person']])}. actions: {', '.join([*DOES, *(recorded.MOVES if recorded.on() else ()), *(stock.MOVES if stock.on() else ()), *more['action']])}. "
            f"things: {', '.join([*THINGS, *more['thing']])}. actions that touch something (kind touch): {', '.join([*action.VERBS, *moves.offered()])}.")


def menu(new=False):
    """The lists as the writer reads them, with what was learned since. new: it may also ask for something that isn't there yet (artist.INVITE)."""
    from builder import artist, gags, reportcard, showable
    return _menu() + recorded.menu() + stock.menu() + action.menu() + artist.menu() + gags.menu() + reportcard.menu() + (showable.refused() if new else "") + (artist.INVITE if new and artist.on() else "")


def _menu():
    places = "\n".join(f"- {k}: {v['about']}. Spots: {', '.join(v['spots'])}" for k, v in PLACES.items())
    return (f"PLACES:\n{places}\nPEOPLE: " + "; ".join(f"{k} ({v})" for k, v in CAST.items()) +
            f"\nACTIONS: {', '.join(DOES)}\nMOODS: {', '.join(MOODS)}\nCAN HOLD: {', '.join(HOLDS)}"
            f"\nTHINGS: {', '.join(THINGS)}. Each takes size 0.5-3 and color #hex. flood = liquid of any colour over the whole floor, size = "
            f"how deep; papers = loose sheets piling up over the whole floor, size = how deep (3 = up to the neck); boxes = moving boxes, pizza boxes = stacks of them (size = how many); box wall = boxes or presents (color #d8382c) piled up right in front of the shut door, as high as the door; hole = smashed wall (spot wall); jet = liquid bursting from it (same spot); sign, tag, truck, paper and screen show \"text\" (12 letters). screen = the email on an office computer (left desk or right desk, camera thing on that desk). tag = a name tag on the chest of whoever stands in the same spot, \"text\" = the name, size 2-3 = covered in them; crawl = on all fours, also like a cat or a dog; duck down = on the knees with both hands on the cheeks, scared; sleep = lies asleep with Zzz, on the bed when there's one in the same spot; clock = a ringing alarm clock; bed = a whole bed (set it up in any room to make a bedroom); a phone among the THINGS with \"text\" is a big phone showing that message (camera thing); carried = hangs limp in the arms of the other person in the shot; fly = launched through the air. parcel = one box to deliver, carried in both arms with the action carry, \"text\" = the name on it. Someone who holds a sign or paper gets \"text\" too; a paper leaves the face free, a sign covers it. A pizza, cookie or cake in the spot \"in front of face\" is in the mouth of whoever the camera is on. cone = the white plastic cone a vet puts round a neck: with \"put\" to a person, or with the words \"wearing a cone\", they have it on. printer = an office printer gone mad, throwing pages (its \"text\" = a big red button that says that). paint = \"text\" painted on every roof (town) or across the Earth (space). ducks = a crowd of hopping rubber ducks over the whole floor, size = how many; line = a long line of people waiting one behind the other, hopping from one leg to the other. dog = a small fluffy white dog, wagging (\"text\" hoodie or tie dresses him, cookie puts one in his mouth). chair = the boss's big swivel chair; a dog, cat or duck in the same spot sits in it. beam = a low wooden beam across the room at forehead height, \"text\" on its sign. megaphone is held with the action announce. Town signs go on roof left, roof right, roof near and far.  enters: drops (falls in), "
            f"drives (rolls in), pops (jumps up, like toast), escapes (flies out through the window). Stay until \"gone\" lists them: {', '.join(STAYS)}."
            f"\nLAMP: \"lamp_falls\": true in a living_room shot knocks the lamp over; it stays down."
            f"\nCAMERA: {', '.join(CAMERAS)} (thing = a close look at one thing; far = the whole street, or the town from much higher up); moves: {', '.join(MOVES)}"
            f"\nFACING: {', '.join(TURNS)}"
            "\nHOW THE NEW ACTIONS LOOK: gasp = jumps back, hands to the cheeks; stomp = a tantrum; turn = whips round to us; pick up = bends down and takes what they "
            "hold; drop = it slips out of their hand; throw = hurls what they hold; pull = tugs with all their weight; type = thumbs on a phone they hold, or keys; kneel = begs; "
            "duck down = folds up small; trip = falls flat on the face (fall = onto the back); sneak = tiptoes; crawl = on hands and knees; climb = up the ladder and hang = dangles from the roof's edge (both only in the rooftop place; anyone on a ladder or edge spot stays on it, whatever else they do there); cut = saws with a knife; cry = fountains of tears. "
            "shiver = hugs itself, rubs the arms and trembles; wipe sweat = a hand along the forehead; fan = waves air at the own face. "
            "kick, shove, swat and knock hit whoever or whatever stands next to them, and it shakes or stumbles."
            + bodies.menu() + "\nMORE CAMERA: face = only the face, for the moment it sinks in; shoulder = past one person's shoulder at the face of the other, for arguments (two people); "
            "top = from above, somebody small and helpless; low = from the floor, somebody scary or big. Moves: track = runs along beside them; pan = swings over to \"to\" (a person or spot) "
            "halfway, to reveal it; tilt = from the feet up to the face; arc = circles them; still = doesn't move, for a deadpan joke. \"from\": front, left or right.")


def _pick(v, allowed, default):
    return v if v in allowed else default


def tidy(x, place):
    """One shot from the writer with only things that exist, or None when nothing would be on screen."""
    if not isinstance(x, dict) or place not in places():
        return None
    spots, people, acts, own = places()[place]["spots"], _people(), _does(), learned("thing")
    x = dict(x, things=[dict(t, kind=action.known(t["kind"])) if isinstance(t, dict) and isinstance(t.get("kind"), str) else t for t in x.get("things") or []],
             cast=[dict(c, holds=action.known(c["holds"])) if isinstance(c, dict) and isinstance(c.get("holds"), str) else c for c in x.get("cast") or []])
    holds = (*HOLDS, *(k for k, r in own.items() if r["held"]))
    cast = []
    for c in x.get("cast") or []:
        if isinstance(c, dict) and c.get("who") in people and c["who"] not in [p["who"] for p in cast]:
            cast.append({"who": c["who"], "spot": _pick(c.get("spot"), [k for k in spots if spots[k][2] < .1], "middle"), "does": _pick(c.get("does"), acts, "stand"),
                         "mood": _pick(c.get("mood"), MOODS, "neutral"), "becomes": _pick(c.get("becomes"), MOODS, None),
                         "holds": _pick(c.get("holds"), holds, None), "facing": _pick(c.get("facing"), TURNS, "camera"),
                         "next": _next(c.get("then"), acts), "looks": c.get("looks") if c.get("looks") in (*people, *spots, "camera") else None, "talks": bool(c.get("talks")),
                         "size": _pick(c.get("size"), relations.TINY, ""), "wears": relations.material(c.get("wears")) or (c["wears"] if c.get("wears") in (*HOLDS, *own) and relations.worn_on(c["wears"]) else None),
                         "text": str(c.get("text") or "")[:14], **({"body": b} if (b := bodies.tidy(c.get("body"))) else {}), "mess": min(1.0, max(0.0, _num(c.get("mess"), 0))), "cream": bool(c.get("cream"))})
    if place == "town":
        cast = []
    things = [_thing(t, spots) for t in x.get("things") or [] if isinstance(t, dict) and (t.get("kind") in THINGS or t.get("kind") in own or t.get("kind") in action.WALLED and place not in ("town", "space", "rooftop"))][:5]
    for c, raw in ((c, next(q for q in x["cast"] if isinstance(q, dict) and q.get("who") == c["who"])) for c in cast):      # eyes, finger or body at a thing: "looks": "dog" was thrown away, and he pointed at his wife over the dog's head (story 93)
        at = next((t for t in things if t["kind"] == raw.get("looks") and t["spot"] not in ("wall", "air", "in front of face")), None)
        if at and not c["looks"]:
            c.update(looks=at["spot"], at_thing=at["kind"])
    refused = []                                                    # what the plan wants done and nobody can draw: told, never dropped in silence
    acts = action.tidy(x.get("action"), cast, things, place, spots, people, refused)
    if not cast and not things and not acts:
        return None
    cam = x.get("camera") if isinstance(x.get("camera"), dict) else {}
    if place == "rooftop":                                          # what covers a floor would hang in the air
        things = [t for t in things if t["kind"] not in (*WHOLE, *BIG, "ladder", "crowd", "line", "hole", "jet", "stain")]
    for c in cast:
        c.update(_aloft(c, place))
    if not cast and not things and not acts:
        return None
    return {**({"action": acts} if acts else {}), **({"refused": refused} if refused else {}), "cast": cast[:3], "things": things, "gone": [k for k in x.get("gone") or [] if isinstance(k, str) and _stays(k)],
            "lamp_falls": bool(x.get("lamp_falls")) and place == "living_room", "shows": str(x.get("shows") or "")[:200],
            "feel": str(x.get("feel") or "").lower() if str(x.get("feel") or "").lower() in FEELS else None,
            "pause": _pick(x.get("pause"), ("short", "long"), None), "stress": str(x.get("stress") or "")[:30],
            "camera": {**({"from": cam["from"]} if cam.get("from") in SIDES else {}), **({"to": cam["to"]} if cam.get("to") in [c["who"] for c in cast] + list(spots) else {}),
                       "shot": _pick(cam.get("shot"), CAMERAS, "medium" if cast else "thing"), "move": _pick(cam.get("move"), MOVES, "push"),
                       "on": _pick(cam.get("on"), [c["who"] for c in cast] + list(spots), None)}}


ON_LADDER, ON_EDGE = ("on ladder", "ladder top"), ("edge", "edge right")


def _aloft(c, place):
    """Climbing and hanging need a ladder and a roof: who does either is put where it's possible, and in every other place it becomes something close."""
    does, then = c["does"], c["next"]
    if place != "rooftop":
        near = {"climb": "reach", "hang": "panic"}
        return {"does": near.get(does, does), "next": dict(then, does=near.get(then["does"], then["does"])) if then else None}
    if "climb" in (does, (then or {}).get("does")) and c["spot"] not in ON_LADDER:
        return {"spot": "on ladder"}
    if "hang" in (does, (then or {}).get("does")) and c["spot"] not in ON_EDGE:
        return {"spot": "edge"}
    return {}


def _next(x, acts):
    """The second thing somebody does in a shot: {"does", "mood", "word": it starts as this word is said}, or None."""
    if not isinstance(x, dict) or x.get("does") not in acts or x["does"] in ("carry", "carried"):
        return None
    return {"does": x["does"], "mood": _pick(x.get("mood"), MOODS, None), "word": str(x.get("word") or "")[:30]}


def _thing(t, spots):
    k = t["kind"]
    home = {"hole": "wall", "jet": "wall", "toast": "toaster", "police car": "road left", "truck": "road", "car": "road", "mosquito": "in front of face"}.get(k)
    color = str(t.get("color") or "")
    return {"kind": k, "spot": home if k in ("hole", "jet") and home in spots else _pick(t.get("spot"), spots, home if home in spots else "front" if "front" in spots else "middle"),
            "size": min(3.0, max(.3, _num(t.get("size"), 1))), "text": str(t.get("text") or "")[:14],
            "color": color if re.fullmatch(r"#[0-9a-fA-F]{6}", color) else "", "enters": _pick(t.get("enters"), ENTERS, "")}


BRIDE = re.compile(r"\b(?:brides?|veil|altar|vows|wedding(?! ring| invit| cake| photo| pic| paper| licen| certificate| form| contract| gift| present| video))\b", re.I)


def _still_asleep(x, place, asleep):
    """The people of a shot, with who sleeps (or fakes it) still lying there. asleep = who did in the shots before, kept up to date. In cartoon 27 Gus fakes being asleep on his couch for a whole
    story: he lay on the rug in front of it, and stood there with open eyes whenever somebody else did something."""
    out, say = [], x.get("say") or ""
    busy, hit = {a.get("who") for a in x.get("action") or []}, {a.get("to") for a in x.get("action") or []}
    for c in x["cast"]:
        who, then = c["who"], (c.get("next") or {}).get("does")
        if who in asleep and c["does"] == "stand" and not then and who not in busy | hit and not (who == "gus" and UP.search(say)):
            c = dict(c, does="sleep", awake=c["mood"] in ("scream", "shocked", "scared"), holds=None)
        if c["does"] == "sleep" and then not in ("stand up", "get up") and not _goes(then):
            asleep.add(who)
        elif not (c["does"] == "stand" and not then and who in hit) and then != "sleep":
            asleep.discard(who)
        if c["does"] == "sleep" and place == "living_room" and c["spot"] in ("middle", "left", "right", "back", "on couch") and who not in busy | hit and not DOWN.search(say) and then not in GOES + FLAT + ("stand up",) \
                and not any(t["kind"] in ("bed", "couch") for t in x["things"]) and not any(o.get("couch") for o in out):
            c = dict(c, couch=True)
        out.append(c)
    return out


LASTS = ("flood", "fire", "stain", "hole", "paint", "beam")          # nobody forgets these between two shots
CLEARED = re.compile(r"\b(?:mop\w*|clean\w*|wip(?:e|es|ed|ing)|sweep\w*|swept|scrub\w*|dry|dries|dried|drain\w*|pump\w*|evaporat\w*|extinguish\w*|(?:put\w*|go\w*|went|soak\w*|suck\w*)(?: \w+){0,3} (?:out|up)|fix\w*|repair\w*|"
                     r"patch\w*|plaster\w*|gone|vanish\w*|disappear\w*|no more|later|tomorrow|tonight|next (?:day|morning|week|month|year))\b", re.I)


def really_gone(x, before="", jump=False):
    """What of "gone" may go. Damage goes only when the words of this shot or the one before tell of it or time has passed: in cartoon 26 the plan dried a flooded office from one second to the next."""
    said = jump or CLEARED.search(before + " " + (x.get("say") or ""))
    return [k for k in x["gone"] if said or k not in LASTS]


LATER = re.compile(r"\b(?:morning|tomorrow|next (?:day|week|month|year)|(?:days?|weeks?|months?|years?) later|sunrise|dawn|noon|daylight|all day|earlier|yesterday|ago)\b", re.I)
WASHED = re.compile(r"\b(?:washed|showers|showered|scrubbed|wip(?:es|ed) (?:it|yourself|himself|your face|his face)(?: \w+)? off|clean again|squeaky clean)\b", re.I)
HOMES = re.compile(r"living|kitchen|bath|bed|street|rooftop|garage|garden|yard|porch|hall")      # places where one evening goes on
HUGS_IT = re.compile(r"\b(?:hug|clutch|cradl|squeez)\w*(?: \w+){0,3} (?:box|parcel|package|bag|bucket|cake|fridge|pillow|phone|vase)\b", re.I)
ON_THEM = re.compile(r"\bwear(?:s|ing)?\b|\bon (?:your|his|her|the)(?: \w+)? (?:head|face)\b", re.I)


def _evening(scenes):
    """The same scenes, where a home stays dark once night has come, until the words say it's another day. In cartoon 28 the sun shone through the window between two shots of one evening.
    The first scene doesn't count (it can be a look ahead), and work isn't home."""
    from builder import lasting
    out, dark, up = [], False, False
    for i, s in enumerate(scenes):
        said = " ".join(x.get("say") or "" for x in s["shots"])
        if aside(s):
            out.append(s)
            continue
        up = not s.get("night") and bool(lasting.SUN_UP.search(said)) or up and not lasting.EVENING.search(said)
        if LATER.search(said) or up and not s.get("night"):
            dark = bool(s.get("night"))
        elif up:                                                    # a look back at the night before doesn't put the sun out again (cartoon 77, shots 35 to 42)
            pass
        elif s.get("night"):
            dark = dark or i > 0 and s["place"] != "basement"     # it's dark down there at noon as well: he came up and it was night (cartoon 73, shot 30)
        elif dark and HOMES.search(s["place"]):
            s = dict(s, night=True)
        out.append(s)
    return out


ON_CALL = ("cry", "run", "walk", "sneak", "nod", "shake head", "panic", "scream", "gasp", "sit", "stand", "look around", "stumble", "stomp", "turn", "kneel", "jump")      # goes on with a phone at the ear
HANDS_OFF = ("drop", "throw", "pick up", "sleep", "fall", "fly", "carried", "trip", "crawl", "climb", "hang")


def _calling(x, held):
    """The people of a shot, with the phone at the ear of whoever is in a call (beats.py says who). In cartoon 28 it was gone from the ear as soon as somebody cried, walked or only listened.
    held = what everybody had in their arms before: it's under the other arm now, not vanished."""
    talks = "phone" in str(x.get("deed") or "").lower()               # a pat on the side doesn't take the phone away from the ear (cartoon 38, shot 18)
    busy = {a.get("who") for a in x.get("action") or [] if not a.get("kept") and not (talks and a["do"] in PATS)}
    out = []
    for c in x["cast"]:
        does, then = c["does"], (c.get("next") or {}).get("does")
        on = c["who"] in (x.get("on_phone") or ()) or does == "call" and then in (None, *ON_CALL)      # nobody calls with an empty hand
        if on and c["who"] not in busy and not {does, then} & set(HANDS_OFF):
            box = c["holds"] if c["holds"] == "parcel" else held.get(c["who"])
            c = dict(c, phone=True, holds="phone", does="call" if does in ("type", "stand", "hold", "carry") else does, **({"under_arm": "parcel"} if box == "parcel" else {}))
        elif c["holds"] or not on:
            held[c["who"]] = c["holds"]
        out.append(c)
    return out


ON_PART = re.compile(r"\b(?:on|to|against|across|over) (?:your|his|her|gus's|my|their) (\w+)\b", re.I)
PATS = ("feel", "pat", "tap", "poke", "slap", "rub", "wipe", "scratch")
ARMFUL = ("parcel", "suitcase", "bag", "pillow", "cake", "bucket", "vase", "pizza box")      # what is hugged itself when somebody who holds it "hugs"


GOODBYE = re.compile(r"\b(?:there goes|goodbye|bye|gone|lost|loses?|costs?|flies|fly(?:ing)?)\b.*\b(rent|money|savings|paycheck|cash|bucks|dollars)\b|\b(rent|money|savings|paycheck|cash)(?:'s| is| are)? (?:gone|flies|flying|goes)\b", re.I)


def _money_goes(x):
    """Money that is lost leaves the hand or the pocket where it can be seen. It was only drawn as a stack in the air, or already lay on the floor (cartoon 47, shots 7 and 45)."""
    say, told = x.get("say") or "", f"{x.get('say') or ''} {x.get('shows') or ''}"
    acts = x.get("action") or []
    if any(a.get("do") == "drop" and a.get("what") == "money" for a in acts):
        return dict(x, action=[dict(a, ends=a.get("ends") or ("out of the pocket" if re.search(r"\bpockets?\b", told, re.I) else "")) if a.get("do") == "drop" and a.get("what") == "money" else a for a in acts],
                    things=[t for t in x["things"] if not (t["kind"] == "money" and t.get("enters"))])
    lost = next((t for t in x["things"] if t["kind"] == "money" and t.get("enters") in ("escapes", "drops")), None)
    m = GOODBYE.search(say)
    who = x["camera"]["on"] if x["camera"]["on"] in {c["who"] for c in x["cast"]} else next((c["who"] for c in x["cast"]), None)
    if acts or not who or not (lost and lost["enters"] == "escapes" or m and (lost or any(c["holds"] == "money" for c in x["cast"]))):
        return x
    return dict(x, things=[t for t in x["things"] if t is not lost], cast=[dict(c, does="stand", next=None) if c["who"] == who else c for c in x["cast"]],
                action=[{"who": who, "do": "drop", "what": "money", "to": None, "with": None, "ends": "flies away", "text": "", "word": next((g for g in m.groups() if g), "") if m else ""}])


def _doer(x):
    """Whoever does it is in the picture: three men shrank back from a slice nobody held out to them (cartoon 48, shot 17)."""
    here, folk = [c["who"] for c in x["cast"]], _people()
    gone = next((a["who"] for a in x.get("action") or [] if a.get("who") in folk and a["who"] not in here and not a.get("kept") and a.get("to") in here), None)
    if not gone:
        return x
    cast, busy = list(x["cast"]), {n for a in x["action"] for n in (a.get("who"), a.get("to"))}
    if len(cast) > 2:
        spare = next((c for c in reversed(cast) if c["who"] not in busy and any(o is not c and o["does"] == c["does"] for o in cast)), None)
        if not spare:
            return x
        cast.remove(spare)
    spot = next(k for k in ("left", "right", "middle") if k not in [c["spot"] for c in cast])
    return dict(x, cast=[*cast, dict(action._person(gone, spot), facing="right" if spot == "left" else "left")])


FISTS = re.compile(r"\b(?:throws?|raises?|pumps?|punch\w*|lifts?|thrusts?)\b[^.]{0,24}\b(?:fists?|arms)\b(?!\s+(?:at|down|on|around))|\bcheers\b", re.I)


def _celebrates(x):
    """"He throws both fists up and cheers", planned as sitting there with a happy face: they do it (cartoon 47, shot 37)."""
    one = x["cast"][0] if len(x["cast"]) == 1 else None
    if not one or not FISTS.search(x.get("shows") or "") or one["does"] not in ("stand", "sit", "hips") or (one.get("next") or {}).get("does") or one["holds"] or one["mood"] not in ("excited", "happy", "smug", "proud", "love") \
            or any(a.get("do") not in ("sit",) for a in x.get("action") or []):
        return x
    return dict(x, cast=[dict(one, does="cheer")])


def _as_said(x):
    """A shot whose picture mixes up what the words are about: "hugging his big box" isn't a hug for somebody else, and a cake somebody is wearing stays on their head."""
    say, holder = x.get("say") or "", next((c["who"] for c in x["cast"] if c["holds"]), None)
    if holder and HUGS_IT.search(say):
        x = dict(x, cast=[dict(c, does="stand") if c["does"] == "hug" and c["who"] != holder else c for c in x["cast"]])
    full = {c["who"]: c["holds"] for c in x["cast"] if c["holds"] in ARMFUL}
    if full and any("hug" in (c["does"], (c.get("next") or {}).get("does")) for c in x["cast"] if c["who"] in full):      # arms round a box: that's held tight, nobody is walked up to with it (37, shots 13, 17 and 23)
        hugs = [c["who"] for c in x["cast"] if c["who"] in full and "hug" in (c["does"], (c.get("next") or {}).get("does"))]
        x = dict(x, cast=[dict(c, does="stand" if c["does"] == "hug" else c["does"], next=None if (c.get("next") or {}).get("does") == "hug" else c.get("next")) if c["who"] in hugs else c for c in x["cast"]])
        if not any(a.get("who") in hugs for a in x.get("action") or []):
            x["action"] = [*(x.get("action") or []), *({"who": w, "do": "clutch", "what": full[w], "to": None, "with": None, "ends": "", "text": "", "word": ""} for w in hugs)]
    where = ON_PART.search(say)
    if where and perform.SAME.get(where.group(1).lower(), where.group(1).lower()) in perform.PARTS:      # "his big hand on your forehead": there, not somewhere on them
        people, spot = {c["who"] for c in x["cast"]}, perform.SAME.get(where.group(1).lower(), where.group(1).lower())
        if any(a.get("do") in PATS and a.get("to") in people and not a.get("part") for a in x.get("action") or []):
            x = dict(x, action=[dict(a, part=spot) if a.get("do") in PATS and a.get("to") in people and not a.get("part") else a for a in x["action"]])
    if re.search(r"\bshak(?:e|es|ing)\b", say, re.I) and any(a.get("do") == "pick up" and "shak" in str(a.get("ends") or "") and action.rattles(a.get("what")) for a in x.get("action") or []):
        x = dict(x, action=[dict(a, do="shake", to=a["what"], what=None) if a.get("do") == "pick up" and action.rattles(a.get("what")) else a for a in x["action"]])
    if any(a.get("do") == "drag" and re.search(r"ankle|feet|foot|leg", str(a.get("ends") or "")) for a in x.get("action") or []) and not re.search(r"\b(?:ankles?|feet|foot|legs?|heels?)\b", f"{say} {x.get('joke') or ''} {x.get('touch') or ''} {x.get('deed') or ''} {x.get('shows') or ''}", re.I):      # the picture's own words count too: dragged on by the ankles for two more shots, he stood there (cartoon 64, shots 25 and 26)
        x = dict(x, action=[dict(a, ends="") if a["do"] == "drag" else a for a in x["action"]])      # "so you drag him out to see": by the arm, on his feet
    x = _doer(_money_goes(_celebrates(x)))
    if ON_THEM.search(say):
        people = {c["who"] for c in x["cast"]}
        x = dict(x, action=[dict(a, do="put", ends="") if a["do"] == "throw" and a.get("what") == "cake" and a.get("to") in people - {a.get("who")} else a for a in x.get("action") or []]) if x.get("action") else x
    return x


def _together(order, shot):
    """Two people who talk aren't at the two edges with nothing in between (cartoon 33, shot 42): they come nearer to each other, and the camera to them."""
    cast, view = order["cast"], order["camera"]["shot"]
    if view not in ("wide", "high", "two", "medium", "low") or not 2 <= len(cast) <= 3 or shot.get("action") or order["camera"].get("move") == "pan" or any(t["kind"] not in ("papers", "flood", "smoke", "crowd", "stain", "fire", "jet") for t in shot["things"]):
        return order
    if any(c.get("on") or c.get("z") or _goes(d) or d in ("fall", "sleep", "dance") for c in cast for d in (c["does"], (c.get("next") or [""])[0])):
        return order
    row = sorted(cast, key=lambda c: c["at"][0])
    wide, most = row[-1]["at"][0] - row[0]["at"][0], 1.0 * (len(cast) - 1)
    if wide > most + .15:
        mid = (row[-1]["at"][0] + row[0]["at"][0]) / 2
        for c in row:
            c["at"][0] = round(mid + (c["at"][0] - mid) * most / wide, 3)
        on = order["camera"]["on"]
        if isinstance(on, list):
            on[0] = round(mid + (on[0] - mid) * most / wide, 3)
        if view in ("wide", "high") and not any(t["kind"] == "crowd" for t in shot["things"]):
            order["camera"]["back"] = round(order["camera"]["back"] * .82, 3)
    if view in ("two", "wide", "high") and not any(t["kind"] == "crowd" for t in shot["things"]) and isinstance(order["camera"]["on"], list) and not order["camera"].get("up") and not any("raise" in (c["does"], (c.get("next") or [""])[0]) for c in cast):      # no further away than it takes to have them all in: half of the picture was floor and ceiling (cartoon 38, shot 10)
        need = (max(abs(c["at"][0] - order["camera"]["on"][0] - order["camera"].get("side", 0)) for c in cast) + .32) / (.298 if view == "two" else .337)
        order["camera"]["back"] = round(min(order["camera"]["back"], max(2.6 if view == "two" else 3.2, need * (1.08 if view == "two" else 1.3)) / DISTANCE[view]), 3)
    return order


CROWDED = re.compile(r"\b(?:every(?:body|one)|crowd|(?:whole|entire) (?:street|block|town|neighbou?rhood|office|room)|neighbou?rs|people|they all|all of them|guests|mourners|line|queue)\b", re.I)


AT_SOMEBODY = ("tell off", "demand")      # drawn with one arm straight out to the left of the picture


def _arm_at(order, shot):
    """An arm that jabs at somebody goes to where that one is: turned to him, her arm went out past him into the room (scoreboard 2, cartoon 33, shot 5)."""
    where = lambda c: (((c.get("beats") or {}).get("seat") or {}).get("at") or ((c.get("beats") or {}).get("root") or [[0, *c["at"][:2]]])[-1][1:])[0]      # noqa: E731
    for c in order.get("cast") or []:
        if not {c["does"], (c.get("next") or [""])[0]} & set(AT_SOMEBODY) or {"root", "seat", "ride", "R", "L"} & set(c.get("beats") or {}):
            continue
        at = next((q.get("looks") for q in shot["cast"] if q["who"] == c["who"]), None)
        others = [o for o in order["cast"] if o is not c]
        to = next((o for o in others if o["who"] == at), None) or min(others, key=lambda o: abs(where(o) - c["at"][0]), default=None)
        if to:
            right = where(to) > c["at"][0]
            c["turn"] = 14 if right else -14
            if right:
                c["mirror"] = True
            if to["does"] == "sit" and not to.get("beats") and abs(to["at"][0] - c["at"][0]) < 1.15:      # the arm went over her face (cartoon 81, shot 23)
                c["at"] = [round(to["at"][0] - (1.15 if right else -1.15), 3), c["at"][1]]
    return order


COMES_IN = re.compile(r"\b(?:in (?:walks?|comes?|marches|strolls|trudges|storms)|(?:walks?|comes?|marches|marching|strolls?|trudges|storms|steps?) (?:right |back |straight )?(?:in|inside|into|through the (?:door|doorway|open door))|enters?|(?:carr(?:y|ies)|brings?|lugs?) (?:\w+ ){1,4}in)\b", re.I)


def _walks_in(order, shot, seconds):
    """Who walks in comes from the edge of the picture and stops in front of the others, with a gap: he walked right through Gus, pillow first (scoreboard 2, cartoon 38, shot 45)."""
    walks = [c for c in order.get("cast") or [] if c["does"] == "walk" and not c.get("next") and not c.get("on") and not c.get("shift") and not {"root", "seat", "ride"} & set(c.get("beats") or {})]
    if len(walks) != 1 or len(order["cast"]) < 2 or order.get("wall") or not COMES_IN.search(f"{shot.get('say') or ''} {shot.get('deed') or ''}"):
        return order
    c, way = walks[0], 1 if walks[0]["turn"] >= 0 else -1
    ahead = [o["at"][0] for o in order["cast"] if o is not c and not {"root", "seat", "ride"} & set(o.get("beats") or {})]
    if not ahead:
        return order
    size = c.get("scale", 1)
    to = max(ahead) if way < 0 else min(ahead)
    if len(ahead) > 1 and max(ahead) - min(ahead) > 1.3 * size + .4:      # there is room between them
        to = min(ahead) if way < 0 else max(ahead)
    stop, y = round(to - way * (.72 + .3 * size), 3), round(min(c["at"][1], min(o["at"][1] for o in order["cast"]) - .1, -.3), 3)
    c["at"] = [stop, y]
    c["does"] = "stand"
    if len(c.get("holds") or {}) == 1:                              # in the hand on our side
        c["holds"] = {k: "R" if way > 0 else "L" for k in c["holds"]}
    c.setdefault("beats", {})["root"] = [[0, round(stop - way * 1.25, 3), y, 80 * way], [round(min(seconds * .6, 1.5), 3), stop, y, 80 * way], [round(min(seconds, min(seconds * .6, 1.5) + .25), 3), stop, y, 22 * way], [round(seconds, 3), stop, y, 22 * way]]      # and turned to us: her back was all there was to see of the joke (scoreboard 14, cartoon 38, shot 28)
    c["looks"] = [[0, [round(to, 3), y + .5, 1.4]], [round(min(seconds * .6, 1.5) + .1, 3), "camera"]]
    xs = [*ahead, stop]
    if order["camera"]["shot"] in ("wide", "two", "medium", "high", "act", "low"):
        half = (max(xs) - min(xs)) / 2 + .42 * size
        order["camera"].update(shot="two", on=[round((max(xs) + min(xs)) / 2, 3), y, max(1.0, .92 * size)], back=round(max(.86 * size, half / .298 * 1.08 / DISTANCE["two"]), 3), angle=max(-12, min(12, order["camera"].get("angle") or 0)), move="still")
    return order


RICH = re.compile(r"\b(?:every (?:last )?(?:\w+ )?(?:cent|penny|dollar)|all (?:of )?(?:her|his|your|their|the|my) (?:money|cash|savings)|life savings|a fortune|(?:wads?|stacks?|piles?|bundles?) of (?:cash|money|bills)|\$? ?\d{1,3},\d{3})", re.I)      # money that has to look like a lot
BY_FACE = ("gasp", "facepalm", "cry", "laugh", "scream", "yawn", "beg", "plead", "blush", "gulp", "sob", "kiss")


def _face_side(order):
    """Of two who look at each other, the one whose face tells it is seen from the front: the camera is on the other one's side (cartoon 38, shot 10: her hands flew to her cheeks and we saw the back of her head)."""
    cam, cast = order["camera"], order["cast"]
    if cam["shot"] not in ("two", "wide", "medium", "high", "low") or abs(cam.get("angle") or 0) < 8 or len(cast) != 2 or any(c.get("beats") for c in cast):
        return order
    one, other = sorted(cast, key=lambda c: c["does"] not in BY_FACE)
    if one["does"] in BY_FACE and other["does"] not in BY_FACE and abs(one["turn"]) > 30 and (one["turn"] < 0) == (cam["angle"] > 0) and (one["at"][0] > other["at"][0]) == (one["turn"] < 0):
        cam["angle"] = -cam["angle"]
    return order


def _nearer_than_the_crowd(order, shot):
    """A crowd that only stands there and isn't what the words are about is behind them; the ones it is about are big (cartoon 37, shot 39: three small people who point at each other before a street full of heads)."""
    if order["camera"]["shot"] in ("wide", "high") and any(p["kind"] == "crowd" and p.get("quiet") for p in order["props"]) and 1 <= len(order["cast"]) <= 3 and not CROWDED.search(str(shot.get("say") or "")):
        order["camera"]["back"] = round(min(order["camera"]["back"], 1.12), 3)
    return order


def _run_together(order, shot):
    """Two who walk or run the same way, one after the other, are next to each other and both in the picture: across the road he ran out of it on one side while the old lady came in on the other (cartoon 37, shot 12)."""
    cast = order["cast"]
    go = [c for c in cast if _goes(c["does"]) and c["does"] not in ("sneak",)]
    if len(go) != 2 or len(cast) != 2 or any(c.get("on") or c.get("z") or c.get("beats") for c in go) or go[0]["turn"] * go[1]["turn"] <= 0 or abs(go[0]["at"][0] - go[1]["at"][0]) <= .95:
        return order
    if order["camera"].get("move") == "track" or re.search(r"\b(?:chas|follow|after (?:you|him|her|them)\b|behind|away from|catch)", f"{shot.get('say')} {shot.get('deed')}", re.I):
        return order
    way = 1 if go[0]["turn"] > 0 else -1
    ahead, back = sorted(go, key=lambda c: -c["at"][0] * way)
    mid = (ahead["at"][0] + back["at"][0]) / 2
    ahead["at"], back["at"] = [round(mid + way * .1, 3), ahead["at"][1]], [round(mid - way * .7, 3), round(ahead["at"][1] + .25, 3)]
    if isinstance(order["camera"]["on"], list):
        order["camera"].update(on=[round(mid + way * .1, 3), *order["camera"]["on"][1:]], back=round(min(order["camera"]["back"], 1.15), 3))
    return order


def _passes_behind(order):
    """Whoever walks or runs through the picture goes past behind the ones who stand there, not in front of their faces (cartoon 37, shot 28)."""
    goes = lambda c: any(_goes(d) for d in (c["does"], (c.get("next") or [""])[0]))      # noqa: E731
    still = [c for c in order["cast"] if not goes(c)]
    if still and (any(c["who"] == "gus" for c in still) or order["camera"]["on"] not in [c["who"] for c in order["cast"] if goes(c)]):
        for c in order["cast"]:
            if goes(c) and not c.get("on") and not c.get("z"):
                c["at"][1] = round(max(c["at"][1], max(q["at"][1] for q in still) + .5), 3)
                c["turn"] = 88 if c["turn"] >= 0 else -88            # straight past them: they walk the way they face
    return order


def _smoke_behind(order):
    """Smoke and flames are behind the people, never a ball in front of their faces (cartoon 37: shots 8, 23, 24, 28, 30 and 31)."""
    feet = [((c.get("beats") or {}).get("root") or [[0, *c["at"][:2]]]) for c in order.get("cast") or [] if c.get("at") or (c.get("beats") or {}).get("root")]
    for p in order.get("props") or []:
        if p["kind"] not in ("smoke", "fire") or p.get("face") or p.get("wear") or p["at"][2] > 1.9:
            continue
        near = [r[2] for rows in feet for r in rows if abs(r[1] - p["at"][0]) < .5 + .45 * p.get("size", 1)]
        if near and p["at"][1] < max(near) + .55:
            p["at"][1] = round(max(near) + .55 + .15 * p.get("size", 1), 3)
    return order


def aside(scene):
    """True for a scene that isn't really happening now: every shot of it is a memory, or what somebody fears or claims."""
    return bool(scene["shots"]) and all(x.get("when", "now") != "now" for x in scene["shots"])


GRASS = re.compile(r"\b(?:lawn|grass|front yard|back ?yard)\b(?! (?:mower|chair|gnome|ornament))", re.I)
ROOF = re.compile(r"\b(?:roof|gutter|ladder|chimney|shingles?)\b", re.I)


def _on_the_lawn(scenes):
    """What happens on the lawn is seen on grass. In cartoon 45 he slept, fell and knelt on the pavement, and her pillow on the lawn lay up on the roof (shots 6, 7, 23-26, 33)."""
    out = []
    for s in scenes:
        told = [" ".join(str(x.get(k) or "") for k in ("say", "deed", "shows")) for x in s["shots"]]
        green = [bool(GRASS.search(t)) for t in told]
        if s["place"] == "rooftop" and told and all(green) and not any(ROOF.search(t) for t in told) and not any(a["do"] in ("jump off", "haul up") for x in s["shots"] for a in x.get("action") or []):
            low = lambda v: next((k for k in ("right", "left") if str(v).endswith(k)), "middle")      # noqa: E731
            s = dict(s, place="street", shots=[dict(x, cast=[dict(c, spot=low(c["spot"])) for c in x["cast"]], things=[dict(t, spot=low(t["spot"])) for t in x["things"]]) for x in s["shots"]])
        if s["place"] == "street" and any(green):
            s = dict(s, shots=[dict(x, lawn=True) for x in s["shots"]])
        out.append(s)
    return out


def _apart(scenes):
    """A memory in the middle of a scene is a scene of its own while things are carried on, or it puts the wall of presents back for good (story 68, shot 38). "part" = the scene it belongs to."""
    out = []
    for i, s in enumerate(scenes):
        now = [x.get("when", "now") == "now" for x in s["shots"]]
        if all(now) or not any(now):
            out.append(s)
            continue
        for k, x in enumerate(s["shots"]):
            if k and now[k] == now[k - 1]:
                out[-1]["shots"].append(x)
            else:
                out.append(dict(s, shots=[x], part=i))
    return out


def _joined(scenes):
    """The parts of a scene as one again."""
    out = []
    for s in scenes:
        if out and "part" in s and out[-1].get("part") == s["part"] and out[-1]["place"] == s["place"]:
            out[-1] = dict(out[-1], shots=[*out[-1]["shots"], *s["shots"]])
        else:
            out.append(s)
    return [{k: v for k, v in s.items() if k != "part"} for s in out]


def carry(scenes):
    """The same scenes with damage carried on: a fire, flood or fallen lamp is still there in the next shot of that place, unless
    the shot says it's gone. Shots seen again show it as it was left (no second falling lamp, no flood rising from nothing)."""
    out, left, before, nights = [], {}, "", {}
    held = {}                                                       # what everybody has in their arms, for when one hand takes a phone
    sooty = set()                                                   # and who is black with soot: it was drawn as orange sauce (cartoon 72, shots 35 to 41)
    dirty = {}                                                      # who is covered in what, until they're washed or it's another day
    from builder import acted, aimed, blocked, lasting, meals, relations
    scenes = acted.one_bed(scenes)
    scenes = acted.from_above(acted.comes_down_here(acted.stinks(acted.one_place(acted.puddles(acted.in_the_fridge(acted.one_pan(bodies.heads_smoke(copy.deepcopy(scenes)))))))))
    for s in relations.one_tv(relations.sliced(_on_the_lawn(_evening(lasting.settled(_apart(relations.one_height(scenes))))))):
        real, had = (left, dirty, held), aside(s)
        if had:                                                     # a memory or a fear: it changes nothing in what comes after
            left, dirty, held = copy.deepcopy(real)
            aimed.before_smoke(left, s)
            if any(x.get("when") == "earlier" for x in s["shots"]):    # before he ate of it there were no stains (cartoon 73, shots 3 to 6)
                dirty = {}
        jump = nights.get(s["place"], s.get("night")) != s.get("night")
        nights[s["place"]] = s.get("night")
        if not had and out and out[-1]["place"] != s["place"] and s["place"] in left:      # people don't stand there all night: who isn't in the plan again has gone home (cartoon 62, shots 33 to 44)
            left[s["place"]]["things"] = {k: t for k, t in left[s["place"]]["things"].items() if k[0] not in ("crowd", "line")}
        fallen = set()                                              # who lies on the floor since an earlier shot
        bride = any(BRIDE.search(x.get("say") or "") for x in s["shots"])
        asleep = set()                                              # who lies there with closed eyes, or pretends to
        shots = []
        for x in s["shots"]:
            x = _as_said(x)
            if WASHED.search(x.get("say") or "") or LATER.search(x.get("say") or ""):
                dirty, sooty = {}, set()
            was = left.setdefault(s["place"], {"things": {}, "lamp": False})
            x = dict(x, gone=really_gone(x, before, jump))
            relations.now_on(was["things"], x.get("tv"), lambda k: k[0], lambda k: (x["tv"], k[1]))
            before = x.get("say") or ""
            if x.get("stink"):                                      # it's weaker now (acted.stinks)
                was["things"] = {key: dict(t, size=round(t["size"] * x["stink"], 3)) if key[0] == "smoke" else t for key, t in was["things"].items()}
            for k in x["gone"]:
                was["things"] = {key: t for key, t in was["things"].items() if key[0] != k}
            x = dict(x, cast=_still_asleep(dict(x, cast=_calling(x, held)), s["place"], asleep))
            things, seen = [], set()
            for t in x["things"]:
                key = (t["kind"], None if t["kind"] in WHOLE else t["spot"])
                old = was["things"].get(key)
                things.append(dict(t, before=min(old["size"], t["size"]) if old and t["kind"] == "papers" else old["size"] if old else 0, start=0 if old else .12))
                seen.add(key)
            planned = len(things)
            things += [dict(t, before=t["size"], start=0, enters="") for key, t in was["things"].items() if key not in seen]
            if s["place"] == "street" and not any("bed" in (a.get("to"), a.get("what")) for a in x.get("action") or []):      # out there nobody is in it because the plan calls both spots the middle
                one = next((t for t in things if t["kind"] == "bed"), None)
                things = [dict(t, spot="right") if t is one else t for t in things if t["kind"] != "bed" or t is one]
            things = lasting.hush(lasting.one_crowd(things, planned), before, was, f"{x.get('deed') or ''}. {x.get('shows') or ''}")
            if any(t["kind"] in ("crowd", "line") for t in things[:planned]):      # they stand somewhere else now
                was["things"] = {key: t for key, t in was["things"].items() if key[0] != "crowd"}
            for t in things:
                if _stays(t["kind"]):
                    was["things"][(t["kind"], None if t["kind"] in WHOLE else t["spot"])] = t
            cast = []
            for c in x["cast"]:
                was_on = dirty.get(c["who"], (0, False))
                if SOOT.search(f"{x.get('say') or ''} {x.get('deed') or ''} {x.get('shows') or ''}") and (c["mess"] or c["who"] == x.get("doer")):
                    sooty = sooty | {c["who"]}
                    c = dict(c, mess=max(.9, c["mess"]))
                dirty[c["who"]] = (max(was_on[0], c["mess"]), was_on[1] or bool(c.get("cream")))
                cast.append(dict(c, mess=dirty[c["who"]][0], cream=dirty[c["who"]][1], **({"soot": True} if c["who"] in sooty else {}), **({"outfit": "wedding dress"} if bride and c["who"] == "wife" else {}), down=c["who"] in fallen and c["does"] in ("fall", "trip")))
                last = (c.get("next") or {}).get("does") or c["does"]
                fallen = fallen | {c["who"]} if last in FLAT or recorded.flat(last) else fallen - {c["who"]}
            for a in x.get("action") or []:                         # who gets a cake in the face has it there from then on
                if a["do"] in ("throw", "put", "smash", "hit", "land on") and "cake" in (a.get("what"), a.get("with")) and any(c["who"] == a.get("to") for c in cast):
                    dirty[a["to"]] = (1.0, True)
            shots.append(dict(x, cast=cast, things=things[:7], lamp="falls" if x["lamp_falls"] and not was["lamp"] else "down" if was["lamp"] else ""))
            was["lamp"] = was["lamp"] or x["lamp_falls"]
        out.append(dict(s, shots=shots))
        if had:
            left, dirty, held = real
    return _joined(action.carry(blocked.settled(meals.grown(bodies.carry(out)))))


def _num(v, default):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def text(shot):
    """What a shot shows in a few words, to notice two that are the same."""
    return " ".join([shot["camera"]["shot"]] + [f"{c['who']} {c['does']} {c['mood']} {c['spot']} {c['holds'] or ''} {(c.get('next') or {}).get('does', '')}" for c in shot["cast"]] +
                    [f"{t['kind']} {t['spot']}" for t in shot["things"]] + [f"{a['who']} {a['do']} {a['what']} {a['to']}" for a in shot.get("action") or []])


CALM = ("neutral", "happy", "smug")
QUIET = ("stand", "sit", "walk", "wave", "hold", "point", "hips")


def calm(shot):
    """True when a shot shows people just being there: nobody upset, nobody doing much, and nothing gone wrong around them."""
    return bool(shot["cast"]) and not shot["things"] and not shot["lamp_falls"] and all(
        c["does"] in QUIET and c["mood"] in CALM and c["becomes"] in (None, *CALM) and not c["mess"] and (c.get("next") or {}).get("does", "stand") in QUIET for c in shot["cast"])


def opening(shot):
    """The first picture decides who keeps watching: a face near the camera that is already in trouble, never people far away in
    a tidy room. Changes the camera and the face, not what happens."""
    if not shot["cast"]:
        return shot
    cam = shot["camera"]
    who = next((c for c in shot["cast"] if c["who"] == cam["on"]), next((c for c in shot["cast"] if c["who"] == "gus"), shot["cast"][0]))
    moving = who["does"] in ("walk", "run")
    if cam["shot"] in ("wide", "high", "far", "medium", "top", "shoulder"):
        cam = dict(cam, shot="medium" if moving or shot["things"] or who["holds"] else "close", on=who["who"])
    if cam["move"] in ("pull", "slide", "pan", "tilt", "still"):
        cam = dict(cam, move="push")
    must = {c["who"] for c in shot["cast"]} & set((shot.get("must") or {}).get("people", []))
    both = len(must) > 1 or shot.get("big") and len(shot["cast"]) > 1 and not shot["things"]      # a joke between two people needs both of them in it
    cam = dict(cam, shot="medium") if both else dict(cam, tight=True)            # else on that one person, also when others are there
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
        if (p["box"][2] if "box" in p else 2.0 if p["kind"] == "ladder" else .74) * p["size"] < (.35 if view == "low" else .9):
            return False                                            # low enough to look over
        dx, dy = eye[0] - x, eye[1] - y
        u = min(1.0, max(0.0, ((px - x) * dx + (py - y) * dy) / (dx * dx + dy * dy)))
        return math.hypot(px - x - u * dx, py - y - u * dy) < (max(p["box"][:2]) / 2 if "box" in p else .4) * p["size"] + .25

    for p in props:
        if p["kind"] in ("boxes", "pizza boxes", "ladder", "crowd") or "box" in p and not p.get("under") and not p.get("face") and p["at"][2] < .3:
            for who in sorted(cast, key=lambda c: c["at"][1]):      # the one furthest back last
                if blocks(p, who):
                    p["at"][1] = round(who["at"][1] + (.8 if who["does"] in ("fall", "sleep") else 0) + (.65 if p["kind"] == "crowd" else .35 + (p["box"][1] / 2 if "box" in p else .4) * p["size"]), 3)


PRINTER = 1.0                     # at most this big: already as high as somebody's chest


def _own(p, recipe, cast, inside):
    """A learned thing among people: they stand on it when that's what it's for (a stage, a trampoline), and otherwise never inside it."""
    p["box"], w, d = recipe["box"], recipe["box"][0] * p["size"] / 2, recipe["box"][1] * p["size"] / 2
    if p["at"][2] >= .3:
        return
    for c in cast:
        dx, dy = c["at"][0] - p["at"][0], c["at"][1] - p["at"][1]
        if c.get("on") or c.get("bed") or abs(dx) > w + .3 or abs(dy) > d + .25:
            continue
        if recipe.get("stand") and max(abs(dx), abs(dy)) < .3 and c["does"] not in LYING + FLAT and not p.get("under"):
            x, y, z = (v * p["size"] for v in recipe["stand"])
            c["at"], c["z"], c["stays"], p["under"] = [round(p["at"][0] + x, 3), round(p["at"][1] + y, 3)], round(z, 3), True, c["who"]
            if c["does"] in GOES and recipe.get("facing"):
                c["turn"] = recipe["facing"]
        elif not p.get("under") and w < .8:                     # beside it, on the side they're on already
            p["at"][0] = round(c["at"][0] + (-1 if dx > 0 else 1) * (w + .38), 3)
        elif not p.get("under"):
            p["at"][1] = round(c["at"][1] + d + .35, 3)
    if inside and recipe["box"][2] * p["size"] > 3.6 and p["at"][2] < .3:      # through the ceiling, but its crown is still seen under it: of a tree twice as high as the room only the trunk was left (story 51)
        p["size"] = round(3.6 / recipe["box"][2], 3)
        w, d = recipe["box"][0] * p["size"] / 2, recipe["box"][1] * p["size"] / 2
    if inside and not p.get("under"):                           # not through the walls
        p["at"][:2] = [round(max(-2.5 + w, min(3.1 - w, p["at"][0])), 3), round(min(1.9 - d, p["at"][1]), 3)]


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


def _spot_of(name, shot, cast, spots):
    """Where a person or spot is, at eye or thing height."""
    who = next((p for p in cast if p["who"] == name), None)
    if who:
        return [who["at"][0], who["at"][1], who.get("z", 0) + (.8 if who["does"] in ("sit", "sleep", "kneel", "fall") else 1.4)]
    if name not in spots:                                           # somebody who isn't in this shot: past the camera
        return [0, -2.0, 1.4]
    x, y, z = spots[name]
    return [x, y, z + .3 if z > .1 or any(t["spot"] == name for t in shot["things"]) else .15]


def _play(cast, props, shot, seconds, spots):
    """What people do to each other and to things: they face it, stand close enough, look at it, and it reacts when it's hit."""
    here, people = {c["who"]: c for c in shot["cast"]}, _people()
    solid = [(t, p) for t, p in zip(shot["things"], props) if (t["kind"] in OBJECTS or "box" in p) and t["spot"] not in ("in front of face", "wall", "air") and p["at"][1] < .9 and not p.get("face")]
    for p in cast:
        c, then = here[p["who"]], (p.get("next") or [None, 0])
        doing = [(d, t) for d, t in ((p["does"], 0), (then[0], then[1])) if d in AIMED]
        looks = c.get("looks")
        other = next((o for o in cast if o["who"] == looks), None) or next((o for o in cast if o is not p), None)
        thing = next(((t, q) for t, q in solid if t["spot"] == looks), None) or min(solid, key=lambda r: abs(r[1]["at"][0] - p["at"][0]), default=None)
        if doing and doing[0][0] in ("kick", "swat", "pull", "knock", "pick up", "reach") and thing and looks not in people or not other:
            aim = thing and ("thing", thing[1])
        else:
            aim = ("person", other)
        if doing and aim:
            kind, q = aim
            does, t = doing[0]
            dx = q["at"][0] - p["at"][0]
            side = 1 if dx >= 0 else -1
            if does in ("kick", "shove", "hug", "pull", "knock") and not p.get("on") and (kind == "thing" or p.get("z", 0) == q.get("z", 0)):
                gap = {"hug": .44, "shove": .88, "kick": 1.04 if any(action.size(k)[2] > .4 for k in p.get("holds") or ()) else .82}.get(does, .62) if kind == "person" else .45 * q.get("size", 1) + .36
                if abs(q["at"][1] - p["at"][1]) < 1.2 and q["at"][2:3] < [.6]:
                    p["at"] = [round(q["at"][0] - side * gap, 3), q["at"][1]]
            if abs(dx) > .15 and not p.get("on") and not (p.get("text") and "paper" in p.get("holds", {})):
                p["turn"] = side * (72 if does in ("kick", "shove", "hug", "pull", "knock") else 52)
            if does in HITS:
                at = round(t + HITS[does], 2)
                if kind == "thing":
                    q["hit"], q["hit_way"] = [at], side
                elif does != "knock" and q["does"] in QUIET and not q.get("next"):
                    q["next"] = ["stumble", at]
            if does == "hug" and kind == "person" and q["does"] in QUIET and not q.get("next"):
                q["next" if t else "does"] = ["hug", t] if t else "hug"
                q["turn"] = q["turn"] if q.get("on") else -p["turn"]
        if looks == "camera" or p["does"] in ("type", "sleep"):
            see = [[0, "camera"]] if p["does"] != "type" else [[0, [p["at"][0] + math.sin(math.radians(p["turn"])) * .4, p["at"][1] - math.cos(math.radians(p["turn"])) * .4, 1.0]]]
        elif looks and looks != p["who"]:
            see = [[0, "camera"], [round(min(.3, seconds * .2), 2), _spot_of(looks, shot, cast, spots)]]
        elif other:                                                 # people look at each other, and now and then at us
            see = [[0, _spot_of(other["who"], shot, cast, spots)]]
            if shot.get("feel") == "funny" or p["who"] == "gus" and seconds > 1.6:
                see.append([round(seconds * .62, 2), "camera"])
        elif thing and shot.get("feel"):
            q = thing[1]["at"]
            see = [[0, "camera"], [round(seconds * .25, 2), [q[0], q[1], q[2] + .35]], [round(seconds * .7, 2), "camera"]]
        else:
            see = [[0, "camera"]]
        p["looks"] = see


def _known_spots(shot, spots):
    """A spot that only another place has ("roof near", planned for the town and then shot in the street) is the middle of this one, and a camera aimed at it looks at the people: it stopped the whole cartoon
    (exam, 2026-12-31, cartoon 37)."""
    on = shot["camera"].get("on")
    if on and on not in spots and on not in _people():
        shot = dict(shot, camera=dict(shot["camera"], on=next((c["who"] for c in shot["cast"]), None)))
    for k in ("cast", "things"):
        if any(q.get("spot") and q["spot"] not in spots for q in shot[k]):
            shot = dict(shot, **{k: [dict(q, spot="middle") if q.get("spot") and q["spot"] not in spots else q for q in shot[k]]})
    return shot


def order(shot, place, night, seconds, out, seed=0):
    from builder import acted, hauling, having, meals, openhand, stays
    shot = acted.head_first(acted.in_the_shower(shot, place), place)
    made = meals.tables(_acted_order(shot, place, night, seconds, out, seed), shot)
    c = next((c for c in made.get("cast") or [] if c["who"] == shot.get("showers")), None)
    if c:
        made["shower"] = [round(v, 3) for v in c["at"][:2]]
        if len(made["cast"]) == 1 and made["camera"]["shot"] in ("close", "face", "medium", "wide"):      # with the shower head in it
            made["camera"].update(shot="medium", on=[*made["shower"], 1.5], back=1.5, angle=0)
    if shot.get("emptied"):                                         # everything was carried out of it (cartoon 60, shots 30 to 35)
        kept = {*((shot.get("must") or {}).get("things") or []), *(a.get("to") for a in shot.get("action") or [])}      # only what this picture is about still stands there (scoreboard 4, cartoon 38, shot 6: "will not leave her couch")
        made["without"] = sorted({*(made.get("without") or []), *(k for k in hauling.ROOM_THINGS if k not in kept)})
    if shot.get("gone"):                                            # he carried it away a moment ago
        made["without"] = sorted({*(made.get("without") or []), *shot["gone"]})
    if shot.get("dawn"):                                            # the sun is coming up outside (lasting.daybreak)
        made["dawn"] = True
        c = next((c for c in made["cast"] if c["who"] == shot.get("doer")), None) if shot.get("to_window") and not made.get("wall") else None
        if c and not c.get("beats"):                                # beside the window, half turned to it
            low = bool(c.get("knelt") or "kneel" in (c["does"], c.get("was")))      # on his knees all night, and he stood up for it with his back to us (cartoon 86, shot 15)
            c.update(at=[-.8, .1], turn=50, does="kneel" if low else "stand", looks=[[0, "camera"], [.3, [2.2, 1.3, 1.9]]])
            made["camera"].update(shot="medium", on=[.15, .9, 1.25 if low else 1.45], angle=0, back=1.8 if low else 1.5)
    _at_the_counter(made, shot)
    if shot.get("road_cone"):
        made["road_cone"] = True
    if shot.get("party") and any(p["kind"] == "crowd" for p in made["props"]):
        made["party"] = True
    hauling.unsaid(made, shot)
    stays.pages(made, shot)
    stays.walks_by(made, shot)
    having.framed(made, shot)
    openhand.calls(made, shot)
    basics.aside(made, shot)
    acted.bedroom(made)
    if place == "living_room" and not made.get("wall"):
        _off_the_furniture(made)
    return basics.around(made, shot)


def _at_the_counter(made, shot):
    """Who yells at the toaster stands right at it: she yelled into the room, and it was a spot behind her (cartoon 77, shot 18)."""
    if made.get("set") != "kitchen" or made.get("wall") or len(made["cast"]) != 1 or shot.get("action"):
        return
    c, deed = made["cast"][0], f"{shot.get('deed') or ''}. {shot.get('shows') or ''}"
    p = next((p for p in made["props"] if p["at"][1] > 1.2 and .7 < p["at"][2] < 1.3 and re.search(rf"\b(?:at|toward\w*|facing|faces|over) (?:the |his |her )?(?:\w+ )?{re.escape(p['kind'])}\b", deed, re.I)), None)
    if not p or {"root", "seat", "ride"} & set(c.get("beats") or {}) or c["does"] in (*GOES, *LYING, "fall", "trip"):
        return
    p["at"][0] = round(max(-.9, min(.6, p["at"][0])), 3)
    x, y, z = p["at"]
    c.update(at=[round(x - .72, 3), 1.0], turn=74, looks=[[0, [x, y, z + .15]]])
    p["start"] = 0
    made["camera"].update(shot="medium", on=[round(x - .25, 3), 1.15, 1.2], angle=0, back=1.25, move="still")


def _off_the_furniture(made):
    """Whoever only stands in the living room doesn't stand in the coffee table or through the couch (scoreboard 7: cartoon 38, shots 1 and 10; cartoon 37, shot 14)."""
    without = made.get("without") or []
    for c in made.get("cast") or []:
        if {"root", "seat", "ride"} & set(c.get("beats") or {}) or c["does"] in ("sit", "sleep", "fall", "carried", "fly", "crawl", "kneel") or c.get("z") or c.get("on") or c.get("lift") or c.get("seat"):
            continue
        x, y = c["at"][:2]
        if "table" not in without and abs(x - 1.02) < .62 and abs(y + .07) < .5:
            x, y = (.38, y) if any(q.get("bed") for q in made["cast"]) else (x, .44)      # somebody sleeps on the couch: beside the table then, not against the couch
        if "couch" not in without and -1.35 < x < 1.05 and .5 < y < 1.5:
            y = .5
        taken = any(abs(p["at"][0] - x) < .9 and abs(p["at"][1] - y) < .4 for p in [*(made.get("props") or []), *(made.get("objects") or [])] if len(p.get("at") or []) >= 2 and not p.get("start") and p["kind"] not in ("smoke", "drop"))      # a treadmill stands there
        if [x, y] != list(c["at"][:2]) and not taken:
            c["at"] = [x, y, *c["at"][2:]]


def _acted_order(shot, place, night, seconds, out, seed=0):
    """The drawing order for blender_worker.py, with the choreography of its actions (action.py)."""
    from builder import events
    shot = basics.cleared(shot)
    spots = places()[place]["spots"]
    known = lambda c: c if c["spot"] in spots else dict(c, spot="middle")      # a place that was drawn anew since may have lost a spot of its own ("heap", cartoon 37)      # noqa: E731
    shot = dict(shot, cast=[known(c) for c in shot["cast"]], things=[known(t) for t in shot["things"]])
    if any(k in shot for k in ("action", "world")) and not shot["cast"] and not shot["things"]:      # only the thing itself: a toilet that explodes
        first = next((w["kind"] for w in shot.get("world") or []), None) or next((a["to"] for a in shot.get("action") or [] if a["to"]), None)
        shot = dict(shot, camera=dict(shot["camera"], shot="wide", on=None), things=[_thing({"kind": first or "stool", "spot": "middle"}, spots)])
    inside = [t for t in shot["things"] if t["spot"] == "window" and t["kind"] in ("smoke", "fire")] if place == "street" and 1 <= len(shot["cast"]) <= 2 and not shot.get("action") else []
    if inside and shot["camera"]["shot"] not in ("far", "wide", "high"):      # it burns in there: seen through the window right behind whoever stands outside; the pizza lay on the pavement and the smoke was out of the picture (cartoon 37, shot 1)
        told = f"{shot.get('deed') or ''} {shot.get('touch') or ''} {shot.get('shows') or ''}"
        through = "door" if re.search(r"\bdoor\b", told, re.I) and not re.search(r"\bwindow\b", told, re.I) else "window"      # he screams at a shut door: that's what has to be behind him (scoreboard 7, cartoon 37, shots 8 and 11)
        shot = dict(shot, things=[t for t in shot["things"] if t["spot"] != "window"], world=[*(w for w in shot.get("world") or [] if w["kind"] != through), {"kind": through, "spot": "back", "state": "whole", "on": None, "held": None}])
    else:
        inside = []
    made = _order(shot, place, night, seconds, out, seed)
    only = shot["cast"][0] if len(shot["cast"]) == 1 else {}
    if only.get("at_thing") and only["does"] in ("walk", "shuffle", "strut"):      # the camera goes along with him, and what he's on his way to was half over the edge (story 95)
        for p in made["props"]:
            if p["kind"] == only["at_thing"] and p["at"][1] < .7:
                p["at"] = [max(-.4, min(.4, p["at"][0])), *p["at"][1:]]
    if RICH.search(" ".join(str(shot.get(k) or "") for k in ("say", "deed", "shows"))):
        for c in made["cast"]:
            if "money" in (c.get("holds") or {}):
                c["rich"] = True
    if not (shot.get("action") or shot.get("world") or shot.get("stoop") or any(shot.get(k) for k in events.MARKS)):
        from builder import acted
        acted.water_out(None, made, shot, place)
        return _smoke_behind(_walks_in(_arm_at(_passes_behind(_run_together(_nearer_than_the_crowd(_face_side(_together(made, shot)), shot), shot)), shot), shot, seconds))
    if all(a.get("kept") for a in shot.get("action") or []):        # nobody does anything to a thing here, whatever they still hold
        made = _passes_behind(_run_together(_nearer_than_the_crowd(_face_side(_together(made, dict(shot, action=[]))), shot), shot))
    made = action.direct(made, shot, seconds, spots, place)
    if inside and (made.get("wall") or {}).get("kind") == "window":
        x = made["wall"]["x"]
        made["props"] += [{"kind": k, "at": at, "size": size, "seed": i, "color": "#4a4a4a" if k == "smoke" else "", "start": 0} for i, (k, at, size) in enumerate((("fire", [round(x + .05, 3), 1.12, .95], .62), ("smoke", [round(x + .1, 3), .84, 1.45], .7)))]
        for i, c in enumerate(made["cast"]):
            if not c.get("beats"):
                c["at"], c["turn"] = [round(x - .82 - .62 * i, 3), -.05], 34
        made["camera"].update(shot="two", on=[round(x - .2 - .3 * (len(made["cast"]) - 1), 3), 0, 1.0], angle=-6, back=.9)
        all_of_them(made)
    if inside and (made.get("wall") or {}).get("kind") == "door":
        x = made["wall"]["x"]
        made["props"] += [{"kind": "smoke", "at": [round(x + 1.0, 3), .84, 1.5], "size": .8, "seed": 1, "color": "#4a4a4a", "start": 0}]
        for i, c in enumerate(made["cast"]):
            if not {"root", "seat"} & set(c.get("beats") or {}):
                c["at"], c["turn"] = [round(x - .72 - .62 * i, 3), .1], 62
        made["camera"].update(shot="two", on=[round(x - .3 - .3 * (len(made["cast"]) - 1), 3), .1, 1.0], angle=-8, back=.82)
        all_of_them(made)
    burns = next((t for t in shot["things"] if t["spot"] == "window" and t["kind"] == "smoke"), None) if place == "street" and not inside else None
    if burns and (made.get("wall") or {}).get("kind") == "door" and not any(a.get("to") == "door" and a["do"] in ("open", "close", "slam", "kick") for a in shot.get("action") or []) and not any(e["do"] == "open" for o in made.get("objects") or [] if o["kind"] == "door" for e in o["events"]) and len(shot["cast"]) == 1 and not any(p["kind"] == "smoke" and abs(p["at"][0] - made["wall"]["x"]) < 1.2 for p in made["props"]):      # locked out of a house that burns: it comes out around the door, the window isn't in the picture (scoreboard 14, cartoon 37, shot 2)
        x = made["wall"]["x"]
        made["props"] += [{"kind": "smoke", "at": [round(x + dx, 3), .84, z], "size": .7, "seed": i, "color": "#4a4a4a", "start": 0} for i, (dx, z) in enumerate(((-.62, 1.3), (.1, 2.0)))]
    own, kinds = learned("thing"), {o["kind"] for o in made.get("objects") or []}
    mine = {k: own[k] for k in own if k in kinds}
    if mine:                                                        # a learned thing that takes part in an action needs its recipe too
        got = made.get("learned") or {}
        made["learned"] = dict(got, thing={**(got.get("thing") or {}), **mine})
    return _out_of_the_truck(_smoke_behind(_walks_in(_arm_at(made, shot), shot, seconds)), place)


def all_of_them(made):
    """Two or more before a window or a door: the camera goes back until all of them are in it. The mailman he screamed at was an arm and a leg at the edge (scoreboard 12, cartoon 37, shot 18)."""
    at = lambda c: (c.get("beats") or {}).get("root") or [[0, *c["at"]]]      # noqa: E731
    xs = [r[1] for c in made["cast"] for r in (at(c)[0], at(c)[-1])]
    if len(made["cast"]) < 2 or max(xs) - min(xs) > 3.2:
        return
    half = (max(xs) - min(xs)) / 2 + .5
    made["camera"]["on"][0] = round((max(xs) + min(xs)) / 2, 3)
    made["camera"]["back"] = round(max(made["camera"]["back"], half / .298 * 1.05 / DISTANCE["two"]), 3)


def _out_of_the_truck(made, place):
    """A car or truck on the road between the camera and the people, in a shot that isn't far away: the camera would stand inside it. It's parked behind them, or it's gone when there's a wall right behind them."""
    for p in made.get("props") or []:
        if place == "street" and p["kind"] in BIG and p["at"][2] > .1 and not p.get("comes"):
            p["at"][2] = 0                                          # "at the window" is where a window is: the truck hung in the air there (cartoon 66, shot 25)
    if place != "street" or not made.get("props") or made["camera"]["shot"] in ("far", "sky", "house", "thing", "screen") or not made["cast"]:
        return made
    near = min(c["at"][1] for c in made["cast"])
    for p in [p for p in made["props"] if p["kind"] in BIG and p["at"][1] < near and not p.get("comes")]:
        if made.get("wall"):
            made["props"] = [q for q in made["props"] if q is not p]
        else:
            p["at"] = [round(sum(c["at"][0] for c in made["cast"]) / len(made["cast"]) + .75, 3), CURB, *p["at"][2:]]
    return made


IN_FACE = re.compile(r"\b(?:in|into|right in) (?:her|his|your|their|the \w+'s) (?:\w+ )?face\b", re.I)
UP_THERE = re.compile(r"\b(?:in|among|on|out of) (?:his|its|her|the|a|your) (?:\w+ ){0,2}?(?:branch(?:es)?|treetop|crown)\b|\bup (?:in )?(?:the|a|his|that) (?:\w+ )?tree\b", re.I)


def _in_the_tree(shot, place, cast, props):
    """Gus in the branches of a tree sits in the branches, and a tree on a roof comes up out of it. In story 51 he sat on the bare roof."""
    tree = next((p for p in props if p["kind"] == "tree"), None)
    if not tree or not cast or not UP_THERE.search(f"{shot.get('say') or ''} {shot.get('joke') or ''}"):
        return
    high, deep = (tree.get("box") or [2, 1.6, 2.0])[2], (tree.get("box") or [2, 1.6, 2.0])[1]
    tree["size"] = round(min(tree["size"], 4.4 / high), 3)
    tree["at"] = [.1, .75 if place == "rooftop" else 1.0, -1.25 if place == "rooftop" else 0]
    who = next((c for c in cast if c["who"] == "gus"), cast[0])
    who.update(at=[tree["at"][0], round(tree["at"][1] - deep * tree["size"] * .42, 3)], z=round(tree["at"][2] + high * tree["size"] * .66, 3), turn=0)
    if who["does"] not in ("scream", "panic", "wave", "cheer"):
        who["does"] = "sit"
    for c in cast:
        if c is not who and abs(c["at"][0] - tree["at"][0]) < 1.1:
            c["at"][0] = round(tree["at"][0] + (1.2 if c["at"][0] >= tree["at"][0] else -1.2), 3)


LAUGHS = ("laugh", "belly laugh")
LAUGHING = re.compile(r"\byou(?:'re)?\b(?:(?!\b(?:never|not|don't|can't|won't|stop|nobody)\b)[^.!?]){0,60}\b(?:laugh(?:s|ing)?|howl(?:s|ing)?|giggl(?:e|es|ing)|crack(?:s|ing)? up)\b", re.I)
LAUGHTER = re.compile(r"\bGus\b[^.!?;]{0,60}\b(?:laugh(?:s|ing)|howl(?:s|ing)|giggl(?:es|ing))\b", re.I)


def _laughs(shot):
    """Gus laughs, say the words or the joke, whatever gesture the plan found for it."""
    return bool(LAUGHING.search(shot.get("say") or "") or LAUGHTER.search(shot.get("joke") or ""))


def _order(shot, place, night, seconds, out, seed=0):
    """The drawing order without what people do to things. shot["fix"] (from make.rehearse) = a camera that shows more, when somebody was out of the picture."""
    from builder import meals
    fix = shot.get("fix") or {}
    if fix.get("shot"):
        shot = dict(shot, camera=dict(shot["camera"], shot=fix["shot"], move="push"))
    if shot["camera"]["shot"] == "thing" and not shot["camera"].get("on") and shot["things"]:      # a close look at a thing, but the plan forgot which one
        said = basics.named(shot.get("say") or "", [t["kind"] for t in shot["things"]])
        shot = dict(shot, camera=dict(shot["camera"], on=next((t["spot"] for t in shot["things"] if t["kind"] in said), shot["things"][0]["spot"])))
    spots, own = places()[place]["spots"], {k: learned(k) for k in ("thing", "place", "person", "action")}
    shot = _known_spots(shot, spots)
    cast, props = [], []
    piles = {}                                                      # two who fall in the same place: one on top of the other, the star at the bottom
    for c in sorted((c for c in shot["cast"] if c["does"] in ("fall", "sleep") and not any(t["kind"] == "bed" for t in shot["things"])), key=lambda c: c["who"] != "gus"):
        piles.setdefault(c["spot"], []).append(c["who"])
    piles = {who: (k, len(row)) for row in piles.values() for k, who in enumerate(row)}
    beds = {t["spot"] for t in shot["things"] if t["kind"] == "bed"}
    busy = {q for a in shot.get("action") or [] for q in (a.get("who"), a.get("to"))}
    shot = dict(shot, cast=[recorded.plain(c) if not recorded.on() or place == "space" or c["spot"] in {*beds, *ON_LADDER, *ON_EDGE, "ladder foot"} or c["who"] in busy or (len(shot["cast"]) > 1 and LEAVES.search(shot.get("say") or "")) or c.get("couch") or c.get("phone") or c["holds"] == "megaphone" else c
                            for c in shot["cast"]])                 # a movement of a whole body knows nothing about what's around it
    if not stock.on():
        shot = dict(shot, cast=[stock.plain(c) for c in shot["cast"]])
    else:
        shot = stock.exact(shot)
    shot = dict(shot, cast=[dict(c, does="sleep", next=None, awake=True, holds=None) if c["spot"] in beds and c["does"] in ("duck down", "kneel", "sit", "cry", "fall") else c
                            for c in shot["cast"]])                 # hiding, crying or dropping "in bed" is under the blanket, eyes open
    loud = lambda d: "announce" if d == "scream" else d                # who screams with a megaphone screams into it      # noqa: E731
    shot = dict(shot, cast=[dict(c, does=loud(c["does"]), next=dict(c["next"], does=loud(c["next"]["does"])) if c.get("next") else None) if c["holds"] == "megaphone" else c
                            for c in shot["cast"]])
    for i, c in enumerate(shot["cast"]):
        x, y, z = spots[c["spot"]]
        while c["who"] not in piles and any(abs(x - o["at"][0]) < .55 and abs(y - o["at"][1]) < .5 and abs(z - o.get("z", 0)) < 1 for o in cast):
            if c["spot"] in ON_LADDER:                         # the next one on the ladder is further down
                x, z = x - .25, z - 1.2
            else:
                x += .7                                        # two people never stand inside each other
        p = {"who": c["who"], "at": [x, y], "turn": TURNS[c["facing"]] + (6 if c["facing"] == "camera" else 0), "mood": c["mood"],
             "does": c["does"], "mess": c["mess"], **({"soot": True} if c.get("soot") else {})}
        side = recorded.side([c["does"], (c.get("next") or {}).get("does")])
        if side and abs(p["turn"]) < 30:                            # some are only understood from the side
            p["turn"] = side
        if relations.TINY.get(c.get("size"), 1) != 1:
            p["scale"] = relations.TINY[c["size"]]
        if c.get("dressed"):                                        # wound in toilet paper since an earlier shot
            color, shade = relations.MATERIALS[c["dressed"]]
            p["wraps"] = [{"kind": c["dressed"], "color": color, "shade": shade, **({"tight": True} if c.get("snug") else {}), **({"fat": True} if c.get("fat") else {})}]
        if c["spot"] == "water cooler" and not c.get("on"):         # beside it and not inside it: he hid the thing he came for (cartoon 74, shots 7 and 19)
            p["at"] = [round(x + .5, 3), round(y - .88, 3)]
            p["turn"] = -40
            if c["does"] in GOES and not c.get("next") and seconds > .9:      # he gets there
                p["next"] = ["stand", round(seconds * .62, 2)]
        r = relations.bulge(c.get("belly"))
        if r:                                                       # a dog up the hoodie: a big belly, seen from the side
            p["bump"] = {"r": r, "alive": bool(relations.ALIVE.search(c["belly"]))}
            p["turn"] = p["turn"] if r < .15 or abs(p["turn"]) >= 30 else -36 if p["at"][0] > .3 else 36
        elif c.get("round"):                                        # eaten that round (meals.py)
            p["bump"] = meals.bump(c, seconds)
            if c["round"][0] != c["round"][1] and abs(p["turn"]) < 30:
                p["turn"] = -34 if p["at"][0] > .3 else 34
        if z < 0:
            p["z"] = round(z, 3)
        if c["spot"] in ON_LADDER + ON_EDGE:
            p["on"] = "ladder" if c["spot"] in ON_LADDER else "edge"
            p["turn"] = 58 if p["on"] == "ladder" else 0           # the ladder is seen from the side, so the face stays in the picture
        elif c["spot"] == "ladder foot":
            p["turn"], p["on"] = 50, "foot"                        # holds it, until they do something else
        if c.get("cream"):
            p["cream"] = True
        if c.get("body"):
            p["body"] = c["body"]
        if c.get("knelt"):
            p["knelt"] = True
        if c.get("down") and c["does"] == "trip":                   # lies there already
            p["down"] = True
        if c.get("sat"):                                           # and sits there already
            p["sat"] = True
        if c.get("outfit"):
            p["outfit"] = c["outfit"]
        if c["who"] in piles:
            k, many = piles[c["who"]]
            p["at"], p["turn"] = [round(x + .42 * k - .2 * (many - 1), 3), y], 0
            p.update(lift=round(.36 * k, 2), late=0 if c.get("down") else round(.35 * k, 2), down=bool(c.get("down")))
        if c["does"] == "carried":                                 # in the arms of whoever else is there
            if len(shot["cast"]) > 1:
                other = shot["cast"][1 if i == 0 else 0]
                p["in_arms"] = other["who"]
            else:
                p["does"] = "fly"
        if c["becomes"]:
            p["then"] = [c["becomes"], round(seconds * .3, 2)]
        if c.get("next") and seconds > .8 and "in_arms" not in p:
            at = round(min(max(.25, c.get("next_at") or seconds * .45), seconds - .35), 2)
            p["next"] = [c["next"]["does"], at]
            if c["next"]["mood"]:
                p["then"] = [c["next"]["mood"], at]
        if c.get("talks"):
            p["talks"] = True
        if c["does"] == "sleep" and any(t["kind"] == "bed" and t["spot"] == c["spot"] for t in shot["things"]):
            p["bed"] = True
            if c.get("awake"):
                p["awake"] = True
        elif any(t["kind"] == "bed" and t["spot"] == c["spot"] for t in shot["things"]):
            p["at"][1] -= .85                                      # beside the bed, not in the middle of it
        if c["holds"]:
            p["holds"] = {c["holds"]: "both" if c["does"] == "carry" or c["holds"] == "parcel" else "R"}
            if c["holds"] == "parcel" and p["does"] in ("stand", "hold", "hips", "point", "shrug", "wave", "think", "nod", "shake head"):
                p["does"] = "carry"                                 # a box takes both hands: it hung in the air beside them (story 49)
        if c.get("phone"):
            p["phone"] = True
            if c.get("under_arm"):
                p["holds"][c["under_arm"]] = "L"
        if c.get("text"):
            p["text"] = c["text"]
            if c["holds"] == "paper":                              # from the side it's only an edge
                p["turn"] = max(-20, min(20, p["turn"]))
                if c["does"] == "hold" and any(t["kind"] == "papers" and t["size"] > 1.9 for t in shot["things"]):
                    p["does"] = "raise"                            # held up, out of the heap
        cast.append(p)
    nap = next((p for p, c in zip(cast, shot["cast"]) if c.get("couch") and "couch" not in {w["kind"] for w in shot.get("world") or []}), None)
    if nap:                                                         # on the couch and not on the rug in front of it, eyes open as soon as something startles them
        nap.update(at=[COUCH[0], COUCH[1]], turn=0, bed=COUCH[2])
        nap.pop("lift", None), nap.pop("late", None), nap.pop("down", None)
        if nap.pop("next", None):
            nap["awake"] = True
        free = [[.85, -.5], [.3, -.55]]
        for p in cast:                                              # and nobody stands in front of their face, which is at the left end, or in the coffee table
            if p is not nap and p["at"][0] > -1.5 and free:
                p["at"] = free.pop(0)
                p["turn"] = -40 if p["turn"] > 0 else p["turn"]
    for p in cast:                                                  # nobody stands hidden right behind somebody on their feet
        for o in cast:
            if p.get("z", 0) == o.get("z", 0) and .5 <= p["at"][1] - o["at"][1] and abs(p["at"][0] - o["at"][0]) < .5 and o["does"] not in ("sit", "sleep", "fall", "carried") and "in_arms" not in p:
                taken = [c["at"][0] for c in cast if c is not p]
                p["at"][0] = max((o["at"][0] - .75, o["at"][0] + .75), key=lambda x: min(abs(x - k) for k in taken))
    for p, c in zip(cast, shot["cast"]):
        if c["does"] in LAUGHS or c["who"] == "gus" and _laughs(shot) and c["does"] in ("fall", "sit", "kneel", "lean in", "stand"):
            p["laughs"] = True
            if p["does"] == "stand" and c["who"] not in busy:
                p["does"] = "laugh"
    for p in cast:                                                  # who stands beside somebody on the floor stands behind them, not in their legs (story 50: the boss stood in Gus's shoes)
        if p["does"] in ("fall", "sleep") and not p.get("bed") and not p.get("lift") and "in_arms" not in p:
            for o in cast:
                if o is not p and o["does"] not in ("fall", "sleep", "fly", "carried", *GOES) and not o.get("on") and -1.2 < o["at"][0] - p["at"][0] < 1.1 and abs(o["at"][1] - p["at"][1]) < .65:
                    o["at"][1] = round(p["at"][1] + .72, 3)
    flat = sorted((p for p in cast if p.get("lift") == 0), key=lambda p: p["at"][0])
    for a, b in zip(flat, flat[1:]):                                # two on the floor side by side: one behind the other, not through each other
        if b["at"][0] - a["at"][0] < 1.7 and abs(b["at"][1] - a["at"][1]) < .6:
            b["at"][1] = round(a["at"][1] + (.65 if a["at"][1] <= 0 else -.65), 3)
    for p in cast:
        who = p.pop("in_arms", None)
        by = next((o for o in cast if o["who"] == who), None)
        if by:
            by["does"], by["turn"], p["turn"] = "carry", 0, 0
            p["at"] = [by["at"][0], by["at"][1] - .34]
    for p in cast:                                                  # a learned move takes more room than a gesture
        if (own["action"].get(p["does"]) or {}).get("body"):
            for o in cast:
                if o is not p and not o.get("on") and abs(o["at"][0] - p["at"][0]) < 1.1 and abs(o["at"][1] - p["at"][1]) < .6:
                    o["at"][0] = round(p["at"][0] + (1.1 if o["at"][0] >= p["at"][0] else -1.1), 3)
    if len(cast) > 1 and IN_FACE.search(shot.get("say") or "") and not shot.get("action"):      # in her face, and not from across the room (story 50)
        a, b = cast[:2]
        if not {a["does"], b["does"]} & {*GOES, *LYING, *FLAT, "sit", "kneel"} and not a.get("on") and not b.get("on"):
            k = 1 if b["at"][0] >= a["at"][0] else -1
            b["at"] = [round(a["at"][0] + k * .74, 3), a["at"][1]]
            a["turn"], b["turn"] = k * 58, -k * 58
    extra = []
    for t in shot["things"]:
        spot = spots[t["spot"]]
        machine = t["kind"] == "printer" or any(o["kind"] == "printer" and o["spot"] == t["spot"] for o in shot["things"])
        p = {"kind": t["kind"], "at": list(spot), "size": t["size"], "seed": seed % 7 + len(props), "color": t["color"], "start": t.get("start", 0)}
        if t["kind"] == "stain":
            p["at"][2] += .02
            p["r"] = .18 * t["size"]
        elif t["kind"] in ("tag", "sign", "truck", "paper", "screen", "printer", "paint", "beam", "dog", "clock", "phone", "parcel"):
            p["text"] = t["text"] or {"tag": "NEW", "sign": "SORRY"}.get(t["kind"], "")
            if t["kind"] == "phone" and p["text"] and cast and shot["camera"]["shot"] not in ("thing", "screen"):
                p["size"] = min(PHONE, p["size"])                  # beside somebody it's a phone, not a board; its words are read in a close look at it
        elif t["kind"] in own["thing"]:
            p["text"] = t["text"]
            _own(p, own["thing"][t["kind"]], cast, place in PLACES and place not in ("street", "rooftop", "town", "space") or bool((own["place"].get(place) or {}).get("inside")))
        if t["kind"] in ("sign", "clock", "paper") and t["spot"] == "wall":      # in front of the curtains and shelves, not behind them
            p["size"] = max(1.0, min(1.25, p["size"]))
            p["at"] = [max(-.55, min(.55, spot[0])), 1.3, round(1.5 - {"sign": .68, "clock": .15}.get(t["kind"], 0) * p["size"], 3)]
        if t["kind"] in SMALL and not p.get("text") and shot["camera"]["shot"] == "thing" and shot["camera"]["on"] == t["spot"]:
            p["size"] = max(1.7, p["size"])                         # the thing it's about, not a speck on the road
        if t["kind"] == "clock" and t["spot"] == "wall" and "table" in spots and place == "living_room":      # the back wall is all window there: it hung in the sky (cartoon 55, shot 10)
            p["at"], p["size"] = [*spots["table"][:2], round(spots["table"][2] + .01, 3)], max(1.2, p["size"])
            bed = next((spots.get(b["spot"]) for b in (*shot["things"], *(shot.get("world") or [])) if b["kind"] == "bed"), None)
            if bed and abs(bed[0] - p["at"][0]) < 1.2:              # beside the bed and not inside it (cartoon 74, shot 28)
                p["at"], p["size"] = [round(bed[0] - 1.34, 3), round(bed[1] - .05, 3), .565], 1.4
                extra.append({"kind": "stool", "at": [p["at"][0], p["at"][1], 0], "size": 1.0, "seed": 1, "color": "", "start": 0})
        elif t["kind"] == "clock" and t["spot"] == "wall" and place == "office" and cast:      # half a metre behind his hip, and nobody knew what it was (cartoon 74, shot 2)
            desk = spots["left desk" if cast[0]["at"][0] <= 0 else "right desk"]
            p["at"], p["size"] = [round(desk[0] + (.2 if desk[0] < 0 else -.2), 3), round(desk[1] - .2, 3), desk[2]], 1.5
        if t["kind"] == "printer":                                  # as big as a person it would hide everybody
            _printer(p, t, cast)
        elif t["kind"] == "paper" and machine and spot[2] < .7:     # a page coming out of the printer's top, big enough to read
            top = next(o for o in shot["things"] if o["kind"] == "printer" and o["spot"] == t["spot"])
            size = min(top["size"], PRINTER)
            p["at"], p["size"] = [spot[0], spot[1] - .3 * size, round(spot[2] + (1.2 if top["text"] else .95) * size, 3)], min(1.3, max(1.0, t["size"]))
        if t["kind"] == "tag":                                     # a name on somebody's chest, not a card at their feet
            worn = next((c["who"] for c in shot["cast"] if c["spot"] == t["spot"] and c["who"] not in piles), None)
            if worn:
                p["wear"], who = worn, next(c for c in cast if c["who"] == worn)
                who["turn"] = max(-22, min(22, who["turn"]))       # and it's turned to us
        if t["kind"] == "parcel" and spot[2] < .1:
            p["rot"] = [-.6, 0, 0]                                 # tipped back, so the name on it can be read
        if t["kind"] == "mosquito":
            p.update(fly=t["spot"] in ("air", "in front of face"), size=1.6 * t["size"])
        if t["kind"] in ("flood", "papers", "ducks"):
            p["before"] = t.get("before", 0)
        if t["kind"] == "papers" and place in ("living_room", "kitchen", "bathroom", "office", "store") and t["size"] <= .6:
            p["size"], p["before"] = min(p["size"], LOW_HEAP), min(p["before"], LOW_HEAP)      # a few papers aren't a flood up to the knees (cartoon 55, shots 27 to 31)
        if t["kind"] == "papers" and any({"kneel", "crawl", "fall", "duck down"} & {c["does"], (c.get("next") or {}).get("does")} for c in shot["cast"]):
            p["size"], p["before"] = min(p["size"], LOW_HEAP), min(p["before"], LOW_HEAP)      # over their knees nobody can tell that they kneel (cartoon 46, shots 22 and 23)
        if t["kind"] in ("dog", "cat", "duck") and any(o["kind"] == "chair" and o["spot"] == t["spot"] for o in shot["things"]):
            p["at"][2] += .5
        if t["spot"] == "in front of face" and (t["kind"] in OBJECTS or "box" in p) and cast:      # that person's face, wherever they stand
            p["face"] = next((c for c in cast if c["who"] == shot["camera"]["on"]), cast[0])["who"]
            p["at"], p["rot"] = ([0, -.3, .02], [-1.2, 0, 0]) if t["kind"] == "cake" else ([0, -.27, .03], [math.pi / 2 if t["kind"] in ("pizza", "cookie") else 0, 0, 0])
            p["size"] = min(p["size"], {"pizza": .65, "cake": 1.2, "paper": .85}.get(t["kind"], .3 / max(p["box"]) if "box" in p else 1.0))      # the eyes stay free
        message = t["kind"] == "phone" and p.get("text") and cast and p["at"][2] < .6 and shot["camera"]["shot"] not in ("thing", "screen")      # on the floor nobody could read it
        if (t["spot"] == "air" or message) and (t["kind"] in OBJECTS or "box" in p) and shot["camera"]["shot"] != "thing":      # it floats beside a head, not across the mouth
            near = min((c for c in cast if "z" not in c), key=lambda c: abs(c["at"][0] - p["at"][0]), default=None) if message else next((c for c in cast if abs(c["at"][0] - p["at"][0]) < .4 and abs(c["at"][1] - p["at"][1]) < 1 and "z" not in c), None)
            if near:
                p["at"] = [round(near["at"][0] - (.72 if message else .27), 3), round(near["at"][1] + (.12 if message else -.2), 3), 1.0 if message else 1.7]      # beside them: the phone was over his face and his thumb (cartoon 67, shot 1)
                p["size"] = PHONE if message else max(p["size"], .9) if t["kind"] in SMALL else min(p["size"], .8)
        if t["kind"] in fix.get("near", ()):
            p["size"] = round(p["size"] * 2.2, 3)
        if t.get("quiet"):
            p["quiet"] = True
            if t.get("cold"):
                p["cold"] = True
        if t["enters"]:
            p[t["enters"]] = True if t["enters"] in ("drops", "pops", "escapes") else (-7.0 if spot[0] < 0 else 7.0)
        props.append(p)
    props += extra
    lies = next((p for p in props if p["kind"] == "bed"), None)
    if lies and not any(p.get("bed") for p in cast):                # nobody under the blanket: it lies flat
        lies["flat"] = True
        if place == "street" and cast:                              # out on the lawn it stands behind whoever the shot is about: he lay across it, and she walked out of the door into it (cartoon 92, shots 18 to 20)
            lies["at"] = [round(.35 + sum(p["at"][0] for p in cast) / len(cast), 3), round(max(p["at"][1] for p in cast) + .55 + .5 * lies["size"], 3), 0]
            lies["behind"] = True
    moved = {}
    for p, t in zip(props, shot["things"]):                         # what would be inside the bed is on it, in front
        if lies and p is not lies and t["kind"] in OBJECTS and p["at"][2] < .4 and not p.get("face") and abs(p["at"][0] - lies["at"][0]) < 1.15 and abs(p["at"][1] - lies["at"][1]) < .6:
            p["at"] = [lies["at"][0] - .3, lies["at"][1] - .36, .43]
            p["size"], moved[t["spot"]] = min(p["size"], .9), p["at"]
    basics.beside(props, cast, shot)
    for p, t in zip(props, shot["things"]):                         # a tag on the couch hangs beside whoever sits there, not behind their back (cartoon 55, shot 1)
        if t["kind"] == "tag" and t["spot"] == "on couch" and not p.get("wear") and any(c["does"] == "sit" or a.get("to") == "couch" and a.get("who") == c["who"] for c in shot["cast"] for a in shot.get("action") or [{}]):
            p["at"], p["size"] = [round(p["at"][0] - .8, 3), .36, .62], 2.5
            p["beside"] = True
    _in_the_tree(shot, place, cast, props)
    for p in props:                                                 # the line starts right behind whoever stands first in it, on the left
        if p["kind"] == "line":
            first = min(cast, key=lambda c: c["at"][0], default=None)
            if first and first["at"][0] > -.6:
                first["at"][0] = -.75
            p["at"] = [round(max([c["at"][0] for c in cast if c["at"][1] > -.4], default=-1.0) + .5, 3), round((first["at"][1] if first else 0) + .1, 3), 0]
    _play(cast, props, shot, seconds, spots)
    for p in cast:                                                  # a megaphone at the mouth is seen from the side, or it's all there is to see of the face
        if "megaphone" in p.get("holds", {}) and "announce" in (p["does"], (p.get("next") or [None])[0]) and abs(p["turn"]) < 48 and not p.get("on"):
            other = next((o for o in cast if o is not p), None)
            p["turn"] = 52 if (other["at"][0] >= p["at"][0] if other else p["turn"] >= 0) else -52
    for p in cast:                                                  # walking goes past the bed, not through it
        if lies and _goes(p["does"]) and abs(p["at"][0] - lies["at"][0]) < 2.6:
            p["at"][1] = min(p["at"][1], round(lies["at"][1] - 1.25, 3))
    for b in [q for q in props if q["kind"] == "bed"]:              # nor does anybody stand or crawl in the middle of it, wherever the plan put the two (story 39)
        wide, deep = 1.03 * b["size"], .5 * b["size"]
        for p in cast:
            if p["does"] not in ("sleep", "carried") and not p.get("bed") and not p.get("on") and "in_arms" not in p and p.get("z", 0) < .1 and abs(p["at"][0] - b["at"][0]) < wide + .15 and -deep - .4 < p["at"][1] - b["at"][1] < deep:
                p["at"][1] = round(b["at"][1] - deep - .4, 3)
    gone = next((p for p in cast if p["does"] in GOES or (p.get("next") or [None])[0] in GOES), None) if LEAVES.search(shot.get("say") or "") and len(cast) > 1 and not shot.get("action") and not shot["camera"].get("tight") else None
    if gone:                                                        # out of the picture, while the camera stays with whoever stays
        k = -1 if gone["at"][0] < 0 and not nap else 1
        gone["at"][0], gone["turn"], gone["exit"] = round(k * .7, 3), k * 88, True
        shot = dict(shot, camera=dict(shot["camera"], shot="wide", move="still", on=next(p["who"] for p in cast if p is not gone)))
    if nap and len(cast) > 1 and shot["camera"]["move"] == "push" and shot["camera"]["shot"] != "thing":
        shot = dict(shot, camera=dict(shot["camera"], shot="wide", move="still"))      # going closer cuts off whoever stands beside the couch
    cam, on = shot["camera"], shot["camera"]["on"]
    if on in moved and cam["shot"] == "thing":
        spots = dict(spots, **{on: moved[on]})
    focus = on if on in _people() else list(spots[on]) if on else (cast[0]["who"] if cast else props[0]["at"])
    view = "sky" if place == "town" else cam["shot"]
    if view in ("low", "close", "medium") and any(t["kind"] == "printer" and t["spot"] == on for t in shot["things"]):
        view = "thing"                                              # aimed at the printer: that's what it's about
    if cast and isinstance(focus, list) and view in DISTANCE and view != "far":
        near = min(math.hypot(c["at"][0] - focus[0], c["at"][1] - focus[1]) for c in cast)
        if near > (1.6 if view == "wide" else 1.0):                 # aimed at a far window, the camera would leave everybody out
            focus = cast[0]["who"]
    acts = {d for p in cast for d in (p["does"], (p.get("next") or [None])[0])}
    past = None
    heights = {p.get("z", 0) for p in cast}
    if place == "rooftop" and cast and view != "thing":             # up on the roof, on the ladder and down on the lawn at once: the whole house, or only one of them
        if max(heights) - min(heights) > .9 and (view in ("wide", "high", "top", "shoulder", "low") or not isinstance(focus, str)):
            view = "far"
        elif isinstance(focus, str) and len(heights) > 1:
            cam = dict(cam, tight=True)
        up_there = [p for p in cast if p.get("on") in ("ladder", "edge")]
        if up_there and view in ("top", "high", "shoulder"):
            view = "medium"                                         # from above there'd only be a roof in the picture
        if view == "medium" and any(p["who"] == focus for p in up_there):
            cam = dict(cam, tight=True)
    if view == "shoulder" and len(cast) > 1 and any(p["who"] == focus and p["does"] in ("kneel", "beg") for p in cast):      # past somebody who stands, down at somebody on their knees: a back as big as a wall (scoreboard 4, cartoon 37, shot 34)
        view = "two"
    if view == "shoulder" and any(p["who"] != focus and {"paper", "notice", "sign"} & set(p.get("holds") or {}) for p in cast):      # the blank back of his page was the biggest thing in the picture (cartoon 77, shot 36)
        view = "two"
    if view == "shoulder":                                          # two people who face each other, or it's just a close look
        b = next((p for p in cast if p["who"] == focus), cast[-1] if cast else None)
        a = next((p for p in cast if p is not b), None)
        if a and b and not acts & {"trip", "fall", *LYING, "walk", "run", "sneak"}:
            side = 1 if b["at"][0] >= a["at"][0] else -1
            mid = max(-.6, min(.7, (a["at"][0] + b["at"][0]) / 2))
            a["at"], b["at"] = [round(mid - side * .62, 3), -.1], [round(mid + side * .62, 3), -.1]
            a["turn"], b["turn"], focus, past = side * 88, -side * 62, b["who"], a["who"]
            if a["does"] in ("shrug", "wave", "point", "raise", "cheer", "panic", "hold", "reach", "scream", "gasp", "throw") and not a.get("holds"):
                a["does"] = "stand"                                  # so near to us an arm covers whoever we look at (cartoon 38, shot 3)
            a["looks"], b["looks"] = [[0, [*b["at"], 1.4]]], [[0, [*a["at"], 1.4]]]
        else:
            view = "medium"
    if any(recorded.floor(d) for d in acts) and view in ("medium", "close", "low", "face", "top"):
        view = "two" if len(cast) < 2 else "wide"                   # from standing to lying, all of it
    if acts & {"trip", *LYING} and view in ("medium", "close", "low", "two", "face", "top"):
        view = "wide"                                               # a whole body lying sideways needs the room
    if view in ("close", "face") and acts & {"jump", "cheer", "fall", "pick up", "kick", "duck down", "stomp", "run", "dance", "throw", "drop"} | acts & {k for k, r in own["action"].items() if r["body"]}:
        view = "medium"                                             # up close the action itself would be out of the picture
    if view in ("close", "face") and any({"megaphone", "sign", "cake"} & set(p.get("holds", {})) or "paper" in p.get("holds", {}) and p.get("text") for p in cast if p["who"] == focus):
        view = "medium"                                             # up close it hides the face, or its words are cut off
    if view == "face" and any(p["who"] == focus and p.get("phone") for p in cast):
        view = "close"                                              # the phone at the ear is what tells it's a call
    reads = next((p for p in cast if "paper" in p.get("holds", {}) and p.get("text")), None)
    if reads and view in ("medium", "close", "low", "face", "top"):                # words are to be read: near whoever holds them, all of the page in it
        view, focus, cam = "medium", reads["who"], dict(cam, tight=True, move="push" if cam["move"] == "crash" else cam["move"])
    if cast and view != "thing" and view != "far" and place not in ("town", "space") and all("lift" in p for p in cast) and not any(p.get("bed") for p in cast):
        xs, ys = [p["at"][0] for p in cast], [p["at"][1] for p in cast]
        view, focus = "down", [round(sum(xs) / len(xs) - .25, 3), sum(ys) / len(ys), 0]      # everybody lies on the floor: the camera looks down at them
        broad = max(1.0, min(1.5, (max(xs) - min(xs) + 1.7) / 2.1))
    aloft = any(p["does"] == "raise" and p.get("holds") for p in cast)
    if aloft and view == "low":
        view = "medium"
    if view == "far" and place not in ("street", "rooftop"):
        view = "wide"
    if view == "thing" and any(t["kind"] in ("flood", "papers", "ducks", "beam", "crowd", "car", "truck", "police car", "ladder", "pizza boxes") for t in shot["things"][:1]):
        view = "far" if place == "street" else "wide"               # too big for a close look
    if view == "low" and any(t["kind"] in ("flood", "papers") for t in shot["things"]):
        view = "medium"                                             # a camera at floor height would be under water
    if view == "thing" and any(t["kind"] == "screen" for t in shot["things"][:1]):
        focus = list(spots[shot["things"][0]["spot"]]) if isinstance(focus, str) else focus      # aimed at a person: the screen is what it's about
        view, focus = "screen", [focus[0], focus[1] + .185, 1.05]
    back = max([1.0] + [1.15 * t["size"] for t in shot["things"] if on and t["spot"] == on]) if view == "thing" else 1.7 if view == "sky" and cam["shot"] == "far" else 1.0
    if view == "thing" and any(t["kind"] == "dog" and t["spot"] == on for t in shot["things"]):
        lap = .5 if any(t["kind"] == "chair" and t["spot"] == on for t in shot["things"]) else 0
        focus, back = [focus[0], focus[1], focus[2] + .33 + lap], back * 1.25    # his face, not his feet
    if view == "thing":
        tall = next((t for t in shot["things"] if t["kind"] in ("clock", "phone", "bed", "parcel") and (not on or t["spot"] == on)), None)
        if tall:                                                    # its middle, not its feet
            up, more = {"clock": (.15, .95), "phone": (.4 if tall["text"] else .05, 1.15 if tall["text"] else 1.0), "bed": (.35, 2.3), "parcel": (.12, .8)}[tall["kind"]]
            focus, back = [focus[0], focus[1], focus[2] + up * tall["size"]], more * max(.8, tall["size"])
        hung = next((p for p, t in zip(props, shot["things"]) if t["spot"] == "wall" and t["kind"] in ("sign", "clock", "paper") and on == "wall"), None)
        if hung:
            focus, back = [*hung["at"][:2], 1.5], hung["size"]
        elif any(t["kind"] in SMALL and t["spot"] == on and not t["text"] for t in shot["things"]):
            focus, back = [focus[0], focus[1], focus[2] + .1], .8
        mine = next((p for p, t in zip(props, shot["things"]) if t["kind"] in own["thing"] and (not on or t["spot"] == on)), None)
        if mine:                                                    # all of it, whatever size it is
            w, d, h = (v * mine["size"] for v in mine["box"])
            focus, back = [*mine["at"][:2], round(mine["at"][2] + h / 2, 3)], round(min(3.2, max(.45, (d / 2 + max(1.7 * h, 2.7 * w)) / 1.35)), 3)
    if view == "sky" and any(t["kind"] == "paint" for t in shot["things"]):
        back = {"far": 1.15, "high": .85}.get(cam["shot"], .7)      # near enough to read the roofs
    if view in ("medium", "low", "wide") and len(cast) > 1 and place != "town" and not (cam.get("tight") and view != "wide"):
        xs = [c["at"][0] for c in cast]
        if max(xs) - min(xs) > 1.5 and (view != "wide" or fix.get("gather")):              # they talk to each other, not across a hall
            mid, squeeze = sum(xs) / len(xs), 1.5 / (max(xs) - min(xs))
            for c in cast:
                c["at"][0] = round(mid + (c["at"][0] - mid) * squeeze, 3)
            xs = [c["at"][0] for c in cast]
        if fix.get("gather") and max(c["at"][1] for c in cast) - min(c["at"][1] for c in cast) > .6 and not any(c.get("z") or c.get("on") for c in cast):      # nor so far in front of each other that the nearest one is a back, or out of the picture altogether (scoreboard 4, cartoon 37, shots 25 and 26)
            deep = next((c["at"][1] for c in cast if c["who"] == cam["on"]), cast[0]["at"][1])
            row = sorted(cast, key=lambda c: c["at"][0])
            for i, c in enumerate(row):
                c["at"] = [round(sum(xs) / len(xs) + (i - (len(row) - 1) / 2) * .74, 3), round(deep + (.06 if i % 2 else 0), 3), *c["at"][2:]]
            xs = [c["at"][0] for c in cast]
        xs += [p["at"][0] for p in props if p["kind"] == "printer" and abs(p["at"][1] - cast[0]["at"][1]) < .7]      # it's one of them
        view, focus = "two" if view != "wide" else "wide", [sum(xs) / len(xs), cast[0]["at"][1], 1.0 if view != "wide" else .8]
        back = min(1.6, max(1.0, (max(xs) - min(xs) + 1.1) / (1.75 if view == "two" else 2.35)))      # both of them fit, arms and all
    elif view in ("high", "top") and len(cast) > 1 and place != "town" and not cam.get("tight"):
        xs = [c["at"][0] for c in cast]                             # looking down on all of them, not only on one
        focus, back = [sum(xs) / len(xs), cast[0]["at"][1], .6], min(1.4, max(.8, (max(xs) - min(xs) + .9) / 1.9))
        view = "high"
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
    if view == "down":
        back = max(back, broad)
    busy = {q for a in shot.get("action") or [] for q in (a.get("who"), a.get("to"))} if place not in ("town", "space") else set()      # whoever takes part in an action stays: it brings its own camera
    if reads and view == "medium":
        hand = reads["at"][0]                                       # somebody right behind the page would only be half a person
        for c in cast:                                              # who the page is for stands on its other side: Gus was gone from the shot in which he hears what he signed (cartoon 54, shot 37)
            if c is not reads and c["who"] not in busy and c["who"] in (shot.get("must") or {}).get("people", []) and hand - 1.3 < c["at"][0] < hand:
                c["at"][0], c["turn"] = round(hand + .95, 3), -38
        cast = [c for c in cast if c is reads or c["who"] in busy or not hand - 1.3 < c["at"][0] < hand]
        back, side = max(back, 1.15), -.2                           # the page is in the hand on the left of the picture
    beside = next((p for p in props if p["kind"] == "printer" and p["size"] > .5), None)
    if view == "medium" and beside and isinstance(focus, str):      # the printer is in the story: it stays in the picture
        dx = beside["at"][0] - next(c["at"][0] for c in cast if c["who"] == focus)
        if abs(dx) < 1.3:
            full = reads or any(c.get("holds") and abs(c["turn"]) < 30 for c in cast if c["who"] == focus)
            back, side = (max(back, 1.55), round(dx * .5 - .45, 3)) if full else (max(back, 1.4), round(dx * .5, 3))
    if view == "face" and isinstance(focus, str):                   # only that face: no elbow or megaphone of somebody next to them
        cast = [c for c in cast if c["who"] == focus or c["who"] in busy]
        for c in cast:
            c["holds"] = {k: v for k, v in c.get("holds", {}).items() if k != "megaphone"}
    if view == "thing":                                             # a printer needs more room than a cup
        found = next((p for p, t in zip(props, shot["things"]) if t["kind"] == "printer" and (not on or t["spot"] == on)), None)
        if found:
            page = any(p["kind"] == "paper" and abs(p["at"][0] - spots[t["spot"]][0]) < .3 for p, t in zip(props, shot["things"]))
            focus, back = [found["at"][0], found["at"][1], round(found["at"][2] + (1.2 if page else .85) * found["size"], 3)], 1.9 if page else 1.4
            cam = dict(cam, move="push" if cam["move"] == "crash" else cam["move"])
            cast = [c for c in cast if c["who"] in busy]            # half a person at the edge only distracts
            found["toss"] = 4 * found.get("toss", 1)                # its pages fly well past the words on it
    if view != "far" and place == "street":
        curb = next((p for p in props if p["kind"] in BIG), None)
        props = [p for p in props if p["kind"] not in BIG]
        if curb and view not in ("thing", "screen") and cast and all(c["at"][1] < CURB - .8 for c in cast):      # parked behind the people: the words are about it
            mid = sum(c["at"][0] for c in cast) / len(cast)
            curb["at"][:2] = [round(mid + (.75 if len(cast) < 2 else .1), 3), CURB]
            if curb["kind"] == "truck" and "truck" in ((shot.get("must") or {}).get("things") or []) and not shot.get("action"):      # the joke is the truck: all of it, with what's written on it, and not "COOK" (scoreboard 4, cartoon 38, shot 18)
                curb["at"][0], curb["size"], view, back = round(mid - .1, 3), min(curb["size"], 1.15), "wide", max(back, 1.42)
                if not isinstance(focus, str):
                    focus = [round(mid, 3), focus[1], 1.0]
            props.append(curb)
    big = [p for p in props if p["kind"] in BIG]
    if big and view == "far":                                       # one vehicle at a time, with the people beside it, not behind it
        keep = max(big, key=lambda p: (p["kind"] == "truck", p.get("start", 0)))
        props = [p for p in props if p["kind"] not in BIG or p is keep]
        side = -1 if keep["at"][0] >= 0 else 1
        for i, c in enumerate(cast):
            c["at"][0] = side * (1.35 - .75 * i)
        reach = (1.85 if keep["kind"] == "truck" else 1.3) * keep["size"]
        if cast and keep["at"][1] < 0 and any(abs(c["at"][0] - keep["at"][0]) < reach + .2 for c in cast):      # they stood behind it (cartoon 66, shot 21): its front is in the picture, and they stand before its nose
            keep["size"] = min(keep["size"], 1.0)
            keep["at"][0] = 1.05
            for i, c in enumerate(cast):
                c["at"][:2] = [round(-1.2 - .7 * i, 3), round(min(.2, c["at"][1]), 3)]
    if view == "thing":                                             # damage from before doesn't drift in front of a close look
        props = [p for p, t in zip(props, shot["things"]) if t.get("start", 0) or t["kind"] != "smoke" or list(spots[t["spot"]]) == focus] or props
    heap = max([t["size"] for t in shot["things"] if t["kind"] == "papers"] or [0])
    if view == "screen":                                            # nothing flies in front of words that must be read
        back = 1.15
        props = [p for p in props if p["kind"] != "papers"]
    if view in ("far", "sky"):
        focus = [-1.0, -.4, 0] if place == "rooftop" else [0, .4, 0] if view == "far" else [0, 2.4, 0]
        view = "house" if place == "rooftop" else view
    angle = 0 if view in ("far", "sky", "house") or place == "space" else (-14, 10, -6, 16)[seed % 4]
    if cast and view in DISTANCE:
        _clear(props, cast, view, focus, angle, back)
    if view == "thing" and on == "wall":
        angle = 0
    if shot.get("feel") and angle and view not in ("thing", "screen") and not reads:      # a bolder side, and not always the same one
        angle = SIDES[cam["from"]] if cam.get("from") else (-20, 12, -8, 24)[seed % 4]
        angle = max(-18, min(18, angle)) if view == "wide" else angle
    for p in cast:                                                  # alone with a megaphone: turned away from the side the camera is on
        if len(cast) == 1 and "megaphone" in p.get("holds", {}) and "announce" in (p["does"], (p.get("next") or [None])[0]) and not p.get("on"):
            p["turn"] = -52 if angle > 0 or not angle and p["turn"] < 0 else 52
    if shot.get("view") and view in ("medium", "close", "low", "two", "wide") and not reads and on != "wall":
        angle = max(-18, min(18, shot["view"])) if view == "wide" else shot["view"]
    if fix.get("turn") and view in ("medium", "close", "low", "two", "wide", "face"):      # past whatever stood in between
        angle = fix["turn"]
    along = None
    move, goer = cam["move"], next((c for c in cast if _goes(c["does"]) and focus == c["who"]), None)
    if goer and view in ("medium", "close", "low", "face", "high"):
        move = "track"                                              # beside them all the way
        goer["far"] = 1
        for c in cast:                                              # who runs along with them keeps up
            if c is not goer and _goes(c["does"]):
                c["far"] = 1
    elif move == "track" and view in ("wide", "two") and place == "street" and len(cast) > 1 and all(_goes(c["does"]) and c.get("turn", 0) * cast[0].get("turn", 0) > 0 for c in cast):
        along = next((c["who"] for c in cast if c["who"] == cam.get("on")), cast[0]["who"])      # all of them run down the street: the camera goes along, or the first one is out of the picture after a second (exam, 2026-12-31, cartoon 37, shot 22)
        for c in cast:
            c["far"] = 1
    elif move == "track" or move == "slide" and any(_goes(c["does"]) for c in cast):
        move = "still" if any(_goes(c["does"]) for c in cast) else "push"      # or they'd leave the picture
    to = None
    if move == "pan":
        to = _spot_of(cam["to"], shot, cast, spots) if cam.get("to") and cam["to"] != focus and (cam["to"] in spots or any(p["who"] == cam["to"] for p in cast)) else None
        move = "pan" if to and view in ("medium", "close", "face", "low") and not reads else "push"
    if move in ("tilt", "arc") and view not in ("medium", "close", "low", "two"):
        move = "push"
    if place == "rooftop" and view == "medium" and any(p["who"] == focus and p.get("on") in ("ladder", "foot") for p in cast):
        side = .22                                                  # the ladder is in the story too
    if place == "rooftop":
        move = "push" if view == "house" and move not in ("still", "pull", "shake") else move
    for p in props:                                                 # the people have moved together since: the phone goes along, on the side where nobody stands
        near = next((c for c in cast if c["who"] == p.pop("beside_who", None)), None)
        if near:
            k = 1 if any(c is not near and c["at"][0] < near["at"][0] for c in cast) else -1
            p["at"][0] = round(near["at"][0] + k * .62, 3)
            if len(cast) > 1 and k * near["at"][0] > 0:             # and there's room for it in the picture
                for c in cast:
                    c["at"][0] = round(c["at"][0] - k * .25, 3)
                p["at"][0] = round(p["at"][0] - k * .25, 3)
            if view == "two" and not isinstance(focus, str):        # and near enough to read it
                for c in cast:
                    c["at"][0] = max(near["at"][0] - 1.05, min(near["at"][0] + 1.05, c["at"][0]))
                xs = [p["at"][0] - .2, *(c["at"][0] + .3 for c in cast), *(c["at"][0] - .3 for c in cast)] + [p["at"][0] + .2]
                focus, back = [round((min(xs) + max(xs)) / 2, 3), *focus[1:]], round(min(back, .62 * (max(xs) - min(xs))), 3)
    level = next((p.get("z", 0) for p in cast if p["who"] == focus), 0) if isinstance(focus, str) else cast[0].get("z", 0) if cast and view in ("two", "wide", "high", "down", "medium") else 0
    back = round(back * fix.get("back", 1), 3)
    out = {**({q: True for q in ("lawn", "door_open") if shot.get(q) and place == "street"}), "set": place, "night": night, "seconds": seconds, "out": str(out), "cast": cast, "props": props, "seed": seed,
           "camera": {**({"along": along} if along else {}), "shot": view, "move": move, "on": focus, "angle": angle, "back": back, "side": round(side + fix.get("slide", 0), 3), "past": past, "to": to, "level": level,
                      "hand": .005 if shot.get("feel") in ("panic", "suspense") and move in ("push", "still", "pan") and view in ("medium", "close", "low", "two", "face") else 0,
                      "over": round(.36 * heap + .55, 3) if heap else 0,
                      "up": .5 if view == "high" and isinstance(focus, list) else .45 if view == "wide" and any(p["does"] == "raise" and "sign" in p.get("holds", {}) for p in cast) else 0}}
    out["throws"] = {}
    for c in shot["cast"]:                                          # what's thrown goes at whoever they look at, and just past them
        a, b = (next((p for p in cast if p["who"] == who), None) for who in (c["who"], c.get("looks")))
        if a and "throw" in (a["does"], (a.get("next") or [""])[0]) and len(cast) > 1 and a is not b:
            b = b or next(p for p in cast if p is not a)
            way = 1 if b["at"][0] >= a["at"][0] else -1
            out["throws"][a["who"]] = [round(b["at"][0] + way * .3, 3), b["at"][1], 1.15]
    used = {"thing": [t["kind"] for t in shot["things"]] + [c["holds"] for c in shot["cast"]], "place": [place], "person": [c["who"] for c in shot["cast"]],
            "action": [d for c in shot["cast"] for d in (c["does"], (c.get("next") or {}).get("does"))]}
    mine = {k: {name: own[k][name] for name in used[k] if name in own[k] and not (k == "action" and name in DOES)} for k in used}
    if any(mine.values()):                                          # how to draw what's new, for the drawing step
        out["learned"] = {k: v for k, v in mine.items() if v}
    if shot.get("lamp"):
        out["lamp_falls"] = .3 if shot["lamp"] == "falls" else -.7
    return out
