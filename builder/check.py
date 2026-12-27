"""The finished video's quality gate. technical() is code and has to pass; look() shows Claude one still per shot next to its
words. A video with a serious problem is kept back with the reason, never put in the ready folder by itself."""
import json
import math

import numpy as np

from builder import action, artist, ask, audit, db, diagnose, stage, video_dir

PASS = 6
PROMPT = """These sheets show two or three stills from each shot of a finished 3D cartoon TikTok, in order: 3a is early in shot 3, 3b is later in it. The big
words on each still are a caption that changes with every spoken word. Shot words, who does what, and the feeling meant:
{shots}

You are the last check before it's posted. "major" = a viewer would notice something broken or not understand the joke: a shot
that shows something else than its words, a person cut off or stuck inside furniture, an empty or dark picture, a caption that
can't be read. Taste is not major. The simple cartoon style is wanted.
Go through the shots one by one: does the picture show what the words say? Is the right person there, doing that, with the thing they need, and with a face that
fits? Is it well framed: is the face or the action free and big enough? Do a and b differ, or does somebody stand frozen who shouldn't (a deadpan or stunned moment may be
still)? Does it fit the shots around it (same place, same things, same mess)? Are the same few pictures used over and over? A shot that shows the wrong action is major.
"instruction" = what a viewer has to see in the shot, decided before any camera; "must_be_visible" = who and what for. The right people and things standing around isn't enough: it has to happen.
A shot with "must_show" has three stills: before, during and after an action. Look at them without the words first, then ask:
{questions}
{before}"actions": the shots where an answer is no, with the numbers of those questions. A caption or a pose caught halfway is no reason.
"fault": asset (the kit has no drawing of a thing or place it needs) | relationship (the drawings are there but not joined: beside instead of on, a second person instead of what somebody wears, two of one thing) | camera (right, but hidden, cut off, too small, under the caption) | acting (wrong gesture or face) | plan (it was planned as something else than the instruction: wrong person, thing or place) | timing (right, but too early or too late for its words).
A shot with "must_be_clear" is one the story stands on: when somebody who can't hear the words wouldn't get that from it, it's major.
"missing": what the kit lacks, only for a fault of the kind asset. It can draw {names}
When a shot failed because it needed a thing, place, person or action that isn't among these, name it, at most 3: it will be learned. Framing, planning or a
badly placed prop isn't that: then the list stays empty. Something from this list of its own newer drawings that came out wrong itself also belongs there, by its name, with "wrong": {own}.

{marks}

JSON: {{{audit}"score": 1-10, "problems": [{{"shot": number, "level": "major|minor", "what": "", "fault": "asset|relationship|camera|acting|plan|timing"}}], "relevance": [{{"shot": number, "fits": 1-10}} for the shots under 7 only],
"actions": [{{"shot": number, "no": [question numbers], "what": "what is seen instead, under 25 words"}}], {repairs}"variety": 1-10 (angles, distances, actions), "missing": [{{"shot": number, "kind": "thing|place|person|action|touch", "name": "1-3 plain words", "look": "what it is and looks like, one or two
sentences; for an action or touch what the body and hands do", "wrong": "only for a drawing that exists"}}]}}"""


BEFORE = """THE LAST SHEETS show the shots that were drawn again: "old" is how one looked before, "new" how it looks now, one above the other. It was wrong because:
{why}
"repairs": for each of them, compare the two as if you didn't know which is newer. "better": true only when the new one clearly shows its words better, and what was wrong is gone. "new_problems": what is wrong in the new one and wasn't
in the old one: a second copy of a person, extra furniture, something missing or no longer attached, wrong size, somebody in another place than in the shots around it, a hidden face. A fault the old one has too isn't new.
"serious": true only when a new problem is as bad as what was wrong before, so a viewer is no better off; false for a small flaw in a picture that now shows its words. When you can't tell which is better, "better" is false.
"""
REPAIRS = """"repairs": [{"shot": number, "better": true|false, "new_problems": ["under 15 words"], "serious": true|false}], """


def compared(path, shots, old, folder):
    """Sheets with the old pictures of the shots in old = {number: [files]} above the new ones."""
    import cv2
    cap, rows = cv2.VideoCapture(str(path)), []
    for n, files in old.items():
        s, pair = shots[n - 1], []
        for name in ("old", "new"):
            line = []
            for f, u in zip(files, (.12, .5, .92)):
                if name == "new":
                    cap.set(cv2.CAP_PROP_POS_MSEC, 1000 * (s["from"] + s["seconds"] * u))
                    ok, t = cap.read()
                else:
                    t = cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_COLOR)
                    ok = t is not None
                t = cv2.resize(t, (216, 384), interpolation=cv2.INTER_AREA) if ok else np.zeros((384, 216, 3), np.uint8)
                cv2.rectangle(t, (0, 0), (110, 30), (0, 0, 0), -1)
                cv2.putText(t, f"{n} {name}", (5, 23), cv2.FONT_HERSHEY_SIMPLEX, .7, (255, 255, 255), 2)
                line.append(t)
            pair.append(np.hstack(line))
        rows.append(np.vstack(pair))
    cap.release()
    out = []
    for k in range(0, len(rows), 4):
        part = rows[k:k + 4]
        out.append(folder / f"compare_{k // 4 + 1}.jpg")
        cv2.imwrite(str(out[-1]), np.hstack(part))
    return out


def technical(path, seconds, words):
    """[] or the reasons this file isn't fit to post."""
    from clipper import media
    out, p = [], media.probe(str(path))
    if (p["width"], p["height"]) != (1080, 1920):
        out.append(f"it's {p['width']}x{p['height']}, not 1080x1920")
    if not p.get("has_audio"):
        return out + ["it has no sound"]
    if abs(p["duration"] - seconds) > .3:
        out.append(f"it lasts {p['duration']:.1f} s but the voice needs {seconds:.1f} s")
    wav = path.with_name("check.wav")
    try:
        media.extract_audio(str(path), str(wav), rate=16000)
        x, rate = media.read_wav(wav)
        x = x[:, 0]
        level = 20 * math.log10(max(1e-6, float(np.sqrt(np.mean(x ** 2)))))
        if level < -30:
            out.append("the sound is far too quiet")
        said = [x[int(a * rate):int(b * rate) + 1] for a, b, _ in words]
        silent = sum(1 for s in said if len(s) > 80 and np.abs(s).max() < .01)
        if silent > max(1, .05 * len(words)):
            out.append(f"{silent} words can't be heard")
    finally:
        wav.unlink(missing_ok=True)
    r = media.FrameReader(str(path), 0, p["duration"], 4, 320, 180)
    dark = same = longest = n = 0
    last = None
    try:
        while True:
            f = r.read()
            if f is None:
                break
            n += 1
            small = f[::4, ::4].astype(np.int16)
            dark += small.mean() < 8
            same = same + 1 if last is not None and np.abs(small - last).mean() < .15 else 0
            longest, last = max(longest, same), small
    finally:
        r.close()
    if n < p["duration"] * 4 * .9:
        out.append("part of the picture can't be read")
    if dark > 1:
        out.append(f"the picture is black for about {dark / 4:.1f} s")
    if longest >= 10:
        out.append(f"the picture stands still for about {longest / 4:.1f} s")
    return out


def sheets(path, shots, folder, per=12, at=(.22, .82), acted=(.12, .5, .92)):
    """Numbered stills, an early and a late one per shot and three of an action, up to 24 on a sheet."""
    import cv2
    cap, tiles, files = cv2.VideoCapture(str(path)), [], []
    for i, s in enumerate(shots, 1):
        for u, part in zip(acted if any("action" in p for p in s.get("plan") or []) else at, "abc"):
            cap.set(cv2.CAP_PROP_POS_MSEC, 1000 * (s["from"] + s["seconds"] * u))
            ok, f = cap.read()
            t = cv2.resize(f, (216, 384), interpolation=cv2.INTER_AREA) if ok else np.zeros((384, 216, 3), np.uint8)
            cv2.rectangle(t, (0, 0), (62, 30), (0, 0, 0), -1)
            cv2.putText(t, f"{i}{part}", (5, 23), cv2.FONT_HERSHEY_SIMPLEX, .7, (255, 255, 255), 2)
            tiles.append(t)
    cap.release()
    per *= len(at)
    for k in range(0, len(tiles), per):
        part = tiles[k:k + per] + [np.zeros_like(tiles[0])] * (-len(tiles[k:k + per]) % 6)
        f = folder / f"look_{k // per + 1}.jpg"
        cv2.imwrite(str(f), np.vstack([np.hstack(part[r:r + 6]) for r in range(0, len(part), 6)]))
        files.append(f)
    return files


def look(video_id, old=None, why=None):
    """What the last look says. old = {shot number: [pictures from before its repair]}, why = {number: what was wrong}: those are compared too."""
    v = db.video(video_id)
    folder, shots = video_dir(video_id), v["meta"]["shots"]
    pics = sheets(folder / "video.mp4", shots, folder) + (compared(folder / "video.mp4", shots, old, folder) if old else [])
    ans = ask.data(PROMPT.format(shots=json.dumps([{"shot": i, "words": s["say"], **(s["asks"] if s.get("asks") else {"meant_to_show": s["shows"]}), **({"must_show": s["plan"]} if s.get("plan") else {}), **({"must_be_clear": s["joke"]} if s.get("joke") else {}), **({"feeling": s["feel"]} if s.get("feel") else {})} for i, s in enumerate(shots, 1)]),
                                before=BEFORE.format(why="\n".join(f"{n}: {t}" for n, t in sorted((why or {}).items()))) if old else "", repairs=REPAIRS if old else "",
                                questions="\n".join(f"{n}. {q}" for n, q in enumerate(action.QUESTIONS, 1)), marks=audit.prompt(), audit=audit.JSON, names=stage.names(), own=", ".join(n for k in artist.KINDS for n in artist.ready(k)) or "none yet"),
                   "video check", images=pics)
    try:
        score = float(ans["score"])
    except (KeyError, TypeError, ValueError):
        from studio.jobs import Transient
        raise Transient("the video check came back without a score")
    probs = [{"shot": p.get("shot"), "level": "major" if p.get("level") == "major" else "minor", "what": str(p.get("what") or "")[:240], **({"fault": p["fault"]} if p.get("fault") in diagnose.KINDS else {})}
             for p in ans.get("problems") or [] if isinstance(p, dict)]
    fits = {}
    for r in ans.get("relevance") or [] if isinstance(ans.get("relevance"), list) else []:
        try:
            fits[int(r["shot"])] = float(r["fits"])
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
    for n, x in fits.items():                                   # a picture that has nothing to do with its words is broken, whatever it was called
        if x <= 3 and not any(p["shot"] == n and p["level"] == "major" for p in probs):
            probs.append({"shot": n, "level": "major", "what": next((p["what"] for p in probs if p["shot"] == n), "the picture doesn't show what the words say")})
    marks = audit.tidy(ans, len(shots))
    for n, row in marks.items():                                # the exact mismatch, also when nobody called it a problem
        low = audit.failed(row, bool(shots[n - 1].get("big")))
        if low and not any(p["shot"] == n and p["level"] == "major" for p in probs):
            probs.append({"shot": n, "level": "major", "what": audit.told(row, low)[:240], "fault": audit.FAULT[low[0]]})
    failed = {}
    for r in ans.get("actions") or [] if isinstance(ans.get("actions"), list) else []:
        n, no = (r.get("shot"), r.get("no")) if isinstance(r, dict) else (None, None)
        no = [q for q in no if isinstance(q, int) and 1 <= q <= len(action.QUESTIONS)] if isinstance(no, list) else []
        if not (isinstance(n, int) and 1 <= n <= len(shots) and no and any("action" in p for p in shots[n - 1].get("plan") or [])):
            continue
        failed[n] = no
        if set(no) & set(action.MUST) and not any(p["shot"] == n and p["level"] == "major" for p in probs):      # it doesn't show the action: drawn again
            probs.append({"shot": n, "level": "major", "what": ("the action isn't shown: " + (str(r.get("what") or "") or action.QUESTIONS[no[0] - 1]))[:240]})
    fixes = [{"shot": r["shot"], "better": r.get("better") is True, "new": [str(t)[:120] for t in r.get("new_problems") or [] if t] if isinstance(r.get("new_problems"), list) else [],
              "serious": r.get("serious") is not False}
             for r in (ans.get("repairs") or [] if old and isinstance(ans.get("repairs"), list) else []) if isinstance(r, dict) and r.get("shot") in old]
    return {"score": score, **({"audit": {str(n): r for n, r in marks.items()}, "marks": audit.average(marks)} if marks else {}), **({"repairs": fixes} if old else {}), "problems": probs, "actions": {"shown": sum(any("action" in p for p in s.get("plan") or []) for s in shots), "failed": {str(n): q for n, q in failed.items()}}, "fits": round(sum(fits.get(i, 8.0) for i in range(1, len(shots) + 1)) / max(1, len(shots)), 1), "variety": ans.get("variety"),
            "missing": [m for m in ans.get("missing") or [] if isinstance(m, dict)][:artist.MOST] if isinstance(ans.get("missing"), list) else [], "ok": score >= PASS and sum(p["level"] == "major" for p in probs) <= 1}
