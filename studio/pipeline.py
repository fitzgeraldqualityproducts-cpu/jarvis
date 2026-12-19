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
    from studio import video
    video.render(v["id"], progress=lambda s: ctx.beat(s))
    return "validating"


def validating(v, ctx):
    from studio import picfix, qa, video
    picfix.clear(v["id"])                     # a redo round (below) is used by exactly one render
    video.metadata(v["id"])
    r = qa.check(v["id"])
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
        r = qa.check(v["id"])
    if not r["ok"] and picfix.text_request(v["id"], r["failed"]):
        # video 102 (2026-12-17): words printed in a picture ("AI" on a chip) failed it for good; that picture is
        # redone and the Short checked again, once
        ctx.beat("Redoing the picture with stray writing in it")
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
    from studio import publish
    held = script.held_for_review(v["id"])
    if held:                                  # an originality-5 pass: never goes out until Connor approves it
        raise jobs.Wait(held, time.time() + 6 * 3600)
    m = publish.mode()
    if m == "manual":
        raise jobs.Wait("ready; waiting for Connor (publish mode is manual)", time.time() + 6 * 3600)
    meta = json.loads(v.get("meta") or "{}")
    if m == "private":
        meta["publish_plan"] = {"privacy": "private", "publish_at": None}
    else:
        slot = publish.next_slot()
        if slot - time.time() > 36 * 3600:
            raise jobs.Wait("waiting for its publishing slot", slot - 30 * 3600)
        meta["publish_plan"] = {"privacy": "private", "publish_at": slot}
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


def register():
    """Adds the stages (a stage that's already registered, e.g. by a test, is kept)."""
    for name, fn in (("researching", researching), ("scripting", scripting), ("fact_checking", fact_checking),
                     ("generating_audio", generating_audio), ("rendering", rendering), ("validating", validating), ("ready", ready), ("uploading", uploading),
                     ("processing", processing), ("scheduled", scheduled)):
        if name not in jobs.STAGES:
            jobs.register(name, fn)
