"""What goes on from the shot before, and what the words say about somebody's body.

In cartoon 64 Gus threw himself on the floor and pointed up at his friend from there: he was standing again and grabbed him by the shirt. A deep bow was a hand on his own chest, a shrug behind somebody's back
a plain hug, the bandages he got in the afternoon were on him the Tuesday before, all of them went in one blink when they came off, the ring that flew at him was a dot behind his own head, the boss turned his
back on us just when he got his idea, and the wife began with her foot in the cake. The plan was right each time. No Claude calls."""
import re

from builder import action

FLOORED = re.compile(r"\b(?:off|from|on) the (?:floor|ground|rug|pavement|sidewalk|street)\b|\bflat on\b|\bon (?:his|her|your) back\b", re.I)
GETS_UP = re.compile(r"\b(?:stands?|standing|gets? up|got up|jumps? up|on (?:his|her|your) feet|walks?|runs?|(?:up|gets?|climbs?|rises?|scrambles?) (?:off|from) the (?:floor|ground)|sits?|kneels?|crawls?)\b", re.I)
AT_SOMEBODY = re.compile(r"\bpoint\w*\b", re.I)
SHRUGS = re.compile(r"\bshrug\w*|\blifts? (?:his|her|your|both|two)(?: \w+){0,2} palms\b|\bpalms? (?:come|go|turn)\w* up\b", re.I)
WINDS = re.compile(r"\b(?:winds?|wraps?|rolls?|bandages?|tapes?) (you|him|her|gus)\b(?! ?sel)", re.I)
COMES = re.compile(r"\b(?:shows? up|turns? up|arrives?|comes? (?:walking |running |back |home|up|in|along)|walks? (?:up|in|over)|gets? home)\b", re.I)
SMALL = .24                                                         # thrown things under this size are a dot from across the street


def before_it(wears, s):
    """In a memory nobody is wound in what they only got later, unless the memory is about that."""
    if not any(x.get("when") == "earlier" for x in s["shots"]):
        return
    from builder import relations
    rows = s["shots"]
    for who in list(wears):
        if not any(relations.material(c.get("wears")) for x in rows for c in x["cast"] if c["who"] == who) and not any(a["do"] in ("wrap", "tear off") for x in rows for a in x.get("action") or []):
            wears.pop(who)


def on_the_floor(x, by, before, doer, acts):
    """They lie there since the shot before and point at somebody from there: it was a walk up to him and a poke. Changes acts and by, True when it did."""
    if doer not in by or doer not in ((before or {}).get("ends_down") or ()):
        return False
    deed, touch = x.get("deed") or "", x.get("touch") or ""
    mine = [a for a in acts if a["who"] == doer and not a.get("kept")]
    if any(a.get("own") or a.get("aim") for a in mine) or not FLOORED.search(f"{deed} {touch}") or GETS_UP.search(deed) or any(a["do"] not in ("poke", "tap", "touch", "feel", "press", "pat") for a in mine) or any(a.get("to") == doer and a["who"] != doer for a in acts):
        return False
    at = next((a["to"] for a in mine if a.get("to") in by and a["to"] != doer), None)
    for a in mine:
        acts.remove(a)
    if AT_SOMEBODY.search(deed) and (at or len(by) == 2):
        acts.append({"who": doer, "do": "tap", "what": None, "to": doer, "part": "chest", "with": None, "ends": "", "text": "", "word": "", "own": "at", "count": None})
    by[doer].update(does="fall", next=None, spot="left" if by[doer].get("spot") == "middle" else by[doer].get("spot"))
    return True


def _at_the_wheel(x):
    """Whoever drives the truck through the wall sits in it: he stood in the room before it came (cartoon 66, shot 22)."""
    who = x.get("doer")
    if who not in [c["who"] for c in x["cast"]] or not re.search(r"\bdriv(?:es?|ing)\b|\bsteers?\b|\bat the wheel\b", x.get("deed") or "", re.I):
        return x
    return dict(x, action=[dict(a, who=who) if a["do"] == "drive through" and a.get("what") and not a.get("who") and not a.get("kept") else a for a in x.get("action") or []])


def meant(x):
    """One shot, last of all: who winds the bandage, and the shrug of somebody who is being hugged."""
    x = _at_the_wheel(x)
    here, acts, more = {c["who"] for c in x["cast"]}, x.get("action") or [], {}
    say, deed = x.get("say") or "", x.get("deed") or ""
    if len(here) == 2 and WINDS.search(say) and not re.search(r"\b(?:yourself|himself|herself)\b", say, re.I):
        for a in acts:
            if a["do"] == "wrap" and a["who"] == a["to"] and not a.get("kept"):
                acts = [dict(b, who=next(w for w in here if w != b["to"])) if b is a else b for b in acts]
                break
    who = x.get("doer")
    if who in here and SHRUGS.search(deed) and any(a["do"] == "hug" and a.get("to") == who for a in acts):
        more["shrugs"] = who
    if who in here and (COMES.search(say) or COMES.search(deed)) and next(c for c in x["cast"] if c["who"] == who)["does"] in ("walk", "run", "sneak") and len(here) > 1:
        more["comes"] = who
    elif goes_off(x):
        more["walks_off"] = who
    if acts is (x.get("action") or acts) and not more:
        return x
    return dict(x, **more, **({"action": acts} if acts else {}))


# ------------------------------------------------------------------------------------------ the choreography
def after(S, order, shot, acts):
    _room_for_arms(S)
    _shrugs(S, shot)
    _beside(S, acts)
    _comes(S, shot, acts)
    _off(S, shot, acts)
    _thrown(S, order, acts)
    _face_to_us(S, shot)


def _shrugs(S, shot):
    """Both open hands out to the sides, past whoever hugs them, and the face to us."""
    who = shot.get("shrugs")
    if who not in S.cast:
        return
    c, (x, y) = S.cast[who], S.at(who)
    for side, k in (("R", -1), ("L", 1)):
        S.beats(who).pop(side, None)
        rows, t, up = [(0, None), (max(.1, S.n * .28), None)], max(.4, S.n * .45), True
        while t < S.n:
            rows.append((round(t, 3), action._b(k * (.6 if up else .52), -.16, 1.2 if up else 1.04)))
            t, up = t + (.55 if up else .3), not up
        S.hand(who, side, *rows)
    c.pop("next", None)
    c.update(does="stand")
    at = round(max(.4, S.n * .45), 3)
    c["reel"] = [[0, 0], [at, .1], [round(S.n, 3), .06]]
    S.go(who, [[0, x, y, 6], [round(S.n, 3), x, y, 6]])
    S.look(who, (0, "camera"))
    S.see += [(x - .7, y, 1.25), (x + .7, y, 1.25)]


def _beside(S, acts):
    """Who picks something up from the floor comes to it from the side, instead of standing in it."""
    for a in acts:
        o, c = S.objects.get(a.get("what")), S.cast.get(a.get("who"))
        root = ((c or {}).get("beats") or {}).get("root")
        if a["do"] != "pick up" or a.get("kept") or not o or not root or len(root) < 2 or o["at"][2] > .2 or sum(b.get("who") == a["who"] and not b.get("kept") for b in acts) > 1:
            continue
        ox, oy, half = o["at"][0], o["at"][1], action.size(a["what"])[0] * o["size"] / 2 + .2
        near = lambda r: abs(r[1] - ox) < half and abs(r[2] - oy) < half      # noqa: E731
        if not near(root[0]):
            continue
        there = next((r for r in root if not near(r)), None)
        up = min((e["t"] for e in o["events"] if e["do"] == "held" and e.get("by") == a["who"]), default=S.n)
        if not there or there[0] < .1 or there[0] > up or abs(there[1] - ox) > half + .7:      # what is wide is taken hold of at its edge
            continue
        k = 1 if there[1] >= ox else -1
        start = [round(there[1] + k * .5, 3), there[2]]
        c["beats"]["root"] = [[0, *start, -k * 88]] + [r for r in root if r[0] >= there[0]]
        if not any(abs(S.at(w)[0] - start[0]) < .45 for w in S.cast if w != a["who"]):
            S.see.append((start[0], start[1], 1.7))


def _room_for_arms(S):
    """Who lies across somebody's arms reaches half a metre to each side: nobody stands behind their head or their feet."""
    for who, c in S.cast.items():
        ride = (c.get("beats") or {}).get("ride") or {}
        if ride.get("how") != "arms" or ride.get("by") not in S.cast:
            continue
        x, y = S.at(ride["by"])
        for w, q in S.cast.items():
            if w in (who, ride["by"]) or w in S.rides or {"root", "seat"} & set(q.get("beats") or {}) or q.get("shift") or abs(q["at"][0] - x) >= 1.3 or q["at"][1] < y - .5:
                continue
            k = 1 if q["at"][0] >= x else -1
            q["at"] = [round(x + k * 1.3, 3), q["at"][1]]
            S.see.append((q["at"][0] + k * .25, q["at"][1], 1.75 * S.h(w)))


WALKS_OFF = re.compile(r"\b(?:walk|strut|march|storm|stomp|stride|run|sneak|limp|shuffl|skip|danc)\w* (?:\w+ ){0,3}(?:away|off|out|(?:to|toward|towards|for|through) (?:the|his|her|your) (?:\w+ )?(?:door|exit|street|car|truck|elevator))\b", re.I)


def goes_off(x):
    """Who walks off in this shot, away from somebody who is there too."""
    who = x.get("doer")
    c = next((c for c in x["cast"] if c["who"] == who), None)
    if c and len(x["cast"]) > 1 and {c["does"], (c.get("next") or {}).get("does")} & {"walk", "run", "sneak", "strut", "limp", "shuffle", "stomp", "mope"} and WALKS_OFF.search(f"{x.get('deed') or ''}. {x.get('say') or ''}"):
        return who


def _off(S, shot, acts):
    """Whoever walks off goes away from the others. He strutted to the door through the chair that Gus sat in, and was gone behind it (cartoon 71, shot 26)."""
    who = shot.get("walks_off")
    c = S.cast.get(who)
    others = [S.at(w)[0] for w in S.cast if w != who and w not in S.rides]
    if not c or not others or {"root", "seat", "ride"} & set(c.get("beats") or {}) or c.get("exit") or any(who in (a.get("who"), a.get("to")) and not a.get("kept") for a in acts):
        return
    x, y = S.at(who)
    k = 1 if x >= sum(others) / len(others) else -1
    x = round(max(x, max(others) + .75) if k > 0 else min(x, min(others) - .75), 3)
    c.pop("next", None)
    c.update(does="stand", at=[x, y])
    S.go(who, [[0, x, y - .15, k * 72], [round(S.n, 3), round(x + k * min(1.5, S.n * .8), 3), y - .3, k * 72]])
    S.look(who, (0, [x + k * 3, y - .6, 1.5]))
    S.see += [(x + k * 1.1, y - .2, 1.75 * S.h(who)), (x + k * 1.0, y - .2, .1)]


def _comes(S, shot, acts):
    """Whoever shows up walks into the picture, with what they carry; they stood there from the start."""
    who = shot.get("comes")
    c = S.cast.get(who)
    if not c or {"root", "seat", "ride"} & set(c.get("beats") or {}) or "beats" not in c and not S.rides or any(who in (a.get("who"), a.get("to")) and not a.get("kept") for a in acts):
        return
    x, y = S.at(who)
    others = [S.at(w)[0] for w in S.cast if w != who and w not in S.rides]
    k = -1 if not others or x <= sum(others) / len(others) else 1
    x = round(min(x, min(others) - 1.0) if k < 0 else max(x, max(others) + 1.0), 3) if others else x
    stop = round(min(1.5, S.n * .55), 3)
    c.pop("next", None)
    c.update(does="stand", at=[x, y])
    S.go(who, [[0, round(x + k * 1.5, 3), y, -k * 80], [round(stop - .15, 3), x, y, -k * 80], [round(stop + .15, 3), x, y, -k * 38]])
    S.see += [(x + k * .35, y, 1.75), (x + k * .3, y, .3)]


def _thrown(S, order, acts):
    """A ring that flies at somebody is big enough to see, and who throws it doesn't stand behind the one they throw it at."""
    for a in acts:
        o = S.objects.get(a.get("what"))
        if a["do"] != "throw" or a.get("kept") or not o or a.get("to") not in S.cast or a.get("who") not in S.cast:
            continue
        if max(action.size(a["what"])[:3]) * o["size"] < SMALL:
            o["size"] = round(min(3.0, SMALL * 1.25 / max(.01, max(action.size(a["what"])[:3]))), 2)
            S.small_throw = a
        ride = (S.cast[a["to"]].get("beats") or {}).get("ride") or {}
        if ride.get("how") == "arms" and S.beats(a["who"]).get("root"):      # lying across the arms they reach half a metre to each side
            x = S.at(a["to"])[0]
            k = 1 if S.at(a["who"])[0] >= x else -1
            for r in S.beats(a["who"])["root"]:
                r[1] = round(r[1] + k * .5, 3)
            S.see.append((S.at(a["who"])[0] + k * .25, S.at(a["who"])[1], 1.75))


def framed(S, order, shot):
    """From near enough to see what flies: her hand, his face, and nothing of the road."""
    a = getattr(S, "small_throw", None)
    if not a:
        return
    (x0, y0), (x1, y1) = S.at(a["who"]), S.at(a["to"])
    wide = abs(x1 - x0) + 1.0
    order["camera"] = dict(order["camera"], shot="act", move="still", on=[round((x0 + x1) / 2, 3), round(min(y0, y1), 3), 1.12], angle=0, back=round(max(2.5, wide * 1.55), 3), side=0, past=None, to=None, level=0, hand=0, over=0, up=0)


def _face_to_us(S, shot):
    """The one the shot is about, whose face changes in it, isn't seen from behind: a leaning boss stood a little nearer to us than the one he leaned to."""
    who = shot["camera"]["on"]
    c = S.cast.get(who)
    if not c or not c.get("then") or len(S.cast) < 2 or not ((shot.get("leans") or {}).get(who) is not None):
        return
    root = (c.get("beats") or {}).get("root") or []
    for r in root:
        if abs(r[3]) > 45:
            r[2], r[3] = round(r[2] + .3, 3), 44 if r[3] > 0 else -44
    S.look(who, (0, S.beats(who)["look"][0][1] if S.beats(who).get("look") else "camera"), (max(.1, c["then"][1]), "camera"))
