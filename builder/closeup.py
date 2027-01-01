"""A close look when the action can't be drawn (Connor's pick, 2026-12-30).

In "You Tipped the Pizza Guy $900" eight broken shots were planned again; five came back as the same picture ("the two are identical; neither shows the palm"), and fifteen more broken
shots never got a turn. A film that can't show a hand doing something cuts to what it CAN show: the note in close-up, or the face of the one it happens to. That is what this does, by code
and without a call:

    insert      the shot has something with writing on it (a phone, a sign, a bill) and nobody does anything to anybody: the camera goes close on that thing
    reaction    otherwise: close on the person it happens to (or, when it happens to nobody, the one who does it), with the face the plan gave them, and nobody half-doing an action

It is only offered where a repair had nothing better: when the new plan is the old picture again or doesn't perform the action either (quality.refused), and for broken shots that would
have waited for a turn that doesn't come. The new picture is drawn, looked at next to the old one like every repair, and stays only when it tells the words better (quality.settle): a
clean reaction instead of a muddled action, never the other way round. Option "closeup" (on)."""
import json

CAUSES = ("acting", "relationship", "asset", "character")      # it wasn't done, or can't be: a look from nearer at what is there. A wrong plan, place or time isn't mended by coming closer
EXTRA = 6                       # broken shots a round takes on this way beside the ones planned again (worker.MOST_REPAIRS)
CALM = ("stand", "gasp", "cry", "panic", "facepalm", "think", "shrug", "laugh", "sit", "kneel", "sleep")      # what a face in close-up can go with


def on():
    from builder import options
    return bool(options.all().get("closeup", 1))


def plan(shot):
    """The shot as a close look, or None when there is nothing to come close to (or it is one already)."""
    cast, things = shot.get("cast") or [], shot.get("things") or []
    names = [c["who"] for c in cast]
    new = [a for a in shot.get("action") or [] if isinstance(a, dict) and not a.get("kept")]
    kept = [a for a in shot.get("action") or [] if isinstance(a, dict) and a.get("kept")]      # carried, sitting on, wrapped in: how they are, not what they do
    cam = shot.get("camera") or {}
    written = next((t for t in things if str(t.get("text") or "").strip() and t.get("spot")), None)
    between = any(a.get("to") in names and a.get("who") in names for a in new)
    out = json.loads(json.dumps(shot))
    out.pop("fix", None), out.pop("trouble", None), out.pop("caption_y", None)
    calm = lambda c: dict(c, does=c["does"] if c.get("does") in CALM else "stand", next=None)      # noqa: E731
    if written and not between and cam.get("shot") != "thing":
        out.update(camera={"shot": "thing", "move": "push", "on": written["spot"], "from": "front"}, action=kept, cast=[calm(c) for c in out.get("cast") or []])
        return out
    if not names:
        return None
    if not told(shot, names, new):
        return None
    who = next((a["to"] for a in new if a.get("to") in names), None) or next((a["who"] for a in new if a.get("who") in names), None) or (cam.get("on") if cam.get("on") in names else names[0])
    if cam.get("shot") in ("close", "face") and cam.get("on") == who and not new:
        return None
    out.update(camera={"shot": "close", "move": "push", "on": who, "from": "front"}, action=kept, cast=[calm(c) for c in out.get("cast") or []])
    return out


def told(shot, names, new):
    """False when a face from near can't tell this shot. In cartoon 72 (2027-01-01) all four close looks were put back: "only B shows both arms thrown up", "B shows both people reacting
    to each other; A shows only Gus", "A lacks the brother-in-law". So none where the story needs two people in the picture (the beat's "must"), and none where what is told is a move
    of the whole body with nothing else going on: the close look cuts exactly that off."""
    must = [w for w in ((shot.get("must") or {}).get("people") or []) if w in names]
    if len(must) > 1:
        return False
    doer = shot.get("doer") if shot.get("doer") in names else must[0] if must else None
    moves = [c.get("does") for c in shot.get("cast") or [] if c.get("who") == doer]
    return bool(new) or not doer or all(d in CALM or not d for d in moves)


def _shot(script, n):
    from builder import quality
    s, i = quality.nth(script, n)
    return s, i


def instead(old_script, script, wrong, why, cause, refused, waiting, problems, tried=None):
    """(script, refused, the shots that got a close look) for one round of repairs. old_script = the cartoon as it is; script = with the new plans (or None when none came back);
    refused = {shot: why its new plan isn't drawn}; waiting = broken shots without a turn; problems = the last check's. wrong, why and cause are filled in for the shots taken on."""
    from builder import diagnose, quality
    if not on() or not old_script.get("scenes"):
        return script, refused, []
    script = script if script and script.get("scenes") else json.loads(json.dumps(old_script))
    refused, done = dict(refused), []
    seen_before = lambda n, p: any(quality.same(x, p) for x in (tried or {}).get(n, []))      # noqa: E731

    def take(n):
        (a, i), (b, j) = _shot(script, n), _shot(old_script, n)
        p = plan(b["shots"][j])
        if not p or quality.same(b["shots"][j], p) or seen_before(n, p):
            return False
        a["shots"][i] = p
        done.append(n)
        return True
    for n in sorted(refused):
        if cause.get(n) in CAUSES and take(n):
            wrong[n] = (wrong.get(n, "") + " No other picture of it was found, so: a close look at what can be shown.").strip()
            del refused[n]
    for n in list(waiting)[:EXTRA]:
        said = [p for p in problems or [] if p.get("shot") == n and p.get("level") == "major"]
        if not said or n in wrong:
            continue
        text = " ".join(p["what"] for p in said if p.get("what")).strip()
        kind = diagnose.sort(text, None, next((p.get("fault") for p in said if p.get("fault")), None))
        if kind in CAUSES and take(n):
            wrong[n], why[n], cause[n] = text + " It had no turn at a new plan, so: a close look at what can be shown.", text, kind
    return script, refused, done
