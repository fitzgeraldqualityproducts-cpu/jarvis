"""Listens to the recorded lines with numbers instead of ears: is a sentence rushed, flat, cut off, or in another voice than the ones around it? Every
line is recorded a few times and choose() keeps the takes that sound most like one person telling one story. Then the timing: tempo() nudges a line
faster or slower, tighten() takes out silences nobody would leave, and put_marks() adds the ones the story wants. report() sums the result up.

No Claude calls. These numbers find faults; whether a line is funny is still for a person to hear."""
import re

import numpy as np

RUSHED, DRAGS = 5.2, 1.3          # words a second in a sentence of six words or more
FLAT = 1.6                        # semitones the pitch moves (standard deviation); a lively teller is at 2.5 and up
LEVEL = -20.0                     # every sentence's loudness in dB before its own feeling's share
ROOM = 2.5                        # semitones a line may be off the pitch its feeling asks for before it counts against a take
LEAP = 8.0                        # semitones between two lines in a row; more sounds like somebody else took over
STRETCH = (.85, 1.17)             # a line's tempo is never changed more than this. Connor heard .92 to 1.1 beside it and liked this better (2026-12-24)
WANT = 3.35                       # words a second inside a line, about, before its feeling's tempo
SWING = 1.35                      # a take may be this many times faster or slower than that and keeps its own pace: evening it all out sounded lifeless
TAIL, STRAY = .6, .13             # a stray noise before the first word or after the last: it's shorter than this (s), with at least this much silence before it
LIVELY = 4.5                      # semitones the pitch moves in a line full of feeling; of two good takes the livelier one is kept

ENDING = re.compile(r"[.!?][\"')\u201d\u2019]*$")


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


def tones(x, rate):
    """The voice's pitch in Hz, 50 times a second, only where there's a clear tone; [(frame number, Hz)]."""
    x = np.asarray(x, dtype=np.float32)
    step = max(1, int(rate // 8000))
    x, rate = x[:len(x) // step * step].reshape(-1, step).mean(axis=1), rate / step
    size, hop, out = int(rate * .04), int(rate * .02), []
    lo, hi = int(rate / 380), int(rate / 70)
    top = np.abs(x).max() if len(x) else 0
    for n, i in enumerate(range(0, len(x) - 2 * size, hop)):
        w = x[i:i + 2 * size]
        if np.abs(w).max() < .12 * top:
            continue
        w = w - w.mean()
        r = np.correlate(w, w[:size], "valid")[:hi + 1]
        if r[0] <= 0 or len(r) <= hi:
            continue
        k = lo + int(np.argmax(r[lo:hi]))
        if r[k] > .55 * r[0]:
            out.append((n, rate / k))
    return out


def pitch(x, rate, got=None):
    """How much the voice goes up and down, in semitones (0 when there's too little voice to tell)."""
    hz = [f for _, f in (tones(x, rate) if got is None else got)]
    if len(hz) < 8:
        return 0.0
    semi = 12 * np.log2(np.asarray(hz) / np.median(hz))
    return round(float(np.std(semi[np.abs(semi) < 9])), 2)          # an octave off is a slip of the measuring


def resample(x, rate, to):
    """The same sound at another sample rate. By its frequencies, not by drawing lines between the samples: that added a faint metallic buzz above the
    voice."""
    x = np.asarray(x, dtype=np.float32).reshape(-1)
    n = int(len(x) * to / rate)
    if rate == to or n < 2:
        return x
    tones_, out = np.fft.rfft(x), np.zeros(n // 2 + 1, dtype=complex)
    k = min(len(tones_), len(out))
    out[:k] = tones_[:k]
    return (np.fft.irfft(out, n) * n / len(x)).astype(np.float32)


def soften(x, rate, start=.005, end=.025):
    """A line that comes up out of the silence and goes back into it, instead of clicking on and off."""
    x = np.array(x, dtype=np.float32)
    a, b = min(len(x), int(start * rate)), min(len(x), int(end * rate))
    if a:
        x[:a] *= np.linspace(0, 1, a)
    if b:
        x[-b:] *= np.linspace(1, 0, b)
    return x


def without_tail(x, rate):
    """The line without the last bit of sound after a silence, or None when it has no such bit. The voice sometimes adds a stray syllable after the last
    word; whether this one is stray or a real word is for the listener to say (make._listened)."""
    x = np.asarray(x, dtype=np.float32).reshape(-1)
    f = _frames(x, rate, .01)
    on = np.flatnonzero(f > .04 * f.max()) if len(f) else []
    if len(on) < 20:
        return None
    gaps = np.flatnonzero(np.diff(on) > STRAY * 100)
    gaps = [g for g in gaps if (on[-1] - on[g + 1]) * .01 < TAIL and (on[g] - on[0]) * .01 > .2]
    return x[:int((on[gaps[0]] + 5) * .01 * rate)] if gaps else None


def without_lead(x, rate):
    """The same for a stray syllable before the first word."""
    cut = without_tail(np.asarray(x, dtype=np.float32).reshape(-1)[::-1], rate)
    return None if cut is None else cut[::-1]


def heard(x, rate, words):
    """One take's numbers and what's wrong with it."""
    x = np.asarray(x, dtype=np.float32).reshape(-1)
    f = _frames(x, rate)
    if not len(f) or f.max() < .003:
        return {"faults": ["silent"], "bad": 9.0, "pace": 0, "pitch": 0, "hz": 0, "end": 0}
    voiced = np.flatnonzero(f > f.max() * .05)
    secs = (voiced[-1] - voiced[0] + 1) * .02
    got = tones(x, rate)
    pace, moves, faults, bad = round(words / max(.1, secs), 2), pitch(x, rate, got), [], 0.0
    hz = float(np.median([f for _, f in got])) if len(got) >= 5 else 0.0
    tail = [f for n, f in got if got[-1][0] - n < 15]                  # the last .3 s of voice
    if words >= 6 and pace > RUSHED:
        faults.append("rushed")
        bad += 1 + pace - RUSHED
    if words >= 4 and pace < DRAGS:
        faults.append("drags")
        bad += 1 + (DRAGS - pace) * 2
    if words >= 6 and 0 < moves < FLAT:
        faults.append("flat")
        bad += FLAT - moves + .4
    end = int(np.flatnonzero(f > f.max() * .01)[-1])
    if end > 6 and f[end - 1] > .35 * f.max():                 # still in the middle of a sound when it stops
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
    return {"faults": faults, "bad": round(bad, 2), "pace": pace, "pitch": moves, "hz": round(hz, 1),
            "end": round(12 * float(np.log2(np.median(tail) / hz)), 1) if hz and len(tail) >= 3 else 0}


def _cost(r, line, middle):
    """How far one take is from what its line asks for (0 = just right), and how many semitones it sits above the teller's usual voice."""
    if not r["hz"]:
        return r["bad"] + 1, 0.0
    at, n = 12 * float(np.log2(r["hz"] / middle)), len(line["text"].split())
    cost = r["bad"] + .3 * max(0.0, abs(at - line.get("pitch", 0)) - ROOM)
    last = line["text"].rstrip("\"')\u201d\u2019")[-1:]
    if last == "." and r["end"] > 1:                             # a plain sentence that goes up at the end sounds like reading a list
        cost += .15 * min(6, r["end"] - 1)
    elif last == "!" and r["end"] > 6:                          # and this is a squeal
        cost += .15 * min(8, r["end"] - 6)
    if n >= 6:
        cost += 1.2 * max(0.0, abs(float(np.log2(max(.5, r["pace"]) / (WANT * line.get("tempo", 1))))) - .3)
    if n >= 4:
        cost += .3 * max(0.0, LIVELY - r["pitch"])
    return cost, at


def choose(takes, lines):
    """Which take of each line to keep: [number]. takes = for every line, what heard() said about each of its takes. Not line by line but all together,
    so a line also fits the ones around it: the same person, a moment later."""
    hz = [r["hz"] for row in takes for r in row if r["hz"]]
    middle = float(np.median(hz)) if hz else 150.0
    best = []                                                    # per line, per take: (cost up to here, where it came from, semitones)
    for i, row in enumerate(takes):
        here = []
        for r in row:
            cost, at = _cost(r, lines[i], middle)
            came = min(((c + .25 * max(0.0, abs(at - a) - LEAP), k) for k, (c, _, a) in enumerate(best[-1])), default=(0.0, 0)) if best else (0.0, 0)
            here.append((cost + came[0], came[1], at))
        best.append(here)
    out, k = [], min(range(len(best[-1])), key=lambda j: best[-1][j][0]) if best else 0
    for row in reversed(best):
        out.append(k)
        k = row[k][1]
    return out[::-1]


GOOD = .6                         # a first take that is this near to what its line asks for, clear in every word and no leap away from the line before it, is kept as it is


def weak(first, lines):
    """The lines whose first take leaves something to wish for: [numbers from 0]. first = what heard() said about every line's first take (with "unclear" from the listening).
    Every line used to be recorded three times, a quarter of a cartoon's minutes; a take that is already right gains nothing from two more (Connor's pick, 2026-12-30)."""
    hz = [r["hz"] for r in first if r["hz"]]
    middle = float(np.median(hz)) if hz else 150.0
    out, before = [], None
    for i, (r, line) in enumerate(zip(first, lines)):
        cost, at = _cost(r, line, middle)
        leap = before is not None and r["hz"] and abs(at - before) > LEAP
        if r["faults"] or r.get("unclear") or cost > GOOD or leap or not r["hz"]:
            out.append(i)
            if leap and i and i - 1 not in out:                      # either of the two may be the one that is off
                out.append(i - 1)
        before = at if r["hz"] else before
    return sorted(out)


def tempo(r, line):
    """How much faster (over 1) or slower to play a line: what its feeling asks for. Only a take that came out far too fast or slow for that is
    brought back, to the edge of what is still natural."""
    want = float(line.get("tempo", 1))
    if len(line["text"].split()) >= 6 and r["pace"]:
        off = r["pace"] / WANT
        want *= SWING / off if off > SWING else 1 / SWING / off if off < 1 / SWING else 1
    return round(min(STRETCH[1], max(STRETCH[0], want)), 3)


def even(x, gain=0.0):
    """The sentence at the loudness of all the others, plus what its feeling asks for. Never clipped."""
    x = np.asarray(x, dtype=np.float32)
    want = 10 ** ((min(12.0, max(-12.0, LEVEL - level(x))) + gain) / 20)
    top = float(np.abs(x).max()) if len(x) else 0
    return x * min(want, .97 / top if top else 1)


def tighten(wav, words, most, rate):
    """(sound, words, how many): silences longer than `most` ({number of a word: seconds before it}) made shorter. Only silence is taken out, never sound, and
    a little of it always stays."""
    wav, words = np.asarray(wav, dtype=np.float32), [list(w) for w in words]
    speech = float(np.percentile(_frames(wav, rate), 90)) if len(wav) else 0
    hop, n_cut = .01, 0
    for n in sorted((n for n in most if 0 < n < len(words)), reverse=True):      # from the back, so the times in front stay right
        a, b = max(0.0, words[n - 1][1] - .08), words[n][0] + .08
        i = int(a * rate)
        f = _frames(wav[i:int(b * rate)], rate, hop)
        quiet = f < .05 * speech
        run = end = best = 0
        for k, q in enumerate(quiet):
            run = run + 1 if q else 0
            if run > best:
                best, end = run, k + 1
        extra = best * hop - max(.03, most[n])
        if extra < .04:
            continue
        cut = i + int((end - best / 2) * hop * rate)                 # out of the middle, so both words keep their own ending and start
        h, fade = int(extra * rate / 2), int(.004 * rate)
        front, back = wav[:cut - h].copy(), wav[cut + h:].copy()
        front[-fade:] *= np.linspace(1, 0, len(front[-fade:]))
        back[:fade] *= np.linspace(0, 1, len(back[:fade]))
        wav, gone = np.concatenate([front, back]), 2 * h / rate
        for w in words[n:]:
            w[0], w[1] = round(w[0] - gone, 3), round(w[1] - gone, 3)
        words[n - 1][1] = round(min(words[n - 1][1], words[n][0]), 3)
        n_cut += 1
    return wav, words, n_cut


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


def report(rows, lines, words):
    """What the finished narration is like, and "notes": where it would still sound like a machine. For the log and the page; it never stops a video."""
    out, notes = summary(rows), []
    good = [(r, x) for r, x in zip(rows, lines) if r["hz"]]
    if len(good) < 3:
        return dict(out, notes=notes)
    middle = float(np.median([r["hz"] for r, _ in good]))
    at = [12 * float(np.log2(r["hz"] / middle)) for r, _ in good]
    leaps = [abs(b - a) for a, b in zip(at, at[1:])]
    wild = [i + 1 for i, d in enumerate(leaps) if d > LEAP + 3]
    if len(wild) > max(1, len(good) // 8):
        notes.append(f"the voice jumps to another pitch {len(wild)} times, as if somebody else took over")
    gaps = [round(b[0] - a[1], 3) for a, b in zip(words, words[1:]) if ENDING.search(a[2])]
    odd = sum(b[0] - a[1] > .3 for a, b in zip(words, words[1:]) if not ENDING.search(a[2]) and a[2][-1:] not in ",;:")
    vary = float(np.std(gaps) / max(.05, np.mean(gaps))) if len(gaps) >= 5 else None
    if vary is not None and vary < .2:
        notes.append("the pauses between sentences are all the same length")
    if odd > max(2, len(words) // 60):
        notes.append(f"it stops in the middle of a phrase {odd} times")
    if out.get("pitch") and out["pitch"] < FLAT + .4:
        notes.append("the voice hardly goes up and down")
    loud, held = ([a for a, (_, x) in zip(at, good) if x["feel"] in k] for k in (("panic", "surprise", "excited", "angry"), ("suspense", "drama", "sad", "calm")))
    if len(loud) > 2 and len(held) > 2 and np.mean(loud) < np.mean(held):
        notes.append("the wild moments don't sound any wilder than the quiet ones")
    return dict(out, leap=[round(float(np.mean(leaps)), 1), round(max(leaps), 1)], pause=[round(float(np.mean(gaps)), 2), round(float(np.std(gaps)), 2)] if gaps else None,
                odd_stops=odd, silence=round(1 - sum(b - a for a, b, _ in words) / max(.1, words[-1][1]), 2) if words else None, notes=notes)
