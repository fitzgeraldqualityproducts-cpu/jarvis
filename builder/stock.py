"""The everyday movements stories keep asking for and nobody could do: demanding with an open hand, presenting, telling somebody off, giving up, refusing, a double take.

Two more were tried and left out because they didn't read: both hands on top of the head (they vanish behind it) and a dance of joy (the fists cover the face).

In cartoons 57 and 59 to 62 the stories told 162 actions and 100 weren't shown. 38 of the 100 were one body moving by itself: "holds his open palm out under Gus's nose", "sweeps one arm out toward
the empty doorway", "lets her shoulders fall and shakes her head", "hops from foot to foot". There was no movement of that name, so the nearest gesture was drawn, and that was a wave or a pat
(Connor, 2026-12-30: a list of the common movements, if it helps cartoons get made by themselves with few errors).

Each one here is plain numbers, in the form of an action Jarvis learned himself (artist.py: poses in seconds), so the drawing step needs no new code. Each was drawn alone and looked at before it
came on the list. TRIED is the same look at the movements that were there already: which ones a stranger names at once, and which ones only read with a thing or a person.
`python -m builder.stock <folder>` draws them all again, six pictures each, without a Claude call."""
import re

# name: about (for the planner), like = the plain gestures it counts as and that stand in for it, words = what a story calls it, loop + poses = artist.py's action
MOVES = {
    "demand": {"about": "holds one hand out, palm up, and jerks it: give it here, pay up", "like": ["reach"], "words": r"(?:holds?|sticks?|thrusts?|puts?) out (?:a|an|his|her|your|one|the)(?: \w+)? (?:palm|hand)\b|(?:palm|hand) out\b|demand(?:s|ed|ing)\b",
               "loop": .7, "poses": [{"at": 0, "right_arm": {"forward": 48, "out": 84, "bend": 0}, "left_arm": {"out": 34, "bend": 80}, "body": {"lean": 16, "twist": -18}, "head": {"nod": -6, "turn": -22}},
                                     {"at": .35, "right_arm": {"forward": 40, "out": 74, "bend": 30}, "body": {"lean": 8, "twist": -18}}]},
    "present": {"about": "sweeps one arm wide out to the side, ta-da: here it is, here he comes", "like": ["point", "announce"], "words": r"ta-?da+\b|with a flourish",
                "loop": 0, "poses": [{"at": 0, "right_arm": {"forward": 40, "fold": 70, "bend": 60}, "body": {"tilt": 6}},
                                     {"at": .45, "right_arm": {"forward": 10, "out": 100, "bend": 6, "fold": 0}, "left_arm": {"out": 28, "bend": 100, "fold": 40}, "body": {"tilt": -12, "twist": -14}, "head": {"turn": -30, "tilt": -8}},
                                     {"at": 1.1, "right_arm": {"out": 108, "bend": 0}, "body": {"tilt": -14, "twist": -14}}]},
    "tell off": {"about": "leans in and jabs one arm out at somebody, again and again, giving them hell", "like": ["point", "scream"], "words": r"tells? (?:\w+ ){1,2}off\b|scolds?\b|chews? (?:\w+ ){1,2}out\b|gives? (?:\w+ ){1,2}hell\b",
                 "loop": .5, "poses": [{"at": 0, "right_arm": {"forward": 20, "out": 112, "bend": 0}, "left_arm": {"out": 46, "bend": 100}, "body": {"lean": 12, "tilt": -12}, "head": {"turn": -40, "nod": 8}},
                                       {"at": .25, "right_arm": {"forward": 30, "out": 96, "bend": 60}, "body": {"lean": 8, "tilt": -4}, "head": {"turn": -40, "nod": -4}}]},
    "give up": {"about": "the shoulders drop, the arms hang, the head sinks and shakes slowly: beaten", "like": ["shake head", "shrug"], "words": r"gives? up\b|shoulders (?:fall|drop|sag|slump)\w*|slump(?:s|ed|ing)\b",
                "loop": 0, "poses": [{"at": 0, "left_arm": {"out": 40, "bend": 60}, "right_arm": {"out": 40, "bend": 60}, "head": {"nod": -12}},
                                     {"at": .5, "left_arm": {"out": 4, "bend": 0, "forward": 14}, "right_arm": {"out": 4, "bend": 0, "forward": 14}, "body": {"lean": 15}, "head": {"nod": 20, "turn": 0}},
                                     {"at": .95, "head": {"nod": 20, "turn": 36}}, {"at": 1.4, "head": {"nod": 22, "turn": -36}}, {"at": 1.85, "head": {"nod": 22, "turn": 32}}, {"at": 2.3, "head": {"nod": 24, "turn": 0}}]},
    "refuse": {"about": "crosses both arms in front and shakes the head hard: no, never", "like": ["shake head"], "words": r"refus(?:es|ed|ing)\b|crosses (?:his|her|your|their) arms",
               "loop": .56, "poses": [{"at": 0, "left_arm": {"forward": 42, "out": -8, "bend": 14, "fold": 104}, "right_arm": {"forward": 30, "out": -8, "bend": 14, "fold": 96}, "body": {"lean": -8}, "head": {"turn": 44, "nod": -6}},
                                      {"at": .28, "head": {"turn": -44, "nod": -6}}]},
    "hop": {"about": "hops from one foot to the other with the knees together and the hands pressed to the lap: has to pee, or the floor is hot", "like": ["jump", "dance"], "body": True,
            "words": r"hop(?:s|ped|ping)?\b|pee dance|from foot to foot|from one foot to the other",
            "loop": .5, "poses": [{"at": 0, "left_arm": {"forward": 24, "fold": 62, "bend": 36}, "right_arm": {"forward": 24, "fold": 62, "bend": 36}, "body": {"lean": 16, "tilt": 10}, "left_leg": {"forward": 34, "bend": 80, "out": -8}, "right_leg": {"forward": 0, "bend": 8, "out": -8},
                                   "whole": {"jump": .1, "side": .07}, "head": {"tilt": -8}},
                                  {"at": .25, "body": {"lean": 16, "tilt": -10}, "left_leg": {"forward": 0, "bend": 8, "out": -8}, "right_leg": {"forward": 34, "bend": 80, "out": -8}, "whole": {"jump": .1, "side": -.07}, "head": {"tilt": 8}}]},
    "fret": {"about": "both fists at the mouth, rocking from side to side: worried sick, biting the nails", "like": ["think", "gasp"], "words": r"bit(?:es|ing) (?:his|her|your|their) (?:finger)?nails|frets?\b|worried sick|wrings? (?:his|her|your|their) hands",
             "loop": .8, "poses": [{"at": 0, "left_arm": {"forward": 128, "out": 52, "bend": 92}, "right_arm": {"forward": 128, "out": 52, "bend": 92}, "body": {"tilt": 10, "lean": 4}, "head": {"tilt": 8, "nod": -8}},
                                   {"at": .4, "body": {"tilt": -10, "lean": 4}, "head": {"tilt": -8, "nod": -8}}]},
    "wait": {"about": "arms crossed, one foot tapping, the head tilted: well? I'm waiting", "like": ["hips", "stand"], "body": True, "words": r"taps? (?:his|her|your|a|one) foot|waits? impatient\w*|arms crossed",
             "loop": .44, "poses": [{"at": 0, "left_arm": {"forward": 38, "bend": 16, "fold": 112}, "right_arm": {"forward": 30, "bend": 16, "fold": 112}, "body": {"lean": -2, "tilt": 6}, "head": {"tilt": 12}, "right_leg": {"forward": 5, "out": 12, "bend": 0}},      # the foot comes down between the taps: held out the whole time it was standing on one leg (cartoon 64, shot 23)
                                    {"at": .22, "right_leg": {"forward": 16, "out": 12, "bend": 16}}]},
    "check watch": {"about": "brings a wrist up in front of the face and stares at it, then looks up shocked: it's late", "like": ["gasp", "think"], "words": r"(?:checks?|looks? at|glances? at|taps?) (?:his|her|your|the|a) (?:wrist ?)?watch\b",
                    "loop": 0, "poses": [{"at": 0, "left_arm": {"out": 10}},
                                         {"at": .4, "left_arm": {"forward": 96, "out": 0, "bend": 24, "fold": 96}, "head": {"nod": 14, "turn": 12}, "body": {"lean": 6}},      # up in front of the eyes: at the chest it was an arm across the chest (cartoon 73, shot 22)
                                         {"at": 1.3, "left_arm": {"forward": 96, "bend": 24, "fold": 96}, "head": {"nod": 16, "turn": 12}},
                                         {"at": 1.6, "left_arm": {"forward": 50, "bend": 30, "fold": 70}, "head": {"nod": -16, "turn": 0}, "body": {"lean": -8}}]},
    "listen": {"about": "cups a hand behind one ear and leans that way, listening hard", "like": ["think", "look around"], "words": r"listens? (?:hard|in|at|closely|through)\b|cups? (?:a|his|her|your) (?:hand|ear)\b|(?:his|her|your|an) ear (?:to|against)\b",
               "loop": 0, "poses": [{"at": 0, "right_arm": {"out": 20}},
                                    {"at": .4, "right_arm": {"forward": 118, "out": 64, "bend": 112}, "body": {"tilt": -14}, "head": {"tilt": -12, "turn": 30}},
                                    {"at": 1.2, "body": {"tilt": -18}, "head": {"tilt": -14, "turn": 36}}]},
    "this big": {"about": "spreads both arms as wide as they go: this big, this much, all of it", "like": ["shrug", "announce"], "words": r"this (?:big|much|wide|long)\b|spreads? (?:his|her|your|both) arms",
                 "loop": 0, "poses": [{"at": 0, "left_arm": {"forward": 60, "bend": 60, "fold": 40}, "right_arm": {"forward": 60, "bend": 60, "fold": 40}},
                                      {"at": .4, "left_arm": {"forward": 0, "out": 100, "bend": 0, "fold": 0}, "right_arm": {"forward": 0, "out": 100, "bend": 0, "fold": 0}, "body": {"lean": -10}, "head": {"nod": -10}},
                                      {"at": .8, "left_arm": {"out": 92}, "right_arm": {"out": 92}}, {"at": 1.2, "left_arm": {"out": 104}, "right_arm": {"out": 104}}]},
    "double take": {"about": "looks away, then the head snaps back and the whole body jolts: wait, WHAT", "like": ["gasp", "look around"], "body": True, "words": r"double[- ]take|does a take",
                    "loop": 0, "poses": [{"at": 0, "head": {"turn": 0}},
                                         {"at": .35, "head": {"turn": 62, "nod": 6}, "body": {"twist": 24}},
                                         {"at": .9, "head": {"turn": 62, "nod": 6}, "body": {"twist": 24}},
                                         {"at": 1.05, "head": {"turn": -8, "nod": -14}, "body": {"twist": 0, "lean": -16}, "left_arm": {"out": 62, "bend": 70}, "right_arm": {"out": 62, "bend": 70}, "whole": {"jump": .12}},
                                         {"at": 1.25, "head": {"turn": 0, "nod": 12}, "body": {"lean": 20}, "left_arm": {"out": 46, "bend": 30}, "right_arm": {"out": 46, "bend": 30}, "whole": {"jump": 0}}]},
    "tantrum": {"about": "jumps up and down on the spot and beats both fists down: a full tantrum", "like": ["stomp", "scream"], "body": True, "words": r"tantrum|throws? a fit|jumps? up and down",
                "loop": .4, "poses": [{"at": 0, "left_arm": {"forward": 120, "out": 30, "bend": 100}, "right_arm": {"forward": 120, "out": 30, "bend": 100}, "left_leg": {"forward": 30, "bend": 70, "out": 10}, "right_leg": {"forward": 30, "bend": 70, "out": 10},
                                       "whole": {"jump": .22}, "body": {"lean": -6}, "head": {"nod": -12}},
                                      {"at": .2, "left_arm": {"forward": 20, "out": 34, "bend": 20}, "right_arm": {"forward": 20, "out": 34, "bend": 20}, "left_leg": {"forward": 0, "bend": 0, "out": 12}, "right_leg": {"forward": 0, "bend": 0, "out": 12},
                                       "whole": {"jump": 0}, "body": {"lean": 16}, "head": {"nod": 14}}]},
    "yawn": {"about": "one arm stretched up high, the other hand beside the wide open mouth: a huge yawn", "like": ["raise", "stand"], "words": r"yawn(?:s|ed|ing)?\b",
             "loop": 0, "poses": [{"at": 0, "left_arm": {"forward": 0, "out": 40, "bend": 30}, "right_arm": {"forward": 60, "bend": 90, "fold": 30}},      # one arm stretched up, the other hand beside the open mouth: both arms in the air was a cheer (scoreboards 7 and 8, cartoon 37, shot 13)
                                  {"at": .45, "left_arm": {"forward": 0, "out": 150, "bend": 14}, "right_arm": {"forward": 62, "out": 34, "bend": 128, "fold": 0}, "body": {"lean": -9, "tilt": 10}, "head": {"nod": -10, "tilt": -6}},
                                  {"at": 1.7, "left_arm": {"forward": 0, "out": 162, "bend": 4}, "right_arm": {"forward": 62, "out": 34, "bend": 128, "fold": 0}, "body": {"lean": -12, "tilt": 13}, "head": {"nod": -12, "tilt": -6}},
                                  {"at": 2.4, "left_arm": {"forward": 20, "out": 20, "bend": 20}, "right_arm": {"forward": 20, "out": 20, "bend": 20}, "body": {"lean": 4}, "head": {"nod": 6}}]},
    "head snap": {"about": "a sound: the head snaps round to one side and freezes there, eyes huge, the body doesn't move", "like": ["gasp", "look around"], "exact": ["startle", "gasp", "stand", "sit", "look around"], "head": True,
                  "words": r"(?:jerks?|snaps?|whips?) (?:his|her|your|their) head (?:round|around|up|toward|towards|to)\b|head (?:jerks?|snaps?|whips?) (?:round|around|up|toward|towards|to)\b",
                  "loop": 0, "poses": [{"at": 0, "head": {"turn": 0, "nod": 6}},
                                       {"at": .12, "head": {"turn": 18, "nod": 8}, "body": {"twist": 0}},
                                       {"at": .24, "head": {"turn": -68, "nod": -12, "tilt": 6}, "body": {"twist": -16, "lean": -6}},
                                       {"at": .34, "head": {"turn": -60, "nod": -8, "tilt": 4}, "body": {"twist": -12, "lean": -4}},
                                       {"at": 2.0, "head": {"turn": -60, "nod": -8, "tilt": 4}, "body": {"twist": -12, "lean": -4}}]},
    "push down": {"about": "both palms push down through the air, again and again, at something far off: no, no, go back down", "like": ["swat", "panic"],
                  "words": r"(?:palms?|hands?) (?:push|press)\w* down|(?:push|press)\w* (?:both )?(?:his |her |your |their )?(?:palms?|hands?) down",
                  "loop": .7, "poses": [{"at": 0, "left_arm": {"forward": 70, "out": 38, "bend": 62}, "right_arm": {"forward": 70, "out": 38, "bend": 62}, "body": {"lean": -4}, "head": {"nod": -8}},
                                        {"at": .3, "left_arm": {"forward": 34, "out": 36, "bend": 6}, "right_arm": {"forward": 34, "out": 36, "bend": 6}, "body": {"lean": 12}, "head": {"nod": 6}},
                                        {"at": .45, "left_arm": {"forward": 32, "out": 36, "bend": 4}, "right_arm": {"forward": 32, "out": 36, "bend": 4}, "body": {"lean": 12}, "head": {"nod": 6}}]},
    "pocket buzz": {"about": "the phone goes off in the trouser pocket: the whole body jolts, then they stare down at their hip with a hand on the pocket", "like": ["gasp"], "body": True, "exact": ["startle", "gasp", "stand"],
                    "words": r"pocket (?:buzz|vibrat|rings?|ringing|goes off)\w*|(?:buzz|vibrat)\w* in (?:his|her|your|their|the) pocket|phone (?:buzz|vibrat)\w* in (?:his|her|your|their) (?:pocket|pants|trousers)",
                    "loop": 0, "poses": [{"at": 0, "left_arm": {"out": 10}, "right_arm": {"out": 10}},      # cartoon 72, shot 32: "His pocket buzzes" was arms spread wide, and nobody looked at a pocket
                                         {"at": .16, "whole": {"jump": .13}, "left_arm": {"out": 58, "bend": 80}, "right_arm": {"out": 58, "bend": 80}, "body": {"lean": -12}, "head": {"nod": -14}},
                                         {"at": .4, "whole": {"jump": 0}, "left_arm": {"out": 34, "bend": 50}, "right_arm": {"forward": 6, "out": 26, "bend": 74}, "body": {"lean": 6, "tilt": -12, "twist": -10}, "head": {"nod": 22, "turn": -38, "tilt": -8}},
                                         {"at": .7, "right_arm": {"forward": 10, "out": 22, "bend": 86}, "whole": {"side": -.03}}, {"at": .85, "right_arm": {"forward": 6, "out": 26, "bend": 74}, "whole": {"side": .03}},
                                         {"at": 1.0, "right_arm": {"forward": 10, "out": 22, "bend": 86}, "whole": {"side": -.03}}, {"at": 1.15, "right_arm": {"forward": 6, "out": 26, "bend": 74}, "whole": {"side": 0}},
                                         {"at": 2.0, "left_arm": {"out": 34, "bend": 50}, "body": {"lean": 7, "tilt": -12, "twist": -10}, "head": {"nod": 24, "turn": -38, "tilt": -8}}]},
    "back off": {"about": "both palms up in front of the chest, edging away sideways: easy now, not me", "like": ["gasp", "sneak"], "body": True, "words": r"backs? (?:off|away)\b|edges? away\b",
                 "loop": 0, "poses": [{"at": 0, "left_arm": {"forward": 34, "out": 40, "bend": 80}, "right_arm": {"forward": 34, "out": 40, "bend": 80}, "body": {"lean": -12}, "head": {"nod": -6}},
                                      {"at": .5, "whole": {"side": .1}, "left_leg": {"out": 26}, "body": {"lean": -14, "tilt": 6}},
                                      {"at": 1.0, "whole": {"side": .2}, "left_leg": {"out": 0}, "right_leg": {"out": -4}, "body": {"lean": -12, "tilt": 0}},
                                      {"at": 1.5, "whole": {"side": .3}, "left_leg": {"out": 26}, "body": {"lean": -14, "tilt": 6}},
                                      {"at": 2.0, "whole": {"side": .4}, "left_leg": {"out": 0}, "body": {"lean": -12, "tilt": 0}}]},
}

# The look at what was there already, each drawn alone in the living room, six pictures (2026-12-30). "clear" = a stranger names it at once; "needs" = only reads with the thing or person it's done to;
# "weak" = looks like something else by itself. The planner's list says so, and a weak one is only for a shot whose words name it.
TRIED = {
    "clear": ("stand", "wave", "panic", "hips", "raise", "walk", "run", "facepalm", "fall", "sit", "sleep", "jump", "cheer", "gasp", "look around", "turn", "reach", "shove", "cry", "laugh", "think", "kneel",
              "duck down", "trip", "stand up", "eat", "sneak", "crawl", "wipe sweat", "shrug", "swat", "call", "announce", "type", "collapse", "faint", "get up", "limp", "zombie walk", "shuffle", "strut",
              "punch", "victory", "startle", "belly laugh", "to the knees", "mope", "nod"),      # nod since it was made big (blender_worker.act)
    "needs": ("pour", "hold", "carry", "carried", "hug", "pull", "drop", "knock", "cut", "climb", "hang", "pick up", "throw", "fly"),
    "weak": {"point": "the arm goes out to the side at nothing; give it somebody or something to point at", "stumble": "reads as leaning", "dance": "arms straight out, no steps: use groove, or cheer",
             "kick": "looks like a step unless something is kicked", "stomp": "hardly lifts the feet: use tantrum", "fan": "only reads with a sweating or red face", "stagger": "reads as walking", "air guitar": "no guitar to see",
             "bow": "the head leaves a close picture: only in a wide one", "flex": "reads as a wave", "shake head": "small: use refuse or give up when it's the point"},
}


def on():
    from builder import options
    return bool(options.all()["body_moves"])


def every():
    """{name: recipe} for the drawing step, in the form of a learned action."""
    return {k: {"about": m["about"], "loop": m["loop"], "poses": m["poses"], "body": bool(m.get("body")), "with": ""} for k, m in MOVES.items()}


def instead(does):
    """The plain gesture in place of one of these; anything else stays what it is."""
    return MOVES[does]["like"][0] if does in MOVES else does


def exact(shot):
    """The shot with the movement its own words name, where the plan only took the plain gesture that stands in for it and the two don't
    look alike: a buzzing pocket planned as "startle" was a man throwing his arms out (cartoon 72, shot 32). Only when one person does it."""
    said = " ".join(str(shot.get(q) or "") for q in ("say", "deed", "shows"))
    for k, m in MOVES.items():
        if not m.get("exact") or not re.search(rf"\b(?:{m['words']})", said, re.I):
            continue
        does = [c for c in shot["cast"] if c["does"] in m["exact"]]
        if len(does) == 1 and (m.get("head") or not does[0].get("holds")) and not any(c["does"] == k for c in shot["cast"]):
            return dict(shot, cast=[dict(c, does=k) if c is does[0] else c for c in shot["cast"]])
    return shot


def plain(c):
    """Somebody from a shot plan, with plain gestures only."""
    then = c.get("next")
    return dict(c, does=instead(c["does"]), next=dict(then, does=instead(then["does"])) if then else then)


def gestures(does):
    """What it counts as when the picture is held against the words."""
    return {does, *MOVES[does]["like"]} if does in MOVES else {does}


def verbs():
    """[(words, (the movement, the plain gestures that show it too))], in the form of acting.VERBS."""
    return [(re.compile(rf"\b(?:{m['words']})", re.I), (k, *m["like"])) for k, m in MOVES.items() if on()]


def menu():
    """The lines for the planner's lists: the new movements, and what the look at the old ones found."""
    if not on():
        return ""
    weak = "; ".join(f"{k} ({why})" for k, why in TRIED["weak"].items())
    return ("\nEVERYDAY MOVES, used like ACTIONS (\"does\", or \"then\"), for one person who touches nothing. Each was drawn and looked at: " + "; ".join(f"{k} ({m['about']})" for k, m in MOVES.items()) + "."
            f"\nHOW THE ACTIONS READ ALONE, from test pictures of every one. Only with the thing or person they're done to: {', '.join(TRIED['needs'])}. Weak by themselves: {weak}. "
            "When a movement is the point of a shot, pick one that reads.")


# ------------------------------------------------------------------------------------------ looking at them again
def sheets(folder, names=None, who="gus", place="living_room", size=(180, 320), when=(.05, .25, .45, .65, .85, 1), seconds=2.6):
    """Draws each movement alone, a row of pictures each, eight rows to a sheet. Returns the sheets' paths. No Claude calls; Blender has to be installed."""
    from pathlib import Path
    from PIL import Image, ImageDraw
    from builder import blender, recorded, stage
    folder, (w, h) = Path(folder), size
    names = list(names or [*MOVES, *stage.DOES, *recorded.MOVES])
    shots = []
    for n in names:
        x = stage.tidy({"cast": [{"who": who, "spot": "middle", "does": n, "mood": "neutral"}], "things": [], "camera": {"shot": "medium", "move": "still", "on": who}}, place)
        x["say"] = "x"
        shots.append(stage.order(x, place, True, seconds, folder / "shots" / n.replace(" ", "_")))
    clips = blender.each(shots, lambda part: blender.run({"shots": part, "W": w, "H": h, "fps": 30, "engine": blender.engine(), "samples": 6, "bounces": 2, "only": list(when)}, blender.WORKER, 3000, strict=False))
    out = []
    for k in range(0, len(names), 8):
        part = names[k:k + 8]
        im = Image.new("RGB", (w * len(when), h * len(part)))
        d = ImageDraw.Draw(im)
        for j, n in enumerate(part):
            for i in range(len(when)):
                p = Path(shots[k + j]["out"]) / f"still{i}.jpg"
                if p.exists():
                    im.paste(Image.open(p), (i * w, j * h))
            d.rectangle((0, j * h, w, j * h + 14), fill="black")
            d.text((4, j * h + 1), n + ("" if clips[k + j]["ok"] else " COULDN'T BE DRAWN"), "yellow")
        out.append(folder / f"moves-{k // 8 + 1}.jpg")
        im.save(out[-1], quality=86)
    return out


if __name__ == "__main__":
    import sys
    for p in sheets(sys.argv[1] if len(sys.argv) > 1 else "stock-moves", sys.argv[2:] or None):
        print(p)
