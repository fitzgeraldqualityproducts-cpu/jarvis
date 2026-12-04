"""Connor's own taste (his pick 9, 2026-12-04): a thumbs up or down on each finished Short in the YouTube dashboard.
Only about 6 of 50 Shorts get kept, so his verdicts are the best quality signal there is. No Claude calls: the votes
are counted by kind (pillar, idea kind, hook shape, CTA type, length) and, once a kind has VOTES_MIN votes that lean
clearly one way, one plain line goes to the idea finder and the script writer inside the calls they already make.

Votes live in the database (kv "connor_votes": {video id: {"v": 1 or -1, "t": time}}). Clicking the same thumb again
clears it."""
import json
import time

KEY = "connor_votes"
VOTES_MIN = 3          # votes a kind needs before it says anything
LEAN = 0.75            # share of thumbs one way that counts as a clear lean
LABELS = {"pillar": "on the theme", "kind": "that are", "hook": "opening with", "cta": "ending with", "length": "that run"}
HOOKS = {"shock": "a shock claim + question", "challenge": "a challenge question", "number": "an impossible number"}
CTAS = {"comment": "a comment challenge", "overunder": "an over-or-under question", "series": "a series tease",
        "binary": "an A-or-B question", "opinion": "an opinion question"}


def votes():
    from studio import db
    got = db.get(KEY, {}) or {}
    return {str(k): v for k, v in got.items() if isinstance(v, dict) and v.get("v") in (1, -1)}


def vote(video_id, which):
    """which: "up", "down" or "clear". Same thumb twice clears it. Returns the vote now kept (1, -1 or 0)."""
    from studio import db
    vid = str(int(video_id))
    if not db.video(int(vid)):
        raise ValueError(f"there's no Short #{vid}")
    got = votes()
    want = {"up": 1, "down": -1}.get(str(which).lower(), 0)
    if want == 0 or (got.get(vid) or {}).get("v") == want:
        got.pop(vid, None)
        want = 0
    else:
        got[vid] = {"v": want, "t": time.time()}
    db.put(KEY, got)
    return want


def of(video_id):
    return (votes().get(str(video_id)) or {}).get("v", 0)


def _length(seconds):
    try:
        s = float(seconds)
    except (TypeError, ValueError):
        return None
    return "under 22 s" if s < 22 else "22-28 s" if s <= 28 else "over 28 s"


def features(video_id):
    """{kind: value} for one Short: its pillar, idea kind, hook shape, CTA type and length."""
    from studio import db, rules
    v = db.video(int(video_id))
    if not v:
        return {}
    out = {}
    if v["topic_id"]:
        t = db.one("SELECT pillar, kind FROM topics WHERE id=?", v["topic_id"])
        if t:
            out["pillar"], out["kind"] = t["pillar"] or None, t["kind"] or None
    s = db.one("SELECT hook, structure FROM scripts WHERE video_id=? AND status='passed' ORDER BY version DESC LIMIT 1",
               int(video_id))
    if s:
        try:
            out["hook"] = rules.hook_shape(s["hook"])
        except Exception:
            pass
        try:
            lines = json.loads(s["structure"] or "{}").get("lines") or []
            out["cta"] = rules.cta_type(lines[-1].get("text") if lines else "")
        except Exception:
            pass
    out["length"] = _length(v["duration"])
    return {k: x for k, x in out.items() if x}


def summary():
    """{"up": n, "down": n, "groups": {kind: {value: [ups, downs]}}}."""
    got = votes()
    groups, up, down = {}, 0, 0
    for vid, rec in got.items():
        up, down = up + (rec["v"] == 1), down + (rec["v"] == -1)
        try:
            f = features(vid)
        except Exception:
            continue
        for k, x in f.items():
            n = groups.setdefault(k, {}).setdefault(str(x), [0, 0])
            n[0 if rec["v"] == 1 else 1] += 1
    return {"up": up, "down": down, "groups": groups}


def _name(kind, value):
    if kind == "hook":
        return HOOKS.get(value, value)
    if kind == "cta":
        return CTAS.get(value, value)
    return f"\"{value}\"" if kind in ("pillar", "kind") else value


def leans(stage=None):
    """[(kind, value, ups, downs, "liked"|"disliked")] with a clear lean. stage "ideas" keeps pillar and idea kind;
    "script" keeps hook, CTA and length; None keeps all."""
    want = {"ideas": ("pillar", "kind"), "script": ("hook", "cta", "length")}.get(stage)
    out = []
    for kind, vals in summary()["groups"].items():
        if want and kind not in want:
            continue
        for value, (u, d) in vals.items():
            n = u + d
            if n >= VOTES_MIN and (u / n >= LEAN or d / n >= LEAN):
                out.append((kind, value, u, d, "liked" if u / n >= LEAN else "disliked"))
    return sorted(out, key=lambda r: -(r[2] + r[3]))


def advice(stage):
    """One short paragraph for the idea finder ("ideas") or the writer ("script"), or ""."""
    try:
        rows = leans(stage)
    except Exception:
        return ""
    if not rows:
        return ""
    parts = []
    for kind, value, u, d, how in rows[:6]:
        n = u + d
        parts.append(f"he {how} {u if how == 'liked' else d} of {n} Shorts {LABELS.get(kind, '')} {_name(kind, value)}")
    return ("Connor's own taste (his thumbs up/down on finished Shorts): " + "; ".join(parts)
            + ". Lean toward what he liked and away from what he disliked, without breaking any rule above.")
