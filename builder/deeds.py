"""A shot plan that contradicts itself is caught before anything is drawn (from the scoreboard's reasons, 2026-12-31).

Every shot carries the deed its words tell (beats.py: "clamps both hands over his mouth") and, apart from it, what the planner ordered: an action and each person's move. The last
look judges the picture against the deed. On the scoreboard's kept plans the two often said different things, and no drawing rule can mend that afterwards:

    another act   the deed is a kick and the plan orders knocking
    half an act   the deed has two acts ("clamps the parcel to his chest and drags the mailman out") and the plan orders one
    no act        one beat was cut over two shots, and the second shot carries the deed but no action for it
    own body      the deed puts hands on the doer's own body and nothing in the plan brings them there

These go to the shot planner as notes for its second try (write.shots), the same way missing people and things do. Nothing is changed in the plan, and it costs no call of its own.
Option "deed_check" (on)."""
import re

KINDS = ("action", "consequence", "problem")
IDLE = (None, "stand", "hold", "wait", "sit", "idle")
STATE = re.compile(r"\b(?:the|an?|its|his|her|their)\s+(?:wide[- ])?(open|closed|shut|broken|locked)\b|\b(?:stands?|sits?|lies?|waits?) (?:in|at|by|on|under|behind)\b", re.I)      # "the open door" is no opening
SELF = re.compile(r"\b(?:hands?|palms?|fingers?|fists?|arms?)\b[^.;]*?\b(?:over|on|onto|to|against|around|across|at)\b (?:his|her|their|its) (?:own )?"
                  r"(mouth|face|forehead|head|heart|chest|ears?|eyes?|backside|butt|belly|stomach|cheeks?|hair|neck|knees?|hips?)\b", re.I)
THEN = re.compile(r",? and (?:then )?|,? then |; |,? while (?=\w+s\b)", re.I)
ACTS = re.compile(r"^(?:\w+ly )?(\w+(?:s|es))\b(?! (?:is|are|was)\b)")      # a clause that starts with what somebody does: "drags the mailman out"
PASSIVE = ("stands", "sits", "lies", "waits", "stays", "is", "has", "looks", "watches", "stares", "smiles", "grins", "frowns", "glares", "shivers", "talks", "says", "listens", "does", "goes", "keeps", "feels", "hears", "thinks", "knows", "realizes", "notices", "sees", "wants", "tries",
           "arms", "hands", "legs", "eyes", "tears", "shoulders", "knees", "fingers", "boxes", "cookies", "others", "guests", "neighbors", "plates", "papers", "its", "his", "this", "always")


SPEAK = ("talk", "say", "tell", "ask", "yell", "shout", "scream", "whisper", "cry", "wail", "call", "answer", "beg", "sob", "laugh", "sing", "mutter", "explain", "announce", "order", "look", "stare", "watch", "smile", "grin", "frown", "glare",
         "stand", "sit", "wait", "hold", "keep", "stay", "listen", "think", "realize", "notice", "feel", "hear", "see", "want", "try", "go", "get", "start", "begin", "turn", "freeze", "stop")      # no order by that name is needed to show it


OWN = re.compile(r"^\W*\w+ (?:\w+ )?(?:to |onto |on |with |up |out |down )?(?:his|her|their|its|both|one|an?) (?:own )?(?:head|arms?|hands?|fists?|feet|foot|legs?|knees|shoulders|eyes|mouth|lips|hips|body|back|face|finger|fingers)\b", re.I)      # "shakes his head", "drops to his knees": a move of one's own body, not an action on something ("kicks the door with her foot" is one)


FACE = re.compile(r"^\W*\w+ (?:\w+ )?(?:his|her|their|its|both|an?) (?:own )?(?:lips|mouth|eyes|eyebrows?|brows?|jaw|teeth|nose|face)\b", re.I)


def _moves():
    """The moves of the body alone that can be ordered by name (stage.DOES and the tested set)."""
    from builder import stage, stock
    return {str(k) for k in (*stage.DOES, *stock.MOVES)}


def _known():
    """The first word of every action that is done to something or somebody (action.VERBS)."""
    from builder import action
    return {str(k).split()[0] for k in action.VERBS}


def lost(x):
    """Why the plan of this shot can't show its deed at all, or "": nobody there, the one who does it not there, that one only standing while others act, or an act that can be ordered by its own name and wasn't."""
    from builder import lessons
    deed, doer = str(x.get("deed") or "").strip(), x.get("doer")
    if not deed or not doer or x.get("when", "now") != "now" or x.get("kind") == "transition":
        return ""
    cast = [c for c in x.get("cast") or [] if isinstance(c, dict)]
    me = next((c for c in cast if c.get("who") == doer), None)
    if not cast:
        return f"nobody is in the picture. {doer} has to be seen there: {deed}"
    if me is None:
        return f"{doer} isn't in the cast, and it is {doer} who does it: {deed}. Put {doer} in (instead of whoever the words don't name) with that act"
    mine = [a for a in _does(x) if a.get("who") == doer]
    moves = [m for m in (me.get("does"), (me.get("next") or {}).get("does")) if m not in IDLE]
    verb = lessons._verb(deed)
    if not mine and not moves and not FACE.match(deed) and (verb not in SPEAK or verb in _moves() and verb not in IDLE):      # "screams" is said AND can be ordered; "presses his lips shut" is a face, which is the mood
        return f"{doer} only stands there" + (", while somebody else acts" if _does(x) else "") + f". {doer} has to do it: {deed}"
    if verb and verb not in SPEAK and not mine and verb in _known() and verb not in {str(m).split()[0] for m in moves} and not OWN.match(deed):          # something is done to a thing or a person, and only a move of the body was ordered
        return f"what has to be seen is \"{verb}\" ({deed}), and {doer} only has the move \"{moves[0] if moves else 'stand'}\": order it as an action, with what it is done to"
    return ""


def _there(x):
    """Is the one who does it in this shot's picture at all? A shot with nobody, or without them, never shows their deed, not even as the second shot of its beat (story 37: "to see the smoke," with an empty cast)."""
    return any(isinstance(c, dict) and c.get("who") == x.get("doer") for c in x.get("cast") or [])


def flagged(script, most=8):
    """{shot number from 1: what its plan lacks} for the shots whose plan can't show their deed, the big ones first. For one more try at just those shots."""
    if not on():
        return {}
    shots = [x for s in script.get("scenes") or [] for x in s.get("shots") or []]
    rows = [(n, x, why) for n, x in enumerate(shots, 1) if (why := lost(x)) and not (_there(x) and n > 1 and (shots[n - 2].get("deed") or "") == (x.get("deed") or "") and not lost(shots[n - 2]))]
    return {n: f"The plan doesn't perform it. {why}" for n, x, why in sorted(rows, key=lambda r: (not r[1].get("big"), r[0]))[:most]}


def on():
    from builder import options
    return bool(options.all().get("deed_check", 1))


def acts(deed):
    """The separate acts a deed asks for, as its clauses: ["clamps the parcel to his chest with one arm", "drags the mailman outside by the sleeve"]. What somebody merely is or looks
    like while doing it is no act of its own."""
    parts = [p.strip(" ,.") for p in THEN.split(str(deed or "")) if p and p.strip(" ,.")]
    return [p for p in parts if (m := ACTS.match(p)) and m.group(1).lower() not in PASSIVE]


def beside(x):
    """The action a plan orders for the doer although the deed is a move of the own body alone and doesn't name that act ("ducks down with his whole body" planned as throwing the paper at the
    wall; "throws both arms up in a cheer" as clutching the paper: cartoon 77, shots 10, 25 and 38), as "do what to", or "". The hands are then busy with something the story never told."""
    deed, doer = str(x.get("deed") or "").strip().lower(), x.get("doer")
    first = re.match(r"\W*(\w+)", deed)
    if not deed or not doer or not first:
        return ""
    verb = re.sub(r"(?:es|s)$", "", first.group(1))
    solo = bool(OWN.match(deed)) or any(m == verb or m.startswith(verb + " ") for m in _moves())
    if not solo or " and " in deed or THEN.search(deed):
        return ""
    from builder import action
    names = lambda k: {w for n in (str(k).lower(), *(w for w, v in action.SAID_AS.items() if v == k), *CALLED.get(k, ())) for w in n.split()}      # noqa: E731
    for a in _does(x):
        do, what = str(a.get("do") or ""), a.get("what")
        if a.get("who") != doer or not do or not what or do.split()[0] == verb or do.split()[0][:4] in deed or a.get("to") in _people(x):
            continue
        if not any(re.search(rf"\b{re.escape(n)}", deed) for n in names(what)):      # something is done with a thing the deed never names: that isn't how this move is made
            return " ".join(str(v) for v in (do, what, a.get("to") and f"to {a['to']}") if v)
    return ""


CALLED = {"notice": ("letter", "page", "paper", "bill", "sheet"), "parcel": ("box", "package"), "floor": ("ground",)}


def _people(x):
    return {c.get("who") for c in x.get("cast") or []}


def _does(x):
    return [a for a in x.get("action") or [] if isinstance(a, dict) and not a.get("kept")]


def of(x, place, before=None):
    """What contradicts the deed in one planned shot: [notes]. before = the shot in front of it."""
    from builder import action
    deed = str(x.get("deed") or "").strip()
    if not deed or x.get("kind") not in KINDS:
        return []
    have, out, label = _does(x), [], f"shot \"{x['say'][:40]}\" has to show: {deed[:110]}."
    if before is not None and (before.get("deed") or "") == deed and not have and _does(before):
        return [f"{label} The shot before shows the same and has the action; this one has none. Give it the action that is the second half of it or its result, or cut these words as one shot"]
    if lost(x) and not (_there(x) and before is not None and (before.get("deed") or "") == deed and not lost(before)):      # the second shot of a beat may show what it led to, with the one who did it
        return [f"shot \"{x['say'][:40]}\": {lost(x)}"]
    plain = STATE.sub(" ", deed)
    try:
        missing = [m.group(1) for t in action.problems(dict(x, say=plain), place) if (m := re.search(r'does "([^"]+)"', t))]
    except Exception:                                               # a note is a help: a shot the action reader can't take is planned without it
        missing = []
    if missing and have:
        out.append(f"{label} That is \"{missing[0]}\", and the action ordered is \"{have[0].get('do')}\": order the action the deed tells")
    elif missing:
        out.append(f"{label} That is \"{missing[0]}\", and no action is ordered for it")
    extra = beside(x)
    if not out and extra:
        out.append(f"{label} That is a move of {x.get('doer')}'s own body and nothing else. The action ordered for them (\"{extra}\") is another act, which the story doesn't tell here: leave it out, order the move as "
                   "their \"does\", and what they have in the hand stays in \"holds\"")
    several = acts(deed)
    who = next((c for c in x.get("cast") or [] if c.get("who") == x.get("doer")), None)
    both = bool(who and who.get("does") not in IDLE and (who.get("next") or {}).get("does") not in (None, *IDLE))       # a move and the one after it: two acts are ordered
    if not out and len(several) > 1 and len(have) + (2 if both else 1 if who and who.get("does") not in IDLE else 0) < len(several):
        out.append(f"{label} That is {len(several)} acts (" + " / ".join(a[:45] for a in several[:3]) + "), and the plan orders fewer. Order each one, in the order they happen: "
                   "as that person's \"does\" and then their \"next\", or as an action")
    m = SELF.search(deed)
    doer = x.get("doer")
    if not out and m and not any(a.get("to") == a.get("who") or a.get("to") == doer for a in have):
        out.append(f"{label} Hands go to their own {m.group(1).lower()}: order an action by {doer or 'that person'} whose \"to\" is {doer or 'that person'} too, not a general move")
    aim, names = str(x.get("object") or "").lower().strip(), {c.get("who") for c in x.get("cast") or []}
    wrong = next((a for a in have if a.get("who") == doer and a.get("to") in names and a.get("to") not in (aim, doer)), None)
    if not out and wrong and aim in names and aim != doer and not re.search(rf"\b{re.escape(str(wrong['to']))}\b", deed.lower()):        # done to the wrong one of the people there
        out.append(f"{label} It is done to {aim}, and the action ordered goes to {wrong['to']}: give it \"to\": \"{aim}\"")
    return out


def aimed(script):
    """The same script where an act that the beat does to one person, and the plan sent to another one in the picture, goes to the right one. After the planner had its chance."""
    if not on():
        return script
    for s in script.get("scenes") or []:
        for x in s.get("shots") or []:
            aim, doer, deed = str(x.get("object") or "").lower().strip(), x.get("doer"), str(x.get("deed") or "").lower()
            names = {c.get("who") for c in x.get("cast") or []}
            if not deed or aim not in names or aim == doer:                 # also while talking: "points at the mailman"
                continue
            for a in x.get("action") or []:
                if a.get("who") == doer and a.get("to") in names and a.get("to") not in (aim, doer) and not re.search(rf"\b{re.escape(str(a['to']))}\b", deed):
                    a["to"] = aim
                    x.setdefault("mended", []).append(f"done to {aim}")
    return script


def problems(script, most=3):
    """Notes for the planner about shots whose plan doesn't perform their deed, the big ones first; [] when it's off or all is well."""
    if not on() or not script.get("scenes"):
        return []
    out, before = [], None
    for s in script["scenes"]:
        for x in s["shots"]:
            out += [(not x.get("big"), t) for t in of(x, s["place"], before)]
            before = x
    return [t for _, t in sorted(out, key=lambda r: r[0])][:most]
