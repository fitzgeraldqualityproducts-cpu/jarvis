"""The moving distance diagram ("journey"): Earth at the bottom, a radio signal climbing, and the camera pulling back until
the Moon, the Sun, Neptune or Voyager 1 comes into reach, at true scale, with the number the voice says on top. Connor chose
it on 2026-12-22 from a sample ("Send a radio signal to..."). HyperFrames (github.com/heygen-com/hyperframes, Apache-2.0)
films a web page (studio/hyperframes/index.html) on this computer: no account, nothing sent anywhere.

A scene of type "journey" has items: [{"label": a place of PLACES, "value": the number as the voice says it}]. It fills the
screen for its scene in place of the picture. If it can't be filmed the scene keeps its picture, with the number as a counter.

OFF until Connor approves a held test Short: config "journey_diagram": true, or `--new-looks` (test, video) for one run."""
import json
import re
import shutil
import time
from pathlib import Path

FORCE = False                     # --new-looks: on for this run only
PAGE = Path(__file__).parent / "hyperframes"
FONT = Path(__file__).parent.parent / "vendor" / "studio" / "figtree-latin-wght-normal.woff2"
MOST = 3                          # places in one scene
FIRST_AT, GAP, SETTLE = 0.9, 1.1, 0.7     # seconds: before the first place, between two, and shown before the scene ends

# (words for it, name on screen, "to ...", light-seconds from Earth, picture, its size in px). Planets: the average distance.
# Voyager: JPL's figures for late 2026 (Voyager 1 passed one light-day on 2026-11-18); a year changes them by about 2%.
PLACES = (
    (r"moon", "Moon", "to the Moon", 1.28, "moon", 150),
    (r"sun", "Sun", "to the Sun", 499, "sun", 210),
    (r"mars", "Mars", "to Mars", 751, "mars", 150),
    (r"jupiter", "Jupiter", "to Jupiter", 2595, "jupiter", 200),
    (r"saturn", "Saturn", "to Saturn", 4780, "saturn", 330),
    (r"uranus", "Uranus", "to Uranus", 9575, "uranus", 180),
    (r"neptune", "Neptune", "to Neptune", 14960, "neptune", 180),
    (r"pluto", "Pluto", "to Pluto", 19700, "pluto", 140),
    (r"voyager 2", "Voyager 2", "to Voyager 2", 71400, "voyager", 620),
    (r"voyager(?: 1| probe| spacecraft)?", "Voyager 1", "to Voyager 1", 86400, "voyager", 620),
    (r"(?:proxima(?: centauri)?|(?:the )?(?:nearest|closest|next) (?:other )?star(?: to the sun| system)?|alpha centauri)",
     "Nearest star", "to the nearest star", 1.338e8, "star", 200),
)


# passed on the way out, for a sense of scale (Short 136 had only Earth and Voyager), the most telling first; only as many as
# the camera has time to stop at: the Moon and the Sun each flashed by in half a second (its second make)
# The pictures in studio/hyperframes: photos and surface maps from NASA's 3D Resources ("free and without copyright"), which
# asks for nothing but NASA's usual rules. Uranus, Saturn's rings, the Sun and the star are drawn; Voyager is NASA's 3D model.
CREDIT = ("The pictures in the distance diagram are drawn or made from NASA images and models "
          "(NASA 3D Resources, https://github.com/nasa/NASA-3D-Resources ).")

ON_THE_WAY = ("Neptune", "Moon", "Sun")
STOP = 0.95                       # seconds each needs, and the last leg too
BASE_HOLD, BASE_AT = .7, 1.9       # "173 times as far as the Sun": it starts out at the Sun, stays there this long, and arrives no sooner than this


def on():
    if FORCE:
        return True
    try:
        from studio import config
        return config.general().get("journey_diagram", False) is True
    except Exception:
        return False


def place(label):
    """The PLACES row a label names, or None. "Earth to Neptune" is Neptune: every journey starts at Earth."""
    s = re.sub(r"^(?:from )?(?:the )?earth (?:to|and) ", "", " ".join(str(label or "").lower().split()).strip(" .,!?"))
    s = re.sub(r"^(?:to )?(?:the )?(?:planet )?", "", s)
    return next((p for p in PLACES if re.fullmatch(p[0], s)), None)


def compared(line):
    """The PLACES row a line measures by ("173 times as far as the Sun" -> the Sun's), or None."""
    m = re.search(r"\btimes (?:as (?:far|distant)|farther|further|more distant|the distance)(?: away)?(?: from (?:us|earth|here))?"
                  r"(?: (?:as|than|of|to))? (?:the )?([a-z]+)( [a-z0-9]+)?", " ".join(str(line or "").lower().split()))
    return (place((m[1] + (m[2] or "")).strip()) or place(m[1])) if m else None


def subtitle(p, than=None):
    """What stands under a number: "to Neptune", or "as far as the Sun" under "173 times"."""
    return "as far as " + than[2][3:] if than else p[2]


def yardstick(scene, value):
    """The place a scene's "173 times" is measured by (its "than", set by heard)."""
    return place((scene or {}).get("than")) if re.search(r"\btimes\b", str(value or ""), re.I) else None


def from_bars(scene, line):
    """A plan's bars or circles for "Voyager is 173 times as far as the Sun" become this diagram: a distance shown to scale
    reads at once, two bars don't (Short 133). Only when both places are known and the number fits their real distances."""
    than = compared(line) if on() and isinstance(scene, dict) and scene.get("type") in ("compare", "scale") else None
    far = [p for p in (place(i.get("label")) for i in scene.get("items") or [] if isinstance(i, dict)) if p] if than else []
    far = max(far, key=lambda p: p[3], default=None)
    m = re.search(r"(\d[\d,]*(?:\.\d+)?) times\b", str(line or ""))
    if not far or not m or not .9 < float(m[1].replace(",", "")) * than[3] / far[3] < 1.1:
        return scene
    return dict({k: v for k, v in scene.items() if k not in ("items", "unit", "label")}, type="journey", than=than[1],
                items=[{"label": far[1], "value": f"{m[1]} times"}])


def items(scene):
    """[(place, value as written)] of a journey scene, nearest first, each place once; [] when any of it can't be drawn."""
    got = {}
    for it in (scene or {}).get("items") or []:
        p, v = (place(it.get("label")), " ".join(str(it.get("value") or "").split())) if isinstance(it, dict) else (None, "")
        if not p or not v or len(v) > 24:
            return []
        got[p[1]] = (p, v)
    return sorted(got.values(), key=lambda x: x[0][3])[:MOST] if len(got) <= MOST else []


def valid(scene):
    return bool(items(scene))


def heard(scene, line, said):
    """(scene or None, notes): only the places whose number the voice says stay, in the voice's words. None: nothing is
    left to draw. said: rules.heard(line)."""
    from studio import rules
    keep, notes, text = [], [], " ".join(re.findall(r"[a-z0-9.,]+", str(line or "").lower()))
    for it in scene.get("items") or []:
        v = str(it.get("value") or "") if isinstance(it, dict) else ""
        nums = rules._screen_values(v)
        words = " ".join(re.findall(r"[a-z0-9.,]+", v.lower()))
        if nums and all(rules.is_heard(x, said) for x, _ in nums) or words and re.search(rf"\b{re.escape(words)}\b", text):
            keep.append(it)
        else:
            notes.append(f"took \"{v}\" off the distance diagram: the voice never says it")
    new = dict({k: v for k, v in scene.items() if k != "than"}, items=keep)
    than = compared(line)
    if than:
        new["than"] = than[1]
    return (new if valid(new) else None), notes


def as_number(scene):
    """The same scene as a plain number over its picture, for when the diagram can't be filmed."""
    got = items(scene)
    sc = {k: v for k, v in scene.items() if k != "items"}
    if not got:
        return dict(sc, type="headline", text=str(scene.get("text") or scene.get("label") or "\u2026"))
    return dict(sc, type="number", value=got[-1][1], unit="", label=subtitle(got[-1][0], yardstick(scene, got[-1][1])))


def texts(scenes):
    """What the diagrams write on screen, one phrase each, for the check that reads the finished video back: "to Voyager 1"
    under "a day" was called the script's words in the wrong order (Short 136)."""
    return [x for sc in scenes or [] if isinstance(sc, dict) and sc.get("type") == "journey"
            for p, v in items(sc) for under in [subtitle(p, yardstick(sc, v))] for x in (f"{v} {under}", under, p[1], v,
                                                                                     f"{under} {p[1]}")] + (
                ["Earth", *ON_THE_WAY] if any(isinstance(sc, dict) and sc.get("type") == "journey" for sc in scenes or []) else [])


def said_at(value, words, s0, s1):
    """Seconds after s0 when the voice says these very words ("a day" has no number for screenplan.value_time)."""
    plain = lambda t: re.sub(r"[^a-z0-9.]+", "", str(t or "").lower()).strip(".")     # noqa: E731
    want = [w for w in map(plain, value.split()) if w]
    ws = [w for w in words or [] if s0 - .05 <= float(w.get("s") or 0) < s1]
    have = [plain(w.get("w")) for w in ws]
    return next((max(0.0, float(ws[i]["s"]) - s0) for i in range(len(ws)) if want and have[i:i + len(want)] == want), None)


def times(got, words, s0, s1):
    """When each place is reached, in seconds into the scene: as the voice says its number (else its name), never too close
    together or too near the scene's end to be read. Spread evenly when the voice leaves no room."""
    from studio import screenplan
    span, out = s1 - s0, []
    for p, v in got:
        t = screenplan.value_time({"value": v}, words, s0, s1)
        t = said_at(v, words, s0, s1) if t is None else t
        if t is None:
            last = p[1].lower().split()[0]
            t = next((float(w["s"]) - s0 for w in words or [] if s0 - .05 <= float(w.get("s") or 0) < s1
                      and re.sub(r"\W", "", str(w.get("w") or "")).lower() == last), None)
        out.append(t)
    n = len(got)
    even = [FIRST_AT + (span - SETTLE - FIRST_AT) * (k + 1) / n for k in range(n)] if n > 1 else [min(1.2, span * .5)]
    out = [e if t is None else t for t, e in zip(out, even)]
    for k in range(n):
        out[k] = max(out[k], out[k - 1] + GAP if k else min(FIRST_AT, span * .4))
    if out[-1] > span - SETTLE:
        if n > 1 and (span - SETTLE - min(FIRST_AT, span * .3)) / (n - 1) < 0.8:
            return None                                        # too short to show them one after another
        out = even if n > 1 else [max(.3, span - SETTLE)]
    return [round(t, 3) for t in out]


def page(got, at, seconds, folder, start=None, scene=None):
    """The folder HyperFrames films: the page, its pictures and this scene's journey.js."""
    folder = Path(folder)
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    rows = [{"name": p[1], "sub": subtitle(p, yardstick(scene, v)), "value": v, "d": p[3], "at": t, "img": p[4], "size": p[5]}
            for (p, v), t in zip(got, at)]
    first = {t[1] for t in (yardstick(scene, v) for _, v in got) if t}      # what it is measured by has to be seen
    base = next((p for p in PLACES if p[1] in first), None)
    from_base = bool(base) and not start and base[3] < got[0][0][3] and base[1] not in {r["name"] for r in rows}
    start = base if from_base else start
    near = start[3] if start else 0
    way = [p for p in PLACES if (p[1] in ON_THE_WAY or p[1] in first) and near < p[3] < got[-1][0][3] * .5
           and p[1] not in {r["name"] for r in rows} and all(not .4 < p[3] / r["d"] < 2.5 for r in rows)]
    legs = [(0, near, BASE_HOLD if from_base else 0)] + [(t, p[3], t + .7) for (p, v), t in zip(got, at)]     # (reached, how far, camera leaves again)
    keep = []
    for (_, d0, t0), (t1, d1, _) in zip(legs, legs[1:]):
        here = sorted((p for p in way if d0 < p[3] < d1), key=lambda p: -1 if p[1] in first else ON_THE_WAY.index(p[1]))
        keep += here[:max(0, int((t1 - t0) / STOP + .05) - 1)]
    way = [p for p in way if p in keep]
    rows = [{"name": p[1], "d": p[3], "img": p[4], "size": p[5], "seen": True, **({"base": True} if p is base else {})}
            for p in ([start] if start else []) + way] + rows
    if not start and way and way[0][3] < got[0][0][3]:
        near = way[0][3] * .45                                 # sets off just short of the first place it passes
    for name in {"earth"} | {r["img"] for r in rows}:
        if (PAGE / f"{name}.png").exists():
            shutil.copy(PAGE / f"{name}.png", folder)
    shutil.copy(FONT, folder / "fig.woff2")
    from studio import engines
    gsap = engines.env_dir("hyperframes") / "node_modules" / "gsap" / "dist" / "gsap.min.js"
    if gsap.exists():
        shutil.copy(gsap, folder)
    data = {"seconds": round(seconds, 3), "from": near, "items": rows, **({"hold": BASE_HOLD} if from_base else {})}
    (folder / "journey.js").write_text("window.JOURNEY=" + json.dumps(data) + ";", encoding="utf-8")
    (folder / "index.html").write_text((PAGE / "index.html").read_text(encoding="utf-8")
                                       .replace("__SECONDS__", f"{seconds:.3f}"), encoding="utf-8")
    return folder


def film(scenes, words, starts, folder, used, extra=0.0):
    """{scene: {"video", "kind", "value" (its last number)}}: the filmed diagram of every journey scene between the first and the last. A scene that couldn't be filmed is turned
    into a plain number in `scenes`. A diagram right after another goes on from where that one ended."""
    from studio import engines
    out, why, t0, last = {}, [], time.time(), None      # starts may lack the end: the last line never gets one
    for k, sc in enumerate(scenes):
        if not isinstance(sc, dict) or sc.get("type") != "journey":
            continue
        got = items(sc)
        try:
            if not on() or not words:
                raise ValueError("switched off")
            if not 0 < k < len(scenes) - 1 or not got:
                raise ValueError("nothing it can draw here")
            span = starts[k + 1] - starts[k]
            at = times(got, words, starts[k], starts[k + 1])
            if at and len(at) == 1 and yardstick(sc, got[0][1]):
                at = [max(at[0], min(BASE_AT, span - SETTLE))]
            if not at:
                raise ValueError("the line is too short for it")
            # goes on from the last place only when the next one is farther, and the scenes touch
            start = last[1] if last and last[0] == k - 1 and last[1][3] < got[0][0][3] else None
            name = f"journey_{k + 1:02d}.mp4"
            src = page(got, at, span + extra, Path(folder) / f"journey_{k + 1:02d}", start, sc)
            engines.hyperframes_render(src, Path(folder) / name)
            shutil.rmtree(src, ignore_errors=True)
            out[k], last = {"video": name, "kind": "journey", "value": got[-1][1]}, (k, got[-1][0])
            sc.pop("footage", None)
        except Exception as e:
            why.append(f"scene {k + 1}: {str(e)[:160]}")
            scenes[k] = as_number(sc)
    if out or why:
        used["journey"] = (f"distance diagram filmed: {len(out)} scene{'s' if len(out) != 1 else ''} in {time.time() - t0:.0f} s"
                           if out else "distance diagram: none") + (f" ({'; '.join(why)[:300]})" if why else "")
    return out
