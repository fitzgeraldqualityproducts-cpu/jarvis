"""What happened stays so: the crash, the room, the page and what somebody lies under, all through the story.

In cartoon 53 seven of eight big moments were clear as test pictures and one of twelve in the finished video. The plan had written everything again for every shot: the truck in the wall was parked in
the middle of the room, floated, was gone and came back; Gus was free, then the couch fell on him a second and a third time; the room next door had the same name and other walls; and one page was two,
with the wrong word on it. None of that is for the plan to decide, so it's settled here, before stage.carry() and action.carry() take over. No Claude calls."""
import re

from builder import aimed, action

SAME_ROOM = re.compile(r"^(?:bare|empty|emptied|cleared|messy|dark|small|big|tidy|clean|old|plain|gus's|your|the) ")
CLEARED = re.compile(r"\b(?:tow\w*|drives? (?:off|away|out|home|back)|drove (?:off|away|out|home|back)|back\w* (?:it )?out|revers\w*|haul\w* (?:it )?(?:off|away)|repair\w*|patch\w*|fix\w*|plaster\w*|rebuil\w*|new wall|later|tomorrow|next (?:day|morning|week|month|year))\b", re.I)
LIFTED = re.compile(r"\b(?:free|loose|lift\w*|pull\w* (?:you|him|her) out|get\w* (?:it |the \w+ )?off|got (?:it |the \w+ )?off|crawl\w* out|climb\w* out|stand\w* up|get\w* up|got up|roll\w* (?:it |the \w+ )off|dig\w* (?:you|him|her) out|(?:wriggl|squirm|squeez|slip|worm|slid)\w* (?:\w+ )?out|later|tomorrow|next (?:day|morning|week))\b", re.I)
WALKS = re.compile(r"\b(?:walk|step|stroll|come|came|climb|march|storm|sneak|tiptoe|wander)\w*(?: \w+){0,2} (?:in|inside|through|over|up)\b", re.I)
BY_CAR = re.compile(r"\b(?:cars?|trucks?|vans?|driv\w*|drove|crash\w*|smash\w*|floors? it|ram\w*|plow\w*)\b", re.I)


ELSEWHERE = re.compile(r"\b(?:rest|nursing|retirement|care|old folks'?) home\b|\b(?:hospital|hotel|motel|prison|jail|cell|cabin|shelter|(?:new|other|own|someone else's|neighbou?r's) (?:flat|apartment|house|home|place))\b", re.I)
SET_DOWN = re.compile(r"\b(?:is |gets? |climbs? |jumps? |slides? |hops? |steps? |has (?:got|climbed|jumped) )?(?:down|off) (?:from |of )?(?:\w+'s |his |her |their |your )?(?:shoulders|back|arms)\b|\b(?:sets?|puts?|has set|has put|lowers?|drops?) (?:\w+ ){1,2}(?:back )?(?:down\b|on (?:his|her|their|your) (?:own )?feet)|\bback on (?:his|her|their) (?:own )?feet\b", re.I)
RIDES_ON = ("stand", "walk", "run", "sneak", "stagger", "stumble", "carry", "hold", "hips", "carried", "sit", "scream", "gasp", "startle", "cry", "laugh")
BENT = re.compile(r"\bbent (?:in half|over|double|in two)\b|\bhunch(?:ed|es|ing)?\b(?! (?:that|is|was))|\bdoubled over\b|\bback (?:goes|went|just went) (?:crack|pop|out|snap)\b|\b(?:crack|pop|snap) (?:goes|went) (?:your|his|her) back\b|\b(?:throws?|threw|puts?) (?:your|his|her) back out\b|\b(?:your|his|her) (?:\w+ )?back (?:goes|gives(?: out| way)?|went|gave(?: out| way))(?= *(?:[.,!?;]|$))", re.I)
CRACKS = re.compile(r"\b(?:crack|pop|snap|throws?|threw|goes|went|gives|gave)\b", re.I)
UPRIGHT = re.compile(r"\b(?:straight(?:en\w*|s? up)|stands? (?:up )?(?:straight|tall)|good as new|fix(?:es|ed) (?:your|his|her) back|cracks? (?:it|you|him|her|(?:your|his|her) back) back|later|tomorrow|next (?:day|morning|week|month|year))\b", re.I)
SWADDLED = re.compile(r"\b(?:tight\w*|tuck\w*|swaddl\w*|bundl\w*|burrito|cocoon|pinn?ed|like a baby|rolled up)\b", re.I)


def _home(place):
    """The plain name of a room: "bare living room" is the living room."""
    return SAME_ROOM.sub("", str(place).replace("_", " ").strip())


def rooms(scenes):
    """The same scenes, with one look for one room. The bare one next to the furnished one is another flat for whoever watches."""
    from builder import stage
    known, first = stage.places(), {}
    other = lambda s: s["place"].replace("_", " ") != _home(s["place"]) and any(ELSEWHERE.search(f"{x.get('say') or ''} {x.get('shows') or ''} {x.get('joke') or ''}") for x in s["shots"])      # noqa: E731    the bare room of the rest home isn't his living room (cartoon 54, shots 40 and 41)
    for s in scenes:                                                # the furnished one, when the story has it anywhere
        if other(s):
            continue
        name = _home(s["place"])
        if name not in first or s["place"].replace("_", " ") == name:
            first[name] = s["place"]
    out = []
    for s in scenes:
        to = s["place"] if other(s) else first[_home(s["place"])]
        if to != s["place"] and to in known:
            spots = known[to]["spots"]
            s = dict(s, place=to, shots=[dict(x, cast=[dict(c, spot=c["spot"] if c["spot"] in spots else "middle") for c in x["cast"]],
                                              things=[dict(t, spot=t["spot"] if t["spot"] in spots else "middle") for t in x["things"]]) for x in s["shots"]])
        out.append(s)
    return out


def one_page(scenes):
    """The same scenes, where a page somebody carries without words and the one they show at last are the same sheet."""
    shown = {}                                                      # who shows a page with words: from which shot on
    rows = [x for s in scenes for x in s["shots"]]
    for i, x in enumerate(rows):
        for who in [c["who"] for c in x["cast"] if c["holds"] == "paper" and c.get("text")] + [a["who"] for a in x.get("action") or [] if a.get("what") == "paper" and a.get("text") and a.get("who")]:
            shown.setdefault(who, i)
    if not shown:
        return scenes
    n, out = 0, []
    for s in scenes:
        shots = []
        for x in s["shots"]:
            here = {c["who"] for c in x["cast"]} & set(shown)
            if here:
                cast = [dict(c, holds="paper") if c["who"] in here and c["holds"] in ("notice", "sign") and not c.get("text") else c for c in x["cast"]]
                acts = [dict(a, what="paper") if a.get("who") in here and a.get("what") == "notice" and not a.get("text") and a["do"] in ("clutch", "offer", "pick up", "unfold", "give") else a for a in x.get("action") or []]
                x = dict(x, cast=cast, **({"action": acts} if x.get("action") else {}))
            shots.append(x)
            n += 1
        out.append(dict(s, shots=shots))
    return out


A_NOTE = re.compile(r"^(?:folded|crumpled|torn|open|small|little|handwritten|white) (?:\w+ )?(?:note|paper|letter|sheet)$")
FLIES = re.compile(r"^(?:flying|falling|fallen|floating|landed|dropped) ")


def plain(scenes):
    """The same scenes, where a "flying couch" is the couch. As a thing of its own it hung in the air while the real one stood in the room."""
    def name(k):
        n = FLIES.sub("", k) if isinstance(k, str) else k
        if isinstance(k, str) and A_NOTE.search(k):                 # a "folded note" learned as a thing of its own had no writing on it when she opened it (scoreboard 3, cartoon 33, shot 36)
            return "paper"
        return n if n != k and action.can(n) else k
    def must(x):
        return {"must": dict(x["must"], things=[name(k) for k in x["must"].get("things") or []])} if x.get("must") else {}
    return [dict(s, shots=[dict(x, things=[dict(t, kind=name(t["kind"])) for t in x["things"]], gone=[name(k) for k in x.get("gone") or []], cast=[dict(c, holds=name(c["holds"])) if c.get("holds") else c for c in x["cast"]], **must(x),
                                **({"action": [dict(a, what=name(a.get("what")), to=name(a.get("to")), **({"with": name(a["with"])} if a.get("with") else {})) for a in x["action"]]} if x.get("action") else {})) for x in s["shots"]]) for s in scenes]


SMASHED = re.compile(r"\b(?:every|all (?:of )?the|each|most|both) (?:\w+ )?walls?\b|\bholes (?:\w+ ){0,2}(?:gape|everywhere|all (?:over|around))|\bfull of holes\b|\b(?:another|next) (?:\w+ )?(?:wall|hole)\b", re.I)
LAST_WALL = re.compile(r"\b(?:last|only|final|one remaining) (?:\w+ )?wall\b|\b(?:unbroken|untouched|solid|intact) wall\b|\bwall without a hole\b", re.I)
CEILING = re.compile(r"\bceiling(?:'s| is)?\b[^.,;]{0,24}\b(?:sag|sink|bend|bulg|droop|buckl|com(?:es|ing) down|hang(?:s|ing) low)\w*|\b(?:sagging|sinking|bulging|buckling|drooping) ceiling\b", re.I)


SUN = re.compile(r"^(?:the )?(?:\w+ )?(?:sun|sunrise|sunset|sunlight|dawn)$|^(?:pink|morning|dawn|red|orange) (?:sky|light|sun)$", re.I)
SUN_UP = re.compile(r"\bsun (?:comes|is coming|creeps|peeks|goes|is) up\b|\bsun (?:rises|is rising)\b|\bsky (?:turns?|goes|gets?|is(?: turning)?) (?:pink|orange|red|light|bright)\b|\b(?:at|it's|it is) (?:sunrise|dawn)\b", re.I)


EVENING = re.compile(r"\b(?:tonight|evening|at night|that night|nightfall|(?:gets?|got|turns?) dark|goes down|next (?:day|week|month|morning)|later)\b", re.I)


def daybreak(scenes):
    """The same scenes; where the sun comes up it does so outside the real window, and it stays up. "Rising sun" was a thing of its own, a second window painted with a sun that stood before the
    door, the bed and the couch in nine shots, with the night still in the window behind it (cartoon 77, shots 26 to 42)."""
    out, up = [], False
    for s in scenes:
        rows = []
        for x in s["shots"]:
            things = [t for t in x["things"] if not SUN.match(str(t["kind"]))] if s["place"] not in ("town", "space") else x["things"]
            told = f"{x.get('say') or ''} {x.get('shows') or ''}"
            now = x.get("when") != "earlier" and not s.get("night") and bool(len(things) < len(x["things"]) or SUN_UP.search(told))
            up = up and not EVENING.search(x.get("say") or "") or now
            if len(things) < len(x["things"]):
                must = x.get("must") or {}
                x = dict(x, things=things, **({"must": dict(must, things=[k for k in must.get("things") or [] if not SUN.match(str(k))])} if must else {}))
            if up and not s.get("night"):
                x = dict(x, dawn=True)
                if now and re.search(r"\b(?:sun|sky|light)\b", str(x.get("deed") or ""), re.I) and action.relations.inside(s["place"]) and not any(t["kind"] in ("window", "door") for t in things):
                    x["to_window"] = True
            rows.append(x)
        out.append(dict(s, shots=rows))
    return out


def walls(scenes):
    """The same scenes, where "every wall's smashed but one" shows more than one hole, "the last wall" is one without any, and a ceiling that sags hangs over their heads from then on.
    There was one wall with one hole, he knocked for the present right beside it, and the ceiling was a beam that fell to the floor (cartoon 75, shots 21 to 28)."""
    out, had = [], {}
    for s in scenes:
        rows, was = [], had.setdefault(s["place"], {"hole": False, "many": False, "whole": False, "low": False})
        for x in s["shots"] if action.relations.inside(s["place"]) else ():
            told = f"{x.get('say') or ''} {x.get('deed') or ''}"
            smash = any(a["do"] in ("smash", "hit", "kick", "break through") and a.get("to") == "wall" for a in x.get("action") or [])
            hole = any(t["kind"] == "hole" for t in x["things"])
            was["many"] |= bool((was["hole"] or hole) and SMASHED.search(f"{told} {x.get('shows') or ''}"))
            was["whole"] = not smash and (was["whole"] or (was["hole"] or hole) and bool(LAST_WALL.search(told)))
            was["hole"] |= smash or hole
            if CEILING.search(told):
                x = dict(x, things=[t for t in x["things"] if t["kind"] != "beam"], ceiling_sags="now" if not was["low"] else "still", **({"must": dict(x["must"], things=[k for k in x["must"].get("things") or [] if k != "beam"])} if x.get("must") else {}))
                was["low"] = True
            elif was["low"]:
                x = dict(x, ceiling_sags="still")
            if was["whole"]:
                x = dict(x, whole_wall=True, things=[t for t in x["things"] if t["kind"] != "hole"])
            elif was["many"]:
                x = dict(x, many_holes=True)
            rows.append(x)
        out.append(dict(s, shots=rows or s["shots"]))
    return out


def at_hole(scenes):
    """The same scenes, where a shot whose own plan has the hole in it is marked: the wall it's in is what we look at there, and only there."""
    return [dict(s, shots=[dict(x, at_hole=True) if any(t["kind"] == "hole" and t.get("start", 1) for t in x["things"]) else x for x in s["shots"]]) for s in scenes]


SNOW = re.compile(r"\b(?:in|into|through|across|on|onto|from) the (?:\w+ ){0,2}snow\b|\bsnowy\b|\bcovered in snow\b|\bknee-deep snow\b", re.I)


def snowed(scenes):
    """A story in the snow has snow on the street, in every shot out there from the first one that tells of it: they dragged him over a dry pavement "into the snow" (scoreboard 3, cartoon 33, shot 28)."""
    out, lies = [], False
    for s in scenes:
        if s["place"] != "street":
            out.append(s)
            continue
        lies = lies or any(SNOW.search(f"{x.get('say') or ''}. {x.get('deed') or ''}. {x.get('shows') or ''}. {x.get('touch') or ''}") for x in s["shots"])
        white = {"kind": "flood", "spot": "road", "size": .45, "color": "#f3f7fc", "text": "", "enters": "", "before": .45, "start": 0}
        out.append(s if not lies else dict(s, shots=[x if any(t["kind"] == "flood" for t in x["things"]) else dict(x, things=[*x["things"], dict(white)]) for x in s["shots"]]))
    return out


BURNS = re.compile(r"\bburn(?:s|t|ed|ing)?\b|\bblack(?:ened|er)?\b|\bcharred\b|\bon fire\b", re.I)
BLOWS_UP = re.compile(r"\b(?:explod\w*|explosion|blows? up|blew up|bursts?)\b", re.I)
PARTY = re.compile(r"\bpart(?:y|ies)\b|\bbirthday\b", re.I)


def in_it_already(x):
    """"You're locked out in a blanket": it's around him from the first picture on, he doesn't wind it round himself there (scoreboard 3, cartoon 37, shot 2)."""
    first = f"{str(x.get('shows') or '').split('Then:')[0]} {x.get('say') or ''}"
    mine = [a for a in x.get("action") or [] if a["do"] == "wrap" and a.get("what") == "blankets" and a["who"] == a.get("to")]
    if not mine or not re.search(r"\bin (?:only |just |nothing but )?(?:a|his|her|your|the) (?:\w+ )?blanket\b", first, re.I) or re.search(r"\b(?:wrap|wind|roll|pull|throw|grab)\w*\b", f"{x.get('say') or ''} {x.get('deed') or ''}".replace("wrapped around", ""), re.I):
        return x
    who = {a["to"] for a in mine}
    return dict(x, action=[a for a in x["action"] if a not in mine], cast=[dict(c, wears="blankets") if c["who"] in who else c for c in x["cast"]])


ALL_GONE = re.compile(r"\b(?:they(?:'re| are)|it(?:'s| is)|everything(?:'s| is)|boxes are) (?:\w+ )?gone\b", re.I)
STRETCHED = re.compile(r"\bstretch\w* (?:himself |herself )?out\b|\blies down\b|\bsprawl\w*\b|\b(?:whole )?body (?:is )?lying\b", re.I)


def gone_too(x):
    """"By morning they're all gone", and one box still stood on the doormat (scoreboard 3, cartoon 38, shot 15)."""
    pic = str(x.get("shows") or "")
    if not ALL_GONE.search(x.get("say") or "") or not re.search(r"\bbox(?:es)?\b|\bparcels?\b|\bdoorsteps?\b", pic, re.I) or not re.search(r"\b(?:empty|bare|no|not one|not a single)\b", pic, re.I):
        return x
    return dict(x, gone=list(dict.fromkeys([*(x.get("gone") or []), "parcel", "boxes", "box pile"])))


def lies_down(x):
    """Who stretches out on the couch lies on it (scoreboard 3, cartoon 38, shots 46 and 47: he only sat there)."""
    if not STRETCHED.search(f"{x.get('deed') or ''}. {x.get('touch') or ''}"):
        return x
    who = x.get("doer")
    return dict(x, action=[dict(a, do="lie") if a["do"] == "sit" and a.get("to") in ("couch", "bed") and a.get("who") == who else a for a in x["action"]]) if x.get("action") else x


IN_ARMS = r"\b(?:both |his |her |their |the other |other |one )*arms? (?:wrapped |still |tight(?:ly)? )*(?:around|holding|hugging) (?:the|that|his|her) {0}\b|\b{0} (?:is )?in (?:his|her|both|their) arms\b"


def in_arms(x):
    """"Both arms around the parcel" while it lay on the lawn beside him (scoreboard 4, cartoon 37, shot 2)."""
    from builder import stage
    who, text = x.get("doer") or (x["cast"][0]["who"] if len(x["cast"]) == 1 else None), f"{x.get('touch') or ''}. {str(x.get('shows') or '').split('Then:')[0]}"
    me = next((c for c in x["cast"] if c["who"] == who), None)
    kind = next((t["kind"] for t in x["things"] if t["kind"] in stage.HOLDS and re.search(IN_ARMS.format(re.escape(t["kind"])), text, re.I)), None)
    if not me or me.get("holds") or not kind or any(c.get("holds") == kind for c in x["cast"]) or any(kind in (a.get("what"), a.get("to")) for a in x.get("action") or []):
        return x
    return dict(x, things=[t for t in x["things"] if t["kind"] != kind], cast=[dict(c, holds=kind) if c is me else c for c in x["cast"]])


def with_it(x):
    """A face so near that the box in his arms was cut off, when the picture is about both (scoreboard 4, cartoon 37, shots 4 and 39)."""
    cam, must = x["camera"], (x.get("must") or {}).get("things") or []
    me = next((c for c in x["cast"] if c["who"] == cam.get("on")), None)
    if not me or not (cam["shot"] in ("face", "close") and me.get("holds") in must and me["holds"] in BULKY):
        return x
    return dict(x, camera=dict(cam, shot="medium"))


BULKY = ("parcel", "box", "boxes", "cake", "bucket", "suitcase", "pillow", "toaster")


def burnt(x):
    """A pizza that burns is black, and it doesn't blow up unless the story says so (scoreboard 3, cartoon 37, shot 1)."""
    told = f"{x.get('say') or ''} {x.get('deed') or ''}"
    if not re.search(r"\bpizza\b", f"{told} {x.get('shows') or ''}", re.I) or not BURNS.search(told) or not ("pizza" in [t["kind"] for t in x["things"]] or any("pizza" in (a.get("what"), a.get("to")) for a in x.get("action") or [])):
        return x
    acts = [a for a in x.get("action") or [] if not (a["do"] == "explode" and a.get("to") == "pizza" and not BLOWS_UP.search(told))]
    things = [dict(t, color="#1f1613") if t["kind"] == "pizza" else t for t in x["things"]]
    if len(acts) != len(x.get("action") or []) and not any(t["kind"] == "pizza" for t in things):
        things.insert(0, {"kind": "pizza", "spot": "stove" if x.get("stove") else "middle", "size": 1.6, "color": "#1f1613", "text": "", "enters": "", "before": 1.6, "start": 0})
    return dict(x, things=things, tint={**(x.get("tint") or {}), "pizza": ("#1f1613", "whole")}, **({"action": acts} if x.get("action") is not None else {}))


def settled(scenes):
    from builder import events, hauling, labels, stays
    party = any(PARTY.search(f"{x.get('say') or ''} {x.get('shows') or ''}") for s in scenes for x in s["shots"])
    scenes = [dict(s, shots=[dict(with_it(in_arms(in_it_already(lies_down(gone_too(burnt(x)))))), **({"party": True} if party else {})) for x in s["shots"]]) for s in snowed(scenes)]
    return events.fallen(at_hole(walls(daybreak(one_page(rooms(hauling.settled(plain(stays.settled(labels.settled(aimed.settled(scenes)))))))))))


def walks_in(x, hole):
    """The shot in which somebody comes in through the hole that is there already: on their feet, and not once more by car (cartoon 53, shot 20)."""
    say, acts = x.get("say") or "", []
    for a in x.get("action") or []:
        if a["do"] in ("drive through", "break through") and a.get("who") and hole and not BY_CAR.search(say) and (WALKS.search(say) or a["do"] == "drive through"):
            x = dict(x, cast=[dict(c, does="walk") if c["who"] == a["who"] and c["does"] in ("stand", "walk") else c for c in x["cast"]])
            continue
        acts.append(a)
    return dict(x, action=acts) if len(acts) != len(x.get("action") or []) else x


def not_again(x, world, pose, place):
    """The shot without what happened already and is still so: the couch that lies on him doesn't fall on him, the truck that sticks in this wall doesn't come through it, and who is wound up isn't wound up again."""
    acts, had = [], False
    for a in x.get("action") or []:
        p = pose.get(a.get("to")) or {}
        if a["do"] == "land on" and p.get("do") == "land on" and p.get("what") == a.get("what") and (world.get(a.get("what")) or {}).get("over") == a["to"]:
            had = True
        elif a["do"] == "wrap" and p.get("do") == "wrap" and p.get("what") == a.get("what"):
            had = True
        elif a["do"] == "drive through" and (world.get(a.get("what")) or {}).get("in_wall") and world[a["what"]]["place"] == place:
            had = True
        else:
            acts.append(a)
    return dict(x, action=acts) if had else x


def stays(k, x, world):
    """Is this one of the things a plan may not take away by itself? Only the words can."""
    w = world.get(k) or {}
    say = x.get("say") or ""
    return bool(w.get("in_wall") and not CLEARED.search(say) or k == "hole" and any(q.get("in_wall") for q in world.values()) and not CLEARED.search(say) or w.get("over") and not LIFTED.search(say))


def back_in(place, world, crashed):
    """Back in a room something crashed into: it's still in the wall, whatever happened to a truck elsewhere."""
    for kind, size in (crashed.get(place) or {}).items():
        if (world.get(kind) or {}).get("held") is None:
            action._entry(world, kind, place, spot=None, on=None, size=size, in_wall=True)
            action._entry(world, "hole", place, spot="wall", on=None, size=max(1.7, action.size(kind)[2] * size * 1.3))


def parked(o, S, spots, wide=.95):
    """Puts a car or truck where it stopped: its nose in the room, the rest still outside."""
    x, y = (S.wall["x"], action.WALL_Y) if S.wall else (spots.get("wall") or (-1.75, 1.93))[:2]
    long = action.size(o["kind"])[0] * o["size"]
    o["at"], o["rot"], o["in_wall"] = [round(x, 3), round(y + long / 2 - min(wide, long * .4), 3), 0], [0, 0, 1.5708], True


IN_HOLE = re.compile(r"\b(?:holes?|walls?)\b", re.I)
BACK_IN = re.compile(r"\b(?:head|herself|himself|themselves)\b(?: \w+){0,2} back (?:through|into|out of|in)\b|\bleav\w+ the hole\b|\bback out of the hole\b", re.I)
ABOVE = re.compile(r"\babove\b|\bceiling\b|\blook\w* up\b|\bcalls? down\b|\bdown (?:through|at|to)\b", re.I)


def not_in_hole(p, x):
    """Is whoever leaned out of the hole somewhere else by now? Without it the landlady stayed in the wall for half of cartoon 56, and the millionaire couldn't kiss her. The plan lists what is seen: no hole
    in it and none in what it says is shown, then they stand in the room like everybody."""
    return bool(x.get("shows")) and not x.get("at_hole") and not IN_HOLE.search(x["shows"])


def ride_over(p, x, mine, other, acts):
    """Is somebody off the other one's back or out of their arms again? The plan had the builder down at the door, and he sat on Gus's shoulders for four more shots, on top of everything that happened there
    (cartoon 54, shots 17 to 20). True when the plan's picture says so, when the one below or on top does something of their own that can't be done like that, or when the plan has only one of them in it."""
    if p["do"] == "peek out":
        return not_in_hole(p, x)
    if p["do"] not in ("carry", "get on") or not other:
        return False
    from builder import hauling
    here = {c["who"]: c for c in x["cast"]}
    if SET_DOWN.search(x.get("shows") or "") or hauling.let_go(p, x, mine, other, acts):
        return True
    top, low = here.get(mine), here.get(other)
    if low and not top and low["does"] not in RIDES_ON:
        return True
    if any(a.get("who") == mine and (a["do"] in ("open", "close", "slam", "kick", "push", "drag", "climb on") or a.get("to") not in (None, mine, other)) and a.get("to") not in here for a in acts):
        return True
    arms = p["do"] == "carry" and "shoulder" not in str(p.get("ends") or "") and "back" not in str(p.get("ends") or "")
    return bool(arms and any(a.get("who") == other and a["do"] in ("unfold", "open", "wrap", "sit", "attach", "throw", "pour") for a in acts))


def one_crowd(things, new):
    """The crowd of this shot, once: the plan's when it has one here (new = how many of the things are the plan's), else the one from before. People who stand in line are that crowd. In cartoon 54 a crowd on
    the left and another at the back piled up on top of the line, the door and the couch."""
    mine = [t for t in things[:new] if t["kind"] in ("crowd", "line")]
    if any(t["kind"] == "line" for t in mine):
        return [t for t in things if t["kind"] != "crowd"]
    if not mine:                                                    # the latest one
        old = [t for t in things if t["kind"] == "crowd"]
        mine = old[-1:]
    keep = {id(t) for t in mine if t["kind"] == "crowd"} if len(mine) < 3 else {id(mine[0])}
    return [t for t in things if t["kind"] != "crowd" or id(t) in keep]


def stoops(x, bent):
    """The shot with who is bent over in it, for as long as the words don't straighten them: bent = {who: ...} from before, changed here. {who: "now" or "still"} goes into x["stoop"]."""
    say, cast = x.get("say") or "", x["cast"]
    here = [c["who"] for c in cast]
    if UPRIGHT.search(say):
        bent.clear()
    for a in x.get("action") or []:                                 # carried or in bed the back is straight again
        if a["do"] in ("carry", "get on", "lay", "lie", "wrap") and not a.get("kept"):
            bent.pop(a.get("to"), None), bent.pop(a.get("who"), None)
    m = BENT.search(say)
    fresh = None
    if m and here:
        who = "gus" if "gus" in here and (re.search(r"\byour?\b", say, re.I) or len(here) == 1) else action._whom(say, here) or here[0]
        if who not in bent:
            fresh = who if CRACKS.search(m.group(0)) else None      # it happens now; else they are so already
            bent[who] = True
    now = {w: "now" if w == fresh else "still" for w in here if w in bent}
    if not now:
        return x
    low = lambda d: bool(d and re.search(r"\b(?:back|bent|bend|hunch|stoop)\w*\b", d) and d not in ("lean back",))      # noqa: E731    a drawing of the same thing would bend them twice
    out = []
    for c in cast:
        if c["who"] in now:
            then = c.get("next")
            c = dict(c, does="stand" if low(c["does"]) else c["does"], next=None if then and low(then.get("does")) else then)
        out.append(c)
    acts = [a for a in x.get("action") or [] if not (a.get("who") in now and a.get("to") == a["who"] and a["do"] in ("rub", "feel", "clutch", "scratch", "pat", "hold"))]      # the hand is on the back already
    return dict(x, cast=out, stoop=now, action=acts)


def swaddled(x, a):
    """Is it a blanket so tight that the arms are in it?"""
    return bool(a.get("what") == "blankets" and SWADDLED.search(f"{x.get('say') or ''} {a.get('ends') or ''} {x.get('shows') or ''} {x.get('deed') or ''}"))


QUIET = re.compile(r"\b(?:crew|crowd|everyone|everybody|room|party|guests?|neighbou?rs|street|office|friends|they(?: all)?)(?: \w+){0,2} (?:goes?|went|gets?|falls?|is|are) (?:quiet|silent|still|dead silent)\b|\b(?:nobody|no one) (?:says|moves|laughs|claps)\b", re.I)
LOUD = re.compile(r"\b(?:cheer\w*|part(?:y|ies)\b(?! (?:clothes|hats?|dress\w*))|clap\w*|applau\w*|scream\w*|yell\w*|dance\w*|roar\w*|chant\w*|laugh\w*|sing\w*|goes? (?:wild|nuts|crazy))\b", re.I)


COLD = re.compile(r"\b(?:shiver\w*|freez\w*|huddl\w*)\b", re.I)
MANY = re.compile(r"\b(?:crowd|crew|guests?|people|everyone|everybody|neighbou?rs|audience|they|all)\b", re.I)


def hush(things, say, was, shows=""):
    """The crowd that goes quiet has its arms down and stands still, and stays so until it's loud again. It went on cheering through "the crew goes quiet" (cartoon 54, shot 28)."""
    told = " ".join(p for p in re.split(r"(?<=[.!?])\s+", str(shows or "")) if MANY.search(p))      # what the story has them do: forty guests who shiver, or close in on him, waved their arms as at a party (cartoon 37, shots 30 to 42)
    loud = LOUD.search(say) or LOUD.search(told)
    was["quiet"] = bool(QUIET.search(say) or was.get("quiet") and not loud or told and not loud)
    cold = was["quiet"] and COLD.search(f"{say} {told}")
    return [{**{k: v for k, v in t.items() if k not in ("quiet", "cold")}, **({"quiet": True, **({"cold": True} if cold else {})} if was["quiet"] and t["kind"] == "crowd" else {})} for t in things]


SMACKS_SELF = re.compile(r"\b(?:slap|smack|whack|hit|punch|bonk)\w*(?: \w+){0,5} (?:own )(?:\w+ )?(?:face|forehead|cheek|head)\b", re.I)
SLAPS_FACE = re.compile(r"\b(?:face|forehead)\b", re.I)


def own_hands(x):
    """What somebody does to themselves and the plan has twice: a slap in their own face is the facepalm (it came out as a salute), and with both hands between the knees nobody feels their head too."""
    acts, cast, here = [], [dict(c) for c in x["cast"]], {c["who"] for c in x["cast"]}
    for a in x.get("action") or []:
        c = next((c for c in cast if c["who"] == a.get("who")), None)
        if c and a.get("to") == a["who"] and a["do"] == "slap" and not a.get("part") and SLAPS_FACE.search(f"{x.get('shows') or ''} {x.get('deed') or ''} {x.get('say') or ''}"):
            acts.append(dict(a, part=a.get("part") or ("forehead" if re.search(r"\bforehead\b", f"{x.get('say') or ''} {x.get('deed') or ''}", re.I) else "face")))
            c["next"] = None if "facepalm" == (c.get("next") or {}).get("does") else c.get("next")
            continue
        if c and a["do"] in ("poke", "touch", "tap") and a.get("to") in here - {a["who"]} and re.search(r"\bpoint(?:s|ing)?\b", x.get("say") or "", re.I) and "point" in (c["does"], (c.get("next") or {}).get("does")):
            continue                                                # he points at them from where he stands, without a finger in their belly
        if c and a.get("what") and a["do"] == "clutch" and c["holds"] == a["what"] and "pee dance" in (c["does"], (c.get("next") or {}).get("does")):
            continue
        if c and a.get("to") == a["who"] and a["do"] in ("feel", "rub", "pat") and "pee dance" in (c["does"], (c.get("next") or {}).get("does")):
            continue
        acts.append(a)
    slapped = next((c for c in cast if "facepalm" in (c["does"], (c.get("next") or {}).get("does")) and not any(a.get("who") == c["who"] for a in acts)), None)
    if slapped and SMACKS_SELF.search(f"{x.get('say') or ''} {x.get('deed') or ''}"):      # the plan has the hand on the forehead, and the words have it land there
        slapped["does"], slapped["next"] = "stand", None
        acts.append({"who": slapped["who"], "do": "slap", "what": None, "to": slapped["who"], "part": "forehead", "with": None, "ends": "", "text": "", "word": ""})
        return dict(x, cast=cast, action=acts)
    return dict(x, cast=cast, action=acts) if acts != (x.get("action") or []) else x


def takes_seat(x, pose, place):
    """Who sits, and the couch is where the plan has them: on it, not on the floor in front of it (cartoon 54, shots 11 and 13). Returns the action for each."""
    out = []
    for c in x["cast"]:
        if c["does"] != "sit" or c["who"] in pose or any(c["who"] == a.get("who") and a["do"] in ("sit", "lie", "get on") or c["who"] == a.get("to") and a["do"] in ("carry", "land on", "push", "drag", "lay") for a in x.get("action") or []):
            continue
        near = [t["kind"] for t in x["things"] if t["kind"] in action.FURNITURE.get(place, {}) and t["kind"] in ("couch", "toilet") and t["spot"] == c["spot"]]
        said = re.search(r"\b(?:on|onto|into|in) (?:the|his|her|your|gus's) (couch|sofa|toilet)\b", str(x.get("shows") or ""), re.I)
        to = near[0] if near else action.SAID_AS.get(said.group(1).lower(), said.group(1).lower()) if said and any(q["does"] == "sit" for q in x["cast"]) else None
        if to in action.FURNITURE.get(place, {}):
            out.append({"who": c["who"], "do": "sit", "what": None, "to": to, "with": None, "ends": "", "text": "", "word": "", "kept": True, "by": None})
    return out


def uses_hands(scenes, say, who):
    """Whether somebody does or holds anything from this shot on: then their arms stay out of the blanket. In cartoon 37 he hugs his box in it."""
    rows = [x for s in scenes for x in s["shots"]]
    at = next((i for i, x in enumerate(rows) if x.get("say") == say), 0)
    return any(a.get("who") == who and not a.get("kept") for x in rows[at:] for a in x.get("action") or []) or any(c["who"] == who and c["holds"] for x in rows[at:] for c in x["cast"])
