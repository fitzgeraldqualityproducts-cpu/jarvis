"""Smart 9:16 framing: find the faces, follow whoever is talking, never cut off a head.

1. Sample the clip 5 times a second and find faces (OpenCV's YuNet face model, about 230 KB,
   downloaded once; the built-in Haar detector if that fails).
2. Link faces over time into tracks (people), dropping one-off false detections.
3. Who's talking: mouth-area movement per face while there's speech, plus the transcript's speaker
   turns. Shots switch only when someone else clearly takes over (no jitter).
4. Pick a layout for the clip:
     track   one person: a 9:16 window that glides smoothly to keep the speaker centred
             (a little closer when the face is small: the "podcast"/speaker-focused framing)
     split   two people trading lines quickly: both stacked, top and bottom
     stack   streamer layout (small facecam that stays put + gameplay): facecam on top, game below. The facecam is
             found by a small face that doesn't move, and by the edges of its box (what's inside the box hardly
             changes, the game around it does). Faces in the game don't count. Where it sits is remembered for the
             other clips of the same video and channel, so a clip where the streamer looks away is framed the same.
     gameplay no faces but the action is in one area: a window that follows the movement, slowly
     fit     no clear faces and action everywhere (screens, slides): the whole frame over a blurred copy
   Shot changes are detected so the camera cuts with the video instead of panning across a cut.
   The editor can force a layout or frame the clip by hand (position and zoom).
   Vertical videos are just scaled.
The plan is saved per clip and render.py follows it frame by frame."""
import urllib.request

import numpy as np

from clipper import MODELS, media

YUNET = MODELS / "face_detection_yunet_2023mar.onnx"
YUNET_URLS = ["https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/"
              "face_detection_yunet_2023mar.onnx",
              "https://huggingface.co/opencv/face_detection_yunet/resolve/main/face_detection_yunet_2023mar.onnx",
              "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"]
SAMPLE_FPS = 5
ANALYSIS_W = 640
_det = {}


def _cv2():
    import cv2
    return cv2


def detector(w, h):
    cv2 = _cv2()
    if "kind" not in _det:
        try:
            if not YUNET.exists():
                MODELS.mkdir(exist_ok=True)
                try:
                    import ssl
                    import certifi
                    ctx = ssl.create_default_context(cafile=certifi.where())
                except Exception:
                    ctx = None
                data = b""
                for url in YUNET_URLS:
                    try:
                        req = urllib.request.Request(url, headers={"User-Agent": "jarvis-clipper"})
                        data = urllib.request.urlopen(req, timeout=60, context=ctx).read()
                    except Exception:
                        data = b""
                    if len(data) > 100000:
                        break
                if len(data) < 100000:
                    raise RuntimeError("couldn't download the face model")
                YUNET.write_bytes(data)
            _det["yunet"] = cv2.FaceDetectorYN.create(str(YUNET), "", (w, h), 0.6, 0.3, 50)
            _det["kind"] = "yunet"
        except Exception as e:
            print(f"(clipper: using the basic face detector: {e})")
            _det["haar"] = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
            _det["kind"] = "haar"
    if _det["kind"] == "yunet":
        _det["yunet"].setInputSize((w, h))
    return _det["kind"]


def faces(frame):
    """[(x, y, w, h, confidence)] in the frame's pixels."""
    cv2 = _cv2()
    h, w = frame.shape[:2]
    kind = detector(w, h)
    if kind == "yunet":
        _, found = _det["yunet"].detect(frame)
        if found is None:
            return []
        return [(float(f[0]), float(f[1]), float(f[2]), float(f[3]), float(f[-1])) for f in found if f[2] > 12]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    found = _det["haar"].detectMultiScale(gray, 1.15, 6, minSize=(max(24, w // 40), max(24, w // 40)))
    return [(float(x), float(y), float(fw), float(fh), 0.8) for x, y, fw, fh in found]


def analyze(src, start, duration, progress=lambda f, d="": None):
    """Samples the clip and returns {"w", "h", "samples": [{"t", "faces": [...], "act": [...]}]}
    with times relative to `start` and coordinates normalised 0..1."""
    cv2 = _cv2()
    reader = media.FrameReader(src, start, duration, SAMPLE_FPS, max_h=ANALYSIS_W, max_w=ANALYSIS_W)
    samples, prev = [], None
    acc = moved = None                           # the average picture, and how much each spot changes: for the facecam's box
    try:
        k = 0
        while True:
            frame = reader.read()
            if frame is None:
                break
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if acc is None:
                acc, moved = np.zeros(gray.shape, np.float32), np.zeros(gray.shape, np.float32)
            acc += gray
            if prev is not None and prev.shape == gray.shape:
                moved += cv2.absdiff(gray, prev)
            found = faces(frame)
            act = []
            for (x, y, fw, fh, _) in found:
                mx0, my0 = int(x + fw * 0.2), int(y + fh * 0.6)          # mouth/jaw area
                mx1, my1 = int(x + fw * 0.8), int(min(gray.shape[0], y + fh * 1.05))
                if prev is not None and mx1 > mx0 + 2 and my1 > my0 + 2:
                    a = cv2.resize(gray[max(0, my0):my1, max(0, mx0):mx1], (24, 12)).astype(np.float32)
                    b = cv2.resize(prev[max(0, my0):my1, max(0, mx0):mx1], (24, 12)).astype(np.float32)
                    act.append(float(np.mean(np.abs(a - b))))
                else:
                    act.append(0.0)
            motion, cut = None, False
            if prev is not None and prev.shape == gray.shape:
                diff = cv2.GaussianBlur(cv2.absdiff(gray, prev), (9, 9), 0).astype(np.float32)
                col = diff.mean(axis=0)
                total = float(col.sum())
                if total > 1e-3:
                    xs = np.arange(len(col)) / max(1, len(col) - 1)
                    cx = float((col * xs).sum() / total)
                    spread = float(np.sqrt((col * (xs - cx) ** 2).sum() / total))
                    motion = [round(cx, 4), round(spread, 4), round(float(diff.mean()), 3)]
                h1 = cv2.calcHist([gray], [0], None, [32], [0, 256])
                h0 = cv2.calcHist([prev], [0], None, [32], [0, 256])
                cut = float(cv2.compareHist(h0, h1, cv2.HISTCMP_BHATTACHARYYA)) > 0.45      # a new shot
            samples.append({"t": round(k / SAMPLE_FPS, 3),
                            "faces": [(x / reader.w, y / reader.h, fw / reader.w, fh / reader.h, c) for x, y, fw, fh, c in found],
                            "act": act, "motion": motion, "cut": cut})
            prev = gray
            k += 1
            if k % 25 == 0:
                progress(min(0.99, k / (duration * SAMPLE_FPS)), "finding faces")
    finally:
        reader.close()
    out = {"w": reader.w, "h": reader.h, "samples": samples}
    try:
        out["cams"] = _cams(out, acc / max(1, k), moved / max(1, k - 1)) if k >= 10 else []
    except Exception as e:                       # framing still works without it (the corner rule)
        print(f"(clipper: couldn't look for a facecam box: {e})")
        out["cams"] = []
    return out


# ---------- the streamer's facecam ----------

CAM_MAX = 0.16            # a facecam's face is small: under this share of the picture's width
CAM_STILL = (0.03, 0.045)  # and stays put: how far its middle may wander (share of width, of height)


def steady_small(trs, n, share=0.3):
    """Small faces that stay in one place for a good part of the clip and aren't in the middle of the picture:
    what a facecam looks like. A face in the game moves with the game and comes and goes."""
    out = []
    for t in trs:
        boxes = list(t["boxes"].values())
        if len(boxes) < max(3, n * share) or t["size"] >= CAM_MAX:
            continue
        if float(np.std([b[0] for b in boxes])) > CAM_STILL[0] or float(np.std([b[1] for b in boxes])) > CAM_STILL[1]:
            continue
        if 0.36 < t["x"] < 0.64 and 0.25 < t["y"] < 0.75:
            continue
        out.append(t)
    return sorted(out, key=lambda t: -len(t["boxes"]))


def _corner(t):
    return (t["x"] < 0.3 or t["x"] > 0.7) and (t["y"] < 0.33 or t["y"] > 0.67)


def _cams(analysis, mean, moved):
    """[{"x", "y", "size", "share", "rect": [x0, y0, x1, y1] or None}] for each steady small face, shares of the frame."""
    n = len(analysis["samples"])
    out = []
    for t in steady_small(tracks(analysis), n):
        boxes = list(t["boxes"].values())
        fh = float(np.median([b[3] for b in boxes]))
        out.append({"x": round(t["x"], 4), "y": round(t["y"], 4), "size": round(t["size"], 4), "share": round(len(boxes) / max(1, n), 3),
                    "rect": cam_rect(mean, moved, t["x"], t["y"], t["size"], fh)})
    return out


def cam_rect(mean, moved, cx, cy, fw, fh):
    """The facecam's box around a face at (cx, cy) with size fw x fh (all shares of the frame), from the average
    picture and from how much each spot changes. A side of the box is a long straight line that never moves, with
    the still room on its inside and the moving game on its outside; the edge of the picture counts as a side.
    None when no believable box is found (then the face alone decides)."""
    H, W = mean.shape
    X, Y, FW, FH = cx * W, cy * H, max(4.0, fw * W), max(4.0, fh * H)
    gx = np.abs(mean[:, 2:] - mean[:, :-2])          # upright lines; column j is picture column j + 1
    gy = np.abs(mean[2:, :] - mean[:-2, :])
    rows = slice(int(max(0, Y - 0.6 * FH)), int(min(H, Y + 0.5 * FH)) + 1)       # beside the head: the room, not the shoulders
    cols = slice(int(max(0, X - 0.5 * FW)), int(min(W, X + 0.5 * FW)) + 1)

    def side(line, still, start, stop, limit):
        """The nearest believable side between start (by the face) and stop (far away), or the picture's edge."""
        step = 1 if stop > start else -1
        lo, hi = max(1, min(start, stop)), min(limit - 2, max(start, stop))
        if hi <= lo:
            return None
        floor = max(4.0, 3.0 * float(np.median(line[lo:hi + 1])))
        best, calm = None, []
        for j in range(start, stop + step, step):
            if j < 1 or j > limit - 2:
                break
            calm.append(float(still[j]))
            if line[j] < floor or abs(j - start) < 2:
                continue
            beyond = still[j + step * 2: j + step * (2 + max(3, int(FW * 0.5))): step] if step > 0 else \
                still[max(0, j - 2 - max(3, int(FW * 0.5))): j - 1]
            inside = float(np.median(calm[:-1])) if len(calm) > 1 else 0.0
            if len(beyond) and float(np.median(beyond)) > inside * 1.8 + 0.4:
                return j                            # still on this side, moving on the other: the box ends here
            if best is None or line[j] > line[best]:
                best = j
        if (stop <= 1 and step < 0) or (stop >= limit - 2 and step > 0):
            return 0 if step < 0 else limit - 1     # the box runs to the edge of the picture
        return best
    reach_x, reach_y = int(6 * FW), int(5 * FH)
    vline = np.percentile(gx[rows, :], 25, axis=0)          # a line that covers most of the height beside the head
    vstill = np.median(moved[rows, :], axis=0)
    hline = np.percentile(gy[:, cols], 25, axis=1)
    hstill = np.median(moved[:, cols], axis=1)
    vline = np.concatenate([[0.0], vline, [0.0]])
    hline = np.concatenate([[0.0], hline, [0.0]])
    left = side(vline, vstill, int(X - 0.55 * FW), max(1, int(X) - reach_x), W)
    right = side(vline, vstill, int(X + 0.55 * FW), min(W - 2, int(X) + reach_x), W)
    top = side(hline, hstill, int(Y - 0.55 * FH), max(1, int(Y) - reach_y), H)
    bottom = side(hline, hstill, int(Y + 0.55 * FH), min(H - 2, int(Y) + reach_y), H)
    if None in (left, right, top, bottom):
        return None
    w, h = right - left, bottom - top
    if w < 1.5 * FW or h < 1.2 * FH or not 1.0 <= w / max(1.0, h) <= 2.4:         # webcams are 4:3 or 16:9, give or take a cropped one
        return None
    box = [left / W, top / H, (right + 1) / W, (bottom + 1) / H]
    box = [0.0 if v < 0.02 else 1.0 if v > 0.98 else round(v, 4) for v in box]      # a hair from the picture's edge: it is the edge
    return box


def facecam(analysis, trs, hint=None):
    """The streamer's camera in this clip, or None: {"cam": [x, y, face width], "rect": box or None, "from": ...}.
    A steady small face in a corner counts as before. One on a side of the picture counts when its box was found.
    hint: where the camera was in other clips of this video or channel; it settles a clip where the face is seen
    too rarely (looking down, leaning out) or its box can't be made out."""
    n = len(analysis["samples"])
    for t in steady_small(trs, n):
        c = next((c for c in analysis.get("cams") or [] if abs(c["x"] - t["x"]) < 0.03 and abs(c["y"] - t["y"]) < 0.04), {})
        near = hint and abs(t["x"] - hint["cam"][0]) < 0.08 and abs(t["y"] - hint["cam"][1]) < 0.1
        if _corner(t) or c.get("rect") or near:
            return {"cam": [t["x"], t["y"], t["size"]], "rect": c.get("rect") or (hint["rect"] if near else None),
                    "from": "seen", "share": len(t["boxes"]) / max(1, n)}
    if hint:
        hx, hy, hw = hint["cam"]
        there = sum(1 for s in analysis["samples"] if any(abs(x + w / 2 - hx) < max(0.05, hw) and abs(y + h / 2 - hy) < max(0.07, hw * 1.6)
                                                           and w < CAM_MAX for x, y, w, h, _ in s["faces"]))
        if there >= max(2, n * 0.06):
            return {"cam": list(hint["cam"]), "rect": hint.get("rect"), "from": "remembered", "share": there / max(1, n)}
    return None


def tracks(analysis, min_share=0.25):
    """Links faces over time. Returns [{"id", "boxes": {sample_index: (cx, cy, w, h)}, "act": {...}}]."""
    out = []
    n = len(analysis["samples"])
    for i, s in enumerate(analysis["samples"]):
        used = set()
        for j, (x, y, w, h, c) in enumerate(s["faces"]):
            cx, cy = x + w / 2, y + h / 2
            best, bd = None, 1e9
            for t in out:
                last = max(t["boxes"])
                if i - last > SAMPLE_FPS * 2 or id(t) in used:
                    continue
                lx, ly, lw, lh = t["boxes"][last]
                d = ((cx - lx) ** 2 + (cy - ly) ** 2) ** 0.5
                if d < max(lw, w) * 1.2 and d < bd:
                    best, bd = t, d
            if best is None:
                best = {"id": len(out), "boxes": {}, "act": {}}
                out.append(best)
            used.add(id(best))
            best["boxes"][i] = (cx, cy, w, h)
            best["act"][i] = s["act"][j] if j < len(s["act"]) else 0.0
    keep = [t for t in out if len(t["boxes"]) >= max(3, n * min_share)]
    for k, t in enumerate(keep):
        t["id"] = k
        t["size"] = float(np.median([b[2] for b in t["boxes"].values()]))
        t["x"] = float(np.median([b[0] for b in t["boxes"].values()]))
        t["y"] = float(np.median([b[1] for b in t["boxes"].values()]))
    return keep


def _interp(track, n):
    """A box for every sample (holding the nearest known one through gaps)."""
    known = sorted(track["boxes"])
    out = []
    for i in range(n):
        j = min(known, key=lambda k: abs(k - i))
        out.append(track["boxes"][j])
    return out


def speaking_track(trs, n, speech, hold=1.5):
    """Which track is talking at each sample, with hysteresis. speech[i] = someone is talking."""
    if not trs:
        return [None] * n
    if len(trs) == 1:
        return [0] * n
    act = np.zeros((len(trs), n))
    for k, t in enumerate(trs):
        for i, v in t["act"].items():
            act[k, i] = v / max(0.02, t["size"])               # bigger faces move more pixels
    win = SAMPLE_FPS                                            # one-second moving average
    kernel = np.ones(win) / win
    smooth = np.vstack([np.convolve(a, kernel, mode="same") for a in act])
    cur = int(np.argmax(smooth.sum(axis=1)))
    since, out = 0, []
    for i in range(n):
        if speech[i]:
            best = int(np.argmax(smooth[:, i]))
            if best != cur and smooth[best, i] > smooth[cur, i] * 1.35 and since >= hold * SAMPLE_FPS:
                cur, since = best, 0
        since += 1
        out.append(cur)
    return out


def plan(analysis, duration, words=(), src_w=1920, src_h=1080, out_w=1080, out_h=1920, prefer=None, manual=None, hint=None):
    """Chooses the layout and makes the camera path. Returns a JSON-able plan.
    prefer: a layout to use when it fits the video ("auto"/None = choose). manual: {"x": 0..1,
    "zoom": 1..2, "layout": ...} from the editor, a fixed framing that overrides tracking. hint: where this video's
    or channel's facecam was found before (facecam())."""
    samples = analysis["samples"]
    n = len(samples)
    prefer = None if prefer in (None, "", "auto") else prefer
    aspect = src_w / max(1, src_h)
    crop_w = min(1.0, (src_h * out_w / out_h) / src_w)        # a 9:16 window's width as a share of the frame
    cuts = [round(s["t"], 2) for s in samples if s.get("cut")]
    if aspect <= out_w / out_h * 1.15:
        return {"layout": "scale", "reason": "already vertical"}
    if manual and manual.get("layout") in ("fit", "split", "stack"):
        prefer = manual["layout"]
    elif manual and manual.get("x") is not None:
        x = min(1 - crop_w / 2, max(crop_w / 2, float(manual["x"])))
        return {"layout": "track", "reason": "framed by hand", "crop_w": crop_w, "x": [round(x, 4)], "fps": SAMPLE_FPS,
                "shots": [], "speaker": [], "face_y": float(manual.get("y", 0.45)), "zoom": float(manual.get("zoom", 1.0)),
                "manual": True}
    if prefer == "fit":
        return {"layout": "fit", "reason": "whole picture (chosen)"}
    if prefer == "full":
        return {"layout": "track", "reason": "centre of the picture (chosen)", "crop_w": crop_w, "x": [0.5], "fps": SAMPLE_FPS,
                "shots": [], "speaker": [], "face_y": 0.5}
    trs = tracks(analysis)
    speech = [any(w["s"] <= s["t"] <= w["e"] + 0.3 for w in words) for s in samples] if words else [True] * n
    with_face = sum(1 for s in samples if s["faces"]) / max(1, n)
    if prefer in (None, "stack"):
        # a streamer's facecam: checked first, so faces in the game or a streamer who looks away don't send the clip
        # to "follow the speaker" (a tall slice of the corner) or to the whole picture on a blur
        cam = facecam(analysis, trs, hint)
        host = [t for t in trs if t["size"] >= CAM_MAX and len(t["boxes"]) > n * 0.5]     # somebody big on screen: not a stream layout
        if cam and (prefer == "stack" or not host):
            return {"layout": "stack", "reason": "facecam + gameplay" + (" (camera where it was before)" if cam["from"] == "remembered" else ""),
                    "cam": [round(float(v), 4) for v in cam["cam"]], "rect": cam["rect"], "top_share": 0.36,
                    "found": cam["from"], "seen": round(cam["share"], 3)}
    if prefer == "gameplay" or not trs or with_face < 0.4:
        follow = _motion_path(samples, crop_w)
        if follow and (prefer == "gameplay" or follow["steady"]):
            return {"layout": "track", "reason": "following the action (no steady faces)" if prefer != "gameplay"
                    else "following the action (chosen)", "crop_w": crop_w, "x": follow["x"], "fps": SAMPLE_FPS,
                    "shots": cuts, "speaker": [], "face_y": 0.5, "gameplay": True}
        return {"layout": "fit", "reason": "no steady faces, action spread across the screen"}
    big = [t for t in trs if t["size"] >= 0.035]
    who = speaking_track(big or trs, n, speech)
    people = big or trs
    if len(people) >= 2 and prefer in (None, "split", "podcast"):
        switches = sum(1 for a, b in zip(who, who[1:]) if a != b)
        both = sum(1 for s in samples if len(s["faces"]) >= 2) / max(1, n)
        if both > 0.7 and (prefer == "split" or (prefer is None and switches / max(1.0, duration) > 1 / 4.0)):
            order = sorted(range(len(people)), key=lambda k: people[k]["x"])[:2]
            return {"layout": "split", "reason": "two people trading lines",
                    "people": [[people[k]["x"], people[k]["y"], people[k]["size"]] for k in order]}
    # one window following the speaker, smoothed
    crop_w = (src_h * out_w / out_h) / src_w                  # crop width as a share of the frame width
    paths = [_interp(t, n) for t in people]
    target = []
    for i in range(n):
        k = who[i] if who[i] is not None else 0
        target.append(paths[k][i][0])
    scene = [bool(s.get("cut")) for s in samples]
    xs = _smooth_path(target, crop_w, cuts=scene)
    shots = [i for i in range(1, n) if who[i] != who[i - 1]]
    face_y = round(float(np.median([t["y"] for t in people])), 3)
    zoom = 1.0
    if prefer == "podcast" or (prefer is None and len(people) == 1 and float(np.median([t["size"] for t in people])) < 0.09):
        zoom = 1.15                         # speaker-focused: a little closer on a small, far-away face
    return {"layout": "track", "reason": f"following the speaker ({len(people)} on screen)" + (", closer" if zoom > 1 else ""),
            "crop_w": crop_w, "x": [round(x, 4) for x in xs], "fps": SAMPLE_FPS,
            "shots": sorted(set([round(i / SAMPLE_FPS, 2) for i in shots] + cuts)),
            "speaker": who, "face_y": face_y, "zoom": zoom}


def _motion_path(samples, crop_w):
    """For gameplay and other faceless video: a camera that follows where the action is (frame
    differences), smoothed hard so it never whips around. steady = the action mostly fits the window."""
    pts = [s.get("motion") for s in samples]
    known = [p for p in pts if p and p[2] > 0.4]
    if len(known) < max(3, len(samples) * 0.3):
        return None
    target, last = [], float(np.median([p[0] for p in known]))
    for p in pts:
        if p and p[2] > 0.4:
            last = p[0]
        target.append(last)
    xs = _smooth_path(target, crop_w, dead=0.12, ease=0.08, cuts=[bool(s.get("cut")) for s in samples])
    spread = float(np.median([p[1] for p in known]))
    return {"x": [round(x, 4) for x in xs], "steady": spread < crop_w * 0.45}


def _smooth_path(target, crop_w, dead=0.06, ease=0.18, cuts=None):
    """Camera centre over time: holds still inside a dead zone, eases toward the speaker otherwise,
    and jumps (a cut, never a pan) when the speaker changes to someone far away or the shot changes."""
    half = crop_w / 2
    x = min(1 - half, max(half, target[0] if target else 0.5))
    out = []
    for i, t in enumerate(target):
        t = min(1 - half, max(half, t))
        if (cuts and i < len(cuts) and cuts[i]) or abs(t - x) > crop_w * 0.9:
            x = t                                   # a different person: cut, don't pan across
        elif abs(t - x) > dead * crop_w:
            x += (t - x) * ease
        out.append(x)
    return out


def camera_at(p, t):
    """Camera centre x (0..1) at time t (seconds into the clip) for a track plan."""
    xs = p["x"]
    if not xs:
        return 0.5
    f = t * p["fps"]
    i = int(f)
    if i >= len(xs) - 1:
        return xs[-1]
    a = f - i
    if abs(xs[i + 1] - xs[i]) > p.get("crop_w", 0.3) * 0.5:
        return xs[i] if a < 0.5 else xs[i + 1]          # a cut, not a quick pan
    return xs[i] * (1 - a) + xs[i + 1] * a


def visible_share(p, analysis):
    """For QA: how often the chosen speaker's whole face is inside the crop."""
    if p.get("layout") != "track":
        return 1.0
    trs = tracks(analysis)
    people = [t for t in trs if t["size"] >= 0.035] or trs
    n = len(analysis["samples"])
    ok = total = 0
    for i in range(n):
        k = p["speaker"][i] if i < len(p["speaker"]) else None
        if k is None or k >= len(people) or i not in people[k]["boxes"]:
            continue
        cx, _, w, _ = people[k]["boxes"][i]
        c = p["x"][i]
        total += 1
        if cx - w / 2 >= c - p["crop_w"] / 2 - 0.005 and cx + w / 2 <= c + p["crop_w"] / 2 + 0.005:
            ok += 1
    return ok / total if total else 1.0
