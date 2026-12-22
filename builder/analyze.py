"""Measures the reference on this computer (no Claude): cuts and how they're made, camera movement, colours, captions,
narration, pauses, music, sound effects, and how the pictures line up with the words. Then makes the labelled picture
sheets Claude looks at once (blueprint.py)."""
import tempfile
from pathlib import Path

import numpy as np

W, H = 72, 128
SHEET_FRAMES = 12


def watch(path):
    """One pass over every frame: cuts, how hard they are, movement, brightness and colour."""
    import cv2
    from studio import goldset
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    change, move, prev, prev_g, n = [], [], None, None, 0
    sat, val, warm, samples = [], [], [], []
    try:
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            small = cv2.resize(fr, (W, H), interpolation=cv2.INTER_AREA)
            hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV).astype(np.float32)
            g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
            if prev is not None:
                change.append(float(np.abs(hsv - prev).mean()))
                move.append(float(np.abs(g - prev_g).mean()))
            prev, prev_g = hsv, g
            if n % max(1, int(fps)) == 0:
                sat.append(float(hsv[:, :, 1].mean()) / 255)
                val.append(float(hsv[:, :, 2].mean()) / 255)
                warm.append(float(small[:, :, 2].mean() - small[:, :, 0].mean()) / 255)
                samples.append(small.reshape(-1, 3)[::7])
            n += 1
    finally:
        cap.release()
    if not n:
        raise ValueError("the video has no readable frames")
    cuts = goldset.find_cuts(change, fps)
    soft = 0
    for c in cuts:                            # a hard cut is one big jump; a fade spreads over the frames around it
        i = int(round(c * fps)) - 1
        around = change[max(0, i - 4):i + 5]
        if around and max(around) < 0.6 * sum(around):
            soft += 1
    return {"fps": round(fps, 2), "seconds": n / fps, "cuts": cuts, "soft_share": round(soft / len(cuts), 2) if cuts else 0.0,
            "motion": round(float(np.mean(move)), 2) if move else 0.0,
            "still_share": round(float(np.mean([m < goldset.STILL_DIFF for m in move])), 2) if move else 1.0,
            "saturation": round(float(np.mean(sat)), 2), "brightness": round(float(np.mean(val)), 2),
            "contrast": round(float(np.std(np.concatenate(samples))) / 255, 2),
            "warmth": round(float(np.mean(warm)), 2), "palette": palette(np.concatenate(samples))}


def palette(bgr, k=5):
    import cv2
    cv2.setRNGSeed(1)
    pts = bgr.astype(np.float32)
    k = min(k, len(np.unique(bgr, axis=0)))
    if k < 2:
        b, g, r = (int(x) for x in pts[0])
        return [f"#{r:02x}{g:02x}{b:02x}"]
    _, lab, mid = cv2.kmeans(pts, k, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0), 3,
                             cv2.KMEANS_PP_CENTERS)
    order = np.argsort(-np.bincount(lab.ravel(), minlength=k))
    return ["#%02x%02x%02x" % tuple(int(x) for x in mid[i][::-1]) for i in order]


def spans(cuts, seconds):
    edges = [0.0] + [c for c in cuts if 0 < c < seconds] + [seconds]
    return [(a, b) for a, b in zip(edges, edges[1:]) if b - a > 0.05]


def frame_at(cap, t):
    import cv2
    cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t) * 1000)
    ok, fr = cap.read()
    return fr if ok else None


def camera(a, b):
    """What the camera did between two frames of one shot: zoom in/out, pan, tilt, still or "action" (the picture
    itself changes, so it's real video or animation)."""
    import cv2
    ga, gb = (cv2.cvtColor(cv2.resize(x, (270, 480)), cv2.COLOR_BGR2GRAY) for x in (a, b))
    if float(np.abs(ga.astype(np.int16) - gb).mean()) < 1.5:
        return "still"
    pts = cv2.goodFeaturesToTrack(ga, 200, 0.01, 8)
    if pts is None or len(pts) < 12:
        return "action"
    to, ok, _ = cv2.calcOpticalFlowPyrLK(ga, gb, pts, None)
    good = ok.ravel() == 1
    if good.sum() < 12:
        return "action"
    m, inl = cv2.estimateAffinePartial2D(pts[good], to[good])
    if m is None or inl is None or inl.mean() < 0.5:
        return "action"
    zoom = float(np.hypot(m[0, 0], m[1, 0]))
    cx = m[0, 0] * 135 + m[0, 1] * 240 + m[0, 2] - 135
    cy = m[1, 0] * 135 + m[1, 1] * 240 + m[1, 2] - 240
    if zoom > 1.02:
        return "zoom in"
    if zoom < 0.98:
        return "zoom out"
    if max(abs(cx), abs(cy)) > 5:
        return "pan" if abs(cx) >= abs(cy) else "tilt"
    return "still"


def shots(path, parts):
    import cv2
    cap = cv2.VideoCapture(str(path))
    out = []
    try:
        for a, b in parts:
            d = b - a
            x, y = frame_at(cap, a + d * 0.2), frame_at(cap, a + d * 0.8)
            out.append({"s": round(a, 2), "e": round(b, 2), "camera": camera(x, y) if x is not None and y is not None
                        else "unknown"})
    finally:
        cap.release()
    return out


# ---------- sound ----------

def pitch(x, rate):
    """The voice's middle pitch in Hz (autocorrelation on loud, voiced stretches), or None."""
    n = int(rate * 0.04)
    k = len(x) // n
    if k < 10:
        return None
    fr = x[:k * n].reshape(k, n)
    e = (fr ** 2).mean(axis=1)
    got = []
    lo, hi = int(rate / 400), int(rate / 70)
    for f in fr[e > np.percentile(e, 60)][:600]:
        f = f - f.mean()
        ac = np.correlate(f, f, "full")[n - 1:]
        if ac[0] <= 0:
            continue
        i = lo + int(np.argmax(ac[lo:hi]))
        if ac[i] / ac[0] > 0.4:
            got.append(rate / i)
    return round(float(np.median(got)), 0) if len(got) >= 8 else None


def listen(path, words, cuts, seconds):
    """Pace, pauses, energy, music and effects. Music and effects are estimates, and are named so."""
    from clipper import media
    from studio import goldset
    out = {"has_sound": False, "lufs": None}
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "a.wav"
        try:
            media.extract_audio(str(path), str(wav))
            x, rate = media.read_wav(str(wav))
        except Exception:
            return dict(out, **goldset.speech_stats([]))
    x = x.mean(axis=1) if x.ndim > 1 else x
    try:
        out["lufs"], _ = media.loudness(str(path))
    except Exception:
        pass
    hop = int(rate * 0.05)
    k = len(x) // hop
    if not k or float(np.abs(x).max()) < 1e-3:
        return dict(out, **goldset.speech_stats([]))
    db = 20 * np.log10(np.sqrt((x[:k * hop].reshape(k, hop) ** 2).mean(axis=1)) + 1e-6)
    talk = np.zeros(k, bool)
    for w in words:
        talk[int(w["s"] / 0.05):int(w["e"] / 0.05) + 1] = True
    out["has_sound"] = True
    gaps = [round(b["s"] - a["e"], 2) for a, b in zip(words, words[1:])]
    long = [g for g in gaps if g >= 0.35]
    out.update(goldset.speech_stats(words), pauses=len(long), longest_pause=max(gaps, default=0.0),
               silent_share=round(float((db < -50).mean()), 2))
    if talk.any():
        voice = np.concatenate([x[i * hop:(i + 1) * hop] for i in np.nonzero(talk)[0]])
        out["voice_pitch_hz"] = pitch(voice, rate)
        out["voice_swing_db"] = round(float(np.percentile(db[talk], 90) - np.percentile(db[talk], 30)), 1)
    quiet = db[~talk]
    if len(quiet) >= 4:
        level = float(np.median(quiet))
        out["music_estimate"] = bool(level > -45)
        if talk.any():
            out["music_under_voice_db"] = round(float(np.median(db[talk])) - level, 1)
    rise = np.maximum(0, np.diff(db, prepend=db[0]))
    if cuts:
        near = [rise[max(0, int(c / 0.05) - 2):int(c / 0.05) + 3].max(initial=0) for c in cuts]
        usual = float(np.percentile(rise, 90))
        out["cuts_with_a_sound_estimate"] = round(float(np.mean([v > max(6.0, usual) for v in near])), 2)
    return out


def sync(words, cuts):
    """Share of picture cuts that land within a quarter second of a new sentence or phrase."""
    if not words or not cuts:
        return None
    marks = [words[0]["s"]] + [b["s"] for a, b in zip(words, words[1:])
                               if b["s"] - a["e"] > 0.18 or str(a["w"]).rstrip().endswith((".", ",", "?", "!", ";", ":"))]
    return round(float(np.mean([min(abs(c - m) for m in marks) <= 0.25 for c in cuts])), 2)


def on_screen(path):
    """The words on screen, read by the free text reader when it's installed: [{"t", "text", "y"}] and what's typical."""
    from studio import goldset
    out = {k: (round(v, 3) if v is not None else None) for k, v in goldset.caption_stats(path).items()}
    try:
        from studio import screentext
        lines = screentext.read(path, every=0.5)
        import cv2
        cap = cv2.VideoCapture(str(path))
        h = cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 1920
        cap.release()
    except Exception:
        return dict(out, read=[])
    good = [ln for ln in lines if ln["score"] > 0.7 and any(c.isalpha() for c in ln["text"])]
    if good:
        out["words_per_line"] = round(float(np.median([len(g["text"].split()) for g in good])), 1)
        out["capitals_share"] = round(float(np.mean([g["text"].upper() == g["text"] for g in good])), 2)
    out["read"] = [{"t": g["t"], "text": g["text"][:80], "y": round((g["box"][1] + g["box"][3]) / 2 / h, 2)}
                   for g in good[:80]]
    return out


# ---------- all of it ----------

def measure(path, progress=lambda s: None):
    """Everything measured, plus the transcript and where its big moment and ending are."""
    from studio import goldset
    progress("Finding the cuts, colours and movement")
    pic = watch(path)
    parts = spans(pic["cuts"], pic["seconds"])
    shot_list = shots(path, parts)
    progress("Listening to the words, voice and music")
    problem = ""
    try:
        words = [w for w in goldset.heard_words(path) or [] if str(w.get("w", "")).strip()]
    except Exception as e:
        words, problem = [], f"couldn't transcribe it: {str(e)[:160]}"
    sound = listen(path, words, pic["cuts"], pic["seconds"])
    progress("Reading the words on screen")
    text = on_screen(path)
    lengths = [b - a for a, b in parts]
    cams = [s["camera"] for s in shot_list]
    m = {"seconds": round(pic["seconds"], 2), "picture": {k: v for k, v in pic.items() if k not in ("cuts", "seconds")},
         "editing": {"cuts": len(pic["cuts"]), "cut_times": pic["cuts"][:200],
                     "cuts_per_s": round(len(pic["cuts"]) / pic["seconds"], 2),
                     "shot_average_s": round(float(np.mean(lengths)), 2), "shot_middle_s": round(float(np.median(lengths)), 2),
                     "shot_longest_s": round(max(lengths), 2), "first_cut_s": pic["cuts"][0] if pic["cuts"] else None,
                     "camera": {c: round(cams.count(c) / len(cams), 2) for c in sorted(set(cams))},
                     "cuts_on_a_phrase": sync(words, pic["cuts"])},
         "sound": sound, "screen_text": text, "shots": shot_list[:120],
         "transcript": " ".join(str(w["w"]).strip() for w in words), "story": goldset.content(words)}
    if problem:
        m["transcript_problem"] = problem
    return m


def sheets(path, measured, folder):
    """Up to three sheets of labelled frames, spread over the shots, with extra frames in the first three seconds."""
    import cv2
    parts = [(s["s"], s["e"]) for s in measured["shots"]]
    want = sorted({round(t, 2) for t in [0.05, 0.7, 1.5, 2.5] if t < measured["seconds"]} |
                  {round((a + b) / 2, 2) for a, b in parts} | {round(max(0.0, measured["seconds"] - 0.15), 2)})
    if len(want) < SHEET_FRAMES:
        want = sorted(set(want) | {round(t, 2) for t in np.linspace(0.05, measured["seconds"] - 0.15, SHEET_FRAMES)})
    most = SHEET_FRAMES * 3
    if len(want) > most:
        want = [want[i] for i in sorted(set(np.linspace(0, len(want) - 1, most).round().astype(int)))]
    cap = cv2.VideoCapture(str(path))
    tiles = []
    try:
        for t in want:
            fr = frame_at(cap, t)
            if fr is None:
                continue
            h, w = fr.shape[:2]
            s = min(300 / w, 533 / h)
            fr = cv2.resize(fr, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA)
            tile = np.full((565, 306, 3), 24, np.uint8)
            y, x = (533 - fr.shape[0]) // 2, (300 - fr.shape[1]) // 2 + 3
            tile[y:y + fr.shape[0], x:x + fr.shape[1]] = fr
            cv2.putText(tile, f"{t:.1f} s", (8, 556), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
            tiles.append(tile)
    finally:
        cap.release()
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for n in range(0, len(tiles), SHEET_FRAMES):
        part = tiles[n:n + SHEET_FRAMES]
        part += [np.full((565, 306, 3), 24, np.uint8)] * (-len(part) % 6)
        rows = [np.hstack(part[i:i + 6]) for i in range(0, len(part), 6)]
        p = folder / f"sheet_{len(out) + 1}.jpg"
        cv2.imwrite(str(p), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
        out.append(p)
    return out
