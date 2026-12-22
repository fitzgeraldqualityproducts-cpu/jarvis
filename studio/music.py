"""Background music (ACE-Step 1.5, see studio/engines.py): one short instrumental piece per Short, matched
to its mood, mixed well under the narration. The voice always wins: the music ducks while words are spoken,
fades in at the start and out at the end (so the loop back to the first frame is smooth), and the mix is
limited so the loudness and peak checks still pass."""
import hashlib
from pathlib import Path

from studio import engines

LICENCE = "music made with ACE-Step 1.5 (MIT; its output may be used commercially)"
BASE = "instrumental, no vocals, background music for a science explainer, gentle, clear mix, loopable"
MOODS = {                                    # pillar words -> a mood; the default fits most science Shorts
    "space": "spacious ambient synth pads, soft arpeggio, sense of wonder, 85 bpm",
    "machine": "light electronic pulse, curious, playful plucks, 100 bpm",
    "body": "warm soft piano and strings, calm, 80 bpm",
    "earth": "organic ambient, soft marimba, airy pads, 90 bpm",
    "weather": "airy ambient, light percussion, 90 bpm",
}
DEFAULT_MOOD = "curious lo-fi electronic, soft synth pads, light beat, 90 bpm"
LEVEL = 0.16                                 # music level under the voice (about -16 dB)


def caption(topic):
    words = f"{(topic or {}).get('pillar', '')} {(topic or {}).get('title', '')}".lower()
    mood = next((m for k, m in MOODS.items() if k in words), DEFAULT_MOOD)
    return f"{BASE}, {mood}"


def bpm_of(text):
    import re
    m = re.search(r"(\d{2,3}) bpm", text)
    return int(m.group(1)) if m else None


def make(video_id, seconds, topic=None):
    """The raw music file for this Short (made once, then reused). Raises engines.EngineError."""
    cap = caption(topic)
    seconds = round(float(seconds) + MUSIC_SPARE, 1)
    seed = int(video_id) * 7 + 3
    folder = engines.outputs_dir("videos", str(video_id), "music")
    out = folder / f"music_{hashlib.sha1(f'{cap}|{seconds}|{seed}'.encode()).hexdigest()[:12]}.wav"
    if not out.exists():
        with engines.heavy("background music (ACE-Step)"):
            engines.run("acestep", "acestep_worker", {"caption": cap, "duration": max(10.0, seconds), "out": str(out),
                                                      "seed": seed, "bpm": bpm_of(cap)})
        if not out.exists():
            raise engines.EngineError("ACE-Step didn't write the music file")
    return out, cap


# ChatGPT directive 3 (Short 112, Connor's pick 6): the last 1.45 s under the end card were silent, because an
# ACE-Step track fades out on its own over its last seconds and the track was made only 1 s longer than the Short.
# It is now made MUSIC_SPARE s longer, and when its own fade still falls inside the Short the music starts a little
# later into the track, so it plays at full level until the Short's own 0.6 s fade.
MUSIC_SPARE = 3.5
QUIET_DB = 15.0          # a stretch this far under the track's usual level counts as its fade-out


def loud_until(path):
    """(seconds the music stays at its usual level until, its length), or (None, None) if it can't be read."""
    import tempfile
    import numpy as np
    from clipper import media
    try:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "m.f32"
            media.run(["-y", "-i", str(path), "-ac", "1", "-ar", "8000", "-f", "f32le", str(raw)])
            x = np.fromfile(raw, dtype="<f4")
        if len(x) < 8000:
            return None, None
        win = 2000                                  # 0.25 s
        rms = np.sqrt(np.mean(x[:len(x) // win * win].reshape(-1, win) ** 2, axis=1)) + 1e-9
        db = 20 * np.log10(rms)
        loud = np.nonzero(db >= float(np.median(db)) - QUIET_DB)[0]
        return (float((loud[-1] + 1) * win / 8000) if len(loud) else 0.0), float(len(x) / 8000)
    except Exception:
        return None, None


def start_offset(path, end):
    """How far into the track the music starts, so its own fade-out never lands inside the Short (0 when it
    doesn't, or the track can't be read)."""
    until, total = loud_until(path)
    if until is None or until >= end:
        return 0.0
    return round(max(0.0, min(end - until + 0.25, total - end)), 3)


def mix(voice, music, end, out):
    """voice + music (ducked under speech, faded in/out, limited) -> out (48 kHz WAV)."""
    from clipper import media
    fade_out = max(0.0, end - 0.6)
    off = start_offset(music, end)
    if off:
        print(f"[studio] music: its own fade-out came {off:.1f} s too early; started {off:.1f} s into the track")
    # Newer ffmpeg reads the inputs side by side, so the voice can finish a moment before the music has all been read.
    # The ducking and a duration=first mix both stop right there, which cut the music's end off at random (up to 0.4 s
    # measured, a wholly silent end card once in GitHub's tests). So both sides of the ducking run on in silence (apad),
    # and only the last atrim ends the track.
    graph = (f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[v][k];[k]apad[key];"
             f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim={off:.3f}:{off + end:.3f},asetpts=PTS-STARTPTS,"
             f"volume={LEVEL},afade=t=in:d=0.4,afade=t=out:st={fade_out:.3f}:d=0.6,apad[m];"
             f"[m][key]sidechaincompress=threshold=0.03:ratio=4:attack=15:release=350[duck];"
             f"[v][duck]amix=inputs=2:duration=longest:normalize=0,atrim=0:{end:.3f},"
             f"alimiter=limit=0.84:level=false[out]")
    media.run(["-y", "-i", str(voice), "-i", str(music), "-filter_complex", graph, "-map", "[out]", "-ar", "48000",
               str(out)])
    return Path(out)
