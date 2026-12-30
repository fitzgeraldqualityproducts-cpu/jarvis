"""Hears laughing, so funny moments can be found (Connor, 2026-12-30: "the clipper should find funny moments too").

Moments are picked from the written-down talk, and speech recognition doesn't write laughter down: in a 2h20m
stream there was not one laugh in the transcript, and the "LOUD" marks were mostly not laughing (5 of 32). A small
free sound model (CED-small audio tagging, run by sherpa-onnx, which Jarvis already has) scores every two seconds
of the sound for laughter. On that stream it took about 3 minutes, gunfire hardly fooled it (1 of its 20 strongest
laughs was at a fight) and it led to four moments of real banter. It is weak where a game plays its own story
scenes with people laughing, so a laugh is only a hint:

  find(audio) -> [[start, end, strength]]   runs of laughter, seconds

What it changes (moments.py): the line spoken at a laugh is marked LAUGH for the moment finder, which is told the
joke is in the half minute before it, and a moment gets a few points for the laughs in it. It never makes a clip
by itself. The model (23 MB) is fetched once into models/ (a 101 MB download from the sherpa-onnx project on
GitHub, the rest is thrown away). No Claude call. "hear_laughs": false (config.json "clipper") turns it off."""
import tarfile
import urllib.request
import wave

from clipper import ROOT

NAME = "sherpa-onnx-ced-small-audio-tagging-2024-04-19"
URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/audio-tagging-models/{NAME}.tar.bz2"
FOLDER = ROOT / "models" / "laughs"
MODEL, LABELS = FOLDER / "model.int8.onnx", FOLDER / "class_labels_indices.csv"
LAUGH = {16, 18, 19, 20, 21}          # Laughter, Giggle, Snicker, Belly laugh, Chuckle (baby laughter left out)
BAR = 0.03                            # 99% of two-second windows of a stream score under 0.013
WINDOW, STEP = 2.0, 1.0
_tagger = []


def download(show=print):
    """Fetches the model once. True when it is there."""
    if MODEL.exists() and MODEL.stat().st_size > 10_000_000 and LABELS.exists():
        return True
    FOLDER.mkdir(parents=True, exist_ok=True)
    tmp = FOLDER / "download.part"
    try:
        show("Downloading the laughter model (101 MB, once)...")
        try:
            import certifi
            import ssl
            ctx = ssl.create_default_context(cafile=certifi.where())
        except Exception:
            ctx = None
        req = urllib.request.Request(URL, headers={"User-Agent": "jarvis-clipper"})
        with urllib.request.urlopen(req, timeout=120, context=ctx) as r, open(tmp, "wb") as f:
            while True:
                chunk = r.read(1 << 16)
                if not chunk:
                    break
                f.write(chunk)
        with tarfile.open(tmp, "r:bz2") as tar:
            for member in tar.getmembers():
                name = member.name.replace("\\", "/").split("/")[-1]
                if member.isfile() and name in (MODEL.name, LABELS.name):
                    with tar.extractfile(member) as src, open(FOLDER / name, "wb") as out:
                        out.write(src.read())
        return MODEL.exists() and LABELS.exists()
    except Exception as e:
        show(f"Couldn't get the laughter model: {type(e).__name__}: {str(e)[:120]}")
        return False
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def available(fetch=True):
    try:
        import sherpa_onnx  # noqa: F401
    except Exception:
        return False
    return download(lambda *_: None) if fetch else MODEL.exists()


def _score(samples, rate):
    """How sure the model is that these samples (float32, mono) hold laughter (0-1)."""
    import sherpa_onnx as so
    if not _tagger:
        _tagger.append(so.AudioTagging(so.AudioTaggingConfig(
            model=so.AudioTaggingModelConfig(ced=str(MODEL), num_threads=2, provider="cpu"),
            labels=str(LABELS), top_k=527)))
    tag = _tagger[0]
    s = tag.create_stream()
    s.accept_waveform(rate, samples)
    return max((e.prob for e in tag.compute(s, 527) if e.index in LAUGH), default=0.0)


def runs(scores, bar=BAR, step=STEP, window=WINDOW, join=3.0):
    """Scores of windows (one every `step` seconds) -> [[start, end, strength]]: the windows at or over the bar,
    joined when under `join` seconds apart. Strength = the scores added up."""
    out = []
    for i, v in enumerate(scores):
        if v < bar:
            continue
        t = i * step
        if out and t - out[-1][3] <= join:
            out[-1][1], out[-1][2], out[-1][3] = t + window, out[-1][2] + float(v), t
        else:
            out.append([t, t + window, float(v), t])
    return [[round(a, 1), round(b, 1), round(s, 3)] for a, b, s, _ in out]


def find(audio_path, score=None, progress=lambda f, d="": None):
    """The laughs in a sound file (the clipper's 16 kHz wav). [] when it can't be done."""
    import numpy as np
    score = score or _score
    try:
        with wave.open(str(audio_path), "rb") as w:
            rate, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
            seconds = int(n / rate - WINDOW)
            got = []
            for t in range(0, max(0, seconds), int(STEP)):
                w.setpos(int(t * rate))
                x = np.frombuffer(w.readframes(int(WINDOW * rate)), np.int16).astype(np.float32) / 32768.0
                if ch > 1:
                    x = x.reshape(-1, ch).mean(axis=1)
                got.append(score(x, rate))
                if t % 300 == 0 and seconds:
                    progress(t / seconds, f"listening for laughs ({t // 60} of {seconds // 60} min)")
        return runs(got)
    except Exception as e:
        print(f"(clipper: couldn't listen for laughs: {type(e).__name__}: {str(e)[:120]})")
        return []


def inside(laughs, start, end):
    """The laughs that start between start and end."""
    return [r for r in laughs or [] if start <= r[0] <= end]
