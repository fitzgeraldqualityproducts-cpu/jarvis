"""More actions in which somebody touches a person or a thing: knocking, scrubbing, shaking somebody awake, poking, lifting.

The big ones (action.VERBS) each have their own choreography. These are RECIPES instead: plain numbers that say where the hands go, step by step, and play()
turns them into the same choreography, with a place to stand, hands that really arrive, a reaction, and a camera that sees it. Because a recipe is only
numbers, Jarvis can learn more of them himself (kind "touch" in artist.py), and what a story needs isn't limited to this list.

A recipe:
    about, said ("scrubs"), after ("the toilet is clean"), to: "person" | "thing" | "any", words: how many the shot needs, with: a tool it can't do without, or ""
    steps: [{"secs", "right", "left", "lean", "step", "now"}], what stays as it was is left out
        right / left    {"on": [along, high, off]} = on the one it's done to: along -1 (the side next to them) 0 (the front) 1 (the far side), high 0 (feet) to 1 (top), off = metres in
                        front of it, 0 touches | {"me": [side, forward, up]} = in front of their own body, metres, up from the floor | "free"
        lean            degrees forward        step   metres closer (+) or back (-)
        now             "hit" (it shakes), "shake" (back and forth), "takes" (it's in their hands from here), "drops", "breaks", "tips over", "stumbles", "falls"
    again: [first step, last step]: these go round and round for as long as there's time"""
import math
import re

from builder import perform

HOLDS = ("takes", "drops")
TO_THINGS, TO_PEOPLE = ("hit", "shake", "takes", "drops", "breaks", "tips over"), ("hit", "shake", "stumbles", "falls")
NOW = tuple(dict.fromkeys(TO_THINGS + TO_PEOPLE))
MOST_STEPS = 8
ROUNDS = 6                      # times "again" goes round at most
READY = {"me": [.24, .34, 1.1]}
WIDE = {"brother": .16, "boss": .13, "astronaut": .1, "cop": .04, "worker": .04}      # how much further out than Gus's their front is, in metres (blender_worker's "belly" and "height")


def _on(along, high, off=0.0):
    return {"on": [along, high, off]}


def _me(side, forward, up):
    return {"me": [side, forward, up]}


# what every second story needs; each was drawn and looked at before it came on this list (2026-12-25)
OWN = {
    "knock on": {"about": "knocks on a door, window or thing with the knuckles", "said": "knocks on", "after": "it was knocked on, somebody has to come", "to": "thing", "words": 4, "like": ["knock"],
                 "steps": [{"secs": .35, "right": _on(-.5, .62, .14)}, {"secs": .11, "right": _on(-.5, .62), "now": "hit"}, {"secs": .13, "right": _on(-.5, .62, .14)}], "again": [1, 2]},
    "bang on": {"about": "hammers with both fists on a door or thing", "said": "bangs on", "after": "it shakes from the fists", "to": "thing", "words": 5, "like": ["knock", "swat"],
                "steps": [{"secs": .35, "right": _on(-.2, .72, .2), "left": _on(-.7, .6, .05)}, {"secs": .12, "right": _on(-.2, .62), "left": _on(-.7, .72, .2), "now": "hit"}, {"secs": .12, "right": _on(-.2, .72, .2), "left": _on(-.7, .6), "now": "hit"}], "again": [1, 2]},
    "scrub": {"about": "rubs something clean with both hands", "said": "scrubs", "after": "it's being scrubbed hard", "to": "thing", "words": 5, "like": ["swat", "reach"],
              "steps": [{"secs": .4, "right": _on(-.6, .75), "left": _on(-.3, .62), "lean": 14}, {"secs": .16, "right": _on(.4, .8), "left": _on(.6, .66), "now": "hit"}, {"secs": .16, "right": _on(-.6, .66), "left": _on(-.3, .56)}], "again": [1, 2]},
    "shake": {"about": "grabs a person or thing with both hands and shakes it", "said": "shakes", "after": "it's shaken back and forth", "to": "any", "words": 4, "like": ["hug", "shove"],
              "steps": [{"secs": .4, "right": _on(-.55, .76), "left": _on(-1, .78)}, {"secs": .28, "now": "shake", "lean": 6}, {"secs": .28, "now": "shake", "lean": -4}], "again": [1, 2]},
    "poke": {"about": "pokes somebody or something with one finger", "said": "pokes", "after": "it was poked, and nobody likes that", "to": "any", "words": 4, "like": ["point", "swat"],
             "steps": [{"secs": .35, "right": _on(-.5, .72, .26)}, {"secs": .12, "right": _on(-.5, .72), "now": "hit"}, {"secs": .22, "right": _on(-.5, .72, .24)}], "again": [1, 2]},
    "tap": {"about": "taps somebody on the shoulder, or lightly on a thing", "said": "taps", "after": "it was tapped", "to": "any", "words": 4, "like": ["knock", "swat"],
            "steps": [{"secs": .4, "right": _on(-.8, .76, .14)}, {"secs": .14, "right": _on(-.8, .76)}, {"secs": .16, "right": _on(-.8, .78, .14)}], "again": [1, 2]},
    "pat": {"about": "pats a person, a pet or a thing kindly", "said": "pats", "after": "it was patted", "to": "any", "words": 4, "like": ["hug", "reach"],
            "steps": [{"secs": .4, "right": _on(-.75, .79, .12)}, {"secs": .2, "right": _on(-.75, .77)}, {"secs": .2, "right": _on(-.75, .82, .12)}], "again": [1, 2]},
    "feel": {"about": "lays a flat hand on a person's forehead or a thing and keeps it there, to feel how warm it is", "said": "feels", "after": "the hand lies on it", "to": "any", "words": 4, "like": ["reach"],
             "steps": [{"secs": .4, "right": _on(-.4, .74, .14)}, {"secs": .16, "right": _on(-.4, .74)}, {"secs": .7, "right": _on(-.4, .74)}]},
    "rub": {"about": "rubs a spot on themselves, somebody or something, up and down", "said": "rubs", "after": "it was rubbed", "to": "any", "words": 4, "like": ["reach"],
            "steps": [{"secs": .35, "right": _on(-.4, .74, .1)}, {"secs": .15, "right": _on(-.4, .7)}, {"secs": .15, "right": _on(-.2, .82)}], "again": [1, 2]},
    "wipe": {"about": "wipes something off with one long stroke of the hand, again and again", "said": "wipes", "after": "it's wiped", "to": "any", "words": 4, "like": ["wipe sweat", "reach"],
             "steps": [{"secs": .35, "right": _on(-.9, .76, .04)}, {"secs": .28, "right": _on(.4, .78)}, {"secs": .2, "right": _on(-.3, .76, .16)}, {"secs": .14, "right": _on(-.9, .76)}], "again": [1, 3]},
    "scratch": {"about": "scratches a spot fast with the fingers", "said": "scratches", "after": "it was scratched", "to": "any", "words": 4, "like": ["think"],
                "steps": [{"secs": .35, "right": _on(-.5, .78, .06)}, {"secs": .09, "right": _on(-.5, .75)}, {"secs": .09, "right": _on(-.5, .82)}], "again": [1, 2]},
    "hug": {"about": "puts both arms around somebody and holds them", "said": "hugs", "after": "they're in each other's arms", "to": "person", "words": 4, "like": ["hug"],
            "steps": [{"secs": .4, "right": _on(.1, .66, .16), "left": _on(-1, .74, .16)}, {"secs": .22, "right": _on(.2, .66), "left": _on(-1, .72), "lean": 9}, {"secs": .3, "lean": 13}, {"secs": .3, "lean": 8}], "again": [2, 3], "far": .52},
    "slap": {"about": "a slap across the face", "said": "slaps", "after": "they stumble from the slap", "to": "person", "words": 3, "like": ["swat"],
             "steps": [{"secs": .4, "right": _me(.62, .1, 1.5), "lean": -6}, {"secs": .12, "right": _on(-.75, .9), "lean": 6, "now": "stumbles"}, {"secs": .4, "right": _me(-.2, .45, 1.2)}]},
    "shake hands with": {"about": "two people shake hands", "said": "shakes hands with", "after": "they shook on it", "to": "person", "words": 5, "like": ["reach"],
                         "steps": [{"secs": .4, "right": _on(-.8, .6, .2)}, {"secs": .14, "right": _on(-.8, .66, .2)}, {"secs": .14, "right": _on(-.8, .55, .2)}], "again": [1, 2], "both": True, "far": .86},
    "lean on": {"about": "holds a door, box or thing shut or up with both hands and all their weight", "said": "leans on", "after": "they push against it with all their weight", "to": "thing", "words": 4, "like": ["shove"],
                "steps": [{"secs": .4, "right": _on(-.3, .66), "left": _on(-.8, .6), "lean": 14}, {"secs": .22, "lean": 18, "now": "hit"}, {"secs": .22, "lean": 12}], "again": [1, 2]},
    "lift": {"about": "lifts a thing with both arms, up over the head", "said": "lifts", "after": "they hold it up high", "to": "thing", "words": 5, "like": ["pick up", "raise", "carry"],
             "steps": [{"secs": .5, "right": _on(-.8, .5), "left": _on(.8, .5)}, {"secs": .12, "now": "takes"}, {"secs": .4, "right": _me(.27, .4, 1.1), "left": _me(-.27, .4, 1.1), "lean": -4}, {"secs": .5, "right": _me(.27, .14, 1.98), "left": _me(-.27, .14, 1.98), "lean": -4}]},
    "search": {"about": "digs through a thing (a box, a car, a couch) with both hands, in a hurry", "said": "searches", "after": "it was searched and nothing found", "to": "thing", "words": 5, "like": ["reach", "look around"],
               "steps": [{"secs": .4, "right": _on(-.6, .95), "left": _on(-.1, .95), "lean": 22}, {"secs": .2, "right": _on(-.1, .8), "left": _on(-.6, 1.0, .1), "now": "hit"}, {"secs": .2, "right": _on(-.6, 1.0, .1), "left": _on(-.1, .8)}], "again": [1, 2]},
    "tickle": {"about": "tickles somebody with both hands", "said": "tickles", "after": "they wriggle", "to": "person", "words": 4, "like": ["hug"],
               "steps": [{"secs": .4, "right": _on(-.55, .6), "left": _on(-1, .62)}, {"secs": .12, "right": _on(-.55, .66), "left": _on(-1, .56), "now": "shake"}, {"secs": .12, "right": _on(-.55, .56), "left": _on(-1, .66), "now": "shake"}], "again": [1, 2]},
}


def every():
    """{name: recipe}: the ones above and the ones Jarvis learned."""
    from builder import stage
    return {**stage.learned("touch"), **OWN}


def get(do):
    return OWN.get(do) or (every().get(do) if do else None)


def verb(do):
    """What an action needs, how it's said and the gestures that mean the same, as in action.VERBS. None when nobody knows it."""
    from builder import action
    if do in action.VERBS:
        return action.VERBS[do]
    r = get(do)
    return ("to", r["said"], tuple(r.get("like") or ())) if r else None


def fits(do, to_person):
    """Can it be done to a person, or to a thing?"""
    r = get(do)
    return not r or r["to"] == "any" or (r["to"] == "person") == bool(to_person)


def too_big(do, size):
    """A thing that would hide them when they lift it."""
    return any(s.get("now") == "takes" for s in get(do)["steps"]) and _hides(size)


def _hides(size):
    return size[2] > .6 or size[0] > .75


def offered():
    """every(), without what a second look found bad or Connor took off the list."""
    from builder import artist
    return {**artist.ready("touch"), **OWN}


def touchable():
    """The things a move can be tried on."""
    from builder import action, stage
    return [k for k in (*action.WALLED, *stage.OBJECTS, *stage.learned("thing")) if k not in action.SAID_AS]


def menu():
    """The list for the planner."""
    return "; ".join(f"{k} ({r['about']}; to: {'person or thing' if r['to'] == 'any' else r['to']}{', with: ' + r['with'] if r.get('with') else ''})" for k, r in offered().items())


# ------------------------------------------------------------------------------------------ recipes from Claude: only what can be done
def _n(v, lo, hi, default=0.0):
    try:
        v = float(v)
        return round(min(hi, max(lo, v)), 3) if math.isfinite(v) else default
    except (TypeError, ValueError):
        return default


def _place(v):
    """Where a hand goes, cleaned up, or None."""
    if v == "free":
        return v
    if isinstance(v, dict):
        for k, box in (("on", ((-1, 1), (0, 1.05), (0, .8))), ("me", ((-.7, .7), (-.3, .6), (.3, 2.05)))):
            q = v.get(k)
            if isinstance(q, (list, tuple)) and len(q) in (2, 3):
                q = [*q, 0][:3]
                return {k: [_n(x, *r) for x, r in zip(q, box)]}
    return None


def clean(x, about):
    """(recipe, notes) or (None, why), like artist.clean()."""
    x = x if isinstance(x, dict) else {}
    to = x.get("to") if x.get("to") in ("person", "thing", "any") else "any"
    steps, notes = [], []
    for s in (x.get("steps") or [])[:MOST_STEPS] if isinstance(x.get("steps"), list) else []:
        if not isinstance(s, dict):
            continue
        q = {"secs": _n(s.get("secs"), .08, 1.5, .3)}
        for side in ("right", "left"):
            at = _place(s.get(side))
            if at:
                q[side] = at
        if s.get("lean") is not None:
            q["lean"] = _n(s["lean"], -25, 50)
        if s.get("step"):
            q["step"] = _n(s["step"], -.8, .5)
        if s.get("now") in NOW:
            if to != "any" and s["now"] not in (TO_PEOPLE if to == "person" else TO_THINGS):
                notes.append(f"\"{s['now']}\" isn't possible with a {to}")
            else:
                q["now"] = s["now"]
        steps.append(q)
    touches = [s for s in steps for side in ("right", "left") if isinstance(s.get(side), dict) and s[side].get("on") and s[side]["on"][2] <= .02]
    if len(steps) < 2:
        return None, ["it needs at least two steps"]
    if not touches:
        return None, ["no hand ever touches it: at least one step needs \"on\" with 0 metres off"]
    again = x.get("again")
    ok = isinstance(again, (list, tuple)) and len(again) == 2 and all(isinstance(v, int) for v in again) and 0 <= again[0] <= again[1] < len(steps) and not any(s.get("now") in HOLDS for s in steps[again[0]:again[1] + 1])
    said = " ".join(str(x.get("said") or "").split())[:30]
    from builder import action
    on, tool, things = action._name(x.get("try"))[:24], action._name(x.get("with"))[:24], touchable()
    usual = "parcel" if any(s.get("now") == "takes" for s in steps) else "printer"
    if to != "person" and (on not in things or usual == "parcel" and _hides(action.size(on))):
        notes += [f"it can't be tried on \"{on}\" ({'too big to lift' if on in things else 'there is none'}), so it was a {usual}"] if on else []
        on = usual
    if tool and tool not in things:
        notes.append(f"there's no \"{tool}\" to hold, so the hand was empty")
    return {"about": about, "said": said or str(x.get("name") or "touches"), "after": " ".join(str(x.get("after") or "").split())[:80], "to": to, "words": int(_n(x.get("words"), 3, 9, 5)),
            "with": tool, **({"try": on} if to != "person" else {}), "steps": steps, **({"again": list(again)} if ok else {})}, notes


# ------------------------------------------------------------------------------------------ the choreography
def _rounds(r, secs):
    """The steps as they're played in `secs` seconds: "again" as often as there's time for, then all of it squeezed or not. [(seconds, step)]"""
    steps, again = r["steps"], r.get("again")
    out = [dict(s) for s in steps]
    if again:
        a, b = again
        loop, rest = steps[a:b + 1], sum(s["secs"] for s in steps) - sum(s["secs"] for s in steps[a:b + 1])
        n = max(1, min(ROUNDS, int((secs - rest) / max(.1, sum(s["secs"] for s in loop)))))
        out = [dict(s) for s in (*steps[:a], *(loop * n), *steps[b + 1:])]
    k = min(1.0, secs / max(.1, sum(s["secs"] for s in out)))
    return [(s["secs"] * k, s) for s in out]


HEADS = ("head", "forehead", "face", "cheek", "mouth", "ear", "neck")


def _target(S, to, place, k, far, part=None, reference=.74, belly=True):
    """(a function from "on" to a hand key, where they stand, the middle of it, its half width)."""
    from builder import action
    if to in S.cast:
        x, y = S.at(to)
        h, down = 1.7 * S.h(to), 0
        seat = (S.cast[to].get("beats") or {}).get("seat")
        if seat and seat["kind"] in ("sit", "tub"):                 # they sit: lower, and one has to bend over the rim
            x, y, down = *seat["at"][:2], seat["at"][2] - .6
            k = 1
        elif not seat:                                              # on the floor: a pat on the chest landed on top of the head (cartoon 33, shot 29)
            down = {"sit": -.46, "kneel": -.25}.get(S.cast[to]["does"], 0)

        def on(along, high, off):
            a = math.radians(90 * along)                            # 0 = the middle of the front, -90 = the side next to whoever does it
            if part:                                                # "his forehead": there, and around it as the recipe moves
                a, high = math.radians(90 * max(-1, min(1, perform.PARTS[part][2] + (along + .4) * .4))), perform.PARTS[part][1] + (high - reference) * .5
            r = .235 if high < .82 else .2
            if belly and S.cast[to].get("bump") and part in (None, "belly"):      # the belly is in the way, and it's what they mean
                a, high, r = 0, .58, .22 + S.cast[to]["bump"]["r"]
            return {"p": to, "at": [round(-k * math.sin(a) * (r + off), 3), round(-math.cos(a) * (r + off), 3), round(min(1.0, high) * h + down, 3)]}
        if seat and seat["kind"] in ("sit", "tub") and down:
            return on, (x + k * (.52 if seat["kind"] == "tub" else .76), y - (.72 if seat["kind"] == "tub" else .24)), (x, y, .8 * h + down), .2
        return on, (x + k * (far + (.2 if belly and S.cast[to].get("bump") and part in (None, "belly") else 0)), y - .02), (x, y, .8 * h), .2
    (x, y, _), half = action._surface(S, to, .5, place)
    base = 0 if to in action.WALLED else S.objects[to]["at"][2] if to in S.objects else action.FURNITURE.get(place, {}).get(to, (0, 0, 0))[2]
    high = action.size(to)[2] * (S.objects[to]["size"] if to in S.objects else 1)
    z = lambda v: base + v * high if to not in action.WALLED else .1 + v * 1.8      # noqa: E731
    flat = to in action.WALLED or half > .5                        # a front to stand beside, not a thing with a side to touch
    edge = max(0, min(half, 1.1) - .35) if flat and to not in action.WALLED and base + high >= .98 else 0      # at the near end of a wide machine: in the middle of it their head was all one saw (cartoon 46, shot 9)

    def on(along, up, off):
        side = x + k * (edge + .12 - .16 * along) if flat else x + k * half * max(-1, min(1, -2 * along))      # beside their body, so the hands are seen
        back = 0 if flat or abs(along) < .5 else action.size(to)[1] / 2
        top = min(1.65, z(up))
        return {"w": [round(side + (k * off if not flat and along < -.5 else 0), 3), round(y - (off if flat or along >= -.5 else 0) - .01 + back, 3), round(top + (off if up > .9 and not flat else 0), 3)]}
    low = not flat and base + high < .9                             # bent over something low they would hide it: a step back, and beside it instead of over it
    stand = (x + k * (edge + .62), y - .3) if flat else (x + k * (half + (.42 if not low else .6)), y + (-.1 if not low else .16))
    return on, stand, (x, y, min(1.4, z(.6))), half


def _tucked(S, who):
    """What they hold goes under the left arm: with a pillow in both hands a finger to the ear put the pillow in her face (cartoon 45, shot 26)."""
    from builder import action
    kind, own = S.has.get(who), S.cast[who].get("holds") or {}
    if own and not S.cast[who].get("phone"):                        # drawn in the hand: in the other one
        S.cast[who]["holds"] = {k: "L" for k in own}
    if kind == "paper" and kind in S.objects:                       # a sheet hangs from the other hand, at the side
        S.objects[kind]["events"] = [e for e in S.objects[kind]["events"] if e.get("by") != who]
        S.event(kind, 0, "held", by=who, hand="L", mode="up", yaw=0, off_by=[0, -.05, -.3])
        S.beats(who).pop("R", None), S.beats(who).pop("L", None)
        S.hand(who, "L", (0, action._b(.36, -.16, .8)), (S.n, action._b(.36, -.16, .8)))
        return
    if kind in S.objects and action._grip(S, who, kind, "R")[0] != "both" and action.size(kind)[2] < .6 and S.objects[kind]["events"] and all(e["do"] == "held" and e.get("by") == who and e["t"] == 0 for e in S.objects[kind]["events"]):
        S.objects[kind]["events"] = []                              # a hammer changes hands too: he beat his chest with it in front of his face (cartoon 56, shot 34)
        S.event(kind, 0, "held", by=who, hand="L", **action._grip(S, who, kind, "L")[1])
        S.beats(who).pop("R", None), S.beats(who).pop("L", None)
        S.hand(who, "L", (0, action._b(.38, -.2, .85)), (S.n, action._b(.38, -.2, .85)))
        return
    if kind not in S.objects or action._grip(S, who, kind, "R")[0] != "both" or action.size(kind)[2] * S.objects[kind]["size"] > .8:
        return
    mid = action.size(kind)[3] * S.objects[kind]["size"]
    S.objects[kind]["events"] = [e for e in S.objects[kind]["events"] if e.get("by") != who]
    if action.size(kind)[2] > .5:                                   # too big for under the arm: it hangs from the left hand at the side, like a suitcase (cartoon 71, shot 29: it went up in front of his face with the hand that scratched)
        high = action.size(kind)[2] * S.objects[kind]["size"]
        S.event(kind, 0, "held", by=who, hand="L", mode="up", yaw=1.5708, off_by=[0, 0, -high - .02])
        for s in ("R", "L"):
            S.beats(who).pop(s, None)
        S.hand(who, "L", (0, action._b(.4, -.06, .8)), (S.n, action._b(.4, -.06, .8)))
        return
    S.event(kind, 0, "held", by=who, hand="L", mode="up", off_by=[.02, .02, -mid])
    for s in ("R", "L"):
        S.beats(who).pop(s, None)
    S.hand(who, "L", (0, action._b(.34, -.2, .95)), (S.n, action._b(.34, -.2, .95)))


def _on_myself(S, a, r, t, end):
    """A recipe done to one's own body: the hand goes to that spot of it, wherever they stand or sit."""
    who = a["who"]
    if a["do"] == "slap":
        return perform.slap_self(S, a, t, end)
    if a.get("part") in (None, "belly", "chest", "hip", "knee") and POCKET.search(" ".join(str(S.shot.get(q) or "") for q in ("say", "deed", "touch"))):
        return in_pocket(S, a, t, end)
    _tucked(S, who)
    on, hands = perform.on_self(S, a, r), {"R": [(t, None)], "L": [(t, None)]}
    if not S.beats(who).get("root") and not S.beats(who).get("seat"):
        perform.still(S, who, min(end, t + .2))
    spots = 1
    for secs, s in _rounds(r, end - t):
        t += secs
        for side, name in (("R", "right"), ("L", "left")):
            v = s.get(name)
            if not isinstance(v, dict):
                if hands[side][-1][1] is not None or v == "free":
                    hands[side].append((t, None if v == "free" else hands[side][-1][1]))
                continue
            q = {"b": on(*v["on"])["b"] if "on" in v else [-v["me"][0], -v["me"][1], v["me"][2]]}
            if name == "left" and "on" in v:                        # the other hand beside it
                q["b"][0] = round(q["b"][0] + .16, 3)
            hands[side].append((t, dict(q, swing=1) if secs < .2 else q))
            if "on" in v and v["on"][2] <= .02 and spots:
                spots = 0
                S.contacts.append({"t": round(t, 3), "who": who, "with": side, "what": "own " + (a.get("part") or "body"), "body": q["b"]})
    for side, rows in hands.items():
        if any(q for _, q in rows) and not (side == "L" and S.beats(who).get("L")):
            S.hand(who, side, *rows)
    x, y = S.at(who)
    S.see += [(x - .36, y, 1.72 * S.h(who)), (x + .36, y, .78 if a.get("part") not in ("knee",) else .2)]


IN_HAND = ("poke", "tap", "pat", "slap", "wipe", "rub", "scratch", "feel", "scrub")


def _in_hand(S, a, r, t, end):
    """Done to what they hold themselves: the left hand holds it up, the right one does it there. He bent down to the floor to poke the bill in his own hand (cartoon 47, shot 14)."""
    from builder import action
    who, kind = a["who"], a["to"]
    o = S.objects[kind]
    took = next((e["t"] for e in o["events"] if e.get("by") == who and e["t"] > .05), None)      # they were only just given it: this comes after that. "Give me that paper, I'll sign it": the giver kept it (cartoon 54, shot 33)
    if took is None:
        o["events"] = [e for e in o["events"] if e.get("by") != who]
    b = S.beats(who)
    if took is None:
        b.pop("R", None), b.pop("L", None)
    t = max(t, took + .2) if took else t
    both, extra, _ = action._grip(S, who, kind, "L")
    high, mid = (v * o["size"] for v in action.size(kind)[2:])
    big = both == "both"
    S.event(kind, t if took else 0, "held", by=who, hand="L", **({**extra, "mode": "up", "off_by": [-.1, -.04, -mid]} if big else extra))
    hold = action._b(.16, -.42, .98) if big else action._b(.1, -.42, 1.02)
    S.hand(who, "L", *([(t + .1, hold)] if took else [(0, hold)]), (S.n, hold))
    if not b.get("root") and not b.get("seat"):
        perform.still(S, who, min(end, t + .2))
    up = .1 if kind in ("paper", "notice") or not big and high > .3 else 0      # a sheet reaches up from the hand
    rows, told = [(t, None)], False
    for secs, s in _rounds(r, end - t):
        t += secs
        v = s.get("right")
        if not isinstance(v, dict) or "on" not in v:
            continue
        off = v["on"][2]
        q = action._b(-.04 + v["on"][0] * .06, -.52 - off * .7, 1.04 + up + off * .3)
        rows.append((t, dict(q, swing=1) if secs < .2 else q))
        if off <= .02 and not told:
            told = True
            S.contacts.append({"t": round(t, 3), "who": who, "with": "R", "what": kind, "at": None, "own": True})
        if s.get("now") == "hit":
            S.event(kind, t, "hit", way=1)
    S.hand(who, "R", *rows)
    x, y = S.at(who)
    S.look(who, (0, [x, y - .5, 1.05]), (max(.1, end - .3), "camera"))
    S.see += [(x - .4, y, 1.72 * S.h(who)), (x + .4, y - .4, .8)]


def hug_leg(S, a, t, end):
    """On their knees beside somebody, both arms round that leg, the face turned up to them. Bent over from standing, the face was buried in the other's belly (cartoon 64, shots 41 and 42)."""
    from builder import action
    who, to = a["who"], a["to"]
    c, x, y = S.cast[who], *S.at(to)
    k = action._side(S, who, x)
    c.pop("beats", None), c.pop("next", None)
    stand = (round(x + k * .6, 3), round(y - .02, 3))
    c.update(does="kneel", at=list(stand), turn=action._yaw(stand, (x, y), 16))      # nearly facing us: it is their upturned face that tells it
    if "beats" not in S.cast[to]:
        S.cast[to]["turn"] = k * 14
    high, at = .5 * S.h(to), min(end - .2, t + .45)
    for s, dy in (("R", -.17), ("L", .15)):
        hold = {"p": to, "at": [round(k * .14, 3), dy, round(high + (.06 if s == "R" else -.05), 3)]}
        S.hand(who, s, (t, None), (at, hold), (S.n, hold))
    S.beats(who)["lean"] = [[round(t, 3), 0], [round(at, 3), .08], [S.n, .08]]
    S.touch(at, who, "both", to, on=to)
    S.look(who, (0, "camera"), (at + .5, [x, y - .6, 1.75 * S.h(to)]))      # up at them, with the face still to us
    S.look(to, (0, "camera"), (at, [x + k * .46, y - .2, .9]))
    S.see += [(x - k * .35, y, 1.72 * S.h(to)), (x + k * .85, y, .9), (x, y, .05), (x + k * .6, y, .05)]
    S.faces += [(x + k * .46, y - .3, .95)] if hasattr(S, "faces") else []


ON_THE_CAR = re.compile(r"\b(?:on (?:top of )?(?:the|his|her|your|a) (?:\w+ )?(?:roof|hood|bonnet)|on top of (?:the|his|her|your|a) (?:\w+ )?(?:car|truck))\b", re.I)
DRIVES_OFF = re.compile(r"\b(?:driv(?:es?|ing)|drove|pulls?|speeds?|sped|rolls?|races?|peels?|takes?|zooms?) (?:\w+ ){0,2}?(?:off|away)\b|\b(?:car|truck) (?:is )?(?:leaves|leaving|gone)\b", re.I)


def in_car(S, a, t, end):
    """Sits in a car: at the wheel, head and shoulders out of the open roof, both hands in front, and off it goes when the words say so (birthday cartoon, shot 25: he stood on the roof with his legs through it). False when the words put them on its roof."""
    from builder import action
    who, to = a["who"], a["to"]
    told = " ".join(str(S.shot.get(k) or "") for k in ("say", "deed", "shows", "touch"))
    if to not in S.objects or ON_THE_CAR.search(told):
        return False
    o = S.objects[to]
    x, y, _ = o["at"]
    size = o.get("size", 1)
    long, _, high, _ = (v * size for v in action.size(to))
    seat = (.05 if to != "truck" else -1.2) * size                  # where its cab is, from its middle
    c = S.cast[who]
    for k in ("shift", "reel", "lift", "late", "down", "on"):
        c.pop(k, None)
    c["does"], c["z"] = "stand", round(high - 1.17 * S.h(who), 3)   # the roof at the chest
    b = S.beats(who)
    b.pop("seat", None)
    off = DRIVES_OFF.search(told)
    go = round(max(.3, min(S.n - .8, (a.get("at") if a.get("at") is not None else t + (end - t) * .45))), 3) if off else None
    rows = [[0, x + seat, y - .02, -60]]
    rolls = o.pop("drives", None) if off else o.get("drives")      # it rolls in: with them in it
    if rolls and not off:
        rows = [[0, x + seat + rolls, y - .02, -60], [min(S.n, .8), x + seat, y - .02, -60]]
    if off:
        far = x - 3.2
        path = [[0, x, y, 0, 0], [go, x, y, 0, 0], [round(go + .35, 3), x - .5, y, 0, 0], [round(S.n + .2, 3), far, y, 0, 0]]
        o["events"] = [e for e in o.get("events") or [] if e.get("do") != "drive"]
        S.event(to, 0, "drive", yaw=0, path=path)
        rows += [[r[0], r[1] + seat, y - .02, -60] for r in path[1:]]
        for w, q in S.cast.items():                                 # whoever stands in its way watches from the pavement behind it
            if w != who and w not in S.rides and "root" not in (q.get("beats") or {}) and q["at"][1] < y + .7 and far - .6 < q["at"][0] < x + long / 2:
                q["at"] = [q["at"][0], round(y + .85, 3)]
                S.see += [(*q["at"], 1.7 * S.h(w)), (*q["at"], .1)]
        S.placed = True
    b["root"] = [[round(v, 3) for v in r] for r in rows]
    for s, k in (("R", -1), ("L", 1)):                              # on the wheel
        S.hand(who, s, (0, action._b(k * .16, -.34, 1.16)))
    S.look(who, (0, "camera"), *([(go, [x - 3, y - 1, 1.2])] if off else []))
    S.contacts.append({"t": round(min(S.n - .05, .3), 3), "who": who, "with": "seat", "what": to, "at": None, "own": True})
    S.see += [(x - long / 2, y, .2), (x + long / 2, y, .2), (x + seat, y, high + .45 * S.h(who))]
    return True


POCKET = re.compile(r"\bpockets?\b", re.I)
BUZZES = re.compile(r"\bbuzz|\bvibrat|\brings?\b|\bringing\b|\bding\b|\bgoes off\b|\bbeep", re.I)


def in_pocket(S, a, t, end):
    """A hand into their own pocket, the one on the front of the belly: it goes down into it and stays. It hung in the air in front of them (cartoon 73,
    shot 38). When what's in there buzzes or rings, one sees it: yellow sparks jump off the pocket to both sides and they look down at it (shot 39)."""
    who = a["who"]
    c, h = S.cast[who], S.h(who)
    _tucked(S, who)
    if not S.beats(who).get("root") and not S.beats(who).get("seat"):
        perform.still(S, who, min(end, t + .2))
    out = c["bump"]["r"] if c.get("bump") else 0
    above, inside = {"b": [-.1, -.42 - out, 1.02]}, {"b": [-.05, -.27 - out, .8]}
    took = max(.3, min(.7, (end - t) * .4))
    S.hand(who, "R", (t, None), (round(t + took * .55, 3), above), (round(t + took, 3), inside), (S.n, inside))
    S.contacts.append({"t": round(t + took, 3), "who": who, "with": "R", "what": "own pocket", "body": inside["b"]})
    x, y = S.at(who)
    if BUZZES.search(" ".join(str(S.shot.get(q) or "") for q in ("say", "deed", "touch", "shows"))):
        at, first = [round(x - .04, 3), round(y - .36 - out, 3), round(.84 * h, 3)], round(min(t + took + .1, S.n - .6), 3)
        S.wet = getattr(S, "wet", []) + [{"kind": "splash", "at": at, "to": [round(at[0] + way * .42, 3), round(at[1] - .12, 3), round(at[2] + up, 3)], "start": round(first + .22 * i, 3), "last": .3, "n": 7, "color": "#ffd21f"}
                                         for i, (way, up) in enumerate(((-1, .2), (1, .16), (-1, .02), (1, .24), (-1, .14), (1, .04), (-1, .22), (1, .12))) if first + .22 * i < S.n - .2]
        S.look(who, (0, "camera"), (first, at), (round(min(S.n - .1, first + .9), 3), "camera"))
        S.beats(who)["lean"] = [[0, 0], [first, 0], [round(first + .12, 3), -.12], [round(first + .3, 3), .1], [S.n, .1]]
    S.see += [(x - .4, y, 1.72 * h), (x + .4, y, .7 * h)]


LIMP = re.compile(r"\bcollaps\w*|\bgoes limp\b|\bout cold\b|\bpass(?:es|ed) out\b|\bfaints?\b|\bfalls? asleep\b|\bknocked out\b", re.I)


def limp(S, c, k, hit, h, down):
    """For perform.fall_onto(): who collapses onto it out cold tips over from where they stand and lies there with the eyes shut and the mouth open.
    It was a leap and a dive with a scream, the eyes wide open (cartoon 74, shot 22)."""
    if not LIMP.search(" ".join(str(S.shot.get(q) or "") for q in ("say", "deed", "shows"))):
        return
    c["then"] = ["yawning", round(max(0, hit - .05), 2)]                # that face: eyes shut, mouth open
    c["mood"] = "dead inside"
    c["limp"] = True                                                    # and the arms hang: they were thrown up like for a dive
    c["late"] = round(max(0, hit - .3), 3)
    c["shift"] = [[0, k * 1.1, -.1, 0], [round(max(.02, hit - .45), 3), k * 1.0, -.1, 0], [round(hit - .15, 3), k * .4, 0, h + .05], [round(hit, 3), 0, 0, h], [round(hit + .12, 3), 0, 0, down], [round(S.n + .1, 3), 0, 0, down]]
    S.shake = False


AIR = re.compile(r"\b(?:through|in|into|at) the air\b", re.I)


def through_the_air(S, a, t, end):
    """For action.push(): palms that push "down through the air" at something far off touch nothing. They stay where they are, sitting or standing,
    and both palms press down in front of them again and again. He walked over and leaned on the window (cartoon 74, shot 36). True when it drew it."""
    who, to = a["who"], a["to"]
    if to in S.cast or S.has.get(who) or not AIR.search(" ".join(str(S.shot.get(q) or "") for q in ("deed", "shows"))):
        return False
    rows, n = {"R": [(t, None)], "L": [(t, None)]}, max(2, min(5, int((end - t) / .5)))
    beat = (end - t) / n
    for i in range(n):
        for side, x in (("R", -.24), ("L", .24)):
            rows[side] += [(round(t + beat * (i + .35), 3), {"b": [x, -.44, 1.22], "swing": 1}), (round(t + beat * (i + .8), 3), {"b": [x, -.5, .86], "swing": 1})]
    for side, keys in rows.items():
        S.hand(who, side, *keys, (S.n, keys[-1][1]))
    x, y = S.at(who)
    S.beats(who)["lean"] = [[0, 0], *[[round(t + beat * (i + q), 3), v] for i in range(n) for q, v in ((.35, -.05), (.8, .16))], [S.n, .16]]
    S.look(who, (0, "camera"))
    S.see += [(x - .5, y, 1.7 * S.h(who)), (x + .5, y, .5)]
    return True


def wind(S, who, t0, secs):
    """Their own hands wind it around them, hand over hand from the hips up to the head, while they turn: it built up by itself with the arms hanging (cartoon 73, shot 18)."""
    if S.has.get(who) or secs < .5:
        return
    n = max(4, min(8, int(secs / .2)))
    rows = {"R": [(max(0, t0 - .12), None)], "L": [(max(0, t0 - .12), None)]}
    for i in range(n + 1):
        z, t = .62 + .78 * i / n, round(t0 + secs * i / n, 3)
        front, side = i % 2 == 0, "R" if i % 2 == 0 else "L"
        rows["R"].append((t, {"b": [-.1 if front else -.36, -.36 if front else -.16, round(z, 3)], "swing": 1}))
        rows["L"].append((t, {"b": [.36 if front else .1, -.16 if front else -.36, round(z + .06, 3)], "swing": 1}))
    for side, keys in rows.items():
        S.hand(who, side, *keys, (round(min(S.n, t0 + secs + .35), 3), None))


def flush(S, a, t, end, place):
    """Flushes a toilet: stands beside it, turned to us, a hand on top of the tank that presses down, and the water jumps in the bowl (birthday cartoon, shot 3: she crouched in front of it with her back to us, and nothing moved)."""
    from builder import action
    who, to = a["who"], a["to"]
    base = S.objects[to]["at"] if to in S.objects else action.FURNITURE.get(place, {}).get(to)
    if not base or S.has.get(who):
        return False
    x, y, z = base
    k = -1 if S.at(who)[0] < x else 1
    if x + k * .7 > 2.3:                                             # no room between it and the wall
        k = -1
    tank, bowl = (x + k * .1, y + .22, z + .87), (x, y - .12, z + .46)
    stand = (x + k * .62, y + .02)
    plan = action.fit([("go", .5, .1, True), ("reach", .35, .25, False), ("press", .4, .3, False), ("after", .4, .2, True)], end - t, action._word(S, a, t, end))
    action._path(S, who, stand, -k * 38, t, t + plan["reach"][0] + .05, .7)
    s, at = ("R" if k > 0 else "L"), t + plan["reach"][1]
    up, down = action._w(*tank), action._w(tank[0], tank[1], tank[2] - .06)
    S.hand(who, s, (t + plan["reach"][0], None), (at - .12, action._w(tank[0], tank[1], tank[2] + .14)), (at, down), (at + .25, down), (at + .4, up), (min(S.n, at + .9), None))
    S.touch(at, who, s, to, at=tank)
    if to in S.objects:
        S.event(to, at, "hit", way=0)
    S.wet = getattr(S, "wet", [])
    for i in range(3):                                              # the water
        S.wet.append({"kind": "splash", "at": [round(v, 3) for v in bowl], "to": [round(bowl[0], 3), round(bowl[1] - .02, 3), round(bowl[2], 3)], "start": round(at + .05 + .3 * i, 3), "last": .3, "n": 14, "color": "#6ec6f0"})
    S.look(who, (t, list(tank)), (at + .3, list(bowl)), (end, "camera"))
    S.see += [tank, bowl, (x - .3, y, z + .1), (x + .3, y, z + .1), (*stand, 1.72 * S.h(who)), (*stand, .1)]
    return True


LEGS = ("knee", "leg", "ankle", "foot", "shin", "thigh")


def play(S, a, t, end, place):
    """One of these actions, from t to end."""
    from builder import acted
    if a["do"] in ("knock on", "bang on") and acted.knocks_on_top(S, a, t, end):
        return
    had = {id(e) for e in (S.objects.get(a.get("to")) or {}).get("events") or []}
    _play(S, a, t, end, place)
    if a["do"] in ("knock on", "bang on") and a.get("to") in S.objects:      # little marks where the knuckles land: on a bare wall it was a hand waving in the air (cartoon 83, shot 10)
        b = S.beats(a["who"])
        for e in [e for e in S.objects[a["to"]]["events"] if e["do"] == "hit" and id(e) not in had]:
            at = min((r for s in ("R", "L") for r in b.get(s) or [] if isinstance(r[1], dict) and "w" in r[1]), key=lambda r: abs(r[0] - e["t"]), default=None)
            if at:
                x, y, z = at[1]["w"]
                S.wet = getattr(S, "wet", []) + [{"kind": "splash", "at": [x, round(y - .05, 3), z], "to": [round(x + u, 3), round(y - .12, 3), round(z + v, 3)], "start": round(e["t"], 3), "last": .22, "n": 6, "up": .05, "color": "#ffd21f"} for u, v in ((.3, .2), (-.25, .3), (.05, -.3))]


def _play(S, a, t, end, place):
    """The movement itself."""
    from builder import action
    r, who, to = get(a["do"]), a["who"], a["to"]
    if to == who:
        return _on_myself(S, a, r, t, end)
    if a["do"] == "hug" and to in S.cast and a.get("part") in LEGS and not (S.cast[to].get("beats") or {}).get("seat") and not S.has.get(who):
        return hug_leg(S, a, t, end)
    person = to in S.cast
    if a["do"] == "shake" and to in S.objects and action.rattles(to):
        return action.rattle(S, a, t, end, place)
    if a["do"] in IN_HAND and to in S.objects and S.has.get(who) == to and to not in action.WALLED:
        return _in_hand(S, a, r, t, end)
    from builder import acted
    if to in S.objects and acted.handles_big(S, a, t, end):
        return
    holder = next((w for w, k in S.has.items() if k == to and w != who and w in S.cast), None) if to in S.objects else None
    if holder:                                                      # it's in somebody's hands: there, not on the floor where it once lay (cartoon 48, shots 5, 10 and 33)
        hx, hy = S.at(holder)
        S.objects[to]["at"] = [round(hx + (.3 if S.at(who)[0] > hx else -.3), 3), round(hy - .3, 3), round(1.0 * S.h(holder) - action.size(to)[2] * .5, 3)]
        S.see.append((hx, hy, 1.7 * S.h(holder)))
    x = S.at(to)[0] if person else action._surface(S, to, None, place)[0][0]
    tool = a.get("with") if a.get("with") != to else None
    if tool:
        _, t = action._ready(S, who, tool, t, end, place, x)
    if person and not tool:
        _tucked(S, who)                                             # the finger that points isn't behind the letter in the same hand (cartoon 47, shot 47)
    k = action._side(S, who, x)
    clap = person and a["do"] in ("pat", "tap") and a.get("part") in (None, "arm", "back", "shoulder") and re.search(r"\bshoulders?\b", " ".join(str(S.shot.get(q) or "") for q in ("deed", "touch", "say")), re.I)      # "claps his hand on Gus's shoulder", ordered as a pat on the arm: low, and with his back to us (cartoon 72, shot 8)
    where = ("shoulder" if clap else a.get("part")) or ("shoulder" if person and a["do"] in ("pat", "tap") and not S.cast[to].get("bump") and not (S.cast[to].get("beats") or {}).get("seat") else None)      # a pat landed on the mouth of whoever is smaller (cartoon 37, shot 35)
    wide = WIDE.get(to, 0) * S.cast[to].get("scale", 1) if person and r.get("both") else 0
    on, stand, middle, half = _target(S, to, place, k, (r.get("far") or (.72 if where == "shoulder" else .8 if where == "belly" else .66)) + wide, where, next((s["right"]["on"][1] for s in r["steps"] if "on" in (s.get("right") if isinstance(s.get("right"), dict) else {}) and s["right"]["on"][2] <= .02), .74), belly=not r.get("both"))      # two hands that meet do so between them: with a big belly there his hand lay on it and no hand came (tryout sheet, 2026-12-30)
    if wide:                                                        # in front of a big belly, not on it
        plain, on = on, lambda along, high, off: plain(along, high, off + wide)
    if person and (S.cast[to].get("beats") or {}).get("seat"):
        k = 1
    long = {"hammer": .22, "pan": .3, "bottle": .2, "knife": .2}.get(tool, max(0.0, min(.6, max(action.size(tool)[:3]) * .5)) if tool else 0)
    near = math.hypot(S.at(who)[0] - stand[0], S.at(who)[1] - stand[1]) < .15
    go = 0.0 if near or end - t < .9 else min(.45, (end - t) * .22)
    upright = not person and to not in action.WALLED and (S.objects[to]["at"][2] + action.size(to)[2] * S.objects[to]["size"] if to in S.objects else action.size(to)[2]) >= .98 and stand[1] < middle[1] + .1 and stand[1] - middle[1] > -.5      # a machine as tall as their chest: half turned to us and not bent over it, or the face ends up in it
    turn = action._yaw(stand, middle, (56 if clap else 78) if person else 66 if upright else 94)
    action._path(S, who, stand, turn, t, t + max(go, .06), .6)
    if person and "beats" not in S.cast[to]:
        S.cast[to]["turn"] = k * (34 if not S.cast[to].get("bump") else 62)
    t += go
    swap = not tool and (not person and k < 0 and to in action.WALLED or person and k > 0 and not r.get("both") and not any(s.get("left") for s in r["steps"]) and not S.beats(who).get("L"))      # the hand next to the wall, or on our side of them: the other one would be hidden behind their back (cartoon 55, shot 46)
    lean, here, touched, shifts, sign, gave = [[round(t, 3), 0]], list(stand), set(), [], 1, False
    keys = {"R": [(t, None if not tool else action._b(*action.HOLD_AT["R"]))], "L": [(t, None)]}
    for secs, s in _rounds(r, end - t):
        t += secs
        if s.get("step"):
            here[0] -= k * s["step"]
            S.go(who, [[t, *here, turn]])
        if s.get("lean") is not None:
            lean.append([round(t, 3), round(math.radians(min(s["lean"], 7) if upright else s["lean"]), 3)])
        for side, name in (("L", "right"), ("R", "left")) if swap else (("R", "right"), ("L", "left")):
            v = s.get(name)
            if v is None:
                last = keys[side][-1][1]
                if last is not None:
                    keys[side].append((t, last))
                continue
            if v == "free":
                keys[side].append((t, None))
                continue
            if "me" in v:
                q = action._b(v["me"][0] if swap else -v["me"][0], -v["me"][1], v["me"][2])
            else:
                q = on(*v["on"])
                if long and side == "R":                            # the tool touches it, the fist is that much nearer to them
                    q = {c: ([q[c][0] + k * long * .7, q[c][1] - long * .55, q[c][2] + long * .3] if c in ("w", "at") else q[c]) for c in q}
                if v["on"][2] <= .02 and side not in touched:
                    touched.add(side)
                    if person:
                        S.touch(t, who, side, to, on=to, tool=long + .1 + (S.cast[to]["bump"]["r"] - .1 if S.cast[to].get("bump") else 0))
                    else:
                        S.touch(t, who, side, to, at=on(*v["on"])["w"], tool=long + .02)
            keys[side].append((t, dict(q, swing=1) if secs < .2 else q))
        now = s.get("now")
        if not now:
            continue
        if person:
            if now in ("stumbles", "falls"):
                action._react(S, to, "falls" if re.search(r"\bfall|\bfloor|\bground", a.get("ends") or "") else now, t, -k)      # "so hard you fall over": he only staggered (cartoon 59, shot 21)
                gave = True
            else:
                shifts += [[round(t, 3), sign * .07 if now == "shake" else -k * (.1 if sign > 0 else .03), 0]]      # away from the one who does it, and back a little
                sign = -sign
        elif to in S.objects:
            if now == "takes":
                hand, how, rest = action._grip(S, who, to, "R")
                S.event(to, t, "held", by=who, hand="both", **{**how, "mode": "up", "off_by": [0, -.02, -action.size(to)[3]]})
                S.has[who] = to
            elif now == "drops":
                S.event(to, t, "rest", at=[round(here[0] - k * .5, 3), round(here[1] - .2, 3), .01], rot=[0, 0, 0])
                S.has.pop(who, None)
            elif now in ("breaks", "tips over"):
                S.event(to, t, "break" if now == "breaks" else "tip", way=-k)
            else:
                S.event(to, t, "hit", way=sign * -k)
                sign = -sign
    for side, rows in keys.items():
        if any(q for _, q in rows):
            S.hand(who, side, *rows)
    S.beats(who)["lean"] = lean + [[round(min(S.n, t + .3), 3), lean[-1][1]]]
    if r.get("both") and person:                                    # the other one's hand comes to meet it
        S.beats(to)
        S.go(to, [[0, *S.at(to), k * 62]])
        S.hand(to, "R", *[(q[0], {"w": [round(S.at(to)[0] + q[1]["at"][0], 3), round(S.at(to)[1] + q[1]["at"][1], 3), round(q[1]["at"][2], 3)]} if q[1] and "at" in q[1] else None) for q in keys["R"]])
    if shifts and not gave and "beats" not in S.cast[to]:
        S.cast[to]["shift"] = [[round(max(0, shifts[0][0] - .15), 3), 0, 0], *shifts, [round(min(S.n, shifts[-1][0] + .25), 3), 0, 0]]
        if any(q.get("now") == "shake" for q in r["steps"]):         # shaken: back and forth under the hands. Leaning away the whole time, the hands hung in the air in front of them (cartoon 63, shots 36 and 37)
            S.cast[to]["shift"] = [[q[0], q[1] * 1.6, 0] for q in S.cast[to]["shift"]]
            S.cast[to]["reel"] = [[q[0], round(-k * q[1] * .9, 3)] for q in S.cast[to]["shift"]]
        else:
            S.cast[to]["reel"] = [[r[0], -k * (.16 if abs(r[1]) > .06 else .04) if r[1] else 0] for r in S.cast[to]["shift"]]
        S.see.append((middle[0] - k * .5, middle[1], 1.6 * S.h(to)))
        S.cast[to].setdefault("then", ["disbelief", round(shifts[0][0], 2)])
    S.look(who, (0, list(middle)), *([(round(min(S.n - .3, lean[0][0] + .75), 3), "camera")] if clap else []))      # and grins at us, the hand still there
    S.see += [middle, (*stand, 1.66 * S.h(who)), (stand[0] + k * .2, stand[1], 1.0), (middle[0] - k * min(half, .5), middle[1], middle[2])]
    if any(s.get("now") == "takes" for s in r["steps"]):
        S.see.append((*stand, 2.05 + action.size(to)[2] * .5))
