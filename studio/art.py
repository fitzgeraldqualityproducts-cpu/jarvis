"""AI illustrations behind the scenes (SDXL-Turbo, see studio/engines.py). Each scene gets one picture of
what its line is about (objects or scenery, never text, numbers or people); Jarvis still draws every number
and word on top, so nothing the viewer reads comes from the image model. The picture is dimmed and softened
so the numbers stay easy to read, and the raw pictures are kept (on D:\\Jarvis on the PC) so a re-render
doesn't make them again."""
import hashlib
import re
from pathlib import Path

import numpy as np

from studio import engines

STYLE = {"diagram": ("stylised digital illustration, clean shapes, soft lighting, deep blue and teal tones, "
                     "cinematic, uncluttered, vertical composition, no text"),
         "hud": ("stylised 3D render, simple low-poly shapes, first-person view, bright natural daylight, soft "
                 "shadows, vivid sky, wide angle, vertical composition, no text")}
# Grok's eighth directive (2026-12-10): one visual language. The Sun/pyramid sample put real photos next to
# "low-poly 3D" paintings. With photo-real on, the paintings match the photos (with the RealVisXL model, which
# draws real things far more cleanly). OFF until Connor approves a sample; on for --new-looks test Shorts.
# 2026-12-11 (Connor: compare two art styles): a clean stylised 3D look, for test runs only (`--style 3d`).
STYLE["3d"] = ("clean stylised 3D render, the subject instantly recognisable with its true real-world shape and "
               "proportions, bright soft studio lighting, crisp edges, smooth materials, consistent bright palette, "
               "high detail, cinematic, vertical composition, no text")
STYLE["real"] = ("photorealistic photograph, natural light, real textures, sharp focus, documentary style, wide "
                 "angle, vertical composition, no text")


def photo_real_on():
    """Config "photo_real" (OFF until Connor approves a sample): paint in the photo-real style."""
    try:
        from studio import config
        return config.general().get("photo_real", False) is True
    except Exception:
        return False


def skip_sharpen():
    """Grok's twelfth directive (2026-12-11): the Moon backpack sample's photo-real pictures looked crunchy and
    painted, because Real-ESRGAN's 4x sharpening ran on top of the photo-real model's already detailed pictures.
    Photo-real pictures (RealVisXL or SDXL-Lightning) are only enlarged smoothly. Config "sharpen_photo_real": true
    = sharpen them anyway."""
    try:
        from studio import config
        if config.general().get("sharpen_photo_real", False) in (True, "half"):
            return False
    except Exception:
        pass
    return photo_real_on() and model_name() in ("realvis", "lightning")


HALF_MIX = 0.5           # share of the Real-ESRGAN copy in a "half" sharpened picture (the rest: a smooth enlargement)


def sharpen_mix():
    """How much of the Real-ESRGAN copy a picture shows (1 = all of it). Picture quality fix 1 (Connor, 2026-12-12):
    video 87's photo-real planets looked smeared, because they were only stretched to full size (the full sharpener
    made the Moon backpack sample crunchy). Config "sharpen_photo_real": "half" sharpens photo-real pictures and
    blends the result half-and-half with the smooth enlargement: real detail, no crunch. OFF until Connor approves
    a sample; on for `--better-pictures` runs."""
    try:
        from studio import config
        if config.general().get("sharpen_photo_real", False) == "half" and photo_real_on() \
                and model_name() in ("realvis", "lightning"):
            return HALF_MIX
    except Exception:
        pass
    return 1.0


def style_for(look):
    if look == "hud" and photo_real_on():
        return STYLE["real"]
    return STYLE.get(look, STYLE["diagram"])


GEN_W, GEN_H = 512, 896          # SDXL-Turbo's sweet spot, portrait; scaled up to 1080x1920
HD_W, HD_H = 768, 1344           # config art_size "hd" (OFF until Connor OKs a PC sample): 1.5x more detail per side
DIM = 0.45                       # brightness kept: the numbers on top must stay the brightest thing
LICENCE = "AI illustration made with SDXL-Turbo (Stability AI Community License; commercial use allowed under $1M revenue)"
LICENCES = {"turbo": LICENCE,
            "realvis": "AI illustration made with RealVisXL V5.0 Lightning (CreativeML Open RAIL++-M; commercial use allowed)",
            "lightning": ("AI illustration made with SDXL 1.0 + SDXL-Lightning 4-step (CreativeML Open RAIL++-M; commercial "
                          "use allowed)")}
# Picture models (config "art_model"). "realvis" draws objects and machines far more cleanly than SDXL-Turbo at about
# the same speed (5 steps), but stays OFF until Connor approves a sample (CLAUDE.md habit). ~7 GB, downloaded once to D:.
# "lightning" (2026-12-11, Connor's pick): SDXL 1.0 with ByteDance's SDXL-Lightning 4-step UNet, sharper than Turbo at
# the same 4 steps; ~7 GB more on D:. OFF until Connor approves a sample (python -m studio refsample --model lightning).
MODELS = {"turbo": {"label": "SDXL-Turbo", "steps": 4}, "realvis": {"label": "RealVisXL Lightning", "steps": 5},
          "lightning": {"label": "SDXL-Lightning", "steps": 4}}


def model_name():
    """The picture model in use: "turbo" (default) or "realvis" (config "art_model")."""
    try:
        from studio import config
        m = str(config.general().get("art_model") or "turbo").lower()
    except Exception:
        m = "turbo"
    return m if m in MODELS else "turbo"


def licence():
    extra = [REF_LICENCE] if object_ref_on() else []
    extra += [CUTOUT_LICENCE] if cutout_on() else []
    extra += [GUIDE_LICENCE] if guide_on() else []
    return "; ".join([LICENCES[model_name()]] + extra)


def _job(images):
    """The sdxl_worker job for these pictures with the chosen model, size and steps."""
    m = model_name()
    w, h = gen_size()
    images = [dict(i, prompt=unbranded(i["prompt"])) if isinstance(i, dict) and isinstance(i.get("prompt"), str) else i
              for i in images]                   # fix 3: no brand names, no logos (the picture's cache key stays)
    if budget_on():                              # every picture's words fit what the model reads (2026-12-21)
        fitted = []
        for i in images:
            if isinstance(i, dict) and isinstance(i.get("prompt"), str):
                text, people = fit_prompt(i["prompt"], m)
                i = dict(i, prompt=text)
                if people:
                    i["allow_people"] = True     # the worker leaves people/faces/hands off its "don't draw" list
            fitted.append(i)
        images = fitted
    return {"images": images, "width": w, "height": h, "steps": MODELS[m]["steps"], "model": m}


# ---------- what the picture model actually reads (2026-12-21, thread "Improve planner and writer for better visuals") ----
# SDXL reads a prompt through CLIP, which keeps only the first 77 tokens (75 words-pieces plus start and end) and
# silently drops the rest. A space scene with its fixed look and world measured 113 tokens: everything after "no
# logos or brand" was never read, including "one single perfectly round sphere, not stretched" and "empty of
# people". So each prompt is rebuilt in order of importance: the picture's own words, then the protections (round,
# silhouette, crowd, empty, sharp), then the style, then the "no text / no logos / no people" words; when it is
# still too long the style's extra words go first, then those three. With RealVisXL those last words are left out altogether: its
# "don't draw" list (the negative prompt, which it obeys at guidance 1.5) already has text, logos and people.
# A comma piece that only repeats words said earlier ("a white cumulus cloud" twice: art + fixed look) is dropped.
# Config "prompt_budget": false turns this off.
PROMPT_BUDGET = 68       # estimated tokens; the estimate runs ~6% high on average, so the real count stays under 75
NEGATIVE_COVERS = ("realvis",)     # models whose negative prompt is obeyed (guidance > 0)
NO_TEXT = "no text"
MIN_PIECE = 5            # a fixed look or world is shortened from its end, never below this many words


def budget_on():
    try:
        from studio import config
        return config.general().get("prompt_budget", True) is not False
    except Exception:
        return True


def clip_tokens(text):
    """About how many CLIP tokens a text takes (common words 1, long words more, each mark 1)."""
    n = 0
    for m in re.finditer(r"[A-Za-z]+|\d|[^\sA-Za-z\d]", str(text or "")):
        w = m.group(0)
        n += (1 + -(-(len(w) - 7) // 4) if len(w) > 7 else 1) if w[0].isalpha() else 1
    return n


def _tails():
    return [t for t in (ROUND_TAIL, HARD_TAIL, CROWD_TAIL, EMPTY_TAIL, SHARP_TAIL, REF_TAIL,
                        "one single whole planet, centered, not stretched", *FIX_TAILS.values(), *FRAMINGS_TEXT,
                        *COMPOSE.values()) if t]


def _style_pieces():
    seen = []
    for st in STYLE.values():
        for piece in st.split(", "):
            if piece != NO_TEXT and piece not in seen:
                seen.append(piece)
    return seen


_STOP = {"a", "an", "the", "of", "and", "with", "in", "on", "at", "to", "its", "it", "from", "by", "for", "one", "seen"}


def _content(t):
    return {w for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in _STOP}


def fit_prompt(p, model=None):
    """(prompt rebuilt to fit what the model reads, True if the picture is about people). See PROMPT_BUDGET."""
    model = model or model_name()
    text = " ".join(str(p or "").split())
    found_tails = []
    for t in sorted(_tails(), key=len, reverse=True):
        if t in text:
            found_tails.append((text.index(t), t))
            text = text.replace(t, ", ")
    style_set, style, flags, pieces, said = set(_style_pieces()), [], {}, [], set()
    if NO_LOGOS in text:
        flags["logos"] = True
        text = text.replace(NO_LOGOS, ", ")
    flag_of = {NO_PEOPLE: "people", NO_TEXT: "text"}
    for seg in (x.strip(" ,") for x in re.split(r",(?=\s|$)", text)):
        if not seg:
            continue
        if seg in flag_of:
            flags[flag_of[seg]] = True
        elif seg in style_set:
            if seg not in style:
                style.append(seg)
        else:
            words = _content(seg)
            if pieces and len(words) >= 2 and words <= said:
                continue                               # only repeats what an earlier piece said
            pieces.append(seg)
            said |= words
    tails = [t for _, t in sorted(found_tails)]
    subject_text = ", ".join(pieces)
    people = CROWD_TAIL in tails or bool(PERSON.search(POV.sub(" ", subject_text)))
    covered = model in NEGATIVE_COVERS
    extras = []
    if flags.get("text") and not covered:
        extras.append(NO_TEXT)
    if flags.get("people") and not people and not covered:
        extras.append(NO_PEOPLE)
    if flags.get("logos") and not covered:
        extras.append(NO_LOGOS)

    def build():
        return ", ".join([x for x in [subject_text, *tails, *style, *extras] if x])

    drop = [NO_PEOPLE, NO_LOGOS, NO_TEXT]
    while clip_tokens(build()) > PROMPT_BUDGET:
        gone = next((d for d in drop if d in extras), None)
        if len(style) > 1:
            style.pop()                                # the first style piece ("photorealistic photograph") stays
        elif gone:
            extras.remove(gone)                        # SDXL-Turbo ignores the "don't draw" list: these go last
        else:
            longest = max(range(1, len(pieces)), key=lambda k: len(pieces[k].split()), default=None)
            if longest is None or len(pieces[longest].split()) <= MIN_PIECE:
                break                                  # the picture's own words are never cut below this
            cut = pieces[longest].split()[:-1]           # a fixed look or world keeps its start
            while len(cut) > 3 and cut[-1].lower() in _STOP:
                cut = cut[:-1]                         # never ends on "with" or "and"
            pieces[longest] = " ".join(cut)
            subject_text = ", ".join(pieces)
    return build(), people


def _label(what="AI pictures"):
    return f"{what} ({MODELS[model_name()]['label']})"


# ---------- "can we draw it?" ----------
# Picture models break machines, vehicles, hands and gadgets (the jet Short, 2026-12-04: half its scenes went blank
# because the planes came out broken). These subjects are asked for as a small, clean, distant silhouette, get a
# "broken object" check (OpenCLIP, see broken()) and one more take; at the idea stage topics.rate scores drawability.
HARD = re.compile(r"\b(jets?|planes?|aircraft|airliners?|airplanes?|helicopters?|drones?|cars?|trucks?|buses|bus|"
                  r"trains?|locomotives?|bicycles?|bikes?|motorcycles?|ships?|boats?|submarines?|rockets?|"
                  r"rovers?|shuttles?|engines?|turbines?|machines?|"
                  r"probes?|spacecraft|space ?ships?|space ?stations?|satellites?|landers?|orbiters?|capsules?|"
                  r"robots?|gadgets?|phones?|smartphones?|computers?|laptops?|keyboards?|clocks?|watches|"
                  r"cameras?|telescopes?|microscopes?|guns?|hands?|fingers?|faces?|people|person|crowds?|"
                  r"instruments?|guitars?|pianos?|tools?|wheels?|gears?)\b", re.I)
HARD_TAIL = "seen whole and far away as a small, clean, simple silhouette, uncluttered"

# Grok's ninth directive (2026-12-10): the Europa Clipper sample's peak drew the probe as a winged, bird-like blob.
# A spacecraft is checked for that look too (broken()), and its real photo stands in when every take is broken
# (video._real_photos).
CRAFT = re.compile(r"\b(probes?|spacecraft|space ?ships?|satellites?|landers?|orbiters?|capsules?|rovers?|"
                   r"shuttles?|rockets?|telescopes?)\b", re.I)

# The same sample drew "a 100-yard football field" as a soccer pitch. The studio's football field is always the
# American one (script.py's well-known references: "a US football field is 100 yards").
FOOTBALL = re.compile(r"\b(?<!american )(?<!soccer )(?<!us )football (field|pitch|stadium)\b", re.I)
FOOTBALL_LOOK = ("American football field with white yard lines every 10 yards, numbered yard markers, "
                 "end zones and tall yellow goalposts")


# Grok's eleventh directive (2026-12-10): the bed sample's fingernail macro shot came out as mush. SDXL blurs
# extreme close-ups (shallow focus), so a small thing is painted at arm's length with everything in focus.
CLOSE = re.compile(r"\b(?:an? )?(?:extreme |macro |tight )?(?:close-?up|closeup|macro(?: shot| photo)?)(?: shot| view)?"
                   r"(?: of)?\b", re.I)
SHARP_TAIL = "a clear medium shot at arm's length, everything in sharp focus, deep depth of field, crisp detail"


def no_macro(text):
    """(picture words with any close-up or macro asked for removed, True if one was)."""
    t = str(text or "")
    new = " ".join(CLOSE.sub(" ", t).split()).strip(" ,")
    return (new, True) if new != " ".join(t.split()).strip(" ,") else (t, False)


def american_football(text):
    """The picture words with any "football field" made an American football field (not a soccer pitch)."""
    return FOOTBALL.sub(FOOTBALL_LOOK, str(text or ""), count=1)


# Round things SDXL-Turbo squashes into eggs or draws twice in a tall frame (the Earth sample, 2026-12-10).
ROUND = re.compile(r"\b(earth|planet|moon|sun|globe|jupiter|saturn|mars|venus|mercury|neptune|uranus|pluto|"
                   r"asteroid|ball|sphere|marble|orange)s?\b", re.I)
ROUND_TAIL = "one single perfectly round sphere, whole and centered, not stretched, the only one in the sky"


# Famous things drawn the way everyone knows them (the Saturn sample, 2026-12-10, drew a plain gold ball with no
# rings, so nobody could tell it was Saturn). (name, a word that shows the feature is already asked for, the feature)
FAMOUS = (("saturn", "ring", "the planet Saturn with its wide, flat, bright rings around it, pale gold with soft bands"),
          ("jupiter", "band", "the planet Jupiter with orange and cream bands and its Great Red Spot"),
          ("mars", "red", "the rusty red planet Mars"),
          ("moon", "crater", "the grey cratered Moon"),
          ("earth", "ocean", "Earth with blue oceans, white clouds and green-brown continents"))


def famous(text):
    """The best-known look of a famous thing the picture asks for, when the words don't already give it, or ""."""
    low = str(text or "").lower()
    for name, has, look in FAMOUS:
        if re.search(r"\b" + name + r"\b", low) and has not in low:
            return look
    return ""


def hard_subject(text):
    """The hard-to-draw thing a picture asks for (e.g. "jet", or a round "earth"), or ""."""
    m = HARD.search(str(text or ""))
    if m:
        return m.group(1).lower()
    r = ROUND.search(str(text or ""))
    return r.group(1).lower() if r else ""


def is_round(thing):
    return bool(ROUND.fullmatch(str(thing or "")))


def drawability_on():
    try:
        from studio import config
        return config.general().get("drawability", True) is not False
    except Exception:
        return True


def subject(scene, line):
    rich = rich_subject(scene) if rich_on() else ""
    if rich:
        return rich
    s = " ".join(str(scene.get("art") or "").split())[:160] if isinstance(scene, dict) else ""
    return s or " ".join(str(line).split())[:160]


# ---------- richer picture descriptions (2026-12-21, Connor: "make them write more descriptive") ----------
# The planner used to give each picture one 5-12 word "art" sentence. With config "rich_pictures" on it also fills
# a short form, "picture": {"thing": the main thing and its visible parts, "doing": what is happening, "where": the
# place, "framing": wide | medium | close, "light": the light or time of day, "scale": one thing of known size
# beside it}. The code puts them together in the order the picture model weighs most (the thing first) and inside
# what it reads (fit_prompt). "art" stays the short summary every check uses. The fixed "wide angle" of the
# photo-real style becomes the scene's own framing, and a scene whose number card sits in the middle of the screen
# asks for its subject in the top third. OFF until Connor approves a sample; on for `--new-looks` test Shorts.
RICH_KEYS = ("thing", "doing", "where", "light")
FRAMING_WORDS = {"wide": "wide establishing shot, the whole scene in view",
                 "medium": "medium shot, the subject filling about half the frame",
                 "close": SHARP_TAIL}
FRAMINGS_TEXT = (FRAMING_WORDS["wide"], FRAMING_WORDS["medium"])
CARD_TYPES = {"compare", "scale", "equation", "steps", "wave", "measure"}    # a card in the middle of the screen
COMPOSE = {"card": "subject high in the top third, open sky or plain ground below"}
CATEGORY_FRAMING = {"wide surface": "wide", "scale reference": "wide", "starfield": "wide",
                    "close detail": "close", "lighting change": "medium", "orbital/diagram": "wide"}


def rich_on():
    try:
        from studio import config, director
        if director.on():                          # its plans always fill the picture form
            return True
        return config.general().get("rich_pictures", False) is True
    except Exception:
        return False


def _part(pic, k, most=80):
    return " ".join(str(pic.get(k) or "").split())[:most].strip(" ,.")


def rich_subject(scene):
    """The planner's picture form put together ("a towering white cumulus cloud, drifting slowly, over flat green
    farmland, bright midday sun, a red barn below for scale"), or "" when the scene has none."""
    pic = scene.get("picture") if isinstance(scene, dict) else None
    if not isinstance(pic, dict) or not _part(pic, "thing"):
        return ""
    parts = [_part(pic, k) for k in RICH_KEYS]
    sc = _part(pic, "scale", 60)
    if sc and sc.lower() not in ("none", "n/a", "-"):
        parts.append(sc if re.match(r"(?i)(with|beside|next to|near|below|above)\b", sc) else f"beside {sc}")
    return ", ".join(x for x in parts if x and x.lower() not in ("none", "n/a", "-"))[:300]


def rich_thing(scene):
    """The rich form's main thing (with its fixed look), so a cloud "under the midday sun" or a station "over the
    dark side of Earth" isn't drawn as "one single perfectly round sphere" (the round-planet words are for pictures
    OF a planet). "" without the form (rich_pictures off)."""
    if not rich_on():
        return ""
    pic = scene.get("picture") if isinstance(scene, dict) else None
    thing = _part(pic, "thing") if isinstance(pic, dict) else ""
    lk = " ".join(str(scene.get("look") or "").split()) if thing else ""
    return f"{thing}, {lk}" if lk else thing


def framing_of(scene, shot=None):
    """wide | medium | close for this picture: the shot's category, else the planner's picture form, else ""."""
    cat = str((shot or {}).get("category") or "").lower() if isinstance(shot, dict) else ""
    if cat in CATEGORY_FRAMING:
        return CATEGORY_FRAMING[cat]
    pic = scene.get("picture") if isinstance(scene, dict) else None
    f = str((pic or {}).get("framing") or "").lower().strip() if isinstance(pic, dict) else ""
    return f if f in FRAMING_WORDS else ""


def framed_style(style, scene, shot=None):
    """The style with its fixed "wide angle" swapped for this picture's own framing, plus the top-third ask when a
    number card covers the middle (rich_pictures only)."""
    if not rich_on():
        return style
    f = framing_of(scene, shot)
    out = style
    if f and "wide angle" in out:
        out = out.replace("wide angle", FRAMING_WORDS[f] if f != "close" else FRAMING_WORDS["medium"])
    if isinstance(scene, dict) and str(scene.get("type") or "") in CARD_TYPES and COMPOSE["card"] not in out:
        out = f"{out}, {COMPOSE['card']}"
    return out


# Grok's tenth directive (2026-12-10): "when showing vast scale or emptiness, make the emptiness feel extreme (tiny
# subject, massive empty space)". The asteroid sample's "mostly empty space" peak was a close-up of the car.
EMPTY_TAIL = ("tiny and alone in the middle of a vast, empty, black void, far away, most of the frame empty "
              "darkness")
EMPTY = re.compile(r"\b(empty|emptiness|nothing|void|alone|apart|vast|lonely|nobody|no one)\b", re.I)
EMPTY_DRAMA = ["a tiny lone object in a vast empty black void, almost all empty space",
               "a big close-up object filling the frame"]

NO_PEOPLE = "empty of people"          # SDXL-Turbo ignores negative prompts, so this is said in the prompt itself

# A picture that is ABOUT a crowd (the Rhode Island sample, 2026-12-10: "packed tight" came out as a few people
# dotted on empty grass, because crowds counted as hard to draw, got "small, distant, uncluttered" and the main
# subject's "empty of people" on top). A crowd is drawn packed from above, where nobody needs a face or hands.
CROWD = re.compile(r"\b(crowds?|people|humanity|everyone|population|packed|shoulder[- ]to[- ]shoulder|"
                   r"mobs?|audiences?|throngs?|masses)\b", re.I)
CROWD_TAIL = ("a dense crowd of tiny people packed shoulder to shoulder, filling the whole frame edge to edge with "
              "no empty ground, seen from high above")


def is_crowd(text):
    return bool(CROWD.search(str(text or "")))


def setting_of(scene):
    """The place to paint instead of a named real machine ("the curve of the Earth from orbit") when the scene
    names one ("real") and its photo may not be found: an AI version of a real machine is always wrong (the
    Starship sample, 2026-12-10). Planets and moons keep their own picture (ROUND_TAIL draws them well). "" else."""
    if not isinstance(scene, dict) or not scene.get("real") or not scene.get("setting"):
        return ""
    if ROUND.search(str(scene.get("real"))):
        return ""
    return " ".join(str(scene["setting"]).split())[:160]


def _with_look(art, scene):
    """The scene's picture words plus the Short's one fixed description of its main subject (scene "look"), so
    the same satellite or jet looks the same in every picture (Short 19's Terra changed shape every scene)."""
    lk = " ".join(str(scene.get("look") or "").split())[:220] if isinstance(scene, dict) else ""
    out = f"{art}, {lk}" if lk else art
    world = " ".join(str(scene.get("world") or "").split())[:100] if isinstance(scene, dict) else ""
    return f"{out}, {world}" if world else out          # one world for every picture (tenth directive)


# Master upgrade fix 3 (2026-12-17): video 101's AI laptop carried an Apple-like logo. Brand names leave the picture
# words (a real product's look is described, not its maker), and every AI picture is asked for unbranded surfaces.
# SDXL ignores negative prompts, so it is said in the prompt itself. Config "no_logos": false turns it off.
BRAND_SWAP = ((r"\biPhones?\b", "smartphone"), (r"\biPads?\b", "tablet"), (r"\bMacBooks?\b", "laptop"),
              (r"\bLEGO\b|\bLego\b", "toy brick"), (r"\bCoca-Cola\b|\bCoke\b|\bPepsi\b", "soda"),
              (r"\bPlayStation\b|\bXbox\b", "game console"))
BRANDS = re.compile(r"\b(?:Apple|Samsung|Google|Microsoft|Tesla|Nike|Adidas|McDonald|Intel|Nvidia|NVIDIA|AMD|Sony|"
                    r"Nintendo|Starbucks|Toyota|Ford|Huawei|Qualcomm|Meta|Facebook|Instagram|TikTok|YouTube)(?:'s|’s)?\s*")
NO_LOGOS = "plain unbranded surfaces, no logos or brand marks"


def no_logos_on():
    try:
        from studio import config
        return config.general().get("no_logos", True) is not False
    except Exception:
        return True


def unbranded(p):
    """The picture prompt without brand names, asking for unbranded surfaces."""
    if not no_logos_on():
        return p
    for rx, word in BRAND_SWAP:
        p = re.sub(rx, word, p)
    p = re.sub(r"\s{2,}", " ", BRANDS.sub("", p)).strip()
    if NO_LOGOS in p:
        return p
    return p.replace(", no text", f", no text, {NO_LOGOS}", 1) if ", no text" in p else f"{p}, {NO_LOGOS}"


def prompt(scene, line, look="diagram", light=None):
    """light: lighting words for this picture only (the first-frame test, studio/experiments.py), said before the
    look's own style; the style's own lighting words are dropped so the two never fight."""
    place = setting_of(scene)
    if place:                                       # the real machine's photo goes on top if found; never a fake one
        style = style_for(look)
        if light:
            style = style.replace("bright natural daylight, ", "").replace("soft lighting, ", "")
            return f"{place}, {light}, {style}, {NO_PEOPLE}"
        return f"{place}, {style}, {NO_PEOPLE}"
    tail = f", {NO_PEOPLE}" if isinstance(scene, dict) and scene.get("look") is not None else ""
    words = _with_look(subject(scene, line), scene)
    crowd = is_crowd(subject(scene, line))
    basis = rich_thing(scene) or words        # rich form: only the main thing, never "lit by the midday Sun"
    thing = hard_subject(basis) if drawability_on() and not crowd else ""
    if crowd:
        tail = f", {CROWD_TAIL}"
    if thing:
        tail = f", {ROUND_TAIL if is_round(thing) else HARD_TAIL}" + tail
    if isinstance(scene, dict) and scene.get("empty"):
        tail = f", {EMPTY_TAIL}" + tail.replace(f", {HARD_TAIL}", "")
    known = famous(words)
    if known:                                       # "perfectly round sphere" would wipe Saturn's rings off
        tail = f", {known}" + (tail.replace(ROUND_TAIL, "one single whole planet, centered, not stretched")
                               if "ring" in known else tail)
    style = framed_style(style_for(look), scene)
    words, close = no_macro(american_football(_with_look(subject(scene, line), scene)))
    if close:
        tail = f", {SHARP_TAIL}" + tail
    if light:
        style = style.replace("bright natural daylight, ", "").replace("soft lighting, ", "")
        return f"{words}, {light}, {style}{tail}"
    return f"{words}, {style}{tail}"


def gen_size():
    """(width, height) the AI pictures are painted at. Config "art_size": "hd" paints them at 768x1344 so less is
    invented when they are enlarged to 1080x1920 (the text and diagrams are always drawn at full size); the
    default stays 512x896 until a sample on the PC shows the RTX 2060 handles it well."""
    try:
        from studio import config
        if str(config.general().get("art_size") or "").lower() == "hd":
            return HD_W, HD_H
    except Exception:
        pass
    return GEN_W, GEN_H


def _key(p, seed):
    w, h = gen_size()
    m = model_name()
    return hashlib.sha1((f"{p}|{seed}|{w}x{h}" + ("" if m == "turbo" else f"|{m}")).encode()).hexdigest()[:12]


def raw_pictures(video_id, scenes, lines, look="diagram", first_light=None):
    """{scene index: raw picture path}, making the ones not made before in one SDXL-Turbo job. first_light: the
    first scene's lighting under the first-frame test (None: the look's own)."""
    folder = engines.outputs_dir("videos", str(video_id), "art")
    refs = object_refs(video_id, scenes, look)
    want, have = [], {}
    for i, sc in enumerate(scenes):
        p = prompt(sc, lines[i] if i < len(lines) else "", look, light=first_light if i == 0 else None)
        seed = int(video_id) * 100 + i
        w = _with_ref({"prompt": p, "seed": seed}, sc, refs)
        out = folder / f"art_{i + 1:02d}_{_rkey(w)}.png"
        if out.exists():
            have[i] = out
        else:
            want.append((i, dict(w, out=str(out))))
    if want:
        ahead = peak_ahead(video_id, scenes, lines, look, first_light, refs, folder)
        if any(w.get("ref") for w in ahead) != any(w.get("ref") for _, w in want):
            ahead = []                             # a reference picture loads an extra part: never mixed in for these
        with engines.heavy(_label()):
            ans = engines.run("sdxl", "sdxl_worker", _job([w for _, w in want] + ahead))
        errors = []
        for (i, w), r in zip(want, ans.get("images") or []):
            if r.get("ok") and Path(w["out"]).exists():
                have[i] = Path(w["out"])
            elif r.get("error"):
                errors.append(r["error"])
        if not have and errors:                    # say why, so the report shows the real reason
            raise engines.EngineError(f"{MODELS[model_name()]['label']} made no pictures: {errors[0][:240]}")
    return have


def peak_ahead(video_id, scenes, lines, look, first_light, refs, folder):
    """The peak scene's PEAK_TAKES extra takes fit() always asks for, painted in the first job (2026-12-21: they used
    to load the picture model a second time). Same words, seeds and file names, so fit() finds them ready."""
    if not fit_on():
        return []
    out = []
    for i, sc in enumerate(scenes):
        if not isinstance(sc, dict) or not sc.get("peak"):
            continue
        p = prompt(sc, lines[i] if i < len(lines) else "", look, light=first_light if i == 0 else None)
        for t in range(1, PEAK_TAKES + 1):
            w = _with_ref({"prompt": p, "seed": int(video_id) * 100 + i + 1000 * t}, sc, refs)
            f = folder / f"art_{i + 1:02d}_{_rkey(w)}.png"
            if not f.exists():
                out.append(dict(w, out=str(f)))
    return out


# ---------- one reference picture per returning object (IP-Adapter, config "object_ref") ----------
# Connor's pick 2026-12-11: the asteroid sample's car was a different model in five shots even with one exact
# description (PR 184) and a retake on mismatch, because words alone leave the model free to invent the details.
# So a thing that comes back (scene "things": the bed, the car, the probe) is drawn ONCE, alone on a plain
# background, and every later picture of it is drawn looking at that picture (IP-Adapter Plus for SDXL, Apache-2.0,
# free, fits the RTX 2060's 6 GB with the offload the worker already uses). The OpenCLIP "a different car" check
# (harden) stays as the backup. No Claude call. OFF until Connor approves a sample; on for --new-looks test Shorts.
REF_SCALE = 0.55        # how strongly a picture follows the reference (0 = words only, 1 = copies it, backdrop too)
REF_EMPTY = 0.4         # a "tiny thing in a vast void" picture follows it less, so the thing stays small
REF_TAKES = 2           # reference pictures tried per object; the one that matches its description best is kept
REF_TAIL = ("the whole object alone, centered, filling most of the frame, seen from a three-quarter view, plain "
            "light grey studio background, evenly lit, sharp focus")
REF_LICENCE = "objects kept the same with IP-Adapter Plus for SDXL (Apache-2.0)"
CUTOUT_LICENCE = "real-photo cut-outs with Segment Anything ViT-Base (Apache-2.0)"
GUIDE_LICENCE = "shapes from real photos with ControlNet Canny SDXL small (CreativeML Open RAIL++-M)"


def object_ref_on():
    """Config "object_ref" (OFF until Connor approves a sample)."""
    try:
        from studio import config
        return config.general().get("object_ref", False) is True
    except Exception:
        return False


def _ref_scale(empty=False):
    s = _cfg_num("object_ref_scale", REF_SCALE)
    return round(max(0.0, min(1.0, s * (REF_EMPTY / REF_SCALE if empty else 1.0))), 2)


# The lightning sample (video 91, 2026-12-16): its payoff storm came out as a ragged ink-blot cut-out on flat beige.
# A storm has no outline, so its "reference picture" (alone on plain grey, or cut out of a photo) was a blob on a
# backdrop, and the payoff picture copied the blob and the backdrop. Weather, sky, light, water and fire are never
# given a reference picture or a cut-out: they are drawn (or photographed) as the whole scene.
SHAPELESS = re.compile(r"\b(storms?|thunder ?storms?|thunder ?clouds?|clouds?|cloudy|lightning|thunder ?bolts?|flash(?:es)?|"
                       r"rain|hail|snow|fog|mist|haze|smoke|steam|fire|flames?|blaze|lava|wild ?fires?|tornado(?:es)?|"
                       r"hurricanes?|cyclones?|typhoons?|whirlwinds?|winds?|aurora(?:e|s)?|northern lights|sky|skies|"
                       r"sunset|sunrise|dawn|dusk|beams? of light|light beams?|sparks?|explosions?|blasts?|shock ?waves?|"
                       r"waves?|ocean|sea|waterfalls?|rivers?|floods?|nebula(?:e|s)?|galax(?:y|ies)|dust|sand ?storms?|"
                       r"weather|darkness|shadows?|rainbows?|plasma)\b", re.I)

# Water on its own is the same: Short 115's "clear, glassy water drop" came back in three scenes, its reference picture was a
# pointed glass teardrop standing on a table, and every drop, and even the umbrella it lands on, copied it
WATER_BITS = re.compile(r"\b(?:rain|water|dew)[- ]?drop(?:s|lets?)?\b|\bdroplets?\b|\bdrops? of (?:rain|water|dew)\b|"
                        r"\bsplash(?:es)?\b|\bpuddles?\b|\bbubbles?\b", re.I)


def shapeless(thing):
    """True for a "thing" with no outline of its own (a storm, a cloud, the sky): it can't be drawn alone on a plain
    background or cut out of a photo without turning into a blob."""
    return bool(SHAPELESS.search(str(thing or "")) or WATER_BITS.search(str(thing or "")))


def is_person(thing):
    """True for a "thing" that is a person ("a small adult in a plain red jacket")."""
    return bool(PERSON.search(POV.sub(" ", str(thing or ""))))


def returning(scenes):
    """The fixed looks (scene "things") painted in two or more scenes, in order of first use. A scene whose picture
    is a real place or photo (setting_of) doesn't count: the thing isn't painted there. Shapeless things (weather,
    sky, light) are left out: a reference picture of one is a blob on a backdrop.
    People are left out too (Short 117, 2026-12-20): the person's reference picture was a figure alone on plain grey,
    asked to be "empty of people", and the pictures that followed it pasted a cut-out person onto a grey wall
    (stills check: major) or lost the huge cloud the person stood under. A person keeps one look from the words."""
    seen = {}
    for sc in scenes:
        if not isinstance(sc, dict) or setting_of(sc):
            continue
        for th in dict.fromkeys(str(t) for t in sc.get("things") or [] if str(t).strip() and not shapeless(t)
                                and not is_person(t)):
            seen[th] = seen.get(th, 0) + 1
    return [th for th, n in seen.items() if n >= 2]


def ref_prompt(thing, look="diagram"):
    return f"{' '.join(str(thing).split())[:200]}, {REF_TAIL}, {style_for(look)}, {NO_PEOPLE}"


def object_refs(video_id, scenes, look="diagram"):
    """{fixed look: reference picture} for every returning thing, making the missing ones (REF_TAKES each, in one
    job, the best match to its own words kept as ref_<key>.png so a re-render reuses it). {} when switched off.
    Never raises: a thing with no reference is drawn from its words alone, as before."""
    if not object_ref_on():
        return {}
    out = {}
    try:
        things = returning(scenes)
        if not things:
            return {}
        folder = engines.outputs_dir("videos", str(video_id), "art")
        out.update(real_refs(video_id, scenes, things))
        want, takes = [], {}
        for n, th in enumerate(things):
            if th in out:
                continue                               # the real thing's own cut-out beats any painting of it
            p = ref_prompt(th, look)
            final = folder / f"ref_{_key(p, 0)}.png"
            if final.exists():
                out[th] = final
                continue
            for t in range(REF_TAKES):
                seed = int(video_id) * 100 + 90000 + 1000 * t + n           # seeds no other picture uses
                f = folder / f"reftake_{n + 1}_{_key(p, seed)}.png"
                takes.setdefault(th, []).append((f, final))
                if not f.exists():
                    want.append({"prompt": p, "out": str(f), "seed": seed})
        if want:
            with engines.heavy(_label("reference pictures of the returning objects")):
                engines.run("sdxl", "sdxl_worker", _job(want))
        for th, fs in takes.items():
            made = [f for f, _ in fs if f.exists()]
            if not made:
                continue
            best = made[0]
            ok = list(range(len(made)))
            try:                                       # a broken take (melted car) never becomes the reference:
                hard = hard_subject(th) if drawability_on() and broken_on() else ""
                if hard:                               # with every take broken the thing is drawn from its words
                    flags = broken(made, [hard] * len(made))   # alone, so one broken jet isn't copied into every
                    ok = [k for k in ok if not flags[k][0]]   # scene (Connor's pick 4, 2026-12-18)
            except Exception:
                pass
            if not ok:
                print(f"[studio] reference picture of {th[:40]} left out: every take came out broken")
                continue
            if len(made) > 1:
                try:
                    sims = clip_scores(made, [th])
                    best = made[max(ok, key=lambda k: float(sims[k][0]))]
                except Exception:
                    best = made[ok[0]]                 # not scored: the first unbroken take is used
            final = fs[0][1]
            final.write_bytes(best.read_bytes())
            out[th] = final
    except Exception as e:
        print(f"[studio] reference pictures skipped: {str(e)[:160]}")
    if out:
        print(f"[studio] reference pictures: {len(out)} returning object(s) drawn once and followed in every shot")
    return out


# Connor's pick 2026-12-11 (3): a returning thing that is a REAL machine (a scene names it: "real") is drawn from
# its real photo, not from a painting: Segment Anything cuts it out of the photo (workers/cutout_worker.py) onto the
# same plain grey background, and that cut-out is its reference picture. OFF until Connor approves a sample.
def cutout_on():
    """Config "photo_cutout" (OFF until Connor approves a sample)."""
    try:
        from studio import config
        return config.general().get("photo_cutout", False) is True
    except Exception:
        return False


SLAB_AT = 0.92          # a cut-out filling this much of its own box is a piece of photo (a ball fills 0.79)


def slab(path):
    """Is this cut-out just a rectangle of its photo on the grey? Short 131 (2026-12-22): a close-up of the asteroid Vesta
    has no outline to cut along, and every asteroid painted after it came out as a glitched slab with a grey border."""
    try:
        import numpy as np
        from PIL import Image
        with Image.open(path) as im:
            m = (np.abs(np.asarray(im.convert("RGB"), dtype=np.int16) - 128).max(axis=2) > 6)
        ys, xs = np.where(m)
        return bool(len(xs)) and float(m[ys.min():ys.max() + 1, xs.min():xs.max() + 1].mean()) >= SLAB_AT
    except Exception:
        return False


def cutout(src, out):
    """The main object of a real photo, cut out onto plain grey (gen size), or None. Never raises."""
    try:
        out = Path(out)
        if out.exists():
            return None if slab(out) else out
        w, h = gen_size()
        with engines.heavy(_label("a cut-out of the real photo")):
            ans = engines.run("sdxl", "cutout_worker", {"images": [{"src": str(src), "out": str(out), "w": w, "h": h}]})
        r = (ans.get("images") or [{}])[0]
        if r.get("ok") and out.exists():
            if not slab(out):
                return out
            r = {"error": "it is a rectangle of the photo, not an object"}
        print(f"[studio] cut-out of {Path(str(src)).name} not used: {str(r.get('error') or 'no picture')[:120]}")
    except Exception as e:
        print(f"[studio] cut-out skipped: {str(e)[:120]}")
    return None


def real_refs(video_id, scenes, things):
    """{fixed look: cut-out of its real photo} for the returning things a scene names as a real machine ("real")."""
    if not cutout_on() or not things:
        return {}
    from studio import footage
    folder = engines.outputs_dir("videos", str(video_id), "photos")
    out = {}
    for th in things:
        name = next((str(sc["real"]) for sc in scenes if isinstance(sc, dict) and sc.get("real")
                     and th in (sc.get("things") or []) and not ROUND.search(str(sc["real"]))), "")
        if not name or shapeless(name) or shapeless(th):
            continue                                   # planets keep ROUND_TAIL; a cut-out of a disc adds nothing;
            #                                            a storm cut out of its photo is a ragged blob (video 91)
        try:
            path, info = footage.photo(name, folder)
        except Exception:
            path, info = None, None
        if not path:
            continue
        got = cutout(path, engines.outputs_dir("videos", str(video_id), "art") /
                     f"ref_real_{_key(str(info.get('id') if isinstance(info, dict) else path), 0)}.png")
        if got:
            out[th] = got
    return out


# Connor's pick 2026-12-11 (2): a picture that follows a real photo's outlines (ControlNet Canny), so the real machine
# keeps its true shape in the Short's own style. Used where the same real photo would otherwise be shown twice (a
# broken painting replaced by another scene's photo, video.reuse_photos). OFF until Connor approves a sample.
GUIDE_SCALE = 0.6       # how closely the picture follows the photo's outlines (1 = traces them)
GUIDE_TAKES = 2


def guide_on():
    """Config "photo_guide" (OFF until Connor approves a sample)."""
    try:
        from studio import config
        return config.general().get("photo_guide", False) is True
    except Exception:
        return False


def guided(video_id, k, scene, line, photo, look="diagram"):
    """A new picture of scene k that follows the real photo's outlines, or None (switched off, nothing came out, or
    no take shows its line and is unbroken). The scene's reference picture is followed as well when it has one.
    Never raises."""
    if not guide_on():
        return None
    try:
        folder = engines.outputs_dir("videos", str(video_id), "art")
        sc = dict(scene) if isinstance(scene, dict) else {}
        sc.pop("real", None)                           # paint the thing itself, not a stand-in place
        p = prompt(sc, line, look)
        refs = object_refs(video_id, [sc, sc], look) if sc.get("things") else {}
        want = []
        for t in range(1, GUIDE_TAKES + 1):
            seed = int(video_id) * 100 + k + 40000 + 1000 * t           # seeds no other picture uses
            w = _with_ref({"prompt": p, "seed": seed, "guide": str(photo),
                           "guide_scale": _cfg_num("photo_guide_scale", GUIDE_SCALE)}, sc, refs)
            w["out"] = str(folder / f"guided_{k + 1:02d}_{_rkey(dict(w, prompt=p + '|' + Path(str(photo)).name))}.png")
            want.append(w)
        todo = [w for w in want if not Path(w["out"]).exists()]
        if todo:
            with engines.heavy(_label("pictures that follow the real photo's shape")):
                ans = engines.run("sdxl", "sdxl_worker", _job(todo))
            if isinstance(ans, dict) and ans.get("guide_error"):
                print(f"[studio] photo-shaped pictures not made: {ans['guide_error'][:120]}")
                return None
        made = [Path(w["out"]) for w in want if Path(w["out"]).exists()]
        if not made:
            return None
        try:
            sims = clip_scores(made, [line_text(scene, line)])
            score = [float(r[0]) for r in sims]
        except Exception:
            return made[0]                             # not scored: the first take
        thing = hard_subject(_with_look(subject(scene, line), scene)) if drawability_on() and broken_on() else ""
        flags = [(False, 0.0)] * len(made)
        if thing:
            try:
                flags = broken(made, [thing] * len(made))
            except Exception:
                pass
        ok = [n for n in range(len(made)) if not flags[n][0] and score[n] >= _cfg_num("picture_fit_min", FIT_MIN)]
        return made[max(ok, key=lambda n: score[n])] if ok else None
    except Exception as e:
        print(f"[studio] photo-shaped picture skipped: {str(e)[:120]}")
        return None


def _with_ref(w, scene, refs):
    """The worker image w with the reference picture of the first returning thing this scene paints (and how
    strongly to follow it). A real place or photo scene, or one painting none of them, is left as it is."""
    if not refs or not isinstance(scene, dict) or setting_of(scene):
        return w
    for th in scene.get("things") or []:
        if str(th) in refs:
            return dict(w, ref=str(refs[str(th)]), ref_scale=_ref_scale(bool(scene.get("empty"))))
    return w


def _rkey(w):
    """The file key of a worker image: its words, seed, and the reference it follows (if any)."""
    extra = f"|ref:{Path(w['ref']).name}@{w.get('ref_scale')}" if w.get("ref") else ""
    return _key(w["prompt"] + extra, w["seed"])


SAMPLE_THING = "a red 1970s two-door muscle car with black racing stripes and chrome bumpers"
SAMPLE_PLACES = ["driving on a road through the asteroid belt, deep outer space, black starry sky",
                 "parked beside a huge grey asteroid, deep outer space, black starry sky",
                 "seen from above, tiny among distant asteroids, deep outer space, black starry sky"]


def ref_sample(thing=SAMPLE_THING, places=None, look="hud", real=None):
    """Connor's check before switching "object_ref" (and "photo_cutout", "photo_guide") on: python -m studio
    refsample. The same thing in three places: top row drawn from words only (today), next row following one
    reference picture (left). real: a real machine's name ("Europa Clipper"): its reference is cut out of its real
    photo, and a third row follows the photo's outlines. No Claude call, no Short, nothing uploaded. Returns the
    sheet's path."""
    from PIL import Image, ImageDraw
    places = list(places or SAMPLE_PLACES)[:4]
    folder = engines.outputs_dir("refsample")
    words = [f"{thing}, {pl}, {style_for(look)}, {NO_PEOPLE}" for pl in places]
    photo = None
    if real:
        from studio import footage
        photo, why = footage.photo(real, folder)
        if not photo:
            raise engines.EngineError(f"no real photo of {real} found: {str(why)[:160]}")
        ref = cutout(photo, folder / f"ref_real_{_key(str(photo), 0)}.png")
        if not ref:
            raise engines.EngineError(f"the real photo of {real} couldn't be cut out")
        want = []
    else:
        p0 = ref_prompt(thing, look)
        ref = folder / f"ref_{_key(p0, 0)}.png"
        want = [] if ref.exists() else [{"prompt": p0, "out": str(ref), "seed": 7}]

    def row(tag, extra):
        ims = [dict({"prompt": w, "seed": 11 + k}, **extra) for k, w in enumerate(words)]
        return [dict(w, out=str(folder / f"{tag}_{_rkey(dict(w, prompt=w['prompt'] + str(extra)))}.png")) for w in ims]
    rows = [("words only (today)", row("words", {}))]
    with engines.heavy(_label("the reference-picture sample")):
        todo = want + [w for w in rows[0][1] if not Path(w["out"]).exists()]
        if todo:
            engines.run("sdxl", "sdxl_worker", _job(todo))
        if not Path(ref).exists():
            raise engines.EngineError("the reference picture didn't come out")
        rows.append(("following the reference picture (left)",
                     row("ref_follow", {"ref": str(ref), "ref_scale": _ref_scale()})))
        if photo:
            rows.append(("following the real photo's outlines too",
                         row("guided", {"ref": str(ref), "ref_scale": _ref_scale(), "guide": str(photo),
                                        "guide_scale": _cfg_num("photo_guide_scale", GUIDE_SCALE)})))
        todo = [w for _, r in rows[1:] for w in r if not Path(w["out"]).exists()]
        if todo:
            ans = engines.run("sdxl", "sdxl_worker", _job(todo))
            for key in ("ref_error", "guide_error"):
                if isinstance(ans, dict) and ans.get(key):
                    raise engines.EngineError(f"{'IP-Adapter' if key == 'ref_error' else 'ControlNet'} didn't load: "
                                              f"{ans[key][:200]}")
    tw, th = 288, 504
    sheet = Image.new("RGB", (tw * (len(places) + 1) + 10 * (len(places) + 2), (th + 44) * len(rows) + 10),
                      (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    d.text((10, 8), f"{MODELS[model_name()]['label']}: {str(real or thing)[:90]}", fill=(230, 230, 230))
    sheet.paste(Image.open(ref).convert("RGB").resize((tw, th)), (10, 26 + (th + 44)))
    for r, (label, ims) in enumerate(rows):
        y = 26 + r * (th + 44)
        d.text((10 + tw + 10, y - 16 if r else y + th + 2), label, fill=(230, 230, 230))
        for k, w in enumerate(ims):
            if Path(w["out"]).exists():
                sheet.paste(Image.open(w["out"]).convert("RGB").resize((tw, th)), (10 + (k + 1) * (tw + 10), y))
    out = folder / "refsample-sheet.jpg"
    sheet.save(out, quality=90)
    return out


PHOTO_W, PHOTO_H = 1080, 1920     # real photos are framed at full size (Video 35's was squeezed into 512x896)
DROPOUT_MAX = 0.0015              # share of pixels in thin pure-black lines a real photo may have
COVER_KEEP = 0.55                 # a photo fills the frame when cropping keeps at least this share of it


def photo_dropouts(im):
    """Share of the picture in thin pure-black lines inside bright surface: the missing-data dashes and seams of old
    survey scans (Video 35's opening Moon photo). A natural photo has dark areas, but not 1-3 px black lines with
    bright surface right above and below (or left and right)."""
    g = np.asarray(im.convert("L"), dtype=np.int16)
    if g.shape[0] < 16 or g.shape[1] < 16:
        return 0.0
    black = g <= 6
    hits = np.zeros_like(black)
    for d in (2, 3, 4):
        up, down = np.roll(g, d, 0), np.roll(g, -d, 0)
        left, right = np.roll(g, d, 1), np.roll(g, -d, 1)
        hits |= black & (((up > 50) & (down > 50)) | ((left > 50) & (right > 50)))
    hits[:4, :] = hits[-4:, :] = hits[:, :4] = hits[:, -4:] = False
    return max(float(hits.mean()), photo_blocks(g))


BLOCKS_MAX = 5                    # crisp pure-black squares/bars a real photo may have before it counts as glitched


def photo_blocks(g):
    """Share of the picture in crisp pure-black rectangles set into lit surface: the stepped dropout blocks and
    seam bars of a mosaicked survey photo (test 36's opening, which the thin-line test above missed). A natural
    shadow is ragged and fades into grey; these are solid black boxes with a lit border all round. Five or more
    count as a glitched photo (returned as a share over DROPOUT_MAX); fewer count only by their area."""
    import cv2
    g = np.asarray(g, dtype=np.uint8)
    h, w = g.shape
    k = min(1.0, 1600 / max(h, w))                 # big scans are checked at up to 1600 px, edges kept sharp
    if k < 1.0:
        g = cv2.resize(g, (max(1, round(w * k)), max(1, round(h * k))), interpolation=cv2.INTER_NEAREST)
        h, w = g.shape
    black = (g <= 8).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(black, connectivity=4)
    side = max(6, round(min(h, w) * 0.009))       # smallest block that counts (~10 px on a 1080-wide picture)
    found, area = 0, 0
    for i in range(1, n):
        x, y, bw, bh, a = (int(v) for v in stats[i])
        if min(bw, bh) < side or a > 0.02 * h * w or x == 0 or y == 0 or x + bw >= w or y + bh >= h:
            continue
        if a < 0.8 * bw * bh:                      # ragged: a shadow, not a box (a stepped dash still fills >80%)
            continue
        r = 3
        ring = np.concatenate([g[max(0, y - r):y, x:x + bw].ravel(), g[y + bh:y + bh + r, x:x + bw].ravel(),
                               g[y:y + bh, max(0, x - r):x].ravel(), g[y:y + bh, x + bw:x + bw + r].ravel()])
        if ring.size and float(np.percentile(ring, 20)) > 20 and float(ring.mean()) > 40:
            found += 1
            area += a
    share = area / float(h * w)
    return max(share, 2 * DROPOUT_MAX) if found >= BLOCKS_MAX else share


def _space_edges(im, share=0.6):
    """True when the photo's left and right edges are mostly black space (a whole planet or Sun seen from far off,
    which a crop would cut in half), not a surface close-up (the Sun/pyramid sample's flaring Sun)."""
    g = np.asarray(im.convert("L").resize((96, 96)), dtype=np.float32)
    edges = np.concatenate([g[:, :10].ravel(), g[:, -10:].ravel()])
    return float((edges < 25).mean()) >= share


CROP_KEEP = 0.62         # a crop that keeps less of a wide photo than this looks for its thing first
CROP_GAIN = 0.01         # ...and moves off the middle only for a clearly better match


def crop_side(im, thing, W=PHOTO_W, H=PHOTO_H):
    """Where across a wide photo the upright crop goes, 0 (left) to 1 (right): where OpenCLIP sees the thing best. The
    middle (0.5) without a thing or a clear winner. A free photo of a radio dish stood right of the centre and the middle
    crop cut it in half (2026-12-22). Never raises."""
    w = im.height * W / H
    if not thing or not fit_on() or w >= CROP_KEEP * im.width:
        return 0.5
    import tempfile
    try:
        spots = (0.5, 0.0, 0.25, 0.75, 1.0)
        with tempfile.TemporaryDirectory() as d:
            paths = []
            for n, s in enumerate(spots):
                x = round(s * (im.width - w))
                p = Path(d) / f"crop_{n}.jpg"
                im.crop((x, 0, round(x + w), im.height)).resize((432, 768)).save(p, quality=92)
                paths.append(p)
            got = [float(r[0]) for r in clip_scores(paths, [f"a photo of a whole {thing}, in the middle of the picture"])]
        best = max(range(len(spots)), key=lambda n: got[n])
        return spots[best] if got[best] >= got[0] + CROP_GAIN else 0.5
    except Exception:
        return 0.5


def framed_photo(src, out, W=PHOTO_W, H=PHOTO_H, info=None, whole=False, scan=True, thing="", side=None):
    """A real photo for a portrait scene at full 1080x1920 (no shrinking and re-enlarging), cropped to fill the
    frame; a whole planet, moon or Sun (whole=True) that a crop would cut in half is shown whole on black space.
    Raises ValueError for a photo with missing-data lines. info (a dict) gets what was done. Returns out.
    scan=False: the photo was checked for those lines as it came, and has been brightened since (studio/craft.py):
    black gaps between a probe's lit struts then read as missing lines, and three good Voyager views were refused.
    thing: what the photo is of ("radio dish"), so the crop of a wide one keeps it in the frame. side: where the crop goes, 0 (left) to 1."""
    from PIL import Image
    im = Image.open(src).convert("RGB")
    drop = photo_dropouts(im) if scan else 0.0
    if drop > DROPOUT_MAX:
        raise ValueError(f"the photo has missing-data lines ({drop:.2%} of it)")
    k = max(W / im.width, H / im.height)
    keep = min(1.0, (W / k) / im.width) * min(1.0, (H / k) / im.height)
    bg = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    if side is None:
        side = crop_side(im, thing, W, H) if thing else 0.5
    left = int(side * (bg.width - W))
    bg = bg.crop((left, (bg.height - H) // 2, left + W, (bg.height - H) // 2 + H))
    fill = 1.0
    # Grok's eighth directive (2026-12-10): the Sun/pyramid sample showed wide photos at the top over a big blurred
    # copy of themselves. Now a photo fills the screen; only a whole planet, moon or Sun (whole=True), which a crop
    # would cut in half, is shown whole on black space, as it would look out there.
    if whole and keep < COVER_KEEP and _space_edges(im):     # a disk on black space, not a surface close-up
        bg = Image.new("RGB", (W, H), (0, 0, 0))
        f = W / im.width
        fg = im.resize((W, max(1, round(im.height * f))), Image.LANCZOS)
        if fg.height > H:
            fg = fg.crop((0, (fg.height - H) // 2, W, (fg.height - H) // 2 + H))
        bg.paste(fg, (0, max(0, int(H * 0.30 - fg.height / 2))))
        fill = round(min(1.0, fg.height / H), 3)
    else:
        keep = round(keep, 3)
    bg.save(out)
    if info is not None:
        info.update({"size": [im.width, im.height], "fill": fill, "kept": round(keep, 3), "dropouts": round(drop, 5)})
    return out


def shots_on():
    """Config "shots" (OFF until Connor approves a sample): scenes the storyboard gives 2-3 shots get a new picture
    for each, so what's on screen changes about every 2 seconds instead of one picture per sentence; the planner
    may also use the wave and ruler diagrams, and each cut gets the storyboard's own sound and transition."""
    try:
        from studio import config
        if config.general().get("shots", False) is True:
            return True
    except Exception:
        pass
    from studio import motionpack
    return motionpack.on()


# More pictures per Short (Connor, 2026-12-12, after the gold set: top science Shorts change picture every 2-3 s;
# test Short 87 held one planet picture for 18 s). With the lively camera, a long scene gets extra shots of its own
# subject, painted locally from the scene's own picture description with a different framing (no Claude call).
EXTRA_EVERY = 2.5        # about one picture per this many seconds
MAX_SHOTS = 5            # pictures per scene at most (its own + 4)
FRAMINGS = (("close-up detail of", "push-in"), ("wide view of", "pan-left"), ("low angle view of", "tilt-up"),
            ("side view of", "pan-right"))


def fill_shots(scenes, spans, skip=(), every=EXTRA_EVERY, most=MAX_SHOTS):
    """The scenes with enough storyboard shots for a new picture about every `every` seconds: the planner's shots
    first, then the scene's own picture description in other framings. skip: scenes showing a real photo (an AI
    painting of a real machine next to its photo would clash, so those keep the photo and its camera re-framing)."""
    out = []
    for i, sc in enumerate(scenes):
        if not isinstance(sc, dict) or i in set(skip) or i >= len(spans):
            out.append(sc)
            continue
        want = min(most, max(1, int(round(float(spans[i]) / every))))
        shots = [dict(s) for s in (sc.get("shots") or []) if isinstance(s, dict)]
        base = " ".join(str(sc.get("art") or (shots[0].get("art") if shots else "") or "").split())
        if not base or len(shots) >= want or want < 2:
            out.append(sc)
            continue
        if not shots:
            shots = [{"art": base, "camera": sc.get("camera")}]
        n = 0
        while len(shots) < want:
            pre, cam = FRAMINGS[n % len(FRAMINGS)]
            n += 1
            shots.append({"art": f"{pre} {base}", "camera": cam, "shows": base, "auto": True})
        out.append(dict(sc, shots=shots))
    return out


def photo_shots(scenes, raws, spans, photos, folder, every=EXTRA_EVERY, most=MAX_SHOTS):
    """Picture quality fix 5 (Connor, 2026-12-12): with more pictures per Short (PR 201) the long scenes showing a
    real photo were skipped (no AI painting next to a real photo), so video 87 got only 2 of ~9 extra shots. Such a
    scene now gets closer crops of its own photo, other parts of it, about one per `every` seconds.
    Returns (scenes, {(scene, shot): crop path}). Never raises."""
    out, crops = [], {}
    folder = Path(folder)
    for i, sc in enumerate(scenes):
        if not isinstance(sc, dict) or i not in photos or i not in raws or i >= len(spans) \
                or photos[i].get("panels"):                 # two of a thing (panels.py): a closer crop would show one
            out.append(sc)
            continue
        want = min(most, max(1, int(round(float(spans[i]) / every))))
        shots = [dict(s) for s in (sc.get("shots") or [])[:1] if isinstance(s, dict)] or [{"camera": sc.get("camera")}]
        if want < 2:
            out.append(sc)
            continue
        for j in range(1, want):
            got = reframe(raws[i], folder / f"photo_shot_{i + 1:02d}_{j + 1}{Path(str(raws[i])).suffix or '.png'}", j)
            if Path(str(got)) == Path(str(raws[i])):
                break
            crops[(i, len(shots))] = Path(got)
            shots.append({"camera": FRAMINGS[(j - 1) % len(FRAMINGS)][1], "shows": "closer on the photo",
                          "crop": True})
        out.append(dict(sc, shots=shots))
    return out, crops


# Weekly failure review (2026-12-20): warped AI machines were the main final-review complaint (jets in Shorts 105 and
# 109 changed shape from shot to shot, chips in 101 and 110, a hand in 110). The scene's own picture is looked at by
# the stills check before the render, but its extra storyboard shots were painted afterwards and never checked. A
# scene whose subject is hard to draw (HARD: machines, hands, people) now gets closer crops of its own checked
# picture for those shots, the way a real photo does: the same jet throughout, nothing unchecked, 0 calls.

def hard_scene(scene):
    """True when a scene's picture is of something AI draws badly (a jet, a chip's machine, a hand)."""
    if not isinstance(scene, dict):
        return False
    words = " ".join(str(scene.get(k) or "") for k in ("art", "real", "look", "shows"))
    words += " " + " ".join(str(sh.get("art") or "") for sh in scene.get("shots") or [] if isinstance(sh, dict))
    return bool(HARD.search(words))


def hard_shots_on():
    """Config "hard_shots": "crops" (default) | "paint" (the old way: fresh AI paintings for every shot)."""
    try:
        from studio import config
        return str(config.general().get("hard_shots", "crops")).lower() != "paint"
    except Exception:
        return True


def hard_shot_crops(scenes, raws, photos, folder):
    """(scenes, {(scene, shot): crop path}): every painted extra shot of a hard-to-draw scene becomes a closer crop
    of that scene's own (already checked) picture. So does every one of a scene whose picture the stills check turned
    down ("swapped"): they are painted from the same words after the check, and Short 94 (2026-12-21) got lightning
    crawling along a table back that way. Scenes with a real photo are left to photo_shots. Never raises."""
    hard_on = hard_shots_on()
    out, crops = [], {}
    folder = Path(folder)
    for i, sc in enumerate(scenes):
        shots = sc.get("shots") if isinstance(sc, dict) else None
        if (not isinstance(shots, list) or len(shots) < 2 or i in (photos or {}) or i not in (raws or {})
                or not (sc.get("swapped") or hard_on and hard_scene(sc)) or all(isinstance(sh, dict) and sh.get("crop") for sh in shots[1:])):
            out.append(sc)
            continue
        try:
            new = [dict(shots[0]) if isinstance(shots[0], dict) else {"camera": sc.get("camera")}]
            for j in range(1, min(len(shots), MAX_SHOTS)):
                got = reframe(raws[i], folder / f"hard_shot_{i + 1:02d}_{j + 1}{Path(str(raws[i])).suffix or '.png'}", j)
                if Path(str(got)) == Path(str(raws[i])):
                    break
                crops[(i, len(new))] = Path(got)
                new.append({"camera": FRAMINGS[(j - 1) % len(FRAMINGS)][1], "shows": "closer on the checked picture",
                            "crop": True})
            out.append(dict(sc, shots=new))
        except Exception:
            out.append(sc)
    return out, crops


def shot_pictures(video_id, scenes, look="diagram"):
    """{(scene, shot): raw picture} for every scene's 2nd and 3rd storyboard shot, made in one SDXL-Turbo job. The
    first shot is the scene's own picture (raw_pictures). Never raises: a shot that didn't come out is skipped."""
    folder = engines.outputs_dir("videos", str(video_id), "art")
    refs = object_refs(video_id, scenes, look)
    want, have = [], {}
    for i, sc in enumerate(scenes):
        for j, sh in enumerate((sc.get("shots") or [])[1:MAX_SHOTS] if isinstance(sc, dict) else [], 1):
            if sh.get("crop"):
                continue                          # a crop of the scene's real photo (photo_shots), not painted
            what = setting_of(sc) or _with_look(' '.join(str(sh.get('art') or '').split())[:160], sc)
            what, close = no_macro(american_football(what))
            what = f"{what}, {SHARP_TAIL}" if close else what
            crowd = is_crowd(sh.get("art"))
            p = (f"{what}, {framed_style(style_for(look), sc, sh)}"
                 + (f", {CROWD_TAIL}" if crowd else
                    (f", {HARD_TAIL}" if drawability_on() and hard_subject(what) else "")
                    + (f", {NO_PEOPLE}" if sc.get("look") is not None else "")))
            seed = int(video_id) * 100 + i + 5000 * j
            w = _with_ref({"prompt": p, "seed": seed}, sc, refs)
            out = folder / f"shot_{i + 1:02d}_{j + 1}_{_rkey(w)}.png"
            if out.exists():
                have[(i, j)] = out
            else:
                want.append(((i, j), dict(w, out=str(out))))
    if want:
        try:
            with engines.heavy(_label("more AI pictures for the shots")):
                engines.run("sdxl", "sdxl_worker", _job([w for _, w in want]))
        except Exception:
            pass
        for key, w in want:
            if Path(w["out"]).exists():
                have[key] = Path(w["out"])
    return have


def fit_shots(scenes, lines, shots):
    """Drops the shots OpenCLIP says don't show their line (under FIT_MIN: the scene's own picture is used longer
    instead). Returns (kept shots, {"scores", "dropped"}). Kept as they are when OpenCLIP can't run."""
    if not shots or not fit_on():
        return shots, {}
    keys = sorted(shots)
    texts = []
    for i, j in keys:
        sh = scenes[i]['shots'][j]
        ts = [f"{' '.join(you_as_person(lines[i] if i < len(lines) else '').split())[:200]}. "
              f"{sh.get('shows') or sh.get('art')}"[:300]]
        if shows_person({"art": sh.get("art") or scenes[i].get("art")}) and sh.get("art"):
            ts.append(str(sh["art"])[:300])          # Short 117: a person shot that shows its own planned picture fits
        texts.append(ts)
    try:
        got = fit_scores([shots[k] for k in keys], texts)
    except Exception:
        return shots, {}
    lo = _cfg_num("picture_fit_min", FIT_MIN)
    score = {k: got[n] for n, k in enumerate(keys)}
    bad = set()
    if drawability_on() and broken_on():          # an egg-shaped or doubled planet, a melted jet: dropped too
        things = [hard_subject(_with_look(scenes[i]['shots'][j].get('art') or "", scenes[i])) for i, j in keys]
        try:
            bad = {k for k, (b, _m) in zip(keys, broken([shots[k] for k in keys], things)) if b}
        except Exception:
            bad = set()
    kept = {k: v for k, v in shots.items() if score[k] >= lo and k not in bad}
    return kept, {"scores": {f"{i + 1}.{j + 1}": round(v, 3) for (i, j), v in score.items()},
                  "dropped": [f"{i + 1}.{j + 1}" for (i, j) in keys if score[(i, j)] < lo or (i, j) in bad]}


# ---------- does each picture fit its line? (OpenCLIP, see workers/clip_worker.py) ----------

FIT_MIN = 0.22          # a picture scoring under this (OpenCLIP cosine with its line) gets more takes
FIT_FLOOR = 0.17        # still under this after the takes: a plain background instead of an off-topic picture
TAKES = 2               # extra pictures tried for a weak scene
CLIP_SCORE = None       # tests swap this: (image paths, texts) -> [[similarity]]


def fit_on():
    try:
        from studio import config
        return config.general().get("picture_fit", True) is not False
    except Exception:
        return True


def _cfg_num(key, default):
    try:
        from studio import config
        return float(config.general().get(key, default))
    except (TypeError, ValueError, Exception):
        return default


def clip_scores(images, texts):
    """[[similarity of image i with text j]] from OpenCLIP (in the sdxl environment)."""
    if CLIP_SCORE:
        return CLIP_SCORE([str(p) for p in images], list(texts))
    ans = engines.run("sdxl", "clip_worker", {"images": [str(p) for p in images], "texts": list(texts)})
    if ans.get("error"):
        raise engines.EngineError(ans["error"])
    return ans["sims"]


IMAGE_SIMS = None          # tests: images -> [[likeness]]


def image_sims(images):
    """[[OpenCLIP likeness of picture i with picture j]] (1.0 = the same picture), for look-alike scenes."""
    if IMAGE_SIMS:
        return IMAGE_SIMS([str(p) for p in images])
    if CLIP_SCORE:                 # tests stand in for OpenCLIP's words check only: no picture likeness to give
        raise engines.EngineError("no picture likeness here")
    ans = engines.run("sdxl", "clip_worker", {"images": [str(p) for p in images], "texts": ["a picture"],
                                              "image_sims": True})
    if ans.get("error") or not ans.get("isims"):
        raise engines.EngineError(ans.get("error") or "no picture likeness came back")
    return ans["isims"]


def line_text(scene, line):
    """What a scene's picture should show: its line and its planned subject. The opening picture is checked
    against the hook's dramatic moment ("a lightning bolt striking a table lamp"), so a calm still of the everyday
    object (the lightning sample, 2026-12-10) gets more takes."""
    op = " ".join(str(scene.get("opening") or "").split())[:120] if isinstance(scene, dict) else ""
    if op:
        return f"{op}. {' '.join(str(line).split())[:160]}"[:300]
    return f"{' '.join(str(line).split())[:200]}. {subject(scene, line)}"[:300]


# Short 117 (cloud weight, 2026-12-20): "Could one cloud outweigh thousands of you?" and "Did you guess that?" were
# checked as written. OpenCLIP can't tell that "you" is the person in the picture, and a question about the viewer
# matches no picture, so the red-jacket person shots scored 0.07 and 0.09 and were thrown out. The line is checked
# with "you" read as "a person", and a picture with a person in it also counts as fitting when it shows its own
# planned picture (the planner wrote that picture for the line).
YOU = re.compile(r"\b(you(?:rself)?|your(?:s)?)\b", re.I)


def you_as_person(line):
    """A line with "you"/"your" read as "a person"/"a person's", for the words check."""
    return YOU.sub(lambda m: "a person's" if m.group(1).lower().startswith("your") and
                   m.group(1).lower() != "yourself" else "a person", str(line or ""))


def fit_texts(scene, line):
    """The words a scene's picture may fit: its line (with "you" as "a person"), and for a picture with a person in
    it, its own planned picture too."""
    out = [line_text(scene, you_as_person(line))]
    if shows_person(scene):
        own = " ".join(str(scene.get("opening") or "").split()) or subject(scene, "")
        if own and own not in out:
            out.append(own[:300])
    return out


def fit_scores(images, text_sets):
    """[best OpenCLIP score of image n with any of text_sets[n]] in one call."""
    flat, cols = [], []
    for ts in text_sets:
        cols.append(list(range(len(flat), len(flat) + len(ts))))
        flat += list(ts)
    sims = clip_scores(images, flat)
    out = []
    for n, row in enumerate(sims):
        got = [float(row[c]) for c in cols[n] if c < len(row)]
        out.append(max(got) if got else float(row[n]) if n < len(row) else 0.0)
    return out


def must_show(scenes, i, order=None):
    """True for the peak scene and the last (ending) scene: Grok's twelfth directive (2026-12-11). The Moon backpack
    sample's peak line ("a grown-up riding piggyback on you!") got a blurred empty background, and so did its end
    card, which takes the peak's picture."""
    last = max(order) if order else len(scenes) - 1
    return i == last or bool(isinstance(scenes[i], dict) and scenes[i].get("peak"))


def stand_in(scenes, raws, i):
    """Another scene's picture for scene i, or None: one that shows the same locked thing (scene "things"), else one
    of the Short's locked main thing, else none (a random other picture could show the wrong thing). Nearest first."""
    j = stand_in_index(scenes, raws, i)
    return raws[j] if j is not None else None


def stand_in_index(scenes, raws, i, same_only=False):
    """Which scene's picture stand_in picks for scene i, or None (same_only: only a picture of its own thing)."""
    mine = set((scenes[i] or {}).get("things") or []) if i < len(scenes) and isinstance(scenes[i], dict) else set()
    near = sorted((j for j in raws if j != i and not Path(str(raws[j])).name.startswith("plain_")),
                  key=lambda j: (abs(j - i), -j))

    def things(j):
        return set((scenes[j] or {}).get("things") or []) if j < len(scenes) and isinstance(scenes[j], dict) else set()
    for j in near:
        if mine and mine & things(j):
            return j
    for j in ([] if same_only else near):
        if things(j):
            return j
    return None


def nearest(raws, i):
    """The nearest other scene's real picture (never a plain background) for scene i, or None. Later scenes win a
    tie, as in stand_in."""
    near = sorted((j for j in raws if j != i and raws[j] and not Path(str(raws[j])).name.startswith("plain_")),
                  key=lambda j: (abs(j - i), -j))
    return near[0] if near else None


def reframe(src, out, k=0):
    """A closer crop of a picture (another part of it, scaled back to the same size), so a scene that borrows a
    neighbour's picture doesn't show the exact same frame twice. Returns out, or src when it can't be read
    or is as close as it can go without blurring (crops.py)."""
    try:
        from studio import crops
        box = _closer_box(src, k)
        return crops.save(src, out, box) if box else src
    except Exception:
        return src


def _closer_box(src, k):
    from studio import crops
    return crops.plan(src, REFRAME_ZOOM, ((0, 0.5), (1, 0.5), (0.5, 0.5)), k)


REFRAME_ZOOM = 1.3       # a borrowed picture is shown 1.3x closer, on another part of it


def closer(raw, e, folder, k):
    """(picture, {"hd"?, "depth"}) for a second, closer shot of a scene's picture: the same part cut from the
    picture, its sharpened copy and its depth map, so the camera move works the same way. None when it can't."""
    try:
        if not (e or {}).get("depth"):
            return None
        from studio import crops
        folder = Path(folder)
        box = _closer_box(raw, k + 1)              # one part for all three, chosen on the picture itself
        if not box:
            return None
        got = crops.save(raw, folder / f"closer_{k + 1:02d}{Path(str(raw)).suffix or '.png'}", box)
        out = {"depth": str(crops.save(e["depth"], folder / f"closer_{k + 1:02d}_depth.png", box))}
        if e.get("hd"):
            out["hd"] = str(crops.save(e["hd"], folder / f"closer_{k + 1:02d}_hd.png", box))
        return got, out
    except Exception:
        return None


LEND_CLOSE = 0.02        # pictures that fit a scene this nearly as well as the best one (the nearest of them is lent)


def lendable(scenes, pool, k):
    """The pictures of pool ({scene: path}, never k's own) that fit scene k's own words (OpenCLIP, the floor every scene
    picture has), so a scene borrows one that shows it. The re-made Short 85 (2026-12-21) borrowed the nearest one: the
    birthday cake of its "age 14" answer, over "It's 93 million miles". The opening's picture is lent only when it is
    clearly the best one, or the last one. When nothing fits: a picture already seen, and never the answer's, as long as
    there is another."""
    if len(pool) < 2:
        return pool
    words = " ".join(str(scenes[k].get("art") or "").split())[:160] \
        if k < len(scenes) and isinstance(scenes[k], dict) else ""
    if words and fit_on():
        try:
            ks = sorted(pool)
            row = clip_scores([pool[j] for j in ks], [words])
            score = {j: float(row[n][0]) - (LEND_CLOSE if j == 0 else 0) for n, j in enumerate(ks)}
            best = max(score.values())
            if best >= _cfg_num("picture_fit_floor", FIT_FLOOR):
                if score.get(0) == best:
                    return {0: pool[0]}
                return {j: pool[j] for j in ks if j and score[j] >= best - LEND_CLOSE}
        except Exception:
            pass
    rest = {j: p for j, p in pool.items() if j} or pool

    def answer(j):
        return bool(j < len(scenes) and isinstance(scenes[j], dict) and scenes[j].get("peak"))
    return ({j: p for j, p in rest.items() if j < k and not answer(j)}
            or {j: p for j, p in rest.items() if not answer(j)} or rest)


def not_its_own(sc):
    """Marks a scene whose picture isn't the one painted from its words any more (swapped, borrowed or redone): its extra
    shots are then crops of the picture it has (hard_shot_crops), never new paintings of the old words."""
    if isinstance(sc, dict):
        if isinstance(sc.get("shots"), list):
            sc["shots"] = sc["shots"][:1]
        sc["swapped"] = True


def no_blank(scenes, raws, i, folder, keep=None, any_thing=False):
    """Grok's thirteenth directive (2026-12-11): no scene ever gets the plain blurred background. The lightning
    sample showed grey blanks on every scene whose picture missed the fit floor. In order: a picture of the same
    locked thing, else this scene's own weaker take (keep, when it isn't broken), else the nearest other scene's
    picture, shown closer. any_thing (the peak and the ending, twelfth directive): a picture of the Short's locked
    main thing also beats its own weak take. Returns (picture, how); a plain background only when no picture came
    out at all."""
    from studio import crops
    pool = {n: p for n, p in raws.items() if n != i and not Path(str(p)).name.startswith("plain_")}
    if keep is None:                              # (a scene with a weak take of its own only takes the same thing)
        pool = lendable(scenes, crops.least_cropped(pool), i)
    j = stand_in_index(scenes, pool, i, same_only=keep is not None and not any_thing)
    if j is None and keep is not None:
        return keep, "kept_weak"
    if j is None:
        j = nearest(pool, i)
    if j is None:
        return plain(Path(folder) / f"plain_{i + 1:02d}.png"), "plain"
    return reframe(raws[j], Path(folder) / f"standin_{i + 1:02d}.png", i), "stand_in"


def blank_scenes(raws):
    """1-based scene numbers whose picture is the plain background (the loud final check)."""
    return sorted(k + 1 for k in raws if Path(str(raws[k])).name.startswith("plain_"))


def plain(out, W=GEN_W, H=GEN_H):
    """A plain dark-blue gradient (the background for a scene no picture fitted)."""
    from PIL import Image
    y = np.linspace(0, 1, H)[:, None, None]
    top, bottom = np.array([18, 32, 58]), np.array([6, 10, 22])
    img = (top * (1 - y) + bottom * y).astype("uint8").repeat(W, axis=1)
    Image.fromarray(img, "RGB").save(out)
    return Path(out)


BROKEN_MARGIN = 0.0     # "a deformed X" beating "a clean X" by more than this (OpenCLIP) counts as a broken picture


def broken_on():
    try:
        from studio import config
        return config.general().get("picture_broken", True) is not False
    except Exception:
        return True


def broken(images, things):
    """[(is broken, margin)] for each picture of a hard-to-draw thing: OpenCLIP compares it with "a clean, realistic
    picture of a jet" and "a deformed, broken jet with melted, twisted, missing parts". Pictures of other things
    (thing "") are never called broken. Free: runs on this computer."""
    keys = [k for k, t in enumerate(things) if t]
    out = [(False, 0.0)] * len(images)
    if not keys:
        return out
    texts = []
    for k in keys:
        if is_round(things[k]):                    # squashed into an egg, or two of them (the Earth sample)
            texts += [f"one single perfectly round {things[k]}",
                      f"an oval, egg-shaped, stretched {things[k]}, or two {things[k]}s"]
        elif CRAFT.search(things[k]):               # a winged, bird-like probe (the Europa Clipper sample)
            texts += [f"a clean, realistic, well-made picture of a {things[k]}, a real machine",
                      f"a deformed, broken, distorted {things[k]} with melted, twisted, doubled, floating or "
                      "missing parts, or shaped like a bird or animal with wings or feathers"]
        else:
            texts += [f"a clean, realistic, well-made picture of a {things[k]}",
                      f"a deformed, broken, distorted {things[k]} with melted, twisted, doubled, floating or "
                      "missing parts"]
    pairs = len(keys)
    if doubles_on():                                # the same thing twice in one picture (two Moons, 2026-12-10)
        for k in keys:
            texts += [f"exactly one {things[k]} in the picture",
                      f"two {_plural(things[k])} in the same picture, the same {things[k]} shown twice"]
    sims = clip_scores([images[k] for k in keys], texts)
    lim = _cfg_num("broken_margin", BROKEN_MARGIN)
    for n, k in enumerate(keys):
        m = float(sims[n][2 * n + 1]) - float(sims[n][2 * n])
        if len(texts) > 2 * pairs and len(sims[n]) > 2 * (pairs + n) + 1:
            m = max(m, float(sims[n][2 * (pairs + n) + 1]) - float(sims[n][2 * (pairs + n)]))
        out[k] = (m > lim, round(m, 4))
    return out


def _plural(thing):
    t = str(thing or "").strip()
    return t if t.endswith("s") else t + "s"


def doubles_on():
    """Grok's ninth directive (2026-12-10): the Europa Clipper sample showed the Moon twice in one picture. Every
    checked picture is also asked "one, or the same thing twice?". Config "picture_doubles": false = old way."""
    try:
        from studio import config
        return config.general().get("picture_doubles", True) is not False
    except Exception:
        return True


def main_thing(text):
    """The picture's main thing in a few words ("a table lamp on a bedside table" -> "table lamp on a bedside"),
    for the glitch check of pictures that aren't on the hard-to-draw list."""
    words = re.sub(r"[^A-Za-z '-]", " ", str(text or "")).split()
    while words and words[0].lower() in ("a", "an", "the", "one", "close-up", "closeup", "view", "of"):
        words = words[1:]
    return " ".join(words[:5])


def glitch_all_on():
    """Grok's sixth directive (2026-12-10): every picture gets the glitch check, not only jets, cars and planets
    (the lightning sample's stacked lampshades and floating bulb). Config "picture_glitch_all": false = old way."""
    try:
        from studio import config
        return config.general().get("picture_glitch_all", True) is not False
    except Exception:
        return True


def _things(scenes, lines, order):
    if not (drawability_on() and broken_on()):
        return ["" for _ in order]
    out = []
    for i in order:
        words = _with_look(subject(scenes[i], lines[i] if i < len(lines) else ""), scenes[i])
        if is_crowd(words):
            out.append("")                          # a packed crowd is meant to be busy: no glitch check
            continue
        t = hard_subject(words)
        if not t and glitch_all_on():
            t = main_thing(subject(scenes[i], lines[i] if i < len(lines) else ""))
        out.append(t)
    return out


DRAMA = ["an epic, dramatic, awe-inspiring scene at enormous scale",
         "a quiet, small, ordinary, dull scene"]
DRAMA_WEIGHT = 2.0      # OpenCLIP's drama margin counts this much against the line fit when picking the peak take
PEAK_TAKES = 2          # extra pictures always tried for the peak scene; the clearest unbroken one wins


def fit(video_id, scenes, lines, raws, look="diagram", first_light=None):
    """Checks every picture against its line; weak ones get TAKES more tries and the best fit is kept; one that
    still doesn't fit becomes a plain background. A picture of a hard-to-draw thing (a jet, a car) that OpenCLIP
    finds broken is retaken the same way, and a take only wins when it isn't broken. Returns (raws, report
    {"scores", "retaken", "plain", "broken"?})."""
    order = sorted(raws)
    texts = [fit_texts(scenes[i], lines[i] if i < len(lines) else "") for i in order]
    first = fit_scores([raws[i] for i in order], texts)
    score = {i: first[k] for k, i in enumerate(order)}
    lo, floor = _cfg_num("picture_fit_min", FIT_MIN), _cfg_num("picture_fit_floor", FIT_FLOOR)
    thing = dict(zip(order, _things(scenes, lines, order)))
    bad = {}
    if any(thing.values()):
        try:
            for i, (b, m) in zip(order, broken([raws[i] for i in order], [thing[i] for i in order])):
                if b:
                    bad[i] = m
        except Exception:
            bad = {}
    weak = [i for i in order if score[i] < lo or i in bad]
    # the peak's picture always gets PEAK_TAKES more tries (Grok's sixth directive: the strongest, cleanest picture
    # for the peak); a take only wins when it shows the line better and isn't broken
    peak = [i for i in order if isinstance(scenes[i], dict) and scenes[i].get("peak") and i not in weak]
    weak += peak
    rep = {"scores": {i + 1: round(score[i], 3) for i in order}, "retaken": [], "plain": []}
    if bad:
        rep["broken"] = {i + 1: m for i, m in bad.items()}
    if weak:
        folder = engines.outputs_dir("videos", str(video_id), "art")
        refs = object_refs(video_id, scenes, look)
        want = []
        for i in weak:
            p = prompt(scenes[i], lines[i] if i < len(lines) else "", look, light=first_light if i == 0 else None)
            for t in range(1, max(TAKES, PEAK_TAKES if i in peak else 0) + 1 + (1 if i in bad else 0)):
                seed = int(video_id) * 100 + i + 1000 * t
                w = _with_ref({"prompt": p, "seed": seed}, scenes[i], refs)
                out = folder / f"art_{i + 1:02d}_{_rkey(w)}.png"
                want.append((i, out, dict(w, out=str(out))))
        todo = [w for _, out, w in want if not out.exists()]
        if todo:
            with engines.heavy(_label("more AI pictures")):
                engines.run("sdxl", "sdxl_worker", _job(todo))
        takes = [(i, out) for i, out, _ in want if out.exists()]
        if takes:
            f2 = fit_scores([o for _, o in takes], [texts[order.index(i)] for i, _ in takes])
            s2 = [[0.0] * k + [v] for k, v in enumerate(f2)]          # s2[k][k]: take k's best fit
            b2 = [(False, 0.0)] * len(takes)
            if any(thing[i] for i, _ in takes):
                try:
                    b2 = broken([o for _, o in takes], [thing[i] for i, _ in takes])
                except Exception:
                    pass
            # the peak's picture: the most DRAMATIC unbroken take that still shows its line wins, not just the
            # closest fit (Grok's eighth directive: the Sun/pyramid payoff was a quiet pile of rubble)
            drama = {}
            if peak:
                try:
                    pk = [(n, o) for n, (i, o) in enumerate(takes) if i in peak and not b2[n][0]] + \
                         [(None, raws[i]) for i in peak]
                    ds = clip_scores([o for _, o in pk],
                                     EMPTY_DRAMA if any(scenes[i].get("empty") for i in peak) else DRAMA)
                    drama = {str(o): float(d[0]) - float(d[1]) for (_, o), d in zip(pk, ds)}
                except Exception:
                    drama = {}
            for k, (i, out) in enumerate(takes):
                if b2[k][0]:
                    continue                        # a broken take never replaces anything
                if i in peak and drama and float(s2[k][k]) >= lo:
                    now = score[i] + DRAMA_WEIGHT * drama.get(str(raws[i]), 0.0)
                    new = float(s2[k][k]) + DRAMA_WEIGHT * drama.get(str(out), 0.0)
                    if new > now or i in bad:
                        score[i], raws[i] = float(s2[k][k]), out
                        bad.pop(i, None)
                        if i + 1 not in rep["retaken"]:
                            rep["retaken"].append(i + 1)
                    continue
                if float(s2[k][k]) > score[i] or (i in bad and float(s2[k][k]) >= lo):
                    score[i], raws[i] = float(s2[k][k]), out
                    bad.pop(i, None)
                    if i + 1 not in rep["retaken"]:
                        rep["retaken"].append(i + 1)
        for i in weak:
            if i in peak and i not in bad and score[i] >= lo:
                continue                            # a peak take that wasn't needed: never a plain background
            if score[i] < floor and i > 0:          # the hook keeps a picture: its first frame must look finished
                # no scene ever goes blank (thirteenth directive; the peak and the ending since the twelfth)
                pic, how = no_blank(scenes, raws, i, folder, keep=None if i in bad else raws[i],
                                    any_thing=must_show(scenes, i, order))
                if how == "kept_weak":
                    rep.setdefault("kept_weak", []).append(i + 1)
                    continue
                raws[i] = pic
                if how == "plain":
                    rep["plain"].append(i + 1)
                else:
                    bad.pop(i, None)
                    rep.setdefault("stand_in", []).append(i + 1)
        if bad:
            rep["still_broken"] = sorted(i + 1 for i in bad if i + 1 not in rep["plain"])
        rep["scores"] = {i + 1: round(score[i], 3) for i in order}
    return raws, rep


# ---------- Grok's tenth directive (2026-12-10): object consistency, one world, sharp pictures ----------
# The asteroid sample's car was a different model in five shots, its asteroids sat on Earth desert, and the
# pictures looked soft and painted. After the fit check, every picture is checked (OpenCLIP, free):
# - a thing that comes back (scene "things": its fixed looks) must match its look about as well as its best picture;
# - a Short set in space (scene "world") must not show ground, a road or a desert;
# - a picture must look sharp, not soft and painterly.
# A picture that fails gets HARDEN_TAKES new tries; the take with the fewest failures (still showing its line) wins.
SAME_GAP = 0.03         # a picture of a returning thing scoring this much under its best picture is another model
SOFT_MARGIN = 0.0       # "soft, painterly" beating "sharp, detailed" at all (0.02 until Grok's eleventh directive)
HARDEN_TAKES = 2
SHARP_TEXTS = ["a sharp, crisp, highly detailed photograph", "a soft, blurry, painterly, smudged low-detail painting"]
GROUND_TEXT = "rocky desert ground, a road or a landscape on Earth under a sky"
# Grok's fourteenth round (2026-12-12): the sun-yell sample's peak showed a girl with a blurred face behind a cake
# whose red icing ran down like blood. Every picture is also asked "natural, or creepy/gory?", and a picture of a
# person "sharp face, or blurred face?"; a failing one is retaken with a tail that asks for the fix.
CREEPY_TEXTS = ["a pleasant, natural, wholesome photograph",
                "a creepy, unsettling, gory picture with blood-like red drips, melted or distorted faces"]
FACE_TEXTS = ["a person with a sharp, clearly in-focus face", "a person whose face is blurred, out of focus or smeared"]
CREEPY_MARGIN = 0.01    # "creepy" beating "natural" by more than this fails
FACE_MARGIN = 0.0       # "blurred face" beating "sharp face" at all fails
PERSON = re.compile(r"\b(person|people|man|men|woman|women|girl|boy|child|children|kid|kids|toddler|baby|teen(?:ager)?|"
                    r"astronaut|grown-up|adult|friend|parent|mom|dad)s?\b", re.I)
POV = re.compile(r"\b(?:from )?(?:a |the |one )?(?:person|viewer)(?:'s|\u2019s)? (?:point of view|eye level|eye view|"
                 r"view|eyes)\b", re.I)
FIX_TAILS = {"creepy": "cheerful, clean and natural, nothing dripping, no blood-red colours",
             "blurred face": "the face sharp and in focus, no background blur over the person"}
# Short 136 (2026-12-23): the picture model bent the nose of a whole person on a porch, whose face was only 82 px tall.
# A small painted face is retaken with the person turned away, or as a close shot when the face is the point.
SMALL_FACE = 0.13       # a painted face smaller than this share of the picture's height comes out bent
SMALL_FACE_FAIL = "a small painted face"
TURNED_AWAY = "person seen from behind, back to the camera, face not visible"
FACE_CLOSE = "close portrait from the chest up, one large clear face"
NEEDS_FACE = re.compile(r"\b(faces?|smil\w*|grin\w*|laugh\w*|cry\w*|frown\w*|eyes?|mouths?|yell\w*|shout\w*|scream\w*|"
                        r"asleep|sleep\w*|yawn\w*|sneez\w*|blink\w*)\b", re.I)
SPACE_WORLD = re.compile(r"\b(space|orbit|void|starry|stars|cosmos|galaxy|asteroid belt)\b", re.I)


def harden_on():
    try:
        from studio import config
        return config.general().get("picture_harden", True) is not False
    except Exception:
        return True


def _harden_fails(scenes, idx, sims, cols, best):
    """[what fails] for scene idx's picture, from its row of OpenCLIP scores."""
    sc = scenes[idx] if isinstance(scenes[idx], dict) else {}
    out = []
    for th in sc.get("things") or []:
        c = cols.get(("thing", th))
        if c is not None and best.get(th) is not None and float(sims[c]) < best[th] - _cfg_num("same_gap", SAME_GAP):
            out.append("a different " + th.split(",")[0][:40])
    c = None if sc.get("away") else cols.get(("world", str(sc.get("world") or "")))
    if c is not None and float(sims[c + 1]) > float(sims[c]):
        out.append("on the ground, not in space")
    c = cols.get(("sharp",))
    if c is not None and float(sims[c + 1]) - float(sims[c]) > _cfg_num("soft_margin", SOFT_MARGIN):
        out.append("soft and painterly")
    c = cols.get(("creepy",))
    if c is not None and len(sims) > c + 1 and float(sims[c + 1]) - float(sims[c]) > _cfg_num("creepy_margin",
                                                                                              CREEPY_MARGIN):
        out.append("creepy")
    c = cols.get(("face",))
    if c is not None and len(sims) > c + 1 and shows_person(sc) and \
            float(sims[c + 1]) - float(sims[c]) > _cfg_num("face_margin", FACE_MARGIN):
        out.append("blurred face")
    return out


def shows_person(sc):
    """Does this scene's picture idea have a person in it?"""
    return isinstance(sc, dict) and bool(PERSON.search(POV.sub(" ", str(sc.get("art") or ""))))


def _face_share(path):
    """The size of the biggest face in a painted picture, as a share of its height; 0 when no face is found."""
    try:
        from PIL import Image
        from studio import motion
        with Image.open(path) as im:
            box = motion.face_box(im.convert("RGB"))
        return float(box[2]) if box else 0.0
    except Exception:
        return 0.0


def _small_face(sc, path):
    """Did the picture model paint a person whose face is too small to come out right? (A crowd's faces are fine.)"""
    return shows_person(sc) and not is_crowd(str(sc.get("art") or "")) and \
        0 < _face_share(path) < _cfg_num("small_face", SMALL_FACE)


def face_framing(sc):
    """The words that go first in the retake of a picture with a small face."""
    return FACE_CLOSE if NEEDS_FACE.search(str(sc.get("art") or "")) else TURNED_AWAY


def fix_tail(fails):
    """Words added to a retake's prompt for the problems that need them ("creepy", "blurred face")."""
    return ", ".join(FIX_TAILS[f] for f in fails if f in FIX_TAILS)


def _harden_texts(scenes, order):
    texts, cols = [], {}
    for i in order:
        sc = scenes[i] if isinstance(scenes[i], dict) else {}
        for th in sc.get("things") or []:
            if ("thing", th) not in cols:
                cols[("thing", th)] = len(texts)
                texts.append(str(th)[:200])
        w = str(sc.get("world") or "")
        if w and SPACE_WORLD.search(w) and not sc.get("away") and ("world", w) not in cols:
            cols[("world", w)] = len(texts)
            texts += [w[:200], GROUND_TEXT]
    cols[("sharp",)] = len(texts)
    texts += SHARP_TEXTS
    cols[("creepy",)] = len(texts)
    texts += CREEPY_TEXTS
    if any(shows_person(scenes[i]) for i in order):
        cols[("face",)] = len(texts)
        texts += FACE_TEXTS
    return texts, cols


def harden(video_id, scenes, lines, raws, look="diagram"):
    """(raws, report {"failed": {scene: [..]}, "retaken": [...], "still": {...}}) after the checks above. Real
    photos and plain backgrounds are left alone. Never raises: on any error the pictures come back unchanged."""
    rep = {"failed": {}, "retaken": [], "still": {}}
    try:
        order = [i for i in sorted(raws) if not Path(str(raws[i])).name.startswith("plain_")]
        if not order:
            return raws, rep
        texts, cols = _harden_texts(scenes, order)
        sims = clip_scores([raws[i] for i in order], texts)
        row = {i: sims[n] for n, i in enumerate(order)}
        best = {}
        for (kind, *rest), c in cols.items():
            if kind == "thing":
                got = [float(row[i][c]) for i in order if rest[0] in (scenes[i].get("things") or [])]
                if len(got) >= 2:
                    best[rest[0]] = max(got)
        fails = {i: _harden_fails(scenes, i, row[i], cols, best) for i in order}
        small = {i for i in order if _small_face(scenes[i], raws[i])}
        for i in small:                            # its face can't be sharp either: one fault, not two
            fails[i] = [f for f in fails[i] if f != "blurred face"] + [SMALL_FACE_FAIL]
        bad = [i for i in order if fails[i]]
        rep["failed"] = {i + 1: fails[i] for i in bad}
        if not bad:
            return raws, rep
        folder = engines.outputs_dir("videos", str(video_id), "art")
        refs = object_refs(video_id, scenes, look)
        want = []
        for i in bad:
            p = prompt(scenes[i], lines[i] if i < len(lines) else "", look)
            tail = fix_tail(fails[i])
            p = f"{p}, {tail}" if tail else p
            if i in small:                         # nor "far away and small" because the person holds a phone
                p = f"{face_framing(scenes[i])}, {p}".replace(f", {HARD_TAIL}", "")
            for t in range(1, HARDEN_TAKES + 1):
                seed = int(video_id) * 100 + i + 30000 + 1000 * t          # seeds no other picture uses
                w = _with_ref({"prompt": p, "seed": seed}, scenes[i], refs)
                out = folder / f"art_{i + 1:02d}_{_rkey(w)}.png"
                want.append((i, out, dict(w, out=str(out))))
        todo = [w for _, out, w in want if not out.exists()]
        if todo:
            with engines.heavy(_label("new AI pictures that match the rest")):
                engines.run("sdxl", "sdxl_worker", _job(todo))
        takes = [(i, out) for i, out, _ in want if out.exists()]
        if takes:
            s2 = clip_scores([o for _, o in takes], texts)
            f2s = fit_scores([o for _, o in takes], [fit_texts(scenes[i], lines[i] if i < len(lines) else "")
                                                     for i, _ in takes])
            fit2 = [[0.0] * n + [v] for n, v in enumerate(f2s)]
            lo = _cfg_num("picture_fit_min", FIT_MIN)
            for n, (i, out) in enumerate(takes):
                f2 = _harden_fails(scenes, i, s2[n], cols, best)
                if i in small:
                    if _small_face(scenes[i], out):
                        f2.append(SMALL_FACE_FAIL)
                    elif not _face_share(out):      # turned away: no face to be sharp
                        f2 = [f for f in f2 if f != "blurred face"]
                if float(fit2[n][n]) >= lo and len(f2) < len(fails[i]):
                    raws[i], fails[i] = out, f2
                    if i + 1 not in rep["retaken"]:
                        rep["retaken"].append(i + 1)
        rep["still"] = {i + 1: fails[i] for i in bad if fails[i]}
    except Exception as e:
        rep["error"] = str(e)[:160]
    return raws, rep


REPAINTS = 3            # new pictures tried for a scene whose picture the stills check threw out


def repaint(video_id, scenes, lines, which, look="diagram", first_light=None, no_ref=(), as_is=()):
    """({scene: new picture}, why not) for scenes whose picture was thrown out: a simpler picture, one thing seen
    from far away, which SDXL-Turbo breaks less often (Short 58: 9 of 9 planes came out whole, after 4 broken ones).
    OpenCLIP keeps the take that shows its line best; a scene with no take good enough is left out. No Claude call.
    as_is: scenes whose art is the picture check's own description of what to paint instead, used word for word.
    Never raises."""
    try:
        folder = engines.outputs_dir("videos", str(video_id), "art")
        refs = object_refs(video_id, scenes, look)
        want = []
        for i in which:
            line = lines[i] if i < len(lines) else ""
            light = first_light if i == 0 else None
            far = dict(scenes[i] if isinstance(scenes[i], dict) else {})
            what = re.sub(r"^(an?|the|one) ", "", subject(far, line), flags=re.I)
            if i not in as_is:
                far["art"] = f"distant view of one small {what}, vast empty background"
            for t in range(1, REPAINTS + 1):
                p = prompt(far, line, look, light=light)
                seed = int(video_id) * 100 + i + 20000 + 1000 * t          # seeds no other picture uses
                # a scene thrown out for a broken thing doesn't copy the reference it may have been drawn from
                w = _with_ref({"prompt": p, "seed": seed}, far, {} if i in set(no_ref or ()) else refs)
                out = folder / f"art_{i + 1:02d}_{_rkey(w)}.png"
                want.append((i, out, dict(w, out=str(out))))
        todo = [w for _, out, w in want if not out.exists()]
        if todo:
            with engines.heavy(_label("new AI pictures for the ones thrown out")):
                engines.run("sdxl", "sdxl_worker", _job(todo))             # the chosen model, like every other picture
        takes = [(i, out) for i, out, _ in want if out.exists()]
        if not takes:
            return {}, "no repaint came out"
        try:
            sims = clip_scores([o for _, o in takes],
                               [line_text(scenes[i], lines[i] if i < len(lines) else "") for i, _ in takes])
            score = [float(sims[n][n]) for n in range(len(takes))]
        except Exception:                              # not scored: the last take is used
            score = [1.0 + n for n in range(len(takes))]
        bad = [False] * len(takes)
        try:                                           # a broken take is never the repaint (pick 4, 2026-12-18)
            things = [hard_subject(subject(scenes[i], lines[i] if i < len(lines) else "")) or
                      main_thing(subject(scenes[i], lines[i] if i < len(lines) else "")) for i, _ in takes]
            if broken_on() and any(things):
                bad = [b for b, _m in broken([o for _, o in takes], things)]
        except Exception:
            pass
        best = {}
        for (i, out), sc, b in zip(takes, score, bad):
            if not b and sc >= _cfg_num("picture_fit_min", FIT_MIN) and sc > best.get(i, (0, None))[0]:
                best[i] = (sc, out)
        return {i: out for i, (_, out) in best.items()}, ""
    except Exception as e:
        return {}, f"no repaints: {str(e)[:120]}"


ENHANCE_LICENCE = ("sharpened with Real-ESRGAN x4plus (BSD-3-Clause); depth from Depth Anything V2 Small "
                   "(Apache-2.0)")


def is_native(path, W=1080):
    """True for a picture already at the Short's full width (a framed real photo)."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.width >= W
    except Exception:
        return False


def _hd(raw):
    return Path(raw).with_name(Path(raw).stem + "_hd.png")


def _depth(raw):
    return Path(raw).with_name(Path(raw).stem + "_depth.png")


def fresh(made, raw):
    """True when `made` (a picture's _hd or _depth copy) exists AND was made from the picture as it is now.
    Shorts 114 and 115 (2026-12-20): a redraw overwrites the raw picture under the same name (standin_NN,
    unrepeat_NN...), but the sharpened copy of the OLD picture stayed, so enhance() skipped it and prepare() blended
    the new picture with the old one at half strength: ghosted hands, a drop inside a drop. A copy older than its
    picture is out of date."""
    try:
        made, raw = Path(made), Path(raw)
        return made.exists() and made.stat().st_mtime >= raw.stat().st_mtime
    except OSError:
        return False


def _drop_stale(raw):
    """Deletes a picture's out-of-date _hd/_depth copies, so nothing can pick them up later."""
    for made in (_hd(raw), _depth(raw)):
        try:
            if made.exists() and not fresh(made, raw):
                made.unlink()
        except OSError:
            pass


def enhance(raws, sharpen=True, depth=True):
    """{index: {"hd": path?, "depth": path?}} for the raw pictures: each made 4x sharper (Real-ESRGAN) and its depth
    map (Depth Anything V2 Small), in one job on the graphics card. Kept next to the raw picture, so a re-render
    reuses them. Never raises: a picture without them just keeps the plain one (and the flat push-in)."""
    out = {i: {} for i in raws}
    want, native = [], set()
    for i, rp in raws.items():
        _drop_stale(rp)                       # a redrawn picture never keeps the old picture's copies
        hd, dp = _hd(rp), _depth(rp)
        if is_native(rp):
            native.add(i)                     # already 1080 wide (a framed real photo): nothing to enlarge
            if depth and not dp.exists():
                want.append(i)
            continue
        if sharpen and not hd.exists():
            want.append(i)
        elif depth and not dp.exists():
            want.append(i)
    note = ""
    if want:
        try:
            md = engines.models_dir() or engines.TOOLS / "models"
            with engines.heavy("Sharper pictures and depth"):
                ans = engines.run("sdxl", "enhance_worker", {
                    "models": str(md),
                    "images": [{"src": str(raws[i]), **({"hd": str(_hd(raws[i]))} if sharpen and i not in native
                                                        else {}),
                                **({"depth": str(_depth(raws[i]))} if depth else {})} for i in want]})
            errs = [r["error"] for r in ans.get("images") or [] if r.get("error")]
            note = errs[0] if errs else ""
        except Exception as e:
            note = str(e)[:200]
    for i, rp in raws.items():
        if i in native:
            out[i]["hd"] = Path(rp)               # full size as it is
        elif sharpen and _hd(rp).exists():
            out[i]["hd"] = _hd(rp)
        if depth and _depth(rp).exists():
            out[i]["depth"] = _depth(rp)
    if note:
        out["_note"] = note
    return out


# ---------- one colour grade for the whole Short (Grok's eighth directive, 2026-12-10) ----------
# The Sun/pyramid sample cut between a real photo, orange Sun close-ups and beige painted pyramids, each with its
# own colours. Every picture of a Short (scene pictures, extra shots, real photos) is nudged GRADE_STRENGTH of the
# way to the Short's middle colour balance and contrast, so the shots look like one film. Free, local, numpy only.
# OFF until Connor approves a sample (config "shared_grade"); on for --new-looks test Shorts.
GRADE_STRENGTH = 0.6
# Short 136 (2026-12-23): one sunset porch among black space scenes was pulled towards them, so its whites went dull
# lavender and it looked like a filter. A picture is only matched to pictures about as bright as itself, and the
# match never flattens its contrast much.
GRADE_NEAR = 55          # how far apart two pictures' middle brightness (0-255) can be and still share a grade
GRADE_FLAT = 0.85        # the least contrast the shared grade asks for, as a share of the picture's own
_grade_stats = []


def grade_on():
    try:
        from studio import config
        return shots_on() or config.general().get("shared_grade", False) is True
    except Exception:
        return False


def _stats(path):
    from PIL import Image
    with Image.open(path) as im:
        a = np.asarray(im.convert("RGB").resize((128, 224)), dtype=np.float32)
    return a.reshape(-1, 3).mean(0), a.reshape(-1, 3).std(0) + 1e-3


def set_grade(paths):
    """Remembers the colour balance of all the Short's pictures for grade() (None turns grading off). Returns the
    middle (means, stds) or None."""
    global _grade_stats
    _grade_stats = []
    stats = []
    for p in paths or []:
        try:
            stats.append(_stats(p))
        except Exception:
            continue
    if len(stats) < 2 or not grade_on():
        return None
    _grade_stats = stats
    return _middle(stats)


def _middle(stats):
    return np.median([m for m, _ in stats], 0), np.median([s for _, s in stats], 0)


def _grade_target_for(mean):
    """The shared (means, stds) of the pictures about as bright as one with this mean colour, or None when it is alone
    (the picture itself is among them, so one match means no other)."""
    near = [st for st in _grade_stats if abs(float(st[0].mean()) - float(mean.mean())) <= GRADE_NEAR]
    return _middle(near) if len(near) >= 2 else None


def grade(img, target=None, strength=GRADE_STRENGTH):
    """The PIL picture moved `strength` of the way to the shared colour balance and contrast of the Short's pictures
    that are about as bright (unchanged when there are none)."""
    from PIL import Image
    if target is None and not _grade_stats:
        return img
    a = np.asarray(img.convert("RGB"), dtype=np.float32)
    m, s = a.reshape(-1, 3).mean(0), a.reshape(-1, 3).std(0) + 1e-3
    target = target if target is not None else _grade_target_for(m)
    if target is None:
        return img
    moved = (a - m) * np.maximum(target[1] / s, GRADE_FLAT) + target[0]
    out = a + strength * (moved - a)
    return Image.fromarray(np.clip(out, 0, 255).astype("uint8"), "RGB")


def prepare(raw, pal, look="diagram", W=1080, H=1920, hd=None, parts=False, counter=True):
    """The raw picture as a scene background: covers the frame, softened, dimmed, darker at the top and
    bottom (where the handle and captions sit). In the cinematic look ("hud") the picture stays bright and
    only a soft shade sits behind the counter (counter: does this scene show one?) and the caption. Returns a PIL
    RGB image."""
    from PIL import Image, ImageFilter
    sharp = bool(hd and Path(hd).exists() and (Path(hd) == Path(raw) or fresh(hd, raw)))   # never an old picture's copy
    img = Image.open(hd if sharp else raw).convert("RGB")
    native = img.width >= HD_W                       # painted at 768x1344 (or a full-size photo): enlarged only 1.4x
    img = cover(img, W, H)
    mix = sharpen_mix() if sharp and Path(hd) != Path(raw) else 1.0
    if mix < 1.0:                                    # "half" sharpening: the sharpened copy over a smooth enlargement
        img = Image.blend(cover(Image.open(raw).convert("RGB"), W, H), img, mix)
    img = grade(img)
    # the sharpened picture needs no softening; the plain 512 px one is softened a little so it isn't blocky (a
    # 768 px one isn't blocky either: softening it only smeared it, video 87)
    blur = 0.0 if sharp or (native and look == "hud" and sharpen_mix() < 1.0) else 0.6 if look == "hud" else 1.5
    img = img.filter(ImageFilter.GaussianBlur(blur))
    if look == "hud":
        a = np.asarray(img).astype(np.float32)
        shade = hud_shade(W, H, counter)
        shaded = Image.fromarray(np.clip(a * (1 - shade), 0, 255).astype("uint8"), "RGB")
        return (shaded, img, shade) if parts else shaded
    a = np.asarray(img).astype(np.float32) * DIM
    bg = np.array([int(pal["background"].lstrip("#")[k:k + 2], 16) for k in (0, 2, 4)], dtype=np.float32)
    yy = np.linspace(0, 1, H)[:, None, None]
    edge = np.clip(np.maximum(1 - yy / 0.18, (yy - 0.62) / 0.38), 0, 1) * 0.75   # top band and caption area
    a = a * (1 - edge) + bg * edge
    return Image.fromarray(np.clip(a, 0, 255).astype("uint8"), "RGB")


def cover(img, W=1080, H=1920):
    """The picture scaled to cover W x H and cropped in the middle."""
    from PIL import Image
    s = max(W / img.width, H / img.height)
    img = img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS)
    x, y = (img.width - W) // 2, (img.height - H) // 2
    return img.crop((x, y, x + W, y + H))


def hud_shade(W=1080, H=1920, counter=True):
    """The cinematic look's soft shade (0-0.6) behind the counter and the caption, as an (H, W, 1) array.
    Short 127's bright skies showed it as a dark smudge top left, in scenes with no counter at all, and a dark band
    across the middle. So the counter's part is only there when the scene has one, and under the bold type, whose
    letters carry their own black outline, both parts are lighter and fade out over a longer way."""
    from studio import video
    bold = video.type_style() == "bold"
    yy = np.linspace(0, 1, H)[:, None, None]
    xx = np.linspace(0, 1, W)[None, :, None]
    r = np.hypot((xx - 0.18) / 0.55, (yy - 0.2) / 0.16)                               # behind the counter
    hud = 0 * r if not counter else 0.3 * np.exp(-(r / 0.75) ** 2) if bold else 0.5 * np.clip(1 - r, 0, 1)
    cap = np.exp(-((yy - 0.66) / (0.11 if bold else 0.07)) ** 2) * (0.18 if bold else 0.42)       # behind the caption
    return np.clip(hud + cap, 0, 0.6).astype(np.float32)
