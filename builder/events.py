"""Events that take more than one body, or more than one room: somebody falls into the basement, a crowd presses in from every side, a man breaks out through his own door.

Cartoon 56 was finished with every shot of the first half in order, and still "it drops you into the basement" ended in the same sunny room with a hole in its wall; "they squeeze in around you from every
side" was a crowd at the back with a free floor in front of it; "you run straight through your own front door" was a man who came in through it; "you hide the hammer behind your back" put it up his hoodie;
and an arm around her shoulders was a wrestling hold. Everything here goes by the words of the shot, for any story. No Claude calls."""
import re

from builder import acted, action

DOWN_THERE = re.compile(r"\b(?:basement|cellar|crawl ?space)\b", re.I)
UP_AGAIN = re.compile(r"\b(?:back upstairs|climbs? (?:back )?(?:up|out)|upstairs again|later|tomorrow|next (?:day|morning|week|month|year))\b", re.I)
BEHIND_BACK = re.compile(r"\bbehind (?:his|her|your|their|gus's) (?:own )?back\b", re.I)
SQUEEZE = re.compile(r"\b(?:squeez\w*|cram\w*|crowd\w* (?:around|in|round)|pack\w* (?:in|around|together)|press\w* in|clos\w* in|surround\w*|push\w* in|from (?:every|all) sides?|all around (?:you|him|gus))\b", re.I)
MANY = re.compile(r"\b(?:the )?(?:whole|entire) (?:\w+ )?(?:street|block|town|neighbou?rhood|building|family|office|city|village)\b|\beverybody\b|\beveryone\b|\ball the neighbou?rs\b|\ba crowd\b", re.I)
INVITES = re.compile(r"\b(?:invit\w*|wav\w* (?:\w+ ){1,3}in|calls? (?:\w+ ){1,3}(?:in|over)|lets? (?:\w+ ){1,4}in)\b", re.I)
SAGS = re.compile(r"\b(?:floor\w*|floorboards?|boards?)\b[^.]*\b(?:sag\w*|bend\w*|crack\w*|creak\w*|groan\w*|give\w*|holding|hold|split\w*|tremble\w*|shak\w*)\b|\bcracks? (?:\w+ ){0,3}(?:in|across|through|around) the (?:floor|boards)\b", re.I)
ARM_AROUND = re.compile(r"\barms? (?:\w+ ){0,2}(?:around|round|over) (?:\S+ ){1,2}(?:shoulders?|waist)\b|\bone arm (?:around|round)\b|\barm in arm\b|\barms? around (?:the|his|her|each) \w+\b(?! neck)", re.I)
OUTWARD = re.compile(r"\b(?:out (?:of|into|onto|through|to) (?:the|your|his|her)|outside|onto the (?:street|porch|sidewalk|lawn)|(?:own|your) (?:\w+ )?(?:front )?door)\b", re.I)
MARKS = ("butts", "rams", "at_held", "small", "cracks", "clamped", "sniffs", "gazes_up", "tipped", "slides_off", "ear_on", "palms", "prone", "holds_to", "grabs_head", "gives_all", "kneels_up", "sweeps", "by_face", "looks_over", "roars", "overhead", "squeezed", "invited", "sags", "behind", "leans", "down", "bath", "doorstep", "street_clock", "phone_seen", "points_down", "climbs", "nods", "shakes", "eyes_shut", "shrugs", "comes", "walks_off", "flings", "prays", "gasps", "goes_home", "in_mouth", "walled", "locked", "banged", "cups", "backs", "bursts", "lifts", "shows_page", "winks", "hugs_wall", "dusty", "ceiling_sags", "calls", "buried", "chatters")
PRESENTS = re.compile(r"\b(?:presents?|presenting|gestur\w*|shows? off|points? (?:at|to))\b", re.I)
AT_ONCE = ("stomp", "jump")      # what the words tell by its name comes first in the shot, not after something else


# ------------------------------------------------------------------------------------------ from shot to shot
def fallen(scenes):
    """The same scenes, where whoever fell into the basement is there from the next shot on, with the hole they came through in the ceiling. The plan went on in the room upstairs, sunny window and all."""
    from builder import lasting
    out, down, gone = [], None, set()                                            # down = the room they fell out of, as long as they're under it

    def below(s, rows):
        for x in rows:                                              # she looks at the smashed wall of the room upstairs: that's up there (cartoon 87, shot 18: she sat in the ceiling again)
            up = s["place"] != "basement" and _up_there(x, gone)
            if out and out[-1].get("split") is s and (out[-1]["place"] == "basement") != up:
                out[-1]["shots"].append(x if up else _below(x))
            else:
                out.append(dict(s, split=s, **({} if up else {"place": "basement"}), shots=[x if up else _below(x)]))

    for i, s in enumerate(scenes):
        home, rows = lasting._home(s["place"]), s["shots"]
        if down and UP_AGAIN.search(" ".join(str(x.get("say") or "") for x in rows)) or s["place"] != "basement" and home != down:
            down = None
        if down:
            below(s, rows)
            continue
        k = next((k for k, x in enumerate(rows) if any(a["do"] == "fall through" for a in x.get("action") or [])), None)
        if k is None:
            out.append(s)
            continue
        after = [*rows[k + 1:], *(x for q in scenes[i + 1:i + 3] for x in q["shots"])][:4]
        if not any(DOWN_THERE.search(f"{x.get('say') or ''} {x.get('shows') or ''}") for x in [rows[k], *after]):
            out.append(s)
            continue
        down, gone = home, {c["who"] for c in rows[k]["cast"]} - set(rows[k].get("stay_up") or [])
        out.append(dict(s, shots=rows[:k + 1]))
        if rows[k + 1:]:
            below(s, rows[k + 1:])
    return [{k: v for k, v in s.items() if k != "split"} for s in out]


def _up_there(x, gone):
    """Is it only about who stayed upstairs, at the wall up there?"""
    return bool(x["cast"]) and not gone & {c["who"] for c in x["cast"]} and bool(re.search(r"\b(?:her|his|the|your|their) (?:\w+ )?wall\b", f"{x.get('say') or ''} {x.get('deed') or ''}", re.I)) and not re.search(r"\bthrough the (?:\w+ )?(?:hole|floor|ceiling)\b|\bdown\b", str(x.get("deed") or ""), re.I)


def _below(x):
    """A shot of the room upstairs, down in the basement: the hole is in the ceiling, and who isn't down there looks in through it."""
    from builder import stage
    spots = stage.places()["basement"]["spots"]
    at = lambda q: dict(q, spot=q["spot"] if q["spot"] in spots else "middle")      # noqa: E731
    return dict(x, overhead=True, cast=[at(c) for c in x["cast"]], things=[at(t) for t in x["things"] if t["kind"] not in ("hole", "crowd") and not action.BROKEN_DOOR.search(t["kind"]) and not re.search(r"\b(?:door|floor)\b", t["kind"])])


def meant(x, was=None, then=None):
    """The shot with what its words tell. was, then = the shots before and after it in this place."""
    said, text = f"{x.get('say') or ''} {x.get('deed') or ''}", acted.told(x)
    acts, cast, more = list(x.get("action") or []), [dict(c) for c in x["cast"]], {}
    by = {c["who"]: c for c in cast}
    crowd = any(t["kind"] == "crowd" for t in x["things"])
    for c in cast:                                                  # "you stomp" and the plan has a jump before it
        nxt = (c.get("next") or {}).get("does")
        if nxt in AT_ONCE and c["does"] != nxt and re.search(rf"\b{nxt}", said, re.I) and not re.search(rf"\b{re.escape(c['does'])}", said, re.I):
            c["does"], c["next"] = nxt, None
    for a in list(acts):
        if a["do"] == "hide" and a.get("what") and a.get("who") in by and BEHIND_BACK.search(text):
            acts.remove(a)                                          # not up the hoodie
            by[a["who"]]["holds"] = by[a["who"]]["holds"] or a["what"]
            more["behind"], more["hides"] = {a["who"]: a["what"]}, True
        elif a["do"] in ("hug", "support") and a.get("to") in by and (ARM_AROUND.search(text) or acted.ONE_ARM.search(said)) and not re.search(r"\bhugs?\b(?!.*\bwith one arm\b)|\bcan hardly\b|\bwounded\b|\blimp", said, re.I):
            acts[acts.index(a)] = dict(a, do="hug", beside=True)
        elif a["do"] == "break through" and a.get("who") in by and _was_inside(a["who"], x, was, then):
            acts[acts.index(a)] = dict(a, out=True)
    if "behind" not in more and was and was.get("behind") and BEHIND_BACK.search(x.get("shows") or ""):      # and there it stays while he talks
        more["behind"] = {w: k for w, k in was["behind"].items() if w in by and not any(a.get("who") == w and k in (a.get("what"), a.get("with")) for a in acts)}
        for w, k in more["behind"].items():
            by[w]["holds"] = by[w]["holds"] or k
    if crowd and SQUEEZE.search(said):
        more["squeezed"] = next((w for w in ("gus", x.get("doer")) if w in by), cast[0]["who"] if cast else None)
        acts = [a for a in acts if not (a["do"] in ("hug", "shake", "push", "pull", "poke", "tap", "lean on") and a.get("to") in by and a.get("who") in by and not re.search(rf"\b{a['do']}", x.get("say") or "", re.I))]
    elif INVITES.search(said) and MANY.search(said):
        more["invited"] = True
        acts = [a for a in acts if not (a["do"] in ("drag", "pull", "push", "hug") and a.get("to") in by)]
    falls = then and any(a["do"] == "fall through" for a in then.get("action") or [])
    if falls and SAGS.search(text) and not any(a["do"] == "fall through" for a in acts):
        more["sags"] = True
        acts = [a for a in acts if a.get("to") != "floor"]
        for c in cast:
            if c["does"] in ("kneel", "stagger") or (c.get("next") or {}).get("does") == "kneel":
                c["does"], c["next"] = "stagger" if _knows("stagger") else "stand", None
    if not more and cast == x["cast"] and len(acts) == len(x.get("action") or []) and all(a is b for a, b in zip(acts, x.get("action") or [])):
        return x
    return dict(x, cast=cast, **more, **({"action": acts} if acts or "action" in x else {}))


def _knows(does):
    from builder import stage
    return does in stage._does()


def _was_inside(who, x, was, then):
    """Is it their own door, from the inside? They were in this room before, or the words say so, and the next shot is out there."""
    here = bool(was) and any(c["who"] == who for c in was["cast"])
    return here and bool(OUTWARD.search(f"{x.get('say') or ''} {x.get('deed') or ''}")) and not re.search(r"\b(?:bursts?|comes?|crash\w*|runs?) in(?:to|side)?\b", x.get("say") or "", re.I)


# ------------------------------------------------------------------------------------------ the choreography
def acts(S, a, t, end, place):
    """Plays an action that is another one here than its name says. True when it did."""
    if a["do"] == "peek out" and S.shot.get("overhead") and a["who"] in S.cast:
        look_down(S, a, t, end)
    elif a.get("beside") and a.get("to") in S.cast and a["who"] in S.cast:
        arm_around(S, a, t, end)
    elif a["do"] in ("break through", "drive through") and not a.get("what") and S.shot.get("rams") == a["who"] and a["who"] in S.cast and S.wall:
        acted.rams(S, a, t, end, place)
    elif a.get("out") and a["who"] in S.cast and S.wall:
        break_out(S, a, t, end)
    else:
        return False
    return True


HOLE_UP = (.35, .85)             # where the middle of the hole in the basement's ceiling is, from us to the back, and how wide it is


def look_down(S, a, t, end):
    """Somebody lies up there on the floor and looks down through the hole in the ceiling, head and arms hanging in."""
    who = a["who"]
    y, r = HOLE_UP
    up = S.up = [*getattr(S, "up", []), who]
    for i, w in enumerate(up):
        x = round((i - (len(up) - 1) / 2) * (.62 if len(up) < 3 else .5), 3)
        c = S.cast[w]
        b = c.setdefault("beats", {})
        c.pop("shift", None)
        b["root"] = [[0, x, y + r + .1, 0]]
        b["seat"] = {"at": [x, round(y + r - .1, 3), 3.16], "kind": "stuck", "tip": 1.7, "t": 0, "quick": .35}
        c["looks"] = [[0, "camera"]]
        if c["does"] not in ("cheer", "wave"):
            c["does"] = "cheer" if "cheer" in (c.get("was"), (c.get("next") or [None])[0]) else "stand"
    S.faces.append((S.cast[who]["beats"]["root"][0][1], y, 2.8))
    S.see += [(-r, y, 3.02), (r, y, 3.02), (0, -.6, .02)]
    S.above = -1.0


def under_hole(S, order, shot):
    """The basement with the hole they fell through: who is down there is in front of it, never under the heads."""
    if not shot.get("overhead"):
        return
    y, r = HOLE_UP
    order["overhead"] = {"at": [0, y], "r": r if len(getattr(S, "up", [])) < 3 else r + .15}
    down = [c for w, c in S.cast.items() if w not in getattr(S, "up", [])]
    if getattr(S, "up", None):
        for i, c in enumerate(down):
            if not {"root", "seat", "ride"} & set(c.get("beats") or {}):
                c["at"] = [round((i - (len(down) - 1) / 2) * .8, 3), -.35]
                S.see += [(c["at"][0], -.35, 1.75), (c["at"][0], -.35, .05)]


def arm_around(S, a, t, end):
    """Side by side, both faces to us, one arm behind the other's back with the hand on the far shoulder."""
    who, to = a["who"], a["to"]
    (x0, y0), (x1, _) = S.at(to), S.at(who)
    k = 1 if x1 >= x0 else -1                                       # which side the one with the arm stands on
    y, gap = min(.1, y0), .57 * max(S.h(who), S.h(to), .9)
    mid = max(-.55, min(.55, x0 + k * gap / 2))
    at, was = round(t + min(.55, (end - t) * .4), 3), mid + k * (gap / 2 + .3)
    S.go(to, [[0, mid - k * gap / 2, y, k * 12], [S.n, mid - k * gap / 2, y, k * 12]])
    S.go(who, [[0, was, y + .06, -k * 30], [max(.02, t), was, y + .06, -k * 30], [at, mid + k * gap / 2, y + .06, -k * 12], [S.n, mid + k * gap / 2, y + .06, -k * 12]])
    side = "R" if k > 0 else "L"                                    # the arm next to them
    high = 1.24 * S.h(to)
    S.hand(who, side, (max(.02, at - .3), None), (at, {"p": to, "at": [-k * .02, .24, round(high + .08, 3)]}), (min(S.n - .02, at + .25), {"p": to, "at": [-k * .27, .02, round(high, 3)]}), (S.n, {"p": to, "at": [-k * .27, .0, round(high, 3)]}))
    S.beats(who)["lean"] = [[0, 0], [at, .04]]
    S.cast[to]["reel"], S.cast[who]["reel"] = [[0, 0], [at, k * .05]], [[0, 0], [at, -k * .06]]
    S.touch(at + .25, who, side, to, on=to, tool=.12)
    S.look(who, (0, [mid, y, 1.4]), (at + .2, "camera")), S.look(to, (0, "camera"))
    S.see += [(mid - k * (gap / 2 + .3), y, 1.75), (mid + k * (gap / 2 + .3), y, .3)]


def break_out(S, a, t, end):
    """From inside through the shut door: he runs at it with his back to us, it breaks out of its frame, and he goes down with it on the other side."""
    who, x = a["who"], S.wall["x"]
    at = round(t + max(.55, min(end - t - .6, (end - t) * .5)), 3)
    far, k = action.WALL_Y, -1 if S.at(who)[0] <= x else 1
    S.go(who, [[0, x + k * .55, -.75, 180 + k * 28], [max(.05, at - .5), x + k * .5, -.65, 180 + k * 28], [at, x, far - .22, 180], [min(S.n - .02, at + .4), x, far + .75, 180], [S.n, x, far + .85, 180]])
    S.beats(who)["lean"] = [[max(0, at - .5), .05], [at - .1, .42], [at + .4, .22]]
    S.cast[who]["next"] = None
    S.cast[who].pop("next")
    for s, q in (("R", -.2), ("L", .2)):
        S.hand(who, s, (max(0, at - .35), None), (at, action._b(q, -.42, 1.25)), (S.n, action._b(q * 1.4, -.5, 1.4)))
    S.look(who, (0, "camera"), (max(.1, at - .55), [x, far, 1.4]))
    S.event("door", max(.02, at - .04), "hit", way=1)
    S.event("door", at, "break", way=-1)
    S.wall["bright"] = True                                         # the street behind it, or he runs into the dark
    S.contacts.append({"t": at, "who": who, "with": "seat", "what": "door", "at": None, "own": True})
    S.shake = True
    for i, (w, c) in enumerate((w, c) for w, c in S.cast.items() if w != who):
        if "beats" not in c:
            c["at"], c["turn"] = [round(x - k * (1.0 + .3 * i), 3), .1], k * 40
            c["next"] = ["gasp", at]
    S.see += [(x + k * .75, -.7, 1.75), (x + k * .5, -.7, .05), (x - k * .55, far, 2.05), (x, far, .05)]


def behind_back(S, shot):
    """The thing goes round the hip and behind the back, and it's still seen sticking out there, with a face that knows nothing."""
    for who, kind in (shot.get("behind") or {}).items():
        c = S.cast.get(who)
        if not c or kind not in S.objects:
            continue
        x, y = S.at(who)
        away = [S.at(w)[0] for w in S.cast if w != who] or ([S.objects["hole"]["at"][0]] if "hole" in S.objects else [])
        k = 1 if not away or sum(away) / len(away) <= x else -1     # the side nobody stands on, or it's in front of them
        side = "L" if k > 0 else "R"
        aims = getattr(S, "aims", {}).get(who)                      # the arm that points goes on pointing
        if aims:
            side, k = ("L", 1) if aims == "R" else ("R", -1)
        S.objects[kind]["events"] = []
        S.event(kind, 0, "held", by=who, hand=side, **action._grip(S, who, kind, side)[1])
        for q in "RL":
            if q != aims:
                S.beats(who).pop(q, None)
        front, hid, t = action._b(k * .24, -.4, 1.12), action._b(k * .36, .24, .98), min(1.0, S.n * .5)
        rows = [(0, front), (max(.05, t - .5), front), (t - .2, action._b(k * .6, -.06, 1.0)), (t, hid), (S.n, hid)] if shot.get("hides") else [(0, hid), (S.n, hid)]
        S.hand(who, side, *rows)
        if "root" not in c["beats"]:
            c["turn"] = -k * 24                                     # so that what sticks out behind is on our side
        if not aims and PRESENTS.search(acted.told(shot)) or "point" in (c["does"], (c.get("next") or [None])[0]):      # the free hand, open, towards what it's about and not in anybody's face
            u = min(.7, S.n * .35)
            S.hand(who, "R" if k > 0 else "L", (.05, None), (u, action._b(-k * .44, -.34, .84)), (S.n, action._b(-k * .48, -.34, .88)))
            c.pop("next", None)
        c["does"] = "stand"
        S.look(who, (0, "camera"))
        S.see += [(x + k * .5, y, .9), (x - k * .45, y, 1.75), (x, y, .3)]


def UP_THERE(kind):
    """What the words say when this thing is up in the air. The plan's "notice" is "the heating bill" in the words (scoreboard 12, cartoon 33, shot 6)."""
    k = re.escape(kind) if kind not in ("notice", "paper", "sign") else rf"(?:{kind}|bill|letter|note|sheet|page|paper|invoice|list)"
    return re.compile(rf"\b{k}\b (?:\w+ ){{0,3}}(?:high|raised|(?:over|above) (?:his|her|your) head)\b|\b(?:raised|high) {k}\b|\b{k} up\b|\b(?:rais|hold|lift|thrust|stretch|wav)\w* (?:\w+ ){{0,2}}{k} (?:\w+ ){{0,2}}(?:high|up)\b", re.I)


def held_high(S, shot):
    """The words have it up in the air: then it's up there, whatever the other hand does (cartoon 56, shot 34: the hammer hung at the old man's tie)."""
    text = re.sub(r"\bwith (?:his|her|their) (?:\w+ )?(?:fist|arm|hand)s? (?:\w+ )?(?:high|up|raised)\b", "", acted.told(shot), flags=re.I)      # "beams at the phone with his fist high": the phone isn't (cartoon 72, shot 33)
    for who, c in S.cast.items():
        kind = next((k for k, o in S.objects.items() if any(e["do"] == "held" and e.get("by") == who for e in o["events"])), None)
        sheet = next((k for k in c.get("holds") or {} if k in ("notice", "paper") and k not in S.objects), None)
        if not kind and sheet and UP_THERE(sheet).search(text) and not {"R", "L"} & set(c.get("beats") or {}):
            kind, c["holds"] = sheet, {k: v for k, v in c["holds"].items() if k != sheet}
            action._add(S, dict(action._entry({}, kind, S.place), text=next((q.get("text") or "" for q in shot["cast"] if q["who"] == who), "")), {}, S.place)
            S.event(kind, 0, "held", by=who, hand="R", mode="up", yaw=0)
        if not kind or who in (shot.get("behind") or {}) or action.size(kind)[2] >= .6 or {"seat", "ride"} & set(c.get("beats") or {}):
            continue
        if {c["does"], c.get("was"), (c.get("next") or [None])[0], (c.get("was_next") or [None])[0]} - {None, "stand", "scream", "gasp", "laugh", "nod", "shake head", "hips", "raise", "cheer"}:
            continue                                                # the jump, the wave or the pouring has the arms already
        if not UP_THERE(kind).search(text):
            continue
        held = [e for e in S.objects[kind]["events"] if e["do"] == "held" and e.get("by") == who]
        if len(held) != 1 or len(S.objects[kind]["events"]) != 1 or held[0]["t"] > .1:      # it's used for something
            continue
        side, n = held[0]["hand"], -1 if held[0]["hand"] == "R" else 1
        if side == "both" or any(q["who"] == who and q["with"] == side and not q.get("end") for q in S.contacts):
            continue
        held[0].update(mode="up", yaw=0)
        held[0].pop("off_by", None)
        S.beats(who).pop(side, None)
        S.hand(who, side, (0, action._b(n * .42, -.3, 1.72)), (S.n * .5, action._b(n * .44, -.3, 1.82)), (S.n, action._b(n * .42, -.3, 1.74)))
        S.see.append((*S.at(who), 2.2 * S.h(who)))
        if kind in ("notice", "paper"):                             # all of it, by its lower edge
            held[0]["off_by"] = [0, -.04, .17]
            x, y = S.at(who)
            S.see += [(x + n * .85, y, 2.1 * S.h(who)), (x - n * .5, y, .9)]      # and the whole head beside it: the camera slid over to it and cut the page in two (cartoon 77, shot 38)


CLOSES_IN = re.compile(r"\b(?:clos(?:e|es|ing) in|step by step|(?:walk|com|mov|press)\w* (?:\w+ ){0,2}closer|walk\w* in on)\b", re.I)      # they're still coming while we look (scoreboard 12, cartoon 37, shot 30)


def people_around(S, order, shot):
    """The crowd where the words have it: pressed against him from every side, or coming up the street to the door."""
    mid = shot.get("squeezed")
    if mid in S.cast:
        x, y = S.at(mid)
        was = next((p for p in order["props"] if p["kind"] == "crowd"), {})
        low = "kneel" in (S.cast[mid]["does"], (S.cast[mid].get("next") or [None])[0]) or "seat" in (S.cast[mid].get("beats") or {})
        order["props"] = [p for p in order["props"] if p["kind"] != "crowd"] + [{"kind": "crowd", "at": [x, y, 0], "size": 2, "seed": 4, "color": "", "start": 0, "ring": .62, "press": round(S.n * .85 if CLOSES_IN.search(acted.told(shot)) else min(1.1, S.n * .5), 2), **({"far": 1.25} if CLOSES_IN.search(acted.told(shot)) else {}),
                                                                                **{k: True for k in ("quiet", "cold") if was.get(k)}, **({"open": True} if low else {})}]      # nobody in front of who is on their knees (cartoon 37, shot 32)
        beside = [w for w in S.cast if w != mid]
        for i, w in enumerate(beside):                              # who has a name is right beside him, turned to him
            c, k = S.cast[w], 1 if i % 2 == 0 else -1
            if not {"root", "seat", "ride"} & set(c.get("beats") or {}):
                c["at"], c["turn"] = [round(x + k * .74, 3), round(y + .2, 3)], -k * 62
                c["does"] = "stand" if c["does"] in ("walk", "run", "sneak", "march") else c["does"]      # he walked on, and right in front of whom they closed in on
                c["shift"] = [[0, k * .4, 0, 0], [round(min(1.1, S.n * .5), 2), 0, 0, 0]]
                c["looks"] = [[0, [x, y, 1.4]]]
        S.see += [(x - .8, y, 1.8), (x + .8, y, 1.8), (x, y, .35)]
        S.above = .7                                                # over the heads of those in front of him
        S.keys.append(((x, y - .3, 1.45), S.n * .6))
    elif shot.get("invited"):
        doer = shot.get("doer") if shot.get("doer") in S.cast else next((w for w in S.cast if w != "gus"), None)
        order["props"] = [p for p in order["props"] if p["kind"] != "crowd"] + [{"kind": "crowd", "at": [-.85, -.1, 0], "size": 1, "seed": 4, "color": "", "start": 0, "comes": round(min(1.6, S.n * .75), 2)}]
        late = round(min(1.6, S.n * .75), 2)
        for i, w in enumerate(w for w in S.cast if w != doer):      # they come from the left, whoever has a name first; Gus stands on the other side of the door
            c = S.cast[w]
            if {"root", "seat", "ride"} & set(c.get("beats") or {}):
                continue
            c["at"], c["turn"] = ([.92, .1], -30) if w == "gus" else ([-.42, round(-.25 - .3 * i, 3)], 58)
            if w != "gus":
                c["shift"] = [[0, -1.2, 0, 0], [late, 0, 0, 0]]
        if doer:
            c = S.cast[doer]
            for k in ("root", "R", "L", "lean", "look"):
                (c.get("beats") or {}).pop(k, None)
            c.update(at=[.3, .35], turn=-34, does="stand")
            c.pop("next", None), c.pop("shift", None)
            up, out, rows, t = action._b(.1, -.42, 1.35), action._b(-.62, -.3, 1.5), [(0, action._b(-.3, -.2, .9))], .3      # the whole arm, from out there to the door, again and again
            while t < S.n and len(rows) < 12:
                rows += [(t, out), (t + .32, dict(up, swing=1))]
                t += .64
            S.hand(doer, "R", *rows)
            S.look(doer, (0, [-1.6, -.6, 1.3]))
        S.see += [(-1.15, 0, 1.6), (1.05, .1, 1.75), (0, 0, .05)]
    if shot.get("sags") and S.cast:
        who = "gus" if "gus" in S.cast else next(iter(S.cast))
        x, y = S.at(who)
        S.decks.append({"path": [[0, 0, 0, 0, 0], *[[round(.35 + i * .3, 3), 0, 0, -.03 * (1 + i % 3), .035 * (1 if i % 2 else -1)] for i in range(max(1, int((S.n - .35) / .3)))], [round(S.n + .4, 3), 0, 0, -.09, .03]],
                        "who": [w for w in S.cast if w not in S.rides and abs(S.at(w)[0] - x) < .8], "things": [], "round": [x, y, 0], "pit": {"at": [round(x, 3), round(y - .1, 3)], "r": 1.0}})
        S.shake = True
        S.look(who, (0, "camera"), (min(.5, S.n * .3), [x, y - .7, 0]), (S.n * .7, "camera"))
        S.see += [(x - 1.0, y, 0), (x + 1.0, y, 0), (x, y, 1.75)]
