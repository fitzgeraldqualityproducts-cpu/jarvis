"""Mistake-proof pictures (Connor, 2026-12-14: "make the visuals work perfectly every time with no mistakes"; he
picked fixes 1-5). No checker can promise zero mistakes; these make a bad picture very unlikely to reach him.

  1  Fix, then check again: after the final-cut review, every scene it flags for a PICTURE problem (off-topic, soft,
     glitched, repeated, not showing what is said) is redone and the Short is rendered and reviewed once more
     (config "review_repair": rounds, default 1; 0 = off). The redo costs no Claude call; the second stills check
     and review cost 1-2 calls, and only when something was flagged.
  2  No failing picture is kept: a picture still broken or soft after its retakes is replaced (a new take with
     fresh seeds, else a closer crop of the best picture of the same thing), never shown as it is
     (config "keep_failing": false).
  3  No repeats: no two scenes show the same picture (a perceptual fingerprint); a repeat is shown from another
     part and distance of the picture (the ending that keeps the peak's picture on purpose is left alone).
     (config "picture_repeats": "fix" | "off").
  4  The line's key thing must be visible: the storyboard says what each shot "shows" ("light racing around
     Earth"); a picture OpenCLIP matches no better with that than with its bare subject ("Earth") is retaken with
     the key thing in its words; the better of the two is kept (config "key_check": true).
  5  `python -m studio checkcal`: every check run on the pictures the final-cut reviews of earlier test Shorts
     flagged (and the ones they passed), with how many each check catches at today's settings and the settings
     that would catch the most. Nothing is changed; the suggested settings are only printed. No Claude call.
"""
import json
import re
from pathlib import Path

# a final-review problem about the PICTURE (redoing the picture can fix it), not the captions, voice or script
PICTURE = re.compile(r"\b(picture|image|photo|visual|shows?|shown|showing|planet|moon|earth|blurr?y|soft|smear\w*|"
                     r"painterly|glitch\w*|deformed|distorted|melted|garbled|off[- ]topic|unrelated|irrelevant|generic|"
                     r"wrong|same (?:picture|image|photo|shot)|repeat\w*|reused|static|still|black|blank|empty|dark|"
                     r"egg|squashed|twisted|creepy|fake|cartoon|scene|background|nothing (?:shows|illustrates)|logos?|brand|"
                     r"unrealistic|impossible|real \w+ (?:doesn'?t|don'?t|can'?t|couldn'?t|wouldn'?t|never))\b", re.I)
# fix 4 (master upgrade, 2026-12-17): "The caption box covers the chip" (video 101 frames 1-2). The caption sits at
# 66-70% of the height, so the picture's main thing is moved up out of its way.
COVERED = re.compile(r"\bcaptions?(?: box| text| band)?\s+(?:\w+\s+){0,2}(?:covers?|covering|sits? (?:on|over|across)|"
                     r"hides?|hiding|blocks?|blocking|overlaps?|overlapping|obscures?|obscuring)\b", re.I)
COVERED_TAG = "COVERED: "
LIFT_TO = 0.42           # where the picture's busiest part is moved to (share of the height from the top)
LIFT_FROM = 0.5          # a picture whose busiest part is above this is left alone
LIFT_MAX = 0.25          # at most this much of the picture's top is cut (then it is enlarged back)
TEXT_ONLY = re.compile(r"\b(caption|subtitle|spelling|typo|font|voice|narrat\w*|audio|music|sound|script|"
                       r"title|cta|call to action|pacing|too long|too short)\b", re.I)
MAX_ROUNDS = 1
MINOR_BELOW = 7          # a review score under this redoes minor picture problems too
FP_SAME = 6               # fingerprints this close (of 64 bits) are the same picture
KEY_MARGIN = 0.0          # the key-thing words must match at least this much better than the bare subject
REDO_TAKES = 2


def _cfg(key, default):
    try:
        from studio import config
        return config.general().get(key, default)
    except Exception:
        return default


def _art():
    from studio import art
    return art


def rounds():
    try:
        return max(0, int(_cfg("review_repair", MAX_ROUNDS)))
    except (TypeError, ValueError):
        return MAX_ROUNDS


def keep_failing():
    return _cfg("keep_failing", False) is True


def repeats_on():
    return str(_cfg("picture_repeats", "fix")).lower() != "off"


def key_on():
    return _cfg("key_check", True) is not False


# ---------- 1: which scenes the final review flagged ----------

def frame_scenes(fr, n_scenes):
    """{frame number (1-based): scene index} for a final review (the first frame is scene 0)."""
    m = (fr or {}).get("frame_lines")
    if not isinstance(m, list):
        return {}
    return {i + 1: (0 if k is None else int(k)) for i, k in enumerate(m)
            if (k is None or 0 <= int(k) < n_scenes)}


# What the labelled final review calls a problem (finalreview.KINDS), and which of those a new picture fixes. A review without
# labels still goes by the words in PICTURE, which missed "stretched and doubled, with two sets of wings" (2026-12-22).
REDO_KINDS = ("broken", "wrong", "weak", "repeat")


def _is_picture(p, issue):
    if p.get("kind"):
        return p["kind"] in REDO_KINDS
    return bool(PICTURE.search(issue)) and not (TEXT_ONLY.search(issue) and not re.search(
        r"\b(picture|image|photo|visual)\b", issue, re.I))


def flagged(fr, n_scenes):
    """{scene index: issue} for the picture problems a final review found (major and minor)."""
    out = {}
    where = frame_scenes(fr, n_scenes)
    for p in (fr or {}).get("problems") or []:
        issue = str(p.get("issue") or "")
        f = p.get("frame")
        covered = bool(COVERED.search(issue))
        if f not in where or not covered and not _is_picture(p, issue):
            continue
        if p.get("kind") == "broken" and not BROKEN.search(issue[:160]):
            issue = "broken: " + issue            # so the redo asks for a whole, clean one and drops the reference it copied
        if covered and not issue.startswith(COVERED_TAG):
            issue = COVERED_TAG + issue
        k = where[f]
        if k in out and issue.startswith(COVERED_TAG) and not out[k].startswith(COVERED_TAG):
            issue, out[k] = out[k], COVERED_TAG + out[k]       # the tag stays in front
        out[k] = (out[k] + "; " if k in out else "") + issue[:160]
    return out


def covered_only(issue):
    """True when the review's only complaint about this scene is the caption sitting on its main thing."""
    rest = COVERED.sub(" ", str(issue or "")[len(COVERED_TAG):] if str(issue or "").startswith(COVERED_TAG) else str(issue or ""))
    return str(issue or "").startswith(COVERED_TAG) and not re.search(
        r"\b(blurr?y|soft|smear\w*|glitch\w*|deformed|distorted|melted|garbled|off[- ]topic|unrelated|irrelevant|generic|"
        r"wrong|repeat\w*|reused|black|blank|empty|fake|cartoon|logos?|brand|doesn'?t (?:show|match|look)|abstract|"
        r"mismatch\w*)\b", rest, re.I)


def busy_center(path):
    """Where the picture's detail sits, as a share of its height from the top (0-1), or None."""
    try:
        import numpy as np
        from PIL import Image
        with Image.open(path) as im:
            g = np.asarray(im.convert("L").resize((108, 192)), dtype=np.float32)
        e = np.abs(np.diff(g, axis=0))[:, :-1] + np.abs(np.diff(g, axis=1))[:-1, :]
        rows = e.sum(axis=1)
        if rows.sum() <= 0:
            return None
        return float((rows * (np.arange(len(rows)) + 0.5)).sum() / rows.sum() / len(rows))
    except Exception:
        return None


def lift(path, out=None):
    """The picture with its busiest part moved up to LIFT_TO, out of the caption band: the top is cut (at most
    LIFT_MAX) and the rest enlarged back to the same size, cut evenly at the sides. Returns the new path, or None
    when it is already high enough or can't be read."""
    c = busy_center(path)
    if c is None or c <= LIFT_FROM:
        return None
    t = min(LIFT_MAX, max(0.0, (c - LIFT_TO) / (1 - LIFT_TO)))
    if t < 0.03:
        return None
    try:
        from PIL import Image
        with Image.open(path) as im:
            w, h = im.size
            keep = 1 - t
            left = int(round(w * t / 2))
            box = (left, int(round(h * t)), left + int(round(w * keep)), h)
            res = im.convert("RGB").crop(box).resize((w, h), Image.LANCZOS)
            dst = Path(out) if out else Path(path).with_name(Path(path).stem + "_lifted.png")
            res.save(dst)
            return dst
    except Exception:
        return None


def lift_on():
    """Config "lift_pictures" (on): drawn pictures get their main thing moved above the captions before the render."""
    return bool(_cfg("lift_pictures", True))


def lift_clear(raws, photos, used):
    """Weekly failure review, 2026-12-27 (fix 2): every drawn picture whose busiest part sits low, where the captions
    go, gets it moved up (lift) BEFORE the render. Until now this only ran in a redo round after the final review had
    said "the caption covers it" (Shorts 116, 119, 127, 132, 133, 134). Real photos keep their own framing, and the
    hook's picture is left alone (its question box is at the top). 0 Claude calls. Returns the scenes lifted (1-based)."""
    if not lift_on():
        return []
    done = []
    for k in sorted(raws):
        if k == 0 or k in (photos or {}):
            continue
        got = lift(raws[k])
        if got:
            raws[k] = got
            done.append(k + 1)
    if done:
        used["lifted"] = f"scene(s) {done}: the main thing moved above the captions"
    return done


def request(video_id, fr):
    """Asks the next render to redo the scenes the final review flagged. True when a redo round was set up (rounds
    left and something to redo); then the Short should be rendered and checked again."""
    from studio import db, picmemory
    v = db.video(video_id)
    meta = json.loads(v["meta"] or "{}")
    picmemory.note_review(video_id, fr, meta.get("scenes") or [], meta.get("lines") or [])
    done = int(meta.get("redo_round") or 0)
    n = len(meta.get("scenes") or [])
    if remember_cut(video_id, fr):
        meta = json.loads(db.video(video_id)["meta"] or "{}")     # now with the kept cut in it
    if done and not _helped(meta, fr):
        # Shorts 107, 109, 110 (2026-12-18/19): the round before didn't raise the score (110 went 6 -> 5, 107
        # 5 -> 5 -> 4), so another round would only spend a re-render and 2-4 calls; the best cut is kept instead
        return False
    if done >= rounds():
        return _opening_round(video_id, fr, _peak_round(video_id, fr, meta, n, done))
    want = flagged(fr, n)
    major = flagged(dict(fr or {}, problems=[p for p in (fr or {}).get("problems") or [] if p.get("severity") == "major"]), n)
    score = (fr or {}).get("score")
    # a major picture problem always gets a round; minor ones only on a weak Short (score under MINOR_BELOW), so a
    # good Short with a small note doesn't spend the extra Claude calls
    if not want or not (major or (isinstance(score, (int, float)) and score < MINOR_BELOW)):
        return _opening_round(video_id, fr, False)
    redo = {str(k): issue for k, issue in sorted(want.items())}
    hist = list(meta.get("redo_history") or []) + [{"round": done + 1, "scenes": [k + 1 for k in sorted(want)],
                                                    "score": (fr or {}).get("score")}]
    db.set_video(video_id, meta=json.dumps(dict(meta, redo=redo, redo_round=done + 1, redo_history=hist)))
    return _opening_round(video_id, fr, True)


# ---------- keep the best cut (Connor's pick 2, 2026-12-19) ----------
# Every redo round re-renders the whole Short, and the latest cut always went out: Short 110 scored 6/10, was
# redone, scored 5/10 and the 5 was posted; Short 107 went 5, 5, then 4 and was binned although its first cut
# passed. Now each reviewed cut that beats the best so far is copied aside (videos/<id>/best/), a round that didn't
# raise the score ends the rounds, and when the last cut scored lower the best one is put back. The final-cut review
# of a put-back cut is read from its cache (finalreview.review), so putting it back costs no Claude call.
BEST_DIR = "best"
BEST_FILES = ("cover.jpg", "cover-b.jpg", "thumb.jpg", "reviewed_pictures.json")     # the last: studio/keptpics.py


def _score(fr):
    s = (fr or {}).get("score")
    return float(s) if isinstance(s, (int, float)) else None


def _helped(meta, fr):
    """Did the last redo round raise the final review's score? (True when unknown.)"""
    hist = meta.get("redo_history") or []
    before, now = (_score(hist[-1]) if hist else None), _score(fr)
    if before is not None and now == before and hist[-1].get("hook") is not None:       # a better opening counts too
        return _hook(fr) - float(hist[-1]["hook"]) >= HOOK_GAIN
    return before is None or now is None or now > before


def _majors(fr):
    m = (fr or {}).get("major")
    if isinstance(m, (int, float)):
        return int(m)
    return sum(isinstance(p, dict) and p.get("severity") == "major" for p in (fr or {}).get("problems") or [])


def _rank(fr):
    """How good a reviewed cut is, higher first: its score, then fewer major problems. Short 127 (2026-12-22): two cuts
    both scored 6, and the one with a major problem was kept over the redone one that had none."""
    s = _score(fr)
    return None if s is None else (s, -_majors(fr))


def keep_best_on():
    return _cfg("keep_best_cut", True) is not False


def remember_cut(video_id, fr):
    """Copies the current cut aside when its review score beats the best kept so far. Never raises."""
    if not keep_best_on():
        return False
    try:
        import shutil
        from studio import db
        v = db.video(video_id)
        meta = json.loads(v["meta"] or "{}")
        score, best = _score(fr), meta.get("best_cut") or {}
        if score is None or not v.get("path") or not Path(v["path"]).is_file():
            return False
        if best and _score(best) is not None and not _beats(meta, fr, best):
            return False
        src = Path(v["path"])
        folder = src.parent / BEST_DIR
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, folder / src.name)
        for f in BEST_FILES:
            if (src.parent / f).is_file():
                shutil.copy2(src.parent / f, folder / f)
        meta["best_cut"] = {"score": score, "round": int(meta.get("redo_round") or 0), "path": str(folder / src.name),
                            "render": meta.get("render"), "final_review": fr, "assets": _asset_rows(video_id),
                            "plan": {k: meta[k] for k in CUT_PLAN if k in meta}}
        db.set_video(video_id, meta=json.dumps(meta))
        return True
    except Exception:
        return False


# Short 136 (2026-12-23): the first cut went back in, but the plan and the picture check beside it were the discarded
# round's, so the quality checks after it read the wrong scenes. A kept cut keeps its own.
CUT_PLAN = ("scenes", "storyboard", "stills_check")

ASSET_COLS = ("kind", "path", "origin", "source_url", "license", "attribution", "sha256", "created")


def _asset_rows(video_id):
    """The video's asset rows (pictures, photos, music...) as plain dicts, or None if they can't be read."""
    try:
        from studio import db
        return [{c: r[c] for c in ASSET_COLS} for r in db.q("SELECT * FROM assets WHERE video_id=? AND kind != "
                                                            "'cover' ORDER BY id", video_id)]
    except Exception:
        return None


def _put_asset_rows(video_id, rows):
    """Short 113 (2026-12-20): the kept first cut was put back, but the asset list (where the description's photo
    credits come from) still named the discarded second render's pictures. The kept cut's own list goes back too."""
    if not isinstance(rows, list):
        return
    from studio import db
    db.run("DELETE FROM assets WHERE video_id=? AND kind != 'cover'", video_id)
    for r in rows:
        if isinstance(r, dict):
            db.insert(f"INSERT INTO assets(video_id, {', '.join(ASSET_COLS)}) VALUES(?{', ?' * len(ASSET_COLS)})",
                      video_id, *[r.get(c) for c in ASSET_COLS])


def _best_rank(best):
    """_rank of a kept cut (its score is kept beside its review)."""
    return (_score(best), -_majors(best.get("final_review")))


def _beats(meta, fr, best):
    """Is this cut better than the kept one? By score and major problems (_rank); after a round for it, also a cut
    without a broken picture over one that has one, and on a tie a clearly better opening picture."""
    if meta.get("broken_round"):
        from studio import script, strictness
        was, now = (bool(script.broken_issues(x)) for x in (best.get("final_review"), fr))
        if was != now and (_score(fr) or 0) >= strictness.LOOSE_REVIEW_MIN:
            return was
    a, b = _rank(fr), _best_rank(best)
    if a == b and meta.get("opening_round"):
        return _hook(fr) - _hook(best.get("final_review")) >= HOOK_GAIN
    return a > b


def restore_best(video_id):
    """When the latest cut scored lower than the best kept cut, puts the best one back (file, cover, render notes,
    review). True when it did: then QA should run again on it. Never raises."""
    if not keep_best_on():
        return False
    try:
        import shutil
        from studio import db
        v = db.video(video_id)
        meta = json.loads(v["meta"] or "{}")
        best, last = meta.get("best_cut") or {}, meta.get("final_review")
        now = _score(last)
        bp = Path(best.get("path") or "")
        if not best or _score(best) is None or now is None or _beats(meta, last, best) or not bp.is_file() \
                or not v.get("path"):
            return False
        # a tie, also in major problems (Short 115, 2026-12-20: 5 vs 5), keeps the earlier cut: the redo didn't help, and redrawn pictures
        # can bring new damage the score didn't separate; when the best IS the cut in place there is nothing to do
        import filecmp
        dst = Path(v["path"])
        if dst.is_file() and filecmp.cmp(bp, dst, shallow=False):
            return False
        shutil.copy2(bp, dst)
        for f in BEST_FILES:
            if (bp.parent / f).is_file():
                shutil.copy2(bp.parent / f, dst.parent / f)
        meta["render"] = best.get("render") or meta.get("render")
        meta["final_review"] = best.get("final_review")
        if isinstance(best.get("plan"), dict):           # none in a cut kept before this was saved
            for k in CUT_PLAN:
                meta.pop(k, None)
            meta.update(best["plan"])
        _put_asset_rows(video_id, best.get("assets"))
        meta["kept_best"] = (f"kept the cut from {'the first render' if not best.get('round') else 'round ' + str(best['round'])}"
                             f" ({_score(best):g}/10) over the last one ({now:g}/10)")
        db.set_video(video_id, meta=json.dumps(meta))
        return True
    except Exception:
        return False


# ---------- master upgrade fix 2: one more try at a weak big-reveal picture ----------
# Video 101 (2026-12-17) went out with its peak picture at 3/10 after its one redo round: a castle for "887 years".
# The pass mark is untouched (strictness "loose": a final review of 5/10 passes); the peak scene just gets one more
# redo, worded from what the narrator says there, when the review still calls the peak picture weak.
PEAK_WEAK = 4            # the final review's "peak_visual" at or under this
PEAK_TAG = "PEAK: "


def peak_on():
    return _cfg("peak_repair", True) is not False


def peak_scene(video_id, n):
    """Index of the payoff scene (the script's last "payoff" line), else the scene before the last; None if unknown."""
    try:
        from studio import script
        row = script.latest(video_id, "passed")
        lines = json.loads(row["structure"] or "{}").get("lines") or [] if row else []
        k = max((i for i, ln in enumerate(lines) if isinstance(ln, dict) and ln.get("beat") == "payoff"), default=None)
        if k is None and lines and n >= 3:
            k = n - 2
        return k if k is not None and 0 <= k < n else None
    except Exception:
        return None


def _peak_round(video_id, fr, meta, n, done):
    """The extra round (fix 2): only once, only for the peak scene, only while the review calls its picture weak."""
    from studio import db
    if not peak_on() or meta.get("peak_round"):
        return False
    pv = (fr or {}).get("peak_visual")
    k = peak_scene(video_id, n)
    if k is None:
        return False
    major = flagged(dict(fr or {}, problems=[p for p in (fr or {}).get("problems") or [] if p.get("severity") == "major"]), n)
    if not (isinstance(pv, (int, float)) and pv <= PEAK_WEAK) and k not in major:
        return False
    why = str((fr or {}).get("peak_why") or major.get(k) or "the big reveal's picture is weak")[:200]
    hist = list(meta.get("redo_history") or []) + [{"round": done + 1, "scenes": [k + 1], "score": (fr or {}).get("score"),
                                                    "peak": pv}]
    db.set_video(video_id, meta=json.dumps(dict(meta, redo={str(k): PEAK_TAG + why}, redo_round=done + 1,
                                                peak_round=True, redo_history=hist)))
    return True


# ---------- a weak opening gets one more picture (Connor's pick, 2026-12-28) ----------
# About 7 in 10 viewers swipe away in the first seconds, and Short 137 was in line with an opening the review gave 4/10
# ("a calm, ordinary forest-road picture"). The review now also says which picture would stop a thumb there, and the
# first scene is drawn again from that, once per Short, in the same round as any other picture. The pass mark is
# unchanged, and a cut that comes out worse isn't kept.
OPENING_TAG = "OPENING: "
OPENING_WEAK = 5         # "visual_hook" at or under this when the review also says it wouldn't stop a scroller...
OPENING_POOR = 4         # ...or at or under this whatever it says
HOOK_GAIN = 2            # points a new opening must gain to win a tie: less is the review's own wobble


def _hook(fr):
    h = (fr or {}).get("visual_hook")
    return float(h) if isinstance(h, (int, float)) else 0.0


def weak_opening(fr):
    h = (fr or {}).get("visual_hook")
    if not isinstance(h, (int, float)) or _cfg("opening_repair", True) is False:
        return False
    return h <= OPENING_POOR or (h <= OPENING_WEAK and ((fr or {}).get("phone") or {}).get("stops_scroll") is False)


def _opening_round(video_id, fr, asked):
    """Adds the first scene to the round just asked for (asked), or asks for one of its own. Returns whether there is
    a round."""
    from studio import db
    meta = json.loads(db.video(video_id)["meta"] or "{}")
    if meta.get("opening_round") or not weak_opening(fr) or not meta.get("scenes"):
        return asked
    redo = dict(meta.get("redo") or {}) if asked else {}
    redo["0"] = OPENING_TAG + str(fr.get("opening_picture") or "")[:150]
    hist = list(meta.get("redo_history") or [])
    if asked:
        hist[-1] = dict(hist[-1], scenes=sorted(set(hist[-1].get("scenes") or []) | {1}), hook=_hook(fr))
    else:
        meta["redo_round"] = int(meta.get("redo_round") or 0) + 1
        hist.append({"round": meta["redo_round"], "scenes": [1], "score": fr.get("score"), "hook": _hook(fr)})
    db.set_video(video_id, meta=json.dumps(dict(meta, redo=redo, redo_history=hist, opening_round=True)))
    return True


def redo_plan(scene, line, issue):
    """(scene to draw from, what was wrong) for a PEAK or OPENING redo, else None. The planner's own description of the
    picture is left out: it would win over the new words."""
    sc = {k: v for k, v in scene.items() if k != "picture"} if isinstance(scene, dict) else {}
    if issue.startswith(PEAK_TAG):
        return dict(sc, art=peak_words(sc, line)), issue[len(PEAK_TAG):]
    if issue.startswith(OPENING_TAG):
        words = issue[len(OPENING_TAG):].strip()
        if words:                                 # another picture altogether: the old one's fixed looks don't apply
            return dict({k: v for k, v in sc.items() if k not in ("look", "things", "setting", "real")}, art=words), ""
        return dict(sc, art=peak_words(sc, line)), ""
    return None


# ---------- a finished Short held for a broken picture (Connor's pick, 2026-12-28) ----------

def broken_request(video_id):
    """Asks for the broken pictures of a finished Short to be made again, once. False when that was already done."""
    from studio import db, script
    meta = json.loads(db.video(video_id)["meta"] or "{}")
    fr = meta.get("final_review") or {}
    if meta.get("broken_round"):
        return False
    bad = [dict(p, kind="broken") for p in fr.get("problems") or [] if script.broken_issues({"problems": [p]})]
    want = flagged(dict(fr, problems=bad), len(meta.get("scenes") or []))
    if not want:
        return False
    done = int(meta.get("redo_round") or 0)
    hist = list(meta.get("redo_history") or []) + [{"round": done + 1, "scenes": [k + 1 for k in sorted(want)],
                                                    "score": fr.get("score"), "broken": True}]
    db.set_video(video_id, meta=json.dumps(dict(meta, redo={str(k): v for k, v in sorted(want.items())},
                                                redo_round=done + 1, redo_history=hist, broken_round=True)))
    return True


# ---------- small faults in the words on screen (Connor's pick, 2026-12-28) ----------
# Shorts 120, 121 and 133 were finished, rendered videos thrown away for good over a few words on the screen. Once per
# Short, the scenes with the fault are shown again with their picture and captions only (no counter, card or diagram);
# writing that is still inside a redrawn picture gets another scene's picture there. Nothing is loosened: the same checks
# run again, and a Short that still fails is stopped as before.
PLAIN_TAG = "PLAIN: "
BORROW_TAG = "BORROW: "
SMALL_FAULTS = ("words on screen read back", "on-screen numbers match the script", "text layers don't overlap")
FAULT_AT = re.compile(r"\bat (\d+(?:\.\d+)?) s\b")
FAULT_SCENE = re.compile(r"\bscene (\d+)\b")
SCREEN_KEYS = ("value", "right", "left", "label", "text", "from", "to", "unit", "items", "current", "count_from", "sub",
               "span", "spot", "low", "high")


def repair_request(video_id, failed):
    """True when every failing check is a small fault in the words on screen that can be traced to its scenes: those are
    set to be shown without extra text, and the Short is rendered and checked again (once)."""
    from studio import db
    if not failed or any(c.get("name") not in SMALL_FAULTS for c in failed) or _cfg("repair_small_faults", True) is False:
        return False
    meta = json.loads(db.video(video_id)["meta"] or "{}")
    n, rep = len(meta.get("scenes") or []), meta.get("render") or {}
    starts = rep.get("line_starts") or []
    if meta.get("repair_round") or not n or not starts:
        return False
    card = ((rep.get("core_rules") or {}).get("end_card") or {}).get("start")
    want = set()
    for c in failed:
        detail = str(c.get("detail") or "")
        if c["name"] == SMALL_FAULTS[0]:
            times = [float(t) for b in meta.get("screen_block") or [detail] for t in FAULT_AT.findall(str(b))]
            if card is not None and any(t >= float(card) for t in times):
                return False                      # on the end card: there is no scene to change
            found = {scene_at(t, starts) for t in times}
        else:
            found = {int(k) - 1 for k in FAULT_SCENE.findall(detail)}
        found = {min(k, n - 1) for k in found if k is not None and k >= 0}
        if not found:
            return False
        want |= found
    # its picture was already redrawn for the writing in it (text_request), and the writing is still there
    printed = {scene_at(s.get("t", 0), starts) for s in meta.get("screen_stray") or []} if meta.get("text_redo_round") else set()
    redo = {str(k): BORROW_TAG + "writing in the picture" if k in printed else PLAIN_TAG + "words on the screen"
            for k in sorted(want)}
    db.set_video(video_id, meta=json.dumps(dict(meta, redo=redo, repair_round=1, plain_scenes=sorted(want))))
    return True


def plain_scenes(meta, n):
    """The scenes this render shows without extra text. Only inside a redo round: a new make starts afresh."""
    return {int(k) for k in (meta or {}).get("plain_scenes") or [] if 0 <= int(k) < n} if pending(meta) else set()


def without_text(scene):
    sc = {k: v for k, v in scene.items() if k not in SCREEN_KEYS} if isinstance(scene, dict) else {}
    return dict(sc, type="headline", text="", no_carry=True)


def peak_words(scene, line):
    """Picture words for the peak redo: what the shot should show (the storyboard's "shows") and the line itself,
    not the picture words that already failed."""
    shows = ""
    if isinstance(scene, dict):
        shots = scene.get("shots") if isinstance(scene.get("shots"), list) else []
        shows = next((str(s.get("shows")) for s in shots if isinstance(s, dict) and s.get("shows")), "")
    return ", ".join(x for x in (" ".join(shows.split())[:120], " ".join(str(line or "").split())[:140]) if x)


# Connor's pick 5 (2026-12-18): the payoff picture gets 3 tries BEFORE the render (its own picture and 2 new takes
# worded from what the narrator reveals there); the one OpenCLIP matches best with the reveal is kept. Free, no
# Claude call. The stills check then judges it as the payoff (finalreview.stills_check peak=).
PEAK_TAKES_ON = True


def peak_takes(video_id, scenes, lines, raws, photos, used, look):
    """Keeps the best of 3 pictures for the payoff scene. Returns True when a new take replaced it. Never raises."""
    if _cfg("peak_takes", PEAK_TAKES_ON) is False:
        return False
    try:
        from studio import art
        k = peak_scene(video_id, len(scenes))
        if k is None or k not in raws or k in photos or not isinstance(scenes[k], dict):
            return False
        line = lines[k] if k < len(lines) else ""
        want = peak_words(scenes[k], line)
        got, how = redo(video_id, scenes, lines, k, raws, look, extra=want, attempt=0)
        if not got or how != "redone":
            used["peak_takes"] = "payoff picture: kept its own (no new take was better)"
            return False
        text = f"{art.line_text(scenes[k], line)}, {want}"[:300]
        sims = art.clip_scores([raws[k], got], [text, text])
        if float(sims[1][1]) <= float(sims[0][0]):
            used["peak_takes"] = "payoff picture: kept its own (best of 3)"
            return False
        raws[k] = got
        used["peak_takes"] = f"payoff picture: scene {k + 1} redrawn from what it reveals (best of 3)"
        return True
    except Exception as e:
        used["peak_takes"] = f"payoff picture: not tried ({str(e)[:80]})"
        return False


def pending(meta):
    """{scene index: issue} the coming render must redo."""
    return {int(k): str(v) for k, v in ((meta or {}).get("redo") or {}).items() if str(k).isdigit()}


def clear(video_id):
    from studio import db
    meta = json.loads(db.video(video_id)["meta"] or "{}")
    if "redo" in meta:
        meta.pop("redo")
        db.set_video(video_id, meta=json.dumps(meta))


# ---------- redoing one picture ----------

FIX_WORDS = [(re.compile(r"letter|lettering|writing|\btext\b|words|logo|label", re.I),
              "no text, no letters, no writing, no labels, no logos, plain unmarked surfaces"),
             (re.compile(r"blurr?y|soft|smear|painterly|low[- ]detail", re.I), "sharp focus, crisp fine detail, photograph"),
             (re.compile(r"glitch|deformed|distorted|melted|garbled|twisted|broken", re.I), "clean, whole, realistic, simple"),
             (re.compile(r"black|blank|empty|dark", re.I), "bright, filling the whole frame"),
             (re.compile(r"egg|squashed|stretched|two ", re.I), "one single perfectly round sphere"),
             (re.compile(r"creepy|uncanny", re.I), "pleasant, natural, wholesome")]


BROKEN = re.compile(r"broken|glitch|deformed|distorted|melted|garbled|twisted|warped|malformed|doubled|stacked|"
                    r"duplicated|hybrid|merged|mismatched|extra (?:wings?|engines?|tails?|parts?)", re.I)


def fix_words(issue):
    return ", ".join(w for rx, w in FIX_WORDS if rx.search(str(issue or "")))


def _takes(video_id, scenes, lines, k, look, issue="", extra="", attempt=1):
    """(the scene's own picture words, [(file, picture job)]) for scene k's fresh takes."""
    from studio import art, engines, picmemory
    folder = engines.outputs_dir("videos", str(video_id), "art")
    sc = dict(scenes[k]) if isinstance(scenes[k], dict) else {}
    line = lines[k] if k < len(lines) else ""
    base = art.subject(sc, line)
    if picmemory.on() and not extra:              # words that drew this subject well before (picture memory)
        extra = picmemory.worked_words(picmemory.subject_of(sc, line))
    words = ", ".join(x for x in (extra, base, fix_words(issue)) if x)
    sc["art"] = words[:300]
    # a broken thing isn't redrawn from the reference it may have copied (Connor's pick 4, 2026-12-18)
    refs = {} if BROKEN.search(str(issue or "")) else art.object_refs(video_id, scenes, look)
    want = []
    for t in range(REDO_TAKES):
        seed = int(video_id) * 100 + k + 40000 + 1000 * (attempt * REDO_TAKES + t)
        w = art._with_ref({"prompt": art.prompt(sc, line, look), "seed": seed}, sc, refs)
        out = folder / f"redo_{k + 1:02d}_{art._rkey(w)}.png"
        want.append((out, dict(w, out=str(out))))
    return base, want


def _paint(todo):
    from studio import art, engines
    with engines.heavy(art._label("new pictures for the scenes that failed a check")):
        engines.run("sdxl", "sdxl_worker", art._job(todo))


def prepaint(video_id, scenes, lines, look, wants):
    """Paints the takes several scenes are about to ask redo() for in ONE job (2026-12-21: each scene used to load the
    7 GB picture model again, ~27 s before its first picture, ~11 loads a Short). The same words and seeds as redo()
    uses, so the pictures are the same ones; it finds them ready. wants: [(scene, redo's keywords, and "scene" for
    other picture words)]. Never raises: anything missing is painted by redo() itself."""
    if len(wants) < 2:
        return
    try:
        todo = {}
        for k, kw in wants:
            kw = dict(kw)
            sc = kw.pop("scene", None)
            plan = scenes if sc is None else scenes[:k] + [sc] + scenes[k + 1:]
            todo.update({str(out): w for out, w in _takes(video_id, plan, lines, k, look, **kw)[1] if not out.exists()})
        # pictures that follow a reference picture get a job of their own: it loads an extra part into the model, which
        # could change the others slightly
        for with_ref in (False, True):
            part = [w for w in todo.values() if bool(w.get("ref")) == with_ref]
            if part:
                _paint(part)
    except Exception as e:
        print(f"[studio] painting the takes together didn't work, one scene at a time instead: {str(e)[:100]}")


def redo(video_id, scenes, lines, k, raws, look, issue="", extra="", attempt=1):
    """(new picture, how) for scene k: fresh takes of the scene's own picture words (+ the key thing / fix words),
    the one that fits its line best, else a closer crop of the best other picture of the same thing. Never the
    picture it replaces. No Claude call. Never raises."""
    from studio import art, engines
    try:
        folder = engines.outputs_dir("videos", str(video_id), "art")
        line = lines[k] if k < len(lines) else ""
        base, want = _takes(video_id, scenes, lines, k, look, issue=issue, extra=extra, attempt=attempt)
        todo = [w for out, w in want if not out.exists()]
        if todo:
            _paint(todo)
        takes = [out for out, _ in want if out.exists()]
        if takes:
            try:
                sims = art.clip_scores(takes, [art.line_text(scenes[k], line)] * len(takes))
                scores = [float(sims[n][n]) for n in range(len(takes))]
            except Exception:
                scores = [0.0] * len(takes)
            thing = art.hard_subject(base) or art.main_thing(base)
            try:
                bad = [b for b, _m in art.broken(takes, [thing] * len(takes))] if thing else [False] * len(takes)
            except Exception:
                bad = [False] * len(takes)
            ok = [(s, p) for s, p, b in zip(scores, takes, bad) if not b and s >= art._cfg_num("picture_fit_floor",
                                                                                                art.FIT_FLOOR)]
            if ok:
                return max(ok)[1], "redone"
        others = {j: p for j, p in raws.items() if j != k and Path(str(p)) != Path(str(raws.get(k)))}
        got, how = art.no_blank(scenes, others, k, folder)
        return (got, how) if how != "plain" else (None, "nothing better")
    except Exception as e:
        return None, f"{type(e).__name__}: {str(e)[:80]}"


def apply_redo(video_id, scenes, lines, raws, photos, used, look, meta):
    """Redoes the scenes the last final review flagged (fix 1). A real or drawn photo that was flagged is dropped
    for a new picture; a drawn planet scene is drawn again from another angle first. Returns scenes redone."""
    from studio import space
    want = pending(meta)
    if not want:
        return []
    done = []
    attempt = int((meta or {}).get("redo_round") or 1)
    ahead = []
    for k, issue in sorted(want.items()):         # the same calls as below, painted in one go
        if k not in raws or covered_only(issue) or issue.startswith((PLAIN_TAG, BORROW_TAG)) or \
                space.redrawable(photos.get(k)) and not issue.startswith(OPENING_TAG):
            continue
        new = redo_plan(scenes[k], lines[k] if k < len(lines) else "", issue)
        if new:
            ahead.append((k, {"scene": new[0], "issue": new[1], "attempt": attempt}))
        else:
            ahead.append((k, {"issue": issue, "attempt": attempt + 10 if issue.startswith(TEXT_TAG) else attempt}))
    prepaint(video_id, scenes, lines, look, ahead)
    for k, issue in sorted(want.items()):
        if k not in raws:
            continue
        old = raws[k]
        info = photos.get(k) or {}
        if issue.startswith(PLAIN_TAG):           # same picture; only its extra text goes (plain_scenes)
            continue
        if space.redrawable(info) and not issue.startswith((OPENING_TAG, BORROW_TAG)):
            got = space.variant(video_id, scenes, k, attempt)
            if got:
                raws[k] = got
                done.append(k + 1)
                continue
        if covered_only(issue):                   # fix 4: same picture, its main thing moved above the caption
            got = lift(old) if k not in photos else None    # a real photo keeps its own framing and credit
            if got:
                raws[k] = got
                done.append(k + 1)
            continue
        new = redo_plan(scenes[k], lines[k] if k < len(lines) else "", issue)
        if issue.startswith(BORROW_TAG):          # its redrawn picture had writing in it again
            from studio import engines
            others = {j: p for j, p in raws.items() if j != k and Path(str(p)) != Path(str(old))}
            got, how = _art().no_blank(scenes, others, k, engines.outputs_dir("videos", str(video_id), "art"))
            got = None if how == "plain" else got
        elif new:                                 # fix 2: drawn from what is said, not the words that failed
            got, how = redo(video_id, scenes[:k] + [new[0]] + scenes[k + 1:], lines, k, raws, look,
                            issue=new[1], attempt=attempt)
            if issue.startswith(OPENING_TAG) and how != "redone":
                continue                          # nothing better came out: its own picture beats a borrowed one
        else:                                     # a lettering redo gets fresh seeds of its own
            got, how = redo(video_id, scenes, lines, k, raws, look, issue=issue,
                            attempt=attempt + 10 if issue.startswith(TEXT_TAG) else attempt)
        if how != "redone" and not issue.startswith(BORROW_TAG) and own_photo(video_id, scenes, k, raws, photos):
            done.append(k + 1)
            continue
        if got and Path(str(got)) != Path(str(old)) and issue.startswith(COVERED_TAG):
            got = lift(got) or got                # the new (drawn) picture's main thing kept clear of the caption too
        if got and Path(str(got)) != Path(str(old)):
            raws[k] = got
            photos.pop(k, None)
            _art().not_its_own(scenes[k])
            done.append(k + 1)
    used["review_redo"] = (f"round {attempt}: redid scene(s) {done}" if done else f"round {attempt}: nothing redone") + \
        f" (flagged {[k + 1 for k in sorted(want)]})"
    return done


# ---------- stray words in a picture (video 102, 2026-12-17) ----------
# Short 102 passed its script and died at QA, marked permanent, on "words on screen read back": a background circuit
# board had "AI" printed on a chip. Words that aren't in the script are now traced to the picture on screen at that
# moment, that picture is redone once, and the Short is checked again; drawn pictures with lettering are redone
# before the render too.
TEXT_TAG = "LETTERING: "
TEXT_ROUNDS = 1
BLACK_TAG = "BLACK: "
BLACK_AT = re.compile(r"(\d+(?:\.\d+)?)(?=(?:, \d|\s*s\b))")


def black_only(check):
    """Is this failing QA check "export complete" failed only for black frames (a picture that can be redone)?"""
    d = str((check or {}).get("detail") or "").strip()
    return (check or {}).get("name") == "export complete" and d.startswith("black frames at ") and ";" not in d


def scene_at(t, starts):
    """The scene (line) index on screen at t seconds, from the render's line start times; None if unknown."""
    starts = [float(x) for x in starts or []]
    if not starts:
        return None
    k = max((i for i, s0 in enumerate(starts) if s0 <= float(t) + 1e-6), default=0)
    return k


def text_request(video_id, failed):
    """True when the only failing QA check is "words on screen read back" and the stray words can be traced to the
    pictures on screen then: those scenes are set to be redone (once per Short), so the Short is rendered and
    checked again instead of failing for good."""
    from studio import db
    if not failed or any(not (c.get("name") == "words on screen read back" or black_only(c)) for c in failed):
        return False
    meta = json.loads(db.video(video_id)["meta"] or "{}")
    done = int(meta.get("text_redo_round") or 0)
    n = len(meta.get("scenes") or [])
    if done >= TEXT_ROUNDS or not n:
        return False
    starts = (meta.get("render") or {}).get("line_starts") or []
    want = {}
    if any(c.get("name") == "words on screen read back" for c in failed):
        for s in meta.get("screen_stray") or []:
            k = scene_at(s.get("t", 0), starts)
            if k is not None and 0 <= k < n:
                want[k] = (want.get(k, "") + "; " if k in want else TEXT_TAG) + f"writing \"{str(s.get('text'))[:30]}\" in the picture"
        if not want:
            return False
    for c in failed:
        # Short 108 (2026-12-19) failed for good on "black frames at 10, 13 s" after its 90-minute render; the
        # scene on screen then gets a new, bright picture (free) and the Short is checked again, once
        if black_only(c):
            for t in BLACK_AT.findall(str(c.get("detail") or "")):
                k = scene_at(float(t), starts)
                if k is not None and 0 <= k < n and k not in want:
                    want[k] = BLACK_TAG + "the picture went black on screen"
    if not want:
        return False
    db.set_video(video_id, meta=json.dumps(dict(meta, redo={str(k): v for k, v in sorted(want.items())},
                                                text_redo_round=done + 1)))
    return True


def fix_lettering(video_id, scenes, lines, raws, photos, used, look, reader=None, only=None):
    """Before the render: a drawn picture (not a real photo, whose own lettering is real) with readable writing in
    it is redone once with "no text" words. Free (local text reader, no Claude call). Returns the scenes redone.
    only: look at just these scenes (a redo round)."""
    from studio import screentext
    if screentext.mode() == "off" or (reader is None and not screentext.available()):
        return []
    done, todo = [], {}
    for k in sorted(raws):
        if k in photos or (only is not None and k not in only):
            continue
        found = screentext.lettering(raws[k], reader)
        if found:
            todo[k] = found
    why = {k: f"lettering in the picture: {found[0][:30]}" for k, found in todo.items()}
    prepaint(video_id, scenes, lines, look, [(k, {"issue": why[k]}) for k in todo])
    for k, found in todo.items():
        got, how = redo(video_id, scenes, lines, k, raws, look, issue=why[k])
        if got and Path(str(got)) != Path(str(raws[k])):
            raws[k] = got
            done.append(f"{k + 1} (\"{found[0][:20]}\")")
    if done:
        used["lettering"] = "redrew pictures with writing in them: " + ", ".join(done)
    return done


# ---------- 2: no failing picture kept ----------

def own_photo(video_id, scenes, k, raws, photos):
    """A real photo of what scene k itself shows, before it borrows another scene's picture: the egg scenes of Short 129
    (2026-12-22) borrowed Earth three times over. True when one went in. Never raises."""
    try:
        from studio import engines, video
        if not video._photo_instead(video_id, scenes, k, raws, photos, engines.outputs_dir("videos", str(video_id), "art"),
                                    any_thing=True):
            return False
        photos[k].pop("painted", None)            # the painting it replaces failed its checks: never fall back to it
        _art().not_its_own(scenes[k])
        return True
    except Exception:
        return False


def replace_failing(video_id, scenes, lines, raws, photos, failing, used, look):
    """Replaces every picture still failing a check after its retakes (fix 2). failing: {scene index: why}."""
    if keep_failing() or not failing:
        return []
    done = []
    failing = {k: why for k, why in failing.items() if k in raws and k not in photos}
    prepaint(video_id, scenes, lines, look, [(k, {"issue": why}) for k, why in sorted(failing.items())])
    for k, why in sorted(failing.items()):
        got, how = redo(video_id, scenes, lines, k, raws, look, issue=why)
        if how != "redone" and own_photo(video_id, scenes, k, raws, photos):
            done.append(f"{k + 1} (a real photo of its own thing)")
            continue
        if got:
            raws[k] = got
            done.append(f"{k + 1} ({how})")
    if done:
        used["failing_replaced"] = ", ".join(done)
    return done


# ---------- no near-black pictures (the lightning re-make, video 93, 2026-12-16) ----------
# Its payoff (15-19.5 s) was a night storm photo, 80-97% black: lightning far off at the bottom edge, and a closer
# crop of its black sky. Night pictures are fine; a picture that is almost all flat black reads as a broken video.
DARK_MAX = 0.55          # share of the picture that is flat and dark (qa.dark_share's blocks) before it is refused


def dark(path):
    """Share (0-1) of the picture that is flat and dark, or None when it can't be read."""
    try:
        import numpy as np
        from PIL import Image
        with Image.open(path) as im:
            g = np.asarray(im.convert("L").resize((240, 432)), dtype=np.float32)
        b = g.reshape(432 // 24, 24, 240 // 24, 24)
        return float(((b.mean(axis=(1, 3)) < 40) & (b.std(axis=(1, 3)) < 8)).mean())
    except Exception:
        return None


def too_dark(path, limit=None):
    d = dark(path)
    return d is not None and d > (DARK_MAX if limit is None else limit)


def fix_dark(video_id, scenes, lines, raws, photos, used, look, only=None):
    """Every scene picture that is almost all flat black is replaced: a real photo by the scene's own painting (when
    that isn't dark too), else fresh bright takes, else another scene's picture shown from another part. Returns
    the scenes changed (1-based). only: look at just these scenes (a redo round). Never raises."""
    done = []
    for k in sorted(k for k in raws if only is None or k in only):
        try:
            from studio import footage
            night = str((scenes[k] or {}).get("real") or "").strip().lower() in footage.SKY_PHOTOS \
                if k < len(scenes) and isinstance(scenes[k], dict) else False
            # a spacecraft on black space (studio/craft.py) is dark by nature too
            # and so are a small Sun or planet drawn on black space (Short 85's became a birthday cake)
            craft = (photos.get(k) or {}).get("shows") == "craft" or (photos.get(k) or {}).get("drawn") is True
            if (photos.get(k) or {}).get("model3d"):
                continue                            # a lit machine among stars, filmed: black around it is right
            if not too_dark(raws[k], footage.NIGHT_DARK_MAX if (night and k in photos) or craft else None):
                continue
            painted = (photos.get(k) or {}).get("painted")
            if painted and Path(str(painted)) != Path(str(raws[k])) and Path(str(painted)).exists() \
                    and not too_dark(painted):
                raws[k] = Path(str(painted))
                photos.pop(k, None)
                done.append(f"{k + 1} (its painting: the photo was almost black)")
                continue
            got, how = redo(video_id, scenes, lines, k, raws, look, issue="almost all black, too dark")
            if got and not too_dark(got):
                raws[k] = got
                photos.pop(k, None)
                done.append(f"{k + 1} ({how})")
                continue
            from studio import engines
            folder = engines.outputs_dir("videos", str(video_id), "art")
            near = sorted((j for j in raws if j != k and not too_dark(raws[j])), key=lambda j: (abs(j - k), -j))
            if near:
                alt = closer_part(raws[near[0]], Path(folder) / f"undark_{k + 1:02d}.png", k)
                if alt:
                    raws[k] = alt
                    photos.pop(k, None)
                    done.append(f"{k + 1} (another part of scene {near[0] + 1}'s picture)")
        except Exception as e:
            print(f"[studio] dark picture check skipped for scene {k + 1}: {str(e)[:80]}")
    if done:
        before = str(used.get("dark_replaced") or "")
        used["dark_replaced"] = (before + ", " if before else "almost-black picture(s) replaced: ") + ", ".join(done)
        if isinstance(scenes, list):
            for d in done:
                k = int(d.split(" ")[0]) - 1
                if k < len(scenes):
                    _art().not_its_own(scenes[k])
    return done


def drop_dark_shots(shot_raws):
    """The extra storyboard shots (paintings or crops of a photo) that aren't almost black. {(scene, shot): pic}."""
    return {key: pic for key, pic in (shot_raws or {}).items() if not too_dark(pic)}


# ---------- 3: no repeats ----------

def fingerprint(path):
    """A 64-bit difference hash of the picture (the same picture, resized or regraded, keeps it)."""
    from PIL import Image
    import numpy as np
    with Image.open(path) as im:
        g = np.asarray(im.convert("L").resize((9, 8)), dtype=np.int16)
    bits = (g[:, 1:] > g[:, :-1]).ravel()
    return int("".join("1" if b else "0" for b in bits), 2)


def same(a, b):
    return bin(a ^ b).count("1") <= FP_SAME


def repeats(raws, allowed=()):
    """[(first scene, later scene)] showing the same picture; `allowed` later scenes are meant to repeat."""
    fps, out = {}, []
    for k in sorted(raws):
        try:
            fps[k] = fingerprint(raws[k])
        except Exception:
            continue
    ks = sorted(fps)
    for n, k in enumerate(ks):
        if k in allowed:
            continue
        j = next((j for j in ks[:n] if same(fps[j], fps[k])), None)
        if j is not None:
            out.append((j, k))
    return out


def fix_repeats(video_id, scenes, raws, photos, used, folder, allowed=(), only=None):
    """Every repeated picture is shown from another part and distance of it (fix 3); a drawn planet is drawn again
    from another angle. Returns the scenes changed. only: change just these scenes (a redo round)."""
    if not repeats_on():
        return []
    from studio import space
    done = []
    for j, k in repeats(raws, allowed):
        if only is not None and k not in only:
            if j not in only:
                continue
            k = j                                 # the new picture is the earlier one: that one moves
        if (photos.get(k) or {}).get("panels"):   # the same thing two or three times is the point (panels.py)
            continue
        got = None
        if space.redrawable(photos.get(k)):
            got = space.variant(video_id, scenes, k, 1 + len(done))
        if not got:
            got = closer_part(raws[k], Path(folder) / f"unrepeat_{k + 1:02d}.png", k)
        if got and Path(str(got)) != Path(str(raws[k])):
            raws[k] = got
            done.append(k + 1)
    if done:
        from studio import picmemory
        picmemory.note_many(video_id, [(scenes[k - 1], "", "repeated an earlier scene's picture", "failed")
                                       for k in done if k - 1 < len(scenes)])
        used["repeats"] = f"scene(s) {done} showed the same picture as an earlier scene: shown from another part"
    return done


ZOOMS = (1.6, 1.45, 1.8)


def closer_part(src, out, k):
    """Another part of the picture, closer (1.45-1.8x), at full size: different enough not to read as a repeat.
    None when it can't be read, or is as close as it can go without blurring (crops.py)."""
    try:
        from studio import crops
        box = crops.plan(src, ZOOMS[k % len(ZOOMS)], ((0, 0), (1, 1), (1, 0), (0, 1), (0.5, 0.5)), k)
        return Path(crops.save(src, out, box)) if box else None
    except Exception:
        return None


# ---------- 4: the key thing must be visible ----------

def key_of(scene):
    """What the storyboard says the scene must show ("light racing around Earth"), or ""."""
    if not isinstance(scene, dict):
        return ""
    shots = scene.get("shots") or []
    first = shots[0] if shots and isinstance(shots[0], dict) else {}
    key = " ".join(str(first.get("shows") or "").split())
    if not key or key.lower() in ("closer", "closer on the photo"):
        return ""
    art_words = set(re.findall(r"[a-z]{3,}", str(scene.get("art") or "").lower()))
    key_words = set(re.findall(r"[a-z]{3,}", key.lower()))
    if not key_words or key_words <= art_words:     # the picture words already ask for it
        return ""
    return key[:80]


def key_misses(scenes, raws, skip=()):
    """{scene index: key} for pictures that match their key thing no better than their bare subject (OpenCLIP)."""
    from studio import art
    ks = [k for k in sorted(raws) if k < len(scenes) and k not in skip and key_of(scenes[k])]
    if not ks:
        return {}
    texts = []
    for k in ks:
        texts += [f"a picture of {key_of(scenes[k])}", f"a picture of {art.main_thing(art.subject(scenes[k], ''))}"]
    try:
        sims = art.clip_scores([raws[k] for k in ks], texts)
    except Exception:
        return {}
    lim = float(_cfg("key_margin", KEY_MARGIN))
    return {k: key_of(scenes[k]) for n, k in enumerate(ks)
            if float(sims[n][2 * n]) - float(sims[n][2 * n + 1]) < lim}


def check_keys(video_id, scenes, lines, raws, photos, used, look):
    """Retakes the pictures that don't show their key thing, with the key thing in their words (fix 4); the new
    take is kept only when it shows the key thing better. Returns scenes changed."""
    if not key_on():
        return []
    from studio import space
    # a picture drawn from real photos of the very thing the scene is about is never swapped for a painting: Short 127's
    # clean NASA Sun lost to one because its words asked for flares
    real = {k for k, i in photos.items() if not space.redrawable(i) or
            k < len(scenes) and isinstance(scenes[k], dict) and space.is_body(scenes[k].get("real"))}
    miss = key_misses(scenes, raws, skip=real)
    done = []
    prepaint(video_id, scenes, lines, look, [(k, {"extra": key}) for k, key in sorted(miss.items())])
    for k, key in sorted(miss.items()):
        got, how = redo(video_id, scenes, lines, k, raws, look, extra=key)
        if not got or how != "redone":
            continue
        if k not in key_misses(scenes, {k: got}):
            raws[k] = got
            photos.pop(k, None)
            done.append(k + 1)
    if miss:
        from studio import picmemory
        picmemory.note_many(video_id, [(scenes[k], lines[k] if k < len(lines) else "",
                                        f"key thing missing: {key}", "failed") for k, key in sorted(miss.items())])
        used["key_check"] = (f"key thing missing in scene(s) {[k + 1 for k in sorted(miss)]}; "
                             f"retaken: {done or 'none better'}")
    return done


# ---------- 5: how well do the checks catch real mistakes? ----------

def _scene_pictures(video_id):
    """{scene index: shown picture path} from the Short's saved assets."""
    from studio import db
    out = {}
    for r in db.q("SELECT path FROM assets WHERE video_id=? AND kind IN ('art:scene', 'photo:scene', 'footage:still')",
                  video_id):
        m = re.search(r"bg_(\d+)\.png$", str(r["path"]))
        if m and Path(r["path"]).exists():
            out[int(m.group(1)) - 1] = Path(r["path"])
    return out


def examples(video_ids=None):
    """[(video, scene, picture, line, scene dict, issue or "")]: every scene picture of reviewed Shorts, with the
    final review's picture problem for the flagged ones ("" = passed)."""
    from clipper import media
    from studio import db, finalreview, script
    rows = db.q("SELECT id, meta, path FROM videos ORDER BY id")
    out = []
    for r in rows:
        if video_ids and r["id"] not in video_ids:
            continue
        meta = json.loads(r["meta"] or "{}")
        fr = meta.get("final_review")
        scenes = meta.get("scenes") or []
        if not fr or not scenes:
            continue
        pics = _scene_pictures(r["id"])
        if not pics:
            continue
        if not isinstance(fr.get("frame_lines"), list) and r["path"] and Path(r["path"]).exists():
            try:
                dur = media.probe(r["path"])["duration"]
                fr = dict(fr, frame_lines=[k for _t, k in finalreview.moments(meta.get("render") or {}, dur)])
            except Exception:
                pass
        bad = flagged(fr, len(scenes))
        row = script.latest(r["id"], "passed")
        lines = script.spoken_lines(row)
        for k, p in sorted(pics.items()):
            if k < len(scenes):
                out.append((r["id"], k, p, lines[k] if k < len(lines) else "", scenes[k], bad.get(k, "")))
    return out


def measure(items):
    """Every check's numbers for each example picture: fit (OpenCLIP with the line), soft (soft minus sharp),
    broken (deformed minus clean, for its thing), key (key thing minus bare subject; None without a key)."""
    from studio import art
    pics = [p for _v, _k, p, _l, _s, _b in items]
    texts = []
    for _v, _k, _p, line, sc, _b in items:
        texts += [art.line_text(sc, line)] + list(art.SHARP_TEXTS)
        key = key_of(sc)
        texts += [f"a picture of {key or 'x'}", f"a picture of {art.main_thing(art.subject(sc, ''))}"]
    sims = art.clip_scores(pics, texts)
    things = [art.hard_subject(art.subject(sc, line)) or art.main_thing(art.subject(sc, line))
              for _v, _k, _p, line, sc, _b in items]
    try:
        brk = art.broken(pics, things)
    except Exception:
        brk = [(False, None)] * len(items)
    out = []
    for n, (v, k, p, line, sc, bad) in enumerate(items):
        s = sims[n]
        b = 5 * n
        out.append({"video": v, "scene": k + 1, "issue": bad, "fit": round(float(s[b]), 4),
                    "soft": round(float(s[b + 2]) - float(s[b + 1]), 4), "broken": brk[n][1],
                    "key": round(float(s[b + 3]) - float(s[b + 4]), 4) if key_of(sc) else None})
    return out


# (setting name, measure, fails when: "below" or "above" the setting, today's value)
CHECKS = [("picture_fit_floor", "fit", "below", lambda: _num("picture_fit_floor", 0.17)),
          ("soft_margin", "soft", "above", lambda: _num("soft_margin", 0.0)),
          ("broken_margin", "broken", "above", lambda: _num("broken_margin", 0.0)),
          ("key_margin", "key", "below", lambda: _num("key_margin", KEY_MARGIN))]
GOOD_FAIL_MAX = 0.15      # a suggested setting may wrongly fail at most this share of the pictures the review passed


def _num(key, default):
    try:
        return float(_cfg(key, default))
    except (TypeError, ValueError):
        return float(default)


def _fails(val, how, lim):
    return val is not None and (val < lim if how == "below" else val > lim)


def calibrate(rows):
    """The report: per check, how many flagged pictures it catches and how many passed ones it fails, at today's
    setting and at the setting that catches the most while failing at most GOOD_FAIL_MAX of the good ones."""
    bad = [r for r in rows if r["issue"]]
    good = [r for r in rows if not r["issue"]]
    rep = {"pictures": len(rows), "flagged": len(bad), "checks": {}}
    for name, m, how, now in CHECKS:
        lim = now()
        vals = sorted({r[m] for r in rows if r[m] is not None})
        best = (None, -1, 1.0)
        for t in vals:
            for cut in (t - 1e-4, t + 1e-4):
                gf = sum(_fails(r[m], how, cut) for r in good) / max(1, len(good))
                caught = sum(_fails(r[m], how, cut) for r in bad)
                if gf <= GOOD_FAIL_MAX and (caught > best[1] or (caught == best[1] and gf < best[2])):
                    best = (round(cut, 4), caught, round(gf, 3))
        rep["checks"][name] = {"now": lim, "caught_now": sum(_fails(r[m], how, lim) for r in bad),
                               "good_failed_now": sum(_fails(r[m], how, lim) for r in good),
                               "suggest": best[0], "caught_suggested": max(0, best[1]),
                               "good_failed_suggested": best[2]}
    def any_caught(r, use):
        return any(_fails(r[m], how, rep["checks"][name][use] if rep["checks"][name][use] is not None
                          else rep["checks"][name]["now"]) for name, m, how, _n in CHECKS)
    rep["caught_any_now"] = sum(any_caught(r, "now") for r in bad)
    rep["caught_any_suggested"] = sum(any_caught(r, "suggest") for r in bad)
    rep["missed"] = [f"video {r['video']} scene {r['scene']}: {r['issue'][:100]}" for r in bad
                     if not any_caught(r, "suggest")][:20]
    return rep


def report_text(rep):
    lines = [f"Pictures checked: {rep['pictures']} ({rep['flagged']} flagged by final reviews).",
             f"Caught by at least one check: {rep['caught_any_now']} of {rep['flagged']} today, "
             f"{rep['caught_any_suggested']} of {rep['flagged']} with the suggested settings.", ""]
    for name, c in rep["checks"].items():
        lines.append(f"{name}: today {c['now']} catches {c['caught_now']} (fails {c['good_failed_now']} good); "
                     f"suggested {c['suggest']} catches {c['caught_suggested']} "
                     f"(fails {c['good_failed_suggested']:.0%} of good)")
    if rep["missed"]:
        lines += ["", "Still missed (the final review and the fix-and-recheck round are the net for these):"]
        lines += [f"  {m}" for m in rep["missed"]]
    return "\n".join(lines)


# ---------- ChatGPT directive 3, pick 2: look-alike runs ----------
# Short 112 (ISS sunrises, 2026-12-20) showed five different takes of the same bedroom for 11 seconds. They aren't
# the same picture (the repeat check above compares pixels), but they look alike to a viewer. OpenCLIP compares
# what each picture shows; a run of neighbouring scenes that look alike for more than LOOKALIKE_RUN seconds gets
# its later pictures redrawn from another view (no Claude call). Config "lookalike_check": false turns it off;
# "lookalike_sim" and "lookalike_run" move the limits.
LOOKALIKE_SIM = 0.92      # OpenCLIP likeness (1.0 = the same picture) at which two pictures read as one
LOOKALIKE_RUN = 4.0       # seconds of look-alike pictures in a row before it reads as a slideshow
WORDS_PER_S = 2.3


def lookalike_on():
    return _cfg("lookalike_check", True) is not False


def _num(key, default):
    try:
        return float(_cfg(key, default))
    except Exception:
        return default


def lookalike_runs(raws, seconds, sims=None):
    """[[scene, ...]] runs of neighbouring scenes whose pictures look alike for longer than LOOKALIKE_RUN.
    seconds: {scene: seconds on screen}. sims: a ready likeness matrix (else OpenCLIP's)."""
    ks = sorted(k for k in raws if raws.get(k))
    if len(ks) < 2:
        return []
    if sims is None:
        from studio import art
        sims = art.image_sims([raws[k] for k in ks])
    floor, most = _num("lookalike_sim", LOOKALIKE_SIM), _num("lookalike_run", LOOKALIKE_RUN)
    runs, cur = [], [ks[0]]
    for n in range(1, len(ks)):
        if ks[n] == ks[n - 1] + 1 and float(sims[n - 1][n]) >= floor:
            cur.append(ks[n])
        else:
            runs.append(cur)
            cur = [ks[n]]
    runs.append(cur)
    return [r for r in runs if len(r) >= 2 and sum(float(seconds.get(k, 0)) for k in r) > most]


def fix_lookalikes(video_id, scenes, lines, raws, photos, used, look="diagram", allowed=(), only=None):
    """Redraws every other picture of a look-alike run from another view (photos stay: they are the real thing).
    Returns the scenes changed (1-based). only: redraw just these scenes (a redo round). Never raises."""
    if not lookalike_on() or not raws:
        return []
    try:
        seconds = {k: max(0.5, len(str(lines[k]).split()) / WORDS_PER_S) for k in raws if k < len(lines)}
        runs = lookalike_runs(raws, seconds)
        if not runs:
            return []
        from studio import art
        # a hard-to-draw subject keeps its checked picture: a redraw after the stills check is never looked at, and
        # that's how warped jets got in (weekly failure review, 2026-12-20)
        keep = set(allowed) | ({k for k in raws if k < len(scenes) and art.hard_scene(scenes[k])}
                               if art.hard_shots_on() else set()) | \
            (set() if only is None else set(raws) - set(only))
        which = [k for r in runs for k in r[1::2] if k not in photos and k not in keep]
        which += [r[0] for r in runs if all(k in photos or k in keep for k in r[1::2]) and r[0] not in photos
                  and r[0] not in keep]
        if not which:
            used["lookalikes"] = f"look-alike pictures in scenes {runs} (real photos or hard-to-draw subjects: kept)"
            return []
        from studio import space
        done, new, why = [], {}, ""
        for k in sorted(set(which)):                   # the real Sun or a planet: another view of it, never a painting
            if k < len(scenes) and isinstance(scenes[k], dict) and space.bodies_on() and space.is_body(scenes[k].get("real")):
                which = [x for x in which if x != k]
                pic, info = space.another_view(video_id, scenes, k, lines[k] if k < len(lines) else "")
                if pic:
                    raws[k], photos[k] = pic, dict(info, painted=raws[k])
                    done.append(k + 1)
        if which:
            new, why = art.repaint(video_id, scenes, lines, sorted(set(which)), look)
        for k, pic in sorted(new.items()):
            raws[k] = pic
            _art().not_its_own(scenes[k])
            done.append(k + 1)
        done.sort()
        if done:                                       # the dark check ran before this, so the new ones get it here
            fix_dark(video_id, scenes, lines, raws, photos, used, look, only={k - 1 for k in done})
        used["lookalikes"] = (f"scenes {[[k + 1 for k in r] for r in runs]} looked alike for over "
                              f"{_num('lookalike_run', LOOKALIKE_RUN):.0f} s: " +
                              (f"redrawn from another view: {done}" if done else f"not redrawn ({why or 'no take fit'})"))
        print(f"[studio] {used['lookalikes']}")
        return done
    except Exception as e:
        print(f"[studio] look-alike check skipped: {str(e)[:100]}")
        return []
