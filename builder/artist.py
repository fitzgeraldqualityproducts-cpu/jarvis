"""Teaches the cartoon maker to draw what it has never drawn before (Connor, 2026-12-25: "make the cartoon maker automatically learn how to draw new
scenes that it hasnt seen before").

Where a wish comes from:
    the story      the shot planner may ask for something that isn't on the lists ("new", see INVITE)
    the last check the list of shots and errors names what the kit couldn't draw ("missing", see check.py)
    common things  COMMON, what stories need most, on a day without other wishes
    old videos     catch_up() reads the errors of the videos made before this existed, once
How it's learned, learn(): Claude writes a RECIPE (shapes, colours, joints: plain numbers, never program code) -> clean() keeps only what the drawing step
knows and what fits -> Blender draws a few test pictures -> Claude looks at them without mercy -> one better try -> 7 out of 10 or it isn't used.
What passed is on the writer's lists from then on, for every later cartoon. What went wrong is told to the next recipe.

It lives in builder.db (table drawings), the test pictures in studio_data/builder/drawings. 2 to 4 Claude calls for up to MOST new drawings together, inside
the cartoon's own daily limit, and only when enough of it is left to finish the video."""
import json
import math
import re
import time
import unicodedata
from contextlib import contextmanager

from builder import ask, blender, data_dir, db, moves, options, stock

KINDS = ("thing", "place", "person", "action", "touch")
PASS = 7                        # a drawing under this isn't used
MOST = 3                        # new drawings learned together
TRIES = 2                       # times it's tried (each with one better try) before it's given up
CALLS = 2                       # the least it takes: a recipe and a look at it
FINISHES = ("matte", "plastic", "metal", "glass", "glow")
SHAPES = ("box", "ball", "tube", "turned", "hose", "text", "thing")
STYLES = ("mop", "bun", "curlers", "cap", "helmet", "beard", "side", "bald")
LIMITS = {"thing": (4.0, 45), "place": (30.0, 80), "person": (1.0, 16)}      # how far from the middle, how many parts
BIGGER, SMALLEST = 1.5, .16      # a thing is drawn at most this much bigger than in real life, but never shorter than this (metres)
PIECES = 220                    # shapes in one drawing, repeats counted
W, H = 288, 512
NEVER = "This can't be shown: "     # how the note of a wish starts that isn't tried again
TRYING = {}                     # (kind, name) -> recipe, while test pictures of it are drawn

# What funny everyday stories need most and the kit doesn't have, the most useful first. On a day without wishes from a story, practice() takes the next ones (Connor, 2026-12-25).
COMMON = [{"kind": k, "name": n, "look": look} for k, n, look in (
    ("touch", "grab by the collar", "grabs a person's shirt with both hands right under the chin and pulls them close"), ("action", "slip", "one foot shoots up forwards, both arms windmill, the body tips back"),
    ("touch", "wrestle", "holds on to a thing or a person with both arms and tugs it left and right with the whole body"), ("thing", "blanket", "a big folded blanket, thick and soft"),
    ("touch", "paint", "paints a wall or thing with a brush, long strokes up and down"), ("action", "faint", "back of the hand to the forehead, sways, the knees give way"),
    ("thing", "suitcase", "a big travel suitcase with a handle and two straps"), ("touch", "sniff", "bends down to a thing or person with the nose close to it, one hand on it, twice"),
    ("place", "garage", "a home garage: workbench with tools on the wall, shelves with boxes, a big rolling door at the back"),
    ("touch", "comb", "combs a person's or a pet's hair with one hand, long strokes from the top down"), ("thing", "trash can", "a round metal trash can with a lid and two handles"),
    ("action", "flex", "both arms up and bent, showing the muscles, first one side, then the other"), ("thing", "shovel", "a garden shovel with a wooden handle, held in one hand"),
    ("place", "restaurant", "a small restaurant: tables with white cloths at the back, a counter, lamps, a menu board"), ("touch", "tie up", "both hands go round and round a person or thing with a rope and pull it tight"),
    ("thing", "washing machine", "a white front-loading washing machine with a round glass door and knobs"), ("action", "salute", "stands very straight, right hand to the forehead, then sharply down"),
    ("thing", "shopping cart", "a metal supermarket cart with a handle and four wheels"), ("place", "backyard", "a garden behind a house: fence, a tree, a shed, a barbecue, flower beds"),
    ("touch", "measure", "stretches both hands apart along a thing or person, from one side to the other, twice"), ("thing", "lawn mower", "a red push lawn mower with a long handle, four wheels"),
    ("place", "hospital room", "a hospital room: a bed with rails at the back, a monitor on a stand, a curtain, a big red cross on the wall"), ("thing", "mop", "a mop with a long handle and white strands, held in one hand"))]

INVITE = """
SOMETHING NEW: you aren't stuck with these lists. Whenever the story needs a place, person, thing or action that is NOT on them, use it: Jarvis then learns to
draw it. Up to three new ones a story, new places and people first. Each has to be buildable from simple solid shapes (a treadmill, a barber shop, a clown, mopping the floor): no
writing longer than 12 letters, nothing see-through or liquid, no real brand or person, and no action that needs two bodies wound together. What the lists already have, or nearly have, isn't new."""             # Connor, 2026-12-25: "add new people or places whenever so that script writing isnt limited"

NEW_JSON = """"new": [{"kind": "thing|place|person|action|touch (an action in which hands touch a person or thing, used in \"action\" with \"to\")", "name": "1-3 plain lowercase words, written exactly like that in the shots too", "look": "what it is and looks like in one or two sentences; for an action or touch what the body and hands do"}]"""

RECIPE_PROMPT = """You build drawings for a 3D cartoon (simple, round, colourful shapes, like a good vinyl toy). Write a recipe for each of these:
{wanted}

A recipe is only numbers and names. Metres; x = right, y = away from the camera, z = up; the camera looks from the front (from -y). People are 1.7 tall: hips .75, shoulders
1.35, eyes 1.5, a hand is .12 wide. rot = [x, y, z] in degrees. Make it recognisable in one second at the size of a phone screen: get the outline right first, exaggerate
what makes it THAT thing, big parts before small ones, 3-5 clear colours that differ in brightness. Parts touch or overlap; nothing floats.

PARTS, every one with "shape", "at" [x, y, z] (its centre), "color" "#hex", "finish" ({finishes}), and optionally "rot":
- box: "size" [w, d, h], "round" (edge radius .005-.1)        - ball: "size" [rx, ry, rz], the radii
- tube: "r", "h", "r2" (top radius: a cone when it differs); stands upright, rot [0, 90, 0] lays it along x, [90, 0, 0] along y
- turned: "profile" [[radius, height], ...] from the bottom up, turned around z, for bottles, bowls, bells (at = its foot; ends closed)
- hose: "points" [[x, y, z], ...] (3 or more, relative to at), "r"
- text: "words" (12 letters at most; "*" = whatever the shot wants written there), "size" = letter height; faces the camera, just in front of a surface
- thing: "name" = one of the drawings that exist, whole: {things}, tree
"repeat": {{"n": 2-30, "step": [x, y, z]}} puts the same part again and again (planks, rows of seats). "tint": true = this part takes the colour a shot asks for.
Moving parts: "groups": {{"blades": {{"at": [the point it turns around], "move": {{"what": "spin|swing|bob", "axis": "x|y|z", "by": degrees (spin: per "every"; swing: to each side) or
metres (bob), "every": seconds}}}}}} and "in": "blades" on its parts (their "at" stays measured from the whole drawing's middle).

thing: {{"long": how long its longest side is in REAL life, in metres (a tv remote .18, a tv 1.2, a door 2.1), and build it at most half as big again, "parts", "groups", "held": true when it's carried in one hand (then "grip": [x, y, z] where the hand holds it), "stand": [x, y, z] ONLY when people stand on it (a stage, a
treadmill): where their feet are, "facing": "left|right" when one walks on it that way, "use": what people can do with it, so it can be joined to them later:
{{"sit": [x, y, z] the middle of the seat, on its top, when one sits on it, "wear": {{"on": "head|body"}} when it's put on, "around": true when somebody fits inside it (a barrel, a hole)}}, leave out what it can't, "stays": true when it stays in the room until somebody takes it away}}. It stands on z = 0, its middle at x = y = 0, its front to -y.
place: {{"inside": true|false, "floor": "#hex", "wall": "#hex" (inside), "boards": "wood|tiles|", "window": true|false, "parts", "groups", "spots": {{"name": [x, y, z]}} (2-5 useful
extra ones: z 0 to stand there, or the height of a table top)}}. Inside is a room: side walls at x -2.6 and 3.2, back wall at y 2, ceiling at 3; floor, walls and light are there already. Outside is open ground under a sky. People act
around x -1 to 1, y -1 to .4, so keep that free, and nothing taller than a kerb nearer to the camera than y -1. What makes the place clear goes along the back (y .8 to 1.9; outside y 1 to 14) and to the
sides, tall enough to be seen behind people: things above 1.2 and up to 2.6 count most.
person: {{"skin", "top", "legs", "shoes", "hair": "#hex", "style": one of {styles}, "height": .8-1.15, "belly": .8-1.3, "parts": what they wear, each with "on": "head" (from the
neck's top: chin 0, nose [0, -.24, .16], eyes [±.075, -.18, .26], ears x ±.2, top of the head .45; a hat has radius about .23) or "body" (from the belt: chest z .3 at y -.22, shoulders z .5, back y .2)}}.
action: {{"loop": seconds one round takes (0 = done once, then held), "with": the thing it needs in the right hand, or empty, "poses": [{{"at": seconds, "left_arm": {{"forward": 0 hangs, 90 straight ahead, 180 straight up;
"out": 0-170 sideways; "bend": elbow 0-140 forward; "fold": elbow 0-140 inwards across the body}}, "right_arm", "left_leg": {{"forward", "out", "bend": knee}}, "right_leg", "body": {{"lean": forward,
"tilt": sideways, "twist"}}, "head": {{"nod": down, "tilt", "turn"}}, "whole": {{"jump": metres up, "side": metres, "spin": degrees}}}}]}}. Degrees. A pose may leave out what stays as it was. 3 to 8 poses; in a loop the
last one flows into the first. Feet find the floor by themselves. The body stays upright. Make it big: small angles can't be seen. The teller faces the camera, so a move sideways reads better than one towards it.
touch: an action in which hands really touch a person or a thing. {{"said": "scrubs" (he scrubs the car), "after": how it ends, under 10 words, "to": "person|thing|any", "with": the thing it needs in the hand, or empty, "words": 3-9, how many spoken words it takes to
see it (4 a second), "steps": [{{"secs": how long it takes to get there, "right": where that hand goes, "left", "lean": degrees forward -25 to 50, "step": metres closer (+) or back (-), "now": {touches}}}], "again": [first, last]: these steps (counted from 0) repeat while there's time}}. 2 to 8 steps; leave out what stays as it was.
A hand goes to {{"on": [along, high, off]}} = on the one it's done to: along -1 the side next to whoever does it, 0 the front, 1 the far side; high 0 the feet, 1 the top; off = metres in front of it, 0 = touching, at least one step has 0 | {{"me": [side, forward, up]}} = in front of their
own body, in metres, up from the floor (shoulders 1.35; side .25 = the hand's own side) | "free". They stand beside it already, seen from the side; along -1 to 0 is where hands can be seen. Arms are .55 long, so both hands stay near each other; they bend their knees by themselves for something low. "try": the one thing that shows this move best in the test pictures, when it's done to a
thing: {touchable}. "with" is one of the things that can be held: {holds}, or something learned. Example, knocking: {knock}
Hands are all a touch has: nobody is lifted, carried, climbed on, stepped on or bitten, nobody goes through a window or up a ladder, nothing burns or opens. And an action is one body, alone, with at most the thing in its hand. When
that can't show a wish so that a stranger names it, don't build something else: give only {{"kind", "name", "cannot": "why, under 15 words"}} for it.
{lessons}{before}
JSON: {{"drawings": [{{"kind", "name": exactly as given, "about": "for the writer's list, under 14 words: what it is", ...the recipe's own fields}}]}}

An example of the format, not of the size (yours has more parts):
{{"drawings": [{{"kind": "thing", "name": "beach ball", "about": "big striped beach ball", "held": false, "stays": false, "parts": [{{"shape": "ball", "at": [0, 0, .3], "size": [.3, .3, .3], "color":
"#f6f3ea", "finish": "plastic", "tint": true}}, {{"shape": "tube", "at": [0, 0, .3], "r": .303, "h": .09, "color": "#e2574c", "finish": "plastic"}}]}}, {{"kind": "action", "name": "flap", "about": "flaps both arms like a bird",
"loop": .5, "with": "", "poses": [{{"at": 0, "left_arm": {{"out": 130, "bend": 10}}, "right_arm": {{"out": 130, "bend": 10}}}}, {{"at": .25, "left_arm": {{"out": 40}}, "right_arm": {{"out": 40}}, "whole": {{"jump": .08}}}}]}}]}}"""

LOOK_PROMPT = """These are test pictures of new drawings for a simple 3D cartoon, one row for each: {rows}.

For each row, first forget what it should be: what would a stranger say this is, in one second on a phone? Then compare it with what was wanted:
{wanted}
Score 1-10. 8 = a stranger names it at once and it looks finished; 7 = clear, small flaws; 5 = could be something else; 3 = a pile of shapes. A row of an action or a touch shows moments of one move, left to right; for a touch the hands have to get to the other person or the thing and really be on it. Be strict: what
passes is used in every cartoon from now on. Parts that float, stick through each other or through a person, hide a face, or a place that could be any place: under 7.
SIZE: compare every thing with the person next to it (1.7 m tall). A bit bigger than real is fine; something for one hand that is as long as an arm, or a thing so big that only a piece of it is seen next to a person and
nobody could say what it is, gets 5 at most: say in "wrong" how long it should be.
"wrong": what to change, concretely (which part, where it should be, how big), the worst first, at most 4.

JSON: {{"drawings": [{{"row": number, "seen": "what a stranger would say", "score": 1-10, "wrong": []}}]}}"""

CATCH_UP_PROMPT = """A 3D cartoon maker keeps a list of the errors in its finished videos. Find out what it should learn to draw next.

IT CAN DRAW, and nothing else: {names}

THE ERRORS (video, shot, the words of the shot, what was wrong):
{errors}

Most errors are about framing or planning: leave those alone. Pick up to {most} things, places, people or actions that aren't on the list, that would have made the most of these shots right, and that will be handy in many other
funny everyday stories too. They have to be buildable from simple solid shapes. None is fine.

JSON: {{{new}}}"""


# ------------------------------------------------------------------------------------------ what's known
def on():
    return bool(options.all()["learn_new"])


def bare(name):
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", "".join(q for q in unicodedata.normalize("NFKD", str(name or "").lower()) if not unicodedata.combining(q))).split())[:24].strip()


def _rows(kind, states):
    """The learned drawings, without those that a built-in one of the same name has replaced since."""
    built = _built_in(kind)
    return [r for r in db.q(f"SELECT * FROM drawings WHERE kind=? AND recipe IS NOT NULL AND state IN ({','.join('?' * len(states))}) ORDER BY id", kind, *states) if r["name"] not in built]


def _built_in(kind):
    """Every name that means something without learning. A thing may be called like a spot: the bathtub in the bathroom is part of the room, one on the lawn is a thing."""
    from builder import action, recorded, stage
    words = {*stage.CAST, *stage.THINGS, *action.WALLED, *stage.DOES, *recorded.MOVES, *stock.MOVES, *stage.PLACES, *(k.replace("_", " ") for k in stage.PLACES), "camera"}
    if kind == "touch":
        return {*action.VERBS, *moves.OWN}
    return words if kind == "thing" else words | {s for p in stage.PLACES.values() for s in p["spots"]}


DISH = re.compile(r"\b(?:plates?|dish|bowl|saucer|tray)\b")
LIES = 12                                                           # degrees a plate is tipped towards us


def _laid(name, r):
    """A plate lies there. The one he learned leaned on a stand, like in a shop window, to be looked at: on the table it was a wheel standing on its edge, in every scoring (cartoon 38, shots 8 to 10)."""
    parts = r.get("parts") or []
    lean = next(((p.get("rot") or [0])[0] for p in parts if p["shape"] in ("turned", "tube")), 0)
    if not DISH.search(name) or not 25 <= lean <= 90:
        return r
    a, out = math.radians(LIES - lean), []
    for p in parts:
        rot = p.get("rot") or [0, 0, 0]
        if abs(rot[0] - lean) > 5 and p["shape"] == "box" or p.get("repeat"):      # the stand
            continue
        x, y, z = p["at"]
        out.append(dict(p, at=[x, round(y * math.cos(a) - z * math.sin(a), 4), round(y * math.sin(a) + z * math.cos(a), 4)], rot=[round(rot[0] + LIES - lean, 2), *rot[1:]]))
    spans = _size(out)
    for p in out:
        p["at"] = [p["at"][0], round(p["at"][1] - sum(spans[1]) / 2, 4), round(p["at"][2] - spans[2][0], 4)]
    w, d, h = (round(b - a, 3) for a, b in _size(out))
    return dict(r, parts=out, box=[w, d, h], **({"grip": [round(.48 * w * (-1 if r["grip"][0] <= 0 else 1), 3), 0, round(h * .45, 3)]} if r.get("grip") else {}))


def known(kind):
    """{name: recipe} of everything there's a good drawing of, also what Connor took off the lists: an older script may still use it."""
    out = {r["name"]: json.loads(r["recipe"]) for r in _rows(kind, ("ready", "off"))}
    out.update({name: r for (k, name), r in TRYING.items() if k == kind})
    return {name: _laid(name, r) for name, r in out.items()} if kind == "thing" else out


def ready(kind):
    """{name: recipe} of what new scripts may use."""
    return {r["name"]: json.loads(r["recipe"]) for r in _rows(kind, ("ready",)) if (r["score"] or 0) >= PASS or not r["redo"]}      # one that a second look found bad waits for its new version


def menu():
    """The lines for the writer's lists, or "" while nothing was learned."""
    got = {k: ready(k) for k in KINDS if k != "touch"}               # those are in action.menu()
    if not any(got.values()):
        return ""
    from builder import stage
    spots = {k: ", ".join(v["spots"]) for k, v in stage.places().items() if k in got["place"]}

    def thing(name, r):
        how = [w for w, yes in (("can be held", r["held"]), ("somebody in the same spot stands on it", r.get("stand")), ("stays until gone", r.get("stays")),
                                ("shows \"text\"", any(p.get("words") == "*" for p in r["parts"]))) if yes]
        return f"{name} ({'; '.join([r['about'], *how])})"
    out = [f"- {k}: {r['about']}. Spots: {spots[k]}" for k, r in got["place"].items()]
    lines = (["MORE PLACES:"] + out if out else []) + [f"{title}: " + ", ".join(rows) for title, rows in (
        ("MORE PEOPLE", [f"{k} ({r['about']})" for k, r in got["person"].items()]),
        ("MORE ACTIONS", [f"{k} ({r['about']}" + (f"; needs holds: {r['with']}" if r.get("with") else "") + ")" for k, r in got["action"].items()]),
        ("MORE THINGS", [thing(k, r) for k, r in got["thing"].items()])) if rows]
    return "\nLEARNED SINCE, just as good as the ones above:\n" + "\n".join(lines)


# ------------------------------------------------------------------------------------------ wishes
def _taken(kind, name):
    """True when that name means something else already."""
    return name in _built_in(kind) or bool(db.one("SELECT 1 FROM drawings WHERE name=? AND kind<>?", name, kind))


def want(items, video_id=None):
    """Puts wishes on the list ([{"kind", "name", "look", "wrong"?}]). Returns the ids that are open now. A name that was learned already is only opened
    again when something was wrong with it."""
    from builder import diagnose
    out = []
    for x in items if isinstance(items, list) else []:
        if not isinstance(x, dict) or x.get("kind") not in KINDS:
            continue
        other = diagnose.have(x)
        if other:                                                   # both drawings exist and only have to be joined: nothing to learn
            db.log(f"No new drawing for \"{bare(x.get('name'))}\", that's a {other[0]} problem: {other[1]}.")
            continue
        name, look, wrong = bare(x.get("name")), " ".join(str(x.get("look") or "").split())[:400], " ".join(str(x.get("wrong") or "").split())[:300]
        if not name or _taken(x["kind"], name):
            continue
        old = db.one("SELECT * FROM drawings WHERE name=?", name)
        if not old:
            if look:
                out.append(db.insert("drawings", kind=x["kind"], name=name, look=look, state="wanted", tries=0, notes=[], video_id=video_id))
        elif old["state"] == "wanted":
            out.append(old["id"])
        elif old["state"] == "ready" and wrong and old["tries"] < TRIES:
            db.update("drawings", old["id"], redo=wrong)
            out.append(old["id"])
    return list(dict.fromkeys(out))


def pending():
    from builder import diagnose
    return [r["id"] for r in db.q("SELECT id, kind, name FROM drawings WHERE state='wanted' OR (state='ready' AND redo IS NOT NULL) ORDER BY id") if r["name"] not in _built_in(r["kind"]) and not diagnose.have(dict(r, name=r["name"]))]


def spare(keep=0):
    """True when there's room today for learning, and `keep` calls are left after it for the video."""
    return on() and blender.installed() and ask.room()[0] and options.all()["claude_per_day"] - ask.used() >= CALLS + keep


# ------------------------------------------------------------------------------------------ recipes: only what can be drawn
def _n(v, lo, hi, default=0.0):
    try:
        v = float(v)
    except (TypeError, ValueError):
        return default
    return round(min(hi, max(lo, v)), 4) if math.isfinite(v) else default


def _xyz(v, far, default=(0, 0, 0)):
    return [_n(a, -far, far, d) for a, d in zip(v, default)] if isinstance(v, (list, tuple)) and len(v) == 3 else list(default)


def _color(v, default="#cfc8ba"):
    return v.lower() if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) else default


def _part(x, kind):
    """One part with only what the drawing step knows, or None."""
    from builder import stage
    far = LIMITS[kind][0]
    if not isinstance(x, dict) or x.get("shape") not in SHAPES:
        return None
    s, p = x["shape"], {"shape": x["shape"], "at": _xyz(x.get("at"), far), "color": _color(x.get("color")), "finish": x.get("finish") if x.get("finish") in FINISHES else "matte"}
    if x.get("rot"):
        p["rot"] = _xyz(x["rot"], 360)
    if s in ("box", "ball"):
        size = x.get("size")
        size = [size] * 3 if isinstance(size, (int, float)) else size
        if not isinstance(size, (list, tuple)) or len(size) != 3:
            return None
        p["size"] = [_n(v, .004, far * 2, .1) for v in size]
        if s == "box":
            p["round"] = _n(x.get("round"), 0, .3, .02)
    elif s == "tube":
        p.update(r=_n(x.get("r"), .003, far, .05), h=_n(x.get("h"), .004, far * 2, .1))
        if x.get("r2") is not None:
            p["r2"] = _n(x["r2"], 0, far, p["r"])
    elif s == "turned":
        rows = [[_n(q[0], .001, far, .05), _n(q[1], -far, far)] for q in x.get("profile") or [] if isinstance(q, (list, tuple)) and len(q) == 2][:24]
        if len(rows) < 2:
            return None
        p["profile"] = rows
    elif s == "hose":
        rows = [_xyz(q, far) for q in x.get("points") or [] if isinstance(q, (list, tuple)) and len(q) == 3][:16]
        if len(rows) < 3:
            return None
        p.update(points=rows, r=_n(x.get("r"), .003, .5, .02))
    elif s == "text":
        words = str(x.get("words") or "")[:12]
        if not words.strip():
            return None
        p.update(words=words, size=_n(x.get("size"), .02, 1.5, .1))
    elif x.get("name") in stage.OBJECTS or x.get("name") == "tree":
        p["name"] = x["name"]
    else:
        return None
    if kind == "person":
        p["on"] = "body" if x.get("on") == "body" else "head"
    if x.get("tint"):
        p["tint"] = True
    r = x.get("repeat")
    if isinstance(r, dict) and _n(r.get("n"), 1, 30, 1) > 1:
        p["repeat"] = {"n": int(_n(r["n"], 1, 30, 1)), "step": _xyz(r.get("step"), far)}
    if isinstance(x.get("in"), str):
        p["in"] = x["in"]
    return p


SIZES = {"tree": (1.5, 1.2, 1.9), "bed": (2.1, 1.1, .9), "car": (2.4, 1.2, 1.1), "truck": (3.2, 1.4, 1.9), "police car": (2.4, 1.2, 1.2), "ladder": (.5, .3, 2.1)}


def _span(p):
    """The box around one part, repeats and all: ((x0, x1), (y0, y1), (z0, z1))."""
    s, mid = p["shape"], [0.0, 0.0, 0.0]
    if s == "box":
        half = [v / 2 for v in p["size"]]
    elif s == "ball":
        half = list(p["size"])
    elif s == "tube":
        r = max(p["r"], p.get("r2", 0))
        half = [r, r, p["h"] / 2]
    elif s in ("turned", "hose"):
        rows = [[-r, -r, z] for r, z in p["profile"]] + [[r, r, z] for r, z in p["profile"]] if s == "turned" else p["points"]
        lo, hi = [min(q[i] for q in rows) for i in range(3)], [max(q[i] for q in rows) for i in range(3)]
        mid, half = [(a + b) / 2 for a, b in zip(lo, hi)], [(b - a) / 2 + p.get("r", 0) for a, b in zip(lo, hi)]
    elif s == "text":
        half = [len(p["words"]) * p["size"] * .3, .01, p["size"] / 2]
    else:
        w, d, h = SIZES.get(p["name"], (.6, .5, .7))
        half, mid = [w / 2, d / 2, h / 2], [0, 0, h / 2]
    a, b, c = (math.radians(v) for v in p.get("rot") or (0, 0, 0))
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    m = ((cc * cb, cc * sb * sa - sc * ca, cc * sb * ca + sc * sa), (sc * cb, sc * sb * sa + cc * ca, sc * sb * ca - cc * sa), (-sb, cb * sa, cb * ca))
    out = []
    for i in range(3):
        c0, h0 = p["at"][i] + sum(m[i][k] * mid[k] for k in range(3)), sum(abs(m[i][k]) * half[k] for k in range(3))
        again = p["repeat"]["step"][i] * (p["repeat"]["n"] - 1) if p.get("repeat") else 0
        out.append((c0 - h0 + min(0, again), c0 + h0 + max(0, again)))
    return out


def _size(parts):
    spans = [_span(p) for p in parts]
    return [(min(s[i][0] for s in spans), max(s[i][1] for s in spans)) for i in range(3)]


def _groups(x, parts, far):
    out = {}
    for name, g in (x.get("groups") or {}).items() if isinstance(x.get("groups"), dict) else []:
        m = g.get("move") if isinstance(g, dict) else None
        if isinstance(m, dict) and m.get("what") in ("spin", "swing", "bob") and m.get("axis") in ("x", "y", "z") and any(p.get("in") == name for p in parts):
            out[name] = {"at": _xyz(g.get("at"), far), "move": {"what": m["what"], "axis": m["axis"], "by": _n(m.get("by"), -720, 720, 30) if m["what"] != "bob" else _n(m.get("by"), -.5, .5, .05),
                                                                 "every": _n(m.get("every"), .15, 20, 1)}}
    for p in parts:
        if p.get("in") not in out:
            p.pop("in", None)
    return out


def _parts(x, kind, notes):
    far, most = LIMITS[kind]
    rows = x.get("parts") if isinstance(x.get("parts"), list) else []
    parts = [p for p in (_part(r, kind) for r in rows) if p]
    if len(parts) < len(rows):
        notes.append(f"{len(rows) - len(parts)} parts weren't in the format and were left out")
    if len(parts) > most:
        notes.append(f"it has {len(parts)} parts; {most} is the most, so the last ones were left out")
    parts, n = parts[:most], 0
    for i, p in enumerate(parts):
        n += p["repeat"]["n"] if p.get("repeat") else 1
        if n > PIECES:
            notes.append(f"with its repeats it has more than {PIECES} pieces, so the last ones were left out")
            return parts[:i]
    return parts


def _in_the_way(span):
    """Where people act, or between them and the camera."""
    (x0, x1), (y0, y1), (z0, z1) = span
    acting = x0 < .95 and x1 > -.95 and y0 < .3 and y1 > -.95 and z1 > .1 and z0 < 1.9
    front = y0 < -1.0 and z1 > .3 and z0 < 2.4 and x0 < 2.4 and x1 > -2.4 and y1 > -9.5
    return acting or front


def _shrink(parts, groups, k):
    """The same thing, k times as big."""
    for p in parts:
        for key in ("at", "size", "r", "r2", "h", "round", "profile", "points"):
            if key in p:
                p[key] = _times(p[key], k)
        if p.get("repeat"):
            p["repeat"]["step"] = _times(p["repeat"]["step"], k)
    for g in groups.values():
        g["at"] = _times(g["at"], k)
        if g["move"]["what"] == "bob":
            g["move"]["by"] = _times(g["move"]["by"], k)


def _times(v, k):
    return [_times(q, k) for q in v] if isinstance(v, list) else round(v * k, 5)


def clean(x):
    """(recipe with only what can be drawn, what had to be changed), or (None, why) when nothing is left of it."""
    kind, notes, about = x.get("kind"), [], " ".join(str(x.get("about") or "").split())[:110]
    if kind == "action":
        return _clean_action(x, about)
    if kind == "touch":
        return moves.clean(x, about)
    if kind not in LIMITS:
        return None, ["it isn't one of the kinds"]
    parts = _parts(x, kind, notes)
    if kind == "person":
        look = {k: _color(x.get(k), d) for k, d in (("skin", "#e9b48e"), ("top", "#5a7fd0"), ("legs", "#3b3f4c"), ("shoes", "#22242c"), ("hair", "#4a3222"))}
        look.update(style=x.get("style") if x.get("style") in STYLES else "side", height=_n(x.get("height"), .7, 1.2, 1.0), belly=_n(x.get("belly"), .75, 1.35, 1.0))
        return {"about": about, "look": look, "parts": parts, "groups": _groups(x, parts, 1.0)}, notes
    if len(parts) < 2:
        return None, notes + ["there's hardly anything to draw"]
    if kind == "place":
        inside = bool(x.get("inside"))
        keep = [p for p in parts if not _in_the_way(_span(p))]
        if len(keep) < len(parts):
            notes.append(f"{len(parts) - len(keep)} parts stood where people act or in front of the camera and were left out: put them further back or to the sides")
        if len(keep) < 4:
            return None, notes + ["the place is nearly empty"]
        spots = {}
        for name, v in (x.get("spots") or {}).items() if isinstance(x.get("spots"), dict) else []:
            name, v = bare(name), _xyz(v, 6)
            if name and len(spots) < 6:
                spots[name] = [_n(v[0], -2.1, 2.7), _n(v[1], -.9, 1.8), _n(v[2], 0, 2.4)] if inside else [_n(v[0], -3, 3), _n(v[1], -1, 5), _n(v[2], 0, 3)]
        return {"about": about, "inside": inside, "floor": _color(x.get("floor"), "#b9b3a6"), "wall": _color(x.get("wall"), "#dfe6e4"), "boards": x.get("boards") if x.get("boards") in ("wood", "tiles") else "",
                "window": bool(x.get("window")), "parts": keep, "groups": _groups(x, keep, 30.0), "spots": spots}, notes
    (x0, x1), (y0, y1), (z0, z1) = _size(parts)
    held = bool(x.get("held"))
    move = [-(x0 + x1) / 2, -(y0 + y1) / 2, -z0]                    # its middle in the middle and its foot on the floor
    groups = _groups(x, parts, 4.0)
    for q in [*parts, *groups.values()]:
        q["at"] = [round(a + b, 4) for a, b in zip(q["at"], move)]
    box = [round(b - a, 3) for a, b in ((x0, x1), (y0, y1), (z0, z1))]
    long = _n(x.get("long"), 0, 30)
    small = max(SMALLEST, long * BIGGER) / max(box) if long and not x.get("stand") else 1
    if small < 1 and not any(p["shape"] == "thing" for p in parts):
        _shrink(parts, groups, small)
        notes.append(f"it was {max(box):.2f} m and in real life it's {long:g} m, so it was made smaller")
        box, move = [round(v * small, 3) for v in box], [v * small for v in move]
    else:
        small = 1
    if held and max(box) > 2.2:
        held = notes.append("it's too big to be held in one hand") or False
    out = {"about": about, "parts": parts, "groups": groups, "box": box, "held": held, "stays": bool(x.get("stays")) and not held}
    if held:
        out["grip"] = [round(a * small + b, 4) for a, b in zip(_xyz(x.get("grip"), 2), move)]
    if isinstance(x.get("stand"), (list, tuple)) and len(x["stand"]) == 3 and not held:
        at = [a + b for a, b in zip(_xyz(x["stand"], 2), move)]
        out["stand"] = [round(_n(at[0], -box[0] / 2, box[0] / 2), 3), round(_n(at[1], -box[1] / 2, box[1] / 2), 3), round(_n(at[2], 0, min(1.3, box[2])), 3)]
        if x.get("facing") in ("left", "right"):
            out["facing"] = 58 if x["facing"] == "right" else -58
    use, told = {}, x.get("use") if isinstance(x.get("use"), dict) else {}
    if isinstance(told.get("sit"), (list, tuple)) and len(told["sit"]) == 3 and not held:
        at = [a * small + b for a, b in zip(_xyz(told["sit"], 4), move)]
        use["sit"] = [round(_n(at[0], -box[0] / 2, box[0] / 2), 3), round(_n(at[1], -box[1] / 2, box[1] / 2), 3), round(_n(at[2], .1, box[2]), 3)]
    if isinstance(told.get("wear"), dict) and told["wear"].get("on") in ("head", "body"):
        use["wear"] = {"on": told["wear"]["on"]}
    if told.get("around"):
        use["around"] = True
    if use:
        out["use"] = use
    return out, notes


JOINTS = {"left_arm": {"forward": (-60, 185), "out": (-30, 175), "bend": (-5, 145), "fold": (-30, 145)}, "left_leg": {"forward": (-70, 120), "out": (-15, 80), "bend": (0, 140)},
          "body": {"lean": (-35, 75), "tilt": (-45, 45), "twist": (-60, 60)}, "head": {"nod": (-40, 40), "tilt": (-35, 35), "turn": (-75, 75)},
          "whole": {"jump": (0, .8), "side": (-1.0, 1.0), "spin": (-1440, 1440)}}
JOINTS["right_arm"], JOINTS["right_leg"] = JOINTS["left_arm"], JOINTS["left_leg"]


def _clean_action(x, about):
    loop, poses, last = _n(x.get("loop"), 0, 6), [], -1.0
    for q in x.get("poses") or [] if isinstance(x.get("poses"), list) else []:
        if not isinstance(q, dict):
            continue
        p = {"at": _n(q.get("at"), 0, 8)}
        for joint, axes in JOINTS.items():
            got = {k: _n(v, *axes[k]) for k, v in (q[joint].items() if isinstance(q.get(joint), dict) else []) if k in axes}
            if got:
                p[joint] = got
        if len(p) > 1 and p["at"] > last and (not loop or p["at"] < loop):
            poses.append(p)
            last = p["at"]
    poses = poses[:12]
    if len(poses) < 2:
        return None, ["an action needs at least two poses, with rising times inside its loop"]
    if loop and loop < .2:
        loop = .2
    legs = any(k in p for p in poses for k in ("left_leg", "right_leg")) or any(p.get("whole", {}).get("jump", 0) > .1 for p in poses)
    big = max((abs(a[j][k] - b[j].get(k, 0)) for a in poses for b in poses for j in a if j not in ("at", "whole") and j in b for k in a[j]), default=0)
    notes = ["it hardly moves: the poses are nearly the same"] if loop and big < 12 and not any("whole" in p for p in poses) else []
    return {"about": about, "loop": loop, "poses": poses, "body": bool(legs), "with": bare(x.get("with"))}, notes


# ------------------------------------------------------------------------------------------ test pictures
@contextmanager
def _trying(recipes):
    TRYING.update(recipes)
    try:
        yield
    finally:
        for k in recipes:
            TRYING.pop(k, None)


def _tests(kind, name, r):
    """[(place, shot, when in the shot)]: how a new drawing is tried out."""
    from builder import action, stage
    gus = {"who": "gus", "spot": "left", "does": "stand", "mood": "happy"}
    cam = lambda shot, on=None: {"shot": shot, "on": on, "move": "still"}      # noqa: E731
    if kind == "place":
        return [(name, {"cast": [dict(gus, spot="middle", does="shrug")], "camera": cam("wide")}, (.5,)), (name, {"cast": [dict(gus, mood="shocked")], "camera": cam("medium", "gus")}, (.5,)),
                (name, {"cast": [gus, {"who": "wife", "spot": "right", "does": "point"}], "camera": cam("wide")}, (.5,))]
    if kind == "person":
        return [("street", {"cast": [{"who": name, "spot": "middle", "does": "wave", "mood": "happy"}], "camera": cam("wide", name)}, (.5,)), ("living_room", {"cast": [{"who": name, "does": "stand", "mood": "angry"}], "camera": cam("close", name)}, (.5,)),
                ("living_room", {"cast": [gus, {"who": name, "spot": "right", "does": "point", "mood": "smug"}], "camera": cam("medium")}, (.5,))]
    if kind == "action":
        need = r.get("with")
        return [("living_room", {"cast": [dict(gus, spot="middle", does=name, holds=need or None)], "camera": cam("wide", "gus")}, (.1, .3, .5, .7))]
    if kind == "touch":                                         # on a person and on a thing, wherever it can be done
        on = r.get("try") or "printer"
        at = "street" if on in stage.BIG else "kitchen"
        there = {} if on in action.WALLED else {"things": [{"kind": on, "spot": "right"}]}
        do = lambda to, **k: {"cast": [gus], "action": [{"who": "gus", "do": name, "to": to, "with": r.get("with")}], "camera": cam("medium"), **k}      # noqa: E731
        return ([("living_room", do("brother"), (.25, .6, .9))] if r["to"] != "thing" else []) + ([(at, do(on, **there), (.25, .6, .9))] if r["to"] != "person" else [])
    if r["held"]:
        return [("living_room", {"things": [{"kind": name, "spot": "table"}], "camera": cam("thing", "table")}, (.5,)), ("living_room", {"cast": [dict(gus, spot="middle", does="hold", holds=name)], "camera": cam("medium", "gus")}, (.5,)),
                ("living_room", {"cast": [dict(gus, spot="middle", does="raise", holds=name)], "camera": cam("medium", "gus")}, (.5,))]
    spot = "front" if not r.get("stand") else "middle"
    if not r["groups"]:                                         # nothing on it moves: the third picture is a close one with somebody at it, like most shots in a video
        return [("living_room", {"things": [{"kind": name, "spot": spot}], "camera": cam("thing", spot)}, (.5,)),
                ("street", {"cast": [dict(gus, spot="left" if not r.get("stand") else "middle", does="stand" if not r.get("stand") else "cheer")], "things": [{"kind": name, "spot": "middle"}], "camera": cam("wide", "middle")}, (.5,)),
                ("living_room", {"cast": [dict(gus, spot="middle", does="shrug")], "things": [{"kind": name, "spot": "middle"}], "camera": cam("medium", "gus")}, (.5,))]
    return [("living_room", {"things": [{"kind": name, "spot": spot}], "camera": cam("thing", spot)}, (.5,)),
            ("street", {"cast": [dict(gus, spot="left" if not r.get("stand") else "middle", does="stand" if not r.get("stand") else "cheer")], "things": [{"kind": name, "spot": "middle"}], "camera": cam("wide", "middle")}, (.25, .75))]


def picture(recipes, path):
    """Test pictures of {(kind, name): recipe} as one sheet, a row for each. Returns the names in the order of the rows."""
    import cv2
    import numpy as np
    from builder import stage
    from studio import engines
    folder = data_dir("drawings", "try")
    for f in folder.glob("*/still*.jpg"):
        f.unlink()
    rows, jobs = [], {}
    with _trying(recipes):
        for n, ((kind, name), r) in enumerate(recipes.items(), 1):
            tiles = []
            for k, (place, x, when) in enumerate(_tests(kind, name, r)):
                shot = dict(stage.tidy(dict(x, shows=""), place), lamp="", say="")
                out = folder / f"{n}-{k}"
                jobs.setdefault(when, []).append(stage.order(shot, place, False, 2.0, out, seed=n + k))
                tiles += [out / f"still{i}.jpg" for i in range(len(when))]
            rows.append((name, tiles))
    with engines.heavy("test pictures of new cartoon drawings (Blender)"):
        for when, orders in jobs.items():
            blender.stills(orders, W, H, 15, when)
    wide, sheet = max(len(t) for _, t in rows), []
    for n, (name, tiles) in enumerate(rows, 1):
        pics = [cv2.imread(str(f)) for f in tiles]
        pics = [p if p is not None else np.zeros((H, W, 3), np.uint8) for p in pics] + [np.zeros((H, W, 3), np.uint8)] * (wide - len(tiles))
        row = np.hstack(pics)
        cv2.rectangle(row, (0, 0), (44, 34), (0, 0, 0), -1), cv2.putText(row, str(n), (10, 26), cv2.FONT_HERSHEY_SIMPLEX, .9, (255, 255, 255), 2)
        sheet.append(row)
    cv2.imwrite(str(path), np.vstack(sheet), [cv2.IMWRITE_JPEG_QUALITY, 88])
    return [name for name, _ in rows], sheet


# ------------------------------------------------------------------------------------------ learning
def _lessons(kinds):
    """What went wrong with earlier drawings of these kinds, so it isn't done again."""
    rows = db.q(f"SELECT kind, name, notes FROM drawings WHERE kind IN ({','.join('?' * len(kinds))}) AND notes<>'[]' ORDER BY updated DESC LIMIT 6", *kinds)
    said = [f"- {r['name']} ({r['kind']}): {'; '.join(db.loads(r['notes'], [])[:2])}" for r in rows]
    return "\nWHAT WAS WRONG WITH EARLIER DRAWINGS, so don't do it again:\n" + "\n".join(said) + "\n" if said else ""


def _recipes(rows, tried=None, sheet=None):
    """{id: (recipe or None, notes)} from Claude. tried = {id: (recipe, what's wrong)} from the first go, with its pictures."""
    wanted = "\n".join(f"- {r['kind']} \"{r['name']}\": {r['look']}" + (f" (it exists, but in a video this was wrong: {r['redo']})" if r["redo"] else "") for r in rows)
    before = ""
    if tried:
        before = ("\nYOUR FIRST TRY is in the picture (a row for each, in this order). Give the whole recipe again with this put right, and keep what was good:\n" +
                  "\n".join(f"- {r['name']}: {'; '.join(tried[r['id']][1])}\n  {json.dumps(tried[r['id']][0])}" for r in rows) + "\n")
    from builder import stage
    ans = ask.data(RECIPE_PROMPT.format(wanted=wanted, finishes="|".join(FINISHES), things=", ".join(stage.OBJECTS), styles=", ".join(STYLES), lessons=_lessons([r["kind"] for r in rows]), before=before,
                                          touches=" | ".join(f'"{n}"' for n in moves.NOW), touchable=", ".join(moves.touchable()), holds=", ".join(stage.HOLDS),
                                          knock=json.dumps({**{k: moves.OWN["knock on"][k] for k in ("said", "after", "to", "words", "steps", "again")}, "try": "door"})),
                   "new drawing", images=[sheet] if sheet else (), timeout=900, model=_model())
    got = {}
    for x in ans.get("drawings") or [] if isinstance(ans, dict) and isinstance(ans.get("drawings"), list) else []:
        r = next((r for r in rows if isinstance(x, dict) and bare(x.get("name")) == r["name"]), None)
        if r and r["kind"] in ("action", "touch") and not x.get("steps") and not x.get("poses") and str(x.get("cannot") or "").strip():
            got[r["id"]] = (None, [NEVER + " ".join(str(x["cannot"]).split())[:160]])
        elif r:
            got[r["id"]] = clean(dict(x, kind=r["kind"]))
    return {r["id"]: got.get(r["id"], (None, ["it didn't come back"])) for r in rows}


def _model():
    from builder import write
    return write.MODEL


def _tried_on(row, recipe):
    """For whoever looks at the pictures: a touch is only an example of what it can be done to."""
    if row["kind"] != "touch":
        return ""
    on = [w for w, yes in (("a person", recipe["to"] != "thing"), (f"a {recipe.get('try') or 'printer'}", recipe["to"] != "person")) if yes]
    return f" (tried here on {' and then on '.join(on)}, only as an example: score the move, not what it's done to)"


def _judged(rows, recipes, path):
    """{id: (score, what's wrong)} after a look at the test pictures."""
    names, strips = picture({(r["kind"], r["name"]): recipes[r["id"]] for r in rows}, path)
    ans = ask.data(LOOK_PROMPT.format(rows=", ".join(f"row {i}" for i in range(1, len(names) + 1)), wanted="\n".join(f"row {i}: {r['kind']} \"{r['name']}\", {r['look']}{_tried_on(r, recipes[r['id']])}" for i, r in enumerate(rows, 1))),
                   "look at a new drawing", images=[path], model=_model())
    out = {r["id"]: (0.0, ["the check didn't say anything about it"], strips[i]) for i, r in enumerate(rows)}
    for x in ans.get("drawings") or [] if isinstance(ans, dict) and isinstance(ans.get("drawings"), list) else []:
        try:
            i = int(x["row"]) - 1
            wrong = [str(w)[:200] for w in x.get("wrong") or []][:4]
            seen = str(x.get("seen") or "")[:80]
            if 0 <= i < len(rows):
                out[rows[i]["id"]] = (min(10.0, max(0.0, float(x["score"]))), ([f"a stranger sees: {seen}"] if seen and float(x["score"]) < PASS else []) + wrong, strips[i])
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
    return out


def learn(ids, beat=lambda s: None, keep=0, video_id=None):
    """Learns these wishes, at most MOST of them together. Returns the names that can be drawn now. keep = Claude calls the video still needs. Only a stop
    gets through as an error: a new drawing is a bonus, and a video goes on without it. One video learns for "learn_calls" calls at most, all its steps together."""
    ids = list(ids)[:MOST]
    spent = int((db.video(video_id)["meta"].get("learn_calls") if video_id else 0) or 0)
    most, begun = options.all()["learn_calls"] if video_id else 99, ask.used()
    if ids and spent + CALLS > most:
        db.log(f"This cartoon has used its {most} calls for learning, so it goes on with what there is.")
        return []
    rows = [r for r in (db.one("SELECT * FROM drawings WHERE id=?", i) for i in ids) if r]
    if not rows or not spare(keep):
        return []
    beat("Learning to draw " + ", ".join(r["name"] for r in rows))
    from studio import jobs
    done, best, tried = [], {}, {}
    try:
        got, sheet = _recipes(rows), None
        for turn in range(2):
            path = data_dir("drawings") / f"try-{turn + 1}.jpg"
            can = [r for r in rows if got.get(r["id"], (None,))[0]]
            seen = _judged(can, {r["id"]: got[r["id"]][0] for r in can}, path) if can else {}
            for r in can:
                (score, wrong, strip), (recipe, notes) = seen[r["id"]], got[r["id"]]
                if r["id"] not in best or score > best[r["id"]][0]:
                    best[r["id"]] = (score, recipe, wrong, strip)
                tried[r["id"]] = (recipe, notes + wrong)
            for r in rows:
                if r not in can:
                    tried[r["id"]] = (None, got[r["id"]][1])
            weak = [r for r in rows if best.get(r["id"], (0,))[0] < PASS and not _never(tried[r["id"]][1])]
            if turn or not weak or not spare(keep) or spent + ask.used() - begun + CALLS > most:
                break
            sheet = path if can else None
            beat("Drawing it better: " + ", ".join(r["name"] for r in weak))
            got = _recipes(weak, tried, sheet)
            rows = weak
    except jobs.Interrupted:                                        # Jarvis is closing, or Connor pressed stop
        raise
    except Exception as e:                                          # no calls left, Blender busy: what's good is kept, the rest waits for another day
        db.log(f"Learning to draw stopped for now: {type(e).__name__}: {e}")
        if not best and (jobs.classify(e) in ("quota", "wait", "resource") or getattr(e, "until", None)):
            return []                                               # not the drawing's fault: this doesn't count as a try
    finally:
        if video_id and ask.used() > begun:
            db.merge_meta(video_id, learn_calls=spent + ask.used() - begun)
    for i in ids:
        r = db.one("SELECT * FROM drawings WHERE id=?", i)
        if r:
            done += [r["name"]] if _keep(r, best.get(i), next(iter(tried.get(i, (None, []))[1]), "")) else []
    return done


def _never(notes):
    return bool(notes) and notes[0].startswith(NEVER)


def _keep(r, best, note=""):
    """Saves how it went. True when it can be used from now on. note = the first remark on its last recipe."""
    import cv2
    if not best and r["state"] == "wanted" and _never([note]):
        db.update("drawings", r["id"], state="failed", tries=TRIES, notes=[note])
        db.log(f"I won't try to draw {r['name']}: {note[len(NEVER):]}")
        return False
    tries, good = r["tries"] + 1, bool(best) and best[0] >= PASS
    if good and (r["state"] != "ready" or best[0] >= (r["score"] or 0) - 1):
        cv2.imwrite(str(data_dir("drawings") / f"{r['id']}.jpg"), best[3], [cv2.IMWRITE_JPEG_QUALITY, 88])
        db.update("drawings", r["id"], state="ready", recipe=json.dumps(best[1]), score=best[0], notes=best[2], tries=tries, redo=None)
        db.log(f"I learned to draw something new: {r['name']} ({best[0]:g}/10).")
        return True
    if r["state"] == "ready":                                       # the one there was stays, unless a second look found it bad
        db.update("drawings", r["id"], tries=tries, redo=None, state="ready" if (r["score"] or 0) >= PASS else "off")
        return False
    db.update("drawings", r["id"], state="failed" if tries >= TRIES else "wanted", tries=tries, score=best[0] if best else None, notes=best[2] if best else ["no recipe that can be drawn"])
    db.log(f"I can't draw {r['name']} well enough yet ({best[0]:g}/10)." if best else f"I couldn't work out how to draw {r['name']} yet.")
    return False


def from_script(ans, video_id, beat, keep):
    """The shot planner asked for something new: learns it before the plan is read, so its shots can use it. Returns what still can't be drawn."""
    from builder import diagnose
    items = ans.get("new") if isinstance(ans, dict) else None
    if not items or not on():
        return []
    ids = want(items, video_id)
    got = learn(ids, beat, keep, video_id) if ids else []
    can = {*got, *(n for k in KINDS for n in ready(k))}
    return [n for n, kind in ((bare(x.get("name")), x.get("kind")) for x in items if isinstance(x, dict) and not diagnose.have(x)) if n and n not in can and not _taken(kind, n)]


def catch_up():
    """Once: reads the errors of the videos made before this existed and wishes for what they lacked. One Claude call. True when it asked."""
    from builder import stage
    if db.get("drawings_caught_up") or not spare():
        return False
    errors = []
    for r in db.q("SELECT id FROM videos WHERE meta LIKE '%\"look\"%' ORDER BY id DESC LIMIT 8"):
        v = db.video(r["id"])
        shots = v["meta"].get("shots") or []
        for p in [*((v["meta"].get("first_look") or {}).get("problems") or []), *((v["meta"].get("look") or {}).get("problems") or [])]:
            k = p.get("shot")
            say = shots[k - 1]["say"] if isinstance(k, int) and 0 < k <= len(shots) else ""
            errors.append(f"- video {v['id']}, shot {k} ({p['level']}), \"{say}\": {p['what']}")
    if not errors:
        return False
    ans = ask.data(CATCH_UP_PROMPT.format(names=stage.names(), errors="\n".join(dict.fromkeys(errors))[:14000], most=MOST, new=NEW_JSON), "learning from old errors", model=_model())
    ids = want((ans.get("new") or [])[:MOST] if isinstance(ans, dict) and isinstance(ans.get("new"), list) else [])
    db.put("drawings_caught_up", time.time())
    if ids:
        db.log("From the errors in earlier cartoons I want to learn to draw: " + ", ".join(db.one("SELECT name FROM drawings WHERE id=?", i)["name"] for i in ids) + ".")
    return True


def second_look():
    """Once: the things learned before their size was checked get another look, next to a person. One Claude call. The bad ones are drawn again."""
    rows = [r for r in _rows("thing", ("ready",)) if not r["redo"]][-6:]
    if rows and not spare():
        return False
    db.put("drawings_second_look", time.time())                     # first, so it can't go wrong every day
    if not rows:
        return False
    for i, (score, wrong, _) in _judged(rows, {r["id"]: json.loads(r["recipe"]) for r in rows}, data_dir("drawings") / "second-look.jpg").items():
        if 0 < score < PASS:                                        # 0 = the check left it out
            db.update("drawings", i, score=score, notes=wrong, redo="; ".join(wrong)[:300] or "it looks wrong next to a person")
    return True


def usual():
    """The next few of COMMON that nobody has tried yet, as wishes."""
    known = {r["name"] for r in db.q("SELECT name FROM drawings")}
    return want([x for x in COMMON if x["name"] not in known][:MOST])


def practiced():
    if not db.get("drawings_second_look") and _rows("thing", ("ready",)):
        return False
    return db.get("practiced") == time.strftime("%Y-%m-%d")


def practice(beat=lambda s: None):
    """With calls left over and nothing else to do: learns what's on the list, once a day. True when it did something."""
    if practiced() or not spare():
        return False
    db.put("practiced", time.strftime("%Y-%m-%d"))                  # first, so a day it goes wrong isn't tried all day
    looked = not db.get("drawings_second_look") and second_look()
    asked, ids = catch_up() or looked, pending() or usual()
    if ids and spare():
        learn(ids, beat)
        return True
    return asked


# ------------------------------------------------------------------------------------------ the page
def shown():
    """What the cartoon page shows: every drawing, newest first."""
    return [{"id": r["id"], "kind": r["kind"], "name": r["name"], "state": r["state"], "score": r["score"], "picture": file(r["id"]) is not None, "changed": int(r["updated"] or 0),
             "about": (db.loads(r["recipe"], {}) or {}).get("about") or r["look"]} for r in db.q("SELECT * FROM drawings ORDER BY state='ready' DESC, id DESC LIMIT 60")]


def file(row_id):
    f = data_dir("drawings") / f"{int(row_id)}.jpg"
    return f if f.is_file() else None


def switch(row_id, use):
    """Connor doesn't want a drawing used any more, or does again."""
    r = db.one("SELECT * FROM drawings WHERE id=?", int(row_id))
    if not r or r["state"] not in ("ready", "off"):
        raise ValueError("That drawing isn't there any more.")
    db.update("drawings", r["id"], state="ready" if use else "off", redo=None)
    return r["name"]
