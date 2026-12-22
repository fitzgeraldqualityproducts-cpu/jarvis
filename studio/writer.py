"""The new script writer: a short rulebook and its own Claude model (Connor, 2026-12-21).

The writer's rulebook had grown to about 33,000 characters over a dozen audits, and parts contradicted each other
(52-57 words, but old lessons still asked for 75-95; never say the working, but "derive every multiplier out loud").
A script-only test wrote the same 5 ideas four ways and scored them blind: this short rulebook on Opus 5.6 averaged
8.1 and was best on 4 of 5; the long one on the studio's usual model averaged 6.8. It also reads about 60% less.

OFF until Connor approves a held test Short: config "new_writer": true, or `studio test --new-writer` for one run.
The model is config "script_model" (default MODEL); only the calls that write or rewrite a whole script use it. The
fact-check, the judge and every other call keep the usual model. If this computer's Claude Code can't use that
model, the call falls back to the usual one (claude._claude).

The facts, the JSON shape and every check after the writing stay the same. A length test's own word limits, the
channel's fun formats, Connor's own notes and his thumbs up/down still reach the writer; the automatic lessons,
the example scripts and the gold set don't (they are what the long rulebook piled up)."""

import re

FORCE = False                     # --new-writer: on for this run only
MODEL = "claude-opus-5-6"

RULES = """You write YouTube Shorts for {name}, a science channel for curious American adults who are scrolling and hear each line once.

THE GOAL: one true thing so surprising that the viewer stops, feels it, and tells someone about it later. Every line serves that one thing. If a line could be cut and nobody would miss it, cut it.

Topic: {title}
What it could show: {angle}
A possible opening (improve on it): {hook}

FACTS YOU MAY USE (skip any that have nothing to do with the topic):
{facts}{extra}

HOW A GOOD ONE WORKS
1. Open with a question the viewer instantly wants answered, about something they can picture. At most 12 words, with the question or the number in the first four.
2. Say only what a newcomer needs in order to be surprised.
3. By about the middle, land the answer: the real amount, in plain words, made physical by ONE comparison the viewer can see or feel.
4. Then one or two lines that make it hit harder, usually the simple reason it's true.
5. End on one plain sentence that says the answer again from a new side and makes sense on its own. Not a joke, a new picture to work out, or an order to the viewer. Ask for a comment only if there's a real guess to make. Never ask for likes or follows.

It should sound like a smart friend telling you something wild across a table: contractions, whole sentences that flow into each other, "you" where it fits. No lecturing, no hype words, no notes, no questions in the middle.

LIMITS
- {lo}-{hi} words in total. Count them.
- At most three numbers said out loud, rounded the way people talk, in US units. Work the sums out in "calcs", never aloud.
- Every number and claim about this topic comes from the facts above. Everyday knowledge and textbook science are fine: mark those lines ["general"]. If you assume a value, say so in a few words.
- Each line shows something a camera could film or a simple drawing could show.

THREE THAT WORK (learn the feel; don't reuse their words or topics)

"How heavy is that fluffy white cloud over your house? It looks like cotton, but it's tiny drops of water. A typical one, a kilometer on each side, holds about a million pounds. That's a hundred elephants floating over your roof. It stays up because each drop is so small that rising air can carry it."

"How fast would rain hit you if there were no air? A drop can start more than a mile up. With nothing to slow it down, it'd reach you at around 440 miles an hour, faster than any race car. But air pushes back, so it lands at about 20. Air is your umbrella."

"How cold is it right outside your airplane window? You're in a T-shirt at 36,000 feet. A few inches away it's about 70 below zero, colder than a typical day at the South Pole. Up there you're miles from the warm ground that heats our air. The coldest place you've ever been was probably a window seat."

Work out the science first, then write the words. In the JSON, "model" is that working; each line has a "beat" ("hook" first, "setup", "math", exactly one "payoff" for the answer, "loop" last), what the viewer learns, the model quantities it "uses", the background keys it "tells" and the ones it "needs" (told in that line or earlier), and a "visual". Also give 5 different hooks that could each replace line 1, and 3 honest titles under 60 characters."""


def on():
    if FORCE:
        return True
    try:
        from studio import config
        return config.general().get("new_writer", False) is True
    except Exception:
        return False


def model():
    """The model that writes scripts, or None for this computer's usual one."""
    if not on():
        return None
    try:
        from studio import config
        want = config.general().get("script_model", MODEL)
    except Exception:
        want = MODEL
    return want.strip() if isinstance(want, str) and want.strip() else None


def prompt(topic, name, facts, words, extra="", notes="", fix=""):
    """The whole writing prompt up to the JSON shape ("{shape}" is left for script.write). facts: the numbered list;
    extra: what a newcomer must hear first and the idea's comparison; notes: Connor's own notes and a running test;
    fix: what to repair in the previous draft."""
    values = {"name": name, "title": topic.get("title"), "angle": topic.get("angle"), "hook": topic.get("hook"),
              "facts": facts, "extra": extra, "lo": words[0], "hi": words[1]}
    text = re.sub(r"\{(\w+)\}", lambda m: str(values[m.group(1)] or "") if m.group(1) in values else m.group(0), RULES)
    return text + notes + fix + "\n\n{shape}"


def lands(text):
    """True for a last line that is simply a full spoken statement ("Sunlight makes that trip in about eight
    minutes."). The old check only knew a few statement shapes and swapped any other for "Was that more or less than
    you guessed? Comment which.", which would have replaced 4 of the 5 best endings in the test."""
    t = " ".join(str(text or "").split())
    first = t.split()[0].lower().strip(",.!'\"") if t else ""
    return (len(t.split()) >= 4 and "?" not in t and t[-1:] in ".!" and
            first not in ("comment", "type", "drop", "vote", "like", "subscribe", "follow", "share", "guess", "tell") and
            not _asks(t))


def _asks(t):
    return bool(re.search(r"\b(comments?|subscribe|follow (me|us|for|along)|let me know|part (2|two|3|three)|"
                          r"next (short|time|episode))\b", t, re.I))
