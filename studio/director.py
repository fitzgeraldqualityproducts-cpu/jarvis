"""The visual director: a short rulebook and its own Claude model for planning and checking a Short's pictures
(Connor, 2026-12-22).

The scene planner's prompt had grown to about 23,500 characters over a dozen audits. A replay of five finished scripts
(Shorts 117-121, plans only, nothing rendered) compared it on the studio's usual model with this short rulebook on Opus
5.6: the short one's plan was the better of the two every time, and it reads about 43% less and writes about 33% less.
The same model with the check below also saw faults the old picture check had passed or called small (a blue Sun, a dog
with melted eyes, a cloud shaped like an explosion), and it says what to paint INSTEAD. That matters most: a rejected
picture used to be repainted as "a distant view of one small <same thing>", which mostly failed again and ended as a
copy of a nearby scene's picture.

OFF until Connor approves a held test Short: config "new_planner": true, or `studio test --new-planner` for one run.
The model is config "picture_model" (default MODEL); if this computer's Claude Code can't use it, the call falls back to
the usual one (claude._claude). No extra Claude calls: the same plan call and the same picture check.

The answer's JSON shape and every guard after the plan stay the same, except the stand-in limit (video.standin_limit): it
swaps a planned comparison for a plain view of the subject, which is what this rulebook plans on purpose. Connor's own
notes still reach the planner; the automatic lessons don't."""
import re

FORCE = False                     # --new-planner: on for this run only
MODEL = "claude-opus-5-6"

RULES = """You are the visual director of a YouTube Shorts science channel. Below is a finished script. Decide what the viewer SEES during each line.

THE GOAL: with the sound off, someone should be able to follow the story and feel the surprise. Each picture does one job: it shows the exact thing its line says, happening.

WHO MAKES THE PICTURES
- A photo-real picture model paints them. It is good at landscapes, skies, oceans, streets, rooms, animals, everyday objects, and one clear subject in good light. It is bad at anything with writing on it, hands, small faces, exact counts, named machines, see-through or invisible things, two scales in one frame, and ideas (it can't paint "sound", "gravity" or "173 times").
- Real photos exist for named things: planets, the Moon, spacecraft, telescopes, aircraft, landmarks. Put the exact name in "real" and that photo is used: the one the script means ("Great Pyramid of Giza", not "pyramid"). Always do this for planets seen whole and for any named machine, and give "setting" (the place without the thing) as the fallback for machines. A line about a spacecraft shows the spacecraft itself, never its launch rocket, unless the line is about the launch.
- Diagrams are drawn exactly, with correct labels, as a card in the middle of the picture. Anything about a number, a size, a distance, a comparison or an invisible process belongs in a diagram, not in paint. When a card is up, the picture behind it is calm, with its subject in the top third.

HOW TO PLAN
1. Find the ONE picture this Short will be remembered for. It goes on the payoff line, gets the boldest idea, and appears nowhere earlier.
2. Open on the subject itself, big, bright and doing something. The thing the hook names must be seen in the first scene.
3. Build a chain from one to the other: each picture answers "and then what?" from the one before. If two scenes could swap places, or share a picture, change one.
4. Turn each comparison into something you can see: the same thing beside something of known size, before and after, near and far. The Short's real subject still fills at least half the scenes.
5. For every picture ask: could a photographer take this photo, and would a stranger say what it is in one second? If not, use a real photo or a diagram.
6. On the payoff line, what the line lands on is the biggest thing on screen, in its own words. If the answer is a thing ("one pyramid"), the picture is that thing and "headline" gets just those words, which are drawn big; a bare number that needs explaining is wrong there. If the answer is a wait or a span of days or hours, it is "steps" with each moment and what happens then ("Monday: text sent", "Tuesday: reaches Voyager 1", "Wednesday: reply lands"), never a person waiting.
7. The last scene returns to the subject and shows how it looks now that we know the answer.

DIAGRAMS YOU CAN USE ("type" and its fields)
{templates}
Pick "headline" only when nothing fits: its words are not drawn, except a thing as the payoff ("one pyramid"), so the picture has to say it alone. The first scene shows the hook's words by itself, so give it "headline".

HONESTY AND SCREEN TEXT
- Show only numbers the voice has said by then, with the same number and unit, commas in big ones. Labels under 6 words, and they never add a fact the voice doesn't say.
- Never a painted chart, gauge, experiment or measurement. Those are diagrams.
- People wear ordinary outdoor or work clothes. Never swimwear or bare skin, so no sunbathers or swimmers. A person shown whole is seen from behind or turned away, because small painted faces come out bent; show a face only in a close shot.
- If a line imagines something, show the imagined thing in one believable scene.

THREE SCENES THAT WORK (learn the thinking, don't copy)
- "The Eiffel Tower grows about six inches every summer." The tower in hard August sun with heat shimmering off the iron and people in shorts below; "measure" diagram, 6 inches. Not a thermometer: the line is about the tower growing.
- "Your heart beats about a hundred thousand times a day." A runner stopped on a city bridge at dawn, one hand pressed to the chest; "number" diagram, 100,000 "beats a day". Not a painted heart: the picture model makes that gory.
- "Stretch out your DNA and it would reach Pluto." The real photo of Pluto filling the frame, "real": "Pluto". Not a painted glowing strand crossing space: nobody would know what it is.

HOW TO FILL IN EACH SCENE
"picture": "thing" (the one main thing and what makes it recognisable, 4-12 words), "doing" (what is happening, 2-8 words), "where" (3-10 words), "framing" (wide, medium or close, never macro), "light" (2-6 words, never dark or empty), "scale" (one everyday thing of known size when the line is about size, else ""). Concrete, visible words only.
"art": the same picture in 5-12 words. "shots": one per sentence, 1-3, each a real change of view of the same moment, with "camera" (push-in, pull-out, pan-left, pan-right, close-up, tilt-up). "footage": a 1-3 word stock-video search only when a camera could film the line's own subject, else "". "teaches": what the viewer learns from this picture that the last one didn't show, under 10 words. "idea": 1-3 words. "transition": cut, fade or zoom. "sfx": whoosh, pop, tick, rise or none.

Checked sums, for reference only (don't put unsaid numbers on screen):
{calcs}

THE SCRIPT (the notes are the writer's hints, use them only if they help)
{lines}"""

# One short line per diagram; video.TEMPLATES has the long form. Only those switched on for this run are offered.
DIAGRAMS = {
    "number": '{value, unit, label}: one huge number',
    "equation": '{left, right, label}: only when the voice says the sum',
    "compare": '{items: [{label, value}], unit}: 2-4 bars in the same unit',
    "scale": '{items: [{label, value}], unit}: 2-3 circles sized against each other',
    "measure": '{from, to, value, unit, label}: a ruler between two things ("from" is on the left)',
    "level": '{from, to, unit, label, marks}: a height or depth gauge that climbs or drops',
    "temperature": '{value, unit, label, low, high, from, marks}: a thermometer that moves',
    "count": '{value, label, icon}: a repeat counted out, 2-24 (icon sun, lap, beat, day, drop or star)',
    "crowd": '{value, label, icon}: that many things filling the card, any number, only when the line counts these very things (icon elephant, person, car, bus, house, whale, plane, ball or cup), never trips, times or hours',
    "shape": '{shape, side, label, value}: a cube or sphere of a stated size',
    "inside": '{side, label, value}: what fills one small unit of something',
    "forces": '{pull, push, label, value, held, fall}: a push against a pull (held true when many small things are kept up)',
    "journey": '{items: [{label, value}]}: a signal leaving Earth for 1-3 places at true scale, filling the screen, for how far or how long to a place in space, never on the first or last line (label Moon, Sun, Mars, Jupiter, Saturn, Uranus, Neptune, Pluto, Voyager 1, Voyager 2 or nearest star; value in the voice\'s own words, e.g. "4 hours"; for "173 times as far as the Sun" one item, the far place, value "173 times", never bars)',
    "wave": '{label, spot, span, value}: a standing wave with its peaks marked (span "gap" or "wavelength")',
    "steps": '{items, current}: 2-4 short stages of a real process, or moments in time order',
    "orbit": '{from, to, marker, split, labels, label}: a lamp, you, and a ball circling you, seen from above',
    "headline": '{text, label}: a big statement, under 9 words',
}

CHECK = """You are the last pair of eyes on a science YouTube Short. The picture is a sheet of {n} {what}, numbered in order.

{said}

{judge}

Look at each scene as a viewer would, for one second on a phone, then look again closely. Ask in this order:
1. What is it? Name what you actually see before reading the line again. If a stranger couldn't name it, that is a problem.
2. Is it the right thing? It must show what its line says, or at least the line's own subject. The Short's subject has to appear somewhere: if no scene shows it, say so.
3. Is it real? Count the parts: legs, fingers, wings, lamps, Moons. Look for melted, fused, doubled, floating or cut-out objects, invented machines, wrong shadows, and damaged photos.
4. Is it true? Wrong place, wrong planet, colours nobody would recognise, a label on the wrong thing, a wrong count or number.
5. Is anything written in it that we didn't put there, or anything cut off, tiny, jumbled or said twice?
6. Does it repeat an earlier scene?

"major" means a viewer would notice and it hurts trust or understanding. "minor" is a matter of taste. Don't invent faults: a scene that does its job has none, and saying so is part of the job.

For every major problem also give "instead", the one replacement most likely to work. A photo-real picture model will paint it: it does landscapes, animals, rooms, streets and one clear subject well, and does writing, hands up close, named machines and invisible things badly. Use one of: {"real": "exact name of a planet, spacecraft or landmark"} for a real photo, or {"paint": "10-20 words, one clear believable photo that shows the line"}. When no photo could show it, paint the line's own subject simply: a diagram drawn on top does the explaining.

JSON only: {"seen": ["what scene 1 shows, under 8 words", "..."], "subject_missing": false, "problems": [{"scene": 2, "issue": "what is wrong, briefly", "severity": "minor|major", "instead": {"paint": "..."}}]}"""


def on():
    if FORCE:
        return True
    try:
        from studio import config
        return config.general().get("new_planner", False) is True
    except Exception:
        return False


def model():
    """The model that plans and checks pictures, or None for this computer's usual one."""
    if not on():
        return None
    try:
        from studio import config
        want = config.general().get("picture_model", MODEL)
    except Exception:
        want = MODEL
    return want.strip() if isinstance(want, str) and want.strip() else None


def using():
    """The keyword arguments for claude.ask_json."""
    m = model()
    return {"model": m} if m else {}


def _fill(text, **values):
    return re.sub(r"\{(\w+)\}", lambda m: str(values[m.group(1)] or "") if m.group(1) in values else m.group(0), text)


def plan_prompt(lines, notes, calcs, offered, shape, peak=None, extra=""):
    """The whole planning prompt. offered: the diagrams switched on for this run; shape: the JSON the studio reads;
    peak: the payoff line's index; extra: a demonstration to draw and Connor's own notes on these subjects."""
    told = "\n".join(f"{i + 1}. {t}" + (f"  (note: {notes[i]})" if i < len(notes) and notes[i] else "")
                     + ("  <- THE PAYOFF" if i == peak else "") for i, t in enumerate(lines))
    shape = shape.replace('"away": false, ', "").replace('"purpose": "..."', '"idea": "...", "teaches": "..."')
    return _fill(RULES, templates="\n".join(f"- {k} {v}" for k, v in DIAGRAMS.items() if k in offered),
                 calcs=calcs or "- (none)", lines=told) + (("\n" + extra.strip()) if extra.strip() else "") + shape


def check_prompt(lines, photos=(), peak=None):
    """The picture check's prompt. lines: what is said over each picture on the sheet, in order; photos and peak:
    places on the sheet (0 = the first)."""
    said = "\n".join(f"Scene {n + 1} ({'a real photo' if n in photos else 'painted'}"
                     f"{', THE PAYOFF: the big reveal' if n == peak else ''}): the narrator says \"{t}\""
                     for n, t in enumerate(lines))
    return _fill(CHECK, n=len(lines), what="background pictures, before the Short is put together", said=said,
                 judge="Captions, numbers and diagrams are drawn on top later, so judge only the pictures. The payoff "
                       "picture must fit what is being revealed.")


def instead(problem):
    """The replacement a check's problem asks for: {"real": name} or {"paint": words}, or None."""
    want = problem.get("instead") if isinstance(problem, dict) else None
    if not isinstance(want, dict):
        return None
    for k, most in (("real", 80), ("paint", 240)):
        v = want.get(k)
        v = " ".join(v.split())[:most].strip(" ,.") if isinstance(v, str) else ""
        if v:
            return {k: v}
    return None
