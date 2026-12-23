"""Read the finished video (ChatGPT directive 2, fix 4): free text reading (OCR, RapidOCR on the CPU) of the
rendered Short, so a broken or wrong label is caught by code and not only by the final reviewer (video 87's
re-render showed "THE IT").

read(path, every=0.5) -> [{"t", "text", "box", "score"}]   every text line on screen, sampled every half second
check(path, expected, pictures=(), size=(1080, 1920)) -> {"block": [...], "advice": [...], "seen": n, "lines": n}
    block   text the script never says or shows (broken, garbled or wrong), text layers on top of each other,
            text running off the edge of the frame
    advice  text too small to read on a phone, text under YouTube's buttons, writing inside an AI picture
Text that is part of a picture (a NASA photo's own lettering) is read from the source pictures first and left
alone. A problem has to show in two samples in a row, so a fade between scenes never counts.
0 Claude calls. Needs the "rapidocr" package (requirements.txt); without it the check says so and passes."""
import difflib
import re

MIN_SCORE = 0.8          # OCR lines read with less confidence than this are ignored (noise, motion blur)
MATCH = 0.8              # how close a line must be to some expected text (OCR misreads a letter now and then)
OVERLAP = 0.25           # two text lines sharing more than this share of the smaller one's area overlap
EDGE = 4                 # a text box this close to the frame's edge is cut off
SMALL_H = 26             # a text line under this many pixels tall (of 1920) is too small for a phone
UI_BOTTOM = 260          # YouTube's title and buttons cover the bottom ~260 px ...
UI_RIGHT = 130           # ... and the right ~130 px of the lower half

_ENGINE = []


def available():
    try:
        import rapidocr  # noqa: F401
        return True
    except Exception:
        return False


def engine():
    if not _ENGINE:
        import logging
        from rapidocr import RapidOCR
        logging.getLogger("RapidOCR").setLevel(logging.WARNING)
        _ENGINE.append(RapidOCR())
    return _ENGINE[0]


def ocr(image, turned=True):
    """[(text, (x0, y0, x1, y1), score)] for one picture (a path or a BGR array). turned: also look for upside-down
    writing."""
    r = engine()(image, use_cls=bool(turned))              # said every time: the engine remembers the last answer
    txts, boxes, scores = getattr(r, "txts", None), getattr(r, "boxes", None), getattr(r, "scores", None)
    if txts is None or boxes is None:
        return []
    out = []
    for t, b, s in zip(txts, boxes, scores):
        xs, ys = [p[0] for p in b], [p[1] for p in b]
        out.append((str(t), (float(min(xs)), float(min(ys)), float(max(xs)), float(max(ys))), float(s)))
    return out


def upright(image):
    """ocr() for the Short's own text, which is never upside down. The engine's guess at that turned a good "pounds"
    over and read "spunod", which failed Short 121 (2026-12-22)."""
    return ocr(image, turned=False)


def read(path, every=0.5, reader=None):
    """Every text line on screen, sampled every `every` seconds."""
    from studio import frames
    reader = reader or upright
    return [{"t": round(t, 2), "text": text, "box": box, "score": score}
            for t, fr in frames.sampled(path, every) for text, box, score in reader(fr)]


def norm(text):
    """Lower case words and numbers only ("11 MOONS," -> "11 moons"; "2,160" -> "2160"; "≈" dropped)."""
    t = str(text or "").lower().replace("’", "'")
    t = re.sub(r"(?<=\d),(?=\d{3})", "", t)
    return " ".join(re.findall(r"[a-z0-9]+(?:'[a-z]+)?(?:\.\d+)?", t))


def _digits(t):
    """The same text with number words as digits ("eleven moons" -> "11 moons"): the voice says the word, the screen
    shows the number."""
    from studio import compare
    return " ".join(str(int(compare.WORDS[w])) if w in compare.WORDS and compare.WORDS[w] >= 1 else w
                    for w in t.split())


def _close(a, b):
    return a == b or difflib.SequenceMatcher(None, a, b).ratio() >= MATCH


def matches(line, expected):
    """Is this on-screen line (normalised) a run of words from one of the expected texts?"""
    if not line:
        return True
    words = line.split()
    tight = line.replace(" ", "")
    if len(words) == 1 and len(tight) >= 4 and any(tight in e.replace(" ", "") for e in expected):
        return True                                       # the reader dropped a space ("11MOONS")
    for e in expected:
        if f" {line} " in f" {e} ":
            return True
        ew = e.split()
        for k in (len(words) - 1, len(words), len(words) + 1):
            if k <= 0 or k > len(ew):
                continue
            for i in range(0, len(ew) - k + 1):
                if _close(line, " ".join(ew[i:i + k])):
                    return True
    return False


def _area(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _shared(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / max(1.0, min(_area(a), _area(b)))


def stacked(a, b):
    """True for two lines of one text block, one above the other: the OCR boxes of a caption's lines touch (their
    outline and padding), which the lightning re-make (video 93) reported as "text overlaps" at 2.5, 6 and 18.5 s,
    though each was one caption. Text drawn over other text has its middle inside the other line."""
    ha, hb = a[3] - a[1], b[3] - b[1]
    return abs((a[1] + a[3]) / 2 - (b[1] + b[3]) / 2) >= 0.6 * max(1.0, min(ha, hb))


def _runs(times, every):
    """Times that come with another one a sample away (shown in two samples in a row)."""
    ts = sorted(set(times))
    return [t for i, t in enumerate(ts) if i + 1 < len(ts) and ts[i + 1] - t <= every * 1.5 + 1e-6]


def check(path, expected, pictures=(), size=(1080, 1920), every=0.5, reader=None, seen=None, spoken=()):
    """The finished video's text against what the Short should show. expected: every string the Short may put on
    screen (narration, titles, labels, end card). pictures: the source pictures, whose own writing is skipped.
    spoken: the narration's sentences; with them, a text block whose words come from one sentence in another order
    ("7,000 of you / more") and two blocks saying the same number with their own words at once block too (upgrade 4)."""
    W, H = size
    reader = reader or upright             # the pictures too: their lettering has to read the same in both places
    exp = [norm(e) for e in expected if norm(e)]
    exp += [d for d in (_digits(e) for e in exp) if d not in exp]
    pic_text, advice = [], []
    for p in pictures or ():
        try:
            found = [t for t, _b, s in reader(str(p)) if s >= MIN_SCORE and norm(t)]
        except Exception:
            continue
        pic_text += [norm(t) for t in found]
        if found and "art" in str(p).replace("\\", "/").split("/")[-1]:
            advice.append(f"an AI picture has writing in it (\"{found[0][:30]}\")")
    rows = seen if seen is not None else read(path, every, reader)
    rows = [r for r in rows if r["score"] >= MIN_SCORE and len(norm(r["text"]).replace(" ", "")) >= 2]
    wrong, over, cut, small, under = {}, {}, {}, {}, {}
    by_t = {}
    for r in rows:
        by_t.setdefault(r["t"], []).append(r)
        n, b = norm(r["text"]), r["box"]
        if pic_text and matches(n, pic_text):
            continue                                       # the picture's own lettering
        if not matches(n, exp):
            wrong.setdefault(r["text"].strip()[:40], []).append(r["t"])
        if b[0] <= EDGE or b[1] <= EDGE or b[2] >= W - EDGE or b[3] >= H - EDGE:
            cut.setdefault(r["text"].strip()[:40], []).append(r["t"])
        if b[3] - b[1] < SMALL_H:
            small.setdefault(r["text"].strip()[:40], []).append(r["t"])
        if b[3] > H - UI_BOTTOM or (b[2] > W - UI_RIGHT and b[1] > 0.55 * H):
            under.setdefault(r["text"].strip()[:40], []).append(r["t"])
    for t, rs in by_t.items():
        for i in range(len(rs)):
            for j in range(i + 1, len(rs)):
                if _shared(rs[i]["box"], rs[j]["box"]) > OVERLAP and not stacked(rs[i]["box"], rs[j]["box"]):
                    key = f"\"{rs[i]['text'].strip()[:24]}\" and \"{rs[j]['text'].strip()[:24]}\""
                    over.setdefault(key, []).append(t)
    block, repeats = [], []
    for text, ts in wrong.items():
        if _runs(ts, every):
            block.append(f"\"{text}\" on screen at {_runs(ts, every)[0]:g} s isn't in the script (broken or wrong text)")
    for key, ts in over.items():
        if _runs(ts, every):
            block.append(f"text overlaps at {_runs(ts, every)[0]:g} s: {key}")
    for text, ts in cut.items():
        if _runs(ts, every):
            block.append(f"\"{text}\" runs off the edge of the frame at {_runs(ts, every)[0]:g} s")
    for text, ts in small.items():
        if _runs(ts, every):
            advice.append(f"\"{text}\" is too small to read on a phone ({_runs(ts, every)[0]:g} s)")
    for text, ts in under.items():
        if _runs(ts, every):
            advice.append(f"\"{text}\" sits under YouTube's buttons ({_runs(ts, every)[0]:g} s)")
    from studio import strictness
    for text, ts in blocks_problems(by_t, spoken, pic_text).items():
        if _runs(ts, every):
            # a card and its caption both saying "launched in 1977" is a small fault: it threw away the finished Short 133
            # (2026-12-22). The plan before the render still settles these (screenplan.resolve)
            (repeats if TWICE in text and strictness.loose() else block).append(f"{text} at {_runs(ts, every)[0]:g} s")
    stray = [{"text": text, "t": _runs(ts, every)[0]} for text, ts in wrong.items() if _runs(ts, every)]
    return {"block": block[:6], "advice": (repeats + advice)[:4], "repeats": repeats[:4], "lines": len(rows), "samples": len(by_t), "stray": stray[:6]}


def blocks(rows):
    """One sample's OCR lines joined into text blocks: lines of about the same height stacked right under each other
    and sharing some width are one caption or one card ("7,000 of you" over "more"). Different sizes (a small
    label over a big number) stay apart. Returns [{"text", "box"}] top to bottom."""
    rows = sorted(rows, key=lambda r: r["box"][1])
    out = []
    for r in rows:
        b = r["box"]
        h = max(1.0, b[3] - b[1])
        best = None
        for blk in out:
            last = blk["last"]
            lh = max(1.0, last[3] - last[1])
            gap = b[1] - last[3]
            # lower-case words without tall letters ("more") read ~half as tall as "7,000 of you"; a small label
            # over a big number is ~3x smaller and stays apart. OCR boxes of stacked lines may touch or overlap a little
            if max(h, lh) / min(h, lh) <= 2.3 and -0.5 * min(h, lh) <= gap <= 0.5 * min(h, lh) and \
                    min(b[2], last[2]) - max(b[0], last[0]) > 0 and (best is None or abs(gap) < best[0]):
                best = (abs(gap), blk)
        if best:
            blk = best[1]
            blk["text"] += " " + r["text"].strip()
            blk["box"] = (min(blk["box"][0], b[0]), blk["box"][1], max(blk["box"][2], b[2]), b[3])
            blk["last"] = b
        else:
            out.append({"text": r["text"].strip(), "box": tuple(b), "last": tuple(b)})
    return [{"text": x["text"], "box": x["box"]} for x in out]


TWICE = "show the same number twice"


def blocks_problems(by_t, spoken=(), pic_text=()):
    """{problem: [times]} for jumbled blocks and repeated information (upgrade 4, Short 117)."""
    from studio import screenplan
    out = {}
    if not spoken:
        return out
    for t, rs in by_t.items():
        bl = [b for b in blocks(rs) if not (pic_text and matches(norm(b["text"]), pic_text))]
        for b in bl:
            if screenplan.out_of_order(b["text"], spoken):
                out.setdefault(f"\"{b['text'][:40]}\" puts the script's words in the wrong order", []).append(t)
        for i in range(len(bl)):
            for j in range(i + 1, len(bl)):
                a, c = bl[i], bl[j]
                # a counter holding "150 lb" beside its caption is the number hold; two phrases with the same number
                # ("7,000 of you more" and "than 7,000 of you!") are the same information twice
                if screenplan.twice(a["text"], c["text"]):
                    out.setdefault(f"\"{a['text'][:24]}\" and \"{c['text'][:24]}\" {TWICE}", []).append(t)
    return out


def sentences(*texts):
    out = []
    for t in texts:
        out += [x.strip() for x in re.split(r"(?<=[.!?])\s+", str(t or "")) if x.strip()]
    return out


def lettering(path, reader=None):
    """The writing a picture has in it (AI pictures should have none: video 102's circuit board printed "AI" on a
    chip and failed QA). [] when nothing readable is there."""
    reader = reader or ocr
    try:
        found = reader(str(path))
    except Exception:
        return []
    return [t.strip() for t, _b, sc in found if sc >= MIN_SCORE and len(re.sub(r"\W", "", norm(t))) >= 2]


CLIP_EVERY = 0.7         # seconds between the moments of a stock clip that are read


def clip_lettering(path, every=CLIP_EVERY, reader=None):
    """The writing burned into a video clip ([] when there is none, or when it can't be read). Short 119
    (2026-12-21) played two NASA explainer videos whose own subtitles ran across the screen, cut off at the edges.
    Stops at the first moment with writing: one is enough to turn the clip down."""
    if mode() == "off" or (reader is None and not available()):
        return []
    from studio import frames
    reader = reader or ocr
    try:
        for _t, fr in frames.sampled(path, every):
            found = [t.strip() for t, _b, sc in reader(fr) if sc >= MIN_SCORE and len(re.sub(r"\W", "", norm(t))) >= 2]
            if found:
                return found
    except Exception:
        pass
    return []


def expected_texts(meta, row=None, title=None, handle=None):
    """Every string the Short may show: narration, its lines, title, handle, and every string in the scenes,
    storyboard and render report (labels, counters, end card)."""
    out = []

    def walk(x, depth=0):
        if depth > 6:
            return
        if isinstance(x, str):
            if 1 < len(x) < 400 and not re.match(r"^[a-z]:[\\/]|^/|^https?:", x, re.I):
                out.append(x)
        elif isinstance(x, dict):
            for v in x.values():
                walk(v, depth + 1)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v, depth + 1)
    for k in ("scenes", "storyboard", "render", "packaging"):
        walk((meta or {}).get(k))
    from studio import journey
    out += journey.texts((meta or {}).get("scenes"))
    for ov in (((meta or {}).get("render") or {}).get("overlays") or {}).values():
        # what Short.tsx writes itself around a diagram's strings (Short 109 failed on its thermometer's "from 59°F")
        if isinstance(ov, dict) and ov.get("kind") == "thermo" and ov.get("fromText"):
            out.append(f"from {ov['fromText']}")
        if isinstance(ov, dict):
            out += [f"{m.get('text', '')} {m.get('label', '')}" for m in ov.get("marks") or [] if isinstance(m, dict)]
    if row is not None:
        out += [str(row.get("hook") or ""), str(row.get("body") or "")]
    out += [str(title or ""), str(handle or "")]
    return [t for t in out if t.strip()]


def mode():
    """Config "screen_read": block (default) | advise | off."""
    try:
        from studio import config
        v = str(config.general().get("screen_read", "block")).lower()
        return v if v in ("block", "advise", "off") else "block"
    except Exception:
        return "block"
