"""Holding a door open: the door stands open towards us, a hand is on its edge, and it stays that way in every shot until the words let go.

There was no such action. "You're stuck holding the door for your old neighbor" was somebody who stood on the sidewalk with empty hands, "hold the door open" was a door that swung open by itself, and the shot after it had a
shut door again (cartoon 66: his own look before drawing found it in 20 of 44 shots; he tried to learn "hold open" and got 3 of 10). meant() puts the order into the plan, draw() is the choreography."""
import math
import re

from builder import action

_DOOR = r"(?:the |a |an |your |his |her |their |my |that |this )?(?:own |open |whole |goddamn |fucking |damn |front |heavy |house )*door\b"
HOLDS = re.compile(rf"\b(?:hold(?:s|ing)?|held|keep(?:s|ing)?|kept|prop(?:s|ped|ping)?)\b(?: open)? {_DOOR}(?! (?:shut|closed))", re.I)
STILL = re.compile(r"\b(?:can't|cannot|can not|never|won't|don't|couldn't|not|nor|without|didn't)\b(?: \w+){0,2} let(?:ting)? go\b|\bhold(?:s|ing)? it(?: open)?\b", re.I)
NOBODY = re.compile(r"\b(?:nobody|no one|no-one|not|isn't|aren't|stops?|stopped|quit)(?:'s| is| was)? (?:\w+ )?(?:holding|holds|held)\b|\b(?:were|was|had) (?:just )?(?:holding|held)\b", re.I)
OVER = re.compile(rf"\blets? (?:\w+ )?go\b|\blets? {_DOOR}|\bdoor\b(?: \w+){{0,3}} (?:clicks?|shuts?|closes?|slams?|falls? shut)\b|\b(?:shuts?|closes?|slams?|drops?) {_DOOR}|\bclick\b", re.I)
HAND_ON = re.compile(rf"\b(?:(\w+(?: \w+)?)'s|his|her|their|one|a|both)?(?: \w+){{0,2}} ?hands?\b(?: \w+){{0,3}} on (?:the edge of |the handle of )?{_DOOR}", re.I)      # the plan's own "touch": "Gus's hand on the open door"
HANGS = re.compile(r"\b(?:bent|bends|stoop\w*|sag(?:s|ging)?|slump\w*|hunch\w*|curl\w*|hangs? from|worn out|exhausted)\b", re.I)
AWAY = re.compile(r"\b(?:far away|half a (?:\w+ )?street|down the (?:street|road)|(?:still|slow\w*) (?:coming|jog\w*)|slow as|in the distance|hardly moving)\b", re.I)
ENTERS = re.compile(r"\b(?:in|inside|into|through|threshold|enters?)\b", re.I)
FREE = ("scream", "cry", "shiver", "talk", "laugh", "wave", "point", "shake head", "nod", "raise", "gasp", "look around")      # what goes with one hand on a door
HANDS = ("open", "lean on", "hold on to", "pull", "push", "tap", "touch", "feel", "close", "grab", "try", "drag", "press", "shake")
AJAR = -108                     # towards us and to the left, so its red side, the hand on it and the way in are all seen
WIDE = .94                      # as wide as the leaf in blender_worker.DOOR


def _holder(x, had=None):
    """Who has the door in these words: the one who does something in this shot, or the only one there is, or "you"."""
    here, say, deed = [c["who"] for c in x["cast"]], x.get("say") or "", x.get("deed") or ""
    planned = next((a["who"] for a in x.get("action") or [] if a["do"] == "open" and a.get("to") == "door" and re.search(r"\bh[eo]ld", a.get("ends") or "") and not a.get("kept")), None)
    if planned in here:
        return planned
    m = HAND_ON.search(x.get("touch") or "")
    if m:                                                           # the plan says whose hand is on it
        whose = (m.group(1) or "").lower()
        who = next((w for w in here if whose and w in (whose, whose.split()[-1])), None if whose else x.get("doer"))
        if who in here and not NOBODY.search(say) and (who == had or re.search(r"\bopen\b|\bedge\b", m.group(0), re.I)):      # "her hand on the door" that she opens is only that
            return who
    if HOLDS.search(deed) and not NOBODY.search(deed) and x.get("doer") in here:
        return x["doer"]
    if not HOLDS.search(say) or NOBODY.search(say):
        return None
    if "gus" in here and re.search(r"\b(?:you|you're|you've|i|i'm|i've)\b[^.!?]{0,40}?\b(?:hold|held|keep|kept|prop)", say, re.I):
        return "gus"
    return x.get("doer") if x.get("doer") in here else here[0] if len(here) == 1 else None


AT_HOME = re.compile(r"^\W*(?:the |her |his )?(?!gus\b)(?:[\w'-]+ ){1,3}(?:stands|is standing|appears) in (?:her|his|their|the) (?:\w+ ){0,2}doorway\b", re.I)
OUT_OF_IT = re.compile(r"\b(?:runs?|walks?|steps?|comes?|rush\w*|storms?|hurr\w*) out of (?:her|his|their|the) (?:\w+ ){0,2}(?:door|doorway|house)\b", re.I)


def _at_home(x, place):
    """Who comes to their own door, or out of it: they stand inside it and the door swings in. An old lady who "stands in her doorway" opened it from the street while Gus stood in it
    (exam, 2026-12-31, cartoon 37, shots 7, 8 and 12)."""
    if place != "street":
        return None
    here, first = [c["who"] for c in x["cast"]], re.split(r"\bThen: ", str(x.get("shows") or ""))[0]
    opens = next((a["who"] for a in x.get("action") or [] if a["do"] == "open" and a.get("to") == "door" and not a.get("kept")), None)
    who = opens or (x.get("doer") if x.get("doer") != "gus" else next((w for w in here if w != "gus"), None) if len(here) == 2 else None)
    if who not in here or who == "gus" or any(who in (a.get("who"), a.get("to")) and not a.get("kept") and not (a["do"] == "open" and a.get("to") == "door") for a in x.get("action") or []):
        return None
    return who if AT_HOME.search(first) and not HAND_ON.search(x.get("touch") or "") or x.get("doer") == who and OUT_OF_IT.search(x.get("deed") or "") else None


def meant(x, before, world, place):
    """The shot with somebody at the open door when its words say so, or when they had it in the shot before and nothing let it go."""
    if (world.get("door") or {}).get("state") in ("broken", "loose") or place == "rooftop" or x.get("memory"):
        return x
    from builder import stage
    acts, said = x.get("action") or [], f"{x.get('say') or ''} {x.get('deed') or ''}"
    home = _at_home(x, place)
    if home:
        rest = [a for a in acts if not (a["who"] == home and a["do"] == "open" and a.get("to") == "door")]
        return dict(x, action=[*rest, {"who": home, "do": "open", "what": None, "to": "door", "with": None, "ends": "", "text": "", "word": "", "at_home": True}],
                    cast=[dict(c, does="stand") if c["who"] == home and c["does"] in ("run", "walk", "hold") else c for c in x["cast"]])
    had = (before or {}).get("holds_door")
    who = _holder(x, had)
    over = OVER.search(STILL.sub("", said)) or any(a["do"] in ("close", "slam") and a.get("to") == "door" and not a.get("kept") for a in acts) and not who
    if not who and (over or x.get("deed") and "touch" in x and had in [c["who"] for c in x["cast"]]):      # let go, or the plan says what the hands do in here and it isn't this
        return x
    who, still = who or had, bool(had) and had == (who or had) or (world.get("door") or {}).get("open", 0) > 40 and world["door"]["place"] == place
    if not who:
        return x
    x = dict(x, holds_door=who)
    me = next((c for c in x["cast"] if c["who"] == who), None)
    if not me or x["camera"]["shot"] in ("face", "detail", "thing") or place == "street" and any(t["kind"] in stage.BIG for t in x["things"]) and x["camera"]["shot"] == "far":
        return x                                                    # not in the picture, but the door is still in the hand in the next one
    rest = [a for a in acts if not (a["who"] == who and a["do"] in HANDS and a.get("to") in ("door", None, who) and not a.get("kept"))]
    if any(who in (a.get("who"), a.get("to")) and not a.get("kept") and not a.get("aim") and not a.get("own") for a in rest):
        return x                                                    # the hands have something else to do here
    x["cast"] = [dict(c, does=c["does"] if c["does"] in FREE else "stand", next=None, holds=None if c["holds"] == "door" else c["holds"]) if c is me else c for c in x["cast"]]
    x["things"] = [t for t in x["things"] if t["kind"] not in ("door", "open door", "front door")]
    x["action"] = [{"who": who, "do": "open", "what": None, "to": "door", "with": None, "ends": "", "text": "", "word": "", "holds": True, "still": still}, *(a for a in rest if not a.get("own"))]
    return x


def draw(S, a, t, end):
    """Beside the open door with a hand on its edge. It swings open first when nobody had it yet."""
    who, x, y = a["who"], S.wall["x"], action.WALL_Y
    if x < .2:
        S.wall["x"] = x = .34
        if "door" in S.objects:
            S.objects["door"]["at"][0] = x
    r, hx = math.radians(AJAR), x - WIDE / 2
    edge = lambda d, z=1.12: (hx + math.cos(math.radians(d)) * (WIDE - .04), y + math.sin(math.radians(d)) * (WIDE - .04), z)      # noqa: E731
    ex, ey, _ = edge(AJAR)
    stand = (round(ex - .4, 3), round(ey + .1, 3))
    S.beats(who).pop("L", None)
    if a.get("still") or S.n < 1.6:
        S.wall["open"] = AJAR
        S.go(who, [[0, *stand, 14], [S.n, *stand, 14]])
        S.hand(who, "L", (0, action._w(*edge(AJAR))), (S.n, action._w(*edge(AJAR))))
        S.touch(.1, who, "L", "door", at=[*edge(AJAR)])
        at = .1
    else:
        S.wall["open"] = 0
        a0, at = round(t + .12, 3), round(t + min(.75, (end - t) * .4), 3)
        S.go(who, [[0, *stand, 40], [a0, *stand, 40], [at, *stand, 14], [S.n, *stand, 14]])
        S.hand(who, "L", (0, None), *((round(a0 + (at - a0) * k, 3), action._w(*edge(AJAR * k))) for k in (.55, .8, 1)), (S.n, action._w(*edge(AJAR))))
        S.event("door", a0, "open", was=0, deg=AJAR, secs=round(at - a0, 3))
        S.touch(at, who, "L", "door", at=[*edge(AJAR)])
    if HANGS.search(f"{S.shot.get('say') or ''} {(S.shot.get('deed') or '') if S.shot.get('doer') == who else ''}") and S.n > 1:      # "bent like a shrimp": he hangs from it by that hand
        S.beats(who)["lean"] = [[0, .1], [round(S.n * .5, 3), .62], [S.n, .68]]
        for r in S.beats(who)["root"]:
            r[3] = 62                                               # from the side, or nobody sees that the back is bent
    elif S.cast[who].get("was") in FREE:                            # and the rest of him goes on: the free arm waves, the head is shaken
        S.cast[who]["does"] = S.cast[who]["was"]
        S.free = who
    _the_others(S, who, x, y)
    S.look(who, (0, [x + 1.0, y - .9, 1.35] if len(S.cast) > 1 else "camera"), (max(at, S.n * .5), "camera"))
    S.see += [(stand[0] - .46, stand[1], 1.8), (stand[0], stand[1], .1), (x + .56, y, 2.1), (x + .5, y, .1)]


def _the_others(S, who, x, y):
    """They come in through it, or wait their turn beside it: never between us and the hand on the door."""
    told = f"{S.shot.get('say') or ''} {S.shot.get('deed') or ''}"
    far = AWAY.search(told) or any(c["who"] != who and c["spot"].startswith("far ") for c in S.shot["cast"]) and not ENTERS.search(S.shot.get("deed") or "")
    free = [(w, c) for w, c in S.cast.items() if w != who and not {"root", "seat", "ride"} & set(c.get("beats") or {}) and w not in S.rides]
    for i, (w, c) in enumerate(free):
        ax, ay = round(x + .72 + .55 * i, 3), round(y - .62 - .12 * i, 3)
        if i == 0 and far and S.place == "street":                  # still on the way, however close the camera is: that's why he has to wait
            goes = c["does"] if action._walks(c["does"]) else None
            c.pop("next", None)
            a, b = round(x + 1.95, 3), round(x + (1.35 if goes else 1.75), 3)
            if goes:
                S.go(w, [[0, a, ay, -80], [S.n, b, ay, -80]])
            else:
                c.update(at=[b, ay], turn=-42)
            S.look(w, (0, [x - .8, y - .8, 1.4]))
            S.see += [(b + .2, ay, 1.75), (b, ay, .1)]
        elif i == 0 and action._walks(c["does"]) and (ENTERS.search(told) or S.place != "street"):
            c.pop("next", None)
            if S.place != "street":                                 # seen from inside: they come in towards us
                S.go(w, [[0, round(x + .08, 3), round(y + .75, 3), 8], [round(S.n * .4, 3), round(x + .12, 3), round(y - .1, 3), 12], [round(S.n * .9, 3), round(x + .5, 3), round(y - 1.0, 3), 22]])
                S.see += [(x + .85, y - 1.0, 1.75), (x + .5, y - 1.0, .1)]
                continue
            S.go(w, [[0, round(ax + .4, 3), round(ay - .1, 3), -78], [round(S.n * .55, 3), round(x + .25, 3), round(y - .5, 3), -100], [round(S.n * .95, 3), round(x + .05, 3), round(y + .42, 3), -165]])
            S.see.append((ax + .3, ay, 1.75))
        elif i == 0 and action._walks(c["does"]):                   # up to him, and not past him in front of the door
            c.pop("next", None)
            S.go(w, [[0, round(ax + .75, 3), ay, -80], [round(S.n * .7, 3), round(x + .68, 3), ay, -80], [S.n, round(x + .68, 3), ay, -62]])
            S.look(w, (0, [x - .8, y - .8, 1.4]))
            S.see += [(ax + .4, ay, 1.75), (ax, ay, .1)]
        else:
            c.update(at=[ax, ay], turn=-42)
            S.look(w, (0, [x - .8, y - .8, 1.4]))
            S.see += [(ax + .3, ay, 1.75), (ax, ay, .1)]
