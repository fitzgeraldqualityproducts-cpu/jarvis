"""What the cartoon maker learns from its own scripts and from Connor (his pick, 2026-12-22: "yes build all 4").

    keep()        every draft of every script with its problems and scores ("try again" never wipes them)
    feedback()    what Connor says about a video, in his words, next to the script he said it about
    passed()      the first draft next to the one that passed, as a before-and-after example
    for_writer()  all of it in a few lines for the next script: usual mistakes, Connor's words, one example
    for_planner() the errors in the last cartoons' pictures, for the next shot plan (artist.py learns to draw what was missing)
    examples()    several different scripts as the sound to aim for, the ones Connor approved first
    weekly()      a short summary in Connor's Obsidian vault. His own notes there are read back too

It lives in builder.db. The Obsidian note is only a window on it: nothing is lost when there's no vault. No extra Claude calls."""
import difflib
import json
import re
import time
from collections import Counter

from builder import db

RECENT = 30                # drafts looked at for the usual mistakes
WEAK = 7                   # a score under this counts as a mistake
SAID = 6                   # Connor's latest remarks shown to the writer
EXAMPLES = 4               # example scripts shown to the writer, so it learns the sound and not one plot
APPROVED = 3               # at most this many of them are Connor's approved ones
PLANNED = 4                # picture errors of each of the last cartoons shown to the shot planner
WEEK = 7 * 86400
RETIRED = ("format_match", "visuals")          # scored until 2026-12-23, when the judge still saw pictures and the reference's beats
NOTE = ("Cartoons", "Cartoon maker")
ADVICE = {
    "flow": "it reads like captions, not like one person telling a story",
    "natural": "it sounds written, or like stock lines, not like a real person with opinions talking",
    "logic": "a step doesn't follow from the one before, or something happens without a reason",
    "progression": "the steps don't get bigger, or the same kind of trouble comes twice",
    "chaos": "one tidy problem after another; earlier trouble has to keep going while the next one starts, until it all crashes together",
    "funny": "it says that things get worse instead of showing one specific, ridiculous thing",
    "clarity": "a listener can't tell who did what, or what a thing is, in one listen",
    "hook": "the opening doesn't put the listener in the mistake at once",
    "ending": "the last line explains or fades out instead of turning the story around",
    "format_match": "the beats don't follow the channel's format",
    "visuals": "a shot can't show what its words say, or the pictures repeat",
    "length": "the story is too long or too short",
    "opening": "the opening thought is too long",
    "choppy": "too many short sentences",
    "long shot": "one shot carries too many words",
    "repeat": "the same picture or sentence comes twice",
    "copied": "it's too close to another video",
}
KINDS = (("length", "spoken words"), ("opening", "opening thought"), ("choppy", "choppy"), ("long shot", "one shot in scene"),
         ("repeat", "same picture"), ("repeat", "same sentence"))


def _text(script):
    return " ".join(s["say"] for s in script["scenes"])


# ------------------------------------------------------------------------------------------ remembering
def keep(video_id, script, notes, verdict=None, by="jarvis"):
    """One draft, with what was wrong with it. The same draft checked again after a restart isn't a second one."""
    v, text = db.video(video_id), json.dumps(script)
    row = {"notes": notes, "scores": (verdict or {}).get("scores"), "average": (verdict or {}).get("average")}
    old = db.one("SELECT id FROM drafts WHERE video_id=? AND script=?", video_id, text)
    if old:
        db.update("drafts", old["id"], **row)
        return old["id"]
    return db.insert("drafts", project_id=v["project_id"], video_id=video_id, script=text, made_by=by, **row)


def feedback(video_id, words):
    """Connor's own words about a video. The script that comes after them is filled in when it passes."""
    v, words = db.video(video_id), " ".join(str(words or "").split())[:600]
    if not words:
        raise ValueError("Type what you'd change first.")
    return db.insert("examples", project_id=v["project_id"], video_id=video_id, kind="connor", note=words, before=_text(v["script"]) if v["script"] else None)


def passed(video_id, script):
    """A script got through: it's the 'after' of what was wrong before."""
    after = _text(script)
    db.run("UPDATE examples SET after=? WHERE video_id=? AND kind='connor' AND after IS NULL AND before IS NOT NULL AND before<>?", after, video_id, after)
    first = db.one("SELECT * FROM drafts WHERE video_id=? AND scores IS NOT NULL ORDER BY id LIMIT 1", video_id)
    if first and _text(json.loads(first["script"])) != after:
        db.run("DELETE FROM examples WHERE video_id=? AND kind='rewrite'", video_id)
        db.insert("examples", project_id=first["project_id"], video_id=video_id, kind="rewrite", before=_text(json.loads(first["script"])), after=after,
                  note="; ".join(db.loads(first["notes"], []))[:600])


# ------------------------------------------------------------------------------------------ using it
def mistakes(project_id, since=0):
    """[(what, how many drafts, drafts looked at)], most common first; only what went wrong more than once."""
    rows = db.q("SELECT notes, scores FROM drafts WHERE project_id=? AND made_by='jarvis' AND created>=? ORDER BY id DESC LIMIT ?", project_id, since, RECENT)
    n = Counter()
    for r in rows:
        bad = {k for k, x in (db.loads(r["scores"], {}) or {}).items() if x < WEAK and k not in RETIRED}
        if not r["scores"]:                                        # it never got to the scores: code found something
            for note in db.loads(r["notes"], []):
                bad.add(next((k for k, mark in KINDS if mark in note), "copied"))
        n.update(bad)
    return [(k, c, len(rows)) for k, c in n.most_common() if c > 1]


def changed(before, after, most=350):
    """Only the sentences that differ, as (before, after)."""
    a, b = (re.split(r"(?<=[.!?])\s+", t) for t in (before, after))
    out = ([], [])
    for op, i, j, k, m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal":
            out[0].extend(a[i:j]), out[1].extend(b[k:m])
    return tuple(_short(" ".join(x), most) for x in out)


def _short(t, n):
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + " ..."


def approved(project_id, but=None):
    """The videos Connor approved, the best script first: views first, then the script's score."""
    rows = db.q("SELECT id FROM videos WHERE project_id=? AND approved=1 AND script IS NOT NULL AND id<>?", project_id, but or 0)
    return sorted((db.video(r["id"]) for r in rows), reverse=True,
                  key=lambda v: (v["views"] or 0, (v["meta"].get("judge") or {}).get("average") or 0, v["id"]))


def joke(video):
    """A video's joke in one sentence, from its story plan; "" when it was made without one."""
    lines = (video["meta"].get("plan") or {}).get("lines") or [{}]
    return lines[0].get("joke") or ""


def examples(project_id, but=None):
    """Several different stories for the writer and the judge: Connor's best approved ones, filled up with the standard ones."""
    from builder.examples import STORIES
    got = [("approved by the channel's owner" + (f"; {joke(v)}" if joke(v) else ""), _text(v["script"])) for v in approved(project_id, but)[:APPROVED]]
    got += STORIES[:EXAMPLES - len(got)]
    return ("THE SOUND TO AIM FOR. Different stories, each built its own way. Learn what they share: how they flow, build, panic and turn at the end. "
            "Never reuse their plots, events, jokes, endings or lines, and don't mix two of them. Not everything in them can be drawn here.\n\n" +
            "\n\n".join(f"EXAMPLE {i} ({how}):\n{text}" for i, (how, text) in enumerate(got, 1)))


def said(project_id):
    """What Connor told me about earlier videos, newest first, and what he typed in the Obsidian note."""
    out = [r["note"] for r in db.q("SELECT note FROM examples WHERE project_id=? AND kind='connor' ORDER BY id DESC LIMIT ?", project_id, SAID)]
    own = _own_notes()
    return out + ([own] if own else [])


def for_writer(project_id):
    """The lessons as the writer reads them, or nothing while there's nothing to learn from."""
    out, words = [], said(project_id)
    if words:
        out.append("WHAT THE CHANNEL'S OWNER SAID ABOUT EARLIER VIDEOS (this counts most):\n" + "\n".join("- " + _short(w, 300) for w in words))
    usual = mistakes(project_id)[:3]
    if usual:
        out.append("YOUR USUAL MISTAKES. Check your story for these before you answer:\n" +
                   "\n".join(f"- {ADVICE[k]} ({c} of your last {n} drafts)" for k, c, n in usual))
    x = db.one("SELECT * FROM examples WHERE project_id=? AND before IS NOT NULL AND after IS NOT NULL ORDER BY id DESC LIMIT 1", project_id)
    if x:
        a, b = changed(x["before"], x["after"])
        if a and b:
            out.append(f"HOW A DRAFT GOT BETTER (another story: learn the change, not the words):\nProblem: {_short(x['note'] or '', 250)}\nBefore: {a}\nAfter: {b}")
    return "\n\n".join(out) + "\n" if out else ""


def for_planner(project_id):
    """The errors the last check found in the newest cartoons, so the shot planner doesn't plan the same kind of picture again; "" while there are none."""
    out = []
    for r in db.q("SELECT id FROM videos WHERE project_id=? AND meta LIKE '%\"look\"%' ORDER BY id DESC LIMIT 4", project_id):
        meta = db.video(r["id"])["meta"]
        shots, seen = meta.get("shots") or [], (meta.get("look") or {}).get("problems") or []
        for p in sorted([*seen, *((meta.get("first_look") or {}).get("problems") or [])], key=lambda p: p.get("level") != "major")[:PLANNED]:
            k = p.get("shot")
            shows = shots[k - 1].get("shows") if p in seen and isinstance(k, int) and 0 < k <= len(shots) else ""
            out.append(f"- {_short(p['what'], 170)}" + (f" (planned: {_short(shows, 80)})" if shows else ""))
    return ("PICTURES THAT CAME OUT WRONG in the last cartoons. Learn the kind of mistake (too far away, somebody hidden or cut off, the action or thing not in the picture) "
            "and plan around it:\n" + "\n".join(dict.fromkeys(out)) + "\n") if out else ""


# ------------------------------------------------------------------------------------------ Obsidian
def _note():
    from studio import obsidian
    v = obsidian.vault() if obsidian.on() else None
    return v and v.joinpath(*NOTE[:-1]) / f"{NOTE[-1]}.md"


def _own_notes():
    from studio import graph
    try:
        f = _note()
        return " ".join(graph.mine(f).split())[:500] if f else ""
    except Exception:
        return ""


def summary(since):
    """The note's lines: the week, what goes wrong most, what Connor said, and the best script."""
    out = []
    for p in db.q("SELECT id FROM projects WHERE concept IS NOT NULL ORDER BY id"):
        p = db.project(p["id"])
        vids = db.q("SELECT title, state, views FROM videos WHERE project_id=? AND updated>=? ORDER BY id", p["id"], since)
        ds = db.q("SELECT average, made_by FROM drafts WHERE project_id=? AND created>=?", p["id"], since)
        scores = [d["average"] for d in ds if d["average"] is not None]
        out += [f"## {p['concept'].get('name') or p['name']}", "", f"Last 7 days: {len(ds)} script draft{'s' if len(ds) != 1 else ''}" +
                (f", scoring {min(scores):.1f} to {max(scores):.1f} (7 is a pass)." if scores else "."), ""]
        words = {"ready": "ready to post", "held": "needs your eyes", "posted": "posted", "failed": "didn't work out", "rejected": "turned down"}
        out += [f"- {v['title'] or 'New story'}: {words.get(v['state'], 'being made')}" + (f", {v['views']:,} views" if v["views"] is not None else "") for v in vids]
        usual = mistakes(p["id"])[:3]
        out += ["", "### What goes wrong most", ""] + ([f"- {ADVICE[k][0].upper() + ADVICE[k][1:]} ({c} of the last {n} drafts)." for k, c, n in usual] or ["Nothing twice yet."])
        mine = db.q("SELECT note FROM examples WHERE project_id=? AND kind='connor' ORDER BY id DESC LIMIT 5", p["id"])
        out += ["", "### What you told me", ""] + ([f"- {r['note']}" for r in mine] or ["Nothing yet. Use the box under a video on the cartoon page."])
        b = (approved(p["id"]) or [None])[0]
        out += ["", "### The script I aim for", "", f"{b['title']}" + (f" ({b['views']:,} views)" if b["views"] else "") if b else "The sample story you liked, until you approve a video.", ""]
    new = db.q("SELECT kind, name, score FROM drawings WHERE state='ready' ORDER BY id DESC LIMIT 12")
    if new:
        out += ["## What I learned to draw", ""] + [f"- {r['name']} ({r['kind']}, {r['score']:g}/10)" for r in new] + [""]
    return "\n".join(out)


def weekly(now=None):
    """Writes the note once a week (the first time right away). Returns its path when it was written."""
    now = now or time.time()
    if now - (db.get("weekly_note", 0) or 0) < WEEK or not db.one("SELECT 1 FROM projects WHERE concept IS NOT NULL"):
        return None
    f = _note()
    if not f:
        return None
    from studio import graph, obsidian
    db.put("weekly_note", now)                                      # first, so a folder that can't be written isn't tried all day
    day = time.localtime(now)
    graph.put(f, NOTE[-1], f"_What I've learned from the cartoons. Updated {time.strftime('%A, %B ', day)}{day.tm_mday}, and every week after that._\n\n" + summary(now - WEEK))
    obsidian.home()
    return f
