"""The coach: one last, better-aimed try for a Short's script that keeps failing its checks (Connor, 2026-12-22: "even coach
an agent if it gets stuck").

A script used to be dropped as soon as the same kind of problem came back after a rewrite, or the rewrites ran out: 7 of 22 in
the week to 2026-12-19, after about 10 Claude calls each. A rewrite was told what is wrong, but not which problem matters most, which
lines were fine, or what had been tried already. The coach puts that together from the checks' own answers, with one short
example of the fix, and the script gets one more rewrite and one more check.

No call of its own; the extra try costs about 2, once per Short, and only for a script that would be thrown away. Every check and
pass mark stays as it is, and a near miss still waits for Connor's thumbs up instead (script.hold_near_miss).
Shorts only: the cartoon maker has its own coach with its own rules (builder/write.py). Config "coach": false turns it off."""
import json
import re

from studio import db

# (what the problem looks like, what it is, how to get out of it). The first that matches the most stops is the one coached.
PLAYS = [
    (r"^narrative: (?:the formula|unit slip|the physics model)|\bcalculation|couldn't re-run",
     "the sum behind the answer doesn't come out",
     "Do the working again from the facts, one step at a time with units, then make the spoken answer match it. Example: if the sum gives "
     "0.03 meters, the line says \"about an inch\", not \"3 meters\"."),
    (r"^line \d+ is (?:unsupported|wrong)\b|needed a value no source",
     "a claim or number the facts don't back",
     "Don't reword it again: take that claim out and build the line on a number the facts do state. Example: \"clouds weigh as much as "
     "a small moon\" has no source, so the line becomes the fact's own number, \"that cloud holds about a million pounds of water\"."),
    (r"^narrative: ",
     "a step the listener is missing",
     "Say the missing thing in plain words one line earlier, and cut a line that adds nothing to make room. Example: before "
     "\"that's a hundred elephants\", the listener has to hear \"it holds about a million pounds\"."),
    (r"\boriginality \d|mass-produced|too close to the script",
     "it sounds like every other explainer of this question",
     "Change the picture the whole Short hangs on, not the wording. Example: instead of \"space is a vacuum, so sound can't travel\", "
     "\"your puppy would hear the Sun for 14 years after it went out\"."),
    (r"^critic: .*\bhook \d",
     "the opening doesn't stop anyone",
     "Write a new first line about something the listener has seen or touched, with the question or the number in the first four words. "
     "Example: \"How heavy is that fluffy white cloud over your house?\""),
    (r"^critic: .*\bcta \d|payoff|answer",
     "the answer doesn't land",
     "Say the real amount in one short line, then end on one plain sentence that says it again from a new side. Example: "
     "\"But air pushes back, so it lands at about 20. Air is your umbrella.\""),
    (r"^critic: ",
     "it drags",
     "Read it aloud and cut the line you would skip. Each line that stays says one new thing and leads into the next."),
]
OTHER = ("it broke a rule of the format", "Fix that rule first, then check the length and read the whole script aloud once.")


def on():
    try:
        from studio import config
        return config.general().get("coach", True) is not False
    except Exception:
        return True


def _key(video_id):
    return f"script_coached:{video_id}"


def state(video_id):
    """None (never coached), "due" (the next rewrite is the coached one) or "used"."""
    return db.get(_key(video_id)) if video_id is not None else None


def ask(video_id):
    """True when a script about to be dropped gets the coached try instead (once per Short)."""
    if video_id is None or not on() or state(video_id):
        return False
    db.put(_key(video_id), "due")
    print("[studio] the script is stuck: one more try, with coaching")
    return True


def due(video_id):
    return state(video_id) == "due"


def used(video_id):
    db.put(_key(video_id), "used")


def play(problems):
    """(what it is, how to get out of it) for the kind of problem behind most of these stops."""
    hits = [sum(bool(re.search(rx, str(p), re.I)) for p in problems) for rx, _w, _h in PLAYS]
    if not any(hits):
        return OTHER
    _rx, what, how = PLAYS[hits.index(max(hits))]
    return what, how


def advice(video_id, row):
    """The coaching added to the last rewrite, which starts from this failed version."""
    hard = json.loads(row["checks"] or "{}").get("hard_problems") or []
    what, how = play(hard)
    out = ["\n\nTHIS SCRIPT IS STUCK: the rewrites so far didn't get it through, and this is its last try. Change the approach where it's "
           "weak instead of patching the same words.",
           f"THE BIGGEST PROBLEM: {what}. {how}"]
    lines = [str(ln.get("text") or "") for ln in json.loads(row["structure"] or "{}").get("lines") or [] if isinstance(ln, dict)]
    if lines and row["hook"]:
        lines[0] = row["hook"]
    named = {int(n) for p in hard for n in re.findall(r"\blines? (\d+)", str(p))}
    if named:                                     # some lines are to blame, so the others are known to be fine
        fine = [f"\"{t}\"" for i, t in enumerate(lines, 1) if t and i not in named]
        if fine:
            out.append("No check complained about these lines, so keep them unless the fix needs them to change: " + " ".join(fine))
    tried = []
    for r in db.q("SELECT id, version, hook, checks FROM scripts WHERE video_id IS ? AND status='failed' ORDER BY version", video_id):
        if r["id"] != row["id"]:
            why = (json.loads(r["checks"] or "{}").get("hard_problems") or ["?"])[0]
            tried.append(f"- opened \"{r['hook']}\", stopped by: {' '.join(str(why).split())[:300]}")
    if tried:
        out.append("OTHER VERSIONS THAT FAILED TOO (don't go back to them):\n" + "\n".join(tried[-3:]))
    return "\n".join(out)
