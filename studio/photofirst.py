"""Real photo first for the things the picture model can't draw (Connor's pick 1, 2026-12-18: "make pictures perfect
the first time so that redraws happen less or not at all").

Every test Short from 90 to 109 needed at least one redraw round, and most of the rounds were for the same kinds of
picture: airliners with doubled wings and stacked tails (every jet scene of 103, 105 and 109), melted computer
chips (101, 102), smeared painterly mountains and seas (103, 105). The stills check caught them, but a repaint by
the same model came out broken again, and the 15-30 minute redraw round followed.

So a scene whose picture is about one of these things, and that names no real thing of its own, gets a real photo
of it looked for first: Pixabay (when its free key is set), then Wikimedia Commons. The scene's "real" name is set
to the thing's key ("airliner"), so the normal real-photo step finds it (footage.photo -> find()) and keeps it only
when OpenCLIP says it shows the scene. With no photo that fits, the scene is painted exactly as before. Scenes that
compare or combine things ("as tall as", "stacked", "inside") and the scenes about planets stay painted: a photo
can't show those. No Claude call. Config "photo_first": false turns it off.
"""
import re

CROWD_WORDS = (r"\b(crowds?|(?:packed )?(?:stadiums?|arenas?|stands|squares?|streets?)(?: (?:full|packed|filled) "
               r"(?:of|with) (?:tiny |small |cheering )?(?:people|fans))|packed (?:stadiums?|arenas?|stands|squares?|"
               r"streets?)|audiences?|spectators|throngs?)\b")

# (key, what the scene's picture words say, Pixabay search, [(word every Commons title must have, Commons search)])
THINGS = [
    ("airliner", r"\b(jet ?liners?|airliners?|passenger (?:jets?|planes?)|jet planes?|jets?(?![- ]streams?)|air ?planes?|planes?|"
                 r"aircraft)\b(?![- ]stream)",
     "airliner flying", [("airliner", "airliner in flight"), ("Boeing", "Boeing 787 in flight"),
                         ("Airbus", "Airbus A350 in flight")]),
    ("helicopter", r"\bhelicopters?\b", "helicopter flying", [("helicopter", "helicopter in flight")]),
    ("computer chip", r"\b(computer chips?|microchips?|silicon chips?|processor chips?|(?:micro)?processors?|cpus?|"
                      r"silicon wafers?|circuit boards?)\b",
     "computer chip processor", [("microprocessor", "microprocessor die"), ("CPU", "CPU chip")]),
    ("laptop", r"\blaptops?\b", "laptop desk", [("laptop", "laptop computer")]),
    ("smartphone", r"\b(smart ?phones?|mobile phones?|cell ?phones?)\b", "smartphone hand",
     [("smartphone", "smartphone")]),
    ("rocket", r"\b(rocket launch(?:es)?|rockets?)\b", "rocket launch", [("launch", "rocket launch")]),
    # Short 124 (radio signals): three painted dishes in a row came out warped; Voyager's own "white dish" isn't one
    ("radio dish", r"\b(radio (?:telescopes?|dish(?:es)?|antennas?)|satellite dish(?:es)?|ground (?:station )?antennas?)\b",
     "radio telescope dish", [("radio telescope", "radio telescope dish"), ("antenna", "Deep Space Network antenna")]),
    ("satellite", r"\bsatellites?\b", "satellite orbit", [("satellite", "satellite in orbit")]),
    ("car", r"\b(cars?|sedans?)\b", "car road", [("car", "car on road")]),
    ("train", r"\b(trains?|locomotives?)\b", "train railway", [("train", "train")]),
    ("ship", r"\b(cargo ships?|container ships?|cruise ships?|ocean liners?|ships?)\b", "ship sea",
     [("ship", "ship at sea")]),
    ("telescope", r"\btelescopes?\b", "telescope", [("telescope", "telescope dome")]),
    ("microscope", r"\bmicroscopes?\b", "microscope laboratory", [("microscope", "microscope")]),
    # what Shorts compare weights and sizes with. Short 116's "about a hundred elephants" showed only clouds
    ("elephant", r"\belephants?\b", "elephant herd", [("elephants", "African elephants herd"), ("elephant", "African elephant")]),
    ("whale", r"\b(?:blue |humpback |sperm )?whales?\b", "whale ocean", [("whale", "humpback whale breaching")]),
    ("school bus", r"\bschool bus(?:es)?\b", "yellow school bus", [("school bus", "yellow school bus")]),
    # Short 127 (2026-12-22): a Short about the Great Pyramid showed sand dunes, because only "desert" was known here
    ("pyramid", r"\b(?:(?:great |egyptian |giza |ancient |stone )+pyramids?|pyramids? (?:of|at) (?:giza|egypt|khufu|cheops)|"
                r"pyramids?)\b", "great pyramid giza", [("Pyramid Khufu", "Pyramid of Khufu"), ("Great Pyramid", "Great Pyramid of Giza"),
                                                        ("Pyramid Giza", "Pyramid Giza")]),
    # scenery the model smears into paint (Short 103's sea, Short 105's mountain)
    ("mountain", r"\b(snow[- ]capped (?:mountains?|peaks?)|mountains?|mountain peaks?|summits?)\b",
     "mountain peak snow", [("mountain", "mountain peak")]),
    ("beach", r"\bbeach(?:es)?\b", "sandy beach", [("beach", "sandy beach")]),
    ("sea", r"\b(oceans?|ocean waves|sea waves|seas?(?![- ]level))\b", "ocean waves", [("ocean", "ocean waves")]),
    ("desert", r"\b(deserts?|sand dunes?)\b", "desert dunes", [("desert", "desert dunes")]),
    ("glacier", r"\b(glaciers?|icebergs?|ice sheets?)\b", "glacier ice", [("glacier", "glacier")]),
    ("volcano", r"\bvolcano(?:es|s)?\b", "volcano", [("volcano", "volcano")]),
    ("waterfall", r"\bwaterfalls?\b", "waterfall", [("waterfall", "waterfall")]),
    ("canyon", r"\bcanyons?\b", "canyon", [("canyon", "canyon")]),
    ("forest", r"\b(forests?|rainforests?)\b", "forest trees", [("forest", "forest")]),
    # Short 117 (cloud weight, 2026-12-20): the payoff's painted "packed stadium full of tiny people" came out
    # distorted (stills check: major). A crowd is a real photo first, the payoff included (see prepare)
    ("crowd", CROWD_WORDS, "stadium crowd", [("crowd", "crowd stadium"), ("crowd", "crowd of people")]),
]
_RX = [(key, re.compile(rx, re.I), pix, commons) for key, rx, pix, commons in THINGS]
KEYS = {key for key, *_ in THINGS}
SCENERY = {"mountain", "beach", "sea", "desert", "glacier", "volcano", "waterfall", "canyon", "forest"}

# a picture a single photo can't show: a comparison, a combination, a cut-away, a model, a far-off world
COMPOSITE = re.compile(r"\b(as (?:big|tall|wide|long|high|heavy|deep|small|large|thick) as|next to|beside|alongside|"
                       r"stacked|on top of|inside|towering over|compared|comparison|versus|vs\.?|cross[- ]section|"
                       r"cut[- ]?away|diagram|cartoon|toy|lego|miniature|model of|giant|shrunk|split screen|"
                       r"made of|filled with|full of|row of|rows of|pile of|stack of)\b", re.I)
WORLDS = re.compile(r"\b(moon|mars|jupiter|saturn|venus|mercury|neptune|uranus|pluto|europa|titan|asteroid|comet|"
                    r"galaxy|nebula|black hole|alien|another planet|outer space)\b", re.I)


def on():
    try:
        from studio import config
        return config.general().get("photo_first", True) is not False
    except Exception:
        return True


# "a stone temple in the desert" is about the temple: the scenery is only where it stands. "A wide view over the
# mountains" or "sunrise above the sea" is about the scenery.
_WHERE = re.compile(r"\b(?:in|on|at|over|across|above|against|behind|near|beside|amid|from|under|by|around)"
                    r"(?: [\w'-]+){0,4} $", re.I)
_VIEW = re.compile(r"\b(?:an?|the|of|and|with|very|wide|aerial|close|close-up|distant|real|photo|photograph|picture|view|shot|"
                   r"scene|landscape|panorama|sun|sunlight|sunrise|sunset|dawn|dusk|sky|skies|clouds?|light|morning|evening|night|"
                   r"golden|bright|warm|soft|dramatic|beautiful|huge|vast|looking|flying|high|low|down|out)\b", re.I)


def _background(text, m):
    """True when this scenery word only says where the picture's thing is."""
    before = text[:m.start()]
    w = _WHERE.search(before)
    return bool(w and re.search(r"[a-z]{3}", _VIEW.sub(" ", before[:w.start()]), re.I))


def thing_of(text):
    """The key of the thing a picture's words are about (the one named first; a place only when no thing is), or ""."""
    best, text = None, str(text or "")
    for key, rx, _p, _c in _RX:
        m = rx.search(text)
        if not m or key in SCENERY and _background(text, m):
            continue
        rank = (key in SCENERY, m.start())
        if best is None or rank < best[0]:
            best = (rank, key)
    return best[1] if best else ""


def things_in(text):
    """Every thing key named in these words."""
    return {key for key, rx, _p, _c in _RX if rx.search(str(text or ""))}


def want(scene, line=""):
    """The thing key to look for a real photo of for this scene, or ""."""
    if not isinstance(scene, dict) or scene.get("real") or scene.get("footage_only"):
        return ""
    words = " ".join(str(scene.get(f) or "") for f in ("art",)).strip()
    # "a stadium full of people" is one photo of a crowd, not a combination of things
    # and "a giant radio dish" is simply one: real ones are giant
    plain = re.sub(r"\bgiant (?=(?:white |steel )?(?:radio|satellite) )", "", re.sub(CROWD_WORDS, " ", words, flags=re.I), flags=re.I)
    if not words or COMPOSITE.search(plain):
        return ""
    key = thing_of(words)
    if not key:
        return ""
    if WORLDS.search(words) and key != "satellite":
        return ""                                  # space pictures are drawn by code (space.py)
    return key


def prepare(scenes, lines=(), skip=()):
    """(scenes, notes): the scenes a real photo is looked for first get their "real" name. skip: scene indexes left
    as they are (the payoff, whose picture is the Short's literal absurd picture). Never raises."""
    if not on():
        return scenes, []
    out, notes = [], []
    for k, sc in enumerate(scenes or []):
        try:
            key = want(sc, lines[k] if k < len(lines) else "")
            if k in set(skip or ()) and key not in ("crowd", "pyramid"):
                key = ""                           # the payoff keeps its painting, unless it's a crowd (Short 117)
            if key:
                sc = dict(sc, real=key, photo_first=True)
                notes.append(f"scene {k + 1}: real photo of {key} first")
        except Exception:
            pass
        out.append(sc)
    return out, notes


def crop_thing(name):
    """The machine a found photo is of, for its crop (art.crop_side), or "": scenery fills the whole photo."""
    key = str(name or "").strip().lower()
    return key if key in KEYS and key not in SCENERY and key != "crowd" else ""


def also_known(name):
    """The thing whose own searches find a named thing its name alone didn't ("Great Pyramid of Giza"), or ""."""
    return "pyramid" if re.search(r"\bgreat pyramid\b|\bpyramids?\b.*\b(?:giza|khufu|cheops)\b", str(name or ""), re.I) else ""


def is_generic(name):
    return str(name or "").strip().lower() in KEYS


# ---------- finding the photo ----------

PIXABAY_IMAGES = "https://pixabay.com/api/"
PIXABAY_IMAGES_GET = None      # tests swap this: (query, key) -> Pixabay's JSON answer
MIN_SIDE = 900                  # a photo smaller than this on its short side looks soft at 1080 x 1920


def _pixabay_images(query, key, upright=False):
    if PIXABAY_IMAGES_GET:
        return PIXABAY_IMAGES_GET(query, key)
    import urllib.parse
    from studio import footage
    return footage._get_json(PIXABAY_IMAGES + "?" + urllib.parse.urlencode(
        {"key": key, "q": query[:100], "image_type": "photo", "per_page": 20, "safesearch": "true",
         **({"orientation": "vertical"} if upright else {})}))


# Short 110 (2026-12-19, chips): the "real photo first" step found Pixabay pictures, but they were glowing CGI chip
# renders tagged "technology, digital, circuit", which the stills check called "a stylized glowing blue circuit
# graphic, not a real photo". Those tags (and Pixabay's own non-photo types) are refused now.
NOT_A_PHOTO = re.compile(r"\b(illustration|render(?:ing)?|3d|cgi|drawing|cartoon|toy|model|ai[- ]generated|ai|"
                         r"artificial intelligence|digital|abstract|futuristic|cyber\w*|neon|glow\w*|hologram\w*|"
                         r"background|wallpaper|concept|binary|matrix|sci-?fi|fantasy|graphic|vector|design)\b")
# things Pixabay mostly answers with renders: Wikimedia Commons (real photos of real processors) is tried first
# (and for the pyramids, where the title says which one it is)
COMMONS_FIRST = {"computer chip", "satellite", "pyramid"}
# Pixabay's tags never say which pyramid it is: twice its photo in Short 127 was Khafre's, the one next to the Great Pyramid
NO_PIXABAY = {"pyramid"}


def pixabay_photo(key, query, folder, used=(), upright=False):
    """(path, info) of a free Pixabay photo for this search, or (None, why). upright: only one taller than it is wide.
    Never raises."""
    from pathlib import Path
    from studio import footage
    try:
        pk = footage.key("pixabay")
        if not pk:
            return None, "Pixabay: no key"
        ans = _pixabay_images(query, pk, **({"upright": True} if upright else {})) or {}
        tried = 0
        for h in ans.get("hits") or []:
            if not isinstance(h, dict) or not h.get("id"):
                continue
            pid = f"pixabay_{h['id']}"
            url = h.get("largeImageURL") or h.get("webformatURL")
            if pid in used or not url or min(int(h.get("imageWidth") or 0), int(h.get("imageHeight") or 0)) < MIN_SIDE:
                continue
            if upright and int(h.get("imageHeight") or 0) <= int(h.get("imageWidth") or 0):
                continue
            tags = str(h.get("tags") or "").lower()
            if str(h.get("type") or "photo").lower() != "photo" or NOT_A_PHOTO.search(tags):
                continue
            tried += 1
            if tried > 4:
                break
            out = Path(folder) / f"{pid}.jpg"
            if not out.exists():
                try:
                    footage._download(url, out)
                except Exception:
                    continue
            if footage.photo_problem(out):
                out.unlink(missing_ok=True)
                continue
            return out, {"id": pid, "title": f"{key} ({tags[:60]})"[:120], "source": "pixabay",
                         "page": h.get("pageURL") or "https://pixabay.com", "licence": "Pixabay Content License",
                         "credit": f"Photo: {str(h.get('user') or 'a Pixabay creator')[:40]} on Pixabay"}
        return None, f"Pixabay: no photo of \"{key}\""
    except Exception as e:
        return None, f"Pixabay photo search failed: {str(e)[:100]}"


# words that say how a picture looks, not what is in it: a photo search needs only the things
_LOOKS = set("""a an the one two three some single each its their your of in on at to by for from with and or as into onto over under
above below beside behind near around through across inside against along up down out off top bottom side front back very small
tiny little big large huge giant tall long short wide open closed whole half soft gentle gently slowly bright dark warm cool cold
hot golden silver red orange yellow green blue purple pink brown white black grey gray clear glassy shiny smooth matte wet dry
light lit sunlit sunny morning evening afternoon dawn dusk midday noon day night daylight sunlight backlit glowing blurred blurry
background close closeup close-up macro detail view shot photo picture scene wide-angle identical same another other seen showing
simple clean plain ordinary classic old new beautiful cozy cosy lone resting standing sitting lying placed""".split())
_NOT_ONE = re.compile(r"\b(as \w+ as|compared|comparison|versus|vs|side by side|cross[- ]section|cut[- ]?away|diagram|cartoon|toy|lego|"
                      r"miniature|giant|shrunk|split screen|made of|stack(?:ed)? of|tower of)\b", re.I)
_SPACE = re.compile(r"\b(earths?|sun|stars?|planets?|moons?|space|orbit|spacecraft|probe|rocket)\b", re.I)


def searches(art_words):
    """Pixabay searches for an everyday picture, the most exact first: "One brown egg boiling in a small steel saucepan" ->
    ["egg boiling steel saucepan", "egg boiling steel", "egg boiling"]. [] for a picture no single photo can show."""
    text = str(art_words or "")
    if _NOT_ONE.search(text) or WORLDS.search(text) or _SPACE.search(text):
        return []
    # the first part names the thing; what comes after a comma is mostly light and mood
    words = [w for w in re.findall(r"[a-z]+(?:-[a-z]+)*", text.split(",")[0].lower()) if w not in _LOOKS and len(w) > 2]
    words = list(dict.fromkeys(words))[:4]
    return [" ".join(words[:n]) for n in range(len(words), 1, -1)] or ([words[0]] if words else [])


_STATE = set("""soft-boiled hard-boiled boiling boiled cooking steaming sleeping asleep running falling holding pressing
splashing person people hand hands water table kitchen room street city""".split())


def main_words(art_words):
    """The things a picture is of, for "do these two show the same thing?": {"egg"} for an egg boiling in a pan and for a
    soft-boiled egg in a cup. Empty for a picture no everyday photo can show."""
    asks = searches(art_words)
    return {w[:-1] if w.endswith("s") else w for w in (asks[-1].split() if asks else []) if w not in _STATE}


def colourless(path):
    """True for a black-and-white photo: between two colour pictures it looks like a mistake (a coffee mug, 2026-12-22)."""
    from PIL import Image
    try:
        px = sorted(max(p) - min(p) for p in Image.open(path).convert("RGB").resize((64, 64)).getdata())
        return px[int(len(px) * 0.98)] < COLOUR_MIN
    except Exception:
        return False


COLOUR_MIN = 14                 # the most colourful 2% of a photo has at least this much colour (0-255)


def everyday(art_words, folder, used=(), most=6, upright=False):
    """[(search, path, info)]: Pixabay photos that may show an everyday picture, two per search, for the picture check to
    choose from. Short 129 (2026-12-22, boiling an egg): the painted eggs failed, Commons has no photo titled "brown egg
    boiling in a", and both egg scenes showed Earth instead. A photo whose own tags name neither of the picture's first two
    things is left out (a misty field came first for "heavy rain hammering walker"). upright: only
    photos taller than they are wide, which keep their whole thing in the frame. No Claude call. Never raises."""
    out, tried = [], set(used)
    try:
        asks = searches(art_words)
        main = [w[:-1] if w.endswith("s") else w for w in re.split(r"[ -]", asks[-1])] if asks else []
        for q in asks:
            got = 0
            for _ in range(4):
                path, info = pixabay_photo(q, q, folder, tried, upright=upright)
                if not path:
                    break
                tried.add(info["id"])
                tags = str(info.get("title") or "").split("(", 1)[-1].lower()
                if not any(w in tags for w in main if len(w) > 2 and w not in _LOOKS and w != "heavy") or colourless(path):
                    continue
                out.append((q, path, info))
                got += 1
                if got == 2 or len(out) >= most:
                    break
            if len(out) >= most:
                break
    except Exception as e:
        print(f"(everyday photo search skipped: {str(e)[:100]})")
    return out


def find(name, folder, used=()):
    """(path, info) of a real photo of this thing key ("airliner"), or (None, why): Pixabay first, then Commons
    (and NASA for a satellite or rocket). Never raises."""
    from studio import footage
    key = str(name or "").strip().lower()
    row = next((r for r in _RX if r[0] == key), None)
    if not row:
        return None, f"not a known thing: {name}"
    from pathlib import Path
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    _k, _rx, pix, commons = row
    why = []

    def from_commons():
        if not footage.commons_on():
            return None, ""
        for word, q in commons:
            got, w = footage.commons_photo(word, folder, used, query=q)
            if got:
                return got, w
            why.append(w)
        return None, ""

    if key in COMMONS_FIRST:
        got, w = from_commons()
        if got:
            return got, w
    got, w = (None, "") if key in NO_PIXABAY else pixabay_photo(key, pix, folder, used)
    if got:
        return got, w
    why.append(w)
    if key in ("satellite", "rocket"):
        got, w = footage._nasa_photo(key, folder, used)
        if got:
            return got, w
        why.append(w)
    if key not in COMMONS_FIRST:
        got, w = from_commons()
        if got:
            return got, w
    return None, "; ".join(x for x in why if x)[:200]
