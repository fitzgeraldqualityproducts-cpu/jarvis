"""A second real photo in the opening (2026-12-22). Most viewers who leave a Short leave in its first seconds, and the
final review of the re-made Short 94 said why there: "the same lightning photo as frame 1, just zoomed in, so the first
3+ seconds feel static". A long scene with a real photo only ever got closer crops of that one photo.

When the first scene shows a real photo and lasts MIN_SPAN seconds or more, another real photo of the same thing takes
over halfway. It has to pass the same checks as the first one (it shows the thing, isn't almost black, isn't the same
picture) and is on the sheet of the stills check, so no extra Claude call. Without one the opening stays as it was.

OFF until Connor approves a sample: config "opening_second", or `--new-looks` for one run.
"""
from pathlib import Path

MIN_SPAN = 2.6           # an opening shorter than this has no room for two pictures of over a second each
FORCE = False


def on():
    if FORCE:
        return True
    try:
        from studio import config
        return config.general().get("opening_second", False) is True
    except Exception:
        return False


def second(photos):
    """(path, info) of the opening's second photo, or None."""
    got = (photos.get(0) or {}).get("second") if photos else None
    return (Path(str(got["path"])), got["info"]) if got else None


def drop(photos):
    (photos.get(0) or {}).pop("second", None)


def find(scenes, raws, photos, folder):
    """Looks for the second photo and notes it with the first one's (so it goes when that one is replaced). True when
    there is one. Never raises."""
    first = photos.get(0)
    if not on() or not first or first.get("drawn") or first.get("still") or 0 not in raws:
        return False
    try:
        from studio import art, craft, picfix, space, video
        name = str(scenes[0].get("real") or "")
        if not name:
            return False
        used = {str(p.get("id")) for p in photos.values() if p.get("id")}
        path, info = craft.photo(scenes[0], name, folder, used=used)
        if not path:
            return False
        shown = picfix.fingerprint(raws[0])
        for p, i in [(path, info)] + [(o.get("path"), o) for o in info.get("others") or []]:
            if not p or str(i.get("id")) in used or not Path(str(p)).exists():
                continue
            out, frame = Path(folder) / f"framed_01b_{i['id']}_hd.png", {}
            try:
                art.framed_photo(p, out, info=frame, whole=False)
                space.sun_colours(out, name)
            except ValueError:                    # missing-data lines
                continue
            i = dict({k: v for k, v in i.items() if k not in ("others", "path")}, frame=frame)
            if picfix.too_dark(out, craft.OPEN_DARK) or picfix.same(picfix.fingerprint(out), shown) \
                    or not video._photos_that_fit(scenes, {0: (out, i)}):
                continue
            first["second"] = {"path": str(out), "info": i}
            return True
    except Exception as e:
        print(f"(second opening photo skipped: {str(e)[:100]})")
    return False


def shots(scenes, photos, spans, crops):
    """(scenes, crops) with the second photo as the opening's second shot, in place of closer crops of the first."""
    got = second(photos)
    if not got or not spans or spans[0] < MIN_SPAN or not got[0].exists():
        return scenes, crops
    sc = scenes[0]
    one = next((dict(s) for s in sc.get("shots") or [] if isinstance(s, dict)), {"camera": sc.get("camera")})
    two = {"camera": "push-in", "shows": "another real photo of the same thing", "crop": True}
    return ([dict(sc, shots=[one, two])] + list(scenes[1:]),
            {**{k: p for k, p in crops.items() if k[0] != 0}, (0, 1): got[0]})
