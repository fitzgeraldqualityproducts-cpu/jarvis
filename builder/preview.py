"""A look at the pictures before the long drawing: a quick still or two of every shot, one Claude call that points out the broken
ones, and one more that plans new pictures for those. It happens once per video. The words and the voice stay.

It's a bonus: when Blender, Claude or the day's calls don't allow it, the video is drawn as planned and check.look() still sees it at the end."""
import json

import numpy as np

from builder import ask, blender, db, feel, make, options, stage, write

SIZE = (288, 512)            # the stills are for one look on a sheet
SAMPLES = 12
BATCH = 8                    # shots per turn on the graphics card, so the studio never waits long
MOST = 20                    # shots planned again at most, the worst first
CALLS = 3                    # needs this many free calls today: the look, the new plan, and the check of the finished video
TILE = (216, 384)
ACROSS, DOWN = 6, 4          # tiles on a sheet

PROMPT = """These sheets show quick test pictures of a 3D cartoon TikTok, before the real drawing, in story order. The number on a picture is its shot; 3a and 3b are the
same shot at two moments. The words of each shot, its place, and what was planned:
{shots}

Find the shots that would come out broken, while they can still be changed. Broken = a viewer would notice something wrong or wouldn't understand the joke:
- it shows something else than its words: the wrong action, the wrong person, or the thing the words are about is missing
- something covers a mouth or eyes, however small it is (food being eaten may touch the mouth, not hide the face)
- a face or the action is hidden, cut off or far too small, or the camera is inside or behind something
- somebody is stuck in furniture, in a wall or in somebody else, floats, or holds something the wrong way
- the picture is empty, dark, or gives away something the words only bring later

Go through them one by one. These are single moments out of moving pictures: a pose caught halfway, a still scene, soft shadows, grain, or a caption that isn't there yet
are fine, and so is the simple cartoon style. Taste isn't a reason. A picture that only stands in for something is fine when it gets the joke across.

JSON: {{"broken": [{{"shot": number, "what": "what is wrong with the picture, under 30 words"}}, the worst first]}}"""


def moments(shot):
    """When to look, as shares of the shot: once while it's going on, or before and after when something changes halfway."""
    secs = max(.1, shot["seconds"])
    turn = max([c.get("next_at") or secs * .45 for c in shot["cast"] if c.get("next")] or [0])
    if turn and secs > .8:
        turn = min(turn, secs - .35) / secs
        return [round(turn * .8, 2), round(turn + (1 - turn) * .7, 2)]
    return [.3, .85] if shot["camera"]["move"] == "pan" else [.6]


def stills(shots, folder, beat=lambda s: None):
    """[[picture files]] per shot, [] for one that couldn't be drawn, and {shot number: why it couldn't}. Pictures already there are used again."""
    from studio import engines
    fps, out, failed, todo = options.all()["draw_fps"], [], {}, []
    for i, x in enumerate(shots):
        here = folder / "preview" / f"{i:03d}"
        order = dict(stage.order(x, x["place"], x["night"], x["seconds"], here, seed=i), only=moments(x))
        key = make._digest([{k: v for k, v in order.items() if k != "out"}, SIZE, SAMPLES, fps, make._worker_version()])
        files = [here / f"still{k}.jpg" for k in range(len(order["only"]))]
        out.append(files)
        if not (make._done(here / "drawn.json", key) and all(f.exists() for f in files)):
            here.mkdir(parents=True, exist_ok=True)
            todo.append((i, order, key))
    for k in range(0, len(todo), BATCH):
        part = todo[k:k + BATCH]
        beat(f"Test pictures: shot {part[0][0] + 1} of {len(shots)}")
        with engines.heavy("the cartoon's test pictures (Blender)"):
            clips = blender.peek([order for _, order, _ in part], *SIZE, fps, SAMPLES)
        for (i, order, key), clip in zip(part, clips):
            if clip["ok"]:
                make._done(folder / "preview" / f"{i:03d}" / "drawn.json", key, True)
            else:
                failed[i + 1], out[i] = clip["error"], []
    return out, failed


def sheets(pictures, folder, name="preview"):
    """The stills with their shot numbers, on as few sheets as it takes. pictures = {shot number: [files]}."""
    import cv2
    tiles, files = [], []
    for n, row in pictures.items():
        for part, f in zip("ab" if len(row) > 1 else " ", row):
            t = cv2.resize(cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_COLOR), TILE, interpolation=cv2.INTER_AREA)
            cv2.rectangle(t, (0, 0), (62, 30), (0, 0, 0), -1)
            cv2.putText(t, f"{n}{part}".strip(), (5, 23), cv2.FONT_HERSHEY_SIMPLEX, .7, (255, 255, 255), 2)
            tiles.append(t)
    per = ACROSS * DOWN
    for k in range(0, len(tiles), per):
        part = tiles[k:k + per]
        part += [np.zeros_like(part[0])] * (-len(part) % ACROSS)
        f = folder / f"{name}_{k // per + 1}.jpg"
        cv2.imwrite(str(f), np.vstack([np.hstack(part[r:r + ACROSS]) for r in range(0, len(part), ACROSS)]))
        files.append(f)
    return files


def look(shots, pictures, folder):
    """{shot number: what's wrong}, the worst first: one Claude call."""
    rows = [{"shot": i, "words": x["say"], "place": x["place"], "planned": x["shows"] or make._shows(x), **({"feeling": x["feel"]} if x.get("feel") else {})}
            for i, x in enumerate(shots, 1) if i in pictures]
    ans = ask.data(PROMPT.format(shots="\n".join(json.dumps(r) for r in rows)), "picture check", images=sheets(pictures, folder))
    wrong = {}
    for p in ans.get("broken") or [] if isinstance(ans, dict) else []:
        n = p.get("shot") if isinstance(p, dict) else None
        if n in pictures and str(p.get("what") or "").strip():
            wrong.setdefault(n, " ".join(str(p["what"]).split())[:240])
    return wrong


def check(video_id, script, shots, folder, beat=lambda s: None):
    """The script with better pictures for the shots that would have come out broken, or None when it stays as it is."""
    from studio.jobs import Interrupted
    v = db.video(video_id)
    if not options.all()["preview"] or v["meta"].get("preview") or not feel.directed(script) or blender.RUNNER:
        return None
    if not ask.room(CALLS)[0]:
        db.log(f"No picture check before drawing \"{v['title']}\": {ask.room(CALLS)[1]}.", v["project_id"])
        db.merge_meta(video_id, preview={"skipped": "no calls left"})
        return None
    new, wrong, seen = None, {}, folder / "preview.json"
    try:
        files, failed = stills(shots, folder, beat)
        if len(failed) > len(shots) / 2:                       # that's Blender, not the plan
            raise blender.BlenderError(next(iter(failed.values())))
        pictures = {i: f for i, f in enumerate(files, 1) if f}
        beat("Looking at the test pictures")
        key = make._digest([shots, make._worker_version()])
        found = make._done(seen, key)                          # a look that was paid for before a restart
        if found is None:
            found = make._done(seen, key, [[n, what] for n, what in look(shots, pictures, folder).items()])
        wrong = {**{n: "it can't be drawn at all" for n in failed}, **dict(found)}
        wrong = dict(list(wrong.items())[:MOST])
        if wrong:
            beat(f"Planning better pictures for {len(wrong)} shot(s)")
            new = write.reshoot(script, wrong, images=sheets({n: pictures[n] for n in sorted(wrong) if n in pictures}, folder, "broken"))
    except Interrupted:
        raise
    except Exception as e:
        db.log(f"The picture check before drawing didn't work out: {type(e).__name__}: {e}", v["project_id"])
        db.merge_meta(video_id, preview={"skipped": f"{type(e).__name__}: {e}"[:200], "wrong": wrong})
        return None
    if new:
        db.update("videos", video_id, script=new)
    db.merge_meta(video_id, preview={"wrong": wrong, "changed": bool(new)})
    db.log(f"Looked at \"{v['title']}\" before drawing it: " + (f"{len(wrong)} shot(s) " + ("get better pictures. " if new else "look weak. ") +
           "; ".join(f"{n}: {t}" for n, t in sorted(wrong.items())) if wrong else "every picture fits.")[:400], v["project_id"])
    return new
