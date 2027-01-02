"""What a body says without touching anything, and how somebody goes through a door: pointing, beckoning, running out, diving out, pulling at the own clothes, leaning in to whisper.

In cartoon 57 "she points at the clock on the wall" was a tap on an alarm clock on the floor, "she waves her brother in" a wrestling hold, "she points past him at the empty doorway" a hand on a second,
smashed door with a pink wall around it, "you run out" somebody hidden behind the others and "you yank at your own hoodie" a laugh with both hands on the belly. The plan only knows verbs that touch; the
words of the shot say what is meant, so everything here goes by them, for any story. No Claude calls."""
import re

from builder import acted, action, aimed, perform

POINTS = re.compile(r"\bpoint(?:s|ing)?\b|\b(?:jabs?|jerks?|thrusts?) (?:a|an|his|her|their|your|one) (?:\w+ )?(?:finger|thumb|arm)\b|\bthumb (?:over|toward)|\b(?!throws? both (?:his |her )?arms up|flings? both (?:his |her )?arms up)(?:sweeps?|flings?|throws?|shoots?|swings?) (?:\w+ ){0,3}arms? (?:\w+ ){0,3}(?:out|at|toward|to)\b|\bpresent(?:s|ing)? (?:the|an?|somebody|someone|nobody)\b", re.I)
BECKONS = re.compile(r"\bbeckon\w*|\bwav(?:es?|ing) (?:\S+ ){0,3}(?:in|over|closer|inside)\b|\bcalls? (?:\S+ ){1,3}(?:in|over)\b", re.I)
DOORWAY = re.compile(r"\bdoor(?:way|frame| hole)?\b|\boutside\b", re.I)
GENTLE = ("tap", "feel", "hit", "push", "poke", "touch", "pat", "slap", "knock on", "lean on", "hug", "shake", "press", "stroke", "rub")      # what the plan writes for a gesture
PULLS = ("drag", "pull", "hug", "push", "tap", "pat")
GOES = r"(?:runs?|running|sprints?|rush(?:es)?|storms?|bolts?|dash(?:es)?|marches|walks?|steps?|sneaks?|flees?|trudges?|strolls?|struts?|shuffles?|stomps?|strides?)"
OUT = re.compile(rf"\b{GOES} (?:\w+ ){{0,3}}(?:out|outside)\b(?! of (?!(?:the |your |his |her |their |that )?(?:own )?(?:front )?(?:door\w*|house|home|room|living room|kitchen|building|office|shop|store|place)\b))|\b{GOES} (?:\w+ ){{0,2}}through the (?:\w+ ){{0,2}}door(?:way)?\b", re.I)
DIVES = re.compile(r"\b(?:hurl|throw|fling|launch|div|leap|jump)\w* (?:\w+ ){0,5}(?:out of|out|through) (?:the|your|his|her) (?:\w+ ){0,2}(?:door(?:way)?|house|home)\b", re.I)
IN = re.compile(rf"\b{GOES} (?:\w+ ){{0,2}}back in(?:side)?\b|\b(?:{GOES}|bursts?|comes?) (?:\w+ ){{0,1}}in(?:side)?(?=[.,!?]|$| and\b)|\b(?:{GOES}|bursts?|comes?) (?:\w+ ){{0,2}}(?:(?:in(?:side)?|into (?:the|your|his|her) (?:\w+ ){{0,3}}) ?through the (?:\w+ ){{0,2}}door(?:way)?\b|through the (?:\w+ ){{0,2}}door(?:way)? into (?:the|your|his|her|a) (?:\w+ ){{0,2}}(?:room|house|kitchen|home|flat|apartment|office)\b)", re.I)
IN_DOORWAY = re.compile(r"\b(?:in|on|at) the (?:\w+ )?(?:doorway|threshold)\b", re.I)
CARRIES_OUT = re.compile(r"\b(?:carr(?:y|ies|ying)|haul\w*|lug\w*|tak(?:es|ing)|drag\w*|wheel\w*|heav\w*) (?:\w+ ){1,7}(?:out (?:through|of) the (?:\w+ )?(?:door(?:way)?|house|room)|outside)\b", re.I)
OWN_CLOTHES = re.compile(r"\b(?:yank|pull|tug|grab|drag|haul|clutch|tear)\w* (?:\w+ ){0,5}(?:his|her|your|their) own (?:\w+ )?(?:hoodie|hood|shirt|collar|jacket|sweater|clothes|tie)\b", re.I)
OWN_HAND = re.compile(r"\bshak\w* (?:\w+ ){0,3}own (?:\w+ )?hand\b|\bgrabs? (?:his|her|your) own (?:\w+ )?hand\b|\bshak\w* hands with (?:him|her|your)self\b", re.I)
OVER_FACE = re.compile(r"\b(?:down over|over) (?:his|her|your|their|the) (?:whole |own )?(?:face|eyes|head and face)\b", re.I)
FANS = re.compile(r"\bfan(?:s|ning)? (?:\w+ ){0,3}(?:air|stink|smell|stench)\b|\bfan(?:s|ning)? (?:\w+ ){0,2}(?:face|himself|herself|yourself)\b", re.I)
CRIES = re.compile(r"\b(?:cry|cries|crying|sob\w*|weep\w*|bawl\w*|tears)\b", re.I)
WHISPERS = re.compile(r"\bwhisper\w*|\bbehind (?:his|her|a|the) (?:raised )?hand\b", re.I)
COMES_OFF = re.compile(r"\b(?:came|comes?|coming) (?:right |clean )?(?:off|out|away|loose)\b", re.I)


def meant(x, place):
    """The shot with the gesture its words tell, in place of a touch that looks like something else."""
    from builder import relations
    acts, cast = list(x.get("action") or []), [dict(c) for c in x["cast"]]
    by, more = {c["who"]: c for c in cast}, {}
    deed, said = x.get("deed") or "", f"{x.get('say') or ''} {x.get('deed') or ''}"
    who = x.get("doer") if x.get("doer") in by else cast[0]["who"] if len(cast) == 1 else None
    if not who or any(x.get(k) for k in ("overhead", "squeezed", "invited", "sags")):
        return _leans(x, cast, acts, more)
    me, mine = by[who], [a for a in acts if a["who"] == who and not a.get("kept")]
    drop = lambda verbs: [a for a in acts if not (a["who"] == who and a["do"] in verbs and not a.get("kept"))]      # noqa: E731
    still = lambda: me.update(does="stand", next=None)      # noqa: E731
    act = lambda **k: {"who": who, "do": "tap", "what": None, "to": None, "with": None, "ends": "", "text": "", "word": "", **k}      # noqa: E731
    calls = next((w for w in by if w != who and BECKONS.search(deed) and any(a["do"] in PULLS and a.get("to") == w for a in mine)), None)
    inside = relations.inside(place)
    if calls:                                                       # who is called over walks in while the arm waves
        acts = drop(PULLS)
        still()
        by[calls].update(does="walk", next=None)
        acts.append(act(to=calls, aim="call"))
    elif (POINTS.search(deed) or BECKONS.search(deed)) and all(a["do"] in GENTLE and not (a.get("to") in by and a["to"] != who and re.search(rf"\b{a['do'].split()[0]}", said, re.I)) for a in mine):
        rest = re.split(r"\b(?:point\w*|beckon\w*|arms?|thumb|finger|wav\w*|present\w*)\b", deed, maxsplit=1)[-1]
        named = [k for k in dict.fromkeys(a["to"] for a in mine) if k and k not in by and k not in ("wall", "floor", "air")]
        to = "door" if inside and DOORWAY.search(rest) else next((k for k in named if k in rest and not DOORWAY.search(k)), None)
        if to and (action.can(to) or to == "door"):
            acts = drop(GENTLE)
            still()
            acts.append(act(to=to, aim="beckon" if BECKONS.search(deed) else "thumb" if "thumb" in deed else "point"))
    elif inside and not x.get("walled") and me["does"] in ("stand", "walk", "turn", "look around", "hips", "wait", "talk", "wave", "stop", "present") and _stays_there(x, who, deed) and all(a["do"] in ("hide", "tap", "clutch") and a.get("to") in (None, who, "door", "floor") for a in mine) and not any(a["do"] in ("sit", "lie", "open", "close", "slam") and not a.get("kept") for a in acts):      # who stops in the doorway stood in the middle of the room (scoreboard 3, cartoon 38, shot 40)
        way = "stop" if re.search(r"\bstops?\b|\bon (?:his|her) way out\b", said, re.I) else "stay"
        acts = drop(("tap", "clutch"))
        still()
        acts.insert(0, act(do="open", to="door", way=way))
    elif inside and CARRIES_OUT.search(deed) and len(mine) == 1 and mine[0]["do"] in ("pick up", "clutch", "carry", "drag") and action.can(mine[0].get("what") or ""):      # the driver only picked them up (shot 37)
        acts = drop((mine[0]["do"],))
        still()
        me["holds"] = mine[0]["what"]
        acts.insert(0, act(do="open", to="door", way="out", what=mine[0]["what"]))
    elif inside and IN.search(deed) and re.search(r"\bdoor", deed, re.I) and len(mine) == 1 and mine[0]["do"] == "put" and mine[0].get("to") == "floor" and (me.get("holds") == mine[0].get("what") or not me.get("holds") and mine[0].get("what") in ("box pile", "boxes")):      # walking in with the suitcase is the picture, not setting it down (shot 32)
        acts = drop(("put",))
        still()
        pile = "boxes" if mine[0]["what"] in ("box pile", "boxes") else None      # the tower is in her arms, not on the rug before she came (shot 11)
        if pile:
            me["holds"] = pile
        acts.insert(0, act(do="open", to="door", way="in", what=pile))
    elif inside and all(a["do"] in ("hide", "tap") for a in mine) and (DIVES.search(said) or OUT.search(said) or IN.search(said)) and not _more_to_do(me, said):
        way = "dive" if DIVES.search(said) else "in" if IN.search(said) else "out"
        acts = drop(("tap",))
        still()
        acts.insert(0, act(do="open", to="door", way=way))
    elif FANS.search(deed):                                         # before "one flat hand", which put it on the chest (scoreboard 2, cartoon 33, shot 8)
        acts = drop(GENTLE)
        mine = [a for a in acts if a["who"] == who and not a.get("kept")]
    elif OWN_HAND.search(deed) or OWN_CLOTHES.search(said) and all(a["do"] in GENTLE + PULLS for a in mine):
        acts = drop(GENTLE + PULLS)
        still()
        acts.append(act(to=who, part="chest", own="hand" if OWN_HAND.search(deed) else "clothes"))
    if FANS.search(deed) and me["does"] in ("wave", "stand", "sit", "talk") and not mine:      # a flat hand in front of the face, not a hello (cartoon 33, shot 7)
        me.update(does="fan", next=None if (me.get("next") or {}).get("does") in ("wave", "fan") else me.get("next"))
    if CRIES.search(said) and "cry" in (me["does"], (me.get("next") or {}).get("does")) and not re.search(r"\bwip\w*\b", said, re.I):      # a hand at the cheek hid the tears
        acts = [a for a in acts if not (a["who"] == who and a.get("to") == who and a["do"] in (*GENTLE, "wipe"))]
        then, low = (me.get("next") or {}).get("does"), "kneel" in (me["does"], (me.get("next") or {}).get("does")) or me.get("knelt")
        me.update(does="kneel" if low else "cry", next=me["next"] if then and then != "cry" and perform.told_by(x.get("say") or "", then) else None,      # "you're crying, you're dancing"
                  body={**(me["body"] if isinstance(me.get("body"), dict) else dict.fromkeys(me.get("body") or [], 1.0)), "sob": 1.0})
    for i, a in enumerate(acts):
        if a["do"] == "put" and a.get("to") in by and a.get("what") and OVER_FACE.search(f"{deed} {a.get('ends') or ''}"):
            acts[i] = dict(a, over_face=True)
    return _leans(x, cast, acts, more)


def _stays_there(x, who, deed):
    """Whoever the shot is about is in the doorway: by the deed, or by the first look at it."""
    from builder import openhand
    name = openhand.NAMES.get(who, re.escape(who))
    return bool(IN_DOORWAY.search(deed) or re.search(rf"^\W*(?:{name}|her mom|his mom)\b[^.]{{0,24}}\bstands? in the (?:\w+ )?doorway\b", str(x.get("shows") or ""), re.I))


def _more_to_do(me, said):
    """"You walk in, and gasp": the walk is only how it starts, the door may stay out of it."""
    m = IN.search(said)
    return bool(m and "through" not in m.group(0) and "back" not in m.group(0) and not DIVES.search(said) and not OUT.search(said) and (me.get("next") or {}).get("does") not in (None, "stand", "look around", "stand up"))


def _leans(x, cast, acts, more):
    """"Leans in" is towards somebody; the drawing bent over sideways, away from the one it was meant for."""
    from builder import openhand
    alone = len(cast) == 1 and "lean in" in (cast[0]["does"], (cast[0].get("next") or {}).get("does")) and cast[0].get("at_thing") and not any(not a.get("kept") for a in acts)
    if alone and cast[0]["does"] != "lean in":                      # first the cheer, then down to the little chair; bent over he had his back to it, and to us (story 95)
        more["leans"] = {cast[0]["who"]: "then"}
        cast[0]["next"] = dict(cast[0]["next"], does="stand")
    elif len(cast) > 1 or alone:
        lean = {c["who"]: bool(WHISPERS.search(acted.told(x))) for c in cast if "lean in" in (c["does"], (c.get("next") or {}).get("does")) and not any(a["who"] == c["who"] and not a.get("kept") for a in acts)}
        doer, deed = x.get("doer"), x.get("deed") or ""
        me = next((c for c in cast if c["who"] == doer), None)
        if me and doer not in lean and me["does"] in ("stand", "talk", "hips") and not any(a["who"] == doer and not a.get("kept") for a in acts):      # "leans down to Gus": he stood upright before him (scoreboard 10, cartoon 37, shot 38)
            whom = next((c["who"] for c in cast if c is not me and re.search(rf"\b(?:leans?|bends?|stoops?|bows?) (?:\w+ ){{0,3}}(?:to|towards?|over|at|into) (?:the )?(?:{openhand.NAMES.get(c['who'], re.escape(c['who']))})\b", deed, re.I)), None)
            if whom:
                lean[doer], me["looks"] = False, whom
        for c in cast:
            if c["who"] in lean:
                c.update(does="stand" if c["does"] in ("lean in", "stand") else c["does"], next=None)
        if lean:
            more["leans"] = lean
    if not more and cast == x["cast"] and len(acts) == len(x.get("action") or []) and all(a is b for a, b in zip(acts, x.get("action") or [])):
        return x
    return dict(x, cast=cast, **more, **({"action": acts} if acts or "action" in x else {}))


def before_it(world, s):
    """In a scene that tells of earlier, what is broken by now and used in it was still whole ("you barely touched that door", in front of an empty doorway)."""
    if not any(x.get("when") == "earlier" for x in s["shots"]):
        return
    used = {("door" if action.BROKEN_DOOR.search(str(k)) else k) for x in s["shots"] for a in x.get("action") or [] for k in (a.get("what"), a.get("to")) if k}
    for k in [k for k, w in world.items() if w.get("on") == "door" and k in ("paper", "notice") and k not in used]:      # and nobody had taped a note to it yet (cartoon 77, shot 16)
        world.pop(k)
    if "door" in world:
        world["door"].pop("under", None)
    for k in used | {"door"}:                                        # nobody remembers a day on which the door was broken already (story 68, shot 38)
        if (world.get(k) or {}).get("state") in ("broken", "loose", "tipped"):
            world[k].update(state="whole", open=0)


def one_door(x, world):
    """The broken doorway is the front door they broke, not another door with a hole in it."""
    if "door" in {a.get("to") for a in x.get("action") or []} or (world.get("door") or {}).get("state") == "loose":
        x = dict(x, things=[t for t in x["things"] if not action.BROKEN_DOOR.search(t["kind"])])
    if (world.get("door") or {}).get("state") not in ("broken", "loose"):
        return x
    if not any(action.BROKEN_DOOR.search(str(a.get("to") or "")) for a in x.get("action") or []):
        return x
    return dict(x, action=[dict(a, to="door") if action.BROKEN_DOOR.search(str(a.get("to") or "")) else a for a in x["action"]])


FALLS = re.compile(r"\b(?:falls?|fell|down|breaks?|broke|off)\b", re.I)


def falls(x, a):
    """Kicked down or pushed over: the door doesn't just shake (cartoon 57, shots 35 and 37)."""
    return a.get("to") == "door" and a["do"] in ("kick", "push", "hit", "smash", "slap", "poke", "lean on") and bool(FALLS.search(f"{a.get('ends') or ''}") or re.search(r"\b(?:kick|push|knock|brok|break)\w* (?:\w+ ){0,3}door(?: down| over)?\b(?! open)", x.get("say") or "", re.I) and FALLS.search(x.get("say") or ""))


def door_falls(S, acts):
    """It goes over, away from whoever did it, and lies out there in the light."""
    a = next((a for a in acts if a.get("falls") and not a.get("kept")), None)
    if not a or not S.wall or S.wall["kind"] != "door" or S.wall.get("down") or "door" not in S.objects:
        return
    hits = [q["t"] for q in S.contacts if q["who"] == a["who"] and q["what"] == "door" and not q.get("end")] or [e["t"] for e in S.objects["door"]["events"] if e["do"] == "hit"]
    at = round(min(hits[0] if hits else S.n * .5, S.n - .5), 3)
    S.objects["door"]["events"] = [e for e in S.objects["door"]["events"] if e["t"] <= at]
    S.event("door", at + .02, "break", way=-1)
    S.wall["bright"], S.shake = True, True
    S.cast[a["who"]]["then"] = ["shocked", at]
    S.see += [(S.wall["x"], action.WALL_Y, 2.05), (S.wall["x"] + .45, action.WALL_Y, .05)]


def comes_off(x, a):
    return a["do"] in ("drag", "pull", "pick up", "tear off") and "door" in (a.get("to"), a.get("what")) and bool(COMES_OFF.search(acted.told(x)) or re.search(r"\bloose door\b", acted.told(x), re.I))


# ------------------------------------------------------------------------------------------ the choreography
def acts(S, a, t, end, place):
    """Plays an action that is another one here than its name says. True when it did."""
    from builder import having
    who = a["who"]
    if who not in S.cast:
        return False
    if a["do"] in ("feel", "poke", "tap", "touch", "pat", "press") and not a.get("kept") and a.get("to") in S.objects and acted.on_their_head(S, a, t, end):
        return True
    if a.get("aim") == "call" and a["to"] in S.cast:
        call_over(S, a, t, end)
    elif a.get("aims_at"):
        aimed.point(S, a, t, end)
    elif a.get("aim") == "point" and S.objects.get(a["to"], {}).get("broken") and a["to"] == "chair":      # what's left of it lies on the floor (cartoon 81, shot 4)
        aimed._point_down_at(S, who, t, end, S.objects[a["to"]]["at"])
    elif a.get("aim"):
        aim(S, a, t, end, place)
    elif a.get("way") and S.wall:
        doorway(S, a, t, end)
    elif a.get("bell") and S.wall:
        having.rings(S, a, t, end)
    elif a.get("own") in ("up", "high", "wave", "palm", "stop", "thumb", "finger", "me", "at", "shrug"):
        having.arm(S, a, t, end)
    elif a.get("own") == "clothes":
        own_clothes(S, a, t, end)
    elif a.get("own") == "hand":
        own_hand(S, a, t, end)
    elif a.get("over_face") and any(e["do"] == "worn" and e.get("by") == who for e in S.objects.get(a["what"], {}).get("events") or []):
        over_face(S, a, t, end)
    elif a.get("comes_off") and S.wall and not S.wall.get("down") and not S.wall.get("loose"):
        pulls_off(S, a, t, end)
    elif S.wall and S.wall.get("loose") and a["do"] in ("lean on", "hold on to", "feel", "tap", "drag") and a.get("to") == "door":
        holds_door(S, who)
    else:
        return False
    return True


def _others(S, who, x, k, y=.05):
    """The others stand on the other side of x, out of the way, and look at it."""
    for i, (w, c) in enumerate((w, c) for w, c in S.cast.items() if w != who):
        if not {"root", "seat", "ride"} & set(c.get("beats") or {}) and w not in S.rides:
            c["at"], c["turn"] = [round(x - k * (.95 + .5 * i), 3), round(y - .1 * i, 3)], k * 42
            S.see += [(c["at"][0], y, 1.75), (c["at"][0], y, .3)]


def _arm(S, who, k, t, end, how):
    """One arm out to the side k (-1 = our left), as long as the shot goes on, and somewhere near the start: the pose is the message."""
    side, u = "R" if k < 0 else "L", round(t + min(.55, (end - t) * .35), 3)
    rows = [(max(.03, u - .32), None), (max(.05, u - .14), action._b(k * .3, -.3, 1.2))]
    if how == "thumb":                                              # the fist beside the shoulder, jerked out twice
        rows += [(u, action._b(k * .5, .02, 1.42))]
        for i in range(1, 1 + int(max(0, S.n - u - .1) / .24)):
            rows.append((u + .24 * i, action._b(k * (.36 if i % 2 else .52), .0, 1.4 if i % 2 else 1.44)))
    elif how in ("beckon", "call"):                                 # high, and in to the chest again
        rows += [(u, action._b(k * .62, -.18, 1.62))]
        for i in range(1, 1 + int(max(0, S.n - u - .1) / .28)):
            rows.append((u + .28 * i, action._b(k * (.3 if i % 2 else .62), -.36 if i % 2 else -.18, 1.42 if i % 2 else 1.62)))
    else:
        rows += [(u, action._b(k * .68, -.06, 1.42)), (S.n, action._b(k * .68, -.06, 1.45))]
    S.beats(who).pop(side, None)
    S.hand(who, side, *rows)
    S.aims = {**getattr(S, "aims", {}), who: side}
    x, y = S.at(who)
    S.see += [(x + k * .72, y, 1.5), (x - k * .3, y, 1.8), (x, y, .3)]
    return u


def aim(S, a, t, end, place):
    """An arm at something that isn't touched: the empty doorway, the clock on the wall."""
    who, to = a["who"], a["to"]
    if to == "door" and S.wall:
        tx, ty, tz = S.wall["x"], action.WALL_Y, 1.2
        S.see += [(tx - .5, ty, 2.0), (tx + .5, ty, 2.0), (tx, ty, .1)]
    elif to in S.objects:
        o = S.objects[to]
        if S.wall and to == "clock":                                # it hangs up there, over the door when there is one
            o["at"], o["size"] = [round(S.wall["x"], 3), round(action.WALL_Y - .12, 3), 2.17 if S.wall["kind"] == "door" else 1.62], 1.9
        tx, ty, tz = o["at"]
        tz += action.size(to)[2] * o["size"] / 2
        S.see += [(tx - .2, ty, tz + .25), (tx + .2, ty, tz - .2)]
    else:
        tx, ty, tz = (.9 if S.at(who)[0] <= 0 else -.9), .6, 1.2
    k = 1 if S.at(who)[0] >= tx else -1                             # the side of it they stand on
    x, y = tx + k * .98, -.05
    S.cast[who]["at"], S.cast[who]["turn"] = [round(x, 3), y], -k * 16
    S.go(who, [[0, x, y, -k * 16], [S.n, x, y, -k * 16]])
    u = _arm(S, who, -k, t, end, a["aim"])
    _others(S, who, tx, k)
    other = next((w for w in S.cast if w != who), None)
    S.look(who, (0, [*S.at(other), 1.4] if other else "camera"), (u, [tx, ty - .3, tz]), (max(u + .5, S.n * .7), [*S.at(other), 1.4] if other else "camera"))
    S.contacts.append({"t": u, "who": who, "with": "seat", "what": to, "at": None, "own": True})


def call_over(S, a, t, end):
    """The arm goes up and waves them in, and they come."""
    who, to = a["who"], a["to"]
    x, k = S.at(who)[0], 1 if S.at(to)[0] >= S.at(who)[0] else -1
    x = round(max(-.35, min(.35, x)), 3)
    S.cast[who]["at"] = [x, -.1]
    S.go(who, [[0, x, -.1, k * 26], [S.n, x, -.1, k * 26]])
    u = _arm(S, who, k, t, end, "call")
    S.go(to, [[0, x + k * 2.3, .1, -k * 75], [max(.05, u - .1), x + k * 2.2, .1, -k * 75], [max(u + .5, S.n - .25), x + k * 1.12, .1, -k * 75], [S.n, x + k * 1.12, .1, -k * 45]])
    for w, c in S.cast.items():
        if w not in (who, to) and not {"root", "seat", "ride"} & set(c.get("beats") or {}):
            c["at"], c["turn"] = [round(x - k * .85, 3), 0], k * 30
            S.see.append((c["at"][0] - k * .25, 0, 1.75))
    S.look(who, (0, [x + k * 1.6, 0, 1.4]))
    S.see += [(x + k * 1.35, .1, 1.75), (x + k * 1.2, .1, .2)]
    S.contacts.append({"t": u, "who": who, "with": "seat", "what": to, "at": None, "own": True})


def doorway(S, a, t, end):
    """Out through the front door, in through it, or head first out of it, with nobody standing in front."""
    who, x, far = a["who"], S.wall["x"], action.WALL_Y
    k = -1 if S.at(who)[0] <= x else 1
    S.wall["bright"] = True                                         # daylight out there, or they run into the dark
    if not S.wall.get("down") and not S.wall.get("loose"):
        S.event("door", max(.02, t), "open", was=S.wall.get("open", 0), deg=95, secs=.18)
    if a["way"] == "in":
        go = [[0, x, far + 1.1, 0], [max(.1, S.n * .12), x, far + .8, 0], [max(.35, S.n * .38), x, far - .4, 0], [max(.5, S.n * .55), x + k * .3, -.45, k * 14], [S.n, x + k * .3, -.45, k * 14]]
        S.look(who, (0, "camera"))
        S.see += [(x + k * .3, -.45, 1.75), (x + k * .3, -.45, .05)]
    elif a["way"] in ("stay", "stop"):                              # on the threshold, all of the shot, or with the back to us until the head comes round
        at = round(min(.9, S.n * .4), 3)
        go = [[0, x, far - .05, k * 10], [S.n, x, far - .05, k * 10]] if a["way"] == "stay" else [[0, x + k * .15, far - .75, 180], [at, x, far - .05, 180], [round(at + .3, 3), x, far - .05, 180 - k * 125], [S.n, x, far - .05, 180 - k * 135]]
        S.look(who, (0, "camera") if a["way"] == "stay" else (0, [x, far + 1, 1.3]), (round(at + .3, 3), "camera"))
        S.see += [(x, far, 2.06), (x, far - .1, .05)]
    elif a["way"] == "out":
        go = [[0, x + k * .55, -.6, 180 + k * 30], [.08, x + k * .55, -.6, 180 + k * 30], [max(.4, S.n * .5), x, far - .1, 180], [max(.7, S.n * .8), x - k * .1, far + .95, 180], [S.n, x - k * 1.3, far + 1.25, 180 + k * 80]]
        S.look(who, (0, [x, far, 1.3]))
        S.see += [(x + k * .55, -.6, 1.75), (x + k * .55, -.6, .1)]
    else:                                                           # three steps, and then flat through the air
        jump = round(max(.35, S.n * .42), 3)
        land = round(min(S.n - .08, jump + .42), 3)
        go = [[0, x + k * .5, -1.0, 180 + k * 26], [.05, x + k * .5, -1.0, 180 + k * 26], [jump, x, -.1, 180], [land, x, far + .12, 180], [S.n, x, far + .16, 180]]      # his feet stay in the doorway: that's what is left to see
        S.beats(who)["dive"] = [[jump, 0, 0], [round((jump + land) / 2, 3), 1.25, .55], [land, 1.5, .1], [S.n, 1.5, .1]]
        for s, q in (("R", -.16), ("L", .16)):
            S.hand(who, s, (max(.02, jump - .2), None), (jump + .1, action._b(q, -.42, 1.8)), (S.n, action._b(q, -.42, 1.85)))
        S.look(who, (0, [x, far, 1.2]))
        S.see += [(x + k * .5, -1.0, 1.7), (x + k * .5, -1.0, .1)]
        S.shake = True
    S.go(who, go)
    _others(S, who, x, k, .15)
    for w, c in S.cast.items():                                     # they stay there: moved to the other side they stood in the way (cartoon 57, shot 22)
        if w != who and "beats" not in c:
            S.go(w, [[0, *c["at"], c["turn"]]])
            S.look(w, (0, "camera"), (.25, who))
    S.see += [(x - .5, far, 2.0), (x + .5, far, 2.0), (x, far, .05)]
    S.contacts.append({"t": round(S.n * .5, 3), "who": who, "with": "seat", "what": "door", "at": None, "own": True})


def own_clothes(S, a, t, end):
    """Both fists in the front of their own hoodie, and it jerks them forward, step by step."""
    who = a["who"]
    x, y = S.at(who)
    k = -1 if x > .1 else 1
    u = round(t + .3, 3)
    for s, q in (("R", -1), ("L", 1)):
        rows = [(max(.02, u - .25), None), (u, action._b(q * .09, -.33, 1.1))]
        for i in range(1, 1 + int(max(0, S.n - u - .05) / .22)):
            rows.append((u + .22 * i, action._b(q * .09, -.56 if i % 2 else -.36, 1.16 if i % 2 else 1.1)))
        S.beats(who).pop(s, None)
        S.hand(who, s, *rows)
    steps, lean = [[0, x, y, k * 28], [u, x, y, k * 28]], [[0, 0], [u, 0]]
    for i in range(1, 1 + int(max(0, S.n - u - .05) / .44)):
        steps.append([round(u + .44 * i - .2, 3), x + k * .14 * i, y - .1 * i, k * 28])
        lean += [[round(u + .44 * i - .22, 3), .42], [round(u + .44 * i, 3), .16]]
    S.go(who, steps)
    S.beats(who)["lean"] = lean
    S.look(who, (0, "camera"))
    S.contacts.append({"t": u, "who": who, "with": "seat", "what": who, "at": None, "own": True})
    S.see += [(x - k * .35, y, 1.85), (x + k * .7, y - .2, 1.2), (x, y, .55)]


def own_hand(S, a, t, end):
    """One hand has the other and pumps it up and down, up in front of the chest where it can be seen."""
    who = a["who"]
    x, y = S.at(who)
    u = round(t + min(.45, (end - t) * .3), 3)
    for s, q in (("R", -1), ("L", 1)):
        rows = [(max(.02, u - .3), None), (max(.04, u - .15), action._b(q * .4, -.45, 1.12)), (u, action._b(q * .045, -.56, 1.12))]
        for i in range(1, 1 + int(max(0, S.n - u - .05) / .17)):
            rows.append((u + .17 * i, action._b(q * .045, -.56, 1.24 if i % 2 else 1.0)))
        S.beats(who).pop(s, None)
        S.hand(who, s, *rows)
    S.go(who, [[0, x, y, 0]])
    S.look(who, (0, [x, y - .6, 1.1]), (max(u + .3, S.n * .6), "camera"))
    S.contacts.append({"t": u, "who": who, "with": "seat", "what": who, "at": None, "own": True})
    S.see += [(x - .4, y, 1.85), (x + .4, y, 1.85), (x, y, .6)]


def over_face(S, a, t, end):
    """What is on their head already is pulled down over the face, with both hands at the rim."""
    who, kind = a["who"], a["what"]
    x, y = S.at(who)
    u = round(t + min(.45, (end - t) * .3), 3)
    d = round(min(S.n - .15, u + .35), 3)
    for e in S.objects[kind]["events"]:
        if e["do"] == "worn" and e.get("by") == who:
            e["slide"] = [[u, 0, 1], [d, .19, 1.27]]
    for s, q in (("R", -1), ("L", 1)):
        S.beats(who).pop(s, None)
        S.hand(who, s, (max(.02, u - .3), None), (u, action._b(q * .36, -.16, 1.72)), (d, action._b(q * .37, -.18, 1.3)), (min(S.n - .02, d + .3), action._b(q * .37, -.18, 1.3)), (S.n + .3, None))
    S.go(who, [[0, x, y, 6]])
    S.look(who, (0, "camera"))
    S.contacts.append({"t": d, "who": who, "with": "seat", "what": kind, "at": None, "own": True})
    S.see += [(x - .35, y, 2.25), (x + .35, y, 2.25), (x, y, .75)]


LOOSE = (.62, .28, -.95)                 # a door out of its frame: how far beside the doorway its hinge side is, how far back, and how it's turned
DOOR_WIDE = .94


def _door_edge(S, k):
    """Where the free edge of the loose door is, on the side k of the doorway."""
    import math
    x = S.wall["x"] + k * LOOSE[0]
    return x + k * DOOR_WIDE * math.cos(LOOSE[2]), LOOSE[1] + DOOR_WIDE * math.sin(LOOSE[2])


def pulls_off(S, a, t, end):
    """The knob in the hand, one step back, and the whole door comes along."""
    who = a["who"]
    S.wall["x"] = x = -.42
    if "door" in S.objects:
        S.objects["door"]["at"][0] = x
    u, d = round(t + min(.4, (end - t) * .3), 3), round(min(S.n - .1, t + max(.8, (end - t) * .8)), 3)
    ex, ey = _door_edge(S, 1)
    S.event("door", u, "off", side=1, secs=round(d - u, 3), to=list(LOOSE))
    S.go(who, [[0, x + .85, .3, -65], [u, x + .85, .3, -65], [d, ex + .36, ey + .02, -58], [S.n, ex + .36, ey + .02, -30]])
    S.hand(who, "R", (max(.02, u - .3), None), (u, action._w(x + .42, action.WALL_Y - .1, 1.0)), (d, action._w(ex, ey - .03, 1.05)), (S.n, action._w(ex, ey - .03, 1.05)))
    S.beats(who)["lean"] = [[u, 0], [u + .15, -.2], [d, 0]]
    S.cast[who]["then"] = ["shocked", d]
    S.look(who, (0, [x + .4, action.WALL_Y, 1.0]), (d, "camera"))
    S.touch(u, who, "R", "door", at=(x + .42, action.WALL_Y - .1, 1.0))
    S.see += [(x - .5, action.WALL_Y, 2.05), (ex + .75, ey, 1.75), (ex + .4, ey, .05)]


def holds_door(S, who):
    """He stands there with the door in his hand, beside the empty doorway."""
    S.wall["x"] = x = -.42
    if "door" in S.objects:
        S.objects["door"]["at"][0] = x
    ex, ey = _door_edge(S, 1)
    S.go(who, [[0, ex + .36, ey + .02, -38], [S.n, ex + .36, ey + .02, -38]])
    S.beats(who).pop("R", None)
    S.hand(who, "R", (0, action._w(ex, ey - .03, 1.05)), (S.n, action._w(ex, ey - .03, 1.05)))
    for w, c in S.cast.items():
        if w != who and not {"root", "seat", "ride"} & set(c.get("beats") or {}):
            c["at"], c["turn"] = [round(x - .1, 3), -.2], 42
            S.see += [(x - .4, -.2, 1.75), (x - .1, -.2, .2)]
            if "point" in (c["does"], (c.get("next") or [None])[0]):      # at him, not across her own chest
                c.pop("next", None)
                S.go(w, [[0, round(x - .1, 3), -.2, 30]])
                _arm(S, w, 1, 0, S.n, "point")
                S.look(w, (0, [ex + .36, ey, 1.4]))
    S.touch(.1, who, "R", "door", at=(ex, ey - .03, 1.05))
    S.look(who, (0, "camera"))
    S.see += [(x - .5, action.WALL_Y, 2.05), (ex + .7, ey, 1.75), (ex + .4, ey, .05)]


EAR_ON = re.compile(r"\bears? (?:is |are |lies |pressed |flat |right |still )*(?:up )?(?:on|to|against|at) (?:the (?:side|top|lid) of )?(?:the |his |her |its |that |a )?(?:\w+ ){0,2}?(?:parcel|package|box|present|gift|envelope|bag)\b", re.I)


COCK = -.22                                                         # how far the head tips to the box at the ear


def ear_to_it(S, order, shot):
    """An ear on the box they hold: it's lifted to the side of the head with both hands. He held it before his stomach, and nobody could tell that he heard it jingle, the last joke of the story (cartoon 37, shot 42)."""
    if not EAR_ON.search(" ".join(str(shot.get(k) or "") for k in ("say", "deed", "touch"))):
        return
    for who, c in S.cast.items():
        kind = next((k for k, o in S.objects.items() if k in ("parcel", "boxes") and any(e.get("do") == "held" and e.get("by") == who for e in o["events"])), None)
        own = any(a.get("who") == who and a["do"] == "clutch" and a.get("what") == kind for a in shot.get("action") or [])      # he only pressed it to the chest (scoreboard 11, cartoon 37, shot 43)
        if not kind or not own and c.get("was") not in ("listen", "kneel", "stand", None) and c["does"] != "listen" or ({"seat", "ride"} if own else {"root", "seat", "ride"}) & set(c.get("beats") or {}):
            continue
        up, y = min(.45, S.n * .25), S.at(who)[1]
        c.setdefault("beats", {}).pop("R", None), c["beats"].pop("L", None)
        if own:
            S.contacts[:] = [q for q in S.contacts if q["who"] != who]
            c["beats"].pop("root", None), c["beats"].pop("lean", None)
        low = (-.1 if own else .16) if c["does"] == "kneel" else .2
        S.square = True
        c["turn"], order["camera"]["angle"] = 8, 6                 # seen from the front, the box beside the face and not before it
        S.hand(who, "R", (0, action._b(-.4, -.4, 1.0 + low)), (up, action._b(-.66, -.24, 1.2 + low)), (S.n, action._b(-.66, -.24, 1.2 + low)))      # from under it, the elbow bent: at arm's length it was a box he shows around (scoreboard 16, shot 39)
        S.hand(who, "L", (0, action._b(.1, -.42, 1.0 + low)), (up, None))      # one hand under it is enough: the other arm went right across his mouth (scoreboard 13, cartoon 37, shot 39)
        S.objects[kind]["events"] = [dict(e, off_by=[-.1, .2, .1] if low < .2 else [-.28, .1, .28]) if e.get("do") == "held" and e.get("by") == who else e for e in S.objects[kind]["events"]]      # beside the head, not before the face
        if c.get("mood") == "shocked":                              # he freezes with huge eyes: "dead inside" shut them halfway (scoreboard 15, cartoon 37, shot 39)
            c.pop("then", None)
            c["mood"] = "disbelief"                                   # and the mouth shut: he listens, he doesn't shout
        c["beats"]["cock"] = [[0, 0], [round(up, 3), COCK], [round(S.n, 3), COCK]]
        S.look(who, (0, "camera"))
        x = S.at(who)[0]
        S.see += [(x - .7, y, 1.5), (x + .4, y, 1.75), (x, y, .35)]
        S.contacts.append({"t": round(up, 3), "who": who, "with": "both", "what": kind, "at": None, "own": True})
        near = sorted((w for w, q in S.cast.items() if w != who and not {"root", "seat", "ride"} & set(q.get("beats") or {})), key=lambda w: abs(S.at(w)[0] - x))
        for i, w in enumerate(near):                                # the others lean in on the side that is free
            S.cast[w]["at"] = [round(x + .72 + .5 * i, 3), round(y + .1 + .2 * i, 3)]
            S.cast[w]["turn"] = -48
        return


def looked_at(S, order, shot):
    """What somebody looks at on purpose is in the picture: the suitcase that boomed like a drum was a corner at its edge (cartoon 97, shots 9 and 10)."""
    for c in shot.get("cast") or []:
        o = next((o for o in [*S.objects.values(), *order["props"]] if o["kind"] == c.get("at_thing")), None)
        if o and not o.get("events") and abs(o["at"][0]) < 1.2 and -1.2 < o["at"][1] < .7:
            w = .5 * action.size(o["kind"])[0] * (o.get("size") or 1)
            S.see += [(o["at"][0] + k * w, o["at"][1], .05) for k in (-1, 1)]


def lean_close(S, shot):
    """Bent forward to the other's ear, a hand beside the mouth when it's a whisper."""
    for who, whispers in (shot.get("leans") or {}).items():
        c = S.cast.get(who)
        if not c or {"root", "seat", "ride"} & set(c.get("beats") or {}):
            continue
        x, y = S.at(who)
        at = next((q.get("looks") for q in shot.get("cast") or [] if q["who"] == who), None)
        thing = next((c.get("at_thing") for c in shot.get("cast") or [] if c["who"] == who), None)
        prop = S.objects.get(thing) or next((p for p in S.props if p["kind"] == thing), None) if thing else None
        if prop and prop["at"][2] < .6:                             # down to the dog, with its face still to be seen: she bent over to Gus and stood in the dog (story 93)
            (ox, oy), wide = prop["at"][:2], action.size(thing)[0] * (prop.get("size") or 1) / 2
            k, u = 1 if x >= ox else -1, min(.6, S.n * .3)
            nx = round(ox + k * (wide + .62), 3)
            from_ = (c.get("next") or [0, 0])[1] if whispers == "then" else 0
            u = min(S.n - .05, from_ + u)
            if from_ > .5 and c["does"] == "cheer" and not c.get("holds"):      # both fists up till then
                for s, k_ in (("R", -1), ("L", 1)):
                    S.hand(who, s, (0, action._b(k_ * .42, -.2, 1.9)), (from_ * .3, action._b(k_ * .46, -.2, 2.12)), (from_ * .6, action._b(k_ * .42, -.2, 1.92)), (from_ * .9, action._b(k_ * .46, -.2, 2.1)), (u, None))
            S.go(who, [[0, nx + k * (0 if from_ else .1), oy + .12, -k * (20 if from_ else 62)], [from_, nx, oy + .12, -k * (20 if from_ else 62)], [u, nx, oy + .12, -k * 62], [S.n, nx, oy + .12, -k * 62]][1 if not from_ else 0:] if from_ else [[0, nx + k * .1, oy + .12, -k * 62], [u, nx, oy + .12, -k * 62], [S.n, nx, oy + .12, -k * 62]])
            S.beats(who)["lean"] = [[0, 0], [from_, 0], [u, .72], [S.n, .78]] if from_ else [[0, 0], [u, .72], [S.n, .78]]
            S.look(who, *([(0, "camera")] if from_ else []), (from_, [ox, oy, prop["at"][2] + .3]))
            S.see += [(nx + k * .3, oy, 1.75), (ox - k * (wide + .1), oy, .1), (ox, oy, .6)]
            continue
        other = at if at in S.cast and at != who else min((w for w in S.cast if w != who), key=lambda w: abs(S.at(w)[0] - x), default=None)      # to the one they look at: the brother bent down to the wife, right in front of Gus's belly (cartoon 33, shot 20)
        if not other:
            continue
        ox, oy = S.at(other)
        k = 1 if x >= ox else -1
        nx, u = round(ox + k * (.66 if whispers else .85), 3), min(.6, S.n * .3)
        S.go(who, [[0, nx + k * .15, oy - .12, -k * 68], [u, nx, oy - .12, -k * 68], [S.n, nx, oy - .12, -k * 68]])
        deep = .55 if S.cast[other].get("knelt") or S.cast[other]["does"] == "kneel" else .24      # down to somebody on their knees
        S.beats(who)["lean"] = [[0, 0], [u, deep], [S.n, deep + .06]]
        if whispers and not {"R", "L"} <= set(S.beats(who)):       # with both arms around a suitcase no hand is free: it came up in front of his face (cartoon 71, shot 19)
            S.hand(who, "L" if k > 0 else "R", (max(.02, u - .3), None), (u, action._b((.2 if k > 0 else -.2), -.42, 1.38)), (S.n, action._b((.2 if k > 0 else -.2), -.42, 1.38)))
        if "beats" not in S.cast[other]:
            S.cast[other]["turn"] = k * 14
        S.look(who, (0, [ox, oy, 1.4]))
        S.see += [(nx + k * .3, oy, 1.75), (ox - k * .35, oy, 1.75), (ox, oy, .7)]
