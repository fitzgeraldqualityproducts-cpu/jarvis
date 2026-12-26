"""Blender, the free 3D program that draws the cartoon: its own environment in tools/blender, and running a drawing job.

It's Blender's official Python package (about 430 MB, downloaded once when Connor presses the button), so there is no program
to click through and nothing on the computer changes."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "5.3.1"
PYTHON = "3.13"
MEM_GB = 2.0
WORKER = Path(__file__).parent / "blender_worker.py"
RUNNER = None           # tests swap this: (job) -> {"clips": [...]}


class BlenderError(Exception):
    pass


def folder():
    from studio import engines
    return engines.TOOLS / "blender"


def python():
    return folder() / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def installed():
    return RUNNER is not None or (python().exists() and (folder() / "ready.txt").exists())


def install():
    """Downloads Blender into its own folder. Safe to run again; only a finished install counts."""
    from studio import engines
    uv = engines._uv()
    if not uv:
        raise BlenderError("uv, the tool Jarvis installs things with, isn't on this computer")
    folder().parent.mkdir(exist_ok=True)
    for cmd in ([uv, "venv", "-q", "--clear", "--python", PYTHON, str(folder())],
                [uv, "pip", "install", "-q", "--python", str(python()), f"bpy=={VERSION}"],
                [str(python()), "-c", "import bpy"]):
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600)
        if p.returncode != 0:
            raise BlenderError("Blender didn't install: " + (p.stderr or p.stdout or "no message").strip()[-300:])
    (folder() / "ready.txt").write_text(VERSION, encoding="utf-8")


def engine():
    """EEVEE draws on the graphics card and is far faster. A Linux box without a screen has only the processor way."""
    return "cycles" if sys.platform.startswith("linux") else "eevee"


def rehearse(shots, w, h, fps, timeout=900):
    """What the camera would see in these shots, without drawing them: [({who: {"in", "free", "moves", "size"}}, what was touched: rows for action.judge())],
    or (None, why) for one that can't be built."""
    clips = each(shots, lambda part: run({"shots": part, "W": w, "H": h, "fps": fps, "engine": engine(), "measure": True}, WORKER, timeout, strict=False))
    return [(c.get("seen") or {}, c.get("acts") or []) if c["ok"] else (None, c.get("error") or "no reason given") for c in clips]


def stills(shots, w, h, fps, when, samples=24):
    """Pictures at these shares of each shot (still0.jpg, still1.jpg, ... in its folder), to try something out."""
    return run({"shots": shots, "W": w, "H": h, "fps": fps, "engine": engine(), "samples": samples, "bounces": 2, "only": list(when)}, WORKER)


def draw(shots, w, h, fps, samples, timeout=1500):
    """Draws the shots' frames into their folders. Raises BlenderError when any shot failed; finished frames are kept."""
    job = {"shots": shots, "W": w, "H": h, "fps": fps, "engine": engine(), "samples": samples, "bounces": 2}
    return run(job, WORKER, timeout)


def peek(shots, w, h, fps, samples, timeout=900):
    """Single pictures (still0.jpg, still1.jpg ...) of each shot at the shares of it in shot["only"]. [{"ok", "error"}]: one that can't be drawn doesn't stop the rest."""
    job = {"shots": shots, "W": w, "H": h, "fps": fps, "engine": engine(), "samples": samples, "bounces": 2}
    return run(job, WORKER, timeout, strict=False)


def each(shots, go):
    """The clips of these shots. When Blender itself stops in the middle, they go one by one, so one shot never takes the others with it."""
    try:
        return go(shots)
    except BlenderError as e:
        if len(shots) < 2 or not installed():
            return [{"ok": False, "error": str(e)} for _ in shots] if installed() else go(shots)
    out = []
    for k in range(0, len(shots), max(1, len(shots) // 4)):         # in quarters first: usually only one of them has the bad shot
        out += each(shots[k:k + max(1, len(shots) // 4)], go)
        if len(out) >= 3 and all(not c["ok"] for c in out):         # that's Blender, not a shot
            raise BlenderError(out[0]["error"])
    return out


def tried(shots, w, h, fps, samples, timeout=1500):
    """draw() that goes on when a shot can't be drawn: [{"ok", "error"}]."""
    return each(shots, lambda part: run({"shots": part, "W": w, "H": h, "fps": fps, "engine": engine(), "samples": samples, "bounces": 2}, WORKER, timeout, strict=False))


def run(job, worker, timeout=1500, strict=True):
    """One job for a Blender worker script (the cartoon's, or studio/workers/craft3d_worker.py). Same errors as draw()."""
    if RUNNER:
        ans = RUNNER(job)
    else:
        if not installed():
            raise BlenderError("Blender isn't installed yet")
        from studio import engines
        kw = {"creationflags": 0x08000000 | 0x00004000} if os.name == "nt" else {}      # no window, gentle on the computer
        with tempfile.TemporaryDirectory(prefix="jv-blender-", dir=engines.temp_dir()) as tmp:
            pin, pout = Path(tmp) / "in.json", Path(tmp) / "out.json"
            pin.write_text(json.dumps(job), encoding="utf-8")
            env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
            try:
                p = subprocess.run([str(python()), "-I", str(worker), str(pin), str(pout)], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=timeout, cwd=tmp, env=env, **kw)
            except subprocess.TimeoutExpired:
                raise BlenderError(f"drawing took longer than {timeout // 60} minutes")
            if p.returncode != 0 or not pout.exists():
                raise BlenderError("Blender stopped: " + (p.stderr or p.stdout or "no message").strip()[-300:])
            ans = json.loads(pout.read_text(encoding="utf-8"))
    bad = [c for c in ans["clips"] if not c["ok"]]
    if bad and strict:
        raise BlenderError(f"{len(bad)} shot(s) couldn't be drawn: {bad[0]['error']}")
    return ans["clips"]
