"""The Shorts that need Connor's yes or no, and what the dashboard's buttons do about them (Connor, 2026-12-22: "it is
difficult to see which shorts need my approval").

Two kinds wait for an answer:
  held   a finished Short the studio stopped (script.held_for_review): a script a point short, or a broken picture
  test   a finished test Short that came out well (7/10 or better, nothing major): it never goes out unless Connor asks

Approving uses the same doors as the voice command and the PC's command line: script.approve for a held Short,
pipeline.promote (every quality check again) for a test. Nothing here uploads; publish mode, posting times and the channel
guard stay as they are. An answer belongs to the exact cut Connor watched: a Short made again since then asks again."""
import json
import re
import threading
import time
from pathlib import Path

from studio import db, guard

KEY = "review_choices"          # kv: {video id: {"v": "no"|"stuck", "t", "cut", "note"}}
GOOD = 7                        # a test the final review scored this high, with nothing major, is worth asking about
ASK_DAYS = 14                   # an older test isn't asked about any more (it stays under Library)
_lock = threading.Lock()
_checking = {}                  # {video id: since}: tests going through the checks right now


def _j(s):
    try:
        d = json.loads(s or "{}")
    except (TypeError, ValueError):
        d = {}
    return d if isinstance(d, dict) else {}


def _test_hold():
    from studio.__main__ import TEST_HOLD
    return TEST_HOLD


def is_test(v):
    return v["state"] == "rejected" and v["error"] == _test_hold()


def cut(v):
    """A mark for the file as it is now, or "" when there is no video to watch."""
    try:
        s = Path(v["path"]).stat() if v["path"] else None
    except OSError:
        s = None
    return f"{s.st_size}-{int(s.st_mtime)}" if s else ""


def choices():
    d = db.get(KEY)
    return d if isinstance(d, dict) else {}


def _choose(vid, what):
    with _lock:
        d = {k: x for k, x in choices().items() if k != str(int(vid))}
        if what:
            d[str(int(vid))] = dict(what, t=time.time())
        db.put(KEY, d)


def turned_down(v):
    """Connor's no, or None. A no is for the cut they watched; one whose file has gone since stays a no."""
    c = choices().get(str(v["id"]))
    return c if c and c.get("v") == "no" and cut(v) in ("", c.get("cut")) else None


def _review(meta):
    fr = meta.get("final_review")
    return fr if isinstance(fr, dict) else {}


def _problems(fr):
    return [p for p in fr.get("problems") or [] if isinstance(p, dict) and str(p.get("issue") or "").strip()]


def good(meta):
    fr = _review(meta)
    return isinstance(fr.get("score"), (int, float)) and fr["score"] >= GOOD and not any(
        p.get("severity") == "major" for p in _problems(fr))


def _tests(now):
    """The best finished test of each idea that is good enough to post, unless that idea already has a real Short."""
    best = {}
    for v in db.q("SELECT * FROM videos WHERE state='rejected' AND error=? AND stage_done='validating' AND "
                  "COALESCE(finished, updated, 0)>? ORDER BY id", _test_hold(), now - ASK_DAYS * 86400):
        meta = _j(v["meta"])
        if not good(meta) or not cut(v) or turned_down(v):
            continue
        key = v["topic_id"] or f"v{v['id']}"
        rank = (_review(meta)["score"], v["id"])
        if key not in best or rank > best[key][0]:
            best[key] = (rank, dict(v))
    taken = {r["topic_id"] for r in db.q("SELECT DISTINCT topic_id FROM videos WHERE topic_id IS NOT NULL AND "
                                         "state NOT IN ('failed','rejected')")}
    return [v for _rank, v in best.values() if v["topic_id"] not in taken]


def waiting(now=None):
    """[{id, title, kind, why, notes ...}]: every Short that needs Connor's answer, newest first. Changes nothing."""
    from studio import script
    now = now or time.time()
    out = [item(dict(v), "held") for v in db.q("SELECT * FROM videos WHERE state='ready'") if script.held_for_review(v["id"])]
    tests = {v["id"]: v for v in _tests(now)}
    for vid in [*_checking, *(int(k) for k, c in choices().items() if c.get("v") == "stuck")]:
        v = db.video(vid)                       # any test Connor said yes to, until it is in line: they see how it went
        if v and is_test(v) and (vid in _checking or choices().get(str(vid), {}).get("cut") == cut(v)):
            tests[vid] = dict(v)
    out += [item(v, "test") for v in tests.values()]
    return sorted(out, key=lambda x: -(x["finished"] or 0))


def item(v, kind=None):
    """One Short as the review page shows it: why it waits, its score, and each thing the last check saw, with its time."""
    from studio import script
    meta = _j(v["meta"])
    fr = _review(meta)
    c = choices().get(str(v["id"])) or {}
    mark = cut(v)
    since = _checking.get(v["id"])
    why = _why(v) if kind == "held" else []
    if kind == "held" and script._broken_picture(v):
        lead = "Held because a picture looks broken."
    elif kind == "held":
        lead = "Held because the script came out just under the bar."
    elif kind == "test":
        lead = "A test that came out well. It only goes out if you say so."
    else:
        lead = ""
    return {"id": v["id"], "title": v["title"] or f"Short {v['id']}", "kind": kind, "lead": lead, "why": why,
            "score": fr.get("score"), "notes": notes(v, meta), "seconds": v["duration"], "cut": mark,
            "finished": v["finished"] or v["state_since"] or v["updated"], "checking": since,
            "stuck": c.get("note") if c.get("v") == "stuck" and c.get("cut") == mark and not since else None}


def _why(v):
    """A held script's shortfalls in plain words (a broken picture is among the notes already)."""
    from studio import script
    row = script.latest(v["id"], "passed")
    hold = _j(row["checks"]).get("originality_hold") if row else None
    return [plain(p) for p in (hold or {}).get("items") or []][:4]


PARTS = {"cta": "the ending", "hook": "the opening line", "pacing": "the pacing"}


def plain(problem):
    """"critic: cta 5/10 (every score must be 6+)" -> "The ending scored 5/10"."""
    p = re.sub(r"^(?:editor|critic|narrative|core rules|story): ", "", str(problem)).strip()
    scores = re.findall(r"\b(cta|hook|pacing) (\d+(?:\.\d+)?/10)", p)
    if scores:
        p = " and ".join(f"{PARTS[k]} scored {n}" for k, n in scores)
    else:
        m = re.match(r"originality (\d+(?:\.\d+)?/10)", p)
        p = f"originality scored {m.group(1)}" if m else re.split(r" \(fix: |: |; ", p, maxsplit=1)[0][:160]
    return p[:1].upper() + p[1:]


def notes(v, meta=None):
    """[{text, major, at}]: what the last check of the finished video saw, the serious ones first; at = seconds in."""
    from studio import finalreview
    meta = _j(v["meta"]) if meta is None else meta
    fr = _review(meta)
    try:
        when = [t for t, _line in finalreview.moments(meta.get("render") or {}, float(v["duration"] or 0))]
    except (TypeError, ValueError):
        when = []
    if len(when) != fr.get("frames"):                    # the file has other times than the review looked at
        when = []
    out = []
    for p in _problems(fr):
        n = p.get("frame")
        text = str(p["issue"]).strip()
        out.append({"text": text[:1].upper() + text[1:], "major": p.get("severity") == "major",
                    "at": when[n - 1] if isinstance(n, int) and 0 < n <= len(when) else None})
    return sorted(out, key=lambda x: not x["major"])


# ---------- the buttons ----------

def approve(vid, seen=None):
    """Connor's yes, from the dashboard. A held Short goes out like any other finished one; a test goes through every
    quality check first, in the background. Returns (ok, message)."""
    from studio import script
    v = db.video(vid)
    if not v:
        return False, "That Short isn't there any more."
    if not cut(v):
        return False, "Its video file is gone, so it can't be posted."
    if seen is not None and seen != cut(v):
        return False, "This Short was made again since you opened it. Watch the new one first."
    if v["state"] == "ready":
        if not script.approve(vid):
            return False, "This one doesn't need your OK any more."
        _choose(vid, None)
        _log(vid, "approved", v["title"])
        return True, "Approved. It goes out at a free posting time."
    if not is_test(v):
        return False, "This Short has moved on, so there's nothing to approve."
    with _lock:
        if vid in _checking:
            return True, "It's already being checked."
        _checking[vid] = time.time()
    _choose(vid, None)
    try:
        threading.Thread(target=_promote, args=(vid,), daemon=True, name=f"studio-approve-{vid}").start()
    except RuntimeError:
        _checking.pop(vid, None)
        raise
    return True, "Approved. It gets one last check, then it's lined up to post."


def _promote(vid):
    """The checks for a test Connor said yes to (pipeline.promote). A no from them is kept for the page to show."""
    from studio import pipeline, script
    seen = cut(db.video(vid))
    try:
        state, msg = pipeline.promote(vid)
        if state == "ready":
            script.approve(vid)                          # they have watched it: it isn't held for their OK a second time
            _choose(vid, None)
            _log(vid, "approved", (db.video(vid) or {})["title"])
        else:
            _choose(vid, {"v": "stuck", "cut": seen, "note": guard.redact(_stuck(msg))[:400]})
    except Exception as e:
        _choose(vid, {"v": "stuck", "cut": seen, "note": guard.redact(f"The last check couldn't finish: {e}")[:400]})
    finally:
        _checking.pop(vid, None)


def _stuck(msg):
    msg = re.sub(r"^Video \d+ stays held, it doesn't pass the checks for a real Short: ", "It didn't pass the last check: ", str(msg))
    return re.sub(r"\bVideo (\d+)", r"Short \1", msg).replace("; nothing done", "")


def turn_down(vid, note="", seen=None):
    """Connor's no: it never goes out, and its idea is free for a new Short. The video is kept, so they can change their mind."""
    from studio import lessons, pipeline, script, topics
    v = db.video(vid)
    if not v:
        return False, "That Short isn't there any more."
    if vid in _checking:
        return False, "It's being checked right now. Try again in a minute."
    if seen is not None and seen != cut(v):
        return False, "This Short was made again since you opened it. Watch the new one first."
    if v["state"] == "ready" and script.held_for_review(vid):
        ok, _msg = pipeline.hold(vid)
        if not ok:
            return False, "It has just moved on, so nothing was changed."
    elif not is_test(v):
        return False, "This Short has moved on, so there's nothing to turn down."
    note = " ".join(str(note or "").split())[:300]
    _choose(vid, {"v": "no", "cut": cut(v), "note": note})
    if vid in pipeline.keeping_idea():
        pipeline.let_go(vid)
    if note:
        lessons.record("video", [f"Connor turned it down: {note}"], topics.topic(v["topic_id"]) if v["topic_id"] else None, vid)
    _log(vid, "turned down", v["title"])
    return True, "Turned down. It won't be posted. You can still find it in the Library."


def pull(vid):
    """Takes a finished Short out of the posting line before it uploads (pipeline.hold); its idea stays its own."""
    from studio import pipeline
    ok, _msg = pipeline.hold(vid)
    return (True, "Taken out of the line. It's in the Library if you want it back.") if ok else (
        False, "It has already started uploading, so it can't be taken out here.")


def _log(vid, what, title):
    db.insert("INSERT INTO decisions(t, area, decision, evidence) VALUES(?,?,?,?)", time.time(), "publish",
              f"Connor {what} Short {vid} on the dashboard", json.dumps({"title": title}))


def working():
    """A Short is in its last check: an update waits for it."""
    return bool(_checking)


def action(req):
    """One button press from the page: {"action", "id", ...} -> {"ok", "message"}."""
    what, vid = str(req.get("action")), int(req.get("id"))
    if what == "approve":
        ok, msg = approve(vid, req.get("cut"))
    elif what == "turn_down":
        ok, msg = turn_down(vid, req.get("note"), req.get("cut"))
    elif what == "pull":
        ok, msg = pull(vid)
    elif what == "vote":                                 # Connor's thumbs (studio/taste.py)
        from studio import taste
        n = taste.vote(vid, req.get("vote"))
        ok, msg = True, {1: "Noted. More like this one.", -1: "Noted. Fewer like this one."}.get(n, "Cleared.")
    else:
        ok, msg = False, "I don't know that button."
    return {"ok": ok, "message": msg}
