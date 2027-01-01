"""Who and what is carried, and when that is over: somebody in the arms gets down again, a couch goes up over the head, a room whose furniture is gone is empty, and a lawn sign is one sign.

In cartoon 60 the mailman took Gus in his arms in shot 25 and still had him there ten shots later: with a couch, a tv and a parcel in the same hands, and in an empty room full of furniture. The couch was lifted
by somebody lying in it, the wife's lawn sign was a sheet of paper in one shot and a board in the next, and what the plan had put on the table was still in the hands of who needed them. No Claude calls."""
import re

from builder import acted, action

BARE = re.compile(r"^(?:bare|empty|emptied|cleared) ", re.I)
CLEARED_OUT = re.compile(r"\b(?:empt(?:y|ied)|bare|cleared out|cleaned out|stripped)\b(?: \w+){0,2} (?:rooms?|house|flat|apartment|home|place|walls?|floor)\b|\bfurniture\b|\b(?:takes?|took|carr\w+|haul\w*|steals?|stole) (?:\w+ ){0,3}(?:everything|couch|sofa)\b", re.I)
IN_ARMS = re.compile(r"\b(?:in|into|from|out of|between|across) (?:\S+ ){0,3}arms\b|\bcarr(?:y|ies|ied|ying)\b|\bshoulders?\b|\bpiggy\w*|\bon (?:his|her|their|your|\w+'s) back\b|\boff the (?:floor|ground)\b|\b(?:lifts?|holds?|hoists?|scoops?|rocks?|swings?|whirls?|cradles?) (?:him|her|gus|the \w+)\b|\bup there\b|\brid(?:es|ing)\b", re.I)
HANDS_NEEDED = ("pick up", "give", "tear off", "put", "push", "drag", "throw", "attach", "wrap", "pour", "open", "close", "plant", "smash", "search")
LAWN = re.compile(r"\b(?:lawn|yard|garden|post|for sale|welcome)\b", re.I)
IN_HAND = re.compile(r"\bin (?:her|his|their|your|both|\w+'s) (?:\w+ )?(?:hands?|arms|fist)\b", re.I)
OUT_OF = re.compile(r"\b(?:out of|from|inside) (?:the|his|her|your|a|an) (?:\w+ )?(parcel|box|package|boxes|bag|bucket)\b", re.I)
AWAY = re.compile(r"\b(?:toward\w*|to|out|off|away|back|past|through)\b", re.I)
WIDE = 1.2                                                          # a thing this wide isn't held at the belly: it goes over the head
ROOM_THINGS = ("couch", "table", "lamp", "plant", "rug")
FREE = ("point", "shrug", "wave")


# ------------------------------------------------------------------------------------------ the whole story
def settled(scenes):
    return one_sign(emptied(scenes))


def emptied(scenes):
    """The rooms that are bare because everything was taken out of them, marked: the same room, without its furniture. A bare room in a story where nobody takes anything away is only the plan's wording."""
    seen, out = set(), []
    for s in scenes:
        name = str(s["place"]).replace("_", " ")
        if BARE.search(name) and BARE.sub("", name) in seen and any(CLEARED_OUT.search(f"{x.get('say') or ''}") for q in scenes for x in q["shots"]):
            s = dict(s, shots=[dict(x, emptied=True) for x in s["shots"]])
        else:
            seen.add(name)
        out.append(s)
    return out


def one_sign(scenes):
    """A sign that ends up on its post in the lawn is that board all along, also where the plan calls it a notice."""
    rows = [x for s in scenes for x in s["shots"]]
    boards = [a for x in rows for a in x.get("action") or [] if a["do"] == "plant" and a.get("what") == "sign"]
    texts = {str(a.get("text") or "").upper() for a in boards} | {str(t.get("text") or "").upper() for x in rows for t in x["things"] if t["kind"] == "sign"} | {""}
    own = [a for x in rows for a in x.get("action") or [] if "notice" in (a.get("what"), a.get("to"))]
    if not boards or any(str(a.get("text") or "").upper() not in texts for a in own) or any(t["kind"] == "notice" for x in rows for t in x["things"]) or any(a["do"] in ("attach", "tear off") for a in own):
        return scenes
    name = lambda k: "sign" if k == "notice" else k      # noqa: E731
    return [dict(s, shots=[dict(x, **({"action": [dict(a, what=name(a.get("what")), to=name(a.get("to"))) for a in x["action"]]} if x.get("action") else {})) for x in s["shots"]]) for s in scenes]


# ------------------------------------------------------------------------------------------ one shot, by what everybody has
def meant(x, world, place):
    """The shot with what the plan leaves out of the hands put down, and a bare room without its things."""
    if x.get("emptied"):
        for k in [k for k, w in world.items() if w["place"] == place and k not in action.WALLED and not w.get("held") and w.get("on") not in {c["who"] for c in x["cast"]} and not w.get("in_wall") and k != "hole"]:
            world.pop(k)
        for w in world.values():
            if w.get("held") and wide(w["kind"], w.get("size") or 1):
                w.update(held=None, place="gone")
    x = one_load(x, world, place)
    spots = {t["kind"]: t["spot"] for t in x["things"]}
    used = {n for a in x.get("action") or [] for n in (a.get("what"), a.get("to"), a.get("with"))}
    for k, w in world.items():                                      # "parcel on the couch": then it isn't in his hands any more (cartoon 60, shots 18 and 23)
        if k in spots and w.get("held") and not any(c["holds"] == k for c in x["cast"]) and k not in used and k != "sign":
            w.update(held=None, on=None, spot=spots[k], place=place)
    acts = x.get("action") or []
    keep = [a for a in acts if not _waves_it(a, x)]
    return x if len(keep) == len(acts) else dict(x, action=keep)


LIFTS = re.compile(r"\b(?:lifts?|raises?|holds?|hoists?|thrusts?) (?:\w+ ){1,3}(?:up|high|over (?:her|his|their) head)\b", re.I)


def one_load(x, world, place):
    """Two arms hold one couch: who reaches for the tv has brought the couch away (cartoon 60, shots 29 and 30). And what the picture starts with in their hands isn't picked up from the ground, nor is a box
    searched first when the thing comes out of it in the same shot (shots 7 and 35)."""
    acts, cast = x.get("action") or [], x["cast"]
    for a in acts:
        for k, w in world.items():
            if a["do"] in ("pick up", "tear off", "give") and w.get("held") == a.get("who") and a.get("what") != k and a.get("who") and wide(k, w.get("size") or 1) and w["place"] != "gone":
                w.update(held=None, place="gone", left=place)
                cast = [dict(c, holds=None) if c["who"] == a["who"] and c["holds"] == k else c for c in cast]
    first = re.split(r"\bthen\b[:,]?", x.get("shows") or "", flags=re.I)[0]
    has = {c["who"]: c["holds"] for c in x["cast"]}
    out = [a for a in acts if not (a["do"] == "pick up" and not a.get("kept") and a.get("what") and has.get(a.get("who")) in ({"sign", "notice"} if a["what"] in ("sign", "notice") else {a["what"]}) and IN_HAND.search(first) and not OUT_OF.search(acted.told(x))
                                   and re.search(rf"\b(?:{re.escape(a['what'])}{'|sign' if a['what'] == 'notice' else ''})\b", first, re.I))]
    shown = {a["who"] for a in acts if a not in out and a["what"] in ("sign", "paper", "notice") and LIFTS.search(f"{x.get('deed') or ''} {x.get('shows') or ''}")}
    cast = [dict(c, does="raise") if c["who"] in shown and c["does"] in ("stand", "hold", "hips") else c for c in cast]
    taken = {a.get("who") for a in out if a["do"] == "pick up"} if OUT_OF.search(acted.told(x)) else set()
    out = [a for a in out if not (a["do"] == "search" and a.get("who") in taken and a.get("to") in ("parcel", "boxes", "bucket"))]
    gone = [k for k, w in world.items() if w["place"] == "gone" and w.get("left") == place]
    return dict(x, cast=cast, **({"action": out} if acts else {}), **({"gone": gone} if gone else {}))


def _waves_it(a, x):
    """A pat on the box while the body waves, points or shrugs: the plan's touch, which hid what they do (cartoon 60, shot 3)."""
    from builder import having
    c = next((c for c in x["cast"] if c["who"] == a.get("who")), None)
    return bool(c and not a.get("kept") and a["do"] in having.GENTLE and a.get("to") not in (None, c["who"]) and not a.get("with") and c["does"] in ("wave", "point", "shrug", "cheer") and not (x.get("deed") or "") and not having.TOUCHES.search(x.get("say") or "")
                and a["to"] not in {q["who"] for q in x["cast"]} and a["to"] not in action.WALLED and a["to"] != "clock")


def wide(kind, size=1.0):
    return bool(kind and action.can(kind)) and kind not in (*action.WALLED, *action.VEHICLES) and action.size(kind)[0] * size > WIDE


def let_go(p, x, mine, other, acts):
    """Is who was carried on their own feet again? Yes, when the arms that held them do something else, and when the plan has a picture in words that says nothing of being carried."""
    here = {c["who"]: c for c in x["cast"]}
    if any(a.get("who") == other and not a.get("kept") and a["do"] in HANDS_NEEDED and a.get("to") != mine for a in acts) and "shoulder" not in str(p.get("ends") or ""):
        return True
    told = f"{x.get('say') or ''} {x.get('deed') or ''} {x.get('shows') or ''} {x.get('touch') or ''}"
    top = here.get(mine)
    return bool((x.get("shows") or "") and x.get("deed") and not IN_ARMS.search(told) and not (top and "carried" in (top["does"], (top.get("next") or {}).get("does"))))


def goes_on(pose, x, place, acts):
    """"Carries you like a baby", and again in the next shot but one: he has him in his arms already, so he isn't put down and picked up once more. Takes those out of acts."""
    from builder import relations
    again = set()
    for a in [a for a in acts if a["do"] in ("carry", "get on") and not a.get("kept")]:
        r = relations.pair(a)
        p = pose.get(r[0]) if r else None
        if p and p.get("place") == place and relations.pair(p) and relations.pair(p)[:2] == r[:2]:
            acts.remove(a)
            again.add(r[0])
    return again


# ------------------------------------------------------------------------------------------ the choreography
def heave(S, a, t, end, place):
    """A couch or a bed: they get behind it, go down with it and up it goes over the head, and they march off with it when the words say so."""
    who, kind = a["who"], a["what"]
    o = S.objects[kind]
    o["at"] = [round(max(-.6, min(.6, o["at"][0])), 3), round(min(.5, o["at"][1]), 3), o["at"][2]]
    x, y, z = o["at"]
    w, d, h, mid = (v * o["size"] for v in action.size(kind))
    stand = (x, y + d / 2 + .12)
    reach = min(.42, w * .22)
    S.go(who, [[0, *stand, 0]])
    plan = action.fit([("down", .3, .15, False), ("grab", .15, .1, False), ("up", .45, .3, False), ("walk", .9, .3, True)], end - t)
    grab, up = t + plan["down"][1], t + plan["up"][1]
    S.go(who, [[round(grab, 3), *stand, 0], [round(up, 3), *stand, 0]])
    top = lambda q: action._b(q, -.06, 1.92)      # noqa: E731
    for s, q in (("R", -reach), ("L", reach)):
        S.hand(who, s, (max(0, t), None), (grab, action._w(x + q, y + d * .3, z + h * .55)), (grab + .06, action._w(x + q, y + d * .3, z + h * .55)), (up, top(q)), (S.n, top(q)))
    S.beats(who)["lean"] = [[round(t, 3), 0], [round(grab, 3), .5], [round(up, 3), -.04], [round(S.n, 3), 0]]
    S.event(kind, round(up - .04, 3), "held", by=who, hand="both", mode="up", off_by=[0, 0, .02])
    for i, u in enumerate((.25, .5, .75)):                          # up along the front of them, then over
        S.event(kind, round(grab + .06 + (up - grab - .1) * u * .9, 3), "rest", at=[round(x, 3), round(y + (stand[1] - y) * u * u, 3), round(z + (1.98 - z) * u, 3)], rot=[0, 0, 0])
    o["events"].sort(key=lambda e: e["t"])
    S.touch(grab, who, "both", kind, at=(x, y + d * .3, z + h * .55))
    S.look(who, (0, [x, y, z + h]), (up, "camera"))
    does, told = S.cast[who].get("does"), acted.told(S.shot)
    walks = {does, S.cast[who].get("was"), (S.cast[who].get("next") or {}).get("does") if isinstance(S.cast[who].get("next"), dict) else None} & {"walk", "run", "stagger"} or re.search(r"\b(?:carr\w*|march\w*|walk\w*|stagger\w*|goes)\b", told, re.I)
    S.cast[who].pop("next", None)
    k, far = 1 if x <= 0 else -1, 0
    if walks and S.n - up > .25:
        far = k * min(.9, .7 * (S.n - up))
        S.go(who, [[round(up + .05, 3), *stand, k * 40], [round(S.n, 3), stand[0] + far, stand[1] - .1, k * 40]])
    S.has[who] = kind
    beside(S, who, x, y, w)
    S.see += [(x - w * .42, y, .1), (x + w * .42, y, .1), (stand[0] - w * .42, stand[1], 1.95 + h), (stand[0] + w * .42 + max(0, far), stand[1], 1.95 + h)]


def beside(S, who, x, y, w):
    """Everybody else stands clear of it, in front to one side."""
    for i, (q, c) in enumerate((q, c) for q, c in S.cast.items() if q != who and not {"root", "seat", "ride"} & set(c.get("beats") or {})):
        k = -1 if c["at"][0] <= x else 1
        if abs(c["at"][0] - x) < w / 2 + .3 and c["at"][1] < y + 1.2:
            c["at"], c["turn"] = [round(x + k * (w / 2 + .35), 3), round(min(-.1, y - .2), 3)], -k * 40
            S.see.append((*c["at"], 1.7))


def held_up(S, who, kind):
    """Still over the head in the next shot."""
    if not wide(kind, S.objects[kind]["size"]):
        return False
    reach = min(.42, action.size(kind)[0] * S.objects[kind]["size"] * .22)
    S.event(kind, 0, "held", by=who, hand="both", mode="up", off_by=[0, 0, .02])
    for s, q in (("R", -reach), ("L", reach)):
        S.hand(who, s, (0, action._b(q, -.06, 1.92)), (S.n, action._b(q, -.06, 1.92)))
    x, y = S.at(who)
    S.see += [(x - .8, y, 2.7), (x + .8, y, 2.7)]
    S.has[who] = kind
    return True


READS = re.compile(r"\b(?:sign|board)\b", re.I)
SORRY = re.compile(r"\b(?:sorry|apolog\w*|forgive)\b", re.I)


def unsaid(order, shot):
    """No word on a sign that nobody said: it's blank, which is how the back of one looks (it said SORRY in cartoon 60, shots 7 and 35)."""
    if SORRY.search(f"{shot.get('say') or ''} {shot.get('joke') or ''} {shot.get('shows') or ''}"):
        return
    for o in order.get("objects") or []:
        if o["kind"] == "sign" and not str(o.get("text") or "").strip():
            o["text"] = " "
    for c in order.get("cast") or []:
        if "sign" in (c.get("holds") or {}) and not c.get("text"):
            c["text"] = " "


def board(S, shot):
    """The sign in the lawn that the shot is about stands between the people, big, with its words to us, and who reads it bends to it: it stood behind her back in the last eight shots of cartoon 60."""
    from builder import perform
    o = S.objects.get("sign")
    told = f"{shot.get('say') or ''} {shot.get('deed') or ''} {shot.get('shows') or ''}"
    if not o or o["events"] or not o["text"].strip() or o["size"] < perform.PLANTED or not READS.search(told) or not S.cast or S.wall:
        return
    free = [w for w, c in S.cast.items() if not {"seat", "ride"} & set(c.get("beats") or {}) and not ("root" in (c.get("beats") or {}) and w not in (shot.get("leans") or {}))]
    if len(free) < len(S.cast) or len(free) > 2:
        return
    folk = sorted(free, key=lambda w: S.at(w)[0])
    y = max(-.1, min(.3, min(S.at(w)[1] for w in folk)))
    o["size"], o["at"] = 1.9, [0, round(y + .35, 3), 0]
    reads = LEANS.search(shot.get("deed") or "") and shot.get("doer")
    for i, who in enumerate(folk):
        k = -1 if i == 0 else 1
        c, bent = S.cast[who], shot.get("leans") or {}
        c["at"], c["turn"] = [k * .88, round(y, 3)], -k * (62 if who == reads else 26)
        bent.pop(who, None)
        if who == reads:
            S.beats(who).pop("root", None)
            S.beats(who)["lean"] = [[0, 0], [round(min(.6, S.n * .3), 3), .22], [round(S.n, 3), .28]]
            S.look(who, (0, [0, y + .3, 1.25]))
        S.see += [(k * 1.05, y, .5), (k * .88, y, 1.75 * S.h(who))]
    S.see += [(-.55, y + .35, 1.6), (.55, y + .35, 1.6)]


LEANS = re.compile(r"\bleans? (?:\w+ ){0,3}(?:to|toward|in)\b|\breads?\b|\bbends?\b", re.I)
HEAD_HELD = re.compile(r"\b(?:clutch\w*|grabs?|grips?|holds?|claps?) (?:his|her|your|their) (?:own )?(?:\w+ )?head\b|\bhands? (?:on|at|to|against|around) (?:the sides of )?(?:his|her|your|their) (?:own )?(?:\w+ )?head\b", re.I)
POINTS_AT = re.compile(r"\bpoints? (?:\w+ ){0,2}at (?:his|her|your|the|gus)\b(?! (?:own|chest|clock|couch|door|parcel|box|sign|watch))", re.I)


def head_and_finger(S, shot):
    """Both hands on the head, or an arm that really goes to the other one's face, also from the knees (cartoon 60, shots 39 and 40)."""
    who, told = shot.get("doer"), f"{shot.get('deed') or ''} {shot.get('touch') or ''}"
    c = S.cast.get(who)
    if not c or {"R", "L", "ride", "lie"} & set(c.get("beats") or {}) or c.get("holds") or who in S.has:
        return
    n, does = min(.4, S.n * .25), (c["does"], *(c.get("next") or [])[:1])
    low = "kneel" in does or "sit" in does
    if HEAD_HELD.search(told):
        if not {"root", "seat"} & set(c.get("beats") or {}):        # from the side one hand hid the other, like a salute (cartoon 74, shot 12)
            c["turn"] = max(-22, min(22, c.get("turn") or 0))
        for s, k in (("R", -1), ("L", 1)):
            S.hand(who, s, (.05, None), (n, action._b(k * .3, -.12, 1.6)), (S.n, action._b(k * .3, -.12, 1.58)))
        return
    other = next((w for w in S.cast if w != who), None)
    if other and POINTS_AT.search(told) and "point" in (*does, c.get("was"), *(c.get("was_next") or [])[:1]):
        (x, y), (ox, oy) = S.at(who), S.at(other)
        far, k = max(.01, action.math.hypot(ox - x, oy - y)), -1 if ox <= x else 1
        at = lambda r, z: action._w(x + (ox - x) / far * r, y + (oy - y) / far * r - .1, z)      # noqa: E731
        z = 1.1 if low else 1.35
        S.hand(who, "L" if k > 0 else "R", (.05, None), (n, at(.6, z + .1)), (n + .15, at(.52, z + .06)), (S.n, at(.6, z + .1)))
        S.look(who, (0, [ox, oy, 1.45]))
        S.see.append((x + (ox - x) / far * .7, y, z + .2))


def out_of(S, a, t, end):
    """Out of the box somebody holds or that stands there: the hand goes in, and it comes out with the thing in it. True when it's so."""
    who, kind = a["who"], a["what"]
    m = OUT_OF.search(acted.told(S.shot))
    owner = lambda k: next((w for w, h in S.has.items() if h == k and w in S.cast), None) or next((w for w, c in S.cast.items() if k in (c.get("holds") or {})), None)      # noqa: E731
    box = next((k for k in dict.fromkeys([*S.objects, *(h for c in S.cast.values() for h in c.get("holds") or {})]) if k != kind and m and action.SAID_AS.get(m.group(1).lower(), {"box": "parcel", "package": "parcel"}.get(m.group(1).lower(), m.group(1).lower())) == k), None)
    if not box or S.has.get(who) in (kind, box):
        return False
    owner = owner(box)
    if owner == who:
        return False
    if owner:
        ox, oy = S.at(owner)
        k = action._side(S, who, ox)
        S.go(owner, [[0, ox, oy, k * 40]])
        r = action.math.radians(k * 40)
        mid = (ox + action.math.sin(r) * .42, oy - action.math.cos(r) * .42, 1.12 * S.h(owner))
        stand = (ox + k * .95, oy - .02)
    else:
        bx, by, bz = S.objects[box]["at"]
        k = action._side(S, who, bx)
        mid, stand = (bx, by, bz + action.size(box)[2]), (bx + k * .55, by - .05)
    turn, dip = -k * 62, t + max(.25, (end - t) * .35)
    action._path(S, who, stand, turn, t, dip - .1, .5)
    S.objects[kind].update(events=[], at=[0, 0, -4])
    hand, how, rest = action._grip(S, who, kind, "R")
    S.hand(who, "R", (max(.02, dip - .3), None), (dip, action._w(*mid)), (dip + .15, action._w(mid[0], mid[1], mid[2] - .06)), (dip + .45, action._b(-.3, -.42, 1.42)), (S.n, action._b(-.3, -.42, 1.4)))
    S.event(kind, round(dip + .16, 3), "held", by=who, hand="R", **action._grip(S, who, kind, "R")[1])
    S.go(who, [[round(dip + .3, 3), *stand, turn], [round(min(S.n, dip + .6), 3), *stand, -k * 24]])
    S.touch(dip, who, "R", box, at=mid)
    S.look(who, (0, [*mid]), (dip + .5, "camera"))
    S.see += [(*stand, 1.8 * S.h(who)), (stand[0] + k * .4, stand[1], 1.9), (mid[0] - k * .5, mid[1], 1.6), (mid[0], mid[1], .8)]
    S.has[who] = kind
    return True
