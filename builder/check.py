"""The finished video's quality gate. technical() is code and has to pass. look() shows Claude stills of every shot next to its words and its instruction.

Every shot is looked at in the version that is really in the finished video (Connor, 2026-12-27: "do not rely on an earlier image inspection if the scene plan or image has changed since then").
What was seen is kept under the fingerprint of the exact picture, words and instruction (export.stamp), in final-looks.json: a shot that changed in any way has no result any more and is looked at
again, one that didn't costs nothing. So the video can go round as often as its repairs need, and no picture in it is one nobody has seen.

look()      every shot that has no result yet, a part of the video at a time; and all of them in a row, for what only shows from one shot to the next
compare()   a repaired shot next to how it was, without saying which is which
A video with a serious problem is kept back with the reason, never put in the ready folder by itself."""
import hashlib
import json
import math

import numpy as np

from builder import action, artist, ask, audit, beats, continuity, db, diagnose, export, eye, quality, stage, video_dir

PASS = 6
KIND_SAID = {"missing action": "the action isn't shown", "incorrect action": "another action is shown than the words tell", "incomplete action": "the action isn't shown to its end", "incorrect character": "the wrong character does it", "incorrect physical interaction": "they don't really touch or move it"}
PART = 24                       # shots looked at in one call: with a whole video in one, the marks were hasty
PROMPT = """These sheets show two to four stills from each shot of a finished 3D cartoon TikTok, in order: 3a is early in shot 3, 3b is later in it. The big
words on each still are a caption that changes with every spoken word. All its shots, with their words and what was meant:
{shots}

You are the last check before it's posted, and this time you judge {which}. Look at each picture before you read its instruction. The simple cartoon style is wanted.
Go through the shots one by one: does the picture show what the words say? Is the right person there, doing that, with the thing they need, and with a face that
fits? Is it well framed: is the face or the action free and big enough? Do a and b differ, or does somebody stand frozen who shouldn't (a deadpan or stunned moment may be
still)? Does it fit the shots around it (same place, same things, same mess)? A shot that shows the wrong action is a failure.
"instruction" = what a viewer has to see in the shot, decided before any camera; "must_be_visible" = who and what for. The right people and things standing around isn't enough: it has to happen.
The words decide, because they are all a viewer gets besides the picture. When the event the words tell is performed and can be seen, the shot has it, and a detail that only "instruction" or "must_happen" asks for (which finger, which hand, one more gesture before or
after, a crumb of dust) is "minor" at most. When the words' own event isn't seen, or something else is, it's a failure, however many details are right.
"must_happen" = the deed that has to be PERFORMED: somebody starts it, moves, touches the thing, and it changes. A character who is there, beside the right thing, with the right face, has not done it: then questions 3 and 7 are a no.
A shot with "must_show" or "must_happen" has four stills, a to d: how it starts, two moments in between where the picture changes most, and how it ends. Look at them without the words first, then ask:
{questions}
"actions": every shot with "must_show" or "must_happen" where an answer is no, with the numbers of those questions. A caption or a pose caught halfway is no reason.
{weight}
"fault": asset (the kit has no drawing of a thing or place it needs) | relationship (the drawings are there but not joined: beside instead of on, a second person instead of what somebody wears, two of one thing) | camera (right, but hidden, cut off, too small, under the caption) | acting (wrong gesture or face) | plan (it was planned as something else than the instruction: wrong person, thing or place) | timing (right, but too early or too late for its words) | character (the wrong person, or one too few or too many) | place (somewhere else than the story is) | continuity (it was left another way in the shots before) | position (wrong spot, distance or direction).
A shot with "must_be_clear" is one the story stands on: when somebody who can't hear the words wouldn't get that from it, it's critical.
"missing": what the kit lacks, only for a fault of the kind asset. It can draw {names}
When a shot failed because it needed a thing, place, person or action that isn't among these, name it, at most 3: it will be learned. Framing, planning or a
badly placed prop isn't that: then the list stays empty. Something from this list of its own newer drawings that came out wrong itself also belongs there, by its name, with "wrong": {own}.

{marks}
{eye}
JSON: {{{audit}{glitches}"problems": [{{"shot": number, "weight": "critical|failure|minor|style|alternative", "what": "what is seen instead, under 25 words", "fault": "{faults}"}}], "relevance": [{{"shot": number, "fits": 1-10}} for the shots under 7 only],
"actions": [{{"shot": number, "no": [question numbers], "what": "what is seen instead, under 25 words"}}], "missing": [{{"shot": number, "kind": "thing|place|person|action|touch", "name": "1-3 plain words", "look": "what it is and looks like, one or two
sentences; for an action or touch what the body and hands do", "wrong": "only for a drawing that exists"}}]}}"""

WHOLE = """These sheets show a finished 3D cartoon TikTok as a row of pictures, one per shot, in the order they are seen, late in each shot. The big words are a caption. You are the last check before it's posted, and here only the row counts:
each shot was already judged alone.
{shots}
{suspects}
Go through it from the first picture to the last and keep track of the state of the story: where everybody is, what they wear and hold, how dirty they are, what is open, broken, attached or lost, whether it's day or night, and which things lie around.
"continuity": every shot where something changed that nobody changed: a place left without going, a thing in another place or hand, other clothes, a broken thing whole again, a mess that is gone, day in the middle of a night, somebody suddenly there or gone.
A memory or something imagined ("when") may be somewhere else. A new place is fine when the words go there, and so is another camera side of the same room. The simple cartoon style is wanted.
{weight}
"arc": can the one problem be seen at the start, does it visibly get worse, and is the ending's payoff seen? "variety": 1-10 (angles, distances, actions).

JSON: {{"score": 1-10 for the pictures of the whole cartoon as a viewer sees them, "variety": 1-10, "arc": {{"premise": true|false, "escalation": true|false, "payoff": true|false}}, "continuity": [{{"shot": number, "weight": "critical|failure|minor|style|alternative", "what": "what changed, under 25 words"}}]}}"""

COMPARE = """This is the last check before a 3D cartoon TikTok is posted. Some of its shots were drawn twice. The sheets show each of those shots in two versions, A above B, with three moments of each from early to late. The grey bar is where the captions will be:
what lies under it can't be seen. The shots, with what they have to show:
{shots}

Judge A and B each on its own first, as if the other didn't exist, and then say which one a viewer would understand better. You aren't told which is newer, and newer isn't better.
What counts is whether the central action, the right person and the right thing are really seen. A prettier picture that misses them loses against a plain one that has them. A small flaw in the picture that tells its words doesn't make it lose.
"better": "same" only when neither tells it better.
{weight}
"fault" of what is wrong: {faults}
{marks}
{eye}
JSON: {{"pairs": [{{"shot": number, "A": {{"seen": "", "marks": [ten numbers], "proof": [true|false for each checkpoint], "wrong": "what is wrong with it, under 20 words, or empty", "weight": "none|critical|failure|minor|style|alternative", "fault": ""{glitch}}}, "B": {{the same}},
"better": "A|B|same", "why": "the one difference that decides it, under 20 words"}}]}}"""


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


def _tile(img, label, wide=62):
    import cv2
    t = cv2.resize(img, (216, 384), interpolation=cv2.INTER_AREA) if img is not None else np.zeros((384, 216, 3), np.uint8)
    cv2.rectangle(t, (0, 0), (wide, 30), (0, 0, 0), -1)
    cv2.putText(t, label, (5, 23), cv2.FONT_HERSHEY_SIMPLEX, .7, (255, 255, 255), 2)
    return t


def _pasted(tiles, folder, name, across=6, down=4):
    import cv2
    files = []
    for k in range(0, len(tiles), across * down):
        part = tiles[k:k + across * down]
        part += [np.zeros_like(tiles[0])] * (-len(part) % across)
        files.append(folder / f"{name}_{k // (across * down) + 1}.jpg")
        cv2.imwrite(str(files[-1]), np.vstack([np.hstack(part[r:r + across]) for r in range(0, len(part), across)]))
    return files


def _does(s):
    """Is something done in this shot, whether it was planned as an action or only told?"""
    return any("action" in p for p in s.get("plan") or []) or bool((s.get("asks") or {}).get("must_happen"))


def _stills(cap, times):
    """The pictures at these seconds, which come one after the other: jumping to each of them takes half a second in a video of this size."""
    import cv2
    fps, out = cap.get(cv2.CAP_PROP_FPS) or 30, []
    cap.set(cv2.CAP_PROP_POS_MSEC, 1000 * times[0])
    n, ok, f = 0, *cap.read()
    for t in times:
        while ok and n < round((t - times[0]) * fps):
            ok, n = cap.grab(), n + 1
            if ok and n == round((t - times[0]) * fps):
                ok, f = cap.retrieve()
        out.append(f.copy() if ok else None)
    return out


def sheets(path, shots, folder, only=None, name="look", at=(.22, .82), acted=4):
    """Numbered stills out of the finished video, an early and a late one per shot and `acted` of an action, taken when it happens (quality.telling), 24 on a sheet. only = these shot numbers."""
    import cv2
    cap, tiles = cv2.VideoCapture(str(path)), []
    for i, s in enumerate(shots, 1):
        if only is not None and i not in only:
            continue
        moments = quality.when() if len(at) > 1 and _does(s) else at
        pics = _stills(cap, [s["from"] + s["seconds"] * u for u in moments])
        if moments is not at:
            pics = [pics[k] for k in quality.telling(pics, acted)]
        tiles += [_tile(f, f"{i}{part}".strip()) for f, part in zip(pics, "abcdef" if len(pics) > 1 else " ")]
    cap.release()
    return _pasted(tiles, folder, name) if tiles else []


def sides(n, turn):
    """Which version of shot n is A: decided by its number, so it's the same after a restart and nobody can guess it."""
    return ("old", "new") if int(hashlib.sha1(f"{n}/{turn}".encode()).hexdigest(), 16) % 2 else ("new", "old")


def pairs(folder, old, turn):
    """Sheets with both versions of these shots, from their drawings, with the place of the captions marked. old = {number: [three pictures from before]}."""
    import cv2
    from builder import compose
    tiles = []
    for n, files in old.items():
        now, rows = export.frames(folder, n), []
        both = {"old": list(files), "new": quality.looks(now)}
        for letter, which in zip("AB", sides(n, turn)):
            line = [_tile(cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_COLOR), f"{n} {letter}", 90) for f in both[which]]
            for t in line:
                y = int(384 * compose.CAPTION_Y)
                t[y - 16:y + 16, 24:192] = (t[y - 16:y + 16, 24:192] * .35 + 90).astype(np.uint8)
            rows.append(line)
        tiles.append(rows)
    blank, flat = [np.zeros((384, 216, 3), np.uint8)] * 3, []
    for k in range(0, len(tiles), 2):                               # two shots side by side, A above B
        two = tiles[k:k + 2] + [[blank, blank]] * (2 - len(tiles[k:k + 2]))
        flat += two[0][0] + two[1][0] + two[0][1] + two[1][1]
    return _pasted(flat, folder, "compare") if flat else []


# ------------------------------------------------------------------------------------------ what was seen, by the exact picture
def _store(folder, value=None):
    f = folder / "final-looks.json"
    if value is None:
        try:
            return {"shots": {}, "whole": None, "pairs": {}, **json.loads(f.read_text(encoding="utf-8"))}
        except (OSError, ValueError):
            return {"shots": {}, "whole": None, "pairs": {}}
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(value), encoding="utf-8")
    tmp.replace(f)
    return value


def _told(i, s):
    """What the judge is told about one shot."""
    return {"shot": i, "words": s["say"], **(s["asks"] if s.get("asks") else {"meant_to_show": s["shows"]}), **({"must_show": s["plan"]} if s.get("plan") else {}), **({"must_be_clear": s["joke"]} if s.get("joke") else {}), **({"feeling": s["feel"]} if s.get("feel") else {})}


def _points(s):
    return (s.get("asks") or {}).get("checkpoints") or []


def _weight(p):
    return p["weight"] if p.get("weight") in audit.WEIGHTS else "failure" if p.get("level") == "major" else "minor"


def judged(shot, problems, row=None):
    """The problems of one shot, each with its weight, from what was said and what was marked. A failure needs a mark or a checkpoint that failed too; a low mark is one, said or not."""
    out, big, points = [], bool(shot.get("big") or shot.get("joke")), _points(shot)
    lost = audit.unproven(row, points) if row else []
    for p in problems:
        weight = _weight(p)
        if weight in audit.BROKEN and row and audit.works(row, points) and p.get("fault") not in ("continuity", "place", "character") and not p.get("glitch"):
            weight = "minor"                                        # everything that counts is there: no reason to throw the picture away
        out.append({"level": audit.level(weight), "weight": weight, "what": str(p.get("what") or "")[:240], **({"fault": p["fault"]} if p.get("fault") in diagnose.KINDS else {}), **({"glitch": True} if p.get("glitch") else {})})
    if row and not any(p["level"] == "major" for p in out):
        low = audit.failed(row, big, deed=_does(shot))
        if low or lost and (big or len(lost) == len(points)):
            text = "; ".join(t for t in (audit.told(row, low) if low else row["why"], "can't be seen: " + ", ".join(lost) if lost else "") if t)
            out.append({"level": "major", "weight": "critical" if big and (lost or {"narration", "action", "comedy"} & set(low)) else "failure", "what": text[:240], "fault": audit.FAULT[low[0]] if low else "acting"})
    return out


def _part(shots, numbers, folder, measured=None):
    """{shot number: what was seen}: one call about these shots of the finished video. measured = what the rehearsal couldn't put right, by shot (eye.found)."""
    which = "all of them" if len(numbers) == len(shots) else "only the shots in the pictures: " + ", ".join(map(str, numbers)) + "; the others are listed so you know the story"
    look, listed = eye.ask()
    ans = ask.data(PROMPT.format(shots=json.dumps([_told(i, s) for i, s in enumerate(shots, 1)]), which=which, weight=audit.WEIGHT, faults=diagnose.LISTED, eye=look, glitches=listed,
                                 questions="\n".join(f"{n}. {q}" for n, q in enumerate(action.QUESTIONS, 1)), marks=audit.prompt(), audit=audit.JSON, names=stage.names(), own=", ".join(n for k in artist.KINDS for n in artist.ready(k)) or "none yet"),
                   "video check", images=sheets(folder / "video.mp4", shots, folder, numbers))
    ans = ans if isinstance(ans, dict) else {}
    of = lambda key: [r for r in ans.get(key) or [] if isinstance(r, dict) and r.get("shot") in numbers] if isinstance(ans.get(key), list) else []      # noqa: E731
    marks, probs, fits, failed = audit.tidy(ans, len(shots)), {n: [] for n in numbers}, {}, {}
    for p in of("problems"):
        probs[p["shot"]].append(p)
    for r in of("relevance"):
        try:
            fits[r["shot"]] = float(r["fits"])
        except (KeyError, TypeError, ValueError):
            continue
    broken = lambda n: any(_weight(p) in audit.BROKEN for p in probs[n])      # noqa: E731
    for n, x in fits.items():                                   # a picture that has nothing to do with its words is broken, whatever it was called
        if x <= 3 and not broken(n):
            probs[n].append({"weight": "failure", "what": next((p.get("what") for p in probs[n]), "the picture doesn't show what the words say")})
    for r in of("actions"):
        n, no = r["shot"], [q for q in r.get("no") or [] if isinstance(q, int) and 1 <= q <= len(action.QUESTIONS)] if isinstance(r.get("no"), list) else []
        if not no or not _does(shots[n - 1]):
            continue
        failed[n] = no
        if set(no) & set(action.MUST) and not broken(n):        # it doesn't show the action: drawn again
            probs[n].append({"weight": "failure", "what": (KIND_SAID.get(action.kind_of(no), "the action isn't shown") + ": " + (str(r.get("what") or "") or action.QUESTIONS[no[0] - 1]))[:240]})
    for n, texts in eye.found(ans, numbers, measured).items():      # the picture itself is broken, whatever its marks: what a viewer sees first (Connor's marks on 86, shots 16 to 20)
        probs[n] += eye.problems(texts)
    fault = lambda n: next((p.get("fault") for p in probs[n] if _weight(p) in audit.BROKEN and not p.get("glitch")), "")      # noqa: E731
    kinds = {n: k for n in numbers if _does(shots[n - 1]) and (k := action.kind_of(failed.get(n), fault(n)))}
    return {n: {"problems": judged(shots[n - 1], probs[n], marks.get(n)), **({"audit": marks[n]} if n in marks else {}), **({"fits": fits[n]} if n in fits else {}), **({"no": failed[n]} if n in failed else {}), **({"kind": kinds[n]} if n in kinds else {}),
                "missing": of("missing")} for n in numbers}


def _whole(shots, folder):
    """The cartoon as a row of pictures: one call."""
    sus = continuity.breaks(shots)
    rows = [{"shot": i, "words": s["say"], "place": s.get("place"), **({"when": s["asks"]["when"]} if (s.get("asks") or {}).get("when") else {}), **({"left": [p.get("after") or p.get("still") for p in s["plan"]]} if s.get("plan") else {})} for i, s in enumerate(shots, 1)]
    ans = ask.data(WHOLE.format(shots="\n".join(json.dumps(r) for r in rows), weight=audit.WEIGHT, suspects="Look closely at these: " + "; ".join(f"shot {n}: {t}" for n, t in sus.items()) + "\n" if sus else ""),
                   "video check, in a row", images=sheets(folder / "video.mp4", shots, folder, None, "row", (.85,)))
    try:
        score = float(ans["score"])
    except (KeyError, TypeError, ValueError):
        from studio.jobs import Transient
        raise Transient("the video check came back without a score")
    rows = [{"shot": r["shot"], "weight": _weight(r), "what": str(r.get("what") or "")[:240]} for r in (ans.get("continuity") if isinstance(ans.get("continuity"), list) else []) if isinstance(r, dict) and isinstance(r.get("shot"), int) and 1 <= r["shot"] <= len(shots)]
    arc = ans.get("arc") if isinstance(ans.get("arc"), dict) else {}
    return {"score": score, "variety": ans.get("variety"), "continuity": rows, "arc": {k: arc[k] for k in ("premise", "escalation", "payoff") if isinstance(arc.get(k), bool)}}


def look(video_id, whole=True, beat=lambda s: None):
    """What the last look says about the video as it is now. Shots nobody has seen in this version are looked at; the others keep their result.
    whole = also the row of all of them, when it changed since (it's made the first time in any case)."""
    v = db.video(video_id)
    folder, shots = video_dir(video_id), v["meta"]["shots"]
    now, store, measured = export.stamps(folder, shots), _store(folder), (v["meta"].get("rehearsal") or {}).get("actions")
    todo = [n for n, s in now.items() if s not in store["shots"]]
    parts = [todo] if len(todo) <= PART else [todo[k:k + PART] for k in range(0, len(todo), PART)]
    for part in [p for p in parts if p]:
        beat(f"Looking at the finished pictures, shot {part[0]} to {part[-1]}")
        got = _part(shots, part, folder, measured)
        blank = [n for n in part if "audit" not in got[n]]
        if blank and len(blank) < len(part):                    # some shots were passed over: nothing goes out that nobody looked at
            got.update(_part(shots, blank, folder, measured))
        store["shots"].update({now[n]: r for n, r in got.items()})
        _store(folder, store)
    row, key = store["whole"], list(now.values())
    if not row or whole and row["of"] != key:
        beat("Looking at all the pictures in a row")
        row = store["whole"] = dict(_whole(shots, folder), of=key)
        _store(folder, store)
    seen = {n: store["shots"][s] for n, s in now.items()}
    probs = [dict(p, shot=n) for n, r in seen.items() for p in r["problems"]]
    for r in row["continuity"]:                                 # a shot that changed since then was judged again, with its own mark for this
        n = r["shot"]
        if len(row["of"]) == len(key) and row["of"][n - 1] == key[n - 1]:
            level = audit.level(r["weight"])
            if level == "minor" or not any(p["shot"] == n and p["level"] == "major" for p in probs):
                probs.append({"shot": n, "level": level, "weight": r["weight"], "what": r["what"], "fault": "continuity", "row": True})
    marks, failed = {n: r["audit"] for n, r in seen.items() if r.get("audit")}, {str(n): r["no"] for n, r in seen.items() if r.get("no")}
    broken, wishes = {p["shot"] for p in probs if p["level"] == "major"}, {}
    for r in seen.values():
        for m in r.get("missing") or []:
            if m.get("shot") in broken or not broken:
                wishes.setdefault(json.dumps(m, sort_keys=True), m)
    return {"score": row["score"], **({"audit": {str(n): r for n, r in marks.items()}, "marks": audit.average(marks)} if marks else {}), "problems": sorted(probs, key=lambda p: p["shot"]),
            "actions": {"shown": sum(any("action" in p for p in s.get("plan") or []) for s in shots), "failed": failed, "kinds": {str(n): r["kind"] for n, r in seen.items() if r.get("kind")}}, "fits": round(sum(r.get("fits", 8.0) for r in seen.values()) / max(1, len(shots)), 1),
            "variety": row["variety"], "arc": row["arc"], "looked": len(seen), "missing": list(wishes.values())[:artist.MOST],
            "ok": row["score"] >= PASS and sum(p["level"] == "major" for p in probs) <= 1 and not any(p.get("weight") == "critical" for p in probs)}


def compare(video_id, old, turn):
    """{shot number: {"better": "old|new|same", "old": row, "new": row, "why"}} for repaired shots, old = {number: [three pictures from before]}. One call. What it says about the new
    picture is that picture's result from now on, so it isn't looked at twice."""
    v = db.video(video_id)
    folder, shots = video_dir(video_id), v["meta"]["shots"]
    now, store = export.stamps(folder, shots), _store(folder)
    key = hashlib.sha1(json.dumps([turn, {n: now[n] for n in sorted(old)}], sort_keys=True).encode()).hexdigest()[:16]
    if key not in store["pairs"]:
        ans = ask.data(COMPARE.format(shots="\n".join(json.dumps(_told(n, shots[n - 1])) for n in sorted(old)), weight=audit.WEIGHT, faults=diagnose.LISTED, marks=audit.prompt(), eye=eye.ask()[0].replace('"glitches":', '"glitch", for A and for B each:', 1), glitch=', "glitch": "what is broken in the picture itself, or empty"' if eye.on() else ""),
                       "old and new pictures", images=pairs(folder, {n: old[n] for n in sorted(old)}, turn))
        store["pairs"][key], fresh = {}, {}
        for r in ans.get("pairs") or [] if isinstance(ans, dict) and isinstance(ans.get("pairs"), list) else []:
            n = r.get("shot") if isinstance(r, dict) else None
            if n not in old or not all(isinstance(r.get(k), dict) for k in "AB"):
                continue
            got = {}
            for letter, which in zip("AB", sides(n, turn)):
                x = r[letter]
                row = audit.tidy({"audit": [dict(x, shot=n, why=x.get("wrong"))]}, len(shots)).get(n)
                said = [{"weight": _weight(x), "what": x.get("wrong"), "fault": x.get("fault")}] if x.get("wrong") and x.get("weight") != "none" else []
                said += eye.problems([t for t in [eye._line(x.get("glitch"))] if t and eye.on()])      # a new picture that is broken in itself is no repair
                got[which] = {"audit": row, "problems": judged(shots[n - 1], said, row)}
            if not (got["old"]["audit"] and got["new"]["audit"]):
                continue
            pick = dict(zip("AB", sides(n, turn))).get(r.get("better"), "same")
            store["pairs"][key][str(n)] = {**got, "better": pick, "why": str(r.get("why") or "")[:200]}
            fresh[now[n]] = {**got["new"], "missing": []}
        store["shots"].update(fresh)
        _store(folder, store)
    return {int(n): r for n, r in store["pairs"][key].items()}
