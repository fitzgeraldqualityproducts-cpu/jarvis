"""What the cartoon page (/cartoons) shows, and its buttons. The page never sees a file path it could change; it names things by id."""
import json
import os
import subprocess
import sys

from builder import artist, ask, blender, concept, cover, data_dir, db, learn, marks, move, options, quality, video_dir, worker, write

STEPS = {"writing": "Writing", "making": "Making", "checking": "Checking", "ready": "Ready to post", "held": "Needs your eyes",
         "posted": "Posted", "failed": "Didn't work", "rejected": "Turned down"}


def state():
    projects = [_project(r["id"]) for r in db.q("SELECT id FROM projects ORDER BY id DESC LIMIT 20")]
    tasks = db.q("SELECT id, project_id, kind, status, note, error, not_before FROM tasks WHERE status IN ('queued','running','failed') ORDER BY id DESC LIMIT 20")
    return {"projects": projects, "tasks": tasks, "blender": blender.installed(), "paused": bool(db.get("paused")),
            "waiting": move.why() or worker.waiting(), "moved": move.why(), "claude": {"used": ask.used(), "max": options.all()["claude_per_day"]},
            "options": options.all(), "drawings": artist.shown(), "log": db.q("SELECT t, level, msg FROM log ORDER BY id DESC LIMIT 60")}


def _project(pid):
    p = db.project(pid)
    refs = [{"id": r["id"], "status": r["status"], "measured": _numbers(db.loads(r["measured"]))}
            for r in db.q("SELECT id, status, measured FROM refs WHERE project_id=? ORDER BY id", pid)]
    videos = [_video(r["id"]) for r in db.q("SELECT id FROM videos WHERE project_id=? ORDER BY id DESC LIMIT 60", pid)]
    return {**{k: p[k] for k in ("id", "name", "status", "blueprint", "concepts", "concept", "sample_ok", "running")},
            "refs": refs, "videos": videos, "files": concept.files(pid) if p["concept"] else [],
            "ideas": [{k: i[k] for k in ("id", "title", "hook", "category", "rating")} for i in write.waiting(pid)[:40]]}


def _numbers(m):
    if not m:
        return None
    return {"seconds": m["seconds"], "cuts": m["editing"]["cuts"], "shot_s": m["editing"]["shot_average_s"],
            "pace": m["sound"].get("pace"), "problem": m.get("transcript_problem")}


def _video(vid):
    v = db.video(vid)
    s, meta = v["script"], v["meta"]
    return {**{k: v[k] for k in ("id", "title", "state", "note", "error", "seconds", "sample", "checks", "views", "created", "not_before")},
            "step": STEPS.get(v["state"], v["state"]), "has_video": bool(v["path"]), "here": bool(v["path"]) and bool(media("video", vid)), "working": bool(v["owner"]),
            "drawn": v["state"] in worker.ACTIVE and bool(media("live", vid)),
            "script": s and {"title": s["title"], "text": write.spoken(s), "caption": worker.caption(s),
                             "scenes": [{"place": x["place"], "say": x["say"], "shows": [t["shows"] for t in x["shots"]]} for x in s["scenes"]]},
            "cover": meta.get("cover"), "covers": cover.options(vid) if v["path"] else 0, "cover_at": _changed(media("cover", vid)),
            "judge": meta.get("judge"), "look": meta.get("look"), "report": _report(meta.get("report")), "sound": meta.get("sound"), "timing": meta.get("timing"),
            "said": [r["note"] for r in db.q("SELECT note FROM examples WHERE video_id=? AND kind='connor' ORDER BY id", vid)],
            "marking": marks.state(meta) if v["path"] and v["state"] in ("ready", "held", "posted") else None,
            "drafts": db.one("SELECT COUNT(*) n FROM drafts WHERE video_id=?", vid)["n"]}


def _report(r):
    """The last check of the pictures: a few sentences, and the shots that aren't right."""
    if not r:
        return None
    return {"told": quality.told(r), "shots": [{k: p[k] for k in ("shot", "words", "wrong", "kind", "ok")} for p in r["problems"] if p["wrong"]]}


def _changed(f):
    """When the file last changed, so the page fetches a new cover."""
    try:
        return int(f.stat().st_mtime * 1000) if f else 0
    except OSError:
        return 0


def drawing(row_id):
    """The test picture of something Jarvis learned to draw, or None."""
    return artist.file(row_id)


def _drawing(use):
    def f(req):
        name = artist.switch(req["drawing"], use)
        return f"I'll use the {name} in new cartoons again." if use else f"I won't use the {name} in new cartoons."
    return f


def media(kind, vid, n=None):
    """The file for a video's preview or cover (n = one of the other covers), or the newest finished drawing of one being made ("live"). None if there is none."""
    if kind == "shot":                                            # one shot's three pictures, for marking it good or bad (marks.py)
        return marks.strip(vid, n) if n else None
    if kind == "live":
        drawn = sorted((video_dir(vid) / "shots").glob("*/f*.jpg")) if db.one("SELECT 1 FROM videos WHERE id=?", vid) else []
        return drawn[-2] if len(drawn) > 1 else None           # the very newest may still be half written
    f = video_dir(vid) / ("video.mp4" if kind == "video" else f"covers/{int(n)}.jpg" if n else "ready/cover.jpg")
    return f if db.one("SELECT 1 FROM videos WHERE id=?", vid) and f.is_file() else None


def brand_file(pid, name):
    if name not in ("profile.png", "banner.png", "description.txt", "strategy.md"):
        return None
    f = data_dir("brand", str(int(pid))) / name
    return f if f.is_file() else None


def upload(stream, length, filename, project_id=None, link=""):
    from builder import intake
    try:
        pid = intake.save_upload(stream, length, filename, project_id, link)
    except intake.Refused as e:
        return {"ok": False, "message": str(e)}
    return {"ok": True, "message": "Got it. I'm studying the video now.", "project": pid}


def action(req):
    f = ACTIONS.get(str(req.get("action")))
    if not f:
        return {"ok": False, "message": "I don't know that button."}
    if move.moved() and req["action"] not in STILL_HERE:
        return {"ok": False, "message": f"Not here: {move.why()}."}
    try:
        return {"ok": True, "message": f(req) or "Done."}
    except (ValueError, KeyError, TypeError) as e:
        return {"ok": False, "message": str(e) or "That didn't work."}


def _p(req):
    p = db.project(int(req["project"]))
    if not p:
        raise ValueError("That project doesn't exist any more.")
    return p


def _v(req, *states):
    v = db.video(int(req["video"]))
    if not v or (states and v["state"] not in states):
        raise ValueError("That video has moved on already. Refresh the page.")
    return v


def _queue(kind, pid, message):
    if db.one("SELECT 1 FROM tasks WHERE kind=? AND project_id IS ? AND status IN ('queued','running')", kind, pid):
        return "I'm already on it."
    db.insert("tasks", project_id=pid, kind=kind)
    return message


def _link(req):
    """A TikTok link: only its public details can be read, so the video file itself still has to be added."""
    from builder import intake
    if not intake.is_tiktok(str(req.get("link") or "")):
        raise ValueError("That isn't a TikTok link.")
    d = intake.link_details(str(req["link"]))
    title = f" It's \"{d['title'][:80]}\"." if d.get("title") else ""
    return ("TikTok doesn't let apps download videos." + title + " In TikTok, tap Share, then Save video, and add the saved file here.")


def _concepts(req):
    p = _p(req)
    if not p["blueprint"]:
        raise ValueError("The video is still being studied.")
    return _queue("concepts", p["id"], "Thinking of three new channel ideas.")


def _choose(req):
    concept.choose(_p(req)["id"], int(req["index"]))
    return "Picked. Its name, pictures and description are ready, and I'm thinking up story ideas."


def _ideas(req):
    p = _p(req)
    db.run("DELETE FROM ideas WHERE project_id=? AND status='new'", p["id"])
    db.update("projects", p["id"], not_ideas_before=0)
    return "Thinking up new story ideas."


def _make(req):
    p = _p(req)
    if not p["concept"]:
        raise ValueError("Pick a channel idea first.")
    if not blender.installed():
        raise ValueError("Install Blender first (the button at the top).")
    if db.one(f"SELECT 1 FROM videos WHERE project_id=? AND state IN {worker.ACTIVE}", p["id"]):
        raise ValueError("One is being made already.")
    if req.get("idea"):
        if not db.one("SELECT 1 FROM ideas WHERE id=? AND project_id=? AND status='new'", int(req["idea"]), p["id"]):
            raise ValueError("That idea is used already.")
    worker.new_video(p["id"], not p["sample_ok"], req.get("idea"))
    return "Started. You can watch its progress here."


def _run(req):
    p = _p(req)
    if not p["sample_ok"]:
        raise ValueError("Say yes to a finished sample first.")
    db.update("projects", p["id"], running="on")
    n = options.all()["videos_per_day"]
    return f"On. I'll make up to {n} video{'s' if n != 1 else ''} a day by myself and tell you when each is ready to post."


def _stop(req):
    p = _p(req)
    db.update("projects", p["id"], running="stopped")
    n = db.run(f"UPDATE videos SET state='rejected', note='You stopped it' WHERE project_id=? AND state IN {worker.ACTIVE}", p["id"])
    return "Stopped." + (" The video being made was dropped." if n else "")


def _auto_off(req):
    """No new videos by itself; one that's being made is still finished (unlike _stop)."""
    p = _p(req)
    db.update("projects", p["id"], running="stopped")
    busy = db.one(f"SELECT 1 FROM videos WHERE project_id=? AND state IN {worker.ACTIVE}", p["id"])
    return "Off." + (" The one being made will still be finished." if busy else "")


def _approve(req):
    v = _v(req, "ready", "held")
    db.update("projects", v["project_id"], sample_ok=1)
    db.update("videos", v["id"], state="ready", approved=1)
    return "Great. You can now switch on automatic making."


def _posted(req):
    v = _v(req, "ready", "held", "posted")
    views = req.get("views")
    db.update("videos", v["id"], state="posted", **({"views": max(0, int(views))} if str(views or "").strip() else {}))
    return "Noted. I use the views to pick better ideas." if views else "Marked as posted."


def _cover(req):
    cover.pick(_v(req, "ready", "held", "posted")["id"], int(req["pick"]))
    return "That's the cover now."


def _reject(req):
    v = _v(req, "ready", "held", "failed", *worker.ACTIVE)
    db.update("videos", v["id"], state="rejected")
    return "Turned down."


def _retry(req):
    v = _v(req, "failed")
    state = "writing" if not v["script"] or not (v["meta"].get("judge") and not v["meta"].get("fix")) else "checking" if v["path"] else "making"
    if state == "writing":
        db.merge_meta(v["id"], rewrites=0, fix=[], best=None, judge=None, tries=None, **write.replan(v))
        db.update("videos", v["id"], script=None)
    db.update("videos", v["id"], state=state, attempts=0, not_before=0, error=None)
    return "Trying again."


def _rescript(req):
    v = _v(req, "ready", "held", "failed", "rejected", *worker.ACTIVE)
    if v["owner"]:
        raise ValueError("I'm in the middle of this one. Press stop first.")
    db.merge_meta(v["id"], rewrites=0, fix=[], best=None, judge=None, tries=None, look=None, preview=None, repaired=None, first_look=None, before=None, repairs=None, rounds=None, export=None, export_again=None, report=None, why=None, learn_calls=None, drawable=None, plain=None, as_it_is=None, **write.replan(v))
    db.update("videos", v["id"], state="writing", script=None, path=None, attempts=0, not_before=0, error=None, checks=[])
    return "Writing a new script for the same idea."


def _feedback(req):
    v = _v(req)
    learn.feedback(v["id"], req.get("words"))
    return "Saved. I'll keep it in mind for every new script."


def _folder(req):
    f = video_dir(_v(req)["id"]) / "ready"
    if not f.is_dir():
        raise ValueError("Its folder isn't there yet.")
    if os.name == "nt":
        os.startfile(str(f))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(f)])
    return "Opened the folder."


def _mark(req):
    good = req.get("good")
    return marks.mark(_v(req, "ready", "held", "posted")["id"], int(req["shot"]), None if good is None else bool(good)) or "Mark taken back."


def _pause(on):
    def f(_):
        db.put("paused", on)
        return "Paused after the current step." if on else "Carrying on."
    return f


def _options(req):
    o = options.save(req.get("options") or {})
    return f"Saved: up to {o['videos_per_day']} a day, {o['min_seconds']} to {o['max_seconds']} seconds long."


ACTIONS = {"link": _link, "concepts": _concepts, "choose": _choose, "ideas": _ideas, "make": _make, "run": _run, "stop": _stop, "auto_off": _auto_off,
           "approve": _approve, "posted": _posted, "reject": _reject, "cover": _cover, "retry": _retry, "rescript": _rescript, "feedback": _feedback, "folder": _folder,
           "drawing_on": _drawing(True), "drawing_off": _drawing(False), "pause": _pause(True), "resume": _pause(False), "options": _options, "mark": _mark,
           "install": lambda _: _queue("install", None, "Downloading Blender. It's about 430 MB, so this takes a few minutes.")}


STILL_HERE = ("folder", "cover")          # what still works on a computer the cartoons moved away from: getting at the finished ones


def news():
    """(what Jarvis should say, ids) for things not told yet."""
    rows = db.q("SELECT id, msg FROM log WHERE told=0 ORDER BY id LIMIT 3")
    return (" ".join(r["msg"] for r in rows), [r["id"] for r in rows]) if rows else (None, [])


def mark_told(ids):
    for i in ids:
        db.run("UPDATE log SET told=1 WHERE id=?", i)


def body(token):
    return json.dumps(dict(state(), token=token), default=str).encode()
