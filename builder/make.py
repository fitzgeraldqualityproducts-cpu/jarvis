"""From a passed script to a finished video: voice, timing, drawing, sound, captions. Every step leaves its result in the
video's folder, so after a crash or restart it goes on from the last finished one (drawing: from the last finished frame)."""
import hashlib
import json
import shutil
import time

import numpy as np

from builder import action, basics, blender, compose, db, delivery, feel, noises, options, perform, stage, video_dir, words

VOICE = {"am_liam": .75, "am_fenrir": .25}  # Kokoro voices and how much of each
SPEED, PITCH = 1.05, 1.0                 # pitch 1.06 = 6% higher, at the same speed
# Chatterbox acts the lines out in the sound of a Kokoro mix, with more feeling the higher the scene's panic (1 to 5).
# None = Kokoro reads them itself. "sound" None = Chatterbox's own voice.
ACT = {"sound": {"am_liam": .75, "am_fenrir": .25}, "feeling": (.8, .9, 1.1, 1.3, 1.5), "cfg_weight": .5, "gap": .2, "seed": 11}
# What the voice copies its manner from. This chatty one is Connor's pick (2026-12-24) over the panicky one before it ("Oh no. Oh no, no, no! ..."), which
# made even the calm lines sound frightened.
SOUND_CLIP = ("So, okay, you're not going to believe this. I was just standing there, totally fine, and then, oh my god, the whole thing fell over! "
              "I mean, what do you even say to that? No, no, no, somebody definitely saw that!")
RATE = 48000
GAP = 0.10                               # a breath between scenes
UNSURE = .3                              # how badly the listener may understand a line's best take before it's recorded some more
TAKES = 3                                # times every line is recorded; delivery.choose() keeps the ones that sound like one person telling one story
SLOW = 600                               # a take of the whole story that took longer than this many seconds: no more takes
END = 0.7                                # the last picture holds this long after the last word
TURNS = 6                                 # rehearsals of one shot at most
LATER, EARLIER, LEAST = .8, .45, .9         # seconds an action may stay after its words, start before them, and what a neighbour keeps
SHORTEST = 2.0                              # seconds an action is given at least, when the shots beside it can spare them
SEEN = .6                                # the person a shot is about has their face in the picture this share of the time
BATCH_S = 6.0                            # seconds of cartoon drawn per turn on the graphics card, so the studio never waits long


def _digest(x):
    return hashlib.sha1(json.dumps(x, sort_keys=True).encode()).hexdigest()[:12]


def _done(path, digest, value=None):
    """Reads (or writes) a step's result, tied to what it was made from."""
    if value is None:
        try:
            got = json.loads(path.read_text(encoding="utf-8"))
            return got["value"] if got["for"] == digest else None
        except (OSError, ValueError, KeyError):
            return None
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"for": digest, "value": value}), encoding="utf-8")
    tmp.replace(path)
    return value


def voice(script, folder):
    """voice.wav plus when each word is said: {"seconds", "words": [[from, to, word]], "how"}."""
    from clipper import media
    from studio import narration, voicecheck
    says = [s["say"] for s in script["scenes"]]
    panic = [s.get("panic") or 1 for s in script["scenes"]]
    act = ACT if ACT and _can_act() else None
    if act and feel.directed(script):
        return _directed(script, act, folder)
    key, note = _digest([says, VOICE, SPEED, PITCH] + ([panic, act] if act else [])), folder / "voice.json"
    got = _done(note, key)
    if got and (folder / "voice.wav").exists():
        return got
    parts, spans, t = [], [], 0.0
    acted = _acted([voicecheck.spoken(s) for s in says], panic, act, folder) if act else None
    for i, say in enumerate(says):
        x, rate = acted[i] if acted else _read(voicecheck.spoken(say))
        x = np.asarray(narration.tidy(x, rate), dtype=np.float32).reshape(-1)
        loud = np.flatnonzero(np.abs(x) > .01)
        if not len(loud):
            raise blender.BlenderError("the voice came out silent")
        x = x[max(0, loud[0] - int(.02 * rate)):loud[-1] + int(.06 * rate)]
        x = delivery.resample(x, rate, RATE)
        spans.append((t, t + len(x) / RATE))
        parts += [x, np.zeros(int((END if i == len(says) - 1 else GAP) * RATE))]
        t = sum(map(len, parts)) / RATE
    wav = np.concatenate(parts)
    media.write_wav(folder / "voice.wav", wav, RATE)
    words, how = _timed(folder / "voice.wav", says, spans)
    return _done(note, key, {"seconds": round(len(wav) / RATE, 3), "words": words, "how": how})


def _directed(script, act, folder):
    """The voice for a script whose shots have feelings: every sentence gets its own delivery (feel.voice_lines), is checked by ear and numbers, set to one
    loudness, and the silences go where the story wants them. Same narrator all the way: one sound clip and the same model for every line."""
    from clipper import media
    from studio import narration, voicecheck
    lines, marks, most, note = feel.voice_lines(script), feel.marks(script), feel.commas(script), folder / "voice.json"
    lean = bool(options.all().get("voice_lean", 1))
    key = _digest(["directed 5", lines, marks, sorted(most.items()), act["sound"], SOUND_CLIP, act["seed"], TAKES, *(["lean"] if lean else [])])
    got = _done(note, key)
    if got and (folder / "voice.wav").exists():
        return got

    def clean(x, rate):
        x = np.asarray(narration.tidy(x, rate), dtype=np.float32).reshape(-1)
        loud = np.flatnonzero(np.abs(x) > .01)
        if not len(loud):
            return np.zeros(1, dtype=np.float32)
        return x[max(0, loud[0] - int(.02 * rate)):loud[-1] + int(.07 * rate)]

    segments = [dict({k: r[k] for k in ("exaggeration", "cfg_weight", "temperature")}, text=voicecheck.spoken(r["text"]), whole=True) for r in lines]
    count, takes, seen, tails = [len(r["text"].split()) for r in lines], [[] for _ in lines], [[] for _ in lines], 0

    def record(which, seed):
        """One more take of these lines, listened to word by word."""
        nonlocal tails
        some = [segments[i] for i in which]
        new = [(clean(x, rate), rate) for x, rate in _acted([s["text"] for s in some], None, dict(act, seed=seed), folder, some)]
        for i, (x, rate, unclear, cut) in zip(which, _listened(new, [s["text"] for s in some], folder)):
            r = delivery.heard(x, rate, count[i])
            takes[i].append((x, rate))
            seen[i].append(dict(r, unclear=unclear, bad=round(r["bad"] + 3 * unclear, 2)))
            tails += cut

    again = range(len(lines))
    for n in range(max(1, TAKES)):
        began = time.time()
        try:
            record(again, act["seed"] + 12 * n)
        except Exception as e:                                  # the first take has to work; the others are a choice
            if not n:
                raise
            print(f"(cartoon voice: only {n} take(s): {type(e).__name__}: {e})", flush=True)
            break
        if time.time() - began > SLOW:
            break
        if n == 0 and lean:                                     # only the lines whose first take leaves something to wish for are said again
            again = delivery.weak([row[0] for row in seen], lines)
            print(f"(cartoon voice: {len(lines) - len(again)} of {len(lines)} lines were right the first time)", flush=True)
            if not again:
                break
        if n == 0:                                              # what was wrong gets a nudge the other way in the next takes
            for s, row in zip(segments, seen):
                if "rushed" in row[0]["faults"]:
                    s["cfg_weight"] = max(.25, round(s["cfg_weight"] - .12, 2))
                if "flat" in row[0]["faults"]:
                    s["exaggeration"] = min(feel.FEELING[1], round(s["exaggeration"] + .2, 2))
    hard = [i for i, row in enumerate(seen) if min(r["unclear"] for r in row) > UNSURE]
    for n in range(2 if hard else 0):                           # a word it stumbles over every time: two more tries, a bit steadier
        for i in hard:
            segments[i].update(temperature=max(.6, round(segments[i]["temperature"] - .08, 2)))
        try:
            record(hard, act["seed"] + 500 + 12 * n)
        except Exception as e:
            print(f"(cartoon voice: no extra takes: {type(e).__name__}: {e})", flush=True)
            break
    picked = delivery.choose(seen, lines)
    takes, seen = [row[k] for row, k in zip(takes, picked)], [row[k] for row, k in zip(seen, picked)]
    parts, spans, t = [], [], 0.0
    for (x, rate), r, s in zip(takes, lines, seen):
        if len(x) < .05 * rate:
            raise blender.BlenderError("the voice came out silent")
        faster = delivery.tempo(s, r)
        if abs(faster - 1) > .02:
            try:
                x = narration._stretch(x, rate, faster)
            except Exception as e:                              # it keeps its own tempo
                print(f"(cartoon voice: tempo not changed: {type(e).__name__}: {e})", flush=True)
        x = delivery.soften(delivery.resample(x, rate, RATE), RATE)
        parts += [np.zeros(int(r["pause"] * RATE), dtype=np.float32), delivery.even(x, r["gain"])]
        t += len(parts[-2]) / RATE
        spans.append((t, t + len(x) / RATE))
        t += len(x) / RATE
    wav = np.concatenate(parts + [np.zeros(int(END * RATE), dtype=np.float32)])
    media.write_wav(folder / "voice.wav", wav, RATE)
    words, how = _timed(folder / "voice.wav", [r["text"] for r in lines], spans)
    done = {}
    if not how.startswith("estimated"):                         # a guessed time is no place to cut
        wav, words, cut = delivery.tighten(wav, words, most, RATE)
        wav, words, done = delivery.put_marks(wav, words, marks, RATE)
        done["tightened"] = cut
        media.write_wav(folder / "voice.wav", wav, RATE)
    return _done(note, key, {"seconds": round(len(wav) / RATE, 3), "words": words, "how": how,
                             "delivery": dict(delivery.report(seen, lines, words), **done, tails=tails, retried=[i + 1 for i in hard], unclear=[r["unclear"] for r in seen], takes=[k + 1 for k in picked], feelings=[r["feel"] for r in lines])})


def _listened(takes, says, folder):
    """[(sound, rate, how badly it's understood, how many stray noises were cut off)] for one take of some lines. Whisper hears them back: a word it misses, or
    isn't sure of, is a word that came out slurred. Where a take starts or ends with a bit of sound beside a silence, it's heard without that bit too: when
    all the words are still there, the bit was a stray noise."""
    from clipper import media
    from studio import voicecheck
    as_is = [(x, rate, 0.0, 0) for x, rate in takes]
    if not voicecheck.on():
        return as_is
    tries = [(i, x, None) for i, (x, _) in enumerate(takes)]
    for cut in (delivery.without_tail, delivery.without_lead):
        tries += [(i, y, cut) for i, y in ((i, cut(x, rate)) for i, (x, rate) in enumerate(takes)) if y is not None]
    rate, wav, parts, pos = takes[0][1], [], [], 0
    for _, x, _ in tries:
        parts.append({"start": pos, "end": pos + len(x)})
        wav += [x, np.zeros(int(.7 * rate), dtype=np.float32)]
        pos += len(x) + len(wav[-1])
    path = folder / "listen.wav"
    try:
        media.write_wav(path, np.concatenate(wav), rate)
        got = [[] for _ in parts]
        for w in voicecheck.hear(path) or []:
            mid = (float(w["s"]) + float(w["e"])) / 2 * rate
            k = next((k for k, p in enumerate(parts) if p["start"] - .3 * rate <= mid <= p["end"] + .3 * rate), None)
            if k is not None:
                got[k].append(w)
    except Exception as e:
        print(f"(cartoon voice: not listened back: {type(e).__name__}: {e})", flush=True)
        return as_is
    finally:
        path.unlink(missing_ok=True)

    def missed(i, words):
        said = " ".join(str(w["w"]) for w in words)
        extra = max(0, len(voicecheck.tokens(said)) - len(voicecheck.tokens(says[i])))
        return voicecheck.error(says[i], said), min(1.0, sum(max(0.0, .5 - float(w.get("p", 1))) for w in words) + .15 * extra)
    wrong = [missed(i, words) for (i, _, _), words in zip(tries, got)]
    out = [(x, rate, round(2 * wrong[i][0] + wrong[i][1], 2), 0) for i, (x, _) in enumerate(takes)]
    for (i, _, cut), (miss, doubt) in zip(tries[len(takes):], wrong[len(takes):]):
        if miss <= wrong[i][0]:
            y = cut(out[i][0], rate)                            # both ends of one line can have a noise
            out[i] = (out[i][0] if y is None else y, rate, round(min(out[i][2], 2 * miss + doubt), 2), out[i][3] + 1)
    return out


def _timed(path, says, spans):
    """([[from, to, word]], how they were found): when each word is said."""
    from studio import video
    words, how, text = [], "heard", " ".join(says)
    try:
        timed, info = video.word_times(path, text)
        words = [[float(w["s"]), float(w["e"]), w["w"]] for w in timed]
        how = str(info.get("method") if isinstance(info, dict) else info)[:80]
        if how.startswith("even spread"):                       # nothing was heard: the estimate per scene is closer
            words = []
        elif len(words) != len(text.split()) or any(b[0] < a[0] - .02 for a, b in zip(words, words[1:])):
            words = []
    except Exception as e:
        how = f"estimated ({type(e).__name__})"
    if not words:
        words = [w for say, (a, b) in zip(says, spans) for w in estimate(say, a, b)]
        how = how if how.startswith("estimated") else "estimated by word length"
    return words, how


def _can_act():
    from studio import engines
    return bool(engines.RUNNER) or engines.installed("chatterbox")


def _acted(says, panic, act, folder, segments=None):
    """[(sound, rate)] for each scene (or each of `segments`, with its own delivery), acted out by Chatterbox; sentences that came out garbled
    are recorded again."""
    from studio import engines, narration
    clip, raw = None, folder / "acted.wav"
    if act["sound"]:
        clip = folder / f"sound_{_digest([act['sound'], SOUND_CLIP])}.wav"
        if not clip.exists():
            from clipper import media
            x, rate = _mixed(SOUND_CLIP, act["sound"], 1.0)
            media.write_wav(clip, np.asarray(x, dtype=np.float32), rate)
    job = {"text": " ".join(says), "out": str(raw), "cfg_weight": act["cfg_weight"], "gap": act["gap"], "seed": act["seed"],
           "segments": segments or [{"text": s, "exaggeration": act["feeling"][min(5, max(1, p)) - 1], "cfg_weight": act["cfg_weight"]}
                        for s, p in zip(says, panic)], **({"reference": str(clip)} if clip else {})}
    with engines.heavy("the cartoon's voice (Chatterbox)"):
        info = engines.run("chatterbox", "chatterbox_worker", job)
        try:
            x, rate = narration.read_any_wav(raw)
            x = x.mean(axis=1) if x.ndim > 1 else x
            x, _ = narration._retakes(x, rate, info, job, raw)
        finally:
            raw.unlink(missing_ok=True)
    said, new = info["parts"], info.get("_take_lengths") or {}
    ends = [narration._part_end(said, new, i) for i in range(len(said))]
    out = []
    for k in range(len(says)):
        mine = [i for i, p in enumerate(said) if p["seg"] == k]
        if not mine:
            raise engines.EngineError(f"scene {k + 1} came back without a voice")
        first = mine[0]
        start = ends[first] - new.get(first, said[first]["end"] - said[first]["start"])
        out.append((x[start:ends[mine[-1]]], rate))
    return out


def _mixed(text, mix, speed):
    """(sound, rate) from Kokoro in a mix of its voices."""
    from studio import narration
    voice = next(iter(mix))
    if len(mix) > 1 and not narration.SYNTH:
        voice = sum(share * narration._kokoro().get_voice_style(v) for v, share in mix.items()).astype(np.float32)
    return narration._synth(text, voice, speed)


def _read(text):
    """(sound, rate) of one line, read by Kokoro."""
    x, rate = _mixed(text, VOICE, SPEED / PITCH)
    x = np.asarray(x, dtype=np.float32).reshape(-1)
    if PITCH != 1:
        x = np.interp(np.arange(0, len(x) - 1, PITCH), np.arange(len(x)), x).astype(np.float32)
    return x, rate


def estimate(say, a, b):
    """Word times by length, for when the voice can't be listened back to."""
    ws = say.split()
    n = np.cumsum([0] + [len(w) + 1.5 + (2.5 if w[-1] in ".?!," else 0) for w in ws]) / sum(
        len(w) + 1.5 + (2.5 if w[-1] in ".?!," else 0) for w in ws)
    return [[round(a + n[i] * (b - a), 3), round(a + n[i + 1] * (b - a), 3), w] for i, w in enumerate(ws)]


def room(shots, said):
    """When each shot starts. A cut lands as its first word starts, but an action that has less time than it takes to be seen gets some from its neighbours: it stays
    a little into the next sentence, or starts a little before its own."""
    at, k = [], 0
    for x in shots:
        at.append(0.0 if not at else said["words"][min(k, len(said["words"]) - 1)][0] - .04)
        k += len(x["say"].split())
    at.append(said["seconds"])
    needs = [max(action.seconds_for(x), SHORTEST) if any(not a.get("kept") for a in x.get("action") or []) else 0 for x in shots]      # under two seconds nobody sees a hand reach, touch and something change
    for i, need in enumerate(needs):
        for side, most in ((1, LATER), (-1, EARLIER)):
            lacks, j = need - (at[i + 1] - at[i]), i + side
            if need and lacks > .05 and 0 <= j < len(shots) and not shots[j].get("pause"):
                more = min(lacks, most, at[j + 1] - at[j] - max(LEAST, needs[j]))      # a neighbour with an action of its own gives only what it doesn't need
                if more > 0:
                    at[i + (side > 0)] += side * more
    return at


def timeline(script, said, fps):
    """The script's shots with damage carried on and exact lengths: each cut lands as its first word starts, on a whole frame."""
    scenes = stage.carry(script["scenes"])
    out, k, begins = [], 0, room([x for s in scenes for x in s["shots"]], said)
    for s in scenes:
        for j, x in enumerate(s["shots"]):
            t = begins[len(out)]
            ws, cast = x["say"].split(), []
            for c in x["cast"]:
                if c.get("next"):                              # the second action starts on its word
                    bare = lambda w: "".join(q for q in w.lower() if q.isalnum())      # noqa: E731
                    at = next((i for i, w in enumerate(ws) if c["next"].get("word") and bare(w) == bare(c["next"]["word"].split()[-1])), None)
                    if at is not None and k + at < len(said["words"]):
                        c = dict(c, next_at=round(max(.05, said["words"][k + at][0] - t - .1), 2))
                cast.append(c)
            at = [(noise, said["words"][min(k + i, len(said["words"]) - 1)][0] - t, who) for noise, i, who in noises.spoken(x)]
            if x.get("action"):                                # each action lands on its word
                bare = lambda w: "".join(q for q in w.lower() if q.isalnum())      # noqa: E731
                x = dict(x, action=action.timed(x["action"], [(said["words"][k + i][0], w) for i, w in enumerate(ws) if k + i < len(said["words"])], t, bare))
            out.append(dict(x, cast=cast, noises=[(noise, round(max(0.0, a), 3), who) for noise, a, who in at], place=s["place"], night=s["night"], from_=t, panic=s.get("panic") or 1, sfx=s["sfx"] if j == 0 else "none"))
            k += len(ws)
    sides(out)
    frames = [round(x["from_"] * fps) for x in out] + [round(said["seconds"] * fps)]
    for i in range(1, len(frames)):                            # never shorter than a third of a second
        frames[i] = max(frames[i], frames[i - 1] + max(4, fps // 3))
    for x, a, b in zip(out, frames, frames[1:]):
        x["from_"], x["seconds"] = a / fps, (b - a) / fps
    return out


SIDES = (0, 22, -20, 32, -30)                              # from where a long scene is seen, a few shots each


def sides(shots):
    """A scene that goes on and on in one place is seen from another side every few shots, so there isn't the same wall behind all of it. The place and what's in it stay."""
    run = 0
    for a, x in zip([{"place": None}, *shots], shots):
        run = run + 1 if a["place"] == x["place"] else 0
        side = SIDES[run // 4 % len(SIDES)]
        if side:
            x["view"] = side


def missing(x):
    """What the words say somebody does and no action of the shot shows, for the picture check."""
    return [f"nobody is seen doing it: {p}" for p in action.problems(x, x["place"]) if p.startswith("the words say")] + [f"nobody is seen doing it: {p}" for p in perform.lacks(x, x["place"])]


def plainer(x):
    """[(a simpler picture of the same shot, what was left out)]: what's drawn when this one can't be, the best first. The words, the place and the length stay."""
    acts, out = x.get("action") or [], []
    new, still = [a for a in acts if not a.get("kept")], [a for a in acts if a.get("kept")]
    said = lambda rows: " and ".join(f"{a.get('who') or 'the ' + str(a.get('what') or a.get('to'))} {a['do']}" + (f" {a['to']}" if a.get("to") and a.get("who") else "") for a in rows)      # noqa: E731
    base = {k: v for k, v in x.items() if k not in ("fix", "trouble")}
    if len(new) > 1:
        out.append((dict(base, action=still + new[:1]), said(new[1:])))
    if new:
        out.append((dict(base, action=still), said(new)))
    if acts or x.get("world"):
        out.append((dict({k: v for k, v in base.items() if k not in ("action", "world")}), said(acts) or "what happened to the things"))
    cam = dict(x["camera"], shot="medium", move="push", to=None)
    if x["cast"]:
        who = next((c for c in x["cast"] if c["who"] == "gus"), x["cast"][0])
        out.append((dict({k: v for k, v in base.items() if k not in ("action", "world")}, cast=[dict(who, does="stand", next=None, holds=None, looks=None, spot="middle", mood=who["mood"] if who["mood"] != "neutral" else "shocked")], things=[], camera=dict(cam, on=who["who"])), "everything but " + who["who"]))
    return out


def _plan(x, i, folder):
    """(the drawing order of a shot, the shot it's of). One that can't even be planned is replaced by a simpler one, and says so in "skipped"."""
    why = None
    for y, left in [(x, None), *plainer(x)]:
        y = dict(y, skipped=left) if left else y
        try:
            order = stage.order(y, y["place"], y["night"], y["seconds"], folder, seed=i)
            _told(y)                                           # what is written down about it afterwards must work too, or a finished cartoon is lost on its last step
        except Exception as e:
            why = why or f"{type(e).__name__}: {e} ({where(e)})"
            continue
        if left:
            db.log(f"Shot {i + 1} couldn't be planned as it was ({why}), so it's drawn without: {left}.")
        return order, y
    raise blender.BlenderError(f"shot {i + 1} can't be planned: {why}")


def where(err):
    """The file, line and function an error came from, so a crash can be found without seeing it happen."""
    import traceback
    from pathlib import Path
    tb = traceback.extract_tb(getattr(err, "__traceback__", None))
    return f"{Path(tb[-1].filename).name} line {tb[-1].lineno}, in {tb[-1].name}" if tb else "place unknown"


def _told(x):
    """What goes into the video's notes about one shot (make() keeps it for the last check and the report)."""
    from builder import beats
    return {"shows": x["shows"] or _shows(x), "plan": action.plan(x), **({"asks": beats.asks(x)} if x.get("beat") else {}), **({"lacks": l} if (l := perform.lacks(x, x["place"])) else {})}


def bonus(what, err, project_id=None):
    """A step that only makes a cartoon better broke: the cartoon goes on without it, and the log says where it broke. Stops, waits and used-up calls are passed on as they are."""
    from studio import jobs
    if isinstance(err, jobs.StudioError):
        raise err
    db.log(f"{what} broke, so the cartoon goes on without it: {type(err).__name__}: {err} ({where(err)}).", project_id)


def _simpler(x, i, folder, why):
    """The next simpler version of a shot that couldn't be drawn, or None."""
    for y, left in plainer(x):
        y = dict(y, skipped="; ".join(t for t in (x.get("skipped"), left) if t))
        try:
            stage.order(y, y["place"], y["night"], y["seconds"], folder, seed=i)
        except Exception:
            continue
        db.log(f"Shot {i + 1} couldn't be drawn as planned ({str(why)[:160]}), so it's drawn without: {left}.")
        return y
    return None


def rehearse(shots, folder, beat=lambda s: None):
    """_rehearse(), and when anything in it breaks, the shots as they were planned: a rehearsal is a bonus, and no cartoon is lost to one."""
    shots = [_plan(x, i, folder / "rehearsal")[1] for i, x in enumerate(shots)]
    try:
        return _rehearse(list(shots), folder, beat)
    except Exception as e:
        bonus("The rehearsal", e)
        return shots, []


def _rehearse(shots, folder, beat=lambda s: None):
    """The shots, after a look through the camera before anything is drawn (no pictures, no Claude calls). What's wrong with the basics (basics.py) is put right here: somebody steps
    nearer to what they touch, a thing leaves a face, the camera moves until everybody is seen. Returns (shots, what was changed)."""
    from studio import engines
    o = options.all()
    if not o["rehearse"] or blender.RUNNER:
        return shots, []
    fps, w, h = o["draw_fps"], 270, 480
    plan = lambda x, i: stage.order(x, x["place"], x["night"], x["seconds"], folder / "rehearsal", seed=i)      # noqa: E731
    keys = [_digest([x["say"], {k: v for k, v in plan(x, i).items() if k != "out"}, fps]) for i, x in enumerate(shots)]
    path, version = folder / "rehearsal.json", "shots 6 " + _worker_version()
    known = _done(path, version) or {}                         # {a shot's key: [its fix, still hidden, what's still wrong]}: after new pictures only those are rehearsed again
    around = [{"back": 1.25}, {"turn": 24}, {"turn": -24}, {"turn": 40, "back": 1.1}]        # for a shot with an action: look at it from somewhere else
    tries = [{"back": 1.25}, {"shot": "medium", "back": 1.15}, {"shot": "wide"}, {"turn": 28}, {"turn": -28}]
    does = lambda x: action.moments(x) is not None      # noqa: E731
    asked = [i for i, x in enumerate(shots) if (x["cast"] or x["things"]) and keys[i] not in known]
    best = {i: (-9, None, [], None) for i in asked}            # {shot: (how good, its fix, what's wrong, where what it's about is in the picture)}
    sure, cams, now, todo = {i: {} for i in asked}, {i: 0 for i in asked}, {i: None for i in asked}, list(asked)
    for turn in range(TURNS):
        if not todo:
            break
        beat("Rehearsing the shots" if not turn else "Moving the camera so everybody is seen")
        here = [dict(shots[i], fix=now[i]) if now[i] else shots[i] for i in todo]
        orders = [plan(x, i) for x, i in zip(here, todo)]
        try:
            with engines.heavy("the cartoon's rehearsal (Blender)"):
                seen = blender.rehearse(orders, w, h, fps)
        except blender.BlenderError as e:                       # a rehearsal is a bonus: the shots can be drawn without it
            print(f"(cartoon: no rehearsal: {e})", flush=True)
            return shots, []
        left, new = [], []
        if all(s is None for s, _ in seen) and len(seen) > 2:       # that's Blender, not the shots
            print(f"(cartoon: no rehearsal: {seen[0][1]})", flush=True)
            return shots, []
        for i, x, order, (s, acts) in zip(todo, here, orders, seen):
            if s is None:                                           # this one can't be built: a simpler picture of it, and the others go on
                y = _simpler(shots[i], i, folder / "rehearsal", acts)
                if y:
                    shots[i], keys[i], now[i], best[i] = y, None, None, (-9, None, [], None)
                    keys[i] = _digest([y["say"], {k: v for k, v in plan(y, i).items() if k != "out"}, fps])
                    new.append(i)
                continue
            wrong = [r for r in basics.judge(x, order, s, acts) if r[1] > 1 - SEEN]
            good = -sum(r[1] for r in wrong)
            if good > best[i][0] + .1:
                best[i] = good, now[i], wrong, words.matter(x, s, acts)
            if not wrong:
                continue
            more = {}
            for _, _, fix in wrong:                             # what's surely wrong first, then other places for the camera
                more = basics.merged(more, fix)
            first, ways = basics.merged(sure[i], more), around if does(x) else tries
            if first != sure[i]:
                sure[i], now[i] = first, {**first, **({"back": 1.15} if "bring" in more else {})}
            elif cams[i] < len(ways) and not any("reach" in r[0] for r in wrong):      # a hand that's too far off isn't the camera's fault
                sure[i] = {k: v for k, v in (best[i][1] or {}).items() if k in basics.FIXES}      # only what helped
                now[i], cams[i] = {**sure[i], **ways[cams[i]]}, cams[i] + 1
            else:
                continue
            left.append(i)
        todo = left + new
    if asked:
        said = lambda i: "; ".join(dict.fromkeys(r[0] for r in best[i][2] if basics.QUIET not in r[0]))      # noqa: E731
        known = _done(path, version, {**known, **{keys[i]: [best[i][1], any("face is hidden" in r[0] or "out of the picture" in r[0] for r in best[i][2]) and not does(shots[i]), said(i), best[i][3]] for i in asked}})
    mine = {i: known[k] for i, k in enumerate(keys) if k in known}
    got = {"fix": {str(i): r[0] for i, r in mine.items() if r[0]}, "hidden": [i + 1 for i, r in mine.items() if r[1]], "actions": {str(i + 1): r[2] for i, r in mine.items() if r[2]}}
    stand = words.lines([mine[i][3] if i in mine and len(mine[i]) > 3 else None for i in range(len(shots))])
    return [dict(x, **({"fix": got["fix"][str(i)]} if str(i) in got["fix"] else {}), **({"caption_y": stand[i]} if stand[i] != words.HOME else {}), **({"trouble": t} if (t := "; ".join([*([f"it can't be drawn as planned, left out: {x['skipped']}"] if x.get("skipped") else []), *([mine[i][2]] if i in mine and mine[i][2] else []), *missing(x)])) else {})) for i, x in enumerate(shots)], got


def _aside(folder, out):
    """Puts a finished shot's frames away under their key before another picture takes the place."""
    try:
        done = json.loads((out / "drawn.json").read_text(encoding="utf-8"))["for"]
    except (OSError, ValueError, KeyError):
        done = None
    if done:
        to = folder / "drawn" / str(done)
        shutil.rmtree(to, ignore_errors=True)
        to.parent.mkdir(exist_ok=True)
        shutil.move(str(out), str(to))
    shutil.rmtree(out, ignore_errors=True)


def _fetched(folder, out, key, want):
    """Brings back frames that were put away, when they are exactly what is asked for."""
    was = folder / "drawn" / key
    if not (_done(was / "drawn.json", key) and len(list(was.glob("f*.jpg"))) >= want):
        return False
    _aside(folder, out)
    shutil.move(str(was), str(out))
    return True


def draw(shots, folder, beat=lambda s: None):
    """Every shot's frames, a few seconds of cartoon at a time. Returns the folders in order."""
    from studio import engines
    o = options.all()
    fps, h = o["draw_fps"], o["draw_height"]
    w = h * 9 // 16 // 2 * 2
    orders, todo, tries = [], [], {}
    sign = lambda order: _digest([{k: v for k, v in order.items() if k != "out"}, w, h, fps, _worker_version()])      # noqa: E731
    for i in range(len(shots)):
        out = folder / "shots" / f"{i:03d}"
        order, x = _plan(shots[i], i, out)
        shots[i], key = x, sign(order)
        mark, want = out / "drawn.json", round(x["seconds"] * fps)
        have = sorted(out.glob("f*.jpg"))
        begun = _done(out / "begun.json", key)
        if not (_done(mark, key) and len(have) >= want) and _fetched(folder, out, key, want):
            orders.append(out)                                 # this very picture was drawn before: a repair that was put back doesn't cost its neighbours a new drawing
            continue
        if not (_done(mark, key) and len(have) >= want):
            if not begun:
                _aside(folder, out)
            elif have:
                have[-1].unlink()                              # the frame being written when it stopped may be half a picture
            out.mkdir(parents=True, exist_ok=True)
            _done(out / "begun.json", key, True)
            todo.append((i, order, key))
        orders.append(out)
    total = len(shots)
    while todo:
        batch, secs = [], 0.0
        while todo and (not batch or secs + todo[0][1]["seconds"] <= BATCH_S):
            batch.append(todo.pop(0))
            secs += batch[-1][1]["seconds"]
        beat(f"Drawing shot {batch[0][0] + 1} of {total}")
        with engines.heavy("the cartoon (Blender)"):
            clips = blender.tried([b[1] for b in batch], w, h, fps, o["draw_samples"])
        for (i, order, key), clip in zip(batch, clips):
            if clip["ok"] and len(list(orders[i].glob("f*.jpg"))) >= round(order["seconds"] * fps):
                _done(orders[i] / "drawn.json", key, True)
                continue
            why, tries[i] = clip.get("error") or "it came out short", tries.get(i, 0) + 1
            if tries[i] > 1:                                        # not just bad luck: a simpler picture, and the cartoon goes on
                y = _simpler(shots[i], i, orders[i], why)
                if not y or tries[i] > 6:
                    raise blender.BlenderError(f"shot {i + 1} can't be drawn: {why}")
                shots[i], order = y, stage.order(y, y["place"], y["night"], y["seconds"], orders[i], seed=i)
                key = sign(order)
            shutil.rmtree(orders[i], ignore_errors=True)
            orders[i].mkdir(parents=True, exist_ok=True)
            _done(orders[i] / "begun.json", key, True)
            todo.insert(0, (i, order, key))
    return orders


def _worker_version():
    return hashlib.sha1(blender.WORKER.read_bytes()).hexdigest()[:8]


def effects(shots, seconds, voice):
    """Sound effects from the pictures and the words: real noises (noises.py), whooshes at scene changes, a thump under what falls, rushing water, a mosquito."""
    from studio import sound
    n = int(seconds * RATE)
    t, rng = np.arange(n) / RATE, np.random.default_rng(4)
    cues = []
    out = np.zeros(n, dtype=np.float32)
    buzzing, water = np.zeros(n), np.zeros(n)
    for x in shots:
        a, b = int(x["from_"] * RATE), int((x["from_"] + x["seconds"]) * RATE)
        kind = {"pop": "pop", "hit": "payoff", "rise": "rehook", "whoosh": "cut"}.get(x["sfx"])
        if kind:
            cues.append({"t": x["from_"], "kind": kind})
        for c in x["cast"]:                                    # a thump when a foot or a body lands
            for does, at in ((c["does"], 0), ((c.get("next") or {}).get("does"), c.get("next_at") or x["seconds"] * .45)):
                hit = {"kick": .34, "shove": .36, "trip": .55, "stomp": .2, "drop": .7}.get(does)
                if hit and at + hit < x["seconds"] + .2:
                    cues.append({"t": x["from_"] + at + hit, "kind": "payoff"})
        if x.get("lamp") == "falls" or any(k["enters"] == "drops" for k in x["things"]) or any(c["does"] in ("fall", "swat") for c in x["cast"]):
            cues.append({"t": x["from_"] + .4, "kind": "payoff"})
        kinds = {k["kind"] for k in x["things"]}
        for name, track in (("mosquito", buzzing), ("flood", water)):
            if name in kinds:
                track[a:b] = 1
    soft = lambda e: np.convolve(e[::480], np.ones(8) / 8, "same").repeat(480)[:n] if n > 4800 else e      # noqa: E731
    if water.any():
        out += _pad(soft(water), n) * .10 * np.convolve(rng.normal(0, 1, n), np.ones(60) / 60, "same") * (1 + .5 * np.sin(2 * np.pi * .7 * t))
    if buzzing.any():
        f = 620 + 40 * np.sin(2 * np.pi * 3.1 * t) + 25 * np.sin(2 * np.pi * 7.3 * t)
        ph = 2 * np.pi * np.cumsum(f) / RATE
        out += _pad(soft(buzzing), n) * .028 * (np.sin(ph) + .5 * np.sign(np.sin(ph)))
    fx = sound.track(cues, seconds)
    if fx is not None:
        m = min(n, len(fx))
        out[:m] += fx[:m]
    out += noises.track(noises.cues(shots), _pad(voice, n))
    return out.astype(np.float32)


def _pad(x, n):
    return np.pad(x, (0, max(0, n - len(x))))[:n]


def soundtrack(script, shots, said, folder, vid):
    """Voice + effects (+ music when the music tool is installed), at TikTok's usual loudness."""
    from clipper import media
    from studio import engines, music
    n = said["seconds"]
    v, rate = media.read_wav(folder / "voice.wav")
    v = _pad(v[:, 0], int(n * RATE))
    mix = v + _pad(effects(shots, n, v), len(v))
    media.write_wav(folder / "mix.wav", mix / max(1.0, float(np.abs(mix).max())), RATE)
    src, note = folder / "mix.wav", "no music (its tool isn't installed)"
    if script["music"] and engines.installed("acestep") and options.all()["music"]:
        try:
            raw = folder / f"music_{_digest([script['music'], n])}.wav"
            if not raw.exists():
                with engines.heavy("background music (ACE-Step)"):
                    engines.run("acestep", "acestep_worker", {"caption": script["music"] + ", instrumental, no vocals", "duration": n + 3.5,
                                                              "out": str(raw), "seed": int(vid) * 7 + 3, "bpm": None})
            src, note = music.mix(folder / "mix.wav", raw, n, folder / "mixed.wav"), "with music"
        except Exception as e:                                 # music is a bonus: a video without it is still good
            note = f"no music ({str(e)[:120]})"
    media.run(["-y", "-i", src, "-af", "loudnorm=I=-15:TP=-1.5:LRA=11", "-ar", RATE, folder / "sound.wav"])
    return folder / "sound.wav", note


def captions(script, said):
    """[[from, to, word, strong]]: each word stays until the next one, or a moment after a pause begins."""
    from builder import original
    strong, ws = set(script.get("strong") or []), said["words"]
    out = []
    for i, (a, b, w) in enumerate(ws):
        until = ws[i + 1][0] if i + 1 < len(ws) else said["seconds"]
        out.append([a, min(until, b + .45), w, any(x in strong for x in original.words(w))])
    return out


def _shows(x):
    """What a shot is meant to show, in a few words, for the last check."""
    acts = [f"{p['action']}, so {p['after']}" if "action" in p else p["still"] for p in action.plan(x)]
    who = acts + [f"{c['who']} {c['does']}" + (f", then {c['next']['does']}" if c.get("next") else "") + f" ({c['mood']})" for c in x["cast"]]
    return "; ".join(who + [t["kind"] for t in x["things"][:3]])[:200]


def make(video_id, beat=lambda s: None):
    """The finished video's path. Safe to call again after a stop."""
    v = db.video(video_id)
    script, folder, o = v["script"], video_dir(video_id), options.all()
    from builder import clock, preview
    timed = lambda name: clock.step(video_id, name + (" again for repairs" if v["meta"].get("rounds") else ""))      # noqa: E731
    beat("Recording the voice")
    with timed("voice"):
        said = voice(script, folder)
    plain = v["meta"].get("plain")                             # this cartoon broke once on the way here (worker.py): straight to the drawing, as planned
    with timed("rehearsal"):
        shots, seen = rehearse(timeline(script, said, o["draw_fps"]), folder, beat) if not plain else ([_plan(x, i, folder / "rehearsal")[1] for i, x in enumerate(timeline(script, said, o["draw_fps"]))], [])
    better = None
    with timed("look before drawing"):
        try:
            better = None if plain else preview.check(video_id, script, shots, folder, beat, lambda s: rehearse(timeline(s, said, o["draw_fps"]), folder, beat)[0])
        except Exception as e:
            bonus("The look before drawing", e, v["project_id"])
    if better:
        script = better
        with timed("rehearsal"):
            shots, seen = rehearse(timeline(script, said, o["draw_fps"]), folder, beat)
    with timed("drawing"):
        folders = draw(shots, folder, beat)
    beat("Mixing the sound")
    with timed("sound"):
        wav, note = soundtrack(script, shots, said, folder, video_id)
    beat("Putting the video together")
    with timed("putting together"):
        out = compose.video([{"frames": f, "seconds": x["seconds"], "fps": o["draw_fps"], "caption_y": words.of(x)} for f, x in zip(folders, shots)],
                            captions(script, said), wav, folder / "video.mp4", group=o["caption_words"])
    db.update("videos", video_id, path=str(out), seconds=said["seconds"])
    if feel.directed(script):
        from builder import acting
        db.merge_meta(video_id, acting=acting.relevance(script), delivery=said.get("delivery"), rehearsal=seen or None)
    db.merge_meta(video_id, sound=note, timing=said["how"], shots=[{"from": x["from_"], "seconds": x["seconds"], "say": x["say"],
                                                                    "place": x["place"], "feel": x.get("feel"), **({"caption_y": words.of(x)} if words.of(x) != words.HOME else {}), **_told(x), **{k: x[k] for k in ("big", "joke", "skipped", "beat", "kind", "refused") if x.get(k)}} for x in shots])
    return out
