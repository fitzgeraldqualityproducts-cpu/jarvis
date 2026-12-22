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
SHOWS = ("a spacecraft with a dish antenna and solar panels floating in space", "a space probe", "a robotic rover on a planet",
         "a space telescope in orbit")
NOT_SHOWS = ("a rocket launching with smoke and flames", "a photo of a planet or moon", "a photo of the Sun",
             "a diagram or chart with labels", "people in a clean room or at a meeting", "a star field")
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
                or ROCKET.search(title) or footage._NASA_SKIP.search(low) or re.search(r"credit[s]?:\s*(?!nasa)", low):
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
    for drawn, queries in ((False, [f"{name} spacecraft"]), (True, [f"{name} artist concept", f"{base} artist concept"])):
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
                    path = footage.nasa_file(c, folder)
                except Exception:
                    path = None
                if path:
                    got.append((path, dict(c, shows="craft", drawn=drawn), drawn))
                    n += 1
    _found[key] = shown = _that_show_it(got)
    return shown


def _that_show_it(got):
    from studio import art
    if not got:
        return []
    scores = [0.0] * len(got)
    if art.fit_on():
        try:
            sims = art.clip_scores([p for p, _, _ in got], list(SHOWS + NOT_SHOWS))
            scores = [max(r[:len(SHOWS)]) - max(r[len(SHOWS):]) for r in sims]
        except Exception as e:                               # no picture check: the titles alone decide
            print(f"(spacecraft pictures not checked: {str(e)[:80]})")
    keep = [(d, -s, i) for i, ((_, _, d), s) in enumerate(zip(got, scores)) if s >= 0]
    return [got[i][:2] for _, _, i in sorted(keep)]


def photo(scene, name, folder, used=(), opening=False):
    """footage.photo for a scene: a named spacecraft gets a picture of itself that no other scene has, and never its
    launch rocket; anything else is looked up as before. (path, info) or (None, why)."""
    from studio import footage
    if not is_probe(scene, name):
        return footage.photo(name, folder, used=used, opening=opening)
    for path, info in views(name, folder):
        if info["id"] not in used and Path(path).exists():
            return path, dict(info)
    path, info = footage.photo(name, folder, used=used, opening=opening)
    if path and is_launch(info):
        return None, f"only a launch photo of {name}"
    return path, info
