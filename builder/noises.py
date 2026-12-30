"""Real sound effects for the cartoons: doors, glass, sirens, crowds, animals, machines.

Three things ask for a noise, the first one wins: the writer ("sounds" of a shot, on a word), the words themselves ("the sirens"), and what the
picture shows (somebody knocks, a pan drops, a police car drives in). A place, person or thing nobody has heard of simply gets the writer's noises,
so new scenes need nothing here. The files are in noises_audio/ (free for any use, see LICENSES.md there); a noise that can't be read is left out.

Every noise is set against how loud this narration is, and gets quieter while somebody speaks, so the words always win."""
import functools
import re
import tempfile
from pathlib import Path

import numpy as np

from builder import action, recorded

FOLDER = Path(__file__).resolve().parent / "noises_audio"
RATE = 48000
# name: (file or None when made here, kind, longest seconds). hit = short, on a moment; long = goes on for a bit; bed = as long as the shot, far behind the voice
NOISES = {
    "siren": ("siren-pass", "long", 4.0), "tires screech": ("tyres-screech", "long", 1.8), "car horn": ("car_horn-honk", "hit", 1.0),
    "engine": ("car_engine-start", "long", 2.5), "truck": ("truck-reverse", "long", 3.0), "crash": ("break-crate", "hit", .9),
    "glass break": ("plate-break", "hit", 1.4), "light bulb break": ("bulb-burst", "hit", .7), "door slam": ("door-slam", "hit", .7),
    "door creak": ("door-creak", "long", 2.0), "door knock": ("knock-door", "hit", .9), "doorbell": ("doorbell-ring", "long", 1.6),
    "cheer": ("crowd-cheer", "long", 2.6), "boo": ("crowd-boo", "long", 2.6), "crowd laugh": ("laugh-crowd", "long", 2.2),
    "applause": ("applause-audience", "long", 2.6), "crowd": ("cafe-busy", "bed", 6.0), "dog bark": ("dog-small", "hit", .7),
    "cat meow": ("cat-meow", "hit", 1.3), "squeaky toy": ("toy-squeak", "hit", .6), "rooster": ("rooster-crow", "long", 1.7),
    "goat": ("goat-bleat", "hit", 1.0), "cow": ("cow-moo", "long", 2.0), "flies": ("fly-buzz", "bed", 4.0), "crickets": ("night-crickets", "long", 2.0),
    "baby cry": ("baby-cry", "long", 2.2), "snore": ("snore-person", "long", 3.0), "sneeze": ("sneeze-person", "hit", 1.2),
    "phone ring": ("phone-ring", "long", 1.6), "alarm clock": (None, "long", 1.5), "ding": ("bell-desk", "hit", 1.4),
    "cash register": ("cash_register-open", "hit", 1.2), "coins": ("coin-cup", "hit", .9), "sizzle": ("pan-sizzle", "long", 2.5),
    "pan clang": ("pot-clang", "hit", 1.2), "toilet flush": ("toilet-flush", "long", 3.0), "shower": ("shower-run", "bed", 6.0),
    "water": ("faucet-run", "bed", 4.0), "splash": ("splash-plunge", "hit", .7), "pour": ("drink-pour", "long", 2.2),
    "thunder": ("thunder-crack", "long", 3.0), "rain": ("rain-street", "bed", 6.0), "fire": ("fire-camp", "bed", 6.0),
    "explosion": ("explosion-big", "hit", 2.0), "body fall": ("person-fall", "hit", 1.0), "slap": ("slapstick-crack", "hit", .5),
    "punch": ("punch-body", "hit", .4), "record scratch": ("record-scratch", "hit", 1.0), "balloon pop": ("balloon-burst", "hit", .35),
    "paper rip": ("paper-rip", "hit", 1.0), "paper": ("paper-crumple", "hit", .9), "office machine": ("shredder-paper", "bed", 6.0),
    "saw": ("saw-wood", "long", 2.4), "chainsaw": ("chainsaw-cut", "long", 2.6), "drill": ("drill-electric", "long", 2.2),
    "lawn mower": ("lawn_mower-run", "long", 3.0), "vacuum cleaner": ("vacuum-cleaner", "long", 3.0),
    "helicopter": ("helicopter-rotor", "long", 3.5), "airplane": ("pass-jet", "long", 3.5), "train horn": ("train-horn", "long", 2.2),
    "gong": ("gong-hit", "long", 2.5), "drum roll": ("drum-roll", "long", 2.0), "whistle": ("whistle-person", "hit", 1.0),
    "bite": ("apple-bite", "hit", .6), "typing": ("typing", "long", 2.0), "footstep": ("step-wood", "step", .4), "ladder step": ("step-metal", "step", .45),
    "pop": (None, "hit", .15),
}
MENU = [k for k, v in NOISES.items() if v[1] != "step" and k != "pop"]      # steps and the little pop of a kiss are put in by code
LEVEL = {"hit": -7.0, "long": -13.0, "bed": -21.0, "step": -15.0}      # dB against the narration
UNDER = {"hit": -3.0, "long": -5.0, "bed": -3.0, "step": -2.0}         # and this much less while somebody is speaking
AGAIN = 5.0                                                     # seconds before the same noise is heard again
CROWDED = 1.0                                                   # at most one noise in this many seconds (beds and steps don't count)
SAID = [(re.compile(p, re.I), n) for p, n in (
    (r"\bsirens?\b", "siren"), (r"\bdoorbell\b", "doorbell"), (r"\bknock(?:s|ed|ing)?\b(?= (?:on|at) )", "door knock"),
    (r"\bslam(?:s|med|ming)?\b(?=(?: \w+){0,3} doors?\b)", "door slam"), (r"\bdoors? slam(?:s|med)?\b", "door slam"),
    (r"\b(?:shatter(?:s|ed)?|smash(?:es|ed)?)\b(?=(?: \w+){0,3} (?:window|glass|vase|mirror|plate|tv)s?\b)", "glass break"),
    (r"\bexplo(?:des?|ded|sion)\b", "explosion"), (r"\bthunder\b", "thunder"), (r"\bflush(?:es|ed)?\b", "toilet flush"), (r"\bapplau(?:ds?|ded|se)\b", "applause"),
    (r"\bcheer(?:s|ed|ing)\b", "cheer"), (r"\bboo(?:s|ed|ing)\b", "boo"), (r"\bbark(?:s|ed|ing)?\b", "dog bark"), (r"\bmeow(?:s|ed|ing)?\b", "cat meow"),
    (r"\bsnor(?:es?|ed|ing)\b", "snore"), (r"\bsneez(?:es?|ed|ing)\b", "sneeze"), (r"\bhelicopters?\b", "helicopter"), (r"\bchainsaw\b", "chainsaw"),
    (r"\blawn ?mower\b", "lawn mower"), (r"\bhonk(?:s|ed|ing)?\b", "car horn"), (r"\bphone(?: \w+)? r(?:ings|ang|inging)\b", "phone ring"),
    (r"\balarm (?:goes|went) off\b", "alarm clock"))]
NOT = re.compile(r"\b(?:no|not|never|without|don't|didn't|doesn't|isn't|wasn't)(?: \w+)?\s*$", re.I)      # "there was no siren"
FALLS = {"bottle": "glass break", "glass": "glass break", "pan": "pan clang", "bucket": "pan clang", "hammer": "pan clang", "knife": "pan clang", "money": "coins",
         "duck": "squeaky toy", "dog": "dog bark", "cat": "cat meow", "phone": "crash", "clock": "crash", "ladder": "pan clang", "paper": "paper", "bed": "crash",
         "chair": "crash", "boxes": "body fall", "parcel": "body fall", "printer": "crash", "car": "crash", "truck": "crash", "police car": "crash"}
THERE = {"police car": "siren", "clock": "alarm clock", "hole": "crash", "truck": "truck", "dog": "dog bark", "cat": "cat meow", "duck": "squeaky toy",
         "ducks": "squeaky toy", "papers": "paper"}
BEDS = {"fire": "fire", "crowd": "crowd", "printer": "office machine", "jet": "shower"}
ENDLESS = ("fire", "rain")                                       # heard as long as it's there; every other bed only at first, or it wears you out
DOES = {"knock": ("door knock", .1), "kick": ("punch", .34), "shove": ("punch", .36), "swat": ("slap", .46), "trip": ("body fall", .55), "fall": ("body fall", .4),
        "pour": ("pour", .2), "sleep": ("snore", .2), "eat": ("bite", .3), "cut": ("saw", .1), "type": ("typing", .1)}      # and when it lands
STEPS = {"run": ("footstep", .29), "walk": ("footstep", .5), "climb": ("ladder step", .5), "stomp": ("footstep", .3)}


def menu():
    return ", ".join(MENU)


def tidy(rows, say):
    """The writer's noises for a shot, only ones that exist and at most two: [{"noise", "word"}]."""
    out = []
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict) and r.get("noise") in MENU and r["noise"] not in [x["noise"] for x in out]:
            out.append({"noise": r["noise"], "word": str(r.get("word") or "")[:30]})
    return out[:2]


def _bare(w):
    return "".join(c for c in w.lower() if c.isalnum())


def spoken(shot):
    """[(noise, which word of the shot it lands on, who asked)] from the writer, or else from the words themselves."""
    ws, out = shot["say"].split(), []
    for r in shot.get("sounds") or []:
        want = _bare((r.get("word") or "").split()[-1]) if (r.get("word") or "").split() else ""
        out.append((r["noise"], next((i for i, w in enumerate(ws) if want and _bare(w) == want), 0), "writer"))
    if not out:
        say = " ".join(ws)
        for rule, noise in SAID:
            m = rule.search(say)
            if m and not NOT.search(say[:m.start()]):
                out.append((noise, len(say[:m.start()].split()), "words"))
    return out


def cues(shots):
    """What is heard when, from the timed shots: [{"t", "noise", "for"}]. "for" is how long at most."""
    asked, beds, steps, there = [], [], [], set()
    for n, x in enumerate(shots):
        a, end = x["from_"], x["from_"] + x["seconds"]
        for noise, at, who in x.get("noises") or []:
            if NOISES[noise][1] == "bed":
                beds.append([noise, a + at, end])
            else:
                asked.append((0 if who == "writer" else 1, a + at, noise))
        kinds = {}
        for t in x["things"]:
            kind, new = t["kind"], t.get("start", .12) > 0 and not (n and t["kind"] in there)
            kinds[kind] = t
            if t.get("enters") == "drops" and t.get("start", .12) > 0:
                asked.append((2, a + .4, FALLS.get(kind, "body fall")))
            elif t.get("enters") == "drives" and t.get("start", .12) > 0:
                asked.append((2, a + .1, "siren" if kind == "police car" else "tires screech"))
            elif new and kind in THERE:
                asked.append((3, a + .12, THERE[kind]))
            elif new and kind == "phone" and t.get("text"):
                asked.append((3, a + .12, "ding"))
            if kind in BEDS:
                beds.append([BEDS[kind], a, end])
        there = set(kinds)
        if x.get("lamp") == "falls":
            asked.append((2, a + .5, "light bulb break"))
        asked += [(2, a + t, noise) for t, noise in action.heard(x) if noise in NOISES]      # a noise that isn't there is left out: it once stopped a whole drawn cartoon (56)
        busy = {q.get("who") for q in x.get("action") or []}
        for c in x["cast"]:
            if c["who"] in busy:                                    # what they do is heard above
                continue
            two = c.get("next") or {}
            turn = c.get("next_at") or x["seconds"] * .45
            for does, at, until in ((c["does"], 0, turn if two else x["seconds"]), (two.get("does"), turn, x["seconds"])):
                if does in ("fall", "trip") and c.get("down"):                # lies there already
                    continue
                if does == "drop":
                    asked.append((2, a + at + .7, FALLS.get(c.get("holds"), "body fall")))
                elif does == "knock" and not (x["place"] == "street" or re.search(r"\bdoors?\b", x["say"], re.I)):
                    asked.append((2, a + at + .13, "punch"))          # no door here: they bang on a printer or on somebody
                elif recorded.MOVES.get(does, {}).get("lands") and at + recorded.MOVES[does]["lands"] < x["seconds"]:
                    asked.append((2, a + at + recorded.MOVES[does]["lands"], "body fall"))
                elif does in DOES:
                    asked.append((2, a + at + DOES[does][1], DOES[does][0]))
                elif does in STEPS and x["place"] != "space":
                    noise, gap = STEPS[does]
                    steps += [(a + s, noise) for s in np.arange(at + .1, min(until, at + 3.0), gap)]
    out, last = [], {}
    for rank, t, noise in sorted(asked):                            # who matters more gets the moment
        if t >= shots[-1]["from_"] + shots[-1]["seconds"] - .1:
            continue
        near = CROWDED if rank else .3
        if any(abs(t - o["t"]) < near for o in out) or any(abs(t - o) < AGAIN for o in last.get(noise, [])):
            continue
        out.append({"t": round(float(t), 3), "noise": noise, "for": NOISES[noise][2]})
        last.setdefault(noise, []).append(t)
    joined = []
    for noise, a, b in sorted(beds):                                # the same fire in the next shot goes on, it doesn't start again
        if joined and joined[-1][0] == noise and a <= joined[-1][2] + .05:
            joined[-1][2] = max(b, joined[-1][2])
        else:
            joined.append([noise, a, b])
    out += [{"t": round(float(a), 3), "noise": k, "for": round(float(b - a if k in ENDLESS else min(b - a, NOISES[k][2])), 3)} for k, a, b in joined]
    free = [t for t, _ in steps if not any(NOISES[o["noise"]][1] == "hit" and abs(t - o["t"]) < .12 for o in out)]
    out += [{"t": round(float(t), 3), "noise": k, "for": NOISES[k][2]} for t, k in sorted(steps) if t in free]
    return sorted(out, key=lambda o: o["t"])


def _alarm():
    """A bedside alarm clock: beep-beep-beep-beep, twice."""
    t = np.arange(int(RATE * 1.5)) / RATE
    on = ((t % .5) < .36) & ((t % .09) < .055)
    return sum(np.sin(2 * np.pi * 2048 * k * t) / k for k in (1, 3, 5)) * np.convolve(on, np.ones(96) / 96, "same")


def _pop():
    """A kiss, or something small that lands: a short round pop."""
    t = np.arange(int(RATE * .12)) / RATE
    return np.sin(2 * np.pi * (380 * t + 2600 * t ** 2)) * np.minimum(1, t / .004) * np.exp(-t / .03)


def _loud(x, window=.05):
    """How loud its loudest moment is (RMS)."""
    n = max(1, int(RATE * window))
    e = np.concatenate([[0.0], np.cumsum(x.astype(np.float64) ** 2)])
    n = min(n, len(x))
    return float(np.sqrt(max(1e-12, (e[n:] - e[:-n]).max() / n)))


@functools.lru_cache(maxsize=None)
def clip(noise):
    """A noise's sound, its loudest moment at 1.0 RMS, or None when its file can't be read."""
    from clipper import media
    name = NOISES[noise][0]
    if name is None:
        x = _pop() if noise == "pop" else _alarm()
    else:
        try:
            with tempfile.TemporaryDirectory() as d:
                out = Path(d) / "x.wav"
                media.run(["-y", "-i", FOLDER / f"{name}.mp3", "-ac", 1, "-ar", RATE, "-c:a", "pcm_s16le", out], timeout=60)
                x = media.read_wav(out)[0][:, 0]
        except Exception as e:                                      # a noise is a bonus: the cartoon goes on without it
            print(f"(cartoon: the sound \"{noise}\" can't be read: {str(e)[:100]})", flush=True)
            return None
    heard = np.flatnonzero(np.abs(x) > .02 * np.abs(x).max()) if len(x) else []
    if not len(heard):
        return None
    x = x[heard[0]:]                                                # starts at once, so it lands on its moment
    return (x / _loud(x, .05 if NOISES[noise][1] in ("hit", "step") else .3)).astype(np.float32)


def speaking(voice):
    """(how loud the narration is while it speaks, 0-1 per sample: is somebody speaking)."""
    n = RATE // 50
    k = max(1, len(voice) // n)
    e = np.sqrt(np.mean(np.pad(voice, (0, max(0, k * n - len(voice))))[:k * n].reshape(k, n).astype(np.float64) ** 2, axis=1))
    top = float(np.percentile(e, 95)) if e.any() else 0.0
    on = e > .15 * top if top else np.zeros(k, bool)
    level = float(np.sqrt(np.mean(e[on] ** 2))) if on.any() else .1
    soft = np.convolve(np.pad(on.astype(float), 6, "edge"), np.ones(13) / 13, "valid")       # opens and closes over a quarter of a second
    return level, np.interp(np.arange(len(voice)), (np.arange(k) + .5) * n, soft).astype(np.float32)


def track(cue, voice):
    """The noises on one track as long as the voice."""
    out = np.zeros(len(voice), dtype=np.float32)
    level, on = speaking(voice)
    for c in cue:
        x, kind = clip(c["noise"]), NOISES[c["noise"]][1]
        a = int(c["t"] * RATE)
        n = min(int(c["for"] * RATE), len(out) - a)
        if x is None or n <= 0:
            continue
        if kind == "bed" and len(x) < n:                            # goes round, each turn faded into the next
            f = min(RATE // 4, len(x) // 4)
            ramp = np.linspace(0, 1, f, dtype=np.float32)
            loop = x.copy()
            while len(loop) < n:
                loop = np.concatenate([loop[:-f], loop[-f:] * (1 - ramp) + x[:f] * ramp, x[f:]])
            x = loop
        cut = len(x) > n
        x = x[:n].copy()
        fade = min(len(x), int(RATE * (.25 if kind in ("bed", "long") else .06)))
        if cut or kind == "bed":
            x[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
        if kind == "bed":
            x[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
        b = a + len(x)
        out[a:b] += x * level * 10 ** ((LEVEL[kind] + UNDER[kind] * on[a:b]) / 20)
    return out
