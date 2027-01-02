"""Do the characters really DO what is told, instead of standing next to it? (Connor, 2026-12-28: "Stop treating a character's presence in a scene as proof that the character performed the action.")

In cartoons 33 and 37, 58 of 87 shots gave the drawing step nothing to act out, and plans it couldn't carry out ("wife puts her hand on his forehead", "he rattles the locked door") were dropped without
a word: the shot kept its good marks and somebody just stood there. This module holds what action.py was missing for that:
part()      "his forehead", "own belly", "the lump": whose body, and where on it
try_it() ... more choreographies: a door that stays locked, a dial that changes its number, holding something out, clutching it, unfolding a paper, laying somebody in a tub
steps()     an action in six steps (start, initiation, movement, contact, result, end), for the planner's instruction and for whoever checks the pictures
lacks()     what a planned shot doesn't perform though the story says it happens, and why
No Claude calls."""
import math
import re

# where on a body: (side, forward, up) in metres on somebody of normal height, and how high that is on somebody else (0 feet - 1 top), with how far round from their front
PARTS = {"forehead": ((-.05, -.25, 1.55), .925, -.25), "head": ((-.13, -.12, 1.74), 1.02, -.4), "face": ((-.1, -.24, 1.42), .85, -.45), "cheek": ((-.16, -.2, 1.4), .84, -.6), "mouth": ((-.02, -.26, 1.33), .79, -.1), "ear": ((-.24, -.04, 1.46), .87, -1),
         "neck": ((-.08, -.2, 1.2), .72, -.4), "shoulder": ((.2, -.14, 1.12), .72, -.9), "arm": ((.3, -.1, .95), .6, -1), "chest": ((.04, -.29, 1.1), .67, -.2), "belly": ((-.04, -.33, .84), .5, -.15), "back": ((-.2, .16, 1.0), .62, -1), "knee": ((-.12, -.18, .42), .26, -.3), "backside": ((-.24, .2, .74), .43, -1)}
SAME = {"brow": "forehead", "temple": "forehead", "hair": "head", "scalp": "head", "skull": "head", "cheeks": "cheek", "nose": "face", "eyes": "face", "eye": "face", "lips": "mouth", "ears": "ear", "throat": "neck", "shoulders": "shoulder", "arms": "arm", "hand": "arm", "elbow": "arm", "heart": "chest",
        "stomach": "belly", "tummy": "belly", "gut": "belly", "bump": "belly", "lump": "belly", "bulge": "belly", "hoodie": "belly", "shirt": "belly", "pocket": "belly", "spine": "back", "knees": "knee", "leg": "knee", "thigh": "knee", "butt": "backside", "ass": "backside", "bottom": "backside", "buttocks": "backside", "rear": "backside"}
LABEL = re.compile(r"\b(?:name ?)?(?:tags?|badges?|labels?|stickers?)\b|\bpost-?its?\b|\bsticky notes?\b", re.I)
OWN = re.compile(r"\b(?:own|self|himself|herself|yourself|themselves|themself)\b", re.I)
ON_ONESELF = ("feel", "rub", "wipe", "scratch", "slap", "pat", "tap", "poke", "pour", "put")      # what somebody can do to their own body
TOWARDS_OTHERS = ("feel", "slap", "tap", "poke", "kiss", "tickle")      # "the forehead", with two people there: the other one's
HEADINGS = ("starts", "begins", "moves", "touches", "changes", "ends")


def part(v, who, people, cast, do=""):
    """(whose body, which part of it) for what a plan wrote as the target, or None when it isn't a part of anybody: "Gus's forehead", "own belly", "his cheek"."""
    text = " ".join(re.sub(r"[_']s?\b|_", " ", str(v or "").lower()).split())
    words = text.split()
    if not words or len(words) > 6:
        return None
    where = next((SAME.get(w, w) for w in reversed(words) if SAME.get(w, w) in PARTS), None)
    named = next((p for p in people if re.search(rf"\b{re.escape(p)}\b", text)), None)
    if OWN.search(text) and not (named and named != who):
        return (who, where) if who else None
    if not where:
        return None
    others = [c for c in cast if c != who]
    if named:
        return named, where
    return (others[0] if len(others) == 1 and (do in TOWARDS_OTHERS or re.search(r"\b(?:his|her|their)\b", text)) and not re.search(r"\byour\b", text) else who), where


# ------------------------------------------------------------------------------------------ the choreographies (called by action.direct like the ones in action.py)
def on_self(S, a, r):
    """For moves.play(): a recipe done to one's own body. Returns "on" for the hands: how the recipe's own movement goes around that spot."""
    x, y, z = PARTS.get(a.get("part") or "chest", PARTS["chest"])[0]
    c = S.cast[a["who"]]
    if (a.get("part") in (None, "belly", "chest")) and c.get("bump"):      # the lump of what is hidden there
        x, y, z = 0, -.3 - c["bump"]["r"], .86
    first = next((s["right"]["on"] for s in r["steps"] if isinstance(s.get("right"), dict) and "on" in s["right"] and s["right"]["on"][2] <= .02), [0, 0, 0])

    def on(along, high, off):
        return {"b": [round(x + (along - first[0]) * .14, 3), round(y - off * .8, 3), round(z + (high - first[1]) * .5, 3)]}
    return on


def slap_behind(S, a, t, end):
    """On one's own backside: seen from the side, the arm swings back, the palm lands there and stays (cartoon 33, shot 32)."""
    from builder import action
    who, side = a["who"], "R"
    x, y = S.at(who)
    if not S.beats(who).get("root") and not S.beats(who).get("seat"):
        S.go(who, [[0, x, y, 82], [S.n, x, y, 82]])
    at = max(t + .3, min(a.get("at") or t + .4, end - .2, S.n - .3))
    hit, off = action._b(-.25, .19, .73), action._b(-.62, .1, .84)
    S.hand(who, side, (max(0, at - .42), None), (max(.02, at - .14), off), (at, hit), (at + .16, off), (at + .32, hit), (S.n, hit))
    S.look(who, (0, "camera"))
    S.touch(at, who, side, who, at=(x - .3, y - .1, .74))
    S.see += [(x - .5, y, .3), (x + .35, y, 1.7)]


def slap_self(S, a, t, end):
    """A slap in one's own face: the arm goes far out to the side, the palm lands on the cheek, the head flies round, and the hand stays there. With the movement for somebody else the arm pointed across the room (cartoon 43)."""
    who = a["who"]
    if a.get("part") == "backside":
        return slap_behind(S, a, t, end)
    if not S.beats(who).get("root") and not S.beats(who).get("seat"):
        still(S, who, min(end, t + .2))
    if a.get("part") in ("forehead", "face"):
        return slap_brow(S, a, t, end)
    x, y, z = PARTS[a["part"] if a.get("part") in ("cheek", "head", "ear", "mouth", "neck") else "cheek"][0]
    hit = t + max(.3, min(.6, (end - t) * .4))
    rows = [(t, None), (hit - .16, {"b": [-.62, -.3, 1.45]}), (hit - .07, {"b": [-.62, -.3, 1.45]}), (hit, {"b": [x, y, z], "swing": 1})]
    if end - hit > .3:
        rows.append((end - .05, {"b": [x, y, z]}))
    S.hand(who, "R", *rows)
    S.contacts.append({"t": round(hit, 3), "who": who, "with": "R", "what": "own " + (a.get("part") or "face"), "body": [x, y, z]})
    at = S.at(who)
    S.cast[who].setdefault("shift", [[round(max(0, hit - .05), 3), 0, 0], [round(hit + .08, 3), .07, 0], [round(min(S.n, hit + .4), 3), 0, 0]])
    S.cast[who].setdefault("reel", [[round(max(0, hit - .05), 3), 0], [round(hit + .08, 3), .16], [round(min(S.n, hit + .4), 3), 0]])
    S.cast[who].setdefault("then", ["shocked", round(hit, 2)])
    S.see += [(at[0] - .62, at[1], 1.72 * S.h(who)), (at[0] + .36, at[1], .9)]


def slap_brow(S, a, t, end):
    """The flat hand comes up in front of them and claps onto the forehead: the head is knocked back, stars, and the hand stays there. From the side it looked like a salute (cartoon 54), and slowly like scratching (55)."""
    who, brow = a["who"], {"b": [-.03, -.27, 1.52 if a.get("part") == "forehead" else 1.44]}
    hit = t + max(.4, min(.8, (end - t) * .45))
    S.hand(who, "R", (t, None), (hit - .22, {"b": [-.2, -.66, 1.3]}), (hit - .1, {"b": [-.16, -.7, 1.4]}), (hit, dict(brow, swing=1)), (max(hit + .3, end - .05), brow))
    S.contacts.append({"t": round(hit, 3), "who": who, "with": "R", "what": "own " + a["part"], "body": brow["b"]})
    S.beats(who).setdefault("lean", [[round(max(0, hit - .22), 3), .1], [round(hit, 3), .06], [round(hit + .1, 3), -.3], [round(min(S.n, hit + .5), 3), -.1]])
    S.stars.append({"t": round(hit, 3), "who": who})
    S.cast[who].setdefault("then", ["shocked", round(hit, 2)])
    at = S.at(who)
    S.see += [(at[0] - .4, at[1], 1.85 * S.h(who)), (at[0] + .4, at[1], .95)]


def still(S, who, t):
    """Puts somebody who does something on the spot there from the start, turned enough to us that the hands show."""
    x, y = S.at(who)
    turn = max(-30, min(30, S.turn(who)))
    S.go(who, [[0, x, y, turn], [max(.1, t), x, y, turn]])
    return x, y


def number_before(a, say):
    """What a thermostat shows before somebody turns it: a bit less, or a bit more when it's turned down."""
    new, was = re.search(r"\d+", str(a.get("text") or "")), re.search(r"\d+", str(a.get("ends") or ""))
    if was:
        return was.group(0)
    down = re.search(r"\b(?:down|off|lower\w*|cold\w*)\b", f"{a.get('ends')} {say}", re.I)
    if not new:
        a["text"] = "62" if down else "72"
        return "72" if down else "71"
    return str(int(new.group(0)) + (4 if down else -1))


def try_it(S, a, t, end, place):
    """A door that doesn't open: hand on the handle, it's pulled and shaken two or three times, it only rattles, and they look at us."""
    from builder import acted, action
    who, to = a["who"], a["to"]
    x, y = S.wall["x"], action.WALL_Y - .09
    S.wall["open"] = 0
    if "beats" not in S.cast[who]:
        S.cast[who]["at"][0] = round(max(S.cast[who]["at"][0], x + .9), 3)
    full = S.has.get(who) or next((k for k, h in (S.cast[who].get("holds") or {}).items() if h == "both"), None)
    if full and to == "door" and acted._two_hands(full):      # both arms round a box: with the shoulder. The box hung on the door by itself (cartoon 37, shot 2)
        n, turn, side = max(2, min(3, int((end - t) / .55))), -72, x + .1
        if full not in S.objects:
            S.cast[who]["holds"].pop(full, None)
            action._add(S, action._entry({}, full, place, text=S.cast[who].get("text") or ""), {}, place)
        if not S.objects[full]["events"]:
            action._has(S, who, full)
        rows, gap = [[0, side, y - .95, turn]], (end - t) / n
        for i in range(n):
            hit = t + gap * (i + .55)
            rows += [[hit - .16, side, y - .95, turn], [hit, side, y - .3, turn], [hit + min(.2, gap * .4), side, y - .8, turn]]
            S.event("door", round(hit, 3), "hit", way=1)
            S.touch(hit, who, "seat", "door", at=(side, y, 1.1))
        S.go(who, rows)
        S.beats(who)["lean"] = [[0, 0], *[[round(t + gap * (i + .55) + d, 3), v] for i in range(n) for d, v in ((-.16, -.1), (0, .2), (.18, 0))]]
        S.look(who, (0, "camera"), (max(.1, t + gap * .3), [x, y, 1.3]), (min(S.n - .1, t + gap * .55 + .2), "camera"))
        S.see += [(x - .5, action.WALL_Y, 1.95), (x + .5, action.WALL_Y, .1), (side - .6, y - .95, 1.6), (side + .4, y - .95, .1)]
        S.shake = True
        return
    z = 1.0 if to == "door" else 1.2
    knob = (x + action.size(to)[0] / 2 - .1, y, z)
    plan = action.fit([("go", .5, .1, True), ("reach", .4, .26, False), ("pull", .9, .55, False), ("look", .5, .25, True)], end - t)
    stand, turn = (x + .66, y - .42), -112
    action._path(S, who, stand, turn, t, t + plan["reach"][0] + .06, .8)
    a0, a1 = t + plan["reach"][1], t + plan["pull"][1]
    n = max(2, min(5, round((a1 - a0) / .24)))
    keys, lean = [(t + plan["reach"][0], None), (a0, action._w(*knob))], [[round(a0, 3), 0]]
    for i in range(n):
        at = a0 + (i + .5) * (a1 - a0) / n
        keys += [(at, action._w(knob[0] + .015, knob[1] - .05, knob[2] - .02)), (a0 + (i + 1) * (a1 - a0) / n, action._w(*knob))]
        lean += [[round(at, 3), -.2], [round(a0 + (i + 1) * (a1 - a0) / n, 3), .06]]
        S.event(to, round(at, 3), "hit", way=1)
    S.hand(who, "R", *keys, *([(min(S.n, a1 + .3), None)] if "look" in plan else []))
    S.beats(who)["lean"] = lean + [[round(min(S.n, a1 + .25), 3), 0]]
    S.touch(a0, who, "R", to, at=knob), S.touch(a1 - .02, who, "R", to, at=knob)
    S.look(who, (t, list(knob)), (a1, list(knob)), (min(S.n, a1 + .3), "camera"))
    S.cast[who].setdefault("then", ["disbelief" if S.cast[who].get("mood") not in ("scared", "scream") else "shocked", round(min(a1, S.n - .3), 2)])
    S.see += [(x - action.size(to)[0] / 2, action.WALL_Y, 1.9), knob, (*stand, 1.65), (knob[0], knob[1], .55)]


def set_it(S, a, t, end, place):
    """A hand on the dial of a thermostat: it turns, and the number changes while we watch. They stand beside it, half turned to us, so neither the head nor the arm is in front of it."""
    from builder import action
    who, to = a["who"], a["to"]
    mark, half = action._surface(S, to, None, place)
    if to in S.objects:
        S.objects[to]["at"][2] = mark[2] - .06
        mark = (mark[0], S.objects[to]["at"][1] - .06, mark[2] - .06)
    k = action._side(S, who, mark[0])
    stand = (mark[0] + k * .66, mark[1] - .2)
    plan = action.fit([("go", .5, .1, True), ("reach", .35, .26, False), ("turn", .7, .4, False), ("see", .5, .3, False)], end - t, action._word(S, a, t, end - .2))
    action._path(S, who, stand, -k * 52, t, t + plan["reach"][0] + .05, .5)
    s, a0, a1 = "L" if k > 0 else "R", t + plan["reach"][1], t + plan["turn"][1]
    s = "R" if k > 0 else "L"                                       # the arm on that side
    low = (mark[0] + k * .15, mark[1] - .03, mark[2] - .15)         # from below and beside it, so the number stays free
    keys = [(t + plan["reach"][0], None), (a0, action._w(*low))]
    for i in range(1, 4):
        keys.append((a0 + (a1 - a0) * i / 3, action._w(low[0] + k * (.03 if i % 2 else 0), low[1], low[2] + (.05 if i % 2 else 0))))
    S.hand(who, s, *keys, (min(S.n, a1 + .3), None))
    S.touch(a0, who, s, to, at=low)
    if to in S.objects:
        S.event(to, a0 + (a1 - a0) * .6, "reads", text=a.get("text") or S.objects[to].get("text") or "")
    S.look(who, (t, list(mark)), (a1, list(mark)), (min(S.n, a1 + .4), "camera"))
    S.keys.append((mark, a1))
    S.see += [(mark[0] - k * .24, mark[1], mark[2] + .2), (mark[0], mark[1], mark[2] - .3), (*stand, 1.6)]


def readable(kind, hand, how):
    """A sheet somebody holds while they stand sideways still shows us its front: from the side it was a white line (cartoon 47, shots 15 and 46)."""
    return {"mode": "up", "yaw": 0, "off_by": [0, -.05, -.05]} if kind == "paper" and hand != "both" else how


def offer(S, a, t, end, place):
    """Holds something out to somebody, who sees it and doesn't take it."""
    from builder import action
    who, kind, to = a["who"], a["what"], a["to"]
    x, y = S.at(to)
    seated = (S.cast[to].get("beats") or {}).get("seat")
    if seated:
        x, y = seated["at"][:2]
    from_outside = place != "street" and who != "gus" and action.AT_DOOR.search(S.shot.get("say") or "")
    if (from_outside or S.objects[kind].get("fresh")) and S.has.get(who) != kind and kind not in S.has.values() and action.size(kind)[2] < .6:
        action._has(S, who, kind)                                   # they came to show it, and don't pick it up from the floor first
    hand, t = action._ready(S, who, kind, t, end, place, x)
    k = action._side(S, who, x)
    plan = action.fit([("go", .5, .1, True), ("out", .4, .28, False), ("hold", .6, .3, False)], end - t)
    far = .16 if hand == "both" and not seated else 0              # a cake in both hands is in the way: she leaned right into him (cartoon 69, shot 12)
    stand = (x + k * (1.0 + far if not seated else 1.25), y - (.1 if not seated else .5))
    if S.wall and S.wall["kind"] == "door" and from_outside and not seated:      # in the open door from the start, the other one inside (cartoon 55, shot 6: Gus hid the boss)
        stand, S.wall["open"] = (S.wall["x"], action.WALL_Y - .12), 82
        x, y, k = round(S.wall["x"] + .95, 3), round(action.WALL_Y - .62, 3), -1
        S.cast[to]["at"], S.cast[who]["at"] = [x, y], list(stand)
        S.see += [(S.wall["x"] - .5, action.WALL_Y, 2.05), (S.wall["x"], action.WALL_Y, .1)]
    at, low = t + plan["out"][1], .92 if seated else (.94 if kind in ("paper", "notice") else 1.12) if not far else round(1.06 * S.h(who), 3)      # a sheet stands up from the hand: at 1.12 it was in front of both faces (scoreboard 7, cartoon 33, shot 38)
    S.beats(who)
    if S.cast[who]["does"] == "kneel" and abs(S.at(who)[0] - x) < 1.5:      # on their knees they beg from where they are (cartoon 48, shot 28)
        stand, low = S.at(who), .98
        S.go(who, [[0, *stand, action._yaw(stand, (x, y), 50)]])
    else:
        action._path(S, who, stand, action._yaw(stand, (x, y), 66 if kind not in ("paper", "notice") else 48), t, t + plan["out"][0] + .05, .6)
    p = (x + k * (.5 + far), y - .22 - (.3 if seated else 0), low)
    if kind in ("paper", "notice") and not seated and low != .98:   # a sheet with words on it is for us as well: at the belly, clear of both faces (scoreboard 9, cartoon 33, shot 38)
        p = (p[0], p[1] - .06, .8)
    if low == .98:
        p = (stand[0] - k * .36, stand[1] - .3, low)
    for i, s in enumerate(("R", "L") if hand == "both" else (hand,)):
        q = (p[0], p[1] + (0 if hand != "both" else (.13 if i else -.13)), p[2])
        S.hand(who, s, (t + plan["out"][0], action._b(*(action._grip(S, who, kind, "R")[2].get(s) or action.HOLD_AT[s]))), (at, action._w(*q)), (at + .2, action._w(q[0] - k * .06, q[1], q[2] + .03)), (S.n, action._w(q[0], q[1], q[2])))
    if kind == "paper":
        S.event(kind, max(.01, t + plan["out"][0]), "held", by=who, hand=hand, **readable(kind, hand, {}))
    S.touch(at, who, "R" if hand == "both" else hand, kind, at=(p[0], p[1] + (-.13 if hand == "both" else 0), p[2]))
    if "beats" not in S.cast[to]:
        S.cast[to]["turn"] = k * 40
        S.cast[to]["looks"] = [[0, [*stand, 1.4]], [round(at, 2), list(p)]]
        S.cast[to].setdefault("then", ["disbelief", round(at, 2)])
    S.look(who, (t, [x, y, 1.45]), (at, [x, y, 1.45]))
    lies = "beats" not in S.cast[to] and S.cast[to]["does"] in ("fall", "sleep", "trip", "collapse")
    S.see += [(x - k * .2, y, 1.65 if not seated else 1.35), (*stand, 1.65), (p[0], p[1], .7)] + ([(x - .95, y, .1), (x + .95, y, .1)] if lies else [])      # all of somebody who lies there, the face first


def scatter(S, a, t, end):
    """Money that is lost goes bill by bill, out of the hand or the pocket, so it's seen going and not only lying there (ChatGPT's audit of cartoon 47, shots 7 and 45)."""
    from builder import action
    who, kind = a["who"], a["what"]
    o, (x, y) = S.objects[kind], S.at(who)
    if "root" not in S.beats(who) and "seat" not in S.beats(who):
        S.go(who, [[0, x, y, 0]])
    seat, away = S.beats(who).get("seat"), "fl" in str(a.get("ends"))
    if seat:
        x, y = seat["at"][:2]
    pocket = "pocket" in str(a.get("ends"))
    go = max(.12, min(t + (action._word(S, a, t, end - .7) or .3) - .15, S.n - 1.0))
    many, last = 9, max(go + .5, S.n - .75)
    from_ = (x - .27, y - .26, (seat["at"][2] + .2) if seat else .84) if pocket else (x - .3, y - .5, 1.16 + (.05 if seat else 0))
    tv = next((q["at"] for q in (*S.objects.values(), *S.props) if re.search(r"\b(?:tv|screen|television)\b", q["kind"])), None) if away else None
    S.objects[kind]["events"], first = [], None
    if not pocket:                                                  # a fistful, held up, that gets thinner and is gone
        action._has(S, who, kind)
        S.hand(who, "R", (0, action._b(-.3, -.42, 1.12)), (round(go, 3), action._b(-.3, -.42, 1.12)), (round(last, 3), action._b(-.34, -.44, 1.2)), (round(min(S.n, last + .2), 3), action._b(-.42, -.4, 1.12)))
        S.hand(who, "L", (round(go + .1, 3), None), (round(go + .4, 3), action._b(-.02, -.5, 1.45)), (round(go + .65, 3), action._b(.24, -.5, 1.2)), (round(min(S.n, go + .95), 3), action._b(-.05, -.5, 1.5)), (S.n, action._b(.3, -.42, 1.1)))
        S.event(kind, round(go, 3), "bite", left=.7), S.event(kind, round((go + last) / 2, 3), "bite", left=.4), S.event(kind, round(last, 3), "bite", left=0)
    else:                                                           # he grabs at the pocket and can't stop it
        S.hand(who, "R", (0, None), (round(go, 3), None), (round(go + .3, 3), action._w(from_[0] - .12, from_[1] - .1, from_[2] + .1)), (S.n, action._w(from_[0] - .14, from_[1] - .1, from_[2] + .14)))
        o["at"], o["size"] = [0, 5, -3], .01                        # the one of the plan is these single ones
    S.has.pop(who, None)
    size = 1.5
    for i in range(many):
        t0 = go + (last - go) * i / (many - 1)
        spread = (-.75, -.35, -1.0, -.1, -.6, .15, -.9, -.3, -.5)[i]
        if away:                                                    # into the screen, or up and out of the picture
            to = (tv[0] + .16 * ((i % 3) - 1), min(tv[1] - .12, y + .5), tv[2] + 1.0 + .14 * (i % 2)) if tv else (x + spread * 1.3, y - .2, 3.3)
            mid = ((from_[0] + to[0]) / 2 - .15, (from_[1] + to[1]) / 2 - .35, max(from_[2], to[2] if tv else 1.9) + .25 + .1 * (i % 3))
            path = [[0, *from_, 0], [t0, *from_, 0], [t0 + .28, *mid, .8 * (-1) ** i], [t0 + .6, *to, -.4 * (-1) ** i], [S.n + 1, *to, 0]]
            sizes = [[0, .0001], [t0, .0001], [t0 + .06, 1], [t0 + .5, 1], [t0 + .62, .0001 if tv else 1], [S.n + 1, .0001 if tv else 1]]
        else:
            floor = (x + spread * .9, y - .55 - .12 * (i % 3), .02 + action._snow(S))
            out = (from_[0] - .16, from_[1] - .16, from_[2] + .08) if pocket else (from_[0] - .1, from_[1] - .1, from_[2] + .12)
            path = [[0, *from_, 0], [t0, *from_, 0], [t0 + .16, *out, .5], [t0 + .42, (out[0] + floor[0]) / 2, floor[1], out[2] * .55, -.6], [t0 + .7, *floor, 0], [S.n + 1, *floor, 0]]
            sizes = [[0, .0001], [t0, .0001], [t0 + .08, 1], [S.n + 1, 1]]
        S.loose.append({"kind": kind, "at": [round(v, 3) for v in from_], "size": size, **({"color": o["color"]} if o.get("color") else {}), "events": [{"t": 0, "do": "drive", "lean": .95 if away else .45, "yaw": .5 * (-1) ** i,
                        "path": [[round(v, 3) for v in p] for p in path], "sizes": [[round(v, 4) for v in p] for p in sizes]}]})
    S.contacts.append({"t": round(go + .32, 3), "who": who, "with": "R", "what": kind, "at": None, "own": True})
    S.look(who, (0, "camera"), (go + .1, list(from_)), (go + .7, list(tv[:2]) + [tv[2] + 1] if tv else [x - .4, y - .7, 2.4 if away else .1]), *([] if away else [(min(S.n, last + .3), "camera")]))      # after what is gone
    S.cast[who]["then"] = ["shocked" if S.cast[who].get("mood") != "sad" else "sad", round(go + .2, 2)]
    S.see += [(x - .75, y, .9), (x + .4, y, 1.0), (x, y, 1.72 * S.h(who) if not seat else seat["at"][2] + 1.0)] + ([(tv[0], tv[1], tv[2] + 1)] if tv else [] if away else [(x - .6, y - .6, 0)])
    S.keys += [(from_, go + .1)]


def clutch(S, a, t, end, place):
    """Presses what they hold to the chest with both arms."""
    from builder import action
    who, kind = a["who"], a["what"]
    if kind == "boxes" and (S.objects[kind].get("fresh") or ((a.get("from") or {}).get(kind) or {}).get("new")):         # a stack that fits in two arms, there from the start: twice her size it stood in front of her (scoreboard 12, cartoon 38, shot 10)
        S.objects[kind]["size"] = min(S.objects[kind]["size"], .9)
        action._has(S, who, kind)
    hand, t = action._ready(S, who, kind, t, end, place, S.at(who)[0])
    x, y = still(S, who, t + .2) if not (S.beats(who).get("root")) else S.at(who)
    w, d, h, mid = (v * S.objects[kind]["size"] for v in action.size(kind))
    at, wide, out = t + max(.25, (end - t) * .35), min(.2, max(.09, w / 2)), -.3 - d * .5
    S.event(kind, t + .05, "held", by=who, hand="both", mode="up", off_by=[0, .02, -mid])
    big = h >= .3                                                   # a suitcase, a parcel: up to the chest, both arms around it, rocked like a baby (cartoon 71, shots 8 and 18: he only carried it in front of the belly)
    for s, k in (("R", -1), ("L", 1)):
        z = (max(.9, min(1.2, (1.17 if h > .45 else 1.3) * S.h(who) - h / 2)) if big else 1.2 * S.h(who) if h < .3 and w < .3 else 1.0) + .05 * k      # its top under the chin, the handle of a suitcase too: the face stays free
        z -= .16 if big and (S.beats(who).get("seat") or {}).get("kind") == "sit" else 0      # the knees are in the way of nothing, and a pillow was before the face (cartoon 74, shot 29)
        grip = wide * .4 if big else wide
        rock = lambda i: .07 * (1 if i % 2 else -1) if big else 0   # noqa: E731
        every = .34 if big else .22
        S.hand(who, s, (t + .05, action._b(k * wide, -.4, .95)), (at, action._b(k * grip, out, z)), *[(at + every * i, action._b(k * (grip - .015 * (i % 2)) + rock(i), out + .025 * (i % 2), z + abs(rock(i)) * .3)) for i in range(1, 1 + max(1, int((S.n - at) / every)))])
    S.beats(who)["lean"] = [[round(t, 3), 0], [round(at, 3), .2], [S.n, .16]]
    if big:
        S.look(who, (t, "camera"), (at, [x, y - .4, 1.0]), (min(S.n, at + .9), "camera"))
    S.contacts.append({"t": round(at, 3), "who": who, "with": "both", "what": kind, "at": None, "own": True})
    S.see += [(x - max(.35, w / 2 + .18), y, 1.65 * S.h(who)), (x + max(.35, w / 2 + .18), y, .75)]


def unfold(S, a, t, end, place):
    """A folded sheet comes open between both hands, and what is on it can be read."""
    from builder import action
    who, kind = a["who"], a["what"]
    if S.objects[kind].get("fresh") and kind not in S.has.values() and who not in S.has:      # he came with it: he bent down for it to the pavement (cartoon 54, shot 4)
        action._has(S, who, kind)
    _, t = action._ready(S, who, kind, t, end, place, S.at(who)[0])
    x, y = S.at(who)
    S.go(who, [[round(max(0, t - .02), 3), x, y, max(-20, min(20, S.turn(who)))], [round(t + .15, 3), x, y, 0]])
    at = t + max(.35, min(.8, (end - t) * .45))
    o = S.objects[kind]
    words, o["text"], o["size"] = a.get("text") or o.get("text") or "", "", max(o["size"], 1.05)
    wide, mid = action.size(kind)[0] * o["size"] / 2, action.size(kind)[3] * o["size"]
    S.event(kind, t + .03, "held", by=who, hand="both", mode="up", yaw=0, off_by=[0, -.04, -mid])
    S.event(kind, at - .3, "unfold", secs=.3)
    if words:                                                       # it can't be read before
        S.event(kind, at - .28, "reads", text=words)
    for s, k in (("R", -1), ("L", 1)):
        S.hand(who, s, (t + .03, action._b(k * .1, -.4, 1.0)), (at - .3, action._b(k * .1, -.42, .92)), (at, action._b(k * (wide + .02), -.46, .84)), (S.n, action._b(k * (wide + .02), -.46, .84)))
    S.contacts.append({"t": round(min(S.n - .05, at + .1), 3), "who": who, "with": "both", "what": kind, "at": None, "own": True})
    S.look(who, (t, [x, y - .5, 1.05]), (at + .15, [x, y - .5, 1.05]), (min(S.n, at + .5), "camera"))
    S.keys.append(((x, y - .46, .94), min(S.n, at + .2)))
    S.see += [(x - wide - .1, y - .4, 1.72 * S.h(who)), (x + wide + .1, y - .4, .78)]


def lay(S, a, t, end, place):
    """Somebody is put into a bathtub or a bed by somebody else, whose hands go down with them."""
    from builder import action
    who, to, into = a["who"], a["to"], a["what"]
    base = S.objects[into]["at"] if into in S.objects else action.FURNITURE.get(place, {}).get(into, (0, 0, 0))
    wide = action.size(into)[0]
    stand = (base[0] + .36, base[1] - .74)                          # at the feet end: nobody's face is behind their back
    action.sit(S, {"who": to, "do": "lie", "to": into, "kept": True, "ends": ""}, 0, 0, place)
    seat = S.beats(to).get("seat")
    if not seat:                                                    # a bed: they lie in it, and the other one tucks them in
        S.cast[who]["at"], S.cast[who]["turn"] = [round(base[0] + .3, 3), round(base[1] + .8, 3)], 0
        S.cast[who]["does"] = "reach"
        return
    way = -1 if seat_turn(S, to) < 0 else 1                         # which end their feet are at
    stand = (base[0] + way * .36, stand[1])
    down = t + max(.45, min(end - t - .3, (end - t) * .6))
    sx, sy, sz = seat["at"]
    S.beats(to)["root"] = [[0, sx, sy, seat_turn(S, to)]]
    seat.update(t=0, drop=[round(t + .1, 3), round(down, 3), .62])  # comes down from the other one's arms
    S.go(who, [[0, *stand, way * -112], [round(down, 3), *stand, way * -112]])
    for s, q in (("R" if way > 0 else "L", (way * .1, -.06, .5)), ("L" if way > 0 else "R", (way * .42, -.24, .3))):     # one hand at their side, one under the knees, all the way down
        up, low = action._w(sx + q[0], sy + q[1], sz + q[2] + .62), action._w(sx + q[0], sy + q[1] - .04, sz + q[2])
        S.hand(who, s, (0, up), (t + .1, up), (down, low), (min(S.n, down + .35), action._w(stand[0] - way * .4, stand[1] - .1, 1.0)))
    S.contacts.append({"t": round(min(S.n - .05, down), 3), "who": to, "with": "seat", "what": into, "at": None, "own": True})
    S.look(who, (0, [sx, sy, 1.0]))
    for i, (w, o) in enumerate((w, o) for w, o in S.cast.items() if w not in (who, to) and not {"root", "seat", "ride"} & set(o.get("beats") or {})):      # who watches stands past the far end of it, not before the two it's about
        o["at"], o["turn"] = [round(base[0] + way * (wide / 2 + .45 + .5 * i), 3), round(base[1] - .35, 3)], way * -50
    S.see += [(*stand, 1.65), (sx, sy, 1.75), (base[0] - wide / 2, base[1], .1), (base[0] + wide / 2, base[1], .4)]


def plant(S, a, t, end, place):
    """A sign on its post goes into the ground: both hands on top of the board, two hard shoves, it stands, and the hands are dusted off (cartoon 38: she sold her house and only stood beside the sign)."""
    from builder import action
    who, kind = a["who"], a["what"]
    o = S.objects[kind]
    o["size"], o["rot"] = PLANTED, [0, 0, 0]
    o["text"] = a.get("text") or o["text"] or ("FOR SALE" if re.search(r"\bs(?:ale|ell|old)\w*\b", S.shot.get("say") or "", re.I) else "")
    S.has.pop(who, None)
    o["events"] = [e for e in o["events"] if e["do"] != "held"]
    x, y = S.at(who)
    k = 1 if x <= .1 else -1
    spot = (max(-.75, min(.75, x + k * .6)), LAWN if place == "street" else min(y, .3) - .1)
    stand, turn = (spot[0] - k * .68, spot[1] - .1), k * 48      # beside the board and a little nearer to us: it covered her mouth (scoreboard 7, cartoon 38, shot 29)
    S.go(who, [[0, *stand, turn], [round(t + .1, 3), *stand, turn]])
    plan = action.fit([("aim", .5, .15, True), ("shove", .9, .6, False), ("dust", .9, .3, True)], end - t, action._word(S, a, t, end))
    a0, a1 = t + plan["shove"][0], t + plan["shove"][1]
    top = action.size(kind)[2] * PLANTED
    downs = [(0, .2), (a0 + .06, .2), (a0 + (a1 - a0) * .4, .02), (a0 + (a1 - a0) * .62, .05), (a1, -.16)]      # up, first shove, up on the toes, second shove
    o["at"] = [round(spot[0], 3), round(spot[1], 3), .2]
    for (_, was), (at, z) in zip(downs, downs[1:]):
        if was != z:
            S.event(kind, max(.02, at - .14), "rest", at=[round(spot[0], 3), round(spot[1], 3), z], rot=[0, 0, 0])
    done = plan.get("dust", (0, 0))[0] and t + plan["dust"][0]
    for s, along in (("R", .3 if k > 0 else .06), ("L", .06 if k > 0 else .3)):
        spot_ = lambda z: action._w(spot[0] - k * along, spot[1] - .01, z + top)      # noqa: E731
        S.hand(who, s, *[(max(0, at - (.06 if z != was else 0)), spot_(z)) for (_, was), (at, z) in zip([downs[0], *downs], downs)])
        if done:                                                    # two claps
            w = -1 if s == "R" else 1
            S.hand(who, s, *[(done + .22 + .13 * i, action._b(w * (.04 if i % 2 else .13), -.4, 1.05 + (.05 * w if i % 2 else 0))) for i in range(5)], *([(done + .95, None)] if done + 1 < S.n else []))
    S.beats(who)["lean"] = [[0, .05], [round(a0, 3), 0], [round(a0 + (a1 - a0) * .4, 3), .3], [round(a0 + (a1 - a0) * .62, 3), .1], [round(a1, 3), .42], [round(min(S.n, a1 + .4), 3), 0]]
    S.touch(a1 - .03, who, "both", kind, at=(spot[0] - k * .18, spot[1] - .01, top - .16))
    S.look(who, (0, [*spot, top]), (a1, [*spot, .4]), (min(S.n, a1 + .3), "camera"))
    S.keys.append(((*spot, .68 * PLANTED - .16), S.n))
    S.see += [(spot[0] + k * .45, spot[1], top + .1), (spot[0], spot[1], .02), (*stand, 1.7 * S.h(who)), (stand[0] - k * .3, stand[1], .9)]


def stroke(S, a, t, end, place):
    """Down on the knees, both palms flat on the floor, and over it, slowly."""
    from builder import action
    who = a["who"]
    c = S.cast[who]
    turn = max(-35, min(35, S.turn(who))) if abs(S.turn(who)) > 12 else 28      # half from the side: the hands and the floor show, and the face too
    if "beats" not in c:
        c.update(does="kneel", turn=turn)
        c.pop("next", None)
    x, y = S.at(who)
    r = math.radians(turn)
    at = lambda side, fwd: action._w(x + math.cos(r) * side + math.sin(r) * fwd, y + math.sin(r) * side - math.cos(r) * fwd, .05)      # noqa: E731
    down = t + max(.4, min(.7, (end - t) * .35))
    for s, w in (("R", -.17), ("L", .17)):
        n = max(1, int((S.n - down) / .4))
        S.hand(who, s, (t + .12, None), (down, at(w, .42)), *[(down + .4 * i, at(w * (1.7 if i % 2 else 1), .47 if (i % 2) == (s == "R") else .37)) for i in range(1, n + 1)])
    S.beats(who)["lean"] = [[round(t + .1, 3), 0], [round(down, 3), 1.0], [S.n, 1.0]]
    S.touch(down + .03, who, "R", "floor", at=at(-.17, .42)["w"])
    S.look(who, (t, [x + math.sin(r) * .6, y - math.cos(r) * .6, .1]), (min(S.n, down + .7), "camera"))
    S.keys.append(((x + math.sin(r) * .5, y - math.cos(r) * .5, .06), S.n))
    S.see += [(x - .4, y, 1.3), (x + .45, y, 1.3), (x + math.sin(r) * .7, y - math.cos(r) * .7, .02)]


def eat(S, a, t, end, place):
    """Something goes into a mouth, bite by bite, until it's gone; or a drink is emptied. Their own mouth, or somebody else's who is fed (cartoon 38: "cookie to his mouth" ended on top of his head)."""
    from builder import action, meals
    who, kind, to = a["who"], a["what"], a.get("to") if a.get("to") in S.cast else a["who"]
    o = S.objects[kind]
    if action.size(kind)[0] < .3 and action.size(kind)[2] < .15:
        o["size"] = max(o["size"], 1.5)                             # a cookie can't be seen on a phone otherwise
    if kind == "glass":
        o["size"] = max(o["size"], 1.35)
    has = S.has.get(who) or next((k for k in S.cast[who].get("holds") or {} if k in ("notice", "paper", "sign")), None)
    if has in ("notice", "paper", "sign") and to == who and has not in S.objects:
        c = S.cast[who]
        c["holds"].pop(has)
        action._add(S, action._entry({}, has, place, text=c.get("text") or ""), {}, place)
        S.has[who] = has
    if to == who and has in ("notice", "paper", "sign") and has != kind and has in S.objects and action._grip(S, who, kind, "R")[0] != "both":      # the page goes to the other hand: it swung over his face with every bite (cartoon 62, shot 3)
        _, how, rest = action._grip(S, who, has, "L")
        S.objects[has]["events"] = []
        S.event(has, 0, "held", by=who, hand="L", **dict(how, off_by=[.0, -.05, -.3], mode="up", yaw=0))
        S.hand(who, "L", (0, action._b(.2, -.4, .84)), (S.n, action._b(.2, -.4, .84)))
        S.see.append((S.at(who)[0] + .5, S.at(who)[1] - .4, .6))
        S.has.pop(who)
        action._has(S, who, kind)
    if S.has.get(who) != kind:
        if kind not in S.has.values() and (o.get("fresh") or end - t < 2.0 or o["at"][2] < .1):      # nobody eats from under the table (cartoon 48, shot 2)
            action._has(S, who, kind)
        else:
            _, t = action._ready(S, who, kind, t, end, place, S.at(who)[0])
    wide, deep, high, mid = (v * o["size"] for v in action.size(kind))
    hand, _, rest = action._grip(S, who, kind, "R")
    if to == who:
        if not S.beats(who).get("root") and not S.beats(who).get("seat"):      # to us: turned to whoever watches, the food was in front of her face (cartoon 69, shot 15)
            S.cast[who]["turn"] = max(-12, min(12, S.turn(who)))
        x, y = still(S, who, t + .2)
        h = S.h(who)
        up = 1.35 - high * .85 if kind in ("glass", "bottle") and hand != "both" else 1.3 if hand != "both" else 1.32 - wide * .5 * .81 if kind == "pizza" else 1.38 - (high - mid) * .8 if kind in FOOD else 1.3      # the edge they bite in is at the mouth, the rest under the chin
        goal = lambda q, out: action._b(q - .02, -.36 - out - (deep / 2 if hand == "both" and kind != "pizza" else .1 if kind == "pizza" else 0), (up - out * .7) * h)      # noqa: E731
        sides = {"R": -min(.2, wide / 2), "L": min(.2, wide / 2)} if hand == "both" else {"R": 0}
        if kind == "pizza slice":                                  # the tip goes in, and each bite brings the crust nearer
            goal = lambda q, out: action._b(.05 - wide * q - out, -.27 - out * .3, (1.34 - out * .6) * h)      # noqa: E731
        S.see += [(x - .42, y, 1.95 * h), (x + .42, y, .8)]
    else:
        x, y = S.at(to)
        k, h = action._side(S, who, x) if kind != "pizza slice" else -1, S.h(to)      # a slice's tip points to the right, so that's where the mouth is
        stand = (x + k * .56, y - .16)
        action._path(S, who, stand, k * -70, t, t + .3, .7)
        S.go(to, [[0, x, y, k * 14]])
        goal = lambda q, out: action._w(x + k * (.1 + out), y - .36 + q, (1.3 - out * .5) * h)      # noqa: E731
        sides = {"R": -min(.16, wide / 2), "L": min(.16, wide / 2)} if hand == "both" else {"R": 0}
        if kind == "pizza slice":
            reach = lambda q: wide * q - .04      # noqa: E731
            goal = lambda q, out: action._w(x - reach(q) - out, y - .3, (1.33 - out * .5) * h)      # noqa: E731
        S.look(to, (0, [*stand, 1.3]), (min(S.n, end), "camera"))
        S.see += [(x, y, 1.9 * h), (*stand, 1.7 * S.h(who)), (x, y, .8)]
    first, n = t + max(.25, min(.55, (end - t) * .3)), max(1, min(4, int((end - t - .3) / .42)))
    had, leaves = o.get("left", 1), a.get("leaves", 0)              # meals.py: a bite leaves the rest of it
    n = 1 if a.get("one") else n
    gap = max(.2, (end - .12 - first) / n)
    bites = [first + gap * i for i in range(n)]
    for s, q in sides.items():
        keys = [(t + .04, action._b(*rest[s]))]
        for i, at in enumerate(bites):
            q = had - (had - leaves) * i / n if kind == "pizza slice" else q
            keys += [(at, goal(q, 0)), (at + gap * .25, goal(q, .01)), *([(at + gap * .62, goal(q, .16))] if i < n - 1 else [])]
        if a.get("one") and to != who:                              # and it stays at the other one's mouth
            S.hand(who, s, *keys, (S.n, goal(leaves if kind == "pizza slice" else q, .03)))
        elif a.get("hangs"):
            S.hand(who, s, *keys, (min(S.n, bites[-1] + .35), None))
        else:
            S.hand(who, s, *keys, (min(S.n, bites[-1] + .5), action._b(*rest[s])))
    if hand != "both":
        S.event(kind, max(.01, t + .02), "held", by=who, hand="R", **({"mode": "up", "off_by": [0, -.03, .02]} if kind != "pizza slice" else action._grip(S, who, kind, "R")[1]))
    if kind in FOOD:
        for i, at in enumerate(bites):
            S.event(kind, at + .08, "bite", left=round(max(0, had - (had - leaves) * (i + 1) / n), 3), mouth=to)
    if a.get("hangs"):                                              # he lets go, and there it hangs
        S.event(kind, round(bites[-1] + .12, 3), "worn", by=to, at="mouth", roll=meals.roll(S, to))
    if kind in FOOD:
        S.cast[to]["chews"] = [round(bites[0] + .1, 3), round(S.n, 3)]
    if to == who:
        S.beats(who)["lean"] = [[round(t, 3), 0], *[r for at in bites for r in ([round(at, 3), .16], [round(at + gap * .5, 3), .04])]]
    S.contacts.append({"t": round(bites[0] + .03, 3), "who": who, "with": "R", "what": kind, "at": None, "own": True})
    S.keys.append(((x, y - .3, 1.3 * h), bites[0]))
    S.look(who, (0, "camera"))
    if kind in FOOD and (not leaves or a.get("hangs")):
        S.has.pop(who, None)


def seat_turn(S, who):
    b = (S.cast[who].get("beats") or {}).get("root")
    return b[-1][3] if b else 80


def jump_off(S, a, t, end, place):
    """Off the roof: a run-up to the edge, a leap with the arms up, down past the wall, flat on the lawn."""
    who, c = a["who"], S.cast[a["who"]]
    x, y = max(-.6, min(.9, S.at(who)[0])), -.45
    lawn, far = -3.3, -2.0
    off = t + max(.25, min(end - t - 1.0, a["at"] - t if a.get("at") is not None else (end - t) * .3))
    hit = min(S.n - .15, off + .62)
    for k in ("beats", "next", "holds", "on", "bed", "z"):
        c.pop(k, None)
    c.update(at=[round(x, 3), y], turn=25, does="fall", late=round(max(0, hit - .12), 3), down=False, lift=0, then=["scream", round(off, 2)])
    c["shift"] = [[0, 0, .3, 0], [round(off - .12, 3), 0, -.35, 0], [round(off + .12, 3), 0, -.8, .4], [round(off + .3, 3), 0, -1.15, -.5], [round(hit, 3), 0, far - y, lawn], [round(hit + .1, 3), 0, far - y, lawn + .18], [round(hit + .2, 3), 0, far - y, lawn], [round(S.n + .1, 3), 0, far - y, lawn]]
    S.shake = True
    S.blasts.append({"t": round(hit, 3), "at": [round(x, 3), far, lawn + .05], "dust": .7})
    S.contacts.append({"t": round(min(S.n - .05, hit + .12), 3), "who": who, "with": "seat", "what": "lawn", "at": None, "own": True})
    S.see += [(x - .9, y, 2.0), (x + .9, y, 1.7), (x - .9, far, lawn), (x + .9, far, lawn)]


HIDDEN = re.compile(r"\b(?:hid(?:e|es|den|ing)?|behind|bulge|peek\w*|shoes?)\b", re.I)
QUIET_THERE = ("stand", "hold", "duck down", "sit", "look around", "shiver", "hips", "kneel", "sneak", "tremble")      # what somebody who hides can do without coming out
WEAK = ("table", "chair", "stool", "boxes", "pizza boxes", "cake", "parcel", "printer", "tv")      # break under somebody
FALLS_ON = {"floor": 0, "ground": 0, "table": .39, "couch": .5, "bed": .5, "chair": .5, "stool": .5, "boxes": .8, "pizza boxes": .5, "printer": .9, "tv": .7, "parcel": .3, "cake": .2, "cone": .2, "counter": .92}


def hide_behind(S, a, t, end, place):
    """Somebody steps behind a thing and is gone: behind a curtain only the shoes show, behind a low thing the top of the head. "by" pushes them there."""
    from builder import action
    who, to, by = a["who"], a["to"], a.get("by") if a.get("by") in S.cast else None
    if to == "curtain" and not S.wall:
        return
    if to == "curtain":
        x, y = S.wall["x"], .2
        S.objects[to]["at"], S.objects[to]["events"] = [x, y, 0], []
        goal, wide, high = (x + .12, y + .43), .8, 2.2
    elif to in ("door", "wall", "window"):
        return
    else:
        (x, y, _), wide = action._surface(S, to, None, place)
        _, deep, high, _ = (v * (S.objects[to]["size"] if to in S.objects else 1) for v in action.size(to))
        room = 1.45 - (y + deep) if place != "street" else 9
        goal = (x, y + deep + .3) if room > .3 else (x + (wide + .32) * (-1 if x > 0 else 1), y + deep * .7)      # it stands at the wall: beside it, half behind
    k = -1 if S.at(who)[0] <= x else 1
    low = high < 1.3
    if a.get("kept"):
        S.go(who, [[0, *goal, 0]])
    else:
        at = t + max(.45, min(1.1, (end - t) * .5))
        side = (x + k * (wide + .3), y - .3)
        S.go(who, [[0, *side, -k * 60], [round(t + .1, 3), *side, -k * 60], [round(at - .1, 3), x + k * (wide + .12), goal[1], -k * 80], [round(at + .22, 3), *goal, 0]])
        S.contacts.append({"t": round(min(S.n - .05, at + .22), 3), "who": who, "with": "seat", "what": to, "at": None, "own": True})
        if by:                                                      # both hands on their back, and then a grin beside it
            stand = (x + k * (wide + .75), y - .35)
            S.go(by, [[0, *stand, -k * 70], [round(at + .1, 3), stand[0] - k * .3, stand[1] + .05, -k * 70], [round(min(S.n, at + .5), 3), stand[0], stand[1], -k * 20]])
            for s, z in (("R", 1.2), ("L", 1.1)):
                S.hand(by, s, (t, None), (t + .2, action._b(-.1 if s == "R" else .1, -.45, z)), (round(at + .1, 3), action._b(-.1 if s == "R" else .1, -.55, z)), (round(min(S.n, at + .45), 3), None))
            S.look(by, (0, [x, y, 1.3]), (round(min(S.n, at + .5), 3), "camera"))
            S.see += [(stand[0] + k * .3, stand[1], 1.75)]
    if low:                                                         # crouched: hair and eyes above it
        S.cast[who]["shift"] = [[0, 0, 0, 0 if not a.get("kept") else -(1.62 * S.h(who) - high)], *([[round(at + .1, 3), 0, 0, 0], [round(at + .4, 3), 0, 0, -(1.62 * S.h(who) - high)]] if not a.get("kept") else []), [round(S.n + .2, 3), 0, 0, -(1.62 * S.h(who) - high)]]
    S.look(who, (0, "camera"))
    taken = [S.at(by)[0]] if by else []
    for w, c in S.cast.items():                                     # nobody else stands in there or in front of it, or in front of each other
        if w in (who, by) or "beats" in c:
            continue
        spots = sorted((x + q * (wide + d) for q in (1, -1) for d in (.45, 1.15)), key=lambda v: (abs(v - c["at"][0]) > 1.6, abs(v - x), abs(v - c["at"][0])))
        c["at"] = [round(next((v for v in spots if all(abs(v - u) > .6 for u in taken)), spots[-1]), 3), round(min(c["at"][1], y - .25), 3)]
        taken.append(c["at"][0])
    S.see += [(x - wide, y, min(2.3, high + .1)), (x + wide, y, .02)]


def fall_onto(S, a, t, end, place):
    """They topple backwards onto a thing: up off their feet, down on it, and a weak one breaks under them."""
    from builder import action
    if a["to"] in (None, "floor", "ground") and re.search(r"\b(?:on|onto) (?:his|her|your|their) (?:\w+ )?(?:backside|butt|bottom|ass|rear|bum)\b", str(S.shot.get("deed") or ""), re.I) and S.n > .7:
        who, hit = a["who"], round(min(S.n * .45, .45), 3)          # he lay on his side (cartoon 80, shot 9)
        action.sit(S, {"who": who, "do": "sit", "to": "floor", "kept": True, "ends": ""}, 0, S.n, place)
        seat = S.beats(who).get("seat")
        if seat:
            seat["drop"] = [.05, hit, 1.1]
            S.cast[who]["then"] = ["shocked", hit]
            S.shake = True
            S.contacts.append({"t": hit, "who": who, "with": "seat", "what": "floor", "at": None, "own": True})
            S.see.append((*S.at(who), 2.2))
            return
    who, to = a["who"], a["to"]
    if to in S.objects:
        o = S.objects[to]
        x, y = o["at"][0], o["at"][1]
        if abs(x) > .7 and to in action.MOVABLE + ("chair", "stool", "boxes") and size_of(to)[1] < 1:       # in the middle of the picture
            o["at"] = [round(.45 if x > 0 else -.45, 3), min(y, -.1), 0]
            x, y = o["at"][:2]
    else:
        (x, y, _), _ = action._surface(S, to, None, place)
        y += size_of(to)[1] / 2
    if to == "chair" and to in S.objects:
        return through_chair(S, a, t, end, place)
    h, c = FALLS_ON.get(to, .4), S.cast[who]
    breaks = to in S.objects and to in WEAK
    k = -1 if S.at(who)[0] <= x else 1
    hit = t + max(.5, min(end - t - .4, a["at"] - t if a.get("at") is not None else (end - t) * .5))
    for q in ("beats", "next", "bed"):
        c.pop(q, None)
    c.update(at=[round(x, 3), round(y - .05, 3)], turn=12 * k, does="fall", late=round(max(0, hit - .25), 3), down=False, lift=0, then=["scream", round(max(0, hit - .3), 2)])
    down = .06 if breaks else h
    c["shift"] = [[0, k * 1.15, -.1, 0], [round(max(.02, hit - .5), 3), k * 1.0, -.1, 0], [round(hit - .2, 3), k * .5, 0, h + .3], [round(hit, 3), 0, 0, h], [round(hit + .12, 3), 0, 0, down], [round(S.n + .1, 3), 0, 0, down]]
    from builder import moves
    moves.limp(S, c, k, hit, h, down)
    if to in S.objects:
        S.event(to, round(hit, 3), "break" if breaks else "hit", way=-k)
    for i, q in enumerate(q for w, q in S.cast.items() if w != who and "beats" not in q):      # the others are on the far side, nobody in between
        q["at"], q["turn"] = [round(x - k * ((1.2 if h else 1.5) + .62 * i), 3), round(max(.2, y + .3), 3)], k * 35
    S.shake = True
    S.contacts.append({"t": round(min(S.n - .05, hit + .05), 3), "who": who, "with": "seat", "what": to, "at": None, "own": True})
    S.keys.append(((x, y, .4), hit))
    S.see += [(x - 1.0, y, .05), (x + 1.0, y, .05), (x + k * 1.0, y, 1.8 * S.h(who))]


def through_chair(S, a, t, end, place):
    """They sit on it, it gives way, and they're on the floor between its pieces. They leapt at it from the side, and it stood there whole with a star on it (cartoon 81, shot 1)."""
    from builder import action
    who, o, c = a["who"], S.objects["chair"], S.cast[a["who"]]
    x, y = o["at"][0], min(o["at"][1], -.1)
    o["at"] = [round(x, 3), round(y, 3), 0]
    hit = round(max(.3, min(S.n - .45, a["at"] if a.get("at") is not None else S.n * .35)), 3)
    for q in ("beats", "next", "bed", "shift", "late"):
        c.pop(q, None)
    b = S.beats(who)
    b["root"] = [[0, round(x, 3), round(y - .5, 3), 0]]
    b["seat"] = {"at": [round(x, 3), round(y - .15, 3), .03], "kind": "sit", "t": 0, "drop": [hit, round(hit + .16, 3), round(.47 * o["size"], 3)]}
    c.update(at=[round(x, 3), round(y - .5, 3)], turn=0, does="stand", mood="shocked", then=["scream", hit])
    S.look(who, (0, "camera"))
    for s, k in (("R", -1), ("L", 1)):                              # the arms fly up, and then the hands are beside them on the floor
        S.hand(who, s, (0, None), (max(.02, hit - .05), None), (hit + .1, action._b(k * .5, -.2, 1.5)), (min(S.n - .05, hit + .5), action._b(k * .46, -.16, .2)))
    S.event("chair", hit, "break", way=1)
    for i, q in enumerate(q for w, q in S.cast.items() if w != who and not {"root", "seat", "ride"} & set(q.get("beats") or {})):
        k = (-1 if q["at"][0] <= x else 1) * (1 if i == 0 else -1)
        q["at"], q["turn"] = [round(x + k * 1.35, 3), round(y + .15, 3)], -k * 40
        q["looks"] = [[0, [x, y, 1.1]], [round(hit + .1, 2), [x, y - .2, .7]]]
        S.see.append((*q["at"], 1.75))
    S.shake = True
    S.contacts.append({"t": round(min(S.n - .05, hit + .3), 3), "who": who, "with": "seat", "what": "floor", "at": None, "own": True})
    S.keys.append(((x, y, .5), hit))
    S.see += [(x - .95, y, .05), (x + 1.05, y, .05), (x, y, 1.75 * S.h(who))]


def size_of(kind):
    from builder import action
    return action.size(kind)


def fall_past(S, a, t, end, place):
    """Seen from inside: somebody drops past the window from top to bottom, hangs in the air for a blink, looks in, and is gone."""
    from builder import action
    if not S.wall:
        return
    who, c, x = a["who"], S.cast[a["who"]], S.wall["x"]
    y = action.WALL_Y + .62
    mid = t + max(.45, min(end - t - .45, a["at"] - t if a.get("at") is not None else (end - t) * .45))
    for q in ("beats", "next", "holds", "bed"):
        c.pop(q, None)
    c.update(at=[round(x, 3), round(y, 3)], turn=0, does="panic", then=["scream", 0.0])
    c["shift"] = [[0, 0, 0, 3.6], [round(max(.02, mid - .4), 3), 0, 0, 3.4], [round(mid - .12, 3), 0, 0, .28], [round(mid + .16, 3), 0, 0, .05], [round(mid + .42, 3), 0, 0, -2.6], [round(S.n + .1, 3), 0, 0, -3.4]]
    for i, (w, q) in enumerate((w, q) for w, q in S.cast.items() if w != who and "beats" not in q):      # who is inside stands beside it and sees it
        k = 1 if (q["at"][0] >= x) != bool(i) else -1
        q["at"], q["turn"] = [round(x + k * .85, 3), .25], -k * 60
        q["looks"] = [[0, [x, y, 1.6]], [round(mid + .3, 2), [x, y, .6]], [round(min(S.n, mid + .7), 2), "camera"]]
        S.see.append((x + k * 1.1, .25, 1.75))
    S.contacts.append({"t": round(mid, 3), "who": who, "with": "seat", "what": "window", "at": None, "own": True})
    S.keys.append(((x, action.WALL_Y, 1.4), mid))
    S.see += [(x - .6, action.WALL_Y, 1.95), (x + .6, action.WALL_Y, .8)]


def _fridge(S, place):
    """The fridge of the kitchen as a thing with its own door, and where it stands."""
    from builder import action, stage
    at = action.FURNITURE["kitchen"]["fridge"]
    if "fridge" not in S.objects:
        action._add(S, action._entry({}, "fridge", place), stage.places()[place]["spots"], place)
    S.objects["fridge"]["at"] = list(at)
    return at[0], at[1] - .36


def into_fridge(S, a, t, end, place):
    """Into the fridge and not on top of it: the door stands open, the thing goes onto the shelf and is seen in there."""
    from builder import action
    who, kind = a["who"], a["what"]
    x, y = _fridge(S, place)
    wide, deep, high, mid = (v * S.objects[kind]["size"] for v in action.size(kind))
    hand, t = action._ready(S, who, kind, t, end, place, x)
    stand = (x - .5, y - .5)
    plan = action.fit([("go", .5, .2, True), ("in", .5, .3, False), ("off", .5, .3, False)], end - t, action._word(S, a, t, end))
    action._path(S, who, stand, 50, t, t + plan["in"][0] + .04, .7)
    S.event("fridge", 0, "swing", was=112, deg=112, secs=.05)
    down, out = t + plan["in"][1], t + plan["off"][1]
    z = .74 + (high / 2 if mid == 0 else .01)
    spot = [round(x - .01, 3), round(y + .2, 3), round(z, 3)]
    rest = action._grip(S, who, kind, "R")[2]
    for s in ("R", "L") if hand == "both" else (hand,):
        p = action._w(x + (.16 if s == "L" else -.2), y + .04, z + mid)
        S.hand(who, s, (t + plan["in"][0], action._b(*(rest.get(s) or action.HOLD_AT[s]))), (down, p), (down + .08, p), (out, None))
    S.event(kind, down + .02, "rest", at=spot, rot=[0, 0, 0])
    S.objects["fridge"]["bare"] = "shelf"                           # room for it
    S.beats(who)["lean"] = [[t + plan["in"][0], 0], [down, .3], [out, 0]]
    S.touch(down, who, "both" if hand == "both" else hand, kind, at=(x - .1, y + .1, z + mid))
    S.go(who, [[round(down + .1, 3), *stand, 50], [round(out, 3), x - .95, y - .5, 20]])
    S.look(who, (0, [x, y, .9]), (round(out, 3), "camera"))
    S.keys.append(((x, y, .9), down))
    S.see += [(x + .35, y, 1.9), (x + .3, y - .5, .1), (x - 1.3, y - .5, 1.75)]


def in_fridge(S, a, t, end, place):
    """Somebody sits in the fridge where the shelves were, the knees and feet out of it."""
    who = a["who"]
    x, y = _fridge(S, place)
    S.objects["fridge"]["bare"] = "all"
    opener = any(q["do"] == "open fridge" and q.get("who") != who for q in S.shot.get("action") or [])
    if not opener:
        S.event("fridge", 0, "swing", was=112, deg=112, secs=.05)
    b, front = S.beats(who), (x, y - .42)
    when = 0
    if a.get("kept") or end - t < .7:
        b["root"] = [[0, *front, 0]]
    else:
        plan = action_fit(S, a, t, end)
        when = plan
        b["root"] = [[0, x - .9, y - .55, 70], [round(max(.1, when - .12), 3), *front, 20], [round(when + .2, 3), *front, 0]]
        S.see.append((x - 1.1, y - .5, 1.72 * S.h(who)))
        S.touch(when + .4, who, "both", "fridge", at=(x, y, .2))
    b["seat"] = {"at": [x, round(y + .2, 3), .16], "kind": "sit", "t": round(when, 3)}
    for w, c in S.cast.items():                                     # nobody else stands before it
        if w != who and not {"root", "seat", "ride"} & set(c.get("beats") or {}):
            c["at"] = [round(x - 1.15, 3), round(y - .45, 3)]
            c["turn"] = 60
            S.see.append((*c["at"], 1.75 * S.h(w)))
    S.look(who, (0, "camera"))
    S.see += [(x - .4, y, 1.95), (x + .4, y, 1.95), (x, y - .9, 0)]
    S.keys.append(((x, y - .2, .8), round(when + .5, 3) if when else S.n * .5))


def fridge_seen(S, order, acts):
    """Who only sits in there is in the middle of the picture, with the whole fridge around them: the camera looked at the open door."""
    if any(a.get("to") == "fridge" and a.get("ends") == "inside" for a in acts) and all(a.get("kept") for a in acts) and "fridge" in S.objects:
        x, y = S.objects["fridge"]["at"][:2]
        people = [S.at(w)[0] for w in S.cast]
        left = min([x - .45, *(p - .4 for p in people)])
        order["camera"] = {**order["camera"], "shot": "act", "move": "still", "on": [round((left + x + .45) / 2, 3), round(y - .5, 3), .95], "angle": -8, "back": round(max(3.3, (x + .45 - left) * 1.9), 3)}


def action_fit(S, a, t, end):
    """When somebody who climbs in sits down."""
    from builder import action
    return round(t + action.fit([("go", .5, .2, True), ("down", .5, .45, False), ("rest", .4, .2, False)], end - t, action._word(S, a, t, end - .1))["down"][0], 3)


def open_fridge(S, a, t, end, place):
    """The door swings open; whatever is wanted is taken off the shelf and held up to us."""
    from builder import action, stage
    who, kind = a["who"], a.get("what") if a.get("what") in S.objects else None
    at = action.FURNITURE["kitchen"]["fridge"]
    if "fridge" not in S.objects:
        action._add(S, action._entry({}, "fridge", place), stage.places()[place]["spots"], place)
    S.objects["fridge"]["at"] = list(at)
    x, y = at[0], at[1] - .36
    stand = (x - .62, y - .42)
    n = end - t
    grab, wide = t + max(.2, min(.7, n * .25)), t + max(.45, min(1.3, n * .45))
    S.go(who, [[0, stand[0] - .5, stand[1] - .1, 70], [round(grab, 3), *stand, 62]] if t < .1 and "root" not in S.beats(who) else [[round(grab, 3), *stand, 62]])
    S.hand(who, "R", (t, None), (grab, action._w(x - .3, y - .06, 1.02)), (grab + .04, action._w(x - .3, y - .06, 1.02)), (round((grab + wide) / 2, 3), action._w(x - .12, y - .5, 1.02)), (wide, None))
    ajar = 52 if any(q.get("to") == "fridge" and q.get("ends") == "inside" for q in S.shot.get("action") or []) else 0      # it leans on the knees of who sits in there
    S.event("fridge", round(grab + .04, 3), "swing", was=ajar, deg=112, secs=round(wide - grab - .04, 3))
    S.touch(grab, who, "R", "fridge", at=(x - .3, y - .06, 1.02))
    S.look(who, (0, [x, y, .9]), (wide, [x, y, .8]))
    if kind:
        o = S.objects[kind]
        o["at"], o["events"] = [round(x - .02, 3), round(y + .28, 3), .72], []
        reach = min(S.n - .25, wide + max(.12, n * .12))
        out = min(S.n - .05, reach + max(.2, n * .2))
        hand, how, rest = action._grip(S, who, kind, "R")
        for s in ("R", "L") if hand == "both" else ("R",):
            q = .1 if s == "L" else -.1
            S.hand(who, s, (max(wide + .01, reach - .15), None) if s == "L" else (wide + .02, None), (reach, action._w(x - .1 + q, y + .1, .85)), (out, action._b(*(rest.get(s) or action.HOLD_AT[s]))))
        S.event(kind, reach + .02, "held", by=who, hand=hand, **how)
        S.beats(who)["lean"] = [[wide, 0], [reach, .4], [out, .03]]
        S.go(who, [[round(out, 3), stand[0] - .12, stand[1] - .06, 18]])
        S.touch(reach, who, "both" if hand == "both" else "R", kind, at=(x - .1, y + .1, .85))
        S.look(who, (out, "camera"))
        S.has[who] = kind
    for w, c in S.cast.items():
        if w != who and "beats" not in c and c["at"][0] > stand[0] - .9:
            c["at"] = [round(stand[0] - 1.05, 3), stand[1]]
    S.keys.append(((x, y, .8), wide))
    S.see += [(x + .3, y, 1.75), (x + .2, y - .5, .3), (stand[0] - .35, stand[1], 1.75)]


ACTS = {"hide behind": hide_behind, "fall onto": fall_onto, "fall past": fall_past, "open fridge": open_fridge, "jump off": jump_off, "try": try_it, "set": set_it, "offer": offer, "clutch": clutch, "unfold": unfold, "lay": lay, "plant": plant, "stroke": stroke, "eat": eat}
VERBS = {"hide behind": ("to", "hides behind", ("duck down", "sneak")), "fall onto": ("to", "crashes down onto", ("fall", "stumble", "trip")), "fall past": ("to", "falls past", ("fall", "fly")), "open fridge": ("to", "opens", ("pull", "open")), "jump off": ("", "jumps off the roof", ("jump", "fly", "fall")), "try": ("to", "rattles at", ("knock", "pull")), "set": ("to", "turns", ("reach", "press")), "offer": ("what to", "holds out", ("hold", "reach")), "clutch": ("what", "presses to the chest:", ("hug", "carry", "hold")),
         "unfold": ("what", "unfolds", ("raise", "pull", "hold")), "lay": ("what to", "lays", ("carry",)), "plant": ("what", "pushes into the ground:", ("shove", "hammer")), "stroke": ("to", "kneels down and strokes", ("crawl", "rub")), "eat": ("what", "eats", ("eat",))}
WORDS = {"hide behind": 4, "fall onto": 4, "fall past": 3, "open fridge": 4, "jump off": 4, "try": 5, "set": 5, "offer": 5, "clutch": 3, "unfold": 4, "lay": 5, "plant": 5, "stroke": 5, "eat": 4}
FOOD = ("cookie", "pizza", "pizza slice", "cake", "toast")
DRINKS = ("bottle", "glass")
ON_TOP = ("head", "forehead", "face", "neck", "ear", None)          # "put" on somebody goes there; nothing stays on a belly by itself
LAWN = 1.75                      # how far back the grass begins in the street
PLANTED = 1.45                   # a sign in a lawn is bigger than one held up
OUTSIDE = ("lawn", "grass", "yard", "front yard", "garden", "ground", "dirt", "snow", "flower bed")
ALSO = {"hides behind": "hide behind", "duck behind": "hide behind", "crouch behind": "hide behind", "fall on": "fall onto", "crash onto": "fall onto", "land onto": "fall onto", "fly past": "fall past", "drop past": "fall past", "open the fridge": "open fridge", "leap off": "jump off", "fall off": "jump off", "jump from": "jump off", "jump off of": "jump off", "slide off": "jump off", "drive": "drive through", "drive into": "drive through", "crash": "drive through", "crash into": "drive through", "ram": "drive through", "plow through": "drive through", "crash through": "break through", "burst through": "break through", "run through": "break through", "smash through": "break through", "stick": "attach", "tape": "attach", "pin": "attach", "glue": "attach", "rattle": "try", "try to open": "try", "tries": "try", "pull at": "try", "turn": "set", "turn up": "set", "turn down": "set", "adjust": "set", "hold out": "offer", "show": "offer", "present": "offer", "cradle": "clutch", "hold tight": "clutch", "open up": "unfold", "lay down": "lay", "lower": "lay", "dump": "lay",
        "touch": "feel", "check": "feel", "rub clean": "wipe", "comfort": "pat", "bite": "eat", "bite into": "eat", "chew": "eat", "swallow": "eat", "devour": "eat", "gobble": "eat", "shovel in": "eat", "stuff": "eat", "feed": "eat", "drink": "eat", "sip": "eat"}
MENU = """
MORE that is really acted out: try (to: door or window that stays locked: the handle is pulled and rattles, it does NOT open) | set (to: thermostat; text: the new number, like "73": a hand turns the dial and the number changes, and stays so) |
  offer (what, to: person: held out, not taken) | clutch (what: pressed to their own chest with both arms) | unfold (what: paper; text: what can be read on it) | lay (what: bathtub or bed, to: person: puts them into it) |
  plant (what: sign; text: what it says, like "FOR SALE": its post is pushed into the lawn with both hands and it stands there from then on; only outside) | stroke (to: floor: down on the knees, both palms over the floor) |
  attach (what: tag, to: person; text: the name on it: slapped on their chest, where it stays) |
  hide behind (to: curtain, couch, table, fridge, tree, car, boxes; behind a curtain only the shoes show, and they stay there in every later shot until they come out; when somebody else puts them there: who = that one, what = the person who is hidden) |
  fall onto (to: table, couch, bed, chair, boxes: they topple over and land on it; a table, chair or boxes breaks under them) | fall past (to: window; seen from INSIDE a room: they drop past outside the glass) | open fridge (only in the kitchen; to TAKE something out, use pick up with the thing at the spot "fridge": the door opens and it comes off the shelf; to put a small thing INTO it, use put with to: fridge and say "into the fridge"; a person climbing into it and sitting in it is told in the deed: "climbs into the fridge") |
  jump off (who; only in the place rooftop: leaps off the roof and lands flat on the lawn) |
  eat (what: cookie, pizza, cake, toast, bottle or glass; to: person, only when somebody else is fed: it goes into the mouth bite by bite and is gone).
ONE'S OWN BODY: feel, rub, wipe, scratch, slap, pat, tap, poke, hug, pour and put can be done to oneself: "to": "own forehead" (or own head, cheek, mouth, neck, arm, chest, belly, knee); pour over "own head" soaks them. On somebody else say whose: "to": "gus's forehead".
PERFORM IT: what the words tell is DONE by a body in this picture, from the first movement to the result: he walks to the thermostat, his hand goes onto it, turns it, the number changes, he smirks. Never stand somebody beside the thing instead, never swap the action for another one because it's easier, never show
something happening that the words say did NOT happen. If the exact action isn't on these lists, build it from the closest ones that touch the same thing with the same result."""


# ------------------------------------------------------------------------------------------ in six steps
def steps(a, plan):
    """{"starts", "begins", "moves", "touches", "changes", "ends"}: an action the way it has to be seen. plan = its entry of action.plan()."""
    if a.get("kept") or not plan.get("action"):
        return {}
    who, what, to, do = a.get("who"), a.get("what"), a.get("to"), a["do"]
    thing = to or what
    name = lambda k: k if not k or k in _people() else f"the {k}"      # noqa: E731
    if not who:
        return {"starts": plan.get("before") or f"{name(what or to)} is there, whole", "changes": plan["action"], "ends": plan["after"]}
    self_ = to == who
    spot = f"{'their own' if self_ or not to else name(to) + chr(39) + 's'} {a['part']}" if a.get("part") else name(thing)
    limb = "foot" if do in ("kick",) else "body" if do in ("sit", "lie", "break through", "pile on", "get stuck", "lean out", "get on", "climb on") else "both hands" if do in ("push", "drag", "shake", "carry", "lift", "clutch", "unfold", "lay", "plant", "stroke", "lean on", "search", "scrub") else f"the {a['with']}" if a.get("with") else "hand"
    if what and to and do in ("give", "put", "attach", "throw", "pour", "offer"):
        moves, touches = f"{name(what)} goes with the hand to {spot}", {"give": f"both have a hand on {name(what)}", "throw": f"{name(what)} hits {spot}", "pour": f"the water lands on {spot}", "offer": f"{name(what)} is held out close to {name(to)}"}.get(do, f"{name(what)} is on {spot}")
    else:
        moves, touches = f"the {limb.replace('the ', '')} goes to {spot}" if limb != "body" else f"the whole body goes to {spot}", f"{limb} on {spot}"
    return {"starts": plan.get("before") or f"{who} is not touching {spot} yet", "begins": f"{who} turns or steps to {spot}" if not self_ else f"{who} raises a hand", "moves": moves, "touches": touches, "changes": plan["action"], "ends": plan["after"]}


def _people():
    from builder import stage
    return stage._people()


# ------------------------------------------------------------------------------------------ what a shot doesn't perform
ALIKE = {"cry": r"cry|cries|sob|weep|bawl|tears", "laugh": r"laugh|giggl|cackl", "belly laugh": r"laugh", "scream": r"scream|yell|shout|shriek", "point": r"point|jab", "wave": r"wav|beckon", "cheer": r"cheer|celebrat|throws? both arms",
         "sneak": r"sneak|tiptoe|creep", "fly": r"fl(?:y|ies|ew)|hurl|div|leap|launch|throws? (?:him|her)self", "raise": r"rais|lifts? (?:his|her) (?:\w+ )?(?:hand|arm)", "flex": r"flex", "nod": r"nod", "shake head": r"shakes? (?:his|her) head",
         "break through": r"break|burst|crash|smash", "carry": r"carr|lift|hoist", "put": r"put|jam|stick|pull|slap", "wipe sweat": r"wip", "faint": r"faint|collapse|passes out", "shrug": r"shrug", "victory": r"arms? (?:up|high)|victor", "lean in": r"lean"}


def told_by(deed, does):
    """Do these words tell this act? "Sobs with heaving shoulders" is what "cry" shows."""
    return bool(does) and bool(re.search(rf"\b(?:{ALIKE.get(does) or re.escape(does.split()[0][:4])})", deed or "", re.I))


BODY = ("jump", "stomp", "kneel", "dance", "crawl", "climb", "faint", "fall", "trip", "stumble", "stagger", "duck down", "run", "sneak", "shiver")


def _worn(x):
    """What somebody in the shot has on: "the bucket on his head" isn't missing in his hands."""
    return {k for k in re.findall(r"\bthe (\w+) (?:upside down )?(?:on|over) (?:\w+'s |his |her )?(?:head|face)\b", x.get("touch") or "", re.I)}


def lacks(x, place):
    """[why] this shot doesn't act out what the story says happens in it. Only who does it counts: a wife who cheers doesn't put the mother's sign in the lawn (cartoon 38, shot 27)."""
    from builder import action, beats, having, recorded
    if x.get("tipped") or x.get("slides_off") or x.get("buried") or x.get("locked") or x.get("flings") or x.get("prays") or x.get("gasps") or x.get("palms") or x.get("roars") or x.get("chatters") or x.get("gives_all") or x.get("kneels_up") or x.get("looks_over") or x.get("grabs_head") or x.get("shows_page") or x.get("hugs_wall") or x.get("holds_to"):
        return []                                                   # the choreography does it by itself (scoreboard 3, cartoon 38, shots 29 and 33)
    if x.get("tried"):
        return []                                                   # somebody looked at this very picture, and it was clear
    if x.get("prone") and having.ON_BELLY.search(f"{x.get('deed') or ''}. {x.get('touch') or ''}") and (having.GOES_DOWN.search(x.get("deed") or "") or having.HEAD_UP.search(x.get("deed") or "")) and not x.get("refused"):
        return []
    from builder import acted
    if any(a["do"] == "get stuck" and a.get("kept") and a["who"] == x.get("doer") for a in x.get("action") or []) and (acted.KNEES.search(x.get("deed") or "") or acted.REACHES.search(x.get("deed") or "") or re.search(r"\b(?:kick|dangl|wriggl|wiggl|struggl|trembl|scream|yell|stuck)", x.get("deed") or "", re.I)):
        return []                                                   # legs that kick or arms that reach out of the window: that is how it's drawn (cartoon 80)
    if acted.HEADBOARD.search(x.get("deed") or "") and any(a["do"] == "lie" and a.get("to") == "bed" and a["who"] == x.get("doer") for a in x.get("action") or []):
        return []                                                   # acted.on_headboard plays it
    if acted.RAINS.search(x.get("deed") or "") and action.OVERHEAD.search(f"{x.get('deed') or ''} {x.get('shows') or ''}"):
        return []
    if re.search(r"\bout from (?:under|beneath)\b|\bsticks? out\b", f"{x.get('say') or ''} {x.get('deed') or ''}", re.I) and any(a["do"] == "land on" and a.get("kept") and a.get("to") == x.get("doer") for a in x.get("action") or []):
        return []                                                   # only head and arms look out of it: that is how it's drawn (cartoon 73, shot 14)
    out = [f"\"{r['do']}\" was planned but can't be drawn like this: {r['why']}" for r in x.get("refused") or []]
    if x.get("doer") in (x.get("leans") or {}) and re.match(r"(?:leans?|bends?|stoops?)\b", str(x.get("deed") or ""), re.I):
        return out                                                  # he leans in to read it, and that is the act (cartoon 75, shot 35)
    thing = action._name(x.get("object"))
    if place in ("town", "space") or not x.get("deed") or x.get("kind") not in ("action", "consequence", "problem"):
        return out
    doer = x.get("doer") if x.get("doer") in _people() else None
    mine = [c for c in x["cast"] if not doer or c["who"] == doer]
    done = [a for a in x.get("action") or [] if not a.get("kept") and (not doer or not a.get("who") or doer in (a["who"], a.get("to")))]
    if done or any(t.get("enters") for t in x["things"]) or x.get("lamp_falls") or x.get("on_phone"):
        return out
    moving = [d for c in mine for d in (c["does"], (c.get("next") or {}).get("does")) if d and d not in beats.IDLE]
    has = [action._name(c["holds"]) for c in mine if c["holds"]]
    held = thing in has or any(re.search(rf"\b{re.escape(c['holds'])}\b", x.get("touch") or "", re.I) for c in mine if c["holds"])
    bare = bool(thing) and thing in action.SIZES and not held       # they do something with a thing, and it isn't in the picture's hands
    said = action.asked(x["say"])
    first = re.split(r",| and | while ", x["deed"])[0]
    if any(re.search(rf"\b{re.escape(d.split()[0][:4])}", f"{x['say']} {first}", re.I) for d in moving if d in BODY):
        return out                                                  # the act is the body's own, and the cast does it: "you stomp" needs nothing in the hands (cartoon 56, shots 23 and 33)
    if any(d in ("shrug", "wave", "point", "nod", "shake head", "look around") and told_by(first, d) for c in mine for d in (c["does"], (c.get("next") or {}).get("does"))):
        return out                                                  # he waves from the bed, and that is the act (cartoon 74, shots 1, 17, 24 and 35 were planned again for nothing)
    if any(d in ALIKE and told_by(first, d) for d in moving) and (not bare or thing in _worn(x)):
        return out                                                  # he sobs, and "cry" is planned: that's it (cartoon 57, shot 32 lost its good picture for a wiped cheek)
    if not moving or x.get("touch") and not held and (bare or not set(moving) & {"hug", "carry", "eat", "type", "call", "cut", "climb", "hang", "sleep", *recorded.MOVES}):
        what = ", ".join(dict.fromkeys(moving)) or "standing and gesturing"
        out.append(f"the story says \"{x['deed']}\"" + (f" ({x['touch']})" if x.get("touch") else "") + f", but {doer or 'nobody'} {'does not perform' if doer else 'performs'} it: there is only {what}" +
                   (f". Use \"action\": {said[0]}" if said else f". Give it an \"action\" with who does what to which thing" + (f", or {doer or 'them'} the {thing} to hold (\"holds\") when they only carry it" if bare else "")))
    return out
