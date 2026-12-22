"""Two or three of a thing as the answer, really shown two or three times (2026-12-22). Short 130 said "lighter by about
two Great Pyramids" over a photo of one, and the final review scored that answer picture 3 out of 10. The picture model
can't count, and there is no free photo of two pyramids that fills a phone screen (Khafre's next door isn't "Great").

When the payoff is 2 or 3 of a thing that a real photo in the Short already shows, that photo fills the screen once for
each of them, one above the other. It goes on the sheet of the stills check like any other picture; no Claude call.

OFF until Connor approves a sample: config "answer_panels", or `--new-looks` for one run.
"""
import re
from pathlib import Path

COUNTS = ("2", "3")
GAP = 10                 # the white line between two panels, in pixels
FORCE = False


def on():
    if FORCE:
        return True
    try:
        from studio import config
        return config.general().get("answer_panels", False) is True
    except Exception:
        return False


def _is_of(name, unit):
    """Is a photo of `name` ("Great Pyramid of Giza") one of these ("Great Pyramids")?"""
    words = re.findall(r"[a-z]+", str(unit).lower())
    if not words:
        return False
    last = words[-1]
    ones = {last, last[:-1] if last.endswith("s") else last, last[:-2] if last.endswith("es") else last,
            last[:-3] + "y" if last.endswith("ies") else last}
    have = set(re.findall(r"[a-z]+", str(name or "").lower()))
    return bool(ones & have) and set(words[:-1]) <= have


def _source(raw, info, folder):
    """The photo as it came (the scene's own copy is already cropped to a tall screen), else that copy."""
    p = Path(folder) / f"{info.get('id')}.jpg"
    return p if info.get("id") and p.exists() else Path(str(raw))


def _kept(path, w, h):
    """The share of the photo that is left when it fills w x h."""
    from PIL import Image
    with Image.open(path) as im:
        a, b = im.width / im.height, w / h
    return min(a, b) / max(a, b)


def draw(src, out, n, thing=""):
    """The photo n times, one above the other, filling a 1080x1920 screen."""
    from PIL import Image, ImageOps
    from studio import art
    W, H = art.PHOTO_W, art.PHOTO_H
    h = (H - GAP * (n - 1)) // n
    im = Image.open(src).convert("RGB")
    side = art.crop_side(im, thing, W, h) if thing and im.width / im.height > W / h else 0.5
    one = ImageOps.fit(im, (W, h), Image.LANCZOS, centering=(side, 0.5))
    page = Image.new("RGB", (W, H), (255, 255, 255))
    for i in range(n):
        page.paste(one, (0, i * (h + GAP) if i < n - 1 else H - h))
    page.save(out)
    return Path(out)


def apply(scenes, lines, beats, raws, photos, used, folder):
    """Puts the panels on the payoff scene and notes them with its photo. True when it did. Never raises."""
    if not on():
        return False
    try:
        from studio import art, photofirst, space, video
        got = video.answer_things(scenes, lines, beats)
        if not got or got[1] not in COUNTS or got[0] not in raws:
            return False
        k, n, unit = got[0], int(got[1]), got[2]
        W, h = art.PHOTO_W, art.PHOTO_H // n
        # the earlier scene's first: "this is one", then two of the very same
        have = [(_source(raws[j], photos[j], folder), j) for j in range(k + 1) if j in photos and j in raws
                and isinstance(scenes[j], dict) and not photos[j].get("drawn") and not photos[j].get("still")
                and not photos[j].get("panels")
                and _is_of(f"{scenes[j].get('real') or ''} {photos[j].get('title') or ''}", unit)]
        if not have:
            return False
        src, j = max(have, key=lambda x: (round(_kept(x[0], W, h), 1), -x[1]))
        name = str(scenes[j].get("real") or unit)
        out = draw(src, Path(folder) / f"panels_{k + 1:02d}_{n}_hd.png", n, photofirst.crop_thing(name))
        if space.is_body(name):
            space.sun_colours(out, name)
        photos[k] = dict({x: v for x, v in photos[j].items() if x != "second"}, panels=n, of=unit,
                         painted=(photos.get(k) or {}).get("painted") or raws[k],
                         frame={"size": [art.PHOTO_W, art.PHOTO_H], "fill": 1.0, "kept": round(_kept(src, W, h), 3)})
        raws[k] = out
        sc = scenes[k]
        sc.pop("footage", None)                          # no moving clip of one of them over it
        if isinstance(sc.get("shots"), list):
            sc["shots"] = sc["shots"][:1]
        used["answer_panels"] = f"scene {k + 1} shows the photo of scene {j + 1} {n} times, one for each of the {n} {unit}"
        return True
    except Exception as e:
        print(f"(answer panels skipped: {str(e)[:100]})")
        return False


def said(lines, photos):
    """The lines for the picture check, which is told what the panels are for (it calls a doubled thing broken)."""
    out = list(lines or [])
    for k, ph in (photos or {}).items():
        if isinstance(ph, dict) and ph.get("panels") and k < len(out):
            out[k] = (f"{out[k]} (this picture shows the same real photo {ph['panels']} times on purpose, one for each of the "
                      f"{ph['panels']} {ph.get('of') or 'things'})")
    return out
