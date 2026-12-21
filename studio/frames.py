"""Reads a finished video's frames in order, once, for the quality checks.

The checks used to jump ("seek") to every sampled moment, and each jump makes the decoder start again from the last
full picture. Reading straight through and keeping only the wanted frames gives the very same frames about ten times
faster (2026-12-21: four Shorts compared frame by frame, all identical, 15-26 s -> 2-2.5 s per pass)."""


def sampled(path, every, rounded=True, end=None):
    """Yields (seconds, picture) for a frame every `every` seconds, up to `end` seconds. rounded: whether the step
    in frames is rounded or cut down to a whole number (each check keeps the step it always had)."""
    import cv2
    cap = cv2.VideoCapture(str(path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        step = max(1, int(round(fps * every)) if rounded else int(fps * every))
        for f in range(n):
            if end is not None and f / fps > end:
                return
            if not cap.grab():
                return
            if f % step:
                continue
            ok, fr = cap.retrieve()
            if ok:
                yield f / fps, fr
    finally:
        cap.release()


def size(path):
    """(frames a second, how many frames) of the video."""
    import cv2
    cap = cv2.VideoCapture(str(path))
    try:
        return cap.get(cv2.CAP_PROP_FPS) or 30, int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    finally:
        cap.release()
