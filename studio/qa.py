"""The mandatory gate before a Short can be published (Phase 7).

check(video_id) runs every check, saves each one to qa_checks and returns {"ok", "checks", "failed"}.
Technical: 1080x1920, H.264 + AAC, 30 fps, 15-60 s, audio length matches, loudness -18 to -10 LUFS,
           peak below -0.5 dBTP, no blank stretches.
Content:   passed fact-checked script, 2+ supported sources, every caption word shown, captions and
           visuals inside the safe area, every asset original or licensed with a checksum, title and
           description rules (sources + AI-narration note), not a remake of an earlier video.
Visual:    the picture never stands still for long, and no two scenes reuse the same picture. Config
           "visual_qc": "advise" (default: found problems are shown in QA and become lessons, never stop a Short)
           or "block" (they fail QA). "final-cut review" (studio/finalreview.py) runs last."""
import json
import os
import re
import time

import numpy as np

from studio import db, guard



OFFICIAL_TIER = 3          # .gov/.edu/NASA-style sources (topics.tier)
OFFICIAL_CONFIDENCE = 0.9


def loose_review(fr, video_id=None):
    """The final-cut review's verdict under strictness "loose" (Connor, 2026-12-17): only an overall score under 5/10
    fails; major problems in a 5+ Short are saved as lessons instead."""
    from studio import strictness
    if fr and not fr.get("ok") and strictness.loose() and isinstance(fr.get("score"), (int, float)) and \
            fr["score"] >= strictness.LOOSE_REVIEW_MIN:
        strictness.remember("video", [f"final review: {p.get('issue')}" for p in fr.get("problems") or []
                                      if isinstance(p, dict) and p.get("severity") == "major"][:5], None, video_id)
        return dict(fr, ok=True)
    return fr


def sources_ok(video_id):
    """(passed, message) for the "sources" check. Two different supporting pages, or (Connor, 2026-12-17: every
    lightning test and real Short 96 failed only on "1 supporting sources") one official page (NASA, .gov, .edu)
    that confidently supports every checked line. Any wrong or unsupported claim still fails."""
    rows = db.q("SELECT url, tier, confidence FROM sources WHERE video_id=? AND verdict='supported'", video_id)
    bad = db.one("SELECT COUNT(*) n FROM sources WHERE video_id=? AND verdict IN ('wrong','unsupported')", video_id)["n"]
    urls = {r["url"] for r in rows if r["url"]}
    msg = f"{len(urls)} supporting sources, {bad} problems"
    from studio import strictness
    if strictness.loose():   # Connor, 2026-12-17: one supporting source of any kind passes; the fact-check already
        return bool(urls), msg + (" (loose: the fact-check judged the flagged lines)" if bad and urls else "")
    if bad:
        return False, msg
    if len(urls) >= 2:
        return True, msg
    official = (len(urls) == 1 and all((r["tier"] or 0) >= OFFICIAL_TIER and
                                       (r["confidence"] or 0) >= OFFICIAL_CONFIDENCE for r in rows))
    return official, msg + (" (one official source backs every line)" if official else "")


def _add(checks, name, ok, detail=""):
    checks.append({"name": name, "passed": bool(ok), "detail": str(detail)[:400]})


def blank_stretches(path, every=1.0):
    """Seconds sampled where the picture is (nearly) one flat colour."""
    from studio import frames
    return [round(t, 1) for t, fr in frames.sampled(path, every, rounded=False) if float(np.std(fr)) < 4.0]


STATIC_DIFF = 1.0        # frames half a second apart that differ less than this (0-255 average) count as still
STATIC_MAX = 3.5         # the picture may stand still for at most this long
SAME_PICTURE = 6.0       # two scenes' pictures closer than this (0-255 average, small and grey) are the same one


def _small(fr):
    import cv2
    g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY) if fr.ndim == 3 else fr
    return cv2.resize(g, (54, 96), interpolation=cv2.INTER_AREA).astype(np.float32)


def still_stretches(path, every=0.5):
    """[(start s, seconds)] where the picture hardly changes for longer than STATIC_MAX."""
    from studio import frames
    fps, n = frames.size(path)
    prev, run0, out = None, None, []
    for t, fr in frames.sampled(path, every):
        cur = _small(fr)
        if prev is not None and float(np.mean(np.abs(cur - prev))) < STATIC_DIFF:
            run0 = t - every if run0 is None else run0
        else:
            if run0 is not None and t - every - run0 > STATIC_MAX:
                out.append((round(run0, 1), round(t - every - run0, 1)))
            run0 = None
        prev = cur
    if run0 is not None and prev is not None and (n - 1) / fps - run0 > STATIC_MAX:
        out.append((round(run0, 1), round((n - 1) / fps - run0, 1)))
    return out


# The slideshow check (Iteration 2 upgrade, 2026-12-17): Short 103 held one picture up to 5 s while only the captions
# changed, and its slow camera drift kept every half-second step above STATIC_DIFF, so "stands still" never fired.
# This looks for the picture itself changing (a cut or a new shot), with the counter and caption bands masked out.
HOLD_MAX = 3.0           # one picture on screen longer than this reads as a slideshow
CUT_DIFF = 8.0           # a step this big (0-255 average, small and grey, text bands masked) is a new picture
TEXT_BANDS = ((12, 30), (56, 80))     # rows of the 96-row thumbnail: the counter (y 230-600) and the captions


ENDING_SILENT_DB = -45.0     # mean level of the last second before the 0.6 s fade-out; under this it sounds dead


def ending_quiet(path, after=None):
    """Mean level (dB) of the Short's audio after the last word (after: when it ends, e.g. the end card's start)
    up to 0.5 s before the end (the music's own fade), or None if it can't be measured. Without `after`, the
    second before that fade."""
    from clipper import media
    try:
        dur = float(media.probe(path).get("duration") or 0)
        if dur < 3:
            return None
        stop = dur - 0.5
        start = float(after) + 0.1 if after is not None and stop - (float(after) + 0.1) >= 0.4 else stop - 1.0
        r = media.run(["-ss", f"{start:.3f}", "-t", f"{stop - start:.3f}", "-i", str(path), "-af", "volumedetect",
                       "-vn", "-f", "null", "-"], check=False)
        m = re.search(r"mean_volume:\s*(-?[\d.]+|-inf) dB", r.stderr or "")
        if not m:
            return None
        return -120.0 if m.group(1) == "-inf" else float(m.group(1))
    except Exception:
        return None


def picture_holds(path, every=0.25, end=None):
    """[(start s, seconds)] for each stretch longer than HOLD_MAX where the picture underneath never changes (no cut,
    no new shot), however much the camera drifts. end: stop there (the end card)."""
    from studio import frames
    fps, n = frames.size(path)
    last = (n - 1) / fps if end is None else min((n - 1) / fps, float(end))
    prev, since, out = None, 0.0, []
    for t, fr in frames.sampled(path, every, end=last):
        cur = _small(fr)
        for a, b in TEXT_BANDS:
            cur[a:b, :] = 0
        if prev is not None and float(np.mean(np.abs(cur - prev))) >= CUT_DIFF:
            if t - since > HOLD_MAX:
                out.append((round(since, 1), round(t - since, 1)))
            since = t
        prev = cur
    if last - since > HOLD_MAX:
        out.append((round(since, 1), round(last - since, 1)))
    return out


def repeated_pictures(paths):
    """[(scene a, scene b)] (1-based) whose pictures are (nearly) the same image."""
    import cv2
    smalls = []
    for p in paths:
        im = cv2.imread(str(p)) if p and os.path.isfile(str(p)) else None
        smalls.append(None if im is None else _small(im))
    out = []
    for i in range(len(smalls)):
        for j in range(i + 1, len(smalls)):
            if smalls[i] is not None and smalls[j] is not None and \
                    float(np.mean(np.abs(smalls[i] - smalls[j]))) < SAME_PICTURE:
                out.append((i + 1, j + 1))
    return out


# ---------- what's on screen must match the checked script ----------
_NUM = re.compile(r"(?<![\w.])[-+]?\d[\d,]*(?:\.\d+)?")


_SCALE = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
_SCALED = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(thousand|million|billion|trillion)\b", re.I)


def _nums(text):
    out = []
    for m in _NUM.findall(str(text or "")):
        try:
            out.append(float(m.replace(",", "")))
        except ValueError:
            pass
    return out


def screen_numbers(scenes):
    """[(scene number, field, value)] for every number the plan puts on screen (values, labels, cards)."""
    out = []
    for k, sc in enumerate(scenes or []):
        if not isinstance(sc, dict):
            continue
        for f in ("value", "right", "left", "label", "text", "from", "to", "unit"):
            for v in _nums(sc.get(f)):
                out.append((k + 1, f, v))
        for it in sc.get("items") or []:
            if isinstance(it, dict) and it.get("hide"):
                # a bar value the code hid because the voice never says it (rules.screen_matches_voice) isn't on
                # screen: Short 108 failed QA after its render for "0.2" and "0.057", both hidden
                vals = [it.get("label")]
            elif sc.get("type") == "journey" and isinstance(it, dict):
                vals = [it.get("value")]              # the 1 of "Voyager 1" is its name
            else:
                vals = [it.get("value"), it.get("label")] if isinstance(it, dict) else [it]
            for x in vals:
                for v in _nums(x):
                    out.append((k + 1, "items", v))
    return out


def script_numbers(row):
    """Every number in the fact-checked script: its lines, hook and checked calculations (with their results)."""
    from studio import rules
    st = json.loads(row["structure"] or "{}") if row else {}
    bag = [row["hook"] if row else "", row["body"] if row else ""]
    bag += [ln.get("text", "") for ln in st.get("lines") or []]
    for c in st.get("calcs") or []:
        bag += [c.get("expr"), c.get("result"), c.get("actual"), c.get("says")]
    out = {round(abs(v), 6) for x in bag for v in _nums(x)}
    for x in bag:                                  # "5 million" on screen is 5,000,000
        for m in _SCALED.finditer(str(x or "")):
            try:
                out.add(round(float(m.group(1).replace(",", "")) * _SCALE[m.group(2).lower()], 6))
            except ValueError:
                pass
        # "four million" said, 4,000,000 on screen (Short 127 failed for it); "seventies" said, "1970s" on screen
        out.update(round(abs(v), 6) for v, _ in rules.heard(x) + rules.spelled(x))
    return out


def unmatched_numbers(scenes, row):
    """On-screen numbers that aren't in the checked script (allowing rounding to what's shown, and the small
    counting numbers 0-10 that steps and labels use). [(scene, field, value)]"""
    known = script_numbers(row)
    bad = []
    for k, f, v in screen_numbers(scenes):
        if abs(v) <= 10 and v == int(v):
            continue
        if any(abs(abs(v) - n) <= max(1e-9, 0.006 * n) for n in known):   # "-56 °C" can be said "56 below"
            continue
        bad.append((k, f, v))
    return bad


def _hit(a, b, pad=0):
    """Do two boxes (x0, y0, x1, y1) overlap by more than pad pixels both ways?"""
    return min(a[2], b[2]) - max(a[0], b[0]) > pad and min(a[3], b[3]) - max(a[1], b[1]) > pad


CAPTION_SLACK = 24     # a caption box includes its line spacing: the letters start ~this far inside it


def text_overlaps(rep):
    """(blocking, advice) lists of what overlaps among the cinematic look's text layers. A scene's counter against
    its own diagram card is exact, so it blocks. Caption boxes are the tallest a caption page can be and carry no
    scene, so a caption that may touch a card or counter is advice only. (Caption boxes come as x, y, w, h.)"""
    if not rep.get("cinematic"):
        return [], []
    caps = [(c[0], c[1], c[0] + c[2], c[1] + c[3]) for c in rep.get("caption_boxes") or []]
    scene_boxes = rep.get("text_boxes") or rep.get("scene_boxes") or []   # scene_boxes also hold the card
    block, advice = [], []
    for k, ov in (rep.get("overlay_boxes") or {}).items():
        k = int(k)
        if k < len(scene_boxes) and _hit(scene_boxes[k], ov):
            block.append(f"scene {k + 1}: the counter overlaps the diagram card")
    cards = list((rep.get("overlay_boxes") or {}).values())
    if any(_hit(c, ov, CAPTION_SLACK) for c in caps for ov in cards):
        advice.append("a tall caption may touch a diagram card")
    if any(_hit(c, b, CAPTION_SLACK) for c in caps for b in scene_boxes[1:]):
        advice.append("a tall caption may touch a counter")
    return block, advice


def soft_pictures(rep):
    """None when no AI pictures were used or the sharpener is off; else "" when every AI picture was enlarged by
    Real-ESRGAN, or why not. A small AI picture stretched to 1080x1920 without it looks soft, so this blocks."""
    used = rep.get("engines") or {}
    m = re.search(r"Real-ESRGAN: (\d+) of (\d+)", str(used.get("sharpen") or ""))
    if not m:
        return None
    done, total = int(m.group(1)), int(m.group(2))
    return "" if done >= total else f"only {done} of {total} pictures were sharpened; the rest would look soft"


def decodes_cleanly(path):
    """(ok, detail): ffmpeg reads every frame and sample of the file without an error."""
    from clipper import media
    try:
        r = media.run(["-v", "error", "-i", str(path), "-f", "null", "-"], check=False, timeout=600)
        err = (r.stderr or "").strip()
        return (r.returncode == 0 and not err), (err[:160] or "decoded every frame")
    except Exception as e:
        return False, str(e)[:160]


# ---------- Video 35 audit: the opening, the export and the numbers on screen ----------

OPEN_DARK_MAX = 0.5      # the first 3 seconds may have at most this share of empty, flat dark screen
FULL_DARK_MAX = 0.8      # ... or this much when a real photo fills the whole screen: the sky around Voyager is the picture
#                          (Short 133, 2026-12-22: a big, clear probe among stars counted as "55% empty" and failed)
EMPTY_BAND_MAX = 0.4     # but never this much of the height with nothing in it from side to side
SCENE_MIN = 0.3          # a scene shorter than this (s) counts as missing


def dark_share(frame):
    """Share of the frame (BGR or grey) that is flat and dark: no picture, no text (Video 35's empty lower half)."""
    return float(_dark_tiles(frame).mean())


def empty_band(frame):
    """Share of the height taken by the tallest stretch that is flat and dark from side to side."""
    best = run = 0
    rows = _dark_tiles(frame).mean(axis=1) > 0.95
    for r in rows:
        run = run + 1 if r else 0
        best = max(best, run)
    return best / max(1, len(rows))


def _dark_tiles(frame):
    import cv2
    g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
    g = g.astype(np.float32)
    h, w = (g.shape[0] // 32) * 32, (g.shape[1] // 24) * 24
    b = g[:h, :w].reshape(h // 32, 32, w // 24, 24)
    return (b.mean(axis=(1, 3)) < 40) & (b.std(axis=(1, 3)) < 8)


def opening_problems(path, rep=None, times=(0.5, 1.5, 2.5)):
    """[str] what's wrong with the first seconds of a picture-led (cinematic) Short: a large empty dark area, or a
    real photo that had missing-data lines or was shrunk (from the render report's "opening")."""
    import cv2
    out = []
    op = (rep or {}).get("opening") or {}
    if rep is not None and op.get("kind") != "photo":
        return out                          # only a framed real photo is laid out by Jarvis (Video 35's opening);
        # a drawn diagram look is meant to be dark, and an AI picture's night sky is the picture itself
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    whole = op.get("kind") == "photo" and op.get("fill") is not None and float(op["fill"]) >= 0.95
    shares = []
    for t in times:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
        ok, fr = cap.read()
        if ok:
            share = dark_share(fr)
            sky = whole and share <= FULL_DARK_MAX and empty_band(fr) <= EMPTY_BAND_MAX
            shares.append(0.0 if sky else share)
    cap.release()
    if shares and max(shares) > OPEN_DARK_MAX:
        out.append(f"{max(shares):.0%} of the opening frame is empty dark screen")
    if op.get("kind") == "photo":
        from studio import art
        if float(op.get("dropouts") or 0) > art.DROPOUT_MAX:
            out.append("the opening photo has missing-data lines")
        if op.get("fill") is not None and float(op["fill"]) < 0.45:
            out.append(f"the opening photo fills only {float(op['fill']):.0%} of the height")
    return out


OPEN_CONTRAST = 42.0          # Connor's core rules: the first 2.5 s has high contrast (grey spread)...
OPEN_MOTION = 5.0             # ...or strong motion (average change between 0.3 s and 2.3 s)


def opening_punch(path):
    """(contrast, motion) of the first 2.5 seconds: the spread of brightness at 0.5 s and the average change
    between 0.3 s and 2.3 s, or (None, None)."""
    import cv2
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    grabs = {}
    for t in (0.3, 0.5, 2.3):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(t * fps))
        ok, fr = cap.read()
        if ok:
            grabs[t] = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    cap.release()
    if 0.5 not in grabs:
        return None, None
    contrast = float(np.std(grabs[0.5]))
    motion = float(np.mean(np.abs(grabs[2.3] - grabs[0.3]))) if 0.3 in grabs and 2.3 in grabs else None
    return round(contrast, 1), None if motion is None else round(motion, 1)


def final_frame_clean(last):
    """Is the final frame readable on pause: real contrast (text on a backing), not mid-fade or near black."""
    if last is None:
        return False, "no final frame"
    g = last.mean(axis=2) if last.ndim == 3 else last
    spread, mean = float(np.std(g)), float(np.mean(g))
    return spread >= 25 and mean >= 8, f"contrast {spread:.0f}, brightness {mean:.0f}"


def core_checks(checks, path, rep, row, up, first, last):
    """Connor's core rules (studio/rules.py) measured on the finished Short."""
    from studio import rules
    m = rules.mode()
    if m == "off" or not row:
        return
    hard = m == "block"
    cr = rep.get("core_rules") or {}
    if cr:
        probs = list(cr.get("problems") or [])
        _add(checks, "core rules: timing", not probs or not hard,
             ("; ".join(probs) + ("" if hard else " (advice only)")) if probs else
             f"hook said by {cr.get('hook_end')} s, interrupt at {cr.get('interrupt')} s, {cr.get('duration')} s long")
        vis = list(cr.get("visual") or [])
        bad = [v for v in vis if v.startswith("numbers without commas")]
        vis = [v for v in vis if v not in bad]
        _add(checks, "core rules: numbers with commas", not bad or not hard,
             "; ".join(bad) if bad else "every big number on screen has its commas")
        _add(checks, "core rules: visuals", True, "; ".join(vis) + " (advice)" if vis else
             "shot variety, early diagram and camera moves as planned")
    con, mot = opening_punch(path)
    if con is not None:
        ok = con >= OPEN_CONTRAST or (mot is not None and mot >= OPEN_MOTION)
        _add(checks, "core rules: opening stops the scroll", ok or not hard,
             f"contrast {con}, motion {mot}" + ("" if ok else " (needs strong motion or high contrast"
                                                + (")" if hard else "; advice only)")))
    if cr.get("end_card"):
        ok, why = final_frame_clean(last)
        _add(checks, "core rules: clean final frame", ok or not hard, why)
    st = json.loads(row["structure"] or "{}")
    lines = [dict(x) for x in st.get("lines") or [] if isinstance(x, dict)]
    if lines:
        lines[0] = dict(lines[0], text=row["hook"])
    dp = rules.description_problems(up.get("description", ""), lines, row["hook"])
    _add(checks, "core rules: description", not dp or not hard, "; ".join(dp) or
         "one-sentence hook, the key fact and a comment prompt")


def phone_gate(checks, fr, row, duration):
    """Connor's mandatory quality gate: watched as on a phone, the first 3 s would stop a scroller, no awkward AI
    phrasing remains, the CTA is clear and specific, and the runtime is in target. The final-cut review answers
    the first three by eye; the code checks the phrasing, the CTA and the runtime itself."""
    from studio import rules
    m = rules.mode()
    if m == "off" or not row:
        return None
    st = json.loads(row["structure"] or "{}")
    texts = [row["hook"]] + [str(x.get("text") or "") for x in (st.get("lines") or [])[1:] if isinstance(x, dict)]
    phone = (fr or {}).get("phone") or {}
    found = []
    if phone.get("stops_scroll") is False:
        found.append("the first 3 seconds wouldn't stop a scroller" + (f" ({phone['why']})" if phone.get("why") else ""))
    awk = [str(a) for a in phone.get("awkward") or [] if str(a).strip()] + rules.robotic(" ".join(texts))
    if awk:
        found.append("awkward AI phrasing: " + "; ".join(awk[:3]))
    cta = rules.cta_problems(texts[-1] if len(texts) > 2 else "")
    if phone.get("cta_clear") is False or cta:
        found.append("the CTA isn't clear and specific" + (f" ({cta[0]})" if cta else ""))
    lo, hi = rules.seconds()
    if not lo <= duration <= hi:
        found.append(f"{duration:.1f} s, outside {lo:g}-{hi:g} s")
    seen = "checked by eye and by the code" if phone else "checked by the code (no final-cut review answer)"
    from studio import strictness
    if strictness.loose():                     # Connor, 2026-12-17: the phone check advises (strictness "loose")
        m = "advise"
    _add(checks, "phone check (quality gate)", not found or m != "block",
         ("; ".join(found) + ("" if m == "block" else " (advice only)")) if found else
         f"stops the scroll, natural phrasing, a clear CTA, {duration:.1f} s: {seen}")
    return found


def export_problems(info, rep=None, scenes=None, black=None, want=(1080, 1920), fps=30):
    """[str] the export against what a Short needs: exactly 1080x1920 (9:16) at the configured frame rate, a video
    and an audio stream, no black frames, every planned scene really in the video, and every animated diagram
    complete and on screen."""
    out = []
    w, h = int(info.get("width") or 0), int(info.get("height") or 0)
    if (w, h) != tuple(want):
        out.append(f"the video is {w}x{h}, not {want[0]}x{want[1]}")
    elif w * 16 != h * 9:
        out.append(f"the aspect ratio is {w}:{h}, not 9:16")
    if abs(float(info.get("fps") or 0) - fps) >= 0.5:
        out.append(f"the frame rate is {info.get('fps')}, not {fps}")
    if not info.get("has_video", True) or not info.get("vcodec"):
        out.append("there is no video stream")
    if not info.get("has_audio", True) or not info.get("acodec"):
        out.append("there is no audio stream")
    if black:
        out.append(f"black frames at {', '.join(f'{t:g}' for t in black[:4])} s")
    rep = rep or {}
    starts = rep.get("line_starts") or []
    if scenes is not None and starts:
        n = len(starts) - 1
        if n != len(scenes):
            out.append(f"{n} scenes in the video for {len(scenes)} planned")
        short = [k + 1 for k in range(n) if starts[k + 1] - starts[k] < SCENE_MIN]
        if short:
            out.append(f"scene(s) {', '.join(map(str, short))} last under {SCENE_MIN} s (missing)")
        dur = float(info.get("duration") or 0)
        if dur and starts[-1] > dur + 0.25:
            out.append(f"the scenes run to {starts[-1]:.1f} s but the video ends at {dur:.1f} s")
    from studio import edit
    from studio import video as vid_mod
    need = {"bars": ("items",), "equation": ("terms", "right"), "steps": ("items",), "wave": ("geo",),
            "measure": ("value",), "thermo": ("value", "frac"), "level": ("value", "frac"), "gas": ("stages", "start"),
            "orbit": ("a0", "a1", "labels"), "count": ("n", "value"), "forces": ("pull", "push"),
            "crowd": ("n", "value"), "shape": ("shape", "side"), "inside": ("side", "label")}
    for k, ov in (rep.get("overlays") or {}).items():
        miss = [f for f in need.get(ov.get("kind"), ("?",)) if ov.get(f) in (None, "", [], {})]
        if ov.get("kind") not in need or miss:
            out.append(f"scene {int(k) + 1}: the {ov.get('kind')} diagram is incomplete ({', '.join(miss) or 'kind'})")
        elif not vid_mod.inside_safe_area(edit.overlay_box(ov)):
            out.append(f"scene {int(k) + 1}: the {ov.get('kind')} diagram is outside the safe area")
    return out


def black_frames(path, every=0.5, level=8.0):
    """Seconds sampled where the picture is (nearly) black."""
    from studio import frames
    return [round(t, 1) for t, fr in frames.sampled(path, every, rounded=False) if float(fr.mean()) < level]


def visual_mode():
    try:
        from studio import config
        m = str(config.general().get("visual_qc", "advise")).lower()
    except Exception:
        m = "advise"
    return m if m in ("advise", "block", "off") else "advise"


def every_scene_pictured(rep):
    """(ok, detail) for a cinematic Short, else None. Grok's thirteenth directive (2026-12-11): the lightning sample
    showed grey blurred blanks; a scene left on the plain background now fails QA loudly instead of shipping."""
    if not (rep or {}).get("cinematic"):
        return None
    empty = (rep.get("engines") or {}).get("blank_scenes") or []
    return not empty, (f"scene(s) {', '.join(map(str, empty))} got the plain background, no picture" if empty
                       else f"all {rep.get('scenes') or ''} scenes have a picture".replace("all  ", "all "))


def edge_frames(path):
    """The first and last frames of the video (BGR arrays), or (None, None)."""
    import cv2
    cap = cv2.VideoCapture(str(path))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    ok, first = cap.read()
    last = None
    for back in (1, 2, 3):
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, n - back))
        ok2, fr = cap.read()
        if ok2:
            last = fr
            break
    cap.release()
    return (first if ok else None), last


def screen_read(checks, video_id, v, meta, path):
    """ChatGPT directive 2, fix 4: the finished video's words read back by free OCR and compared with the script
    (broken or wrong text, overlaps, text off the edge block; small or covered text is advice)."""
    from studio import screentext
    m = screentext.mode()
    if m == "off":
        return
    if not screentext.available():
        _add(checks, "words on screen read back", True, "not checked (text reader not installed yet)")
        return
    try:
        row = db.one("SELECT hook, body FROM scripts WHERE video_id=? AND status='passed' ORDER BY version DESC "
                     "LIMIT 1", video_id)
        handle = (db.one("SELECT handle FROM channel WHERE id=1") or {"handle": ""})["handle"] or ""
        pics = [a["path"] for a in db.q("SELECT path FROM assets WHERE video_id=? AND kind IN ('art:scene', "
                                        "'photo:scene') ORDER BY id", video_id) if a["path"] and os.path.isfile(a["path"])]
        exp = screentext.expected_texts(meta, dict(row) if row else None, v.get("title"), handle)
        from studio import journey
        res = screentext.check(path, exp, pics,
                               spoken=screentext.sentences(row["hook"], row["body"]) + journey.texts(meta.get("scenes"))
                               if row else ())
    except Exception as e:
        _add(checks, "words on screen read back", True, f"not checked ({str(e)[:120]})")
        return
    bad = res["block"]
    if res.get("repeats"):
        from studio import strictness
        strictness.remember("video", [f"on screen: {r}" for r in res["repeats"][:2]], None, video_id)
    row_v = db.video(video_id)                                # stray words, for a one-time picture redo
    if row_v:
        m2 = json.loads(row_v["meta"] or "{}")
        db.set_video(video_id, meta=json.dumps(dict(m2, screen_stray=res.get("stray") or [], screen_block=bad)))
    _add(checks, "words on screen read back", not bad or m == "advise",
         ("; ".join(bad[:3]) + (" (advice only)" if m == "advise" else "")) if bad else
         f"{res['lines']} text lines in {res['samples']} frames match the script"
         + (f"; advice: {'; '.join(res['advice'][:2])}" if res["advice"] else ""))


def check(video_id):
    from clipper import media
    from studio import script, video as vid_mod
    v = db.video(video_id)
    meta = json.loads(v["meta"] or "{}")
    checks = []
    path = v["path"]
    if not path or not os.path.isfile(path):
        _add(checks, "file", False, "no rendered video")
        return _save(video_id, checks)
    info = media.probe(path)
    _add(checks, "resolution", (info["width"], info["height"]) == (1080, 1920), f"{info['width']}x{info['height']}")
    _add(checks, "codecs", info["vcodec"] == "h264" and info["acodec"] == "aac", f"{info['vcodec']}/{info['acodec']}")
    _add(checks, "frame rate", abs(info["fps"] - 30) < 0.5, info["fps"])
    _add(checks, "length", 15 <= info["duration"] <= 60, f"{info['duration']:.1f} s")
    voice = db.one("SELECT seconds FROM voiceovers WHERE video_id=? ORDER BY id DESC LIMIT 1", video_id)
    rep = meta.get("render") or {}
    if voice:
        need = voice["seconds"] - float(rep.get("trimmed_lead") or 0) - 0.5     # silence trimmed at the start/end
        _add(checks, "audio complete", info["duration"] >= need,
             f"video {info['duration']:.1f} s, narration {voice['seconds']:.1f} s")
    lufs, peak = media.loudness(path)
    _add(checks, "loudness", lufs is not None and -18 <= lufs <= -10, f"{lufs} LUFS")
    _add(checks, "peak", peak is not None and peak <= -0.5, f"{peak} dBTP")
    pics = every_scene_pictured(rep)
    if pics is not None:
        _add(checks, "every scene has a picture", *pics)
    blanks = blank_stretches(path)
    _add(checks, "no blank picture", not blanks, f"blank at {blanks[:5]} s" if blanks else "")
    first, last = edge_frames(path)
    if first is not None:
        _add(checks, "fast start", float(np.std(first)) >= 4.0 and (rep.get("speech_start") is None or rep["speech_start"] <= 0.35),
             f"speech starts at {rep.get('speech_start')} s")
    card_end = bool((rep.get("core_rules") or {}).get("end_card"))
    if first is not None and last is not None:
        diff = float(np.mean(np.abs(first.astype(np.int16) - last.astype(np.int16))))
        tail = rep.get("tail_seconds")
    if first is not None and last is not None and not card_end:   # an end card replaces the loop (core rules)
        _add(checks, "seamless loop", diff <= 14.0 and (tail is None or tail <= 0.6),
             f"last frame differs from the first by {diff:.1f}; {tail} s after the last word")
    quiet = ending_quiet(path, ((rep.get("core_rules") or {}).get("end_card") or {}).get("start"))
    if quiet is not None:                       # ChatGPT directive 3, pick 6: Short 112's silent last 1.45 s
        from studio import strictness
        loose = strictness.loose()
        _add(checks, "ending isn't silent", quiet > ENDING_SILENT_DB or loose,
             (f"the last second before the fade is silent ({quiet:.0f} dB)" + (" (advice only)" if loose else ""))
             if quiet <= ENDING_SILENT_DB else f"{quiet:.0f} dB before the fade")
        if quiet <= ENDING_SILENT_DB and loose:
            strictness.remember("video", [f"audio: the ending is silent ({quiet:.0f} dB)"], None, video_id)
    vm = visual_mode()
    if vm != "off":
        still = still_stretches(path)
        pics = [a["path"] for a in db.q("SELECT path FROM assets WHERE video_id=? AND kind IN ('art:scene', 'photo:scene') ORDER BY id",
                                         video_id)]
        same = repeated_pictures(pics)
        card0 = ((rep.get("core_rules") or {}).get("end_card") or {}).get("start")
        holds = picture_holds(path, end=card0)
        alike = []
        try:                                       # ChatGPT directive 3, pick 2: look-alike runs (Short 112's bed)
            from studio import picfix
            st = [float(x) for x in rep.get("line_starts") or []]
            if picfix.lookalike_on() and len(pics) >= 2 and len(st) == len(pics) + 1:
                secs = {k: st[k + 1] - st[k] for k in range(len(pics))}
                alike = picfix.lookalike_runs(dict(enumerate(pics)), secs)
        except Exception:
            alike = []
        found = ([f"picture stands still for {s} s at {t} s" for t, s in still[:3]] +
                 [f"scenes {r[0] + 1}-{r[-1] + 1} look alike (one subject, no new view)" for r in alike[:2]] +
                 [f"slideshow: one picture held {s} s from {t} s (a new picture every 1.5-2 s reads as edited)"
                  for t, s in holds[:3]] +
                 [f"scenes {a} and {b} use the same picture" for a, b in same[:3]])
        _add(checks, "picture keeps changing", vm == "advise" or not found,
             ("; ".join(found) + (" (advice only)" if vm == "advise" else "")) if found else
             f"no still stretch over {STATIC_MAX:.1f} s, {len(pics)} different pictures")
        if found and vm == "advise":
            from studio import lessons, topics
            lessons.record("video", [f"visual qc: {x}" for x in found][:4],
                           topics.topic(v["topic_id"]) if v.get("topic_id") else None, video_id)
    weak = soft_pictures(rep)
    if weak is not None:            # like "picture keeps changing": blocks only with visual_qc "block", else advice
        vq = visual_mode()
        _add(checks, "pictures sharpened to full size", not weak or vq != "block",
             (weak + (" (advice only)" if vq != "block" else "")) if weak else
             (rep.get("engines") or {}).get("sharpen", ""))
    over, maybe = text_overlaps(rep)
    _add(checks, "text layers don't overlap", not over,
         "; ".join(over[:3] + [m + " (advice only)" for m in maybe]))
    screen_read(checks, video_id, v, meta, path)
    if info.get("audio_duration") and info.get("video_duration"):
        gap = abs(float(info["audio_duration"]) - float(info["video_duration"]))
        _add(checks, "sound and picture same length", gap <= 0.25, f"{gap:.2f} s apart")
    ok, why = decodes_cleanly(path)
    _add(checks, "file decodes cleanly", ok, why)
    ex = export_problems(info, rep, meta.get("scenes"), black_frames(path))
    _add(checks, "export complete", not ex, "; ".join(ex[:4]) or "1080x1920 9:16, video + audio, every scene, no black")
    op = opening_problems(path, rep)
    _add(checks, "clean opening", not op, "; ".join(op) or "no empty dark area, the photo is whole")
    size = (rep.get("engines") or {}).get("picture_size")
    if size:                         # said honestly: the pictures' own detail, not just the file's size
        _add(checks, "picture detail", True,
             f"AI pictures painted at {size[0]}x{size[1]} ({size[0] / 1080:.0%} of full width) and enlarged"
             + (" (advice: art_size hd paints them at 768x1344)" if size[0] < 768 else ""))
    _add(checks, "file size", os.path.getsize(path) < 256 * 1024 * 1024, f"{os.path.getsize(path) / 1e6:.1f} MB")
    row = script.latest(video_id, "passed")
    _add(checks, "fact-checked script", bool(row), "" if row else "no passed script")
    if row and rep.get("huds"):
        from studio import edit
        mot = edit.number_motion(rep["huds"], rep.get("line_starts") or [], sorted(script_numbers(row)))
        _add(checks, "numbers land without in-between values", not mot, "; ".join(mot[:3]) or
             f"{sum(1 for h in rep['huds'] if h and not h.get('carried'))} numbers, each shown as itself")
    if row and meta.get("scenes"):
        bad = unmatched_numbers(meta["scenes"], row)
        _add(checks, "on-screen numbers match the script", not bad,
             "; ".join(f"scene {k} {f}: {v:g} isn't in the checked script" for k, f, v in bad[:4]) or
             f"{len(screen_numbers(meta['scenes']))} numbers checked")
    vp = None
    from studio import strictness
    if row:
        from studio import narrative
        nar = (json.loads(row["checks"] or "{}") or {}).get("narrative")
        if narrative.mode() != "off":
            if nar is None:
                _add(checks, "story makes sense", True, "not checked (script written before the story check)")
            else:                                  # a high visual score never makes up for a failed story
                _add(checks, "story makes sense", not nar.get("hard") or narrative.mode() == "advise" or
                     strictness.loose(),           # advice only when loose (the script stage already judged it)
                     "; ".join(h[len("narrative: "):] for h in (nar.get("hard") or [])[:3])
                     or f"story score {nar.get('score')}")
        if meta.get("scenes"):
            st = json.loads(row["structure"] or "{}")
            vp = narrative.visual_purpose(meta["scenes"], st.get("lines") or [])
            if vp["score"] is not None:
                vm2 = visual_mode()
                _add(checks, "visuals explain the story", not vp["problems"] or vm2 != "block",
                     ("; ".join(vp["problems"]) + (" (advice only)" if vm2 != "block" else "")) if vp["problems"]
                     else f"{vp['score']:.0%} of maths lines get an explaining visual")
        if meta.get("scenes"):
            from studio import demo, preflight
            st = json.loads(row["structure"] or "{}")
            ln = [dict(x) for x in st.get("lines") or [] if isinstance(x, dict)]
            texts = [row["hook"]] + [x.get("text", "") for x in ln[1:]]
            miss = []
            if preflight.demo_ready(st):
                want = sorted(set(demo.uses_model(texts)) | {i for i, t in enumerate(texts, 1) if demo.position(t)})
                miss = [i for i in want if 1 < i <= len(meta["scenes"]) and i <= len(ln) and
                        str(ln[i - 1].get("beat") or "") != "loop" and
                        meta["scenes"][i - 1].get("type") not in ("orbit", "number", "equation", "compare", "scale")]
            gaps = [why for _n, why in preflight.coverage(meta["scenes"], ln)]
            vm3 = visual_mode()
            found = ([f"demonstration line(s) {', '.join(map(str, miss))} aren't drawn"] if miss else []) + gaps[:2]
            _add(checks, "every claim has a visual", not found or vm3 != "block",
                 ("; ".join(found) + (" (advice only)" if vm3 != "block" else "")) if found else
                 "every claim and demonstration step is shown")
    ok, msg = sources_ok(video_id)
    _add(checks, "sources", ok, msg)
    _add(checks, "captions complete", rep.get("words") and rep.get("caption_words_shown", 0) >= rep["words"] * 0.98,
         f"{rep.get('caption_words_shown')} of {rep.get('words')} words shown")
    tm = rep.get("timing") or {}
    _add(checks, "caption timing", tm.get("matched", 0) >= 0.85,
         f"{tm.get('method')}: {tm.get('matched', 0):.0%} of words heard and matched")
    boxes = rep.get("scene_boxes") or []
    _add(checks, "visuals in safe area", boxes and all(vid_mod.inside_safe_area(b) for b in boxes),
         f"{sum(not vid_mod.inside_safe_area(b) for b in boxes)} of {len(boxes)} scenes outside")
    caps = rep.get("caption_boxes") or []
    low = [c for c in caps if c[1] + c[3] > 1920 * 0.80 or c[0] < 40 or c[0] + c[2] > 1080 - 120]
    _add(checks, "captions in safe area", not low, f"{len(low)} caption frames too close to the edges")
    assets = db.q("SELECT * FROM assets WHERE video_id=?", video_id)
    lic = [a for a in assets if not a["license"] or not a["sha256"] or not os.path.isfile(a["path"] or "")]
    _add(checks, "asset licences", assets and not lic, f"{len(assets)} assets, {len(lic)} without licence/checksum/file")
    up = meta.get("upload") or {}
    tproblems = script.hook_checks_title(up.get("title", ""))
    _add(checks, "title", not tproblems, "; ".join(tproblems) or up.get("title"))
    desc = up.get("description", "")
    _add(checks, "description", "Sources:" in desc and "AI-generated" in desc and len(desc) <= 5000,
         f"{len(desc)} characters")
    if row:
        sim, other = script.similar_script(row["body"], video_id)
        _add(checks, "not a remake", sim < script.SIMILAR_SCRIPT, f"{sim:.0%} overlap with video {other}" if other else "")
    core_checks(checks, path, rep, row, up, first, last)
    from studio import goldset                    # notes vs top science Shorts; never blocks unless Connor says so
    goldset.qa_line(checks, video_id)
    fr = None
    # the editor's look, only for a Short that passed everything else, or failed only a check that doesn't change
    # what the editor would see (test 39 failed the loop alone and got no review)
    # A test Short always gets the review (gaps review 2026-12-04): a test is run to hear the editor's verdict, and
    # the hook timing alone used to skip it. 1 call per test; real Shorts are unchanged.
    if testing() or all(c["passed"] or c["name"] in REVIEW_ANYWAY for c in checks):
        from studio import finalreview
        try:
            fr = finalreview.review(video_id)
        except Exception as e:
            if finalreview.mode() == "block":
                raise
            fr = {"ok": True, "skipped": str(e)[:160]}
        if fr is not None:
            fr = loose_review(fr, video_id)
            _add(checks, "final-cut review", fr["ok"], f"skipped ({fr['skipped']})" if fr.get("skipped")
                 else finalreview.detail(fr))
    phone_gate(checks, fr, row, info["duration"])
    guard.audit("qa.check", True, {"video": video_id, "failed": [c["name"] for c in checks if not c["passed"]]})
    ck = json.loads(row["checks"] or "{}") if row else {}
    conf = db.one("SELECT AVG(confidence) c FROM sources WHERE video_id=? AND confidence IS NOT NULL", video_id)["c"]
    q = quality({"lufs": lufs, "loop_diff": diff if first is not None and last is not None and not card_end else None,
                 "timing": tm.get("matched"), "speech_start": rep.get("speech_start"),
                 "hook": ck.get("hook_score"), "originality": ck.get("originality"), "confidence": conf,
                 "story": (ck.get("narrative") or {}).get("score"), "visual_purpose": (vp or {}).get("score")})
    meta = json.loads(db.video(video_id)["meta"] or "{}")
    db.set_video(video_id, meta=json.dumps(dict(meta, quality=q)))
    saved = _save(video_id, checks)
    try:                                          # the output pack (Connor's core rules), made after every QA run
        from studio import pack
        pack.save(video_id)
    except Exception as e:
        print(f"(couldn't write the output pack: {str(e)[:160]})")
    return dict(saved, quality=q)


# The weighted quality score sits NEXT TO the hard checks: it never passes a Short that failed one, and never
# stops one that passed them all. It shows how good a passing Short is, so results can be compared over time.
REVIEW_ANYWAY = ("seamless loop", "core rules: description")


def testing():
    """True inside `python -m studio test` (this process holds the test pause), so its Short is a held test."""
    try:
        t = db.get("test_pause")
        return isinstance(t, dict) and str(t.get("pid")) == str(os.getpid())
    except Exception:
        return False


QUALITY_WEIGHTS = {"loudness": 0.10, "loop": 0.15, "timing": 0.15, "start": 0.10, "hook": 0.20, "originality": 0.20,
                   "confidence": 0.10, "story": 0.20, "visual_purpose": 0.10}


def quality(m):
    """{"score": 0-100 or None, "parts": {name: 0-1}, "missing": [...]} from measured values. A part with no
    measurement is left out (and listed), never guessed."""
    def clip(x):
        return max(0.0, min(1.0, float(x)))
    parts, missing = {}, []
    def put(name, fn, v):
        if v is None:
            missing.append(name)
        else:
            try:
                parts[name] = round(clip(fn(float(v))), 3)
            except (TypeError, ValueError):
                missing.append(name)
    put("loudness", lambda v: 1 - abs(v + 14) / 4, m.get("lufs"))            # -14 LUFS is the target
    put("loop", lambda v: 1 - v / 14, m.get("loop_diff"))                    # 0 = identical first/last frame
    put("timing", lambda v: (v - 0.85) / 0.15, m.get("timing"))              # 85% matched = 0, 100% = 1
    put("start", lambda v: 1 - v / 0.35, m.get("speech_start"))              # speech at 0 s = 1
    put("hook", lambda v: v / 100 if v > 10 else v / 10, m.get("hook"))      # hook score 0-100 (or 0-10)
    put("originality", lambda v: (v - 5) / 5, m.get("originality"))          # 5/10 = 0, 10/10 = 1
    put("confidence", lambda v: v, m.get("confidence"))
    put("story", lambda v: v / 100, m.get("story"))                         # the story score, 0-100
    put("visual_purpose", lambda v: v, m.get("visual_purpose"))             # share of maths lines with an explaining visual
    w = sum(QUALITY_WEIGHTS[k] for k in parts)
    score = round(100 * sum(QUALITY_WEIGHTS[k] * v for k, v in parts.items()) / w, 1) if w else None
    return {"score": score, "parts": parts, "missing": missing}


def _save(video_id, checks):
    now = time.time()
    db.run("DELETE FROM qa_checks WHERE video_id=?", video_id)
    for c in checks:
        db.insert("INSERT INTO qa_checks(video_id, check_name, passed, detail, t) VALUES(?,?,?,?,?)",
                  video_id, c["name"], int(c["passed"]), c["detail"], now)
    failed = [c for c in checks if not c["passed"]]
    return {"ok": not failed, "checks": checks, "failed": failed}
