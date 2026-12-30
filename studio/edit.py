"""The edit: what moves on screen and what you hear, beyond the pictures and the voice. One list of cues drives
both the picture (Remotion) and the sound effects (studio/sound.py), so a whoosh always lands on its cut.

cues(...)      [{"t", "kind", "scene"}]: kinds
                 "cut"     a new scene starts (a soft whoosh)
                 "count"   the counter starts counting up (soft ticks while it runs, "until" = when it stops)
                 "pop"     the counter lands on its number (a small punch-in and a click)
                 "rehook"  the re-hook line (a quick light flash, with a short rising swell into it)
                 "payoff"  the payoff line (a punch-in, a short shake and a low hit)
                 "jump"    a jump zoom halfway through a long scene, on a word, so the screen never sits
                           still for more than about 3 seconds
overlays(...)  {scene index: overlay} animated diagrams over the picture in the cinematic look: growing bars for
               a comparison, a log scale for sizes far apart, a calculation that builds term by term, numbered
               steps that light up in turn, a standing wave with its peaks (hot spots) marked and the gap between
               them labelled, a ruler that grows between two things. Placed between the counter and the caption,
               inside the safe area. Reusable for any topic: Claude fills them from the line, nothing is per-topic.
"""
import math
import re

JUMP_AFTER = 3.2          # a scene longer than this gets a jump zoom near its middle
# Numbers on screen (Connor's Video 35 audit): a count runs only from a start the viewer already saw, takes at
# most COUNT_MAX seconds, and the final value then stays still for at least HOLD_MIN seconds (same as Short.tsx).
COUNT_SHARE = 0.3         # share of the scene a count may take...
COUNT_MAX = 0.8           # ...and never longer than this
HOLD_MIN = 1.5            # the final value stays readable this long after a count
READ_MIN = 1.0            # a number that just appears is on screen at least this long


def count_seconds(span):
    """How long a counter counts in a scene of span seconds (0 when the scene is too short to also hold it)."""
    c = min(COUNT_MAX, span * COUNT_SHARE)
    return round(c, 3) if span - c >= HOLD_MIN else 0.0
# inside video.BOX (y 250-1150), with a clear band above the caption (the lightning sample, video 91: the
# "44 x 25 = 1,100" card ended 30 px above the caption's letters and read as two captions stacked)
OVERLAY = {"x": 80, "y": 690, "w": 850, "h": 360}


def _num(v):
    try:
        return float(str(v).replace(",", "").strip().split()[0])
    except (ValueError, IndexError):
        return None


def _signed(v):
    return _fmt(v) if v >= 0 else "-" + _fmt(-v)


def _marks(raw, n=3):
    """Up to n milestones [{v, label}] from a scene's "marks" ([{value, label}]), numbers only."""
    out = []
    for m in (raw if isinstance(raw, list) else [])[:n]:
        if isinstance(m, dict) and not m.get("hide"):
            v = _num(m.get("value"))
            if v is not None:
                out.append({"v": v, "label": _short(m.get("label"), 16)})
    return out


def _fmt(v):
    if v is None:
        return ""
    if abs(v) >= 100 or v == int(v):
        return f"{v:,.0f}"
    return f"{v:,.2f}".rstrip("0").rstrip(".")


def beats_of(script_lines, n):
    b = [str((ln or {}).get("beat") or "") for ln in (script_lines or [])][:n]
    return b + [""] * (n - len(b))


def cues(starts, beats, huds=None, words=None):
    """The edit's cues. starts: scene start times plus the end time; beats: one per scene; huds: video.huds()."""
    out = []
    n = len(starts) - 1
    words = words or []
    for k in range(n):
        s0, s1 = starts[k], starts[k + 1]
        span = max(0.5, s1 - s0)
        if k > 0:
            out.append({"t": round(s0, 3), "kind": "cut", "scene": k})
        h = (huds or [None] * n)[k] if huds else None
        mid_taken = False
        counts = count_seconds(span)
        lands = s0 + float((h or {}).get("textAt") or 0)              # a number that waits for the voice (screenplan)
        if h and h.get("num") is not None and h.get("from") is not None and h["from"] != h["num"] and k > 0 \
                and counts:
            until = lands + counts
            out.append({"t": round(lands, 3), "kind": "count", "scene": k, "until": round(until, 3)})
            out.append({"t": round(until, 3), "kind": "pop", "scene": k})
        elif h and h.get("num") is not None and not h.get("carried") and k > 0:
            out.append({"t": round(lands + 0.05, 3), "kind": "pop", "scene": k})      # the number lands
        if beats[k] == "rehook" and k > 0:
            out.append({"t": round(s0, 3), "kind": "rehook", "scene": k})
        if beats[k] == "payoff" and k > 0:
            out.append({"t": round(lands + 0.05, 3), "kind": "payoff", "scene": k})
        if span > JUMP_AFTER and not mid_taken and 0 < k < n - 1:     # never in the last scene (the loop blend)
            mid = s0 + span / 2
            ws = [float(w["s"]) for w in words if s0 + 1.2 < float(w.get("s") or 0) < s1 - 1.0]
            t = min(ws, key=lambda x: abs(x - mid)) if ws else mid
            out.append({"t": round(t, 3), "kind": "jump", "scene": k})
    return sorted(out, key=lambda c: c["t"])


def board_cues(cue_list, scenes):
    """The storyboard's sound and transition for each cut: a cut cue gets "sfx" (whoosh, pop, tick, rise or
    none) and "transition" (cut, fade or zoom) from its scene. Scenes without them keep the usual whoosh."""
    out = []
    for c in cue_list:
        c = dict(c)
        sc = scenes[c["scene"]] if c.get("kind") == "cut" and 0 <= c.get("scene", -1) < len(scenes) else None
        if isinstance(sc, dict):
            if sc.get("sfx") and sc["sfx"] != "whoosh":
                c["sfx"] = sc["sfx"]
            if sc.get("transition") in ("fade", "zoom"):
                c["transition"] = sc["transition"]
        out.append(c)
    return out


def _items(scene):
    items = []
    for it in (scene.get("items") or [])[:4]:
        if isinstance(it, dict):
            v = _num(it.get("value"))
            if v is not None and v >= 0:
                items.append({"label": _label(it.get("label"), 24), "v": v,
                              **({"hide": True} if it.get("hide") else {})})
    return items


WAVE_PEAKS = 4            # a standing wave shows this many peaks (antinodes) across the panel


def _whole_words(v, n):
    """The words of v that fit in n characters (at least the first word, cut to n)."""
    out = ""
    for w in str(v or "").split():
        if len(out) + len(w) + (1 if out else 0) > n:
            break
        out = f"{out} {w}" if out else w
    return out or str(v or "").strip()[:n]


def _label(v, n):
    """A bar label that fits in n characters, cut at a whole word, with no bracket left open ("Same backpack on Moon
    (≈" in the Moon backpack sample, 2026-12-11, Grok's twelfth directive)."""
    t = " ".join(str(v or "").split())
    if len(t) <= n:
        return t
    out = _whole_words(t, n)
    if out.count("(") > out.count(")"):
        out = out[:out.rfind("(")]
    return out.rstrip(" ,;:-(≈~") or t[:n]


def _short(v, n):
    return " ".join(str(v or "").split())[:n]


def whole_words(v, n):
    """v in at most n characters, never cut inside a word: Short 129's ruler (2026-12-22) ran from "Earth at the start" to
    "Earth seven minute"."""
    text = " ".join(str(v or "").split())
    return text if len(text) <= n else (text[:n + 1].rsplit(" ", 1)[0] if " " in text[:n + 1] else text[:n]).strip(" ,")


END_CHARS = 36           # a ruler's end label: up to two lines of its half of the card


def wave_geometry(w, peaks=WAVE_PEAKS, span="gap"):
    """Where a standing wave's peaks sit across a panel w px wide, and the two the span arrow joins:
    {"peaks": [x...], "nodes": [x...], "a": x, "b": x}. Neighbouring peaks are half a wavelength apart, so
    "gap" joins peaks 1 and 2 and "wavelength" joins peaks 1 and 3 (a full wave is two gaps)."""
    step = w / peaks
    xs = [round((i + 0.5) * step, 1) for i in range(peaks)]
    nodes = [round(i * step, 1) for i in range(peaks + 1)]
    j = 2 if span == "wavelength" and peaks >= 3 else 1
    return {"peaks": xs, "nodes": nodes, "a": xs[0], "b": xs[j]}


def overlay(scene):
    """One scene's animated diagram (or None): {"kind": "bars"|"steps"|"equation"|"wave"|"measure"|"thermo"|"level", ...}
    with positions in px."""
    t = scene.get("type")
    unit = _whole_words(scene.get("unit"), 22)     # never cut mid-word ("11 x farther th" in Short 17)
    if t in ("compare", "scale"):
        from studio import rules
        items = _items(scene)
        if len(items) < 2:
            return None
        top = max(i["v"] for i in items) or 1.0
        lo = min(i["v"] for i in items if i["v"] > 0) if any(i["v"] > 0 for i in items) else top
        # sizes far apart: a log scale, so the small one shows. "173 times farther" is about the gap itself: true lengths
        # (Short 124 drew 1 as an eighth of 173)
        times = t == "compare" and rules.times_unit(unit)
        log = not times and (t == "scale" or top / max(lo, 1e-12) > 40)
        for i in items:
            if log and i["v"] > 0 and top > lo:
                i["frac"] = round(0.12 + 0.88 * (math.log10(i["v"]) - math.log10(lo)) / max(1e-9, math.log10(top) - math.log10(lo)), 3)
            else:
                i["frac"] = round(max(0.015 if times else 0.04, i["v"] / top), 3)
            i["text"] = "" if i.pop("hide", False) else (
                f"{_fmt(i['v'])} {unit.split()[0] if times else rules.unit_for(i['v'], unit)}".strip())        # hidden: a value nobody says
            i["top"] = i["v"] == top
        return {"kind": "bars", "items": items, "log": log, **OVERLAY,
                "note": "log scale" if log and t != "scale" else ""}
    if t == "equation":
        left = " ".join(str(scene.get("left") or "").split())[:40]
        right = " ".join(str(scene.get("right") or "").split())[:20]
        if not left or not right:
            return None
        terms = [x for x in re.split(r"\s+", left) if x][:9]
        return {"kind": "equation", "terms": terms, "right": right, **OVERLAY}
    if t == "steps":
        items = [" ".join(str(i).split())[:40] for i in (scene.get("items") or [])[:4] if str(i).strip()]
        if len(items) < 2:
            return None
        gas = gas_stages(items)
        if gas:
            return {"kind": "gas", **gas, **ANSWER_BOX}
        # Short 136 (2026-12-23): "Monday: text sent" was small, thin type on a see-through card. Moments in time are drawn
        # as a timeline on the answer card, each moment above what happens then.
        rows = [[x.strip() for x in i.split(":", 1)] for i in items if re.match(r"[^:]{1,14}:\s+\S", i)]
        if len(rows) == len(items):
            return {"kind": "steps", "items": items, "rows": rows, **ANSWER_BOX}
        return {"kind": "steps", "items": items, **OVERLAY}
    if t == "wave":
        span = "wavelength" if str(scene.get("span") or "").lower().startswith("wave") else "gap"
        inner = OVERLAY["w"] - 68
        return {"kind": "wave", "span": span, "value": _short(scene.get("value"), 16),
                "spot": _short(scene.get("spot"), 18) or "peak", "label": _short(scene.get("label"), 40),
                "geo": wave_geometry(inner, WAVE_PEAKS, span), **OVERLAY}
    if t == "temperature":
        v = _num(scene.get("value"))
        if v is None:
            return None
        lo, hi = _num(scene.get("low")), _num(scene.get("high"))
        lo = lo if lo is not None and lo < v else math.floor(min(v, 0) / 10) * 10 - 10
        hi = hi if hi is not None and hi > v else math.ceil(max(v, 0) / 10) * 10 + 10
        unit = _short(scene.get("unit"), 4) or "°C"
        start = _num(scene.get("from"))
        marks = _marks(scene.get("marks"))
        allv = [x for x in [v, start] + [m["v"] for m in marks] if x is not None]
        lo = min(lo, math.floor(min(allv) / 10) * 10 - 10) if min(allv) <= lo else lo
        hi = max(hi, math.ceil(max(allv) / 10) * 10 + 10) if max(allv) >= hi else hi
        fr = lambda x: round((x - lo) / (hi - lo), 3)
        return {"kind": "thermo", "value": f"{_signed(v)} {unit}".strip(),
                "frac": fr(v), "low": f"{_signed(lo)}{unit}", "high": f"{_signed(hi)}{unit}",
                "label": _short(scene.get("label"), 44), "cold": v < 0,
                **({"fromFrac": fr(start), "fromText": f"{_signed(start)}{unit}"} if start is not None and start != v else {}),
                **({"marks": [{"frac": fr(m["v"]), "text": f"{_signed(m['v'])}{unit}", "label": m["label"]}
                              for m in marks]} if marks else {}), **OVERLAY}
    if t == "level":
        # Iteration 2 upgrade (2026-12-17): a climb or a drop shown happening, a marker moving up a gauge
        to, start = _num(scene.get("to")), _num(scene.get("from"))
        if to is None:
            return None
        start = 0.0 if start is None else start
        marks = _marks(scene.get("marks"))
        allv = [to, start] + [m["v"] for m in marks]
        lo, hi = min(allv + [0.0]), max(allv)
        if hi <= lo:
            return None
        hi = hi + 0.08 * (hi - lo)
        fr = lambda x: round((x - lo) / (hi - lo), 3)
        unit = _short(scene.get("unit"), 8)
        return {"kind": "level", "fromFrac": fr(start), "frac": fr(to),
                "value": f"{_signed(to)} {unit}".strip(), "fromText": f"{_signed(start)} {unit}".strip(),
                "label": _short(scene.get("label"), 40), "down": to < start,
                "marks": [{"frac": fr(m["v"]), "text": f"{_signed(m['v'])} {unit}".strip(), "label": m["label"]}
                          for m in marks], **OVERLAY}
    if t == "count":
        # ChatGPT directive 3, pick 5 (Short 112): "about five sunrises" counted out, one mark per time round a loop
        n = _num(scene.get("value"))
        if n is None or not float(n).is_integer() or not 2 <= n <= 24:
            return None
        icon = str(scene.get("icon") or "").lower()
        return {"kind": "count", "n": int(n), "value": _fmt(n), "label": _short(scene.get("label"), 40),
                "icon": icon if icon in COUNT_ICONS else "star", **ANSWER_BOX}   # Short 113: big enough to read
    if t == "crowd":
        # Short 116 (Connor's pick, 2026-12-20): "as heavy as 100 elephants" drawn as 100 elephants.
        # Short 117: "more than 7,000 of you" drew nothing (only 2-100 fit): a bigger crowd is drawn scaled, one
        # figure for every 10, 100, 1,000... ("each = 100"), never more than CROWD_FIGURES figures.
        n = _num(scene.get("value"))
        if n is None or not float(n).is_integer() or n < 2:
            return None
        each = crowd_scale(n)
        if not each:
            return None
        icon = str(scene.get("icon") or "").lower()
        return {"kind": "crowd", "n": int(math.ceil(n / each)), "each": _fmt(each) if each > 1 else "",
                "value": _fmt(n), "label": _short(scene.get("label"), 40),
                "icon": icon if icon in CROWD_ICONS else "ball", **BIG_BOX}
    if t == "shape":
        # Short 116: "picture a cube of cloud a kilometer across" drawn edge by edge with its size.
        # Upgrade 4 (Short 117): a cube is a volume: all three sides are labelled (Short.tsx), its volume shows when
        # the voice says it ("volume", set by rules.heard_only) and its front face splits into smaller cubes
        side = _short(scene.get("side"), 14)
        shape = str(scene.get("shape") or "cube").lower()
        if not side or shape not in ("cube", "sphere"):
            return None
        return {"kind": "shape", "shape": shape, "side": side, "label": _short(scene.get("label"), 30),
                "value": _short(scene.get("value"), 16), **({"volume": _short(scene["volume"], 22)}
                                                             if scene.get("volume") and shape == "cube" else {}),
                **BIG_BOX}
    if t == "inside":
        # upgrade 4 (Short 117): "each cubic meter of cloud holds half a gram of water" over another cloud. A
        # see-through cube of the size said fills with tiny dots (droplets, grains, molecules), then the amount pops in
        side = _short(scene.get("side"), 14)
        if not side or not _short(scene.get("label"), 30):
            return None
        return {"kind": "inside", "side": side, "label": _short(scene.get("label"), 30),
                "value": _short(scene.get("value"), 18), **BIG_BOX}
    if t == "forces":
        # Short 114 (raindrop, Connor's pick 2): gravity down, air up, the up arrow growing until they match.
        # Upgrade 4 (Short 117): "held" draws the mechanism, many small drops held up by rising air while a big one
        # forms and falls ("fall": what happens to it), instead of one dot between two arrows
        pull, push = _short(scene.get("pull"), 24), _short(scene.get("push"), 24)
        if not pull or not push:
            return None
        held = str(scene.get("held")).lower() in ("true", "1", "yes")
        return {"kind": "forces", "pull": pull, "push": push, "label": _short(scene.get("label"), 30),
                "value": _short(scene.get("value"), 14),
                **({"held": True, "fall": _short(scene.get("fall"), 30)} if held else {}), **BIG_BOX}
    if t == "orbit":
        return orbit_overlay(scene)
    if t == "measure":
        value = _short(scene.get("value"), 14)
        a, b = whole_words(scene.get("from"), END_CHARS), whole_words(scene.get("to"), END_CHARS)
        if not value or not a:
            return None
        tall = {"y": OVERLAY["y"] - 50, "h": OVERLAY["h"] + 50} if max(len(a), len(b)) > 18 else {}    # its second line
        return {"kind": "measure", "from": a, "to": b, "value": f"{value} {_short(scene.get('unit'), 10)}".strip(),
                "label": _short(scene.get("label"), 40), **OVERLAY, **tall}
    return None


# ---------- the hands-on demonstration, drawn (Video 35 audit) ----------
ORBIT = {"x": 80, "y": 250, "w": 850, "h": 900}         # the whole safe area: the demonstration IS the picture here
PHASE_WORDS = {"new": 180.0, "full": 0.0, "first": 90.0, "last": 270.0, "quarter": 90.0, "start": 0.0}
ORBIT_LABELS = {"lamp": "lamp = Sun", "you": "you = Earth", "ball": "ball = Moon", "marker": "note = far-side spot"}


def phase_angle(v, default=90.0):
    """Where the ball is on its circle, in degrees (180 = between you and the lamp, 0 = behind you)."""
    if v is None or str(v).strip() == "":
        return default
    t = str(v).lower()
    for k, a in PHASE_WORDS.items():
        if k in t:
            return a
    n = _num(v)
    return float(n) % 360 if n is not None else default


def orbit_overlay(scene):
    """A top-down demonstration: the lamp far off on the left, you in the middle, the ball on its circle turning
    once per circle (so the same side always faces you), the marked spot drawn on it and lit only when it faces
    the lamp. The ball moves from "from" to "to" over the scene ("to": "cycle" = one whole circle); "split" also
    colours the half of the circle where the spot is in sunlight."""
    from studio import demo
    marker = str(scene.get("marker") or "far").lower()
    marker = marker if marker in ("far", "near", "none") else "far"
    a0 = phase_angle(scene.get("from"), 0.0)
    to = str(scene.get("to") or "").lower()
    a1 = a0 + 360.0 if "cycle" in to or "lap" in to or "circle" in to else phase_angle(scene.get("to"), a0)
    if a1 < a0:
        a1 += 360.0                                  # always forward, the way the Moon goes
    labels = dict(ORBIT_LABELS)
    given = scene.get("labels") if isinstance(scene.get("labels"), dict) else {}
    for k in labels:
        v = _short(given.get(k), 26)
        if v:
            labels[k] = v
    if marker == "none":
        labels.pop("marker")
    spot = (labels.get("marker") or "spot").split("=")[0].strip() or "spot"
    return {"kind": "orbit", "a0": round(a0, 1), "a1": round(a1, 1), "marker": marker,
            "split": bool(scene.get("split")), "labels": labels,
            "litText": _short(f"{spot} in sunlight", 26), "darkText": _short(f"{spot} in darkness", 26),
            "litEnd": marker != "none" and demo.lit(a1 % 360, marker),
            "label": _short(scene.get("label"), 44), **ORBIT}


def shown_values(hud, span, fps=30):
    """Every number text the counter shows in a scene, frame by frame, the way Short.tsx draws it."""
    if not hud or hud.get("num") is None:
        return [hud["value"]] if hud else []
    frm, num = hud.get("from", hud["num"]), hud["num"]
    if frm == num:
        return [hud["value"]]
    c = count_seconds(span)
    out = []
    for f in range(int(span * fps)):
        t = f / fps
        k = min(1.0, t / c) if c else 1.0
        x = frm + (num - frm) * (1 - (1 - k) ** 3)
        v = hud["value"] if k >= 1 else f"{x:,.{int(hud.get('dec') or 0)}f}" + (f" {hud['unit']}" if hud.get("unit") else "")
        if not out or out[-1] != v:
            out.append(v)
    return out


def number_motion(hud_list, starts, approved=None):
    """Problems with the numbers on screen (Connor's rules): [str]. A count must start from a number the viewer
    already saw (or one in approved), be quick, and the final value must hold long enough to read, with its unit."""
    probs, seen = [], []
    approved = [float(a) for a in (approved or [])]
    for k, h in enumerate(hud_list or []):
        if not h or h.get("num") is None:
            continue
        span = (starts[k + 1] - starts[k]) if k + 1 < len(starts) else 0.0
        unit = str(h.get("unit") or "")
        if unit and unit not in str(h.get("value")):
            probs.append(f"scene {k + 1}: {h.get('value')} lost its unit ({unit})")
        if not h.get("carried"):
            if h.get("from") is not None and h["from"] != h["num"]:
                known = seen + approved
                if not any(abs(h["from"] - x) <= 1e-9 * max(1.0, abs(x)) for x in known):
                    probs.append(f"scene {k + 1}: counts up from {h['from']:g}, a value the viewer never saw, so it "
                                 f"flashes in-between numbers before {h['value']}")
                elif not count_seconds(span):
                    probs.append(f"scene {k + 1}: counts in a {span:.1f} s scene, leaving no time to read "
                                 f"{h['value']}")
            if span and span < READ_MIN:
                probs.append(f"scene {k + 1}: {h['value']} is on screen for only {span:.1f} s")
            seen.append(h["num"])
    return probs


def overlays(scenes, look="hud"):
    """{scene index: overlay} for the cinematic look (never on the hook scene, which carries the title)."""
    if look != "hud":
        return {}
    out = {}
    for k, sc in enumerate(scenes):
        if k == 0 or not isinstance(sc, dict):
            continue
        try:
            ov = overlay(sc)
        except Exception:
            ov = None
        if ov:
            out[k] = ov
    return out


# ---------- air (or any gas) shown doing what the steps say (Short 109, 2026-12-18) ----------
# "Pressure falls / Air spreads out / Air cools" was three lines of small text over a plane. The same steps are now
# drawn: particles in a soft outline, arrows pressing on it from outside (pressure), the outline growing or
# shrinking (spread), the particles turning blue and slowing or amber and speeding up (heat).
GAS = re.compile(r"\b(air|gas|gases|steam|vapou?r|atmosphere|molecules?|particles?)\b", re.I)
_DOWN = r"(falls?|drops?|lowers?|decreases?|shrinks?|eases?|lower|less|thins?)"
_UP = r"(rises?|builds?|increases?|grows?|climbs?|higher|more)"
GAS_MOVES = (       # (what changes, to 0 = low / 1 = high, the words for it)
    ("press", 0.15, re.compile(rf"\bpressure\b.*\b{_DOWN}\b|\b(lower|less|falling) pressure\b", re.I)),
    ("press", 1.0, re.compile(rf"\bpressure\b.*\b{_UP}\b|\b(higher|more|rising) pressure\b", re.I)),
    ("spread", 1.0, re.compile(r"\b(spreads?|expands?|spreading|expanding|thins? out|puffs? up)\b", re.I)),
    ("spread", 0.4, re.compile(r"\b(squeez\w+|squash\w*|compress\w*|contracts?|packs? (in|together))\b", re.I)),
    ("heat", 0.0, re.compile(r"\b(cools?|cooling|colder|chills?|gets cold|temperature (falls|drops))\b", re.I)),
    ("heat", 1.0, re.compile(r"\b(warms?|warming|heats?|hotter|gets hot|temperature rises)\b", re.I)),
)


def gas_stages(items):
    """{"start": {press, spread, heat}, "stages": [{label, press, spread, heat}]} when every step is a change in a gas
    and one of them is it spreading or being squeezed, else None (the steps stay a list). Only with the motion
    pack on (new look: off until Connor approves a sample)."""
    from studio import motionpack
    if not motionpack.on() or not GAS.search(" ".join(items)):
        return None
    found = []
    for it in items:
        ch = {}
        for what, to, rx in GAS_MOVES:
            if rx.search(it):
                if what in ch:
                    return None                    # "warm air cools": which way isn't clear, so keep the words
                ch[what] = to
        if not ch:
            return None
        found.append(ch)
    if not any("spread" in ch for ch in found):
        return None
    now = {}
    for what, low, high, rest in (("press", 0.15, 1.0, 0.6), ("spread", 0.4, 1.0, 0.4), ("heat", 0.0, 1.0, 0.6)):
        first = next((ch[what] for ch in found if what in ch), None)
        now[what] = rest if first is None else high if first == low else low     # it starts from the other end
    start, stages = dict(now), []
    for it, ch in zip(items, found):
        now = {**now, **ch}
        stages.append({"label": it, **now})
    return {"start": start, "stages": stages}


TEASE_MIN_H = 210
TEASE_BOTTOM = 1150


def opening_tease(ovs, beats, title_box):
    """The hook's question shown happening: when the payoff is a thermometer, the opening gets one too, under the
    title, its liquid already dropping (or rising) with "?" for the value (Short 109 opened on a plain plane;
    nothing looked cold). It runs to the end of the scale, so it never gives the answer away. Motion pack only."""
    from studio import motionpack
    k = next((i for i, b in enumerate(beats or []) if b == "payoff"), None)
    ov = (ovs or {}).get(k)
    if not motionpack.on() or not k or not ov or ov.get("kind") != "thermo" or 0 in ovs or not title_box:
        return ovs
    y = int(title_box[3]) + 30
    if TEASE_BOTTOM - y < TEASE_MIN_H:
        return ovs
    start = ov.get("fromFrac", 0.6)
    down = ov.get("frac", 0.0) < start if "fromFrac" in ov else bool(ov.get("cold"))
    unit = re.sub(r"[-\u2212\d.,\s]", "", str(ov.get("value") or ""))
    return {**ovs, 0: {"kind": "thermo", "tease": True, "value": f"? {unit}".strip(), "fromFrac": start,
                       "frac": 0.0 if down else 1.0, "low": "", "high": "", "label": "", "cold": down,
                       "x": 230, "w": 550, "y": y, "h": min(300, TEASE_BOTTOM - y)}}


COUNT_ICONS = ("sun", "lap", "beat", "day", "drop", "star")
CROWD_ICONS = ("elephant", "person", "car", "bus", "house", "whale", "plane", "ball", "cup")
ANSWER_BOX = {"x": 80, "y": 570, "w": 850, "h": 500}     # the payoff's diagram: bigger, still above the captions
# Short 117 (cloud weight, 2026-12-20): the cube (850 x 500) and forces (850 x 360) cards were too small to read on a
# phone. The drawings that ARE the picture (shape, forces, crowd) get the whole space between the counter (it ends
# about y 440) and the captions (they start about y 1240), and draw everything inside bigger (Short.tsx).
BIG_BOX = {"x": 80, "y": 460, "w": 850, "h": 680}
BIG_KINDS = ("forces", "crowd", "shape", "inside")
ANSWER_KINDS = ("thermo", "level", "measure", "equation", "count", "forces", "crowd", "shape", "inside")
CROWD_FIGURES = 100      # at most this many figures in a crowd; a bigger number is drawn scaled ("each = 100")
CROWD_TOP = 10 ** 12     # past this a crowd of figures says nothing


CUBE_UNITS = {   # a side's unit -> (the volume's unit as shown, how many of it per side**3)
    "km": ("m³", 1e9), "kilometer": ("m³", 1e9), "kilometers": ("m³", 1e9), "kilometre": ("m³", 1e9),
    "m": ("liters", 1e3), "meter": ("liters", 1e3), "meters": ("liters", 1e3), "metre": ("liters", 1e3),
    "cm": ("cm³", 1.0), "mi": ("cubic miles", 1.0), "mile": ("cubic miles", 1.0), "miles": ("cubic miles", 1.0),
    "ft": ("cubic feet", 1.0), "foot": ("cubic feet", 1.0), "feet": ("cubic feet", 1.0)}
BIG_NAMES = ((1e12, "trillion"), (1e9, "billion"), (1e6, "million"))


def cube_volume(side):
    """(value, text) for a cube with this side ("1 km" -> (1e9, "1 billion m³")); None when the side isn't a plain
    length. The volume shows only when the voice says it (rules.heard_only)."""
    m = re.match(r"^\s*(\d[\d,]*(?:\.\d+)?|a|an|one)\s*([a-z]+)\s*$", str(side or "").lower())
    if not m or m.group(2) not in CUBE_UNITS:
        return None
    n = 1.0 if m.group(1) in ("a", "an", "one") else float(m.group(1).replace(",", ""))
    unit, per = CUBE_UNITS[m.group(2)]
    v = n ** 3 * per
    for big, name in BIG_NAMES:
        if v >= big:
            return v, f"{_fmt(v / big)} {name} {unit}"
    return v, f"{_fmt(v)} {unit}"


def crowd_scale(n):
    """How many each figure of a crowd of n stands for: 1 up to CROWD_FIGURES, else the smallest power of ten that
    brings it to CROWD_FIGURES figures or fewer (7,000 -> 100: 70 figures). 0 when n is out of range."""
    if n is None or n < 2 or n > CROWD_TOP:
        return 0
    each = 1
    while math.ceil(n / each) > CROWD_FIGURES:
        each *= 10
    return each


def answer_overlay(ovs, beats, lines=None):
    """The payoff's diagram drawn as the answer card: a bigger, nearly solid card with its value the largest thing on
    screen (Short 105's "-70 °F" was small and see-through over the plane).
    Short 114 (raindrop, Connor's pick 3, 2026-12-20): a payoff shown as a bar chart ("rain tops out at about 20
    mph") stayed a small chart. Bars get the answer card too, the bar the payoff line says marked as the answer
    ("hit"), its number drawn the biggest on screen. lines: the spoken lines (to find that bar)."""
    k = next((i for i, b in enumerate(beats or []) if b == "payoff"), None)
    ov = (ovs or {}).get(k)
    if not k or not ov:
        return ovs
    if ov.get("kind") == "bars" and lines and k < len(lines):
        from studio import rules
        said = rules.heard(lines[k])
        items = [dict(i, hit=bool(said) and bool(i.get("text")) and rules.is_heard(float(i.get("v") or 0), said)) for i in ov.get("items") or []]
        if not any(i["hit"] for i in items):
            return ovs
        return {**ovs, k: {**ov, "items": items, **ANSWER_BOX, "answer": True}}
    if ov.get("kind") not in ANSWER_KINDS and not ov.get("rows"):
        return ovs
    box = BIG_BOX if ov.get("kind") in BIG_KINDS else ANSWER_BOX      # never smaller than the drawing already is
    return {**ovs, k: {**ov, **box, "answer": True}}


def overlay_box(ov):
    return (ov["x"], ov["y"], ov["x"] + ov["w"], ov["y"] + ov["h"])
