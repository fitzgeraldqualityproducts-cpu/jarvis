"""Eyes on the moment: before any clip is made, Claude looks at what is on the screen in the best moments.

Moments are found by reading the transcript, and a transcript can't see. On a gaming stream that picked clips where
the talk sounded good while nothing happened in the game (Connor, 2026-12-29: "bad moments"). So the finalists are
looked at: six small frames from across each moment go on one picture, and one Claude call (all the moments at once,
with the Read tool only, on Connor's plan) says for each what is visibly going on, how much there is to watch (0-10),
whether the picture goes with the words, and whether the screen is dead (a menu, a loading screen, a still picture).

What it changes: a moment with something to watch moves up, one with little moves down (at most 8 points either way,
moments.score), a dead one is turned down with the reason, and so is one the look takes under the channel's pass
mark. If none is left, the best is still offered (marked weak) only when there was something to watch in it. What Claude saw is
kept with the clip ("On screen: ...") and shown with the other reasons. One call per video. If Claude can't be
asked, or the frames can't be read, nothing changes. "look_at_moments": false (config.json "clipper") turns it off."""
import shutil
import tempfile
from pathlib import Path

from clipper import llm, media

FRAMES = 6
TILE = (480, 270)
MOST = 12                # moments looked at in one call (the picks and their stand-ins: a clip that fails its checks
                         # is replaced by the next moment, and on the second real test two such were made unseen)

PROMPT = """You are helping choose YouTube Shorts from a video{kind}. Each moment below was picked from the
transcript alone. Now look at it: each picture shows six frames from across that moment, in order (left to right,
top row first), taken from the full screen of the video.

For each moment say what a viewer would actually SEE, and judge it honestly:
- sees: one short sentence, what is visibly happening across the six frames
- visual: 0-10, how much there is to watch. 0-2 = nothing happens (a menu, a lobby, a loading or waiting screen,
  a still picture, the same view in every frame). 5 = ordinary footage that fits the words. 8-10 = a clear visible
  event or payoff (in a game: a fight, a kill, a death, a win, a fail, a close call; elsewhere: a strong reaction,
  a demonstration, something changing on screen)
- matches: true if what is seen goes with what is said (they shout about a fight and the fight is on screen),
  false if the words are about something the picture doesn't show
- dead: true only if the screen shows nothing worth watching for most of the moment
A moment picked as funny (a joke, banter, a one-liner, a story) is carried by the words: ordinary play on screen, or
the streamer laughing or reacting in the camera box, is enough for it (visual 5 or more, matches true). Only a dead
screen counts against it, and a screen is NOT dead while the streamer is on camera laughing or reacting, even when
the game shows a menu or the screen after a match: the camera is then what is watched.
- note: a few words on why, or ""

{clips}

Return ONLY a JSON array, one entry per moment:
[{{"clip": n, "sees": "...", "visual": 0-10, "matches": bool, "dead": bool, "note": "..."}}]"""


def sheet(path, start, duration, out, n=FRAMES):
    """One picture of n frames spread across start..start+duration of the video (the whole screen, small). Returns out,
    or None when no frame could be read."""
    import cv2
    import numpy as np
    duration = max(1.0, float(duration))
    reader = media.FrameReader(str(path), max(0.0, start), duration, n / duration, max_h=TILE[1], max_w=TILE[0])
    frames = []
    try:
        while len(frames) < n:
            f = reader.read()
            if f is None:
                break
            frames.append(cv2.resize(f, TILE, interpolation=cv2.INTER_AREA))
    finally:
        reader.close()
    if not frames:
        return None
    while len(frames) < n:
        frames.append(np.zeros_like(frames[0]))
    per = (n + 1) // 2
    rows = [np.hstack(frames[i:i + per]) for i in range(0, n, per)]
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 80])
    return out


def _kind(video, channel):
    if (video or {}).get("platform") == "twitch":
        return " (a live stream, most likely a game with the streamer's camera in a small box)"
    return ""


def look(cands, section, video=None, channel=None, log=lambda m: None):
    """Adds c["eyes"] = {"sees", "visual", "matches", "dead", "note"} to the first MOST candidates. section(start, end)
    -> (video file, the file's offset in the video). Returns how many were looked at (0 = nothing changed)."""
    todo = list(cands[:MOST])
    if not todo or not llm.available():
        return 0
    room = Path(tempfile.mkdtemp(prefix="jarvis-clip-eyes-"))
    try:
        seen, blocks, images = [], [], []
        for c in todo:
            try:
                path, offset = section(c["start"], c["end"])
                pic = sheet(path, c["start"] - offset, c["end"] - c["start"], room / f"moment_{len(images)}.jpg")
            except Exception as e:
                log(f"Couldn't get frames of the moment at {c['start']:.0f}s to look at ({type(e).__name__}: {str(e)[:120]}).")
                pic = None
            if not pic:
                continue
            blocks.append(f"MOMENT {len(images)} ({c['end'] - c['start']:.0f}s, picked as: {c.get('category') or 'other'}"
                          + (", laughter is heard in it" if c.get("laughs") else "") + f"), picture {Path(pic).name}\n"
                          f"SAID: {str(c.get('transcript') or '')[:700]}")
            images.append(pic)
            seen.append(c)
        if not images:
            return 0
        try:
            got = llm.look_json(PROMPT.format(kind=_kind(video, channel), clips="\n\n".join(blocks)), images, timeout=360)
        except llm.LLMError as e:
            log(f"Couldn't look at the moments ({str(e)[:160]}); they are ranked from the transcript alone.")
            return 0
        done = 0
        for v in got if isinstance(got, list) else []:
            try:
                c = seen[int(v["clip"])]
                visual = max(0.0, min(10.0, float(v.get("visual", 5))))
            except (KeyError, IndexError, TypeError, ValueError):
                continue
            dead = v.get("dead") is True
            if dead and c.get("laughs") and c.get("category") in moments_spoken():
                dead, visual = False, max(visual, 4.0)       # people are heard laughing: the two best laughs of the test
            c["eyes"] = {"sees": str(v.get("sees") or "")[:240], "visual": visual, "matches": v.get("matches") is not False,   # stream were lost to "dead screen"
                         "dead": dead, "note": str(v.get("note") or "")[:160]}
            done += 1
        return done
    finally:
        shutil.rmtree(room, ignore_errors=True)


def moments_spoken():
    from clipper import moments
    return moments.SPOKEN + ("reaction", "fail")


def judge(cands, channel, learned, report):
    """After look(): scores again, turns down the dead moments (never the last one) and puts the list back in order."""
    from clipper import moments
    for c in cands:
        if c.get("eyes"):
            c["score"] = moments.score(c, channel, learned)
            c["weaknesses"] = moments.weaknesses(c, c.get("measures") or {})
            if c["eyes"].get("sees"):               # shown with the clip's other reasons
                c["check"] = (str(c.get("check") or "") + " On screen: " + c["eyes"]["sees"]).strip()[:500]
    cands = sorted(cands, key=lambda c: -c["score"])
    cut = moments.min_score(channel)

    def why_not(c):
        e = c.get("eyes") or {}
        if e.get("dead"):
            return "nothing to watch on screen: " + (e.get("sees") or e.get("note") or "a still screen")
        if e and c["score"] < cut:            # the look took it under the pass mark (first real stream, 2026-12-30:
            return (f"scored {c['score']:.0f} after a look at the screen, under the {cut:.0f} cut-off"   # two such clips were made anyway)
                    + (": " + e["sees"] if e.get("sees") else ""))
        return ""

    keep = [c for c in cands if not why_not(c)]
    if not keep:                              # one weak clip only when there was at least something to watch in it
        best = [c for c in cands if not (c.get("eyes") or {}).get("dead") and (c.get("eyes") or {}).get("visual", 5) >= 5]
        keep = [dict(best[0], weak=True)] if best else []
        cands = [c for c in cands if not keep or c is not best[0]]
    for c in cands:
        if c not in keep:
            report.setdefault("rejected", []).append({
                "title": c.get("title"), "start": c["start"], "end": c["end"], "score": c["score"],
                "why": why_not(c) or "weaker than the others after a look at the screen"})
    for i, c in enumerate(keep):
        c["rank"] = i + 1
    return keep
