"""Persistent production jobs and the worker.

A job is one Short (a row in `videos`). Its state is the stage it is in; each stage has a handler
registered by the phase that builds it (register()). The worker thread takes one job at a time:

  claim      the oldest job whose stage has a handler, that isn't waiting for a retry and isn't
             owned by a live worker. Claiming is one transaction, so a job never runs twice.
  heartbeat  a running stage calls ctx.beat(); a job whose heartbeat stops for stall_minutes (a
             crash, a hang, a restart) is taken over and resumed from its last finished stage.
  errors     every failure is classified: transient (retry with doubling waits), quota (wait for
             the reset), auth (stop and ask Connor), resource (wait for disk/memory), permanent
             (fail now, never retried). Each is logged with what was tried and what's left.
  stop       pause() finishes nothing new; shutdown() asks the running stage to stop at its next
             checkpoint and leaves the job where it was, so it carries on after a restart.
"""
import os
import socket
import threading
import time
import urllib.error

from studio import config, db, guard, health

STAGES = {}            # state -> handler(video, ctx) returning the next state
_thread = None
_light = None
_stop = threading.Event()
_running = threading.Event()
_writing = threading.Event()      # the writing lane is in a stage
_building = threading.Event()     # the main worker is in a building stage (voice, pictures, render, checks, upload)
_ident = f"{os.getpid()}"


class StudioError(Exception):
    kind = "transient"


class Transient(StudioError):
    kind = "transient"


class Permanent(StudioError):
    kind = "permanent"


class QuotaWait(StudioError):
    kind = "quota"

    def __init__(self, msg, until=None):
        super().__init__(msg)
        self.until = until


class AuthProblem(StudioError):
    kind = "auth"


class ResourceShort(StudioError):
    kind = "resource"


class Interrupted(StudioError):
    kind = "interrupted"


class Wait(StudioError):
    """Not a problem: the job waits until a time (e.g. its publishing slot). Nothing is logged as an error."""
    kind = "wait"

    def __init__(self, msg, until):
        super().__init__(msg)
        self.until = until


def register(state, handler):
    if state not in db.WORK_STATES:
        raise ValueError(f"{state} isn't a production stage")
    STAGES[state] = handler


def classify(err):
    """The kind of failure, so it's retried (or not) the right way."""
    if isinstance(err, StudioError):
        return err.kind
    if isinstance(err, guard.Forbidden):
        return "permanent"
    name = type(err).__name__
    if name == "QuotaExceeded":
        return "quota"
    if name == "NotConnected" or "invalid_grant" in str(err) or getattr(err, "status", None) in (401,):
        return "auth"
    if isinstance(err, OSError) and getattr(err, "errno", None) == 28:     # no space left on device
        return "resource"
    if isinstance(err, MemoryError):
        return "resource"
    if isinstance(err, (urllib.error.URLError, ConnectionError, TimeoutError, socket.timeout)):
        return "transient"
    if getattr(err, "status", None) and int(err.status) >= 500:
        return "transient"
    if isinstance(err, (ValueError, KeyError, TypeError, AttributeError)):
        return "permanent"             # a bug or bad data: retrying the same thing won't help
    return "transient"


def backoff(attempt):
    g = config.general()
    return min(g["retry_base_seconds"] * (2 ** max(attempt - 1, 0)), 6 * 3600)


def create(topic_id=None, idem_key=None, title=""):
    """A new job in the first stage. The same idem_key never makes a second job."""
    key = idem_key or (f"topic-{topic_id}" if topic_id else None)
    if key:
        old = db.one("SELECT id FROM videos WHERE idem_key=?", key)
        if old:
            return old["id"]
    now = time.time()
    return db.insert("INSERT INTO videos(topic_id, idem_key, state, title, created, updated) VALUES(?,?,?,?,?,?)",
                     topic_id, key, db.STATES[0], title, now, now)


class Context:
    def __init__(self, vid):
        self.vid = vid

    def beat(self, note=None):
        """Heartbeat (call often). Raises Interrupted when Jarvis is shutting down."""
        db.run("UPDATE videos SET heartbeat=? WHERE id=?", time.time(), self.vid)
        if _stop.is_set():
            raise Interrupted("Jarvis is stopping; I'll carry on after the restart")

    def stopping(self):
        return _stop.is_set()


def claim(now=None, states=None):
    """The next job to work on (its row), marked as ours, or None. states limits it to those stages."""
    if not STAGES or paused():
        return None
    now = now or time.time()
    stall = 60 * config.general()["stall_minutes"]
    states = [s for s in STAGES if states is None or s in states]
    if not states:
        return None
    with db.transaction() as c:
        r = c.execute(f"SELECT * FROM videos WHERE state IN ({','.join('?' * len(states))}) AND not_before<=? "
                      "AND (owner IS NULL OR heartbeat<?) ORDER BY id LIMIT 1", (*states, now, now - stall)).fetchone()
        if not r:
            return None
        if r["owner"]:
            c.execute("INSERT INTO recovery_events(t, what, video_id, detail, result) VALUES(?,?,?,?,?)",
                      (now, "stalled stage", r["id"], f"{r['state']} had no heartbeat", "taken over"))
        c.execute("UPDATE videos SET owner=?, heartbeat=?, updated=? WHERE id=?", (_ident, now, now, r["id"]))
    return dict(db.video(r["id"]))


STAGE_NAMES = {"researching": "research", "scripting": "writing", "fact_checking": "fact-check",
               "generating_audio": "voice and captions", "rendering": "pictures, music and render",
               "validating": "quality checks", "publishing": "upload"}


def run_one(v):
    """Runs one stage of a claimed job and records the result. Returns the job's new state."""
    stage = v["state"]
    handler = STAGES.get(stage)
    try:
        if not handler:
            raise Permanent(f"no handler for {stage}")
        from studio import experiments, timings
        tid = v["topic_id"] if "topic_id" in v.keys() else None
        with timings.video(v["id"]), timings.step(STAGE_NAMES.get(stage, stage.replace("_", " ")), "stage"), \
                experiments.applied(tid):      # a length test's Short keeps its own word and time limits
            nxt = handler(v, Context(v["id"]))
        if nxt not in db.STATES:
            raise Permanent(f"stage {stage} returned an unknown state {nxt!r}")
        db.set_video(v["id"], state=nxt, stage_done=stage, attempts=0, owner=None, error=None, error_kind=None,
                     not_before=0, finished=time.time() if nxt in db.FINAL else None)
        _log(f"Short #{v['id']}: {stage.replace('_', ' ')} done -> {nxt.replace('_', ' ')}")
        return nxt
    except Exception as e:
        return _failed(v, stage, e)


def _failed(v, stage, err):
    kind = classify(err)
    msg = guard.redact(f"{type(err).__name__}: {err}")[:800]
    if kind == "wait":
        db.set_video(v["id"], state=stage, owner=None, error=None, error_kind=None,
                     not_before=max(getattr(err, "until", 0) or 0, time.time() + 60), meta=_note(v, str(err)))
        return stage
    attempts = int(v["attempts"] or 0) + (0 if kind in ("interrupted", "quota", "resource") else 1)
    g = config.general()
    state, wait, recovery, remaining = stage, 0, "", ""
    if kind == "interrupted":
        recovery, remaining = "left in place", "resumes after restart"
    elif kind == "quota":
        wait = max((getattr(err, "until", None) or time.time() + 3600) - time.time(), 600)
        recovery, remaining = "waiting for the quota to reset", "retry after reset"
    elif kind == "resource":
        wait, recovery, remaining = 900, "waiting for disk or memory", "retry when resources free up"
    elif kind == "auth":
        wait, recovery, remaining = 6 * 3600, "paused", "Connor needs to reconnect YouTube"
        health.notify("auth", "The YouTube business channel's sign-in stopped working. Double-click "
                              "Connect YouTube Business to sign in again.", "error")
    elif kind == "permanent" or attempts >= g["max_attempts"]:
        state, recovery, remaining = "failed", "gave up", "none (job failed)"
        health.notify(f"failed-{stage}", f"A Short failed at {stage.replace('_', ' ')}: {msg[:160]}", "warn")
    else:
        wait, recovery, remaining = backoff(attempts), f"retry {attempts + 1} of {g['max_attempts']}", "retry"
    db.set_video(v["id"], state=state, attempts=attempts, owner=None, error=msg, error_kind=kind,
                 not_before=time.time() + wait, finished=time.time() if state == "failed" else None)
    again = kind == "quota" and db.one("SELECT id FROM errors WHERE video_id=? AND stage=? AND kind='quota' AND detail=? "
                                       "AND t>?", v["id"], stage, msg, time.time() - 12 * 3600)
    if not again:                                 # waiting for tomorrow's calls is one line, not one every 30 minutes
        db.insert("INSERT INTO errors(t, kind, video_id, stage, detail, recovery, result, remaining) "
                  "VALUES(?,?,?,?,?,?,?,?)", time.time(), kind, v["id"], stage, msg, recovery, state, remaining)
    _log(f"Short #{v['id']}: {stage.replace('_', ' ')} problem ({kind}): {msg[:200]} -> {recovery}")
    return state


def _log(line):
    """One line in jarvis.log (Jarvis mirrors what's printed there), so the worker's progress is visible
    without opening the database. Secrets are already redacted from error text."""
    try:
        print(f"(studio: {line})", flush=True)
    except Exception:
        pass


def _note(v, msg):
    import json
    m = json.loads(db.video(v["id"])["meta"] or "{}")
    m["waiting"] = msg
    return json.dumps(m)


def recover():
    """At start-up: jobs owned by a worker that no longer exists are released to resume."""
    rows = db.q("SELECT id, state FROM videos WHERE owner IS NOT NULL AND owner!=?", _ident)
    for r in rows:
        db.set_video(r["id"], owner=None)
        health.recovery("restart", f"job {r['id']} was in {r['state']}", "resumes from its last finished stage", r["id"])
    return len(rows)


def pause():
    db.put("paused", True)


def resume():
    db.put("paused", False)


TEST_STALE = 15 * 60       # a test pause whose process stopped beating this long ago is lifted by itself


def paused():
    if not db.get("paused", False):
        return False
    t = db.get("test_pause")
    if isinstance(t, dict) and time.time() - float(t.get("beat") or 0) > TEST_STALE:
        # the `studio test` run that paused the studio died (Claude plan limit, closed window): lift its pause,
        # unless the studio was already paused before the test began (then it stays as Connor left it)
        db.put("test_pause", None)
        if not t.get("was_paused"):
            resume()
            health.recovery("restart", "a test Short run stopped without finishing",
                            "the studio's pause from that test was lifted by itself")
            return False
    return bool(db.get("paused", False))


def busy():
    return _running.is_set()


def working():
    """True while either lane is in the middle of a stage (a restart now would cut it off), or a `studio test` makes a
    Short in its own window (an update then would change the code under it)."""
    return _running.is_set() or _writing.is_set() or testing()


def testing():
    """True while a `studio test` is running (it beats every minute)."""
    try:
        t = db.get("test_pause")
        return isinstance(t, dict) and time.time() - float(t.get("beat") or 0) <= TEST_STALE
    except Exception:
        return False


BUILD = ("generating_audio", "rendering", "validating")
BETWEEN = 30 * 60          # a Short whose last step ended longer ago than this is stuck, not between two steps


def mid_short():
    """True while a Short is between its voice, render and check steps: an update lets it finish first, so one version
    makes it from start to end (Short 125, 2026-12-22, got an update 5 seconds after its voice was done). A paused
    studio, or a Short that waits for its next try, doesn't hold an update up. Only the updater's install asks this: the
    restart doesn't, since no new step starts between the two."""
    try:
        if not config.enabled() or db.get("paused", False):
            return False
        now = time.time()
        return bool(db.one(f"SELECT 1 FROM videos WHERE state IN ({','.join('?' * len(BUILD))}) AND not_before<=? AND "
                           "updated>=?", *BUILD, now, now - BETWEEN))
    except Exception:
        return False


LIGHT = ("researching", "scripting", "fact_checking")   # Claude and web work only: fine while the clipper runs
NETWORK = ("ready", "uploading", "processing", "scheduled")   # uploads and YouTube checks: no graphics card and
# little memory, so a scheduled upload isn't held up by the clipper (PC, 2026-12-03: #21 sat in 'uploading' past
# its 12:00 slot while the clipper edited)
IDLE = []           # functions run when there's no job (e.g. topic discovery); each must be cheap to skip


def tick(busy=lambda: False):
    """One pass of the worker. Returns the new state of the job it worked on, or None."""
    if not config.enabled() or busy():
        return None
    ok, why = health.ok_to_work()
    light_only = False
    if not ok:
        if "disk" in why or "studio folder" in why:
            health.notify("disk", f"I've paused the YouTube business because {why}.")
            _chore(_drive_urgent)                    # Shorts safe on Google Drive can make room
            return None
        if not health.ok_to_work(heavy=False)[0]:
            return None
        light_only = True                            # clipper busy or memory tight: research, scripts,
                                                     # fact-checks and uploads go on; voice and video wait
    v = claim(states=LIGHT + NETWORK if light_only else None)
    if not v:
        for f in IDLE:                               # background chores when no Short is being made
            _chore(f)
        return None
    _running.set()
    if v["state"] not in LIGHT:
        _building.set()
    try:
        from studio import autopilot
        with autopilot.keep_awake():
            return run_one(v)
    finally:
        _building.clear()
        _running.clear()


def _drive_urgent():
    from studio import drive
    drive.maybe_run(urgent=True)


def _chore(f, name=None):
    try:
        f()
    except Exception as e:
        db.insert("INSERT INTO errors(t, kind, stage, detail, recovery, result) VALUES(?,?,?,?,?,?)",
                  time.time(), classify(e), name or getattr(f, "__name__", "idle"), guard.redact(str(e))[:800],
                  "will try again later", "")


def _loop(busy):
    while not _stop.is_set():
        try:
            tick(busy)
        except Exception as e:                       # never let the worker die
            try:
                db.insert("INSERT INTO errors(t, kind, stage, detail, recovery, result) VALUES(?,?,?,?,?,?)",
                          time.time(), classify(e), "worker", guard.redact(str(e))[:800], "worker kept running", "")
            except Exception:
                pass
        _stop.wait(config.general()["tick_seconds"])


def light_tick(busy=lambda: False):
    """One pass of the writing lane: while the main worker is busy building a Short (voice, pictures,
    render), this lane researches, writes and fact-checks the next one. Claude and web work only, so it
    never competes for the graphics card or the heavy-job lock. Returns the new state, or None."""
    from studio import autopilot
    if not config.enabled() or busy() or not autopilot.overlap() or not _building.is_set():
        return None                                  # nothing is being built: the main worker does it all
    if not health.ok_to_work(heavy=False)[0]:
        return None
    v = claim(states=LIGHT)
    if not v:
        _chore(autopilot.maybe_make)                 # the main worker is inside a long stage, so start the next here
        v = claim(states=LIGHT)
        if not v:
            return None
    _log(f"Short #{v['id']}: {v['state'].replace('_', ' ')} (writing lane, while another Short is being built)")
    _writing.set()
    try:
        return run_one(v)
    finally:
        _writing.clear()


def _light_loop(busy):
    from studio import statusfile
    while not _stop.is_set():
        try:
            _chore(statusfile.maybe_write, "status file")      # here, so a long render or a pause doesn't hold it up
            light_tick(busy)
        except Exception as e:
            try:
                db.insert("INSERT INTO errors(t, kind, stage, detail, recovery, result) VALUES(?,?,?,?,?,?)",
                          time.time(), classify(e), "writing lane", guard.redact(str(e))[:800], "lane kept running", "")
            except Exception:
                pass
        _stop.wait(config.general()["tick_seconds"])
    db.close_thread()


def start(busy=lambda: False):
    """Start-up checks, recovery, then the worker thread (and the writing lane). Safe to call more than once."""
    global _thread, _light
    if _thread and _thread.is_alive():
        return False
    report = health.startup()
    recover()
    from studio import (abtest, analytics, autopilot, backup, drive, eligibility, experiments, failreview, graph,
                        pipeline, playlists, policy, rollcall, topics)
    pipeline.register()
    for f in (backup.maybe_run, policy.maybe_check, experiments.maybe_evaluate, experiments.maybe_start, topics.expire, topics.maybe_discover, analytics.maybe_run, eligibility.maybe_check, drive.maybe_run,
              rollcall.maybe_run, autopilot.maybe_make, playlists.maybe_sync, abtest.maybe_run, failreview.maybe_write,
              graph.maybe_run):
        if f not in IDLE:
            IDLE.append(f)
    _stop.clear()
    _thread = threading.Thread(target=_loop, args=(busy,), daemon=True, name="studio-worker")
    _thread.start()
    _light = threading.Thread(target=_light_loop, args=(busy,), daemon=True, name="studio-writing-lane")
    _light.start()
    return report


def shutdown(wait=10):
    """Asks the running stage to stop at its next checkpoint and waits for the worker."""
    _stop.set()
    if _thread:
        _thread.join(wait)
    if _light:
        _light.join(wait)
    guard.audit("module.stop", True, "")
    return not (_thread and _thread.is_alive()) and not (_light and _light.is_alive())
