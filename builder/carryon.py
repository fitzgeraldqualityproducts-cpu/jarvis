"""Do things carry on from shot to shot? A check of the plan before anything is drawn (Connor's pick, 2026-12-30).

What is held, attached, broken or carried is already kept from shot to shot (action.carry, with stays.py, having.py, hauling.py, labels.py, goeson.py, lasting.py). This keeps no second record: it
reads theirs, the "world" every planned shot has, and looks for what a viewer would call a slip. "You Tipped the Pizza Guy $900" had twelve; the ones code could have seen:

    put away     Gus got money in his hand while he still held the mailman's letter, so the letter was laid on the lawn and lay there for the rest of the story. Small things (a letter,
                 money, a phone, a key) that leave a hand because another thing comes into it, with no word about putting them down, are put away now: gone, like into a pocket
    on the ground  the pizza guy unfolded a slip, so his pizza lay on the pavement for one shot and was back on his arm in the next. What is too big for a pocket still goes down, and the
                 plan is told, so that its second try gives the new thing to the other person, or says who takes the first
    jumps        somebody on the left in one shot and far on the right in the next, in the same place, with nobody walking
    words        the same sheet with other words on it a shot later

problems() is asked while the pictures are planned (write.shots) and its notes go into the plan's one second try, which exists anyway: no call more. Option "carry_check" (on)."""
import json
import re

POCKET = ("paper", "money", "phone", "letter", "house key", "key", "keys", "card", "ticket", "receipt", "bill", "note", "coin", "wallet", "envelope", "cash", "check", "paycheck", "pen", "ring")
LAID = re.compile(r"\b(?:puts?|sets?|lays?|lay|laid|drops?|dropped|throws?|threw|tosses|flings?|leaves?|left|dumps?|slams?)\b.{0,40}\b(?:down|away|aside|floor|ground|lawn|grass|table|desk|counter|step|pavement|sidewalk)\b|\b(?:down|floor|ground)\b.{0,12}\b(?:goes|go)\b", re.I)
MOVES = ("walk", "run", "sneak", "crawl", "limp", "strut", "shuffle", "zombie walk", "march", "pace", "back off", "trip", "fall", "stumble", "stagger", "jump", "hop", "collapse", "faint", "carried")
FAR = 2.0                       # metres across the place: further than that between two shots in a row is a jump


def on():
    from builder import options
    return bool(options.all().get("carry_check", 1))


def small(kind):
    k = str(kind or "").lower()
    return k in POCKET or any(k.endswith(" " + p) for p in POCKET)


def displaced(world, held, shot, who):
    """Called by action.carry when a thing has to leave somebody's hand because the plan gave them something else, or both hands are busy. A small thing is put away; a big one goes down,
    and the shot remembers that nobody said so ("slips")."""
    kind = held["kind"]
    told = bool(LAID.search(str(shot.get("say") or "")))
    if on() and small(kind) and not told and held.get("state", "whole") == "whole":
        world.pop(kind, None)
        return
    held.update(held=None, on=None, spot="floor")
    from builder import action, stage
    if not told and "counter" in stage.places().get(held.get("place") or "", {}).get("spots", {}) and action.size(kind)[0] * held.get("size", 1) < .9:
        held["spot"] = "counter"                                    # in a kitchen nobody puts the food on the floor (cartoon 82, shot 8)
    elif on() and not told:
        shot.setdefault("slips", []).append(f"{who} has no hand left for the {kind}, so it lies on the ground though the words never put it down")


HANDS = re.compile(r"\bwav(?:es?|ing)\b|\bforehead\b|\bpoints?\b|\bshrugs?\b|\bboth (?:\w+ )?(?:arms|hands|palms|fists)\b|\bhis (?:arms|hands) (?:up|out|wide|thrown)\b|\b(?:lifts?|hoists?|heaves?) (?:the|a|an)\b", re.I)


def needs_hands(shot, kind):
    """What the words have them do takes the hands, they don't name what is in them, and that fills both arms: it's laid down first."""
    from builder import action
    deed = str(shot.get("deed") or "")
    told = f"{shot.get('say') or ''} {deed} {shot.get('touch') or ''}"
    from builder import acted
    if acted.GRABS_HEAD.search(deed) and re.search(r"\bboth\b", told) and not re.search(rf"\b{re.escape(kind.split()[-1])}", told, re.I):
        return True                                                 # "both hands to his head", and the hammer stayed in one of them (cartoon 75, shots 36 and 37)
    if kind in ("paper", "notice") and acted.PAPERY.search(told):
        return False                                                # "the letter still in one of her hands"
    return bool(HANDS.search(deed)) and action.can(kind) and not action.relations.material(kind) and action.size(kind)[0] > action.BOTH and not re.search(rf"\b{re.escape(kind.split()[-1])}", told, re.I)


def _x(place, spot):
    from builder import stage
    try:
        return stage.places()[place]["spots"][spot][0]
    except (KeyError, IndexError, TypeError):
        return None


def _goes(c, shot):
    acts = [a for a in shot.get("action") or [] if isinstance(a, dict) and c["who"] in (a.get("who"), a.get("to"))]
    return bool(acts) or c.get("does") in MOVES or (c.get("next") or {}).get("does") in MOVES


WALLED = ("door", "window", "wall")      # action.WALLED: part of the room, only listed in the shots that are about them
BACK = 3                        # shots: a thing that is missing and back within so many shots of the same place never left


def problems(script, most=3):
    """[what doesn't carry on, in words for whoever plans the shots] for a whole script; [] when it's off or nothing was found. Nothing in the script is changed."""
    from builder import stage
    if not on() or not script.get("scenes"):
        return []
    try:
        scenes = stage.carry(json.loads(json.dumps(script["scenes"])))
    except Exception as e:                                          # the check is a help: a plan it can't read is planned without it
        print(f"(cartoon: no carry-on check: {type(e).__name__}: {e})", flush=True)
        return []
    rows = [(s["place"], x) for s in scenes for x in s["shots"]]
    out = []
    seen, gone = {}, {}                                             # per place: {kind: (shot, its entry)} as last seen there; {kind: (shot it was last in, shot it was first missing in)}
    for n, (place, x) in enumerate(rows, 1):
        here = {t["kind"]: t for t in x.get("world") or [] if isinstance(t, dict) and t.get("kind")}
        last, lost = seen.setdefault(place, {}), gone.setdefault(place, {})
        touched = {a.get(k) for a in x.get("action") or [] if isinstance(a, dict) for k in ("what", "to")}
        for kind, t in here.items():
            if kind in lost and n - lost[kind][1] <= BACK:          # cartoon 68: the wall of boxes was gone for one shot, then stood there again
                out.append(f"shot {n} (\"{x['say'][:40]}\"): the {kind} was there in shot {lost[kind][0]}, is missing from shot {lost[kind][1]} and is back now. Name it in the things of every shot in that place until somebody takes it away")
            was = last.get(kind)
            if was and was[1].get("state") not in (None, "whole") and t.get("state") == "whole" and kind not in touched:
                out.append(f"shot {n} (\"{x['say'][:40]}\"): the {kind} was {was[1]['state']} in shot {was[0]} and is whole again, and nobody mended it. Keep it {was[1]['state']}")
            lost.pop(kind, None)
        for kind, (m, t) in list(last.items()):
            if kind not in here and kind not in lost and kind not in WALLED and not t.get("held") and t.get("on") not in {c["who"] for c in x.get("cast") or []} and kind not in touched:
                lost[kind] = (m, n)
        for kind, t in here.items():
            last[kind] = (n, t)
        out += [f"shot {n} (\"{x['say'][:40]}\"): {t}. Leave the first thing in their hand and give the new one to whoever it is for, or let the words of an earlier shot hand it on" for t in x.get("slips") or []]
        if n == 1:
            continue
        was_place, was = rows[n - 2]
        if was_place != place:
            continue
        before = {c["who"]: c for c in was.get("cast") or []}
        for c in x.get("cast") or []:
            b = before.get(c["who"])
            if not b or _goes(c, x) or _goes(b, was):
                continue
            a, z = _x(place, b.get("spot")), _x(place, c.get("spot"))
            if a is not None and z is not None and abs(a - z) > FAR:
                out.append(f"shot {n} (\"{x['say'][:40]}\"): {c['who']} stands at \"{c['spot']}\" and was at \"{b['spot']}\" a shot before, and nobody walks: keep them where they were, or have them walk there")
        old = {t["kind"]: t for t in was.get("world") or [] if isinstance(t, dict)}
        for t in x.get("world") or []:
            o = old.get(t.get("kind"))
            if o and o.get("text") and t.get("text") and o["text"] != t["text"] and o.get("place") == t.get("place") and not any(a.get("what") == t["kind"] for a in was.get("action") or [] if isinstance(a, dict)):
                out.append(f"shot {n} (\"{x['say'][:40]}\"): the {t['kind']} said \"{o['text']}\" a shot before and says \"{t['text']}\" now. If it's another sheet, give it another kind (sign, notice, paper, tag); if it's the same, keep its words")
    return list(dict.fromkeys(out))[:most]


NEAR = 2                        # shots: this close, a short name and a full one are the same thing


def _names(shot):
    return {str(n) for n in [*(c.get("holds") for c in shot.get("cast") or []), *(t.get("kind") for t in shot.get("things") or []),
                             *(a.get(k) for a in shot.get("action") or [] for k in ("what", "to", "with"))] if n}


def one_name(script):
    """The plan with one name for one thing. Cartoon 82, shots 20 and 21: the wife "sets a pan on your head, with the other half of your lasagna inside" was planned as a "pan" and then
    a "lasagna pan", and a frying pan sat on his head where the lasagna should be. A one-word name within two shots of a longer name ending in that word takes the longer name."""
    if not on():
        return script
    shots = [x for s in script.get("scenes") or [] for x in s.get("shots") or []]
    used = [_names(x) for x in shots]
    for i, x in enumerate(shots):
        near = set().union(*used[max(0, i - NEAR):i + NEAR + 1])
        for short in [n for n in used[i] if " " not in n]:
            full = sorted(n for n in near if n.endswith(" " + short))
            if len(full) != 1 or any(f in used[i] for f in full):      # both in one picture are two things
                continue
            swap = lambda v: full[0] if v == short else v      # noqa: E731
            for c in x.get("cast") or []:
                if c.get("holds"):
                    c["holds"] = swap(c["holds"])
            for t in x.get("things") or []:
                t["kind"] = swap(t.get("kind"))
            for a in x.get("action") or []:
                for k in ("what", "to", "with"):
                    if a.get(k):
                        a[k] = swap(a[k])
    return script
