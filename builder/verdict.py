"""Good enough to post? One rule decides what the last check left open (Connor, 2026-12-30: "that works" to 8 of 10 shots right and most big jokes clear).

Until now a cartoon was "ready" only when the last look found no major fault at all, and everything else was "held" for Connor's eyes: the last thirteen in a row, with nobody deciding any
of them. Now a finished cartoon passes when

    at least 8 of 10 shots show what they should (no major fault in the last look)
    more than half of its big jokes are clearly seen (all of them count when it has only one or two)
    the exported video is the one that was approved (export.verify)

A cartoon that passes is ready to post, with its small notes. One that doesn't stays held with its count in plain words, nothing is posted, and the next idea is made: nobody has to
decide it. Two passes in a row switch the making back on when it was stopped (once for every stop, and Connor is told). Posting itself stays by hand. Option "pass_rule" (on);
0 = ready only without any major fault, as before."""
SHOTS = .8                      # share of the shots without a major fault
JOKES = .5                      # more than this share of the big jokes clearly seen
ROW = 2                         # passes in a row that switch a stopped channel back on


def on():
    from builder import options
    return bool(options.all().get("pass_rule", 1))


def passes(report, film_ok=True):
    """(passed, why in plain words) for a finished cartoon's report (quality.report)."""
    shots, good = int(report.get("shots") or 0), int(report.get("passed") or 0)
    jokes, shown = int(report.get("jokes") or 0), int(report.get("jokes_shown") or 0)
    if not shots or not report.get("looked", True):
        return False, "nobody looked at the finished video"
    told = f"{good} of {shots} shots show what they should" + (f", {shown} of {jokes} big jokes are clear" if jokes else "")
    if not film_ok:
        return False, told + ", but the exported video isn't the one that was approved"
    if good / shots < SHOTS:
        return False, told + f": under the pass mark of {SHOTS:.0%} of the shots".replace("80%", "8 in 10")
    if jokes and (shown < jokes if jokes <= 2 else shown / jokes <= JOKES):
        return False, told + ": too few of the big jokes can be seen"
    return True, told


def decide(vid, film_ok=True):
    """(passed, why) for a finished video, kept in its meta as "verdict". None when the rule is off or there is no report."""
    from builder import db, quality
    if not on():
        return None
    try:
        r = db.video(vid)["meta"].get("report") or quality.report(vid)
    except Exception as e:                                          # no report: the last look's own word stands
        print(f"(cartoon: no verdict: {type(e).__name__}: {e})", flush=True)
        return None
    ok, why = passes(r, film_ok)
    db.merge_meta(vid, verdict={"passed": ok, "why": why})
    return ok, why


def restart(project_id, vid):
    """Switches a stopped channel back on after ROW passes in a row. True when it did."""
    from builder import db
    if not on():
        return False
    p = db.one("SELECT running, sample_ok FROM projects WHERE id=?", project_id)
    if not p or p["running"] != "stopped" or not p["sample_ok"]:
        return False
    since = int(db.get(f"restarted_{project_id}", 0) or 0)           # the passes that switched it on once don't do it again after Connor stops it
    last = db.q("SELECT id, state, meta FROM videos WHERE project_id=? AND state IN ('ready', 'held', 'posted') AND id>? ORDER BY id DESC LIMIT ?", project_id, since, ROW)
    if len(last) < ROW or not all(((db.loads(r["meta"]) if isinstance(r["meta"], str) else r["meta"]) or {}).get("verdict", {}).get("passed") for r in last):
        return False
    db.update("projects", project_id, running="on")
    db.put(f"restarted_{project_id}", vid)
    db.log(f"{ROW} cartoons in a row passed the check, so I'm making them by myself again, one a day. Nothing is posted by me: they wait in the ready folder. Press stop when you'd rather I didn't.", project_id, "tell")
    return True
