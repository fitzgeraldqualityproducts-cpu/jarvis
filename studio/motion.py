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
# which read as a still picture) and is sized by the scene's length, so a 4 s scene moves as fast as a 2 s one.
# config "camera": "calm" (default, the moves above) or "lively"; `--lively` tries it for one run.
LIVELY_ZOOM = 0.10       # zoom of the nearest things per second...
LIVELY_DRIFT = 45.0      # ...and sideways/vertical drift in px per second
LIVELY_MAX = (0.35, 150.0)


def camera_mode():
    try:
        from studio import config
        m = str(config.general().get("camera", "calm")).lower()
    except Exception:
        m = "calm"
    return "lively" if m == "lively" else "calm"


def lively(move, seconds):
    """The same move, at least LIVELY_ZOOM/LIVELY_DRIFT per second (capped at LIVELY_MAX)."""
    name, zoom, dx, dy = move
    s = max(0.5, float(seconds))
    zoom = round(max(zoom, min(LIVELY_MAX[0], LIVELY_ZOOM * s)), 4)
    def drift(d):
        return 0 if not d else math.copysign(max(abs(d), min(LIVELY_MAX[1], LIVELY_DRIFT * s)), d)
    return (name, zoom, drift(dx), drift(dy))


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
    if steady:
        move = lively(move, seconds)
    n = max(1, int(math.ceil(seconds * fps)))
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
                mx, my = frame_maps(depth, f / max(1, n - 1), move, W, H, grid, steady=steady)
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
