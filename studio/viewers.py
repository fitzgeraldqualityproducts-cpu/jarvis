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
import re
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
    out["creative"] = compare(idx)
    db.put(KEY, out)
    return out


# ---------- creative fingerprints (system upgrade 2026-12-20, "actual YouTube performance feedback") ----------
# Each published Short's creative choices, read from what the studio already saved (its passed script, the judge's
# verdict, the visual plan, the render), set next to its real numbers. Nothing is guessed: a choice the studio didn't
# record is left out. compare() splits the measured Shorts on each choice and reports a gap only with MIN_COMPARE+
# Shorts in all and MIN_SIDE on each side; even then it is "went together", never "caused", and nothing changes by
# itself: the writer only reads it as advice, like the hook-style advice above.
MIN_COMPARE = 10
MIN_SIDE = 4
OUTCOMES = ("stayed", "hold_2s", "end_hold", "subs_per_1k")
OUTCOME_NAMES = dict(NAMES, subs_per_1k="subscribers per 1,000 views")
TERM = re.compile(r"\b(?:called|call (?:it|this|that)|known as)\b", re.I)
FEATURES = {   # name: (plain words for the yes side / the high side, kind)
    "words": ("longer scripts (words)", "num"), "seconds": ("longer Shorts (seconds)", "num"),
    "scenes": ("more scenes", "num"), "ideas": ("more different visual ideas", "num"),
    "diagrams": ("more diagrams", "num"), "numbers": ("more numbers said", "num"),
    "science_term": ("naming a science term", "bool"), "question_hook": ("a question in the hook", "bool"),
    "real_opening": ("a real photo as the opening picture", "bool"),
    "diagram_payoff": ("a diagram on the payoff", "bool"), "question_ending": ("ending on a question", "bool"),
}


def fingerprint(video_id):
    """{feature: value} for one Short, from its saved script, plan and render ({} when it has no passed script)."""
    import re
    s = db.one("SELECT hook, body, structure FROM scripts WHERE video_id=? AND status='passed' ORDER BY version DESC "
               "LIMIT 1", video_id)
    if not s:
        return {}
    st = json.loads(s["structure"] or "{}") or {}
    lines = [ln for ln in st.get("lines") or [] if isinstance(ln, dict)]
    spoken = " ".join([s["hook"] or ""] + [str(ln.get("text") or "") for ln in lines[1:]])
    out = {"words": len(spoken.split()), "question_hook": "?" in (s["hook"] or ""),
           "numbers": len(re.findall(r"\d[\d,.]*", spoken)),
           "question_ending": bool(lines) and str(lines[-1].get("text") or "").rstrip().endswith("?")}
    term = ""
    for r in db.q("SELECT structure FROM scripts WHERE video_id=? ORDER BY version DESC", video_id) or []:
        ed = (json.loads(r["structure"] or "{}") or {}).get("editor") or {}
        if isinstance(ed, dict) and "term" in ed:
            term = str(ed.get("term") or "")
            break
    else:
        term = "yes" if TERM.search(spoken) else ""
    out["science_term"] = bool(term)
    v = db.video(video_id) or {}
    if v.get("duration"):
        out["seconds"] = round(float(v["duration"]), 1)
    meta = json.loads(v.get("meta") or "{}") if v else {}
    scenes = [sc for sc in meta.get("scenes") or [] if isinstance(sc, dict)]
    if scenes:
        from studio import video as _v
        out["scenes"] = len(scenes)
        out["diagrams"] = sum(1 for sc in scenes if str(sc.get("type") or "") in _v.DEMO_TYPES)
        ideas = {_v._idea_key(sc) for sc in scenes if _v._idea_key(sc)}
        out["ideas"] = len(ideas) if ideas else len(scenes) - len(_v.alike(scenes))
        out["real_opening"] = bool(scenes[0].get("real"))
        beats = [str(ln.get("beat") or "") for ln in lines]
        pay = [i for i, b in enumerate(beats) if b == "payoff" and i < len(scenes)]
        if pay:
            out["diagram_payoff"] = str(scenes[pay[0]].get("type") or "") in _v.DEMO_TYPES
    return out


def compare(idx):
    """{"n": measured Shorts, "found": [{"feature", "outcome", "yes", "no", "n_yes", "n_no"}], "fingerprints": {...}}:
    on each creative choice, the Shorts with it (or above the median) against the rest, real numbers only."""
    rows = []
    for r in (idx or {}).values():
        if not r.get("video_id") or all(r.get(o) is None for o in OUTCOMES):
            continue
        try:
            fp = fingerprint(r["video_id"])
        except Exception:
            fp = {}
        if fp:
            rows.append((r, fp))
    out = {"n": len(rows), "found": [],
           "fingerprints": {str(r["video_id"]): fp for r, fp in rows}}
    if len(rows) < MIN_COMPARE:
        return out
    for feat, (_, kind) in FEATURES.items():
        have = [(r, fp[feat]) for r, fp in rows if fp.get(feat) is not None]
        if kind == "num":
            vals = [float(x) for _, x in have]
            if len(set(vals)) < 2:
                continue
            med = statistics.median(vals)
            split = [(r, float(x) > med) for r, x in have]
        else:
            split = [(r, bool(x)) for r, x in have]
        for o in OUTCOMES:
            yes = [r[o] for r, side in split if side and r.get(o) is not None]
            no = [r[o] for r, side in split if not side and r.get(o) is not None]
            if len(yes) < MIN_SIDE or len(no) < MIN_SIDE:
                continue
            a, b = statistics.mean(yes), statistics.mean(no)
            gap = GAP if o != "subs_per_1k" else 0.5        # half a subscriber per 1,000 views
            if abs(a - b) >= gap:
                out["found"].append({"feature": feat, "outcome": o, "yes": round(a, 3), "no": round(b, 3),
                                     "n_yes": len(yes), "n_no": len(no), "size": round(abs(a - b) / gap, 2)})
    out["found"].sort(key=lambda f: -f["size"])           # the clearest gaps first
    return out


def _fmt_out(o, x):
    from studio.analytics import share as pc
    return f"{x:.1f}" if o == "subs_per_1k" else pc(x)


def creative_lines(data=None):
    """Plain-words lines on creative choices vs real numbers ([] until there's enough to compare)."""
    data = data if data is not None else (db.get(KEY, {}) or {})
    c = data.get("creative") or {}
    if (c.get("n") or 0) < MIN_COMPARE:
        return [f"Creative choices vs real results: waiting for {MIN_COMPARE}+ measured Shorts "
                f"({c.get('n') or 0} so far), so nothing is compared yet."]
    if not c.get("found"):
        return [f"Creative choices vs real results ({c['n']} Shorts): no choice clearly went with better or worse "
                "numbers yet."]
    out = []
    for f in c["found"][:6]:
        better = f["yes"] > f["no"]
        out.append(f"- {FEATURES[f['feature']][0]}: {OUTCOME_NAMES[f['outcome']]} {_fmt_out(f['outcome'], f['yes'])} vs "
                   f"{_fmt_out(f['outcome'], f['no'])} ({f['n_yes']} vs {f['n_no']} Shorts, "
                   f"{'better' if better else 'worse'})")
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
    for f in ((data.get("creative") or {}).get("found") or [])[:2]:
        bits.append(f"{FEATURES[f['feature']][0]}: {OUTCOME_NAMES[f['outcome']]} {_fmt_out(f['outcome'], f['yes'])} "
                    f"vs {_fmt_out(f['outcome'], f['no'])} for the rest ({f['n_yes']} vs {f['n_no']} Shorts)")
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
    from studio.analytics import share as pc
    lines = [f"Typical Short here ({data['n']} measured): {pc(ch.get('stayed'))} didn't swipe away, "
             f"{pc(ch.get('hold_2s'))} still there at 2 seconds, {pc(ch.get('end_hold'))} watched to the end.", ""]
    for g in GROUPS:
        for key, s in sorted(((data.get("groups") or {}).get(g) or {}).items()):
            nums = ", ".join(f"{NAMES[p]} {pc(s[p]['mean'])}" for p in PARTS if s.get(p, {}).get("n"))
            if nums:
                n = max(s[p]["n"] for p in PARTS)
                lines.append(f"- {GROUP_NAMES[g]} {key}: {nums} ({n} Short{'s' if n != 1 else ''})")
    lines += [""] + creative_lines(data)
    a = advice()
    lines += ["", "(These show what went together with better numbers, not proof of what caused them.)"]
    lines += ["", "Told to the writer: " + a if a else
              f"Nothing told to the writer yet (needs {MIN_SHORTS}+ Shorts on each side and a {100 * GAP:.0f}-point gap)."]
    return "\n".join(lines) + "\n"
