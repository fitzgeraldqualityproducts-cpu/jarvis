"""A small status page for the check from the cloud: is the cartoon maker stuck? (Connor, 2026-12-30: "it doesn't notify me when it gets stuck".)

Jarvis only says such things out loud, and the computer that makes the cartoons is muted, so forty alerts were never heard. Now he writes one page every few minutes (when it was
written, what is being made, what is wrong) into studio_data/builder/status/. A scheduled check reads it and messages Connor only when something is wrong; a page that has stopped
changing means Jarvis is closed or hangs. It has a thread of its own, so a long drawing doesn't hold it up. No Claude calls, nothing is sent from here, and the only thing it
changes is that one file. A finished cartoon that waits for Connor's eyes ("held") is listed, but isn't a problem: nothing is stuck."""
import datetime
import os
import threading
import time

from builder import data_dir, db, options

FILE = "cartoon-status.md"
EVERY = 300
STUCK = 3 * 3600            # a whole cartoon takes 60 to 90 minutes; its row changes at every step
WAITS = 26 * 3600           # one that says what it waits for: Claude calls come back at midnight, so only longer than a day is wrong
NONE_MADE = 36 * 3600       # switched on, and still no new cartoon
RECENT = 7 * 86400          # an ending older than this is history
_thread = None


def _when(t):
    return datetime.datetime.fromtimestamp(float(t)).astimezone().strftime("%a %Y-%m-%d %I:%M %p (UTC%z)")


def _name(v):
    return f"Cartoon {v['id']} (\"{v['title'] or 'untitled'}\")"


def _reason(v):
    """What a cartoon that isn't moving waits for, or ""."""
    from builder import worker
    if db.get("paused"):
        return "the cartoon maker is paused"
    if (v["note"] or "").startswith("Waiting: "):
        return v["note"][9:]
    return (worker.waiting() or "") if v["state"] != "writing" and not v["owner"] else ""


def problems(now=None):
    """What is stuck, one plain sentence each; [] when nothing is."""
    from builder import worker
    from studio import config, health
    now = now or time.time()
    out = []
    if worker._thread is not None and not worker._thread.is_alive():
        out.append("The cartoon maker has stopped running. Closing Jarvis and opening him again starts it.")
    need = float(config.general()["min_free_gb"])
    free = health._free_gb(data_dir())
    if free < need:
        out.append(f"The computer's drive is almost full ({free:.1f} GB free, and the cartoon maker needs {need:g} GB).")
    active = db.q(f"SELECT id, title, state, note, error, owner, updated, created FROM videos WHERE state IN {worker.ACTIVE} ORDER BY id")
    for v in active:
        still, why = now - float(v["updated"] or v["created"] or now), _reason(v)
        if still > (WAITS if why else STUCK):
            why = why or (f"the last error was: {v['error']}" if v["error"] else "it gave no reason")
            out.append(f"{_name(v)} hasn't moved for {still / 3600:.0f} hours, at the step \"{v['state']}\": {why}.")
    for t in db.q("SELECT kind, error, updated FROM tasks WHERE status='failed' AND updated>? ORDER BY id", now - 2 * 86400):
        out.append(f"A step (\"{t['kind']}\") failed for good: {t['error']}.")
    for p in db.q("SELECT id, running FROM projects WHERE concept IS NOT NULL ORDER BY id"):
        out += _channel(p, active, now)
    return out


def _channel(p, active, now):
    """What ended badly with nothing after it. A failure that was followed by another cartoon isn't stuck: he went on by himself."""
    from builder import worker
    if db.one(f"SELECT 1 FROM videos WHERE project_id=? AND state IN {worker.ACTIVE}", p["id"]):
        return []
    last = [db.video(r["id"]) for r in db.q("SELECT id FROM videos WHERE project_id=? ORDER BY id DESC LIMIT 3", p["id"])]
    owed = db.get(f"owed_{p['id']}")
    if owed and now - float(owed.get("since") or now) > STUCK:
        return ["The next cartoon has been waiting for new story ideas for "
                f"{(now - owed['since']) / 3600:.0f} hours."]
    if owed or not last:
        return []
    v, ended = last[0], float(last[0]["updated"] or last[0]["created"] or now)
    if now - ended < RECENT:
        if len(last) == 3 and all(x["state"] == "failed" for x in last):
            return [f"The last three cartoons all failed, so no more are made. The newest, {_name(v)}: {v['error']}."]
        if v["state"] == "failed":
            return [f"{_name(v)} failed and nothing was started after it: {v['error']}."]
        if v["state"] == "rejected" and v["meta"].get("not_shown"):
            n = len(v["meta"].get("instead_of") or []) + 1
            return [f"{n} {'story' if n == 1 else 'stories in a row'} couldn't be shown in pictures, so no cartoon was made. The last one, {_name(v)}: {v['meta']['not_shown']}."]
    if p["running"] == "on" and options.all()["videos_per_day"] and now - float(v["created"] or now) > NONE_MADE:
        return [f"Making cartoons by itself is switched on, but none was started for {(now - v['created']) / 3600:.0f} hours."
                + (" The cartoon maker is paused." if db.get("paused") else "")]
    return []


def build(now=None):
    from builder import ask, worker
    now = now or time.time()
    bad = problems(now)
    on = bool(db.one("SELECT 1 FROM projects WHERE running='on'"))
    lines = ["# Cartoon status", "", f"Written: {_when(now)}", f"Written (seconds): {int(now)}", "", "## Stuck", ""]
    lines += [f"- {' '.join(p.split())}" for p in bad] or ["Nothing."]
    lines += ["", "## Now", "", f"- Making cartoons by itself: {'on' if on else 'off'}" + ("; paused" if db.get("paused") else ""),
              f"- Claude calls today: {ask.used()} of {options.all()['claude_per_day']}"]
    active = db.q(f"SELECT id, title, state, note FROM videos WHERE state IN {worker.ACTIVE} ORDER BY id")
    lines += [f"- Being made: {_name(v)}, {v['state']}" + (f" ({v['note']})" if v["note"] else "") for v in active] or ["- Being made: none"]
    lines += ["", "## Latest", ""]
    lines += [f"- {_name(v)}: {v['state']}" for v in db.q("SELECT id, title, state FROM videos ORDER BY id DESC LIMIT 5")] or ["- None yet"]
    return "\n".join(lines) + "\n"


def write(now=None):
    """Writes the page. On a computer that gave the cartoons away nothing can be stuck, so there is none."""
    out = data_dir("status") / FILE
    if db.get("moved_to"):
        out.unlink(missing_ok=True)
        return None
    tmp = out.with_suffix(".tmp")
    tmp.write_text(build(now), encoding="utf-8")
    os.replace(tmp, out)                                       # never half a page for whoever reads it just then
    return out


def _loop(stop):
    told = None
    while not stop.wait(EVERY if told is not None else 20):
        try:
            write()
            told = ""
        except Exception as e:                                 # a page that isn't written is a page that stops changing: the check says so
            why = f"{type(e).__name__}: {e}"
            if why != told:
                print(f"(channel builder: the status page wasn't written: {why})", flush=True)
            told = why
    db.close_thread()


def start(stop):
    """Its own thread, which ends when the worker is told to stop."""
    global _thread
    if _thread and _thread.is_alive():
        return False
    _thread = threading.Thread(target=_loop, args=(stop,), daemon=True, name="cartoon-status")
    _thread.start()
    return True
