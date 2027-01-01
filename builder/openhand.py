"""What an open hand, a raised thumb and a run for the door look like, and what the shot's own words overrule.

In cartoon 67 three people "hold an open palm out" for a tip and nobody saw a palm: the arm ended in front of the chest, behind the caption, with a round fist on it. "Holds up a flat palm to stop him" was
the same arm, "thrusts his thumb up" a fist in the air, "raises one finger" a pat on the other one's chest because the plan wants a touch in every shot. He "runs toward his front door" away from it,
"still kneeling" stood up for a tantrum, and "shakes his head" kept both fists on the hips. Everything here goes by the words of the shot, for any story. No Claude calls."""
import re

from builder import action, aimed, having

ASKS = re.compile(r"\b(?:open|empty|flat|outstretched|upturned) (?:\w+ )?(?:palm|hand)\b|\bpalm (?:\w+ )?(?:out|up|flat|open)\b|\b(?:one|a|his|her) hand (?:held )?out\b|"
                  r"\b(?:holds?|sticks?|thrusts?|puts?|stretch\w*|keeps?) (?:out )?(?:his|her|a|one|your) (?:\w+ ){0,2}(?:hand|palm) (?:\w+ )?out\b|\b(?:holds?|sticks?|thrusts?|puts?|stretch\w*) out (?:his|her|a|an|one|your) (?:\w+ ){0,2}(?:hand|palm)\b", re.I)
STOPS = re.compile(r"\b(?:stop|halt|shush|silence)\w*\b|\b(?:hold|keep|fend|ward)\w* (?:\w+ ){1,3}(?:back|off|away)\b|\bstop sign\b|\blike a (?:traffic )?cop\b", re.I)
UP_HIGH = re.compile(r"\b(?:rais\w*|lift\w*|high|swear\w*|wav\w+|oath)\b|\b(?:hand|arm) out (?:\w+ )?(?:toward|to|for) (?:it|the \w+)\b|\breach\w*\b", re.I)      # an oath, a wave, a hand on its way to a thing
HAND = re.compile(r"\b(?:palm|hand)\b", re.I)
THUMB = re.compile(r"\b(?:thrusts?|holds?|sticks?|shoves?|raises?|lifts?|puts?|gives?|shows?|waves?) (?:[\w']+ ){0,3}thumbs?(?: \w+)? ?up\b|\b(?:thrusts?|holds?|raises?|lifts?|shoves?|sticks?) up (?:his|her|a|one|your) (?:\w+ )?thumb\b|"
                   r"\bthumbs? (?:\w+ )?(?:up|in the air|high)\b", re.I)
FINGER = re.compile(r"\b(?:raises?|lifts?|holds?|sticks?|puts?) (?:up )?(?:one|a|his|her|an index) (?:\w+ )?finger\b|\b(?:one|a|index) finger (?:raised|up|in the air|lifted|held up)\b", re.I)
TOWARD_HOME = re.compile(r"\b(?:runs?|walks?|rush\w*|sprints?|storms?|dash\w*|hurr\w*|march\w*|flees?|races?|sneaks?|stomps?|limps?) (?:\w+ ){0,4}(?:to|toward|towards|for|at) (?:(?:his|her|your|the) (?:own )?(?:front door|house|home)|home)\b", re.I)
SHAKES = re.compile(r"\bshak\w* (?:his|her|your) head\b", re.I)
KNEELS = re.compile(r"\b(?:still kneeling|kneeling still|still on (?:his|her|your) knees|(?:he|she|gus) kneels)\b", re.I)
KNEES_ON = re.compile(r"\bknees (?:\w+ ){0,2}(?:on|in) the\b", re.I)
BOTH_ARMS = re.compile(r"\b(?:throws?|flings?|spreads?|stretch\w*|opens?) (?:out )?(?:both |his |her )+(?:arms|hands)\b|\barms (?:\w+ )?(?:flung|thrown|spread|stretched) (?:\w+ )?(?:out|wide|open|up)\b", re.I)
GASPS = re.compile(r"\bgasp\w*|\bhands? (?:\w+ ){0,2}(?:to|on|over) (?:both |his |her )+(?:cheeks|mouth)\b", re.I)
HUGS = re.compile(r"\b(?:hug|clutch|chest|press|cuddl|squeez)\w*", re.I)
OTHER_HAND = re.compile(r"\bthe (?:\w+ )?([\w]+(?: slice| boxes)?) (?:\w+ ){0,4}(?:on|in) (?:[\w']+ ){0,4}other (?:hand|arm)\b", re.I)
NAMES = {"worker": "worker|builder|workman", "gus": "gus|you|your", "neighbor": "neighbou?r"}


PRAYS = re.compile(r"\b(?:palms?|hands?)\b(?: \w+){0,2} (?:pressed |flat |put )?together\b|\bfolds? (?:his|her|your|both)(?: \w+)? hands\b", re.I)
WIDE = re.compile(r"\b(?:both|two|his|her|your)(?: \w+){0,2} arms\b[^.]{0,20}\b(?:wide|out|apart|to the sides)\b", re.I)


def own(deed):
    """What one free hand does, by the words: "palm" (give it here), "stop", "thumb", "finger", or None."""
    if THUMB.search(deed):
        return "thumb"
    if FINGER.search(deed):
        return "finger"
    if HAND.search(deed) and STOPS.search(deed) and re.search(r"\bout\b|\bup\b|\bforward\b|\bin front\b", deed, re.I):
        return "stop"
    return "palm" if ASKS.search(deed) and not UP_HIGH.search(deed) else None


BODY = {"mouth": "mouth", "lips": "mouth", "cheeks": "cheek", "cheek": "cheek", "forehead": "forehead", "brow": "forehead", "belly": "belly", "stomach": "belly", "tummy": "belly", "lump": "belly", "bulge": "belly", "chest": "chest", "heart": "chest",
        "ears": "ear", "backside": "backside", "butt": "backside", "ass": "backside", "seat": "backside"}
PALMS = re.compile(r"\b(both |two )?(?:of )?(?:(?:the )?[\w]+'s |his |her |your |one |a |the )(?:own )?(both )?(?:(?:big|flat|open|free|other|whole) ){0,2}(hands?|palms?|fists?)\b(?: (?:flat|pressed|clamped|clapped|flying|still|held|resting))? (?:on|onto|over|to|against|across) "
                   rf"(?:both )?((?:his|her|your|their|the)(?: own)?) (?:[\w-]+ ){{0,2}}?({'|'.join(BODY)})\b", re.I)
PATS = re.compile(r"\b(?:pats?|claps?|slaps?|smacks?|taps?|beats?|thumps?)\b", re.I)
FANS = re.compile(r"\bfan(?:s|ning)? (?:\w+ ){0,3}(?:air|stink|smell|stench)\b|\bfan(?:s|ning)? (?:his|her|your|him|her)(?:self)?(?: own)?(?: face)?\b", re.I)


ROARS = re.compile(r"\b(?:yell|scream|shout|roar|bellow)(?:s|ing)?\b", re.I)
THROWS_BACK = re.compile(r"\bhead back\b", re.I)
LUNGES = re.compile(r"\b(?:lunges?|lean(?:s|ing)? (?:in|forward|over|close)|thrusts?|stomps?|jabs?|into (?:his|her|the \w+'s) face)\b", re.I)


def palms(deed, touch, me, others):
    """(the part of their own body, how many hands) that the words put a hand on and that is the doer's own, or None. "Her hand on Gus's belly" is somebody else's."""
    for text in (touch, deed):
        for m in PALMS.finditer(text):
            whose = re.match(r"(?:both )?(?:the )?([\w]+)'s ", m.group(0), re.I)
            if whose and not re.fullmatch(NAMES.get(me, re.escape(me)), whose.group(1), re.I):
                continue
            if "own" not in m.group(4) and any(re.search(rf"\b(?:{NAMES.get(w, re.escape(w))})\b", deed, re.I) for w in others if w != "gus" or me != "gus") and text is deed:
                continue                                            # "her hand to his cheek", with him in the sentence
            return BODY[m.group(5).lower()], 2 if m.group(1) or m.group(2) or m.group(3).lower().endswith("s") else 1
    return None


FINGER_UP = re.compile(r"\b(?:finger (?:\w+ ){0,2}(?:up|raised|high|in the air)|(?:raises?|holds? up|lifts?|puts? up) (?:\w+ ){0,2}finger)\b", re.I)
IN_THE_AIR = re.compile(r"\bfists? (?:\w+ ){0,2}(?:up|high|into the air|in the air|over|above|overhead)\b", re.I)


def meant(x, world, place, before=None):
    """The shot, with what its own words say about the hands, the knees and the way somebody goes."""
    by, deed, touch = {c["who"]: c for c in x["cast"]}, x.get("deed") or "", x.get("touch") or ""
    who = x.get("doer") if x.get("doer") in by else x["cast"][0]["who"] if len(by) == 1 else None
    pic = str(x.get("shows") or "")
    low = [w for w, c in by.items() if c["does"] == "stand" and not c.get("next") and w != who and re.search(rf"\bkneeling (?:{NAMES.get(w, re.escape(w))})\b|\b(?:{NAMES.get(w, re.escape(w))}) (?:still )?kneels\b", pic.split("Then:")[0], re.I)]
    if low:                                                         # the picture has them on their knees from the start (cartoon 70, shot 41)
        x = dict(x, cast=[dict(c, does="kneel", knelt=True) if c["who"] in low else c for c in x["cast"]])
        by = {c["who"]: c for c in x["cast"]}
    arm = next((w for w, c in by.items() if c.get("holds") in CLAMPS and c["does"] in ("point", "tell off", "demand") and who in (None, w) and UNDER_ARM.search(f"{touch}. {deed}") and not any(a.get("who") == w and not a.get("kept") for a in x.get("action") or [])), None)
    if arm:
        x = dict(x, clamped=arm)
    if not who or not deed:
        return x
    if by[who]["does"] == "punch" and IN_THE_AIR.search(deed):       # for joy, not at somebody: the boxer's fist was before his eyes (scoreboard 8, cartoon 33, shot 32)
        x = dict(x, cast=[dict(c, does="victory") if c["who"] == who else c for c in x["cast"]])
    acts, cast, more = [dict(a) for a in x.get("action") or []], [dict(c) for c in x["cast"]], {}
    me = next(c for c in cast if c["who"] == who)
    mine = [a for a in acts if a.get("who") == who and not a.get("kept")]
    does = (me["does"], (me.get("next") or {}).get("does"))
    if FINGER_UP.search(deed):                                      # and no tap on the chest beside it, which nobody could see and everybody looked for (cartoon 71, shot 21)
        for a in mine:
            if a["do"] in ("tap", "touch", "pat", "poke") and a.get("to") == who and not re.search(rf"\b{a.get('part') or 'body'}\b", f"{deed} {touch}", re.I):
                acts.remove(a)
    how = own(deed)
    if how and not having.LANDS.search(deed) or touch and not aimed.HANDS.search(deed):      # the plan's own list of who touches what: when the other one isn't on it, nobody pats them
        for a in mine:
            if a["do"] in ("tap", "touch", "poke", "pat", "feel", "press") and a.get("to") in by and a["to"] != who and not re.search(rf"\b(?:{NAMES.get(a['to'], re.escape(a['to']))})\b", touch, re.I):
                acts.remove(a)
    if how and touch:
        m = OTHER_HAND.search(touch)
        kind = m and next((k for k in (m.group(1).lower(), m.group(0).lower().split()[1]) if action.can(k)), None)
        had = kind and (me.get("holds") == kind or any(c["who"] == who and c.get("holds") == kind for c in (before or {}).get("cast") or []) or kind in world and world[kind].get("held") in (None, who) and world[kind].get("place", place) == place)
        if had and me.get("holds") != kind and not any(kind in (a.get("what"), a.get("to")) for a in acts):
            me["holds"], me["text"] = kind, ""                      # the pizza in the other hand, and not a sheet of paper from the shot before
    if SHAKES.search(deed) and "shake head" not in does[:1] and me["does"] in ("stand", "hips", "look around", "hold", "smug") and not mine:
        me.update(does="shake head", next=None if does[1] in (None, "shake head", "stand") else me["next"])
    if not mine and me["does"] not in ("kneel", "sit", "crawl") and (KNEELS.search(deed) or KNEES_ON.search(touch) and me["does"] != "fall" and re.search(r"\bkne(?:el|es)\w*", deed, re.I)):
        me.update(does="kneel", next=None)
        if BOTH_ARMS.search(deed):
            more["flings"] = who
    if "sit" in does and all(a["do"] == "feel" and a.get("to") in (None, who) for a in mine):      # sitting down doesn't tie anybody's arms (cartoon 69, shots 33 and 35)
        how = "flings" if BOTH_ARMS.search(deed) else "gasps" if GASPS.search(deed) else None
        if how and not me.get("holds"):
            more[how] = who
            acts = [a for a in acts if a not in mine]
    for a in mine:
        if a["do"] == "clutch" and a.get("what") == "pizza" and not HUGS.search(deed) and a in acts:
            acts.remove(a)                                          # flat against the belly nobody sees what it is
            me["holds"] = "pizza"
            if me["does"] in ("stand", "hold"):
                me["does"] = "hold"
    if all(a["do"] in ("tap", "touch", "pat", "feel", "press", "clutch") and a.get("to") in (None, who) for a in mine) and PRAYS.search(f"{deed}. {touch}") and (not {"kneel", "sit", "fall", "crawl"} & set(does) or "kneel" in does and not KNEELS.search(deed) and aimed.up_again(x, who)) and not me.get("holds"):
        me.update(does="stand", next=None)
        more["prays"] = who
        acts = [a for a in acts if a not in mine]
    elif not mine and me.get("holds") in ("paper", "notice", "money", "phone", "remote") and WIDE.search(deed) and "open arms" in does:      # with the sheet in one of them (cartoon 70, shot 16)
        me.update(does="stand", next={"does": "stand", "mood": me["next"]["mood"], "word": me["next"].get("word", "")} if me.get("next") else None)
        more["flings"] = who
    on = palms(deed, touch, who, [w for w in by if w != who])
    if on and not more and not {"crawl", "fall", "trip", "raise", "laugh", "belly laugh"} & set(does) and not (on[0] in ("forehead", "cheek", "mouth") and any(a["do"] == "slap" for a in mine)) and not (on[1] == 2 and me.get("holds")) and all(a.get("to") in (None, who) and a["do"] in ("feel", "rub", "slap", "pat", "tap", "press", "clutch", "touch", "hit") and not a.get("what") for a in mine):
        acts = [a for a in acts if a not in mine]                   # the words put the hand there, and the plan had him cheer, point or scream with both arms up; the next shot of the same moment let go of it (scoreboard 5, cartoon 33, shots 20, 21, 31, 34 and 38)
        loud = "scream" in does or re.search(r"\b(?:yell|scream|shout)\w*\b", deed, re.I) and on[0] != "mouth"
        calm = ("sit", "kneel", "cry", "nod")      # those go on, only the hands are told where to be
        me.update(does=next((d for d in calm if d == does[0]), next((d for d in ("sit", "kneel") if d in does), "stand")), next=me.get("next") if does[1] in ("cry", "nod", "dance", "shake head") else None, **({"mood": "scream"} if loud and me["mood"] in ("neutral", "worried", "scared", "scream") else {}))
        if "cry" in does:                                           # the shoulders go on jerking, whatever the hands do
            me["body"] = {**(me["body"] if isinstance(me.get("body"), dict) else dict.fromkeys(me.get("body") or [], 1.0)), "sob": 1.0}
        more["palms"] = {"who": who, "part": on[0], "hands": on[1], "pats": bool(PATS.search(deed)), "still": (before or {}).get("deed") == deed and (before or {}).get("doer") == x.get("doer")}
    elif not more and not mine and ROARS.search(deed) and me["does"] in ("scream", "stand", "lean in", "tantrum", "hold", "sit") and does[1] in (None, "scream", "stand", "hold", "sit") and (LUNGES.search(deed) or me.get("holds") and _full(me["holds"])):
        more["roars"] = who                                         # with both arms around a box a scream was a face and nothing else (scoreboard 5, cartoon 37, shots 8, 12, 15, 20, 26 and 29)
        me.update(does="sit" if me["does"] == "sit" else "stand", next=None, mood="scream")
    elif FANS.search(deed) and all(a["do"] == "sit" or a["do"] in ("feel", "tap", "wipe") and a.get("to") == who for a in mine) and me["does"] in ("wave", "stand", "wipe sweat", "sit", "fan") and not me.get("holds"):
        me.update(does="sit" if me["does"] == "sit" else "stand", next=None)
        more["palms"] = {"who": who, "part": "fan", "hands": 1, "pats": False, "still": False}
        acts = [a for a in acts if a not in mine or a["do"] == "sit"]      # "wipe the forehead" stood in the plan, and neither was drawn (scoreboard 12, cartoon 33, shot 8)
        # he waved, and with a fist beside his ear (scoreboard 5, cartoon 33, shot 8)
    if place == "street" and len(by) == 1 and not mine and TOWARD_HOME.search(deed) and me["does"] in action_ways():
        more["goes_home"] = who
    if not more and cast == x["cast"] and acts == (x.get("action") or []):
        return x
    return dict(x, cast=cast, **more, **({"action": acts} if acts or "action" in x else {}))


def done(shot):
    """Do the hands do something here that stands in the shot itself and not among its actions? Such a shot counts as one where something is done, and is looked at more than once."""
    return any(shot.get(k) for k in ("prays", "gasps", "flings", "roars")) or bool(shot.get("palms") and not shot["palms"].get("still"))


def action_ways():
    return ("run", "walk", "sneak", "stomp", "strut", "limp", "zombie walk")


# ------------------------------------------------------------------------------------------ the choreography
def reach(S, who, how, t, end):
    """The arm for it: far enough out that the hand is seen next to the body, with a hand on it that can be read. Returns (side, turn, rows, the hand)."""
    c = S.cast[who]
    x, y = S.at(who)
    other = next((w for w in S.cast if w != who), None)
    k = 0 if not other else 1 if S.at(other)[0] >= x else -1
    side = "L" if k > 0 else "R"
    m = -1 if side == "R" else 1
    u = round(t + min(.4, (end - t) * .3), 3)
    gap = abs(S.at(other)[0] - x) if other else 9
    room = {"palm": 1.24, "stop": 1.24}.get(how, 1.15)
    if other and gap < room and not {"root", "seat", "ride"} & set(c.get("beats") or {}):      # room for the hand between the two
        x = round(S.at(other)[0] - k * room, 3)
        c["at"] = [x, y]
    if other and (c.get("beats") or {}).get("seat") and not {"root", "seat", "ride"} & set(S.cast[other].get("beats") or {}):      # who asks sits: the other one stands beside the hand, not in front of it (scoreboard 2, cartoon 38, shot 47)
        S.cast[other]["at"] = [round(x + (k or 1) * 1.32, 3), round(y - .1, 3)]
    if other:
        S.asked = other                                             # and it stays: the camera doesn't bring the other one nearer (action._camera)
        ox, oy = S.at(other)
        S.see.append((ox, oy, 1.5 * S.h(other)))
    low = -.22 if other and (S.cast[other].get("knelt") or S.cast[other]["does"] in ("kneel", "sit")) else 0      # not into the face of who is on their knees
    seat = (c.get("beats") or {}).get("seat") or {}
    if how == "palm" and seat.get("kind") == "tub":                 # stretched out on the couch: the arm goes out over the knees to whoever stands at the feet
        sx, sy, _ = seat["at"]
        rows, v, i = [(u, action._w(sx + .82, sy - .2, 1.12))], u + .3, 0
        while v < S.n - .1:
            rows.append((round(v, 3), action._w(sx + .82, sy - .2, 1.2 if i % 2 == 0 else 1.1)))
            v, i = v + .22, i + 1
        return "R", 80, rows, {"kind": "hand", "text": how, "yaw": 80}
    if how in ("thumb", "finger"):
        z = 1.3 if how == "thumb" else 1.42
        rows = [(u, action._b(m * .42, -.42, z)), (round(u + .15, 3), action._b(m * .42, -.5, z + .06)), (S.n, action._b(m * .42, -.46, z + .02))]
        return side, k * 10, rows, {"kind": "hand", "text": how, "yaw": 0}
    turn = (k or 1) * (58 if how == "palm" else 46)
    r = math_radians(turn)
    far = .62 if how == "palm" else .66
    q = lambda d, z: action._w(x + sin(r) * d, y - .1 - .1 * abs(sin(r)), z)      # noqa: E731
    if how == "palm":
        rows, v, i = [(u, q(far, 1.0 + low))], u + .3, 0
        while v < S.n - .1:                                         # and again: well?
            rows.append((round(v, 3), q(far, (1.07 if i % 2 == 0 else .99) + low)))
            v, i = v + .22, i + 1
    else:
        rows = [(u, q(far, 1.28)), (S.n, q(far, 1.28))]
    return side, turn, rows, {"kind": "hand", "text": how, "yaw": turn}


def math_radians(d):
    return action.math.radians(d)


def sin(r):
    return action.math.sin(r)


def _full(kind):
    from builder import acted
    return acted._two_hands(kind)


FACE_TO_FACE = re.compile(r"\bface (?:\w+ ){0,2}(?:up |close )?(?:to|into|in|against) (?:his|her|the|\w+'s)\b|\binto (?:his|her|the \w+'s|\w+'s) face\b|\bnose to nose\b", re.I)


def _roar(S, who, shot):
    """A scream with the whole body: a breath with the head back, then forward at whoever or whatever it's for, again and again, and what is in the arms goes along."""
    c, n, deed = S.cast[who], S.n, shot.get("deed") or ""
    b = S.beats(who)
    x, y = S.at(who)
    other = next((S.at(w) for w in S.cast if w != who and re.search(rf"\b(?:{NAMES.get(w, re.escape(w))})\b", deed, re.I)), None)
    turn = max(-38, min(38, S.turn(who)))                           # half to us: from the side there was hair and no mouth
    if other and abs(other[0] - x) > .15:
        turn = 38 if other[0] > x else -38
    k = 1 if turn >= 0 else -1
    for w, q in S.cast.items():                                     # nobody stands where the box goes
        if w != who and not {"root", "seat", "ride"} & set(q.get("beats") or {}) and 0 < k * (S.at(w)[0] - x) < 1.3 and abs(S.at(w)[1] - y) < .8:
            q["at"] = [round(x + k * 1.3, 3), *q["at"][1:]]
            other = S.at(w) if other and k * (other[0] - x) > 0 else other
            S.see.append((q["at"][0], q["at"][1], 1.75))
            for v, o in S.cast.items():                             # and whoever stood behind them makes room too: two of them were inside each other (cartoon 37, shot 13)
                if v not in (who, w) and not {"root", "seat", "ride"} & set(o.get("beats") or {}) and abs(o["at"][0] - q["at"][0]) < .85 and k * (o["at"][0] - x) > 0:
                    o["at"] = [round(q["at"][0] + k * .85, 3), *o["at"][1:]]
                    S.see.append((o["at"][0] + k * .3, o["at"][1], 1.75))
    room = .22 if not other or abs(other[0] - x) > 1.0 else 0
    if other and FACE_TO_FACE.search(deed):                         # nose to nose, as far as the box between them lets them (scoreboard 10, cartoon 37, shot 15)
        room = max(room, round(abs(other[0] - x) - (.86 if c.get("holds") == {} else .62), 3))
    if "seat" not in b:
        b.pop("root", None)
        S.go(who, [[0, x, y, turn], [.24, x - k * .04, y, turn], [.42, round(x + k * room, 3), y, turn], [round(max(n, .5), 3), round(x + k * room, 3), y, turn]])
    c.pop("then", None)                                             # the mouth stays open to the end
    back = -.34 if THROWS_BACK.search(deed) else -.2
    lean, t = [[0, 0], [.24, back], [.4, .3]], .62
    while t + .2 < n:
        lean += [[round(t, 3), .14], [round(t + .16, 3), .32]]
        t += .42
    b["lean"] = lean + [[round(max(n, lean[-1][0] + .05), 3), .22]]
    for s in "RL":                                                  # the box is thrust out with it
        rows = b.get(s)
        if rows and rows[-1][1] and "b" in rows[-1][1] and c.get("holds") == {}:
            hx, hy, hz = rows[-1][1]["b"]
            b[s] = [[0, action._b(hx, hy, hz)], [.24, action._b(hx, hy, hz)], [.4, action._b(hx, hy - .14, hz + .05)], [round(max(n, .5), 3), action._b(hx, hy - .1, hz)]]
    a = action.math.radians(turn * 1.15)
    b["look"] = [[0, [round(x + 3 * action.math.sin(a), 3), round(y - 3 * action.math.cos(a), 3), 1.9 if THROWS_BACK.search(deed) else 1.45]]]
    S.see += [(x + k * room, y, 1.8), (x, y, .3)]


def calls(order, shot):
    """The phone is at the ear we can see, for whoever calls and looks at somebody beside them: it was behind the head, or a hand over the mouth (scoreboard 5, cartoon 33, shot 16 and cartoon 38, shot 17)."""
    cast = order.get("cast") or []
    for c in cast:
        others = [q for q in cast if q is not c and q.get("at") and abs(q["at"][0] - c["at"][0]) > .2]
        if c.get("does") != "call" or set(c.get("holds") or {}) != {"phone"} or c.get("next") or c.get("on") or {"R", "L", "seat", "ride"} & set(c.get("beats") or {}) or not others:
            continue
        x, y = c["at"][:2]
        k = 1 if others[0]["at"][0] > x else -1
        side, turn = "R" if k > 0 else "L", k * 26
        a = action.math.radians(turn)
        c.update(calls=side, turn=turn, looks=[[0, [round(x + 3 * action.math.sin(a), 3), round(y - 3 * action.math.cos(a), 3), 1.45]]])
        c["holds"] = {**c["holds"], "phone": side}


def framed(S, order, shot):
    """Who screams is seen from the side they face, not from behind their ear."""
    who, cam = shot.get("roars"), order.get("camera") or {}
    if who in S.cast and cam.get("shot") in ("act", "two", "medium", "close") and cam.get("angle"):
        cam["angle"] = (-3 if S.turn(who) >= 0 else 3)


def after(S, order, shot):
    """Down on the knees with both arms flung out, and the way to one's own front door."""
    for w, c in S.cast.items():                                     # stretched out with a pillow: it's under the head. It stood on end between his feet (scoreboard 5, cartoon 38, shots 46 and 47)
        seat = (c.get("beats") or {}).get("seat") or {}
        if seat.get("flat") and ("pillow" in (c.get("holds") or {}) or "pillow" in S.objects and any(e.get("by") == w for e in S.objects["pillow"]["events"])):
            c["holds"] = {k: v for k, v in (c.get("holds") or {}).items() if k != "pillow"}
            if "pillow" not in S.objects:
                action._add(S, action._entry({}, "pillow", S.place), {}, S.place)
            x, y, z = seat["at"]
            spot, tilt, down = [round(x - .68 * S.h(w), 3), round(y + .02, 3), round(z + .12, 3)], [0, .5, 0], seat.get("t") or 0
            S.objects["pillow"].update(at=[*spot], rot=[*tilt], size=1.25, events=[])
            if down > .1:                                           # it comes along in the hand until they lie down
                S.objects["pillow"].update(at=[0, 0, -3], rot=[0, 0, 0])
                S.event("pillow", 0, "held", by=w, hand="R", mode="up", off_by=[0, -.05, -.25])
                S.event("pillow", round(down + .1, 3), "rest", at=spot, rot=tilt)
            for side in ("R", "L"):                                 # and the arm that had it is free
                rows = S.beats(w).get(side)
                if rows and len(rows) == 2 and rows[0][1] == rows[1][1]:
                    S.beats(w).pop(side)
            order["objects"] = [*S.objects.values(), *S.loose]
    who = shot.get("prays")
    if who in S.cast and not {"R", "L", "seat", "ride"} & set(S.cast[who].get("beats") or {}):      # like a monk: the palms before the chest and a small bow. The deep bow showed the top of his head and no hands (cartoon 70, shot 14)
        x, y = S.at(who)
        u = round(min(.45, S.n * .3), 3)
        S.go(who, [[0, x, y, 14]])
        for side, k in (("R", -1), ("L", 1)):
            S.hand(who, side, (.05, None), (u, action._b(k * .035, -.4, 1.12)), (S.n, action._b(k * .035, -.4, 1.12)))
        S.beats(who)["lean"] = [[0, 0], [u, 0], [round(u + .35, 3), .2], [round(max(u + .5, S.n * .75), 3), .2], [round(max(u + .8, S.n), 3), .05]]
        S.look(who, (0, "camera"))
    who = shot.get("flings")
    if who in S.cast and any(c["who"] == who and c.get("holds") for c in shot.get("cast") or []):      # what is in the hand goes along
        for side in ("R", "L"):
            S.beats(who).pop(side, None)
        for e in (S.objects.get("notice") or {}).get("events") or []:      # the page out there with the hand, not before the body
            if e["do"] == "held" and e.get("by") == who and e.get("off_by"):
                e["off_by"] = [0, e["off_by"][1], .19]
        for w, c in S.cast.items():
            if w != who and not {"root", "seat", "ride"} & set(c.get("beats") or {}) and abs(S.at(w)[0] - S.at(who)[0]) < 1.45:
                c["at"] = [round(S.at(who)[0] + (1.45 if S.at(w)[0] >= S.at(who)[0] else -1.45), 3), c["at"][1]]
                S.see.append((c["at"][0], c["at"][1], 1.6))
    if who in S.cast and not {"R", "L"} & set(S.cast[who].get("beats") or {}):
        x, y = S.at(who)
        for side, k in (("R", -1), ("L", 1)):
            rows, t, up = [(.1, None)], .35, True
            while t < S.n:
                rows.append((round(t, 3), action._b(k * (.58 if up else .5), -.2, 1.25 if up else .95)))
                t, up = t + .3, not up
            S.hand(who, side, *rows)
        S.see += [(x - .7, y, .8), (x + .7, y, .8)]
    who = shot.get("gasps")
    if who in S.cast and not {"R", "L"} & set(S.cast[who].get("beats") or {}):
        S.cast[who]["then"] = ["shocked", .1]
        for side, k in (("R", -1), ("L", 1)):
            S.hand(who, side, (.08, None), (.26, action._b(k * .27, -.24, 1.4)), (S.n, action._b(k * .25, -.24, 1.38)))
        S.beats(who)["lean"] = [[0, 0], [.22, -.2], [round(S.n, 3), -.1]]
    under_the_arm(S, shot)
    order["objects"] = [*S.objects.values(), *S.loose]
    on = shot.get("palms") or {}
    has = set((S.cast.get(on.get("who")) or {}).get("beats") or {})
    lies = ((S.cast.get(on.get("who")) or {}).get("beats") or {}).get("seat") or {}
    if lies.get("kind") == "stuck" and "quick" in lies and on["part"] in ("ear", "mouth", "cheek", "forehead"):      # flat on the belly or under the couch the hands get there as well (cartoon 73, shot 15)
        x, y, _ = lies["at"]
        k, z, d = {"ear": (.27, .42, -.9), "mouth": (.06, .3, -1.2), "cheek": (.2, .34, -1.1), "forehead": (.1, .55, -1.1)}[on["part"]]
        for s, q in (("R", -1), ("L", 1))[:on["hands"]]:
            S.beats(on["who"]).pop(s, None)
            S.hand(on["who"], s, (0, action._w(x + q * .42, y - .92, .05)), (.3, action._w(x + q * k, y + d, z)), (S.n, action._w(x + q * k, y + d, z)))
    if on.get("who") in S.cast and "ride" not in has and not ({"R", "L"} & has if on["hands"] == 2 else {"R", "L"} <= has):
        _on_their_own(S, on)
    if shot.get("roars") in S.cast and not {"ride"} & set(S.cast[shot["roars"]].get("beats") or {}):
        _roar(S, shot["roars"], shot)
    who = shot.get("goes_home")
    if who in S.cast and not (S.cast[who].get("beats") or {}) and not S.wall:
        c, n = S.cast[who], S.n
        a, z = (1.0, -.55), (-.1, 1.35)
        c.update(at=[*a], turn=round(action.math.degrees(action.math.atan2(z[0] - a[0], -(z[1] - a[1])))), shift=[[0, 0, 0, 0], [round(n, 3), z[0] - a[0], z[1] - a[1], 0]], looks=[[0, [-.3, 2.4, 1.4]]])
        c.pop("next", None)
        S.see += [(a[0] + .2, a[1], .05), (a[0], a[1], 1.8), (-.75, 1.9, 1.9), (-.3, 1.9, .1)]


CLAMPS = ("pillow", "parcel", "bag", "cat", "duck", "tv", "clock", "pizza box")
UNDER_ARM = re.compile(r"\b(?:under|beneath|in the crook of) (?:his|her|one|the|your|gus's) (?:left |right |big |other |free )?arm\b", re.I)


def under_the_arm(S, shot):
    """A pillow or a box "under his arm" is clamped between arm and side and points forwards. It stuck out of a hip like a wing, half out of the picture (scoreboards 10 and 11, cartoon 38, shot 43)."""
    who = shot.get("clamped") or shot.get("doer")
    c = S.cast.get(who)
    if not c or not UNDER_ARM.search(" ".join(str(shot.get(k) or "") for k in ("touch", "deed", "shows"))) or {"R", "seat", "ride"} & set(c.get("beats") or {}):
        return
    kind = next((k for k in c.get("holds") or {} if k in CLAMPS), None)
    if not kind or kind in S.objects:
        return
    c["holds"] = {k: v for k, v in c["holds"].items() if k != kind}
    action._add(S, action._entry({}, kind, S.place), {}, S.place)
    side, k = ("L", -1) if shot.get("clamped") and S.turn(who) < 0 else ("R", 1)      # under the arm on our side
    S.event(kind, 0, "held", by=who, hand=side, mode="up", yaw=1.5, off_by=[k * .07, .2, -.12])
    S.hand(who, side, (0, action._b(k * -.25, -.3, .93)), (S.n, action._b(k * -.25, -.3, .93)))
    if shot.get("clamped"):                                         # the other arm does the pointing: the pillow went up with the finger and floated over her face (cartoon 83, shots 3 and 4)
        rows, t, i = [(.05, None)], .3, 0
        while t < S.n:
            rows.append((round(t, 3), action._b(k * .12, -.72 if i % 2 == 0 else -.62, 1.32 if i % 2 == 0 else 1.4)))
            t, i = t + .24, i + 1
        S.hand(who, "L" if side == "R" else "R", *rows)
    x, y = S.at(who)
    S.see.append((x - .75 * S.h(who), y, 1.0))


SPOTS = {"mouth": (.075, -.34, 1.36), "cheek": (.24, -.23, 1.38), "forehead": (.05, -.24, 1.66), "belly": (.1, -.36, .8), "chest": (.06, -.33, 1.08), "ear": (.27, -.06, 1.44)}


def _on_their_own(S, on):
    """A flat hand, or both, on the own mouth, cheeks, belly, heart or backside, right where the words have it, and it stays there: from the start when the shot before was the same moment."""
    who = on["who"]
    sides = ("R", "L") if on["hands"] == 2 else ("L",) if "R" in (S.cast[who].get("holds") or {}).values() or "R" in (S.cast[who].get("beats") or {}) else ("R",)      # the free one
    x, y = S.at(who)
    seat = "seat" in (S.cast[who].get("beats") or {})
    from builder import acted
    if on["part"] == "fan":                                         # the flat hand flaps beside the face, fast
        rows, t, up = [(.05, None)], .2, True
        while t < S.n:
            rows.append((round(t, 3), (-.27 if up else -.46, -.4, 1.3 if up else 1.36)))      # beside the face and not before it: it looked like a giggle (scoreboard 13, cartoon 33, shot 8)
            t, up = t + .15, not up
        S.hand(who, "R", rows[0], *[(t, action._b(*p)) for t, p in rows[1:]])
        if acted.STINKS.search(acted.told(S.shot)) and "L" not in (S.cast[who].get("holds") or {}).values() and "L" not in S.beats(who):      # the other hand holds the nose shut: with an open hand at his cheek he only looked cross (cartoon 83, shot 1)
            S.hand(who, "L", (.05, None), (.3, action._b(.02, -.4, 1.44)), (S.n, action._b(.02, -.4, 1.44)))
        elif "L" not in (S.cast[who].get("holds") or {}).values() and "L" not in S.beats(who):      # and the other one pulls the collar away from the neck
            S.hand(who, "L", (.05, None), *[(round(.3 + .3 * i, 3), action._b(.07, -.27 - .08 * (i % 2), 1.14)) for i in range(int(max(1, (S.n - .3) / .3)))])
        S.look(who, (0, "camera"))
        return
    if on["part"] == "backside":
        if not seat:
            S.go(who, [[0, x, y, 138], [S.n, x, y, 138]])               # half from behind, looking back over the shoulder: from the side the hand was behind the hip
        spot, off = (-.16, .25, .74), (-.66, .02, 1.12)                # a big swing: beside the hip nobody saw a slap (scoreboard 9 and 10, cartoon 33)
        if S.cast[who]["does"] == "kneel":                          # on their knees it sticks out further back: the hand landed on the hip (scoreboard 12, cartoon 33, shot 34)
            spot, off = (-.1, .36, .72), (-.5, .5, 1.1)
        spots, sides = {"R": (spot, off)}, ("R",)
    else:
        a, b, c = SPOTS[on["part"]]
        if S.cast[who].get("bump") and on["part"] == "belly":
            a, b, c = -.02 if seat else .08, -.3 - S.cast[who]["bump"]["r"], .86      # in front of the lump, not beside it
        if not seat and S.cast[who]["does"] == "kneel":
            c -= 0 if on["part"] in ("mouth", "cheek", "forehead", "ear") else .3
            b += .06 if on["part"] in ("mouth", "cheek", "forehead") else 0      # the head is further back over the heels: both hands hung before the face (cartoon 72, shot 36)
        spots = {s: ((k * a, b, c), (k * (a + .12), b - .2, c + .06)) for s, k in (("R", -1), ("L", 1))}
        if not seat:
            turn = max(-24, min(24, S.turn(who)))
            S.go(who, [[0, x, y, turn]])
    hit = .04 if on["still"] else round(min(.42, S.n * .3), 3)
    for s in sides:
        to, off = (action._b(*v) for v in spots[s])
        rows = [(0, to)] if on["still"] else [(.05, None), (round(max(.08, hit - .12), 3), off), (hit, to)]
        t = hit + .3
        while on["pats"] and t + .3 < min(S.n, 1.9):
            rows += [(round(t, 3), off if on["part"] == "backside" else action._b(*(p + (q - p) * .35 for p, q in zip(*spots[s])))), (round(t + .14, 3), to)]
            t += .4 if on["part"] != "backside" else .55
        S.hand(who, s, *rows, (max(S.n, rows[-1][0] + .05), to))
    a = action.math.radians(S.turn(who))                            # the head stays straight above the body, or the hand lands beside the mouth
    S.look(who, (0, "camera" if on["part"] in ("backside", "belly", "chest") or seat else [round(x + 3 * action.math.sin(a), 3), round(y - 3 * action.math.cos(a), 3), 1.5]))
    if on["part"] in ("mouth", "cheek", "forehead", "ear"):
        S.cast[who]["looks"] = [[0, "camera"]] if abs(S.turn(who)) < 12 else [[0, [round(x + 3 * action.math.sin(a), 3), round(y - 3 * action.math.cos(a), 3), 1.5]]]      # turned to somebody at the side, the face went and the hands stayed (scoreboard 8, cartoon 33, shot 15)
    S.see += [(x - .35, y, .7 if on["part"] in ("belly", "backside") else 1.0), (x + .35, y, 1.75)]
