"""What somebody has already: a thing in the hands, a place on the floor, a free arm next to the thing they carry.

In cartoon 59 six shots showed somebody bent down to the pavement: "you're right here!" was Gus picking up the parcel he had in his arms, "three dollars saved!" picking up the bills he had in his fist, "the boss tears
the parcel out of your arms" the boss at an empty spot of the street, "nobody took it in person" a hand on the box in place of a shaken head, and "you ring your own doorbell" a bell in a puddle. The plan names a thing
and a verb; whether it's in somebody's hands by then, on the wall or on the floor is known here. No Claude calls."""
import re

from builder import acted, action, goeson, perform

GENTLE = ("tap", "feel", "touch", "pat", "stroke", "rub", "press", "poke")
PICKS = re.compile(r"\b(?:pick\w*|grab\w*|snatch\w*|scoop\w*|tak(?:es?|ing) (?:the|a|an|it|his|her|your)|fetch\w*|collect\w*|gather\w*|reach\w* (?:down|for)|bends?|bending|stoops?|crouch\w*|(?:from|off|up from) the (?:floor|ground|table|street|sidewalk|rug)|lifts? (?:it|the|a|an|one|his|her) (?:\w+ ){0,3}(?:off|from|out)|lift\w* (?:\w+ ){0,4}(?:over|up|high)|pull\w* (?:\w+ ){0,4}(?:from|out of))\b", re.I)
TOUCHES = re.compile(r"\b(?:tap|touch|pat|feel|poke|jab|press|rub|strok|knock|slap|slam|hit|lay|laid|put|push|stab|prod|flick|grab|hold|point)\w*\b", re.I)
WAVES = re.compile(r"\bwav(?:es?|ing) (?:\w+ ){0,4}(?:arms?|hands?)\b|\b(?:arms?|hands?) (?:\w+ ){0,3}wav(?:es?|ing)\b", re.I)
FINGERS = re.compile(r"\b(one|two|three|four|five) (?:\w+ )?fingers\b", re.I)
UP = re.compile(r"\b(?:holds?|thrusts?|shoots?|raises?|lifts?|stretch\w*|punch\w*|throws?|shov\w*|sticks?|waves?) (?:[\w'-]+ ){0,6}(?:up|high|into the air|in the air|over (?:his|her|your) head|in triumph)\b", re.I)
LANDS = re.compile(r"\b(?:pats?|patting|taps?|touch\w*|press\w*|lands?|slaps?|slams?|knocks?|rests?|lies|lays?|strok\w*|rubs?|hits?|smack\w*|bangs?|wip\w*|push\w*)\b", re.I)      # that flat hand comes down on something
MYSELF = re.compile(r"\b(?:points?|jabs?|jerks?|taps?|aims?) (?:his|her|a|one|your) (?:\w+ )?(?:thumb|finger)s? (?:at|on|against|to|into|towards?) (?:his|her|your) own\b", re.I)
IN_FACE = re.compile(r"\b(?:up|close|right) (?:\w+ )?(?:to|before|in front of) (?:his|her|your|gus's) (?:own )?(?:face|eyes|nose)\b", re.I)
LIES = re.compile(r"\b(?:lies|lying|rolls?|rolling) (?:\w+ ){0,3}(?:on (?:his|her|your|the) (?:back|floor|ground|sidewalk|street|pavement|rug)|flat|there)\b", re.I)
FALLEN = ("fall", "collapse", "faint", "trip", "fly", "roll laughing", "lie flat", "lie down", "floor laugh", "roll on ground")
SITTING_STILL = ("laugh", "cry", "scream", "wave", "point", "shrug", "nod", "shake head", "think", "facepalm", "hips", "stand", "look around", "call", "talk", "sit")      # new arms, still on the floor
UPRIGHT = re.compile(r"\b(?:stands?|standing|gets? up|got up|on (?:his|her|your) feet|jumps?|walks?|runs?|sits?|sitting|kneels?|leaps?|crawls?|climbs?|back up)\b", re.I)
BATH = re.compile(r"\b(?:storm|stomp|step|climb|jump|leap|come|get|got|march|rush|run|hop|swing)\w* (?:\w+ ){0,3}(?:out of|from) (?:the|her|his|your|a) (?:\w+ ){0,2}(?:bath|tub|bathtub)\b", re.I)
COUNT = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
BELL = re.compile(r"\b(?:door ?bell|bell)\b", re.I)
SHOWS_ON = re.compile(r"\b(?:tag|sign|badge|sticker|label|note|notice)\b", re.I)


IN_HANDS = re.compile(r"^(?:the |a |an )?([\w ]+?),? (?:in|between) (\w+)'s (?:both |two |own )?(?:hands?|arms)\b", re.I)


def _in_hands(x, cast, acts, world):
    """"The empty plate in Gus's hands", and it lay on the table while she looked at his empty arms (cartoon 38, shot 9)."""
    m = IN_HANDS.match(str(x.get("touch") or "").strip())
    kind = next((t["kind"] for t in x["things"] if m and t["kind"] == m[1].lower()), None)
    c = next((c for c in cast if m and c["who"] == m[2].lower()), None)
    if not kind or not c or c.get("holds") or not action.can(kind) or action.size(kind)[2] > .6 or any(kind in (a.get("what"), a.get("to"), a.get("with")) or a.get("who") == c["who"] and not a.get("kept") for a in acts) \
            or any(w.get("held") == c["who"] for w in world.values()):
        return None
    c.update(holds=kind, **({"does": "hold", "next": None} if c["does"] not in ("walk", "run", "sit", "kneel") else {}))
    return kind


HAT_OFF = re.compile(r"\b(?:pull|take|rip|yank|tear|lift|sneak|slip|whip|peel|tug|snatch)s? (?:\w+ ){1,4}?off (?:of )?(?:his|her|your)(?: own)? (?:\w+ )?head\b|\b(?:takes?|pulls?|rips?|yanks?|whips?) off (?:the|his|her|your) (?:\w+ )?(?:hat|cap|helmet|wig|mask|beanie)\b", re.I)


def meant(x, world, before, place):
    """The shot with its actions as they can be, by what everybody has at that moment. before = the shot before this one, in the same place."""
    acts, cast = [dict(a) for a in x.get("action") or []], [dict(c) for c in x["cast"]]
    by, deed, more = {c["who"]: c for c in cast}, x.get("deed") or "", {}
    told = f"{x.get('say') or ''} {deed}"
    doer = x.get("doer") if x.get("doer") in by else cast[0]["who"] if len(cast) == 1 else None
    kind = _in_hands(x, cast, acts, world)
    changed = bool(kind)
    if kind:
        x = dict(x, things=[t for t in x["things"] if t["kind"] != kind], in_hands=next(c["who"] for c in cast if c.get("holds") == kind))
    hat = next((w["kind"] for w in world.values() if doer and w.get("on") == doer and w.get("spot") == "head"), None)
    if hat and HAT_OFF.search(deed) and not any(a.get("who") == doer and not a.get("kept") for a in acts):      # "pulls the hat off his head": nobody was told to do it, and it stayed on
        acts.append({"who": doer, "do": "tear off", "what": hat, "to": None, "with": None, "ends": "", "text": "", "word": "off" if re.search(r"\boff\b", str(x.get("say") or ""), re.I) else ""})
        by[doer].update(does="stand", next=None)
        changed = True
    for a in list(acts):
        who, what = a.get("who"), a.get("what")
        if a.get("kept") or who not in by:
            continue
        has = lambda w: by[w].get("holds") == what or (world.get(what) or {}).get("held") == w      # noqa: E731
        had = (world.get(what) or {}).get("held") == who or by[who].get("holds") == what and (any(c["who"] == who and c.get("holds") == what for c in (before or {}).get("cast") or []) or deed and by[who]["does"] != "pick up")
        if a["do"] == "pick up" and what and had and not PICKS.search(told) and not any(w != who and has(w) for w in by):
            acts.remove(a)                                          # it's in their hands since before
            by[who]["holds"] = what
            if by[who]["does"] == "pick up":
                by[who]["does"] = "hold"
            changed = True
        elif a["do"] == "give" and what != "money" and (world.get(what) or {}).get("held") == a.get("to") != who and any(b["do"] == "give" and (b.get("who"), b.get("what"), b.get("to")) == (who, what, a["to"]) for b in (before or {}).get("action") or []):
            acts.remove(a)                                          # given in the shot before, and they have it (cartoon 70, shot 16)
            changed = True
        elif a["do"] in GENTLE and a.get("to") != who and who == doer and not a.get("with") and not TOUCHES.search(told) and any(perform.told_by(deed, d) for d in (by[who]["does"], (by[who].get("next") or {}).get("does")) if d not in (None, "stand", "hold", "sit")):
            acts.remove(a)                                          # the body does it, and the hand on the box was only there because the plan wants a touch
            changed = True
        elif a["do"] in (*GENTLE, "hit", "push") and (BELL.search(str(a.get("to") or "")) and "post" not in a["to"] or a.get("to") == "door" and BELL.search(told)) and re.search(r"\b(?:ring|rang|press|push|door)\w*", told, re.I) and not (a.get("to") == "doorbell" and (by[who].get("holds") == "doorbell" or (world.get("doorbell") or {}).get("held") == who)):
            a.update(do="tap", to="door", bell=True, ends="")
            x = dict(x, things=[t for t in x["things"] if not BELL.search(t["kind"])])
            changed = True
        if a["do"] in (*GENTLE, "scratch") and who == doer == a.get("to") and re.search(r"\bshrugs?\b", deed, re.I) and a in acts:      # "shrugs with both arms", and one hand scratched his head (cartoon 74, shot 1)
            acts.remove(a)
            by[who].update(does="shrug", next=None)
            changed = True
        if a["do"] in action.JOLTS and a.get("to") in by and a["to"] != who and re.search(r"fall|floor|fl(?:y|ies)|ground", a.get("ends") or "") and by[a["to"]]["does"] in (*FALLEN, "stumble"):
            by[a["to"]].update(does="stand", next=None)             # they go down from it, not before it
            changed = True
    if doer and not any(x.get(k) for k in ("overhead", "squeezed", "invited", "sags")):
        mine = [a for a in acts if a.get("who") == doer and not a.get("kept")]
        how = _free(deed, by[doer], mine)
        if how and not any(a.get("to") in by and a["to"] != doer for a in mine):
            kind = by[doer].get("holds") or next((a["what"] for a in mine if a["do"] == "clutch"), None) or next((k for k, w in world.items() if w.get("held") == doer), None)
            acts = [a for a in acts if a not in mine]
            if not (by[doer]["does"] in ("jump", "scream", "cry", "laugh", "kneel", "sit")):
                by[doer]["does"] = "stand"
            by[doer]["next"] = None
            acts.append({"who": doer, "do": "tap", "what": None, "to": doer, "part": "chest", "with": kind if kind and action.can(kind) else None, "ends": "", "text": "", "word": "", "own": how, "count": COUNT.get((FINGERS.search(deed) or [0, ""])[1].lower()) if how == "up" else None})
            changed = True
    if place == "bathroom" and doer and BATH.search(f"{x.get('say') or ''} {deed}") and not any(a.get("who") == doer for a in acts):
        more["bath"], changed = doer, True
        by[doer].update(does="stomp" if re.search(r"storm|stomp|march", told, re.I) else "stand", next=None, spot="left")
    if place == "street" and 1 < len(by) < 4 and any(c.get("spot") == "front door" for c in cast):
        more["doorstep"], changed = True, True
    changed = goeson.on_the_floor(x, by, before, doer, acts) or changed
    for a in acts:                                                  # taken down from beside the door: it lay on the pavement (cartoon 73, shot 37)
        if a["do"] == "pick up" and a.get("what") == "doorbell" and not (world.get("doorbell") or {}).get("held") and re.search(r"\bwall\b|\bbeside the (?:front )?door\b|\btook it (?:down|off)\b", acted.told(x), re.I):
            a.update(do="tear off", to="door")
            action._entry(world, "doorbell", place, held=None, on="door", spot=None)
            x, changed = dict(x, things=[t for t in x["things"] if t["kind"] != "doorbell"]), True
    for c in cast:                                                  # "eats a whole cake", and it was a pink disc before his face that never got smaller (cartoon 74, shot 21)
        food = next((t["kind"] for t in x["things"] if t["kind"] in perform.FOOD and t["kind"] != c.get("holds") and re.search(rf"\beats?\b.*\b{re.escape(t['kind'])}\b", deed, re.I)), None)
        if food and c["who"] == doer and c["does"] == "eat" and not any(a.get("who") == doer and not a.get("kept") for a in acts):
            acts.append({"who": doer, "do": "eat", "what": food, "to": None, "with": None, "ends": "", "text": "", "word": ""})
            c.update(holds=None, does="stand", next=None)
            for w in world.values():                                # and what they had before is out of the way
                if w.get("held") == doer and w["kind"] != food:
                    w.update(held=None, on=None, spot="floor")
            x, changed = dict(x, things=[t for t in x["things"] if t["kind"] != food]), True
    for k, w in world.items():                                      # squashed once, squashed from then on
        if k in perform.FOOD and action.FLATTENED(k).search(acted.told(x)):
            w["flat"] = True
    flat = on_belly(x, by, before, doer, acts, world)
    if flat:
        more["prone"], changed = flat, True
        acts = [a for a in acts if a.get("who") not in flat or a.get("kept") or a.get("to") not in ("floor", "ground", None) or a.get("what")]
        for who in flat:
            by[who].update(does="stand", next=None)
    if doer and PULLS_OVER.search(deed) and any(a["do"] == "land on" and a.get("to") == doer and not a.get("kept") for a in acts):
        more["pulls_over"], changed = doer, True
    down = [w for w in lying(x, by, before, doer, acts) if w not in flat]
    if down:
        more["down"], changed = down, True
        for who in down:
            by[who].update(does="fall", next=None)
    if not changed:
        return x
    return dict(x, cast=cast, **more, **({"action": acts} if acts or "action" in x else {}))


def _free(deed, c, mine):
    """What the free arm does, by the words: "up", "wave", "palm", "stop", "thumb", "finger", "me" or None."""
    if any(a["do"] not in (*GENTLE, "clutch", "offer") or a.get("own") or a.get("aim") for a in mine):
        return None
    from builder import openhand
    how = openhand.own(deed)
    if how in ("thumb", "finger", "stop") and not any(a["do"] == "offer" for a in mine):
        return how
    if MYSELF.search(deed):
        return "me"
    if WAVES.search(deed) and "both" not in deed and "arms" not in deed and c.get("holds"):
        return "wave"
    if FINGERS.search(deed) and re.search(r"\b(?:up|hold\w*|rais\w*|show\w*|spread)\b", deed, re.I):
        return "up"
    if c.get("holds") in SMALL and UP.search(deed) and not IN_FACE.search(deed):
        return "up" if re.search(r"\bfist\b|\b(?:free|empty|other) (?:hand|arm|fist)\b", deed, re.I) and not re.search(r"\bin (?:his|her|their|one|the) (?:\w+ )?(?:fist|hand)\b", deed, re.I) else "high"      # the fist goes up and the phone stays in the other hand (cartoon 72, shot 33)
    if not mine and big(c.get("holds")):                            # a hand comes free from the box for it (cartoon 60, shots 5, 16 and 17)
        does = (c["does"], (c.get("next") or {}).get("does"))
        if "point" in does or POINTS.search(deed):
            return "at"
        if "shrug" in does:
            return "shrug"
        if "wave" in does:
            return "wave"
    if how == "palm" and not LANDS.search(deed) and not any(a["do"] == "offer" for a in mine):
        return "palm"
    return None


def big(kind):
    return bool(kind and action.can(kind)) and kind in ("parcel", "boxes", "cake", "pizza boxes", "suitcase", "printer", "cat", "dog")


POINTS = re.compile(r"\bpoints?\b", re.I)
SMALL = ("money", "phone", "remote", "keys")


ON_BELLY = re.compile(r"\b(?:lies?|lying|flat|falls?|trips?|lands?|drops?|flops?|slams?|smacks?|slides?) (?:\w+ ){0,3}?(?:on|onto) (?:his|her|your|their) (?:own )?(?:belly|stomach)\b|"
                      r"\b(?:belly|stomach) (?:\w+ ){0,3}?(?:on|onto|to|against) the (?:\w+ )?(?:floor|ground|rug|carpet|grass|pavement|sidewalk|street)\b|"
                      r"\b(?:floor|ground) (?:\w+ )?with (?:his|her|your) (?:belly|stomach)\b|\b(?:belly|stomach) lands\b|\blies face[- ]down\b", re.I)
GOES_DOWN = re.compile(r"\b(?:falls?|trips?|hits?|lands?|drops?|flops?|slams?|smacks?|dives?|throws? (?:himself|herself))\b", re.I)
PULLS_OVER = re.compile(r"\b(?:pulls?|drags?|heaves?|tips?|yanks?|hauls?) (?:\w+ ){1,4}?(?:over|on top of|down on|onto) (?:himself|herself|him|her|you|his|your)\b", re.I)


def on_belly(x, by, before, doer, acts, world):
    """{who: do they go down in this shot?} for everybody who is flat on their belly. It was drawn as lying on the side with an arm in the air, and in the next shot he stood again (cartoon 73, shots 10, 11, 27 and 28)."""
    was, out = set((before or {}).get("ends_prone") or ()), {}
    for who, c in by.items():
        if any(a["do"] in ("land on", "carry", "drag", "sit", "lie", "break through") and who in (a.get("who"), a.get("to")) for a in acts) or any(w.get("over") == who for w in world.values()) or c.get("spot") in ("couch", "bed", "on couch"):
            continue
        words = f"{x.get('deed') or ''}. {x.get('touch') or ''}. {x.get('say') or '' if who == 'gus' else ''}" if who == doer else ""
        does = {c["does"], (c.get("next") or {}).get("does")}
        if who == doer and re.search(r"\bcrash\w*\b|\bbelly on the (?:\w+ )?door\b", words, re.I):
            continue                                                # down from the roof, or on top of the door: those have their own way
        if ON_BELLY.search(words):
            out[who] = who not in was and bool(GOES_DOWN.search(f"{x.get('deed') or ''} {x.get('say') or ''}"))
        elif who in was and not UPRIGHT.search(f"{x.get('say') or ''} {x.get('deed') or ''}") and does <= {*FALLEN, "stand", "look around", "gasp", "startle", "scream", "double take", None}:
            out[who] = False
    return out


def lying(x, by, before, doer, acts):
    """Who lies there from the start: they fell in the shot before and nobody said they got up, or the words have them on their back."""
    out, was = [], set((before or {}).get("ends_down") or ()) & set(by)
    for who, c in by.items():
        busy = [a for a in acts if who in (a.get("who"), a.get("to")) and not (a.get("own") and a["who"] == who)]
        if busy or c.get("spot") in ("couch", "bed") or c.get("snug"):
            continue
        words = x.get("deed") or "" if who == doer else ""
        if who == doer and LIES.search(words) and not re.search(r"\b(?:couch|sofa|bed|bathtub|desk|table)\b", words, re.I) and not UPRIGHT.search(words):
            out.append(who)
        elif who in was and who != doer and x.get("shows") and c["does"] in ("stand", "wait", "gasp", "hold") and not (c.get("next") or {}).get("does") and not re.search(rf"\b{re.escape(who)} (?:\w+ )?(?:stands?|sits?|gets? up|kneels?|walks?|runs?|jumps?)\b", x.get("shows") or "", re.I) and not re.search(r"\b(?:stands?|gets?|got|jumps?) up\b|\bon (?:your|his|her) feet\b", x.get("say") or "", re.I):
            out.append(who)                                         # nobody got up: he stood there again while she knelt down beside him (scoreboard 3, cartoon 33, shots 29 and 31)
        elif who in was and c["does"] != "trip" and (c["does"] in FALLEN or c["does"] in ("stand", "laugh", "belly laugh") and re.search(rf"\b{re.escape(who)},? who lies\b|\b{re.escape(who)} lies\b", x.get("shows") or "", re.I)) and not re.search(r"\b(?:again|falls?|fell|collaps\w*|faint\w*|drops?)\b", x.get("say") or "", re.I):
            out.append(who)
    return out


def ends(x):
    """Remembers who is on the floor when the shot is over."""
    down = [c["who"] for c in x["cast"] if c["who"] in (x.get("down") or ()) or ((c.get("next") or {}).get("does") or c["does"]) in FALLEN]
    down += [a["to"] for a in x.get("action") or [] if not a.get("kept") and a["do"] in action.JOLTS and a.get("to") and re.search(r"fall|floor|fl(?:y|ies)|ground", a.get("ends") or "")]
    down += [a["to"] for a in x.get("action") or [] if not a.get("kept") and a["do"] == "drag" and a.get("to") and re.search(r"\b(?:ankles?|feet|legs?)\b", f"{a.get('ends') or ''} {x.get('say') or ''}", re.I)]
    return dict(x, **({"ends_down": down} if down else {}), **({"ends_prone": [*x["prone"]]} if x.get("prone") else {})) if down or x.get("prone") else x


# ------------------------------------------------------------------------------------------ the choreography
def aside(S, shot):
    """What hangs on somebody's chest is what the shot is about, so the box they carry goes under the arm (cartoon 59, shot 38: she looks at the tag, and a parcel was in front of it)."""
    from builder import moves
    text = " ".join(str(shot.get(k) or "") for k in ("say", "deed", "touch"))
    for who, kind in list(S.has.items()):
        o = S.objects.get("notice")
        if who in S.cast and kind in S.objects and o and any(e["do"] == "worn" and e.get("by") == who for e in o["events"]) and SHOWS_ON.search(text) and not any(a.get("what") == kind and not a.get("kept") for a in shot.get("action") or []):
            moves._tucked(S, who)
            S.cast[who]["turn"] = max(-20, min(20, S.cast[who]["turn"]))


def to_them(S, shot):
    """What it is about is held on the side of the one who looks at it."""
    who = shot.get("in_hands")
    c, others = S.cast.get(who), [w for w in S.cast if w != who]
    if c and len(others) == 1 and len(c.get("holds") or {}) == 1 and not {"L", "R"} & set(c.get("beats") or {}):
        side = "L" if S.at(others[0])[0] > S.at(who)[0] else "R"
        c["holds"] = {k: side for k in c["holds"]}
        S.hand(who, side, (0, action._b(.24 if side == "L" else -.24, -.42, .96)))


def at_the_door(S, place):
    """Somebody stands at the front door and the others talk to them there: they stood on the sidewalk with their back to it, one of them right in front of it (cartoon 59, shots 37 and 40)."""
    free = {w: c for w, c in S.cast.items() if not {"root", "seat", "ride"} & set(c.get("beats") or {}) and not c.get("shift") and w not in S.rides}
    host = next((w for w, c in free.items() if c["at"][1] > 1.6), None)
    from builder import stage
    if any(p["kind"] in stage.BIG and p["at"][1] < 0 for p in S.props):
        return                                                      # behind a truck on the road nobody sees them there
    if place != "street" or S.wall or not host or not 1 < len(free) == len(S.cast) < 4 or any(o["at"][1] > .4 and action.size(o["kind"])[0] > 1 for o in S.objects.values()):
        return
    if any(not a.get("kept") and not a.get("own") and not a.get("aim") and host not in (a.get("who"), a.get("to")) for a in S.shot.get("action") or []):      # two of them have something to do with each other, so she isn't put between them
        return
    x = max(-.35, min(-.25, S.cast[host]["at"][0]))                 # the front door of the street is there, whoever was pushed aside from it
    sides = sorted((w for w in free if w != host), key=lambda w: S.cast[w]["at"][0])
    S.cast[host]["at"] = [x, 1.85]
    for i, w in enumerate(sides):
        k = -1 if i == 0 and (len(sides) > 1 or S.cast[w]["at"][0] <= x) else 1
        S.cast[w].update(at=[round(x + k * .84, 3), 1.3], turn=-k * 28)
        S.see += [(x + k * 1.15, 1.3, 1.75 * S.h(w)), (x + k * .84, 1.3, .3)]
    S.see.append((x, 1.85, 1.8))
    S.placed = True                                                 # the camera takes them as they stand


def out_of_bath(S, shot):
    """Over the edge of the tub and onto the floor: she stood beside it and stamped (cartoon 59, shot 20)."""
    c = S.cast.get(shot.get("bath"))
    if not c or c.get("beats"):
        return
    tub, end = action.FURNITURE["bathroom"]["bathtub"], (-.35, -.05)
    c.update(at=[*end], turn=14)
    dx, dy = tub[0] + .1 - end[0], tub[1] - end[1]
    a, b = round(min(.5, S.n * .25), 3), round(min(1.15, S.n * .6), 3)
    c["shift"] = [[0, dx, dy, .1], [a, dx, dy, .1]] + [[round(a + (b - a) * u, 3), round(dx * (1 - u), 3), round(dy * (1 - u), 3), round(.1 * (1 - u) + 2.6 * u * (1 - u), 3)] for u in (.2, .4, .6, .8, 1)]
    S.see += [(tub[0] - .5, tub[1], 1.9), (tub[0] + .5, tub[1], .2), (end[0] + .35, end[1], 1.75), (end[0], end[1], .1)]
    S.contacts.append({"t": b, "who": shot["bath"], "with": "seat", "what": shot["bath"], "at": None, "own": True})


HEAD_UP = re.compile(r"\b(?:snaps?|jerks?|whips?|lifts?|raises?|shoots?) (?:his|her|your|their) head(?: \w+)? up\b|\b(?:snaps?|jerks?|lifts?|raises?) up (?:his|her|your|their) head\b|\bhead (?:snaps?|jerks?|shoots?|whips?|comes) up\b", re.I)


def _flat_on_belly(S, shot):
    """Towards us, the head up, both palms on the floor; who goes down in this shot stands for a moment and hits the floor with all of it."""
    for i, (who, falls) in enumerate((shot.get("prone") or {}).items()):
        c = S.cast.get(who)
        if not c or "ride" in (c.get("beats") or {}):
            continue
        for k in ("next", "late", "shift", "lift", "down", "stays"):
            c.pop(k, None)
        b = S.beats(who)
        b.clear()
        x, y = max(-.5, min(.5, S.at(who)[0])), -.35
        t = round(max(.35, min(.75, S.n * .3)), 3) if falls else 0
        c.update(does="stand", at=[round(x, 3), y], turn=0)
        b["root"] = [[0, round(x, 3), y, 0]]
        b["seat"] = {"at": [round(x, 3), y + .3, .17], "kind": "stuck", "tip": 1.5, "t": t, "quick": .2 if falls else .12}
        for side, k in (("R", -1), ("L", 1)):
            on = action._w(x + k * .42, y - .62, .05)
            S.hand(who, side, *([(0, action._b(k * .5, -.3, 1.5)), (max(.1, t - .05), action._b(k * .5, -.3, 1.5)), (t + .1, on)] if shot.get("drops_in") == who else [(.05, None), (max(.12, t - .1), action._b(k * .5, -.45, 1.5)), (t + .2, on)] if falls else [(0, on)]), (S.n, on))
        if falls and shot.get("drops_in") == who:                   # out of the ceiling, flat as he is
            b["seat"].update(t=0, drop=[.02, t, 2.9])
            S.see.append((round(x, 3), y, 2.3))
        up = not falls and HEAD_UP.search(str(shot.get("deed") or ""))
        S.look(who, *([(0, (x, y - .75, .02)), (.45, (x, y - .75, .02)), (.57, "camera")] if up else [(0, "camera")]))      # "snaps his head up": it was up from the start (cartoon 73, shot 28)
        for o in S.objects.values():                                # nothing in front of the face, and nothing he lies in
            if not any(e["do"] in ("held", "worn", "drive") for e in o["events"]) and o["kind"] not in action.WALLED and abs(o["at"][0] - x) < .8 and o["at"][1] < .9 and action.size(o["kind"])[0] < 1:
                o["at"] = [round(x + (.95 if o["at"][0] >= x else -.95), 3), round(y - .1, 3), o["at"][2]]
        S.above = max(S.above, .55)
        S.see += [(x - .5, y - .7, .05), (x + .5, y - .7, .8), (x, y + .9, .3)] + ([(x, y, 1.8 * S.h(who))] if falls else [])


def _cracks_seen(S, order):
    """A crack in the floor runs out beside who lies there: it was under the couch on top of him (cartoon 73, shots 13 to 15)."""
    low = next(((w, c) for w, c in S.cast.items() if ((c.get("beats") or {}).get("seat") or {}).get("kind") == "stuck" and "quick" in c["beats"]["seat"]), None)
    for p in order["props"] if low else []:
        if "crack" in p["kind"] and p["at"][2] < .1:
            x, y = S.at(low[0])
            p["at"] = [round(x - .55, 3), round(y - .95, 3), p["at"][2]]
            S.above = max(S.above, .9)
            S.see += [(p["at"][0] - .5, p["at"][1] - .2, .02), (p["at"][0] + .5, p["at"][1], .02)]


def laid(S, shot):
    """Flat on the back since before this shot, laughing when that's what they do."""
    under = {a["to"] for a in shot.get("action") or [] if a["do"] == "land on" and ((S.cast.get(a.get("to")) or {}).get("beats") or {}).get("seat")}      # they lie under the boxes already
    if under:
        shot = dict(shot, down=[w for w in shot.get("down") or [] if w not in under], prone={w: v for w, v in (shot.get("prone") or {}).items() if w not in under})
    _flat_on_belly(S, shot)
    for who in shot.get("down") or []:
        c = S.cast.get(who)
        if not c:
            continue
        b = c.get("beats") or {}
        for k in ("root", "seat", "lean", "look"):
            b.pop(k, None)
        c.update(does="sleep" if shot.get("eyes_shut") and not b.get("R") else "fall", down=True, turn=0, at=[round(max(-.95, min(-.55, c["at"][0])), 3), min(c["at"][1], -.1)])
        c.pop("next", None), c.pop("late", None)
        for o in S.objects.values():                                # before the couch and not in it or behind it (cartoon 70, shot 30)
            w, d, _, _ = (v * o["size"] for v in action.size(o["kind"]))
            if o["kind"] in ("couch", "bed", "table", "bathtub", "car", "truck") and abs(o["at"][0] - c["at"][0] - .5) < w / 2 + .6 and abs(o["at"][1] - c["at"][1]) < d / 2 + .45:
                c["at"][1] = round(min(c["at"][1], o["at"][1] - d / 2 - .75), 3)
        x, y = c["at"]
        if re.search(r"\blaugh\w*|\brolls?\b|\brolling\b", acted.told(shot), re.I):
            c["laughs"] = not b.get("R")
            c["shift"] = [[round(.3 * i, 2), .13 * (i % 2), 0] for i in range(2 + int(S.n / .3))]
        for i, (w, q) in enumerate((w, q) for w, q in S.cast.items() if w not in shot["down"] and "root" not in (q.get("beats") or {})):      # the others stand at their feet or behind them, and look down
            q["at"], q["turn"] = [round(x + 1.15 + .5 * i, 3), round(y + .55, 3)], -34
            S.look(w, (0, [x, y, .3])) if q.get("beats") is not None else q.update(looks=[[0, [x, y, .3]]])
            S.see.append((q["at"][0], q["at"][1], 1.75 * S.h(w)))
        S.see += [(x - .15, y, .1), (x + 1.5, y, .1), (x, y, .7)]


def framed(made, shot):
    """Who lies there and who stands or kneels beside them, both all the way in the picture: only his boots were (scoreboard 3, cartoon 33, shot 31)."""
    if not shot.get("down"):
        return
    cast, cam = made["cast"], made["camera"]
    flat = next((c for c in cast if c["who"] in (shot.get("down") or ())), None)
    if flat and len(cast) > 1 and cam["shot"] in ("medium", "two", "close", "face", "low", "shoulder"):
        xs = [flat["at"][0] - .8, flat["at"][0] + 1.35, *(c["at"][0] + k for c in cast if c is not flat for k in (-.3, .3))]
        wide = max(xs) - min(xs)
        cam.update(shot="act", move="still", on=[round((max(xs) + min(xs)) / 2, 3), flat["at"][1], .8], angle=0, back=round(max(3.4, wide * 1.85), 3), side=0, past=None, to=None, level=0, hand=0, over=0, up=0)


def snatch(S, a, t, end, owner):
    """Out of the other one's arms with one hard pull: both hands on it, a jerk, and the other one is left with empty arms."""
    who, kind = a["who"], a["what"]
    x, y = S.at(owner)
    k = action._side(S, who, x)
    S.beats(owner), S.beats(who)
    S.go(owner, [[0, x, y, k * 58]])
    stand, turn = (x + k * .92, y - .02), -k * 70
    grab, rip = t + max(.3, (end - t) * .34), t + max(.48, (end - t) * .5)
    action._path(S, who, stand, turn, t, grab - .12, .55)
    h2, how, rest = action._grip(S, who, kind, "R")
    wide = min(.3, action.size(kind)[0] * S.objects[kind]["size"] / 2)
    mid = (x + k * .43, y - .02, 1.0 * S.h(owner))
    pull = (stand[0] + k * .42, stand[1])
    S.go(who, [[round(grab, 3), *stand, turn], [round(rip, 3), *stand, turn], [round(rip + .16, 3), *pull, turn]])
    for s, q in (("R", -.13), ("L", .13)):
        p = (mid[0], mid[1] + k * q * (1 if wide else .5), mid[2])
        S.hand(who, s, (max(t, grab - .22), None), (grab, action._w(*p)), (rip, action._w(*p)), (rip + .14, action._b(*(rest.get(s) or action.HOLD_AT[s]))), (S.n, action._b(*(rest.get(s) or action.HOLD_AT[s]))))
        S.hand(owner, s, (rip, action._b(*(action._grip(S, owner, kind, "R")[2].get(s) or action.HOLD_AT[s]))), (rip + .12, action._b(q * 1.2, -.62, 1.08)), (S.n, action._b(q * 1.2, -.6, 1.04)))
    S.beats(who)["lean"] = [[round(grab, 3), .12], [round(rip, 3), .16], [round(rip + .14, 3), -.3], [round(min(S.n, rip + .6), 3), -.04]]
    S.beats(owner)["lean"] = [[round(rip, 3), 0], [round(rip + .14, 3), .34], [round(min(S.n, rip + .6), 3), .08]]
    S.go(owner, [[round(rip, 3), x, y, k * 58], [round(rip + .2, 3), x + k * .16, y, k * 50]])
    S.event(kind, rip + .02, "held", by=who, hand=h2, **how)
    S.cast[owner]["then"] = ["shocked", round(rip, 2)]
    S.touch(grab, who, "R", kind, at=mid), S.touch(grab, owner, "R", kind, at=mid)
    S.look(who, (0, [*mid]), (rip + .2, [x, y, 1.45])), S.look(owner, (0, [*stand, 1.4]), (grab, [*mid]), (rip + .3, [*pull, 1.1]))
    S.see += [(x - k * .3, y, 1.75 * S.h(owner)), (pull[0] + k * .35, y, 1.75 * S.h(who)), (mid[0], y, .7)]
    S.has.pop(owner, None)
    S.has[who] = kind


def under(S, who, side):
    """What they carry goes under the arm on this side."""
    kind, b = S.has.get(who), S.beats(who)
    if kind not in S.objects:
        S.cast[who]["holds"] = {k: side for k in S.cast[who].get("holds") or {}}
        return
    m, both = -1 if side == "R" else 1, action._grip(S, who, kind, "R")[0] == "both"
    S.objects[kind]["events"] = [e for e in S.objects[kind]["events"] if e.get("by") != who]
    b.pop("R", None), b.pop("L", None)
    how = {"mode": "up", "off_by": [m * .02, .02, -action.size(kind)[3] * S.objects[kind]["size"]]} if both else {"mode": "up", "yaw": 0, "off_by": [0, -.05, -.3]} if kind in ("paper", "notice") else action._grip(S, who, kind, side)[1]
    at = action._b(m * (.34 if both else .36), -.2 if both else -.16, .95 if both else .82)
    S.event(kind, 0, "held", by=who, hand=side, **how)
    S.hand(who, side, (0, at), (S.n, at))


def holder(S, who, kind):
    return next((w for w, k in S.has.items() if k == kind and w in S.cast and w != who), None)


def arm(S, a, t, end):
    """The free arm: up with so many fingers, waving, the palm out, a thumb at oneself. What they carry is under the other one."""
    who, how, kind = a["who"], a["own"], a.get("with")
    c = S.cast[who]
    x, y = S.at(who)
    lies = who in (S.shot.get("down") or ())
    other = next((w for w in S.cast if w != who), None)
    k = 0 if not other else 1 if S.at(other)[0] >= x else -1
    high = how == "high" and kind in S.objects
    side = "L" if lies or k > 0 and how in ("up", "palm", "high", "at", "stop", "thumb", "finger") else "R"      # the arm between the two of them, where it's seen and meant for the other one
    m = -1 if side == "R" else 1
    if kind in S.objects and not high:
        S.has[who] = kind
        under(S, who, "R" if side == "L" else "L")
    u = round(t + min(.4, (end - t) * .3), 3)
    S.beats(who).pop(side, None)
    turn = 0 if lies else k * 12 - 8
    shape = None
    if how in ("palm", "stop", "thumb", "finger") and not lies:
        from builder import openhand
        side, turn, rows, shape = openhand.reach(S, who, how, t, end)
        x, y = S.at(who)
    elif how == "wave":
        rows = [(u, action._b(-.46, -.12, 1.95))] + [(u + .16 * i, action._b(-.64 if i % 2 else -.3, -.12, 1.92)) for i in range(1, 1 + int(max(0, S.n - u) / .16))]
    elif how == "at" and other:                                     # straight at the other one's face
        ox, oy = S.at(other)
        far = max(.01, action.math.hypot(ox - x, oy - y))
        q = lambda r, z=0: action._w(x + (ox - x) / far * r, y + (oy - y) / far * r - .08, 1.3 + z)      # noqa: E731
        if lies:                                                    # up from the floor, at the face of whoever bends over them
            q = lambda r, z=0: action._w(x + .36 + .8 * (r - .72), y - .12, .8 + z + .55 * (r - .72))      # noqa: E731
        rows = [(u, q(.72)), (u + .16, q(.62)), (u + .3, q(.74)), (S.n, q(.72))]
    elif how == "shrug":
        rows = [(u, action._b(-.52, -.34, 1.3)), (u + .35, action._b(-.56, -.36, 1.38)), (S.n, action._b(-.54, -.36, 1.34))]
    elif how == "me":
        rows = [(u, action._b(-.12, -.4, 1.2))] + [(u + .18 * i, action._b(-.12, -.27 if i % 2 else -.42, 1.17)) for i in range(1, 1 + int(max(0, min(1.0, S.n - u)) / .18))]
    elif lies:
        rows = []                                                   # that arm is up in the air as they lie there
    else:                                                           # beside the face, not in front of it
        rows = [(u, action._b(m * .44, -.34, z)) for u, z in ((u, 1.6 if not high else 1.86), (min(S.n - .02, u + .2), 1.54 if not high else 1.82), (S.n, 1.58 if not high else 1.86))]
    if high:                                                        # what they have in the fist goes up with it
        S.objects[kind]["events"] = []
        S.event(kind, 0, "held", by=who, hand=side, **action._grip(S, who, kind, side)[1])
        S.has[who] = kind
        if rows:
            S.hand(who, side, (0, action._b(*action.HOLD_AT[side])), (max(.05, u - .25), action._b(*action.HOLD_AT[side])), *rows)
    else:
        S.hand(who, side, (max(.02, u - .3), None), *rows)
    if a.get("count"):
        S.objects["fingers"] = {"kind": "fingers", "at": [0, 0, -3], "rot": [0, 0, 0], "size": 1.0, "color": "", "text": str(a["count"]), "of": who, "events": []}
        S.event("fingers", max(.02, u - .12), "held", by=who, hand=side, mode="up", yaw=0, off_by=[0, -.01, .04])
    if shape:
        S.objects["hand"] = {"at": [0, 0, -3], "rot": [0, 0, 0], "size": 1.15, "color": "", "of": who, "events": [], **{q: shape[q] for q in ("kind", "text")}}
        S.event("hand", max(.02, u - .15), "held", by=who, hand=side, mode="up", yaw=shape["yaw"], off_by=[0, -.02, .02])
    if S.beats(who).get("seat"):
        pass
    elif not lies:
        if c["does"] != "jump":
            S.beats(who)["root"] = [[0, x, y, turn]]
        else:
            c["turn"] = turn
        S.look(who, (0, [*S.at(other), 1.45] if other and how not in ("me", "shrug") else "camera"))
    S.contacts.append({"t": u, "who": who, "with": "seat", "what": who, "at": None, "own": True})
    S.see += [(x + m * .5, y - .1, 2.1 if how in ("wave", "high") else 1.85), (x - m * .35, y, 1.8), (x, y, .5)]


def into_held(S, a, t, end, place):
    """A dollar goes into the bucket that somebody else holds: the bucket is held out in both hands and the bill goes in from above. It was laid on the floor beside them (cartoon 70, shots 5 and 8)."""
    who, kind, to = a["who"], a["what"], a["to"]
    h = holder(S, who, to)
    (hx, hy), (x, y) = S.at(h), S.at(who)
    k = 1 if x >= hx else -1
    o, into = S.objects[kind], S.objects[to]
    into["size"] = max(into["size"], 1.3)
    wide, deep, high, mid = (v * into["size"] for v in action.size(to))
    hy = min(hy, .1)
    c = S.cast[h]
    c["at"], c["does"] = [hx, hy], "stand" if c["does"] not in ("sit", "kneel") else c["does"]
    c.pop("next", None)
    low = (.75 if c["does"] == "kneel" else .88) * S.h(h)
    p = (hx + k * .46, hy - .34, round(low, 3))
    S.beats(h)["root"] = [[0, hx, hy, k * 42]]
    for s, q in (("R", -1), ("L", 1)):
        S.beats(h)[s] = [[0, action._w(p[0] + k * q * -.02 + q * wide * .5 * .7, p[1] + q * k * wide * .36, p[2])]]
    into["events"] = [e for e in into["events"] if e.get("by") != h]
    S.event(to, 0, "held", by=h, hand="both", mode="up", off_by=[0, 0, -mid])
    if kind not in S.has.values() and action.size(kind)[2] < .6:
        action._has(S, who, kind)
    hand, t = action._ready(S, who, kind, t, end, place, p[0])
    o["size"] = max(o["size"], 1.4)
    stand = (round(hx + k * 1.12, 3), round(hy + .02, 3))
    plan = action.fit([("go", .45, .1, True), ("over", .4, .22, False), ("in", .3, .16, False), ("off", .4, .2, False)], end - t, action._word(S, a, t, end))
    action._path(S, who, stand, -k * 62, t, t + plan["over"][0] + .05, .6)
    over, down, rim = t + plan["over"][1], t + plan["in"][1], p[2] + high - mid
    for s in ("R", "L") if hand == "both" else (hand,):
        S.hand(who, s, (t + plan["over"][0], None), (over, action._w(p[0], p[1], rim + .22)), (down, action._w(p[0], p[1], rim + .1)), (down + .1, action._w(p[0], p[1], rim + .16)), (t + plan["off"][1] + .1, None))
    S.event(kind, down + .02, "rest", at=[round(p[0], 3), round(p[1], 3), round(rim - action.size(kind)[2] * o["size"] * .35, 3)], rot=[0, 0, 0])
    S.touch(down, who, hand if hand != "both" else "R", kind, at=(p[0], p[1], rim))
    S.has.pop(who, None)
    for w in (who, h):
        S.look(w, (0, [p[0], p[1], rim]), (min(S.n - .1, down + .3), "camera" if w == who else [*S.at(who), 1.5]))
    S.see += [(hx - k * .3, hy, 1.7 * S.h(h)), (stand[0] + k * .3, stand[1], 1.7 * S.h(who)), (*p[:2], .75)]


def rings(S, a, t, end):
    """A finger on the bell beside the front door."""
    from builder import moves
    who, x = a["who"], S.wall["x"]
    S.wall["bell"] = True
    moves._tucked(S, who)
    bx, by, bz = x + action.size("door")[0] / 2 + .24, action.WALL_Y - .1, 1.22
    stand, turn = (bx + .36, by - .42), -142
    at = round(t + max(.35, (end - t) * .4), 3)
    action._path(S, who, stand, turn, t, at - .2, .5)
    S.beats(who).pop("R", None)
    rows = [(max(.02, at - .25), None), (at, action._w(bx, by, bz))]
    for i in range(1, 1 + int(max(0, S.n - at - .05) / .2)):        # again and again
        rows.append((at + .2 * i, action._w(bx, by - (.09 if i % 2 else 0), bz)))
    S.hand(who, "R", *rows)
    S.touch(at, who, "R", "door", at=(bx, by, bz))
    S.look(who, (0, [bx, by, bz]), (max(at + .4, S.n * .75), "camera"))
    for i, (w, c) in enumerate((w, c) for w, c in S.cast.items() if w != who):
        if not {"root", "seat"} & set(c.get("beats") or {}):
            c["at"], c["turn"] = [round(x - .75 - .45 * i, 3), -.3], 40
            S.see.append((c["at"][0] - .3, c["at"][1], 1.7))
    S.see += [(x - .3, action.WALL_Y, 1.9), (bx + .15, by, bz + .2), (stand[0] + .3, stand[1], 1.75), (stand[0], stand[1], .6)]
