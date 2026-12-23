"""Pictures of a named probe, rover, satellite or telescope that show the machine itself.

Shorts 118 and 124 (Voyager 1) never showed the probe: the photo search refuses drawings, no camera has ever seen
Voyager in space, and the only photo titled "Voyager 1" that got through was its launch rocket. Connor said yes
(2026-12-22) to NASA's own artist's views and model photos for a named spacecraft. A real photo of it still comes first,
and OpenCLIP has to say the picture shows a spacecraft, not a rocket, a planet, a chart or people."""
import re
import urllib.parse
from pathlib import Path

PROBE = re.compile(r"\b(probes?|spacecraft|satellites?|landers?|orbiters?|rovers?|space telescopes?)\b", re.I)
KNOWN = re.compile(r"\b(voyager|pioneer 1[01]|new horizons|cassini|galileo spacecraft|juno|parker solar|"
                   r"james webb|jwst|hubble|curiosity|perseverance|europa clipper|osiris-rex|messenger|magellan)\b", re.I)
ROCKET = re.compile(r"\b(launch(?:es|ed|ing)?|lift(?:s|ed|ing)?[- ]?off|blast(?:s|ed|ing)?[- ]?off|rockets?|boosters?|"
                    r"fairings?|encapsulat\w*|launchpad|titan (?:iii|iv|3|4)|atlas v|centaur)\b", re.I)
IN_TITLE = re.compile(r"\b(spacecraft|probe|model|rover|lander|orbiter|telescope|selfie|self-portrait)\b", re.I)
# not the machine: a map with a speck of it on it, or one part of it
MAPS = re.compile(r"\b(heliosheath|heliosphere|heliopause|stagnation|magnetospher\w*|magnetotail|map|chart|diagram|"
                  r"timeline|trajector\w*|locations?|antenna|solar arrays?|instruments?|close-?up|"
                  r"logo|patch|poster|infographic)\b", re.I)
LETTERS = 12              # a drawing with more printed letters than this (its own "NASA" aside) is a labelled one
WIDE = 0.3                # in a photo only a line this much of its width counts: a title, not the signs on a wall
MARGIN = 0.06             # how much more a picture must look like a spacecraft than like anything else: on the PC every
                          # good one had 0.078 or more, a map with a speck on it 0.054 and a far-off capsule 0.036
HULL = re.compile(r"nasa|unitedstates|usa|esa|jpl")
SHOWS = ("a spacecraft with a dish antenna and solar panels floating in space", "a space probe", "a robotic rover on a planet",
         "a space telescope in orbit")
NOT_SHOWS = ("a rocket launching with smoke and flames", "a photo of a planet or moon", "a photo of the Sun",
             "a diagram or chart with labels", "a colourful map of a glowing bubble around the Sun in space", "people in a clean room or at a meeting", "a star field")
MOST = 5                  # pictures downloaded for one kind (real, then artist's views): one OpenCLIP run looks at all
_found = {}               # (folder, name) -> [(path, info)]: one search for all the scenes about the same machine


def is_probe(scene, name=None):
    """Is this scene's named real thing a robotic spacecraft (never a rocket, or a scene about the launch)?"""
    sc = scene if isinstance(scene, dict) else {}
    name = str(name or sc.get("real") or "").strip()
    pic = sc.get("picture") if isinstance(sc.get("picture"), dict) else {}
    art = str(sc.get("art") or "")
    if not name or ROCKET.search(f"{name} {art} {pic.get('thing') or ''} {pic.get('doing') or ''}"):
        return False
    if KNOWN.search(name) or PROBE.search(name):
        return True
    from studio import space
    if space.is_body(name):                                  # "Saturn seen from a probe" is about Saturn
        return False
    thing = f"{art} {pic.get('thing') or ''}"
    return name.lower() in thing.lower() and bool(PROBE.search(thing))


def not_its_rocket(scene, line):
    """The plan's scene, with the spacecraft itself when it asked for its launch rocket under a line that isn't about the
    launch ("It's a seventies space probe beyond the planets" got "Voyager 1 launch" in Short 124)."""
    name = str(scene.get("real") or "") if isinstance(scene, dict) else ""
    if not name or ROCKET.search(str(line or "")) or not ROCKET.search(name):
        return scene
    name = " ".join(ROCKET.sub(" ", name).split()).strip(" ,-")
    if not (KNOWN.search(name) or PROBE.search(name)):
        return scene
    out = {k: v for k, v in scene.items() if k not in ("picture", "footage", "shots")}
    return dict(out, real=name, art=f"{name} gliding through deep space, bright sunlight on it",
                setting="deep space with sharp bright stars")


def is_launch(info):
    """Is this photo of the rocket, going by its title?"""
    return bool(ROCKET.search(str((info or {}).get("title") or "")))


def titled(title, name):
    """Does a title name this machine? A twin's number may be left out ("Artist Concept of Voyager" is Voyager 1 too),
    but never be another one ("Voyager 2")."""
    from studio import footage
    low = f" {title or ''} ".lower()
    words = re.findall(r"[a-z0-9]+", str(name).lower())
    nums = [w for w in words if w.isdigit()]
    names = [w for w in words if not w.isdigit() and w not in ("spacecraft", "probe", "rover", "the", "nasa")]
    if not names or not all(footage._names(w, low) for w in names):
        return False
    if nums and re.search(re.escape(names[-1]) + r"s\b", low):          # "Voyagers in ...": a map of both of them
        return False
    said = re.findall(re.escape(names[-1]) + r"[\s-]*(\d+)\b", low)
    return not (nums and said) or nums[-1] in said


def candidates(answer, name, drawn):
    """The search results to look at: real photos of the machine, or (drawn) NASA's artist's views and models of it."""
    from studio import footage
    out = []
    for it in ((answer or {}).get("collection") or {}).get("items") or []:
        d = ((it or {}).get("data") or [{}])[0] or {}
        nid, title = str(d.get("nasa_id") or ""), str(d.get("title") or "")
        low = f" {title} {d.get('description', '')} ".lower()
        if not nid or d.get("media_type") not in (None, "image") or not it.get("href") or not titled(title, name) \
                or ROCKET.search(title) or MAPS.search(title) or footage._NASA_SKIP.search(low) or footage.not_nasas(low):
            continue
        art = bool(footage.NASA_RENDER.search(low))
        if art != drawn or not (art or IN_TITLE.search(title)):
            continue
        out.append({"id": f"nasa_{nid}", "nasa_id": nid, "manifest": it["href"], "title": title[:120],
                    "about": " ".join(str(d.get("description") or "").split())[:300],
                    "page": f"https://images.nasa.gov/details/{urllib.parse.quote(nid)}", "source": "nasa",
                    "credit": "Illustration: NASA (artist's concept)" if art else "Photo: NASA"})
    return footage.closest_first(out, name)[:MOST]


def views(name, folder):
    """[(path, info)] of the pictures that show the machine, real photos first, best first. Never raises."""
    key = (str(folder), str(name).lower())
    if key in _found:
        return _found[key]
    from studio import footage
    got, seen = [], set()
    base = re.sub(r"\s+\d+$", "", str(name))                 # "Voyager 1" -> "Voyager": how NASA titles most of them
    # the plain name last, and only when nothing was found: "James Webb Space Telescope spacecraft" finds 2 of the 97
    # items that name it, but for Voyager or Cassini the plain name is mostly what they photographed
    for drawn, queries in ((False, [f"{name} spacecraft"]), (True, [f"{name} artist concept", f"{base} artist concept"]),
                           (False, [str(name)])):
        if queries == [str(name)] and got:
            break
        n = 0
        for q in dict.fromkeys(queries):
            try:
                ans = footage._nasa_get(footage.NASA_API + "?" + urllib.parse.urlencode({"q": q[:100], "media_type": "image"}))
                found = candidates(ans, name, drawn)
            except Exception as e:
                print(f"(picture of {name} not searched: {str(e)[:80]})")
                continue
            for c in found:
                if c["id"] in seen or n >= MOST:
                    continue
                seen.add(c["id"])
                try:
                    path = footage.nasa_file(c, folder, dark_ok=True)     # its black edges are space, not a scan's
                    path = path and fill_frame(path, Path(path).with_name(Path(path).stem + "_craft.jpg"))
                    if path and labelled(path, drawn):
                        path = None
                except Exception as e:
                    print(f"(picture {c['id']} of {name} skipped: {str(e)[:80]})")
                    path = None
                if path:
                    got.append((path, dict(c, shows="craft", drawn=drawn), drawn))
                    n += 1
    _found[key] = shown = _that_show_it(got)
    return shown


def labelled(path, drawn=True):
    """Does the picture have writing printed on it (labels, a title)? A machine may carry its name, and a photo of one
    being built may show signs and racks (Cassini's "BLDG. 179")."""
    from PIL import Image
    from studio import screentext
    if screentext.mode() == "off" or not screentext.available():
        return False
    try:
        with Image.open(path) as im:
            width = im.width
        lines = [(t, b) for t, b, sc in screentext.ocr(str(path)) if sc >= screentext.MIN_SCORE]
    except Exception:
        return False
    if not drawn:
        lines = [(t, b) for t, b in lines if b[2] - b[0] >= WIDE * width]
    said = re.sub(r"[^a-z0-9]", "", "".join(t for t, _ in lines).lower())
    return len(HULL.sub("", said)) > LETTERS


def _that_show_it(got):
    from studio import art
    if not got:
        return []
    scores = [MARGIN] * len(got)
    if art.fit_on():
        try:
            sims = art.clip_scores([p for p, _, _ in got], list(SHOWS + NOT_SHOWS))
            scores = [max(r[:len(SHOWS)]) - max(r[len(SHOWS):]) for r in sims]
        except Exception as e:                               # no picture check: the titles alone decide
            print(f"(spacecraft pictures not checked: {str(e)[:80]})")
    keep = [(d, -s, i) for i, ((_, _, d), s) in enumerate(zip(got, scores)) if s >= MARGIN]
    return [got[i][:2] for _, _, i in sorted(keep)]


def photo(scene, name, folder, used=(), opening=False):
    """footage.photo for a scene: a named spacecraft gets a picture of itself that no other scene has, and never its
    launch rocket; anything else is looked up as before. (path, info) or (None, why)."""
    from studio import craft3d, footage
    if craft3d.on():                                         # NASA's 3D model of it, moving (OFF until a sample is OK'd)
        path, info = craft3d.photo(scene, name, folder, used=used, opening=opening)
        if path:
            return path, info
    if not is_probe(scene, name):
        return footage.photo(name, folder, used=used, opening=opening)
    left = [(p, i) for p, i in views(name, folder) if i["id"] not in used and Path(p).exists()]
    if opening:                                              # the first frame may not be half empty dark screen
        from studio import picfix
        left.sort(key=lambda v: picfix.too_dark(v[0], OPEN_DARK))
    if left:
        return left[0][0], dict(left[0][1])
    path, info = footage.photo(name, folder, used=used, opening=opening)
    if path and is_launch(info):
        return None, f"only a launch photo of {name}"
    return path, info


# ---------- making it fill a phone screen ----------

SPACE = 0.4               # at least this share of near-black pixels: a machine on black space, cropped and lifted
MAX_CLOSER = 1.6          # how much closer than a full-height crop, and only while the crop stays CROP_MIN px wide
CROP_MIN = 560
OPEN_DARK = 0.45          # qa.OPEN_DARK_MAX, with room for the camera move


def trimmed(im):
    """The picture without the white caption strip NASA prints under some shuttle photos ("S125E006922")."""
    import numpy as np
    g = np.asarray(im.convert("L").resize((64, im.height)), dtype=np.float32)
    white = np.median(g, axis=1) > 235
    n = 0
    while n < im.height * 0.08 and white[im.height - 1 - n]:
        n += 1
    return im.crop((0, 0, im.width, im.height - n - 2)) if n >= 4 else im


def machine_box(im):
    """(x0, y0, x1, y1, cx, cy) of the biggest lit thing on black space (stars are too small to count), or None."""
    import cv2
    import numpy as np
    k = min(1.0, 640 / max(im.size))
    g = np.asarray(im.convert("L").resize((max(1, round(im.width * k)), max(1, round(im.height * k)))), dtype=np.uint8)
    if float((g < 45).mean()) < SPACE:
        return None
    soft = cv2.GaussianBlur(g, (0, 0), 3)
    lit = (soft > max(28, float(np.median(soft)) + 14)).astype(np.uint8)
    lit = cv2.morphologyEx(lit, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(lit, connectivity=8)
    if n < 2:
        return None
    # detail tells the machine from a glowing cloud or a planet's smooth edge
    edge = np.abs(cv2.Laplacian(g, cv2.CV_32F))
    best = max(range(1, n), key=lambda i: float(edge[lab == i].sum()))
    x, y, w, h, a = (int(v) for v in stats[best])
    if a < 0.004 * g.size:
        return None
    ys, xs = np.nonzero(lab == best)
    wt = edge[ys, xs] + 1.0
    return x / k, y / k, (x + w) / k, (y + h) / k, float((xs * wt).sum() / wt.sum()) / k, float((ys * wt).sum() / wt.sum()) / k


def fill_frame(path, out):
    """Saves the picture to out, ready for a tall phone screen: no caption strip, and a machine on black space centred, close
    up and bright enough to see (a middle crop cut the probe off, and it read as an almost black picture). Returns out."""
    import numpy as np
    from PIL import Image
    with Image.open(path) as f:
        im = trimmed(f.convert("RGB"))
    box = machine_box(im)
    if box:
        x0, y0, x1, y1, cx, cy = box
        h = min(im.height, im.width * 16 / 9)
        need = max((y1 - y0) * 1.25, (x1 - x0) * 1.15 * 16 / 9)
        h = min(h, max(need, h / MAX_CLOSER, min(h, CROP_MIN * 16 / 9)))
        w = h * 9 / 16
        # all of it when it fits, else around its busiest part (the body and the dish, not the end of a boom)
        mx, my = ((x0 + x1) / 2 if x1 - x0 <= w else cx), ((y0 + y1) / 2 if y1 - y0 <= h else cy)
        left, top = min(max(0, mx - w / 2), im.width - w), min(max(0, my - h / 2), im.height - h)
        im = im.crop((round(left), round(top), round(left + w), round(top + h)))
        a = np.asarray(im, dtype=np.uint8)
        top_ = float(np.percentile(a.max(-1), 98))
        if top_ < 200 or a.mean() < 45:                     # NASA's dim Voyager views: lift the shadows, keep the white
            x = np.arange(256) / 255.0
            lut = np.clip(255 * (np.minimum(1.0, x * 255 / max(120.0, top_)) ** 0.7), 0, 255).astype(np.uint8)
            im = Image.fromarray(lut[a])
    im.save(out, quality=95)
    return out
