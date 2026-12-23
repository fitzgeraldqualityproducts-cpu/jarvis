"""The live YouTube business dashboard (studio.html at /studio on Jarvis's display server).

It opens on the Shorts that need Connor's yes or no (studio/approvals.py), with the whole video at full size. The other
tabs show what is being made, what is posted, every finished video, and how the channel and the computer are doing.
Everything is read straight from studio.db; only the buttons (act) change anything. The page asks for state() every few
seconds, and for library() and short() when one is opened.

When Jarvis isn't running, `python -m studio dashboard` serves the same page by itself."""
import json
import re
import time
from datetime import datetime
import urllib.parse
from pathlib import Path

from studio import approvals, config, db, guard

PAGE = Path(__file__).resolve().parent.parent / "studio.html"
VENDOR = PAGE.with_name("vendor") / "studio"     # the page's font, kept locally (no internet needed)
VENDOR_TYPES = {".woff2": "font/woff2"}

# (key, label, icon, the job states that sit at this station)
STATIONS = [
    ("idea", "Idea", "💡", ("researching",)),
    ("script", "Script", "✍️", ("scripting",)),
    ("factcheck", "Fact-check", "🔎", ("fact_checking",)),
    ("voice", "Voice", "🎙️", ("generating_audio",)),
    ("video", "Video", "🎬", ("rendering",)),
    ("qa", "Quality check", "✅", ("validating",)),
    ("ready", "Ready", "📦", ("ready",)),
    ("upload", "Uploading", "⬆️", ("uploading", "processing", "scheduled")),
    ("live", "Live", "📺", ("published",)),
]
STATION_OF = {s: i for i, (_, _, _, states) in enumerate(STATIONS) for s in states}

# What the card says while a Short is at each state
DOING = {
    "researching": "Researching the idea", "scripting": "Writing the script", "fact_checking": "Checking every fact",
    "generating_audio": "Recording the narration", "rendering": "Drawing and rendering the video",
    "validating": "Running the quality checks", "ready": "Finished, waiting to go out",
    "uploading": "Uploading to YouTube", "processing": "YouTube is processing it",
    "scheduled": "Uploaded, goes public soon", "published": "Live on YouTube",
    "failed": "Stopped here", "rejected": "Turned down by the safety checks",
}
RECENT_FAIL = 24 * 3600          # failed / rejected Shorts stay on the line this long


def _j(s, default):
    try:
        return json.loads(s) if s else default
    except (TypeError, ValueError):
        return default


def _views(youtube_id):
    from studio import analytics
    a = (analytics.latest(youtube_id, "analytics") or {}).get("metrics") or {}
    d = (analytics.latest(youtube_id, "data_api") or {}).get("metrics") or {}
    v = a.get("views", d.get("viewCount"))
    return int(v) if v is not None else None


def _thumb(vid):
    folder = _folder(vid)
    for name in ("cover.jpg", "thumbnail.jpg", "thumbnail.png", "scene_01.png"):
        if (folder / name).is_file():
            return folder / name
    return None


def _folder(vid):
    from studio import video_folder
    return video_folder(int(vid), make=False)


def thumb_file(vid):
    """The picture for a Short's card (its thumbnail or first scene), or None."""
    return _thumb(vid)


def video_file(vid):
    """The finished video of a Short, or None."""
    v = db.video(vid)
    f = Path(v["path"]) if v and v["path"] else None
    return f if f and f.suffix == ".mp4" and f.is_file() else None


GATES = {"words on screen read back": "words on the screen came out wrong", "final-cut review": "the last look at the video "
         "found too much wrong", "clean opening": "the opening looked too empty", "sources": "its sources weren't good enough",
         "export complete": "the finished file had a fault", "length": "it came out too long or too short"}


def plain_error(text):
    """Why a Short stopped, without the code words: "Permanent: failed QA: length (15.0 s)" -> "Quality check: it came
    out too long or too short"."""
    t = re.sub(r"^(?:\w+: )*?(?=failed QA|the |[a-z])", "", guard.redact(str(text or "")).strip())
    if t.startswith("failed QA: "):
        body = t[len("failed QA: "):]
        found = [say for name, say in GATES.items() if re.search(rf"(?:^|; ){re.escape(name)} \(", body)]
        return "Quality check: " + ("; ".join(found) if found else re.split(r" \(|; ", body, maxsplit=1)[0]) + "."
    if t.startswith("the script still failed the fact-check") or t.startswith("the same problem came back"):
        return "The script didn't pass its checks, even after rewrites."
    return (t[:1].upper() + t[1:])[:200]


def _card(v, now, publish_jobs, last_error):
    state = v["state"]
    from studio import script
    failed = state in ("failed", "rejected")
    where = v["stage_done"] if failed else state
    if failed:
        err = last_error.get(v["id"])
        if err and err["stage"] in STATION_OF:
            where = err["stage"]
        elif v["stage_done"] in STATION_OF:            # failed in the stage after the last finished one
            from studio.db import STATES
            i = STATES.index(v["stage_done"]) if v["stage_done"] in STATES else 0
            where = STATES[min(i + 1, 9)]
        else:
            where = "researching"
    meta = _j(v["meta"], {})
    pj = publish_jobs.get(v["id"]) or {}
    waiting = None
    if not failed and (v["not_before"] or 0) > now:
        waiting = {"until": v["not_before"], "why": meta.get("waiting") or (v["error"] or "")[:160]}
    title = v["title"] or ""
    if not title and v["topic_id"]:
        t = db.one("SELECT title FROM topics WHERE id=?", v["topic_id"])
        title = t["title"] if t else ""
    return {
        "id": v["id"], "title": title or f"Short #{v['id']}", "state": state,
        "station": STATION_OF.get(where, 0), "doing": DOING.get(state, state.replace("_", " ")),
        "since": v.get("state_since") or v["created"] or v["updated"], "created": v["created"],
        "working": bool(v["owner"]) and now - (v["heartbeat"] or 0) < 300,
        "attempts": v["attempts"] or 0, "waiting": waiting,
        "error": guard.redact(v["error"] or "")[:220] if failed or v["error"] else "",
        "failed": failed, "test": approvals.is_test(v), "plain": plain_error(v["error"]) if failed else "",
        "held": bool(state == "ready" and script.held_for_review(v["id"])), "duration": v["duration"],
        "thumb": bool(_thumb(v["id"])), "publish_at": pj.get("publish_at"), "privacy": pj.get("privacy"),
        "youtube_id": pj.get("youtube_id"), "pack": isinstance(meta.get("pack"), dict),
    }


def _activity(now, limit=14):
    """What the studio did lately, newest first, in plain words."""
    out = []
    day = now - 3 * 86400
    for r in db.q("SELECT t, what, detail, result, video_id FROM recovery_events WHERE t>? ORDER BY t DESC LIMIT 20", day):
        out.append({"t": r["t"], "kind": "info", "text": " ".join(x for x in (r["what"], r["detail"]) if x).strip()})
    for r in db.q("SELECT t, stage, detail, recovery, video_id FROM errors WHERE t>? ORDER BY t DESC LIMIT 20", day):
        stage = (r["stage"] or "").replace("_", " ")
        out.append({"t": r["t"], "kind": "bad", "text": f"Problem at {stage}: {plain_error(r['detail'])[:160]}"
                    + (f" ({r['recovery']})" if r["recovery"] else "")})
    for r in db.q("SELECT t, area, decision FROM decisions WHERE t>? ORDER BY t DESC LIMIT 20", day):
        out.append({"t": r["t"], "kind": "info", "text": f"{(r['area'] or '').capitalize()}: {r['decision']}"})
    for r in db.q("SELECT t, level, msg FROM notices WHERE t>? ORDER BY t DESC LIMIT 20", day):
        out.append({"t": r["t"], "kind": "warn" if r["level"] in ("warn", "error") else "info", "text": re.sub(r"(?<=: )(?:Permanent|ScriptRejected): .*", lambda m: plain_error(m.group(0)), str(r["msg"]), flags=re.S)})
    privacy = {r["video_id"]: r["privacy"] for r in db.q("SELECT video_id, privacy FROM published")}
    for r in db.q("SELECT id, title, state, error, updated FROM videos WHERE updated>? ORDER BY updated DESC LIMIT 20", day):
        st = "test" if approvals.is_test(r) else r["state"]
        went = "went live" if privacy.get(r["id"]) == "public" else f"was uploaded ({privacy.get(r['id']) or 'not public yet'})"
        word = {"ready": "finished and passed every check", "published": went, "failed": "failed",
                "test": "is kept as a test, not posted", "rejected": "was turned down by the safety checks", "scheduled": "was uploaded and scheduled"}.get(st)
        if word:
            out.append({"t": r["updated"], "kind": "good" if st in ("ready", "published", "scheduled") else "info" if st == "test" else "bad",
                        "text": f"\"{r['title'] or 'Short #' + str(r['id'])}\" {word}"})
        else:
            out.append({"t": r["updated"], "kind": "info",
                        "text": f"\"{r['title'] or 'Short #' + str(r['id'])}\": {DOING.get(st, st).lower()}"})
    seen, uniq = set(), []
    for e in sorted(out, key=lambda e: -(e["t"] or 0)):
        k = (int(e["t"] or 0) // 60, e["text"])
        if k not in seen:
            seen.add(k)
            uniq.append(e)
    return uniq[:limit]


def _stats():
    from studio import analytics, eligibility
    ch = guard.locked_channel()
    out = {"subscribers": None, "views": None, "videos": None, "fetched": None,
           "ypp": None}
    if ch:
        m = analytics.latest(ch["youtube_channel_id"], "channel")
        if m:
            met = m["metrics"]
            out.update(subscribers=met.get("subscriberCount"), views=met.get("viewCount"),
                       videos=met.get("videoCount"), fetched=m["fetched"])
    rep = eligibility.latest()
    if rep:
        tier = (rep.get("tiers") or {}).get("full") or next(iter((rep.get("tiers") or {}).values()), None)
        if tier:
            rules = tier["rules"]
            shares = [r["share"] for r in rules.values() if r["share"] is not None]
            share = tier.get("share", min(shares) if shares else None)     # with routes: the best route counts
            out["ypp"] = {"share": share, "met": tier["met"], "checked": rep["checked"],
                          "rules": {k: {"have": r["have"], "need": r["need"], "met": r["met"]} for k, r in rules.items()},
                          "estimate": any("ESTIMATE" in b for b in (rep.get("basis") or {}).values())}
    return out


def state(now=None):
    """Everything the dashboard shows, from the studio's own records."""
    from studio import autopilot, jobs, publish
    now = now or time.time()
    g = config.general()
    on = config.enabled()
    ch = guard.locked_channel()
    ap = autopilot.status(now)
    paused = jobs.paused()
    if not on:
        run = {"level": "off", "text": "Switched off"}
    elif ap["halted"]:
        run = {"level": "bad", "text": "Stopped: " + str(ap["halted"].get("reason") or "too many failures")}
    elif paused:
        run = {"level": "warn", "text": "Paused"}
    elif not ap["on"]:
        run = {"level": "warn", "text": "Autopilot off (makes Shorts only when asked)"}
    else:
        run = {"level": "good", "text": "Running on its own"}

    pjs = {r["video_id"]: dict(r) for r in db.q("SELECT video_id, publish_at, privacy, youtube_id, status FROM publish_jobs")}
    last_err = {}
    for r in db.q("SELECT video_id, stage FROM errors ORDER BY id"):
        last_err[r["video_id"]] = dict(r)
    rows = db.q("SELECT * FROM videos WHERE state NOT IN ('published','failed','rejected') "
                "OR (state IN ('failed','rejected') AND COALESCE(finished, updated, 0)>?) ORDER BY id", now - RECENT_FAIL)
    cards = [_card(dict(v), now, pjs, last_err) for v in rows]

    pub = []
    for r in db.q("SELECT p.video_id, p.youtube_id, p.title, p.privacy, p.published_at, v.updated FROM published p "
                  "LEFT JOIN videos v ON v.id=p.video_id ORDER BY p.id DESC LIMIT 8"):
        pub.append({"id": r["video_id"], "youtube_id": r["youtube_id"], "title": r["title"], "privacy": r["privacy"],
                    "published_at": r["published_at"], "views": _views(r["youtube_id"]),
                    "thumb": bool(r["video_id"] and _thumb(r["video_id"]))})
    # "Live" means public on YouTube; an upload that's still private is counted (and shown) as private
    live_count = db.one("SELECT COUNT(*) n FROM videos v JOIN published p ON p.video_id=v.id "
                        "WHERE v.state='published' AND p.privacy='public'")["n"]
    private_count = db.one("SELECT COUNT(*) n FROM videos v LEFT JOIN published p ON p.video_id=v.id "
                           "WHERE v.state='published' AND COALESCE(p.privacy, '')<>'public'")["n"]

    mode = publish.mode()
    sched = [float(r["publish_at"]) for r in db.q("SELECT publish_at FROM publish_jobs WHERE publish_at IS NOT NULL")
             if r["publish_at"] and float(r["publish_at"]) > now]
    if sched:
        nxt = {"t": min(sched), "text": None}
    elif mode == "manual":
        nxt = {"t": None, "text": "You upload them (manual mode)"}
    else:
        try:
            nxt = {"t": publish.next_slot(now), "text": None}
        except Exception:
            nxt = {"t": None, "text": "Not scheduled yet"}

    try:
        from studio import taste
        voted = taste.votes()
        kept = {"up": sum(1 for x in voted.values() if x["v"] == 1),
                "down": sum(1 for x in voted.values() if x["v"] == -1)}
    except Exception:
        voted, kept = {}, {"up": 0, "down": 0}
    for c in cards:
        c["vote"] = (voted.get(str(c["id"])) or {}).get("v", 0)
    counts = {k: 0 for k, _, _, _ in STATIONS}
    for c in cards:
        counts[STATIONS[c["station"]][0]] += 1
    counts["live"] = live_count
    ideas = db.one("SELECT COUNT(*) n FROM topics WHERE status='idea'")["n"]

    return {
        "now": now, "page": PAGE.stat().st_mtime if PAGE.exists() else 0,
        "channel": {"title": (ch or {}).get("title") or "Your channel", "handle": _handle(),
                    "connected": bool(ch)},
        "run": run, "mode": mode, "autopilot": ap, "stop_after": g["stop_after_failures"],
        "stations": [{"key": k, "label": lab, "icon": ic, "count": counts[k]} for k, lab, ic, _ in STATIONS],
        "cards": cards, "ideas": ideas, "published": pub, "live_count": live_count, "private_count": private_count,
        "next_upload": nxt, "stats": _stats(), "activity": _activity(now),
        "cost_usd": sum(t["cost_usd"] or 0 for t in db.q("SELECT cost_usd FROM tools")),
        "hardware": _hardware(), "backup": _backup(), "timings": _timings(), "claude": _claude_use(), "history": _history(now),
        "test": _test(now), "votes": kept, "lesson": _lesson(), "review": approvals.waiting(now),
        "free_slot": _free_slot(now) if mode == "public" else None,
    }


def _free_slot(now):
    """The next free posting time, for the words under the Approve button. Never raises."""
    from studio import publish
    try:
        return publish.next_slot(now)
    except Exception:
        return None


def library():
    """{"posted", "tests", "down", "failed"}: every Short with something to watch, newest first."""
    from studio import taste
    votes = taste.votes()
    out = {"posted": [], "tests": [], "down": [], "failed": []}

    def tile(v, **more):
        fr = _j(v["meta"], {}).get("final_review") or {}
        return {"id": v["id"], "title": v["title"] or f"Short {v['id']}", "score": fr.get("score"), "seconds": v["duration"],
                "when": v["finished"] or v["updated"], "cut": approvals.cut(v), "thumb": bool(_thumb(v["id"])),
                "vote": (votes.get(str(v["id"])) or {}).get("v", 0), **more}

    videos = {v["id"]: v for v in db.q("SELECT * FROM videos WHERE state IN ('published','failed','rejected')")}
    for p in db.q("SELECT * FROM published ORDER BY published_at DESC, id DESC"):
        v = videos.pop(p["video_id"], None)
        if v:
            out["posted"].append(tile(v, title=p["title"] or v["title"], youtube_id=p["youtube_id"], privacy=p["privacy"],
                                      posted=p["published_at"], views=_views(p["youtube_id"])))
    for v in sorted(videos.values(), key=lambda v: -(v["finished"] or v["updated"] or 0)):
        no = approvals.turned_down(v)
        if not v["path"] or not approvals.cut(v):
            continue
        if no:
            out["down"].append(tile(v, note=no.get("note") or ""))
        elif approvals.is_test(v):
            out["tests"].append(tile(v))
        else:
            out["failed"].append(tile(v, note=plain_error(v["error"])))
    return out


def short(vid):
    """Everything about one Short for its opened view, or None: what the last check saw, its script, its YouTube text."""
    from studio import script, taste
    v = db.video(vid)
    if not v:
        return None
    meta = _j(v["meta"], {})
    row = script.latest(vid, "passed")
    up = meta.get("upload") or {}
    p = db.one("SELECT youtube_id, privacy, published_at FROM published WHERE video_id=?", vid)
    held = v["state"] == "ready" and bool(script.held_for_review(vid))
    can = held or (approvals.is_test(v) and bool(approvals.cut(v)))
    return dict(approvals.item(dict(v), "held" if held else None), state=v["state"], can_approve=can,
                reason=plain_error(v["error"]) if v["error"] and v["state"] == "failed" else "",
                can_pull=v["state"] == "ready" and not held, test=approvals.is_test(v), down=bool(approvals.turned_down(v)),
                script=script.spoken_lines(row) if row else [], description=up.get("description") or "",
                improve=(meta.get("final_review") or {}).get("improve") or {}, vote=taste.of(vid),
                pack=isinstance(meta.get("pack"), dict), youtube_id=p["youtube_id"] if p else None,
                privacy=p["privacy"] if p else None, views=_views(p["youtube_id"]) if p else None)


def _lesson():
    """What Jarvis taught himself overnight and is waiting to ask Connor about (nightschool.py), or None."""
    try:
        import nightschool
        return nightschool.summary()
    except Exception:
        return None


def _history(now, days=14):
    """One reading a day for the charts: subscribers and total views (last channel reading of each day)
    and how many Shorts were public by then. Days with no reading are left out. Never raises."""
    try:
        ch = guard.locked_channel()
        out = []
        if ch:
            by_day = {}
            for r in db.q("SELECT fetched, metrics FROM analytics WHERE youtube_id=? AND source='channel' AND fetched>? "
                          "ORDER BY fetched, id", ch["youtube_channel_id"], now - (days + 1) * 86400):
                m = _j(r["metrics"], {})
                by_day[time.strftime("%Y-%m-%d", time.localtime(float(r["fetched"])))] = m
            out = [{"day": d, "subs": m.get("subscriberCount"), "views": m.get("viewCount")}
                   for d, m in sorted(by_day.items())][-(days + 1):]
        public = []
        for r in db.q("SELECT published_at FROM published WHERE privacy='public' AND published_at IS NOT NULL"):
            try:
                t = datetime.fromisoformat(str(r["published_at"]).replace("Z", "+00:00")).timestamp()
                public.append(time.strftime("%Y-%m-%d", time.localtime(t)))
            except ValueError:
                pass
        for h in out:
            h["live"] = sum(1 for d in public if d <= h["day"])
        return out
    except Exception:
        return []


def _test(now):
    """The Shorts test (studio/experiments.py): running, or the last result. None when there is none. Never raises."""
    try:
        from studio import experiments
        return experiments.summary(now)
    except Exception:
        return None


def _claude_use():
    """Last 7 days: real Shorts kept vs thrown away and Claude calls per kept Short (None before any use)."""
    try:
        from studio import claude
        pr = claude.pass_rate(7)
        return pr if (pr["calls"] or pr["started"]) else None
    except Exception:
        return None


def _timings():
    """The average minutes per step over the last 10 Shorts, slowest first (None before the first one)."""
    try:
        from studio import timings
        s = timings.summary()
        if not s["shorts"]:
            return None
        return {"shorts": s["shorts"], "total": s["total"], "stages": s["stages"][:7], "parts": s["parts"][:5]}
    except Exception:
        return None


def _hardware():
    try:
        from studio import health
        m, load = health.memory_pressure(), health.cpu_load()     # light readings only (no folder walk)
        return {"gpu": health.gpu(), "load": None if load is None else round(load, 2),
                "memory": None if m is None else round(m, 2), "drives": health._drives()}
    except Exception:
        return {}


def _backup():
    try:
        from studio import backup
        last = backup.status()["last"]
        return {"hours_ago": last["hours_ago"] if last else None}
    except Exception:
        return None


def _handle():
    r = db.one("SELECT handle FROM channel WHERE id=1")
    return (r["handle"] if r else "") or ""


# ---------- HTTP (shared by display.py and the stand-alone server) ----------

def pack_page(vid):
    """The Short's output pack (studio/pack.py) as a plain, readable page, or None when it has none yet."""
    import html
    v = db.video(vid)
    p = _j(v["meta"], {}).get("pack") if v else None
    if not isinstance(p, dict):
        return None
    from studio import pack
    md = pack.markdown(p)
    rows = []
    for ln in md.splitlines():
        e = html.escape(ln)
        if ln.startswith("# "):
            rows.append(f"<h1>{e[2:]}</h1>")
        elif ln.startswith("## "):
            rows.append(f"<h2>{e[3:]}</h2>")
        elif ln.startswith("|") and not ln.startswith("|---"):
            cells = [c.strip() for c in e.strip("|").split("|")]
            tag = "th" if ln.startswith("| # ") else "td"
            rows.append("<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>")
        elif ln.startswith("|---"):
            continue
        elif ln.strip():
            rows.append(f"<p>{e}</p>")
    body = "\n".join(rows)
    body = re.sub(r"(<tr>.*?</tr>\n?)+", lambda m: f"<table>{m.group(0)}</table>", body, flags=re.S)
    page = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>Short {vid} pack</title><style>body{{font:15px/1.5 system-ui,sans-serif;max-width:980px;"
            "margin:24px auto;padding:0 16px;background:#0b1020;color:#e8ecf8}h2{color:#ffb020;margin-top:28px}"
            "table{border-collapse:collapse;width:100%;font-size:13px}td,th{border:1px solid #2a3350;padding:4px 6px;"
            "vertical-align:top;text-align:left}th{background:#141b33}</style>" + body)
    return page.encode()


def media(path):
    """The video file for /studio/video/<id>.mp4, or None. The server streams it, so the player can jump around in it."""
    m = re.fullmatch(r"/studio/video/(\d+)\.mp4", urllib.parse.urlparse(path).path)
    return video_file(int(m.group(1))) if m else None


def act(body):
    """A button on the page (the server has checked its token). Never raises."""
    try:
        return approvals.action(json.loads(body or b"{}"))
    except Exception as e:
        return {"ok": False, "message": guard.redact(f"That didn't work: {e}")[:300]}


def handle(path, token=""):
    """(status, body bytes, content type) for a /studio path, or None if it isn't one. token: what the page's buttons
    must send back."""
    path = urllib.parse.urlparse(path).path
    if not path.startswith("/studio"):
        return None
    if path in ("/studio", "/studio/"):
        return 200, PAGE.read_bytes(), "text/html; charset=utf-8"
    try:
        if path == "/studio/state":
            return 200, json.dumps(dict(state(), token=token), default=str).encode(), "application/json"
        if path == "/studio/library":
            return 200, json.dumps(library(), default=str).encode(), "application/json"
        m = re.fullmatch(r"/studio/short/(\d+)", path)
        if m:
            s = short(int(m.group(1)))
            return (200, json.dumps(s, default=str).encode(), "application/json") if s else (404, b"not found", "text/plain")
        if path.startswith("/studio/v/"):
            name = urllib.parse.unquote(path[len("/studio/v/"):])
            f = VENDOR / name
            ctype = VENDOR_TYPES.get(Path(name).suffix)
            if ctype and "/" not in name and "\\" not in name and not name.startswith(".") and f.is_file():
                return 200, f.read_bytes(), ctype
            return 404, b"not found", "text/plain"
        if path.startswith("/studio/pack/") and path[13:].isdigit():
            body = pack_page(int(path[13:]))
            return (200, body, "text/html; charset=utf-8") if body else (404, b"no pack yet", "text/plain")
        if path.startswith("/studio/thumb/") and path.endswith(".img") and path[14:-4].isdigit():
            f = thumb_file(int(path[14:-4]))
            if f:
                ctype = "image/jpeg" if f.suffix == ".jpg" else "image/png"
                return 200, f.read_bytes(), ctype
    except Exception as e:
        return 500, json.dumps({"error": f"{type(e).__name__}: {e}"}).encode(), "application/json"
    return 404, b"not found", "text/plain"


def serve(port=8766, open_browser=True):
    """Serves the dashboard by itself (when Jarvis isn't running)."""
    import subprocess
    import sys
    import webbrowser
    import display                       # Jarvis's own page server: same pages, same buttons, same checks

    class H(display._Handler):
        def do_GET(self):
            if not self.path.startswith("/studio"):
                self.path = "/studio"
            self._studio_get()

        def do_POST(self):
            if self.path.startswith("/studio/"):
                return super().do_POST()
            self._send(404, b"not found", "text/plain")

    srv = display._QuietServer(("127.0.0.1", port), H)
    url = f"http://localhost:{port}/studio"
    print(f"YouTube dashboard: {url}  (Ctrl+C or close this window to stop)")
    if open_browser:
        if sys.platform == "darwin":
            subprocess.run(["open", url])
        else:
            webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
