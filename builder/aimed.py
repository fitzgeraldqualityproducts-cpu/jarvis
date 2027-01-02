"""Where a finger, a head and a pair of legs go: up at the ceiling, down at the floor, at the house next door, up the stairs, out from under a bathtub. And what a head has on stays on it.

In cartoon 63 a builder who "points at the ceiling" tapped Gus on the chest, "points at the floor" was a man stroking the tiles, "shrugs at the hole" a finger in the wall and "spreads his arms" a hand
on his own forehead: the plan only knows verbs that touch. The cone on Gus's head was missing whenever it covered his face, and he had it on in a memory of the morning, before he ever got it. "You land in
the basement" was Gus standing there until a tub came down, and "you wriggle out" ended with him still under it. Everything here goes by the words of the shot, for any story. No Claude calls."""
import re

from builder import action

POINTS = re.compile(r"\b(?:points?|pointing)\b|\b(?:jabs?|stretches|throws?|swings?|thrusts?) (?:\w+ ){0,3}(?:arm|finger) (?:\w+ ){0,3}(?:at|up|down|to|toward\w*)\b", re.I)
ON_ITSELF = re.compile(r"\b(?:(?:his|her|your|both|two) )?(?:\w+ )?(?:hands|palms) (?:are |still )?pressed together\b|\bpress\w* (?:his|her|your|both) (?:\w+ ){0,2}(?:hands|palms|lips) together\b|\bpress\w* (?:his|her|your) (?:\w+ )?lips\b", re.I)      # no hand on anything
WAY_OUT = re.compile(r"\bway out\b|\bexit\b|\boutside\b", re.I)
UP = re.compile(r"\b(?:ceiling|sky|upstairs|roof)\b|\bstraight up\b", re.I)
DOWN = re.compile(r"\b(?:floor|ground|tiles|floorboards)\b|\bstraight down\b", re.I)
WALL = re.compile(r"\bwall\b", re.I)
OVER_THERE = re.compile(r"\b(?:house|building|home|rubble|ruins?|garage|street|horizon|distance)\b|\bnext door\b|\bover there\b", re.I)
GENTLE = ("tap", "feel", "touch", "pat", "stroke", "rub", "press", "poke", "push", "hit", "lean on", "knock on", "wipe")
HANDS = re.compile(r"\b(?:tap|touch|pat|feel|pok|jab|press|rub|strok|knock|slap|slam|hit|lay|laid|put|push|stab|prod|flick|grab|grip|hold|clutch|thrust|steer|wip|cover|scratch|point|clean|dab|clap|pound|bang|lean|cling|clasp|"
                   r"squeez(?!\w* shut)|smear|brush|finger|palm|fist|hands? (?:\w+ )?(?:on|to|over|at|against))\w*", re.I)
BODY = (("shrug", re.compile(r"\bshrug\w*|\blifts? (?:his|her|your) shoulders\b", re.I)), ("nod", re.compile(r"\bnod(?:s|ding|ded)?\b", re.I)), ("shake head", re.compile(r"\bshak\w* (?:his|her|your) head\b", re.I)),
        ("bow", re.compile(r"\bbow(?:s|ing|ed)?\b(?! tie)", re.I)), ("open arms", re.compile(r"\b(?:spread\w*|open\w*|throws?|flings?) (?:\w+ ){0,2}arms (?:\w+ )?(?:wide|open|out|apart)\b|\barms (?:spread|open|wide)\b", re.I)))
ARRIVES = re.compile(r"\b(?:land\w*|crash\w*|slam\w*|hits?|drops?|falls?|fell) (?:\w+ ){0,3}(?:in|into|on|onto) (?:the|your|his|her|a) (?:\w+ ){0,2}(?:basement|cellar)\b", re.I)
GETS_OUT = re.compile(r"\b(?:wriggl|crawl|climb|slip|squeez|squirm|worm|slid|scrambl|struggl)\w* (?:\w+ ){0,2}(?:out|free)\b", re.I)
UPSTAIRS = re.compile(r"\b(?:runs?|walks?|climbs?|sneaks?|storms?|rush\w*|sprints?|races?|creeps?|stomps?|goes|dash\w*) (?:\w+ ){0,2}up (?:\w+ ){0,3}(?:stairs|steps)\b|\bup the (?:\w+ )?(?:stairs|steps)\b", re.I)
NODS = re.compile(r"\bnod(?:s|ding|ded)?\b", re.I)
SHAKES = re.compile(r"\bsh(?:ak\w*|ook) (?:his|her|your|their) head\b", re.I)
VET = re.compile(r"\b(?:vet|vet's|veterinar\w*|cone of shame|dog'?s? cone|plastic (?:cone|collar)|collar|stitches|lick\w*|surgery)\b", re.I)
ROAD = re.compile(r"\b(?:traffic|road|orange|safety|parking|construction|street) cones?\b|\bbuilders?\b|\bhelmets?\b|\bhard hats?\b|\bconstruction\b|\broadworks?\b|\bpark(?:s|ed|ing)?\b", re.I)
THROUGH_CEILING = re.compile(r"\b(?:upstairs|ceiling|roof)\b", re.I)
ALL_OF_THEM = re.compile(r"\b(?:everybody|everyone|both|all of (?:you|them|us)|the two of|you two|together|with (?:him|her|them))\b", re.I)
NOT_THERE = re.compile(r"\b(?:clock|sign|doors?|doorway|hole|car|truck|lamp|picture|gus|him|her|you|them|me)\b", re.I)
STANDS = ("stand", "point", "raise", "hold", "nod", "wave", "look around", "lean in", "hips", "shrug", "gasp", "talk", "call", "think", "stroke", "reach", "refuse", "tell off", "demand", "limp")
EYES_SHUT = re.compile(r"\beyes (?:(?:are|still|squeezed|pressed|tightly|firmly|both) ){0,2}(?:shut|closed)\b|\b(?:shuts?|clos(?:es|ing)|squeez(?:es|ing)) (?:(?:his|her|your|their|both|own) ){1,2}eyes\b", re.I)
LUGGAGE = ("suitcase", "bag", "backpack", "box", "parcel", "bucket")      # stands on the floor while both hands, or the pointing one, are needed
BOTH_HANDS = re.compile(r"\bclaps?\b|\bclapping\b|\b(?:both|two) (?:\w+ )?(?:arms|hands|palms)\b|\b(?:hands|palms) (?:\w+ )?together\b|\barms (?:\w+ ){0,2}(?:wide|apart)\b", re.I)
SHEET = r"(?:paper|page|sheet|letter|note|notice|sign|bill|list|card|ticket)"
SHEETS = ("notice", "paper", "sign", "tag")
ON_HEAD = lambda w, folk: w.get("spot") == "head" and w.get("on") in folk      # noqa: E731


# ------------------------------------------------------------------------------------------ the whole story
def settled(scenes):
    """The same scenes; which cone it is in them. A builder's cone was the plastic collar from the vet, round the neck instead of on the head."""
    rows = [x for s in scenes for x in s["shots"]]
    if not any("cone" in (*(c.get("holds") for c in x["cast"]), *(c.get("wears") for c in x["cast"]), *(t["kind"] for t in x["things"]), *(a.get(k) for a in x.get("action") or [] for k in ("what", "to", "with"))) for x in rows):
        return scenes
    text = " ".join(f"{x.get('say') or ''} {x.get('deed') or ''} {x.get('shows') or ''} {x.get('touch') or ''}" for x in rows)
    if not ROAD.search(text) or VET.search(re.sub(r"\bby the collar\b|\b(?:his|her|your|\w+'s) collar\b", "", text, flags=re.I)):
        return scenes
    return [dict(s, shots=[dict(x, road_cone=True) for x in s["shots"]]) for s in scenes]


def earlier(world, s):
    """In a memory nobody has on their head yet what they only got later, unless the memory is about it."""
    if not any(x.get("when") == "earlier" for x in s["shots"]):
        return
    folk = {c["who"] for x in s["shots"] for c in x["cast"]}
    told = " ".join(f"{x.get('say') or ''} {x.get('deed') or ''} {x.get('shows') or ''} {x.get('touch') or ''} {' '.join((x.get('must') or {}).get('things') or [])}" for x in s["shots"])
    told = re.sub(r"\b(?:no|without (?:a|an|the|any)?) ?\w+ (?:on|over) (?:his|her|your|their) head\b", "", told, flags=re.I)      # "with no cake on his head" (cartoon 73, shot 37)
    for k in [k for k, w in world.items() if ON_HEAD(w, folk) and not re.search(rf"\b{re.escape(k)}\b", told, re.I)]:
        world.pop(k)
    if not re.search(r"\bhalf\b|\bleft ?overs?\b|\beat(?:s|en|ing)?\b|\bbite", told, re.I):      # and the cake was whole when she brought it (cartoon 73, shot 3)
        for w in world.values():
            if w.get("left", 1) < 1:
                w["left"] = 1


def before_smoke(left, s):
    """And the smoke of what went wrong since isn't in it either."""
    if any(x.get("when") == "earlier" for x in s["shots"]) and s["place"] in left:
        left[s["place"]] = {"things": {k: t for k, t in left[s["place"]]["things"].items() if k[0] not in ("smoke", "fire", "stain")}, "lamp": False}


# ------------------------------------------------------------------------------------------ one shot, by its words
A_SHEET = re.compile(r"\b(?:bills?|papers?|letters?|notes?|notices?|signs?|sheets?|pages?|tickets?|invoices?|receipts?|contracts?|envelopes?|cards?|posters?|tags?|forms?|lists?|halves|half)\b", re.I)
LETS_FALL = re.compile(r"\b(?:drops?|lets? (?:\w+ ){0,4}(?:fall|go)|falls?|flutters?|floor|ground|throws?|tosses|away)\b", re.I)

SITS_DOWN = re.compile(r"\b(?:sits?|sink\w*|drop\w*|plop\w*|flop\w*|fall\w*|settle\w*|slump\w*|collaps\w*) (?:\w+ ){0,3}(?:down|onto|into|on|back)\b", re.I)


def in_the_way(x, world):
    """A sheet somebody still has from an earlier shot, that this one says nothing about, isn't held up before what happens: the heating bill hid the bath, the two at his ankles and the ripped paper
    (exam, 2026-12-31, cartoon 33). And what is ripped in two stays in the two hands unless the words let it fall."""
    told = " ".join(str(x.get(k) or "") for k in ("say", "deed", "touch", "shows")) + " " + " ".join(str(q) for q in x.get("proof") or [])
    acts = x.get("action") or []
    ripped = {(a["who"], a["what"]) for a in acts if a["do"] == "snap"}
    if ripped and not LETS_FALL.search(str(x.get("deed") or "") + " " + str(x.get("touch") or "") + " " + str(x.get("shows") or "")):
        acts = [a for a in acts if not (a["do"] == "drop" and (a["who"], a["what"]) in ripped)]
        x = dict(x, action=acts) if len(acts) != len(x["action"]) else x
    first = re.split(r"\bThen: ", str(x.get("shows") or ""))[0]
    for who in {a["who"] for a in acts if a["do"] == "sit" and a.get("to") == "couch" and not a.get("kept")}:      # the picture begins with them sitting there: they stood before it and sat down (cartoon 33, "your teeth chatter")
        if re.search(rf"^\W*{who}\b[^.,]{{0,12}}\b(?:sits|is sitting)\b", first, re.I) and not SITS_DOWN.search(f"{x.get('say') or ''} {x.get('deed') or ''}"):
            acts = [dict(a, kept=True, by=None, ends="") if a["who"] == who and a["do"] == "sit" and a.get("to") == "couch" else a for a in acts]
            x = dict(x, action=acts)
    used = {a.get(k) for a in acts for k in ("what", "with", "to")}
    idle = {c["who"]: c["holds"] for c in x["cast"] + [{"who": w.get("held"), "holds": k} for k, w in world.items() if w.get("held")] if c.get("holds") in SHEETS and c["holds"] not in used and c["holds"] not in ((x.get("must") or {}).get("things") or [])}
    if x.get("deed") and idle and (not A_SHEET.search(told) or _at_thing(x, x.get("doer"), x["deed"])):      # or there are two of them, and it's about the one that lies there
        x = dict(x, put_by=idle, cast=[dict(c, holds=None) if c["who"] in idle else c for c in x["cast"]])
    return x


def meant(x, world, place):
    from builder import relations
    x = in_the_way(x, world)
    acts, cast, more = [dict(a) for a in x.get("action") or []], [dict(c) for c in x["cast"]], {}
    by, deed, say = {c["who"]: c for c in cast}, x.get("deed") or "", x.get("say") or ""
    for c in cast:                                                  # the plan says at which thing in so many words
        t = next((t for t in x["things"] if t["kind"] == c.get("at_thing")), None)
        if t and "point" in (c["does"], (c.get("next") or {}).get("does")) and t["spot"] in ("table", "left", "right", "middle") and not any(a["who"] == c["who"] and not a.get("kept") for a in acts) and not x.get("down"):
            c.update(does="stand", next=None)
            x = dict(x, cast=cast, action=acts)
            acts.append({"who": c["who"], "do": "tap", "what": None, "to": c["who"], "with": None, "ends": "", "text": "", "word": "", "aim": "point", "aims_at": "thing " + t["spot"]})
    who = x.get("doer") if x.get("doer") in by else cast[0]["who"] if len(cast) == 1 else None
    if not who:
        return x
    me, inside = by[who], relations.inside(place)
    if me["does"] == "eat" and re.match(r"\W*(?:\w+ )?points?\b", deed, re.I) and not re.search(r"\beats?\b", deed, re.I):      # "did you eat all my cookies?", with his finger at her (cartoon 80, shot 40)
        me.update(does="stand", next=None)
    under = _under(who, world)
    free = [a for a in acts if a["who"] == who and not a.get("kept") and not a.get("aim") and not a.get("own") and not a.get("bell")]
    gentle = all(a["do"] in GENTLE for a in free) and not any(a.get("aim") or a.get("own") for a in acts if a["who"] == who)
    aims = _aims(deed, inside) if POINTS.search(deed) and gentle and not under and me["does"] in (*STANDS, "present", "open arms") and not x.get("down") else None
    whom = _at_whom(x, who, by, deed) if not aims and not any(a["who"] == who and a.get("own") == "at" for a in acts) and POINTS.search(deed) and all(a["do"] in GENTLE for a in acts if a["who"] == who and not a.get("kept")) and not under and me["does"] in (*STANDS, "present") and not x.get("down") else None
    there = _at_thing(x, who, deed, {k: w for k, w in world.items() if w.get("place") == place}) if not aims and not whom and gentle and not under and (me["does"] in STANDS or me["does"] in ("present", "open arms", "point", "hold")) and not x.get("down") else None
    if there:                                                       # a thing that lies there, and the plan had nobody do anything to it: she only stood beside it (exam, 2026-12-31, cartoon 33, shots 8 and 9)
        acts = [a for a in acts if a not in free]
        me.update(does="stand", next=None)
        acts.append({"who": who, "do": "tap", "what": None, "to": who, "with": None, "ends": "", "text": "", "word": "", "aim": "point", "aims_at": "thing " + there})
    elif whom:
        acts = [a for a in acts if a["who"] != who or a.get("kept")]
        me.update(does="stand", next=None)
        if me.get("holds") in LUGGAGE or me.get("holds") in SHEETS and not str(me.get("text") or "").strip():
            me["holds"] = None
        acts.append({"who": who, "do": "tap", "what": None, "to": who, "with": None, "ends": "", "text": "", "word": "", "aim": "point", "aims_at": "at " + whom})
        if by[whom].get("holds") and by[whom]["holds"] not in SHEETS and re.search(rf"\bat (?:\w+ ){{0,3}}{re.escape(by[whom]['holds'])}\b", deed, re.I):
            more["at_held"] = whom                                  # the finger goes to the thing and not to the face (cartoon 88, shot 1)
        if by[whom].get("holds") in ("paper", "notice") and re.search(rf"\bat (?:\w+ ){{0,2}}{SHEET}\b", deed, re.I):
            more["at_page"] = whom                                  # the finger goes to the page, and the page is turned to us (cartoon 77, shot 39)
    elif aims:
        acts = [a for a in acts if a not in free]
        me.update(does="stand", next=None)
        if me.get("holds") in SHEETS and not str(me.get("text") or (world.get(me["holds"]) or {}).get("text") or "").strip():
            me["holds"] = None                                      # a sheet with nothing on it says nothing, and hides who points
        if aims == "down":
            me["does"] = "point"
            more["points_down"] = who
        else:
            acts.append({"who": who, "do": "tap", "what": None, "to": "wall" if aims == "wall" else who, "with": None, "ends": "", "text": "", "word": "", "aim": "point", "aims_at": aims})
    elif free and gentle and not HANDS.search(_bare(deed)) and deed:       # the plan wants a touch in every shot; the words tell what the body does
        does = next((d for d, rule in BODY if rule.search(deed) and _knows(d)), None)
        own = all(a.get("to") in (who, None) for a in free) and not HANDS.search(f"{x.get('shows') or ''} {say}") or bool(ON_ITSELF.search(deed) and not HANDS.search(_bare(f"{x.get('shows') or ''} {say}")))
        if does or own:
            acts = [a for a in acts if a not in free]
            if does and does not in (me["does"], (me.get("next") or {}).get("does")):
                me.update(does=does, next=None)
            if does in ("shrug", "open arms") and x["camera"]["shot"] in ("close", "face"):
                more["camera"] = dict(x["camera"], shot="medium")   # the shoulders and both hands are the picture
    for a in acts:
        if a["do"] != "land on" or a.get("to") not in by:
            continue
        if a.get("kept"):
            continue
        if place == "basement" and ARRIVES.search(f"{say} {deed}"):
            a["arrives"] = True                                     # they come down together: nobody stands there and waits for it
        elif inside and THROUGH_CEILING.search(f"{say} {deed}") and action.size(a["what"])[0] * action.size(a["what"])[2] > action.BURIES:
            a["through"] = True
    if any(a["do"] == "fall through" for a in acts) and len(by) > 1 and not ALL_OF_THEM.search(f"{say} {deed}"):
        others = [w for w in by if w != who and not _under(w, world) and not re.search(rf"\b{'builder' if w == 'worker' else w}\b", f"{say} {deed}", re.I)]
        if others:
            more["stay_up"] = others
    if place == "basement" and UPSTAIRS.search(f"{say} {deed}") and not under and not acts:
        more["climbs"] = who
        me.update(does="run" if re.search(r"\b(?:run|sprint|rac|rush|dash|storm)\w*", f"{say} {deed}", re.I) else "walk", next=None)
    if EYES_SHUT.search(f"{say} {deed}"):
        me["eyes_shut"] = more["eyes_shut"] = True
    if NODS.search(f"{say} {deed}") and "nod" in (me["does"], (me.get("next") or {}).get("does")) and all((a.get("kept") or a["do"] == "peek out") and a.get("who") != who for a in acts) and not any(c["does"] in ("walk", "run") for c in cast):
        more["nods"] = who
    if SHAKES.search(deed) and ("shake head" in (me["does"], (me.get("next") or {}).get("does")) or "refuse" in (me["does"], (me.get("next") or {}).get("does"))) and not re.search(r"\barms\b", deed, re.I) and all(a.get("kept") or a["do"] in ("sit", "lie") for a in acts) and not any(c["does"] in ("walk", "run") for c in cast):
        more["shakes"] = who
        me.update(does="shake head", next=None)                     # both palms say no as well, and nothing is told about crossed arms
    if not more and cast == x["cast"] and acts == (x.get("action") or []):
        return x
    return dict(x, cast=cast, **more, **({"action": acts} if acts or "action" in x else {}))


def _bare(text):
    """The words without the hands, lips and eyes that somebody only presses together."""
    return EYES_SHUT.sub("", ON_ITSELF.sub("", text))


def _knows(does):
    from builder import stage
    return does in stage._does()


def _under(who, world):
    return next((k for k, w in world.items() if w.get("over") == who), None)


def _at_thing(x, who, deed, world=None):
    """The spot of the thing a finger points at, when it's one that lies or stands in the picture by itself."""
    m = POINTS.search(deed or "")
    at = m and re.search(r"\b(?:at|to|toward\w*) (?:the |his |her |your |a |an )?(.+)", deed[m.start():])
    if not at or who not in {c["who"] for c in x["cast"]} or re.search(r"\b(?:up|upward\w*|overhead|above)\b", deed[m.start():][:at.end()], re.I):      # the clock over their heads
        return None
    things = [*x["things"], *(w for k, w in (world or {}).items() if k not in {t["kind"] for t in x["things"]} and not w.get("held") and not w.get("on"))]
    return next((t["spot"] for t in things if t.get("spot") in ("table", "left", "right", "middle") and re.match(rf"(?:[\w-]+ ){{0,2}}{re.escape(t['kind'])}\b", at.group(1), re.I)), None)


TIPS = re.compile(r"\b(?:toppl|tip|tilt|collaps|lean|wobbl|sway|buckl|keel|cav(?:e|ing) in)\w*", re.I)


def tips(shot, a):
    """Does the heap stand there before it comes down on them?"""
    return bool(TIPS.search(" ".join(str(shot.get(k) or "") for k in ("say", "deed", "shows"))) or not (a.get("from") or {}).get(a["what"], {"new": True}).get("new"))


def _at_whom(x, who, by, deed):
    """Who the finger is pointed at, when nothing says that it touches them: it was a poke in the mouth (scoreboard 3, cartoon 37, shots 38 and 42)."""
    from builder import openhand
    m = POINTS.search(deed)
    at = m and re.search(r"\b(?:at|to|toward\w*) (?:the |(?:his|her|your) (?:\w+ing )?(?=wife|husband|brother|neighbou?r|boss|mom|dad))?(.+)", re.split(r"\band\b|,", deed[m.start():], maxsplit=1)[0])
    if not at or len(by) < 2:
        return None
    names = {w: openhand.NAMES.get(w, re.escape(w)) for w in by if w != who}
    to = next((w for w, rx in names.items() if re.match(rf"(?:{rx})\b(?!'(?!s (?:big |round |full )?(?:belly|stomach|tummy|chest|face|head|forehead|hand|nose|mouth|feet|back)\b))", at.group(1), re.I)), None)
    touch = x.get("touch") or ""
    if not to:                                                      # "at the crumbs on his wife's sweater" is at her (cartoon 80, shot 40)
        to = next((w for w, rx in names.items() if re.match(rf"(?:\w+ ){{1,2}}(?:on|down|all over) (?:his |her |the )?(?:{rx})'s (?:\w+ )?(?:sweater|shirt|hoodie|dress|chest|belly|face|mouth|chin|clothes|pants)\b", at.group(1), re.I)), None)
    if not to:                                                      # at what somebody else has in their hands
        to = next((w for w, c in by.items() if w != who and c.get("holds") and re.match(rf"(?:\w+ ){{0,2}}{SHEET if c['holds'] in SHEETS else re.escape(c['holds'])}\b", at.group(1), re.I)), None)
    if not to and len(names) == 1 and re.match(r"(?:him|her)\b(?! \w+(?:$|,))", at.group(1), re.I):
        to = next(iter(names))
    return to if to and not re.search(r"\b(?:finger\w*|fist|palm|hand) (?:\w+ ){0,2}(?:on|in|against|into|touching)\b", touch, re.I) else None


def _aims(deed, inside):
    """Where the arm goes: "up", "down", "wall", "there", or None when it's a thing (gestures.py finds those)."""
    m = POINTS.search(deed)
    rest = re.split(r"\band\b|,", deed[m.start():], maxsplit=1)[0]
    at = re.search(r"\b(?:at|to|toward\w*|into) (.+)", rest)
    what = re.split(r"\b(?:in|on|with|of|behind|above|under|while|again|through|past)\b", at.group(1), maxsplit=1)[0] if at else rest      # "the truck in the wall" is the truck
    if NOT_THERE.search(what) and "next door" not in what:
        return None
    if UP.search(what):
        return "up"
    if inside and WALL.search(what):
        return "wall"
    if DOWN.search(what) or re.match(r"(?:his|her|your) (?:own )?(?:\w+ ){0,2}(?:foot|feet|toes?)\b", what, re.I):
        return "down"
    if WAY_OUT.search(what):
        return "there"
    return "there" if not inside and at and OVER_THERE.search(what) else None


def sets_down(x, kind):
    """Both hands, or the pointing one, are the picture, and nothing says that they still have the suitcase."""
    deed = x.get("deed") or ""
    if BOTH_HANDS.search(deed) and re.search(rf"\b{re.escape(kind)} (?:now |still |already )?(?:stands|lies|sits|rests|is) (?:\w+ )?(?:on|beside|next to|at)\b", str(x.get("shows") or ""), re.I):      # cartoon 77, shot 25
        return True
    if kind in SHEETS and re.search(rf"\b{SHEET}\b", f"{deed} {x.get('touch') or ''} {x.get('shows') or ''}", re.I):
        return False                                                # "the page waving over his head" is the paper
    return bool((BOTH_HANDS.search(deed) or POINTS.search(deed)) and not re.search(rf"\b(?:{re.escape(kind)}|bag|case)\b", f"{deed} {x.get('touch') or ''} {x.get('shows') or ''}", re.I))


def gets_out(x):
    """Out from under it, by themselves: in this shot, and from then on they're free."""
    if re.search(r"\bout from under\b", x.get("deed") or "", re.I) and re.search(r"\bThen: (?:he|she|gus) stands\b", str(x.get("shows") or ""), re.I):      # the picture's own words have them up at the end of it (cartoon 70, shot 11)
        return True
    return bool(GETS_OUT.search(x.get("say") or "") and not re.search(r"\b(?:can't|cannot|won't|try|tries|trying|almost|nearly)\b", x.get("say") or "", re.I))


def still_under(x, who):
    """The picture has them flat under it for the whole shot."""
    return bool(re.search(r"\b(?:flat|pinned|stuck|lies|lying) (?:\w+ ){0,5}(?:under|beneath)\b|\b(?:sticks?|sticking) out (?:from )?(?:under|beneath|of)\b", f"{x.get('deed') or ''}. {x.get('shows') or ''}", re.I)) and not gets_out(x)


def up_again(x, who):
    """The first picture of the shot has them standing, and nothing of being pinned: Gus lay under the couch for four more shots, wound in bubble wrap and bowing (cartoon 70, shots 12 to 14)."""
    first = str(x.get("shows") or "").split("Then:")[0]
    return bool(re.search(rf"^\W*{who}\b[^.]{{0,20}}\bstands?\b", first, re.I) and not re.search(r"\b(?:under|pinned|stuck|flat)\b", f"{first} {x.get('deed') or ''}", re.I))


# ------------------------------------------------------------------------------------------ the choreography
def point(S, a, t, end):
    """A straight arm at something nobody can touch from there: the ceiling, the wall at the back, the house over there."""
    who, how = a["who"], a["aims_at"]
    from builder import gestures
    if how.startswith("at ") and how[3:] not in S.cast:             # they aren't in this picture: over there (cartoon 88, shot 1, stopped three times)
        how = "there"
    if how.startswith("at "):
        return _point_at(S, a, t, end, how[3:])
    if how.startswith("thing "):
        return _point_down_at(S, who, t, end, how[6:])
    x, y = S.at(who)
    others = [w for w in S.cast if w != who and not {"root", "seat", "ride"} & set(S.cast[w].get("beats") or {}) and w not in S.rides]
    k = (-1 if S.at(others[0])[0] >= x else 1) if others else (1 if x <= 0 else -1)      # away from the others: nobody gets poked
    x, y = round(max(-.45, min(.45, x)), 3), round(min(-.05, y), 3)
    side, u = "R" if k < 0 else "L", round(t + min(.45, (end - t) * .3), 3)
    if how == "up":
        seen, target, turn = action._b(k * .56, -.1, 2.0), [x + k * .25, y - .3, 3.0], k * 12
        S.see += [(x + k * .95, y, 2.3)]
    elif how == "wall":
        wx = S.wall["x"] if S.wall else 0
        seen, target, turn = action._b(k * .7, .06, 1.5), [wx + k * .8, action.WALL_Y, 1.5], k * 16
        S.see += [(x + k * 1.3, action.WALL_Y, 1.9), (x + k * 1.0, y, 1.5)]
    else:
        seen, target, turn = action._b(k * .68, .04, 1.45), [x + k * 3, y + 1.5, 1.4], k * 24
        S.see += [(x + k * .95, y, 1.5)]
    S.go(who, [[0, x, y, turn * .4], [max(.05, u - .1), x, y, turn], [S.n, x, y, turn]])
    S.beats(who).pop(side, None)
    rows = [(max(.03, u - .3), None), (u, seen)]
    v, i = u + .45, 0                                               # and once more, and again: that's where he means
    while v < S.n - .1:
        rows.append((round(v, 3), dict(seen, b=[seen["b"][0], seen["b"][1], round(seen["b"][2] - (.1 if i % 2 == 0 else 0), 3)])))
        v, i = v + .22, i + 1
    S.hand(who, side, *rows)
    S.aims = {**getattr(S, "aims", {}), who: side}
    gestures._others(S, who, x, k)
    S.look(who, (0, "camera"), (max(.05, u - .1), target), (max(u + .6, S.n * .72), "camera"))
    for w in others:
        S.look(w, (0, who), (round(min(S.n - .1, u + .15), 3), target))
    S.see += [(x, y, 1.78 * S.h(who)), (x, y, .35)]
    S.contacts.append({"t": u, "who": who, "with": "seat", "what": a["to"], "at": None, "own": True})


def _point_down_at(S, who, t, end, spot):
    """A straight arm down at what lies there, from right beside it."""
    from builder import stage
    px, py, pz = stage.places()[S.place]["spots"].get(spot) or (.6, .2, 0) if isinstance(spot, str) else spot
    k = 1 if px > .2 or px > -.2 and S.at(who)[0] <= px else -1     # from the middle of the picture outwards
    big = next((p for p in S.props if p["kind"] in action.SIZES and [round(v, 2) for v in p["at"][:2]] == [round(px, 2), round(py, 2)]), None)
    wide = max(0, action.size(big["kind"])[0] * big.get("size", 1) / 2 - .2) if big else 0      # a clock three times its size hid the arm (cartoon 83, shot 2)
    px -= k * wide
    far = .85 + (.2 if wide else 0)
    x, y, side, u = round(px - k * far, 3), round(py - .05, 3), "R" if k < 0 else "L", round(t + min(.45, (end - t) * .3), 3)
    up = .9 if any(o["at"][:2] == [px, py] and not o.get("broken") and action.size(o["kind"])[2] > .7 for o in S.objects.values()) else .64      # at the back of a whole chair, not at its wheels
    up += .3 if wide else 0                                         # level, at its face
    S.go(who, [[0, x, y, k * 20], [max(.05, u - .1), x, y, k * 38], [S.n, x, y, k * 38]])
    S.beats(who).pop("R", None), S.beats(who).pop("L", None)
    rows, v, i = [(max(.03, u - .3), None), (u, action._w(px - k * .26, py - .1, pz + up))], u + .4, 0
    while v < S.n - .1:
        rows.append((round(v, 3), action._w(px - k * (.26 if i % 2 else .32), py - .1, pz + (up if i % 2 else up + .1))))
        v, i = v + .22, i + 1
    S.hand(who, side, *rows)
    S.aims = {**getattr(S, "aims", {}), who: side}
    for w, c in S.cast.items():                                     # nobody else stands there
        if w != who and not {"root", "seat", "ride"} & set(c.get("beats") or {}) and w not in S.rides and (abs(c["at"][0] - x) < .6 or abs(px) < .3 and (c["at"][0] - px) * k < 1.1):
            c["at"] = [round(px + k * 1.2 if abs(px) < .3 else x - k * (1.1 if c["does"] == "sit" else .8), 3), round(y + (.5 if abs(px) < .3 else .25), 3)]      # across from them, with the thing in between (cartoon 81, shot 3)
            S.apart = [*getattr(S, "apart", ()), w]
            S.see.append((c["at"][0], c["at"][1], 1.75 * S.h(w)))
    S.look(who, (0, "camera"), (max(.05, u - .1), [px, py, pz + .1]), (max(u + .7, S.n * .7), "camera"))
    S.see += [(x, y, 1.78 * S.h(who)), (px + k * .35, py, pz + .1), (px, py, max(.1, pz - .2))]


def _point_at(S, a, t, end, whom):
    """A straight arm at somebody, and air between the finger and them: both faces stay free."""
    who = a["who"]
    (x, y), (ox, oy) = S.at(who), S.at(whom)
    low = S.cast[whom]["does"] in ("kneel", "sit") or S.cast[whom].get("knelt") or (S.cast[whom].get("beats") or {}).get("seat")
    k = 1 if ox >= x else -1
    x, y = round(ox - k * 1.3, 3), round(oy - .12, 3)
    for w, c in S.cast.items():                                     # nobody between them
        if w not in (who, whom) and not {"root", "seat", "ride"} & set(c.get("beats") or {}) and w not in S.rides and min(x, ox) - .4 < c["at"][0] < max(x, ox) + .4:
            c["at"] = [round(ox + k * .85, 3), round(oy + .1, 3)]
            S.go(w, [[0, *c["at"], -k * 40]])                       # and stays there
            S.see.append((c["at"][0], c["at"][1], 1.7))
    side, u = "R" if k < 0 else "L", round(t + min(.45, (end - t) * .3), 3)
    kind = S.has.get(who)
    if kind in S.objects and action.size(kind)[2] < .6 and action._grip(S, who, kind, side)[0] != "both":      # what he holds goes to the other hand: he pointed with the plate before his face (cartoon 80, shot 40)
        other = "L" if side == "R" else "R"
        _, how, rest = action._grip(S, who, kind, other)
        for e in S.objects[kind]["events"]:
            if e["do"] == "held" and e.get("by") == who and e.get("hand") == side:
                e.update(how, hand=other)
                S.beats(who).pop(other, None)
                S.hand(who, other, (0, action._b(*(rest.get(other) or action.HOLD_AT[other]))))
    S.go(who, [[0, x, y, k * 30], [max(.05, u - .1), x, y, k * 52], [S.n, x, y, k * 52]])
    S.beats(who).pop(side, None)
    z = .95 if low else 1.3
    seen = action._w(x + k * .74, y - .1, z)
    rows, v, i = [(max(.03, u - .3), None), (u, seen)], u + .45, 0
    while v < S.n - .1:
        rows.append((round(v, 3), action._w(x + k * (.74 if i % 2 else .66), y - .1, z)))
        v, i = v + .22, i + 1
    S.hand(who, side, *rows)
    S.aims = {**getattr(S, "aims", {}), who: side}
    S.look(who, (0, whom))
    if S.cast[whom]["does"] == "sit" and not S.cast[whom].get("beats"):      # stays down there: a look of its own got her on her feet (cartoon 81, shot 22)
        S.cast[whom]["looks"] = [[0, "camera"], [round(min(S.n - .1, u + .15), 3), [x, y, 1.4]]]
    else:
        S.look(whom, (0, who if low else "camera"), (round(min(S.n - .1, u + .15), 3), who))
    S.see += [(x, y, 1.78 * S.h(who)), (x, y, .35), (ox, oy, 1.2 if low else 1.75), (ox + k * .3, oy, .4)]
    S.contacts.append({"t": u, "who": who, "with": "seat", "what": a["to"], "at": None, "own": True})


def arrives(S, a):
    """They come down out of the hole together with what is on top of them, and hit the floor."""
    who, at = a["to"], round(min(.5, S.n * .3), 3)
    x, y = S.at(who)
    S.decks.append({"path": [[0, 0, 0, 3.3, .3], [at, 0, 0, 0, .06], [round(at + .1, 3), 0, 0, .1, -.05], [round(at + .2, 3), 0, 0, 0, 0], [round(S.n + .1, 3), 0, 0, 0, 0]], "sharp": True, "who": [who],
                    "things": [k for k, o in S.objects.items() if k == a["what"] or any(e["do"] == "worn" and e.get("by") == who for e in o["events"])], "round": [x, y, .4]})
    S.blasts.append({"t": at, "at": [x, y, .05], "dust": 1.0})
    S.cast[who]["then"] = ["shocked", at]
    S.shake = True
    S.see += [(x, y, 1.9)]


def slides_out(S, a, t=None):
    """Out from under it towards us, on the elbows, legs and all, and it stays behind."""
    who = a["to"]
    x, y = S.at(who)
    path, u, far, i = [[0, 0, 0, 0, 0]], .12, 0, 0
    pulls = max(2, min(5, round(S.n / .3)))
    for i in range(pulls):
        path += [[round(u, 3), 0, round(-far, 3), 0, 0]]
        far = 1.55 * (i + 1) / pulls
        path += [[round(u + (S.n - .25) / pulls * .7, 3), .05 * (-1) ** i, round(-far, 3), 0, 0]]
        u += (S.n - .25) / pulls
    path.append([round(max(S.n, u) + .1, 3), 0, round(-far, 3), 0, 0])
    S.decks.append({"path": path, "who": [who], "things": [k for k, o in S.objects.items() if any(e["do"] == "worn" and e.get("by") == who for e in o["events"])], "round": [x, y, 0]})
    S.see += [(x, y - 2.0, .05), (x - .5, y - 1.5, .4), (x + .5, y - 1.5, .4)]


def after(S, order, shot, acts):
    """What only the whole picture knows: the hole a tub came through, the stairs, who stays up when the floor goes."""
    who = shot.get("climbs")
    if who in S.cast:                                               # up the steps, seen from the side
        c = S.cast[who]
        for k in ("next", "beats", "reel"):
            c.pop(k, None)
        n, does = S.n, shot["cast"][[q["who"] for q in shot["cast"]].index(who)]["does"]
        c.update(at=[2.6, -.55], turn=172, does=does, looks=[[0, [2.6, 2, 2.4]]], shift=[[.05, 0, 0, 0], [round(n * .2, 3), 0, .4, .34], [round(n, 3), 0, 1.45, 1.5]])
        S.see += [(2.1, -.6, .05), (2.9, .9, 2.9), (1.6, 0, 1.2)]
    for c in shot["cast"]:
        if c.get("eyes_shut") and c["who"] in S.cast:
            S.cast[c["who"]]["eyes_shut"] = True
    for who, c in S.cast.items():                                   # a shrug with a hammer in the hand: both arms out all the same, and the hammer goes along
        b = c.get("beats") or {}
        if "shrug" in (c.get("was"), c["does"]) and c["does"] in ("stand", "shrug") and set(b) & {"R", "L"} and not {"seat", "ride"} & set(b) and not any(who in (a.get("who"), a.get("to")) for a in acts) \
                and not any(e.get("by") == who and e.get("hand") == "both" for o in S.objects.values() for e in o["events"]):
            for side, k in (("R", -1), ("L", 1)):
                rows, t, up = [(0, action._b(k * .3, -.3, .95))], .18, True
                while t < S.n:
                    rows.append((round(t, 3), action._b(k * (.62 if up else .5), -.24, 1.16 if up else 1.0)))
                    t, up = t + (.5 if up else .3), not up
                b.pop(side, None)
                S.hand(who, side, *rows)
            c.update(does="stand")
            c["reel"] = [[0, 0], [round(min(.3, S.n * .3), 3), .1], [round(S.n, 3), .07]]
            x, y = S.at(who)
            S.see += [(x - .7, y, 1.2), (x + .7, y, 1.2)]
    who = shot.get("nods")
    if who in S.cast and "nod" not in (S.cast[who]["does"], (S.cast[who].get("next") or [None])[0]):              # flat on the floor with a tub on the back only the head is free: down, up, down
        (x, y), rows, t, i = S.at(who), [(0, "camera")], .15, 0
        while t < S.n:
            rows.append((round(t, 3), [x, y - 1.0, -.55] if i % 2 == 0 else [x, y - 1.2, 1.5]))
            t, i = t + .24, i + 1
        S.look(who, *rows)
    who = shot.get("shakes")
    if who in S.cast and not S.cast[who].get("beats"):
        S.cast[who]["looks"] = [[0, "camera"]]                      # a glance at the other one swallowed half of the shaking
    fell = next((a for a in acts if a.get("through")), None)
    if fell and fell.get("to") in S.cast:
        x, _ = S.at(fell["to"])
        order["overhead"] = {"at": [round(x, 3), .1], "r": .8, "t": round(max(.05, _lands(S, fell) - .34), 3), "color": "#f7efe0"}
        S.see.append((x, .1, 2.85))


def _lands(S, a):
    rows = (S.objects.get(a["what"]) or {}).get("events") or []
    path = next((e["path"] for e in rows if e["do"] == "drive"), None)
    return path[2][0] if path and len(path) > 2 else S.n * .4


def framed(S, order, shot):
    """A nod, or a head shaken for no, is what this shot is about: near enough to see the head move. From across the room a hard no was taken for fretting (cartoon 71, shot 4)."""
    who, cam = shot.get("nods") or shot.get("shakes"), order["camera"]
    from builder import stage
    if shot.get("tipped"):                                          # what he holds up has to be in it (cartoon 81, shot 12)
        return
    if who not in S.cast or cam["shot"] == "far" and any(p["kind"] in stage.BIG for p in order["props"]):
        return                                                      # from near, the camera stood inside the truck he nods from (cartoon 66, shot 21)
    c = S.cast[who]
    seat = (c.get("beats") or {}).get("seat")
    if seat and any(a["do"] == "land on" and a.get("to") == who for a in shot.get("action") or []):
        x, y = S.at(who)
        order["camera"] = dict(cam, shot="act", move="still", on=[round(x, 3), round(y - .4, 3), .52], angle=max(-10, min(10, cam.get("angle") or 0)), back=1.75, side=0, past=None, to=None, level=0, hand=0, over=0, up=0, above=0)
    elif not seat and not any((S.cast[w].get("beats") or {}).get("seat") for w in (shot.get("must") or {}).get("people") or [] if w in S.cast):      # the one in the tub they nod about has to be in it (scoreboard 7, cartoon 33, shot 26)
        x, free = S.at(who)[0], [w for w in S.cast if w != who and "beats" not in S.cast[w] and not S.cast[w].get("shift")]
        for i, w in enumerate(sorted(free, key=lambda w: S.at(w)[0])[:2]):      # the others are half in it, one on each side
            q = S.cast[w]
            side = (-1 if i == 0 else 1) if len(free) > 1 else (1 if S.at(w)[0] >= x else -1)
            q["does"] = "stand" if q["does"] == "point" else q["does"]      # he poked him in the face with it
            q["at"] = [round(x + side * min(.74, max(.6, abs(q["at"][0] - x))), 3), round(max(q["at"][1], S.at(who)[1] + .15), 3)]
        order["camera"] = dict(cam, shot="medium", move="still", on=who, angle=max(-14, min(14, cam.get("angle") or 0)), back=1.0, side=0, past=None, to=None)
