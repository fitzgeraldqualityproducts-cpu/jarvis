"""Moves the cartoon maker from one computer to another, so only ONE of them ever makes cartoons (Connor, 2026-12-28: cartoons first, the Shorts later).

    python -m builder.move export [file.zip]                 on the computer that makes them now
        refuses while a cartoon is being made. Then it switches cartoon making off here for good ("moved_to" in the builder's database: no jobs, no Claude calls, no exam)
        and packs everything the cartoons know: stories, ideas, lessons, learned drawings, settings, the channel's pictures, and the scripts, voices and covers of earlier
        cartoons. The finished videos stay where they are (they are big); "--videos" takes the ones that aren't posted yet along.
    python -m builder.move import file.zip [--replace] [--only-cartoons]      on the new one
        unpacks it with automatic making OFF. --replace puts cartoons that are already here aside. --only-cartoons also switches off what a second Jarvis would do twice on
        the same Claude plan: the Shorts studio, clipper, night school, AI team, routines and self-improvement.
    python -m builder.move undo                              the old computer makes cartoons again (switch the new one off first)
    python -m builder.move status

No sign-in, key or token is ever in the file, and nothing here can post."""
import json
import os
import platform
import shutil
import sqlite3
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from builder import data_dir, db, home, video_dir

FORMAT = 1
NAME = "Jarvis Cartoons.zip"
DATA = ("brand", "drawings", "references")           # folders of the builder that belong to it as they are
KEEP = ("voice.json", "voice.wav", "caption.txt", "cover.jpg", "report.txt")      # of an earlier cartoon, beside its covers
STUDIO = ("engines", "voice_check", "pronounce", "lean_claude", "step_aside", "step_aside_apps")     # the only settings of the studio the cartoons use; never a key or a sign-in
TWICE = {"night_school": False, "predictive": False, "team": False, "self_repair": False, "self_improve": False}


class MoveError(Exception):
    pass


def moved():
    """{"to", "at", "was"} on a computer that gave the cartoons away, else None."""
    return db.get("moved_to") or None


def why():
    """The sentence for the page and for whoever asks for work here, or ""."""
    m = moved()
    return f"the cartoons are made on {m['to']} now" if m else ""


def _config():
    from studio import config
    try:
        return config.CONFIG, json.loads(config.CONFIG.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return config.CONFIG, {}


def _busy():
    from builder import worker
    v = db.one(f"SELECT id, title, state FROM videos WHERE state IN {worker.ACTIVE} LIMIT 1")
    if v:
        return f"cartoon {v['id']} (\"{v['title']}\") is still being made"
    t = db.one("SELECT kind FROM tasks WHERE status IN ('queued','running') LIMIT 1")
    return f"a job is still running ({t['kind']})" if t else ""


def _files(videos):
    """[(file, name in the zip)]"""
    out = [(f, f"data/{f.relative_to(home()).as_posix()}") for d in DATA if (home() / d).is_dir() for f in sorted((home() / d).rglob("*")) if f.is_file()]
    for r in db.q("SELECT id, state FROM videos ORDER BY id"):
        folder = video_dir(r["id"])
        for f in sorted(folder.glob("*")) + sorted(folder.glob("ready/*")) + sorted(folder.glob("covers/*")):
            film = f.suffix == ".mp4"
            if f.is_file() and (videos and r["state"] in ("ready", "held") if film else f.name in KEEP or f.parent.name == "covers"):
                out.append((f, f"videos/{r['id']}/{f.relative_to(folder).as_posix()}"))
    return out


def export(dest=None, to="the other PC", videos=False):
    if moved():
        raise MoveError(f"{why()} already")
    if not db.one("SELECT 1 FROM projects"):
        raise MoveError("there are no cartoons on this computer")
    if _busy():
        raise MoveError(_busy() + "; try again when it's finished (nothing was changed)")
    was = {str(r["id"]): r["running"] for r in db.q("SELECT id, running FROM projects")}
    db.put("moved_to", {"to": to, "at": time.time(), "was": was})
    if _busy():                                                   # one was started this very moment: it goes first
        db.put("moved_to", None)
        raise MoveError(_busy() + "; try again when it's finished (nothing was changed)")
    out = Path(dest) if dest else Path.home() / "Desktop" / NAME
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    try:
        _, cfg = _config()
        s = cfg.get("studio") or {}
        man = {"format": FORMAT, "at": time.time(), "from": platform.node(), "home": str(home()), "running": was,
               "studio": {k: s[k] for k in STUDIO if k in s}, "claude_background_per_day": cfg.get("claude_background_per_day")}
        with tempfile.TemporaryDirectory(prefix="jv-move-") as tmp:
            snap = Path(tmp) / "builder.db"
            a, b = sqlite3.connect(str(db.path())), sqlite3.connect(str(snap))
            a.backup(b)
            a.close(), b.close()
            files = _files(videos)
            with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr("manifest.json", json.dumps(man, indent=1))
                z.write(snap, "builder.db")
                for f, name in files:
                    z.write(f, name)
        part.replace(out)
    except Exception:                                             # no file, no move: this computer keeps the cartoons
        part.unlink(missing_ok=True)
        db.put("moved_to", None)
        raise
    db.log(f"The cartoons moved to {to}. This computer doesn't make any now.")
    return {"file": str(out), "mb": round(out.stat().st_size / 2 ** 20, 1), "files": len(files)}


def _place(name):
    """Where a file from the zip belongs here, or None. Nothing can land outside the builder's folders."""
    kind, _, rest = name.partition("/")
    if kind == "data" and rest.split("/")[0] in DATA:
        base = home()
    elif kind == "videos" and rest.split("/")[0].isdigit():
        vid, _, rest = rest.partition("/")
        base = video_dir(vid)
    else:
        return None
    f = (base / rest).resolve()
    if base.resolve() not in f.parents:
        raise MoveError(f"the file has a bad path in it ({name}), so nothing was unpacked")
    return f


def import_(path, replace=False, only_cartoons=False):
    path = Path(str(path).strip().strip("\"'"))
    if not path.is_file():
        raise MoveError(f"couldn't find {path}")
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "manifest.json" not in names or "builder.db" not in names:
            raise MoveError("that isn't a file with Jarvis's cartoons")
        man = json.loads(z.read("manifest.json"))
        if man.get("format") != FORMAT:
            raise MoveError("that file is from a different Jarvis version; update both computers first")
        if man["from"] == platform.node() and man["home"] == str(home()):
            raise MoveError("that file was made on this computer")
        _check(names)
        if db.one("SELECT 1 FROM projects"):
            if _busy():
                raise MoveError(_busy())
            if not replace:
                raise MoveError("this computer has cartoons already; --replace puts them aside")
        with tempfile.TemporaryDirectory(prefix="jv-move-") as tmp:      # looked at before anything here is touched
            new = Path(z.extract("builder.db", tmp))
            c = sqlite3.connect(str(new))
            ok, version = c.execute("PRAGMA integrity_check").fetchone()[0], c.execute("PRAGMA user_version").fetchone()[0]
            c.close()
            if ok != "ok":
                raise MoveError(f"the database in that file is damaged ({ok[:80]})")
            if version > len(db.MIGRATIONS):
                raise MoveError("that file is from a newer Jarvis; update this computer first")
            _aside()
            shutil.copy2(new, db.path())
        for n in names:
            f = _place(n) if not n.endswith("/") else None
            if f:
                f.parent.mkdir(parents=True, exist_ok=True)
                with z.open(n) as a, open(f, "wb") as b:
                    shutil.copyfileobj(a, b)
    db.put("moved_to", None)
    db.run("UPDATE projects SET running='stopped'")
    db.run("UPDATE videos SET owner=NULL, heartbeat=0")
    db.run("UPDATE tasks SET owner=NULL, heartbeat=0")
    for r in db.q("SELECT key FROM kv WHERE key LIKE 'owed_%'"):      # a cartoon that waited for ideas doesn't start by itself over here
        db.put(r["key"], None)
    for r in db.q("SELECT id, path FROM videos WHERE path IS NOT NULL"):
        film = video_dir(r["id"]) / "video.mp4"
        db.run("UPDATE videos SET path=? WHERE id=?", str(film) if film.is_file() else None, r["id"])
    for r in db.q("SELECT id, path FROM refs WHERE path IS NOT NULL"):
        db.run("UPDATE refs SET path=? WHERE id=?", str(data_dir("references") / r["path"].replace("\\", "/").split("/")[-1]), r["id"])
    _settings(man, only_cartoons)
    db.log(f"The cartoons moved here from {man['from']}. Automatic making is off until it's switched on.")
    return {"from": man["from"], "was_running": man.get("running"), **counts()}


def _check(names):
    """Every name in the zip, before anything is unpacked (without making a folder)."""
    for n in names:
        if n.startswith("/") or "\\" in n or ":" in n or ".." in n.split("/"):
            raise MoveError(f"the file has a bad path in it ({n}), so nothing was unpacked")


def _aside():
    """The builder's own folders here, put beside the new ones. Its videos on another drive are left as they are."""
    db.reset_connections()
    if any(home().iterdir()) if home().is_dir() else False:
        try:
            home().rename(home().with_name(f"builder-before-move-{time.strftime('%Y%m%d-%H%M%S')}"))
        except OSError as e:
            raise MoveError(f"the cartoons here are in use, so close Jarvis first ({e})")
    data_dir()


def _settings(man, only_cartoons):
    file, cfg = _config()
    s = dict(cfg.get("studio") or {})
    s.update(man.get("studio") or {})
    if man.get("claude_background_per_day") is not None:
        cfg["claude_background_per_day"] = man["claude_background_per_day"]
    if only_cartoons:
        s.update(enabled=False, autopilot=False)
        cfg.update(TWICE, clipper=dict(cfg.get("clipper") or {}, enabled=False))
    cfg["studio"] = s
    tmp = file.with_name(file.name + ".tmp")
    tmp.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    os.replace(tmp, file)


def undo():
    m = moved()
    if not m:
        raise MoveError("the cartoons weren't moved away from this computer")
    db.put("moved_to", None)
    db.run("UPDATE projects SET running='stopped'")
    db.log("The cartoons are made on this computer again. Automatic making is off until it's switched on.")
    return m


def counts():
    n = lambda sql: db.one(f"SELECT COUNT(*) n FROM {sql}")["n"]      # noqa: E731
    return {"cartoons": n("videos"), "ideas_waiting": n("ideas WHERE status='new'"), "drafts": n("drafts"), "learned_drawings": n("drawings WHERE recipe IS NOT NULL")}


def main(argv):
    do, rest = (argv or ["status"])[0], [a for a in argv[1:] if not a.startswith("--")]
    try:
        if do == "export":
            to = argv[argv.index("--to") + 1] if "--to" in argv else "the other PC"
            print(json.dumps({**export(next((a for a in rest if a != to), None), to, "--videos" in argv), **counts()}, indent=1))
        elif do == "import" and rest:
            print(json.dumps(import_(rest[0], "--replace" in argv, "--only-cartoons" in argv), indent=1))
        elif do == "undo":
            undo()
            print("This computer makes the cartoons again, with automatic making off.")
        elif do == "status":
            print(json.dumps({"moved": moved(), "busy": _busy() or None, **counts()}, indent=1))
        else:
            print(__doc__)
            return 2
    except MoveError as e:
        print(f"Stopped: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
