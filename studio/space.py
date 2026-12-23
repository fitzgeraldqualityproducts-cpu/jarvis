"""Planets, moons and stars from real photos, never AI paintings (picture quality fixes 2-4, Connor 2026-12-12).

Test video 87 ("Three possible moons bigger than Earth") scored 3/10: the picture model painted its planets as
smeared, ghostly smudges, opened on a flat grey Apollo ground photo found by the word "Moon", and its payoff line
("11 Moons each as wide as the US") had no picture of the comparison at all, because a picture model can't count.

  2  A scene whose picture is a planet, moon or star seen whole in space is drawn by code: the body is cut out of a
     real NASA (or free Wikimedia Commons) photo that shows it whole, and set on a clean star field. A body with no
     photo of its own (a "possible moon" of another star) borrows a real body that looks like it (an icy moon:
     Europa; a gas giant: Jupiter; any other moon: our Moon). Two real bodies in one picture are shown at their
     true relative size. Config "space_bodies" (OFF until Connor approves a sample; on for --better-pictures).
  3  A photo of a body must show it whole (a round disc on black, not a surface patch or a half-lit crescent);
     among the ones that do, the clearest, most vivid wins; the opening photo of anything else is the most vivid
     of the first few. Never worse than before: with none whole, the old first-found photo is used. Config
     "photo_pick" (on).
  4  A line like "11 Moons each as wide as the US" or "11 Earths fit across Jupiter" is drawn by code: exactly
     that many bodies in a row, across the bigger body or under a bracket naming what they are compared to. Config
     "count_pictures" (OFF until Connor approves a sample; on for --better-pictures).

No Claude call, nothing paid: NASA media and public domain / CC0 / CC BY Commons photos, credited. Cut-outs are kept
(D:\\Jarvis\\studio\\bodies on the PC), so each body is downloaded once for every Short."""
import json
import re
from pathlib import Path

import numpy as np

W, H = 1080, 1920

# real bodies and their mean diameters in km (for true relative sizes)
SIZES = {"sun": 1_392_700, "mercury": 4_879, "venus": 12_104, "earth": 12_742, "moon": 3_474, "mars": 6_779,
         "jupiter": 139_820, "saturn": 116_460, "uranus": 50_724, "neptune": 49_244, "pluto": 2_377, "io": 3_643,
         "europa": 3_122, "ganymede": 5_268, "callisto": 4_821, "titan": 5_150, "enceladus": 504}
COMMON = ("moon", "sun", "earth")    # also plain words ("a moon", "earth"): real only when named as ours
NAMED = re.compile(r"\b(" + "|".join(SIZES) + r")\b", re.I)
# a body nobody has photographed, drawn as a real one that looks like it: (words, the real body)
ANALOG = [(r"gas giants?|giant planets?|hot jupiters?|jupiter-like|super-jupiters?", "jupiter"),
          (r"ice giants?|neptune-like|mini-neptunes?|sub-neptunes?", "neptune"),
          (r"ringed planets?|ringed worlds?", "saturn"),
          (r"icy moons?|ice moons?|frozen moons?|ocean moons?|ice worlds?", "europa"),
          (r"volcanic moons?|lava moons?|lava worlds?", "io"),
          (r"red planets?|rusty planets?|desert planets?|red worlds?", "mars"),
          (r"ocean worlds?|water worlds?|ocean planets?|blue planets?", "uranus"),
          # a puffy, gassy planet is a gas giant, not rocky Mars (video 87's "puffy, barely heavier than Earth")
          (r"(?:puffy|fluffy|gassy|gas|swollen|bloated|inflated|cotton-candy|low-density)\s+(?:planets?|worlds?)",
           "neptune"),
          (r"red dwarfs?|dwarf stars?|giant stars?|host stars?|parent stars?|suns?", "sun"),
          (r"exomoons?|moons?", "moon"),
          (r"super-earths?|rocky planets?|exoplanets?|planets?|worlds?", "mars")]
_ANALOG = [(re.compile(r"\b(?:" + p + r")\b", re.I), b) for p, b in ANALOG]
SPACE = re.compile(r"\b(space|orbit(?:s|ing)?|starry|stars?|black sky|night sky|cosmos|galaxy|universe|whole|"
                   r"seen from (?:far|afar)|from afar|side by side|next to|beside|bigger than|larger than)\b", re.I)
# a picture set ON or AROUND a body, or about something else in space (a probe), keeps its painting
GROUND = re.compile(r"\b(surface|standing|stand|walk(?:ing)?|on the (?:moon|mars|surface)|"
                    r"city|room|street|backpack|astronaut|person|people|kids?|child|man|woman|bed|car|house|"
                    r"rovers?|landers?|probes?|spacecraft|satellites?|telescopes?|rockets?|ships?|station|"
                    r"tunnel|hallway|beach)\b", re.I)
# only scenery under the body (video 87's "moons circle planets" planet sat on a hill): when the body comes first in
# the picture words it is the subject, so it is drawn from its real photo on the star field and the hill is dropped
SCENERY = re.compile(r"\b(landscape|ground|desert|horizon|hills?|hilltop|mountains?|craters?|volcano(?:es)?|sunset|"
                     r"sunrise|fields?|meadow|grass(?:y)?|valley|plains?|rocks?|rocky ground)\b", re.I)
# a word in the spoken line that says what kind of world a nameless "planet" is (video 87: "seem puffy, barely
# heavier than Earth" showed Mars, because the picture words only said "planet")
LINE_KIND = [(re.compile(p, re.I), b) for p, b in (
    (r"\b(puffy|puffed|fluffy|gassy|marshmallow|cotton[- ]candy|low[- ]density|less dense|float in (?:a )?(?:bath|water)|"
     r"swollen|bloated|inflated)\b", "neptune"),
    (r"\b(icy|frozen|ice[- ]covered)\b", "europa"),
    (r"\b(gas giants?|giant planets?)\b", "jupiter"),
    (r"\b(ocean|water) (?:world|planet)s?\b", "uranus"))]
QUERIES = {"moon": ["full moon", "moon full disk"], "earth": ["blue marble earth", "earth full disk", "earth"],
           "sun": ["sun visible light", "sun full disk", "sun"], "saturn": ["saturn cassini", "saturn"],
           "jupiter": ["jupiter full disk", "jupiter"]}
STARS = 420                 # stars on the field
NUM_WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                        "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
MAX_COUNT = 30
PRONOUN = re.compile(r"(?:it|its|them|they|this|that|these|those|one|ones|him|her)", re.I)
ROW_MAX = 12               # bodies in one row at most


def _on(key, default=False):
    try:
        from studio import config
        v = config.general().get(key, default)
        return v is True if not default else v is not False
    except Exception:
        return default


def bodies_on():
    return _on("space_bodies")


def pick_on():
    return _on("photo_pick", True)


def count_on():
    return _on("count_pictures")


# ---------- which body a picture is about ----------

def body_word(text):
    """The real body for one name or word ("Moon" -> "moon", "gas giant" -> "jupiter"), or ""."""
    t = str(text or "").strip()
    m = NAMED.fullmatch(t) or NAMED.fullmatch(t.lower().removeprefix("the ").strip())
    if m:
        return m.group(1).lower()
    for rx, b in _ANALOG:
        if rx.fullmatch(t):
            return b
    return ""


def is_body(name):
    """True for the name of a real planet, moon or the Sun."""
    return bool(NAMED.fullmatch(str(name or "").strip()))


def bodies_in(text):
    """[(body, named?, position)] for the bodies a picture description names, in order, at most 3 different ones."""
    t = str(text or "")
    found = []
    taken = []
    for m in NAMED.finditer(t):
        if re.match(r"\s+[A-Z][a-z]", t[m.end():]):     # "Europa Clipper", "Mars Rover": a machine's name
            continue
        b = m.group(1).lower()
        # "a moon bigger than Earth" is some moon, not ours: only "the Moon", "our moon" or "Moon" is the real one
        named = b not in COMMON or t[m.start()].isupper() or bool(re.search(r"\b(?:the|our)\s+$", t[:m.start()], re.I))
        taken.append((m.start(), m.end()))
        found.append((m.start(), b, named))
    for rx, b in _ANALOG:
        for m in rx.finditer(t):
            if any(a <= m.start() < e or m.start() <= a < m.end() for a, e in taken):
                continue
            # "a gas giant planet" is one body: a body word right after another one belongs to it
            if any(e <= m.start() and not t[e:m.start()].strip() for _a, e in taken):
                taken.append((m.start(), m.end()))
                continue
            taken.append((m.start(), m.end()))
            found.append((m.start(), b, False))
    out, seen = [], set()
    for pos, b, named in sorted(found):
        key = (b, named)
        if key not in seen:
            seen.add(key)
            out.append((b, named, pos))
    return out[:3]


def scene_bodies(scene, line=""):
    """[(body, named?)] when the scene's picture is a planet, moon or star seen whole in space (or its "real" thing
    is one), else []. A picture on a body's surface, or of a probe, a person or a room, keeps its painting; a body
    that only sits over scenery (a hill) is the subject and is drawn. `line`: the spoken line, which can say what
    kind of world a nameless planet is ("puffy")."""
    if not isinstance(scene, dict):
        return []
    art = " ".join(str(scene.get("art") or "").split())
    real = str(scene.get("real") or "").strip()
    if GROUND.search(art) or GROUND.search(str(scene.get("setting") or "")):
        return []
    from studio import footage
    if real.lower() in footage.SKY_PHOTOS:   # a real night photo (city lights, lightning from orbit), not a drawn
        return []                            # daytime Earth (the lightning sample, video 91)
    found = bodies_in(art)
    scenery = SCENERY.search(art)
    if scenery and not (found and found[0][2] < scenery.start()):
        return []                             # the place comes first: a landscape picture, not a planet picture
    got = [(b, n) for b, n, _p in found]
    if is_body(real):                         # the named real body, plus any other real body the picture names
        r = body_word(real)
        got = [(r, True)] + [(b, n) for b, n in got if n and b != r]
    if not got:
        return []
    if not (is_body(real) or SPACE.search(art) or scenery):
        return []
    kind = next((b for rx, b in LINE_KIND if rx.search(f"{line} {art}")), "")
    if kind:                                  # a nameless rocky "planet" the line calls puffy is a gas world
        got = [(kind, False) if not n and b == "mars" and not re.search(r"\b(red|rusty|desert)\b", art, re.I)
               else (b, n) for b, n in got]
    return got[:3]


# ---------- the photo: a whole disc, clear and vivid ----------

def disc(path):
    """{"cx", "cy", "r", "round", "touches", "share", "box"} for the biggest lit shape on a dark photo, or None."""
    import cv2
    from PIL import Image
    with Image.open(path) as im:
        g = np.asarray(im.convert("L"), dtype=np.uint8)
    h, w = g.shape
    k = min(1.0, 700 / max(h, w))
    if k < 1.0:
        g = cv2.resize(g, (max(1, round(w * k)), max(1, round(h * k))), interpolation=cv2.INTER_AREA)
    h, w = g.shape
    mask = (g > 28).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if n < 2:
        return None
    i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    comp = (lab == i).astype(np.uint8)
    cs, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cs:
        return None
    c = max(cs, key=cv2.contourArea)
    area = float(cv2.contourArea(c))
    (cx, cy), r = cv2.minEnclosingCircle(c)
    x, y, bw, bh = cv2.boundingRect(c)
    touches = x <= 2 or y <= 2 or x + bw >= w - 2 or y + bh >= h - 2
    return {"cx": cx / k, "cy": cy / k, "r": r / k, "round": area / max(1.0, np.pi * r * r), "touches": touches,
            "share": area / float(h * w), "box": [x / k, y / k, (x + bw) / k, (y + bh) / k]}


ROUND_MIN = 0.80            # a whole lit disc fills this much of its circle (a half-lit Moon ~0.5)


def whole(path, body=""):
    """True when the photo shows the body whole: one round lit disc on black, not touching the edges (Saturn: its
    rings make it wide, so only whole and clear of the edges)."""
    d = disc(path)
    if not d or d["touches"] or d["share"] < 0.02:
        return False
    return body == "saturn" or d["round"] >= ROUND_MIN


def vivid(path):
    """How clear and striking a photo looks (contrast + colourfulness, ~0-1.5): the flat grey Apollo ground photo
    that opened video 87 scores low, a crisp full Earth high."""
    from PIL import Image
    with Image.open(path) as im:
        a = np.asarray(im.convert("RGB").resize((160, 160)), dtype=np.float32)
    rg, yb = a[..., 0] - a[..., 1], 0.5 * (a[..., 0] + a[..., 1]) - a[..., 2]
    colour = (np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean())) / 100.0
    lum = a.mean(-1)
    contrast = (np.percentile(lum, 95) - np.percentile(lum, 5)) / 255.0
    return round(float(contrast + colour), 3)


WARM = ("sun", "mars", "venus", "jupiter", "saturn", "mercury", "io")   # bodies that are never blue to the eye


def natural(path, body=""):
    """False for a false-colour picture of a body that is warm-coloured to the eye (Short 118's Sun was NASA's
    ultraviolet one, PIA21740, deep blue): its lit pixels are more blue than red. Other bodies always pass."""
    if body not in WARM:
        return True
    from PIL import Image
    with Image.open(path) as im:
        a = np.asarray(im.convert("RGB").resize((160, 160)), dtype=np.float32)
    lit = a[a.mean(-1) > 40]
    if lit.size == 0:
        return True
    r, g, b = lit[:, 0].mean(), lit[:, 1].mean(), lit[:, 2].mean()
    return bool(r >= b and not (g > 1.25 * r and g > 1.25 * b))      # not blue, not ultraviolet green


WRITING = 3.0            # off a photo's score for writing in it: it is used only when there is no clean one


def _written(path):
    """Numbers or words printed on a photo (Short 127, 2026-12-22, opened on a Sun with a "57" in the corner)."""
    try:
        from studio import screentext
        return screentext.mode() != "off" and screentext.available() and bool(screentext.lettering(path))
    except Exception:
        return False


def judge(name, opening=False):
    """The photo chooser for footage.photo: a body's photo must show it whole (best: biggest, most vivid); an
    opening photo of anything else is the most vivid of the first few. None: the first usable photo, as before."""
    if not pick_on():
        return None
    b = body_word(name) if is_body(name) else ""
    if b:
        def score(p):
            if not whole(p, b) or not natural(p, b):
                return None
            d = disc(p) or {}
            return vivid(p) + min(0.5, float(d.get("share") or 0)) - (WRITING if _written(p) else 0.0)
        return score
    if opening:
        return vivid
    return None


def queries(name):
    """Searches for a whole photo of this body ("full moon", "moon full disk"), then the name itself."""
    b = body_word(name)
    return QUERIES.get(b, [f"{b} full disk", b]) if b else [str(name)]


# ---------- the cut-out ----------

def store():
    from studio import engines
    return engines.outputs_dir("bodies")


def cutout(body):
    """(RGBA cut-out of the body from a real photo that shows it whole, photo info), kept for every later Short, or
    (None, why). Never raises."""
    try:
        from studio import footage
        folder = store()
        (folder / "photos").mkdir(parents=True, exist_ok=True)
        png, meta = folder / f"{body}.png", folder / f"{body}.json"
        # a cut-out kept from before natural() existed can be a false-colour one (Short 124: a blue Sun): cut again
        if png.exists() and meta.exists() and (not pick_on() or natural(png, body)):
            return png, json.loads(meta.read_text())
        name = body.capitalize()
        accept = judge(name) or (lambda p: 1.0 if whole(p, body) else None)
        why = []
        for q in queries(name):
            got, info = footage._nasa_photo(name, folder / "photos", query=q, accept=accept, most=6, body=True)
            if not got and footage.commons_on():
                got, info = footage.commons_photo(name, folder / "photos", query=q, accept=accept, most=6, body=True)
            if got:
                _cut(got, png, body)
                meta.write_text(json.dumps(info))
                return png, info
            why.append(str(info))
        return None, "; ".join(why)[:200] or f"no whole photo of {name}"
    except Exception as e:
        return None, f"{type(e).__name__}: {str(e)[:160]}"


SUN_RAMP = ((0, (0, 0, 0)), (40, (120, 38, 4)), (110, (235, 110, 12)), (180, (255, 180, 45)), (255, (255, 244, 190)))


def glowing_sun(rgb, lit):
    """A Sun picture in the bright orange people know. Telescope pictures of it are dim and coloured by hand (Short
    124's re-cut one was a murky brown that could pass for a dusty planet): its own light and dark, stretched and put on
    an orange-to-white scale. One that is already bright and warm is left alone. lit: where the Sun is."""
    import cv2
    px = rgb[lit]
    if px.size == 0:
        return rgb
    r, _g, b = (float(px[:, n].mean()) for n in range(3))
    if r > 170 and r > 1.6 * b:
        return rgb
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    lo, hi = np.percentile(g[lit], 20), np.percentile(g[lit], 99.7)
    at = np.arange(256, dtype=np.float32)
    # the darkest fifth (sunspots, the rim) keeps its shade below mid orange, the rest fills the scale up to near white
    level = np.interp(at, [0, max(1.0, lo), max(lo + 1, hi)], [0, 105, 245])
    lut = np.stack([np.interp(level, [p for p, _c in SUN_RAMP], [c[n] for _p, c in SUN_RAMP]) for n in range(3)], -1)
    return np.clip(lut, 0, 255).astype(np.uint8)[g]


def sun_colours(path, name):
    """A framed photo of the Sun in the orange people know, like the cut-out one (Short 127 opened on a murky brown Sun
    and went on with a dark red one). Anything else is left alone. Never raises."""
    try:
        if body_word(name) != "sun":
            return False
        from PIL import Image
        with Image.open(path) as im:
            a = np.asarray(im.convert("RGB"))
        lit = a.mean(-1) > 28
        if lit.mean() < 0.02 or (a[..., 2] > a[..., 0])[lit].mean() > 0.05:
            return False                           # a sunrise over land or sea keeps its own colours
        out = glowing_sun(a, lit)
        if out is a:
            return False
        out = np.where(lit[..., None], out, a)
        Image.fromarray(out).save(path)
        return True
    except Exception:
        return False


def _cut(src, out, body=""):
    """The lit body cut out of its photo, with a soft edge, cropped tight around it (square for round bodies)."""
    import cv2
    from PIL import Image
    im = Image.open(src).convert("RGB")
    a = np.asarray(im)
    g = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    mask = (g > 28).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    i = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    comp = (lab == i).astype(np.uint8)
    cs, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(cs, key=cv2.contourArea)
    fill = np.zeros_like(comp)
    if body != "saturn":                          # the dark limb of a round body belongs to it too
        (cx, cy), r = cv2.minEnclosingCircle(c)
        cv2.circle(fill, (int(round(cx)), int(round(cy))), int(round(r)), 1, -1)
    cv2.drawContours(fill, [c], -1, 1, -1)
    alpha = cv2.GaussianBlur(fill.astype(np.float32) * 255, (0, 0), max(1.0, min(a.shape[:2]) / 600))
    x, y, bw, bh = cv2.boundingRect((fill > 0).astype(np.uint8))
    if body == "sun":
        a = glowing_sun(a, fill > 0)
    rgba = np.dstack([a, np.clip(alpha, 0, 255).astype(np.uint8)])[y:y + bh, x:x + bw]
    Image.fromarray(rgba, "RGBA").save(out)
    return out


# ---------- drawing ----------

def star_field(seed=0, w=W, h=H):
    """A clean black sky with small sharp stars (numpy only), the same for the same seed."""
    from PIL import Image, ImageFilter
    rng = np.random.default_rng(int(seed) + 7)
    a = np.zeros((h, w, 3), dtype=np.float32)
    a[...] = np.array([3, 4, 9], dtype=np.float32)          # not dead black: a hint of deep blue
    xs, ys = rng.integers(0, w, STARS), rng.integers(0, h, STARS)
    lum = 60 + 195 * rng.power(0.25, STARS) ** 3
    tint = rng.choice([[1, 1, 1], [0.85, 0.9, 1], [1, 0.92, 0.82]], STARS)
    for x, y, v, t in zip(xs, ys, lum, tint):
        a[y, x] = np.maximum(a[y, x], v * np.asarray(t))
        if v > 200 and 0 < x < w - 1 and 0 < y < h - 1:   # the brightest stars get a tiny cross
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                a[y + dy, x + dx] = np.maximum(a[y + dy, x + dx], 0.45 * v * np.asarray(t))
    img = Image.fromarray(np.clip(a, 0, 255).astype("uint8"), "RGB")
    return img.filter(ImageFilter.GaussianBlur(0.35))


def _paste(base, sprite, width, cx, cy):
    """The body cut-out `width` px wide, centred at (cx, cy)."""
    from PIL import Image
    s = Image.open(sprite).convert("RGBA") if not hasattr(sprite, "size") else sprite
    width = max(6, int(round(width)))
    hgt = max(6, int(round(s.height * width / s.width)))
    s = s.resize((width, hgt), Image.LANCZOS)
    base.paste(s, (int(round(cx - width / 2)), int(round(cy - hgt / 2))), s)
    return base


def sizes_for(bodies, big=0.78 * W):
    """Widths in px for the bodies in a picture. All real and named (Earth beside Jupiter): their true relative
    sizes, the biggest 0.85 of the width. Else the first is big and the others are smaller companions."""
    if len(bodies) > 1 and all(named and b in SIZES for b, named in bodies):
        top = max(SIZES[b] for b, _n in bodies)
        return [max(0.035 * W, 0.85 * W * SIZES[b] / top) for b, _n in bodies]
    return [big] + [big * 0.32 for _ in bodies[1:]]


OPENING_SCALE = 1.66      # 0.78 -> 1.3 of the width for the opening's main body (no black lower third, video 87)
SPOTS = [(0.5, 0.42), (0.80, 0.20), (0.22, 0.58)]     # biggest first: the counter sits top left, the caption 2/3 down


OPENING_SPOTS = [(0.5, 0.70), (0.76, 0.17), (0.22, 0.24)]   # the big body low and huge, rising from the bottom edge


# other views of the same bodies (mistake-proof pictures fix 3, 2026-12-14: video 90 showed one Earth picture in
# three scenes): (size factor, main body's spot, turn in degrees). View 0 is the usual one.
VIEWS = [(1.0, (0.5, 0.42), 0), (1.9, (0.30, 0.62), 35), (0.55, (0.66, 0.30), -50), (1.45, (0.72, 0.78), 110),
         (0.8, (0.40, 0.25), 200)]


PAIR_SPOTS = [(0.27, 0.23), (0.79, 0.23)]     # over the two ends of the ruler (edit.OVERLAY starts at 0.36 of the height)
PAIR_BIG = 0.42           # the bigger one's width, as a share of the picture: clear of the ruler and of the other one


def pair(scene):
    """[(left body, True), (right body, True)] when a ruler scene measures from one real body to another, else []."""
    if not isinstance(scene, dict) or scene.get("type") != "measure":
        return []
    ends = [str(scene.get(k) or "").strip() for k in ("from", "to")]
    got = [body_word(e) for e in ends] if all(is_body(e.lower().removeprefix("the ").strip()) for e in ends) else []
    return [(b, True) for b in got] if len(set(got)) == 2 else []


def draw_pair(bodies, out, seed=0, turn=0):
    """The two bodies a ruler runs between, each above its own end, so its label is right (Short 119 had "Sun" on the
    Earth and "Earth" on the Sun). True relative sizes, the small one never under a visible dot.
    Returns (out, [photo infos]) or (None, why)."""
    from PIL import Image
    base, infos = star_field(seed), []
    top = max(SIZES[b] for b, _n in bodies)
    for (b, _n), (fx, fy) in zip(bodies, PAIR_SPOTS):
        png, info = cutout(b)
        if not png:
            return None, info
        im = Image.open(png).convert("RGBA")
        if turn and b != "saturn":
            im = im.rotate(turn, resample=Image.BICUBIC, expand=False)
        _paste(base, im, W * max(0.06, PAIR_BIG * SIZES[b] / top), fx * W, fy * H)
        infos.append(info)
    base.save(out)
    return out, infos


def draw_bodies(bodies, out, seed=0, opening=False, view=0):
    """A star field with the bodies on it, from their real cut-outs, the biggest in the upper middle. The opening
    picture's main body is drawn huge and low (video 87's opening left the lower half black for 3 s). view > 0:
    the same bodies from another distance, place and turn, so no two scenes show the same picture.
    Returns (out, [photo infos]) or (None, why)."""
    from PIL import Image
    base = star_field(seed)
    size, spot0, turn = VIEWS[view % len(VIEWS)] if view else (1.0, None, 0)
    widths = [w * (OPENING_SCALE if opening and not view else 1.0) * size for w in sizes_for(bodies)]
    spots = list(OPENING_SPOTS if opening and not view else SPOTS)
    if spot0:
        spots[0] = spot0
        spots[1:] = [(1 - x, 1 - y) for x, y in spots[1:]]          # companions move to the other side
    cuts, infos = [], []
    for b, _named in bodies:
        png, info = cutout(b)
        if not png:
            return None, info
        im = Image.open(png).convert("RGBA")
        if turn and b != "saturn":                       # a ball turned is still the same ball (rings would tilt)
            im = im.rotate(turn, resample=Image.BICUBIC, expand=False)
        cuts.append(im)
        infos.append(info)
    for rank, n in enumerate(sorted(range(len(cuts)), key=lambda n: -widths[n])):   # biggest drawn first, behind
        fx, fy = spots[rank]
        _paste(base, cuts[n], widths[n], fx * W, fy * H)
    base.save(out)
    return out, infos


def redrawable(info):
    """True for a picture this module drew from cut-outs, which variant() can draw again. NASA's own drawing of a
    spacecraft (craft.py) is marked "drawn" too, but it's a finished picture: Short 124's Voyager became a Sun."""
    return bool(isinstance(info, dict) and info.get("drawn") and info.get("shows") != "craft")


def in_place_of_craft(video_id, scenes, k, folder):
    """(picture, photo info) of the Sun, planet or moon scene k's own words name, or (None, why): shown instead of
    borrowing another scene's spacecraft (Short 124: Voyager over "Sunlight reaches you in about eight minutes")."""
    try:
        from studio import craft
        sc = scenes[k] if k < len(scenes) and isinstance(scenes[k], dict) else {}
        if not bodies_on() or craft.is_probe(sc):
            return None, "not a planet scene"
        bl = [(b, n) for b, n, _p in bodies_in(str(sc.get("art") or ""))]
        if not bl:
            return None, "no planet, moon or star named"
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        out, infos = draw_bodies(bl, folder / f"standin_space_{k + 1:02d}.png", seed=int(video_id) * 100 + k)
        return (Path(out), _info(infos, " and ".join(b.capitalize() for b, _n in bl))) if out else (None, infos)
    except Exception as e:
        return None, f"{type(e).__name__}: {str(e)[:80]}"


def another_view(video_id, scenes, k, line="", attempt=3):
    """(picture, photo info) of the real Sun, planet or moon scene k is about, drawn from its photos in another view, or
    (None, ""): shown instead of painting one (Short 127, 2026-12-22, opened on a painted fireball twice)."""
    try:
        sc = scenes[k]
        if not bodies_on() or not is_body(sc.get("real")):
            return None, ""
        from studio import engines
        bl = scene_bodies(sc, line) or [(body_word(sc["real"]), True)]
        out = engines.outputs_dir("videos", str(video_id), "space") / f"space_{k + 1:02d}_v{attempt}.png"
        got, infos = draw_bodies(bl, out, seed=int(video_id) * 100 + k + 77 * attempt, opening=k == 0, view=attempt)
        return (Path(got), _info(infos, " and ".join(b.capitalize() for b, _n in bl))) if got else (None, "")
    except Exception:
        return None, ""


def _about_a_thing(scene):
    """True when the scene's real thing is something on Earth that has photos of its own (a pyramid, an elephant): the
    Sun in the same picture is only its backdrop. Short 127's answer lost its pyramid to a small Sun on black."""
    from studio import photofirst
    real = str((scene or {}).get("real") or "").strip().lower()
    return bool(photofirst.also_known(real) or photofirst.crop_thing(real) and
                real not in ("satellite", "rocket", "telescope", "radio dish"))


def variant(video_id, scenes, k, attempt=1, line=""):
    """The scene's planets drawn again from another view (a flagged or repeated drawn picture). Path or None."""
    try:
        sc = scenes[k]
        two = pair(sc)
        bl = two or scene_bodies(sc, line) or [(b, n) for b, n, _p in bodies_in(str(sc.get("art") or ""))] \
            or ([(body_word(sc["real"]), True)] if is_body(sc.get("real")) else [])
        if not bl:
            return None
        from studio import engines
        out = engines.outputs_dir("videos", str(video_id), "space") / f"space_{k + 1:02d}_v{attempt}.png"
        seed = int(video_id) * 100 + k + 77 * attempt
        got, _infos = draw_pair(two, out, seed, turn=35 * attempt) if two else \
            draw_bodies(bl, out, seed=seed, view=attempt)
        return Path(got) if got else None
    except Exception:
        return None


# ---------- counting pictures ("11 Moons each as wide as the US") ----------

_NUM = r"(\d{1,3}(?:,\d{3})*|" + "|".join(sorted(NUM_WORDS, key=len, reverse=True)) + r")"
_THING = r"([A-Za-z][A-Za-z-]{1,20}?)(?:e?s)?"
_CONNECT = (r"(each\s+(?:as\s+)?(?:wide|big|large|long|tall|across)(?:\s+as)?|as\s+(?:wide|big|large|long|tall)\s+as|"
            r"(?:would\s+|could\s+|can\s+)?(?:fit|line\s+up|lined\s+up|stretch|reach)(?:\s+side\s+by\s+side)?"
            r"\s+(?:across|along|over|inside|in)|side\s+by\s+side\s+(?:across|along)|across|to\s+span|to\s+cross)")
COUNT = re.compile(r"\b" + _NUM + r"\s+" + _THING + r"\b(?:\s+\w+){0,2}?\s+" + _CONNECT + r"\s+(?:the\s+)?"
                   r"([A-Za-z][A-Za-z' .-]{1,30}?)(?=\s*[,.;:!?]|\s+(?:and|but|so|or|in|from)\b|$)", re.I)


def count_of(line):
    """{"n", "thing", "ref", "ref_body", "each"} for a line that counts bodies against something ("11 Moons each as
    wide as the US", "eleven Earths fit across Jupiter"), else None. Only bodies are counted: their cut-outs are real."""
    m = COUNT.search(" ".join(str(line or "").split()))
    if not m:
        return None
    raw = m.group(1).lower().replace(",", "")
    n = int(raw) if raw.isdigit() else NUM_WORDS.get(raw, 0)
    thing = body_word(m.group(2)) or body_word(m.group(2) + "s")
    if not thing or not 2 <= n <= MAX_COUNT:
        return None
    ref = m.group(4).strip(" .-'")
    if PRONOUN.fullmatch(ref):                    # "... as wide as it": no name to put on the bracket (video 87)
        ref = ""
    return {"n": n, "thing": thing, "ref": ref, "ref_body": body_word(ref) if is_body(ref) else "",
            "each": m.group(3).lower().startswith("each")}


def draw_count(cnt, out, seed=0):
    """Exactly cnt["n"] bodies in rows of up to 12: across the bigger body when the line compares with one, else
    under a bracket naming what they are compared to. Returns (out, [photo infos]) or (None, why)."""
    from PIL import ImageDraw
    from studio.toolchain import _font
    png, info = cutout(cnt["thing"])
    if not png:
        return None, info
    infos = [info]
    base = star_field(seed)
    n = cnt["n"]
    per = n if n <= ROW_MAX else -(-n // -(-n // ROW_MAX))      # one row up to 12, else even rows ("30": 10+10+10)
    rows = [min(per, n - k) for k in range(0, n, per)]
    span = 0.92 * W
    size = span / max(rows)
    cy0 = 0.42 * H - (len(rows) - 1) * size / 2
    if cnt["ref_body"] and len(rows) == 1:
        rp, rinfo = cutout(cnt["ref_body"])
        if not rp:
            return None, rinfo
        infos.append(rinfo)
        _paste(base, rp, span, W / 2, 0.42 * H)          # the big body; the row runs across its middle
    for r, k in enumerate(rows):
        x0 = (W - k * size) / 2
        for j in range(k):
            _paste(base, png, size * 0.96, x0 + (j + 0.5) * size, cy0 + r * size)
    if not cnt["ref_body"] and cnt["ref"]:
        d = ImageDraw.Draw(base)
        y = cy0 - size / 2 - 34
        x0 = (W - rows[0] * size) / 2
        mid = x0 + (rows[0] // 2) * size                          # over one body ("each"), or the whole first row
        x1, x2 = (mid, mid + size) if cnt["each"] else (x0, x0 + rows[0] * size)
        d.line([(x1, y), (x2, y)], fill=(255, 214, 90), width=5)
        d.line([(x1, y - 16), (x1, y + 16)], fill=(255, 214, 90), width=5)
        d.line([(x2, y - 16), (x2, y + 16)], fill=(255, 214, 90), width=5)
        label = f"the {cnt['ref']}" if not cnt["ref"].lower().startswith(("the ", "a ", "an ")) else cnt["ref"]
        label = label.upper()
        f = _font(46)
        tw = d.textlength(label, font=f)
        d.text((W / 2 - tw / 2, y - 70), label, font=f, fill=(255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0))
    base.save(out)
    return out, infos


# ---------- into the Short ----------

def _info(infos, what):
    """The scene's credit entry, as for a real photo (its first source photo; the rest are named in the title)."""
    first = dict(infos[0])
    titles = "; ".join(str(i.get("title") or "")[:40] for i in infos if i.get("title"))
    first.update({"title": f"{what}, made from: {titles}"[:120], "drawn": True,
                  "frame": {"kind": "drawn from photos", "size": [W, H], "fill": 1.0, "kept": 1.0}})
    also = [i for i in infos[1:] if i.get("source") == "commons" and i.get("id") != first.get("id")]
    if also:                                                 # each Commons photo in the picture keeps its own credit
        first["also"] = also
    return first


def apply(video_id, scenes, lines, raws, photos, used, folder):
    """Swaps every planet/moon/star picture for one drawn from real photos (space_bodies) and draws every counting
    line (count_pictures). Changes raws and photos in place (a drawn scene counts as a photo scene: credited, no AI
    shots). Returns the scenes changed (1-based). Never raises."""
    done, notes, seen = [], [], {}
    folder = Path(folder)
    for k, sc in enumerate(scenes):
        if k not in raws or not isinstance(sc, dict):
            continue
        if (photos.get(k) or {}).get("shows") == "craft":   # Voyager's own picture, though the line names the Sun
            continue
        if _about_a_thing(sc):
            continue
        try:
            line = lines[k] if k < len(lines) else ""
            cnt = count_of(line) if count_on() else None
            if cnt:
                out, infos = draw_count(cnt, folder / f"count_{k + 1:02d}.png", seed=int(video_id) * 100 + k)
                if out:
                    what = f"{cnt['n']} {cnt['thing']}s vs {cnt['ref']}"
                else:
                    notes.append(f"scene {k + 1}: {str(infos)[:80]}")
            elif bodies_on() and pair(sc):
                two = pair(sc)
                out, infos = draw_pair(two, folder / f"space_{k + 1:02d}.png", seed=int(video_id) * 100 + k)
                if out:
                    what = " and ".join(b.capitalize() for b, _n in two)
                else:
                    notes.append(f"scene {k + 1}: {str(infos)[:80]}")
            elif bodies_on() and scene_bodies(sc, line):
                bl = scene_bodies(sc, line)
                key = tuple(sorted(b for b, _n in bl))
                view = seen.get(key, 0)                   # the same bodies again: another view, never the same picture
                seen[key] = view + 1
                out, infos = draw_bodies(bl, folder / f"space_{k + 1:02d}.png", seed=int(video_id) * 100 + k,
                                         opening=k == 0, view=view)
                if out:
                    what = " and ".join(b.capitalize() + ("" if named else " (stand-in)") for b, named in bl)
                else:
                    notes.append(f"scene {k + 1}: {str(infos)[:80]}")
            else:
                continue
            if not out:
                continue
            painted = (photos.get(k) or {}).get("painted") or raws[k]
            raws[k] = Path(out)
            photos[k] = dict(_info(infos, what), painted=painted)
            if isinstance(sc.get("shots"), list) and len(sc["shots"]) > 1:
                sc["shots"] = sc["shots"][:1]
            done.append(k + 1)
        except Exception as e:
            notes.append(f"scene {k + 1}: {type(e).__name__}: {str(e)[:80]}")
    if done or notes:
        used["space"] = (f"drawn from real photos: scene(s) {done}" if done else "none drawn") + \
            (f" ({'; '.join(notes)[:200]})" if notes else "")
    return done
