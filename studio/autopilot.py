"""Always on (Phase 11): keeps the production line stocked, one Short at a time.

maybe_make() (a background chore) starts a new Short when nothing is being made, fewer finished
Shorts are waiting than the buffer (publish mode manual: 1, otherwise "ready_buffer"), today's limit
isn't reached, and the autopilot isn't halted. Quality first: after "stop_after_failures" Shorts in a
row fail, it halts and tells Connor instead of spending his Claude plan on more of the same.
Everything it does is recorded (decisions / recovery_events) and undoable: `python -m studio autopilot off`.

keep_awake() is used by the worker on macOS: `caffeinate -i` while a stage runs, so the Mac doesn't idle
to sleep in the middle of a render or an upload (it can still sleep when the lid closes)."""
import datetime
import json
import subprocess
import sys
import time

from studio import config, db, guard, health

MAKING = ("researching", "scripting", "fact_checking", "generating_audio", "rendering", "validating")
WRITING = ("researching", "scripting", "fact_checking")            # Claude and web work (jobs.LIGHT)
BUILDING = ("generating_audio", "rendering", "validating")          # voice, pictures, render, checks (the computer)


def overlap():
    """Config "studio.overlap" (default on): the next Short is written and fact-checked while this one is built."""
    return bool(config.general().get("overlap", True))


def _day(now):
    return datetime.datetime.fromtimestamp(now).strftime("%Y-%m-%d")


def halted():
    return db.get("autopilot_halted") or None


def halt(reason, streak=False):
    """streak: stopped for failed Shorts in a row, which a later Short that passes puts right (clear_streak)."""
    db.put("autopilot_halted", {"t": time.time(), "reason": reason, **({"streak": True} if streak else {})})
    db.insert("INSERT INTO decisions(t, area, decision, evidence) VALUES(?,?,?,?)", time.time(), "autopilot",
              "paused making new Shorts", json.dumps({"reason": reason}))
    health.notify("autopilot", f"I've stopped making new YouTube Shorts for now: {reason}. "
                               "Say \"YouTube business status\" for details.", "warn")


def resume():
    db.put("autopilot_halted", None)
    last = db.one("SELECT MAX(id) n FROM videos")
    db.put("autopilot_resumed_after", (last["n"] if last else 0) or 0)   # old failures no longer count
    db.insert("INSERT INTO decisions(t, area, decision, evidence) VALUES(?,?,?,?)", time.time(), "autopilot",
              "resumed making new Shorts", "{}")


def failure_streak():
    """How many of the most recent finished auto Shorts failed in a row. One that passed and was then held by choice
    (pipeline.hold) counts as passed; a failed one re-made as a held test isn't counted at all."""
    from studio import pipeline
    passed = pipeline.held_by_choice()
    n = 0
    after = int(db.get("autopilot_resumed_after", 0) or 0)
    for r in db.q("SELECT id, state FROM videos WHERE idem_key LIKE 'auto-%' AND id>? AND state IN ('failed','published',"
                  "'ready','uploading','processing','scheduled','rejected') ORDER BY id DESC LIMIT 60", after):
        if r["state"] == "rejected" and r["id"] not in passed:
            continue
        if r["state"] != "failed":
            break
        n += 1
    return n


def clear_streak():
    """Lifts a stop for failures in a row once a Short made meanwhile has passed (2026-12-19: Short 110 was still being
    built when three older ones failed; it passed and went public, but nothing new was made for days). True if it did."""
    h = halted()
    if not (isinstance(h, dict) and h.get("streak")) or failure_streak():
        return False                      # the newest finished Short still failed. A failed one re-made as a held test
    resume()                              # leaves the count, which lifted this by mistake (Short 120, 2026-12-22)
    health.recovery("autopilot", "a later Short passed its checks", "making new Shorts again")
    return True


DAILY_TRY_HOURS = 20


def daily_try(now=None):
    """After a stop for failures in a row, one Short a day is still tried (2026-12-21: a stop on Dec 19 kept the channel
    silent for nearly three days, long after the causes were fixed). If it passes, clear_streak lifts the stop; if it
    fails, the stop stays until the next day's try. Config "autopilot_daily_try": false = stopped until resumed."""
    h = halted()
    if not (isinstance(h, dict) and h.get("streak")) or config.general().get("autopilot_daily_try", True) is False:
        return False
    return (now or time.time()) - max(float(h.get("t") or 0), float(h.get("tried") or 0)) >= DAILY_TRY_HOURS * 3600


def _ready_count():
    """Finished Shorts waiting to go out, not counting one held for Connor's review (so it never stalls the line)."""
    from studio import script
    return sum(1 for r in db.q("SELECT id FROM videos WHERE state='ready'") if not script.held_for_review(r["id"]))


def status(now=None):
    from studio import publish
    now = now or time.time()
    g = config.general()
    m = publish.mode()
    count = lambda states: db.one(f"SELECT COUNT(*) n FROM videos WHERE state IN ({','.join('?' * len(states))})",
                                  *states)["n"]
    return {"on": bool(g["autopilot"]), "halted": halted(), "mode": m,
            "making": count(MAKING), "writing": count(WRITING), "building": count(BUILDING),
            "ready": _ready_count(),
            "buffer": g["manual_ready_buffer"] if m == "manual" else g["ready_buffer"],
            "started_today": int(db.get(f"autopilot_made_{_day(now)}", 0) or 0), "max_per_day": g["max_new_per_day"],
            "failure_streak": failure_streak()}


def maybe_make(now=None):
    """Starts one new Short if the line needs one. Returns its job id, or None."""
    from studio import jobs, topics
    now = now or time.time()
    g = config.general()
    if not config.enabled() or not g["autopilot"] or jobs.paused():
        return None
    trying = False
    if halted() and not clear_streak():
        trying = daily_try(now)
        if not trying:
            return None
    if not guard.locked_channel() or not topics.niche():
        return None
    st = status(now)
    if st["failure_streak"] >= g["stop_after_failures"] and not trying:
        halt(f"the last {st['failure_streak']} Shorts failed their checks", streak=True)
        return None
    if st["started_today"] >= st["max_per_day"]:
        return None
    if overlap():
        # one Short being written and one being built at most; the one being built counts towards the buffer,
        # so the line never makes more than it did before, only sooner
        if st["writing"] or st["building"] > 1 or st["ready"] + st["building"] >= st["buffer"]:
            return None
    elif st["making"] or st["ready"] >= st["buffer"]:
        return None
    if not topics.pool(now):
        return None                                      # discovery tops the pool up first
    n = st["started_today"] + 1
    db.put(f"autopilot_made_{_day(now)}", n)
    vid = jobs.create(idem_key=f"auto-{_day(now)}-{n}")
    if trying:
        db.put("autopilot_halted", dict(halted(), tried=now))
    health.recovery("autopilot", f"started Short {vid}", "queued", vid)
    return vid


class keep_awake:
    """with keep_awake(): ... -> the computer won't idle-sleep inside the block (macOS: caffeinate;
    Windows: SetThreadExecutionState; no-op elsewhere or if off). The screen may still turn off."""

    def __enter__(self):
        self.p = None
        self.win = False
        if sys.platform == "win32" and config.general().get("keep_awake", True):
            try:
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)   # CONTINUOUS | SYSTEM_REQUIRED
                self.win = True
            except Exception:
                self.win = False
        if sys.platform == "darwin" and config.general().get("keep_awake", True):
            try:
                self.p = subprocess.Popen(["caffeinate", "-i"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                self.p = None
        return self

    def __exit__(self, *exc):
        if self.win:
            try:
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
            except Exception:
                pass
        if self.p:
            try:
                self.p.terminate()
                self.p.wait(5)
            except Exception:
                pass
        return False
