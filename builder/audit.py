"""Every picture against its instruction, in ten marks instead of one (Connor, 2026-12-27: "correct objects alone aren't a pass").

A shot with the right people and the right things in it can still miss its words, and one score for the whole video hides which. So whoever looks at the pictures (preview.py before the drawing,
check.py after it) marks each shot in ten ways, and code decides what a low mark means: whether it fails, which kind of mistake it is, and whether a repair really was one.
Its "checkpoints" (beats.py) are answered one by one: the phone at the ear, the hole in the wall. And a flaw has a weight, because an unusual colour is no reason to throw a picture away and a
pretty picture without its joke is no reason to keep one.
No Claude calls of its own: the marks come back with the looks that are made anyway."""

MARKS = ("narration", "action", "character", "object", "contact", "continuity", "composition", "comedy", "position", "framing")
SAID = {"narration": "it shows something else than its words", "action": "the action isn't really seen", "character": "the wrong person does it, or somebody is missing", "object": "the thing it's about is missing, wrong or in the wrong place",
        "contact": "what has to touch, or be on or in something, doesn't", "continuity": "it doesn't go on from the shots before", "composition": "too much is going on, or nothing draws the eye", "comedy": "the joke can't be seen",
        "position": "somebody or something is in the wrong spot, or faces the wrong way", "framing": "what matters is hidden, cut off, too small or under the caption"}
FAULT = {"narration": "plan", "action": "acting", "character": "plan", "object": "plan", "contact": "relationship", "continuity": "plan", "composition": "camera", "comedy": "acting", "position": "position", "framing": "camera"}
FAILS = 3                       # a mark this low is a failure, whatever the rest is
UNDONE = 4                      # "action" this low in a shot in which somebody does something: it wasn't performed
WEAK = 5                        # this low is weak: two of them in one shot fail before the drawing, when it's still cheap
HARD = ("narration", "action", "character", "object", "contact", "framing")      # the others alone don't break a shot, unless it's one of the big jokes
GOOD = 6                        # with every hard mark this high the picture works, whatever somebody called broken in it
WEIGHTS = ("critical", "failure", "minor", "style", "alternative")
BROKEN = ("critical", "failure")

PROMPT = """"audit": every shot, held against its "instruction" (or its words, when it has none), in ten marks from 1 to 10, each on its own: {marks}.
narration = the picture is what the words say at that moment | action = the thing that has to happen is seen happening, not only hinted at | character = the right person does it, everybody who has to be there is, and nobody else | object = the right things, whole or broken as they should be |
contact = what has to touch or be on, in or under something really is (10 when nothing has to; when it's an action that isn't shown at all, contact is low too, never 10) | continuity = place, clothes, dirt, what everybody holds and what happened before still hold | composition = the eye goes to what matters, nothing beside it competes | comedy = a viewer without sound gets
the joke (10 when the shot has none) | position = everybody and everything is where it has to be, at the right distance, turned the right way | framing = who and what matters is big, free and inside the picture, not under the caption. The right things merely being in the picture is worth no more than 4 for action. 3 or less = failed. Be exact: two marks are the same only when they really are.
"seen": first, before you think of the instruction again, what the picture alone shows: who does what to what. "proof": for a shot with "checkpoints", one true or false for each of them, in their order: true only when you can point at it in the picture.
The hand near the phone isn't the phone at the ear; sitting on the edge of the bed isn't lying in it; holding a drill isn't drilling a hole."""
WEIGHT = """"weight" of a problem: critical = the story or a joke it stands on is lost: the central action, person or thing isn't there | failure = a viewer would notice something wrong, or see something else than the words | minor = a small flaw, the picture still tells it |
style = only a matter of taste, colour or drawing style | alternative = shown in another way than planned, and it still tells the same. An attractive picture without the central action is critical or a failure; an ugly one that clearly has it is minor at most."""
JSON = '"audit": [{"shot": number, "seen": "under 15 words", "marks": [ten numbers in that order], "proof": [true|false for each checkpoint, only when it has some], "why": "for a shot with any mark under 6: what is seen instead of the instruction, under 25 words"}], '


def prompt():
    return PROMPT.format(marks=", ".join(MARKS))


def _line(v, most=200):
    return " ".join(str(v or "").split())[:most]


def tidy(ans, shots):
    """{shot number: {"marks": {name: 1-10}, "why"}} from Claude's answer; rows that aren't complete are left out."""
    out = {}
    for r in ans.get("audit") or [] if isinstance(ans, dict) and isinstance(ans.get("audit"), list) else []:
        m = r.get("marks") if isinstance(r, dict) else None
        m = [m.get(k) for k in MARKS] if isinstance(m, dict) else m
        if r.get("shot") if isinstance(r, dict) else None:
            if isinstance(r["shot"], int) and 1 <= r["shot"] <= shots and isinstance(m, list) and len(m) == len(MARKS) and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in m):
                out[r["shot"]] = {"marks": {k: min(10, max(1, v)) for k, v in zip(MARKS, m)}, "why": _line(r.get("why")), **({"seen": _line(r["seen"], 120)} if r.get("seen") else {}), **({"proof": [p is True for p in r["proof"]]} if isinstance(r.get("proof"), list) and r["proof"] else {})}
    return out


def failed(row, big=False, early=False, deed=False):
    """The marks a shot fails on, the lowest first ([] = it passes). early = before the drawing, when mending is cheap. deed = the story says somebody does something in it: the right people and things
    merely being there is worth 4 at most for "action", and with that such a shot fails."""
    m = row["marks"]
    low = [k for k in MARKS if m[k] <= (UNDONE if deed and k == "action" else FAILS) and (k in HARD or big)]
    weak = [k for k in MARKS if m[k] <= WEAK and (k in HARD or big)]
    return sorted(low or (weak if early and (len(weak) > 1 or big and weak) else []), key=lambda k: m[k])


def told(row, marks):
    """What is wrong, in words: the exact mismatch first."""
    return "; ".join(t for t in (row["why"], " and ".join(SAID[k] for k in marks[:2])) if t)


def average(rows):
    """{mark: its average}, for the report."""
    return {k: round(sum(r["marks"][k] for r in rows.values()) / len(rows), 1) for k in MARKS} if rows else {}


def drop(old, new):
    """[marks] in which a new picture is clearly worse than the one it replaces."""
    return [k for k in HARD if old and new and new["marks"][k] <= old["marks"][k] - 3 and new["marks"][k] <= WEAK]


def unproven(row, points):
    """The checkpoints of a shot that can't be seen in its picture. An answer with another number of them is no answer."""
    said = row.get("proof") or []
    return [p for p, yes in zip(points, said) if not yes] if len(said) == len(points) else []


def works(row, points=()):
    """Does the picture do its job, whatever else is said about it?"""
    return all(row["marks"][k] >= GOOD for k in HARD) and not unproven(row, points)


def score(row, big=False):
    """One number for a picture: what happens in it counts double, and so does the joke of a big moment."""
    twice = {"narration", "action", *(("comedy",) if big else ())}
    each = [(row["marks"][k], 2 if k in twice else 1) for k in MARKS if big or k != "comedy"]
    return round(sum(v * w for v, w in each) / sum(w for _, w in each), 1)


def level(weight):
    return "major" if weight in BROKEN else "minor"
