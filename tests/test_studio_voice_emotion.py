"""Voice emotion (Connor's picks 4 and 6, 2026-12-12): feeling by beat, a quicker setup, a pause before the peak.
OFF until Connor approves a sample (config "voice_emotion", or --emotion for one run)."""
import json

import numpy as np

from test_studio_foundation import studio_home  # noqa: F401

LINES = [{"text": "Could Rhode Island hold us all?", "beat": "hook"},
         {"text": "Give everyone one square metre.", "beat": "setup"},
         {"text": "That's eight billion squares.", "beat": "math"},
         {"text": "Rhode Island holds them twice.", "beat": "payoff"},
         {"text": "More or less than you guessed? Comment which.", "beat": "loop"}]
TEXT = " ".join(ln["text"] for ln in LINES)


def _segments(monkeypatch, lines=LINES, wow=None):
    from studio import narration, script
    row = {"hook": lines[0]["text"], "structure": json.dumps({"lines": lines}),
           "checks": json.dumps({"critic": {"viral": {"wow_line": wow}}} if wow else {})}
    monkeypatch.setattr(script, "latest", lambda vid, status: row)
    return narration.segments(" ".join(ln["text"] for ln in lines), video_id=1)


def test_emotion_is_off_until_switched_on(studio_home, monkeypatch):  # noqa: F811
    from studio import narration
    assert narration.emotion_on() is False
    segs = _segments(monkeypatch)
    assert not any("tempo" in s or "hold" in s for s in segs)
    assert segs[3]["pause_before"] == narration.DELIVERY["payoff"]["pause_before"]


def test_each_beat_gets_its_own_feeling(studio_home, monkeypatch):  # noqa: F811
    from studio import config, narration
    config.set_values(voice_emotion=True)
    segs = _segments(monkeypatch)
    hook, setup, math, peak, end = segs
    assert setup["exaggeration"] < hook["exaggeration"] < peak["exaggeration"]      # calm setup, big peak
    assert setup["exaggeration"] < end["exaggeration"] < peak["exaggeration"]       # playful ending
    assert peak["cfg_weight"] < setup["cfg_weight"]
    assert peak["pause_before"] == narration.PEAK_PAUSE and peak.get("hold")
    assert setup["tempo"] == math["tempo"] == narration.SETUP_TEMPO
    assert "tempo" not in hook and "tempo" not in peak and "tempo" not in end
    assert sum(1 for s in segs if s.get("hold")) == 1


def test_the_judges_peak_line_gets_the_only_dramatic_pause(studio_home, monkeypatch):  # noqa: F811
    from studio import config, narration
    config.set_values(voice_emotion=True)
    segs = _segments(monkeypatch, wow=3)              # the judge's "wait... what?" line is the maths line
    assert segs[2].get("hold") and segs[2]["pause_before"] == narration.PEAK_PAUSE
    assert not segs[3].get("hold") and segs[3]["pause_before"] < narration.PEAK_PAUSE
    assert "tempo" not in segs[2]


def _tone(rate, s):
    return (0.3 * np.sin(np.linspace(0, 4000 * s, int(rate * s)))).astype(np.float32)


def test_the_pause_before_the_peak_survives_tidying():
    from studio import narration
    rate = 48000
    x = np.concatenate([_tone(rate, 0.5), np.zeros(int(rate * 0.3), np.float32), _tone(rate, 0.5),
                        np.zeros(int(rate * 0.8), np.float32), _tone(rate, 0.5)])
    at = (0.5 + 0.3 + 0.5 + 0.8) - 0.1               # a marker a little before the peak's first sound is fine
    plain = narration.tidy(x, rate, max_pause=narration.TIGHT_PAUSE)
    held = narration.tidy(x, rate, max_pause=narration.TIGHT_PAUSE, hold=[at], hold_pause=narration.PEAK_PAUSE)
    extra = (len(held) - len(plain)) / rate
    assert abs(extra - (narration.PEAK_PAUSE - narration.TIGHT_PAUSE)) < 0.05
    # only the marked pause: the first (0.3 s) gap is cut as usual
    assert len(narration.tidy(x, rate, max_pause=narration.TIGHT_PAUSE, hold=[0.0], hold_pause=1.0)) == len(plain)


def test_setup_lines_are_said_quicker_and_the_hook_is_untouched(monkeypatch):
    from studio import narration
    rate = 24000
    monkeypatch.setattr(narration, "STRETCH", lambda x, r, f: x[:int(len(x) / f)])
    gap = np.zeros(int(rate * 0.2), np.float32)
    pieces = [_tone(rate, 1.0), gap, _tone(rate, 1.0), gap, _tone(rate, 1.0)]
    x = np.concatenate(pieces)
    parts, pos = [], 0
    for seg, p in zip((0, None, 1, None, 2), pieces):
        if seg is not None:
            parts.append({"seg": seg, "text": "x", "start": pos, "end": pos + len(p)})
        pos += len(p)
    segs = [{"text": "hook", "tempo": 1.2}, {"text": "setup", "tempo": 1.06}, {"text": "peak", "hold": True}]
    y, holds, rep = narration.shape(x, rate, parts, {}, segs)
    assert np.array_equal(y[:rate], x[:rate])        # the hook keeps its speed (fit_hook times it)
    assert rep["quicker_sentences"] == 1 and 0.04 < rep["saved_seconds"] < 0.08
    assert holds == [len(y) - rate] and rep["peak_pause"]


def test_emotion_flag_is_for_this_run_only(studio_home, monkeypatch):  # noqa: F811
    from studio import __main__ as cli, config, narration
    monkeypatch.setattr(narration, "emotion_on", narration.emotion_on)
    assert cli._emotion(["test", "--emotion", "--wait", "5"]) == ["test", "--wait", "5"]
    assert narration.emotion_on() is True
    assert config.general().get("voice_emotion") is None


def test_chatterbox_narration_with_emotion_keeps_the_peak_pause(studio_home, monkeypatch, tmp_path):  # noqa: F811
    from clipper import media
    from studio import config, engines, narration, script
    from test_studio_toolchain import _speechy
    from studio import guard
    guard.register_built_ins()
    monkeypatch.setattr(narration, "SYNTH", lambda text, voice, speed: _speechy(2.0))
    monkeypatch.setattr(narration, "STRETCH", lambda x, r, f: x[:int(len(x) / f)])
    monkeypatch.setattr(engines, "heavy", lambda what, wait=900: __import__("contextlib").nullcontext())
    row = {"hook": LINES[0]["text"], "structure": json.dumps({"lines": LINES}), "checks": "{}"}
    monkeypatch.setattr(script, "latest", lambda vid, status: row)
    config.set_values(voice_check=False)
    jobs = []

    def runner(tool, worker, payload, timeout):
        jobs.append(payload)
        rate, chunks, parts, pos = 24000, [], [], 0
        for si, seg in enumerate(payload["segments"]):
            if chunks:
                chunks.append(np.zeros(int(rate * max(payload["gap"], seg.get("pause_before", 0))), np.float32))
                pos += len(chunks[-1])
            x, _ = _speechy(len(seg["text"].split()) / 2.6, lead=0.0)
            chunks.append(x)
            parts.append({"seg": si, "text": seg["text"], "start": pos, "end": pos + len(x)})
            pos += len(x)
        media.write_wav(payload["out"], np.concatenate(chunks), rate)
        return {"path": payload["out"], "device": "cpu", "sentences": len(parts), "parts": parts, "took": 1.0}
    monkeypatch.setattr(engines, "RUNNER", runner)
    even = narration.narrate(TEXT, tmp_path / "even.wav", video_id=1, engine="chatterbox", record=False)
    config.set_values(voice_emotion=True)
    rec = narration.narrate(TEXT, tmp_path / "emo.wav", video_id=1, engine="chatterbox", record=False)
    assert even["engine"] == rec["engine"] == "chatterbox" and rec["checks"]["ok"]
    assert "peak_pause" not in even and rec["peak_pause"] == narration.PEAK_PAUSE
    assert rec["engine_info"]["emotion"]["quicker_sentences"] == 2
    assert [s.get("tempo") for s in jobs[1]["segments"]][1:3] == [narration.SETUP_TEMPO] * 2
    assert abs(_longest_pause(tmp_path / "emo.wav") - narration.PEAK_PAUSE) < 0.08
    assert _longest_pause(tmp_path / "even.wav") <= 0.47


def _longest_pause(path):
    from clipper import media
    x, rate = media.read_wav(path)
    x = x.reshape(-1)
    hop = int(rate * 0.02)
    k = len(x) // hop
    rms = np.sqrt(np.mean(x[:k * hop].reshape(k, hop) ** 2, axis=1) + 1e-12)
    loud = rms > rms.max() * 0.03
    first, last = np.argmax(loud), k - 1 - np.argmax(loud[::-1])
    best = run = 0
    for v in loud[first:last]:
        run = 0 if v else run + 1
        best = max(best, run)
    return best * 0.02
