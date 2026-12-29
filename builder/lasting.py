"""What happened stays so: the crash, the room, the page and what somebody lies under, all through the story.

In cartoon 53 seven of eight big moments were clear as test pictures and one of twelve in the finished video. The plan had written everything again for every shot: the truck in the wall was parked in
the middle of the room, floated, was gone and came back; Gus was free, then the couch fell on him a second and a third time; the room next door had the same name and other walls; and one page was two,
with the wrong word on it. None of that is for the plan to decide, so it's settled here, before stage.carry() and action.carry() take over. No Claude calls."""
import re

from builder import action

SAME_ROOM = re.compile(r"^(?:bare|empty|messy|dark|small|big|tidy|clean|old|plain|gus's|your|the) ")
CLEARED = re.compile(r"\b(?:tow\w*|drives? (?:off|away|out|home|back)|drove (?:off|away|out|home|back)|back\w* (?:it )?out|revers\w*|haul\w* (?:it )?(?:off|away)|repair\w*|patch\w*|fix\w*|plaster\w*|rebuil\w*|new wall|later|tomorrow|next (?:day|morning|week|month|year))\b", re.I)
LIFTED = re.compile(r"\b(?:free|loose|lift\w*|pull\w* (?:you|him|her) out|get\w* (?:it |the \w+ )?off|got (?:it |the \w+ )?off|crawl\w* out|climb\w* out|stand\w* up|get\w* up|got up|roll\w* (?:it |the \w+ )off|dig\w* (?:you|him|her) out|later|tomorrow|next (?:day|morning|week))\b", re.I)
WALKS = re.compile(r"\b(?:walk|step|stroll|come|came|climb|march|storm|sneak|tiptoe|wander)\w*(?: \w+){0,2} (?:in|inside|through|over|up)\b", re.I)
BY_CAR = re.compile(r"\b(?:cars?|trucks?|vans?|driv\w*|drove|crash\w*|smash\w*|floors? it|ram\w*|plow\w*)\b", re.I)


def _home(place):
    """The plain name of a room: "bare living room" is the living room."""
    return SAME_ROOM.sub("", str(place).replace("_", " ").strip())


def rooms(scenes):
    """The same scenes, with one look for one room. The bare one next to the furnished one is another flat for whoever watches."""
    from builder import stage
    known, first = stage.places(), {}
    for s in scenes:                                                # the furnished one, when the story has it anywhere
        name = _home(s["place"])
        if name not in first or s["place"].replace("_", " ") == name:
            first[name] = s["place"]
    out = []
    for s in scenes:
        to = first[_home(s["place"])]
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


FLIES = re.compile(r"^(?:flying|falling|fallen|floating|landed|dropped) ")


def plain(scenes):
    """The same scenes, where a "flying couch" is the couch. As a thing of its own it hung in the air while the real one stood in the room."""
    def name(k):
        n = FLIES.sub("", k) if isinstance(k, str) else k
        return n if n != k and action.can(n) else k
    return [dict(s, shots=[dict(x, things=[dict(t, kind=name(t["kind"])) for t in x["things"]], gone=[name(k) for k in x.get("gone") or []],
                                **({"action": [dict(a, what=name(a.get("what")), to=name(a.get("to"))) for a in x["action"]]} if x.get("action") else {})) for x in s["shots"]]) for s in scenes]


def settled(scenes):
    return one_page(rooms(plain(scenes)))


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
