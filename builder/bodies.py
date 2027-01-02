"""What somebody's body goes through, whatever else they do: shivering, sweating, dripping wet, trembling, sobbing, or down on their knees (Connor, 2026-12-28: "a character who is cold
should not simply have a surprised expression").

A gesture ("does") or an action lasts one shot. This lasts: who is freezing goes on shivering while they talk, carry a box or lie, until the words warm them up, and who had a glass of water over
the head is wet in the next shot too. The plan says it ("body" of somebody in the cast), or the words do. The drawing step (blender_worker.shaken, bodily) puts it on top of any movement.

tidy()    a plan's "body" with only what exists
told()    who the words say this about
carry()   the scenes with everybody's state in every shot: c["body"] = {state: how strong, 0-1}, and c["knelt"] for somebody who went down on their knees and never got up
No Claude calls."""
import copy
import re

STATES = {"shiver": "freezing: shoulders up, arms close to the body, all of them trembles, lips and nose turn blue", "sweat": "drops run down a red face", "wet": "soaked, water drips off them",
          "tremble": "shakes with fear or strain", "sob": "the shoulders jerk with every sob",
          "fume": "boils with rage: a dark red face, and smoke rises from the top of the head"}
LATER = .55                     # as strong as this in the shots after the one that tells of it: it's still there, and it isn't the joke any more
AGAINST = {"shiver": "sweat", "sweat": "shiver"}
KEPT = ("shiver", "sweat", "wet", "fume")                                   # goes on into the next scene; the others end with the moment
SAYS = {k: re.compile(v, re.I) for k, v in {
    "shiver": r"\bshiver\w*|\bteeth (?:\w+ )?(?:chatter|rattl|clack)\w*|\bblue (?:\w+ )?lips\b|\blips (?:\w+ ){0,2}blue\b|\bfrostbit\w*|\bfreez(?:ing|es?) (?:to death|your|his|her)\b|"
              r"\b(?:you're|you are|he's|he is|she's|she is|gus is)(?: \w+){0,2} (?:freezing|frozen(?! (?:on|in (?:place|shock|fear|terror|panic|horror)|with|stiff|mid|to the)\b)|cold)\b(?! (?:people|water|rain|bath|air|street|january|snow|pizza|food|fish))",
    "sweat": r"\b(?:sweats|sweating|sweaty|drenched in sweat|overheat\w*|burning up)\b", "wet": r"\b(?:soaked|soaking|drenched|dripping(?: wet)?)\b",
    "tremble": r"\b(?:trembl\w*|quiver\w*|shak(?:es|ing) (?:with|in) (?:fear|rage|terror)|knees (?:\w+ )?(?:knock|buckl|shak)\w*)\b", "sob": r"\b(?:sob|sobs|sobbing|bawl\w*|weep\w*|in tears)\b"}.items()}
ENDS = {"shiver": re.compile(r"\bwarm(?:s|ed|ing)? (?:\w+ )?(?:up|again)\b|\bfinally warm\b|\bthaw\w*|\bhot (?:bath|shower|chocolate|cocoa)\b|\bby the fire\b", re.I), "sweat": re.compile(r"\bcool(?:s|ed)? (?:down|off)\b", re.I),
        "wet": re.compile(r"\b(?:dries|dried|dry again|towel\w*)\b", re.I),
        "fume": re.compile(r"\b(?:cools?|cooled|calms?|calmed) (?:\w+ )?(?:down|off)\b|\b(?:smoke|steam) (?:stops|is gone|clears)\b", re.I)}
COLD = re.compile(r"\b(?:cold|freez\w*|froze\w*|ice|icy|snow\w*|frost\w*|chill\w*|winter|january|december|heating|heater|thermostat|fridge|freezer|degrees|blankets?|coat)\b", re.I)
GETS_UP = re.compile(r"\b(?:stand\w*|stood|gets? up|got up|jump\w*|leap\w*|r[ua]n\w*|walk\w*|ris(?:e|es)|rose|go|goes|went|storm\w*|leav\w*|left|chas\w*)\b", re.I)
KNEELS = re.compile(r"(?<!bouncing )(?<!bounces )(?<!bounce )(?<!wobbles )(?<!wobbling )(?<!hopping )\b(?:on|to|onto) (?P<whose>your|his|her|their|both) (?:hands and )?knees\b", re.I)
DROPS = re.compile(r"\b(?:drop|fall|fell|sink|sank|go|goes|went|get|got|collaps|crash|slump)\w*(?: \w+){0,2} (?:to|on|onto) (?:your|his|her|their|both) (?:hands and )?knees\b", re.I)      # it happens now, and that is what's to be seen
RUNS_DOWN = re.compile(r"\b(?:cake|frosting|icing|cream|sauce|syrup|sweat|tears?|water|rain|milk|snot|nose|makeup|mascara|paint|glue|soup|gravy|ketchup|mustard|it)(?: (?:is|are|was|just|still|slowly))* (?:runs?|running|ran|drips?|dripping) (?:down|off|into|from)\b", re.I)
UPPER = ("wave", "arms up", "panic", "scream", "pour", "hold", "raise", "point", "facepalm", "shrug", "call", "announce", "cry", "laugh", "think", "nod", "shake head", "type", "cut", "eat", "swat", "throw", "drop", "look around", "reach", "stand", "hips", "knock",
         "shiver", "wipe sweat", "fan")                             # gestures that leave the legs alone, as in blender_worker.UPPER
STILL = ("stand", "hold", "hips", "look around", "carry", "kneel", "hug", "sit")      # says nothing about the legs: somebody on their knees stays there
FACES = ("gasp", "give up", "refuse", "wait", "listen", "present", "startle", "disbelief", "double take", "fret", "nod", "hold")      # the same, but only the face of it is left (cartoon 37: he gasped on his knees and was standing for the rest of the story)
IN_PLACE = ("hide", "scratch", "shake", "drop", "pat", "rub", "wipe", "feel", "poke", "tap", "clutch", "snap", "kiss", "offer", "stroke")      # actions somebody on their knees does without getting up


SMOKES = re.compile(r"\b(?P<whose>your|his|her|their|gus's|wife's|[a-z]+'s)(?: (?!head|hair|ears?)[a-z]+){0,2} (?:head|hair|ears?|scalp) (?:(?!on |in |into )\w+ ){0,3}(?:smok|steam|fum)(?:es?|ing|s)\b|"
                    r"\b(?:smok\w*|steam\w*|fumes) (?:\w+ ){0,3}(?:off|from|out of|of) (?:the )?(?:top of )?(?P<off>your|his|her|their|[a-z]+'s) (?:\w+ )?(?:head|hair|ears?|scalp)\b|"
                    r"\b(?P<hot>your|his|her|their|[a-z]+'s) (?:\w+ )?(?:smoking|steaming) (?:head|hair|ears)\b", re.I)


def fuming(x):
    """Whose head smokes in this shot: the word before the head says it. "Your wife sets a pan on your smoking head" is his, not hers (cartoon 82, shot 20)."""
    from builder import openhand
    here = [c["who"] for c in x["cast"]]
    for text, doers in ((x.get("say"), False), (x.get("deed"), True), (x.get("touch"), True)):
        m = SMOKES.search(str(text or ""))
        if not m:
            continue
        whose = (m["whose"] or m["off"] or m["hot"]).lower()
        if whose == "your":
            return "gus" if "gus" in here else None
        if whose.endswith("'s"):
            return next((w for w in here if re.fullmatch(openhand.NAMES.get(w, re.escape(w)), whose[:-2], re.I)), None)
        return x["doer"] if doers and x.get("doer") in here else here[0] if len(here) == 1 else next((w for w in here if w != "gus" and (w == "wife") == (whose == "her")), None)
    return None


def heads_smoke(scenes):
    """The scenes with "fume" on whoever's head smokes, until it ends; the cloud the plan put in the air for it is gone: it hung in the next room too (cartoon 82, shot 8)."""
    who = None
    for s in scenes:
        for x in s["shots"]:
            if ENDS["fume"].search(x.get("say") or ""):
                who = None
            now = fuming(x)
            who = now or who
            if not who:
                continue
            if now:
                for c in x["cast"]:
                    if c["who"] == now:
                        c["body"] = [*tidy(c.get("body")), "fume"][-2:]
            x["things"] = [t for t in x["things"] if t["kind"] != "smoke"]
            if any(a["do"] == "pour" and a.get("to") == who and a.get("what") in ("bucket", "glass", "bottle") for a in x.get("action") or []):
                who = None                                          # put out (and carry() lets go of it too)
    return scenes


def tidy(v):
    """A plan's "body": a list of states, at most two."""
    v = [v] if isinstance(v, str) else v if isinstance(v, (list, tuple, dict)) else []
    same = {"shivering": "shiver", "cold": "shiver", "freezing": "shiver", "sweating": "sweat", "hot": "sweat", "soaked": "wet", "trembling": "tremble", "shaking": "tremble", "sobbing": "sob", "crying": "sob"}
    got = [same.get(str(k).lower().strip(), str(k).lower().strip()) for k in v]
    return list(dict.fromkeys(k for k in got if k in STATES))[:2]


def menu():
    """For the planner."""
    return ("\nBODY: \"body\" of somebody in the cast is what their body goes through while they do anything else, at most two: " + "; ".join(f"{k} ({v})" for k, v in STATES.items()) +
            ". It lasts by itself through the later shots until the words end it, so say it once, where it starts, also when nobody talks about it: whoever stands in the snow without a coat shivers. Somebody on their knees stays there until they get up.")


def told(say, cast, before=""):
    """{who: [states]}: what the words say about somebody's body."""
    from builder import acting
    out = {}
    for state, rx in SAYS.items():
        m = rx.search(say)
        if not m or acting.NOT.search(say[:m.start()]) or re.search(r"\b(?:nobody|whoever|no one)\b[^,.]*$", say[:m.end()], re.I):
            continue
        near = [(h.end(), k) for k, r in acting._names().items() for h in r.finditer((before + " " + say[:m.end()])[-90:]) if k in cast]
        her = [k for k in cast if k == "wife"] if re.search(r"\b(?:her|she)\b", say[:m.end()], re.I) else []
        who = her[0] if her else max(near)[1] if near else "gus" if "gus" in cast and re.search(r"\b(?:you|your)\b", say, re.I) else cast[0] if len(cast) == 1 else None
        if who:
            out.setdefault(who, []).append(state)
    return out


def _soaked(x):
    """Who gets wet in this shot."""
    return {a.get("to") if a["do"] == "pour" else a.get("who") for a in x.get("action") or [] if a["do"] == "pour" and a.get("what") in ("glass", "bucket", "bottle") or a["do"] in ("lie", "sit") and a.get("to") == "bathtub"} | {a.get("to") for a in x.get("action") or [] if a["do"] == "lay" and a.get("what") == "bathtub"}


def pictured(x, who):
    """The picture has them on their knees, and nobody gets up in it."""
    from builder import openhand
    pic, name = f"{x.get('shows') or ''} {x.get('touch') or ''}", openhand.NAMES.get(who, re.escape(who))
    return bool(re.search(rf"\bkneeling (?:{name})\b|\b(?:{name}) (?:still |is still |is )?kneel(?:s|ing)\b", pic, re.I)) and not re.search(r"\b(?:stands? up|gets? up|(?:gets?|climbs?|rises?) (?:back )?to (?:his|her) feet)\b", pic, re.I)


def _kneeler(x, say, here):
    """Who the words, or what the story says happens here, put on their knees."""
    for text in (say, x.get("deed") or ""):
        m = KNEELS.search(text)
        if m and "gus" in here and (m["whose"].lower() == "your" or len(here) == 1):
            return "gus"
        if m and x.get("doer") in here:
            return x["doer"]
        if m and len(here) == 1:
            return here[0]
    return None


def carry(scenes):
    """See the top. A memory or something imagined changes nothing in what comes after."""
    from builder import stage
    out, state, knees, before = [], {}, set(), ""
    for s in scenes:
        real = (copy.deepcopy(state), set(knees)) if stage.aside(s) else None
        state, knees, shots = {} if real else {w: {k: v for k, v in b.items() if k in KEPT} for w, b in state.items()}, set() if real else knees, []
        for x in s["shots"]:
            say = x.get("say") or ""
            if stage.LATER.search(say):
                state, knees = {}, set()
            for k, rx in ENDS.items():
                if rx.search(say):
                    for b in state.values():
                        b.pop(k, None)
            here, cast = [c["who"] for c in x["cast"]], []
            said = told(say, here, before)
            busy = {n for a in x.get("action") or [] if a["do"] not in IN_PLACE for n in (a.get("who"), a.get("to"))}
            for c in x["cast"]:
                who, mine = c["who"], state.setdefault(c["who"], {})
                planned = tidy(c.get("body"))
                now = planned + [k for k in said.get(who, []) if not (AGAINST.get(k) in mine)]      # "that's how you sweat" doesn't warm up somebody who freezes: only the plan does
                now += ["shiver"] if "shiver" in (c["does"], (c.get("next") or {}).get("does")) and "shiver" not in now else []
                if len(here) == 1 and "shiver" not in now and SAYS["shiver"].search(x.get("shows") or "") and "sweat" not in mine:      # only the picture's own words say it: he slept snugly on a bed of ice (scoreboard 12, cartoon 33, shot 42)
                    now.append("shiver")
                if "shiver" in now and "shiver" not in planned and "shiver" not in mine and c.get("mood") in ("scared", "worried", "shocked", "scream") and not COLD.search(f"{s.get('say') or ''} {say} {x.get('shows') or ''}"):
                    now = [k for k in now if k not in ("shiver", "tremble")] + ["tremble"]      # he shivers with fear: no blue nose and no snowflakes (cartoon 77, shot 19)
                for k in now:
                    mine.pop(AGAINST.get(k), None)
                body = {**mine, **{k: 1.0 for k in now}}
                mine.update({k: LATER for k in body})
                if not {"sob", "tremble"} & set(now):               # these pass
                    for k in ("sob", "tremble"):
                        body.pop(k, None), mine.pop(k, None)
                then = (c.get("next") or {}).get("does")
                c = dict(c, body=body) if body else {k: v for k, v in c.items() if k != "body"}
                if c["does"] == "run" and RUNS_DOWN.search(say) and not re.search(r"\b(?:you|he|she|they|gus) (?:\w+ )?(?:runs?|ran)\b", say, re.I):
                    c = dict(c, does="stand")                       # the cake runs down his face, not he down the street (cartoon 45, shot 36)
                down = who in knees
                if who == _kneeler(x, say, here) and c["does"] in (*STILL, *UPPER):      # "you confess on your knees" (cartoon 45, shot 37): the plan only had him scream
                    knees.add(who)
                shown = pictured(x, who) and who not in busy and c["does"] in (*STILL, *UPPER, *FACES) and then not in ("stand up", *stage.GOES, *stage.FLAT)
                if shown:
                    down = down or not DROPS.search(f"{say} {x.get('deed') or ''} {x.get('shows') or ''}")      # from the start: the picture says so
                    knees.add(who)
                if who in knees and not shown and (GETS_UP.search(say) and who == "gus" or who in busy or c["does"] not in (*STILL, *UPPER, *FACES) or then in ("stand up", *stage.GOES, *stage.FLAT)):
                    knees.discard(who)
                now_down = not down and c["does"] == "stand" and (then == "to the knees" or DROPS.search(f"{x.get('deed') or ''}"))      # he was down there from the first picture on and stood up at the end: the story had it the other way round (cartoon 72, shot 35)
                if who in knees and now_down:
                    c = dict(c, does="kneel", next=None)
                if who in knees and c["does"] != "kneel":
                    c = dict(c, does="kneel", next=c.get("next") if then in UPPER and then != "stand" else {"does": c["does"], "mood": None, "word": ""} if c["does"] in UPPER and c["does"] != "stand" else None)
                if who in knees and not now_down and (down or not DROPS.search(f"{say} {x.get('deed') or ''}")):      # "you drop to your knees" had him down there already (cartoon 37, shot 30)
                    c["knelt"] = True
                if who not in busy and (("kneel" in (c["does"], then) or any(a["do"] == "stroke" and a.get("who") == who for a in x.get("action") or [])) and then not in ("stand up", *stage.GOES, *stage.FLAT)):
                    knees.add(who)
                cast.append(c)
            for who in _soaked(x):
                if who:
                    state.get(who, {}).pop("fume", None)            # that puts it out
                    state.setdefault(who, {})["wet"] = .8
            shots.append(dict(x, cast=cast))
            before = (before + " " + say)[-60:]
        out.append(dict(s, shots=shots))
        if real:
            state, knees = real
    return out
