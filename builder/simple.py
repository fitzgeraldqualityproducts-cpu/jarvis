"""Stories the drawing can already do (Connor's pick, 2026-12-30: "yes" to simpler stories for a while).

For twenty cartoons about half the shots showed what the story said, whatever was fixed in between. The stories asked for more than there was: "You Tipped the Pizza Guy $900" had five
people, 42 shots of two seconds each and 27 actions, a good part of them never drawn before. Every person more is one more body to place, to keep out of the others' way and to follow from
shot to shot; an action that lasts two seconds is over before anybody has seen it start; and a movement that reads badly by itself reads no better in a story. So, while this is on:

    people      gus and at most two others in the whole story (a crowd is a thing, not a person)
    shots       about eight words each instead of six: some thirty shots a cartoon, so an action has the time to be seen
    movements   one that the test pictures found weak alone (stock.TRIED) is never what a shot stands on

The lists stay what they are and nothing is forbidden for good: what isn't tested yet is tried in practice (tryout.py, stock.py, the exam), and comes into the stories when it reads.
Option "simple" (on); 0 = stories as before."""
import re

PEOPLE = 3                      # gus and two others
SHOT_WORDS = 8                  # words in a shot, about (write.SHOT_WORDS without this)
CALLED = {"neighbor": r"neighbou?rs?", "cop": r"cops?|police(?:man|woman| officer)?|officers?", "worker": r"workers?|builders?|plumbers?|handym[ae]n|contractors?", "mailman": r"mailm[ae]n|postm[ae]n|mail carrier",
          "wife": r"wife|bride", "boss": r"boss", "brother": r"brother", "astronaut": r"astronauts?"}


def on():
    from builder import options
    return bool(options.all().get("simple", 1))


def shot_words(usual):
    return SHOT_WORDS if on() else usual


def _names():
    """{who: a pattern for the words a story calls them}: the cast, and whoever was learned since."""
    from builder import stage
    out = {k: CALLED.get(k, re.escape(k)) for k in stage.CAST if k != "gus"}
    try:
        out.update({k: re.escape(k) + "s?" for k in stage.learned("person") if k not in out})
    except Exception:                                               # no library yet: the cast is enough
        pass
    return out


def people(text):
    """Who a story names besides gus, in the order they turn up."""
    found = [(m.start(), k) for k, pat in _names().items() if (m := re.search(rf"\b(?:{pat})\b", text or "", re.I))]
    return [k for _, k in sorted(found)]


def story_problems(text):
    """What the story asks for that is too much ([] = nothing, or it's off)."""
    if not on():
        return []
    who = people(text)
    if len(who) + 1 > PEOPLE:
        return [f"it has {len(who)} people besides you ({', '.join(who)}); at most {PEOPLE - 1}. Every person more is one more thing that goes wrong in the pictures: give what the others do "
                f"to the {PEOPLE - 1} who matter most, so that the same two keep making it worse"]
    return []


def crowded(line):
    """True for a storyline that needs more people than a story may have."""
    return on() and len(people(" ".join(str(line.get(k) or "") for k in ("joke", "opening", "ending", "last_line")) + " " + " ".join(line.get("steps") or []))) + 1 > PEOPLE


def _moves(script):
    for n, x in enumerate((x for s in script["scenes"] for x in s["shots"]), 1):
        for c in x.get("cast") or []:
            for does in (c.get("does"), (c.get("next") or c.get("then") or {}).get("does")):
                if does:
                    yield n, x, c, does


def shot_problems(script):
    """What the shot plan asks for that the pictures don't carry ([] = nothing, or it's off)."""
    from builder import stock
    if not on():
        return []
    out, cast = [], []
    for s in script["scenes"]:
        for x in s["shots"]:
            cast += [c["who"] for c in x.get("cast") or [] if c.get("who") and c["who"] not in cast]
    if len(cast) > PEOPLE:
        out.append(f"{len(cast)} different people are in the pictures ({', '.join(cast)}); at most {PEOPLE}. Leave out whoever the words don't name, and never add somebody as decoration")
    weak, told = stock.TRIED["weak"], set()
    for n, x, c, does in _moves(script):
        acted = any(a.get("who") == c["who"] for a in x.get("action") or [] if isinstance(a, dict))      # an action with a thing or a person carries the shot; the gesture is then only how they stand
        if does in weak and not acted and does not in told and (does != "point" or not c.get("looks")):
            told.add(does)
            out.append(f"shot {n}: \"{does}\" doesn't read in the picture ({weak[does]}). Pick a movement that reads alone: {', '.join(stock.TRIED['clear'][:18])}...")
    return out[:4]


PLAN = (f"\nKEEP IT SMALL ENOUGH TO DRAW WELL (the owner's rule for now; it beats a bigger story): gus and at most {PEOPLE - 1} other people in the whole storyline. The same two keep making it worse; "
        "nobody new arrives for one step. A crowd, a queue or \"the whole street\" is scenery and counts as a thing, but nobody in it does anything by name. Every step is ONE plain action that a "
        "viewer sees with the sound off, done with one thing: prefer what the lists say comes out well or reads alone, and never build a step on what they call weak or rarely comes out.\n")
STORY = (f"\nKEEP IT SMALL ENOUGH TO DRAW WELL: you and at most {PEOPLE - 1} other people in the whole story. One action in a sentence, told so that it takes a moment (it will be on screen "
         "for about three seconds): not three things somebody does in one breath.\n")


def plan_note():
    return PLAN if on() else ""


def story_note():
    return STORY if on() else ""
