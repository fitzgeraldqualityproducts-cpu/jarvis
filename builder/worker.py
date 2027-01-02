"""The background worker: one job at a time, in its own thread, saved after every step.

    tasks    analyze (measure + blueprint), concepts, install (Blender)
    videos   writing -> making -> checking -> ready (Connor posts it) or held (it needs his eyes) or failed

HussUniversity goes first: nothing heavy starts here while the studio has a Short in the making. A job cut off by a crash or
restart is picked up again from its last finished step; one that keeps failing stops after a few tries and says why."""
import re
import shutil
import threading
import time
import uuid

from builder import artist, ask, blender, check, clock, compose, concept, cover, db, diagnose, export, eye, learn, make, options, quality, showable, stage, statusfile, verdict, video_dir, write

TRIES = 4
WAITS = (60, 600, 3600)
STALE = 300                 # a job whose worker hasn't been heard from for this long belongs to nobody
STOCK = 5                   # ideas that wait, rated and drawable; under that, new ones are thought up
TOP_UPS = 3                 # times a day at most (one call each, and one for the rating): on 2026-12-27 "no ideas left" stopped the cartoons twice, with one top-up a day
MOST_REPAIRS = 8            # drawn again after the last check, each round; with more broken shots than this, the ones that matter most
ROUNDS = 2                  # rounds of repairs one video may get at most; how many it gets is the setting "repair_rounds"
ROUND_CALLS = 6             # calls a round may need: new pictures, one more try, old next to new, its neighbours, and the row of all of them
ACTIVE = ("writing", "making", "checking")
MISTAKES = (LookupError, TypeError, ValueError, AttributeError, ArithmeticError, AssertionError, NameError)      # the code's own, as far as anybody can tell: trying the same thing again won't help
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
    if table == "videos" and isinstance(err, MISTAKES) and not isinstance(err, jobs.StudioError) and _goes_on(r, err):
        return
    if table == "videos" and isinstance(err, write.Dropped):
        _dropped_story(db.video(row), err)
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


def _dropped_story(v, err):
    """A story that didn't pass its checks: the next idea is tried, at most showable.MOST_DROPPED stories in a row. Cartoons 58 and 65 ended here, and somebody had to press the button again."""
    gone = [*(v["meta"].get("instead_of") or []), v["id"]]
    db.update("videos", v["id"], owner=None, state="failed", attempts=v["attempts"] + 1, error=str(err)[:500], note=None)
    nxt = len(gone) < showable.MOST_DROPPED
    db.log(f"{v['title']} didn't work out: {err}." + (" The next idea gets its turn." if nxt else ""), v["project_id"], "error")
    if nxt:
        _instead(v, gone)
    else:
        db.log(f"{len(gone)} stories in a row didn't work out, so I made no cartoon.", v["project_id"], "tell")


def _goes_on(r, err):
    """A mistake in the code (not Claude, not Blender, not a full disk) stopped this video. Cartoons 22 to 25 each ended here and waited for somebody to mend the code (2026-12-25/26).
    Now it goes on once in the plainest way: drawn as planned, without the rehearsal and the look before drawing; finished as it is, without repairs; or, for a story that
    broke while it was written, the next idea. True when it goes on. The log says where it broke, so the mistake can still be mended."""
    v = db.video(r["id"])
    at, state, meta = make.where(err), v["state"], v["meta"]
    told = f"{type(err).__name__}: {err} ({at})"
    if state == "making" and not meta.get("plain"):
        how, change = "drawing it the plain way, without the rehearsal and the look before drawing", {"plain": told}
    elif state == "checking" and not meta.get("as_it_is"):
        how, change = "finishing it as it is, without repairs", {"as_it_is": told}
    elif state == "writing":
        gone = [*(meta.get("instead_of") or []), v["id"]]
        db.update("videos", v["id"], owner=None, state="failed", error=told[:500], note=None)
        nxt = len(gone) < showable.MOST_DROPPED
        db.log(f"\"{v['title']}\" broke while it was written: {told}." + (" The next idea gets its turn." if nxt else ""), v["project_id"], "error")
        if nxt:
            _instead(v, gone)
        return True
    elif state == "checking" and (video_dir(v["id"]) / "video.mp4").exists():      # the cartoon is finished, and it isn't thrown away because the check of it broke twice
        note = f"My last check broke ({told}), so nobody has looked at this one yet"
        db.update("videos", v["id"], owner=None, state="held", checks=[note], note=None, error=None)
        try:
            handover(v["id"])
        except Exception as e:
            db.log(f"No ready folder for \"{v['title']}\": {type(e).__name__}: {e}", v["project_id"])
        db.log(f"\"{v['title']}\" is finished, but have a look at it first: {note}.", v["project_id"], "tell")
        return True
    else:
        return False
    db.merge_meta(v["id"], **change)
    db.update("videos", v["id"], owner=None, not_before=0, error=told[:500], note="Carrying on the plain way")
    db.log(f"\"{v['title']}\" hit a mistake in my own code ({told}), so I'm {how}.", v["project_id"], "error")
    return True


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


TIMED = {"writing": "writing the story", "checking": "final check and planning repairs"}      # make.make() times its own steps


def _video(vid, beat):
    """One step of a video, timed (clock.py). When it ends the video, the log says where its minutes went."""
    was = db.video(vid)["state"]
    if was not in TIMED:
        return _step(vid, beat)
    with clock.step(vid, TIMED[was]):
        out = _step(vid, beat)
    v = db.video(vid)
    took = clock.told(vid, v.get("created")) if was == "checking" and v["state"] in ("ready", "held") else ""
    if took:
        db.log(f"Time for \"{v['title']}\": {took}.", v["project_id"])
    return out


def _step(vid, beat):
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
        seen, film = None, None
        if not bad:
            beat("Holding the video against the approved pictures")
            film = export.verify(folder / "video.mp4", folder, v["meta"]["shots"], options.all()["draw_fps"], said["words"])
            if not film["ok"] and not v["meta"].get("export_again"):      # it was put together wrong: once more, from the same pictures
                db.merge_meta(vid, export_again=film["problems"])
                db.update("videos", vid, state="making", attempts=0, error=None)
                db.log(f"The finished video of \"{v['title']}\" isn't what was approved, so I'm putting it together again: " + "; ".join(film["problems"])[:300], v["project_id"])
                return
            if v["meta"].get("before") and not v["meta"].get("as_it_is") and _settled(vid, v, folder, beat):
                return
            v = db.video(vid)
            more = options.all()["repair"] and not v["meta"].get("as_it_is") and (v["meta"].get("rounds") or 0) < min(ROUNDS, options.all()["repair_rounds"]) and ask.room(ROUND_CALLS)[0]
            seen = check.look(vid, not more, beat)
            artist.want(seen.get("missing"), vid)              # what couldn't be drawn is on the list to learn, whatever happens to this video
            if more and _repair(vid, v, seen, beat):
                return
            seen = check.look(vid, True, beat) if more else seen      # nothing changes any more: this is the video that goes out
            v = db.video(vid)
            stamps, fixed = export.stamps(folder, v["meta"]["shots"]), v["meta"].get("repairs")
            db.merge_meta(vid, look=seen, export=film)
            if fixed:
                rows = quality.closed(fixed.get("rows") or [], folder, stamps, film)
                stays = sorted({r["shot"] for r in rows if r["decision"] == "accepted" and r["in_video"]})
                db.merge_meta(vid, repairs=dict(fixed, rows=rows, accepted=stays, rejected=sorted({r["shot"] for r in rows} - set(stays))))
            bad = film["problems"]
        notes = bad + [f"shot {p['shot']}: {p['what']}" for p in (seen or {}).get("problems", []) if p["level"] == "major"]
        ok = not bad and bool(seen) and seen["ok"]
        told = None
        try:
            told = quality.told(quality.report(vid))
        except Exception as e:                                 # the video is finished either way
            db.log(f"No report on \"{v['title']}\": {type(e).__name__}: {e}", v["project_id"])
        try:
            from builder import lessons
            wanted = lessons.from_video(vid, quality.report(vid)) if seen else []
            if wanted:
                db.log(f"Written down for a lesson, {len(wanted)} action{'s' if len(wanted) != 1 else ''} I couldn't draw in \"{v['title']}\": " + "; ".join(wanted)[:300] + ".", v["project_id"])
        except Exception as e:                                 # the list is a help for later: the video is finished either way
            db.log(f"The lessons list wasn't written: {type(e).__name__}: {e}", v["project_id"])
        ruled = verdict.decide(vid, not bad) if seen and told else None      # 8 of 10 shots and most big jokes (Connor, 2026-12-30): nobody has to decide a held one
        ok = ok or bool(ruled and ruled[0])
        db.update("videos", vid, state="ready" if ok else "held", checks=notes, note=None, error=None)
        handover(vid)
        shutil.rmtree(folder / "drawn", ignore_errors=True)    # pictures of earlier tries: nothing goes back to them now
        if told:
            db.log(f"Report on \"{v['title']}\": " + told, v["project_id"])
        title = v["title"] or "The new video"
        if ruled:
            db.log(f"\"{title}\" passed the check and is ready to post on TikTok: {ruled[1]}." if ok else f"\"{title}\" is finished but didn't pass, so it isn't for posting and I'm moving on to the next idea: {ruled[1]}.", v["project_id"], "tell")
            if ok:
                verdict.restart(v["project_id"], vid)
        else:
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
    if len(gone) >= showable.MOST_DROPPED:
        db.log(f"{len(gone)} stories in a row couldn't be shown in pictures, so I made no cartoon.", v["project_id"], "tell")
        return None
    return _instead(v, gone)


def _instead(v, gone):
    """The next idea in place of a story that was dropped or broke. With none left, new ideas are thought up first, and the cartoon starts when they are there (_owed):
    "no unused ideas left" used to be the end of it, and somebody had to press the button again."""
    if not write.next_idea(v["project_id"]):
        db.put(f"owed_{v['project_id']}", {"sample": v["sample"], "gone": gone, "since": time.time()})
        db.update("projects", v["project_id"], not_ideas_before=0)
        db.log("There are no unused ideas left, so I'm thinking up new ones and then start the next cartoon.", v["project_id"])
        return None
    new = new_video(v["project_id"], v["sample"])
    db.merge_meta(new, instead_of=gone)
    return new


def _owed():
    """Starts the cartoon that waited for new ideas (_instead), once there is one. After a day of waiting it's forgotten: by then the daily run has had its own turn."""
    for p in db.q("SELECT id FROM projects"):
        owed = db.get(f"owed_{p['id']}")
        if not owed:
            continue
        if time.time() - owed.get("since", 0) > 86400 or db.one(f"SELECT 1 FROM videos WHERE project_id=? AND state IN {ACTIVE}", p["id"]):
            db.put(f"owed_{p['id']}", None)
        elif write.next_idea(p["id"]):
            db.put(f"owed_{p['id']}", None)
            db.merge_meta(new_video(p["id"], owed.get("sample")), instead_of=owed.get("gone") or [])


def _settled(vid, v, folder, beat):
    """The repaired shots next to how they were, in the finished video: the better one stays. True when the video is put together once more, because an old picture came back."""
    beat("Comparing the new pictures with the old ones")
    old, fixed = v["meta"]["before"], dict(v["meta"].get("repairs") or {})
    turn = v["meta"].get("rounds") or 1
    pics = quality.before(folder, [int(k) for k in old])
    seen = check.compare(vid, pics, turn) if pics else {}
    rows = [dict(r, before=quality.strip(folder, r["shot"], turn, "before"), after=quality.strip(folder, r["shot"], turn, "after")) if r["try"] == turn and r["decision"] == "drawn" else r for r in fixed.get("rows") or []]
    script, out = quality.settle(folder, v["script"], old, seen, turn)
    good, bad = sorted(n for n, r in out.items() if r[0]), sorted(n for n, r in out.items() if not r[0])
    fixed.update(rows=quality.decided(rows, turn, out), accepted=sorted({*(fixed.get("accepted") or []), *good}), rejected=sorted({*(fixed.get("rejected") or []), *bad} - set(good)), why={**(fixed.get("why") or {}), **{str(n): out[n][1] for n in bad}})
    with db.transaction():
        db.merge_meta(vid, before=None, repairs=fixed)
        db.update("videos", vid, script=script, **(dict(state="making", attempts=0, error=None) if bad else {}))      # the old frames are there: only the sound and the video are made again
    db.log(f"Compared {len(out)} repaired shot(s) of \"{v['title']}\" with how they were: " + (f"kept {', '.join(map(str, good))}" if good else "none was better") + (". Put back " + "; ".join(f"shot {n} ({out[n][1][:120]})" for n in bad) if bad else "") + ".", v["project_id"])
    return bool(bad)


def _better(vid, v, script, wrong, beat, tried=None):
    """(the script with only the new pictures worth drawing, {shot: why its new picture was refused}), before anything is drawn. The old and the new plan are measured the same way.
    A shot whose new picture brings a new mistake gets one more try at a plan. What is only measured to be worse is drawn all the same, and decided by looking at both.
    tried = {shot: [its new pictures of earlier rounds]}: those aren't drawn a second time."""
    from studio import jobs
    folder, fps, refused = video_dir(vid), options.all()["draw_fps"], {}
    try:
        said = db.loads((folder / "voice.json").read_text(encoding="utf-8"))["value"]
        lay = lambda s: make.rehearse(make.timeline(s, said, fps), folder, beat)[0]      # noqa: E731
        old = lay(v["script"])
        for turn in range(2):
            new, bad = lay(script), {}
            for n in wrong:
                s, i = quality.nth(script, n)
                again = ["this very picture was tried already, and it was no better"] if any(quality.same(x, s["shots"][i]) for x in (tried or {}).get(n, [])) else []
                t = again or quality.refused(old[n - 1], new[n - 1])
                t = t or ([] if turn else quality.worse(old[n - 1], new[n - 1]))
                if t:
                    bad[n] = "; ".join(t)
            if not bad:
                break
            again = write.reshoot(script, {n: f"{wrong[n]} (The last try to mend it was worse: {t}. Change as little as possible.)" for n, t in bad.items()}) if not turn and ask.room(4)[0] else None
            if again:
                script = again
                continue
            for n in bad:
                s, i = quality.nth(script, n)
                t = quality.refused(old[n - 1], new[n - 1]) or ([bad[n]] if "tried already" in bad[n] else [])
                if not t:
                    continue
                (a, i), (b, j) = quality.nth(script, n), quality.nth(v["script"], n)
                a["shots"][i] = b["shots"][j]
                refused[n] = "; ".join(t)
            break
    except jobs.Interrupted:
        raise
    except Exception as e:                                     # not measured: the pictures are still compared after drawing
        db.log(f"The new pictures weren't measured against the old ones: {type(e).__name__}: {e}", v["project_id"])
    return script, refused


def _big(script, n):
    s, i = quality.nth(script, n)
    return bool(s["shots"][i].get("big"))


EMPTY = re.compile(r"\b(?:blank|empty)\b(?: [\w-]+){0,2} (?:screen|picture|frame|shot|image)\b|\b(?:screen|picture|frame|shot) is (?:completely |entirely |totally )?(?:blank|empty)\b", re.I)


def _first(script, seen, turn):
    """({shot: what's wrong} for this round, [the broken shots that have to wait]): the ones that lose the story first, then the big jokes, then in story order. The second round is only
    for what matters that much, or had no turn yet."""
    wrong, critical = {}, set()
    for p in seen.get("problems") or []:
        if p["level"] == "major" and isinstance(p.get("shot"), int):
            wrong[p["shot"]] = (wrong.get(p["shot"], "") + " " + p["what"]).strip()
            critical |= {p["shot"]} if p.get("weight") == "critical" else set()
    empty = {n for n, t in wrong.items() if EMPTY.search(t)}       # nothing at all to see: before everything else (cartoon 66, shot 21, wasn't even among the eight)
    critical |= empty
    count = sum(len(s["shots"]) for s in script.get("scenes") or [])
    broken = eye.glitched(seen)                                    # the picture itself looks broken: what Connor sees first, so it gets a turn before a story detail (eye.py)
    order = sorted(wrong, key=lambda n: (n not in empty, n not in broken, n not in critical, not (n <= count and _big(script, n)), n))
    mine = [n for n in order if not turn or n in critical or n in broken or n <= count and _big(script, n) or n not in seen.get("had", ())][:MOST_REPAIRS]
    return {n: wrong[n] for n in sorted(mine)}, sorted(set(order) - set(mine))


def _repair(vid, v, seen, beat):
    """Shots the last check found broken get new pictures and are drawn again, in up to ROUNDS rounds. The words and the voice stay. True when it's
    going round again; when nothing better comes back, the video goes on as it is, with its notes. The old pictures are kept until the new ones have proven better (quality.py),
    and every try goes on the list with its reason (meta "repairs")."""
    from builder import feel
    turn, fixed = v["meta"].get("rounds") or 0, dict(v["meta"].get("repairs") or {})
    rows = fixed.get("rows") or []
    wrong, left = _first(v["script"], dict(seen, had={r["shot"] for r in rows}), turn)
    if not wrong or not options.all()["repair"] or not feel.directed(v["script"]):
        return False
    if left:
        db.log(f"{len(wrong) + len(left)} shots are broken, so the {len(wrong)} that matter most are repaired" + (" first" if not turn else "") + "; waiting: " + ", ".join(f"shot {n}" for n in left), v["project_id"])
    missing = [m for m in seen.get("missing") or [] if m.get("shot") not in left]
    new = artist.learn(artist.want(missing, vid), beat, keep=ROUND_CALLS - 1, video_id=vid) if missing else []
    why, cause = dict(wrong), {}
    tries = lambda n: [r for r in rows if r["shot"] == n]      # noqa: E731
    for n in wrong:                                            # what kind of mistake: a camera or a relationship isn't mended with a new drawing
        said = next((p.get("fault") for p in seen["problems"] if p["shot"] == n and p["level"] == "major" and p.get("fault")), None)
        cause[n], line = diagnose.advice(wrong[n], next((m for m in missing if m.get("shot") == n), None), said)
        wrong[n] = (wrong[n] + " " + line).strip()
        for r in tries(n):
            wrong[n] += f" Tried before and {'kept, but still wrong' if r['decision'] == 'accepted' else 'no better'}: {r['plan'] or 'a new picture'} ({r['reason']}). Show it in another way."
    for m in missing:                                          # those shots can show it now
        if artist.bare(m.get("name")) in new and isinstance(m.get("shot"), int):
            wrong[m["shot"]] = (wrong.get(m["shot"], "") + f" It can be drawn now: use the {m['kind']} \"{artist.bare(m['name'])}\".").strip()
            why.setdefault(m["shot"], wrong[m["shot"]])
            cause.setdefault(m["shot"], "asset")
    beat("Planning better pictures for " + ", ".join(f"shot {k}" for k in sorted(wrong)))
    folder = video_dir(vid)
    try:
        film = folder / "video.mp4"
        script = write.reshoot(v["script"], wrong, images=check.sheets(film, v["meta"]["shots"], folder, sorted(wrong), "broken") if film.exists() else ())
    except Exception as e:                                     # a repair is a bonus: without it the video waits for Connor's eyes
        db.log(f"The weak shots couldn't be planned again: {type(e).__name__}: {e}", v["project_id"])
        return False
    shot = lambda s, n: (lambda a, i: a["shots"][i])(*quality.nth(s, n))      # noqa: E731
    refused = {}
    if script:
        for n in wrong if script.get("scenes") else ():        # only what the cause gives a reason to change
            if not tries(n) and cause[n] in ("camera", "position"):
                (a, i), was = quality.nth(script, n), shot(v["script"], n)
                small = diagnose.confined(cause[n], was, a["shots"][i])
                a["shots"][i] = a["shots"][i] if quality.same(was, small) else small
        script, refused = _better(vid, v, script, wrong, beat, {int(n): x for n, x in (fixed.get("plans") or {}).items()})
    if v["script"].get("scenes"):                              # where nothing better was found, and for broken shots without a turn: a close look at what can be shown (closeup.py)
        from builder import closeup
        had, given = bool(script and script.get("scenes")), script
        try:
            script, refused, near = closeup.instead(v["script"], script, wrong, why, cause, refused, left, seen.get("problems"), {int(n): x for n, x in (fixed.get("plans") or {}).items()})
        except Exception as e:                                 # a bonus on top of a bonus
            near, script = [], given
            db.log(f"No close looks for the broken shots: {type(e).__name__}: {e}", v["project_id"])
        if near and not had:                                   # no new plans came back at all: only the close looks are drawn
            refused = {**refused, **{n: "no new picture was found" for n in wrong if n not in near}}
        elif not had:
            script = given
        if near:
            db.log("A close look instead, for " + ", ".join(f"shot {n}" for n in near) + ": the action itself couldn't be shown any better.", v["project_id"])
    listed = [quality.note(shot(v["script"], n), n, turn + 1, why[n], cause[n], wrong[n], shot(script, n) if script and n not in refused else None, refused.get(n) if script else "no new picture was found") for n in sorted(wrong)] if v["script"].get("scenes") else []
    mine = [n for n in sorted(wrong) if n not in refused] if script else []
    kept = quality.keep(folder, mine) if mine else []
    plans = fixed.get("plans") or {}
    if script and script.get("scenes"):
        plans = {**plans, **{str(n): [*plans.get(str(n), []), shot(script, n)] for n in mine}}
    fixed.update(tried=sorted({*(fixed.get("tried") or []), *wrong}), accepted=fixed.get("accepted") or [], rejected=sorted({*(fixed.get("rejected") or []), *refused}), why={**(fixed.get("why") or {}), **{str(n): t for n, t in refused.items()}}, rows=rows + listed, plans=plans)
    db.merge_meta(vid, rounds=turn + 1, repaired=fixed["tried"], first_look=v["meta"].get("first_look") or seen, look=None if mine else seen, why={**(v["meta"].get("why") or {}), **{str(n): why[n] for n in mine}},
                  before={str(n): shot(v["script"], n) for n in kept} or None, repairs=fixed)
    if refused:
        db.log(f"Kept the old picture of {', '.join(f'shot {n}' for n in sorted(refused))}: " + "; ".join(refused.values())[:200] + ".", v["project_id"])
    if not mine:
        return False
    db.update("videos", vid, script=script, state="making", attempts=0, error=None)
    db.log(f"Drawing {len(mine)} shot(s) of \"{v['title']}\" again: " + "; ".join(f"{n}: {why[n]}" for n in mine)[:300], v["project_id"])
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
    """A channel that runs low on ideas: fewer than STOCK wait. TOP_UPS times a day at most while it still has one: most new ideas are dropped by the rating, and topping
    up until enough of them pass took 6 calls in a row (2026-12-23). With none at all, and a cartoon to make, it doesn't wait for tomorrow."""
    rows = db.q("SELECT p.id, p.running FROM projects p WHERE p.concept IS NOT NULL AND p.not_ideas_before<=? AND "
                f"(SELECT COUNT(*) FROM ideas i WHERE i.project_id=p.id AND i.status='new' AND i.video_id IS NULL)<{STOCK}", time.time())
    for p in rows:
        owed, none = db.get(f"owed_{p['id']}"), not write.next_idea(p["id"])
        if not (p["running"] == "on" or owed or not db.one("SELECT 1 FROM ideas WHERE project_id=?", p["id"])):
            continue
        if _top_ups(p["id"]) < (TOP_UPS + 2 if none else TOP_UPS):      # two more when there's nothing at all, and then it's tomorrow's turn after all
            return p
    return None


def _top_ups(pid, add=0):
    """How often this channel's ideas were topped up today."""
    day, n = db.get(f"top_ups_{pid}") or (0, 0)
    n = (n if day >= _day_start() else 0) + add
    if add:
        db.put(f"top_ups_{pid}", [time.time(), n])
    return n


def _unrated():
    """A channel with ideas nobody rated yet, so the best one can be made first."""
    return db.one("SELECT p.id FROM projects p WHERE p.concept IS NOT NULL AND p.not_ideas_before<=? AND "
                  "(SELECT COUNT(*) FROM ideas i WHERE i.project_id=p.id AND i.status='new' AND i.rating IS NULL)>1", time.time())


def tick():
    """One job, if there is one that may run now. True when something was done."""
    if db.get("moved_to"):                                     # another computer makes the cartoons now (move.py)
        return False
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
            _top_ups(p["id"], 1)                               # counted before the call: one that fails has used its turn too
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
    _owed()
    autopilot()
    try:
        learn.weekly()
    except Exception as e:                                     # a note is never worth stopping a cartoon for
        db.log(f"The weekly cartoon note didn't get written: {type(e).__name__}: {e}")
    try:
        from builder import tiktok
        tiktok.daily()                                         # the views of posted cartoons, once a day and only when Connor connected TikTok
    except Exception as e:
        db.log(f"The TikTok views weren't read: {type(e).__name__}: {e}")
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
    if not db.get("moved_to"):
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
    statusfile.start(_stop)
    return True


def shutdown(wait=5):
    _stop.set()
    if _thread:
        _thread.join(wait)
