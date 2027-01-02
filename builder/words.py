"""Where the caption stands in each shot (Connor's pick, 2026-12-30).

The words always stood on one line, 62% down the picture: where hands, and what they hold, mostly are. In "You Tipped the Pizza Guy $900" four shots lost what they were about under them
(the house key, the hand on her heart, the pizza, the YOU OWE $18 sign). For shots with an action the camera already keeps the touch off that line (action._clear_of_words); a thing that is
only held or shown was never measured.

Now the rehearsal says how far down the picture every face and every thing is (blender_worker.measure, "rows"), and the caption takes the line that covers least of what the shot is
about: its own line when that is free, else a little lower, else higher. A face is never covered for a thing. One line for a whole phrase: words don't jump while they're read (compose.py).
Nothing is drawn again for it and it costs no calls. Option "caption_moves" (on); 0 = always the one line."""

HOME = .62                      # compose.CAPTION_Y
LINES = (HOME, .735, .5)        # the lines a caption may stand on: its own, lower (still above TikTok's own text, which starts near 80%), higher
HALF = .062                     # half the height of two lines of words, in picture heights
TEXT = ("sign", "paper", "phone", "screen", "tag", "letter", "note", "card", "page", "bill", "receipt", "slip")


def on():
    from builder import options
    return bool(options.all().get("caption_moves", 1))


def _over(band, y):
    """How much of a band of the picture (from, to; 0 = top) lies under a caption on line y: 0 to 1 of the band."""
    lo, hi = band
    if hi - lo < .01:
        lo, hi = lo - .005, hi + .005
    return max(0.0, min(hi, y + HALF) - max(lo, y - HALF)) / (hi - lo)


def matter(shot, seen, acts=()):
    """{"faces": [bands], "things": [bands]}: what this shot is about and where it is, from what the rehearsal saw. Things: what somebody holds, what the plan says has to be seen
    (beats.py, "must"), what carries writing, and where hands touch."""
    seen = dict(seen or {})
    things = seen.pop("", {}) or {}
    seen.pop("*", None)
    must = [str(t).lower() for t in ((shot.get("must") or {}).get("things") or [])]
    held = [str(c["holds"]).lower() for c in shot.get("cast") or [] if c.get("holds")]
    written = [str(t.get("kind")).lower() for t in shot.get("things") or [] if t.get("text")]
    out = {"faces": [tuple(r["rows"]) for r in seen.values() if isinstance(r, dict) and r.get("rows") and r.get("in", 0) > .3], "things": []}
    for name, r in things.items():
        if not r.get("rows") or r.get("in", 0) < .3:
            continue
        low = name.lower()
        kind = low.split(" ", 2)[-1] if low.startswith("held ") else low.removeprefix("thing ")
        big = r["rows"][1] - r["rows"][0] > .45                     # a couch, a wall of boxes: scenery that the words may stand on
        if not big and (low.startswith("held ") or kind in held or any(kind == m or kind in m or m in kind for m in must) or kind in written or any(kind.startswith(t) for t in TEXT) and kind in written + must + held):
            out["things"].append(tuple(r["rows"]))
    out["things"] += [(r["row"], r["row"]) for r in acts or [] if isinstance(r, dict) and not r.get("end") and isinstance(r.get("row"), (int, float)) and 0 < r["row"] < 1]
    return out


def line(what):
    """The caption's line for a shot: HOME unless something the shot is about lies under it and another line covers clearly less."""
    if not what or not (what.get("things") or what.get("faces")):
        return HOME
    cost = lambda y: 3 * sum(_over(b, y) for b in what.get("faces") or []) + 2 * sum(_over(b, y) for b in what.get("things") or [])      # noqa: E731
    here = cost(HOME)
    if here < .25:                                                  # a corner of something: not worth words that wander
        return HOME
    best = min(LINES[1:], key=cost)
    return best if cost(best) < here - .25 and not any(_over(b, best) > .3 for b in what.get("faces") or []) else HOME


def lines(whats, gap=2):
    """The line of every shot in a row of shots (what matter() said, or None). A shot or two between moved captions goes along when no face is under that line there:
    words that hop down, up and down again are a glitch of their own."""
    out = [line(w) for w in whats]
    i = 0
    while i < len(out):
        if out[i] == HOME:
            j = i
            while j < len(out) and out[j] == HOME:
                j += 1
            if 0 < i and j < len(out) and j - i <= gap and out[i - 1] == out[j] and not any(_over(b, out[j]) > .3 for w in whats[i:j] for b in (w or {}).get("faces") or []):
                out[i:j] = [out[j]] * (j - i)
            i = j
        else:
            i += 1
    return out


def of(shot):
    """The line a planned and rehearsed shot's caption stands on."""
    y = shot.get("caption_y") if on() else None
    return y if isinstance(y, (int, float)) and y in LINES else HOME
