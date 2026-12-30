"""Ears for the game: where in a stream the SOUND says something is happening.

Moments are picked from the words, so on a gaming stream the clipper only found what the streamer talked about
(first real test, Connor's Fortnite stream of 2026-12-29: a clip of him watching team mates while dead, another of
him looking down a scope). A fight is loud in its own way: shots, hits and explosions are short sharp sounds, many a
second, bright (lots of high pitch). Talking, music and a quiet lobby are not. So the stream's sound is measured every
half second for how many sharp, bright bursts it has, against what is usual for that stream, and the busiest runs
are kept as "action".

What it changes: the lines spoken during a run are marked ACTION for the moment finder (moments.transcript_lines),
which is told to prefer them, and a moment gets a few points for lying on one (moments.score, "action"). It never
makes a clip by itself: the look at the screen (clipper.eyes) still decides whether there is something to watch.
No model, no Claude call, about a second per hour of stream. "hear_the_action": false (config.json "clipper") turns
it off."""
import numpy as np

HOP = 0.5                 # seconds per measurement
BRIGHT = 2500             # Hz: above most of a voice's weight
MOST = 40                 # runs kept per video
SHARE = 0.12              # at most this share of a stream may be called action: a signal that is everywhere says nothing


def busy(samples, rate, hop=HOP):
    """How busy the sound is every `hop` seconds: sharp bright bursts per measurement (bigger = more), as a z-score
    against the whole recording. -> numpy array."""
    mono = samples.mean(axis=1) if samples.ndim > 1 else samples
    mono = np.asarray(mono, dtype=np.float32)
    win = 512 if rate <= 24000 else 1024
    step = win // 2
    n = (len(mono) - win) // step
    per = max(1, int(round(hop * rate / step)))
    if n < per * 8:
        return np.zeros(0)
    window = np.hanning(win).astype(np.float32)
    cut = int(BRIGHT * win / rate)
    flux = np.zeros(n, dtype=np.float32)
    prev = None
    for a in range(0, n, 4096):                                   # in blocks: a three-hour stream must fit in memory
        idx = np.arange(a, min(n, a + 4096))
        frames = mono[idx[:, None] * step + np.arange(win)[None, :]] * window
        mag = np.log1p(50.0 * np.abs(np.fft.rfft(frames, axis=1))[:, cut:])
        before = np.vstack([prev if prev is not None else mag[:1], mag[:-1]])
        flux[idx] = np.maximum(mag - before, 0.0).mean(axis=1)    # only what got louder: the start of a sound
        prev = mag[-1:]
    k = n // per
    f = flux[:k * per].reshape(k, per)
    floor = np.median(flux) + 1e-6
    bursts = (f > 3.0 * floor).sum(axis=1) + f.mean(axis=1) / floor      # how many sharp starts + how strong on average
    med = np.median(bursts)
    spread = np.median(np.abs(bursts - med)) * 1.4826 + 1e-6
    return (bursts - med) / spread


def stretches(samples, rate, most=MOST):
    """The runs of busy sound: [(start, end, strength)] in seconds, strongest `most`, in time order."""
    z = busy(samples, rate)
    if len(z) < 40:
        return []
    smooth = np.convolve(np.clip(z, -3.0, 8.0), np.ones(6) / 6.0, mode="same")   # 3 seconds: one bang is not a fight
    bar = max(2.5, float(np.quantile(smooth, 1.0 - SHARE)))
    hot = smooth >= bar
    runs, a = [], None
    for i, h in enumerate(list(hot) + [False]):
        if h and a is None:
            a = i
        elif not h and a is not None:
            runs.append([a, i])
            a = None
    joined = []
    for r in runs:                                                # a breath between two bursts of the same fight
        if joined and r[0] - joined[-1][1] <= int(4 / HOP):
            joined[-1][1] = r[1]
        else:
            joined.append(r)
    out = [(round(a * HOP, 1), round(b * HOP, 1), round(float(smooth[a:b].max()), 1))
           for a, b in joined if (b - a) * HOP >= 3.0]
    out = sorted(out, key=lambda r: -r[2])[:most]
    return sorted(out)


def find(audio_path):
    """stretches() of a sound file the clipper already has. [] when it can't be read."""
    from clipper import media
    try:
        samples, rate = media.read_wav(audio_path)
        return stretches(samples, rate)
    except Exception as e:
        print(f"(clipper: couldn't listen for action: {type(e).__name__}: {str(e)[:120]})")
        return []


def during(runs, start, end, margin=2.0):
    """The strongest run that start..end touches (None if none)."""
    hit = [r for r in runs or [] if r[0] - margin <= end and start <= r[1] + margin]
    return max(hit, key=lambda r: r[2]) if hit else None
