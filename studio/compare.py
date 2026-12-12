"""The comparison checker (ChatGPT directive 2, fix 2): every size, distance, speed and weight comparison in a
script is worked out again by code from a table of real measurements, so an analogy can't be wrong even when a
source page says it ("each Moon as wide as the United States": video 87, where the Moon is 3,474 km across and the
mainland US about 4,500 km, so the Moon is only about three-quarters as wide).

check(lines) -> [{"line", "text", "said", "real"}]  one entry per comparison that is off by more than TOL.
Free: plain Python, no Claude call. Only comparisons between things in the table are judged; anything else is
left to the fact-check.

Forms read (numbers may be digits or words):
  "X is (about) as wide/big/long/tall/heavy/fast/far as Y"   X and Y within TOL of each other
  "N Xs (would) fit / line up across Y"                       Y's width / X's width ~ N
  "X is N times wider/bigger/heavier/farther/faster than Y"  X / Y ~ N (for "bigger": width or volume)
  "N times the width/size/mass of Y"                          the line's subject X / Y ~ N
  "a moon three Earths wide/across", then "... across it"     an unnamed thing of width N x Y, "it" after that
"each" points back to the plural thing just counted ("eleven Moons fit across it, each as wide as ...")."""
import math
import re

TOL = 0.2              # a comparison may be rounded by up to 20% (a viewer's "about")

# kind -> metres (width = diameter / coast-to-coast width; length/height in metres), kg, m/s
# Sources: NASA planetary fact sheets (diameters, masses, distances), CIA World Factbook / USGS (country widths).
REF = {
    "sun":            {"width": 1_392_700e3, "mass": 1.989e30, "names": ("the sun", "sun", "our sun")},
    "mercury":        {"width": 4_879e3, "mass": 3.30e23, "names": ("mercury",)},
    "venus":          {"width": 12_104e3, "mass": 4.87e24, "names": ("venus",)},
    "earth":          {"width": 12_742e3, "mass": 5.972e24, "names": ("earth", "earths", "the earth", "our planet")},
    "moon":           {"width": 3_474e3, "mass": 7.35e22,
                       "names": ("the moon", "our moon", "our moons", "moons", "moon")},
    "mars":           {"width": 6_779e3, "mass": 6.42e23, "names": ("mars",)},
    "jupiter":        {"width": 139_820e3, "mass": 1.898e27, "names": ("jupiter", "jupiters")},
    "saturn":         {"width": 116_460e3, "mass": 5.68e26, "names": ("saturn",)},
    "uranus":         {"width": 50_724e3, "mass": 8.68e25, "names": ("uranus",)},
    "neptune":        {"width": 49_244e3, "mass": 1.02e26, "names": ("neptune",)},
    "pluto":          {"width": 2_377e3, "mass": 1.30e22, "names": ("pluto",)},
    "europa":         {"width": 3_122e3, "names": ("europa",)},
    "io":             {"width": 3_643e3, "names": ("io",)},
    "ganymede":       {"width": 5_268e3, "names": ("ganymede",)},
    "titan":          {"width": 5_150e3, "names": ("titan",)},
    "callisto":       {"width": 4_821e3, "names": ("callisto",)},
    "united states":  {"width": 4_500e3, "names": ("the united states", "united states", "the us", "the u.s.",
                                                    "the usa", "america", "the lower 48", "the mainland us",
                                                    "the contiguous united states", "the continental us")},
    "australia":      {"width": 4_000e3, "names": ("australia",)},
    "texas":          {"width": 1_244e3, "names": ("texas",)},
    "football field": {"width": 91.44, "names": ("a football field", "football field", "football fields",
                                                 "a us football field", "an american football field")},
    "school bus":     {"width": 12.0, "names": ("a school bus", "school bus", "school buses")},
    "eiffel tower":   {"width": 330.0, "names": ("the eiffel tower", "eiffel tower", "eiffel towers")},
    "burj khalifa":   {"width": 828.0, "names": ("the burj khalifa", "burj khalifa")},
    "empire state":   {"width": 443.0, "names": ("the empire state building", "empire state building",
                                                 "empire state buildings")},
    "everest":        {"width": 8_849.0, "names": ("mount everest", "everest", "mount everests")},
    "earth-moon":     {"far": 384_400e3, "names": ("the moon's distance", "the distance to the moon",
                                                   "the earth-moon distance")},
    "earth-sun":      {"far": 149.6e9, "names": ("the distance to the sun", "the sun's distance")},
    "light":          {"fast": 299_792_458.0, "names": ("light", "the speed of light")},
    "sound":          {"fast": 343.0, "names": ("sound", "the speed of sound")},
}

WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
         "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
         "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
         "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100, "a hundred": 100,
         "a thousand": 1000, "a dozen": 12, "twice": 2, "half": 0.5}
NUMBER = r"(\d[\d,]*(?:\.\d+)?|" + "|".join(sorted((re.escape(w) for w in WORDS), key=len, reverse=True)) + r")"

ADJ = {"wide": "width", "big": "width", "large": "width", "across": "width", "long": "width", "tall": "width",
       "high": "width", "heavy": "mass", "massive": "mass", "fast": "fast", "quick": "fast", "far": "far",
       "away": "far", "wider": "width", "bigger": "width", "larger": "width", "longer": "width", "taller": "width",
       "heavier": "mass", "faster": "fast", "farther": "far", "further": "far"}
NOUN_KIND = {"width": "width", "diameter": "width", "size": "width", "length": "width", "height": "width",
             "mass": "mass", "weight": "mass", "speed": "fast", "distance": "far"}

_NAMES = sorted(((n, k) for k, v in REF.items() for n in v["names"]), key=lambda x: len(x[0]), reverse=True)
NAME_RE = re.compile(r"\b(" + "|".join(re.escape(n) for n, _ in _NAMES) + r")\b")
_KEY = dict(_NAMES)
PLURAL = {"earths", "our moons", "moons", "jupiters", "football fields", "school buses", "eiffel towers",
          "empire state buildings", "mount everests"}


def _num(s):
    s = str(s or "").lower().strip()
    if s in WORDS:
        return float(WORDS[s])
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return None


def _norm(t):
    t = " " + " ".join(str(t or "").lower().replace("’", "'").split()) + " "
    t = re.sub(r"(\w)'s\b", r"\1", t)          # "the Moon's" -> "the moon"
    return t.replace("u.s.", "us").replace("u.s", "us")


def _mentions(t):
    """[(start, end, key, plural)] every table thing named in t, in order."""
    out = []
    for m in NAME_RE.finditer(t):
        name = m.group(1)
        out.append((m.start(), m.end(), _KEY[name], name in PLURAL))
    return out


def _ratio(a, b, kind):
    va, vb = REF.get(a, {}).get(kind), REF.get(b, {}).get(kind)
    if va is None or vb is None or vb == 0:
        return None
    return va / vb


def _off(said, real):
    return real is not None and said > 0 and abs(real - said) / said > TOL


def _show(x):
    if x >= 10:
        return f"{x:,.0f}"
    if x >= 1:
        return f"{x:.1f}".rstrip("0").rstrip(".")
    return f"{x:.2f}"


def _label(key):
    return {"united states": "the mainland United States", "moon": "the Moon", "sun": "the Sun",
            "earth": "Earth"}.get(key, key if " " not in key or key[0].isupper() else "a " + key)


def _many(key):
    return {"moon": "Moons", "earth": "Earths", "jupiter": "Jupiters", "sun": "Suns"}.get(key, f"{key}s")


def _size(key, kind):
    v = REF.get(key, {}).get(kind)
    if v is None:
        return ""
    if kind in ("width", "far"):
        return f"{v / 1000:,.0f} km" if v >= 10_000 else f"{v:,.0f} m"
    if kind == "mass":
        return f"{v:.3g} kg"
    return f"{v:,.0f} m/s"


def _what(kind):
    return {"width": "wide", "mass": "heavy", "fast": "fast", "far": "far"}[kind]


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", str(text or "")) if s.strip()]


def check_line(text, state=None):
    """Problems in one line: [{"text", "said", "real"}]. state carries an unnamed thing ("a moon three Earths
    across") from one line to the next, so "it" can point back to it."""
    state = state if state is not None else {}
    out = []
    for sent in sentences(text):
        t = _norm(sent)
        ments = _mentions(t)
        # an unnamed thing with a stated size: "a moon three Earths across", "three Earths wide"
        for m in re.finditer(NUMBER + r"\s+(" + "|".join(re.escape(n) for n, _ in _NAMES) + r")\s+(wide|across)\b",
                             t):
            n, key = _num(m.group(1)), _KEY[m.group(2)]
            w = REF.get(key, {}).get("width")
            if n and w:
                state["it"] = (n * w, f"{_show(n)} x {_label(key)}")
        # "N Xs (would|could) fit / line up / sit side by side across Y|it"
        for m in re.finditer(NUMBER + r"\s+(?:of\s+)?(" + "|".join(re.escape(n) for n, _ in _NAMES) +
                             r")\s+(?:would\s+|could\s+|can\s+)?(?:fit|line up|lined up|sit side by side|stretch)"
                             r"(?:\s+side by side)?\s+(?:across|along|inside|over)\s+(it|this|that|"
                             + "|".join(re.escape(n) for n, _ in _NAMES) + r")\b", t):
            n, small, big = _num(m.group(1)), _KEY[m.group(2)], m.group(3)
            sw = REF.get(small, {}).get("width")
            if big in ("it", "this", "that"):
                bw = (state.get("it") or (None, ""))[0]
                big_name = (state.get("it") or (None, "it"))[1]
            else:
                bw, big_name = REF.get(_KEY[big], {}).get("width"), _label(_KEY[big])
            if not (n and sw and bw) or small == (_KEY.get(big) if big in _KEY else None):
                continue
            real = bw / sw
            if _off(n, real):
                out.append({"said": n, "real": real,
                            "text": f"about {_show(real)} {_many(small)} ({_size(small, 'width')} each) fit across "
                                    f"{big_name}, not {_show(n)}"})
        # "(each|X) (is) (about|nearly|twice|N times) as ADJ as Y"
        for m in re.finditer(r"(?:\b" + NUMBER + r"\s+times\s+|\b(twice|half)\s+)?\bas\s+(" + "|".join(ADJ) +
                             r")\s+as\s+(" + "|".join(re.escape(n) for n, _ in _NAMES) + r")\b", t):
            said = _num(m.group(1)) if m.group(1) else _num(m.group(2)) if m.group(2) else 1.0
            kind, other = ADJ[m.group(3)], _KEY[m.group(4)]
            before = [x for x in ments if x[1] <= m.start()]
            if not (before and said):
                continue
            each = re.search(r"\beach\b[^,;]*$", t[:m.start()])
            subj = next((x for x in reversed(before) if x[3]), None) if each else None
            subj = (subj or before[-1])[2]
            if subj == other:
                continue
            real = _ratio(subj, other, kind)
            if real is not None and _off(said, real):
                out.append({"said": said, "real": real,
                            "text": f"{_label(subj)} ({_size(subj, kind)}) is about {_show(real)} times as "
                                    f"{_what(kind)} as {_label(other)} ({_size(other, kind)}), not "
                                    + ("the same" if said == 1.0 else _show(said) + " times")})
        # "X is N times wider/bigger/... than Y"
        for m in re.finditer(NUMBER + r"\s+times\s+(" + "|".join(ADJ) + r")\s+than\s+(" +
                             "|".join(re.escape(n) for n, _ in _NAMES) + r")\b", t):
            n, word, other = _num(m.group(1)), m.group(2), _KEY[m.group(3)]
            kind = ADJ[word]
            before = [x for x in ments if x[1] <= m.start()]
            if not (n and before):
                continue
            subj = before[-1][2]
            if subj == other:
                continue
            real = _ratio(subj, other, kind)
            if real is None:
                continue
            if word in ("bigger", "larger", "big", "large") and not _off(n, real ** 3):
                continue                         # "bigger" may mean volume: 1,300 Earths fit inside Jupiter
            if _off(n, real):
                out.append({"said": n, "real": real,
                            "text": f"{_label(subj)} is about {_show(real)} times as {_what(kind)} as "
                                    f"{_label(other)}, not {_show(n)}"})
        # "N times the width/mass/... of Y"
        for m in re.finditer(NUMBER + r"\s+times\s+(?:the\s+)?(" + "|".join(NOUN_KIND) + r")\s+of\s+(" +
                             "|".join(re.escape(n) for n, _ in _NAMES) + r")\b", t):
            n, kind, other = _num(m.group(1)), NOUN_KIND[m.group(2)], _KEY[m.group(3)]
            before = [x for x in ments if x[1] <= m.start()]
            if not (n and before):
                continue
            subj = before[-1][2]
            real = _ratio(subj, other, kind) if subj != other else None
            if real is not None and _off(n, real):
                out.append({"said": n, "real": real,
                            "text": f"{_label(subj)} is about {_show(real)} times the {m.group(2)} of "
                                    f"{_label(other)}, not {_show(n)}"})
    return out


def check(lines):
    """[{"line", "text", "said", "real"}] for a script's lines (dicts with "text", or plain strings)."""
    state, out = {}, []
    for i, ln in enumerate(lines or [], 1):
        text = ln.get("text") if isinstance(ln, dict) else ln
        for p in check_line(text, state):
            out.append(dict(p, line=i))
    return out


def problems(lines):
    """The script's comparison mistakes as fact-check problems ("line N is wrong: ..."), so the narrow line fix
    repairs just that line."""
    return [f"line {p['line']} is wrong: comparison check: {p['text']}" for p in check(lines)]
