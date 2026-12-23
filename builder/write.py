"""Ideas and scripts in the channel's format, and the script quality gate.

Before the first draft, plan() is one call that sketches three storylines, each with its ending, and picks the funniest.
A script is one Claude call: words, scenes, what each scene shows, sounds and the TikTok caption.
problems() checks it with code (length, pace, hook, scenes, variety, originality); judge() is one more call that scores
it, by the same rules the writer gets (HOUSE). A script that fails is rewritten with the notes, at most twice. If it is still
stuck, coach() turns the checks' own answers into help for one last try; after that it is dropped."""
import json
import re

from builder import ask, blueprint, concept, db, examples, learn, original, stage
from studio.jobs import Permanent, Transient

IDEAS = 10
REWRITES = 2
COACHED = 1                  # one more try, with coaching, for a script that is still stuck (2 calls: write and check)
NOTE = 500                   # a note is never cut in the middle of a sentence: half a note is no help
SCORES = ("flow", "logic", "progression", "funny", "clarity", "hook", "ending", "format_match", "visuals")
PASS_EACH, PASS_AVERAGE = 6, 7
EXAMPLE_RUN = 9              # this many words in a row from an example story is copying; fewer can be chance ("and that's fine, that's...")

IDEA_PROMPT = """Channel: {channel}

{brief}

Think up {n} story ideas for this channel. Each starts from one small everyday mistake, gets worse with every fix, and has a
funny turn at the end. Anyone gets it in one listen, and each is genuinely different from the others. Spread them over the
categories. The format comes from a video about: {subject}. That story is taken: no idea may use its object, its accident or its
way of fixing things. No real people, brands, tragedies or politics. What can be drawn:
{menu}
{learned}Already used or planned: {used}

JSON: {{"ideas": [{{"title": "under 70 characters", "hook": "opening line, original words", "angle": "the surprising part and
the payoff", "category", "why": "why someone would stay to the end"}}]}}"""

FLOW = """HOW IT MUST SOUND: one person telling a friend a ridiculous story, out loud, without stopping. Read it aloud: if it sounds
like a list of captions, rewrite it.
- THE TELLER IS FREAKING OUT, live, as it happens. They start by insisting it's fine, and lose their grip a little more with every
  step: talking faster, blurting ("oh no", "that's fine, that's totally fine", "the entire goddamn building!"), arguing with
  themselves, repeating a word they can't believe. Three to six blurts in the whole story, more of them near the end, each one
  different. It stays easy to follow: the blurts sit between the storytelling sentences, they never replace them.
  "Okay, that's fine, you can just unplug the internet, except that wasn't the internet, that was the entire goddamn building! And
  now the elevator's stuck, and somebody's in there, and oh no. Oh no, no, no. It's him!"
- Sentences run into each other: because, so, but, which, until, and now. Each one picks up what the last one left behind.
- Mix long rolling sentences with a short one now and then for the punch. Never two very short sentences in a row, unless they're a blurt.
- Present tense, told to "you". Never say the name gus, never "you're drunk", and no repeated catchword ("wait", "so" every time).
- One chain of cause and effect: every step happens BECAUSE of the last fix. At most five steps, so each one lands.
- Swear on the funniest word, in about one shot out of four, and never twice the same way in a row.
- Things happen TO gus, not just around him: he's buried, chased, soaked, knocked over.
- Say the specific funny thing (what it cost, who saw it, what gus tells people), not "it gets worse" or "chaos".
- American English words and spelling (apartment, sweater, buddy), and the last line belongs to the story: no goodbye, no "follow".
- Contractions, plain words, no narrator talk ("little did you know"), no rhetorical questions in the middle.
Clunky: "You grab a slipper. You swing. You miss. You do not miss the lamp."
Flows: "So you grab a slipper, take the biggest swing of your life, and miss the mosquito completely, but you do absolutely
destroy the lamp." """
# The format came from somebody else's video, so parts of it clash with Connor's rules. The first cartoon's checker only saw the
# format: it asked for a "wait" at every fix and six steps, which the writer had been told not to do (2026-12-22).
HOUSE = FLOW + """
THESE RULES WIN. Where the format says something else (a "wait" line at every fix, more or other steps than five, a calm teller, a
pun at any price), do what these rules say. Its list of sizes is a direction, not a checklist. The story decides the last line: it
may be a pun, a twist or a callback, as long as it's funny and clear."""
PLAN_JUDGED = ("funny", "surprise", "logic", "drawable")
PLAN_PROMPT = """Plan one 3D cartoon story for this TikTok channel: {channel}

{brief}
{learned}
IDEA: {idea}
Its angle is only a first thought. Keep the opening mistake and drop the rest if you find something funnier.

Sketch THREE storylines for this idea. Don't write the script yet. For each one, find the ENDING first: one last moment that turns the
story around, that nobody sees coming, and that makes sense because of something planted early on. Then find the steps that lead there,
at most five, each one happening BECAUSE of the last fix, each one bigger or more embarrassing. Nobody turns up out of nowhere. A pun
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

ONLY THIS CAN BE DRAWN, and the big moments have to be on it:
{menu}

TAKEN. Don't use these plots, their main jokes or their kind of ending again:
{taken}

Then score each one 1-10 as a strict comedy editor, with no ties for funny: funny (would someone laugh out loud and send it to a friend?), surprise (the
ending), logic (does each step cause the next?), drawable. Pick the funniest one whose logic holds and that can be drawn.

JSON: {{"storylines": [{{"joke": "the whole joke in one sentence", "rule": "the one silly rule, or empty", "gag": "the thing
that is always there", "opening": "the mistake", "planted": "the early detail the ending
needs", "steps": ["because of that, ..."], "ending": "what happens last and why it's funny", "last_line": "the last words, or close to
them", "scores": {{"funny": 1-10, "surprise": 1-10, "logic": 1-10, "drawable": 1-10}}}}], "pick": 1-3, "why": "why that one is the
funniest, one sentence"}}"""

SCRIPT_PROMPT = """Write one 3D cartoon story for this TikTok channel: {channel}

{brief}
{learned}
IDEA: {idea}
{plan}
{flow}

{liked}

THE STAGE. Use only these; nothing else can be drawn:
{menu}

First write the whole story as one spoken text of about {words} words. Then cut that exact text into shots of about
{shot_words} words each (a few more or less where the thought changes); every word belongs to exactly one shot, in order. Group
shots into scenes by place. Every shot shows what its own words mean at that moment, and never the same picture twice in a row.
If the words name something that isn't on the lists, show gus reacting to it, or change the words.

The story is told to "you", who is gus. Each fix makes it worse and bigger, by its own logic, and the end turns it around. Move
to a new place about every ten seconds: five or more, as far as the story allows. No slurs, nothing sexual, nothing cruel about real
people or groups, no minors, no instructions for anything dangerous.

JSON: {{"title": "under 70 characters", "story": "the whole spoken text", "scenes": [{{"beat": "beat name", "place": "", "night":
true, "panic": 1-5 (1 = "this is fine", 5 = screaming; it climbs through the story, and may drop for the last joke), "sfx": "whoosh|pop|hit|rise|none", "shots": [{{"say": "this shot's words, exactly as in the story", "camera": {{"shot",
"move", "on": "person or spot"}}, "cast": [{{"who", "spot", "does", "mood", "becomes": "a second mood, or empty", "holds",
"facing", "text": "on the sign or paper they hold", "mess": 0-1 (food splashed on them)}}], "things": [{{"kind", "spot", "size", "color", "text", "enters"}}], "gone": [], "lamp_falls": false}}]}}],
"strong": [8-15 single words from the story to colour in the captions], "music": "10-20 words: instrumental, mood", "caption":
"TikTok caption, 1-2 short sentences, no swearing", "hashtags": [3-5 without #]}}{fix}"""

JUDGE_PROMPT = """You are the editor of this channel: strict about what's weak, fair about what was asked for.

{brief}

THE WRITER WAS GIVEN THESE RULES. Judge by them, and never ask for something they rule out:
{flow}

ONLY THIS CAN BE DRAWN, so never ask for a picture of anything else:
{menu}

SCRIPT:
{script}

FOR COMPARISON, so don't ask for their events:
{liked}
"borrowed": when the script takes its plot, its main joke or its ending from one of those stories, say which part and from which story;
empty when it doesn't. One ingredient in common (the police, a neighbor, a town in trouble) or the way of telling isn't borrowing; two or
more of the same gags are.

Long rolling sentences are wanted here; never ask for shorter ones. Judge the idea the script has: don't ask for the plot, accident or
objects of the video the format came from. format_match is about structure and pace only: never ask for that video's catchwords, its
props, a celebration or a closing screen.
{said}
First find what's wrong and what works, then score 1-10 (8 = ready to film): logic, flow (read aloud, is it one person
telling a story, or choppy captions?), progression (does each step top the last, by its own logic?), funny, clarity, hook, ending,
format_match, visuals (does every shot show what its words mean, with variety?). "unsafe": anything hateful, sexual,
cruel about real people, about minors, or that teaches something dangerous; empty when there is nothing.

JSON: {{"fixes": ["what to change and how, one complete note each, under 45 words, the most important first, at most 6"], "keep":
["what already works and must stay, up to 3"], "biggest": "the one thing that holds it back most, and why", "example": "that part
rewritten the way you mean it, in the script's own voice, 1-3 sentences", "unsafe": [], "borrowed": "", "scores": {{...}}}}"""


def _whole(note, most=NOTE):
    """A note as one line, never cut in the middle of a sentence unless its first sentence alone is too long."""
    t = " ".join(str(note or "").split())
    if len(t) <= most:
        return t
    ends = [m.end() for m in re.finditer(r"[.!?][\"')\u201d\u2019]*(?=\s)", t[:most + 1])]
    return t[:ends[-1]] if ends else t[:most].rsplit(" ", 1)[0] + " ..."


def _tried(script, notes, verdict):
    """What a failed draft leaves for the next try: its score, what was weak, how it opened and how it ended."""
    say = spoken(script)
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
    out = [f"- {shape}" for shape, _ in examples.STORIES]
    rows = db.q("SELECT id FROM videos WHERE project_id=? AND id<>? AND script IS NOT NULL AND state NOT IN ('failed','rejected') ORDER BY id DESC LIMIT 12",
                project_id, video_id)
    for n, r in enumerate(rows):
        v = db.video(r["id"])
        text, joke = spoken(v["script"]), learn.joke(v)
        if n >= 4:                                          # the newest ones whole, so their middle steps are known too
            text = " ".join(text.split()[:18]) + " ... " + " ".join(text.split()[-30:])
        out.append(f"- \"{v['title']}\"" + (f" ({joke})" if joke else "") + f": {text}")
    return "\n".join(out + [f"- already tried for this idea, and turned down: {d}" for d in dropped])


def plan(p, idea, video_id, dropped=()):
    """{"lines": storylines, best first, "why"}: three ways to tell the idea, sketched ending first, in one call. {} when nothing
    usable came back: the script is then written straight from the idea."""
    ans = ask.data(PLAN_PROMPT.format(channel=concept.text(p), brief=blueprint.brief(p["blueprint"]), learned=_learned(p) + learn.for_writer(p["id"]),
                                      idea=_idea(idea), menu=stage.menu(), taken=_taken(p["id"], video_id, dropped)), "story plan")
    ans = ans if isinstance(ans, dict) else {}
    try:
        pick = int(ans.get("pick")) - 1
    except (TypeError, ValueError):
        pick = -1
    lines = []
    for i, x in enumerate(ans["storylines"] if isinstance(ans.get("storylines"), list) else []):
        if not isinstance(x, dict) or not isinstance(x.get("steps"), list):
            continue
        line = {k: _whole(x.get(k), 400) for k in ("joke", "rule", "gag", "opening", "planted", "ending", "last_line")}
        line["steps"] = [_whole(t, 300) for t in x["steps"] if str(t or "").strip()][:5]
        if not (line["joke"] and line["ending"] and line["steps"]):
            continue
        raw = x.get("scores") if isinstance(x.get("scores"), dict) else {}
        try:
            line["scores"] = {k: min(10.0, max(0.0, float(raw[k]))) for k in PLAN_JUDGED}
        except (KeyError, TypeError, ValueError):
            line["scores"] = None
        lines.append((i, line))
    if not lines:
        return {}
    holds = lambda x: not x["scores"] or min(x["scores"]["logic"], x["scores"]["drawable"]) >= PASS_EACH      # noqa: E731
    # one that holds together first, then the one Claude picked, then by how funny it is
    lines.sort(key=lambda t: (not holds(t[1]), t[0] != pick, -(t[1]["scores"] or {"funny": 0})["funny"], t[0]))
    return {"lines": [x for _, x in lines[:3]], "why": _whole(ans.get("why"), 300) if lines[0][0] == pick else ""}


def replan(video):
    """What changes in a video's notes when its script starts over: a new plan, that knows which story was turned down."""
    old = learn.joke(video)
    return {"plan": None, "dropped": ((video["meta"].get("dropped") or []) + ([old] if old else []))[-4:]}


def _idea(idea):
    return json.dumps({k: idea[k] for k in ("title", "hook", "angle", "category")})


def _storyline(x):
    more = "".join(f"{label}: {x[k]}\n" for k, label in (("rule", "The one silly rule, true in every scene"), ("gag", "The running gag, seen in nearly every scene")) if x.get(k))
    return (f"The joke: {x['joke']}\n{more}Opening: {x['opening']}\nPlant early: {x['planted']}\n" + "\n".join(f"{i}. {t}" for i, t in enumerate(x["steps"], 1)) +
            f"\nEnding: {x['ending']}\nLast line, or better: {x['last_line']}")


def planned(plot, stuck=False):
    """The chosen storyline as the writer reads it; a stuck script may switch to the next best one."""
    lines = (plot or {}).get("lines") or []
    if not lines:
        return ""
    out = ("\nTHE STORY PLAN, picked as the funniest of three. Tell this story: keep its joke, its cause and effect and its ending. It wins over the "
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


def ideas(project_id):
    """Adds new ideas to the project's list; returns how many."""
    p = db.project(project_id)
    used = [r["title"] for r in db.q("SELECT title FROM ideas WHERE project_id=? ORDER BY id DESC LIMIT 60", project_id)]
    ans = ask.data(IDEA_PROMPT.format(channel=concept.text(p), brief=blueprint.brief(p["blueprint"]), n=IDEAS, subject=p["blueprint"]["subject"] or "unknown", menu=stage.menu(),
                                      learned=_learned(p), used="; ".join(used) or "nothing yet"), "ideas")
    n = 0
    for i in (ans.get("ideas") if isinstance(ans, dict) else None) or []:
        title = str(i.get("title") or "").strip()[:100] if isinstance(i, dict) else ""
        if title and i.get("hook") and original.new_idea(project_id, title, i["hook"]):
            db.insert("ideas", project_id=project_id, title=title, hook=str(i["hook"])[:300],
                      angle=str(i.get("angle") or "")[:500], category=str(i.get("category") or "")[:60],
                      why=str(i.get("why") or "")[:300])
            n += 1
    if not n:
        raise Transient("no new, original ideas came back")
    db.log(f"Added {n} video ideas.", project_id)
    return n


def next_idea(project_id):
    """The next unused idea, from the category used longest ago, so the videos keep varying."""
    rows = db.q("SELECT * FROM ideas WHERE project_id=? AND status='new' ORDER BY id", project_id)
    last = {r["category"]: r["m"] for r in db.q("SELECT category, MAX(video_id) m FROM ideas WHERE project_id=? AND "
                                                "video_id IS NOT NULL GROUP BY category", project_id)}
    return min(rows, key=lambda r: (last.get(r["category"], 0), r["id"])) if rows else None


def spoken(script):
    return " ".join(s["say"] for s in script["scenes"])


def tidy(ans):
    if not isinstance(ans, dict) or not isinstance(ans.get("scenes"), list):
        raise Transient("the script came back without scenes")
    scenes = []
    for s in ans["scenes"]:
        if not isinstance(s, dict):
            continue
        place = s.get("place") if s.get("place") in stage.PLACES else (scenes[-1]["place"] if scenes else next(iter(stage.PLACES)))
        shots = []
        for x in s.get("shots") or []:
            say = " ".join(str(x.get("say") or "").split()) if isinstance(x, dict) else ""
            t = stage.tidy(x, place)
            if t and say:
                shots.append(dict(t, say=say))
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


def problems(project, script, video_id=None):
    """What code can tell is wrong ([] = nothing)."""
    p = blueprint.numbers(project["blueprint"])
    out, text = [], spoken(script)
    n, want = len(text.split()), p["words"]
    if not 0.8 * want <= n <= 1.15 * want:
        out.append(f"it has {n} spoken words; the format needs {int(want * 0.85)}-{int(want * 1.1)}")
    first = re.split(r"(?<=[.!?,;:])\s", script["scenes"][0]["say"])[0]          # the opening thought
    if len(first.split()) > p["hook_words"] + 4:
        out.append(f"the opening thought (up to its first comma or full stop) has {len(first.split())} words; at most {p['hook_words'] + 2}")
    if not script["title"]:
        out.append("it has no title")
    c = choppy(text)
    if c:
        out.append(c)
    last, longest = None, max(2.8 * p["shot_s"], 4.5)
    for i, s in enumerate(script["scenes"], 1):
        for x in s["shots"]:
            secs = len(x["say"].split()) / p["pace"]
            if secs > longest:
                out.append(f"one shot in scene {i} lasts about {secs:.0f} s (\"{x['say'][:50]}...\"); cut it into shots of about {p['shot_s']} s")
            t = stage.text(x)
            if t == last:
                out.append(f"scene {i} shows the same picture twice in a row ({t[:60]})")
            last = t
    sents = [" ".join(original.words(s)) for s in re.split(r"(?<=[.!?])\s+", text)]
    if len(set(sents)) < len(sents):
        out.append("it says the same sentence twice")
    if any(original.shared(text, story) > original.MOST_SHARED or len(original.longest_run(text, story).split()) >= EXAMPLE_RUN for _, story in examples.STORIES):
        out.append("it uses the words of an example story; tell your own")
    return out + original.problems(project["id"], first, text, video_id)


def write(video_id, beat=lambda s: None):
    """The passed script for a video. Resumes: a saved draft isn't written again."""
    v = db.video(video_id)
    p = db.project(v["project_id"])
    idea = db.one("SELECT * FROM ideas WHERE id=?", v["idea_id"])
    bp = p["blueprint"]
    prod = blueprint.numbers(bp)
    meta = v["meta"]
    notes, draft = meta.get("fix") or [], v["script"]
    example, said = learn.examples(p["id"], video_id), learn.said(p["id"])
    plot = meta.get("plan")
    if plot is None and draft is None:
        beat("Planning the story")
        plot = plan(p, idea, video_id, meta.get("dropped") or ())
        db.merge_meta(video_id, plan=plot)                                   # saved: a restart doesn't pay for it again
        if plot:
            db.log(f"Story plan for \"{idea['title']}\", picked from {len(plot['lines'])}: {plot['lines'][0]['joke']}", p["id"])
    tries, verdict = list(meta.get("tries") or []), meta.get("judge")
    for turn in range(int(meta.get("rewrites") or 0), REWRITES + COACHED + 1):
        if draft is None or notes:
            stuck = draft is not None and turn > REWRITES
            beat("Writing the script" if draft is None else "Coaching a stuck script" if stuck else "Rewriting the script")
            fix = ""
            if draft is not None:
                fix = ("\n\nYour last draft:\n" + json.dumps(draft) + "\nRewrite it. Keep what works and fix all of this:\n- "
                       + "\n- ".join(notes) + (coach(tries, verdict) if stuck else ""))
            draft = tidy(ask.data(SCRIPT_PROMPT.format(
                channel=concept.text(p), brief=blueprint.brief(bp), learned=_learned(p) + learn.for_writer(p["id"]),
                idea=_idea(idea), plan=planned(plot, draft is not None and turn > REWRITES),
                menu=stage.menu(), flow=HOUSE, liked=example, words=prod["words"], shot_words=max(3, round(prod["shot_s"] * prod["pace"])),
                fix=fix), "script"))
            db.update("videos", video_id, script=draft, title=draft["title"])
        notes = problems(p, draft, video_id)
        verdict, wrote, why = None, draft, notes
        if not notes:
            beat("Checking the script")
            verdict = judge(bp, draft, example, said)
            notes = why = verdict["fixes"]
            seen = verdict
            best = db.video(video_id)["meta"].get("best")
            if notes and best and best["average"] > verdict["average"]:      # the rewrite made it worse: go on from the better one
                draft, notes, verdict = best["script"], best["fixes"], best["judge"]
                db.update("videos", video_id, script=draft, title=draft["title"])
            elif notes:
                db.merge_meta(video_id, best={"average": verdict["average"], "script": draft, "fixes": notes, "judge": verdict})
        learn.keep(video_id, wrote, why, seen if verdict else None)
        if notes:
            tries = (tries + [_tried(wrote, why, seen if verdict else None)])[-4:]
        db.merge_meta(video_id, rewrites=turn + 1, fix=notes, judge=verdict, tries=tries)
        if not notes:
            learn.passed(video_id, draft)
            return draft
        db.log(f"Script \"{draft['title']}\" needs work: " + "; ".join(notes)[:300], p["id"])
    raise Permanent(f"the script didn't pass its checks after {REWRITES} rewrites and a coached try: " + "; ".join(notes)[:400])


def judge(bp, script, example, said=()):
    """{"scores", "average", "fixes", "keep", "biggest", "example"}: fixes is empty only when it passed."""
    show = {"title": script["title"], "scenes": [{k: s[k] for k in ("beat", "place", "panic", "shots")} for s in script["scenes"]]}
    ans = ask.data(JUDGE_PROMPT.format(brief=blueprint.brief(bp), liked=example, script=json.dumps(show), flow=HOUSE, menu=stage.menu(),
                                       said="The channel's owner said about earlier videos (weigh this most): " + " | ".join(said) + "\n" if said else ""), "script check")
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
    if weak or average < PASS_AVERAGE:
        fixes += [f"weak: {', '.join(weak)}"] if weak else [f"the average score is {average:.1f}, it needs {PASS_AVERAGE}"]
        fixes += [_whole(f) for f in ans.get("fixes") or [] if str(f).strip()][:6]
    keep = ans.get("keep") if isinstance(ans.get("keep"), list) else []
    return {"scores": scores, "average": round(average, 1), "fixes": fixes, "keep": [_whole(k, 200) for k in keep if str(k).strip()][:3],
            "biggest": _whole(ans.get("biggest"), 300), "example": _whole(ans.get("example"), 400)}
