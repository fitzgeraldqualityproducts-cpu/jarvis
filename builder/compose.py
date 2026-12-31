"""Puts a cartoon together: the drawn frames, the voice, the sounds and the word-by-word captions, as a 1080x1920 video.

One word is on screen at a time, popping in as it's said, or (option caption_words) a phrase of a few words that turn yellow
as they're said. Swear words are said in full but starred on screen."""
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


def phrases(words, most=3, letters=18):
    """The words in groups that are read at one glance: a group ends at punctuation, at a pause, or when it's full."""
    out, now = [], []
    for w in words:
        if now and (len(now) >= most or len(" ".join(x[2] for x in now + [w])) > letters or re.search(r"[.,!?;:]$", now[-1][2]) or w[0] - now[-1][1] > .3):
            out.append(now)
            now = []
        now.append(w)
    out += [now] if now else []
    for a, b in zip(out, out[1:]):                             # no lone word left over from a full group: it gets company
        if len(b) == 1 and len(a) >= most and not re.search(r"[.,!?;:]$", a[-1][2]) and b[0][0] - a[-1][1] <= .3:
            b.insert(0, a.pop())
    return out


def phrase(words, said, color="#ffc928", size=104):
    """A group of words as one picture, the first `said` of them yellow; long ones break into two lines."""
    from PIL import Image, ImageDraw
    from studio import branding
    texts = [t for t in (re.sub(r"[.,!?;:\"]+$", "", starred(w)).upper() for w in words) if t]
    if not texts:
        return None
    while True:
        font, edge = branding._font(size, True), size // 9
        gap = font.getlength(" ") + edge * .6
        width = lambda ws: sum(font.getlength(w) for w in ws) + gap * (len(ws) - 1) + 2 * edge            # noqa: E731
        lines = [texts]
        if width(texts) > W * .74 and len(texts) > 1:
            k = min(range(1, len(texts)), key=lambda i: max(width(texts[:i]), width(texts[i:])))
            lines = [texts[:k], texts[k:]]
        if max(map(width, lines)) <= W * .8 or size < 40:
            break
        size -= 6
    step = round(size * 1.08)
    im = Image.new("RGBA", (int(max(map(width, lines))) + 8, step * len(lines) + 2 * edge + 14), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for dy in (7, 0):                                          # the shadow of all words first, so none lies on a neighbour
        n = 0
        for i, ws in enumerate(lines):
            x = (im.width - width(ws)) / 2 + edge
            for w in ws:
                ink = "#1b1420" if dy else color if n < said else "#ffffff"
                d.text((x, edge + step * (i + .5) + dy), w, font=font, anchor="lm", fill=ink, stroke_width=edge, stroke_fill="#1b1420")
                x, n = x + font.getlength(w) + gap, n + 1
    return np.asarray(im)


def _paste(frame, pic, scale, line=CAPTION_Y):
    """pic onto the BGR frame, centred on the caption line."""
    import cv2
    if scale != 1:
        pic = cv2.resize(pic, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
    h, w = pic.shape[:2]
    y, x = max(0, min(H - h, int(H * line - h / 2))), (W - w) // 2
    if x < 0:
        pic, w, x = pic[:, -x:-x + W], W, 0
    a = pic[:, :, 3:].astype(np.uint16)
    part = frame[y:y + h, x:x + w]
    part[:] = ((pic[:, :, 2::-1] * a + part * (255 - a)) // 255).astype(np.uint8)


def line_at(shots, t):
    """The caption's line in the shot that is on screen at second t (make.py puts "caption_y" in a shot whose own line would cover what it's about)."""
    at = 0.0
    for s in shots:
        at += s["seconds"]
        if t < at - 1e-6:
            return s.get("caption_y") or CAPTION_Y
    return (shots[-1].get("caption_y") if shots else None) or CAPTION_Y


def video(shots, words, sound, out, fps=30, key_color="#ffa928", group=1):
    """shots: [{"frames": folder, "seconds", "fps"}] in order; words: [[from, to, "word", strong?]]; sound: the mixed WAV; group: how
    many words are on screen at once."""
    import cv2
    from clipper import media
    if group > 1:                                              # (from, to, picture, pops in?): only a phrase's first word pops
        pics = [(w[0], g[i + 1][0] if i + 1 < len(g) else w[1], phrase([x[2] for x in g], i + 1), i == 0, line_at(shots, g[0][0]))      # a phrase keeps the line it began on
                for g in phrases(words, group) for i, w in enumerate(g)]
    else:
        pics = [(a, b, caption(w, key_color if strong else "#ffffff"), True, line_at(shots, a)) for a, b, w, strong in words]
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
                pic = next(((a, p, pops, y) for a, b, p, pops, y in pics if a <= t < b and p is not None), None)
                if pic:
                    _paste(frame, pic[1], (.8, 1.1, 1.04)[int((t - pic[0]) * fps)] if pic[2] and t - pic[0] < 3 / fps else 1, pic[3])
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
