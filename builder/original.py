"""Originality: nothing may repeat the reference's words, or an earlier video of the channel.

Pure code. A hook sharing 5 words in a row with the reference's, or any 7 in a row anywhere, is a copy; so is a text that
shares too much of its wording overall. The reference's footage and sound are never opened by the maker at all."""
import re

from builder import db

HOOK_RUN, TEXT_RUN = 5, 7
MOST_SHARED = 0.18            # share of three-word pieces also in the other text
SAME_IDEA = 0.6
STOP = set("a an and are as at be but by for from had has have he her his i if in into is it its of on or our she so that "
           "the their them then there they this to was we were what when which who why will with you your how".split())


EVERYDAY = {w[:6] for w in "whole entire town city world house home street friend neighbor person mistake accident tiny small one drunk".split()}


def words(text):
    return re.findall(r"[a-z0-9]+", str(text).lower().replace("'", ""))


def longest_run(a, b):
    """The longest run of words both texts share, as text."""
    a, b = words(a), words(b)
    best, end, prev = 0, 0, [0] * (len(b) + 1)
    for i, w in enumerate(a, 1):
        cur = [0] * (len(b) + 1)
        for j, x in enumerate(b, 1):
            if w == x:
                cur[j] = prev[j - 1] + 1
                if cur[j] > best:
                    best, end = cur[j], i
        prev = cur
    return " ".join(a[end - best:end])


def shared(a, b, n=3):
    a, b = words(a), words(b)
    x, y = ({tuple(t[i:i + n]) for i in range(len(t) - n + 1)} for t in (a, b))
    return len(x & y) / len(x) if x else 0.0


def topic_words(text):
    return {w[:6] for w in words(text) if w not in STOP and len(w) > 2}


def same_topic(a, b):
    x, y = topic_words(a), topic_words(b)
    return len(x & y) / min(len(x), len(y)) if x and y else 0.0


def problems(project_id, hook, text, video_id=None):
    """[] when it's original, else what has to be rewritten."""
    out = []
    for r in db.q("SELECT measured FROM refs WHERE project_id=? AND measured IS NOT NULL", project_id):
        ref = (db.loads(r["measured"], {}) or {}).get("transcript") or ""
        ref_hook = ((db.loads(r["measured"], {}) or {}).get("story") or {}).get("hook") or ""
        run = longest_run(hook, ref_hook)
        if len(run.split()) >= HOOK_RUN:
            out.append(f"the hook repeats the reference's words (\"{run}\")")
        run = longest_run(text, ref)
        if len(run.split()) >= TEXT_RUN:
            out.append(f"it repeats the reference's words (\"{run}\")")
        if shared(text, ref) > MOST_SHARED:
            out.append("too much of the wording matches the reference")
    for v in db.q("SELECT id, script FROM videos WHERE project_id=? AND id!=? AND script IS NOT NULL AND state NOT IN "
                  "('failed','rejected') ORDER BY id DESC LIMIT 60", project_id, video_id or 0):
        s = db.loads(v["script"], {}) or {}
        if shared(text, " ".join(x.get("say", "") for x in s.get("scenes") or [])) > MOST_SHARED * 1.5:
            out.append(f"it's too close to this channel's earlier video \"{s.get('title')}\"")
            break
    return out


def new_idea(project_id, title, hook=""):
    """False when an idea is the reference's own subject, or one the channel already has."""
    for r in db.q("SELECT measured, blueprint FROM refs WHERE project_id=?", project_id):
        subject = (db.loads(r["blueprint"], {}) or {}).get("subject") or ""
        same = (topic_words(subject) & topic_words(f"{title} {hook}")) - EVERYDAY
        if subject and (same_topic(subject, title) >= 0.8 or len(same) >= 3):          # "red wine on a white couch" again, retitled
            return False
    return all(same_topic(i["title"], title) < SAME_IDEA for i in
               db.q("SELECT title FROM ideas WHERE project_id=? ORDER BY id DESC LIMIT 300", project_id))
