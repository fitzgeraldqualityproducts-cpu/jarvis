"""The last check learns Connor's eye (his pick "A", 2027-01-02: "teach the checker your eye").

He marked cartoons 82 and 86 shot by shot. The check and he each found about the same number of shots good (26 and 28 of 45) and agreed on only 23 of them. What he failed and it passed:
the bed drawn inside a couch, and his wife walking through it (86, shots 16 to 20, every mark an 8 or a 9). The ten marks (audit.py) hold a picture against its story; none of them asks
whether the picture itself is broken, and that is what a viewer sees first.

look()      a look of its own at the finished pictures, five bigger stills a shot, for one thing only: what somebody who knows nothing of the story sees as broken (one call for
            the shots the story's look is looking at). As one more list inside the story's look it found too little and too much: on Connor's three cartoons it still passed the bed
            inside the couch (86, shots 16, 18, 20) and failed 19 shots he liked instead of 15 (2027-01-02)
ask()       the same question about each of two versions of a repaired shot
found()     that list from the answer, with what the rehearsal measured and couldn't put right (basics.judge: "goes right through the bed")
problems()  each of them a failure, whatever the marks say; worker._first gives them the first repair turns
kept()      Connor's marks with the check's verdict of that day (eye_marks.json), the fixed test
agreed()    how far a set of failed shots agrees with him
again()     the last look as it is now, once more at a marked cartoon on this computer, held against his marks; it changes nothing about the cartoon
sheets()    numbered pictures of every shot, for marking a cartoon on the phone

`python -m builder.eye` prints where the check stood against him (no Claude calls). `--look 82 86` runs again() (one or two calls a cartoon, on the cartoon PC, never while a
cartoon is being made). `--mark 88 3,5,9` keeps his bad shots of a cartoon (the others good) where the cartoon page shows them. `--sheets 88 [folder]` makes the pictures.
How heavily a story detail counts is not changed here: that moves the pass mark, which is Connor's to decide."""
import json
import re
from pathlib import Path

from builder import db, options, video_dir

FILE = Path(__file__).with_name("eye_marks.json")
WHAT = """somebody standing, walking or reaching THROUGH a bed, couch, table, counter, wall, shut door or another person | a body part inside a thing, or feet sunk into the floor or a seat | two people inside each other |
one piece of furniture standing inside another, doubled, or with parts that don't belong to it sticking out | a hand or arm that goes through what it holds | a thing that jumps to another place, or changes its shape or size, between the stills of one shot though nobody touched it |
something hanging in the air with nothing under it, in nobody's hand and not thrown | a head, arm or leg bent or placed as no body can be"""
NOT = """No glitches: the simple clay style | smoke, steam, fire, water, dust, sweat drops, stars and lines round somebody (they are drawn on purpose) | what somebody wears or carries on the head | something thrown, falling or flying that the words tell of |
something broken, tipped over or in pieces that the words tell of | a pose caught halfway | somebody small, cut off or badly framed | the caption"""
LOOK = """These sheets show a finished 3D cartoon TikTok shot by shot: one row for each shot, with its number on the left and five stills from its start to its end. The big words on them are a caption.
You are not judging the story. Somebody else does that. You look for one thing only: pictures that are BROKEN IN THEMSELVES, in a way no real room or body could be, and that a viewer would notice while it plays:
{what}
{no}
What is said in each shot, only so you know what is meant to be odd in it:
{shots}
Go through the rows one by one and follow each person and each big thing from still to still: where are the feet, what is in front of what, does anybody pass through something. Look at the furniture in the background too: does each piece stand on its own?
Say exactly what goes through or into what, and in which still (1 to 5). "sure": true only when you can point at it in the picture and a viewer would see it; when it may as well be how the camera stands, false. Most shots of a cartoon have none: never make one up.

JSON: {{"glitches": [{{"shot": number, "what": "what is broken in the picture, under 20 words", "sure": true|false}}]}}"""
ASK = """"glitch", for A and for B each: is the picture broken in itself, in a way no real room or body could be? """ + WHAT + """
""" + NOT + """. Say exactly what goes through or into what; empty when there is none, never make one up."""
STILLS = (.08, .3, .5, .7, .92)  # where in a shot the five pictures of the glitch look are taken: she walked through the bed between the three of the other look
WIDE, ROWS = 256, 3             # pixels of one still, and shots on one sheet of it: a sheet over some 1500 pixels is shrunk before Claude sees it, and the gain is gone
THROUGH = re.compile(r"\bgoes right through\b", re.I)
SAID = "the picture itself looks broken: "
PER_SHEET = 5                   # shots on one sheet for the phone
HIGH = 480                      # pixels: one picture on it


def on():
    return bool(options.all()["eye"])


def ask():
    """(the text, the piece for the JSON) a comparison of two versions of a shot asks of each of them, or two empty strings when it's switched off."""
    return (ASK + "\n", ', "glitch": "what is broken in the picture itself, or empty"') if on() else ("", "")


def _line(v, most=160):
    return " ".join(str(v or "").split())[:most]


def _sheets(video, shots, numbers, folder):
    """The sheets of the glitch look: a row of five bigger stills for each of these shots."""
    import cv2
    import numpy as np
    from builder import check
    cap, rows = cv2.VideoCapture(str(video)), []
    try:
        for n in numbers:
            s = shots[n - 1]
            pics = [cv2.resize(f, (WIDE, WIDE * 16 // 9), interpolation=cv2.INTER_AREA) if f is not None else np.zeros((WIDE * 16 // 9, WIDE, 3), np.uint8) for f in check._stills(cap, [s["from"] + s["seconds"] * u for u in STILLS])]
            tag = np.full((WIDE * 16 // 9, 110, 3), 25, np.uint8)
            cv2.putText(tag, str(n), (12, 80), cv2.FONT_HERSHEY_SIMPLEX, 2.0, (255, 255, 255), 4, cv2.LINE_AA)
            rows.append(cv2.hconcat([tag, *pics]))
    finally:
        cap.release()
    files = []
    for k in range(0, len(rows), ROWS):
        files.append(folder / f"eye_{k // ROWS + 1}.jpg")
        cv2.imencode(".jpg", cv2.vconcat(rows[k:k + ROWS]), [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tofile(str(files[-1]))
    return files


def look(shots, numbers, folder):
    """Claude's own look for glitches at these shots of the finished video: one call, with bigger pictures and more of them than the story's look has, and nothing else to judge.
    It is an extra: with no call left for it, or when it fails, the cartoon goes on without it and the log says so."""
    from builder import ask as claude
    if not on() or not numbers:
        return {}
    if not claude.room(2)[0]:                                       # the story's look comes first
        db.log("No Claude call left to look for glitches in the finished pictures.")
        return {}
    try:
        told = "\n".join(json.dumps({"shot": n, "words": shots[n - 1]["say"]}) for n in numbers)
        ans = claude.data(LOOK.format(what=WHAT, no=NOT, shots=told), "glitch check", images=_sheets(folder / "video.mp4", shots, numbers, folder))
    except Exception as e:      # noqa: BLE001 - an extra look never stops a cartoon
        from studio.jobs import QuotaWait
        if isinstance(e, QuotaWait):
            raise
        db.log(f"The look for glitches didn't work ({type(e).__name__}); the cartoon goes on without it.")
        return {}
    return ans if isinstance(ans, dict) else {}


def found(ans, numbers, measured=None):
    """{shot: [what looks broken]} for these shots: what was seen for sure, and what the rehearsal measured. measured = {"shot": its trouble} (meta "rehearsal" "actions")."""
    out = {}
    for r in ans.get("glitches") or [] if on() and isinstance(ans, dict) and isinstance(ans.get("glitches"), list) else []:
        if isinstance(r, dict) and r.get("shot") in numbers and not isinstance(r["shot"], bool) and _line(r.get("what")) and r.get("sure", True) is True:
            out.setdefault(r["shot"], []).append(_line(r["what"]))
    for n in numbers if on() else ():
        for t in str((measured or {}).get(str(n)) or "").split(";"):
            if THROUGH.search(t) and not any(_line(t).lower() in x.lower() for x in out.get(n, [])):
                out.setdefault(n, []).append(_line(t))
    return out


def problems(texts):
    """What the last look says about one shot for them: one failure, which no mark takes back."""
    return [{"weight": "failure", "what": (SAID + "; ".join(texts))[:240], "fault": "position", "glitch": True}] if texts else []


def glitched(seen):
    """The shots a look failed for a glitch."""
    return {p["shot"] for p in (seen or {}).get("problems") or [] if isinstance(p, dict) and p.get("glitch") and p.get("level") == "major" and isinstance(p.get("shot"), int)}


# ------------------------------------------------------------------------------------------ his marks
def kept():
    """{cartoon: {"title", "shots", "bad": [his bad shots], "said", "check": {shot: [passed, marks, what it wrote]}}}: the marks he gave in the thread."""
    try:
        return {int(k): v for k, v in json.loads(FILE.read_text(encoding="utf-8"))["cartoons"].items()}
    except (OSError, ValueError, KeyError):
        return {}


def his(vid, rows=None):
    """{shot: good?} for one cartoon: what he marked on the cartoon page when he did, else what is kept here."""
    rows = kept() if rows is None else rows
    try:
        v = db.video(int(vid))
        meta = (db.loads(v["meta"], {}) if isinstance(v["meta"], str) else v["meta"]) or {} if v else {}
        page = {int(k): bool(g) for k, g in (meta.get("marks") or {}).items()}
    except Exception:       # noqa: BLE001 - no database here, or no such cartoon in it: the kept marks are all there is
        page = {}
    r = rows.get(int(vid))
    return page or ({n: n not in r["bad"] for n in range(1, r["shots"] + 1)} if r else {})


def agreed(mine, failed):
    """{"shots", "his", "check", "agree", "strict": [failed, and he liked them], "mild": [passed, and he didn't]} for his marks {shot: good?} and the shots a check failed."""
    strict, mild = sorted(n for n, good in mine.items() if good and n in failed), sorted(n for n, good in mine.items() if not good and n not in failed)
    return {"shots": len(mine), "his": sum(mine.values()), "check": sum(n not in failed for n in mine), "agree": len(mine) - len(strict) - len(mild), "strict": strict, "mild": mild}


def _told(name, c):
    return (f"{name}: {c['agree']} of {c['shots']} shots the same (he {c['his']} good, the check {c['check']})" + (f"; it failed and he liked {', '.join(map(str, c['strict']))}" if c["strict"] else "")
            + (f"; it passed and he didn't {', '.join(map(str, c['mild']))}" if c["mild"] else "") + ".")


def board(rows=None, looks=None):
    """The fixed test in words: the check of the day against him, and each later look that was kept (again())."""
    rows, out, both, now, was = kept() if rows is None else rows, [], [0, 0], [0, 0, 0, 0], [0, 0, 0, 0]
    for vid, r in sorted(rows.items()):
        mine = {n: n not in r["bad"] for n in range(1, r["shots"] + 1)}
        c = agreed(mine, {int(n) for n, x in r["check"].items() if not x[0]})
        out.append(_told(f"Cartoon {vid}, the check as it was", c))
        both = [both[0] + c["agree"], both[1] + c["shots"]]
        if (looks or {}).get(vid):
            last = agreed(mine, set(looks[vid][-1]["failed"]))
            now = [now[0] + last["agree"], now[1] + last["shots"], now[2] + len(last["strict"]), now[3] + len(last["mild"])]
            was = [0, 0, was[2] + len(c["strict"]), was[3] + len(c["mild"])]
        for x in (looks or {}).get(vid) or []:
            out.append("  " + _told(f"looked at again {x.get('at', '')}".strip(), agreed(mine, set(x["failed"]))) + (f" Glitches it named: {', '.join(map(str, x['glitches']))}." if x.get("glitches") else " It named no glitch."))
    if both[1] and now[1]:
        out.append(f"Looked at again, the newest look of each: {now[0]} of {now[1]} the same ({now[0] / now[1]:.0%}); it failed {now[2]} he liked and passed {now[3]} he didn't (the check as it was: {was[2]} and {was[3]}).")
    return "\n".join(out + [f"Together, the check as it was: {both[0]} of {both[1]} the same ({both[0] / both[1]:.0%}). A coin would get half."] if both[1] else ["No marks are kept."])


def _looks(vid, add=None):
    f = video_dir(vid) / "eye-looks.json"
    try:
        rows = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        rows = []
    if add:
        rows.append(add)
        f.write_text(json.dumps(rows), encoding="utf-8")
    return rows


def again(vid):
    """The last look of today, once more at every shot of a finished cartoon that he marked: which shots it fails now, and which for a glitch. Kept beside the video (eye-looks.json);
    the cartoon, its verdict and its kept looks stay as they are. One call for each 24 shots."""
    import time
    from builder import check
    v = db.video(int(vid))
    if not v or not (video_dir(vid) / "video.mp4").is_file():
        raise ValueError(f"Cartoon {vid} isn't on this computer as a finished video.")
    shots, folder = v["meta"]["shots"], video_dir(vid)
    numbers, got = list(range(1, len(shots) + 1)), {}
    for k in range(0, len(numbers), check.PART):
        got.update(check._part(shots, numbers[k:k + check.PART], folder, (v["meta"].get("rehearsal") or {}).get("actions")))
    failed = sorted(n for n, r in got.items() if any(p["level"] == "major" for p in r["problems"]))
    row = {"at": time.strftime("%Y-%m-%d %H:%M"), "failed": failed, "glitches": sorted(n for n, r in got.items() if any(p.get("glitch") for p in r["problems"])),
           "what": {str(n): "; ".join(p["what"] for p in r["problems"] if p["level"] == "major")[:300] for n, r in got.items() if n in failed}}
    _looks(vid, row)
    return row


def mark(vid, bad):
    """Keeps his marks for a whole cartoon where the cartoon page shows them: these shots bad, every other one good."""
    v = db.video(int(vid))
    n = len((v["meta"].get("shots") or [])) if v else 0
    if not n or any(not 1 <= b <= n for b in bad):
        raise ValueError(f"Cartoon {vid} has {n} shots.")
    db.merge_meta(int(vid), marks={str(i): i not in bad for i in range(1, n + 1)})
    return agreed({i: i not in bad for i in range(1, n + 1)}, {int(p["shot"]) for p in (v["meta"].get("report") or {}).get("problems") or [] if not p.get("ok", True)})


# ------------------------------------------------------------------------------------------ pictures for the phone
def sheets(video, shots, out, name="cartoon"):
    """[files]: every shot of a finished video as its start, middle and end under its number, five shots on a sheet. Nothing on them says what the check thought."""
    import cv2
    import numpy as np
    from builder import check, marks
    cap, rows = cv2.VideoCapture(str(video)), []
    try:
        for i, s in enumerate(shots, 1):
            pics = [cv2.resize(f, (HIGH * 9 // 16, HIGH), interpolation=cv2.INTER_AREA) if f is not None else np.zeros((HIGH, HIGH * 9 // 16, 3), np.uint8) for f in check._stills(cap, [s["from"] + s["seconds"] * u for u in marks.AT])]
            bar = np.full((64, HIGH * 9 // 16 * len(pics), 3), 30, np.uint8)
            cv2.putText(bar, f"{name}  -  Shot {i}", (14, 46), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3, cv2.LINE_AA)
            rows.append(cv2.vconcat([bar, cv2.hconcat(pics)]))
    finally:
        cap.release()
    out, files = Path(out), []
    out.mkdir(parents=True, exist_ok=True)
    for k in range(0, len(rows), PER_SHEET):
        files.append(out / f"{name.lower().replace(' ', '-')}-shots-{k + 1}-to-{min(k + PER_SHEET, len(rows))}.jpg")
        ok, data = cv2.imencode(".jpg", cv2.vconcat(rows[k:k + PER_SHEET]), [cv2.IMWRITE_JPEG_QUALITY, 85])
        data.tofile(str(files[-1]))       # a folder with other letters than English ones in its name, on Windows
    return files


def main(args=None):
    import sys
    args = list(sys.argv[1:] if args is None else args)
    if args[:1] == ["--look"]:
        for vid in map(int, args[1:]):
            again(vid)
        print(board(looks={vid: _looks(vid) for vid in map(int, args[1:])}))
    elif args[:1] == ["--mark"] and len(args) == 3:
        print(_told(f"Cartoon {args[1]}", mark(int(args[1]), [int(x) for x in re.findall(r"\d+", args[2])])))
    elif args[:1] == ["--sheets"] and len(args) >= 2:
        v = db.video(int(args[1]))
        print("\n".join(map(str, sheets(video_dir(args[1]) / "video.mp4", v["meta"]["shots"], args[2] if len(args) > 2 else video_dir(args[1]) / "mark-sheets", f"Cartoon {args[1]}"))))
    elif args:
        print("python -m builder.eye [--look <cartoon> ...] [--mark <cartoon> <bad shots, 3,5,9>] [--sheets <cartoon> [folder]]")
        return 2
    else:
        print(board(looks={vid: _looks(vid) for vid in kept()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
