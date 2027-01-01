"""What is over, who is out of sight and what hangs where: letting go, a door that somebody shut behind them, a door that is broken already, the clock in the street, the notice on the wall, the phone on the desk.

Cartoon 61 had Gus flat on the sidewalk for eight shots because holding on to her ankle never ended; the neighbor shut herself in and stood outside again two shots later; he broke through the same door twice;
and the last joke, a notice that says COMPLAINTS and a phone, was a boss with a sheet in his fist and no phone. No Claude calls."""
import re

from builder import acted, action

GRIP = re.compile(r"\b(?:ankles?|legs?|foot|feet)\b|\bcling\w*|\bclung\b|\bhang\w* on\b|\bhold\w* on\b|\bdragg?\w*", re.I)
LETS_GO = re.compile(r"\b(?:lets?|has let) go\b|\breleas\w+|\bgets? (?:back )?up\b|\bon (?:his|her|your|their) feet\b|\bstands?\b", re.I)
ON_GROUND = re.compile(r"\bsits? (?:\w+ ){0,2}on the (?:sidewalk|ground|floor|grass|street|pavement|rug|lawn|carpet)\b", re.I)
OUTDOORS = re.compile(r"\b(?:sidewalk|pavement|street|lawn|front yard|in front of (?:the|his|her|your|gus's) house)\b", re.I)
FROM_INSIDE = re.compile(r"\bfrom (?:the )?inside\b|\b(?:steps?|goes|walks?|slips?|moves?) (?:back )?in(?:side)?\b", re.I)
COMES_OUT = re.compile(r"\b(?:opens?|comes?|steps?|walks?|leans?|peeks?|looks?|sticks?) (?:\w+ ){0,3}(?:out|outside|open|door|window)\b", re.I)
KEEPS_ON = re.compile(r"\b(?:keeps?|kept) (?:going|on|wrapping|winding)\b|\buntil you're\b", re.I)
KNEES = re.compile(r"\b(?:knees?|legs?|ankles?|shins?)\b", re.I)
WHOLE = re.compile(r"\b(?:whole body|head|eyebrows|arms|belly|mummy|neck|chin)\b", re.I)
NOTICE = re.compile(r"\b(?:notice|sign|poster)\b", re.I)
WORDS = re.compile(r"\b[A-Z][A-Z]{3,}(?: [A-Z]{2,}){0,3}\b")
ON_WALL = re.compile(r"\bon the wall\b|\bbeside them\b|\bwall beside\b", re.I)
AT_NOTICE = re.compile(r"\bpoints? (?:\w+ ){0,3}(?:notice|sign|poster)\b", re.I)
AT_DOOR = re.compile(r"\bpoints? (?:\w+ ){0,3}door\b", re.I)
KNOCKS = re.compile(r"\b(?:knock\w*|bump\w*|crash\w*|ram\w*|shov\w*|collid\w*|runs? into|walks? (?:\w+ ){0,3}into)\b", re.I)
HUGS = re.compile(r"\bhugs?\b|\bhugging\b|\bembrac\w*|\barms around\b", re.I)
PAGE = re.compile(r"\b(?:note|letter|paper|page|card|envelope|leaflet|flyer)\b", re.I)
HOLDS_UP = re.compile(r"\b(?:holds?|lifts?|raises?) (?:\w+ )?(?:up|(?:the|his|her|a|it)\b)", re.I)
ON_FLOOR_DOOR = re.compile(r"\b(?:broken|fallen|smashed) door\b|\bflat on (?:it|the door|top of it)\b", re.I)


def _spots(place):
    from builder import stage
    return stage.places()[place]["spots"]


# ------------------------------------------------------------------------------------------ the whole story
def settled(scenes):
    return one_wrapper(behind_doors(out_there(scenes)))


def out_there(scenes):
    """A scene that the plan puts in the living room while its pictures say sidewalk, between two scenes in the street, is in the street (cartoon 61, shots 5 and 6)."""
    out = []
    for i, s in enumerate(scenes):
        near = [q["place"] for q in scenes[max(0, i - 1):i + 2] if q is not s]
        if s["place"] == "living_room" and len(near) == 2 and set(near) == {"street"} and s["shots"] and OUTDOORS.search(s["shots"][0].get("shows") or "") and not any(x.get("action") for x in s["shots"]):
            spots = _spots("street")
            fit = lambda c: c if c["spot"] in spots else dict(c, spot="middle")      # noqa: E731
            s = dict(s, place="street", shots=[dict(x, cast=[fit(c) for c in x["cast"]], things=[fit(t) for t in x["things"]]) for x in s["shots"]])
        out.append(s)
    return out


def behind_doors(scenes):
    """Who went in and shut the door isn't seen from outside until they open it again or the story goes in (cartoon 61, shot 23)."""
    gone, out = set(), []
    for s in scenes:
        if s["place"] != "street":
            gone = set()
        shots = []
        for x in s["shots"]:
            text = acted.told(x)
            for who in [w for w in gone if w not in {c["who"] for c in x["cast"]} or COMES_OUT.search(x.get("deed") or "") and x.get("doer") == w or any(a.get("who") == w and a["do"] in ("open", "break through", "lean out") for a in x.get("action") or [])]:
                if who in {c["who"] for c in x["cast"]}:
                    gone.discard(who)
            hide = gone & {c["who"] for c in x["cast"]}
            if hide and len(hide) < len(x["cast"]):
                x = dict(x, cast=[c for c in x["cast"] if c["who"] not in hide], **({"action": [a for a in x["action"] if not hide & {a.get("who"), a.get("to")}]} if x.get("action") else {}))
            if s["place"] == "street":
                gone |= {a["who"] for a in x.get("action") or [] if a["do"] in ("close", "slam") and a.get("to") == "door" and a.get("who") and FROM_INSIDE.search(text) and "outside" not in f"{x.get('say')} {x.get('deed')}" and not acted.FROM_OUTSIDE.search(f"{x.get('say') or ''} {x.get('deed') or ''}")}
            shots.append(x)
        out.append(dict(s, shots=shots))
    return out


def one_wrapper(scenes):
    """"She bandages them, and keeps going until you're wrapped": first the knees, then all of him, and it's her who does it both times."""
    last, out = {}, []
    for s in scenes:
        shots = []
        for x in s["shots"]:
            acts, here = [], {c["who"] for c in x["cast"]}
            for a in x.get("action") or []:
                if a["do"] == "wrap" and a.get("to") and a.get("what"):
                    by = last.get((a["to"], a["what"]))
                    if by and by != a.get("who") and a.get("who") == a["to"] and (by in here or len(here) < 3) and KEEPS_ON.search(x.get("say") or ""):
                        if by not in here:
                            x = dict(x, cast=[*x["cast"], action._person(by, "right")])
                            here.add(by)
                        a = dict(a, who=by)
                    words = f"{x.get('deed') or ''} {x.get('touch') or ''}"
                    if by is None and KNEES.search(words) and not WHOLE.search(words):
                        a = dict(a, only="legs")
                    last[(a["to"], a["what"])] = a.get("who")
                acts.append(a)
            shots.append(dict(x, action=acts) if x.get("action") else x)
        out.append(dict(s, shots=shots))
    return out


# ------------------------------------------------------------------------------------------ one shot, by what is so already
def lets_go(p, x, mine):
    """Are the hands off her ankle again? Yes, when the plan's picture has them do something else."""
    if p["do"] != "hold on to" or not any(c["who"] == mine for c in x["cast"]):
        return False
    c = next(c for c in x["cast"] if c["who"] == mine)
    does, pic = {c["does"], (c.get("next") or {}).get("does")}, f"{x.get('deed') or ''} {x.get('shows') or ''}"
    return bool(pic.strip() and (LETS_GO.search(pic) and does & {"stand up", "stand", "sit", "kneel", "walk", "run"} or not GRIP.search(f"{x.get('say') or ''} {pic}")))


def meant(x, world, before, place):
    acts, cast = [dict(a) for a in x.get("action") or []], [dict(c) for c in x["cast"]]
    by, deed, say = {c["who"]: c for c in cast}, x.get("deed") or "", x.get("say") or ""
    doer = x.get("doer") if x.get("doer") in by else None
    more, things = {}, x["things"]
    drop = lambda test: [a for a in acts if a.get("kept") or not test(a)]      # noqa: E731
    for c in cast:                                                  # sitting there, and sitting there after that
        if c["does"] in ("sit", "kneel") and (c.get("next") or {}).get("does") == c["does"] and not c["next"].get("mood"):
            c["next"] = None
    had = {c["who"]: {c["does"], (c.get("next") or {}).get("does")} for c in (before or {}).get("cast") or []}
    for c in cast:
        if c["does"] == "kneel" and had.get(c["who"], set()) & {"crawl", "kneel"}:
            c["knelt"] = True                                       # already down there (shot 28)
        if c["does"] == "sit" and "sit" in had.get(c["who"], ()) and (c.get("next") or {}).get("does") in (None, "sit") and any(a["do"] == "wrap" and a.get("to") == c["who"] for a in acts):
            acts.insert(0, {"who": c["who"], "do": "sit", "what": None, "to": "floor", "with": None, "ends": "", "text": "", "word": "", "kept": True, "by": None})
    if doer and ON_GROUND.search(deed) and by[doer]["does"] in ("stand up", "stand", "sit"):
        by[doer].update(does="sit", next=None)
    push = next((a for a in acts if a["do"] == "push" and a.get("to") in by), None)
    if push and KNOCKS.search(f"{say} {deed}") and not HUGS.search(f"{say} {deed}"):      # chest first into her: that isn't a hug (shot 2)
        acts = drop(lambda a: a["do"] == "hug" and a.get("who") == push["who"] and a.get("to") == push["to"])
    for a in acts:                                                  # a hand for the key: the empty box goes on the ground (shot 16)
        if a["do"] == "give" and a.get("to") in by:
            for k, w in world.items():
                if w.get("held") == a["to"] and k != a.get("what") and k not in {t["kind"] for t in things} and action.can(k) and action.size(k)[0] * (w.get("size") or 1) > action.BOTH:
                    w.update(held=None, on=None, spot="behind" if place == "street" else "floor", place=place)
                    by[a["to"]]["holds"] = None
    from builder import hauling
    if doer and hauling.HEAD_HELD.search(f"{deed} {x.get('touch') or ''}"):      # both hands on the head, and not a slap on it (shots 15, 38 and 39)
        acts = drop(lambda a: a.get("who") == doer and a.get("to") == doer and a["do"] in ("feel", "slap", "pat", "tap", "rub"))
        if by[doer]["does"] == "stand up":
            by[doer].update(does="stand", next=None)
    # the same door only breaks once: from then on he lies on it
    down = world.get("door", {}).get("state") == "broken" and world["door"].get("place") == place
    if down and any(a["do"] == "break through" and a.get("to") == "door" for a in acts) and not re.search(r"\b(?:through|another|second|again)\b", say, re.I):
        who = next(a["who"] for a in acts if a["do"] == "break through")
        acts = drop(lambda a: a["do"] == "break through")
        if who in by:
            by[who].update(does="trip" if re.search(r"\b(?:land|fall|drop|flop)\w*", say, re.I) else "stand", next=None)
    if down and re.search(r"\bdoor\b", f"{deed} {x.get('shows') or ''} {x.get('touch') or ''}", re.I):
        world["door"]["new"] = True                                 # the picture says he stands or lies on it: so it's seen (shots 28 to 30)
    text = next(iter(WORDS.findall(say)), "")
    if doer and AT_NOTICE.search(f"{say} {deed}") and place != "street":      # it hangs on the wall and he points: not a sheet in his fist (shot 37)
        by[doer].update(holds=None, does="stand", next=None)
        acts = drop(lambda a: a.get("who") == doer and "notice" in (a.get("what"), a.get("to")))
        entry = action._entry(world, "notice", place, held=None, on="wall", spot="wall")
        entry["text"], entry["new"] = text or entry.get("text") or "", True
        acts.append({"who": doer, "do": "tap", "what": None, "to": "notice", "with": None, "ends": "", "text": "", "word": "", "aim": "point"})
        things = [t for t in things if t["kind"] not in ("notice", "sign")]
    elif doer and AT_DOOR.search(deed) and place == "street" and len(by) == 1 and not acts:
        by[doer].update(does="stand", next=None)
        acts.append({"who": doer, "do": "tap", "what": None, "to": "door", "with": None, "ends": "", "text": "", "word": "", "aim": "point"})
    if re.search(r"\b(?:on|answers?|by) the phones?\b|\bphones? (?:rings?|is ringing|keeps ringing)\b", say, re.I) and place != "street" and any(t["kind"] == "phone" and not t.get("text") for t in things) and len(cast) < 3:      # the last joke is the phone: then the wall behind it doesn't matter (shot 39)
        more["phone_seen"] = True
        things = [t for t in things if t["kind"] not in ("phone", "notice", "sign")]
    elif world.get("notice", {}).get("on") == "wall" and world["notice"]["place"] == place and re.search(r"\bnotice\b|\bposter\b", f"{deed} {x.get('shows') or ''}", re.I) and place != "street":
        world["notice"]["new"] = more["wall_seen"] = True           # still there in the next shot
    if place == "street" and any(t["kind"] == "clock" for t in things):
        more["street_clock"] = True
    for c in cast:                                                  # it stays in the hand while the shoulders go up (shot 6)
        if c["holds"] and PAGE.search(c["holds"]) and c["who"] == doer and c["does"] in ("shrug", "stand") and HOLDS_UP.search(deed):
            c.update(does="raise", next=None)
            if x["camera"]["shot"] in ("close", "face"):
                x = dict(x, camera=dict(x["camera"], shot="medium"))
    return dict(x, cast=cast, things=things, **more, **({"action": acts} if acts or "action" in x else {}))


# ------------------------------------------------------------------------------------------ the drawing order
def pages(order, shot):
    """A learned note with words of another story on it is a page with lines (it said DON'T in cartoon 61)."""
    own = (order.get("learned") or {}).get("thing") or {}
    said = set(re.findall(r"[a-z]+", " ".join(str(shot.get(k) or "") for k in ("say", "shows", "deed")).lower()))
    for kind, r in list(own.items()):
        if PAGE.search(kind) and isinstance(r, dict):
            keep = [p for p in r.get("parts") or [] if p.get("shape") != "text" or set(re.findall(r"[a-z]+", str(p.get("words") or "").lower())) <= said]
            if len(keep) != len(r.get("parts") or []):
                own[kind] = dict(r, parts=keep)


def street_clock(S, order, shot):
    """The clock in the street hangs on its own post over their heads, in the picture, and whoever points or looks at it does it up there: it stood on the sidewalk, half out of the picture (shots 7 and 24)."""
    p = next((p for p in order["props"] if p["kind"] == "clock"), None)
    if not shot.get("street_clock") or not p or not S.cast:
        return
    folk = sorted(S.cast, key=lambda w: S.at(w)[0])
    for i, who in enumerate(folk):                                  # left of it, close together
        c = S.cast[who]
        if not {"root", "seat", "ride"} & set(c.get("beats") or {}):
            c["at"] = [round(-.35 - .85 * (len(folk) - 1 - i), 3), -.1]
            c["turn"] = 24
    x = max(S.at(w)[0] for w in S.cast) + .85
    p.update(at=[round(x, 3), .35, 1.75], size=2.2, pole=True)
    told = acted.told(shot)
    who = shot.get("doer") if shot.get("doer") in S.cast else folk[-1]
    c = S.cast[who]
    u = min(.5, S.n * .35)
    if re.search(r"\bpoint\w*", told, re.I) and not {"R", "L"} & set(c.get("beats") or {}):
        cx, cy = S.at(who)
        far = max(.01, action.math.hypot(x - cx, .45))
        at = lambda r, z: action._w(cx + (x - cx) / far * r, cy + .45 / far * r - .5, z * S.h(who))      # noqa: E731
        c.pop("next", None)
        c["does"] = "stand"
        S.hand(who, "L", (max(.05, u - .3), None), (u, at(.62, 1.62)), (u + .15, at(.54, 1.56)), (S.n, at(.62, 1.62)))
    for w in S.cast:
        S.look(w, (0, "camera" if w == who else [*S.at(who), 1.4]), (u, [x, .2, 2.1]))
        S.see += [(S.at(w)[0], S.at(w)[1], 1.75 * S.h(w)), (S.at(w)[0] - .4, S.at(w)[1], .3)]
    S.see += [(x + .42, .35, 2.6), (x - .4, .35, 1.7)]


def phone_seen(S, order, shot):
    """The phone rings big on its own little table between them, in front of everybody."""
    if not shot.get("phone_seen") or not S.cast:
        return
    folk = sorted(S.cast, key=lambda w: S.at(w)[0])
    for i, who in enumerate(folk):
        c = S.cast[who]
        if not {"root", "seat", "ride"} & set(c.get("beats") or {}):
            k = -1 if i == 0 and len(folk) > 1 else 1
            c["at"], c["turn"] = [k * .82, .1], -k * 34
            S.see += [(k * 1.05, .1, .6), (k * .82, .1, 1.78 * S.h(who))]
            S.look(who, (0, [0, -.2, .95]))
    order["props"] = [p for p in order["props"] if p["kind"] != "phone"] + [{"kind": "desk phone", "at": [0, -.25, 0], "size": 1.0, "color": "", "seed": 0, "start": 0, "text": ""}]
    S.see += [(-.3, -.25, .3), (.3, -.25, 1.05)]


def walks_by(order, shot):
    """Who comes in and walks past two others does it in front of them, not behind their backs (shot 40)."""
    c = next((c for c in order.get("cast") or [] if c["who"] == shot.get("doer") and c["does"] == "walk" and not c.get("beats") and not c.get("next")), None)
    others = [q for q in order.get("cast") or [] if q is not c]
    if c and len(others) > 1 and not shot.get("action") and all(not {"root", "seat"} & set(q.get("beats") or {}) for q in others):
        c["at"] = [c["at"][0], round(min(q["at"][1] for q in others) - .6, 3)]


def rubs_knees(S, shot):
    """Sitting on the ground with a hand on each knee, which go to and fro (shot 10)."""
    for a in shot.get("action") or []:
        c = S.cast.get(a.get("who"))
        if c and a["do"] in ("rub", "pat", "feel") and a.get("part") == "knee" and a.get("to") == a["who"] and (c.get("beats") or {}).get("seat", {}).get("kind") == "sit":
            for s, k in (("R", -1), ("L", 1)):
                S.beats(a["who"]).pop(s, None)
                S.hand(a["who"], s, *[(.2 * i, {"j": a["who"], "part": f"knee {s}", "at": [0, -.07, .06 if i % 2 else -.04]}) for i in range(2 + int(S.n / .2))])


def pats_seat(S, shot):
    """The flat hand on the free seat beside them, while they look at the one they talk to: she turned her back to him and bent over the cushion (cartoon 70, shots 38 and 39)."""
    for a in shot.get("action") or []:
        c = S.cast.get(a.get("who"))
        seat = ((c or {}).get("beats") or {}).get("seat") or {}
        if not c or a.get("kept") or a["do"] not in ("pat", "tap", "feel", "touch", "rub") or a.get("to") not in ("couch", "bed") or seat.get("kind") != "sit":
            continue
        who, (x, y, z) = a["who"], seat["at"]
        others = [S.at(w)[0] for w in S.cast if w != who]
        k = 1 if others and others[0] < x else -1                   # on the side away from the others, where the free seat is seen
        side, t0 = "R" if k < 0 else "L", max(float(seat.get("t") or 0) + .3, .15)
        for q in ("R", "L", "lean"):
            c["beats"].pop(q, None)
        c["beats"]["root"] = [r for r in c["beats"]["root"] if r[0] <= t0]
        c["beats"]["root"][-1][3] = 0
        rows, i = [(t0, None)], 0
        while t0 + .25 + .2 * i < S.n + .2:
            rows.append((round(t0 + .25 + .2 * i, 3), action._w(x + k * .52, y - .12, z + (.16 if i % 2 else .02))))
            i += 1
        S.hand(who, side, *rows)
        S.contacts = [q for q in S.contacts if not (q["who"] == who and q.get("what") == a["to"] and q["with"] in ("R", "L"))]
        S.touch(min(S.n - .05, t0 + .25), who, side, a["to"], at=(x + k * .52, y - .12, z))
        c["beats"].pop("look", None)
        S.look(who, (0, [others[0], y, 1.3] if others else "camera"), (max(.1, S.n * .6), "camera"))
        S.see += [(x + k * .7, y, z), (x, y, 1.5)]


def notice_big(S, shot):
    """Words on a wall that the shot is about are as big as a face, beside the people and not behind them (shots 37 and 38)."""
    o = S.objects.get("notice")
    if not o or not S.wall or not o["text"].strip() or not o.get("taped") or o["at"][2] < 1 or len(S.cast) > 2 or not (NOTICE.search(acted.told(shot)) or o["text"].lower() in acted.told(shot).lower()):
        return
    if any(e["do"] in ("held", "worn") for e in o["events"]) or any(a.get("to") in ("door", "window") for a in shot.get("action") or []):
        return
    if S.wall["kind"] == "door":                                    # on a door it never grows wider than the door, and as big as in the shot before (cartoon 77, shots 13 to 19; acted._on_the_door)
        return
    x = S.wall["x"]
    o["size"], o["at"] = 2.4, [x, o["at"][1], 1.42]
    folk = sorted(S.cast, key=lambda w: S.at(w)[0])
    for i, who in enumerate(folk):
        c = S.cast[who]
        k = -1 if (i == 0 if len(folk) > 1 else S.at(who)[0] < x) else 1
        rows = (c.get("beats") or {}).get("root")
        if {"seat", "ride"} & set(c.get("beats") or {}) or rows and len({tuple(r[1:3]) for r in rows}) > 1:
            continue
        at, turn = [round(x + k * 1.08, 3), .1], -k * 20
        c["at"], c["turn"] = at, turn
        if rows:
            c["beats"]["root"] = [[r[0], *at, turn] for r in rows]
        S.see += [(at[0] + k * .2, at[1], .6), (at[0], at[1], 1.78 * S.h(who))]
    S.see += [(x - .66, o["at"][1], 1.8), (x + .66, o["at"][1], 1.0)]
