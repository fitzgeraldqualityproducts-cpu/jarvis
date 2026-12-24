"""The feeling of each moment, shared by the voice, the faces, the camera and the checks, so all of them play the same beat.

The shot plan names one feeling per shot. voice_lines() turns them into directions for the voice, sentence by sentence, using only
what Chatterbox really has: how much feeling, how closely it keeps to the pace (lower = slower, more deliberate), how freely it
varies, and silence between lines. It has no tags for emotions, whispering or speed, so nothing here pretends it does. The tempo and the choice between
several takes (by pitch, pace and ending) come after the recording, in delivery.py."""
import re

# feeling: (what it is, for the shot plan), voice: + feeling, pace (cfg_weight), + variety (temperature), + loudness in dB, breath before (s),
# tempo (the finished line, a little faster or slower), pitch (semitones above or below this teller's usual voice); faces that fit
FEELS = {
    "calm": ("everything's fine, chatty", (-.05, .5, 0, 0, .16, 1, -1), ("neutral", "happy", "smug")),
    "curious": ("leaning in: huh, what's that?", (.05, .42, .04, 0, .2, .97, 0), ("confused", "neutral", "smug", "worried", "disbelief")),
    "funny": ("the punchline or a dry remark, said a bit too calmly", (0, .4, .04, 0, .36, .93, -2), ()),
    "suspense": ("something's about to happen: slower, held back", (-.1, .32, 0, -1.5, .4, .86, -3), ("worried", "scared", "confused", "shocked", "disbelief", "dead inside")),
    "surprise": ("it just happened", (.15, .48, .06, 1, .14, 1.04, 3), ("shocked", "scream", "scared", "disbelief", "excited", "confused", "worried")),
    "worried": ("it's dawning on you that this is bad", (.05, .42, .02, -.5, .22, .98, 0), ("worried", "scared", "confused", "sad", "shocked", "disbelief")),
    "panic": ("losing it, words tumbling out", (.2, .5, .06, 1, .05, 1.13, 4), ("scream", "shocked", "scared", "worried", "frustrated", "angry")),
    "drama": ("a heavy, serious moment, no joke in it", (.05, .36, 0, 0, .42, .88, -2.5), ("angry", "sad", "worried", "shocked", "dead inside", "scared", "scream", "disbelief")),
    "excited": ("it's working, pure joy", (.15, .5, .05, 1, .08, 1.08, 3), ("excited", "happy", "smug")),
    "sad": ("defeated or touched", (-.05, .36, 0, -1, .4, .88, -3), ("sad", "worried", "dead inside")),
    "angry": ("furious or fed up, through the teeth", (.15, .45, 0, 1, .1, 1.06, 2), ("angry", "frustrated", "scream")),
    "relief": ("phew: the shoulders drop, for now or for good", (-.05, .4, 0, -.5, .44, .92, -2), ("happy", "neutral", "smug", "excited", "sad")),
}
# How much feeling at panic 1 to 5. Two mistakes to stay between: .8 to 1.35 (1.6 in a panic) with a single take leapt up to 19 semitones between two
# sentences; .5 to .85 (1.1) was steady, but Connor missed the old one's emotion (2026-12-24). delivery.choose() keeps the leaps out now.
BASE = (.65, .75, .9, 1.05, 1.2)
FEELING = (.5, 1.45)
PAUSES = {"short": .34, "long": .6}
MOST_LONG = 5                                    # long pauses in a whole story: more of them and it stops flowing
SHORT = 4                                        # a sentence of fewer words is spoken in one breath with its neighbour; alone it comes out garbled
HALF = 7                                         # half a sentence of fewer words stays with its other half, also where the scene changes: alone it gets a stray noise at its end
TURN = 10                                        # a long sentence that changes its feeling is spoken in two parts, each at least this many words
ENDS, COMMA = re.compile(r"[.!?][\"')\u201d\u2019]*$"), re.compile(r"[,;:][\"')\u201d\u2019]*$")


def of(shot, panic=1):
    """The shot's feeling; older scripts have none, then it follows the scene's panic."""
    return shot.get("feel") or ("calm", "calm", "funny", "surprise", "panic")[min(5, max(1, int(panic or 1))) - 1]


def directed(script):
    """True when the shot plan gave its shots a feeling (scripts from before 2026-12-24 keep the voice they had)."""
    return any(x.get("feel") for s in script["scenes"] for x in s.get("shots") or [])


def _strongest(feels):
    """The feeling of a line: the last one when it turns there, or else the one most of its words have."""
    return feels[-1] if feels.count(feels[-1]) * 3 >= len(feels) else max(set(feels), key=feels.count)


def _parts(line, panic):
    """A long sentence whose feeling changes, cut where it changes (always at a comma): said in one go it would have one mood from start to end."""
    out, start = [], 0
    for i in range(1, len(line)):
        turns = line[i][2] == 0 and COMMA.search(line[i - 1][0]) and of(line[i][1], panic) != of(line[i - 1][1], panic)
        if turns and i - start >= TURN and len(line) - i >= TURN:
            out.append(line[start:i])
            start = i
    return out + [line[start:]]


def voice_lines(script):
    """[{"text", "scene", "feel", "panic", "exaggeration", "cfg_weight", "temperature", "gain", "tempo", "pitch", "pause"}]: the story line by line, each with its
    own delivery. pause = silence before it, in seconds. The words are never changed."""
    out, longs = [], 0
    for i, s in enumerate(script["scenes"]):
        panic = min(5, max(1, int(s.get("panic") or 1)))
        words = [(w, x, k) for x in s["shots"] for k, w in enumerate(x["say"].split())]
        line = []
        for j, (w, x, k) in enumerate(words):
            line.append((w, x, k))
            if not (ENDS.search(w) or j == len(words) - 1):
                continue
            for n, part in enumerate(_parts(line, panic)):
                feel = _strongest([of(y, panic) for _, y, _ in part])
                more, pace, vary, gain, breath, tempo, pitch = FEELS[feel][1]
                first = part[0][1] if part[0][2] == 0 else {}
                want = first.get("pause")
                if want == "long":
                    longs += 1
                    want = "long" if longs <= MOST_LONG else "short"
                row = {"text": " ".join(v for v, _, _ in part), "scene": i, "feel": feel, "panic": panic,
                       "exaggeration": round(min(FEELING[1], max(FEELING[0], BASE[panic - 1] + more)), 2), "cfg_weight": pace,
                       "temperature": round(.8 + vary, 2), "gain": round(gain + .25 * (panic - 3), 2), "tempo": round(tempo + .02 * (panic - 3), 3), "pitch": pitch}
                last = out[-1] if out else None
                row["pause"] = PAUSES[want] if want else _breath(last, row, breath, inside=bool(last) and not ENDS.search(last["text"]))
                few, inside = min(len(last["text"].split()), len(part)) if last else 0, last and not ENDS.search(last["text"])
                if last and not want and (few < SHORT and last["scene"] == i or few < HALF and inside) and len(last["text"] + row["text"]) < 200:
                    keep = last if len(last["text"].split()) >= len(part) else row
                    out[-1] = dict(keep, text=last["text"] + " " + row["text"], pause=last["pause"])
                else:
                    out.append(row)
            line = []
    if out:
        out[0]["pause"] = 0
    return out


def _breath(last, row, breath, inside=False):
    """The silence before a line that has no pause of its own: what a teller would leave there. In a panic there's hardly time to breathe; after a shock
    it needs a moment to land; after a long sentence the lungs are empty."""
    if not last:
        return 0
    if inside:                                                  # the middle of a sentence: just the comma, or a beat before something creeps up
        return .14 if row["feel"] in ("suspense", "funny", "drama", "sad") else .02
    t = breath * (1.18 - .08 * row["panic"])
    if last["feel"] in ("surprise", "panic") and row["feel"] not in ("panic", "surprise", "excited", "angry"):
        t += .14
    if len(last["text"].split()) > 22 and row["feel"] != "panic":
        t += .07
    return round(max(.06, t), 2)


def commas(script):
    """{number of the word in the story: the longest silence allowed before it}: pauses the voice makes by itself, where nobody would leave them. A pause
    the plan asked for isn't in here."""
    out, n, prev = {}, 0, "."
    for s in script["scenes"]:
        panic = min(5, max(1, int(s.get("panic") or 1)))
        for x in s["shots"]:
            slow = of(x, panic) in ("suspense", "sad", "drama", "funny", "relief")
            for k, w in enumerate(x["say"].split()):
                if not ENDS.search(prev) and not (k == 0 and x.get("pause")):
                    out[n] = (.26 if slow else .16 if panic < 4 else .11) if COMMA.search(prev) else .14 if slow else .07
                prev, n = w, n + 1
    return out


def marks(script):
    """[(number of the word in the story, "pause" or "stress", how)]: pauses in the middle of a sentence, and the words to lean on."""
    out, n, prev, lean = [], 0, ".", None
    bare = lambda w: re.sub(r"\W", "", w).lower()               # noqa: E731
    for s in script["scenes"]:
        for x in s["shots"]:
            ws = x["say"].split()
            if x.get("pause") and not ENDS.search(prev):
                out.append((n, "pause", min(.42, PAUSES[x["pause"]])))
            want = [bare(w) for w in str(x.get("stress") or "").split()]
            k = next((i for i, w in enumerate(ws) if want and bare(w) == want[-1]), None)
            if k is not None:
                lean = (n + k, "stress", 2.5)                        # one a sentence, its last: leaning on every phrase sounds like selling
            n += len(ws)
            if lean and ENDS.search(x["say"]):
                out.append(lean)
                lean = None
            prev = ws[-1] if ws else prev
    return out
