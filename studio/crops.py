"""Closer crops of a picture that stay sharp and show something (Short 121, 2026-12-22).

A scene without a good picture of its own borrows a closer crop of another one, a repeated picture is shown closer
from another part, and a long scene gets a second, closer shot. Each step was fine alone, but they were made from
each other's results (scene 5 borrowed from 6, 6 was a closer 5, and a redo round did both again), always from a fixed
corner: from 13 s to the end Short 121 showed a piece of bare wall 7x closer than it was drawn. So the zoom of a crop is remembered with the picture and adds up to MAX_ZOOM at most, and a part with hardly any
detail compared with the whole picture is passed over for the part with the most.

plan(src, zoom, spots, first) -> (x, y, w, h) as shares of the picture, or None when no closer crop is worth it
save(src, out, box)           -> out, at the size of src, with its total zoom noted
"""
from pathlib import Path

import numpy as np

MAX_ZOOM = 1.9           # all crops together: one 1.8x crop, or two of 1.3x, of the picture as it was made
MIN_STEP = 1.12          # a crop closer than this can't be told from the picture itself
BARE = 0.4               # a part with less than this share of the picture's own detail is an empty part
NOTE = "jarvis-zoom"

_ZOOM = {}               # the same note for files that can't carry one (JPEG)


def _png(path):
    return Path(str(path)).suffix.lower() == ".png"


def zoom_of(path):
    """How many times closer this picture is than the one it was first cut from (1.0: not a crop)."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            z = im.info.get(NOTE)
        return max(1.0, float(z)) if z else 1.0 if _png(path) else _ZOOM.get(str(path), 1.0)
    except Exception:
        return 1.0


def least_cropped(pictures):
    """{scene: picture} without the ones that are crops already, as long as any other is left: a borrowed picture is
    cut closer again."""
    whole = {k: p for k, p in pictures.items() if zoom_of(p) < MIN_STEP
             and not Path(str(p)).name.startswith("plain_")}
    return whole or pictures


def detail(gray):
    """How much there is to see: the average step between neighbouring pixels."""
    g = np.asarray(gray, dtype=np.float32)
    if min(g.shape[:2]) < 2:
        return 0.0
    return float(np.abs(np.diff(g, axis=0)).mean() + np.abs(np.diff(g, axis=1)).mean())


def plan(src, zoom, spots, first=0):
    """The part to show: `zoom` times closer (less when the picture is a crop already), at spots[first] ((x, y), 0 to 1
    across the room left) unless that part is nearly bare; then the spot with the most to see. None: no crop."""
    from PIL import Image
    z = min(float(zoom), MAX_ZOOM / zoom_of(src))
    if z < MIN_STEP:
        return None
    with Image.open(src) as im:
        g = np.asarray(im.convert("L"))
    h, w = g.shape
    cw, ch = int(w / z), int(h / z)

    def part(spot):
        x, y = int((w - cw) * spot[0]), int((h - ch) * spot[1])
        return x, y, detail(g[y:y + ch, x:x + cw])
    x, y, d = part(spots[first % len(spots)])
    if d < BARE * detail(g):
        x, y, d = max((part(s) for s in spots), key=lambda p: p[2])
    return x / w, y / h, cw / w, ch / h


def save(src, out, box):
    from PIL import Image
    from PIL.PngImagePlugin import PngInfo
    img = Image.open(src)
    if img.mode not in ("RGB", "L", "I", "I;16"):
        img = img.convert("RGB")
    w, h = img.size
    x, y = round(box[0] * w), round(box[1] * h)
    cw, ch = round(box[2] * w), round(box[3] * h)
    z = zoom_of(src) / box[2]
    note = {}
    if _png(out):
        note["pnginfo"] = PngInfo()
        note["pnginfo"].add_text(NOTE, f"{z:.3f}")
    else:
        _ZOOM[str(out)] = z
    img.crop((x, y, x + cw, y + ch)).resize((w, h), Image.LANCZOS).save(out, **note)
    return out
