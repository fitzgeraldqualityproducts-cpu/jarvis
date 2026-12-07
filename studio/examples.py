"""Winning scripts as examples for the writer (Connor's pick 1, 2026-12-07).

The writer follows a long list of rules but had never seen one of this channel's own good Shorts. Models copy an
example far better than they follow another rule, so the writer now sees two finished Shorts that worked, picked by
code from the studio's own records (no Claude call):

  1. Shorts Connor gave a thumbs up (studio/taste.py), never one he gave a thumbs down
  2. then the best performers on YouTube (analytics.index_all: 50 = this channel's typical Short)
  3. then the newest kept Shorts

Only Shorts that passed every script check and were kept (made, uploaded or live) count; held test Shorts don't.
A Short about the same idea is left out, and Shorts much longer than today's word limit are used only when nothing
shorter exists. The similar-script check still stops a draft that copies an example's wording.

config "example_scripts": how many to show (default 2; 0 turns it off).

  pick(topic, words_max)   [{"video_id", "title", "lines": [(beat, text)], "words", "why"}]
  prompt_text(topic, words_max)   the writer's block, or "" when there are none"""
import json

from studio import db

DEFAULT_COUNT = 2
KEPT = ("published", "ready", "uploading", "processing", "scheduled")
TOO_LONG = 12            # words over today's limit that still make a usable example


def count():
    try:
        from studio import config
        n = config.general().get("example_scripts", DEFAULT_COUNT)
    except Exception:
        n = DEFAULT_COUNT
    if n is False:
        return 0
    try:
        return max(0, min(3, int(n)))
    except (TypeError, ValueError):
        return DEFAULT_COUNT


def _lines(row):
    """[(beat, text)] of a passed script, with the hook the check chose as line 1."""
    try:
        st = json.loads(row["structure"] or "{}")
        checks = json.loads(row["checks"] or "{}")
    except (TypeError, ValueError):
        return []
    lines = [(str(ln.get("beat") or ""), " ".join(str(ln.get("text") or "").split()))
             for ln in st.get("lines") or [] if isinstance(ln, dict) and str(ln.get("text") or "").strip()]
    hook = " ".join(str(checks.get("hook") or "").split())
    if lines and hook:
        lines[0] = (lines[0][0] or "hook", hook)
    return lines


def _scores():
    """{video_id: (thumbs, performance index)}"""
    out = {}
    try:
        from studio import taste
        for vid, v in taste.votes().items():
            out.setdefault(int(vid), [0, None])[0] = v.get("v", 0)
    except Exception:
        pass
    try:
        from studio import analytics
        for row in analytics.index_all().values():
            if row.get("video_id") is not None and row.get("index") is not None:
                out.setdefault(int(row["video_id"]), [0, None])[1] = row["index"]
    except Exception:
        pass
    return out


def pick(topic=None, words_max=65, n=None):
    n = count() if n is None else n
    if n <= 0:
        return []
    topic_id = (topic or {}).get("id")
    scores = _scores()
    found = []
    for v in db.q("SELECT id, topic_id, title, state, created FROM videos WHERE state IN (%s)"
                  % ",".join("?" * len(KEPT)), *KEPT):
        if topic_id is not None and v["topic_id"] == topic_id:
            continue
        thumbs, index = scores.get(v["id"], (0, None))
        if thumbs < 0:
            continue
        row = db.one("SELECT * FROM scripts WHERE video_id=? AND status='passed' ORDER BY version DESC LIMIT 1",
                     v["id"])
        lines = _lines(row) if row else []
        if len(lines) < 3:
            continue
        words = sum(len(t.split()) for _, t in lines)
        why = ("Connor gave it a thumbs up" if thumbs > 0 else
               f"it did {'better than' if index >= 55 else 'about as well as' if index >= 45 else 'worse than'} "
               f"this channel's typical Short on YouTube" if index is not None else "a kept Short")
        found.append({"video_id": v["id"], "title": v["title"] or "", "lines": lines, "words": words, "why": why,
                      "rank": (thumbs > 0, index if index is not None else -1, v["created"] or 0),
                      "fits": words <= words_max + TOO_LONG})
    found.sort(key=lambda f: (f["fits"], f["rank"]), reverse=True)
    return [{k: f[k] for k in ("video_id", "title", "lines", "words", "why")} for f in found[:n]]


def prompt_text(topic=None, words_max=65):
    try:
        got = pick(topic, words_max)
    except Exception:
        return ""
    if not got:
        return ""
    parts = []
    for i, ex in enumerate(got, 1):
        body = "\n".join(f"  [{beat or 'line'}] {text}" for beat, text in ex["lines"])
        parts.append(f"Example {i}: \"{ex['title']}\" ({ex['words']} words; {ex['why']})\n{body}")
    return ("\n\nSHORTS FROM THIS CHANNEL THAT WORKED (copy their feel: the plain spoken words, the rhythm, how fast "
            "they get to the number, how the payoff lands. Never copy their topic, facts, numbers or wording, and "
            "where their length or ending differs from the rules above, the rules win):\n" + "\n\n".join(parts))
