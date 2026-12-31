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


def on():
    from builder import options
    return bool(options.all().get("deed_check", 1))


def acts(deed):
    """The separate acts a deed asks for, as its clauses: ["clamps the parcel to his chest with one arm", "drags the mailman outside by the sleeve"]. What somebody merely is or looks
    like while doing it is no act of its own."""
    parts = [p.strip(" ,.") for p in THEN.split(str(deed or "")) if p and p.strip(" ,.")]
    return [p for p in parts if (m := ACTS.match(p)) and m.group(1).lower() not in PASSIVE]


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
    plain = STATE.sub(" ", deed)
    try:
        missing = [m.group(1) for t in action.problems(dict(x, say=plain), place) if (m := re.search(r'does "([^"]+)"', t))]
    except Exception:                                               # a note is a help: a shot the action reader can't take is planned without it
        missing = []
    if missing and have:
        out.append(f"{label} That is \"{missing[0]}\", and the action ordered is \"{have[0].get('do')}\": order the action the deed tells")
    elif missing:
        out.append(f"{label} That is \"{missing[0]}\", and no action is ordered for it")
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
