"""The feeling of each moment, shared by the voice, the faces, the camera and the checks, so all of them play the same beat.

The shot plan names one feeling per shot. voice_lines() turns them into directions for the voice, sentence by sentence, using only
what Chatterbox really has: how much feeling, how closely it keeps to the pace (lower = slower, more deliberate), how freely it
varies, and silence between lines. It has no tags for emotions, whispering or speed, so nothing here pretends it does."""
import re

# feeling: (what it is, for the shot plan), voice: + feeling, pace (cfg_weight), + variety (temperature), + loudness in dB, breath before (s); faces that fit
FEELS = {
    "calm": ("everything's fine, chatty", (-.1, .5, 0, 0, .18), ("neutral", "happy", "smug")),
    "funny": ("the punchline or a dry remark, said a bit too calmly", (0, .42, .05, 0, .3), ()),
    "suspense": ("something's about to happen: slower, held back", (-.15, .32, 0, -1.5, .34), ("worried", "scared", "confused", "shocked", "disbelief", "dead inside")),
    "surprise": ("it just happened", (.25, .5, .08, 1, .22), ("shocked", "scream", "scared", "disbelief", "excited", "confused", "worried")),
    "panic": ("losing it, words tumbling out", (.3, .5, .08, 1, .12), ("scream", "shocked", "scared", "worried", "frustrated", "angry")),
    "drama": ("a heavy, serious moment", (.15, .36, 0, .5, .32), ("angry", "sad", "worried", "shocked", "dead inside", "scared", "scream", "disbelief")),
    "excited": ("it's working, pure joy", (.25, .5, .06, 1, .15), ("excited", "happy", "smug")),
    "sad": ("defeated or touched", (0, .36, 0, -1, .3), ("sad", "worried", "dead inside")),
    "angry": ("furious, through the teeth", (.25, .45, 0, 1, .18), ("angry", "frustrated", "scream")),
}
BASE = (.8, .9, 1.05, 1.2, 1.35)                 # the approved voice's feeling at panic 1 to 5, a little lower because the moments add to it
FEELING = (.55, 1.6)                             # outside this it mumbles or falls apart
PAUSES = {"short": .3, "long": .55}
MOST_LONG = 5                                    # long pauses in a whole story: more of them and it stops flowing
SHORT = 4                                        # a sentence of fewer words is spoken in one breath with its neighbour; alone it comes out garbled


def of(shot, panic=1):
    """The shot's feeling; older scripts have none, then it follows the scene's panic."""
    return shot.get("feel") or ("calm", "calm", "funny", "surprise", "panic")[min(5, max(1, int(panic or 1))) - 1]


def directed(script):
    """True when the shot plan gave its shots a feeling (scripts from before 2026-12-24 keep the voice they had)."""
    return any(x.get("feel") for s in script["scenes"] for x in s.get("shots") or [])


def voice_lines(script):
    """[{"text", "scene", "feel", "exaggeration", "cfg_weight", "temperature", "gain", "pause"}]: the story sentence by sentence, each with its own delivery.
    pause = silence before it, in seconds. The words are never changed."""
    out, longs = [], 0
    for i, s in enumerate(script["scenes"]):
        panic = min(5, max(1, int(s.get("panic") or 1)))
        words = [(w, x, k) for x in s["shots"] for k, w in enumerate(x["say"].split())]
        line = []
        for j, (w, x, k) in enumerate(words):
            line.append((w, x, k))
            if re.search(r"[.!?][\"')\u201d\u2019]*$", w) or j == len(words) - 1:
                feels = [of(y, panic) for _, y, _ in line]
                # its strongest moment colours the sentence: the feeling most of its words have, or the last one when it turns
                feel = feels[-1] if feels.count(feels[-1]) * 3 >= len(feels) else max(set(feels), key=feels.count)
                more, pace, vary, gain, breath = FEELS[feel][1]
                first = line[0][1] if line[0][2] == 0 else {}
                want = first.get("pause")
                if want == "long":
                    longs += 1
                    want = "long" if longs <= MOST_LONG else "short"
                text = " ".join(v for v, _, _ in line)
                row = {"text": text, "scene": i, "feel": feel, "exaggeration": round(min(FEELING[1], max(FEELING[0], BASE[panic - 1] + more)), 2),
                       "cfg_weight": pace, "temperature": round(.8 + vary, 2), "gain": gain, "pause": PAUSES.get(want, breath)}
                last = out[-1] if out else None
                if last and not want and last["scene"] == i and min(len(last["text"].split()), len(line)) < SHORT and len(last["text"] + text) < 200:
                    keep = last if len(last["text"].split()) >= len(line) else row
                    out[-1] = dict(keep, text=last["text"] + " " + text, pause=last["pause"])
                else:
                    out.append(row)
                line = []
    if out:
        out[0]["pause"] = 0
    return out


def marks(script):
    """[(number of the word in the story, "pause" or "stress", how)]: pauses in the middle of a sentence, and the words to lean on."""
    out, n, prev, lean = [], 0, ".", None
    bare = lambda w: re.sub(r"\W", "", w).lower()               # noqa: E731
    for s in script["scenes"]:
        for x in s["shots"]:
            ws = x["say"].split()
            if x.get("pause") and not re.search(r"[.!?][\"')\u201d\u2019]*$", prev):
                out.append((n, "pause", min(.42, PAUSES[x["pause"]])))
            want = [bare(w) for w in str(x.get("stress") or "").split()]
            k = next((i for i, w in enumerate(ws) if want and bare(w) == want[-1]), None)
            if k is not None:
                lean = (n + k, "stress", 2.5)                        # one a sentence, its last: leaning on every phrase sounds like selling
            n += len(ws)
            if lean and re.search(r"[.!?][\"')\u201d\u2019]*$", x["say"]):
                out.append(lean)
                lean = None
            prev = ws[-1] if ws else prev
    return out
