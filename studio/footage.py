"""Real footage for some scenes, from three free libraries, tried in this order for each scene:
  Pexels   free key (new keys are paused by Pexels for now; one saved earlier still works)
  Pixabay  free key (pixabay.com/api/docs); Pixabay Content License: free in videos, commercial use allowed
  NASA     NASA Image and Video Library, no key at all; NASA media is generally not copyrighted in the US
           (items that credit someone else are skipped), and the description never implies NASA endorses the channel
Keys are saved once with "Connect Stock Footage" (`python -m studio footage connect`); the description credits
every clip anyway. Config "footage_nasa": false leaves NASA out.

Every clip fills the screen (cover-cropped from the middle), as Connor chose. An ordinary 1080p landscape clip
(most of NASA's) is enlarged a lot by that crop, so it's scaled with lanczos and lightly sharpened. Config
"footage_wide": "framed" shows such clips whole over a blurred copy of themselves instead.

The visual planner gives a scene a short "footage" search (like "rocket launch") only when its subject is a real
thing a camera could film. Jarvis looks for a portrait (vertical) clip at least as long as the scene, downloads
the smallest file that is still sharp at 1080x1920, and cuts it to the scene (cover-cropped, 30 fps, no sound,
with the cinematic look's shade behind the counter and caption). At most half the scenes use footage, never the
hook scene (its first frame must match the loop's last), and the AI picture stays the fallback for each scene.
Downloads are kept on D:\\Jarvis on the PC, so the same clip is never fetched twice."""
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

from studio import config, data_dir, guard

API = "https://api.pexels.com/videos/search"
PIXABAY_API = "https://pixabay.com/api/videos/"
NASA_API = "https://images-api.nasa.gov/search"
LICENCE = "Pexels License (free to use in videos, commercial use allowed, no attribution required)"
LICENCES = {"pexels": LICENCE,
            "pixabay": "Pixabay Content License (free to use in videos, commercial use allowed, no attribution required)",
            "nasa": "NASA media (generally not copyrighted in the US; used without implying NASA endorsement)",
            "commons": "Wikimedia Commons photo (public domain, CC0 or CC BY; author and licence credited)"}
NAMES = {"pexels": "Pexels", "pixabay": "Pixabay", "nasa": "NASA", "commons": "Wikimedia Commons"}
MAX_SHARE = 0.5           # at most this share of a Short's scenes use footage
MIN_HEIGHT = 1280         # the smallest file that still looks sharp scaled to 1920 tall
COVER_WIDE = 1440         # a landscape clip at least this tall can still be cropped to fill the screen sharply
MAX_BYTES = 400 << 20     # a download bigger than this is given up (NASA's originals can be huge)
NASA_MAX_SECONDS = 900    # longer NASA videos are talks and briefings, not footage
# NASA items with these in the title or description are people talking or someone else's material
NASA_SKIP = ("interview", "interviews", "briefing", "briefings", "conference", "press release", "q&a", "webinar",
             "podcast", "panel", "live coverage", "livestream", "broadcast", "talks", "lecture", "town hall",
             "remarks", "speech", "newscast", "©", "copyright", "courtesy", "rights reserved", "music video", "trailer")
_NASA_SKIP = re.compile("|".join(rf"(?<!\w){re.escape(w)}(?!\w)" for w in NASA_SKIP))
# archival survey frames: film scans with framelet seams, dropout blocks and reseau marks (test 35's Moon photo)
NASA_PHOTO_SKIP = ("lunar orbiter", "mosaic", "framelet", "framelets", "photographic map", "photomosaic", "reseau",
                   "film scan", "scanned film", "mapping camera", "strip", "swath")
_NASA_PHOTO_SKIP = re.compile("|".join(rf"(?<!\w){re.escape(w)}(?!\w)" for w in NASA_PHOTO_SKIP))
# Short 113 (2026-12-20): NASA's library also holds 1990s computer renders of the station (9802669, 9510834) that
# read as CGI next to real photos. A "photo" whose words say it is drawn or rendered is no photo.
NASA_RENDER = re.compile(r"\b(?:artist'?s?|artists') (?:\w+ )?(?:concept|impression|rendering|illustration|depiction)s?\b|"
                         r"\b(?:illustrations?|renderings?|rendered|computer[- ]generated|cgi|animation|animated|"
                         r"simulation|simulated|graphic|concept art|3-?d model)\b", re.I)


def _key_file(site="pexels"):
    return data_dir("secrets") / f"{site}.txt"


def key(site="pexels"):
    k = (config.general().get(f"{site}_key") or "").strip()
    if not k:
        try:
            k = _key_file(site).read_text().strip()
        except OSError:
            k = ""
    return k


def site_of(k):
    """Which library a pasted key belongs to: "pixabay" (digits-hex), "pexels" (letters and digits) or None."""
    k = (k or "").strip()
    if re.fullmatch(r"\d{3,12}-[0-9a-f]{16,48}", k):
        return "pixabay"
    if re.fullmatch(r"[A-Za-z0-9]{20,100}", k):
        return "pexels"
    return None


def save_key(k):
    """Saves a Pexels or Pixabay key (told apart by its shape). Returns the file."""
    k = (k or "").strip()
    site = site_of(k)
    if not site:
        raise ValueError("that doesn't look like a Pixabay key (numbers, a dash, then letters and numbers, from "
                         "pixabay.com/api/docs) or a Pexels key (letters and numbers, from pexels.com/api)")
    p = _key_file(site)
    p.write_text(k)
    try:
        p.chmod(0o600)
    except OSError:
        pass
    return p


def nasa_on():
    try:
        return config.general().get("footage_nasa", True) is not False
    except Exception:
        return True


def sources():
    """The libraries this computer can use, in the order they're tried."""
    return [s for s in ("pexels", "pixabay") if key(s)] + (["nasa"] if nasa_on() else [])


def ready():
    return bool(sources())


SEARCH = None          # tests swap this: (query, key) -> Pexels' JSON answer
PIXABAY_SEARCH = None  # tests swap this: (query, key) -> Pixabay's JSON answer
NASA_GET = None        # tests swap this: url -> NASA's JSON answer (search, an item's file list, its metadata)
DOWNLOAD = None        # tests swap this: (url, out) -> None


def _get_json(url, headers=None):
    from clipper import youtube
    req = urllib.request.Request(url, headers={"User-Agent": "jarvis-studio", **(headers or {})})
    with urllib.request.urlopen(req, timeout=20, context=youtube._ctx()) as r:
        return json.loads(r.read(20 << 20).decode("utf-8", "replace"))


def _search(query):
    if SEARCH:
        return SEARCH(query, key())
    url = API + "?" + urllib.parse.urlencode({"query": query, "orientation": "portrait", "size": "medium",
                                              "per_page": 12})
    return _get_json(url, {"Authorization": key()})


def _pixabay_search(query):
    if PIXABAY_SEARCH:
        return PIXABAY_SEARCH(query, key("pixabay"))
    url = PIXABAY_API + "?" + urllib.parse.urlencode({"key": key("pixabay"), "q": query[:100], "per_page": 20,
                                                      "safesearch": "true"})
    return _get_json(url)


def _nasa_get(url):
    if NASA_GET:
        return NASA_GET(url)
    return _get_json(url)


def _download(url, out):
    if DOWNLOAD:
        return DOWNLOAD(url, out)
    from clipper import youtube
    tmp = Path(out).with_suffix(".part")
    req = urllib.request.Request(url, headers={"User-Agent": "jarvis-studio"})
    got = 0
    try:
        with urllib.request.urlopen(req, timeout=120, context=youtube._ctx()) as r, open(tmp, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                got += len(b)
                if got > MAX_BYTES:
                    raise ValueError("file too big")
                f.write(b)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    tmp.replace(out)


# words that make a search about space: NASA's real footage is tried first for these
SPACE = {"moon", "lunar", "mars", "planet", "rocket", "launch", "space", "astronaut", "orbit", "satellite", "sun",
         "solar", "star", "stars", "galaxy", "nebula", "asteroid", "comet", "meteor", "saturn", "jupiter", "venus",
         "mercury", "neptune", "uranus", "pluto", "iss", "telescope", "eclipse", "spacecraft", "shuttle", "aurora",
         "cosmos", "universe", "milky", "crater", "spacewalk", "earth from space"}
_FILLER = {"the", "a", "an", "of", "in", "on", "and", "with", "at", "to", "from", "for", "over", "under", "into"}


def _stems(text):
    return {w[:5] for w in re.findall(r"[a-z0-9]+", str(text).lower()) if w not in _FILLER and len(w) > 2}


def matches(query, text):
    """True when every word of the search shows up in the clip's own tags, title or link (first 5 letters, so
    "launch" matches "launching"). A clip that doesn't is skipped: the AI picture is a better fit than a loose one."""
    want = _stems(query)
    return not want or want <= _stems(text)


def is_space(query):
    q = str(query).lower()
    return bool(set(re.findall(r"[a-z]+", q)) & SPACE) or "earth from space" in q


def choose(answer, seconds, used=(), query=""):
    """The best clip in a Pexels answer for a scene this long: {"id", "url", "file", "user", "page"} or None."""
    best = None
    for v in (answer or {}).get("videos") or []:
        if not isinstance(v, dict) or v.get("id") in used or float(v.get("duration") or 0) < seconds + 0.3:
            continue
        if query and not matches(query, f"{v.get('url', '')} {v.get('tags', '')} {v.get('alt', '')}".replace("-", " ")):
            continue
        files = [f for f in v.get("video_files") or [] if isinstance(f, dict) and f.get("link")
                 and str(f.get("file_type", "")).endswith("mp4") and (f.get("height") or 0) >= MIN_HEIGHT
                 and (f.get("width") or 0) < (f.get("height") or 0)]
        if not files:
            continue
        f = min(files, key=lambda f: f.get("height") or 0)           # the smallest that's still sharp
        user = ((v.get("user") or {}).get("name") or "")[:80]
        cand = {"id": v["id"], "url": f["link"], "height": f.get("height"), "user": user, "page": v.get("url") or "",
                "duration": float(v.get("duration") or 0), "source": "pexels",
                "credit": f"Video by {user or 'a Pexels creator'} on Pexels"}
        if best is None or cand["height"] < best["height"]:
            best = cand
    return best


def choose_pixabay(answer, seconds, used=(), query=""):
    """The best clip in a Pixabay answer: portrait first, then landscape tall enough to crop, then 1080p landscape
    (shown framed); the smallest sharp file of each. None if nothing fits."""
    best = None
    for v in (answer or {}).get("hits") or []:
        if not isinstance(v, dict) or f"pixabay_{v.get('id')}" in used or float(v.get("duration") or 0) < seconds + 0.3:
            continue
        if query and not matches(query, f"{v.get('tags', '')} {str(v.get('pageURL', '')).replace('-', ' ')}"):
            continue
        for f in (v.get("videos") or {}).values():
            if not isinstance(f, dict) or not str(f.get("url") or "").startswith("https://"):
                continue
            w, h = int(f.get("width") or 0), int(f.get("height") or 0)
            if w < h and h >= MIN_HEIGHT:
                rank = 0
            elif w >= h and h >= COVER_WIDE:
                rank = 1
            elif w >= h and h >= 1080:
                rank = 2
            else:
                continue
            user = str(v.get("user") or "")[:80]
            cand = {"id": f"pixabay_{v['id']}", "url": f["url"], "height": h, "user": user,
                    "page": str(v.get("pageURL") or ""), "duration": float(v.get("duration") or 0), "source": "pixabay",
                    "credit": f"Video by {user or 'a Pixabay creator'} on Pixabay", "_rank": (rank, h)}
            if best is None or cand["_rank"] < best["_rank"]:
                best = cand
    if best:
        best.pop("_rank")
    return best


def _nasa_seconds(meta):
    """A NASA item's length in seconds from its metadata.json (0 if it isn't there)."""
    for k, v in (meta or {}).items() if isinstance(meta, dict) else []:
        if not str(k).endswith(":Duration"):
            continue
        v = str(v).strip()
        m = re.fullmatch(r"(\d+):(\d{1,2}):(\d{1,2}(?:\.\d+)?)", v)
        if m:
            return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
        m = re.match(r"(\d+(?:\.\d+)?)\s*s", v)
        if m:
            return float(m[1])
    return 0.0


def nasa_candidates(answer, used=(), query=""):
    """NASA search results worth trying: real footage (not talks or briefings), not credited to someone else, about
    the search's subject."""
    out = []
    for it in ((answer or {}).get("collection") or {}).get("items") or []:
        d = ((it or {}).get("data") or [{}])[0] or {}
        nid = str(d.get("nasa_id") or "")
        text = f" {d.get('title', '')} {d.get('description', '')} ".lower()
        if not nid or f"nasa_{nid}" in used or d.get("media_type") not in (None, "video") or not it.get("href") \
                or _NASA_SKIP.search(text):
            continue
        if query and not matches(query, f"{text} {' '.join(str(k) for k in d.get('keywords') or [])}"):
            continue
        out.append({"id": f"nasa_{nid}", "nasa_id": nid, "manifest": it["href"], "title": str(d.get("title") or "")[:120],
                    "about": " ".join(str(d.get("description") or "").split())[:300],
                    "user": "NASA", "page": f"https://images.nasa.gov/details/{urllib.parse.quote(nid)}",
                    "source": "nasa", "credit": "Video: NASA"})
    return out


def _nasa_files(cand, seconds):
    """The item's mp4s, best first, once its metadata says it's long enough and not too long; [] otherwise."""
    files = [u for u in _nasa_get(cand["manifest"]) or [] if isinstance(u, str)]
    meta = next((u for u in files if u.endswith("metadata.json")), None)
    secs = _nasa_seconds(_nasa_get(meta)) if meta else 0.0
    if secs and not (seconds + 0.3 <= secs <= NASA_MAX_SECONDS):
        return [], secs
    order = ("~orig.mp4", "~large.mp4", "~medium.mp4")
    mp4 = sorted((u for u in files if any(u.endswith(o) for o in order)),
                 key=lambda u: next(i for i, o in enumerate(order) if u.endswith(o)))
    return [u.replace("http://", "https://", 1) for u in mp4], secs


# ---------- real photos of named things (config "real_photos", or --new-looks) ----------
PHOTO_ORDER = ("~large.jpg", "~orig.jpg", "~medium.jpg")


def photos_on():
    try:
        return config.general().get("real_photos", False) is True
    except Exception:
        return False


def _names(word, text):
    """True when this word of a name is in the text as a word of its own ("sr71" also finds "SR-71")."""
    parts = re.findall(r"[a-z]+|\d+", word)
    start = r"(?<!\d)" if word[0].isdigit() else r"(?<![a-z0-9])"
    end = r"(?!\d)" if word[-1].isdigit() else r"s?(?![a-z])"
    return re.search(start + r"[^a-z0-9]*".join(parts) + end, text) is not None


CREDIT = re.compile(r"\bcredits?:\s*([^.;\n]{0,120})", re.I)
COMPANY = re.compile(r"\b(spacex|space x|boeing|northrop|grumman|ball|lockheed|martin|blue origin|rocket lab|raytheon|maxar|"
                     r"digitalglobe|getty|reuters|associated press|esa|jaxa|eso|roscosmos)\b", re.I)


def not_nasas(text):
    """Does a NASA item credit someone else? "Credit: NASA/Chris Gunn" is NASA's own (every credit after a space was
    refused by mistake, James Webb's photos among them, 2026-12-22); one shared with a company or another agency is
    left alone, since the free-to-use rule may not cover their part."""
    return any(not m.group(1).lower().startswith("nasa") or COMPANY.search(m.group(1)) for m in CREDIT.finditer(text or ""))


def nasa_photo_candidates(answer, name, used=(), loose=False):
    """NASA image results of this named thing (every word of the name in the title), not talks or someone else's
    material, closest titles first."""
    out = []
    words = [w for w in re.findall(r"[a-z0-9]+", str(name).lower()) if len(w) > 1 or w.isdigit()]
    for it in ((answer or {}).get("collection") or {}).get("items") or []:
        d = ((it or {}).get("data") or [{}])[0] or {}
        nid = str(d.get("nasa_id") or "")
        text = f" {d.get('title', '')} {d.get('description', '')} {' '.join(str(k) for k in d.get('keywords') or [])} "
        low = text.lower()
        if not nid or f"nasa_{nid}" in used or d.get("media_type") not in (None, "image") or not it.get("href") \
                or _NASA_SKIP.search(low) or _NASA_PHOTO_SKIP.search(low) or NASA_RENDER.search(low) \
                or not_nasas(low):
            continue
        # whole words only: "Electron" (the rocket) matched "electronic" and brought back an F-15 (Short 54).
        # In the TITLE (Grok's eighth directive, 2026-12-10): a photo that only mentions "Great Pyramid" in its
        # description can be of the pyramid next door (the Sun/pyramid sample showed Khafre's).
        ttl = f" {str(d.get('title') or '')} ".lower()
        # loose (night sky photos, video 93): ISS photos are titled by their frame number ("iss030e...") and say
        # "lightning" only in the description and keywords
        if not words or not all(_names(w, low if loose else ttl) for w in words):
            continue
        out.append({"id": f"nasa_{nid}", "nasa_id": nid, "manifest": it["href"], "title": str(d.get("title") or "")[:120],
                    "about": " ".join(str(d.get("description") or "").split())[:300],
                    "page": f"https://images.nasa.gov/details/{urllib.parse.quote(nid)}", "source": "nasa",
                    "credit": "Photo: NASA"})
    return closest_first(out, name)


def closest_first(cands, name):
    """Candidates whose title says the least besides the name first ("Great Pyramid of Giza" before "Pyramid of
    Khafre with the Great Pyramid behind"), keeping the library's order otherwise."""
    words = set(re.findall(r"[a-z0-9]+", str(name).lower()))
    extra = lambda c: len([w for w in re.findall(r"[a-z]{3,}", re.sub(r"\.\w+$", "", c.get("title", "")).lower())  # noqa: E731
                           if w not in words and w not in _FILLER and w not in ("jpg", "photo", "file")])
    return sorted(cands, key=extra)


def photo_problem(path, dark_ok=False):
    """Why a downloaded photo can't be shown, or "": a long survey strip (an orbiter's map swath, the Short 17
    Olympus Mons picture), a tiny file, one with wide black margins (a tilted map tile or scan), or a mosaic with
    missing-data lines or black dropout blocks (the Moon photo that opened tests 35 and 36)."""
    try:
        import numpy as np
        from PIL import Image
        with Image.open(path) as im:
            w, h = im.size
            if min(w, h) < 400:
                return f"too small ({w}x{h})"
            if max(w, h) / min(w, h) > 2.2:
                return f"a long strip ({w}x{h})"
            g = np.asarray(im.convert("L").resize((96, 96)), dtype=np.float32)
            dark = float((g < 12).mean())
            # a whole planet or moon sits on black space: its dark edges are the sky, not a scan's margins
            # (picture quality fix 3: this refused every full-disc Moon, leaving video 87 an Apollo ground shot)
            if dark > 0.15 and not dark_ok:
                return f"{dark:.0%} black margins"
            from studio import art                # missing-data lines and black dropout blocks (tests 35 and 36)
            drop = art.photo_dropouts(im)
        return f"missing-data blocks ({drop:.2%} of it)" if drop > art.DROPOUT_MAX else ""
    except Exception as e:
        return f"unreadable ({str(e)[:60]})"


# ---------- Wikimedia Commons: real photos of named things NASA doesn't have (Grok's seventh directive) ----------
# The Starship sample (2026-12-10) painted made-up ships: NASA's library has few Starship photos it may show (most
# credit SpaceX, which NASA_SKIP rightly refuses). Commons has free photos of most named machines and places, no
# key needed. Only public domain, CC0 and CC BY photos are used (no share-alike, which could reach the whole
# video); the author and licence go in the Short's credits.
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
COMMONS_GET = None        # tests swap this: url -> JSON
COMMONS_AGENT = "JarvisStudio/1.0 (personal science Shorts tool; free photos with credit)"
COMMONS_SKIP = re.compile(r"\b(render(ing)?|artist'?s? (concept|impression|rendering)|illustration|diagram|logo|"
                          r"map|drawing|painting|model|toy|lego|replica|mock-?up|cgi|3d|animation|poster|stamp|"
                          r"patch|insignia|chart|graph|screenshot|water-?colou?r|engraving|etching|lithograph|"
                          r"daguerr?e?otype)\b", re.I)


def commons_on():
    try:
        return config.general().get("photos_commons", True) is not False
    except Exception:
        return True


def _commons_get(url):
    if COMMONS_GET:
        return COMMONS_GET(url)
    return _get_json(url, {"User-Agent": COMMONS_AGENT})


def _plain(html):
    return " ".join(re.sub(r"<[^>]+>", " ", str(html or "")).split())


def commons_licence_ok(short):
    """True for public domain, CC0 and CC BY (any version); never share-alike or non-commercial."""
    s = str(short or "").strip().lower()
    if not s or "sa" in re.findall(r"[a-z]+", s) or "nc" in re.findall(r"[a-z]+", s) or "nd" in re.findall(r"[a-z]+", s):
        return False
    return s.startswith(("public domain", "pd", "cc0", "cc-zero", "cc by ", "cc-by-", "cc by-")) or s == "cc by"


def full_credit(credit, page, licence):
    """A Commons photo's credit as its licence asks for it. CC BY wants the photo's title and page, the author, a link to
    the licence and a word that it was changed (Short 130, 2026-12-22: the description named only the author and "CC BY
    3.0"). Built from the asset row, so a Short made earlier gets it too when its description is written again. Any
    other credit comes back as it is."""
    credit, page = str(credit or ""), str(page or "")
    m = re.search(r"\bcc[ -]by[ -](\d\.\d)(?:[ -]([a-z]{2,4}))?\b", str(licence or ""), re.I)
    if "via Wikimedia Commons" not in credit or "/File:" not in urllib.parse.unquote(page) or not m:
        return credit
    title = urllib.parse.unquote(page).split("/File:", 1)[1].replace("_", " ")
    title = re.sub(r"\.\w{3,4}$", "", title).strip()
    who = credit.removeprefix("Photo: ").rsplit(", via Wikimedia Commons", 1)[0]
    who = re.sub(r", cc[ -]by[^,]*$", "", who, flags=re.I)
    law = f"https://creativecommons.org/licenses/by/{m.group(1)}/" + (f"{m.group(2).lower()}/" if m.group(2) else "")
    text = (f'Photo: "{title}" by {who}, {page} , CC BY {m.group(1)}{" " + m.group(2).upper() if m.group(2) else ""} '
            f"( {law} ), cropped and recoloured")
    return re.sub(r"[<>]", "", text)                    # YouTube refuses a description with either


def commons_candidates(answer, name, used=()):
    """Commons search results that are a real photo of this named thing (every word of the name in the file name),
    closest titles first, with a free licence, big enough, and not a render, drawing or model."""
    out = []
    words = [w for w in re.findall(r"[a-z0-9]+", str(name).lower()) if len(w) > 1 or w.isdigit()]
    pages = ((answer or {}).get("query") or {}).get("pages") or {}
    pages = sorted(pages.values(), key=lambda p: p.get("index", 0)) if isinstance(pages, dict) else list(pages)
    for pg in pages:
        info = ((pg or {}).get("imageinfo") or [{}])[0] or {}
        meta = info.get("extmetadata") or {}
        val = lambda k: _plain((meta.get(k) or {}).get("value"))     # noqa: E731
        title = str(pg.get("title") or "")
        cid = "commons_" + re.sub(r"[^A-Za-z0-9]+", "_", title)[:80]
        low = f" {title} {val('ImageDescription')} {val('ObjectName')} ".lower()
        url = info.get("thumburl") or info.get("url")
        if cid in used or not url or not str(info.get("mime") or "image/jpeg").startswith("image/jpeg"):
            continue
        if not commons_licence_ok(val("LicenseShortName")) or COMMONS_SKIP.search(low):
            continue
        if min(int(info.get("width") or 0), int(info.get("height") or 0)) < 700:
            continue
        # every word of the name in the file's TITLE (Grok's eighth directive: a photo only mentioning the Great
        # Pyramid in its description can be of the pyramid next door)
        if not words or not all(_names(w, f" {title} {val('ObjectName')} ".lower()) for w in words):
            continue
        artist = val("Artist")[:60] or "unknown author"
        out.append({"id": cid, "url": url, "title": title.replace("File:", "")[:120],
                    "page": info.get("descriptionurl") or "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title),
                    "source": "commons", "licence": val("LicenseShortName")[:40],
                    "credit": f"Photo: {artist}, {val('LicenseShortName')[:40]}, via Wikimedia Commons"})
    return closest_first(out, name)


def _commons_search(words):
    """Commons' answer to a photo search. "Search is currently too busy" comes back as an answer too, and used to count as
    no photo (Short 127, 2026-12-22): then the plain search, which is lighter, is tried. A good answer is kept on disk: it
    is used again for COMMONS_KEEP_DAYS, and at any age while Commons is busy (it was for 5 of 7 searches that day).
    Raises when there is no answer at all."""
    kept, age = _kept_search(words)
    if kept and age < COMMONS_KEEP_DAYS:
        return kept
    try:
        ans = _ask_commons(words)
    except Exception:
        if kept:
            return kept
        raise
    if (ans.get("query") or {}).get("pages") if isinstance(ans, dict) else False:
        _keep_search(words, ans)
    return ans


COMMONS_KEEP_DAYS = 14


def _search_file(words):
    """Where the answer to a Commons search is kept, or None (tests that bring their own answers)."""
    if COMMONS_GET:
        return None
    from studio import engines
    name = re.sub(r"[^a-z0-9]+", "_", str(words).lower()).strip("_")[:60]
    return engines.outputs_dir("commons_searches") / f"{name}_{hashlib.sha1(str(words).encode()).hexdigest()[:8]}.json"


def _kept_search(words):
    """(the kept answer to this search, its age in days), or (None, 0)."""
    try:
        f = _search_file(words)
        if f and f.is_file():
            return json.loads(f.read_text(encoding="utf-8")), (time.time() - f.stat().st_mtime) / 86400
    except Exception:
        pass
    return None, 0


def _keep_search(words, ans):
    try:
        f = _search_file(words)
        if f:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(ans), encoding="utf-8")
    except Exception:
        pass


def _ask_commons(words):
    """One Commons search over the network (see _commons_search)."""
    for n, extra in enumerate((" filetype:bitmap", "")):
        if n:
            time.sleep(BUSY_WAIT)
        ans = _commons_get(COMMONS_API + "?" + urllib.parse.urlencode(
            {"action": "query", "format": "json", "generator": "search", "gsrsearch": words + extra, "gsrnamespace": 6,
             "gsrlimit": 15, "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1600}))
        err = ans.get("error") if isinstance(ans, dict) else None
        if not err:
            return ans
    raise RuntimeError(f"Commons is busy ({str((err.get('info') if isinstance(err, dict) else err) or err)[:80]})")


BUSY_WAIT = 2.0          # seconds before a busy Commons is asked again


def commons_photo(name, folder, used=(), query=None, accept=None, most=4, body=False):
    """(path, info) of a free Wikimedia Commons photo of this named thing, or (None, why). Never raises.
    query: the search words (default: the name); accept: path -> a score (higher is better) or None to refuse it,
    and then the best-scoring of the first `most` usable photos wins."""
    try:
        ans = _commons_search(str(query or name)[:80])
        best = _Best(accept)
        for c in commons_candidates(ans, name, used)[:most]:
            out = Path(folder) / f"{c['id']}.jpg"
            if not out.exists():
                try:
                    _download(c["url"], out)
                except Exception:
                    continue
            bad = photo_problem(out, dark_ok=body)
            if not bad and best.offer(out, c):
                return out, c
            if bad:
                out.unlink(missing_ok=True)
        if best.pick:
            return best.pick
        return None, f"Commons: no free photo of \"{name}\""
    except Exception as e:
        return None, f"Commons photo search failed: {str(e)[:100]}"


# What satellites see at night (the lightning sample, video 91, 2026-12-16; video.sky_photo names these): each is
# looked for under the words its real photos carry in their TITLE, with searches that find them. Mostly dark
# pictures by nature, so their black edges are sky, not a scan's margins. Tried in order, NASA first.
SKY_PHOTOS = {
    "earth at night": [("Black Marble", "Black Marble Earth at night"), ("Earth at Night", "Earth at night city lights"),
                       ("city lights", "city lights from space station")],
    "sunrise from space": [("sunrise", "sunrise seen from the International Space Station"),
                           ("sunrise", "orbital sunrise space station"), ("sunrise", "sunrise over Earth from orbit"),
                           ("sunset", "sunset seen from the International Space Station")],
    "lightning from space": [("lightning", "lightning seen from the International Space Station"),
                             ("lightning", "lightning from space station"), ("thunderstorm", "thunderstorm from space station"),
                             ("lightning", "lightning flash rate map")],
}


# NASA Earth Observatory's own Black Marble world maps (public domain, fixed addresses): the last resort for "Earth
# at night" when the library searches find nothing (the re-make, video 93, painted a smeared map instead).
SKY_DIRECT = {
    "earth at night": [
        ("https://eoimages.gsfc.nasa.gov/images/imagerecords/144000/144898/BlackMarble_2016_3km.jpg",
         "Earth at Night (Black Marble 2016)", "https://earthobservatory.nasa.gov/features/NightLights"),
        ("https://eoimages.gsfc.nasa.gov/images/imagerecords/79000/79765/dnb_land_ocean_ice.2012.3600x1800.jpg",
         "Earth at Night (Black Marble 2012)", "https://earthobservatory.nasa.gov/images/79765/night-lights-2012-map"),
    ],
}


NIGHT_DARK_MAX = 0.75    # a night photo is dark by nature (black ocean, black sky), but never nearly all black


SKY_FALLBACK = {"earth at night": "Earth", "lightning from space": "lightning", "sunrise from space": "Earth"}


def _not_black(path):
    """accept for night photos: refused when almost all flat black (video 93's payoff), else its brightness."""
    from studio import picfix
    d = picfix.dark(path)
    return None if d is None or d > NIGHT_DARK_MAX else 1.0 - d


# ChatGPT directive 3 (Short 112, ISS sunrises, Connor's pick 3): scored by brightness alone, a bright sunrise shot
# from the ground at Kennedy beat the station crew's own orbital sunrises (iss023e057948, iss024e006136), and the
# picture check then threw it out. A photo taken from orbit (a station or shuttle crew frame, or one that says so)
# now beats any ground photo; brightness only decides between two of the same kind.
ORBIT_WORDS = re.compile(r"\b(?:international space station|aboard the (?:station|iss|space shuttle)|from (?:the )?"
                         r"(?:iss|orbit|space|the station)|expedition \d+|crew ?members?|cupola|orbital|earth limb|"
                         r"earth observations?|astronaut photograph)\b", re.I)
GROUND_WORDS = re.compile(r"\b(?:kennedy space center|ksc|launch ?pad|launch complex|cape canaveral|beach|"
                          r"vehicle assembly building|press site|causeway|runway|ground[- ]based)\b", re.I)
ORBIT_IDS = re.compile(r"^(?:nasa_)?(?:iss\d{3}e|sts\d{3}|s\d{2,3}e|issea|iss0)", re.I)


def from_orbit(info):
    """1 for a photo taken from orbit, -1 for one taken on the ground, 0 when its words don't say."""
    info = info if isinstance(info, dict) else {}
    nid = str(info.get("nasa_id") or info.get("id") or "")
    text = f"{info.get('title', '')} {info.get('about', '')}"
    if ORBIT_IDS.search(nid) or ORBIT_WORDS.search(text):
        return -1 if GROUND_WORDS.search(text) and not ORBIT_IDS.search(nid) else 1
    return -1 if GROUND_WORDS.search(text) else 0


def _orbit_first(path, info=None):
    """accept for sky photos: never almost-black; a photo from orbit first, then the brighter one."""
    base = _not_black(path)
    if base is None:
        return None
    return base + float(from_orbit(info))


_orbit_first.wants_info = True


def sky_photo(name, folder, used=()):
    """(path, info) of a real photo for a SKY_PHOTOS name, or (None, why). Never an almost-black one. Never raises."""
    why = []
    key = str(name).strip().lower()
    for title, q in SKY_PHOTOS.get(key, []):
        got, w = _nasa_photo(title, folder, used, query=q, accept=_orbit_first, most=6, body=True, loose=True)
        if not got and commons_on():
            got, w = commons_photo(title, folder, used, query=q, accept=_orbit_first, most=6, body=True)
        if got:
            return got, w
        why.append(str(w))
    for url, title, page in SKY_DIRECT.get(key, []):
        cid = "nasa_eo_" + re.sub(r"[^A-Za-z0-9]+", "_", url.rsplit("/", 1)[-1])[:60]
        if cid in used:
            continue
        out = Path(folder) / f"{cid}.jpg"
        try:
            Path(folder).mkdir(parents=True, exist_ok=True)
            if not out.exists():
                _download(url, out)
            if photo_problem(out, dark_ok=True) or _not_black(out) is None:
                why.append(f"{title}: not usable")
                continue
            return out, {"id": cid, "title": title, "page": page, "source": "nasa", "credit": "Image: NASA Earth Observatory"}
        except Exception as e:
            why.append(f"{title}: {str(e)[:60]}")
    return None, "; ".join(why)[:200] or f"no photo of \"{name}\""


def photo(name, folder, used=(), opening=False):
    """(path, info) of a real photo of this named thing (an aircraft, spacecraft, telescope, planet...): NASA's
    library first, then Wikimedia Commons (config "photos_commons": false leaves it out); or (None, why). Never
    raises. Picture quality fix 3 (Connor, 2026-12-12; config "photo_pick", on): a planet, moon or the Sun gets a
    photo that shows it whole ("Moon" found a flat grey Apollo ground shot for video 87's opening), the clearest of
    a few; the opening photo of anything else is the most vivid of the first few. With none whole, as before."""
    from studio import photofirst
    if photofirst.is_generic(name):               # a thing the picture model breaks, not a named one (pick 1)
        return photofirst.find(name, folder, used)
    if str(name).strip().lower() in SKY_PHOTOS:
        got, why = sky_photo(name, folder, used)
        if got:
            return got, why
        # never a painted stand-in (video 93's smeared AI map): the real daytime Earth, or a real lightning photo
        name = SKY_FALLBACK.get(str(name).strip().lower(), name)
    from studio import space
    accept = space.judge(name, opening=opening)
    if accept is not None:
        body = space.is_body(name)
        for q in (space.queries(name) if body else [name]):
            got, why = _nasa_photo(name, folder, used, query=q, accept=accept, most=6, body=body)
            if not got and commons_on():
                got, why = commons_photo(name, folder, used, query=q, accept=accept, most=6, body=body)
            if got:
                return got, why
    got, why = _nasa_photo(name, folder, used)
    if got or not commons_on():
        return got, why
    got2, why2 = commons_photo(name, folder, used)
    if not got2 and photofirst.also_known(name):  # Short 127: "none found for Great Pyramid of Giza"
        got2, why3 = photofirst.find(photofirst.also_known(name), folder, used)
        why2 = why3 if got2 else f"{why2}; {why3}"
    return (got2, why2) if got2 else (None, f"{why}; {why2}")


class _Best:
    """Keeps the best photo by `accept` (path -> score or None; an accept with `wants_info` also gets the photo's
    info). Without accept the first usable one wins at once. The runners-up are kept too (ChatGPT directive 3,
    pick 3): when the picture check turns the best one down, the next one is tried instead of none."""

    def __init__(self, accept=None):
        self.accept, self._pick, self.score, self.ranked = accept, None, None, []

    def offer(self, out, info):
        """True when this photo should be used straight away (no accept); else it is kept if it scores best."""
        if self.accept is None:
            return True
        try:
            sc = self.accept(out, info) if getattr(self.accept, "wants_info", False) else self.accept(out)
        except Exception:
            sc = None
        if sc is not None:
            self.ranked.append((sc, out, info))
            if self.score is None or sc > self.score:
                self._pick, self.score = (out, info), sc
        return False

    @property
    def pick(self):
        """(path, info) of the best one, with up to PHOTO_SPARES runners-up in info["others"] ([{path, ...info}])."""
        if not self._pick:
            return None
        out, info = self._pick
        rest = [dict(i, path=str(o)) for _, o, i in sorted(self.ranked, key=lambda r: -r[0])
                if o != out][:PHOTO_SPARES]
        if rest:
            info = dict(info, others=[{k: v for k, v in r.items() if k != "others"} for r in rest])
        return out, info


PHOTO_SPARES = 2          # runners-up kept for the picture check: the best 3 are tried, not just the brightest


def nasa_file(c, folder, dark_ok=False):
    """The downloaded picture of one search result, or None when it can't be had or isn't fit to show."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    files = [u for u in _nasa_get(c["manifest"]) or [] if isinstance(u, str)]
    jpg = sorted((u for u in files if any(u.lower().endswith(o) for o in PHOTO_ORDER)),
                 key=lambda u: next(i for i, o in enumerate(PHOTO_ORDER) if u.lower().endswith(o)))
    out = folder / f"{c['id']}.jpg"
    for u in jpg:
        if out.exists():
            break
        try:
            _download(u.replace("http://", "https://", 1), out)
        except Exception:
            continue
    if out.exists() and photo_problem(out, dark_ok=dark_ok):
        out.unlink(missing_ok=True)       # a survey strip or a scan with black edges: try the next one
    return out if out.exists() else None


def _nasa_photo(name, folder, used=(), query=None, accept=None, most=4, body=False, loose=False):
    try:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        ans = _nasa_get(NASA_API + "?" + urllib.parse.urlencode({"q": str(query or name)[:100], "media_type": "image"}))
        best = _Best(accept)
        for c in nasa_photo_candidates(ans, name, used, loose=loose)[:most]:
            out = nasa_file(c, folder, dark_ok=body)
            if out and best.offer(out, c):
                return out, c
        if best.pick:
            return best.pick
        return None, f"NASA: no photo of \"{name}\" fit to show"
    except Exception as e:
        return None, f"NASA photo search failed: {str(e)[:100]}"


def wide_mode():
    """How a wide clip too small to crop sharply is shown: "crop" (Connor's choice, 2026-11-24: fill the screen,
    a little sharpened) or "framed" (whole, over a blurred copy). Config "footage_wide"."""
    m = str(config.general().get("footage_wide", "crop")).lower()
    return m if m in ("crop", "framed") else "crop"


def _layout(path):
    """"cover" (fill the screen), "cover-sharpen" (a small wide clip cropped to fill, then sharpened) or "framed"
    (shown whole over a blurred copy) for a downloaded clip."""
    from clipper import media
    info = media.probe(path)
    w, h = info.get("width") or 0, info.get("height") or 0
    if w >= h and h < COVER_WIDE:
        return ("framed" if wide_mode() == "framed" else "cover-sharpen"), float(info.get("duration") or 0)
    return "cover", float(info.get("duration") or 0)


def fetch(query, seconds, used=(), skip=()):
    """(local file, info) for a clip matching the search, downloaded once; or (None, reason). Tries each library
    this computer can use in turn (sources()); info has "source", "credit", "layout" and "skip" (seconds to start
    in, past a title card). used: clips to avoid while there is another one. skip: clips never to give back (they
    have writing burned into them)."""
    if not ready():
        return None, "no footage library (run Connect Stock Footage)"
    guard.allow("web.read", f"stock footage search: {query}", record=False)
    from studio import engines
    why = []
    order = sources()
    if "nasa" in order and is_space(query):          # real NASA footage first for space subjects
        order = ["nasa"] + [s for s in order if s != "nasa"]
    for site in order:
        try:
            out, info = _fetch_from(site, query, seconds, used, engines.outputs_dir("footage"),
                                    **({"skip": skip} if skip else {}))
        except Exception as e:
            out, info = None, f"{NAMES[site]} search failed: {str(e)[:100]}"
        if out:
            info.setdefault("layout", "cover")
            info.setdefault("skip", 0.0)
            return out, info
        why.append(info)
    return None, "; ".join(why)


def _fetch_from(site, query, seconds, used, folder, skip=()):
    used = set(used) | set(skip)
    if site in ("pexels", "pixabay"):
        answer = _search(query) if site == "pexels" else _pixabay_search(query)
        pick = choose if site == "pexels" else choose_pixabay
        info = pick(answer, seconds, used, query) or pick(answer, seconds, set(skip), query)   # fresh first, else a used one
        if not info:
            return None, f"{NAMES[site]}: nothing long enough for \"{query}\""
        name = f"pexels_{info['id']}_{info['height']}.mp4" if site == "pexels" else f"{info['id']}_{info['height']}.mp4"
        out = folder / name
        if not out.exists():
            try:
                _download(info["url"], out)
            except Exception as e:
                return None, f"{NAMES[site]} download failed: {str(e)[:100]}"
        info["layout"], _ = _layout(out)
        return out, info
    # NASA: a few results in turn; the first that's real footage, long enough and downloads is used
    every = nasa_candidates(_nasa_get(NASA_API + "?" + urllib.parse.urlencode({"q": query[:100], "media_type": "video"})),
                            used=set(skip), query=query)
    cands = ([c for c in every if c["id"] not in used] + [c for c in every if c["id"] in used])[:4]  # fresh first
    for c in cands:
        files, secs = _nasa_files(c, seconds)
        out = folder / f"{c['id']}.mp4"
        for u in files:
            if out.exists():
                break
            try:
                _download(u, out)
            except Exception:
                continue
        if not out.exists():
            continue
        try:
            layout, dur = _layout(out)
        except Exception:
            continue
        dur = dur or secs
        if dur < seconds + 0.3:
            continue
        # NASA clips usually open on a title card: start a little way in
        return out, dict(c, url=str(out), duration=dur, layout=layout, skip=round(min(8.0, 0.15 * dur, dur - seconds - 0.3), 2))
    return None, f"NASA: no footage for \"{query}\""


def _vf(W, H, fps, layout):
    look = "eq=saturation=1.05:contrast=1.03"
    if layout != "framed":
        # a small wide clip is enlarged a lot when cropped to fill: lanczos scaling and a light unsharp keep it crisp
        sharp = ":flags=lanczos" if layout == "cover-sharpen" else ""
        after = ",unsharp=5:5:0.7:5:5:0.0" if layout == "cover-sharpen" else ""
        return (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase{sharp},crop={W}:{H},fps={fps},setsar=1"
                f"{after},{look}[b]")
    w4, h4 = W // 4, H // 4
    # the whole clip across the middle, over a blurred, darker copy of itself that fills the screen
    return (f"[0:v]fps={fps},split[a][f];[a]scale={w4}:{h4}:force_original_aspect_ratio=increase,crop={w4}:{h4},"
            f"boxblur=12:2,scale={W}:{H},eq=brightness=-0.14:saturation=0.9,setsar=1[bg];"
            f"[f]scale={W}:-2,setsar=1[fg];[bg][fg]overlay=0:(H-h)/2,setsar=1,{look}[b]")


BAR_MIN = 0.06           # black bars at least this much of the height, above and below


def barred(path):
    """Does this clip have black bars baked in above and below (a wide film in a normal frame)? Filling a phone screen keeps
    them. A whole Sun or planet on black isn't barred: its edge is round, not straight across. Never raises."""
    import numpy as np
    from studio import frames
    try:
        fps, n = frames.size(path)
        seen = barred_n = 0
        for _t, fr in frames.sampled(path, max(0.5, n / fps / 5)):
            h, w = fr.shape[:2]
            half = max(8, int(h * 9 / 16) // 2)                       # the part of it a phone screen shows
            g = fr.max(axis=2)[:, max(0, w // 2 - half):w // 2 + half]
            lit = np.where(np.percentile(g, 98, axis=1) > 28)[0]
            if not len(lit):
                continue                                              # a black moment says nothing
            seen += 1
            top, low = int(lit[0]), int(lit[-1])
            pad = max(2, h // 120)                                    # past the soft edge
            if top >= BAR_MIN * h and h - 1 - low >= BAR_MIN * h and low - top > 4 * pad:
                barred_n += all(float((g[r] > 28).mean()) > 0.9 for r in (top + pad, low - pad))
        return seen > 0 and barred_n > seen / 2
    except Exception:
        return False


def scene_clip(src, seconds, out, shade_png=None, W=1080, H=1920, fps=30, start=0.0, layout="cover"):
    """The footage cut to one scene: W x H ("cover": cropped to fill; "framed": whole, over a blurred copy),
    30 fps, no sound, the shade on top. Returns out."""
    from clipper import media
    vf = _vf(W, H, fps, layout)
    # looped, so a clip that turns out a little shorter than the library said still fills the scene
    args = ["-y", "-stream_loop", "-1", "-ss", f"{start:.2f}", "-t", f"{seconds:.3f}", "-i", str(src)]
    if shade_png:
        args += ["-i", str(shade_png), "-filter_complex", f"{vf};[b][1:v]overlay=0:0[v]", "-map", "[v]"]
    else:
        args += ["-filter_complex", vf, "-map", "[b]"]
    media.run_h264(args + ["-an"], ["-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)], 18)
    return Path(out)


def shade_png(shade, out):
    """The cinematic shade as a black PNG with transparency, for ffmpeg to lay over footage."""
    import numpy as np
    from PIL import Image
    a = (np.clip(shade[:, :, 0], 0, 1) * 255).astype("uint8")
    rgba = np.zeros(a.shape + (4,), dtype="uint8")
    rgba[:, :, 3] = a
    Image.fromarray(rgba, "RGBA").save(out)
    return Path(out)


def pick_scenes(scenes, spans, first=()):
    """Which scenes get footage: those the planner gave a search, not the hook, longest first, at most half. first:
    scenes whose own picture was thrown out for a stock one; they always get their clip and count toward the half."""
    want = [k for k, sc in enumerate(scenes) if k > 0 and isinstance(sc, dict)
            and str(sc.get("footage") or "").strip() and spans[k] >= 1.2]
    cap = int(len(scenes) * MAX_SHARE)
    must = [k for k in want if k in first]
    rest = sorted((k for k in want if k not in first), key=lambda k: -spans[k])
    return sorted(must + rest[:max(0, cap - len(must))])


def connect():
    """Asks for a key in the terminal and saves it (the launcher runs this)."""
    print("Stock footage for the Shorts, all free:")
    print(" - NASA's video library needs no key and is used already" + ("" if nasa_on() else " (switched off in settings)") + ".")
    print(" - Pixabay: make a free account at https://pixabay.com/accounts/register, then open")
    print("   https://pixabay.com/api/docs while signed in. Your key is shown in green under \"Parameters\".")
    print("   (A Pexels key works too, if you have one.)")
    k = input("Paste your Pixabay key here (or just press Enter to use NASA only): ").strip()
    if not k:
        print("No key saved. NASA footage will be used." if nasa_on() else "No key saved.")
        return None
    p = save_key(k)
    site = site_of(k)
    try:
        info = _search("ocean waves") if site == "pexels" else _pixabay_search("ocean waves")
        n = len(info.get("videos") or info.get("hits") or [])
        print(f"Saved. {NAMES[site]} answered with {n} clips for a test search, so footage is ready.")
    except Exception as e:
        print(f"Saved to {p}, but a test search didn't work yet: {str(e)[:120]}")
    return p
