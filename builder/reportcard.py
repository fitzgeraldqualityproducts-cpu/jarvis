"""What the cartoon maker really draws well, from its own finished cartoons (Connor's pick, 2026-12-28: "Report card and practice exam").

The lists the stories are written from (stage.menu) name every action, pose and thing as if all of them came out equally well. They don't: the last check of every cartoon marks each shot
(audit.py), and for ten cartoons the big jokes kept landing on actions that had failed before. This module reads those marks back:

count()     {(kind, name): [marks]} over the latest cartoons that were checked shot by shot. kind = action (somebody does it to something), pose (what a body does alone), thing
card()      each of them as "well", "mixed" or "badly", once it was seen often enough to say
menu()      that, in a few lines, for whoever writes the story, plans the shots or asks whether a line can be drawn
wanted()    what stories ask for most and comes out worst: the order the practice exam (exam.py) and any fix should take them in
moments()   the big moments of the latest stories as their test pictures came out, the stories that were dropped for them too (Connor, 2026-12-28: "is it actively learning from dropped
            plans and why jokes dont work"). A dropped story kept every verdict and nobody read one again: on 2026-12-28 four stories in a row were dropped for the same reason
lessons()   that in a few lines: how many couldn't be seen, of which kind, and the newest as examples

Only the latest cartoons count, so an action that was mended earns a better line by itself, and one the stories avoid drops off the card and gets another chance.
No Claude calls. Option "report_card" (on)."""
import re

from builder import audit, db

LATEST = 10                     # cartoons that count
ENOUGH = 3                      # shots before anything is said about an action, a pose or a thing
WELL, BADLY = .67, .34          # the share of its shots that worked
MARK = {"action": ("action", "contact"), "pose": ("action",), "thing": ("object",)}     # which marks say how it came out
QUIET = ("stand", "hips", "hold", "point", "shrug", "look around", "wave", "nod", "shake head", "think", "talk", "walk")      # in nearly every shot: they say nothing
SHOWN = 14                      # names in a line of the menu at most
STORIES = 12                    # stories whose big moments count, the dropped ones too
EXAMPLES = 6                    # of them shown word for word
KIND = {"relationship": "two things that had to be joined weren't: somebody or something on, in, under, on top of, aimed at or handed to another; a crowd doing one thing together",
        "camera": "it was there, but hidden, cut off, far away or tiny", "asset": "there was no drawing of the thing or place", "acting": "the body didn't do what the words say",
        "position": "somebody or something stood in the wrong spot", "plan": "another picture was planned than the words tell", "character": "the wrong person, or one too few"}


def names(shot):
    """{(kind, name)} of what one planned shot asks the drawing for."""
    out = {("action", a["do"]) for a in shot.get("action") or [] if isinstance(a, dict) and a.get("do") and not a.get("kept")}
    for c in shot.get("cast") or []:
        nxt = c.get("next")
        for d in (c.get("does"), nxt.get("does") if isinstance(nxt, dict) else nxt[0] if isinstance(nxt, (list, tuple)) and nxt else None):
            if d and d not in QUIET:
                out.add(("pose", d))
        if c.get("holds"):
            out.add(("thing", c["holds"]))
    out |= {("thing", t["kind"]) for t in shot.get("things") or [] if isinstance(t, dict) and t.get("kind")}
    return out


def _worked(kind, marks):
    return all(marks.get(k, 0) > audit.GOOD for k in MARK[kind])


def read(script, look, into=None):
    """Adds one checked cartoon: {(kind, name): [True|False for each shot it was in]}."""
    into = {} if into is None else into
    marks = (look or {}).get("audit") or {}
    shots = [x for s in (script or {}).get("scenes") or [] for x in s.get("shots") or []]
    for n, x in enumerate(shots, 1):
        for r in x.get("refused") or []:                            # planned, and the drawing step couldn't do it at all
            if isinstance(r, dict) and r.get("do"):
                into.setdefault(("action", str(r["do"]).split()[0] if r["do"] else ""), []).append(False)
        row = marks.get(str(n))
        if not (isinstance(row, dict) and isinstance(row.get("marks"), dict)):
            continue
        for kind, name in names(x):
            into.setdefault((kind, name), []).append(_worked(kind, row["marks"]))
    return into


def moments(latest=STORIES):
    """[{"video", "dropped", "finished", "words", "clear": bool, "wrong", "fault", "shows"}] the newest story first."""
    out = []
    for v in db.q("SELECT id, state, meta FROM videos WHERE meta LIKE '%\"jokes\"%' ORDER BY id DESC LIMIT ?", latest):
        meta = db.loads(v["meta"], {}) or {}
        for j in (meta.get("drawable") or {}).get("jokes") or []:
            if isinstance(j, dict) and j.get("words") and j.get("state"):
                out.append({"video": v["id"], "dropped": bool(meta.get("not_shown")), "finished": bool((meta.get("look") or {}).get("audit")), "words": str(j["words"]), "clear": j["state"] != "open",
                            "wrong": " ".join(str(j.get("wrong") or "").split()), "fault": j.get("fault") or "", "shows": str(j.get("shows") or "")})
    return out


def _named(shows):
    """{(kind, name)} in what a test picture was planned as ("gus duck down; bed"): the words of the lists that are in it."""
    from builder import action, stage
    text, out = shows.lower(), set()
    for kind, words in (("action", action.VERBS), ("pose", [d for d in stage.DOES if d not in QUIET]), ("thing", stage.THINGS)):
        out |= {(kind, w) for w in words if re.search(rf"(?<![\w-]){re.escape(w)}(?:e?s)?(?![\w-])", text)}
    return {(k, n) for k, n in out if k != "pose" or ("action", n) not in out}


def count(latest=LATEST):
    out = {}
    for v in db.q("SELECT script, meta FROM videos WHERE meta LIKE '%\"audit\"%' ORDER BY id DESC LIMIT ?", latest):
        read(db.loads(v["script"], {}), (db.loads(v["meta"], {}) or {}).get("look"), out)
    for m in moments():                                             # a story that was never drawn was still tried: its big moments, as test pictures
        if not m["finished"] and m["shows"]:
            for key in _named(m["shows"]):
                out.setdefault(key, []).append(m["clear"])
    return out


def lessons(rows=None):
    """What the latest stories' big moments teach, for whoever plans or writes the next one; "" while there's nothing."""
    rows = moments() if rows is None else rows
    lost = [m for m in rows if not m["clear"]]
    if len(rows) < 4 or not lost:
        return ""
    stories, dropped = len({m["video"] for m in rows}), len({m["video"] for m in rows if m["dropped"]})
    kinds = {}
    for m in lost:
        kinds[m["fault"]] = kinds.get(m["fault"], 0) + 1
    out = [f"\nWHY BIG MOMENTS FAILED in the last {stories} stories: {len(lost)} of {len(rows)} couldn't be understood from their picture"
           + (f", and {dropped} of those stories were dropped for it" if dropped else "") + ". What went wrong, the most frequent first:"]
    out += [f"- {n} times: {KIND[k]}" for k, n in sorted(kinds.items(), key=lambda r: -r[1]) if k in KIND]
    seen = [m for m in lost if m["wrong"]][:EXAMPLES]
    if seen:
        out.append("The newest of them, as told and as the picture came out:")
        out += [f"- \"{m['words'][:90]}\" -> {m['wrong'][:150]}" for m in seen]
    out.append("Learn the kind of moment, not these words. A big moment that works is one or two people and one thing, close together, doing one plain thing that reads with the sound off. "
               "Don't build one on the kinds that keep failing above; tell that step of the story with a moment of the kind that works.")
    return "\n".join(out)


def card(counted=None):
    """{(kind, name): ("well"|"mixed"|"badly", shots that worked, shots)} for what was seen often enough."""
    out = {}
    for key, rows in (count() if counted is None else counted).items():
        if len(rows) >= ENOUGH:
            share = sum(rows) / len(rows)
            how = "well" if share >= WELL else "badly" if share < BADLY else "mixed"
            if how == "badly" and key[0] == "pose":                 # a pose in a shot that failed may only have stood in for an action nobody planned: that doesn't make the pose bad
                how = "mixed"
            out[key] = (how, sum(rows), len(rows))
    return out


def wanted(counted=None):
    """[(kind, name, shots that failed, shots)] the most-asked failures first."""
    rows = [(k, n, t - g, t) for (k, n), (how, g, t) in card(counted).items() if how != "well"]
    return sorted(rows, key=lambda r: (-r[2], r[0], r[1]))


def on():
    from builder import options
    return bool(options.all().get("report_card", 1))


def menu(counted=None):
    """A few lines for the lists stories and shots are written from, or "" while there is too little to say."""
    if counted is None and not on():
        return ""
    try:
        got, more = card(counted), lessons() if counted is None else ""
    except Exception as e:                                          # the card is a help: a story is written without it too
        print(f"(cartoon: no report card: {e})", flush=True)
        return ""
    from builder import odds
    try:
        by_pair = odds.lines() if counted is None else ""           # the same marks, counted by what the action is done to: one list, the pair before the word
    except Exception as e:
        by_pair = ""
        print(f"(cartoon: no report card by pair: {e})", flush=True)
    if not got:
        return by_pair + more

    def line(how, kinds):
        both = {}
        for (k, n), (h, g, t) in got.items():                       # "carry" as an action and as a pose is one word to whoever writes
            if k in kinds:
                was = both.get(n, (0, 0, False))
                both[n] = (was[0] + g, was[1] + t, was[2] or h == "badly")
        rows = []
        for n, (g, t, bad) in both.items():
            said = "well" if g / t >= WELL else "badly" if g / t < BADLY and bad else "mixed"
            if said == how:
                rows.append((n, g, t))
        return ", ".join(f"{n} ({g} of {t})" for n, g, t in sorted(rows, key=lambda r: (-r[2], r[0]))[:SHOWN])
    out = ["\nHOW IT REALLY CAME OUT in the latest finished cartoons (shots where a viewer saw it, of the shots that needed it):"]
    for how, said in (("well", "comes out well"), ("mixed", "hit and miss"), ("badly", "rarely comes out")):
        acts, things = line(how, ("action", "pose")), line(how, ("thing",))
        if acts or things:
            out.append(f"- {said}: " + "; ".join(t for t in (acts and "doing: " + acts, things and "things: " + things) if t))
    out.append("A big joke and the ending each stand on something that comes out well. What is hit and miss or rarely comes out may be in the story, but never as the one thing a big joke or the ending "
               "depends on: there, tell the moment with what comes out well, or when nothing fits with the best of what is hit and miss. What isn't named here hasn't been tried often enough to say.")
    return "\n".join(out) + by_pair + more
