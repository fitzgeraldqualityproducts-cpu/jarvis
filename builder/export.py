"""Is the finished video really made of the pictures that passed? (Connor, 2026-12-27: a repair is only done when the better picture is in the exported cartoon.)

stamps()   what every shot's approved picture is, exactly: its drawn frames together with its words and its instruction. Change one of them and the shot has to be looked at again (check.py)
verify()   the exported video held against those frames, from beginning to end: the right pictures in the right order at the right time, nothing missing, twice, black or swapped, the words on
           screen, the size, the frame rate and the sound. The strip the words are on is left out of the comparison.
Only looks. No Claude calls, and nothing here changes a video."""
import hashlib
import json
from pathlib import Path

import numpy as np

W, H = 72, 128                  # small is enough to tell two pictures apart, and quick
STRIP = (.53, .71)              # where the words are (compose.CAPTION_Y)
SAME = 7.0                      # two pictures this close, of 255, are the same one after the video's compression
BLACK = 8
RATE = 30


def frames(folder, n):
    """The frames of shot n (from 1), in order: exactly what compose.py reads."""
    return sorted((Path(folder) / "shots" / f"{n - 1:03d}").glob("f*.jpg"))


def stamp(folder, n, shot):
    """The fingerprint of one shot as it is now."""
    h = hashlib.sha1(json.dumps([shot.get(k) for k in ("say", "asks", "shows", "joke", "place", "seconds")], sort_keys=True).encode())
    for f in frames(folder, n):
        h.update(f.read_bytes())
    return h.hexdigest()[:16]


def stamps(folder, shots):
    return {n: stamp(folder, n, s) for n, s in enumerate(shots, 1)}


def _small(img):
    import cv2
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA).astype(np.int16)


def strip_of(shots):
    """Where words can be in this video: the usual strip, wider when a caption left its line for what a shot is about (words.py)."""
    ys = [s["caption_y"] for s in shots or [] if isinstance(s, dict) and s.get("caption_y")]
    return (min(STRIP[0], min(ys) - .09), max(STRIP[1], max(ys) + .09)) if ys else STRIP


def _apart(a, b, strip=STRIP):
    """How different two small pictures are where no words are."""
    lo, hi = int(strip[0] * H), int(strip[1] * H)
    d = np.abs(a - b)
    return float((d[:lo].sum() + d[hi:].sum()) / (d[:lo].size + d[hi:].size))


def verify(path, folder, shots, fps, words=()):
    """{"ok", "problems": [in words], "shots": {number: True/False}, "width", "height", "fps", "seconds", "captions": share of the words seen on screen}.
    shots = [{"from", "seconds", "say"}], fps = drawings a second, words = [[from, to, word]] as they are said."""
    import cv2
    from clipper import media
    p, out, ok = media.probe(str(path)), [], {n: True for n in range(1, len(shots) + 1)}
    if (p["width"], p["height"]) != (1080, 1920):
        out.append(f"it's {p['width']}x{p['height']}, not 1080x1920")
    if abs(p["fps"] - RATE) > .1:
        out.append(f"it has {p['fps']:g} pictures a second, not {RATE}")
    if not p["has_audio"]:
        out.append("it has no sound")
    meant = sum(s["seconds"] for s in shots)
    if abs(p["duration"] - meant) > .3:
        out.append(f"it lasts {p['duration']:.1f} s, its shots {meant:.1f} s")
    at = 0.0
    for n, s in enumerate(shots, 1):
        if abs(s["from"] - at) > .05:
            out.append(f"shot {n} should start at {s['from']:.2f} s, but the shots before it end at {at:.2f} s")
        at += s["seconds"]
    cut = {}
    for n in ok:
        files = frames(folder, n)
        if len(files) < round(shots[n - 1]["seconds"] * fps):
            ok[n] = False
            out.append(f"shot {n} is missing drawn pictures")
        cut[n] = files
    pics, black, swapped, late, strips = {}, [], {}, [], []
    where = strip_of(shots)

    def pic(n, k):
        f = cut[n][min(len(cut[n]) - 1, max(0, k))]
        if (n, f) not in pics:
            for key in [q for q in pics if q[0] < n - 1]:               # only this shot and the one before it are needed
                del pics[key]
            pics[n, f] = _small(cv2.imread(str(f)))
        return pics[n, f]
    r = media.FrameReader(str(path), 0, p["duration"], fps, H * 2, W * 2)
    n, i, seen, wrong = 1, -1, dict.fromkeys(ok, 0), dict.fromkeys(ok, 0)
    try:
        while True:
            raw = r.read()
            if raw is None:
                break
            i += 1
            t = i / fps
            while n < len(shots) and t >= shots[n - 1]["from"] + shots[n - 1]["seconds"] - 1e-6:
                n += 1
            if t >= meant or not cut[n]:
                continue
            f, k = _small(raw), round((t - shots[n - 1]["from"]) * fps)
            own = min(_apart(f, pic(n, q), where) for q in (k, k - 1, k + 1))
            seen[n] += 1
            strips.append((t, _strip(f, pic(n, k), where)))
            if own > SAME:
                before = n > 1 and k == 0 and cut[n - 1] and _apart(f, pic(n - 1, 10 ** 6), where) <= SAME      # one picture of rounding at a cut
                if not before:
                    wrong[n] += 1
            if f.mean() < BLACK and pic(n, k).mean() >= BLACK:
                black.append(n)
    finally:
        r.close()
    for n in ok:
        if not seen[n]:
            ok[n] = False
            out.append(f"shot {n} isn't in the video")
        elif wrong[n] > max(1, .1 * seen[n]):
            ok[n] = False
            swapped[n] = wrong[n]
    firsts = {n: _small(cv2.imread(str(cut[n][len(cut[n]) // 2]))) for n in ok if cut[n]} if swapped else {}
    for n in swapped:                                               # which one is there instead?
        s = shots[n - 1]
        cap = cv2.VideoCapture(str(path))
        cap.set(cv2.CAP_PROP_POS_MSEC, 1000 * (s["from"] + s["seconds"] / 2))
        good, raw = cap.read()
        cap.release()
        there = min(firsts, key=lambda q: _apart(_small(raw), firsts[q], where)) if good and firsts else None
        late.append(f"shot {n} shows other pictures than the ones that were approved" + (f" (those of shot {there})" if there and there != n and _apart(_small(raw), firsts[there], where) <= SAME else ""))
    out += late
    if black:
        out.append("black pictures in " + ", ".join(f"shot {n}" for n in sorted(set(black))))
    said = [(a, b) for a, b, w in (x[:3] for x in words) if any(c.isalnum() for c in str(w)) and b - a > 2.5 / fps]
    shown = [any(d > 0 for t, d in strips if a <= t < b + .2) for a, b in said]
    share = round(sum(shown) / len(shown), 3) if shown else None
    if share is not None and share < .95:
        out.append(f"only {share:.0%} of the words are on the screen")
    twice = _twice(folder, shots)
    out += [f"shots {a} and {b} are the same pictures" for a, b in twice]
    off = offbeat(shots, words)
    out += [f"shot {n} comes {abs(d):.1f} s too {'late' if d > 0 else 'early'} for its words" for n, d in off]
    return {"ok": not out, "problems": out, "shots": {str(n): v for n, v in ok.items()}, "width": p["width"], "height": p["height"], "fps": round(p["fps"], 2), "seconds": round(p["duration"], 2), "captions": share}


def _strip(a, b, strip=STRIP):
    """The share of the words' strip that differs from the drawing: above 0 when words are on it."""
    lo, hi = int(strip[0] * H), int(strip[1] * H)
    share = float((np.abs(a[lo:hi] - b[lo:hi]).max(axis=2) > 60).mean()) * (strip[1] - strip[0]) / (STRIP[1] - STRIP[0])      # as a share of the usual strip, however wide this one is
    return share if share > .004 else 0


def _twice(folder, shots):
    """[(a, b)]: neighbours that are one and the same drawing."""
    marks = {}
    for n in range(1, len(shots) + 1):
        f = frames(folder, n)
        marks[n] = hashlib.sha1(b"".join(x.read_bytes() for x in (f[0], f[len(f) // 2], f[-1]))).hexdigest() if f else None
    return [(n, n + 1) for n in range(1, len(shots)) if marks[n] and marks[n] == marks[n + 1]]


def offbeat(shots, words, most=1.0):
    """[(shot, seconds)]: shots that start clearly away from their first word. An action may start a little early or stay a little longer (make.room)."""
    out, k = [], 0
    for n, s in enumerate(shots, 1):
        if n > 1 and k < len(words) and abs(s["from"] - words[k][0]) > most:
            out.append((n, round(s["from"] - words[k][0], 2)))
        k += len(s["say"].split())
    return out
