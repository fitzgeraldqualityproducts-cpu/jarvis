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


def meant(x, world, place, before=None):
    """The shot, with what its own words say about the hands, the knees and the way somebody goes."""
    by, deed, touch = {c["who"]: c for c in x["cast"]}, x.get("deed") or "", x.get("touch") or ""
    who = x.get("doer") if x.get("doer") in by else x["cast"][0]["who"] if len(by) == 1 else None
    pic = str(x.get("shows") or "")
    low = [w for w, c in by.items() if c["does"] == "stand" and not c.get("next") and w != who and re.search(rf"\bkneeling (?:{NAMES.get(w, re.escape(w))})\b|\b(?:{NAMES.get(w, re.escape(w))}) (?:still )?kneels\b", pic.split("Then:")[0], re.I)]
    if low:                                                         # the picture has them on their knees from the start (cartoon 70, shot 41)
        x = dict(x, cast=[dict(c, does="kneel", knelt=True) if c["who"] in low else c for c in x["cast"]])
        by = {c["who"]: c for c in x["cast"]}
    if not who or not deed:
        return x
    acts, cast, more = [dict(a) for a in x.get("action") or []], [dict(c) for c in x["cast"]], {}
    me = next(c for c in cast if c["who"] == who)
    mine = [a for a in acts if a.get("who") == who and not a.get("kept")]
    does = (me["does"], (me.get("next") or {}).get("does"))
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
    if place == "street" and len(by) == 1 and not mine and TOWARD_HOME.search(deed) and me["does"] in action_ways():
        more["goes_home"] = who
    if not more and cast == x["cast"] and acts == (x.get("action") or []):
        return x
    return dict(x, cast=cast, **more, **({"action": acts} if acts or "action" in x else {}))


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


def after(S, order, shot):
    """Down on the knees with both arms flung out, and the way to one's own front door."""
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
    who = shot.get("goes_home")
    if who in S.cast and not (S.cast[who].get("beats") or {}) and not S.wall:
        c, n = S.cast[who], S.n
        a, z = (1.0, -.55), (-.1, 1.35)
        c.update(at=[*a], turn=round(action.math.degrees(action.math.atan2(z[0] - a[0], -(z[1] - a[1])))), shift=[[0, 0, 0, 0], [round(n, 3), z[0] - a[0], z[1] - a[1], 0]], looks=[[0, [-.3, 2.4, 1.4]]])
        c.pop("next", None)
        S.see += [(a[0] + .2, a[1], .05), (a[0], a[1], 1.8), (-.75, 1.9, 1.9), (-.3, 1.9, .1)]

