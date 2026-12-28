"""The production stages the worker runs for each Short (registered in jobs.STAGES).

researching       picks the best ready idea (topics.pick_next) and does its free research (topics.prepare)
scripting         writes the first draft (script.draft_step)
fact_checking     checks the newest draft; one revision, then it must pass or the job stops
generating_audio  narrates the passed script in the channel voice and validates the audio
rendering         visual plan, word timings, original scenes, captions -> short.mp4
validating        upload metadata + the QA gate; a pass makes it "ready"
ready             waits for its publishing slot (publish_mode "manual" = waits for Connor)
uploading         resumable, idempotent upload to the locked channel (publish.upload)
processing        until YouTube finishes processing; then scheduled / published
scheduled         until the publish time, then confirms it really went public"""
import json
import time

from studio import data_dir, db, jobs, script, topics


PICK_TRIES = 3                 # ideas tried per job when the free research skips one


def _topic(v):
    t = topics.topic(v["topic_id"]) if v.get("topic_id") else None
    if not t:
        raise jobs.Permanent("the job has no topic")
    return t


def researching(v, ctx):
    if not v.get("topic_id"):
        for _ in range(PICK_TRIES):
            t = topics.pick_next()
            if not t:
                raise jobs.QuotaWait("no ideas are ready yet; topic discovery will add more")
            # free research first (sourced numbers, then the newcomer facts): an idea whose set-up no page states
            # is skipped here, before the 6-9 Claude calls a script that can't explain itself used to cost
            skip = topics.prepare(topics.topic(t["id"]) or t, progress=lambda s: ctx.beat(s))
            if not skip:
                break
            topics.set_status(t["id"], "rejected", reject_reason=skip[:300] + " (skipped before writing)")
            from studio import lessons
            lessons.record("ideas", [skip[:300]], t)
        else:
            raise jobs.QuotaWait("the next ideas all need background no source states; topic discovery will add more")
        db.set_video(v["id"], topic_id=t["id"], title=t["title"])
        topics.set_status(t["id"], "in_production", video_id=v["id"], script_status="writing")
    return "scripting"


def scripting(v, ctx):
    t = _topic(v)
    if not script.latest(v["id"], "draft"):
        # the arm of a running test is given out here, before the writing, so the draft is written to its own length
        # (Short 56, 2026-12-04: written at 88 words, then checked against the very short test's 33-43)
        from studio import experiments
        experiments.instruction(t)
        with experiments.applied(t.get("id")):
            script.draft_step(t, v["id"])
    ctx.beat("draft written")
    return "fact_checking"


def fact_checking(v, ctx):
    t = _topic(v)
    if script.latest(v["id"], "passed"):
        return "generating_audio"
    if not script.latest(v["id"], "draft"):
        script.revise_step(t, v["id"])
        ctx.beat("revised")
    try:
        result, _ = script.check_step(t, v["id"])
    except script.ScriptRejected:
        topics.set_status(t["id"], "rejected", reject_reason="script failed the fact-check")
        raise
    if result == "revise":
        script.revise_step(t, v["id"])
        return "fact_checking"
    return "generating_audio"


def _plan_ahead(vid, row):
    """Plans the visuals (a Claude call) in the background while the narration is made on the Mac,
    so rendering doesn't wait for it. Returns a function that waits and saves the plan."""
    import threading
    from studio import video
    if "scenes" in json.loads(db.video(vid).get("meta") or "{}"):
        return lambda: None
    box = {}

    def work():
        try:
            box["scenes"] = video.plan(row)
        except Exception:
            pass                                    # render() plans it again the usual way
        finally:
            db.close_thread()
    t = threading.Thread(target=work, daemon=True, name=f"studio-plan-{vid}")
    t.start()

    def finish():
        t.join(600)
        if box.get("scenes"):
            meta = json.loads(db.video(vid).get("meta") or "{}")
            if "scenes" not in meta:
                meta["scenes"] = box["scenes"]
                db.set_video(vid, meta=json.dumps(meta))
    return finish


def generating_audio(v, ctx):
    from studio import narration
    row = script.latest(v["id"], "passed")
    if not row:
        raise jobs.Permanent("there's no fact-checked script to narrate")
    out = data_dir("videos", str(v["id"])) / "voice.wav"
    planned = _plan_ahead(v["id"], row)
    try:
        rec = narration.narrate(row["body"], out, v["id"])
    except narration.NarrationError as e:
        raise jobs.Transient(str(e))
    finally:
        planned()
    if rec["seconds"] > 60:
        raise jobs.Permanent(f"the narration is {rec['seconds']:.0f} s; Shorts here must stay under a minute")
    db.set_video(v["id"], duration=rec["seconds"])
    return "rendering"


def rendering(v, ctx):
    from studio import claude, video
    if json.loads(dict(v).get("meta") or "{}").get("stills_wait"):       # its pictures wait for Claude's check: no work until then
        claude.check_open()
    video.render(v["id"], progress=lambda s: ctx.beat(s))
    return "validating"


def _out_of_calls(v):
    """Raises the wait at once when this very cut already passed its other checks and only waits for the final review's
    Claude call, with today's calls still used up. The whole set of checks used to run again every 30 minutes just to
    find that out (Short 107, 2026-12-18: 37 times)."""
    from studio import claude, finalreview
    v = db.video(v["id"]) or v
    meta = json.loads(v["meta"] or "{}")
    sig = meta.get("review_waits")
    if sig and sig not in (meta.get("review_cache") or {}) and sig == finalreview.cut_sig(v["path"]):
        claude.check_cap()


def _checked(vid):
    """qa.check, remembering a cut that only waits for the final review's Claude call."""
    from studio import finalreview, qa
    try:
        return qa.check(vid)
    except jobs.QuotaWait:
        now = db.video(vid)
        db.set_video(vid, meta=json.dumps(dict(json.loads(now["meta"] or "{}"),
                                               review_waits=finalreview.cut_sig(now["path"]))))
        raise


def validating(v, ctx):
    from studio import picfix, qa, video
    _out_of_calls(v)
    picfix.clear(v["id"])                     # a redo round (below) is used by exactly one render
    video.metadata(v["id"])
    r = _checked(v["id"])
    fr = json.loads(db.video(v["id"])["meta"] or "{}").get("final_review")
    if fr and picfix.request(v["id"], fr):
        # Connor's pick 1 (2026-12-14): the scenes the final review flagged for their pictures are redone and the
        # Short is rendered and checked again (once), instead of failing or going out with them
        ctx.beat("Redoing the pictures the final review flagged")
        return "rendering"
    if fr and picfix.restore_best(v["id"]):
        # Connor's pick 2 (2026-12-19): the last redo scored lower than an earlier cut (Short 110: 6 -> 5), so the
        # better cut is put back and checked (its review is cached: no Claude call)
        ctx.beat("Putting back the better-scoring cut")
        video.metadata(v["id"])               # its own pictures' credits (Short 113's named the thrown-away cut's)
        r = qa.check(v["id"])
    if not r["ok"] and picfix.text_request(v["id"], r["failed"]):
        # video 102 (2026-12-17): words printed in a picture ("AI" on a chip) failed it for good; that picture is
        # redone and the Short checked again, once
        ctx.beat("Redoing the picture with stray writing in it")
        return "rendering"
    if not r["ok"] and picfix.repair_request(v["id"], r["failed"]):
        # Connor's pick (2026-12-28): Shorts 120, 121 and 133 were finished videos thrown away over a few words on the
        # screen; those scenes are shown without their extra text and the Short is checked again, once
        ctx.beat("Taking the faulty words off the screen")
        return "rendering"
    if not r["ok"]:
        if v.get("topic_id"):
            topics.set_status(v["topic_id"], script_status="passed", publish_status="qa_failed")
        from studio import lessons
        lessons.record("video", [f"qa: {c['name']} ({c['detail']})" for c in r["failed"]],
                       topics.topic(v["topic_id"]) if v.get("topic_id") else None, v["id"])
        if any(c["name"] == "final-cut review" for c in r["failed"]):
            from studio import health
            fr = next(c for c in r["failed"] if c["name"] == "final-cut review")
            health.notify(f"final_review_blocked_{v['id']}", f"A Short ({db.video(v['id']).get('title') or v['id']}) was stopped "
                          f"before upload: the final-cut review found major problems ({str(fr['detail'])[:200]}).",
                          level="warn")
        raise jobs.Permanent("failed QA: " + "; ".join(f"{c['name']} ({c['detail']})" for c in r["failed"][:5]))
    if v.get("topic_id"):
        topics.set_status(v["topic_id"], publish_status="ready")
    try:                                      # passed but scored low: notes for the next Shorts (Connor, 2026-12-17)
        from studio import finalreview
        finalreview.remember_low_score(v["id"])
    except Exception:
        pass
    return "ready"


def ready(v, ctx):
    from studio import publish, video
    held = script.held_for_review(v["id"])
    if held and script.remakes_itself(v["id"]):
        from studio import picfix
        if picfix.broken_request(v["id"]):
            ctx and ctx.beat("Making the broken picture again")
            return "rendering"
        if v.get("topic_id"):
            topics.set_status(v["topic_id"], script_status="passed", publish_status="qa_failed")
        raise jobs.Permanent(f"dropped: {script._broken_picture(v)}, also after it was made again")
    if held and script._broken_picture(v):
        from studio import health
        health.notify(f"broken_picture_{v['id']}", f"Short {v['id']} ({v.get('title') or 'untitled'}) is finished, but "
                      f"{script._broken_picture(v)}. It waits for your thumbs up; say \"approve the held Short\" to let it "
                      f"go out, or leave it and it never goes out by itself.", "info")
    if held:                                  # an originality-5 pass: never goes out until Connor approves it
        raise jobs.Wait(held, time.time() + 6 * 3600)
    m = publish.mode()
    if m == "manual":
        raise jobs.Wait("ready; waiting for Connor (publish mode is manual)", time.time() + 6 * 3600)
    plan = {"privacy": "private", "publish_at": None}
    if m != "private":
        slot = publish.next_slot()
        if slot - time.time() > 36 * 3600:
            raise jobs.Wait("waiting for its publishing slot", slot - 30 * 3600)
        plan["publish_at"] = slot
    # The description is written again from the pictures it really has, however it was approved: Short 131 (2026-12-22)
    # waited for its thumbs up still crediting a photo from the cut that was thrown away
    video.metadata(v["id"], keep_title=True)
    meta = json.loads(db.video(v["id"])["meta"] or "{}")
    meta["publish_plan"] = plan
    db.set_video(v["id"], meta=json.dumps(meta))
    return "uploading"


def uploading(v, ctx):
    from studio import publish
    plan = json.loads(v.get("meta") or "{}").get("publish_plan") or {"privacy": "private", "publish_at": None}
    publish.upload(v["id"], plan["privacy"], plan.get("publish_at"), progress=lambda f: ctx.beat(f"uploaded {f:.0%}"),
                   stop=ctx.stopping)
    return "processing"


def processing(v, ctx):
    from studio import publish
    r = publish.verify(v["id"])
    if r["state"] in ("processing", "missing"):
        raise jobs.Wait("YouTube is still processing it", time.time() + 300)
    if r["state"] == "failed":
        from studio import lessons
        lessons.record("publish", [f"youtube rejected: {r.get('problem')}"], None, v["id"])
        raise jobs.Permanent(f"YouTube rejected the upload: {r.get('problem')}")
    if r["state"] == "scheduled":
        return "scheduled"
    if v.get("topic_id"):
        topics.set_status(v["topic_id"], "published" if r["state"] == "published" else "uploaded_private",
                          publish_status=r["state"])
    return "published"


def scheduled(v, ctx):
    from studio import publish
    r = publish.verify(v["id"])
    if r["state"] == "scheduled":
        at = (publish.job(v["id"]) or {}).get("publish_at")
        raise jobs.Wait("scheduled on YouTube", (float(at) if at else time.time()) + 600)
    if r["state"] == "failed":
        from studio import lessons
        lessons.record("publish", [f"youtube rejected: {r.get('problem')}"], None, v["id"])
        raise jobs.Permanent(f"YouTube rejected the video: {r.get('problem')}")
    if r["state"] != "published":
        raise jobs.Wait(f"expected it to be public by now; YouTube says {r['state']}", time.time() + 1800)
    if v.get("topic_id"):
        topics.set_status(v["topic_id"], "published", publish_status="published")
    return "published"


def recheck_problem(v):
    """Why `studio recheck` won't touch this Short (None = it may). Only a real Short that failed at the quality
    checks alone, with its rendered short.mp4 still on disk: never a test, never a live or published one."""
    import os
    if not v:
        return "there's no such Short"
    if v["state"] != "failed":
        return f"it is {v['state']}, not failed"
    if (v["stage_done"] or "") != "rendering" or "failed QA" not in (v["error"] or ""):
        return "it didn't fail at the quality checks (only a Short stopped by QA can be re-checked)"
    if not v["path"] or not os.path.isfile(v["path"]):
        return "its rendered video is gone"
    return None


def recheck(video_id):
    """Connor (2026-12-17, real Short 96 failed QA only on its sources): re-runs the normal "validating" stage on
    the Short already rendered (no re-render). A pass makes it "ready" and the worker takes it from there exactly
    like any other finished Short (held-for-review, publish mode, posting slots, guard all unchanged); a fail puts
    it back to failed with the new reasons. Returns (new state, message)."""
    v = db.video(video_id)
    v = dict(v) if v else None
    why = recheck_problem(v)
    if why:
        return None, f"Video {video_id} can't be re-checked: {why}."
    register()
    now = time.time()
    with db.transaction() as c:          # owned by us, so the running worker can't pick it up at the same time
        n = c.execute("UPDATE videos SET state='validating', owner=?, heartbeat=?, attempts=0, error=NULL, "
                      "error_kind=NULL, not_before=0, finished=NULL, updated=?, state_since=? "
                      "WHERE id=? AND state='failed'", (jobs._ident, now, now, now, video_id)).rowcount
    if not n:
        return None, f"Video {video_id} changed while starting the re-check; nothing done."
    state = jobs.run_one(dict(db.video(video_id)))
    if state == "ready":
        return state, f"Video {video_id} passed every check: it's ready and goes out on the normal schedule."
    if state == "rendering":
        return state, (f"Video {video_id}: the final review asked for some pictures to be redone; the studio "
                       f"re-renders them and checks it again by itself.")
    err = (db.video(video_id)["error"] or "").replace("Permanent: ", "")
    return state, f"Video {video_id} still doesn't pass: {err[:400]}"


HELD_KEY = "held_by_choice"


def held_by_choice():
    """{video id: {"t", "title"}}: finished Shorts that passed and that Connor chose to hold (hold), until promoted or let
    go. Held by hand before this existed, Short 129 (2026-12-22) counted as if it had never passed: the count of failures
    in a row went back to 2, and its idea could be written again, which would have blocked it from ever going out."""
    d = db.get(HELD_KEY)
    return {int(k): v for k, v in d.items()} if isinstance(d, dict) else {}


def _set_held(video_id, what):
    d = {str(k): v for k, v in held_by_choice().items() if k != int(video_id)}
    if what:
        d[str(int(video_id))] = what
    db.put(HELD_KEY, d)


LET_GO_KEY = "ideas_let_go"
KEEP_IDEA_DAYS = 14


GOOD_TEST = 7            # a test Short the final review scored this high, with no major problem, can be promoted


def _good_as_it_is(meta):
    fr = json.loads(meta or "{}").get("final_review") or {}
    return isinstance(fr.get("score"), (int, float)) and fr["score"] >= GOOD_TEST and not any(
        isinstance(p, dict) and p.get("severity") == "major" for p in fr.get("problems") or [])


def keeping_idea(now=None):
    """Ids of held Shorts whose idea is still their own: the ones held by choice, and any real (autopilot) Short held to be
    re-made, for two weeks after its last make. Short 127 (2026-12-22) was held and re-made like a test, so its idea went
    back on the list and Short 130 was made from the very same one. A plain test gives its idea back, unless it came out
    good enough to post as it is: Short 133 was started on the idea of test Short 124 (7/10, nothing major)."""
    from studio.__main__ import TEST_HOLD
    since = (now or time.time()) - KEEP_IDEA_DAYS * 86400
    gone = set(db.get(LET_GO_KEY) or [])
    held = {r["id"] for r in db.q("SELECT id, idem_key, meta FROM videos WHERE state='rejected' AND error=? "
                                  "AND COALESCE(finished, updated, created, 0)>?", TEST_HOLD, since)
            if str(r["idem_key"] or "").startswith("auto-") or _good_as_it_is(r["meta"])}
    return (held - gone) | set(held_by_choice())


def hold(video_id):
    """Takes a finished Short that passed its checks out of the posting line, when Connor asks for it: it can be re-made
    (studio test --video) and promoted later. It still counts as one that passed, and its idea stays its own. One already
    held as a test Short is only marked. Returns (True or None, message)."""
    from studio.__main__ import TEST_HOLD
    v = db.video(video_id)
    now = time.time()
    if v and v["state"] == "rejected" and v["error"] == TEST_HOLD and v["stage_done"] == "validating":
        pass
    elif v and v["state"] == "ready":
        with db.transaction() as c:
            n = c.execute("UPDATE videos SET state='rejected', error=?, error_kind='permanent', owner=NULL, finished=?, "
                          "updated=?, state_since=? WHERE id=? AND state='ready'",
                          (TEST_HOLD, now, now, now, video_id)).rowcount
        if not n:
            return None, f"Video {video_id} has just moved on (it may be uploading); nothing done."
    else:
        return None, (f"Video {video_id} is {v['state'] if v else 'missing'}. Only a finished Short that passed its checks "
                      "and hasn't started uploading can be held; nothing done.")
    _set_held(video_id, {"t": now, "title": v["title"]})
    db.put(LET_GO_KEY, [i for i in db.get(LET_GO_KEY) or [] if i != int(video_id)])
    if v["topic_id"]:
        topics.set_status(v["topic_id"], "in_production", publish_status="held")
    db.insert("INSERT INTO decisions(t, area, decision, evidence) VALUES(?,?,?,?)", now, "publish",
              f"Short {video_id} held by choice", json.dumps({"title": v["title"]}))
    return True, f"Video {video_id} is held: it won't be posted, and its idea is kept for it. `promote {video_id}` puts it back."


def let_go(video_id):
    """Gives up on a held Short: it stays held, and its idea can be used for a new one."""
    if int(video_id) not in keeping_idea():
        return None, f"Video {video_id} isn't a held Short that keeps its idea; nothing done."
    _set_held(video_id, None)
    db.put(LET_GO_KEY, sorted(set(db.get(LET_GO_KEY) or []) | {int(video_id)}))
    topics.release_tested()
    return True, f"Video {video_id} stays held, and its idea can be used for a new Short."


def promote(video_id):
    """A held test Short that turned out well becomes a real one, when Connor asks for it (2026-12-21: eight finished
    Shorts had been sitting unused). The rendered video goes through the same quality checks as every real Short (no
    re-render); only a full pass makes it "ready", and from there the posting slots, publish mode and channel guard are
    the usual ones. Anything else leaves it held. Returns (new state or None, message)."""
    import os
    from studio import qa, video
    from studio.__main__ import TEST_HOLD
    v = db.video(video_id)
    if not v or v["state"] != "rejected" or v["error"] != TEST_HOLD:
        return None, f"Video {video_id} isn't a held test Short; nothing done."
    if not v["path"] or not os.path.isfile(v["path"]):
        return None, f"Video {video_id}'s rendered video is gone; nothing done."
    other = v["topic_id"] and db.one("SELECT id, state FROM videos WHERE topic_id=? AND id!=? AND state NOT IN "
                                     "('failed','rejected') ORDER BY id DESC LIMIT 1", v["topic_id"], video_id)
    if other:
        return None, f"Video {other['id']} ({other['state']}) is already a real Short of the same idea; nothing done."
    video.metadata(video_id)
    r = qa.check(video_id)
    if not r["ok"]:
        why = "; ".join(f"{c['name']} ({c['detail']})" for c in r["failed"][:4])
        return "rejected", f"Video {video_id} stays held, it doesn't pass the checks for a real Short: {why[:400]}"
    with db.transaction() as c:
        n = c.execute("UPDATE videos SET state='ready', stage_done='validating', owner=NULL, attempts=0, error=NULL, "
                      "error_kind=NULL, not_before=0, finished=NULL, updated=?, state_since=? WHERE id=? AND "
                      "state='rejected' AND error=?", (time.time(), time.time(), video_id, TEST_HOLD)).rowcount
    if not n:
        return None, f"Video {video_id} changed during the checks; nothing done."
    _set_held(video_id, None)
    if v["topic_id"]:
        topics.set_status(v["topic_id"], "in_production", video_id=video_id, script_status="passed",
                          publish_status="ready")
    db.insert("INSERT INTO decisions(t, area, decision, evidence) VALUES(?,?,?,?)", time.time(), "publish",
              f"held test Short {video_id} made a real one", json.dumps({"title": v["title"]}))
    return "ready", f"Video {video_id} passed every check: it's ready and goes out on the normal schedule."


def register():
    """Adds the stages (a stage that's already registered, e.g. by a test, is kept)."""
    for name, fn in (("researching", researching), ("scripting", scripting), ("fact_checking", fact_checking),
                     ("generating_audio", generating_audio), ("rendering", rendering), ("validating", validating), ("ready", ready), ("uploading", uploading),
                     ("processing", processing), ("scheduled", scheduled)):
        if name not in jobs.STAGES:
            jobs.register(name, fn)
