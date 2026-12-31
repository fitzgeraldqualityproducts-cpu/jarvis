"""The list of actions Jarvis couldn't draw, kept for a lesson (Connor's pick, 2026-12-31).

"If there's a new action that would otherwise be messed up, could you go in and help, so that Jarvis can draw it in the future after the lesson". A cartoon doesn't wait for one: the
shot is shown another way for now (a reworded line before the voice, a close look after a repair that was no better), and what was wanted is written down here. A coding thread reads
the list, draws the action in the test rig (builder/tryout.py) until it reads, and adds it to what Jarvis can draw; then it is marked as taught.

Two places write to it, and neither changes anything about the cartoon:
    the story check    an action the words tell and no drawing shows (drawable.check, before the voice)
    the last look      a shot with an action that was planned and still isn't seen in the finished video (worker, after the last check)

One line per action (what is done, and to or with what kind of thing), with how often it was wanted and up to three real examples: the words, the shot's instruction and what the
look said. Kept in the cartoon database on the computer that makes the cartoons. No Claude calls.

    python -m builder.lessons                 the open lessons, the most wanted first
    python -m builder.lessons <folder>        the same as lessons.json and lessons.txt in that folder, for a thread to pick up
    python -m builder.lessons taught <name>   mark one as taught (after its drawing is in the code)"""
import json
import re
import sys
import time
from pathlib import Path

from builder import db

MOST, EXAMPLES = 150, 3
KINDS = ("acting", "relationship")      # diagnose.sort: somebody doesn't do it, or the two don't meet. A missing thing or a hidden face is another fault


def on():
    from builder import options
    return bool(options.all().get("lessons", 1))


def _verb(text):
    """The first doing-word of a sentence about somebody: "wife drops the wedding ring" -> "drop"."""
    for w in re.findall(r"[a-z']+", str(text or "").lower()):
        if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "'s")) and w not in ("his", "this", "gus", "boss", "always", "hands", "arms", "across"):
            return re.sub(r"(?<=[^aeiou])ies$", "y", w) if w.endswith("ies") else w[:-2] if w.endswith(("shes", "ches", "sses", "xes")) else w[:-1]
    return ""


def name(do=None, to=None, what=None, deed=""):
    """What a lesson is called: the action and what it is done to or with, without who does it. People are "somebody": a hug is one lesson, whoever is hugged."""
    from builder import stage
    people = {*stage.CAST, *stage.learned("person")}
    kind = lambda k: "somebody" if str(k or "").lower() in people else str(k or "").lower().strip()      # noqa: E731
    if not do and deed:                                             # "wife pushes the box wall" -> "push the box wall"; "gus hugs brother" -> "hug somebody"
        words = re.findall(r"[a-z']+", str(deed).lower())
        verb = _verb(deed)
        at = next((i for i, w in enumerate(words) if _verb(w) == verb and verb), None)
        rest = [kind(w) for w in words[at + 1:] if w not in ("the", "a", "an")][:5] if at is not None else []      # "presses to the chest: the suitcase" -> "press to chest suitcase"
        rest = ["their" if w in ("his", "her", "your", "my") else w for w in rest]
        while rest and rest[-1] in ("at", "to", "into", "on", "of", "with", "in", "from", "and", "their"):
            rest.pop()
        return " ".join([verb, *rest]).strip()
    do = str(do or "").lower().strip()
    return " ".join(p for p in (do, kind(what), ("-> " + kind(to)) if to else "") if p).strip()


def note(source, video_id=None, title="", say="", do=None, what=None, to=None, deed="", why="", shot=None, story=""):
    """Writes one wanted action down. Returns its name, or "" when there is nothing to call it by. Never raises."""
    try:
        key = name(do, to, what, deed)
        if not key or not on():
            return ""
        rows = db.get("lessons", {}) or {}
        row = rows.get(key) or {"name": key, "do": str(do or "") or _verb(deed), "wanted": 0, "first": time.time(), "examples": [], "videos": []}
        if video_id in row["videos"] and any(e.get("say") == say for e in row["examples"]):
            return key                                              # the same shot, looked at again
        row.update(wanted=row["wanted"] + 1, last=time.time(), videos=[*dict.fromkeys([*row["videos"], video_id])][-20:] if video_id else row["videos"])
        row.pop("taught", None)                                     # wanted again and wrong again: the lesson didn't hold
        row["examples"] = [*row["examples"], {"source": source, "video": video_id, "title": str(title or "")[:80], "say": str(say or "")[:160], "deed": str(deed or "")[:200], "why": str(why or "")[:240],
                                              **({"shot": shot} if shot else {}), **({"story": str(story)[:300]} if story else {})}][-EXAMPLES:]      # story = what the beat sheet wanted seen: the ordered action isn't always that
        rows[key] = row
        if len(rows) > MOST:                                        # the least wanted, oldest go first
            for k in sorted(rows, key=lambda k: (rows[k].get("taught") is None, rows[k]["wanted"], rows[k].get("last", 0)))[:len(rows) - MOST]:
                del rows[k]
        db.put("lessons", rows)
        return key
    except Exception as e:
        print(f"(cartoon: a lesson wasn't written down: {type(e).__name__}: {e})", flush=True)
        return ""


def from_story(video_id, rows, can):
    """After the story check: every moment with an action that no drawing shows. rows = what Claude listed, can(row) = drawable.can."""
    v = db.video(video_id) if video_id else None
    out = []
    for r in rows or []:
        if isinstance(r, dict) and r.get("do") and not can(r):
            out.append(note("story check", video_id, (v or {}).get("title"), r.get("words"), r.get("do"), r.get("what"), r.get("to"), r.get("does") or "", "no drawing shows this action; the line was changed or left without a picture"))
    return [k for k in out if k]


def from_video(video_id, report):
    """After the last look: every shot whose planned action still isn't seen. report = quality.report(video_id)."""
    v = db.video(video_id)
    shots, out = v["meta"].get("shots") or [], []
    for p in (report or {}).get("problems") or []:
        n = p.get("shot")
        if p.get("ok") or p.get("kind") not in KINDS or not isinstance(n, int) or not 0 < n <= len(shots):
            continue
        s = shots[n - 1]
        wanted = " / ".join(t for t in (str((s.get("asks") or {}).get("must_happen") or ""), str(s.get("shows") or "")) if t)
        for a in s.get("plan") or []:
            if isinstance(a, dict) and a.get("action"):
                out.append(note("last look", video_id, v["title"], s.get("say"), deed=a["action"] if not a.get("do") else "", do=a.get("do"), what=a.get("what"), to=a.get("to"), why=p.get("wrong"), shot=n, story=wanted))
        deed = str((s.get("asks") or {}).get("must_happen") or "")
        if not any(isinstance(a, dict) and a.get("action") for a in s.get("plan") or []) and _verb(deed):        # a move of the body alone that no action was ordered for: "shakes his head hard"
            out.append(note("last look", video_id, v["title"], s.get("say"), deed=deed, why=p.get("wrong"), shot=n, story=wanted))
    return [k for k in dict.fromkeys(out) if k]


def waiting():
    """The lessons nobody has taught yet, the most wanted first."""
    rows = db.get("lessons", {}) or {}
    return sorted((r for r in rows.values() if not r.get("taught")), key=lambda r: (-r["wanted"], -r.get("last", 0)))


def taught(key):
    rows = db.get("lessons", {}) or {}
    if key not in rows:
        return False
    rows[key]["taught"] = time.time()
    db.put("lessons", rows)
    return True


def told(rows=None):
    rows = waiting() if rows is None else rows
    if not rows:
        return "No action is waiting for a lesson."
    out = [f"ACTIONS WAITING FOR A LESSON: {len(rows)}", ""]
    for r in rows:
        out.append(f"{r['name']}   (wanted {r['wanted']} time{'s' if r['wanted'] != 1 else ''}, in {len(r['videos'])} cartoon{'s' if len(r['videos']) != 1 else ''})")
        out += [f"    " + (f"cartoon {e['video']} shot {e['shot']}: " if e.get("shot") and e.get("video") else "") + f"\"{e['say']}\"" + (f" | to show: {e['deed']}" if e.get("deed") else "") + (f" | the story wants: {e['story']}" if e.get("story") else "") + (f" | seen: {e['why']}" if e.get("why") else "") + f" [{e['source']}]" for e in r["examples"]]
    return "\n".join(out)


def main(argv):
    if argv[:1] == ["taught"]:
        key = " ".join(argv[1:])
        print(f"Marked as taught: {key}" if taught(key) else f"There is no lesson called \"{key}\".")
        return 0
    if argv:
        folder = Path(argv[0])
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "lessons.json").write_text(json.dumps(waiting(), indent=1), encoding="utf-8")
        (folder / "lessons.txt").write_text(told(), encoding="utf-8")
    print(told())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
