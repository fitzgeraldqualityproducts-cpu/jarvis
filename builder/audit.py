"""Every picture against its instruction, in eight marks instead of one (Connor, 2026-12-27: "correct objects alone aren't a pass").

A shot with the right people and the right things in it can still miss its words, and one score for the whole video hides which. So whoever looks at the pictures (preview.py before the drawing,
check.py after it) marks each shot in eight ways, and code decides what a low mark means: whether it fails, which kind of mistake it is, and whether a repair really was one.
No Claude calls of its own: the marks come back with the looks that are made anyway."""

MARKS = ("narration", "action", "character", "object", "contact", "continuity", "composition", "comedy")
SAID = {"narration": "it shows something else than its words", "action": "the action isn't really seen", "character": "the wrong person does it, or somebody is missing", "object": "the thing it's about is missing, wrong or in the wrong place",
        "contact": "what has to touch, or be on or in something, doesn't", "continuity": "it doesn't go on from the shots before", "composition": "what matters is hidden, cut off, too small or under the caption", "comedy": "the joke can't be seen"}
FAULT = {"narration": "plan", "action": "acting", "character": "plan", "object": "plan", "contact": "relationship", "continuity": "plan", "composition": "camera", "comedy": "acting"}
FAILS = 3                       # a mark this low is a failure, whatever the rest is
WEAK = 5                        # this low is weak: two of them in one shot fail before the drawing, when it's still cheap
HARD = ("narration", "action", "character", "object", "contact", "composition")      # the others alone don't break a shot, unless it's one of the big jokes

PROMPT = """"audit": every shot, held against its "instruction" (or its words, when it has none), in eight marks from 1 to 10, each on its own: {marks}.
narration = the picture is what the words say at that moment | action = the thing that has to happen is seen happening, not only hinted at | character = the right person does it, everybody who has to be there is, and nobody else | object = the right things, whole or broken as they should be |
contact = what has to touch or be on, in or under something really is (10 when nothing has to) | continuity = place, clothes, dirt, what everybody holds and what happened before still hold | composition = who and what matters is big, free and inside the picture, not under the caption | comedy = a viewer without sound gets
the joke (10 when the shot has none). The right things merely being in the picture is worth no more than 4 for action. 3 or less = failed. Be exact: two marks are the same only when they really are."""
JSON = '"audit": [{"shot": number, "marks": [eight numbers in that order], "why": "for a shot with any mark under 6: what is seen instead of the instruction, under 25 words"}], '


def prompt():
    return PROMPT.format(marks=", ".join(MARKS))


def tidy(ans, shots):
    """{shot number: {"marks": {name: 1-10}, "why"}} from Claude's answer; rows that aren't complete are left out."""
    out = {}
    for r in ans.get("audit") or [] if isinstance(ans, dict) and isinstance(ans.get("audit"), list) else []:
        m = r.get("marks") if isinstance(r, dict) else None
        m = [m.get(k) for k in MARKS] if isinstance(m, dict) else m
        if r.get("shot") if isinstance(r, dict) else None:
            if isinstance(r["shot"], int) and 1 <= r["shot"] <= shots and isinstance(m, list) and len(m) == len(MARKS) and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in m):
                out[r["shot"]] = {"marks": {k: min(10, max(1, v)) for k, v in zip(MARKS, m)}, "why": " ".join(str(r.get("why") or "").split())[:200]}
    return out


def failed(row, big=False, early=False):
    """The marks a shot fails on, the lowest first ([] = it passes). early = before the drawing, when mending is cheap."""
    m = row["marks"]
    low = [k for k in MARKS if m[k] <= FAILS and (k in HARD or big)]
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
