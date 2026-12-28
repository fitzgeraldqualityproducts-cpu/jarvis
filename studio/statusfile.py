"""A small status file for the daily check from the cloud (Connor picked it, 2026-12-28).

The Shorts studio went quiet for 80 hours in November and 51 in December, and a finished Short waited five days for a
thumbs up nobody knew about: Jarvis only says such things out loud, at the PC. Now this computer writes one page every
few hours (when it was written, what was posted last, what is in line and what needs Connor) and puts it in the
"Reports" folder of the Google Drive backup. A check in the cloud reads it once a day and messages Connor only when
something is wrong; a page that has stopped changing means Jarvis or the computer is off. No Claude calls, read only
apart from this one file. Config "status_file": false turns it off."""
import datetime
import time

from studio import config, db

FILE = "shorts-status.md"
KEY = "status/" + FILE           # not "reports/...": the backup's own pass leaves it alone
EVERY = 3 * 3600
RETRY = 1800                     # after an upload that didn't work
QUIET = 60 * 3600                # nothing public for this long is a problem (one a day, and slots can be 47 h apart)
STUCK = 12 * 3600                # a Short that hasn't moved for this long, with nothing it waits for
STREAK = 3


def on():
    return config.enabled() and config.general().get("status_file", True) is not False


def _when(t):
    return datetime.datetime.fromtimestamp(float(t)).astimezone().strftime("%a %Y-%m-%d %I:%M %p (UTC%z)")


def _epoch(iso):
    try:
        return datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def last_public():
    """(time, title) of the newest public Short, or None."""
    got = [(t, r["title"]) for r in db.q("SELECT title, published_at FROM published WHERE privacy='public'")
           for t in [_epoch(r["published_at"])] if t]
    return max(got) if got else None


def problems(now=None):
    """What needs Connor, one plain sentence each; [] when the studio is fine by itself."""
    from studio import autopilot, health, jobs, script
    now = now or time.time()
    g = config.general()
    out = []
    last = last_public()
    if last and now - last[0] > QUIET:
        out.append(f"Nothing has been posted for {(now - last[0]) / 3600:.0f} hours (the last was \"{last[1]}\").")
    if jobs.paused():
        out.append("The Shorts studio is paused.")
    if not g["autopilot"]:
        out.append("Making new Shorts by itself is switched off.")
    h = autopilot.halted()
    if h and now - float((h.get("t") if isinstance(h, dict) else 0) or 0) > 24 * 3600:
        out.append(f"New Shorts have been stopped for over a day: {h.get('reason') if isinstance(h, dict) else h}.")
    streak = autopilot.failure_streak()
    if streak >= STREAK:
        out.append(f"The last {streak} new Shorts all failed their checks.")
    free = health._free_gb(health.data_dir())
    if free < float(g["min_free_gb"]) + 1:
        out.append(f"The studio's drive is almost full: {free:.1f} GB free, and it stops under {g['min_free_gb']} GB.")
    for r in db.q("SELECT id, title, state, error_kind, updated, not_before FROM videos WHERE state NOT IN "
                  "('published','failed','rejected') ORDER BY id"):
        name = f"Short {r['id']} (\"{r['title'] or 'untitled'}\")"
        if r["error_kind"] == "auth":
            out.append(f"{name} is stuck: the YouTube sign-in stopped working (Connect YouTube Business fixes it).")
        elif r["state"] != "ready" and now - float(r["updated"] or now) > STUCK and float(r["not_before"] or 0) < now - 3600:
            out.append(f"{name} hasn't moved for {(now - r['updated']) / 3600:.0f} hours (at {r['state'].replace('_', ' ')}).")
        if r["state"] == "ready" and script.held_for_review(r["id"]) and not script.remakes_itself(r["id"]):
            out.append(f"{name} is finished and waits for Connor's thumbs up (say \"approve the held Short\").")
    return out


def build(now=None):
    from studio import autopilot, experiments, publish, script
    now = now or time.time()
    st, last = autopilot.status(now), last_public()
    bad = problems(now)
    lines = ["# Shorts status", "", f"Written: {_when(now)}", f"Written (seconds): {int(now)}", "", "## Needs Connor", ""]
    lines += [f"- {p}" for p in bad] or ["Nothing."]
    lines += ["", "## Posting", "", f"- Last public: \"{last[1]}\", {_when(last[0])}" if last else "- Nothing public yet"]
    for r in db.q("SELECT id, title, state, not_before FROM videos WHERE state NOT IN ('published','failed','rejected') "
                  "ORDER BY id"):
        at = (publish.job(r["id"]) or {}).get("publish_at") if r["state"] in ("processing", "scheduled") else None
        held = r["state"] == "ready" and script.held_for_review(r["id"])
        lines.append(f"- Short {r['id']} \"{r['title'] or 'untitled'}\": " + (
            f"goes public {_when(at)}" if at else "held" if held else "in line" if r["state"] == "ready"
            else r["state"].replace("_", " ")))
    lines += ["", "## Making", "", f"- Started today: {st['started_today']} of {st['max_per_day']}; in line {st['ready']} "
              f"of {st['buffer']}; failed in a row: {st['failure_streak']}", f"- Test: {experiments.status_text()}"]
    return "\n".join(lines) + "\n"


def _upload(path):
    """The one copy on Drive, changed in place."""
    from studio import drive, guard
    if not drive.settings()["drive_backup"] or not drive.connected():
        return False
    guard.allow("drive.backup", "status file", record=False)
    old = drive._find(KEY)
    if old and drive._call("PATCH", f"{drive.UPLOAD}/{old['id']}", {"uploadType": "media", "fields": "id"},
                           data=path.read_bytes(), headers={"Content-Type": "text/markdown"}):
        return True
    drive.upload(str(path), drive.folder("reports", "Reports", drive.folder("root", drive.ROOT_NAME)), KEY)
    return True


def maybe_write(now=None):
    """Every few hours, also while a Short is being made or the studio is paused. Returns the path, or None."""
    from studio import data_dir
    now = now or time.time()
    if not on() or now < float(db.get("status_file_next", 0) or 0):
        return None
    db.put("status_file_next", now + RETRY)              # when something below fails
    out = data_dir("status") / FILE
    out.write_text(build(now), encoding="utf-8")
    _upload(out)
    db.put("status_file_next", now + EVERY)
    return str(out)
