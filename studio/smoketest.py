"""After-update render test: proves the new code can still build a Short, without asking Claude.

It re-renders the latest finished Short with the classic tools (no AI pictures, Manim, Remotion or music, so it
is quick and needs no graphics card) into a scratch folder, checks the file is a real video of about the right
length, then deletes it. The database is left as it was (render(record=False)), and every file the render
rewrites in the Short's folder (scene pictures, trimmed voice ...) is put back exactly as it was.
Its saved visual plan is reused, so nothing is sent to Claude.

updater.py runs it after installing an update: if this test passed on the old version and fails on the new one,
the update is undone, so a broken update can't waste a day of Claude calls on Shorts that can't be built.
`python -m studio smoke` runs it by hand. Skipped (None) when the studio is off or no finished Short exists."""
import json
import shutil
import time
from pathlib import Path

OUT = "selftest/short.mp4"


def candidate():
    """The latest Short that has a passed script, its narration and a saved visual plan (so no Claude), or None."""
    from studio import db
    for r in db.q("SELECT v.id, v.meta FROM videos v JOIN voiceovers o ON o.video_id=v.id JOIN scripts s ON "
                  "s.video_id=v.id AND s.status='passed' WHERE v.path IS NOT NULL ORDER BY v.id DESC LIMIT 8"):
        try:
            meta = json.loads(r["meta"] or "{}")
        except ValueError:
            continue
        voice = db.one("SELECT path FROM voiceovers WHERE video_id=? ORDER BY id DESC LIMIT 1", r["id"])
        if meta.get("scenes") and voice and voice["path"] and Path(voice["path"]).exists():
            return r["id"]
    return None


def _snapshot(folder, keep):
    """Copies the Short's top-level files (not videos) aside; returns {name: (size, mtime)}."""
    seen = {}
    for f in folder.iterdir():
        if f.is_file():
            st = f.stat()
            seen[f.name] = (st.st_size, st.st_mtime_ns)
            if f.suffix.lower() != ".mp4":
                shutil.copy2(f, keep / f.name)
    return seen


def _restore(folder, keep, seen):
    for f in folder.iterdir():
        if not f.is_file():
            continue
        if f.name not in seen:
            f.unlink(missing_ok=True)                      # made by the test render
        elif (keep / f.name).exists():
            st = f.stat()
            if (st.st_size, st.st_mtime_ns) != seen[f.name]:
                shutil.copy2(keep / f.name, f)
    for name in seen:                                      # anything the render removed comes back too
        if not (folder / name).exists() and (keep / name).exists():
            shutil.copy2(keep / name, folder / name)


def run(progress=lambda s: None):
    """{"ok": True/False/None, "detail": str, "seconds": n}. None = couldn't be tested (not a failure)."""
    from studio import config
    t0 = time.time()
    if not config.enabled():
        return {"ok": None, "detail": "the studio is off on this computer", "seconds": 0}
    from studio import data_dir, engines, health, video
    health.startup()
    vid = candidate()
    if vid is None:
        return {"ok": None, "detail": "no finished Short to test with yet", "seconds": 0}
    import tempfile
    folder = data_dir("videos", str(vid))
    scratch = folder / "selftest"
    keep = Path(tempfile.mkdtemp(prefix="jarvis-smoke-", dir=str(engines.temp_dir() or "") or None))
    seen = _snapshot(folder, keep)
    try:
        # the render writes its video into selftest/; without this folder the final rename always failed
        # (PC log 2026-12-14: 64 runs, never once ok), so a broken update could never be caught and undone
        scratch.mkdir(parents=True, exist_ok=True)
        rep = video.render(vid, progress=progress, engines_override=dict(engines.DEFAULTS), out_name=OUT,
                           record=False)
        out = Path(rep["path"])
        size = out.stat().st_size if out.exists() else 0
        if size < 50_000:
            return {"ok": False, "detail": f"the test video for Short {vid} came out empty ({size} bytes)",
                    "seconds": round(time.time() - t0)}
        if not (5 <= float(rep.get("duration") or 0) <= 120):
            return {"ok": False, "detail": f"the test video for Short {vid} is {rep.get('duration')} s long",
                    "seconds": round(time.time() - t0)}
        return {"ok": True, "detail": f"rebuilt Short {vid} with the classic tools ({rep['duration']} s)",
                "seconds": round(time.time() - t0)}
    except Exception as e:
        return {"ok": False, "detail": f"couldn't rebuild Short {vid}: {type(e).__name__}: {str(e)[:200]}",
                "seconds": round(time.time() - t0)}
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
        try:
            _restore(folder, keep, seen)
        finally:
            shutil.rmtree(keep, ignore_errors=True)


def cli():
    """For selftest/updater: runs in its own process and prints one @@json line."""
    try:
        res = run()
    except Exception as e:
        res = {"ok": False, "detail": f"{type(e).__name__}: {str(e)[:200]}", "seconds": 0}
    print("@@" + json.dumps(res))
    return res
