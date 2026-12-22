"""The finished video's quality gate. technical() is code and has to pass; look() shows Claude one still per shot next to its
words. A video with a serious problem is kept back with the reason, never put in the ready folder by itself."""
import json
import math

import numpy as np

from builder import ask, db, video_dir

PASS = 6
PROMPT = """These sheets show one still from each shot of a finished 3D cartoon TikTok, in order, numbered. The big word on each
still is a caption that changes with every spoken word. Shot words:
{shots}

You are the last check before it's posted. "major" = a viewer would notice something broken or not understand the joke: a shot
that shows something else than its words, a person cut off or stuck inside furniture, an empty or dark picture, a caption that
can't be read. Taste is not major. The simple cartoon style is wanted.

JSON: {{"score": 1-10, "problems": [{{"shot": number, "level": "major|minor", "what": ""}}]}}"""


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


def sheets(path, shots, folder, per=12):
    """Numbered stills, one per shot (its middle), up to 12 on a sheet."""
    import cv2
    cap, tiles, files = cv2.VideoCapture(str(path)), [], []
    for i, s in enumerate(shots, 1):
        cap.set(cv2.CAP_PROP_POS_MSEC, 1000 * (s["from"] + s["seconds"] * .55))
        ok, f = cap.read()
        t = cv2.resize(f, (270, 480), interpolation=cv2.INTER_AREA) if ok else np.zeros((480, 270, 3), np.uint8)
        cv2.rectangle(t, (0, 0), (54, 34), (0, 0, 0), -1)
        cv2.putText(t, str(i), (6, 26), cv2.FONT_HERSHEY_SIMPLEX, .8, (255, 255, 255), 2)
        tiles.append(t)
    cap.release()
    for k in range(0, len(tiles), per):
        part = tiles[k:k + per] + [np.zeros_like(tiles[0])] * (-len(tiles[k:k + per]) % 6)
        f = folder / f"look_{k // per + 1}.jpg"
        cv2.imwrite(str(f), np.vstack([np.hstack(part[r:r + 6]) for r in range(0, len(part), 6)]))
        files.append(f)
    return files


def look(video_id):
    v = db.video(video_id)
    folder, shots = video_dir(video_id), v["meta"]["shots"]
    pics = sheets(folder / "video.mp4", shots, folder)
    ans = ask.data(PROMPT.format(shots=json.dumps([{"shot": i, "words": s["say"], "meant_to_show": s["shows"]} for i, s in enumerate(shots, 1)])),
                   "video check", images=pics)
    try:
        score = float(ans["score"])
    except (KeyError, TypeError, ValueError):
        from studio.jobs import Transient
        raise Transient("the video check came back without a score")
    probs = [{"shot": p.get("shot"), "level": "major" if p.get("level") == "major" else "minor", "what": str(p.get("what") or "")[:240]}
             for p in ans.get("problems") or [] if isinstance(p, dict)]
    return {"score": score, "problems": probs, "ok": score >= PASS and sum(p["level"] == "major" for p in probs) <= 1}
