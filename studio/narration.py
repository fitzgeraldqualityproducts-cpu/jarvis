"""Narration: the channel's voice, made on this Mac with Kokoro (free, Apache-2.0, no internet).

narrate(text, out) makes a finished voiceover WAV (48 kHz mono):
    Kokoro (the channel's fixed US voice and speed) -> trim leading/trailing silence
    -> shorten long pauses -> loudness to -14 LUFS, true peak under -1.5 dBTP -> validate
validate(path, text) checks it exists, has the right length for the words, isn't silent or
clipped, and has the expected loudness. A voiceover that fails validation is never used.

The voice and model version are saved with every voiceover, so a later voice change is deliberate
(config "studio": {"voice": ...}) and old videos stay traceable. Jarvis's own voice (bm_george) is
not affected: the studio only borrows the loaded Kokoro model."""
import hashlib
import os
import sys
import time
from pathlib import Path

import numpy as np

from studio import ROOT, config, db, guard

RATE = 48000
TARGET_LUFS = -14.0
VOICES = ("af_heart", "am_michael", "am_puck", "af_bella", "am_fenrir")   # US English voices offered to Connor


class NarrationError(Exception):
    pass


def settings():
    g = config.general()
    return {"voice": g.get("voice") or "af_heart", "speed": float(g.get("voice_speed") or 1.05)}


def _models():
    return ROOT / "models" / "kokoro-v1.0.onnx", ROOT / "models" / "voices-v1.0.bin"


def model_version():
    """A short fingerprint of the installed Kokoro files (size + first MB), saved with each voiceover."""
    h = hashlib.sha256()
    for p in _models():
        if not p.exists():
            return "missing"
        h.update(str(p.stat().st_size).encode())
        with open(p, "rb") as f:
            h.update(f.read(1 << 20))
    return "kokoro-v1.0:" + h.hexdigest()[:12]


_model = None


def _kokoro():
    global _model
    if _model is None:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        try:
            import voice as jarvis_voice                 # share Jarvis's loaded model (saves ~300 MB of memory)
            _model = jarvis_voice.kokoro_model()
        except Exception:
            from kokoro_onnx import Kokoro
            onnx, voices = _models()
            if not onnx.exists():
                raise NarrationError("Kokoro's model files aren't in the models folder")
            _model = Kokoro(str(onnx), str(voices))
    return _model


SYNTH = None           # tests swap this for a fake: (text, voice, speed) -> (samples, rate)


def _synth(text, voice, speed):
    if SYNTH:
        return SYNTH(text, voice, speed)
    return _kokoro().create(text, voice=voice, speed=speed, lang="en-us")


def _resample(x, rate, to=RATE):
    if rate == to or not len(x):
        return x.astype(np.float32)
    n = int(round(len(x) * to / rate))
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def tidy(samples, rate, max_pause=0.45, edge=0.12, hold=(), hold_pause=0.0):
    """Trims silence at both ends (keeping `edge` s) and shortens pauses longer than max_pause. `hold`: times (s)
    where a line starts that has a dramatic pause before it (the peak line, voice emotion); the pause right before
    each is kept up to hold_pause instead."""
    x = np.asarray(samples, dtype=np.float32).reshape(-1)
    hop = int(rate * 0.02)
    k = len(x) // hop
    if k < 3:
        return x
    rms = np.sqrt(np.mean(x[:k * hop].reshape(k, hop) ** 2, axis=1) + 1e-12)
    loud = rms > max(rms.max() * 0.03, 1e-4)
    if not loud.any():
        return x[:0]
    first, last = np.argmax(loud), k - 1 - np.argmax(loud[::-1])
    keep, quiet = [], 0
    for i in range(first, last + 1):
        quiet = 0 if loud[i] else quiet + 1
        if quiet * 0.02 <= max_pause:
            keep.append(i)
    if hold and hold_pause > max_pause:
        keep = _held(keep, loud, first, last, [int(h * rate) // hop for h in hold], int(hold_pause / 0.02))
    body = np.concatenate([x[i * hop:(i + 1) * hop] for i in keep])
    pad = np.zeros(int(rate * edge), dtype=np.float32)
    return np.concatenate([pad, body, pad])


def _held(keep, loud, first, last, frames, hold_n):
    """keep (frame numbers) with the quiet run in front of each marked line start (frames) kept up to hold_n
    frames long, so the pause before the peak line isn't cut to the usual limit. Silence only: no sound is moved."""
    kept = set(keep)
    for f in frames:
        end = min(max(f, first), last)
        stop = min(last, end + 50)                      # the line's own lead-in silence (up to 1 s) counts too
        while end < stop and not loud[end]:
            end += 1
        start = end
        while start > first and not loud[start - 1]:
            start -= 1
        run = range(start, end)
        if len(run) > 1:
            kept.difference_update(run)
            kept.update(run[:hold_n])
    return sorted(kept)


# Tighter voice (Connor's pick 5, 2026-12-04; config "voice_tighten", OFF until he approves a sample): pauses over
# TIGHT_PAUSE are shortened (the old limit was 0.45 s) and the voice is sped up a little with ffmpeg's atempo, which
# keeps the pitch. The jet sample ran 34 s for ~60 words; together these bring that close to 28 s, same words.
TIGHT_PAUSE = 0.28
TIGHT_TEMPO = 1.08


def tighten():
    """(max pause in s, tempo) for the voice track: the tighter pair when config "voice_tighten" is on.
    "voice_tempo" (1.0-1.15) sets the speed-up on its own."""
    g = config.general()
    if g.get("voice_tighten", False) is not True:
        return 0.45, 1.0
    try:
        tempo = float(g.get("voice_tempo") or TIGHT_TEMPO)
    except (TypeError, ValueError):
        tempo = TIGHT_TEMPO
    return TIGHT_PAUSE, max(1.0, min(1.15, tempo))


def _loudnorm(src, out, tempo=1.0):
    from clipper import media
    speed = f"atempo={tempo:.3f}," if abs(tempo - 1.0) > 1e-3 else ""
    media.run(["-y", "-i", src, "-af", f"{speed}loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11,aresample={RATE}",
               "-ar", RATE, "-ac", 1, out])


REF_LINE = ("Here's a number that sounds wrong at first. Let's check it together, one step at a time, "
            "with real figures you can test yourself.")


def reference_clip(s=None):
    """A short clip of the channel's Kokoro voice, made once per voice setting. Chatterbox copies it, so
    the upgraded narration keeps the channel's voice."""
    from studio import data_dir
    s = s or settings()
    path = data_dir("brand") / f"voice_ref_{s['voice']}_{s['speed']:.2f}.wav"
    if not path.exists() or path.stat().st_size < 1000:
        from clipper import media
        samples, rate = _synth(REF_LINE, s["voice"], s["speed"])
        media.write_wav(path, tidy(_resample(np.asarray(samples).reshape(-1), rate), RATE), RATE)
    return path


def read_any_wav(path):
    """(samples float32 (n, channels), rate) from a 16-bit PCM or a 32-bit float WAV (format 3, which
    Python's wave module refuses and torchaudio writes by default)."""
    from clipper import media
    import struct
    data = Path(path).read_bytes()
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise NarrationError(f"{Path(path).name} isn't a WAV file")
    pos, fmt, body = 12, None, None
    while pos + 8 <= len(data):
        cid, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        chunk = data[pos + 8:pos + 8 + size]
        if cid == b"fmt ":
            fmt = list(struct.unpack("<HHIIHH", chunk[:16]))
            if fmt[0] == 0xFFFE and len(chunk) >= 26:    # WAVE_FORMAT_EXTENSIBLE: the real kind is in the GUID
                fmt[0] = struct.unpack("<H", chunk[24:26])[0]
        elif cid == b"data":
            body = chunk
        pos += 8 + size + (size & 1)
    if not fmt or body is None:
        raise NarrationError(f"{Path(path).name} has no audio in it")
    kind, ch, rate, _, _, bits = fmt
    if kind == 3 and bits == 32:
        x = np.frombuffer(body, dtype="<f4").astype(np.float32)
    elif kind == 1 and bits == 16:
        return media.read_wav(path)
    else:
        raise NarrationError(f"{Path(path).name} is in an audio format Jarvis can't read ({kind}, {bits}-bit)")
    return np.clip(x, -1, 1).reshape(-1, ch), int(rate)


# How the narrator leans on each beat of the script (studio/script.py BEATS): more feeling on the payoff (the
# surprising result) and the re-hook, a short pause just before them. Chatterbox speeds up when it's more
# expressive, so the guidance (cfg) drops a little there to keep the pace calm.
DELIVERY = {"hook": {"exaggeration": 0.1, "pause_before": 0.0},
            "rehook": {"exaggeration": 0.12, "cfg": -0.1, "pause_before": 0.3},
            "payoff": {"exaggeration": 0.22, "cfg": -0.15, "pause_before": 0.42}}
# the peak line (the judge's "wait... what?" line, studio/video.peak_line) gets the payoff's energy and pause even
# when its beat is something else (fifth directive, 2026-12-10: "deliver the peak with energy and emphasis")
DELIVERY["peak"] = DELIVERY["payoff"]
GAP = 0.18

# Voice emotion (Connor's picks 4 and 6, 2026-12-12; config "voice_emotion", OFF until he approves a sample, or
# --emotion for one run). Each line gets the feeling of its beat instead of a flat read: calm and a little quicker
# for the setup and the maths, the most feeling for the peak with a short dramatic pause just before it (kept when
# the pauses are tidied), and a playful lift for the ending. Same words, same voice, no Claude call. The quicker
# setup lines pay for the pause, and the length fit (fit_length) still measures the whole voice against the 25 s
# maximum, shrinking the pause to FIT_PEAK_PAUSE first when it's over.
PEAK_PAUSE = 0.65          # silence before the peak line (the old payoff pause was 0.42, cut to 0.45 / 0.28 by tidy)
FIT_PEAK_PAUSE = 0.45      # what it shrinks to when the voice is over the length budget
SETUP_TEMPO = 1.06         # setup and maths lines said 6% quicker (pitch kept)
EMOTION = {"hook": {"exaggeration": 0.1},
           "setup": {"exaggeration": -0.1, "cfg": 0.05, "tempo": SETUP_TEMPO},
           "math": {"exaggeration": -0.05, "tempo": SETUP_TEMPO},
           "rehook": {"exaggeration": 0.12, "cfg": -0.1, "pause_before": 0.3},
           "payoff": {"exaggeration": 0.3, "cfg": -0.2, "pause_before": PEAK_PAUSE},
           "loop": {"exaggeration": 0.2, "cfg": -0.1}}
EMOTION["peak"] = EMOTION["payoff"]


def emotion_on():
    try:
        return config.general().get("voice_emotion", False) is True
    except Exception:
        return False


def segments(text, video_id=None, base_ex=0.5, base_cfg=0.5):
    """The script as [{text, exaggeration, cfg_weight, pause_before, beat}] when the passed script's lines (with
    their beats) make up exactly this text; else None (the whole text is read evenly, as before)."""
    if video_id is None:
        return None
    try:
        import json
        from studio import script
        row = script.latest(video_id, "passed")
        lines = json.loads(row["structure"] or "{}").get("lines") or [] if row else []
        texts = [" ".join(str(ln.get("text", "")).split()) for ln in lines]
        if texts:
            texts[0] = " ".join(str(row["hook"]).split())
        if not texts or " ".join(texts) != " ".join(str(text).split()):
            return None
        try:
            from studio import video as _video
            peak = _video.peak_line(row, {"lines": lines})
        except Exception:
            peak = None
        table = EMOTION if emotion_on() else DELIVERY
        has_peak = peak is not None and 0 < peak < len(lines) - 1
        out = []
        for i, (ln, t) in enumerate(zip(lines, texts)):
            d = table.get(str(ln.get("beat") or ""), {})
            if i == peak and has_peak:
                d = table["peak"]
            ex, cfg = base_ex + d.get("exaggeration", 0.0), base_cfg + d.get("cfg", 0.0)
            if table is EMOTION:                        # calm lines never go flat, and no line goes stiff
                ex, cfg = max(min(base_ex, 0.25), ex), min(max(base_cfg, 0.8), cfg)
            seg = {"text": t, "beat": ln.get("beat") or "",
                   "exaggeration": round(min(0.9, ex), 2), "cfg_weight": round(max(0.2, cfg), 2),
                   "pause_before": d.get("pause_before", 0.0)}
            if table is EMOTION:
                if i > 0 and d.get("tempo"):            # the hook keeps its own speed (fit_hook times it)
                    seg["tempo"] = d["tempo"]
                if i > 0 and d is table["peak"]:        # the dramatic pause before it survives tidy()
                    seg["hold"] = True
            out.append(seg)
        if table is EMOTION:                            # one dramatic pause: the peak line's (else the first payoff's)
            held = [o for o in out if o.get("hold")]
            keep = out[peak] if has_peak and out[peak].get("hold") else (held[0] if held else None)
            for o in held:
                if o is not keep:
                    o.pop("hold")
                    o["pause_before"] = DELIVERY["payoff"]["pause_before"]
        return out if any(o["beat"] in table for o in out) else None
    except Exception:
        return None


def _chatterbox(text, s, out, video_id=None):
    """(samples, rate, info) from Chatterbox in the channel's voice, with garbled sentences recorded again
    (studio/voicecheck.py). Raises engines.EngineError."""
    from studio import engines, voicecheck
    g = config.general()
    raw = Path(out).with_suffix(".cb.wav")
    ex, cfg = float(g.get("chatterbox_exaggeration") or 0.5), float(g.get("chatterbox_cfg_weight") or 0.5)
    job = {"text": voicecheck.spoken(text), "out": str(raw), "reference": str(reference_clip(s)), "exaggeration": ex,
           "cfg_weight": cfg, "seed": 7, "gap": GAP}
    segs = segments(text, video_id, ex, cfg) if g.get("expressive_delivery", True) else None
    if segs:
        job["segments"] = [dict(sg, text=voicecheck.spoken(sg["text"])) for sg in segs]
    with engines.heavy("Chatterbox narration"):
        info = engines.run("chatterbox", "chatterbox_worker", job)
        info["delivery"] = "by beat" if segs else "even"
        try:
            x, rate = read_any_wav(raw)
            x = x.mean(axis=1) if x.ndim > 1 else x
            x, info["voice_check"] = _retakes(x, rate, info, job, raw)
        finally:
            try:
                os.remove(raw)
            except OSError:
                pass
    holds = []
    if segs and any(sg.get("tempo") or sg.get("hold") for sg in segs):
        try:                               # voice emotion: quicker setup lines; where the peak's pause is
            x, holds, info["emotion"] = shape(x, rate, info.get("parts") or [], info.get("_take_lengths", {}), segs)
        except Exception as e:
            info["emotion"] = {"problem": f"couldn't shape the delivery: {str(e)[:120]}"}
    if segs and fit_on():                  # the hook is segment 0: said by 2.5 s, or sped up a little
        k = sum(1 for p in info.get("parts") or [] if isinstance(p, dict) and int(p.get("seg", -1)) == 0)
        if k:
            n0 = len(x)
            x, info["hook_fit"] = fit_hook(x, rate, _part_end(info["parts"], info.pop("_take_lengths", {}), k - 1),
                                           share=grab_share(segs[0].get("text")))
            holds = [h + len(x) - n0 for h in holds]   # the hook comes first, so everything after it moved
    info.pop("_take_lengths", None)
    if holds:
        info["hold_at"] = [round(h / rate, 3) for h in holds]
    vc = info.get("voice_check") or {}
    if vc.get("worst", 0) >= voicecheck.GARBLED_AT:
        raise engines.EngineError(f"Chatterbox garbled a sentence even after {vc.get('rounds', 0)} retakes "
                                  f"(\"{vc.get('worst_text', '')[:80]}\")")
    return x, rate, info


def shape(x, rate, parts, take_lengths, segs):
    """Voice emotion after the recording: each sentence of a line with "tempo" said that much quicker (pitch kept),
    the silences between sentences untouched. Returns (samples, sample positions where a "hold" line starts,
    report). The hook (segment 0) is never touched, so its end stays where fit_hook looks for it."""
    x = np.asarray(x, dtype=np.float32).reshape(-1)
    parts = [p for p in parts if isinstance(p, dict)]
    spans, shift = [], 0                   # where each sentence sits after retakes of another length were spliced in
    for j, p in enumerate(parts):
        start = p["start"] + shift
        if j in take_lengths:
            shift += take_lengths[j] - (p["end"] - p["start"])
        spans.append((start, p["end"] + shift, int(p.get("seg", 0))))
    out, pos, holds, seen, faster = [], 0, [], set(), 0
    for start, end, si in spans:
        if start < pos or end > len(x):
            raise ValueError("the sentence positions don't match the recording")
        out.append(x[pos:start])
        here = sum(len(c) for c in out)
        seg = segs[si] if 0 <= si < len(segs) else {}
        if seg.get("hold") and si not in seen:
            holds.append(here)
        seen.add(si)
        piece = x[start:end]
        tempo = float(seg.get("tempo") or 1.0)
        if si > 0 and tempo > 1.0 and len(piece) > rate * 0.2:
            piece = np.asarray(_stretch(piece, rate, min(tempo, 1.15)), dtype=np.float32).reshape(-1)
            faster += 1
        out.append(piece)
        pos = end
    out.append(x[pos:])
    y = np.concatenate(out) if out else x
    return y, holds, {"quicker_sentences": faster, "saved_seconds": round((len(x) - len(y)) / rate, 2),
                      "peak_pause": bool(holds)}


def _retakes(x, rate, info, job, raw):
    """Hears the recording back; records unclear sentences again (other seeds, same voice and delivery) and keeps
    the clearest take of each. Returns (samples, report or None)."""
    from studio import engines, voicecheck
    parts = [p for p in info.get("parts") or [] if isinstance(p, dict)]
    if not parts or not voicecheck.on():
        return x, None
    try:
        errs, _heard = voicecheck.scores(raw, parts, rate)
    except Exception as e:
        return x, {"skipped": f"couldn't listen back: {str(e)[:120]}"}
    best = {i: (e, None) for i, e in enumerate(errs) if e >= voicecheck.UNCLEAR_AT}
    first = sorted(best)
    rounds = 0
    for seed in voicecheck.SEEDS[:voicecheck.REDO_ROUNDS]:
        todo = [i for i in sorted(best) if best[i][0] >= voicecheck.UNCLEAR_AT]
        if not todo:
            break
        rounds += 1
        segs = job.get("segments") or []
        redo = Path(raw).with_name(Path(raw).stem + f".take{seed}.wav")
        retake = dict(job, out=str(redo), seed=seed, segments=[
            {"text": parts[i]["text"], "pause_before": 0.0,
             **{k: v for k, v in (segs[parts[i]["seg"]] if parts[i].get("seg", -1) < len(segs) else {}).items()
                if k in ("exaggeration", "cfg_weight", "temperature", "whole")}} for i in todo])
        try:
            ans = engines.run("chatterbox", "chatterbox_worker", retake)
            y, r2 = read_any_wav(redo)
            y = y.mean(axis=1) if y.ndim > 1 else y
            if r2 != rate:
                break
            got = {}
            for p in ans.get("parts") or []:                 # a long sentence may come back in two pieces
                k = int(p.get("seg", 0))
                lo, hi = got.get(k, (p["start"], p["end"]))
                got[k] = (min(lo, p["start"]), max(hi, p["end"]))
            spans = [{"i": i, "text": parts[i]["text"], "start": got[k][0], "end": got[k][1]}
                     for k, i in enumerate(todo) if k in got]
            e2, _ = voicecheck.scores(redo, spans, rate)
            for sp, e in zip(spans, e2):
                i = sp["i"]
                if e < best[i][0]:
                    best[i] = (e, y[sp["start"]:sp["end"]])
        except Exception:
            break
        finally:
            try:
                os.remove(redo)
            except OSError:
                pass
    takes = {i: b[1] for i, b in best.items() if b[1] is not None}
    if takes:
        x = voicecheck.splice(x, parts, takes)
        info["_take_lengths"] = {i: len(t) for i, t in takes.items()}   # so the hook's end can be found again
    final = [best[i][0] if i in best else e for i, e in enumerate(errs)]
    worst = max(range(len(final)), key=lambda i: final[i])
    return x, {"sentences": len(parts), "unclear": len(first), "retaken": sorted(takes), "rounds": rounds,
               "still_unclear": [i for i in first if best[i][0] >= voicecheck.UNCLEAR_AT],
               "worst": final[worst], "worst_text": parts[worst]["text"]}


# ---------- the hook said in time (Connor's viral directives; gaps review 2026-12-04) ----------
# The hook used to be measured only on the finished video, after a 10-minute render, and a hook that ran long failed
# the whole Short. Now its length is measured as soon as the voice exists; a hook that runs long is said up to 25%
# faster (pitch kept), on its own, before anything is rendered. Config "fit_hook": false turns it off.

HOOK_FIT = 4.75          # seconds from the start of the audio to the hook's last sound (rules.HOOK_BY minus a margin;
                         # 2.25 while the spoken hook had to end by 2.5 s, before Connor's 2026-12-08 directive)
HOOK_SPEEDUP_MAX = 1.25  # faster than this sounds rushed
EDGE = 0.12              # the silence tidy() keeps in front of the first word
STRETCH = None           # tests swap this for a fake: (samples, rate, factor) -> samples


def fit_on():
    try:
        return config.general().get("fit_hook", True) is not False
    except Exception:
        return True


def _voiced(x, rate):
    """(first, last) sample of the sound in x (the same loudness test tidy() uses), or None if it's silent."""
    x = np.asarray(x, dtype=np.float32).reshape(-1)
    hop = max(1, int(rate * 0.02))
    k = len(x) // hop
    if k < 1:
        return None
    rms = np.sqrt(np.mean(x[:k * hop].reshape(k, hop) ** 2, axis=1) + 1e-12)
    loud = rms > max(rms.max() * 0.03, 1e-4)
    if not loud.any():
        return None
    return int(np.argmax(loud)) * hop, (k - int(np.argmax(loud[::-1]))) * hop


def _part_end(parts, take_lengths, i):
    """Where part i ends in the recording after some parts were swapped for retakes of another length."""
    shift = 0
    for j in range(i + 1):
        p = parts[j]
        if j in take_lengths:
            shift += take_lengths[j] - (p["end"] - p["start"])
    return parts[i]["end"] + shift


def _stretch(x, rate, factor):
    """x said `factor` times faster with the same pitch (ffmpeg's atempo)."""
    if STRETCH:
        return STRETCH(x, rate, factor)
    import tempfile
    from clipper import media
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d) / "hook.wav", Path(d) / "hook_fast.wav"
        media.write_wav(src, np.asarray(x, dtype=np.float32), rate)
        media.run(["-y", "-v", "error", "-i", str(src), "-af", f"atempo={factor:.4f}",
                   "-ar", str(int(rate)), "-ac", "1", str(dst)], timeout=120)
        y, r2 = read_any_wav(dst)
    y = y.mean(axis=1) if y.ndim > 1 else y
    return _resample(y, r2, rate) if r2 != rate else y.astype(np.float32)


HOOK_GRAB_FIT = 1.4      # the hook's first words (its grab: the number or the question) end by this (rules.HOOK_GRAB_BY
                         # 1.5 s minus a margin); the lightning re-make, video 93, said "You wait 25 seconds" by 1.8 s


def grab_share(hook):
    """The share of the spoken hook taken by its first rules.HOOK_GRAB_WORDS words (by letters, numbers spelled
    out as said), or None."""
    from studio import rules, voicecheck
    words = voicecheck.spoken(str(hook or "")).split()
    if len(words) <= rules.HOOK_GRAB_WORDS:
        return None
    total = sum(len(w) + 1 for w in words)
    return sum(len(w) + 1 for w in words[:rules.HOOK_GRAB_WORDS]) / max(1, total)


def _grab_factor(first, last, rate, share):
    """How much faster the hook must be said for its grab to end by HOOK_GRAB_FIT (1.0: it already does)."""
    if not share:
        return 1.0
    lead = first / rate
    grab = (last - first) / rate * share
    room = HOOK_GRAB_FIT - lead
    return grab / room if room > 0 and lead + grab > HOOK_GRAB_FIT else 1.0


def fit_hook(x, rate, hook_end, share=None):
    """(samples, report): the hook (x[:hook_end]) sped up when it would end after HOOK_FIT s, or when its first
    words (share: grab_share) would end after HOOK_GRAB_FIT s."""
    x = np.asarray(x, dtype=np.float32).reshape(-1)
    span = _voiced(x[:hook_end], rate)
    if not span:
        return x, None
    first, last = span
    took = (last - first) / rate + EDGE
    rep = {"hook_seconds": round(took, 2)}
    factor = max(took / HOOK_FIT, _grab_factor(first, last, rate, share))
    if factor <= 1.001:
        return x, rep
    factor = min(HOOK_SPEEDUP_MAX, factor)
    try:
        fast = _stretch(x[first:last], rate, factor)
    except Exception as e:
        return x, dict(rep, problem=f"couldn't speed the hook up: {str(e)[:120]}")
    y = np.concatenate([x[:first], np.asarray(fast, dtype=np.float32).reshape(-1), x[last:]])
    return y, dict(rep, speedup=round(factor, 3), after=round(len(fast) / rate + EDGE, 2))


def _hook_text(text, video_id):
    """The passed script's hook when the narration starts with it (and has more after it), else None."""
    if video_id is None:
        return None
    try:
        from studio import script
        row = script.latest(video_id, "passed")
        hook = " ".join(str(row["hook"] if row else "").split())
    except Exception:
        return None
    return hook if hook and text.startswith(hook) and len(text) > len(hook) + 1 else None


def _kokoro_fitted(text, s, video_id):
    """(samples, rate, hook report) from Kokoro. When the hook alone runs past HOOK_FIT, it is read again at a
    faster speed and joined to the rest; otherwise the whole text is read in one go, exactly as before."""
    from studio import voicecheck
    hook = _hook_text(text, video_id) if fit_on() else None
    if hook:
        h, rate = _synth(voicecheck.spoken(hook), s["voice"], s["speed"])
        span = _voiced(h, rate)
        took = (span[1] - span[0]) / rate + EDGE if span else 0.0
        need = max(took / HOOK_FIT, _grab_factor(span[0], span[1], rate, grab_share(hook)) if span else 1.0)
        if need > 1.001:
            factor = min(HOOK_SPEEDUP_MAX, need)
            fast, rate = _synth(voicecheck.spoken(hook), s["voice"], s["speed"] * factor)
            rest, r2 = _synth(voicecheck.spoken(text[len(hook):].strip()), s["voice"], s["speed"])
            fast = np.asarray(fast, dtype=np.float32).reshape(-1)
            rest = _resample(np.asarray(rest, dtype=np.float32).reshape(-1), r2, rate)
            sp = _voiced(fast, rate)
            fast = fast[sp[0]:sp[1]] if sp else fast
            joined = np.concatenate([fast, np.zeros(int(rate * GAP), dtype=np.float32), rest])
            return joined, rate, {"hook_seconds": round(took, 2), "speedup": round(factor, 3),
                                  "after": round(len(fast) / rate + EDGE, 2)}
        samples, rate = _synth(voicecheck.spoken(text), s["voice"], s["speed"])
        return samples, rate, {"hook_seconds": round(took, 2)}
    samples, rate = _synth(voicecheck.spoken(text), s["voice"], s["speed"])
    return samples, rate, None


def narrate(text, out, video_id=None, engine=None, record=True):
    """Makes and validates the voiceover. Returns its record (dict). engine "chatterbox" uses Chatterbox
    when it's installed and works, else Kokoro (the reason is kept in the record); record=False makes a
    sample without saving it in the database."""
    text = " ".join(str(text).split())
    if not text:
        raise NarrationError("there's no script to read")
    guard.allow("media.local", f"narration for video {video_id}", record=False)
    ok, why = guard.tool_usable("kokoro")
    if not ok:
        raise NarrationError(why)
    s = settings()
    from studio import engines
    engine = engine or engines.settings()["voice"]
    from clipper import media
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fallback = None
    if engine == "chatterbox":
        t0 = time.time()
        try:
            samples, rate, info = _chatterbox(text, s, out, video_id)
            rec = _finish(samples, rate, out, text, video_id, s, "chatterbox", "chatterbox-tts==0.1.7 (channel voice "
                          f"{s['voice']})", t0, hold=info.get("hold_at") or ())
            rec["engine_info"] = {k: info.get(k) for k in ("device", "sentences", "took", "delivery", "voice_check",
                                                           "hook_fit", "emotion")}
            if rec["checks"]["ok"]:
                return _save(rec, record)
            fallback = "Chatterbox's audio failed its checks: " + "; ".join(rec["checks"]["problems"])
        except Exception as e:
            fallback = str(e)[:300]
    t0 = time.time()
    hook_fit = None
    try:
        from studio import voicecheck
        samples, rate, hook_fit = _kokoro_fitted(text, s, video_id)
    except Exception as e:
        guard.tool_result("kokoro", False, str(e))
        raise NarrationError(f"Kokoro couldn't read the script: {e}")
    guard.tool_result("kokoro", True)
    rec = _finish(samples, rate, out, text, video_id, s, "kokoro", model_version(), t0)
    if hook_fit:
        rec["hook_fit"] = hook_fit
    if fallback:
        rec["fallback"] = f"used Kokoro because {fallback}"
    if not rec["checks"]["ok"]:
        raise NarrationError("the voiceover failed its checks: " + "; ".join(rec["checks"]["problems"]))
    return _save(rec, record)


# Trim instead of bin (Connor's pick 6, 2026-12-10): a voice that would push the Short a second or two past the hard
# maximum gets shorter pauses and up to 5% more speed (pitch kept), instead of failing after a full render. The Earth
# sample ran 28.07 s against a 28 s maximum. Config "fit_length": false turns it off.
FIT_SPEEDUP_MAX = 1.05
FIT_TAIL = 0.45            # what the video adds after the last word (video.render: +0.2 + 0.12, rounded up)


def fit_on_length():
    try:
        return config.general().get("fit_length", True) is not False
    except Exception:
        return True


def length_budget():
    """Seconds the voice may last so the Short (voice + end card) stays inside the hard maximum."""
    from studio import rules
    return rules.seconds()[1] - rules.END_CARD[0] - FIT_TAIL


def fit_length(seconds, pause, tempo, budget):
    """(pause, tempo, note) for a voice of `seconds` (already at `tempo`): unchanged when it fits; else the tight
    pauses, then up to FIT_SPEEDUP_MAX more speed. The note says what was done, or "" when nothing was."""
    if seconds / tempo <= budget:
        return pause, tempo, ""
    new_pause = min(pause, TIGHT_PAUSE)
    want = seconds / budget
    new_tempo = round(min(max(tempo, want), tempo * FIT_SPEEDUP_MAX, 1.15), 4)
    return new_pause, new_tempo, (f"voice {seconds / tempo:.1f} s over the {budget:.1f} s budget: pauses "
                                  f"{new_pause:g} s, speed x{new_tempo:g}")


def _finish(samples, rate, out, text, video_id, s, engine, version, t0, hold=()):
    """hold: times (s) where a line with a dramatic pause before it starts (voice emotion); that pause is kept at
    PEAK_PAUSE, or FIT_PEAK_PAUSE when the voice has to be fitted into the length budget."""
    from clipper import media
    raw = Path(out).with_suffix(".raw.wav")
    pause, tempo = tighten()
    hold_pause = PEAK_PAUSE if hold else 0.0
    fitted = ""
    if fit_on_length():
        x = _resample(np.asarray(samples).reshape(-1), rate)
        budget = length_budget()
        secs = len(tidy(x, RATE, max_pause=pause, hold=hold, hold_pause=hold_pause)) / RATE
        if secs / tempo > budget:                      # first the tighter pauses, then measured again
            hold_pause = min(hold_pause, FIT_PEAK_PAUSE)
            secs = len(tidy(x, RATE, max_pause=min(pause, TIGHT_PAUSE), hold=hold, hold_pause=hold_pause)) / RATE
            pause, tempo, fitted = fit_length(secs, min(pause, TIGHT_PAUSE), tempo, budget)
            fitted = fitted or f"pauses shortened to {pause:g} s to fit the {budget:.1f} s budget"
    media.write_wav(raw, tidy(_resample(np.asarray(samples).reshape(-1), rate), RATE, max_pause=pause, hold=hold,
                              hold_pause=hold_pause), RATE)
    try:
        _loudnorm(raw, out, tempo)
    finally:
        try:
            os.remove(raw)
        except OSError:
            pass
    checks = validate(out, text)
    return {"video_id": video_id, "path": str(out), "engine": engine, "voice": s["voice"], "speed": s["speed"],
            "model_version": version, "seconds": checks["seconds"], "loudness": checks["lufs"],
            "checks": checks, "render_seconds": round(time.time() - t0, 1),
            **({"tightened": {"max_pause": pause, "tempo": tempo}} if tempo != 1.0 or pause != 0.45 else {}),
            **({"fit_length": fitted} if fitted else {}),
            **({"peak_pause": round(hold_pause, 2)} if hold else {})}


def _save(rec, record=True):
    if record:
        import json
        db.insert("INSERT INTO voiceovers(video_id, path, engine, voice, model_version, seconds, loudness, checks, created) "
                  "VALUES(?,?,?,?,?,?,?,?,?)", rec["video_id"], rec["path"], rec["engine"], rec["voice"],
                  rec["model_version"], rec["seconds"], rec["loudness"], json.dumps(rec["checks"]), time.time())
    return rec


def validate(path, text=""):
    """{ok, problems, seconds, lufs, peak, wpm}. Words-per-minute catches cut-off or stretched audio."""
    from clipper import media
    problems = []
    if not os.path.isfile(str(path)) or os.path.getsize(str(path)) < 1000:
        return {"ok": False, "problems": ["the audio file is missing or empty"], "seconds": 0, "lufs": None, "peak": None, "wpm": 0}
    x, rate = media.read_wav(path)
    seconds = len(x) / float(rate)
    lufs, peak = media.loudness(path)
    words = len(str(text).split())
    wpm = words / (seconds / 60.0) if seconds and words else 0
    if seconds < 1.0:
        problems.append(f"only {seconds:.1f} s long")
    if lufs is None or lufs < -24 or lufs > -9:
        problems.append(f"loudness {lufs} LUFS is outside -24 to -9")
    if peak is not None and peak > -0.5:
        problems.append(f"peak {peak} dBFS is too close to clipping")
    if words >= 8 and not (110 <= wpm <= 230):
        problems.append(f"{wpm:.0f} words a minute (normal speech is 110-230), so the audio is probably cut off or stretched")
    if np.sqrt(np.mean(x ** 2)) < 1e-3:
        problems.append("the audio is silent")
    return {"ok": not problems, "problems": problems, "seconds": round(seconds, 2),
            "lufs": lufs, "peak": peak, "wpm": round(wpm)}
