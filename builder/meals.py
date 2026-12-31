"""Food that is bitten, and a belly that grows.

In cartoon 69 ("You Said You Weren't Hungry") a slice shrank to nothing in front of his chest, "a polite bite" made a whole cake vanish, "her pizza's hanging out of your mouth" was a plate held at the chin,
the slice stayed in his hand through a hug and three more shots, the pizza that "lies on the table" lay under it, and the belly the whole story is about never got bigger. Everything here goes by the words of
the shot, for any story. No Claude calls."""
import re

from builder import action, perform

ONE = re.compile(r"\b(?:one|a|another|the first|just one) (?:[\w-]+ ){0,2}(?:bite|nibble|taste)\b|\bnibbl\w*|\btastes?\b", re.I)
AT_ONCE = re.compile(r"\bin (?:one|a single) (?:\w+ )?(?:bite|gulp|go)\b", re.I)
ALL = re.compile(r"\b(?:whole|entire|every last|all of (?:it|the))\b|\bdevour\w*|\bgobbl\w*|\bwolf\w* (?:it )?down\b|\binhal\w*|\bfinish\w*|\blast (?:bite|slice|piece|cookie)\b|\bswallow\w*|\buntil (?:it's|it is|nothing)\b", re.I)
HANGS = re.compile(r"\b(?:hang\w*|dangl\w*|stick\w*|poking) (?:\w+ ){0,2}(?:out )?(?:of|from) (?:his|her|your|their) mouth\b|\b(?:between|in) (?:his|her|your) (?:teeth|mouth)\b", re.I)
WORDS = {"pizza slice": r"pizza(?! (?:box|day|guy|place|man|delivery))|slice", "pizza": r"pizza|slice", "toast": r"toast|bread"}
WHO = {"gus": r"\bgus\b|\byou\b|\byour\b"}
BELLY = r"(?:belly|stomach|gut|tummy|waist)"
GROWS = re.compile(rf"\b(?:rounder|fatter|chubbier|plumper|get(?:s|ting)? (?:\w+ )?(?:fat|round|chubby))\b|\b(?:round|bulging|swollen|growing|bloated|fat|big|bigger) (?:\w+ )?{BELLY}\b|\b{BELLY}\b(?: \w+)?(?: \w+)? (?:grow\w*|grew|swell\w*|bulg\w*|sticks? out|rounder|bigger|bloat\w*)\b", re.I)
HUGE = re.compile(rf"\b(?:huge|giant|enormous|massive|gigantic) (?:\w+ )?{BELLY}\b|\b{BELLY}(?:'s| is)? (?:\w+ )?(?:hid|cover|block)\w* (?:your|his|her) (?:\w+ )?(?:sneakers|shoes|feet|toes|knees)\b|"
                  r"\b(?:can't|cannot|can no longer|couldn't) see (?:your|his|her) (?:own )?(?:sneakers|shoes|feet|toes)\b", re.I)
THIN = re.compile(r"\b(?:thin|skinny|slim) again\b|\blos[et]\w* (?:\w+ ){0,3}(?:weight|pounds)\b", re.I)
ON_TABLE = re.compile(r"\bon (?:the|a|his|her|their|your) (?:\w+ )?table\b", re.I)
GIANT = r"\b(?:giant|huge|enormous|massive|gigantic) (?:\w+ )?"
RADIUS = {1: .24, 2: .3, 3: .37}                                    # how far the belly sticks out, in metres of somebody as tall as Gus
LEFT = .4                                                           # so much is left of what somebody eats of for a while; "the whole cake" is gone


def words(x):
    return " ".join(str(x.get(k) or "") for k in ("say", "deed", "touch", "shows", "joke"))


def about(kind, x):
    """The shot has to do with this food."""
    return bool(re.search(rf"\b(?:{WORDS.get(kind, re.escape(kind))})\w*", words(x), re.I) or any(kind in (a.get("what"), a.get("to"), a.get("with")) for a in x.get("action") or []) or
                any(c.get("holds") == kind for c in x["cast"]) or any(t["kind"] == kind for t in x.get("things") or []))


def meant(x, world, place, after=None):
    """The shot, with how much is eaten of what and what sticks in whose mouth. world: what was bitten before keeps its bites, and is gone once the story is somewhere else."""
    for k in [k for k in perform.FOOD if (world.get(k) or {}).get("left", 1) < 1]:
        if world[k]["place"] != place or not about(k, x) and not any(c.get("wears") == k and world[k].get("off") == c["who"] for c in x["cast"]):           # nobody holds the crust through a hug and into the next scene
            world.pop(k)
    stuck = {w["mouth"]: k for k, w in world.items() if k in perform.FOOD and w.get("mouth")}
    here, acts, cast, mouth = {c["who"] for c in x["cast"]}, [dict(a) for a in x.get("action") or []], [dict(c) for c in x["cast"]], {}
    told, own = words(x), f"{x.get('say') or ''} {x.get('deed') or ''}"
    hangs = HANGS.search(f"{own} {x.get('touch') or ''}")
    for a in acts:
        if a.get("do") != "eat" or a.get("what") not in perform.FOOD or a.get("kept") or a.get("who") not in here:
            continue
        has_on = next((c["who"] for c in cast if c.get("wears") == a["what"] and c["who"] != a["who"]), None)
        if has_on and not world.get(a["what"]):                     # the plan says whose head the cake is on: that's the one she eats, not a second one (story 68)
            action._entry(world, a["what"], place, on=has_on, spot="head")
        if hangs and a["what"] in ("pizza", "pizza slice"):
            a.update(what="pizza slice", hangs=True)
        same = next((b for b in (after or {}).get("action") or [] if b.get("do") == "eat" and b.get("what") == a["what"] and b.get("who") == a["who"]), None)
        one = (ONE.search(own) or a.get("ends") == "one bite") and not AT_ONCE.search(own) or a.get("to") in here - {a["who"]}
        left = (world.get(a["what"]) or {}).get("left", 1)
        whole = bool(ALL.search(own) or AT_ONCE.search(own) or (world.get(a["what"]) or {}).get("all"))
        if whole:
            a["all"] = True
        a["leaves"] = round(max(.2, left - .25), 2) if a.get("hangs") or one else max(.2, min(left - .15, .5)) if same else 0 if whole or a["what"] == "cookie" else min(LEFT, round(left * .6, 2))
        a["one"] = bool(one or a.get("hangs"))
    if hangs and not any(a.get("do") == "eat" and not a.get("kept") for a in acts):      # it's there the whole time, whatever else goes on
        for c in cast:
            if c.get("holds") in ("pizza slice", "cookie", "toast", "pizza") and "eat" in (c["does"], (c.get("next") or {}).get("does")):
                mouth[c["who"]] = "pizza slice" if c["holds"] == "pizza" else c["holds"]
                c.update(holds=None, does="stand", next=None)
    for who, k in stuck.items():                                    # it still hangs there while she tells him off
        if who in here and not mouth and not any(k in (a.get("what"), a.get("to")) for a in acts) and not hangs:
            mouth[who] = k
    if acts == (x.get("action") or []) and not mouth:
        return x
    return dict(x, cast=cast, **({"action": acts} if acts else {}), **({"in_mouth": mouth} if mouth else {}))


def grown(scenes):
    """Who has got how round by now: c["round"] = (before, now), 1 to 3. It lasts until the words take it off again."""
    from builder import stage
    if any(a.get("do") == "hide" for s in scenes for x in s["shots"] for a in x.get("action") or []):      # the round belly is a dog up the hoodie
        return scenes
    out, size = [], {}
    for s in scenes:
        real, shots = dict(size) if stage.aside(s) else None, []
        for x in s["shots"]:
            say, deed, was = x.get("say") or "", x.get("deed") or "", dict(size)
            here = [c["who"] for c in x["cast"]]
            if THIN.search(say):
                size.clear()
            who = "gus" if "gus" in here and re.search(WHO["gus"], say, re.I) else None
            if who and (x.get("doer") in (None, who) or GROWS.search(say) or HUGE.search(say)):
                text = f"{say} {deed}"
                if HUGE.search(text):
                    size[who] = 3
                elif GROWS.search(text) and (GROWS.search(say) or not size.get(who)):
                    size[who] = min(3, size.get(who, 0) + 1)
            shots.append(dict(x, cast=[dict(c, round=[was.get(c["who"], 0), size[c["who"]]]) if size.get(c["who"]) else c for c in x["cast"]]) if size else x)
        out.append(dict(s, shots=shots))
        size = size if real is None else real
    return out


def bump(c, seconds):
    """The drawing order for a belly (blender_worker.Person._bump), or None."""
    was, now = c.get("round") or (0, 0)
    if not now:
        return None
    return {"r": RADIUS[now], "full": True, **({"from": RADIUS.get(was, .12), "t": round(min(.9, seconds * .35), 3)} if was != now else {})}


def giant(kind, shot):
    """How big a thing is that the story calls giant."""
    m = re.search(GIANT + rf"(?:{WORDS.get(kind, re.escape(kind))})\b", words(shot), re.I)
    return 1.9 if m and kind in ("pizza", "cookie", "cake", "pizza slice") else 1.0


def tables(made, shot):
    """What "lies on the table" lies on it, not under it."""
    if not ON_TABLE.search(words(shot)):
        return made
    props = made.get("props") or []
    table = next((p for p in props if p["kind"] == "table"), None)
    if table:
        high = action.size("table")[2] * table["size"]
        for i, p in enumerate(q for q in props if q["kind"] in (*perform.FOOD, "pizza boxes", "bottle", "glass", "phone") and q["at"][2] < .1 and abs(q["at"][0] - table["at"][0]) < .8):
            p.update(at=[round(table["at"][0] + (.0, .22, -.22)[i % 3], 3), table["at"][1], round(table["at"][2] + high, 3)], size=min(p["size"], 1.2))
    return made


def roll(S, who):
    """Out of the corner of the mouth, away from the other one, when a round belly or a sign on the chest is right under it."""
    c = S.cast[who]
    if (c.get("bump") or {}).get("r", 0) < .28 and not any(o["kind"] == "notice" and any(e.get("by") == who for e in o["events"]) for o in S.objects.values()):
        return 0
    other = next((w for w in S.cast if w != who), None)
    return 1.15 if other and S.at(other)[0] >= S.at(who)[0] else -1.15


OWN_BELLY = re.compile(rf"\b(?:hold|rub|pat|clutch|stroke|cradl|grab)\w* (?:his|her|your)(?: own)? (?:\w+ )?{BELLY}\b", re.I)
BOTH = re.compile(r"\bboth (?:his |her |your )?hands\b", re.I)


def on_belly(S, shot):
    """Hands on a round belly lie on top of it, where the arms reach: at its front they never got there (cartoon 69, shot 34)."""
    who, deed = shot.get("doer"), shot.get("deed") or ""
    b = (S.cast.get(who) or {}).get("bump") or {}
    if not b.get("full") or not OWN_BELLY.search(deed):
        return
    far, z = b["r"] + .05, .88 - max(0, b["r"] - .24) * .5
    for side, k in (("R", -1), ("L", 1)) if BOTH.search(deed) else (("R", -1),):
        S.beats(who).pop(side, None)
        at = lambda up: action._b(k * .64 * far, -.18 - .56 * far, z + (.5 + up) * far)      # noqa: E731
        rows, t, up = [(.05, None)], .35, 0
        while t < S.n:
            rows.append((round(t, 3), at(.12 * up)))
            t, up = t + .28, 1 - up
        S.hand(who, side, *rows)


def after(S, order, shot):
    """A slice in somebody's mouth while something else goes on."""
    on_belly(S, shot)
    for who, kind in (shot.get("in_mouth") or {}).items():
        if who not in S.cast:
            continue
        o = S.objects.get(kind) or action._add(S, action._entry({}, kind, S.place), {}, S.place)
        o["events"] = [{"t": 0, "do": "worn", "at": "mouth", "by": who, "roll": roll(S, who)}]
        o["left"] = min(o.get("left", 1), .8)
        S.has.pop(who, None)
        if o not in order["objects"]:
            order["objects"].append(o)
