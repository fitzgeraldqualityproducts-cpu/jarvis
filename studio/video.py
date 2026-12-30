"""Video production (Phase 7): timings, visual plan, original scenes, captions, render, metadata.

word_times()   when each script word is spoken: Whisper heard it, then matched to the KNOWN script (so
               captions are the exact words), falling back to an even spread over the speech if needed.
plan()         Claude turns each script line into one scene from a fixed set of templates (headline,
               number, equation, compare bars, scale circles, steps). Unknown or broken specs fall back
               to a headline, so the plan can never break the render.
draw_scene()   draws a scene at 1080x1920 from shapes and text only (original, nothing downloaded);
               every visual stays inside the area Shorts' buttons and title never cover.
render()       scenes with a slow push-in and short crossfades, a thin progress bar, word-synced
               captions (the clipper's caption engine) and the narration -> H.264/AAC MP4.
metadata()     title, description (sources + AI-narration note), tags, category and flags.
Optional upgrades (studio/engines.py, each with its own fallback): whisperX forced alignment for the word
timings, Manim animations for every scene after the hook, and Remotion for animated captions.
Every generated image is recorded in the assets table with its licence (original) and checksum."""
import hashlib
import json
import math
import re
import time
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

from studio import config, data_dir, db, guard, jobs

W, H, FPS = 1080, 1920, 30
BOX = {"x0": 80, "x1": W - 150, "y0": 250, "y1": 1150}       # visuals; captions sit below, Shorts UI around
CAPTION_Y = 0.70
FADE = 0.25
LOOP_BLEND = 0.35        # the last moments blend back into the first frame, so a replay is seamless
PUNCH = 0.06             # the first frame starts slightly zoomed and settles: motion from frame one
TEMPLATES = {
    "headline": "big statement: {text, label?}",
    "number": "one huge number: {value, unit, label}",
    "equation": "a calculation: {left, right, label}  e.g. left '2,290 ÷ 2,970', right '0.77'",
    "compare": "2-4 horizontal bars: {items: [{label, value}], unit}",
    "scale": "2-3 circles sized by area: {items: [{label, value}], unit}",
    "steps": "a short numbered list, one item lit: {items: [2-4 short strings], current}",
    "wave": "a standing wave with its peaks marked: {label, spot, span, value}  spot = what a peak is "
            "(e.g. 'hot spot'), span 'gap' (between two neighbouring peaks = half a wavelength) or 'wavelength' "
            "(a full wave = two gaps), value = that distance with its unit, e.g. '6.1 cm' (or '' if unknown)",
    "measure": "a ruler between two things with the distance: {from, to, value, unit, label}  e.g. from 'hot "
               "spot', to 'next hot spot', value '6.1', unit 'cm'",
    "temperature": "a thermometer that moves to a temperature: {value, unit, label, low, high, from?, marks?}  e.g. value "
                   "'-70', unit '°F', label 'air at 36,000 ft (standard day)', low '-80', high '70'; from = a start "
                   "temperature the narrator said (e.g. '59' at sea level), so the liquid visibly drops or rises from "
                   "it; marks = up to 3 said milestones on the way [{value, label}] (e.g. {'value': '32', 'label': "
                   "'freezing'})",
    "level": "a vertical gauge, its marker climbing or dropping from one level to another (altitude, height, depth, "
             "water level): {from, to, unit, label, marks?}  e.g. from '0', to '36,000', unit 'ft', label 'cruising "
             "altitude', marks [{'value': '29,032', 'label': 'Everest'}] (up to 3, each said by the narrator)",
    "orbit": "a hands-on demonstration drawn from above: a lamp far off, you in the middle, a ball circling you and "
             "turning once per circle, with a marked spot on it that lights up only when it faces the lamp: {from, "
             "to, marker, split, labels, label}  from/to = where the ball is: 'new' (between you and the lamp), "
             "'full' (you between the lamp and the ball), 'first' or 'last' (a quarter of the way round), to "
             "'cycle' for one whole circle; marker 'far' (the spot faces away from you), 'near' or 'none'; split "
             "true also shades the half of the circle where the spot is in sunlight; labels {lamp, you, ball, "
             "marker} say what each stands for, e.g. {'lamp': 'lamp = Sun', 'marker': 'note = far-side spot'}",
    # ChatGPT directive 3 (Short 112, Connor's pick 5): "it sees about five sunrises" was only said, over a bed
    "count": "a repeat counted out, one mark lighting up per time round a loop: {value, label, icon}  value = how "
             "many times, a whole number 2-24 the narrator says (e.g. '5'); label = what is counted, e.g. 'sunrises "
             "while you sleep'; icon one of sun, lap, beat, day, drop, star (e.g. 'sun')",
    # Short 114 (raindrop, Connor's pick 2): "drag balances gravity" was only said over a palm picture
    "forces": "a push against a pull on one thing, two arrows: {pull, push, label, value}  pull = what pulls it "
              "(e.g. 'gravity'), push = what pushes back (e.g. 'air pushing back'); the push arrow grows until it "
              "matches the pull; label = what happens once they match (e.g. 'top speed'); value = the number the "
              "narrator says for it with its unit (e.g. '20 mph'), or '' when none is said; held = true when MANY "
              "small things stay up while the push holds them (droplets in rising air) and fall = what happens to a "
              "big one (e.g. 'big drops fall as rain'), drawn as many dots held up and one big drop falling",
    # Shorts 115/116 (Connor's pick, 2026-12-20): "picture a cloud cube a kilometer across" and "about 100
    # elephants" were only said; the screen kept showing plain clouds
    "shape": "a shape the narrator asks you to picture, drawn line by line with its size: {shape, side, label, "
             "value}  shape 'cube' or 'sphere'; side = its size as said (e.g. '1 km'); label = what fills it (e.g. "
             "'cloud'); value = the number said about it with its unit (e.g. '1.1 million lb'), or ''; a cube's "
             "three sides are all labelled, and its volume shows when the narrator says it",
    # upgrade 4 (Short 117): "each cubic meter of cloud holds half a gram of water" showed another cloud
    "inside": "what fills one small unit of something, drawn as a see-through cube that fills with tiny dots: {side, "
              "label, value}  side = the cube's size as said (e.g. '1 m'); label = what the dots are (e.g. 'water "
              "droplets'); value = how much is in it, as said, with its unit (e.g. 'half a gram')",
    "crowd": "a crowd of the same thing filling the card one by one, then the total: {value, label, icon}  value = "
             "how many, the whole number the narrator says (e.g. '100' or '7,000'; past 100 each figure stands for 10, "
             "100, 1,000...); label = what they are (e.g. 'elephants', 'of you'); "
             "icon one of elephant, person, car, bus, house, whale, plane, ball, cup (e.g. 'elephant'; 'person' for "
             "people or 'you')",
    # Connor's pick, 2026-12-22 ("the light day diagram looks amazing"): drawn by studio/journey.py
    "journey": "a radio signal leaving Earth, the camera pulling back until each place comes into reach, at true "
               "scale, filling the whole screen: {items: [1-3 of {label, value}]}  label = Moon, Sun, Mars, Jupiter, "
               "Saturn, Uranus, Neptune, Pluto, Voyager 1, Voyager 2 or nearest star; value = how far or how long the "
               "narrator says for that place, in the narrator's own words with its unit (e.g. '4 hours')",
}


NEW_TEMPLATES = ("wave", "measure", "temperature", "orbit", "level")   # offered to the planner only with config "shots" on (see art.shots_on)

DRAWN_AS = {"number": "a big number", "equation": "a sum built term by term", "compare": "side-by-side bars",
            "scale": "circles sized against each other", "steps": "a short list of stages", "wave": "a wave",
            "measure": "a ruler between two things", "temperature": "a moving thermometer",
            "level": "a height or depth gauge", "orbit": "a lamp-and-ball demonstration", "count": "a counted repeat",
            "forces": "a push against a pull", "shape": "a cube or sphere of a stated size",
            "crowd": "a crowd of N people or things", "journey": "a signal travelling from Earth to a planet or probe"}


def drawable_list():
    """The diagrams the planner can use in this run, in plain words, for the writer's "visual" notes (2026-12-21):
    the writer used to be told the screen shows "diagram, chart, number, map", including things nothing draws."""
    from studio import art as _art, journey
    keys = [k for k in TEMPLATES if k in DRAWN_AS and (k not in NEW_TEMPLATES or _art.shots_on())
            and (k != "count" or count_on()) and (k != "forces" or forces_on())
            and (k not in ("shape", "crowd") or drawings_on()) and (k != "journey" or journey.on())]
    return ", ".join(DRAWN_AS[k] for k in keys)


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def palette():
    from studio import branding
    b = db.get("brand")
    b = json.loads(b) if isinstance(b, str) else (b or {})
    return {**branding.PALETTE, **(b.get("palette") or {})}


# ---------- timings ----------

def _norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


TRANSCRIBE = None     # tests swap this: audio_path -> [{w, s, e}]


def _heard(audio, text):
    if TRANSCRIBE:
        return TRANSCRIBE(audio)
    from clipper import transcribe
    r = transcribe.transcribe(str(audio), prompt=text[:200])
    return r.get("words") if isinstance(r, dict) else r


def _speech_span(audio):
    from clipper import media
    x, rate = media.read_wav(audio)
    x = x.mean(axis=1) if x.ndim > 1 else x
    hop = int(rate * 0.02)
    rms = np.sqrt(np.array([np.mean(x[i:i + hop] ** 2) for i in range(0, max(len(x) - hop, 1), hop)]) + 1e-12)
    on = np.where(rms > max(rms.max() * 0.05, 1e-4))[0]
    dur = len(x) / rate
    if not len(on):
        return 0.0, dur, dur
    return on[0] * 0.02, min(dur, (on[-1] + 1) * 0.02), dur


def _aligned(audio, words):
    """whisperX forced alignment of the known words: [{w, s, e}] for the words it could place."""
    from studio import engines
    with engines.heavy("whisperX alignment"):
        ans = engines.run("whisperx", "whisperx_worker", {"audio": str(audio), "words": words})
    return [w for w in ans.get("words") or [] if w.get("s") is not None]


def word_times(audio, text, align=None):
    """[{w, s, e}] for every script word (exact text), plus how they were timed. align "whisperx" lines
    the known script up with the audio (falls back to Whisper's transcript when that isn't possible)."""
    from studio import engines
    words = text.split()
    heard, method, note = [], "whisper matched to the script", None
    if (align or engines.settings()["align"]) == "whisperx":
        try:
            heard = _aligned(audio, words)
            method = "whisperX forced alignment"
        except Exception as e:
            note = f"whisperX wasn't used: {str(e)[:200]}"
            heard = []
    if not heard:
        method = "whisper matched to the script"
        try:
            heard = [w for w in (_heard(audio, text) or []) if str(w.get("w", "")).strip()]
        except Exception:
            heard = []
    out = [{"w": w, "s": None, "e": None} for w in words]
    matched = 0
    if heard:
        a, b = [_norm(w) for w in words], [_norm(h["w"]) for h in heard]
        for blk in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
            for k in range(blk.size):
                out[blk.a + k]["s"], out[blk.a + k]["e"] = float(heard[blk.b + k]["s"]), float(heard[blk.b + k]["e"])
                matched += 1
    ratio = matched / len(words) if words else 0.0
    if ratio < 0.5:                                   # not enough to trust: spread evenly over the speech
        start, end, _ = _speech_span(audio)
        total = sum(len(w) + 2 for w in words) or 1
        t = start
        for o in out:
            d = (end - start) * (len(o["w"]) + 2) / total
            o["s"], o["e"] = round(t, 3), round(t + d * 0.92, 3)
            t += d
        return out, {"method": "even spread", "matched": round(ratio, 2), **({"note": note} if note else {})}
    known = [i for i, o in enumerate(out) if o["s"] is not None]
    for i, o in enumerate(out):                        # fill gaps between matched words
        if o["s"] is not None:
            continue
        prev = max((k for k in known if k < i), default=None)
        nxt = min((k for k in known if k > i), default=None)
        lo = out[prev]["e"] if prev is not None else 0.0
        hi = out[nxt]["s"] if nxt is not None else lo + 0.4 * (i - (prev or 0) + 1)
        n = (nxt if nxt is not None else len(out)) - (prev if prev is not None else -1) - 1
        pos = i - (prev if prev is not None else -1)
        step = (hi - lo) / (n + 1)
        o["s"], o["e"] = round(lo + step * (pos - 0.5), 3), round(lo + step * (pos + 0.4), 3)
    for i in range(1, len(out)):                       # keep it monotonic
        if out[i]["s"] < out[i - 1]["s"]:
            out[i]["s"] = out[i - 1]["s"]
        out[i]["e"] = max(out[i]["e"], out[i]["s"] + 0.05)
    return out, {"method": method, "matched": round(ratio, 2), **({"note": note} if note else {})}


def line_starts(lines, words):
    """Start time of each script line from the word timings (lines' words are in order)."""
    starts, k = [], 0
    for ln in lines:
        starts.append(words[min(k, len(words) - 1)]["s"] if words else 0.0)
        k += len(str(ln).split())
    return starts


# ---------- the visual plan ----------

# Grok's thirteenth directive (2026-12-11): the lightning sample's header read "40 LIGHTNING FLASHES A SECOND...
# CAN": the backup label was the hook's first words cut mid-sentence, and "lightning" was taken as the unit of 40.
# A label now ends at a phrase break (or on a full word, never "a", "can", "the"), and a unit is a real unit word.
UNITS = {w.lower() for w in (
    "%", "°", "°C", "°F", "percent", "degrees", "degree", "times", "x", "mph", "km/h", "kph", "m/s", "km/s",
    "mm", "cm", "m", "km", "in", "ft", "feet", "foot", "inch", "inches", "yard", "yards", "mile", "miles",
    "metre", "metres", "meter", "meters", "kilometre", "kilometres", "kilometer", "kilometers", "light-years",
    "light-year", "au", "g", "kg", "mg", "lb", "lbs", "pound", "pounds", "ounce", "ounces", "oz", "ton", "tons",
    "tonne", "tonnes", "ms", "s", "sec", "second", "seconds", "minute", "minutes", "min", "hour", "hours", "hr",
    "day", "days", "week", "weeks", "month", "months", "year", "years", "decade", "decades", "century",
    "centuries", "v", "volt", "volts", "w", "watt", "watts", "kw", "kwh", "j", "joule", "joules", "amps", "amp",
    "hz", "litre", "litres", "liter", "liters", "gallon", "gallons", "calories", "k", "kelvin", "psi", "bar",
    "thousand", "million", "billion", "trillion", "hundred", "gram", "grams", "kilogram", "kilograms", "milligram",
    "milligrams", "cup", "cups", "teaspoon", "teaspoons", "tablespoon", "tablespoons")}
PHRASE_END = re.compile(r"\.{2,}|\u2026|[?!;]|\.(?=\s|$)|\s[\u2014\u2013]\s|\u2014")
LABEL_TAIL = {"a", "an", "the", "and", "or", "but", "of", "to", "in", "on", "at", "for", "with", "by", "from",
              "can", "could", "will", "would", "is", "are", "was", "were", "be", "your", "my", "our", "their",
              "his", "her", "its", "that", "this", "than", "as", "so", "if", "it", "you", "we", "they", "about",
              "around", "nearly", "almost", "just", "only", "how", "what", "why", "when", "where", "which"}


def phrase_label(text, n=6):
    """At most n words of text, cut at its first phrase break, never ending on a little joining word."""
    text = " ".join(str(text or "").split())
    head = PHRASE_END.split(text, 1)[0].strip(" ,:-") or text
    words = head.split()
    cut = len(words) > n
    words = words[:n]
    comma = max((k for k, w in enumerate(words[:-1]) if w.endswith(",")), default=None) if cut else None
    if comma is not None and comma >= 1:                # a cut lands on the comma's phrase end
        words = words[:comma + 1]
    while cut and len(words) > 1 and words[-1].lower().strip(",.") in LABEL_TAIL:
        words.pop()
    return " ".join(words).strip(" ,")


def real_unit(word):
    """word when it's a real unit ("km", "seconds", "%"), else ""."""
    w = str(word or "").strip(" ,.;:").lower()
    return str(word).strip(" ,.;:") if w in UNITS else ""


# The number in a name is not a number to show: the first frame of Short 136 was planned as a big "1", from "Voyager 1".
# A capitalised word inside a sentence, or a spacecraft's name at its start ("At 5 miles" starts with a plain word).
NAME_NUMBER = re.compile(r"(?:(?<=[a-z,'] )[A-Z][a-z]+|\b(?:Voyager|Apollo|Pioneer|Artemis|Gemini|Falcon|Kepler|Sputnik|"
                         r"Mariner|Viking|Luna|Boeing|Airbus))[ -]\d{1,3}\b(?![,.]\d)")


def without_names(text):
    """The text without the numbers that belong to a name ("Voyager 1", "Apollo 11")."""
    return NAME_NUMBER.sub(lambda m: re.sub(r"[ -]\d+$", "", m.group(0)), str(text or ""))


def _fallback(line):
    nums = re.findall(r"\d[\d,]*(?:\.\d+)?", without_names(line))
    if nums:
        unit = re.search(re.escape(nums[0]) + r"\s*([A-Za-z%°][\w/%°-]*)", line)
        unit = real_unit(unit.group(1)) if unit else ""
        # the phrase holding the number, without the number (and its unit): it is shown big right beside it
        part = next((p for p in PHRASE_END.split(line) if nums[0] in p), line)
        rest = re.sub(re.escape(nums[0]) + (r"\s*" + re.escape(unit) + r"(?!\w)" if unit else ""), " ", part, count=1)
        label = phrase_label(rest if rest.strip(" ,") else line, 6)
        return {"type": "number", "value": nums[0], "unit": unit, "label": label}
    return {"type": "headline", "text": phrase_label(line, 9)}


def _valid(s):
    t = s.get("type") if isinstance(s, dict) else None
    try:
        if t == "headline":
            return bool(str(s["text"]).strip())
        if t == "number":
            return bool(str(s["value"]).strip())
        if t == "equation":
            return bool(str(s["left"]).strip()) and bool(str(s["right"]).strip())
        if t in ("compare", "scale"):
            items = s["items"]
            return 2 <= len(items) <= 4 and all(float(str(i["value"]).replace(",", "")) > 0 for i in items)
        if t == "steps":
            return 2 <= len(s["items"]) <= 4
        if t == "wave":
            return str(s.get("span") or "gap") in ("gap", "wavelength")
        if t == "measure":
            return bool(str(s["value"]).strip()) and bool(str(s.get("from") or "").strip())
        if t == "temperature":
            return _num(s["value"]) is not None
        if t == "level":
            return _num(s["to"]) is not None
        if t == "orbit":
            return str(s.get("marker") or "far").lower() in ("far", "near", "none")
        if t == "count":
            n = _num(s["value"])
            return n is not None and float(n).is_integer() and 2 <= n <= COUNT_MAX
        if t == "forces":
            return bool(str(s["pull"]).strip()) and bool(str(s["push"]).strip())
        if t == "shape":
            return str(s.get("shape") or "cube").lower() in SHAPES and bool(str(s["side"]).strip())
        if t == "crowd":
            n = _num(s["value"])
            return n is not None and float(n).is_integer() and 2 <= n <= CROWD_MAX
        if t == "journey":
            from studio import journey
            return journey.valid(s)
        if t == "inside":
            return bool(str(s["side"]).strip()) and bool(str(s.get("label") or "").strip())
    except (KeyError, TypeError, ValueError):
        return False
    return False


COUNT_MAX = 24
CROWD_MAX = 10 ** 12     # Short 117: past 100 the crowd is drawn scaled (edit.crowd_scale), so 7,000 of you fits
CROWD_WORDS = {"person": r"person|people|human|men|women|child|kid|adult|student|crowd|you\b", "plane": r"plane|jet|airliner|747",
               "ball": r"ball", "house": r"house|home", "cup": r"cup|mug", "bus": r"bus", "car": r"\bcars?\b"}
SHAPES = ("cube", "sphere")
CROWD_ICONS = ("elephant", "person", "car", "bus", "house", "whale", "plane", "ball", "cup")


def real_crowd(sc, line=""):
    """A crowd is drawn only of things it has a picture for. The second make of Short 124 drew "173 trips" of sunlight
    as 18 soccer balls, "each = 10" (180): anything else shows its number big instead."""
    if not isinstance(sc, dict) or sc.get("type") != "crowd":
        return sc
    icon = str(sc.get("icon") or "").lower()
    if icon in CROWD_ICONS and re.search(CROWD_WORDS.get(icon, icon), f"{sc.get('label') or ''} {line}", re.I):
        return sc
    label = " ".join(str(sc.get("label") or "").split())
    return dict({k: v for k, v in sc.items() if k != "icon"}, type="number", unit=str(sc.get("unit") or ""), label=label)


def drawings_on():
    """Config "picture_drawings" (OFF until Connor approves a sample; `studio test --new-looks` turns it on for one
    run): the shape and crowd diagrams for what the narrator asks you to picture (Shorts 115/116, Connor's pick)."""
    try:
        return config.general().get("picture_drawings", False) is True
    except Exception:
        return False


def count_on():
    """Config "count_diagram" (OFF until Connor approves a sample; `studio test --new-looks` turns it on for one
    run): the count diagram for "how many times" lines (ChatGPT directive 3, pick 5)."""
    try:
        return config.general().get("count_diagram", False) is True
    except Exception:
        return False


def forces_on():
    """Config "forces_diagram" (OFF until Connor approves a sample; `studio test --new-looks` turns it on for one
    run): the push-vs-pull arrows for "X balances Y" lines (Short 114, Connor's pick 2)."""
    try:
        return config.general().get("forces_diagram", False) is True
    except Exception:
        return False


def storyboard_on():
    """Config "storyboard" (on): the visuals are planned as one story with a main subject running through."""
    try:
        return config.general().get("storyboard", True) is not False
    except Exception:
        return True


# Visual intelligence (Connor's system upgrade, 2026-12-20): Short 114 showed the same palm and raindrop from five
# angles. Each one passed the word check (alike) and the pixel check (picfix.fix_lookalikes) because each was a new
# angle, but none taught the viewer anything new. With "scene_meaning" on, the planner says what each scene TEACHES
# and which science IDEA it belongs to (same call, no extra Claude call); back-to-back scenes that teach the same
# thing count as repeats for the one re-plan that already exists, and a new picture comes where the idea changes,
# not on a timer (a scene only gets auto-framed extra pictures once one picture would hold MEANING_HOLD seconds).
MEANING_HOLD = 2.5      # was 4.0: test 115 cut only every 5.4 s and first at 7.8 s (114: 3.0 s, 2.5 s)
MEANING_NOTE = """
Plan the pictures by MEANING, not by camera angle. For every scene also give "idea": the science idea it belongs to,
1-3 words (e.g. "the drop lands", "falling speed", "air resistance", "the balance"), and "teaches": the one new
thing a viewer learns from this picture that the scene before didn't show, under 10 words. The same subject from a
new angle teaches nothing new: when the explanation moves to a new idea, change how it is SHOWN (a real close-up, a
what-if diagram, a speed readout, air flowing past, a side-by-side), and while the idea stays the same keep one
picture and let the camera move. Change shots only where a sentence ends, a number lands or the idea changes. Going
back to the opening subject is good for the payoff or the ending when it now shows the answer (the raindrop lands
gently on the palm again, now that we know why). Example for "why don't raindrops hurt": palm close-up as the drop
lands; the same drop falling with no air, drawn as a what-if; its speed climbing on a readout; air streaming past
the drop; air's push matching gravity, speed levelling off; the drop landing gently on the palm again.
Plan the pictures as ONE visual chain before choosing any: for every scene also give "sees" (what the viewer sees,
under 10 words), "changes" (what changes on screen from the scene before) and "leads_to" (how it hands over to the
next scene). Each step zooms into, opens out of or transforms the last one. Example for "how heavy is a cloud": the
cloud up close; inside it, tiny droplets drifting (an inside diagram of one cubic meter); that cubic meter grows into
a cube a kilometer on each side (shape diagram); the cube's water as a crowd of people (crowd diagram); rising air
holding the droplets up while a big drop falls (forces, held). Never three pictures in a row of the same subject from
the same view: a new idea gets a new way to show it."""


# Richer picture descriptions (Connor, 2026-12-21: "make them write more descriptive"): with config "rich_pictures"
# on, each scene also fills a short picture form that studio/art.py puts together in the picture model's order and
# inside what it reads (art.fit_prompt). Same call, no extra Claude call. "art" stays the short summary for checks.
RICH_FIELDS = ("thing", "doing", "where", "framing", "light", "scale")
RICH_SHAPE = ('"picture": {"thing": "...", "doing": "...", "where": "...", "framing": "wide", "light": "...", '
              '"scale": "..."}, ')
RICH_NOTE = """
Describe every scene's picture as a photographer would brief it, in "picture" (keep "art" as its short summary):
"thing": the ONE main thing and the visible parts that make it recognisable, 4-12 words ("a towering white cumulus
cloud with a flat grey base", "a red-and-white passenger jet seen from the side"); "doing": what is happening in
this moment, 2-8 words ("rain falling from its base", "climbing steeply after take-off"); "where": the place around
it, 3-10 words ("over flat green farmland", "above a curved horizon of blue Earth"); "framing": wide, medium or
close (close = at arm's length, never macro); "light": the light or time of day, 2-6 words ("low golden sunset
light", "hard white sunlight in black space"); "scale": one everyday thing of known size beside it when the line is
about size or amount (a person, a school bus, a house), else "". Concrete and visible only: colours, shapes,
materials, positions. No feelings, no ideas, no text or numbers, no camera brand or lens jargon."""


def meaning_on():
    """Config "scene_meaning" (OFF until Connor approves a sample; `studio test --new-looks` turns it on for one run)."""
    try:
        return config.general().get("scene_meaning", False) is True
    except Exception:
        return False


def _idea_key(sc):
    return " ".join(re.findall(r"[a-z]{3,}", str((sc or {}).get("idea") or "").lower())) if isinstance(sc, dict) else ""


def _teach_words(sc):
    words = re.findall(r"[a-z]{3,}", str((sc or {}).get("teaches") or "").lower()) if isinstance(sc, dict) else []
    return {w[:-1] if w.endswith("s") and not w.endswith("ss") else w for w in words if w not in _ART_FILLER}


def same_idea(scenes):
    """Scenes (0-based) that teach nothing new: the same idea as the scene right before AND (by the planner's own
    "teaches", or by the picture words when it gave none) the same thing shown. A planned return to an earlier
    subject further back is not a repeat (the ending may come back to the opening, now with the answer)."""
    out = []
    for i in range(1, len(scenes or [])):
        a, b = scenes[i - 1], scenes[i]
        if not (isinstance(a, dict) and isinstance(b, dict)) or str(b.get("type") or "") in DEMO_TYPES:
            continue
        ka, kb = _idea_key(a), _idea_key(b)
        if not ka or ka != kb:
            continue
        ta, tb = _teach_words(a), _teach_words(b)
        if ta and tb:
            same = len(ta & tb) / min(len(ta), len(tb)) >= ALIKE_REDO
        else:
            wa, wb = _art_words(a), _art_words(b)
            same = bool(wa and wb) and len(wa & wb) / min(len(wa), len(wb)) >= ALIKE
        if same:
            out.append(i)
    return out


def repeats(scenes):
    """The scenes the re-plan counts as repeats: the same picture (alike), and with scene_meaning on also the
    scenes that teach nothing new (same_idea)."""
    return sorted(set(alike(scenes)) | (set(same_idea(scenes)) if meaning_on() else set()))


RUN_VIEWS = ("close-up, filling the frame", "seen from inside it, close", "seen from far below, wide",
             "seen from above, looking down")
RUN_MAX = 2              # at most this many pictures in a row of one subject from the same kind of view


def same_view_runs(scenes):
    """Scenes (0-based) that are the 3rd, 4th... picture in a row of the same subject with no diagram between them
    (Short 117: a cloud in 12 of 15 sampled frames, each line a new idea). Continuity is fine; the same view isn't."""
    out, run, prev = [], 0, None
    for i, sc in enumerate(scenes or []):
        if not isinstance(sc, dict) or str(sc.get("type") or "") in DEMO_TYPES or str(sc.get("type")) == "number":
            run, prev = 0, None
            continue
        w = _art_words(sc)
        if prev and w and len(prev & w) / max(1, min(len(prev), len(w))) >= ALIKE_REDO:
            run += 1
        else:
            run = 1
        prev = w or prev
        if run > RUN_MAX:
            out.append(i)
    return out


def vary_views(scenes):
    """Each scene of a same-view run (same_view_runs) seen a new way: a close-up, from inside, from below, from
    above, unless the planner already named its view. Free: only the picture words change."""
    out = [dict(sc) if isinstance(sc, dict) else sc for sc in scenes or []]
    for n, i in enumerate(same_view_runs(out)):
        art = str(out[i].get("art") or "")
        if art and not re.search(r"close-up|close up|from (inside|above|below|behind|space)|aerial|macro|wide shot",
                                 art, re.I):
            out[i]["art"] = f"{art.rstrip('. ')}, {RUN_VIEWS[n % len(RUN_VIEWS)]}"
    return out


LOCAL_PLAN = None          # tests swap this: prompt -> the local brain's JSON answer (dict) or None


def local_plan_on():
    """Config "studio.local_plan" (OFF until Connor approves a sample): the local brain drafts the visual plan."""
    try:
        return config.general().get("local_plan", False) is True
    except Exception:
        return False


def local_plan(prompt):
    """The local brain's (Ollama) answer to the visual-plan prompt, or None when it isn't ready or fails."""
    if LOCAL_PLAN:
        return LOCAL_PLAN(prompt)
    from studio import claude
    lb = claude._local()
    if not lb:
        return None
    try:
        ok, _ = lb.ready()
        if not ok:
            return None
        return lb.chat_json([{"role": "system", "content": "You plan the visuals of a science Short. Answer JSON only, "
                                                           "exactly in the shape asked."},
                             {"role": "user", "content": prompt}],
                            max_tokens=2000, timeout=300.0, first_timeout=90.0, num_ctx=8192, temperature=0.3)
    except Exception:
        return None


def _scene_numbers(sc):
    vals = []
    for k in ("value", "left", "right"):
        if sc.get(k) is not None:
            vals.append(str(sc[k]))
    for it in sc.get("items") or []:
        if isinstance(it, dict) and it.get("value") is not None:
            vals.append(str(it["value"]))
    return {n.replace(",", "") for v in vals for n in re.findall(r"\d[\d,]*(?:\.\d+)?", v)
            if len(n.replace(",", "")) >= 2}


def plan_ok(ans, lines, calcs=""):
    """(ok, why) for a drafted plan: one complete scene per line, a picture idea for each, a main subject, and
    no number on screen that isn't in the narration or its checked calculations."""
    if not isinstance(ans, dict) or not isinstance(ans.get("scenes"), list):
        return False, "no plan came back"
    scenes = ans["scenes"]
    if len(scenes) != len(lines):
        return False, f"{len(scenes)} scenes for {len(lines)} lines"
    if not str(ans.get("subject") or "").strip():
        return False, "no main subject"
    allowed = {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", " ".join(lines) + " " + str(calcs))}
    for i, sc in enumerate(scenes):
        if not _valid(sc):
            return False, f"scene {i + 1} isn't a complete {sc.get('type') if isinstance(sc, dict) else 'scene'}"
        if not str(sc.get("art") or "").strip():
            return False, f"scene {i + 1} has no picture idea"
        extra = _scene_numbers(sc) - allowed
        if extra:
            return False, f"scene {i + 1} shows {', '.join(sorted(extra))}, which the narration never says"
    return True, ""


def plan(script_row, local=None):
    """One scene per line: [{"type", ...}] (Claude picks the template and fills it from the line).
    local=True: the local brain's draft only (a sample for Connor; raises if it fails the checks, never asks Claude)."""
    from studio import claude
    from studio.jobs import QuotaWait
    st = json.loads(script_row["structure"])
    lines = [ln["text"] for ln in st["lines"]]
    lines[0] = script_row["hook"]
    calcs = "\n".join(f"- {c.get('expr')} = {c.get('actual') or c.get('result')} {c.get('unit', '')}: {c.get('says', '')}"
                      for c in st.get("calcs") or [])
    from studio import art as _art, journey
    tmpl = "\n".join(f"- {k}: {v}" for k, v in TEMPLATES.items()
                     if (k not in NEW_TEMPLATES or _art.shots_on()) and (k != "count" or count_on())
                     and (k != "forces" or forces_on()) and (k not in ("shape", "crowd", "inside") or drawings_on())
                     and (k != "journey" or journey.on()))
    if journey.on():
        tmpl += ("\nA line that says how far away a planet, the Moon, the Sun or a Voyager probe is, or how long light or "
                 "a radio signal takes to get there, shows it with the journey diagram (never the first or last line). So does \"173 times as far as the Sun\": "
                 "one item, the far place, value \"173 times\"; never bars for a distance.")
    if count_on():                              # the new diagrams wait for Connor's OK
        tmpl += ("\nA line that says how many times something happens in a stretch of time (five sunrises in "
                 "eight hours, 16 laps a day, 100,000 heartbeats) shows it with the count diagram.")
    if drawings_on():
        tmpl += ("\nA line that asks the viewer to picture or imagine a shape of a stated size (\"picture a cube of "
                 "cloud a kilometer across\") shows that shape with the shape diagram, and a line that says how many of "
                 "something it equals (\"as heavy as 100 elephants\", \"more than 7,000 of you\") shows them with the "
                 "crowd diagram: the voice describes it, so the screen draws it. A line that says how much of "
                 "something is in one small unit (\"each cubic meter of cloud holds half a gram of water\", \"a liter "
                 "of air holds...\") shows it with the inside diagram, not another picture of the whole thing.")
    if forces_on():
        tmpl += ("\nA line where one force balances or fights another (air pushing back on a falling raindrop, "
                 "thrust against gravity) shows it with the forces diagram; when many small things are held up "
                 "(cloud droplets in rising air, dust in wind) set held true and say in fall what happens to a big one.")
    from studio import lessons
    learned = lessons.advice("video")
    from studio import picmemory
    pic_lessons = picmemory.planner_advice()
    if pic_lessons:
        learned = (learned + "\n" + pic_lessons).strip()
    from studio import graph
    mine = graph.connor_notes("video", " ".join(str(x) for x in lines))   # his notes on these subjects, if any
    if mine:
        learned = (learned + "\n" + mine).strip()
    learned = ("\n" + learned) if learned else ""
    story = ""
    if storyboard_on():
        story = """
Plan it as ONE story, not line by line. First pick the Short's through-line: one real, filmable main subject
(e.g. "the Moon", "a falling raindrop") that the narration itself is about and names (never a building, vehicle
or prop the lines don't mention) that ties the pictures together, and decide how each scene moves
the story on from the one before (closer, further, before/after, inside/outside, a different angle).
THE LINE COMES FIRST (Connor, 2026-12-04: "the visuals were off": eight scenes, eight near-identical grey moons):
with the sound off, a viewer should be able to guess what each line says from its picture. Show the line's own
action or thing: a line about a crash shows the spacecraft about to hit and the dust flying, a line about a probe
taking photos shows the probe, a line about size shows the subject beside something of a known size. Use the main
subject when the line is about it, and then in a clearly different view each time. Never the same picture idea
twice, and never a loose mood picture (a sunset for a line about the Moon's temperature)."""
    board = ""
    if storyboard_on():
        board = """
For every scene also give the storyboard: "purpose" (what this moment does for the story, under 10 words, e.g.
"hook: show the puzzle", "explain: why waves add up", "payoff: reveal the answer"), "shots": 1-3 shots that
change what the viewer sees about every 1.5-2 seconds of narration (a line of under 6 words gets 1 shot, 6-11
words 2, longer 3), each {"art": 5-12 words for the picture, "camera": one of push-in, pull-out, pan-left,
pan-right, close-up, tilt-up, "shows": what it shows, under 8 words}. Shots in one scene are the same moment from
a new angle or closer, never a different subject. When the line has two or more sentences, give one shot per
sentence, in order, each showing ITS sentence, and keep the line's own place (a line about "your desk" stays on
a desk, never a desert or a city); the picture changes only where a sentence ends. An everyday comparison or
stand-in (your bed, your desk) gets at most ONE scene in a row and never the payoff or the last line: those show
the main subject again (Short 112: a bedroom filled 11 of 20 seconds and the station never appeared). "transition" into the scene: cut, fade or zoom. "sfx": whoosh,
pop, tick, rise or none (only where it marks something: a reveal, a number landing, a new idea). "real": when
the line is about one specific, named real thing a camera has photographed (an aircraft like "X-59", a
spacecraft, a telescope, a planet, a landmark), its exact name, so a real photo can be used; else "". The Earth,
the Moon, the Sun and the planets seen whole from space are always "real" (e.g. "Earth"): an AI picture squashes
them into eggs or draws two (the Earth sample, 2026-12-10). When "real" names a machine, vehicle or building
(not a planet or moon), also give "setting": 4-10 words for the place around it WITHOUT the thing itself (e.g.
"the curve of the Earth from orbit, black space", "a flat Texas launch site at dawn"): if no real photo of it is
found, the setting is painted instead, so a made-up version never stands in for a real machine (the Starship
sample, 2026-12-10, showed invented ships).
When the scene type draws a diagram (compare, scale, equation, steps, wave, measure), the card sits in the
middle of the screen: keep the picture's subject in the top third, with open sky, ground or water below it.
Honesty: AI pictures show places and objects. Never a staged "experiment result", a measurement reading, a
chart or a lab photo, as if it were recorded evidence. A demonstration or measurement is drawn as a diagram
(the scene "type"), never faked as a photo. Two things a line only compares or counts together stay apart: never
lightning striking the desk in "tap your desk to 25, and that's 1,100 flashes" (Short 94), only the flashes.
Everyday comparisons: when a line uses a stand-in ("a ball circling you, a lamp across the room"), the picture
shows the REAL thing it stands for (the Moon lit by the Sun), since the words already carry the comparison, and
the scene type (steps, compare) draws the stand-in's logic. Picture makers can't stage props: a room, a lamp or
a ball on its own reads as an empty set (test 35)."""
    from studio import rules
    if board and rules.on():
        board += """
Connor's visual rules: give every shot a "category", one of: wide surface, close detail, orbital/diagram, scale
reference, lighting change, starfield. Never two wide surface shots in a row (follow one with a close detail, a
lighting change or a diagram). The opening shot (the first 2.5 s) has strong motion or high contrast (a bright
subject on a dark sky, a hard light edge), never a flat grey or empty frame. Bring the KEY diagram in as early as
the narration allows (the first line that sets up the maths gets it, not the payoff). Most shots move: push-in,
pull-out or a pan. Show SCALE whenever the line allows it: a person for reference, a known landmark, an extreme
wide shot (Connor's viral directive). The PEAK line (the "wait... what?" moment) gets the strongest visual of the
Short: the biggest scale comparison (compare or scale against a famous landmark or an everyday object) or the most
dramatic picture, never a repeat of an earlier one."""
    if board and meaning_on():
        board += MEANING_NOTE
    if board and _art.rich_on():
        board += RICH_NOTE
    demo_note = ""
    dm = (st.get("model") or {}).get("demo") if isinstance(st.get("model"), dict) else None
    if isinstance(dm, dict) and "orbit" in tmpl:
        demo_note = ("\nThe script uses a hands-on DEMONSTRATION: " + json.dumps(dm)[:900] + "\nEvery line that sets "
                     "up or moves it gets the orbit diagram (never an AI picture of a room or a ball): the line placing "
                     "the marker shows where it sits, the line about turning shows one whole circle (to 'cycle'), and a "
                     "line saying the spot is lit or dark ends with the ball where that is true. Its labels say what "
                     "each object stands for.")
    demo_only = demo_note
    peak = peak_line(script_row, st)
    if story and peak is not None and 0 < peak < len(lines):
        demo_note += "\n" + peak_note(peak, lines[peak])
    if story:
        demo_note += "\n" + OPENING_NOTE
    prompt = f"""Plan the on-screen visual for each narrated line of a science Short.{story}{board}{demo_note}
One scene per line, chosen from:
{tmpl}
An on-screen number uses the same number and unit the narrator says in that line (a line saying "about two
miles" shows "2 miles", never "3,600 m"), and big numbers are written with commas ("375,000").
Show ONLY numbers the narrator says out loud, in that line or an earlier one: never the working, an input or a
converted unit the voice doesn't say (they are taken off the screen). The checked calculations, for reference:
{calcs or '- (none)'}
Keep text short (labels under 6 words, headline under 9). On-screen words make no claim the narration doesn't:
a label never adds a fact, a place or a cause the voice doesn't say (video 87 showed "Around a distant star"
when the narration never said where the moons are). Every scene must explain or show its line, not
decorate it: a number gets number (it lands as itself with its unit and holds; it never counts through
in-between values); a calculation whose terms the line says gets equation (it builds term by term); two or
more quantities compared get compare (side by side, same unit); sizes far apart get scale; a process of three or more real stages gets steps (never a list that
only restates the line's words: that card just covers the picture; steps in a gas, like "Pressure falls", "Air
spreads out", "Air cools", are drawn as moving air: one short item per change, in order);
when offered, a temperature gets temperature, a distance or spacing gets measure, a wave gets wave, a climb,
height, altitude or depth gets level (DEMONSTRATE, Iteration 2 upgrade: a change is drawn moving, from where it
starts to where it ends: a temperature that falls as you climb gets temperature with "from" set to the start). headline only
when nothing is measurable. A value that depends on an assumption (the standard atmosphere, an average, sea level)
is labelled as such ("≈", "standard atmosphere"). Two different numbers for the same kind of thing (two
altitudes, two dates) must say in their labels how they differ (e.g. "record flight" vs "cruise target"), never
look like the same thing. Writer's visual notes are hints only.
Every visual explains the exact thing its line says, never attractive but unrelated footage: a line deriving a
multiplier the line says gets number (the multiplier as said); a thickness or size gets
measure or scale against something familiar; a bend or curve gets the shape drawn; a line about what is left of
something gets compare with the whole, the used part and the rest as three separate labelled bars; a city or
street comparison labels which length is the street and which is the material. Never let one number stand for
two different things on screen.
Also give every scene "art": 5-12 words describing a picture of the scene's real-world subject as a place or
objects seen from a person's point of view (e.g. "a crowded beach at Waikiki seen from the sand"); no text,
numbers, diagrams, faces or famous people. The picture maker cannot write: never ask for a sign, label, screen,
gauge, map or anything that only works with writing on it (a line about "a speed-limit sign" gets the road or
the sky it stands for, and the number comes from the scene type). It also doesn't know specific named machines
(an experimental jet, a probe): describe one by its plain visible shape (e.g. "a long needle-nosed white jet"),
seen whole and from a distance, never a close-up of its surface. Never stand in a made-up shape for a real thing
(a continent drawn as a disc, a cell as a ball): show the real thing (Earth from space with its continents) or a
grounded everyday scene. Never a macro or extreme close-up (they come out blurry): a small thing (a fingernail, a
coin) is seen at arm's length, sharp. A line that names an object ("your bed") shows that object.
A line asking the viewer to picture or imagine something ("picture an air hallway to the Sun") draws that image as
the real things it stands for, in one clear picture (e.g. "a long glowing tunnel of air stretching across black
space to the Sun"), never an everyday room, office or building; when later lines keep using the image, it goes in
"objects" so every picture of it looks the same. And "footage": a 1-3 word stock-video search (e.g. "rocket launch",
"ocean waves", "city traffic") when the line's subject is a real thing a camera could film, else "".{learned}

Lines:
""" + "\n".join(f"{i + 1}. {t}  (note: {st['lines'][i].get('visual', '')})" for i, t in enumerate(lines)) + \
        ('\n\nJSON object: {"subject": "the main subject", "opening": "the hook\'s most dramatic thing, happening, '
         '5-12 words", "look": "how the main subject looks, 10-20 words, '
         'fixed for every picture of it: only its own shape, colour and main parts, nothing beside or behind it; a famous '
         'thing always with the feature everyone knows it by, e.g. Saturn with its wide bright rings (e.g. '
         'a boxy silver satellite with one long dark solar-panel wing)", "objects": [up to 3 OTHER things that '
         'appear in two or more pictures, each {"name": "one plain word, e.g. car", "look": "one exact model, 8-16 '
         'words, the same in every picture, e.g. a red 1970s two-door muscle car with black racing stripes"}], '
         '"world": "the one place where every picture happens when the whole story stays there, 4-10 words, e.g. '
         'deep outer space, black starry sky, no ground; else empty", "story": "what the viewer sees from start to finish, in two sentences", "scenes": [exactly one object per line, in order, e.g. {"type": "headline", "text": "...", '
         '"art": "...", ' + (RICH_SHAPE if _art.rich_on() else '') + '"footage": "...", "real": "", "setting": "", "away": false, "purpose": "...", "shots": [{"art": "...", "camera": "push-in", '
         '"shows": "..."}], "transition": "cut", "sfx": "none"}]}' if story else
         '\n\nJSON array with exactly one object per line, in order, e.g. [{"type": "headline", "text": "..."}]')
    using = {}
    from studio import director
    directed = bool(story) and director.on()
    if directed:                                   # the short rulebook on its own model, off until Connor OKs a sample
        offered = {k for k in TEMPLATES if f"\n- {k}: " in "\n" + tmpl}
        later = lessons.next_time("video")         # what the reviewer asked future Shorts' pictures to do
        extra = demo_only + (("\n" + mine) if mine else "") + (("\n" + later) if later else "")
        prompt = director.plan_prompt(lines, [ln.get("visual", "") for ln in st["lines"]], calcs, offered,
                                      prompt[prompt.rindex("\n\nJSON object:"):], peak=peak, extra=extra)
        using = director.using()
    scenes, ans = [], None
    if not directed and (local_plan_on() if local is None else local) and story:   # local brain drafts; Claude only if it fails
        got = local_plan(prompt)
        ok, why = plan_ok(got, lines, calcs)
        print(f"[studio] visual plan by the local brain: {'used' if ok else 'not used, ' + why}")
        if ok:
            ans, scenes = got, got["scenes"]
        elif local:
            raise RuntimeError(f"the local brain's plan didn't pass the checks: {why}")
    try:
        if not scenes:
            ans = claude.ask_json(prompt, timeout=300, web=False, purpose="visual plan", **using)
            if isinstance(ans, dict):
                scenes = ans.get("scenes") if isinstance(ans.get("scenes"), list) else []
            else:
                scenes = ans if isinstance(ans, list) else []
            same = repeats(scenes) if story else []
            if len(same) >= max(3, ALIKE_REDO * len(scenes)):                # mostly one picture over and over: asked once more, never twice
                print(f"[studio] visual plan: scenes {', '.join(str(i + 1) for i in same)} repeat an earlier picture; "
                      "asking once for different ones")
                try:
                    ans, scenes = _replan(claude, prompt, ans, scenes, same, **using)
                except Exception as e:                 # the first plan still works (out of calls, a bad answer)
                    print(f"(second visual plan skipped: {str(e)[:120]})")
    except QuotaWait:
        # out of today's Claude calls: wait for the reset rather than render a plain, diagram-free Short
        # (Short 20 was made from the fallback plan after the daily cap ran out mid-run)
        raise
    except Exception:
        scenes = []
    if story and isinstance(ans, dict) and scenes:
        if not directed:
            scenes = standin_limit(scenes, lines, [str(ln.get("beat") or "") for ln in st.get("lines") or []],
                                   ans.get("subject"), _hero(ans), topic=lines[0] if lines else "")
        scenes = hook_real(scenes, lines[0] if lines else "")
        if meaning_on():
            scenes = vary_views(scenes)          # upgrade 4: never three same-view pictures of one subject in a row
    out = []
    for i, line in enumerate(lines):
        s = scenes[i] if i < len(scenes) else None
        s = s if _valid(s) else _fallback(line)
        if s.get("type") == "headline":                  # never a headline that stops on a bare number ("About four")
            s = dict(s, text=with_unit(s["text"], line))
        out.append(s)
    from studio import craft, rules as _rules
    if out:
        out[0] = hook_scene(lines[0], out[0])
        if story and isinstance(ans, dict):
            out[0] = name_subject(out[0], lines[0], ans.get("subject"))
            out[0] = opening_scene(out[0], ans.get("opening"))
    if story and peak is not None and 0 < peak < len(out) and isinstance(out[peak], dict):
        out[peak] = dict(out[peak], peak=True)     # its picture gets extra takes (art.PEAK_TAKES)
    hero = None                                    # one fixed look for the main subject: new looks only
    things, world = [], ""
    if story and _art.shots_on():
        hero = _hero(ans if isinstance(ans, dict) else {})
        things = _objects(ans if isinstance(ans, dict) else {})
        world = _world(ans if isinstance(ans, dict) else {})
        things += imagined_things(lines, scenes, things)
        # a drop of water gets no fixed look: it was put in front of every picture's own words (Short 115)
        things = [(w, lk) for w, lk in things if not _art.WATER_BITS.search(f"{lk} {' '.join(sorted(w))}")]
        if hero and _art.WATER_BITS.search(str(hero[1])):
            hero = None
        said = " ".join(lines).lower()
        if hero and not any(w in said or w.rstrip("s") in said for w in hero[0]):
            hero = None                            # a subject the narration never names (test 39's observatory
            #                                        dome in every scene of a "stars from your lawn" Short)
    for i, sc in enumerate(out):                   # the picture idea survives a replaced or fixed-up scene
        src = scenes[i] if i < len(scenes) and isinstance(scenes[i], dict) else {}
        art = src.get("art")
        if art and not sc.get("art"):
            out[i] = sc = dict(sc, art=str(art)[:160])
        if isinstance(src.get("picture"), dict) and not sc.get("picture") and _art.rich_on():
            out[i] = sc = dict(sc, picture={k: " ".join(str(v).split())[:100] for k, v in src["picture"].items()
                                            if k in RICH_FIELDS and isinstance(v, str)})
        if i == 0 and story and sc.get("art"):
            out[i] = sc = dict(sc, art=hook_place(sc["art"], lines[0]))     # the Moon the hook names (twelfth)
        fq = " ".join(re.sub(r"[^A-Za-z0-9 '-]", " ", str(src.get("footage") or "")).split()[:4])
        if fq and not sc.get("footage"):
            out[i] = sc = dict(sc, footage=fq[:40])
        sc_i = _rules.said_number(lines[i], board_fields(out[i], src, lines[i], topic=lines[0]))[0]
        if 0 < i < len(lines) - 1:
            from studio import journey
            sc_i = journey.from_bars(sc_i, lines[i])
        sc_i, heard_notes = _rules.heard_only(lines[i], sc_i, " ".join(lines[:i]))
        for n in heard_notes:
            print(f"[studio] scene {i + 1}: {n}")
        out[i] = craft.not_its_rocket(real_crowd(screen_commas(_rules.spoken_scale(lines[i], sc_i)), lines[i]), lines[i])
        for words, lk in ([hero] if hero is not None and hero[1] else []) + things:
            if lk and _said(lines[i], words) and not _mentions(out[i], words) and out[i].get("art") \
                    and not out[i].get("real") and not out[i].get("away"):
                out[i]["art"] = f"{lk}, {out[i]['art']}"[:220]    # the bed the line names (eleventh directive)
        looks = [hero[1]] if hero is not None and _shows(out[i], hero[0]) and hero[1] else []
        looks += [lk for words, lk in things if _mentions(out[i], words) and lk not in looks]
        if hero is not None or things:
            out[i] = dict(out[i], look=", ".join(looks))
        if looks:
            out[i]["things"] = looks             # checked for the same model in every picture (art.harden)
        if world:
            if src.get("away") is True:
                out[i]["away"] = True            # a comparison somewhere else (a football field on Earth)
            else:
                out[i]["world"] = world
        if (out[i].get("peak") or re.search(r"\bempty\b", lines[i], re.I)) and _art.EMPTY.search(lines[i]):
            out[i]["empty"] = True               # tiny subject, vast empty space (tenth directive)
    return out


def _objects(ans):
    """[(name words, fixed look)] for the plan's other returning things (Grok's tenth directive, 2026-12-10: the
    asteroid sample's car was a different model in five shots, because only the main subject had a fixed look)."""
    out = []
    for ob in (ans.get("objects") or [])[:3] if isinstance(ans, dict) and isinstance(ans.get("objects"), list) else []:
        if not isinstance(ob, dict):
            continue
        name = " ".join(re.findall(r"[a-z0-9]+", str(ob.get("name") or "").lower()))[:30]
        look = _BESIDE.sub("", " ".join(str(ob.get("look") or "").split()))[:140]
        words = {w for w in name.split() if len(w) >= 3} - _ART_FILLER
        if words and look:
            out.append((words, look))
    return out


# Grok's fourteenth round (2026-12-12): "picture an air hallway to the Sun" became 7 s of three different office
# corridors. The image a line asks the viewer to picture keeps ONE look (its first picture idea) in every scene
# that shows it, checked like any returning thing (art.harden).
IMAGINE = re.compile(r"\b(?:picture|imagine)\s+(?:an?|the|your|one)?\s*((?:[A-Za-z'-]+\s+){0,3}?[A-Za-z'-]{3,})"
                     r"(?=\s+(?:to|of|from|that|which|with|across|in|on|at|for)\b|[,.;:!?]|$)", re.I)


IMAGINE_SKIP = {"this", "that", "these", "those", "something", "yourself", "himself", "herself", "them", "being"}


def imagined_things(lines, scenes, things=()):
    """[(name words, fixed look)] for each image a line asks the viewer to picture, unless a plan object already
    covers it. The look is the planner's picture idea for that line."""
    out, taken = [], {w for words, _ in things for w in words}
    for i, ln in enumerate(lines or []):
        m = IMAGINE.search(str(ln or ""))
        src = scenes[i] if i < len(scenes) and isinstance(scenes[i], dict) else {}
        art = " ".join(str(src.get("art") or "").split())
        if not m or not art:
            continue
        head = m.group(1).split()[-1].lower().strip("'")
        if len(head) < 4 or head in _ART_FILLER or head in taken or head in IMAGINE_SKIP:
            continue
        out.append(({head}, _BESIDE.sub("", art)[:140]))
        taken.add(head)
    return out


def _said(line, words):
    """Does the narration line name one of these things ("Your bed will go farther...")?"""
    low = str(line or "").lower()
    return any(re.search(r"\b" + re.escape(w) + r"s?\b", low) for w in words)


def _mentions(sc, words):
    """Does any picture of this scene (its art or its shots) show one of these things?"""
    arts = [str(sc.get("art") or "")] + [str(sh.get("art") or "") for sh in sc.get("shots") or []
                                         if isinstance(sh, dict)]
    low = " ".join(arts).lower()
    return any(re.search(r"\b" + re.escape(w) + r"s?\b", low) for w in words)


def _world(ans):
    """The one place every picture happens ("deep outer space, black starry sky, no ground"), or ""."""
    w = " ".join(str(ans.get("world") or "").split())[:100] if isinstance(ans, dict) else ""
    return "" if w.lower() in ("", "none", "empty", "n/a") else w


def end_on_peak_on():
    try:
        return config.general().get("end_on_peak", True) is not False
    except Exception:
        return True


def end_on_peak(scenes, raws, photos, peak):
    """Grok's fourteenth round (2026-12-12): the sun-yell sample's comment line cut away from the peak (a birthday
    cake at 14) to an unrelated close-up of the Sun, then the end card jumped back to the cake. The last scene (the
    comment ask) now keeps the peak's picture, which the end card also shows. True when it changed anything.
    Config "end_on_peak": false = the old way."""
    from studio import art, craft
    last = len(scenes) - 1
    if not end_on_peak_on() or peak is None or not 0 < peak < last or peak not in raws or last not in raws:
        return False
    if isinstance(scenes[peak], dict) and scenes[peak].get("type") == "journey":
        return False                               # the peak is a filmed diagram, so its picture was never on screen
    if (photos.get(peak) or {}).get("panels"):
        return False                               # two of a thing are the answer, not a backdrop for the next line
    if (photos.get(last) or {}).get("shows") == "craft" and (photos.get(peak) or {}).get("shows") != "craft" \
            and craft.is_probe(scenes[last]):
        return False                               # Short 124: a sunset replaced Voyager on the line about Voyager
    if back_to_the_start(scenes, photos, last):
        return False
    raws[last] = raws[peak]
    photos.pop(last, None)
    if peak in photos:
        photos[last] = dict(photos[peak])
    sc = scenes[last]
    if isinstance(sc, dict):
        art.not_its_own(sc)
        sc.pop("footage", None)                    # no stock clip in place of the peak picture
    return True


def back_to_the_start(scenes, photos, last):
    """True when the last scene has its own real photo of the everyday thing the opening showed. Short 129 (2026-12-22)
    asked how far you travel while your egg boils: the last line's photo of the egg was swapped for the peak's Earth,
    which had filled the screen for ten seconds already."""
    if (photos.get(last) or {}).get("source") != "pixabay":
        return False
    from studio import photofirst
    first, end = (photofirst.main_words((scenes[k] or {}).get("art")) for k in (0, last))
    return bool(first & end)


def right_before_end(peak, n_scenes):
    """True when the peak is the line right before the comment line. Then keeping its picture holds ONE picture
    for the whole last stretch (the lightning sample, video 91: the same plain Earth for the last ~8 s), so the
    comment line gets another part of it, closer (picfix.fix_repeats), instead of the very same frame."""
    return peak is not None and n_scenes >= 3 and peak == n_scenes - 2


def peak_line(script_row, st=None):
    """The 0-based index of the Short's peak line (the critic's "wait... what?" line, else the payoff), or None."""
    try:
        checks = json.loads(script_row["checks"] or "{}")
    except Exception:
        checks = {}
    st = st if isinstance(st, dict) else {}
    lines = [ln for ln in st.get("lines") or [] if isinstance(ln, dict)]
    vr = ((checks.get("critic") or {}).get("viral") or {}) if isinstance(checks, dict) else {}
    wow = vr.get("wow_line") if isinstance(vr, dict) else None
    if isinstance(wow, int) and 1 <= wow <= len(lines):
        return wow - 1
    return next((i for i, ln in enumerate(lines) if str(ln.get("beat") or "") == "payoff"), None)


def peak_note(i, line):
    """The planner's brief for the peak line: show the absurdity (Connor's fourth directive, 2026-12-10). The
    Saturn sample said "How much pokes out?" over a planet hovering ABOVE the water, not in it."""
    return (f"PEAK LINE {i + 1} (\"{str(line)[:120]}\") is the emotional peak: SHOW THE ABSURDITY. Its picture is the "
            "most literal, striking image of exactly what the line says, with the thing physically touching or "
            "inside the everyday object it is compared with (a whole planet sitting IN a giant bathtub, part of it "
            "sticking up out of the water; never hovering above it or beside it), seen whole, at its true size "
            "against that object. Make it the most dramatic picture of the Short, never a repeat of an earlier one.")


OPENING_NOTE = ("OPENING (scene 1): the first picture is the most dramatic thing the hook names, HAPPENING, with "
                "strong contrast and motion (a hook about lightning and a lamp opens on a lightning bolt striking "
                "the lamp, never a calm still of the lamp). When the hook asks HOW something is (how cold, hot, "
                "fast, big, deep), the picture must SHOW that quality at its true strength, not only the thing (how "
                "cold it is outside a jet: ice crystals and frost creeping over the cabin window with the wing beyond, "
                "never just a plane), and never an effect the real thing doesn't have. Say it in \"opening\" and make it scene 1's \"art\".")


def opening_scene(scene, opening):
    """Scene 1 with the hook's dramatic moment as its picture (Grok's sixth directive, 2026-12-10: the lightning
    sample opened on a calm lamp, 4/10). "opening" is also what art.fit checks the picture against, so a picture
    that leaves the dramatic thing out gets more takes."""
    op = " ".join(re.sub(r"[^A-Za-z0-9 ,'-]", " ", str(opening or "")).split())[:120]
    if not op or not isinstance(scene, dict):
        return scene
    art = str(scene.get("art") or "")
    keys = [w for w in re.findall(r"[a-z]{4,}", op.lower()) if w not in ("with", "that", "from", "into", "over")]
    new = dict(scene, opening=op)
    if not art or sum(w in art.lower() for w in keys) < max(1, -(-3 * len(keys) // 5)):    # most of it, else redone
        new["art"] = op[:160]
    return new


SCREEN_FIELDS = ("value", "right", "left", "text", "from", "to", "count_from")


def screen_commas(sc):
    """A scene with thousands separators in every number it puts on screen ("3600" -> "3,600"; years kept as they
    are). The LEGO sample (2026-12-08) showed "3600 m" and "375000"."""
    from studio import rules
    if not isinstance(sc, dict):
        return sc
    sc = dict(sc)
    label = str(sc.get("label") or "")
    for f in SCREEN_FIELDS:
        if isinstance(sc.get(f), (str, int)) and not isinstance(sc.get(f), bool):
            new = rules.commas(sc[f], label)
            if new != str(sc[f]):
                sc[f] = new
    if sc.get("label"):
        sc["label"] = rules.commas(sc["label"], label)
    items = sc.get("items")
    if isinstance(items, list):
        sc["items"] = [dict(it, **{k: rules.commas(it[k], str(it.get("label") or "")) for k in ("value", "label")
                                   if isinstance(it.get(k), (str, int)) and not isinstance(it.get(k), bool)
                                   and rules.commas(it[k], str(it.get("label") or "")) != str(it[k])})
                       if isinstance(it, dict) else rules.commas(it) if isinstance(it, str) else it for it in items]
    return sc


ALIKE = 0.6                    # this share of the same picture words (of the shorter idea) is the same picture
ALIKE_REDO = 0.5               # this share of repeated pictures in one Short sends the plan back once
_ART_FILLER = set("""a an the of in on at and with to from by its it is against near beside above below under over into
across one small tiny large big huge whole single dark bright black white grey gray lit light side upper lower part
frame space sky seen faint hard soft long edge stars starry shadows star shadow subject top third covered strewn rocky oval round shaped much larger smaller very
tiny wide close view scattered alone among empty""".split())


def _art_words(sc):
    words = re.findall(r"[a-z]{3,}", str((sc or {}).get("art") or "").lower() if isinstance(sc, dict) else "")
    return {w[:-1] if w.endswith("s") and not w.endswith("ss") else w for w in words if w not in _ART_FILLER}


def alike(scenes):
    """Scenes (0-based) whose picture idea repeats an earlier scene's: the same things, only worded differently."""
    out, seen = [], []
    for i, sc in enumerate(scenes or []):
        w = _art_words(sc)
        if not w:
            continue
        if any(len(w & p) / min(len(w), len(p)) >= ALIKE for p in seen):
            out.append(i)
        else:
            seen.append(w)
    return out


def _replan(claude, prompt, ans, scenes, same, **using):
    """One more try at a plan whose pictures repeat: (answer, scenes), whichever plan repeats less."""
    again = claude.ask_json(
        prompt + "\n\nYour last plan showed nearly the same picture for scenes "
        + ", ".join(str(i + 1) for i in same) + ":\n"
        + "\n".join(f"{i + 1}. {str(sc.get('art') or '')[:160]}" for i, sc in enumerate(scenes) if isinstance(sc, dict))
        + "\nPlan it again. Give each of those scenes the action or thing its own line is about, so no two look alike"
        + (" and each one teaches something the scene before didn't (a new way of showing the next idea)."
           if meaning_on() else "."),
        timeout=300, web=False, purpose="visual plan", **using)
    new = again.get("scenes") if isinstance(again, dict) else None
    if isinstance(new, list) and len(new) == len(scenes) and all(_valid(x) for x in new) and len(repeats(new)) < len(same):
        return again, new
    return ans, scenes


# Short 117: "a small adult in a red jacket, seen from behind" lost "behind" and kept a dangling "seen from": a "from"
# right before the word is how the thing is seen, not something beside it
_BESIDE = re.compile(r"(?<!\bfrom),?\s+\b(?:beside|next to|near|alongside|in front of|behind|orbiting|surrounded by)\b.*$",
                     re.I)


def _hero(ans):
    """(main subject words, its fixed look) from the storyboard plan, or None."""
    subj = " ".join(str(ans.get("subject") or "").split())[:60]
    look = _BESIDE.sub("", " ".join(str(ans.get("look") or "").split()))[:140]     # only the subject itself: "beside
    #                              a larger asteroid" painted two rocks into every picture (the Dimorphos sample)
    words = {w for w in re.findall(r"[a-z0-9]{4,}", subj.lower())} - {"with", "from", "that", "this", "your"}
    words = words - _ART_FILLER or words               # "small" in "a small moon" isn't what the picture is of
    return (words, look) if words else None


# ChatGPT directive 3 (Short 112, ISS sunrises, 2026-12-20, Connor's pick 1): "your eight hours of sleep" put the
# same bedroom on 11 of 20 seconds, the payoff and the end card included, and the station the hook names never
# appeared. A stand-in (a scene whose picture isn't of the main subject and names no real thing) gets at most one
# scene in a row and about a third of the Short; the payoff and the last line always show the main subject.
STANDIN_SHARE = 0.35
DEMO_TYPES = {"equation", "compare", "scale", "steps", "wave", "measure", "temperature", "orbit", "level", "count", "forces",
              "shape", "crowd", "inside", "journey"}
SUBJECT_VIEWS = ("wide shot, a new angle", "closer view, filling the frame", "seen from a different side, wide",
                 "in its real setting, wide shot")


def standin_on():
    try:
        return config.general().get("standin_limit", True) is not False
    except Exception:
        return True


def _standin_share():
    try:
        return float(config.general().get("standin_share", STANDIN_SHARE))
    except Exception:
        return STANDIN_SHARE


def _on_subject(sc, words):
    if not isinstance(sc, dict):
        return True
    if str(sc.get("type") or "") in DEMO_TYPES or str(sc.get("real") or "").strip():
        return True                                  # a diagram demonstrates it; a named real thing is evidence
    arts = " ".join([str(sc.get("art") or "")] + [str(sh.get("art") or "") for sh in sc.get("shots") or []
                                                  if isinstance(sh, dict)])
    if sky_photo(arts) or whole_body(arts) or weather(arts) or BODIES.search(arts) or STATION.search(arts):
        return True                                  # a real view of the world (Earth from orbit) isn't a stand-in
    return bool(words) and (_shows(sc, words) or _mentions(sc, words))


def _away(sc):
    """A scale comparison the planner set somewhere else on purpose (a football field on Earth): it stays, except
    on the payoff or the ending."""
    return isinstance(sc, dict) and sc.get("away") is True


def _subject_art(subject, line, topic, k):
    """Picture words that show the main subject for this line: a sky photo when the line (with the Short's subject)
    is about what the subject sees ("five sunrises" from the station), else the subject from a new view."""
    said = re.sub(r"[.!?]+", ",", f"{line or ''} ({topic or ''})")
    subject = re.sub(r"^(?:the|a|an)\s+", "", str(subject).strip(), flags=re.I)
    sky = next((name for rx, name in SKY if rx.search(said)), "")
    if sky and k % 2 == 0:                           # what the subject sees, then the subject itself: never twice
        return f"{SKY_ART[sky]}, from the {subject}"[:200]
    return f"the {subject}, {SUBJECT_VIEWS[k % len(SUBJECT_VIEWS)]}"[:200]


def _acronym(name):
    caps = [w[0] for w in re.findall(r"[A-Za-z][A-Za-z'-]*", str(name)) if w[0].isupper()]
    return "".join(caps) if len(caps) >= 2 else ""


def hook_real(scenes, hook):
    """Scene 1 shows the real craft or machine the hook names (pick 4, Short 112: "how many sunrises does the ISS
    see?" opened on a plain Earth photo; the station never appeared). The name comes from the station rule or from
    another scene's "real" (by name or its initials, "ISS"); a planet or moon is left to hook_place. Never raises."""
    try:
        if not scenes or not isinstance(scenes[0], dict) or not standin_on():
            return scenes
        first = scenes[0]
        have = str(first.get("real") or "").strip()
        if have and not BODIES.fullmatch(have.lower()):
            return scenes                            # it already shows a named real thing
        low = str(hook or "")
        name = STATION_NAME if STATION.search(low) else ""
        for sc in scenes[1:]:
            r = " ".join(str(sc.get("real") or "").split()) if isinstance(sc, dict) else ""
            if name or not r or BODIES.fullmatch(r.lower()) or weather(r) or r in SKY_ART or r.lower() in SKY_ART:
                continue
            ac = _acronym(r)
            if re.search(r"\b" + re.escape(r) + r"\b", low, re.I) or (ac and re.search(r"\b" + ac + r"\b", low)):
                name = r
        if not name:
            return scenes
        art = str(first.get("art") or "").strip()
        sc = dict(first, real=name, art=f"the {name}, {art}"[:200] if art else f"the {name} in its real setting")
        if art and not sc.get("setting"):
            sc["setting"] = art[:120]                # painted without the craft if no photo of it is found
        sc["shots"] = [dict(sh, art=f"the {name}, {sh.get('art')}"[:160]) if isinstance(sh, dict) and sh.get("art")
                       else sh for sh in first.get("shots") or []][:1] or sc.get("shots") or []
        print(f"[studio] opening: the hook names {name}, so scene 1 shows a real photo of it")
        return [sc] + list(scenes[1:])
    except Exception as e:
        print(f"(hook craft photo skipped: {str(e)[:120]})")
        return scenes


def standin_limit(scenes, lines, beats, subject, hero=None, topic=""):
    """The plan's scenes with stand-ins over the limit pointed back at the main subject (pick 1). Never raises:
    a plan it can't read comes back as it was. Config "standin_limit": false turns it off."""
    try:
        subj = " ".join(str(subject or "").split())[:60]
        if not standin_on() or not subj or not scenes:
            return scenes
        h = hero or _hero({"subject": subj})
        words = h[0] if h else None
        if not words:
            return scenes
        n = min(len(scenes), len(lines))
        size = [max(1, len(str(lines[i]).split())) for i in range(n)]
        total = float(sum(size)) or 1.0
        stand = [not _on_subject(scenes[i], words) for i in range(n)]
        fix = set()
        for i in range(n):
            beat = beats[i] if i < len(beats) else ""
            if stand[i] and i > 0 and (beat == "payoff" or i == n - 1):
                fix.add(i)                           # the answer and the ending show the subject
            elif stand[i] and i > 0 and stand[i - 1] and (i - 1) not in fix and not _away(scenes[i]):
                fix.add(i)                           # never two stand-ins in a row
        share = _standin_share()
        for i in reversed(range(1, n)):              # still over a third: the latest stand-ins go back first
            if sum(size[j] for j in range(n) if stand[j] and j not in fix) / total <= share:
                break
            if stand[i] and not _away(scenes[i]):
                fix.add(i)
        out = list(scenes)
        # Short 113 (Connor's pick 2, 2026-12-20): "Did you guess five? Comment yes or no." showed the sunrise, then a
        # second shot of a stranger on a dune: the scene counted as on the subject from its first shot. On the
        # payoff and the ending every shot shows the subject.
        ends = {i for i in range(1, n) if (beats[i] if i < len(beats) else "") == "payoff" or i == n - 1} - fix
        shot_fixed = []
        for i in sorted(ends):
            shots = scenes[i].get("shots") if isinstance(scenes[i], dict) else None
            if not isinstance(shots, list) or len(shots) < 2:
                continue
            new = [dict(sh, art=_subject_art(subj, lines[i], topic, j + 1), shows=subj[:60])
                   if isinstance(sh, dict) and not _on_subject({"art": sh.get("art")}, words) else sh
                   for j, sh in enumerate(shots)]
            if new != shots:
                out[i] = dict(scenes[i], shots=new)
                shot_fixed.append(i + 1)
        if shot_fixed:
            print(f"[studio] visual plan: scene(s) {shot_fixed} had a shot of something else; it shows {subj} now")
        if not fix:
            return out
        for k, i in enumerate(sorted(fix)):
            art = _subject_art(subj, lines[i], topic, k)
            sc = dict(out[i])
            sc["art"] = art
            sc["shots"] = [{"art": art, "camera": CAMERAS[k % 2], "shows": subj[:60]}]
            sc.pop("footage", None)
            sc.pop("away", None)
            out[i] = sc
        print(f"[studio] visual plan: scene(s) {', '.join(str(i + 1) for i in sorted(fix))} showed a stand-in "
              f"instead of {subj}; pointed back at it (stand-in limit)")
        return out
    except Exception as e:
        print(f"(stand-in limit skipped: {str(e)[:120]})")
        return scenes


_BACKDROP = re.compile(r"\b(?:near|beside|above|over|toward|towards|behind|in front of|next to|approaching|orbiting|"
                       r"passing|heading for|about to hit|hitting|against|with)\b")


def _shows(sc, words):
    """Is the main subject what this scene's picture is OF? A picture of something else with the subject in the
    background ("a probe drifting near the moon") isn't, so the probe isn't painted with the moon's looks."""
    arts = [str(sc.get("art") or "")]
    if not arts[0].strip():
        arts = [str(sh.get("art") or "") for sh in sc.get("shots") or [] if isinstance(sh, dict)]
    return any(w in _BACKDROP.split(a.lower())[0] for a in arts for w in words)


MEMORY_SHORT = re.compile(r"GB of (free |Windows )?memory|out of memory|MemoryError|CUDA out of memory", re.I)


CAMERAS = ("push-in", "pull-out", "pan-left", "pan-right", "close-up", "tilt-up")
TRANSITIONS = ("cut", "fade", "zoom")
SFX = ("whoosh", "pop", "tick", "rise", "none")
WORDS_PER_SHOT = 5.5           # about 2 seconds of narration at the channel's pace


def shots_for(line):
    n = len(str(line).split())
    return max(1, min(3, int(math.ceil(n / WORDS_PER_SHOT)) if n >= 6 else 1))


_SENT_END = re.compile(r"[.!?:;]+[\"'”’)]*$")


def sentences(line):
    """The sentences of one narrated line ("Build a tower on your desk. The bottom brick carries..." is two)."""
    out, cur = [], []
    for w in str(line or "").split():
        cur.append(w)
        if _SENT_END.search(w):
            out.append(" ".join(cur))
            cur = []
    if cur:
        out.append(" ".join(cur))
    return [x for x in out if len(x.split()) >= 2] or ([str(line).strip()] if str(line or "").strip() else [])


def sentence_marks(lines, words, starts):
    """{scene: [seconds into the scene where each later sentence of its line starts]}: a storyboard shot changes
    there, so a picture never changes subject in the middle of a sentence (the LEGO sample, 2026-12-08: "Build a
    tower on your desk" cut to towers in a desert halfway through)."""
    out = {}
    for k in range(1, len(lines)):
        if k + 1 >= len(starts):
            break
        s0, s1 = starts[k], starts[k + 1]
        idx = [i for i, w in enumerate(words) if s0 <= float(w["s"] or 0) < s1]
        out[k] = [round(float(words[j]["s"]) - s0, 3) for a, j in zip(idx, idx[1:])
                  if _SENT_END.search(str(words[a].get("w") or ""))]
    return out


def _rules_categories():
    from studio import rules
    return rules.CATEGORIES


# Grok's eleventh directive (2026-12-10): the bed sample drew a continent as a cheese-wheel disc in a crater. A
# continent, a tectonic plate or Earth's crust is shown by a real photo of Earth from space, never a made-up shape.
GROUNDED = re.compile(r"\b(continents?|tectonic plates?|continental (?:plates?|drift)|earth'?s (?:crust|shell|plates?)|"
                      r"supercontinent|pangaea|crustal plates?)\b", re.I)

WHOLE_BODY = re.compile(r"\b(?:the )?(earth|moon|sun|mars|jupiter|saturn|venus|mercury|neptune|uranus)\b[^.,;]{0,25}"
                        r"\b(?:from|in) (?:space|orbit)\b|\b(?:planet|whole|full) (earth|moon|mars|jupiter|saturn)\b"
                        r"|\b(earth|moon) as a (?:ball|sphere|globe)\b", re.I)


# Grok's thirteenth directive (2026-12-11): the lightning sample's bolts came out as screws and thorns. Weather
# that AI pictures draw badly gets a real photo (Wikimedia Commons / NASA), like whole planets do; the photo is
# still checked against the scene (OpenCLIP) and the painted picture stays when none fits.
WEATHER = [(re.compile(p, re.I), name) for p, name in (
    (r"\blightning\b|\bthunder ?bolts?\b", "lightning"),
    (r"\btornado(?:es)?\b|\btwisters?\b", "tornado"),
    (r"\bhurricanes?\b|\btyphoons?\b|\bcyclones?\b", "hurricane from space"),
    (r"\b(?:volcanic )?eruptions?\b|\berupting volcano\b|\blava fountains?\b", "volcanic eruption"),
    (r"\baurora(?:e|s)?\b|\bnorthern lights\b|\bsouthern lights\b", "aurora"),
    (r"\bwaterspouts?\b", "waterspout"),
    (r"\bhail ?stones?\b", "hailstones"))]


def weather(art):
    """The real-photo name for a weather picture ("lightning"), else ""."""
    return next((name for rx, name in WEATHER if rx.search(str(art or ""))), "")


# The lightning sample (video 91, 2026-12-16): "Satellites count about 44 flashes a second" showed a smeared AI map
# of night lights, and "the map lights up about 44 times" a plain daytime Earth photo for its last 8 seconds. What
# satellites see at night is a real NASA picture: the Earth's city lights (the Black Marble) or lightning seen from
# orbit. These win over a plain "Earth" photo, from the picture words or the spoken line. footage.SKY_PHOTOS says
# where each is looked for.
SKY = [(re.compile(p, re.I), name) for p, name in (
    (r"\b(?:lightning|thunder ?storms?|flash(?:es)?|strikes?)\b[^.]{0,80}\b(?:map|from (?:space|orbit)|orbit(?:ing)?|"
     r"satellites?|space station|globe|the (?:whole )?(?:earth|world|planet))\b|\b(?:map|from (?:space|orbit)|"
     r"satellites?|space station|globe)\b[^.]{0,80}\b(?:lightning|thunder ?storms?|flash(?:es)?)\b", "lightning from space"),
    (r"\b(?:city lights|night lights|lights at night|(?:earth|world|planet) at night|night side of (?:the )?"
     r"(?:earth|world|planet)|black marble)\b|\bmap (?:lights|glows) up\b", "Earth at night"),
    # Short 111 (ISS sunrises, Connor's pick 4, 2026-12-19): a sunrise seen from orbit is a real NASA photo (the
    # station's crews take them every day), never an AI sunrise over a smeared Earth
    (r"\b(?:sun ?rises?|sun ?sets?|dawns?|daybreak|orbital sunrise)\b[^.]{0,80}\b(?:from (?:space|orbit)|in orbit|orbit(?:s|ing)?|"
     r"space station|\biss\b|astronauts?|crew|spacecraft|cupola)\b|\b(?:from (?:space|orbit)|in orbit|space station|"
     r"\biss\b|astronauts?|cupola)\b[^.]{0,80}\b(?:sun ?rises?|sun ?sets?|dawns?|daybreak)\b", "sunrise from space"))]


SKY_ART = {"lightning from space": "lightning flashes lighting up storm clouds, seen from orbit at night",
           "Earth at night": "the Earth at night seen from orbit, city lights glowing",
           "sunrise from space": "a sunrise over the curve of the Earth seen from orbit, a thin bright band of light"}
ART_ONLY = {"sunrise from space"}     # only when the picture words say it: "the crew sees five sunrises" over a
                                     # sleeper in bed keeps its bed (Short 111)
ART_SUNRISE = re.compile(r"\b(?:sun ?rises?|sun ?sets?|dawns?|daybreak)\b", re.I)
# a picture of the space station itself: NASA's own photos of it (the picture model draws a made-up station)
STATION = re.compile(r"\b(?:international space station|space station|\biss\b)", re.I)
STATION_NAME = "International Space Station"


def sky_photo(art, line="", topic=""):
    """The real-photo name for what a satellite sees at night ("lightning from space", "Earth at night"), from the
    picture words first, then the spoken line (with the Short's subject, so "the map lights up" in a lightning
    Short is lightning, not city lights), else ""."""
    said = re.sub(r"[.!?]+", ",", f"{line or ''} ({topic or ''})") if line else ""
    for rx, name in SKY:                     # lightning first: in a lightning Short a night map is its flashes
        if rx.search(str(art or "")) or (said and name not in ART_ONLY and rx.search(said)):
            return name
        # Short 113 (2026-12-20): "a sunrise over Earth's curve" in a Short about the station never said "from
        # orbit", so all its sunrises were painted. A picture of a sunrise in a Short whose hook names the station
        # or orbit is the real thing seen from there (a bed in it still keeps its bed).
        if name in ART_ONLY and topic and ART_SUNRISE.search(str(art or "")) and \
                rx.search(re.sub(r"[.!?]+", ",", f"{art} ({topic})")):
            return name
    return ""


def whole_body(art):
    """"Earth" for a picture idea of a whole planet or moon seen from space ("Earth seen from space"), else "":
    a real NASA photo of it beats an AI one, which squashes it into an egg or draws two (the Earth sample)."""
    m = WHOLE_BODY.search(str(art or ""))
    if not m:
        return "Earth" if GROUNDED.search(str(art or "")) else ""
    name = next(g for g in m.groups() if g)
    return name.capitalize()


# Grok's ninth directive (2026-12-10): the Europa Clipper sample said "Europa Clipper passed Earth" over a picture of
# Jupiter. When a line names one planet or moon and its picture shows a different one, the picture shows the one said.
BODIES = re.compile(r"\b(earth|moon|sun|mars|jupiter|saturn|venus|mercury|neptune|uranus|pluto|europa|io|titan|"
                    r"ganymede|callisto|enceladus)\b", re.I)


def said_place(art, line):
    """The picture words with their planet or moon swapped for the one the line names, when the line names exactly
    one and the picture shows only others ("Jupiter from space" over "passed Earth" -> "Earth from space")."""
    art = str(art or "")
    said = {m.group(1).lower() for m in BODIES.finditer(str(line or ""))
            if not re.match(r"\s+[A-Z][a-z]", str(line)[m.end():])}       # "Europa Clipper" is a probe's name
    shown = [m for m in BODIES.findall(art)]
    if len(said) != 1 or not shown or said & {m.lower() for m in shown}:
        return art
    name = next(iter(said))
    return BODIES.sub(lambda m: name.capitalize() if m.group(0)[:1].isupper() else name, art)


def hook_place(art, line):
    """Grok's twelfth directive (2026-12-11): "How heavy is a 1,000-pound backpack on the Moon?" opened on a grey
    studio. When the hook names a planet or moon (not Earth) and the first picture shows none, it is set there."""
    art = str(art or "")
    said = [m.group(1) for m in BODIES.finditer(str(line or ""))
            if not re.match(r"\s+[A-Z][a-z]", str(line)[m.end():]) and m.group(1).lower() not in ("earth", "sun")]
    if not art or not said or BODIES.search(art):
        return art
    name = said[0][0].upper() + said[0][1:].lower()
    return f"{art}, on the surface of the {name}, the {name}'s landscape all around"[:220]


def board_fields(sc, src, line, topic=""):
    """The storyboard fields of one scene, checked: purpose, 1-3 shots (art, camera, shows), transition, sfx.
    Missing or odd values get a safe default, so an older plan still renders exactly as before."""
    src = src if isinstance(src, dict) else {}
    sc = dict(sc)
    sc["purpose"] = " ".join(str(src.get("purpose") or sc.get("purpose") or "").split())[:80]
    if sc.get("art"):
        sc["art"] = said_place(sc["art"], line)
    real = " ".join(str(src.get("real") or sc.get("real") or "").split())[:40] or whole_body(sc.get("art")) or \
        weather(sc.get("art"))
    sky = sky_photo(sc.get("art"), line, topic)
    if sky and (not real or BODIES.fullmatch(real.strip()) or weather(real) or real.lower() == "lightning"):
        real = sky                           # what satellites see beats a plain daytime Earth (video 91)
        if not next((rx for rx, nm in SKY if nm == sky and rx.search(str(sc.get("art") or ""))), None):
            sc["art"] = SKY_ART[sky]         # the picture words match the photo (its fit check and any painting)
    real = said_place(real, line) if real and BODIES.fullmatch(real.strip()) else real
    if not real and STATION.search(str(sc.get("art") or "")) and not sky:
        real = STATION_NAME                  # pick 4 (Short 111): the station drawn from a NASA photo, not invented
    if real:
        sc["real"] = real                    # a specific real thing: a real photo is looked for (footage.photo)
        setting = " ".join(str(src.get("setting") or sc.get("setting") or "").split())[:120]
        if setting:
            sc["setting"] = setting          # painted instead of a made-up version when no photo is found
    else:
        sc.pop("real", None)
        sc.pop("setting", None)
    shots = []
    for sh in (src.get("shots") or sc.get("shots") or [])[:3]:
        if isinstance(sh, dict) and str(sh.get("art") or "").strip():
            cam = str(sh.get("camera") or "").lower()
            shots.append({"art": said_place(" ".join(str(sh["art"]).split())[:160], line),
                          "camera": cam if cam in CAMERAS else CAMERAS[len(shots) % 2],
                          "shows": " ".join(str(sh.get("shows") or "").split())[:60],
                          **({"category": str(sh["category"]).lower()} if str(sh.get("category") or "").lower()
                             in _rules_categories() else {})})
    want = shots_for(line)
    n_sent = len(sentences(line))
    if n_sent >= 2:
        want = min(want, n_sent)                 # one picture per sentence, so none changes mid-sentence
    if shots:
        shots = shots[:max(1, want)]
        if sc.get("art"):
            shots[0]["art"] = sc["art"]                   # the scene's own picture opens it
    if shots:
        sc["shots"] = shots
    else:
        sc.pop("shots", None)
    tr = str(src.get("transition") or sc.get("transition") or "").lower()
    sc["transition"] = tr if tr in TRANSITIONS else "cut"
    fx = str(src.get("sfx") or sc.get("sfx") or "").lower()
    sc["sfx"] = fx if fx in SFX else "whoosh"          # the usual whoosh on the cut, as before storyboards
    return sc


HOOK_SCREEN_MAX = 18      # a hook up to this long is shown whole on the first frame


def hook_scene(hook, planned=None):
    """The first frame: readable in a glance. The hook's own number big on screen, else the hook itself."""
    if isinstance(planned, dict) and planned.get("type") == "number" and _valid(planned) and \
            str(planned.get("value", "")).replace(",", "") in without_names(hook).replace(",", ""):
        return planned
    sc = _fallback(hook)
    words = " ".join(str(hook or "").split()).split()
    if sc.get("type") == "headline" and 0 < len(words) <= HOOK_SCREEN_MAX:
        # Short 113 (Connor's pick 1, 2026-12-20): the first frame showed only the hook's first sentence while the
        # voice said all of it. The words on screen are the words the viewer hears.
        sc["text"] = " ".join(words)
    return sc


def name_subject(scene, hook, subject):
    """The first frame names the Short's subject when the hook doesn't (the Saturn sample, 2026-12-10: "Is there a
    planet lighter than your bathwater?" didn't say Saturn until 5 s in). A short subject ("Saturn", "the Moon")
    goes in front of the first frame's headline or number label; a long description is left out."""
    subj = " ".join(re.sub(r"[^A-Za-z0-9 '-]", " ", str(subject or "")).split())
    subj = re.sub(r"^(the|a|an)\s+", "", subj, flags=re.I)
    if not subj or len(subj.split()) > 3 or not isinstance(scene, dict):
        return scene
    low = str(hook or "").lower()
    if any(w in low for w in re.findall(r"[a-z0-9]{3,}", subj.lower())):
        return scene
    name = subj[0].upper() + subj[1:]
    if scene.get("type") == "headline" and scene.get("text"):
        return dict(scene, text=f"{name}: {scene['text']}")
    if scene.get("type") == "number":
        lab = str(scene.get("label") or "").strip()
        return dict(scene, label=f"{name}: {lab}" if lab else name)
    return scene


# ---------- drawing ----------

def _font(size, bold=True):
    from studio.toolchain import _font as f
    return f(size, bold)


def _wrap(d, text, f, width):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if cur and d.textlength(t, font=f) > width:
            lines.append(cur)
            cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


def _fit(d, text, size, width, max_lines, bold=True, floor=40):
    while True:
        f = _font(size, bold)
        lines = _wrap(d, text, f, width)
        if (len(lines) <= max_lines and all(d.textlength(ln, font=f) <= width for ln in lines)) or size <= floor:
            return f, lines[:max_lines], size
        size -= 6


def background(pal):
    from PIL import Image, ImageDraw
    y = np.linspace(0, 1, H)[:, None]
    top, bottom = np.array(_rgb(pal["background"])), np.array(_rgb(pal["panel"]))
    grad = (top * (1 - y) + bottom * y).astype("uint8")
    img = Image.fromarray(np.repeat(grad[:, None, :], W, axis=1), "RGB")
    d = ImageDraw.Draw(img)
    grid = tuple(min(255, c + 10) for c in _rgb(pal["background"]))
    for x in range(0, W, 90):
        d.line([x, 0, x, H], fill=grid, width=1)
    for yy in range(0, H, 90):
        d.line([0, yy, W, yy], fill=grid, width=1)
    return img


def _num(v):
    return float(str(v).replace(",", ""))


def _fmtnum(v):
    v = _num(v)
    if v >= 100 or v == int(v):
        return f"{v:,.0f}"
    return f"{v:,.2f}".rstrip("0").rstrip(".")


def draw_scene(scene, pal, handle="", bg=None):
    """The scene as a PIL RGB image (1080x1920). Returns (image, bounding box of what was drawn). bg: an AI
    picture to draw on (see studio/art.py) instead of the plain background."""
    from studio import rules
    from PIL import ImageDraw
    img = bg.copy() if bg is not None else background(pal)
    d = ImageDraw.Draw(img)
    text, muted, cyan, amber = _rgb(pal["text"]), _rgb(pal["muted"]), _rgb(pal["cyan"]), _rgb(pal["amber"])
    x0, x1, y0, y1 = BOX["x0"], BOX["x1"], BOX["y0"], BOX["y1"]
    width = x1 - x0
    drawn = []

    def put(xy, s, f, fill, center=True):
        w = d.textlength(s, font=f)
        x = x0 + (width - w) / 2 if center else xy[0]
        d.text((x, xy[1]), s, font=f, fill=fill)
        bb = d.textbbox((x, xy[1]), s, font=f)
        drawn.append(bb)
        return bb

    t = scene.get("type")
    if t == "number":
        f, lines, _ = _fit(d, str(scene["value"]), 230, width, 1)
        bb = put((0, y0 + 220), lines[0], f, amber)
        if scene.get("unit"):
            put((0, bb[3] + 30), str(scene["unit"])[:20], _font(80), cyan)
        if scene.get("label"):
            fl, ll, _ = _fit(d, str(scene["label"]), 60, width, 3, bold=False)
            yy = y0 + 640
            for ln in ll:
                put((0, yy), ln, fl, muted)
                yy += fl.size + 14
    elif t == "equation":
        fl, ll, _ = _fit(d, str(scene["left"]), 110, width, 2)
        yy = y0 + 160
        for ln in ll:
            bb = put((0, yy), ln, fl, text)
            yy = bb[3] + 20
        d.line([x0 + 120, yy + 30, x1 - 120, yy + 30], fill=cyan, width=6)
        fr, lr, _ = _fit(d, "= " + str(scene["right"]), 170, width, 1)
        bb = put((0, yy + 70), lr[0], fr, amber)
        if scene.get("label"):
            fb, lb, _ = _fit(d, str(scene["label"]), 56, width, 2, bold=False)
            yy = bb[3] + 60
            for ln in lb:
                put((0, yy), ln, fb, muted)
                yy += fb.size + 12
    elif t == "compare":
        items = scene["items"][:4]
        vals = [_num(i["value"]) for i in items]
        top = max(vals)
        n = len(items)
        row = (y1 - y0 - 100) / n
        fl = _font(50)
        for k, (it, v) in enumerate(zip(items, vals)):
            yy = y0 + 60 + k * row
            put((x0, yy), str(it["label"])[:28], fl, text, center=False)
            bw = max(12, (width - 10) * v / top)
            d.rounded_rectangle([x0, yy + 70, x0 + bw, yy + 70 + min(90, row - 120)], radius=14,
                                fill=amber if v == top else cyan)
            drawn.append((x0, yy + 70, x0 + bw, yy + 70 + min(90, row - 120)))
            if not it.get("hide"):
                put((x0, yy + 80 + min(90, row - 120)), f"{_fmtnum(v)} {rules.unit_for(v, scene.get('unit'))}".strip(), _font(42, False),
                    muted, center=False)
    elif t == "scale":
        items = scene["items"][:3]
        vals = [_num(i["value"]) for i in items]
        rmax = min(250, width / (2 * len(items)) - 10)
        top = max(vals)
        cx_step = width / len(items)
        cy = y0 + 380
        for k, (it, v) in enumerate(zip(items, vals)):
            r = max(6, rmax * math.sqrt(v / top))
            cx = x0 + cx_step * (k + 0.5)
            d.ellipse([cx - r, cy + rmax - 2 * r, cx + r, cy + rmax], outline=amber if v == top else cyan, width=8)
            drawn.append((cx - r, cy + rmax - 2 * r, cx + r, cy + rmax))
            for j, s in enumerate((str(it["label"])[:16], "" if it.get("hide") else f"{_fmtnum(v)} {rules.unit_for(v, scene.get('unit'))}".strip())):
                f = _font(44 if j == 0 else 40, j == 0)
                w = d.textlength(s, font=f)
                d.text((cx - w / 2, cy + rmax + 40 + j * 56), s, font=f, fill=text if j == 0 else muted)
                drawn.append(d.textbbox((cx - w / 2, cy + rmax + 40 + j * 56), s, font=f))
    elif t == "steps":
        items = [str(i) for i in scene["items"][:4]]
        cur = int(scene.get("current") or 0) if str(scene.get("current", "0")).isdigit() else 0
        yy = y0 + 80
        for k, s in enumerate(items):
            on = k == cur
            d.ellipse([x0, yy, x0 + 90, yy + 90], fill=amber if on else _rgb(pal["panel"]), outline=cyan, width=4)
            f = _font(52)
            n = str(k + 1)
            d.text((x0 + 45 - d.textlength(n, font=f) / 2, yy + 14), n, font=f, fill=_rgb(pal["background"]) if on else text)
            fs, ls, _ = _fit(d, s, 54, width - 130, 2, bold=on)
            for j, ln in enumerate(ls):
                d.text((x0 + 130, yy + 10 + j * 64), ln, font=fs, fill=text if on else muted)
                drawn.append(d.textbbox((x0 + 130, yy + 10 + j * 64), ln, font=fs))
            drawn.append((x0, yy, x0 + 90, yy + 90))
            yy += 200
    elif t == "wave":
        from studio import edit
        span = "wavelength" if str(scene.get("span") or "").lower().startswith("wave") else "gap"
        geo = edit.wave_geometry(width, edit.WAVE_PEAKS, span)
        mid, amp = y0 + 420, 150
        for sign, col in ((1, cyan), (-1, _rgb(pal["muted"]))):      # the two extremes of the standing wave
            pts = [(x0 + x, mid - sign * amp * math.sin(math.pi * x / (width / edit.WAVE_PEAKS)))
                   for x in range(0, width + 1, 6)]
            d.line(pts, fill=col, width=7)
        for x in geo["peaks"]:
            d.ellipse([x0 + x - 22, mid - amp - 22, x0 + x + 22, mid - amp + 22], fill=amber)
        ya = mid + amp + 70
        d.line([(x0 + geo["a"], ya), (x0 + geo["b"], ya)], fill=amber, width=6)
        for x in (geo["a"], geo["b"]):
            d.line([(x0 + x, ya - 24), (x0 + x, ya + 24)], fill=amber, width=6)
        drawn.append((x0, mid - amp - 22, x1, ya + 24))
        if scene.get("value"):
            put((0, ya + 40), str(scene["value"])[:16], _font(72), amber)
        if scene.get("label"):
            put((0, y0 + 80), str(scene["label"])[:40], _font(56, False), text)
    elif t == "temperature":
        from studio import edit
        ov = edit.overlay(scene) or {"frac": 0.5, "value": str(scene.get("value")), "cold": False, "low": "", "high": ""}
        tx, ty, th = x0 + 120, y0 + 160, 600
        col = cyan if ov["cold"] else amber
        d.rounded_rectangle([tx, ty, tx + 60, ty + th], radius=30, outline=text, width=5)
        lvl = th * ov["frac"]
        d.rounded_rectangle([tx + 12, ty + th - lvl, tx + 48, ty + th], radius=18, fill=col)
        d.ellipse([tx - 30, ty + th - 10, tx + 90, ty + th + 110], fill=col, outline=text, width=5)
        drawn.append((tx - 30, ty, tx + 90, ty + th + 110))
        for s_, yy in ((ov["high"], ty), (ov["low"], ty + th - 40)):
            if s_:
                d.text((tx + 90, yy), s_, font=_font(40, False), fill=muted)
        fv, _, _ = _fit(d, str(ov["value"]), 140, x1 - tx - 260, 1)
        bb = put((tx + 260, ty + 200), ov["value"], fv, col, center=False)
        if scene.get("label"):
            fl, ll, _ = _fit(d, str(scene["label"]), 50, x1 - tx - 260, 3, bold=False)
            yy = bb[3] + 30
            for ln in ll:
                put((tx + 260, yy), ln, fl, text, center=False)
                yy += fl.size + 12
    elif t == "orbit":
        # the hands-on demonstration from above, at the end of its move (Short.tsx animates it)
        from studio import edit
        ov = edit.orbit_overlay(scene)
        cx, cy, R, br = x0 + width * 0.56, y0 + 400, 250, 46
        a = math.radians(ov["a1"])
        d.ellipse([x0 + 10, cy - 34, x0 + 78, cy + 34], fill=amber)
        d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=muted, width=4)
        d.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], fill=cyan)
        bx, by = cx + R * math.cos(a), cy - R * math.sin(a)
        d.ellipse([bx - br, by - br, bx + br, by + br], fill=(43, 49, 66))
        d.pieslice([bx - br, by - br, bx + br, by + br], 90, 270, fill=(233, 236, 242))
        drawn.append((x0 + 10, cy - R - br, x1, cy + R + br))
        if ov["marker"] != "none":
            out = 1 if ov["marker"] == "far" else -1
            mx, my = bx + out * br * 0.78 * math.cos(a), by - out * br * 0.78 * math.sin(a)
            d.ellipse([mx - 13, my - 13, mx + 13, my + 13], fill=amber if ov["litEnd"] else muted)
            put((0, cy + R + 70), ov["litText"] if ov["litEnd"] else ov["darkText"], _font(54), amber if ov["litEnd"]
                else text)
        labs = ov["labels"]
        fs = _font(44, False)                    # test 36: 34 px labels read as tiny
        for s_, (lx, ly) in ((labs.get("lamp"), (x0 + 10, cy + 50)), (labs.get("you"), (cx - 90, cy + 34)),
                             (labs.get("ball"), (bx - 90, by - br - 46))):
            if s_:
                d.text((max(x0, min(lx, x1 - d.textlength(s_, font=fs))), ly), s_, font=fs, fill=text)
                drawn.append(d.textbbox((max(x0, min(lx, x1 - d.textlength(s_, font=fs))), ly), s_, font=fs))
        if labs.get("marker"):
            put((0, cy + R + 140), labs["marker"], _font(44, False), muted)
    elif t == "measure":
        ya = y0 + 470
        d.line([(x0 + 40, ya), (x1 - 40, ya)], fill=amber, width=8)
        for x in (x0 + 40, x1 - 40):
            d.line([(x, ya - 40), (x, ya + 40)], fill=amber, width=8)
        drawn.append((x0 + 40, ya - 40, x1 - 40, ya + 40))
        from studio.edit import whole_words
        f = _font(46, False)
        d.text((x0 + 40, ya + 60), whole_words(scene.get("from"), 18), font=f, fill=muted)
        drawn.append(d.textbbox((x0 + 40, ya + 60), whole_words(scene.get("from"), 18), font=f))
        to = whole_words(scene.get("to"), 18)
        d.text((x1 - 40 - d.textlength(to, font=f), ya + 60), to, font=f, fill=muted)
        put((0, ya - 200), f"{scene['value']} {scene.get('unit') or ''}".strip()[:20], _font(120), amber)
        if scene.get("label"):
            put((0, y0 + 80), str(scene["label"])[:40], _font(56, False), text)
    else:
        f, lines, _ = _fit(d, str(scene.get("text") or ""), 96, width, 5)
        yy = y0 + max(80, (y1 - y0 - len(lines) * (f.size + 20)) / 2 - 40)
        for ln in lines:
            bb = put((0, yy), ln, f, text)
            yy = bb[3] + 20
        if scene.get("label"):
            put((0, yy + 30), str(scene["label"])[:40], _font(52, False), cyan)
    if handle:
        f = _font(36, False)
        s = "@" + handle.lstrip("@")
        d.text(((W - d.textlength(s, font=f)) / 2, 150), s, font=f, fill=muted)
    if drawn:
        box = (min(b[0] for b in drawn), min(b[1] for b in drawn), max(b[2] for b in drawn), max(b[3] for b in drawn))
    else:
        box = (0, 0, 0, 0)
    return img, box


def inside_safe_area(box):
    return box[0] >= BOX["x0"] - 2 and box[2] <= BOX["x1"] + 2 and box[1] >= BOX["y0"] - 2 and box[3] <= BOX["y1"] + 2


# ---------- rendering ----------

def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _zoom(frame, z):
    import cv2
    if z <= 1.0001:
        return frame
    m = cv2.getRotationMatrix2D((W / 2, H * 0.4), 0, z)
    return cv2.warpAffine(frame, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


# ---------- the cinematic look (Connor's reference style) ----------
# A full-screen picture of the subject for every scene (slow push-in), a small counter in the top left (an
# all-caps label, a big serif number that counts, an all-caps line under it) that stays on screen and moves
# on with the story, the hook as a serif question at the top of the first scene, and one calm italic serif
# sentence at a time as the caption. The numbers and words are drawn by Jarvis, never by the image model.
HUD_X, HUD_Y = BOX["x0"] + 10, BOX["y0"] + 20
TITLE_TOP = 650                  # the hook question on the first scene (same in studio/remotion/src/Short.tsx)
TITLE_BACKING = 0.5              # the question's dark backing (opacity), same as Short.tsx
LINE_CAPTION = {"y": 0.66, "left": 80, "width": W - 80 - 150, "size": 54, "lineHeight": 1.25}
SERIF = {False: ["C:/Windows/Fonts/georgia.ttf", "/System/Library/Fonts/Supplemental/Georgia.ttf",
                 "/Library/Fonts/Georgia.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"],
         True: ["C:/Windows/Fonts/georgiai.ttf", "/System/Library/Fonts/Supplemental/Georgia Italic.ttf",
                "/Library/Fonts/Georgia Italic.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf"]}


# the bold type system (config "type_style": "bold"; "serif" is the reference look and stays the default until
# Connor approves a sample): a heavy sans-serif for the hook, counter, captions and labels, 1-2 short lines of
# caption at a time with key words and numbers in the accent colour, the payoff line as a bigger reveal
BLACK = ["C:/Windows/Fonts/ariblk.ttf", "/System/Library/Fonts/Supplemental/Arial Black.ttf",
         "/Library/Fonts/Arial Black.ttf", "C:/Windows/Fonts/arialbd.ttf",
         "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
BOLD_CAPTION = {"y": 0.66, "left": 80, "width": W - 80 - 150, "size": 66, "lineHeight": 1.15}
BOLD_WORDS = 6           # at most this many words on screen at once (1-2 lines)


def type_style():
    try:
        return "bold" if str(config.general().get("type_style", "serif")).lower() == "bold" else "serif"
    except Exception:
        return "serif"


def _black(size):
    from PIL import ImageFont
    for n in BLACK:
        if Path(n).exists():
            return ImageFont.truetype(n, size)
    return _font(size, True)


MIN_GROUP = 3            # a caption group never leaves 1-2 words on their own (when the line has words to spare)


def _even_groups(d, f, words, idx):
    """idx split into the fewest near-equal groups of at most BOLD_WORDS that fit two caption lines, each break
    moved by a word where that lands it right after punctuation (so a phrase stays together), and no group of
    only 1-2 words when the line is long enough to avoid it."""
    if not idx:
        return []
    from studio import screenplan
    least = MIN_GROUP if len(idx) >= 2 * MIN_GROUP else 1
    for strict in (True, False):
        for n in range(max(1, math.ceil(len(idx) / BOLD_WORDS)), len(idx) + 1):
            if strict and n * least > len(idx):
                break
            cuts, prev = [], 0
            for c in range(1, n):
                b = round(c * len(idx) / n)
                # upgrade 4 (Short 117: "That water weighs more" / "than 7,000 of you!"): the break goes where the
                # phrase ends (screenplan.break_cost), up to two words from the even split
                best = None
                for cand in (b, b - 1, b + 1, b - 2, b + 2):
                    ok = not strict or (cand - prev >= least and len(idx) - cand >= least * (n - c))
                    if ok and prev < cand < len(idx):
                        cost = screenplan.break_cost(words[idx[cand - 1]]["w"], words[idx[cand]]["w"]) + \
                            abs(cand - b) * 1.25
                        if best is None or cost < best[0]:
                            best = (cost, cand)
                if best:
                    b = best[1]
                b = max(prev + 1, min(b, len(idx) - (n - c)))
                # a number never ends a page away from its unit (Short 103: "air cools 6.5" / "degrees Celsius
                # per kilometer climbed."): the number moves to the next page, with its unit
                if b - 1 > prev and re.search(r"\d[%°]?$", words[idx[b - 1]]["w"]):
                    b -= 1
                cuts.append(b)
                prev = b
            bounds = [0] + cuts + [len(idx)]
            groups = [idx[a:b] for a, b in zip(bounds, bounds[1:]) if b > a]
            if strict and any(len(g) < least for g in groups):
                continue
            if all(len(g) <= BOLD_WORDS + 1 and
                   len(_wrap(d, " ".join(words[j]["w"] for j in g), f, BOLD_CAPTION["width"])) <= 2 for g in groups):
                return groups
    return [[i] for i in idx]


def phrase_marks(lines, words, starts):
    """{scene: [seconds into the scene where each later caption phrase starts]}, so storyboard shots can cut
    exactly when the caption changes (never in the middle of a phrase)."""
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    f = _black(BOLD_CAPTION["size"])
    out = {}
    for k in range(1, len(lines)):
        s0, s1 = starts[k], starts[k + 1]
        idx = [i for i, w in enumerate(words) if s0 <= float(w["s"] or 0) < s1]
        groups = _even_groups(d, f, words, idx)
        out[k] = [round(float(words[g[0]]["s"]) - s0, 3) for g in groups[1:]]
    return out


def _bold_caption_props(lines, words, starts, beats=None):
    """Short bold caption pages: each line's words in groups of at most BOLD_WORDS that fit two lines, timed to
    the voice, breaking after punctuation where it can. "hi" marks numbers and key words (accent colour);
    "reveal" marks the payoff line. Returns (pages, caption boxes for the safe-area check)."""
    from PIL import Image, ImageDraw
    from clipper import captions
    d = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    f = _black(BOLD_CAPTION["size"])
    keys = captions.pick_keywords(words, [], every=5)
    beats = beats or []
    pages, boxes = [], []
    for k in range(len(lines)):
        s0, s1 = starts[k], starts[k + 1]
        idx = [i for i, w in enumerate(words) if s0 <= float(w["s"] or 0) < s1 or
               (k == len(lines) - 1 and float(w["s"] or 0) >= s0)]
        if k == 0:                       # the hook is already on screen as the title: shown, but not as a caption
            pages.append({"s": s0, "e": s1, "text": "", "words": idx})
            continue
        groups = _even_groups(d, f, words, idx)
        for g_n, g in enumerate(groups):
            a = s0 if g_n == 0 else float(words[g[0]]["s"])
            b = float(words[groups[g_n + 1][0]]["s"]) if g_n + 1 < len(groups) else s1
            text = " ".join(words[j]["w"] for j in g)
            pages.append({"s": round(a, 3), "e": round(b, 3), "words": g, "text": text,
                          "hi": [n for n, j in enumerate(g) if j in keys or re.search(r"\d", words[j]["w"])],
                          **({"reveal": True} if k < len(beats) and beats[k] == "payoff" else {})})
            n = len(_wrap(d, text, f, BOLD_CAPTION["width"]))
            h = int(n * BOLD_CAPTION["size"] * BOLD_CAPTION["lineHeight"] * (1.12 if pages[-1].get("reveal") else 1))
            boxes.append((BOLD_CAPTION["left"], int(BOLD_CAPTION["y"] * H - h / 2), BOLD_CAPTION["width"], h))
    return pages, boxes


TITLE_SKIP = {"the", "a", "an", "of", "in", "on", "at", "to", "for", "and", "or", "your", "you", "this", "that", "is",
              "are", "how", "what", "why", "when", "every", "one", "it", "its", "with", "from", "by", "just", "per",
              "short", "shorts", "during", "before", "after", "than", "more", "less", "about", "while", "there", "here",
              "can", "do", "does", "will", "would", "could", "really", "so", "still", "all", "much", "many", "most",
              "be", "was", "were", "has", "have", "into", "out", "up", "down", "over", "under", "we", "our", "my"}


def _stem(w):
    w = w.lower()
    for suf in ("ing", "es", "s", "ed"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[:-len(suf)]
    return w


def title_misses(title, said):
    """The words of a title that the script never says (the lightning re-make, video 93, was titled "1,100
    Lightning Flashes in One Reheat", a word from an earlier draft). Numbers count by their digits."""
    have = {_stem(w) for w in re.findall(r"[a-z]+", str(said).lower())}
    have_nums = set(re.findall(r"\d+", str(said).replace(",", "")))
    out = [w for w in re.findall(r"[A-Za-z]+", str(title)) if w.lower() not in TITLE_SKIP and _stem(w) not in have]
    out += [n for n in re.findall(r"\d+", str(title).replace(",", "")) if n not in have_nums]
    return out


def fitting_titles(titles, said):
    """The titles whose every word the script says, in order; when none fits, the closest ones first."""
    titles = list(titles or [])
    ok = [x for x in titles if not title_misses(x, said)]
    return ok or sorted(titles, key=lambda x: len(title_misses(x, said)))


CAPTION_LEAD = 0.3       # a caption that comes up this close before the cut is the new line's own (captions lead by 0.12 s)
TEXT_WAIT_MAX = 0.5      # share of a scene its card/header may wait for the last line's caption to go


def text_wait(pages, start, end):
    """Seconds into a scene before its card, counter and header come in: while a caption page that began before
    the cut is still up (the lightning sample, video 91: the "44 x 25" card came in under "This Short runs 25
    seconds," and read as two captions at once), else 0. Never more than half the scene. The new line's own first
    caption is up just before the cut and doesn't count: Short 109's cards all waited 1-1.8 s for it."""
    for pg in pages or []:
        if pg.get("text") and float(pg["s"]) < start - CAPTION_LEAD and start < float(pg["e"]):
            return round(min(float(pg["e"]) - start, TEXT_WAIT_MAX * max(0.0, end - start)), 3)
    return 0


END_CARD_DIM = 0.45      # was 0.18: the classic end card read as a black last second (videos 82-84)


def end_card_frame(base, card, pal):
    """The classic renderer's end card: the frame darkened, the answer's number big in amber and the CTA under it
    (the same layout as Short.tsx's EndCardBox). base: a BGR frame; returns a BGR frame."""
    import cv2
    from PIL import Image, ImageDraw
    dark = (base.astype(np.float32) * END_CARD_DIM).astype(np.uint8)   # the picture stays visible (13th)
    img = Image.fromarray(cv2.cvtColor(dark, cv2.COLOR_BGR2RGB))
    d = ImageDraw.Draw(img)
    y = int(card.get("top") or 560)
    if card.get("sub"):
        f, ls, _ = _fit(d, str(card["sub"]), 150, 900, 1)
        for ln in ls:
            d.text(((W - d.textlength(ln, font=f)) / 2, y), ln, font=f, fill=_rgb(pal["amber"]))
            y += int(f.size * 1.1)
        y += 40
    f, ls, size = _fit(d, card["text"], 66, 900, 4)
    for ln in ls:
        d.text(((W - d.textlength(ln, font=f)) / 2, y), ln, font=f, fill=(255, 255, 255))
        y += int(size * 1.2)
    return cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR)


def _core_pages(pages, card):
    """Captions slightly ahead of the words, and gone when the end card comes in (Connor's core rules)."""
    from studio import rules
    out = rules.lead_pages(pages)
    if card:
        for p in out:
            p["e"] = round(min(float(p["e"]), card["start"]), 3)
    return out


def _serif(size, italic=False):
    from PIL import ImageFont
    for n in SERIF[italic]:
        if Path(n).exists():
            return ImageFont.truetype(n, size)
    return _font(size, False)


def _split_num(v):
    """("2,970 t") -> (2970.0, decimals, "t") or None when there's no number to count."""
    m = re.match(r"^\s*([-+]?\d[\d,]*(?:\.\d+)?)\s*(.*)$", str(v))
    if not m:
        return None
    n = m.group(1).replace(",", "")
    return float(n), (len(n.split(".")[1]) if "." in n else 0), m.group(2).strip()


# Weekly failure review (2026-12-20): a carried counter read as a leftover ("44 times" over the next line in Short 91,
# "over 40 years" over Short 107's caption), so a scene with no number of its own now shows none (was 1).
CARRY_SCENES = 0          # a counter stays up over this many following scenes that have no number of their own


def _year_like(value, parts, label=""):
    """True for a date such as 1947 or 2023 (a whole number from 1000 to 2100 with no comma and no unit other than a
    year word), which must appear as it is, never count up."""
    num, dec, unit = parts
    if dec or not 1000 <= num <= 2100 or "," in str(value):
        return False
    return not unit or unit.lower() in ("ad", "ce", "bc", "bce") or "YEAR" in str(label).upper()


def _art_mod():
    from studio import art
    return art


def art_size():
    return _art_mod().gen_size()


def no_double_numbers(hud_list, ovs):
    """The counter list with no counter on a scene whose diagram card already shows the number (Short 19 showed
    "5,924 s" in the counter and again on the equation card below it). The hook keeps its counter."""
    out = list(hud_list)
    for k in (ovs or {}):
        if 0 < k < len(out):
            out[k] = None
    return out


def hook_header(hud_list, hook):
    """The opening's counter dropped when the hook title on screen already says it (the lightning re-make, video
    93: "YOU WAIT / 25 seconds" sat right above "You wait 25 seconds. How many...")."""
    h = hud_list[0] if hud_list else None
    if not isinstance(h, dict):
        return hud_list
    def toks(x):
        x = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", str(x).lower().replace(",", ""))
        return re.sub(r"[^a-z0-9.]+", " ", x).split()
    said = " " + " ".join(toks(hook)) + " "
    words = toks(f"{h.get('label', '')} {h.get('value', '')}")
    if words and all(f" {w} " in said or f" {w.rstrip('s')} " in said for w in words):
        return [None] + list(hud_list[1:])
    return hud_list


def _toks(x):
    x = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", str(x).lower().replace(",", ""))
    return re.sub(r"[^a-z0-9.]+", " ", x).split()


def _echoes(text, line):
    said = " " + " ".join(_toks(line)) + " "
    words = _toks(text)
    return bool(words) and all(f" {w} " in said or f" {w.rstrip('s')} " in said for w in words)


IDEA_LABEL_WORDS = 4


def no_echo_labels(hud_list, lines, scenes=None):
    """The header's label dropped (its number stays) on a scene whose caption already says every word of it: the
    final review called "28 BILLION SWITCHES" over a caption saying the same thing duplicate text (Shorts 94, 101,
    weekly failure review 2026-12-20). The hook is left to hook_header.
    Short 117 (2026-12-20): "Say you weigh 150 pounds." left "150 lb" with no label at all (its label "YOU" was
    dropped), a number about nothing. A number left bare is labelled with what the scene is about (its planned
    "idea", "your weight") when that is short and the caption doesn't already say it."""
    out = list(hud_list or [])
    for k in range(1, min(len(out), len(lines or []))):
        h = out[k]
        if not isinstance(h, dict) or h.get("carried"):
            continue
        if h.get("label") and _echoes(h["label"], lines[k]):
            h = out[k] = dict(h, label="")
        if not h.get("label") and "num" in h and scenes and k < len(scenes) and isinstance(scenes[k], dict):
            idea = " ".join(str(scenes[k].get("idea") or "").split())
            if idea and len(idea.split()) <= IDEA_LABEL_WORDS and not _echoes(idea, lines[k]):
                out[k] = dict(h, label=phrase_label(idea, IDEA_LABEL_WORDS).upper())
    return out


FRACTION_WORDS = {"half", "quarter", "third", "tenth", "hundredth", "thousandth", "millionth"}


def with_unit(text, line):
    """text ending on a bare number ("About four", "ABOUT 4") gets the unit the line says right after that number
    ("About four inches"): Short 110's header "About four" had no unit and read as unfinished."""
    t = " ".join(str(text or "").split())
    words = t.split()
    if not words:
        return t
    from studio import compare
    last = words[-1].strip(",.").lower()
    if not (re.fullmatch(r"\d[\d,]*(?:\.\d+)?", last) or last in compare.WORDS or last in FRACTION_WORDS):
        return t
    # Short 116: the label said "Half" where the voice said "half a gram": a fraction keeps its "a"/"of a"
    m = re.search(rf"(?<![\w.]){re.escape(last)}\s+((?:(?:of\s+)?an?\s+)?)([A-Za-z%°][\w/%°-]*)", str(line or ""), re.I)
    unit = real_unit(m.group(2)) if m else ""
    if not unit:
        return t
    link = " ".join(m.group(1).split()).lower()
    if link and last not in FRACTION_WORDS:
        return t                                   # "four a day" is not "four days"
    joined = f"{link} {unit}".strip()
    joined = joined.upper() if t.isupper() else joined
    return f"{t} {joined}"


def huds(scenes, lines=None):
    """The counter for every scene: {"label", "value", "sub"} plus "num"/"from"/"dec"/"unit" when the value
    is a number. "from" equals "num" (the number appears as itself) unless the scene names an earlier, already
    shown number to count on from ("count_from"). A scene without a number keeps the last counter, like the
    reference."""
    from studio import rules
    out, last, held, heard_before = [], None, 0, []
    for sc in scenes:
        t, h = sc.get("type"), None
        if t == "number":
            h = {"label": sc.get("label") or "", "value": f"{sc['value']} {sc.get('unit') or ''}".strip()}
            h["value"] = rules.commas(h["value"], h["label"])
        elif t == "equation":
            h = {"label": sc.get("left") or "", "value": rules.commas(sc["right"]), "sub": sc.get("label") or ""}
        elif t in ("compare", "scale") and [i for i in sc.get("items") or [] if not i.get("hide")]:
            # only a value the voice says (rules.heard_only hides the rest: the Rhode Island sample, 2026-12-10)
            top = max((i for i in sc["items"] if not i.get("hide")), key=lambda i: _num(i["value"]))
            h = {"label": str(top.get("label") or ""), "value": f"{top['value']} {sc.get('unit') or ''}".strip()}
            h["value"] = rules.commas(h["value"], h["label"])
        if h and lines is not None and len(out) < len(lines) and not re.search(r"\d", h["value"]):
            h["value"] = with_unit(h["value"], lines[len(out)])      # "About four" -> "About four inches"
        if h:
            # "kg per cubic metre (standard atmosphere)" ran off the screen beside its number (Short 58)
            h["value"] = re.sub(r"\s*\([^)]*\)", "", h["value"]).strip() or h["value"]
            h["label"] = phrase_label(h["label"], 6).upper()      # a whole phrase, never "... CAN" (13th)
            h["sub"] = phrase_label(h.get("sub") or "", 6).upper()
            parts = _split_num(h["value"])
            if parts:
                # Connor's Video 35 audit: a science number lands as itself, with its unit, and holds. Counting up
                # from 0 put "15.68 days", "23.43 days" and "27.57 days" on screen before 29.53, values that
                # look like results but mean nothing. A count runs only from a start the storyboard names
                # ("count_from") that is itself a number the viewer already heard.
                start = _split_num(sc.get("count_from")) if sc.get("count_from") not in (None, "") else None
                ok_start = start and start[2] in ("", parts[2]) and start[0] < parts[0] and \
                    any(abs(start[0] - x) <= 1e-9 * max(1, abs(x)) for x in heard_before)
                h.update(num=parts[0], dec=min(parts[1], 2), unit=parts[2],
                         **{"from": start[0] if ok_start else parts[0]})
                heard_before.append(parts[0])
            last = h
            out.append(dict(h))
            held = 0
            continue
        # a scene without a number keeps the last counter for one scene, standing still; after that it's stale.
        # Never over a line that says a different number (the lightning sample, 2026-12-10: "100 joules" stayed
        # up while the voice said "a billion joules"), nor over a scene whose own number was taken off.
        held += 1
        k = len(out)
        other = False
        if lines is not None and k < len(lines) and last and "num" in last:
            said = rules.heard(lines[k])
            other = bool(said) and not rules.is_heard(last["num"], said)
        out.append(dict(last, **({"from": last["num"]} if "num" in last else {}), carried=True)
                   if last and held <= CARRY_SCENES and not other and not sc.get("no_carry") else None)
    if out and out[0]:
        out[0]["from"] = out[0].get("num", 0.0)          # the first frame already shows the hook's number
    return out


# The Iteration 2 upgrade (2026-12-17): "avoid tiny secondary text" and "the final answer should be one of the largest
# and clearest elements". Short 103's counter labels were 34-40 px and its answer the same size as every other number.
HUD_LABEL, HUD_SUB = 44, 40


def answer_size(value):
    """The payoff's answer, drawn big: 150 px for a short value ("-70 °F"), smaller for a long one."""
    n = len(str(value or ""))
    return 150 if n <= 8 else 120 if n <= 12 else 96


def answer_card(hud_list, beats, lines=None):
    """The payoff line's own number becomes the answer card: drawn big (answer_size), with the word that says what kind
    of number it is ("71.5 °C colder"), and held through the whole payoff line (no 2.5 s fade).
    Short 117: a count compared with "more than" keeps the number whole ("7,000 of you", never "7,000 of you more"):
    its label, right above it, says "MORE THAN" (lines: the spoken lines, to tell which way round it was said)."""
    from studio import rules
    out = list(hud_list or [])
    k = next((i for i, b in enumerate(beats or []) if b == "payoff"), None)
    if k is None or not 0 < k < len(out) or not isinstance(out[k], dict) or out[k].get("carried"):
        return out
    h = dict(out[k], answer=True)
    line = (lines or [])[k] if lines and k < len(lines) else ""
    rel = rules.relative_answer(h.get("value") or "", h.get("label") or "", line)
    m = rules.THAN.match(rel)
    if m and rel.lower().endswith(str(h.get("value") or "").lower()):
        lab = str(h.get("label") or "")
        h["label"] = f"{m.group(1)} than".upper() if lab.isupper() or not lab else \
            re.match(r"^\s*\w+\s+than\b", lab, re.I).group(0).strip()           # "MORE THAN, IN WATER WEIGHT" -> "MORE THAN"
    else:
        h["value"] = rel
    h.pop("holdFor", None)
    out[k] = h
    return out


SMALL_NUMBERS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)}
THING_ANSWER = re.compile(r"^(?:(?:just |only )?(?:about|around|nearly|almost|roughly|over|under) )?(?:just |only )?"
                          r"(an?|\d[\d,]*|" + "|".join(SMALL_NUMBERS) + r") ([a-z][a-z'-]*(?: [a-z][a-z'-]*)?)"
                          r"(?: (?:lighter|heavier|gone|lost|missing))?[.!]?$", re.I)


def answer_things(scenes, lines, beats):
    """(payoff scene, "2", "Great Pyramids") when the payoff's answer is a number of things and its line says it, else None."""
    k = next((i for i, b in enumerate(beats or []) if b == "payoff"), None)
    if not k or k >= min(len(scenes), len(lines or [])) or not isinstance(scenes[k], dict):
        return None
    sc = scenes[k]
    if sc.get("type") == "number" and sc.get("unit"):
        n, unit = str(sc.get("value") or "").strip(), str(sc["unit"]).strip()
        words = [n] + [w for w, i in SMALL_NUMBERS.items() if str(i) == n]
        line = f" {re.sub(r'[^a-z0-9, ]+', ' ', lines[k].lower())} "
        return (k, n, unit) if any(f" {w} {unit.lower()} " in line for w in words) else None
    if sc.get("type") != "headline":
        return None
    m = THING_ANSWER.match(" ".join(str(sc.get("text") or "").split()))
    if not m or f" {m.group(1)} {m.group(2)} ".lower() not in f" {re.sub(r'[^A-Za-z0-9, ]+', ' ', lines[k])} ".lower().replace(", ", " "):
        return None
    w = m.group(1).lower()
    return k, "1" if w in ("a", "an") else str(SMALL_NUMBERS.get(w, m.group(1))), m.group(2)


def thing_answer(scenes, lines, beats):
    """An answer that is a number of things ("About one pyramid") becomes the payoff's number card, "1 pyramid", drawn as
    big as any other answer. As a headline it was only read in the caption (Short 127: "the answer doesn't stand out").
    Only when the line says it. Changes the scene in place."""
    got = answer_things(scenes, lines, beats)
    if got and scenes[got[0]].get("type") == "headline":
        scenes[got[0]].update(type="number", value=got[1], unit=got[2], label=str(scenes[got[0]].get("label") or ""))
    return scenes


def counters(scenes, lines, script_lines, eng, core_look):
    """The counter each scene really shows in the cinematic look (None: none): huds() after every rule that takes one
    away or changes it."""
    from studio import edit, rules
    scenes = thing_answer(scenes, lines, edit.beats_of(script_lines, len(scenes)))
    out = huds(scenes, lines)
    if out and lines:
        out = hook_header(out, lines[0])
        out = no_echo_labels(out, lines, scenes)
    if out and eng["edit"] == "lively" and _art_mod().shots_on():
        out = no_double_numbers(out, edit.overlays(scenes, "hud"))
    if out:
        out = payoff_number(out, scenes, lines, edit.beats_of(script_lines, len(scenes)))
    if out and core_look:
        out = rules.hud_hold(out)                           # big numbers held 2-2.5 s, then they step aside
    if out:                                                 # the payoff's answer: the biggest thing on screen
        out = answer_card(out, edit.beats_of(script_lines, len(scenes)), lines)
    return out


def payoff_number(hud_list, scenes, lines, beats):
    """Weekly failure review, 2026-12-27 (fix 1): a payoff line that says a number ("about 3.5 years") gets that number
    as its counter, so answer_card draws it big, even when the payoff scene was planned as a headline or a picture with
    no number of its own. Shorts 114, 127, 131 and 132 showed the answer only in the caption. A payoff whose diagram
    already shows the answer (edit.answer_overlay) is left alone."""
    from studio import edit
    out = list(hud_list or [])
    k = next((i for i, b in enumerate(beats or []) if b == "payoff"), None)
    if k is None or not 0 < k < len(out) or out[k] is not None or k >= len(lines or []) or k >= len(scenes or []):
        return out
    try:
        if k in edit.overlays(scenes, "hud"):
            return out
    except Exception:
        pass
    fb = _fallback(lines[k])
    if fb.get("type") != "number":
        return out
    h = huds([fb], [lines[k]])[0]
    if h:
        out[k] = h
    return out


def short_by(end):
    """Seconds to hold the last frame longer so the Short reaches the shortest length QA allows (15 s, plus a little
    margin), or 0. Only for a Short a hair short (up to MAX_PAD): a truly short script still fails as it should."""
    from studio import rules
    want = max(15.0, float(rules.seconds()[0])) + 0.25
    gap = want - float(end)
    return round(gap, 3) if 0 < gap <= MAX_PAD else 0.0


MAX_PAD = 1.0


def draw_cinematic(bg, hud, pal, title="", bold=False):
    """A cinematic scene still: the picture, the counter (final value) and, on the hook, the question.
    Returns (PIL image, bounding box of what was drawn)."""
    from PIL import ImageDraw
    img = bg.copy()
    d = ImageDraw.Draw(img)
    white, soft = (255, 255, 255), (235, 240, 248)
    drawn = []

    def put(xy, text, f, fill, shadow=True):
        if shadow:
            for dx, dy in ((0, 3), (2, 2), (-2, 2)):
                d.text((xy[0] + dx, xy[1] + dy), text, font=f, fill=(0, 0, 0))
        d.text(xy, text, font=f, fill=fill)
        drawn.append(d.textbbox(xy, text, font=f))
        return drawn[-1]

    y = HUD_Y
    if hud:
        width = BOX["x1"] - HUD_X
        if hud.get("label"):
            f, ls, _ = _fit(d, hud["label"], HUD_LABEL, width, 1)
            y = put((HUD_X, y), ls[0], f, soft)[3] + 10
        big = _black if bold else _serif
        f = big(answer_size(hud["value"]) if hud.get("answer") else 84 if bold else 88)
        while d.textlength(hud["value"], font=f) > width and f.size > 50:
            f = big(f.size - 6)
        y = put((HUD_X, y), hud["value"], f, white if not hud.get("answer") else (255, 214, 64))[3] + 12
        if hud.get("sub"):
            f, ls, _ = _fit(d, hud["sub"], HUD_SUB, width, 1, bold=True)
            y = put((HUD_X, y), ls[0], f, soft)[3]
    if title:
        f = _black(68) if bold else _serif(66)
        ls = _wrap(d, title, f, BOX["x1"] - BOX["x0"] - 20)[:3]
        yy = max(y + 40, TITLE_TOP)
        # a soft dark backing behind the question, so it reads on any picture (same as Short.tsx); Video 35's
        # title sat straight on a busy, glitchy photo
        from PIL import Image as _I
        h_ = sum((d.textbbox((0, 0), ln, font=f)[3] + 12) for ln in ls)
        shade = _I.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(shade).rounded_rectangle([70, yy - 24, 70 + 870, yy + h_ + 24], radius=30,
                                                fill=(4, 7, 16, int(255 * TITLE_BACKING)))
        img = _I.alpha_composite(img.convert("RGBA"), shade).convert("RGB")
        d = ImageDraw.Draw(img)
        for ln in ls:
            x = BOX["x0"] + (BOX["x1"] - BOX["x0"] - d.textlength(ln, font=f)) / 2
            yy = put((x, yy), ln, f, white)[3] + 12
    box = [min(b[0] for b in drawn), min(b[1] for b in drawn), max(b[2] for b in drawn),
           max(b[3] for b in drawn)] if drawn else [BOX["x0"], BOX["y0"], BOX["x0"] + 1, BOX["y0"] + 1]
    return img, box


def _line_caption_props(lines, words, starts):
    """One italic sentence at a time: the narrated line's own text while it's spoken (every word of it is
    counted as shown). Also the caption boxes for the safe-area check."""
    from PIL import Image, ImageDraw
    d = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    f = _serif(LINE_CAPTION["size"], True)
    pages, boxes = [], []
    for k, text in enumerate(lines):
        s0, s1 = starts[k], starts[k + 1]
        idx = [i for i, w in enumerate(words) if s0 <= float(w["s"] or 0) < s1 or (k == len(lines) - 1 and float(w["s"] or 0) >= s0)]
        n = len(_wrap(d, text, f, LINE_CAPTION["width"]))
        h = int(n * LINE_CAPTION["size"] * LINE_CAPTION["lineHeight"])
        # the hook is already on screen as the title, so its words aren't repeated as a caption
        pages.append({"s": s0, "e": s1, "text": "" if k == 0 else text, "words": idx})
        if k:
            boxes.append((LINE_CAPTION["left"], int(LINE_CAPTION["y"] * H - h / 2), LINE_CAPTION["width"], h))
    return pages, boxes


ANIMATED = ("number", "equation", "compare", "scale", "steps", "headline")


def _manim_clips(scenes, starts, folder, pal, handle, bg, bgs=None):
    """{scene index: {"video", "hold", "seconds"}} from Manim, for every scene but the hook (whose first
    frame must already show its number). Scenes Manim couldn't make keep their still picture. bgs: the
    scenes' own AI pictures ({index: path}), else the plain background for all."""
    from studio import engines
    bgs = bgs or {}
    jobs_ = [{"spec": sc, "out": str(folder / f"manim_{i + 1:02d}.mp4"), "seconds": starts[i + 1] - starts[i],
              **({"background": str(bgs[i])} if i in bgs else {})}
             for i, sc in enumerate(scenes) if i > 0 and sc.get("type") in ANIMATED]
    if not jobs_:
        return {}, "no scenes to animate"
    with engines.heavy("Manim animations"):
        ans = engines.run("manim", "manim_worker", {
            "scenes": jobs_, "palette": pal, "background": str(bg), "handle": handle, "box": BOX,
            "W": W, "H": H, "fps": FPS, "font": "Arial"})
    out = {}
    for j, c in zip(jobs_, ans.get("clips") or []):
        if c.get("ok") and Path(c["out"]).exists() and Path(c.get("hold", "")).exists():
            k = int(Path(c["out"]).stem.split("_")[1]) - 1
            out[k] = {"video": c["out"], "hold": c["hold"], "seconds": float(c.get("seconds") or 1.5)}
    return out, f"{len(out)} of {len(jobs_)} scenes animated"


class _Clip:
    """Reads one Manim clip frame by frame as the timeline moves forward (one clip open at a time, so
    memory stays flat on an 8 GB Mac)."""

    def __init__(self):
        self.k, self.cap, self.n, self.last = None, None, -1, None

    def frame(self, k, path, i):
        import cv2
        if k != self.k:
            if self.cap:
                self.cap.release()
            self.k, self.cap, self.n, self.last = k, cv2.VideoCapture(path), -1, None
        while self.n < i:
            ok, fr = self.cap.read()
            if not ok:
                break
            self.n += 1
            self.last = fr
        return self.last

    def close(self):
        if self.cap:
            self.cap.release()


def _caption_props(words, pal):
    """Caption pages for Remotion, grouped exactly like the classic captions."""
    from clipper import captions
    brand = {"color": pal["cyan"], "highlight": pal["amber"]}
    stl = captions.resolve("highlight", {"brand": brand}, {"y": CAPTION_Y})
    stl["y"] = CAPTION_Y
    left = captions.SAFE["left"]
    width = W - captions.SAFE["left"] - captions.SAFE["right"]
    pages = captions.pages(words, stl, width)
    keys = sorted(captions.pick_keywords(words, []))
    size, lines = 80, 2
    boxes = [(left, int(CAPTION_Y * H - size * lines * 0.62), width, int(size * lines * 1.24)) for _ in pages]
    return {"pages": [{"s": p["s"], "e": p["e"], "words": p["words"]} for p in pages], "keywords": keys,
            "caption": {"y": CAPTION_Y, "left": left, "width": width, "size": size, "maxLines": lines}}, boxes


MOVE_WORKERS = 3          # camera moves drawn at once (the processor has 8 threads; the card encodes up to 5 streams)


SHOT_CUT = 0.12          # a new shot fades in over this many seconds


def footage_mod_photos_on():
    from studio import footage
    return footage.photos_on()


def footage_ready():
    from studio import footage
    return footage.ready()


PHOTO_FLOOR = 0.20       # a NASA photo scoring under this (OpenCLIP, vs its scene's planned picture) isn't used: the
                         # wrong ones scored 0.04-0.20 (a control room for "Dimorphos", an F-15 for "Electron"), the
                         # right ones 0.22-0.27


def _spare_photos(scenes, cands, fits, folder, seen):
    """{scene: (framed photo, info)} from the runners-up of each photo the picture check turned down (ChatGPT
    directive 3, pick 3: Short 112's brightest sunrise was refused and the orbital ones behind it never tried).
    Never raises."""
    from studio import art, photofirst, space
    out = {}
    for k in [k for k in cands if k not in fits]:
        for n, spare in enumerate((cands[k][1].get("others") or [])[:footage_spares()]):
            try:
                path = Path(str(spare.get("path") or ""))
                if not path.exists() or spare.get("id") in seen:
                    continue
                framed = Path(folder) / f"framed_{k + 1:02d}_{spare.get('id')}_hd.png"
                frame = {}
                art.framed_photo(path, framed, info=frame, whole=bool(k > 0 and art.ROUND.search(str(scenes[k]["real"]))),
                                 thing=photofirst.crop_thing(scenes[k]["real"]))
                space.sun_colours(framed, scenes[k]["real"])
                info = dict({x: v for x, v in spare.items() if x not in ("path", "others")}, frame=frame)
                if _photos_that_fit(scenes, {k: (framed, info)}):
                    out[k] = (framed, info)
                    seen.add(spare.get("id"))
                    print(f"[studio] scene {k + 1}: the best photo didn't show it; runner-up {n + 2} did")
                    break
            except Exception as e:
                print(f"(spare photo for scene {k + 1} skipped: {str(e)[:100]})")
    return out


def footage_spares():
    from studio import footage
    return footage.PHOTO_SPARES


def _false_colour(scene, cand):
    """A Sun or warm planet shown in colours nobody sees (Shorts 118 and 124: NASA's deep-blue ultraviolet Sun), going
    by the thing's name or the Sun in the photo's title."""
    from studio import space
    try:
        name = str(scene.get("real") or "") if isinstance(scene, dict) else ""
        body = space.body_word(name) if space.is_body(name) else ""
        if not body and re.search(r"\b(sun|solar disk)\b", str((cand[1] or {}).get("title") or ""), re.I):
            body = "sun"
        return bool(body) and not space.natural(cand[0], body)
    except Exception:
        return False


def _photos_that_fit(scenes, cands):
    """The NASA photos OpenCLIP says show their scene; all of them when it can't run. Never a blue ultraviolet Sun, and
    a picture already checked to show the scene's spacecraft (studio/craft.py) isn't judged twice."""
    from studio import art
    cands = {k: c for k, c in cands.items() if not _false_colour(scenes[k], c)}
    sure = {k: c for k, c in cands.items() if (c[1] or {}).get("shows") == "craft"}
    cands = {k: c for k, c in cands.items() if k not in sure}
    if not cands or not art.fit_on():
        return {**cands, **sure}
    ks = sorted(cands)
    # Short 118: with rich picture descriptions on, a real photo was compared with ~300 characters of setting ("drifting
    # beyond Neptune, deep black space, the Sun a tiny dot") and Voyager 1 and the Sun were both turned down. The floor
    # was measured against the short "art" line, so a real photo is judged by its name and that short line, best of two
    names = [f"a photo of {scenes[k]['real']}" for k in ks]
    shorts = [short_subject(scenes[k]) or scenes[k]["real"] for k in ks]
    try:
        sims = art.clip_scores([cands[k][0] for k in ks], names + shorts)
    except Exception:
        return {**cands, **sure}
    floor = art._cfg_num("photo_fit_floor", PHOTO_FLOOR)
    n_ = len(ks)

    def best(n):
        row = sims[n] if n < len(sims) else []
        got = [float(row[j]) for j in (n, n_ + n) if j < len(row)]
        return max(got) if got else 0.0
    return {**{k: cands[k] for n, k in enumerate(ks) if best(n) >= floor}, **sure}


def short_subject(scene):
    """The planner's short "art" line (5-12 words), never the rich description: the OpenCLIP floors for photos and
    stock clips were measured against it (Short 118)."""
    return " ".join(str(scene.get("art") or "").split())[:160] if isinstance(scene, dict) else ""


def _same_craft(scene, name):
    """True when a scene's picture shows the real machine another scene has a photo of: its name, or a spacecraft
    word ("probe", "spacecraft") when the name is a spacecraft's."""
    from studio import art
    words = " ".join(str(scene.get(f) or "") for f in ("art", "look")) if isinstance(scene, dict) else ""
    if not words or art.ROUND.search(str(name)):
        return False
    if str(name).lower() in words.lower():
        return True
    return bool(art.CRAFT.search(words))


def reuse_photos(scenes, raws, got, broken, video_id=None, lines=(), look="diagram"):
    """Grok's ninth directive (2026-12-10): the Europa Clipper sample opened on NASA's real photo of the probe, then
    painted it as a winged, bird-like blob at the peak. A scene whose painted machine is still broken after every
    take gets the real photo another scene already found for that machine. With "photo_guide" on (Connor's pick
    2026-12-11) it first gets a new picture that follows that photo's outlines, so the photo isn't shown twice.
    Returns the scenes changed."""
    from studio import art
    done = []
    for k in sorted(broken or ()):
        if k in got or k not in raws or not isinstance(scenes[k], dict):
            continue
        for j, info in sorted(got.items()):
            name = scenes[j].get("real") if isinstance(scenes[j], dict) else ""
            if name and _same_craft(scenes[k], name) and video_id is not None:
                shaped = art.guided(video_id, k, scenes[k], lines[k] if k < len(lines) else "", raws[j], look)
                if shaped:
                    raws[k] = shaped
                    done.append(k + 1)
                    break
            if name and _same_craft(scenes[k], name):
                got[k] = dict(info, painted=raws[k], reused_from=j + 1)
                raws[k] = raws[j]
                if isinstance(scenes[k].get("shots"), list) and len(scenes[k]["shots"]) > 1:
                    scenes[k]["shots"] = scenes[k]["shots"][:1]
                done.append(k + 1)
                break
    return done


FRAME_TRIES = 3          # photos of one thing tried for a scene when the one found can't be framed


def _framed_next(sc, name, folder, k, used, whole=False):
    """(framed photo, info) of the named thing for scene k, or (None, why). A photo that can't be framed is followed by
    the next one of the same thing (the second make of Short 124 gave up after the first). used (a set) gets the ids."""
    from studio import art, craft, photofirst, space
    why = ""
    for _ in range(FRAME_TRIES):
        path, info = craft.photo(sc, name, folder, used=used, opening=k == 0)
        if not path or info["id"] in used:
            break
        used.add(info["id"])
        out, frame = Path(folder) / f"framed_{k + 1:02d}_{info['id']}_hd.png", {}
        try:
            art.framed_photo(path, out, info=frame, whole=whole, scan=info.get("shows") != "craft",
                             thing=photofirst.crop_thing(name))
            space.sun_colours(out, name)
            return out, dict(info, frame=frame)
        except Exception as e:
            why = f" ({str(e)[:60]})" if isinstance(e, ValueError) else ""
    return None, why


def _real_photos(video_id, scenes, raws, used, broken=None, lines=(), look="diagram"):
    """Swaps in a real NASA photo (whole, framed) for every scene whose storyboard names a specific real thing,
    so an AI picture never stands in for it. {scene: photo info}. Scenes without a photo that shows the thing keep
    their picture; a swapped scene's own picture is kept in its info ("painted") in case the photo is thrown out."""
    from studio import art, engines
    folder = engines.outputs_dir("videos", str(video_id), "photos")
    cands, got, missing, seen = {}, {}, [], set()
    for k, sc in enumerate(scenes):
        name = sc.get("real") if isinstance(sc, dict) else None
        if not name or k not in raws:
            continue
        # full 1080x1920, refused when it has missing-data lines; a whole planet or Sun is shown whole on black
        # space, except on the first frame, which must never open on an empty dark half (Video 35)
        out, info = _framed_next(sc, name, folder, k, seen, whole=bool(k > 0 and art.ROUND.search(str(name))))
        if not out:
            missing.append(name + info)
            continue
        cands[k] = (out, info)
    fits = _photos_that_fit(scenes, cands)
    fits.update(_spare_photos(scenes, cands, fits, folder, seen))
    missing += [f"{scenes[k]['real']} (the photo didn't show it)" for k in cands if k not in fits]
    for k, (out, info) in fits.items():
        got[k] = dict({x: v for x, v in info.items() if x != "others"}, painted=raws[k])
        raws[k] = out
        sc = scenes[k]
        if isinstance(sc.get("shots"), list) and len(sc["shots"]) > 1:
            sc["shots"] = sc["shots"][:1]              # no AI shots of a real thing: the photo holds the scene
    again = reuse_photos(scenes, raws, got, broken, video_id=video_id, lines=lines, look=look)
    if got or missing:
        used["photos"] = (f"NASA photos: {len(got)} scene(s)" if got else "NASA photos: none") + \
            (f" (reused for broken scene(s) {again})" if again else "") + \
            (f"; none found for {', '.join(sorted(set(missing)))[:120]}" if missing else "")
    return got


def _stock_stills(scenes, which, folder):
    """{scene: (picture, info)}: a frame of a free stock clip for scenes whose picture was thrown out, cropped to
    fill the screen and kept only when OpenCLIP says it shows the scene. A scene about the Short's own main subject
    (a fixed "look") is left out: a similar thing would be the wrong thing (Short 19). Never raises."""
    import cv2
    from PIL import Image, ImageOps
    from studio import footage, screentext
    got, seen = [], {}
    for k in which:
        sc = scenes[k] if k < len(scenes) and isinstance(scenes[k], dict) else {}
        query = str(sc.get("footage") or "").strip()
        if not query or sc.get("look") or _pinned(sc):
            continue
        try:
            src, info = footage.fetch(query, STOCK_SECONDS, used=set(seen))
            if not src and " " in query:                 # "airplane climbing" finds nothing, "airplane" does; the
                query = query.rsplit(" ", 1)[0]          # picture check below still has to say it shows the scene
                src, info = footage.fetch(query, STOCK_SECONDS, used=set(seen))
            if not src:
                continue
            n = seen[info["id"]] = seen.get(info["id"], 0) + 1      # the same clip again: a later moment of it
            at = min(float(info.get("skip") or 0) + 1.5 * n, max(0.0, float(info.get("duration") or 0) - 0.5))
            cap = cv2.VideoCapture(str(src))
            cap.set(cv2.CAP_PROP_POS_MSEC, at * 1000)
            ok, fr = cap.read()
            cap.release()
            if not ok:
                continue
            im = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
            out = Path(folder) / f"stock_{k + 1:02d}_hd.png"
            ImageOps.fit(im, (W, H), Image.LANCZOS).save(out)
            if screentext.mode() != "off" and screentext.available() and screentext.lettering(out):
                continue                                 # a caption burned into the clip (Short 119)
            keep = round(min(1.0, (W / H) / (im.width / im.height)), 3)
            got.append((k, out, dict(info, still=True, title=query, query=query,
                                     frame={"kind": "picture", "size": [im.width, im.height], "fill": 1.0,
                                            "kept": keep})))
        except Exception:
            continue
    return {k: (p, info) for k, p, info in _stills_fit(scenes, got)}


PINNED = ("measure", "journey")    # drawings whose labels name what is behind their two ends ("Sun" ... "Earth"): a stock clip
                         # shows whatever it shows there (Short 119's put "Sun" on the Earth and "Earth" on the Sun)
CLIP_TRIES = 3           # clips tried for one scene before it keeps its picture


def _pinned(scene):
    return isinstance(scene, dict) and scene.get("type") in PINNED


STOCK_SECONDS = 4.0      # a stock clip at least this long is looked for, so the scene can play it too


def _stills_fit(scenes, got):
    """The stock pictures OpenCLIP says show their scene (the same bar as the moving clips, FOOTAGE_FLOOR)."""
    from studio import art
    if not got or not art.fit_on():
        return got
    try:
        sims = art.clip_scores([p for _, p, _ in got],
                               [f"{scenes[k].get('footage')}. {short_subject(scenes[k]) or art.subject(scenes[k], '')}"[:300] for k, _, _ in got])
    except Exception:
        return got
    floor = art._cfg_num("footage_fit_floor", FOOTAGE_FLOOR)
    return [g for n, g in enumerate(got) if float(sims[n][n]) >= floor]


NO_CLAUDE = False       # set by `sample --style`: a re-render in another picture style asks Claude nothing


class StillsWait(jobs.QuotaWait):
    """The pictures of a real Short can't be judged yet: Claude's limit is reached."""


def _wait_for_claude(video_id, e):
    """Raises StillsWait for a real Short, whose render then starts again (its pictures are kept) when Claude is back.
    Short 122 (2026-12-21) hit the plan's 5-hour limit here, went on unchecked and showed a thick lock of hair for "as
    thin as a hair". A test render goes on as before: somebody is waiting for it, and it is held anyway."""
    v = db.video(video_id)
    if not v or v["state"] != "rendering" or db.get("test_pause"):
        return
    db.set_video(video_id, meta=json.dumps(dict(json.loads(v["meta"] or "{}"), stills_wait=True)))
    raise StillsWait(f"the pictures wait for Claude's check: {str(e)[:160]}", getattr(e, "until", None))


def _stills_check(video_id, scenes, lines, raws, photos, folder, used, meta, look="diagram", stock=False,
                  first_light=None, only=None):
    """The pictures are judged before anything is drawn on them (config stills_check, on by default). A picture
    with a major problem is replaced: by a free stock clip's picture (stock: this Short may use footage), else (for a
    NASA photo) by the picture painted for the scene before the photo took its place, else by a repaint, and only
    then by a plain background (Connor, 2026-12-04: Short 58 had 4 of 7 scenes empty). Its extra AI shots are dropped. No Claude call beyond the check itself.
    only: judge just these scenes (a redo round: the others already passed the review)."""
    from studio import art, finalreview
    if NO_CLAUDE:
        used["stills"] = "skipped (a style re-render makes no Claude calls)"
        return
    from studio import picfix
    from studio import openphoto
    peak = picfix.peak_scene(video_id, len(scenes))
    n, second = len(scenes), openphoto.second(photos) if only is None or 0 in only else None
    look_at = raws if only is None else {k: raws[k] for k in raws if k in only}
    from studio import panels
    said, real = panels.said(lines, photos), photos
    if second:                                    # the opening's second photo is judged with the rest, as one more scene
        look_at, real = {**look_at, n: second[0]}, {**photos, n: second[1]}
        said = (said + [""] * n)[:n] + [lines[0] if lines else ""]
    try:
        res = finalreview.stills_check(video_id, look_at, said, real, peak=peak)
    except jobs.QuotaWait as e:
        _wait_for_claude(video_id, e)
        used["stills"] = f"not checked ({str(e)[:160]})"
        return
    except Exception as e:                        # (the after-render review still runs)
        used["stills"] = f"not checked ({str(e)[:160]})"
        return
    if res is None:
        return
    if second and res["bad"].pop(n, None):
        openphoto.drop(photos)
        used["opening_second"] = "turned down by the stills check"
    bad, how = sorted(res["bad"]), {}
    asked = _asked_for(video_id, scenes, bad, res.get("instead"), raws, photos, how, folder)
    clips = _stock_stills(scenes, [k for k in bad if k not in how and k not in asked], folder) if stock and bad else {}
    painted = {k: photos[k]["painted"] for k in bad if k not in clips and k not in how and k not in asked and (photos.get(k) or {}).get("painted")
               and not Path(photos[k]["painted"]).name.startswith("plain_")}
    left = [k for k in bad if k not in clips and k not in painted and k not in how and k < len(scenes)]
    no_ref = {k for k in left if picfix.BROKEN.search(str(res["bad"].get(k) or ""))}
    fresh, why = art.repaint(video_id, scenes, lines, left, look, first_light=first_light,
                             no_ref=no_ref, **({"as_is": asked} if asked else {})) if left else ({}, "")
    for k in bad:
        if k in how:                                             # already the real photo the check asked for
            continue
        photos.pop(k, None)
        if k in clips:
            raws[k], photos[k] = clips[k]
            scenes[k]["footage"] = photos[k]["query"]            # the search that worked, so the scene plays its clip
            how[k] = "stock"
        elif k in painted:
            raws[k], how[k] = painted[k], "its painted picture"
        elif k in fresh:
            raws[k], how[k] = fresh[k], "repainted"
        if k < len(scenes):
            art.not_its_own(scenes[k])
    # never a plain background while any good picture exists (Grok's thirteenth directive, 2026-12-11)
    left = [k for k in bad if k not in how]
    _stand_ins(scenes, raws, photos, left, how, folder, video_id=video_id)
    # Connor's pick 3 (2026-12-18): the swapped-in pictures are looked at once more BEFORE the render. Short 109's
    # four broken jets were swapped for repaints that came out broken too, and only the after-render review saw it,
    # costing a 15-30 minute redraw round. One more call, only when something was swapped in.
    again = {}
    redo = {k: raws[k] for k in bad if how.get(k) in ("stock", "its painted picture", "repainted", ASKED_PHOTO) and k in raws}
    if redo and recheck_on():
        try:
            res2 = finalreview.stills_check(video_id, redo, lines, photos, peak=peak, name="stills_recheck")
        except jobs.QuotaWait as e:               # Short 131's glitched asteroid was a repaint nobody looked at
            _wait_for_claude(video_id, e)
            res2 = None
            used["stills_recheck"] = f"not checked ({str(e)[:120]})"
        except Exception as e:
            res2 = None
            used["stills_recheck"] = f"not checked ({str(e)[:120]})"
        for k, issue in sorted(((res2 or {}).get("bad") or {}).items()):
            if photos.pop(k, None) is not None and how.get(k) == "stock" and isinstance(scenes[k], dict):
                scenes[k].pop("footage", None)            # its stock clip failed too: the scene shows a picture
            got = _photo_instead(video_id, scenes, k, raws, photos, folder)
            if got:
                how[k] = again[k] = "a real photo (the repaint failed the re-check)"
                continue
            raws.pop(k, None)
            _stand_ins(scenes, raws, photos, [k], how, folder, avoid=set((res2 or {}).get("bad") or {}),
                       video_id=video_id)
            again[k] = how[k] = how.get(k, "plain") + " (the repaint failed the re-check)"
        if res2 is not None:
            used["stills_recheck"] = ("re-check: " + (", ".join(f"scene {k + 1} -> {v}" for k, v in sorted(again.items()))
                                                     if again else f"{len(redo)} swapped picture(s) all fine"))
    meta["stills_check"] = {"problems": res["problems"], "replaced": [k + 1 for k in bad],
                            "with": {str(k + 1): how[k] for k in bad}, "rechecked": [k + 1 for k in sorted(redo)]
                            if redo and recheck_on() else [], "recheck_failed": [k + 1 for k in sorted(again)]}
    used["stills"] = ("stills check: " + ("replaced scene(s) " + ", ".join(f"{k + 1} ({how[k]})" for k in bad)
                                          if res["bad"] else "no major problems") + (f" ({why})" if why else "") +
                      (f", {len(res['problems'])} note(s)" if res["problems"] else ""))


ASKED_PHOTO = "the real photo the check asked for"


def _asked_for(video_id, scenes, bad, want, raws, photos, how, folder):
    """Follows the picture check's "instead" (studio/director.py) for the scenes it turned down: a named real photo goes
    in at once (noted in `how`); a description to paint becomes the scene's picture. Returns the scenes to paint word
    for word. A photo that isn't found leaves the scene to the usual replacements. Never raises."""
    paint = set()
    for k in bad:
        w = (want or {}).get(k)
        if not isinstance(w, dict) or k >= len(scenes) or not isinstance(scenes[k], dict):
            continue
        if w.get("real"):
            if _named_photo(video_id, scenes, k, w["real"], raws, photos):
                how[k] = ASKED_PHOTO
        elif w.get("paint"):
            sc = scenes[k]
            sc["art"] = w["paint"]
            for old in ("picture", "real", "setting", "footage"):    # they describe the picture that was turned down
                sc.pop(old, None)
            if isinstance(sc.get("shots"), list) and sc["shots"] and isinstance(sc["shots"][0], dict):
                sc["shots"] = [dict(sc["shots"][0], art=w["paint"])]
            paint.add(k)
    return paint


def _named_photo(video_id, scenes, k, name, raws, photos):
    """True when a real photo of this named thing went into scene k (OpenCLIP says it shows it). Never raises."""
    try:
        from studio import art, engines, footage
        if not footage.photos_on():
            return False
        pf = engines.outputs_dir("videos", str(video_id), "photos")
        used = {str(v.get("id")) for v in photos.values() if isinstance(v, dict)}
        out, info = _framed_next(scenes[k], name, pf, k, used, whole=bool(k > 0 and art.ROUND.search(str(name))))
        if not out:
            return False
        sc = dict(scenes[k], real=name, art=name)
        sc.pop("picture", None)
        if k not in _photos_that_fit({k: sc}, {k: (out, info)}):
            return False
        if isinstance(sc.get("shots"), list):
            sc["shots"] = sc["shots"][:1]
        sc.pop("footage", None)
        painted = (photos.get(k) or {}).get("painted") or raws.get(k)
        scenes[k] = sc
        photos[k] = dict({x: v for x, v in info.items() if x != "others"}, painted=painted)
        raws[k] = out
        return True
    except Exception:
        return False


def recheck_on():
    """Config "stills_recheck" (on): swapped-in pictures get a second look before the render (pick 3)."""
    try:
        from studio import config
        return config.general().get("stills_recheck", True) is not False
    except Exception:
        return True


STANDIN_LENDS = 1         # Short 114: how many other scenes one good picture may fill in for


def _lent_already(scenes, raws, photos, good):
    """{scene: how many other scenes show its picture already}. Every call used to start from none, so the one good photo
    of the Sun went into scene after scene (the re-made Short 85, 2026-12-22, showed it behind nearly every line)."""
    def same(j, k):
        if str(raws[j]) == str(raws[k]):
            return True
        a, b = photos.get(j), photos.get(k)
        if isinstance(a, dict) and isinstance(b, dict) and a.get("id") and a.get("id") == b.get("id"):
            return True
        sc = scenes[k] if k < len(scenes) and isinstance(scenes[k], dict) else {}
        return sc.get("lent_from") == j and Path(str(raws[k])).name.startswith("standin_")
    return {j: sum(1 for k in raws if k != j and same(j, k)) for j in good}


def _stand_ins(scenes, raws, photos, which, how, folder, avoid=(), video_id=None):
    """Each scene in which gets a real photo of its own thing when one fits, else the picture of a good nearby scene
    (shown closer), never a plain background while any good picture exists. avoid: scenes whose own pictures aren't
    good either.
    Short 114 (raindrop, Connor's pick 1, 2026-12-20): the stills check threw out four hand pictures and all four
    became the one surviving palm, shown closer. Now one good picture fills in for at most STANDIN_LENDS other
    scenes (config "standin_lends"), a real photo is looked for first, and the opening only borrows a picture when
    nothing else is left. Short 118: the opening's own picture is lent to a later scene only when it is the last
    good picture left, so a launch photo isn't copied into scenes about the far-away probe."""
    from studio import art, crops, space
    good = crops.least_cropped({j: raws[j] for j in raws if j not in which and j not in set(avoid or ())})
    try:
        lends_max = int(config.general().get("standin_lends", STANDIN_LENDS))
    except Exception:
        lends_max = STANDIN_LENDS
    lent = _lent_already(scenes, raws, photos, good)
    for k in sorted(which, key=lambda k: (k != 0, k)):      # the opening first: it gets the first real photo
        if video_id is not None and _photo_instead(video_id, scenes, k, raws, photos, folder, any_thing=True):
            how[k] = "a real photo of its own thing"
            continue
        free = {j: p for j, p in good.items() if lent.get(j, 0) < lends_max}
        if k > 0 and len(free) > 1:          # Short 118: the opening's launch smoke stood in for Voyager twice
            free.pop(0, None)
        pool = free if free else good                         # nothing left to lend: as before, never plain
        pool = art.lendable(scenes, {**pool, **({0: good[0]} if 0 in good else {})}, k)
        src = art.stand_in_index(scenes, pool, k)
        src = art.nearest(pool, k) if src is None else src
        if src is None:
            raws[k], how[k] = art.plain(folder / f"plain_{k + 1:02d}.png"), "plain"
            continue
        if (photos.get(src) or {}).get("shows") == "craft" and video_id is not None:
            got, info = space.in_place_of_craft(video_id, scenes, k, folder)
            if got:
                raws[k], photos[k], how[k] = got, info, "a real picture of the Sun or planet it names"
                continue
        lent[src] = lent.get(src, 0) + 1
        if src in photos:                         # a real photo keeps its credit, shown as itself
            raws[k], photos[k], how[k] = raws[src], dict(photos[src]), "a nearby scene's photo"
        else:
            raws[k] = art.reframe(raws[src], folder / f"standin_{k + 1:02d}.png", k)
            how[k] = "a nearby scene's picture, shown closer"
            if k < len(scenes) and isinstance(scenes[k], dict):
                scenes[k]["lent_from"] = src
        if not free:
            how[k] += " (every good picture already lent)"


EVERYDAY_FLOOR = 0.26    # an everyday photo is one of millions, so it must show its scene better than a NASA photo has to
#                          (PHOTO_FLOOR): on the PC the right ones scored 0.26-0.36, a misty field for "heavy rain" 0.21 and
#                          a child's legs for "an old dog asleep" 0.23


EVERYDAY_OFF_MIDDLE = 0.02   # a crop off a wide photo's middle must beat the middle by this: the side crops won narrowly while
#                              cutting the thing itself in half (a dog, a honey jar, a guitar; 12-scene check, 2026-12-22)


def _everyday_photo(sc, k, folder, used):
    """(framed photo, info) of the Pixabay photo that shows the scene best, or None when none shows it well enough or the
    picture check can't run (then nothing says the photo is right). Upright photos first, since they fit a Short whole;
    a wide one, cropped where it shows the scene best, only when no upright one will do. One picture check a round."""
    from studio import art, photofirst
    if not art.fit_on():
        return None
    floor = art._cfg_num("everyday_photo_floor", EVERYDAY_FLOOR)
    seen = set()
    for upright in (True, False):
        tries, used = [], set(used) | seen
        for _q, path, info in photofirst.everyday(sc.get("art"), folder, used, upright=upright):
            seen.add(info["id"])
            for side in ((0.5,) if upright else (0.5, 0.2, 0.8)):
                out, frame = Path(folder) / f"framed_{k + 1:02d}_{info['id']}_{round(side * 100)}_hd.png", {}
                try:
                    art.framed_photo(path, out, info=frame, side=side)
                except Exception:                     # a photo that can't be framed
                    break
                tries.append((out, dict(info, frame=frame), 0.0 if side == 0.5 else EVERYDAY_OFF_MIDDLE))
                if float(frame.get("kept") or 0) > art.CROP_KEEP:      # nearly all of it is in the frame: one crop is enough
                    break
        if not tries:
            continue
        try:
            sims = [float(r[0]) for r in art.clip_scores([t[0] for t in tries], [short_subject(sc)])]
        except Exception:
            return None
        best = max(range(len(tries)), key=lambda n: sims[n] - tries[n][2])
        ok = sims[best] - tries[best][2] >= floor
        print(f"[studio] scene {k + 1}: best of {len(tries)} {'upright' if upright else 'wide'} everyday photo crops scored "
              f"{sims[best]:.3f}{'' if ok else ', not used'}")
        if ok:
            return tries[best][:2]
    return None


def _photo_instead(video_id, scenes, k, raws, photos, folder, any_thing=False):
    """A real photo for scene k when its picture is about a thing photofirst knows (a jet, a mountain) and OpenCLIP
    says the photo shows the scene. any_thing: else a Wikimedia Commons photo of the picture's main thing ("hand
    catching raindrops"), still only when OpenCLIP says it shows the scene. True when one went in. Never raises."""
    try:
        from studio import art, craft, engines, footage, photofirst
        sc = scenes[k] if k < len(scenes) and isinstance(scenes[k], dict) else {}
        key = photofirst.thing_of(sc.get("art") or "")
        named = str(sc.get("real") or "").strip()
        if key in photofirst.SCENERY and named and not photofirst.is_generic(named):
            key = ""                              # its own thing has a name: the place around it isn't its picture (Short 127)
        probe = any_thing and craft.is_probe(sc)         # Short 124: the Sun stood in for Voyager
        if not footage.photos_on() or not (key or any_thing):
            return False
        pf = engines.outputs_dir("videos", str(video_id), "photos")
        used_ids = {str(v.get("id")) for v in photos.values() if isinstance(v, dict)}
        if probe:
            out, info = _framed_next(sc, sc["real"], pf, k, used_ids)
            if not out or k not in _photos_that_fit({k: sc}, {k: (out, info)}):
                return False
            photos[k], raws[k] = dict(info, painted=raws.get(k)), out
            if isinstance(sc.get("shots"), list):
                sc["shots"] = sc["shots"][:1]
            return True
        if any_thing and not key:                        # an egg in a saucepan: Pixabay knows it, Commons' titles don't
            hit = _everyday_photo(sc, k, pf, used_ids) if photofirst.on() else None
            if hit:
                photos[k], raws[k] = dict(hit[1], painted=raws.get(k)), hit[0]
                if isinstance(sc.get("shots"), list):
                    sc["shots"] = sc["shots"][:1]
                return True
        if key:
            path, info = photofirst.find(key, pf, used=used_ids)
        else:
            key = art.main_thing(sc.get("art") or "")
            if not key or not footage.commons_on():
                return False
            path, info = footage.commons_photo(key, pf, used=used_ids)
        if not path:
            print(f"[studio] scene {k + 1}: no real photo of \"{key}\" ({str(info)[:200]})")
            return False
        out = pf / f"framed_{k + 1:02d}_{info['id']}_hd.png"
        frame = {}
        art.framed_photo(path, out, info=frame, thing=photofirst.crop_thing(key))
        if k not in _photos_that_fit({k: dict(sc, real=sc.get("real") or key)}, {k: (out, info)}):
            return False
        photos[k] = dict(info, frame=frame, painted=raws.get(k))
        raws[k] = out
        if isinstance(sc.get("shots"), list):
            sc["shots"] = sc["shots"][:1]
        return True
    except Exception:
        return False


SNAP = 0.8               # a shot cut moves up to this far to land where the caption phrase changes


def shot_times(span, n, marks=None, sentences=None):
    """Where each of n shots starts inside a scene of span seconds: equal parts (the first at 0), each cut moved to
    the nearest caption phrase start within SNAP seconds (marks), keeping every shot at least 1 s long.
    sentences: where each later sentence of the line starts; when there are enough of them, the shots change
    exactly there (one picture per sentence, never a new subject mid-sentence)."""
    ok = [m for m in sentences or [] if m >= 1.0 and span - m >= 1.0]
    if n > 1 and len(ok) >= n - 1:
        at, prev = [0.0], 0.0
        for j in range(1, n):
            left = n - 1 - j                       # cuts still needed after this one
            pick = [m for m in ok if m - prev >= 1.0 and len([x for x in ok if x > m]) >= left]
            if not pick:
                break
            prev = min(pick, key=lambda m: abs(m - span * j / n))
            at.append(round(prev, 3))
        if len(at) == n:
            return at
    at = [round(span * j / n, 3) for j in range(n)]
    for j in range(1, n):
        near = [m for m in marks or [] if abs(m - at[j]) <= SNAP and m - at[j - 1] >= 1.0 and
                (j + 1 >= n or at[j + 1] - m >= 1.0) and span - m >= 1.0]
        if near:
            at[j] = round(min(near, key=lambda m: abs(m - at[j])), 3)
    return at


LONG_SHOT = 4.0          # a scene longer than this (seconds) with one picture gets a second, closer shot


def _camera_mode():
    """The Remotion camera: "calm", "lively" or "brisk" (the lively camera at twice the speed)."""
    from studio import motion
    m = motion.camera_mode()
    return "brisk" if m == "lively" and motion.brisk() else m


MOTION_PACK_EVERY = 2.0      # Iteration 2 upgrade: "meaningful visual changes approximately every 1-2 seconds"


def long_shot_on():
    try:
        return config.general().get("long_shot_split", True) is not False
    except Exception:
        return True


def _depth_moves(raws, enh, starts, folder, pal, used, scenes=None, shot_raws=None, shot_enh=None, marks=None,
                 sents=None, counter=None):
    """{scene: {"video", "kind", "shots"?}}: a camera move through each picture that has a depth map
    (studio/motion.py). A scene with extra storyboard shots gets a move per shot, each over its part of the scene,
    with the storyboard's camera; "shots" lists [{"at", "video"}] for the 2nd and 3rd.
    counter: the scenes that show a counter (None: shade all of them for one)."""
    from concurrent.futures import ThreadPoolExecutor
    from studio import art, motion
    scenes, shot_raws, shot_enh = scenes or [], shot_raws or {}, shot_enh or {}
    out, errs = {}, []
    todo = [(k, rp) for k, rp in sorted(raws.items()) if enh.get(k, {}).get("depth") and k + 1 < len(starts)]
    plan = {}                                   # scene -> [(shot, raw, enh, camera, seconds, at)]
    for k, rp in todo:
        sc = scenes[k] if k < len(scenes) and isinstance(scenes[k], dict) else {}
        shots = sc.get("shots") or []
        extra = [j for j in range(1, len(shots)) if (k, j) in shot_raws and shot_enh.get((k, j), {}).get("depth")]
        span = starts[k + 1] - starts[k]
        if not extra and span > LONG_SHOT and long_shot_on():
            # ChatGPT's quality directive, fix 3 (Connor, 2026-12-12): no picture sits on screen for over ~4 s while
            # the story moves on (the sun-yell sample's hallway). A long scene gets a second, closer shot of its picture.
            got = art.closer(rp, enh[k], folder, k)
            if got:
                shot_raws, shot_enh = dict(shot_raws), dict(shot_enh)
                shot_raws[(k, 1)], shot_enh[(k, 1)] = got
                shots = [shots[0] if shots else {}, {"camera": None, "shows": "closer"}]
                extra = [1]
        n = 1 + len(extra)
        at = shot_times(span, n, (marks or {}).get(k), (sents or {}).get(k))
        cams = [shots[0].get("camera") if shots else None] + [shots[j].get("camera") for j in extra]
        parts = [(0, rp, enh[k], cams[0])] + [(j, shot_raws[(k, j)], shot_enh[(k, j)], cams[m + 1])
                                              for m, j in enumerate(extra)]
        plan[k] = [(j, r, e, cam, (at[m + 1] if m + 1 < n else span) - at[m] + (FADE + 0.1 if m + 1 == n else SHOT_CUT),
                    at[m]) for m, (j, r, e, cam) in enumerate(parts)]

    def one(k, j, rp, e, cam, seconds):
        _shaded, img, shade = art.prepare(rp, pal, "hud", hd=e.get("hd"), parts=True,
                                          counter=counter is None or k in counter)
        name = f"move_{k + 1:02d}.mp4" if j == 0 else f"move_{k + 1:02d}_{j + 1}.mp4"
        sc = scenes[k] if k < len(scenes) and isinstance(scenes[k], dict) else {}
        shot = (sc.get("shots") or [])[j] if j < len(sc.get("shots") or []) else {}
        person = art.shows_person({"art": (shot.get("art") if isinstance(shot, dict) else "") or sc.get("art")})
        return motion.depth_clip(img, motion.load_depth(e["depth"]), seconds, k + j, folder / name, FPS, shade,
                                 camera=cam if (j or len(plan[k]) > 1) else None, keep_near=person)
    # each move is its own clip, so drawing a few at once gives the very same clips, sooner
    with ThreadPoolExecutor(max_workers=max(1, MOVE_WORKERS)) as pool:
        jobs_ = {(k, j): pool.submit(one, k, j, r, e, cam, secs) for k, parts in plan.items()
                 for j, r, e, cam, secs, _at in parts}
    n_shots = 0
    for k, parts in plan.items():
        clips = []
        for j, r, e, cam, secs, at in parts:
            try:
                try:
                    p = jobs_[(k, j)].result()
                except Exception:
                    p = one(k, j, r, e, cam, secs)     # once more on its own (e.g. after a graphics-card encode failure)
                clips.append((j, p, at, cam))
            except Exception as ex:
                errs.append(str(ex)[:160])
        if not clips or clips[0][0] != 0:
            continue
        cam0 = clips[0][3] if len(parts) > 1 else None
        out[k] = {"video": clips[0][1].name, "kind": motion.move_for(k, cam0)[0]}
        if len(clips) > 1:
            out[k]["shots"] = [{"at": at, "video": p.name} for _j, p, at, _c in clips[1:]]
            n_shots += len(clips) - 1
    if n_shots:
        used["shot_moves"] = f"{n_shots} extra shots with their own camera move"
    used["motion"] = (f"depth camera moves: {len(out)} of {len(raws)} scenes" if out else "flat push-in") + \
        (f" ({errs[0]})" if errs else "")
    return out


FOOTAGE_FLOOR = 0.25     # a clip scoring under this (OpenCLIP, its middle frame vs its line) isn't used: Short 16's
                         # mismatched clips scored 0.20-0.26; the scene keeps its own picture or diagram instead


def _footage_fits(scenes, got, folder, report=None):
    """Keeps the footage clips whose middle frame OpenCLIP says shows what the scene is about (its search and its
    planned picture). Returns (kept, dropped scene numbers). Not checked (kept) when OpenCLIP can't run."""
    from studio import art
    if not got or not art.fit_on():
        return got, []
    import cv2
    frames = []
    for k, p, _ in got:
        cap = cv2.VideoCapture(str(p))
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, n // 2))
        ok, fr = cap.read()
        cap.release()
        f = folder / f"footage_{k + 1:02d}_mid.png"
        if not ok or not cv2.imwrite(str(f), fr):
            return got, []
        frames.append(f)
    texts = [f"{scenes[k].get('footage')}. {short_subject(scenes[k]) or art.subject(scenes[k], '')}"[:300] for k, _, _ in got]
    try:
        sims = art.clip_scores(frames, texts)
    except Exception:
        return got, []
    floor = art._cfg_num("footage_fit_floor", FOOTAGE_FLOOR)
    if report is not None:
        report.update({g[0] + 1: round(float(sims[i][i]), 3) for i, g in enumerate(got)})
    keep = [g for i, g in enumerate(got) if float(sims[i][i]) >= floor]
    return keep, [g[0] + 1 for i, g in enumerate(got) if float(sims[i][i]) < floor]


def _footage_moves(video_id, scenes, starts, folder, used, record, first=(), counter=None):
    """{scene: {"video", "kind"}}: real stock clips (Pexels, Pixabay or NASA) for the scenes the planner gave a
    footage search. first: scenes already showing a stock picture, which play their clip whatever the share.
    counter: the scenes that show a counter (None: shade all of them for one)."""
    from studio import art, footage, screentext
    if not footage.ready():
        used["footage"] = "none (no footage library: run Connect Stock Footage)"
        return {}
    spans = [starts[k + 1] - starts[k] for k in range(len(scenes))]
    out, why, seen, libs, got = {}, [], {}, [], []
    shades, wordy = {}, set()
    for k in footage.pick_scenes(scenes, spans, first=first):
        if scenes[k].get("look"):
            # this scene shows the Short's own main subject (one fixed look): a stock clip of something
            # similar would show the wrong thing (Short 19: the space station while the line was about Terra)
            why.append(f"scene {k + 1}: shows the main subject, kept as a picture")
            continue
        if _pinned(scenes[k]):
            why.append(f"scene {k + 1}: its drawing names what is behind it, kept as a picture")
            continue
        need = spans[k] + FADE + 0.1
        for _ in range(CLIP_TRIES):
            src, info = footage.fetch(scenes[k]["footage"], need, used=set(seen), **({"skip": wordy} if wordy else {}))
            if not src:
                why.append(info)
                break
            if footage.barred(src):                      # Short 133: half the screen was black above and below the Sun
                wordy.add(info["id"])
                why.append(f"scene {k + 1}: a clip had black bars")
                continue
            # a clip used again starts further in, so the same shot never plays twice
            start = max(0.0, min(seen.get(info["id"], info.get("skip") or 0.0), info["duration"] - need - 0.2))
            try:
                has = counter is None or k in counter
                if has not in shades:
                    shades[has] = footage.shade_png(art.hud_shade(W, H, has),
                                                    folder / ("shade.png" if has else "shade_plain.png"))
                p = footage.scene_clip(src, need, folder / f"footage_{k + 1:02d}.mp4", shades[has], W, H, FPS,
                                       start=start, layout=info.get("layout") or "cover")
            except Exception as e:
                why.append(str(e)[:120])
                break
            words = screentext.clip_lettering(p)
            if words:                                    # its own captions would run across ours: try another clip
                wordy.add(info["id"])
                why.append(f"scene {k + 1}: a clip had writing in it (\"{words[0][:20]}\")")
                continue
            seen[info["id"]] = start + need
            got.append((k, p, info))
            break
    fscores = {}
    got, dropped = _footage_fits(scenes, got, folder, fscores)
    if fscores:
        used["footage_scores"] = ", ".join(f"scene {k} {v:.2f}" for k, v in sorted(fscores.items()))
    if dropped:
        why.append(f"{len(dropped)} clip{'s' if len(dropped) != 1 else ''} didn't show the line, kept the AI picture")
    for k, p, info in got:
        out[k] = {"video": p.name, "kind": "footage"}
        site = info.get("source") or "pexels"
        libs.append(footage.NAMES[site])
        if record:
            db.insert("INSERT INTO assets(video_id, kind, path, origin, source_url, license, attribution, sha256, created) "
                      "VALUES(?,?,?,?,?,?,?,?,?)", video_id, "footage:scene", str(p), "stock", info["page"] or None,
                      footage.LICENCES[site], info.get("credit") or f"Video by {info['user'] or 'a Pexels creator'} on Pexels",
                      _sha(p), time.time())
    names = " + ".join(dict.fromkeys(libs))
    used["footage"] = (f"{names}: {len(out)} scene{'s' if len(out) != 1 else ''}" if out else "none") + (f" ({why[0]})" if why else "")
    return out


def render(video_id, progress=lambda s: None, engines_override=None, out_name="short.mp4", record=True,
           voice_path=None, footage_terms=False, scenes=None):
    """Makes studio_data/videos/<id>/<out_name> from the passed script and narration. Returns a report.
    The upgraded tools (whisperX, Manim, Remotion; see studio/engines.py) are used when switched on and
    working; each falls back to the classic way on its own. record=False (a sample) changes nothing in
    the database."""
    import cv2
    from clipper import captions, media
    from studio import edit, engines, script
    guard.allow("media.local", f"render video {video_id}", record=False)
    eng = engines.settings(engines_override)
    used = {}
    test_set = {}                     # a test Connor started (studio/experiments.py) may change one thing here
    if record:
        try:
            from studio import experiments
            vr = db.video(video_id)
            a = experiments.arm_for(vr["topic_id"] if vr else None, assign=True)
            if a and a[2].get("set"):
                test_set = dict(a[2]["set"])
                used["experiment"] = f"{a[0]}: {a[1]}"
        except Exception:
            test_set = {}
    if test_set.get("music") is False and eng.get("music") != "none":
        eng = dict(eng, music="none")
    row = script.latest(video_id, "passed")
    voice = db.one("SELECT * FROM voiceovers WHERE video_id=? ORDER BY id DESC LIMIT 1", video_id)
    if not row or not (voice or voice_path):
        raise RuntimeError("the video needs a passed script and its narration first")
    src_voice = voice_path or voice["path"]
    folder = data_dir("videos", str(video_id))
    meta = json.loads(db.video(video_id)["meta"] or "{}")
    if scenes is not None and not record:          # a sample with another plan (e.g. the local brain's)
        meta["scenes"] = scenes
    st = json.loads(row["structure"])
    lines = [ln["text"] for ln in st["lines"]]
    lines[0] = row["hook"]
    progress("Timing every word")
    from studio import keptpics
    words, timing = keptpics.timed_words(folder, src_voice, " ".join(lines), eng["align"], word_times)
    used["align"] = timing["method"] + (f" ({timing['note']})" if timing.get("note") else "")
    if "scenes" not in meta:
        progress("Planning the visuals")
        meta["scenes"] = plan(row)
        if record:
            db.set_video(video_id, meta=json.dumps(meta))
    scenes = meta["scenes"]
    if footage_terms and not any(isinstance(s, dict) and s.get("footage") for s in scenes):
        # a Short planned before footage existed: ask only for the footage searches, keep every other choice
        progress("Planning footage searches")
        fresh = plan(row)
        scenes = [dict(s, footage=f["footage"]) if isinstance(s, dict) and isinstance(f, dict) and f.get("footage")
                  else s for s, f in zip(scenes, fresh)] + scenes[len(fresh):]
        if record:
            db.set_video(video_id, meta=json.dumps(dict(meta, scenes=scenes)))
    # the pre-production gate (Video 35 audit): each problem is fixed in its own scene before anything is painted
    from studio import art as _art0, preflight
    from studio import script as _script0
    scenes, pre = preflight.run(st, row["hook"], scenes, offered=_art0.shots_on(),
                                rejected=[r["text"] for r in _script0.rejected_claims(video_id)])
    from studio import rules
    core_look = rules.look_on()
    if core_look:                                 # Connor's core rules: never two wide surface shots in a row
        scenes, varied = rules.vary_shots(scenes)
        pre["fixed"] = list(pre.get("fixed") or []) + varied
        pre["storyboard"] = preflight.storyboard(scenes, [dict(st["lines"][0], text=row["hook"])] + st["lines"][1:],
                                                 st)
    meta["scenes"], meta["storyboard"] = scenes, pre.pop("storyboard")
    meta["preflight"] = pre
    if record:
        db.set_video(video_id, meta=json.dumps(meta))
    tech = [p["reason"] for p in pre["problems"] if p["area"] == "technical" and p["hard"]]
    if tech:
        raise RuntimeError("pre-production check: " + "; ".join(tech))
    used["preflight"] = ("pre-production check: " + (f"{len(pre['fixed'])} scene(s) fixed" if pre["fixed"] else
                                                     "nothing to fix") +
                         (f", {len(pre['problems'])} note(s)" if pre["problems"] else ""))
    pal = palette()
    handle = (db.one("SELECT handle FROM channel WHERE id=1") or {"handle": ""})["handle"] or ""
    look = eng.get("look", "diagram")
    bgs, bg_paths, raws, enh, photos = {}, {}, {}, {}, {}
    shot_raws, shot_enh = {}, {}                             # (scene, shot) -> extra storyboard shots
    if eng["images"] == "sdxl" or look == "hud":
        progress("Painting a picture for every scene (SDXL-Turbo)")
        still_broken, hard_still = set(), {}
        try:
            from studio import art
            from studio import picmemory
            kept = keptpics.load(folder, row["id"], meta, len(scenes)) if record else None
            redone = None                         # a redo round: only these scenes' pictures may change
            if kept:                              # it starts from the exact pictures the review saw (2026-12-21)
                progress("Keeping the reviewed pictures, redoing only the flagged ones")
                scenes, raws, photos = kept["scenes"], kept["raws"], kept["photos"]
                used.update({k: v for k, v in kept["used"].items() if k not in used})
                from studio import picfix
                if kept["done"]:                  # this round's render was cut off after its pictures were done
                    redone = set()
                    used["kept_pictures"] = "this round's pictures were already redone"
                else:
                    redone = keptpics.redo(
                        video_id, scenes, lines, raws, photos, folder, used, look, meta,
                        lambda only: _stills_check(video_id, scenes, lines, raws, photos, folder, used, meta, look=look,
                                                   stock=look == "hud" and eng["footage"] == "pexels"
                                                   and footage_ready(),
                                                   first_light=test_set.get("first_frame"), only=only))
            else:
                for sc in scenes:                     # a new make: every picture starts as its scene's own
                    if isinstance(sc, dict):
                        sc.pop("swapped", None)
                scenes, learned_notes = picmemory.prepare(video_id, scenes, lines)
                if learned_notes:                     # rejected pictures teach the next Short (Connor, 2026-12-14)
                    used["picture_memory"] = "; ".join(learned_notes)[:400]
                if footage_mod_photos_on():           # jets, chips, mountains...: a real photo first (pick 1, 2026-12-18)
                    from studio import photofirst, picfix as _pf
                    pk = _pf.peak_scene(video_id, len(scenes))
                    scenes, first_notes = photofirst.prepare(scenes, lines, skip={pk} if pk is not None else ())
                    if first_notes:
                        used["photo_first"] = "; ".join(first_notes)[:400]
                raws = art.raw_pictures(video_id, scenes, lines, look, first_light=test_set.get("first_frame"))
                if raws and art.fit_on():
                    progress("Checking every picture fits its line (OpenCLIP)")
                    try:
                        raws, fitrep = art.fit(video_id, scenes, lines, raws, look, first_light=test_set.get("first_frame"))
                        still_broken = {k - 1 for k in fitrep.get("still_broken") or []}
                        picmemory.note_fit(video_id, scenes, lines, fitrep)
                        if art.harden_on():
                            progress("Checking the pictures match each other and look sharp (OpenCLIP)")
                            raws, hard = art.harden(video_id, scenes, lines, raws, look)
                            picmemory.note_harden(video_id, scenes, lines, hard)
                            hard_still = {int(x) - 1: ", ".join(map(str, v)) if isinstance(v, (list, tuple)) else str(v)
                                          for x, v in (hard.get("still") or {}).items() if str(x).isdigit()}
                            used["harden"] = (f"retaken {hard['retaken'] or 'none'}"
                                              + (f", still off {hard['still']}" if hard.get("still") else "")
                                              + (f" ({hard['error']})" if hard.get("error") else ""))
                        used["fit"] = (f"OpenCLIP: lowest {min(fitrep['scores'].values()):.2f}, "
                                       f"retaken {fitrep['retaken'] or 'none'}, plain {fitrep['plain'] or 'none'}")
                        used["fit_scores"] = ", ".join(f"scene {k} {v:.2f}" for k, v in sorted(fitrep["scores"].items()))
                    except Exception as e:
                        used["fit"] = f"not checked ({str(e)[:160]})"
                if raws and footage_mod_photos_on():
                    photos = _real_photos(video_id, scenes, raws, used, broken=still_broken, lines=lines, look=look)
                from studio import engines as _eng, space
                if raws and (space.bodies_on() or space.count_on()):
                    progress("Drawing planets and counts from real photos")
                    space.apply(video_id, scenes, lines, raws, photos, used,
                                _eng.outputs_dir("videos", str(video_id), "space"))
                from studio import picfix
                if raws:                                  # mistake-proof pictures (Connor's picks 1-4, 2026-12-14)
                    failing = {k: "broken after its retakes" for k in still_broken if k not in photos}
                    failing.update({k: f"{why} after its retakes" for k, why in hard_still.items() if k not in photos})
                    picfix.replace_failing(video_id, scenes, lines, raws, photos, failing, used, look)
                    picfix.check_keys(video_id, scenes, lines, raws, photos, used, look)
                    picfix.apply_redo(video_id, scenes, lines, raws, photos, used, look, meta)
                    picfix.fix_dark(video_id, scenes, lines, raws, photos, used, look)
                    picfix.fix_lettering(video_id, scenes, lines, raws, photos, used, look)
                    picfix.peak_takes(video_id, scenes, lines, raws, photos, used, look)
                if raws:
                    from studio import edit as _edit, openphoto, panels
                    pf = _eng.outputs_dir("videos", str(video_id), "photos")
                    panels.apply(scenes, lines, _edit.beats_of(st["lines"], len(scenes)), raws, photos, used, pf)
                    if openphoto.find(scenes, raws, photos, pf):
                        used["opening_second"] = "the opening changes to another real photo of the same thing"
                    _stills_check(video_id, scenes, lines, raws, photos, folder, used, meta, look=look,
                                  stock=look == "hud" and eng["footage"] == "pexels" and footage_ready(),
                                  first_light=test_set.get("first_frame"))
            pk = peak_line(row, st)
            if raws and core_look and end_on_peak(scenes, raws, photos, pk):
                used["ending"] = "the comment line keeps the peak's picture (no cut to another picture before the end card)"
            if raws:
                ending = {len(scenes) - 1} if used.get("ending") and not right_before_end(pk, len(scenes)) else set()
                if redone is None:
                    picfix.fix_repeats(video_id, scenes, raws, photos, used, folder, allowed=ending)
                    picfix.fix_lookalikes(video_id, scenes, lines, raws, photos, used, look, allowed=ending)
                else:                             # the ending follows the peak's picture, so it may change with it
                    may = redone | ({len(scenes) - 1} if used.get("ending") else set())
                    fixed = picfix.fix_repeats(video_id, scenes, raws, photos, used, folder, allowed=ending, only=may)
                    if redone:
                        picfix.fix_lookalikes(video_id, scenes, lines, raws, photos, used, look, allowed=ending,
                                              only=redone - {k - 1 for k in fixed})
                if record:
                    keptpics.save(folder, row["id"], meta, scenes, raws, photos, used)
            if raws and look == "hud":            # weekly failure review fix 2: subjects kept clear of the captions
                picfix.lift_clear(raws, photos, used)
            blank = sorted(set(art.blank_scenes(raws)) | {k + 1 for k in range(len(scenes)) if raws and k not in raws})
            if blank:                             # said loudly: the QA check "every scene has a picture" fails
                used["blank_scenes"] = blank
                print(f"[studio] WARNING: scene(s) {blank} have no picture (plain background)")
            sharpen, depth = eng["sharpen"] == "esrgan", eng["motion"] == "depth" and look == "hud"
            if sharpen and art.skip_sharpen():
                sharpen = False                    # no crunchy 4x sharpening on photo-real pictures (twelfth)
                used["sharpen_skipped"] = "photo-real pictures are only enlarged, not sharpened"
            from studio import motion
            crops = {}
            if raws and depth and motion.camera_mode() == "lively" and words:
                # more pictures per Short (2026-12-12): a new picture about every 2.5 s in long scenes
                pre = line_starts(lines, words)
                spans = [b - a for a, b in zip(pre, pre[1:] + [float(words[-1]["e"] or 0) + 0.5])]
                from studio import motionpack       # the motion pack: about one picture every 2 s (Iteration 2)
                every = MOTION_PACK_EVERY if motionpack.on() else art.EXTRA_EVERY
                if meaning_on():                    # a new picture where the idea changes, not every 2 s
                    every = max(every, MEANING_HOLD)
                scenes = art.fill_shots(scenes, spans, skip=set(photos), every=every)
                scenes, crops = art.photo_shots(scenes, raws, spans, photos, folder, every=every)
                from studio import openphoto
                scenes, crops = openphoto.shots(scenes, photos, spans, crops)
                used["more_pictures"] = (f"{sum(len(sc.get('shots') or []) for sc in scenes if isinstance(sc, dict))}"
                                         f" storyboard shots for {len(scenes)} scenes")
            if raws and depth:                             # hard-to-draw subjects: crops of the checked picture
                scenes, hard = art.hard_shot_crops(scenes, raws, photos, folder)
                if hard:
                    crops = {**crops, **hard}
                    used["hard_shots"] = (f"{len(hard)} extra shot(s) of a hard-to-draw subject or a swapped picture are "
                                          "closer crops of the checked picture, not new paintings")
            if raws and depth and (art.shots_on() or motion.camera_mode() == "lively") and any(
                    isinstance(sc, dict) and len(sc.get("shots") or []) > 1 for sc in scenes):
                progress("Painting the extra shots the storyboard asks for")
                shot_raws = art.shot_pictures(video_id, scenes, look)
                shot_raws, shot_fit = art.fit_shots(scenes, lines, shot_raws)
                shot_raws.update(crops)                    # crops of a real photo need no picture check
                shot_raws = picfix.drop_dark_shots(shot_raws)   # ...but never a black corner of it (video 93)
                if shot_raws:
                    shot_enh = art.enhance(shot_raws, sharpen=sharpen, depth=True)
                used["shots"] = (f"{len(shot_raws)} extra shots" + (f", dropped {shot_fit['dropped']}"
                                                                    if shot_fit.get("dropped") else ""))
            if raws and (sharpen or depth):
                progress("Sharpening the pictures and finding their depth")
                enh = art.enhance(raws, sharpen=sharpen, depth=depth)
                n_hd = sum(1 for k in raws if enh.get(k, {}).get("hd"))
                used["sharpen"] = (f"Real-ESRGAN: {n_hd} of {len(raws)} pictures" if sharpen else "off") + \
                    (f" ({enh['_note'][:160]})" if enh.get("_note") else "")
            n_native = sum(1 for k in raws if art.is_native(raws[k]))
            used["detail"] = (f"pictures made at {art.gen_size()[0]}x{art.gen_size()[1]}" +
                              (", enlarged 4x by Real-ESRGAN" + (" at half strength" if art.sharpen_mix() < 1 else "")
                               if sharpen else ", enlarged without the sharpener") +
                              (f"; {n_native} real photo(s) at full 1080x1920" if n_native else "") +
                              "; text, captions and diagrams drawn natively at 1080x1920")
            used["picture_size"] = [art.gen_size()[0], art.gen_size()[1]]
            if art.set_grade(list(raws.values()) + list((shot_raws or {}).values())) is not None:
                used["grade"] = "one shared colour grade across every picture"
            has = counters(scenes, lines, st["lines"], eng, core_look) if look == "hud" else []
            for k, rp in sorted(raws.items()):
                bgs[k] = art.prepare(rp, pal, look, hd=enh.get(k, {}).get("hd"), counter=bool(k < len(has) and has[k]))
                bg_paths[k] = folder / f"bg_{k + 1:02d}.png"
                bgs[k].save(bg_paths[k])
            if look == "hud" and len(bgs) < len(scenes):
                raise engines.EngineError(f"only {len(bgs)} of {len(scenes)} pictures came out")
            used["images"] = f"SDXL-Turbo: {len(bgs)} of {len(scenes)} scenes"
        except StillsWait:
            raise
        except Exception as e:
            bgs, bg_paths = {}, {}
            used["images"] = f"drawn backgrounds (the AI pictures weren't used: {str(e)[:200]})"
    else:
        used["images"] = "drawn backgrounds"
    if look == "hud" and not bgs:
        look = "diagram"
        used["look"] = "diagram (the cinematic look needs the AI pictures)"
    else:
        used["look"] = "cinematic (the reference style)" if look == "hud" else "diagram"
    opening = {"kind": "photo", **photos[0].get("frame", {})} if 0 in photos else \
        {"kind": "picture" if 0 in bgs else "drawn", "size": list(art_size()) if 0 in bgs else [W, H]}
    for i, sc in enumerate(scenes):            # a re-make uses its saved plan, which may be from before this rule (Short 85)
        if isinstance(sc, dict) and i < len(lines or []):
            sc.update(rules.spoken_scale(lines[i], sc))
    from studio import picfix as _plain
    plain = _plain.plain_scenes(meta, len(scenes))   # a repair round: these scenes keep their picture and captions only
    if plain:
        scenes = [_plain.without_text(sc) if k in plain else sc for k, sc in enumerate(scenes)]
        meta["scenes"] = scenes
        used["plain_scenes"] = f"scene(s) {sorted(k + 1 for k in plain)} shown without extra text (it failed the check)"
    filmed = {}                                # distance diagrams (studio/journey.py): they fill the screen, no counter
    if any(isinstance(sc, dict) and sc.get("type") == "journey" for sc in scenes):
        from studio import journey, timings
        progress("Filming the distance diagram")
        with timings.step("distance diagram"):
            scenes = list(scenes)
            film_it = look == "hud" and eng["compose"] == "remotion"
            filmed = journey.film(scenes, words if film_it else None, line_starts(lines, words or []), folder, used,
                                  extra=FADE + 0.1)
    hud_list = counters(scenes, lines, st["lines"], eng, core_look) if look == "hud" else None
    if hud_list:
        hud_list = [None if k in filmed or k in plain else h for k, h in enumerate(hud_list)]
    progress("Drawing the scenes")
    imgs, boxes, stills = [], [], []
    if record:
        db.run("DELETE FROM assets WHERE video_id=? AND (origin='generated' OR kind IN "
               "('photo:scene', 'photo:source', 'footage:still'))", video_id)
        from studio import art, footage as _fm, openphoto
        shown, shown_info = dict(bg_paths), dict(photos)
        if (0, 1) in shot_raws and openphoto.second(photos):        # credited like any other real photo
            shown[-1], shown_info[-1] = openphoto.second(photos)
        for k, bp in shown.items():
            if k in shown_info:
                ph = shown_info[k]
                if ph.get("still"):                          # a frame of a stock clip: its own library's licence
                    site = ph.get("source") or "pexels"
                    db.insert("INSERT INTO assets(video_id, kind, path, origin, source_url, license, attribution, sha256, "
                              "created) VALUES(?,?,?,?,?,?,?,?,?)", video_id, "footage:still", str(bp), "stock",
                              ph.get("page") or None, _fm.LICENCES[site],
                              ph.get("credit") or f"Video from {_fm.NAMES[site]}", _sha(bp), time.time())
                    continue
                commons = ph.get("source") == "commons"
                pixabay = ph.get("source") == "pixabay"         # a real photo looked for first (photofirst)
                db.insert("INSERT INTO assets(video_id, kind, path, origin, source_url, license, attribution, sha256, "
                          "created) VALUES(?,?,?,?,?,?,?,?,?)", video_id, "photo:scene", str(bp), "stock", ph["page"],
                          (f"{ph.get('licence') or 'free licence'} (Wikimedia Commons)" if commons
                           else _fm.LICENCES["pixabay"] if pixabay else _fm.LICENCES["nasa"]),
                          (ph.get("credit") if commons or pixabay or ph.get("model3d") else
                            f"{'Illustration' if ph.get('drawn') else 'Photo'}: NASA ({ph['title'][:80]})"), _sha(bp),
                          time.time())
                for o in ph.get("also") or []:                  # the other Commons photos a drawn picture is made from
                    db.insert("INSERT INTO assets(video_id, kind, path, origin, source_url, license, attribution, sha256, "
                              "created) VALUES(?,?,?,?,?,?,?,?,?)", video_id, "photo:source", str(bp), "stock",
                              o.get("page"), f"{o.get('licence') or 'free licence'} (Wikimedia Commons)", o.get("credit"),
                              _sha(bp), time.time())
                continue
            db.insert("INSERT INTO assets(video_id, kind, path, origin, source_url, license, attribution, sha256, created) "
                      "VALUES(?,?,?,?,?,?,?,?,?)", video_id, "art:scene", str(bp), "generated", None, art.licence(),
                      art.prompt(scenes[k], lines[k] if k < len(lines) else "", look)[:300], _sha(bp), time.time())
    for i, sc in enumerate(scenes):
        if look == "hud":
            img, box = draw_cinematic(bgs[i], hud_list[i], pal, title=lines[0] if i == 0 else "",
                                      bold=type_style() == "bold")
        else:
            img, box = draw_scene(sc, pal, handle, bg=bgs.get(i))
        p = folder / f"scene_{i + 1:02d}.png"
        img.save(p)
        stills.append(p)
        imgs.append(cv2.cvtColor(np.asarray(img), cv2.COLOR_RGB2BGR))
        boxes.append(box)
        if record:
            db.insert("INSERT INTO assets(video_id, kind, path, origin, source_url, license, attribution, sha256, created) "
                      "VALUES(?,?,?,?,?,?,?,?,?)", video_id, f"scene:{sc.get('type')}", str(p), "generated", None,
                      "original (drawn by Jarvis from shapes and text)", "", _sha(p), time.time())
    voice_path = src_voice
    lead = float(words[0]["s"] or 0) if words else 0.0
    if lead > 0.25:                                           # speech must start at once: trim the silence before it
        cut = round(lead - 0.08, 3)
        trimmed = folder / "voice_trim.wav"
        media.run(["-y", "-ss", f"{cut:.3f}", "-i", src_voice, "-ar", "48000", str(trimmed)])
        voice_path = str(trimmed)
        for w in words:
            w["s"], w["e"] = max(0.0, w["s"] - cut), max(0.0, w["e"] - cut)
    dur = media.probe(voice_path)["duration"]
    last_word = max((float(w["e"] or 0) for w in words), default=dur)
    speech_end = _speech_span(voice_path)[1]
    end = min(dur, max(last_word, speech_end) + 0.2) + 0.12   # no long silent tail: the replay starts right away
    card = None
    if core_look:                                 # the final frame: the answer and the CTA, clean on pause
        card = rules.end_card([dict(st["lines"][0], text=lines[0])] + st["lines"][1:], end, hud_list,
                              {**(edit.overlays(scenes, look) if look == "hud" and eng["edit"] == "lively" else {}),
                               **{k: {"value": m["value"]} for k, m in filmed.items()}} or None)
        if card:
            end = round(end + card["seconds"], 3)
            # the peak's picture stays visible behind the answer instead of fading to near black (fifth
            # directive, Rhode Island sample 2026-12-10)
            pk = peak_line(row, st)
            pk = pk if pk is not None and pk in bg_paths and pk not in filmed else max(bg_paths, default=None)   # else the last picture
            if pk is not None:
                card["bg"] = bg_paths[pk].name
                try:                                          # its words never cover the person's face (Short 136)
                    from studio import motion
                    top = motion.card_top(motion.face_box(bgs[pk]), card)
                    if top:
                        card["top"] = top
                except Exception as e:
                    print(f"[studio] end card: couldn't look for a face ({str(e)[:120]})")
    pad = short_by(end)
    if pad:                                       # weekly failure review fix 3: Short 125 failed at 14.9 s
        if card:
            card["seconds"] = round(card["seconds"] + pad, 3)
        end = round(end + pad, 3)
        used["length_pad"] = f"the last {'card' if card else 'frame'} held {pad:.2f} s longer to reach the 15 s minimum"
    starts = line_starts(lines, words) + [end]
    starts[0] = 0.0
    padded = folder / "voice_end.wav"                         # a short silent tail so the last scene can settle
    media.run(["-y", "-i", voice_path, "-af", f"apad=pad_dur={0.3 + (card['seconds'] if card else 0):.2f},atrim=0:{end + 0.05:.3f},afade=t=out:st={max(0.0, end - 0.08):.3f}:d=0.08",
               "-ar", "48000", str(padded)])
    # The music (graphics card) is made while the camera moves are drawn (processor), so neither waits for the
    # other. Footage comes first: its picture check needs the graphics card too.
    import threading
    from studio import timings
    box, vid_timed = {}, timings.current()

    def make_music():
        try:
            with timings.video(vid_timed):
                from studio import music, topics
                vrow = db.video(video_id)
                tp = topics.topic(vrow["topic_id"]) if vrow and vrow["topic_id"] else None
                box["music"] = music.make(video_id, end, tp)
        except Exception as e:
            box["error"] = e
        finally:
            db.close_thread()                      # this helper thread's own database connection
    with_counter = {k for k, h in enumerate(hud_list or []) if h}
    moves = {k: {"video": m["video"], "kind": m["kind"]} for k, m in filmed.items()}     # scene -> {"video", "kind"} for the cinematic look
    if look == "hud" and eng["compose"] == "remotion" and eng["footage"] == "pexels":
        moves.update({k: v for k, v in _footage_moves(
            video_id, scenes, starts, folder, used, record, counter=with_counter,
            first=[k for k, ph in photos.items() if ph.get("still") and k not in filmed]).items() if k not in filmed})
    if look == "hud" and eng["compose"] == "remotion" and any(ph.get("model3d") for ph in photos.values()):
        from studio import craft3d
        progress("Filming NASA's 3D model of the spacecraft")
        with timings.step("spacecraft model"):
            moves.update(craft3d.moves(scenes, starts, photos, folder, used, counter=with_counter, skip=moves,
                                       extra=FADE + 0.1))
    worker = None
    if eng["music"] == "acestep":
        progress("Making the background music (ACE-Step)")
        worker = threading.Thread(target=make_music, daemon=True)
        worker.start()
    try:
        if look == "hud" and eng["compose"] == "remotion" and eng["motion"] == "depth":
            with timings.step("camera moves (depth)"):
                moves.update({k: v for k, v in _depth_moves(raws, enh, starts, folder, pal, used, scenes, shot_raws,
                                                            shot_enh, phrase_marks(lines, words, starts),
                                                            sentence_marks(lines, words, starts), with_counter).items()
                             if k not in moves})
    finally:
        if worker:
            worker.join()
    if worker and "error" in box and MEMORY_SHORT.search(str(box["error"])):
        # made alongside the camera moves, the music ran short of memory (test 39: "needs about 8 GB of Windows
        # memory ... only 7.1 GB is left"); the moves are done now, so try once more on its own
        progress("Making the background music again, now that the camera moves are done")
        box.clear()
        worker = threading.Thread(target=make_music, daemon=True)
        worker.start()
        worker.join()
    if worker:
        try:
            if "error" in box:
                raise box["error"]
            from studio import music
            raw_music, mood = box["music"]
            mixed = folder / "voice_music.wav"
            music.mix(padded, raw_music, end + 0.05, mixed)
            padded = mixed
            used["music"] = f"ACE-Step: {mood}"
            if record:
                db.insert("INSERT INTO assets(video_id, kind, path, origin, source_url, license, attribution, sha256, "
                          "created) VALUES(?,?,?,?,?,?,?,?,?)", video_id, "music", str(raw_music), "generated", None,
                          music.LICENCE, mood[:300], _sha(raw_music), time.time())
        except Exception as e:
            used["music"] = f"none (the music wasn't used: {str(e)[:200]})"
    else:
        used["music"] = "none"
    if core_look and not str(used.get("music", "")).startswith("ACE-Step"):
        try:                                       # always a low ambient bed that ducks under the voice
            from studio import music, sound
            bed = sound.write_ambient(end + 0.5, folder / "ambient.wav")
            mixed = folder / "voice_ambient.wav"
            music.mix(padded, bed, end + 0.05, mixed)
            padded = mixed
            used["music"] = "a soft ambient pad made by Jarvis (" + str(used.get("music", "none")) + ")"
        except Exception as e:
            used["music"] = f"{used.get('music', 'none')}; the ambient bed failed too: {str(e)[:120]}"
    beats = edit.beats_of(st["lines"], len(scenes))
    if hud_list and eng["compose"] == "remotion":  # a number never shows before the voice gets to it
        from studio import screenplan
        if screenplan.mode():
            hud_list = screenplan.wait_for_voice(hud_list, words, starts)
    cue_list = edit.cues(starts, beats, hud_list, words)
    if core_look:                                  # a pattern interrupt between 8 and 14 s
        ic = rules.interrupt_cue(starts, beats, words)
        if ic:
            cue_list = sorted(cue_list + [ic], key=lambda c: c["t"])
    from studio import art as _art
    board_on = _art.shots_on()
    if board_on:
        cue_list = edit.board_cues(cue_list, scenes)       # the storyboard's own sound and transition per cut
    if eng["sfx"] == "synth":
        try:
            from studio import sound
            if core_look:                          # only 1-2 subtle effects, on the key moments
                fx_cues = rules.sfx_cues(cue_list, scenes, beats,
                                         edit.overlays(scenes, look) if eng["edit"] == "lively" else {})
                fx = sound.track(fx_cues, end + 0.05, levels=rules.SFX_LEVELS)
            else:
                fx_cues = cue_list
                fx = sound.track(cue_list, end + 0.05)
            if fx is not None:
                mixed = folder / "voice_sfx.wav"
                sound.mix(padded, fx, mixed, end + 0.05)
                padded = mixed
                used["sfx"] = f"Jarvis's own sound effects: {sum(1 for c in fx_cues if c['kind'] != 'jump')} cues"
            else:
                used["sfx"] = "none (no cues)"
        except Exception as e:
            used["sfx"] = f"none (the sound effects weren't used: {str(e)[:200]})"
    lively = eng["edit"] == "lively"
    ovs = edit.answer_overlay(edit.overlays(scenes, look), beats, lines) if lively else {}
    ovs = edit.opening_tease(ovs, beats, boxes[0] if look == "hud" and boxes else None) if lively else ovs
    text_boxes = [list(b) for b in boxes]                   # the counter/title alone, for the overlap check
    if lively:
        for k, ov in ovs.items():                            # the diagrams count as drawn visuals for the safe area
            b, o = boxes[k], edit.overlay_box(ov)
            boxes[k] = [min(b[0], o[0]), min(b[1], o[1]), max(b[2], o[2]), max(b[3], o[3])]
        used["edit"] = f"lively: {len(ovs)} animated diagrams, {len(cue_list)} cues"
    else:
        used["edit"] = "calm"
    clips = {}
    if look == "hud":
        used["visuals"] = "full-screen pictures with a slow push-in (the cinematic look doesn't use Manim)"
    elif eng["visuals"] == "manim":
        progress("Animating the scenes (Manim)")
        try:
            bg = folder / "background.png"
            background(pal).save(bg)
            clips, used["visuals"] = _manim_clips(scenes, starts, folder, pal, handle, bg, bg_paths)
            used["visuals"] = "Manim: " + used["visuals"]
            for k, c in clips.items():
                if record:
                    db.insert("INSERT INTO assets(video_id, kind, path, origin, source_url, license, attribution, sha256, "
                              "created) VALUES(?,?,?,?,?,?,?,?,?)", video_id, f"animation:{scenes[k].get('type')}",
                              c["video"], "generated", None, "original (animated by Jarvis with Manim, MIT)", "",
                              _sha(c["video"]), time.time())
        except Exception as e:
            clips, used["visuals"] = {}, f"still pictures (Manim wasn't used: {str(e)[:200]})"
    else:
        used["visuals"] = "still pictures"
    holds = [cv2.imread(clips[k]["hold"]) if k in clips else imgs[k] for k in range(len(scenes))]
    out = folder / out_name
    tmp = folder / (Path(out_name).stem + ".tmp.mp4")
    rep = None
    if eng["compose"] == "remotion":
        progress("Composing with Remotion")
        try:
            if look == "hud":
                if type_style() == "bold":
                    pages_, cap_boxes = _bold_caption_props(lines, words, starts, beats)
                    pages_ = _core_pages(pages_, card) if core_look else pages_
                    cap_props = {"pages": pages_, "keywords": [], "caption": dict(BOLD_CAPTION, maxLines=2),
                                 "look": "hud", "type": "bold"}
                    used["type"] = "bold sans-serif captions (1-2 lines, key words highlighted)"
                else:
                    pages_, cap_boxes = _line_caption_props(lines, words, starts)
                    pages_ = _core_pages(pages_, card) if core_look else pages_
                    cap_props = {"pages": pages_, "keywords": [], "caption": dict(LINE_CAPTION, maxLines=3), "look": "hud"}
            else:
                cap_props, cap_boxes = _caption_props(words, pal)
            screen_rep = None
            if look == "hud":
                # upgrade 4 (Short 117): every caption, counter, card and diagram on one timeline before the render
                from studio import screenplan
                if screenplan.mode():
                    pages_, hud_list, ovs, screen_rep = screenplan.plan(
                        cap_props["pages"], cap_props["caption"], starts, hud_list, ovs, card, lines[0], lines)
                    cap_props["pages"] = pages_
                    used["screen_plan"] = screen_rep
                    for k, ov in list(ovs.items()):
                        # the diagram's number pops when the voice says it (Short 118's early "= 173"); its clock starts
                        # when the card comes in (textAt)
                        if not 0 < k < len(starts) - 1:
                            continue
                        at = screenplan.value_time(ov, words, starts[k], starts[k + 1])
                        wait = text_wait(cap_props.get("pages"), starts[k], starts[k + 1]) or 0
                        if at is not None and at - wait > 0.6:
                            ovs[k] = dict(ov, valueAt=round(at - wait, 3))
            def comes_in(k):                       # when scene k's counter and card appear, seconds into it
                wait = text_wait(cap_props.get("pages"), starts[k], starts[k + 1]) or 0
                own = 0 if k in ovs else float((hud_list[k] or {}).get("textAt") or 0) if hud_list else 0
                return max(wait, own)
            from studio import art, motion
            title_at = None                       # the hook question never covers the face of the person in the picture
            if look == "hud" and 0 in raws and 0 not in clips and 0 not in ovs and not (hud_list and hud_list[0]) \
                    and art.shows_person(scenes[0]):
                from PIL import Image as _Image
                title_at = motion.title_top(motion.face_box(art.cover(_Image.open(raws[0]).convert("RGB"), W, H)))
            props = {"fps": FPS, "width": W, "height": H, "duration": round(end, 3), "audio": padded.name,
                     "words": [{"w": w["w"], "s": float(w["s"]), "e": float(w["e"])} for w in words],
                     "palette": {k: pal[k] for k in ("cyan", "amber", "text", "background")},
                     "fade": FADE, "punch": PUNCH, "camera": _camera_mode(), "loopBlend": 0 if card else LOOP_BLEND, **cap_props,
                     **({"endCard": card} if card else {}),
                     "scenes": [{"start": starts[k], "end": starts[k + 1], "image": stills[k].name,
                                 **({"video": Path(clips[k]["video"]).name, "videoSeconds": clips[k]["seconds"],
                                     "hold": Path(clips[k]["hold"]).name} if k in clips else {}),
                                 **({"bg": bg_paths[k].name, "hud": hud_list[k], "title": lines[0] if k == 0 else ""}
                                    if look == "hud" else {}),
                                 **({"titleTop": title_at} if k == 0 and title_at else {}),
                                 **({"motion": moves[k]["video"]} if k in moves else {}),
                                 **({"shots": moves[k]["shots"]} if moves.get(k, {}).get("shots") else {}),
                                 **({"overlay": ovs[k]} if k in ovs else {}),
                                 **({"transition": scenes[k]["transition"]}
                                    if scenes[k].get("transition") in ("fade", "zoom") and board_on else {}),
                                 **({"textAt": comes_in(k)} if look == "hud" and k and comes_in(k) else {})}
                                for k in range(len(scenes))],
                     **({"fx": cue_list} if lively else {})}
            with engines.heavy("Remotion render"):
                rr = engines.remotion_render(props, folder, tmp)
            tmp.replace(out)
            used["encoder"] = (rr or {}).get("encoder", "libx264")
            shown = {i for p in cap_props["pages"] for i in p["words"]}
            rep = {"caption_boxes": cap_boxes, "caption_words_shown": len(shown),
                   **({"screen_plan": screen_rep} if screen_rep else {})}
            used["compose"] = "Remotion (animated captions)"
        except Exception as e:
            used["compose"] = f"classic (Remotion wasn't used: {str(e)[:200]})"
            rep = None
    if rep is None:
        if eng["compose"] != "remotion":
            used["compose"] = "classic"
        brand = {"color": pal["cyan"], "highlight": pal["amber"]}
        stl = captions.resolve("highlight", {"brand": brand}, {"y": CAPTION_Y})
        stl["y"] = CAPTION_Y
        cap = captions.Captioner([dict(w) for w in words], stl, W, H, captions.pick_keywords(words, []))
        wr = media.FrameWriter(tmp, W, H, FPS, padded)
        n = int(math.ceil(end * FPS))
        caption_boxes = []
        from studio import motion
        lively_cam = motion.camera_mode() == "lively"
        first = _zoom(imgs[0], 1.0 + PUNCH)                             # exactly the first frame
        clip = _Clip()
        card_img = None
        progress("Rendering")
        try:
            for f in range(n):
                t = f / FPS
                k = max(i for i in range(len(scenes)) if starts[i] <= t or i == 0)
                span = max(0.5, starts[k + 1] - starts[k])
                z = motion.flat_lively(t - starts[k], span, k)[0] if lively_cam else \
                    1.0 + 0.035 * min(1.0, (t - starts[k]) / span)
                if k == 0:                                              # punch-in on the hook: it settles in 0.4 s
                    z += PUNCH * max(0.0, 1.0 - t / 0.4)
                base = holds[k]
                if k in clips and t - starts[k] < clips[k]["seconds"] - 1.0 / FPS:
                    fr = clip.frame(k, clips[k]["video"], int((t - starts[k]) * FPS))
                    base = fr if fr is not None else holds[k]
                frame = _zoom(base, z)
                if k > 0 and t - starts[k] < FADE:                      # crossfade from the previous scene
                    a = (t - starts[k]) / FADE
                    prev = _zoom(holds[k - 1], 1.035)
                    frame = cv2.addWeighted(frame, a, prev, 1 - a, 0)
                if card and t >= card["start"]:                         # the end card: clean on pause
                    if card_img is None:
                        card_img = end_card_frame(frame, card, pal)
                    a = min(1.0, (t - card["start"]) / 0.25)
                    frame = cv2.addWeighted(card_img, a, frame, 1 - a, 0)
                elif end - t < LOOP_BLEND and len(imgs) > 1:            # blend into the first frame for the loop
                    a = 1.0 - (end - t) / LOOP_BLEND
                    frame = cv2.addWeighted(first, a, frame, 1 - a, 0)
                frame = frame.copy()                                    # (no progress bar: it tells people it's ending)
                cb = cap.draw(frame, t) if not (card and t >= card["start"]) else None
                if cb:
                    caption_boxes.append(cb)
                wr.write(frame)
        finally:
            wr.close()
            clip.close()
        tmp.replace(out)
        used["encoder"] = wr.encoder
        rep = {"caption_boxes": caption_boxes[:: max(1, len(caption_boxes) // 40)],
               "caption_words_shown": len(cap.shown_words)}
    rep = {"path": str(out), "duration": round(end, 2), "frames": int(math.ceil(end * FPS)), "scenes": len(scenes),
           "timing": timing, "speech_start": round(float(words[0]["s"] or 0), 2) if words else None,
           "tail_seconds": round(end - max(last_word, speech_end), 2),
           "trimmed_lead": round(lead - 0.08, 3) if lead > 0.25 else 0.0,
           "scene_boxes": boxes, "words": len(words), "engines": used, "cinematic": look == "hud",
           "overlay_boxes": {str(k): list(edit.overlay_box(ov)) for k, ov in (ovs or {}).items()},
           "overlays": {str(k): ov for k, ov in (ovs or {}).items()},
           "huds": hud_list or [],
           "opening": opening,
           "text_boxes": text_boxes,
           "line_starts": [round(float(x), 3) for x in starts],
           # the films that play in place of a scene's picture (metadata credits only what is seen)
           "films": {str(k): Path(m["video"]).name for k, m in moves.items()} if used["compose"].startswith("Remotion") else {},
           **rep}
    if rules.on():                                # Connor's timing and visual rules, measured on this edit
        cr = rules.timing(words, lines, starts, end, cue_list)
        cr["visual"] = rules.visual_problems(scenes, moves if look == "hud" else None) + [
            f"scene {k + 1}: {m}" for k, (ln, sc) in enumerate(zip(lines, scenes))
            for m in [rules.screen_unit_mismatch(ln, sc)] if m] + [
            f"numbers without commas on screen: {', '.join(bad[:3])}"
            for bad in [rules.no_comma_numbers([sc.get(f) for sc in scenes if isinstance(sc, dict)
                                                for f in SCREEN_FIELDS] + [(card or {}).get("sub")])] if bad]
        cr["end_card"] = card
        cr["sfx"] = used.get("sfx")
        cr["look"] = core_look
        rep["core_rules"] = cr
    if not record:
        return rep
    meta["render"] = rep
    from studio import picfix as _pf_best
    if not _pf_best.pending(meta):                        # a fresh render (not a redo round): an older kept cut is stale
        # ...and so are an older make's redo rounds: the re-made Short 94 got no redo for a major picture fault
        for old in ("best_cut", "kept_best", "redo_round", "redo_history", "peak_round", "text_redo_round", "opening_round",
                    "broken_round", "repair_round", "plain_scenes"):
            meta.pop(old, None)
    db.set_video(video_id, path=str(out), duration=round(end, 2), meta=json.dumps(meta))
    media.save_jpeg(imgs[0], folder / "thumb.jpg", width=540)
    try:                                                      # the Short's own cover (Canva template layout)
        from studio import cover
        rep["cover"] = str(cover.make(video_id))
    except Exception as e:                                    # a cover problem never stops the video
        rep["cover_error"] = str(e)[:200]
    return rep


# ---------- metadata ----------

def unseen_stills(meta):
    """{file name} of the scene pictures nobody sees, because a distance diagram or a stock clip plays in their place for
    the whole scene (Short 133, 2026-12-23: a NASA Sun under the diagram was credited, and "the other pictures are
    AI-generated" said when none was on screen). The end card shows one scene's picture again: that one is seen."""
    rep = meta.get("render") or {}
    films = rep.get("films")
    if films is None:                                        # rendered before the films were written down
        eng = str((rep.get("engines") or {}).get("journey") or "")
        films = {str(k): "journey_" for k, sc in enumerate(meta.get("scenes") or [])
                 if isinstance(sc, dict) and sc.get("type") == "journey" and eng.startswith("distance diagram filmed")
                 and f"scene {k + 1}:" not in eng}
    card = ((rep.get("core_rules") or {}).get("end_card") or {}).get("bg")
    return {f"bg_{int(k) + 1:02d}.png" for k, name in films.items() if str(name).startswith(("journey_", "footage_"))} - {card}


def metadata(video_id, keep_title=False):
    """Title, description, tags and flags for upload (saved in videos.meta["upload"]). keep_title: the title it
    already has stays (Connor may have approved the Short under it); everything else is written again."""
    from studio import script, topics
    v = db.video(video_id)
    row = script.latest(video_id, "passed")
    st = json.loads(row["structure"])
    t = topics.topic(v["topic_id"]) if v["topic_id"] else {"title": v["title"], "pillar": "", "keywords": "[]"}
    from studio import packaging, rules
    try:
        ck = json.loads(dict(row).get("checks") or "{}")
    except (TypeError, ValueError):
        ck = {}
    written = st.get("titles") or []
    if rules.on():                                           # Connor: 3 title variants, the strongest picked
        written = rules.title_order(written, ck.get("title_scores"))
    titles = [x for x in written + [t["title"]] if x and not script.hook_checks_title(x)]
    titles = packaging.pick(titles)                          # a title style that clearly works goes first
    # what the viewer hears: the chosen hook stands in for line 1 (Short 105 was titled "Colder Than Everest's Summit?"
    # because the draft's unused first line named Everest)
    said = " ".join([str(row["hook"] or (st["lines"][0].get("text") if st["lines"] else "") or "")] +
                    [str(ln.get("text") or "") for ln in st["lines"][1:]])
    titles = fitting_titles(titles, said)                    # never "...in One Reheat" over a lightning script
    kept = (json.loads(v["meta"] or "{}").get("upload") or {}).get("title") if keep_title else None
    if kept:
        titles = [kept] + [x for x in titles if x[:100] != kept]
    title = (titles[0] if titles else t["title"])[:100]
    used = db.q("SELECT DISTINCT url FROM sources WHERE video_id=? AND verdict='supported' AND url IS NOT NULL", video_id)
    srcs = [r["url"] for r in used] or [s["url"] for s in (t.get("sources") or []) if s.get("verdict") == "reachable"]
    if len(srcs) < 2:                                        # the lightning sample (video 91) listed only one source:
        srcs += [s["url"] for s in (t.get("sources") or [])  # the idea's other checked pages back it up too
                 if s.get("verdict") in ("reachable", "supported") and s.get("url") and s["url"] not in srcs]
    kws = [k for k in json.loads(t.get("keywords") or "[]") if isinstance(k, str)][:8]
    tags_hash = ["#Shorts"] + ["#" + re.sub(r"[^A-Za-z0-9]", "", k.title()) for k in kws[:2] if k.strip()]
    first = " ".join(json.loads(row["structure"])["lines"][1]["text"].split()[:30]) if len(st["lines"]) > 1 else ""
    if rules.on():                                           # Connor: one-sentence hook, the key fact, a comment prompt
        h1, fact, ask = rules.description_parts(row["hook"], [dict(st["lines"][0], text=row["hook"])] + st["lines"][1:])
        first = "\n".join(x for x in (h1, fact) if x) + ("\n\n" + ask if ask else "")
    desc = (f"{title}\n\n{first}\n\nSources:\n" + "\n".join(f"- {u}" for u in srcs[:6]) +
            "\n\nEvery number here is worked out from the sources above. Narration is AI-generated (a synthetic voice); "
            "the script was written and fact-checked with AI and checked against the sources.\n\n" + " ".join(tags_hash))
    meta = json.loads(v["meta"] or "{}")
    eng_used = (meta.get("render") or {}).get("engines") or {}
    unseen = unseen_stills(meta)
    seen = lambda r: re.split(r"[\\/]", str(r["path"] or ""))[-1] not in unseen     # noqa: E731
    rows = db.q("SELECT kind, path, attribution, source_url, license FROM assets WHERE video_id=? AND kind IN "
                "('art:scene', 'photo:scene', 'photo:source', 'footage:still') ORDER BY id", video_id)
    painted = [r for r in rows if r["kind"] == "art:scene"]
    made_with_ai = str(eng_used.get("images", "")).startswith("SDXL")            # YouTube's own label stays on the safe side
    ai_pictures = made_with_ai and (not rows or any(map(seen, painted)))         # what the description says is on screen
    diagram = any(str(n).startswith("journey_") for n in ((meta.get("render") or {}).get("films") or {}).values()) or any(
        isinstance(sc, dict) and sc.get("type") == "journey" and f"bg_{k + 1:02d}.png" in unseen
        for k, sc in enumerate(meta.get("scenes") or []))
    ai_music = str(eng_used.get("music", "")).startswith("ACE-Step")
    from studio import footage
    libs = str(eng_used.get("footage", "")).split(":", 1)[0].split(" + ")
    libs = [n for n in libs if n in footage.NAMES.values()]
    stills = db.q("SELECT DISTINCT license FROM assets WHERE video_id=? AND kind='footage:still'", video_id)
    libs += [footage.NAMES[s] for s, lic in footage.LICENCES.items()
             if footage.NAMES[s] not in libs and any(r["license"] == lic for r in stills)]
    stock = bool(libs)
    if stock:
        credits = [r["attribution"] for r in db.q("SELECT DISTINCT attribution FROM assets WHERE video_id=? AND "
                                                  "kind IN ('footage:scene', 'footage:still')", video_id) if r["attribution"]]
        where = " and ".join(libs)
        stock_line = f"Some scenes are stock footage from {where}" + (" (" + "; ".join(credits[:4]) + ")" if credits else "") + "."
        if "NASA" in libs:
            stock_line += " NASA does not endorse this channel."
    photo_credits = list(dict.fromkeys(
        footage.full_credit(r["attribution"], r["source_url"], r["license"]) for r in rows
        if r["attribution"] and r["kind"] in ("photo:scene", "photo:source") and seen(r)))
    model_c = [c for c in photo_credits if c.startswith("3D model: NASA")]          # studio/craft3d.py: no photo either
    photo_credits = [c for c in photo_credits if c not in model_c]
    nasa_c = [c for c in photo_credits if c.startswith("Photo: NASA")]
    art_c = [c.split(": ", 1)[1] for c in photo_credits if c.startswith("Illustration: NASA")]    # no photo: said so
    other_c = [c for c in photo_credits if not c.startswith(("Photo: NASA", "Illustration: NASA"))]  # Commons, Pixabay
    photo_line = " ".join(x for x in (
        ("Some pictures are real NASA photos (" + "; ".join(nasa_c[:3]) + ").")
        if nasa_c else "",
        ("Some pictures are NASA artwork or drawn from NASA photos (" + "; ".join(art_c[:3]) + ").") if art_c else "",
        "NASA does not endorse this channel." if (nasa_c or art_c) and "does not endorse" not in (stock_line if stock else "")
        else "",
        # every one that must be credited, then a few of those that needn't be
        ("Real photos: " + "; ".join([c for c in other_c if "CC BY" in c] +
                                     [c for c in other_c if "CC BY" not in c][:4]) + ".") if other_c else "") if x)
    if model_c:
        photo_line = " ".join(x for x in (
            photo_line, "The spacecraft shown is NASA's own 3D model (" + "; ".join(model_c[:3]) + ").",
            "" if "does not endorse" in photo_line + (stock_line if stock else "")
            else "NASA does not endorse this channel.") if x)
    if diagram:
        from studio import journey
        photo_line = " ".join(x for x in (
            photo_line, journey.CREDIT, "" if "does not endorse" in photo_line + (stock_line if stock else "")
            else "NASA does not endorse this channel.") if x)
    if photo_line and stock:
        stock_line += " " + photo_line
    elif photo_line:
        stock, stock_line = True, photo_line
    if ai_pictures or ai_music or stock:          # said plainly, before the hashtags
        pics = ("The other pictures are AI-generated illustrations." if stock else
                "The pictures are AI-generated illustrations, not real footage.") if ai_pictures else ""
        extra = " ".join(x for x in (stock_line if stock else "", pics,          # "other" pictures: after the real ones
                                     "The background music is AI-generated." if ai_music else "") if x)
        desc = desc.replace("\n\n" + " ".join(tags_hash), " " + extra + "\n\n" + " ".join(tags_hash))
    up = {"title": title, "title_options": [x[:100] for x in titles[:3]], "description": desc[:4900], "tags": kws, "categoryId": "27", "defaultLanguage": "en",
          "defaultAudioLanguage": "en-US", "madeForKids": False, "containsSyntheticMedia": made_with_ai,
          "synthetic_reason": ("AI-generated pictures of real places and things are shown, so YouTube's altered or "
                               "synthetic content label is switched on." if made_with_ai else
                               "No realistic people, places or events are shown: original diagrams and a generic "
                               "synthetic narrator voice (disclosed in the description)."),
          "sources": srcs}
    meta["upload"] = up
    db.set_video(video_id, title=title, meta=json.dumps(meta))
    (data_dir("videos", str(video_id)) / "upload.json").write_text(json.dumps(up, indent=2))
    if v["path"]:
        try:
            packaging.record(video_id, title, v["path"], row["hook"])     # its title and first-frame style
        except Exception:
            pass
    return up
