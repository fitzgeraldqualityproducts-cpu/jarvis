"""The studio's knowledge, written into Connor's Obsidian vault as linked notes, so the vault grows into one graph
(Connor, 2026-12-20: "i want obsidian to have every note so that it can grow and give our systems the most knowledge").

What it writes, under <vault>/HussUniversity/Knowledge (one note per thing, linked both ways):
  Studio brain.md        the hub: links to everything below, the weekly reports and Home
  Shorts/Short N.md      each Short: topic, script, sources, final review, what went wrong, pictures, results, vote
  Lessons/Lesson - X.md  each kind of mistake the checks stop (lessons.py): the advice the writer gets, every Short
  Pictures/Picture - X.md  each picture subject (picmemory.py): why it was turned down, words that worked, Shorts
  Topics/Topic - X.md    each pillar: its Shorts, best results
  Story/Story - X.md     each kind of story-check failure (storymemory.py): root causes, fixes, Shorts
and Jarvis/What Jarvis learned.md (the rules Jarvis's self-improvement has learned).

Every note has a Jarvis part between the <!-- jarvis:start --> / <!-- jarvis:end --> markers and a "My notes" part
below it that Jarvis never changes. Reading back (no extra Claude call, nothing stuffed in bulk):
  connor_notes("script", topic)    Connor's own words from the rules hub, the lessons and this topic's pillar note
  connor_notes("video", text)      Connor's own words on the picture subjects this Short's lines name
Each is cut to a few hundred characters and added to the writer's / visual planner's call that already happens.
Jarvis's own answers already search the vault (obsidian.context_for, at most 3 short notes).

Config "obsidian_graph": true (default) / false. Written at most every 6 hours as a background chore, and by
`python -m studio vault` (only writes notes; makes no Short and spends no Claude call). Only changed notes are
rewritten, so OneDrive isn't kept busy."""
import json
import re
import time
from collections import Counter, defaultdict

from studio import db

ROOT = ("HussUniversity", "Knowledge")
HUB = "Studio brain"
JARVIS = ("Jarvis", "What Jarvis learned")
EVERY = 6 * 3600
LAST_KEY = "obsidian_graph_t"
MAX_SHORTS = 300
MINE = "## My notes"
MINE_HINT = "_Write here. Jarvis never changes this part, and the studio reads it when it works on this._"
NOTES_MAX = 700          # characters of Connor's own notes per step


def on():
    try:
        from studio import config
        return config.general().get("obsidian_graph", True) is not False
    except Exception:
        return True


def _vault():
    from studio import obsidian
    return obsidian.vault()


def safe(name, n=80):
    """A file/link-safe note name (Windows and Obsidian links both)."""
    t = re.sub(r'[<>:"/\\|?*#^\[\]\x00-\x1f]', " ", str(name or "")).strip(" .")
    t = " ".join(t.split())[:n].strip(" .")
    return t or "Untitled"


def _cap(text):
    t = str(text or "").strip()
    return t[:1].upper() + t[1:]


def _short(text, n=220):
    t = " ".join(str(text or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def _day(t):
    try:
        return time.strftime("%Y-%m-%d", time.localtime(float(t)))
    except Exception:
        return "?"


def _meta(v):
    try:
        return json.loads(v["meta"] or "{}")
    except Exception:
        return {}


# ---------- names (the links) ----------

def short_name(vid):
    return f"Short {int(vid)}"


def lesson_name(cat):
    from studio import lessons
    return "Lesson - " + safe(_cap(lessons.name(cat)))


def picture_name(subject):
    from studio import picmemory
    return "Picture - " + safe(_cap(picmemory._thing(subject) or subject))


def topic_name(pillar):
    return "Topic - " + safe(_cap(pillar or "No pillar"))


def story_name(kind):
    return "Story - " + safe(_cap(str(kind or "other").replace("_", " ")))


def link(name, label=None):
    return f"[[{name}|{label}]]" if label else f"[[{name}]]"


# ---------- writing one note ----------

def _split(old):
    """(text before the Jarvis part, text after it) of an existing note."""
    from studio.obsidian import END, START
    if START in old and END in old:
        head, rest = old.split(START, 1)
        return head, rest.split(END, 1)[1]
    return "", ("\n\n" + old.strip() + "\n") if old.strip() else ""


def put(path, title, body):
    """Writes the Jarvis part of one note, keeping Connor's text. Returns True when the file changed."""
    from studio.obsidian import END, START
    old = path.read_text(encoding="utf-8", errors="ignore") if path.exists() else ""
    head, tail = _split(old)
    if not tail.strip():
        tail = f"\n\n{MINE}\n\n{MINE_HINT}\n"
    block = "\n".join([START, f"# {title}", "", body.strip("\n"), END])
    new = head + block + tail
    if new == old:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new, encoding="utf-8")
    return True


def mine(path):
    """Connor's own words in a note (outside the Jarvis part, minus the heading and hint)."""
    try:
        old = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""
    head, tail = _split(old)
    text = (head + "\n" + tail).replace(MINE, "").replace(MINE_HINT, "")
    text = re.sub(r"^---\n.*?\n---\n", "", text.strip() + "\n", flags=re.S)
    return "\n".join(l for l in text.strip().splitlines() if l.strip())


# ---------- gathering ----------

def _gather(now):
    vids = [dict(r) for r in db.q("SELECT * FROM videos ORDER BY id DESC LIMIT ?", MAX_SHORTS)]
    ids = ",".join(str(int(v["topic_id"])) for v in vids if v.get("topic_id")) or "0"
    topics = {r["id"]: dict(r) for r in db.q(f"SELECT id, title, pillar, kind FROM topics WHERE id IN ({ids})")}
    lessons = [dict(r) for r in db.q("SELECT * FROM lessons ORDER BY id DESC LIMIT 3000")]
    try:
        story = [dict(r) for r in db.q("SELECT * FROM narrative_failures ORDER BY id DESC LIMIT 1500")]
    except Exception:
        story = []
    try:
        from studio import picmemory
        pics = [x for x in picmemory._all() if isinstance(x, dict) and x.get("subject")]
    except Exception:
        pics = []
    try:
        from studio import taste
        votes = taste.votes()
    except Exception:
        votes = {}
    pub = {r["video_id"]: dict(r) for r in db.q("SELECT * FROM published")}
    idx = {}
    try:
        from studio import analytics
        idx = {r["video_id"]: r for r in analytics.index_all(now).values()}
    except Exception:
        pass
    return vids, topics, lessons, story, pics, votes, pub, idx


def _script(vid):
    row = db.one("SELECT * FROM scripts WHERE video_id=? ORDER BY (status='passed') DESC, version DESC LIMIT 1", vid)
    return dict(row) if row else None


def _sources(vid, topic_id):
    rows = db.q("SELECT claim, url, title FROM sources WHERE video_id=? OR (video_id IS NULL AND topic_id=? "
                "AND COALESCE(verdict,'')<>'off topic') ORDER BY id LIMIT 6", vid, topic_id or -1)
    return [dict(r) for r in rows]


# ---------- the notes ----------

def _short_note(v, t, ls, st, ps, vote, pub, mx):
    m = _meta(v)
    test = str(v.get("error") or "").startswith("TEST SHORT") or bool(m.get("test"))
    lines = ["#short" + (" #test-short" if test else ""), "",
             f"- Title: {_short(v.get('title') or (t or {}).get('title') or '(no title yet)', 120)}",
             f"- Made: {_day(v.get('created'))}, now {v.get('state') or '?'}" + (" (test, never uploaded)" if test else ""),
             f"- Topic: {link(topic_name((t or {}).get('pillar')))}" + (f", {t.get('kind')}" if t and t.get("kind") else "")
             + (f": {_short(t.get('title'), 120)}" if t and t.get("title") else "")]
    if v.get("duration"):
        lines.append(f"- Length: {float(v['duration']):.0f} s")
    if vote:
        lines.append(f"- Connor's vote: {'thumbs up' if vote > 0 else 'thumbs down'}")
    if pub and pub.get("youtube_id"):
        lines.append(f"- On YouTube: https://youtu.be/{pub['youtube_id']} ({pub.get('privacy') or '?'})")
    if mx and mx.get("index") is not None:
        lines.append(f"- Real results: index {mx['index']:.0f} (50 = this channel's typical Short), "
                     f"{int(mx.get('views') or 0):,} views")
    if v.get("error") and not test:
        lines.append(f"- Stopped because: {_short(v['error'], 200)}")
    sc = _script(v["id"])
    if sc:
        lines += ["", "## Script", "", f"Hook: {_short(sc.get('hook'), 200)}", ""]
        lines += [f"> {_short(x, 300)}" for x in str(sc.get("body") or "").splitlines() if x.strip()][:20]
    src = _sources(v["id"], v.get("topic_id"))
    if src:
        lines += ["", "## Sources", ""] + [f"- {_short(s['claim'], 140)} ({s['url']})" for s in src]
    fr = m.get("final_review") or {}
    if fr:
        lines += ["", f"## Final review: {fr.get('score', '?')}/10", ""]
        for p in [p for p in fr.get("problems") or [] if isinstance(p, dict)][:8]:
            lines.append(f"- {p.get('severity', '?')}: {_short(p.get('issue'), 200)}")
        imp = fr.get("improve") or {}
        for k in ("script", "pictures"):
            if imp.get(k):
                lines.append(f"- Next time ({k}): {_short(imp[k], 200)}")
    if ls:
        lines += ["", "## What the checks stopped", ""]
        for r in ls[:12]:
            lines.append(f"- {link(lesson_name(r['category']))}: {_short(r['detail'], 180)}")
    if st:
        lines += ["", "## Story checks", ""]
        for r in st[:8]:
            lines.append(f"- {link(story_name(r['kind']))}: {_short(r.get('sentence') or r.get('missing'), 160)}"
                         + (" (fixed)" if r.get("worked") == 1 else ""))
    if ps:
        lines += ["", "## Pictures", ""]
        for x in ps[:12]:
            what = "worked" if x.get("outcome") == "worked" else f"turned down ({x.get('kind')}): {_short(x.get('why'), 120)}"
            lines.append(f"- {link(picture_name(x['subject']))} {what}")
    lines += ["", f"Part of {link(HUB)}"]
    return "\n".join(lines)


def build(now=None):
    """Writes every note. Returns {"written": changed notes, "notes": all notes, "vault": path} or None."""
    v = _vault()
    if not v:
        return None
    now = now or time.time()
    from studio import lessons as L
    base = v.joinpath(*ROOT)
    vids, topics, lrows, srows, pics, votes, pub, idx = _gather(now)
    by_v_less, by_v_story, by_v_pic = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in lrows:
        by_v_less[r["video_id"]].append(r)
    for r in srows:
        by_v_story[r["video_id"]].append(r)
    for x in pics:
        by_v_pic[x.get("video")].append(x)
    written = total = 0

    def out(folder, name, body):
        nonlocal written, total
        total += 1
        written += put(base / folder / f"{name}.md" if folder else base / f"{name}.md", name, body)

    # Shorts
    by_pillar = defaultdict(list)
    for vd in vids:
        t = topics.get(vd.get("topic_id"))
        by_pillar[(t or {}).get("pillar")].append((vd, t))
        out("Shorts", short_name(vd["id"]), _short_note(vd, t, by_v_less.get(vd["id"], []), by_v_story.get(vd["id"], []),
                                                        by_v_pic.get(vd["id"], []), (votes.get(str(vd["id"])) or {}).get("v"),
                                                        pub.get(vd["id"]), idx.get(vd["id"])))
    known = {vd["id"] for vd in vids}

    def shorts_links(ids, n=40):
        ids = [i for i in dict.fromkeys(ids) if i in known][:n]
        return ", ".join(link(short_name(i)) for i in ids) or "none kept"

    # Lessons
    adv = {c: (a, text) for c, a, _rx, text in L.RULES}
    since = now - L.WINDOW_DAYS * 86400
    by_cat = defaultdict(list)
    for r in lrows:
        by_cat[r["category"] or "other"].append(r)
    for cat, rows in by_cat.items():
        recent = sum(1 for r in rows if (r["t"] or 0) >= since)
        area, text = adv.get(cat, ("", ""))
        body = ["#lesson", "", f"- Stopped work {len(rows)} time(s), {recent} in the last {L.WINDOW_DAYS} days"
                + (f" (stage: {area})" if area else "")]
        if text:
            body.append(f"- What the {'writer' if area == 'script' else area or 'studio'} is told: "
                        + text.replace("{n}", str(max(recent, 1))))
        body += ["", "## Latest examples", ""]
        body += [f"- {_day(r['t'])} {link(short_name(r['video_id'])) if r['video_id'] in known else ''} "
                 f"{_short(r['detail'], 200)}" for r in rows[:10]]
        body += ["", f"Shorts it hit: {shorts_links([r['video_id'] for r in rows])}", "", f"Part of {link(HUB)}"]
        out("Lessons", lesson_name(cat), "\n".join(body))

    # Pictures
    from studio import picmemory
    by_subj = defaultdict(list)
    for x in pics:
        by_subj[picture_name(x["subject"])].append(x)
    say = {name: s for name, _rx, _fx, s in picmemory.KINDS}
    for name, xs in by_subj.items():
        failed = [x for x in xs if x.get("outcome") == "failed"]
        worked = [x for x in xs if x.get("outcome") == "worked"]
        kinds = Counter(x.get("kind") for x in failed)
        body = ["#picture", "", f"- Turned down {len(failed)} time(s), worked {len(worked)} time(s)"]
        if kinds:
            body.append("- Why: " + ", ".join(f"{say.get(k, k)} {n}" for k, n in kinds.most_common()))
        if len({x.get('video') for x in failed}) >= picmemory.PHOTO_AFTER:
            body.append("- Next time: a real photo first (the AI got it wrong in 2+ Shorts)")
        if worked:
            body += ["", "## Picture words that worked", ""] + [f"- {_short(x.get('words'), 200)}" for x in worked[-4:]]
        if failed:
            body += ["", "## Turned down", ""] + [f"- {_short(x.get('why'), 160)} (words: {_short(x.get('words'), 120)})"
                                                  for x in failed[-6:]]
        body += ["", f"Shorts: {shorts_links([x.get('video') for x in reversed(xs)])}", "", f"Part of {link(HUB)}"]
        out("Pictures", name, "\n".join(body))

    # Story checks
    by_kind = defaultdict(list)
    for r in srows:
        by_kind[r["kind"]].append(r)
    for kind, rows in by_kind.items():
        fixed = sum(1 for r in rows if r.get("worked") == 1)
        notfixed = sum(1 for r in rows if r.get("worked") == 0)
        body = ["#story-check", "", f"- Failed {len(rows)} time(s); the rewrite fixed it {fixed}, didn't {notfixed}"]
        roots = Counter(r["root_cause"] for r in rows if r.get("root_cause"))
        if roots:
            body.append("- Root causes: " + "; ".join(f"{_short(k, 80)} ({n})" for k, n in roots.most_common(4)))
        fixes = [r["fix"] for r in rows if r.get("fix")]
        if fixes:
            body += ["", "## Rules that prevent it", ""] + [f"- {_short(f, 200)}" for f in list(dict.fromkeys(fixes))[:5]]
        body += ["", "## Latest", ""] + [f"- {link(short_name(r['video_id'])) if r['video_id'] in known else ''} "
                                         f"\"{_short(r.get('sentence'), 140)}\": {_short(r.get('missing'), 140)}"
                                         for r in rows[:6]]
        body += ["", f"Part of {link(HUB)}"]
        out("Story", story_name(kind), "\n".join(body))

    # Topics (pillars)
    for pillar, items in by_pillar.items():
        res = [(idx[vd["id"]]["index"], vd["id"]) for vd, _t in items if vd["id"] in idx and idx[vd["id"]].get("index") is not None]
        body = ["#topic", "", f"- Shorts made: {len(items)}"]
        if res:
            res.sort(reverse=True)
            body.append(f"- Best real result: {link(short_name(res[0][1]))} (index {res[0][0]:.0f}); "
                        f"average index {sum(r for r, _ in res) / len(res):.0f} over {len(res)} measured")
        body += ["", "## Shorts", ""] + [f"- {link(short_name(vd['id']))} {_short((t or {}).get('title') or vd.get('title'), 100)}"
                                         for vd, t in items[:60]]
        body += ["", f"Part of {link(HUB)}"]
        out("Topics", topic_name(pillar), "\n".join(body))

    # Jarvis's learned rules
    try:
        import learn
        rules = learn.rules()
    except Exception:
        rules = None
    if rules is not None:
        p = v.joinpath(*JARVIS[:-1]) / f"{JARVIS[-1]}.md"
        total += 1
        written += put(p, JARVIS[-1], "\n".join(
            ["#jarvis", "", "Rules Jarvis has learned about how you like things (he follows them in every answer):", ""]
            + ([f"- {r}" for r in rules] or ["- None yet."]) + ["", "What he knows about you: [[About Connor]]",
                                                                f"The studio's brain: {link(HUB)}", "", "Back to [[Home]]"]))

    # the hub
    hub = ["#studio-brain", "",
           "Everything the YouTube studio has learned, as linked notes. Jarvis rewrites the lists; write your own "
           "notes under \"My notes\" here or in any note below, and the studio reads them when it writes scripts "
           "(rules, lessons, topics) and plans pictures (picture notes).", "",
           "Back to [[Home]] · [[About Connor]] · " + link("/".join(JARVIS), JARVIS[-1]), "",
           "## Lessons (what the checks stop)", ""]
    hub += [f"- {link(lesson_name(c))} ({len(r)})" for c, r in sorted(by_cat.items(), key=lambda kv: -len(kv[1]))] or ["- None yet."]
    hub += ["", "## Story checks", ""]
    hub += [f"- {link(story_name(k))} ({len(r)})" for k, r in sorted(by_kind.items(), key=lambda kv: -len(kv[1]))] or ["- None yet."]
    hub += ["", "## Picture subjects", ""]
    hub += [f"- {link(n)} ({len(xs)})" for n, xs in sorted(by_subj.items(), key=lambda kv: -len(kv[1]))[:150]] or ["- None yet."]
    hub += ["", "## Topics", ""] + [f"- {link(topic_name(p))} ({len(i)})" for p, i in sorted(
        by_pillar.items(), key=lambda kv: -len(kv[1]))] or ["- None yet."]
    hub += ["", "## Newest Shorts", ""] + [f"- {link(short_name(vd['id']))} {_short(vd.get('title'), 80)}" for vd in vids[:40]]
    total += 1
    written += put(base / f"{HUB}.md", HUB, "\n".join(hub))
    try:
        from studio import obsidian
        obsidian.home(v)
    except Exception:
        pass
    db.put(LAST_KEY, now)
    return {"written": written, "notes": total, "vault": str(base)}


def maybe_run(now=None):
    """Background chore: rebuilds the notes at most every 6 hours."""
    now = now or time.time()
    if not on() or now - float(db.get(LAST_KEY) or 0) < EVERY:
        return None
    return build(now)


# ---------- reading Connor's notes back ----------

def _words(text):
    return set(re.findall(r"[a-z]{3,}", str(text or "").lower()))


def connor_notes(stage, about=None):
    """Connor's own notes for one step, or "". stage "script": the hub, the lesson notes and the topic's pillar note
    (about = the topic dict). stage "video": the picture notes whose subject the lines name (about = the lines' text).
    Cut to NOTES_MAX characters; never raises."""
    try:
        if not on():
            return ""
        v = _vault()
        if not v:
            return ""
        base = v.joinpath(*ROOT)
        got = []
        if stage == "script":
            paths = [base / f"{HUB}.md"]
            if isinstance(about, dict) and about.get("pillar"):
                paths.append(base / "Topics" / f"{topic_name(about['pillar'])}.md")
            folder = base / "Lessons"
            if folder.is_dir():
                paths += sorted(folder.glob("*.md"))
        else:
            words = _words(about)
            folder = base / "Pictures"
            paths = []
            for p in (sorted(folder.glob("*.md")) if folder.is_dir() else []):
                subj = _words(p.stem.split(" - ", 1)[-1])
                if subj and subj <= words:
                    paths.append(p)
        for p in paths:
            t = mine(p)
            if t:
                got.append(f"{p.stem}: {' '.join(t.split())}")
        text = "\n".join(f"- {g}" for g in got)
        if not text:
            return ""
        if len(text) > NOTES_MAX:
            text = text[: NOTES_MAX - 1].rsplit(" ", 1)[0] + "…"
        return "Connor's own notes (follow them):\n" + text
    except Exception:
        return ""
