"""The background worker: one job at a time, in its own thread, saved after every step.

    tasks    analyze (measure + blueprint), concepts, install (Blender)
    videos   writing -> making -> checking -> ready (Connor posts it) or held (it needs his eyes) or failed

HussUniversity goes first: nothing heavy starts here while the studio has a Short in the making. A job cut off by a crash or
restart is picked up again from its last finished step; one that keeps failing stops after a few tries and says why."""
import shutil
import threading
import time
import uuid

from builder import artist, ask, blender, check, compose, concept, cover, db, diagnose, learn, make, options, quality, showable, stage, video_dir, write

TRIES = 4
WAITS = (60, 600, 3600)
STALE = 300                 # a job whose worker hasn't been heard from for this long belongs to nobody
MOST_REPAIRS = 8            # drawn again after the last check; with more broken shots than this, the ones that matter most
ACTIVE = ("writing", "making", "checking")
_me = uuid.uuid4().hex[:8]
_stop, _busy, _thread = threading.Event(), threading.Event(), None


def recover():
    """At start-up: jobs that were running when Jarvis stopped go back in line."""
    n = db.run("UPDATE tasks SET status='queued', owner=NULL WHERE status='running'")
    n += db.run(f"UPDATE videos SET owner=NULL WHERE owner IS NOT NULL AND state IN {ACTIVE}")
    if n:
        db.log("Picked up where I left off after a restart.")
    return n


def _claim(table, where, *a):
    now = time.time()
    with db.transaction():
        r = db.one(f"SELECT id FROM {table} WHERE ({where}) AND not_before<=? AND (owner IS NULL OR heartbeat<?) ORDER BY id LIMIT 1",
                   *a, now, now - STALE)
        if r:
            db.run(f"UPDATE {table} SET owner=?, heartbeat=?" + (", status='running'" if table == "tasks" else "") + " WHERE id=?",
                   _me, now, r["id"])
    return r and r["id"]


def _beat(table, row):
    """Shows what's happening on the page, and stops the job when Jarvis is closing or Connor pressed stop."""
    from studio.jobs import Interrupted

    def beat(note):
        if _stop.is_set():
            raise Interrupted("Jarvis is closing")
        if table == "videos" and db.one("SELECT state FROM videos WHERE id=?", row)["state"] not in ACTIVE:
            raise Interrupted("you stopped it")
        db.run(f"UPDATE {table} SET heartbeat=?, note=? WHERE id=?", time.time(), note, row)
    return beat


class _alive:
    """Keeps a job's heartbeat going during one long step."""
    def __init__(self, table, row):
        self.table, self.row, self.end = table, row, threading.Event()

    def __enter__(self):
        def go():
            while not self.end.wait(30):
                db.run(f"UPDATE {self.table} SET heartbeat=? WHERE id=?", time.time(), self.row)
            db.close_thread()
        threading.Thread(target=go, daemon=True).start()

    def __exit__(self, *a):
        self.end.set()


def _failed(table, row, err, project_id):
    """Later, or never: sorted by what kind of failure it was."""
    from studio import jobs
    kind, r = jobs.classify(err), db.one(f"SELECT * FROM {table} WHERE id=?", row)
    if isinstance(err, jobs.Interrupted):
        db.run(f"UPDATE {table} SET owner=NULL" + (", status='queued'" if table == "tasks" else "") + " WHERE id=?", row)
        return
    until = getattr(err, "until", None)
    if kind in ("quota", "wait", "resource") or until:         # not its fault: wait without using up a try
        db.run(f"UPDATE {table} SET owner=NULL, not_before=?, note=?" + (", status='queued'" if table == "tasks" else "") + " WHERE id=?",
               until or time.time() + 1800, f"Waiting: {err}"[:300], row)
        return
    tries = r["attempts"] + 1
    if kind == "permanent" or tries >= TRIES:
        db.run(f"UPDATE {table} SET owner=NULL, attempts=?, error=?, {'status' if table == 'tasks' else 'state'}='failed' WHERE id=?",
               tries, str(err)[:500], row)
        db.log(f"{r.get('title') or 'A step'} didn't work out: {err}", project_id, "error")
    else:
        db.run(f"UPDATE {table} SET owner=NULL, attempts=?, error=?, not_before=?, note='Trying again soon'" +
               (", status='queued'" if table == "tasks" else "") + " WHERE id=?",
               tries, str(err)[:500], time.time() + WAITS[min(tries, len(WAITS)) - 1], row)
        db.log(f"A step failed and will be tried again: {err}", project_id)


# ------------------------------------------------------------------------------------------ the jobs
def _analyze(t, beat):
    from builder import analyze, blueprint, data_dir
    ref = db.one("SELECT * FROM refs WHERE id=?", t["target"])
    m = db.loads(ref["measured"])
    if not m:
        m = analyze.measure(ref["path"], beat)
        db.update("refs", ref["id"], measured=m)
    beat("Working out the format")
    bp = blueprint.make(m, analyze.sheets(ref["path"], m, data_dir("references", str(ref["id"]))))
    p = db.project(t["project_id"])
    db.update("refs", ref["id"], blueprint=bp, status="done")
    db.update("projects", p["id"], blueprint=blueprint.combine(p["blueprint"], bp))
    if not p["concept"]:
        db.insert("tasks", project_id=p["id"], kind="concepts")
    db.log("The format blueprint is ready.", p["id"])


def _concepts(t, beat):
    beat("Coming up with channel ideas")
    p = db.project(t["project_id"])
    got = concept.suggest(p, [c["name"] for c in p["concepts"]])
    db.update("projects", p["id"], concepts=got, status="pick")
    db.log(f"{len(got)} channel ideas are ready for you to pick from on the cartoon page.", p["id"], "tell")


def _install(t, beat):
    beat("Downloading Blender (about 430 MB, once)")
    blender.install()
    db.log("Blender is installed.", t["project_id"], "tell")


TASKS = {"analyze": _analyze, "concepts": _concepts, "install": _install}


def _video(vid, beat):
    v = db.video(vid)
    if v["state"] == "writing":
        try:
            write.write(vid, beat)
        except showable.NotShown as e:
            return _dropped(vid, str(e))
        db.update("videos", vid, state="making", attempts=0, error=None)
    elif v["state"] == "making":
        make.make(vid, beat)
        db.update("videos", vid, state="checking", attempts=0, error=None)
    elif v["state"] == "checking":
        beat("Checking the finished video")
        folder = video_dir(vid)
        said = db.loads((folder / "voice.json").read_text(encoding="utf-8"))["value"]
        bad = check.technical(folder / "video.mp4", said["seconds"], said["words"])
        seen = v["meta"].get("look") if not bad else None
        if not bad and not seen:
            tried = v["meta"].get("before") if v["meta"].get("repaired") else None
            seen = check.look(vid, quality.before(folder, [int(k) for k in tried]), v["meta"].get("why")) if tried else check.look(vid)
            if tried and _settled(vid, v, folder, seen, beat):
                return
            db.merge_meta(vid, look=seen)
            artist.want(seen.get("missing"), vid)              # what couldn't be drawn is on the list to learn, whatever happens to this video
        if not bad and not v["meta"].get("repaired") and _repair(vid, v, seen, beat):
            return
        notes = bad + [f"shot {p['shot']}: {p['what']}" for p in (seen or {}).get("problems", []) if p["level"] == "major"]
        ok = not bad and seen["ok"]
        db.update("videos", vid, state="ready" if ok else "held", checks=notes, note=None, error=None)
        handover(vid)
        shutil.rmtree(folder / "drawn", ignore_errors=True)    # pictures of earlier tries: nothing goes back to them now
        try:
            db.log(f"Report on \"{v['title']}\": " + quality.told(quality.report(vid)), v["project_id"])
        except Exception as e:                                 # the video is finished either way
            db.log(f"No report on \"{v['title']}\": {type(e).__name__}: {e}", v["project_id"])
        title = v["title"] or "The new video"
        db.log(f"\"{title}\" is ready to post on TikTok." if ok else f"\"{title}\" is finished, but have a look at it first: " + "; ".join(notes)[:200],
               v["project_id"], "tell")


def _dropped(vid, why):
    """This story can't be shown, so nothing is recorded or drawn: the next idea gets its turn (showable.py). After MOST_DROPPED in a row it stops and says so."""
    v = db.video(vid)
    if v["state"] != "writing":                                # Connor pressed stop meanwhile: nothing else starts
        return None
    gone = [*(v["meta"].get("instead_of") or []), vid]
    with db.transaction():
        db.merge_meta(vid, not_shown=why)
        db.update("videos", vid, state="rejected", note=f"Not made: {why}"[:300], error=None)
    db.log(f"\"{v['title']}\" isn't made: {why}.", v["project_id"])
    if len(gone) >= showable.MOST_DROPPED or not write.next_idea(v["project_id"]):
        n = f"{len(gone)} stories in a row" if len(gone) > 1 else "The last story"
        db.log(f"{n} couldn't be shown in pictures, so I made no cartoon." + ("" if len(gone) >= showable.MOST_DROPPED else " There are no unused ideas left."), v["project_id"], "tell")
        return None
    new = new_video(v["project_id"], v["sample"])
    db.merge_meta(new, instead_of=gone)
    return new


def _settled(vid, v, folder, seen, beat):
    """After the look at old and new pictures: a repair that isn't clearly better goes, and the shot is how it was. True when the video is put together once more for that."""
    beat("Comparing the new pictures with the old ones")
    script, look, good, bad = quality.settle(folder, v["script"], v["meta"], seen)
    db.merge_meta(vid, look=look, before=None, repairs=dict(v["meta"].get("repairs") or {}, why={**((v["meta"].get("repairs") or {}).get("why") or {}), **(look.pop("put_back", None) or {})}, accepted=good, rejected=sorted({*bad, *((v["meta"].get("repairs") or {}).get("rejected") or [])})))
    artist.want(seen.get("missing"), vid)
    db.log(f"Compared {len(good) + len(bad)} repaired shot(s) of \"{v['title']}\" with how they were: " + (f"kept {', '.join(map(str, good))}" if good else "none was better") + (f", put back {', '.join(map(str, bad))}" if bad else "") + ".", v["project_id"])
    if not bad:
        return False
    db.update("videos", vid, script=script, state="making", attempts=0, error=None)      # the old frames are there: only the sound and the video are made again
    return True


def _better(vid, v, script, wrong, beat):
    """(the script with only the new pictures that can be better, {shot: why its new picture was refused}), before anything is drawn. The old and the new plan are measured the same way.
    A shot whose new picture brings a new mistake gets one more, and otherwise stays as it was."""
    from studio import jobs
    folder, fps, refused = video_dir(vid), options.all()["draw_fps"], {}
    try:
        said = db.loads((folder / "voice.json").read_text(encoding="utf-8"))["value"]
        lay = lambda s: make.rehearse(make.timeline(s, said, fps), folder, beat)[0]      # noqa: E731
        old = lay(v["script"])
        for turn in range(2):
            new, bad = lay(script), {}
            for n in wrong:
                t = quality.worse(old[n - 1], new[n - 1]) or (["it's the same picture again, so nothing about the cause changed"] if quality.same(old[n - 1], new[n - 1]) else [])
                if t:
                    bad[n] = "; ".join(t)
            if not bad:
                break
            again = write.reshoot(script, {n: f"{wrong[n]} (The last try to mend it was worse: {t}. Change as little as possible.)" for n, t in bad.items()}) if not turn and ask.room(3)[0] else None
            if again:
                script = again
                continue
            for n, t in bad.items():                           # the old picture was no worse
                (a, i), (b, j) = quality.nth(script, n), quality.nth(v["script"], n)
                a["shots"][i] = b["shots"][j]
                refused[n] = t
            break
    except jobs.Interrupted:
        raise
    except Exception as e:                                     # not measured: the pictures are still compared after drawing
        db.log(f"The new pictures weren't measured against the old ones: {type(e).__name__}: {e}", v["project_id"])
    return script, refused


def _big(script, n):
    s, i = quality.nth(script, n)
    return bool(s["shots"][i].get("big"))


def _repair(vid, v, seen, beat):
    """Shots the last check found broken get new pictures and are drawn again, once per video. The words and the voice stay. True when it's
    going round again; when nothing better comes back, the video goes on as it is, with its notes. The old pictures are kept until the new ones have proven better (quality.py)."""
    from builder import feel
    wrong = {}
    for p in seen.get("problems") or []:
        if p["level"] == "major" and isinstance(p.get("shot"), int):
            wrong[p["shot"]] = (wrong.get(p["shot"], "") + " " + p["what"]).strip()
    left = []
    count = sum(len(s["shots"]) for s in v["script"].get("scenes") or [])
    if len(wrong) > MOST_REPAIRS and len(wrong) * 2 <= count:      # cartoon 26 had 9 broken shots of 47 and got no repair at all: the big moments go first, then the start of the story
        first = sorted(wrong, key=lambda n: (not (n <= count and _big(v["script"], n)), n))
        left, wrong = sorted(first[MOST_REPAIRS:]), {n: wrong[n] for n in sorted(first[:MOST_REPAIRS])}
        db.log(f"{len(first)} shots are broken, so the {MOST_REPAIRS} that matter most are repaired; left as they are: " + ", ".join(f"shot {n}" for n in left), v["project_id"])
    if not wrong or len(wrong) > MOST_REPAIRS or not options.all()["repair"] or not feel.directed(v["script"]):
        return False
    missing = [m for m in seen.get("missing") or [] if m.get("shot") not in left]
    new = artist.learn(artist.want(missing, vid), beat, keep=2, video_id=vid) if missing else []
    why = dict(wrong)
    for n in wrong:                                            # what kind of mistake: a camera or a relationship isn't mended with a new drawing
        said = next((p.get("fault") for p in seen["problems"] if p["shot"] == n and p.get("fault")), None)
        wrong[n] = (wrong[n] + " " + diagnose.advice(wrong[n], next((m for m in missing if m.get("shot") == n), None), said)[1]).strip()
    for m in missing:                                          # those shots can show it now
        if artist.bare(m.get("name")) in new and isinstance(m.get("shot"), int):
            wrong[m["shot"]] = (wrong.get(m["shot"], "") + f" It can be drawn now: use the {m['kind']} \"{artist.bare(m['name'])}\".").strip()
    beat("Planning better pictures for " + ", ".join(f"shot {k}" for k in sorted(wrong)))
    try:
        script = write.reshoot(v["script"], wrong)
    except Exception as e:                                     # a repair is a bonus: without it the video waits for Connor's eyes
        db.log(f"The weak shots couldn't be planned again: {type(e).__name__}: {e}", v["project_id"])
        return False
    refused = {}
    if script:
        script, refused = _better(vid, v, script, wrong, beat)
        script = script if len(refused) < len(wrong) else None
    folder, mine = video_dir(vid), [n for n in sorted(wrong) if n not in refused]
    kept = quality.keep(folder, mine) if script else []
    shot = lambda n: (lambda s, i: s["shots"][i])(*quality.nth(v["script"], n))      # noqa: E731
    db.merge_meta(vid, repaired=sorted(wrong) if script or refused else [0], first_look=seen, look=None if script else seen, why={str(n): why[n] for n in mine}, before={str(n): shot(n) for n in kept} or None,
                  repairs={"tried": sorted(wrong), "accepted": [], "rejected": sorted(refused), "why": {str(n): t for n, t in refused.items()}} if script or refused else None)
    if refused:
        db.log(f"Kept the old picture of {', '.join(f'shot {n}' for n in sorted(refused))}: the new one would have been worse (" + "; ".join(refused.values())[:200] + ").", v["project_id"])
    if not script:
        return False
    wrong = {n: why[n] for n in mine}
    db.update("videos", vid, script=script, state="making", attempts=0, error=None)
    db.log(f"Drawing {len(wrong)} shot(s) of \"{v['title']}\" again: " + "; ".join(f"{k}: {t}" for k, t in sorted(wrong.items()))[:300], v["project_id"])
    return True


def handover(vid):
    """The folder Connor posts from: the video, a cover picture and the caption to paste."""
    import re
    import shutil
    import cv2
    v = db.video(vid)
    s, folder = v["script"], video_dir(vid)
    out = folder / "ready"
    out.mkdir(exist_ok=True)
    name = re.sub(r"[^\w -]", "", s["title"]).strip()[:60] or f"video {vid}"
    shutil.copy2(folder / "video.mp4", out / f"{name}.mp4")
    (out / "caption.txt").write_text(caption(s), encoding="utf-8")
    try:
        made = cover.make(vid)
    except Exception as e:
        made = db.log(f"The cover didn't work out ({type(e).__name__}: {e}), so it's a picture from the video.", v["project_id"])
    if not made:
        first = (v["meta"].get("shots") or [{"seconds": 1}])[0]
        cap = cv2.VideoCapture(str(folder / "video.mp4"))
        cap.set(cv2.CAP_PROP_POS_MSEC, 600 * first["seconds"])
        ok, f = cap.read()
        cap.release()
        if ok:
            cv2.imwrite(str(out / "cover.jpg"), f)
    return out


def caption(script):
    return (script["caption"] + " " + " ".join("#" + h for h in script["hashtags"])).strip()


# ------------------------------------------------------------------------------------------ what runs when
_why = [0.0, None]


def waiting(fresh=20):
    """_studio_first(), asked at most every 20 seconds (it looks at memory, games and the studio)."""
    if time.time() - _why[0] > fresh:
        _why[:] = [time.time(), _studio_first()]
    return _why[1]


def _studio_first():
    """Why heavy work has to wait right now, or None."""
    from studio import autopilot, config, health, jobs
    try:
        if jobs.testing():
            return "the studio is making a test Short"
        if config.enabled() and not jobs.paused() and autopilot.status()["building"]:
            return "HussUniversity's Short goes first"
    except Exception:
        return None
    ok, why = health.ok_to_work(heavy=True)
    return None if ok else why


def new_video(project_id, sample=False, idea_id=None):
    """Starts the next video from the idea list. Raises ValueError when there's nothing to make it from."""
    idea = db.one("SELECT * FROM ideas WHERE id=?", int(idea_id)) if idea_id else write.next_idea(project_id)
    if not idea:
        raise ValueError("there are no unused ideas yet")
    with db.transaction():
        vid = db.insert("videos", project_id=project_id, idea_id=idea["id"], key=f"idea-{idea['id']}", sample=int(sample),
                        state="writing", title=idea["title"])
        db.update("ideas", idea["id"], status="used", video_id=vid)
    db.log(f"Starting \"{idea['title']}\".", project_id)
    return vid


def _day_start():
    t = time.localtime()
    return time.mktime((t.tm_year, t.tm_mon, t.tm_mday, 0, 0, 0, 0, 0, -1))


def autopilot():
    """For every channel switched on: keeps ideas in stock and starts at most the daily number of videos."""
    for p in db.q("SELECT id FROM projects WHERE running='on' AND sample_ok=1 AND concept IS NOT NULL"):
        if db.one(f"SELECT 1 FROM videos WHERE project_id=? AND state IN {ACTIVE}", p["id"]):
            continue
        today = db.one("SELECT COUNT(*) n FROM videos WHERE project_id=? AND created>=?", p["id"], _day_start())["n"]
        if today >= options.all()["videos_per_day"]:
            continue
        recent = db.q("SELECT state FROM videos WHERE project_id=? ORDER BY id DESC LIMIT 3", p["id"])
        if len(recent) == 3 and all(r["state"] == "failed" for r in recent):
            db.update("projects", p["id"], running="stopped")
            db.log("Three cartoons in a row failed, so I stopped making them. Press start when you want me to try again.", p["id"], "tell")
            continue
        if write.next_idea(p["id"]):
            new_video(p["id"])


def _needs_ideas():
    """A channel that runs low on ideas. Once a day at most while it still has one: most new ideas are dropped by the rating, and topping
    up until enough of them pass took 6 calls in a row (2026-12-23)."""
    rows = db.q("SELECT p.id FROM projects p WHERE p.concept IS NOT NULL AND p.not_ideas_before<=? AND "
                "(SELECT COUNT(*) FROM ideas i WHERE i.project_id=p.id AND i.status='new' AND i.video_id IS NULL)<3 AND "
                "(p.running='on' OR NOT EXISTS (SELECT 1 FROM ideas i WHERE i.project_id=p.id))", time.time())
    return next((p for p in rows if (db.get(f"topped_up_{p['id']}") or 0) < _day_start() or not write.next_idea(p["id"])), None)


def _unrated():
    """A channel with ideas nobody rated yet, so the best one can be made first."""
    return db.one("SELECT p.id FROM projects p WHERE p.concept IS NOT NULL AND p.not_ideas_before<=? AND "
                  "(SELECT COUNT(*) FROM ideas i WHERE i.project_id=p.id AND i.status='new' AND i.rating IS NULL)>1", time.time())


def tick():
    """One job, if there is one that may run now. True when something was done."""
    tid = _claim("tasks", "status IN ('queued','running')")
    if tid:
        t = db.one("SELECT * FROM tasks WHERE id=?", tid)
        _busy.set()
        try:
            with _alive("tasks", tid):
                TASKS[t["kind"]](t, _beat("tasks", tid))
            db.run("UPDATE tasks SET status='done', owner=NULL, note=NULL, error=NULL WHERE id=?", tid)
        except Exception as e:
            _failed("tasks", tid, e, t["project_id"])
        finally:
            _busy.clear()
        return True
    p = _needs_ideas()
    if p:
        _busy.set()
        try:
            write.ideas(p["id"])
            db.put(f"topped_up_{p['id']}", time.time())
        except Exception as e:
            db.run("UPDATE projects SET not_ideas_before=? WHERE id=?", getattr(e, "until", None) or time.time() + 3600, p["id"])
            db.log(f"No new ideas yet: {e}", p["id"])
        finally:
            _busy.clear()
        return True
    p = _unrated()
    if p:
        _busy.set()
        try:
            write.rate(p["id"])
        except Exception as e:                                 # unrated ideas can still be made, so nothing waits for this
            db.run("UPDATE projects SET not_ideas_before=? WHERE id=?", getattr(e, "until", None) or time.time() + 3600, p["id"])
            db.log(f"The ideas aren't rated yet: {e}", p["id"])
        finally:
            _busy.clear()
        return True
    autopilot()
    try:
        learn.weekly()
    except Exception as e:                                     # a note is never worth stopping a cartoon for
        db.log(f"The weekly cartoon note didn't get written: {type(e).__name__}: {e}")
    if db.get("paused"):
        return False
    if not db.one(f"SELECT 1 FROM videos WHERE state IN {ACTIVE}"):
        return _practice()
    heavy = "'making','checking'" if blender.installed() and not waiting() else "'none'"
    vid = _claim("videos", f"state IN ('writing',{heavy})")
    if not vid:
        return False
    _busy.set()
    try:
        with _alive("videos", vid):
            _video(vid, _beat("videos", vid))
        db.run("UPDATE videos SET owner=NULL, not_before=0 WHERE id=?", vid)
    except Exception as e:
        _failed("videos", vid, e, db.video(vid)["project_id"])
    finally:
        _busy.clear()
    return True


def _practice():
    """Nothing to make right now: learns to draw something that was missing, with calls today's cartoon didn't need."""
    if artist.practiced() or not artist.spare() or waiting():
        return False
    if db.one("SELECT 1 FROM projects WHERE running='on'") and not db.one("SELECT 1 FROM videos WHERE created>=?", _day_start()):
        return False                                           # today's own cartoon goes first
    _busy.set()
    try:
        return artist.practice(lambda note: None if not _stop.is_set() else _closing())
    except Exception as e:                                     # practice is never worth stopping for
        db.log(f"No drawing practice today: {type(e).__name__}: {e}")
        return False
    finally:
        _busy.clear()


def _closing():
    from studio.jobs import Interrupted
    raise Interrupted("Jarvis is closing")


def working():
    """True in the middle of a job (updates and restarts wait for it)."""
    return _busy.is_set()


def _loop(busy):
    cover.missing()
    while not _stop.is_set():
        did = False
        try:
            did = not busy() and tick()
        except Exception as e:
            db.log(f"The cartoon worker hit a problem and goes on: {type(e).__name__}: {e}")
        _stop.wait(1 if did else 10)
    db.close_thread()


def start(busy=lambda: False):
    global _thread
    if _thread and _thread.is_alive():
        return False
    recover()
    _stop.clear()
    _thread = threading.Thread(target=_loop, args=(busy,), daemon=True, name="cartoon-worker")
    _thread.start()
    return True


def shutdown(wait=5):
    _stop.set()
    if _thread:
        _thread.join(wait)
