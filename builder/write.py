"""Ideas and scripts in the channel's format, and the script quality gate.

Before the first draft, plan() is one call that sketches three storylines, each with its ending; the best rated one is told.
The story comes first, alone and as plain text: one call writes it, story_problems() checks it with code (length, hook,
originality) and judge() scores it, with the plan and the same rules the writer got (HOUSE). A story that fails is rewritten with
the notes, at most twice. If it is still stuck, coach() turns the checks' own answers into help for one last try; after
that it is dropped. Only a story that passed is cut into shots, in a call of its own, so its pictures can't spoil its words.

Until 2026-12-23 one call did words and pictures together, and the judge read the story as about fifty scraps of four words, without
the plan: it called flowing stories choppy, and a running gag a repetition. No script of Jarvis's own ever passed."""
import difflib
import json
import re

from builder import acting, action, artist, ask, beats, blueprint, carryon, concept, continuity, db, deeds, diagnose, drawable, examples, feel, jokes, learn, listener, noises, options, original, showable, simple, stage
from studio.jobs import Permanent, Transient

IDEAS = 14                   # ideas asked for in one call; 10 until 2027-01-01, when a batch kept one idea three times running
REWRITES = 2
MENDINGS = 2                    # a passed story with a hole a listener falls into gets a few words, at most this often (2 calls each)
COACHED = 1                  # one more try, with coaching, for a script that is still stuck (2 calls: write and check)
GLUE = .5                    # this share of sentences starting with "so" or "and" is polished (four stories that Connor liked had 40 to 60%)
BREATH = 45                  # words in one sentence; more can't be said in a breath, and the voice loses its thread
WORN = 3                     # words in a row that at least this many of the last stories used are worn out
GAPS = 2                     # a passed story with more places than this where a listener gets lost is polished once
LONGEST, POLISHED = 1.15, 1.22      # a story's words, at most this many times the format's; a polished one may run a few words longer
NOTE = 500                   # a note is never cut in the middle of a sentence: half a note is no help
SCORES = ("flow", "natural", "logic", "progression", "funny", "clarity", "hook", "ending")
JOKE_CALLS = 7                 # a rewrite for jokes that can't be seen: write, check, listen, and the new story against the drawings
JOKE_TRIES = 2                 # the first one on a real story came back with four notes, most of them about parts it hadn't touched (2026-12-26)
TOLD = 150                   # this many of the channel's own stories are named when a new one is thought up, the last 12 of them with their plot
LEFT = 2                     # Claude calls kept for the video when it learns to draw something: a second shot plan and the last check. A repair may wait for tomorrow's
MODEL = "claude-opus-5-6"    # plans, writes and judges the stories; an older Claude Code falls back to its usual one
IDEA_JUDGED = ("relatable", "rule", "ending", "drawable")
IDEA_PASS = 6                # an idea rated lower isn't made
SWEARS = 4                   # "fucking" at least this often, or a rewrite is told so (Connor, 2026-12-24: "make the cartoons say 'fucking' more")
OPENINGS = 5                 # other first sentences the writer offers; the checker picks the best one
ROW = 17                     # this many shots in a row in one place look like one picture (cartoons 23 to 25: 20 with the same wall)
SHOT_WORDS = 6               # words in a shot, about: cut any finer and the cuts fall in the middle of a phrase
PASS_EACH, PASS_AVERAGE = 6, 7
EXAMPLE_RUN = 9              # this many words in a row from an example story is copying; fewer can be chance ("and that's fine, that's...")

IDEA_PROMPT = """Channel: {channel}

{brief}

Think up {n} story ideas for this channel. Each starts from one small everyday mistake, gets worse with every fix, and has a
funny turn at the end. Anyone gets it in one listen, and each is genuinely different from the others. Spread them over the
categories. They get rated strictly, and most ideas fail on this: nearly everybody has done or feared the mistake; the trouble runs on ONE silly rule that fits
in a sentence and can grow (a boss who won't let anyone leave while there's still a question); and there is a turn at the end, planted at the start. The format comes from a video about: {subject}. That story is taken: no idea may use its object, its accident or its
way of fixing things. No real people, brands, tragedies or politics. What can be drawn:
{menu}
{learned}Already used or planned: {used}
Stories already told, so not their object, mistake or main joke:
{taken}

"needs": what the story can't be told without, four at most, each in one or two plain words: its main object, and whatever its biggest moment and its ending
stand on. An idea that needs something that can't be drawn is thrown away before anybody writes it, so name them honestly.

JSON: {{"ideas": [{{"title": "under 70 characters", "hook": "opening line, original words", "angle": "the surprising part and
the payoff", "category", "why": "why someone would stay to the end", "needs": [{{"kind": "thing|place|person", "name": ""}}]}}]}}"""

RATE_PROMPT = """Rate story ideas for this 3D cartoon TikTok channel before any work goes into them: {channel}

What can be drawn:
{menu}

ALREADY MADE OR TAKEN:
{taken}

THE IDEAS:
{ideas}

Be strict, and use the whole scale. Score each idea 1-10: relatable (has nearly everybody done this or feared it?), rule (does it run on one silly rule
that a stranger gets in one sentence and that can grow?), ending (is there a turn in it that nobody sees coming, planted at the start?), drawable (are its big
moments on the list above?). "repeats": the title of a story above or of a better idea in the list, when this one has the same object, mistake or
main joke; empty otherwise.

JSON: {{"ideas": [{{"id": 0, "repeats": "", "why": "under 15 words", "scores": {{"relatable": 1-10, "rule": 1-10, "ending": 1-10, "drawable": 1-10}}}}]}}"""

FORMULA = """THE SHAPE OF EVERY STORY, never broken: something goes wrong, every fix makes it worse, the price keeps going up, and only the very last moment
pays it off. Each step leaves "you" in a worse spot than the one before: more people, more damage, more to lose. One false victory is allowed ("you're rich!"),
right before the biggest fall. Nothing is solved before the end, no step repeats the last one at the same size, and nobody stops to explain a topic."""
ONE = """ONE PROBLEM, ONE THING AT A TIME, WORSE EVERY TIME (the channel's owner's own rule, it beats everything below):
- ONE PROBLEM. You can say it in one short sentence, and so can anybody who hears the story: "nobody can leave the meeting while there's still a question". The first two sentences say it. Every step is
  THAT problem, bigger. Never a second one beside it, with a cause or a rule of its own. A dog that howls when you stop petting him is a story; the same dog plus a fake pregnancy, plus a secret due date, plus a
  boss who bans dogs is four stories at once, and nobody can follow it.
- ONE THING AT A TIME. One thing goes wrong, we see what it does to gus, he tries one fix, and that fix is the reason the next thing goes wrong. Never two disasters in one sentence, never one on top of
  another, no pile-up where everything crashes together.
- WORSE EVERY TIME. Each step costs more than the last: it reaches more people, takes something bigger, or gets closer to what gus is most afraid of. The worst one comes right before the ending.
- IT MAKES SENSE. Apart from the one silly rule the world is normal. Everything that happens has a reason the listener has already heard, in plain words, and everybody who does something wants something
  ordinary and understandable. Nothing explodes, breaks or turns up only because it's funnier. If a line only works with "because, you see", the reason belongs earlier, or the line goes.
- WILD comes from how far the ONE problem goes and how wrong gus's fixes are, never from how many things happen. He's completely sure of each fix, and it's far too big for the problem.
- ROOM. Four steps, each with two or three sentences: what goes wrong, what it does to him, what he does about it. No room? Cut a step, never squeeze one.
Confusing: "The smoke alarm screams, the neighbor's in labor, the mailman's stuck in the window and the couch is on fire."
Makes sense: "The smoke wakes the whole building, so you yell that it's a barbecue, which is a mistake, because now the whole building's hungry." """
FLOW = """HOW IT MUST SOUND: one person telling a friend a ridiculous story, out loud, without stopping. Read it aloud: if it sounds
like a list of captions, rewrite it.
- THE TELLER IS A PERSON, and this is happening to them right now. They have opinions: they're proud of a terrible plan, offended by an object, impressed by
  their own bad luck, weirdly polite at the worst moment. They start out sure it's fine, are worried two sentences later, and have lost their grip by the middle: they
  blurt, argue with themselves and can't believe what they're saying. Four to seven blurts in the whole story, more of them near the end, each in words that
  only fit THIS moment ("that is not a door, that's the aquarium!"). It stays easy to follow: the blurts sit between the storytelling
  sentences, they never replace them.
- SAY IT, DON'T WRITE IT. Use what people really say out loud: "which, great", "I mean", "turns out", "the thing is", "so that's happening". A few times in the
  story, never as a habit. If a line would look good in a book or sounds like a trailer, say it plainer.
- Not every sentence is a big one. Build with ordinary ones, so the big ones land; at most four in ten sentences end in "!", nearly all of them in the second half.
- Sentences run into each other: because, but, which, until, except. Each one picks up what the last one left behind.
- Start them in different ways: with a person, a thing, a sound, a time, what somebody says. At most four in ten begin with "so" or "and", and never two in a row.
  "So you ..., so you ..., and your boss ..." is a list with glue.
- Change the length all the time: a long rolling one, a middle one, a short one for the punch. None over 40 words, a voice runs out of breath. Never two very short
  sentences in a row, unless they're a blurt.
- Present tense, told to "you". Never say the name gus, never "you're drunk", and no repeated catchword ("wait", "so" every time).
- One chain of cause and effect: every step happens BECAUSE of the last fix. At most four steps, each with two or three sentences to happen in; a step that needs explaining is the wrong step.
- ONE LISTEN: nobody can rewind. The first two sentences say where you are, what you want, and the one thing that stops you, and that one
  thing stays the only obstacle to the end. No second rule halfway, no new reason why you can't just walk away.
- Every sentence starts from what the last one ended on. If a friend would ask "wait, why?" or "who's that?" between two sentences, the
  answer has to be in the story, before they'd ask. A side joke that nothing later needs comes out, however funny it is.
- At most three people or crowds besides you, and each comes in because of what just happened, doing the thing the next sentence needs. Say who somebody is the first time
  they turn up, and who does what: "he" and "it" only when nobody can mix them up.
- Swear on the funniest word, about ten times in the whole story. "Fucking" is this teller's word: five or six of the ten, spread from the first
  sentences to the end, each on another word ("a thousand fucking pizzas", "it's fucking Tuesday"). The rest is goddamn, shit, hell.
  The channel's owner asked for this, so do it even where the example stories swear less, and never ask for less of it.
- Things happen TO gus, not just around him: he's buried, chased, soaked, knocked over.
- Say the specific funny thing (what it cost, who saw it, what gus tells people), not "it gets worse" or "chaos".
- American English words and spelling (apartment, sweater, buddy), and the last line belongs to the story: no goodbye, no "follow".
- Contractions, plain words, no narrator talk ("little did you know"), no rhetorical questions in the middle.
Same old: "So you run to the store, and it's closed, so you run home. Oh no. Oh no, no, no!"
Alive: "The store's closed, which, of course it is, it's three in the morning, and you're standing there in one shoe."
Clunky: "You grab a slipper. You swing. You miss. You do not miss the lamp."
Flows: "So you grab a slipper, take the biggest swing of your life, and miss the mosquito completely, but you do absolutely
destroy the lamp." """
HOUSE = FORMULA + "\n" + ONE + "\n" + FLOW + """
- The plan's silly rule is the joke, so the same rule coming back in every step is right, not repetition. What has to change is the
  place, the size and who gets caught in it.
- The end turns the story around. It may be a twist or a callback; a pun alone isn't enough."""
PLAN_JUDGED = ("funny", "surprise", "logic", "drawable")
PLAN_PROMPT = """Plan one 3D cartoon story for this TikTok channel: {channel}

{brief}
{learned}
IDEA: {idea}
Its angle is only a first thought. Keep the opening mistake and drop the rest if you find something funnier.

{formula}
{simple}
Sketch THREE storylines for this idea. Don't write the script yet. For each one, find the ENDING first: one last moment that turns the
story around, that nobody sees coming, and that makes sense because of something planted early on. Then find the steps that lead there,
three or four: gus's fix, and how that fix makes the SAME problem bigger. One step is one event, not three. Nobody turns up out of nowhere, and the last step is the worst.
Then tell yourself the story in four plain sentences, as a listener would retell it to a friend. If it needs "oh, and also", it has two problems: throw one out. A pun
can be the last line, but a pun alone isn't an ending: something has to turn around.
At least two of the three run on ONE SILLY RULE: something ridiculous that the first line sets up and that stays true to the end (a
stranger who won't put you down, a hand that shakes every hand it sees). Every step is that same rule somewhere bigger, never a new kind of trouble,
and the ending turns the rule around or makes it pay off. Those two examples are used up; find your own.
Give each storyline a RUNNING GAG: one thing that can be drawn and is still there in nearly every scene, held by gus or stuck in the picture. And let
things happen TO gus: he gets buried, chased, soaked, knocked over. He doesn't just stand there and worry.
The three must be different jokes, not one plot with other props: a different kind of trouble, different people causing it, a
different kind of ending. Not every story needs the police, the whole town or a view from space. A joke is a specific, ridiculous
thing somebody does or says; "it gets out of hand" isn't one.
The teller is "you", who is gus. Nothing hateful, sexual, cruel about real people, about minors, or that teaches something dangerous.

THIS CAN BE DRAWN. The big moments need to be on it, or on what the last lines of it allow:
{menu}
When there is a list PICTURES THAT WORK above, look for the storyline in it: which of those events could one silly rule cause, one after the other, each worse than the last? Write the name of the picture in brackets behind a step or
ending that is one.

TAKEN. Don't use these plots, their main jokes or their kind of ending again:
{taken}

"needs": the 1 to 4 things, places or people a storyline can't do without: the object it's all about, what the biggest step and the ending happen with. Not gus, and nothing that only decorates. Be honest, because the
storyline is dropped when one of them can't be drawn. At least one of the three needs nothing that isn't on the lists already.

Then score each one 1-10 as a strict comedy editor, with different scores for funny: funny (would someone laugh out loud and send it to a friend?), surprise (the
ending), logic (is there ONE problem that a stranger could retell, and does each fix make that same one worse? 5 = a step needs explaining or brings its own trouble), drawable.
The best rated one gets made. Check its logic hardest: is there one obstacle that a listener gets in the first two sentences, does nothing need a second rule, is something really at stake after the first line, or could "you" just wait and be fine?

JSON: {{"storylines": [{{"joke": "the whole joke in one sentence", "problem": "the one thing that goes wrong, in under 12 words", "rule": "the one silly rule, or empty", "gag": "the thing
that is always there", "opening": "the mistake", "planted": "the early detail the ending
needs", "needs": [{{"kind": "thing|place|person", "name": "1-3 plain lowercase words, from the lists when it's there", "look": "what it is and looks like, one sentence"}}], "steps": ["gus does ..., so now the same problem ..."], "ending": "what happens last and why it's funny", "last_line": "the last words, or close to
them", "scores": {{"funny": 1-10, "surprise": 1-10, "logic": 1-10, "drawable": 1-10}}}}]}}"""

STORY_PROMPT = """Write one story for this 3D cartoon TikTok channel, as it will be spoken: {channel}

{brief}
{learned}
IDEA: {idea}
{plan}
{flow}
{worn}
{liked}

Only the words now: one spoken text of about {words} words. The pictures are planned later, but only this can be drawn (with
what the last lines of it allow), so let what happens fit it:
{menu}
{simple}
A name in brackets behind a step is the picture it was planned with: tell exactly that event, in your own words, and never say the name itself.

Told to "you", who is gus. No slurs, nothing sexual, nothing cruel about real people or groups, no minors, no instructions for anything dangerous.

JSON: {{"title": "under 70 characters", "story": "the whole spoken text", "openings": ["{openings} other first sentences for this same story, each a really different
way in (a shock, a confession, the worst moment, a line somebody says), each short enough for the hook, and each one can replace the story's first sentence
with the rest unchanged"]}}{fix}"""

SHOTS_PROMPT = """Plan the pictures for this 3D cartoon story.

THE STORY, finished. Don't change, drop or add a single word:
{story}

THE STAGE. Use only this:
{menu}
{gag}{learned}
Cut the story into shots, in order; every word belongs to exactly one shot. Cut where a storyteller would breathe: at a comma, a full stop,
or before "and", "so", "because", "until", never inside a phrase. About {shot_words} words each; a blurt may be a shot of its own. Group shots into scenes by
place. Go where the story goes, about every ten seconds and five or more places if it moves that often, but never jump away in the middle of something that happens in one place. More than a dozen shots in a row before the same wall look like one picture.
Every shot shows what its own words mean at that moment, and never the same picture twice in a row. If the words name something that
can't be drawn, show gus reacting to it.
ACT IT OUT. For each shot ask: what happens, who does it, with what, and what does it do to their face? Then pick the action that IS that verb ("you kick the
printer" is kick, never swat or point) and the face that goes with it. Standing, hips and hold are for people who really do nothing, about one shot in six.
"then" is a second action in the same shot, for words that hold two moments: he walks in, then gasps; he types, then drops the phone. "word" is the word it starts
on. Use it in about one shot in three. When somebody does something to somebody else, the other one reacts. "looks" = who or what they look at. "talks": true when that
person is saying the words themselves. Whatever somebody picks up, drops, throws, types on, eats or cuts with goes in "holds".
SHOW THE ACTION ITSELF, never only its topic. A viewer without sound must see what happens. When the words say somebody does something to a thing or a person, that shot has an
"action": "he tapes a sign on the bathroom door" is him pressing the sheet on that door until it hangs there, never him standing beside a sign; "you put a hammer through the TV"
is the hammer hitting the screen and the screen breaking. For each shot ask who does it, to exactly which thing, how things were before, what the hands do, and how it ends.
Plan a performance, not a setting: not "Gus stands by the thermostat" but his hand on the dial, the number going up, his smug face; not "the mailman has the box" but both their hands on it and it changing arms. A character standing in the right place has not done anything yet. What the words say is done is never swapped
for something easier, and what they say did NOT happen is never shown happening.
Then follow the things: what was attached, moved, broken or handed over stays so in the next shots, and nothing appears in a hand that nobody picked up or got. What a shot does causes what the next one shows.
Shots with an "action" may be 5 to 12 words long. The person in "action" is in "cast" too, with the mood; leave their "does" at stand.
Things that pile up, burn, flood or break stay in that place until "gone", so they first appear in the shot whose words bring them, never before: nothing is given away early.
A heap of banknotes is "papers" with a green color; a heap of pages is white. Climbing onto furniture can't be drawn: show the next moment.
THE CAMERA tells it too. Never the same shot and person three times in a row, and the whole story uses at least six kinds. close or face when something sinks in; medium
or wide when the body does something; track for running and walking; shoulder, then the other one's face, for an argument; low for whoever has the power, high or top for whoever
lost it; pan to reveal; a reaction shot of somebody else right after something goes wrong; still for a deadpan punchline. The camera only moves for a reason.
"feel" is the feeling of the moment, and the voice, the face and the camera all follow it: {feels}. It changes with the story, never the same for more than four shots.
Think of the teller's own voice: chatty or curious while it's still fine, worried when it dawns on them, then wilder, and a payoff said the way it feels (dry, relieved, crushed). Only
feelings the words really have; two or three quiet shots between the loud ones make the loud ones work. A sentence keeps one feeling unless it really turns.
"pause": short or long, a silence right BEFORE this shot's words: before a reveal or a punchline, or after something unexpected, at most one shot in six, and long at most
four times. While things tumble over each other there are none. "stress": the one word in the shot the teller leans on, or empty. Things happen TO gus where the story says so: show him buried, chased, soaked, knocked over.
"sounds": real noises on the word where they happen, from this list only: {noises}. Use them where one makes the joke land or tells what can't be seen (sirens
getting closer, a door slamming behind him, crickets after a bad idea): in about one shot in three, at most two in a shot, never the same one again and again. Knocks,
kicks, falls and footsteps the picture shows are heard by themselves.
THE FIRST SHOT decides whether anyone keeps watching. It shows trouble that is already happening: gus near the camera (close or medium, on
gus), upset, with the thing that goes wrong in his hands, on him or right behind him. Never people just standing in a tidy room, never far away.

JSON: {{"scenes": [{{"beat": "beat name", "place": "", "night":
true, "panic": 1-5 (1 = "this is fine", 5 = screaming; it climbs through the story, and may drop for the last joke), "sfx": "whoosh|pop|hit|rise|none", "shots": [{{"say": "this shot's words, exactly as in the story", "camera": {{"shot",
"move", "on": "person or spot", "from", "to": "only for pan"}}, "feel", "pause": "short|long, or empty", "stress": "", "cast": [{{"who", "spot", "does", "mood", "then": {{"does", "mood",
"word"}} (or leave it out), "becomes": "a second mood, or empty", "holds", "looks", "talks": false, "facing", "text": "on the sign or paper they hold", "body": ["shiver|sweat|wet|tremble|sob" when their body goes through that], "mess": 0-1 (food splashed on them), "cream": true (only after a cake went in their face)}}], {action}, "things": [{{"kind", "spot", "size", "color", "text", "enters"}}], "gone": [], "lamp_falls": false, "sounds": [{{"noise", "word"}}]}}]}}],
"strong": [8-15 single words from the story to colour in the captions], "music": "10-20 words: instrumental, mood", "caption":
"TikTok caption, 1-2 short sentences, no swearing", "hashtags": [3-5 without #]{new}}}{fix}"""

JUDGE_PROMPT = """You are the editor of this 3D cartoon TikTok channel: strict about what's weak, fair about what was asked for.

{brief}

THE WRITER WAS GIVEN THESE RULES. Judge by them, and never ask for something they rule out:
{flow}
{plan}
THE STORY, spoken by one teller. Read it aloud from start to end first:
{title}
{story}

FOR COMPARISON, so don't ask for their events:
{liked}
{openings}"borrowed": only when the story as a whole is one of those stories again (the same chain of events with other props, or the same ending), say
which; empty otherwise. A gag or two in common, the police, a neighbor or a town in trouble isn't borrowing: put that in "fixes".

Judge the story it is and make that one work: never ask for another plot, for more steps, or for new people or props to make it bigger. When it's
too tame, ask for the one problem to go further, never for a second one. When it rushes from event to event or two things go wrong together, say which one
to cut, so the other gets room. The
pictures are planned later, so say nothing about shots, signs or cameras. Long rolling sentences are wanted here, next to short ones; don't ask for a story in short sentences.
{before}{said}
First find what's wrong and what works, then score 1-10 (8 = ready to film): logic (does each step cause the next?), flow (read aloud, does one sentence lead
into the next, with changing lengths and beginnings?), natural (is this how a real, funny person talks, with opinions and reactions of their own? 5 = written text or a string of
stock lines like "oh no, no, no"), progression (does every step leave "you" worse off than the last, by its own logic, with one and the
same problem getting bigger? 5 = the trouble changes into another one, or several run side by side), funny, clarity (in one listen), hook,
ending. "unsafe": anything hateful, sexual, cruel about real people, about minors, or that teaches something dangerous; empty when there is nothing.

"steps": the story's turns in order, 4 to 9 of them, each with "trouble": how bad things are for "you" at that moment, 1 (a tiny slip) to 10 (couldn't be worse). Judge
them honestly; it's how we see whether the trouble really climbs. The last one is the payoff.
When the scores are done, listen once more like someone scrolling past, who hasn't seen the plan, and list the "gaps": the places where that person would ask
"wait, why?" or "who's that?", where a second rule or obstacle turns up, or where a side joke stops the story. Quote the few words and say what's missing.
Only real ones: exaggeration and silly logic are the genre. The gaps are for polishing and don't lower the scores; without any, the list is empty.

JSON: {{"fixes": ["what to change and how, one complete note each, under 45 words, the most important first, at most 4, none against another"], "keep":
["what already works and must stay, up to 3"], "biggest": "the one thing that holds it back most, and why", "example": "that part
rewritten the way you mean it, in the story's own voice, 1-3 sentences", "unsafe": [], "borrowed": "", "scores": {{...}}, "steps": [{{"what": "under 8 words", "trouble": 1-10}}], "gaps": ["the words where it happens: what the listener misses"], "opening": 0}}"""


def _whole(note, most=NOTE):
    """A note as one line, never cut in the middle of a sentence unless its first sentence alone is too long."""
    t = " ".join(str(note or "").split())
    if len(t) <= most:
        return t
    ends = [m.end() for m in re.finditer(r"[.!?][\"')\u201d\u2019]*(?=\s)", t[:most + 1])]
    return t[:ends[-1]] if ends else t[:most].rsplit(" ", 1)[0] + " ..."


def _tried(script, notes, verdict):
    """What a failed draft leaves for the next try: its score, what was weak, how it opened and how it ended."""
    say = script["story"]
    ends = [x for x in re.split(r"(?<=[.!?])\s+", say) if x.strip()]
    return {"average": verdict["average"] if verdict else None, "why": _whole((verdict or {}).get("biggest") or "; ".join(notes[:2]), 300),
            "opened": " ".join(say.split()[:14]), "ended": " ".join((ends or [""])[-1].split()[-22:])}


def coach(tries, verdict):
    """Help for a script that keeps failing, made from what the checks already said (no call of its own)."""
    out = ["\n\nTHIS SCRIPT IS STUCK: patching it line by line hasn't worked. This is the last try, so change the approach where it's weak."]
    v = verdict or {}
    if v.get("biggest"):
        out.append(f"THE BIGGEST PROBLEM: {v['biggest']} Solve this first, by rebuilding that part from scratch.")
    if v.get("example"):
        out.append(f"What the editor means, as an example (find your own, better version; don't copy it): {v['example']}")
    if v.get("keep"):
        out.append("KEEP, because it works: " + "; ".join(v["keep"]))
    if tries:
        out.append("ALREADY TRIED, and not good enough, so don't open or end the same way again unless it's under KEEP:\n" + "\n".join(
            f"- {'scored ' + format(t['average'], '.1f') if t.get('average') is not None else 'failed a basic check'}: opened \"{t['opened']}...\", "
            f"ended \"...{t['ended']}\". Held back by: {t['why']}" for t in tries[-3:]))
    return "\n".join(out)


def _taken(project_id, video_id, dropped=()):
    """Plots that are used up: the example stories, the channel's own videos and what this idea already tried."""
    # With the shape alone nobody could tell what a story is about: on 2026-12-23 burnt toast was rated the best new idea.
    out = [f"- \"{' '.join(story.split()[:35])} ... {' '.join(story.split()[-20:])}\" ({shape})" for shape, story in examples.STORIES]
    out.append("- one mosquito at night, a slipper and a broken lamp (the channel's first test clip)")
    rows = db.q(f"SELECT id FROM videos WHERE project_id=? AND id<>? AND script IS NOT NULL AND state NOT IN ('failed','rejected') ORDER BY id DESC LIMIT {TOLD}",
                project_id, video_id)
    for n, r in enumerate(rows):
        v = db.video(r["id"])
        text, joke = spoken(v["script"]), learn.joke(v)
        if n >= 12:                                         # the oldest in one line: without them "You Hold the Door..." was started five days after "You Held the Door..." was approved (cartoon 66)
            out.append(f"- \"{v['title']}\": {joke or ' '.join(text.split()[:25])}")
            continue
        if n >= 4:                                          # the newest ones whole, so their middle steps are known too
            text = " ".join(text.split()[:18]) + " ... " + " ".join(text.split()[-30:])
        out.append(f"- \"{v['title']}\"" + (f" ({joke})" if joke else "") + f": {text}")
    return "\n".join(out + [f"- already tried for this idea, and turned down: {d}" for d in dropped])


def plan(p, idea, video_id, dropped=()):
    """{"lines": storylines, best first, "why"}: three ways to tell the idea, sketched ending first, in one call. {} when nothing
    usable came back: the script is then written straight from the idea."""
    ans = ask.data(PLAN_PROMPT.format(channel=concept.text(p), brief=blueprint.story_brief(p["blueprint"]), formula=FORMULA + "\n" + ONE, simple=simple.plan_note(), learned=_learned(p) + learn.for_writer(p["id"]),
                                      idea=_idea(idea), menu=stage.menu(new=True), taken=_taken(p["id"], video_id, dropped)), "story plan", model=MODEL)
    ans = ans if isinstance(ans, dict) else {}
    lines = []
    for x in ans["storylines"] if isinstance(ans.get("storylines"), list) else []:
        if not isinstance(x, dict) or not isinstance(x.get("steps"), list):
            continue
        line = {k: _whole(x.get(k), 400) for k in ("joke", "problem", "rule", "gag", "opening", "planted", "ending", "last_line")}
        line["steps"] = [_whole(t, 300) for t in x["steps"] if str(t or "").strip()][:5]
        line["needs"] = showable.needs(x.get("needs"))
        if not (line["joke"] and line["ending"] and line["steps"]):
            continue
        raw = x.get("scores") if isinstance(x.get("scores"), dict) else {}
        try:
            line["scores"] = {k: min(10.0, max(0.0, float(raw[k]))) for k in PLAN_JUDGED}
        except (KeyError, TypeError, ValueError):
            line["scores"] = None
        lines.append(line)
    if not lines:
        return {}
    holds = lambda x: not x["scores"] or min(x["scores"]["logic"], x["scores"]["drawable"]) >= PASS_EACH      # noqa: E731
    # One that holds together first, then the best rated. Claude's own "pick" number isn't asked for any more: on 2026-12-23 it
    # pointed at the weakest storyline while its reason praised the best one.
    rated = lambda x: 2 * x["scores"]["funny"] + x["scores"]["surprise"] + 2 * x["scores"]["logic"] if x["scores"] else 0      # noqa: E731
    lines = [dict(x, weak=True) if not holds(x) else x for x in lines]
    if not all(simple.crowded(x) for x in lines):                   # too many people to draw well: only when nothing else came back
        lines = [dict(x, weak=True, crowded=True) if simple.crowded(x) else x for x in lines]
    from builder import odds
    lines = [dict(x, risk=c, **({"odds": t} if t else {})) for x, (c, t) in zip(lines, odds.rate(lines))]      # what rarely came out in finished cartoons costs a storyline too (odds.py)
    return {"lines": sorted(lines, key=lambda x: (bool(x.get("weak")), simple.cost(x) + x["risk"] - rated(x)))[:3]}


def replan(video):
    """What changes in a video's notes when its script starts over: a new plan, that knows which story was turned down."""
    old = learn.joke(video)
    return {"plan": None, "story": None, "polished": None, "dropped": ((video["meta"].get("dropped") or []) + ([old] if old else []))[-4:]}


def _idea(idea):
    return json.dumps({k: idea[k] for k in ("title", "hook", "angle", "category")})


def _storyline(x):
    more = "".join(f"{label}: {x[k]}\n" for k, label in (("problem", "The one problem, the only thing that goes wrong"), ("rule", "The one silly rule, true in every scene"), ("gag", "The running gag, seen in nearly every scene")) if x.get(k))
    return (f"The joke: {x['joke']}\n{more}Opening: {x['opening']}\nPlant early: {x['planted']}\n" + "\n".join(f"{i}. {t}" for i, t in enumerate(x["steps"], 1)) +
            f"\nEnding: {x['ending']}\nLast line, or better: {x['last_line']}")


def planned(plot, stuck=False):
    """The chosen storyline as the writer reads it; a stuck script may switch to the next best one."""
    lines = (plot or {}).get("lines") or []
    if not lines:
        return ""
    out = ("\nTHE STORY PLAN, the best rated of three. Tell this story: keep its joke, its cause and effect and its ending. It wins over the "
           "idea's angle. The words are yours, so don't paste the plan's sentences.\n" + _storyline(lines[0]) + "\n")
    if stuck and len(lines) > 1:
        out += "\nIF THAT STORY CAN'T BE SAVED, tell this one instead, from scratch:\n" + _storyline(lines[1]) + "\n"
    return out


def _learned(project):
    """What did well so far, from the views Connor typed in. Silent until there are enough videos to mean anything."""
    rows = db.q("SELECT title, views FROM videos WHERE project_id=? AND state='posted' AND views IS NOT NULL ORDER BY views DESC", project["id"])
    if len(rows) < 6:
        return ""
    show = lambda rs: "; ".join(f"\"{r['title']}\" ({r['views']:,} views)" for r in rs)      # noqa: E731
    return f"WHAT VIEWERS LIKED (a hint, not a rule; keep the variety): most watched: {show(rows[:3])}. Least: {show(rows[-2:])}.\n"


def not_shown(project_id, most=8):
    """Stories that were written and then thrown away because their big moments couldn't be understood from the picture, for whoever thinks up or rates the next ideas.
    Four of these in two days cost up to an hour each (cartoons 31, 34, 35, 36, 2026-12-27)."""
    rows = [db.video(r["id"]) for r in db.q("SELECT id FROM videos WHERE project_id=? AND state='rejected' ORDER BY id DESC LIMIT 40", project_id)]
    out = [f"- \"{v['title']}\": {v['meta']['not_shown']}"[:400] for v in rows if v["meta"].get("not_shown")][:most]
    return ("\nWRITTEN AND THEN THROWN AWAY, because the pictures couldn't show it. No idea may stand on moments like these:\n" + "\n".join(out)) if out else ""


def cannot(needs):
    """The names an idea can't do without that were tried and can't be drawn (showable.can). No Claude call."""
    return [n["name"] for n in needs or [] if showable.on() and showable.can(n["name"]) is False]


def ideas(project_id):
    """Adds new ideas to the project's list; returns how many. One that can't do without something that can't be drawn never gets on the list."""
    p = db.project(project_id)
    used = [r["title"] for r in db.q("SELECT title FROM ideas WHERE project_id=? ORDER BY id DESC LIMIT 200", project_id)]
    ans = ask.data(IDEA_PROMPT.format(channel=concept.text(p), brief=blueprint.brief(p["blueprint"]), n=IDEAS, subject=p["blueprint"]["subject"] or "unknown", menu=stage.menu(new=True) + simple.idea_note(),
                                      learned=_learned(p), used="; ".join(used) or "nothing yet", taken=_taken(project_id, 0) + not_shown(project_id)), "ideas")
    n, out = 0, []
    for i in (ans.get("ideas") if isinstance(ans, dict) else None) or []:
        title = str(i.get("title") or "").strip()[:100] if isinstance(i, dict) else ""
        if title and i.get("hook") and original.new_idea(project_id, title, i["hook"]):
            needs = showable.needs(i.get("needs"))
            bad = cannot(needs)
            if bad:
                out.append(f"\"{title}\" (needs {', '.join(bad)})")
                continue
            db.insert("ideas", project_id=project_id, title=title, hook=str(i["hook"])[:300],
                      angle=str(i.get("angle") or "")[:500], category=str(i.get("category") or "")[:60],
                      why=str(i.get("why") or "")[:300], needs=needs)
            n += 1
    if out:
        db.log(f"{len(out)} idea(s) never got on the list, because I can't draw what they need: " + "; ".join(out)[:400], project_id)
    if not n:
        raise Transient("no new, original ideas came back" + (" that can be drawn" if out else ""))
    db.log(f"Added {n} video ideas.", project_id)
    return n


def weed(project_id):
    """Drops waiting ideas that need something that has turned out not to be drawable since they were thought up (a drawing failed meanwhile). No Claude call. Returns how many."""
    gone = [(r["id"], r["title"], bad) for r in db.q("SELECT id, title, needs FROM ideas WHERE project_id=? AND status='new' AND video_id IS NULL AND needs IS NOT NULL", project_id)
            if (bad := cannot(db.loads(r["needs"], [])))]
    for i, _, _ in gone:
        db.run("UPDATE ideas SET status='dropped' WHERE id=? AND status='new'", i)
    if gone:
        db.log("Dropped: " + "; ".join(f"\"{t}\" (I can't draw {', '.join(bad)})" for _, t, bad in gone)[:400], project_id)
    return len(gone)


def rate(project_id):
    """Rates the ideas that wait, in one call, and drops the weak ones and the repeats. The best one always stays. Returns how many stay."""
    weed(project_id)
    p, rows = db.project(project_id), db.q("SELECT * FROM ideas WHERE project_id=? AND status='new' AND video_id IS NULL ORDER BY id LIMIT 40", project_id)
    if not rows:
        return 0
    used = [r["title"] for r in db.q("SELECT title FROM ideas WHERE project_id=? AND status<>'new' ORDER BY id DESC LIMIT 200", project_id)]
    ans = ask.data(RATE_PROMPT.format(channel=concept.text(p), menu=stage.menu(new=True) + simple.rate_note(), taken=_taken(project_id, 0) + "\n- other used ideas: " + ("; ".join(used) or "none") + not_shown(project_id),
                                      ideas="\n".join(json.dumps({k: r[k] for k in ("id", "title", "hook", "angle", "category")}) for r in rows)), "idea rating", model=MODEL)
    got = {}
    for x in (ans.get("ideas") if isinstance(ans, dict) and isinstance(ans.get("ideas"), list) else []):
        try:
            n = sum(min(10.0, max(0.0, float(x["scores"][k]))) for k in IDEA_JUDGED) / len(IDEA_JUDGED)
            got[int(x["id"])] = (round(n, 1), str(x.get("repeats") or "").strip().lower().strip(".") not in ("", "no", "none", "empty"), _whole(x.get("why"), 120), showable.on() and float(x["scores"]["drawable"]) < IDEA_PASS,
                                 float(x["scores"]["drawable"]))
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
    mine = {r["id"]: r["title"] for r in rows if r["id"] in got}
    if not mine:
        raise Transient("the ideas came back without ratings")
    by_id = {r["id"]: r for r in rows}
    crowd = {i for i in mine if simple.crowd(by_id[i])}             # counted here, not only asked of whoever rates: ideas 227 and 228 had four people each and stayed (2027-01-01)
    best = max(mine, key=lambda i: (not got[i][1], i not in crowd, not got[i][3], got[i][0], -i))
    gone = [i for i in mine if i != best and (got[i][1] or got[i][3] or got[i][0] < IDEA_PASS or i in crowd)]      # a good idea that can't be shown isn't one: the average hid that (cartoon 30, 2026-12-27)
    # ... but a batch never ends without a few of the kind that comes out: gus mostly alone with a solid thing. On 2027-01-01 a batch of 14 kept none, seven of them small ideas at "drawable" 5
    back = sorted((i for i in gone if simple.small(by_id[i]) and not got[i][1] and got[i][4] >= IDEA_PASS - 1 and got[i][0] >= IDEA_PASS - .5), key=lambda i: (-got[i][0], i))
    back = back[:max(0, simple.KEEP_SMALL - sum(1 for i in mine if i not in gone and simple.small(by_id[i])))]
    gone = [i for i in gone if i not in back]
    why = lambda i: "a repeat" if got[i][1] else "too many people" if i in crowd else "can't be shown" if got[i][3] else got[i][0]      # noqa: E731
    kept = dict(db.get("idea_ratings", {}) or {})
    kept.update({str(i): {"title": mine[i], "rating": got[i][0], "drawable": got[i][4], "repeat": got[i][1], "why": got[i][2], "people": simple.people(simple.idea_text(by_id[i])), "dropped": why(i) if i in gone else "",
                          "kept_as_small": i in back} for i in mine})
    db.put("idea_ratings", dict(sorted(kept.items(), key=lambda r: int(r[0]))[-80:]))      # the score and the reason of every idea, to look up afterwards: the log line holds 600 letters
    with db.transaction():
        for i in mine:
            # a video may have taken an idea while Claude was rating; that one stays used
            db.run("UPDATE ideas SET rating=?, status=? WHERE id=? AND status='new'", got[i][0], "dropped" if i in gone else "new", i)
    db.log(f"Rated {len(mine)} ideas, {len(mine) - len(gone)} stay. Best: \"{mine[best]}\" ({got[best][0]})." + (f" Kept though rated hard to show, because they are small: {'; '.join(mine[i] for i in back)}." if back else ""), project_id)
    told = [f"\"{mine[i]}\" ({why(i)})" for i in gone]
    for n in range(0, len(told), 6):                                # in lines that fit: one line of 14 was cut in the middle
        db.log("Dropped: " + "; ".join(told[n:n + 6]), project_id)
    return len(mine) - len(gone)


def waiting(project_id):
    """The unused ideas, the next one to make first: the best rated, but not twice in a row from one category when another is close.
    Ideas without a rating count as just good enough, the category used longest ago first."""
    rows = db.q("SELECT * FROM ideas WHERE project_id=? AND status='new' AND video_id IS NULL ORDER BY id", project_id)
    last = {r["category"]: r["m"] for r in db.q("SELECT category, MAX(video_id) m FROM ideas WHERE project_id=? AND "
                                                "video_id IS NOT NULL GROUP BY category", project_id)}
    newest = max(last, key=last.get) if last else None
    return sorted(rows, key=lambda r: ((r["category"] == newest) - (IDEA_PASS if r["rating"] is None else r["rating"]) + simple.idea_cost(r), last.get(r["category"], 0), r["id"]))      # fewer people first (simple.idea_cost)


class Dropped(Permanent):
    """This story is no good, and nothing else is wrong: the next idea gets its turn (worker._failed)."""


def next_idea(project_id):
    """The idea to make next. One that needs something that can't be drawn (any more) is passed over; weed() drops it at the next rating."""
    return next((r for r in waiting(project_id) if not cannot(db.loads(r.get("needs"), []))), None)


def spoken(script):
    return " ".join(s["say"] for s in script["scenes"])


def tidy(ans):
    if not isinstance(ans, dict) or not isinstance(ans.get("scenes"), list):
        raise Transient("the script came back without scenes")
    scenes, places = [], stage.places()
    for s in ans["scenes"]:
        if not isinstance(s, dict):
            continue
        place = s.get("place") if s.get("place") in places else (scenes[-1]["place"] if scenes else next(iter(stage.PLACES)))
        shots = []
        for x in s.get("shots") or []:
            say = " ".join(str(x.get("say") or "").split()) if isinstance(x, dict) else ""
            t = stage.tidy(x, place)
            if t and say:
                shots.append(dict(t, say=say, sounds=noises.tidy(x.get("sounds"), say)))
            elif say and shots:                              # nothing drawable: its words stay with the shot before
                shots[-1]["say"] += " " + say
            elif say:
                shots.append(dict(stage.tidy({"cast": [{"who": "gus"}]} if place != "town" else {"things": [{"kind": "smoke"}]}, place), say=say))
        if shots:
            scenes.append({"beat": str(s.get("beat") or "")[:40], "say": " ".join(x["say"] for x in shots), "place": place,
                           "night": bool(s.get("night")), "shots": shots,
                           "panic": _panic(s.get("panic"), len(scenes)),
                           "sfx": s.get("sfx") if s.get("sfx") in ("whoosh", "pop", "hit", "rise") else "none"})
    if not scenes:
        raise Transient("the script came back empty")
    last = None
    for s in scenes:
        for x in s["shots"]:
            if stage.text(x) == last:                        # the same picture twice in a row: look at it from somewhere else
                x["camera"]["shot"] = {"close": "medium", "medium": "close", "wide": "medium", "low": "close", "thing": "wide", "high": "medium"}.get(x["camera"]["shot"], "wide")
            last = stage.text(x)
    return {"title": str(ans.get("title") or "").strip()[:95], "scenes": scenes, "music": str(ans.get("music") or "")[:200],
            "strong": [w for x in ans.get("strong") or [] for w in original.words(x)][:20],
            "caption": str(ans.get("caption") or "").strip()[:300],
            "hashtags": [h for h in (re.sub(r"\W", "", str(x)) for x in ans.get("hashtags") or []) if h][:5]}


def _panic(v, i):
    """How much the teller is freaking out in a scene, 1 to 5; climbs by itself when the writer didn't say."""
    try:
        return min(5, max(1, int(v)))
    except (TypeError, ValueError):
        return min(5, i + 1)


BLURT = re.compile(r"!$|^(oh|okay|no|wait|nope|fine|god|jesus|holy|what)\b", re.I)


def choppy(text):
    """Why the text would sound clunky read aloud, or None: too many short sentences, or two very short ones together."""
    n = [len(x.split()) for x in re.split(r"(?<=[.!?])\s+", text) if x.strip() and not (len(x.split()) <= 6 and BLURT.search(x.strip()))]
    if len(n) >= 3 and sum(n) / len(n) < 9:
        return f"it sounds choppy: sentences average {sum(n) / len(n):.0f} words; join them into flowing storytelling (12 or more)"
    if any(a <= 4 and b <= 4 for a, b in zip(n, n[1:])):
        return "it sounds choppy: two very short sentences in a row; join them into one"
    return None


def _sentences(text):
    return [x for x in re.split(r"(?<=[.!?])\s+", text) if x.strip()]


def worn(project_id, video_id=0):
    """Phrases the last stories keep using, the most used first. "Oh no. Oh no, no, no" was in seven of the first eight cartoons, because the rules quoted it."""
    rows = db.q("SELECT script FROM videos WHERE project_id=? AND id<>? AND script IS NOT NULL AND state NOT IN ('failed','rejected') ORDER BY id DESC LIMIT 6", project_id, video_id)
    counts = {}
    for r in rows:
        ws = original.words(spoken(db.loads(r["script"])))
        for g in {" ".join(ws[i:i + 3]) for i in range(len(ws) - 2)}:
            counts[g] = counts.get(g, 0) + 1
    return [g for g, n in sorted(counts.items(), key=lambda x: (-x[1], x[0])) if n >= WORN][:14]


def _joined(phrases):
    """Overlapping pieces put back together: "thats fine thats" and "fine thats totally" are one phrase."""
    out = [g.split() for g in phrases]
    i = 0
    while i < len(out):
        j = next((j for j, g in enumerate(out) if j != i and g[:2] == out[i][-2:] and len(out[i]) < 8), None)
        if j is None:
            i += 1
            continue
        out[i] = out[i] + out[j][2:]
        del out[j]
        i = 0
    return [" ".join(g) for g in out]


def worn_text(phrases):
    return ("WORN OUT, in most of the last stories, so find something fresh: " + "; ".join(f'"{g}"' for g in _joined(phrases)) + "\n\n") if phrases else "\n"


def habits(text, old=()):
    """What makes a story sound like a machine telling it, found by code. Reasons to polish a story that passed, never to drop it."""
    sents, out = _sentences(text), []
    first = [(original.words(x) or [""])[0] for x in sents]
    glued = sum(w in ("so", "and") for w in first)
    if len(sents) >= 8 and glued > GLUE * len(sents):
        out.append(f"{glued} of its {len(sents)} sentences start with \"so\" or \"and\"; begin at least half of those in another way")
    long = [x for x in sents if len(x.split()) > BREATH]
    if long:
        out.append(f"\"{' '.join(long[0].split()[:8])}...\" is one sentence of {len(long[0].split())} words; nobody has that much breath, so cut it in two or three")
    if len(sents) >= 8 and sum(x.rstrip("\"')").endswith("!") for x in sents) > .5 * len(sents):
        out.append("more than half of the sentences end in \"!\"; when everything is shouted, nothing is")
    ws, spots, hit = original.words(text), [], -9
    for i in range(len(ws) - 2):                                 # "oh no, oh no, no, no" is one spot, not five
        if " ".join(ws[i:i + 3]) in old:
            if i > hit + 2:
                spots.append([i, i + 3])
            spots[-1][1], hit = i + 3, i
    if len(spots) > 2:
        out.append("it leans on phrases from the last stories (" + "; ".join(dict.fromkeys('"' + " ".join(ws[a:b]) + '"' for a, b in spots[:6])) + "); say those moments in words that only fit this story")
    return out


def climbs(steps):
    """Why the trouble doesn't keep growing, or None: from the judge's own steps. One false victory on the way is fine; the payoff itself isn't counted."""
    bad = []
    for x in steps if isinstance(steps, list) else []:
        try:
            bad.append((min(10.0, max(1.0, float(x["trouble"]))), str(x.get("what") or "")))
        except (AttributeError, KeyError, TypeError, ValueError):
            return None                                          # not a reason to turn a story down
    if len(bad) < 4:
        return None
    way, top, stuck = bad[:-1], bad[0][0], []
    for n, what in way[1:]:
        if n <= top:
            stuck.append(what)
        top = max(top, n)
    if len(stuck) > max(1, len(way) // 3):
        return ("the trouble has to keep getting worse until the end, and it stands still at: " + "; ".join(w for w in stuck if w)[:200] + ". Make each of these cost more than the step before, or cut it")
    if top - way[0][0] < 3:
        return "the trouble hardly grows from the first step to the last; every fix has to cost more than the one before"
    return None


def story_problems(project, title, text, video_id=None, most=LONGEST):
    """What code can tell is wrong with the story ([] = nothing)."""
    p = blueprint.numbers(project["blueprint"])
    out = []
    n, want = len(text.split()), p["words"]
    if not 0.8 * want <= n <= most * want:
        out.append(f"it has {n} spoken words; the format needs {int(want * 0.85)}-{int(want * 1.1)}")
    first = re.split(r"(?<=[.!?,;:])\s", text)[0]                                # the opening thought
    if len(first.split()) > p["hook_words"] + 4:
        out.append(f"the opening thought (up to its first comma or full stop) has {len(first.split())} words; at most {p['hook_words'] + 2}")
    if not title:
        out.append("it has no title")
    c = choppy(text)
    if c:
        out.append(c)
    sents = [" ".join(original.words(s)) for s in re.split(r"(?<=[.!?])\s+", text)]
    if len(set(sents)) < len(sents):
        out.append("it says the same sentence twice")
    if any(original.shared(text, story) > original.MOST_SHARED or len(original.longest_run(text, story).split()) >= EXAMPLE_RUN for _, story in examples.STORIES):
        out.append("it uses the words of an example story; tell your own")
    return out + simple.story_problems(text) + original.problems(project["id"], first, text, video_id)


def shot_problems(project, script):
    """What code can tell is wrong with the pictures ([] = nothing)."""
    p = blueprint.numbers(project["blueprint"])
    out, last, longest = [], None, max(2.8 * p["shot_s"], 4.5)
    if stage.calm(script["scenes"][0]["shots"][0]):
        out.append("the first shot shows people just being there; open on the trouble itself, near gus, with the thing that goes wrong in the picture")
    run, places = 0, [s["place"] for s in script["scenes"] for _ in s["shots"]]
    for a, b in zip([None, *places], places):
        run = run + 1 if a == b else 1
        if run == ROW:
            out.append(f"{ROW} or more shots in a row in \"{b}\": when the story goes through a door, up, down, outside or to somebody else, go there; a phone call shows the other one at their place, and what people see or remember is shown where it is. Never a place that has nothing to do with the words")
    for i, s in enumerate(script["scenes"], 1):
        for x in s["shots"]:
            secs = len(x["say"].split()) / p["pace"]
            if secs > longest:
                out.append(f"one shot in scene {i} lasts about {secs:.0f} s (\"{x['say'][:50]}...\"); cut it into shots of about {simple.shot_words(SHOT_WORDS)} words")
            t = stage.text(x)
            if t == last:
                out.append(f"scene {i} shows the same picture twice in a row ({t[:60]})")
            last = t
    return out + acting.problems(script) + simple.shot_problems(script)


HANGING = set("a an the your his her their my its and so but because until or if that which who of to in on at for from with into you he she it they "
              "is are was very more he's she's it's you're they're there's that's".split())       # a shot never ends on one of these


def fitted(story, script):
    """The script with the story's exact words back in its shots, and no cut right after a little word like "the" or "because"."""
    words, shots = story.split(), [x for s in script["scenes"] for x in s["shots"]]
    said = [w for x in shots for w in x["say"].split()]
    bare = lambda ws: [re.sub(r"\W", "", w).lower() for w in ws]      # noqa: E731
    ops = difflib.SequenceMatcher(None, bare(said), bare(words), autojunk=False).get_opcodes()

    def place(i):                                           # where a cut after i spoken words falls in the story
        for op, a, b, c, d in ops:
            if a <= i <= b and b > a:
                return min(d, c + i - a)
        return len(words) if i else 0
    at, done, cuts = 0, 0, [0]
    for x in shots[:-1]:
        at += len(x["say"].split())
        c = max(done, place(at))
        while c - 1 > done and c < len(words) and words[c - 1].lower() in HANGING:
            c -= 1
        cuts.append(c)
        done = c
    cuts.append(len(words))
    for x, a, b in zip(shots, cuts, cuts[1:]):
        x["say"] = " ".join(words[a:b])
    for s in script["scenes"]:
        s["shots"] = [x for x in s["shots"] if x["say"]]
        s["say"] = " ".join(x["say"] for x in s["shots"])
    script["scenes"] = [s for s in script["scenes"] if s["shots"]]
    return script


def shots(p, title, story, plot, beat=lambda s: None, video_id=None, moments=(), sheet=None, learn_new=True):
    """The finished script: the passed story cut into shots. One call, and one more when code finds something wrong with it. What the plan asks for and
    nobody drew before is learned first (artist.py). moments = the actions that were checked before (drawable.py): they're in the plan, whatever comes back.
    sheet = the beats (beats.py): what every shot has to show. learn_new False = with the drawings there are (the practice exam, which must not teach itself the answers)."""
    gag = (((plot or {}).get("lines") or [{}])[0]).get("gag")
    fix, best, bad = "", None, None
    for turn in range(2):
        beat("Planning the pictures")
        new = learn_new and not turn and artist.spare(LEFT)    # the second plan makes do with what there is by then
        ans = ask.data(SHOTS_PROMPT.format(story=story, menu=stage.menu(new=new), shot_words=simple.shot_words(SHOT_WORDS), fix=fix, action=action.JSON, noises=noises.menu(), feels="; ".join(f"{k} ({v[0]})" for k, v in feel.FEELS.items()),
                                           gag=f"\nTHE RUNNING GAG, in nearly every scene if the story still has it: {gag}\n" if gag else "", learned=beats.told(sheet) + drawable.told(moments) + learn.for_planner(p["id"]),
                                           new=",\n" + artist.NEW_JSON + " (only what your shots use and the lists lack; empty when nothing is)" if new else ""), "shot plan", model=MODEL)
        cannot = artist.from_script(ans, video_id, beat, LEFT) if new else []
        got, put = drawable.into_shots(fitted(story, dict(tidy(diagnose.renamed(ans, ans["new"]) if isinstance(ans, dict) and isinstance(ans.get("new"), list) else ans), title=title)), moments)
        got, _ = drawable.roomy(acting.mended(got))
        got = continuity.settled(beats.mended(beats.into(beats.fewer(beats.into(got, sheet), sheet), sheet), sheet), sheet)
        notes = [f"\"{n}\" couldn't be drawn; show that moment with what's on the lists" for n in cannot] + beats.problems(got, sheet) + shot_problems(p, got) + carryon.problems(got) + deeds.problems(got)
        if best is None or len(notes) < len(bad):
            best, bad = got, notes
        if not bad:
            break
        fix = "\n\nYour last answer had these problems, so fix them:\n- " + "\n- ".join(notes)
    if bad:
        db.log(f"The pictures for \"{title}\" aren't perfect: " + "; ".join(bad)[:300], p["id"])
    best = again(best, beat)
    best = carryon.one_name(deeds.aimed(best))
    first = best["scenes"][0]["shots"]
    first[0] = stage.opening(first[0])
    return best


RESHOOT_PROMPT = """These shots of a finished 3D cartoon came out wrong. Plan new pictures for them; every word stays exactly as it is.

THE STORY:
{story}

THE STAGE. Use only these; nothing else can be drawn:
{menu}

WHAT IS WRONG (with the pictures as they were planned):
{wrong}
{seen}
For each one, find a simpler and clearer picture that shows what its words say: the right action, the right people, nothing in front of their faces. When the words say somebody
does something to a thing or a person, use "action", so it's really seen from beginning to end; a gesture beside the thing isn't enough. When something
can't be drawn, show the person it happens to, reacting. Keep the place, and what the shots around it show. "stays_for_later" = things that the next shots
still show because this one brought them: keep them, moved or smaller if they are in the way.
"instruction" = what the picture has to show, decided before any camera; "must_be_visible" = who and what has to be in it. Those stay as they are: find a picture that does it. "wrong" says which part failed and why: change that part, the cause, and
keep what was right. The same picture again is no answer. "must_happen" = the deed that has to be performed in it, from its start to its result: when it wasn't seen, the new plan needs an "action" that does exactly that, on the right thing, by the right person. Before you answer, look it up under ACTIONS: is it there, and can it be done to that thing? When it isn't, build the same event from the actions that are.

JSON: {{"shots": [{{"shot": number, "camera": {{"shot", "move", "on"}}, "feel", "cast": [{{"who", "spot", "does", "mood", "then": {{"does", "mood", "word"}}, "holds", "looks", "facing", "text", "body": []}}],
{action}, "things": [{{"kind", "spot", "size", "color", "text", "enters"}}], "gone": []}}]}}"""


def again(script, beat=lambda s: None):
    """The plan with one more try at only the shots that can't show what their beat says is done (deeds.flagged): one call. A new picture is kept only where it now performs the deed."""
    wrong = deeds.flagged(script) if options.all().get("deed_again", 1) else {}
    if not wrong or not ask.room()[0]:
        return script
    beat("Planning again the pictures that lost their action")
    try:
        new = reshoot(script, wrong)
    except Exception as e:                                          # a help: the plan there is stays
        db.log(f"The shots that lost their action couldn't be planned again ({type(e).__name__}: {e})")
        return script
    if not new:
        return script
    old, got, kept = [x for s in script["scenes"] for x in s["shots"]], [x for s in new["scenes"] for x in s["shots"]], 0
    if len(old) != len(got):
        return script
    k = 0
    for s in script["scenes"]:
        for i in range(len(s["shots"])):
            k += 1
            if k in wrong and not deeds.lost(got[k - 1]):
                s["shots"][i] = got[k - 1]
                kept += 1
    db.log(f"{len(wrong)} pictures had lost their action and were planned again; {kept} of them show it now")
    return script


def _later(script, scene, shot):
    """The damage this shot brings that later shots in the same place count on."""
    after, found = False, False
    for s in script["scenes"]:
        for x in s["shots"]:
            found = found or after and s["place"] == scene["place"]
            after = after or x is shot
    kinds = sorted({t["kind"] for t in shot.get("things") or [] if t["kind"] in stage.STAYS}) if found else []
    return {"stays_for_later": kinds} if kinds else {}


def _acted(x, t, old, place):
    """The new picture (t, planned as x) of a shot, with the action its words need when the new plan lost it. In cartoon 26 the puppy that drops out of the hoodie was tried out and clear;
    planned again it was a puppy lying there. Always for the big moments; else when the words name what's done."""
    acts = old.get("action") or []
    turned = any(a.get("who") and a["who"] == b.get("to") and a.get("to") == b.get("who") for a in acts for b in t.get("action") or [])      # now the other one does it: cartoon 27, Gus held on to the man who drags him
    if not acts or t.get("action") and not turned:
        return t
    words = re.findall(r"[a-z]+", old["say"].lower())
    if not turned and not old.get("big") and not any(w.startswith(a["do"].split()[0][:4]) or w == str(a.get("word") or "").lower() for a in acts for w in words):
        return t
    falls = {a["do"] for a in acts} & {"drop", "land on", "hide", "throw"}
    names = {a.get(k) for a in acts for k in ("what", "to", "with")}
    things = [k for k in x.get("things") or [] if isinstance(k, dict) and k.get("kind") not in names and not (falls and k.get("enters") == "drops")]      # not a second one of what the action brings
    got = stage.tidy(dict(x, action=acts, things=things), place)
    return got if got and got.get("action") else t


def reshoot(script, wrong, images=()):
    """The script with new pictures for the shots in `wrong` ({number from 1: what's wrong}), in one call. Words, order and places stay.
    images: sheets of how those shots look now."""
    script, k, rows, at = json.loads(json.dumps(script)), 0, [], {}
    for s in script["scenes"]:
        for i, x in enumerate(s["shots"]):
            k += 1
            if k in wrong:
                at[k] = (s, i)
                rows.append(json.dumps({"shot": k, "place": s["place"], "words": x["say"], "wrong": wrong[k], **beats.asks(x), "was": {a: x.get(a) for a in ("camera", "cast", "action", "things")},
                                        **_later(script, s, x)}))
    ans = ask.data(RESHOOT_PROMPT.format(action=action.JSON, story=spoken(script), menu=stage.menu(), wrong="\n".join(rows), seen="\nThe sheets show them as they look now, with their numbers.\n" if images else ""),
                   "new pictures", images=images, model=MODEL)
    new = 0
    for x in ans.get("shots") or [] if isinstance(ans, dict) else []:
        n = x.get("shot") if isinstance(x, dict) else None
        if n not in at:
            continue
        s, i = at[n]
        t = stage.tidy(x, s["place"])
        if t:
            old = s["shots"][i]
            t = stage.opening(dict(t, big=old.get("big"), must=old.get("must"))) if n == 1 else t
            t = _acted(x, t, old, s["place"])
            s["shots"][i] = dict(beats.kept(t, old, s["place"]), say=old["say"], feel=old.get("feel"), pause=old.get("pause"), stress=old.get("stress"), sounds=old.get("sounds") or [])      # the voice is recorded already
            new += 1
    return acting.mended(script) if new else None


def _draft(title, story, openings=()):
    """A story without pictures, in the shape every script has."""
    return {"title": title, "story": story, "scenes": [{"say": story, "shots": []}], "openings": list(openings)}


def _reopened(story, opening):
    """The story with another first sentence."""
    return " ".join([opening] + re.split(r"(?<=[.!?])\s+", story)[1:])


def _openings(p, title, story, raw, video_id):
    """The other first sentences that fit: one sentence each, and the story still passes the checks code can do."""
    out = []
    for x in raw if isinstance(raw, list) else []:
        x = " ".join(str(x or "").split())
        if x and x[-1] in ".!?" and len(re.split(r"(?<=[.!?])\s+", x)) == 1 and not story_problems(p, title, _reopened(story, x), video_id):
            out.append(x)
    return out[:OPENINGS]


def best_opening(draft, verdict):
    """The passed story, starting with the first sentence the checker liked best."""
    n, others = (verdict or {}).get("opening") or 0, draft.get("openings") or []
    story = _reopened(draft["story"], others[n - 1]) if 0 < n <= len(others) else draft["story"]
    return _draft(draft["title"], story)


def first_listen(draft, verdict, last=False):
    """The editor's verdict on a story that passed, plus what somebody understood who only heard the words. They hear it with the first sentence that would be used."""
    heard = listener.hear(draft["title"], best_opening(draft, verdict)["story"], MODEL)
    if heard and verdict["opening"]:
        first = _sentences(draft["openings"][verdict["opening"] - 1])[0]
        if listener.at(heard, first):                            # the new first sentence is what confuses: keep the story's own
            verdict = dict(verdict, opening=0)
            heard = dict(heard, lost=[x for x in heard["lost"] if not listener.said(first, x["words"])])
    return dict(verdict, heard=heard, fixes=listener.wrong(heard, last), gaps=listener.small(heard) or verdict["gaps"])


def _mended(p, bp, video_id, draft, verdict, last, beat):
    """(draft, verdict) with the few spots closed at which a listener got lost, when a stranger can follow it now; otherwise None. 2 calls, at most MENDINGS times in one story and
    once more on its last try: cartoon 65 had used both up by then, and was thrown away over one sentence."""
    done = int(db.video(video_id)["meta"].get("mended") or 0)
    if not listener.small_enough(verdict.get("heard"), last) or done >= MENDINGS + bool(last) or not ask.room(2)[0]:
        return None
    beat("Closing a gap in the story")
    db.merge_meta(video_id, mended=done + 1)
    old = best_opening(draft, verdict)["story"]                      # as it was heard
    story = listener.mended(draft["title"], old, verdict["heard"], int(POLISHED * blueprint.numbers(bp)["words"]) - len(old.split()), MODEL)
    if not story or story_problems(p, draft["title"], story, video_id, POLISHED):
        return None
    heard = listener.hear(draft["title"], story, MODEL)
    if not heard or listener.wrong(heard, last):
        return None
    db.log(f"Closed a gap in \"{draft['title']}\" with a few words instead of another rewrite.", p["id"])
    return _draft(draft["title"], story), dict(verdict, opening=0, heard=heard, fixes=[], gaps=listener.small(heard))


def write(video_id, beat=lambda s: None):
    """The passed script for a video. Resumes: a plan, a draft or a passed story is never paid for twice."""
    v = db.video(video_id)
    p = db.project(v["project_id"])
    idea = db.one("SELECT * FROM ideas WHERE id=?", v["idea_id"])
    bp = p["blueprint"]
    meta = v["meta"]
    draft = meta.get("story")
    # notes left by the older way of writing belong to a script that isn't used any more
    notes, verdict, tries = (meta.get("fix") or [], meta.get("judge"), list(meta.get("tries") or [])) if draft else ([], None, [])
    if not (draft and verdict and not notes):
        plot = meta.get("plan")
        if plot is None:
            beat("Planning the story")
            plot = plan(p, idea, video_id, meta.get("dropped") or ())
            db.merge_meta(video_id, plan=plot)
            if plot:
                db.log(f"Story plan for \"{idea['title']}\", the best of {len(plot['lines'])}: {plot['lines'][0]['joke']}", p["id"])
        plot = showable.ready(video_id, plot, beat, LEFT)
        draft = _story(video_id, p, idea, plot, draft, notes, verdict, tries, int(meta.get("rewrites") or 0) if draft else 0, beat)
    draft, moments = seen_jokes(video_id, p, draft, beat)
    showable.seen(video_id, draft)
    draft, moments = listener.heard_again(video_id, draft, moments, MODEL)
    script = shots(p, draft["title"], draft["story"], db.video(video_id)["meta"].get("plan"), beat, video_id, moments, beats.plan(video_id, draft["story"], moments, beat, MODEL))
    db.update("videos", video_id, script=script, title=script["title"])
    learn.passed(video_id, script)
    return script


def untouched(note, old, new):
    """True when a check's note on a rewritten story is only about words the story had before, said after the same sentence as before. The story passed its checks with exactly that,
    so the rewrite isn't sent back for it: idea 205 (2027-01-01, rated 8.1) lost its joke rewrite to "can't follow: 'I'll have that too, but I still want it'", a line of the story
    that had passed, and was then dropped. (A note about a line whose lead-up changed still counts: the rewrite may have taken its reason away.)"""
    said = [q.strip(" .,!?;:") for q in re.findall(r"[\"“]([^\"”]{12,})[\"”]", str(note or ""))]
    if not said or not all(q in old and q in new for q in said):
        return False
    sents = lambda text: [t.strip() for t in re.split(r"(?<=[.!?])\s+", text) if t.strip()]      # noqa: E731
    was = sents(old)
    for q in said:
        now = sents(new)
        i = next((k for k, t in enumerate(now) if q in t), None)
        if i is None or now[i] not in was or (i and now[i - 1] not in was):
            return False
    return True


ENDS = 2                       # sentences at the start and at the end of a story that it stands on


def hangs(story, lost=()):
    """[{"name", "words", "why"}] of what a story starts from or ends on and can't be drawn: something that was tried and refused (showable), named in its first or last ENDS sentences
    or again and again, or a moment of those sentences that got no picture. Cartoon 75 (2027-01-01) was "about to destroy your own house over one fucking wink" after "wink" had been
    refused ("poses can't close an eye"), and 73 ended on a battery and torn wires nobody could draw: two of three cartoons in a row. Option "hang_rewrite" (on)."""
    from builder import showable
    if not options.all().get("hang_rewrite", 1):
        return []
    sents = [t for t in re.split(r"(?<=[.!?])\s+", story or "") if t.strip()]
    edge = sents[:ENDS] + sents[-ENDS:] if len(sents) > 2 * ENDS else sents
    out = []
    for name, pat in showable.named(story):
        at = next((t for t in edge if pat.search(t)), None)
        if at or len(pat.findall(story or "")) >= 3:
            out.append({"name": name, "words": at or next(t for t in sents if pat.search(t)),
                        "why": f"\"{name}\" can't be drawn at all. Take every mention of it out, here and wherever else it is named, and let an event that can be drawn do its job"})
    for w in lost or []:
        at = next((t for t in edge if w and w in t), None)
        if at and at not in [h["words"] for h in out]:
            out.append({"name": w, "words": at, "why": "there is no picture for this, and the story starts from it or ends on it: tell it with an event that can be drawn"})
    return out[:3]


def _kind(note):
    """A code check's note without its numbers: the same fault in two versions of a story reads the same."""
    return re.sub(r"\d+", "#", str(note))


def seen_jokes(video_id, p, draft, beat=lambda s: None):
    """(the story checked against the drawings, its moments). When most of its big jokes still can't be seen after every other way to draw or say them, those parts are rewritten, with one more try when the editor sends it back. The new story has to
    pass the same checks as any other and show more of its jokes, or the old one goes on: a video is never lost over this. About 7 calls, 3 more for the second try, only when they're there."""
    from studio.jobs import Interrupted
    problems = lambda story: story_problems(p, draft["title"], story, video_id, POLISHED)      # noqa: E731
    meta = db.video(video_id)["meta"]
    turn = meta.get("joke_rewrite")
    if not turn:
        draft, moments = drawable.check(draft, video_id, problems, beat)
        meta = db.video(video_id)["meta"]
        checked = meta.get("drawable") or {}
        bad = jokes.unclear(checked.get("jokes")) if checked.get("story") == draft["story"] else []
        hang = hangs(draft["story"], checked.get("lost")) if checked.get("story") == draft["story"] else []
        if not (bad or hang) or not ask.room(JOKE_CALLS + drawable.KEEP)[0]:
            return draft, moments
        turn = {"old": {"draft": draft, "moments": moments, "drawable": checked, "judge": meta.get("judge")}, "bad": [n["words"] for n in bad], "hang": hang}
    elif "kept" in turn:                                       # settled before a restart
        return drawable.check(draft, video_id, problems, beat)
    old, new, why = turn["old"], turn.get("new"), ""
    draft, moments = old["draft"], old["moments"]
    try:
        if not new:
            beat("Rewriting the jokes that can't be seen")
            text, wrong = "", []
            for go in range(JOKE_TRIES):
                if go and not ask.room(JOKE_CALLS + drawable.KEEP)[0]:
                    break
                text = jokes.rewritten(draft["title"], draft["story"], (old["drawable"].get("jokes") or []) + [{"words": h["words"], "state": "open", "wrong": h["why"]} for h in turn.get("hang") or []], HOUSE, int(LONGEST * blueprint.numbers(p["blueprint"])["words"]), MODEL, text, wrong)
                wrong = problems(text) if text else ["it came back empty"]
                if wrong and text:                             # what the story it comes from was let through with (two people all the way, idea 211) isn't the rewrite's fault
                    wrong = [t for t in wrong if _kind(t) not in {_kind(o) for o in problems(draft["story"])}]
                if wrong:
                    continue
                new = _draft(draft["title"], text)
                beat("Checking the rewritten story")
                verdict = judge(p["blueprint"], new, learn.examples(p["id"], video_id), learn.said(p["id"]), meta.get("plan"))
                if not verdict["fixes"]:
                    verdict = first_listen(new, verdict)
                wrong = [t for t in verdict["fixes"] if not untouched(t, draft["story"], text)]      # what it says about lines that passed before, with what leads up to them unchanged, isn't the rewrite's fault
                learn.keep(video_id, new, wrong, verdict)
                if not wrong:
                    break
            if wrong:
                new, why = None, "the new one didn't pass its checks: " + "; ".join(wrong)[:200]
            else:
                turn = dict(turn, new=new, judge=verdict)
                db.merge_meta(video_id, joke_rewrite=turn)     # after a restart it's tried out, not paid for again
        if new:
            new, again = drawable.check(new, video_id, problems, beat)
            now = db.video(video_id)["meta"].get("drawable") or {}
            tried = now.get("jokes") or [] if now.get("story") == new["story"] else []
            freed = turn.get("hang") and not hangs(new["story"], now.get("lost")) and jokes.share(tried) >= jokes.share(old["drawable"].get("jokes") or [])      # what it hung on is gone, and no joke was lost for it
            if jokes.share(tried) > jokes.share(old["drawable"].get("jokes") or []) or freed:
                db.merge_meta(video_id, story=new, judge=turn["judge"], joke_rewrite=dict(turn, kept="new"))
                db.log(f"Rewrote \"{new['title']}\", because " + ("it started or ended on what I can't draw (" + ", ".join(h["name"] for h in turn["hang"]) + ")" if turn.get("hang") else "most of its big jokes couldn't be seen")
                       + f". Now {sum(n['state'] != 'open' for n in tried)} of {len(tried)} big jokes can be seen.", p["id"])
                return new, again
            why = "the new one doesn't show more of them"
    except Interrupted:
        raise
    except Exception as e:                                     # the old story passed: it goes on
        why = f"{type(e).__name__}: {e}"
    db.merge_meta(video_id, story=draft, judge=old["judge"], drawable=old["drawable"], joke_rewrite=dict(turn, kept="old", why=why))
    db.log((f"\"{draft['title']}\" starts or ends on what I can't draw (" + ", ".join(h["name"] for h in turn["hang"]) + ")" if turn.get("hang") and not turn.get("bad") else f"Most big jokes of \"{draft['title']}\" can't be seen in the pictures")
           + f", but its story stays as it was: {why}", p["id"])
    return draft, moments


def _story(video_id, p, idea, plot, draft, notes, verdict, tries, turn, beat):
    """The story that passed its checks, as a draft."""
    bp, example, said, old = p["blueprint"], learn.examples(p["id"], video_id), learn.said(p["id"]), worn(p["id"], video_id)
    for turn in range(turn, REWRITES + COACHED + 1):
        asked = notes if draft else []
        stuck = draft is not None and turn > REWRITES
        if draft is None or notes:
            beat("Writing the story" if draft is None else "Coaching a stuck story" if stuck else "Rewriting the story")
            fix = ""
            if draft is not None:
                said_it = len(re.findall(r"\bfuck", draft["story"], re.I))
                if said_it < SWEARS:                          # no reason for a rewrite of its own, but this one can fix it
                    notes = notes + [f"it says \"fucking\" {said_it} times; make it five or six, on the funniest words, instead of milder words"]
                fix = ("\n\nYour last draft:\n" + draft["title"] + "\n" + draft["story"] + "\nRewrite it. Keep what works and fix all of this:\n- "
                       + "\n- ".join(notes) + (coach(tries, verdict) if stuck else ""))
            ans = ask.data(STORY_PROMPT.format(
                channel=concept.text(p), brief=blueprint.story_brief(bp), learned=_learned(p) + learn.for_writer(p["id"]), idea=_idea(idea),
                worn=worn_text(old), plan=planned(plot, stuck), simple=simple.story_note(), menu=stage.menu(new=True), flow=HOUSE, liked=example, openings=OPENINGS, words=blueprint.numbers(bp)["words"], fix=fix), "story", model=MODEL)
            story = " ".join(str((ans if isinstance(ans, dict) else {}).get("story") or "").split())
            if not story:
                raise Transient("the story came back empty")
            title = str(ans.get("title") or "").strip()[:95]
            draft = _draft(title, story, _openings(p, title, story, ans.get("openings"), video_id))
            db.merge_meta(video_id, story=draft, fix=[], judge=None)            # after a restart it's checked, not written again
            db.update("videos", video_id, title=draft["title"] or idea["title"])
        kept = db.video(video_id)["meta"].get("polished")
        notes = story_problems(p, draft["title"], draft["story"], video_id, POLISHED if kept else LONGEST)
        if any(simple.ASKED in str(t.get("why") or "") for t in tries or []):      # asked once: a story that stays with two people is told as it is, not rewritten until it is dropped
            notes = [t for t in notes if simple.ASKED not in t]
        verdict, seen, wrote, why, polishing = None, None, draft, notes, False
        if notes and kept:                                    # the polished one fails a basic check
            draft, notes, verdict = kept["script"], [], kept["judge"]
        if not notes and not verdict:
            beat("Checking the story")
            verdict = seen = judge(bp, draft, example, said, plot, asked, stuck)
            if not verdict["fixes"]:
                beat("Listening to the story like a stranger")
                verdict = seen = first_listen(draft, verdict, last=stuck)
                if verdict["fixes"]:
                    draft, verdict = _mended(p, bp, video_id, draft, verdict, stuck, beat) or (draft, verdict)
                    seen, wrote = verdict, draft
            notes = why = verdict["fixes"]
            kept = db.video(video_id)["meta"].get("polished")
            if kept and (notes or verdict["average"] < kept["judge"]["average"]):      # polishing made it worse: the story that passed stands
                draft, notes, verdict = kept["script"], [], kept["judge"]
            elif not notes and not kept and (len(verdict["gaps"]) > GAPS or habits(draft["story"], old)) and turn < REWRITES:
                # A story can score well and still lose people: the pizza story passed with 7.4, and Connor said it could flow better. It has
                # passed, so this costs one rewrite and never the story. As a pass mark the gaps were too strict: 3 or more in all of the
                # five stories tried, the approved ones too (2026-12-23).
                polishing = True
                db.merge_meta(video_id, polished={"script": draft, "judge": verdict})
                notes = why = (["it's good and has passed; only polish it, and keep its events, their order and its ending"] +
                               (["a listener gets lost here, so close these by cutting or by setting up earlier: " + "; ".join(verdict["gaps"][:5])] if len(verdict["gaps"]) > GAPS else []) +
                               habits(draft["story"], old) + [
                               f"it has {len(draft['story'].split())} words and may not get longer than {int(LONGEST * blueprint.numbers(bp)['words'])}, so for every "
                               "word you add, cut one somewhere else"])
            best = db.video(video_id)["meta"].get("best")
            if best and "story" not in best["script"]:                            # kept by the older way of writing
                best = None
            if polishing:                                          # it passed: an earlier draft that failed with a higher average doesn't come back
                pass
            elif notes and best and best["average"] > verdict["average"]:      # the rewrite made it worse: go on from the better one
                draft, notes, verdict = best["script"], best["fixes"], best["judge"]
            elif notes:
                db.merge_meta(video_id, best={"average": verdict["average"], "script": draft, "fixes": notes, "judge": verdict})
        learn.keep(video_id, wrote, why, seen)
        if notes:
            tries = (tries + [_tried(wrote, why, seen)])[-4:]
        if not notes:
            draft = best_opening(draft, verdict)
        db.merge_meta(video_id, rewrites=turn + 1, fix=notes, judge=verdict, tries=tries, story=draft)
        if not notes:
            return draft
        db.log(f"Story \"{draft['title']}\" needs work: " + "; ".join(notes)[:300], p["id"])
    raise Dropped(f"the story didn't pass its checks after {REWRITES} rewrites and a coached try: " + "; ".join(notes)[:400])


def judge(bp, draft, example, said=(), plot=None, asked=(), stuck=False):
    """{"scores", "average", "fixes", "keep", "biggest", "example"}: fixes is empty only when it passed."""
    before = ("LAST TIME YOU ASKED FOR THIS:\n- " + "\n- ".join(asked) + "\nSay what's still open. Never ask for the opposite of one of these notes, and "
              "don't hold against the story what it did because you asked.\n") if asked else ""
    others = draft.get("openings") or []
    offered = ("OTHER FIRST SENTENCES the writer offers for this story:\n" + "\n".join(f"{i}. {x}" for i, x in enumerate(others, 1)) + "\n\"opening\": the number of the "
               "one that would stop a stranger's thumb best, or 0 when the story's own first sentence does. The rest of the story stays word for word, so pick only one "
               "after which it still makes sense in one listen. Score the hook as the story stands.\n\n") if others else ""
    ans = ask.data(JUDGE_PROMPT.format(brief=blueprint.story_brief(bp), liked=example, title=draft["title"], story=draft["story"], flow=HOUSE,
                                       plan=planned(plot, stuck), before=before, openings=offered,
                                       said="The channel's owner said about earlier videos (weigh this most): " + " | ".join(said) + "\n" if said else ""),
                   "story check", model=MODEL)
    raw = ans.get("scores") if isinstance(ans, dict) and isinstance(ans.get("scores"), dict) else {}
    try:
        scores = {k: min(10.0, max(0.0, float(raw[k]))) for k in SCORES}
    except (KeyError, TypeError, ValueError):
        raise Transient("the script check came back without all its scores")
    fixes = ["take this out: " + _whole(x) for x in ans.get("unsafe") or [] if str(x).strip()]
    taken = str(ans.get("borrowed") or "").strip()
    if taken and taken.lower().strip(".") not in ("no", "none", "nothing", "n/a", "empty"):
        fixes.append("this is borrowed from an example story, find your own: " + _whole(taken))
    average = sum(scores.values()) / len(scores)
    weak = [k.replace("_", " ") for k, x in scores.items() if x < PASS_EACH]
    gaps = [_whole(g, 250) for g in ans.get("gaps") or [] if str(g).strip()] if isinstance(ans.get("gaps"), list) else []
    flat = climbs(ans.get("steps"))
    if flat:                                                     # Connor's one rule that never bends (2026-12-24)
        fixes.append(_whole(flat))
    if weak or average < PASS_AVERAGE:
        fixes += [f"weak: {', '.join(weak)}"] if weak else [f"the average score is {average:.1f}, it needs {PASS_AVERAGE}"]
        fixes += [_whole(f) for f in ans.get("fixes") or [] if str(f).strip()][:4]
    keep = ans.get("keep") if isinstance(ans.get("keep"), list) else []
    try:
        opening = int(ans.get("opening") or 0)
    except (TypeError, ValueError):
        opening = 0
    return {"scores": scores, "average": round(average, 1), "fixes": fixes, "keep": [_whole(k, 200) for k in keep if str(k).strip()][:3], "gaps": gaps, "steps": ans.get("steps") if isinstance(ans.get("steps"), list) else [], "opening": opening if 0 < opening <= len(others) else 0,
            "biggest": _whole(ans.get("biggest"), 300), "example": _whole(ans.get("example"), 400)}
