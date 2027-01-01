"""Only stories that can be shown (Connor's pick, 2026-12-27). Cartoon 30 was a story about a drill, and no drawing of a drill was ever good enough; 1 of its 9 big jokes was clear in the
test pictures, 1 of 7 in cartoon 29. Both were recorded and drawn anyway, and both came out worse than the cartoons before them.

    refused()   what was tried and couldn't be drawn. It's on the lists every idea, plan and story is written from (stage.menu), as something no story may need
    ready()     right after the story plan, before a word is written: every storyline names what it can't do without ("needs"). One that needs something that can't be drawn is out, what
                nobody tried yet is learned now, and the best storyline that is left is told
    seen()      right before the voice: when most of the big moments still can't be understood from their test pictures, after every other way to draw and say them, the story isn't made
Both raise NotShown; worker.py then drops the story and takes the next idea, MOST_DROPPED stories in a row at most. What wasn't tried (no calls, no Blender, a step that broke) never drops a story."""
from builder import artist, db, diagnose, jokes, options

MOST_DROPPED = 3                # stories in a row; then something else is wrong, and Connor hears about it
NEEDS = 4                       # things one storyline can't do without
LISTED = 40
KINDS = ("thing", "place", "person")


class NotShown(Exception):
    """This story can't be told in pictures. Not an error: the next idea gets its turn."""


def on():
    return bool(options.all()["only_shown"])


def _rows():
    """What was tried and isn't good enough to use, the newest first."""
    return [r for r in db.q("SELECT * FROM drawings WHERE tries>0 AND state IN ('failed','wanted') ORDER BY id DESC") if not diagnose._known(r["name"])]


def refused():
    """The line for the lists, or "" while there's nothing."""
    names = [r["name"] for r in _rows()][:LISTED] if on() else []
    return ("\nTRIED, AND IT CAN'T BE DRAWN: " + ", ".join(names) + ". Never build a story on one of these, or on the same thing under another name: not as its main object, not in a big moment, not in the ending.") if names else ""


SHOWN_ANYWAY = ("wink",)        # refused as a move to learn, but drawn from the shot's words since 2027-01-01 (the eye nearest to us shuts)


def named(text):
    """[(name, pattern)] of what was tried and can't be drawn and is named in these words ("winked" names "wink")."""
    import re
    out = []
    try:
        rows = _rows()
    except Exception:                                               # no library yet
        rows = []
    for r in rows:
        name = str(r["name"] or "").lower().strip()
        if not name or name in SHOWN_ANYWAY or name in [n for n, _ in out] or any(name in artist._built_in(k) for k in KINDS):
            continue
        pat = re.compile(rf"\b{re.escape(name)}(?:s|es|ed|d|ing)?\b", re.I)
        if pat.search(text or ""):
            out.append((name, pat))
    return out


def can(name):
    """True when there's a drawing for it, False when it was tried and didn't work, None when nobody tried yet. The last word says what a thing is: a giant drill is a drill."""
    name = artist.bare(name)
    if not name or diagnose._known(name) or any(name in artist._built_in(k) for k in KINDS):
        return True
    last = lambda n: n.split()[-1]      # noqa: E731
    if any(last(n) == last(name) for n in artist.ready("thing")):   # he learned one since
        return True
    bad = [r for r in _rows() if r["kind"] in KINDS]
    if any(r["name"] == name for r in bad):                         # a drill truck, though there is a truck
        return False
    if diagnose._known(last(name)):
        return True
    return False if any(last(r["name"]) == last(name) for r in bad if r["kind"] == "thing") else None      # people aren't: a giant arm man says nothing about a delivery man


def needs(raw):
    """What a storyline can't do without, from Claude's answer."""
    out = []
    for x in raw if isinstance(raw, list) else []:
        x = {"kind": "thing", "name": x} if isinstance(x, str) else x
        name = artist.bare(x.get("name")) if isinstance(x, dict) else ""
        if name and x.get("kind") in KINDS and name not in [n["name"] for n in out]:
            out.append({"kind": x["kind"], "name": name, "look": " ".join(str(x.get("look") or "").split())[:400]})
    return out[:NEEDS]


def ready(video_id, plot, beat=lambda s: None, keep=0):
    """The plan with a storyline first that can be drawn. Up to one round of learning per storyline, within what a cartoon may spend on it. Raises NotShown when none is left."""
    lines = (plot or {}).get("lines") or []
    if not on() or not lines or plot.get("shown"):
        return plot
    if "blocked" not in plot:
        good, blocked = [], []
        for x in lines:
            (blocked if any(can(n["name"]) is False for n in x.get("needs") or []) else good).append(x)
        good.sort(key=lambda x: (bool(x.get("weak")), any(can(n["name"]) is None for n in x.get("needs") or [])))      # one that holds together, then what's on the lists already, else the order they were rated in
        for x in list(good):
            new = [n for n in x.get("needs") or [] if can(n["name"]) is None]
            if new:
                artist.learn(artist.want(new, video_id), beat, keep=keep, video_id=video_id)
            if not any(can(n["name"]) is False for n in x.get("needs") or []):
                good = [x] + [y for y in good if y is not x]
                break
            good.remove(x)
            blocked.append(x)
        plot = dict(plot, lines=good, shown=True) if good else dict(plot, blocked=sorted({n["name"] for x in blocked for n in x.get("needs") or [] if can(n["name"]) is False}))
        db.merge_meta(video_id, plan=plot)                          # settled: a restart doesn't pay for it again
    if plot.get("blocked"):
        raise NotShown("I can't draw what every version of it needs: " + ", ".join(plot["blocked"]))
    return plot


def seen(video_id, draft):
    """Raises NotShown when most of what the finished story stands on can't be understood from its test pictures."""
    got = db.video(video_id)["meta"].get("drawable") or {}
    notes = got.get("jokes") or [] if got.get("story") == draft["story"] else []
    bad = jokes.unclear(notes) if on() else []
    if bad:
        raise NotShown(f"{len(bad)} of its {len(notes)} big moments can't be understood from the picture: " + "; ".join(f"\"{n['words']}\"" for n in bad)[:300])
