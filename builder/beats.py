"""The story as a row of things to SEE, before anybody thinks about cameras (Connor, 2026-12-27: narration is "a sequence of events to demonstrate, not topics to illustrate").

Cartoons 27 and 28 had good drawings that missed the words, because nobody ever wrote down what a viewer has to see: the planner went straight from the story to shots, and the checks only
had the planner's own shots to compare the pictures with. Now one Claude call cuts the story into beats and says for each what happens, who and what has to be visible, how it starts, changes and
ends, and which beats carry the joke. That instruction goes to the shot planner, stays on every shot ("shows", "must", "beat") and is what the test pictures and the finished video are held against.

plan()      the beats of a story, one call, paid for once per video
told()      the beats for the shot planner
into()      which beat each shot belongs to, and what it therefore has to show
mended()    what code can put right alone: a forgotten person, a thing that is there too early, a lone close-up of a joke between two people
problems()  what the plan still misses, as notes for the planner
A bonus like the other checks: without calls left, or when it goes wrong, the video is planned as before."""
import difflib
import json
import re

from builder import action, ask, db, options, relations, stage

KINDS = ("action", "reaction", "consequence", "problem", "transition", "talk")
WHEN = ("now", "earlier", "imagined")
KEEP = 4                        # calls the video still needs afterwards: shot plan, picture check, new pictures, last check
MOST = 60                       # beats in one story
BIG = 8                         # beats that get the most care
KEYS = ("beat", "kind", "shows", "must", "wears", "on_phone", "when", "big", "joke", "proof", "deed", "full", "touch", "doer", "object")      # what a beat puts on a shot, and what a new picture for that shot keeps
ARC = ("problem", "first_joke", "escalation", "biggest_joke", "consequence", "payoff")
IDLE = ("stand", "hips", "hold", "point", "shrug", "look around", "wave", "nod", "shake head", "think")      # says nothing about what happens
ALONE = ("face", "close", "thing")
BRIEF = 6                       # words: a shot this short lasts under two seconds
WIDER = {"face": "medium", "close": "medium", "thing": "medium"}

PROMPT = """A finished story for a 3D cartoon TikTok is about to get its pictures. Before anybody plans a camera, write down what a viewer has to SEE, so the story can be followed with the sound off.

THE STORY, told to "you", who is gus:
{story}

WHAT CAN BE DRAWN: {names}
{moments}
Cut the story into visual beats, in order. A beat is one thing that happens, one reaction, one consequence, one new problem, or one move to another place. Every word of the story belongs to exactly one beat. A new sentence isn't
a new beat when the same thing goes on, and two important actions are never in one beat: "you grab the phone, call your wife, and she hangs up" is three. Most beats are 4 to 14 words.
Treat the words as events to act out, never as topics to illustrate. Showing a phone isn't showing a call: a call is the hand taking the phone, the phone at the ear, and talking into it. "She catches him faking the snore" is him lying
there pretending with one eye open, and her standing over him, looking right at him, her face changing. "He gets stuck in the window" is him halfway through the frame, held by it, legs kicking.
A beat lasts as long as its words are spoken, about a third of a second each: five words are under two seconds. In that time a body does ONE thing. So "does" is one act, the one the words tell, done with the whole body or the whole arm so that
it's seen on a phone. "start", "change" and "end" are that same act before, during and after, never three acts in a row. "so you're never admitting shit" is him pressing his lips shut and shaking his head; with a paper read, tapped and
stuffed into a pocket as well, none of it is seen. Leave out small stage business the words don't tell: counting on the fingers, a tap with a handle, which hand, what somebody squints at, a crumb of dust.
For each beat:
- "words": its part of the story, copied exactly
- "kind": action | reaction | consequence | problem (a new one) | transition (to another place) | talk (only somebody telling or thinking something)
- "who": the one it is about. "others": everybody else who is there and matters, with what they do: {{"wife": "stands over him, arms crossed"}}
- "full": the whole performance as an actor would be told it, in one sentence, with every part of it the words tell ("walks to the thermostat, puts his hand on the dial and turns it up")
- "does": out of "full", the ONE act that has to be seen for the words to be true, with one verb: the body part, the movement and the thing ("turns the dial of the thermostat up with his hand"; "shivers with hunched shoulders"; "drags the mailman
  outside by the sleeve"). No second act joined on with "and", "then" or "while": getting there, bending down and what the other arm holds belong to "start" or "others", and the face belongs to "feels" and "end". Never a state ("is cold"), a topic or a place.
  When the words themselves say what this person does ("who yawns", "kicks the door"), "does" is that very act with that verb, not another gesture you find fitting.
  When the words only think or complain about a thing ("now it's warm, and you don't sleep on warm"), "does" is what the body does WITH that thing for that reason (shoves the pillow away with one hand), never only a head or a look
  (shakes his head, tips his head back, looks around, turns his head): such a beat shows nothing, and two of them in a row are the same picture twice. A look is right only where the words are about seeing something.
  Only what the words say really happens, and never the opposite: "nobody shut the door" isn't somebody shutting it. For talk: what the speaker visibly does while the words are said, never just standing
  Somebody with both arms around a thing (hugging a suitcase, carrying a box) has no hand free: an act of theirs that needs a hand is told with the thing put down in "start", or is an act of the head, the face or the feet
- "object": the thing it's done with or to, or empty. "place": where it is, one of the places. "feels": {{"person": "one mood"}}
- "touch": what has to touch or be on, in or under what, exactly ("the phone at his ear", "her hand on his collar"), or empty
- "start", "change", "end": three short plain sentences: what is seen first, before anybody touches anything; the movement and the contact, and what it does to the thing; what is seen last. "end" shows the result and the face that goes with it
- "must": the names, from the lists above, of the people and things that have to be visible to get it. Only who is really in that place: never the person at the other end of a phone call, unless both are shown. A thing in a pocket, a bag or behind a door isn't visible yet
- "wears": only when the words put clothes or a wrapping on somebody that the story needs to be seen, and only something from the lists above: {{"wife": "towel"}}. They keep it on in the beats after it; "nothing" takes it off. If it isn't on the
  lists it can't be drawn: then leave it out of "full", "joke" and "proof" as well
  ("proof", further down, may only ask something of people who are in "must". A joke that is complete with the one who does it and the thing, like a remote dropping out of his hoodie, has proof about him and the thing only;
  when the joke needs somebody's face, that one person is in "must" and no third)
- "brings": things that are there for the first time because of this beat (delivered, pulled out, falling in, breaking), so they're not shown earlier
- "because": in a few words, what earlier beat causes this one, or empty
- "on_phone": the people in the picture who are in a phone call during this beat, from the moment they pick up until they hang up, also while only the other one talks
- "when": now | earlier (a memory, or what was said before) | imagined (what somebody fears, claims or suggests; it doesn't really happen)
- "frame": wide (two or more people, or a whole body doing something) | medium (one person and a thing) | close (only a face, for a feeling) | follow (somebody moving along)
Keep track of the story while you go: where everybody is, what they hold and wear, what is broken, dirty, open or lost. A thing that was moved stays moved, somebody covered in cake stays covered, somebody stuck stays stuck until
the words free them, and nobody is in a new place without having gone there. When the words jump to another place, the beat that gets them there is a transition. No reaction before what they react to, no result before its cause.
Then the comedy, by beat number (the first beat is 1): the problem it starts with, the first joke, each step that makes it worse, the biggest joke, the worst consequence, the payoff at the end. Those get the most care. For each of them "joke": what the
picture alone has to tell, under 20 words, showing the visual reason why it's funny. And "proof": two or three things that have to be seen in the finished picture for the words to be true, each one plain fact that is simply there or not, under 12 words:
for drilling a hole the drill in his hand, its tip in the wall, and the hole; for riding on a car him on top of it, not beside it; for a whispered call the phone at his ear, not only in his hand.

JSON: {{"beats": [{{"words", "kind", "who", "others": {{}}, "full", "does", "object", "place", "feels": {{}}, "touch", "start", "change", "end", "must": [], "wears": {{}}, "brings": [], "because", "on_phone": [], "when", "frame", "joke", "proof": []}}],
"comedy": {{"problem": number, "first_joke": number, "escalation": [numbers], "biggest_joke": number, "consequence": number, "payoff": number}}}} (leave out what's empty)"""


def _line(v, most=200):
    return " ".join(str(v or "").split())[:most]


def _kinds():
    return {*stage.THINGS, *stage.HOLDS, *action.SIZES, *relations.MATERIALS, *stage.learned("thing")}


def _said(n):
    """The name a thing is drawn under. A stand-in (action.SAID_AS: a doorbell is shown by the door) only counts while there is no drawing of the thing itself: cartoon 73 (2027-01-01) was a
    story about a doorbell, a doorbell had been learned, and every beat still asked for "door", so nothing ever showed it or reported it missing."""
    return n if n in stage.learned("thing") else action.SAID_AS.get(n, n)


def _thing(name):
    """The drawing this name means, or None: "the front door" is the door, "sign" is the notice."""
    n = re.sub(r"^(?:the|a|an|his|her|your|their) ", "", str(name or "").lower().strip())
    n = _said(n)
    return n if n in _kinds() and n not in ("wall", "floor", "ground") else None


def _names(v, know):
    return list(dict.fromkeys(k for k in (know(x) for x in (v if isinstance(v, list) else [v] if v else [])) if k))


def spans(story, rows):
    """[(from, to)] in words for each beat, so that they cover the whole story in order, however exactly the words were copied."""
    bare = lambda ws: [re.sub(r"\W", "", w).lower() for w in ws]      # noqa: E731
    words, said = bare(story.split()), [bare(str(r.get("words") or "").split()) for r in rows]
    ops = difflib.SequenceMatcher(None, [w for s in said for w in s], words, autojunk=False).get_opcodes()

    def place(i):
        for _, a, b, c, d in ops:
            if a <= i <= b and b > a:
                return min(d, c + i - a)
        return len(words) if i else 0
    cuts, at = [0], 0
    for s in said[:-1]:
        at += len(s)
        cuts.append(max(cuts[-1], place(at)))
    cuts.append(len(words))
    return list(zip(cuts, cuts[1:]))


def _one(does, full):
    """{"does", "full"}: a beat's one act and the whole performance it is taken from (2026-12-31). A shot shows one act, and the last look holds the picture against "does": on the scoreboard's
    plans one "does" in six still had two acts in it ("clamps the parcel to his chest and drags the mailman outside"), and the shot failed for the one that wasn't drawn. So when the writer
    joins two all the same, the last one stays (what somebody does comes after getting there, bending down or turning round), and the whole sentence is kept as "full" so a
    picture can be judged against either. Option "one_act" (on); 0 leaves "does" as written."""
    from builder import deeds
    acts = deeds.acts(does) if options.all().get("one_act", 1) else []
    if len(acts) < 2:
        return {"does": does, "full": full or does}
    best = acts[-1]
    if re.search(r"\b(?:it|them|there)\b", best) or deeds.SELF.search(does) and not deeds.SELF.search(best):      # "yanks it out" names nothing alone; hands on the own body are read from these words (openhand.py)
        return {"does": does, "full": full or does}
    return {"does": best, "full": full or does}


WHOLE_BODY = re.compile(r"\b(jumps?|leaps?|runs?|sprints?|falls?|drops?|walks?|marches|steps?|climbs?|crawls?|rolls?|dances?|kneels?|lies|lays? (?:him|her)self|stumbles?|slides?|dives?|kicks?|stomps?|spins?|collapses?|backs?)\b", re.I)      # needs room: stays wide
SHE = ("wife", "neighbor", "mom", "mother", "grandma", "sister", "daughter", "girl", "woman", "lady", "nurse", "waitress", "aunt", "bride", "queen", "witch")
TO_SOMEBODY = re.compile(r"\b(?:at|to|into|onto|towards?|over|on|from|with|against|after|behind|before|past|for) (?:him|her|them|each other|the others?|everybody|everyone)\b|\b(?:each other|one another)\b", re.I)


OWN_PAIR = re.compile(r"\b(knees|hands|palms|fists|feet|legs|arms|fingers|thumbs|lips|teeth|ankles|elbows|thighs)\b((?: \w+){0,3}?) (?:against|on|to|into|over|around) (?:each other|one another)\b")


def _alone(b, names):
    """A beat whose act needs nobody else is a picture of the one who does it, seen near (2026-12-31). On the scoreboard's plans a shot with one person was right in 45 of 100, with two
    in 24 and with three in 20, and a doer who fills half the picture in 52 against 2 of 15 far away; some 60 shots listed a second or third person as a must although the act was
    wiping his own forehead or cheering. Their reaction then stood in "shows" as a third thing to see in a second and a half. So when "does" and "touch" name nobody else: only the doer
    has to be in the picture, not from far, and what the others do is left out of what the shot shows (it has its own beat if the words tell it). Option "alone" (on)."""
    if not options.all().get("alone", 1) or b["when"] != "now" or not b["who"] or b["kind"] == "transition" or b["on_phone"]:      # a call is two people, wherever the other one is
        return b
    act = OWN_PAIR.sub(r"\1", f"{b['does']} {b['touch']} {b['object']}".lower())      # "his knees pressed against each other" is one body
    rest = [w for w in names if w != b["who"]]
    she = any(k in b["who"] for k in SHE)
    theirs = r"\b(?:him|his|he|them|their)\b" if she else r"\b(?:her|hers|she|them|their)\b" if b["who"] in stage.CAST else r"\b(?:him|his|her|hers|them|their)\b"      # somebody else's head, hand or face
    if rest and re.search(theirs, act):
        return b
    if any(re.search(rf"\b{re.escape(w)}('s)?\b", act) for w in rest) or TO_SOMEBODY.search(act) or re.search(r"\b(crowd|guests|people|neighbors|everybody|everyone|line|row)\b", act):
        return b
    others = re.compile(r"\b(?:" + "|".join(re.escape(w) for w in rest) + r")\b|\b(?:the others?|everybody|everyone)\b", re.I) if rest else None
    def only(text):                                                 # "Gus sits shaking on the couch and the wife looks at him." -> "Gus sits shaking on the couch."
        parts = [p for p in re.split(r",? (?:and|while|as|but) |; ", text.rstrip(".")) if p]
        keep = [p for p in parts if not (others and others.search(p))]
        return (" and ".join(keep) + ".") if keep and len(keep) < len(parts) else text if len(keep) == len(parts) else ""
    return dict(b, people=[b["who"]], frame="medium" if b["frame"] == "wide" and not WHOLE_BODY.search(act) else b["frame"], start=only(b["start"]), change=only(b["change"]) or b["change"], end=only(b["end"]), alone=True)


CLOTHES = re.compile(r"\b(?:wears?|wearing|dressed|bathrobe|robe|pajamas|pyjamas|towel on)\b", re.I)


def _room(b):
    """The same beat with no more people than one picture holds (simple.PEOPLE): the one it is about, whoever the act names, whoever is on the phone, then the rest in the writer's order."""
    from builder import simple
    if not simple.on() or len(b["people"]) <= simple.PEOPLE:
        return b
    act = f"{b['does']} {b['touch']} {b['object']}".lower()
    first = [w for w in b["people"] if w == b["who"]] + [w for w in b["people"] if w != b["who"] and re.search(rf"\b{re.escape(w)}\b", act)] + [w for w in b["people"] if w in b["on_phone"]]
    return dict(b, people=list(dict.fromkeys(first + b["people"]))[:simple.PEOPLE])


def _played(b, names):
    """A beat that carries the comedy, with its doer and at most the ONE other person its joke is played to: the first one its "proof" names. 7 of 23 big jokes failed (2026-12-31) on "can't be
    seen: Gus looks horrified at the paper" after the one-person rule had left Gus out; but three people in a picture come out right 2 times in 30. Proof about anybody who isn't in the picture is dropped,
    so that what is checked is what was asked for. A beat whose act itself is done to somebody stays as it is."""
    if not options.all().get("alone", 1) or b["when"] != "now" or not b["who"] or b["kind"] == "transition" or b["on_phone"]:
        return b
    named = lambda text: [w for w in names if w != b["who"] and re.search(rf"\b{re.escape(w)}('s)?\b", text.lower())]      # noqa: E731
    if named(f"{b['does']} {b['touch']} {b['object']}"):
        return b
    to = sorted(named(" ".join(b["proof"])), key=lambda w: " ".join(b["proof"]).lower().index(w))[:1]
    if not to:
        got = _alone(b, names)
        return dict(got, proof=[t for t in got["proof"] if not named(t)])
    people = [b["who"], *to]
    return dict(b, people=people, proof=[t for t in b["proof"] if all(w in people for w in named(t))])


def tidy(ans, story):
    """{"story", "beats", "comedy"} with only names that exist and words that cover the story, or None."""
    people, places, words = stage._people(), stage.places(), story.split()
    rows = [r for r in (ans.get("beats") or [] if isinstance(ans, dict) else []) if isinstance(r, dict) and str(r.get("words") or "").strip()][:MOST]
    if not rows:
        return None
    person = lambda w: str(w or "").lower() if str(w or "").lower() in people else None      # noqa: E731
    out, number, worn = [], {}, {}
    for old, (r, (a, b)) in enumerate(zip(rows, spans(story, rows)), 1):
        if b <= a:
            continue
        others = r.get("others") if isinstance(r.get("others"), dict) else {str(w): "" for w in r.get("others") or []} if isinstance(r.get("others"), list) else {}
        must = r.get("must") if isinstance(r.get("must"), list) else []
        moods = r.get("feels") if isinstance(r.get("feels"), dict) else {}
        out.append({"words": " ".join(words[a:b]), "at": [a, b], "kind": r["kind"] if r.get("kind") in KINDS else "action", "who": person(r.get("who")), "others": {person(k): _line(v, 100) for k, v in others.items() if person(k)},
                    **_one(_line(r.get("does"), 120), _line(r.get("full"), 200)), "object": _line(r.get("object"), 40), "place": r["place"] if r.get("place") in places else None, "feels": {person(k): v for k, v in moods.items() if person(k) and v in stage.MOODS},
                    "touch": _line(r.get("touch"), 120), "start": _line(r.get("start")), "change": _line(r.get("change")), "end": _line(r.get("end")), "people": _names(must, person), "things": _names(must, _thing),
                    "brings": _names(r.get("brings"), _thing), "because": _line(r.get("because"), 100), "on_phone": _names(r.get("on_phone"), person), "when": r["when"] if r.get("when") in WHEN else "now",
                    "frame": r["frame"] if r.get("frame") in ("wide", "medium", "close", "follow") else "medium", "joke": _line(r.get("joke")), "proof": [_line(p, 90) for p in r.get("proof") or [] if _line(p)][:4] if isinstance(r.get("proof"), list) else []})
        out[-1] = _room(out[-1])
        if options.all().get("clothes", 1):
            for w, k in (r.get("wears") if isinstance(r.get("wears"), dict) else {}).items():
                kind = relations.material(k) or (_thing(k) if relations.worn_on(_thing(k)) else None)
                if person(w) and (kind or str(k).lower().strip() in ("nothing", "none", "")):
                    worn = {**worn, person(w): kind}
            out[-1]["wears"] = {w: k for w, k in worn.items() if k and w in out[-1]["people"]}
            if not out[-1]["wears"]:                                # clothes nobody can draw aren't asked of the picture
                out[-1]["proof"] = [t for t in out[-1]["proof"] if not CLOTHES.search(t)]
        number[old] = len(out)
    if not out:
        return None
    raw, comedy = ans.get("comedy") if isinstance(ans.get("comedy"), dict) else {}, {}
    for k in ARC:
        got = [number[n] for n in (raw.get(k) if isinstance(raw.get(k), list) else [raw.get(k)]) if isinstance(n, int) and n in number]
        if got:
            comedy[k] = got if k == "escalation" else got[0]
    for n in important(comedy):
        out[n - 1]["big"] = True
    out = [_played(b, people) if b.get("big") else _alone(b, people) for b in out]
    for b in out:
        if "wears" in b:
            b["wears"] = {w: k for w, k in b["wears"].items() if w in b["people"]}
    return {"story": story, "beats": out, "comedy": comedy}


def important(comedy):
    """The beats that carry the comedy, by number: the biggest joke and the payoff first, the steps in between as far as there's room."""
    from builder import simple
    first = [comedy.get(k) for k in ("biggest_joke", "payoff", "consequence", "first_joke", "problem")]
    return sorted(list(dict.fromkeys(n for n in [*first, *reversed(comedy.get("escalation") or [])] if n))[:simple.big(BIG)])      # a short cartoon has fewer (simple.big)


def _split():
    from builder import simple
    if simple.short():
        return (f"THIS IS A SHORT CARTOON: one beat is ONE shot, in one place, with one act. Only a beat of more than {ONE_SHOT} words gets two shots, never three, and never a second place or a second act for the same beat. Those two shots")
    return "A beat with more than about nine words, or in which something changes that one picture can't show, gets two shots"


ONE_SHOT = 15                   # words: in a short cartoon a beat up to this long is one picture (twelve at first; in cartoon 86 two beats of 14 and 15 words then showed the same head move in two shots)


def fewer(script, sheet):
    """The script of a SHORT cartoon with one shot for a beat of up to ONE_SHOT words (it has to be beats.into()'s already). Cartoon 83: the beat sheet kept to its 21 beats, and the planner cut three of
    them into two and three shots of 3 to 7 words with the same deed: 24 shots, the same shrug three times. Of two such shots the one with the action stays, and says both lines."""
    from builder import simple
    if not sheet or not simple.short():
        return script
    words = lambda x: len(x["say"].split())      # noqa: E731
    acts = lambda x: any(not a.get("kept") for a in x.get("action") or [])      # noqa: E731
    did = lambda x: sorted((a.get("who"), a.get("do"), a.get("what"), a.get("to")) for a in x.get("action") or [] if not a.get("kept"))      # noqa: E731
    for s in script["scenes"]:
        out = []
        for x in s["shots"]:
            last = out[-1] if out else None
            if last and x.get("beat") and last.get("beat") == x.get("beat") and words(last) + words(x) <= ONE_SHOT and not (acts(last) and acts(x) and did(last) != did(x)):      # the same act going on (still sitting on the bed) is one
                keep = x if acts(x) or not acts(last) and words(x) > words(last) else last
                out[-1] = dict(keep, say=f"{last['say']} {x['say']}", sounds=[*(last.get("sounds") or []), *(x.get("sounds") or [])])
            else:
                out.append(x)
        s["shots"] = out
    return script


def few(story):
    """The line that tells how many beats a short cartoon has ("" at the usual length). The first two short cartoons (81, 82) were cut into 24 and 23 beats of six words, ten of them of 3 to 5 words: a second each, nothing to see."""
    from builder import simple
    if not simple.short():
        return ""
    n = max(8, round(len(str(story).split()) / simple.SHOT_WORDS))
    return (f"\nTHIS IS A SHORT CARTOON: about {n} beats, never more than {n + 2}. Here most beats are 6 to 12 words. A reaction, a blurt or an afterthought of a few words (\"Silence.\", \"and you freeze\", \"holy shit\") "
            "is no beat of its own: it stays in the beat it answers, as that beat's \"end\" and face. Two important actions are still never in one beat.\n")


def plan(video_id, story, moments=(), beat=lambda s: None, model=None):
    """The beats of a story, or None. moments = the actions that were checked before the voice (drawable.py): they are how those parts look."""
    from studio.jobs import Interrupted
    v = db.video(video_id) if video_id else None
    done = (v or {"meta": {}})["meta"].get("beats")
    if done and done.get("story") == story:
        return done
    if not options.all()["beats"] or not ask.room(1 + KEEP)[0]:
        return None
    beat("Working out what has to be seen")
    keys = ("words", "place", "who", "do", "does", "what", "to", "with", "ends")
    known = "\nTried out already, so these parts are shown exactly like this:\n" + "\n".join(json.dumps({k: m[k] for k in keys if m.get(k)}) for m in moments if m.get("do")) + "\n" if any(m.get("do") for m in moments) else ""
    try:
        got = tidy(ask.data(PROMPT.format(story=story, names=stage.names(), moments=known + few(story)), "what has to be seen", model=model), story)
    except Interrupted:
        raise
    except Exception as e:                                          # the pictures can be planned without it
        if v:
            db.log(f"The story wasn't cut into beats: {type(e).__name__}: {e}", v["project_id"])
        return None
    if got and v:
        db.merge_meta(video_id, beats=got)
        db.log(f"Cut \"{v['title']}\" into {len(got['beats'])} moments that have to be seen, {sum(bool(b.get('big')) for b in got['beats'])} of them carry the joke.", v["project_id"])
    return got


def told(sheet):
    """The beats for the shot planner, or ""."""
    if not sheet:
        return ""
    keys = ("words", "kind", "place", "who", "others", "does", "touch", "start", "change", "end", "feels", "people", "things", "wears", "brings", "on_phone", "frame", "joke")
    rows = [json.dumps({"beat": n, **{k: b[k] for k in keys if b.get(k) and not (k == "others" and b.get("alone"))}, **({"when": b["when"]} if b["when"] != "now" else {}), **({"most_important": True} if b.get("big") else {})}) for n, b in enumerate(sheet["beats"], 1)]
    return ("\nWHAT HAS TO BE SEEN, beat by beat. This is the instruction, your shots carry it out: a viewer without sound must see \"does\" really happen, from \"start\" to \"end\", with everybody in \"people\" and everything in \"things\" visible. "
            "A shot belongs to one beat; never put parts of two beats in one shot unless one of them is only two or three words. " + _split() + ": "
            "it begins in the first and ends in the second, from another distance, without repeating the start. Don't cut a beat in pieces for no reason. \"brings\": never in a shot before that beat. \"wears\": that person has it on (\"wears\" in the cast) in every shot of that beat. A person's \"size\" is how big they are in the whole story, the same in every shot: never make somebody small or big for one shot to get a thing over a head or into the picture; move the camera or the thing. \"on_phone\": they hold the phone at the ear in every shot of that beat. "
            "\"when\": earlier and imagined are shown as what they are about, and change nothing in the shots after them. \"frame\" is how it's best seen: a joke or contact between two people always has both of them in the picture, whole, never one face. "
            "The \"most_important\" beats carry the comedy: give them the clearest action, the room to see it, and nothing in front; never a gesture beside it, never a thing that is only there, never people who just stand.\n" + "\n".join(rows) + "\n")


def _sees(b, k, of, words=99):
    """What the k-th of a beat's `of` shots has to show, in one line. A shot of a few words lasts under two seconds: the act and how it ends, not three things in a row."""
    brief = words <= BRIEF and options.all().get("alone", 1)
    parts = [b["change"] or b["start"], b["end"]] if of == 1 and brief else [b["start"], b["change"], b["end"]] if of == 1 else [b["start"], b["change"]] if k == 0 else [b["end"]] if k == of - 1 else [b["change"]]
    text = " Then: ".join(p.rstrip(".") + "." for p in parts if p) or " ".join(t for t in (b["who"], b["does"]) if t)
    return (text + (f" Touching: {b['touch']}." if b["touch"] else ""))[:420]


def into(script, sheet):
    """The script with, on every shot, the beat it belongs to and what it therefore has to show. Called again whenever the shots change."""
    if not sheet:
        return script
    beats, k, mine = sheet["beats"], 0, {}
    for x in (x for s in script["scenes"] for x in s["shots"]):
        n = len(x["say"].split())
        over = max(range(len(beats)), key=lambda i: min(beats[i]["at"][1], k + n) - max(beats[i]["at"][0], k))
        mine.setdefault(over, []).append(x)
        k += n
    for i, shots in mine.items():
        b = beats[i]
        for j, x in enumerate(shots):
            x.update(beat=i + 1, kind=b["kind"], shows=_sees(b, j, len(shots), len(x["say"].split())), must={"people": b["people"], "things": b["things"]}, on_phone=b["on_phone"], when=b["when"], deed=b["does"] if b["when"] == "now" else "", full=(b.get("full") or b["does"]) if b["when"] == "now" else "", touch=b["touch"], doer=b["who"], object=b["object"])
            if b.get("wears"):
                x["wears"] = b["wears"]
        if b.get("big") and not any(x.get("big") for x in shots):
            x = next((x for x in shots if any(not a.get("kept") for a in x.get("action") or [])), max(shots, key=lambda x: len(x["say"].split())))
            x.update(big=True, joke=x.get("joke") or b["joke"] or b["end"] or b["does"])
        if b.get("proof"):                                          # what has to be seen belongs to the shot where it happens
            next((x for x in shots if x.get("big")), shots[-1])["proof"] = b["proof"]
    return script


def _rows(script):
    return [(s, x) for s in script["scenes"] for x in s["shots"]]


def _there(x, place):
    """Every thing a shot shows."""
    return ({_said(t["kind"]) for t in x["things"]} | {_said(c["holds"]) for c in x["cast"] if c["holds"]} | {c.get("wears") for c in x["cast"]} |
            {a.get(k) for a in x.get("action") or [] for k in ("what", "to", "with")} | set(action.FURNITURE.get(place, {})) - {None})


def _of(script, sheet):
    """{beat number: [(scene, shot)]}."""
    out = {}
    for s, x in _rows(script):
        if x.get("beat") and x["beat"] <= len(sheet["beats"]):
            out.setdefault(x["beat"], []).append((s, x))
    return out


def _early(script, sheet):
    """[(shot, thing)]: what lies in a picture before the beat that brings it."""
    first = {}
    for n, b in enumerate(sheet["beats"], 1):
        for k in b["brings"]:
            first.setdefault(k, n)
    seen = {k for n, b in enumerate(sheet["beats"], 1) for k in b["things"] if n < first.get(k, 0)}      # needed before: it's another one, or it goes and comes back
    out = []
    for _, x in _rows(script):
        for t in x["things"]:
            k = _said(t["kind"])
            if k in first and k not in seen and x.get("beat") and x["beat"] < first[k] and x.get("when", "now") == "now":
                out.append((x, t["kind"]))
    return out


def mended(script, sheet):
    """The script with what has one obvious answer put right. Marks what it changed in shot["mended"]."""
    if not sheet:
        return script
    for n, rows in _of(script, sheet).items():
        b, people = sheet["beats"][n - 1], stage._people()
        here = {c["who"] for _, x in rows for c in x["cast"]}
        for who in (w for w in b["people"] if w not in here):       # nobody of the beat's shots has them: they join the one where it happens
            s, x = next(((s, x) for s, x in rows if x.get("big")), max(rows, key=lambda r: len(r[1]["say"].split())))
            if _joins(x, who, s["place"], b["feels"].get(who, "neutral"), b["who"] if b["who"] != who and b["who"] in people else None):
                _mark(x, f"{who} is there")
        for s, x in rows:
            both = [w for w in b["people"] if w in {c["who"] for c in x["cast"]}]
            touching = any(a.get("to") in people for a in x.get("action") or [])
            if len(both) > 1 and x["camera"]["shot"] in ALONE and (x.get("big") or touching or b["frame"] == "wide" and len(rows) == 1):      # one face doesn't tell what happens between two
                x["camera"] = dict(x["camera"], shot=WIDER[x["camera"]["shot"]])
                x["camera"].pop("tight", None)
                _mark(x, "camera: both in the picture")
    for x, kind in _early(script, sheet):
        if x["cast"] or len(x["things"]) > 1:
            x["things"] = [t for t in x["things"] if t["kind"] != kind]
            _mark(x, f"the {kind} comes later")
    return script


def _joins(x, who, place, mood="neutral", looks=None):
    """Puts somebody who was forgotten into a shot, in a spot nobody has. False when there's no room."""
    if len(x["cast"]) > 2 or place == "town":
        return False
    spots, taken = stage.places()[place]["spots"], {c["spot"] for c in x["cast"]}
    x["cast"].append(dict(action._person(who, next((p for p in ("right", "left", "middle") if p in spots and p not in taken), next(iter(spots)))), mood=mood, looks=looks))
    return True


def _mark(x, what):
    x["mended"] = [*(x.get("mended") or []), what]


def problems(script, sheet):
    """What the shots still miss of the instruction, the comedy first, as notes for the planner's second try."""
    if not sheet:
        return []
    out, by = [], _of(script, sheet)
    for n, b in enumerate(sheet["beats"], 1):
        rows, label = by.get(n), f"beat {n} (\"{b['words'][:60]}\")"
        if not rows:                                               # its few words went along with a neighbour's shot
            if b.get("big") or b["kind"] in ("consequence", "problem") and len(b["words"].split()) > 4:
                out.append((2, f"{label} has no shot of its own, but it has to be seen: {b['does'] or b['end']}"))
            continue
        here, there = {c["who"] for _, x in rows for c in x["cast"]}, {k for s, x in rows for k in _there(x, s["place"])}
        lost = [w for w in b["people"] if w not in here] + [f"the {k}" for k in b["things"] if k not in there and not (k == "phone" and b["on_phone"])]
        if lost:
            out.append((3 if b.get("big") else 1, f"{label} needs {' and '.join(lost)} in the picture"))
        bare = [f"{w} wears the {k}" for w, k in (b.get("wears") or {}).items() if w in here and not any(c["who"] == w and c.get("wears") == k for _, x in rows for c in x["cast"])]
        if bare and b["when"] == "now":
            out.append((2 if b.get("big") else 1, f"{label}: {' and '.join(bare)} (\"wears\" in the cast), as the story left them"))
        if b["place"] and b["when"] == "now" and all(s["place"] != b["place"] for s, _ in rows):
            out.append((1, f"{label} happens in \"{b['place']}\", not in \"{rows[0][0]['place']}\""))
        acting = any(x.get("action") or x["things"] and any(t.get("enters") for t in x["things"]) or any(c["does"] not in IDLE or (c.get("next") or {}).get("does") not in (None, *IDLE) for c in x["cast"]) for _, x in rows)
        if not acting and b["kind"] in ("action", "consequence", "problem") and (b.get("big") or b["touch"]) and not b["on_phone"]:
            out.append((3 if b.get("big") else 1, f"{label} only has people standing or gesturing; show it happen: {b['does']}" + (f" ({b['touch']})" if b["touch"] else "")))
    out += [(2, f"the {kind} is in the shot \"{x['say'][:40]}\" before the story brings it") for x, kind in _early(script, sheet)]
    out += [(1, t) for t in repeated(script)]
    return [t for _, t in sorted(out, key=lambda r: -r[0])][:12]


def repeated(script):
    """The same gesture by the same person again and again, where the words don't ask for it."""
    count, total = {}, 0
    for _, x in _rows(script):
        total += 1
        for c in x["cast"]:
            for d in {c["does"], (c.get("next") or {}).get("does")} - {None, "stand", "sit", "sleep", "walk", "run", "call", "sneak"}:
                if not x.get("action") and not re.search(rf"\b{re.escape(d.split()[0][:5])}", x["say"], re.I):
                    count[c["who"], d] = count.get((c["who"], d), 0) + 1
    return [f"{who} does \"{d}\" in {n} shots though the words don't say so; act out what each of those lines means instead" for (who, d), n in count.items() if n > max(4, total * .14)]


def kept(new, old, place):
    """The new picture of a shot with what its beat asks for, which never changes, and with whoever has to be there and was there before."""
    new = dict(new, cast=[dict(c) for c in new["cast"]], **{k: old[k] for k in KEYS if old.get(k)})
    was = {c["who"]: c for c in old["cast"]}
    for who in (old.get("must") or {}).get("people", []):
        if who in was and who not in {c["who"] for c in new["cast"]} and _joins(new, who, place, was[who]["mood"], was[who].get("looks")):
            _mark(new, f"{who} is there")
    return new


TOUCHED = {"get on": "{who} is really on {to}, not beside it", "ride": "{who} is really on {to}, not beside it", "lie": "{who} lies flat in {to}, their body on it", "sit": "{who} sits on {to}", "attach": "{what} is on {to}", "put": "{what} lies on {to}",
           "pick up": "{what} is in {who}'s hand", "wrap": "{to} is wrapped in {what}", "carry": "{who} has {to} in the arms or on the back, off the floor", "land on": "{to} is under {what}", "get stuck": "{who} is halfway through {to}", "smash": "{to} is broken",
           "explode": "{to} is blown apart", "wear": "{what} is on {who}", "stand on": "{who} stands on {to}"}


def checkpoints(x):
    """The facts that have to be seen in a shot's picture: what its beat says, and what its own action comes down to. At most 5."""
    out = list(x.get("proof") or [])
    out += [f"the phone is at {w}'s ear" for w in x.get("on_phone") or [] if not any("ear" in p for p in out) and w in {c["who"] for c in x.get("cast") or []}]
    for a in x.get("action") or []:
        said = TOUCHED.get(a["do"])
        names = {k: a[k] if a[k] in stage._people() else f"the {a[k]}" for k in ("who", "what", "to") if a.get(k)}
        if said and all(names.get(k) for k in re.findall(r"{(\w+)}", said)):
            out.append(said.format(**names))
    return list(dict.fromkeys(out))[:5]


def happens(x):
    """What somebody has to be seen DOING in a shot, or "": a character who is only there hasn't done it."""
    return (x["deed"] + (f" ({x['touch']})" if x.get("touch") else "")) if x.get("deed") and x.get("kind") in ("action", "consequence", "problem") else ""


def asks(x):
    """What a shot is held against, for whoever looks at its picture or plans it again. {} when the video has no beats."""
    if not x.get("beat"):
        return {}
    must = [*(x.get("must") or {}).get("people", []), *(x.get("must") or {}).get("things", [])]
    points = checkpoints(x)
    return {"instruction": x["shows"], **({"must_happen": happens(x)} if happens(x) else {}), **({"checkpoints": points} if points else {}), **({"must_be_visible": must} if must else {}), **({"beat_kind": x["kind"]} if x.get("kind") else {}), **({"on_the_phone": x["on_phone"]} if x.get("on_phone") else {}), **({"when": x["when"]} if x.get("when", "now") != "now" else {})}
