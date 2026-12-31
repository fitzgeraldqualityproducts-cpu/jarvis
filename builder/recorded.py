"""Movements of real bodies for the cartoon people: collapsing, limping, marching. Somebody who collapses really sinks down and stays there, which a few hand-written poses never showed.

They were made once with NVIDIA's Kimodo (it turns a sentence into the movement of a body), fitted to the round bodies of blender_worker.py and looked at one by one. They are small files
in builder/motions, so nothing has to be installed or worked out here (Connor, 2026-12-27). Where they come from and on what terms: builder/motions/README.md.

To a script a movement is one more action, beside stage.DOES and what Jarvis taught himself (stage.learned). Kimodo knows only one body and none of the things around it, so these are never used
while somebody touches a thing or a person, on a ladder, in bed or in space: there the plain gesture does it (instead())."""
import re

# name: what it looks like, "like" = the plain gestures it can stand for (the first one takes its place where it can't be used), "flat" = ends up on the floor, "floor" = begins there,
# "goes" = gets somewhere, "turn" = from which side it's seen when they face us, "lands" = when the body hits the floor, in seconds, "words" = what a story calls it
MOVES = {
    "collapse": {"about": "worn out, sinks down backwards and lies flat on the back", "like": ["fall"], "flat": True, "turn": 55, "lands": 1.2, "words": r"collaps\w*"},
    "faint": {"about": "hand on the forehead, knees give way, ends as a heap on the floor", "like": ["fall"], "flat": True, "turn": 55, "lands": 1.3, "words": r"(?:faint|faints|fainted|fainting|passes out|passed out)"},
    "get up": {"about": "begins flat on the back on the floor, sits up and gets to the feet", "like": ["stand up"], "floor": True, "turn": 55},
    "limp": {"about": "walks with a hurt leg, a hand on it", "like": ["walk"], "goes": True, "turn": 55, "words": r"limp(?:s|ed|ing)?"},
    "zombie walk": {"about": "stiff legs, both arms out in front, half asleep", "like": ["walk"], "goes": True, "turn": 45, "words": r"like a zombie|sleepwalk\w*"},
    "stagger": {"about": "walks unsteadily, dizzy or worn out", "like": ["stumble", "walk"], "goes": True, "turn": 55, "words": r"stagger\w*|wobbl(?:es|ed|ing) (?:in|out|over|away|home)"},
    "shuffle": {"about": "bent over, tiny slow steps, like a very old or very tired man", "like": ["walk"], "goes": True, "turn": 55, "words": r"shuffl(?:es|ed|ing)|hobbl(?:es|ed|ing)"},
    "strut": {"about": "walks with big proud steps, chest out", "like": ["walk"], "goes": True, "turn": 55, "words": r"strut\w*|swagger\w*"},
    "punch": {"about": "a boxer: fists up, one punch straight ahead at something, stays on guard; a fist up in the air for joy is victory", "like": ["swat"], "turn": 45},
    "victory": {"about": "a little jump, both fists pumped in the air: they won", "like": ["cheer"], "words": r"(?:punch|pump|throw|thrust|rais)(?:es|e|s)? (?:\w+ ){0,3}fists? (?:up|high|in|into|over)"},
    "groove": {"about": "a loose hip hop dance", "like": ["dance"]},
    "air guitar": {"about": "legs wide, plays a guitar that isn't there", "like": ["dance"], "words": r"air guitar"},
    "bow": {"about": "a deep theatrical bow, one arm swept out behind", "like": ["nod"], "turn": 20, "words": r"(?:takes?|took) a (?:deep |big |little )?bow"},
    "startle": {"about": "jumps in fright, backs off with both hands up", "like": ["gasp"], "turn": 25},
    "flex": {"about": "shows off the muscles of one arm", "like": ["hips"], "words": r"flex(?:es|ed|ing)?"},
    "mope": {"about": "walks slowly with the head down and the arms hanging", "like": ["walk"], "goes": True, "turn": 45, "words": r"mop(?:es|ed|ing) (?:around|about|off|home|away)|trudg(?:es|ed|ing)"},
    "belly laugh": {"about": "holds the belly with both hands and shakes with laughter", "like": ["laugh"]},
    "to the knees": {"about": "drops to the knees, both arms up in despair: nooo", "like": ["kneel"], "turn": 35, "words": r"(?:falls?|fell|drops?|dropped|sinks?|sank) to (?:your|his|her|their|my) knees"},
}


# Drawn by poses and not by the recording: with both forearms up in front of the eyes nobody saw who was frightened (scoreboard 7: cartoon 33 shot 19, 37 shots 14 and 28, 38 shot 9). The arms fly out beside the body.
DRAWN = {
    "startle": {"loop": 0, "poses": [{"at": 0, "left_arm": {"out": 14, "bend": 20}, "right_arm": {"out": 14, "bend": 20}, "head": {"nod": 4}},
                                     {"at": .14, "left_arm": {"out": 74, "bend": 40}, "right_arm": {"out": 74, "bend": 40}, "left_leg": {"out": 16}, "right_leg": {"out": 16}, "body": {"lean": -12}, "head": {"nod": -8}, "whole": {"jump": .12}},
                                     {"at": .32, "left_arm": {"out": 62, "bend": 66}, "right_arm": {"out": 62, "bend": 66}, "left_leg": {"out": 10}, "right_leg": {"out": 10}, "body": {"lean": -16}, "head": {"nod": -2}, "whole": {"jump": 0}},
                                     {"at": .9, "left_arm": {"out": 56, "bend": 70}, "right_arm": {"out": 56, "bend": 70}, "body": {"lean": -13}, "head": {"nod": 2}}]},
    # the recording threw the head back until the face was gone, and had the arms down again before the shot was over (scoreboard 8, cartoon 38, shot 38)
    "victory": {"loop": 0, "poses": [{"at": 0, "left_arm": {"out": 20, "bend": 60}, "right_arm": {"out": 20, "bend": 60}, "left_leg": {"forward": 16, "bend": 34}, "right_leg": {"forward": 16, "bend": 34}, "body": {"lean": 12}, "head": {"nod": 8}},
                                     {"at": .26, "left_arm": {"out": 158, "bend": 8}, "right_arm": {"out": 158, "bend": 8}, "left_leg": {"out": 14, "forward": 0, "bend": 0}, "right_leg": {"out": 14, "forward": 0, "bend": 0}, "body": {"lean": -8}, "head": {"nod": -6}, "whole": {"jump": .2}},
                                     *({"at": round(.46 + .34 * k + d, 2), "left_arm": {"out": a, "bend": 100 - a * .58}, "right_arm": {"out": a, "bend": 100 - a * .58}, "body": {"lean": -8}, "head": {"nod": -4}, "whole": {"jump": 0}} for k in range(6) for d, a in ((0, 118), (.17, 158)))]},
}


def on():
    from builder import options
    return bool(options.all()["body_moves"])


def every():
    """{name: recipe} for the drawing step, in the form of a learned action."""
    return {k: {"about": m["about"], **(DRAWN.get(k) or {"recorded": k.replace(" ", "_")}), "body": True, **{f: True for f in ("flat", "goes", "floor") if m.get(f)}} for k, m in MOVES.items()}


def instead(does):
    """The plain gesture in place of a movement; anything else stays what it is."""
    return MOVES[does]["like"][0] if does in MOVES else does


def plain(c):
    """Somebody from a shot plan, with plain gestures only."""
    then = c.get("next")
    return dict(c, does=instead(c["does"]), next=dict(then, does=instead(then["does"])) if then else then)


def gestures(does):
    """What it counts as when the picture is held against the words."""
    return {does, *MOVES[does]["like"]} if does in MOVES else {does}


def flat(does):
    return bool(MOVES.get(does, {}).get("flat"))


def floor(does):
    """It ends or begins down there."""
    return flat(does) or bool(MOVES.get(does, {}).get("floor"))


def side(all_of_it):
    """From how far to the side it's seen, or 0 when it doesn't matter."""
    return next((MOVES[d]["turn"] for d in all_of_it if MOVES.get(d, {}).get("turn")), 0)


def menu():
    """The lines for the planner's lists."""
    return "\nWHOLE BODY MOVES, just as good as ACTIONS and used in the same way (\"does\", or \"then\"), for one person who touches nothing: " + "; ".join(f"{k} ({m['about']})" for k, m in MOVES.items()) + "." if on() else ""


def verbs():
    """[(words, (the movement, the plain gestures that show it too))], in the form of acting.VERBS."""
    return [(re.compile(rf"\b({m['words']})\b", re.I), (k, *m["like"])) for k, m in MOVES.items() if m.get("words") and on()]
