"""The exact pictures of the cut that was reviewed, kept for a redo round (Connor, 2026-12-21: faster from script to
finished video, with no loss of quality or consistency).

When the final review flags a scene or two, the Short is rendered again with those pictures redone. Until now that
second render made EVERY picture's choice again from the start (painting, fit, matching, photos, stills check...). The
notes picked up in the first round changed some picture words, so scenes the review had already passed came out
different, a redo round could make a good Short worse, and it took about as long as the first render. Now the
pictures the review looked at are written down, and a redo round starts from them: only the flagged scenes change.

save() notes the pictures at the end of the picture stage; load() gives them back to the render of a redo round, or
None whenever anything doesn't add up (another script, a missing or changed file), and then the render works the way
it always did. Config "reuse_reviewed_pictures": false turns this off."""

import json
from pathlib import Path

FILE = "reviewed_pictures.json"
PATHS = ("painted",)                 # the photo notes that hold a file path
NOT_NOTES = ("blank_scenes", "review_redo", "ending", "repeats", "lookalikes")   # worked out again every render


def on():
    try:
        from studio import config
        return config.general().get("reuse_reviewed_pictures", True) is not False
    except Exception:
        return True


def _stamp(path):
    st = Path(path).stat()
    return [st.st_size, st.st_mtime_ns]


def _round(meta):
    """What this redo round was asked to do ("" outside one), so a render that was cut off picks up its own work."""
    from studio import picfix
    want = picfix.pending(meta)
    if not want:
        return ""
    return json.dumps([(meta or {}).get("redo_round"), (meta or {}).get("text_redo_round"), sorted(want.items())])


def save(folder, script_id, meta, scenes, raws, photos, used):
    """Notes this render's scene pictures. Never raises: without the note the next round works the old way."""
    try:
        files = {str(p) for p in raws.values()} | {str(ph[k]) for ph in photos.values() for k in PATHS if ph.get(k)}
        note = {"script": script_id, "round": _round(meta), "scenes": scenes,
                "raws": {str(k): str(p) for k, p in raws.items()},
                "photos": {str(k): ph for k, ph in photos.items()},
                "used": {k: v for k, v in used.items() if k not in NOT_NOTES},
                "files": {f: _stamp(f) for f in files}}
        tmp = Path(folder) / (FILE + ".tmp")
        tmp.write_text(json.dumps(note, default=str), encoding="utf-8")
        tmp.replace(Path(folder) / FILE)
        return True
    except Exception as e:
        print(f"[studio] the reviewed pictures weren't noted: {str(e)[:100]}")
        try:
            (Path(folder) / FILE).unlink()               # never leave an older cut's note behind
        except OSError:
            pass
        return False


def load(folder, script_id, meta, n_scenes):
    """{"scenes", "raws", "photos", "used", "done"} for a redo round, else None. done: this round's pictures were
    already redone by a render that didn't finish."""
    now = _round(meta)
    if not now or not on():
        return None
    try:
        note = json.loads((Path(folder) / FILE).read_text(encoding="utf-8"))
        raws = {int(k): Path(p) for k, p in note["raws"].items()}
        if note["script"] != script_id or len(note["scenes"]) != n_scenes or sorted(raws) != list(range(n_scenes)):
            return None
        if any(_stamp(f) != s for f, s in note["files"].items()):
            return None
        photos = {int(k): dict(ph) for k, ph in note["photos"].items()}
        for ph in photos.values():
            for k in PATHS:
                if ph.get(k):
                    ph[k] = Path(ph[k])
        return {"scenes": note["scenes"], "raws": raws, "photos": photos, "used": note.get("used") or {},
                "done": note["round"] == now}
    except Exception:
        return None


def redo(video_id, scenes, lines, raws, photos, folder, used, look, meta, judge):
    """Redoes only the scenes the review flagged, with the same checks a new picture always gets. judge(only): the
    stills check for those scenes. Returns their indexes."""
    from studio import picfix
    done = {k - 1 for k in picfix.apply_redo(video_id, scenes, lines, raws, photos, used, look, meta)}
    if done:
        picfix.fix_dark(video_id, scenes, lines, raws, photos, used, look, only=done)
        picfix.fix_lettering(video_id, scenes, lines, raws, photos, used, look, only=done)
        judge(done)
    used["kept_pictures"] = (f"{len(raws) - len(done)} of {len(raws)} pictures are exactly the ones the review saw; "
                             f"redone: {sorted(k + 1 for k in done) or 'none'}")
    return done


def timed_words(folder, audio, text, align, timer):
    """timer(audio, text, align=...) (video.word_times), once per recording: a redo round re-uses the times whisperX
    already found for the same sound and words instead of loading it again."""
    import hashlib
    key = path = None
    try:
        h = hashlib.sha1(f"{align}|{text}|".encode("utf-8"))
        h.update(Path(audio).read_bytes())
        key, path = h.hexdigest(), Path(folder) / "word_times.json"
        got = json.loads(path.read_text(encoding="utf-8"))
        if got.get("key") == key:
            return got["words"], got["timing"]
    except Exception:
        pass
    words, timing = timer(audio, text, align=align)
    if key and "whisperX" in str(timing.get("method")) and not timing.get("note"):    # only the best timing is kept
        try:
            path.write_text(json.dumps({"key": key, "words": words, "timing": timing}), encoding="utf-8")
        except Exception:                         # e.g. no space: timed again next time
            pass
    return words, timing
