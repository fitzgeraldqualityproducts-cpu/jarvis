"""Named spacecraft shown as NASA's own 3D model, filmed moving (Connor chose it 2026-12-22 after seeing Voyager).

No camera has ever filmed Voyager in space, so those scenes held one still NASA picture (or an AI painting that got the
machine wrong). NASA gives its 3D models away; Blender, already on the PC for the cartoon, films them: a different camera
move in each scene, always the right shape. When a scene names one of these spacecraft:
  photo()  gives the scene's still picture, a frame of its move, in place of a photo (craft.photo asks it first), so
           every picture check, the ending and the cover work as they do for a NASA photo;
  moves()  films the whole move for the final cut, as long as the scene.
Whatever goes wrong (no Blender, no download, a failed drawing), the scene gets its NASA photo the way it always did.

Only machines that travel far from any planet are here: around Earth or on Mars they would need the ground as well. The
models were each looked at first; NASA's Galileo, Spitzer, Dawn and OSIRIS-REx files came out unpainted or black.

TERMS: github.com/nasa/NASA-3D-Resources says its assets are "free and without copyright"; NASA asks to be named as the
source and must not seem to endorse the channel (video.metadata says both). Its logos are never shown on their own.

OFF until Connor approves a held test Short: config "craft_3d": true, or `--new-looks` (test, video) for one run."""
import hashlib
import os
import re
import shutil
import time
import urllib.parse
import urllib.request
from pathlib import Path

FORCE = False                     # --new-looks: on for this run only
COMMIT = "11ebb4ee043715aefbba6aeec8a61746fad67fa7"          # the exact version that was looked at
RAW = f"https://raw.githubusercontent.com/nasa/NASA-3D-Resources/{COMMIT}/"
PAGE = "https://github.com/nasa/NASA-3D-Resources"
WORKER = Path(__file__).parent / "workers" / "craft3d_worker.py"
GET = None                        # tests swap this: url -> bytes
W, H, FPS = 1080, 1920, 30

# (the name a scene must give, NASA's file, its size in bytes, what it is called in the credit)
MODELS = (
    (r"voyager(?!\s*(golden|record))", "Voyager Probe (B)/Voyager Probe (B).glb", 1720864, "Voyager"),
    (r"pioneer\s*1[01]", "Pioneer 10/Pioneer 10.glb", 2049840, "Pioneer 10"),
    (r"cassini", "Cassini-Huygens (A)/Cassini-Huygens (A).glb", 1660492, "Cassini"),
    (r"juno", "Juno (A)/Juno (A).glb", 8999028, "Juno"),
    (r"james webb|jwst|webb (space )?telescope", "James Webb Space Telescope (B)/James Webb Space Telescope (B).glb",
     1004248, "James Webb Space Telescope"),
    (r"parker solar", "Parker Solar Probe/Parker Solar Probe.glb", 443572, "Parker Solar Probe"),
    (r"messenger (spacecraft|probe|orbiter)", "MErcury Surface, Space ENvironment, GEochemistry, and Ranging (MESSENGER)/"
     "MErcury Surface, Space ENvironment, GEochemistry, and Ranging (MESSENGER).glb", 2673396, "MESSENGER"),
    (r"magellan (spacecraft|probe|orbiter)", "Magellan/Magellan.glb", 3156768, "Magellan"),
    (r"stardust (spacecraft|probe)", "Stardust/Stardust.glb", 3800544, "Stardust"),
    (r"deep space 1", "Deep Space 1/Deep Space 1.glb", 934676, "Deep Space 1"),
)
# "lift": degrees higher in "pass", for a machine whose flat side is black from below. machines that need another starting angle (their good side) or distance than MOVES gives: Webb's gold mirror, Parker's shield
VIEWS = {"James Webb Space Telescope": {"far": 1.45, "circle": -45, "arrive": 200, "pass": 60},
         "Parker Solar Probe": {"far": 1.2, "circle": 155, "arrive": 60}, "Juno": {"far": .85, "lift": 24}, "Cassini": {"far": 1.35}}
# a scene about more than the machine: one part of it, people with it, a place it is at, or its trip up
ELSEWHERE = re.compile(r"\b(inside|clean ?room|engineers?|technicians?|scientists?|astronauts?|people|factory|museum|assembl\w+|"
                       r"golden record|antenna in|control room|map|stamp|photo(graph)? (taken )?by|taken by|seen by|"
                       r"mirror close-?up|two|both|twins?|fleet)\b", re.I)
OPENING = "circle"
LATER = ("leave", "pass", "arrive", "circle")         # the most unlike the opening first (Short 133)
OVER_CARD = ("pass", "arrive", "circle")     # "leave" swings the lower half of the machine across the card's number (Short 136)
STILL_AT = {"circle": .15, "arrive": .8, "pass": .6, "leave": .15}     # where in its move the still is taken: seen well
# how far down the screen the machine sits: over the captions; higher and smaller over a diagram card (it starts at 690 px);
# under the question in the opening, which covered half of it (Short 136)
AIM, AIM_CARD, AIM_OPEN = .38, .2, .68
AIM_NUMBER = .46                  # under a big number, which is written at the top of the screen (270-450 px)
CARD_FAR = 1.25                   # and this much farther away, so all of it is above the card
CUT_AFTER = 3.6                   # a longer scene shows a second camera move from its middle: Short 136 held one 8 s
SAMPLES = 32
MEM_GB = 2.5
_films = {}                       # clips already filmed in this run: (model, move, frames, aim, sky) -> file


def on():
    if FORCE:
        return True
    try:
        from studio import config
        return config.general().get("craft_3d", False) is True
    except Exception:
        return False


def model_for(scene, name=None):
    """The MODELS row for the spacecraft this scene names, or None: never for a guess ("a probe"), a launch, a planet it
    visited, one of its parts, or people working on it."""
    from studio import craft, space
    sc = scene if isinstance(scene, dict) else {}
    name = " ".join(str(name or sc.get("real") or "").split())
    pic = sc.get("picture") if isinstance(sc.get("picture"), dict) else {}
    around = " ".join(str(x or "") for x in (sc.get("art"), pic.get("thing"), pic.get("doing"), pic.get("where")))
    if not name or craft.ROCKET.search(f"{name} {around}") or ELSEWHERE.search(f"{name} {around}") or craft.MAPS.search(name):
        return None
    for row in MODELS:
        if re.match(rf"(nasa'?s?\s+|the\s+)*(?:{row[0]})", name, re.I):
            # "Saturn seen from Cassini" starts with the planet and never gets here; "Cassini at Saturn" is about both
            rest = re.sub(rf"^(nasa'?s?\s+|the\s+)*(?:{row[0]})", "", name, flags=re.I)
            return None if any(space.is_body(w) for w in re.findall(r"[A-Za-z]+", rest)) else row
    return None


def _folder(*parts):
    from studio import engines
    return engines.outputs_dir("models3d", *parts)


def model_file(row):
    """NASA's file on this computer, downloaded once. The size must be the one that was looked at."""
    path = _folder() / (re.sub(r"[^a-z0-9]+", "_", row[3].lower()) + ".glb")
    if path.exists() and path.stat().st_size == row[2]:
        return path
    url = RAW + urllib.parse.quote("3D Models/" + row[1])
    if GET:
        data = GET(url)
    else:
        with urllib.request.urlopen(url, timeout=120) as r:
            data = r.read(row[2] + 1)
    if len(data) != row[2]:
        raise RuntimeError(f"NASA's {row[3]} model didn't download whole")
    tmp = path.with_suffix(f".{os.getpid()}.part")
    tmp.write_bytes(data)
    tmp.replace(path)
    return path


def _film(row, shots):
    """The worker's job, one at a time on the graphics card. Raises when a shot couldn't be drawn."""
    from builder import blender
    from studio import engines
    if not blender.installed():
        raise RuntimeError("Blender isn't installed (the cartoon page's button puts it in)")
    free = engines.free_gb()
    if free is not None and free < MEM_GB:
        raise RuntimeError(f"filming needs about {MEM_GB} GB of free memory and only {free:.1f} GB is free")
    job = {"model": str(model_file(row)), "shots": shots, "W": W, "H": H, "engine": blender.engine(),
           "samples": SAMPLES if blender.engine() == "eevee" else 14}
    with engines.heavy("NASA's 3D models"):
        blender.run(job, WORKER, timeout=1200)


def _shot(name, move, **more):
    view = VIEWS.get(name) or {}
    card = more.get("aim") == AIM_CARD
    far = view.get("far", 1) * (CARD_FAR if card else 1)
    return dict(more, **({"calm": True} if card else {}), **({"lift": view["lift"]} if move == "pass" and view.get("lift") else {}), move=move, turn=view.get(move, 0), far=round(far, 3), seed=4)


def photo(scene, name, folder, used=(), opening=False):
    """(path, info) of a picture of the machine from its next unused camera move, or (None, why). Never raises."""
    if not on():
        return None, "3D models are off"
    if isinstance(scene, dict) and scene.get("type") == "journey":
        return None, "the distance diagram fills this scene"
    row = model_for(scene, name)
    if not row:
        return None, "no 3D model of it"
    key = re.sub(r"[^a-z0-9]+", "", row[3].lower())
    kind = str((scene or {}).get("type") or "headline")
    card = not opening and kind not in ("headline", "number")
    move = next((m for m in ((OPENING,) if opening else OVER_CARD if card else LATER) if f"model_{key}_{m}" not in used), None)
    if not move:
        return None, f"every view of the {row[3]} model is used"
    aim = AIM_OPEN if opening else AIM_CARD if card else AIM_NUMBER if kind == "number" else AIM
    shot = _shot(row[3], move, aim=aim, sky=opening)
    out = Path(folder) / f"model_{key}_{move}_{round(shot['aim'] * 100)}{'_open' if opening else ''}.jpg"
    try:
        if not out.exists():
            tmp = Path(folder) / f"{out.stem}_frames"
            _film(row, [dict(shot, folder=str(tmp), n=1, only=STILL_AT[move])])
            shutil.move(str(tmp / "00001.jpg"), str(out))
            shutil.rmtree(tmp, ignore_errors=True)
    except Exception as e:
        print(f"[studio] NASA's 3D model of {row[3]} not used: {str(e)[:160]}")
        return None, str(e)[:100]
    return out, {"id": f"model_{key}_{move}", "title": f"3D model of {row[3]}", "about": "NASA's own 3D model, filmed by Jarvis",
                 "page": PAGE, "source": "nasa", "credit": f"3D model: NASA ({row[3]}, {PAGE})", "shows": "craft", "drawn": True,
                 "model3d": dict(shot, name=row[3])}


def _other_move(move, taken, among=LATER):
    return next((m for m in among if m not in taken), move)


def moves(scenes, starts, photos, folder, used, counter=None, skip=(), extra=0.0):
    """{scene: {"video", "kind"}}: the filmed moves for the scenes that show a model's picture, each as long as its scene
    plus extra (the crossfade). A scene that borrowed another one's picture (the ending keeps the peak's) gets a move of
    its own, so the same shot never plays twice. A move that can't be filmed leaves its scene to the usual camera."""
    from clipper import media
    from studio import art, footage
    out, why, taken, t0 = {}, [], set(), time.time()
    if not on():
        return out
    rows = {r[3]: r for r in MODELS}
    for k in sorted(photos):
        shot = (photos.get(k) or {}).get("model3d")
        if not shot or k in skip or k >= len(scenes) or shot.get("name") not in rows:
            continue
        name, move = shot["name"], shot["move"]
        among = OVER_CARD if shot["aim"] == AIM_CARD else LATER
        if (name, move) in taken:
            move = _other_move(move, {m for x, m in taken if x == name}, among)
        taken.add((name, move))
        two = None
        if starts[k + 1] - starts[k] > CUT_AFTER:
            two = next((m for m in among if (name, m) not in taken), next(m for m in among if m != move))
            taken.add((name, two))
        n = max(2, round((starts[k + 1] - starts[k] + extra) * FPS))
        has = counter is None or k in counter
        tmp = _folder("frames", f"{os.getpid()}_{k + 1:02d}")
        try:
            key = hashlib.sha256(repr((name, move, two, n, shot["aim"], shot["sky"])).encode()).hexdigest()[:16]
            raw = _films.get(key)
            if not raw or not Path(raw).exists():
                first = round((starts[k + 1] - starts[k]) / 2 * FPS) if two else n
                shots = [_shot(name, move, folder=str(tmp), n=first, aim=shot["aim"], sky=shot["sky"])]
                if two:
                    shots.append(_shot(name, two, folder=str(tmp / "b"), n=n - first, aim=shot["aim"], sky=shot["sky"]))
                _film(rows[name], shots)
                for i in range(n - first):
                    (tmp / "b" / f"{i + 1:05d}.jpg").replace(tmp / f"{first + i + 1:05d}.jpg")
                raw = Path(folder) / f"model_{k + 1:02d}_{key}.mp4"
                media.run_h264(["-y", "-framerate", str(FPS), "-i", str(tmp / "%05d.jpg"), "-an"],
                               ["-pix_fmt", "yuv420p", "-movflags", "+faststart", str(raw)], 16)
                _films[key] = raw
            # the opening has no caption, so no shade for one: it was a dark band across its sky
            shade = None if shot["sky"] and k == 0 else \
                footage.shade_png(art.hud_shade(W, H, has), Path(folder) / f"shade_model_{int(has)}.png")
            p = footage.scene_clip(raw, (n - .5) / FPS, Path(folder) / f"model3d_{k + 1:02d}.mp4", shade, W, H, FPS)
            out[k] = {"video": p.name, "kind": "model3d"}
        except Exception as e:
            why.append(f"scene {k + 1}: {str(e)[:120]}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    if out or why:
        used["models3d"] = (f"NASA 3D models filmed: {len(out)} scene{'s' if len(out) != 1 else ''} in {time.time() - t0:.0f} s"
                            if out else "NASA 3D models: none") + (f" ({why[0]})" if why else "")
    return out
