"""Does the labelled final-cut review (finalreview.KINDS and SCALE) judge better than today's? Replays it on Shorts that are
already finished and puts its answers next to the review they got (Connor, 2026-12-22). Nothing is rendered, posted or
changed: the only thing written is a report. One answer per Short, or two with times=2 (does it say the same twice?). An answer
is one Claude call, or two when it needs a second look (finalreview.judged).

`python -m studio reviewcal --videos 93,94,129 [--times 2]`; without --videos it does nothing."""
import datetime
import json
import os

from studio import db

SHEET = "review_replay.png"


def _n(x):
    return f"{x:g}" if isinstance(x, (int, float)) else "-"


def _acts(fr, scenes):
    """What the studio would do after this review: (the scenes it would redraw, 1-based; "holds it" or "")."""
    from studio import picfix, script
    held = script._broken_picture({"state": "ready", "meta": json.dumps({"final_review": fr})})
    return [k + 1 for k in sorted(picfix.flagged(fr, scenes))], "holds it" if held else ""


def replay(ids, times=1, say=print):
    """[{video, title, before, after: [...]}] and prints a line for each. Stops when today's Claude calls are used up."""
    from studio import finalreview, jobs
    out = []
    for vid in ids:
        v = db.video(vid)
        if not v or not v.get("path") or not os.path.exists(v["path"]):
            say(f"Short {vid}: its video file isn't here, skipped")
            continue
        meta = json.loads(v["meta"] or "{}")
        got = []
        try:
            for _ in range(times):
                got.append(finalreview.judged(vid, name=SHEET))
        except jobs.QuotaWait as e:
            say(f"Stopped: {e}")
            if not got:
                break
        n = len(meta.get("scenes") or [])
        row = {"video": vid, "title": v.get("title"), "before": meta.get("final_review"), "after": got}
        out.append(row)
        old = row["before"] or {}
        say(f"Short {vid} {v.get('title') or ''}: was {_n(old.get('score'))}/10 with {old.get('major', '-')} major, "
            f"redraws {_acts(old, n)[0]} {_acts(old, n)[1]}".rstrip())
        for fr in got:
            redo, held = _acts(fr, n)
            say(f"  labelled: {_n(fr['score'])}/10 with {fr['major']} major, redraws {redo} {held}".rstrip()
                + (" (two looks)" if fr.get("looks") == 2 else ""))
            for p in fr["problems"]:
                say(f"    {p['severity']}{' (not confirmed)' if p.get('unsure') else ''} {p.get('kind', '-')}, frame {p['frame']}: {p['issue']}")
        if len(got) < times:
            break
    return out


def summary(rows):
    """Plain lines: the scores before and after, and how far apart two answers about the same Short were."""
    was = [r["before"]["score"] for r in rows if (r["before"] or {}).get("score") is not None]
    now = [f["score"] for r in rows for f in r["after"][:1] if f["score"] is not None]
    gaps = [abs(r["after"][0]["score"] - r["after"][1]["score"]) for r in rows
            if len(r["after"]) > 1 and None not in (r["after"][0]["score"], r["after"][1]["score"])]
    out = [f"Scores before: {sorted(was)}", f"Labelled scores: {sorted(now)}"]
    if gaps:
        out.append(f"Asked twice, the score moved by {sum(gaps) / len(gaps):.1f} on average (most: {max(gaps):g})")
    return out


def save(rows):
    from studio import data_dir
    path = data_dir("reports") / f"reviewcal-{datetime.datetime.now():%Y%m%d-%H%M}.json"
    path.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    return path
