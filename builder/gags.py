"""Pictures that are known to be understood with the sound off, for the moments a story stands on.

Of the big moments of 25 stories about half could be read from their test picture, and stories 49 to 52 were all dropped for the rest. The ones that worked were the same few kinds of
picture every time: one or two people, one thing, one plain event. The ones that failed had been thought up freely and put together for the first time.

So these pictures are built and looked at beforehand. A story picks a "gag" by its name and says who, what and where; the shot itself comes from here, with the camera and the places that were tried out
(fill()). What happens in the story, why, and what is said about it stays free. A gag that keeps failing on this computer leaves the list by itself (failing()), and what the last stories used is
named, so that they don't all look alike.

In a shot: $a is who it happens to or who does it, $b the other one, $x the thing, $text what is written."""
import copy
import re

ENOUGH, FAILS = 3, .5           # a gag that was tried this often and was clear less often than this isn't offered any more
RECENT = 2                      # stories whose gags are named as used


def _s(camera, cast, action=(), things=()):
    return {"camera": camera, "cast": list(cast), **({"action": list(action)} if action else {}), **({"things": list(things)} if things else {})}


def _c(shot, on="$a", move="still"):
    return {"shot": shot, "move": move, "on": on, "from": "front"}


def _p(who, spot, does="stand", mood="shocked", **k):
    return {"who": who, "spot": spot, "does": does, "mood": mood, "facing": "camera", **k}


ROOMS = ("living_room", "kitchen", "office", "boss office", "bare living room")
OUT = ("street",)
# name: what is seen | where it works, the first one when the story doesn't say | who $a, $b and what $x are when it doesn't say, and which $x are possible | the shot
GAGS = {
    "hat": {"seen": "$b puts the $x on $a's head, where it stays like a hat", "places": (*ROOMS, "street"), "b": "wife", "x": ("cake", "bucket", "pan", "cone", "parcel"),
            "shot": _s(_c("medium"), [_p("$a", "middle", mood="disbelief"), _p("$b", "right", mood="angry", holds="$x", looks="$a")], [{"who": "$b", "do": "put", "what": "$x", "to": "$a"}])},
    "squashed": {"seen": "a big $x comes down on $a, only the head and arms stick out from under it", "places": (*ROOMS, "street"), "x": ("couch", "boxes", "fridge", "bathtub", "tv", "table"),
                 "shot": _s(_c("medium"), [_p("$a", "middle", mood="shocked")], [{"who": None, "do": "land on", "what": "$x", "to": "$a", "ends": "falls"}])},
    "cracks in two": {"seen": "a $x comes down on $a's head and cracks in half; $a sits between the two halves", "places": ("living_room", "bare living room", "kitchen", "street"), "x": ("bathtub", "table", "toilet", "couch"),
                      "shot": _s(_c("medium"), [_p("$a", "middle", mood="shocked")], [{"who": None, "do": "land on", "what": "$x", "to": "$a", "ends": "breaks in two"}])},
    "through the wall": {"seen": "a $x crashes through the wall into the room and $b jumps back", "places": ("living_room", "bare living room", "kitchen", "office"), "b": "wife", "x": ("truck", "car", "police car"),
                         "shot": _s(_c("wide"), [_p("$b", "right", does="stand", mood="shocked")], [{"who": None, "do": "drive through", "what": "$x", "to": "wall"}])},
    "door falls flat": {"seen": "$a crashes through the shut door, which falls flat on the floor, while $b looks on", "places": ("bare living room", "living_room", "office", "kitchen"), "b": "brother",
                        "shot": _s(_c("wide"), [_p("$a", "left", mood="shocked"), _p("$b", "right", does="hips", mood="shocked", looks="$a")], [{"who": "$a", "do": "break through", "to": "door"}])},
    "thrown out": {"seen": "$b shoves $a out of the front door, and $a flies onto the street", "places": OUT, "b": "wife",
                   "shot": _s(_c("wide"), [_p("$b", "front door", mood="angry", looks="$a"), _p("$a", "front door", mood="scream")], [{"who": "$b", "do": "push", "to": "$a", "ends": "flies"}])},
    "shut out": {"seen": "$b shuts the house door while $a stands outside and sees it happen", "places": OUT, "b": "neighbor",
                 "shot": _s(_c("wide", "$b"), [_p("$b", "right", mood="smug"), _p("$a", "left", mood="shocked", then={"does": "scream", "mood": "scream"}, looks="$b")], [{"who": "$b", "do": "close", "to": "door"}])},
    "like a baby": {"seen": "$b carries $a in both arms like a baby", "places": (*ROOMS, "street", "bathroom"), "b": "brother",
                    "shot": _s(_c("medium"), [_p("$b", "middle", mood="happy", looks="$a"), _p("$a", "right", mood="shocked")], [{"who": "$b", "do": "carry", "to": "$a", "ends": "in the arms"}])},
    "on the shoulders": {"seen": "$a, a grown man, sits on $b's shoulders like a toddler", "places": ("street", "living_room", "office"), "b": "brother",
                         "shot": _s(_c("wide"), [_p("$b", "middle", mood="happy"), _p("$a", "right", mood="dead inside")], [{"who": "$b", "do": "carry", "to": "$a", "ends": "on the shoulders"}])},
    "read this": {"seen": "$a holds up a page that says $text", "places": (*ROOMS, "street", "bathroom"), "text": True,
                  "shot": _s(_c("close"), [_p("$a", "middle", does="hold", mood="shocked", holds="paper", text="$text")])},
    "handed a page": {"seen": "$b holds a page out to $a that says $text", "places": (*ROOMS, "street"), "b": "boss", "text": True,
                      "shot": _s(_c("medium"), [_p("$b", "left", mood="dead inside", looks="$a"), _p("$a", "right", mood="worried", then={"does": "stand", "mood": "shocked"}, looks="paper")], [{"who": "$b", "do": "offer", "what": "paper", "to": "$a", "text": "$text"}])},
    "name tag": {"seen": "$b slaps a tag on $a's chest that says $text", "places": (*ROOMS, "street"), "b": "boss", "text": True,
                 "shot": _s(_c("medium"), [_p("$a", "middle", mood="disbelief"), _p("$b", "left", mood="smug", looks="$a")], [{"who": "$b", "do": "attach", "what": "tag", "to": "$a", "text": "$text"}])},
    "lawn sign": {"seen": "a big sign on the lawn says $text; $b is proud of it and $a sinks to the knees", "places": OUT, "b": "wife", "text": True,
                  "shot": _s(_c("wide", "$b"), [_p("$b", "right", does="cheer", mood="happy"), _p("$a", "left", mood="shocked", then={"does": "to the knees", "mood": "scream"}, looks="$b")], (), [{"kind": "sign", "spot": "middle", "size": 2, "text": "$text"}])},
    "big chair": {"seen": "$a sits in a chair far too big, like a king", "places": ("boss office", "living_room", "office", "street"),
                  "shot": _s(_c("medium"), [_p("$a", "middle", mood="smug")], [{"who": "$a", "do": "sit", "to": "chair"}], [{"kind": "chair", "spot": "middle", "size": 1.5}])},
    "takes the couch": {"seen": "$b sits on $a's couch as if it were theirs, and $a stands beside it", "places": ("bare living room", "living_room"), "b": "brother",
                        "shot": _s(_c("wide", "$b"), [_p("$b", "right", does="sit", mood="smug", size="big"), _p("$a", "front", mood="dead inside", then={"does": "to the knees", "mood": "scream"}, looks="$b")], [{"who": "$b", "do": "sit", "to": "couch"}], [{"kind": "couch", "spot": "right", "size": 1}])},
    "laughing on the floor": {"seen": "$a rolls on the floor laughing while $b looks down, not amused", "places": (*ROOMS, "street"), "b": "boss",
                              "shot": _s(_c("medium"), [_p("$a", "middle", does="belly laugh", mood="excited", then={"does": "fall", "mood": "excited"}), _p("$b", "right", does="hips", mood="angry", looks="$a")])},
    "soaked": {"seen": "$b empties a bucket of water over $a's head", "places": (*ROOMS, "street", "bathroom"), "b": "neighbor",
               "shot": _s(_c("medium"), [_p("$b", "left", mood="angry", holds="bucket", looks="$a", size="big"), _p("$a", "middle", mood="shocked")], [{"who": "$b", "do": "pour", "what": "bucket", "to": "$a"}])},
    "has to pee": {"seen": "$a hops with the knees pressed together", "places": ("bathroom", *ROOMS, "street"), "shot": _s(_c("medium"), [_p("$a", "middle", does="pee dance", mood="scream")])},
    "smashes the wall": {"seen": "$a hammers a big hole into the wall of the room", "places": ("kitchen", "living_room", "bare living room", "office", "bathroom"),
                         "shot": _s(_c("medium"), [_p("$a", "middle", mood="angry", holds="hammer")], [{"who": "$a", "do": "smash", "to": "wall", "with": "hammer", "ends": "breaks"}])},
    "peeks through the wall": {"seen": "$b's head comes out of a hole in the wall, right beside $a", "places": ("living_room", "bare living room", "kitchen", "office", "bathroom"), "b": "neighbor",
                               "shot": _s(_c("medium"), [_p("$b", "middle", mood="happy"), _p("$a", "left", mood="shocked", looks="$b")], [{"who": "$b", "do": "peek out", "to": "hole"}], [{"kind": "hole", "spot": "wall", "size": 1.5}])},
    "mummy": {"seen": "$a is wound in $x from head to foot, only the eyes and mouth free", "places": (*ROOMS, "bathroom", "street"), "x": ("toilet paper", "bandages", "duct tape", "bubble wrap", "blankets"),
              "shot": _s(_c("medium"), [_p("$a", "middle", mood="dead inside")], [{"who": "$a", "do": "wrap", "what": "$x", "to": "$a"}])},
    "dragged by the feet": {"seen": "$b drags $a, flat on the back, away by the ankles", "places": (*ROOMS, "street"), "b": "brother",
                            "shot": _s(_c("wide"), [_p("$b", "left", mood="angry", looks="$a"), _p("$a", "middle", mood="scream")], [{"who": "$b", "do": "drag", "to": "$a", "ends": "by the ankles"}])},
    "crowd closes in": {"seen": "$a stands small in the middle while an angry crowd closes in from every side", "places": ("street", "bare living room"), "b": "boss",
                        "shot": _s(_c("top"), [_p("$a", "middle", does="duck down", mood="scared"), _p("$b", "left", does="walk", mood="angry", looks="$a"), _p("neighbor", "right", does="walk", mood="angry", looks="$a")], (), [{"kind": "crowd", "spot": "behind", "size": 3}])},
    "waiting line": {"seen": "a long line of people, one behind the other, all hopping with their knees together, with $a at the front", "places": ("living_room", "bare living room", "office", "street"),
                     "shot": _s(_c("wide", "middle"), [_p("$a", "left", does="pee dance", mood="scream")], (), [{"kind": "line", "spot": "middle", "size": 2}])},
    "like a trophy": {"seen": "$a lifts the $x over the head with both arms, proud as a champion", "places": (*ROOMS, "street"), "x": ("parcel",),
                      "shot": _s(_c("medium"), [_p("$a", "middle", mood="excited", holds="$x")], [{"who": "$a", "do": "pick up", "what": "$x"}])},
    "begging": {"seen": "$a lies on the floor, holds on to $b's leg with both arms and begs", "places": (*ROOMS, "street"), "b": "boss",
                "shot": _s(_c("wide"), [_p("$b", "left", does="hips", mood="angry", looks="$a"), _p("$a", "right", mood="sad", looks="$b")], [{"who": "$a", "do": "hold on to", "to": "$b", "ends": "ankle"}])},
    "money flies away": {"seen": "bill after bill flies out of $a's hands", "places": (*ROOMS, "street", "store"),
                         "shot": _s(_c("medium"), [_p("$a", "middle", mood="scream", holds="money")], [{"who": "$a", "do": "drop", "what": "money", "ends": "flies away"}])},
    "eats it": {"seen": "$a eats the $x bite by bite while $b stares in horror", "places": (*ROOMS, "street"), "b": "boss", "x": ("pizza slice", "cookie", "cake", "toast"),
                "shot": _s(_c("medium"), [_p("$a", "middle", mood="smug", holds="$x"), _p("$b", "right", mood="shocked", looks="$a")], [{"who": "$a", "do": "eat", "what": "$x"}])},
    "falls through the floor": {"seen": "a round piece of the floor breaks away and $a drops through it", "places": ("living_room", "office", "bare living room", "kitchen"),
                                "shot": _s(_c("wide"), [_p("$a", "middle", mood="shocked")], [{"who": None, "do": "fall through", "to": "floor"}])},
    "slapped": {"seen": "$b slaps $a across the face", "places": (*ROOMS, "street"), "b": "wife",
                "shot": _s(_c("medium"), [_p("$b", "left", mood="angry", looks="$a"), _p("$a", "right", mood="shocked", looks="$b")], [{"who": "$b", "do": "slap", "to": "$a"}])},
    "tower of boxes": {"seen": "a wall of boxes fills the room behind $a, up over the head", "places": ("kitchen", "living_room", "bare living room", "office", "street"),
                       "shot": _s(_c("wide"), [_p("$a", "middle", mood="disbelief")], (), [{"kind": "boxes", "spot": "back", "size": 3}])},
}


def _names():
    from builder import stage
    return stage._people()


def _called(who):
    return {"gus": "Gus", "wife": "the wife", "neighbor": "the old neighbor", "brother": "the brother-in-law"}.get(who, f"the {who}")


WRITTEN = re.compile(r"\b(?:page|sign|letter|note|tag|card|paper)(?: \w+)?(?:: | (?:says?|said|reads?|reading),? )[\"']?([\w' ]{2,}?)[\"']?[.!?,]?\s*$", re.I)


def fill(gag, place=None):
    """{"gag", "place", "joke", "shot"} for {"name", "a", "b", "x", "text", "place"}, or None when there is no such gag or it can't be put together from what is drawn here."""
    from builder import stage
    gag = {"name": gag} if isinstance(gag, str) else gag
    name = " ".join(str((gag or {}).get("name") or "").lower().split()) if isinstance(gag, dict) else ""
    g = GAGS.get(name)
    if not g:
        return None
    people, spots = _names(), stage.places()
    a = gag.get("a") if gag.get("a") in people else "gus"
    b = gag.get("b") if gag.get("b") in people and gag.get("b") != a else next((w for w in (g.get("b"), "brother", "wife") if w and w != a), None)
    kinds = g.get("x") or ()
    x = gag.get("x") if gag.get("x") in kinds else kinds[0] if kinds else None
    text = " ".join(str(gag.get("text") or "").upper().split())[:14]
    told = WRITTEN.search(str(gag.get("words") or ""))
    if g.get("text") and told and len(told.group(1).strip()) <= 14:      # what the words read out is what is on it
        text = told.group(1).strip().upper()
    if g.get("text") and not text:
        return None                                                 # an empty page tells nothing
    where = next((p for p in (place, gag.get("place"), *g["places"]) if p in g["places"] and p in spots), None)
    if not where:
        return None
    put = {"$a": a, "$b": b, "$x": x, "$text": text}

    def walk(v):
        if isinstance(v, dict):
            return {k: walk(w) for k, w in v.items() if w is not None}
        if isinstance(v, list):
            return [walk(w) for w in v]
        return put.get(v, v) if isinstance(v, str) else v
    shot = walk(copy.deepcopy(g["shot"]))
    shot["cast"] = [c for i, c in enumerate(shot["cast"]) if c["who"] not in [q["who"] for q in shot["cast"][:i]]]
    said = re.sub(r"\$(\w+)", lambda m: {"a": _called(a), "b": _called(b), "x": str(x), "text": text}[m.group(1)], g["seen"])
    return {"gag": name, "place": where, "joke": said[:1].upper() + said[1:], "shot": shot}


def _written(shot):
    """The words on the pages and signs of a shot."""
    for k in ("cast", "action", "things"):
        for r in (shot or {}).get(k) or []:
            if isinstance(r, dict) and r.get("text"):
                yield r["text"]


def whole(row):
    """A moment that names a gag, with the gag's picture in it: its own words stay, and the shot, the place and what is done come from here. Any other moment comes back as it is."""
    from builder import jokes
    got = None
    if isinstance(row, dict) and row.get("gag"):
        gag = row["gag"] if isinstance(row["gag"], dict) else {"name": row["gag"], **({"text": next((t for t in _written(row.get("shot"))), "")} if row.get("shot") else {})}
        got = fill({**gag, "words": row.get("words")}, row.get("place"))
    if not got:
        return {k: v for k, v in row.items() if k != "gag"} if isinstance(row, dict) else row
    out = {**{k: v for k, v in row.items() if k not in ("who", "do", "does", "what", "to", "with", "ends", "text", "holds", "missing", "also", "moods")}, **got,
           "joke": f"{got['joke']}. {row.get('joke') or ''}".strip()[:200]}
    t = jokes.composed({**out, "words": row.get("words") or ""})
    if not t or t.get("left"):
        return {k: v for k, v in row.items() if k != "gag"}
    act, one = next(iter(t.get("action") or []), None), next((c for c in t["cast"] if c["does"] != "stand"), t["cast"][0])
    return {**out, **({k: act[k] for k in ("who", "do", "what", "to", "with", "ends", "text") if act.get(k)} if act else {"who": one["who"], "does": one["does"], **({"holds": one["holds"]} if one["holds"] else {})}),
            "also": [c["who"] for c in t["cast"]], "moods": {c["who"]: c["mood"] for c in t["cast"]}}


def _tried(latest=30):
    """[(video id, gag, was it clear)] of the latest stories, the newest first."""
    from builder import db
    out = []
    for v in db.q("SELECT id, meta FROM videos WHERE meta LIKE '%\"gag\"%' OR meta LIKE '%\"missed\"%' ORDER BY id DESC LIMIT ?", latest):
        for j in ((db.loads(v["meta"], {}) or {}).get("drawable") or {}).get("jokes") or []:
            if not isinstance(j, dict) or j.get("state") in (None, "untested"):
                continue
            if j.get("missed") in GAGS and j["missed"] != j.get("gag"):      # wasn't understood, and something else took its place
                out.append((v["id"], j["missed"], False))
            if j.get("gag") in GAGS:
                out.append((v["id"], j["gag"], j["state"] != "open"))
    return out


def failing(rows):
    """Gags that were tried often enough and mostly weren't understood."""
    got = {}
    for _, name, clear in rows:
        got.setdefault(name, []).append(clear)
    return {n for n, r in got.items() if len(r) >= ENOUGH and sum(r) / len(r) < FAILS}


def on():
    from builder import options
    return bool(options.all().get("gags", 1))


def ready():
    """The gags that can be put together with what is drawn on this computer."""
    out = []
    for name, g in GAGS.items():
        if whole({"words": "x", "gag": {"name": name, "text": "SOLD"}}).get("gag"):
            out.append(name)
    return out


def menu():
    """The gags for whoever plans, writes or checks a story, or ""."""
    if not on():
        return ""
    try:
        rows = _tried()
        bad, last = failing(rows), sorted({v for v, *_ in rows}, reverse=True)[:RECENT]
        names = [n for n in ready() if n not in bad]
    except Exception as e:                                          # a help, like the report card
        print(f"(cartoon: no gags: {e})", flush=True)
        return ""
    if not names:
        return ""
    used = list(dict.fromkeys(n for v, n, _ in rows if v in last))

    def line(n):
        g = GAGS[n]
        some = "; ".join(t for t in (f"b is {g['b']} unless you say who" if g.get("b") else "", f"x: {', '.join(g['x'])}" if g.get("x") else "", "text: up to 14 letters" if g.get("text") else "") if t)
        return f"- {n}: {g['seen'].replace('$', '')}. Where: {', '.join(p for p in g['places'] if p in _places())}" + (f". {some}" if some else "")
    return ("\n\nPICTURES THAT WORK. Each of these was built and looked at beforehand, and people understand it with the sound off. Moments thought up freely fail about half the time, and a story whose big moments can't be seen is thrown away.\n"
            "So build the story on them: at least three out of every four of its big moments, the biggest one and the picture on which it ends among them, ARE one of these, with the story's own people, thing and words. Pick the ones that follow from the "
            "story's one problem, each at most once, and let the story decide why it happens; never name the list or squeeze one in that has no reason. a is gus unless you say who.\n" + "\n".join(line(n) for n in names)
            + (f"\nThe last stories used these, so take others: {', '.join(used)}." if used else ""))


def asked():
    """The line that tells whoever checks the pictures how to ask for one, or ""."""
    return ('A picture from PICTURES THAT WORK is asked for by its name: {"gag": {"name", "a", "b", "x", "text", "place"}} (a, b = people; leave out what it doesn\'t have). Its camera, people and action come along, so nothing else is needed.'
            if on() else "")


def _places():
    from builder import stage
    return stage.places()
