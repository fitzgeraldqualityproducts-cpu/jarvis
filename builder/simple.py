"""Stories the drawing can already do (Connor's pick, 2026-12-30: "yes" to simpler stories for a while).

For twenty cartoons about half the shots showed what the story said, whatever was fixed in between. The stories asked for more than there was: "You Tipped the Pizza Guy $900" had five
people, 42 shots of two seconds each and 27 actions, a good part of them never drawn before. Every person more is one more body to place, to keep out of the others' way and to follow from
shot to shot; an action that lasts two seconds is over before anybody has seen it start; and a movement that reads badly by itself reads no better in a story. So, while this is on:

    people      gus and at most two others in the whole story (a crowd is a thing, not a person)
    shots       about eight words each instead of six: some thirty shots a cartoon, so an action has the time to be seen
    movements   one that the test pictures found weak alone (stock.TRIED) is never what a shot stands on

The lists stay what they are and nothing is forbidden for good: what isn't tested yet is tried in practice (tryout.py, stock.py, the exam), and comes into the stories when it reads.
Option "simple" (on); 0 = stories as before.

MOSTLY GUS ALONE (Connor's pick, 2027-01-01: "1", stories with mostly Gus alone, a second person only when the joke needs one). In the scoreboard run of 2026-12-31 a shot with one
person came out right 21 times in 59, one with two 10 times in 54, and two shots in five asked for two people. So, while option "solo" is on (and "simple" with it): the storyline and the
story are told about gus and the thing that goes wrong; ONE other person is the usual most, there where the joke needs them; a storyline with more ranks behind one that is as good
(SOLO_COST); and a story that is mostly about what others do is sent back once (others(), MOSTLY). Up to two others stay allowed: it is a preference, not a ban."""
import re

PEOPLE = 3                      # gus and two others
SHOT_WORDS = 8                  # words in a shot, about (write.SHOT_WORDS without this)
ASKED = "sentences are about what somebody else does or says"      # the note below: given once for a story (write.story), since a second time it cost cartoon 72 a rewrite and changed nothing
MOSTLY = 0.6                    # a story with more of its sentences about somebody else than this is sent back
STEPS_COST = 8                  # what a storyline loses when somebody else is in every one of its steps (in proportion when in some); cartoon 72: one other person, in all four steps, and in 27 of 41 shots
SOLO_COST = 4                   # what every person past the first other one costs a storyline, in points of its rating (which goes to 50)
THEM = re.compile(r"\b(?:s?he|her|hers|him|his|they|them|their|every(?:one|body)|some(?:one|body))\b", re.I)      # the teller is "you": a third person in a sentence is somebody else
CALLED = {"neighbor": r"neighbou?rs?", "cop": r"cops?|police(?:man|woman| officer)?|officers?", "worker": r"workers?|builders?|plumbers?|handym[ae]n|contractors?", "mailman": r"mailm[ae]n|postm[ae]n|mail carrier",
          "wife": r"wife|bride", "boss": r"boss", "brother": r"brother", "astronaut": r"astronauts?"}


def on():
    from builder import options
    return bool(options.all().get("simple", 1))


def solo():
    from builder import options
    return on() and bool(options.all().get("solo", 1))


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
    theirs, all_ = others(text)
    if solo() and all_ >= 8 and theirs > MOSTLY * all_:
        return [f"{theirs} of its {all_} {ASKED}. Tell it about YOU and the thing that goes wrong: what it does to you, what you try, how that makes it worse. "
                "The other person comes in only for the moments the joke can't do without them, and is gone again; about one sentence in three at most"]
    return []


def others(text):
    """(sentences about somebody else, sentences): how much of a story isn't gus alone."""
    sents = [t for t in re.split(r"(?<=[.!?])\s+", text or "") if t.strip()]
    return sum(1 for t in sents if THEM.search(t) or people(t)), len(sents)


SHAPELESS = re.compile(r"\b(?:water|flood(?:s|ed|ing)?|leak(?:s|ing)?|puddles?|smell(?:s|y)?|stinks?|stench|odou?rs?|farts?|smoke|fire|flames?|steam|fog|fumes?|noises?|sounds?|music|songs?|"
                       r"wind|foam|bubbles|slime|feelings?|rumou?rs?)\b", re.I)      # only words that are nothing else: "light", "cold", "glue" and "paint" are also what somebody does
SHAPELESS_COST = 6              # what a storyline loses when every one of its steps hangs on something without a shape (in proportion when some do); a rating goes to 50
DONE = ("Every turn of the trouble is something his WHOLE BODY DOES with that thing, which somebody without sound would see: he lifts it, drags it, wears it, climbs on it, falls over it, gets stuck in "
        "it, gets hit by it. Not something he says (blaming, promising, lying, arguing), and not a small move of one hand (knocking, tapping, pointing, pressing a button): four of five such ideas "
        "were dropped before drawing because their big moments couldn't be seen (2027-01-02). An animal can be there and be carried or run from; it can't be the one that acts.")
SOLID = ("The ONE thing is SOLID: something he can hold, push, wear, sit on, carry or break. Not water, a flood, a smell, smoke, fire, steam, a sound, light or a feeling: those have no shape, "
         "can't be touched and look different in every shot, so a story that hangs on one is lost however simple it is.")      # cartoon 83 (2027-01-01): gus alone in 15 shots, 3 right; the story hung on a smell and on water


def shapeless(text):
    """The words in a text for things without a shape, in the order they turn up."""
    return list(dict.fromkeys(m.group(0).lower() for m in SHAPELESS.finditer(text or "")))


def shape_cost(line):
    """What a storyline loses for hanging on what has no shape (0 when "simple" is off). Cartoon 82 was gus alone with a lasagna: 13 of his 14 shots right. Cartoon 83 was gus alone with a
    smell and a flood: 3 of 15."""
    if not on():
        return 0
    units = [t for t in [str(t) for t in line.get("steps") or []] + [str(line.get(k) or "") for k in ("joke", "ending")] if t.strip()]
    return round(SHAPELESS_COST * sum(1 for t in units if shapeless(t)) / len(units), 1) if units else 0


def cost(line):
    """What a storyline loses in the ranking: for not being gus alone (_solo_cost) and for hanging on what has no shape (shape_cost)."""
    return _solo_cost(line) + shape_cost(line)


def _solo_cost(line):
    """What a storyline loses in the ranking for not being gus alone (0 when "solo" is off): for the people it needs past the first other one, and for the share of its steps
    that somebody else is in. The first "solo" cartoon (72, 2027-01-01) had one other person and so cost nothing, but he was in every step: 27 of its 41 shots had two people."""
    if not solo():
        return 0
    steps = [str(t) for t in line.get("steps") or [] if str(t).strip()]
    theirs = sum(1 for t in steps if THEM.search(t) or people(t))
    return SOLO_COST * max(0, len(people(" ".join(str(line.get(k) or "") for k in ("joke", "opening", "ending", "last_line")) + " " + " ".join(steps))) - 1) + (round(STEPS_COST * theirs / len(steps), 1) if steps else 0)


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


SOLO_PLAN = ("MOSTLY GUS ALONE (the owner's rule, 2027-01-01; it beats \"more people\" above): the storyline is gus and the thing that goes wrong. Most steps are gus by himself with it: it grows, "
             "sticks, follows him, breaks, buries him, and each fix of his makes it worse. \"Worse every time\" means more damage, a bigger thing, more to lose; not more people. ONE other person "
             "is the usual most, and only in the steps where the joke can't work without them (somebody has to see it, cause it or be hit by it); a second one only when the ending needs them. "
             "A storyline with gus alone is preferred over an equally funny one with somebody else in it, and one where the other person is in one or two steps over one where they are in all of them. "
             "So: in at least half the steps of every storyline nobody but gus is in the picture, and at least ONE of your three storylines has gus alone in every step but one (the trouble then "
             "comes from a thing, a machine, an animal, the house, his own body or his own rule, not from a person who stands next to him).\n")
SOLO_STORY = ("MOSTLY YOU ALONE (the owner's rule; it beats the shape above where they differ): the story is you and the thing that goes wrong. About two sentences in three are you by yourself with "
              "it: what it does to you, what you try, how that makes it worse. Somebody else comes in only where the joke can't do without them, does the one thing it needs, and is out of the "
              "story again until they are needed; they don't stand around, follow you or comment. One other person is the usual most.\n")


FACE = ("A FACE ONLY SHOWS A MOOD (happy, angry, shocked, sad...). It can't raise an eyebrow, smirk, stick out a tongue, whistle, whisper or give \"a look\" (a wink is the one thing it can do), so nothing the "
        "story starts from, turns on or ends on may be one of those: tell it with the whole arm or body (a thumbs up, a poke, a nod, a finger on the lips).\n")      # cartoon 75: the whole plot started from a wink, which couldn't be drawn then


def short():
    """Seconds a short cartoon may last, or 0 while cartoons have their usual length (option "short_seconds")."""
    from builder import options
    return int(options.all().get("short_seconds") or 0)


def seconds(usual):
    """How long a story is written for. SHORT CARTOONS (Connor's pick A, 2027-01-01): the five cartoons before it had 39 to 44 shots in 76 to 90 seconds and 11 to 13 big jokes each,
    15 to 27 of those shots failed, and a cartoon gets 8 repairs: in cartoon 77, 18 broken shots never had a turn. Half the length is half the shots that can go wrong, and every one that
    does can be drawn again. Back to the usual length: "short_seconds" 0 on the page's settings."""
    return min(usual, short()) if short() else usual


def shots():
    """About how many shots a short cartoon has (0 while cartoons have their usual length)."""
    return round(short() * 3.07 / SHOT_WORDS)


def big(usual):
    """How many beats carry the joke. In a short cartoon five, not eight: cartoon 81 (the first short one) had 8 of its 24 beats marked as the most important, a third of the story."""
    return min(usual, max(4, round(short() / 9))) if short() else usual


def _short_note(plan):
    secs = short()
    if not secs:
        return ""
    if plan:
        return (f"A SHORT CARTOON (the owner's pick, 2027-01-01; it beats \"four steps\" wherever that is said): about {secs} seconds, some {shots()} shots. ONE problem, at most THREE steps "
                "and the ending, each step one picture's worth of trouble; five or six moments carry the whole joke. No second problem, no side gag, nobody and nothing that is there for one step only. "
                "When it doesn't fit, cut a step; never squeeze one in. ONE THING: the whole storyline happens with one thing (two at the very most), and each step makes the same thing worse; it "
                "doesn't bring a new one. A step is ONE event with that thing, not a chain (\"lifts it, it falls, he slips, it lands on him\" is four). What comes out best is what a body does "
                "by itself, so of the three steps at most two need hands on the thing at all. " + SOLID + " When the idea is about something solid, the storyline stays with it: it doesn't turn "
                "a candle into a flood.\n")
    return (f"A SHORT CARTOON (the owner's pick; it beats the shape above where they differ): the length given is all there is, about {secs} seconds. The problem is there in the first sentence, three "
            f"steps at most make it worse, then the ending. Every sentence is something a viewer sees happen; nothing is explained, recalled or said twice. One clause, one thing done: never a run of quick acts in one breath (\"your alarm rings, you swap, lie down, it rings again\" is four pictures in three seconds, and none is seen). It will be about {shots()} pictures, each "
            f"on screen for two or three seconds, so the story holds about {shots()} things to see and no more: ONE new thing to see in a sentence, told in about {SHOT_WORDS} words or more. Not a "
            "new action every three or four words (\"you tip it up, the puddle takes your feet, the couch flattens you\" is three pictures in fourteen words; tell one of them, and how it feels). "
            "Shouts and blurts ride on the picture before them; they don't get one of their own.\n")


IDEA_SHAPELESS = 2.0            # and for being about something without a shape (water, a smell, smoke...)
IDEA_COST = 1.0                 # what an idea loses in the order ideas are made in, for every person past the first other one it names (a rating goes to 10)


def idea_note():
    """For whoever thinks up ideas. Until 2027-01-01 only the storyline and the story were told to stay small, so a batch of ten ideas kept one, with five people in it, and the three that waited
    all needed more than three. In the first cartoon written small from the start (82) gus alone came out right in 13 shots of 14, two people in 2 of 7."""
    if not (on() and solo()):
        return ""
    return ("\nWHAT COMES OUT WELL, SO WHAT AN IDEA IS BUILT ON (the owner's rule; it beats \"more people\" anywhere else): gus mostly ALONE with ONE thing that goes wrong: a thing, a machine, an "
            "animal, the house, his own body or his own silly rule. The trouble grows because the same thing gets worse, not because more people or more things arrive. At most ONE other person, "
            "and only where the joke can't work without somebody to see it, cause it or be hit by it. At least eight in ten ideas are like that; none needs more than gus and two others, and none "
            "is about a group (a meeting, a family dinner, a queue, a party, a class). " + SOLID + " " + DONE +
            (f" The cartoons are short, about {short()} seconds: an idea that needs a long set-up, a second place or a chain of different accidents doesn't fit.\n" if short() else "\n"))


def rate_note():
    """The same for whoever rates them: what can't be drawn well enough yet isn't "drawable", however funny."""
    if not (on() and solo()):
        return ""
    return ("\nFor \"drawable\", also count heads and things: a story with gus mostly alone and one thing comes out; two people in a picture come out one time in three. An idea that can't be told "
            "without more than gus and ONE other person, that is about a group, or whose main thing has no shape (water, a flood, a smell, smoke, fire, a sound, a feeling), gets 5 at most for drawable. One other person who only "
            "comes in for the ending costs nothing, and neither do two or three solid things. An idea whose funny moments are SAID (blaming, promising, lying, arguing) or hang on a small move of one hand "
            "is less drawable than one where his whole body does something to the thing each time.\n")


KEEP_SMALL = 3                  # small ideas a rating leaves on the list at least, when there are that many


def idea_text(idea):
    return " ".join(str(idea[k] or "") for k in ("title", "hook", "angle") if k in idea.keys())


def small(idea):
    """An idea of the kind that comes out: gus with at most one other person, and nothing without a shape."""
    return solo() and idea_cost(idea) == 0


def crowd(idea):
    """An idea that names three or more people besides gus: more than a story may have."""
    return solo() and len(people(idea_text(idea))) + 1 > PEOPLE


def idea_cost(idea):
    """What an idea loses in the order ideas are made in (0 when "solo" is off): IDEA_COST for every person it names past the first other one."""
    if not solo():
        return 0
    text = idea_text(idea)
    return IDEA_COST * max(0, len(people(text)) - 1) + (IDEA_SHAPELESS if shapeless(text) else 0)


def plan_note():
    return PLAN + FACE + (SOLO_PLAN if solo() else "") + _short_note(True) if on() else ""


def story_note():
    return STORY + FACE + (SOLO_STORY if solo() else "") + _short_note(False) if on() else ""
