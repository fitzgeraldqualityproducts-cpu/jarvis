"""The cover picture for a finished cartoon: its best drawings with the title on them. No Claude calls.

TikTok's upload page crops covers to 3:4, the shape of the pictures on a profile, so they're made exactly that shape. A few
different ones are kept in the video's folder (covers/1.jpg is the best guess); Connor can switch between them on the page."""
import shutil

from builder import compose, db, video_dir

W, H = 1080, 1440
TOP = 200                       # where the 3:4 part starts in a 1080x1920 drawing: a little above the middle, where faces are
TITLE_W, TITLE_H = 960, 470     # the title's room
FOOT = 105                      # kept free under it: TikTok puts the number of views there
HOW_MANY = 6
YELLOW = "#ffa928"
MOOD = {"scream": 3, "shocked": 2.5, "angry": 1.5, "worried": 1.5, "dead inside": 1.5, "scared": 2.5, "disbelief": 2, "frustrated": 1.5, "excited": 1.5, "confused": 1.5, "sad": 1}
SHOT = {"medium": 2, "close": 1.5, "face": 1.5, "shoulder": -.5, "low": 1.5, "wide": .5}


def score(shot, panic=1):
    """How good a shot is as a cover: the star, up close, freaking out, with something going wrong around him."""
    star = next((c for c in shot["cast"] if c["who"] == "gus"), None)
    if shot["camera"]["shot"] == "thing" and any(t["kind"] == "dog" and t["spot"] == shot["camera"]["on"] for t in shot["things"]):
        return 7 + panic * .3                                      # nothing beats a dog up close
    if not star:
        return panic * .3 - (2 if not shot["cast"] else 0)
    s = panic * .4 + SHOT.get(shot["camera"]["shot"], -1) + max(MOOD.get(star["mood"], 0), MOOD.get(star.get("becomes"), 0))
    s += 1 if shot["camera"]["on"] == "gus" else 0
    s += .5 if shot["things"] else 0
    return s - (2 if star["does"] == "facepalm" else 1 if star.get("holds") in ("sign", "paper") else 0)


def ranked(script):
    """Every shot as (score, number, scene), best first. The last fifth (the twist) isn't given away."""
    rows, k = [], 0
    total = sum(len(s["shots"]) for s in script["scenes"])
    for i, s in enumerate(script["scenes"]):
        for x in s["shots"]:
            rows.append((score(x, s.get("panic") or 1) - (3 if k >= total * .8 else 0), k, i))
            k += 1
    return sorted(rows, key=lambda r: (-r[0], r[1]))


def eyes(img):
    """How big the two open, uncovered eyes in a drawing are, compared to its width (0 = none seen): cartoon eyes are dark
    ovals on white, side by side. Finds blinks and things flying past a face."""
    import cv2
    import numpy as np
    small = cv2.resize(img, (360, 640), interpolation=cv2.INTER_AREA)[TOP // 3:TOP // 3 + 330]       # above the title
    dark = (small.max(axis=2) < 125).astype(np.uint8)
    found = []
    for c in cv2.findContours(dark, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
        x, y, w, h = cv2.boundingRect(c)
        if not (5 <= h <= 90 and .4 <= w / h <= 1.15 and cv2.contourArea(cv2.convexHull(c)) > .6 * w * h):   # hull: a shine cuts into them
            continue
        # just left and right of the oval, and above it, it's white
        ring = [(x - w // 4 - 1, y + h // 2), (x + w + w // 4, y + h // 2), (x + w // 2, y - h // 5 - 1)]
        white = sum(0 <= a < 360 and 0 <= b < small.shape[0] and small[b, a].min() > 150 for a, b in ring)
        if white >= 2:
            found.append((x + w / 2, y + h / 2, h))
    pairs = [min(p[2], q[2]) for i, p in enumerate(found) for q in found[i + 1:]
             if .7 < p[2] / q[2] < 1.43 and abs(p[1] - q[1]) < .6 * p[2] and p[2] < abs(p[0] - q[0]) < 4 * p[2]]
    return max(pairs, default=0) / 360


def _drawing(vid, shot):
    """(the shot's clean drawing with the best view of a face, how big its eyes are), or None when its drawings are gone."""
    import cv2
    files = sorted((video_dir(vid) / "shots" / f"{shot:03d}").glob("f*.jpg"))
    if not files:
        return None
    some = {files[int(len(files) * p)] for p in (.2, .35, .5, .6, .7, .85)}
    seen = [(eyes(img), f) for f in sorted(some) if (img := cv2.imread(str(f))) is not None]
    top = max((e for e, _ in seen), default=0)
    return (max(seen, key=lambda r: r[0])[1], top) if top else (files[int(len(files) * .6)], 0)


def choose(vid, script, n=HOW_MANY):
    """The drawings to use, best first, at most two from one scene."""
    rows = []
    for points, k, scene in ranked(script)[:n * 3]:
        got = _drawing(vid, k)
        if got:
            rows.append((points + (1 + min(2, 20 * got[1]) if got[1] else -1), k, scene, got[0]))
    out, used = [], {}
    for _, _, scene, f in sorted(rows, key=lambda r: (-r[0], r[1])):
        if used.get(scene, 0) < 2:
            used[scene] = used.get(scene, 0) + 1
            out.append(f)
    return out[:n]


def _wrapped(words, font, d, edge):
    """The words in as few lines as fit, with lines of about the same length, or None when a word is too wide."""
    def wide(ws):
        return d.textlength(" ".join(ws), font=font) + 2 * edge
    if max(wide([w]) for w in words) > TITLE_W:
        return None
    limit = TITLE_W
    lines = None
    while True:
        got, line = [], []
        for w in words:
            if line and wide(line + [w]) > limit:
                got.append(line)
                line = []
            line.append(w)
        got.append(line)
        if lines and len(got) > len(lines) or limit < max(wide([w]) for w in words):
            return lines
        lines, limit = got, limit - 20


def title(im, text, strong=()):
    """The title in big outlined letters near the bottom, its strong words yellow (or its last line when it has none)."""
    from PIL import Image, ImageDraw
    from studio import branding
    words = compose.starred(text).upper().split()
    if not words:
        return im
    shade = Image.linear_gradient("L").resize((W, H // 2)).point(lambda v: v * 150 // 255)
    im.paste("#120d18", (0, H - H // 2), shade)
    d, size = ImageDraw.Draw(im), 190
    while True:
        font, edge = branding._font(size, True), size // 9
        step = round(size * 1.12)
        lines = _wrapped(words, font, d, edge)
        if lines and len(lines) * step <= TITLE_H or size <= 50:
            lines = lines or [words]
            break
        size -= 6
    bare = lambda w: "".join(c for c in w.lower() if c.isalnum())      # noqa: E731
    keys = {bare(w) for w in strong} & {bare(w) for w in words if len(w) > 3} or {bare(w) for w in lines[-1]}
    y = H - FOOT - len(lines) * step + step // 2
    for line in lines:
        x = (W - d.textlength(" ".join(line), font=font)) / 2
        for dy, ink in ((size // 14, "#1b1420"), (0, None)):
            at = x
            for w in line:
                d.text((at, y + dy), w, font=font, anchor="lm", fill=ink or (YELLOW if bare(w) in keys else "#ffffff"),
                       stroke_width=edge, stroke_fill="#1b1420")
                at += d.textlength(w + " ", font=font)
        y += step
    return im


def make(vid):
    """Makes the covers and puts the best one in the ready folder. Returns how many there are."""
    from PIL import Image
    v = db.video(vid)
    script, folder = v["script"], video_dir(vid) / "covers"
    pics = choose(vid, script)
    shutil.rmtree(folder, ignore_errors=True)
    if not pics:
        return 0
    folder.mkdir(parents=True)
    for i, p in enumerate(pics, start=1):
        with Image.open(p) as f:
            im = f.convert("RGB").resize((W, 1920), Image.LANCZOS).crop((0, TOP, W, TOP + H))
        title(im, script["title"], script.get("strong") or ()).save(folder / f"{i}.jpg", quality=93)
    pick(vid, 1)
    return len(pics)


def options(vid):
    return len(list((video_dir(vid) / "covers").glob("*.jpg")))


def pick(vid, n):
    """Makes cover n the one that's shown and saved."""
    src = video_dir(vid) / "covers" / f"{int(n)}.jpg"
    if not src.is_file():
        raise ValueError("That cover isn't there any more.")
    out = video_dir(vid) / "ready"
    out.mkdir(exist_ok=True)
    shutil.copy2(src, out / "cover.jpg")
    db.merge_meta(vid, cover=int(n))


def missing():
    """Finished cartoons from before covers existed get theirs."""
    for r in db.q("SELECT id FROM videos WHERE state IN ('ready','held','posted') AND script IS NOT NULL AND path IS NOT NULL"):
        if not options(r["id"]):
            try:
                make(r["id"])
            except Exception as e:
                db.log(f"No cover for cartoon {r['id']}: {type(e).__name__}: {e}")
