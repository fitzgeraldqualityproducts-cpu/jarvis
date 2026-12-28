"""What kind of mistake is it, before anything is done about it (Connor, 2026-12-26: "don't let Jarvis spend 10 more calls learning random details when the actual problem is that
it cannot compose two existing assets together").

    asset          there's no drawing of the thing, place or person at all: only this is a reason to learn one (artist.py)
    relationship   the drawings are there but don't belong together: beside instead of on, a second person instead of what somebody wears, two of what is one (relations.py)
    camera         it's there and right, but hidden, cut off, too small or under the caption
    acting         the wrong gesture or face
    plan           it was planned as something else than what has to be seen: the instruction (beats.py) says what
    timing         the right picture at the wrong moment: before its cause, or still there when the words have moved on
    character      the wrong person does it, or somebody who has to be there isn't
    place          it happens somewhere else than the story is
    continuity     something changed that nobody changed: a thing whole again, other clothes, night and then day
    position       everybody is there, in the wrong spot or turned the wrong way

sort()    the kind of mistake, from what was measured, what Claude wrote and what it says is missing
have()    a wish for a new drawing that isn't one: what is there already, or which relationship shows it. artist.want() asks this first
advice()  one line for whoever plans the new picture
No Claude calls."""
import re

from builder import action, moves, relations

KINDS = ("asset", "relationship", "camera", "acting", "plan", "timing", "character", "place", "continuity", "position")
LISTED = "|".join(KINDS)
PLANNED = ("plan", "timing", "character", "place", "continuity")      # the wrong picture was planned: joining or framing it better doesn't help
APART = re.compile(r"isn't (?:on|in|under|above|round|attached|wrapped|touching|sitting|standing on|inside|holding|connected)|aren't (?:on|in|round|attached|touching|connected)|\bapart\b|doesn't (?:reach|wear|fall|touch|land|hold|sit)|don't (?:touch|belong)|"
                   r"(?:goes|go|sticks?|clips?|cuts?) (?:right )?(?:through|into)|there are two|\b(?:two|second|another|extra|duplicate[ds]?|double) (?:\w+ ){0,3}(?:gus|chairs?|couch(?:es)?|people|person|mumm(?:y|ies)|figures?|character|copy|copies)|\bduplicate|"
                   r"\bnot (?:actually |really )?(?:on|in|under|inside|attached|wrapped|touching|sitting|riding|connected|holding|lifted)\b|\b(?:beside|next to|in front of|behind) (?:\w+ ){1,4}(?:instead|rather)|\binstead of (?:on|in|under|inside|sitting|riding|being|wearing|holding|lying)\b|"
                   r"\bstand(?:s|ing)? (?:beside|next to|on the (?:floor|ground))|\bseparate(?:ly)?\b|\bfloat(?:s|ing)?\b|\bdetached\b|\bin mid-?air\b|\bnever (?:lands?|touch\w*|gets?|reach\w*|falls?)\b|\bnobody (?:is )?(?:on|in|under)\b|\bstill (?:on|at) the floor\b", re.I)
FRAMED = re.compile(r"caption|cut off|cropped|out of (?:the )?(?:picture|frame|shot|view)|off.?screen|\bhidden\b|\bhides?\b|\bcover(?:s|ed)\b|\bblock(?:s|ed|ing)?\b|too (?:small|far|close|dark)|\btiny in\b|\bfram(?:e|ing)\b|\bcamera\b|can't be seen|barely (?:seen|visible)|not visible|obscur", re.I)
LACKS = re.compile(r"\b(?:there(?:'s| is| are) no|no \w+ (?:in|is|anywhere)|is missing|are missing|isn't there|no drawing|lacks|unrecogni[sz]able|looks like (?:a|an) (?!person))\b", re.I)
STATE = {"flying", "falling", "tipped", "tilted", "moving", "rising", "second", "another", "extra", "big", "giant", "huge", "tiny", "small", "large", "old", "new", "red", "blue", "green", "white", "black", "broken", "smashed", "cracked", "empty", "full", "heavy", "whole", "stuck", "jammed", "thrown", "upside", "down", "sideways"}
FLOOR = re.compile(r"\bfloor (?:disc|disk|piece|slab|chunk|hole|circle)\b|\b(?:collaps\w+|broken) floor\b|\bhole in the floor\b", re.I)
JOINED = re.compile(r"^(.+?) (?:on|in|under|inside|with|holding|riding|carrying|wearing|wrapped in|stuck in|sitting on|standing on|on top of) (?:a |an |the |his |her )?(.+)$", re.I)


def _people():
    from builder import stage
    return stage._people()


def _known(name):
    """The drawing that is meant by this name, or None: "flying couch" is the couch."""
    from builder import stage
    n = str(name or "").lower().strip()
    if not n:
        return None
    exists = lambda k: k in _people() or action.can(k) or k in stage.places() or k in stage.learned("thing")      # noqa: E731
    if exists(n):
        return n
    words = n.split()
    while len(words) > 1 and words[0] in STATE:
        words = words[1:]
        if exists(" ".join(words)):
            return " ".join(words)
    return None


def have(wish):
    """None when a new drawing is really needed. Otherwise (kind of mistake, what to do instead, the drawing that is meant or None)."""
    if not isinstance(wish, dict):
        return None
    name, look, kind = " ".join(str(wish.get("name") or "").lower().split()), str(wish.get("look") or ""), wish.get("kind")
    if wish.get("wrong"):
        return None                                                 # the drawing itself is bad: that's the asset
    if kind in ("action", "touch"):
        do = relations.SAME.get(name, name)
        do = do if do in relations.VERBS else next((d for rx, d in relations.OBVIOUS if rx.search(name)), None)
        if do:
            return "relationship", f"use the action \"{do}\"", do
        if moves.verb(name) or name in action.VERBS:
            return "acting", f"use the action \"{name}\"", name
        return None
    if FLOOR.search(name):
        return "relationship", "use the action \"fall through\" with to: floor", None
    if relations.WOUND.search(name) or kind in ("person", "thing") and relations.WOUND.search(look) and not relations.material(name):
        return "relationship", "use the action \"wrap\": it's what somebody wears, never a second person", None
    if kind == "thing" and relations.material(name) and name not in relations.MATERIALS:
        return "relationship", f"use the action \"wrap\" with what: {relations.material(name)}", relations.material(name)
    m = JOINED.match(name)
    if m and _known(m.group(1)) and (_known(m.group(2)) or relations.material(m.group(2))):
        return "relationship", f"both can be drawn: put {_known(m.group(1))} and {_known(m.group(2)) or m.group(2)} together with an action (get on, carry, sit, stand on, wrap, rise, peek out, land on, put)", None
    same = _known(name)
    if same and same != name:
        return "relationship" if set(name.split()) & {"flying", "falling", "rising", "stuck", "jammed", "thrown", "tipped"} else "acting", f"it's the {same}: move it with an action", same
    return None


def sort(what, missing=None, said=None):
    """The kind of mistake. what = in words (measured or Claude's), missing = the wish that came with it, said = what Claude called it."""
    text = str(what or "")
    if missing:
        got = have(missing)
        if not got:
            return "asset"
        return got[0]
    if said in PLANNED:
        return said
    if APART.search(text):
        return "relationship"
    if FRAMED.search(text):
        return "camera"
    if said in KINDS and said != "asset":
        return said
    if said == "asset" or LACKS.search(text):
        return "asset" if said == "asset" else "acting"             # nobody named what is missing: nothing to learn from that
    return "acting"


TELL = {"relationship": "Everybody and everything in it can be drawn already, they only aren't joined: use one of the actions under WHO IS ON, IN OR UNDER WHAT, or one that really touches, and never a second copy of a person or thing.",
        "camera": "The picture is right, only the camera isn't: keep the people, the things and the action exactly as they are and change nothing but the camera and what stands in front.",
        "acting": "Everything is there: change only the gesture, the action or the face to what the words say.",
        "plan": "The plan itself was wrong, not the drawing: start again from the instruction, with those people, that thing and that place, and keep nothing of the old picture that isn't in it.",
        "timing": "It shows the wrong moment: only what happens while these words are said, nothing the words bring later and nothing that is over already.",
        "character": "The wrong person: change only who is there and who does it. The place, the thing, the action and the camera were right.",
        "place": "The people and the action were right, only the place wasn't: show where it is with the things of that place, and change nothing else.",
        "continuity": "It doesn't go on from the shots before: keep the action, and show everybody and everything the way the last shot left them.",
        "position": "Everybody and everything is right except where they stand: change only the spots, the distance and who faces whom.",
        "asset": ""}


def advice(what, missing=None, said=None):
    """(kind, one line for the planner)."""
    kind = sort(what, missing, said)
    got = have(missing) if missing else None
    return kind, " ".join(t for t in (f"[{kind} problem]" if kind != "asset" else "", TELL[kind], (got[1][0].upper() + got[1][1:] + ".") if got else "") if t)


def renamed(ans, items):
    """The plan with every wish that is really an existing drawing under its own name."""
    names = {" ".join(str(x.get("name") or "").lower().split()): (have(x) or (0, 0, None))[2] for x in items if isinstance(x, dict)}
    names = {k: v for k, v in names.items() if v}

    def go(v):
        if isinstance(v, dict):
            return {k: q if k in ("say", "text", "name", "look") else go(q) for k, q in v.items()}
        if isinstance(v, list):
            return [go(q) for q in v]
        return names.get(v.lower(), v) if isinstance(v, str) and v.lower() in names else v
    return go(ans) if names else ans


def confined(kind, old, new):
    """The new picture of a shot with only what this kind of mistake is a reason to change: for a wrong camera nobody gets another gesture. The rest stays as it was."""
    if kind not in ("camera", "position"):
        return new
    spots = {c["who"]: {k: c[k] for k in ("spot", "facing") if k in c} for c in new["cast"]}
    out = dict(old, camera=new["camera"], cast=[dict(c, **spots.get(c["who"], {})) for c in old["cast"]])
    here = {t["kind"]: t for t in new["things"]}
    out["things"] = [dict(t, **{k: here[t["kind"]][k] for k in ("spot", "size") if k in here.get(t["kind"], {})}) for t in old["things"]]
    return out
