"""Picture memory (Connor, 2026-12-14: "will the system learn from why the pictures were rejected so that it knows
better for the next time" - he said yes to building it). No Claude call, no cost.

Saving (always on, it only writes notes): every picture a check turns down is noted with its subject ("Saturn"),
the words it was drawn from and why, sorted into a kind: blurry, broken, wrong thing, not showing the key thing,
repeat, creepy, blank. The checks that note: the line-fit check, the sharp/match check, the failing-picture
replacer, the key-thing check, the repeat check and the final-cut review. When a final-cut review scores the Short
7+ and does not flag a scene, that scene's picture is noted as one that WORKED.

Using it (config "picture_memory": false until Connor OKs a sample; `--better-pictures` turns it on for one run):
  - a scene whose subject failed before gets the fixing words for that kind of failure in its picture words
    ("sharp focus, crisp fine detail" after blurry ones, "one single perfectly round sphere" after squashed planets)
  - a subject the AI got wrong (broken / wrong thing / blurry) in 2+ different Shorts goes to a real photo first
    (the scene's "real" name; if no real photo fits, it is painted as before)
  - a retake of a failing picture borrows the words of a picture of the same subject that worked before
  - the visual planner is told which subjects keep failing and how
`python -m studio picmemory` prints what has been learned.
"""
import re
import time
from collections import Counter

KEY = "picture_memory"
KEEP = 600               # newest notes kept
WINDOW_DAYS = 60
PHOTO_AFTER = 2          # different Shorts in which the AI got a subject wrong before it goes to a real photo
WORKED_SCORE = 7         # a final-cut review score this high counts unflagged scenes as worked

# kind -> (what the reason says, fixing words for the next picture, plain words for the planner and Connor)
KINDS = [
    ("creepy", r"creepy|uncanny|face|blood|gore", "pleasant, natural, wholesome", "looked creepy"),
    ("blank", r"blank|plain|empty|black|nothing to look at|grey|gray", "bright, filling the whole frame",
     "came out blank or dark"),
    ("blurry", r"blurr?y|soft|smear|painterly|low[- ]detail|sharp|crunchy", "sharp focus, crisp fine detail, photograph",
     "came out blurry or smeared"),
    ("broken", r"broken|glitch|deformed|distorted|melted|garbled|twisted|squashed|stretched|egg|fake|cartoon",
     "clean, whole, realistic, simple", "came out broken or fake-looking"),
    ("repeat", r"repeat|same (?:picture|image|photo|shot)|reused|identical", "", "repeated an earlier picture"),
    ("key", r"key thing|doesn'?t show|does not show|nothing (?:shows|illustrates)|only a caption|missing",
     "", "didn't show what the line is about"),
    ("setting", r"landscape|desert|dirt|hill|on the ground|highway|road|room|wrong (?:setting|place)",
     "in outer space, black starry sky", "put the thing in the wrong place (for example space shown as a landscape)"),
    ("wrong", r"off[- ]topic|unrelated|irrelevant|generic|wrong|fit|match|line", "", "showed the wrong thing"),
]
AI_WRONG = ("broken", "wrong", "blurry", "key", "setting")
ROUND = re.compile(r"\b(planet|moon|sun|earth|mars|jupiter|saturn|venus|mercury|neptune|uranus|pluto|sphere|ball|"
                   r"globe|star)\b", re.I)


def _cfg(key, default):
    try:
        from studio import config
        return config.general().get(key, default)
    except Exception:
        return default


def on():
    """Using what was learned (saving always happens)."""
    return _cfg("picture_memory", False) is True


def kind(reason):
    t = str(reason or "").lower()
    for name, rx, _fix, _say in KINDS:
        if re.search(rx, t):
            return name
    return "other"


def fix_words(kinds, subject=""):
    out = [fx for name, _rx, fx, _say in KINDS if name in kinds and fx]
    if "broken" in kinds and ROUND.search(subject):
        out.append("one single perfectly round sphere")
    return ", ".join(dict.fromkeys(", ".join(out).split(", "))) if out else ""


# Short 116 (2026-12-22): "the top of a towering cloud" was filed as "top of a" and "close detail of a cloud" as "detail
# of a". Later scenes, one of them the answer's elephants, then looked for real photos of "Top Of A" and "Detail Of A" at
# NASA, and got a crater, bare ground and old aircraft parts.
_PART = re.compile(r"^(?:(?:an?|the|one|our|extreme|very|close|closer|wide|upper|lower|far|flat|inner|outer)\s+)*"
                   r"(?:tops?|bottom|sides?|edges?|details?|parts?|sections?|pieces?|slices?|views?|close-?ups?|insides?|"
                   r"interior|surface|middle|center|centre|corner|base|rows?|pairs?|groups?|piles?|stacks?|patch|half)\s+of\b\s*",
                   re.I)
_LOOSE_END = {"a", "an", "the", "of", "on", "in", "at", "to", "with", "over", "under", "above", "below", "from", "by", "and",
              "or", "near", "into", "out", "high", "its", "his", "her", "as", "is", "that", "for"}


def core(subject):
    """What a picture's subject is about: "top of a white cloud" -> "white cloud", "table lamp on" -> "table lamp",
    "top of a" -> ""."""
    s, was = " ".join(str(subject or "").split()), None
    while s != was:
        was, s = s, _PART.sub("", s)
    words = s.split()
    while words and words[0].lower() in _LOOSE_END:
        words = words[1:]
    while words and words[-1].lower() in _LOOSE_END:
        words = words[:-1]
    return " ".join(words)


def subject_of(scene, line=""):
    """The picture's subject, short and lower case ("saturn", "table lamp")."""
    if not isinstance(scene, dict):
        return ""
    name = str(scene.get("real") or "").strip()
    if not name:
        try:
            from studio import art
            name = art.main_thing(_PART.sub("", art.subject(scene, line)))
        except Exception:
            name = str(scene.get("art") or "")
        name = core(name) or name                 # its own thing, not "the top of a"
    if not scene.get("real") or str(scene.get("real")).strip().lower() in _thing_keys():
        # "small white airliner", "white jet cruising" -> "airliner" (Connor's pick 2, 2026-12-18)
        thing = _thing(name if scene.get("real") else str(scene.get("art") or line or name)[:160])
        if thing:
            return thing
    words = re.sub(r"[^a-z '-]", " ", name.lower()).split()
    while words and words[0] in ("a", "an", "the", "one", "our"):
        words = words[1:]
    return " ".join(words[:3])


# Picture memory filed the jet of Shorts 103, 105 and 109 as five different subjects ("small white airliner", "white
# airliner high", "out an airliner"...), so "wrong in 2+ Shorts -> real photo first" never fired (Connor's pick 2,
# 2026-12-18). A subject that names a known thing is filed under that thing; old notes are read the same way.

def _thing(text):
    try:
        from studio import photofirst
        return photofirst.thing_of(text)
    except Exception:
        return ""


def _thing_keys():
    try:
        from studio import photofirst
        return photofirst.KEYS
    except Exception:
        return set()


def same_subject(a, b):
    """True when two saved subjects are the same thing ("white airliner high" and "airliner")."""
    a, b = str(a or ""), str(b or "")
    if a == b:
        return bool(a)
    ta, tb = _thing(a), _thing(b)
    return bool(ta) and ta == tb


# ---------- saving ----------

def _all():
    try:
        from studio import db
        v = db.get(KEY, [])
        return v if isinstance(v, list) else []
    except Exception:
        return []


def _save(notes):
    try:
        from studio import db
        db.put(KEY, notes[-KEEP:])
    except Exception:
        pass


def note_many(video_id, items, now=None):
    """items: [(scene dict, line, reason, outcome "failed"|"worked")]. Never raises."""
    try:
        notes, t = _all(), now or time.time()
        for sc, line, reason, outcome in items:
            subj = subject_of(sc, line)
            if not subj:
                continue
            notes.append({"t": t, "video": video_id, "subject": subj, "kind": kind(reason) if outcome == "failed"
                          else "worked", "why": str(reason or "")[:160], "words": str((sc or {}).get("art") or "")[:240],
                          "outcome": outcome})
        if items:
            _save(notes)
    except Exception:
        pass


def note(video_id, scene, line, reason, outcome="failed"):
    note_many(video_id, [(scene, line, reason, outcome)])


def _sc(scenes, lines, k):
    return (scenes[k] if 0 <= k < len(scenes) else {}), (lines[k] if 0 <= k < len(lines) else "")


def note_fit(video_id, scenes, lines, rep):
    """The line-fit check's report (1-based scene numbers)."""
    rep, items = rep or {}, []
    broken = {int(k): v for k, v in (rep.get("broken") or {}).items() if str(k).isdigit()}
    for k, why in broken.items():
        items.append((*_sc(scenes, lines, k - 1), f"broken: {why}", "failed"))
    for k in rep.get("retaken") or []:
        if k not in broken:
            items.append((*_sc(scenes, lines, int(k) - 1), "didn't fit its line", "failed"))
    for k in rep.get("plain") or []:
        items.append((*_sc(scenes, lines, int(k) - 1), "plain: no take fit", "failed"))
    note_many(video_id, items)


def note_harden(video_id, scenes, lines, rep):
    """The sharp/match check's report ({"failed": {scene: [reasons]}})."""
    items = []
    for k, why in ((rep or {}).get("failed") or {}).items():
        if str(k).isdigit():
            why = ", ".join(map(str, why)) if isinstance(why, (list, tuple)) else str(why)
            items.append((*_sc(scenes, lines, int(k) - 1), why, "failed"))
    note_many(video_id, items)


def note_review(video_id, fr, scenes, lines=()):
    """A final-cut review: flagged picture scenes failed; on a 7+ Short the others worked."""
    try:
        from studio import picfix
        n = len(scenes or [])
        bad = picfix.flagged(fr, n)
        where = picfix.frame_scenes(fr, n)
    except Exception:
        return
    lines = list(lines or [])
    items = [(*_sc(scenes, lines, k), why, "failed") for k, why in sorted(bad.items())]
    score = (fr or {}).get("score")
    if isinstance(score, (int, float)) and score >= WORKED_SCORE:
        items += [(*_sc(scenes, lines, k), "passed the final review", "worked")
                  for k in sorted(set(where.values())) if k not in bad]
    note_many(video_id, items)


# ---------- using ----------

def recent(now=None):
    since = (now or time.time()) - WINDOW_DAYS * 86400
    return [x for x in _all() if isinstance(x, dict) and float(x.get("t") or 0) >= since]


def _words(text):
    return {w for w in re.findall(r"[a-z]{3,}", str(text or "").lower()) if w not in STOP}


STOP = {"the", "and", "with", "its", "his", "her", "from", "into", "over", "under", "close", "view", "picture",
        "photo", "image", "giant", "huge", "tiny", "small", "big", "large", "space", "scene", "shot", "wide"}


def matches(subject, text):
    """A past subject applies to a scene when all its main words are in the scene's words ("saturn" in "a giant
    ringed Saturn over a city")."""
    sw = _words(core(subject))
    if bool(sw) and sw <= _words(text):
        return True
    thing = _thing(subject)
    try:
        from studio import photofirst
        return bool(thing) and thing in photofirst.things_in(text)
    except Exception:
        return False


def past(subject, now=None, video_id=None, text=None):
    """{"kinds": Counter of failures, "videos": Shorts the AI got it wrong in, "worked": [words]} for one subject
    (this Short's own notes left out). With text: every past subject whose words are in that text."""
    out = {"kinds": Counter(), "videos": set(), "worked": []}
    for x in recent(now):
        ok = matches(x.get("subject"), text) if text is not None else same_subject(x.get("subject"), subject)
        if not ok or (video_id is not None and x.get("video") == video_id):
            continue
        if x.get("outcome") == "worked":
            if x.get("words"):
                out["worked"].append(x["words"])
        else:
            out["kinds"][x.get("kind")] += 1
            if x.get("kind") in AI_WRONG:
                out["videos"].add(x.get("video"))
    return out


def worked_words(subject, now=None):
    """The words of the newest picture of this subject that passed the final review, or ""."""
    w = past(subject, now)["worked"]
    return w[-1][:200] if w else ""


def prepare(video_id, scenes, lines, now=None):
    """(scenes, notes) with what was learned applied (only when on()). Never raises."""
    if not on():
        return scenes, []
    out, notes = [], []
    for k, sc in enumerate(scenes):
        try:
            if not isinstance(sc, dict):
                out.append(sc)
                continue
            line = lines[k] if k < len(lines) else ""
            subj = subject_of(sc, line)
            p = past(subj, now, video_id, text=f"{sc.get('real') or ''} {sc.get('art') or ''}") if subj else None
            if not p or not p["kinds"]:
                out.append(sc)
                continue
            sc = dict(sc)
            fix = fix_words(set(p["kinds"]), subj)
            if fix and fix not in str(sc.get("art") or ""):
                sc["art"] = (str(sc.get("art") or "") + ", " + fix).strip(", ")[:300]
                notes.append(f"scene {k + 1} ({subj}): {fix}")
            if len(p["videos"]) >= PHOTO_AFTER and not sc.get("real") and not p["worked"]:
                name = _photo_name(subj, now, sc)
                if not name:                       # nothing a photo search would understand: it is painted
                    out.append(sc)
                    continue
                sc["real"] = name
                notes.append(f"scene {k + 1} ({subj}): real photo first (AI got it wrong in {len(p['videos'])} Shorts)")
            out.append(sc)
        except Exception:
            out.append(sc)
    return out, notes


def _photo_name(subj, now, sc):
    """The shortest past subject about this scene's own thing ("saturn"), as a photo search name, or ""."""
    names = sorted({core(x.get("subject")) for x in recent(now) if matches(x.get("subject"), subj)}, key=len)
    thing = _thing(subj) or next((_thing(n) for n in names if _thing(n)), "")
    if thing:
        return thing                      # a known thing: its own photo search (photofirst.find)
    return (names[0] if names else "").title()


def review_kinds(now=None, days=30):
    """Counter of kinds over the final-review picture problems already saved as lessons (before picture memory
    existed they were all filed as "other")."""
    out = Counter()
    try:
        from studio import db, picfix
        since = (now or time.time()) - days * 86400
        for r in db.q("SELECT detail FROM lessons WHERE detail LIKE 'final review:%' AND t>=?", since):
            d = str(r["detail"])
            if picfix.PICTURE.search(d) and not (picfix.TEXT_ONLY.search(d) and not re.search(
                    r"\b(picture|image|photo|visual)\b", d, re.I)):
                out[kind(d)] += 1
    except Exception:
        pass
    out.pop("other", None)
    return out


ADVICE = {
    "repeat": "never show the same picture twice: every scene gets its own picture, a new angle or distance",
    "key": "the picture must SHOW what the line says (the count, the comparison, the motion), not only a caption",
    "setting": "keep things in their real place: space things in black starry space, never on an Earth landscape",
    "wrong": "each picture shows exactly the thing the line names, nothing generic or off-topic",
    "blurry": "ask for simple, well-lit, sharp views; prefer real photos for real things",
    "broken": "avoid hard-to-draw machines and close-ups of hands or faces; prefer a real photo",
    "blank": "never a dark or empty frame; the subject fills the frame",
    "creepy": "no faces up close, nothing that looks like blood or gore",
}


def planner_advice(now=None, top=5):
    """Lines for the visual planner about subjects that keep failing ("" when nothing has)."""
    if not on():
        return ""
    by = {}
    for x in recent(now):
        if x.get("outcome") != "failed" or not x.get("subject"):
            continue
        by.setdefault(_thing(x["subject"]) or x["subject"], Counter())[x.get("kind")] += 1
    worst = sorted(by.items(), key=lambda kv: -sum(kv[1].values()))[:top]
    say = {name: s for name, _rx, _fx, s in KINDS}
    lines = []
    for subj, c in worst:
        if sum(c.values()) < 2:
            continue
        how = ", ".join(say.get(kd, "failed") for kd, _n in c.most_common(2))
        lines.append(f"Pictures of {subj} were turned down {sum(c.values())} times ({how}): use a real photo of it, "
                     f"or a simpler, wider, well-lit view with it whole and in focus.")
    for kd, n in review_kinds(now).most_common(4):
        if n >= 2 and kd in ADVICE:
            lines.append(f"Final reviews flagged {n} pictures that {say.get(kd, kd)}: {ADVICE[kd]}.")
    return ("Picture lessons from this channel's own rejected pictures:\n" + "\n".join(f"- {l}" for l in lines)
            if lines else "")


def summary(now=None):
    notes = recent(now)
    if not notes:
        return "No pictures have been turned down in the last 60 days, so nothing has been learned yet."
    failed = [x for x in notes if x.get("outcome") == "failed"]
    worked = [x for x in notes if x.get("outcome") == "worked"]
    kinds = Counter(x.get("kind") for x in failed)
    subj = Counter(_thing(x.get("subject")) or x.get("subject") for x in failed)
    say = {name: s for name, _rx, _fx, s in KINDS}
    out = [f"Last {WINDOW_DAYS} days: {len(failed)} picture(s) turned down, {len(worked)} noted as working.",
           "Why: " + ", ".join(f"{n} {say.get(kd, kd)}" for kd, n in kinds.most_common()) + "."]
    if subj:
        out.append("Most trouble: " + ", ".join(f"{s} ({n})" for s, n in subj.most_common(6)) + ".")
    photo = sorted(s for s in subj if len(past(s, now)["videos"]) >= PHOTO_AFTER)
    if photo:
        out.append("Goes to a real photo first next time: " + ", ".join(photo) + ".")
    out.append("Using it: " + ("on." if on() else "off (config \"picture_memory\"; --better-pictures for one run)."))
    return "\n".join(out)
