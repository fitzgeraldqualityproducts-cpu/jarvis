"""Listens to the recorded lines with numbers instead of ears: is a sentence rushed, flat, cut off, or much louder than the rest? Lines that fail are
recorded once more and the better take is kept. Then the silences go in: between sentences, and before a reveal in the middle of one.

No Claude calls. These numbers find faults; whether a line is funny is still for a person to hear."""
import numpy as np

RUSHED, DRAGS = 5.2, 1.3          # words a second in a sentence of six words or more
FLAT = 1.6                        # semitones the pitch moves (standard deviation); a lively teller is at 2.5 and up
LEVEL = -20.0                     # every sentence's loudness in dB before its own feeling's share
SLACK = .3                        # a take needs to be this much better to replace the first


def _db(x):
    return 20 * float(np.log10(max(1e-6, float(np.sqrt(np.mean(np.square(x))))))) if len(x) else -120.0


def _frames(x, rate, hop=.02):
    h = max(1, int(rate * hop))
    k = len(x) // h
    return np.sqrt(np.mean(x[:k * h].reshape(k, h) ** 2, axis=1) + 1e-12) if k else np.zeros(0)


def level(x):
    """How loud the speech itself is, without the quiet parts around it (dB)."""
    x = np.asarray(x, dtype=np.float32)
    f = _frames(x, 16000)
    if not len(f):
        return -120.0
    loud = f[f > f.max() * .1]
    return 20 * float(np.log10(max(1e-6, float(np.sqrt(np.mean(loud ** 2))))))


def pitch(x, rate):
    """How much the voice goes up and down, in semitones (0 when there's too little voice to tell)."""
    x = np.asarray(x, dtype=np.float32)
    step = max(1, int(rate // 8000))
    x, rate = x[:len(x) // step * step].reshape(-1, step).mean(axis=1), rate / step
    size, hop, out = int(rate * .04), int(rate * .02), []
    lo, hi = int(rate / 380), int(rate / 70)
    top = np.abs(x).max() if len(x) else 0
    for i in range(0, len(x) - 2 * size, hop):
        w = x[i:i + 2 * size]
        if np.abs(w).max() < .12 * top:
            continue
        w = w - w.mean()
        r = np.correlate(w, w[:size], "valid")[:hi + 1]
        if r[0] <= 0 or len(r) <= hi:
            continue
        k = lo + int(np.argmax(r[lo:hi]))
        if r[k] > .55 * r[0]:
            out.append(rate / k)
    if len(out) < 8:
        return 0.0
    semi = 12 * np.log2(np.asarray(out) / np.median(out))
    return round(float(np.std(semi[np.abs(semi) < 9])), 2)          # an octave off is a slip of the measuring


def heard(x, rate, words):
    """One take's numbers and what's wrong with it."""
    x = np.asarray(x, dtype=np.float32).reshape(-1)
    f = _frames(x, rate)
    if not len(f) or f.max() < .003:
        return {"faults": ["silent"], "bad": 9.0, "pace": 0, "pitch": 0}
    voiced = np.flatnonzero(f > f.max() * .05)
    secs = (voiced[-1] - voiced[0] + 1) * .02
    pace, moves, faults, bad = round(words / max(.1, secs), 2), pitch(x, rate), [], 0.0
    if words >= 6 and pace > RUSHED:
        faults.append("rushed")
        bad += 1 + pace - RUSHED
    if words >= 4 and pace < DRAGS:
        faults.append("drags")
        bad += 1 + (DRAGS - pace) * 2
    if words >= 6 and 0 < moves < FLAT:
        faults.append("flat")
        bad += FLAT - moves + .4
    if len(f) > 6 and f[-2:].mean() > .35 * f.max():             # still in the middle of a sound when it stops
        faults.append("cut off")
        bad += 1.5
    if np.mean(np.abs(x) > .985) > .0005:
        faults.append("distorted")
        bad += 1.5
    quiet = f < f.max() * .03
    run = most = 0
    for q in quiet[voiced[0]:voiced[-1] + 1]:
        run = run + 1 if q else 0
        most = max(most, run)
    if most * .02 > .8:
        faults.append("a hole in the middle")
        bad += 1
    return {"faults": faults, "bad": round(bad, 2), "pace": pace, "pitch": moves}


def even(x, gain=0.0):
    """The sentence at the loudness of all the others, plus what its feeling asks for. Never clipped."""
    x = np.asarray(x, dtype=np.float32)
    want = 10 ** ((min(12.0, max(-12.0, LEVEL - level(x))) + gain) / 20)
    top = float(np.abs(x).max()) if len(x) else 0
    return x * min(want, .97 / top if top else 1)


def put_marks(wav, words, marks, rate):
    """(sound, words, what was done): the silences and the leaned-on words from feel.marks(). A silence only goes where the voice is quiet
    anyway, so no word is ever cut in two; when there's no such place, there's no pause."""
    wav, words, done = np.asarray(wav, dtype=np.float32).copy(), [list(w) for w in words], {"pauses": 0, "stressed": 0}
    speech = float(np.percentile(_frames(wav, rate), 90)) if len(wav) else 0
    for n, kind, how in marks:
        if kind == "stress" and n < len(words):
            a, b = int(words[n][0] * rate), int(words[n][1] * rate)
            if b - a > .08 * rate:
                edge = int(.03 * rate)
                curve = np.full(b - a, 10 ** (how / 20), dtype=np.float32)
                curve[:edge], curve[-edge:] = np.linspace(1, curve[0], edge), np.linspace(curve[0], 1, edge)
                piece = wav[a:b] * curve[:len(wav[a:b])]
                top = float(np.abs(piece).max()) if len(piece) else 0
                wav[a:b] = piece * min(1, .97 / top if top else 1)
                done["stressed"] += 1
    for n, kind, how in sorted((m for m in marks if m[1] == "pause"), reverse=True):      # from the back, so the times in front stay right
        if not 0 < n < len(words):
            continue
        a, b = max(0, words[n - 1][1] - .07), words[n][0] + .07
        i, j = int(a * rate), max(int(a * rate) + int(.06 * rate), int(b * rate))
        f = _frames(wav[i:j], rate)
        if not len(f) or f.min() > .12 * speech:
            continue
        cut = i + int((int(np.argmin(f)) + .5) * .02 * rate)
        have = max(0.0, words[n][0] - words[n - 1][1])
        add = how - min(have, how)
        if add < .06:
            continue
        fade = int(.008 * rate)
        wav[cut - fade:cut] *= np.linspace(1, 0, fade)
        wav[cut:cut + fade] *= np.linspace(0, 1, len(wav[cut:cut + fade]))
        wav = np.concatenate([wav[:cut], np.zeros(int(add * rate), dtype=np.float32), wav[cut:]])
        for w in words[n:]:
            w[0], w[1] = round(w[0] + add, 3), round(w[1] + add, 3)
        words[n - 1][1] = min(words[n - 1][1], round(cut / rate, 3))
        done["pauses"] += 1
    return wav, words, done


def summary(rows):
    """The whole voice in a few numbers, for the log and for comparing two videos."""
    good = [r for r in rows if r.get("pace")]
    if not good:
        return {}
    p, m = [r["pace"] for r in good], [r["pitch"] for r in good if r["pitch"]]
    return {"sentences": len(rows), "pace": [min(p), round(float(np.mean(p)), 2), max(p)], "pace_varies": round(float(np.std(p)), 2),
            "pitch": round(float(np.mean(m)), 2) if m else 0, "faults": [[i + 1, *r["faults"]] for i, r in enumerate(rows) if r["faults"]]}
