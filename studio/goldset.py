"""The gold standard: top science Shorts from other channels, measured, and every studio Short scored against them.

Connor's pick 2 (2026-12-12). The studio's rules came from directives and test samples; this adds a yardstick taken
from Shorts real viewers already watch. About 10 reference Shorts are measured on this computer with free local tools
(ffmpeg, OpenCV, the clipper's Whisper), and only their numbers are kept:

  length          seconds
  pace            words per second while talking
  speech start    seconds before the first word
  hook            words in the first sentence, and when it ends
  cuts            picture cuts per second, average shot length, the first cut
  picture change  how much the picture moves, and the share of time it stands still
  captions        on-screen text: how often, how tall, how far down the screen (an estimate from the picture)
  loudness        LUFS

The reference video is downloaded to a temporary folder (D: on the PC), measured and deleted at once. It is never
kept, edited, shown or uploaded. Downloads use yt-dlp as it is: nothing needing a sign-in, members-only or protected
is fetched (yt-dlp stops there, and so does this).

What they say is kept too (Connor, 2026-12-12): each reference's hook, where its big moment lands, and how it ends,
read from its transcript by code. The writer sees the shape and the 3 most-viewed hooks as inspiration (config
"gold_examples", default 3, 0 = off); a hook that shares 5+ words in a row with one of theirs is sent back.

Scoring never blocks a Short: config "studio": {"goldset": "advise"} (the default) adds a QA line with the notes,
"off" skips it. Only "block" (after Connor's OK) would fail QA when the score is under "goldset_min" (default 50).
No Claude calls, nothing paid.

  python -m studio goldset                 the benchmark and the measured references
  python -m studio goldset pick [--n 10]   finds top narrated science explainers (YouTube research key, ~6 searches)
  python -m studio goldset pick --add [--fresh]   measures them until n narrated ones are kept (--fresh: start over)
  python -m studio goldset add <url|file>  measures one reference (or several)
  python -m studio goldset remove <id>     drops one reference
  python -m studio goldset score <video>   scores a studio Short against the benchmark"""
import json
import os
import re
import shutil
import tempfile
import time
from pathlib import Path

import numpy as np

from studio import db

KEY = "goldset_refs"           # kv: {ref id: {"source", "title", "channel", "views", "measured", "m": {metric: value}}}
MIN_REFS = 5                   # fewer measured references than this: no benchmark yet (notes say so)

# metric: (plain name, unit, how to show it). The order is the order notes are listed in.
METRICS = {
    "seconds": ("length", "s", "{:.1f} s"),
    "pace": ("talking pace", "words/s", "{:.2f} words/s"),
    "speech_start": ("first word", "s", "at {:.2f} s"),
    "hook_words": ("hook length", "words", "{:.0f} words"),
    "hook_end": ("hook finished", "s", "by {:.1f} s"),
    "cuts_per_s": ("cuts", "per s", "{:.2f} cuts a second"),
    "shot_s": ("average shot", "s", "{:.1f} s a shot"),
    "first_cut": ("first cut", "s", "at {:.1f} s"),
    "motion": ("picture movement", "", "{:.1f}"),
    "still_share": ("picture standing still", "", "{:.0%} of the time"),
    "text_share": ("captions on screen", "", "{:.0%} of the time"),
    "caption_h": ("caption size", "", "{:.1%} of the screen height"),
    "caption_y": ("caption height on screen", "", "{:.0%} down"),
    "lufs": ("loudness", "LUFS", "{:.1f} LUFS"),
}
# how much each counts in the 0-100 score (pace, cuts and hook matter most for holding viewers)
WEIGHTS = {"seconds": 1.0, "pace": 2.0, "speech_start": 1.0, "hook_words": 1.5, "hook_end": 1.5, "cuts_per_s": 2.0,
           "shot_s": 1.0, "first_cut": 1.0, "motion": 1.0, "still_share": 1.0, "text_share": 0.5, "caption_h": 1.0,
           "caption_y": 0.5, "lufs": 0.5}
BAND = (0.15, 0.85)            # inside the 15th-85th percentile of the references = like the gold set

# narrated science explainers, like the studio's own Shorts (Connor, 2026-12-12: not kids' experiments or hacks)
QUERIES = ("science explained", "physics explained", "space explained", "why does science", "how big is space",
           "what would happen if science")
SKIP_TITLE = re.compile(r"\b(hacks?|experiments?|magic|diy|prank|satisfying|tricks?|challenge|stunts?|"
                        r"at home|kids|baba|asmr)\b", re.I)
NARRATED_WORDS = 25            # a reference needs at least this many spoken words...
NARRATED_PACE = 1.5            # ...at this pace or faster: talking all the way through, not a line or two over music
STILL_DIFF = 1.0               # same as qa.STATIC_DIFF: frame changes under this count as standing still
CUT_LEVEL = 27.0               # PySceneDetect's ContentDetector default: average HSV change for a cut
ADAPT_MIN = 9.0                # ...or at least this, and ADAPT_RATIO times the change around it (fades, soft cuts)
ADAPT_RATIO = 5.0
MIN_SHOT = 0.4                 # s: two cuts closer than this are one (a crossfade's frames)


def mode():
    try:
        from studio import config
        m = str(config.general().get("goldset", "advise")).lower()
    except Exception:
        m = "advise"
    return m if m in ("off", "advise", "block") else "advise"


def refs():
    return db.get(KEY, {}) or {}


def _save_refs(r):
    db.put(KEY, r)


# ---------- measuring a video (no network, no Claude) ----------

def find_cuts(changes, fps):
    """Cut times from the frame-to-frame picture change: a hard cut (PySceneDetect's ContentDetector level), or a
    clear jump over the change around it (its AdaptiveDetector idea), which also catches the studio's short
    crossfades. Frames closer than MIN_SHOT make one cut."""
    ch = np.asarray(changes, float)
    cuts = []
    for i, c in enumerate(ch):
        t = (i + 1) / fps
        if t < MIN_SHOT:
            continue
        lo, hi = max(0, i - int(fps * 0.5)), min(len(ch), i + int(fps * 0.5) + 1)
        around = np.concatenate([ch[lo:max(lo, i - 2)], ch[min(hi, i + 3):hi]])
        base = float(np.median(around)) if len(around) else 0.0
        if c >= CUT_LEVEL or (c >= ADAPT_MIN and c >= ADAPT_RATIO * max(base, 0.5)):
            if cuts and t - cuts[-1] < MIN_SHOT:
                continue
            cuts.append(round(t, 2))
    return cuts


def picture_stats(path):
    """Cuts, movement and still share, from every frame shrunk to 72x128."""
    import cv2
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    prev_hsv = prev_g = None
    changes, moves, f = [], [], 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        small = cv2.resize(fr, (72, 128), interpolation=cv2.INTER_AREA)
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV).astype(np.float32)
        g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
        if prev_hsv is not None:
            changes.append(float(np.mean(np.abs(hsv - prev_hsv))))       # ContentDetector-style score
            moves.append(float(np.mean(np.abs(g - prev_g))))
        prev_hsv, prev_g = hsv, g
        f += 1
    cap.release()
    return {"frames": f, "fps": fps, "seconds": f / fps if fps else 0.0, "cuts": find_cuts(changes, fps),
            "moves": moves}


def caption_boxes(frame):
    """Caption-like boxes in one frame [(x, y, w, h)]: Shorts captions are bold white (or yellow) letters with a dark
    edge, so this finds bright letter strokes next to dark pixels, joins them into lines and keeps wide, short lines.
    An estimate: a white sky with dark detail can look like text."""
    import cv2
    H, W = frame.shape[:2]
    scale = 540.0 / W
    small = cv2.resize(frame, (540, int(H * scale)), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    h_, s_, v_ = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    bright = ((v_ >= 215) & (s_ <= 60)) | ((v_ >= 200) & (s_ >= 120) & (h_ >= 18) & (h_ <= 35))   # white or yellow
    dark = cv2.dilate(((v_ <= 90).astype(np.uint8)), np.ones((5, 5), np.uint8)) > 0
    edge = cv2.dilate(dark.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    letters = (bright & edge).astype(np.uint8) * 255                # bright strokes that touch a dark edge
    lines = cv2.morphologyEx(letters, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (17, 5)))
    found = cv2.findContours(lines, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = found[0] if len(found) == 2 else found[1]
    out, gh = [], small.shape[0]
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if w < 540 * 0.12 or h < gh * 0.012 or h > gh * 0.09 or w < 2.0 * h:
            continue
        fill = cv2.countNonZero(letters[y:y + h, x:x + w]) / float(w * h)
        if not 0.08 <= fill <= 0.75:                 # letters are strokes, not a solid bright patch
            continue
        out.append((x / scale, y / scale, w / scale, h / scale))
    return out


def caption_stats(path, every=0.5):
    import cv2
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    hs, ys, seen, total = [], [], 0, 0
    for f in range(0, n, max(1, int(fps * every))):
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, fr = cap.read()
        if not ok:
            continue
        total += 1
        H = fr.shape[0]
        boxes = caption_boxes(fr)
        if boxes:
            seen += 1
            x, y, w, h = max(boxes, key=lambda b: b[2] * b[3])
            hs.append(h / H)
            ys.append((y + h / 2) / H)
    cap.release()
    return {"text_share": seen / total if total else None,
            "caption_h": float(np.median(hs)) if hs else None,
            "caption_y": float(np.median(ys)) if ys else None}


TRANSCRIBE = None      # tests swap this: video path -> [{w, s, e}]


def heard_words(path):
    if TRANSCRIBE:
        return TRANSCRIBE(path)
    from clipper import media, transcribe
    tmp = Path(tempfile.mkdtemp(prefix="goldset-audio-"))
    try:
        wav = tmp / "a.wav"
        media.extract_audio(str(path), str(wav))
        r = transcribe.transcribe(str(wav))
        return r.get("words") if isinstance(r, dict) else r
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def speech_stats(words):
    words = [w for w in words or [] if str(w.get("w", "")).strip()]
    if not words:
        return {"pace": None, "speech_start": None, "hook_words": None, "hook_end": None, "words": 0}
    from clipper import transcribe
    sents = transcribe.sentences_from([dict(w) for w in words])
    span = words[-1]["e"] - words[0]["s"]
    first = sents[0] if sents else {"i0": 0, "i1": len(words) - 1, "e": words[-1]["e"]}
    return {"pace": len(words) / span if span > 0 else None, "speech_start": float(words[0]["s"]),
            "hook_words": first["i1"] - first["i0"] + 1, "hook_end": float(first["e"]), "words": len(words)}


def measure(path, words=None):
    """{metric: value or None} for one video file, all measured here."""
    from clipper import media
    pic = picture_stats(path)
    secs = pic["seconds"]
    try:
        secs = float(media.probe(str(path))["duration"]) or secs
    except Exception:
        pass
    cuts = pic["cuts"]
    m = {"seconds": secs,
         "cuts_per_s": len(cuts) / secs if secs else None,
         "shot_s": secs / (len(cuts) + 1) if secs else None,
         "first_cut": cuts[0] if cuts else secs,
         "motion": float(np.mean(pic["moves"])) if pic["moves"] else None,
         "still_share": float(np.mean([d < STILL_DIFF for d in pic["moves"]])) if pic["moves"] else None}
    m.update(caption_stats(path))
    try:
        m["lufs"], _peak = media.loudness(str(path))
    except Exception:
        m["lufs"] = None
    if words is None:
        try:
            words = heard_words(path)
        except Exception as e:
            print(f"(gold set: couldn't listen to {Path(path).name}: {str(e)[:120]})")
            words = []
    sp = speech_stats(words)
    m.update({k: sp[k] for k in ("pace", "speech_start", "hook_words", "hook_end", "words")})
    return {k: (round(float(v), 4) if v is not None else None) for k, v in m.items()}


# ---------- what they say: hook, story shape, ending (no Claude call) ----------

SUPERLATIVE = re.compile(r"\b(most|biggest|largest|fastest|hottest|coldest|deepest|heaviest|longest|smallest|ever|"
                         r"only|never|every|impossible|insane|actually|million|billion|trillion)\b", re.I)
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _size(text):
    """How big the biggest number in a sentence is (0 if none): the peak is usually the biggest reveal."""
    best = 0.0
    for n in NUMBER.findall(text):
        try:
            best = max(best, float(n.replace(",", "")))
        except ValueError:
            pass
    for w, k in (("thousand", 1e3), ("million", 1e6), ("billion", 1e9), ("trillion", 1e12)):
        if w in text.lower():
            best = max(best, k)
    return best


def ending_type(text):
    low = text.lower()
    if re.search(r"\b(comment|tell me|let me know)\b", low):
        return "comment ask"
    if re.search(r"\b(follow|subscribe|part 2|part two)\b", low):
        return "follow / part 2"
    if text.rstrip().endswith("?"):
        return "question"
    return "payoff line"


def content(words):
    """{"hook", "hook_shape", "hook_by", "sentences", "peak", "peak_at", "ending", "ending_type", "text"} from the
    words heard, or {} with no narration. peak_at = where the big moment starts, as a share of the talking time."""
    words = [w for w in words or [] if str(w.get("w", "")).strip()]
    if not words:
        return {}
    from clipper import transcribe
    from studio import rules
    sents = transcribe.sentences_from([dict(w) for w in words])
    if not sents:
        return {}
    t0, t1 = words[0]["s"], words[-1]["e"]
    span = max(t1 - t0, 0.1)
    hook = sents[0]["text"]
    body = sents[1:] or sents
    peak = max(body, key=lambda x: (_size(x["text"]), len(SUPERLATIVE.findall(x["text"])), -x["s"]))
    if not _size(peak["text"]) and not SUPERLATIVE.search(peak["text"]):
        peak = body[len(body) // 2]
    end = sents[-1]["text"]
    return {"hook": hook, "hook_shape": rules.hook_shape(hook) or "statement", "hook_by": round(sents[0]["e"], 1),
            "sentences": len(sents), "peak": peak["text"], "peak_at": round((peak["s"] - t0) / span, 2),
            "ending": end, "ending_type": ending_type(end),
            "text": " ".join(w["w"] for w in words)[:900]}


# ---------- the reference set ----------

def _temp_dir():
    from studio import videos_base, data_dir
    base = videos_base()
    if base is not None:
        try:
            p = base.parent / "goldset_tmp"
            p.mkdir(parents=True, exist_ok=True)
            return Path(tempfile.mkdtemp(dir=str(p)))
        except OSError:
            pass
    return Path(tempfile.mkdtemp(dir=str(data_dir("goldset_tmp"))))


DOWNLOAD = None        # tests swap this: (url, folder) -> (file path, info dict)


def _download(url, folder):
    if DOWNLOAD:
        return DOWNLOAD(url, folder)
    from clipper import acquire
    opts = {"outtmpl": str(Path(folder) / "ref.%(ext)s"), "merge_output_format": "mp4",
            "format": "bv*[height<=1920][ext=mp4]+ba[ext=m4a]/b[ext=mp4]/b"}
    with acquire._ydl(opts) as y:
        info = y.extract_info(url, download=True)
    files = [p for p in Path(folder).iterdir() if p.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov")]
    if not files:
        raise RuntimeError("the download gave no video file")
    return max(files, key=lambda p: p.stat().st_size), info or {}


def _ref_id(source, info):
    if info.get("id"):
        return str(info["id"])
    m = re.search(r"(?:shorts/|v=|youtu\.be/)([\w-]{6,})", source)
    return m.group(1) if m else Path(source).stem[:40]


def add(source, title="", channel="", views=None):
    """Measures one reference (a link or a file Connor saved) and keeps only its numbers. A downloaded copy is
    deleted straight after, even when measuring fails."""
    tmp = None
    try:
        if os.path.isfile(source):
            path, info = Path(source), {}
        else:
            tmp = _temp_dir()
            path, info = _download(source, tmp)
        try:
            words = heard_words(path)
        except Exception as e:
            print(f"(gold set: couldn't listen to {Path(path).name}: {str(e)[:120]})")
            words = []
        m = measure(path, words=words)
        rid = _ref_id(source, info)
        r = refs()
        r[rid] = {"source": source if not os.path.isfile(source) else Path(source).name,
                  "title": title or info.get("title") or "", "channel": channel or info.get("channel") or "",
                  "views": views if views is not None else info.get("view_count"), "measured": time.time(), "m": m,
                  "c": content(words)}
        _save_refs(r)
        return rid, r[rid]
    finally:
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)


def english_title(title):
    letters = [c for c in title if c.isalpha()]
    return not letters or sum(c.isascii() for c in letters) / len(letters) >= 0.9


def narrated(m):
    """True for a Short someone talks through, like ours (2 of the first 10 references had no voice at all)."""
    return (m.get("words") or 0) >= NARRATED_WORDS and (m.get("pace") or 0) >= NARRATED_PACE


def fill(cands, n=10, fresh=False, say=print):
    """Measures candidates in order until n narrated explainers are kept; the rest are measured, deleted and
    dropped. fresh=True first forgets the earlier references."""
    if fresh:
        _save_refs({})
    kept = 0
    for x in cands:
        if kept >= n:
            break
        try:
            rid, ref = add(x["url"], x["title"], x["channel"], x["views"])
        except Exception as e:
            say(f"skipped {x['url']}: {str(e)[:160]}")
            continue
        if narrated(ref["m"]):
            kept += 1
            say(f"kept {rid}: {x['title'][:60]} ({ref['m'].get('words'):.0f} words)")
        else:
            remove(rid)
            say(f"dropped {rid}: {x['title'][:60]} (not narrated: {ref['m'].get('words') or 0:.0f} words)")
    return kept


def remove(rid):
    r = refs()
    gone = r.pop(rid, None)
    _save_refs(r)
    return gone is not None


def pick(n=10, days=365, min_views=1_000_000, queries=QUERIES):
    """Top science Shorts by views from other channels, one per channel: [{url, title, channel, views, seconds}].
    Uses the studio's read-only YouTube research key (searches count in their own 100-a-day bucket)."""
    from studio import guard, ytpublic
    mine = guard.locked_channel()
    skip = set(guard.protected_channels()) | ({mine["youtube_channel_id"]} if mine else set())
    found = {}
    for q in queries:
        for it in ytpublic.search_shorts(q, days=days, order="viewCount", limit=25):
            if it["channel_id"] not in skip:
                found[it["video_id"]] = it
    stats = ytpublic.videos(list(found)) if found else {}
    best = {}
    for vid, s in stats.items():
        if vid not in found or s["channel_id"] in skip:
            continue
        if not (8 <= (s.get("seconds") or 0) <= 60) or s["views"] < min_views:
            continue
        if SKIP_TITLE.search(s.get("title") or "") or not english_title(s.get("title") or ""):
            continue
        ch = s["channel_id"]
        if ch not in best or s["views"] > best[ch]["views"]:
            best[ch] = {"url": f"https://www.youtube.com/shorts/{vid}", "title": s["title"], "channel": ch,
                        "views": s["views"], "seconds": s["seconds"]}
    return sorted(best.values(), key=lambda x: -x["views"])[:n]


# ---------- the benchmark and the score ----------

def benchmark(r=None):
    """{metric: {"low", "mid", "high", "n"}} from the measured references, or {} below MIN_REFS."""
    r = refs() if r is None else r
    if len(r) < MIN_REFS:
        return {}
    out = {}
    for k in METRICS:
        vals = [x["m"].get(k) for x in r.values() if x.get("m") and x["m"].get(k) is not None]
        if len(vals) >= MIN_REFS:
            a = np.array(vals, float)
            out[k] = {"low": float(np.quantile(a, BAND[0])), "mid": float(np.median(a)),
                      "high": float(np.quantile(a, BAND[1])), "n": len(vals)}
    return out


def _show(k, v):
    return METRICS[k][2].format(v)


def compare(m, bench=None):
    """{"score": 0-100 or None, "notes": [...], "inside": [...], "missing": [...]} for one measurement. A metric
    outside the gold band loses points by how far out it is (a full band width out = no points)."""
    bench = benchmark() if bench is None else bench
    if not bench:
        return {"score": None, "notes": [f"no gold set yet (needs {MIN_REFS}+ measured reference Shorts)"],
                "inside": [], "missing": list(METRICS)}
    got = w_sum = 0.0
    notes, inside, missing = [], [], []
    for k, b in bench.items():
        v = m.get(k)
        if v is None:
            missing.append(k)
            continue
        w = WEIGHTS.get(k, 1.0)
        width = max(b["high"] - b["low"], abs(b["mid"]) * 0.1, 1e-6)
        if v < b["low"]:
            off, word = (b["low"] - v) / width, "lower"
        elif v > b["high"]:
            off, word = (v - b["high"]) / width, "higher"
        else:
            off, word = 0.0, ""
        got += w * max(0.0, 1.0 - off)
        w_sum += w
        if off:
            notes.append(f"{METRICS[k][0]} {_show(k, v)}, {word} than the gold set "
                         f"({_show(k, b['low'])} to {_show(k, b['high'])}, middle {_show(k, b['mid'])})")
        else:
            inside.append(k)
    return {"score": round(100 * got / w_sum, 1) if w_sum else None, "notes": notes, "inside": inside,
            "missing": missing}


def score_video(video_id, save=True):
    """Measures a rendered studio Short the same way as the references and compares it. Saved in the video's meta
    as "goldset" (score, notes, numbers)."""
    v = db.video(video_id)
    if not v or not v["path"] or not os.path.isfile(v["path"]):
        return {"score": None, "notes": ["no rendered video"], "inside": [], "missing": list(METRICS)}
    bench = benchmark()
    if not bench:
        return compare({}, bench)
    m = measure(v["path"])
    res = dict(compare(m, bench), m=m, refs=len(refs()), t=time.time())
    if save:
        meta = json.loads(db.video(video_id)["meta"] or "{}")
        db.set_video(video_id, meta=json.dumps(dict(meta, goldset=res)))
    return res


def qa_line(checks, video_id):
    """The QA line: always passes unless goldset is "block" (Connor's OK) and the score is under goldset_min."""
    md = mode()
    if md == "off":
        return None
    try:
        res = score_video(video_id)
    except Exception as e:
        checks.append({"name": "gold set", "passed": True, "detail": f"not measured ({str(e)[:160]})"})
        return None
    s = res.get("score")
    try:
        from studio import config
        floor = float(config.general().get("goldset_min", 50))
    except Exception:
        floor = 50.0
    ok = md != "block" or s is None or s >= floor
    head = f"{s:.0f}/100 like the gold set" if s is not None else "no score"
    tail = "" if md == "block" else " (advice only)"
    body = "; ".join(res.get("notes", [])[:4]) or "every measure inside the gold set's range"
    checks.append({"name": "gold set", "passed": bool(ok), "detail": f"{head}: {body}{tail}"[:400]})
    return res


# ---------- for the writer: their hooks and story shapes (Connor, 2026-12-12) ----------

def example_count():
    try:
        from studio import config
        n = config.general().get("gold_examples", 3)
    except Exception:
        n = 3
    try:
        return 0 if n is False else max(0, min(5, int(n)))
    except (TypeError, ValueError):
        return 3


def best_content(n=None):
    """The n most-viewed narrated references that have a transcript: [{"title", "views", "seconds", **content}]."""
    n = example_count() if n is None else n
    got = [dict(x["c"], title=x.get("title") or "", views=x.get("views") or 0, seconds=(x.get("m") or {}).get("seconds"))
           for x in refs().values() if x.get("c") and x["c"].get("hook") and narrated(x.get("m") or {})]
    return sorted(got, key=lambda x: -x["views"])[:n]


def shape_summary(items=None):
    """Plain-words story shape of the narrated gold set, or "" without one."""
    items = [x for x in (refs().values() if items is None else items) if (x.get("c") or {}).get("hook")]
    if len(items) < 3:
        return ""
    c = [x["c"] for x in items]
    peak = float(np.median([x["peak_at"] for x in c]))
    hook_by = float(np.median([x["hook_by"] for x in c]))
    shapes = {}
    for x in c:
        shapes[x["hook_shape"]] = shapes.get(x["hook_shape"], 0) + 1
    ends = {}
    for x in c:
        ends[x["ending_type"]] = ends.get(x["ending_type"], 0) + 1
    top = lambda d: ", ".join(f"{k} {v}" for k, v in sorted(d.items(), key=lambda kv: -kv[1]))
    return (f"Across {len(c)} top narrated science Shorts: the hook is done by about {hook_by:.1f} s, the big moment "
            f"comes about {peak:.0%} of the way in, hooks are {top(shapes)}, endings are {top(ends)}.")


def prompt_text():
    """The writer's block: the shape of top science Shorts and a few of their hooks, as inspiration only. "" when
    there is no narrated gold set or gold_examples is 0."""
    n = example_count()
    if n <= 0:
        return ""
    try:
        best = best_content(n)
        summary = shape_summary()
    except Exception:
        return ""
    if not best:
        return ""
    lines = [f"- \"{x['hook']}\" ({x['hook_shape']} hook, done by {x['hook_by']:g} s; big moment {x['peak_at']:.0%} "
             f"in; ends with a {x['ending_type']}; {x['views']:,} views)" for x in best]
    return ("\n\nTOP SCIENCE SHORTS FROM OTHER CHANNELS (how they open and where their big moment lands. Learn the "
            "shape, never their words: don't reuse their phrases, topics or facts, and the rules above still decide "
            "length and ending):\n" + (summary + "\n" if summary else "") + "\n".join(lines))


def copied_hook(hook, run=5):
    """The reference hook ours shares a run of `run`+ words with, or None (inspiration, never copying)."""
    def toks(t):
        return re.findall(r"[a-z0-9']+", str(t).lower())
    mine = toks(hook)
    if len(mine) < run:
        return None
    grams = {tuple(mine[i:i + run]) for i in range(len(mine) - run + 1)}
    for x in refs().values():
        theirs = toks((x.get("c") or {}).get("hook", ""))
        if any(tuple(theirs[i:i + run]) in grams for i in range(len(theirs) - run + 1)):
            return (x.get("c") or {}).get("hook")
    return None


# ---------- text ----------

def text():
    r = refs()
    b = benchmark(r)
    lines = [f"Gold set: {len(r)} reference Shorts measured (a benchmark needs {MIN_REFS}+). "
             f"Scoring: {mode()}."]
    for rid, x in sorted(r.items(), key=lambda kv: -(kv[1].get("views") or 0)):
        views = f"{x['views']:,} views" if x.get("views") else "views unknown"
        m = x.get("m") or {}
        lines.append(f"  {rid}  {x.get('title', '')[:60]}  ({views}; {m.get('seconds') or 0:.0f} s, "
                     f"{m.get('pace') or 0:.2f} words/s, {m.get('cuts_per_s') or 0:.2f} cuts/s)")
    s_ = shape_summary(r.values())
    if s_:
        lines.append("\n" + s_)
        for x in best_content(5):
            lines.append(f"  hook: \"{x['hook'][:90]}\" ({x['hook_shape']}, by {x['hook_by']:g} s; peak "
                         f"{x['peak_at']:.0%}; {x['ending_type']})")
    if b:
        lines.append("\nThe gold band (15th to 85th percentile, middle in brackets):")
        for k, x in b.items():
            lines.append(f"  {METRICS[k][0]:<26} {_show(k, x['low'])} to {_show(k, x['high'])}  "
                         f"({_show(k, x['mid'])})")
    return "\n".join(lines)


def score_text(video_id):
    res = score_video(video_id)
    s = res.get("score")
    out = [f"Short {video_id}: " + (f"{s:.0f}/100 like the gold set" if s is not None else "no score")]
    out += [f"  - {n}" for n in res.get("notes", [])]
    if res.get("inside"):
        out.append("  Inside the gold range: " + ", ".join(METRICS[k][0] for k in res["inside"]))
    return "\n".join(out)


def main(argv):
    sub = argv[0] if argv else ""
    if sub == "pick":
        n = int(argv[argv.index("--n") + 1]) if "--n" in argv else 10
        got = pick(n=n * 3)                       # spares: Shorts without narration are dropped after measuring
        if not got:
            print("No science Shorts found over the view floor (or no YouTube research key yet).")
            return 1
        for x in got:
            print(f"{x['views']:>12,}  {x['seconds']:>3.0f} s  {x['url']}  {x['title'][:70]}")
        if "--add" in argv:
            kept = fill(got, n=n, fresh="--fresh" in argv)
            print(f"\n{kept} narrated explainers kept.\n")
            print(text())
        else:
            print("\nMeasure them with: python -m studio goldset pick --add [--fresh]   (each copy is deleted after "
                  "measuring; --fresh replaces the earlier references)")
        return 0
    if sub == "add":
        for src in [a for a in argv[1:] if not a.startswith("--")]:
            try:
                rid, x = add(src)
                print(f"measured {rid}: {x['title'][:70]}")
            except Exception as e:
                print(f"skipped {src}: {str(e)[:200]}")
        print(text())
        return 0
    if sub == "remove" and len(argv) > 1:
        print("removed" if remove(argv[1]) else "no such reference")
        return 0
    if sub == "score" and len(argv) > 1 and argv[1].isdigit():
        print(score_text(int(argv[1])))
        return 0
    print(text())
    return 0
