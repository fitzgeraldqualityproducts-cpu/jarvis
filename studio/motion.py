"""Camera moves through a still picture (the "2.5D" look): with the picture's depth map (studio/art.py enhance),
near things move more than far ones, so a still AI picture plays like a short camera shot.

depth_clip() renders one scene's background as a silent H.264 clip (1080x1920, 30 fps) that the Remotion
composition plays under the counter and captions. Frame 0 is exactly the still picture (so the hook's first frame
and the seamless loop still match), then the camera eases into its move. Each scene gets one of a few moves in
turn, so consecutive scenes don't feel the same. Everything is plain numpy + OpenCV on the processor."""
import math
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


def lively_maps(depth, t, span, index, W=1080, H=1920, grid=None):
    """cv2.remap maps for the lively camera at t seconds into a scene: framing j of the picture, moving at
    LIVELY_ZOOM / LIVELY_DRIFT per second (the move turns with each framing). t=0 is exactly the picture."""
    j, u = segment(t, span)
    base, ox, oy = REFRAME[j % len(REFRAME)]
    sp, sx, sy = lively_move(index, j)
    xs, ys = grid if grid is not None else np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    near = FAR_SHARE + (1 - FAR_SHARE) * depth
    ddx = LIVELY_DRIFT * sp * u * sx
    ddy = LIVELY_DRIFT * sp * u * sy
    s = base * (1.0 + LIVELY_ZOOM * sp * u * near)
    edge = 1.0 + (abs(ddx) / W + abs(ddy) / H) * 2.2
    cx, cy = FOCUS[0] * W, FOCUS[1] * H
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


def frame_maps(depth, k, move, W=1080, H=1920, grid=None, steady=False):
    """cv2.remap maps for progress k (0..1) of a move: each output pixel looks back to where it came from.
    steady: the same speed all the way (the lively camera) instead of easing in and out."""
    _, zoom, dx, dy = move
    xs, ys = grid if grid is not None else np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    e = min(1.0, max(0.0, k)) if steady else _ease(k)
    near = FAR_SHARE + (1 - FAR_SHARE) * depth          # how strongly this pixel follows the camera
    s = 1.0 + zoom * e * near
    cx, cy = FOCUS[0] * W, FOCUS[1] * H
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


def whole_objects(depth, seconds, index, move, steady, W=1080, H=1920, grid=None):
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
        each = [lambda d, t=t: lively_maps(d, t, seconds, index, W, H, grid) for t in at]
    else:
        each = [lambda d: frame_maps(d, 1.0, move, W, H, grid)]
    worst = max(stretch(depth, f) for f in each)
    if worst <= TEAR_LIMIT:
        return depth
    mid = float(depth.mean())
    return (mid + (depth - mid) * (TEAR_LIMIT / worst)).astype(np.float32)


def depth_clip(img, depth, seconds, index, out, fps=30, shade=None, camera=None):
    """Writes the scene's camera move to out (MP4, no sound). img: PIL RGB W x H (unshaded); depth: load_depth();
    shade: the cinematic look's (H, W, 1) shade, put on after the move so it stays behind the counter and caption.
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
    depth = whole_objects(depth, seconds, index, move, steady, W, H, grid)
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
                    mx, my = lively_maps(depth, f / fps, seconds, index, W, H, grid)
                else:
                    mx, my = frame_maps(depth, f / max(1, n - 1), move, W, H, grid)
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
