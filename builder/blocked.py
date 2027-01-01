"""A shut door: what stands in front of it, who hammers on it from the inside, and what flies up from a bang on it.

Story 68 ("Your Wife Yelled 'Get Me...' and the Toilet Flushed") was dropped before it was drawn: "a wall of boxes is blocking her whole goddamn door" was a tower the camera stood in, without a door;
"she's been locked in all day" a woman who leans on a door with her back to us; and the cake that "flips onto your head" when she bangs was put there calmly by himself. Everything here goes by the words
of the shot, for any story. No Claude calls."""
import re

from builder import action

STUFF = r"(?:box|boxes|presents?|gifts?|parcels?|packages?|crates?|furniture|cardboard)"
PILE = re.compile(rf"\b(?:wall|pile|stack|tower|mountain|heap|barricade) of (?:\w+ ){{0,2}}{STUFF}\b|\b{STUFF} (?:wall|pile|stack|tower)\b", re.I)
IN_WAY = re.compile(r"\b(?:block\w*|barricad\w*|cover\w*|bur(?:y|ies|ied)|hid(?:es|ing|den)|in front of|against|walled? (?:\w+ )?(?:in|off|up)|seal\w*)\b", re.I)
DOOR = re.compile(r"\b(?:door|doorway)\b", re.I)
GIFTS = re.compile(r"\b(?:presents?|gifts?|birthday|christmas|wrapped)\b", re.I)
TOPPLES = re.compile(r"\b(?:crash\w*|burst\w*|break\w*|smash\w*) (?:\w+ ){0,2}through\b|\b(?:pile|wall|stack|tower|boxes|presents|gifts) (?:\w+ ){0,2}(?:tips?|tipp\w*|fall\w*|fell|toppl\w*|collaps\w*|comes? down|cav\w*|crash\w*)\b", re.I)
AWAY = re.compile(rf"\b(?:haul|carr(?:y|ie)|tak|clear|tow|cart|driv|drag)\w* (?:\w+ ){{0,2}}(?:away|off|out)\b|\b{STUFF} (?:\w+ ){{0,2}}gone\b|\bsee (?:\w+ ){{0,2}}floor\b|\b(?:pile|wall|stack|tower|boxes|presents|gifts) (?:\w+ ){{0,2}}(?:lands?|landed) on\b", re.I)
LOCKED = re.compile(r"\blocked (?:\w+ )?in(?:side)?\b|\b(?:can't|cannot|couldn't) get out\b|\btrapped (?:\w+ )?(?:in|inside|behind)\b|\bstuck (?:in|inside|behind) (?:the|her|his|your|a|that) (?:\w+ )?(?:bathroom|room|closet|toilet|door)\b", re.I)
FLIPS = re.compile(r"\b(?:flip|fli|fly|flew|land|pop|bounc|jump|splat|shoot|shot|toss|catapult)\w* (?:\w+ ){0,3}(?:on|onto|over|upon) (?:top of )?(?:your|his|her) (?:own )?head\b", re.I)
BANGS = re.compile(r"\b(?:bang|pound|hammer|slam|knock|kick|thump|shak)\w*\b", re.I)
ON_THE_DOOR = ("lean on", "feel", "tap", "push", "listen at", "hold", "support", "touch", "poke", "pat", "knock", "knock on", "bang on", "hit")
UP_TO_NECK = re.compile(rf"\b{STUFF} (?:\w+ ){{0,4}}up to (?:\w+ )?(?:neck|chin|chest|ears|shoulders)\b|\bhead (?:\w+ ){{0,3}}(?:sticks?|sticking|pokes?|poking|peeks?) (?:up )?(?:out of|above|over|from) (?:the |all the )?{STUFF}\b|\b{STUFF} (?:\w+ ){{0,2}}packed (?:\w+ ){{0,2}}around\b|\bwedged (?:\w+ ){{0,3}}(?:middle|between|in|among) (?:of )?(?:it|them|the (?:pile|heap|boxes))\b", re.I)
WIDE, DEEP, HIGH = 1.3, .45, 1.75                                   # the wall of boxes, in metres


def told(x):
    return " ".join(str(x.get(k) or "") for k in ("say", "joke", "deed", "shows"))


EVERY = re.compile(rf"\b(?:every|each|all|last)\b(?: \w+){{0,5}} {STUFF}\b", re.I)


def all_hauled(before, world):
    """Every box was hauled away in the shot before: none of them is left. One stood on the bare floor he was so happy about (scoreboard 8, cartoon 38, shots 37 and 38)."""
    said = f"{before.get('say') or ''}. {before.get('deed') or ''}"
    if AWAY.search(said) and EVERY.search(said):
        for k in ("boxes", "box wall", "parcel"):
            if k in world and not world[k].get("held"):
                del world[k]


def _a_pile(kind):
    return bool(re.search(rf"\b{STUFF}\b", kind, re.I) and re.search(r"\b(?:wall|pile|stack|tower)\b", kind, re.I)) or kind == "boxes"


def stands_there(x):
    """The words put a wall of boxes in front of a door: all of it in one sentence. "He stands in the open door. Boxes pile up in front of Gus" is a heap in the middle of the room."""
    parts = [str(x.get(k) or "") for k in ("say", "joke", "deed")] + re.split(r"(?<=[.!?])\s+", str(x.get("shows") or ""))
    return any(PILE.search(p) and IN_WAY.search(p) and DOOR.search(p) for p in parts)


def settled(scenes):
    """Boxes piled up in front of a door stay there in every shot of that room, until they come down."""
    from builder import relations
    out, up, gifts = [], {}, any(GIFTS.search(x.get("say") or "") for s in scenes for x in s["shots"])
    for s in scenes:
        shots, real = [], up
        if s["shots"] and all(x.get("when", "now") != "now" for x in s["shots"]):      # a memory changes nothing in what comes after
            up = dict(up)
        for x in s["shots"]:
            place = s["place"]
            if TOPPLES.search(x.get("say") or "") or place in (x.get("gone") or []) or place in up and (AWAY.search(x.get("say") or "") or any(_a_pile(g) or re.fullmatch(STUFF, g, re.I) for g in x.get("gone") or [])):
                was = up.pop(place, None)
                if was:
                    x = dict(x, gone=[*(x.get("gone") or []), "box wall"])
                    if any(a["do"] == "break through" for a in x.get("action") or []):      # out they fly, in front of who comes through
                        x["bursts"] = was
            elif relations.inside(place) and stands_there(x) and place != "bathroom" or any(t["kind"] == "box wall" for t in x["things"]):
                new = place not in up
                up[place] = {"gifts": gifts}
                x = dict(x, walled=dict(up[place], new=new))
            if place in up and not x.get("walled"):
                x = dict(x, walled=dict(up[place]))
            if x.get("walled"):                                     # the plan's own tower of them, somewhere else in the room, is this one
                x["things"] = [t for t in x["things"] if not _a_pile(t["kind"])] + [{"kind": "box wall", "spot": "back", "size": 1.0, "color": "#d8382c" if gifts else "#c89355", "text": "", "enters": "", "before": 1.0, "start": 0}]
                x["action"] = [dict(a, to="box wall") if a.get("to") and (_a_pile(a["to"]) or a["to"] == "door" and a["do"] in ON_THE_DOOR) else a for a in x.get("action") or []]      # nobody gets at the door through them
            shots.append(x)
        up = real
        out.append(dict(s, shots=shots))
    return out


def meant(x, world, place):
    """Somebody locked in, who yells through a door, and a thing that flies out of the hands and onto the head."""
    from builder import acted, relations
    say, words, here = x.get("say") or "", told(x), {c["who"] for c in x["cast"]}
    if UP_TO_NECK.search(words) and relations.inside(place) and ("gus" in here or len(here) == 1):      # he stood free beside the pile (cartoon 38, shots 28 to 33)
        who = "gus" if "gus" in here else next(iter(here))
        push = [a for a in x.get("action") or [] if a.get("who") == who and any(_a_pile(a.get(k) or "") for k in ("to", "what")) and a["do"] in ("push", "pull", "tap", "pat", "lean on", "shake", "touch", "feel")]      # packed in, he can't push the pile from outside (scoreboard 2, cartoon 38, shot 29)
        if not any(who in (a.get("who"), a.get("to")) and not a.get("kept") and a not in push for a in x.get("action") or []):
            return dict(x, buried=who, action=[a for a in x.get("action") or [] if a not in push], things=[t for t in x["things"] if not _a_pile(t["kind"])], cast=[dict(c, does="stand" if c["does"] not in ("shake head", "nod", "scream", "look around") else c["does"], next=None, holds=None) if c["who"] == who else c for c in x["cast"]])
    acts = [dict(a) for a in x.get("action") or []]
    for a in acts:
        if a["do"] == "put" and a.get("who") and a["who"] == a.get("to") and a.get("part") in (None, "head") and FLIPS.search(say) and not a.get("kept"):
            a["flips"] = True
            if BANGS.search(say) and relations.inside(place):       # from the bang on the door he stands in front of
                acts = [b for b in acts if not (b["do"] in ("hit", "bang on", "knock", "shake") and b.get("to") == "door")]
                return dict(x, action=acts, banged=a["who"], things=[t for t in x["things"] if t["kind"] != "door"])
            return dict(x, action=acts)
    mine = [a for a in acts if a.get("to") == "door" and a["do"] not in ("break through", "open") and a.get("who") in here]
    if LOCKED.search(say) and relations.inside(place) and (mine or any(t["kind"] == "door" for t in x["things"]) or place == "bathroom"):
        who = mine[0]["who"] if mine else next(iter(here)) if len(here) == 1 else x.get("doer") if x.get("doer") in here else None
        if who:
            acts = [a for a in acts if a.get("who") != who]
            return dict(x, action=acts, locked=who, things=[t for t in x["things"] if t["kind"] != "door"], cast=[dict(c, does="stand", next=None, holds=None) if c["who"] == who else c for c in x["cast"]])
    loud = acted.YELLS.search(f"{say} {x.get('deed') or ''}") or any("scream" in (c["does"], c["mood"]) for c in x["cast"])
    if loud and len(here) == 1 and relations.inside(place) and not x.get("walled") and mine and all(a["do"] in ("lean on", "bang on", "knock on", "knock", "hit", "feel") for a in mine) and (world.get("door") or {}).get("state", "whole") == "whole":
        return dict(x, action=[a for a in acts if a not in mine], locked=mine[0]["who"], calls=not BANGS.search(f"{say} {x.get('deed') or ''}"), things=[t for t in x["things"] if t["kind"] != "door"],      # who yells through a door is seen yelling: from behind it was only somebody who leans there (story 68, shots 2 and 16)
                    cast=[dict(c, does="stand", next=None, holds=None) for c in x["cast"]])
    return x


FREE = re.compile(r"\b(?:crawl|climb|wriggl|dig|dug|squirm|burst|break|pull|get|come)\w* (?:\w+ ){0,3}(?:out|free|loose)\b(?! his| her| your)|\bstands? free\b", re.I)


def still_in(x, packed, place):
    """Whoever is in the boxes up to the neck stays in them, shot after shot, until they get out or the boxes are carried off: two shots later he stood next to the pile (scoreboard 3, cartoon 38, shots 31, 34 and 35). packed = {who: place}."""
    here = {c["who"] for c in x["cast"]}
    if x.get("buried"):
        packed[x["buried"]] = place
        return x
    for who, where in list(packed.items()):
        said = f"{x.get('say') or ''} {x.get('deed') or ''}"
        if where != place or AWAY.search(said) or who in here and FREE.search(said) or any(_a_pile(g) for g in x.get("gone") or []):
            if where == place:
                packed.pop(who)
            continue
        if who not in here or any(a["do"] in ("carry", "drag", "throw", "land on", "push") and a.get("to") == who and not a.get("kept") for a in x.get("action") or []):
            continue
        acts = [a for a in x.get("action") or [] if a.get("who") != who and not (a.get("to") == who and a["do"] in ("hug", "lean on"))]
        cast = [dict(c, does=c["does"] if c["does"] in ("shake head", "nod", "scream", "look around") else "stand", next=None, holds=None) if c["who"] == who else c for c in x["cast"]]
        arm = x.get("doer") == who and re.search(r"\b(?:arm|hand) (?:\w+ ){0,3}(?:up |out )?(?:out of|from|through|between) the (?:boxes|pile)\b|\barm (?:\w+ ){0,2}out\b", f"{x.get('deed') or ''} {x.get('touch') or ''}", re.I)
        return dict(x, buried=who, action=acts, cast=cast, things=[t for t in x["things"] if not _a_pile(t["kind"])], **({"arm_out": True} if arm else {}))
    return x


def flip(S, a, t, end, place):
    """It jumps out of the hands, turns over in the air and comes down on the head; nobody put it there."""
    who, kind = a["who"], a["what"]
    x, y = S.at(who)
    h = S.h(who)
    if S.has.get(who) != kind:
        action._has(S, who, kind)
    rest = action._grip(S, who, kind, "R")[2]
    go = round(max(t + .45, min(end - 1.15, action._word(S, a, t, end - .9) or t + .7)), 3)
    lands = round(go + .5, 3)
    for s in ("R", "L"):
        k = -1 if s == "R" else 1
        at = rest.get(s) or (k * .2, -.4, .98)
        S.hand(who, s, (0, action._b(*at)), (go - .06, action._b(at[0], at[1], at[2] - .05)), (go + .1, action._b(k * .42, -.4, 1.42)), (lands, action._b(k * .5, -.3, 1.3)), (min(S.n, lands + .5), None))
    S.event(kind, go, "fly", to=[round(x, 3), round(y - .02, 3), round(1.72 * h, 3)], secs=.5, arc=.55, spin=6.28)
    S.event(kind, lands, "worn", by=who, at="head")
    S.cast[who]["shift"] = [[round(max(0, go - .02), 3), 0, 0, 0], [round(go + .1, 3), 0, .06, .06], [round(go + .26, 3), 0, .06, 0], [round(lands + .02, 3), 0, .06, 0], [round(lands + .1, 3), 0, .06, -.09], [round(lands + .28, 3), 0, .06, 0]]
    S.cast[who]["mood"], S.cast[who]["then"] = "shocked" if go < .8 else S.cast[who]["mood"], ["dead inside", round(lands + .1, 2)]
    S.look(who, (0, "camera"), (go + .05, [x, y - .3, 2.4]), (lands + .1, "camera"))
    S.see += [(x, y, 1.72 * h + .75), (x - .5, y, .5), (x + .5, y, .5)]
    S.contacts.append({"t": lands, "who": who, "with": "seat", "what": kind, "at": None, "own": True})
    S.has.pop(who, None)
    S.shake = True
    S.flipped = go


def _door(S):
    """The shut door on the back wall as something that can shake."""
    return S.objects.get("door") or action._add(S, action._entry({}, "door", S.place), {}, S.place)


def spot(S):
    return [S.wall["x"], round(action.WALL_Y - DEEP / 2 - .06, 3), 0]


def framed(S, order, shot, acts):
    """The first look at it has all of it, the top of the door and whoever stands beside it."""
    if (shot.get("walled") or {}).get("new") and S.wall and S.wall["kind"] == "door" and S.cast and not any(not a.get("kept") for a in acts):
        xs = [S.wall["x"] - WIDE / 2, S.wall["x"] + WIDE / 2, *(c["at"][0] + k for c in S.cast.values() for k in (-.5, .4))]
        order["camera"] = {**order["camera"], "shot": "act", "move": "still", "on": [round((min(xs) + max(xs)) / 2, 3), .3, 1.0], "angle": 0, "back": round(max(3.4, (max(xs) - min(xs)) * 1.75), 3), "side": 0, "past": None, "to": None, "level": 0, "over": 0, "up": 0}


ARM_OUT = re.compile(r"\b(?:stretch|reach|hold|thrust|stick|push|point)\w* (?:\w+ ){0,2}(?:arms?|hands?)\b[^.]{0,24}\b(?:out|toward|towards|at|to)\b|\barms? (?:breaks|comes|shoots|bursts) out\b", re.I)


def packed_in(S, order, shot):
    """Boxes all around somebody, up to the chin: only the head looks out."""
    from builder import openhand
    who = shot.get("buried")
    if who not in S.cast:
        return
    c, h = S.cast[who], S.h(who)
    x, y = c["at"][0], min(c["at"][1], .1)
    for w, o in S.cast.items():                                     # who drags something past them isn't in the boxes with them (scoreboard 11, cartoon 38, shot 29)
        root = (o.get("beats") or {}).get("root") if w != who else None
        if root and min(abs(r[1] - x) for r in root) < 1.5:
            ends = [r[1] for r in root]
            x = round(max(ends) + 1.3 if sum(ends) / len(ends) < 0 else min(ends) - 1.3, 3)
            break
    for k in ("beats", "shift", "next"):
        c.pop(k, None)
    c.update(at=[x, y], does="shake head" if c["does"] in ("shake head", "look around") else "stand", turn=max(-20, min(20, c["turn"])))
    for k in [k for k in S.objects if _a_pile(k)]:
        S.objects.pop(k)
    order["props"] = [p for p in order["props"] if not _a_pile(p["kind"]) and not (p["kind"] == "parcel" and abs(p["at"][0] - x) < 1.2)]
    S.loose += [{"kind": "box wall", "at": [round(x + dx, 3), round(y + dy, 3), 0], "rot": [0, 0, turn], "size": round(size * h, 3), "color": "#c89355", "text": "", "events": []}
                for dx, dy, size, turn in ((0, -.47, .71, 0), (-.8, -.2, .7, .2), (.82, -.14, .77, -.15), (-.42, .5, .8, 0), (.5, .55, .74, 0), (-1.35, .2, .42, .1), (1.4, .25, .46, 0))]
    laid, tossed, sides = None, None, []
    for a in shot.get("action") or []:                              # who comes in with something stands there with it
        o = S.cast.get(a.get("who"))
        if o and a["who"] != who and a["do"] == "put" and _a_pile(a.get("to") or "") and a.get("what") in S.objects and not {"seat", "ride"} & set(o.get("beats") or {}):
            laid = a
        elif o and a["who"] != who and a["do"] in ("throw", "put") and _a_pile(a.get("what") or "") and not {"seat", "ride"} & set(o.get("beats") or {}):
            tossed = a
        elif o and a["who"] != who and a["do"] in ("put", "pick up", "clutch", "offer") and a.get("what") in S.objects and not {"seat", "ride"} & set(o.get("beats") or {}) and a.get("to") not in S.cast:
            S.objects.pop(a["what"])
            o.pop("beats", None)
            o.update(holds={a["what"]: "R"}, does="stand")
            S.contacts[:] = [q for q in S.contacts if q["who"] != a["who"]]
    for w, o in S.cast.items():                                     # nobody else stands in them
        if w != who and not {"root", "seat", "ride"} & set(o.get("beats") or {}) and abs(o["at"][0] - x) < 1.75:
            k = 1 if o["at"][0] >= x else -1
            k = -k if k in sides else k                             # one on each side of them
            sides.append(k)
            o["at"] = [round(x + k * 1.02, 3), round(y - .95, 3)]      # in front of them, not behind: only her head looked out (scoreboard 2, cartoon 38, shot 32)
            o["turn"] = -44 if o["at"][0] >= x else 44
            S.see += [(o["at"][0], o["at"][1], 1.6), (o["at"][0] + (.3 if o["at"][0] >= x else -.3), o["at"][1], .6)]
    if shot.get("doer") == who and ARM_OUT.search(shot.get("deed") or ""):      # one arm comes out over the top of them (scoreboard 12, cartoon 38, shot 30)
        others = [w for w in S.cast if w != who]
        to = next((w for w in others if re.search(rf"\b(?:{openhand.NAMES.get(w, re.escape(w))})\b", shot["deed"], re.I)), others[0] if others else None)
        k = 1 if to and S.at(to)[0] >= x else -1
        up, side = round(min(.7, S.n * .3), 3), "L" if k > 0 else "R"
        S.hand(who, side, (.05, None), (up, action._w(x + k * .3, y - .2, 1.62 * h)), (up + .3, action._w(x + k * .62, y - .36, 1.7 * h)), (S.n, action._w(x + k * .66, y - .36, 1.68 * h)))
        c["turn"] = k * 22
        S.see.append((x + k * .9, y, 1.7 * h))
    for k, o in S.objects.items():                                  # what lay on the pile lies on these boxes now, not in the air
        if laid and k == laid["what"]:
            continue
        if any(w.get("on") and _a_pile(w["on"]) and w["kind"] == k for w in shot.get("world") or []) and not o["events"]:
            o["at"] = [round(x + .28, 3), round(y - .5, 3), round(.71 * h * HIGH + .01, 3)]
    if laid:                                                        # down on the box in front of his nose
        o, w = S.cast[laid["who"]], laid["who"]
        k = 1 if o["at"][0] >= x else -1
        u, top = round(S.n * .45, 3), [round(x + k * .3, 3), round(y - .52, 3), round(.71 * h * HIGH + .01, 3)]
        o.pop("beats", None), o.pop("next", None)
        o.update(does="stand", at=[round(x + k * .98, 3), round(y - .72, 3)], turn=k * -70)
        S.objects[laid["what"]].update(events=[], size=1.7)
        side = "L" if k > 0 else "R"
        S.event(laid["what"], 0, "held", by=w, hand=side)
        S.event(laid["what"], u, "rest", at=top, rot=[0, 0, 0])
        S.hand(w, side, (0, action._b((-1 if side == "R" else 1) * .2, -.42, 1.05)), (round(u - .22, 3), action._w(top[0], top[1], top[2] + .35)), (u, action._w(top[0], top[1], top[2] + .04)), (round(u + .25, 3), action._w(top[0], top[1], top[2] + .1)), (S.n, None))
        S.look(w, (0, who))
        S.look(who, (0, w), (u, [*top]))
        S.contacts[:] = [q for q in S.contacts if q["who"] != w]
        S.has.pop(w, None)
    if tossed:                                                      # one more box, from his arms up onto the others
        w, o = tossed["who"], S.cast[tossed["who"]]
        k = 1 if o["at"][0] >= x else -1
        o.pop("beats", None), o.pop("next", None)
        o.update(does="stand", at=[round(x + k * 1.45, 3), round(y - .75, 3)], turn=k * -58)
        S.contacts[:] = [q for q in S.contacts if q["who"] != w]
        S.has.pop(w, None)
        S.objects.pop("parcel", None)
        action._add(S, action._entry({}, "parcel", S.place), {}, S.place)
        S.objects["parcel"].update(size=1.25, events=[], color="#c89355")
        action._has(S, w, "parcel")
        u, to = round(max(.45, S.n * .4), 3), [round(x + k * .78, 3), round(y - .16, 3), round(.6 * h * HIGH + .16, 3)]
        for s, m in (("R", -1), ("L", 1)):
            S.hand(w, s, (round(u - .25, 3), action._b(m * .2, -.4, .8)), (u, action._b(m * .22, -.46, 1.45)), (round(u + .5, 3), action._b(m * .26, -.4, 1.2)), (S.n, None))
        S.event("parcel", u, "fly", to=to, secs=.4, arc=.45, spin=0)
        S.event("parcel", round(u + .4, 3), "rest", at=to, rot=[0, 0, 0])
        S.has.pop(w, None)
        S.look(who, (0, w), (u, to))
        S.look(w, (0, to))
        S.see += [(o["at"][0] + k * .3, o["at"][1], 1.7 * S.h(w)), (o["at"][0], o["at"][1], .1)]
    if shot.get("arm_out"):                                         # one arm comes up between them and points at the one he means
        to = next((w for w in S.cast if w == "wife"), next((w for w in S.cast if w != who), None))
        k = 1 if to and S.at(to)[0] >= x else -1
        side, u = "L" if k > 0 else "R", round(min(.5, S.n * .35), 3)
        S.hand(who, side, (0, action._b(k * .3, -.2, .9)), (u, action._b(k * .5, -.3, 1.5)), (S.n, action._b(k * .55, -.34, 1.42)))
        if to:
            S.look(who, (0, "camera"), (u, to))
        S.see.append((x + k * .7, y, 1.5))
    order["objects"] = [*S.objects.values(), *S.loose]
    S.see += [(x - .75, y, .2), (x + .75, y, .2), (x, y, 1.8 * h)]
    S.faces += [(x, y - .3, 1.45 * h)] if hasattr(S, "faces") else []


UP_IT_GOES = re.compile(rf"\bup (?:goes|go|comes?|shoots?)\b|\b(?:goes|go|shoots?|shooting|rises?|rising|grows?) (?:\w+ ){{0,2}}(?:up|higher)\b|\b(?:wall|pile|tower|boxes|{STUFF}) (?:\w+ ){{0,3}}(?:rises?|rising|grows?)\b", re.I)


def _goes_up(S, shot):
    """A wall of boxes that goes up in this shot isn't standing there already: row by row it comes out of the floor (cartoon 71, shot 7)."""
    o = S.objects.get("box wall")
    if not o or o["events"] or not UP_IT_GOES.search(f"{shot.get('say') or ''}. {shot.get('deed') or ''}. {shot.get('shows') or ''}"):
        return
    x, y, z = o["at"]
    high, secs, path = HIGH * o["size"] + .1, max(.7, min(1.6, S.n * .55)), [[0, x, y, z - HIGH * o["size"] - .1, 0], [.15, x, y, z - HIGH * o["size"] - .1, 0]]
    for k in range(1, 6):                                           # a jerk for every row
        t = .15 + secs * k / 5
        path += [[round(t - .06, 3), x, y, round(z - high * (1 - k / 5), 3), 0], [round(t, 3), x, y, round(z - high * (1 - k / 5), 3), 0]]
    S.event("box wall", 0, "drive", path=path)
    for who, c in S.cast.items():
        S.look(who, (0, [x, y, .3]), (round(.15 + secs, 3), [x, y, 2.4]))
        b = c.get("beats") or {}
        if not {"seat", "ride"} & set(b) and abs(S.at(who)[0] - x) < 1.3:      # beside it, a step back: nobody walks into it or has a hand on it before it's there
            side = -1 if S.at(who)[0] <= x else 1
            to = round(x + side * (WIDE / 2 * o["size"] + .5), 3)
            b.pop("R", None), b.pop("L", None), b.pop("root", None)
            c["at"] = [to, round(min(S.at(who)[1], y - .1), 3)]
            S.go(who, [[0, *c["at"], -side * 40], [round(S.n, 3), c["at"][0] + side * .1, c["at"][1], -side * 40]])
    S.see += [(x - WIDE / 2, y, .05), (x + WIDE / 2, y, high)]


def after(S, order, shot):
    packed_in(S, order, shot)
    _goes_up(S, shot)
    if not S.wall or S.wall["kind"] != "door":
        return
    x, y = S.wall["x"], action.WALL_Y
    who = shot.get("banged")
    if who in S.cast and getattr(S, "flipped", None):
        _door(S)
        S.event("door", max(.02, round(S.flipped - .05, 3)), "hit", way=1), S.event("door", round(S.flipped + .2, 3), "hit", way=1)
        S.see += [(x - .5, y, 2.0), (x + .5, y, .1)]
    who = shot.get("locked")
    if who in S.cast:
        c, h, n = S.cast[who], S.h(who), S.n
        at = (round(x + .84, 3), round(y - .52, 3))
        c.pop("beats", None), c.pop("next", None), c.pop("shift", None)
        c.update(does="stand", at=[*at], turn=-62, mood="scream" if c["mood"] in ("neutral", "happy", "smug", "excited") else c["mood"])
        S.go(who, [[0, *at, -62]])
        _door(S)
        order["camera"] = {**order["camera"], "angle": 0, "side": 0}      # from over there only the back of the head was seen
        if shot.get("calls"):                                       # both hands flat on it, and the yell goes past it to us
            c["mood"] = "scream"
            S.hand(who, "L", (0, action._w(x + .3, y - .07, 1.02)), (n, action._w(x + .3, y - .07, 1.02)))
            S.hand(who, "R", (0, action._w(x + .22, y - .07, 1.38 * h)), (n, action._w(x + .22, y - .07, 1.38 * h)))
            S.touch(.1, who, "R", "door", at=(x + .22, y - .07, 1.38 * h))
            S.beats(who)["lean"] = [[0, 0], [.2, .2], [.45, .08], [min(n - .05, .7), .22], [n, .16]]
            S.look(who, (0, [x + .1, y, 1.4]), (min(.3, n * .2), "camera"))
            S.see += [(x - .5, y, 2.05), (x - .5, y, .1), (at[0] + .3, at[1], 1.75 * h)]
            order["objects"] = [*S.objects.values(), *S.loose]
            return
        shake, t = [(0, action._w(x + .37, y - .12, .95))], .1      # the left hand rattles the handle
        while t < n:
            shake.append((round(t, 3), action._w(x + .37 + (.05 if len(shake) % 2 else -.03), y - .12 - (.05 if len(shake) % 2 else 0), .95)))
            t += .09
        S.hand(who, "L", *shake)
        fist, t = [(0, action._w(x + .42, y - .5, 1.62 * h))], .22      # the right one hammers
        while t < n - .1:
            fist += [(round(t, 3), action._w(x + .16, y - .07, 1.42 * h)), (round(t + .2, 3), action._w(x + .4, y - .52, 1.66 * h))]
            S.event("door", round(t, 3), "hit", way=1)
            t += .4
        S.hand(who, "R", *fist)
        S.touch(.22, who, "R", "door", at=(x + .16, y - .07, 1.42 * h))
        S.look(who, (0, [x + .1, y, 1.4]), (n * .3, "camera"), (n * .55, [x + .1, y, 1.4]), (n * .75, "camera"))
        S.see += [(x - .5, y, 2.05), (x - .5, y, .1), (at[0] + .3, at[1], 1.75 * h)]
        S.shake = True
    down = next((e for e in S.objects["door"]["events"] if e["do"] == "down"), None) if "door" in S.objects else None
    if shot.get("bursts") and down:
        if "box wall" not in S.objects:
            action._add(S, dict(action._entry({}, "box wall", S.place), color="#d8382c" if shot["bursts"]["gifts"] else "#c89355"), {}, S.place)
        S.objects["box wall"].update(at=spot(S), rot=[0, 0, 0], size=1.0, events=[])
        S.event("box wall", max(.02, round(down["t"] - .15, 3)), "hit", way=1), S.event("box wall", down["t"], "tip", way="front")
        S.see += [(x - WIDE / 2, y - .3, 1.8), (x + WIDE / 2, y - .3, .05), (x, y - 2.0, .05)]
    wall = shot.get("walled")
    if wall and not shot.get("locked"):
        order["props"] = [p for p in order["props"] if p["kind"] != "box wall"]
        if "box wall" not in S.objects:
            action._add(S, dict(action._entry({}, "box wall", S.place), color="#d8382c" if wall["gifts"] else "#c89355"), {}, S.place)
        side = -1.0 if x > 0 else 1.0
        for c in S.cast.values():
            if not {"root", "seat", "ride"} & set(c.get("beats") or {}) and abs(c["at"][0] - x) < .95 and (wall.get("new") or c["at"][1] > -.2) and not shot.get("leans"):      # beside it, so it's seen whole
                others, to = [o["at"] for o in S.cast.values() if o is not c], x + side
                while any(abs(o[0] - to) < .55 and abs(o[1] - c["at"][1]) < .5 for o in others) and abs(to) < 2.2:      # and never where somebody stands already
                    to += side * .1
                c["at"] = [round(to, 3), min(.15, c["at"][1])]
        if wall.get("new"):
            S.see += [(x - WIDE / 2, y, 2.1), (x + WIDE / 2, y, .05)]
    order["objects"] = [*S.objects.values(), *S.loose]
