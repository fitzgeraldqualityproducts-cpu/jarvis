"""Puts a cartoon together: the drawn frames, the voice, the sounds and the word-by-word captions, as a 1080x1920 video.

One word is on screen at a time, popping in as it's said. Swear words are said in full but starred on screen."""
import re
from pathlib import Path

import numpy as np

W, H = 1080, 1920
CAPTION_Y = 0.62                # clear of TikTok's buttons on the right and its text at the bottom
STARRED = re.compile(r"\b(\w*?)(fuck|shit|bitch|asshole)(\w*)", re.I)


def starred(word):
    return STARRED.sub(lambda m: m[1] + m[2][0] + "*" + m[2][2:] + m[3], word)


def caption(word, color="#ffffff", size=118):
    """The word as a picture with an outline (RGBA, uint8), never wider than the safe area."""
    from PIL import Image, ImageDraw
    from studio import branding
    text = re.sub(r"[.,!?;:\"]+$", "", starred(word)).upper()
    if not text:
        return None
    while True:
        font = branding._font(size, True)
        x0, y0, x1, y1 = font.getbbox(text, stroke_width=size // 9)
        if x1 - x0 <= W * .8 or size < 40:
            break
        size -= 6
    im = Image.new("RGBA", (x1 - x0 + 8, y1 - y0 + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    at = (4 - x0, 4 - y0)
    d.text((at[0], at[1] + 7), text, font=font, fill="#1b1420", stroke_width=size // 9, stroke_fill="#1b1420")
    d.text(at, text, font=font, fill=color, stroke_width=size // 9, stroke_fill="#1b1420")
    return np.asarray(im)


def _paste(frame, pic, scale):
    """pic onto the BGR frame, centred on the caption line."""
    import cv2
    if scale != 1:
        pic = cv2.resize(pic, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
    h, w = pic.shape[:2]
    y, x = int(H * CAPTION_Y - h / 2), (W - w) // 2
    if x < 0:
        pic, w, x = pic[:, -x:-x + W], W, 0
    a = pic[:, :, 3:].astype(np.uint16)
    part = frame[y:y + h, x:x + w]
    part[:] = ((pic[:, :, 2::-1] * a + part * (255 - a)) // 255).astype(np.uint8)


def video(shots, words, sound, out, fps=30, key_color="#ffa928"):
    """shots: [{"frames": folder, "seconds", "fps"}] in order; words: [[from, to, "word", strong?]]; sound: the mixed WAV."""
    import cv2
    from clipper import media
    pics = [(a, b, caption(w, key_color if strong else "#ffffff")) for a, b, w, strong in words]
    part = Path(str(out) + ".part.mp4")
    wr = media.FrameWriter(part, W, H, fps, audio=sound)
    done, t0 = False, 0.0
    try:
        for s in shots:
            files = sorted(Path(s["frames"]).glob("f*.jpg"))
            if len(files) < round(s["seconds"] * s["fps"]):
                raise media.MediaError(f"{s['frames']} is missing drawn frames")
            last, img = None, None
            for i in range(round((t0 + s["seconds"]) * fps) - round(t0 * fps)):
                f = files[min(len(files) - 1, int(i / fps * s["fps"]))]
                if f != last:
                    img, last = cv2.resize(cv2.imread(str(f)), (W, H), interpolation=cv2.INTER_CUBIC), f
                frame, t = img.copy(), (round(t0 * fps) + i) / fps
                pic = next(((a, p) for a, b, p in pics if a <= t < b and p is not None), None)
                if pic:
                    _paste(frame, pic[1], (.8, 1.1, 1.04)[int((t - pic[0]) * fps)] if t - pic[0] < 3 / fps else 1)
                wr.write(frame)
            t0 += s["seconds"]
        done = True
    finally:
        try:
            wr.close()
        except Exception:
            if done:
                raise
    part.replace(out)
    return out
