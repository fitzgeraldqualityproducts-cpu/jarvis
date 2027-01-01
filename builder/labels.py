"""One label is one thing, with the right words on it, and what is stuck on somebody stays there until it's torn off. Who sits on somebody's shoulders stays up there.

In cartoon 62 the wrapper with KEVIN on it was a notice, a sheet of paper and a notice again, said OUT OF ORDER in three shots, jumped from Gus's chest into his hand, and at the end the boss picked up
the PAYCHECK instead: the whole joke was on that one label. The plan writes a kind of thing for each shot; which of them are the same one is settled here, by the words on them. No Claude calls."""
import re

SHEETS = ("notice", "paper", "sign", "tag")
OFF = re.compile(r"\b(?:rips?|ripped|tears?|tore|torn|peels?|peeled|pulls?|yanks?|takes?|took) (?:\w+ ){0,4}(?:off|away)\b|\bchest is bare\b", re.I)
ON_ME = re.compile(r"\b(?:on|to|across) (?:\w+'s |his |her |your |their )?(?:own )?(?:chest|shirt|hoodie|back|forehead|belly)\b", re.I)
OWN_CHEST = re.compile(r"\bhand on (?:his|her|their) own (?:heart|chest)\b", re.I)
BY_HAND = re.compile(r"\b(?:tap\w*|pat\w*|slap\w*|touch\w*|press\w*|pok\w*|point\w*|grab\w*|grip\w*|cover\w*) (?:\w+ ){0,3}(?:wrapper|notice|tag|sign|label|page|sheet|chest|it)\b", re.I)
ONE_FINGER = re.compile(r"\b(?:one|a|his|her) (?:\w+ )?finger (?:is |goes )?(?:raised|up|high)\b|\bone finger\b", re.I)
IN_HAND = re.compile(r"\b(?:in|now in) (?:his|her|their|\w+'s) (?:\w+ )?hands?\b", re.I)
ON_FLOOR = re.compile(r"\bon the (?:floor|ground)\b", re.I)
LEAPS = re.compile(r"\b(?:leaps?|jumps?|springs?|hops?) (?:\w+ ){0,3}(?:off the (?:floor|ground)|into the air|up and down|for joy|in the air)\b", re.I)


def words(v):
    return " ".join(re.sub(r"[^A-Z0-9 ]", " ", str(v or "").upper()).split())


def told(x):
    return re.sub(r"\bTouching:", "", f"{x.get('deed') or ''} {x.get('shows') or ''} {x.get('touch') or ''}")


def settled(scenes):
    """The same scenes. Each shot says in "worn" who has which label on them when it begins."""
    scenes = [dict(s, shots=[said_on_it(x) for x in _not_yet(s["shots"])]) for s in scenes]
    rows = [x for s in scenes for x in s["shots"]]
    main = next((words(a.get("text")) for x in rows for a in x.get("action") or [] if a["do"] == "attach" and a.get("what") in ("notice", "tag") and a.get("to") in _folk() and words(a.get("text"))), "")
    if not main:
        return scenes
    worn, out, holder = {}, [], False
    for s in scenes:
        shots = []
        for x in s["shots"]:
            main = _turned(x, main) if not worn else main
            x, holder = _shot(x, main, worn, holder)
            shots.append(x)
        out.append(dict(s, shots=shots))
    return out


TURNS = re.compile(r"\b(?:turns?|turned|flips?|flipped|spins?) (?:it|(?:the|that|his|her|your) (?:\w+ )?(?:letter|note|notice|paper|page|sheet|sign|label)) (?:around|round|over)\b|\b(?:the )?(?:back|other side) of (?:it|the (?:\w+ )?(?:letter|note|notice|paper|page|sheet|sign|label))\b", re.I)


def _turned(x, main):
    """The same sheet from its other side has other words, and it's still the one sheet: what stands on it from here on."""
    if not TURNS.search(f"{x.get('say') or ''} {x.get('deed') or ''}"):
        return main
    return next((words(q.get("text")) for q in (*x["cast"], *x["things"], *(x.get("action") or [])) if (q.get("holds") or q.get("kind") or q.get("what")) in SHEETS and words(q.get("text")) not in ("", main)), main)


IT_SAYS = re.compile(r"\b(?:it|paper|note|letter|sheet|card|page|ticket)(?:'s| is)? (?:just |only |all )?(?:says?|saying|reads?),? ([A-Za-z0-9$'][\w$' ]{1,22}?)[.!?,]?$", re.I)


def _not_yet(shots):
    """What the sheet says is read when the words get there: she unfolded it a shot before, and HAWAII stood there already (scoreboard 4, cartoon 33, shot 35)."""
    out = list(shots)
    for i, x in enumerate(out[:-1]):
        m = IT_SAYS.search((out[i + 1].get("say") or "").strip())
        if m and not IT_SAYS.search((x.get("say") or "").strip()):
            same = lambda q: words(q.get("text")) == words(m.group(1))      # noqa: E731
            out[i] = dict(x, cast=[dict(c, text="") if same(c) else c for c in x["cast"]], things=[dict(t, text="") if same(t) else t for t in x["things"]], **({"action": [dict(a, text="") if same(a) else a for a in x["action"]]} if x.get("action") else {}))
    return out


def said_on_it(x):
    """"And it says Hawaii": then that is what stands on the sheet, not lines too small to read (scoreboard 3, cartoon 33, shot 36)."""
    from builder import lasting
    m = IT_SAYS.search(re.sub(r",? (?=you )", " ", (x.get("say") or "").strip()))
    there = next((a["text"] for a in x.get("action") or [] if a["do"] == "offer" and a.get("what") in SHEETS and words(a.get("text"))), "")
    if not m or len(m.group(1).split()) > 3 and not there:          # "it says you owe zero dollars", and YOU OWE $0 is planned for it
        return x
    text = there or m.group(1).strip().upper()
    fill = lambda q, k: dict(q, text=text) if (q.get(k) in SHEETS or lasting.A_NOTE.search(str(q.get(k) or ""))) and not str(q.get("text") or "").strip() else q      # noqa: E731
    who = next((a["who"] for a in x.get("action") or [] if a["do"] == "offer" and (a.get("what") in SHEETS or lasting.A_NOTE.search(str(a.get("what") or "")))), None)
    if who:                                                         # held out to him from the side it was a white wall in front of her face: she shows it to us (scoreboard 4, cartoon 33, shot 36)
        x = dict(x, action=[a for a in x["action"] if not (a["do"] == "offer" and a["who"] == who)], cast=[dict(c, does="hold", next=None, facing="camera", looks="camera", holds=c.get("holds") or "paper", text=text) if c["who"] == who else c for c in x["cast"]])
    return dict(x, cast=[fill(c, "holds") for c in x["cast"]], things=[fill(t, "kind") for t in x["things"]], **({"action": [fill(a, "what") for a in x["action"]]} if x.get("action") else {}))


def _folk():
    from builder import action
    return action._everybody()


def _shot(x, main, worn, holder):
    cast, acts, things = [dict(c) for c in x["cast"]], [dict(a) for a in x.get("action") or []], [dict(t) for t in x["things"]]
    had = dict(worn)
    kind = lambda k, text: k if k not in SHEETS or not words(text) else "notice" if words(text) == main else "paper"      # noqa: E731
    out_there = {a.get("who") for a in acts if a["do"] == "attach" and a.get("to") not in _folk() or a["do"] == "plant"}
    for c in cast:
        c["holds"] = c["holds"] if c["who"] in out_there else kind(c["holds"], c.get("text"))
    for a in acts:                                                  # a label that goes on a car or a door is on it for this one shot
        sticks = a["do"] == "attach" and a.get("to") not in _folk() or a["do"] == "plant"
        if not sticks:
            a["what"], a["to"] = kind(a.get("what"), a.get("text")), kind(a.get("to"), a.get("text"))
    for t in things:
        if t["kind"] in ("notice", "tag", "paper"):
            t["kind"] = kind(t["kind"], t.get("text"))
    by, pic = {c["who"]: c for c in cast}, told(x)
    for who in [w for w in worn if w in by]:                        # it's on the chest: not in the hand as well
        c = by[who]
        if any(a["do"] == "tear off" and a.get("who") == who for a in acts):
            c.update(holds=None if c["holds"] == "notice" else c["holds"])
            continue
        if c["holds"] == "notice" and words(c.get("text")) in (main, ""):
            c.update(holds=None, text="")
        for a in list(acts):
            if a.get("who") == who and a["do"] == "pick up" and a.get("what") == "notice":
                acts.remove(a)
            elif a.get("who") == who and "notice" in (a.get("to"), a.get("what")) and a["do"] in ("tap", "pat", "poke", "feel", "press", "clutch") and not BY_HAND.search(pic):
                acts.remove(a)                                      # it's only still there: his hands do what the picture says
                if ONE_FINGER.search(pic) and c["does"] in ("stand", "hold", "raise"):
                    c.update(does="raise", next=None)
    for a in acts:
        if a.get("who") in by and a.get("to") == "notice" and a["do"] in ("pat", "tap", "feel") and a["who"] not in worn and worn and OWN_CHEST.search(pic):
            a.update(to=a["who"], part="chest", text="")
    for a in acts:                                                  # he comes with it in his hand: it isn't fetched from the floor
        if a["do"] == "attach" and a.get("what") == "notice" and a.get("to") in _folk() and a["who"] in by and not by[a["who"]]["holds"] and (holder or IN_HAND.search(pic)) and not ON_FLOOR.search(pic):
            by[a["who"]].update(holds="notice", text=a.get("text") or main)
    d = x.get("doer")
    if d in by and LEAPS.search(x.get("deed") or pic) and by[d]["does"] in ("hold", "stand", "raise") and not any(a.get("who") == d and a["do"] not in ("pick up", "clutch") for a in acts):
        acts = [a for a in acts if a.get("who") != d]
        by[d].update(does="raise" if by[d]["holds"] in SHEETS else "jump", next=None)      # a page over the head can be read; one that jumps along is seen from its edge
    for a in acts:
        if a["do"] == "attach" and a.get("what") == "notice" and a.get("to") in _folk() and words(a.get("text")) in (main, ""):
            worn[a["to"]] = main
        elif a["do"] == "tear off" and a.get("what") == "notice":   # she pulls it off him, and the plan doesn't say off whom: it was in her hand and still on his chest (cartoon 75, shots 35 to 40)
            worn.pop(next((w for w in (a.get("to"), a.get("who")) if w in worn), next(iter(worn), None)), None)
        elif a["do"] in ("pick up", "give", "throw", "drop") and a.get("what") == "notice" and a.get("who") in worn:
            worn.pop(a["who"], None)
    x = dict(x, cast=cast, things=things, **({"action": acts} if acts or "action" in x else {}))
    if had:
        x["worn"] = had
    return x, any(c["holds"] == "notice" for c in cast)              # was it in somebody's hand just now? Then the next one has it from there


def back_on(x, world, place):
    """What the label is on, before this shot: another sheet of the same kind may have been in the way (SOLD on the car, shot 19)."""
    from builder import action
    for who, text in (x.get("worn") or {}).items():
        w = world.get("notice")
        if not w or w.get("on") != who or words(w.get("text")) != text:
            if any(a["do"] == "attach" and a.get("to") not in _folk() for a in x.get("action") or []):
                continue
            action._entry(world, "notice", place, on=who, held=None, spot=None, text=text, state="whole")
        elif any(c["who"] == who for c in x["cast"]):
            w["place"] = place


# ------------------------------------------------------------------------------------------ on somebody's shoulders
UP_THERE = re.compile(r"\b(?:sits?|is|still|stuck|perched|up) (?:\w+ ){0,3}on (?:\w+'s |his |her |the |your )?shoulders\b|\bon \w+'s shoulders\b", re.I)
WANTS_DOWN = re.compile(r"\b(?:to|wants?|let me|please|can't|cannot|won't let you) (?:get|climb|come|be let)?\s*down\b", re.I)


def up_already(acts, pose, x):
    """Hoisted up a second time while he sits there: he's simply still up. Takes the action out of `acts`."""
    from builder import relations
    said = set()
    for a in list(acts):
        r = relations.pair(a)
        if r and not a.get("kept"):
            p = relations.pair(pose.get(r[0]) or {"do": ""})
            if p and p[:2] == r[:2]:
                acts.remove(a)
                said.add(r[0])
    return said


def not_down(x):
    """"To get down, you say": he's still up there while he says it."""
    return bool(WANTS_DOWN.search(x.get("say") or "") and UP_THERE.search(told(x)))
