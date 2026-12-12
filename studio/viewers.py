"""What real viewers stayed for: hook styles and topics, learned from YouTube's own numbers (Connor's pick 1,
2026-12-12, "learn from real viewers"). No Claude calls: this only reads what analytics.fetch() already saved.

Three numbers per Short (analytics._features):
  stayed     the share of plays that weren't swiped away straight off (YouTube's engaged views / all views;
             since March 2025 a Shorts "view" is every start, so this is the closest number the API has to
             Studio's "viewed vs swiped away")
  hold_2s    the share still watching 2 seconds in (the retention curve)
  end_hold   the share still watching at the end (the curve at 95%)

learn(idx)        after each analytics run: the mean of each number per hook style, pillar and idea type
advice()          one line for the writer once a hook style clearly keeps more viewers (MIN_SHORTS Shorts on
                  each side and a gap of GAP points), with the openings that kept the most
nudge(topic)      a few points (at most MAX_NUDGE) for ideas whose pillar or idea type real viewers stay with,
                  added in topics.pick_next next to the index nudge
text()            the plain-words section of the weekly report

A Short with no number for a part simply isn't counted for that part; nothing is guessed. Everything here is
correlation over a few Shorts, not proof of cause, and the writing says so; the nudge is small and capped."""
import json
import statistics

from studio import db

PARTS = ("stayed", "hold_2s", "end_hold")
NAMES = {"stayed": "didn't swipe away", "hold_2s": "still there at 2 seconds", "end_hold": "watched to the end"}
GROUPS = ("hook", "pillar", "kind")
GROUP_NAMES = {"hook": "Hook style", "pillar": "Pillar", "kind": "Idea type"}
HOOK_NAMES = {"question": "hooks asked as a question", "number": "hooks that lead with a number",
              "statement": "plain statement hooks", "shock": "shock hooks", "challenge": "challenge hooks"}
MIN_SHORTS = 3
GAP = 0.05                 # 5 points of the audience
MAX_NUDGE = 3.0            # points of a 100-point idea score (the index nudge has its own 6)
KEY = "studio_viewers"


def _hook_style(video_id):
    s = db.one("SELECT hook, structure FROM scripts WHERE video_id=? AND status='passed' ORDER BY version DESC LIMIT 1",
               video_id)
    if not s:
        return None, ""
    hook = s["hook"] or ""
    try:
        from studio import rules
        lines = (json.loads(s["structure"] or "{}") or {}).get("lines") or []
        if lines:
            return rules.structure_of([dict(lines[0], text=hook)] + lines[1:]).get("hook"), hook
    except (TypeError, ValueError, KeyError, AttributeError):
        pass
    from studio import analytics
    return analytics._hook_style(hook), hook


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.mean(xs), 3) if xs else None


def learn(idx):
    """Saves and returns {"groups": {group: {key: {part: {"n", "mean", "n_other", "other"}}}},
    "channel": {part: median}, "openings": [...], "n": Shorts with any number}."""
    from studio import topics
    rows = []
    for r in (idx or {}).values():
        if not r.get("video_id") or all(r.get(p) is None for p in PARTS):
            continue
        t = (topics.topic(r["topic_id"]) if r.get("topic_id") else None) or {}
        style, hook = _hook_style(r["video_id"])
        rows.append({"hook": style, "pillar": t.get("pillar"), "kind": t.get("kind"), "text": hook,
                     "video_id": r["video_id"], **{p: r.get(p) for p in PARTS}})
    out = {"n": len(rows), "groups": {}, "channel": {}}
    for p in PARTS:
        vals = [x[p] for x in rows if x[p] is not None]
        out["channel"][p] = round(statistics.median(vals), 3) if vals else None
    for g in GROUPS:
        d = {}
        for key in sorted({x[g] for x in rows if x[g]}):
            d[key] = {}
            for p in PARTS:
                yes = [x[p] for x in rows if x[g] == key and x[p] is not None]
                no = [x[p] for x in rows if x[g] and x[g] != key and x[p] is not None]
                d[key][p] = {"n": len(yes), "mean": _mean(yes), "n_other": len(no), "other": _mean(no)}
        out["groups"][g] = d
    early = [x for x in rows if x["text"] and (x["stayed"] is not None or x["hold_2s"] is not None)]
    early.sort(key=lambda x: -(x["stayed"] if x["stayed"] is not None else x["hold_2s"]))
    out["openings"] = [{"hook": x["text"], "stayed": x["stayed"], "hold_2s": x["hold_2s"], "video_id": x["video_id"]}
                       for x in early]
    db.put(KEY, out)
    return out


def _clear(s):
    """+1 / -1 when this group is clearly ahead / behind the rest on one part, else 0."""
    if not s or s["n"] < MIN_SHORTS or s["n_other"] < MIN_SHORTS or s["mean"] is None or s["other"] is None:
        return 0
    return 1 if s["mean"] - s["other"] >= GAP else -1 if s["other"] - s["mean"] >= GAP else 0


def _early_part(d):
    """The swipe-away number when YouTube gave it for enough Shorts, else the 2-second hold."""
    for p in ("stayed", "hold_2s"):
        if any(v.get(p, {}).get("n", 0) >= MIN_SHORTS for v in d.values()):
            return p
    return "stayed"


def winners(data=None):
    """{"hook": [(style, part, mean, other, n)], "behind": [...]} from the last learn()."""
    data = data if data is not None else (db.get(KEY, {}) or {})
    hooks = (data.get("groups") or {}).get("hook") or {}
    out = {"hook": [], "behind": []}
    for part in (_early_part(hooks), "end_hold"):
        for style, s in hooks.items():
            c = _clear(s.get(part))
            if c:
                (out["hook"] if c > 0 else out["behind"]).append((style, part, s[part]["mean"], s[part]["other"], s[part]["n"]))
    return out


def advice():
    """One writer line from real viewers (empty until a hook style is clearly ahead or behind)."""
    data = db.get(KEY, {}) or {}
    w = winners(data)
    bits = []
    for style, part, m, o, n in w["hook"]:
        bits.append(f"{HOOK_NAMES.get(style, style + ' hooks')} {NAMES[part]} more often ({100 * m:.0f}% vs "
                    f"{100 * o:.0f}% for the rest, {n} Shorts)")
    for style, part, m, o, n in w["behind"]:
        bits.append(f"{HOOK_NAMES.get(style, style + ' hooks')} lost viewers ({NAMES[part]} {100 * m:.0f}% vs "
                    f"{100 * o:.0f}%, {n} Shorts)")
    if not bits:
        return ""
    best = [o for o in data.get("openings") or [] if o.get("stayed") is not None or o.get("hold_2s") is not None][:2]
    ex = ("; openings that kept the most: " + "; ".join(f"\"{o['hook']}\"" for o in best)) if len(best) >= 2 else ""
    return ("What real viewers did on this channel: " + "; ".join(bits) + ex +
            ". These go together on this channel, which doesn't prove they cause it: lean toward what kept them "
            "without forcing it (never reuse the same words or topic).")


def nudge(topic):
    """Points for an idea from how long real viewers stayed with its pillar and idea type (capped, 0 until
    MIN_SHORTS measured Shorts each side)."""
    if not topic:
        return 0.0
    data = db.get(KEY, {}) or {}
    groups = data.get("groups") or {}
    pts = 0.0
    for g in ("pillar", "kind"):
        s = (groups.get(g) or {}).get(topic.get(g)) or {}
        for p, w in (("stayed", 0.5), ("end_hold", 0.5)):
            x = s.get(p) or {}
            if x.get("n", 0) < MIN_SHORTS or x.get("n_other", 0) < MIN_SHORTS or x.get("mean") is None or x.get("other") is None:
                continue
            pts += w * max(-1.0, min(1.0, (x["mean"] - x["other"]) / (2 * GAP))) * MAX_NUDGE / 2
    return round(max(-MAX_NUDGE, min(MAX_NUDGE, pts)), 1)


def text():
    """The weekly report's plain-words section."""
    data = db.get(KEY, {}) or {}
    if not data.get("n"):
        return ("No viewer numbers yet. YouTube shows swipe-aways and watch-to-end 1-3 days after a Short goes "
                "public, and only once it has enough views.\n")
    ch = data.get("channel") or {}
    pc = (lambda x: "not available yet" if x is None else f"{100 * x:.0f}%")
    lines = [f"Typical Short here ({data['n']} measured): {pc(ch.get('stayed'))} didn't swipe away, "
             f"{pc(ch.get('hold_2s'))} still there at 2 seconds, {pc(ch.get('end_hold'))} watched to the end.", ""]
    for g in GROUPS:
        for key, s in sorted(((data.get("groups") or {}).get(g) or {}).items()):
            nums = ", ".join(f"{NAMES[p]} {pc(s[p]['mean'])}" for p in PARTS if s.get(p, {}).get("n"))
            if nums:
                n = max(s[p]["n"] for p in PARTS)
                lines.append(f"- {GROUP_NAMES[g]} {key}: {nums} ({n} Short{'s' if n != 1 else ''})")
    a = advice()
    lines += ["", "(These show what went together with better numbers, not proof of what caused them.)"]
    lines += ["", "Told to the writer: " + a if a else
              f"Nothing told to the writer yet (needs {MIN_SHORTS}+ Shorts on each side and a {100 * GAP:.0f}-point gap)."]
    return "\n".join(lines) + "\n"
