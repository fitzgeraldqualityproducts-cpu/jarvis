"""Shows an action from beginning to end: who does what to which thing, step by step, with hands that really touch it.

The shot plan says it in one line ("action": gus attaches the notice to the door). Everything else is worked out here, with code and no Claude calls:
tidy()      only actions that can be shown, with everybody and everything they need in the picture
carry()     where every thing is, who has it and what state it's in, from shot to shot: a sign stays on its door, a smashed TV stays smashed
direct()    the choreography: steps with times, places for the hands, what the thing does, how the other person reacts, and a camera that sees it
plan()      the same in words, for the checks and for Claude's look at the pictures
judge()     what a rehearsal measured against the plan: was it touched, in the picture, big enough
The drawing step (choreograph() and act_out() in blender_worker.py) only follows orders: it knows nothing about signs or toilets."""
import copy
import math
import re

from builder import basics, bodies, moves, perform, relations

# action: (what it needs, how it's said, the older gestures that mean the same)
VERBS = {
    "pick up": ("what", "picks up", ("pick up", "reach")), "attach": ("what to", "sticks", ("swat", "reach")), "tear off": ("what", "tears off", ("pull", "reach")),
    "put": ("what to", "puts", ("reach", "drop")), "throw": ("what to", "throws", ("throw",)), "smash": ("to", "smashes", ("swat", "stomp")), "hit": ("to", "hits", ("swat",)),
    "kick": ("to", "kicks", ("kick",)), "push": ("to", "pushes", ("shove",)), "drag": ("to", "drags", ("pull", "carry")), "give": ("what to", "hands", ("reach", "hold")),
    "open": ("to", "opens", ("pull", "shove", "reach")), "close": ("to", "closes", ("shove", "pull")), "slam": ("to", "slams", ("shove", "pull")), "sit": ("to", "sits down on", ("sit",)),
    "lie": ("to", "lies down in", ("sleep", "sit")), "get stuck": ("to", "gets stuck in", ("panic", "climb", "crawl")), "pour": ("what to", "pours", ("pour",)),
    "press": ("to", "presses", ("point", "reach", "knock")), "explode": ("to", "explodes", ()),
    "drop": ("what", "drops", ("drop",)), "snap": ("what", "snaps in two", ("pull",)), "hide": ("what", "stuffs under their clothes:", ("hold", "hug")), "kiss": ("to", "kisses", ("hug", "eat")), "lean out": ("to", "leans out of", ("wave", "scream", "point")),
    "break through": ("to", "crashes through", ("run", "kick", "shove")), "pile on": ("to", "lands on top of", ("jump", "fall", "hug", "fly")),
    "run over": ("what to", "drives over", ("jump",)), "drive through": ("to", "comes crashing through", ("run", "drive", "point")), "land on": ("what to", "lands on", ("crawl", "duck down", "fall"))}
VERBS.update(relations.VERBS)
VERBS.update(perform.VERBS)
ALONE = ("explode", "run over", "land on", "drive through", *relations.ALONE)       # the thing does it, nobody has to
# what a thing measures: width, depth, height, and how high its middle is above its own origin
SIZES = {"notice": (.54, .02, .36, 0), "sign": (.56, .04, .84, .42), "paper": (.36, .02, .44, .16), "phone": (.08, .02, .15, 0), "remote": (.07, .03, .2, .03), "hammer": (.27, .13, .44, .07), "pan": (.27, .45, .05, .02),
         "bottle": (.09, .09, .35, .17), "glass": (.08, .08, .2, .1), "vase": (.25, .25, .37, .18), "pillow": (.52, .2, .36, .18), "bucket": (.25, .25, .22, .11), "cake": (.3, .3, .25, .12), "pizza": (.4, .4, .03, .02), "pizza slice": (.36, .04, .3, 0), "money": (.18, .1, .04, .02),
         "slipper": (.14, .32, .1, .03), "cookie": (.16, .16, .03, .01), "knife": (.03, .04, .3, .07), "duck": (.25, .3, .28, .14), "cat": (.3, .45, .45, .22), "dog": (.35, .5, .5, .25), "clock": (.28, .12, .36, .17),
         "cone": (.5, .5, .2, .1), "parcel": (.42, .34, .32, .16), "boxes": (.6, .5, .9, .45), "box wall": (1.3, .45, 1.75, .9), "pizza boxes": (.45, .45, .6, .3), "printer": (.8, .6, 1.0, .5), "tv": (1.15, .42, 1.16, .58), "toilet": (.5, .75, .85, .42), "bathtub": (1.9, .94, .6, .3),
         "chair": (.7, .7, 1.1, .5), "stool": (.42, .42, .55, .28), "couch": (2.0, .85, .9, .45), "bed": (2.05, 1.0, .9, .4), "toast": (.14, .05, .14, .07), "megaphone": (.25, .4, .25, 0), "ladder": (.5, .3, 2.0, 1.0),
         "door": (.94, .08, 2.06, 1.0), "window": (.98, .1, .82, 1.36), "wall": (2.0, .1, 2.2, 1.35), "screen": (.6, .1, .5, .2), "fridge": (.78, .72, 1.9, .95), "water cooler": (.36, .36, 1.45, .7), "table": (.92, .92, .39, .2), "counter": (1.8, .66, .92, .46),
         "car": (2.3, 1.06, 1.05, .5), "police car": (2.3, 1.06, 1.12, .5), "truck": (3.6, 1.3, 1.85, .9), "thermostat": (.42, .07, .46, 0), "fingers": (.1, .04, .14, .05), "hand": (.18, .2, .2, .05), "curtain": (1.6, .2, 2.2, 1.2)}
VEHICLES = ("car", "police car", "truck")
HOUSE = ("house", "living room", "kitchen", "garage", "building", "front of the house", "room", "office", "wall of the house", "side of the house")      # driven into: it's a wall that gives way
WORN = "#8a5a33"                 # an old hammer or pan: brown
SNAPS = {"hammer": "z", "knife": "z", "pan": "y", "remote": "y", "notice": "x", "paper": "x", "cookie": "x", "sign": "z"}      # what breaks in two in the hands, and along which side it is long
WALLED = ("door", "window", "wall")                                # drawn as a wall right behind the people
WALL_Y = .95                                                       # as in blender_worker.front_wall
FURNITURE = {"bathroom": {"toilet": (1.75, 1.35, 0), "bathtub": (-1.0, 1.25, 0)}, "living_room": {"couch": (-.15, 1.1, 0), "table": (1.02, -.07, 0)}, "kitchen": {"fridge": (2.35, 1.5, 0), "counter": (.65, 1.53, 0)}, "office": {"water cooler": (-2.25, 1.6, 0)}}
MOVABLE = ("toilet", "bathtub", "couch", "table", "fridge", "water cooler")                                    # drawn as things of their own when something happens to them
SEAT = {"toilet": (0, -.16, .47), "couch": (.45, -.18, .56), "chair": (0, -.05, .5), "bathtub": (-.42, 0, .2), "bed": (.0, -.3, .44), "table": (0, 0, .39), "boxes": (0, 0, .9), "stool": (0, 0, .55)}
FLOOR = ("floor", "ground")
SAID_AS = {"doorbell": "door", "door bell": "door", "closed curtain": "curtain", "curtains": "curtain", "drapes": "curtain", "shower curtain": "curtain", "red curtain": "curtain", "refrigerator": "fridge", "freezer": "fridge", "coffee table": "table", "sign": "notice", "note": "notice", "poster": "notice", "tub": "bathtub", "bath": "bathtub", "television": "tv", "sofa": "couch", "cushion": "pillow", "front door": "door", "bathroom door": "door", "controller": "remote", "flying couch": "couch", "falling couch": "couch", "van": "truck", "heat": "thermostat", "heating": "thermostat", "thermostat dial": "thermostat", "dial": "thermostat", "wall thermostat": "thermostat", "heater dial": "thermostat"}
ON_HEAD = ("bucket", "pan", "cone", "cake", "pizza", "slipper", "duck", "cat", "vase", "boxes", "parcel", "toast", "cookie", "money", "paper", "clock")      # what can be put on somebody's head, and stays there
BREAKS = ("smash", "explode")
HOLE = 2.4                       # a hole somebody makes in a wall: big enough to look through
BURIES = .4                                                        # a thing with a front bigger than this (square metres) buries whoever it lands on
HANDS_ON_FACE = ("facepalm", "gasp", "call", "eat", "think", "type", "hug", "sleep", "fall", "fly", "carried", "cry", "climb", "hang", "crawl", "kneel", "announce")
WORDS = {"attach": 7, "throw": 5, "give": 5, "put": 6, "sit": 2, "explode": 3, "slam": 3, "get stuck": 3, "kiss": 5, "run over": 5, "land on": 3, "snap": 4, "lean out": 3, "drop": 3, "hide": 5, "break through": 4, "drive through": 4, "pile on": 3, **relations.WORDS, **perform.WORDS}             # an action takes time: at least this many words in its shot (otherwise 5)
PACE = 3.8                                                         # words said in a second
MOST = 2                                                           # actions in one shot
JOLTS, JOLT = ("hit", "kick", "push", "slap", "poke", "shake"), .012         # who gets this moves at least so much of the picture's height within a third of a second
GAP = .16                                                          # metres a hand may be off before it counts as not touching
SMALL = .07                                                        # share of the picture's height that 60 cm around the hand must fill

MENU = """
ACTIONS THAT TOUCH SOMETHING go in the shot's "action", not in "does": [{"who", "do", "what", "to", "with", "ends", "text", "word"}], in the order they happen, at most two in a shot.
It's then shown from beginning to end: they get there, the hand closes on it, it goes along, and it stays where and how it was left in every later shot.
- do = pick up (what) | attach (what, to: door, wall, a person, or a thing: tapes or hangs it there) | tear off (what: something attached) | put (what, to: a spot, "floor", on a thing, or a person: a bucket, pan, cone, cake, box ... goes on their head and stays on in every later shot until somebody does "tear off" with it) | throw (what, to: a person,
  thing, wall or window) | smash (to: the thing; with: hammer, pan or empty for the fist; it breaks and stays broken) | hit (to: person or thing; with) | kick (to; ends "opens" for a door) | push (to: person or thing) | break through (to: door; with: a thing they bring in, like a fridge; they crash through the shut door, it falls flat and whoever else runs in the shot comes in behind) |
  drive through (what: car, police car or truck, to: wall; who = the driver, or empty; it comes crashing through the wall into the room and a big hole stays; leave "what" empty and somebody runs through the wall themselves) |
  pile on (to: person; everybody else in the shot lands on top of them, in a heap on the floor) | drag (to: person or thing; a person is pulled along upright by the arm; only when the words say ankles or feet, ends "by the ankles") |
  give (what, to: person) | open, close, slam (to: door or window; open with ends "kicked": the foot does it; ends "held": they stay beside the open door with a hand on it, in every later shot too until the words let go of it or shut it) | sit (to: toilet, bathtub, couch, chair, bed, stool) | lie (to: bathtub or bed) | get stuck (to: window; ends "legs" shows only the kicking legs from inside,
  else head and arms from outside) | pour (what: bucket, bottle or glass, to: person or thing) | press (to: a thing or button; with: remote) | explode (to: the thing; nobody does it, leave "who" empty) |
  drop (what they hold, or hid in their clothes: it slips out; money goes bill by bill: ends "out of the pocket", or "flies away" when it's lost or paid) | hide (what: a thing up to the size of a pan goes up their own hoodie or shirt) | snap (what: hammer, pan, knife, remote, notice, paper: breaks in two in their hands) | kiss (to: a thing they hold up, or a person) |
  lean out (to: window; out of a window to wave, yell or look) | run over (what: car, police car or truck, to: person; its wheel ends up on their foot; "who" empty) |
  land on (what: any thing, a couch or tv too, to: person; it falls on them and they're stuck under it; "who" empty)
- ends = what it does to a person (stumbles, falls, flies) or thing (breaks, shakes, tips over), when that isn't obvious
- word = the word of the shot on which it lands
- text = what stands on a notice (12 letters)
More things for this: notice (a sheet to tape on doors, walls, people; no stick), door, window, wall (seen straight on, with that place's colours), tv, toilet, bathtub (also outside), remote, vase, stool.
Use it in EVERY shot whose words name something that is done to a thing or a person: in a good story that's a third of the shots or more. Never show such words with somebody who only stands there and looks shocked.
"Off the porch" and "out the door" are a push (to: person, ends: flies) on the street: the porch is drawn by itself.
A shot with an action has 5 to 12 words, so there's time to see all of it. The thing that's used was seen or picked up before, or is picked up in the same shot. Give the person hit, pushed or handed something their place in "cast"."""
JSON = '"action": [{"who", "do", "what", "to", "with", "ends", "text", "word"}] (only when somebody really touches, moves, breaks or uses something)'


def words_for(do):
    """How many words a shot needs, so there's time to see this action."""
    return WORDS.get(do) or (moves.get(do) or {}).get("words") or 5


def need(do):
    """What an action takes: "what", "to" or both."""
    return (moves.verb(do) or ("",))[0].split()


def short(shot):
    """How many words this shot lacks to show its actions, 0 when it has enough."""
    want = sum(words_for(a["do"]) for a in shot.get("action") or [] if not a.get("kept"))
    return max(0, want - len(shot["say"].split()))


def seconds_for(shot):
    """How long this shot's actions take to be seen."""
    return sum(words_for(a["do"]) for a in shot.get("action") or [] if not a.get("kept")) / PACE


def menu():
    """The actions for the planner, with the ones from moves.py."""
    return MENU + relations.MENU + perform.MENU + f"\nMORE of them, all with \"to\": {moves.menu()}."


def FLATTENED(kind):
    return re.compile(rf"\b(?:squashed|squished|flattened|crushed|mashed) (?:\w+ )?{re.escape(kind)}\b", re.I)


def _held_as(k):
    """The thing an order or a hand means: a doorbell somebody has drawn is the bell itself, and not the door (cartoon 73, shot 4)."""
    return k if k == "doorbell" and can(k) else SAID_AS.get(k, k)


def _name(v):
    v = " ".join(str(v or "").lower().replace("_", " ").split())
    v = re.sub(r"^(the|a|an|his|her|your|their) ", "", v)
    return known(_held_as(v))


def known(v):
    """A "roof tree" nobody ever drew is the tree there is, a "cracked bathtub" the bathtub: in story 51 Gus sat alone on a roof, because his tree had the wrong name."""
    from builder import stage
    words = str(v or "").split()
    if len(words) < 2 or relations.material(v) or v in stage.THINGS or v in stage._people() or v in FLOOR or can(v) or stage.HOLDS.count(v):
        return v
    return next((k for i in range(1, len(words)) if can(k := " ".join(words[i:])) and k not in WALLED and k not in VEHICLES), v)


def size(kind):
    """(width, depth, height, middle) of any thing, the learned ones too."""
    if kind in SIZES:
        return SIZES[kind]
    from builder import stage
    box = (stage.learned("thing").get(kind) or {}).get("box")
    return (*box, box[2] / 2) if box else (.4, .4, .5, .25)


def can(kind):
    from builder import stage
    return kind in stage.OBJECTS or kind in WALLED or kind in stage.learned("thing")


def tidy(rows, cast, things, place, spots, people, refused=None):
    """The actions of one shot that can be shown. What an action needs and the shot forgot (the other person, the door) is added to cast and things.
    refused: a list that gets {"do", "why"} for each one that can't be shown. In cartoons 33 and 37 they were dropped without a word, and somebody only stood there."""
    out = []

    def no(r, why):
        if refused is not None:
            refused.append({"do": " ".join(str(v) for v in (r.get("who"), r.get("do"), r.get("what"), r.get("to")) if v)[:80], "why": why})
    if place in ("town", "space"):                                 # nobody stands on a floor there
        return out
    for r in rows if isinstance(rows, list) else [rows] if isinstance(rows, dict) else []:
        r = relations.said(r)
        if not isinstance(r, dict) or not isinstance(r.get("do"), str):
            continue
        asked_for = r
        if not moves.verb(r["do"]) and perform.ALSO.get(r["do"].lower().strip()):
            r = dict(r, do=perform.ALSO[r["do"].lower().strip()])
        if not moves.verb(r["do"]):
            no(r, "there is no such action; take the closest one that touches the same thing")
            continue
        if len(out) == MOST:
            no(r, f"a shot has room for {MOST} actions; give this one a shot of its own")
            continue
        if r["do"] in ALONE and not r.get("what") and r.get("who") not in people and can(_name(r.get("who"))):
            r = dict(r, what=r["who"], who=None)                    # "the shelf lands on Gus": the shelf is what lands, nobody does it
        do, who = r["do"], r.get("who") if r.get("who") in people else None
        first = next((b for b in out if b["do"] == "break through" and b["who"] == who), None)
        if first and do in ("drag", "push", "carry", "pull") and through(_name(r.get("to")) or _name(r.get("what"))):      # it comes in with them, through the same door
            first["with"] = _name(r.get("to")) or _name(r.get("what"))
            continue
        if not who and do not in ALONE and len(cast) == 1:
            who = cast[0]["who"]
        body = perform.part(r.get("to"), who, people, [c["who"] for c in cast], do) if str(r.get("to") or "").lower() not in people else None
        body = body or perform.part(r.get("what"), who, people, [c["who"] for c in cast], do) if not r.get("to") else body
        if body:                                                    # "his forehead": whose, and where on them
            r = dict(r, to=body[0], **({"what": None} if not r.get("to") else {}))
        what, to, tool = _name(r.get("what")), _name(r.get("to")), _name(r.get("with"))
        if str(r.get("what") or "").lower().strip() in ("doorbell", "door bell") and can("doorbell"):      # taken down and put in the pocket: "the door isn't a thing for the hand", and the ending was lost (cartoon 73)
            what = "doorbell"
        if do == "hide behind":
            by = who if what in people and what != who else None    # somebody puts them there
            who = what if by else who
            what = None
            if to in people or not to:
                no(asked_for, "it needs a thing to hide behind (curtain, couch, table, fridge, door, tree, car)")
                continue
        if do in ("open", "close") and to == "fridge" or do == "open" and what == "fridge":
            do, to, what = "open fridge", "fridge", None
        if do == "open fridge" and place != "kitchen":
            no(asked_for, "the fridge is in the kitchen")
            continue
        if do == "fall past" and (place in ("rooftop",) or not relations.inside(place)):
            no(asked_for, "somebody falls past a window only when it's seen from inside a room; on the roof it's \"jump off\"")
            continue
        if do == "fall past":
            to = "window"
        if do == "jump off" and place != "rooftop":                 # off a table or a couch: the leap itself
            no(asked_for, "somebody only jumps off a roof, in the place rooftop; elsewhere they leap with \"does\"")
            continue
        if do == "jump off":
            what = to = tool = None
        if do in ("break through", "drive through"):                # a car, or somebody running, comes straight through the wall
            ride = next((k for k in (what, tool, to, _name(r.get("who"))) if k in VEHICLES), None)
            into = "door" if "door" in (to, what) and not ride else "wall"
            goal = next((k for k in (to, what) if k and k not in VEHICLES), None)
            if goal in people and goal != who and ride:             # driven into somebody
                do, what, to, tool = "run over", ride, goal, None
            elif goal in (None, "wall", *HOUSE, *(("door", "window") if ride else ())):
                do, what, to, tool = "drive through", ride or ("car" if do == "drive through" else None), into, None
        if to in people and to != who and do in ("put", "attach", "slap", "press", "push", "hit", "give") and perform.LABEL.search(str(r.get("what") or "")):
            here = next((c["spot"] for c in cast if c["who"] == to), None)      # a name tag slapped on somebody stays on their chest, big enough to read
            old = next((t for t in things if t["kind"] == "tag" and (t["spot"] == here or t["text"] == r.get("text") or not r.get("text"))), None)
            if old:
                things.remove(old)
            do, what, body, r = "attach", "notice", None, dict(r, text=str(r.get("text") or (old or {}).get("text") or "")[:12])
        if do in ("rattle", "try") and not to:
            to = what or "door"
        if do == "hug" and (to or what) and (to or what) not in people:      # a box is held tight; it isn't walked up to
            do, what, to = "clutch", to or what, None
        if do == "pick up" and rattles(what) and "shak" in str(r.get("ends") or "").lower():      # what it's picked up for
            do, what, to, r = "shake", None, what, dict(r, what=None, ends="shakes")
        if do == "open" and to == "door" and "kick" in " ".join(str(r.get(k) or "") for k in ("ends", "with")).lower():
            do, tool, r = "kick", None, dict(r, ends="opens")
        if str(r.get("what") or r.get("to") or "").lower().split()[-1:] == ["sign"] and (do == "plant" or do in ("put", "push", "attach", "press", "hit") and _name(r.get("to")) in perform.OUTSIDE):
            do, what, to, tool = "plant", "sign", None, None        # on its post in the lawn, not a sheet of paper on the ground
        if do == "plant" and what in ("notice", "paper", "tag") and place not in FURNITURE:      # a board on its post is a sign, whatever it was called: nobody put FOR SALE in her lawn (scoreboard 12, cartoon 38, shot 26)
            what = "sign"
        if do == "carry" and what and what not in people and to not in people and can(what):      # a stack of boxes in both arms; "to the middle" is where they end up (scoreboard 12, cartoon 38, shot 10)
            do, to = "clutch", None
        if to in FLOOR and do in ("feel", "rub", "pat", "wipe", "scratch", "tap", "scrub", "kiss"):
            do = "stroke"
        elif do == "stroke" and to not in FLOOR:
            do = "pat"
        if not body and r.get("part") in perform.PARTS and to in people:      # a saved shot that is tidied again: in cartoon 38 every hand forgot where it was going
            body = (to, r["part"])
        if body and body[1] == "mouth" and what in (*perform.FOOD, *perform.DRINKS) and do in ("put", "give", "push", "throw", "attach", "offer", "pour"):
            do = "eat"
        if do == "eat":
            what, to = what or (to if to not in people else None), to if to in people and to != who else None
        if do == "lay":
            what, to = (to, what) if what in people else (what or "bathtub", to)
        if do == "lie" and who and to in people and what in ("bathtub", "bed"):
            do = "lay"
        if do == "snap" and what and what not in SNAPS and can(what):
            do, to, r = "smash", what, dict(r, ends="breaks")
        bring = tool or what if do == "break through" and through(tool or what) else None
        if tool and (tool in (*VEHICLES, *WALLED, *FLOOR, *people) or any(tool in f for f in FURNITURE.values()) or can(tool) and size(tool)[2] > 1.1):
            tool = None                                              # nobody holds a car or a toilet in the hand
        if do in ("sit", "lie", "get stuck", "open", "close", "slam", "smash", "hit", "kick", "push", "drag", "press", "explode", "kiss", "lean out", "break through", "pile on") and not to and what:
            to = what                                              # "smash what: tv" means the same
        if place == "rooftop" and ({what, to} & {*WALLED, *VEHICLES} or do in ("lean out", "get stuck", "break through", "run over", "attach") and to not in people):
            no(asked_for, "there is no wall, door or road up on the roof")
            continue                                                # up there there's no wall behind the people, and no road
        if do in relations.VERBS:                                   # who is on, in or under what
            got = relations.tidy(do, who or (cast[0]["who"] if len(cast) == 1 else None), what, to, r.get("ends"), people, place, out)
            if not got:
                no(asked_for, f"it doesn't go with {to or what or 'nothing'}")
                continue
            do, who, what, to, r = *got[:4], dict(r, ends=got[4])
        if do in relations.VERBS:
            pass
        elif do not in VERBS:                                       # one of moves.py
            to = to or what
            tool = tool or _name(moves.get(do).get("with"))
            if not moves.fits(do, to in people) or to in FLOOR or to not in people and not can(to) or to not in people and moves.too_big(do, size(to)):
                no(asked_for, f"it can't be done to {to or 'nothing'}" + ("" if not to or to in people or can(to) else ", because that can't be drawn"))
                continue
        if do in ("pick up", "tear off", "drop", "snap") and not what:
            what = to
        if do == "smash" and to in SNAPS and to != "notice" and (not tool or tool == to):      # a hammer isn't hit, it snaps
            do, what = "snap", to
        if do == "run over" and what in people:                     # who drives doesn't matter
            what = tool if tool in VEHICLES else "car"
        if do == "run over" and not what:
            what = "car"
        if do not in ALONE and not who:
            who = cast[0]["who"] if len(cast) == 1 else None
            if not who:
                no(asked_for, "it doesn't say who does it")
                continue
        need = moves.verb(do)[0].split()
        mine = do in relations.VERBS
        if not mine and ("what" in need and not can(what) and not (do == "tear off" and relations.material(what)) or what in WALLED):
            no(asked_for, f"\"{what or 'nothing'}\" isn't a thing that can be drawn in the hand")
            continue
        there = to in people or can(to) or to in FURNITURE.get(place, {}) or to in FLOOR or to in spots
        if not mine and "to" in need and (not there or to == who and do not in perform.ON_ONESELF or to == who and do == "put" and not relations.worn_on(what)):
            no(asked_for, f"{to} can't do this to their own body" if to == who and to else f"\"{to or 'nothing'}\" isn't a person or thing that can be drawn")
            continue
        if do in ("run over", "land on") and to not in people or do == "run over" and what not in VEHICLES or do == "land on" and what in WALLED or do == "snap" and what not in SNAPS:
            no(asked_for, "that thing doesn't do this")
            continue
        if do == "lean out" and to != "window" or do == "kiss" and not (to in people or can(to) and size(to)[2] < .6 and to not in WALLED):
            no(asked_for, f"it can't be done to {to}")
            continue
        if do == "break through" and to != "door" or do == "pile on" and to not in people or do == "put" and to in people and not relations.worn_on(what):
            no(asked_for, f"it can't be done to {to}" + (f" with a {what}" if what else ""))
            continue
        if do == "set" and to != "thermostat" or do == "try" and to not in ("door", "window") or do in ("offer", "lay") and (to not in people or to == who) or do == "lay" and what not in ("bathtub", "bed") or do in ("clutch", "unfold", "offer") and size(what)[2] > .7:
            no(asked_for, f"it can't be done with {' and '.join(k for k in (what, to) if k) or 'nothing'}")
            continue
        if do == "eat" and what not in (*perform.FOOD, *perform.DRINKS):
            no(asked_for, f"{what} is nothing to eat")
            continue
        if do == "put" and to in people and body and body[1] not in perform.ON_TOP:
            no(asked_for, f"nothing stays on somebody's {body[1]} by itself: they hold it there (clutch, or \"holds\"), or it goes on the head")
            continue
        if do == "plant" and (what != "sign" or place in FURNITURE):
            no(asked_for, "only a sign goes into the ground, and only outside")
            continue
        if do == "hide" and size(what)[2] > .5:
            no(asked_for, f"the {what} is too big to go under clothes")
            continue
        if do in ("open", "close", "slam") and to not in ("door", "window") or do == "get stuck" and to != "window" or do in ("sit", "lie") and not relations.seat(to) and to not in FLOOR:
            no(asked_for, f"it can't be done to {to}")
            continue
        if do == "lie" and to not in ("bathtub", "bed") and not _abed_kind(to) or do in ("give",) and to not in people:
            no(asked_for, f"it can't be done to {to}")
            continue
        if do in ("smash", "explode") and (to in people or to in FLOOR or to in spots and not can(to)):
            no(asked_for, f"{to} can't break")
            continue
        if do in ("hit", "kick", "push", "drag", "press") and (to in FLOOR or to in spots) and to not in people and not can(to) and to not in FURNITURE.get(place, {}):
            no(asked_for, f"there is nothing to touch at \"{to}\"")
            continue                                                # there's nothing to touch there: the gesture says it
        if do == "attach" and to in (*FLOOR, *spots) and not can(to):
            to = "wall"
        a = {"who": who if do not in ALONE or do == "drive through" else None, "do": do, "what": what if "what" in need else None, "to": to if "to" in need or do == "eat" else None, "with": bring or (tool if can(tool) and tool not in WALLED else None),
             "ends": str(r.get("ends") or "").lower()[:40], "text": str(r.get("text") or "")[:14], "word": str(r.get("word") or "")[:30]}
        if do == "tear off" and to and to not in people and to != what and can(to) and to not in WALLED:
            a["of"] = to                                            # the bush the leaf comes off
            if to not in [k["kind"] for k in things]:
                things.append({"kind": to, "spot": "middle", "size": 1.0, "text": "", "color": "", "enters": ""})
        if body and body[1] and to in people and do != "eat":
            a["part"] = body[1]
        if do == "hide behind":
            a["by"] = by
        if do == "drive through":
            a["what"] = what
            if not who and not what:
                no(asked_for, "it doesn't say who or what comes through")
                continue
        busy = {n for b in (*out, a) for n in (b["who"], b["to"], b.get("by")) if n in people}      # the actions before it keep their people too
        if len(busy) > 3:
            no(asked_for, "more than three people in one shot")
            continue
        if place == "rooftop" and do != "haul up":                  # on the roof itself, not on the ladder or the lawn
            for c in cast:
                if c["who"] in busy and spots.get(c["spot"], (0, 0, 0))[2] < 0:
                    c.update(spot="middle" if c["who"] == a["to"] else "left", does="stand" if c["does"] in ("climb", "hang") else c["does"])
        for name in (a["who"], a["to"]):                                # everybody it takes is in the picture
            if name in people and name not in [c["who"] for c in cast]:
                if len(cast) > 2:
                    cast.pop(next(i for i in range(len(cast) - 1, -1, -1) if cast[i]["who"] not in busy))
                cast.append(_person(name, "right" if name == a["to"] else "left"))
        out.append(a)
    return out


def through(kind):
    """Does it fit through a door behind somebody who drags it in?"""
    return bool(kind) and can(kind) and kind not in WALLED and kind not in VEHICLES and size(kind)[0] <= 1.05


def _person(who, spot):
    return {"who": who, "spot": spot, "does": "stand", "size": "", "wears": None, "mood": "neutral", "becomes": None, "holds": None, "facing": "camera", "next": None, "looks": None, "talks": False, "text": "", "mess": 0.0, "cream": False}


# ------------------------------------------------------------------------------------------ what the words ask for
A_THING = r"(?:the|a|an|your|his|her|their|that|this|its|my)"
STICK = re.compile(rf"\b(?:tap(?:e|es|ed|ing)|stick(?:s|ing)?|stuck|pin(?:s|ned)?|nail(?:s|ed)?|glue[sd]?|hang(?:s|ing)?|hung|slap(?:s|ped)?|put(?:s|ting)?)\b(?: [\w'-]+){{0,5}}? (?:sign|note|notice|poster)\b", re.I)
ON = re.compile(r"\b(?:on|onto|to|across|over)(?: \w+){0,2}? (door|wall|window|fridge|toilet|tv|car|chest|hoodie|back|shirt|forehead|printer|it)\b", re.I)
WALL_GONE = re.compile(r"\bholes? (?:\w+ ){0,3}?(?:in|into|through) (?:the|your|his|her|my|a)(?: \w+)? wall\b|\b(?:smash|punch|bash|break|broke|burst|drill|crash|blow|blew|kick)\w* (?:[\w-]+ ){0,2}?through (?:the|your|his|her|my|a)(?: \w+)? wall\b", re.I)
OBVIOUS = [(re.compile(p, re.I), do) for p, do in (
    (r"\bkick(?:s|ed|ing)?(?: \w+){0,3} door(?: \w+)? open\b|\bkick(?:s|ed|ing)? open(?: \w+){0,2} door\b", "kick"),
    (r"\b(?:rattl|jiggl|yank|tug|tr(?:y|ies|ied)|pull)\w*(?: \w+){0,3} (?:door ?(?:handle|knob)|handle|doorknob|locked door)\b", "try"),
    (r"\b(?:turn|crank|set|push|nudg|bump|jack|switch)\w*(?: \w+){0,3} (?:thermostat|heat|heating|heater|ac)\b|\b(?:touch|adjust)\w*(?: \w+){0,2} thermostat\b", "set"),
    (r"\b(?:pour|dump|tip|empt)\w*(?: \w+){0,5} (?:over|on|onto) (?:your|his|her|gus's|my)(?: own)? head\b", "pour"),
    (r"\bhand (?:\w+ )?(?:on|to|against) (?:your|his|her|gus's) forehead\b|\b(?:feel|check|touch)\w*(?: \w+)? (?:your|his|her) forehead\b", "feel"),
    (r"\b(?:lay|lays|laid|lower|dump|drop|plop|put)\w* (?:you|him|her|gus) (?:down )?(?:in|into)(?: \w+){0,3} (?:bath|tub|bathtub|ice bath)\b", "lay"),
    (r"\bunfold(?:s|ed|ing)?\b(?: \w+){0,3} (?:paper|note|letter|sheet)\b", "unfold"),
    (r"\b(?:driv|drove|crash|plow|ram|smash|burst)\w*(?: [\w']+){0,4}? (?:through|into) (?:the|your|his|her|my|a)(?: [\w']+){0,2}? (?:wall|house|living room|garage|kitchen)\b", "drive through"),
    (r"\b(?:jump|leap|fall|fell|step|roll|slid|slip|tumbl|div|dove)\w*(?: \w+){0,3}? (?:off|from) (?:of )?(?:the|your|his|her|my|a)(?: \w+){0,2}? roof\b", "jump off"),
    (r"\b(?:hid(?:e|es|ing)?|duck(?:s|ing)?|crouch\w*)\b(?: [\w']+){0,4}? behind (?:the|your|his|her|a)(?: \w+)? (?:curtains?|couch|sofa|table|counter|fridge|tree|car|door|printer|boxes|chair)\b", "hide behind"),
    (r"\b(?:fall|fell|fly|flies|flew|drop|plummet)\w*(?: \w+){0,3}? past (?:the|your|his|her|a)(?: \w+)? windows?\b", "fall past"),
    (r"\b(?:open|opens|opened|yanks? open|raid|raids)\b(?: \w+){0,2} fridge\b", "open fridge"),
    (r"\b(?:fall|falls|fell|crash|crashes|trip|trips|land|lands|stumbl\w*)\b(?: \w+){0,4}? (?:on|onto|into|through|over) (?:the|your|his|her|a)(?: \w+){0,2}? (?:table|couch|boxes|chair|cake|printer|tv)\b", "fall onto"),
    (r"\bslam(?:s|med|ming)?\b(?: \w+){0,3} door\b", "slam"), (r"\b(?:open|opens|opened|yanks? open)\b(?: \w+){0,2} door\b", "open"), (r"\b(?:clos|shut)(?:e|es|ed|s|ing)?\b(?: \w+){0,2} door\b", "close"),
    (r"\b(?:toilet|tv|printer|oven|fridge|car|water cooler|table|couch|vase|phone|clock)(?: \w+ing)? (?:explodes?|blows? up|exploded|bursts?)\b", "explode"),
    (r"\b(?:smash(?:es|ed)?|put (?:a|your|the) \w+ through|break(?:s|ing)?|broke|shatter(?:s|ed)?|destroy(?:s|ed)?)\b(?: \w+){0,3}? (?:tv|television|screen|window|vase|printer|phone|clock|glass|bottle|toilet|door)\b", "smash"),
    (r"\b(?:sleep(?:s|ing)?|lying|lies?|lay)\b(?: \w+){0,2} (?:in|into) (?:the|your|a|his|her) (?:bath)?tub\b|\b(?:you're|you|he's|she's|he|she|they|gus) (?:\w+ )?(?:sleep(?:s|ing)?|lying|lies?|lay)\b(?: \w+){0,2} (?:in|into) (?:the|your|a|his|her) bed\b", "lie"), (r"\b(?:sit|sits|sat|sitting)\b(?: \w+){0,2} (?:in|on|into) (?:the|your|a|his|her) (?:bath)?(?:toilet|tub|couch)\b", "sit"),
    (r"\b(?:com(?:e|es|ing)|came|burst(?:s|ing)?|crash(?:es|ed|ing)?|break(?:s|ing)?|broke|smash(?:es|ed|ing)?|charg(?:e|es|ed|ing)|run(?:s|ning)?|ran|storm(?:s|ed|ing)?|bust(?:s|ed|ing)?|plow(?:s|ed)?)(?: \w+){0,2} through (?:the|your|his|her|my|a)(?: \w+){0,2} door\b", "break through"),
    (r"\b(?:on top of|(?:jump|pil|leap|div|throw|fling)\w*(?: \w+)? (?:on|onto)|(?:tackl|dogpil)\w*) (?:you|him|her|gus|your (?:wife|boss|brother|neighbor))\b", "pile on"),
    (r"\b(?:put|stick|slam|shov|jam|drop|pull|push|plop|strap|plac)\w*(?: \w+){0,3}? (?:bucket|pan|cone|cake|pizza|slipper|duck|cat|vase|box|toast|cookie|clock)(?: \w+){0,3}? (?:on|onto|over|around) (?:your|his|her|gus's) (?:\w+ )?(?:head|face|neck)\b", "put"),
    (r"\bstuck\b(?: \w+){0,3} (?:halfway|window)\b", "get stuck"),
    (r"\b(?:wav|yell|shout|scream|lean|look|peek|star)\w*(?: \w+){0,3} (?:from|out of|out)(?: \w+){0,3} window\b", "lean out"),
    (r"\b(?:drives?|drove|runs?|ran|rolls?|rolled)(?: \w+){0,3} over (?:your|his|her|my|gus's)(?: \w+)? (?:foot|feet|leg|toes?)\b", "run over"),
    (r"\b(?:lands?|landed|falls?|fell|drops|crash(?:es|ed)?)(?: \w+){0,2} (?:on|onto) (?:you|him|her|gus|your (?:head|wife|boss|brother|neighbor))\b", "land on"),
    (r"\b(?:kiss(?:es|ed)?|smooch(?:es|ed)?)\b(?!(?: \w+){0,4} (?:goodbye|bye)\b)(?! my\b)", "kiss"),
    (r"\b(?:snap(?:s|ped)?|breaks?|broke|rips?|ripped|tears?|tore)(?: \w+){0,4} (?:hammer|pan|knife|remote|note|letter|paper|contract)\b", "snap"),
    (r"\b(?:stuff|hid|shov|stick|stuck|put|cram|jam)\w*(?: \w+){0,3} (?:up|under|down|in|into|inside) (?:your|his|her|the)(?: own)? (?:hoodie|shirt|jacket|sweater|dress|pants|clothes|robe)\b", "hide"),
    (r"\b(?:slides?|slid|falls?|fell|slips?|slipped|drops?|pops?) out of (?:your|his|her|the) (?:hoodie|shirt|jacket|sweater|dress|pants|clothes|robe|hands?|fingers)\b", "drop"),
    (r"\bhammers? (?:the|your|his|her|every)(?: \w+){0,2} (?:street|cars?|tv|toilet|printer)\b", "smash"),
    (WALL_GONE.pattern, "smash"),
    (r"\b(?:drag(?:s|ged)?|yank(?:s|ed)?|pull(?:s|ed)?)(?: \w+){0,4} by (?:the|your|his|her) (?:ankles?|feet|foot|legs?)\b", "drag"),
    (r"\b(?:drops?|dropped)(?: \w+){0,2} (?:hammer|pan|phone|bottle|glass|vase|cake|pizza|remote|megaphone|parcel|bucket|knife|money|clock|slipper|duck)\b", "drop"),
    (r"\b(?:shov(?:e|es|ed)|push(?:es|ed)?|throws?|threw|kicks?|kicked) (?:you|him|her|gus|your (?:wife|boss|brother|neighbor))\b(?: \w+){0,3} (?:off|out|down|over|away|into)\b", "push"))]
WEARS = re.compile(r"\b(?:(?:wear|sport)\w*|in|with|inside) (?:a|the|your|his|her|that|this) (?:\w+ )?cone\b|\bcone of shame\b|\bcone on\b", re.I)          # nobody has to put it on first: it's there
NOT = re.compile(r"(nobody|no one|no-one|none of \w+|anybody|who'll|don't|doesn't|can't|cannot|won't|never|not|didn't|couldn't|without|instead of|trying to|want to|supposed to|about to|if you|almost|nearly)(\s+\w+){0,2}\s*$", re.I)


USED = re.compile(r"\b(?:the|a|an|your|his|her|their|that|this|its|own|already)\s+$", re.I)      # "your own smashed TV" was smashed before


def asked(say):
    """The actions these words clearly describe: what the plan has to show."""
    out = []
    m = STICK.search(say)
    if m and not NOT.search(say[:m.start()]):
        out.append("attach")
    for rx, do in OBVIOUS:
        m = rx.search(say)
        if m and not NOT.search(say[:m.start()]) and not (do == "smash" and USED.search(say[:m.start()])):
            out.append(do)
    for rx, do in relations.OBVIOUS:
        m = rx.search(say)
        if m and not NOT.search(say[:m.start()]):
            out.append(do)
    return out


def _subject(shot, before):
    """Who the words say does it: the last one named before the verb, else whoever the camera is on."""
    from builder import acting
    say, cast = shot["say"], [c["who"] for c in shot["cast"]]
    starts = [m.start() for m in [STICK.search(say)] + [rx.search(say) for rx, _ in OBVIOUS] if m]
    if starts:
        near = [(h.start(), h.end(), k) for k, rx in acting._names().items() for h in rx.finditer((before + " " + say[:min(starts)])[-90:]) if k in cast]
        near = [n for n in near if n[2] != "gus" or not any(n[0] <= o[0] and o[1] > n[1] for o in near)]
        if near:
            return max(near)[2]
    return shot["camera"]["on"] if shot["camera"]["on"] in cast else cast[0]


SNAP = re.compile(r"\b(?:snap|break|broke|rip|tear|tore)\w*", re.I)


ON_IT = re.compile(r"\b(?:on|onto|in|into) (?:the|your|his|her|my|gus's) (couch|sofa|bathtub|tub|toilet)\b", re.I)


LIES_THERE = re.compile(r"^(?:his|her|the \w+'s|\w+'s) (?:whole |big )?body (?!(?:\w+ )?(?:sit|seat|slump|perch))(?:\w+ ){0,2}on (?:it|(?:the|his|her|your|gus's) (?:couch|sofa))\b|,? (?:his|her) (?:whole |big )?body lying on (?:it|the couch|the sofa)\b", re.I)      # "his body sitting on the couch" laid him flat for three shots (scoreboard 12, cartoon 33, shots 13 to 15)
ONTO_IT = re.compile(r"\b(?:fall|flop|drop|throw|plop|lie|lies|lay|let|sink|collaps|crash|jump|climb|take|stretch)\w*\b[^.]{0,20}\b(?:down|onto|into|on|back|over)\b", re.I)


TEETH = re.compile(r"\bteeth\b[^.]{0,30}\b(?:chatter|clack|rattl|click)\w*|\b(?:chatter|clack|rattl)\w* (?:his|her|your) teeth\b|\bshiver\w*[^.]{0,40}\bcouch\b", re.I)


def _on_the_couch(x, acts, pose, before):
    """The story has them sit on the couch: they sat on the rug, or stood up for every other sentence (cartoon 33, shots 6 to 14). Adds the seat to acts."""
    if TEETH.search(f"{x.get('say') or ''} {x.get('deed') or ''}"):      # the couch rattles along with who sits on it: he got up and pushed it with both hands (scoreboard 12, cartoon 33, shot 13)
        for a in [a for a in acts if a["do"] in ("shake", "push", "pull") and a.get("to") == "couch" and not a.get("kept")]:
            acts.remove(a)
            for c in x["cast"]:
                if c["who"] == a["who"]:
                    c.update(does="shiver", next=None)
                    x["chatters"] = c["who"]
    text = re.sub(r",? who\b(?: (?:is|still|now))? (?=sit|sat)", ". He ", ". ".join(str(x.get(k) or "") for k in ("say", "deed", "touch", "shows")))      # "in front of Gus, who sits on the couch" put her down there too, into him (cartoon 77, shots 6 and 7)
    # each on its own: "eyes on Gus" + "she is sitting on the couch" sat Gus down in her lap (cartoon 70, shots 19 to 21)
    for c in x["cast"]:
        who = c["who"]
        if who == x.get("doer") and LIES_THERE.search(str(x.get("touch") or "")) and not any(a["who"] == who and a.get("own") is None and a["do"] not in bodies.IN_PLACE and not (a["do"] in ("lie", "fall onto", "sleep") and a.get("to") == "couch" and not ONTO_IT.search(x.get("deed") or "")) for a in acts):
            acts[:] = [a for a in acts if not (a["who"] == who and (a.get("kept") or a["do"] in ("lie", "fall onto", "sleep")))]      # he took her couch and stood beside it a sentence later (scoreboard 11, cartoon 38, shot 45)
            acts.insert(0, {"who": who, "do": "lie", "what": None, "to": "couch", "with": None, "ends": "", "text": "", "word": "", "kept": True, "by": None})
            pose[who] = {"who": who, "do": "lie", "what": None, "to": "couch", "with": None, "ends": "", "text": "", "word": ""}
            continue
        if c["does"] == "sleep" and (pose.get(who) or {}).get("to") != "couch" and re.search(rf"\b{who}\b[^.,]{{0,12}}\b(?:sits?|sitting|slumped|sat)\b[^.]{{0,20}}\bon (?:the|his|her|your|gus's) (?:couch|sofa)\b", str(x.get("touch") or ""), re.I) \
                and not any(a["who"] == who and not a.get("kept") for a in acts):      # dozed off where he sat: laid flat he hung in the air in front of it, for four shots (cartoon 77)
            acts.insert(0, {"who": who, "do": "sit", "what": None, "to": "couch", "with": None, "ends": "", "text": "", "word": "", "kept": True, "by": None})
            pose[who] = {"who": who, "do": "sit", "what": None, "to": "couch", "with": None, "ends": "", "text": "", "word": ""}
            continue
        if c["does"] == "sleep" and (pose.get(who) or {}).get("to") != "couch" and not any(a["who"] == who for a in acts) and re.search(rf"\b{who}\b[^.]{{0,20}}\b(?:lies|lying|asleep|sleeps|sprawled|stretched)\b[^.]{{0,20}}\bon (?:the|his|her|your|gus's) (?:couch|sofa)\b|\bon (?:the|his|her|your|gus's) (?:couch|sofa)\b", text, re.I):
            acts.insert(0, {"who": who, "do": "lie", "what": None, "to": "couch", "with": None, "ends": "", "text": "", "word": "", "kept": True, "by": None})      # her grown son lay on the bare floor (scoreboard 4, cartoon 38, shot 6)
            pose[who] = {"who": who, "do": "lie", "what": None, "to": "couch", "with": None, "ends": "", "text": "", "word": ""}
            continue
        if (pose.get(who) or {}).get("to") == "couch" or any(who in (a.get("who"), a.get("to")) and not (a["who"] == who and a["do"] in (*bodies.IN_PLACE, "pour", "drink", "eat", "press") and (a.get("to") in (None, who) or a["do"] == "press" and a.get("with")) or a["who"] != who and who in before and a["do"] in ("pat", "feel", "tap", "poke", "touch", "stroke", "wipe", "offer")) for a in acts) or c["does"] not in (*bodies.UPPER, "sit", "stand", "scream", "talk", "wave"):
            continue
        if re.search(rf"\b{who}\b[^.]{{0,40}}?\b(?:sits?|sitting|sat)\b[^.]{{0,30}}\bon the (?:couch|sofa)\b|\b{who} sitting on the (?:couch|sofa)\b", text, re.I) or c["does"] == "sit" and (who in before or not any(a["who"] == who for a in acts)) and not re.search((rf"\b{who}\b[^.,]{{0,40}}" if who in before else "") + r"\b(?:on|in|onto|against|under) (?:the|his|her|your|an?) (?:\w+ )?(?:floor|ground|rug|carpet|chair|armchair|stool|table|box|boxes|toilet|bed|lap)\b", text, re.I) and not any(relations.seat(t["kind"]) for t in x["things"]):
            acts.insert(0, {"who": who, "do": "sit", "what": None, "to": "couch", "with": None, "ends": "", "text": "", "word": "", "kept": True, "by": None})
            pose[who] = {"who": who, "do": "sit", "what": None, "to": "couch", "with": None, "ends": "", "text": "", "word": ""}


WHICH_DOOR = re.compile(r"\b(front|back|bedroom|bathroom|kitchen|basement|cellar|closet|garage|office|entrance)(?:'s)? door\b", re.I)


def _which_door(world, doors, x, place):
    """A room has more than one door. "The front door" opens without his notes on it, and they still hang on the bedroom door when that one is the picture again: it was one door for both, so she came in
    through the bedroom he was talking to (cartoon 77, shots 32 and 35)."""
    named = {m.lower() for m in WHICH_DOOR.findall(" ".join(str(x.get(k) or "") for k in ("say", "deed", "touch")))}
    old, new = doors.get(place), next(iter(named)) if len(named) == 1 else None
    if (new or old) not in (None, "front", "back", "entrance"):
        x = dict(x, inner_door=True)                                # the red one is the front door, from the street as well
    if not new or new == old:
        return x
    doors[place] = new
    if old is None:
        return x
    here = {k: w for k, w in world.items() if w["place"] == place and (k == "door" or w.get("on") == "door")}
    doors[place, old] = here
    for k in here:
        world.pop(k)
    back = doors.pop((place, new), None)
    if back is None and "door" in here:
        back = {"door": {k: v for k, v in dict(here["door"], state="whole", open=0).items() if k != "under"}}
    world.update(back or {})
    return x


BLANK = re.compile(r"\b(?:blank|empty|clean|fresh) (?:sheet|page|paper|piece of paper|letter)\b", re.I)


def stage_curb():
    from builder import stage
    return stage.CURB


def stage_people():
    from builder import stage
    return stage._people()


def stage_holds():
    from builder import stage
    return stage.HOLDS


def _whom(words, cast):
    """Who "lands on you", "shoves him" or "over your foot" is about, of the people in the shot."""
    from builder import acting
    named = next((k for k, rx in acting._names().items() if k in cast and k != "gus" and rx.search(words)), None)
    if named or re.search(r"\b(you|your|gus|gus's|my)\b", words, re.I):
        return named or ("gus" if "gus" in cast else None)
    woman = "wife" if "wife" in cast else "neighbor"                 # the neighbor with the curlers is a woman too
    others = [c for c in cast if c != "gus" and (c == woman if re.search(r"\bher\b", words, re.I) else c != "wife")]
    return others[-1] if others else None


def guessed(shot, place, before=""):
    """An action the plan forgot, when words and picture leave only one reading: {"who", "do", ...} or None."""
    say, cast = shot["say"], [c["who"] for c in shot["cast"]]
    if not cast or shot.get("action"):
        return None
    for do in asked(say):
        named = {t["kind"] for t in shot["things"]} | {c["holds"] for c in shot["cast"]}
        said = next(rx for rx, d in OBVIOUS if d == do).search(say) if do in ("put", "pile on", "break through") else None
        who = _subject(shot, before)
        if do in relations.VERBS:
            got = relations.guessed(do, say, who, cast, [t["kind"] for t in shot["things"]], named)
            if got and not (do == "fall through" and not relations.inside(place)) and not (do == "haul up" and place != "rooftop"):
                return got
            continue
        if do == "attach":
            m = ON.search(say)
            to = _name(m.group(1)) if m else "door"
            text = next((t["text"] for t in shot["things"] if t["kind"] in ("sign", "notice", "tag") and t["text"]), "OUT OF ORDER" if "out of order" in say.lower() else "")
            other = next((c for c in cast if c != who), None)
            if m and re.search(r"\byour$", say[:m.start(1)].strip(), re.I) and "gus" in cast and to in ("chest", "hoodie", "back", "shirt", "forehead"):
                who, other = other if who == "gus" else who, "gus"      # "on your hoodie": somebody else puts it on him
            to = other if to in ("chest", "hoodie", "back", "shirt", "forehead") else to if to != "it" else "door"
            return {"who": who, "do": do, "what": "notice", "to": to, "text": text} if to and who else None
        if do in ("slam", "open", "close", "break through"):
            return {"who": who, "do": do, "to": "door"}
        if do == "put":
            what = next((k for k in ON_HEAD if re.search(rf"\b{k}\b", said.group(0), re.I)), None) or next((k for k in ON_HEAD if k in named), None)
            hit = _whom(said.group(0), cast)
            who = next((c for c in cast if c != hit), None) if who == hit else who
            return {"who": who or hit, "do": do, "what": what, "to": hit} if what and hit else None
        if do == "pile on":
            hit = _whom(said.group(0), cast)
            who = next((c for c in cast if c != hit), None) if who == hit else who
            return {"who": who, "do": do, "to": hit} if hit and who and who != hit else None
        if do == "smash":
            to = "wall" if WALL_GONE.search(say) else next((k for k in ("tv", "vase", "printer", "clock", "bottle", "glass", "toilet") if re.search(rf"\b{k}\b", say, re.I)), "car" if re.search(r"\bhammers?\b.* (?:street|cars?)\b", say, re.I) else "tv" if re.search(r"\b(screen|television)\b", say, re.I) else None)
            return {"who": who, "do": do, "to": to, "with": next((k for k in ("hammer", "pan") if k in named or re.search(rf"\b{k}\b", say, re.I)), None)} if to else None
        if do in ("hide behind", "fall onto", "fall past", "open fridge"):
            m = next(rx for rx, d in OBVIOUS if d == do).search(say)
            to = "fridge" if do == "open fridge" else "window" if do == "fall past" else _name(m.group(0).split()[-1])
            other = _whom(m.group(0), cast) if do == "hide behind" else None
            if not can(to) and to not in FURNITURE.get(place, {}) or do == "open fridge" and place != "kitchen" or do == "fall past" and not relations.inside(place):
                return None
            return {"who": who, "do": do, "to": to, **({"what": other} if other and other != who else {})} if who else None
        if do == "jump off":
            return {"who": who, "do": do} if who and place == "rooftop" else None
        if do == "drive through":
            return {"who": who if len(cast) > 1 else None, "do": do, "what": next((k for k in VEHICLES if k in named or re.search(rf"\b{k}\b", say, re.I)), "car"), "to": "wall"}
        if do == "explode":
            to = next((k for k in ("toilet", "tv", "printer", "water cooler", "fridge", "table", "couch", "vase", "phone", "clock") if re.search(rf"\b{k}\b", say, re.I)), None)
            return {"do": do, "to": to} if to else None
        if do in ("lie", "sit"):
            to = next((k for k, rx in (("toilet", r"\btoilet\b"), ("bathtub", r"tub\b"), ("couch", r"\bcouch\b"), ("bed", r"\bbed\b")) if re.search(rx, say, re.I)), None)
            return {"who": who, "do": do, "to": to} if to else None
        if do == "snap":
            to = next((SAID_AS.get(k, k) if k != "note" else "notice" for k in ("hammer", "pan", "knife", "remote", "note", "paper") if re.search(rf"\b{k}\b", say, re.I)), "paper")
            return {"who": who, "do": do, "what": to, "word": SNAP.search(say).group(0) if SNAP.search(say) else ""}
        if do == "kick":
            return {"who": who, "do": do, "to": "door", "ends": "opens"}
        if do == "try":
            return {"who": who, "do": do, "to": "door"}
        if do == "set":
            return {"who": who, "do": do, "to": "thermostat", "text": next(iter(re.findall(r"\b\d{2}\b", say)), "")} if relations.inside(place) and place != "bathroom" else None
        if do in ("pour", "feel", "lay"):
            m = next(rx for rx, d in OBVIOUS if d == do).search(say)
            hit = _whom(re.sub(r".*\b(?=(?:your|his|her|gus's|my) )", "", m.group(0)) if do != "lay" else m.group(0), cast)
            if do == "pour":
                what = next((k for k in ("glass", "bucket", "bottle") if re.search(rf"\b{k}\b", say, re.I) or k in named), "bucket")
                if hit and re.search(r"\b(?:he|she|wife|boss|brother|neighbor|cop|mailman)\b(?: \w+){0,2} (?:pour|dump|tip|empt)", say, re.I):
                    who = next((c for c in cast if c != hit), hit)
                return {"who": who, "do": do, "what": what, "to": hit, **({"part": "head"} if who == hit else {})} if hit else None
            who = next((c for c in cast if c != hit), None) if who == hit else who
            if not hit or not who:
                return None
            return {"who": who, "do": do, "to": hit + "'s forehead"} if do == "feel" else {"who": who, "do": do, "what": "bathtub", "to": hit}
        if do == "unfold":
            return {"who": who, "do": do, "what": "paper", "text": next((t["text"] for t in shot["things"] if t.get("text")), "") or next((c.get("text") for c in shot["cast"] if c.get("text")), "")}
        if do == "drag":
            hit = _whom(next(rx for rx, d in OBVIOUS if d == do).search(say).group(0), cast)
            who = next((c for c in cast if c != hit), None) if who == hit else who
            return {"who": who, "do": do, "to": hit, "ends": "by the ankles"} if hit and who and who != hit else None
        if do in ("drop", "hide"):
            what = next((k for k in stage_holds() if re.search(rf"\b{k}\b", say, re.I)), None) or next((c["holds"] for c in shot["cast"] if c["who"] == who and c["holds"]), None) or next((c["holds"] for c in shot["cast"] if c["holds"]), None)
            if do == "hide":
                return {"who": who, "do": do, "what": what} if what else None
            return {"who": who, "do": do, "what": what, "word": "drops" if "drops" in say.lower() else "dropped"} if what else None
        if do == "lean out":
            return {"who": who, "do": do, "to": "window"}
        if do == "kiss":
            thing = next((k for k in (*stage_holds(), *(t["kind"] for t in shot["things"])) if re.search(rf"\b{re.escape(k)}\b", say[re.search(r"\b(?:kiss|smooch)", say, re.I).start():], re.I)), None)
            other = next((c for c in cast if c != who), None)
            return {"who": who, "do": do, "to": thing or other, "word": re.search(r"\b(?:kiss|smooch)\w*", say, re.I).group(0)} if thing or other else None
        if do in ("run over", "land on"):
            m = next(rx for rx, d in OBVIOUS if d == do).search(say)
            hit = _whom(m.group(0), cast)
            if do == "run over":
                return {"do": do, "what": next((k for k in VEHICLES if k in named), "car"), "to": hit, "word": say[:m.end()].split()[-1]} if hit else None
            thing = next((k for k in (*named, *stage_holds(), "couch", "fridge", "tv", "bed", "printer", "toilet", "bathtub", "car") if k and can(_name(k)) and re.search(rf"\b{re.escape(k)}\b", before[-90:] + " " + say[:m.start()], re.I)), None) \
                or next((t["kind"] for t in shot["things"] if t.get("enters") == "drops" and can(_name(t["kind"]))), None)
            if hit and not thing and len(cast) > 1:                 # it's people who land there
                return {"who": who if who != hit else next(c for c in cast if c != hit), "do": "pile on", "to": hit}
            return {"do": do, "what": thing, "to": hit, "word": say[:m.end()].split()[-1]} if hit and thing else None
        if do == "push":
            m = next(rx for rx, d in OBVIOUS if d == do).search(say)
            hit = _whom(m.group(0), cast)
            who = next((c for c in cast if c != hit), None) if who == hit else who
            return {"who": who, "do": do, "to": hit, "ends": "flies", "word": m.group(0).split()[0]} if hit and who and hit != who else None
        if do == "get stuck":
            return {"who": who, "do": do, "to": "window"} if re.search(r"window", before + " " + say, re.I) else None
    if place == "bathroom" and re.search(r"\b(?:you|he|she) sits?(?: down)?[.,!]*$", say, re.I) and "couch" not in say:
        return {"who": _subject(shot, before), "do": "sit", "to": "toilet"}
    for c in shot["cast"]:                                          # gestures that are an action when the thing or the other one is there
        other = next((o for o in cast if o != c["who"]), None)
        for step in (c, c.get("next") or {}):
            if step.get("does") == "throw" and c["holds"] and c["holds"] not in ("megaphone",):
                return {"who": c["who"], "do": "throw", "what": c["holds"], "to": c.get("looks") if c.get("looks") in cast and c.get("looks") != c["who"] else other or "floor", "word": (c.get("next") or {}).get("word", "")}
            if step.get("does") == "shove" and other and c.get("looks") in (None, other):
                return {"who": c["who"], "do": "push", "to": other, "ends": "stumbles", "word": (c.get("next") or {}).get("word", "")}
            if step.get("does") == "drop" and c["holds"]:
                return {"who": c["who"], "do": "drop", "what": c["holds"], "word": (c.get("next") or {}).get("word", "")}
            if step.get("does") == "pick up" and c["holds"]:
                return {"who": c["who"], "do": "pick up", "what": c["holds"], "word": (c.get("next") or {}).get("word", "")}
    return None


def gestures(shot):
    """The older gestures that mean the same as this shot's actions."""
    return {g for a in shot.get("action") or [] if not a.get("kept") for g in moves.verb(a["do"])[2]}


def problems(shot, place):
    """What's still missing for the words of this shot, as a note for the planner ([] = nothing)."""
    have = {a["do"] for a in shot.get("action") or []}
    same = {"attach": {"put"}, "open": {"kick", "push", "smash"}, "slam": {"close"}, "close": {"slam"}, "lie": {"sit"}, "sit": {"lie"}, "explode": {"smash"}, "snap": {"smash", "tear off", "hit", "throw"}, "smash": {"hit", "kick", "throw", "explode", "snap", "drive through"}, "push": {"throw", "kick", "hit", "drag", "slam"}, "drop": {"put", "throw", "smash"},
            "land on": {"push", "throw", "smash", "hit", "pile on"}, "pile on": {"land on", "push", "sit", "hit"}, "break through": {"smash", "kick", "open", "drive through"}, "drive through": {"smash", "break through"}, "put": {"attach", "throw", "land on", "smash", "hit", "give"}, "lean out": {"get stuck", "open", "close"}, "get stuck": {"lean out"}, "kick": {"break through", "smash"}, "kiss": set(), "drag": {"by the ankles"}, "try": {"knock on", "bang on", "shake"}, "set": {"press"}, "feel": {"pat", "rub"}, "lay": {"lie", "carry", "push"}, "unfold": {"open"}, "hide": set(), "run over": {"push", "hit"},
            "get on": {"carry", "stand on"}, "carry": {"get on"}, "wrap": set(relations.VERBS) | {"tear off", "drop", "hit", "drag"}, "rise": {"sit", "stand on"}, "hold on to": {"drag", *relations.VERBS}, "haul up": {"push", "carry"}, "fall through": {"land on", "drop"}, "peek out": {"get stuck", "lean out", "put", "push"}}
    if place in ("town", "space"):
        return []
    out = [f"the words say somebody does \"{do}\"; show it with \"action\"" for do in asked(shot["say"]) if do not in have and not have & same.get(do, set())]
    need = sum(words_for(a["do"]) for a in shot.get("action") or [] if not a.get("kept"))
    if need and len(shot["say"].split()) < need - 1:
        out.append(f"too few words ({len(shot['say'].split())}) to see the action happen; give this shot about {need} words")
    return out


# ------------------------------------------------------------------------------------------ where everything is
BROKEN_DOOR = re.compile(r"\bdoor(?:way)? hole\b|\b(?:broken|smashed|fallen) door|\bhole in (?:the |a )?door\b|\bbroken doorway\b", re.I)


def carry(scenes):
    """The scenes from stage.carry() with every thing that was moved, attached or broken still so in later shots. Each shot gets "world": the things that have a
    place and a state of their own in it, and its actions get "from": how things were when they began."""
    from builder import acted, aimed, blocked, carryon, events, gestures, goeson, hauling, having, holdopen, labels, lasting, meals, openhand, stays
    prior = last = None
    world, out, pose, scenes, wears = {}, [], {}, _two_of_them(scenes), {}
    doors = {}                                                      # which door of a room the last shot was about
    couched = set()                                                 # who has sat on the couch in this story
    packed = {}                                                    # who is in the boxes up to the neck, and where
    bent, snug, fat = {}, set(), set()                              # who can't stand upright any more, and who is wound up so tight that the arms are in it
    shut = {}                                                       # what was shut up in something: it isn't in the room any more
    crashed, lying = {}, {}                                         # place: what sticks in its wall; who: (place, what they lie under), for when the story comes back to them
    said = " ".join(x.get("say") or "" for s in scenes for x in s["shots"])
    if re.search(r"\bwater\b", said, re.I) and not re.search(r"\bwine\b", said, re.I):      # what is in a glass
        scenes = [dict(s, shots=[dict(x, water=True) for x in s["shots"]]) for s in scenes]
    for s in scenes:
        if not (out and "part" in s and out[-1].get("part") == s["part"]):      # a memory in the middle of it doesn't make anybody get up
            pose = _brought(pose, out[-1]["place"] if out else None, s)
        lasting.back_in(s["place"], world, crashed)
        for who, (where, p) in lying.items():
            if where == s["place"] and who not in pose and (world.get(p["what"]) or {}).get("over") == who and world[p["what"]]["place"] == where:
                pose[who] = p
        real = (world, pose, wears) if stage_aside(s) else None
        if real:                                                    # a memory or a fear changes nothing in what comes after
            world, pose, wears = copy.deepcopy(real)
            gestures.before_it(world, s)
            aimed.earlier(world, s)
            goeson.before_it(wears, s)
        place, shots = s["place"], []
        acted.put_away(world, s)
        prior = prior if last == place else None                   # the shot before, when it was in here
        last = place
        for i, x in enumerate(s["shots"]):
            jammed = {w: p for w, p in pose.items() if p["do"] == "get stuck"}
            x = _which_door(world, doors, x, place)
            relations.now_on(world, x.get("tv"))
            labels.back_on(x, world, place)
            x = acted.shut_in(acted.one_look(relations.one_box(relations.one_of_each(relations.dressed(x, wears), world), world), world, place), world, place, shut)
            wound = {*wears, *(a["to"] for a in x.get("action") or [] if a["do"] == "wrap")}
            if (x.get("doer") or "gus") in wound and acted.PADDED.search(f"{x.get('say') or ''} {x.get('shows') or ''}"):
                fat.add(x.get("doer") or "gus")
            fat &= wound
            for c in x["cast"]:                                     # "wide as a fridge" in all that wrap, and he was as slim as ever (cartoon 87, shot 8)
                if c["who"] in fat:
                    c["fat"] = True
            relations.whole_again(x, world)
            x = lasting.own_hands(acted.meant(lasting.stoops(x, bent) if not real else x, place))
            before = prior
            acted.out_of_wreck(x, pose)
            x = acted.slips(acted.tilted(acted.buries(acted.cracked(x, before, world, place)), world, place))
            if before:
                blocked.all_hauled(before, world)
            prior = x = events.meant(x, prior, s["shots"][i + 1] if i + 1 < len(s["shots"]) else None)
            x = openhand.meant(meals.meant(blocked.still_in(blocked.meant(x, world, place), packed, place) if not real else blocked.meant(x, world, place), world, place, s["shots"][i + 1] if i + 1 < len(s["shots"]) else None), world, place, before)
            x = having.meant(hauling.meant(stays.meant(x, world, before, place), world, place), world, before, place)
            x = gestures.one_door(gestures.meant(x, place), world)
            prior = x = holdopen.meant(having.ends(goeson.meant(aimed.meant(x, world, place))), before, world, place)
            x = lasting.not_again(lasting.walks_in(x, (world.get("hole") or {}).get("place") == place), world, pose, place)
            for who in [w for w, when in (x.get("stoop") or {}).items() if when == "now"]:      # what they had falls down: both hands go to the back
                for w in world.values():
                    if w.get("held") == who:
                        if size(w["kind"])[2] > .25:                # seen in the arms till then: the back went with nothing in them (cartoon 89, shot 12)
                            x = dict(x, lets_go={who: w["kind"]}, things=[t for t in x["things"] if t["kind"] != w["kind"]])
                        w.update(held=None, on=None, spot="floor")
                drops = next((t["kind"] for t in x["things"] if not x.get("lets_go") and can(t["kind"]) and size(t["kind"])[2] > .25 and acted.DROPS_IT.search(f"{x.get('touch') or ''}. {x.get('shows') or ''}")), None)
                x = dict(x, cast=[dict(c, holds=None) if c["who"] == who else c for c in x["cast"]], **({"lets_go": {who: drops}} if drops else {}))
            acts = relations.off_the_head(relations.on_top([dict(a) for a in x.get("action") or []], x), world, x["cast"])
            if any(a["do"] == "eat" for a in acts):                # what he eats goes to his mouth: not a cookie there as well (cartoon 62, shot 3)
                x = dict(x, things=[t for t in x["things"] if t["spot"] != "in front of face"])
            on = ON_IT.search(x.get("say") or "")
            on = on and SAID_AS.get(on.group(1).lower(), on.group(1).lower())
            if on in FURNITURE.get(place, {}):                     # "waking up on your couch": on it, not on the floor in front of it
                c = next((c for c in x["cast"] if c["does"] in ("sleep", "sit") and pose.get(c["who"], {}).get("to") != on and not any(c["who"] in (a.get("who"), a.get("to")) for a in acts)), None)
                if c:
                    acts.append({"who": c["who"], "do": "lie" if on == "bathtub" and c["does"] == "sleep" else "sit", "what": None, "to": on, "with": None, "ends": "", "text": "", "word": ""})
            acted.in_the_bed(x, acts, world, pose, place)
            if place == "living_room":
                _on_the_couch(x, acts, pose, couched)
                couched |= {who for who, p in pose.items() if p.get("to") == "couch"}
            if not acts and not world and not pose and not any(c["does"] == "sit" for c in x["cast"]) and not WEARS.search(x.get("say") or "") and not any(relations.worn_on(c.get("wears")) for c in x["cast"]) and not any(c["holds"] in (*(x.get("tint") or {}), "pizza slice") for c in x["cast"]) and not any(t["kind"] in WALLED or t["kind"] in ("notice", "tv") for t in x["things"]):
                shots.append(x)
                continue
            if x.get("walled") and "box wall" in world:             # as high as the door, whatever a shot that showed it from elsewhere said
                world["box wall"].update(size=1.0, state="whole", place=place, spot="back", on=None, held=None)
            for k in x.get("gone") or []:
                if not lasting.stays(SAID_AS.get(k, k), x, world):
                    world.pop(SAID_AS.get(k, k), None)
            if lasting.CLEARED.search(x.get("say") or "") and not any(a["do"] == "drive through" for a in acts):      # towed away, or the wall is fixed
                crashed.pop(place, None)
                for k in [k for k, w in world.items() if w.get("in_wall") and w["place"] == place]:
                    world.pop(k)
            cast, here = [dict(c) for c in x["cast"]], {c["who"]: c for c in x["cast"]}
            for a in acts:                                         # "stuck in the window" and "waving from the window" aren't the same
                if a["do"] == "get stuck" and "stuck" not in x["say"].lower() and "lean out" in asked(x["say"]):
                    a["do"] = "lean out"
            for a in acts:                                         # from here on its two halves lie beside them
                if a["do"] == "land on" and a.get("what") and _splits(x, a):
                    a["ends"] = "splits in two"
            acts = relations.tucked(acts, cast, world)
            if x.get("whole"):                                     # everybody in it is planned: nobody still lies in the bed from three jokes ago (story 39), unless what they do now goes on from it
                now = {n for a in acts if a["do"] in relations.KEPT for n in (a.get("who"), a.get("to"))}
                for who, p in list(pose.items()):
                    if p["do"] != "land on" and not now & {p.get("who"), p.get("to")} and not relations.stays(p, x) and not (p["do"] == "sit" and (p.get("to") in ((x.get("must") or {}).get("things") or []) or here.get(who, {}).get("does") == "sit") and who in here and here[who]["does"] in ("stand", "sit") and not any(who in (a.get("who"), a.get("to")) and not _seated_too(a, p) for a in acts)):      # she watched it all from the couch, and the couch has to be in it (cartoon 70, shot 41)
                        pose.pop(who)
            for who, p in list(pose.items()):                      # it split and they walk off: they don't sit between the halves any longer (story 49)
                c = next((c for c in cast if c["who"] == who), None)
                if c and p["do"] == "land on" and IN_TWO.search(p.get("ends") or "") and _walks(c["does"]):
                    pose.pop(who), world.pop(p["what"], None)
            touched = {n for a in acts for n in (a.get("what"), a.get("to"), a.get("with")) if n}
            for k, w in list(world.items()):                       # the halves of what broke in the hands are thrown away; from then on it's another one
                if w["state"] == "broken" and w.get("held") and not re.search(r"\b(?:broken?|broke|hal(?:f|ves)|pieces?|snap\w*|fix\w*|glue\w*)\b", x["say"], re.I):
                    world.pop(k)
            if BLANK.search(x.get("shows") or "") and world.get("paper", {}).get("text"):
                world["paper"]["text"] = ""                         # another sheet, not the letter from before
            things, grown = [], set()
            for t in x["things"]:
                kind = "notice" if (t["kind"] == "sign" or t["kind"] == "tag" and world.get("notice", {}).get("on") in here) and "notice" in world and (not t["text"] or t["text"] in ("SORRY", "NEW") or t["text"] == world["notice"].get("text")) else t["kind"]
                kind = kind if kind == "sign" and t["text"] and world.get("notice", {}).get("on") in _everybody() and t["text"] != world["notice"].get("text") else SAID_AS.get(kind, kind) if SAID_AS.get(kind) in world or SAID_AS.get(kind) in touched else kind
                if BROKEN_DOOR.search(kind) and world.get("door", {}).get("state") == "broken":      # it lies there already: not a second one, in another colour, with a hole in it (cartoon 56, shots 17 to 20)
                    world["door"].update(place=place, new=True)
                    continue
                old = world.get(kind)
                if old and kind in relations.MANY and t["size"] >= 1.6 * old["size"] and not old.get("held") and kind not in touched:
                    world.pop(kind)                                 # two boxes have become towers of them: the plan's heaps, not the little stack from before (cartoon 48, shot 20)
                    old, grown = None, grown | {kind}
                if kind in grown:
                    things.append(t)
                    continue
                if kind in FURNITURE.get(place, {}) and kind not in touched and not old:
                    continue                                       # the room has one
                if old and t["color"] and old["color"] and _another(t["color"], old["color"]) and kind not in WALLED:
                    world.pop(kind)                                # another one: the new hammer isn't the broken one
                    old = None
                elif old and t["color"]:
                    old["color"] = old["color"] or t["color"]
                if t["kind"] == "tag" and any(a.get("what") == "notice" and a["to"] in here for a in acts):
                    continue                                       # it's only being put on now
                if old and (old["place"] == place or old.get("on") in here or old.get("held") in here):
                    continue                                       # it's known: shown as it was left, below
                if kind in WALLED or kind in ("notice", "tv", "toilet", "bathtub", "pizza slice") or kind in touched:
                    if t.get("start", 1) or kind not in world:
                        world[kind] = {"kind": kind, "place": place, "spot": t["spot"], "size": min(t["size"], 1.3) if size(kind)[2] < .6 else t["size"], "color": t["color"], "text": t["text"], "on": "wall" if kind == "notice" and t["spot"] == "wall" else None, "held": None,
                                       "state": "whole", "open": 0, "new": True}
                    continue
                things.append(t)
            if WEARS.search(x.get("say") or "") and "cone" not in touched and world.get("cone", {}).get("on") is None and cast:
                things = [t for t in things if t["kind"] != "cone"]
                _entry(world, "cone", place, held=None, on=_whom(WEARS.sub("", x["say"]), list(here)) or cast[0]["who"], spot="head")
            for c in cast:                                         # the plan says they have it on
                if c.get("wears") and not relations.material(c["wears"]) and relations.worn_on(c["wears"]) and c["wears"] not in touched and world.get(c["wears"], {}).get("on") is None and world.get(c["wears"], {}).get("off") != c["who"]:
                    things = [t for t in things if t["kind"] != c["wears"]]
                    w = _entry(world, c["wears"], place, held=None, on=c["who"], spot="head")
                    if c["wears"] in perform.FOOD and FLATTENED(c["wears"]).search(acted.told(x)):
                        w["flat"] = True
            for c in cast:                                         # what is on their head isn't in their hand too
                if world.get(c["holds"], {}).get("on") == c["who"] and c["holds"] not in touched:
                    c["holds"] = None
            for c in cast:
                w = world.get(c["holds"])
                if w and w.get("held") in here and w["held"] != c["who"] and any(a["do"] == "pick up" and a.get("what") == c["holds"] and a["who"] == c["who"] for a in acts):
                    c["holds"] = None                               # they take it from the other one now
                elif c["holds"] == "pizza slice" and not w and not any(a.get("what") == "pizza slice" and a["do"] in ("pick up", "give") for a in acts):
                    _entry(world, "pizza slice", place, held=c["who"])
            if world.get("paper", {}).get("on") == "door" and "paper" not in touched and world.get("door") and any(c["holds"] == "paper" for c in cast):      # another page: the one on the door stays there (cartoon 77, shots 29 to 35)
                if any(c["holds"] == "paper" and (c.get("text") or "").strip() not in ("", world["paper"].get("text")) for c in cast):
                    world["door"]["under"] = world.pop("paper").get("text") or ""
                    c = next(c for c in cast if c["holds"] == "paper")
                    _entry(world, "paper", place, held=c["who"], text=c.get("text") or "")
            for c in cast:                                         # the page he carried has words now that he shows it
                w = world.get(c["holds"])
                if w and c["holds"] in ("paper", "notice") and c.get("text") and (w.get("held") in (None, c["who"]) or w["held"] not in here and labels.words(c["text"]) != labels.words(w.get("text"))):
                    w["text"] = c["text"]
            for c in cast:                                         # a thing somebody holds isn't somewhere else too, and doesn't vanish from the hand
                if c.get("phone"):
                    continue                                       # everybody has a phone of their own
                held = next((w for w in world.values() if w.get("held") == c["who"]), None)
                if c["holds"] and _held_as(c["holds"]) in world and world[_held_as(c["holds"])].get("held") != c["who"]:
                    w = world[_held_as(c["holds"])]
                    if w["state"] == "whole":
                        w.update(held=c["who"], on=None, place=place)
                    held = w
                acting = any(a["who"] == c["who"] and not a.get("kept") for a in acts)
                if held and held["place"] != place and not c["holds"] and held["kind"] not in touched:
                    held.update(held=None, spot="floor")            # it stayed where they were
                    held = None
                if held and held["kind"] in aimed.LUGGAGE and not c["holds"] and held["kind"] not in touched and c["who"] == x.get("doer") and aimed.sets_down(x, held["kind"]):      # beside them, while both hands do the talking (scoreboard 3, cartoon 38, shots 42 to 44)
                    held.update(held=None, on=None, spot="floor", place=place)
                    held = None
                if held and not c["holds"] and c["who"] == x.get("doer") and held["kind"] not in touched and carryon.needs_hands(x, held["kind"]):      # a pillow stayed in his arms while he waved, smacked his forehead and lifted a table (cartoon 74, shots 16, 30 and 31)
                    on_bed = any(w["kind"] == "bed" and w["place"] == place for w in world.values()) and re.search(r"\bbed\b", f"{x.get('deed') or ''} {x.get('touch') or ''}", re.I)
                    held.update(held=None, on="bed" if on_bed else None, spot=None if on_bed else "floor", place=place)
                    held = None
                if held and not c["holds"]:
                    if (x.get("put_by") or {}).get(c["who"]) == held["kind"] and held["kind"] not in touched:
                        carryon.displaced(world, held, x, c["who"])
                    elif acting or held["kind"] in touched or place == held["place"] and {c["does"], (c.get("next") or {}).get("does")}.isdisjoint(HANDS_ON_FACE):
                        c["holds"], c["text"], c["still_has"] = held["kind"], c.get("text") or held.get("text") or "", True
                    else:                                          # both hands are needed: it was put down
                        carryon.displaced(world, held, x, c["who"])      # where they had it last: a plate from the living room doesn't lie in the street (cartoon 38). A letter or money is put away instead (carryon.py)
                elif held and c["holds"] != held["kind"]:
                    carryon.displaced(world, held, x, c["who"])
                if held and held.get("held") == c["who"]:
                    held["place"] = place                          # it came along
            again = {a["who"] for a in acts if a["do"] in ("sit", "lie") and ((pose.get(a["who"]) or {}).get("do") == a["do"] or a["to"] == "bathtub" and (pose.get(a["who"]) or {}).get("do") in ("sit", "lie", "lay")) and pose[a["who"]].get("to") == a["to"]}      # they sit there already: up and down again looked like a second time
            acts = [a for a in acts if not (a["do"] in ("sit", "lie") and a["who"] in again)]
            moved = {a["who"] for a in acts if a["do"] in ("sit", "lie", "get stuck", "lean out", "hide behind")} | {a["to"] for a in acts if a["do"] in ("land on", "lay")}
            seats = lasting.takes_seat(dict(x, action=acts), pose, place)
            acts = seats + acts
            relations.base(acts, pose, x, here, place)
            still = relations.kept(pose, dict(x, cast=cast), here, place, acts)
            for who in [w for w, p in pose.items() if p["do"] == "get stuck" and acted.out_of_window(x, w)]:      # flat on the rug, and for four more shots he was back in the window (cartoon 80, shots 30 to 33)
                pose.pop(who)
            for who, p in list(pose.items()):                      # who sat down still sits there
                c = here.get(who)
                if p["do"] in relations.KEPT:
                    continue
                under = p["do"] == "land on"                       # crawling doesn't get anybody out from under a couch
                if under and world.get(p["what"], {}).get("over") == who and not relations.FREED.search(x["say"]):      # and neither does struggling with it
                    if any(a["who"] == who and a["to"] == p["what"] for a in acts):
                        acts = [a for a in acts if not (a["who"] == who and a["to"] == p["what"])]
                        p = dict(p, wriggle=True)
                if under and c and aimed.still_under(x, who) and c["does"] in ("run", "walk", "jump", "sneak"):      # "run over by dessert" isn't running (scoreboard 3, cartoon 38, shot 21)
                    for q in (c, next(q for q in cast if q["who"] == who)):
                        q.update(does="stand", next=None)
                if under and (aimed.up_again(x, who) or any(a["who"] == who and a["do"] == "pick up" and a.get("what") == p["what"] for a in acts)):               # the plan has them on their feet: the couch has let go of them
                    world.get(p["what"], {}).pop("over", None)
                if under and world.get(p["what"], {}).get("over") != who:
                    pose.pop(who)
                elif who in moved or c and (who not in again and c["does"] in ("walk", "run", "sneak", "jump", "stand up", *(() if under else ("crawl", "trip", "fall")), "fly", "climb", "dance") or any(a["who"] == who and who not in again and not _seated_too(a, p) and not (under and a["to"] in (None, who)) or a["to"] == who and a["do"] in ("push", "drag") for a in acts)):
                    pose.pop(who)
                    if under:
                        world[p["what"]].pop("over", None)
                elif p["do"] == "hide behind" and (c and c["does"] not in perform.QUIET_THERE or not perform.HIDDEN.search(x["say"] + " " + str(x.get("shows"))) and c):
                    pose.pop(who)                                   # out they come
                elif c:
                    acts.insert(0, dict(p, kept=True, by=None, **({"slides": True} if under and aimed.gets_out(x) else {})))
            for c in cast:                                          # a hand on the heart doesn't get anybody up from the chair they're told to sit in
                mine = [a for a in acts if a["who"] == c["who"]]
                chair = next((t["kind"] for t in x["things"] if relations.seat(t["kind"]) and (t["spot"] == c["spot"] or len(cast) == 1)), None)
                if chair and c["does"] == "sit" and mine and all(_seated_too(a, {"do": "sit"}) for a in mine):
                    acts.insert(0, {"who": c["who"], "do": "sit", "what": None, "to": chair, "with": None, "ends": "", "text": "", "word": "", "kept": True, "by": None})
            acts = still + acts
            acts = acted.in_window(acts, pose, x, jammed)
            for a in acts:                                         # what's written on it when it's already in their hands
                c = next((c for c in cast if a.get("what") and c["who"] == a["who"] and _held_as(c["holds"]) == a["what"]), None)
                if c and c.get("text") and not a.get("text"):
                    a["text"] = c["text"]
            before = {k: dict(w) for k, w in world.items()}
            for a in seats:
                pose[a["who"]] = {k: v for k, v in a.items() if k not in ("kept", "by")}
            snug = {w for w in snug if wears.get(w) == "blankets"}
            for c in cast:
                c["snug"] = c["who"] in snug
            for a in acts:
                if a["do"] == "wrap" and lasting.swaddled(x, a) and not lasting.uses_hands(scenes, x.get("say"), a["to"]):
                    a["tight"] = True
                    snug.add(a["to"])
            for a in acts:
                if not a.get("kept"):
                    if gestures.falls(x, a):
                        a["falls"] = True
                    elif gestures.comes_off(x, a):
                        a.update(comes_off=True, do="drag", what=None, to="door")
                    if a["do"] == "throw" and _goes_out(x, a.get("to")):
                        a["gone_out"] = True
                    _after(a, world, pose, place, here)
                    relations.after(a, pose, place, dict(x, cast=cast))
                if a["do"] == "rise" and a["to"] in world:
                    world[a["to"]]["up"] = a["who"]                 # it's still up there with them
                elif a["do"] == "land on" and a.get("what") in world:
                    world[a["what"]].pop("up", None)
                    if _splits(x, a):                               # in two when it lands, and not whole again a moment later (cartoon 88, shot 11)
                        world[a["what"]]["state"] = "broken"
            for c in cast:                                         # still up their hoodie since an earlier shot
                c["belly"] = next((k for k, w in before.items() if w.get("hidden") == c["who"]), None)
            said, show, asks = x["say"].lower(), [], {t["kind"] for t in x["things"]}
            for k, w in before.items():
                if k not in touched and w.get("up") and w["up"] not in here:
                    continue                                        # never the empty chair of somebody who is still up on it
                on_wall = k in WALLED or w.get("on") in WALLED
                if (w.get("hidden") or w.get("over") and w["over"] not in here or w.get("spot") == "head" and w.get("on") not in here) and k not in touched:
                    continue
                if w.get("held") or w.get("on") in here:
                    if w.get("on") in here or w.get("held") in here:
                        show.append(w)
                elif w["place"] == place:
                    if k in VEHICLES and not w.get("in_wall") and not (k in touched or k in asks or x["camera"]["on"] == k or re.search(rf"\b{k}s?\b", said) or any(q.get("on") == k and n in touched for n, q in before.items())):
                        continue                                    # it drove on; a parked one only fills the picture
                    about = k in touched or k == "door" and k in asks or w.get("on") in touched or w.pop("new", False) or any(q in said for q in (k, "sign" if k == "notice" else k)) or x["camera"]["on"] == k
                    if not on_wall or about:
                        show.append(w)
            for w in [w for w in show if w.get("on") in WALLED and w["on"] in before and before[w["on"]] not in show]:
                show.append(before[w["on"]])                       # the door it hangs on
            if before.get("door") in show:                          # and what hangs on the door is there whenever the door is: his two notes came and went for twenty shots (cartoon 77)
                show += [w for w in before.values() if w.get("on") == "door" and w["place"] == place and w.get("state") != "broken" and w not in show]
            for w in world.values():
                w.pop("new", None)
            for kind, (color, state) in (x.get("tint") or {}).items():
                if kind in world:
                    world[kind]["color"] = color
                who = next((c["who"] for c in cast if c["holds"] == kind), None)
                show = [dict(w, color=color) if w["kind"] == kind else w for w in show]
                if who and kind not in [w["kind"] for w in show]:   # only for this picture
                    show.append(_entry({}, kind, place, held=who, color=color, state=state))
            left = before.get("door") if place == "street" else None
            wide_open = {"door_open": True} if left and left.get("open") and left["place"] == place and left.get("state") == "whole" and left not in show else {}      # behind them the house still has its door open (cartoon 67, shot 29)
            shots.append(dict(x, cast=cast, things=things, action=acts, world=show, **wide_open))
            for a in acts:
                if a.get("frees"):
                    pose.pop(a["to"], None)
            for who, p in list(pose.items()):                       # it's lifted off in this shot: from the next one on they're free
                if p["do"] == "land on" and lasting.LIFTED.search(x.get("say") or "") and not any(a["do"] == "land on" and not a.get("kept") for a in acts):
                    pose.pop(who)
                    (world.get(p["what"]) or {}).pop("over", None)
        out.append(dict(s, shots=[basics.alone(x) for x in shots]))
        if real:
            world, pose, wears = real
        else:
            for k in VEHICLES:
                if (world.get(k) or {}).get("in_wall"):
                    crashed.setdefault(world[k]["place"], {})[k] = world[k]["size"]
            for who in {c["who"] for x in shots for c in x["cast"]}:
                lying.pop(who, None)
            lying.update({who: (place, p) for who, p in pose.items() if p["do"] == "land on"})
    return acted.still_sat(out)


FREED = re.compile(r"\b(?:free|loose|unstuck|pop\w* out|falls? (?:in|out|through)|pull\w* (?:you|him|her) (?:in|out)|tumbl\w*|get\w* out|crawl\w* (?:in|out)|climb\w* (?:in|out))\b", re.I)


def _brought(pose, before, s):
    """How people are still held at the start of a scene: under the couch or on somebody's shoulders in the same place, and in the window when it's only seen from its other side now
    (cartoon 28: stuck in it on the street, and one shot later he stood free in the room)."""
    out = {who: p for who, p in pose.items() if p["do"] in ("land on", *relations.KEPT) and before == s["place"]}
    first = s["shots"][0] if s["shots"] else None
    if first and before == s["place"]:                              # nobody gets up between two shots to sit down in the same chair again
        out.update({who: p for who, p in pose.items() if who not in out and relations.stays(p, first)})
    if first and before != s["place"]:                              # he takes him along up there: nobody climbs down and is hoisted up again on the way (cartoon 62, shot 16)
        again = [relations.pair(a) for a in first.get("action") or [] if relations.pair(a)]
        out.update({who: dict(p, place=s["place"]) for who, p in pose.items() if relations.pair(p) in again})
    if first and before and (before == "street") != (s["place"] == "street") and s["place"] not in ("town", "space", "rooftop") and not FREED.search(first.get("say") or ""):
        here = {c["who"]: c for c in first["cast"]}
        for who, p in pose.items():
            if p["do"] == "get stuck" and who in here and here[who]["does"] not in GOING:
                out[who] = dict(p, ends="")                         # head and arms on the side we're on
    return out


GOING = ("walk", "run", "sneak", "jump", "sit", "sleep", "fall", "dance")


def stage_aside(s):
    from builder import stage
    return stage.aside(s)


def _two_of_them(scenes):
    """What is snapped and then there again whole is a new one: each keeps one colour of its own through the story, so nobody takes the new one for the old one."""
    shots = [x for s in scenes for x in s["shots"]]
    for kind in ("hammer", "pan", "knife"):
        cut = next((i for i, x in enumerate(shots) if any(a["do"] == "snap" and a.get("what") == kind for a in x.get("action") or [])), None)
        if cut is None:
            continue
        came = next((i for i, x in enumerate(shots) if i > cut and re.search(r"\b(?:new|another|replacement|other) (?:one|" + kind + r")\b", x["say"], re.I)), cut + 1)
        mine = [[t["color"] for x in part for t in x["things"] if t["kind"] == kind and t.get("color")] for part in (shots[:came], shots[came:])]
        new = next(iter(mine[1]), "")
        old = next((c for c in mine[0] if not new or _another(c, new)), WORN)
        wear = {id(x): old if i < came else new for i, x in enumerate(shots)}
        scenes = [dict(s, shots=[dict(x, things=[dict(t, color=wear[id(x)]) if t["kind"] == kind and wear[id(x)] else t for t in x["things"]], **({"tint": {**x.get("tint", {}), kind: (wear[id(x)], "broken" if cut < next(i for i, q in enumerate(shots) if q is x) < came else "whole")}} if wear[id(x)] else {})) for x in s["shots"]]) for s in scenes]
        shots = [x for s in scenes for x in s["shots"]]
    return scenes


def _another(a, b):
    """Two colours too far apart to be the same thing: a brown hammer and a white one, not two whites."""
    try:
        return sum(abs(int(a.lstrip("#")[i:i + 2], 16) - int(b.lstrip("#")[i:i + 2], 16)) for i in (0, 2, 4)) > 120
    except ValueError:
        return a.lower() != b.lower()


def _entry(world, kind, place, **k):
    w = world.setdefault(kind, {"kind": kind, "place": place, "spot": None, "size": 1.0, "color": "", "text": "", "on": None, "held": None, "state": "whole", "open": 0})
    if w["place"] != place:                                         # it's here now: the truck from the street kept its old address and was gone from the living room it had crashed into (cartoon 53)
        w["place"] = place
        w.pop("in_wall", None)
    w.update(k)
    return w


def _walks(does):
    from builder import stage
    return stage._goes(does)


def _after(a, world, pose, place, here):
    """How an action leaves things. a["from"] keeps how its thing was before."""
    do, who, what, to = a["do"], a["who"], a.get("what"), a.get("to")
    if a.get("off"):
        a["from"] = {}
        return
    a["from"] = {k: dict(world[k]) for k in (what, to, a.get("with")) if k in world}
    if a.get("bell"):
        a["from"] = {}
        return
    if a.get("way") == "in" and what:
        _entry(world, what, place, held=who, on=None, spot=None)
    if a.get("way") == "out" and what:                              # it goes along
        _entry(world, what, "street", held=None, on=None, spot="floor")
    if a.get("aim") or a.get("own") or a.get("way") and (world.get("door") or {}).get("state") in ("broken", "loose"):
        if to and to not in here and to != "door":
            _entry(world, to, place)
        if a.get("own") and a.get("with"):
            _entry(world, a["with"], place, held=who, on=None)
        return                                                      # nothing was touched
    if a.get("comes_off") or a.get("falls"):
        _entry(world, "door", place, state="loose" if a.get("comes_off") else "broken")
        return
    if a.get("text") and what:
        _entry(world, what, place, text=a["text"])
    if what in world:
        world[what].pop("over", None), world[what].pop("hidden", None)
        if do == "put":
            world[what].pop("off", None)
        if do in ("tear off", "pick up") and world[what].get("on") in here and world[what]["on"] != who:
            world[what]["off"] = world[what]["on"]                  # taken off them: a plan that still says they wear it doesn't put it back (story 68, shot 42)
    if do == "tear off" and "fall" in str(a.get("ends")):
        _entry(world, what, place, held=None, on=None, spot="floor")
    elif do in ("pick up", "tear off"):
        _entry(world, what, place, held=who, on=None)
    elif do == "shake" and rattles(to):
        _entry(world, to, place, held=who, on=None)
    elif do == "kiss":
        if to not in here:
            _entry(world, to, place, held=who, on=None)
    elif do == "drop" and what == "money" and "fl" in str(a.get("ends")):
        world.pop(what, None)                                       # it flew away
    elif do == "drop":
        _entry(world, what, place, held=None, on=None, spot="floor", state="broken" if what in ("glass", "bottle", "vase", "cake") else world.get(what, {}).get("state", "whole"))
    elif do == "hide":
        _entry(world, what, place, held=None, on=None, hidden=who)
    elif do == "snap":
        _entry(world, what, place, held=who, on=None, state="broken")
    elif do == "run over":
        _entry(world, what, place, held=None, on=None, spot=None, in_wall=False)
    elif do == "land on":
        _entry(world, what, place, held=None, **({"on": to, "spot": "head"} if a.get("caps") else {"on": None, "spot": "floor"}))
        if size(what)[2] * size(what)[0] > BURIES or a.get("flat") or IN_TWO.search(a.get("ends") or ""):
            for w in world.values():                                # thrown out of their hands, unless it split in two around them
                if w.get("held") == to and not IN_TWO.search(a.get("ends") or ""):
                    w.update(held=None, spot="right")
            world[what]["over"] = to
            pose[to] = {**{k: a.get(k) for k in ("who", "do", "to", "ends", "what", "with", "text", "word")}, **({"flat": True} if a.get("flat") else {})}
    elif do == "attach":
        _entry(world, what, place, held=None, on=to, spot="top" if a.get("tops") else None)
        if to in WALLED:
            _entry(world, to, place)
    elif do == "put" and to in here:
        _entry(world, what, place, held=None, on=to, spot="head")
    elif do == "break through":
        _entry(world, to, place, state="broken")
    elif do == "drive through":
        world.pop("wall", None)
        _entry(world, "hole", place, spot="wall", on=None, size=1.7)
        if what:
            _entry(world, what, place, held=None, on=None, spot=None, **({"in_wall": True} if relations.inside(place) else {}))
    elif do == "put":
        _entry(world, what, place, held=None, on=to if (can(to) or to in FURNITURE.get(place, {})) and (to not in WALLED or size(what)[1] < .1) else None, spot=to if to not in WALLED else "front door" if place == "street" else to)      # a parcel at a door stands on the ground in front of it: it hung in the middle of it (cartoon 59, shot 18)
    elif do == "give":
        _entry(world, what, place, held=to, on=None)
    elif do == "throw":
        whole = not _shatters(a)
        _entry(world, what, place, held=None, on=None, spot="floor", state="whole" if whole else "broken")
        if a.get("gone_out"):                                       # out of the window: it isn't in the room any more
            world.pop(what, None)
            _entry(world, "window", place, state="broken")
        if to and can(to) and "break" in a["ends"]:
            _entry(world, to, place, state="broken")
    elif do == "fall onto":
        if to in perform.WEAK and (to in world or to == "table"):
            _entry(world, to, place, state="broken")
        if to == "chair":                                           # from here on they sit in what is left of it
            pose[who] = {"who": who, "do": "sit", "to": "floor", "ends": "in the wreck", "what": None, "with": None, "text": "", "word": ""}
    elif do in ("smash", "explode"):
        _entry(world, to, place, state="broken")
        if to == "wall":
            world.pop("wall", None)      # from then on it's the hole in the room, not a wall to look at
            _entry(world, "hole", place, spot="wall", on=None, size=1.7)
    elif (do in ("hit", "kick", "push") or do in ("poke", "tap", "touch") and "tip" in str(a.get("ends"))) and to and can(to) and (do != "push" or to not in here and "tip" in a["ends"]):
        if "break" in a["ends"]:
            _entry(world, to, place, state="broken")
        elif "tip" in a["ends"]:
            _entry(world, to, place, state="tipped")
        elif to == "door" and "open" in a["ends"]:
            _entry(world, to, place, open=70)
    elif do in ("open", "close", "slam", "try"):
        _entry(world, to, place, open=70 if do == "open" else 0)
    elif do == "set":                                               # it shows the new number from then on
        _entry(world, to, place, on="wall", **({"text": a["text"]} if a.get("text") else {}))
    elif do in ("offer", "clutch", "unfold"):
        _entry(world, what, place, held=who, on=None)
    elif do == "eat":
        if what in perform.FOOD:
            world.pop(what, None)                                   # eaten
            if a.get("leaves"):                                     # or what he left of it (meals.py)
                _entry(world, what, place, held=who, on=None, left=a["leaves"], all=a.get("all"), off=((a.get("from") or {}).get(what) or {}).get("off"), mouth=(a.get("to") or who) if a.get("hangs") else None)
        else:
            _entry(world, what, place, held=who, on=None)
    elif do == "plant":
        _entry(world, what, place, held=None, on=None, spot="right", size=perform.PLANTED)
    elif do == "lay":
        pose[to] = {**{k: a.get(k) for k in ("ends", "with", "text", "word")}, "who": to, "do": "lie", "to": what, "what": None}
        if what in MOVABLE and what not in FURNITURE.get(place, {}):
            _entry(world, what, place)
    elif do in ("sit", "lie", "get stuck", "lean out", "hide behind"):
        pose[who] = {k: a.get(k) for k in ("who", "do", "to", "ends", "what", "with", "text", "word")}
        if to in MOVABLE and to not in FURNITURE.get(place, {}):
            _entry(world, to, place)
    elif do not in VERBS and any(q.get("now") == "takes" for q in moves.get(do)["steps"]) and to not in here:
        _entry(world, to, place, held=who, on=None)
    if a.get("with") and who and do == "break through":
        _entry(world, a["with"], place, held=None, on=None, spot="right")
    elif a.get("with") and who:
        _entry(world, a["with"], place, held=who, on=None)


def _shatters(a):
    return a["what"] in ("glass", "bottle", "vase", "cake") and a["to"] not in ("couch", "bed") or "break" in a["ends"] and not can(a["to"])


# ------------------------------------------------------------------------------------------ the choreography
WITH_THE_FEET = ("kick", "stomp")
HOLD_AT = {"R": (-.24, -.36, .98), "L": (.24, -.36, .98)}          # in front of the belly, off the face


class _Scene:
    """One shot being planned: where everybody is, whose hand has what, and all the keys so far."""

    def __init__(self, order, shot, seconds, place):
        self.shot, self.n, self.place = shot, seconds, place
        self.cast = {c["who"]: c for c in order["cast"]}
        self.objects, self.contacts, self.blasts, self.see, self.placed = {}, [], [], [], False
        self.wall, self.shake, self.has, self.hearts = None, False, {}, None
        self.rides, self.loads, self.floor, self.decks, self.faces, self.above = {}, {}, {}, [], [], 0      # who is on whom, how high somebody stands, what takes people along (relations.py)
        self.props = [p for p in order.get("props") or [] if "at" in p]
        self.loose = []                                             # more of the same, drawn and then forgotten: single bills, the first boxes of an avalanche
        self.stars, self.keys = [], []                              # keys: ((x, y, z), when) that must not be under the caption
        self.tall = {"gus": .98, "wife": .97, "neighbor": .86, "cop": 1.03, "mailman": .97, "boss": 1.05, "brother": 1.1}

    def h(self, who):
        return self.tall.get(who, 1.0) * (self.cast[who].get("scale", 1) if who in self.cast else 1)

    def beats(self, who):
        c = self.cast[who]
        if "beats" not in c:
            c["beats"] = {}
            down = "kneel" in (c["does"], (c.get("next") or [None])[0])      # what the hands do doesn't get anybody up from their knees (cartoon 37, shots 30, 31 and 42)
            c["does"], c["was"] = "kneel" if down else "stand", c["does"]
            if c.get("next"):
                c["was_next"] = c.pop("next")
        return c["beats"]

    def go(self, who, rows):
        """[t, x, y, turn]..."""
        b, c = self.beats(who).setdefault("root", []), self.cast[who]
        if c["does"] == "kneel" and c.get("knelt") and rows and any(a.get("who") == who and a["do"] in bodies.IN_PLACE and a.get("to") in self.cast and not a.get("kept") for a in self.shot.get("action") or []) and math.hypot(rows[-1][1] - c["at"][0], rows[-1][2] - c["at"][1]) < 1.6:
            c["at"] = [round(v, 3) for v in rows[-1][1:3]]          # on their knees right beside them already, and they stay down (cartoon 33, shot 29)
            rows = [[0, *rows[-1][1:]]]
        if c["does"] == "kneel" and any(math.hypot(r[1] - c["at"][0], r[2] - c["at"][1]) > .12 for r in rows):
            c["does"] = "stand"                                     # they go somewhere
            c.pop("knelt", None)
        for r in rows:
            if b and r[0] <= b[-1][0]:
                r = [b[-1][0] + .02, *r[1:]]
            b.append([round(v, 3) for v in r])

    def at(self, who):
        while who in self.rides:                                    # wherever whoever carries them is
            who = self.rides[who][0]
        c = self.cast[who]
        b = (c.get("beats") or {}).get("root")
        return tuple(b[-1][1:3]) if b else tuple(c["at"])

    def turn(self, who):
        b = (self.cast[who].get("beats") or {}).get("root")
        return b[-1][3] if b else self.cast[who]["turn"]

    def hand(self, who, side, *rows):
        keys = self.beats(who).setdefault(side, [])
        for t, goal in rows:
            if keys and t <= keys[-1][0]:
                t = keys[-1][0] + .02
            keys.append([round(t, 3), goal])

    def look(self, who, *rows):
        keys = self.beats(who).setdefault("look", [])
        for t, at in rows:
            if keys and t <= keys[-1][0]:
                t = keys[-1][0] + .02
            keys.append([round(t, 3), at])

    def touch(self, t, who, hand, what, at=None, on=None, tool=0):
        self.contacts.append({"t": round(t, 3), "who": who, "with": hand, "what": what, **({"on": on} if on else {"at": [round(v, 3) for v in at]}), **({"tool": tool} if tool else {})})

    def event(self, kind, t, do, **k):
        if kind == "sign" and do == "held" and k.get("hand") != "both" and k.get("mode") == "up":      # in one hand it's held by its post, under the board
            k["off_by"] = [0, 0, -size(kind)[3] * self.objects[kind]["size"]]
        self.objects[kind]["events"].append({"t": round(t, 3), "do": do, **k})


def _yaw(a, b, most=105):
    """The turn that faces from a to b, never quite away from us."""
    d = math.degrees(math.atan2(b[0] - a[0], -(b[1] - a[1])))
    return max(-most, min(most, d))


def _w(x, y, z):
    return {"w": [round(x, 3), round(y, 3), round(z, 3)]}


def _b(x, y, z, **k):
    return {"b": [x, y, z], **k}


def fit(steps, seconds, word=None):
    """Start times for steps [(name, wanted, least, may be left out)] in the time there is. Steps at the front go first when it's too short: the end is
    always shown. word = when the last step should land. Returns {name: (from, to)}."""
    steps = [s for s in steps if s]
    while len(steps) > 1 and sum(s[2] for s in steps) > seconds and any(s[3] for s in steps):
        steps.pop(next(i for i, s in enumerate(steps) if s[3]))
    want, least = sum(s[1] for s in steps), sum(s[2] for s in steps)
    if least >= seconds:
        lengths = [s[2] * seconds / least for s in steps]
    else:
        u = min(1.0, (seconds - least) / max(1e-6, want - least))
        lengths = [s[2] + (s[1] - s[2]) * u for s in steps]
    t = max(0.0, min(seconds - sum(lengths), (word if word is not None else 0) - sum(lengths)))
    out = {}
    for s, n in zip(steps, lengths):
        out[s[0]] = (t, t + n)
        t += n
    return out


def _put_there(S, w, spots, place, cast_x):
    """The first position of a thing from its record: (x, y, z), its rotation."""
    from builder import acted
    kind, (wide, deep, high, mid) = w["kind"], size(w["kind"])
    if kind in WALLED:
        return (S.wall["x"], WALL_Y, 0), (0, 0, 0)
    if kind == "thermostat" and S.wall and not w.get("held"):       # it stood on the floor like a clock that had come down (scoreboard 10, cartoon 33, shot 1)
        return (S.wall["x"] + (.45 if S.wall["kind"] == "wall" else 1.0), WALL_Y - .06, 1.36 - mid * w["size"]), (0, 0, 0)
    if w.get("on") in WALLED:
        if kind == "doorbell":                                      # beside the door and not on it
            return (S.wall["x"] + .68, WALL_Y - .06, 1.2), (0, 0, 0)
        if w["on"] == "door" and w.get("spot") == "top":
            return (S.wall["x"], WALL_Y - .06, acted.DOOR_TOP + max(0, mid - high / 2) * w["size"]), (0, 0, 0)
        if acted.on_sill(w["on"], kind):
            return acted.sill(S, kind, w["size"])
        return (S.wall["x"], WALL_Y - (.05 if w["on"] == "door" else .06), 1.36 - mid * w["size"] if kind != "notice" else 1.36), (0, 0, 0)
    if w.get("on") and w["on"] in S.objects:
        o = S.objects[w["on"]]
        ow, od, oh, _ = (v * o.get("size", 1) for v in size(w["on"]))
        if w["on"] == "bed" and kind != "notice":                    # on the blanket, not on the headboard
            return (o["at"][0] + .1, o["at"][1] - .08, o["at"][2] + .5), (0, 0, 0)
        return ((o["at"][0], o["at"][1] - od / 2 - .015, o["at"][2] + oh * .62), (0, 0, 0)) if kind == "notice" else ((o["at"][0], o["at"][1], o["at"][2] + oh), (0, 0, 0))
    if w.get("on") in S.cast:
        x, y = S.at(w["on"])
        return (x, y, 1.75 * S.h(w["on"])), (0, 0, 0)
    if w.get("on") == "bed" and kind != "notice" and "bed" in {t["kind"] for t in S.shot.get("things") or []}:      # the bed only stands there: the pillow on it lay on the floor in front of it (cartoon 86, shot 10)
        bed = next(t for t in S.shot["things"] if t["kind"] == "bed")
        x, y, z = spots.get(bed["spot"], (0, 0, 0))
        return (x + .1, y - .08, z + .5), (0, 0, 0)
    home = FURNITURE.get(place, {}).get(w.get("on") or kind)
    if home:
        fw, fd, fh, _ = size(w["on"] or kind)
        return ((home[0], home[1] - (fd / 2 + .02 if kind == "notice" else 0), (fh * .62 if kind == "notice" else fh)) if w.get("on") else home), (0, 0, 0)
    spot = w.get("spot")
    if kind == "notice" and spot == "front door" and place == "street" and not w.get("held"):      # up on the door, and not in front of it on the pavement (cartoon 55, shots 26 and 43 to 47)
        return ((S.wall["x"], WALL_Y - .05, 1.36) if S.wall else (-.3, 2.89, 1.25)), (0, 0, 0)
    if spot in spots:
        x, y, z = spots[spot]
        if spot in ("wall", "air", "in front of face") or spot == "floor":
            x, y, z = .5, -.1, 0
    else:
        x, y, z = .62, -.25, 0
    low = size(kind)[2] < .5
    if z < .05 and low:                                             # lies on the floor
        z = (deep / 2 if kind == "notice" else 0) + (high / 2 - mid if mid == 0 and kind != "notice" else 0) + .01
    if kind in ("notice", "paper") and (w.get("spot") == "table" or w.get("on") == "table"):      # half up, like a folded card: flat on the table nobody saw it (scoreboard 3, cartoon 33, shots 9 and 10)
        return (x, round(y - .25, 3), z), (-.75, 0, .1)
    return (x, y, z), ((-1.45, 0, .2) if kind in ("notice", "paper") else (0, 0, 0))      # a page that was put down stood upright beside his leg (cartoon 59, shot 44)


def _in_wall(S, spots):
    """Where a hole somebody made is seen later: in the bare piece of the room's back wall, or of the wall that is shown."""
    if S.wall:
        return S.wall["x"], WALL_Y - .056, 1.35
    x, y, z = spots.get("wall") or (-1.75, 1.93, 1.85)
    return x, y, min(z, 1.45)


def _add(S, w, spots, place):
    from builder import blocked, meals
    if w["kind"] in S.objects:
        return S.objects[w["kind"]]
    at, rot = _put_there(S, w, spots, place, None) if w["kind"] != "hole" or w.get("spot") != "wall" else (_in_wall(S, spots), (0, 0, 0))
    o = S.objects[w["kind"]] = {"kind": w["kind"], "at": [round(v, 3) for v in at], "rot": list(rot), "size": w.get("size") or 1.0, "color": w.get("color") or "", "text": w.get("text") or "", "events": []}
    if w["kind"] == "box wall" and S.wall and not o["events"]:      # right in front of the door (blocked.py)
        o["at"] = blocked.spot(S)
    if w.get("spot") == "fridge" and place == "kitchen" and size(w["kind"])[2] < .6 and not w.get("held"):
        o["cold"], o["at"] = True, [2.33, 1.45, .72]
    if w["kind"] in WALLED or w["kind"] in ("tv", "toilet", "bathtub", "notice"):
        o["size"] = 1.0
    if w["kind"] in perform.FOOD:
        o["size"] = max(o["size"], meals.giant(w["kind"], S.shot))
        if w.get("left", 1) < 1:
            o["left"] = w["left"]
        if w.get("flat"):
            o["squashed"] = True
    if w.get("state") == "broken":
        o["broken"] = True
    if w.get("state") == "tipped":
        o["tipped"] = True
    if w["kind"] == "notice" and (w.get("on") or w.get("spot") == "front door" and place == "street" and not w.get("held")):
        o["taped"] = True
    if w.get("on") in S.cast:
        o["events"].append({"t": 0, "do": "worn", "by": w["on"], **({"at": "head"} if w["kind"] != "notice" else {}), **relations.fitted(w["kind"])})
    if w.get("hidden") in S.cast:
        o["inside"] = w["hidden"]
    if w.get("over") in S.cast:
        o["over"] = w["over"]
    if w.get("held") in S.cast:
        S.has[w["held"]] = w["kind"]
    if w["kind"] == "bucket" and re.search(r"\bice\b", S.shot.get("say") or "", re.I):
        o["fill"] = "ice"
    if w["kind"] == "glass" and S.shot.get("water"):
        o["color"] = "#a9dcf5"
    if w["kind"] == "notice" and not o["text"]:
        o["text"] = "SORRY" if re.search(r"\b(?:sorry|apolog\w*|forgive)\b", f"{S.shot.get('say') or ''} {S.shot.get('joke') or ''}", re.I) else " "      # a word nobody said was on it in thirteen shots of cartoon 53
    return o


BOTH = .36                                                         # wider than this takes two hands


def _grip(S, who, kind, side):
    """How somebody holds a thing: ("both" | "L" | "R", extra for the "held" event, {hand: where it rests})."""
    from builder import stage
    wide, deep, high, mid = (v * S.objects[kind]["size"] for v in size(kind))
    if kind in SNAPS and S.objects[kind].get("broken"):             # half of it in each hand
        return "both", {"mode": "halves", "long": SNAPS[kind]}, {"R": (-.27, -.42, 1.08), "L": (.27, -.42, 1.08)}
    if kind == "notice":
        k = -1 if side == "R" else 1                               # the sheet hangs beside the hand, words to us
        return side, {"mode": "up", "yaw": 0, "off_by": [-k * .0, -.05, .1]}, {side: (k * .2, -.4, .98)}
    if kind == "pizza slice":                                       # by the crust, the tip to the middle and the topping to us
        return "R", {"mode": "up", "yaw": 0, "off_by": [0, -.05, 0]}, {"R": (-.4, -.42, 1.04)}
    if kind == "sign" and high > .6:                                # a board on its post, out of the ground: by its two sides, before the chest. At the height of a box it hid her whole face (cartoon 38, shot 36)
        return "both", {"mode": "up", "off_by": [0, 0, -.68 * S.objects[kind]["size"]]}, {q: (k * min(.42, wide * .5), -.4, round(1.17 - .15 * S.objects[kind]["size"], 3)) for q, k in (("R", -1), ("L", 1))}
    if wide > BOTH or kind in ("parcel", "tv", "boxes", "printer", "toilet", "chair", "cat", "dog", "cake"):
        w = min(.3, wide / 2)
        z = .72 if kind == "dog" else .95                            # it sits up: any higher and its head is in front of theirs
        return "both", {"mode": "up", "off_by": [0, -.02 - deep * .2, -mid], **({"tilt": .95} if kind == "pizza" else {})}, {"R": (-w, -.4, z), "L": (w, -.4, z)}      # flat in the hands a pizza is only an edge (cartoon 69, shots 31 to 35)
    return "R", {"mode": "tool" if kind in stage.HOLDS or kind in stage.learned("thing") else "up", "off_by": [0, 0, -mid]}, {"R": (-.36, -.34, .9) if kind == "hammer" else HOLD_AT["R"]}


def _surface(S, name, z, place):
    """Where a thing's front is, for a hand or something thrown at it: (x, y, z), and its half width."""
    if name in S.objects:
        o = S.objects[name]
        w, d, h, m = (v * o["size"] for v in size(name))
        x, y, base = o["at"]
        if name in WALLED:
            return (x, WALL_Y, 1.4 if z is None else z), w / 2
        if name == "tv":
            return (x, y - .05, base + .82), w / 2
        return (x, y - d / 2, base + (min(1.3, h * .62) if z is None else z)), w / 2
    if name not in FURNITURE.get(place, {}):                        # a spot of the room, or something this room doesn't have
        from builder import stage
        x, y, base = stage.places()[place]["spots"].get(name) or (.5, .3, 0)
        return (x, y, (1.4 if base < .1 else base) if z is None else z), .3
    x, y, base = FURNITURE[place][name]
    w, d, h, m = size(name)
    return (x, y - d / 2, base + min(1.3, h * .62)), w / 2


def _side(S, who, x):
    """-1 when they do it from the left of the thing, 1 from the right: where they are already, and where there's room."""
    if x > 1.2:
        return -1
    if x < -1.4:
        return 1
    return -1 if S.at(who)[0] <= x else 1


def _faces(a, to, turn):
    """Where they face on the way: half a step back is taken backwards, with the face to what they do. She held the pillow out to the lamp first and turned her back to him (cartoon 86, shots 19 and 20)."""
    yaw = _yaw(a, to)
    return turn if math.hypot(a[0] - to[0], a[1] - to[1]) < .45 and abs((yaw - turn + 180) % 360 - 180) > 110 else yaw


def _path(S, who, to, turn, t0, t1, far=.8):
    """Walks somebody to a place. On their first action they come from the side they're on, never from further than `far`."""
    c = S.cast[who]
    if not (c.get("beats") or {}).get("root"):
        x, y = c["at"]
        dx, dy = x - to[0], y - to[1]
        d = math.hypot(dx, dy)
        k = min(1.0, far / d) if d > 0 else 0
        start = (to[0] + dx * k, to[1] + dy * k) if t1 - t0 > .15 else to
        S.go(who, [[0, *start, _faces(start, to, turn) if math.hypot(start[0] - to[0], start[1] - to[1]) > .2 else turn]])
    a = S.at(who)
    if math.hypot(a[0] - to[0], a[1] - to[1]) > .12 and t1 > t0 + .05:
        S.go(who, [[t0, *a, S.turn(who)], [t0 + min(.18, (t1 - t0) * .35), *[p + (q - p) * .08 for p, q in zip(a, to)], _faces(a, to, turn)], [t1, *to, turn]])
    else:
        S.go(who, [[max(t0, .01), *to, S.turn(who)], [max(t1, t0 + .1), *to, turn]])


def _has(S, who, kind, t=0.0):
    """The thing is in their hand from the start of the shot."""
    from builder import hauling
    if t == 0 and hauling.held_up(S, who, kind):
        return
    side, how, rest = _grip(S, who, kind, "R")
    S.event(kind, 0, "held", by=who, hand=side, **how)
    S.objects[kind]["events"].sort(key=lambda e: e["t"])
    for s, at in rest.items():
        S.hand(who, s, (0, _b(*at)))
    S.has[who] = kind
    return side


def _everybody():
    from builder import stage
    return stage._people()


def _react(S, who, how, t, way, fly=False):
    """Somebody who gets it: hit, pushed or splashed."""
    c = S.cast[who]
    if "beats" in c:
        x, y = S.at(who)
        S.go(who, [[t, x, y, S.turn(who)], [t + .35, x + way * .35, y, S.turn(who)]])
        return
    does = "fall" if "fall" in how or "floor" in how else "fly" if "fl" in how else "stumble"
    at = round(max(.05, min(t, S.n - .4)), 2)
    c["does"], c["next"] = c["does"] if c["does"] not in ("walk", "run") else "stand", [does if does != "fly" else "fall", at]
    c["then"] = ["shocked" if does != "stumble" else "disbelief", at]
    if does == "stumble":                                           # the whole body goes over, and only just comes back up
        c["reel"] = [[round(at, 3), 0], [round(at + .16, 3), way * .5], [round(at + .5, 3), way * .4], [round(at + .85, 3), way * .1]]
    k = {"stumble": .55, "fall": .4 if way < 0 else .55, "fly": 1.5 if way > 0 else 1.0}[does]        # they lie across the picture, the head on the left
    c["shift"] = [[round(at, 3), 0, 0], [round(at + .4, 3), way * k, 0]]
    if does == "fly":                                               # through the air, in an arc
        c["shift"] = [[round(at + .55 * u, 3), round(way * k * u, 3), 0, round(1.9 * u * (1 - u), 3)] for u in (0, .2, .4, .6, .8, 1)]
    x, y = c["at"]
    if does == "stumble":
        S.see.append((x + way * 1.05, y, 1.45 * S.h(who)))          # the head goes furthest
    if does != "stumble":
        c["turn"] = max(-24, min(24, c["turn"]))                    # seen from the side when they lie, not the soles of their shoes
        S.keys += [((x + way * (k + .5), y, h), min(S.n, at + .8)) for h in (.1, .45)]
    S.see += [(x + way * k + way * ((1.05 if way > 0 and does == "fly" else .6 if way > 0 else .85) if does != "stumble" else .2), y, .3)]


def direct(order, shot, seconds, spots, place):
    """Turns the shot's actions into choreography: changes the drawing order from stage.order() and returns it. Without actions, things that have a place and
    state of their own are shown as they were left."""
    acts, world = shot.get("action") or [], [dict(w) for w in shot.get("world") or []]
    calling = {c["who"] for c in order["cast"] if c.get("phone")}
    world = [w for w in world if not (w["kind"] == "phone" and w.get("held") in calling)]      # it's at their ear, drawn with them
    if not any("thermostat" in (a.get("what"), a.get("to"), a.get("with")) for a in acts) and "thermostat" not in " ".join(str(shot.get(k) or "") for k in ("say", "deed", "touch")).lower():
        world = [w for w in world if w["kind"] != "thermostat"]     # it hangs on the wall behind us: once turned up it had every later shot before a bare wall, 21 of them without the couch he sat on (scoreboard 10, cartoon 33)
    from builder import acted, aimed, blocked, events, gestures, goeson, hauling, having, lasting, meals, openhand, stage, stays
    if shot.get("whole_wall"):                                      # the last wall is the one without a hole (lasting.walls)
        world = [w for w in world if w["kind"] != "hole"]
    if not acts and not world and not shot.get("stoop") and not any(shot.get(k) for k in events.MARKS):
        return order
    S = _Scene(order, shot, seconds, place)
    names = {w["kind"] for w in world} | {n for a in acts for n in (a.get("what"), a.get("to"), a.get("with")) if n}
    on_wall = next((k for k in ("door", "window") if k in names), "wall" if names & {"wall", "thermostat", "curtain"} and (place not in ("street", "rooftop") or "wall" in names or "thermostat" in names) or any(w.get("on") == "wall" for w in world) else None)
    if place in ("town", "space"):
        return order
    gap = next((w for w in world if w["kind"] == "hole" and w.get("spot") == "wall"), None) if relations.inside(place) else None
    at_door = bool(acts and relations.inside(place) and AT_DOOR.search(shot.get("say") or "") and any(a["do"] in ("offer", "give") and not a.get("kept") and a.get("who") != "gus" for a in acts))
    if not at_door and place == "street" and acts and acted.THROWN_OUT.search(acted.told(shot)):      # out of the front door, so there has to be one
        at_door = any(a["do"] == "push" and not a.get("kept") and a.get("to") in _everybody() for a in acts)
    if at_door and not on_wall:
        on_wall = "door"
    if not on_wall and (shot.get("hugs_wall") or shot.get("ear_on")) and relations.inside(place):
        on_wall, names = "wall", names | {"wall"}
    if not on_wall and relations.inside(place) and any(shot.get(k) for k in ("walled", "locked", "banged")):
        on_wall = "door"
    if not on_wall and shot.get("cracks") in ("new", "seen") and not any(a["do"] in ("sit", "lie", "land on") for a in acts):
        on_wall, names = "wall", names | {"wall"}
    if gap and not on_wall and not acted.on_the_couch(shot, acts) and (re.search(r"\bhole\b", f"{shot.get('say') or ''} {shot.get('joke') or ''}", re.I) or shot.get("at_hole") and shot["camera"]["shot"] not in ("close", "face") and not any(w.get("in_wall") for w in world)):      # it's about the hole: the wall it's in is right behind them, not in a far corner of the room (story 49)
        on_wall, names = "wall", names | {"hole"}
        gap["size"] = max(HOLE * 1.15, gap.get("size") or 1)
    if any(a["do"] == "peek out" for a in acts) and not shot.get("overhead"):
        on_wall = "wall"
    if on_wall == "door" and any(a["do"] in ("smash", "hit", "kick") and a.get("to") == "wall" and not a.get("kept") for a in acts) and not any("door" in (a.get("what"), a.get("to")) for a in acts):      # the hole broke open half across the door (cartoon 87, shot 10)
        on_wall, world = "wall", [w for w in world if w["kind"] != "door"]
    stuck = next((w for w in world if w.get("in_wall")), None) if gap else None
    shows = []
    if stuck and any(a["do"] == "land on" and a.get("kept") for a in acts):      # somebody lies there under a couch: the others don't walk off to the truck in another part of the room, they point at it
        shows = [a["who"] for a in acts if a.get("to") == stuck["kind"] and a["do"] not in (*relations.VERBS, "sit", "lie", "climb on") and a.get("who") in S.cast]
        acts = [a for a in acts if a.get("to") != stuck["kind"] or a["who"] not in shows]
        S.shot = dict(S.shot, action=acts)
    if stuck and not on_wall and any(stuck["kind"] in (a.get("what"), a.get("to")) for a in acts):      # a hand on the truck: right there where it came through
        on_wall = "wall"
    if any(a["do"] == "fall past" for a in acts):
        on_wall = "window"
    if not on_wall and place not in ("street", "rooftop") and any(a.get("aim") and a.get("to") == "clock" for a in acts):
        on_wall = "wall"                                            # the clock they point at hangs on it
    if place == "rooftop":
        on_wall, world = None, [w for w in world if w["kind"] not in WALLED and w.get("on") not in WALLED]
        names -= set(WALLED)
    doing = [a["who"] for a in acts if a.get("who")]
    porch = place == "street" and re.search(r"\b(porch|doorstep|front door|front steps)\b", shot["say"], re.I) and any(a["do"] in ("push", "kick", "throw", "drag") for a in acts if not a.get("kept"))
    if porch and not on_wall:
        on_wall = "door"
    if on_wall and place == "street" and not any(not a.get("kept") and {a.get("what"), a.get("to")} & set(WALLED) for a in acts) and any(p["kind"] in stage.BIG and p["at"][1] < 0 for p in order["props"]):
        on_wall = None                                              # it's about what is on the road: right in front of the door the camera stood inside the truck, and the shot was one blue wall (cartoon 66, shot 21)
        world = [w for w in world if w["kind"] not in WALLED and w.get("on") not in WALLED]
    if on_wall:
        lead = S.cast.get(doing[0]) if doing else next(iter(S.cast.values()), None)
        S.wall = {"kind": on_wall, "x": .3 if not lead or lead["at"][0] <= .3 else -.3, "open": next((w.get("open", 0) for w in world if w["kind"] == on_wall), 0),
                  **({"down": True} if on_wall == "door" and any(w["kind"] == "door" and w.get("state") == "broken" for w in world) else {"loose": True} if on_wall == "door" and any(w["kind"] == "door" and w.get("state") == "loose" for w in world) else {})}
        if porch:
            S.wall["porch"] = True
        if on_wall == "door" and shot.get("inner_door") and place != "street":
            S.wall["inner"] = True
        for c in order["cast"]:
            c["at"] = [round(max(-1.15, min(1.15, c["at"][0])), 3), round(min(.3, c["at"][1]), 3)]
        gone = [a for a in acts if a.get("kept") and a["do"] in ("sit", "lie") and a.get("to") in ("couch", "table") and a["to"] not in S.objects and place == "living_room"]
        if gone and not any(a.get("to") == gone[0]["to"] and not a.get("kept") for a in acts):      # the couch isn't along this wall: he sat in the air in front of the door (cartoon 33, shots 2 and 10)
            acts = [a for a in acts if a not in gone]
            for i, a in enumerate(gone):
                c = S.cast.get(a["who"])
                if c:
                    c["does"] = "stand" if c["does"] in ("sit", "sleep") else c["does"]
                    c["at"] = [(-1.0 - .55 * i) if S.wall["x"] > 0 else (1.0 + .55 * i), .1]
            S.shot = dict(S.shot, action=acts)
        comes_in = on_wall == "door" and any(a["do"] in ("open", "slam", "kick") and a.get("to") == "door" and not a.get("kept") for a in acts)
        order["props"] = [p for p in order["props"] if p["at"][1] < .7 or p.get("face") or p.get("behind") or p["kind"] == "crowd" and (comes_in or not relations.inside(place) and _crowd_named(shot))]      # the staff he lets in stands out there (cartoon 55, shot 17)
        if not any(w["kind"] == on_wall for w in world):
            world.insert(0, _entry({}, on_wall, place))
    if place == "living_room" and not S.wall and acts and not any("table" in (a.get("what"), a.get("to")) for a in acts):      # in front of the coffee table, not in it
        own = {a["who"] for a in acts} if all(a.get("who") and a.get("to") == a["who"] and not a.get("aim") and not a.get("own") for a in acts) else set()
        for c in order["cast"]:
            if .5 < c["at"][0] < 1.55 and -.5 < c["at"][1] < .55:
                c["at"][1] = -.62
                if own and c["who"] not in own and len(order["cast"]) == 2 and all(-1.4 < o["at"][0] < .3 for o in order["cast"] if o is not c) and not any(p["kind"] in ("puddle", "stain") for p in order["props"]):      # she wipes her sweater, and his back stood before the camera (cartoon 80, shot 39)
                    c["at"] = [.36, .4]
                    for o in order["cast"]:                         # and a good step between the two
                        if o is not c:
                            o["at"] = [min(o["at"][0], -.86), *o["at"][1:]]
    # things of this shot that the choreography takes over
    notes = {w.get("text") for w in world if w["kind"] == "notice"} | {a.get("text") for a in acts if a.get("what") == "notice"}
    board = lambda p: p["kind"] == "sign" and p.get("text") and "sign" not in names and p["text"] not in notes      # noqa: E731    a board in the street isn't the tag on his chest
    order["props"] = [p for p in order["props"] if not {p["kind"], SAID_AS.get(p["kind"], p["kind"])} & names or p.get("face") or board(p)]
    if names & {"notice"}:
        order["props"] = [p for p in order["props"] if p["kind"] not in ("sign", "tag") or p.get("text") not in {w.get("text") for w in world}]
    for w in sorted(world, key=lambda w: (w["kind"] not in WALLED, bool(w.get("on")))):
        if w["kind"] not in WALLED and w.get("on") in WALLED and (not S.wall or S.wall["kind"] != w["on"]):
            continue
        if w is gap and S.wall and S.wall["kind"] != "wall" and not any(a["do"] == "drive through" for a in acts):
            continue                                                # it's in the bare wall, not in the front door (cartoon 55, shots 17 and 20)
        if w is stuck and S.wall and (S.wall["kind"] != "wall" or any(a["do"] in ("peek out", "drive through") for a in acts)):
            if not any(a["do"] == "drive through" and a.get("what") == w["kind"] for a in acts):
                continue                                            # another wall of the room, or the hole is needed for somebody's head
        if S.wall and w["kind"] not in WALLED and w is not gap and w is not stuck and not (w.get("spot") == "front door" and S.wall["kind"] == "door") and not w.get("on") and not w.get("held") and w["kind"] not in names - {k["kind"] for k in world}:
            if not any(w["kind"] in (a.get("what"), a.get("to"), a.get("with")) for a in acts):
                continue                                            # behind that wall
        if w["kind"] in VEHICLES and w is not stuck and not any(w["kind"] in (a.get("what"), a.get("to")) or a.get("what") == "notice" and w["kind"] == a.get("to") for a in acts) and acts:
            continue                                                # a parked car would stand in front of it
        if w.get("on") in VEHICLES and w["on"] not in {q for a in acts for q in (a.get("what"), a.get("to"))}:
            continue                                                # what hangs on it isn't there either
        if w["kind"] in FURNITURE.get(place, {}) and w["state"] == "whole" and not w.get("over") and w["kind"] not in {a["what"] for a in acts if a["do"] in ALONE} and not any(a["do"] == "explode" and a["to"] == w["kind"] for a in acts):
            continue                                                # it stands in the room anyway
        o = _add(S, w, spots, place)
        if w is stuck and not any(a["do"] == "drive through" for a in acts):
            lasting.parked(o, S, spots)
    for a in acts:                                                  # new things
        if a.get("text") and a.get("what") in ("paper", "notice") and a["what"] in S.objects and not S.objects[a["what"]]["text"].strip():
            S.objects[a["what"]]["text"] = a["text"]                # the sheet they carried all along: now it's read
        for k in (a.get("what"), a.get("to"), a.get("with")):
            if not k or k in S.objects or k in S.cast or k in FLOOR or not can(k) or a["do"] in ("wrap", "haul up") or relations.material(k) and a["do"] == "tear off":
                continue
            if k in FURNITURE.get(place, {}) and not (a["do"] in (*BREAKS, "rise", "open fridge") or a["do"] == "fall onto" and k == "table" or k == a.get("what") or "break" in a["ends"]):
                continue
            w = _entry({}, k, place, text=a.get("text") or "")
            if k == "thermostat":
                w.update(on=S.wall["kind"] if S.wall else None, text=perform.number_before(a, shot["say"]))
            _add(S, w, spots, place)
            if k == "thermostat" and S.wall and not a.get("kept"):
                S.see.append((S.objects[k]["at"][0] + .34, WALL_Y, 1.4))
            if k == a.get("to") and k not in FURNITURE.get(place, {}) and k not in WALLED and k != "thermostat":
                S.objects[k]["at"] = [.35 if size(k)[0] < 1.0 else .3, .25 if size(k)[1] < .6 else .4, 0]
            elif k == a.get("what"):
                S.objects[k]["fresh"] = True
    for k in VEHICLES:                                              # what happens to a car happens in the middle of the road
        used = any(k in (a.get("what"), a.get("to")) for a in acts)
        if k in S.objects and S.objects[k].get("in_wall"):
            continue
        if k in S.objects and not used:                             # only there: at the curb behind the people, or not at all
            if any(c["at"][1] > stage_curb() - .8 for c in order["cast"]) or any(w["kind"] in ("couch", "bed") for w in S.objects.values()):
                S.objects.pop(k)
                for n in [n for n, w in S.objects.items() if w.get("taped") and next((q for q in world if q["kind"] == n), {}).get("on") == k]:
                    S.objects.pop(n)
            else:
                mid = sum(c["at"][0] for c in order["cast"]) / max(1, len(order["cast"]))
                was, S.objects[k]["at"] = S.objects[k]["at"], [round(mid + (.75 if len(order["cast"]) < 2 else .1), 3), stage_curb(), 0]
                for n, w in S.objects.items():                      # and what hangs on it goes with it
                    if next((q for q in world if q["kind"] == n), {}).get("on") == k:
                        w["at"] = [round(v + b - a, 3) for v, a, b in zip(w["at"], was, S.objects[k]["at"])]
        elif k in S.objects and not (S.wall and S.wall["kind"] in WALLED):
            S.objects[k]["at"] = [.45, -1.35, 0]
            for i, c in enumerate(c for c in order["cast"] if c["who"] not in doing and c["who"] not in [a.get("to") for a in acts]):
                c["at"] = [round(-1.15 - .5 * i, 3), -1.45]        # who watches stands beside it, not behind it
    for c in order["cast"]:                                         # what they hold at the start
        for k in list(c.get("holds") or {}):
            kind = k if k in names else _held_as(k)          # her sign is the sign she pushes in the ground, not a second one (cartoon 60, shot 36)
            if c.get("phone") and kind == "phone":
                continue                                            # their own, at the ear
            mine = next((a for a in acts if kind in (a.get("what"), a.get("with")) and a.get("who") == c["who"]), None)
            if kind not in names and not (can(kind) and any(a["do"] == "land on" and a.get("to") == c["who"] for a in acts)):
                continue
            c["holds"].pop(k)
            if not mine or mine["do"] not in ("pick up", "tear off"):
                if kind not in S.objects:
                    _add(S, _entry({}, kind, place, text=c.get("text") or ""), spots, place)
                S.has[c["who"]] = kind
            if kind in S.objects:
                S.objects[kind].pop("fresh", None)
    begin = dict(S.has)
    for who, kind in begin.items():
        if kind in S.objects and who in S.cast and who not in doing and {S.cast[who]["does"], (S.cast[who].get("next") or [None])[0]} & ({"walk", "run", "sneak"} if _grip(S, who, kind, "R")[0] == "both" else acted.GOES_ALONG) and size(kind)[2] < .6:
            S.event(kind, 0, "held", by=who, hand="R", **_grip(S, who, kind, "R")[1])      # it swings along while they run
            S.objects[kind]["events"].sort(key=lambda e: e["t"])
        elif kind in S.objects and who in S.cast and not (who not in doing and who not in {a.get("to") for a in acts} and acted.free_hand(S, who, kind)):
            _has(S, who, kind)
    having.aside(S, shot)
    having.at_the_door(S, place)
    folk = _everybody()
    acts = acted.from_window(S, acts)
    acts = [a for a in acts if not any(a.get(k) in folk and a[k] not in S.cast for k in ("who", "to")) and not (a["do"] == "explode" and a["to"] not in S.objects or a["do"] == "kiss" and not {a["to"]} & {*S.objects, *S.cast})]      # who isn't in the picture can't do anything in it
    share = [1.0 if not a.get("kept") else 0 for a in acts]
    total, t0 = sum(share) or 1, 0.0
    for who, c in S.cast.items():                                   # who sits on the floor and hugs a suitcase doesn't get up for it (cartoon 48, shot 26)
        mine = [a for a in acts if who in (a.get("who"), a.get("to"))]
        if "sit" in (c["does"], c.get("was")) and not {"seat", "root"} & set(c.get("beats") or {}) and mine and all(a.get("who") == who and a["do"] in bodies.IN_PLACE and (a.get("to") in (None, who)) for a in mine):
            sit(S, {"who": who, "do": "sit", "to": "floor", "kept": True, "ends": ""}, 0, S.n, place)
    for a, k in zip(acts, share):
        if acted.by_window(S, a, t0, seconds - .22):
            continue
        end = seconds - .22 if k and a is [x for x in acts if not x.get("kept")][-1] else t0 + (seconds - .22) * k / total
        if not gestures.acts(S, a, t0, max(t0 + .3, end) if k else 0.0, place) and not events.acts(S, a, t0, max(t0 + .3, end) if k else 0.0, place):
            ACTS.get(a["do"], moves.play)(S, a, t0, max(t0 + .3, end) if k else 0.0, place)
        t0 = end if k else t0
    for who, when in (shot.get("stoop") or {}).items():
        if who in S.cast:
            stoop(S, who, when == "now")
    for a in acts:                                                  # somebody who gets it has to be seen getting it
        for q in S.contacts if a["do"] in JOLTS and not a.get("kept") else ():
            if q.get("on") == a["to"]:
                q["jolt"] = 0
    for a in acts:                                                  # and at the end they're still in the picture
        for who in dict.fromkeys((a.get("who"), a.get("to"))):
            if who in S.cast and not a.get("kept") and a["do"] not in ("sit", "lie", "get stuck", "lean out", *relations.VERBS):
                S.contacts.append({"t": round(max(.05, seconds - .1), 3), "who": who, "with": "seat", "what": a.get("what") or (a["to"] if a["to"] != who else a["who"]), "at": None, "own": True, "end": True})
    for who, c in S.cast.items():                                   # full hands don't keep the feet from kicking: Gus "stuck out a foot" and only stood there with his box (story 49)
        b = c.get("beats") or {}
        if (c.get("was") in WITH_THE_FEET or _walks(c.get("was"))) and c["does"] == "stand" and who not in doing and b and set(b) <= {"R", "L", "look"}:
            c["does"] = "walk" if _walks(c["was"]) and c["was"] not in ("run", "sneak") else c["was"]
            if c.get("was_next"):
                c["next"] = c.pop("was_next")
        elif c.get("was") == "duck down" and c["does"] == "stand" and who not in doing and b and set(b) <= {"R", "L", "look"}:      # a page in the hand doesn't keep him from ducking (cartoon 77, shot 10)
            c["does"] = "duck down"
            c.pop("beats")
    for who, c in S.cast.items():                                   # "caught mid-cheer, fists still up": they hung down as soon as the door opened (cartoon 83, shot 19)
        if who not in doing and c["does"] == "stand" and c.get("was") in ("raise", "cheer", "victory") and not c.get("holds") and "beats" in c and not {"R", "L", "seat", "ride"} & set(c["beats"]):
            for s, k in (("R", -1), ("L", 1)):
                S.hand(who, s, (0, _b(k * .42, -.16, 1.92)), (S.n, _b(k * .42, -.16, 1.88)))
            S.see.append((*S.at(who), 2.1 * S.h(who)))
    for who, c in S.cast.items():                                   # whoever only watches, watches
        if doing and who not in doing and "beats" not in c and "next" not in c and [q for q in S.contacts if not q.get("end")] and c["does"] in ("stand", "sit", "hips", "hold"):
            at = [q for q in S.contacts if not q.get("end")][-1]
            c["looks"] = [[0, [*S.cast[doing[0]]["at"], 1.4]], [round(max(.1, at["t"] - .1), 2), [*(at.get("at") or [*S.at(at.get("on") or at["who"]), 1.3])]]]
    for w in list(S.objects.values()):
        w["events"].sort(key=lambda e: e["t"])
        w.pop("fresh", None)
    for who, c in S.cast.items():
        if "fall" in (c.get("does"), (c.get("next") or [None])[0]) and not any(a.get("who") == who and (a.get("own") or a.get("aim")) for a in acts):
            c["rests"] = True
    _apart(S, doing)
    if "bed" in S.objects:
        lying = _abed(S)
        S.objects["bed"].update({"flat": True} if not lying else {"two": True} if len(lying) > 1 else {})
        for w in world:                                             # what was put on it lies on the blanket over their belly
            if lying and w.get("on") == "bed" and w["kind"] in S.objects and not S.objects[w["kind"]]["events"]:
                S.objects[w["kind"]]["at"] = [round(S.objects["bed"]["at"][0] + .3, 3), S.objects[w["kind"]]["at"][1], round(S.objects["bed"]["at"][2] + IN_BED, 3)]
    for who in shows:
        x, y = S.at(who)
        far = S.objects.get(stuck["kind"], {}).get("at") or [-1.75, 1.9, 0]
        k = -1 if far[0] <= x else 1
        S.cast[who]["does"], S.cast[who]["turn"] = "stand", k * 18
        S.hand(who, "R" if k < 0 else "L", (.05, None), (min(.45, S.n * .3), _b(k * .66, .02, 1.42)), (S.n, _b(k * .66, .02, 1.46)))
        S.look(who, (0, "camera"), (min(.4, S.n * .25), [far[0], far[1] - 1, 1.2]), (S.n * .7, "camera"))
        S.see.append((x + k * .7, y, 1.45))
    order["objects"] = [*S.objects.values(), *S.loose]
    if S.wall:
        order["wall"] = S.wall
    out = [k for k in MOVABLE if k in S.objects and k in FURNITURE.get(place, {})]
    if out:
        order["without"] = out
    if S.stars:
        order["stars"] = S.stars
    if S.hearts:
        order["hearts"] = S.hearts
    if S.blasts:
        order["blasts"] = S.blasts
    acted.crack_seen(S, order, shot)
    acted.water_out(S, order, shot, place)
    acted.tipped_seen(S, order, shot)
    if getattr(S, "wet", None):                                    # water that jumps (moves.flush)
        order["props"] = order["props"] + S.wet
    if S.decks:
        order["decks"] = S.decks
    basics.stepped(S.cast, shot.get("fix"))
    _in_doorway(S, shot, acts)
    acted.points_down(S, shot, doing)
    acted.at_the_window(S, order, shot)
    acted.stuck_there(S, shot)
    _over_head(S, shot)
    acted.beside_hole(S, shot, acts)
    acted.clear_view(S, order, doing)
    _beside_couch(S, acts)
    _pulls_lying(S, acts)
    _sign_seen(S, order, shot)
    hauling.board(S, shot)
    stays.street_clock(S, order, shot)
    stays.phone_seen(S, order, shot)
    stays.notice_big(S, shot)
    stays.rubs_knees(S, shot)
    stays.pats_seat(S, shot)
    hauling.head_and_finger(S, shot)
    _crowd_place(S, order, shot, acts)
    having.laid(S, shot)
    having._cracks_seen(S, order)
    having.to_them(S, shot)
    having.out_of_bath(S, shot)
    gestures.door_falls(S, acts)
    gestures.lean_close(S, shot)
    acted.goes_in(S, shot)
    acted.walks_up_to(S, order, shot)
    gestures.looked_at(S, order, shot)
    gestures.ear_to_it(S, order, shot)
    events.behind_back(S, shot)
    events.held_high(S, shot)
    order["objects"] = [*S.objects.values(), *S.loose]
    events.people_around(S, order, shot)
    events.under_hole(S, order, shot)
    aimed.after(S, order, shot, acts)
    goeson.after(S, order, shot, acts)
    openhand.after(S, order, shot)
    meals.after(S, order, shot)
    blocked.after(S, order, shot)
    acted.after(S, order, shot)
    acted.small_moves(S, order, shot)
    acted.falls_clear(S)
    if S.decks:
        order["decks"] = S.decks
    _face_each_other(S, shot)
    order["contacts"] = [dict(q, t=min(q["t"], round(seconds - .02, 3))) for q in S.contacts]
    _camera(S, order, dict(shot, fix={}, view=None) if shot.get("street_clock") else shot, acts, place)
    aimed.framed(S, order, shot)
    goeson.framed(S, order, shot)
    openhand.framed(S, order, shot)
    blocked.framed(S, order, shot, acts)
    perform.fridge_seen(S, order, acts)
    return order


def _face_each_other(S, shot):
    """Last of all, once everybody stands where they stand: nobody inside somebody else, and who looks at somebody is turned to where that one is now, not to where the plan had them (cartoon 37, shot 21: his back to the boss in the window)."""
    fixed = lambda c: bool({"root", "seat", "ride"} & set(c.get("beats") or {}) or c.get("shift") or c.get("on") or c.get("z") or c.get("bed") or c.get("reel"))      # noqa: E731
    busy = {n for a in shot.get("action") or [] if not a.get("kept") for n in (a.get("who"), a.get("to"))}
    folk = list(S.cast.items())
    for i, (w, c) in enumerate(folk):
        if fixed(c) or w in S.rides or w in busy or w == shot.get("buried"):
            continue
        for v, o in folk:
            if v == w or v in S.rides or not fixed(o) and v not in busy and folk.index((v, o)) > i:
                continue
            x, y = S.at(v)
            if abs(c["at"][0] - x) < .5 and abs(c["at"][1] - y) < .45:
                k = 1 if c["at"][0] > x or c["at"][0] == x and x <= 0 else -1
                if any(abs(S.at(u)[0] - (x + k * .72)) < .4 and abs(S.at(u)[1] - c["at"][1]) < .4 for u in S.cast if u not in (v, w)):
                    k = -k
                c["at"] = [round(x + k * .72, 3), c["at"][1]]
                S.see.append((c["at"][0], c["at"][1], 1.7 * S.h(w)))
    for w, c in folk:                                               # nobody looks out from behind somebody else's back (scoreboard 3, cartoon 38, shot 1: her horrified face was the joke)
        if fixed(c) or w in S.rides or w in busy or "sit" in (c["does"],) or shot.get("buried") or S.wall:
            continue
        (x, y), wide = c["at"], .62
        hides = [S.at(v)[0] for v, o in folk if v != w and v not in S.rides and S.at(v)[1] < y - .2 and abs(S.at(v)[0] - x) < wide]
        if not hides:
            continue
        free = [q for k in (-1, 1) for h in hides for q in [round(h + k * .8, 3)] if abs(q) <= 1.35 and all(abs(S.at(v)[0] - q) >= wide for v, _ in folk if v != w)]
        if free:
            q = min(free, key=lambda q: abs(q - x))
            c["at"] = [q, y]
            S.see.append((q, y, 1.7 * S.h(w)))
    for q in shot["cast"]:
        c, at = S.cast.get(q["who"]), q.get("looks")
        if not c or at not in S.cast or at == q["who"] or "root" in (c.get("beats") or {}) or (c.get("beats") or {}).get("ride") or q["who"] in S.rides or c["does"] in ("sleep", "fall", "walk", "run", "sneak"):
            continue
        dx, turn = S.at(at)[0] - S.at(q["who"])[0], c.get("turn", 0)
        if abs(dx) > .3 and abs(turn) > 20 and turn * dx < 0:
            c["turn"] = -turn
        if c.get("looks") and not (c.get("beats") or {}).get("look"):
            c["looks"] = [[t, p if p == "camera" else [*[round(v, 3) for v in S.at(at)], p[2] if len(p) > 2 else 1.4]] if not any(b != "camera" and i for i, (_, b) in enumerate(c["looks"]) if i > 1) else [t, p] for t, p in c["looks"]]


def _sign_seen(S, order, shot):
    """A board whose words are what the shot is about stands right behind the people, big enough to read, and the camera has it in. "You pass a sign that says REST HOME", and there was none (cartoon 54, shot 36)."""
    say = re.sub(r"[^a-z0-9 ]", "", (shot.get("say") or "").lower())
    for p in order["props"]:
        words = re.sub(r"[^a-z0-9 ]", "", str(p.get("text") or "").lower()).split()
        if p["kind"] != "sign" or not words or p["at"][2] > .3 or not all(w in say.split() for w in words) or not S.cast:
            continue
        xs = [S.at(w)[0] for w in S.cast]
        p["size"] = max(1.9, min(2.2, p["size"]))
        p["at"] = [round(max(xs) + .5 + .28 * p["size"], 3), round(max(S.at(w)[1] for w in S.cast) + .25, 3), 0]
        S.see += [(p["at"][0] + s * .3 * p["size"], p["at"][1], .85 * p["size"]) for s in (-1, 1)]


AT_DOOR = re.compile(r"\b(?:at|outside|behind|in front of) (?:your|the|his|her|my) (?:front )?door\b|\bon (?:your|the) (?:doorstep|porch)\b", re.I)


def _in_doorway(S, shot, acts):
    """"There's a builder at your door": Gus opens it and the builder stands out there, not in the room next to him since before it was opened (cartoon 54, shot 2)."""
    a = next((a for a in acts if a["do"] == "open" and a.get("to") == "door" and not a.get("kept")), None)
    if not a or not S.wall or S.wall["kind"] != "door" or S.wall.get("porch") or not AT_DOOR.search(shot.get("say") or ""):
        return
    out = next((c for w, c in S.cast.items() if w != a["who"] and w not in [q.get("to") for q in acts] and not {"root", "seat", "ride"} & set(c.get("beats") or {})), None)
    if out:
        out.update(at=[S.wall["x"], round(WALL_Y + .55, 3)], turn=0)
        S.see += [(S.wall["x"], WALL_Y, 2.0)]


def _over_head(S, shot):
    """What is stacked up over their head is in the picture up to its top, with them beside it (cartoon 55, shot 28)."""
    if not OVERHEAD.search(shot.get("say") or "") or S.wall:
        return
    for o in S.objects.values():
        w, d, h, _ = (v * o["size"] for v in size(o["kind"]))
        if h > 1.7 and not o["events"]:
            S.see += [(o["at"][0] - w * .4, o["at"][1], min(2.85, h)), (o["at"][0] + w * .4, o["at"][1], .3)] + [(*S.at(c), z) for c in S.cast for z in (1.7, .2)]


def _on_couch(acts):
    return [a["who"] for a in acts if a["do"] in ("sit", "lie") and a.get("to") == "couch"]


def _beside_couch(S, acts):
    """Whoever stands there while somebody has the couch stands beside them, not in front of their face (cartoon 54, shots 11 and 13)."""
    for w in _on_couch(acts):
        if w not in S.cast:
            continue
        x = S.at(w)[0]
        if any(a["do"] == "lie" and a["who"] == w for a in acts):   # who stretches out has the whole couch: the others stand at their feet
            for i, (who, c) in enumerate((v, c) for v, c in S.cast.items() if v != w and not {"root", "seat", "ride"} & set(c.get("beats") or {}) and v not in S.rides):
                c["at"], c["turn"] = [round(x + 1.15 * S.h(w) + .5 * i, 3), round(S.at(w)[1] - .35, 3)], -48
                S.see.append((c["at"][0], c["at"][1], 1.75 * S.h(who)))
            continue
        for who, c in S.cast.items():
            if who != w and not {"root", "seat", "ride"} & set(c.get("beats") or {}) and who not in S.rides and abs(c["at"][0] - x) < .8:
                k, was = -1 if c["at"][0] <= x + .05 else 1, c["at"]
                c["at"] = [round(x + k * .95, 3), round(max(c["at"][1], .15), 3)]
                dx, dy = c["at"][0] - was[0], c["at"][1] - was[1]
                for v in {a["who"] for a in acts if a.get("to") == who and a.get("who") in S.cast and a["who"] not in (who, w) and not a.get("kept")}:      # and who does something to them comes along: she put the bucket on the spot where he had been (cartoon 70, shot 41)
                    b = S.cast[v].get("beats") or {}
                    for r in b.get("root") or []:
                        r[1:3] = [round(r[1] + dx, 3), round(r[2] + dy, 3)]
                    for side in ("R", "L"):
                        b[side] = [[t, {"w": [round(g["w"][0] + dx, 3), round(g["w"][1] + dy, 3), g["w"][2]]} if isinstance(g, dict) and "w" in g else g] for t, g in b.get(side) or []]
                        if not b[side]:
                            b.pop(side)
                if abs(c["turn"]) < 80 and c["does"] == "point":
                    c["turn"] = -k * 55
                S.see.append((*c["at"], 1.7))


def _off_what_comes_down(S, acts):
    """Nobody stands right before what is put on the floor in this shot (cartoon 71, shot 14: the suitcase came down behind Gus)."""
    new = {a["what"]: a["who"] for a in acts if not a.get("kept") and a["do"] in ("put", "drop", "lay") and a.get("what") in S.objects and a.get("who") in S.cast}
    for kind, doer in new.items():
        w = size(kind)[0] * S.objects[kind]["size"]
        for x, y in [e["at"][:2] for e in S.objects[kind]["events"] if e["do"] == "rest" and e["at"][2] < .1]:
            for who, c in S.cast.items():
                if who != doer and who not in S.rides and not {"root", "seat", "ride"} & set(c.get("beats") or {}) and c["at"][1] < y + .2 and abs(c["at"][0] - x) < w / 2 + .25:
                    root = ((S.cast[doer].get("beats") or {}).get("root") or [[0, S.at(doer)[0]]])[-1][1]
                    c["at"][0] = round(x + (1 if x >= root else -1) * (w / 2 + .38), 3)


CROWD_OUT = re.compile(r"\b(?:guests?|crowd|people|everybody|everyone|they|family|staff|neighbou?rs)\b[^.]{0,30}\b(?:out|outside)\b", re.I)


CROWDS_IN = re.compile(r"\b(?:guests|crowd|everybody|party people)\b", re.I)


def _crowd_named(shot):
    return bool(CROWDS_IN.search(f"{shot.get('shows') or ''} {' '.join(str(v) for v in shot.get('proof') or [])}"))


def _crowd_place(S, order, shot, acts):
    """A crowd is never between us and what it's about: whoever comes to the door stands outside until it's open, and it isn't there where a wall is looked at or somebody has the couch."""
    crowds = [p for p in order["props"] if p["kind"] == "crowd"]
    if not crowds:
        return
    seat = _on_couch(acts)
    if S.wall and S.wall["kind"] == "door" and any(a["do"] in ("open", "slam", "kick") and a.get("to") == "door" and not a.get("kept") for a in acts):
        for p in crowds:
            p["at"] = [S.wall["x"], round(WALL_Y + .55, 3), 0]
            if S.shot.get("came_out") and CROWD_OUT.search(f"{S.shot.get('say') or ''}. {S.shot.get('deed') or ''}"):
                p["out"] = [S.wall["x"], WALL_Y, S.shot["came_out"]]
                S.see.append((S.wall["x"] + 1.5, .3, 1.5))
    elif S.wall and not seat and not relations.inside(S.place) and _crowd_named(shot):
        x = S.wall["x"]                                             # the words still have them out there: forty guests were gone when the last one shut the door (scoreboard 11, cartoon 37, shot 29)
        k = -1 if sum(c["at"][0] < x for c in S.cast.values()) <= len(S.cast) / 2 else 1
        for p in crowds:
            p.update(at=[round(x + k * 2.5, 3), .75, 0], size=min(p["size"], 1.5))
        S.see.append((x + k * 1.6, .6, 1.5))
    elif S.wall or seat:
        order["props"] = [p for p in order["props"] if p["kind"] != "crowd"]


def _apart(S, doing):
    """Nobody else stands where the action is."""
    from builder import acted
    used = {n for a in S.shot.get("action") or [] for n in (a.get("what"), a.get("to"), a.get("with"))}
    table = S.objects.get("table")
    if table and "table" not in used and not table["events"] and table["at"][1] < .6 and any(abs(c["at"][0] - table["at"][0]) < .75 and abs(c["at"][1] - table["at"][1]) < .6 for c in S.cast.values()):
        _back(S, table, .85)                                        # nobody stands in a table, and nobody is pushed onto somebody else because of it (cartoon 48, shots 9 and 40)
    minded = acted.minded(S)
    for o in S.objects.values():                                    # a big thing nobody uses now is further back
        if o["kind"] not in WALLED and o["kind"] not in minded and not o["events"] and not o.get("taped") and o["at"][2] < .1 and size(o["kind"])[2] > .5 and o["kind"] != "stool" and o["kind"] not in {n for a in S.shot.get("action") or [] for n in (a.get("what"), a.get("to"), a.get("with"))}:
            _back(S, o, .85)
    for o in S.objects.values():                                    # a learned heap is as deep as it is high, whatever its default size says: they stood in it up to the hips (scoreboard 3, cartoon 38, shots 23 and 25)
        if o["kind"].endswith((" pile", " heap", " mountain")) and not o["events"] and not o.get("over") and o["at"][2] < .1 and not any(a["do"] == "land on" and a.get("what") == o["kind"] for a in S.shot.get("action") or []):
            _back(S, o, round(min(1.75, .75 + .45 * o["size"]), 3))
    if any(not a.get("kept") for a in S.shot.get("action") or []):  # nor what was left on the floor before: a box from ten shots ago hid the sign (cartoon 38, shots 27 and 33)
        for o in S.objects.values():
            if o["kind"] not in WALLED and o["kind"] not in used and o["kind"] != "stool" and not o["events"] and not o.get("taped") and not o.get("inside") and o["at"][2] < .1 and size(o["kind"])[2] <= .5 and o["at"][1] < .6:
                _back(S, o, .6)
    for a in S.shot.get("action") or []:                            # nor in front of the couch somebody uses
        home = FURNITURE.get(S.place, {}).get(a.get("to"))
        for k in [k for k, o in S.objects.items() if home and k != a["to"] and k not in WALLED and k not in (a.get("what"), a.get("with")) and not o["events"] and o["at"][2] < .1 and o["at"][1] < home[1]
                  and abs(o["at"][0] - home[0]) < (size(k)[0] + size(a["to"])[0]) / 2]:
            if size(k)[2] > .5 and any(k == b.get("to") and not b.get("kept") for b in S.shot.get("action") or []):      # the heater he turns up from there stands beside it (cartoon 33, shot 1)
                S.objects[k]["at"] = [round(home[0] + (size(a["to"])[0] + size(k)[0]) / 2 + .15, 3), round(home[1] - .1, 3), 0]
                continue
            S.objects.pop(k)
    busy = [S.at(w) for w in doing if w in S.cast] + [(p["at"][0], p["at"][1]) for p in S.objects.values() if p["kind"] not in WALLED and -1 < p["at"][2] < .1 and not any(e["do"] in ("held", "worn") and e["t"] < .1 for e in p["events"])]
    for who, c in S.cast.items():
        if who in doing or c.get("shift") or "beats" in c or who in S.floor:
            continue
        for x, y in busy:
            if abs(c["at"][0] - x) < .5 and abs(c["at"][1] - y) < .45:
                c["at"][0] = round(x + (.72 if c["at"][0] >= x else -.72), 3)
    _room_for(S)


def _back(S, o, y):
    """A thing goes further back, and what stands on it goes with it: a stack of boxes hung in the air and in Gus's hips (cartoon 48, shot 12)."""
    was, half = o["at"][1], [v * o["size"] / 2 for v in size(o["kind"])[:2]]
    couch = FURNITURE["living_room"]["couch"] if S.place == "living_room" and not (S.wall or {}).get("kind") in ("door", "wall") else None
    sat = "couch" in S.objects or any("couch" in (a.get("to"), a.get("what")) for a in S.shot.get("action") or []) or any((c.get("beats") or {}).get("seat") for c in S.cast.values())
    if couch and not sat and y > .6 and o["kind"] != "table" and size(o["kind"])[2] * o["size"] <= 1 and half[0] <= .55 and abs(o["at"][0] - couch[0]) < size("couch")[0] / 2 + half[0]:      # before the couch, and not in it: the suitcase he shut the clock in was gone for the last four shots (cartoon 97)
        y = min(y, round(couch[1] - size("couch")[1] / 2 - half[1] - .02, 3))
    o["at"][1] = round(max(was, y), 3)
    for q in S.objects.values():
        if q is not o and q["at"][2] > .1 and not q["events"] and abs(q["at"][0] - o["at"][0]) < half[0] and abs(q["at"][1] - was) < half[1]:
            q["at"][1] = round(q["at"][1] + o["at"][1] - was, 3)


def _arm(S, who):
    """How far from the others somebody who only stands there has to be: 0 = as near as they like."""
    c = S.cast[who]
    if "bow" in (c["does"], (c.get("next") or [""])[0]):
        return 1.4
    return .98 if any(((q.get("beats") or {}).get("seat") or {}).get("kind") == "sit" for w, q in S.cast.items() if w != who) else 0


def _room_for(S):
    """Whoever stands beside somebody in a chair, or bows to somebody, keeps so far away that both are seen whole (cartoon 47, shots 34 and 35: his bald head was in Gus's belly)."""
    if S.wall:
        return
    free = lambda c: "beats" not in c and not c.get("shift") and not c.get("on") and not c.get("z")      # noqa: E731
    for who, c in S.cast.items():
        if not free(c) or who in S.floor:
            continue
        need = _arm(S, who)
        for other, q in S.cast.items():
            seat = (q.get("beats") or {}).get("seat")
            if other == who or not need or need < 1.4 and not (seat and seat["kind"] == "sit" and seat["at"][2] > .3):
                continue
            x, y = seat["at"][:2] if seat else S.at(other)
            if abs(c["at"][0] - x) < need and -1 < c["at"][1] - y < .5:
                c["at"][0] = round(x + (need if c["at"][0] >= x else -need), 3)
                S.see += [(*c["at"][:2], 1.7 * S.h(who)), (*c["at"][:2], 1.0)]


# ---- one function per action: S = the scene, a = the action, from t to end
def _word(S, a, t, end):
    """When the word it lands on is said, as seconds after t."""
    at = a.get("at")
    return None if at is None or not t < at <= end else at - t


def _take(S, who, kind, t0, t1, place, side=None):
    """They reach for a thing, close the hand on it and lift it. Returns the hand(s)."""
    o = S.objects[kind]
    x, y, z = o["at"]
    w, d, h, mid = (v * o["size"] for v in size(kind))
    k = _side(S, who, x)
    stand = (x + k * (.42 + (w / 2 if w > BOTH else 0)), min(y, .55) - .06 + (.24 if k > 0 and w <= BOTH else 0))      # from the right the arm is behind the body: a step back shows the hand
    if kind == "sign" and h > .6:                                   # at arm's length: closer their head is in front of the words
        stand = (x + k * .74, y + .02)
    turn = _yaw(stand, (x, y), 80)
    t_go = t0 + (t1 - t0) * .3 if math.hypot(S.at(who)[0] - stand[0], S.at(who)[1] - stand[1]) > .15 else t0 + .02
    _path(S, who, stand, turn, t0, t_go, .5)
    hand, how, rest = _grip(S, who, kind, side or "R")
    grab = t_go + (t1 - t_go) * .5
    top = (x, y - (0 if kind != "notice" else .03), z + (mid if h > .15 and kind != "notice" else .03))
    if hand == "both":
        # turned to it, the right hand is the one nearer to us when they stand on its left
        r = math.radians(turn)
        side_x, side_y = math.cos(r), math.sin(r)                  # their own left, in the room
        half = min(.3, w / 2)
        pts = {"L": (x + side_x * half, y + side_y * half, z + mid), "R": (x - side_x * half, y - side_y * half, z + mid)}
        if kind == "sign" and h > .6:                               # one hand above the other round the post, and the whole board in the picture
            pts = {"L": (x + k * .02, y - .04, z + h * .88), "R": (x + k * .02, y - .04, z + h * .6)}
            S.see += [(x + q * w * .6, y, z + h) for q in (-1, 1)]
    else:
        pts = {hand: top}
    for s, p in pts.items():
        S.hand(who, s, (t_go * .6 + t0 * .4, None), (grab, _w(*p)), (grab + .07, _w(*p)), (t1, _b(*rest[s])))
    S.look(who, (t0, list(top)), (grab, list(top)), (t1, "camera"))
    S.event(kind, grab + .04, "held", by=who, hand=hand, **how)
    S.touch(grab + .04, who, hand, kind, at=top if hand != "both" else pts["R"])
    S.see += [top, (*stand, 1.5)]
    S.has[who] = kind
    return hand


def _ready(S, who, kind, t0, t1, place, near):
    """The thing is in their hands: it was, or they pick it up first. near = x of where it's needed. Returns (hand, from when)."""
    if S.has.get(who) == kind:
        g = _grip(S, who, kind, "R")[0]
        return g, t0
    o, owner = S.objects[kind], next((w for w, k in S.has.items() if k == kind), None)
    if owner in S.cast and owner != who and t1 - t0 >= 1.15 and size(kind)[2] < .9:      # out of somebody's hands, where it is, and not from the floor (cartoon 48, shot 29)
        done = t0 + max(.95, (t1 - t0) * .6)
        give(S, {"who": owner, "do": "give", "what": kind, "to": who, "with": None, "ends": "", "at": None}, t0, done, place)
        return _grip(S, who, kind, "R")[0], done
    if owner:
        S.has.pop(owner)
        o["events"] = [e for e in o["events"] if e.get("by") != owner]
    if t1 - t0 < 1.15:                                              # no time to show it: they come with it
        _has(S, who, kind)
        return _grip(S, who, kind, "R")[0], t0
    if o.get("fresh") or abs(o["at"][0] - near) > 1.5:              # within a few steps, on a little table when it's small
        k = -1 if S.at(who)[0] <= near else 1
        x, y = near + k * 1.25, .1
        table = size(kind)[2] < .4
        if table and "stool" not in S.objects:
            S.objects["stool"] = {"kind": "stool", "at": [round(x, 3), y, 0], "rot": [0, 0, 0], "size": 1.0, "color": "", "text": "", "events": []}
        o["at"], o["rot"] = [round(x, 3), y - (.02 if kind == "notice" else 0), (.565 if table else 0) + (.02 if size(kind)[3] == 0 else 0)], [-1.3 if kind == "notice" else 0, 0, 0]
        S.cast[who]["at"][0] = round(x + k * -.42 if t1 - t0 < 1.8 else x + k * .5, 3)
    done = t0 + max(.6, (t1 - t0) * .42)
    return _take(S, who, kind, t0, done, place), done


OVERHEAD = re.compile(r"\b(?:over|above) (?:the|your|his|her|their|my|gus's) (?:\w+ )?head\b|\boverhead\b", re.I)


def pick_up(S, a, t, end, place):
    who, kind = a["who"], a["what"]
    if place == "kitchen" and S.has.get(who) != kind and size(kind)[2] < .6 and (S.objects[kind].get("cold") or re.search(r"\bfridge\b", " ".join(str(S.shot.get(k) or "") for k in ("say", "deed")), re.I)):
        return perform.open_fridge(S, a, t, end, place)
    from builder import hauling
    if hauling.out_of(S, a, t, end):
        return
    owner = next((w for w, k in S.has.items() if k == kind and w in S.cast), None)
    if hauling.wide(kind, S.objects[kind]["size"]) and S.has.get(who) != kind and place != "rooftop":
        return hauling.heave(S, a, t, end, place)
    if owner not in (None, who) and end - t >= .7 and size(kind)[2] < .9:
        return give(S, dict(a, who=owner, to=who), t, end, place)
    if S.has.get(who) == kind:
        if S.shot.get("big") and size(kind)[2] < .6 and not {"root", "seat"} & set(S.cast[who].get("beats") or {}):      # they have it already and the joke is that they do: up it goes, beside the face
            hand, up = _grip(S, who, kind, "R")[0], t + min(.5, (end - t) * .3)
            if hand == "both" and OVERHEAD.search(f"{S.shot.get('say') or ''} {S.shot.get('joke') or ''} {S.shot.get('shows') or ''}"):      # like a cup they won (story 49: the box stayed at the belly)
                for s, q in (("R", -.2), ("L", .2)):
                    S.hand(who, s, (t, None), (up, _b(q, -.12, 2.0)), (S.n, _b(q, -.12, 2.04)))
                x, y = S.at(who)
                S.cast[who]["turn"] = 0
                S.see += [(x - .4, y, 2.4 * S.h(who)), (x + .4, y, .6)]
                return
            s = "R" if hand == "both" else hand
            k = -1 if s == "R" else 1
            S.hand(who, s, (t, None), (up, _b(k * .5, -.32, 1.5)), (S.n, _b(k * .5, -.32, 1.52)))
            x, y = S.at(who)
            S.cast[who]["turn"] = 0
            for w, c in S.cast.items():                             # nobody's finger in it
                if w != who and "beats" not in c and abs(c["at"][0] - x) < 1.3:
                    c["at"] = [round(x + (1.3 if c["at"][0] > x else -1.3), 3), c["at"][1]]
            S.see += [(x + k * .55, y - .3, 1.75), (x, y, .7)]
        return
    o = S.objects[kind]
    if size(kind)[2] < .4 and size(kind)[0] < .3 and kind not in S.has.values() and POCKET.search(S.shot.get("say") or "") and not re.search(r"\b(?:floor|ground|table|desk|counter|drawer)\b", S.shot.get("say") or "", re.I):
        return _out_of_the_pocket(S, a, t, end, place)
    if o.get("fresh"):
        k = 1 if S.at(who)[0] <= 0 else -1
        x, y = S.at(who)[0] + k * .75, min(.25, S.at(who)[1])
        if size(kind)[2] < .4 and place != "street":
            S.objects["stool"] = {"kind": "stool", "at": [round(x, 3), round(y, 3), 0], "rot": [0, 0, 0], "size": 1.0, "color": "", "text": "", "events": []}
            o["at"], o["rot"] = [round(x, 3), round(y - .02, 3), .565 + (.02 if size(kind)[3] == 0 else 0)], [-1.3 if kind == "notice" else 0, 0, 0]
        else:
            o["at"] = [round(x, 3), round(y, 3), o["at"][2]]
    high = size(kind)[2] < .9 and _grip(S, who, kind, "R")[0] == "both" and bool(OVERHEAD.search(f"{S.shot.get('say') or ''} {S.shot.get('joke') or ''} {S.shot.get('deed') or ''} {S.shot.get('touch') or ''}"))
    plan = fit([("wait", .2, 0, True), ("take", 1.0, .6, False), ("up", .6, .4, False)] if high else [("wait", .2, 0, True), ("take", 1.25, .7, False)], end - t, None if high else _word(S, a, t, end))
    _take(S, who, kind, t + plan["take"][0], t + plan["take"][1], place)
    done = t + plan["take"][1]
    if high:      # and up it goes, like a cup they won
        x, y = S.at(who)
        for s, q in (("R", -.2), ("L", .2)):
            S.hand(who, s, (min(S.n - .1, done + .4), _b(q, -.12, 2.0)), (S.n, _b(q, -.12, 2.04)))
        S.go(who, [[round(done, 3), x, y, S.turn(who)], [round(done + .35, 3), x, y, 10 if S.turn(who) > 0 else -10]])
        S.look(who, (done + .1, "camera"))
        S.see += [(x - .4, y, 2.4 * S.h(who)), (x + .4, y, .6)]
        return
    if o.get("text") and kind in ("paper", "notice", "phone", "sign") and (end - done > .15 or kind == "sign") and place != "rooftop":      # what's written on it is the point: they turn to us with it (cartoon 43 showed its blank back)
        x, y = S.at(who)
        if kind == "sign":                                          # turned to us while it comes out of the ground
            done -= (done - t) * .3
        S.go(who, [[round(done, 3), x, y, S.turn(who)], [round(min(end, done + .35), 3), x, y, 10 if S.turn(who) > 0 else -10]])


POCKET = re.compile(r"\b(?:(?:pull|tak|whip|get|fish|dig|slid)\w*(?: [\w'-]+){0,4} out\b|(?:pull|tak|whip|fish|dig|slid)\w* out\b|(?:from|out of|in|into) (?:your|his|her|the|my) (?:back )?(?:pocket|jacket|coat|purse))", re.I)


def rattles(kind):
    """A thing that's shaken in the hands, to hear what's in it; anything bigger is shaken where it stands."""
    return bool(kind and can(kind) and kind not in (*WALLED, *VEHICLES, *FLOOR) and size(kind)[2] < .6 and size(kind)[0] < .8)


def rattle(S, a, t, end, place):
    """They pick it up and shake it at the ear, up and down. In cartoon 37 the last joke was a box that jingles, and Gus only bent down to it."""
    who, kind = a["who"], a["to"]
    t = _ready(S, who, kind, t, end, place, S.at(who)[0])[1]
    rest, up = _grip(S, who, kind, "R")[2], t + min(.35, (end - t) * .3)
    rows = {s: [(t, _b(*rest[s]))] for s in rest}
    for n in range(max(4, int((end - up) / .15))):
        for s, (x, y, _) in rest.items():
            rows[s].append((up + n * .15, _b(x, y - .04, 1.13 + (.1 if n % 2 else -.1))))
    for s, r in rows.items():
        S.hand(who, s, *r)
    S.look(who, (t + .02, [S.at(who)[0], S.at(who)[1] - .5, 1.25]), (max(up, end - .5), "camera"))
    x, y = S.at(who)
    S.see += [(x, y - .4, 1.5), (x, y, 1.75), (x, y, .8)]


def _out_of_the_pocket(S, a, t, end, place):
    """A small thing somebody has on them: the hand goes down to the hip and comes up with it, in front of the chest where it can be seen. It used to lie on the ground until they knelt for it."""
    who, kind = a["who"], a["what"]
    if "root" not in S.beats(who):
        S.go(who, [[0, *S.at(who), 0]])
    x, y = S.at(who)
    plan = fit([("wait", .2, 0, True), ("down", .45, .22, False), ("up", .5, .3, False), ("look", .7, .3, False)], end - t, None)
    low, up = t + plan["down"][1], t + plan["up"][1]
    S.hand(who, "R", (t + plan["down"][0], None), (low, _b(-.27, -.12, .74)), (low + .08, _b(-.27, -.12, .74)), (up, _b(-.24, -.44, 1.12)), (S.n, _b(-.24, -.44, 1.14)))
    how = _grip(S, who, kind, "R")[1]
    S.event(kind, 0, "drive", path=[[0, x - .27, y - .1, .74, 0], [round(low, 3), x - .27, y - .1, .74, 0]], sizes=[[0, .0001], [round(low, 3), .0001], [round(low + .1, 3), 1]])
    S.event(kind, round(low + .05, 3), "held", by=who, hand="R", **how)
    S.contacts.append({"t": round(low + .08, 3), "who": who, "with": "R", "what": kind, "at": None, "own": True})
    S.look(who, (0, "camera"), (max(.02, low - .15), [x - .3, y - .2, .8]), (up, [x - .24, y - .5, 1.15]))
    S.see += [(x - .45, y, .65), (x + .45, y, 1.5)]
    S.has[who] = kind


def attach(S, a, t, end, place):
    who, kind, to = a["who"], a["what"], a["to"]
    o = S.objects[kind]
    if to in S.cast:                                                # on somebody's chest
        him = S.cast[to]
        x, y = S.at(to)
        k = _side(S, who, x)
        him["turn"] = k * 24 if "beats" not in him else him["turn"]
        hand, t = _ready(S, who, kind, t, end, place, x)
        plan = fit([("go", .45, .15, True), ("lift", .4, .25, False), ("slap", .16, .12, False), ("press", .5, .2, False), ("off", .3, .15, True)], end - t)
        stand, chest = (x + k * .76, y + .02), (x + k * .03, y - .27, .99 * S.h(to))
        _path(S, who, stand, _yaw(stand, (x, y), 85), t + plan.get("go", (0, 0))[0], t + plan["lift"][0] + .05, .7)
        at = t + plan["slap"][1]
        s = hand if hand != "both" else "R"
        S.hand(who, s, (t + plan["lift"][0], _b(*HOLD_AT[s])), (t + plan["lift"][1], _b(-.12 if s == "R" else .12, -.3, 1.3)), (at, _w(*chest)), (at + .1, _w(*chest)), (t + plan["press"][1], _w(chest[0], chest[1], chest[2] - .02)),
               (t + plan["press"][1] + .25, None))
        S.event(kind, at, "worn", by=to)
        S.touch(at, who, s, kind, on=to)
        S.go(who, [[t + plan["press"][1], *stand, S.turn(who)], [min(S.n, t + plan["press"][1] + .3), stand[0] + k * .25, stand[1], k * -45]])
        S.look(who, (t, [x, y, 1.1]), (at + .3, [x, y, 1.45]))
        him["then"] = ["disbelief", round(at, 2)]
        him["looks"] = [[0, [*stand, 1.4]], [round(at + .1, 2), [x, y - .4, .8]], [round(min(S.n - .1, at + .6), 2), "camera"]]
        S.see += [chest, (*stand, 1.6), (x, y, 1.6)]
        S.has.pop(who, None)
        return
    from builder import acted
    if a.get("tops") and S.wall:
        return acted.on_door_top(S, a, t, end, place)
    if acted.on_sill(to, kind):
        return acted.put_on_sill(S, a, t, end, place)
    (x, y, z), half = _surface(S, to, None, place)
    if kind != "notice":
        z = max(z, .6)
    if to == "door" and kind == "paper" and "notice" in S.objects and S.objects["notice"].get("taped"):
        from builder import acted
        z = acted.LOW_NOTE                                          # under the one that hangs there
    hand, t = _ready(S, who, kind, t, end, place, x)
    k = _side(S, who, x)
    plan = fit([("go", .6, .2, True), ("lift", .4, .25, False), ("press", .15, .12, False), ("tape", .75, .3, False), ("off", .35, .2, False)], end - t)
    stand = (x + k * .62, y - .44)
    turn = -k * 116
    _path(S, who, stand, turn, t + plan.get("go", (0, 0))[0], t + plan["lift"][0] + .06, .9)
    s = "L" if k < 0 else "R"                                       # the hand next to the wall
    other = "R" if s == "L" else "L"
    spot = (x, y - .045, z)
    edge, at = (x + k * .24, y - .06, z - .08), t + plan["press"][1]
    if hand in ("L", "R") and hand != s:                            # it changes hands on the way, in front of the belly
        change = t + plan["lift"][0] + .04
        how = _grip(S, who, kind, s)
        S.hand(who, hand, (change - .1, _b(0, -.4, 1.0)), (change + .05, _b(0, -.4, 1.0)), (change + .2, None))
        S.hand(who, s, (max(0, change - .3), None), (change - .02, _b(0, -.4, 1.0)))
        S.event(kind, change, "held", by=who, hand=s, **dict(how[1], off_by=[-k * .2, -.02, .06]))
    S.hand(who, s, (t + plan["lift"][1], _w(x + k * .22, y - .2, z - .06)), (at, _w(*edge)), (t + plan["tape"][1], _w(*edge)), (t + plan["off"][1], _b(.3 if s == "L" else -.3, -.25, .8)))
    a0, a1 = t + plan["tape"][0], t + plan["tape"][1]
    corners = [(x + k * .2, z + .15), (x + k * .06, z + .15), (x + k * .14, z)]
    rows = [(max(at - .25, 0), None)]
    for i, (cx, cz) in enumerate(corners):                          # presses the tape down, one corner after the other
        u = a0 + (a1 - a0) * (i + .6) / len(corners)
        rows += [(u - .05, _w(cx, y - .12, cz)), (u, _w(cx, y - .05, cz)), (u + .05, _w(cx, y - .12, cz))]
    S.hand(who, other, *rows, (t + plan["off"][1], None))
    S.event(kind, at, "rest", at=[round(v, 3) for v in spot], rot=[0, 0, 0], tape=kind == "notice")
    S.touch(at, who, s, kind, at=edge)
    S.touch(a0 + (a1 - a0) * 1.6 / 3, who, other, kind, at=(corners[1][0], y - .05, corners[1][1]))
    S.look(who, (t, [x, y, z]), (a1, [x, y, z]), (t + plan["off"][1], "camera"))
    back = (stand[0] + k * .16, stand[1] - .12)
    S.go(who, [[t + plan["off"][0], *stand, turn], [t + plan["off"][1], *back, -k * 60]])
    S.see += [(x - k * .3, y, z + .25), (x, y, z - .4), (*stand, 1.6), (stand[0] + k * .15, stand[1], 1.0)]
    S.has.pop(who, None)


def tear_off(S, a, t, end, place):
    who, kind = a["who"], a["what"]
    if a.get("off"):
        return relations.unwrap(S, a, t, end, place)
    o, worn = S.objects[kind], None
    worn = next((e["by"] for e in o["events"] if e["do"] == "worn"), None)
    from builder import having
    owner = having.holder(S, who, kind)
    if owner and not worn:
        return having.snatch(S, a, t, end, owner)
    if worn == who and any(e["do"] == "worn" and e.get("at") == "head" for e in o["events"]):
        from builder import acted
        return acted.off_head(S, a, t, end)
    if worn == who or S.has.get(who) == kind:                       # off their own chest
        _has_off(S, who, kind, t, end, "fall" in str(a.get("ends")) and S.n > 1.4, place)
        return
    grows = next((q for q in (*S.objects.values(), *S.props) if q["kind"] == a.get("of")), None) if not worn else None
    if grows:                                                       # it's still on the plant, on the side they stand: a leaf stood on the rug beside it (story 51)
        wide, deep, high, _ = (v * grows["size"] for v in size(a["of"]))
        side = _side(S, who, grows["at"][0])
        o["at"], o["rot"] = [round(grows["at"][0] + side * wide * .42, 3), round(grows["at"][1] - deep * .3, 3), round(grows["at"][2] + max(.3, high * .62), 3)], [0, side * .9, 0]
        S.see += [(grows["at"][0] - wide / 2, grows["at"][1], grows["at"][2] + high), (grows["at"][0] + wide / 2, grows["at"][1], grows["at"][2])]
    x, y, z = ([*S.at(worn), .99 * S.h(worn)] if worn else o["at"])
    y -= .28 if worn else .05
    k = _side(S, who, x)
    plan = fit([("go", .5, .15, True), ("reach", .4, .25, False), ("rip", .2, .15, False), ("hold", .4, .2, False)], end - t, _word(S, a, t, end))
    stand = (x + k * .56, y - .42 if not worn else y + .12)
    _path(S, who, stand, -k * (100 if not worn else 78), t, t + plan["reach"][0] + .08, .8)
    s, grab = ("L" if k < 0 else "R") if not worn else "R", t + plan["reach"][1]
    _, how, rest = _grip(S, who, kind, s)
    edge = (x + k * .2, y, z - .04)
    S.hand(who, s, (t + plan["reach"][0], None), (grab, _w(*edge)), (grab + .06, _w(*edge)), (t + plan["rip"][1] + .06, _b((.3 if s == "L" else -.3), -.36, 1.15)), (end, _b(*(rest.get(s) or HOLD_AT[s]))))
    S.event(kind, grab + .05, "held", by=who, hand=s, **how)
    S.touch(grab + .03, who, s, kind, at=edge) if not worn else S.touch(grab + .03, who, s, kind, on=worn)
    S.look(who, (t, [x, y, z]), (end, "camera"))
    S.see += [(x - k * .3, y, z + .25), (x, y, z - .3), (*stand, 1.6), (stand[0] - .35, stand[1], .9)]
    S.has[who] = kind


def _has_off(S, who, kind, t, end, falls=False, place=""):
    x, y = S.at(who)
    if falls:
        fall = end = t + (end - t) * .55
    grab = t + (end - t) * .45
    S.go(who, [[0, x, y, 6]])
    S.hand(who, "R", (t, None), (grab, _b(-.1, -.32, .98)), (grab + .06, _b(-.1, -.32, .98)), (end, _b(-.34, -.4, 1.05)))
    S.event(kind, grab + .04, "held", by=who, hand="R", **_grip(S, who, kind, "R")[1])
    S.touch(grab + .04, who, "R", kind, on=who)
    S.see += [(x, y, 1.6), (x, y, .7), (x - .8, y, 1), (x + .3, y, 1)]
    S.has[who] = kind
    if falls:                                                       # ripped off and thrown on the floor, where it lies until somebody picks it up
        drop(S, {"who": who, "do": "drop", "what": kind, "to": None, "ends": "", "word": ""}, fall, S.n - .05, place)


def put_on(S, a, t, end, place):
    """A thing goes on somebody's head, their own or another's, and stays on."""
    if a.get("flips"):
        from builder import blocked
        return blocked.flip(S, a, t, end, place)
    who, kind, to = a["who"], a["what"], a["to"]
    x, y = S.at(to)
    hand, t = _ready(S, who, kind, t, end, place, x)
    k, top = _side(S, who, x), 1.75 * S.h(to) - (.45 if S.cast[to]["does"] == "kneel" else 0)
    plan = fit([("go", .5, .15, True), ("lift", .45, .3, False), ("on", .2, .14, False), ("after", .8, .4, False)], end - t, _word(S, a, t, end - .5))
    up, at = t + plan["lift"][1], t + plan["on"][1]
    rest = _grip(S, who, kind, "R")[2]
    both = who != to and hand != "both" and re.search(r"\b(?:both|her|his) hands\b", f"{S.shot.get('deed') or ''} {S.shot.get('touch') or ''}", re.I)
    if both and place == "living_room" and not S.wall and k > 0 and x > -.75 and not {"root", "seat", "ride"} & set(S.cast[to].get("beats") or {}):      # clear of the coffee table, or she reaches over from in front of it
        x = S.cast[to]["at"][0] = -.75
        if not {"root", "seat", "ride"} & set(S.cast[who].get("beats") or {}):
            S.cast[who]["at"] = [.3, -.5]
    if who != to:
        stand = (x + k * (.74 if both else .62), y - .04)
        turn = _yaw(stand, (x, y), 80)
        _path(S, who, stand, turn, t, t + plan["lift"][0] + .04, .7)
        S.go(who, [[at + (.4 if both else .15), *stand, turn], [min(S.n, at + (.75 if both else .5)), stand[0] + k * .2, stand[1], turn * .6]])
        S.cast[to]["turn"] = k * 14 if "beats" not in S.cast[to] else S.cast[to]["turn"]
    for s in ("R", "L") if hand == "both" or who == to or both else (hand,):
        q = {"R": -.2, "L": .2}[s]
        high, on = (_b(q, -.12, 2.0), _b(q, -.1, 1.7)) if who == to else (_w(x + k * .16, y + (q if hand == "both" else -.1), top + .42), _w(x + k * .16, y + (q if hand == "both" else -.1), top + .1))
        if both:                                                    # one on each side of it, and they stay there a moment: it hopped onto his head (cartoon 88, shots 2 and 19)
            high, on = ({"w": [round(x + k * .24, 3), round(y - .04 - q * 1.5 * k, 3), round(top + z, 3)]} for z in (.3, .06))
        S.hand(who, s, (t + plan["lift"][0], _b(*rest[s]) if s in rest else None), (up, high), (at, on), (at + (.4 if both else .12), on), (min(S.n, at + (.7 if both else .45)), None))
    S.event(kind, max(.01, at - .1), "worn", by=to, at="head", **relations.fitted(kind))
    if who != to:
        S.touch(at, who, "both" if hand == "both" else hand, to, on=to, tool=.12)
    else:
        S.contacts.append({"t": round(at, 3), "who": who, "with": "seat", "what": kind, "at": None, "own": True})
    if "beats" not in S.cast[to]:                                   # it lands on them: down a little and up again
        S.cast[to]["shift"] = [[round(max(0, at - .02), 3), 0, 0, 0], [round(at + .08, 3), 0, 0, -.07], [round(at + .24, 3), 0, 0, 0]]
        S.cast[to]["then"] = ["disbelief", round(at, 2)]
    S.look(who, (t, [x, y, top]), (min(S.n, at + .4), "camera"))
    S.see += [(x, y, top + .35), (x, y, .55)] + ([(*S.at(who), 1.6 * S.h(who))] if who != to else [])
    S.has.pop(who, None)


def break_through(S, a, t, end, place):
    """They come through a shut door: it shakes, falls flat to our side, and they run in over it, whoever else runs in this shot behind them."""
    from builder import acted
    who, x = a["who"], S.wall["x"]
    at = t + max(.3, min(end - t - .8, a["at"] - t if a.get("at") is not None else (end - t) * .32))
    many = re.search(r"\b(they|all|every\w*|party|crowd|whole|gang|people|guests|family|adults|both)\b", S.shot.get("say") or "", re.I)
    behind = [w for w, c in S.cast.items() if w != who and w != "gus" and "beats" not in c and (many or {c["does"], (c.get("next") or [None])[0]} & {"run", "walk", "jump", "cheer", "panic"})]
    ends = [(x, -.45), (x - .72, -.05), (x + .72, -.05)]
    full = {s: S.beats(who)[s][-1][1] for s in "RL" if who in S.has and S.beats(who).get(s)}      # what they carry in ends up in front of them again, in both hands
    for i, w in enumerate([who, *behind][:3]):
        go = at + .24 * i
        S.go(w, [[0, x, WALL_Y + .62 + .1 * i, 0], [max(.02, go - .05), x, WALL_Y + .6, 0], [go + .26, x, WALL_Y + .55, 0], [go + .46, x, WALL_Y - .45, 0], [min(S.n - .02, go + .75), *ends[i], 0]])
        if i == 0:                                                  # shoulders first, both arms out in front
            for s, q in (("R", -.2), ("L", .2)):
                S.hand(w, s, (max(0, at + .1), None), (at + .3, _b(q, -.42, 1.25)), (at + .5, _b(q * 1.6, -.4, 1.5)), (at + .8, full.get(s)))
            S.beats(w)["lean"] = [[max(0, at + .1), .1], [at + .35, .35], [at + .7, .05]]
        S.look(w, (0, "camera"))
        S.contacts.append({"t": round(min(S.n - .05, go + .6), 3), "who": w, "with": "seat", "what": "door", "at": None, "own": True})
    for i, (w, c) in enumerate((w, c) for w, c in S.cast.items() if w != who and w not in behind):      # whoever is already in there makes room
        if "beats" not in c:
            c["at"] = [round(x + (-1.15 if i % 2 == 0 else 1.15), 3), -.5]
            c["turn"] = 35 if i % 2 == 0 else -35
            c["next"], c["then"] = ["gasp", round(at, 2)], ["shocked", round(at, 2)]
            S.see.append((c["at"][0] + (-.3 if i % 2 == 0 else .3), -.5, 1.5))
    kind = a.get("with")
    if kind in S.objects:                                           # the fridge comes in through the same door, dragged along behind their back
        big, to = size(kind), (x + .5, -.28)
        near, far = WALL_Y - .2, WALL_Y + 1.2 + big[1] / 2
        S.go(who, [[min(S.n - .02, at + 1.05), x - .62 - max(0, big[0] - .7) / 2, -.55, 30]])
        S.objects[kind]["events"] = []
        S.event(kind, 0, "drive", path=[[0, x, far, 0, 0], [round(at + .2, 3), x, far, 0, 0], [round(min(S.n - .06, at + .75), 3), x, near - .1, 0, .05], [round(min(S.n - .02, at + 1.15), 3), *to, 0, 0], [round(S.n + .2, 3), *to, 0, 0]])
        S.see += [(to[0] + big[0] / 2, to[1], big[2]), (to[0], to[1], .05)]
    acted.rides_door(S, who, x, at)
    S.event("door", max(.02, at - .2), "hit", way=1)
    S.event("door", at, "down", way=1)
    S.shake = True
    wide = .5 if not behind else .95
    S.see += [(x - wide, -.05, 1.7), (x + wide, -.05, .3), (x, WALL_Y, 2.05), (x, -.45, .05)]


def through_wall(S, a, t, end, place):
    """A car, or somebody running, comes straight through the wall: it cracks, bits fly, and they stand in the room with the hole behind them. Outside it goes in, and its back sticks out."""
    who, ride = a.get("who") if a.get("who") in S.cast else None, a.get("what") or None
    if not S.wall or not (who or ride in S.objects):
        return
    x = S.wall["x"]
    at = t + max(.35, min(end - t - .7, a["at"] - t if a.get("at") is not None else (end - t) * .35))
    into = relations.inside(place)
    way = -1 if into else 1                                         # towards us, or away
    o = _add(S, _entry({}, "hole", place, spot="wall", size=HOLE * (1.0 if ride else 1.15)), {}, place)
    o["at"], o["rot"] = [round(x, 3), round(WALL_Y - .056, 3), .95 if ride else 1.0], [0, 0, 0]
    if ride:                                                        # bigger than what comes through it, or a truck stands in front of a whole wall (story 49)
        tall = size(ride)[2] * S.objects[ride]["size"]
        o["size"], o["at"][2] = round(max(HOLE, tall * 2.1), 3), round(max(.95, tall * .62), 3)
    S.event("hole", at, "appear", way=1)
    if ride:
        long, _, high, _ = (v * S.objects[ride]["size"] for v in size(ride))
        S.objects[ride]["events"] = []
        near = lambda v: round(WALL_Y - way * long / 2 + way * v, 3)      # noqa: E731      how far its nose is through
        stop = min(1.25, long * .5) if into else long * .68        # its back still sticks out
        rows = [[0, x, near(-1.6), 0, 0], [round(at, 3), x, near(-.05), 0, 0], [round(at + .16, 3), x, near(stop * .8), .05, 0], [round(at + .34, 3), x, near(stop), 0, 0], [round(S.n + .2, 3), x, near(stop), 0, 0]]
        S.event(ride, 0, "drive", yaw=round(math.radians(90 if into else -90), 4), path=rows)
        front = WALL_Y - (stop if into else long - stop)
        if who and into:                                            # whoever drives looks out of the roof
            c = S.cast[who]
            cab = ride == "truck"                                   # its box is higher than the driver: out of the roof of the cab, at the front
            c["z"] = .86 if cab else .42
            S.go(who, [[r[0], x, r[2] - (1.25 if cab else -.02), 0] for r in rows[:-1]])
            S.look(who, (0, "camera"))
            S.hand(who, "R", (at, None), (at + .3, _b(-.42, -.1, 1.9)), (S.n, _b(-.36, -.1, 1.85)))
            S.hand(who, "L", (at, None), (at + .3, _b(.42, -.1, 1.9)), (S.n, _b(.36, -.1, 1.85)))
    else:
        long, high, front = .5, 1.75, -.35
        c = S.cast[who]
        S.go(who, [[0, x, WALL_Y + 1.3, 0], [max(.02, at - .04), x, WALL_Y + .35, 0], [at + .22, x, WALL_Y - .5, 0], [min(S.n - .02, at + .6), x, front, 0]])
        for s, q in (("R", -.2), ("L", .2)):
            S.hand(who, s, (max(0, at - .1), None), (at + .05, _b(q, -.42, 1.25)), (at + .4, _b(q * 1.6, -.4, 1.5)), (at + .8, None))
        S.beats(who)["lean"] = [[max(0, at - .1), .1], [at + .1, .35], [at + .6, .05]]
        S.look(who, (0, "camera"))
    first = -1
    for i, c in enumerate(c for w, c in S.cast.items() if w != who and "beats" not in c):      # whoever is in the room is beside it, and jumps
        first = side = (-1 if c["at"][0] < x else 1) if i == 0 else first * (-1 if i % 2 else 1)
        c["at"] = [round(x + side * (size(ride)[1] / 2 + .5 if ride else .95), 3), -.35 - .1 * i]
        c["turn"], c["next"], c["then"] = side * -30, ["gasp", round(at, 2)], ["scream", round(at + .1, 2)]
        S.see.append((c["at"][0] + side * .3, c["at"][1], 1.75))
    S.contacts.append({"t": round(min(S.n - .05, at + .3), 3), "who": who or next(iter(S.cast), None), "with": "seat", "what": ride or "wall", "at": None, "own": True})
    S.shake = True
    S.keys.append(((x, WALL_Y, 1.0), at + .1))
    S.see += [(x - .95, WALL_Y, 1.9), (x + .95, WALL_Y, 1.9), (x, front, .05), (x, WALL_Y, 2.2 if ride and who else 1.9)]


def pile_on(S, a, t, end, place):
    """Everybody else in the shot comes flying and lands on top of one person, in a heap on the floor."""
    who, to = a["who"], a["to"]
    x, y = max(-.3, min(.3, S.at(to)[0])), min(S.at(to)[1], -.35)
    top = [who] + [w for w in S.cast if w not in (who, to)]
    first = t + max(.45, min(end - t - .5 - .3 * (len(top) - 1), a["at"] - t if a.get("at") is not None else (end - t) * .4))
    under = S.cast[to]
    for c in S.cast.values():
        for k in ("beats", "next", "shift", "reel", "holds"):
            c.pop(k, None) if k != "holds" or c is not under else None
    under.update(at=[round(x + .06, 3), y], shift=[[0, 0, 0], [S.n + .1, 0, 0]], turn=0, does="fall", late=round(max(0, first - .4), 3), down=False, lift=0, then=["scream", round(first, 2)])
    for i, w in enumerate(top[:2]):
        c, at, side = S.cast[w], first + .3 * i, -1 if i % 2 == 0 else 1
        c.update(at=[round(x + side * -.12, 3), round(y - .03 * (i + 1), 3)], turn=0, does="fall", down=True, late=0, lift=round(.36 * (i + 1), 2), mood="excited" if c["mood"] in ("neutral", "happy") else c["mood"])
        c["shift"] = [[round(max(0, at - .5), 3), side * 2.4, 0, 1.0], [round(at - .22, 3), side * 1.0, 0, .85], [round(at, 3), 0, 0, 0], [round(at + .1, 3), 0, 0, .07], [round(at + .2, 3), 0, 0, 0]]
        S.contacts.append({"t": round(min(S.n - .05, at + .2), 3), "who": w, "with": "seat", "what": to, "at": None, "own": True})
    S.contacts.append({"t": round(min(S.n - .05, first + .35), 3), "who": to, "with": "seat", "what": who, "at": None, "own": True})
    S.shake = True
    S.keys += [((x - .55, y - .1, .28), first + .3)]
    S.see += [(x - .95, y, .05), (x + 1.0, y, .05), (x, y, 1.75 * S.h(to)), (x + .5, y, .5 + .36 * len(top[:2]))]


def put(S, a, t, end, place):
    who, kind, to = a["who"], a["what"], a["to"]
    if to in S.cast:
        return put_on(S, a, t, end, place)
    from builder import acted, having
    if to in S.objects and size(kind)[2] < .4 and having.holder(S, who, to) and size(to)[2] < .6:
        return having.into_held(S, a, t, end, place)
    if to == "fridge" and place == "kitchen" and size(kind)[2] < .6 and acted.IN_FRIDGE.search(acted.told(S.shot)):
        return perform.into_fridge(S, a, t, end, place)
    wide, deep, high, mid = (v * S.objects[kind]["size"] for v in size(kind))
    was = (a.get("from") or {}).get(kind) or {}
    if (S.objects[kind].get("fresh") or was.get("new") and was.get("spot") == to) and kind not in S.has.values() and who not in S.has and high < .7 and to not in S.objects:
        _has(S, who, kind)                                          # he comes with it: he picked the stack up from where he put it (cartoon 69, shot 22)
    if to in S.objects and to not in WALLED or to in FURNITURE.get(place, {}):
        base = S.objects[to]["at"] if to in S.objects else FURNITURE[place][to]
        front = base[1] - size(to)[1] / 2
        spot = (base[0], min(base[1] - .05, front + .16), base[2] + (SEAT[to][2] if to in ("couch", "bed", "toilet", "chair") else min(2.0, size(to)[2] * (S.objects[to]["size"] if to in S.objects and high >= .6 else 1))))      # something big goes on top of all of a big pile, not into it (story 68: the couch on the wall of boxes); a dog on a chair sits on the seat, not on top of its back (story 34)
        if to == "bed":                                             # in the middle, or on the belly of whoever lies there, and it's put there from behind: from in front their back is all there is to see
            spot = (base[0] + (.3 if _abed(S) else .1), base[1] - .08, base[2] + (IN_BED if _abed(S) else .5))
    else:
        from builder import stage
        at = stage.places()[place]["spots"].get(to)
        x, y = S.at(who)
        spot = (at[0], min(.4, at[1]), at[2] if .1 < at[2] < 1.2 else 0) if at and to not in ("wall", "air", "in front of face") else (x + (.85 if x <= 0 else -.85), y, 0)
        front = spot[1]
    if S.wall:
        spot = (max(-1.1, min(1.1, spot[0])), min(.4, spot[1]), spot[2])
    hand, t = _ready(S, who, kind, t, end, place, spot[0])
    k = _side(S, who, spot[0])
    plan = fit([("go", .8, .3, True), ("lower", .5, .3, False), ("off", .4, .2, False)], end - t, _word(S, a, t, end))
    stand = (spot[0] + k * (.45 + (wide / 2 if hand == "both" else 0)), min(.6, spot[1]) - .05) if spot[2] < .1 or size(to)[0] < .8 else (spot[0] + k * .34, front - .24)
    if to == "bed":
        stand = (spot[0] + .1, base[1] + .78)
        S.go(who, [[0, stand[0] + .25, stand[1], 0]]) if not (S.cast[who].get("beats") or {}).get("root") else None
    turn = _yaw(stand, spot, 80)
    down = t + plan["lower"][1]
    _path(S, who, stand, turn, t + plan.get("go", (0, 0))[0], t + plan["lower"][0] + .06, 1.0)
    rest_z = spot[2] + (high / 2 if mid == 0 and kind != "notice" else .01)
    r = math.radians(turn)
    half = min(.3, wide / 2)
    rows = {"L": (spot[0] + math.cos(r) * half, spot[1] + math.sin(r) * half, rest_z + mid), "R": (spot[0] - math.cos(r) * half, spot[1] - math.sin(r) * half, rest_z + mid)} if hand == "both" else {hand: (spot[0], spot[1], rest_z + max(mid, .06))}
    rest = _grip(S, who, kind, "R")[2]
    for s, p in rows.items():
        S.hand(who, s, (t + plan["lower"][0], _b(*(rest.get(s) or HOLD_AT[s]))), (down, _w(*p)), (down + .08, _w(*p)), (t + plan["off"][1], None))
    S.event(kind, down + .02, "rest", at=[round(v, 3) for v in (spot[0], spot[1], rest_z)], rot=[-1.45, 0, 0] if kind == "notice" else [0, 0, 0])
    S.touch(down, who, hand, kind, at=rows[hand if hand != "both" else "R"])
    if t + plan["off"][1] - down > .2:                              # and out of the way, so it's seen where it is now
        S.go(who, [[down + .1, *stand, turn], [t + plan["off"][1], stand[0] + k * .22, stand[1] - .1, turn * .5]])
    S.look(who, (t, [spot[0], spot[1], rest_z + .2]), (down + .1, [spot[0], spot[1], rest_z + .2]), (end, "camera"))
    S.see += [spot, (spot[0], spot[1], spot[2] + high), (*stand, 1.55), (*S.at(who), 1.0)] + ([(spot[0] - wide / 2, spot[1], spot[2] + high / 2), (spot[0] + wide / 2, spot[1], spot[2] + high / 2)] if high >= .6 else [])      # all of a couch up there
    S.has.pop(who, None)


OUT_OF_WINDOW = re.compile(r"\b(?:out|through)(?: of)? (?:the|his|her|your|an?) (?:\w+ )?window\b", re.I)


def _goes_out(shot, to):
    return to == "window" and bool(OUT_OF_WINDOW.search(f"{shot.get('say') or ''} {shot.get('deed') or ''}"))


def throw(S, a, t, end, place):
    who, kind, to = a["who"], a["what"], a["to"]
    if to in S.cast:
        x, y = S.at(to)
        head = re.search(r"\b(head|face|skull)\b", (S.shot.get("say") or "") + a["ends"], re.I)
        mark, near = (x, y - (.3 if head else .12), (1.56 if head else 1.42) * S.h(to)), x
    elif to in S.objects or to in FURNITURE.get(place, {}):
        mark = _surface(S, to, None, place)[0]
        near = mark[0]
    else:
        near = S.at(who)[0] + (1.4 if S.at(who)[0] <= 0 else -1.4)
        mark = (near, S.at(who)[1] - .1, .1)
    hand, t = _ready(S, who, kind, t, end, place, near)
    k = _side(S, who, near)
    behind = mark[1] > .6                                           # at a wall or window: from in front of it, to the side
    stand = (near + k * (.85 if behind else 1.15), min(.3, mark[1] - .75) if behind else mark[1] + .02)
    if to in S.cast and "beats" not in S.cast[to]:
        S.cast[to]["turn"] = k * 40
    plan = fit([("go", .35, .1, True), ("wind", .42, .26, False), ("let", .14, .12, False), ("flight", .3, .22, False), ("after", .6, .35, False)], end - t, None)
    turn = _yaw(stand, mark, 100)
    _path(S, who, stand, turn, t, t + plan["wind"][0] + .05, .5)
    go = t + plan["let"][1]
    hit = t + plan["flight"][1]
    out = _goes_out(S.shot, to)
    if kind == "tv" and not S.objects[kind].get("bare") and size(kind)[2] > 1:      # the set goes, its cupboard stays: it hung on his back (cartoon 75, shot 14)
        o = S.objects[kind]
        stand = (stand[0], min(stand[1], o["at"][1] - .62))         # in front of the cupboard, not in it
        for r in S.beats(who).get("root") or []:
            if r[0] >= t:
                r[2] = round(min(r[2], stand[1]), 3)
        S.loose.append({"kind": "tv", "at": [*o["at"]], "rot": [*o.get("rot", (0, 0, 0))], "size": o["size"], "color": "", "text": "", "events": [], "bare": "cupboard"})
        o["bare"] = "set"
        for e in o["events"]:
            if e["do"] == "held" and e.get("off_by"):
                e["off_by"] = [*e["off_by"][:2], round(-.82 * o["size"], 3)]
    for s in ("R", "L") if hand == "both" else (hand,):
        x = -.2 if s == "R" else .2
        S.hand(who, s, (t + plan["wind"][0], _b(*(_grip(S, who, kind, "R")[2].get(s) or HOLD_AT[s]))), (t + plan["wind"][1], _b(x * 1.3, .22, 1.62)), (go, _b(x * .7, -.5, 1.5, swing=1)), (go + .16, _b(x * .4, -.45, .95, swing=1)), (go + .6, None))
    S.beats(who)["lean"] = [[t + plan["wind"][0], 0], [t + plan["wind"][1], -.26], [go + .04, .34], [min(S.n, go + .55), .04]]
    way = -k
    floor = (mark[0] - way * .15, min(mark[1] - .3, .3), .02 if size(kind)[3] else size(kind)[1] / 2 + .01)
    S.event(kind, go, "fly", to=[round(v, 3) for v in mark], secs=round(hit - go, 3), arc=.12, spin=way * 7, land=[round(v, 3) for v in floor], flat=1.57 if kind in ("notice", "paper", "bottle", "remote", "hammer", "knife") else 0)
    if out:                                                         # through the glass and gone: it bounced off and tipped over him in the room (cartoon 75, shot 14)
        S.objects[kind]["events"][-1].update(to=[round(mark[0], 3), 2.4, 1.75], secs=round(max(.55, hit - go), 3), spin=way * 2.4, land=[round(mark[0], 3), 7.5, -.6])
        S.event("window", go + .3, "break", way=1)
    elif _shatters(a):
        S.event(kind, hit, "break", way=way)
    if to in S.cast:
        _react(S, to, a["ends"] or "stumbles", hit, way)
        S.stars.append({"t": round(hit, 3), "who": to})
    elif to in S.objects:
        if "break" in a["ends"]:
            S.event(to, hit, "break", way=way)
        S.event(to, hit, "hit", way=way)
    S.contacts.append({"t": round(max(.02, go - .04), 3), "who": who, "with": "R" if hand == "both" else hand, "what": kind, "at": None})
    S.contacts[-1].update(own=True)
    S.look(who, (0, list(mark)))
    S.see += [mark, (*stand, 1.75), (stand[0] + k * .2, stand[1], 1.0), (mark[0], mark[1], .35)] + ([(mark[0] + way * .3, mark[1], 1.2)] if to in S.cast else [])
    S.has.pop(who, None)


def smash(S, a, t, end, place):
    from builder import acted
    if acted.pounds(S, a, t, end, place) or acted.bangs_head(S, a, t, end):
        return
    who, to, tool = a["who"], a["to"], a.get("with")
    if a["do"] == "kick":
        return kick(S, a, t, end, place)
    if not tool and S.has.get(who) and size(S.has[who])[2] < .5 and S.has[who] != "notice" and S.has[who] != to:
        tool = S.has[who]
    if S.has.get(who) == to:                                        # what they hold goes on the floor
        return throw(S, dict(a, do="throw", what=to, to="floor", ends="breaks"), t, end, place)
    if to in S.cast:
        x, y = S.at(to)
        mark, half = (x, y - .05, (1.42 if tool else 1.3) * S.h(to)), 0.0
    else:
        o = S.objects.get(to)
        if o and to not in WALLED and .5 < o["at"][2] < 1.1 and o["at"][1] > 1:      # on the worktop, and he hits it from before that: he stood in the cupboards up to the chest (story 93)
            o["at"][1] = 1.16
            if who not in S.rides:
                S.cast[who]["at"] = [S.at(who)[0], min(.5, S.at(who)[1])]
            for p in S.props:                                       # and whoever is told off for it sits beside him, not with its nose at the camera
                if p["kind"] in ("dog", "cat") and p["at"][2] < .1:
                    p["at"][:2] = [round(o["at"][0] + .75, 3), .5]
                    S.see += [(p["at"][0] + .3, .5, .05), (p["at"][0], .5, .6)]
        mark, half = _surface(S, to, None, place)
    if to in ("phone", "remote", "glass") and to in S.objects:      # big enough to see it break
        S.objects[to].update(size=1.8 if to != "glass" else 1.4, text="")      # with a name on it a phone is as tall as a person's legs
        mark, half = _surface(S, to, None, place)
        if to == "phone" and S.objects[to]["at"][2] > .2:           # it stands on the table, not halfway in it
            S.objects[to]["at"][2] = round(S.objects[to]["at"][2] + .135, 3)
    if tool:
        _, t = _ready(S, who, tool, t, end, place, mark[0])
    k = _side(S, who, mark[0])
    flat = to not in S.cast and size(to)[0] > .5                    # a front to hit, not a thing to stand beside
    long = {"hammer": .25, "pan": .3, "bottle": .2, "knife": .2}.get(tool, .1 if tool else 0)
    aim = (mark[0] + k * (min(.12, half * .3) if flat else .1 if to in S.cast else half * .6), mark[1] - .01, mark[2])
    stand = (aim[0] + k * (.5 if flat else .5 + long * .55), aim[1] - (.42 + long * .5) if flat else aim[1] + (.0 if to in S.cast else .1))
    turn = _yaw(stand, aim, 112)
    v = (stand[0] - k * .02 - aim[0], stand[1] - aim[1], .9 * (1.2 - aim[2]))
    d = max(.01, math.sqrt(sum(q * q for q in v)))
    fist = tuple(p + q / d * long for p, q in zip(aim, v))
    if tool and to in S.cast:                                       # against the side of the head, a little nearer to us so nothing hides it
        aim = (mark[0] + k * .12, mark[1] - .14, 1.5 * S.h(to))
        fist = (aim[0] + k * long * .85, aim[1] - .1, aim[2] + .02)
    aimed = None
    if tool == "hammer" and to not in S.cast and (flat or size(to)[2] < .5):                       # its face hits: from the front on a wide thing, from above on a small one
        big = S.objects["hammer"]["size"]
        face = (0, 1, 0) if flat else (0, 0, -1)
        along = (aim[0] - stand[0], aim[1] - stand[1])
        far = max(.01, math.hypot(*along))
        up = (-k * .5, 0, .87) if flat and aim[2] > 1.15 else (-k * .93, 0, -.36) if flat else (along[0] / far, along[1] / far, .12)
        spot = aim if flat else (aim[0], aim[1], min(aim[2] + (0 if to in WALLED else size(to)[2] * S.objects[to]["size"] * .38 if to in S.objects else 0), 1.5))
        fist = tuple(round(p - f * .135 * big - u * .27 * big, 3) for p, f, u in zip(spot, face, up))
        long, aim = .3 * big, spot
        aimed = {"face": list(face), "up": [round(v, 3) for v in up]}
        if flat and (aim[2] <= 1.15 or to == "wall"):                                 # beside where it lands, so it's seen
            stand = (aim[0] + k * .74, aim[1] - .36)
            turn = _yaw(stand, aim, 112)
        elif not flat:
            stand = (aim[0] + k * .6, aim[1] + .06)
            turn = _yaw(stand, aim, 112)
    if to in S.objects and .5 < S.objects[to]["at"][2] < 1.1 and S.objects[to]["at"][1] == 1.16:
        stand = (aim[0] + k * .36, .66)
        turn = _yaw(stand, aim, 150)
    breaks = a["do"] == "smash" or "break" in a["ends"]
    plan = fit([("go", .45, .12, True), ("wind", .4, .26, False), ("strike", .12, .1, False), ("after", .75, .4, False)], end - t, _word(S, a, t, end - .4))
    _path(S, who, stand, turn, t, t + plan["wind"][0] + .06, .7)
    at, way = t + plan["strike"][1], -k
    S.hand(who, "R", (t + plan["wind"][0], _b(*_grip(S, who, tool, "R")[2].get("R", HOLD_AT["R"])) if tool else None), (t + plan["wind"][1], _b(-.3, .16, 1.72)), (at, dict(_w(*fist), swing=1)), (at + .3, _w(*fist)), (max(at + .4, min(S.n, at + .75)), _b(-.34, -.34, .9) if tool else None))
    S.hand(who, "L", (t + plan["wind"][0], None), (t + plan["wind"][1], _b(.32, -.4, 1.25)), (at, _b(.36, .05, .9)), (at + .5, None))
    if aimed:
        S.event("hammer", max(.01, at - .1), "aim", at=round(at, 3), until=round(at + .3, 3), back=round(at + .6, 3), **aimed)
    low = .26 + (max(0, .95 - fist[2]) * 1.1 if aimed and not flat else 0)       # further down for what stands on a table
    S.beats(who)["lean"] = [[t + plan["wind"][0], 0], [t + plan["wind"][1], -.22], [at, low], [at + .3, low - .02], [max(at + .4, min(S.n, at + .75)), .05]]
    if to in S.cast:
        _react(S, to, a["ends"] or ("falls" if tool else "stumbles"), at, way)
        S.stars.append({"t": round(at, 3), "who": to})
        S.cast[to]["turn"] = k * 45 if "beats" not in S.cast[to] else S.cast[to]["turn"]
        S.touch(at, who, "R", to, on=to, tool=long)
    else:
        if to in S.objects:
            if breaks:
                S.event(to, at, "break", way=way)
            S.event(to, at, "hit", way=way)
            if breaks and size(to)[2] > .5 and to not in WALLED or "tip" in a["ends"]:
                S.event(to, at, "tip", way=way)
        S.touch(at, who, "R", to, at=aim, tool=long)
    if to == "wall" and breaks:                                      # what is left of it is what the words are about
        o = _add(S, _entry({}, "hole", place, spot="wall", size=HOLE), {}, place)
        o["at"], o["rot"] = [round(mark[0] - k * .42, 3), round(WALL_Y - .056, 3), 1.35], [0, 0, 0]
        S.event("hole", at, "appear", way=way)
        S.see += [(mark[0] - k * 1.1, WALL_Y, 1.95), (mark[0] - k * .42, WALL_Y, .9)]
    if to not in S.cast:
        S.keys.append(((mark[0], mark[1], max(.03, mark[2] - (size(to)[2] * S.objects[to]["size"] * .4 if to in S.objects else 0))), at + .1))
    S.look(who, (t, list(mark)), (at + .35, list(mark)), (min(S.n, at + .7), "camera"))
    S.shake = S.shake or breaks
    wide = min(.62, half)
    S.see += [(mark[0] - k * -wide, mark[1], mark[2] + .2), (mark[0] + k * -wide, mark[1], max(.15, mark[2] - .5)), (*stand, 1.8)] + ([(mark[0], mark[1], .05)] if breaks and to not in WALLED else [])


def kick(S, a, t, end, place):
    who, to = a["who"], a["to"]
    under = to in S.cast and (S.cast[to].get("beats") or {}).get("seat", {}).get("kind") == "stuck"
    if under:                                                       # they lie under something: the foot goes to the head, which sticks out in front
        x, y = S.at(to)[0], S.at(to)[1] - .5
        half = .12
    elif to in S.cast:
        x, y = S.at(to)
        half = .2
    else:
        (x, y, _), half = _surface(S, to, .5, place)
        half = min(half, .5)
        front = to in WALLED or size(to)[0] > 1.3
        y, half = (y - .42, 0) if front else (y + size(to)[1] / 2 - .1, half)
    k = _side(S, who, x)
    stand = (x + k * (half + (.44 if to not in S.cast and to not in WALLED and size(to)[2] < .6 else .56)), y)      # against something low the foot comes down short: it stopped before the coffee table (cartoon 70, shot 2)
    turn = _yaw(stand, (x, y), 90) if y == stand[1] and half else -k * 118
    plan = fit([("go", .45, .1, True), ("kick", .36, .36, False), ("after", .6, .35, False)], end - t, _word(S, a, t, end - .4))
    begin = t + plan["kick"][0]
    _path(S, who, stand, turn, t, begin + .02, .7)
    c, at = S.cast[who], begin + .36
    c["next"] = ["kick", round(max(.05, begin), 3)]
    c["free_legs"] = True
    if to in S.cast:
        _react(S, to, a["ends"] or "stumbles", at, -k)
        S.touch(at, who, "foot", to, **({"at": (x + k * half, y, .6), "tool": .08} if under else {"on": to, "tool": .05}))
    else:
        if to in S.objects:
            S.event(to, at, "hit", way=-k)
            if "break" in a["ends"]:
                S.event(to, at, "break", way=-k)
            if "tip" in a["ends"]:
                S.event(to, at, "tip", way=-k)
            if to == "door" and "open" in a["ends"]:
                S.event(to, at, "open", was=S.wall["open"], deg=75, secs=.16)
        S.touch(at, who, "foot", to, at=(x + k * half, y if half else y + .4, .5))
    S.look(who, (t, [x, y, .7]), (min(S.n, at + .4), "camera"))
    S.see += [(x - k * half, y, .3), (*stand, 1.6), (stand[0] + k * .35, stand[1], .0)]


def push(S, a, t, end, place):
    from builder import acted
    if acted.handles_big(S, a, t, end):
        return
    from builder.stage import ARMFUL
    if acted.thrown_out(S, a, t, end) or moves.through_the_air(S, a, t, end):
        return
    who, to = a["who"], a["to"]
    far = .45
    if to in S.cast:
        x, y = S.at(to)
        half, z, d = .2, 1.08 * S.h(to), 0
    else:
        (x, y, z), half = _surface(S, to, None, place)
        d = size(to)[1] / 2
        y, z = y + d if to not in WALLED else y - .5, min(z, 1.0)
    k = _side(S, who, x)
    way = -k
    plan = fit([("go", .45, .1, True), ("load", .3, .2, False), ("push", .16, .14, False), ("after", .65, .35, False)], end - t, _word(S, a, t, end - .4))
    load, at = t + plan["load"][1], t + plan["push"][1]
    stand = (x + k * (half + .62), y)
    turn = _yaw(stand, (x, y), 88)
    _path(S, who, stand, turn, t, t + plan["load"][0] + .04, .7)
    slow = to not in S.cast and to not in WALLED and "tip" not in a["ends"] and (size(to)[2] > 1.2 or size(to)[0] * size(to)[2] > .9 and to in S.objects and bool(acted.SHOVES_OVER.search(acted.told(S.shot))))          # a couch that goes "onto the lawn" goes there: he bent down at it, and it never moved (story 84); a fridge doesn't fly off: they lean into it to the end of the shot
    stop = max(at + .35, min(end, at + 1.6)) if slow else min(S.n, at + .35)
    far = min(.85, .5 * (stop - at)) + .16 if slow else far
    if slow and to in S.objects and (acted.SHOVES_IN.search(acted.told(S.shot)) or size(to)[2] <= 1.2):      # in from outside the picture, and not half a step
        far = min(1.45 if to != "bed" else .75, .95 * (stop - at)) + .16      # a bed that goes as far has left the picture
        x = x + k * far * .6
        S.objects[to]["at"][0] = round(x, 3)
        stand = (x + k * (half + .62), y)
        S.cast[who]["at"] = [round(stand[0], 3), round(y, 3)]
        S.beats(who).pop("root", None)
        _path(S, who, stand, turn, t, t + plan["load"][0] + .04, .1)
    S.go(who, [[load, *stand, turn], [at, stand[0] + way * .16, y, turn], [stop, stand[0] + way * (.22 if to in S.cast else far), y, turn]])
    full = to in WALLED and any(v in ARMFUL for v in ({**(S.cast[who].get("holds") or {}), S.has.get(who): 1}) if v)      # both arms are around the box: it's the shoulder, twice. The hands let go of it and it hung in the air beside him (scoreboard 7, cartoon 37, shot 2)
    if full:
        for s, k2 in (("R", -1), ("L", 1)):
            S.hand(who, s, (0, _b(k2 * .21, -.4, .95)), (S.n, _b(k2 * .21, -.4, .95)))
        side, off, on, rows, u = -k * 62, WALL_Y - .78, WALL_Y - .34, [], load      # his side to the door and his face to us, and he throws himself against it: he only walked up to it with the box (scoreboard 11, cartoon 37, shot 2)
        S.beats(who).pop("root", None)
        _path(S, who, (x, off), side, t, t + plan["load"][0] + .04, .7)
        while u < max(at + .1, S.n - .25):
            rows += [[round(u, 3), x, off, side], [round(u + .16, 3), x, on, side], [round(u + .3, 3), x, on, side]]
            S.event(to, round(u + .16, 3), "hit", way=1)
            u += .62
        S.go(who, rows)
        S.beats(who)["lean"] = [[0, 0], [round(load, 3), .12], [S.n, .12]]
        S.aslant = len(S.cast) == 1
    on_end = .8 if to != "bed" else 1.08                            # against the headboard, not through it (cartoon 92, shot 10)
    for s, q in (("R", -.13), ("L", .13)) if not full else ():      # both hands flat against them
        p = (x + k * half * on_end, y + (q if way > 0 else -q), z)
        if slow:
            S.hand(who, s, (t + plan["load"][0], None), (load, _b(q * 1.3, -.2, 1.12)), (at, dict(_w(*p), swing=1)), (stop, _w(p[0] + way * (far - .16), p[1], p[2])))
            continue
        S.hand(who, s, (t + plan["load"][0], None), (load, _b(q * 1.3, -.2, 1.12)), (at, dict(_w(*p), swing=1)), (at + .18, _w(p[0] + way * .2, p[1], p[2])), (min(S.n, at + .7), None))
    S.beats(who)["lean"] = [[t + plan["load"][0], 0], [load, -.12], [at + .05, .3], [stop, .34] if slow else [min(S.n, at + .6), .05]]
    if to in S.cast:
        S.cast[to]["turn"] = k * 62 if "beats" not in S.cast[to] else S.cast[to]["turn"]
        _react(S, to, a["ends"] or "stumbles", at, way)
        S.touch(at, who, "both", to, on=to)
    elif to in S.objects and to not in WALLED and "tip" in a["ends"]:      # over it goes, and they stop there
        S.event(to, round(at + .02, 3), "tip", way=way)
        S.touch(at, who, "both", to, at=(x + k * half * on_end, y, z))
        S.see += [(x + way * (half + size(to)[2] * S.objects[to]["size"] * .8), y, .3)]
        S.shake = True
    elif to in S.objects and to not in WALLED:
        S.event(to, at, "with", by=who)
        S.touch(at, who, "both", to, at=(x + k * half * on_end, y, z))
    elif not full:
        S.touch(at, who, "both", to, at=(x + k * half * on_end, y, z))
    S.look(who, (t, [x, y, 1.3]))
    S.see += [(x + way * .55, y, 1.5), (*stand, 1.6), (x, y, .3)]


def by_the_feet(S, a, t, end):
    """They lie on the floor, on their back, the feet to whoever pulls."""
    who, to = a["who"], a["to"]
    c, tall = S.cast[to], .8 * S.h(to)
    x, y = -1.2, min(-.1, S.at(to)[1])
    far = min(1.2 if len(S.cast) < 3 else .75, .8 * (end - t))      # three in one picture are small enough already (scoreboard 13, cartoon 33, shot 29); far enough to see that it's him who moves (cartoon 59, shot 12)
    for w in (who, to):                                             # both hands are needed: the parcel hung between his feet
        kind = S.has.pop(w, None)
        if kind in S.objects:
            S.objects[kind].update(events=[], at=[-1.35, .9, S.objects[kind]["at"][2]])
            S.beats(w).pop("R", None), S.beats(w).pop("L", None)
    c.pop("beats", None), c.pop("next", None)
    c.update(at=[x, y], does="fall", down=True, turn=0, then=["scream", round(t + .3, 2)])
    feet = x + tall + .02
    stand = (feet + .5, y + .02)
    plan = fit([("go", .15, .05, True), ("grab", .25, .15, False), ("drag", 1.6, .8, False)], end - t)
    at, stop = t + plan["grab"][1], t + plan["drag"][1]
    _path(S, who, stand, -82, t, t + plan["grab"][0] + .04, .35)
    S.go(who, [[at + .05, *stand, -82], [stop, stand[0] + far, stand[1], -82]])
    c["shift"] = [[round(at + .08, 3), 0, 0], [round(stop, 3), far, 0]]
    for s, q in (("R", .1), ("L", -.1)):
        S.hand(who, s, (t + plan["grab"][0], None), (at, _w(feet - .04, y + q, .36)), (at + .08, _w(feet - .04, y + q, .36)), (stop, _w(feet - .04 + far, y + q, .36)), (S.n, _w(feet - .04 + far, y + q, .36)))
    S.beats(who)["lean"] = [[at, 0], [at + .25, -.12], [stop, -.12]]
    S.contacts.append({"t": round(at, 3), "who": who, "with": "both", "what": to, "at": [round(feet - .04, 3), y, .36], "tool": .1})
    second = next((w for w, q in S.cast.items() if w not in (who, to) and w != "gus" and not {"seat", "ride"} & set(q.get("beats") or {}) and ("beats" not in q or "pull" in (q["does"], q.get("was"))) and w not in S.rides), None)
    told = f"{S.shot.get('say') or ''} {S.shot.get('touch') or ''} {S.shot.get('deed') or ''}"
    if second and (re.search(r"\bthey\b|\bboth ankles\b", told, re.I) or re.search(rf"\b{second}\b[^.]{{0,40}}\bankles?\b", S.shot.get("touch") or "", re.I)):      # "they drag you": one at each ankle, the wide one behind (scoreboard 3, cartoon 33, shot 28)
        wide = lambda w: moves.WIDE.get(w, 0) + S.h(w)              # noqa: E731
        front, back = sorted((who, second), key=wide)
        for w, dy, dx, face in ((front, -.1, .37, -82), (back, .44, -1.08, 14)):      # one at the feet and one behind the legs, face to us: side by side the one covered the other, and both hid his ankles (scoreboard 15, shot 29); near enough to have the ankle in their hands: half a metre further back she held on to his back (scoreboard 12, cartoon 33, shot 29)
            b = (stand[0] + dx, y + dy)
            S.beats(w).pop("root", None)
            S.cast[w].update(does="stand", next=None) if S.cast[w]["does"] == "pull" else None
            _path(S, w, b, face, t, t + plan["grab"][0] + .04, .35)
            S.go(w, [[at + .05, *b, face], [stop, b[0] + far, b[1], face]])
            foot, reach = (y - .1, feet - .04) if dy < 0 else (y + .1, feet - .3)
            for s, q in (("R", .04), ("L", -.04)):
                S.beats(w).pop(s, None)
                hold = (foot + q, .36) if dy < 0 else (foot, .36)
                side = 0 if dy < 0 else -q * 2
                S.hand(w, s, (t + plan["grab"][0], None), (at, _w(reach + side, *hold)), (stop, _w(reach + side + far, *hold)), (S.n, _w(reach + side + far, *hold)))
            S.beats(w)["lean"] = [[at - .12, 0], [at, .36 if dy < 0 else .3], [stop, .3 if dy < 0 else .24]]      # bent down to it: upright her hands hung in the air beside her hip
            S.look(w, (t, [feet, y, .4]), *([(stop - .2, "camera")] if dy > 0 else []))
            S.see.append((b[0] + far, b[1], 1.75 * S.h(w)))
    for o, q in S.cast.items():                                     # nobody stands in front of it, or on them
        if o not in (who, to) and "beats" not in q and q["at"][1] < y + .75:
            q["at"] = [round(max(-1.3, min(.3, q["at"][0])), 3), round(y + .85, 3)]
    S.look(who, (t, [feet, y, .4]))
    S.see += [(x - .1, y, .1), (stand[0] + far, y, 1.75 * S.h(who)), (feet, y, 0)]


DRAGGED_IN = re.compile(r"\b(?:drag|pull|haul|lug|tow|heav)\w* [^.]{0,40}?\b(?:in|into|inside)\b(?! (?:his|her|your|both) (?:hands?|arms?))", re.I)


def drag(S, a, t, end, place):
    from builder import acted
    if acted.handles_big(S, a, t, end):
        return
    who, to = a["who"], a["to"]
    if to in S.cast and re.search(r"ankle|feet|foot|leg|fall|floor|lie", a["ends"] + " " + (" ".join(re.findall(r"\bby (?:the|your|his|her) \w+", S.shot.get("say") or "")))):
        return by_the_feet(S, a, t, end)
    from builder import acted
    if acted.by_the_collar(S, a, t, end):
        return
    person = to in S.cast
    if person:                                                      # by the arm, at arm's length: with both hands on the chest it was a hug (tryout sheet, 2026-12-30)
        x, y = S.at(to)
        half, z = .42 + moves.WIDE.get(to, 0) * S.cast[to].get("scale", 1), .98 * S.h(to)
    else:
        if to in S.objects and not S.objects[to]["events"] and not S.wall and DRAGGED_IN.search(f"{S.shot.get('deed') or ''}. {S.shot.get('say') or ''}"):
            S.objects[to]["at"][0] = -1.75                          # in from the side and to the middle: she pulled her suitcase out of the picture as she moved in (scoreboard 11, cartoon 38, shot 29)
        (x, y, z), half = _surface(S, to, None, place)
        y, z = y + size(to)[1] / 2, min(z, .9)
    k = _side(S, who, x) if person or x != -1.75 else 1
    stand = (x + k * (half + .52), y)
    turn = _yaw(stand, (x, y), 80)
    plan = fit([("go", .4, .1, True), ("grab", .35, .22, False), ("drag", 1.2, .55, False)], end - t)
    _path(S, who, stand, turn, t, t + plan["grab"][0] + .04, .6)
    at, stop = t + plan["grab"][1], t + plan["drag"][1]
    far = min(1.0 if person else .75, .8 * (stop - at))
    S.go(who, [[at + .05, *stand, turn], [stop, stand[0] + k * far, y, turn]])
    for s, q in (("R", -.07), ("L", .07)):
        goal = {"p": to, "at": [k * half * .9, (q if k < 0 else -q) - .12, z]} if person else _w(x + k * half, y + (q if k < 0 else -q), z)
        S.hand(who, s, (t + plan["grab"][0], None), (at, goal), (stop, goal if person else _w(x + k * half + k * far, y + (q if k < 0 else -q), z)))
    if person and not S.beats(to).get("R"):                         # the arm they're pulled by
        S.hand(to, "R", (t + plan["grab"][0], None), (at, _w(x + k * half * .9, y - .12, z)), (stop, _w(x + k * half * .9 + k * far, y - .12, z)), (S.n, _w(x + k * half * .9 + k * far, y - .12, z)))
    S.beats(who)["lean"] = [[at, 0], [at + .25, -.3], [stop, -.26]]
    if to in S.cast:
        c = S.cast[to]
        c["turn"], c["then"] = k * 50, ["scared", round(at, 2)]
        c["shift"] = [[round(at + .08, 3), 0, 0], [round(stop, 3), k * far, 0]]
        c["next"] = ["stumble", round(at, 2)]
        S.touch(at, who, "both", to, on=to)
    elif to in S.objects:
        S.event(to, at + .05, "with", by=who)
        S.touch(at, who, "both", to, at=(x + k * half, y, z))
    S.look(who, (t, [x, y, 1.2]))
    S.see += [(x - k * half, y, 1.5), (stand[0] + k * far, y, 1.6), (x, y, .3)]


def give(S, a, t, end, place):
    who, kind, to = a["who"], a["what"], a["to"]
    x, y = S.at(to)
    hand, t = _ready(S, who, kind, t, end, place, x)
    k = _side(S, who, x)
    plan = fit([("go", .5, .1, True), ("offer", .4, .25, False), ("take", .4, .25, False), ("keep", .55, .3, False)], end - t, None)
    stand = (x + k * .98, y)
    S.beats(who)
    low = S.cast[who]["does"] == "kneel"
    if low:                                                         # who is on their knees hands it up from there
        S.cast[who]["at"] = [round(v, 3) for v in stand]
        S.go(who, [[0, *stand, _yaw(stand, (x, y), 62)]])
    else:
        _path(S, who, stand, _yaw(stand, (x, y), 62), t, t + plan["offer"][0] + .05, .6)
    S.beats(to)
    S.go(to, [[0, x, y, k * 62]])
    mid, wide = (x + k * .49, y - .14, .98 if low else 1.06), size(kind)[0]
    at = t + plan["take"][1]
    own = {"both": ("R", "L")}.get(hand, (hand,))
    h2, how, rest = _grip(S, to, kind, "R")
    if h2 == "R" and S.has.get(to) not in (None, kind) and S.has[to] in S.objects and _grip(S, to, S.has[to], "R")[0] == "R":
        from builder import having
        having.under(S, to, "L")                                    # her bucket goes to the other hand: it hung on the money she took (cartoon 67, shot 17)
    for i, s in enumerate(own):
        q = (mid[0] + k * .05, mid[1] + (0 if len(own) == 1 else (.12 if i else -.12)), mid[2])
        S.hand(who, s, (t + plan["offer"][0], _b(*(_grip(S, who, kind, "R")[2].get(s) or HOLD_AT[s]))), (t + plan["offer"][1], _w(*q)), (at + .05, _w(*q)), (min(S.n, at + .4), None))
    for i, s in enumerate(("R", "L") if h2 == "both" else (h2,)):
        q = (mid[0] - k * .05, mid[1] + (0 if h2 != "both" else (-.12 if i else .12)), mid[2])
        S.hand(to, s, (t + plan["take"][0], None), (at - .03, _w(*q)), (at + .06, _w(*q)), (t + plan["keep"][1], _b(*rest[s])))
    S.event(kind, at + .02, "held", by=to, hand=h2, **perform.readable(kind, h2, how))
    S.touch(at, who, "R" if hand == "both" else hand, kind, at=(mid[0] + k * .05, mid[1], mid[2])), S.touch(at, to, "R" if h2 == "both" else h2, kind, at=(mid[0] - k * .05, mid[1], mid[2]))
    S.look(who, (t, [*mid]), (at + .1, [x, y, 1.45])), S.look(to, (0, [*stand, 1.4]), (t + plan["offer"][1], [*mid]), (end, [*mid] if end - at < .5 else "camera"))
    S.see += [(x - k * .15, y, 1.6), (*stand, 1.6), (mid[0], y, .75)]
    S.has.pop(who, None)
    S.has[to] = kind


COMES_OUT = re.compile(r"\b(?:runs?|ran|rush\w*|comes?|came|walks?|steps?|storms?|pours?|streams?|bursts?|dash\w*|charges?|stumbles?|hurr\w+|spills?|marches|flies|flee\w*) (?:right |straight |all )?(?:out\b(?! of (?:the|his|her|your) (?:box|bed|bath\w*|tub|car|truck))|outside\b)", re.I)


def _comes_to_the_door(S, a, t, end):
    """Somebody who is at home opens to who is outside: the door swings in and there they are. Who comes out comes all the way: "she runs out to look" ended in the doorway in every scoring, and
    forty guests stayed inside behind the boss (cartoon 37, shots 9 and 26)."""
    who, x = a["who"], S.wall["x"]
    out = COMES_OUT.search(f"{S.shot.get('say') or ''}. {S.shot.get('deed') or ''}") and S.n - t > 1.4
    at = t + (.12 if a.get("at_home") else .25 if out else max(.25, min(end - t - .7, (end - t) * .4)))
    way = [[0, x + .12, WALL_Y + .75, 0], [round(at + .1, 3), x + .12, WALL_Y + .6, 0], [round(min(S.n - .02, at + (.45 if out else .6)), 3), x + .1, WALL_Y - .12, 0]]
    if out:
        there = min(S.n - .1, at + 1.25)
        way += [[round(there, 3), x + .3, -.55, 0]]
        S.see += [(x + .3, -.55, 1.75 * S.h(who)), (x + .3, -.55, .05), (x + .75, -.4, 1.0)]
        S.shot = dict(S.shot, came_out=round(at + .5, 3))
    S.go(who, way)
    then = (S.cast[who].get("was_next") or [None])[0] or S.cast[who].get("was")
    if not out and then in ("yawn", "shrug", "shake head", "nod", "laugh", "gasp", "scream", "cry", "facepalm", "refuse", "cheer", "wave") and way[-1][0] < S.n - .5:
        S.cast[who]["next"] = [then, round(way[-1][0], 3)]          # and does there what the words say: the mailman who yawns only stood in his door (scoreboard 10, cartoon 37, shot 14)
    S.event("door", at, "open", was=0, deg=82, secs=.3)
    S.look(who, (0, "camera"))
    S.contacts.append({"t": round(min(S.n - .05, at + .6), 3), "who": who, "with": "seat", "what": "door", "at": None, "own": True})
    for i, c in enumerate(c for w, c in S.cast.items() if w != who and not {"root", "seat", "ride"} & set(c.get("beats") or {})):      # whoever is outside stands beside it, not in front of it
        c["at"], c["turn"] = [round(x + (-1.05 if i % 2 == 0 else 1.05), 3), -.35], 55 if i % 2 == 0 else -55
        S.see += [(c["at"][0] - .32, c["at"][1], 1.6), (c["at"][0] + .32, c["at"][1], 1.6)]
    S.see += [(x - .4, WALL_Y, 2.0), (x + .5, WALL_Y, .5)]


WINTRY = re.compile(r"\bsnow\w*|\bblizzard\b|\bice-?cold\b|\b(?:january|february|december|winter|freez\w*|frost\w*|icy)\b", re.I)


def door(S, a, t, end, place):
    from builder import acted, holdopen
    who, to, do = a["who"], a["to"], a["do"]
    if a.get("holds"):
        return holdopen.draw(S, a, t, end)
    if to == "door" and (acted.shuts_behind(S, a, t, end) or acted.shut_out(S, a, t, end)):
        return
    x, k = S.wall["x"], 1                                           # from the side of the handle, so the door can be seen
    if do == "open" and to == "door" and place == "street" and who != "gus" and (len(S.cast) > 1 and not S.wall["open"] or a.get("at_home")) and "beats" not in S.cast[who]:
        return _comes_to_the_door(S, a, t, end)
    if "beats" not in S.cast[who]:
        S.cast[who]["at"][0] = round(max(S.cast[who]["at"][0], x + .9), 3)
    was = S.wall["open"]
    if do == "open":
        was = 0
    elif not was:
        was = 72
        S.wall["open"] = 72                                         # it has to be open to be closed
    deg = 72 if do == "open" else 0
    wide, y = size(to)[0], WALL_Y - .09
    z = 1.0 if to == "door" else 1.12                              # low on the window: at 1.35 the hand was in front of her own mouth
    point = lambda d: (x - wide / 2 + math.cos(math.radians(d)) * (wide - .1), y + .05 + math.sin(math.radians(d)) * (wide - .1) - .05, z)      # noqa: E731  (the hinge is on the left)
    plan = fit([("go", .5, .1, True), ("reach", .4, .26, False), ("swing", .5 if do != "slam" else .2, .3 if do != "slam" else .16, False), ("after", .5, .25, False)], end - t, _word(S, a, t, end - .25))
    near = "L" if "L" not in (S.cast[who].get("holds") or {}).values() and "L" not in S.beats(who) else "R"
    s = near if to == "door" else "R"                               # the arm on our side: the other one was behind the body, and the door shut by itself (scoreboard 13, cartoon 37, shot 26)
    stand, turn = ((x + .62, y - .36), -122) if s == "R" else ((x + 1.0, y - .22), -92)
    _path(S, who, stand, turn, t, t + plan["reach"][0] + .06, .8)
    a0, a1 = t + plan["reach"][1], t + plan["swing"][1]
    # the hand goes with the handle as far as an arm reaches
    far = [d for d in range(0, 73, 6) if math.dist(point(d)[:2], stand) < .72]
    def hold(d):
        px, py, pz = point(min(d, max(far or [0])))
        return _w(px + .05, py - .13, 1.14) if s == "L" else _w(px, py, pz)      # on our face of it: the hand was inside the wood
    S.hand(who, s, (t + plan["reach"][0], None), (a0, hold(was)), (a0 + .05, hold(was)), ((a0 + a1) / 2, hold((was + deg) / 2)), (a1, hold(deg)), *([(S.n, hold(deg))] if to == "window" and do == "open" or do == "close" else [(min(S.n, a1 + .3), None)]))
    if to == "window":                                              # both hands, and they stay on it: it opened by itself and her arms hung down (scoreboard 12, cartoon 33, shot 12)
        sill = _w(x + wide / 2 - .06, WALL_Y - .12, 1.04)
        S.hand(who, "L", (t + plan["reach"][0], None), (a0, sill), (S.n, sill))
    S.event(to, a0 + .05, "open", was=was, deg=deg, secs=round(a1 - a0 - .05, 3), slam=do == "slam")
    S.touch(a0, who, s, to, at=hold(was)["w"])
    if do == "open" and to == "window" and WINTRY.search(" ".join(str(S.shot.get(k) or "") for k in ("say", "deed", "shows"))):      # the cold comes in with it (scoreboard 4, cartoon 33, shot 11)
        at = [round(x, 3), round(WALL_Y - .12, 3), 1.7]
        S.wet = getattr(S, "wet", []) + [{"kind": "splash", "at": at, "to": [round(x + u, 3), round(WALL_Y - 1.1 - .25 * (i % 2), 3), .6 + .25 * (i % 3)], "start": round(a1 - .15 + .28 * i, 3), "last": .5, "n": 16, "color": "#ffffff"} for i, u in enumerate((-.5, .1, -.9, -.3, -.6, 0, -.8, -.2)) if a1 + .28 * i < S.n]
    if do == "slam":
        S.shake = True
        S.go(who, [[a1 + .1, *stand, turn], [min(S.n, a1 + .5), stand[0], stand[1] - .1, -k * 25]])
    S.look(who, (t, [*point(was)]), (a1, [*point(deg)]), (min(S.n, a1 + .35), "camera"))
    S.see += [(x - wide / 2, WALL_Y, 1.9), (x + wide / 2, WALL_Y, .5), (*stand, 1.6)]


IN_BED = .92                                                       # how high the blanket is over somebody who lies under it


def _abed(S):
    """Who lies in the bed of this shot."""
    return [w for w, c in S.cast.items() if c.get("bed")]


def lie_in_bed(S, a, t, end, place):
    """Flat under the blanket, the head on the pillow and the face to us. In cartoon 29 "lays you down in the bed" was Gus sitting on its edge, nine shots long. A second one lies behind the first, a bit higher, so both faces are seen."""
    who, c, base = a["who"], S.cast[a["who"]], S.objects["bed"]["at"]
    n = len([w for w in _abed(S) if w != who])
    say = (S.shot.get("say") or "").lower()
    for k in ("beats", "next", "shift", "reel", "z", "lift", "late", "down", "on", "holds", "stays"):
        c.pop(k, None)
    c.update(does="sleep", at=[round(base[0] - .06 * n, 3), round(base[1] + .3 * n, 3)], turn=0, bed=round(.42 + .36 * n, 2) if n else True)
    if not re.search(r"\b(?:asleep|sleep\w*|snor\w*|naps?|napping|dream\w*)\b", say) or re.search(r"\bbed\b.* for naps\b", say):
        c["awake"] = True
    if re.search(r"\b(?:closed eyes|eyes (?:\w+ )?closed|eyes shut|shut eyes)\b", f"{S.shot.get('shows') or ''} {S.shot.get('deed') or ''}", re.I):
        c.pop("awake", None)
    relations._rel(S, S.n * .6, who, "bed", "on", .5)
    x, y, z = base
    S.keys.append(((x - .8, y - .1, z + .68), S.n * .5))            # the face, never under the caption
    S.see += [(x - 1.1, y, z + .1), (x + 1.1, y, z + .1), (x - .8, y, z + 1.0), (x - .8, y - .2, z + .6)]
    if any(q["kind"] == "clock" for q in S.shot["things"]):          # beside the headboard (stage.build)
        S.see += [(x - 1.55, y, z + .55), (x - 1.55, y, z + 1.15)]
    for w, o in S.cast.items():                                     # whoever is there too stands behind the bed, where they hide nobody
        if w != who and not o.get("bed") and "beats" not in o and w not in S.rides and w not in S.floor:
            k = len([q for q in S.cast.values() if q.get("by_bed")])
            o["at"], o["by_bed"] = [round(x + (.45, -.35, .95)[min(k, 2)], 3), round(y + .82, 3)], True
            o["turn"] = -24 if o["at"][0] > x else 24
            S.see.append((o["at"][0], o["at"][1], 1.7 * S.h(w)))


def _seated_too(a, pose):
    """Whether somebody who sits does it without getting up: a hand on their own body."""
    from builder import bodies
    return pose["do"] in ("sit", "lie") and (a["do"] == "press" and bool(a.get("with")) or a["do"] == "pour" and a["to"] == a["who"] or a["to"] in (a["who"], None) and a["do"] in bodies.IN_PLACE or bool(a["to"]) and a["to"] == pose.get("to") and a["do"] in ("pat", "tap", "touch", "feel", "rub"))      # or pats the seat beside them (cartoon 70, shot 39)


SEATED = ("cry", "wave", "victory", "panic", "scream", "point", "shrug", "gasp", "laugh", "facepalm", "think", "nod", "shake head", "raise", "cheer", "type", "look around", "shiver", "wipe sweat", "fan")      # gestures that go on in a chair


def _pulls_lying(S, acts):
    """Shakes or pulls somebody who lies stretched out: from beside their head, both hands on their arm, and pulling back with the whole body. They had their hands in the air above his legs (scoreboard 4, cartoon 38, shot 6)."""
    for a in acts:
        who, to = a.get("who"), a.get("to")
        seat = ((S.cast.get(to) or {}).get("beats") or {}).get("seat") if to else None
        if a.get("kept") or a["do"] not in ("shake", "pull", "drag") or who not in S.cast or who == to or not (seat or {}).get("flat"):
            continue
        x, y, z = seat["at"]
        stand, arm = (x - 1.42 * S.h(to), y - .42), (x - .62 * S.h(to), y - .3, z + .3)
        b = S.beats(who)
        for k in ("R", "L", "lean", "seat"):
            b.pop(k, None)
        b["root"] = [[0, *stand, 72]]
        when = [round(S.n * u, 3) for u in (.12, .3, .45, .62, .78, 1)]
        b["lean"] = [[when[0], .5], [when[1], -.12], [when[2], .3], [when[3], -.16], [when[4], .25], [when[5], -.12]]
        for side, dy in (("R", -.05), ("L", .07)):
            S.hand(who, side, *[(t, _w(arm[0] - (.1 if i % 2 else 0), arm[1] + dy, arm[2])) for i, t in enumerate((0, *when))])
        S.look(who, (0, to))
        S.contacts = [q for q in S.contacts if q.get("who") != who]
        S.see += [(stand[0] - .3, stand[1], 1.7 * S.h(who)), (stand[0], stand[1], .1)]


def _abed_kind(kind):
    """A bed that isn't the built-in one: "ice bed", "hospital bed"."""
    return bool(kind) and kind != "bed" and re.search(r"\bbed$", str(kind)) is not None


def _told_to_lie(shot, who):
    """The picture has them lie on it, though the plan only knew "sit" (scoreboard 4, cartoon 33, shot 41)."""
    return re.search(rf"\b{who}\b[^.,]{{0,30}}\b(?:lies|lying|stretched out|flat on (?:his|her) back)\b|\b{who}'s back (?:flat )?on\b", ". ".join(str(shot.get(k) or "") for k in ("deed", "touch", "shows")), re.I) is not None


POINTS_AT = re.compile(r"\bpoints?\b", re.I)
SITS_DOWN = re.compile(r"\b(?:sits?|flops?|drops?|plops?|climbs?|gets?|jumps?) (?:\w+ )?(?:down|onto|into|in) ", re.I)
UPRIGHT = re.compile(r"\b(?:sits?|shoots?|bolts?|jolts?|jerks?|springs?) (?:\w+ )?(?:bolt )?(?:upright|up)\b|\bwakes?\b", re.I)
SINKS = re.compile(r"\b(?:sinks?|sank|slumps?|slumped|slouch\w*|slides?|slid) (?:\w+ ){0,2}(?:down|back|deep\w*|low\w*)\b", re.I)      # in the seat they sit in already


def sit(S, a, t, end, place):
    who, to, do = a["who"], a["to"], a["do"]
    if do == "lie" and to == "bed" and any(q["do"] in ("clutch", "offer") and q.get("who") == who and not q.get("kept") for q in S.shot.get("action") or []):
        do = "sit"                                                  # both arms round something: sat up in it, he stood through the mattress (cartoon 74, shots 15 and 29)
    from builder import acted
    on_top = do == "lie" and to == "bed" and to in S.objects and acted.on_top_of_bed(S, a)
    if do == "lie" and to == "bed" and to in S.objects and not on_top:
        return lie_in_bed(S, a, t, end, place)
    if to == "fridge" and a.get("ends") == "inside":
        return perform.in_fridge(S, a, t, end, place)
    if to in VEHICLES and do == "sit" and moves.in_car(S, a, t, end):      # in it, not on its roof
        return
    if on_top and not S.beats(who).get("root"):                     # the plan had him in the middle of it before he lay down
        x, y = S.objects["bed"]["at"][:2]
        S.cast[who]["at"] = [round(x + .3, 3), round(y - .5 * S.objects["bed"].get("size", 1) - .42, 3)]
    b = S.beats(who)
    wreck = S.objects.get("chair") if to in FLOOR and a.get("ends") == "in the wreck" else None
    if to == "chair" and to in S.objects and S.objects[to].get("broken"):      # nobody sits on that any more
        to, wreck = "floor", S.objects["chair"]
    if to in FLOOR:
        x, y = S.at(who) if not wreck or not wreck.get("broken") else (wreck["at"][0], wreck["at"][1] - .15)
        if wreck and wreck.get("broken"):                           # they're in it since it broke, and nobody else stands in the pieces (cartoon 81, shots 2 and 3)
            a = dict(a, kept=True)
            for o, q in S.cast.items():
                if o != who and not {"root", "seat", "ride"} & set(q.get("beats") or {}):
                    j = -1 if q["at"][0] <= x else 1
                    q["at"] = [round(x + j * 1.3, 3), round(y - .05, 3)]
                    S.see.append((*q["at"], 1.75 * S.h(o)))
        at, kind = (x, y, .03), "floor"
    else:
        base = S.objects[to]["at"] if to in S.objects else FURNITURE.get(place, {}).get(to, (0, 0, 0))
        dx, dy, z = (round(v * S.objects[to].get("size", 1), 3) if to in S.objects else v for v in relations.seat(to))      # a big armchair has a high, deep seat: he stood behind it (cartoon 46, shot 39)
        if to == "chair" and to in S.objects and S.objects[to].get("size", 1) > 1.1:      # on the front of a deep seat: the knees bent in the middle of it, and the feet hung under it by themselves (cartoon 71, shots 22 to 29)
            dy = round(-(.27 * S.objects[to]["size"] - .2 * S.h(who)), 3)
        if to in S.objects and base[2] + z > .95 and to not in relations.TOPS:      # a seat high up on a pole: the pole goes through the floor, the seat is where one sits down
            base[2] = round(.5 - z, 3)
        if to == "bed" and _abed(S):                                 # at the foot end, not on whoever lies there
            dx = .8
        at, kind = (base[0] + dx, base[1] + dy, base[2] + z), "tub" if to == "bathtub" else "sit"
    flat = on_top or do == "lie" and to == "couch" or _abed_kind(to) and (do == "lie" or _told_to_lie(S.shot, who))      # stretched out along it, the legs up on the seat
    if flat:
        at, kind = (at[0] - .32 * S.h(who), at[1] - .06, at[2]) if to == "couch" else (base[0] + .12, base[1] - .1, at[2]), "tub"
    turn = 0 if kind != "tub" else 80
    front = (at[0], at[1] - (.35 if kind != "tub" else .75))
    bed = flat and to != "couch" and to in S.objects and size(to)[0] * S.objects[to]["size"] > 1.6
    if bed:                                                         # whoever is with them stands before the foot of it, not in the mattress (scoreboard 11, cartoon 33, shot 41)
        w, d = size(to)[0] * S.objects[to]["size"], size(to)[1] * S.objects[to]["size"]
        for o, q in S.cast.items():
            if o != who and not {"root", "seat", "ride"} & set(q.get("beats") or {}) and abs(q["at"][0] - base[0]) < w / 2 + .2 and q["at"][1] > base[1] - d / 2 - .3:
                q["at"] = [round(base[0] + w * .36, 3), round(base[1] - d / 2 - .34, 3)]
                q["turn"] = -40
                S.see.append((*q["at"], 1.7 * S.h(o)))
    there = to == "bed" and kind == "sit" and to in S.objects and abs(S.at(who)[0] - base[0]) < 1.05 and abs(S.at(who)[1] - base[1]) < .5
    if to == "bed" and kind == "sit" and to in S.objects:            # nobody else stands in the mattress (cartoon 74, shots 16 and 17)
        for o, q in S.cast.items():
            if o != who and not {"root", "seat", "ride"} & set(q.get("beats") or {}) and not q.get("bed") and abs(q["at"][0] - base[0]) < 1.25 and abs(q["at"][1] - base[1]) < .85:
                far = base[0] + 1.4 < 1.75                          # past its foot end, where they hide nobody
                q["at"], q["turn"] = [round(base[0] + (1.4 if far else -1.15), 3), round(base[1] - (.35 if far else .95), 3)], -62 if far else 62
                S.see.append((*q["at"], 1.75 * S.h(o)))
    if there and not SITS_DOWN.search(str(S.shot.get("deed") or "")):      # the plan put them in the middle of it, and they stood there up to the knees in the blanket first (cartoon 74, shots 20 and 23)
        b["root"], when = [[0, *front, turn]], 0
        if UPRIGHT.search(str(S.shot.get("deed") or "")):
            go = round(max(.3, S.n * .28), 3)
            b["lean"] = [[0, -1.2], [go, -1.2], [round(go + .16, 3), .16], [round(go + .34, 3), 0]]
            S.see.append((at[0], at[1] + .5, at[2] + .4))
    elif a.get("kept") or end - t < .7 or bed and not LIES_DOWN.search(f"{S.shot.get('deed') or ''}. {S.shot.get('say') or ''}"):
        b["root"], when = [[0, *front, turn]], 0
    else:
        plan = fit([("go", .5, .1, True), ("down", .5, .45, False), ("rest", .4, .2, False)], end - t, _word(S, a, t, end - .1))
        _path(S, who, front, turn, t, t + plan["down"][0], .7)
        when = max(.05, t + plan["down"][0])
        S.see.append((*front, 1.72 * S.h(who)))                    # they stand there first
        S.contacts.append({"t": round(min(S.n - .05, when + .5), 3), "who": who, "with": "seat", "what": to, "at": None, "own": True})
    b["seat"] = {"at": [round(v, 3) for v in at], "kind": "tub" if kind == "tub" else "sit", "t": round(when, 3), **({"flat": True} if flat else {})}
    if to not in FLOOR and to not in WALLED:
        relations._rel(S, min(S.n - .05, when + .5), who, to, "on", .3)
    c = S.cast[who]
    if kind == "sit" and to not in FLOOR and not flat and S.shot.get("doer") == who and SINKS.search(S.shot.get("deed") or ""):      # tall first, then down into it: he only sat (cartoon 71, shot 25)
        go = max(when + .5, S.n * .35) if when else S.n * .3
        b["lean"] = [[0, 0], [round(go, 3), 0], [round(min(S.n, go + .9), 3), -.75]]
    if flat:
        S.see += [(at[0] + 1.25 * S.h(who), at[1], .4), (at[0] - .3, at[1], 1.4), (at[0] - .95 * S.h(who), at[1], .9)]
    elif kind == "tub":                                             # arms on the rim
        rim = .6 + (S.objects[to]["at"][2] if to in S.objects else 0)
        if a.get("kept") and to == "bathtub" and who in ((S.shot.get("must") or {}).get("people") or [who]):      # the others stand past the far end of the tub, not before who is in it
            for i, (w, o) in enumerate((w, o) for w, o in S.cast.items() if w != who and not {"root", "seat", "ride"} & set(o.get("beats") or {}) and base[0] - 1.1 < o["at"][0] < base[0] + 1.5):
                o["at"], o["turn"] = [round(base[0] + size(to)[0] / 2 + .2 + .8 * i, 3), round(base[1] - .4, 3)], -46
        from builder import openhand
        wide = a.get("kept") and S.shot.get("doer") == who and openhand.BOTH_ARMS.search(S.shot.get("deed") or "")      # sat there with an arm on the rim and only gaped (scoreboard 11, cartoon 33, shot 25)
        S.hand(who, "R", (when, None), (when + .5, _w(at[0] + .3, at[1] - .44, rim))) if when else S.hand(who, "R", (0, _w(at[0] + .3, at[1] - .44, rim)), (S.n * .3, _w(at[0] + .3, at[1] - .44, rim)), (S.n * .3 + .18, _w(at[0] + .62, at[1] - .55, 1.42)), (S.n, _w(at[0] + .66, at[1] - .55, 1.36))) if wide else S.hand(who, "R", (0, _w(at[0] + .3, at[1] - .44, rim)))
        if wide:
            S.hand(who, "L", (0, _w(at[0] + .3, at[1] + .3, rim)), (S.n * .3, _w(at[0] + .3, at[1] + .3, rim)), (S.n * .3 + .18, _w(at[0] - .6, at[1] - .1, 1.42)), (S.n, _w(at[0] - .64, at[1] - .1, 1.36)))
            c["then"] = ["scream", round(S.n * .3, 2)]
    if do == "lie" and c.get("was") in ("sleep", "stand", "sit") and "sleep" in (S.shot.get("say") or "").lower():
        b["asleep"] = True
    elif do == "sit" and c.get("was") == "sleep" and (a.get("kept") or not when):      # the chin on the chest, the eyes shut
        b["asleep"] = True
        b["lean"] = [[0, .2], [S.n, .24]]
    elif do == "sit" and to == "couch" and not when and UPRIGHT.search(str(S.shot.get("deed") or "")) and c.get("was") in ("gasp", "stand", "sit", "startle"):      # slumped first, then bolt upright (cartoon 77, shot 2)
        go = round(max(.3, S.n * .3), 3)
        b["lean"] = [[0, .5], [go, .5], [round(go + .14, 3), -.14], [round(go + .34, 3), 0]]
        c["does"], c["then"] = "stand", ["shocked", go]
    elif (c.get("was") in SEATED or c.get("was") in ("sit", "stand", "hold") and "phone" in (c.get("holds") or {})) and (a.get("kept") or not when):
        c["does"] = {"cheer": "arms up", "victory": "arms up", "gasp": "panic"}.get(c["was"], c["was"]) if c["was"] in SEATED else "type"      # who sits there with a phone looks at it (cartoon 55, shot 5)
        if (c.get("was_next") or [None])[0] in SEATED:
            c["next"] = c.pop("was_next")
        for s in "LR":
            b.pop(s, None)
    elif c.get("was") in ("sit", "stand") and (c.get("was_next") or [None])[0] in SEATED and not {"L", "R"} & set(b):      # sits there, and then shakes his head
        c["next"] = c.pop("was_next")
    S.look(who, (0, "camera"))
    S.see += [(at[0], at[1], at[2] + max(1.2, 1.2 * S.h(who)) + (.4 if c["does"] in ("arms up", "raise") else 0)), (at[0], at[1], max(.05, at[2] - .3))] + ([(at[0] - .5, at[1], .3), (at[0] + .75, at[1], .4)] if kind == "tub" else [(at[0] - .35, at[1], .5), (at[0] + .35, at[1], .5)])
    if on_top:
        acted.on_headboard(S, a, t, end)


LIES_DOWN = re.compile(r"\b(?:lies?|lays?|lying|sinks?|flops?|drops?|falls?|throws?|climbs?|crawls?|jumps?|gets?|collapses?|plops?|settles?) (?:\w+ ){0,3}(?:down|onto|into|in|on)\b", re.I)


def stoop(S, who, now):
    """Bent in half with a hand on the back, from the moment it cracks or all through the shot. The face stays up, so that it can be seen."""
    c = S.cast[who]
    b = c.get("beats") or {}
    if b.get("seat") or b.get("ride") or who in S.rides or c["does"] in ("sleep", "kneel", "sit", "fall", "carried", "crawl", "trip") or c.get("bed") or who in S.floor:
        return
    if any(a.get("who") == who and not a.get("kept") for a in S.shot.get("action") or []):      # the hands have something to do: as bent as they can be for that
        b.setdefault("lean", [[0, .6], [S.n, .6]])
        return
    was, scream = c["does"], "scream" in (c["does"], c.get("was"))
    goes = was in ("walk", "shuffle", "sneak", "run", "stumble", "stagger")
    b = S.beats(who)
    x, y = S.at(who)
    at = round(min(S.n * .5, 1.1), 3) if now else 0
    turn = 58 if S.turn(who) >= 0 else -58                           # from the front nobody can tell
    if not b.get("root"):
        step = .22 if goes else 0
        S.go(who, [[0, x - step * (1 if turn > 0 else -1), y, turn], *([[S.n, x + step * (1 if turn > 0 else -1), y, turn]] if goes else [])])
    near = next((a["who"] for a in S.shot.get("action") or [] if a.get("to") == who and a.get("who") in S.cast and a["who"] != who), None) or next((w for w in S.cast if w != who and abs(S.at(w)[0] - x) < .9), None)
    if near and not now:                                            # not so deep that the head is in front of whoever is with them
        for r in b.get("root") or []:
            r[1] = round(r[1] + (.16 if x >= S.at(near)[0] else -.16), 3)
    deep = .72 if near and not now else 1.0
    b["lean"] = [[0, 0], [at, -.12], [round(at + .14, 3), 1.2], [round(at + .3, 3), 1.02], [S.n, 1.05]] if now else [[0, deep], [round(S.n / 2, 3), round(deep * 1.08, 3)], [S.n, deep]]
    far = "L" if turn > 0 else "R"
    hand, other = ("R", "L") if far == "L" else ("L", "R")          # the one we see is on the back
    for s in (hand,) if other in b else (hand, other):
        k = -1 if s == "R" else 1
        b.pop(s, None)
        S.hand(who, s, *([(at, None)] if now else []), (at + .3 if now else 0, _b(k * .1, .29, .8) if s == hand else _b(k * .24, -.34, .74)))
    if now or scream:
        c["does"] = "stand"
    if not b.get("look"):
        S.look(who, (0, "camera"))
    S.see += [(x - .55, y, .1), (x + .55, y, .1), (x, y, (1.75 if now else 1.35) * S.h(who))]


def lean_out(S, a, t, end, place):
    """Out of an open window as far as the belly, to wave, yell or look."""
    who, b, x = a["who"], S.beats(a["who"]), S.wall["x"]
    was = S.cast[who].get("was")
    b["root"] = [[0, x, WALL_Y + .6, 0]]
    b["seat"] = {"at": [round(x, 3), WALL_Y + .2, 1.1], "kind": "stuck", "calm": True, "tip": .5, "t": 0 if a.get("kept") or end - t < 1.0 else .25}
    wave = was in ("wave", "stand", "cheer", "hold", "look around", "cry", "nod", None) and not re.search(r"\b(yell|shout|scream)", S.shot.get("say") or "", re.I)
    S.cast[who]["does"] = "wave" if wave else was if was in ("scream", "point", "laugh", "panic") else "scream"
    S.wall["open"] = 95
    S.hand(who, "L", (0, _w(x + .3, WALL_Y - .06, .98)))
    S.look(who, (0, "camera"))
    if not a.get("kept"):
        S.contacts.append({"t": round(S.n * .7, 3), "who": who, "with": "seat", "what": "window", "at": None, "own": True})
    S.see += [(x - .62, WALL_Y, 2.05), (x + .62, WALL_Y, .7), (x, WALL_Y - .4, 1.2)]


BELLY = (0, -.12, .86)


def hide(S, a, t, end, place):
    """Up their own hoodie: lifted to the belly, pushed in from below, and patted."""
    who, kind = a["who"], a["what"]
    r, y0 = relations.bulge(kind), 0
    if r:                                                           # the hands lie on it, and it's seen from the side
        y0 = r + .02
        S.go(who, [[0, *S.at(who), 36]])
    if a.get("stroke"):                                             # it's in there already
        S.objects[kind]["events"] = []
        S.event(kind, 0, "drive", path=[[0, *S.at(who), .8, 0], [S.n + .2, *S.at(who), .8, 0]], sizes=[[0, .0001], [S.n + .2, .0001]])
        for s, k in (("R", -1), ("L", 1)):
            rows, u, i = [], 0, 0
            while u < S.n + .3:                                     # round and round, one hand on top and one below
                b = u * 4.2 + (k > 0) * math.pi
                rows.append((round(u, 3), _b(k * (.13 + .05 * math.cos(b)), -.2 - y0 * .82, .92 + .11 * math.sin(b))))
                u += .18
            S.hand(who, s, *rows)
        x, y = S.at(who)
        S.contacts.append({"t": round(S.n * .5, 3), "who": who, "with": "R", "what": kind, "at": None, "own": True})
        S.look(who, (0, "camera"))
        S.see += [(x - .55, y, .5), (x + .55, y, 1.2)]
        return
    if S.has.get(who) != kind:
        _, t = _ready(S, who, kind, t, end, place, S.at(who)[0]) if end - t > 2.2 and not S.objects[kind].get("fresh") else (_has(S, who, kind), t)
    if "root" not in S.beats(who):
        S.go(who, [[0, *S.at(who), 0]])
    x, y = S.at(who)
    plan = fit([("show", .4, .15, True), ("low", .4, .2, False), ("in", .45, .25, False), ("pat", .7, .35, False)], end - t, _word(S, a, t, end - .3))
    a0, a1, a2 = t + plan["low"][0], t + plan["low"][1], t + plan["in"][1]
    own = _grip(S, who, kind, "R")[2]
    for s, k in (("R", -1), ("L", 1)):
        rows = [(a0, _b(*own[s]) if s in own else None), (a1, _b(k * .1, -.46, .66)), (a2, _b(k * (.1 if not r else .17), -.33 - y0 * .2, .9))]
        u, i = a2 + .16, 0
        while u < S.n:                                              # pats it, looking innocent
            rows.append((u, _b(k * (.1 if not r else .17), -.33 - y0 * .2 - .07 * ((i + (k > 0)) % 2), .9 if not r else .94)))
            u, i = u + .16, i + 1
        S.hand(who, s, *rows)
    flat = 1.35 if size(kind)[2] < .1 else 0                        # a pan goes in on its edge, its front to us
    S.event(kind, a1, "drive", path=[[round(a1, 3), x, y - .44, .62, 0], [round(a2, 3), x, y - .2, .9 if not r else .72, 0], [S.n + .2, x, y - .1, .92 if not r else .8, 0]], lean=flat, sizes=[[0, 1], [round(a2 - (.08 if not r else .14), 3), 1], [round(a2 + .1, 3), .0001]])
    if r:
        S.cast[who]["bump"] = {"r": r, "t": round(a2 - .06, 3), "alive": bool(relations.ALIVE.search(kind))}
    S.contacts.append({"t": round(a1 + .05, 3), "who": who, "with": "R", "what": kind, "at": None, "own": True})
    S.look(who, (0, [x, y - .5, .7]), (a2, [x, y - .5, .7]), (min(S.n, a2 + .25), "camera"))
    S.see += [(x - .45, y, .55), (x + .45, y, 1.2)]
    S.has.pop(who, None)


def _snow(S):
    """How deep the snow (or water) lies: what falls stays on top of it, or nobody sees it (the remote at the end of cartoon 33)."""
    return max([.16 * t.get("size", 1) * .9 for t in S.shot.get("things") or [] if t["kind"] == "flood"] or [0])


def _spilled(S, a, t, end, does, at, hand, rest):
    """Somebody trips or falls with a thing in their hands: it flies ahead of them and lands where they look."""
    who, kind, (x, y) = a["who"], a["what"], at
    c, go = S.cast[who], max(.12, min(_word(S, a, t, end - .8) or t + .3, S.n - .9))
    c["does"], c["next"] = "stand", [does, round(go - .1, 2)]
    b = c["beats"]
    b.pop("root", None)
    for s in b:
        if s in "LR":
            b[s] = [r for r in b[s] if r[0] < go - .1]
    for s, p in rest.items():
        S.hand(who, s, (go - .06, _b(*p)), (go + .06, None))
    k = -1                                                          # everybody falls to the left of the picture
    low = (.03 if size(kind)[3] else size(kind)[1] / 2 + .01) + _snow(S)
    spot = (x + k * 1.0, y - .5, low)
    S.event(kind, go, "fly", to=[round(v, 3) for v in spot], secs=.55, arc=.75, spin=5.2, land=[round(v, 3) for v in spot], flat=1.57 if size(kind)[2] < .5 else 0)
    if kind in ("glass", "bottle", "vase", "cake"):
        S.event(kind, go + .55, "break", way=k)
    c["then"] = ["shocked", round(go, 2)]
    S.contacts.append({"t": round(max(.02, go - .08), 3), "who": who, "with": hand if hand != "both" else "R", "what": kind, "at": None, "own": True})
    S.see += [spot, (x + k * .4, y, 1.9), (x - k * .4, y, 1.0), (x + k * 1.45, y, .3), (x, y - .4, .1)]
    S.keys += [((x + k * .4, y - .2, 1.7), go + .27)]


def drop(S, a, t, end, place):
    who, kind = a["who"], a["what"]
    if not S.objects[kind].get("inside") and any(q["who"] == who and q.get("belly") == kind for q in S.shot["cast"]):      # the lump under the hoodie is the thing itself: it was in his hand first (scoreboard 2, cartoon 33, shot 42)
        S.objects[kind].update(inside=who, events=[])
        S.has.pop(who, None)
        for s in "RL":
            S.beats(who).pop(s, None)
    if S.objects[kind].get("inside") == who:                        # out of the hoodie it was hidden in
        x, y = S.at(who)
        if "root" not in S.beats(who):
            S.go(who, [[0, x, y, 0]])
        go = t + max(.15, min(end - t - .9, (a["at"] - t) if a.get("at") is not None else (end - t) * .3))
        if (S.cast[who].get("bump") or {}).get("alive") is not None:
            S.cast[who]["bump"]["until"] = round(go + .12, 3)
        low = (.03 if size(kind)[3] else size(kind)[1] / 2 + .01) + _snow(S)
        if size(kind)[2] < .35:                                     # the last joke of cartoon 33 was a speck on the snow
            S.objects[kind]["size"] = round(S.objects[kind].get("size", 1) * 2.1, 3)
        hem = .56 if "kneel" in (S.cast[who]["does"], S.cast[who].get("was")) else .8      # on his knees the hoodie ends lower: it came out before his chin (scoreboard 12, cartoon 33, shot 43)
        S.event(kind, 0, "drive", path=[[0, x, y - .1, hem, 0], [round(go, 3), x, y - .16, hem, 0], [round(go + .3, 3), x, y - .36, hem - .18, 0], [round(go + .55, 3), x + .05, y - .55, low, 0], [S.n + .2, x + .05, y - .55, low, 0]],
                sizes=[[0, .0001], [round(go, 3), .0001], [round(go + .12, 3), 1]])
        for s, k in (("R", -1), ("L", 1)):
            S.hand(who, s, (0, _b(k * .46, -.12, .84)), (go, _b(k * .46, -.12, .84)), (go + .3, _b(k * .56, -.2, 1.05)), (S.n, _b(k * .56, -.2, 1.0)))      # well away from it: it looked pulled out by his own hand (scoreboard 14, cartoon 33, shot 43)
        S.look(who, (0, "camera"), (go + .2, [x, y - .5, .5]), (go + .6, [x + .05, y - .6, 0]))
        if size(kind)[1] < .12 < size(kind)[2]:                     # a flat thing ends up lying down
            S.event(kind, round(go + .58, 3), "rest", at=[x + .05, y - .6, round(_snow(S) + .05, 3)], rot=[-1.2, 0, .25])
        S.contacts.append({"t": round(go + .3, 3), "who": who, "with": "R", "what": kind, "at": None, "own": True})
        S.cast[who]["then"] = ["shocked", round(go + .1, 2)]
        S.see += [(x + .05, y - .6, 0), (x - .45, y, 1), (x + .45, y, 1)]
        return
    if kind == "money":
        return perform.scatter(S, a, t, end)
    c = S.cast[who]
    trips = next((d for d in ("trip", "fall") if d in (c["does"], c.get("was"), (c.get("next") or c.get("was_next") or [None])[0])), None)
    if S.has.get(who) != kind:
        _has(S, who, kind)
    if "root" not in S.beats(who):
        S.go(who, [[0, *S.at(who), 0]])
    hand, how, rest = _grip(S, who, kind, "R")
    x, y = S.at(who)
    if trips:                                                       # what they carry leaves their hands because they go down (cartoon 47, shot 11: he only opened them)
        return _spilled(S, a, t, end, trips, (x, y), hand, rest)
    plan = fit([("hold", .6, .25, True), ("slip", .2, .12, False), ("fall", .34, .28, False), ("after", .7, .4, False)], end - t, _word(S, a, t, end - .5))
    go, down = t + plan["slip"][1], t + plan["fall"][1]
    for s, at in rest.items():                                      # the hand springs open and stays there, empty
        S.hand(who, s, (max(.02, go - .15), _b(*at)), (go + .08, _b(at[0] * 1.35, at[1], at[2] + .16)), (min(S.n, go + .7), _b(at[0] * 1.35, at[1], at[2] + .12)))
    side = 0 if hand == "both" else -.24 if hand == "R" else .24
    low = (.03 if size(kind)[3] else size(kind)[1] / 2 + .01) + _snow(S)
    spot = (x + side * 1.25, y - .52, low)
    S.event(kind, go, "fly", to=[round(v, 3) for v in spot], secs=round(down - go, 3), arc=.03, spin=-1.45 if kind == "notice" else 1.57, land=[round(v, 3) for v in (spot[0] - .06, spot[1] - .04, low)], flat=-1.45 if kind == "notice" else 1.57 if size(kind)[2] < .5 else 0)      # with its words up
    if kind in ("glass", "bottle", "vase", "cake"):
        S.event(kind, down, "break", way=1)
    S.contacts.append({"t": round(max(.02, go - .04), 3), "who": who, "with": hand if hand != "both" else "R", "what": kind, "at": None, "own": True})
    S.look(who, (0, "camera"), (go + .05, "camera"), (down, list(spot)), (min(S.n, down + .4), list(spot)))
    S.see += [spot, (x - .4, y, 1.0), (x + .4, y, 1.0)]
    S.keys += [(spot, down), ((spot[0], spot[1] - .15, 0), S.n), ((x + side, y - .42, 1.05), go)]
    S.has.pop(who, None)


def snap(S, a, t, end, place):
    who, kind = a["who"], a["what"]
    if S.has.get(who) != kind:
        if end - t > 2.0 and not S.objects[kind].get("fresh"):
            _, t = _ready(S, who, kind, t, end, place, S.at(who)[0])
        else:
            _has(S, who, kind)
    if "root" not in S.beats(who):
        S.go(who, [[0, *S.at(who), 0]])
    x, y = S.at(who)
    plan = fit([("lift", .4, .18, True), ("bend", .5, .25, False), ("snap", .1, .08, False), ("after", .9, .45, False)], end - t, _word(S, a, t, end - .4))
    at = t + plan["snap"][1]
    up = plan.get("lift", plan["bend"])[0] + t
    low = {"off_by": [0, 0, .13]} if kind in ("paper", "notice") and S.objects[kind].get("text") else {}      # by its lower half: the thumbs were on the letters (scoreboard 3, cartoon 33, shot 37)
    S.event(kind, max(.01, up), "held", by=who, hand="both", mode="across", long=SNAPS[kind], **low)
    for s, k in (("R", -1), ("L", 1)):
        S.hand(who, s, (max(.02, up + .1), _b(k * .17, -.44, .92)), (at - .08, _b(k * .15, -.44, .95)), (at, _b(k * .34, -.44, .98, swing=1)), (min(S.n, at + .3), _b(k * .36, -.42, .92)))      # at the chest: higher the sheet was in front of the face, and a half of it in front of the other one's (scoreboard 7, cartoon 33, shot 36)
    S.event(kind, at, "snap", by=who, hand="both", mode="halves", long=SNAPS[kind])
    S.contacts.append({"t": round(at + .05, 3), "who": who, "with": "both", "what": kind, "at": None, "own": True})
    S.look(who, (0, [x, y - .5, 1.1]), (at + .1, [x, y - .5, 1.1]), (min(S.n, at + .4), "camera"))
    S.cast[who]["then"] = [S.cast[who].get("mood") if S.cast[who].get("mood") in ("scream", "angry", "disbelief", *(("happy", "excited", "smug") if kind in ("paper", "notice") else ())) else "shocked", round(at, 2)]
    S.see += [(x - .5, y, 1.1), (x + .5, y, 1.1), (x, y, .75)]
    S.keys += [((x, y - .42, 1.05), at), ((x, y - .42, 1.05), S.n)]
    S.has[who] = kind


def kiss(S, a, t, end, place):
    who, to = a["who"], a["to"]
    if to in S.cast:
        x, y = S.at(to)
        k = _side(S, who, x)
        stand = (x + k * .5, y - .03)
        plan = fit([("go", .6, .15, True), ("lean", .4, .25, False), ("kiss", .6, .35, False), ("after", .3, .1, True)], end - t, _word(S, a, t, end))
        _path(S, who, stand, k * -78, t, t + plan["lean"][0] + .04, .8)
        at = t + plan["lean"][1]
        S.beats(who)["lean"] = [[t + plan["lean"][0], 0], [at, .24], [t + plan["kiss"][1], .24], [min(S.n, t + plan["kiss"][1] + .3), 0]]
        for s, dy in (("R", -.12), ("L", .12)):
            S.hand(who, s, (t + plan["lean"][0], None), (at, _w(x + k * .2, y + (dy if k < 0 else -dy), 1.12 * S.h(to))), (t + plan["kiss"][1], _w(x + k * .2, y + (dy if k < 0 else -dy), 1.12 * S.h(to))), (min(S.n, t + plan["kiss"][1] + .3), None))
        S.touch(at, who, "R", to, on=to)
        if "beats" not in S.cast[to]:
            mood = S.cast[to]
            S.go(to, [[0, x, y, k * 24]])
            S.look(to, (0, "camera"))
            mood["then"] = mood.get("then") or ["shocked", round(at, 2)]
        S.see += [(x, y, 1.7), (*stand, 1.7), (x, y, 1.0)]
        S.hearts = {"t": round(at + .08, 3), "at": [round(x + k * .25, 3), y - .2, 1.62 * S.h(to)]}
        return
    if S.has.get(who) != to:
        if S.objects[to].get("fresh") or end - t < 1.7:
            _has(S, who, to)
        else:
            _, t = _ready(S, who, to, t, end, place, S.at(who)[0])
    if "root" not in S.beats(who):
        S.go(who, [[0, *S.at(who), 0]])
    x, y = S.at(who)
    if not S.beats(who).get("root") or S.beats(who)["root"][-1][0] < t:
        S.go(who, [[max(.01, t), x, y, S.turn(who)], [t + .25, x, y, 62]])
    hand, how, rest = _grip(S, who, to, "R")
    wide, deep, high, mid = (v * S.objects[to]["size"] for v in size(to))
    h = S.h(who)
    lips = 1.31 * h
    tall = {"hammer": .21, "knife": .12, "bottle": .1, "sign": .3, "paper": .1, "notice": .08}.get(to, .02) * S.objects[to]["size"]      # from the hand to the part that gets the kiss
    plan = fit([("lift", .5, .25, False), ("kiss", .7, .4, False), ("after", .3, .12, True)], end - t, None if a.get("at") is None else max(.2, min(end - t - .4, a["at"] - t + .35)))
    a0, a1, a2 = t + plan["lift"][0], t + plan["lift"][1], t + plan["kiss"][1]
    for s in ("R", "L") if hand == "both" else ("R",):
        gx = (-.08 if s == "R" else .08) if hand != "both" else (-1 if s == "R" else 1) * min(.2, wide / 2)
        near = _b(gx + (.1 if hand != "both" else 0), -.54 * h - (deep / 2 if hand == "both" else 0), lips - tall)
        S.hand(who, s, (a0, _b(*rest[s])), (a1, near), (a2, near), (min(S.n, a2 + .3), _b(gx * 1.5, -.5, lips - tall - .1)))
    S.beats(who)["lean"] = [[a0, 0], [a1, .13], [a2, .13], [min(S.n, a2 + .3), 0]]
    if hand != "both" and to != "notice":                           # upright in the hand, so all of it is seen
        S.event(to, max(.01, a0), "held", by=who, hand=hand, mode="up", off_by=[0, 0, -mid if mid > .06 else 0])
    S.contacts.append({"t": round(a1 + .05, 3), "who": who, "with": "R", "what": to, "at": None, "own": True})
    S.look(who, (t, "camera"), (a1, [x + .35, y - .6, 1.3 * h]), (a2, [x + .35, y - .6, 1.3 * h]), (min(S.n, a2 + .3), "camera"))
    S.hearts = {"t": round(a1 + .08, 3), "at": [round(x + .5, 3), round(y - .35, 3), round(1.32 * h, 3)]}
    S.see += [(x - .42, y, 1.95 * h), (x + .7, y, .85)]
    S.has[who] = to


def run_over(S, a, t, end, place):
    """The car comes from the right, its front wheel rolls onto the foot and stays there."""
    car, to = a["what"], a["to"]
    o = S.objects[car]
    long, deep, _, _ = (v * o["size"] for v in size(car))
    wheel = (.72 if car != "truck" else 1.25) * o["size"]
    y = -1.3
    x, foot = -.55, .05                                             # beside the bumper, one leg stretched out to where the wheel comes
    near = y - deep / 2 + .13                                       # the wheel stands on the foot, not beside it
    b = S.beats(to)
    b["root"] = [[0, x, near, 0]]
    at = t + max(.45, min(end - t - .6, (a["at"] - t) if a.get("at") is not None else (end - t) * .45))
    stop = foot + wheel                                             # where the middle of the car is when the front wheel is on the foot
    o["at"] = [round(stop + 3.2, 3), y, 0]
    S.event(car, 0, "drive", path=[[0, stop + 3.2, y, 0, 0], [round(at, 3), stop, y, 0, 0], [round(at + .09, 3), stop - .05, y, .085, .06], [round(at + .2, 3), stop - .08, y, .05, .035], [round(S.n + .1, 3), stop - .08, y, .05, .035]])
    b["foot"] = {"side": "L", "from": 0, "out": .62}
    b["lean"] = [[max(0, at - .3), .04], [at + .1, .3], [min(S.n, at + .5), .24]]
    c = S.cast[to]
    c["does"] = "stand"
    c["then"] = ["scream", round(at, 2)]
    rows, u = [(at, None)], at + .14                                # one hand grabs the leg, the other one beats on the bonnet
    while u < S.n + .16:
        rows.append((u, _w(foot + .1, near + .05, 1.0 if len(rows) % 2 else .72)))
        u += .16
    S.hand(to, "L", *rows)
    S.hand(to, "R", (at, None), (at + .16, _w(x + .2, near - .28, .62)), (S.n, _w(x + .2, near - .28, .62)))
    S.look(to, (0, [x + 2, y, .8]), (at, [foot, near, .1]), (min(S.n, at + .3), "camera"))
    S.contacts.append({"t": round(at + .12, 3), "who": to, "with": "foot L", "what": car, "at": [foot, near, .1], "tool": .22})
    S.shake = True
    S.keys.append(((foot + .1, near, .4), at))                      # the whole wheel
    S.see += [(x - .4, near, 1.7), (foot + 1.1, near, .9), (x, near - .1, 0)]


IN_TWO = re.compile(r"\bin (?:half|two)\b|\bsplit\b|\btwo halves\b|\bcracks? (?:open|apart)\b", re.I)


def _splits(shot, a):
    ends = a.get("ends") or ""
    return bool(re.search(r"break|crack|half|split|two", ends) and IN_TWO.search(f"{shot.get('say') or ''} {shot.get('joke') or ''} {ends}") and not re.search(r"box|pile|heap|stack|bush|pillow|bed|couch", a["what"]))


def _in_two(S, a, at, x, y, o, to, kind):
    """It comes down on their head and cracks in half: the halves fall to both sides, and they sit between them, with what they held still in their arms."""
    kept, wide = a.get("kept"), size(kind)[0] * o["size"]
    if S.has.get(to) == kind:                                       # he brought it down himself: it isn't in his hands any more
        S.has.pop(to)
        (S.cast[to].get("holds") or {}).pop(kind, None)
        o["events"] = []
        for s in "RL":
            S.beats(to).pop(s, None)
    c, b = S.cast[to], S.beats(to)
    b["root"] = [[0, x, y, 0]]
    b["seat"] = {"at": [round(x, 3), round(y - .1, 3), .03], "kind": "sit", "t": round(max(0, at - .02), 3), "quick": .12}
    c["does"], back = "stand", round(y + .12, 3)
    if kept:
        S.event(kind, 0, "drive", path=[[0, x, back, 0, 0], [S.n + .1, x, back, 0, 0]])
        S.event(kind, -9, "split")                                  # long done: the splinters flew again in every shot after it
        if POINTS_AT.search(str(S.shot.get("deed") or "")):         # from between the halves, at what the words are about
            goal = next((q["at"] for q in (*S.objects.values(), *getattr(S, "props", [])) if q["kind"] != kind and q["at"][1] > y + .5 and q["kind"] != "bed"), [-.3, WALL_Y, 1.6])
            k = -1 if goal[0] <= x else 1
            S.hand(to, "R" if k < 0 else "L", (.15, None), (.45, _b(k * .6, .05, 1.62)), (S.n, _b(k * .6, .05, 1.64)))
    else:
        o["at"] = [round(x, 3), back, 3.6]
        S.event(kind, 0, "drive", sharp=True, path=[[0, x, back, 3.9, 0], [round(max(.02, at - .34), 3), x, back, 3.7, .1], [round(at, 3), x, back, .75, 0], [round(at + .12, 3), x, back, 0, 0], [S.n + .1, x, back, 0, 0]])
        S.event(kind, at, "split")
        S.stars.append({"t": round(at, 3), "who": to})
        S.shake = True
        S.look(to, (0, [x, y, 3.5]), (max(.05, at - .05), [x, y, 3.0]), (at + .15, "camera"))
        c["then"] = ["scream", round(at, 2)]
        S.contacts.append({"t": round(min(S.n - .05, at + .3), 3), "who": to, "with": "seat", "what": kind, "at": None, "own": True})
    first = 0
    for w, q in S.cast.items():                                     # the others jump clear of it
        if w != to and "beats" not in q:
            side = (1 if q["at"][0] >= x else -1) if not first else -first
            first = side
            q["at"], q["turn"] = [round(x + side * (wide / 2 + .85), 3), round(y + .1, 3)], side * -40
    S.see += [(x - wide / 2 - .55, y, .1), (x + wide / 2 + .55, y, .1), (x, y, 1.75)]


def land_on(S, a, t, end, place):
    """A thing comes down on somebody. A big one buries them: only head and arms stick out from under it."""
    kind, to = a["what"], a["to"]
    o = S.objects[kind]
    wide, deep, high, mid = (v * o["size"] for v in size(kind))
    from builder import acted
    if a.get("caps") and to in S.cast:
        return acted.over_head(S, a, t, end, place)
    flat = a.get("flat") or bool(not a.get("kept") and acted.ON_BACK.search(f"{S.shot.get('say') or ''}. {S.shot.get('joke') or ''}. {S.shot.get('shows') or ''}") and size(kind)[2] > .2 and size(kind)[1] > .1)
    big = flat or size(kind)[2] * size(kind)[0] > BURIES           # it lands on his back: he lies under it. It hit him on the head, and he stayed on his feet (dropped story 79)
    x, y = S.at(to)
    x, y = max(-.5, min(.5, x)), min(y, -.35)
    c = S.cast[to]
    at = .0 if a.get("kept") or a.get("arrives") else t + max(.3, min(end - t - .5, (a["at"] - t) if a.get("at") is not None else (end - t) * .4))
    if not big and size(kind)[1] < .06 and size(kind)[2] > .2:      # a sheet slaps flat onto the face, sticks there a moment and slides off (cartoon 46, shot 32)
        c["at"] = [round(x, 3), round(y, 3)]
        machine = S.objects.get("printer")
        k = -1 if x > (machine["at"][0] if machine else 0) else 1
        o["events"] = [e for e in o["events"] if e["t"] > at]
        o["size"], S.has = min(o["size"], 1.0), {w: v for w, v in S.has.items() if v != kind}
        (c.get("holds") or {}).pop(kind, None)
        o["at"] = [machine["at"][0], machine["at"][1] - .1, round(size("printer")[2] * machine["size"], 3)] if machine else [round(x + k * .9, 3), round(y - .5, 3), 2.0]
        S.event(kind, max(.02, at - .32), "fly", to=[round(x, 3), round(y - .32, 3), round(1.3 * S.h(to), 3)], secs=min(.3, at - .02), arc=.25, spin=0, flat=0)
        S.event(kind, at, "worn", by=to, at="face")
        if min(end, S.n) - at > 1.7:
            S.event(kind, at + 1.2, "fly", to=[round(x + .1, 3), round(y - .5, 3), .9], secs=.25, arc=0, spin=.6, land=[round(x + .25, 3), round(y - .62, 3), .03], flat=1.57)
        _react(S, to, a["ends"] or "stumbles", at, 1)
        S.contacts.append({"t": round(at, 3), "who": to, "with": "seat", "what": kind, "at": None, "own": True})
        S.see += [(x - .35, y, 1.72 * S.h(to)), (x + .35, y, .9)] + ([tuple(o["at"])] if machine else [])
        S.keys.append(((x, y - .3, 1.4 * S.h(to)), at))
        return
    if _splits(S.shot, a):                                          # a table isn't tall enough to bury anybody, and it bounced off his head in one piece (cartoon 74, shot 33)
        return _in_two(S, a, at, x, y, o, to, kind)
    if not big:                                                     # bounces off the head
        c["at"] = [round(x, 3), round(y, 3)]
        top = 1.72 * S.h(to)
        o["at"] = [round(x, 3), y - .02, top + 2.4]
        S.event(kind, max(.02, at - .28), "fly", to=[round(x, 3), round(y - .04, 3), round(top, 3)], secs=min(.28, at - .02), arc=0, spin=1.2, land=[round(x + .5, 3), round(y - .3, 3), .03], flat=1.57 if high < .5 else 0)
        if kind in ("glass", "bottle", "vase", "cake"):
            S.event(kind, at, "break", way=1)
        _react(S, to, a["ends"] or "stumbles", at, 1)
        S.stars.append({"t": round(at, 3), "who": to})
        S.contacts.append({"t": round(at, 3), "who": to, "with": "seat", "what": kind, "at": None, "own": True})
        S.see += [(x - .3, y, top + .35), (x + .6, y, .05)]
        return
    b = S.beats(to)
    b["root"] = [[0, x, y, 0]]
    hip = (x, y + .3, .17)
    b["seat"] = {"at": [round(v, 3) for v in hip], "kind": "stuck", "tip": 1.5, "t": round(max(0, at - .04), 3), "quick": .12}
    c["does"] = "stand"
    lift = .36                                                      # on their back, up to the shoulders
    rest = [x, y + .16 + deep * .12, lift]
    tilt, over = -.16, 0
    if kind in ("couch", "chair", "table") or relations.seat(kind) and kind not in VEHICLES:      # upside down, the feet in the air: nobody thinks it's just standing there
        over, tilt, rest = 3.14, .08, [x, y + .1 + deep * .3, high + .1]
    elif deep < .45 and high > deep * 1.6 and kind != "tv":        # a shelf, a board, a door: flat on top of them, not upright behind
        tilt, rest, S.above = -1.2, [x, y - .16, .5], .75
    for k, q in S.objects.items():                                  # what stood in front of the face now lies beside it
        if k != kind and k not in WALLED and q["at"][1] < y + .2 and abs(q["at"][0] - x) < .75 and q["at"][2] < 1 and not q["events"]:
            q["at"] = [round(x + (.95 if q["at"][0] >= x else -.95), 3), round(y - .1, 3), q["at"][2]]
    had = S.has.pop(to, None)
    if had == kind and not a.get("kept"):                           # they held it up themselves: it stayed in the hands and stood before them, and nobody saw who lay under it (cartoon 70, shot 10)
        o["events"] = [e for e in o["events"] if e["do"] != "held"]
        for s in ("R", "L"):
            b[s] = [r for r in b.get(s) or [] if r[0] <= .01] + [[round(max(.02, at - .05), 3), (b.get(s) or [[0, None]])[0][1]]]
    if had in S.objects and had != kind:                            # what they held is thrown clear and sits beside them, not in front of the face
        spot = [round(x + .74, 3), round(y - .1, 3), round(max(0, size(had)[3] - size(had)[2] / 2) if had != "dog" else 0, 3)]
        if a.get("kept"):
            S.objects[had].update(at=spot, events=[])
        else:
            S.event(had, at, "rest", at=spot, rot=[0, 0, 0])
        S.see.append((spot[0] + .12, spot[1], .3))
    if a.get("kept") or a.get("arrives"):
        for k, q in S.objects.items():                              # a big thing that is brought to them comes up against the pile, it isn't inside it (cartoon 47, shot 33)
            if k not in (kind, had) and k not in WALLED and size(k)[2] > .5 and any(k in (b.get("to"), b.get("what")) for b in S.shot.get("action") or [] if not b.get("kept")) and abs(q["at"][0] - x) < wide / 2 + size(k)[0] / 2 and not q["events"]:
                q["at"] = [round(min(1.15, x + wide / 2 + size(k)[0] * q["size"] / 2 + .12), 3), round(y - .05, 3), q["at"][2]]
                push = next((b for b in S.shot["action"] if b.get("to") == k and b["do"] in ("push", "kick")), None)
                if push:
                    if push.get("who") in S.cast and "beats" not in S.cast[push["who"]]:      # from the far side of it, towards the pile
                        S.cast[push["who"]]["at"][0] = round(q["at"][0] + size(k)[0] / 2 + .5, 3)
                    S.event(kind, (push.get("at") or S.n * .5) + .2, "hit", way=-1)
                    S.event(kind, (push.get("at") or S.n * .5) + .5, "hit", way=-1)
        S.event(kind, 0, "drive", path=[[0, *rest, over], [S.n + .1, *rest, over]], lean=tilt)
    else:
        o["at"] = [rest[0], rest[1], 3.6]
        S.event(kind, 0, "drive", path=[*([[0, rest[0], rest[1], 1.95, 0], [round(max(.02, at - .22), 3), rest[0], rest[1], 2.0, .1]] if had == kind else [[0, rest[0], rest[1], 3.9 + rest[2] - lift, over * .6], [round(max(.02, at - .34), 3), rest[0], rest[1], 3.7 + rest[2] - lift, over * .7 + .12]]), [round(at, 3), *rest, over], [round(at + .1, 3), rest[0], rest[1], rest[2] + .12, over - .03], [round(at + .22, 3), *rest, over], [S.n + .1, *rest, over]], lean=tilt, sharp=True)
        from builder import aimed
        if S.shot.get("pulls_over") == to and over and at > .25:    # they lie before it, reach back for it and it tips over them: it fell out of the ceiling onto him (cartoon 73, shot 12)
            back = max(1.0, rest[1] + .5)
            o["at"] = [rest[0], round(back, 3), 0]
            S.objects[kind]["events"][-1] = {"t": 0, "do": "drive", "path": [[0, rest[0], back, 0, 0], [round(at * .4, 3), rest[0], back, 0, 0], [round(at * .75, 3), rest[0], back - .15, .55, 1.25], [round(at, 3), *rest, over], [S.n + .1, *rest, over]], "lean": tilt}
            b["seat"]["t"] = 0
            for s, k in (("R", -1), ("L", 1)):
                b[s] = [[0, _w(x + k * .42, y - .62, .05)], [round(at * .3, 3), _w(x + k * .5, y + .1, .62)], [round(at * .7, 3), _w(x + k * .5, y, .8)], *[r for r in b.get(s) or [] if r[0] > at]]
            S.see.append((rest[0], back, 1.0))
        elif re.search(r"box|pile|heap|stack", kind) and at > .55 and had != kind and aimed.tips(S.shot, a):      # the pile stands behind him already, leans and comes over; it dropped out of an empty room (scoreboard 11, cartoon 38, shot 18)
            back, up = y + .35 + deep * .5, max(.3, at - .75)
            o["at"] = [rest[0], round(back, 3), 0]
            S.objects[kind]["events"][-1] = {"t": 0, "do": "drive", "path": [[0, rest[0], back, 0, 0], [round(up, 3), rest[0], back, 0, 0], [round(at - .22, 3), rest[0], back - .15, .12, .22], [round(at, 3), *rest, over], [S.n + .1, *rest, over]], "lean": tilt}
            S.see.append((rest[0], back, min(2.6, high)))
            c["looks"] = [[0, "camera"], [round(up, 2), [x + .4, y - .6, 2.4]], [round(at, 2), "camera"]]
        elif re.search(r"box|pile|heap|stack", kind) and at > .55:        # it doesn't just stand there: the first ones come down one by one, then all of it (cartoon 47, shot 23)
            first = max(.1, at - 1.1)
            for i in range(5):
                hits = first + (at - .12 - first) * (i + 1) / 5
                sx, sy = x + (-.62, .7, -.95, .3, .98)[i], y + (-.3, -.1, .25, -.55, .2)[i]
                S.loose.append({"kind": "parcel", "at": [round(sx, 3), round(sy, 3), 4.2], "size": round(.8 + .1 * (i % 3), 2), "events": [{"t": 0, "do": "drive", "sharp": True, "lean": 0, "yaw": (i * .7) % 1.5 - .7, "path": [
                    [0, sx, sy, 4.2, .4], [round(max(.02, hits - .4), 3), sx, sy, 4.2, .4], [round(hits, 3), sx, sy, .0, .12], [round(hits + .1, 3), sx, sy, .14, -.1], [round(hits + .22, 3), sx, sy, 0, 0], [S.n + .1, sx, sy, 0, 0]]}]})
            c["looks"] = [[0, "camera"], [round(max(.05, first - .1), 2), [x, y - .8, 3.2]], [round(at, 2), "camera"]]
        c["then"] = ["scream" if (c.get("then") or [""])[0] not in ("dead inside", "disbelief") else c["then"][0], round(at, 2)]
        S.shake = True
        S.contacts.append({"t": round(min(S.n - .05, at + .3), 3), "who": to, "with": "seat", "what": kind, "at": None, "own": True})
    relations._rel(S, min(S.n - .05, at + .3), to, kind, "under", .25)
    if re.search(r"box", kind) and kind != "box wall" and not a.get("arrives") and not a.get("slides"):
        acted.heaped(S, kind, x, y, at)
    from builder import aimed
    if a.get("arrives"):
        aimed.arrives(S, a)
    elif a.get("slides"):
        aimed.slides_out(S, a)
    if a.get("wriggle") and not a.get("slides"):                                            # they push and shake it, and it stays on them
        u = .25
        while u < S.n - .2:
            S.event(kind, u, "hit", way=1 if int(u / .32) % 2 else -1)
            u += .32
    lively = c.get("was") in ("cheer", "raise", "wave", "panic", "scream", "dance", "laugh") or c.get("mood") in ("excited", "scared", "scream")
    for s, k in (("R", -1), ("L", 1)):                              # arms out in front, one of them slaps the floor
        rows = [(at + .02, None)] if not a.get("kept") else []
        u, i = at + .16 if not a.get("kept") else 0, 0
        while u < S.n + .2:
            z = (.42 if lively else .16) if (i + (k > 0)) % 2 else .05
            rows.append((u, _w(x + k * .42, y - .62, z)))
            u, i = u + .22, i + 1
        S.hand(to, s, *rows)
    S.look(to, *([(0, [x, y, 3.5]), (max(.05, at - .05), [x, y, 3.0]), (at + .15, "camera")] if not a.get("kept") else [(0, "camera")]))
    S.see += [(x - min(.8, wide / 2), y, high + lift), (x + min(.8, wide / 2), y, high + lift), (x, y - .6, 0)] + ([(x, y, 1.75)] if not a.get("kept") else [])


def get_stuck(S, a, t, end, place):
    from builder import acted
    who, legs = a["who"], "leg" in (a["ends"] or "")
    x, b = S.wall["x"], S.beats(who)
    turn = 180 if legs else 0
    sill = 1.17
    hip = (x, WALL_Y + (.02 if not legs else -.12), sill + (.05 if legs else 0))
    quick = a.get("kept") or end - t < 1.2
    b["root"] = [[0, x, WALL_Y - .1 if quick else WALL_Y - .42 if legs else WALL_Y + .35, turn]]
    b["seat"] = {"at": [round(v, 3) for v in hip], "kind": "stuck", "tip": 1.28 if not legs else 1.35, "t": 0 if quick else round(min(.5, (end - t) * .3), 3)}
    S.wall["held"] = True                                           # no wind in the curtains: they blew over whoever stood beside him (cartoon 80, shots 20 to 33)
    if legs:                                                        # the seat of the pants towards us and both legs down the wall: level they were two soles on a cushion (shots 18, 19 and 23)
        b["seat"].update(sag=1.2, hangs=True)
        if acted.KNEES.search(f"{S.shot.get('deed') or ''} {S.shot.get('touch') or ''}"):
            b["seat"]["clamp"] = True
        S.wall["legs"] = True
        S.see.append((x, WALL_Y - .2, .55))
    S.cast[who]["does"] = "panic"
    S.wall["open"] = 95
    S.look(who, (0, "camera"))
    if not a.get("kept"):
        S.contacts.append({"t": round(S.n * .7, 3), "who": who, "with": "seat", "what": "window", "at": None, "own": True})
    S.see += [(x - .5, WALL_Y, 1.85), (x + .5, WALL_Y, .75), (x, WALL_Y - .6, 1.2)]


def pour_over_oneself(S, a, t, end, place):
    """Up over their own head, tipped, and it runs down their face: they shake it off and stay wet (bodies.py)."""
    who, kind = a["who"], a["what"]
    hand, t = _ready(S, who, kind, t, end, place, S.at(who)[0])
    if not S.beats(who).get("root") and not S.beats(who).get("seat"):
        perform.still(S, who, t + .1)
    x, y = S.at(who)
    seat = S.beats(who).get("seat")
    if seat:                                                        # on the couch: the hand goes up with the body, the water has to come down where the head is
        x, y = seat["at"][0], seat["at"][1] - .12
    drop = .16 if seat else 0
    plan = fit([("lift", .5, .3, False), ("tip", .25, .18, False), ("pour", .8, .45, False), ("after", .5, .25, True)], end - t)
    wide = min(.2, size(kind)[0] / 2)
    up = {"R": (-.3 if hand != "both" else -wide, -.16, 1.98 if hand != "both" else 1.92), "L": (wide, -.16, 1.92)}
    for s in ("R", "L") if hand == "both" else (hand,):
        S.hand(who, s, (t, _b(*(_grip(S, who, kind, "R")[2].get(s) or HOLD_AT[s]))), (t + plan["lift"][1], _b(*up[s])), (S.n, _b(*up[s])))
    for e in S.objects[kind]["events"]:                             # upright in the hand
        if e["do"] == "held" and e["by"] == who:
            e.update(mode="up", off_by=[0, -.02, -size(kind)[2] * .4])
    S.objects[kind]["size"] = max(S.objects[kind]["size"], 1.7 if size(kind)[2] < .25 and kind != "bucket" else 1.0)      # a glass has to be seen from here
    wet = t + plan["pour"][0]
    S.event(kind, t + plan["tip"][0], "pour", to=[round(x + .02, 3), round(y - .06, 3), 1.72 - drop], secs=round(plan["pour"][1] - plan["tip"][0], 3), way=1, color="#7cc4e8", over=True)
    S.contacts.append({"t": round(t + plan["tip"][1], 3), "who": who, "with": hand if hand != "both" else "R", "what": kind, "at": None, "own": True})
    S.cast[who]["then"] = ["disbelief", round(wet + .1, 2)]
    S.cast[who]["body"] = {**(S.cast[who].get("body") or {}), "wet": 1.0, "wet_from": round(wet + .15, 2)}
    S.look(who, (t, [x, y - .3, 2.0]), (wet, "camera"))
    S.see += [(x - .42, y, 2.24), (x + .36, y, .8)]


def pour(S, a, t, end, place):
    who, kind, to = a["who"], a["what"], a["to"]
    if who == to:
        return pour_over_oneself(S, a, t, end, place)
    if to in S.cast:
        x, y = S.at(to)
        top = (x, y, 1.45 * S.h(to))
    else:
        p, _ = _surface(S, to, None, place) if to in S.objects or to in FURNITURE.get(place, {}) else ((S.at(who)[0] + .7, S.at(who)[1], .1), 0)
        x, y, top = p[0], p[1], p
    hand, t = _ready(S, who, kind, t, end, place, x)
    k = _side(S, who, x)
    over = max(1.05, min(1.62, top[2] + .36))
    person = to in S.cast
    if person:                                                      # over the top of the head, as high as the arms go: tipped at 1.6 m it was level with the face and the pourer's back hid it (cartoon 67)
        over = max(1.05, min(1.82 * S.h(to) + .14, 2.02 * S.h(who)))
    plan = fit([("go", .4, .1, True), ("lift", .45, .3, False), ("tip", .25, .2, False), ("pour", .9, .45, False), ("after", .2, .1, True)], end - t)
    stand = (x + k * (.74 + moves.WIDE.get(to, 0) if person else .7), y + (.06 if person else -.12))      # beside them, not between them and us
    _path(S, who, stand, _yaw(stand, (x, y), 78), t, t + plan["lift"][0] + .05, .6)
    up = (x + k * .16, y + .04, over) if person else (x + k * .3, y - .34, over)
    for s in ("R", "L") if hand == "both" else (hand,):
        S.hand(who, s, (t + plan["lift"][0], _b(*HOLD_AT[s])), (t + plan["lift"][1], _w(*up)), (S.n, _w(*up)))
    for e in S.objects[kind]["events"]:                             # upright over their head, not lying in the hand
        if e["do"] == "held" and e["by"] == who:
            e.update(mode="up", off_by=[0, -.02, -size(kind)[2] * .4])
    S.event(kind, t + plan["tip"][0], "pour", to=[round(v, 3) for v in ((x - k * .02, y - .05, 1.6 * S.h(to)) if to in S.cast else top)], secs=round(plan["pour"][1] - plan["tip"][0], 3), way=-k, color=S.objects[kind].get("wet") or "#4aa3df")
    wet = t + plan["pour"][0]
    if to in S.cast and kind in ("glass", "bucket", "bottle"):
        S.cast[to]["body"] = {**(S.cast[to].get("body") or {}), "wet": 1.0, "wet_from": round(wet + .3, 2)}
    if to in S.cast and "beats" not in S.cast[to]:
        c = S.cast[to]
        c["does"], c["next"], c["then"], c["turn"] = "stand", ["shrug" if S.n - wet < .8 else "panic", round(wet + .1, 2)], ["disbelief", round(wet, 2)], k * 15
    S.touch(t + plan["tip"][1], who, hand, kind, at=up)
    S.look(who, (0, list(top)))
    S.see += [(x - k * .3, y, .5), (x, y, over + .2), (*stand, 1.6)]


def press(S, a, t, end, place):
    who, to, tool = a["who"], a["to"], a.get("with")
    if S.has.get(who) == to and not tool:                           # the phone in their own hand: he bent down to the floor to press it (cartoon 54, shot 1)
        return moves.play(S, dict(a, do="poke"), t, end, place)
    if to == "toilet" and not tool and moves.flush(S, a, t, end, place):      # the flush is on top of its tank
        return
    if to in S.cast:
        x, y = S.at(to)
        mark = (x, y - .1, 1.2)
    else:
        mark, _ = _surface(S, to, None, place)
    if tool:                                                        # a remote is pointed at it, and the thumb goes down
        _, t = _ready(S, who, tool, t, end, place, mark[0])
        k = _side(S, who, mark[0])
        x, y = S.at(who)
        stand = (mark[0] + k * 1.0, min(y, mark[1] - .3))
        if (S.cast[who].get("beats") or {}).get("seat"):            # from where they sit: that's what a remote is for (cartoon 33, shot 1)
            home = FURNITURE.get(place, {}).get("couch")
            if to in S.objects and to != "tv" and home and not S.objects[to]["events"]:
                S.objects[to]["at"] = [round(home[0] + (2.0 + size(to)[0]) / 2 + .1, 3), round(home[1] - .15, 3), 0]
                mark, _ = _surface(S, to, None, place)
            for r in S.cast[who]["beats"].get("root") or []:
                r[3] = 38 if mark[0] >= x else -38
            at = t + (end - t) * .5
            S.hand(who, "R", (0, _b(-.2, -.4, .95)), (t + (end - t) * .15, _b(-.2, -.4, .95)), (at, _b(.02, -.62, 1.02)), (at + .06, _b(.02, -.57, 1.0)), (at + .12, _b(.02, -.62, 1.02)), (S.n, _b(.02, -.62, 1.02)))
            S.contacts.append({"t": round(at, 3), "who": who, "with": "R", "what": tool, "at": None, "own": True})
            S.look(who, (0, list(mark)), (min(S.n - .1, at + .4), "camera"))
            S.see += [(mark[0] + .2, mark[1], mark[2] + .3), (mark[0], mark[1], .5)]
            return
        else:
            _path(S, who, stand, _yaw(stand, mark, 72), t, t + (end - t) * .3, .4)
        at = t + (end - t) * .55
        S.hand(who, "R", (t + (end - t) * .2, _b(*HOLD_AT["R"])), (at, _b(-.12, -.56, 1.2)), (at + .06, _b(-.12, -.52, 1.17)), (at + .12, _b(-.12, -.56, 1.2)), (S.n, _b(-.12, -.56, 1.2)))
        S.contacts.append({"t": round(at, 3), "who": who, "with": "R", "what": tool, "at": None, "own": True})
        S.look(who, (0, list(mark)))
        S.see += [(*stand, 1.6), (stand[0], stand[1], .8), (mark[0], mark[1], mark[2])]
        return
    k = _side(S, who, mark[0])
    stand = (mark[0] + k * .5, mark[1] - .38)
    plan = fit([("go", .5, .1, True), ("reach", .35, .25, False), ("press", .4, .3, False), ("after", .4, .2, True)], end - t, _word(S, a, t, end))
    _path(S, who, stand, _yaw(stand, mark, 108), t, t + plan["reach"][0] + .05, .7)
    s, at = "L" if k < 0 else "R", t + plan["reach"][1]
    p, off = _w(*mark), _w(mark[0] + k * .04, mark[1] - .1, mark[2])
    S.hand(who, s, (t + plan["reach"][0], None), (at, p), (at + .1, off), (at + .2, p), (t + plan["press"][1] + .1, off), (S.n, None))
    S.touch(at, who, s, to, at=mark)
    if to in S.objects:
        S.event(to, at, "hit", way=0)
    S.look(who, (t, list(mark)), (end, "camera"))
    S.see += [mark, (mark[0] - k * .3, mark[1], mark[2] - .3), (*stand, 1.6)]


def explode(S, a, t, end, place):
    from builder import acted
    to = a["to"]
    o = S.objects[to]
    at = t + min((end - t) * .4, .6) if a.get("at") is None else max(t + .15, min(end - .5, a["at"]))
    w, d, h, m = size(to)
    x, y, z = o["at"]
    S.event(to, at, "break", way=1), S.event(to, at, "tip", way=1)
    if acted.FALLS_APART.search(S.shot.get("say") or "") and max(w, d, h) < .9:      # it falls to pieces: in a ball of fire nobody saw what it was (cartoon 88, shot 15)
        S.see += [(x - .5, y, z + h + .35), (x + .5, y, 0)]
        for who, c in S.cast.items():
            if not {"root", "seat", "ride"} & set(c.get("beats") or {}):
                k = 1 if c["at"][0] >= x else -1
                c["at"], c["turn"] = [round(x + k * .8, 3), round(y + .1, 3)], -k * 40
                c["then"] = ["shocked", round(at, 2)]
                S.look(who, (0, [x, y, z + h * .5]), (round(at + .8, 3), "camera"))
        return
    S.blasts.append({"t": round(at, 3), "at": [round(x, 3), round(y - .1, 3), round(z + h * .5, 3)], **({"wet": True} if to in ("water cooler", "toilet", "bathtub") else {})})
    far = [c["at"][0] - x for c in S.cast.values() if "beats" not in c]
    near = min(far, key=abs) if far else 0
    if abs(near) > 1.35:                                            # in a corner: they come closer together, or the camera has to go too far away to see it
        for c in S.cast.values():
            c["at"] = [round(c["at"][0] - near + math.copysign(1.35, near), 3), c["at"][1]] if "beats" not in c else c["at"]
    for who, c in S.cast.items():
        cx, cy = c["at"]
        seat = (c.get("beats") or {}).get("seat")
        way = 1 if cx > x + .05 else -1
        if seat:                                                    # they sat on it: straight off, forwards
            way = -1 if x > .5 else 1
            seat.update(off=round(at, 3), to=[round(x + way * .75, 3), round(y - 1.0, 3)])
            c["then"], c["beats"]["look"] = ["shocked", round(at, 2)], [[0, "camera"]]
            for s in "LR":
                c["beats"].pop(s, None)
            c["next"] = ["panic", round(at, 2)]
            S.see += [(*seat["to"], 1.0), (x + way * 1.05, y - 1, .1), (x, y, 1.5)]
            continue
        elif math.hypot(cx - x, cy - y) < .8:
            c["at"] = [round(x + way * .85, 3), round(min(cy, y - .4), 3)]
        c["does"] = c.get("was") or c["does"]
        c["does"] = c["does"] if c["does"] in ("stand", "point", "shrug", "hips") else "stand"
        _react(S, who, "flies" if "fl" in a["ends"] else "falls" if math.hypot(cx - x, cy - y) < 1.3 else "stumbles", at, way)      # who stands further away only jumps back
    S.shake = True
    S.see += [(x - .5, y, 1.7), (x + .5, y, .1)]


ACTS = {"pick up": pick_up, "attach": attach, "tear off": tear_off, "put": put, "throw": throw, "smash": smash, "hit": smash, "kick": kick, "push": push, "drag": drag, "give": give, "open": door, "close": door, "slam": door,
        "sit": sit, "lie": sit, "get stuck": get_stuck, "pour": pour, "press": press, "explode": explode,
        "drop": drop, "hide": hide, "snap": snap, "kiss": kiss, "lean out": lean_out, "run over": run_over, "land on": land_on,
        "break through": break_through, "drive through": through_wall, "pile on": pile_on, **relations.ACTS, **perform.ACTS}


# ------------------------------------------------------------------------------------------ the camera
SIDE_WALLS = (-1.7, 2.3)                                           # between these the camera sees no side wall from the outside
STRIP = (.56, .68)                                                 # the caption's strip, from the top of the picture (compose.CAPTION_Y)
WIDE, HIGH = .2976, .529                                           # half of what the "act" lens sees at one metre, across and up


def _seen_at(p, on, dist, angle, near=0.0, above=0.0):
    """How far down the picture a point is (0 = top, 1 = bottom), by the "act" camera of blender_worker.camera. near = how much of its push in is done."""
    a = math.radians(angle)
    cam = [on[0] + math.sin(a) * dist, on[1] - math.cos(a) * dist, on[2] + .28 + above]
    cam = [c + (o - c) * near for c, o in zip(cam, on)]
    f = [o - c for o, c in zip(on, cam)]
    n = math.sqrt(sum(v * v for v in f))
    f = [v / n for v in f]
    flat = math.hypot(f[0], f[1])
    up = [-f[0] * f[2] / flat, -f[1] * f[2] / flat, flat]
    d = [q - c for q, c in zip(p, cam)]
    deep = max(.05, sum(u * v for u, v in zip(d, f)))
    return .5 - sum(u * v for u, v in zip(d, up)) / deep / (2 * HIGH)


def _clear_of_words(S, acts, on, dist, angle, move, z1):
    """How far back and how high the camera looks, so that where it happens isn't under the caption."""
    keys = [(*p, t) for p, t in S.keys]
    for q in S.contacts:
        if q.get("end"):
            continue
        x, y = S.at(q["who"]) if q["who"] in S.cast else on[:2]
        tall = S.h(q["who"]) if q["who"] in S.cast else 1
        keys.append((*(q["at"] if q.get("at") else (x, y - .3, .32) if q["with"] == "seat" else (x, y - .42, 1.14 * tall)), q["t"]))
    keys += [(*p, S.n * .5) for p in S.faces]
    if acts and all(a.get("kept") for a in acts) and any(a["do"] == "land on" for a in acts):                   # still under the couch: the face is what there is to see
        keys = [(S.at(a["to"])[0], S.at(a["to"])[1] - .45, h, 0) for a in acts if a["do"] == "land on" and a["to"] in S.cast for h in (.12, .5)]
    if not keys or not acts:
        return dist, on[2]

    def off(d, z):                                                  # how far the worst one is inside the strip, or out of the picture
        c = [on[0], on[1], z]
        bad = max(0, .04 - _seen_at((on[0], on[1], z1), c, d, angle, 0, S.above)) * 2
        for x, y, h, t in keys:
            v = _seen_at((x, y, h), c, d, angle, .13 * min(1, t / S.n) if move == "push" else 0, S.above)
            bad += max(0, min(v - STRIP[0], STRIP[1] - v)) + 2 * max(0, v - .95)
        return bad
    best = min(((off(dist * more, on[2] + k * .03), abs(k) * .03 + (more - 1) * 2, dist * more, on[2] + k * .03) for more in (1, 1.08, 1.16, 1.25) for k in range(-20, 21)), key=lambda r: (round(r[0], 3), r[1]))
    return best[2], round(best[3], 3)


BY_HAND = {"set", "press", "try", "feel", "pat", "poke", "tap", "wipe", "rub", "scratch", "slap", "hide", "unfold", "snap", "pick up", "tear off", "give", "offer", "clutch", "pour"}      # what the hands do at the height of the chest: seen from the hips up


SPREADS = {"this big"}      # both arms out: as wide as they are tall


def _hands(S, acts):
    """The lowest point worth seeing when everything that happens is done by hands on something small, else None: then the legs are left out and the hands are twice as big."""
    new = [a for a in acts if not a.get("kept")]
    if not new or S.wall and any(a["do"] in ("open", "close", "slam") for a in new) or any(a["do"] not in BY_HAND for a in new) or S.floor or S.rides or S.shake:
        return None
    if any(t in SIZES and t not in ("thermostat", "door") and size(t)[2] > .75 for a in new for t in (a.get("what"), a.get("to")) if t):
        return None
    if any((c.get("beats") or {}).get("seat") or c["does"] in ("kneel", "sit", "sleep", "fall") or c.get("knelt") for c in S.cast.values()):
        return None
    marks = [p[2] for p, _ in S.keys] + [q["at"][2] for q in S.contacts if q.get("at")]
    low = min(marks) if marks else .8
    return max(.35, min(.78, low - .2)) if low > .45 else None


def _come_near(S, acts, place):
    """Nothing new happens to somebody who sits or lies there: the ones who stand by stand right by them, and everybody is big in the picture. On the couch and in the tub he was a small face at the edge while the others stood across the room (cartoon 33, shots 18 and 25)."""
    sits = [a["who"] for a in acts if a.get("who") in S.cast and a["do"] in ("sit", "lie") and (S.cast[a["who"]].get("beats") or {}).get("seat")]
    if not sits or S.wall or S.placed or place == "rooftop" or not all(a.get("kept") for a in acts):
        return
    seat, taken = S.cast[sits[0]]["beats"]["seat"], {}
    sx, gap = seat["at"][0], .95 if seat["kind"] == "tub" else .78
    for who, c in sorted(S.cast.items(), key=lambda q: abs(q[1]["at"][0] - sx)):
        if {"root", "seat"} & set(c.get("beats") or {}) or c.get("shift") or c.get("seat") or c["does"] in ("walk", "run", "sneak", "fall", "sleep", "kneel") or who in [a.get(k) for a in acts for k in ("who", "to")]:
            continue
        side = 1 if seat["kind"] == "tub" or c["at"][0] >= sx else -1      # the tub stands in the corner: nobody fits on its other side
        if seat["kind"] != "tub" and any(0 < (S.at(w)[0] - sx) * side < 1.3 and {"root", "seat"} & set(q.get("beats") or {}) for w, q in S.cast.items() if w not in (who, sits[0])):
            side = -side                                              # somebody has come up to him on that side: not behind their back
        want = gap + .08 * (S.h(who) > 1.04) + .56 * taken.get(side, 0)
        want = max([want] + [(S.at(w)[0] - sx) * side + .84 for w, q in S.cast.items() if w != who and q["does"] == "kneel" and 0 < (S.at(w)[0] - sx) * side < 1.6])      # not behind who is on their knees there (cartoon 70, shots 31 and 35)
        taken[side] = taken.get(side, 0) + 1
        if abs(c["at"][0] - sx) > want or taken[side] > 1:
            c["at"][0] = round(sx + side * want, 3)
        c["at"][1] = max(c["at"][1], .35 if seat["kind"] == "tub" else .3)      # as far from the camera as the seat: nearer, and seen from the side, they stood before the face


def _faces_us(S, shot, angle):
    """The side that shows the face of whoever does it: a long scene is seen from more than one side, and from one of them he was the back of a head (cartoon 72, shots 38 and 41)."""
    who = shot.get("doer")
    if who not in S.cast or who in S.rides or who in S.floor:
        return angle
    end = lambda w: (((S.cast[w].get("beats") or {}).get("root") or [[0, 0, 0, S.turn(w)]])[-1])[3]      # noqa: E731
    away = lambda w, a: abs((end(w) - a + 180) % 360 - 180)        # noqa: E731
    if away(who, angle) >= 80 and away(who, -angle) < min(80, away(who, angle) - 30) and (away(who, angle) >= 95 or all(away(w, -angle) < 95 for w in S.cast)):
        return -angle
    return angle


def _on_the_face(S, cam, shot, acts):
    """What one person does with their face alone is seen from near, and who only stands there is at the edge of it or out of the picture: he screamed in a wide room, buried to the neck (scoreboard 12, cartoon 38, shots 29 and 31)."""
    who = shot.get("by_face")
    if who not in S.cast or len(S.cast) < 2 or S.wall or who in S.rides or who in S.floor:
        return False
    if any(not a.get("kept") and who == a.get("who") for a in acts) or len((S.cast[who].get("beats") or {}).get("root") or []) > 1 or ((S.cast[who].get("beats") or {}).get("seat") or {}).get("flat"):
        return False
    (x, y), top = S.at(who), relations.top(S, who)
    seat = (S.cast[who].get("beats") or {}).get("seat") or {}
    if seat.get("kind") == "tub":                                   # only the head is over the rim
        x, y, top = seat["at"][0] + .12, seat["at"][1], seat["at"][2] + 1.12
    if re.match(r"(?:scream|yell|shout)", str(shot.get("deed") or ""), re.I):
        S.cast[who]["mood"] = "scream"
        S.cast[who].pop("then", None)
    near = [S.at(w)[0] - x for w in S.cast if w != who and abs(S.at(w)[0] - x) < 1.25]
    on = x - (.1 if near[0] > 0 else -.1) if len(near) == 1 else x      # a little away from the other one: half a face at the edge is a fault of its own
    cam.update(alone=who, shot="act", on=[round(on, 3), round(y, 3), round(top - .5, 3)], back=2.45, move="shake" if cam["move"] == "shake" else "push", to=None, side=0, past=None, level=0, angle=max(-12, min(12, cam["angle"])))
    return True


def _camera(S, order, shot, acts, place):
    """A camera that has all of the action in the picture and nothing in front of it. A plan's own close-up is kept when nothing is touched in the shot."""
    cam, fix = order["camera"], shot.get("fix") or {}
    if not S.above and any(((c.get("beats") or {}).get("seat") or {}).get("kind") == "tub" for c in S.cast.values()):
        S.above = 1.5 if any(a["do"] == "lay" for a in acts) else .8      # over the rim: from the side it was an empty white tub (scoreboards 1 and 2, cartoon 33)
    pts = [p for p in S.see if p]
    calm_all = acts and all(a.get("kept") for a in acts)
    if _on_the_face(S, cam, shot, acts):
        return
    down = [w for w in ((shot.get("must") or {}).get("people") or []) if ((S.cast.get(w) or {}).get("beats") or {}).get("seat")]
    if calm_all and down and len(S.cast) > 1 and cam.get("on") not in down and not S.wall:      # she beams down at him in the tub, and he has to be in it too (scoreboard 7, cartoon 33, shot 26)
        for w, c in S.cast.items():
            seat = (c.get("beats") or {}).get("seat")
            pts += [(seat["at"][0] - .3, seat["at"][1], 1.3), (seat["at"][0] + .5, seat["at"][1], .35)] if seat else [(*S.at(w), relations.top(S, w)), (*S.at(w), .7)]
    if not pts:                                                     # only things left from before: the planned camera, on the people
        if S.wall and cam["shot"] in ("wide", "far", "high", "top"):
            cam.update(shot="medium", angle=max(-12, min(12, cam["angle"])))
        from builder import stage
        if S.wall and len(S.cast) > 1 and isinstance(cam.get("on"), (list, tuple)) and cam["shot"] in ("medium", "two"):      # all of them, and not two halves of a body (scoreboard 12, cartoon 37, shot 19)
            cam.update(shot="two", move="push" if cam["move"] == "pan" else cam["move"], to=None, back=.9)
            cam["on"] = [cam["on"][0], cam["on"][1], 1.0]
            stage.all_of_them(order)
        return
    for who, c in S.cast.items():                                   # whoever walks into it is seen coming, from just inside the picture's edge
        rows = (c.get("beats") or {}).get("root") or []
        if rows and who not in S.rides and who not in S.floor:
            was, (x0, x1) = rows[0][1], (min(p[0] for p in pts), max(p[0] for p in pts))
            near = round(max(x0 - .3, min(x1 + .3, was)), 3)
            for r in rows:
                if r[1] != was:
                    break
                r[1] = near
            pts.append((near + (.12 if near == x1 else -.12 if near == x0 else 0), rows[0][2], 1.2))
    for who in {n for a in acts for n in (a.get("who"), a.get("to")) if n in S.cast}:      # with the head on
        b = S.cast[who].get("beats") or {}
        if not b.get("seat") and not S.cast[who].get("shift"):
            pts.append((*S.at(who), relations.top(S, who)))
    doer = shot.get("doer")
    if doer in S.cast and doer not in S.rides and doer not in S.floor and not (S.beats(doer) if "beats" in S.cast[doer] else {}).get("seat") and cam["shot"] not in ("thing", "screen"):      # who the shot is about is in it from the knees up, whatever thing is looked at: she held the key up and only her head was left, at the bottom (scoreboard 7, cartoon 37, shot 6; 38, shot 25)
        dx, dy = S.at(doer)
        wide = .78 if {S.cast[doer]["does"], (S.cast[doer].get("next") or [None])[0]} & SPREADS else 0
        pts += [(dx, dy, relations.top(S, doer) + .1), (dx, dy, .1 if "kneel" in (S.cast[doer]["does"], S.cast[doer].get("was"), (S.cast[doer].get("next") or [None])[0]) else .62), *([(dx - wide, dy, 1.3), (dx + wide, dy, 1.3)] if wide else [])]
    must = (shot.get("must") or {}).get("people", [])
    low = _hands(S, acts)
    if low:
        pts = [(p[0], p[1], max(p[2], low)) for p in pts]
    if place != "rooftop" and not S.placed:
        x0, x1, sides = min(p[0] for p in pts), max(p[0] for p in pts), {}
        who_acts = [S.at(w)[0] for w in {a.get(k) for a in acts for k in ("who", "to")} | {str(a.get("aims_at") or "")[3:] for a in acts} if w in S.cast] or [(x0 + x1) / 2]
        who_acts += [q["at"][0] for q in S.contacts if q.get("at") and q.get("who") in S.cast and q["at"][1] > min(p[1] for p in pts) + .3]      # and what they do it to, further back: he stood right before the sign she sticks on the couch (cartoon 70, shot 4)
        near0, near1, busy = min(who_acts), max(who_acts), any(not a.get("kept") for a in acts)
        for who, c in S.cast.items():                               # who has to be seen with them comes near enough to be big in the same picture
            still = "beats" not in c and not c.get("shift") and not c.get("seat") and c["does"] not in ("walk", "run", "sneak") and who not in (getattr(S, "asked", None), shot.get("buried"), *getattr(S, "apart", ()))
            front = busy and still and not S.wall and x0 - .35 < c["at"][0] < x1 + .35 and c["at"][1] < min(p[1] for p in pts) + .1 and who not in [a.get(k) for a in acts for k in ("who", "to")]      # with their back to us, right before what happens (cartoon 33, shot 16)
            watches = who not in [a.get(k) for a in acts for k in ("who", "to")] and (who in must or shot.get("big") and len(S.cast) < 4)
            if front or busy and watches and still and not S.wall and (c["at"][0] < near0 - .8 or c["at"][0] > near1 + .8) or who in must and still and S.wall and (c["at"][0] < x0 - .75 or c["at"][0] > x1 + .75):
                side = -1 if c["at"][0] < (x0 + x1) / 2 else 1
                side = -side if side in sides and -side not in sides else side      # one on each side, never two on the same spot
                sides[side] = sides.get(side, 0) + 1
                c["at"][0] = round((x0 if side < 0 else x1) + side * .42 * sides[side], 3) if S.wall or front and not watches else round((near0 if side < 0 else near1) + side * max(.7 + .08 * (S.h(who) > 1.04), _arm(S, who)) * sides[side], 3)
                c["at"][1] = round(max(c["at"][1], min(p[1] for p in pts) + .15 * sides[side]), 3) if not S.wall else c["at"][1]      # a step behind what happens
                while any(w != who and abs(S.at(w)[0] - c["at"][0]) < .45 and abs(S.at(w)[1] - c["at"][1]) < .45 for w in S.cast) and abs(c["at"][0]) < 2.4:      # and not inside somebody who stands there (cartoon 33, shot 34)
                    c["at"][0] = round(c["at"][0] + side * .15, 3)
    _come_near(S, acts, place)
    _off_what_comes_down(S, acts)
    if S.wall and S.wall["kind"] in ("door", "window") and acts:   # who does something at a door isn't behind somebody who only stands there (cartoon 37, shot 15)
        doers = [S.at(a["who"]) for a in acts if a.get("who") in S.cast and not a.get("kept")]
        if doers:
            dx, dy = doers[0]
            side, free = -1 if dx > S.wall["x"] else 1, [w for w, c in S.cast.items() if not {"root", "seat"} & set(c.get("beats") or {}) and w not in [a.get(k) for a in acts for k in ("who", "to")]]
            if any(S.cast[w]["at"][1] < dy + .1 and min(dx, S.wall["x"]) - .55 < S.cast[w]["at"][0] < max(dx, S.wall["x"]) + .55 for w in free):
                for n, w in enumerate(sorted(free, key=lambda w: (S.cast[w]["at"][0] - S.wall["x"]) * side)):      # side by side on the other side of the door, each a little further back
                    S.cast[w]["at"] = [round(S.wall["x"] + side * (.62 + .46 * n), 3), round(-.3 + .32 * n, 3)]
    calm = any(a.get("who") in S.cast for a in acts) and all(a.get("kept") for a in acts) and cam["shot"] not in ("close", "face", "thing") and place != "rooftop"      # nothing new happens: everybody the plan put there is in it (cartoon 38, shot 43)
    others = [((*S.at(w), 1.5), w in must or calm and min(abs(S.at(w)[0] - S.at(a["who"])[0]) for a in acts if a.get("who") in S.cast) <= 1.5) for w in S.cast if (w not in [a.get("who") for a in acts] and w not in [a.get("to") for a in acts])]
    xs = [p[0] for p in pts]
    for p, asked_for in others:                                     # somebody who watches is in it when they're near
        if (shot.get("big") and not low or asked_for) and len(S.cast) < 4 or min(xs) - .6 < p[0] < max(xs) + .6:      # and always in a big joke: it's between them
            xs += [p[0] - .3, p[0] + .3] if calm else [p[0]]
    x0, x1, y0 = min(xs), max(xs), min(p[1] for p in pts)
    z0, z1 = min(p[2] for p in pts) if place == "rooftop" else max(0, min(p[2] for p in pts)), max(p[2] for p in pts)
    dist = max((x1 - x0) / 2 + .24, .5) / WIDE
    dist = max(dist, ((z1 - z0) / 2 + .16) / HIGH, 1.45 if low else 1.65 if cam["shot"] in ("close", "face") else 1.9) * fix.get("back", 1)      # planned near: as near as all of it fits
    if acts and all(a.get("kept") for a in acts) and cam["shot"] in ("close", "face"):
        dist *= .72                                                 # nobody moves: near enough for the face
        z0 = z1 - (.5 if not S.faces else min(z1 - z0, 1.35))
    angle = cam["angle"] if abs(cam["angle"]) <= 24 else 24 * (1 if cam["angle"] > 0 else -1)
    if S.wall:
        angle = max(-14, min(14, angle))
    if shot.get("view") and not S.wall and abs(angle) < 24:        # a long scene in one place is seen from more than one side (make.sides)
        angle = shot["view"]
    if S.cast and not S.wall and len(S.cast) > 1 and not fix.get("turn") and not getattr(S, "square", False):
        angle = _faces_us(S, shot, angle)
    if getattr(S, "aslant", False):                                 # he goes at the door away from us: from in front he only stepped on the spot (scoreboard 16, cartoon 37, shot 2)
        angle = 64 if S.turn(next(iter(S.cast))) >= 0 else -64
    if fix.get("turn"):
        angle = fix["turn"] if not S.wall or len(S.cast) < 2 else max(-14, min(14, fix["turn"]))      # beside a wall whoever is on that side would stand in front of the other one (story 49)
    if getattr(S, "square", False) and not fix.get("turn"):
        angle = max(-6, min(6, angle))
    does = next((a for a in acts if not a.get("kept") and a.get("who") in S.cast and a.get("to") in S.cast and a["to"] != a["who"]), None)
    if does and not S.wall and not fix.get("turn"):                 # between two who face each other the camera is square on: from the side one of them was the back of a head (cartoon 33, shots 24 and 38)
        yaw = (((S.cast[does["who"]].get("beats") or {}).get("root") or [[0, 0, 0, S.turn(does["who"])]])[-1])[3]
        if 35 < abs(yaw) < 100 and does["do"] in ("offer", "give", "pat"):
            angle = max(-5, min(5, angle))
    if calm and len(S.cast) > 1:                                    # from the side whoever is nearer to us would be cut off
        angle = max(-8, min(8, angle))
    if any(a.get("slides") for a in acts) and not fix.get("turn"):  # from in front he was a head and two hands (scoreboard 4, cartoon 38, shot 22)
        angle = 46
        dist = max(dist, 3.4)
    move = "shake" if S.shake else cam["move"] if cam["move"] in ("still", "push", "arc") else "push"
    if move == "arc":
        move = "still"
    on = [round((x0 + x1) / 2, 3), round(y0 + .1 if not S.wall else (y0 + WALL_Y) / 2, 3), round((z0 + z1) / 2 - .05, 3)]
    if S.wall or on[1] > .4:                                        # the wall is further back than the people in front of it
        dist += .15
    if relations.inside(place) and dist * math.cos(math.radians(angle)) - on[1] > 3.2:      # so far back that it stands in front of the room: never behind one of its side walls
        left, right = (math.degrees(math.asin(max(-1, min(1, (x - on[0]) / dist)))) for x in SIDE_WALLS)
        angle = round(max(left, min(right, angle)), 1)
    if relations.inside(place) and not SIDE_WALLS[0] - .65 < on[0] + dist * math.sin(math.radians(angle)) < SIDE_WALLS[1] + .05:      # beside the fridge in the corner it stood outside the kitchen
        side = SIDE_WALLS[1] if angle > 0 else SIDE_WALLS[0] - .6
        angle = round(math.degrees(math.asin(max(-1, min(1, (side - on[0]) / dist)))), 1)
    dist, on[2] = _clear_of_words(S, acts, on, dist, angle, move, z1)
    if fix.get("lift"):                                             # measured in the rehearsal: it's still under the caption
        on[2] = round(on[2] - max(-.14, min(.14, fix["lift"])) * dist * 2 * HIGH, 3)
    order["camera"] = {"shot": "act", "move": move, "on": on, "angle": angle, "back": round(min(6.2, dist * (1.07 if move == "push" else 1)), 3), "side": fix.get("slide", 0), "past": None, "to": None, "level": 0, "hand": 0, "over": cam.get("over", 0), "up": 0, **({"above": S.above} if S.above else {})}
    x, shown = on[0], set((shot.get("must") or {}).get("things") or [])      # what stands between the camera and the action goes, but not the note on the coffee table that the words are about (scoreboard 5, cartoon 33, shot 9)
    order["props"] = [p for p in order["props"] if p.get("behind") or p["kind"] in shown and p["kind"] in SIZES and .3 < p["at"][2] < .9 and size(p["kind"])[2] < .6 or p.get("face") or p.get("wear") or p["kind"] in ("flood", "papers", "ducks", "smoke", "fire", "stain", "splash", "jet", "hole", "mosquito") or p.get("ring") or p.get("comes") or p["kind"] in SIZES and p["at"][2] < .6 and size(p["kind"])[2] * p.get("size", 1) < .6 or not (p["at"][1] < y0 - .1 and abs(p["at"][0] - x) < (x1 - x0) / 2 + .3)]


# ------------------------------------------------------------------------------------------ in words, and checked
OWN_ACTS = {"up": "holds a hand up with the finger or fingers shown", "high": "holds up high what is in the hand", "wave": "waves", "palm": "holds out an open palm", "stop": "holds up a flat hand: stop", "thumb": "holds out a thumb",
            "finger": "holds out a finger", "me": "points at themselves", "at": "points straight at the other one", "shrug": "shrugs"}


def plan(shot):
    """[{"before", "action", "after"}] in plain words: what a viewer has to see in this shot."""
    out = []
    for a in shot.get("action") or []:
        if a["do"] in relations.VERBS:
            seen, after = relations.done(a)
            out.append({"still": relations.still(a)} if a.get("kept") else {"action": seen, "after": after})
            continue
        if a.get("kept"):
            out.append({"still": f"{a['to']} is still under the {a['what']}" if a["do"] == "land on" else f"{a['who']} is still {'leaning out of' if a['do'] == 'lean out' else 'stuck in' if a['do'] == 'get stuck' else 'in' if a['to'] == 'bathtub' else 'on'} the {a['to']}"})
            continue
        if a.get("own") in OWN_ACTS:                                 # a finger held up was told to whoever looked at the picture as "taps their own chest", and then it was missing (cartoons 72 to 74)
            line = f"{a['who']} {OWN_ACTS[a['own']]}"
            out.append({"action": line, "after": line})
            continue
        said, was, what, to = moves.verb(a["do"])[1], a.get("from") or {}, a.get("what"), a.get("to")
        first = was.get(what) or was.get(to) or {}
        before = f"{first['kind']} " + (f"in {first['held']}'s hand" if first.get("held") else f"on the {first['on']}" if first.get("on") else first.get("state", "whole")) if first else ""
        the = lambda k: k if k in ("gus", "wife", "neighbor", "cop", "worker", "mailman", "boss", "brother", "astronaut") else f"the {k}"      # noqa: E731
        line = f"{a['who'] or the(what or to)} {said}" + (f" {the(what)}" if what and a["who"] else "") + (f" {'to' if a['do'] in ('give', 'offer') else 'in' if a['do'] == 'lay' else 'on' if a['do'] in ('attach', 'put', 'pour') else 'at' if a['do'] == 'throw' else ''} {the(to) + ("'s foot" if a["do"] == "run over" else "")}" if to and (a["who"] or what) else "")
        line = " ".join(line.split()) + (f" with the {a['with']}" if a.get("with") else "")
        after = {"attach": f"the {what} stays on {the(to or '')}", "pick up": f"{a['who']} holds the {what}", "tear off": f"{a['who']} holds the {what}", "give": f"{to} holds the {what}", "smash": f"the {to} is broken", "explode": f"the {to} is destroyed",
                 "open": f"the {to} is open", "try": f"the {to} is still shut", "set": f"the {to} shows {a.get('text') or 'another number'}", "offer": f"{a['who']} holds the {what} out to {to}", "clutch": f"{a['who']} hugs the {what}", "unfold": f"the {what} is open" + (f" and says {a['text']}" if a.get("text") else ""), "lay": f"{to} lies in the {what}", "plant": "the sign stands in the ground by itself" + (f" and says {a['text']}" if a.get("text") else ""), "eat": f"the {what} is eaten" if what in perform.FOOD else f"the {what} is empty", "stroke": f"{a['who']} is on their knees, both palms on the floor", "kick": f"the {to} flies open" if to == "door" and "open" in (a["ends"] or "") else "", "close": f"the {to} is shut", "slam": f"the {to} is shut", "sit": f"{a['who']} sits", "lie": f"{a['who']} lies in it", "get stuck": f"{a['who']} is stuck halfway",
                 "throw": f"the {what} hits {the(to or '')}", "put": f"the {what} lies there", "drop": f"the {what} lies on the floor", "hide": f"the {what} is gone, under {a['who']}'s clothes", "snap": f"half of the {what} in each hand", "run over": f"the wheel stands on {to}'s foot and {to} screams", "land on": f"{to} lies under the {what}, only head and arms out",
                 "jump off": f"{a['who']} lies flat on the lawn below", "break through": "the door lies flat on the floor and they are in the room", "hide behind": f"{a['who']} is behind the {to}, only the shoes or the top of the head show", "open fridge": "the fridge stands open", "fall onto": f"{a['who']} lies where the {to} was", "fall past": f"{a['who']} is gone below the window", "drive through": f"there is a big hole in the wall and {the(what or a['who'] or 'it')} is in the middle of it", "pile on": f"{to} lies at the bottom of the heap with the others on top",
                 "kiss": f"{a['who']}'s lips are on {the(to or '')}", "lean out": f"{a['who']} is seen in the window"}.get(a["do"]) or a["ends"] or (moves.get(a["do"]) or {}).get("after") or f"{the(to or '')} reacts"
        if a["do"] == "lay":
            line = f"{a['who']} lays {to} into the {what}"
        if a.get("part") or to and to == a["who"]:                  # whose body, and where on it
            where = ("their own " if to == a["who"] else f"{to}'s ") + (a.get("part") or "body")
            line, after = f"{a['who']} {said}" + (f" the {what} over" if a["do"] == "pour" else f" the {what} on" if what else "") + f" {where}", "they are soaked" if a["do"] == "pour" else after if to != a["who"] else f"{a['who']}'s hand is on {where}"
        if a["do"] == "put" and to in stage_people():
            line, after = f"{a['who']} puts the {what} on {to}'s head", f"{to} wears the {what} on the head"
        out.append({**({"before": before} if before else {}), "action": line, "after": after, **({"steps": s} if (s := perform.steps(a, {"before": before, "action": line, "after": after})) else {})})
    return out


def timed(acts, words, start, bare):
    """The actions with "at": the second in the shot on which their word is said. words = [(when, word)]."""
    out = []
    for a in acts:
        want = bare(a["word"].split()[-1]) if (a.get("word") or "").split() else ""
        at = next((t - start for t, w in words if want and bare(w) == want), None)
        out.append(dict(a, at=round(max(.1, at), 2)) if at is not None else a)
    return out


def moments(shot):
    """When to look at a shot with an action, as shares of it: before, when it's touched, and how it ends. None without one."""
    if not [a for a in shot.get("action") or [] if not a.get("kept")]:
        return None
    return [.12, .5, .92]


GLASS = ("tv", "vase", "bottle", "glass", "window", "phone", "clock")


def heard(shot):
    """[(second, noise)]: what the actions of a timed shot sound like, on the moment they land."""
    if not [a for a in shot.get("action") or [] if not a.get("kept")]:
        return []
    from builder import stage
    order, out = stage.order(shot, shot["place"], shot["night"], shot["seconds"], "", seed=0), []
    for o in order.get("objects") or []:
        for e in o["events"]:
            noise = {"break": "glass break" if o["kind"] in GLASS else "crash", "tip": "crash", "pour": "splash", "down": "crash"}.get(e["do"]) or ("door slam" if e.get("slam") else "door creak" if e["do"] == "open" else None)
            if noise and not (e["do"] == "tip" and any(q["do"] == "break" for q in o["events"])):
                out.append((e["t"] + (e.get("secs") or 0 if e.get("slam") else .25 if e["do"] == "pour" else 0), noise))
    out += [(b["t"], "crash" if b.get("dust") else "explosion") for b in order.get("blasts") or []]
    lands = {c["what"]: c["t"] for c in order.get("contacts") or [] if not c.get("own")}
    for a in shot["action"]:
        t = lands.get(a["to"] if a["do"] == "put" and a["to"] in stage._people() else a["what"] or a["to"])
        if a["do"] == "pile on":
            t = min((c["t"] for c in order["contacts"] if c.get("own") and not c.get("end")), default=None)
        noise = {"attach": "slap", "tear off": "paper rip", "hit": "pan clang" if a.get("with") == "pan" else "slap", "kick": "punch", "push": "punch", "snap": "crash", "drop": "body fall" if size(a["what"] or "phone")[2] > .5 else "pop", "land on": "crash", "run over": "crash", "kiss": "pop", "pile on": "body fall", "put": "pop" if a["to"] in stage._people() else None, "slap": "slap"}.get(a["do"])
        if t is not None and noise and not a.get("kept"):
            out.append((t, noise))
    out += [(c["next"][1] + .4, "body fall") for c in order["cast"] if (c.get("next") or [""])[0] == "fall"]
    return sorted((round(t, 2), k) for t, k in out)


# asked about every action in the finished video (check.py); a no to one of MUST means the shot is planned and drawn again
QUESTIONS = ("Is the right character performing the action?", "Is the right thing or person being acted on?", "Is the movement itself visible: does a body really do it, from its start to its end?", "Does the character, and whoever it happens to, react the way it deserves?",
             "Is the contact visible: hand, foot or body really on the thing or person?", "Does the thing or person respond as it should (it moves, opens, breaks, gets wet)?", "Does the action reach its result, clearly seen?",
             "Does what comes after keep the result (same place, same things, in the state they were left)?", "Is it the action the words tell, not another one in its place?", "Would somebody who can't hear the words understand it?")
MUST = (1, 2, 3, 5, 7, 9)
KINDS = (("missing action", (3,)), ("incorrect action", (9,)), ("incomplete action", (7,)), ("incorrect character", (1,)), ("incorrect physical interaction", (2, 5, 6)), ("no fitting reaction", (4,)), ("state not kept", (8,)), ("minor imperfection", (10,)))


def kind_of(no, fault=""):
    """What sort of failure the answers amount to: a picture without the action is another matter than one that shows it badly."""
    if not no:
        return "poor camera framing" if fault == "camera" else ""
    if fault == "camera" and 9 not in no and 1 not in no:           # it happens, only it can't be seen
        return "poor camera framing"
    return next((name for name, those in KINDS if set(those) & set(no)), "minor imperfection")


def judge(rows):
    """[(what's wrong, how bad 0-1)] from what a rehearsal measured (blender_worker.touching)."""
    out = []
    for r in rows or []:
        if r.get("rel"):
            out += relations.judge(r)
        if not r.get("own") and r["gap"] > GAP:
            out.append((f"{r['who']}'s {'foot' if r['with'] == 'foot' else 'hand'} doesn't reach the {r['what']} ({r['gap'] * 100:.0f} cm away)", 1.0))
        if r.get("end"):                                            # at the end their face has to be there, whatever is in front of the rest
            if not r["in"]:
                out.append((f"{r['who']} is out of the picture when it's over", .9))
            continue
        if r.get("jolt") is not None and r["jolt"] < JOLT:
            out.append((f"{r['what']} hardly moves when {r['who']} touches them", .5))
        if not r["in"]:
            out.append((f"{r['who']} and the {r['what']} are out of the picture when it happens", 1.0))
        elif not r["free"] and r.get("what") != "hole":             # whoever is in a hole is in front of it themselves
            out.append((f"the {r['what']} is hidden when {r['who']} touches it", .8))
        elif not r.get("own") and STRIP[0] + .01 < r.get("row", 0) < STRIP[1] - .01:
            out.append((f"the caption covers it when {r['who']} touches the {r['what']}", .45))
        elif r["size"] < SMALL:
            out.append((f"it's too small to see what {r['who']} does with the {r['what']}", .5))
    return out
