"""A look at the pictures before the long drawing: a quick still or two of every shot, one Claude call that points out the broken
ones, and one more that plans new pictures for those. What the shots needed and nobody could draw is learned first (artist.learn). The new
pictures get one more look, and what is still wrong one more try. It happens once per video. The words and the voice stay.

It's a bonus: when Blender, Claude or the day's calls don't allow it, the video is drawn as planned and check.look() still sees it at the end."""
import json

import numpy as np

from builder import action, artist, ask, audit, beats, blender, db, diagnose, feel, make, openhand, options, quality, stage, write
from studio.jobs import Interrupted

SIZE = (288, 512)            # the stills are for one look on a sheet
SAMPLES = 12
BATCH = 8                    # shots per turn on the graphics card, so the studio never waits long
MOST = 20                    # shots planned again at most, the worst first
KEEP = 4                     # calls left alone while learning: the new plan, the second look, its new plan, and the check of the finished video
CALLS = 3                    # needs this many free calls today: the look, the new plan, and the check of the finished video
TILE = (216, 384)
ACROSS, DOWN = 6, 4          # tiles on a sheet

PROMPT = """These sheets show quick test pictures of a 3D cartoon TikTok, before the real drawing, in story order. The number on a picture is its shot; 3a, 3b and 3c are the
same shot at two or three moments. The words of each shot, its place, and what was planned:
{shots}

Find the shots that would come out broken, while they can still be changed. Broken = a viewer would notice something wrong or wouldn't understand the joke:
- "instruction" says what a viewer has to see, decided before any camera, and "must_be_visible" who and what for. The right people and things standing around isn't enough: it has to happen
- "must_happen": the deed somebody has to be SEEN performing: start, movement, contact, result. A character who only stands near the thing, holds a pose or pulls a face has not done it, and that shot is broken, however good it looks
- "must_show" lists what has to happen, step by step ("before", "action", "after"). In the pictures a to c the right person has to get to the right thing, really touch it, and leave it
  the way "after" says. Someone beside the thing, or a gesture in the air, doesn't count, and neither does something that can only be understood from the words
- a thing somebody uses, or that was attached, moved or broken in an earlier shot, is somewhere else, whole again, or in a hand without having been picked up
- it shows something else than its words: the wrong action, the wrong person, or the thing the words are about is missing
- something covers a mouth or eyes, however small it is (food being eaten may touch the mouth, not hide the face)
- a face or the action is hidden, cut off or far too small, or the camera is inside or behind something
- somebody is stuck in furniture, in a wall or in somebody else, floats, or holds something the wrong way
- the picture is empty, dark, or gives away something the words only bring later

Go through them one by one. These are single moments out of moving pictures: a pose caught halfway, a still scene, soft shadows, grain, or a caption that isn't there yet
are fine, and so is the simple cartoon style. Taste isn't a reason. A picture that only stands in for something is fine when it gets the joke across.

"fault": what kind of mistake it is, decided before anything else, because each is mended in another way: asset (the kit has no drawing of a thing or place it needs) | relationship (the drawings are there but not joined: beside instead of on, a second person instead of what somebody wears, two of one thing) | camera (right, but hidden, cut off, too small, under the caption) | acting (wrong gesture or face) | plan (it was planned as something else than the instruction: wrong person, thing or place) | timing (right, but too early or too late for its words) | character (the wrong person, or one too few or too many) | place (somewhere else than the story is) | continuity (it was left another way in the shots before) | position (wrong spot, distance or direction).
A shot with "must_be_clear" is one the story stands on: look at it first, without its words.
"missing": what the kit lacks, only for a fault of the kind asset. It can draw {names}
When a shot is broken because it needs a thing, place, person or action that isn't among these, name it, at most 3: it will be learned right away. Something that is only a
fixed part of one place (the bathtub in the bathroom) counts as missing when a shot needs it somewhere else, or needs somebody in it. Framing, planning or a badly placed
prop isn't that: then the list stays empty. One of its own newer drawings that came out wrong itself also belongs there, by its name, with "wrong": {own}.

{marks}

JSON: {{{audit}"broken": [{{"shot": number, "what": "what is wrong with the picture, under 30 words", "fault": "asset|relationship|camera|acting|plan|timing|character|place|continuity|position"}}, the worst first], "missing": [{{"shot": number, "kind": "thing|place|person|action|touch",
"name": "1-3 plain words", "look": "what it is and looks like, one or two sentences; for an action or touch what the body and hands do", "wrong": "only for a drawing that exists"}}]}}"""


def moments(shot):
    """When to look, as shares of the shot: once while it's going on, or before and after when something changes halfway."""
    secs = max(.1, shot["seconds"])
    if action.moments(shot):                                   # before, while it's touched, and how it ends
        return action.moments(shot)
    if (beats.happens(shot) or openhand.done(shot)) and secs > .8:                      # something is done in it: is it seen, or does somebody only stand there?
        return [.2, .55, .9]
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
        for part, f in zip("abc" if len(row) > 1 else " ", row):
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


def look(shots, pictures, folder, name="preview"):
    """({shot number: what's wrong}, the worst first, [what the kit has no drawing for], {shot number: what kind of mistake Claude calls it}): one Claude call."""
    rows = [{"shot": i, "words": x["say"], "place": x["place"], "planned": make._shows(x) if x.get("beat") else x["shows"] or make._shows(x), **beats.asks(x), **({"must_show": action.plan(x)} if x.get("action") else {}), **({"must_be_clear": x["joke"]} if x.get("joke") else {}), **({"feeling": x["feel"]} if x.get("feel") else {})}
            for i, x in enumerate(shots, 1) if i in pictures]
    ans = ask.data(PROMPT.format(shots="\n".join(json.dumps(r) for r in rows), marks=audit.prompt(), audit=audit.JSON, names=stage.names(), own=", ".join(n for k in artist.KINDS for n in artist.ready(k)) or "none yet"),
                   "picture check", images=sheets(pictures, folder, name))
    ans, wrong, faults = ans if isinstance(ans, dict) else {}, {}, {}
    missing = [m for m in ans.get("missing") or [] if isinstance(m, dict)][:artist.MOST] if isinstance(ans.get("missing"), list) else []
    for p in ans.get("broken") or [] if isinstance(ans.get("broken"), list) else []:
        n = p.get("shot") if isinstance(p, dict) else None
        if isinstance(n, int) and n in pictures and str(p.get("what") or "").strip():
            wrong.setdefault(n, " ".join(str(p["what"]).split())[:240])
            if p.get("fault") in diagnose.KINDS:
                faults.setdefault(n, p["fault"])
    for n, row in sorted(audit.tidy(ans, len(shots)).items()):      # a low mark is a broken shot too, also when it wasn't on the list
        low = audit.failed(row, bool(shots[n - 1].get("big")), early=True, deed=bool(beats.happens(shots[n - 1]))) if n in pictures else []
        if low and n not in wrong:
            wrong[n] = audit.told(row, low)[:240]
            faults[n] = audit.FAULT[low[0]]
        points = audit.unproven(row, beats.checkpoints(shots[n - 1])) if n in pictures else []
        if points and n not in wrong:                                   # it looks fine, only what it's about isn't in it
            wrong[n], faults[n] = "can't be seen: " + "; ".join(points), "acting"
    return wrong, missing, faults


def _seen(shots, numbers, folder, beat, name):
    """look() at these shots (None = all of them). What was paid for before a restart isn't asked again."""
    files, failed = stills(shots, folder, beat)
    if len(failed) > len(shots) / 2:                           # that's Blender, not the plan
        raise blender.BlenderError(next(iter(failed.values())))
    mine = lambda n: numbers is None or n in numbers      # noqa: E731
    pictures = {i: f for i, f in enumerate(files, 1) if f and mine(i)}
    path, key = folder / f"{name}.json", make._digest([shots, numbers, make._worker_version()])
    beat("Looking at the test pictures" if numbers is None else "Looking at the new pictures")
    found = make._done(path, key)
    if found is None:
        wrong, missing, faults = look(shots, pictures, folder, name) if pictures else ({}, [], {})
        found = make._done(path, key, {"wrong": [[n, what] for n, what in wrong.items()], "missing": missing, "faults": [[n, f] for n, f in faults.items()]})
    wrong = {**{n: "it can't be drawn at all" for n in failed if mine(n)}, **dict(found["wrong"])}
    for n, x in enumerate(shots, 1):                           # measured in the rehearsal: a hand that never gets there, an action nobody can see
        if x.get("trouble") and mine(n):
            wrong[n] = "; ".join(t for t in (wrong.get(n), x["trouble"]) if t)[:300]
    for n in [n for n in wrong if shots[n - 1].get("tried") and n not in failed]:      # clear when it was tried out by itself: another plan can only be a guess again
        wrong.pop(n)
    wrong = dict(sorted(wrong.items(), key=lambda r: not shots[r[0] - 1].get("big")))      # the moments the story stands on first
    return dict(list(wrong.items())[:MOST]), found["missing"], pictures, dict(found.get("faults") or [])


def advised(wrong, missing, faults):
    """What the planner is told per shot: what's wrong, what kind of mistake that is, and so what may change. And the wishes that are left: only a missing drawing is learned."""
    out, wishes = {}, []
    for n, text in wrong.items():
        kind, line = diagnose.advice(text, next((m for m in missing if m.get("shot") == n), None), faults.get(n))
        out[n] = f"{text} {line}".strip()
    for m in missing:
        if not faults.get(m.get("shot")) or faults[m["shot"]] == "asset" or m.get("wrong"):
            wishes.append(m)
    return out, wishes


def _learned(wrong, missing, video_id, beat):
    """Learns to draw what the shots lacked, when today's calls allow it. Returns (what to tell the planner per shot, the new names)."""
    wrong, new = dict(wrong), artist.learn(artist.want(missing, video_id), beat, keep=KEEP, video_id=video_id) if missing else []
    for m in missing:
        n = m.get("shot")
        if artist.bare(m.get("name")) in new and isinstance(n, int) and n in wrong:
            wrong[n] += f" It can be drawn now: use the {m['kind']} \"{artist.bare(m['name'])}\"."
    return wrong, new


def _measured(before, after, numbers, again, v):
    """The script after the last try, with the picture from before wherever the new one measures worse: nobody looks at these again until the video is finished."""
    try:
        old, new = again(before), again(after)
    except Interrupted:
        raise
    except Exception as e:
        db.log(f"The last new pictures weren't measured: {type(e).__name__}: {e}", v["project_id"])
        return after
    back = [n for n in numbers if quality.worse(old[n - 1], new[n - 1])]
    for n in back:
        (a, i), (b, j) = quality.nth(after, n), quality.nth(before, n)
        a["shots"][i] = b["shots"][j]
    if back:
        db.log(f"The last try was no better for {', '.join(f'shot {n}' for n in back)}, so the picture before it stays.", v["project_id"])
    return after


def check(video_id, script, shots, folder, beat=lambda s: None, again=None):
    """The script with better pictures for the shots that would have come out broken, or None when it stays as it is.
    again(script) = its shots, ready to be drawn: with it, the new pictures get a second look, and what is still broken one more try."""
    v = db.video(video_id)
    done = v["meta"].get("preview") or {}
    if not options.all()["preview"] or done and not done.get("recheck") or not feel.directed(script) or blender.RUNNER:
        return None
    new = None
    if not done:
        ok, why = ask.room(CALLS)
        if not ok:
            db.log(f"No picture check before drawing \"{v['title']}\": {why}.", v["project_id"])
            db.merge_meta(video_id, preview={"skipped": "no calls left"})
            return None
        wrong, names = {}, []
        try:
            wrong, missing, pictures, faults = _seen(shots, None, folder, beat, "preview")
            if wrong:
                told, names = _learned(*advised(wrong, missing, faults), video_id, beat)
                beat(f"Planning better pictures for {len(wrong)} shot(s)")
                new = write.reshoot(script, told, images=sheets({n: pictures[n] for n in sorted(wrong) if n in pictures}, folder, "broken"))
        except Interrupted:
            raise
        except Exception as e:
            db.log(f"The picture check before drawing didn't work out: {type(e).__name__}: {e}", v["project_id"])
            db.merge_meta(video_id, preview={"skipped": f"{type(e).__name__}: {e}"[:200], "wrong": wrong})
            return None
        if new:
            db.update("videos", video_id, script=new)
        done = {"wrong": wrong, "changed": bool(new), "learned": names, **({"recheck": sorted(wrong)} if new else {})}
        db.merge_meta(video_id, preview=done)
        db.log(f"Looked at \"{v['title']}\" before drawing it: " + (f"{len(wrong)} shot(s) " + ("get better pictures. " if new else "look weak. ") +
               "; ".join(f"{n}: {t}" for n, t in sorted(wrong.items())) if wrong else "every picture fits.")[:400], v["project_id"])
    if not done.get("recheck"):
        return new
    better, still = None, None
    if again and options.all()["preview_again"] and ask.room(CALLS)[0]:
        try:
            now = new or script
            still, _, pictures, faults = _seen(again(now), done["recheck"], folder, beat, "preview-again")
            if still:
                beat(f"One more try for {len(still)} shot(s)")
                told = {n: f"{t} (The picture before this one was wrong too: {done['wrong'].get(n) or done['wrong'].get(str(n))} So take a different way to show it.) {diagnose.advice(t, None, faults.get(n))[1]}".strip() for n, t in still.items()}
                better = write.reshoot(now, told, images=sheets({n: pictures[n] for n in sorted(still) if n in pictures}, folder, "still-broken"))
        except Interrupted:
            raise
        except Exception as e:                                 # the first new pictures are good enough to go on with
            db.log(f"The second look at the new pictures didn't work out: {type(e).__name__}: {e}", v["project_id"])
        if better:
            better = _measured(now, better, still, again, v)
            db.update("videos", video_id, script=better)
        if still is not None:
            db.log(f"A second look at \"{v['title']}\": " + (f"{len(still)} of the {len(done['recheck'])} new pictures were still wrong" +
                   (" and got one more try. " if better else ". ") + "; ".join(f"{n}: {t}" for n, t in sorted(still.items())) if still else "all the new pictures fit.")[:400], v["project_id"])
    db.merge_meta(video_id, preview={**{k: x for k, x in done.items() if k != "recheck"}, "still": still, "changed_again": bool(better)})
    return better or new
