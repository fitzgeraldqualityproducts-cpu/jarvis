"""Camera moves through a still picture (the "2.5D" look): with the picture's depth map (studio/art.py enhance),
near things move more than far ones, so a still AI picture plays like a short camera shot.

depth_clip() renders one scene's background as a silent H.264 clip (1080x1920, 30 fps) that the Remotion
composition plays under the counter and captions. Frame 0 is exactly the still picture (so the hook's first frame
and the seamless loop still match), then the camera eases into its move. Each scene gets one of a few moves in
turn, so consecutive scenes don't feel the same. Everything is plain numpy + OpenCV on the processor."""
import math
import threading
from pathlib import Path

import numpy as np

# (name, zoom of the nearest things, sideways drift in px, vertical drift in px) at the end of the scene
MOVES = [("push in", 0.13, 0, 0), ("drift right", 0.07, 46, 0), ("rise", 0.08, 0, -40), ("drift left", 0.07, -46, 0)]
FAR_SHARE = 0.3          # far things move this share of what near things do
FOCUS = (0.5, 0.45)      # the camera pushes in towards here (fraction of width, height)


# "lively" camera (2026-12-12, after the gold set: top science Shorts move 2.8-6.3, ours 1.8, and stood still 71% of
# the time against 4-38%): the move keeps a steady speed from the first frame to the last (no slow start and stop,
# which read as a still picture), at the same speed per second however long the scene is.
# config "camera": "calm" (default, the moves above), "lively" or "brisk" (below); `--lively` tries it for one run.
LIVELY_ZOOM = 0.08       # zoom of the nearest things per second...
LIVELY_DRIFT = 45.0      # ...and sideways/vertical drift in px per second


# "brisk" camera (2026-12-12): the lively camera at twice the speed, and the push-in-only pieces drift too (video 87's
# depth pictures: movement 1.05 -> 1.80, still 70% -> 12%). config "camera": "brisk"; `--brisk` tries it for one run.
BRISK_SPEED = 2.0
BRISK_PUSH = (0.6, -0.6)  # a push-in-only piece also drifts right and up at this share of LIVELY_DRIFT


def _setting():
    try:
        from studio import config
        m = str(config.general().get("camera", "calm")).lower()
    except Exception:
        m = "calm"
    if m == "calm":
        from studio import motionpack
        if motionpack.on():
            return "brisk"            # the motion pack (Iteration 2 upgrade): every picture keeps moving
    return m


def camera_mode():
    """"lively" for the lively and brisk cameras (brisk() tells them apart), else "calm"."""
    return "lively" if _setting() in ("lively", "brisk") else "calm"


def brisk():
    return _setting() == "brisk"


def lively_move(index, j):
    """(speed, x direction, y direction) of framing j of scene index under the lively/brisk camera."""
    _, _, dx, dy = MOVES[(index + j) % len(MOVES)]
    sx, sy = (math.copysign(1.0, dx) if dx else 0.0), (math.copysign(1.0, dy) if dy else 0.0)
    if not brisk():
        return 1.0, sx, sy
    if not sx and not sy:
        sx, sy = BRISK_PUSH
    return BRISK_SPEED, sx, sy


# The first lively test (video 87, 2026-12-12) still stood still 77% of the time: one picture held 18 s, and a move
# capped and spread over the whole scene crawls. So the lively camera now re-frames the picture every SEGMENT seconds
# (a new framing, like a cut to another shot of it) and keeps the per-second speed in every segment.
SEGMENT = 2.5            # s per framing; a last piece shorter than SEGMENT_MIN joins the one before
SEGMENT_MIN = 1.0
REFRAME = [(1.0, 0, 0), (1.08, -35, 30), (1.04, 20, -30), (1.10, 0, -60)]   # (scale, x px, y px) each framing starts at


def segment(t, span):
    """(framing number, seconds into it) at t seconds into a scene of span seconds."""
    j = int(max(0.0, t) // SEGMENT)
    if j and span - j * SEGMENT < SEGMENT_MIN:
        j -= 1
    return j, max(0.0, t) - j * SEGMENT


# Short 117 (2026-12-20): "Say you weigh 150 pounds" sat over a person standing at the bottom of the picture, and the
# camera pushed in towards the middle until the person was out of shot while their "150 lb" was still up. A picture
# that shows a person pushes in towards its nearest things instead (the person, or the ground they stand on).
NEAR_SHARE = 0.1          # the nearest tenth of the picture (by its depth map) is what the camera keeps
FOCUS_X = (0.3, 0.7)      # how far the focus may move from the middle (share of width / height)
FOCUS_Y = (0.35, 0.82)


# Short 132 (2026-12-22): the nearest thing to a woman asleep in bed is her blanket, so the camera pushed in on that and
# her head left the picture within three seconds. A face, when there is one, comes before the nearest things.
FACE_SURE = 0.7           # how sure the face finder must be
FACE_TURNS = (0, -30, 30, -60, 60, -90, 90)     # degrees the picture is turned: someone lying down has a sideways face
FACE_X, FACE_Y = (0.2, 0.8), (0.12, 0.85)
_face_lock = threading.Lock()                   # the face finder is one shared object, and moves are drawn a few at once


def face_box(img):
    """(x, y, size) of the biggest face in a picture (its middle and its side, as shares of the width and height, and of
    the height), or None. The clipper's own free face finder; never downloads it, never raises."""
    try:
        import cv2
        from clipper import crop
        if not crop.YUNET.exists():
            return None
        a = np.asarray(img)[:, :, ::-1]
        k = 640.0 / a.shape[0]
        a = cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        h, w = a.shape[:2]
        side = int(math.hypot(w, h))
        found = []
        for deg in FACE_TURNS:
            m = cv2.getRotationMatrix2D((w / 2, h / 2), deg, 1.0)
            m[0, 2] += side / 2 - w / 2
            m[1, 2] += side / 2 - h / 2
            with _face_lock:
                got = crop.faces(cv2.warpAffine(a, m, (side, side)))
                if crop._det.get("kind") != "yunet":
                    return None                     # the basic one sees faces in anything
            back = cv2.invertAffineTransform(m)
            for x, y, fw, fh, sure in got:
                px, py = back @ np.array([x + fw / 2, y + fh / 2, 1.0])
                if sure >= FACE_SURE and 0 <= px <= w and 0 <= py <= h:
                    found.append((px / w, py / h, max(fw, fh) / h))
        return tuple(round(float(v), 3) for v in max(found, key=lambda f: f[2])) if found else None
    except Exception:
        return None


# Short 130's last picture (2026-12-22) was a smiling face nearly as wide as the screen already, and pushing in cut it
# off at the edge. The camera slows down on a big face, so it ends up no bigger than this.
FACE_MOST = 0.6           # of the screen's height, as the face finder measures it (it then still fits the width)
FACE_PUSH = 1.12          # but it always pushes in this much: a still picture reads as a stopped video


def face_pace(face, seconds, index):
    """How much of the lively camera's move a picture with this face gets (0 to 1): all of it for a face with room."""
    if not face:
        return 1.0
    most = 1.0
    for i in range(int(max(0.0, seconds) * 10) + 1):
        j, u = segment(i / 10, seconds)
        sp, sx, sy = lively_move(index, j)
        push = LIVELY_DRIFT * sp * u
        most = max(most, REFRAME[j % len(REFRAME)][0] * (1.0 + LIVELY_ZOOM * sp * u)
                   * (1.0 + (push * abs(sx) / 1080 + push * abs(sy) / 1920) * 2.2))
    room = max(FACE_PUSH, FACE_MOST / max(0.01, face[2]))
    return 1.0 if most <= room else (room - 1.0) / (most - 1.0)


def person_focus(img, depth, face=None):
    """Where the camera pushes in on a picture of a person: their face, else the nearest things."""
    face = face or face_box(img)
    if not face:
        return near_focus(depth)
    return min(FACE_X[1], max(FACE_X[0], face[0])), min(FACE_Y[1], max(FACE_Y[0], face[1]))


TITLE_BOX = (626, 906)    # the hook question's box, top and bottom (px of 1920; Short.tsx's TITLE_TOP)


def title_top(face):
    """The top of the hook question's box when it would cover the face (px), or None to leave it: just under the face, or
    above it when there is no room below (no other caption is up while the question is)."""
    if not face:
        return None
    half = face[2] * 1920 * 0.9                     # the face, and how big the push-in makes it (up to 1.85x)
    top, bottom = face[1] * 1920 - half, face[1] * 1920 + half
    tall = TITLE_BOX[1] - TITLE_BOX[0]
    if bottom <= TITLE_BOX[0] or top >= TITLE_BOX[1]:
        return None
    if bottom + 20 + tall <= 1500:
        return round(bottom + 20)
    return round(top - 20 - tall) if top - 20 - tall >= 200 else None


CARD_TOP = 560            # where the end card's words start (px; Short.tsx's EndCardBox and video.end_card_frame)


def card_top(face, card):
    """Where the end card's words start when they would cover the face of the person behind them (px), or None to leave
    them: under the face, or above it when there is no room below (Short 136, 2026-12-23)."""
    if not face or not card:
        return None
    lines = max(1, -(-len(str(card.get("text") or "")) // 20))              # about 20 letters fit on a line
    tall = lines * 78 + ((150 if len(str(card["sub"])) <= 9 else 104) + 50 if card.get("sub") else 0)
    half = face[2] * 1920 * 0.7                                            # with hair, chin and the slow zoom
    top, bottom = face[1] * 1920 - half, face[1] * 1920 + half
    if bottom <= CARD_TOP or top >= CARD_TOP + tall:
        return None
    if bottom + 40 + tall <= 1500:
        return round(bottom + 40)
    return round(top - 40 - tall) if top - 40 - tall >= 200 else None


def near_focus(depth):
    """(x, y) shares of the picture to push in towards: the middle of its nearest things. FOCUS when it can't tell."""
    try:
        d = np.asarray(depth, dtype=np.float32)
        if float(d.max()) - float(d.min()) < 1e-3:
            return FOCUS
        h, w = d.shape[:2]
        k = max(1, int(d.size * NEAR_SHARE))
        top = np.argpartition(d.ravel(), d.size - k)[d.size - k:]
        top = top[d.ravel()[top] > float(d.min())] if (d.ravel()[top] > float(d.min())).any() else top
        ys, xs = np.unravel_index(top, d.shape)
        return (round(min(FOCUS_X[1], max(FOCUS_X[0], float(xs.mean()) / w)), 3),
                round(min(FOCUS_Y[1], max(FOCUS_Y[0], float(ys.mean()) / h)), 3))
    except Exception:
        return FOCUS


def lively_maps(depth, t, span, index, W=1080, H=1920, grid=None, focus=None, pace=1.0):
    """cv2.remap maps for the lively camera at t seconds into a scene: framing j of the picture, moving at
    LIVELY_ZOOM / LIVELY_DRIFT per second (the move turns with each framing). t=0 is exactly the picture.
    pace: how much of the move is made (face_pace)."""
    j, u = segment(t, span)
    base, ox, oy = REFRAME[j % len(REFRAME)]
    sp, sx, sy = lively_move(index, j)
    base, ox, oy, sp = 1.0 + (base - 1.0) * pace, ox * pace, oy * pace, sp * pace
    xs, ys = grid if grid is not None else np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    near = FAR_SHARE + (1 - FAR_SHARE) * depth
    ddx = LIVELY_DRIFT * sp * u * sx
    ddy = LIVELY_DRIFT * sp * u * sy
    s = base * (1.0 + LIVELY_ZOOM * sp * u * near)
    edge = 1.0 + (abs(ddx) / W + abs(ddy) / H) * 2.2
    fx, fy = focus or FOCUS
    cx, cy = fx * W, fy * H
    mx = cx + (xs - cx) / (s * edge) - ox - ddx * (near - 0.5)
    my = cy + (ys - cy) / (s * edge) - oy - ddy * (near - 0.5)
    return mx.astype(np.float32), my.astype(np.float32)


def flat_lively(t, span, index, W=1080, H=1920):
    """(scale, x px, y px) of a picture with no depth map under the lively camera (Remotion and the classic renderer
    do the same sums)."""
    j, u = segment(t, span)
    base, ox, oy = REFRAME[j % len(REFRAME)]
    sp, sx, sy = lively_move(index, j)
    x = ox + LIVELY_DRIFT * sp * u * sx
    y = oy + LIVELY_DRIFT * sp * u * sy
    # zoomed in at least enough that the shifted picture still covers the frame (no edge ever shows)
    s = max(base * (1.0 + LIVELY_ZOOM * sp * u), 1.0 + 2.0 * abs(x) / W, 1.0 + 2.0 * abs(y) / H)
    return s, x, y


def _ease(k):
    return 0.5 - 0.5 * math.cos(math.pi * min(1.0, max(0.0, k)))


def load_depth(path, W=1080, H=1920):
    """The depth map covered to W x H like its picture, smoothed (so object edges stretch softly instead of
    tearing) and scaled 0 (far) .. 1 (near)."""
    import cv2
    from PIL import Image
    from studio import art
    d = Image.open(path)
    a = np.asarray(d).astype(np.float32)
    a = a / (65535.0 if a.max() > 255 else 255.0)
    img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    a = np.asarray(art.cover(img, W, H)).astype(np.float32) / 255.0
    a = cv2.GaussianBlur(a, (0, 0), 9)
    lo, hi = np.percentile(a, 2), np.percentile(a, 98)
    return np.clip((a - lo) / max(1e-4, hi - lo), 0, 1).astype(np.float32)


# the storyboard's camera words, as moves (a pull-out would show the picture's edges, so it pushes in gently)
BY_CAMERA = {"push-in": MOVES[0], "close-up": ("close in", 0.2, 0, 0), "pan-right": MOVES[1], "tilt-up": MOVES[2],
             "pan-left": MOVES[3], "pull-out": ("ease in", 0.06, 0, 0)}


def move_for(index, camera=None):
    return BY_CAMERA.get(str(camera or "").lower()) or MOVES[index % len(MOVES)]


def frame_maps(depth, k, move, W=1080, H=1920, grid=None, steady=False, focus=None):
    """cv2.remap maps for progress k (0..1) of a move: each output pixel looks back to where it came from.
    steady: the same speed all the way (the lively camera) instead of easing in and out."""
    _, zoom, dx, dy = move
    xs, ys = grid if grid is not None else np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    e = min(1.0, max(0.0, k)) if steady else _ease(k)
    near = FAR_SHARE + (1 - FAR_SHARE) * depth          # how strongly this pixel follows the camera
    s = 1.0 + zoom * e * near
    fx, fy = focus or FOCUS
    cx, cy = fx * W, fy * H
    # an overall zoom that keeps the frame's edges covered while things shift sideways
    edge = 1.0 + (abs(dx) / W + abs(dy) / H) * 2.2 * e
    mx = cx + (xs - cx) / (s * edge) - dx * e * (near - 0.5)
    my = cy + (ys - cy) / (s * edge) - dy * e * (near - 0.5)
    return mx.astype(np.float32), my.astype(np.float32)


# Test Short 105 (2026-12-18): the brisk camera pulled the airliner's fuselage, wings and engines apart within two
# seconds, and redrawing the picture couldn't help. A pixel only slides smoothly past its neighbours while the move's
# stretch between them stays small: 105's beach peaked near 0.2, its airliners over 3 (above 1 a picture folds).
TEAR_LIMIT = 0.25


def stretch(depth, maps):
    """How much the depth part of a move stretches the picture at its worst spots (99.5th percentile, per px).
    maps(depth) -> the cv2.remap maps at the move's furthest point."""
    a, b = maps(depth), maps(np.full_like(depth, float(depth.mean())))
    worst = 0.0
    for m, flat in zip(a, b):
        gy, gx = np.gradient(m - flat)
        worst = max(worst, float(np.percentile(np.hypot(gx, gy), 99.5)))
    return worst


def whole_objects(depth, seconds, index, move, steady, W=1080, H=1920, grid=None, focus=None, pace=1.0):
    """The depth map with its near/far difference reduced just enough that no object tears during the move. The
    camera moves as fast as before; only how far near things slide past far ones changes. Smooth scenes (a beach, a
    landscape) come back as they were."""
    if steady:                                # the end of every framing; a joined last piece runs the longest
        ends, j0, t = [], 0, 0.0
        while t < seconds:
            j, _ = segment(t, seconds)
            if j != j0:
                ends.append(t - 0.05)
                j0 = j
            t += 0.05
        at = ends + [max(0.0, seconds - 1e-3)]
        each = [lambda d, t=t: lively_maps(d, t, seconds, index, W, H, grid, focus, pace) for t in at]
    else:
        each = [lambda d: frame_maps(d, 1.0, move, W, H, grid, focus=focus)]
    worst = max(stretch(depth, f) for f in each)
    if worst <= TEAR_LIMIT:
        return depth
    mid = float(depth.mean())
    return (mid + (depth - mid) * (TEAR_LIMIT / worst)).astype(np.float32)


def depth_clip(img, depth, seconds, index, out, fps=30, shade=None, camera=None, keep_near=False):
    """Writes the scene's camera move to out (MP4, no sound). img: PIL RGB W x H (unshaded); depth: load_depth();
    shade: the cinematic look's (H, W, 1) shade, put on after the move so it stays behind the counter and caption.
    keep_near: the picture shows a person: the camera pushes in towards their face, or its nearest things (person_focus).
    Returns out."""
    import cv2
    from clipper import media
    import subprocess
    a = cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)
    H, W = a.shape[:2]
    grid = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    move = move_for(index, camera)
    steady = camera_mode() == "lively"
    n = max(1, int(math.ceil(seconds * fps)))
    face = face_box(img) if keep_near else None
    focus = person_focus(img, depth, face) if keep_near else None
    pace = face_pace(face, seconds, index)
    depth = whole_objects(depth, seconds, index, move, steady, W, H, grid, focus, pace)
    keep = None if shade is None else (1.0 - shade)
    enc = media.h264_args(17)                 # the graphics card's encoder when it works, else the processor
    proc = media.popen(["-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", fps, "-i", "-",
                        "-an"] + enc + ["-pix_fmt", "yuv420p",
                        "-r", fps, "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for f in range(n):
            if f == 0:
                fr = a
            else:
                if steady:
                    mx, my = lively_maps(depth, f / fps, seconds, index, W, H, grid, focus, pace)
                else:
                    mx, my = frame_maps(depth, f / max(1, n - 1), move, W, H, grid, focus=focus)
                fr = cv2.remap(a, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT101)
            if keep is not None:
                fr = np.clip(fr.astype(np.float32) * keep, 0, 255).astype(np.uint8)
            proc.stdin.write(np.ascontiguousarray(fr).tobytes())
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        code = proc.wait()
    if code != 0 or not Path(out).exists():
        if media.encoder_name(enc) == "nvenc":
            media.nvenc_failed()              # the next try (and every later clip) uses the processor
        raise media.MediaError("the camera-move clip didn't encode: " + proc.stderr.read().decode("utf-8", "replace")[-300:])
    return Path(out)
