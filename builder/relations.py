"""How people and things belong together: who carries whom, what somebody wears, what they sit or stand on, what they stick out of, what they're trapped under.

The kit could draw everybody and everything, but only side by side: the big jokes of three cartoons in a row (a whole street on an old lady's shoulders, Gus wound in toilet
paper, the boss on a chair that screws itself up to the ceiling) came out as people standing next to each other. A relationship here is an action like any other (action.py):
the shot plan names it in one line, it's carried from shot to shot until it ends, and the drawing step hangs one on the other (carried(), wrap(), deck(), pit() in
blender_worker.py), so the two can't come apart.

facts()   what a thing can be used for: where one sits, stands, holds it, wears it; for the built-in things, for new recipes, and worked out for the ones learned before
VERBS     the relationships, for action.py
tidy()    only what can be shown, with the names put right
kept()    what still holds in the next shot
ACTS      the choreography
judge()   what the rehearsal measured: is one really on, in, under or against the other, both in the picture, nobody through the ceiling
No Claude calls."""
import math
import re

VERBS = {
    "get on": ("to", "climbs onto the shoulders of", ("jump", "climb", "hug")), "carry": ("to", "carries", ("carry", "carried", "hug", "pull")), "support": ("to", "holds up", ("hug", "carry")),
    "wrap": ("what to", "wraps", ("hug", "pull", "dance")), "rise": ("to", "is lifted up on", ("sit",)), "stand on": ("to", "stands on", ("climb", "jump")), "peek out": ("to", "sticks out of", ("wave", "sneak", "look around")),
    "hold on to": ("to", "hangs on to", ("crawl", "hug", "pull", "reach")), "haul up": ("what to", "heaves", ("shove", "carry", "climb")), "fall through": ("to", "falls through", ("fall", "jump"))}
WORDS = {"get on": 4, "carry": 3, "support": 3, "wrap": 4, "rise": 3, "stand on": 3, "peek out": 2, "hold on to": 3, "haul up": 4, "fall through": 3}
ALONE = ("fall through",)                                           # nobody has to do it
SAME = {"climb on": "get on", "ride on": "get on", "ride": "get on", "sit on shoulders": "get on", "jump on": "get on", "lift": "carry", "lift up": "carry", "hoist": "carry", "piggyback": "carry", "wrap in": "wrap", "wrap up": "wrap", "wind": "wrap",
        "roll up": "wrap", "climb onto": "stand on", "stick out of": "peek out", "peek": "peek out", "live in": "peek out", "be in": "peek out", "grab ankle": "hold on to", "cling to": "hold on to", "hold ankle": "hold on to", "hang on to": "hold on to",
        "carry up": "haul up", "push up": "haul up", "shove up": "haul up", "shove up ladder": "haul up", "hoist on shoulders": "carry", "shoulder lift": "carry", "climb person": "get on", "grab the ankle": "hold on to", "shoulder ride": "get on",
        "collapse": "fall through", "drop through": "fall through", "help walk": "support", "human tower": "get on", "shoulder carry": "carry"}
KEPT = ("get on", "carry", "support", "rise", "stand on", "peek out", "hold on to", "haul up")      # still so in the next shot
MATERIALS = {"toilet paper": ("#fbfaf4", "#ddd8ca"), "bandages": ("#f3e6cd", "#d9c7a4"), "duct tape": ("#b4bac6", "#959ca9"), "bubble wrap": ("#d3ecf7", "#b4d6e6"), "blankets": ("#d9776a", "#f0c9a0")}
DROPPED = re.compile(r"\b(?:drops?|dropped|dumps?|dumped|lets? go of|tosses|throws?) (?:you|him|her|them|gus)\b|\blets? (?:you|him|her|them|gus) (?:go|fall|drop)\b", re.I)
ALONG = re.compile(r"\bcarr(?:y|ies|ied|ying) (?:\w+ ){0,3}?(?:home|away|off|out|along|across|down the|up the|through|into|back|to the|over to)\b|\bwalks? (?:along|off|away|home)\b", re.I)      # the one who carries is on the way with them (cartoon 69, shot 30: "carries you home", and he stood still)
WOUND = re.compile(r"\b(?:mummy|mummies|cocoon|paper wrap|wrapped (?:in|like|up)|wound (?:in|up))\b", re.I)
SITS = re.compile(r"\b(?:chair|seat|sofa|couch|bench|throne|stool|swing|saddle|armchair|recliner|wheelchair|scooter|toilet)\b", re.I)
HATS, CAPES = re.compile(r"\b(?:hat|cap|helmet|crown|wig|mask|hood|headband|bonnet|lampshade|cone)\b", re.I), re.compile(r"\b(?:cape|robe|dress|apron|vest|armou?r|costume|suit|coat|jacket|gown|backpack|wings|sign board)\b", re.I)
TOPS = {"box wall": 1.75, "table": .39, "chair": .5, "stool": .55, "boxes": .9, "bed": .44, "couch": .5, "counter": .92, "toilet": .47, "parcel": .32, "printer": 1.0, "car": 1.05, "police car": 1.05, "fridge": 1.9, "bathtub": .6}
SIT_ON_TOP = {"counter": (0, -.2, .92), "printer": (0, 0, 1.0), "parcel": (0, 0, .32), "fridge": (0, -.1, 1.9), "car": (-.1, 0, 1.05), "police car": (-.1, 0, 1.05)}
TINY = {"tiny": .46, "small": .62, "normal": 1.0, "big": 1.22, "giant": 1.5}      # how big a person is drawn
CEILING = 3.0
SITTING = 1.27                                                      # from the seat to the top of the head of somebody of size 1
ARMS = ("wave", "cheer", "scream", "point", "raise", "panic", "laugh", "cry", "shrug", "facepalm", "hold", "call", "announce", "think", "eat", "type", "shake head", "nod", "look around", "gasp", "swat", "hug")      # gestures that go on up there

MENU = """
WHO IS ON, IN OR UNDER WHAT: people and things that belong together are an "action" too, never two of them side by side. They stay like that in every later shot of the place until something else is done:
- get on (who climbs up, to: person; ends "shoulders" (sits on them), "back" (piggyback) or "standing" (stands on their shoulders)). Three make a tower: a gets on b, then c gets on a
- carry (who carries, to: person; ends "over the shoulder", "in the arms", "on the back" or "on the shoulders") | support (who holds up, to: person who can hardly walk)
- wrap (what: toilet paper, bandages, duct tape, bubble wrap or blankets, to: person; "who" may be the same person). It's wound around their own body, eyes and mouth free, and stays on through the whole story until "tear off" (what: the same). Never put a mummy or a second person there
- sit also takes any learned thing with a seat | rise (who sits, to: chair or any thing with a seat; ends "a little", "high" or "ceiling": it screws itself up with them on it; at the ceiling they're jammed)
- stand on (who, to: table, chair, boxes, bed, couch, counter, car or a learned thing) | peek out (who, to: hole; give that person "size": "tiny" in cast when they live in the wall; ends "in" = they crawl in, only the legs are left; in the place basement they lie up there and look down through the hole in the ceiling)
- hold on to (who lies on the floor, to: person; ends "ankle"): they're dragged along wherever that person walks
- haul up (who pushes, what: couch or another big thing, to: ladder; only in the rooftop place): up the ladder from below; whoever else is in the cast sits on it
- hide (who, what: dog, cat, parcel or a learned thing of that size): up their own hoodie, and they have a big round belly from then on, until "drop" (what: the same). To stroke it: pat (to: that same thing). Who else pats or pokes it: pat or poke (to: the person)
- fall through (to: floor; "who" empty): a round piece of the floor breaks away and everybody in the shot goes down with it, chairs and all
"size" in cast = tiny, small, big or giant. "wears" in cast = something from this list or a learned thing that can be worn: they have it on already."""


# ------------------------------------------------------------------------------------------ what a thing can be used for
def _recipe(kind):
    from builder import stage
    return stage.learned("thing").get(kind)


def _plates(recipe):
    """The level surfaces of a recipe that are big enough for somebody and have room above them: [(top, x, y, width, depth, has a back)]."""
    from builder import artist
    rows, out = [], []
    for p in recipe.get("parts") or []:
        try:
            rows.append((p, artist._span(p)))
        except (KeyError, TypeError, ValueError):
            continue
    for p, (sx, sy, sz) in rows:
        tilt = max((abs(v) for v in (p.get("rot") or (0, 0, 0))[:2]), default=0)
        w, d = sx[1] - sx[0], sy[1] - sy[0]
        if p["shape"] not in ("box", "tube") or tilt > 8 or w < .34 or d < .3:
            continue
        x, y, top = (sx[0] + sx[1]) / 2, (sy[0] + sy[1]) / 2, sz[1]
        over = [q for q, (ax, ay, az) in rows if q is not p and az[1] > top + .1 and az[0] < top + .7 and ax[0] < x + .12 and ax[1] > x - .12 and ay[0] < y + .02 and ay[1] > y - d / 2 + .04]
        if over:
            continue
        back = any(az[1] > top + .3 and az[0] < top + .35 and ay[0] > y - .02 and ay[0] < y + d / 2 + .3 and ax[1] - ax[0] > .25 for q, (ax, ay, az) in rows if q is not p)
        out.append((round(top, 3), round(x, 3), round(y, 3), w, d, back))
    return out


def facts(kind):
    """{"size", "sit", "stand", "wear", "held", "grip", "supports", "around", "moves"} of any thing. What an older recipe doesn't say is worked out from its shapes."""
    r = _recipe(kind)
    size = action.size(kind)
    out = {"size": size[:3], "sit": action.SEAT.get(kind) or SIT_ON_TOP.get(kind), "stand": (0, 0, TOPS[kind]) if kind in TOPS else None, "wear": {"on": "head"} if kind in action.ON_HEAD else None, "held": False, "grip": None,
           "supports": kind in TOPS or kind in action.SEAT, "around": kind in ("hole", "window", "bathtub"), "moves": kind in action.VEHICLES}
    if not r:
        from builder import stage
        return dict(out, held=kind in stage.HOLDS)
    told, name = r.get("use") or {}, kind + " " + str(r.get("about") or "")
    plates = _plates(r)
    seat = told.get("sit") or next(((x, y - .04, z) for z, x, y, w, d, back in sorted(plates, key=lambda p: (-p[5], -p[0])) if (back or SITS.search(kind)) and w < 2.6), None) if told.get("sit") or SITS.search(name) else None
    top = r.get("stand") or told.get("stand") or next(((x, y, z) for z, x, y, w, d, back in sorted(plates, key=lambda p: -p[0]) if not back), None)
    wear = told.get("wear") or ({"on": "head"} if HATS.search(kind) else {"on": "body"} if CAPES.search(kind) else None)
    return dict(out, sit=tuple(seat) if seat else None, stand=tuple(top) if top else None, wear=wear, held=bool(r.get("held")), grip=r.get("grip"), supports=bool(seat or top), around=bool(told.get("around")), moves=bool(r.get("groups")))


def seat(kind):
    """Where one sits on it, from its own middle on the floor: (x, y, z), or None."""
    return facts(kind)["sit"] if kind and (kind in action.SEAT or kind in SIT_ON_TOP or _recipe(kind)) else None


def worn_on(kind):
    """"head", "body" or None: where one wears it."""
    if not kind:
        return None
    return "head" if kind in action.ON_HEAD else (facts(kind)["wear"] or {}).get("on") if _recipe(kind) else None


def fitted(kind):
    """How a learned thing sits on whoever wears it, from its own foot: {"z", "y", "big", "on"}; {} for the built-in ones, the drawing step knows those."""
    where, (w, d, h) = worn_on(kind) if _recipe(kind) else None, facts(kind)["size"] if _recipe(kind) else (1, 1, 1)
    if where == "head":
        if re.search(r"\b(?:pan|plate|tray|dish|platter|pot|skillet|casserole)\b", kind, re.I):      # stands on the head like on a stove: sunk in the hair nobody saw what is in it (cartoon 82, shots 20 to 23)
            return {"z": .475, "y": -.02, "big": round(max(.3, min(2.0, .66 / max(w, d, .05))), 3), "on": "head"}
        big = round(max(.3, min(2.0, .5 / max(w, d, .05))), 3)
        return {"z": round(.45 - min(.12, h * big * .3), 3), "y": .02, "big": big, "on": "head"}
    if where == "body":
        back = re.search(r"\b(?:cape|backpack|wings|bag)\b", kind, re.I)
        big = round(max(.2, min(2.0, (.8 if back else .56) / max(w, .05), (1.0 if back else .7) / max(h, .05))), 3)
        return {"z": round(.5 - h * big, 3), "y": round((.27 if back else -.27) + (d * big / 2 if back else -d * big / 2), 3), "big": big, "on": "body"}
    return {}


def material(name):
    """What somebody is wound in, by the name of the stuff, or None."""
    n = str(name or "").lower()
    if n in MATERIALS:
        return n
    r = _recipe(n) or {}
    if "tape" in n and not n.startswith("video"):
        return "duct tape"
    if "bandage" in n or "gauze" in n:
        return "bandages"
    if "bubble wrap" in n:
        return "bubble wrap"
    if "blanket" in n:
        return "blankets"
    if "toilet paper" in n or "toilet roll" in n or WOUND.search(n + " " + str(r.get("about") or "")):
        return "toilet paper"
    return None


def costume(name):
    """The material when this thing is really a person who is wound in something: one is never put beside the one it's about."""
    n, r = str(name or "").lower(), _recipe(str(name or "").lower()) or {}
    return material(n) if WOUND.search(n) or n not in MATERIALS and WOUND.search(str(r.get("about") or "")) else None


def same_kind(a, b):
    """A chair and a screw chair are the same chair in a story: never both in one picture."""
    return a != b and (a.split()[-1] == b.split()[-1]) and SITS.search(a.split()[-1]) is not None


# ------------------------------------------------------------------------------------------ what the plan may ask for
def said(r):
    """The row with the usual name for what it does."""
    if not isinstance(r, dict) or not isinstance(r.get("do"), str):
        return r
    do = " ".join(r["do"].lower().split())
    do = SAME.get(do, do)
    if do == "wear":
        do = "wrap" if material(r.get("what") or r.get("to")) else "put"
        r = dict(r, what=r.get("what") or r.get("to"), to=r.get("who"))
    from builder import moves, stage
    if str(r.get("to") or "").lower() in stage._people() and not moves.verb(do):
        do = {"hold": "shake hands with", "hold hands": "shake hands with", "hold hand": "shake hands with", "grab hand": "shake hands with", "pull": "drag", "yank": "drag", "tug": "drag"}.get(do, do)
    if do == "sit" and re.search(r"shoulder|back", str(r.get("ends") or "") + str(r.get("to") or "")) and str(r.get("to") or "") not in action.SEAT:
        do = "get on"
    return dict(r, do=do) if do != r["do"] else r


def _how(do, ends):
    e = str(ends or "").lower()
    if do == "get on":
        return "stand" if "stand" in e else "back" if re.search(r"back|piggy", e) else "shoulders"
    # with nothing said it's piggyback: thrown over the shoulder the carried one lay flat across the carrier's head and hid it (tryout sheet, 2026-12-30)
    return "shoulders" if "shoulders" in e else "over" if re.search(r"\bover\b|shoulder|sack|slung", e) else "arms" if re.search(r"arm|bride|baby|cradl", e) else "back"


def pair(a):
    """(who is carried, who carries, how) of an action, or None."""
    if a["do"] == "get on":
        return a["who"], a["to"], _how("get on", a["ends"])
    if a["do"] == "carry":
        return a["to"], a["who"], _how("carry", a["ends"])
    return None


def inside(place):
    from builder import stage
    return place not in ("street", "rooftop", "town", "space") and (place in stage.PLACES or bool((stage.learned("place").get(place) or {}).get("inside")))


def tidy(do, who, what, to, ends, people, place, out):
    """(do, who, what, to, ends) when it can be shown, else None."""
    ends = str(ends or "").lower()
    if do in ("get on", "carry", "support", "hold on to"):
        if do == "carry" and to not in people:                      # a thing: that's picking it up, or pushing it
            return ("pick up", who, to, None, ends) if to and action.can(to) and to not in action.WALLED and action.size(to)[2] < 1.0 else None
        if who not in people or to not in people or who == to:
            return None
        rows = [pair(a) for a in out if pair(a)]
        if do in ("get on", "carry"):
            top, under = (who, to) if do == "get on" else (to, who)
            if any(r[0] == top or r[0] == under and r[1] == top for r in rows):
                return None                                         # up there already, or the other way round
            return do, who, None, to, _how(do, ends)
        return do, who, None, to, "ankle" if do == "hold on to" else ends
    if do == "wrap":
        stuff = material(what) or material(ends)
        whom = to if to in people else who
        return (do, who or whom, stuff, whom, ends) if stuff and whom in people else None
    if do == "rise":
        if not seat(to) or who not in people:
            return None
        return do, who, None, to, "ceiling" if re.search(r"ceil|top|jam|stuck|roof", ends) else "a little" if re.search(r"little|bit|inch|lap|slow", ends) else "high"
    if do == "stand on":
        return (do, who, None, to, ends) if who in people and to not in action.WALLED and to not in people and (to in TOPS or _recipe(to) and facts(to)["stand"]) else None
    if do == "peek out":
        to = "hole" if to in ("wall", "hole", "wall hole", "hole in wall", None, "") else to
        if to == "window":
            return "lean out", who, None, "window", ends
        return (do, who, None, "hole", "in" if re.search(r"\bin\b|into|leg|crawl", ends) else "out") if to == "hole" and who in people and place != "rooftop" else None
    if do == "haul up":
        if place != "rooftop":
            return ("push", who, None, what, ends) if what and action.can(what) else None
        return (do, who, what, "ladder", ends) if who in people and what and action.can(what) and what not in action.WALLED and action.size(what)[2] > .3 else None
    if do == "fall through":
        return (do, None, None, "floor", ends) if inside(place) else None
    return None


# ------------------------------------------------------------------------------------------ what the words ask for
OBVIOUS = [(re.compile(p, re.I), do) for p, do in (
    (r"\b(?:on(?:to)?|up on|over) (?:the |your |his |her |my )?(?:\w+ |\w+'s ){0,3}shoulders\b(?! (?:hurt|slump|sag|shrug))", "get on"), (r"\bpiggy ?back\b", "get on"),
    (r"\b(?:wrapped|wound|rolled up|wraps?|winds?)\b(?: \w+){0,5} (?:in|with|like) (?:a |an |the |all the )?(?:\w+ ){0,2}(?:toilet paper|paper|bandages?|tape|bubble wrap|blankets?|mummy)\b|\btoilet paper mummy\b", "wrap"),
    (r"\b(?:screw(?:s|ing|ed)?|cranks?|lifts?|ris(?:es|ing)|rose|jammed|stuck|pressed|squashed)\b(?: \w+){0,6} (?:higher|ceiling)\b", "rise"),
    (r"\b(?:grab(?:s|bed|bing)?|hold(?:s|ing)?|cling(?:s|ing)?|hang(?:s|ing)?|still)\b(?: \w+){0,3} (?:on(?:to)? )?(?:your|his|her|my|gus's) (?:\w+ )?(?:ankles?|leg)\b", "hold on to"),
    (r"\b(?:shov|push|haul|heav|drag|carr|pull)\w*(?: \w+){0,5} up (?:the|a|your) ladder\b", "haul up"),
    (r"\b(?:the|whole|entire) (?:\w+ )?floor (?:\w+ ){0,2}(?:collapses?|gives? (?:way|out)|caves? in|drops?|falls?|breaks?|goes|disappears?|opens? up)\b|\b(?:falls?|fell|crash(?:es|ed)?|drops?|plummets?|goes) (?:straight |right )?through the (?:\w+ )?floor\b", "fall through"),
    (r"\b(?:living|lives?|lived|sits?|sitting|sticks?|peeks?|leans?|waves?|crawls?)(?: \w+){0,3} (?:in|out of|inside|from|into|through) (?:the|a|your|my|that) (?:\w+ )?(?:hole|wall)\b(?! (?:street|clock))", "peek out"))]
DOWN = re.compile(r"\b(?:gets?|climbs?|jumps?|falls?|slides?|comes?|lets? (?:you|him|her|them)|puts? (?:you|him|her|them)) (?:down|off)\b|\blets? go\b|\bback on the (?:floor|ground)\b", re.I)


def guessed(do, say, who, cast, things, named):
    """The forgotten relationship, when only one reading is left."""
    m = next(rx for rx, d in OBVIOUS if d == do).search(say)
    if not m:
        return None
    other = lambda w: next((c for c in cast if c != w), None)      # noqa: E731
    if do == "get on":
        if len(cast) < 2:
            return None
        by = action._whom(m.group(0), cast)                          # "on her shoulders": hers
        by = by if by and re.search(r"\b(?:your|her|his|my|\w+'s)\b", m.group(0), re.I) else "neighbor" if "neighbor" in cast else other(who)
        if re.search(r"\byour\b", m.group(0), re.I) and "gus" in cast:
            by = "gus"
        up = who if who != by else other(by)
        return {"who": up, "do": do, "to": by, "ends": "back" if "piggy" in m.group(0).lower() else "standing" if re.search(r"\bstand", say, re.I) else "shoulders"}
    if do == "wrap":
        whom = "gus" if "gus" in cast and re.search(r"\b(?:you|your|yourself)\b|\bmummy\b", say, re.I) else who
        return {"who": whom, "do": do, "what": material(m.group(0)) or "toilet paper", "to": whom}
    if do == "rise":
        chair = next((k for k in things if seat(k)), None) or "chair"
        by = who if len(cast) == 1 or who != "gus" else other(who) if "boss" not in cast else "boss"
        return {"who": by, "do": do, "to": chair, "ends": "ceiling" if "ceiling" in m.group(0).lower() else "a little"}
    if do == "hold on to":
        to = "gus" if "gus" in cast and re.search(r"\byour\b", m.group(0), re.I) else action._whom(m.group(0), cast)
        by = who if who != to else other(to)
        return {"who": by, "do": do, "to": to, "ends": "ankle"} if to and by and by != to else None
    if do == "haul up":
        what = next((k for k in (*things, "couch") if action.can(k) and k != "ladder" and action.size(k)[2] > .3), "couch")
        return {"who": "gus" if "gus" in cast else who, "do": do, "what": what, "to": "ladder"}
    if do == "peek out":
        by = next((c for c in cast if c != "gus"), who) if "gus" in cast and not re.search(r"\byou\b", say, re.I) else who
        return {"who": by, "do": do, "to": "hole", "ends": "in" if re.search(r"crawl|into", m.group(0), re.I) else "out"} if "hole" in things or re.search(r"\bhole\b", say, re.I) else None
    return {"do": do, "to": "floor"}


# ------------------------------------------------------------------------------------------ from shot to shot
def dressed(x, wears, touched=()):
    """Everybody in the shot with what they're wound in, as it was left: wears = {who: material}, changed by this shot's plan. A thing that is really a wrapped-up person
    becomes what somebody wears."""
    cast, things = [dict(c) for c in x["cast"]], []
    for t in x["things"]:
        stuff = costume(t["kind"])
        if not stuff:
            things.append(t)
            continue
        if not wears or stuff not in wears.values():                # who is it? whoever the words are about, else Gus
            who = action._whom(x.get("say") or "", [c["who"] for c in cast] or ["gus"]) or "gus"
            wears[who] = stuff
        who = next(w for w, s in wears.items() if s == stuff)
        if who not in [c["who"] for c in cast] and len(cast) < 3:
            c = action._person(who, t["spot"] if t["spot"] in ("left", "right", "middle", "front", "back") else "middle")
            cast.append(dict(c, mood="shocked"))
    acts, on = [], dict(wears)
    for a in x.get("action") or []:                                  # "shakes the mummy" shakes whoever is in it
        for k in ("to", "what"):
            stuff = costume(a.get(k)) if a.get(k) else None
            if stuff and stuff in wears.values() and a["do"] not in ("wrap", "tear off"):
                a = dict(a, **{k: next(w for w, s in wears.items() if s == stuff)})
        if a.get("who") and a.get("who") == a.get("to") and a["do"] in ("tear off", "pull", "lift", "pick up") and a.get("what") and not material(a["what"]) and not material(costume(a["what"])):
            a = dict(a, do="tear off", to=None)                     # the hat off his own head
        if a.get("who") and a.get("who") == a.get("to") and a["do"] not in ("wrap", *perform.ON_ONESELF) or a["do"] not in VERBS and a.get("what") in wears:
            continue                                                # nobody does it to themselves, and a person isn't a thing to drop
        acts.append(dict(a))
    for a in acts:                                                  # pulled off somebody nobody saw putting it on: they have it on when the shot begins (the blanket in story 31)
        stuff = material(a.get("what")) if a["do"] == "tear off" else None
        if stuff and stuff not in wears.values():
            whose = [c["who"] for c in cast if c["who"] != a.get("who")]
            if whose:
                wears["gus" if "gus" in whose else whose[0]] = stuff
    for c in cast:
        stuff = material(c.get("wears"))
        if stuff:
            wears[c["who"]] = stuff
        if c["who"] in wears and any(material(k) == wears[c["who"]] or k == "clothes" for k in x.get("gone") or []):
            wears.pop(c["who"])
        c["dressed"] = wears.get(c["who"])
        if c["dressed"] and c["holds"] and material(c["holds"]) == c["dressed"] and not any(a["do"] == "wrap" for a in acts):
            c["holds"] = None                                       # it's around them, not in the hand
    acts = [a for a in acts if not (a["do"] == "wrap" and on.get(a["to"]) == a["what"] and wears.get(a["to"]) == a["what"])]      # wound up already: it didn't start from nothing once more (cartoon 53, shot 19)
    for a in acts:
        if a["do"] == "wrap" and not a.get("only"):
            wears[a["to"]] = a["what"]
        elif a["do"] == "tear off" and material(a.get("what")):
            off = [w for w, s in wears.items() if s == material(a["what"])]
            mine = [w for w in off if w in (a.get("to"), a.get("who"))] or [w for w in off if w in [c["who"] for c in cast]]
            a["off"] = mine[0] if mine else None
            wears.pop(a["off"], None)
    if any(a["do"] == "fall through" for a in acts):                 # the floor itself breaks, no drawing of a piece of it
        from builder import diagnose
        things = [t for t in things if not diagnose.FLOOR.search(t["kind"])]
    acts = [a for a in acts if not (a["do"] == "tear off" and material(a.get("what")) and not a.get("off"))]      # nobody has it on
    return dict(x, cast=cast, things=things, **({"action": acts} if acts or "action" in x else {}))


def bulge(kind):
    """How big a belly somebody has with this up their hoodie: its radius, 0 when it lies flat."""
    if not kind or not action.can(kind):
        return 0
    a, b, c = sorted(action.size(kind)[:3])
    if a < .14:                                                     # a remote or a hammer makes a small lump, so nobody forgets it's in there; a sheet, a pan or money lies flat
        return .12 if b <= .09 and c >= .15 or a >= .08 else 0
    return round(max(.2, min(.32, b * .56)), 3)


ALIVE = re.compile(r"\b(?:dog|cat|duck|pupp(?:y|ies)|kitten|baby|rabbit|hamster|chicken|pig|bird)s?\b", re.I)


def tucked(acts, cast, world):
    """What is up somebody's hoodie can't be reached by itself: who has it there strokes the belly, anybody else means the person. Nobody holds it in the hand meanwhile."""
    by = {k: w["hidden"] for k, w in world.items() if w.get("hidden")}
    if not by:
        return acts
    out = []
    for a in acts:
        k = a.get("to") if a.get("to") in by else a.get("what") if a["do"] == "hide" and a.get("what") in by else None
        if k and by[k] == a.get("who"):
            a = dict(a, do="hide", what=k, to=None, stroke=True)
        elif k:
            from builder import moves
            if a["do"] not in ("hit", "kick", "push", "drag", "throw", "pour", "land on", "kiss", "support") and not (moves.get(a["do"]) and moves.fits(a["do"], True)):
                continue                                            # nobody explodes or closes a person
            a = dict(a, to=by[k])
        out.append(a)
    for c in cast:
        if by.get(c["holds"]) and not any(c["holds"] in (a.get("what"), a.get("to")) for a in out):
            c["holds"] = None
    return out


ON_TOP = re.compile(r"\b(?:on top|onto|on to|up on)\b", re.I)
STACKS = re.compile(r"\b(?:stack|pil)(?:s|es|ed|ing|e)?\b (?:\w+ ){0,5}(?:up|on|to|high|higher|another|one more|box\w*)\b", re.I)


def on_top(acts, x):
    """Something big is picked up and the words say it goes on top: it's put on the other big thing there, not held over the head (story 68: the couch heaved on top of the wall of boxes)."""
    said = " ".join(str(x.get(k) or "") for k in ("say", "deed", "shows"))
    if STACKS.search(said):                                         # "you stack them to the ceiling": he picked a box up and held it beside the pile (story 84)
        pile = next((t["kind"] for t in x.get("things") or [] if t["kind"] in ("box wall", "boxes")), None)
        i = next((i for i, a in enumerate(acts) if a["do"] in ("lift", "pick up", "raise") and "parcel" in (a.get("what"), a.get("to")) and a.get("who")), None)
        if pile and i is not None and not any(b["do"] == "put" for b in acts):
            acts[i] = dict(acts[i], do="put", what="parcel", to=pile)
            return acts
    if not ON_TOP.search(said):
        return acts
    for i, a in enumerate(acts):
        under = [t["kind"] for t in x.get("things") or [] if t["kind"] in TOPS and t["kind"] != a.get("what")]
        if a["do"] == "pick up" and a.get("who") and a.get("what") in TOPS and len(under) == 1 and not any(b["do"] == "put" for b in acts):
            acts[i] = dict(a, do="put", to=under[0])
    return acts


def off_the_head(acts, world, cast):
    """Whoever eats what somebody else has on the head takes it off that head first, in front of us (story 68: she went behind the couch he lay under, and the cake came from nowhere)."""
    out, people = [], {c["who"] for c in cast}
    for a in acts:
        w = world.get(a.get("what")) or {}
        if a["do"] == "eat" and a.get("who") and not a.get("to") and w.get("on") in people - {a["who"]} and w.get("spot") == "head" and not any(b.get("what") == a["what"] for b in out):
            out.append(dict(a, do="tear off", to=None, ends="", word=""))
        out.append(a)
    return out


TV = re.compile(r"(?:^| )(?:tv|television)$", re.I)


MANY = ("boxes", "pizza boxes")                                     # a bigger size of it is more of them
SLICE = re.compile(r"\b(?:slices?|piece of pizza|last piece)\b", re.I)
WHOLE_PIZZA = re.compile(r"\b(?:whole|entire|new|fresh|another|giant|huge) pizza\b", re.I)


def sliced(scenes):
    """"The last slice" is a slice, in every shot from then on: it was a whole pizza, and in the mouth the brown back of a disc, or a cookie because that's what "eats" holds (cartoon 48)."""
    out, cut = [], False
    for s in scenes:
        shots = []
        for x in s["shots"]:
            words = " ".join(str(x.get(k) or "") for k in ("say", "shows", "touch"))
            cut = bool(SLICE.search(words)) or cut and not WHOLE_PIZZA.search(words)
            acts = x.get("action") or []
            if not cut or not re.search(r"pizza|slice", words + " ".join(f"{a.get('what')} {a.get('to')}" for a in acts) + " ".join(f"{c['holds']}" for c in x["cast"]), re.I):
                shots.append(x)
                continue
            new = lambda k: "pizza slice" if k == "pizza" else k      # noqa: E731
            bites = any(a.get("do") == "eat" and a.get("what") == "pizza" for a in acts)
            eats = lambda c: "eat" in (c["does"], (c.get("next") or {}).get("does"))      # noqa: E731
            cast = [dict(c, holds="pizza slice" if c["holds"] == "pizza" or c["holds"] == "cookie" and eats(c) and "cookie" not in words.lower() else c["holds"]) for c in x["cast"]]
            if sum(c["holds"] == "pizza slice" for c in cast) > 1:      # there is one last slice: whoever does something with it has it
                doer = next((a["who"] for a in acts if "pizza" in (a.get("what"), a.get("to")) and a.get("do") not in ("pick up", "poke")), None) or next(c["who"] for c in cast if c["holds"] == "pizza slice" and not eats(c) or c is cast[-1])
                cast = [dict(c, holds=None if c["holds"] == "pizza slice" and c["who"] != doer else c["holds"], does="stand" if eats(c) and c["who"] != doer else c["does"]) for c in cast]
            things = [dict(t, kind=new(t["kind"])) for t in x["things"] if not (t["kind"] == "pizza" and (bites or t["spot"] == "in front of face"))]
            shots.append(dict(x, cast=cast, things=things, **({"action": [dict(a, what=new(a.get("what")), to=new(a.get("to"))) for a in acts]} if acts else {})))
        out.append(dict(s, shots=shots))
    return out


def one_tv(scenes):
    """One television in the story: a "cake tv", a "sold tv" and a plain one are the same set with something else on it, never two side by side (cartoon 47). Every shot
    that has it gets x["tv"], the one it is now: what the plan names, else what the words or the picture's description speak of, else what was on last."""
    kinds = lambda x: [n for n in [t["kind"] for t in x["things"]] + [a.get(k) for a in x.get("action") or [] for k in ("to", "what")] if n and TV.search(n)]      # noqa: E731
    special = list(dict.fromkeys(n for s in scenes for x in s["shots"] for n in kinds(x) if " " in n))
    if not special:
        return scenes
    about = lambda text: max(((m.end(), n) for n in special for m in re.finditer(r"\b" + re.escape(TV.sub("", n)) + r"\b", text or "", re.I)), default=(0, None))[1]      # noqa: E731  the one spoken of last
    out, on = [], special[0]
    for s in scenes:
        shots = []
        for x in s["shots"]:
            mine = kinds(x)
            if not mine:
                shots.append(dict(x, tv=on))
                continue
            on = next((n for n in mine if " " in n), None) or about(x.get("say")) or about(x.get("shows")) or on
            things, seen = [], False
            for t in x["things"]:
                if TV.search(t["kind"]):
                    if seen:
                        continue
                    t, seen = dict(t, kind=on), True
                things.append(t)
            acts = [{**a, **{k: on for k in ("to", "what") if a.get(k) and TV.search(a[k])}} for a in x.get("action") or []]
            shots.append(dict(x, things=things, tv=on, **({"action": acts} if x.get("action") else {})))
        out.append(dict(s, shots=shots))
    return out


def now_on(known, on, name=lambda k: k, renamed=None):
    """The television in `known` ({key: ...}) with something else on it: every other set there becomes `on`."""
    if not on:
        return
    old = [k for k in known if TV.search(name(k)) and name(k) != on]
    for k in old:
        w, key = known.pop(k), (renamed(k) if renamed else on)
        if not any(name(q) == on for q in known):
            known[key] = dict(w, kind=on)


FREED = re.compile(r"\b(?:out of|free|escapes?|climbs?|crawls? out|digs?|get up|stand up|(?:push|shove|throw|kick)\w*(?: \w+){0,3} off)\b", re.I)      # somebody gets out from under it


def stays(p, x):
    """Whether somebody goes on sitting or lying there in this shot: the plan says so again."""
    return p["do"] in ("sit", "lie") and (any(a["who"] == p["who"] and a["do"] == p["do"] and a["to"] == p["to"] for a in x.get("action") or [])
                                          or any(c["who"] == p["who"] and c["does"] in ("sit", "sleep") for c in x["cast"]) and any(t["kind"] == p["to"] for t in x["things"])
                                          or any(c["who"] == p["who"] and c["does"] not in ("walk", "run", "sneak", "jump", "stand up") for c in x["cast"]) and bool(re.search(rf"\b(?:bottom|sits?|sitting|seated|from|lies|lying) (?:\w+ ){{0,2}}(?:on |in )?(?:the|his|her|their) {re.escape(str(p['to']))}\b", f"{x.get('deed') or ''} {x.get('touch') or ''}", re.I)))


def whole_again(x, world):
    """A cake that fell and is then worn, held or thrown is a cake again, not its crumbs: they come back for the joke (cartoon 47, shot 12)."""
    used = {a.get("what") for a in x.get("action") or [] if a["do"] in ("put", "throw", "give", "offer", "pick up", "land on", "smash", "hold")} | {c["holds"] for c in x["cast"]}
    if "cake" in used and world.get("cake", {}).get("state") == "broken":
        world["cake"]["state"] = "whole"


def one_box(x, world):
    """The box he opens is the box Gus carried all along: with an "empty box" in one hand and the closed one in the other nobody got the joke (story 49). The one of this shot stays,
    the other look of it is gone. Two boxes are two when the words say so."""
    boxes = lambda k: k == "parcel" or re.search(r"\b(?:box|parcel|package)$", k or "") and _recipe(k) and _recipe(k).get("held")      # noqa: E731
    words = " ".join(str(x.get(k) or "") for k in ("say", "joke"))
    acts = x.get("action") or []
    used = [n for a in acts for n in (a.get("what"), a.get("to")) if boxes(n)]
    held = [c["holds"] for c in x["cast"] if boxes(c["holds"])]
    known = [k for k in world if boxes(k)]
    if len({*used, *held, *known}) < 2 or re.search(r"\b(?:boxes|parcels|packages|(?:another|other|second|two|new|next) (?:\w+ )?(?:box|parcel|package))\b", words, re.I):
        return x
    one = (used or [k for k in held if k not in world] or held or [None])[0]
    if not one:
        return x
    for k in known:
        if k != one:
            world.pop(k)
    return dict(x, cast=[dict(c, holds=None) if boxes(c["holds"]) and c["holds"] != one else c for c in x["cast"]], things=[t for t in x["things"] if not boxes(t["kind"]) or t["kind"] == one])


SIZED = re.compile(r"\b(?:tiny|small|smaller|little|shr[iau]nk\w*|big|bigger|huge|giant|gigantic|enormous|gr[oe]w\w*|grown)\b", re.I)


def one_height(scenes):
    """The same scenes, where nobody is a dwarf or a giant for one shot only: the plan made the boss small to have the bucket above his head, and Gus small in a big chair (cartoon 71, shots 7, 17
    and 25). A size stays when they have it in most of their shots, or when the words of the shot are about it. Whoever lives in the wall stays tiny."""
    seen, sized = {}, {}
    for s in scenes:
        for x in s["shots"]:
            for c in x["cast"]:
                seen[c["who"]] = seen.get(c["who"], 0) + 1
                if TINY.get(c.get("size"), 1) != 1:
                    sized[c["who"]] = sized.get(c["who"], 0) + 1
    odd = {w for w, n in sized.items() if n * 2 < seen[w]}
    if not odd:
        return scenes
    keep = lambda x, c: c["who"] not in odd or c.get("size") == "tiny" or not c.get("size") or SIZED.search(x.get("say") or "")      # noqa: E731
    return [dict(s, shots=[x if all(keep(x, c) for c in x["cast"]) else dict(x, cast=[c if keep(x, c) else dict(c, size="") for c in x["cast"]]) for x in s["shots"]]) for s in scenes]


def one_of_each(x, before=None):
    """One chair is one chair: when the action or an earlier shot uses the screw chair, a plain chair in the same shot is that one. before = {thing: ...} known in this place."""
    kinds = [t["kind"] for t in x["things"]] + [n for a in x.get("action") or [] for n in (a.get("to"), a.get("what")) if n and n not in ("floor",)] + list(before or {})
    swap = {}
    for a in dict.fromkeys(kinds):
        for b in dict.fromkeys(kinds):
            if same_kind(a, b) and seat(a) and seat(b) and len(b) > len(a):
                swap[a] = b                                         # the more special one is meant
    if not swap:
        return x
    things, have = [], set()
    for t in x["things"]:
        kind = swap.get(t["kind"], t["kind"])
        if kind in have:
            continue
        have.add(kind)
        things.append(dict(t, kind=kind))
    return dict(x, things=things, **({"action": [{**a, **{k: swap.get(a.get(k), a.get(k)) for k in ("to", "what")}} for a in x["action"]]} if x.get("action") else {}))


def kept(pose, x, here, place, acts):
    """The relationships that still hold in this shot, as actions that are kept; those that ended leave `pose`. Whoever is needed for one is brought into the picture."""
    from builder import lasting
    from builder import hauling, labels, stays
    again = hauling.goes_on(pose, x, place, acts) | labels.up_already(acts, pose, x)                       # planned once more: still so, whatever they do with head and arms (he shook his head and stood beside whoever carried him, cartoon 72, shot 22)
    out, cast = [], x["cast"]
    busy = {n for a in acts for n in (a.get("who"), a.get("to")) if n in here}
    for key, p in list(pose.items()):
        if p["do"] not in KEPT:
            continue
        r = pair(p)
        mine, other = (r[0], r[1]) if r else (p["who"], p["to"] if p["do"] in ("hold on to", "support") else None)
        c = here.get(mine)
        ends = any(mine == a.get("who") and a["do"] in (*KEPT, "sit", "lie", "get stuck", "lean out", "pile on") and a["do"] != "rise" or mine == a.get("to") and a["do"] in ("lay", "push", "land on", "drag", "carry", "pile on", "run over", "wrap" if p["do"] == "peek out" else "land on") for a in acts)
        falls = c and {c["does"], (c.get("next") or {}).get("does")} & {"fall", "trip", "stand up", "fly", "climb", "sleep"} and p["do"] != "hold on to"
        off = DOWN.search(x.get("say") or "") and not labels.not_down(x) and (c or r and r[1] in here)
        if p["do"] == "rise" and any(a["do"] == "rise" and a["who"] == mine for a in acts):
            continue                                                # goes on from there: _after changes it
        if ends or falls or off or p.get("place") != place or r and DROPPED.search(x.get("say") or "") or mine not in again and lasting.ride_over(p, x, mine, other, acts) or stays.lets_go(p, x, mine):
            pose.pop(key)
            if r and p.get("place") == place:                       # put down or dropped, and the plan still wrote "carry" and "carried": he hung level in mid-air beside her (cartoon 64, shot 37)
                for who, now in ((mine, "fall" if DROPPED.search(x.get("say") or "") else "stand"), (other, "stand")):
                    for q in [q for q in (here.get(who), *cast) if q and q["who"] == who and q["does"] in ("carry", "carried")]:
                        q.update(does=now, next=None)
            continue
        if any(a["do"] == "land on" and a.get("what") == p.get("to") for a in acts):
            pose.pop(key)                                           # his chair falls down with him
            continue
        by = r[1] if r else p["to"] if p["do"] == "hold on to" and len(cast) < 2 and not acts else None      # whoever carries or drags them along brings them into the picture, a third one would only fill it
        if not c and not (by in here and x["camera"]["shot"] not in ("face", "thing", "close")):
            continue                                                # neither of the two is in this shot
        for who in (mine, other):
            if who and who not in here:
                if len(cast) > 2:
                    gone = next((i for i in range(len(cast) - 1, -1, -1) if cast[i]["who"] not in busy | {mine, other}), None)
                    if gone is None:
                        break
                    here.pop(cast.pop(gone)["who"])
                q = dict(action._person(who, "middle"), mood="shocked" if who == mine else "frustrated")
                cast.append(q)
                here[who] = q
        else:
            leaves = p["do"] == "peek out" and lasting.BACK_IN.search(f"{x.get('shows') or ''} {x.get('deed') or ''}")
            out.append(dict(p, kept=True, **({"leaves": True} if leaves else {})))
            if leaves:                                              # from the next shot on nobody is in it
                pose.pop(key)
    return out


def base(acts, pose, x, here, place):
    """"With the whole street on her shoulders", and somebody only climbs onto Gus: then Gus is on hers, or the one the joke is about stands beside it."""
    m = OBVIOUS[0][0].search(x.get("say") or "")
    by = action._whom(m.group(0), list(here)) if m and re.search(r"\b(?:her|his|\w+'s)\b", m.group(0), re.I) else None
    for a in acts if by else ():
        r = pair(a)
        if r and not a.get("kept") and by not in r[:2] and r[1] in here and r[1] not in pose:
            pose[r[1]] = {"who": r[1], "do": "get on", "to": by, "ends": "shoulders", "what": None, "with": None, "text": "", "word": None, "place": place}
            return


def after(a, pose, place, x):
    """What an action leaves behind in `pose`."""
    do = a["do"]
    if do == "fall through":
        pose.clear()
    if do not in KEPT:
        return
    r = pair(a)
    row = {k: a.get(k) for k in ("who", "do", "to", "ends", "what", "with", "text", "word")}
    if do == "rise":
        old = pose.get(a["who"])
        low = old.get("level", .5) if old and old["do"] == "rise" else .5
        a["from_level"] = low
        row["level"] = a["level"] = 9 if a["ends"] == "ceiling" else round(low + (.3 if a["ends"] == "a little" else .75), 2)
    if do == "peek out":
        from builder import lasting
        a["above"] = row["above"] = bool(lasting.ABOVE.search(x.get("shows") or "")) and a["who"] != "gus"      # they look down at him from up there (cartoon 56, shot 26)
    if do == "haul up":
        a["riders"] = row["riders"] = [c["who"] for c in x["cast"] if c["who"] not in (a["who"],) and c["does"] == "sit"][:1] or [c["who"] for c in x["cast"] if c["who"] != a["who"]][:1]
    pose[r[0] if r else a["who"]] = dict(row, place=place)


# ------------------------------------------------------------------------------------------ the choreography
RISE = {"shoulders": .69, "stand": 1.1, "back": .24, "over": .66, "arms": .3}       # how high the hips are on the other's back, as in blender_worker.RIDES


def ground(S, who):
    """How high somebody's feet would be: on the floor, on a table, or on somebody's shoulders."""
    if who in S.rides:
        by, how = S.rides[who]
        return ground(S, by) + S.h(by) * (.72 + RISE[how]) - .62 * S.h(who)
    return S.floor.get(who, 0.0)


def top(S, who):
    how = S.rides.get(who, (None, None))[1]
    return ground(S, who) + (1.8 if how not in ("over", "arms") else 1.0) * S.h(who)


def _still(S, who, *arms):
    """Their beats, with a gesture of the arms that goes on."""
    b, c = S.beats(who), S.cast[who]
    if c.get("was") in ARMS:
        c["does"] = c["was"]
    return b


def _rel(S, t, a, b, test, most=.1, **k):
    """Something for the rehearsal to measure: a (person) and b (person, thing or place) really belong together."""
    S.contacts.append({"t": round(max(.03, min(S.n - .05, t)), 3), "who": a, "with": "seat", "what": b, "at": None, "own": True, "rel": test, "most": most, **k})


def ride(S, a, t, end, place):
    """One on the shoulders, the back or in the arms of another. It stays that way whatever the one below does."""
    up, by, how = pair(a)
    c = S.cast[by]
    while how in ("shoulders", "stand") and S.loads.get(by) and S.loads[by] != up:      # there's one up there already: on top of that one
        by = S.loads[by]
    base = by
    while base in S.rides:
        base = S.rides[base][0]
    S.rides[up] = (by, how)
    if inside(place) and ground(S, up) + 1.75 * S.h(up) > CEILING - .05 and base != by:      # no room for a third one under this ceiling
        by, how = base, "arms"
        S.rides[up] = (by, how)
    S.loads[by] = up
    low = S.cast[base]
    if base not in S.rides and "beats" not in low and "z" not in low:
        x, y = low["at"]
        low["at"] = [round(max(-.45, min(.45, x)), 3), round(min(.2, y), 3)]
        low["turn"] = {"over": 58, "back": 52, "arms": 0}.get(how, max(-24, min(24, low["turn"])))
    x, y = S.at(base)
    along = a["do"] == "carry" and bool(ALONG.search(" ".join(str(S.shot.get(k) or "") for k in ("say", "deed", "shows"))))
    walks = low.get("does") in ("walk", "run", "sneak") or low.get("was") in ("walk", "run", "sneak") or along
    quick = a.get("kept") or end - t < .7 or along                  # on the way: they're up there from the start
    at = 0 if quick else t + min(end - t - .25, a["at"] - t if a.get("at") is not None and a["at"] - t > .4 else (end - t) * .55)
    if walks and "root" not in S.beats(base) and S.floor.get(base) is None:
        to = 22 if how == "arms" else 50                           # in the arms they lie across the front: turned further, they'd hide both faces
        S.go(base, [[0, x - .4, y, to], [S.n, x + .4, y, to]])
        S.see += [(x - .5, y, .1), (x + .75, y, .1)] + ([(x - 1.3, y, 1.3 * S.h(base)), (x + 1.3, y, 1.3 * S.h(base))] if how == "arms" else [])
    was = (S.cast[up].get("holds"), S.cast[up].get("mood"))
    for k in ("shift", "reel", "z", "lift", "late", "down", "on"):
        S.cast[up].pop(k, None)
    b = _still(S, up)
    b["root"], b["ride"] = [[0, 0, 0, 0]], {"by": by, "how": how, "t": round(max(0, at), 3), "side": 1 if S.cast[up]["at"][0] >= x else -1, "wobbles": how in ("shoulders", "stand"), "kicks": S.cast[up].get("mood") in ("scream", "scared", "shocked", "angry", "excited")}
    b.pop("seat", None)
    S.cast[up]["at"] = [round(x, 3), round(y, 3)]
    free = S.cast[up]["does"] == "stand" and not was[0]
    when = round(max(0, at), 3)
    if how == "shoulders" and free:                                  # holds on to the head below
        for s, k in (("R", -1), ("L", 1)):
            S.hand(up, s, *([(max(0, when - .2), None)] if when else []), (when + .02, _b(k * .2, -.2, .84)))
    elif how == "back" and (free or S.cast[up]["does"] not in ("wave", "point", "raise")):
        for s, k in (("R", -1), ("L", 1)):
            S.hand(up, s, *([(max(0, when - .2), None)] if when else []), (when + .02, _b(k * .1, -.44, .98)))
    holds = {"shoulders": {"R": (-.27, -.3, 1.06), "L": (.27, -.3, 1.06)}, "back": {"R": (-.3, -.02, .8), "L": (.3, -.02, .8)}, "over": {"R": (-.2, -.36, 1.34)}, "arms": {"R": (-.3, -.42, .98), "L": (.26, -.42, .94)}}.get(how, {})
    if S.has.get(by) or S.cast[by].get("does") in ARMS and S.cast[by].get("does") not in ("stand", "hold"):
        holds = {k: v for k, v in holds.items() if k == "L"} if S.cast[by].get("does") not in ("panic", "cheer", "scream") else {}
    for s, p in holds.items():                                      # and is held by the legs
        S.hand(by, s, *([(max(0, when - .45), None)] if when else []), (max(.01, when - .1) if when else 0, _b(p[0], p[1], round(p[2] * (S.h(by) if how == "arms" else 1), 3))))
    S.beats(by).setdefault("root", [[0, *S.at(by), S.turn(by)]]) if by not in S.rides else None
    if by not in S.rides:                                           # the weight
        S.beats(by)["lean"] = [[max(0, when - .1), 0], [when + .12, .2], [when + .4, .1 if how != "back" else .26]] if when else [[0, .1 if how != "back" else .26]]
    S.look(up, (0, "camera"))
    if when and "then" not in S.cast[up]:
        S.cast[up]["then"] = ["shocked", round(when, 2)]
    _rel(S, when + .3, up, by, "above" if how in ("shoulders", "stand") else "near", .5)
    _rel(S, when + .3, by, up, "near", .5 if how != "stand" else .9)
    high = top(S, up)
    wide = .42 if how in ("shoulders", "stand", "back") else .95
    S.see += [(x - wide, y, .02), (x + wide, y, .02), (x, y, high), (x - .3, y, high - .3), (x + .3, y, high - .3)]
    if not quick:
        S.see += [(x + .75 * b["ride"]["side"], y, 1.4)]
    S.faces += [(x, y - .2, ground(S, w) + 1.45 * S.h(w)) for w in (up, by)] if how not in ("over",) else [(x, y - .2, 1.45 * S.h(by))]


def _b(x, y, z):
    return {"b": [x, y, z]}


def support(S, a, t, end, place):
    """One who can hardly stand, an arm over the other's shoulders."""
    who, to = a["who"], a["to"]
    x, y = max(-.3, min(.3, S.at(to)[0])), min(.1, S.at(to)[1])
    walks = S.cast[who].get("does") in ("walk", "run") or S.cast[to].get("does") in ("walk", "run", "stumble")
    go = .3 if walks and "beats" not in S.cast[who] else 0
    for w, dx, turn in ((to, -.21, 14), (who, .21, -8)):
        S.go(w, [[0, x + dx - go, y + (.05 if w == who else 0), turn if not go else 48], [S.n, x + dx + go, y + (.05 if w == who else 0), turn if not go else 48]])
    side = "L"
    S.hand(to, side, (0, {"p": who, "at": [.2, -.1, 1.3 * S.h(who)]}))
    S.hand(who, "R", (0, {"p": to, "at": [-.1, .2, .95 * S.h(to)]}))
    S.beats(to)["lean"] = [[0, .32]]
    S.cast[to]["reel"] = [[0, .12]]
    S.beats(who)["lean"] = [[0, .08]]
    S.look(who, (0, "camera")), S.look(to, (0, "camera"))
    _rel(S, S.n * .6, to, who, "near", .3)
    S.see += [(x - .6 - go, y, .02), (x + .6 + go, y, .02), (x, y, 1.8)]


def wrap(S, a, t, end, place):
    """Somebody is wound in it from the feet up, on their own body, and it stays on."""
    to, who, stuff = a["to"], a["who"], a["what"]
    c = S.cast[to]
    quick = end - t < .9
    t0, secs = (0, 0) if quick else (t + .1, max(.5, min(1.6, (end - t) * .6)))
    color, shade = MATERIALS[stuff]
    c["wraps"] = [{"kind": stuff, "color": color, "shade": shade, "t": round(t0, 3), "secs": round(secs, 3), **({"tight": True} if a.get("tight") or c.get("snug") else {}), **({"parts": [a["only"]]} if a.get("only") else {})}]
    x, y = S.at(to)
    if not quick and to not in S.rides:                              # round and round goes whoever gets wound up
        turn = S.turn(to)
        if who == to:
            S.go(to, [[0, x, y, turn], [t0, x, y, turn], [t0 + secs, x, y, turn + 360]])
            S.look(to, (0, "camera"))
            from builder import moves
            moves.wind(S, to, t0, secs)
        elif who in S.cast:
            S.go(who, [[0, x + .62, y - .1, -70], [t0 + secs * .5, x + .5, y - .45, -40], [t0 + secs, x + .66, y - .05, -72]])
            for s, q in (("R", -.12), ("L", .12)):
                S.hand(who, s, (t0, {"p": to, "at": [.24, q - .1, .5]}), (t0 + secs, {"p": to, "at": [.22, q - .1, 1.5]}), (min(S.n, t0 + secs + .3), None))
            S.see.append((x + .85, y, 1.6))
    _rel(S, min(S.n - .05, t0 + secs + .1), to, to, "worn", .1)
    S.see += [(x - .4, y, .02), (x + .4, y, .02), (x, y, 1.82 * S.h(to))]


def unwrap(S, a, t, end, place):
    """What somebody is wound in comes off, with one big pull."""
    who, to = a["who"], a["off"]
    c, at = S.cast.get(to), round(t + max(.2, (end - t) * .5), 3)
    if not c:
        return
    for w in c.get("wraps") or []:
        w["until"] = at
        if w["kind"] in ("toilet paper", "bandages", "duct tape", "bubble wrap") and S.n - at > .5 and to not in S.rides:      # down it slides and lies round the feet: it was all gone in one blink (cartoon 64, shot 38)
            w["falls"] = round(min(.6, S.n - at - .15), 3)
    x, y = S.at(to)
    if who == to or who not in S.cast:
        for s, q in (("R", -1), ("L", 1)):
            S.hand(to, s, (t, None), (max(t + .05, at - .15), _between(q)), (at + .1, _between(q, .62)), (min(S.n, at + .5), None))
    elif who not in S.rides and to not in S.rides:
        S.go(who, [[0, x + .64, y - .1, -70], [max(.05, at - .1), x + .6, y - .1, -70], [min(S.n, at + .3), x + .95, y - .15, -60]])
        S.hand(who, "R", (t, None), (max(t + .05, at - .1), {"p": to, "at": [.22, -.2, 1.1]}), (min(S.n, at + .4), None))
        S.see.append((x + 1.1, y, 1.6))
    S.contacts.append({"t": round(min(S.n - .05, at + .1), 3), "who": to, "with": "seat", "what": a["what"], "at": None, "own": True})
    S.see += [(x - .5, y, .02), (x + .5, y, .02), (x, y, 1.82 * S.h(to))]


def _between(q, out=.1):
    return {"b": [round(q * out, 3), -.3 if out < .5 else -.1, 1.15 if out < .5 else 1.3]}


def _seat_of(S, kind, place):
    """The thing's place in the room and where its seat is on it."""
    base = S.objects[kind]["at"] if kind in S.objects else action.FURNITURE.get(place, {}).get(kind, (0, 0, 0))
    k = S.objects[kind].get("size", 1) if kind in S.objects else 1
    return base, tuple(v * k for v in seat(kind))


def rise(S, a, t, end, place):
    """A chair that screws itself up with somebody on it, as far as the ceiling, where they're jammed."""
    who, to = a["who"], a["to"]
    if to not in S.objects:
        action._add(S, action._entry({}, to, place), {}, place)
    o = S.objects[to]
    most = (CEILING if inside(place) else 3.4) - (SITTING - .06) * S.h(who)
    level = min(most, a.get("level", 9))
    low = level if a.get("kept") or end - t < .6 else min(level - .25, a.get("from_level", .5))
    others = [w for w in S.cast if w != who]
    x, y = (0.0 if not others else .3), .35
    base, (dx, dy, z) = _seat_of(S, to, place)
    o["at"], o["size"], o["rot"] = [round(x, 3), y, round(low - z, 3)], 1.0, [0, 0, 0]
    o["events"] = []
    for i, w in enumerate(others):                                  # whoever else is there doesn't stand under it
        q = S.cast[w]
        if w not in S.rides and "beats" not in q and abs(q["at"][0] - x) < .95 and q["at"][1] > -.55:
            q["at"] = [round(x - 1.0 - .55 * i, 3), round(min(q["at"][1], -.1), 3)]
        if q.get("does") in ("run", "walk", "sneak") and "beats" not in q:      # round and round it, always in the picture
            S.go(w, [[0, x - 1.25, -.45, 62], [S.n, x - .6, -.5, 62]])
            S.see += [(x - 1.35, -.45, 1.0), (x - .5, -.45, 1.0)]
    b = _still(S, who)
    front = (x + dx, y + dy - .3)
    b["root"] = [[0, *front, 0]]
    b["seat"] = {"at": [round(x + dx, 3), round(y + dy, 3), round(low, 3)], "kind": "sit", "t": 0, "up": 1}
    if level >= most - .01:
        b["seat"]["bent"] = 0 if low == level else round(t + (end - t) * .75, 3)
    for s, k in (("R", -1), ("L", 1)):                              # hands on the armrests, unless they do something with them
        if S.cast[who]["does"] == "stand":
            S.hand(who, s, (0, _b(k * .34, -.16, .72)))
    path = [[0, 0, 0, 0]] if low == level else [[0, 0, 0, 0], [round(t + .1, 3), 0, 0, 0], [round(end - .15, 3), 0, 0, round(level - low, 3)]]
    thread = "screw" in to or "screw" in str((_recipe(to) or {}).get("about"))
    S.decks.append({"path": path + [[S.n + .1, *path[-1][1:]]], "who": [who], "things": [to, *(k for k, q in S.objects.items() if k != to and any(e["do"] == "worn" and e.get("by") == who for e in q["events"]))], **({} if thread else {"screw": [x + dx, y + dy + .02, low - .12]})})
    S.floor[who] = level - .62 * S.h(who)
    if level >= most - .01 and low != level:
        S.shake, S.cast[who]["then"] = True, ["scared", round(end - .3, 2)]
    S.look(who, (0, "camera"))
    head = level + SITTING * S.h(who)
    _rel(S, S.n * .85, who, to, "on", .3)
    S.see += [(x - .5, y, head), (x + .5, y, head), (x, y, .3), (x - .45, y, .1), (x + .45, y, .1)] + ([(x, y, 3.0)] if level > most - .1 else [])
    S.see += [(*S.at(w), 1.7 * S.h(w)) for w in others if w not in S.rides]
    S.faces.append((x, y - .3, head - .35))


def stand_on(S, a, t, end, place):
    """Up on a table, a chair, a heap of boxes."""
    who, to = a["who"], a["to"]
    home = action.FURNITURE.get(place, {}).get(to)
    if to not in S.objects and not home:
        action._add(S, action._entry({}, to, place), {}, place)
    base = S.objects[to]["at"] if to in S.objects else home
    k = S.objects[to].get("size", 1) if to in S.objects else 1
    f = facts(to)
    dx, dy, z = (v * k for v in f["stand"] or f["sit"] or (0, 0, .5))
    c = S.cast[who]
    c["at"], c["z"] = [round(base[0] + dx, 3), round(base[1] + dy, 3)], round(base[2] + z, 3)
    c["stays"] = True
    if c["does"] in ("walk", "run", "sneak", "climb", "crawl"):
        c["does"] = "stand"
    S.floor[who] = base[2] + z
    if not a.get("kept") and end - t > .7 and "beats" not in c:      # one big step up
        at, side = round(t + min(.6, (end - t) * .5), 3), -1 if base[0] > -.2 else 1
        c["shift"] = [[0, side * .75, -.35, -c["z"]], [round(max(.02, at - .35), 3), side * .75, -.35, -c["z"]], [round(at - .12, 3), side * .3, -.15, .22], [at, 0, 0, 0], [S.n + .1, 0, 0, 0]]
        S.see += [(c["at"][0] + side * .95, c["at"][1], 1.7 * S.h(who))]
    _rel(S, S.n * .8, who, to, "on", .25)
    x, y = c["at"]
    w = action.size(to)[0] * k / 2
    S.see += [(x - max(.4, w), y, .02), (x + max(.4, w), y, .02), (x, y, c["z"] + 1.8 * S.h(who))]


def peek_out(S, a, t, end, place):
    """Somebody lives in the hole in the wall: they lean out of it, or crawl in until only the legs are left."""
    who, legs = a["who"], a["ends"] == "in"
    s, x, wall = S.h(who), S.wall["x"], action.WALL_Y
    tiny = s < .7
    z = 1.32 if tiny else 1.95 if a.get("above") else .95
    if "hole" not in S.objects:
        action._add(S, action._entry({}, "hole", place), {}, place)
    o = S.objects["hole"]
    o.update(at=[round(x, 3), round(wall - .056, 3), z], size=1.5 if tiny else 2.35, rot=[0, 0, 0], events=[])
    b = _still(S, who)
    hip = (x, wall - (.03 if tiny else 0), z - (.13 if tiny else .28))
    if legs:
        b["root"] = [[0, x, wall - .1, 180]]
        b["seat"] = {"at": [round(v, 3) for v in (x, wall - .1, z + .05)], "kind": "stuck", "tip": 1.25, "sag": .75, "t": 0}
        S.cast[who]["does"] = "panic"
    else:
        out = 0 if a.get("kept") or end - t < .8 else round(t + min(.5, (end - t) * .4), 3)
        b["root"] = [[0, x, wall + .3, 0]]
        b["seat"] = {"at": [round(v, 3) for v in hip], "kind": "stuck", "calm": True, "tip": .6 if tiny else .45, "t": out, "quick": .3}
        if S.cast[who]["does"] == "stand":
            S.hand(who, "L", (0, _w(x + .17 * (s if tiny else 1.3), wall - .09, z - .2 * (1 if tiny else 1.8))))
            S.cast[who]["does"] = "wave"
    if a.get("leaves") and not legs:                                # back into the room behind it: the hole is empty
        gone = [round(S.n * .45, 3), round(min(S.n - .1, S.n * .45 + .5), 3)]
        b["seat"]["until"], b["root"] = gone, [[0, x, wall + .3, 0], [gone[0], x, wall + .3, 0], [gone[1], x, wall + .9, 0]]
    others = [w for w in S.cast if w != who]
    for i, w in enumerate(w for w in others if (S.cast[w].get("beats") or {}).get("seat", {}).get("kind") != "stuck"):      # the others beside it, not in front
        c = S.cast[w]
        if w not in S.rides and not (c.get("beats") or {}).get("seat"):
            side = 1 if (i == 0) else -1
            if not (c.get("beats") or {}).get("root"):              # with a hammer in his hand he stood right before her (dropped story 78)
                c["at"], c["turn"] = [round(x + side * (.78 if tiny else 1.3), 3), .3 if tiny else .5], -side * 48
                c["looks"] = [[0, [x, wall, z + .1]]]
            S.see += [(c["at"][0] - side * (.04 if tiny else 0), .3, z + (.42 if tiny else .75)), (c["at"][0] + (0 if tiny else side * .3), .3, z - .3)]
    S.look(who, (0, "camera"))
    mate = next((w for w in others if (S.cast[w].get("beats") or {}).get("seat", {}).get("kind") == "stuck"), None)
    if mate:                                                        # "scoot over": both in the one hole, side by side
        far = .36 if legs else .3
        for w, dx, dz in ((mate, -far, .22 if S.h(mate) < .7 else 0), (who, far, 0)):
            q = S.cast[w]["beats"]
            q["seat"]["at"] = [round(x + dx, 3), q["seat"]["at"][1], round(q["seat"]["at"][2] + dz, 3)]
            for row in q["root"]:
                row[1] = round(x + dx, 3)
        o["size"] = 3.0
        S.see += [(x - 1.0, wall, z + .8), (x + 1.0, wall, z - .8)]
    if legs:                                                        # the head is in the wall: it's the legs that are seen
        S.faces.append((x, wall - .4, z - .1))
    _rel(S, S.n * .7, who, "hole", "in", .2, **({"with": "foot R"} if legs else {}))
    r = .42 if tiny else .85
    S.see += [(x - r, wall, z + r), (x + r, wall, z - r), (x, wall - .3, z)]
    S.faces.append((x, wall - .2 * s, z + .3 * s))


def _w(x, y, z):
    return {"w": [round(x, 3), round(y, 3), round(z, 3)]}


GRIPS_ON = re.compile(r"^[^.]*\b(?:lies|lying|holding|holds|clings)\b", re.I)
DROPS = re.compile(r"\b(?:throw|drop|dive|fling|fall)\w*\b", re.I)


def hold_on(S, a, t, end, place):
    """Flat on the floor, both hands round somebody's ankle, dragged along wherever they go."""
    who, to = a["who"], a["to"]
    c, g = S.cast[who], S.cast[to]
    x, y = S.at(to)
    walks = {g.get("does"), g.get("was"), (g.get("next") or [None])[0]} & {"walk", "run", "sneak", "stumble", "pull"} or a.get("kept")
    seated = (g.get("beats") or {}).get("seat") or to in S.rides or S.floor.get(to)
    if not seated:
        x, y = max(-.1, min(.55, x)), min(-.2, y)
        turn = 38
        S.look(to, (0, "camera"))
        if len((g.get("beats") or {}).get("root") or []) < 2:
            go = min(.55, .3 * S.n) if walks else .06
            b = S.beats(to)
            b.pop("root", None)
            S.go(to, [[0, x - go / 2, y, turn], [S.n, x + go / 2, y, turn]])
            x -= go / 2
            b["lean"] = [[0, .22 if walks else .0]]
            if g.get("was") in ARMS:
                g["does"] = g["was"]
    hip = (x - 1.1 * S.h(who), y + .1, .17 * S.h(who))
    for k in ("next", "shift", "reel", "lift", "late", "down", "z"):
        c.pop(k, None)
    b = S.beats(who)
    b["root"] = [[0, hip[0], hip[1], 90]]
    b["seat"] = {"at": [round(v, 3) for v in hip], "kind": "stuck", "tip": 1.46, "t": 0, "quick": .1, "with": to}
    first = 0
    if not a.get("kept") and S.n > 1.3 and not (GRIPS_ON.search(S.shot.get("shows") or "") and not DROPS.search(S.shot.get("say") or "")):      # he throws himself down there, he didn't lie there all along (cartoon 61, shot 8)
        first = round(min(.7, S.n * .28), 3)
        b["root"] = [[0, hip[0] - .25, hip[1], 62], [round(first - .12, 3), hip[0] - .1, hip[1], 62], [round(first + .2, 3), hip[0], hip[1], 90]]
        b["seat"].update(t=first, quick=.3)
        S.see.append((hip[0] - .2, hip[1], 1.7))
    c["does"] = "stand"
    for s, k in (("R", -.05), ("L", .05)):
        S.hand(who, s, *([(max(.02, first - .15), None)] if first else []), (first + .32 if first else 0, {"j": to, "part": "ankle R", "at": [0, k, .02]}))
    S.look(who, (0, "camera"))
    if c["mood"] in ("neutral", "happy"):
        c["mood"] = "scream"
    _rel(S, S.n * .5, who, to, "grips", .16)
    S.see += [(hip[0] - .55, y, .02), (x + .7, y, .02), (x, y, 1.8 * S.h(to)), (hip[0], y, .6)]
    S.keys += [((x - .1, y, .12), S.n * .5), ((x - .55, y, .3), S.n * .5)]


def haul_up(S, a, t, end, place):
    """A couch on its way up the ladder, somebody on it, somebody under it."""
    who, what = a["who"], a["what"]
    riders = [w for w in a.get("riders") or [] if w in S.cast][:1]
    x, y, z0 = -2.3, -.3, -2.75
    lean = .27
    if what not in S.objects:
        action._add(S, action._entry({}, what, place), {}, place)
    o, s = S.objects[what], S.h(who)
    wide, deep, high, mid = action.size(what)
    up = z0 + 1.86 * s
    o.update(at=[round(x + .32, 3), round(y - .05, 3), round(up, 3)], rot=[0, 0, 0], size=1.0, events=[])
    c = S.cast[who]
    c["at"], c["z"], c["does"], c["on"] = [x, y], round(z0, 3), "climb", "ladder"
    c["turn"] = 58
    for k in ("next", "shift", "holds"):
        c.pop(k, None)
    c["beats"] = {"root": [[0, x, y, 52]], "lean": [[0, .05]]}
    for q, k in (("R", -1), ("L", 1)):
        S.hand(who, q, (0, _b(k * .22, -.12, 1.84)))
    S.look(who, (0, "camera"))
    for w in riders:
        q = S.cast[w]
        sx, sy, sz = seat(what) or (0, 0, high)
        at = [round(o["at"][0] + min(sx, .2), 3), round(o["at"][1] + sy, 3), round(up + sz, 3)]
        for k in ("next", "shift", "z", "on"):
            q.pop(k, None)
        b = _still(S, w)
        b["root"], b["seat"] = [[0, at[0], at[1] - .3, 0]], {"at": at, "kind": "sit", "t": 0}
        S.look(w, (0, "camera"))
        S.floor[w] = at[2] - .62
    for i, w in enumerate(w for w in S.cast if w != who and w not in riders):      # the rest pushes from the lawn
        q = S.cast[w]
        q["at"], q["z"], q["turn"], q["does"] = [round(x - .55 - .5 * i, 3), y - .15], -3.3, 60, "raise" if not q.get("holds") else q["does"]
        for k in ("next", "shift", "on"):
            q.pop(k, None)
    far = .0 if a.get("kept") and S.n < 1 else .55
    steps, path = max(2, round(S.n / .55)), [[0, 0, 0, 0, 0]]
    for i in range(1, steps + 1):                                   # up a rung, and a rest
        u, v = S.n * (i - .45) / steps, S.n * i / steps
        path += [[round(u, 3), round(far * lean * i / steps, 3), 0, round(far * i / steps, 3), .05 * (1 if i % 2 else -1)], [round(v, 3), round(far * lean * i / steps, 3), 0, round(far * i / steps, 3), .03 * (-1 if i % 2 else 1)]]
    S.decks.append({"path": path, "who": [who, *riders], "things": [what], "round": [x, y, z0 + 1.0]})
    S.floor[who] = z0
    high_at = up + far + (high if not riders else (seat(what) or (0, 0, high))[2] + SITTING)
    _rel(S, S.n * .6, who, what, "under", .5)
    if riders:
        _rel(S, S.n * .6, riders[0], what, "on", .3)
    S.see += [(x + .32 - wide / 2, y, up + .3), (x + .32 + wide / 2, y, up + .3), (x, y, z0 - .2), (x, y, high_at)]


def fall_through(S, a, t, end, place):
    """A round piece of the floor gives way and takes everybody on it along, furniture and all."""
    at = round(t + max(.25, min(end - t - .55, a["at"] - t if a.get("at") is not None else (end - t) * .4)), 3)
    at = max(at, round(min(S.n * .42, S.n - .95), 3))               # he was gone before anybody had seen him stand there (cartoon 87, shot 13)
    base = [w for w in S.cast if w not in S.rides]
    x = sum(S.at(w)[0] for w in base) / max(1, len(base)) if base else 0
    y, r = -.15, 1.35
    for i, w in enumerate([w for w in base if w in (S.shot.get("stay_up") or [])]):      # it isn't about them: they stand at the edge and look down
        S.cast[w].update(at=[round(x + (1.5 if (S.at(w)[0] >= x) != (i > 0) else -1.5), 3), .62], turn=0, then=["shocked", at])
        S.look(w, (0, "camera"), (at, [x, y, 0]))
        S.see.append((S.at(w)[0], .62, 1.6))
    base = [w for w in base if w not in (S.shot.get("stay_up") or [])]
    for i, w in enumerate(base):                                    # everybody on that piece
        c = S.cast[w]
        if "beats" not in c:
            dx, dy = c["at"][0] - x, c["at"][1] - y
            d = math.hypot(dx, dy)
            if d > .85:
                c["at"] = [round(x + dx * .85 / d, 3), round(y + dy * .85 / d, 3)]
        c["then"] = ["scream", at]
        if "beats" not in c and c["does"] not in ("panic", "scream"):
            c["next"] = ["panic", at]
    S.decks.append({"path": [[0, 0, 0, 0, 0], [round(max(.02, at - .14), 3), 0, 0, 0, 0], [round(at - .05, 3), 0, 0, -.05, .03], [at, 0, 0, -.05, -.03], [round(at + .85, 3), 0, 0, -3.4, .22], [round(max(S.n, at + .86) + .1, 3), 0, 0, -3.4, .22]], "sharp": True, "who": base,
                    "things": [k for k, o in S.objects.items() if k not in action.WALLED and math.hypot(o["at"][0] - x, o["at"][1] - y) < r + .3], "round": [x, y, 0], "pit": {"at": [round(x, 3), y], "r": r}})
    S.shake, S.above = True, 1.25
    S.blasts.append({"t": at, "at": [round(x, 3), y, .05], "dust": r})
    for w in base[:1]:
        _rel(S, max(.05, at - .1), w, "floor", "seen")
        _rel(S, min(S.n - .04, at + .5), w, "floor", "through", .3)
    S.see += [(x - 1.35, y, 0), (x + 1.35, y, 0), (x, y - 1.2, 0), (x, y, 1.75)]


ACTS = {"get on": ride, "carry": ride, "support": support, "wrap": wrap, "rise": rise, "stand on": stand_on, "peek out": peek_out, "hold on to": hold_on, "haul up": haul_up, "fall through": fall_through}


# ------------------------------------------------------------------------------------------ in words, and checked
def still(a):
    """How it is, for the plan of a shot in which it's kept."""
    r = pair(a)
    if r:
        return f"{r[0]} is on {r[1]}'s {'shoulders' if r[2] == 'shoulders' else 'shoulders, standing' if r[2] == 'stand' else 'back' if r[2] == 'back' else 'shoulder, hanging over it' if r[2] == 'over' else 'arms, carried'}, off the floor"
    return {"support": f"{a['who']} holds up {a['to']}, one arm over the shoulders", "rise": f"{a['who']} sits on the {a['to']}" + (", jammed against the ceiling" if a.get("level", 0) > 2 else ", high above the floor"), "stand on": f"{a['who']} stands on the {a['to']}",
            "peek out": f"{a['who']} is in the hole in the wall" + (", only the legs stick out" if a["ends"] == "in" else ", leaning out of it"), "hold on to": f"{a['who']} lies on the floor with both hands round {a['to']}'s ankle",
            "haul up": f"{a['who']} is on the ladder under the {a.get('what')}" + (f", with {a['riders'][0]} sitting on it" if a.get("riders") else "")}.get(a["do"], "")


def done(a):
    """(what is seen, how it ends) in plain words."""
    r = pair(a)
    if r:
        return (f"{r[0]} gets onto {r[1]}" if a["do"] == "get on" else f"{r[1]} lifts {r[0]}"), still(a)
    return {"wrap": (f"{a['to']} is wound up in {a['what']} from the feet to the head", f"{a['to']} wears the {a['what']} around the whole body, face free; there is no second person"), "rise": (f"the {a['to']} goes up with {a['who']} sitting on it", still(a)),
            "stand on": (f"{a['who']} gets up on the {a['to']}", still(a)), "peek out": (f"{a['who']} " + ("crawls into" if a["ends"] == "in" else "leans out of") + " the hole in the wall", still(a)), "support": (still(a), still(a)), "hold on to": (still(a), still(a)),
            "haul up": (f"the {a.get('what')} goes up the ladder, pushed from below", still(a)), "fall through": ("a round piece of the floor breaks away with everybody on it", "they drop through the hole in the floor")}[a["do"]]


def judge(r):
    """[(what's wrong, how bad)] for one measured relationship (blender_worker.touching)."""
    out, what = [], r["what"]
    if r["rel"] != "seen" and r["gap"] > r.get("most", .1):
        out.append(({"above": f"{r['who']} isn't above {what}", "near": f"{r['who']} and {what} are apart", "on": f"{r['who']} isn't on the {what}", "in": f"{r['who']} isn't in the {what}", "under": f"{r['who']} isn't under the {what}", "grips": f"{r['who']}'s hands aren't round {what}'s ankle",
                      "worn": f"{r['who']} doesn't wear it", "through": f"{r['who']} doesn't fall through the floor"}.get(r["rel"], "they don't belong together") + f" ({r['gap'] * 100:.0f} cm off)", 1.0))
    if r.get("high"):
        out.append((f"{r['who']}'s head goes through the ceiling", .8))
    if r.get("double"):
        out.append((f"there are two of: {r['double']}", .7))
    return out


from builder import action, perform      # noqa: E402    last: action.py reads the lists above while it is being loaded
