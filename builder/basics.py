"""The basics of a picture, checked and put right by code before Claude looks at anything (Connor's pick, 2026-12-25): the hand touches the thing, no face is
covered, and whoever and whatever the words are about can be seen.

judge()   what the rehearsal measured (blender_worker.measure, touching) against the shot: [(what's wrong, how bad 0-1, what puts it right)]
apply...  what puts it right is part of the shot's "fix", next to the camera's (make.rehearse), and stage.py and action.py draw by it:
          away    [things] leave the shot: they stand in front of a face and nobody talks about them
          bring   [things] are in the hand of whoever the camera is on, or right beside them: the words are about them
          near    [things] are drawn twice as big: the camera is on them and they were a speck
          gather  True: people who stand far apart come together
          slide   metres the camera goes sideways, for a head that the edge of the picture cuts through
          back    how many times as far away the camera stands, when sideways isn't enough
          lower   [who] hold what's in their hand at their side: it covered their face
          lift    how far the picture moves up (+) or down, as a share of its height: it happened under the caption
          step    {who: [x, y]} metres nearer to what their hand has to touch
No Claude calls. What can't be put right is told in plain words, for the picture check that comes next."""
import math
import re

from builder import action, stage

FIXES = ("away", "bring", "gather", "lower", "near", "step", "lift", "slide", "back", "aside", "still", "front", "around", "clear")
RIM, INNER = .58, .34           # whoever does it has their head further out than this (1 = the picture's edge), and where it is brought to
SOMEBODYS_DOOR = re.compile(r"\b(?:(?:the|his|her) )?(?:old )?\w+'s (?=(?:\w+ )?(?:door|house|lawn|porch)\b)", re.I)      # she isn't there because it's her door
NOT_ALONE = re.compile(r"\b(?:they (?:all|both)|them|both of|all (?:two|three|four)|each other|everybody|everyone|the others?|the two|together|(?:at|to|towards?|into|with|over|beside|behind|before|front of|facing) (?:him|her)|family|mom|mother|old lady|guests?|last guest)\b", re.I)
QUIET = "does it at the edge of the picture"                        # worth moving the camera for, not a fault to report when it can't be helped
TINY = .08                      # a thing the words and the camera are about fills at least this share of the picture's height
FEW = .35                       # seen less than this share of the time doesn't count as seen
CUT = .35                       # the edge of the picture goes through a head for more of the shot than this: cut off
AT_FACE = ("eat", "call", "announce", "raise")                      # gestures that belong at the face
UNSEEN = re.compile(r"\b(?:out of|hid(?:e|es|den|ing)?|under|behind|inside|gone|missing|vanish\w*|disappear\w*|no|nobody|without|never|not|\w+n't)\b", re.I)
ALONE = ("close", "face", "thing", "screen")                        # a camera that is meant to show one person or thing


def named(say, kinds):
    """Which of these things the words name ("he hammers the street" names no hammer)."""
    say = re.sub(r"\bhammers? (?=(?:the|your|his|her|every|a|an|my)\b)", "", say, flags=re.I)
    return [k for k in kinds if re.search(rf"\b{re.escape(k)}(?:e?s)?\b", say, re.I) or k == "notice" and re.search(r"\b(?:sign|note|notice)\b", say, re.I)]


def _who(shot):
    """The people of the shot the words are about."""
    from builder import acting
    cast = [c["who"] for c in shot["cast"]]
    rx = acting._names()
    return [w for w in cast if w in rx and rx[w].search(shot["say"])]


def _planned(order):
    return list(dict.fromkeys([p["kind"] for p in order.get("props") or [] if "at" in p] + [o["kind"] for o in order.get("objects") or []] + [k for c in order.get("cast") or [] for k in c.get("holds") or {}]))


def _best(things, kind):
    rows = [r for tag, r in things.items() if tag.split(" ", 1)[-1] == kind or tag.startswith("held ") and tag.split(" ", 2)[-1] == kind]
    return max((min(r["in"], r["free"]) for r in rows), default=None)


def wants(shot):
    """The things in the shot that its words name, when it's meant to show them."""
    if any(a["do"] in ("hide", "snap") for a in shot.get("action") or []):
        return []
    if shot.get("buried"):                                          # the pile is drawn as the boxes around them
        shot = dict(shot, world=[w for w in shot.get("world") or [] if "box" not in w["kind"]], things=[t for t in shot["things"] if "box" not in t["kind"]], must=dict(shot.get("must") or {}, things=[k for k in (shot.get("must") or {}).get("things", []) if "box" not in k]))
    mine, cam = stage.learned("thing"), shot["camera"]
    aimed = [t["kind"] for t in shot["things"] if t["spot"] in (cam.get("on"), cam.get("to")) and t["kind"] in stage.HOLDS]      # the camera goes there for it
    if UNSEEN.search(shot["say"]) and shot["cast"]:
        return aimed
    kinds = {t["kind"] for t in shot["things"]} | {w["kind"] for w in shot.get("world") or [] if not w.get("hidden") and w.get("spot") != "head"}
    aimed += [k for k in (shot.get("must") or {}).get("things", []) if k in kinds and k in (*stage.OBJECTS, *mine) and k not in aimed]      # what the instruction asks to see
    return aimed + [k for k in named(shot["say"], [t["kind"] for t in shot["things"] if t["kind"] in stage.OBJECTS or t["kind"] in mine] + [w["kind"] for w in shot.get("world") or [] if w.get("state") == "whole" and not w.get("hidden") and w.get("spot") != "head"]) if k not in aimed]


def judge(shot, order, seen, acts):
    """[(what's wrong, how bad, {fix})] for one rehearsed shot."""
    seen = dict(seen)
    things, out, packed = seen.pop("", {}), [], seen.pop("*", {})
    cast = {c["who"]: c for c in order.get("cast") or []}
    does = action.moments(shot) is not None
    for text, bad in action.judge(acts):
        out.append((text, bad, {}))
    step = {}
    for r in acts or []:                                            # the missing bit of the way, for whoever's hand doesn't get there
        if not r.get("own") and r["gap"] > action.GAP and r.get("off") and r["who"] in cast and not (cast[r["who"]].get("beats") or {}).get("seat"):
            step[r["who"]] = [round(max(-.6, min(.6, v)), 3) for v in r["off"][:2]]
    if step:
        out = [(t, b, {"step": step} if "reach" in t else f) for t, b, f in out]
    strip = next((r["row"] for r in acts or [] if any("caption covers" in t for t, *_ in action.judge([r]))), None)
    if strip:                                                       # up or down, whichever way is out of the caption sooner
        a, z = action.STRIP
        out = [(t, b, {"lift": round(strip - a + .02 if strip < (a + z) / 2 else strip - z - .02, 3)} if "caption covers" in t else f) for t, b, f in out]
    ruins = {o["kind"] for o in order.get("objects") or [] if o.get("broken") or any(e["do"] in ("break", "split") for e in o.get("events") or [])}
    used = {n for a in shot.get("action") or [] for n in (a.get("what"), a.get("to"), a.get("with"))}
    for pair, (long, far, near, room) in packed.items():            # furniture inside furniture: what the plan put there goes beside it
        kind, other = pair.split("|")
        if long < .3 or kind == other or {kind, other} <= used or {kind, other} & ruins:
            continue
        was = ((shot.get("fix") or {}).get("clear") or {}).get(kind) or [0, 0]
        if room and other in ("table", "dresser", "nightstand") and other not in used and not named(shot["say"], [other]):      # the small piece that belongs to the room isn't there
            way = {other: None}
        elif abs(near) < abs(far):
            way = {kind: [was[0], round(max(-1.6, was[1] + near - .08), 3)]}
        else:
            way = {kind: [round(max(-2.2, min(2.2, was[0] + far + (.1 if far > 0 else -.1))), 3), was[1]]}
        out.append((f"the {kind} goes right through the {other}", .6 + .2 * long, {"clear": way}))
    about, view = _who(shot), shot["camera"]["shot"]
    focus = (order.get("camera") or {}).get("on")
    focus = focus if isinstance(focus, str) else None
    busy = {n for a in shot.get("action") or [] for n in (a.get("who"), a.get("to")) if n in seen}
    on_face = {a["who"] for a in shot.get("action") or [] if a["do"] in ("kiss", "drink", "eat")}
    must = (shot.get("must") or {}).get("people", [])
    for who, r in seen.items():
        c = cast.get(who) or {}
        mine = who == focus or not focus and not does
        if (order.get("camera") or {}).get("alone") not in (None, who):      # the picture is about one face, and this one is left out of it on purpose
            continue
        if r.get("cut", 0) > CUT and who != (order.get("camera") or {}).get("past") and (mine or view not in ALONE or who in busy):      # half a face at the edge: a third of what the exam's pictures were marked down for
            out.append((f"{who}'s head is cut off at the edge", .41 + .2 * r["cut"], _frame(shot, seen, order)))
            if r["in"] < FEW:
                continue
        if r["in"] < FEW and (who in about or len(seen) < 3 or mine) and (mine or view not in ALONE) and not does:
            out.append((f"{who} is out of the picture", .5 if not mine else 1 - r["in"], {"gather": True} if len(seen) > 1 else {}))
            continue
        if r["in"] < FEW and who in must and view not in ALONE:       # an action used to be allowed to leave the others out
            out.append((f"{who} has to be seen here and is out of the picture", .5, {"gather": True}))
            continue
        # the wife came into the room right through the bed, and every check passed it (cartoon 86, shot 18: Connor saw it)
        for kind, (long, far) in (r.get("stuck") or {}).items() if not {c.get("does"), (c.get("next") or [None])[0]} & {*stage.LYING, *stage.FLAT, "sit"} else ():      # who falls onto it isn't in the way of it
            if any(who == a.get("who") and kind in (a.get("what"), a.get("to"), a.get("with")) for a in shot.get("action") or []):      # his hands are on it
                continue
            out.append((f"{who} goes right through the {kind}", .6 + .3 * long, {"around": {who: [0, -round(min(1.2, far), 3)]}}))
        for other, long in (r.get("one") or {}).items():            # nobody is inside somebody else (Connor on cartoon 88, shot 18)
            if long < .25 or any({who, other} <= {q.get(k) for k in ("who", "to")} and q["do"] in TOGETHER for q in shot.get("action") or []) or {"seat", "ride"} & (set(c.get("beats") or {}) | set((cast.get(other) or {}).get("beats") or {})):
                continue
            free = next((w for w in (who, other) if w in cast and w not in busy), None) or who
            k = 1 if cast[free]["at"][0] >= cast[other if free == who else who]["at"][0] else -1
            was = ((shot.get("fix") or {}).get("around") or {}).get(free) or [0, 0]
            out.append((f"{who} goes right through {other}", .6 + .3 * long, {"around": {free: [round(was[0] + k * .35, 3), was[1]]}}))
        gestures = {c.get("does"), (c.get("next") or [None])[0]}
        held = r.get("held", 0)
        if held > .5 and who not in on_face and gestures.isdisjoint(AT_FACE) and r["in"] >= FEW:
            out.append((f"what {who} holds covers their face", .6, {"lower": [who]} if "beats" not in c else {}))
        if r["free"] < r["in"] * .5 and r["in"] >= FEW and (mine or who in busy or who in about or who in must):
            by = str(r.get("over") or "")
            kind = by.split(" ", 1)[-1] if by.split(" ", 1)[0] in ("prop", "thing") else None
            touched = {n for a in shot.get("action") or [] for n in (a.get("what"), a.get("to"), a.get("with"))}
            if by.startswith("prop") and any(p["kind"] == kind and p.get("face") for p in order.get("props") or []) or kind and kind in touched or not kind and _held_close(shot, who):
                continue                                            # it's meant to be there: in the mouth, or on top of them
            fix = {"away": [kind]} if kind and not named(shot["say"], [kind]) and kind != "bed" and not _has_on(shot, kind) else {}
            out.append((f"{who}'s face is hidden" + (f" behind the {kind}" if kind else ""), .5 if not mine else 1 - r["free"], fix or _apart(shot, order, seen, who, by[4:] if by.startswith("who ") else "", busy)))
        elif r["in"] >= FEW and view not in ALONE and who not in on_face and max(1.6 * r.get("shut", 0), r["in"] - r["free"] if str(r.get("over") or "").startswith("who ") else 0) > r["in"] * .4 and not _held_close(shot, who):
            by = str(r.get("by") or r.get("over"))[4:]              # whoever only watches counts too: her brother stood behind her head the whole time (scoreboard 4, cartoon 33, shot 27)
            out.append((f"{by} is in front of {who}'s face", .45, _apart(shot, order, seen, who, by, busy)))
        if r.get("back", 0) > r["in"] * .5 and r["in"] >= FEW and view not in ALONE and len(seen) > 1 and who not in busy and _own_feet(next((q for q in order.get("cast") or [] if q["who"] == who), {})) and next((q.get("facing") for q in shot["cast"] if q["who"] == who), None) != "away" and who != (order.get("camera") or {}).get("past"):
            out.append((f"{who} has their back to us", .42, {} if shot.get("buried") else {"front": [who]}))      # nearer to us than whoever they talk to, so all there is to see is hair (scoreboard 4, cartoon 38, shot 41)
    if not any("cut off at the edge" in t or "out of the picture" in t for t, *_ in out) and (fix := _inward(shot, seen, order, busy, must)):
        out.append((f"{shot['doer']} {QUIET}", .42, fix))
    fires = {t["spot"] for t in shot["things"] if t["kind"] == "fire"}
    burning = {t["kind"] for t in shot["things"] if t["kind"] != "fire" and t["spot"] in fires}      # brought nearer it was in his hands, and the flames stayed behind him (cartoon 72, shots 1 and 10)
    for kind in wants(shot) + ([t["kind"] for t in shot["things"][:1]] if view == "thing" and not does else []):
        got = _best(things, kind)
        if kind == "pillow" and any(c.get("bed") for c in cast.values()):      # under his head
            continue
        if any(o.get("broken") and o["kind"] == kind for o in order.get("objects") or []):      # it lies there in pieces
            continue
        if got is None and (kind in _planned(order) or kind in action.FURNITURE.get(order.get("set"), {})):
            continue                                                # painted on, or part of the room: not measured. The couch he lay on "couldn't be seen" (scoreboard 5, cartoon 38, shots 38, 46 and 47)
        if got is None or got < .2:
            out.append((f"the words are about the {kind} and it can't be seen", .45, {"bring": [kind]} if got is not None and shot["cast"] and kind not in stage.BIG and kind not in burning else {}))
        elif view != "thing" and shot["cast"] and not does and kind in stage.HOLDS and 0 < things.get("prop " + kind, {}).get("size", 1) < TINY:
            out.append((f"the words are about the {kind} and it's too small to see", .45, {"bring": [kind]} if kind not in burning else {}))
        elif (view == "thing" or not shot["cast"]) and 0 < things.get("prop " + kind, {}).get("size", 1) < TINY:
            out.append((f"the {kind} is too small to see", .45, {"near": [kind]}))
    return out


def _held_close(shot, who):
    """Whether this one is in somebody's arms, or has them in theirs: a face against a shoulder is what's meant."""
    return any(a["do"] in ("hug", "kiss", "carry", "drag", "pile on", "whisper", "lift") and who in (a.get("who"), a.get("to")) for a in shot.get("action") or [])


def _apart(shot, order, seen, who, by, busy):
    """{"aside"}: one of the two goes to the side, the shortest way to a spot where no head is in front of another one. Whoever does something stays where they do it, and nobody leaves a seat."""
    cast = {c["who"]: c for c in order.get("cast") or []}
    free = [n for n in (by, who) if n in cast and n not in busy and not {"seat", "ride"} & set(cast[n].get("beats") or {}) and not any(cast[n].get(k) for k in ("seat", "shift", "on")) and n not in (shot.get("down") or ())]
    at = {n: (sum(r["span"]) / 2, r["half"]) for n, r in seen.items() if r.get("span") and r["in"] >= FEW}      # where in the picture their heads are, and what half of it is in metres
    was, ways = (shot.get("fix") or {}).get("aside") or {}, []
    for n in free:
        if n in at:
            x, half = at[n]
            for k in range(-22, 23):
                to = x + k * .05 / half
                if abs(k) > 1 and abs(to) < 1.3 and abs(was.get(n, 0) + k * .05) <= 1.2 and all(abs(to - q) * (half + h) / 2 > .56 for m, (q, h) in at.items() if m != n):
                    ways.append((abs(k) * .05 + (.6 if abs(to) > .8 else 0), n, round(was.get(n, 0) + k * .05, 3)))
    return {"aside": {min(ways)[1]: min(ways)[2]}} if ways else {}


def _own_feet(c):
    """True for somebody who only stands, looks and leans: they can be put a step further back without a hand missing what it reaches for."""
    return not set(c.get("beats") or {}) - {"root", "lean", "look"}


def aside(made, shot):
    """What the rehearsal found last: the camera stays where everybody is seen, and moves whoever stood in front of somebody's face, or behind somebody's head, a step to the side for the whole shot."""
    if (shot.get("fix") or {}).get("still") and made["camera"]["move"] in ("push", "crash"):
        made["camera"]["move"] = "still"
    for who in () if shot.get("buried") else (shot.get("fix") or {}).get("front") or []:          # side by side with whoever they look at, turned half to us
        c, others = next((c for c in made["cast"] if c["who"] == who), None), [c for c in made["cast"] if c["who"] != who]
        if c and others and _own_feet(c):
            near = min(others, key=lambda q: abs(q["at"][0] - c["at"][0]))
            if ((near.get("beats") or {}).get("seat") or {}).get("flat") and "root" not in (c.get("beats") or {}):      # a step further back would be into the bed the other one lies on
                c["turn"], c["looks"] = 24 if near["at"][0] > c["at"][0] else -24, [[0, "camera"]]
                continue
            rows = (c.get("beats") or {}).get("root") or []
            if rows:                                                # leaning in at something they look at: all of it further back
                more = max(0, near["at"][1] + .5 - rows[-1][2])
                if made.get("wall"):                                # not into the wall the door is in (story 94)
                    more = min(more, max(0, .45 - max(r[2] for r in rows)))
                for r in rows:
                    r[2], r[3] = round(r[2] + more, 3), max(-52, min(52, r[3]))
            c["at"] = [c["at"][0], round(max(c["at"][1], near["at"][1] + .5), 3), *c["at"][2:]]          # a bit further from us, so that looking at the other one still shows us the face
            c["turn"] = 52 if near["at"][0] > c["at"][0] else -52
    for c in [c for c in made.get("cast") or [] if "suitcase" in (c.get("holds") or {})]:      # a suitcase is carried on the side where nobody stands: it stuck out into his hand, as if he had it too (scoreboard 4, cartoon 38, shot 40)
        rows, b = (c.get("beats") or {}).get("root") or [], c.get("beats") or {}
        x, turn = (rows[-1][1], rows[-1][3]) if rows else (c["at"][0], c["turn"])
        near = min((q for q in made["cast"] if q is not c), key=lambda q: abs(q["at"][0] - x), default=None)
        if near and abs(turn) < 80 and not {"R", "L", "seat", "ride"} & set(b) and abs(near["at"][0] - x) < 1.3:
            c["holds"] = {k: ("L" if near["at"][0] < x else "R") if k == "suitcase" and v in ("R", "L") else v for k, v in c["holds"].items()}
    for c in [c for c in made.get("cast") or [] if c.get("does") == "zombie walk" and not c.get("beats") and not c.get("on")]:      # both arms out in front of them: they stop where the hands reach the other one, not inside them (scoreboard 4, cartoon 37, shot 32)
        near = min((q for q in made["cast"] if q is not c), key=lambda q: abs(q["at"][0] - c["at"][0]), default=None)
        if near and math.hypot(near["at"][0] - c["at"][0], near["at"][1] - c["at"][1]) < .95:
            c["arrives"] = True
            c["at"] = [round(near["at"][0] + math.copysign(.98, c["at"][0] - near["at"][0]), 3), *c["at"][1:]]
    for who, dx in ((shot.get("fix") or {}).get("aside") or {}).items():
        c = next((c for c in made["cast"] if c["who"] == who), None)
        if c and not any(p.get("ring") and math.hypot(p["at"][0] - c["at"][0], p["at"][1] - c["at"][1]) < .2 for p in made.get("props") or []):      # not whom the crowd has closed in on: he ended up in it, behind their backs (cartoon 37, "close in on a man in a blanket")
            c["at"] = [round(c["at"][0] + dx, 3), *c["at"][1:]]
            for r in (c.get("beats") or {}).get("root") or []:
                r[1] = round(r[1] + dx, 3)


def _inward(shot, seen, order, busy, must):
    """{"slide"} that brings whoever the shot is about in from the edge of the picture, or None when they aren't at one or somebody who belongs in it would go over the other one.
    The whole group was in the middle and the one who does it at the rim, small: six of the seven such shots of cartoon 37 were turned down (scoreboard 6)."""
    who, row = shot.get("doer"), seen.get(shot.get("doer")) or {}
    if not row.get("span") or row["in"] < FEW or len([n for n in seen if n]) < 2 or who == (order.get("camera") or {}).get("past") or shot["camera"]["move"] == "pan":
        return None
    mid = sum(row["span"]) / 2
    if abs(mid) < RIM:
        return None
    way = 1 if mid > 0 else -1
    need = abs(mid) - INNER
    for n, r in seen.items():
        if n and n != who and r.get("span") and r["in"] >= FEW and (n in busy or n in must):      # room until their head touches the other edge
            need = min(need, (.97 + r["span"][0]) if way > 0 else (.97 - r["span"][1]))
    if need < .12:
        return None
    return {"slide": round(max(-1.4, min(1.4, ((shot.get("fix") or {}).get("slide") or 0) + way * need * row["half"])), 3)}


def _frame(shot, seen, order):
    """{"slide", "back"} that gets every head that's in this picture, or partly, all the way into it: sideways, and further back when they stand too far apart for that."""
    fix, past = shot.get("fix") or {}, (order.get("camera") or {}).get("past")
    rows = [r for who, r in seen.items() if who != past and r.get("span") and (r["in"] >= .5 or r["cut"] > CUT)]
    lo, hi = min(r["span"][0] for r in rows), max(r["span"][1] for r in rows)
    half, wide = sum(r["half"] for r in rows) / len(rows), (hi - lo) / 2 / .95
    slide = (fix.get("slide") or 0) + (lo + hi) / 2 * half
    return {"slide": round(max(-1.4, min(1.4, slide)), 3), **({"back": round(min(2.3, fix.get("back", 1) * wide), 3)} if wide > 1 else {}), **({"still": True} if fix.get("back", 1) * wide > 1.4 else {})}      # and it doesn't go near again: two people who shout at each other were cut off at the end (scoreboard 4, cartoon 37, shot 20)


def merged(fix, more):
    """A fix with more of it."""
    out = dict(fix or {})
    for k, v in more.items():
        if isinstance(v, list):
            out[k] = list(dict.fromkeys([*(out.get(k) or []), *v]))
        elif isinstance(v, dict):
            out[k] = {**(out.get(k) or {}), **v}
        else:
            out[k] = v
    return out


def _has_on(shot, kind):
    """What somebody has on their head stays there: the cone was gone in every shot where it covered his face (cartoon 63, shot 31)."""
    return any(w["kind"] == kind and w.get("on") in {c["who"] for c in shot["cast"]} for w in shot.get("world") or [])


def cleared(shot):
    """The shot without what its fix takes away, and with hands down where they covered a face."""
    fix = shot.get("fix") or {}
    if fix.get("away"):
        shot = dict(shot, things=[t for t in shot["things"] if t["kind"] not in fix["away"]], **({"world": [w for w in shot["world"] if w["kind"] not in fix["away"]]} if shot.get("world") else {}))
    c = next((c for c in shot["cast"] if c["who"] == shot["camera"]["on"]), next(iter(shot["cast"]), None))
    kind = next((t["kind"] for t in shot["things"] if t["kind"] in fix.get("bring", ()) and t["kind"] in stage.HOLDS and not t.get("text")), None)
    if kind and not c["holds"] and not shot.get("action") and c["does"] not in stage.LYING and kind not in [w["kind"] for w in shot.get("world") or []]:
        shot = dict(shot, things=[t for t in shot["things"] if t["kind"] != kind], cast=[dict(q, holds=kind, **({"does": "hold", "next": None} if q["does"] in action.HANDS_ON_FACE else {})) if q is c else q for q in shot["cast"]])
    if fix.get("bring") and shot["camera"]["move"] == "pan":         # it isn't over there any more
        shot = dict(shot, camera=dict(shot["camera"], to=None, move="push"))
    if fix.get("lower"):
        shot = dict(shot, cast=[dict(c, does="hold", next=None) if c["who"] in fix["lower"] else c for c in shot["cast"]])
    return shot


def alone(shot):
    """A shot that has to show one person, and whose picture names nobody else, has only that one in it. Whoever watched stood in the way, was cut in two by the edge, or was walked into: a shot
    with one person came out right in 45 of 100, one with two in 24 (scoreboards 6 and 7; cartoon 37, shots 11, 13 and 41, cartoon 38, shots 25 and 43)."""
    from builder import openhand
    who, must = shot.get("doer"), (shot.get("must") or {}).get("people")
    rest = {c["who"] for c in shot.get("cast") or []} - {who}
    if not who or not rest or must != [who] or who not in {c["who"] for c in shot["cast"]} or shot.get("on_phone") or shot["camera"].get("on") not in (who, None) or shot["camera"].get("to") in rest:
        return shot
    if any(rest & {a.get(k) for k in ("who", "to", "what", "with")} for a in shot.get("action") or []) or any(c.get("on") in rest or c.get("carries") in rest for c in shot["cast"]):
        return shot
    told = SOMEBODYS_DOOR.sub("the ", " ".join(str(shot.get(k) or "") for k in ("deed", "touch", "shows")) + " " + " ".join(str(q) for q in shot.get("proof") or []))      # the proof of a joke may need the other one's face
    if NOT_ALONE.search(told) or any(re.search(rf"\b(?:{openhand.NAMES.get(w, re.escape(w))})(?:'s)?\b", told, re.I) for w in rest) or any(isinstance(shot.get(k), (str, dict)) and any(w in str(shot[k]) for w in rest) for k in events_marks()):
        return shot
    return dict(shot, cast=[c for c in shot["cast"] if c["who"] == who], **({"world": [w for w in shot["world"] if w.get("held") not in rest and w.get("on") not in rest]} if shot.get("world") else {}))


def events_marks():
    from builder import events
    return events.MARKS


def beside(props, cast, shot):
    """Puts the things the words are about beside whoever the camera is on."""
    bring = (shot.get("fix") or {}).get("bring") or []
    if not bring or not cast:
        return
    near = next((c for c in cast if c["who"] == shot["camera"]["on"]), cast[0])
    for i, p in enumerate(p for p in props if p["kind"] in bring and not p.get("face") and not p.get("wear")):
        side = -1 if any(c is not near and 0 < c["at"][0] - near["at"][0] < 1.2 for c in cast) else 1
        small = p["kind"] in stage.SMALL
        if not small and any(not a.get("kept") for a in shot.get("action") or []):      # behind what is done, not in front of it: the suitcase hid the sign she pulled out (scoreboard 7, cartoon 38, shot 35)
            p["at"] = [round(near["at"][0] - 1.0 - .3 * i, 3), .75, 0]
            continue
        p["at"] = [round(near["at"][0] + side * ((.42 if small else .85) + .3 * i), 3), round(near["at"][1] - (.2 if small else 0), 3), 1.2 if small else 0]
        if small and p.get("text"):                                 # one with a message on it is a big one already: at that size it was as tall as Gus and hid him and his thumb (cartoon 67, shot 1)
            p["at"], p["size"] = [round(near["at"][0] + side * (.72 + .3 * i), 3), round(near["at"][1] + .1, 3), .8], .95
            p["beside_who"] = near["who"]
        elif small:
            p["size"] = max(1.7, p.get("size", 1))


TOGETHER = ("carry", "get on", "pile on", "kiss", "land on", "wrap", "lay")      # one on top of the other, as it should be


def around(made, shot):
    """Whoever went through a bed or a couch goes the whole way in front of it, and a big thing that stood in another one stands beside it."""
    for kind, way in ((shot.get("fix") or {}).get("clear") or {}).items():
        if way is None:
            made["without"] = [*(made.get("without") or []), kind]
            continue
        dx, dy = way
        for p in [*(made.get("objects") or []), *(made.get("props") or [])]:
            if p["kind"] == kind and len(p.get("at") or ()) > 2 and not p.get("events"):
                p["at"] = [round(p["at"][0] + dx, 3), round(p["at"][1] + dy, 3), *p["at"][2:]]
    for who, (dx, dy) in ((shot.get("fix") or {}).get("around") or {}).items():
        for c in made.get("cast") or []:
            if c["who"] == who:
                c["at"] = [round(c["at"][0] + dx, 3), round(c["at"][1] + dy, 3), *c["at"][2:]]
                for r in (c.get("beats") or {}).get("root") or []:
                    r[1], r[2] = round(r[1] + dx, 3), round(r[2] + dy, 3)
    return made


def stepped(cast, fix):
    """Moves whoever couldn't reach nearer, from the moment they're there."""
    for who, (dx, dy) in ((fix or {}).get("step") or {}).items():
        c = cast.get(who)
        if not c:
            continue
        rows = (c.get("beats") or {}).get("root") or []
        if len(rows) < 2:
            c["at"] = [round(c["at"][0] + dx, 3), round(c["at"][1] + dy, 3)]
        for r in rows[1:] if len(rows) > 1 else rows:
            r[1], r[2] = round(r[1] + dx, 3), round(r[2] + dy, 3)
