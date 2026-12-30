"""Does the picture do what the words say? Checked shot by shot on the shot plan, before anything is drawn, with code and no Claude calls.

mended()     puts right what has one obvious answer: "you kick the printer" with somebody just standing there becomes a kick
score()      a shot's visual relevance, 0 to 10, with what's missing
problems()   the shots that are still wrong, as notes for the planner's second try
The words are never touched. Standing still on purpose (a deadpan joke, a held breath) isn't counted as a missing animation."""
import re

from builder import action, bodies, feel, perform, recorded, stage, stock

PASS = 6                         # a shot under this shows something else than its words
MOST_ACTS = 14                   # actions that aren't performed, told to the planner at once
MOST_WEAK = 2                    # this many weak shots are let through; more go back to the planner once
PASSIVE = ("stand", "hold", "hips", "point", "walk", "sit", "look around", "shrug", "raise")      # may be swapped for the verb the words say
# the words, the actions that show them (the first one is used to mend a shot)
VERBS = [(re.compile(r"\b(" + w + r")\b", re.I), does) for w, does in (
    (r"kick(s|ed|ing)?", ("kick",)), (r"(run|runs|running|ran|sprint\w*|race|races|bolt|bolts|chase|chases|chased|chasing)(?! (out|late|into|low|on|for))", ("run",)),
    (r"(jump|jumps|jumping|leap|leaps)", ("jump", "cheer", "gasp")), (r"(trip|trips|tripped|faceplant\w*)(?! to)", ("trip", "fall", "stumble")),
    (r"(fall|falls|collapse\w*|faint\w*)(?! (asleep|for|in love|apart))", ("fall", "trip", "stumble", "fly")), (r"(slip|slips|slipped|stumbl\w*)", ("stumble", "fall", "trip")),
    (r"(shiver\w*|teeth (\w+ )?chatter\w*)", ("shiver",)), (r"wip(e|es|ing) (your|his|her) (sweat|forehead|brow)", ("wipe sweat",)), (r"fan(s|ning)? (yourself|himself|herself)", ("fan",)),
    (r"(cry|cries|crying|sob|sobs|sobbing|weep\w*|bawl\w*|in tears)", ("cry",)), (r"(kneel\w*|on your knees|(drop|drops|fall|falls|sink|sinks) to (your|his|her|their) knees|beg|begs|begging)", ("kneel",)),
    (r"(throw|throws|throwing|threw|toss\w*|hurl\w*|chuck\w*|fling|flings)(?! up| (a|the|his|her|your)( \w+){0,3} party)", ("throw",)), (r"drop(s|ped|ping)?(?! (by|off|in|to (your|his|her|their) knees)\b)", ("drop",)),
    (r"(shove|shoves|shoving|push|pushes|pushing)", ("shove", "carry", "hold", "reach")), (r"hug(s|ged|ging)?", ("hug",)),
    (r"(danc\w+)", ("dance",)), (r"(asleep|sleeps?|sleeping|nap|napping|snor\w+)", ("sleep",)),
    (r"(typ(e|es|ing)|text(s|ing)?)", ("type", "call", "hold")), (r"(knock|knocks|knocking)(?! (over|down|out))", ("knock",)),
    (r"(grab|grabs|grabbing|snatch\w*|pick(s|ing)? up|scoop\w*)", ("pick up", "reach", "hold", "carry", "raise", "swat")),
    (r"(yank\w*|pull(s|ing)?|tug\w*|drag\w*)(?! (up|over|off))", ("pull", "carry")), (r"(sneak\w*|tiptoe\w*|creep\w*)", ("sneak",)),
    (r"(hide|hides|hiding|crouch\w*|cower\w*)", ("duck down", "sneak", "sit")), (r"(scream\w*|yell\w*|shriek\w*)", ("scream", "panic", "announce", "gasp", "stomp", "point")),
    (r"(laugh\w*|giggl\w*)", ("laugh",)), (r"(wav(e|es|ing))", ("wave",)), (r"(nod|nods|nodding)", ("nod",)), (r"(shrug\w*)", ("shrug",)),
    (r"(eat|eats|eating|chew\w*|bite|bites)", ("eat",)), (r"(gasp\w*)", ("gasp",)), (r"(carr(y|ies|ying)|lug\w*)", ("carry",)),
    (r"(cut|cuts|cutting|slic\w*) (the|a|your|his|her|it|open)", ("cut",)), (r"(stand|stands|get|gets) up", ("stand up",)), (r"(stomp\w*|tantrum)", ("stomp",)),
    (r"climb\w* (up|the ladder|onto the roof)", ("climb",)), (r"(hang|hangs|hanging|dangl\w*) (off|from)", ("hang",)))]
NOT = re.compile(r"(don't|doesn't|can't|cannot|won't|never|not|didn't|couldn't|without|stop(s|ped)?|instead of|before you can|trying to|try to|want to|supposed to|about to)(\s+\w+){0,2}\s*$", re.I)
NAMES = {"gus": r"you|you're|yourself|your (hand|face|foot|arm|knee)s?", "wife": r"wife", "neighbor": r"neighbou?r", "cop": r"cops?|police( officer)?|officer",
         "worker": r"worker|plumber|electrician|repairman|firefighter|fireman", "mailman": r"mailman", "boss": r"boss", "brother": r"brother-in-law|brother", "astronaut": r"astronauts?"}
NAMES = {k: re.compile(rf"\b({v})\b", re.I) for k, v in NAMES.items()}


def _names():
    """How everybody is called in a story, the people Jarvis learned to draw himself too."""
    return {**NAMES, **{k: re.compile(rf"\b{re.escape(k)}\b", re.I) for k in stage.learned("person")}}


PROPS = {"phone": r"phone", "pizza slice": r"(?:last )?slice", "pizza": r"pizzas?", "cake": r"cake", "cat": r"cat", "dog": r"dog", "duck": r"ducks?", "printer": r"printer", "ladder": r"ladder",
         "fire": r"fire|flames", "clock": r"alarm clock|alarm|clock", "bed": r"bed", "truck": r"truck", "police car": r"police cars?", "bucket": r"bucket", "money": r"cash|money",
         "hammer": r"hammer", "toast": r"toast", "megaphone": r"megaphone", "slipper": r"slipper", "cookie": r"cookies?", "boxes": r"boxes", "glass": r"glass", "bottle": r"bottle"}
PROPS = {k: re.compile(rf"\b({v})\b", re.I) for k, v in PROPS.items()}
STAND_IN = {"duck": {"ducks"}, "pizza": {"pizza boxes"}, "boxes": {"pizza boxes"}, "fire": {"smoke"}, "phone": {"screen"}}
SMILES, GLAD = re.compile(r"\b(smil(e|es|ed|ing)|grin(s|ned|ning)?|beams?)\b", re.I), ("happy", "smug", "excited")
NEEDS = {"type": "phone", "cut": "knife", "eat": "cookie"}          # something in the hand, or it's only a gesture


def _acts(c):
    return [c["does"]] + ([c["next"]["does"]] if c.get("next") else [])


def _doing(shot):
    """Everything somebody does in it, an action that touches something counted as the gestures it takes the place of."""
    body = {k for c in shot["cast"] for k in bodies.tidy(c.get("body"))} | {k for ks in bodies.told(shot.get("say") or "", [c["who"] for c in shot["cast"]]).values() for k in ks}      # what their body does on top of it
    return {g for c in shot["cast"] for d in _acts(c) for g in (*recorded.gestures(d), *stock.gestures(d))} | action.gestures(shot) | ({"cry"} if "sob" in body else set()) | ({"shiver"} if "shiver" in body else set())


def _shots(script):
    return [(s, x) for s in script["scenes"] for x in s["shots"]]


def told(say, before=""):
    """[(who, the actions that fit)]: what the words say somebody does right now. who = None when it isn't clear."""
    out, names = [], _names()
    for rx, does in [*recorded.verbs(), *VERBS, *stock.verbs()]:
        m = rx.search(say)
        if not m or NOT.search(say[:m.start()]):
            continue
        lead = (before + " " + say[:m.start()])[-90:]
        near = [(h.end(), k) for k, rx2 in names.items() for h in rx2.finditer(lead)]
        # "your boss": the boss does it, not you
        out.append((max(near)[1] if near else None, does))
    return out


def mended(script):
    """The script with the obvious gaps filled: the action the words say, something in the hand that needs it, a face that fits the feeling, and
    no camera that looks the same way at the same person three times in a row. Marks what it changed in shot["mended"]."""
    before, run = "", []
    for s, x in _shots(script):
        fixed = []
        guess = action.guessed(x, s["place"], before) if len(x["say"].split()) > 1 else None
        if guess:
            place = stage.places()[s["place"]]
            acts = action.tidy([guess], x["cast"], x["things"], s["place"], place["spots"], (*stage.CAST, *stage.learned("person")))
            if acts:
                x["action"] = acts
                fixed.append(f"action: {acts[0]['do']} {acts[0]['what'] or acts[0]['to']}")
        cast = {c["who"]: c for c in x["cast"]}
        for who, does in told(x["say"], before):
            if _doing(x) & set(does):
                continue
            c = cast.get(who) if who else x["cast"][0] if len(x["cast"]) == 1 else None
            if c and c["does"] in PASSIVE and not c.get("next") and not (does[0] in ("throw", "drop") and not c["holds"]) and not c.get("text"):
                c["does"] = does[0]
                fixed.append(f"{c['who']}: {does[0]}")
        for c in x["cast"]:
            for d in _acts(c):
                if d in NEEDS and not c["holds"]:
                    c["holds"] = NEEDS[d]
                elif d in ("drop", "throw", "pick up") and not c["holds"]:
                    c["holds"] = next((k for k, rx in PROPS.items() if k in stage.HOLDS and rx.search(x["say"])), None)
                    if not c["holds"]:                              # empty hands: it would look like nothing
                        c["does" if c["does"] == d else "next"] = "reach" if c["does"] == d else None
            faces = feel.FEELS[x["feel"]][2] if x.get("feel") else ()
            if faces and c["mood"] in ("neutral",) and not c.get("becomes") and not (c.get("next") or {}).get("mood") and "neutral" not in faces and c["who"] == (x["camera"]["on"] or "gus"):
                c["becomes"] = faces[0]
                fixed.append(f"{c['who']}: {faces[0]}")
        m = SMILES.search(x["say"])
        if m and not NOT.search(x["say"][:m.start()]) and x["cast"]:
            near = [(h.end(), k) for k, rx in _names().items() for h in rx.finditer((before + " " + x["say"][:m.start()])[-90:])]
            c = cast.get(max(near)[1]) if near else cast.get(x["camera"]["on"])
            if c is None or re.search(r"\b(he|she)\b", x["say"][:m.start()], re.I):      # "and slowly, he smiles": whoever the camera is on
                c = cast.get(x["camera"]["on"]) or c
            if c and not {c["mood"], c.get("becomes"), (c.get("next") or {}).get("mood")} & set(GLAD):
                c["becomes"] = "smug" if x.get("feel") in ("suspense", "funny", "drama") else "happy"
                fixed.append(f"{c['who']}: smiles")
        cam = x["camera"]
        look = (cam["shot"], cam["on"], s["place"])
        if run[-2:] == [look, look] and x["cast"]:
            cam["shot"] = {"medium": "close", "close": "medium", "wide": "medium", "low": "medium", "high": "medium", "face": "medium", "thing": "wide"}.get(cam["shot"], "medium")
            fixed.append(f"camera: {cam['shot']}")
            look = (cam["shot"], cam["on"], s["place"])
        run.append(look)
        if fixed:
            x["mended"] = fixed
        before = (before + " " + x["say"])[-60:]
    return script


def score(shot, place, before="", last=None, lasting=()):
    """(0-10, [what's missing]) for one shot. last = the shot before it, lasting = things that are still there from before."""
    points, out = 10.0, []
    cast = {c["who"]: c for c in shot["cast"]}
    doing = _doing(shot)
    for who, does in told(shot["say"], before):
        if doing & set(does):
            continue
        points -= 4.5
        out.append(f"{who or 'somebody'} should {does[0]}" + (f", but {'isn' + chr(39) + 't in the picture' if who and who not in cast else 'does ' + '/'.join(sorted(doing)) if doing else 'nobody is there'}"))
        break
    for why in perform.lacks(shot, place):                          # planned and can't be drawn, or never planned: somebody would only stand there
        points -= 4.5
        out.append(why)
    named = [k for k, rx in _names().items() if k != "gus" and rx.search(shot["say"])]
    gone = [k for k in named if k not in cast and place not in ("town",) and not any(t["kind"] == "crowd" for t in shot["things"])]
    if gone and not (cast and any(c.get("next") or c["does"] not in PASSIVE for c in shot["cast"])):
        points -= 2
        out.append(f"the {gone[0]} isn't in the picture")
    have = {t["kind"] for t in shot["things"]} | {a.get(k) for a in shot.get("action") or [] for k in ("what", "to", "with")} | {c["holds"] for c in shot["cast"] if c["holds"]} | set(lasting)
    lost = [k for k, rx in PROPS.items() if rx.search(shot["say"]) and not have & {k, *STAND_IN.get(k, ())}]
    if lost:
        points -= 1.5
        out.append(f"no {lost[0]} to be seen")
    on_purpose = shot.get("feel") in ("funny", "suspense", "sad", "drama") and any(c["mood"] in ("dead inside", "disbelief", "shocked", "sad", "smug") or c.get("becomes") for c in shot["cast"])
    still = shot["cast"] and not shot.get("action") and all(c["does"] in ("stand", "hips", "hold", "sit") and not c.get("next") for c in shot["cast"]) and not any(t.get("enters") for t in shot["things"])
    if still and not on_purpose:
        points -= 2
        out.append("nobody does anything")
    faces = feel.FEELS[shot["feel"]][2] if shot.get("feel") else ()
    if faces and shot["cast"] and not any(m in faces for c in shot["cast"] for m in (c["mood"], c.get("becomes"), (c.get("next") or {}).get("mood"))):
        points -= 1.5
        out.append(f"no face looks {shot['feel']}")
    if last and (last["camera"]["shot"], last["camera"]["on"]) == (shot["camera"]["shot"], shot["camera"]["on"]) and [_acts(c) for c in last["cast"]] == [_acts(c) for c in shot["cast"]] and not shot.get("action"):
        points -= 2
        out.append("nearly the same picture as the one before")
    return max(0.0, points), out


def report(script):
    """[(number, score, what's missing, words)] for every shot, in order."""
    out, before, last, left = [], "", None, {}
    k = 0
    for s in script["scenes"]:
        for x in s["shots"]:
            k += 1
            was = left.setdefault(s["place"], set())
            was -= set(x["gone"])
            points, missing = score(x, s["place"], before, last, was)
            was |= {t["kind"] for t in x["things"] if t["kind"] in stage.STAYS}
            out.append((k, points, missing, x["say"]))
            before, last = (before + " " + x["say"])[-60:], x
    return out


def relevance(script):
    """The average score of the whole plan, and how much it varies: for the log and for comparing videos."""
    rows, shots = report(script), [x for _, x in _shots(script)]
    acts = {d for x in shots for c in x["cast"] for d in _acts(c)}
    return {"score": round(sum(r[1] for r in rows) / max(1, len(rows)), 1), "weak": [r[0] for r in rows if r[1] < PASS], "actions": len(acts),
            "cameras": len({x["camera"]["shot"] for x in shots}), "moves": len({x["camera"]["move"] for x in shots}), "faces": len({m for x in shots for c in x["cast"] for m in (c["mood"], c.get("becomes")) if m}),
            "feelings": len({x.get("feel") for x in shots if x.get("feel")}), "two_actions": sum(any(c.get("next") for c in x["cast"]) for x in shots), "shown": sum(bool(x.get("action")) for x in shots), "shots": len(shots)}


def problems(script):
    """Notes for the planner, or [] when at most a couple of shots are weak."""
    if not feel.directed(script):
        return []
    weak = [r for r in report(script) if r[1] < PASS]
    out = [f"shot {k} (\"{say[:50]}\") doesn't show its words: {'; '.join(missing)}" for k, _, missing, say in weak] if len(weak) > MOST_WEAK else []
    acts = [f"\"{x['say'][:50]}\": {why}" for s, x in _shots(script) for why in (*perform.lacks(x, s["place"]), *action.problems(x, s["place"]))]
    out = [*acts[:MOST_ACTS], *(t for t in out if not any(t.split('"')[1][:40] in a for a in acts if '"' in t))]
    long = [x for _, x in _shots(script)]
    if len(long) >= 20 and len({x["camera"]["shot"] for x in long}) < 5:
        out.append("the camera only knows a few kinds of shots; use at least six over the whole story")
    return out[:14 if not acts else 20]
